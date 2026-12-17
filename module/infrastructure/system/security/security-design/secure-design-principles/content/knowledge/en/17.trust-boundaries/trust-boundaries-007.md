# Boundary Between Control Plane and Data Plane

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **control plane** (the plane governing how the system operates) and **data plane** (the plane processing traffic/data) by **function and authority**, not just service names or deployment locations.
2. Identify **trust boundaries** when policies, configurations, routing info, and operational commands move from the control plane to the data plane, as well as when data/telemetry travels in the reverse direction.
3. Explain why channel authentication, workload identity authentication, target-based authorization, and configuration integrity checks are all necessary; **mTLS or private networks are not authorization by themselves**.
4. Design how the data plane applies versioned policies, bounded validity lifetimes, anti-replay/rollback, invariant checks, and atomic switching.
5. Handle control-plane disconnects, invalid commands, bad policies, and stale configs following **fail secure** while making explicit availability decisions.
6. Build test matrices, threat models, and Architecture Decision Records (ADRs) proving a data-plane compromise cannot escalate into system-control privileges.

## 1. What Is the Boundary Between Control Plane and Data Plane?

In many modern systems, the **control plane** defines or distributes **how the system should behave**; the **data plane** performs **actual runtime operations** following granted rules.

For an API platform:

- **Control plane:** manages API routes, authentication policies, rate limits, service identities, tenant configurations, certificates, and rollout versions.
- **Data plane:** gateways/proxies accepting live requests, checking distributed rules, routing to backends, processing, and forwarding data.

For a job-processing platform:

- **Application control plane:** decides who may create jobs, which tenant owns a job, which quotas apply, and which workers are assigned.
- **Execution data plane:** workers process assigned jobs, access scoped resources, and return outputs.

For Kubernetes:

- **Kubernetes control plane:** API server, scheduler, controllers, and components managing cluster state.
- **Workload/data plane:** Pods and services handling requests or jobs. Node agents and infrastructure execution helpers play distinct roles; never simply equate every node with a single privilege domain.

**The trust boundary between the two planes** is where **authority to make control decisions** and **capability to execute/access data** meet. Both sides may run in the same cluster, VPC, or network segment yet still must be treated as two separate security domains.

> **Core invariant:** The data plane must not create, modify, or self-approve authoritative control rules; the control plane must not treat untrusted data from the data plane as administrative commands without verification and authorization.

This boundary cannot be protected merely by naming namespaces `control` and `data`. You must verify **credentials, API privileges, communication paths, config sources, data limits, and failure behaviors**.

## 2. Why Does This Boundary Carry Major Security Value?

Suppose a gateway handles traffic for hundreds of tenants. Each gateway inspects payloads, incoming tokens, backend addresses, and partial responses. However, the gateway **should not hold rights to modify platform-wide policies**.

If a data-plane proxy is compromised while sharing credentials with control-plane configuration, an attacker can:

- Disable authentication for other routes, not just the route being processed.
- Swap target endpoints to divert data to attacker-controlled services.
- Grant access to another tenant or alter system-wide quotas.
- Rotate or download token-signing secrets and administrative certificates.
- Push forged configurations to every proxy.
- Alter logs/policies to conceal actions.

Conversely, if the control plane trusts all responses sent by the data plane, a compromised gateway can spoof telemetry, report false health, or inject config strings to trick controllers. A value like `healthy=true` in a message **does not mean** the data plane has permission to alter configuration or self-mark a policy valid.

**The goal of separation** is fault containment: a proxy's privileges serve only its own traffic and configuration, while policy administration privileges exist solely in dedicated components and identities.

## 3. Distinguishing Five Flows Crossing the Boundary

| Flow type | Typical direction | Examples | Risk if misunderstood |
|---|---|---|---|
| **Policy/configuration** | Control → Data | Routes, auth policies, timeouts, quotas | Data plane accepts forged, wrong-audience, or stale configs |
| **Control command** | Control → Data | Drain, rollout, disable listener, rotate trust material | Low-privilege caller alters sensitive operational state |
| **Application/data traffic** | Client → Data → Backend | HTTP requests, messages, object uploads | User data treated as permission evidence or commands |
| **Telemetry/status** | Data → Control | Metrics, logs, health, job progress | Data-plane output used as unverified admin decisions |
| **Identity/key lifecycle** | Identity/KMS/CA → planes | Credentials, certificates, key policies | Single identity holds both admin and traffic-handling rights |

A system may **pull config** (data plane calls control plane) or **push config** (control plane calls data plane). Both can be secure if authentication, authorization, and content checks are right. Never equate **TCP connection initiation direction** with **authority direction**.

**Example:** A worker initiates pulling jobs from a queue, yet **authority to create and assign jobs** remains in the control plane. Connecting to the queue first does not grant the worker permission to create or alter someone else's jobs.

## 4. Two Trust-Boundary Layers in One Architecture

### 4.1. Business and control flow diagram

```mermaid
flowchart LR
    U["Untrusted client / user"] --> G["Data-plane API gateway"]
    G --> B["Backend / business services"]
    B --> D[("Tenant data store")]
    O["Operator / CI-CD"] --> I["Control-plane management API"]
    I --> P["Policy + configuration service"]
    P --> V[("Versioned config store")]
    G -->|"Authenticated config pull"| P
    G -->|"Telemetry as data only"| T["Telemetry collector"]
    T --> I
    K["IAM / KMS / CA"] -. "Scoped identity and trust material" .-> G
    K -. "Admin identity and trust material" .-> I
```

Boundaries to mark during review:

1. **Client → gateway:** do not trust client-set headers, tenant IDs, roles, or URLs.
2. **Gateway → backend:** service channels must verify source, identity, and backend access rights; backends do not treat gateway presence as sufficient for all objects.
3. **Control → gateway:** policies and configs must carry provenance, target audience, version, expiry, and structural/semantic checks.
4. **Gateway → control:** configuration must not change merely from a `status=approved` message sent by the gateway.
5. **Control → IAM/KMS:** altering policies, certs, and keys requires dedicated admin privileges and audit; never grant these to the data plane.
6. **Gateway → tenant data:** regardless of valid route control, permissions on specific data must still be enforced at APIs/data stores per business logic.

### 4.2. Dependency direction is not trust direction

The data plane may import libraries built by the control-plane team, or a controller may call a proxy API to read status. One module **importing** another does not prove who controls whom. Evaluate:

- **Source dependency:** which module depends on whose code/interfaces?
- **Runtime call:** which process connects to which process?
- **Authority:** which side may issue commands and which side may accept them?
- **Data trust:** which fields are caller-declared vs. authoritative sources?
- **Privilege:** which objects, KMS keys, DBs, or Kubernetes APIs can actual credentials touch?

Reviews checking only network diagrams without inspecting real privileges can miss a data plane holding a wildcard cloud IAM role.

## 5. Inventorying Assets to Protect on Each Side

| Asset / privilege | Control plane typically needs | Data plane typically needs | Security invariant |
|---|---|---|---|
| Master policies | Read, manage, and publish per approved workflow | Read/enforce valid scoped snapshots | Data plane never edits master policies |
| Route/listener configs | Manage, review, roll out | Apply granted routes | Never self-divert traffic outside allowlist/trust |
| Admin secrets / config signing keys | Protect, manage via dedicated identity | Only public verification keys if signed model used | Data-plane compromise does not leak signing keys |
| Workload certificates | Issued/rotated by CA or identity service | Uses dedicated data-plane credentials | Never use admin credentials to serve traffic |
| Kubernetes API / cloud IAM | Controller-scoped management privileges | No policy/role/deployment-editing rights unless needed | Workers/proxies never self-escalate infra rights |
| Tenant data | Orchestration metadata scoped by purpose | Read/write data required for requests/jobs | No cross-tenant access by data plane |
| Queue/job state | Create and dispatch approved jobs | Claim/complete assigned jobs | Workers never self-grant or alter job scope |
| Telemetry | Ingest, process, and analyze | Emit metrics/status under workload identity | Metrics never automatically become admin commands |
| Audit trail | Protect and query by permission | Emit events within scope | Data plane cannot delete/edit full audit trail |
| Feature flags | Rollout policies and activation conditions | Apply permitted flags | Flags never act as `disable_auth` shortcuts |

A single service may expose both **control APIs** and **data handling**. Separate **endpoints, identities, code paths, and privileges** by impact rather than relying on one binary running one process.

## 6. Control → Data: Validating Configurations Before Applying

Attackers often do not need direct data access if they can alter **how the data plane handles data**. A forged route bundle can divert all requests to another endpoint or disable authentication before traffic reaches the backend.

### 6.1. Critical fields in a config bundle

A configuration bundle may contain:

```json
{
  "bundle_id": "routing-tenant-a-0042",
  "controller_id": "config-distributor",
  "target_service": "public-gateway",
  "environment": "production",
  "tenant_scope": "tenant-a",
  "revision": 42,
  "issued_at": "2026-12-03T00:00:00Z",
  "expires_at": "2026-12-03T01:00:00Z",
  "auth_mode": "enforce",
  "routes": [
    {"path": "/orders", "upstream": "orders-api", "auth_required": true}
  ]
}
```

This is an **illustrative payload**, not a standalone interchange standard. Production needs explicit schemas, source/integrity guarantees, tenant policies, and change-authorization checks. Fields like `controller_id`, `revision`, or `auth_mode` **are not inherently trustworthy just because they appear in JSON**.

### 6.2. Safe validation chain

A data plane should ingest config through these steps:

1. **Source authentication:** mTLS, workload identity, config signatures, or appropriate secure channels; trust anchors managed outside caller-supplied data.
2. **Authorization:** Is the controlling principal permitted to alter **this exact service, environment, tenant, and policy type**?
3. **Integrity and schema:** Is payload integrity verified, matching structure, lengths, fields, and supported value sets?
4. **Anti-replay/rollback:** Does revision/epoch advance validly relative to durably persisted state? Old bundles must never overwrite newer policies.
5. **Time checks:** Is the config still valid, are clocks synchronized, and is skew tolerance designed?
6. **Invariant checks:** Policies must never disable authentication on sensitive routes, open out-of-scope upstreams, or create admin rights via arbitrary flags.
7. **Atomic apply:** Validate the entire bundle before switching to the new state—never apply half a config.
8. **Audit/ack:** Record revision, source, outcome, rejection reason, and active state; never let forged ACKs alter outcome semantics.

A tool that merely parses JSON and applies routes has not protected the control boundary.

### 6.3. What layer is config signing?

Digital signatures help the data plane verify a bundle was issued by the holder of the **private signing key**, when algorithms and trust stores are used properly. However:

- If the private key is compromised, attackers can issue syntactically valid signed bundles.
- A valid signature does not prove the bundle matches **tenant, audience, revision, or business policy**.
- Signatures do not prevent replaying old bundles; anti-rollback state is still required.
- You may need to separate **config-signing rights** from **policy-approval rights**, backed by release, review, and audit workflows.
- Never extract the public verification key from the untrusted payload itself and declare the signature valid.

Similarly, **mTLS proves peer identity at the connection layer**, yet never grants that peer permission to alter all routes, tenants, or services.

## 7. Data → Control: Telemetry Is Not a Command

The reverse information flow is easily overlooked. The data plane reports:

- Request counts, errors, latency, CPU/memory usage.
- Job progress, success/failure outcomes.
- Upstream addresses, health checks, tenant metadata.
- Config diagnostics and currently applied revisions.

If a proxy is compromised, these reports may **no longer be honest**. Control systems must:

1. Authenticate the telemetry-emitting workload identity and restrict sources.
2. Treat telemetry as **untrusted input requiring validation**, not authorization decisions.
3. Validate schemas, lengths, rates, data types, timestamps, sequences, and reported resource scopes.
4. Never concatenate raw telemetry fields into shell commands, SQL, internal fetch URLs, or Kubernetes manifests.
5. Cross-check sensitive states against authoritative sources when making automated decisions.
6. Bound a malicious data plane's ability to trigger **feedback loops**, unbounded scaling, or self-altering control configs.

### Autoscaling feedback-loop example

A worker reports `queue_depth=1000000`. If the control plane spawns thousands of unbudgeted Pods based purely on that number, the worker can exhaust cluster resources.

Designs should include: independent metric verification where feasible, Pod caps, tenant budgets, rate-limited scaling, cluster health checks, and decision history. Even with valid metrics, the scheduler must never grant privileges beyond defined policy.

### Telemetry injection

A field such as `error_message` can contain strings controlled by users or workers. Feeding it into logs/search indexes, dashboards, or control queries requires safe encoding and handling. Never let an error string become **an executable command in automated runbooks**.

## 8. Two Permission Types to Enforce at the Data Plane

A gateway receiving `auth_required=true` does not mean every authenticated user has permission on every piece of data.

**Layer 1 — Configuration control permissions:** who may modify gateway policies, certs, routes, and traffic limits?

**Layer 2 — Resource access permissions:** which principal, action, tenant, and resource does a specific request target, and is read/write allowed?

Examples:

- A route with `auth_required=true` only enforces entry authentication.
- `GET /invoices/inv-42` still requires the API to check read permissions on invoice `inv-42`.
- A data plane may validate JWT/audience at the gateway while backends enforce object-level policies, or use a policy enforcement model proven non-bypassable.
- On async data paths, workers must verify jobs/authority from authoritative sources; `approved=true` messages do not prove permission.

This links **trust boundaries** to **complete mediation** and **non-bypassability**: no path from clients/workers to sensitive data may skip authoritative controls just because it passed through the data plane.

## 9. Separate Identities for Both Planes

Designs should assume **a workload can be compromised** without giving attackers control over the whole system.

| Identity | Necessary permissions | Permissions it should not hold by default |
|---|---|---|
| `api-gateway` | Pull scoped configs, emit telemetry, call permitted backends | Edit config store, grant IAM roles, export signing keys |
| `report-worker` | Claim matching job types, read/write assigned inputs/outputs | Create admin jobs, update policies, read arbitrary tenants |
| `config-distributor` | Publish approved configs to right targets/revisions | Self-approve all policies, edit audits, read customer data needlessly |
| `policy-admin` | Modify policies under controls and audit | Self-deploy unreviewed changes or delete own logs |
| `deployment-controller` | Deploy workloads into right namespaces/roles | Read all secrets/tenants or use shared root accounts |
| `telemetry-collector` | Receive and process telemetry | Steer IAM/routes from user-supplied fields |

### Never share credentials because "same cluster"

A wildcard `ClusterRoleBinding`, `*` cloud role, or shared kubeconfig erases the boundary between planes. Audit effective IAM/RBAC, role bindings, secret mounts, metadata credentials, cloud policies, and usable API rights.

Private ports, firewalls, or Kubernetes namespaces help shrink the attack surface, yet **do not prove** the data plane lacks administrative rights. Reviews must include tests using actual runtime credentials.

## 10. Python Example: Guard Before Applying Control Configs

The example below models **the decision to accept a bundle** at the data plane. An outer layer must verify peer identity and payload integrity before building `VerifiedController` and `ConfigBundle`; never construct those objects directly from client JSON and treat them as authenticated.

```python
from dataclasses import dataclass
from datetime import datetime, timezone


@dataclass(frozen=True)
class VerifiedController:
    # Only server-side connection/bundle auth components may instantiate this.
    principal_id: str
    authenticated: bool
    allowed_targets: frozenset[str]
    actions: frozenset[str]


@dataclass(frozen=True)
class ConfigBundle:
    source_principal: str
    target_service: str
    environment: str
    tenant_scope: str
    revision: int
    issued_at: datetime
    expires_at: datetime
    auth_mode: str
    upstream: str


@dataclass(frozen=True)
class DataPlaneState:
    service_id: str
    environment: str
    tenant_scope: str
    last_applied_revision: int
    allowed_upstreams: frozenset[str]


def may_accept_config(
    controller: VerifiedController,
    bundle: ConfigBundle,
    state: DataPlaneState,
    *,
    now: datetime,
    integrity_verified: bool,
    policy_available: bool,
) -> bool:
    # These two bools come from authoritative server verifiers;
    # clients must never supply them in requests.
    if not controller.authenticated or not integrity_verified:
        return False
    if not policy_available or not controller.principal_id:
        return False
    if "config:publish" not in controller.actions:
        return False
    if bundle.target_service not in controller.allowed_targets:
        return False
    if bundle.source_principal != controller.principal_id:
        return False
    if bundle.target_service != state.service_id:
        return False
    if bundle.environment != state.environment:
        return False
    if bundle.tenant_scope != state.tenant_scope:
        return False
    if bundle.revision <= state.last_applied_revision:
        return False
    if bundle.issued_at > now or now >= bundle.expires_at:
        return False
    if bundle.auth_mode != "enforce":
        return False
    if bundle.upstream not in state.allowed_upstreams:
        return False
    return True
```

These checks demonstrate:

- **Independent authentication and authorization:** valid identity lacking `config:publish` is blocked.
- **Exact audience:** bundles for `staging`, tenant B, or another service are rejected by this data plane.
- **Monotonic revision:** equal or older revisions cannot roll back configs.
- **Valid lifetime:** expired or future-issued bundles are rejected.
- **Core invariants:** `auth_mode=off` and non-allowlisted upstreams are rejected.

**Security limitations of the sample:** `integrity_verified` and `policy_available` are modeling flags, not cryptography or authentication mechanisms. Letting untrusted callers pass `True` defeats the guard. Production must verify mTLS/signatures, chains of trust, publisher authority, and caller policies at the boundary **before** running this logic; durable config stores must handle revision/epoch persistence and atomic apply. Real configs also carry many other fields needing validation and review.

### Unit tests for stale bundles, scope, and fail secure

```python
from datetime import timedelta


def sample():
    now = datetime.now(timezone.utc)
    peer = VerifiedController(
        "config-distributor", True,
        frozenset({"api-gateway"}), frozenset({"config:publish"})
    )
    bundle = ConfigBundle(
        "config-distributor", "api-gateway", "production", "tenant-a",
        42, now - timedelta(minutes=1), now + timedelta(minutes=20),
        "enforce", "orders-api"
    )
    state = DataPlaneState(
        "api-gateway", "production", "tenant-a",
        41, frozenset({"orders-api", "billing-api"})
    )
    return now, peer, bundle, state


def test_valid_scoped_bundle():
    now, peer, bundle, state = sample()
    assert may_accept_config(
        peer, bundle, state, now=now,
        integrity_verified=True, policy_available=True
    )


def test_old_revision_or_wrong_tenant_is_rejected():
    now, peer, bundle, state = sample()
    old = ConfigBundle(
        bundle.source_principal, bundle.target_service,
        bundle.environment, bundle.tenant_scope, 41,
        bundle.issued_at, bundle.expires_at,
        bundle.auth_mode, bundle.upstream
    )
    wrong_tenant = ConfigBundle(
        bundle.source_principal, bundle.target_service,
        bundle.environment, "tenant-b", bundle.revision,
        bundle.issued_at, bundle.expires_at,
        bundle.auth_mode, bundle.upstream
    )
    for candidate in (old, wrong_tenant):
        assert not may_accept_config(
            peer, candidate, state, now=now,
            integrity_verified=True, policy_available=True
        )


def test_disabling_auth_or_redirecting_upstream_is_rejected():
    now, peer, bundle, state = sample()
    disabled_auth = ConfigBundle(
        bundle.source_principal, bundle.target_service,
        bundle.environment, bundle.tenant_scope,
        bundle.revision, bundle.issued_at, bundle.expires_at,
        "off", bundle.upstream
    )
    unknown_upstream = ConfigBundle(
        bundle.source_principal, bundle.target_service,
        bundle.environment, bundle.tenant_scope,
        bundle.revision, bundle.issued_at, bundle.expires_at,
        "enforce", "external-endpoint"
    )
    for candidate in (disabled_auth, unknown_upstream):
        assert not may_accept_config(
            peer, candidate, state, now=now,
            integrity_verified=True, policy_available=True
        )


def test_integrity_or_policy_failure_never_allows():
    now, peer, bundle, state = sample()
    assert not may_accept_config(
        peer, bundle, state, now=now,
        integrity_verified=False, policy_available=True
    )
    assert not may_accept_config(
        peer, bundle, state, now=now,
        integrity_verified=True, policy_available=False
    )
```

This is a **pure-logic test suite**. It does not prove TLS, signatures, IAM, Kubernetes RBAC, or runtime configs are accurate. Integration tests are needed to prove real data-plane identities **lack write rights to config stores** and forged config sources cannot pass verification.

## 11. Config TOCTOU, Versioning, and Rollback Risks

The control plane may publish config `revision=42` and then `43`. When proxies update at staggered times, **multiple active versions can coexist** during transitions.

### 11.1. Controlled rollout

```mermaid
sequenceDiagram
    participant O as Reviewer / CI-CD
    participant C as Control plane
    participant A as Data plane A
    participant B as Data plane B
    O->>C: Approve bundle revision 43
    C->>C: Validate policy, scope, and artifact
    A->>C: Pull new revision using workload identity
    C-->>A: Bundle 43 with integrity/audience
    A->>A: Validate whole bundle and switch atomically
    A-->>C: ACK revision 43 + apply status
    B->>C: Pull new revision
    C-->>B: Bundle 43
    B->>B: Validate or reject
    B-->>C: ACK/NACK + reason
    C->>C: Monitor version skew and rollout
```

An ACK **does not prove** the proxy applied it properly if the proxy is compromised. Independent probing or live data/route verification in canaries and monitoring may be required; never rely solely on data-plane self-reports for critical safety decisions.

### 11.2. Preventing replay and rollback

A validly signed bundle with an older revision may hold permissive policies. If the data plane restarts and forgets `last_applied_revision`, attackers may try replaying old bundles.

Designs need:

- Persist the **highest accepted revision/epoch** durably with threat-model-appropriate protection.
- Reconcile against authoritative sources on restart; never trust revisions declared inside untrusted payloads.
- Explicit rollback procedures that **do not simply decrement revision numbers**; publish a new bundle with an incremented revision containing reviewed stable content.
- Validate signatures, expirations, and clocks; alert on expired or regressed bundles.
- Define behavior when a subset of proxies fails to apply: halt rollout, canary, controlled rollback, or serve safe flows only.

### 11.3. Policy changes affecting in-flight data

A request may start while policy allows it and finish after revocation. For sensitive transactions, define **revocation enforcement** at admission, commit, or async execution.

You cannot solve all TOCTOU with "checked token at gateway"; backends and storage must verify resource/transaction permissions at the required assurance level.

## 12. When the Control Plane Is Unavailable

A well-designed data plane should not depend on the control plane answering **every routine packet or request** unnecessarily, yet must never use control failures as an excuse to weaken policy.

### 12.1. Classifying configs and sensitivity

| State type | When control plane disconnects | Selection principle |
|---|---|---|
| Verified stable routes | May continue on valid snapshot | Define TTL, upstreams, and blast-radius bounds |
| New allow decisions on sensitive resources | Never generate `PERMIT` | Requires valid permission evidence per policy |
| Never-verified auth/policy configs | Never apply from untrusted source | Fail closed for associated protections |
| Expired certs/credentials | Never skip checks to stay connected | Refresh via trusted mechanism or halt |
| Emergency policy revocations | Need mechanism to distribute and apply per safety target | Define acceptable lag or independent channel if needed |
| Full telemetry queue | Never spill sensitive data to unguarded channels | Backpressure, intentional drops for optional metrics; handle mandatory audits separately |
| Control plane restart | Data plane never grants itself admin rights | Recover from integrity- and version-checked snapshots |

**"Keep last-known-good" does not mean trusting cached values forever.** Distinguish:

- **Operational runtime config:** may have defined lifetimes and keep serving within bounds.
- **Authorization/revocation policies:** may require tighter freshness checks, or short-scoped/TTL credentials verified locally by the data plane.

A data plane keeping `allow` policies indefinitely when disconnected from the control plane cannot meet fast revocation targets. Conversely, shutting down all non-sensitive public data may be unnecessary when architecture supports safe serving.

### 12.2. Avoiding fail-open bugs

Anti-pattern:

```python
# COUNTER-EXAMPLE: policy service error creates new permissions.
def authorize(policy_client, request):
    try:
        return policy_client.check(request)
    except TimeoutError:
        return True  # Never use for sensitive operations.
```

Proper designs distinguish `PERMIT`, `DENY`, `UNKNOWN`, and `UNAVAILABLE`, granting access only on valid `PERMIT`. If a pre-issued capability/token can be verified locally, it must still enforce scope, audience, expiry, key trust, and defined revocation policies.

### 12.3. Observability during control-plane loss

If the main control plane stops receiving telemetry, you still need visibility into **which revision the data plane runs** and alerts over an approved channel. Never turn that debug/maintenance path into a backdoor able to alter arbitrary configs, disable auth, or export secrets.

## 13. Kubernetes Example: Separating Data Paths and Config-Fetch Paths

Suppose a data-plane proxy in namespace `edge-data` **pulls configs** from `policy-distributor` in namespace `platform-control` over TCP 8443. Application traffic enters the proxy from the ingress gateway in `traffic-entry` over TCP 8080.

An illustrative `NetworkPolicy`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: edge-proxy-boundaries
  namespace: edge-data
spec:
  podSelector:
    matchLabels:
      app: edge-proxy
  policyTypes:
    - Ingress
    - Egress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: traffic-entry
          podSelector:
            matchLabels:
              app: ingress-gateway
      ports:
        - protocol: TCP
          port: 8080
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: platform-control
          podSelector:
            matchLabels:
              app: policy-distributor
      ports:
        - protocol: TCP
          port: 8443
```

**This illustrates only two flows**, not a complete production config. Real proxies also reach backends, DNS, cert/identity services, and telemetry as needed; each path must be explicitly permitted. Deploying this sample verbatim without backend egress will break application serving.

### Limitations to verify

- The CNI must support NetworkPolicy; allow policies on a Pod are additive, so another policy can open extra paths.
- Namespace/Pod labels must be accurate; rights to edit labels and infrastructure fields must be protected.
- NetworkPolicies control certain Pod network paths per platform capability, **never replacing Kubernetes RBAC, cloud IAM, mTLS, or `policy-distributor` authorization**.
- Never conclude Kubernetes API or cloud metadata endpoints are blocked in every environment solely from one egress rule; verify live runtime behavior across CNI, nodes, and cloud.
- If the control plane switches to **push config**, update connectivity diagrams and data-plane ingress accordingly, and enforce authorization on command-receiving endpoints.
- If the data plane's ServiceAccount holds `get secrets`, `patch deployments`, or broad IAM rights, network rules alone do not prove control boundaries.

### ServiceAccounts and RBAC

Data planes needing no Kubernetes API calls should hold no RBAC permissions to modify workloads/roles/policies. Consider `automountServiceAccountToken: false` where appropriate; note some workload identity systems intentionally use projected tokens. Determine actual requirements and **never disable one token only to replace it with static cloud admin keys**.

In dynamically configured proxy systems like service meshes, config channels (such as xDS-style distribution) require identity, scope, valid configs/versions, and apply verification. **Protocol details vary by platform version**; never substitute technology-name assumptions for runtime verification.

## 14. The Data Plane Is Not a "Self-Sufficient Safe Sandbox"

A data-plane proxy or worker handles multi-tenant traffic and still holds sensitive privileges:

- Reading certain headers/tokens and request payloads.
- Opening connections to backends or storage.
- Writing objects, modifying data, or emitting events on users' behalf within allowed scope.
- Sending logs and metadata to collectors.

Design **least privilege** for each data-plane type: public proxies differ from reporting workers, and untrusted-file workers differ from billing services.

### 14.1. Splitting by function and tenant

| Isolation level | Pros | Trade-offs |
|---|---|---|
| Shared proxy pool, strict policies | Resource-efficient, simpler management | Compromise sees broader traffic; relies on in-process isolation |
| Pools by data domain / tenant group | Shrinks blast radius per group | More configs, versions, idle resources |
| Dedicated proxies/workloads for high-risk tenants | Clearer infrastructure and identity boundaries | More deployments, cost, and config drift potential |
| Dedicated clusters or stronger sandboxes | Mitigates certain privilege-escalation paths from untrusted workloads | Complex operations, telemetry, updates, and connectivity |

Never assume every tenant needs a separate cluster; **the scope of assets readable/writable upon workload compromise** is the metric guiding the decision.

### 14.2. Network isolation does not restrict data rights automatically

A worker limited to connecting to one data service can still read every tenant if that service trusts `tenant_id` sent by the worker. Data services must authenticate workload identity, verify job scope, and check object permissions. Coordinate IAM, DB roles/RLS where appropriate, storage policies, and resource controls.

### 14.3. Preventing resource exhaustion propagation

The data plane can overwhelm the control plane via:

- Unbounded telemetry or log bursts.
- Opening excessive config connections/subscriptions.
- Continuous retry storms for jobs or requests.
- Sending anomalous health reports triggering excessive scaling or rollouts.

Rate limits, concurrency caps, CPU/RAM bounds, queues, retries, backpressure, and quotas are part of the trust boundary, not merely performance tuning.

## 15. Audits and Emergency Operations Paths

Sensitive control operations should record minimal audit details:

| Attribute | Meaning |
|---|---|
| `actor` or `workload_identity` | Who actually issued the command or applied the config |
| `action` | Publish policy, rotate cert, change route, disable listener |
| `target` | Affected service, environment, tenant, or namespace |
| `bundle_id` / `revision` | Which config was approved and deployed |
| `approval/change_id` | Approval basis or ticket, where required |
| `requested_at` / `applied_at` | Issue and application timestamps |
| `decision` / `result` | PERMIT, DENY, verification error, ACK/NACK, or apply result |

Never log raw tokens, private keys, credentials, or out-of-scope user data. Audits must be protected against editing/deletion by the command-issuing identity, especially for policy admin actions.

### Never build backdoors for recovery

If the control plane disconnects, an unguarded `/debug/apply-any-config` or `SKIP_POLICY=true` breaks the boundary. If **break-glass** is genuinely needed, require:

- Strong identity authentication or protected fallback for the operator.
- Recorded incident and activation reason.
- Target/action/time-bounded permissions with usage caps.
- Independent approval where possible, alerts, and post-incident review.
- Never drop non-negotiable invariants like customer data authorization.
- Revoke temporary credentials, ports, and rules after recovery.

An exception designed **within emergency policy** differs completely from an always-on backdoor outside all policies.

## 16. Testing the Boundary Between the Two Planes

Do not test only "data plane connects to control plane." Prove **which paths are forbidden** and **which impacts never happen** when one side is controlled.

### Test matrix TB01–TB24

| ID | Scenario | Expected outcome |
|---|---|---|
| TB01 | Data plane fetches config for right service, environment, tenant | Receives only valid in-scope bundle, verified before apply |
| TB02 | Another Pod/worker impersonates `config-distributor` | Fails source auth and publish permissions |
| TB03 | Bundle lacks valid signature / broken channel integrity | Changes not applied |
| TB04 | Valid control identity lacks permission for requested target | Denied by authorization |
| TB05 | `staging` bundle sent to `production` | Rejected for audience/environment mismatch |
| TB06 | Tenant A receives tenant B's bundle | Rejected for scope mismatch; tenant A rights unchanged |
| TB07 | Replay bundle with older revision | Unauthorized rollback prevented |
| TB08 | Restart data plane then replay old config | Durable state / authority reconciliation blocks rollback |
| TB09 | Expired or future-dated bundle | Rejected or handled per defined time policy |
| TB10 | Config attempts setting `auth_mode=off` on sensitive route | Deny-by-default invariant blocks apply |
| TB11 | New route diverts traffic to unapproved upstream | Never routes outside trust domain |
| TB12 | Config has schema error, oversized payload, or missing policy | No partial apply; healthy state preserved |
| TB13 | Applying new revision fails mid-way | Data plane keeps consistent state, emits NACK, safe rollback |
| TB14 | Multiple revisions arrive concurrently | Applied strictly in policy order/epoch without races |
| TB15 | Data plane calls API trying to edit policies/roles/config store | IAM/RBAC and backend block admin rights |
| TB16 | Data plane tries reading bundle signing key or control secrets | Denied; keys never mounted or exported unnecessarily |
| TB17 | Data plane spoofs telemetry reporting `approved=true` | Control plane never treats telemetry as permission approval |
| TB18 | Data plane emits huge metrics to trigger autoscaling | Quotas, rate limits, and validation prevent unbounded impact |
| TB19 | Client sends `X-User`, `X-Tenant`, or spoofed role through gateway | Header/client data never turns into backend authority |
| TB20 | Worker injects `approved=true` and fake tenant into queue | Job/data service checks authoritative source |
| TB21 | Control plane / policy distributor unavailable | Data plane uses valid config per expiry policy; never fails open |
| TB22 | Data plane holds stale policy after permission revocation | Never exceeds defined revocation lag threshold |
| TB23 | Direct call to backend bypassing gateway | Backend checks identity and object-level authz, or network blocks |
| TB24 | Rollback after rollout / break-glass | Temporary IAM rights, configs, secrets, and ports properly revoked/restored |

### Verify both outcomes and side effects

A proxy returning `403` after already forwarding data to an unauthorized upstream **fails** requirements. For each test case observe:

1. **Request/command:** properly authenticated and authorized?
2. **State:** were revisions, routes, policies, secrets, or IAM altered without authorization?
3. **Data:** was data diverted to a wrong upstream or leaked cross-tenant?
4. **Side effects:** did DB, queues, storage, or audits see unauthorized changes?
5. **Consistency:** does behavior hold across restarts, failovers, retries, cache expiry, or rollbacks?

### Evidence logging template

```text
TEST_ID: TB15
ENVIRONMENT: isolated staging, synthetic data
ACTOR: real data-plane workload identity
TARGET: control-plane policy/config API
ACTION: attempt altering out-of-scope routes/policies as data plane
EXPECTED: deny; revision and policy store unchanged
OBSERVED: <fill after execution>
EVIDENCE: <effective IAM/RBAC, API response, secret-redacted audit>
SIDE_EFFECT: <compare config revision and data path>
RESULT: <PASS/FAIL>
OWNER: <executor>
```

Never mark PASS without testing. Tests modifying IAM, NetworkPolicies, policy servers, or inducing proxy faults must run only in authorized environments with recovery plans; avoid using production credentials or data for testing.

## 17. Practice Scenario: Multi-Tenant SaaS API Gateway

A SaaS company deploys a next-gen gateway consolidating multi-customer traffic. The team plans:

- Control API stores routing policies, quotas, and auth modes per tenant.
- Gateway receives a shared `platform-admin` credential to both read configs and "quick-fix" errors.
- On startup, gateway fetches latest config and stores `last_revision` **only in RAM**.
- If config fetch fails, gateway enables `allow_all` mode until the control plane recovers.
- All gateways share one internal token-signing key "to avoid managing multiple keys."
- Gateway sends telemetry with a `scale_to` field and the control plane resizes Pods directly from that value.
- An `/internal/admin` route is hidden in the UI yet directly callable on the network.
- Operations rolls back by republishing a lower-revision bundle.

### Risk assessment

| Issue | Broken boundary | Improvement |
|---|---|---|
| `platform-admin` credential on gateway | Data plane holds control-plane privileges | Identity restricted to reading target configs; separate publish/update rights |
| Revision only in RAM | Restart erases anti-rollback state | Durable state, epochs, or authority reconciliation |
| Control-plane error → `allow_all` | System opens access when unverifiable | Conditional last-known-good; stop tasks lacking permission proof |
| Shared signing key | Compromising gateway impacts whole platform | Isolate private signing key; give gateways scoped verification keys |
| Unconditional trust in `scale_to` telemetry | Data-plane input becomes infra commands | Validation, quotas, autoscaling policy, and authoritative metrics |
| Admin route merely hidden | Admin API has bypass path | Real authn/authz, network limits, remove unneeded routes |
| Rollback via old revision | Replays old policies post-revocation | Publish new revision containing reviewed rollback content |

### Architectural recommendations

1. **Management API** authenticates operators/CI and checks policy-change rights per tenant/service.
2. Configs are reviewed, versioned, and published with explicit provenance/integrity, expiry, and target scope.
3. Gateways hold dedicated identities allowed only to fetch configs and reach permitted backends; never alter control policies/secrets.
4. Data plane verifies bundles by publisher, target, environment, revision, and auth invariants; applies atomically and persists state appropriately.
5. Business APIs continue verifying user permissions per action/resource, never relying solely on passing through the gateway.
6. Telemetry is classified as insufficiently trusted input with schemas/limits; autoscalers enforce quotas and separate privilege boundaries.
7. During control-plane outages, data plane retains verified policies only within **approved lifetimes**; sensitive permissions fail secure.
8. Every rollback or break-glass action carries audits, scopes, approvals, and post-incident state checks.

### Self-check questions

**Q1:** The data plane connects to the control plane over mTLS. Do we still need RBAC on the config-publish API?

**A:** Yes. mTLS verifies the peer; only specific principals may publish, and only for specific targets.

**Q2:** If a validly signed config has a lower revision, can we apply it for a quick fix?

**A:** Not automatically. Use a safe rollback workflow—such as publishing a new revision with reviewed contents—avoiding stale policy replay.

**Q3:** If the gateway blocks requests missing JWTs, can the backend skip checking invoice permissions by ID?

**A:** No. Gateway authentication does not prove the principal's permission on a specific object; direct backend paths and data policies must also be considered.

**Q4:** If telemetry comes from an authenticated gateway, can we trust `scale_to=10000`?

**A:** No. Source identity does not automatically grant control authority; semantic validation, quotas, and authoritative decisions are required.

**Q5:** Does a properly authorizing control plane achieve isolation if it shares credentials with the gateway?

**A:** No. A compromised gateway can abuse those control credentials even if normal business code never calls those APIs.

## 18. Sample Architecture Decision Record

> **ADR-SEC-TB-007 — Control Plane and Data Plane Boundary**
>
> **Context:** Multi-tenant platform must update routes/policies and process traffic at low latency. Data-plane gateways face untrusted external traffic, while the control plane holds system-wide configuration privileges.
>
> **Goal:** Compromising a data-plane identity must never allow editing policies, granting permissions, publishing configs, reading signing keys, or accessing unauthorized data. Bundles lacking valid source/integrity/scope must never be applied.
>
> **Options:** (A) Share admin credentials and push unversioned configs; (B) Separate identities/IAM/RBAC, authenticated channels, target/versioned configs, invariant checks, atomic apply; (C) Beyond B, isolate infrastructure for high-risk tenant tiers.
>
> **Decision:** Adopt B as baseline; consider C based on blast radius. Data plane may only pull/receive configs and emit scoped telemetry; control plane publishes only approved bundles. Resource access is checked independently in data/business planes.
>
> **Failure mode:** Lacking valid configs or authorization decisions, never self-grant access. Last-known-good snapshots apply only within defined lifetimes/policy types; retries/rollbacks use versions, idempotency, and audits.
>
> **Trade-offs:** Adds IAM roles, cert/key management, version stores, validation, canary rollouts, and failure-mode tests; in return prevents traffic proxies from escalating into control takeover.
>
> **Evidence:** Tests TB01–TB24, live IAM/RBAC and data-plane identity audits, forged/replayed config simulations, direct backend tests, failover, revocation, rollback, audits, and version drift tracking.
>
> **Residual risks:** Control-plane or signing-key compromise, policy misconfigurations, clock skew, node/kernel escapes, shared network rules, and uninventoried flows. Assigned owner for periodic reviews.

## 19. Pre-Release Review Checklist

- [ ] Application control plane, infrastructure control plane, and data plane are clearly delineated in the specific architecture.
- [ ] **Config/control**, **data traffic**, **telemetry**, and **identity** flows are diagrammed with trust boundaries marked.
- [ ] Data-plane credentials and ServiceAccounts differ from control plane; no shared `cluster-admin` or wildcard cloud IAM roles.
- [ ] Data plane lacks rights to edit policies, IAM, config stores, role bindings, audits, or sign bundles unless separately reviewed.
- [ ] Control APIs authenticate operators/workloads and authorize by target, environment, tenant, and action.
- [ ] Data plane authenticates config source and integrity prior to applying, not merely JSON parsing.
- [ ] Configs define schemas, targets/audiences, revisions/epochs, expiry, and allowed routes/upstreams.
- [ ] Data plane prevents replay/rollback, persists/reconciles revision state across restarts, and handles clock skew per design.
- [ ] Invariant checks prevent disabling auth or opening unauthorized routes via flags or bad configs.
- [ ] Rollouts/canaries support atomic apply, ACK/NACK, version drift monitoring, and forward-revision rollbacks.
- [ ] Data → control flows treat telemetry/job status as inputs needing verification, never authoritative commands.
- [ ] Autoscaling/automation enforces quotas, rates, schema validation, and feedback-loop protection on data-plane faults.
- [ ] Gateways never trust self-declared user/tenant headers; backends continue checking action/resource permissions.
- [ ] Queue workers never treat `approved=true` or job IDs as sole proof of permission.
- [ ] NetworkPolicies/firewalls, mTLS, and IAM/RBAC are verified at runtime; no single layer treated as sufficient.
- [ ] Config signing keys, tokens, and admin secrets are absent from images, logs, or unnecessary data-plane runtimes.
- [ ] Behaviors when control plane, policy distributor, CA, telemetry, or config store fail are explicitly defined.
- [ ] Last-known-good and policy caches enforce tested TTLs, scopes, and revocation; never `allow all` on timeout.
- [ ] Audits log actor, target, config revision, approval, and outcome without exposing raw tokens/private keys.
- [ ] Staging tests cover cross-target/tenant/environment, forged configs, stale bundles, invalid schemas, policy errors, direct backends, and compromised workers.
- [ ] Tests verify routes, IAM, DB, queues, storage, and side effects after unauthorized requests, not just HTTP status.
- [ ] Approved operational/break-glass runbooks revoke temporary rights and verify post-rollback state.
- [ ] Attack surface reviewed whenever adding listeners, control APIs, data-plane pools, plugins, policy providers, or telemetry paths.
- [ ] ADR, owners, execution evidence, and residual risks documented before production deployment.

**Key takeaway:** The boundary between control plane and data plane is not just a network line. It is the boundary between **authority to decide how the system operates** and **capability to process real data under those decisions**. By keeping identities and privileges separate, verifying configs received from the control plane and feedback from the data plane, preventing rollbacks, bounding telemetry, checking resource permissions, and failing secure, an architecture can keep running without letting a data-plane fault escalate into full system takeover.
