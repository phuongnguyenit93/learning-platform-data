# Deploying a Broker on Kubernetes Independently of Whether the Platform Uses OSB

A service broker written in Spring Boot can run in Kubernetes like an ordinary HTTP application. Kubernetes is responsible for running containers, maintaining Pods, providing network addresses, configuration, secrets, health checks, and scalability. The broker application is responsible for implementing the Open Service Broker API (OSB API) contract, managing the catalog, service instances, bindings, operations, and communicating with providers.

These two roles are independent of each other. **Running a broker on Kubernetes does not mean Kubernetes automatically becomes an OSB API-consuming platform.** Another platform such as Cloud Foundry can call the broker running inside Kubernetes. Kubernetes can also serve merely as the host for the broker while the broker provisions resources on a cloud provider or external system. If you want a Kubernetes platform to consume the broker via OSB, a client/controller component integrating that protocol is required.

Within the **SPRING_CLOUD_SERVICE_BROKER** module, this lesson focuses on packaging and deploying the broker to Kubernetes independently: building container images, configuring Deployments and Services, exposing endpoints, managing credentials, health probes, persistence, asynchronous workers, network security, scaling, rollouts, and operational verification. The final section distinguishes between Kubernetes hosting the broker and Kubernetes or an extension component acting as the OSB consumer.

## 1. Distinguishing the Runtime Environment from the Integration Protocol

The OSB API defines the HTTP(S) interface between a platform and a service broker. The broker serves the catalog and handles provision, bind, unbind, update, or deprovision requests. The platform is the client calling these endpoints.

Kubernetes is a container orchestration system. It can run a Spring Boot application implementing the OSB API, yet Kubernetes core does not automatically register brokers, read OSB catalogs, or call provision endpoints just because the broker lives in the cluster.

Distinguish three architectures:

| Architecture | What does Kubernetes do? | Who calls the OSB API? |
|---|---|---|
| Kubernetes only hosts the broker | Runs broker containers, provides networking, config, secrets, and health monitoring | Cloud Foundry or another platform |
| Broker runs in Kubernetes, provider is external | Hosts the broker and possibly workers; broker calls databases/cloud providers over the network | An external OSB-compatible platform |
| Kubernetes both hosts the broker and hosts provisioned resources | Hosts the broker; broker may call the Kubernetes API to create resources in authorized namespaces | The OSB consumer is still an OSB-integrated platform or controller |

For example, the broker can run in the **service-broker** namespace of Kubernetes, exposed via HTTPS at **broker.example.com**, while Cloud Foundry registers that endpoint as a service broker. Cloud Foundry calls the catalog and OSB operations; Kubernetes only manages the broker workload.

Another example is a broker running in Kubernetes that provisions PostgreSQL on a managed database service outside the cluster. The broker still uses the OSB API to communicate with the platform; the provider adapter uses its own HTTPS/SDK to call the provider.

If the broker creates a Kubernetes Deployment, Service, or PersistentVolumeClaim for each service instance, that is the broker's provider logic. It does not turn the Kubernetes API into the OSB API.

## 2. Reference Deployment Architecture

For a Spring Boot broker, a production architecture typically includes:

- **API Deployment**: runs the OSB HTTP endpoints and receives requests from the platform.
- **Service**: provides a stable in-cluster address for broker Pods.
- **Ingress or Gateway**: exposes an HTTPS endpoint to external platforms when needed.
- **Durable database**: stores instances, bindings, operations, idempotency, and outbox records.
- **Secret manager**: protects database credentials, broker authentication, and provider credentials.
- **Worker**: processes long-running operations or outbox tasks if the application uses asynchronous workflows.
- **Monitoring/logging**: collects metrics, traces, and logs scrubbed of sensitive data.

Overall diagram:

~~~mermaid
flowchart TB
    Platform["OSB-compatible platform"] -->|"HTTPS / OSB API"| Gateway["Ingress / Gateway"]
    Gateway --> KService["Kubernetes Service"]
    KService --> API1["Broker API Pod 1"]
    KService --> API2["Broker API Pod 2"]
    API1 --> DB[("Shared durable database")]
    API2 --> DB
    API1 --> Provider["Provider API"]
    API2 --> Provider
    API1 --> Secrets["Secret manager"]
    API2 --> Secrets
    DB --> Outbox["Outbox / operation records"]
    Outbox --> Worker["Broker worker Pods"]
    Worker --> Provider
    Worker --> Secrets
~~~

API Pods are interchangeable if the broker does not hold business state in heap memory or local filesystems. When the platform sends a retry to a different Pod, that Pod must still be able to read the same instance, binding, and operation from the shared database.

Workers can run inside the same application or as a separate Deployment. If separated, the API and worker still share the state store, operation IDs, and idempotency keys. Never rely on an in-memory queue local to one Pod as the sole storage for recoverable tasks.

## 3. Preparing the Spring Boot Application for Containers

Spring Cloud Open Service Broker provides a framework for building Spring Boot applications that implement the OSB API. The framework supports Spring MVC and Spring WebFlux applications; container packaging does not change the OSB contract implemented by the application.

Before building an image, identify:

1. Java and Spring Boot versions compatible with the Spring Cloud Open Service Broker version in use.
2. The HTTP port the broker listens on.
3. Configuration profiles for Kubernetes.
4. Configuration sources for the database, authentication, and providers.
5. Spring Boot Actuator health endpoints.
6. Graceful shutdown mechanics.
7. Data that must be persisted durably outside Pods.

Example multi-stage Dockerfile:

~~~dockerfile
FROM eclipse-temurin:21-jdk AS build
WORKDIR /workspace
COPY . .
RUN ./mvnw -q -DskipTests package

FROM eclipse-temurin:21-jre
WORKDIR /app
RUN useradd --system --uid 10001 --create-home broker
COPY --from=build /workspace/target/service-broker.jar /app/app.jar
USER 10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

The Dockerfile is only an example. Adjust the JDK/JRE, Maven or Gradle, artifact name, and Java version to match your project. If using Gradle, replace the build step with the Gradle Wrapper and copy the generated JAR file.

Principles when building images:

- Use up-to-date base images from trusted sources.
- Never `COPY` files containing credentials into the image.
- Never pass passwords via build arguments that remain in image layers.
- Run the process as a non-root user.
- Tag immutable versions or image digests to enable rollbacks.
- Scan dependencies and container images for vulnerabilities before deploying.
- Do not rely on files written to the container filesystem to store lifecycle state.

Example build and push:

~~~bash
docker build -t registry.example.com/platform/service-broker:1.0.0 .
docker push registry.example.com/platform/service-broker:1.0.0
~~~

Kubernetes must be able to pull the image from the registry. If the registry is private, configure an `imagePullSecret` per namespace and restrict read permissions on that secret.

## 4. Separating Configuration from the Container Image

The same image should run across development, staging, and production simply by changing configuration. Never hardcode database hostnames, broker usernames, provider tokens, or secret manager URLs into the image.

Configuration can be categorized:

| Category | Examples | Suitable mechanism |
|---|---|---|
| Non-sensitive config | Port, profile, feature flags, timeouts | ConfigMap or environment variables |
| Credentials | Database passwords, provider tokens, broker authentication | Kubernetes Secret or external secret manager |
| Certificates/keys | TLS certificates, private keys, trust bundles | Secret volume, CSI driver, or certificate manager |
| Business state | Instances, bindings, operations | Durable database |
| Ephemeral data | Caches, temporary files | Pod memory/ephemeral storage |

A ConfigMap is not a place for passwords or tokens. Kubernetes Secrets are intended for sensitive data, though values in manifests are typically base64-encoded; base64 is not encryption. Enable encryption at rest for Secret data in etcd, restrict RBAC, and consider an external secret manager.

A straightforward configuration approach uses a ConfigMap for non-sensitive values:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: service-broker-config
  namespace: service-broker
data:
  SPRING_PROFILES_ACTIVE: kubernetes
  SERVER_PORT: "8080"
  MANAGEMENT_ENDPOINT_HEALTH_PROBES_ENABLED: "true"
  MANAGEMENT_ENDPOINTS_WEB_EXPOSURE_INCLUDE: health
  SERVER_SHUTDOWN: graceful
  SPRING_LIFECYCLE_TIMEOUT_PER_SHUTDOWN_PHASE: 25s
~~~

Environment variable names follow Spring Boot's relaxed binding rules. Verify they match the Spring Boot version and application configuration in use.

For credentials, the Deployment can reference a Secret created by the cluster's security workflow:

~~~yaml
env:
  - name: SPRING_DATASOURCE_URL
    valueFrom:
      secretKeyRef:
        name: service-broker-runtime
        key: datasource-url
  - name: SPRING_DATASOURCE_USERNAME
    valueFrom:
      secretKeyRef:
        name: service-broker-runtime
        key: datasource-username
  - name: SPRING_DATASOURCE_PASSWORD
    valueFrom:
      secretKeyRef:
        name: service-broker-runtime
        key: datasource-password
  - name: BROKER_PROVIDER_TOKEN
    valueFrom:
      secretKeyRef:
        name: service-broker-runtime
        key: provider-token
~~~

The keys and `BROKER_PROVIDER_TOKEN` variable are illustrative; the application maps them into provider adapter configuration. If using R2DBC, connection configuration may use `SPRING_R2DBC_URL` instead of `SPRING_DATASOURCE_URL`.

For production environments, consider mounting secrets as read-only files or integrating an external secret store/Secrets Store CSI Driver. Avoid passing secrets as command-line arguments or printing them in logs, crash dumps, or diagnostic endpoints.

## 5. Creating a Dedicated Namespace and ServiceAccount

Isolating the broker in its own namespace enables independent management of quotas, network policies, secrets, and access permissions.

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: service-broker
  labels:
    app.kubernetes.io/part-of: service-broker-platform
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: service-broker
  namespace: service-broker
automountServiceAccountToken: false
~~~

If the broker only calls external providers over HTTPS and does not need Kubernetes API access, disabling automatic service account token mounting is appropriate.

If the broker uses Kubernetes as a provider and needs to create resources in the cluster, create a dedicated ServiceAccount, explicitly enable token mounting, and grant least-privilege Roles/RoleBindings in target namespaces. Grant only the verbs and resources genuinely needed, such as `get`/`list`/`watch`/`create`/`patch`/`delete` on the resource types managed by the provider adapter. Never grant `cluster-admin` or Role/ClusterRole management permissions merely for deployment convenience.

If the broker provisions resources across multiple namespaces, define clear tenant boundaries and permission scopes. Do not allow one broker credential to arbitrarily create or delete resources cluster-wide when the service contract restricts operations to a single namespace.

## 6. Deploying the Broker with a Deployment

A Deployment usually fits the broker API because Pods are interchangeable when business state is stored externally. Kubernetes Deployments manage ReplicaSets, rollouts, and Pod replacements per desired state.

Example Deployment:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: service-broker
  namespace: service-broker
  labels:
    app.kubernetes.io/name: service-broker
spec:
  replicas: 2
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: service-broker
  template:
    metadata:
      labels:
        app.kubernetes.io/name: service-broker
    spec:
      serviceAccountName: service-broker
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 45
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: broker
          image: registry.example.com/platform/service-broker:1.0.0
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          envFrom:
            - configMapRef:
                name: service-broker-config
          env:
            - name: SPRING_DATASOURCE_URL
              valueFrom:
                secretKeyRef:
                  name: service-broker-runtime
                  key: datasource-url
            - name: SPRING_DATASOURCE_USERNAME
              valueFrom:
                secretKeyRef:
                  name: service-broker-runtime
                  key: datasource-username
            - name: SPRING_DATASOURCE_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: service-broker-runtime
                  key: datasource-password
            - name: BROKER_PROVIDER_TOKEN
              valueFrom:
                secretKeyRef:
                  name: service-broker-runtime
                  key: provider-token
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              cpu: "1"
              memory: 1Gi
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            failureThreshold: 30
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            timeoutSeconds: 3
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            timeoutSeconds: 3
            failureThreshold: 3
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          volumeMounts:
            - name: tmp
              mountPath: /tmp
      volumes:
        - name: tmp
          emptyDir:
            medium: Memory
            sizeLimit: 64Mi
~~~

CPU/memory values, timeouts, and replica counts are only examples. Measure real load, JVM heap size, connection pools, and latency requirements to tune them. If the application must write files outside `/tmp`, attach an appropriate volume or configure the application not to write to the root filesystem.

This example uses a JDBC datasource. If the broker uses R2DBC, configure secrets and connection pools for the reactive driver.

### Why use Deployment instead of StatefulSet?

Deployment fits when the broker API does not depend on stable Pod identity and keeps no unique data on local disks. StatefulSet is typically for workloads requiring stable identity or per-Pod storage. A broker can run as a Deployment even when managing stateful service instances, provided that state lives in a durable database/secret store.

Never attach a separate PersistentVolume to each broker API Pod solely to store operations or bindings. When scaling or rolling out, Pods would hold inconsistent copies of data. Use a shared datastore as the source of truth.

## 7. Creating a Kubernetes Service for the Broker

A Service provides a stable in-cluster endpoint and distributes traffic to Pods eligible to receive requests.

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: service-broker
  namespace: service-broker
spec:
  type: ClusterIP
  selector:
    app.kubernetes.io/name: service-broker
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
~~~

In-cluster workloads can call the broker via internal DNS:

~~~text
http://service-broker.service-broker.svc.cluster.local
~~~

If the OSB client platform is outside the cluster, a `ClusterIP` is not reachable from the Internet. Expose it via Ingress, Gateway API, or LoadBalancer per network policy. Never expose Pod IPs directly because Pods can be replaced during rollouts.

## 8. Exposing the Endpoint via Ingress or Gateway API

The OSB-consuming platform must be able to reach the broker endpoint. If Cloud Foundry lives outside the cluster, the broker typically needs a stable HTTPS URL that the Cloud Controller can connect to.

Example Ingress:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: service-broker
  namespace: service-broker
spec:
  ingressClassName: nginx
  tls:
    - hosts:
        - broker.example.com
      secretName: service-broker-tls
  rules:
    - host: broker.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: service-broker
                port:
                  number: 80
~~~

This manifest assumes an appropriate Ingress controller is installed in the cluster and the TLS secret was created by a certificate management workflow. The Kubernetes Ingress API only describes routing; the controller performs load balancing, TLS termination, and corresponding policies.

The Gateway API is another option if the cluster has a Gateway controller installed and the organization prefers `Gateway`/`HTTPRoute` resources. Choose the mechanism suited to the cluster; do not declare both Ingress and Gateway just to add an unnecessary routing layer.

Principles when exposing endpoints:

- Allow HTTPS only from the platform or trusted networks.
- Configure the certificate chain and hostname properly.
- Never expose management, actuator, or debug endpoints publicly.
- Bound request sizes, timeouts, and rates according to operation needs.
- Configure proxy headers properly so the application identifies scheme/client under a trusted model.
- Protect OSB endpoints with the agreed platform-to-broker authentication mechanism.
- Do not treat TLS termination as a substitute for broker-side authentication and authorization.

If the platform runs in the same cluster or private network, you can expose only via a private load balancer or internal Gateway. Do not expose to the public Internet unless required by the platform.

## 9. Health Probes for Spring Boot

Kubernetes uses probes to decide when a Pod receives traffic and when a container needs restarting. Spring Boot Actuator provides health endpoints and dedicated health groups for liveness/readiness.

Distinguish between them:

| Probe | Question | Kubernetes action |
|---|---|---|
| Startup | Has the application started enough to begin periodic checks? | Waits for startup probe success before running liveness/readiness |
| Liveness | Is the process still functioning properly to keep running? | Restarts the container if failures exceed threshold |
| Readiness | Can the Pod accept new requests right now? | Removes the Pod from Service endpoints while unready |

In Spring Boot, commonly used endpoints are:

- `/actuator/health/liveness`
- `/actuator/health/readiness`

Include the Spring Boot Actuator dependency and enable health probes if required by your version/application configuration:

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health
~~~

Do not expose all Actuator endpoints to the Internet. Expose only the health groups needed for kubelet and internal monitoring; control access and health response detail.

### Liveness should not depend on external providers

If the provider database or secret manager temporarily loses connectivity, liveness must not immediately report unhealthy and cause Kubernetes to restart every broker Pod. Mass restarts can amplify load and trigger cascading failures.

Liveness should reflect the broker process's own health. Readiness can check dependencies strictly required to serve requests, such as the state database if the broker cannot safely handle requests when the database is unreachable. Including provider APIs in readiness requires caution because providers can be slow or rate-limited; never turn an external outage into a restart loop.

If the management port is separate from the application port, probes on the management port may succeed while the main HTTP listener is failing. Prefer serving probes on the same server port or ensuring probes accurately reflect the broker's ability to accept traffic.

## 10. Storing Broker State Outside Pods

Kubernetes can replace Pods due to node failures, rollouts, autoscaling, or evictions. Therefore, data governing service instance lifecycles must not live only in heap memory or local filesystems.

Data that must be persisted durably:

- Service instances and provider resource IDs.
- Service bindings and provider principal IDs.
- Credentials or secret references.
- Operation IDs, states, and last-operation results.
- Request fingerprints/idempotency records.
- Outbox events and retry schedules.
- Audit metadata and correlation references.

A common pattern runs multiple broker API replicas connected to an external relational database. Workers also read operations/outbox records from that datastore. If the database is deployed inside Kubernetes, use a StatefulSet or a database operator with properly engineered storage, backup, replication, and restore; never treat a database Pod being `Running` as proof that data is safe.

### Do not keep operations solely in a request Pod's background thread

If a provision request responds asynchronously and spawns a task in a Pod's internal `ExecutorService`, a Pod restart can lose the task. Persist the operation and event in a durable database/outbox or queue before returning the async response.

Workers must implement claim/lease, retry, idempotency, and reconciliation mechanisms. Multiple worker replicas can run in parallel provided durable locks or reservations prevent concurrent execution of the same operation.

## 11. Separating API Pods and Worker Pods When Needed

For low load, the broker API and worker can run in the same Spring Boot process. When operations are long-running or require independent scaling, split into two Deployments:

- **service-broker-api**: receives OSB HTTP requests, authenticates, serves the catalog, and creates operation records.
- **service-broker-worker**: reads the outbox/queue, calls providers, updates operations, and publishes results.

Both Deployments can share the same image while running different profiles or commands per application configuration. Ensure only workers run schedulers/consumers; API Pods must not accidentally run the same background jobs if the design calls for separation.

If workers use a queue, configure consumer groups, visibility timeouts, or leases appropriately to recover when a Pod dies mid-flight. If workers poll a database, claim records via transactions/leases and index pending operations.

Never rely on Pod replica count to guarantee exactly-once execution. Distributed systems generally must accept at-least-once delivery and make handlers/provider adapters idempotent.

## 12. Securing the Broker in Kubernetes

Because the broker accepts requests capable of creating resources and issuing credentials, this endpoint has the power to affect provider systems. Security configuration must cover the container, Kubernetes API, network, and secrets.

### Container security

- Run as a non-root user.
- Disable privilege escalation.
- Drop unnecessary Linux capabilities.
- Use a read-only root filesystem if compatible with the application.
- Set CPU, memory, and ephemeral storage limits.
- Use scanned images and pin versions/digests.
- Apply Pod Security Standards appropriate for the namespace.

### ServiceAccount and RBAC security

- Use a dedicated ServiceAccount for the broker.
- Disable token automounting if the broker does not call the Kubernetes API.
- If it must call the Kubernetes API, grant least-privilege Roles/RoleBindings.
- Avoid broad ClusterRoleBindings.
- Do not let the broker create or modify RBAC permissions unless required by the service contract.
- Separate API and worker ServiceAccounts if their access requirements differ.

### Secret security

- Never put credentials in ConfigMaps or Git manifests.
- Enable encryption at rest for Kubernetes Secrets in etcd.
- Restrict `get`/`list`/`watch` on Secrets by namespace.
- Prefer an external secret manager or CSI volumes if supported by infrastructure.
- Avoid logging environment variables or serializing objects containing credentials.
- Rotate database passwords, provider tokens, and broker authentication credentials.

### Network protection

- Allow ingress only from the platform, load balancer, or required gateways.
- Restrict egress to the database, secret manager, DNS, and provider endpoints.
- Use TLS for broker–platform and broker–provider connections.
- Keep health/management endpoints private.
- Verify the cluster's CNI enforces `NetworkPolicy`; API objects can exist without taking effect if the network plugin does not support enforcement.

If applying default-deny egress, allow DNS and required endpoints. Standard `NetworkPolicy` lacks a universal FQDN selector; domain-based egress control may require firewalls, egress gateways, or CNI-specific features.

## 13. Example NetworkPolicy for Ingress

An ingress policy can restrict traffic entering broker Pods to the Ingress controller's namespace. Namespace and Pod labels must match your actual controller:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: service-broker-ingress
  namespace: service-broker
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: service-broker
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: ingress-nginx
      ports:
        - protocol: TCP
          port: 8080
~~~

This is an example restricting ingress, not a complete production policy. If the platform calls the broker over a private network or from another namespace, add the corresponding sources. If the cluster uses a CNI enforcing NetworkPolicies, verify kubelet health probes and monitoring traffic continue to work as deployed in your cluster.

When adding egress policies, allow DNS, database ports, the secret manager, and required provider endpoints. Test connectivity after applying policies; an overly restrictive policy can prevent the broker from provisioning even while Pods remain `Running`.

## 14. High Availability and Pod Disruption

A production broker typically needs at least two API replicas if the platform requires availability during a Pod or node disruption. However, multiple replicas only help when state is shared and the database/provider offer matching availability.

Factors:

- Run replicas across different nodes.
- Use topology spread constraints or pod anti-affinity to avoid placing all Pods on one node.
- Configure readiness probes so unready Pods do not receive traffic.
- Configure rolling updates with an appropriate `maxUnavailable`.
- Use a `PodDisruptionBudget` to limit simultaneous Pod evictions during voluntary disruptions.
- Configure graceful shutdown and an adequate termination grace period.
- Ensure the database has HA, backups, and sufficient connection capacity.
- Use idempotency/leases so workers recover when Pods are replaced.

Example `PodDisruptionBudget`:

~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: service-broker
  namespace: service-broker
spec:
  minAvailable: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: service-broker
~~~

A PDB limits voluntary evictions through the Eviction API, such as during node drains. It does not prevent all forms of node failure and does not replace Deployment rolling update strategies. With two replicas and `minAvailable` set to 1, one Pod can be evicted while the other continues serving.

## 15. Scaling the Broker with HPA

Kubernetes `HorizontalPodAutoscaler` can scale Deployment replicas up or down based on metrics such as CPU or memory utilization. Example:

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: service-broker
  namespace: service-broker
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: service-broker
  minReplicas: 2
  maxReplicas: 6
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70
  behavior:
    scaleDown:
      stabilizationWindowSeconds: 300
~~~

HPA requires an appropriate metrics pipeline, typically Metrics Server for resource metrics. When HPA manages replica counts, do not repeatedly edit `replicas` manually in the Deployment because the HPA controller overrides that value.

CPU does not always reflect broker load. If most requests wait on provider I/O, custom metrics such as request concurrency, latency, queue depth, or operation backlog may be needed. For workers, scaling on queue depth or pending operations may fit better; KEDA is an option if already installed and operated in the cluster.

Do not scale unboundedly. Cap `maxReplicas` based on database connection pool capacity, provider rate limits, and cluster quotas. If HPA adds Pods while the database only supports a small connection limit, the broker can overload its own state store.

## 16. Graceful Shutdown and Rolling Updates

Kubernetes sends `SIGTERM` when a container needs to stop and waits for `terminationGracePeriodSeconds` before forceful termination. The broker must handle shutdown cleanly so in-flight requests are not dropped and workers are not interrupted mid-side-effect.

With Spring Boot, enable graceful shutdown:

~~~yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 25s
~~~

The timeout must be shorter than `terminationGracePeriodSeconds` with buffer for the JVM to exit. Readiness should transition to unready while the application shuts down. Workers must stop accepting new operations and finish or release leases for in-progress work.

Sample rolling update:

~~~bash
kubectl apply -f service-broker.yaml
kubectl rollout status deployment/service-broker -n service-broker
kubectl get pods -n service-broker -l app.kubernetes.io/name=service-broker
~~~

Use new immutable image versions. If database schema migrations are involved, deploy backward-compatible migrations so old and new Pods coexist cleanly during the rollout window. Never run breaking schema migrations while old workers are still processing operations.

If a rollout fails:

~~~bash
kubectl rollout history deployment/service-broker -n service-broker
kubectl rollout undo deployment/service-broker -n service-broker
~~~

Rolling back an image does not automatically roll back database migrations or provider side effects. Migrations require their own compatibility plans and recovery procedures.

## 17. Step-by-Step Deployment and Verification

A deployment workflow can proceed as follows:

### Step 1: Create namespace and configuration

~~~bash
kubectl apply -f namespace-and-config.yaml
~~~

Create Secrets through your organization's secret management workflow. Never commit files containing passwords/tokens to repositories.

### Step 2: Deploy the broker

~~~bash
kubectl apply -f service-broker-deployment.yaml
kubectl rollout status deployment/service-broker -n service-broker
~~~

If Pods are not Ready, inspect status and events:

~~~bash
kubectl get pods -n service-broker
kubectl describe pod POD_NAME -n service-broker
kubectl logs deployment/service-broker -n service-broker
~~~

Logs must be filtered so they never expose credentials or customer data.

### Step 3: Verify the internal Service

~~~bash
kubectl get service service-broker -n service-broker
kubectl get endpointslices -n service-broker
~~~

Verify the Service selector matches Pod labels and EndpointSlice shows Ready endpoints.

You can port-forward to test the endpoint from an admin workstation:

~~~bash
kubectl port-forward service/service-broker 18080:80 -n service-broker
~~~

In another terminal, call catalog over localhost using configured authentication:

~~~bash
curl -i http://127.0.0.1:18080/v2/catalog \
  -H "X-Broker-API-Version: 2.17"
~~~

The example omits authentication for readability. In real environments, supply credentials via the configured mechanism without recording them in shell history or output. The catalog response must be valid JSON reflecting the services/plans published by the broker.

### Step 4: Verify the HTTPS endpoint

Once Ingress/Gateway and TLS are configured:

~~~bash
curl -i https://broker.example.com/v2/catalog \
  -H "X-Broker-API-Version: 2.17"
~~~

Verify DNS, certificate chain, hostname, routing, authentication, and the network path from the actual consumer platform. A successful request from an admin laptop does not prove Cloud Controller or a platform on another network can reach it.

### Step 5: Verify the end-to-end OSB flow

Use an OSB-compatible platform or test client to verify:

1. Register the broker endpoint and authentication details on the platform.
2. Platform queries the catalog.
3. Provision a test service instance.
4. Track the operation if the broker handles it asynchronously.
5. Create a binding and verify expected credentials are returned.
6. Unbind and verify the provider revokes permissions properly.
7. Deprovision and verify resources are reclaimed.
8. Send retry requests to verify idempotency.
9. Restart a Pod mid-operation during testing to confirm state recovers from durable storage.

Kubernetes readiness only confirms a Pod is ready to accept traffic. It does not prove the OSB contract, provider adapter, or full service lifecycle works correctly.

## 18. Observability and Troubleshooting

Monitor both the Kubernetes layer and the broker business layer.

| Signal | Where to check | Questions to answer |
|---|---|---|
| Pod not Ready | `kubectl describe`, readiness probe | Has the application started? Is the database reachable? |
| Pod restarting repeatedly | liveness/startup probe, container logs | Is there a deadlock, OOM, or startup misconfiguration? |
| Service has no endpoints | Service selector, Pod labels, EndpointSlice | Are Pods Ready and do labels match? |
| Ingress returns 404/502 | Ingress controller, Service, port | Are host/path/backend/targetPort correct? |
| Platform cannot connect to broker | DNS, TLS, firewall, NetworkPolicy | Does the platform have a route and trust the certificate? |
| Catalog error | broker logs, authentication, OSB version | Does the request have the right API version and credentials? |
| Provision stuck | operation table, worker logs, provider request ID | Did a worker claim the operation and did the provider respond? |
| Retried request creates duplicate resources | idempotency record, provider external reference | Is the reservation/key stable across Pods? |
| Pod OOMKilled | resource limits, JVM heap, memory metrics | Are heap/container memory sizes appropriate? |
| HPA does not scale | HPA status, metrics-server | Are metrics available and resource requests declared? |

Useful commands:

~~~bash
kubectl get deployment,service,ingress -n service-broker
kubectl get pods -n service-broker -o wide
kubectl describe deployment service-broker -n service-broker
kubectl get hpa,pdb -n service-broker
kubectl top pods -n service-broker
kubectl logs deployment/service-broker -n service-broker --since=30m
~~~

Never enable full HTTP request/response wire logging or dump credentials to debug production. Use filtered operation IDs, correlation IDs, and provider request references for tracing.

## 19. Must Kubernetes Consume the OSB API?

No. Running a broker on Kubernetes simply means Kubernetes is the runtime environment for the broker application.

If Cloud Foundry is the OSB-consuming platform, Cloud Controller calls the broker over HTTPS. The broker can run in Kubernetes on any cluster/network reachable by Cloud Foundry. There is no need to install a service catalog inside Kubernetes just to host the broker.

If Kubernetes is chosen as the service-consuming platform, a component with OSB client capabilities is required. That component must know how to register brokers, read catalogs, create service instances, track operations, bind, and unbind. The core Kubernetes API does not perform these OSB operations automatically.

Historically, Kubernetes Service Catalog was a separate project integrating the OSB API via custom resources/controllers. That project is now archived in the `kubernetes-retired` organization; do not assume it is a built-in feature or default choice for new clusters.

Modern Kubernetes-native integration patterns typically rely on:

- **CustomResourceDefinition (CRD)** to define the desired service API.
- **Operator/controller** watching CRDs and performing reconciliation.
- **GitOps** to manage declarations and desired state.
- **Crossplane or other control plane platforms** if the organization has adopted and operates that solution.
- A dedicated controller acting as an OSB client if calling a broker via the OSB API is required.

These approaches can coexist with OSB. For instance, a controller reads a custom resource in Kubernetes and calls an OSB broker. In that case, the controller is the OSB adapter/consumer; Kubernetes merely provides API objects and the reconciliation mechanism.

### Two directions of integration to keep distinct

| Direction | Broker role | Kubernetes role |
|---|---|---|
| Broker deployed on Kubernetes | OSB server | Runtime host |
| Kubernetes consumer calls OSB broker | External or in-cluster OSB server | Requires an OSB-integrated controller/client |
| Broker calls Kubernetes API to create resources | Broker's provider adapter | Target provider API |

Separating these three cases avoids installing unnecessary components and prevents mistaking Kubernetes Service/Ingress for an OSB Service Catalog.

## 20. Production Deployment Checklist

Before publishing the broker to a platform, check the following areas:

**Image and application**
- Immutable image version/digest.
- Process runs non-root.
- No credentials inside the image.
- Actuator health probes configured properly.
- Graceful shutdown and timeouts tested.
- Logs/traces contain no credentials or customer payloads.

**Kubernetes workload**
- Deployment has appropriate replicas.
- Requests/limits measured and configured.
- Startup, liveness, and readiness probes properly distinguished.
- Rolling update has appropriate `maxUnavailable`/`maxSurge`.
- PDB and topology spread match cluster design.
- HPA does not exceed database/provider capacity.

**Networking and security**
- Platform can reach the HTTPS endpoint.
- Certificates and authentication work.
- Ingress/Gateway does not expose management endpoints.
- `NetworkPolicy` enforced by CNI.
- ServiceAccount/RBAC follows least privilege.
- Secrets encrypted and access restricted.

**State and recovery**
- Instances, bindings, and operations stored in durable storage.
- Multiple replicas observe shared state.
- Idempotency works when retries hit different Pods.
- Workers use durable queues/outbox/leases.
- Database has backups, restore, and HA.
- Provider timeouts are reconciled.
- Pod restarts mid-operation do not lose progress.

**OSB contract and platform**
- Broker endpoint matches the OSB version.
- Catalog returns stable services/plans.
- Provision, update, bind, unbind, and deprovision tested.
- Async operations and `last_operation` follow the contract if used.
- Platform consumer registered the broker with appropriate endpoint and credentials.
- End-to-end tests executed from the platform's network.

## 21. Common Mistakes

**Assuming deploying a broker on Kubernetes automatically creates a cluster service catalog.** Kubernetes only runs the workload; a separate OSB consumer/controller is needed if the cluster must call the broker.

**Storing instance state in Pod memory.** Retried requests can land on another Pod or Pods can restart. Store state in a shared database.

**Using StatefulSet simply because the broker handles data.** The broker API is usually a stateless workload; data should reside in a durable database or secret manager.

**Exposing Pods directly.** Pod IPs change. Use a Service and appropriate Ingress/Gateway/LoadBalancer.

**Using ConfigMaps for passwords.** ConfigMaps are for non-sensitive configuration. Use Secrets or a secret manager with encryption at rest enabled.

**Disabling readiness or using liveness to check providers.** Pods may receive traffic before being ready or suffer cascading restarts during provider outages. Distinguish the three probes clearly.

**Scaling the API without bounding database connections.** Many Pods can overload the database. Size total connection pools against `maxReplicas`.

**Running workers only in request threads.** Pod restarts lose work. Use an outbox/queue and durable state.

**Granting `cluster-admin` to the broker.** If the broker only needs to create resources in one namespace, cluster-wide privileges are overly broad. Use minimal Roles/RoleBindings.

**Assuming a PDB prevents all downtime scenarios.** A PDB only controls certain voluntary disruptions via the Eviction API; you also need replicas, readiness, rollout strategies, and database/provider HA.

**Checking only that Pods are `Running`.** Running Pods do not prove catalog, authentication, provider operations, or bindings work. Run OSB end-to-end tests.

## 22. Deployment Principles in Spring Cloud Service Broker

Treat the broker as a Spring Boot application implementing the OSB API and Kubernetes as the container runtime. Package the broker into an immutable image, run it with a Deployment, expose it via a Service, and publish HTTPS endpoints only to platforms that need to call them. Use ConfigMaps for standard configuration, Secrets/secret managers for credentials, Actuator probes for health, and minimal ServiceAccounts per provider needs.

Keep the broker API stateless across Pods. Persist instances, bindings, operations, idempotency, and outbox records in a durable datastore; store credentials in a secret manager or encrypted store. For long-running operations, use workers with leases and retries to recover across Pod restarts. Design rolling updates, graceful shutdown, PDBs, and HPA around database capacity and provider rate limits.

Finally, clearly identify who the OSB consumer is. Cloud Foundry or a compatible platform can call a broker running on Kubernetes. If Kubernetes must consume the broker, an OSB-capable controller/client must be installed or built; Kubernetes core does not assume that protocol itself. This separation allows deploying a broker on Kubernetes without coupling the runtime architecture to a single type of platform consumer.

## References

- [Open Service Broker API Specification](https://github.com/cloudfoundry/servicebroker/blob/master/spec.md)
- [Spring Cloud Open Service Broker](https://spring.io/projects/spring-cloud-open-service-broker/)
- [Kubernetes Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Kubernetes Services](https://kubernetes.io/docs/concepts/services-networking/service/)
- [Kubernetes Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/)
- [Kubernetes Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/)
- [Spring Boot Actuator Endpoints and Kubernetes Probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
- [Kubernetes Secrets and Configuration](https://kubernetes.io/docs/concepts/configuration/)
- [Kubernetes Application Security Checklist](https://kubernetes.io/docs/concepts/security/application-security-checklist/)
- [Kubernetes Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
- [Kubernetes Horizontal Pod Autoscaling](https://kubernetes.io/docs/concepts/workloads/autoscaling/)
- [Kubernetes Pod Disruption Budgets](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/)
- [Retired Kubernetes Service Catalog project](https://github.com/kubernetes-retired/service-catalog)
