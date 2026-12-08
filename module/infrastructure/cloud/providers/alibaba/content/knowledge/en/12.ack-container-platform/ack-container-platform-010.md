# Ingress and Application Load Balancer (ALB) Integration with Alibaba Cloud ACK

## Learning Objectives

After completing this lesson, learners can:

1. Explain **Ingress**, **Ingress Controller**, **IngressClass**, **AlbConfig**, **Service**, **EndpointSlice**, and how they combine in **Container Service for Kubernetes (ACK)**.
2. Distinguish the **control plane** of the ALB Ingress Controller from the **data plane** of Application Load Balancer (ALB); know which resources to edit via Kubernetes rather than manually in the ALB console.
3. Choose **Internet ALB** or **Intranet ALB**, multi-AZ vSwitches, new/existing ALB modes, and navigate RAM permission and add-on version constraints.
4. Configure **host/path** routing using standard **networking.k8s.io/v1** Ingress to Services and Pods; distinguish **Terway** and **Flannel** environments.
5. Enable **HTTPS/TLS**, certificates from Certificate Management Service or Secrets, HTTP-to-HTTPS redirects, and accurately specify the protocol from ALB to backend.
6. Design readiness/liveness/startup probes and **ALB health checks**, diagnose 404/502/503/504 scenarios, and troubleshoot server groups with no healthy backends.
7. Use annotations for header/cookie/weight canary releases, rule ordering, sticky sessions, connection draining, security, logging, and monitoring.
8. Execute a lab with verification tests, rollback, and cost estimation without accidentally exposing services or deleting live ALBs.

## 1. Where Does Ingress Fit in the ACK Architecture?

In the **CLOUD_PROVIDERS_ALIBABA** module, an enterprise deploys Spring Boot apps on ECS or **ACK**, stores transactions in ApsaraDB RDS, files in OSS, and needs a stable user entrypoint. Inside a Kubernetes cluster, **Pod IPs can change** during rescheduling, rollouts, or scaling. **Service** provides a logical name and endpoint for locating Pods; **Ingress** declares rules for forwarding external HTTP/HTTPS requests to Services.

Kubernetes **Ingress** is a declarative **Layer 7** object: host, path, TLS, and backend Service. Ingress YAML itself **does not process network traffic**. An **Ingress Controller** must watch the API server and apply rules to a real proxy/load balancer.

On Alibaba Cloud ACK, the **ALB Ingress Controller** watches **Ingress, IngressClass, and AlbConfig**, calling Alibaba Cloud APIs to configure an **ALB instance**, listeners, forwarding rules, and server groups. The **ALB instance** is what actually receives client requests and forwards them to backends. The controller is the **control plane** and does not sit on the data path of every request.

~~~mermaid
flowchart TB
    USER["Browser / Mobile / API client"] --> DNS["DNS: api.example.com"]
    DNS --> ALB["Application Load Balancer\nHTTP:80 / HTTPS:443"]
    ALB --> RULE["Listener + host/path rules"]
    RULE --> GROUP["ALB server group + health check"]
    GROUP --> PODA["Pod orders-api A"]
    GROUP --> PODB["Pod orders-api B"]
    K8S["Kubernetes API\nIngress / Service / EndpointSlice"] --> CTRL["ALB Ingress Controller"]
    CONF["AlbConfig + IngressClass"] --> CTRL
    CTRL -. "Reconcile Alibaba Cloud APIs" .-> ALB
    PODA --> DB["ApsaraDB RDS"]
    PODB --> DB
    PODA --> OSS["OSS"]
    PODB --> OSS
~~~

This diagram is logical. With **Terway**, ALB can connect to backend Pods directly via VPC Pod IPs. With **Flannel**, the typical path routes through **nodes/NodePort**, rather than connecting directly to Pods as in Terway. VPC policies, security groups, CNI, and Service types shape the actual traffic path.

### 1.1. From Ingress to Pod: Objects with Distinct Roles

| Component | Corresponding resource | Responsibility | Managed by? |
| --- | --- | --- | --- |
| **Workload** | Deployment/StatefulSet + Pods | Runs application containers | App team / ACK |
| **Backend abstraction** | Service + EndpointSlice | Selects target Pods and backend ports | Kubernetes control plane |
| **Routing declaration** | Ingress | Host/path/TLS/backend Service | App team per permissions |
| **Controller selector** | IngressClass | Selects controller type, references AlbConfig | Platform team |
| **ALB configuration** | AlbConfig CRD | Declares ALB, listeners, zone mappings, access logs | Platform team |
| **Reconciler** | ALB Ingress Controller | Syncs Ingress and AlbConfig to ALB APIs | ACK add-on |
| **Data plane** | ALB instance, listeners, rules, groups | Accepts requests and forwards to backends | Alibaba Cloud ALB |
| **Name resolution** | DNS / CNAME | Resolves app domain to ALB DNS | DNS/platform team |

**Ingress rules do not create Pods.** If the Service selector is wrong or Pods are not Ready, ALB finds no usable backends even if the Ingress object was created cleanly.

### 1.2. Ingress vs. Service LoadBalancer, Nginx Ingress, and MSE

| Solution | Characteristics | When to choose |
| --- | --- | --- |
| **Service type LoadBalancer** | Exposes one Service via a supported LB; does not consolidate multiple app hosts/paths into one Ingress | Standalone apps or Layer 4 needs |
| **Nginx Ingress Controller** | Nginx ingress pods act as data plane; team manages ingress pods/capacity | Need Nginx customizations or already standardized on Nginx |
| **ALB Ingress** | Managed Layer 7 ALB outside Pods; controller syncs config | HTTP/HTTPS, host/path routing, TLS, canary, ALB metrics |
| **MSE Ingress** | Cloud-native gateway with dedicated microservices features | API gateway/service governance per requirements |

Products may support similar annotations, yet **annotations are not interchangeable across controllers**. Never copy Nginx Ingress configs expecting ALB to understand them. Always consult the **ALB Ingress Configuration Dictionary** for your version and Region.

### 1.3. Host- and Path-Based Routing

Example:

| Host | Path | Target service |
| --- | --- | --- |
| **shop.example.com** | / | **web-svc:80** |
| **api.example.com** | /orders | **orders-svc:80** |
| **api.example.com** | /catalog | **catalog-svc:80** |
| **admin.example.com** | / | **admin-svc:80** via intranet ALB |

**Prefix** matches paths per Kubernetes semantics, whereas **Exact** matches verbatim. Ingress **does not rewrite paths automatically**: backends must handle `/orders` or use an appropriate rewrite annotation. Overlapping routes require verifying priority and rule ordering enforced by controller/ALB.

## 2. Prerequisites: Cluster, VPC, ALB, and IAM

### 2.1. Choosing Network Plugin and Backend Service Type

| ACK CNI | Backend Service for ALB Ingress | Watch-outs |
| --- | --- | --- |
| **Terway** | **ClusterIP** usable per ALB Ingress guide | Pod IPs via ENI; security groups and Pod addresses must be reachable |
| **Flannel** | **NodePort** or **LoadBalancer**; **cannot use ClusterIP** as ALB Ingress backend | ALB forwards via node/NodePort instead of directly to Pods |
| **ACK Serverless / other environments** | Depends on cluster type and version | Do not apply ACK managed assumptions across all variants |

Per ACK docs updated **09/10/2026**, on **Flannel**, ALB Ingress backends are limited to **NodePort** and **LoadBalancer**. Copying a ClusterIP YAML from a Terway cluster is a frequent mistake. On Flannel, using `Service type: LoadBalancer` can also provision a separate load balancer with extra cost; **NodePort** is usually leaner when using ALB as the entrypoint.

**CNI is selected at ACK cluster creation and cannot be changed directly afterward.** Therefore, choosing Terway vs. Flannel affects long-term topology, network policies, and backend design.

### 2.2. vSwitch and ALB Edition Requirements

A typical ALB setup requires:

1. An ACK cluster with a VPC and **vSwitches in ALB-supported availability zones**.
2. **At least two vSwitches across two different AZs** in the same VPC, unless the Region only supports one AZ for the product.
3. vSwitch CIDRs with enough free IPs for ALB endpoints, ECS nodes, and Terway Pod ENIs.
4. RAM permissions for the controller to manage ALBs, listeners, server groups, and related resources.
5. ALB edition **Standard** or **WAF-enhanced** when attaching to the controller per guides; **Basic ALB is not supported** in this integration.
6. If reusing an existing ALB, it must be in the **same VPC** as the cluster and not already attached to another cluster where disallowed.

**Never pick two vSwitches in the same AZ** and call it multi-AZ HA. A multi-AZ ALB fronting Pods trapped in one AZ still leaves an application single point of failure. Configure **Deployment replicas**, **topology spread**, and node pools across multiple AZs.

### 2.3. Internet ALB or Intranet ALB?

| ALB type | Access path | Use cases | Risks |
| --- | --- | --- | --- |
| **Internet** | Public entrypoint per config | Websites, customer-facing APIs | WAF/TLS/ACL/abuse, Internet traffic fees |
| **Intranet** | Reachable only via private network and allowed links | Internal APIs, back-office apps | Misconfigured routes/VPN/CEN, internal access control |

The **spec.config.addressType** field is set when **creating AlbConfig/ALB**; for controller-created ALBs, it is **creation-only** per documentation. Do not assume changing `Internet` to `Intranet` in YAML safely converts an existing ALB. Switching public/private generally requires planning a new ALB and cutover.

### 2.4. Pre-Deployment Resource Inspection

The following commands **read Kubernetes state only** when `kubectl` targets an authorized cluster:

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl get ingressclass
kubectl get albconfig
kubectl get ingress -A
kubectl get svc -A
~~~

Confirm: does **IngressClass `alb`** exist? Which ALB is linked to controller-created **AlbConfig `alb`**, and does it have listener port 80 or 443? Is the controller add-on running? On production clusters, never create duplicate `AlbConfig` resources with the same name or replace active `IngressClass` objects.

## 3. Installing ALB Ingress Controller and Managing Its Lifecycle

### 3.1. Three Installation Options

In **ACK console → Clusters → select cluster → Add-ons/Components → Networking → ALB Ingress Controller**, options are:

| Option | Effect | When appropriate |
| --- | --- | --- |
| **New** | Creates a new **ALB instance**, **AlbConfig named `alb`**, **IngressClass named `alb`**, and HTTP listener **80** | New clusters or dedicated ALB needed |
| **Existing** | Binds an eligible existing ALB, creates AlbConfig/IngressClass | Reusing a standardized ALB |
| **None** | Installs controller only, **creates no ALB/AlbConfig/IngressClass** | Platform team wants to manage custom configs explicitly |

When picking **New/Existing**, never create duplicate resources named `alb` if already present. Picking **None** and forgetting to create `AlbConfig`/`IngressClass` leaves Ingresses with no ALB to reconcile to.

### 3.2. Controller Versions and Permissions

ACK managed clusters created after **05/2024** no longer support overly old ALB Ingress Controller add-on **v2.12.0-aliyun.1** or earlier due to security restrictions. Release notes list newer 2026 versions; pick one **compatible with your Kubernetes/cluster version** and read release notes before upgrading.

RAM permissions must be granted through **cluster-managed roles/service accounts** per ACK guidance; **ACK dedicated** has its own grant steps. Never embed AccessKeys in Pod YAML. Verify the controller has rights to create/modify ALBs, listeners, and server groups; missing permissions show up in events/controller logs and block ALB creation.

### 3.3. Controller Manages ALB: Avoid Two Sources of Truth

One **AlbConfig** maps **1:1 to one ALB instance**, while multiple Ingresses can share that IngressClass/ALB if design permits.

**Never directly modify listeners, ACLs, tags, timeouts, access logs, or forward rules in the ALB console** for an ALB managed by `AlbConfig`. Controller reconciles from Kubernetes can **overwrite manual edits** or trigger drift/errors. Make changes via **AlbConfig or Ingress annotations** under change review and diff checks.

Deleting **AlbConfig** may release the **associated ALB instance**. When uninstalling the controller, docs prescribe ordering `AlbConfig` cleanup carefully to avoid orphaned resources or unintended ALB deletion. **Never delete `AlbConfig` in production just to test cleanup commands.**

## 4. AlbConfig – IngressClass – Ingress: The Required Chain

### 4.1. AlbConfig Is an Alibaba Cloud Custom Resource

**Lab-only** example when the controller was installed with **None** and needs a new ALB:

~~~yaml
apiVersion: alibabacloud.com/v1
kind: AlbConfig
metadata:
  name: alb-lab
spec:
  config:
    name: alb-shop-lab
    addressType: Internet
    edition: Standard
    zoneMappings:
      - vSwitchId: vsw-REPLACE-AZ-A
      - vSwitchId: vsw-REPLACE-AZ-B
  listeners:
    - port: 80
      protocol: HTTP
~~~

Replace vSwitch IDs with **two real vSwitches** in two ALB-supported AZs in the same ACK VPC. Illustrative IDs are invalid; never apply before replacing. Applying this template provisions a **billable public ALB**.

**Do not create this when installation mode already provisioned `AlbConfig alb`**, unless intentionally adding a **second ALB** with approved quota and budget.

### 4.2. IngressClass Links AlbConfig to Ingress

Matching `IngressClass` for `AlbConfig` named **alb-lab**:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: IngressClass
metadata:
  name: alb-lab
spec:
  controller: ingress.k8s.alibabacloud/alb
  parameters:
    apiGroup: alibabacloud.com
    kind: AlbConfig
    name: alb-lab
~~~

When an Ingress sets **spec.ingressClassName: alb-lab**, the controller syncs rules onto the ALB instance in `AlbConfig alb-lab`. If the controller used **New** and created default **alb**, typically reference **ingressClassName: alb** without creating these two manifests.

### 4.3. One Shared ALB for Many Ingresses or Separate ALBs?

| Design | Advantage | Considerations |
| --- | --- | --- |
| **One ALB, multiple Ingresses** | Fewer ALB instances, shared listeners and capacity | Rule limits, blast radius, security boundaries, ownership |
| **Dedicated ALB for sensitive apps** | Clean separation of WAF/access logs/network/billing | More resources and higher base fees |
| **Separate public and private ALBs** | Separates external and internal traffic | Needs two AlbConfigs/IngressClasses and separate DNS |
| **Dedicated ALBs for prod/dev** | Cleaner change control and lower risk | Higher cost, yet prevents config accidents |

Each ALB has limits on listeners, certificates, forwarding rules, server groups, and capacity; check **actual quotas** before packing dozens of apps onto one ALB. Never mix dev and prod traffic on the same ALB merely to save fees.

## 5. Deploying an HTTP Route: Deployment → Service → Ingress

### 5.1. Lab Model

Suppose the ACK cluster installed ALB Ingress Controller using **New**, providing **AlbConfig `alb`** and **IngressClass `alb`**. The demo app lives in namespace **shop-demo** serving illustrative domain **shop.example.com**.

~~~text
http://shop.example.com/
    │
    ▼
ALB listener HTTP:80
    │ host=shop.example.com, path=/
    ▼
Ingress shop-web-ingress (class=alb)
    │
    ▼
Service shop-web-svc:80
    │ label selector app=shop-web
    ▼
2 Pods nginx-demo:80
~~~

The **nginxdemos** image comes from ACK docs; use for lab only—never deploy unverified `latest` tags to production. In production, pin digests from trusted registries under security workflows.

### 5.2. Namespace, Deployment, and Service

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: shop-demo
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: shop-web
  namespace: shop-demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app: shop-web
  template:
    metadata:
      labels:
        app: shop-web
    spec:
      containers:
        - name: web
          image: registry.cn-hangzhou.aliyuncs.com/acs-sample/nginxdemos:latest
          ports:
            - containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: 80
            initialDelaySeconds: 3
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: shop-web-svc
  namespace: shop-demo
spec:
  selector:
    app: shop-web
  type: ClusterIP
  ports:
    - name: http
      port: 80
      targetPort: 80
      protocol: TCP
~~~

**This manifest uses `Service ClusterIP` assuming ACK runs Terway.** If the cluster uses **Flannel**, change Service to **type: NodePort** before applying; Flannel does not support `ClusterIP` as an ALB Ingress backend. `Service type: LoadBalancer` also works, yet provisions an extra load balancer adding cost and complexity.

Inspect Pods and endpoints before creating the Ingress:

~~~bash
kubectl get deployment,service,pods -n shop-demo -o wide
kubectl get endpointslice -n shop-demo
kubectl rollout status deployment/shop-web -n shop-demo
kubectl describe service shop-web-svc -n shop-demo
~~~

**Namespace** is only a logical scope for Kubernetes objects; it provides no network isolation on its own. Blocking cross-namespace access requires NetworkPolicy or CNI-supported security layers.

### 5.3. Creating Ingress and Health Checks

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: shop-web-ingress
  namespace: shop-demo
  annotations:
    alb.ingress.kubernetes.io/healthcheck-enabled: "true"
    alb.ingress.kubernetes.io/healthcheck-protocol: "HTTP"
    alb.ingress.kubernetes.io/healthcheck-method: "GET"
    alb.ingress.kubernetes.io/healthcheck-path: "/"
    alb.ingress.kubernetes.io/healthcheck-code: "http_2xx"
    alb.ingress.kubernetes.io/healthcheck-interval-seconds: "5"
    alb.ingress.kubernetes.io/healthy-threshold-count: "3"
    alb.ingress.kubernetes.io/unhealthy-threshold-count: "3"
spec:
  ingressClassName: alb
  rules:
    - host: shop.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: shop-web-svc
                port:
                  number: 80
~~~

Checkpoints:

- **ingressClassName** must point to the active IngressClass/AlbConfig.
- **Service** must sit in the same namespace as the Ingress, its selector must match Pods, and **port** must match the Service port (not blindly the containerPort).
- Health check annotation sets **GET /** instead of default HEAD, since not all backends return 2xx for HEAD.
- **shop.example.com** is illustrative; use a domain you own or pass a `Host` header while testing.
- By default, a controller-created ALB starts with listener **HTTP 80**, without HTTPS 443.

### 5.4. Controlled Execution

After saving resources into **shop-web.yaml** in an authorized lab:

~~~bash
kubectl config current-context
kubectl apply --dry-run=client -f shop-web.yaml
kubectl diff -f shop-web.yaml
kubectl apply -f shop-web.yaml

kubectl get pods,svc,ingress -n shop-demo -o wide
kubectl describe ingress shop-web-ingress -n shop-demo
kubectl get ingressclass alb -o yaml
kubectl get albconfig alb -o yaml
~~~

In production using GitOps, changes must pass approved repositories/pipelines; never apply unreviewed manifests. If `dry-run` or `diff` fails, stop and fix rather than ignoring errors.

### 5.5. DNS and First Request

ALB exposes a **DNS name** in the console and Ingress status. For public domains, create a **CNAME** from the app domain to the ALB DNS name; never hardcode dynamic ALB IPs. You can test host-based routing **before updating DNS**:

~~~bash
ALB_DNS="REPLACE-WITH-ALB-DNS-NAME"
curl -i -H 'Host: shop.example.com' "http://$ALB_DNS/"

kubectl get ingress shop-web-ingress -n shop-demo -o wide
kubectl get svc shop-web-svc -n shop-demo -o yaml
kubectl get endpointslice -n shop-demo
~~~

With an **Intranet ALB**, run tests from an ECS/VPC or connected private network. Pointing public DNS to a private ALB does not grant Internet clients access.

### 5.6. Multiple Services on One Host, Path-Based Routing

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: shop-routes
  namespace: shop-demo
spec:
  ingressClassName: alb
  rules:
    - host: shop.example.com
      http:
        paths:
          - path: /api/orders
            pathType: Prefix
            backend:
              service:
                name: orders-svc
                port:
                  number: 80
          - path: /
            pathType: Prefix
            backend:
              service:
                name: shop-web-svc
                port:
                  number: 80
~~~

This routing example assumes **orders-svc** already exists in the same namespace. Ingress does not strip **/api/orders** from the URI sent to backends; if the app only serves **/**, configure ALB path rewrite and re-test. When rules overlap, verify **priority/order** rather than assuming YAML file order always governs execution.

Never put **admin.example.com** on a shared Internet ALB just because few people know the URL; internal APIs belong behind a dedicated **Intranet ALB** or strict access policies.

## 6. HTTPS, Certificates, Redirects, and TLS to Backends

### 6.1. Two Transport Security Hops

ALB can **terminate TLS** at the HTTPS 443 listener, then forward to Pods over HTTP, HTTPS, or gRPC per configuration. **HTTPS from browser to ALB does not automatically encrypt traffic from ALB to Pods.**

~~~text
Browser ── HTTPS/TLS ──> ALB:443 ── HTTP or HTTPS ──> Backend Pod
                ^                          ^
       Certificate on ALB          Actual backend-protocol
~~~

Alibaba Cloud ACK docs updated **12/10/2026** describe three certificate provisioning methods:

| Method | Where certificates live | When suitable |
| --- | --- | --- |
| **Automatic certificate discovery** | Certificate Management Service; matched by TLS host | Team manages certs centrally in cloud |
| **Kubernetes TLS Secret** | Secret of type `kubernetes.io/tls` in Ingress namespace | Cert-manager or pipeline manages certs in-cluster |
| **Certificates in AlbConfig** | Certificate ID from Certificate Management Service | Platform team pins certs directly on HTTPS listener |

With TLS Secrets, manage private keys, RBAC permissions, backup/renewal, and cluster encryption at rest. Never place certificate private keys in Git or public examples.

### 6.2. New ALBs Lack an HTTPS Listener by Default

When installed with **New**, **AlbConfig `alb`** normally has only **HTTP:80**. To enable HTTPS, update the existing `AlbConfig` to add listener 443:

~~~yaml
# spec.listeners excerpt, NOT a complete AlbConfig manifest.
spec:
  listeners:
    - port: 80
      protocol: HTTP
    - port: 443
      protocol: HTTPS
~~~

Execute:

~~~bash
kubectl get albconfig alb -o yaml
kubectl edit albconfig alb
kubectl get albconfig alb -o yaml
~~~

**Preserve `spec.config`** and existing listeners/certs/ACLs/logs. This snippet shows field placement only; never apply it as a standalone file or existing configs may be wiped. An HTTPS listener requires a compatible certificate; otherwise the controller errors or ALB fails to serve HTTPS.

### 6.3. Using a TLS Secret with Ingress

Assuming a valid certificate exists for **shop.example.com** on the admin workstation:

~~~bash
# Lab only; never commit private keys.
kubectl create secret tls shop-tls \
  --cert=shop-cert.pem \
  --key=shop-key.pem \
  -n shop-demo
~~~

HTTPS Ingress replacing the earlier HTTP Ingress:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: shop-web-ingress
  namespace: shop-demo
  annotations:
    alb.ingress.kubernetes.io/listen-ports: '[{"HTTP":80},{"HTTPS":443}]'
    alb.ingress.kubernetes.io/ssl-redirect: "true"
    alb.ingress.kubernetes.io/backend-protocol: "http"
    alb.ingress.kubernetes.io/healthcheck-enabled: "true"
    alb.ingress.kubernetes.io/healthcheck-protocol: "HTTP"
    alb.ingress.kubernetes.io/healthcheck-method: "GET"
    alb.ingress.kubernetes.io/healthcheck-path: "/"
spec:
  ingressClassName: alb
  tls:
    - hosts:
        - shop.example.com
      secretName: shop-tls
  rules:
    - host: shop.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: shop-web-svc
                port:
                  number: 80
~~~

**Meaning:**

- **listen-ports** attaches the Ingress to both HTTP 80 and HTTPS 443; both listeners must exist in `AlbConfig`.
- **ssl-redirect: true** redirects HTTP to HTTPS; per current Alibaba Cloud ALB Ingress docs, uses **HTTP 308**.
- **backend-protocol: http** tells ALB to talk HTTP to backends; the TLS cert protects only client→ALB.
- **tls.hosts** must match routing hosts, and **secretName** references a Secret in the same namespace.

In the lab, **update existing `shop-web-ingress`** instead of creating a second Ingress with overlapping host/path that causes rule priority conflicts.

### 6.4. Using Certificate Management Service

If certs live in **Certificate Management Service (CMS)**, use **automatic discovery** by matching hosts in `spec.tls` **without `secretName`**, or specify certificate IDs on the `AlbConfig` listener per docs. Pick one clear mechanism and check **precedence** if combining methods. CMS cert updates do not always take effect immediately without a reconcile event; check renewal/refresh docs for your version.

**Never enable public production HTTPS with self-signed certificates**, as browsers/clients reject untrusted CAs; self-signed certs belong solely in isolated labs.

### 6.5. HTTPS to Backends and HTTP/2 or gRPC

Annotation **alb.ingress.kubernetes.io/backend-protocol** supports **http**, **https**, and **grpc** depending on listener type. To use TLS from ALB to Pods:

1. Containers must actually listen on HTTPS on the right port.
2. Service `targetPort` and Ingress Service port must point to that port.
3. Set `backend-protocol: https`.
4. Set a health check protocol compatible with the backend.
5. Verify backend certificates, ALB TLS handling, SNI/trust behavior, and live network paths.

Do not assume an Ingress TLS Secret configures HTTPS inside your Spring Boot container. For gRPC, ALB enforces specific HTTPS listener, protocol, and gRPC health check rules; read docs rather than just changing an annotation string.

### 6.6. Verifying Certificates and Redirects

~~~bash
# Once DNS is valid:
curl -Iv https://shop.example.com/
curl -I http://shop.example.com/

# Inspect certificate served by ALB:
openssl s_client -connect shop.example.com:443 \
  -servername shop.example.com -showcerts
~~~

Confirm SAN matches the domain, chain/expiry, TLS versions, and that HTTP→HTTPS redirect creates no loops. **Never use `curl -k`** to ignore certificate errors during production verification.

Spring Boot backends may rely on **X-Forwarded-Proto, X-Forwarded-For, Host** to detect client scheme and IP; configure trusted proxies carefully. Never trust forwarding headers sent directly by clients unless ALB sanitizes/overwrites them per policy. Verify CORS, HSTS, Secure/SameSite cookies, and CSRF independently.

## 7. Two-Tier Health Checks: Kubernetes and ALB

### 7.1. Readiness Differs from ALB Health Checks

| Check | Performed by | Purpose | Signal |
| --- | --- | --- | --- |
| **Startup probe** | Kubelet | Give app time to initialize | Container startup |
| **Liveness probe** | Kubelet | Restart container when app is deadlocked | Process-level health |
| **Readiness probe** | Kubelet | Control whether Pod receives Service traffic | Endpoint Ready |
| **ALB health check** | ALB server group | Verify backend can serve traffic via ALB | Healthy/Unhealthy in ALB |

A Kubernetes **Running** Pod is not necessarily **Ready**, and a Ready Pod is not necessarily **Healthy** in ALB. A Pod might return HTTP 200 on readiness while ALB probes the wrong **path, method, host header, port, or protocol** and marks it Unhealthy.

### 7.2. Spring Boot Actuator Readiness Endpoint

For Spring Boot APIs, use **/actuator/health/readiness** and **/actuator/health/liveness** after adding Actuator and enabling health probes. Illustrative app config:

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info
~~~

Kubernetes Deployment using distinct probes:

~~~yaml
# Excerpt from spec.template.spec.containers[0] in Deployment.
containers:
  - name: orders-api
    image: registry.example.com/shop/orders-api:1.0.0
    ports:
      - containerPort: 8080
    startupProbe:
      httpGet:
        path: /actuator/health/liveness
        port: 8080
      periodSeconds: 5
      failureThreshold: 24
    readinessProbe:
      httpGet:
        path: /actuator/health/readiness
        port: 8080
      periodSeconds: 5
      failureThreshold: 2
    livenessProbe:
      httpGet:
        path: /actuator/health/liveness
        port: 8080
      periodSeconds: 10
      failureThreshold: 3
~~~

**Image `registry.example.com` is a placeholder**, and probes belong inside the full Deployment manifest. Depending on Spring Boot/Spring Security versions, endpoints may be secured; ensure **readiness returns 200 when ready**, never a login redirect or 401, and returns an error code when unready. Avoid tying liveness to RDS/OSS so tightly that an external outage restarts all containers simultaneously.

### 7.3. ALB Health Checks for APIs

An Ingress routing to `orders-svc` can declare:

~~~yaml
metadata:
  annotations:
    alb.ingress.kubernetes.io/healthcheck-enabled: "true"
    alb.ingress.kubernetes.io/healthcheck-protocol: "HTTP"
    alb.ingress.kubernetes.io/healthcheck-method: "GET"
    alb.ingress.kubernetes.io/healthcheck-path: "/actuator/health/readiness"
    alb.ingress.kubernetes.io/healthcheck-code: "http_2xx"
    alb.ingress.kubernetes.io/healthcheck-interval-seconds: "5"
    alb.ingress.kubernetes.io/healthcheck-timeout-seconds: "3"
    alb.ingress.kubernetes.io/healthy-threshold-count: "3"
    alb.ingress.kubernetes.io/unhealthy-threshold-count: "3"
~~~

These annotations configure the **ALB server group** per documentation. `healthcheck-enabled` may default to **false**, so enable and tune it explicitly when backends need specific checks. **ALB health checks** do not automatically copy Pod **readinessProbes**. When combining multiple Services/rules, verify annotation scope and actual server groups rather than assuming every route shares the same health config.

### 7.4. Balancing Probes with Startup Time

A Java app may take 20–60 seconds to initialize schemas/caches. Too-early liveness triggers restart loops. Too-sensitive ALB unhealthy thresholds drop backends during brief latency blips. Conversely, overly long intervals slow failover.

For every environment, establish:

- Application initialization / p99 startup duration.
- When a Pod is genuinely ready for traffic.
- Acceptable detection lag for ALB to pull unhealthy backends.
- In-flight connection drain time during scale-in/rolling updates.
- Minimum backend count and recovery time to meet SLOs.

In Kubernetes, **PodDisruptionBudget**, rollingUpdate `maxUnavailable/maxSurge`, readiness, and `preStop/terminationGracePeriodSeconds` reduce disruption. On ALB, **connection draining** and **slow start** complement them—neither replaces the other.

## 8. Canary Releases, Routing Priority, and Advanced Annotations

### 8.1. Canary Is Conditional Request Distribution

Suppose the shop team upgrades **orders-api v1 → v2**. Instead of shifting 100% of traffic immediately, create a **v2 Service** and a **canary Ingress** sharing the production Ingress's host/path. ALB splits traffic by header/cookie/weight per supported rules.

~~~mermaid
flowchart LR
    C["Client"] --> ALB["ALB listener 443"]
    ALB --> TEST{"Test header or canary condition?"}
    TEST -- "Test cohort" --> V2["orders-v2-svc"]
    TEST -- "Other" --> WEIGHT{"Canary weight?"}
    WEIGHT -- "10%" --> V2
    WEIGHT -- "90%" --> V1["orders-v1-svc"]
~~~

Per **ALB Ingress canary docs dated 23/06/2026**, condition evaluation priority is: **header → cookie → weight**. When combining header-based and weight-based canary rules, create **two separate canary Ingresses** rather than mixing header/cookie and weight rules in one Ingress.

### 8.2. Weight-Based Canary

Suppose the primary Ingress routes **api.example.com/api/orders** to **orders-v1-svc:80**. After deploying **orders-v2-svc** in the same namespace, add a canary Ingress:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: orders-canary-10
  namespace: shop-demo
  annotations:
    alb.ingress.kubernetes.io/canary: "true"
    alb.ingress.kubernetes.io/canary-weight: "10"
    alb.ingress.kubernetes.io/order: "3"
spec:
  ingressClassName: alb
  rules:
    - host: api.example.com
      http:
        paths:
          - path: /api/orders
            pathType: Prefix
            backend:
              service:
                name: orders-v2-svc
                port:
                  number: 80
~~~

**Mandatory requirements:** a production Ingress with the same host/path must exist, the canary Ingress sets **canary: "true"**, and the host **matches exactly**. With multiple canary rules, set **order** (1–1000, lower number = higher priority) to avoid behavior depending on name/namespace sorting.

**10% is a traffic distribution policy**, not a guarantee that exactly 1 in every 10 requests hits v2. Sticky sessions, retries, uneven client rates, and small sample sizes cause observed ratios to vary around 10%.

### 8.3. Header-Based Canary

To let QA test v2 before exposing it broadly to customers:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: orders-canary-qa
  namespace: shop-demo
  annotations:
    alb.ingress.kubernetes.io/canary: "true"
    alb.ingress.kubernetes.io/canary-by-header: "X-Release-Track"
    alb.ingress.kubernetes.io/canary-by-header-value: "qa"
    alb.ingress.kubernetes.io/order: "2"
spec:
  ingressClassName: alb
  rules:
    - host: api.example.com
      http:
        paths:
          - path: /api/orders
            pathType: Prefix
            backend:
              service:
                name: orders-v2-svc
                port:
                  number: 80
~~~

Test:

~~~bash
curl -i -H 'X-Release-Track: qa' https://api.example.com/api/orders
curl -i https://api.example.com/api/orders
~~~

Backends v1 and v2 should emit distinct response headers or log markers to verify routing. Since external callers can forge headers if v2 holds unreleased features, **header-based canary is not authorization**. Use it for traffic testing, never as a security boundary for sensitive features.

### 8.4. Cookie-Based Canary

Use annotation **canary-by-cookie** with cookie values **always** or **never** per documentation. For example, with cookie name **qa_track**, clients sending `always` route to canary per rule while `never` routes to baseline. Do not expect arbitrary cookies like **beta=true** to work if they violate the controller's expected value format.

### 8.5. Rollout and Rollback Workflow

| Stage | v2 traffic | Promotion criteria |
| --- | --- | --- |
| **Preparation** | 0% | v2 Pods Ready, compatible DB migration, health checks |
| **Internal QA** | Header/cookie | Functional, latency, and error rates clean |
| **Small canary** | e.g., 5–10% | Watch 4xx/5xx, p95/p99, CPU, and business metrics |
| **Larger canary** | e.g., 25–50% | Compare against v1, zero regressions |
| **Promotion** | 100% to v2 | Update production Ingress/Service safely |
| **Cleanup** | Remove canary Ingress | Clean up rule and old version after verification |

**Fast rollback** can start by setting `canary-weight` to **0**, removing header/cookie canary rules, or stopping v2, depending on state. If incompatible database schema changes already ran, setting weight to 0 **may not suffice**; prepare data migration/rollback plans too.

### 8.6. Other Operational Annotations

| Annotation / feature | Use when | Notes |
| --- | --- | --- |
| **alb.ingress.kubernetes.io/order** | Multiple overlapping rules | Lower number gets higher priority |
| **alb.ingress.kubernetes.io/backend-scheduler** | Pick weighted round-robin, least connections, or hash | Check differences among `wrr`/`wlc`/`sch`/`uch` |
| **alb.ingress.kubernetes.io/sticky-session** | Pin client to same backend via cookie | Does not replace shared session store |
| **alb.ingress.kubernetes.io/slow-start-enabled** | Avoid flooding newly started Pods | Monitor capacity and warm-up duration |
| **alb.ingress.kubernetes.io/connection-drain-enabled** | Finish active requests as Pod leaves server group | Coordinate with `preStop` and `terminationGracePeriodSeconds` |
| **alb.ingress.kubernetes.io/traffic-limit-qps** | Cap request rate on a forward rule | Does not replace per-user/token rate limits |
| **alb.ingress.kubernetes.io/rewrite-target** | Backend does not accept full path | Verify rewritten URI and query strings |
| **alb.ingress.kubernetes.io/enable-cors** | Browser cross-origin APIs | CORS is not authentication |
| **alb.ingress.kubernetes.io/backend-keepalive** | Reuse backend connections | Align idle timeouts and resets |

Supported fields, value ranges, and defaults evolve across controller versions. Before adding an annotation, **check the configuration dictionary**, verify ALB reconciliation succeeds, and monitor tests.

## 9. Securing ALB Ingress: From Internet to Pod

### 9.1. Threats and Defensive Layers

| Boundary | Threat | Controls |
| --- | --- | --- |
| **Client → Internet ALB** | API attacks, brute force, bots, weak TLS | HTTPS, WAF, ACL, rate limiting, logs, auth |
| **ALB listener → Pod/Node** | Exposed wrong backend port or SG | VPC/SG, NetworkPolicy, matching backend protocol |
| **Ingress/AlbConfig API** | Kubernetes users altering routes or exposing public ALBs | RBAC, admission policies, GitOps review |
| **Kubernetes TLS Secret** | Private keys read by unauthorized users | RBAC, encryption at rest, rotation |
| **App → RDS/OSS** | Container credentials leaked | RAM role/RRSA, least privilege, private endpoints |
| **App API authorization** | Users reading other users' data | Login, entitlement, ownership checks in app |
| **Monitoring/logging** | Tokens/cookies/PII leaked in logs | Masking, retention, access control |

**ALB Ingress routes and shields traffic, yet never replaces business authentication/authorization** inside Spring Boot. A host/path rule letting a request reach the right API does not prove the caller is allowed to view an order or personal data.

### 9.2. Intranet ALB for Internal Endpoints

Endpoints such as **admin APIs, internal services, metrics, or database proxies** should not go through an Internet ALB by default. An Intranet ALB has only private IPs by design, reachable over authorized VPC/VPN/CEN/Express Connect links. Still enforce network ACLs, Pod policies, and authorization: **private network does not equal trusted identity**.

In multi-team/namespace clusters, consider:

- Separate ALBs for internal vs. public domains.
- RBAC restricting who can edit **AlbConfig, IngressClass, Ingress, TLS Secrets**.
- Admission checks blocking unauthorized public Ingress creation.
- Namespaces and resource quotas to prevent contention.
- Security groups permitting only the ALB to reach Pod/Node backend ports.

### 9.3. Terway and NetworkPolicy

**Terway** supports Pod networking with ENIs and NetworkPolicy in supported modes; **Flannel** in ACK lacks equivalent NetworkPolicy enforcement. Therefore:

- With **Terway**, write policies letting Pods accept connections only from authorized ranges/peers, while checking **actual source IP behind ALB** and Pod VPC topology.
- With **Flannel**, lock down NodePort and node security groups; never expect NetworkPolicy to block traffic if the CNI lacks support.
- For Pod egress to RDS/OSS over VPC, configure policies and RAM cleanly instead of leaving full Internet egress open unnecessarily.

A syntactically valid NetworkPolicy with the wrong IP/source model can **block all ALB health checks**. Always test with live traffic before enforcing broad denies in production.

### 9.4. WAF and Rate Limiting

ALB offers a **WAF-enhanced** edition and Web Application Firewall integrations per supported plan, enabling managed rules, custom rules, and abuse protection. Still:

- WAF cannot tell whether a user purchased an item or owns a record.
- Rule-level ALB QPS caps are not equivalent to per-account/API-key rate limiting.
- Bot challenges can disrupt mobile apps, API clients, and synthetic health checks.
- CORS is **not** protection against server-to-server requests; non-browser clients ignore CORS.
- Log blocked requests separately from backend errors, with exception rules and rollbacks.

### 9.5. Managing Forwarding Headers and Client IPs

ALB can attach **X-Forwarded-For**, **X-Forwarded-Proto**, and related forwarding headers. Configure applications to trust forwarding headers only from trusted proxies, never trusting raw client-supplied IP headers. Across multi-hop chains (**CDN → WAF → ALB**), align trusted IP extraction across layers or security audits and rate limits will break.

Never log Bearer tokens/JWTs, auth cookies, or raw PII in access logs. Propagate a request ID/trace ID across ALB and backends for incident correlation.

## 10. Observability, ALB Access Logs, and Cost Control

### 10.1. Requests Traverse Multiple Layers, So Monitor Every Layer

~~~mermaid
flowchart LR
    A["Client request"] --> B["ALB access logs + CloudMonitor"]
    B --> C["Server group health/metrics"]
    C --> D["Service / Pod / HPA"]
    D --> E["Spring Boot application logs"]
    E --> F["RDS / OSS dependency metrics"]
    B -. "Trace ID" .-> E
~~~

When users see 5xx, pinpoint where it originated. **ALB 5xx** can come from zero healthy backends or timeouts; **backend 5xx** can stem from Spring Boot exceptions or RDS failures. A dashboard counting only total 5xx is insufficient.

| Signal | Source | Question to answer |
| --- | --- | --- |
| **ALB 4xx/5xx** | CloudMonitor/ALB metrics | Edge rejecting requests or missing backends? |
| **Backend HTTP status/latency** | ALB access logs, SLS | Which status code and latency did Pods return? |
| **Healthy/Unhealthy server count** | ALB server groups | Are healthy backends ready for traffic? |
| **Connection count, QPS, bytes** | ALB metrics | Traffic spike or DDoS/bot surge? |
| **Controller reconciliation errors** | Kubernetes events/controller logs | Did Ingress sync cleanly to ALB? |
| **Pod Ready, restarts, OOMKilled** | kubectl/ACK | Is the app genuinely healthy? |
| **EndpointSlice** | Kubernetes API | Did Service select the right Pods/ports? |
| **p95/p99 API latency** | APM/tracing/SLS | Is latency in ALB or app/RDS? |
| **Certificate expiration** | Certificate Management Service/Kubernetes | Is TLS nearing expiry? |
| **ALB fee/LCU/EIP traffic** | Billing, CloudMonitor | Did costs jump from traffic or rule count? |

### 10.2. SLS Access Logs and CloudLens for ALB

**Alibaba Cloud ALB** integrates with **Simple Log Service (SLS)** for access logs. Per ACK docs updated 24/06/2026, go to **ACK console → Operations → Log Center → Network Component Logs → ALB Ingress** to install the integration and view **CloudLens for ALB** dashboards with appropriate permissions.

An `AlbConfig` can specify **spec.config.accessLogConfig** with **logProject** and **logStore**; ALB Logstores follow documented naming conventions, e.g., starting with **alb_**. If the cluster already runs an SLS pipeline, avoid creating duplicate Logstores/Projects outside plan; bind the right role and permissions.

**ALB access logs record established HTTP/HTTPS requests only**, omitting failed TLS handshakes, dropped TCP connections, or port scans. If clients report TLS failures while access logs stay empty, inspect certificates, listeners, networking, WAF, and other metrics rather than assuming zero traffic arrived.

For security and cost:

- Log only necessary fields and mask tokens/sensitive query parameters.
- Configure SLS retention, lifecycle, and access controls per ops team.
- Verify IP/geo data complies with privacy policies.
- Include correlation/request IDs linking ALB logs to application logs.
- Alert on health drops, 5xx, latency spikes, traffic anomalies, and certificate expiration.

### 10.3. Verification Workflow with kubectl

~~~bash
# Kubernetes resources and events:
kubectl get ingress -A -o wide
kubectl get ingressclass -o wide
kubectl get albconfig -o yaml
kubectl describe ingress shop-web-ingress -n shop-demo
kubectl get events -n shop-demo --sort-by=.lastTimestamp

# Service discovery:
kubectl get svc -n shop-demo -o wide
kubectl get endpointslice -n shop-demo -o wide
kubectl get pods -n shop-demo -o wide
kubectl describe pod -n shop-demo -l app=shop-web

# Application logs in example:
kubectl logs deployment/shop-web -n shop-demo --tail=100
~~~

The controller is typically an **ACK managed add-on**. Exact namespace/deployment/pod names of the ALB Ingress Controller vary by add-on version; check the ACK console before running `kubectl logs` rather than guessing names or deleting components by mistake.

### 10.4. How ALB Billing Works

Per **ALB billing docs dated 20/08/2026**, pay-as-you-go charges include:

1. **ALB instance fee:** charged hourly while the instance exists, even with zero backends or zero traffic.
2. **LCU fee:** billed by Load Balancer Capacity Units across dimensions including **new connections, concurrent connections, data transfer, and rule evaluations**. For each listener, billing uses the highest-consumption dimension in the billing cycle rather than summing all four.
3. **Internet data transfer/EIP:** applies to **Internet ALB**; **Intranet ALB** has no ALB Internet transfer fee itself, though companion services still incur costs.
4. **WAF, certificates, SLS, tracing, backend ECS/ACK/ECI:** billed per enabled features and services.

Qualitative comparison:

| Architecture | Cost components to include |
| --- | --- |
| One shared public ALB for 3 Ingresses | One ALB instance fee, LCU by traffic/rules, Internet EIP |
| Three separate ALBs for 3 apps | Three ALB instance fees, per-instance LCUs, matching public EIPs |
| One Intranet ALB for internal APIs | Instance + LCU, no ALB Internet data transfer fee |
| Canary on same ALB | Adds rules/traffic and capacity; creates no extra ALB instance |
| Access logs enabled | SLS ingestion, storage, queries, retention per config |

**Ingress count does not directly multiply ALB instance fees** when Ingresses share one ALB, though extra forwarding rules and evaluations can increase LCU. Conversely, creating a separate ALB per Ingress multiplies instance fees without necessarily improving latency. Check budget/quotas before spinning up public lab ALBs; during cleanup, release only resources you own per approved plan.

### 10.5. Multi-AZ Operations

To minimize downtime during an AZ outage:

- Configure `AlbConfig` with **vSwitches across different AZs** supported by ALB.
- Spread node pools/Pod replicas across **multiple AZs** with proper topology spread/affinity.
- Ensure Pod requests/limits, HPA, and node pool headroom handle traffic from a lost AZ per HA targets.
- Use ALB health checks to eject unhealthy backends and Kubernetes readiness to pull unready Pods.
- Ensure RDS/OSS and external dependencies also meet HA targets.
- Rehearse rollouts, reboots, and node drains before trusting zero-downtime claims.

**A multi-AZ ALB cannot save a backend running on a single node.** HA must span every layer.

## 11. Diagnosing 404, 502, 503, 504, TLS, and Reconcile Failures

### 11.1. Quick Investigation Table

| Symptom | Possible cause | Verification step |
| --- | --- | --- |
| **Ingress created yet ALB has no rules** | Controller missing, wrong `ingressClass`, RAM API error | `kubectl get ingressclass/albconfig`, describe ingress, controller events |
| **Ingress ADDRESS blank** | `AlbConfig`/ALB not Ready or reconcile failed | `AlbConfig` status, ALB instance state, RAM permissions |
| **HTTP 404 from ALB** | Host header/path matches no forwarding rule | `curl` with exact Host; inspect listeners/rules/order |
| **HTTP 404 from app** | ALB routed properly yet backend lacks URI | App logs, path rewrite, endpoints |
| **HTTP 502** | Backend reset, port/protocol mismatch, container crash | ALB access logs, Pod logs, Service port/targetPort |
| **HTTP 503** | Zero healthy backends, empty server group | ALB health, EndpointSlice, readiness, node/pod status |
| **HTTP 504** | Slow backend or timeout | ALB request timeout, API latency, DB/network dependencies |
| **TLS handshake fail** | Missing HTTPS listener/cert, chain/SAN/TLS policy | `AlbConfig` listener 443, certificate validity, `openssl` |
| **HTTP redirect loop** | `ssl-redirect`, app/framework redirecting on wrong scheme | `curl -I` and `X-Forwarded-Proto` handling |
| **Flannel + ClusterIP doesn't work** | Service type unsupported by ALB Ingress | Check CNI; switch Service to `NodePort`/`LoadBalancer` |
| **Terway backend unreachable** | Pod SG/VPC IP/route or health check port | Pod IP/ENI, SG, vSwitch CIDR, ALB health |
| **Newly deployed app slow to become ALB Healthy** | Startup/readiness incomplete, ALB thresholds | Pod probes, ALB health logs, startup time |
| **Console ALB edits revert automatically** | Controller reconciles from `AlbConfig`/Ingress | Inspect Kubernetes manifests/source of truth |
| **Controller permission denied** | RAM role lacks ALB/VPC/SLB rights | IAM/ACK add-on grants and API errors |
| **Canary 10% behaves unexpectedly** | Missing `canary` annotation, host mismatch, order/cookie/header priority | Inspect all Ingresses and sample requests |
| **5xx during rolling deploy** | Missing connection draining/`preStop`, low replicas/capacity | Deployment strategy, ALB health/drain, Pod termination |
| **DNS resolves yet client cannot connect** | Intranet ALB, SG/firewall, missing listener | Test from VPC, check ALB network type and listeners |
| **ALB instance fees keep rising post-test** | ALB was not released | Resource ownership, `AlbConfig`, billing console |

### 11.2. Hop-by-Hop Isolation Workflow

When **https://api.example.com/api/orders** fails:

1. **DNS:** Does the domain resolve to the right ALB DNS? Is the ALB Internet or Intranet?
2. **TLS/listener:** Does the certificate match the host, is listener 443 active, and does HTTP redirect properly?
3. **Ingress:** Are host, path, `ingressClassName`, and priority annotations correct?
4. **ALB forward rule/server group:** Does a rule target the right Service with healthy backends?
5. **Service/EndpointSlice:** Are selector/port/targetPort right and Pods Ready?
6. **CNI/network:** Terway Pod IP or Flannel NodePort; do SGs/routes allow ALB connections?
7. **Application:** What status does the endpoint return—any DB/OSS error or Java exception?
8. **Monitoring:** What do ALB logs, metrics, SLS/APM, and traces reveal?

~~~mermaid
flowchart TD
    REQ["Failing request"] --> DNS{"DNS / reachability OK?"}
    DNS -- "No" --> NET["Check DNS, public/private ALB, VPC"]
    DNS -- "Yes" --> LISTEN{"TLS + listener OK?"}
    LISTEN -- "No" --> TLS["Cert, AlbConfig listener, redirect"]
    LISTEN -- "Yes" --> ROUTE{"Ingress host/path matches?"}
    ROUTE -- "No" --> RULE["IngressClass, rules, priority"]
    ROUTE -- "Yes" --> HEALTH{"ALB backend healthy?"}
    HEALTH -- "No" --> ENDPOINT["Service, EndpointSlice, CNI, probes"]
    HEALTH -- "Yes" --> APP["App logs, port, RDS, timeout"]
~~~

### 11.3. Example Health Check Mismatch

Suppose a Pod returns:

~~~text
GET /actuator/health/readiness → 200
HEAD /                         → 405
GET /api/orders                → 200
~~~

With ALB's default **HEAD /** health check, ALB marks the backend Unhealthy even though the API works. Set **healthcheck-method: GET** and **healthcheck-path: /actuator/health/readiness** on the Ingress rather than disabling health checks or allowing all HTTP status codes.

Another example: ALB sends **http** to a Service `targetPort: 8443` that expects TLS only. Backends reset connections producing 502; align **backend-protocol: https**, Service port, and TLS listener.

### 11.4. When Is the Fault in the Controller Rather Than ALB?

The controller is the control plane. If the controller crashes or lacks permissions, **new rules fail to sync**, while the existing ALB data plane keeps serving old configs. Do not judge whether ALB is down solely from controller Pod status; conversely, ALB returning 200 does not prove new manifests have reconciled.

Record controller versions and read release notes before upgrading. Prior to major changes, snapshot Kubernetes configs and verify Ingress/AlbConfig, ALB quotas, and rollback plans.

## 12. Lab Exercise: Exposing a Spring Boot API via ALB Ingress

### 12.1. Context and Requirements

The e-commerce team runs **shop-api** on ACK with two main entrypoints:

- **Web frontend** at **shop.example.com/**.
- **Orders API** at **api.example.com/api/orders**.

Requirements: HTTPS, two Pods across two AZs, readiness/ALB health checks, and a canary rollout for `orders-api` v2. Order data lives in private **ApsaraDB RDS**, images in **OSS**.

~~~mermaid
flowchart TB
    CUSTOMER["Customer browser"] --> DNS["Public DNS"]
    DNS --> ALB["Internet ALB:80/443, TLS, host/path"]
    ALB --> WEB["shop-web Service"]
    ALB --> API["orders Service v1/v2"]
    WEB --> WPODS["Frontend Pods AZ A/B"]
    API --> APODS["Spring Boot Pods AZ A/B"]
    APODS --> RDS["Private RDS"]
    APODS --> OSS["OSS"]
    ALB --> SLS["SLS access logs / CloudMonitor"]
    APODS --> APPLOG["Application logs / traces"]
~~~

**Creating live cloud resources is optional for learning.** Without cluster/budget, submit manifests, design tables, and expected test matrices. If using a live lab, operate strictly within **authorized** accounts/clusters/namespaces—never production.

### 12.2. Task A – Architectural Choices

Fill in the table:

| Decision | Reference lab choice | Rationale to explain |
| --- | --- | --- |
| Cluster | ACK managed, Terway or Flannel | Determines backend Service type |
| VPC | Dedicated lab VPC | Avoid overlap with on-premises CIDRs |
| vSwitches | Two ALB-supported AZs | ALB HA and capacity |
| ALB | Internet Standard; dedicated lab instance | Internet users must access it |
| Controller install mode | New or Existing | Is default AlbConfig/IngressClass already created? |
| IngressClass | `alb` | Binds the right AlbConfig |
| Web backend | ClusterIP on Terway, NodePort on Flannel | CNI compatibility |
| API backend | Separate Service | Path routes do not spawn Pods |
| TLS | Secret or CMS cert | Secret read permissions and renewal |
| Health check | GET readiness 2xx | Avoid redirects/401 |
| Canary | QA header and low weight | Rollback ready |
| Monitoring | CloudMonitor + SLS + app traces | Covers every hop |

Explain why a **multi-AZ ALB** is insufficient if all `orders-api` Pods sit on one node/AZ.

### 12.3. Task B – Inspect Add-Ons and Networking

1. In ACK console, verify controller is installed with a compatible version.
2. Inspect existing ALB instances/AlbConfig/IngressClass to avoid collisions.
3. Check whether cluster CNI at creation is **Terway** or **Flannel**.
4. Confirm two vSwitches span distinct AZs with valid routes and free IPs.
5. Identify whether ALB is public or private and record its DNS name.
6. Verify controller RAM permissions; never hardcode AccessKeys in Pods.

Observation commands:

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get ingressclass
kubectl get albconfig -o yaml
kubectl get ingress -A -o wide
~~~

**Passing outcome:** learner knows which ALB the controller manages, exact VPC/IngressClass, and required backend Service type.

### 12.4. Task C – HTTP Ingress for Sample App

1. Create the lab namespace and Section 5 Deployment/Service.
2. Adjust **Service type** if the cluster runs Flannel.
3. Deploy Ingress with **host `shop.example.com`** and **GET /** health check.
4. Wait for Pods **Ready** and ALB server group **Healthy**.
5. Test routing using an HTTP `Host` header before touching DNS.
6. Record status codes, responses, ALB DNS, Ingress, EndpointSlice, Pod labels, and ports.

Test matrix:

| Test | Input | Expected |
| --- | --- | --- |
| Correct host/path | Host `shop.example.com`, GET `/` | Returns 200 from demo app |
| Wrong host | Host `unknown.example.com`, GET `/` | Matches no rule; response depends on default listener |
| Wrong path | GET `/missing` | ALB forwards if Prefix `/`, backend returns 404/200 |
| Wrong Service selector | Simulate selector mismatch | Empty EndpointSlice, backend unhealthy |
| Terway/Flannel mismatch | ClusterIP used on Flannel | No valid backend routing |
| Pod not Ready | ReadinessProbe fails | Pod excluded from serving |

**Note:** With Prefix **/**, `/missing` still forwards to the backend. Never automatically blame ALB host/path rules for every 404; the response may come from the application.

### 12.5. Task D – HTTPS and Security

1. Prepare a trusted test cert for a domain you own (or self-signed **in lab only**).
2. Add HTTPS listener 443 in `AlbConfig` and configure certificate via Secret/CMS.
3. Update the existing Ingress to use HTTP + HTTPS and **ssl-redirect: true**.
4. Confirm HTTP returns **308** to HTTPS and HTTPS serves expected content.
5. Verify TLS chain, SAN/hostname, renewal, without `curl -k`.
6. Verify whether `backend-protocol` is HTTP or HTTPS and justify why.
7. Enable access logs/metrics within permissions; protect tokens/cookies in logs.

Write an explanation of **two-hop TLS** and why adding a TLS Secret to Ingress does not make Spring Boot Pods listen on HTTPS themselves.

### 12.6. Task E – Canary orders-api

Assume **orders-v1-svc** and **orders-v2-svc** exist in the same namespace:

1. Configure production Ingress routing **api.example.com/api/orders** to v1.
2. Create v2 canary Ingress matching header **X-Release-Track: qa**.
3. Send requests with and without the header; verify version markers in responses/logs.
4. Create a separate **canary-weight: 10** Ingress on the same host/path.
5. Send 100–500 test requests in lab (only with authorization and safe rate), tallying v1/v2 counts.
6. Increase weight based on metrics without ignoring error budgets.
7. Test rolling back weight to 0 and removing canary routes.

Results must explain why **header-based routing takes priority over weight**, and why 10% weight does not mean every batch of 10 requests sends exactly one to v2.

### 12.7. Task F – Fault Drills

| Scenario | Evidence to collect | Proposed action |
| --- | --- | --- |
| HTTPS listener 443 missing | `AlbConfig` listeners, Ingress TLS errors | Add valid listener/certificate |
| Backend Pod returns 401 on readiness | Pod probe, ALB health, Spring Security | Expose safe health probe endpoint |
| Flannel Service set to ClusterIP | CNI and Service type | Switch to NodePort/LoadBalancer |
| Ingress wrong class | IngressClass/AlbConfig/events | Fix `ingressClassName` |
| Pod crashing continuously | Pod events/logs, liveness/startup | Fix app startup/probes |
| Zero healthy backends | Server group, EndpointSlice, SG | Check network/protocol/ports/probes |
| v2 deploy spikes 5xx | v1/v2 error rates and canary rules | Drop weight, roll back, investigate |
| ALB console edit overwritten by Kubernetes | AlbConfig/Ingress source | Edit via GitOps/Kubernetes |
| Costs rise even with zero traffic | ALB instance, EIP, bill | Inspect idle instance fees |

### 12.8. Task G – Cost Accounting and Controlled Cleanup

Build a tracking table covering ALB instance-hours, LCUs, Internet EIP data transfer, WAF/SLS/certs, node/Pod costs, and test resources. Explain the differences between:

- **Sharing one ALB** across 3 Ingresses: incurs no extra instance fee merely for adding Ingresses.
- **Creating 3 ALBs**: multiplies instance fees while isolating blast radius.
- **Intranet ALB**: omits ALB Internet data transfer fees yet still bills instance/LCU fees.

**Clean up only when authorized and certain resources belong to your lab:** delete workload/Ingress manifests, check AlbConfig/ALB ownership, and release controller/ALB per procedure. **Never delete shared production `AlbConfig`**, which can release live ALBs. Verify billing afterward.

### Completion Criteria

The lab passes with a VPC/ALB/Ingress/Service/Pod diagram, accurate CNI/backend type choices, explainable YAML, verified HTTP/HTTPS/health checks (or well-reasoned expected results), header/weight canary with rollback, security checklist, logs/metrics, fault matrix, and cost breakdown.

## 13. Common Mistakes and Lessons Learned

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Creating Ingress without a controller | No ALB routes created | Verify ACK add-on/IngressClass |
| Confusing ALB Ingress Controller as traffic proxy | Investigating wrong data plane | Separate control plane/controller from ALB |
| Using Flannel with `Service type: ClusterIP` | ALB fails to forward properly | Use NodePort/LoadBalancer per docs |
| AlbConfig using two vSwitches in the same AZ | No true multi-AZ HA | Pick different AZs across supported zones |
| Using Basic ALB with ALB Ingress | Unsupported by controller | Use Standard or WAF-enhanced |
| Installing controller with `None` and skipping `AlbConfig` | Ingress has no ALB | Create matching `AlbConfig` + `IngressClass` |
| `IngressClass` points to wrong `AlbConfig` | Rules never sync | Check `parameters.name` and `ingressClassName` |
| Editing ALB console directly | Overwritten by controller | Manage `AlbConfig`/Ingress via GitOps |
| Choosing Internet ALB for internal APIs | Unnecessary exposure | Use Intranet ALB and auth/policies |
| Thinking Ingress TLS enables HTTPS automatically | Missing listener/cert | Add HTTPS 443 listener |
| Thinking client→ALB HTTPS encrypts ALB→Pod | Backend remains plaintext HTTP | Configure `backend-protocol` and Pod TLS |
| Readiness path blocked by Spring Security | ALB Unhealthy / 503 | Permit safe health endpoint for probes |
| Equating Pod Running = Pod Ready = ALB Healthy | 5xx when backend isn't ready | Check all three states independently |
| Mixing up Service `port` and `targetPort` | 502/503 | Check Service/EndpointSlice/Pod listening port |
| Expecting Ingress `Prefix` to strip path prefix | Backend returns 404 | Configure rewrite if needed |
| Canary missing `canary: true` | Overrides production rule | Set mandatory annotation |
| Mixing header and weight canary in one Ingress | Misrouting or conflicts | Split Ingresses by rule type |
| Ignoring rule priority | Route hijacked by another rule | Use `order` and test host/path |
| Using sticky session instead of session store | Sessions lost when Pods cycle | External session store or stateless auth |
| Omitting connection draining | In-flight requests reset | Combine drain, `preStop`, grace period |
| Not separating Ingress/AlbConfig permissions | Other teams expose public endpoints | Enforce RBAC, admission, code review |
| Omitting logs/budgets | Hard to trace 5xx, surprise bills | Enable SLS, CloudMonitor, Billing alerts |
| Deleting shared `AlbConfig` during lab cleanup | Can release real production ALB | Verify ownership before deleting |

## 14. Self-Check Questions

**1. How do Ingress and ALB Ingress Controller differ?**

Ingress is a Kubernetes resource declaring routing rules. ALB Ingress Controller watches rules and syncs them to ALB; the ALB data plane receives and forwards live requests.

**2. How do AlbConfig, IngressClass, and Ingress connect?**

`AlbConfig` configures the ALB instance/listeners. `IngressClass` sets `spec.controller = ingress.k8s.alibabacloud/alb` and `parameters.name` pointing to `AlbConfig`. Ingress sets `ingressClassName` pointing to `IngressClass`.

**3. Which listener does a controller-created ALB include by default?**

Normally **HTTP 80**. HTTPS requires adding listener 443 and a certificate.

**4. Why can't Flannel use ClusterIP as an ALB Ingress backend?**

Per ACK ALB Ingress capabilities, Flannel supports only **NodePort** or **LoadBalancer** Services; Terway can use ClusterIP when network conditions are met.

**5. Can an existing Basic ALB be used for ALB Ingress?**

No per current ACK docs; use an eligible **Standard** or **WAF-enhanced** ALB.

**6. Why can directly editing a forwarding rule in the ALB console stop working?**

ALB Ingress Controller reconciles from `AlbConfig`/Ingress and overwrites out-of-band changes made outside Kubernetes.

**7. Does Ingress create backend Pods or Services automatically?**

No. Pods/Deployments and Services must exist with valid selectors and ports.

**8. Which hop does an Ingress TLS Secret protect?**

Primarily client→ALB. ALB→Pod uses a separate HTTP/HTTPS `backend-protocol`; Pods must serve TLS themselves if end-to-end encryption is required.

**9. Are ALB health checks and Kubernetes readinessProbes the same?**

No. Kubelet marks Pods Ready; ALB evaluates backend server groups with its own probes. Align path, method, port, and status codes across both.

**10. When seeing 503, what should you inspect first?**

ALB server group Healthy count, Service EndpointSlice, Pod readiness, CNI/SG networking, and health check path.

**11. What priority order applies to header, cookie, and weight canaries?**

Per ALB Ingress docs: **header → cookie → weight**. Separate header/cookie rules from weight rules across distinct Ingresses in combined setups.

**12. Why doesn't a 10% canary send exactly 10 of 100 requests in every small sample?**

Traffic splitting is probabilistic/policy-driven and affected by sampling, sticky sessions, and client patterns—not a deterministic round-robin counter.

**13. Should CORS or WAF replace API authorization for orders?**

No. CORS is mainly a browser policy; WAF filters threat signatures. Order ownership checks belong inside the application.

**14. Is an Intranet ALB completely free?**

No. ALB instance and LCU fees still apply; only ALB Internet data transfer fees are omitted per network type.

**15. If Ingresses grow from 1 to 5, do ALB instance fees multiply by 5?**

No if all share one ALB; costs depend on ALB instance count, LCU usage, transfer, and add-ons.

**16. Is a two-AZ ALB sufficient for HA?**

No. Pods/nodes must also span multiple AZs with enough capacity, health checks, HA data dependencies, and rollback/DR plans.

## 15. Glossary

| Term | Definition |
| --- | --- |
| **ACK** | Alibaba Cloud Container Service for Kubernetes |
| **ALB** | Application Load Balancer, Layer 7 load balancer |
| **Ingress** | Kubernetes resource declaring HTTP(S) routing |
| **Ingress Controller** | Component reconciling Ingress to the data plane |
| **AlbConfig** | Alibaba Cloud custom resource managing ALB instances/listeners |
| **IngressClass** | Identifies controller and AlbConfig for an Ingress |
| **CRD** | Custom Resource Definition extending the Kubernetes API |
| **Listener** | ALB port/protocol accepting incoming requests |
| **Forwarding rule** | Host/path/condition rule routing requests |
| **Server group** | Backend pool health-checked and targeted by ALB |
| **Service** | Logical address/port selecting Kubernetes Pods |
| **EndpointSlice** | List of Pod endpoints backing a Service |
| **Terway** | Alibaba Cloud CNI supporting ENI-based Pod networking |
| **Flannel** | CNI using VPC routing in ACK |
| **NodePort** | Service exposing ports across Kubernetes nodes |
| **ClusterIP** | Service with cluster-internal logical IP only |
| **Ingress TLS Secret** | Secret storing TLS certificate/key for Ingress |
| **Certificate Management Service** | Alibaba Cloud certificate management service |
| **Backend protocol** | Protocol ALB uses to reach backends |
| **Readiness/Liveness/Startup** | Kubernetes probes tracking Pod health |
| **ALB health check** | Server group probe executed by ALB |
| **Canary** | Routing a subset of traffic to a new version |
| **Sticky session** | Keeping a client pinned to one backend via cookie |
| **Connection draining** | Completing active connections before removing a backend |
| **Slow start** | Gradually ramping traffic to newly added backends |
| **SLS** | Simple Log Service for access logs and analytics |
| **CloudMonitor** | Alibaba Cloud metrics and alerting service |
| **LCU** | Load Balancer Capacity Unit, ALB load billing unit |
| **WAF** | Web Application Firewall |
| **CNAME** | DNS record mapping one domain to another DNS name |
| **GitOps** | Managing deployment configs via source-controlled manifests |

## Official Reference Documentation

The documents below align with **2026 Alibaba Cloud** content. Controller behavior, annotations, listener/certificate limits, and pricing can change by cluster type, Region, and add-on version; re-verify at deployment time.

1. [ACK – Expose services with ALB Ingress](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/create-and-use-alb-ingress-to-expose-services-to-the-public).
2. [ACK – Install, upgrade and uninstall the ALB Ingress controller](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/manage-the-alb-ingress-controller-1).
3. [ACK – Configure ALB instances with AlbConfig](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-albconfigs-to-configure-alb-instances).
4. [ACK – ALB Ingress Configuration Dictionary](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/alb-ingress-configuration-dictionary).
5. [ACK – Configure HTTPS certificates for ALB Ingress](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-an-alb-ingress-to-configure-certificates-for-an-https-listener).
6. [ACK – Canary releases with ALB Ingresses](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-alb-ingresses-to-perform-canary-releases-1).
7. [ACK – Terway vs Flannel CNI](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/comparison-between-terway-and-flannel).
8. [ACK – ALB Ingress Controller release notes](https://www.alibabacloud.com/help/en/ack/product-overview/alb-ingress-controller).
9. [ACK – View ALB Ingress log dashboard](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/view-the-log-dashboard-of-alb-ingresses).
10. [ALB – Billing rules and load balancer capacity units](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-billing-rules).
11. [ALB – Access logs and SLS integration](https://www.alibabacloud.com/help/en/slb/application-load-balancer/access-logs).
12. [ALB – Internet vs Intranet network type](https://www.alibabacloud.com/help/en/slb/application-load-balancer/change-the-network-type-of-an-alb-instance).
13. [Kubernetes – Ingress concepts](https://kubernetes.io/docs/concepts/services-networking/ingress/).
14. [Spring Boot – Actuator endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html).

**Key takeaway:** **Ingress declares the route, the Controller syncs configuration, and ALB receives and forwards traffic.** Link **AlbConfig → IngressClass → Ingress → Service → Pods** properly, pick backend Services matching **Terway/Flannel**, configure **HTTPS and two-tier health checks** explicitly, manage changes via Kubernetes/GitOps, and monitor **ALB health, app errors, canary rollouts, and LCU costs** throughout the lifecycle.
