# Defense in Depth Is Not Configuration Duplication

> **Chapter:** Defense in depth  
> **Module:** `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`  
> **Scope:** Applying defense in depth to design control layers with complementary protection value, tied to trust boundaries, least privilege, secure defaults, attack surface reduction, and failure behavior. The focus is on **evaluating architectural decisions before deployment**.

## 1. Why Does "Adding More Layers" Not Guarantee Better Security?

Suppose a system configures "allow logged-in users only" in three places: the gateway, the API, and the UI. Designers call that three layers of defense. However, if a logged-in user sends a request to read a document belonging to another account, all three places may let it through. They check **the same condition**, and omit **the same type of unauthorized access**.

**Defense in depth** is a strategy of placing multiple protection measures at meaningful architectural points so that when one measure fails or is bypassed, remaining measures can still prevent, detect, contain, or aid recovery after an incident. The strategy's value lies in **diversity of function, boundaries, and covered failure modes**, not in the count of checkboxes, firewalls, or configuration statements.

For example, for private documents:

- Gateway authenticates **who is calling** and limits traffic.
- Document API checks **who can do what with the specific document**.
- Storage repository is configured **private by default** and grants only least-privilege service permissions.
- Encryption keys and decryption permissions limit impact if a storage access path is exposed.
- Audit logs and alerts support **detecting anomalous behavior**, while key/permission revocation and recovery plans **limit impact duration**.

These mechanisms are neither identical nor fully interchangeable. API authorization does not substitute for repository configuration; repository configuration does not substitute for per-document permission checks; encryption does not fix an API bug that decrypts and returns data to the wrong person.

### Learning Objectives

After this lesson, learners can:

1. Distinguish defense layers with complementary mechanisms or scopes from duplicating the same configuration rule.
2. Identify **common-mode failures**, shared dependencies, and control bypass paths.
3. Map attack paths across trust boundaries and select suitable preventive, detective, containment, and recovery measures.
4. Evaluate coordination among authentication, authorization, network segmentation, least privilege, data protection, and monitoring.
5. Define verification criteria for each layer, including scenarios assuming **one layer has already failed**.

## 2. What Makes a Defense Layer Meaningful?

A defense layer is meaningful when you can state **the risk it addresses**, **where it enforces**, **the asset it protects**, **conditions under which it fails**, and **which layer remains effective after that failure**.

| Criterion | Evaluation Question | Signs of Good Design |
|---|---|---|
| **Objective** | Which scenario does this layer prevent, detect, or contain? | Clear abuse cases and security invariants. |
| **Boundary** | Which trust boundary does the layer sit before/after? | Placed where it genuinely controls data flows or privileges. |
| **Enforcement authority** | Who can alter, bypass, or disable this layer? | Admin rights properly separated, deny by default. |
| **Independence** | Does a fault in layer A break layer B at the same time? | Layers do not depend entirely on the same error-prone assumption or config. |
| **Effect on failure** | When A is bypassed, what does B still stop or limit? | Concrete test scenarios and expected outcomes. |
| **Observability** | How are failures or bypasses of the layer detected? | Signals, alerts, and continuous verification mechanisms. |
| **Cost and operations** | How much latency, effort, and config risk does this layer add? | Risk-reduction benefits clearly outweigh added cost and complexity. |

**A defense layer does not have to be a separate tool.** A data-layer query constraint and an API permission check can both participate in protecting data yet fail in different ways. Conversely, two distinct security products can still fail together if both rely on one wrong allowlist or can be widened from one place.

### 2.1. Three Easily Confused States

**State A — Operation duplication:** Two proxies both check "has valid token" using a copied configuration. This may help one proxy block when the other accidentally fails to execute, yet does **not** stop a valid user's token from accessing unauthorized data. This cannot be called two fully independent layers.

**State B — Same goal, different enforcement points:** The API checks document download permissions; the private repository rejects direct access using user identities. If an object URL leaks, repository configuration can still restrict direct access paths. Both layers contribute at different boundaries, though you must still assess whether the API holds overly broad repository rights that turn it into a leak path itself.

**State C — Different goals, coordinated:** Gateway rate-limits requests; API authorizes per object; background service uses least privilege; data exports are logged to spot anomalous retrieval. No single layer proves the system is safe, yet together they prevent or contain distinct scenarios.

**Design conclusion:** Repeating a control can be useful redundancy if implementation and paths differ; however, analyze clearly which bugs it covers and which remain common causes. Never automatically add "+1 layer" to security posture just because another configuration exists.

## 3. Thinking from Attack Paths Instead of Tool Catalogs

One way to test defense in depth is describing **the path an attacker must take to reach their objective**. For document downloads, the attack path could be: hold a valid account → guess someone else's document ID → call download API → access data. An authentication gateway does not block this path because the attacker holds a real account. Controls belong at **object-level authorization** and repository access constraints.

```mermaid
flowchart LR
    U["User / Attacker"] --> G["Gateway: Authentication, Traffic Limiting"]
    G --> A["Document API: Object-Level Authorization"]
    A --> D["Data Access: Tenant/Permission Filtering"]
    D --> S["Private Store: Least-Privilege Service Rights"]
    S --> K["Protected Data"]
    A -. "Security events" .-> M["Audit / Detection"]
    D -. "Anomalous events" .-> M
    M --> R["Response: Revoke Rights, Lock, Isolate"]
```

This is a **conceptual** diagram; it does not assert every system must have a separate data store or logging service. What matters is clarifying **which condition each checkpoint protects** and whether it can be bypassed via another path.

### 3.1. Path and Defense Layer Map

| Attack Path / Failure | Layer with Primary Effect | Complementary Layer That Can Limit Impact |
|---|---|---|
| Unauthenticated caller invokes API | Valid authentication at ingress/trust point | Store blocks direct access, rate limiting, logs access attempts |
| Logged-in user reads another group's document | Authorization **for the exact document and context** | Tenant filtering at data access layer; scoped service privileges |
| Gateway misconfigured and allows access into internal service | Service independently checks required identity/permissions | Network policies, service-to-service auth, private store |
| Worker compromised | Process isolation and least-privilege service rights | Network segmentation, scoped KMS and data object permissions |
| Storage URL leaked | Non-public store; properly scoped/timed access permissions | API download policies, URL scope/revocation limits, anomalous download alerts |
| File-generating component errs and skips checks | Quarantine state, release only when conditions met | Separated store permissions; users lack direct download path from quarantine |
| Bulk data downloading hard to block completely | Business-level quotas/volume limits | Logs, anomalous rate/sequence detection, account lockout and investigation |

Placing multiple measures on one path helps only if those measures **are enforced across all plausible access paths**. A layer present only on the "happy path" that can be bypassed via internal APIs, background jobs, direct URLs, or admin paths is insufficient protection for the system.

## 4. Distinguishing Configuration Duplication from Genuine Defense

Examine four options for a document management service:

| Option | Surface Appearance | When One Bug Occurs | Assessment |
|---|---|---|---|
| Two gateways sharing `allow authenticated` rule | "Two authentication layers" | Valid yet unauthorized user passes both | May back up execution failure in one gateway; **adds no** object-level permission check |
| Two WAFs importing the same ruleset | "Two web application firewalls" | Payload missed by the ruleset passes both | May have operational value, yet suffers common failure from shared ruleset/assumptions |
| Gateway authN + API `document.read` check + private store | Three decisions across three boundaries | Valid token insufficient to read other docs; leaked URL may not reach store | Clear complementary functions and protection scopes |
| API authorization + query tenant condition + access audit | Prevent + contain + detect | If API misses permission check, query still has a chance to block cross-tenant; audit aids detection | Complementary value, though DB permissions and log quality must be verified |

Subtlety: **different product names do not guarantee independence**, and **same control type does not mean useless**. Two authorization layers can add value when one checks business permissions and the other enforces tenant boundaries via constrained queries, provided both do not accept the same spoofed client-supplied permission claim.

Example of insufficient configuration duplication:

```text
Gateway:
    require(valid_access_token)
Service A:
    require(valid_access_token)
Service B:
    require(valid_access_token)

Missing:
    require(canRead(subject, requested_document))
```

All three places merely verify the token. If A calls B with the service's own token or an unchecked forwarded token, the design can also introduce a "confused deputy" vulnerability: a privileged component exploited to read data on behalf of an unauthorized caller. Explicitly define **initiator**, **service identity**, **delegated authority**, **target object**, and **mandatory authorization enforcement points**.

## 5. Common-Mode Failures Across Layers: Why "Three Layers" Collapse Together

**Common-mode failure** occurs when a single cause disables multiple layers together. This is why defense in depth cannot be evaluated merely by counting layers.

### 5.1. Sources of Shared Dependencies

| Shared Dependency Source | Example | Consequence |
|---|---|---|
| **Same config/policy source** | All gateways load an erroneously edited `allow-all` file | All gateways permit simultaneously |
| **Same identity or admin key** | All services share one service account able to read every tenant | Compromising one secret crosses multiple zones |
| **Same data assumption** | Multiple tiers trust client-sent `X-User-Id` | Spoofing one header passes multiple layers |
| **Same enforcement point** | All controls live at the gateway, yet workers can call API directly | Internal path bypasses every control |
| **Same software update path** | Both proxies run the same exploitable library and buggy version | One exploit affects both |
| **Same operational error** | One operator/task disables logs, firewalls, and permission checks to troubleshoot | Operational action drops multiple layers simultaneously |
| **Same availability dependency** | Multiple filters depend on one PDP; when PDP fails, all default allow | Dependency outage turns into system-wide open permissions |

You do not need to isolate every single service, tool, or policy absolutely: doing so raises costs, creates policy discrepancies, and complicates auditing. The goal is **identifying critical shared dependencies**, deciding reasonable separation levels, and designing safe failure behavior.

### 5.2. Why You Must Not Multiply Probabilities Arbitrarily

Suppose one layer's bypass rate in a test model is 10%. You cannot automatically conclude two similar layers yield only 1% risk. To compute the probability both are bypassed together, examine dependence:

\[
P(A \cap B)=P(A)\times P(B\mid A).
\]

Where:

- `A`: first layer bypassed.
- `B`: second layer bypassed.
- `P(B | A)`: probability the second layer is bypassed **given the first layer was already bypassed**.

Only with grounds to assume **independence** can `P(B | A) = P(B)` be used. Two controls sharing the same bug or flawed policy can have very high `P(B | A)`. In security practice, probabilities are hard to estimate reliably, so a more useful approach is **enumerating failure scenarios and testing each layer's response**.

## 6. Hands-on Scenario: Multi-Tenant Document Download Service

A SaaS application stores documents for multiple organizations. Users in tenant A must not read tenant B's documents, even if they know the ID. The application has a gateway, Document API, metadata database, object storage, and preview-generation worker.

### 6.1. Design Lacking Depth

The development team built two layers:

1. Gateway verifies the login token.
2. Document API also verifies the token using the same library.

Then the API reads data using the query:

```sql
-- Illustrates dangerous query path: filters solely by caller-provided ID.
SELECT id, tenant_id, object_key
FROM documents
WHERE id = :document_id;
```

If a tenant A user submits tenant B's `document_id`, both authentications succeed. The query still returns B's metadata. This is an **object-level authorization vulnerability**, which cannot be fixed by adding a third token validation check.

### 6.2. Design Adding Functionally Distinct Control Points

Suppose the team fixes the access path:

1. **External boundary authentication:** gateway verifies identity and forwards only verified context; filters anomalous traffic.
2. **Business authorization at API:** based on caller, `document.read` action, membership permissions, document state, and relevant tenant. Never trust client-declared `tenant_id` as authority.
3. **Tenant constraint at data retrieval:** queries enforce trusted tenant conditions and/or properly designed row-level security; disallow general query paths from skipping conditions.
4. **Least-privilege storage permissions:** object storage is not public. Document API reads only needed areas; preview worker lacks arbitrary issuing/ACL-editing rights.
5. **Download path controls:** signed URLs if used must have evaluated scope, expiration, and revocation behavior; avoid long-lived URLs bypassing authorization.
6. **Detection and response:** record denied accesses, abnormal download rates, cross-tenant attempts; maintain plans to revoke credentials and isolate compromised workers.

Example query with added constraint:

```sql
-- Tenant condition must come from server-verified context.
SELECT id, tenant_id, object_key
FROM documents
WHERE id = :document_id
  AND tenant_id = :verified_tenant_id;
```

This query **does not replace full authorization**: within the same tenant, two members may still hold different permissions. Where rules are complex, corresponding controls are needed. Also verify that real queries always receive the right tenant and that the DB account cannot arbitrarily bypass intended protections.

### 6.3. Testing When One Layer Is Bypassed

| Assumed Incident | Potential Impact | Which Layer Still Helps? | Evidence to Verify |
|---|---|---|---|
| Gateway misconfigured to allow unauthenticated request | Request enters Document API | API independently verifies required identity/permission proof; store stays private | Send direct request via reachable path, confirm no document returned |
| API bug skips tenant check on an endpoint | User requests other tenant's document ID | Tenant-constrained query or RLS; DB permission limits | Test cross-tenant access across all relevant endpoints/workers |
| Object key leaked via logs | Others learn file location | Private store, service permissions, and URL restrictions | Cannot use key to access object without valid credentials |
| Thumbnail worker compromised | Attacker uses worker identity | Read/write scoped to thumbnail area, network segmentation, KMS limits | Attempt reading original files out-of-scope and editing bucket ACLs; must be denied |
| Authorization service times out | Access decision unclear | Never return data by default; storage rights do not auto-open | Test `UNKNOWN`, `ERROR`, timeout, and expired cache |
| Download path abused in bulk | Risk of excessive data scraping | Per-principal and per-resource quotas, detection monitoring, permission limits | Evaluate rate limits, alerts, and revocation response |

If the same service identity can bypass both tenant filtering and store permissions, layers still share a **common failure point**. Hence examine not only valid request paths but also scenarios where **an internal service is already compromised**.

## 7. Four Complementary Control Groups

Defense in depth involves more than "blocking requests in multiple places." A helpful framework divides control effects into four groups:

| Group | Objective | Example | Limitation |
|---|---|---|---|
| **Prevent** | Stop unauthorized actions from occurring | Authentication, object authorization, input validation, private buckets | Bugs, wrong policies, or bypass paths always remain possible |
| **Contain** | Shrink blast radius if one layer is bypassed | Least privilege, network segmentation, worker isolation, KMS limits | Cannot automatically undo actions already wrongly allowed |
| **Detect** | Spot anomalous behavior or state | Contextual audits, data export alerts, configuration drift checks | Detection has latency and false positives/false negatives |
| **Recover** | Reduce incident duration and consequences | Credential revocation, config rollback, data restore and reconciliation | Requires execution procedures and proof of recoverability |

These groups coordinate along an attack path. For instance, if an authorization bug causes cross-tenant access, DB filters may prevent it; if data is still accessed, service permission limits shrink scope; audits and monitoring detect it; key/permission revocation limits incident duration.

**Detection does not replace prevention** when assets demand strict confidentiality; it is part of a strategy for handling remaining damage. Likewise, encryption at rest does not replace application permission checks when the application is permitted to decrypt and return contents.

## 8. Trust Boundaries, Assumptions, and Bypass Paths

A common weakness of "multi-layer" architectures is that layers only sit on one request path drawn by the design team, while the real system has other paths:

- Admin endpoints, cron tasks, workers, and maintenance tools accessing services directly.
- An integration system holding service credentials allowed to call APIs bypassing the public gateway.
- Direct download URLs, CDNs, backup buckets, or data copies bypassing API authorization.
- Services sharing admin tokens/roles instead of task-matched permissions.
- Incident recovery workflows temporarily disabling WAF, auditing, or permission checks without exception controls.

Ask **"if layer A disappears for 10 minutes, who can reach the asset via which paths?"** The answer usually pinpoints where protection is needed at the next tier.

```mermaid
flowchart TD
    C["Client"] --> GW["Gateway"]
    GW --> API["Application API"]
    JOB["Internal worker"] --> API
    ADMIN["Admin tools"] --> DB["Data store"]
    API --> DB
    API --> OBJ["Object storage"]
    CDN["CDN / download links"] --> OBJ
    GW -. "Does not cover all paths" .-> JOB
    GW -. "Does not cover all paths" .-> ADMIN
    DB -. "Needs authorization at store" .-> DATA["Private data"]
    OBJ -. "Needs object policies" .-> DATA
```

The diagram highlights **coverage**. Not every system has these exact paths; design teams must inventory real paths in their own systems. Placing a gateway in front of clients does not automatically protect paths from workers, administrators, or CDNs to data.

### Checking Core Assumptions

For each layer, write briefly:

```text
Control: Read permission check in Document API
Assumptions:
  - Every document read path passes through this check; or has an equivalent layer.
  - Subject and tenant come from authenticated identity.
  - ALLOW decision binds to the right action and object.
  - Errors/UNKNOWN are never turned into ALLOW.
  - Background services and admin paths have no uncontrolled permission exceptions.

If an assumption fails:
  - Check what the data layer/download path still protects.
  - Record residual risk and add appropriate measures/test criteria.
```

This turns defense in depth from a pretty diagram into **testable engineering commitments**.

## 9. When Does Adding Layers Make the Architecture Weaker?

Adding layers also introduces new costs and risks:

1. **Conflicting configurations:** Two authorization systems with differing rules lead operations to "temporarily disable" one layer when business errors arise.
2. **Reliance on one misconfiguration:** Three systems copying the same `allow-all` fail together, while misleading reviewers into thinking three independent layers exist.
3. **High latency and degraded availability:** Too many calls to a policy service cause timeouts; the team adds a fallback allowing access when policy fails.
4. **Unclear accountability:** API assumes gateway checked, gateway assumes API handles it, and ultimately neither enforces object-level authorization.
5. **Excessive logging:** Multiple tiers write tokens or private contents to logs; observability turns into a data leak source.
6. **Expanded attack surface:** Adding new proxies/sidecars, admin APIs, credentials, or servers without evaluating them as exploitable components.

**Good design** chooses layer count proportional to risk, ensures clear checkpoints, and trims redundant cost. For example, replacing three duplicate permission queries with one authoritative authorization decision at the right point, plus data-layer tenant constraints, can be easier to verify and lower latency. Even so, do not remove a useful control layer merely because it looks functionally overlapping; test attack paths before deciding.

## 10. Review Process: One Layer Fails, What Happens?

An architecture review session can proceed through these steps:

1. **Identify assets and threats:** e.g., customer data, system control privileges, and service secrets; describe unauthorized actions to stop.
2. **Map all access paths:** Users, APIs, workers, admin, integrations, CDNs, data stores, and recovery paths. Mark trust boundaries.
3. **Attach layers to attack paths:** For each layer, describe objective, enforcement point, configured permissions, trusted inputs, and failure state.
4. **Analyze common failures:** Locate shared policies, libraries, credentials, admin paths, and deployment points.
5. **Assume one layer is bypassed:** What still blocks or limits damage? Is the remaining measure genuinely invoked on that path?
6. **Check fail secure:** When the policy service, network, KMS, or audit system fails, do security invariants still hold?
7. **Measure and choose:** Weigh risk reduction against performance, availability, complexity, and operational burden.
8. **Lock in evidence:** Create test requirements, monitoring, and residual risk decisions prior to deployment.

### Evaluation Table for a Specific Architecture

| Layer | What Does It Block/Limit? | Key Dependencies | Failures to Test | Evidence |
|---|---|---|---|---|
| Gateway | Unauthenticated requests, anomalous traffic | Keys/tokens, auth rules, network config | Gateway bypass, bad tokens, rate limit failure | Direct test requests, denial logs |
| API authorization | Valid user lacking permission on object | Identity, PDP, metadata | `UNKNOWN`, revoked rights, IDOR/BOLA | Cross-user/tenant testing |
| Data access | Wrong-tenant or wrong-object access via query | Queries, DB roles/RLS, tenant context | Drop filter clauses, over-privileged service account | DB permission audit and query behavior |
| Storage isolation | Unintended direct or public access | Bucket policies/ACL/IAM, download tokens | Leaked object key, bucket permission change | Verify direct downloads fail under insufficient identity |
| Worker isolation | Privilege abuse after worker compromise | Service account, network, KMS, runtime | Worker attempts out-of-scope reads or policy edits | Real permission tests; controlled compromise simulation |
| Audit & response | Lack of visibility and prolonged impact duration | Log pipeline, alert rules, response rights | Logging outage, ignored alerts, unrevoked keys | Tracing and recovery drills |

The last row is a **detective/responsive** layer, not immediately blocking every unauthorized behavior. During review, distinguish effects across rows and avoid citing "we have monitoring" as direct preventive evidence.

### 10.1. Concrete Verification Scenarios

For a private document reading API, pre-release testing should include:

- Valid token from tenant A requests tenant B's document → returns no data; if API fails, do query/store layers still block?
- Gateway blocking disabled in a controlled test environment → do sensitive endpoints still independently verify required context?
- An internal endpoint called directly → does not skip authorization just because it "only runs in the internal network."
- Worker runs under its own credential and tries reading outside its folder/task → denied by service/store permissions.
- PDP times out or returns incomplete data → no default `ALLOW` path.
- CDN download path or temporary URL expired / revoked → cannot be used to access out-of-scope resources.
- Audit system slow or disconnected → does behavior for mandatory events follow policy and trigger alerts?

Verify **end-to-end security outcomes**, not just individual rule unit tests. For example, an SQL query having `tenant_id` does not prove users lack cross-access if another endpoint returns content by object key.

## 11. ADR Template: Avoiding Useless Configuration Duplication

**Context:** Document API verifies tokens at both the gateway and application. The team proposes adding a third reverse proxy with the same rule list to "increase defense in depth," while the system still risks cross-tenant document reads.

| Item | Content |
|---|---|
| **Asset** | Private documents and metadata of multiple tenants |
| **Risk to mitigate** | Authenticated users reading other tenants' documents; over-privileged internal services |
| **Option A** | Add a third proxy checking tokens with the same current rules |
| **Option B** | Review and enforce object-level authorization in API; tenant constraints at data layer; restrict store and worker permissions |
| **Decision** | Prefer B because it directly addresses the attack path and more independent failure points |
| **Trade-offs** | B requires designing permission context, updating queries, and thorough permission testing; A could hold separate value if auth execution redundancy is needed |
| **Assumptions** | Tenant context originates from a trusted source; all data read paths are inventoried |
| **Evidence** | Cross-tenant BOLA/IDOR tests, direct endpoint calls, worker credential tests, bucket policy and PDP failure tests |
| **Residual risk** | Misconfigurations or shared bugs between API/DB remain possible; require detection and admin permission reviews |
| **Monitoring** | Denied accesses, anomalous download activity, service permissions, storage policy changes |

A good ADR explains **why the second measure complements the first** and **when the first measure fails, what remains protected**. A list stating "WAF, IAM, TLS, and logging enabled" merely enumerates tools; it does not describe a defense-in-depth strategy.

## 12. Scenario Exercise

An HR management platform is undergoing an architectural review. Developers propose:

- Gateway requires a valid JWT.
- HR service re-verifies the JWT with the same key.
- Another reverse proxy verifies the JWT a third time.
- Database uses a service account with permission to read all records.
- API `GET /employees/{id}` reads by `id` without checking the caller's relationship to the profile.
- All logs record only HTTP `200` or `500`, with no authorization decision details.

Analyze:

1. Which attack path do three JWT verifications solve, and which attack paths remain open?
2. Where must functionally different defense layers be placed to stop accessing others' profiles?
3. If the HR service is compromised, how far do current DB permissions and logging limit the damage?
4. If the gateway is bypassed via an internal endpoint, what layer still enforces identity and permissions?
5. Propose at least three test cases proving the second layer **still works when the first layer breaks**.

**Suggested answers:**

- Three JWT verifications can block requests lacking valid tokens on paths traversing all three layers; they do not prove the user is authorized to read a specific HR record.
- You need per-profile authorization checks and business policies; data-scope constraints at the query layer; reduced task-scoped DB permissions considering tenant/department access; auditing of all other read paths.
- Having the service able to read all records makes compromise impact massive. Logs with only HTTP status codes struggle to detect valid users reading out-of-scope records; design proper access events without logging sensitive HR data.
- When the gateway is bypassed, the service still needs to authenticate trusted context and enforce authorization. Relying purely on client-sent identity headers is insufficiently secure.
- Test cases can include a valid user reading an out-of-scope profile; service credential reading tables outside its task; internal endpoint called directly; policy service failing with `UNKNOWN`; changing permissions then checking cache and responses.

## 13. Checklist: Is Defense in Depth Substantive?

- [ ] Assets and attack/access paths to protect—including internal, admin, and backup paths—identified?
- [ ] Does each layer have a specific **prevent, contain, detect, or recover** objective?
- [ ] Is identity authentication distinguished from resource- and action-level authorization?
- [ ] Does each trust boundary have suitable controls without implicitly trusting internal networks or client headers?
- [ ] Are there complementary layers protecting data when an API, worker, or gateway is bypassed?
- [ ] Do layers share policies, keys, accounts, libraries, or configuration paths creating common-mode failures?
- [ ] When dependencies, policies, or a defense layer fail, does the system maintain **secure defaults / fail secure**?
- [ ] Are service, store, and admin permissions restricted by task?
- [ ] Have unnecessary interfaces, APIs, ports, input formats, and permissions been removed to shrink the attack surface?
- [ ] Does the detection layer record useful data, actionable alerts, and avoid exposing sensitive info?
- [ ] Has actual effectiveness been verified by tests that **disable/bypass one layer in a controlled environment**?
- [ ] Are latency, operational, configuration costs, and residual risks documented in architectural decisions?

**Key point to remember:** *Defense in depth* is not duplicating the same configuration in multiple places to inflate "layer count." Start from assets, attack paths, and trust boundaries; pick measures capable of preventing, containing, detecting, or recovering at different points; look for common-mode flaws and verify that **when one layer fails, remaining layers genuinely protect what was committed**.
