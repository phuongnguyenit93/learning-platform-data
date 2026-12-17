# Relative Independence Between Layers

In a system applying **defense in depth**, multiple control layers are arranged so an attacker cannot reach their objective simply by bypassing a single checkpoint. However, having two firewalls, three filters, or multiple security services does not automatically create multiple effective barriers. If layers share the same decision source, the same identity info, the same misconfiguration, or an admin account permitted to alter all of them, **a single flaw can disable multiple layers simultaneously**.

**Relative independence between layers** is a design principle ensuring that one control layer **remains capable of fulfilling its protection objective when another layer fails, is bypassed, or is compromised**, within defined assumptions and trust boundaries. The word *relative* is critical: real systems have shared resources and dependencies, so completely isolated layers cannot be promised. What must be demonstrated is a degree of independence **sufficient to contain critical attack paths and failure modes**.

This is a core topic of secure design: combining **least privilege, secure defaults, trust boundaries, attack surface reduction, and fail-secure error handling** so defense measures do not fail together from a single cause.

## 1. Why Does Defense in Depth Need Layers with Independence?

Suppose a SaaS application stores data for multiple businesses (tenants). The system has:

- A gateway checking login tokens.
- An API checking invoice read permissions.
- A database restricting records by tenant.
- A backup repository with separate access permissions.
- A logging system recording anomalous activities.

These measures sit in different places, yet their degree of independence depends on **how they verify information and enforce decisions**. If the API merely trusts a client-supplied header and the database also takes the tenant from that header, both layers can be bypassed with a single forged value. If one admin account can edit the gateway, modify DB policies, and delete logs, compromising that account can render multiple layers ineffective.

Conversely, if the gateway verifies tokens properly, the API **independently checks permissions on the specific invoice**, the DB **enforces row restrictions** with a least-privilege role, and audits are stored in a separated administrative scope, a flaw at one point can be blocked or detected at another.

There are three main benefits:

1. **Reduces error propagation:** an omitted check does not immediately open access to all data.
2. **Contains impact upon compromise:** an attacker seizing one process or credential does not automatically own every layer.
3. **Preserves detection and recovery:** even when a preventive barrier fails, auditing, monitoring, and protected backups can still aid response.

A defense layer must have a **specific purpose and failure scenario**. Do not add up security devices or products as if all of them prevent the exact same threat.

## 2. What Does "Relative Independence" Mean?

A pair of layers is considered usefully independent when **a cause can break the first layer without simultaneously breaking the second**, at least for an analyzed set of scenarios.

| Dimension | Relatively Independent Example | Tightly Coupled Example |
|---|---|---|
| **Control mechanism** | Gateway validates token; application checks per-resource permissions; DB restricts query privileges. | Both gateway and application call the same "is logged in" check without checking the resource. |
| **Trusted data source** | Application gets tenant from verified auth context; DB additionally restricts roles and access scope. | Both layers use the same unauthenticated tenant header supplied by the client. |
| **Administrative authority** | App deployment account cannot delete security logs or disable backups. | One account can edit policies, modify the app, alter the DB, and erase traces. |
| **Failure domain** | Recovery copies stored with separate permissions and lifecycle, able to recover if primary cluster is deleted. | Backups share the same account, key, and delete permissions as primary data. |
| **Configuration / release flow** | DB policies and application have independent checks, separating rights for sensitive changes. | A single `"disableSecurity=true"` config flag turns off checks across multiple layers. |
| **Observability** | Audit event stream forwarded to an append-only store with separated permissions. | Logs stay only on the app server; whoever compromises the server can wipe them all. |

**Relative independence does not mean sharing nothing at all.** Some shared dependencies are essential and reasonable. For example, layers may share DNS infrastructure or a cloud platform; what matters is **recognizing consequences if that dependency fails or is controlled**, setting an acceptable risk level, and adding barriers for critical cases.

Also distinguish:

- **Different locations:** two controls run on two servers.
- **Different mechanisms:** two controls rely on different principles and inputs.
- **Different admin authority:** compromising one account is insufficient to alter both.
- **Different failure domains:** one infrastructure outage does not stop both simultaneously.
- **Different bypass paths:** a technique bypassing one layer does not easily bypass the other.

Two different servers **do not guarantee** two independent controls if they share the same buggy library, configuration, token, and administrative privileges.

## 3. Preventive, Detective, Responsive, and Recovery Layers Must Complement Each Other

Defense in depth is not merely stacking **preventive** layers along the network path. A secure architecture also has functions to detect, contain, and recover after a layer is bypassed.

| Layer Group | Purpose | Example | Independence Requirement |
|---|---|---|---|
| **Preventive** | Block unauthorized behavior before impacting data. | Resource authorization, admin MFA, DB constraints, network policies. | Must not rely solely on the same condition or client-controlled data. |
| **Detective** | Identify anomalous behavior or ongoing violations. | Auditing, unusual login detection, policy change alerts, transaction reconciliation. | An attacker compromising the app cannot easily delete or alter evidence. |
| **Responsive** | Isolate incidents and reduce impact. | Credential revocation, session locking, egress blocking, workload isolation. | Response path remains usable when the primary component is compromised or failing. |
| **Recovery** | Restore trusted data and functionality. | Controlled immutable backups, baseline configs, key and account recovery. | Not destroyed together by the credential or infrastructure fault that broke the primary system. |

For example, a system with a WAF and API authentication but **no independent audit or restorable backup** still has major gaps upon application compromise. Conversely, having backups alone cannot replace access control: backups aid restoration, but do not prevent unauthorized data reads.

Defense layers should be selected around **concrete attack paths**, not just out of a desire for many layers.

## 4. Identifying Shared Dependencies That Weaken Independence

### 4.1. Shared Dependency on Identity and Authorization

Suppose the gateway authenticates tokens and the API checks roles using the same token, yet the application trusts an inadequately verified role claim. A forged token or flawed signature check configuration can cause both layers to fail.

A better design separates duties: authenticate identity at the appropriate boundary, **check actions on specific resources in the application**, and restrict credentials given to DBs or workers. If both layers consume data from the same source, examine how that source is authenticated, its lifetime, and revocation handling.

### 4.2. Shared Dependency on Configuration and Deployment Flows

Layers may run in different places yet be generated from the same misconfigured file. For example, a debug flag simultaneously disables API authentication, skips worker permission checks, and opens object storage.

Use **secure defaults**, startup configuration validation, policy-as-code, permission review workflows, deployment environment change controls, and independent tests at enforcement points. Separate privileges for modifying broad-impact configurations.

### 4.3. Shared Dependency on Administrative Privileges or Secrets

A CI/CD credential allowed to deploy apps, edit network policies, read secrets, disable audits, and delete backups is a **common point of failure**. An attacker need not bypass each layer if compromising that one account suffices.

Apply least privilege, per-workload identities, administrative permission separation, and independent recoverability. Do not reuse long-lived access keys across multiple tiers; periodically audit indirect privilege paths and inherited role rights.

### 4.4. Shared Dependency on Infrastructure Components

Multiple instances behind a load balancer improve server fault tolerance yet may all depend on a single key vault, cloud region, DNS service, or identity system. If all must call the same auth service before serving sensitive actions, an outage in that service impacts multiple layers.

Distinguish two questions: **does the defense still protect when the dependency fails?** and **can the function still serve traffic?** Failing securely may require pausing sensitive operations while improving availability through designed and tested redundancy.

### 4.5. Shared Dependency on Input Validation Assumptions

A WAF and an API filter blocking dangerous strings using the same regular expression can be bypassed by a data representation neither understands. If the front and back layers parse URLs, Unicode, encodings, or HTTP framing inconsistently, attackers can exploit discrepancies to bypass controls.

Prioritize **context-aware validation right where data is used**, parameterized queries, schema constraints, and context-aware output encoding; a WAF is a supporting layer, not a replacement for application protections. Evaluate data normalization pipelines and test equivalent input forms at each boundary.

## 5. End-to-End Example: Multi-Tenant SaaS Invoice Access

Suppose a tenant A user views invoices via an API. A **Broken Object Level Authorization (BOLA/IDOR)** bug could allow modifying the ID parameter to access tenant B's invoice.

### 5.1. Defense-in-Depth Architecture

~~~mermaid
flowchart LR
    C["User"] -->|"HTTPS"| G["Gateway: Authentication and Load Limiting"]
    G --> A["API: Per-Invoice Authorization"]
    A --> D[("DB: Scoped Roles and RLS If Appropriate")]
    A --> L["Audit: Access Events"]
    L --> S[("Permission-Separated Log Store")]
    D --> B[("Backups with Separate Restore Permissions")]
~~~

Each layer has a distinct function:

1. **Gateway** verifies credential validity, limits load, and rejects excessive requests. It cannot infer from user login alone that every invoice is readable.
2. **API** determines identity and tenant from verified context, checks permissions **on the exact requested invoice**, and returns only allowed fields.
3. **DB** uses least-privilege accounts, parameterized queries, and can use **row-level security (RLS)** to restrict row access. DB rules serve as an extra enforcement point when properly configured and tested.
4. **Audit** records notable view or export events to a protected store so someone compromising the API cannot easily erase traces.
5. **Backups** have separate permissions and lifecycles to support restoring data if the primary DB is tampered with or deleted.

### 5.2. A Valid Request and an Attack Request

- User A requests invoice **A-123** in tenant A. Gateway validates the token; API checks permissions for record A-123; DB returns data within tenant A.
- User A changes the ID to **B-901** in tenant B. Gateway may still validly authenticate A, yet **the API must deny access due to lacking permission on B-901**. If the API misses this check, properly enforced RLS can still block cross-tenant querying.
- If an attacker achieves code execution on the API or obtains DB admin credentials, RLS cannot be assumed to protect everything. Credential scope, ability to alter configurations, and auditing in another trust domain determine damage containment.

Pseudocode-level flow description:

~~~text
GET /invoices/{invoiceId}

1. Gateway validates token properly and builds verified context.
2. API gets userId/tenantId from trusted context, not arbitrary headers.
3. API checks "invoice.read" permission on specific invoiceId.
4. If DENY or unable to verify permission: do not return invoice.
5. Query DB using read-only credential within valid scope.
6. DB enforces tenant constraints or RLS if present.
7. API returns only allowed fields; writes required audit log.
~~~

Distinguish **one buggy layer** from **a fully compromised component**. RLS can constrain SQL queries missing a tenant clause if the application sets the right tenant context and the role lacks RLS-bypass privileges. Yet if the application can arbitrarily set any tenant context or uses a privileged DB role, an app bug or compromise can defeat RLS assumptions. Thus, explicitly define **what the DB layer trusts from the application**.

### 5.3. Failure Matrix and Remaining Effective Layers

| Failure or Attack Path | Layer Potentially Bypassed | Layer Still Mitigating Impact | Dependencies / Limits to Verify |
|---|---|---|---|
| Invalid token | Unauthenticated request | Gateway verifies signature/audience/expiry; API denies untrusted identity. | Whether API trusts spoofed headers; whether key rotation and token checks share misconfiguration. |
| API forgets invoice permission check | API control | RLS or tenant-scoped DB query, restricted read permissions, anomaly access audits. | Where DB gets tenant; whether role has `BYPASSRLS` or owner rights skipping policies. |
| DB read credential leaked | API controls bypassed | DB permission scope, network policies, access monitoring, credential revocation. | Whether credential reads all tenants; whether DB connection paths are isolated. |
| App compromised and local logs wiped | Local host log source | Audits shipped off-host with separate permissions and durable write mechanism. | Whether compromised account can edit/delete log store or stop collection pipeline. |
| Primary DB deleted or hit by ransomware | Primary data integrity/availability | Protected recovery copies, recovery drills, integrity checks. | Whether backups share delete permissions or encryption keys with compromised source. |

**What to avoid:** treating proper gateway authentication as sufficient to protect resource permissions. "Logged in" and "allowed to read a specific invoice" are two distinct decisions; placing them at different enforcement points contains errors in one layer.

## 6. Evaluating Relative Independence with Common-Cause Models

**Common-mode failure** occurs when multiple layers fail due to one factor. Examples:

- A buggy token-verification library update is deployed to both gateway and API.
- One cloud admin account can disable the WAF, turn off auditing, and delete backups.
- One misconfigured tenant setting is copied to both worker and API.
- A shared DNS or KMS service fails, halting every dependent layer simultaneously.
- A vulnerability in an HTTP parsing pipeline is reused across multiple tiers.

To evaluate, ask: **If layer 1 fails in manner X, can layer 2 still block the attack objective?** Then substitute X with **admin compromise, misconfiguration, forged token, unusual input data, network fault, overload, or infrastructure zone loss**.

### 6.1. Understanding Conditional Risk Instead of Arbitrary Probability Multiplication

If A denotes "first layer bypassed" and B denotes "second layer bypassed," the probability both are bypassed together is expressed as:

\[
P(A \cap B)=P(A)\times P(B\mid A)
\]

Only when there is justification for **statistical independence** can \(P(B\mid A)\) be replaced by \(P(B)\). In application security, two layers often share code, policies, data, credentials, or operators; hence multiplying independent probabilities typically **underestimates risk**.

Purely hypothetical illustration: if one layer is bypassed with 10% probability, and once bypassed the second layer is bypassed with 60% probability due to shared config, the combined probability is **6%**, not **1%** as under a 10%-independent assumption. Numbers only illustrate the idea—**not empirical data** or a scoring method for unverified systems.

In practice, prioritize **attack paths and technical evidence** before attempting probability estimates.

### 6.2. Modeling with an Attack Tree

~~~mermaid
flowchart TD
    Goal["Unauthorized read of tenant B invoice"]
    Goal --> Path1["Access path via application"]
    Goal --> Path2["Direct DB access path when credential leaks"]
    Path1 --> And["AND: controls on this path fail together"]
    And --> C1["Gateway fails to block request"]
    And --> C2["API fails to deny invoice permission"]
    And --> C3["DB fails to restrict tenant B data"]
    Root["Common cause: admin credential or wrong tenant context"] -.-> C1
    Root -.-> C2
    Root -.-> C3
~~~

The diagram above is a reminder for designers to review layers; **it does not mean every attack path must defeat three layers in sequence**. A leaked DB credential can bypass the gateway and API altogether. Therefore, architecture diagrams must be checked alongside lists of **direct access paths, admin paths, background jobs, and external integrations**.

## 7. Deliberately Building Relative Independence

### 7.1. Separate Enforcement Points and Responsibilities

Place per-resource checks in the application, least-privilege policies in the DB, and storage authorization in the storage service. Each layer needs clear objectives and denial conditions. Never copy-paste the same check function and invoke it in multiple places as if creating two independent controls.

### 7.2. Reduce Shared Privileges and Administrative Boundaries

Use separate roles, service accounts, secrets, and deploy permissions per function. A person or process allowed to edit application code must not automatically hold rights to alter DB policies, edit audit configs, or delete backups. For special privileges, apply strong authentication, change controls, short lifetimes, and verifiable audit trails.

### 7.3. Technical Diversity Where Useful

Diversity does not always increase safety; using different technologies also raises operational costs and misconfiguration risks. Choose **purposeful differentiation**: token signature verification, resource authorization, DB constraints, network policies, and data reconciliation address different failure modes. More important than product names is whether **assumptions and bypass paths** differ.

### 7.4. Separately Protect Detection and Recovery Layers

Ship audits to a store with restricted write rights and limited edit/delete access; monitor policy changes independently of the actor making changes. Backups must be protected against the same delete/edit events that destroy primary data, backed by retention policies, keys, and tested recovery capabilities.

Even "immutable backups" must be evaluated against the real design: if an administrator in the same control domain can shorten retention, disable lock mechanisms, or destroy decryption keys, independence may fall short of recovery requirements.

### 7.5. Maintain Fail Secure When One Layer Is Unavailable

When lacking a reliable authorization decision, the API should not default to ALLOW just because the DB has RLS policies. Failure of one layer does not authorize another layer to skip checks. For functions needing availability, design pre-evaluated degraded modes for public data or low-risk tasks, alongside redundancy, timeouts, and bounded retries.

## 8. Verifying Independence with Targeted Testing

Testing relative independence differs from testing each component working normally. You must **intentionally disable one layer** in a controlled test environment and verify that remaining layers still meet the protection objective.

| Scenario | Simulated Fault | Expected Outcome |
|---|---|---|
| Tenant condition omitted in an API query | Application-layer query bug | DB or appropriate policy still returns no data from other tenants. |
| Gateway lets a logged-in user's request through | Proves identity, not resource permission | API still denies invoices outside allowed scope. |
| Missing/bad-signature token or forged tenant header | Untrusted identity or scope info | Tiers do not accept headers as permissions; no data leaks. |
| Instance stopped or policy service times out | Control dependency unavailable | Sensitive actions fail securely; remaining services behave and notify as defined. |
| Simulated export worker credential leak | Attacker holds one workload's permissions | Cannot use that credential to administer DB, delete audits, or read out-of-scope data. |
| Logs deleted on app host | Local logging layer compromised | Critical evidence already shipped to readable audit store. |
| Primary DB deleted/corrupted | Integrity or availability loss | Restored from independent copy with verified permissions and contents. |
| Widespread deployment misconfiguration | Multiple layers receive invalid config | Independent checks detect flaws, limit impact, and do not default open. |

A good test specifies **which security constraint is verified**, how the fault is induced, and observed evidence (API results, DB queries, audits, effective permissions, backup state). Also run **direct-path tests**: connect to the DB with leaked credentials; invoke workers via queues; access object storage bypassing the application.

Do not assess "independence" merely because a second layer's config is enabled. Prove it is genuinely **enforced** when the first layer is bypassed.

## 9. Checklist for Evaluating Architectural Decisions

Before approving a defense-in-depth architecture, designers can ask:

1. **Assets and protection goals:** which data and operations need confidentiality, integrity, and availability? What does an attacker want to do?
2. **Layers with concrete effects:** at each trust boundary, which measure enforces permissions, which detects, and which recovers?
3. **Shared assumptions:** which headers, tokens, libraries, configs, rules, or identities do layers trust together? Who controls that data?
4. **Administrative privilege domains:** compromising one account, pipeline, or secret can modify, disable, or erase evidence of how many layers?
5. **Bypass paths:** are there internal APIs, direct DB connections, background jobs, file-download URLs, or admin paths bypassing expected layers?
6. **Common-cause failures:** losing the policy service, KMS, DNS, cloud region, or a misconfiguration affects which layers simultaneously?
7. **Fail secure and availability:** which layers must deny when checks lack results; which functions can safely continue; what is the recovery plan?
8. **Verification evidence:** have layers been disabled individually, faults simulated, and direct paths tested? Are independent audits and real restore tests in place?
9. **Residual risks:** which shared dependencies remain, why are they accepted, who owns them, and when are they reviewed?

Decisions can be recorded using a concise template:

~~~text
Primary control: API checks read invoice permission per resource.
Complementary layer: DB RLS + read-only role scoped appropriately.
Attack path: API omits tenant condition in query.
Conditions for DB layer effectiveness:
  - Server establishes session/tenant context reliably;
  - Credential lacks bypass RLS privileges;
  - RLS policies tested per tenant.
Remaining shared dependencies:
  - API sets tenant context for DB;
  - Deployment pipeline can affect both application and DB policies.
Verification:
  - Test API missing tenant filter;
  - Test direct SQL access with runtime role;
  - Test leaked credential and admin rights to alter policies.
Decision:
  - Accept/reject residual risk per authority;
  - Assign owner and review date.
~~~

## 10. Common Misconceptions

**"Having many security products means good defense in depth."** Quantity does not measure independence. Multiple products configured identically and managed by the same credential can fail together.

**"Putting two layers on two servers is enough."** Servers can still share buggy software, key vaults, DNS, control plane, policies, and admin accounts. Examine trust domains and common causes.

**"Two layers checking the same token equal two independent layers."** If both accept a forged token under the same flawed rule, there is no extra barrier. Resource permissions, data constraints, and role limits provide more practical complementarity.

**"RLS surely protects if the API is compromised."** This depends on the ability to alter tenant context, DB role types, and policy-bypass rights. RLS is particularly effective against missing query filters, not an absolute barrier against all forms of app compromise.

**"Backups are an independent layer because they sit in another folder."** If the same compromised account can delete primary data and backups, that is a single failure domain. Protect lifecycle, permissions, and recoverability.

**"Fail secure means shutting down the whole system when one layer fails."** Prevent operations whose safety cannot be guaranteed, while separated and verified public or low-risk functions can stay running.

## 11. Reasoning Exercises

**Scenario A — Shared decision source:** Gateway and API both read the admin role from a header added by a reverse proxy. A proxy misconfiguration allows clients to pass this header externally. Identify which layers are impacted together, where headers must be checked, and how to reduce trust in unauthenticated input.

**Scenario B — Recovery path:** Production data and backups reside in two different buckets, yet one service account has delete rights on both. When that account leaks, are the layers independent? Propose changes to permission scope, retention, and recovery testing.

**Scenario C — DB RLS:** API checks permissions on invoice ID; DB isolates tenants with RLS receiving tenant context from API. If the API forgets the tenant filter in SQL, what does RLS achieve? If the API is compromised and sets tenant context to tenant B, what residual risk remains?

**Scenario D — Common-cause failure:** A system runs three WAF clusters, yet pushes the same buggy rule causing all three to block legitimate customers. Does increasing WAF count solve this? How should rollout, testing, and rollback capability be improved?

**Scenario E — Independent detection:** Application writes audits to a local file; administrators on the same host can delete files. Identify which defense layers remain useful after host compromise and how to design an audit sink with independent permissions.

**Conclusion:** Effective defense in depth requires **complementary layers resilient when another layer fails**, evaluated by specific attack paths, assumptions, admin privileges, and failure domains. Independence is always relative; therefore, proactively hunt for common-cause failures, limit privileges, separate enforcement points, and protect detection/recovery layers. An architecture's value lies in **proving** via testing that a single flaw cannot easily turn into a data breach or loss of recoverability.
