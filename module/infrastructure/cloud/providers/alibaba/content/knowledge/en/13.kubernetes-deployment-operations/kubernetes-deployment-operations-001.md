# Packaging Applications into Deployments and StatefulSets on Alibaba Cloud ACK

When migrating an application to **Alibaba Cloud Container Service for Kubernetes (ACK)**, two distinct questions must be answered: **how to package the program into a container image** and **which Kubernetes workload controller to choose to run and maintain the application**. A Spring Boot API is typically suited to a **Deployment** because its replicas are interchangeable. An application that requires a dedicated network identity and volume per replica may need a **StatefulSet**. Choosing the wrong controller can cause service disruption during rolling updates or loss of access to data after a Pod is replaced.

This lesson belongs to the **Kubernetes Deployment and Operations** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. The content connects building and operating applications on Alibaba Cloud with **ACK Managed**, **ECS node pools**, **Container Registry (ACR)**, **VPC**, **RAM/RBAC**, **OSS**, **RDS**, load balancing, observability, data safety, and cost.

> **Scope and assumptions:** This lesson uses ACK Managed with an Alibaba Cloud-supported Kubernetes version; examples create the **orders-lab** namespace in the Singapore region. Registry hostnames, image digests, databases, and resource IDs are **placeholders** and must be replaced before execution. Resource write/delete commands must only be run in an authorized lab cluster; do not apply them directly to production. StorageClass, CSI, feature gate, and PVC retention behavior depend on version and region and must be verified against the actual environment.

## 1. Learning Objectives

After completing this lesson, learners will be able to:

1. Build and version an **OCI container image** from an application, push the image to ACR, and configure ACK to pull images securely.
2. Distinguish between **Pod**, **ReplicaSet**, **Deployment**, **StatefulSet**, **Service**, **PVC/PV**, and **StorageClass**.
3. Write a Deployment for a stateless API with resources, probes, Service, rolling update, security context, and replica distribution.
4. Write a StatefulSet with a headless Service, ordinal hostnames, **volumeClaimTemplates**, and a StorageClass suitable for ACK.
5. Understand **RollingUpdate, Recreate, OnDelete, partition, readiness, PDB, HPA**, and rollout/rollback operations.
6. Distinguish between **Pod replacement**, **PVC retention**, and **replicated/backed-up data**; avoid equating StatefulSet with database HA.
7. Diagnose Pending, ImagePullBackOff, CrashLoopBackOff, VolumeAttachment, zone errors, and Unhealthy applications.
8. Build a production deployment checklist covering IAM/RAM, secrets, image supply chain, networking, observability, backup, and cost control.

## 2. Before Writing YAML: What State Does Your Application Have?

Both **Deployment** and **StatefulSet** manage a **desired set of Pods**, but each controller guarantees different properties.

| Question | Deployment | StatefulSet |
| --- | --- | --- |
| Are replicas completely interchangeable? | **Yes**, this is the typical case | Not necessarily; they often have distinct identities |
| Is the Pod name stable after Pod replacement? | **No**, Pod/ReplicaSet names may change | **Yes**, for example `web-0`, `web-1` |
| Is networking stable per replica? | Uses a shared Service; Pod IP may change | Can have fixed ordinal DNS via a **headless Service** |
| Does each replica need its own PVC? | Does not automatically create per-replica PVCs from a template | **volumeClaimTemplates** creates dedicated PVCs |
| Pod creation/deletion order? | Controller optimizes maintaining replicas, no ordering guarantee | **OrderedReady** by default, or **Parallel** as requested |
| Rolling update | Replaces ReplicaSets and Pods per maxSurge/maxUnavailable | Updates by ordinal, typically from highest to lowest |
| Automatically configures data replication? | **No** | **No** |
| Suitable use cases | Stateless API, web frontend, stateless consumer | Replicas needing dedicated identity/disk: brokers, self-managed databases, shards, stateful systems |

**Quick selection rule:** If long-term state is stored in **RDS, OSS, managed Redis, or NAS** and an API Pod can be deleted/recreated without business data loss, start with a **Deployment**. Choose **StatefulSet** only when replicas genuinely require **stable identity, dedicated attached storage, or ordered startup/updates**.

### 2.1 Controller Relationship Diagram

~~~mermaid
flowchart TB
  BUILD["Source code → Dockerfile → OCI Image → ACR"] --> DEV["Deployment"]
  BUILD --> STS["StatefulSet"]
  DEV --> RS["ReplicaSet"]
  RS --> APODS["orders-api Pod A/B/C interchangeable"]
  APODS --> SVC["ClusterIP Service → ALB Ingress"]
  STS --> BPODS["web-state-0, web-state-1 stable by ordinal"]
  BPODS --> HEAD["Headless Service → Pod DNS"]
  BPODS --> CLAIM["PVC per ordinal"]
  CLAIM --> CSI["ACK CSI → Cloud Disk / NAS PV"]
  SVC --> DB["RDS / OSS / data services"]
~~~

The **Kubernetes control plane** accepts manifests and stores state, controllers reconcile Pod counts, the scheduler selects nodes, and kubelet runs containers. **ACK Managed** operates the control plane, while the application team remains responsible for **images, resources, storage, Services, readiness, permissions, and data**.

## 3. Preparing the ACK and ACR Environment

### 3.1 Prerequisites

- An ACK Managed cluster in a usable state with a supported Kubernetes version.
- **kubeconfig** access granted via **RAM + Kubernetes RBAC**; operate only in authorized namespaces.
- Worker ECS node pools with suitable capacity; working VPC/vSwitch, CNI, security groups, DNS, and routes to the registry/DB.
- A private ACR repository; permissions to push images from CI and pull images from ACK.
- If using StatefulSet with Cloud Disk, **CSI components** installed/verified, an available StorageClass, and sufficient quota/capacity in the zone.
- Logging/monitoring policies, a budget, and a safe procedure to delete lab resources after practice.

Initial **read-only** commands:

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get namespace
kubectl get storageclass
kubectl get csidrivers
kubectl auth can-i create deployments -n orders-lab
kubectl auth can-i create statefulsets -n orders-lab
kubectl auth can-i create persistentvolumeclaims -n orders-lab
~~~

If the namespace does not exist yet, the **can-i** command may return different results depending on permissions/namespace. Always verify the context points to the right cluster before running any **apply** command.

### 3.2 Container Images and Registry

**Alibaba Cloud Container Registry (ACR)** supports storing and distributing OCI images. Recommended workflow:

1. Build from a **trusted base image** with a compatible JDK version.
2. Run tests, check software dependencies/CVEs, and perform secret scanning.
3. Apply a **version tag** and record the **sha256 image digest**; for production, pin the digest in the release manifest.
4. Push to ACR Enterprise Edition or an organization-approved repository.
5. Have ACK pull the image over a **private VPC endpoint** if supported, or over a controlled network path.
6. Record ImageId/digest, Git commit, and manifest revision for audit/rollback.

With **ACR Enterprise Edition**, ACK provides **aliyun-acr-credential-helper** to pull images using managed temporary credentials without manually entering passwords for each Pod. If that component cannot be used, use separately managed **imagePullSecrets**. Never hardcode registry passwords or AccessKeys in a Dockerfile or Git.

**2026 update note:** The credential-free add-on has limitations regarding legacy/new ACR Personal Edition and cross-region pulls. Starting **May 28, 2026**, the passwordless mechanism for ACR Personal Edition requires matching region configuration per published policy; do not assume every registry in every region can be pulled passwordlessly.

## 4. Packaging Spring Boot into an OCI Image

A container image should have the following properties: **reproducible build, minimal excess dependencies, non-root execution, logging to stdout/stderr, configuration from environment**, and no business state stored on the writable layer.

### 4.1 Multi-Stage Dockerfile Example

Assume the project is a Spring Boot application using **Maven Wrapper**, Java 21, and producing a single executable JAR after packaging.

~~~dockerfile
# Illustrative Dockerfile; replace base images with approved digests.
FROM eclipse-temurin:21-jdk AS build
WORKDIR /workspace

COPY .mvn/ .mvn/
COPY mvnw pom.xml ./
RUN chmod +x mvnw && ./mvnw -B -ntp dependency:go-offline

COPY src/ src/
RUN ./mvnw -B -ntp package

FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --from=build /workspace/target/*.jar /app/app.jar

USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

**Important condition:** The JAR wildcard must **match exactly one executable JAR**. If Maven produces multiple JAR files, configure a specific artifact output; this exercise does not assume every Maven project builds out of the box. Include a **.dockerignore** excluding `.git`, `target`, secret files, and unnecessary artifacts. In production, pin scanned base-image digests, control dependency download permissions, and avoid writing files to the system root.

### 4.2 Spring Boot Health Probes

If using Spring Boot Actuator, expose the probe endpoints:

~~~properties
server.port=8080
management.endpoint.health.probes.enabled=true
management.endpoints.web.exposure.include=health,info
management.endpoint.health.show-details=never
~~~

Default paths if no custom management context path is configured:

~~~text
GET /actuator/health/liveness   → 200 if the JVM/app is still operating
GET /actuator/health/readiness  → 200 if the app is ready to receive requests
~~~

- **Liveness** detects whether the process needs restarting; avoid coupling shared dependencies like RDS to liveness, which would cause all API Pods to restart together during a brief DB glitch.
- **Readiness** reflects actual ability to serve requests; it should account for startup delay, check essential dependencies, and avoid exposing internal details.
- **Startup probe** is for Java applications that require warm-up: it prevents liveness from killing the container while caches are still building or schemas are migrating.

### 4.3 Build and Push (Commands with Placeholders Replaced)

~~~bash
# Run on a workstation/CI authorized for the repository and Docker daemon.
docker build -t orders-api:1.0.0 .
docker run --rm -p 8080:8080 orders-api:1.0.0

# Log in to ACR using an organization-approved method.
# Do not place passwords directly in shell history.
# docker login <real-acr-registry>

docker tag orders-api:1.0.0 <real-acr-registry>/orders/orders-api:1.0.0
docker push <real-acr-registry>/orders/orders-api:1.0.0

# Before production, inspect the digest and save the release manifest.
docker image inspect <real-acr-registry>/orders/orders-api:1.0.0
~~~

Hostnames inside **<...>** are **placeholders** only, not literal commands to run as-is. Use the ACR address shown in the Console and verify the repository/namespace matches the right region. A successfully pushed image does not guarantee Pods can pull it if there is a **VPC network issue, RAM issue, registry authentication failure, or architecture mismatch**.

## 5. Deployment: Running a Stateless API Across Replicas

**Deployment** is a controller that manages **ReplicaSets** and interchangeable Pods, suitable for a Spring Boot API whose session/data state is externalized to Redis, RDS, OSS, or appropriate storage services.

For example, place **orders-api** behind an internal Service, and have ALB/Ingress route traffic to that Service. Do not assign a dedicated public IP to each Pod.

### 5.1 Namespace and ServiceAccount

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: orders-lab
  labels:
    app.kubernetes.io/part-of: orders
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-api
  namespace: orders-lab
automountServiceAccountToken: false
~~~

The ServiceAccount above **has no permission to call the Kubernetes API** by default and **does not automatically grant RAM permissions for OSS**. If the application needs to access OSS from a Pod, integrate **RRSA/workload identity** per ACK documentation and adjust token mounting as needed; never grant `cluster-admin` to a Pod.

### 5.2 Deployment Manifest

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: orders-lab
  labels:
    app: orders-api
spec:
  replicas: 3
  revisionHistoryLimit: 5
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
        app.kubernetes.io/version: "1.0.0"
    spec:
      serviceAccountName: orders-api
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 40
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: orders-api
      containers:
        - name: api
          image: <real-acr-registry>/orders/orders-api:1.0.0
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: "ack"
            - name: MANAGEMENT_ENDPOINT_HEALTH_PROBES_ENABLED
              value: "true"
            - name: DB_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: orders-db
                  key: password
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              cpu: "1"
              memory: "1Gi"
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            failureThreshold: 3
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: tmp
              mountPath: /tmp
      volumes:
        - name: tmp
          emptyDir:
            sizeLimit: 512Mi
~~~

This is a **near-production manifest that requires adaptation**: replace the registry, provision the **orders-db Secret** through an approved secrets management system before deploying, configure the proper DB connection, and verify the image can run non-root and write to `/tmp`. You can remove **DB_PASSWORD** if the service does not use RDS in the lab. **Never commit real passwords to Markdown/Git.** If two zones are unavailable, the topology spread in this example is best-effort (**ScheduleAnyway**) and does not guarantee replicas are distributed across two zones.

### 5.3 Service: A Stable Address in Front of Multiple Pods

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: orders-lab
spec:
  type: ClusterIP
  selector:
    app: orders-api
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
~~~

The **ClusterIP** Service provides an internal DNS name:

~~~text
orders-api.orders-lab.svc.cluster.local:80
          → Ready Pod endpoints
          → containerPort 8080
~~~

**A Service does not automatically create a public endpoint.** To expose HTTP(S) to the Internet via ACK, integrate the **ALB Ingress Controller**, IngressClass/AlbConfig, or an appropriate load balancer/service per ACK documentation; TLS certificates, security groups, DNS, and ingress policies must be configured. Do not attach NodePort/LoadBalancer to every workload when only internal traffic is needed.

### 5.4 Why Not Store Uploaded Files Inside a Deployment Pod?

A Deployment can replace an **orders-api Pod** at any time. A container's writable filesystem or `emptyDir` **does not persist after the Pod is deleted**. Store images, invoices, and user files in **OSS**; store transactional data in **RDS**; and use **Redis/managed cache** for sessions if needed. Attaching a shared PVC to a Deployment does not automatically solve RWO, concurrency, or consistency issues, especially when replicas span multiple nodes or zones.

## 6. Creating, Observing, and Rolling Back a Deployment

After replacing placeholders and provisioning dependencies, deploy to the **lab** cluster:

~~~bash
# Run after confirming the right kubeconfig context and lab namespace.
kubectl apply -f orders-namespace.yaml
kubectl apply -f orders-deployment.yaml
kubectl apply -f orders-service.yaml

kubectl -n orders-lab get deploy,rs,pods,svc -o wide
kubectl -n orders-lab rollout status deployment/orders-api --timeout=10m
kubectl -n orders-lab describe deployment orders-api
kubectl -n orders-lab get events --sort-by=.metadata.creationTimestamp
~~~

Kubernetes reporting `apply` succeeded only means the **desired state was accepted**; it does not guarantee the image pulled, readiness passed, ALB routing is correct, or the database is working.

### 6.1 Updating Images and RollingUpdate Strategy

In the example Deployment:

- **replicas = 3**
- **maxUnavailable = 0:** does not allow the controller to intentionally drop Available Pods below 3 during a normal rollout.
- **maxSurge = 1:** allows creating 1 extra temporary Pod, so capacity for up to **4 Pods** is required during replacement.
- **minReadySeconds = 10:** a Pod must remain Ready for 10 seconds before being counted as Available.
- **progressDeadlineSeconds = 600:** if the rollout makes no progress within 600 seconds, the Deployment gets the `ProgressDeadlineExceeded` condition; the controller **does not automatically roll back** solely because of this condition.

Example sequence:

~~~text
v1: 3 Pods Available
      │ update image v2
      ▼
New v2 Pod created (surge 1)
      │ startup + readiness + minReadySeconds met
      ▼
1 old v1 Pod deleted in a controlled manner
      │ repeat 3 times
      ▼
v2: 3 Pods Available
~~~

If the cluster **runs out of quota/IPs/vCPU**, the v2 Pod may stay Pending and the rollout pauses. Fix capacity properly instead of simply lowering `maxUnavailable` or removing readiness probes to rush the rollout.

### 6.2 Rollout and Rollback

~~~bash
# Read-only status inspection commands.
kubectl -n orders-lab rollout history deployment/orders-api
kubectl -n orders-lab rollout status deployment/orders-api --timeout=10m
kubectl -n orders-lab get pods -l app=orders-api -o wide

# Resource-modifying operation: use only in lab or approved changes.
kubectl -n orders-lab set image deployment/orders-api \
  api=<real-acr-registry>/orders/orders-api:1.0.1

# If a release fails, revert to the previous template revision (if retained).
kubectl -n orders-lab rollout undo deployment/orders-api
~~~

In production, prefer updating **manifests in Git/Helm/GitOps** and rolling out synchronously; if an operator runs **kubectl set image** directly, the next GitOps reconciliation may overwrite it. A Deployment rollback **only restores the Pod template** from retained revision history; it **does not roll back schema/database migrations**, OSS objects, or external side effects.

### 6.3 What Roles Do HPA and PDB Play?

HPA adjusts the **replica count** of a Deployment based on CPU or other metrics, while a node autoscaler adds ECS nodes when the scheduler lacks capacity. HPA does not create vCPU on a node by itself.

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: orders-api-hpa
  namespace: orders-lab
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: orders-api
  minReplicas: 3
  maxReplicas: 12
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: orders-api-pdb
  namespace: orders-lab
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: orders-api
~~~

**HPA** requires CPU metrics/metrics-server and resource requests. **PDB** limits **voluntary evictions** (such as node drains) but **does not prevent unexpected failures and does not control RollingUpdate**. Do not let GitOps constantly fight HPA over `replicas`; establish a single owner for the `replicas` field.

## 7. StatefulSet: Identity, Ordering, and Persistent Storage

A **StatefulSet** manages Pods with an **ordinal** in their names, such as **web-state-0** and **web-state-1**. When a Pod is deleted and recreated by the controller, it retains the **same ordinal and corresponding PVC** instead of receiving a brand-new identity like in a Deployment.

Three core properties:

1. **Stable network identity:** Each Pod has a predictable name and is addressable via DNS through a **headless Service**.
2. **Stable storage:** Declaring **volumeClaimTemplates** creates **a dedicated PVC per Pod** and reattaches that PVC when the Pod is recreated.
3. **Ordered operations:** The default **OrderedReady** mode controls Pod creation, deletion, and update order; **Parallel** is available for certain scaling scenarios, though it does not change the underlying data semantics.

**StatefulSet does not automatically perform replication, leader election, database failover, quorum, or backups.** Running two database replicas without configuring the database's own replication/consistency protocol can still result in **two separate data stores**, not an HA system.

### 7.1 What Is a Headless Service?

With a standard **ClusterIP** Service, clients connect to a virtual IP and Kubernetes distributes traffic across endpoints. A **Headless Service** sets **clusterIP: None** so DNS can return the individual Pod addresses rather than a single load-balancing virtual IP.

~~~text
StatefulSet: web-state
Headless Service: web-state
Namespace: orders-lab

Pod 0:
  Name: web-state-0
  DNS: web-state-0.web-state.orders-lab.svc.cluster.local

Pod 1:
  Name: web-state-1
  DNS: web-state-1.web-state.orders-lab.svc.cluster.local
~~~

A headless Service allows a node to locate a **specific peer**, such as a database replica needing to talk to a specific ordinal. DNS records may only be published when a Pod is **Ready**, unless **publishNotReadyAddresses** is enabled for bootstrap peer discovery needs. **A stable DNS name does not mean the Pod IP is immutable**; a recreated Pod can still receive a new IP.

### 7.2 Reading a StatefulSet Manifest Layer by Layer

| Field | Purpose | Consequence If Misconfigured |
| --- | --- | --- |
| **spec.serviceName** | Links to the headless Service for network identity | Ordinal DNS names will not resolve as expected |
| **spec.replicas** | Desired number of Pods | Volume/PVC count and costs may increase |
| **spec.podManagementPolicy** | `OrderedReady` (default) or `Parallel` for scaling | Incorrect expectations around startup ordering |
| **spec.selector** | Matches Pods belonging to the StatefulSet | Mismatched selector/labels prevent proper controller management |
| **spec.updateStrategy** | `RollingUpdate` or `OnDelete` | Image changes may roll out unexpectedly |
| **spec.volumeClaimTemplates** | Per-ordinal PVC template | No persistent disk or failure to bind |
| **storageClassName** | Selects provisioner/disk tier and zone semantics | Pending Pods, missing disks, attach errors |
| **accessModes** | How Pods/nodes use the volume | Mount conflicts or wrong sharing model |

## 8. Deploying a StatefulSet with Cloud Disk on ACK

To observe **dedicated PVCs and stable identity**, we create an **Nginx StatefulSet lab**. This is a **storage mechanism demo**, not a production database or content replication system. Each Pod has a distinct index file on ESSD; when the StatefulSet replaces a Pod, the file is preserved through the ordinal's PVC.

### 8.1 Choosing a StorageClass Before Creating Volumes

In ACK, cloud disks are managed via **CSI**. Common StorageClasses include:

| StorageClass | Typical Behavior | Notes |
| --- | --- | --- |
| **alicloud-disk-topology-alltype** | Selects topology-compatible disk types, uses **WaitForFirstConsumer** | Suitable for multi-zone clusters to reduce zone mismatches |
| **alicloud-disk-essd** | ESSD, typically PL1 | Must check disk inventory, minimum capacity, and zone |
| **Custom StorageClass** | Allows configuring type, zone policy, reclaimPolicy, binding mode | Verify CSI/provisioner settings against your ACK version |

According to ACK documentation as of **August 27, 2026**, **alicloud-disk-topology-alltype** is recommended in multi-zone scenarios because it evaluates placement before provisioning the disk. Default ESSDs may require a minimum capacity of **20 GiB**. Do not assume the example StorageClass name exists on every cluster; run **kubectl get sc** first.

Two frequently confused concepts:

- **VolumeBindingMode = WaitForFirstConsumer:** A PVC can stay **Pending before a Pod is scheduled**; this is not necessarily an error. The scheduler picks a node first, and then CSI provisions the disk in a compatible zone.
- **ReclaimPolicy = Delete/Retain:** Determines what happens to the PV/disk **when the PVC is deleted**, not when a single Pod is deleted. Always inspect the actual PV.

**Cloud Disks are typically zone-local.** If a Pod from zone A is rescheduled onto a node in zone B while its disk remains in zone A, volume attachment can fail. WaitForFirstConsumer prevents mismatch during **initial provisioning**, but it does not turn a zonal disk into a volume mountable across all zones after a failure. Cross-zone data HA requires **application-level replication or storage capable of cross-zone availability**, not just more replicas.

### 8.2 Headless Service and StatefulSet YAML

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: web-state
  namespace: orders-lab
spec:
  clusterIP: None
  selector:
    app: web-state
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: web-state
  namespace: orders-lab
spec:
  serviceName: web-state
  replicas: 2
  podManagementPolicy: OrderedReady
  updateStrategy:
    type: RollingUpdate
  selector:
    matchLabels:
      app: web-state
  template:
    metadata:
      labels:
        app: web-state
    spec:
      initContainers:
        - name: initialize-index
          image: busybox:1.36
          command: ["sh", "-c"]
          args:
            - |
              if [ ! -f /data/index.html ]; then
                printf 'Stateful pod %s\n' "$HOSTNAME" > /data/index.html
              fi
          volumeMounts:
            - name: data
              mountPath: /data
      containers:
        - name: nginx
          image: nginx:1.27-alpine
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              cpu: "500m"
              memory: "256Mi"
          volumeMounts:
            - name: data
              mountPath: /usr/share/nginx/html
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes: ["ReadWriteOnce"]
        storageClassName: alicloud-disk-topology-alltype
        resources:
          requests:
            storage: 20Gi
~~~

**Limitations of the lab manifest:**

- **busybox** and **nginx** images may need Internet access; use NAT/registry mirror or push vetted images to ACR and update the image references. Pin digests and use hardened non-root images in production.
- The init container only creates **index.html if the file does not already exist**, demonstrating persistence. Each Pod has its **own separate file/volume** and does not synchronize content with the other Pod.
- The Nginx demo uses default container privileges to avoid introducing extra filesystem permission requirements in the exercise; **do not treat this security context as a production standard**.
- Two cloud disk PVCs can incur charges even if Pods are stopped. Each PVC requests **20 GiB**, requiring at least **40 GiB** of storage capacity before snapshots and metadata.
- If the StorageClass above does not exist or CSI is unsupported in the cluster, update it to a StorageClass approved by your administrator.

### 8.3 Observing Pods, PVCs, and DNS

~~~bash
# Run only in the lab namespace after reviewing the manifest and disk costs.
kubectl apply -f web-statefulset.yaml

# Read-only commands.
kubectl -n orders-lab get statefulset,services,pods,pvc -o wide
kubectl -n orders-lab get pod web-state-0 -o wide
kubectl -n orders-lab get pod web-state-1 -o wide
kubectl -n orders-lab get pvc
kubectl get pv
kubectl get storageclass alicloud-disk-topology-alltype -o yaml
kubectl -n orders-lab describe pod web-state-0
~~~

If everything succeeds, you will observe:

~~~text
web-state-0                  -> PVC data-web-state-0 -> one PV/cloud disk
web-state-1                  -> PVC data-web-state-1 -> another PV/cloud disk
Headless Service web-state   -> DNS pointing to published Pods
~~~

### 8.4 Proving Data Persists Across Pod Replacement

**Only in the lab, with permission to modify Pods:**

~~~bash
# Write data to replica 0's volume.
kubectl -n orders-lab exec web-state-0 -- \
  sh -c 'printf "Value from Pod 0 after running\n" > /usr/share/nginx/html/index.html'

# Read the data back.
kubectl -n orders-lab exec web-state-0 -- \
  cat /usr/share/nginx/html/index.html

# Delete ONLY one Pod in the lab; the StatefulSet controller will recreate it.
kubectl -n orders-lab delete pod web-state-0

# Wait for the new Pod with the same ordinal to appear and become Ready, then read again.
kubectl -n orders-lab get pods -l app=web-state -w
kubectl -n orders-lab exec web-state-0 -- \
  cat /usr/share/nginx/html/index.html
~~~

Expected result: **The new web-state-0 Pod reattaches PVC data-web-state-0**, and the modified content remains intact as long as the disk/PVC and attach flow succeed. If the init script always overwrote `index.html`, the test would fail to prove persistence, which is why the manifest skips writing when the file already exists.

**This is not a disaster recovery test.** If the cloud disk is deleted due to ReclaimPolicy or an entire zone becomes unavailable, recreating the Pod cannot recover lost data. Testing DR requires snapshots/backups, cross-zone application replication, and restore drills.

## 9. StatefulSet Updates, Scaling, and PVC Retention

### 9.1 RollingUpdate and OnDelete

| Strategy | What Happens | When to Use |
| --- | --- | --- |
| **RollingUpdate** (default) | Controller replaces Pods in **reverse ordinal order (highest to lowest)**, waiting for each new Pod to be Running/Ready before continuing | Workloads that support controlled updates and peer protocols tolerate rolling restarts |
| **OnDelete** | Editing the Pod template **does not automatically replace old Pods**; operators manually delete each Pod to pick up the new template | When manual control over exact member replacement order and timing is required |
| **Partitioned RollingUpdate** | Only Pods with ordinal **≥ partition** receive the new template | Canary rollout on a subset of members |

Example: A StatefulSet has 3 Pods with ordinals **0, 1, 2**. Setting **partition = 2** means when the image changes, only Pod **2** updates while ordinals 0 and 1 stay on the old version. To roll out further after testing, step down `partition` following an approved change process. If a StatefulSet gets stuck because a new Pod fails to become Ready, **reverting the Pod template alone may not recover the broken Pod**; you may need to delete the failing Pod in a controlled manner after fixing the issue, per Kubernetes guidance.

### 9.2 Scale-In Does Not Delete PVCs by Default

~~~text
StatefulSet with 3 replicas:
  web-state-0 -> data-web-state-0
  web-state-1 -> data-web-state-1
  web-state-2 -> data-web-state-2

Scale from 3 to 2 (default Retain):
  Pod web-state-2 is deleted
  PVC data-web-state-2 is retained

Scale back to 3:
  Pod web-state-2 can reuse the old PVC.
~~~

**By default, deleting a StatefulSet or scaling it in does not automatically delete PVCs created from volumeClaimTemplates.** This protects data, but it also means **cloud disks continue incurring charges** if left uncleaned.

Kubernetes now provides **persistentVolumeClaimRetentionPolicy** to specify whether PVCs are **Retained or Deleted** upon **StatefulSet deletion** or **scale-in**. This field is stable in Kubernetes **1.32+**, though you must verify ACK version/feature support. **Do not blindly enable `Delete` in environments with business data**; if a PVC is deleted and its PV has `ReclaimPolicy=Delete`, the underlying cloud disk can be irrecoverably deleted without a snapshot.

### 9.3 ReadWriteOnce vs. ReadWriteMany

- **ReadWriteOnce (RWO):** The volume can be mounted read-write by **one node** at a time; it does not guarantee only a single Pod cluster-wide can access it if multiple Pods are scheduled on the same node.
- **ReadWriteOncePod (RWOP):** Restricts read-write access to **a single Pod**, requiring compatible Kubernetes/CSI versions; do not assume it replaces RWO without checking support.
- **ReadWriteMany (RWX):** Suitable for certain shared filesystems like **NAS** when multiple Pods must mount concurrently; do not assume RWO ESSD Cloud Disks support RWX.
- **emptyDir:** Data lives only for the **Pod's lifetime** and does not survive Pod replacement.
- **OSS:** Object storage, not a drop-in replacement for a POSIX filesystem or transactional database; use the SDK or CSI/mount within actual feature and performance limits.

**StatefulSet is an orchestration mechanism for identity and volumes, not a substitute for database consistency logic.** For production MySQL/PostgreSQL/Redis, prefer **RDS/managed Redis** where appropriate; if self-hosting on ACK, you need an operator/replication, leader election, backups, and DR.

## 10. Security, Data, and Scheduling in ACK

### 10.1 Container Images and Runtime

1. Use a private ACR repository, scan for CVEs, and pin image digests; avoid using the **latest** tag in production.
2. Prefer minimal images running as non-root, without requesting `privileged` or `hostPath` unless strictly necessary.
3. Set appropriate requests/limits to avoid **OOMKilled** or excessive CPU throttling.
4. Assign a dedicated ServiceAccount per workload with **least-privilege RBAC**; runtime Pods rarely need permissions to modify Deployments or Secrets.
5. Avoid logging passwords, tokens, signed URLs, or customer data to stdout; classify SLS logstores and retention policies.

### 10.2 Access to OSS/RDS and Secrets

| Requirement | Recommended Approach | Avoid |
| --- | --- | --- |
| Pull private ACR image | Credential-free component/managed pull or managed `imagePullSecret` | Hardcoding registry passwords in Pod manifests |
| Access OSS API | **RRSA/STS** or ACK-supported workload identity with narrow RAM policies | Granting `AdministratorAccess` to the entire cluster's node role |
| RDS password | Secret management/KMS/CSI integration or RBAC-restricted Secret | Putting passwords in ConfigMaps or Dockerfiles |
| Non-sensitive config | ConfigMap or env vars | Baking fixed production URLs into the base image |
| Kubernetes API | Namespace Role/RoleBinding and dedicated ServiceAccount | Assigning `cluster-admin` to every Pod |

**Kubernetes Secrets in YAML are not securely encrypted just because they use Base64**; Base64 is only an encoding. Use proper secret management, encryption at rest, RBAC, and auditing per cluster policy. With RRSA, **do not blindly disable service account token projection**; configure it per add-on guidelines so the application receives temporary credentials.

### 10.3 Networking, Zones, and Resilience

- Multi-zone **Deployment**: use `topologySpreadConstraints`/anti-affinity and node pools across multiple vSwitches; ensure sufficient capacity in each zone.
- StatefulSet with **zonal disks**: keep Pods in the disk's zone; use a topology-aware StorageClass; inspect **VolumeAttachment** and scheduler events during rescheduling.
- **RDS/OSS/NAS**: verify private endpoints, security groups, DNS, and egress; never expose a DB publicly just to work around a Pod connectivity issue.
- **NetworkPolicy** depends on CNI/ACK mode; do not assume every cluster enforces it out of the box.
- **ALB Ingress** is a separate component; ClusterIP/headless Services do not automatically provision a public load balancer.

## 11. Operations: Safe Release Workflow

### 11.1 From Code to Production

~~~mermaid
flowchart LR
    G["Git commit"] --> B["CI build + tests"]
    B --> S["Image scan + sign"]
    S --> A["Push ACR + save digest"]
    A --> M["GitOps / Helm manifest update"]
    M --> R{"Workload type"}
    R -->|Stateless| D["Deployment RollingUpdate"]
    R -->|Stable identity/storage| ST["StatefulSet controlled rollout"]
    D --> O["Readiness + ALB + app monitoring"]
    ST --> P["PVC/peer state + backups + monitoring"]
    O --> V["SLO gates + finalize"]
    P --> V
~~~

### 11.2 Deployment Release Checklist

- [ ] Image is pinned by digest or immutable version tag with attestation.
- [ ] CI tests, SAST/dependency scans, and image vulnerability scans PASS.
- [ ] Manifest defines resources, probes, ServiceAccount/RBAC, and PDB where appropriate.
- [ ] Network, ACR pull, RDS, and OSS connectivity verified.
- [ ] ALB health, CPU/memory, request success/p95/p99, and log alerts are ready.
- [ ] Sufficient capacity exists for `maxSurge`; `maxUnavailable` matches SLO.
- [ ] Schema migrations are **backward compatible** with both old and new app versions during the rolling update window.
- [ ] Previous manifest/image version is retained for rollback and RTO targets are agreed upon.

### 11.3 StatefulSet Release Checklist

- [ ] Headless Service exists with matching **serviceName**; ordinal Pod identities are correct.
- [ ] StorageClass, zone, binding mode, reclaim policy, and CSI are functioning.
- [ ] `volumeClaimTemplates` use appropriate size and `accessModes`; disk/snapshot costs reviewed.
- [ ] Data backup and restore have been tested, not just manifest export.
- [ ] Ordered rollout does not break quorum or replication.
- [ ] Runbook exists for new members failing Ready or PVCs failing to attach.
- [ ] Scale-in has rules for handling data on removed members to prevent orphaned members or lost shards.
- [ ] Automatic PVC deletion on scale-in is disabled without explicit approval.

### 11.4 Rollback Is Not Data Reversal

A **Deployment/StatefulSet rollback** reverts the image/template, but it does not reverse:

- Incompatible database schema migrations.
- Data already written in a new schema or format.
- Events already published to MQ, emails sent, or external transactions.
- Deleted PVCs or reclaimed cloud disks.

For reliable rollbacks, use **expand-and-contract migrations**, backward compatibility, feature flags, data backups/restores, and a separate recovery plan.

## 12. Monitoring, Alerting, and Troubleshooting

### 12.1 Signals by Layer

| Layer | Observable Signals | Reference Systems |
| --- | --- | --- |
| Build and registry | Image digest, pull latency, vulnerability alerts | ACR, image scan, CI |
| Kubernetes scheduler | Pending, FailedScheduling, insufficient cpu/memory, taints | `kubectl events`, ACK console |
| Pod/containers | Waiting/Running/Terminated, OOMKilled, restart count | `kubectl describe`, kubelet, Prometheus |
| Deployment controller | desired/updated/available, ProgressDeadlineExceeded | `kubectl rollout`, Deployment conditions |
| StatefulSet controller | readyReplicas, currentRevision/updateRevision, ordinal progress | `kubectl get/describe sts` |
| CSI/Storage | PVC Pending/Bound, PV reclaim, attach/mount errors | CSI controller/node plugin, disk console |
| Networking | EndpointSlice, Service resolution, CNI, ALB/Ingress health | `kubectl`, ALB logs, DNS |
| Application | p95/p99 latency, HTTP 5xx, queue depth, DB errors | Managed Prometheus, SLS, APM |
| Billing | ECS nodes, ESSD GiB, snapshots, CLB/ALB, NAT, egress | Expenses and Costs, Cost Insights |

### 12.2 Read-Only Diagnostic Commands

~~~bash
kubectl -n orders-lab get deploy,sts,rs,pods,svc,pvc -o wide
kubectl -n orders-lab get events --sort-by=.metadata.creationTimestamp
kubectl -n orders-lab describe pod web-state-0
kubectl -n orders-lab describe deployment orders-api
kubectl -n orders-lab describe statefulset web-state
kubectl -n orders-lab logs deployment/orders-api --all-containers --tail=100
kubectl -n orders-lab rollout status deployment/orders-api --timeout=120s
kubectl -n orders-lab get pvc -o wide
kubectl get pv
kubectl get storageclasses
kubectl -n orders-lab get endpointslices
~~~

**Note:** Reading logs may expose user data if the application logs improperly; never post logs or Secrets to public channels during incident support. Viewing PVCs/PVs may require cluster-level RBAC.

### 12.3 Common Troubleshooting Matrix

| Error | Typical Cause | Inspection and Remediation |
| --- | --- | --- |
| **ImagePullBackOff** | Registry auth, wrong image, missing NAT/private endpoint | Pod events, ACR permissions, image digest, and node network route |
| **CreateContainerConfigError** | Missing key in Secret/ConfigMap, invalid env var | Describe Pod, Secret name, and namespace |
| **CrashLoopBackOff** | App crash, missing env, JVM OOM, misconfigured liveness | Container logs, `--previous` logs, exit code, heap |
| **Deployment ProgressDeadlineExceeded** | New Pod Pending or failing readiness | Describe Deployment/Pod, CPU/zone, readiness |
| **HPA not scaling** | Missing CPU metrics/requests, metrics-server issue | Describe HPA, metrics adapter |
| **Pods Pending** | Node lacks CPU/RAM, quota, taints, topology | FailedScheduling events, node allocatable |
| **PVC Pending** | Wrong StorageClass, no consumer yet under `WaitForFirstConsumer` | Get SC, describe PVC, scheduler |
| **FailedAttachVolume / Multi-Attach** | Disk attached to another node or incompatible zone | Pod/PVC/PV topology, CSI events, ECS disk state |
| **StatefulSet update stuck** | High-ordinal Pod failing readiness, peer needs quorum | Check `CurrentRevision`/`UpdateRevision`, logs, ordered rollback procedure |
| **web-state-0 not resolving** | Wrong headless Service/selector, Pod not Ready, DNS | Service name, EndpointSlice, CoreDNS, readiness |
| **Service has ClusterIP but no endpoints** | Mismatched selector/labels, Pods unready | `get pods --show-labels`, `get endpointslices` |
| **Content lost after Pod replacement** | Written to `emptyDir`/container layer, different PVC, init overwrote | Check `mountPath`, volume claim, init scripts |
| **Deleted StatefulSet but disk bill keeps growing** | PVCs/PVs retained by default | `get pvc`/`pv`, PV reclaim policy, and ESSD billing |
| **Deleted PVC caused cloud disk loss** | PV had `ReclaimPolicy=Delete` | Restore from snapshot/backup if available; do not retry delete blindly |

## 13. HA and Disaster Recovery: Separating Workload Responsibility from Data

**Multi-replica Deployments** improve application fault tolerance when sufficient nodes/zones exist. However, if the DB or OSS fails in the same region, the entire API can still be impacted. **Multi-replica StatefulSets** only create Pods with dedicated identities/PVCs and do not automatically synchronize data.

### 13.1 Layers Requiring Redundancy

~~~mermaid
flowchart TB
    Client["Client"] --> LB["ALB"]
    LB --> A["API Deployment Pod A - Zone A"]
    LB --> B["API Deployment Pod B - Zone B"]
    A --> RDS["RDS Managed HA"]
    B --> RDS
    JOB["StatefulSet member 0"] --> VOL1["PVC/Disk 0 Zone A"]
    JOB2["StatefulSet member 1"] --> VOL2["PVC/Disk 1 Zone B"]
    JOB <-. "Only if app implements replication" .-> JOB2
    RDS --> BK["Backup/DR policy"]
    VOL1 --> SNAP["Snapshots / restore tests"]
    VOL2 --> SNAP
~~~

- **Application HA:** Deployment replicas, zone spread, readiness, graceful termination.
- **Storage HA:** RDS/managed storage per SLA and backups; if self-running a replicated database, implement proper protocol/quorum.
- **Disk snapshots:** Protect against certain data loss scenarios, **do not replace application-consistent backups** if data is being written continuously.
- **Disaster recovery:** Standby region, reproducible images/manifests, replicated/restorable data, and a DNS failover plan with measured RPO/RTO.

### 13.2 PVC and Backup Strategy

1. Identify data to retain and define **RPO/RTO**.
2. Choose a StorageClass with an intentional **reclaimPolicy**; schedule snapshots for the right disks.
3. When application consistency is required, coordinate **quiesce/application-level backups** rather than snapshotting mid-transaction alone.
4. Store manifests, image versions, charts/values, secret references, and restore instructions in Git and an appropriate secret manager.
5. Rehearse restoring a PVC into a **separate lab cluster**; measure mount time, recovery time, and verify data integrity.

## 14. Cost Model and Scaling Quotas

Costs often overlooked when moving from a single ECS instance to ACK:

| Item | Deployment | StatefulSet |
| --- | --- | --- |
| ACK cluster fee | By edition (e.g., ACK Managed Pro) | Same |
| Worker compute | ECS node hours or ECI/ACS compute depending on mode | Same |
| Image registry | ACR repository/storage/pulls by tier | Same |
| Data disk | May not need PVCs for stateless APIs | **Per-ordinal PVCs** can provision new ESSDs and incur charges |
| Load balancer | ALB/CLB/NLB, listeners, traffic | May need dedicated Services/Ingress |
| Network | NAT/EIP/public egress/cross-zone/region | Same, plus potential replication traffic |
| Observability | Managed Prometheus, SLS, tracing | Increased metrics for disk/quorum/replication |
| Backup | RDS/OSS/snapshots per data services | PVC snapshots/application backups |

### 14.1 Illustrative Estimate

~~~text
Deployment group:
  3 replica requests × 250m CPU = 750m CPU requested
  3 replica requests × 512 MiB = 1.5 GiB memory requested

StatefulSet lab:
  2 replicas × 20 GiB ESSD PVC = 40 GiB disk provisioned

You cannot calculate ECS worker costs by multiplying requests by a per-Pod rate:
  ECS node pools are billed by instance type/hours,
  or serverless containers by ECI/ACS vCPU-memory rules.

TCO_month ≈ ACK management + worker compute + disk/PVC/snapshot
          + ACR + ALB/NAT/EIP + egress + logs/monitoring
          + supporting RDS/OSS services.
~~~

**A 40 GiB PVC does not mean 40 GiB of data has actually been written.** Cloud disks are provisioned at requested capacity and billed according to disk type policies. Scaling a StatefulSet down to 0 **does not delete PVCs by default**, so storage charges may continue. Monitor **PVC requests, actual filesystem usage, PV reclaim policies, snapshot retention, and orphaned disks**.

### 14.2 Quotas and Capacity Limits

- ECS instance inventory per zone and instance family; not every node supports the same disk/ENI count.
- VPC/vSwitch IP and Pod IP quotas (Terway/CNI mode).
- ESSD storage inventory and disk attach limits.
- Namespace ResourceQuota, LimitRange, and scheduler resources.
- ACR image pull throughput, public NAT/egress, and image caches.
- Kubernetes API quota and ACK control-plane throughput; bursts of many new Pods/PVCs can increase controller load.

## 15. Comprehensive Lab Exercise

**Scenario:** A team is building the **orders-api** order API on ACK Managed in Singapore; the API uses **RDS** for transactions and **OSS** for invoices. The team also has a worker writing local data that requires a dedicated identity and cloud disk per replica. Lab exercises are run on an approved account/cluster.

### Part A — Containerize and Deploy

1. From a Java 21 Spring Boot project, build an image using a multi-stage Dockerfile; ensure there is only **one executable JAR** and no secrets.
2. Test the container locally on port 8080 and verify **liveness/readiness**.
3. Push the versioned image to ACR; record the **tag, digest, and commit**.
4. Prepare the **Namespace, ServiceAccount, Secret**, and 3-replica Deployment manifest.
5. Apply them in **orders-lab**, confirm 3 Pods are Ready, the ClusterIP Service has endpoints, and the app communicates with RDS (if used).
6. Build version `1.0.1` and perform a RollingUpdate. Record the Available Pod count when `maxSurge=1`/`maxUnavailable=0`.
7. Simulate a readiness failure on one Pod in the lab; observe rollout conditions, then roll back the image following the procedure.

### Part B — StatefulSet and Persistent Storage

8. Inspect the **CSI StorageClass** supporting topology-aware dynamic provisioning and review costs.
9. Create the headless Service and two-replica StatefulSet and observe the names **web-state-0** and **web-state-1**.
10. Verify PVCs **data-web-state-0** and **data-web-state-1** bind to two separate PVs/disks.
11. Write a value to a file on `web-state-0`'s PVC; delete **only Pod 0 in the lab**, then read the file again.
12. Explain why the **same ordinal + PVC** are preserved while the **Pod IP** may change.
13. Update the StatefulSet image via RollingUpdate; observe highest-to-lowest ordinal ordering and behavior when a Pod is not Ready.
14. **Do not delete real PVCs** as an experiment without snapshots/backups and explicit approval. Describe the effect of Retain/Delete and ReclaimPolicy on paper.

### Part C — Production Design

15. Design two-zone HA for the Deployment using PDB, readiness, ALB, RDS HA, and private OSS.
16. For a StatefulSet holding transactional data, specify replication/quorum, leader election, backups, and DR; never claim "2 PVCs = database HA".
17. Build a troubleshooting matrix for **ImagePullBackOff, Pending, FailedAttachVolume, CrashLoopBackOff, and 502 from ALB**, mapping each error to its investigation layer.
18. Prepare a cost estimate covering **ACK, ECS/ECI, ACR, 2×20 GiB ESSD, snapshots, ALB, NAT, and SLS**.

### Quick Verification Answers

- **Deployment** fits stateless APIs; data should live in RDS/OSS/managed storage.
- **StatefulSet** provides stable Pod names and per-ordinal PVCs; data across PVCs is independent unless the application implements replication.
- **maxSurge=1** with 3 replicas means up to 4 Pods may exist temporarily during rollout; **maxUnavailable=0** requires maintaining at least 3 Available Pods under normal rollout conditions.
- **Pod Ready** does not guarantee end-to-end transactions succeed; check ALB/app metrics and DB health.
- **RWO** is node-scoped; it does not turn a Cloud Disk into shared RWX storage.
- **Deleting a StatefulSet or scaling in** retains PVCs by default. **Deleting a PVC when PV ReclaimPolicy=Delete** can delete the cloud disk.
- **WaitForFirstConsumer** selects the disk in the Pod's zone at initial scheduling, not across all zones later.
- **Image rollback** does not roll back schemas or written data; maintain independent migration and backup plans.

## 16. Common Misconceptions to Avoid

| Misconception | Correct Understanding |
| --- | --- |
| "Deployment fits every application." | Workloads needing stable identity, per-Pod PVCs, or ordered startup may need StatefulSet |
| "StatefulSet automatically guarantees database HA." | It does not configure replication, quorum, or backups |
| "If a Pod has a fixed name, its IP is also fixed." | Pod IPs can change; ordinal DNS tracks the current endpoint |
| "A headless Service provides ClusterIP-style load balancing." | It provides per-Pod DNS; use another Service/LB for client load balancing |
| "A Pending PVC is always an error." | With `WaitForFirstConsumer`, Pending before Pod scheduling is expected |
| "RWO means strictly one Pod can mount." | RWO is node-level; RWOP enforces per-Pod depending on CSI/version |
| "Increasing StatefulSet replicas syncs data automatically." | Each ordinal gets its own PVC; syncing is the application's responsibility |
| "Deleting a Pod deletes cloud disk data." | PVCs are usually retained unless other deletion/retention policies apply |
| "Deleting a StatefulSet saves disk costs." | PVCs/PVs/cloud disks may remain and continue accruing charges |
| "Removing readiness makes deployments more stable." | On the contrary, it can route traffic to broken Pods via Service/ALB |
| "`kubectl rollout undo` fixes any migration." | It only reverts the workload template, not data changes |
| "HPA increasing replicas adds compute capacity." | Pods need real node/virtual compute; they can stay Pending if resources are exhausted |

## 17. Official Documentation and Verification Scope

The following references cover controller selection, storage, image pulling, and operations as of **November 2026**. YAML parameters, Kubernetes/CSI versions, pricing, and feature support must be verified against your lab cluster and region.

- [Alibaba Cloud ACK — Workload types](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/deploying-workloads/) — choosing Deployment/StatefulSet/DaemonSet/Job/CronJob.
- [Alibaba Cloud ACK — Create a stateless Deployment](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/create-a-stateless-application-by-using-a-deployment) — Console, kubectl, images, probes, and resources.
- [Alibaba Cloud ACK — Create a stateful application with StatefulSet](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-a-statefulset-to-create-a-stateful-application-1) — Headless Service, StatefulSet.
- [Alibaba Cloud ACK — Configure cloud disk persistent storage for StatefulSets](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/enable-a-statefulset-to-support-persistent-storage) — volumeClaimTemplates, PVC per ordinal, persistent data.
- [Alibaba Cloud ACK — Use dynamic volumes and Cloud Disk](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-dynamically-provisioned-disk-volumes) — CSI, WaitForFirstConsumer, reclaimPolicy, cleanup.
- [Alibaba Cloud ACR — Deploy container images to ACK](https://www.alibabacloud.com/help/en/acr/getting-started/use-acr-images-to-deploy-applications-in-other-cloud-products) — ACR image lifecycle and ACK.
- [Alibaba Cloud ACK — Password-free ACR image pulling](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/non-secret-pulling-container-image) — aliyun-acr-credential-helper, imagePullSecrets.
- [Alibaba Cloud ACR — Cross-account image pulling](https://www.alibabacloud.com/help/en/acr/user-guide/use-secret-free-components-to-pull-images-across-accounts) — identity and networking across accounts.
- [Alibaba Cloud ACR — Change to Personal Edition cross-region passwordless pulls](https://www.alibabacloud.com/help/en/acr/product-overview/product-change-announcement-on-change-of-personal-edition-secret-free-function-mechanism-of-container-mirroring-service) — effective May 28, 2026.
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) and [RollingUpdate](https://kubernetes.io/docs/tasks/run-application/update-deployment-rolling/) — ReplicaSets, maxSurge/maxUnavailable, rollout.
- [Kubernetes — StatefulSets](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/) — ordinals, OrderedReady, headless, retention policy, and partitioned updates.
- [Kubernetes — PersistentVolumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/) and [StorageClasses](https://kubernetes.io/docs/concepts/storage/storage-classes/) — PVC binding/access modes, reclaim.
- [Kubernetes — Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/), [Horizontal Pod Autoscaling](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/), and [PodDisruptionBudget](https://kubernetes.io/docs/tasks/run-application/configure-pdb/) — readiness, availability, and capacity.
