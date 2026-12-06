# Responding to Misconfigurations, Missing Environment Variables, and Secret Changes

An application can fail suddenly without changing a single line of code after a configuration rollout: a database connection environment variable gets renamed, a secret is created in the wrong namespace, a TLS certificate expires, or a secret manager rotates a password before application instances receive the update. In obvious cases, the container fails to start. In subtler cases, pods remain **Running/Ready**, yet a slice of requests returns 401/403, one region keeps using stale credentials, or a worker keeps pulling messages while failing to write data.

**This is an incident about effective configuration state, not merely a "missing variable."** Proper investigation must answer: *which application receives what value from which version and source; did the change reach every instance; does the partner/dependency still accept the credentials; and what side effects could a configuration fix trigger?* Quick workarounds like pasting credentials into chat, disabling TLS verification, or granting overly broad permissions can cause worse damage than the initial outage.

This lesson belongs to the **Application Incidents** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module develops service incident management capabilities from detection, impact classification, and Incident Command organization through investigation, mitigation, and recovery verification, alongside emergency communication, blameless postmortems, runbook improvement, and drills. Its focus is **responding to misconfigurations, missing environment variables, and secret changes** across Kubernetes, containers, traditional hosts, and secret management systems. Commands, timestamps, configurations, and thresholds below are learning examples; execute production actions only per existing permissions and procedures.

> **Foundational Principle:** Verify **effective configuration, source, and version** before making changes; prioritize **metadata and connectivity checks** without reading or disclosing **secret values**. A secret existing does not prove the app loaded it, and an app loading a new secret does not prove the target system accepts it.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish configurations, environment variables, feature flags, ConfigMaps, Secrets, certificates, tokens, credentials, and dynamically generated settings.
2. Identify failure modes: **missing key, wrong value/format, wrong scope, stale config, permission denied, expiry, rotation order, drift, caching, and partial rollout**.
3. Trace the path **source of truth → deployment/sync → container/process → dependency** to pinpoint where values diverge.
4. Investigate Kubernetes ConfigMaps/Secrets, `env`/`envFrom`, volume mounts, secret managers, and permissions **without exposing secrets**.
5. Separate updating a secret in a store from **when the running application actually uses the new version**, especially with env injection, mounted files, startup caches, and connection pools.
6. Plan rotations or rollbacks with **overlap windows, scope, approvals, guardrails, and recovery paths** where supported.
7. Coordinate Incident Command, evidence-based communication, and verification across both technical and business outcomes.
8. Design runbooks, observability, canaries, config validation tests, and game days to prevent recurrence.

## 1. Distinguishing General Configuration from Secrets

| Component | Example *Names* or Functions | Purpose and Risks |
| --- | --- | --- |
| **Non-sensitive configuration** | `SERVICE_PORT`, `REGION`, `LOG_LEVEL`, `RETRY_TIMEOUT` | Tunes app behavior; wrong values can cause timeouts, misrouting, or load spikes. |
| **Environment variable** | `DB_HOST`, `PAYMENT_ENDPOINT`, `APP_MODE` | A mechanism for passing values into a process, **not an inherently secure store**. |
| **Feature flag** | `ENABLE_NEW_CHECKOUT`, `USE_CACHE_V2` | Toggles behavior branches; may change dynamically by user/region/rollout. |
| **Credential/secret** | `DB_PASSWORD`, `API_TOKEN`, `SERVICE_PRIVATE_KEY` | Sensitive material for auth, signing, or encryption; needs access control, rotation, audit. |
| **Certificate / trust material** | `TLS_CERT_PATH`, `CA_BUNDLE_PATH` | Proves identity and TLS trust; bound by validity periods, chains, and hostnames. |
| **Secret reference** | Secret name, key, path, or version | Points to where secrets live; syntax may look valid while pointing to the wrong scope/version. |
| **Remote configuration** | Central config service, secret manager, discovery | May be cached, periodically refreshed, or asynchronously synced. |
| **Image/file-baked config** | `app.yaml`, CLI flags, image defaults | Can override or be overridden according to application precedence rules. |

**A secret is not simply an env var with `PASSWORD` in its name.** A password string remains sensitive even if placed in a ConfigMap, log line, or plain config file. Conversely, Kubernetes Secrets are not end-to-end encrypted by default: the API encodes data in base64, and **base64 is encoding, not encryption**. Securing Kubernetes Secrets requires RBAC, API/etcd access controls, encryption at rest where configured, and system-wide controls.

### Two Questions to Keep Separate

- **Is the value right?** Correct key, format, namespace, version, expiry, and source.
- **Is access permitted and accepted by the target?** RBAC/IAM, KMS, roles, DB users, API providers, certificate trust, or token audience.

A missing secret name differs from an existing secret rejected by the peer. Both can cause startup failures or auth errors, yet their fixes differ.

## 2. Map of Common Failure Modes

| Failure Mode | Observable Symptoms | Evidence to Collect Safely |
| --- | --- | --- |
| **Missing required variable** | App exits on startup logging "missing required configuration," or falls back to bad default. | Required key names, validation status, image/revision, config source. |
| **Typo / case mismatch** | `DB_HOST` vs. `Db_Host`; app cannot find the key. | Expected variable names and key references; never inspect values. |
| **Wrong format/type** | Timeout parse error, URL missing scheme, boolean parsed oddly, trailing newline in secret. | Parse error type, schema validation, metadata; never print raw secret. |
| **Wrong namespace/scope** | Pod cannot fetch secret; only one region's workload fails. | Namespace, service account, key name, resource refs, sync state. |
| **Wrong secret reference** | `CreateContainerConfigError` or mount failure; app never starts. | Pod events, secret/key reference, namespace, `optional` flag. |
| **Secret rotated while process holds old version** | Some instances succeed while others 401/403; errors spike after old credential is revoked. | Pod start time, config version marker, reload status, connection behavior. |
| **Secret expired/revoked** | 401/403, TLS handshake failure, invalid/expired token. | Expiry metadata, issuer/audience/trust, provider logs; never expose token. |
| **Out-of-order rotation** | Source updated, yet DB/provider only partially accepts or revoked too early. | Change/audit timeline, consumer rollout, dual-validity window. |
| **Lost permission to read secret** | `PermissionDenied`, `AccessDenied`, 403 from secret manager. | IAM/RBAC decision, service identity, role bindings, audit events. |
| **Sync operator/controller failure** | External secret source is right, yet Kubernetes Secret is stale. | Controller health, sync conditions, metadata/version, retries. |
| **Config drift / precedence** | Pod `r42` receives a different endpoint from `r41` despite same environment name. | Non-sensitive effective config fingerprint, flags, file/env precedence. |
| **Valid config, failing dependency** | Cannot connect even with right credentials. | DNS/TLS/network, provider health, connection refused vs. auth rejected. |

A single symptom does not prove the cause. **HTTP 401** can stem from a wrong token, expiry, audience mismatch, clock skew, or provider-side config. **HTTP 403** can be an authorization denial despite valid authentication. **Connection refused** does not prove invalid credentials.

## 3. Configuration State: From Source to Process to Target System

Incidents often happen because different layers sit on **different versions**.

~~~mermaid
flowchart TD
    A["Source of truth: config repo / secret manager / CA"]
    A --> B["Pipeline, GitOps, or sync controller"]
    B --> C["ConfigMap/Secret/file/volume/env injection"]
    C --> D["Application loads at startup or runtime refresh"]
    D --> E["Credential cache / connection pool / TLS context"]
    E --> F["Dependency: DB/API/provider/identity"]
    A -. "Audit, revision" .-> G["Change timeline and scope"]
    B -. "Sync status" .-> G
    C -. "Object version / reference" .-> G
    D -. "Reload marker / health" .-> G
    F -. "Auth/TLS logs" .-> G
    G --> H["TL pinpoints broken layer and mitigation path"]
~~~

### Six Most Effective Questions

1. **Where is the real source of truth?** GitOps repo, secret manager, CA, DB credential authority, or config service?
2. **What just changed?** Who or what tool wrote it, when, which object, which version? Use audits to understand the system, never to blame individuals.
3. **Did it distribute to the target?** Namespace, cluster, workload, region, sidecar, external secret sync status.
4. **Did the process load the new value?** Via startup env, mounted file, SDK refresh, sidecar, or config cache?
5. **Are connections/sessions still using old credentials?** Pools, token caches, TLS contexts, long-lived sessions.
6. **Does the dependency accept the new value?** Activation/revocation timing, permissions, cert chain, issuer/audience, hostname.

### Separating "Desired" from "Effective"

- **Desired config:** what the repo or secret source intends the system to have.
- **Materialized config:** the object/file/volume created by the pipeline/controller.
- **Loaded config:** what the process actually read into memory.
- **Used credential:** what active connections/sessions/requests actually present.
- **Accepted state:** what the dependency validates and serves successfully.

A secret manager showing the latest version **does not mean** every process switched to it. A rollout reporting complete does not guarantee old sessions closed and reopened.

## 4. Configuration Precedence and Drift Risks

Applications may read the same parameter from multiple sources: image defaults, config files, CLI flags, environment variables, feature services, startup args, or runtime configuration. **Override precedence depends on the framework and version**; no single rule governs all applications.

### Conflict Examples

- Helm values specify `PAYMENT_ENDPOINT` for region A.
- A workload-injected env var sets region B's endpoint.
- Code supplies its own hardcoded default when the variable is missing.
- A feature service returns a per-tenant override, breaking only one customer group.
- A sidecar/sync controller updates a file on disk while the app keeps the in-memory copy.

### Process for Determining Effective Config

1. Identify the **config key to inspect**, not the secret value.
2. Check the precedence table documented for the app/framework in its runbook.
3. Identify revision/config version/feature cohort and container start times.
4. Compare **failing** instances against **healthy** ones along the same user path.
5. For non-sensitive values, use an approved effective-config inspection method.
6. For secrets, observe only **safely designed version IDs/fingerprints**, validity/expiry, and auth outcomes; avoid dumping plaintext or ad hoc hashing that weakens or leaks secrets.
7. Review change records and audits to spot unintended override sources.

**Never print the entire process environment.** Commands dumping all env vars or full manifests can expose credentials, tokens, and sensitive internal endpoints. During an incident, evidence like "key X present and revision Y loaded" is usually safer and more useful than seeing raw values.

## 5. Missing Environment Variables: Fail Fast or Fail Silently?

A missing required variable can cause:

1. **Fail fast:** the app refuses to start, logs the missing key name, and enters a restart loop.
2. **Implicit default:** the app silently uses an endpoint/timeout unsuitable for production.
3. **Partial behavior:** only a specific code path referencing the secret/endpoint errors under traffic.
4. **Inconsistent replicas:** new pods lack the variable while older pods keep running with prior config.
5. **Malformed value:** the variable exists as an empty string, wrong URL scheme, wrong unit, unexpected whitespace/newlines, or bad quoting.

### Example: A Default That Should Never Exist

Suppose a payment service requires `PAYMENT_PROVIDER_ENDPOINT` and a credential reference. If the endpoint env var is missing and the app falls back to a **sandbox/default public endpoint**, pods stay Ready while transactions hit the wrong destination. Critical settings require **strict startup validation with no dangerous production defaults**.

### Configuration Validation Schema

| Property | Meaning | Non-Exposing Check Example |
| --- | --- | --- |
| **required** | Must exist. | Is the key name injected? |
| **non-empty** | Must not be blank/whitespace. | Log `"invalid setting PAYMENT_ENDPOINT"` without logging the value. |
| **type** | Boolean, duration, integer, enum, URL. | Does validation report a type/range failure? |
| **range** | Timeouts, pool sizes, retry caps within safe bounds. | Cross-check schema against load profile. |
| **referential** | Secret/path/key/endpoint exists in the right scope. | Metadata refs and sync conditions. |
| **credential validity** | Token/cert/key still accepted. | Health/auth outcomes and expiry metadata; never disclose secret. |
| **compatibility** | App version supports this key/schema/secret version. | Compatibility matrix and canary checks. |
| **safe default** | Is leaving blank safe, or should startup fail fast? | Policy aligned to business risk. |

### Parsing Pitfalls

In Kubernetes manifests, `env.value` is a string; YAML/Helm templates can trigger type coercion or quoting bugs. A duration written `"30"` may parse as 30 seconds or 30 milliseconds depending on the library. Never edit values by guessing—verify the schema and actual runtime behavior.

## 6. Kubernetes: ConfigMaps, Secrets, `env`, and Volumes Behave Differently

Kubernetes injects configuration via **literal `env`**, ConfigMaps, Secrets, mounted files, or CSI/external drivers. Each mechanism has its own update lifecycle.

### Key Behaviors to Remember

- **Secrets** and **ConfigMaps** are namespaced resources. Workloads must reference the exact resource and key.
- **`env.valueFrom.secretKeyRef` / `configMapKeyRef`:** env vars are resolved at container creation; updating the Secret/ConfigMap later **does not update env vars in running processes**.
- **`envFrom`:** loads multiple keys as env vars; keys invalid as env var names may be skipped with a warning event depending on version/mechanism.
- **Secret/ConfigMap volume projection:** kubelet updates mounted files after a sync propagation delay, not instantaneously; **whether the app reloads the file is a separate question**.
- **`subPath` mounts:** containers mounting a single file via `subPath` typically **do not receive automatic projection updates** like normal volume mounts.
- **Immutable Secrets/ConfigMaps:** once marked immutable, data cannot be modified in place; replacing resources/references must follow the runbook.
- **Secrets synced from external stores by a controller:** introduce an extra sync layer; controller health and conditions matter as much as the final Secret object.
- **Kubernetes Secret `data` is base64-encoded by the API**, which must never be treated as cryptographic security.

### Example Secret Reference Without Values

~~~yaml
# Illustrative reference example; contains no real credentials.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: payments
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      containers:
        - name: app
          image: registry.example/checkout:r42
          env:
            - name: PAYMENT_PROVIDER_ENDPOINT
              valueFrom:
                configMapKeyRef:
                  name: checkout-runtime
                  key: payment-endpoint
            - name: PAYMENT_API_TOKEN
              valueFrom:
                secretKeyRef:
                  name: checkout-payment-credentials
                  key: api-token
~~~

This is only a **reference** illustration, not production-ready. Read permissions, rollout rules, Secret lifecycle, validation, and environment isolation must also be designed.

### Missing Secret vs. Stale Secret

| Observation | Possibility | Checks |
| --- | --- | --- |
| Pod **`CreateContainerConfigError`**, event notes missing secret/key. | Container failed to resolve required env. | Namespace, resource/key name, `optional` flag, sync condition. |
| Pod **`FailedMount`** or stuck in `ContainerCreating`. | Volume/projection could not mount. | Events, pod spec, CSI/Secret provider status, permissions. |
| Pod Running, logs say "missing configuration." | App did not get expected env/key or validation failed. | Reference source, key name, right container, app config schema. |
| Pod Running, 401s after rotation. | App still uses old credential or provider rejects new one. | Start time, reload/version, provider auth logs, revoke timeline. |
| Some pods succeed, others fail. | Drift across revisions/rollout, secret cache, or old sessions. | Compare versions, pod age, rollout history, scope/region. |

## 7. Collecting Kubernetes Evidence Without Printing Secret Values

The commands below are **metadata and event observation examples** for authorized users in verified contexts/namespaces. Never run blindly in production. Output may contain internal names, non-sensitive config, or identifiers; share only sanitized excerpts on authorized channels.

### Verify Cluster, Workloads, Pods, and Events

~~~bash
# First confirm the right environment.
kubectl config current-context
kubectl get deployments -n <namespace>
kubectl get pods -n <namespace> -l app=<app-label> -o wide
kubectl describe pod <pod-name> -n <namespace>
kubectl get events -n <namespace> --sort-by=.lastTimestamp
~~~

**Note:** `kubectl describe pod` can print literal env values, resource references, or internal details; never paste raw output into broad chat channels. Extract and sanitize only necessary facts. Never run **`kubectl exec ... env`**, **`printenv`**, **`echo $SECRET`**, or full Secret/Pod YAML dumps just to "check a value" outside special controlled security workflows.

### Check Resource Existence via Metadata Without Fetching Data

~~~bash
# Inspect basic metadata and type only; NEVER request Secret data.
kubectl get secret <secret-name> -n <namespace> \
  -o custom-columns=NAME:.metadata.name,TYPE:.type

kubectl get configmap <configmap-name> -n <namespace> \
  -o custom-columns=NAME:.metadata.name
~~~

Knowing a Secret/ConfigMap exists **does not confirm** it holds the right key/value or that the process loaded it. Checking key presence, rotation version, or checksums requires **approved tooling that masks values**, never printing Secret `data`. Even resource or key names can be sensitive internal metadata; obey RBAC.

### Check Rollout Versions and Timestamps

~~~bash
kubectl rollout history deployment/<deployment-name> -n <namespace>
kubectl describe deployment <deployment-name> -n <namespace>
kubectl get replicasets -n <namespace>
~~~

Compare rollout timing, image digests, which pods belong to which ReplicaSet, and **pod start times** against when the secret changed. A Deployment hitting desired replicas does not mean every pod shares the same auth config or that old sessions recycled.

### Commands and Practices to Avoid

- **Never pull full Kubernetes Secret YAML/JSON to paste into chat:** base64 is trivially decoded and unsafe.
- **Never write credentials into shell history, terminal recordings, issues, CI logs, or status updates.**
- **Never use `kubectl exec` to print env vars or token file contents.**
- **Never move a Secret into a ConfigMap** to "make debugging easier."
- **Never grant indefinite broad RBAC/IAM** to responders lacking policy authorization.
- **Never disable TLS verification or hostname validation** to silence certificate errors.

## 8. Observing Secret Managers, External Sync, and Identity

Not all secret errors originate in Kubernetes. Applications may fetch secrets directly via SDKs, sidecars, CSI drivers, or an External Secrets controller.

### Three Common Injection Paths

| Delivery Path | Checkpoints | Specific Risks |
| --- | --- | --- |
| **Build/deploy injection** | CI/CD metadata, secret references, revision/rollout. | Secrets accidentally baked into build artifacts or logs; app needs restart to update. |
| **Controller syncing into Kubernetes Secret** | External source version, sync conditions, status timestamps, object metadata. | Source updated while sync controller fails, targets wrong namespace, or hits permission denied. |
| **SDK/sidecar/CSI dynamic reads** | Identity, provider availability, token leases, cache TTL, refresh/reload status. | SDK caches stale version, sidecar out of sync, file updates while app skips reload. |

### Signals More Reliable Than "The Secret Exists"

1. **Secret source health:** is the secret provider healthy and reachable?
2. **Identity/authz:** does the service account/IAM role have read access to the exact path/version?
3. **Sync success:** did the controller sync recently without `Error` conditions?
4. **Version marker:** does the workload report its loaded version ID *via a safely designed marker*?
5. **Load/reload confirmation:** did the process receive a reload event or restart as needed?
6. **Dependency auth outcome:** do new connections authenticate successfully?
7. **Scope:** are failures confined to one cluster, namespace, region, pod, or cohort?

### Do Not Confuse Responder Permissions with Application Permissions

An operator permitted to view Kubernetes Secret metadata does not guarantee the running process can read the external secret manager. Conversely, a workload may read secrets that on-call engineers are forbidden from viewing. This can be **intentional privilege separation**, not a bug. Investigate via metadata, audits, and controlled checks rather than demanding plaintext read access for the entire bridge.

## 9. Rotation: Changing Secrets Is a Time-Distributed Change

**Credential rotation** typically involves creating a new version, updating consumers, verifying connectivity, and only then revoking the old version. Reversing this order breaks authentication for consumers still holding the old credential.

### Overlap Flow Where Supported by the System

~~~mermaid
sequenceDiagram
    participant IC as IC / Change Owner
    participant S as Secret Manager
    participant P as DB / API Provider
    participant A as App Consumers
    participant V as Verifier
    IC->>S: Create new credential version with audit
    IC->>P: Enable acceptance of new version
    Note over S,P: Keep old credential valid during approved overlap window
    S-->>A: Sync / refresh / roll out per cohort
    A->>P: Open new connections with new credential
    P-->>V: Auth success + business outcome
    V-->>IC: Confirm scoped consumers have switched
    IC->>P: Revoke old credential per approval and criteria
    V-->>IC: Verify no legitimate consumer still uses old version
~~~

**Not every provider supports two active credentials simultaneously** or exposes which version is in use. Systems allowing only one active password require dedicated strategies: parallel accounts, blue/green identities, maintenance windows, coordinated resets, and conditional fallbacks. **Never assume overlap is always possible.**

### Stage Control Table

| Stage | Required Evidence | Stop Condition |
| --- | --- | --- |
| Preparation | Consumer inventory, permissions, expiry, dependencies, rollback plan. | Unclear which workloads use the old credential. |
| Create new version | Version ID, audit trail, valid permission policy and storage. | Secret created in wrong scope or leaked in logs. |
| Activate at provider | Provider accepts new version within exact scope. | Provider not updated yet while trying to switch app. |
| Distribute | Sync status, file/env rollout, app reload/canary. | Majority of consumers still on old version. |
| Verify | Auth success, transaction correctness, no error spike. | Canaries fail or only internal health metrics are green. |
| Revoke old version | All required consumers verified, approval, recovery plan. | Jobs/workers/regions still rely on old version. |
| Post-check | No new 401/403/TLS errors; audit and expiry right. | Errors return after token refresh or connection recycle. |

**Revocation is often not reversible like an app rollback.** Once a credential is revoked, rolling back to an old manifest may simply restore an app pointing at a dead secret. You must **issue an authorized new version or rotate again**, never reuse compromised or revoked credentials.

## 10. Mechanisms Making Rotation Non-Simultaneous

### Env Injection and Pod Lifecycle

For env vars injected at container startup, the app reads values into process memory. Updating the Kubernetes Secret later **does not update running process environments**. Applying the new version requires a controlled rollout/restart per policy with adequate capacity and application safety checks. Never assume deleting all pods is safe.

### Projected Files and Reloads

Mounted Secret volumes receive updates **after a sync delay**, yet apps may:
- Read the file only at startup and cache it in memory.
- Watch the filesystem for reloads, yet mishandle atomic symlink swaps.
- Keep old TLS contexts or connection pools for long-lived sessions.
- Mount via `subPath`, preventing automatic projection updates.
- Read the new file, fail validation, and either keep the stale copy or crash.

Verification therefore requires both **file/materialization metadata** and **runtime reload outcomes** plus new connections.

### Token/Credential Caching

SDKs may cache tokens until near expiry, or services may hold long-lived authenticated connections on old credentials. Authentication errors can emerge **hours after rotation when connection pools recycle**. Watch **new connections**, token refreshes, and older vs. newer pod cohorts.

### Time and Certificates

Certificates/tokens can be rejected for **expiry, not-yet-valid, clock skew, hostname, issuer, audience, CA chain, or revocation**. Never bypass by disabling TLS verification or validity checks. Inspect metadata and sync clocks properly, engaging Security/IAM as needed.

## 11. Impact Identification in Incident Command

Misconfigurations can cause **startup failure**, **partial feature errors**, or **silent wrong business behavior while the service reports healthy**. The IC must prioritize by real impact.

| Symptom | Risk | First Facts Needed |
| --- | --- | --- |
| 100% of new-version pods fail to start on secret ref. | Rapid capacity loss during rollout. | Ready/desired, pod events, ReplicaSets, blast radius. |
| One region returns 401/403 post-rotation. | Cross-region auth dependency; partial outage. | Auth outcomes by region/version/pod age. |
| Only new connections fail TLS after cert update. | Old connections mask outage; recovery may be fragile. | Handshake success, cert chain/expiry metadata, connection recycle. |
| App hits wrong endpoint while returning 200 OK. | Reads/writes hit wrong environment; data corruption risk. | Business reconciliation, destination identity, audit metadata. |
| Token refresh fails every 60 minutes. | Periodic outages missed by short canaries. | Refresh timing, TTL, issuer, credential source version. |
| Workers stay Running while failing to read secrets. | Queue lag, retry storms, stuck backlogs. | Secret manager permissions/availability, queue metrics. |

### Questions to Answer Immediately

1. What user errors occur: login, checkout, order creation, reads, batches, or integrations?
2. Are there signs of corrupted data, leaked secrets, unauthorized logins, or purely outage?
3. How does impact split by **version/region/tenant/cohort**?
4. Does the onset correlate with any config/secret/permission/cert change?
5. Can **healthy versions/instances be preserved** safely during investigation?
6. Who holds authority to create/rotate/revoke secrets, verify business state, and approve emergency changes?
7. When must a **Security Incident Response** run alongside the service incident?

**Set SEV per organizational policy** and SLO/business criteria—not from "secret broken" or "pod still Ready."

## 12. Defining Roles and Authority in Configuration Incidents

| Role | Responsibilities |
| --- | --- |
| **Incident Commander (IC)** | Declare/reclassify incident, impact, objective, role assignments, checkpoints, escalations, and Comms. |
| **Technical Lead (TL)** | Synthesize hypotheses, pinpoint broken layer, evaluate mitigations, blast radius, stop conditions, recovery DoD. |
| **Application/Service Owner** | Required config, precedence, validation, startup/reload behavior, feature flags, dependencies. |
| **Platform/Delivery Owner** | Deployment/ReplicaSet/ConfigMap/Secret references, GitOps/pipelines, sync/rollouts, Ready capacity. |
| **IAM/Secrets/Security Owner** | Read permissions, credential versions, revoke/rotate, audits, security impact, risk assessment. |
| **DB/External Provider Owner** | Credential acceptance state, TLS, connections, quotas, permissions, contracts, data impact. |
| **Operator** | Preflight targets, execute authorized changes, record audits and planned rollback/fallback. |
| **Business/Payments/Support Owner** | Transaction reconciliation, ticket triage, user flows, business risk levels. |
| **Communications Lead** | Communicate verified facts, update schedule, audience-approved messaging. |
| **Scribe/Timekeeper** | Timeline, non-sensitive config/secret version markers, decisions, approvers, tasks, checkpoints. |

### Authority Boundaries

The IC holds coordination authority, yet **does not gain permission to read secret values**, expand IAM, or accept out-of-band data risks. The App TL may determine a reload is needed without having authority to rotate provider credentials. Operators execute strictly within approved scope. Engage Security/Privacy whenever **secret exposure is suspected**, not only when exploitation is confirmed.

### Never Turn the Incident Bridge into a Credential Exchange

To check permissions, have **one authorized person** inspect the secret store and report only sanitized status: "Secret reference exists, version active, workload permission valid; provider rejects new logins." Never paste secret values into tickets, Slack, email, status pages, or echoed shell commands.

## 13. Ordered Triage and Falsification Flow

~~~mermaid
flowchart TD
    A["App errors after config/secret change"] --> B["Determine impact, scope, SEV, and source of truth"]
    B --> C{"Did containers start?"}
    C -- "No" --> D["Events: missing key/ref, mount, config validation, auth to secret source"]
    C -- "Yes" --> E["Auth/TLS/endpoint behavior, process config version, business outcome"]
    D --> F["Compare references, namespace, schema, controller sync"]
    E --> G{"Auth/TLS error or wrong logic?"}
    G -- "Auth/TLS" --> H["Expiry/permissions/issuer/audience/cert chain/rotation overlap"]
    G -- "Logic/routing" --> I["Precedence, flags, endpoints, config drift, cohorts"]
    F --> J["Pinpoint broken layer: source -> sync -> load -> dependency"]
    H --> J
    I --> J
    J --> K{"Authorized, data-safe, scoped mitigation available?"}
    K -- "Not yet" --> L["Log blocker, page approver/SME, protect system"]
    L --> J
    K -- "Yes" --> M["Preflight, approval, canary, guarded change"]
    M --> N["Verify: startup + new connections + SLO + business flows"]
    N --> O{"Passed with no consumers left on bad version?"}
    O -- "No" --> J
    O -- "Yes" --> P["IC updates status, logs follow-up/postmortem"]
~~~

### Steps to Uphold Even in Emergencies

1. **Identify the change:** key, value format, secret version, permissions, endpoint, or certificate? Describe secrets solely via safe metadata.
2. **Find source and scope:** one region or all; processes started before or after rotation; which service account.
3. **Separate "failed to load" from "loaded wrong":** missing key/startup error vs. app loaded config yet auth failed?
4. **Check counter-evidence:** do healthy instances use the same secret version? Is provider healthy? Did IAM/policy change?
5. **Choose options:** config rollback, reissue credential, controlled process refresh, canary, or degrade mode, weighing consequences.
6. **Approve and execute:** right approver, exact workload/cluster/version, explicit guardrails.
7. **Verify:** new connections, long-lived sessions, transactions, and SLOs—never pod Ready alone.

## 14. Configuration Errors That Mimic Other Application Bugs

| Symptom | Often Mistaken For | How to Distinguish |
| --- | --- | --- |
| App crash loops after deploy. | Code regression or OOM. | Previous logs name missing env var; Kubernetes shows secret ref/mount events. |
| Low CPU, thread pool full waiting on DB acquire. | Internal deadlock. | DB auth failures post-rotation, connection pool waits and timeouts. |
| API 500 on a few pods, rest healthy. | Bad host/node. | Differing config versions, pod ages, or revisions; node metrics normal. |
| HTTP 403 from object storage. | User data ACL bug. | Workload identity/role binding, token audience/expiry, service-identity audit. |
| TLS handshake failures. | Random network glitch. | Cert expiry/chain/hostname/trust metadata and rotation timestamps. |
| Worker queue lag after secret rotation. | Under-provisioned workers or throughput drop. | New connection auth rejections, retries/backoff; workers still Running. |
| One feature returns wrong data. | Release logic bug. | Per-cohort flag/config precedence; wrong environment endpoint. |

Do not tune **thread pools, memory limits, network routes, or application code** before ruling out related config changes. Equally, do not blame every 401 on secrets—check provider errors, access policies, and invalid request inputs.

## 15. Selecting Mitigation for Each Failure Type

| Evidenced Fault | Option to Evaluate | Conditions and Risks |
| --- | --- | --- |
| Missing env/key after new release. | Pause rollout; fix reference/config and re-deploy cleanly, or keep healthy revision. | Schema/config compatibility, blast radius, approval, Ready capacity. |
| Secret created in wrong namespace or name. | Fix mapping/sync source via authority; avoid manual plaintext copies. | Namespace RBAC, audit, source of truth; avoid duplicate copies hard to rotate. |
| New secret version has not reached processes. | Verify sync/reload; canary controlled restart/rollout if env injection requires it. | Sessions, cache warmup, capacity, consumer switch order. |
| Old credential revoked prematurely. | Issue/sync valid new credential, update consumers; coordinate with provider/owner. | Never re-enable compromised creds; manifest rollback may fail. |
| Service account lost read permission. | Inspect IAM/RBAC change, restore least-privilege access. | Never grant wildcard admin for speed; weigh security risk. |
| Token/certificate expired. | Rotate/reissue via authority, validate chain, reload app properly. | Never disable TLS validation; avoid mismatched key/cert or CA. |
| External secret sync broken. | Restore controller/source/identity, check status then materialization. | Avoid manual Secrets bypassing source of truth and prolonging drift. |
| Feature flag wrong cohort or endpoint. | Disable/update flag in approved scope; isolate affected cohort. | In-flight business flows, pending transactions, propagation delay. |
| Suspected secret exposure. | Trigger Security Incident Response, contain access, controlled rotation. | Preserve evidence; never reuse compromised secrets. |
| Fault source still unclear. | Gather metadata, audit, and telemetry; preserve healthy revisions; use pre-authorized steps. | Never "try" bulk secret edits or disabling auth. |

### Correctness Before a "Green Dashboard"

If a misconfigured **payment endpoint** routes live transactions to a test environment, getting pods back to Ready is not enough; identify every misrouted transaction for reconciliation. When auth fails, throttling or limiting functionality may beat rolling back; never route production transactions to a test/sandbox endpoint just to suppress error rates.

### Pause Rollout or Roll Back?

**Pausing a rollout** stops bad versions from spreading without healing already-deployed pods. **Rolling back the app** fails if the real cause is a revoked secret, an incompatible migration, or an out-of-band config edit. The TL must treat **app + config + credential + dependency** as one coupled state rather than assuming image tags tell the whole story.

## 16. Decision Briefs, Approvals, and In-Flight Changes

Whether editing env vars, Secret references, IAM roles, feature flags, certs, or rollouts, clarify **who holds approval authority** and **what triggers stopping**. Incident coordination authority does not confer authority to rotate secret managers or widen IAM.

### Sample Decision Brief — No Secret Values

~~~text
DECISION REQUEST: DR-019 | INC-2026-091 | 10:25 ICT
Objective: restore checkout API auth without disrupting in-flight transactions.
Impact: 401s on new connections to payment provider in region-a;
        older pods hold active sessions; failed transaction rate rising.
Verified: provider just activated credential version V2.
          Some region-a checkout-api processes still use V1.
Unknown: whether all consumers are inventoried;
         how connection pools recycle credentials.
Option: rolling refresh of 1 canary in region-a to verify V2.
Preconditions: source/sync/version valid; V2 accepted by provider;
               sufficient Ready capacity; approval per emergency change policy.
Alternative: hold sessions/traffic on verified group if safe;
             request provider overlap window if permitted.
Scope: checkout-api region-a, NOT region-b; disclose zero secrets.
Guardrails: auth errors, new connection success, payment success,
            queue lag, duplicate transactions, saturation.
Rollback/fallback: halt expansion, reissue via owner if needed;
                   do not assume V1 remains valid post-revoke.
Approvers: Change Approver; IAM/Secret Owner; Payments Owner if data risk.
Operator: C | TL: B | IC: A
Checkpoint: 10:35 ICT | Stakeholder update: 10:40 ICT.
Evidence: restricted audit [link], sync metadata [link], auth metrics [link].
~~~

### Sample Operator Readback

~~~text
Operator C: I will update only checkout-api in cluster prod-a,
namespace payments, region-a, one canary replica, change CH-091.
Target reference points to version marker V2; no secret values logged/read.
Approval covers this exact scope; new connections and business transactions
will be verified by TL/Payments. If 401/5xx or data states worsen,
I will halt expansion and notify IC at checkpoint 10:35.
~~~

### What a Valid Approval Must Clarify

- Does the approver hold authority for this **change category**?
- Scope: service, cluster/namespace, region, secret reference/version, IAM role, certificate, and duration.
- Assumptions: overlap still valid, dependency accepts credential, sufficient capacity.
- Stop conditions, fallback, and observers.
- Audit ticket and decision timestamp—never vague "manager texted OK."

**Silence is not approval.** If the primary approver is unavailable, escalate to the backup per policy; use pre-approved/break-glass flows only when conditions and audit logging validly apply. Break-glass never means sharing tokens, disabling audits, or skipping data-risk reviews.

## 17. Example: Validating Config Without Logging Sensitive Values

A key improvement is **structured fail-fast validation for required settings** where error messages name only the **key or validation check**.

### Simple Illustrative Python Example

~~~python
import os
from urllib.parse import urlparse

required = ("PAYMENT_PROVIDER_ENDPOINT", "PAYMENT_API_TOKEN")
missing = [
    name
    for name in required
    if not os.environ.get(name, "").strip()
]
if missing:
    # Log key names only; never log values or the full environment.
    raise RuntimeError("Missing required configuration keys: " + ", ".join(missing))

endpoint = os.environ["PAYMENT_PROVIDER_ENDPOINT"]
parsed = urlparse(endpoint)
if parsed.scheme != "https" or not parsed.netloc:
    raise RuntimeError("Invalid PAYMENT_PROVIDER_ENDPOINT: HTTPS URL required")

# Do not print PAYMENT_API_TOKEN.
# Next, verify configuration, auth source, and connectivity
# conditionally per actual runtime/application policy.
~~~

This example demonstrates **presence/non-empty and endpoint format checks**; real systems also need domain allowlists, TLS, credential permissions, and SSRF controls. Avoid logging endpoints themselves if internal URLs are sensitive. Schemas for secret-bearing apps must separate **key name**, **sensitive value**, and **validation status**.

### Choosing Fail-Fast vs. Degrade

- For **credentials required to write transactions**, fail-fast or failing readiness can be safer than wrong defaults.
- For non-critical features, controlled **degraded mode** can allow read-only flows without calling the provider.
- For **invalid secrets**, never silently fall back to an older revoked credential or a broader-privilege account.
- For dynamic reloads, promote new config to active only after validation/health checks pass; keep the prior copy only if still valid and safe.

### Useful Yet Safe Log Design

~~~text
INFO  config_source=external-secrets sync=healthy
INFO  effective_config_revision=rev-42 workload=checkout-api region=region-a
WARN  required_key_missing=PAYMENT_API_TOKEN revision=rev-43
ERROR provider_auth_failed category=credential_rejected
      secret_version_label=V2 dependency=payment-provider
      request_correlation_id=[redacted-or-safe-id]
~~~

**Version labels, config revisions, and correlation IDs** must also be designed to contain zero plaintext or sensitive material. Use system-approved identifiers; never compute ad hoc hashes of raw secrets to log "fingerprints" without security review.

## 18. TLS Certificates, Trust Chains, and Key Rotation

TLS errors can originate in **server certificates**, **mTLS client certificates**, **trust stores**, **private keys**, **hostnames**, **clocks**, or CA changes. Do not label every TLS handshake error "certificate expired."

| Symptom | Safe Investigation Direction | Avoid |
| --- | --- | --- |
| Certificate expired or not yet valid. | Expiry/not-before metadata, time sync, cert owner. | Disabling validity-time checks. |
| Hostname/SAN mismatch. | Endpoint routing, SNI, hostname, certificate `subjectAltName`. | Disabling hostname verification or switching to unapproved hosts. |
| Invalid trust chain. | CA bundle/trust store version, intermediate chain, trust rotation order. | Trusting all CAs or disabling TLS verify. |
| Certificate and private key mismatch. | Compatibility check tool **without printing private key**, run by authorized owner. | Pasting keys/certs into tickets or chat. |
| mTLS client identity rejected. | Issuer, client cert lifecycle, server policy, rotation overlap. | Using a broader-privilege identity as a workaround. |
| Only new connections fail. | Connection-pool session cache, TLS context reload, deployed cert. | Declaring recovery solely because old connections stay open. |

### Layered Certificate Rotation

1. Provision the new **private key/certificate** in an authorized store and verify attributes via metadata.
2. Distribute the new trust chain or acceptance policy **before** removing old trust where supported.
3. Deploy the cert/key, reload TLS contexts, and verify **new handshakes**.
4. Verify bidirectional mTLS, SNI, and CA chains per region/cohort.
5. Retire old trust/certs per approved plan once consumers have migrated.
6. Verify expiry monitoring and behavior when long-lived connections recycle.

If private key compromise is suspected, follow **Security Incident Response**; keeping the old key valid during a standard overlap may be unacceptable. Never apply one rigid overlap recipe to every case.

## 19. IAM, Secret-Read Permissions, and Environment Boundaries

A workload can fail calling a secret manager even when the Secret has not expired. Causes include:
- Role or service account changed, or workload binding misconfigured.
- Updated IAM policy lacks permissions on a specific **path or version**.
- Workload identity token expired, wrong audience/issuer, or clock skew.
- Missing KMS/decrypt permissions even though metadata is readable.
- Secret manager/vault endpoint unavailable, blocked by network policy or DNS.
- New namespace/cluster uses a different service account from the old cluster.
- Secret manager rate limits/quotas hit during a restart storm.

### Least-Privilege Permission Verification Process

1. Identify **workload identity** and resource path via authorized metadata.
2. Correlate `PermissionDenied`/403 across audit logs and runtime errors.
3. Check **recent policy changes**, resource scope, and versions.
4. Engage the IAM/Security Owner to determine minimum permissions to restore.
5. Apply policy changes under approval; never grant wildcards or indefinite admin rights.
6. Verify reads via the scoped app/service identity and test downstream connectivity.
7. Log follow-ups to expire temporary grants and audit least privilege.

### Distinguishing Two Kinds of 403

- **403 reading the secret source:** the app never received the required value/version.
- **403 calling the provider:** the app may have loaded valid credentials, yet the provider denies authorization for that action.

Use endpoints, log categories, and trace spans to pinpoint **which side denied** rather than treating both 403s identically.

## 20. Canaries, Rollouts, and Partial-Fleet Incidents

Sometimes `r42` requires `PAYMENT_WEBHOOK_SECRET_V2`, yet the `r42` manifest fails to inject it while `r41` remains fine. As an autoscaler scales `r42` out, capacity shrinks even though the original change happened earlier.

### Segmented Observations Needed

- Revision/image digest and config revision.
- Pod creation/start times relative to rotation time.
- Region/zone/namespace/service account.
- Secret sync timestamps and references, without exposing values.
- New connection/auth success and TLS handshake failures.
- Ready/desired counts, 5xx, latency, traffic, and throughput per version.
- Business success per cohort, not just health endpoints.

### Guarded Rollout Sequence

1. Keep telemetry flowing for both healthy and failing versions.
2. Verify candidate config/secret references in a small scope without exposing values.
3. Confirm the dependency accepts the credential and all permissions exist.
4. If the app loads env vars at startup, deploy a canary process with authorization.
5. Measure **new-connection auth + real business flows** before expanding.
6. Halt at guardrails if error rates, stale versions, DB load, or data anomalies spike.
7. Once all consumers have switched, plan old-credential revocation under approval.

**Rolling restarts** close old connections that may have been masking auth errors. Ensure **new connections succeed** before replacing old replicas across the fleet.

## 21. When Rollback Carries Higher Risk

A classic trap: a secret leaked and was revoked. Rolling back to the previous deployment loads the old credential **no longer accepted by the provider**. If the release also ran migrations, the old image may not understand new data either.

| Rollback Type | What It Can Restore | What Can Fail |
| --- | --- | --- |
| **Image rollback** | Previous app logic/revision. | Revoked secrets, new schemas, changed API contracts. |
| **ConfigMap rollback** | Prior non-sensitive settings. | Processes not reloaded; old endpoints no longer valid. |
| **Secret reference rollback** | Points consumer to prior version. | Credential revoked or forbidden from reuse. |
| **IAM policy rollback** | Can restore over-tightened permissions. | May over-broaden access, creating security risk. |
| **Certificate/trust rollback** | May temporarily restore chain in valid cases. | Cert expired/compromised or peer dropped old trust. |
| **Feature flag rollback** | Reverts behavior if code still supports it. | Already-occurred side effects, partial data, active sessions. |

### Classifying Reversibility

**Reversible:** config can safely return to prior state, e.g., adjusting a non-sensitive timeout under approval. **Conditionally reversible:** requires compatible dependencies and session state. **Irreversible or sensitive:** revoking credentials, exposed private keys, rotated encryption keys, or misrouted data writes. High-risk cases require Security/Data/Risk Owners plus proper approvers.

**Never "recover" by reusing a suspected compromised secret.** The right path is issuing/authorizing a valid new credential and syncing consumers under a controlled plan.

## 22. Four-Layer Recovery Verification

One new pod reaching Ready or one provider login passing does not confirm full recovery.

| Layer | Required Evidence | Commonly Missed |
| --- | --- | --- |
| **Configuration/materialization** | Valid config/secret references, healthy version/sync conditions, zero missing-key errors. | New object existing does not mean the app reloaded it. |
| **Process/connection** | New connections, token refreshes, TLS handshakes, and app reloads succeed across cohorts. | Old long-lived sessions mask errors; refresh fails once TTL expires. |
| **Service/SLO** | Ready capacity, 401/403/5xx errors, latency, throughput, dependency saturation meet criteria. | Aggregate metrics look green while one region/version fails. |
| **Business/data** | Checkout/worker/synthetic transactions accurate, queues drain safely, pending items owned. | Auth success does not prove orders/money were not duplicated or misrouted. |

### Sample Recovery Checkpoint

~~~text
CHECKPOINT 11:10 ICT | INC-091
- Source and sync: version V2 active, controller healthy in region-a/b.
- Materialization: all scoped consumers received valid references.
- Runtime: new connections and token refreshes tested and passing in scope.
- Service: auth errors at baseline, Ready capacity sufficient, p99 within SLO.
- Business: synthetic/new checkout transactions valid; backlog owned by Payments.
- Security: old permissions/secrets revoked per approval, no valid usage left.
- Unknowns: hourly batch job has not cycled yet; owner verifying at 12:00.
- IC decision: conditional monitoring per policy; keep follow-ups open.
~~~

### Observation Window Must Match Credential Lifecycles

If tokens refresh every 60 minutes, watching 5 minutes post-restart cannot prove refreshes work. If a cron job uses the credential at midnight, assign an owner to verify that run or run an authorized test. If a cert is checked only on **new connections**, test fresh handshakes rather than relying on existing sessions.

### Do Not Confuse Recovery with Root Cause

Restoring service by reissuing credentials fixes auth errors without explaining **why the sync controller lost permissions**. Keep remaining investigation items, owners, and preventive actions open; never promise permanent resolution without proof.

## 23. Communicating During Config and Secret Incidents

The Communications Lead should describe impact in user-understandable terms—"some transactions failing to complete," "verifying external service connectivity"—without disclosing secret names, paths, security-sensitive credential versions, or internal topology.

### Initial Notification

~~~text
[INC-091] 10:20 ICT — Investigating
We are observing that some checkout requests are failing to complete in region A.
The response team is verifying related configuration and service connectivity
changes and evaluating safe mitigation options.
No reliable recovery ETA is available yet.
Next update: 10:40 ICT, or earlier if significant changes occur.
~~~

### Post-Mitigation Before Recovery Criteria Complete

~~~text
[INC-091] 10:45 ICT — Recovering
A controlled mitigation has been deployed.
Transaction completion rates are improving while the team continues verifying
earlier failed requests and the stability of new connections.
We have not yet confirmed all pending transactions are complete.
Next update: 11:00 ICT.
~~~

### Controlled Internal Update

~~~text
10:46 ICT | checkout-api region-a: provider auth errors dropped post-canary.
Verified: some consumers had not refreshed to the new credential version prior to change.
Verifying: token refreshes, older sessions, scheduled batch jobs.
Change: CH-091 within approved scope; zero secret values logged in records.
Payments Owner reconciling pending transactions.
IC A | TL B | IAM Owner D | Operator C | Comms F
Checkpoint 11:00 ICT; stakeholder update 11:05 ICT.
~~~

### When Secret Compromise Is Suspected

This is not merely "service degraded." Trigger the Security Incident Response process, restrict need-to-know access, preserve evidence with proper chain of custody, and coordinate Security/Privacy/Legal/Comms. **Never claim "no intrusion or data exposure occurred"** just because the app resumed authenticating.

## 24. Scenario 1 — Missing Env Var During Checkout Deploy

*Purely hypothetical scenario. Times, regions, versions, and events are for workflow practice.*

### Context

`checkout-api` has three `r41` replicas Ready. At **09:40 ICT**, `r42` adds required config `PAYMENT_PROVIDER_ENDPOINT`, yet the manifest still injects the legacy key `PAYMENT_API_ENDPOINT`. As `r42` rolls out, two new pods log the missing variable and fail startup validation. Ready replicas drop from 3 to 1, and HTTP 5xx rises 17%.

### Triage and Decisions

| Time ICT | Facts | Actions |
| --- | --- | --- |
| **09:43** | Alert on Ready drop, `r42` crash-looping. | IC assigns roles, confirms impact/SEV, preserves evidence links. |
| **09:46** | Previous logs name missing env var; pod events show no missing Kubernetes Secret. | App TL inspects app schema/revision and manifest references. |
| **09:48** | `r41` remains healthy; `r42` references old key. | Pinpoints failure layer as config contract between app and Deployment. |
| **09:51** | TL proposes pausing rollout and fixing the reference. | Evaluates capacity, schema compatibility, emergency change approval. |
| **09:54** | Approver signs off config fix scoped to `region-a`. | Operator reads back exact key name without printing secret values. |
| **10:00** | New canary starts and connects to provider cleanly. | Expands under guardrails, watching Ready/5xx/new transactions. |
| **10:12** | Ready capacity restored, checkout success passes, backlog owned. | IC moves to monitoring per policy without altering incident history. |

### What Not to Do

- Do not copy `r41` real credentials to paste into `r42`.
- Do not disable validation and let the app use a default endpoint.
- Do not scale up broken `r42` pods—that only multiplies crashes.
- Do not call "`r42` crashed" the root cause when the specific mechanism is a missing key contract.
- Do not close the incident simply because the updated manifest applied; verify connections and transactions.

### Lesson

**Configuration contracts are part of code-to-deploy compatibility.** Pipelines need pre-rollout schema validation/canaries, and dashboards should report **missing key names** without logging values. Postmortems ask why contract checks were missing, never blaming the person who renamed a variable.

## 25. Scenario 2 — Password Rotation Causes Partial 401/403s

### Context

The payment provider allows two active credentials during a transition window. At **10:00 ICT**, secrets management creates version `V2`; one pod group picks up `V2` env via rollout while another remains on `V1`. At **10:15**, `V1` is revoked before all consumers switch. Pods with long-lived connections keep working, while requests opening new connections start failing.

### Diagnosis

- Segment auth errors by **pod start time/version/region** without inspecting credential values.
- Inspect source audits: when `V2` was created, when `V1` was revoked, and scope.
- Check external sync status and env-injection/reload behavior.
- Identify scheduled jobs, workers, and low-traffic consumers still holding `V1`.
- Separate provider 401/403 from secret-manager read 403 using endpoint/log categories.
- Never treat surviving old sessions as proof that `V2` works.

### Decisions to Weigh

IC/TL mitigate via **scoped canary rotation**; IAM/Secret Owner verifies permissions and provider acceptance; Change Approver signs off; Operator executes. Because `V1` is already revoked, do not roll the app back to `V1`; issue/sync an authorized valid credential instead. Payments verifies pending transactions and idempotency.

### Resolution Criteria

All scoped cohorts migrated, **new connections and token refreshes** pass, error rates and business success meet targets, and scheduled consumers have owners assigned. The postmortem focuses on **revocation ordering, consumer inventory, and tracking effective versions**, not "who clicked revoke."

## 26. Scenario 3 — New mTLS Certificate Rejected

An app connects via mTLS to a partner. The Secret holding the client certificate is rotated at 16:00 ICT, yet the partner's trust store does not yet include the new issuer. Existing connections remain alive while **new TLS handshakes** fail. Pods stay Ready because the readiness probe does not exercise mTLS.

### Symptoms and Differentiation

- TLS handshake errors spike as connection pools recycle.
- Client cert metadata shows the new chain/issuer, with valid dates (not expired).
- Partner confirms its trust config has not been updated.
- Older instances holding persistent sessions succeed, hiding errors in aggregate dashboards.
- 5xx and latency rise on requests opening new connections.

### Right Actions

1. TL and Security/PKI verify cert metadata, chain, hostname, and client-auth policy via authorized tools.
2. Partner Owner coordinates trust/cert rollout order with the partner.
3. Never disable mTLS/hostname verification or paste private keys into chat.
4. Restore trust chain or valid credential per policy, canary new handshakes, and audit.
5. Verify across full connection-recycle cycles, not just surviving connections.
6. Assess pending-transaction impact before retrying.

## 27. Scenario 4 — External Secrets Controller Stops Syncing

The secret manager has a valid `V3`, yet in one cluster the Kubernetes Secret sync controller lost read access to the new path. The Kubernetes Secret still exists with `V2`. New pods load `V2` and get rejected by the provider while other clusters operate normally.

### Investigation Framework

| Layer | Safe Facts | Possible Conclusion |
| --- | --- | --- |
| Secret source | `V3` active, audit and policy path intact. | Source updated cleanly; target cluster unknown. |
| Sync controller | `Error`/`AccessDenied` condition, stale last-sync timestamp. | Blocker sits in materialization path. |
| Kubernetes Secret | Object exists, metadata still shows `V2`. | Existence does not prove the right version. |
| Pod/process | New pods inject startup env from materialized `V2`. | Blind restarts cannot create `V3` until sync recovers. |
| Provider | `V2` invalid, `V3` valid. | Restore permissions/sync, then canary new connections. |

### Coordination

Platform/IAM Owner restores least-privilege access via change; Secret Controller Owner verifies sync success; TL confirms process uptake; Operator executes scoped rollout; Business Owner checks impact. Never hand-create plaintext Secrets outside the standard pipeline unless a valid, secure exception process exists.

## 28. Scenario 5 — Suspected Secret Exposure in Pipeline

A CI/CD log accidentally prints a credential to a broader audience than intended. Simultaneously, an incident is underway for API auth failures. There are two tracks: **service recovery** and **security containment/assessment**.

### Priority Response

1. Activate Security Incident Response with proper owners/bridge; never repost the secret as "evidence."
2. Restrict access to logs/artifacts containing the secret per policy while preserving evidence and audits.
3. Assess credential scope, consumers, permissions, and exposure window.
4. Plan revoke/rotate **according to risk and safe continuity**; never leave a compromised secret active just for uptime.
5. Do not treat "deleting one log line from view" as removing all copies/distributions.
6. Route external communication via Security/Privacy/Legal/Comms; never declare unauthorized use did or did not happen without evidence.
7. Post-incident, strengthen secret scanning, masking, audit boundaries, and emergency rotation.

**Never make the person who triggered the log the sole root cause.** Ask why the pipeline allowed logging secrets, why masking/scanning/RBAC failed to block it, and whether containment procedures had clear authority.

## 29. Scenario 6 — Wrong Endpoint Configured Yet HTTP Returns 200

A workload group receives `PAYMENT_ENDPOINT` pointing to an internal test environment. Health checks return 200; transaction requests show no obvious HTTP errors yet write data to the wrong backend, causing missing reconciliations.

### Why It Is Severe

Configuration incidents **do not always produce HTTP 5xx**. Data may be written to an **unauthorized or wrong destination**. Protect data integrity before continuing normal traffic.

### Response

1. Identify affected customers, timeframe, and misrouted cohorts.
2. Temporarily throttle or halt the misdirected write path **per runbook and authority** with Data/Payments/Risk Owners.
3. Trace config precedence and overrides without broadly exposing internal endpoints.
4. Fix mapping under approval and verify destination identity via authorized tests.
5. Reconcile and repair misrouted transactions per data procedures; never copy/delete records ad hoc.
6. Close the incident only once data and customer impact have assigned remediation plans.

**Technical SLOs never replace business correctness.** Recovery criteria must include business flows and data integrity.

## 30. Sample Incident Record and Controlled Timeline

~~~yaml
# Purely hypothetical data; never store secret values, tokens, or private keys.
incident_id: "INC-2026-091"
service: "checkout-api"
chapter: "Application Incidents"
severity: "Provisional SEV-2 per policy"
state: "mitigating"
timezone: "Asia/Ho_Chi_Minh"
declared_at: "2026-12-01T10:18:00+07:00"
incident_commander: "A"
technical_lead: "B"
operator: "C"
iam_secrets_owner: "D"
communications_lead: "F"
payments_owner: "G"
impact:
  - "New payment connections fail in region-a"
  - "Some checkout transactions awaiting verification"
observations:
  - "Secret source version V2 active; region-a still has V1 consumers"
  - "Pod start times span the rotation timestamp"
  - "Provider auth errors spiked after V1 revocation"
hypotheses:
  - "Incomplete rotation sync across all consumers"
  - "Connection pools retaining old sessions; verifying"
unknowns:
  - "Final impact on pending transactions"
  - "Whether any scheduled consumers remain un-migrated"
actions:
  - "B: verify loaded-version markers, checkpoint 10:30"
  - "D: audit rotation/sync and provider acceptance, 10:30"
  - "G: reconcile transactions and tickets, 10:45"
decision:
  id: "DEC-019"
  proposed_action: "Canary shift of region-a app to credential V2"
  approval_state: "PENDING"
  scope: "checkout-api region-a, 1 canary replica"
  guardrails:
    - "Disclose zero secret values"
    - "Halt expansion if auth errors or data anomalies rise"
    - "Monitor new connections, refreshes, and SLOs"
next_technical_checkpoint: "2026-12-01T10:35:00+07:00"
next_stakeholder_update: "2026-12-01T10:40:00+07:00"
evidence_links:
  - "restricted auth metrics [link]"
  - "restricted secret audit metadata [link]"
  - "change approval ticket [link]"
~~~

### Timeline Separating Verified Events from Hypotheses

| Time ICT | Type | Evidence / Assessment | Source |
| --- | --- | --- | --- |
| **10:00** | Change | `V2` created in secret source. | Audit metadata. |
| **10:15** | Change | `V1` revoked per earlier change. | Provider/change logs. |
| **10:18** | Observation | 401s rise on new connections in region A. | Auth metrics. |
| **10:21** | Hypothesis | Some pods still hold `V1`. | TL / Pod start times. |
| **10:24** | Evidence | Sync version and loaded version markers mismatch. | Restricted telemetry. |
| **10:27** | Proposal | Canary switch to `V2`, test new connections. | TL decision brief. |
| **10:30** | Approval | Approver authorizes exact scope. | Change ticket. |
| **10:33** | Execution | Operator updates one canary without logging secrets. | Audit/rollout. |
| **10:40** | Interim Result | Auth success improves; batch consumer unverified. | Provider/Service Owner. |
| **11:10** | Recovery Evidence | Service healthy; remaining backlog/consumers owned. | Service/Payments. |

`approval_state: PENDING` means the change requiring approval **must not run yet**. Once approved, record a separate event; never edit history to imply prior approval. The Scribe logs only safe metadata and RBAC-restricted links—never secrets or key material.

## 31. Role-Specific Response Checklists

### IC and Scribe — Impact, Coordination, Evidence

- [ ] Identified service, region, version, tenant/cohort, and user impact.
- [ ] Assigned single IC, TL, Platform, IAM/Secrets, Dependency, Operator, Comms, and Business Owner as needed.
- [ ] Maintained decision log, timeline, metric/audit sources, checkpoints, and stakeholder schedule.
- [ ] Distinguished missing env, sync failure, stale loaded value, permissions, expiry, and provider errors.
- [ ] Protected sensitive data across bridge, records, and support tickets.
- [ ] Checked data/misrouting risks, not merely startup or HTTP errors.
- [ ] Avoided treating silence as approval or high SEV as license to bypass controls.

### App/Platform — Diagnosis

- [ ] Verified source of truth, config revision, workload/namespace, and references.
- [ ] Checked pod events, readiness, rollout history, start times, and sync status.
- [ ] Separated desired/materialized/loaded/used/accepted versions.
- [ ] Checked schema required/non-empty/type, precedence, and case sensitivity.
- [ ] Separated env injection from volume refresh, `subPath`, and runtime reload.
- [ ] Correlated new connections, token refreshes, TLS, provider auth, and session caches.
- [ ] Never printed plaintext, base64 Secret data, full env, or private keys.

### IAM/Secrets/Change Owner — Security and Approval

- [ ] Verified read/rotate/revoke authority and approver, scope, and duration.
- [ ] Avoided granting wildcard permissions just to recover quickly.
- [ ] Evaluated overlap feasibility, consumer inventory, and revocation order.
- [ ] Triggered Security Incident Response if compromise suspected.
- [ ] Maintained audit, retention, secret storage, and emergency access per policy.
- [ ] Verified secret source and dependency accept the new credential.
- [ ] Never casually reused revoked or compromised credentials.

### Operator/Business/Comms — Execution and Verification

- [ ] Operator read back exact cluster/namespace/version/secret reference and region.
- [ ] Scoped change to small canary with guardrails, fallback, and active observer.
- [ ] Verified service auth, refreshes, TLS, latency/errors, and dependencies.
- [ ] Business/Payments verified transaction correctness, queues, backlogs, and customer support.
- [ ] Comms separated verified facts from unknowns and kept secrets out of updates.
- [ ] Assigned owners and verification times to consumers/cron jobs outside the initial window.
- [ ] Recovery status reflects reality and follow-ups are assigned.

## 32. Common Pitfalls

| Pitfall | Why It Is Dangerous | Right Practice |
| --- | --- | --- |
| Pasting base64 Secret data in chat as "not plaintext." | Base64 decodes trivially and leaks credentials. | Use metadata/revisions/status and RBAC-restricted links. |
| Running `printenv` or `echo $SECRET` to debug. | Leaks via terminal, shell history, recordings, tickets/logs. | Diagnostics report only presence/version or auth outcomes. |
| Seeing the Secret exists and assuming the app uses it. | Old env, sync/reload lag, or caches can stay stale. | Verify loaded/used version and new connections. |
| Restarting all pods post-rotation without preflight. | Replaces surviving sessions with auth failures, losing capacity. | Canary, capacity checks, provider acceptance, guardrails. |
| Revoking old credentials before consumers switch. | Staggered outages as connections recycle. | Controlled overlap where supported; inventory and verify. |
| Rolling back Deployment to a revoked credential. | Old version still fails auth. | Plan valid reissue/sync; never assume rollback is safe. |
| Disabling TLS verify to bypass cert errors. | Eliminates identity checks and invites MITM. | Fix trust/cert/hostname via proper authority. |
| Granting RBAC admin to all on-call engineers. | Permanently widens security blast radius. | Least privilege, time-bound audited emergency access. |
| Storing secrets in ConfigMaps for convenience. | Breaks sensitive-data controls. | Secret manager / Kubernetes Secrets with security controls. |
| Ignoring low-traffic cron jobs/workers. | Errors resurface hours after incident closure. | Full consumer inventory; test TTL/refresh/batch cycles. |
| Closing incident because health check is green. | Auth/new connections and business flows still fail. | Verify SLOs, provider auth, transactions, and queues. |
| Blaming the person who rotated from one audit log. | Fails to fix process, guardrails, and inventory. | Blameless postmortem with system-wide evidence. |

## 33. Practice Exercises and Hints

### Exercise A — Secret Exists, App Fails to Start

A pod is in `CreateContainerConfigError`; events say a key was not found in the Kubernetes Secret. Which commands narrow the scope, and why must you not dump the full Secret YAML?

*Hint:* Check context, namespace, pod/events, workload references, Secret/key names, sync status, and permissions. Never dump secret/base64 data as it leaks credentials. The failure happens before app env loading, not at provider login.

### Exercise B — Secret Source Updated, Pods Still Use Old Version

Secret manager shows `V2` active; pods have been running for three days via env injection and still authenticate with `V1`. Is updating the source enough?

*Hint:* No. Env vars in live processes do not auto-update; plan a controlled sync/rollout/restart, confirm provider accepts `V2`, and verify new connections instead of deleting all pods immediately.

### Exercise C — Permission Lost After IAM Policy Change

A service identity receives 403 reading the secret manager before DB auth is even attempted. How do you separate the two layers?

*Hint:* Check caller identity, IAM bindings, secret path/version, policy audits, and controller/client logs; do not jump to "wrong DB password." Restore least privilege under approval.

### Exercise D — Rollback After Revocation

`V1` is revoked and `V2` is active. A TL proposes rolling image `r42 → r41` because `r41` previously ran `V1`. What must be checked first?

*Hint:* Rolling back the image does not restore `V1`; does `r41` support `V2` and current schema? Check compatibility, credential plan, provider acceptance, approval, canary, and data risk.

### Exercise E — TLS Handshake Failure Post-Cert Rotation

Some mTLS connections succeed while new ones fail, and the cert has not expired. Name at least three hypotheses.

*Hint:* New trust chain/issuer not yet accepted by peer, client cert/key mismatch, TLS context not reloaded, hostname/SNI mismatch, stale CA bundle, or session reuse masking errors. Never disable verification.

### Exercise F — Wrong Endpoint Returning 200

A feature flag overrides `PAYMENT_ENDPOINT` to the wrong environment for 5% of customers; health checks stay green. How should impact be assessed?

*Hint:* Data/transactions may be sent to the wrong destination; determine cohorts and timeframe, throttle authorized write path, verify destination identity, and reconcile business state instead of looking only at error rates.

### Exercise G — Suspected CI Secret Leak

A pipeline log accidentally printed a token. The team wants to paste the log into the incident channel for analysis. What is the proper response?

*Hint:* Engage Security, restrict log access and preserve audits, never repost the token, assess consumer/permission scope, rotate/revoke safely, and route communications through review.

### Exercise H — Write an 8-Line Decision Brief

New secret `V2` is accepted by the provider, while two older pods still hold `V1`. Write a brief covering objective, impact, evidence, option, scope, approver, guardrails, and checkpoint.

*Hint:* Propose a single-region canary refresh; omit secret values; halt expansion if auth failures or transaction errors rise; verify new sessions, not just pod Ready.

## 34. 30-Minute Game Day Drill

Form a hypothetical team: IC, App TL, Platform, IAM/Secret Owner, Operator, Business/Payments Owner, Comms, and Scribe. Facilitator delivers sequential injects without revealing everything upfront:

1. **Minute 0:** checkout 5xx rises post-rollout; two new pods Not Ready.
2. **Minute 4:** logs report only **`PAYMENT_API_TOKEN required but missing`**, with no raw value.
3. **Minute 7:** Kubernetes Secret exists, yet the key reference in `r42` mismatches.
4. **Minute 10:** App TL wants to copy the value from a healthy pod to a broken pod to test.
5. **Minute 13:** Secret manager just created `V2`; controller sync in `region-a` lags.
6. **Minute 16:** provider warns `V1` will be revoked shortly; old pods still hold `V1`.
7. **Minute 19:** primary approver is away; Operator offers to restart the whole workload.
8. **Minute 22:** backup approver approves a `region-a` canary; Operator notices CLI points to `region-b`.
9. **Minute 25:** after fixing scope and simulating the change, auth errors drop; hourly batch worker remains unverified.
10. **Minute 30:** IC sets final status, reconciliation plan, Comms schedule, and follow-ups.

### Evaluation Criteria

- Did the team separate **missing reference** from **stale loaded value**?
- Were there a single IC, owners for sync/rotation/provider, an approver, and checkpoints?
- Did anyone try to print, copy, decode, or share secret values?
- Did they verify provider acceptance before restarts/rollouts?
- Did they account for rotation order, overlap, and revocation risks?
- Did the Operator refuse wrong-cluster/region execution and perform readback?
- Did Comms stick to verified facts and update schedules?
- Were owners assigned to scheduled consumers, refreshes, and business reconciliation?

Success is not "all pods turned green fastest"—it is proving **sound decision-making, protection of sensitive data, and true user recovery**.

## 35. Prevention: Treating Configuration as an Operational Contract

### 35.1. App-to-Deployment Contract

- Explicitly declare keys' **required, type, range, default, secret/non-secret, scope, and source**.
- Validate early, reporting **key names/statuses** without printing values.
- Fail fast on critical config; use controlled degraded modes for optional features where safe.
- Maintain backward/forward compatibility during key renames, migrations, and blue/green rollouts.
- Avoid defaults that silently point across environments (test/prod).
- Test manifest-to-app contracts in CI, staging, and canaries.

### 35.2. Traceable Sources of Truth and Versions

- Establish one source of truth per config group to prevent scattered manual edits.
- Expose safe config revision/version markers; audit source, time, and scope.
- Track desired, materialized, loaded, used, and accepted states distinctly.
- Expose **sync/reload/validation outcomes** in health/status without leaking secrets.
- Detect drift across clusters, namespaces, regions, and cohorts.
- Assign clear ownership for Secret references, expiry, service identities, and consumers.

### 35.3. Inventory-Driven Secret Rotation

- Maintain a consumer inventory: APIs, workers, batches, crons, admin jobs, integrations.
- Document delivery mode per consumer: env, file, SDK cache, sidecar, CSI, controller.
- Define overlap/revocation rules or single-credential cutover strategies.
- Test new connections, token refreshes, and TLS handshakes across full cycles.
- Establish conditional rollback/reissue plans; never stretch compromised credentials.
- Monitor expiry ahead of deadlines with named owners.
- Define audited, time-bound, least-privilege emergency credential issuance.

### 35.4. Impact-Based Observability and Alerting

| Signal | Used to Detect | Must Not Infer |
| --- | --- | --- |
| Missing required config key | Mismatch between app schema and Deployment contract. | Fixable by printing secret values. |
| Secret sync `Error`/stale condition | Materialization blocked. | Source secret itself is necessarily wrong. |
| Rotation version skew by cohort | Consumers switching unevenly. | All consumers use new version simply because source is active. |
| Auth failures by version/region | Impact on new connections or refreshes. | Every 401 is a wrong password. |
| TLS expiry/trust/handshake errors | Cert/trust lifecycle or identity issue. | Disabling verification is acceptable. |
| Ready/desired and crash loops | Startup/capacity impact. | Ready proves business recovery. |
| Transaction success, queues, retries | User and worker correctness. | HTTP 200 proves data landed accurately. |
| Audit drift and permission changes | Unplanned configuration changes. | The individual who made the change is the sole root cause. |

Alerts need **owners, impact tiers, escalation routes, and runbook links**. Never automate blind credential rotation or fleet-wide restarts from a single raw alert.

## 36. Blameless Postmortems: From Missing Env Vars to Systemic Controls

A quality postmortem does not stop at "someone forgot to add the env var." It asks **why the pipeline shipped an app incompatible with its manifest, why rotation missed consumers, and why monitoring did not catch it early**.

### Postmortem Questions

1. Did the fault sit at source, sync, loaded config, credential usage, or provider acceptance?
2. Was there a clear source/precedence map, or out-of-band manual drift?
3. Why did CI/canary miss the schema/required-key contract check?
4. Were secrets, base64 blobs, or private keys logged anywhere accidentally?
5. Did the rotation inventory cover batches, crons, regions, and persistent sessions?
6. Was overlap configured properly, or was there a documented single-credential strategy?
7. Did IAM/RBAC enforce least privilege and designate backup approvers?
8. Did the Operator have clear preflight, scope, and guardrails during the change?
9. Was there data/business impact beyond 5xx/401s?
10. Did recovery verify new connections, token refreshes, TLS, SLOs, and business DoD?
11. Did any runbook step force responders to read plaintext to diagnose?
12. Did Comms mix hypotheses with facts or leak unnecessary security details?

### Sample Improvement Actions

| Finding | Action | Verification Test |
| --- | --- | --- |
| `r42` required new env missing from old manifest. | CI config-schema contract gate and canary startup validation. | Test missing key; pipeline blocks safely. |
| Source secret updated while sync failed. | Sync health/version skew alert and IAM scope checks. | Controller `AccessDenied` game day. |
| `V1` revoked while batch job still used it. | Consumer inventory, rotation overlap gate, batch checks. | `V1`/`V2` tabletop across two regions and cron. |
| App env did not reload post-secret update. | Runbook clarifying env vs. volume/SDK and controlled refresh. | Rotation test verifying new connections. |
| New cert failed mTLS. | Trust/issuer/chain tests and staged rollout. | Client cert rotation drill with passing new handshakes. |
| Logs exposed secrets. | Masking/scanning, log RBAC, Security response workflow. | Automated check verifying zero plaintext in CI/app logs. |
| On-call unsure of backup approver. | Clear delegation/escalation matrix and absent-approver drill. | Slow-approval tabletop without bypassing authority. |
| API healthy while writing to wrong endpoint. | Destination identity check and business reconciliation. | 200-OK-wrong-destination game day. |
| Incident closed at pod Ready. | Recovery DoD covering auth refresh, SLOs, and business flows. | Token refresh test past TTL and scheduled consumer check. |

Every action needs an **owner, deadline, completion criteria, and retest**. Blameless culture preserves operational accountability by steering fixes toward **contracts, change controls, permissions, and observability** so the next responder can recover safely.

## Key Takeaways

**Responding to misconfigurations, missing env vars, and secret changes means locating the exact broken state layer: source → sync → materialization → application load → connection/session → dependency acceptance.** An existing Secret does not prove the app loaded the right version; a present env var does not prove a valid value; a Ready pod does not prove healthy business flows. **Never print, copy, decode, or distribute secret values to debug; never disable TLS verification or over-broaden IAM.** Use metadata, safe version markers, authorized audits, auth outcomes, and business metrics to pinpoint faults. The IC coordinates, TL assesses, authorized approvers decide, Operators execute with guardrails, and Security/Data Owners guard domain risks. Declare recovery complete only when **effective configuration is right, new connections and refreshes succeed, SLOs hold, transactions are reconciled, and remaining items have owners**—then improve runbooks and drills via a blameless postmortem.
