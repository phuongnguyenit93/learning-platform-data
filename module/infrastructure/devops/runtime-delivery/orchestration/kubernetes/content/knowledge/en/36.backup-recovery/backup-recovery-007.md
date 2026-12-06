# Restoring to a Test Cluster and Verifying Identities, Endpoints, and Dependencies

A Kubernetes backup is only truly valuable when **it can be restored under required conditions**. Tools reporting `Backup Completed` or creating Deployments in a new cluster do not prove the system has recovered: Services may lack Ready endpoints, Pods may fail to retrieve secret keys, applications may connect to the production database by mistake, or ServiceAccounts may be denied because identities and permissions changed. Practicing restores in an **isolated test cluster** is how these discrepancies are caught before a real disaster strikes.

This lesson belongs to the **Backup and Recovery** chapter of module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`. The module covers Kubernetes orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling, emphasizing desired state and safe operations. Here, the goal is **going from backup to a working service**, validating identities and endpoints in the new environment, checking data/network/security dependencies, measuring RPO/RTO compliance, and recording repeatable acceptance evidence.

## 1. Distinguishing "Resources Restored" from "Service Recovered"

Kubernetes stores multiple state layers. A Deployment YAML contains no database data; an etcd snapshot does not automatically contain data on PersistentVolumes; and a Secret restored from backup may carry credentials valid only in the source environment.

| Layer to Restore | Examples | What Must Be Verified |
| --- | --- | --- |
| **Kubernetes API state** | Namespace, Deployment, StatefulSet, Service, RBAC, CRD, ConfigMap, Secret, PDB | Valid object versions/schemas, active controllers, proper selectors and owners |
| **Application data** | Databases, object storage, queues, files on PVs, external DBs | Dedicated snapshots/backups, accurate timestamps, consistent restore, test reads/writes succeed |
| **Identity and trust** | ServiceAccounts, RoleBindings, kubeconfigs, tokens, TLS certs, CAs, cloud workload identity | Credentials work **in the test cluster**, never unintentionally exercising production rights |
| **Endpoints and routing** | Service/EndpointSlice, DNS, Ingress, Gateway, LoadBalancer | FQDNs, addresses, TLS SANs, ports, and backends point to the right test systems |
| **Operational dependencies** | CNI, CSI, CoreDNS, admission webhooks, operators, registries, KMS, secret stores | Compatible versions, reachable, authorized, never calling back into production |

**Core conclusion:** seeing `Running` in `kubectl get pods` only proves containers started; `Ready=True` is still insufficient to prove data is right and all business transactions work. A passing drill must test **data integrity, routing, permissions, and functionality**.

### Two Distinct Forms of Restore

1. **Restoring application resources into a freshly built clean test cluster:** typically pulls manifests/GitOps or Kubernetes object-level backup tools alongside volume and database snapshots/backups. This drill usually suits testing an application/namespace.
2. **Recovering control plane state from an etcd snapshot:** serves scenarios losing state of a self-managed cluster, requiring separate procedures for etcd membership, revisions, static Pods, CAs, certificates, kubelet, and API endpoints. **Never** treat copying an etcd snapshot to a test cluster and starting it up as equivalent to restoring application resources. On managed Kubernetes, raw etcd backup/restore permissions typically do not belong to users.

Recovery scope is driven by DR objectives. If the scenario is losing a namespace, test restoring the namespace plus data. If the scenario is losing an entire region or control plane, test infrastructure/cluster bootstrap flows, DNS failover, and corresponding data plane recovery. Do not mix the two forms without understanding each backup type's limits.

## 2. Mandatory Rule: The Test Cluster Must Be Isolated from Production

A recovery test cluster may contain personal data, API tokens, connection configs, and resources that generate traffic on Pod startup. A misrestored controller could send real emails, consume production queues, delete objects in real buckets, or register public endpoints/DNS. Isolation must be designed **before applying backups**, not merely patching `replicas: 0` after Pods start.

```mermaid
flowchart LR
    subgraph PROD[Production]
      A[Live workloads and data] --> B[Encrypted backups]
    end
    subgraph DR[Isolated test cluster]
      C[Approved objects and data restored] --> D[Check identities]
      D --> E[Check Services and endpoints]
      E --> F[Test substitute dependencies]
      F --> G[Evaluate RPO, RTO, and evidence]
    end
    B -->|read-only permissions, secure channel| C
    H[Separated Firewall, IAM, DNS] -.prevent unintended calls.-> DR
    F -.never call production.-> A
```

| Boundary | Safety Rule for Drills |
| --- | --- |
| **API context** | Use separate kubeconfig/roles for the test cluster; print current context before every mutating command |
| **Network egress** | Block routes to production DBs, queues, webhooks, email, payments, and side-effect APIs by default; allowlist only mock services |
| **Cloud IAM and secret stores** | Use dedicated DR projects/accounts/roles/keys; never re-grant production write permissions during restore tests |
| **DNS/Ingress/LB** | Use test-domain hostnames, separate LB addresses; never update production public DNS or create colliding records |
| **Sensitive data** | Restore only approved copies; prefer masking/pseudonymization if test goals allow; encrypt at rest and in transit |
| **Automation and GitOps** | Prevent unintended reconciliation, webhooks, CronJobs, operators, or autoscalers from acting on production at boot |
| **Teardown** | Maintain cleanup plans, TTLs, and verify zero leftover snapshots/Secrets/PVs/endpoints post-drill |

**NetworkPolicy alone is not a strong enough fence.** Policies only take effect if enforced by the network plugin and may miss node/hostNetwork traffic or other paths depending on the CNI. Combine firewalls/VPCs/security groups, routing, outbound proxies, IAM, DNS, and external access controls. Do not use production credentials to make tests "feel real" without explicit approval and guardrails.

## 3. Defining RPO, RTO, and Drill Objectives

- **Recovery Point Objective (RPO):** acceptable data loss comparing incident time against recoverable data points. For example, a 15-minute RPO requires a restore point no older than 15 minutes under defined conditions.
- **Recovery Time Objective (RTO):** maximum allowed time for the service to reach defined functionality after triggering recovery. RTO needs clear start/end markers: from incident declaration to verified business flow, not merely until `kubectl apply` exits.

A drill must define *scope, data, timestamps, and success criteria* upfront:

| Plan Field | Example to Fill Before Testing |
| --- | --- |
| Scenario | Application namespace loss, cluster loss, single zone loss, or PV corruption |
| Minimum service level | Read product catalog, place simulated order, query transactions from backup point |
| Backup used | Backup ID, UTC timestamp, resource scope, storage snapshot ID, checksum, location |
| Target vs. actual RPO | Delta between needed business data point and verifiable recovered point |
| Target vs. actual RTO | Duration from trigger time to passing business check |
| Allowed data/credentials to copy | Secret list, data requiring masking, decryption location, owner and approver |
| Acceptance evidence | Restore logs, readiness, checksum/row count, RBAC/TLS/HTTP/dependency checks, sign-off |

A Kubernetes API snapshot and a database backup taken at **two different timestamps** may not be application-consistent. Check whether backups support crash consistency or application consistency, and whether transaction logs/WAL, point-in-time recovery (PITR), or flush/quiesce are used. Never conclude RPO is met solely because the backup filename carries a recent date.

## 4. Preflight: Full Inventory of What Must Be Restored

Before restoring, list configuration sources and workload dependencies. A read-only inspection against the **source** cluster when authorized:

```bash
# Replace context and namespace with real names; NEVER print Secret data to stdout.
kubectl config get-contexts
kubectl config current-context
kubectl --context <source-context> -n shop get deploy,sts,ds,job,cronjob
kubectl --context <source-context> -n shop get svc,ingress,endpointslice
kubectl --context <source-context> -n shop get pvc,configmap,serviceaccount
kubectl --context <source-context> -n shop get role,rolebinding,networkpolicy,pdb
kubectl --context <source-context> get storageclass
kubectl --context <source-context> get crds
kubectl --context <source-context> get apiservices
```

`<source-context>` is a placeholder; replace before running. Never run `kubectl get secrets -o yaml` or `kubectl config view --raw` to capture state into unprotected artifacts/tickets: Secrets/kubeconfigs can expose sensitive credentials. To inventory Secrets, collect only names, types, owners, and validity dates over restricted channels without printing contents.

### Application Dependency Matrix

For example, a `checkout` service in namespace `shop` may depend on:

| Component | Backup/Recovery Source | Risks in Test Cluster |
| --- | --- | --- |
| Deployment + ConfigMap + Service | GitOps/Helm or object backup | ConfigMap still holds production URLs, image tags missing from registry |
| Secret/TLS | Secret store or approved encrypted source | Production tokens work unintentionally; cert SAN mismatches DR endpoints |
| PostgreSQL/MySQL | Database backup/PITR and PV snapshots if suitable | Stale data timestamps, incomplete DB restore, wrong credentials/schema |
| Kafka/RabbitMQ/queue | Backup/retention or simulated cluster | Consumers pull production messages, duplicate side effects or out-of-order messages |
| Object storage | Dedicated bucket snapshot/replication | Endpoint/bucket name points to production, wrong IAM grants, missing objects |
| DNS, Ingress, Gateway | Manifests + dedicated DR DNS | Production hostname collision, gateway controller provisions public LB |
| Webhook/CRD/operator | Compatible manifests and charts | API server fails creating custom resources because webhooks aren't ready |
| HPA/PDB/CronJob | Manifests and DR-adjusted policies | Autoscaling past capacity, jobs firing side effects, or Pods blocked from moving |

Before running restore, identify owners for every dependency: application, data, platform, cloud/network, and security teams. If data backups or decryption keys are missing, log a **BLOCKER** for that drill; never assume Kubernetes manifests alone suffice to rebuild the app.

## 5. Preparing the Test Cluster and Choosing a Restore Approach

The test cluster needs **compatible** Kubernetes versions, APIs/CRDs, container runtimes, CNI, CSI, CPU architectures, storage classes, and access policies for the restored data/manifests. "Compatible" does not require identical UUIDs, IPs, or cloud accounts as the source cluster; conversely, identities and endpoints usually **must differ** to guarantee isolation.

### First Confirm the Target Context

```bash
TEST_CONTEXT=dr-lab

kubectl config get-contexts
kubectl --context "$TEST_CONTEXT" cluster-info
kubectl --context "$TEST_CONTEXT" get nodes -o wide
kubectl --context "$TEST_CONTEXT" get namespaces
kubectl --context "$TEST_CONTEXT" get storageclass
kubectl --context "$TEST_CONTEXT" get --raw='/readyz?verbose'
```

**Proceed only after verifying the context belongs to the test cluster** via platform/ops cluster identifiers, rather than trusting user-supplied context names alone. For mutating commands later, always specify `--context` or an equivalent target mechanism; one mistake against production can alter live resources.

### Approach A: Application-Level Resource Restore

With Kubernetes object backups (e.g., via Velero or approved GitOps/backup pipelines), you can restore namespaces, manifests, certain cluster-scoped resources, and persistent volume data. Tooling must support **namespace mapping, resource filtering, and storage plugins/snapshots** suited to the environment.

General order:

1. Install compatible platform components in the **test cluster**: CNI, CSI, CoreDNS, DR Ingress/Gateway controller, and required Secret mechanisms.
2. Restore required **CRDs and controllers/operators** before dependent custom resources; make admission/conversion webhooks ready before applying CRs if required.
3. Create DR namespaces, labels, quotas, Pod Security/NetworkPolicies; establish egress blocks and isolated DNS **before starting** restored workloads.
4. Map Secrets, ServiceAccounts, storage classes, PVCs/PVs, ConfigMaps, and off-cluster addresses to **test** sources; copy data via secure encrypted procedures.
5. Apply application resources and let controllers spawn Pods controlledly; keep CronJobs, side-effect workers, email/queue consumers, or risky integrations paused until dependencies are verified.
6. Restore databases/volumes and run data checks; only then enable permitted test business flows.
7. Verify endpoints, identities, functionality, RPO/RTO, and save results.

An example **isolated namespace** in the test cluster:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: dr-shop
  labels:
    purpose: disaster-recovery-drill
    environment: dr
```

And a baseline deny-egress policy to prevent Pods from emitting traffic before right dependencies open:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: dr-deny-egress
  namespace: dr-shop
spec:
  podSelector: {}
  policyTypes:
    - Egress
  egress: []
```

This policy **is insufficient for full isolation** and can block DNS/healthchecks until rules are added; it only works when the CNI enforces NetworkPolicies. In DR, firewalls/VPCs/IAM must still block production destinations. Open egress only to identified DNS/resolvers and mock services by actual CNI addresses/selectors/protocols. Never add `to: - {}` rules for quick testing and forget to close them.

**Note on YAML restore:** never `kubectl apply` raw objects exported from the source cluster containing `metadata.uid`, `resourceVersion`, `managedFields`, `status`, `ownerReferences` pointing to old UIDs, `nodeName` pinned to source nodes, `finalizers` for absent target controllers, or conflicting `spec.clusterIP`/`nodePort`. Standard restore tools filter/transform these fields; verify the exact behavior of your tool version. Never strip all `finalizers` unconditionally, as that can bypass data protections.

### Approach B: Recovering Cluster State from etcd Snapshots

etcd snapshots contain **Kubernetes API state**, including many Secrets and custom resources, yet **do not automatically include** data on volumes, buckets, or off-etcd databases. When building an **independent test cluster** from a kubeadm etcd snapshot, a cluster-level runbook is required to configure etcd membership/cluster identity, control plane endpoint, PKI, encryption configuration, API server, kubelet, and new network links.

Never copy a live production etcd data directory to a test cluster or restore over production members. To test etcd snapshot recovery, provision isolated clusters/nodes, align `etcdutl` versions, snapshot integrity checks, and restore plans matching *stacked etcd* vs. *external etcd* topologies. When restoring into a cluster with active watchers/clients, revisions and watch caches/informers must also follow etcd/Kubernetes guides; never alter revisions arbitrarily.

**Distinctions to keep sharp:** restoring an old etcd snapshot can bring back old object-level certificates, ServiceAccounts, and endpoints/UIDs. The test cluster must **replace identities and endpoints** so it never shares live identities with production. Managed Kubernetes typically restricts raw etcd snapshot access; use resource/volume backup mechanisms and provider-supported recovery workflows.

## 6. Identity Checks: Who Is Calling the API and Off-Cluster Systems?

This is the most critical acceptance gate when restoring to a new environment. **Restoring a Secret or ServiceAccount object does not mean credentials remain valid or safe.** Analyze by layer:

| Identity or Credential | Risk When Cloned | Verification Check |
| --- | --- | --- |
| **Admin/client kubeconfig** | Old server URL/CA, client cert signed by source CA, wrong production context | `kubectl --context dr-lab ...`, check server, CA, and DR permissions; never reuse production admin keys |
| **ServiceAccount (SA)** | SA name exists yet RBAC/automount or projected tokens differ | Inspect SA, RoleBindings/ClusterRoleBindings, and test exact API calls as the SA in DR |
| **Projected SA tokens** | Tokens bound to source Pod, audience, issuer, expiry | Let DR kubelet/API server issue fresh tokens; verify audience/issuer/expiry fit the new system |
| **Cloud workload identity** | SA annotation still points to source IAM role/project/account | Map to DR IAM and new trust relationships; verify permissions cover only DR resources |
| **TLS certificates/CAs** | Cert mismatches SAN/issuer/trust of DR FQDN | Inspect live cert at endpoint and validate CA/hostname with clients |
| **App Secrets and external secrets** | Source passwords/API tokens hit production DB or services | Swap to DR-specific credentials; check secret-store IAM and encryption key versions |
| **KMS/envelope encryption** | Encrypted backup cannot be decrypted by DR, or key was rotated/deleted | Test decryption via approved procedures without copying raw keys onto Pods/logs |

### RBAC and ServiceAccounts

```bash
CTX=dr-lab
NS=dr-shop

kubectl --context "$CTX" -n "$NS" get serviceaccount
kubectl --context "$CTX" -n "$NS" get role,rolebinding
kubectl --context "$CTX" get clusterrole,clusterrolebinding
kubectl --context "$CTX" -n "$NS" get pods -o wide

# Only when authorized to impersonate ServiceAccounts to verify permissions.
kubectl --context "$CTX" auth can-i get configmaps \
  --namespace "$NS" \
  --as="system:serviceaccount:dr-shop:checkout"
kubectl --context "$CTX" auth can-i get secrets \
  --namespace "$NS" \
  --as="system:serviceaccount:dr-shop:checkout"
```

`auth can-i` shows authorization outcomes for the selected action; it **does not prove** active Pod tokens are valid or workloads run cleanly. Testing impersonation requires `impersonate` permissions; `Forbidden` means you cannot yet conclude whether the SA has access. RoleBindings referencing old namespaces or ServiceAccount names must be remapped after renaming namespaces. Also audit `secrets`, `pods/exec`, `cluster-admin`, and external write permissions; restoring production cluster-scoped RBAC can unintentionally grant overly broad rights.

### Certificates, Issuers, and Tokens Cannot Transfer Verbatim to DR

The test cluster's kube-apiserver typically has its own endpoint, CA, or `--service-account-issuer`. A ServiceAccount token carries an expiry and audience valid only for matching issuers, signatures, audiences, and bindings; copying source Pod tokens is improper. If Secrets carry stale static tokens, identify and replace them with properly issued credentials without printing token values in test outputs.

Likewise, old TLS certs may have SAN `api.prod.example.com` while the test endpoint is `api.dr.example.com`: TLS handshakes fail hostname verification even if unexpired. Never bypass this by disabling TLS verification; swap certificates/CA trust or use valid test endpoints per PKI policy.

## 7. Endpoint Checks: Service, EndpointSlice, DNS, Ingress, and TLS

A Kubernetes Service has three parts to reconcile: **selector**, **port/targetPort**, and **live endpoints**. A Service's `clusterIP` in DR may differ from production; internal clients should use Service DNS names rather than hard-coded IPs. For selectorless Services, EndpointSlices must be created/managed separately; they do not appear automatically just because the Service object restored.

```bash
CTX=dr-lab
NS=dr-shop

kubectl --context "$CTX" -n "$NS" get service -o wide
kubectl --context "$CTX" -n "$NS" describe service checkout
kubectl --context "$CTX" -n "$NS" get endpointslice \
  -l kubernetes.io/service-name=checkout -o wide
kubectl --context "$CTX" -n "$NS" get pods -o wide --show-labels
kubectl --context "$CTX" -n "$NS" get ingress
```

Verify specifically: does the Service match the restored Pod labels, does EndpointSlice hold addresses of **DR cluster** Pods with `ready` status, is a listener active on the target port, and are session affinity or prior routing policies intact? `kubectl get endpoints` may omit modern EndpointSlice behaviors or large endpoint sets; rely on EndpointSlice.

### Distinguishing Two Test Paths

1. **Pod → Pod IP/Service ClusterIP:** verifies CNI networking, NetworkPolicy, DNS, and Service dataplane. If Pod IP succeeds yet Service IP fails, inspect EndpointSlices, kube-proxy, or CNI Service replacement.
2. **Client → Ingress/Gateway/LB:** verifies listeners, hostnames, TLS SANs, TLS secrets, load balancers, and routes to the right DR Service. Never point production records to DR to test; use test subdomains or approved port-forward/private paths.

Example check from an authorized workstation accessing the DR cluster without exposing public test endpoints:

```bash
# Terminal 1: connect to the test cluster Service.
kubectl --context dr-lab -n dr-shop port-forward svc/checkout 18080:8080

# Terminal 2: valid only if the app serves HTTP /health on port 8080.
curl -fsS --max-time 10 http://127.0.0.1:18080/health
```

`kubectl port-forward` requires RBAC permissions and does not test full Ingress/LB or all NetworkPolicy paths like a real client. It is strictly a **safe application-layer check**. Follow up by testing real DNS and routing along an isolated test endpoint. Application images may lack `curl`/`nslookup`; missing tools do not mean networking is broken.

### Detecting Endpoints Still Bound to Production

Search and review **non-secret configuration values** that may hold hostnames, URLs, webhooks, queue/bucket names, and DB addresses. Never dump full Secrets to terminals or tickets. Common overlooked spots include `env`, ConfigMaps, Helm values, ExternalSecrets, Ingress annotations, webhook `clientConfig`, DNS operators, object storage endpoints, and operator configs. For each endpoint, record `pre-restore → DR endpoint → proof it actually connects to DR`.

Expected outcome examples:

| Connection | Correct DR State | What Must Never Happen |
| --- | --- | --- |
| `checkout` → `postgres` | DNS/service to DR DB, role scoped solely to test DB | Production DB domain/connection config still active |
| `checkout` → object storage | Separate DR bucket, narrowly scoped keys | Uploading or deleting objects in production buckets |
| Ingress `checkout` | DR hostname, cert with valid DR SAN, Ready backend endpoints | Production public DNS flipped to DR or mismatched cert SAN |
| Worker → queue | Test queue and mock messages | Consumers acknowledging/consuming real production messages |
| Webhook callbacks | DR mock receiver/HTTP sink | Sending emails, payments, or callbacks to real partners |

## 8. Data and Dependencies That Cause "False Green" Restores

### Databases, Transaction Logs, and PersistentVolumes

StatefulSet Pods may turn `Ready` yet hold a freshly initialized **empty** database if PVs failed to restore. DR PVCs may also retain `volumeHandle`, `claimRef`, topology/zone, or source storage classes, causing CSI to bind wrong volumes, fail mounting, or fail across accounts/regions. Volume snapshots must be restored or copied via CSI/provider-supported methods with **new** DR volume IDs and separate permissions.

Inspect metadata resources:

```bash
kubectl --context dr-lab -n dr-shop get pvc -o wide
kubectl --context dr-lab get pv
kubectl --context dr-lab get storageclass
kubectl --context dr-lab -n dr-shop get pods -o wide
kubectl --context dr-lab -n dr-shop get events --sort-by=.lastTimestamp
```

Then validate data through the app interface or **DR-scoped** database clients: schema versions, latest record timestamps, control totals/counts, checksums, foreign-key consistency, transaction logs/PITR, and mock read/write checks. Do not run write tests directly on the sole unprotected copy if needed as evidence; clone/snapshot first.

### Off-Kubernetes Dependencies

Systems outside the cluster are usually **not** backed up by Kubernetes resource backups: managed databases, Redis, object storage, Kafka, DNS zones, IAM roles, KMS keys, container registries, external secret managers, monitoring backends, and partner APIs. A "successful" connection to the production DB is an **isolation failure**, not a recovery win.

Verify in sequence:

1. **Destination:** Do hostnames, service discovery, buckets/topics/databases, and environment labels point to DR?
2. **Networking:** Do CNI, Services, NetworkPolicies, VPC routing/peering, and firewalls allow only approved test flows? Never use `0.0.0.0/0` or disable policies just for quick tests.
3. **Identities:** Do Secrets, IAM roles, ServiceAccounts, OIDC audiences, CAs, and TLS match the DR account/cluster?
4. **Versions and schemas:** Are database drivers, operators, CRDs, schema migrations, and queue clients compatible with the backed-up data?
5. **Business semantics:** Have reads/writes, idempotency, retries, schedulers/CronJobs, and side effects been sufficiently simulated to conclude?

### Admission Webhooks, CRDs, and Platform Controllers

A restore can be blocked right at the API server by a `ValidatingWebhookConfiguration` or conversion webhook pointing to a Service **missing** in the DR cluster. Operators can also reconcile custom resources into real cloud assets if production IAM remains attached. Set up compatible webhooks/controllers and check internal endpoints **before restoring custom resources**. Never delete webhook `failurePolicy` or bulk-remove admission policies just to "force restore through"; doing so invalidates environmental fidelity and weakens protection.

## 9. Repeatable Drill Workflow

Use a **gated runbook**. Steps below can become CI/CD checklists or approved operational workflows, though production credentials/secrets should never auto-deploy into arbitrary namespaces.

```mermaid
flowchart TD
    A[Select scenario, RPO/RTO, and backup] --> B[Verify checksums, data, and access permissions]
    B --> C[Build isolated DR cluster and network deny]
    C --> D[Install CRDs, operators, CNI/CSI, and secret integration]
    D --> E[Map identities, endpoints, and storage]
    E --> F[Restore resources and application data]
    F --> G{Pods, PVCs, and controllers healthy?}
    G -->|No| H[Fix root cause and log errors]
    H --> G
    G -->|Yes| I[Verify RBAC, TLS, DNS, Services, and dependencies]
    I --> J{Zero production connections left?}
    J -->|No| K[Halt traffic and fix isolation]
    K --> I
    J -->|Yes| L[Test business flows, reconcile data, measure RPO/RTO]
    L --> M[Finalize report, clean up, and improve runbook]
```

### Phase 1 — Initialization and Safety Locks

Record owners, backup ID, UTC snapshot timestamp, backup/restore tool versions, target cluster, cloud account, and namespace mapping. Confirm **no DR resources point to production**. Protect secrets/snapshots with read-only IAM or least privilege, encryption, and retention. Verify cloud and namespace network/egress policies **before** launching Pods.

### Phase 2 — Dependency-Ordered Recovery

Verify CRDs/operators/webhooks and StorageClasses first; next ensure namespaces/RBAC/SAs/ConfigMaps/Secrets are safely handled; then PVCs/DBs and workload manifests; finally enable Services, Ingresses, CronJobs, consumers, and external integrations per approved sequence. For tools like Velero, inspect **restore phases, warnings/errors, item actions, and logs**; command completion does not prove volumes or databases hold full data.

### Phase 3 — Runtime, Identity, and Endpoint Verification

```bash
CTX=dr-lab
NS=dr-shop

kubectl --context "$CTX" -n "$NS" get deploy,sts,job,cronjob
kubectl --context "$CTX" -n "$NS" get pods -o wide
kubectl --context "$CTX" -n "$NS" get pvc
kubectl --context "$CTX" -n "$NS" get svc,ingress
kubectl --context "$CTX" -n "$NS" get endpointslice
kubectl --context "$CTX" -n "$NS" get sa,role,rolebinding
kubectl --context "$CTX" -n "$NS" get events --sort-by=.lastTimestamp
```

After overview commands, verify exact selectors/endpoints, test TLS via DR FQDNs, run authorized authorization checks, query reconciled data, and confirm all outbound requests hit DR mocks/backends. If Pods stay `Pending`, run `kubectl describe pod`; if `CrashLoopBackOff`, inspect logs and events rather than stripping readiness probes or widening RBAC excessively.

### Phase 4 — Acceptance and Closure

Record actual RPO/RTO, un-restorable layers, backup versions, and data/functional reconciliation outcomes. Confirm zero side effects outside the test cluster; store logs/screenshots **scrubbed of sensitive info**. Tear down DR resources aligned with CSI/PV reclaim policies and evidence retention; confirm generated cloud load balancers, volumes, buckets, snapshots, tokens, IAM roles, and DNS records are revoked when done.

## 10. Practical Scenarios

### Scenario A — Pods Run, Yet Service Has No Endpoints

**Context:** Restored Deployment `checkout` and Service `checkout` into namespace `dr-shop`; both exist, yet `kubectl get endpointslice -l kubernetes.io/service-name=checkout` shows zero Ready endpoints. `curl` via Service times out.

**Analysis:** Service selectors may retain source environment version/instance labels; new Pods changed labels, readiness fails, or `targetPort` is wrong. Or Pods remain unscheduled because PVCs failed binding. Do not blame a bad backup solely from a connection error.

**Remediation:** Compare Service `spec.selector` with DR Pod `metadata.labels`, Pod `Ready` status, and `EndpointSlice.conditions.ready`, then probe the listener on the right target port from an authorized Pod. Fix manifests at the managed source, confirm Ready endpoints, and test requests via the DR Service; never repoint Services directly to Pod IPs as a permanent fix.

### Scenario B — Secrets Restored, Yet App Receives `401`

**Context:** Pods run and Secrets/ServiceAccounts exist, yet calls to the API server or external secret store fail with `Unauthorized`. Prior to restore, the exact same manifest worked in production.

**Analysis:** Tokens tied to source issuer/audience/cluster or Pods are invalid in DR; ServiceAccount annotations point to production IAM roles, or DR lacks external secret access. Valid credentials do not automatically carry matching RBAC in a new cluster.

**Remediation:** Inspect actual Pod identities, ServiceAccounts, RoleBindings, tokens/issuers (without printing tokens), IAM trusts, audiences, and SecretProvider/external secret configurations. Issue fresh least-privilege test credentials and verify both allowed and denied API calls. Never copy private keys or assign `cluster-admin` to mask errors.

### Scenario C — Restore Succeeds, Yet App Writes to Production Database

**Context:** DR Deployment starts and returns `200 OK`, yet `DATABASE_URL` in ConfigMap still holds the production endpoint. A test creates a dummy record; the record appears in the real DB.

**Analysis:** This is a **critical isolation failure**, even though the app runs. RPO/RTO means nothing if testing intrudes on source systems. Namespace NetworkPolicies may not be enforced by the plugin, or firewalls still permit the path.

**Remediation:** Stop traffic/workloads causing side effects, execute incident response, lock down credentials, assess live data impact, and notify owners. Before retrying, enforce infrastructure-level firewall/IAM denies, repoint `DATABASE_URL` to the test DB, rotate credentials, and use mock data. Add automated preflight checks blocking production domains/buckets/roles.

### Scenario D — PVC Bound, Yet Data Misses RPO

**Context:** StatefulSet reaches Ready with a new PVC, and the restore dashboard reports Completed. Yet the orders table misses more transactions than the 15-minute RPO threshold.

**Analysis:** Volume snapshots may predate Kubernetes resource backups, the database may not have replayed WAL/PITR, snapshots weren't application-consistent, or data lived in an off-cluster managed DB omitted from the plan. `PVC Bound` does not verify data currency.

**Remediation:** Reconcile snapshot UTC times, transaction logs, checkpoints, and control totals by business timestamp. Recover from the proper backup source or adjust time-synchronized capture strategies; accept only when application data satisfies agreed RPO.

### Scenario E — Ingress Gets a New IP, Yet TLS Is Invalid

**Context:** DR Ingress has a dedicated load balancer and Ready Service endpoints, yet HTTPS test clients fail with `x509: certificate is valid for ... not ...` or `unknown authority`.

**Analysis:** TLS Secret holds the source hostname's certificate; or a new internal CA is untrusted by clients, or DNS/routing hits another LB. This is an **endpoint identity** issue, not Pod readiness.

**Remediation:** Confirm DR FQDN and LB IP, inspect SubjectAltName/issuer served at the endpoint, issue a DR certificate with right SANs, update trust bundles, and verify with TLS validation **enabled**. Never use `curl -k` as an acceptance pass.

## 11. Drill Acceptance Checklist

| Acceptance Axis | Mandatory Checks | Passing Outcome |
| --- | --- | --- |
| **Backup source** | Backup ID, timestamp, integrity, decryption keys, scope | Restorable source available, limits known, zero unauthorized secret access |
| **Isolation** | VPC/firewall, DNS, IAM, egress, CronJobs, cloud side effects | Zero accidental production write paths; tests touch only DR/mocks |
| **Kubernetes API** | Namespaces, CRDs/operators, resource versions, controller status | Valid objects, zero webhook/admission errors, active reconciliation |
| **Pods and capacity** | Pod Ready/Available, scheduling, CNI, CSI, PVCs | Workloads hold sufficient resources and required Ready Pod counts |
| **Identity** | ServiceAccount, RBAC, token issuer/audience, cloud IAM, Secrets/KMS, CAs | Environment-specific credentials, least privilege, zero production keys |
| **Endpoints** | Service/EndpointSlice, DNS, ports, Ingress/Gateway/LB, TLS SAN/trust | Clients reach right DR Services, valid HTTPS, zero production pointers |
| **Dependencies** | DB/PV/bucket/queue, schema, networking, secret store, webhooks | Required data and connections active, zero unintended side effects |
| **Business logic** | Read/write test data, checksums/control totals, queue/idempotency | Core journeys work, data consistent and verifiable |
| **RPO/RTO** | UTC restore markers, data recovery point, acceptance time | Meets agreed targets or gaps explicitly documented |
| **Drill closure** | Report, secret-scrubbed logs, resource and permission teardown | Evidence archived, action items tracked, zero risky leftovers |

### Common Mistakes

- **"Having backup files is enough."** Does not prove files are readable, keys decrypt, schemas match, or data restores accurately.
- **"etcd snapshots contain all application data."** etcd stores API state; PV data and external services need dedicated plans.
- **"DR namespaces cannot affect production."** Misconfigured DNS, IAM, tokens, and endpoints still cause real side effects.
- **"Restored Secret/SA objects guarantee auth works."** Issuers, audiences, CAs, cloud trusts, and RBAC change per cluster.
- **"A Service with a ClusterIP has a working backend."** You must inspect EndpointSlices, readiness, selectors, and routing paths.
- **"Disabling TLS verification for easier testing."** Hides SAN/CA failures, which are core drill findings.
- **"Restore tool Completed means RTO/RPO met."** Must measure time until live business transactions pass and reconcile data points.
- **"Testing once is enough."** Backup formats, images, APIs, CSI, credentials, and dependencies evolve; drills must recur after major changes.

### Self-Check Questions

1. Why are etcd snapshots insufficient to recover applications storing database data on PVs or managed databases?
2. Which boundaries must you establish before starting restored workloads inside a test cluster?
3. When a Service object exists without Ready EndpointSlices, which fields/conditions must be checked?
4. Why should source-cluster projected ServiceAccount tokens and kubeconfigs not be copied verbatim to a DR cluster?
5. Does `PVC Bound` prove RPO is met? What additional evidence is needed?
6. What TLS failures and operational risks can result from restoring an `Ingress` carrying production hostnames/certificates?
7. Why check CRDs/operators and admission webhooks before restoring custom resources?
8. If a DR app can write to the production DB, do you mark the drill passed or failed, and what do you do next?
9. Should RTO be measured to `kubectl apply` completion or business transaction acceptance? Explain.

### Official References

- [Kubernetes — Operating etcd clusters](https://kubernetes.io/docs/tasks/administer-cluster/configure-upgrade-etcd/): etcd snapshot/restore and impact on Kubernetes API state.
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): PV/PVC, bindings, reclaim policies, and volume characteristics.
- [Kubernetes — Service](https://kubernetes.io/docs/concepts/services-networking/service/): Services, selectors, EndpointSlices, and routing.
- [Kubernetes — NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/): egress/ingress boundaries and CNI enforcement limits.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): workload identities, tokens, and RBAC.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): Secret types and security limits when storing/restoring.
- [Velero — Restore Reference](https://velero.io/docs/main/restore-reference/): Kubernetes resource restore behavior and version-specific caveats.
