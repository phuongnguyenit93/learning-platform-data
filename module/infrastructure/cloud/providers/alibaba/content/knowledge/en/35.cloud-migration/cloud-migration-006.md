# Migrating Containers and Configurations to Alibaba Cloud ACK

## 1. Context and Lesson Objectives

An application may currently run via Docker Compose on a VM, containers on ECS, a self-managed Kubernetes cluster, or an internal deployment system. When migrating to **Alibaba Cloud Container Service for Kubernetes (ACK)**, the team does more than change where images run: they must also migrate **configurations, identities, networking, persistent data, deployment workflows, monitoring, and operational procedures**. Missing one piece can leave pods showing `Running` while customers still cannot reach the API, user files disappear, or background tasks run twice.

This lesson belongs to the **Migrating Systems to Alibaba Cloud** chapter of the `CLOUD_PROVIDERS_ALIBABA` module. The full module helps learners build, secure, operate, and optimize applications on Alibaba Cloud from accounts/RAM, VPC, ECS, OSS, and databases to containers, serverless, events, monitoring, and cost. Here, ACK is the target environment for containerized workloads; **safe transition** is the goal, not merely proving you can create a Deployment.

After this lesson, learners can:

1. Assess migration readiness from Docker/ECS/Compose or self-managed Kubernetes to ACK.
2. Separate and plan layers for **container images, Kubernetes workloads, configuration, secrets, network/ingress, storage, data, and CI/CD**.
3. Choose how to manage images on Alibaba Cloud Container Registry (ACR) and configure ACK clusters, node pools, CNI, CSI, RAM/RBAC.
4. Move environment variables and config files to **ConfigMaps**, manage secrets separately via Secrets/secret managers, and assign RAM roles to pods via RRSA where appropriate.
5. Author Deployment, Service, and Ingress manifests, checking probes, resource limits, scaling, and authorization.
6. Design RDS/OSS/PV data migrations with backups, incremental sync, consistency verification, and rollback.
7. Plan cutover, measure RPO/RTO, test before/after traffic switching, protect SLOs, and control costs.

**Running Scenario:** the `commerce` system has a Spring Boot API `order-api` running in Docker on ECS; the app connects to MySQL and saves invoices in a local directory on the host. The target is an ACK managed cluster, images in ACR, data managed separately on ApsaraDB RDS and OSS, and the API exposed through ALB Ingress. Resource names, regions, and IDs in this lesson are examples; always substitute values for your authorized environment.

## 2. Understanding Migration Scope and Degree of Change

### 2.1. Container Portability Does Not Equal Application Portability

An OCI/Docker image can often be pushed to ACR and pulled into ACK without changing code. Yet running the process inside a container does not prove the app is ready because of dependencies outside the image:

| Source Component | Questions to Answer | Target on ACK / Alibaba Cloud |
| --- | --- | --- |
| Docker image | CPU architecture, runtime, tag, entrypoint suitable? | ACR repository, image digest, ACK container |
| `docker-compose.yml` or scripts | How many processes, replicas, health checks, startup order? | Deployment/StatefulSet/Job/CronJob, Service |
| Environment variables | Which are config and which are secrets? | ConfigMap, Kubernetes Secret, or secret manager |
| Local bind mounts | Does the directory hold mandatory data or temp cache? | CSI PV/PVC, NAS, OSS, or move to DB/object storage |
| Legacy MySQL container/DB | RPO, schema, version, transactions, data size? | ApsaraDB RDS or tested dedicated DB |
| Port publishing | Reverse proxy, TLS, public IP, domain? | Service, Ingress/ALB, DNS, TLS |
| Docker networks | Paths to DB/cache/payment APIs? | VPC/vSwitch, pod/service CIDRs, security groups, network policies |
| Host cron | Any background jobs causing side effects? | Kubernetes CronJob/Job, controlled scheduler |
| Registry credentials | What rights does ACK use to pull private images? | ACR password-free helper or `imagePullSecrets` |
| IAM/secrets | Are cloud credentials embedded in images/hosts? | RAM/RRSA/STS, KMS, or secret manager |
| Logs and metrics | Previously read log files or host metrics? | SLS, ARMS, CloudMonitor, and ACK events |
| CI/CD | SSH into host or `docker-compose up`? | Image build/push, Helm/Kustomize, GitOps/rollout |

### 2.2. Three Common Migration Sources

**A. Docker or Docker Compose on one or more ECS instances.** You must translate process definitions into Kubernetes resources, find data hidden in writable layers/bind mounts, and remove assumptions of a fixed host IP. Compose `depends_on` ordering does not equal Kubernetes service readiness.

**B. Self-managed / on-premises Kubernetes.** Many manifests, Helm charts, and policies can be reused. However, you must evaluate API versions, storage provisioners, ingress controllers, CRDs, cloud load balancer integration, CNI, CSI, RBAC, namespaces, cluster add-ons, and Kubernetes version differences.

**C. Another container platform or multiple clusters.** Configuration must be exported via supported tools and translated into declarative Kubernetes manifests. Never assume a migration tool maps every source platform feature one-to-one onto ACK.

### 2.3. Choosing a Strategy

| Option | When Suitable | Pros | Risks |
| --- | --- | --- | --- |
| **Rehost container** | Image already fits, app is stateless, minimal host ties | Fast move, minimal code changes | Carries over bad configs/secrets, filesystem ties |
| **Replatform** | Want ACK/RDS/OSS/ACR; app needs config/data storage updates | More automation, clearer separation of duties | Requires testing dependencies and data migration |
| **Partial refactor** | App needs externalized sessions, queues, local files | Lowers scaling/rollback risks | Business changes, needs contract tests |
| **Parallel run + cutover** | Need fast rollback and real-traffic testing | Target ready before switch | Double resource costs, complex data sync |
| **Cluster backup/restore** | Self-managed Kubernetes with compatible backup/restore | Reuses Kubernetes resources/PV backups | CNI/CSI/version/add-on limits; must test restore |

Never "lift-and-shift" writes to local disk into a stateless Deployment and scale to multiple replicas: pods can land on different nodes, leaving data unshared or lost when pods reschedule.

## 3. Target Reference Architecture

```mermaid
flowchart LR
    User[Client] --> DNS[DNS / WAF]
    DNS --> ALB[ALB Ingress]
    ALB --> SVC[Service order-api]
    subgraph ACK[ACK cluster in VPC]
      SVC --> POD1[Spring Boot Pod A]
      SVC --> POD2[Spring Boot Pod B]
      CM[ConfigMap] -. config .-> POD1
      SEC[Secret / RAM RRSA] -. identity .-> POD1
      CM -. config .-> POD2
      SEC -. identity .-> POD2
    end
    POD1 --> RDS[(ApsaraDB RDS private)]
    POD2 --> RDS
    POD1 --> OSS[(OSS private endpoint)]
    POD2 --> OSS
    POD1 --> LOG[ARMS / SLS]
    POD2 --> LOG
    CI[CI/CD] --> ACR[ACR image registry]
    ACR --> POD1
    ACR --> POD2
    GIT[GitOps / Helm / Kustomize] --> ACK
```

This is a **logical architecture**: real connectivity depends on VPC, vSwitch, CNI, region, RAM roles, ingress add-ons, TLS, and specific rules. ALB Ingress requires the **ALB Ingress Controller** and corresponding `AlbConfig`/IngressClass setup; not every fresh ACK cluster comes with a public ALB pre-provisioned.

For production environments, isolate clusters/node pools or namespaces per security policy, use private endpoints for intra-region services where supported, apply least-privilege IAM, verify quotas, observability, and backup/DR mechanisms.

## 4. Surveying the Source Before Creating Target Resources

### 4.1. Technical Inventory

Record at minimum:

1. **Application:** source code, Java/JDK/Spring Boot version, HTTP port, liveness/readiness, startup time, shutdown, memory/GC, workload type.
2. **Containers:** image name, digest, base image, CPU architecture (e.g., `linux/amd64`, `linux/arm64`), Entrypoint/CMD, container user, writable directories.
3. **Dependencies:** MySQL/RDS, Redis/Tair, OSS/S3-compatible APIs, message brokers, OAuth IdP, payment APIs, SMTP, DNS, and private services.
4. **Configuration:** env vars, config files, startup args, feature flags, certificates/truststores; flag all secrets.
5. **Storage:** bind mounts, named volumes, database files, file uploads, retention, snapshots/backups, migration size, checksums.
6. **Network:** public entrypoints, domains, TLS certs, LB/reverse proxies, ports, firewalls, CIDRs, outbound IP allowlists.
7. **Operations:** autoscaling, job schedules, alerts, dashboards, backups, runbooks, deploy/rollback, owners.
8. **Business constraints:** RPO, RTO, downtime window, peak traffic, regional data rules, contracts/compliance.

### 4.2. Docker Source Inspection Commands (Read-Only)

On an **authorized admin host**:

```bash
docker ps --format 'table {{.Names}}\t{{.Image}}\t{{.Ports}}\t{{.Status}}'
docker images --digests
docker inspect order-api
docker volume ls
docker network ls
```

`docker inspect` may expose sensitive environment variables/credentials. Never paste raw output into shared tickets or logs. For Docker Compose, run `docker compose config` in a restricted environment and never publish output containing secrets. Inspect every container mount and where data is **actually written**, not just declared volumes.

### 4.3. Kubernetes Source Inspection Commands (Read-Only)

If the source is self-managed Kubernetes:

```bash
kubectl --context source-cluster get nodes -o wide
kubectl --context source-cluster get namespaces
kubectl --context source-cluster -n commerce get deploy,sts,ds,job,cronjob,svc,ingress
kubectl --context source-cluster -n commerce get pvc
kubectl --context source-cluster get storageclass
kubectl --context source-cluster api-resources
```

Exporting all resources with `kubectl get -o yaml` can include Secrets, endpoints, and internal metadata. When saving manifests for migration, strip dynamic fields like `status`, `resourceVersion`, `uid`, `managedFields`, and cluster-bound annotations/identities. **Never copy Secret YAML verbatim across environments**: values are base64-encoded sensitive data, not secure encryption.

### 4.4. Source → Target Gap Report

| Component | Source | Target ACK | Work Required |
| --- | --- | --- | --- |
| Image | Docker Hub/private registry | ACR private repository | Copy/rebuild, pin digest, and set pull permissions |
| Runtime | Single-host Docker Compose | Multi-pod Deployment | Remove host assumptions |
| Config | `.env` file | ConfigMap + Secret manager | Separate secrets/config, version control |
| File uploads | `/data/uploads` on ECS | OSS bucket + DB object key | Copy + checksum + update code adapter |
| MySQL | Container/VM | RDS MySQL | Full + incremental sync/PITR and cutover |
| Public Nginx | Host `:443` | ALB Ingress + TLS | Migrate routes/certs/DNS |
| Cron | Host cron | Kubernetes CronJob | Prevent simultaneous runs across both environments |
| Metrics/logs | Host files | SLS/ARMS/CloudMonitor | Replace log pipeline, alerts/dashboards |

## 5. Checking ACK Environment Readiness

### 5.1. Region, VPC, vSwitch, and IP Planning

- Select **region** by user/data location, network connectivity, product capabilities, and compliance.
- Size VPC/vSwitch CIDRs for nodes, pod IPs/ENIs per CNI, and future growth; avoid overlapping CIDRs with on-premises or VPCs peering over CEN/VPN.
- Spread node pools across multiple AZs if HA requires it; check zone availability for ECS instance types, RDS, and ALB.
- Apply security groups, NetworkPolicies, and private routes per dependency; **private routing does not replace authorization**.
- If on-premises access must stay up during parallel operation, set up CEN, VPN Gateway/Express Connect, or another approved link and measure latency.

### 5.2. Node Pools, Kubernetes Version, and Runtime

Choose an ACK cluster/node pool and Kubernetes version supported by Alibaba Cloud for your workloads and add-ons. From Kubernetes 1.24 onward, built-in Docker runtime (`dockershim`) is gone; OCI container images typically still run on containerd when image and runtime configs match. Never tie migration to copying `/var/lib/docker` from an old host onto ACK nodes.

Verify:

- Node allocatable CPU/RAM, reserved resources, and ECS quotas.
- Image pulls from ACR inside the VPC, DNS, and registry connectivity.
- CNI (e.g., Terway or Flannel) and its constraints; how ALB Ingress works with `ClusterIP`/`NodePort` depends on the network plugin.
- CSI storage plugins and StorageClasses, AZ binding, access modes, PV backup/restore.
- Metrics API/HPA, node autoscaling, SLS/ARMS/CloudMonitor add-ons.
- CoreDNS, NTP, registry, OIDC/RRSA, CSI/ALB controllers installed and healthy.

### 5.3. RAM and RBAC Are Two Separate Layers

In ACK, **RAM** controls OpenAPI access and cloud resources; **Kubernetes RBAC** determines what users/roles can do to Deployments, Secrets, Services, and Ingresses inside the cluster. A RAM user authorized to view a cluster may lack Kubernetes RBAC to create a Deployment in a namespace.

Separate roles:

| Identity | Permissions Granted | Should Not Grant |
| --- | --- | --- |
| CI build | Push images to specific ACR repo | Full ACK and production RDS access |
| GitOps deploy role | Update workloads/resources in approved namespace | Read all Secrets or edit cluster-wide policies |
| ACK node role | Essential APIs for node operations | Access to all data buckets |
| `order-api` Pod | Required OSS/KMS/Cloud API permissions via RRSA if suitable | Long-lived AccessKeys or RAM admin |
| DBA/migration operator | DTS/RDS and data access during window | Unlimited post-cutover production access |
| Incident/on-call | View metrics/logs and approved rollback actions | Uncontrolled account-wide policy edits |

## 6. Preparing Images for Migration to ACR

### 6.1. Kubernetes Readiness Check for Images

A good image for ACK should:

1. **Not rely on fixed host paths:** persistent files go to PV/OSS/RDS; temp files go to bounded writable paths.
2. **Not hardcode environment config:** inject DB hosts, OSS endpoints, regions, and feature flags at deploy time.
3. **Not bake secrets into images:** keep AccessKeys, DB passwords, private keys, and tokens out of Dockerfiles/layers.
4. **Handle SIGTERM:** Spring Boot stops accepting new requests and drains in-flight work within `terminationGracePeriodSeconds`.
5. **Expose health endpoints:** readiness passes only when ready to serve traffic per contract; liveness reflects unrecoverable processes without triggering restart storms.
6. **Have CPU/memory baselines:** use container-aware JVM settings, set requests/limits, and test OOM/GC.
7. **Run non-root** where supported by app and libraries; do not require `privileged`, Docker socket mounts, or host networking.

### 6.2. Multi-Stage Spring Boot Dockerfile Example

Assuming a repository with `pom.xml` and Maven; adjust the JDK version and approved base images for your project:

```dockerfile
# Illustrative example; pin digests in high-provenance environments.
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace
COPY pom.xml ./
RUN mvn -B -q -DskipTests dependency:go-offline
COPY src ./src
RUN mvn -B -q -DskipTests package

FROM eclipse-temurin:21-jre
WORKDIR /app
RUN groupadd --system app && useradd --system --gid app --uid 10001 app
COPY --from=build /workspace/target/*.jar /app/app.jar
RUN chown -R app:app /app
USER 10001
EXPOSE 8080
ENTRYPOINT ["java", "-XX:MaxRAMPercentage=70", "-jar", "/app/app.jar"]
```

This is a **reference template**, not proof of a tested build: if the project produces multiple `*.jar` files, uses custom Spring Boot repackaging, or lacks Linux utilities in the base image, adapt the Dockerfile. CI should run tests and security scans before building release images; `-DskipTests` here merely separates image packaging from an earlier pipeline test stage, not a suggestion to skip testing.

If the app writes temp files while running with `readOnlyRootFilesystem`, mount an `emptyDir` at the required write path. Never switch from root to non-root without checking permissions on certificates/truststores and mounted volumes.

### 6.3. Pushing Images to ACR

Conceptual steps:

1. Create an ACR instance/repository in the target region/account with private access and lifecycle/retention rules.
2. Configure RAM push permissions for CI, pull permissions for ACK, and network routing to the registry.
3. Build images matching node architecture (`linux/amd64` or `linux/arm64`), scan, and generate SBOM/provenance as required.
4. Tag with immutable version or commit SHA; **record the image digest** returned by the registry.
5. Push the image to ACR and test pulling it from an ACK test workload.

Illustrative commands; replace the ACR domain with **your actual instance/region endpoint**:

```bash
docker build -t order-api:2026.11.29 .

# Log into the registry using short-lived credentials/approved mechanism.
# Never store passwords in scripts or CLI history.
docker tag order-api:2026.11.29 \
  registry.example.invalid/commerce/order-api:2026.11.29
docker push registry.example.invalid/commerce/order-api:2026.11.29
```

Never rely on `latest` as the source of truth for rollouts/rollbacks. Reference `image@sha256:<digest>` in manifests, or use immutable tags enforced against overwrites.

### 6.4. How Does ACK Pull Private Images?

Per ACR documentation updated November 2026, the **password-free helper** has restrictions based on cluster version and ACR instance edition. Cross-account pulls require both network connectivity and cross-account authorization. When password-free pull is unsupported for your version/edition, use safely managed/rotated `imagePullSecrets`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: order-api
  namespace: commerce
imagePullSecrets:
  - name: acr-pull
```

This snippet **does not create** Secret `acr-pull`; that Secret must come from a separate credential-management workflow. Never commit Docker registry passwords or base64-credential Secret YAMLs to Git. **RRSA for pods calling Alibaba Cloud APIs** and **kubelet/image-pull credentials** are two distinct paths to verify separately, even though some credential-helper components can leverage RRSA.

## 7. Translating Docker Compose to Kubernetes Resources

Compose runs multiple containers on a single host or dedicated runtime; Kubernetes schedules workloads across nodes with Service discovery and controllers. Not every directive has a 1:1 mapping.

| Docker/Compose | Appropriate Translation | Key Caveats |
| --- | --- | --- |
| `services.order-api.image` | Deployment container image | Tags/digests and pull permissions |
| `ports: "8080:8080"` | Container port + Service + Ingress | Do not expose public NodePorts by habit |
| `environment` | ConfigMap/Secret or external secret source | Never embed passwords in Git |
| `volumes: ./uploads:/data` | PVC/OSS/NAS or externalize state from pod | StorageClass/AZ/access modes/data migration |
| `depends_on` | Readiness, startup probes, retries/backoff | Does not guarantee all dependencies stay ready |
| `restart: always` | Deployment controller and kubelet behavior | Watch for crash loops; does not replace liveness |
| `healthcheck` | Startup/readiness/liveness probes | Pick the right probe semantics |
| `deploy.replicas` | Deployment replicas/HPA | Verify statelessness + DB pool capacity |
| `networks` | Service DNS, namespaces, NetworkPolicy, VPC/SG | Do not assume namespaces block traffic by default |
| Cron/script `scheduler` | CronJob/Job or external scheduler service | Prevent duplicate runs during migration |
| `secrets` | Secret/external secrets/CSI | Base64 is not encryption |
| `logging` | stdout/stderr + SLS collector | Rotation/indexing/retention and secret redaction |

### 7.1. Classifying Workloads Before Writing Manifests

- **Deployment:** stateless APIs and workers whose pods can be replaced flexibly.
- **StatefulSet:** requires stable pod identity/network/storage; suitable for certain stateful systems only with proper storage/backups.
- **Job:** run-to-completion tasks.
- **CronJob:** scheduled tasks; evaluate concurrency policies, deadlines, and idempotency.
- **DaemonSet:** agents that must run on nodes per policy.

Never drop a production MySQL container into a stateless Deployment just because it was a `service` in Compose. For data requiring RPO/RTO, use managed RDS or a stateful architecture with proven operators and backups.

## 8. ConfigMaps, Secrets, and Workload Identity

### 8.1. Separating Configuration by Sensitivity

| Data | Where to Place | Why |
| --- | --- | --- |
| `SPRING_PROFILES_ACTIVE`, log level, service port | Non-sensitive ConfigMap/Helm values | Easy to version per environment |
| Non-sensitive feature flags | ConfigMap or feature-flag service | Auditable updates |
| Private RDS endpoint, OSS bucket name | ConfigMap or centralized config | Not necessarily secret, but must match region/env |
| RDS password, OAuth client secret, signing key | Secrets Manager/KMS and protected Kubernetes Secret | Kept out of images/Git/logs |
| Cloud API credentials | RAM role + STS via RRSA if applicable | Avoids long-lived AccessKeys |
| TLS private keys | Secret or certificate service | Rotatable with restricted read access |

**Never store plaintext secrets in Git.** Kubernetes Secrets store values **base64-encoded** by default, not end-to-end encrypted; enable etcd encryption and strict RBAC per cluster config, and integrate with Alibaba Cloud KMS/Secrets Manager.

### 8.2. Example Spring Boot ConfigMap

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: order-api-config
  namespace: commerce
data:
  SPRING_PROFILES_ACTIVE: "prod"
  SERVER_PORT: "8080"
  MANAGEMENT_ENDPOINT_HEALTH_PROBES_ENABLED: "true"
  APP_OSS_BUCKET: "commerce-private-prod"
  APP_OSS_REGION: "ap-southeast-1"
```

Keys like `APP_OSS_BUCKET` and `APP_OSS_REGION` only take effect if your application is coded to read them. Spring Boot natively reads standard properties like `SPRING_PROFILES_ACTIVE`; do not assume arbitrary `APP_*` variables auto-bind to the OSS client.

### 8.3. Secret References in a Deployment

Assuming a controller/secret manager created Secret `order-api-db` in namespace `commerce` with keys `username` and `password`, pods can reference them without putting secrets in the manifest:

```yaml
env:
  - name: SPRING_DATASOURCE_USERNAME
    valueFrom:
      secretKeyRef:
        name: order-api-db
        key: username
  - name: SPRING_DATASOURCE_PASSWORD
    valueFrom:
      secretKeyRef:
        name: order-api-db
        key: password
```

This is a **container spec snippet**, not a standalone resource file. If the Secret does not exist yet, pods fail to start. When updating ConfigMaps/Secrets injected as environment variables, **running pods do not pick up new env values automatically**; perform a restart/rolling update per runbook. Volume-mounted ConfigMaps update files differently, yet the app must still support reloading if changes are expected without restarting.

Avoid running `kubectl create secret ... --from-literal=password=...` in shared terminals where passwords leak into shell history. Prefer secret synchronization with RBAC/rotation and audit logging.

### 8.4. RRSA Instead of Node-Wide Credentials

Alibaba Cloud ACK supports **RAM Roles for Service Accounts (RRSA)** on eligible clusters/versions. A workload ServiceAccount obtains an OIDC token and calls `AssumeRoleWithOIDC` to receive STS credentials scoped to its RAM role. Unlike sharing a Worker RAM role across nodes, RRSA enforces per-pod/ServiceAccount permissions and prevents every pod on a node from inheriting broad cloud privileges.

Before enabling:

1. Enable RRSA/OIDC on a supported cluster.
2. Create a RAM role whose trust policy restricts the OIDC provider, audience, and subject `system:serviceaccount:commerce:order-api`.
3. Grant least-privilege OSS/KMS/Cloud API permissions to the role; avoid `oss:*` across all buckets.
4. Bind the role to the target Kubernetes ServiceAccount per ACK docs and verify STS token refresh.
5. Test that a pod with that role can read authorized objects and gets denied on out-of-scope buckets.

Never invent role ARNs or annotation formats without checking SDK/cluster add-on docs: RRSA binding configuration can vary with how ACK was provisioned. Spring Boot apps require an Alibaba Cloud SDK supporting the appropriate OIDC credential provider chain; do not manually provision static RAM user AccessKeys.

## 9. Sample Manifests: Deployment and Service for `order-api`

Prerequisites before applying: namespace `commerce`, ServiceAccount `order-api`, ConfigMap `order-api-config`, Secret `order-api-db`, and the private ACR image already exist; cluster networking and permissions are configured.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  namespace: commerce
  labels:
    app: order-api
spec:
  replicas: 3
  revisionHistoryLimit: 5
  minReadySeconds: 10
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
        version: v2
    spec:
      serviceAccountName: order-api
      terminationGracePeriodSeconds: 45
      containers:
        - name: order-api
          image: registry.example.invalid/commerce/order-api:2026.11.29
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          envFrom:
            - configMapRef:
                name: order-api-config
          env:
            - name: SPRING_DATASOURCE_URL
              value: "jdbc:mysql://rds-private.example.invalid:3306/orders"
            - name: SPRING_DATASOURCE_USERNAME
              valueFrom:
                secretKeyRef:
                  name: order-api-db
                  key: username
            - name: SPRING_DATASOURCE_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: order-api-db
                  key: password
          resources:
            requests:
              cpu: 300m
              memory: 512Mi
            limits:
              memory: 1Gi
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
            timeoutSeconds: 2
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
---
apiVersion: v1
kind: Service
metadata:
  name: order-api
  namespace: commerce
spec:
  type: ClusterIP
  selector:
    app: order-api
  ports:
    - name: http
      port: 80
      targetPort: 8080
```

### 9.1. Items to Fix Before Use

- `registry.example.invalid` and `rds-private.example.invalid` are **unreachable placeholders** and must be replaced with real endpoints.
- Verify namespace, database name, schema, feature flags, JWT issuer, TLS truststore, timezone, and VPC path.
- Enable Spring Boot Actuator probes matching your app version; do not expose all management endpoints publicly.
- `resources` values are illustrative baselines; measure CPU/RAM/GC/connection pools via load tests. `maxUnavailable: 0` only rolls smoothly if the cluster has spare capacity for `maxSurge: 1`.
- Do not hardcode `version: v2` in templates and forget to update it across releases; use commit/image digest labels for observability.
- Readiness must reflect ability to serve traffic; liveness should not restart every pod on transient DB glitches.
- A `Service` creates only an internal endpoint; public exposure needs Ingress/ALB and matching network policies.

### 9.2. Controlled Apply Commands

```bash
kubectl config get-contexts
kubectl --context ack-lab -n commerce get serviceaccount order-api
kubectl --context ack-lab -n commerce get configmap order-api-config
kubectl --context ack-lab -n commerce get secret order-api-db

# Only validate schemas/permissions without persisting resources.
kubectl --context ack-lab apply --dry-run=server -f ./manifests/

# After review and replacing all placeholders with lab values:
kubectl --context ack-lab apply -f ./manifests/
kubectl --context ack-lab -n commerce rollout status deployment/order-api --timeout=10m
kubectl --context ack-lab -n commerce get deployment,pods,service -l app=order-api
```

**Note:** `get secret` above prints only tabular names/metadata; never dump Secret values to logs. Be careful with `kubectl get secret -o yaml` or `kubectl describe pod` as they can expose sensitive metadata. `kubectl --context ack-lab` works only if that context exists locally; verify cluster/account/region before any write command.

## 10. Exposing the API via ALB Ingress

ACK supports multiple ingress/networking models depending on cluster setup. The **ALB Ingress Controller** uses `AlbConfig` to link ALB instances, listeners, and an IngressClass. The controller watches Ingresses and updates ALB rules/backends. To use the example below, the cluster must already have the ALB Ingress Controller, an `AlbConfig` resource, and the `alb` IngressClass, plus a configured TLS secret or certificate.

Example Ingress routing to `order-api`:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: order-api
  namespace: commerce
spec:
  ingressClassName: alb
  tls:
    - hosts:
        - api.example.invalid
      secretName: order-api-tls
  rules:
    - host: api.example.invalid
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: order-api
                port:
                  number: 80
```

This is a **reference manifest** and will not serve public traffic without ALB/listener/TLS setup. Depending on the ALB Ingress Controller, TLS certificates may be managed via `AlbConfig`/Certificate Management Service and Ingress annotations rather than a Kubernetes TLS Secret; check docs for your **exact controller/version** to avoid misconfiguration. `api.example.invalid` is just a placeholder.

Per ACK docs, when using **Flannel** as the network plugin, backend Services for ALB Ingress may have to be `NodePort` or `LoadBalancer`; `ClusterIP` above assumes a compatible setup such as **Terway**. Never switch Service types arbitrarily without checking CNI/ALB requirements.

### 10.1. Pre-Cutover Checks

| Item | Required Evidence |
| --- | --- |
| ALB/Ingress | `AlbConfig`, IngressClass, listeners, backend health, and host/path routing |
| TLS | Valid certificate, domain/SNI, cipher policies, expiration |
| Network | VPC/vSwitch, security groups, NetworkPolicy, WAF, valid CORS |
| App | Pods Ready, right endpoints, connection draining on pod termination |
| DNS | TTL, current records, and cutover/fallback plan |
| Auth | OAuth/JWT issuer/audience, cookies, trusted proxy headers |
| Cost | ALB/LCU charges, EIP/CDT if public, WAF, and SLS access logs |

Replacing an Nginx container on ECS with ALB **does not guarantee identical HTTP behavior**. Test large uploads, WebSockets/SSE, timeouts, HTTP/2, header forwarding, client source IP `X-Forwarded-For`, and rate limiting as needed.

## 11. Migrating Data and Persistent Volumes

### 11.1. Never Treat Container Images as Data Storage

Data written to a container's writable layer does not travel with built/pushed images. Local host volumes also do not auto-migrate when launching a Deployment on ACK.

| Data Type | Target to Consider | Migration Method |
| --- | --- | --- |
| MySQL/PostgreSQL database | RDS or protected stateful DB | Dump/restore, DTS full + incremental, backup/PITR |
| Public/static files | OSS + CDN if applicable | Sync/ossimport, checksums, metadata, and URL migration |
| Private files | Private OSS bucket, RAM/KMS permissions | Verified copy with strict access controls |
| Volumes needing POSIX/shared filesystem | NAS/CPFS or compatible PVC | File-level migration, rsync, backup/restore |
| Block disks for stateful workloads | ACK CSI cloud disk PVC | Snapshot/restore/copy per topology/AZ |
| Redis cache | Tair/Redis + warm-up | Rebuildable if truly pure cache; watch sessions |
| Queues/messages | Managed queue/broker or compatible service | Export/replay/dual-run by schema and offset |
| Disposable temp files | `emptyDir` inside pod | No migration needed |

### 11.2. Kubernetes StorageClass/PVC on ACK

ACK provides StorageClasses backed by **CSI** and cloud disks. Example PVC (verify StorageClass name in the target cluster):

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: order-attachments
  namespace: commerce
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: alicloud-disk-topology-alltype
  resources:
    requests:
      storage: 20Gi
```

This example **provisions an empty volume** and carries no data from the source server. `ReadWriteOnce` cloud disks have node/AZ topology limits and are not shared filesystems across replicas. If 3 pods need shared file access, RWO cloud disks may be unsuitable; consider OSS/NAS or decoupling state from containers. ACK docs describe `alicloud-disk-topology-alltype` with `WaitForFirstConsumer` to account for pod scheduling before creating the disk in the right zone; verify its presence in your target cluster.

**Never copy source PV/PVC manifests carrying `volumeHandle`, old CSI drivers, `claimRef`, or source-cluster AZ affinity into ACK expecting data to appear.** Use restore/migration methods compatible with the target cluster's storage backend and plugins.

### 11.3. Backup Center and Kubernetes Migration

For self-managed Kubernetes clusters connected as **ACK One registered clusters**, Alibaba Cloud provides **Backup Center** workflows to back up application resources and PV data and restore into target ACK clusters. Docs updated May–Sep 2026 note:

- In certain workflows, the registered source cluster, ACK destination, and OSS backup bucket must be in the same region.
- Target clusters must use **CSI**; specific migration paths do not support restoring to clusters using **FlexVolume** or incompatible CSI-compatible controllers.
- Target components such as **ACR credential helper, ALB Ingress/AlbConfig, and CSI drivers** must be installed/configured **before** restore.
- `migrate-controller` (Velero-based) can back up Kubernetes resources and PV data via snapshots/cloud backups under supported modes.
- Kubernetes resource backups **do not replace** migrating external DBs, IAM/credentials, network infrastructure, or DNS.

These constraints apply to **specific workflows** rather than every cluster/region uniformly. For **cross-region** moves, follow dedicated cross-region guides and test replication, storage restore, and network/permissions. Never equate Restore Job Success with a usable application.

### 11.4. Migrating RDS MySQL/Databases

If source MySQL runs on ECS or on-premises, options include:

1. **Backup/dump + restore** when dataset size is small or downtime can be long.
2. **Data Transmission Service (DTS)** with initial full migration and incremental sync when engine/version/network/permissions are supported.
3. **Application-level dual-write/CDC** with explicit business design, though complex due to ordering, idempotency, conflict, and cutover controls.

Conceptual DTS runbook:

1. Identify engine/version, schema, charset/collation, timezone, SQL modes, and large tables.
2. Prepare source → DTS → target RDS connectivity, VPC/security allowlists, and least-privilege accounts; test latency and bandwidth.
3. Take a source backup and **recovery point**; verify restore before migrating.
4. Run full migration per service docs, then incremental sync; monitor replication lag and errors.
5. Compare table counts, batch checksums, critical orders, constraints, secondary indexes, and stored routines if any.
6. At cutover, **stop/freeze write sources** per plan, wait for incremental lag to reach threshold, record the last committed transaction checkpoint.
7. Switch ACK app to target RDS and open traffic after testing; **never let both systems write independently** without conflict resolution.
8. Keep source available for the rollback window; do not delete source DB/backups the moment ACK starts returning 200.

DTS conditions vary by source engine/target edition and region. Certain objects/tables/DDLs do not sync identically; inspect precheck reports and actual job support limits. **Lag = 0 only indicates sync caught up at that instant**, not that every business transaction is consistent.

### 11.5. Moving Files to OSS

From a local folder `/data/invoices`, use supported file sync tools or **`ossimport`** per source/target support. Ensure you:

- Inventory keys/paths, sizes, trusted checksums, MIME types, metadata, ACLs, encryption, and access rights.
- Define object key conventions instead of old absolute paths; prevent path traversal or key collisions.
- Copy in batches, retry with backoff, monitor files arriving during transfer.
- Reconcile counts, bytes, and sample/full hashes per policy.
- If apps immediately read newly written files, confirm how DB records map to object keys and handle eventual workflows.
- For private files, keep OSS buckets private with prefix-scoped RAM policies; never switch to public-read just to simplify URLs.

If a write freeze is required, log freeze time and last-modified checkpoint; never claim "copy complete" while users keep creating new files at source. Updating local file paths in DB/apps must be designed compatibly or fronted by an adapter layer.

## 12. CronJobs, Workers, Sessions, and Out-of-Cluster Dependencies

### 12.1. Preventing Duplicate Job Runs During Parallel Run

A major migration error is letting **both source and ACK run schedulers/consumers simultaneously**:

- Cron sends notification emails twice;
- Two consumers grab non-competing jobs;
- Payment tasks fire twice;
- Batch jobs overwrite aggregated summaries.

While running in parallel for validation, suspend `CronJob`s or side-effect feature flags at the target; enable them **at the exact cutover moment** after owner sign-off. For a Kubernetes CronJob:

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: report-refresh
  namespace: commerce
spec:
  schedule: "0 2 * * *"
  timeZone: "Etc/UTC"
  suspend: true
  concurrencyPolicy: Forbid
  jobTemplate:
    spec:
      template:
        spec:
          restartPolicy: OnFailure
          containers:
            - name: worker
              image: registry.example.invalid/commerce/report-worker:2026.11.29
```

`suspend: true` prevents CronJob from scheduling runs during validation; upon re-enabling, watch Kubernetes missed-schedule behavior and `startingDeadlineSeconds`. `concurrencyPolicy: Forbid` only prevents overlapping runs **of that same CronJob in the same cluster**—it cannot stop the source host's cron or external workflows. Idempotency remains essential.

### 12.2. Sessions and Statelessness

Before scaling replicas, move sessions from local JVM memory to an appropriate store like Redis/Tair or token-based sessions per architecture. During rollouts/cutover, if user login state resides only on source ECS, users get logged out or fail requests. Load-balancer sticky sessions can be a stopgap, not a substitute for real HA state management.

### 12.3. Dependencies and DNS

List callback URLs/webhooks, certificate chains, outbound IP allowlists, NAT/EIP, DNS resolution, proxies, mTLS, and SSO redirect URIs. Once ACK uses new egress IPs, partners allowlisting only old EIPs may reject calls. **Outbound paths** and **inbound paths** are separate cutover concerns.

## 13. Post-Migration CI/CD and GitOps

Legacy ops often look like `ssh host && docker compose pull && docker compose up -d`. After moving to ACK, adopt versioned artifacts and declarative configs:

```mermaid
flowchart LR
    SRC[Git application source] --> CI[CI test / build / scan]
    CI --> ACR[ACR image digest]
    ACR --> PR[PR updating image manifest]
    CONFIG[Git Helm/Kustomize overlays] --> PR
    PR --> REVIEW[Review + policy checks]
    REVIEW --> GITOPS[Argo CD / Flux]
    GITOPS --> ACK[ACK Deployment / Ingress]
    ACK --> OBS[ARMS/SLS/CloudMonitor]
    OBS --> DECIDE[SLO approve / rollback]
    DECIDE -. Revert Git .-> PR
```

### 13.1. Keep Environment Configs Separated

Kustomize example:

```text
k8s/
  base/
    deployment.yaml
    service.yaml
    kustomization.yaml
  overlays/
    dev/
      kustomization.yaml
      configmap.yaml
    staging/
      kustomization.yaml
      configmap.yaml
    prod/
      kustomization.yaml
      configmap.yaml
```

Or Helm charts with `values-dev.yaml`, `values-staging.yaml`, and `values-prod.yaml`—**never** commit plaintext secrets inside Helm values. Use secret manager integrations or secret references; changes touching RAM, storage, `AlbConfig`, and CSI require separate review.

### 13.2. Quality Gates

- **Pre-deploy:** unit/integration tests, image scans, SAST/IaC/security checks, schema compatibility, secret scanning.
- **Pre-promote:** manifest validation (schema, RBAC, quotas, NetworkPolicy), image pull tests, smoke tests, API contracts, DB/OSS permissions.
- **During rollout:** readiness, p95/5xx per version, RDS connections, queue lag, ALB healthy targets, and autoscaling.
- **Post-cutover:** synthetic business transactions, error budgets, logs/traces, data reconciliation, costs.

A GitOps controller will overwrite manual `kubectl patch`/`rollout undo` if Git still holds the faulty config. Sustainable rollback requires **reverting the commit or updating desired state in Git**, while handling data if incompatible schema changes or irreversible side effects occurred.

## 14. Phased Migration Execution Plan

### Phase 0 — Assessment and Approval

1. Complete inventory, source/target diagrams, dependency graph, and data classification.
2. Define RPO/RTO/SLO, downtime tolerance, data freeze points, and fallbacks.
3. Choose the migration approach for Docker/Compose or self-managed Kubernetes.
4. Estimate **parallel-run** costs and migration expenses (ECS/ACK, ALB, RDS, OSS, DTS, NAT, SLS, ARMS).
5. Assign owners for app, DB, network, IAM, security, QA, and incident command.

### Phase 1 — Build the ACK Landing Zone

1. Create VPC/vSwitch/node pools and ACK cluster per organizational standards, avoiding routine root/main account use.
2. Install and verify CSI/CNI, ALB Ingress Controller if needed, monitoring/logging, autoscalers, and cluster backup components.
3. Provision RAM/RBAC, ServiceAccounts, RRSA, or workload image-pull credentials.
4. Set up private RDS/OSS/queues/networks and secrets without enabling public production traffic.
5. Run baseline tests for DNS, registry pulls, storage provisioning, ingress health, and error visibility.

### Phase 2 — Container, Image, and Config Migration

1. Rebuild/copy images to ACR, scan for vulnerabilities, and pin image digests.
2. Translate Compose/manifests into Deployment/Service/Ingress/ConfigMap/Secret references.
3. Externalize environment configs, removing `localhost`, host filesystem paths, and container-to-host networking assumptions.
4. Deploy staging/preview on ACK; test readiness, graceful shutdown, RBAC, RAM, and app logging.
5. Test HPA/scaling, realistic load, node/AZ placement, and DB connection budgets.

### Phase 3 — Data Migration and Integrity

1. Select backup/restore and data strategy matching RPO/RTO.
2. Run initial DB/file bulk copy; enable incremental sync where supported if low downtime is needed.
3. Reconcile counts, checksums, and business invariants; verify access permissions on target data.
4. For stateful Kubernetes, verify CSI/StorageClass/restore paths; never equate PV backups with DB consistency.
5. Test restoration/rollback from backups before cutover.

### Phase 4 — Parallel Validation

1. Route test traffic or controlled canary traffic to ACK only after safeguarding side effects.
2. Compare status codes, response schemas, latency, DB/OSS outputs, queues, tenant isolation, and logs between source/target.
3. Run performance tests and checkout/order-creation smoke tests; watch per-revision SLOs.
4. Confirm outbound IP allowlists, OAuth redirect URIs, webhook callbacks, and certificates.
5. Fix discrepancies, record changelogs, and close blockers before the cutover window.

### Phase 5 — Cutover and Observation

1. Announce maintenance/cutover window; freeze unrelated changes.
2. Designate a **single coordinator** and task executors.
3. Lower DNS TTL beforehand per procedure (if DNS handles routing).
4. Where needed, pause or restrict writes on source; wait for incremental sync and record checkpoint.
5. Switch DB/OSS references, intentionally enable workers, and route traffic to ACK.
6. Observe SLOs, business transactions, data consistency, and dependency health; expand traffic in stages if supported.
7. Declare recovery/cutover complete only when both technical **and business** criteria pass.
8. Keep source in a controlled rollback-ready state through the approved window; never destroy immediately.

### Phase 6 — Stabilize and Decommission

1. Compare billing/operations and SLOs after 1–2 representative load cycles.
2. Run backup/restore drills on new ACK/RDS/OSS, updating runbooks, alerts, and dashboards.
3. Revoke temporary secrets/permissions; clean up unused NAT/EIP/ALB/host/registry resources after checking dependencies.
4. Obtain written sign-off from business/data owners before deleting sources per retention and legal rules.
5. Produce a post-migration review documenting action items, owners, and actual incurred costs.

## 15. Cutover, RPO/RTO, and Real-World Rollback

### 15.1. RPO/RTO Are Not Just Backups

| Metric | Definition in Migration | How to Measure |
| --- | --- | --- |
| **RPO** | Maximum data loss tolerated during switch or rollback | Compare last committed source transaction/checkpoint with target data |
| **RTO** | Time to restore service to acceptable operation during an incident | From impact onset until business API succeeds and SLO holds |
| **Cutover duration** | Time from window start until target serves traffic | Timeline of DNS, sync, validation |
| **Rollback duration** | Time to return to authorized serving at source | From rollback decision until test transactions PASS |
| **Data consistency** | Accuracy of RDS/OSS/events against checkpoint | Queries, hashes, invariants, reconciliation |

If both source and target stay writable during canary, a clear data-consistency model is mandatory; "rolling back traffic via DNS" cannot automatically undo data written at the target. For ordering systems, the safer pattern is typically a **single writer** switching at a transaction checkpoint, unless a purpose-built dual-write design is proven.

### 15.2. DNS Cutover Has Propagation Lag

Low DNS TTLs do not guarantee every client switches IPs immediately due to resolver caches and HTTP keep-alive connections. ALB canary/weighted routing, where supported, controls traffic more precisely, though controller/region limits must be checked and per-version telemetry is needed. When shifting DNS, test from multiple resolvers/regions/clients and verify certificates/SNI and IPv4/IPv6.

### 15.3. Rollback Decision Table

| Scenario | Action to Consider | Limitations |
| --- | --- | --- |
| `v2` crashes/5xx rises, data still compatible | Drain ACK traffic, revert to source or old release | DNS/LB propagation and in-flight requests |
| Target RDS not fully synced | Keep write freeze/roll back cutover per runbook | New target writes may require reconciliation |
| Wrong RAM/OSS config | Fix scoped role/policy or revert release | Never open whole-bucket rights as a quick fix |
| PV restore fails | Stop activating stateful app, pick another backup/restore | PV restore does not automatically roll back external DB |
| Target data written under new schema | Roll back only if old app/schema still reads it or reverse conversion exists | Risk of irreversible data loss/mutation |
| Duplicate queue/worker runs | Intentionally pause consumers/jobs, verify idempotency | Must reconcile side effects already executed |

Every rollback requires an **owner, triggers/thresholds, execution steps, evidence, and success criteria**. Never leave recovery procedures solely inside an engineer's head.

## 16. Testing Before and After Moving to ACK

### 16.1. Acceptance Matrix

| Category | Tests | PASS Criteria |
| --- | --- | --- |
| Image | ACR pull, startup, arch compatibility | Pod Ready, no `ImagePullBackOff`, exact digest |
| Config | ConfigMap/env/secret references | App reads expected non-sensitive config, zero leaked secrets |
| IAM | ServiceAccount/RRSA/STS | App reads/writes only granted resources; `AccessDenied` outside scope |
| Network | ALB, TLS, DNS, RDS/OSS endpoints | Controlled ingress/egress, no public DB |
| Application | API contracts, authentication, checkout | Business results consistent between source and target |
| Data | RDS counts/invariants, OSS hashes, queue offsets | Meets consistency at defined checkpoint |
| Resilience | Rolling updates, pod termination, node failure | No SLO violation under allowed test conditions |
| Performance | p95/p99, 5xx, RPS, memory/GC | Meets SLO under representative load |
| Scaling | HPA and node autoscaling | No prolonged Pending, DB pool keeps headroom |
| Observability | Traces/logs/metrics/alerts | Can trace failing requests and revisions |
| Disaster recovery | Sample backup/restore, keys, and RAM | Restore drill PASSES, owner/runbook assigned |
| Cost | ACK/ECS/RDS/OSS/ALB/NAT/SLS/ACR | Baseline plus new cost forecast/actuals recorded |

### 16.2. Measuring Meaningful Throughput

Do not test only `/actuator/health`. For `order-api`, test listing/fetching orders, creating orders with DB writes, file attachments, cache misses, transaction rollbacks on error, and idempotent retries. Keeping 5xx under 1% while creating duplicate orders is still a **failed** migration.

### 16.3. Information and Data Security

- Never use sensitive production data in unapproved staging environments.
- Never commit credentials to Git/Kubernetes manifests; secure snapshots, backups, SQL dumps, and logs.
- Never make RDS/OSS public-read or publicly exposed just to get cluster connectivity working.
- Audit Kubernetes RBAC/NetworkPolicy, pod security, image vulnerabilities, and KMS/Secrets Manager permissions.
- Clean up source credentials/accounts after cutover under control; avoid revoking while the rollback window remains open.

## 17. Monitoring and Troubleshooting Common Migration Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `ImagePullBackOff` | Bad ACR domain/creds, missing repo/tag, network error | Check image digest, permissions, password-free helper/`imagePullSecret` |
| `CrashLoopBackOff` | Bad entrypoint, missing config, JVM OOM, incompatible runtime | Inspect logs, events, startup cmd, resources, app health |
| `CreateContainerConfigError` | Missing Secret/ConfigMap key | Check refs in namespace, secret synchronization |
| `Pending` | Insufficient node quota/IPs, affinity/taints, unbound PVC | Check scheduler events, node pool, StorageClass |
| `0/1 Ready` | Wrong probe path, port mismatch, app slow to start | Check Spring Actuator config, readiness logs |
| ALB returns 502/503 | Unhealthy backend, bad Ingress/`AlbConfig`, CNI or Service type | Check controller logs, endpoints, targets, SG/TLS |
| App cannot reach RDS | Wrong private endpoint, SG allowlist, VPC route, DB creds | Test DNS/routes/SG, DB connection, and RAM |
| OSS returns `AccessDenied` | Bad RAM/RRSA or bucket policy; missing KMS rights | Check exact role, token, bucket/prefix, KMS |
| New ConfigMap has no effect | Env vars do not auto-refresh inside pods | Rolling restart via GitOps after change |
| New files vanish on pod swap | Written to writable layer/`emptyDir` instead of OSS/PVC | Externalize storage, backups, and data migration |
| Jobs run twice | Both source cron and ACK CronJob active | Disable one scheduler source, reconcile idempotency |
| DB counts diverge | Incremental sync lag, writes still open, table filters | Freeze/checkpoint and reconcile data |
| Cost spikes sharply | Parallel clusters/RDS/ALB running, excessive SLS logs | Cost Analysis, tags, confirm decommission plan |
| `kubectl forbidden` | Missing RAM or Kubernetes RBAC permissions | Inspect both permission layers |
| GitOps reverts to broken release | Manual fix omitted updating Git desired state | Revert commit/sync and control controller |

When debugging, isolate by layer: **image → Pod → Service/DNS → Ingress → dependencies → data → identity → metrics**. Never "fix" problems by granting broad `cluster-admin`/RAM AdministratorAccess or disabling TLS and network controls.

## 18. Lab Exercise: Migrating `order-api` from Docker/ECS to ACK

**Lab environment:** a sample Spring Boot app, existing image on Docker/ECS, test MySQL and files, an ACK cluster in an authorized Alibaba Cloud account/region. If lacking permission to create ACK/RDS/ALB, execute the design portion as manifests, diagrams, runbooks, and `dry-run` evidence instead of billable resources.

### Part A — Inventory and Assessment

1. List 1–2 service containers, environment variables (redacting secrets), image versions, ports, mounts, and dependencies.
2. Classify which variables go to ConfigMap, Secret, or RRSA; which data goes to RDS/OSS/PVC.
3. Identify target region/VPC/vSwitch/CNI/CSI/node pools and quotas/costs.
4. Set lab RPO/RTO/SLOs: e.g., **RPO = 5 minutes**, **RTO = 30 minutes**, HTTP 5xx < 1%, p95 under 400 ms in tests; these targets are team-defined.

### Part B — Containers and Manifests

1. Rebuild/push image to ACR with an immutable tag and record the digest.
2. Create namespace `commerce` per team permissions and conventions.
3. Provision ConfigMap `order-api-config` and Secret `order-api-db` via approved management sources.
4. Create/verify ServiceAccount and RAM role/RRSA or appropriate cloud credential mechanism.
5. Create Deployment/Service, validate manifests, and apply to lab ACK.
6. Check startup/readiness/liveness, graceful shutdown, logs, and metrics.

### Part C — Data and Ingress

1. Using test MySQL data, run backup/restore or appropriate migration into test RDS; reconcile counts/invariants.
2. Migrate sample files to private OSS; check object keys, metadata, checksums, and permissions.
3. Install ALB Ingress Controller/`AlbConfig`/IngressClass **if supported and approved in the environment**.
4. Route the lab API through a test hostname/TLS; verify `Host` header, health, TLS, response codes.
5. Disable tasks with real side effects, test read/write with lab data, and verify queues/workers do not duplicate work.

### Part D — Cutover Rehearsal and Rollback

1. Prepare source `v1` and ACK `v2` running in parallel against test data.
2. Set a final transaction checkpoint, simulate write freeze and data catch-up.
3. Shift test traffic from source to ACK, recording start/completion timestamps.
4. Inject a readiness/Ingress fault in the lab and roll back to source or v1 image per runbook; observe recovery time.
5. Check DB/OSS consistency and verify GitOps desired state does not redeploy the broken version.

### Part E — Acceptance Report

```text
SERVICE_NAME:          CLOUD_PROVIDERS_ALIBABA
Lesson:                Migrating Containers and Configurations to ACK
Source runtime:        <Docker Compose / ECS / self-managed Kubernetes>
Destination:           <ACK cluster, region, namespace>
Owners:                <App / DB / Platform / Security>
RPO / RTO / SLO:       <targets>
Image source → ACR:   <repo, tag, digest>
Workloads:             <Deployment/StatefulSet/Job/CronJob>
Config/Secrets:        <ConfigMap/Secret manager/RRSA>
Ingress/network:       <ALBConfig/IngressClass, DNS, TLS, SG>
Storage/data:          <RDS, OSS, PVC, migration checkpoint>
Validation:            <dry-run, rollout, smoke, load, security>
Cutover plan:          <time UTC, write freeze, traffic switch>
Rollback plan:         <triggers, owners, steps and limits>
Observed RPO/RTO:      <measured/unknown with reason>
Cost:                  <parallel run and target steady state>
Evidence:              <logs, checksums, dashboards, Git PRs>
Outcome:               <PASS / PARTIAL / FAIL>
Open risks/actions:    <owner, deadline, acceptance criteria>
```

**Pass criteria:** image runs stably on ACK with valid config/secrets; Service/Ingress work; RDS/OSS or PVs are migrated and verified while app handles real lab transactions; evidence shows duplicate jobs prevented and least-privilege IAM verified; cutover/rollback rehearsed with scoped RPO/RTO and cost estimates.

## 19. Pre-Production Cutover Checklist

- [ ] Workload, dependency, secret, and storage inventories confirmed by owners.
- [ ] ACK region/VPC/vSwitch/CNI/CSI/node pools/quotas match design.
- [ ] ACR images pinned by version/digest and vulnerability-scanned.
- [ ] RAM/RBAC, ServiceAccount/RRSA, and pull credentials verified for least privilege.
- [ ] ConfigMap/Secret leaks prevented in Git, CI logs, and images.
- [ ] DB/file backups restore-tested; incremental sync and checksums/invariants pass.
- [ ] No workload keeps critical business state inside writable container filesystems.
- [ ] Ingress/`AlbConfig`/TLS/DNS/callbacks/outbound allowlists fully tested.
- [ ] Readiness, graceful shutdown, HPA/node capacity, and monitoring ready.
- [ ] SLO tests pass under representative traffic, not just health endpoints.
- [ ] Cron/consumers/webhooks prevented from duplicating work while source and ACK coexist.
- [ ] Owners, change freeze, UTC timeline, communications, and rollback triggers set.
- [ ] GitOps desired state matches serving state with no unintended drift.
- [ ] Parallel-run budget and old-environment billing stop date planned.
- [ ] Decommission timing, retention/backups, and source credential revocation defined.

## 20. Mistakes to Avoid

1. **Thinking moving the image completes migration:** apps still rely on config, data, and networking.
2. **Dumping the whole `.env` into a ConfigMap:** leaks DB passwords, AccessKeys, or secrets via Git.
3. **Treating base64 Secrets as strong encryption:** values are trivially decoded by anyone with Secret read rights.
4. **Sharing one Worker RAM role across all pods:** overly broad cloud credentials if any pod is compromised.
5. **Copying Kubernetes YAML with dynamic metadata and source PVs:** fails on schema, claim binding, or missing data.
6. **Ignoring CNI before using ALB Ingress:** `ClusterIP`/`NodePort` behavior may not match.
7. **Keeping Docker Compose `localhost` for the database:** inside a pod, `localhost` is the pod itself.
8. **Writing uploads to `emptyDir` or container filesystem:** data disappears on reschedule.
9. **Running source cron and ACK CronJob simultaneously:** business actions execute twice.
10. **Switching DNS without freezing writes/checking sync lag:** source and target data diverge.
11. **Equating traffic rollback with database rollback:** new schemas and target writes may not reverse cleanly.
12. **Skipping quota or image-pull tests from ACK nodes:** rollouts stall in `Pending` or `ImagePullBackOff`.
13. **Overlooking private endpoints/egress NAT:** apps fail reaching OSS/RDS/payment APIs or incur surprise costs.
14. **GitOps continuously re-syncing the broken release after manual rollback:** desired state was left unedited.
15. **Skipping observability:** blind to per-revision error rates, RDS pools, and ALB target health.
16. **Deleting the old environment right after getting 200 OK:** loses rollback window, backups, and transaction review.
17. **Omitting parallel-run costs:** ACK, ECS, ALB, RDS, OSS, and logs all bill simultaneously during transition.
18. **Skipping business-level data validation:** matching `COUNT(*)` does not prove orders/invoice files match.

## 21. Self-Check Questions

1. Why can an image run on ACK yet the application migration still be considered a failure?
2. Which Compose elements cannot translate 1:1 into a Kubernetes Deployment?
3. When should Deployment, StatefulSet, Job, and CronJob be used on ACK?
4. Why does `depends_on` in Compose differ from Kubernetes readiness/liveness probes?
5. How must Docker `volumes: ./uploads:/data` be handled when multiple ACK pods run across different nodes?
6. How do ConfigMaps differ from Secrets? Does base64 encoding in a Kubernetes Secret secure credentials by itself?
7. What risk does RRSA reduce compared to sharing a Worker RAM role across all pods?
8. Why must both RAM permissions and Kubernetes RBAC be reviewed when granting ACK access?
9. What conditions must be met for pods to pull images from an ACR instance in another account?
10. Why does ALB Ingress need `AlbConfig`/controller, and why can Service types differ between Terway and Flannel?
11. Why does copying a PVC manifest not cause cloud disk data from a source cluster to appear in the target cluster?
12. How does DTS full + incremental migration reduce downtime, and why are checkpoints/write freezes still required?
13. When migrating with two CronJobs (source/target), does `concurrencyPolicy: Forbid` stop jobs on the source cluster?
14. If DNS already points to ACK and 100 orders are found missing, does rolling back routing automatically restore those records?
15. How do you measure actual RPO and RTO when migrating an app backed by RDS and OSS?
16. What costs arise while running both environments in parallel?
17. Why might running `kubectl rollout undo` while GitOps auto-sync is enabled fail to keep the rollback?

## 22. Official References

Read the following docs according to your target **Kubernetes version, ACK edition, CNI/CSI, and region**. Some ACK One/Backup Center steps have specific prerequisites; do not assume they fit every cluster.

- [Alibaba Cloud ACK — Overview of Kubernetes migration solutions](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/use-cases/migration-scheme-overview): image-syncer, DTS, and OSS migration tools.
- [Alibaba Cloud ACK — Migrate self-managed Kubernetes clusters to ACK](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/migrate-applications-from-self-managed-kubernetes-clusters-to-ack-clusters): ACK One registered clusters, source/target prerequisites, and Backup Center.
- [Alibaba Cloud ACK — Backup Center overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/backup-center-overview/): Velero, Kubernetes resource and PV backup/restore.
- [Alibaba Cloud ACK — Migrate applications across clusters in same region](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/migrate-applications-across-clusters-in-the-same-region): CSI, add-on, and restore limitations.
- [Alibaba Cloud ACK — RBAC authorization for cluster resources](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/grant-rbac-permissions-to-ram-users-or-ram-roles): difference between RAM and Kubernetes RBAC.
- [Alibaba Cloud ACK — Use RRSA for pod-level RAM permissions](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-rrsa-to-authorize-pods-to-access-different-cloud-services): temporary cloud credentials via ServiceAccount.
- [Alibaba Cloud ACR — Cross-account password-free image pulling](https://www.alibabacloud.com/help/en/acr/user-guide/use-secret-free-components-to-pull-images-across-accounts): edition/version and network/RAM conditions.
- [Alibaba Cloud ACK — Expose services with ALB Ingress](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/create-and-use-alb-ingress-to-expose-services-to-the-public): controller, `AlbConfig`/IngressClass, Service types.
- [Alibaba Cloud ACK — Configure ALB with AlbConfig](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-albconfigs-to-configure-alb-instances): VPC/vSwitch/TLS/listener requirements.
- [Alibaba Cloud ACK — Use dynamically provisioned disk volumes](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-dynamically-provisioned-disk-volumes): CSI PVCs and StorageClasses.
- [Alibaba Cloud Data Transmission Service](https://www.alibabacloud.com/help/en/dts/): full/incremental database migration and prechecks.
- [Alibaba Cloud OSS](https://www.alibabacloud.com/help/en/oss/): object storage, data migration, and access control.
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/), [ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/), [Secrets](https://kubernetes.io/docs/concepts/configuration/secret/), and [Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): foundational Kubernetes concepts and syntax.

**Key takeaway:** migrating containers to ACK is a **layered migration program**. Pushing images into ACR is only step one; you must translate Docker/host assumptions into Kubernetes primitives, separate config from secrets, design RAM/RBAC/RRSA, Ingress, and CSI, sync RDS/OSS/PVs, guard against duplicate jobs, operate GitOps, and rehearse cutover/rollback runbooks. Declare completion only when **the application, data, security, SLOs, and costs** are proven by real evidence.
