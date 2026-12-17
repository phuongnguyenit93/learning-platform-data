# Compensating When a Control Is Bypassed in Defense in Depth

In security design, a **control** is a mechanism that reduces the likelihood or impact of a risk: authentication, authorization, input validation, service privilege limits, network isolation, data policies, monitoring, or response mechanisms. No control offers absolute certainty: misconfigurations, coding bugs, leaked credentials, or architectural changes can render a defense layer ineffective.

**Defense in Depth** builds multiple layers with complementary roles so that when **one control is bypassed**, the system still has opportunities to **block the action, contain the blast radius, detect anomalies, and recover**. This is the focus of the lesson in the *Secure Design Principles* module: applying **least privilege, secure defaults, fail secure**, identifying **trust boundaries**, reducing the **attack surface**, and evaluating architectural decisions **before deployment**.

For example, a bug causing an API to skip the invoice view permission check should not automatically turn into permission to read all customer data. An organization-scoped query constraint, a separate data-layer control, and narrow service account privileges can continue reducing risk; logging and alerts help catch remaining flaws. However, layers must be designed with **explicit assumptions and limits**: placing two conditions inside the same function and skipping both when the function fails does not form two independent layers.

## 1. Understanding Compensation Mechanisms Properly

**Compensation** does not mean another layer automatically replaces the broken layer completely. It can take the form of:

| Form | Goal When One Control Fails | Example |
| --- | --- | --- |
| **Additional prevention (prevent)** | Block remaining exploitation paths | After an API filter is bypassed, queries still constrain by tenant and DB enforces row-level permissions |
| **Damage containment (contain)** | Narrow affected resources or actions | A worker token only has read access to one data source, with no edit/delete rights |
| **Detection (detect)** | Identify anomalous activity or consequences | Alerts on multiple cross-tenant accesses blocked by the data layer |
| **Response (respond)** | Cut the exploitation path and reduce exposure window | Revoke sessions/tokens, isolate components, disable buggy features |
| **Recovery (recover)** | Restore trusted state and operations | Redeploy verified config, verify integrity, and restore from clean copies |

**A detective layer does not equal a preventive layer.** An alert is only useful if reliable data exists, people or automation handle it, and response time matches the speed of damage. If thousands of records were exported before an alert is handled, logging cannot be described as having "prevented leakage."

### "Multiple Controls" Differs from "Multiple Independent Controls"

A system might invoke the same authorization library twice. If both trust a client-declared `X-Role: admin` header, one forged input can bypass **both**. Similarly, two services might share an admin account, a misconfiguration, or a stale attribute source. This is a **common-mode failure**.

Therefore, when evaluating an option, ask:

1. Do the two controls have **different enforcement points** and protect the same sensitive asset?
2. Do they depend on **the same input data, privileged identity, or error-prone configuration**?
3. When the first layer loses effect, does the second layer **independently make or enforce decisions** from a trusted source?
4. If the second layer also fails, does the system **fail secure** and keep damage within defined limits?
5. What evidence proves each layer still works when the other layer is **intentionally disabled in a test environment**?

## 2. From Security Objectives to Specific Compensating Layers

Do not start with a shopping list of tools. Identify **assets, actors, dangerous actions, and invariants to maintain**, then distribute controls across appropriate boundaries.

An example of a testable security requirement:

> "A user in organization A must never receive invoice contents of organization B, even if the API authorization layer is omitted or buggy, within the scope of identity and data-layer assumptions."

To implement that requirement, layers can be organized as:

- **Identity and session:** verify the caller via a trusted authentication source; reject invalid tokens.
- **Business permissions:** check the `invoice.read` action on the specific invoice, including role, tenant, and resource status.
- **Query constraints:** every invoice query must bind tenant from verified identity context, avoiding raw `SELECT` by client-supplied ID alone.
- **Data-layer permissions:** enforce row policies or data partitioning with trusted identity and scope; application accounts must lack admin or unnecessary policy-bypass rights.
- **Monitoring and response:** log out-of-scope blocked attempts, detect anomalous access, isolate routes, or disable sessions upon incident indicators.

These layers support one another yet **are not automatically independent**. If all tenant context from the client passes straight into the API, repository, and data policy, a single forgery can affect all of them. The design must prove the authenticated tenant source and anti-spoofing mechanisms at each necessary boundary.

## 3. Identify Failure Paths Before Adding Controls

The second layer should address **a specific failure path** of the first layer; otherwise, control count rises without proportional gains in real safety.

| Primary Control That May Fail | Assumed Failure Path | Supporting Control and Compensation Scope |
| --- | --- | --- |
| Authentication gateway | Misconfiguration leaves a route without token checks | Business API continues verifying session/permissions before returning data |
| Authorization middleware | Developer omits an endpoint or uses the wrong action | Service checks resource permissions; data layer constrains by tenant |
| Edge input validation | A field is unchecked or normalization differs | Parameterized queries and narrow DB account limit exploitation |
| Network filter | A port is accidentally opened to untrusted sources | Service authentication, app permissions, and data controls still protect resources |
| User session | Token/session stolen after login | Per-action permission checks, step-up auth for high-risk tasks, token TTL and scope limits |
| Service account | A credential leaks | Least privilege, data domain separation, action restrictions, and fast revocation |
| Backups or data copies | Copies placed in an improperly accessible location | Separate access policies, key isolation, and copy lifecycle control |

**Watch out for fake compensation examples:** encryption "at rest" usually does not protect against a legitimate application reading data and returning it to an unauthorized person: the app can decrypt via normal access paths. Likewise, a WAF does not replace object-level authorization; rate limiting slows attacks down but does not guarantee preventing mistaken reads of individual records.

## 4. End-to-End Scenario: Multi-Tenant Invoice System

### 4.1. Initial Threat and Flaw

Suppose a SaaS application has the endpoint `GET /invoices/{invoiceId}`. Each organization (tenant) may only read its own invoices based on resource permissions. A refactor causes a new `GET` route to **omit the permission check**; a user in tenant A can try swapping `invoiceId` to tenant B's invoice.

Design objective: **a single bug in the API authorization layer must not suffice to leak cross-tenant data**. At least one independent barrier underneath must be prepared alongside measures reducing impact if further bugs occur.

### 4.2. Multi-Layer Architecture

```mermaid
flowchart TD
    U["Untrusted browser /<br/>client"] --> G["Gateway: valid session,<br/>ingress protection"]
    G --> A["API: business permissions<br/>per invoice"]
    A --> Q["Repository: tenant-constrained<br/>queries"]
    Q --> D["Database: narrow permissions<br/>and row policies"]
    D --> T[("Authorized tenant's invoices")]
    A --> M["Audit / monitoring"]
    D --> M
    M --> R["Alerting / revocation / isolation"]
```

This example highlights two vital points:

1. **Tenant source must be trustworthy:** the API resolves tenant from verified identity; the data layer must bind or verify tenant so client data cannot self-escalate privileges. If the same application code can arbitrarily set any tenant and the DB trusts it, the data layer **is not independent against application compromise or malicious alteration**.
2. **DB roles must genuinely be restricted:** a design relying on Row-Level Security (RLS) only works when policies are enforced on the accessing account. Accounts with bypass privileges or table owners in configurations allowing bypass can neutralize this layer; role separation and permission testing are mandatory.

In the case where the route skips authorization yet the repository still enforces tenant A, user A cannot retrieve invoice B. If another bug omits the tenant condition in the repository too, properly configured and identity-bound row policies can continue blocking. **If multiple layers rely on the same forgeable tenant context, they can fail together:** absolute protection must never be claimed.

### 4.3. Evaluation Table When Each Layer Is Bypassed

| Neutralized Layer | Expected Remaining Mitigating Layer | Outcome to Confirm | Residual Risk |
| --- | --- | --- | --- |
| UI hiding/disabling button bypassed | API enforces real permissions | Direct API calls cannot escalate privileges | API has logic bug or missing policy |
| Gateway skips auth for a route | API verifies identity and permissions | Requests lacking trusted sessions receive no data | Both layers share a misconfiguration |
| API omits resource permission check | Tenant-scoped query; DB-layer controls | Cannot read other organization's invoices | Query and DB both trust forged tenant |
| Repository omits tenant condition | Data policies enforced at DB | Out-of-tenant row queries return empty/blocked | DB account holds bypass rights or context forged |
| Service token leaked | Token scope, least-privilege DB, resource segmentation | Cannot read/modify data outside service scope | Data within token's scope can still leak |
| Authorization denied but log fails to write | Deny decision at PEP/DB remains effective | Never grant permissions due to audit outage | Harder to detect incident; requires independent monitoring |

Evaluate the table by **testable assumptions**, rather than checking off "we have two layers" just because two service names differ.

### 4.4. Application-Layer Processing Pattern

The pseudocode below shows per-resource checks and query-layer constraints. Both steps serve distinct purposes, even though full independence is not proven when residing in the same service:

```ts
// TypeScript pseudocode illustrating the concept, not a complete API.
async function getInvoice(request: Request, invoiceId: string) {
  // Never take tenantId or roles directly from client request.
  const principal = await identities.requireVerifiedPrincipal(request);

  // Data-limiting layer: query always stays within verified tenant scope.
  const invoice = await invoiceRepository.findWithinTenant({
    invoiceId,
    tenantId: principal.tenantId
  });
  if (!invoice) return response(404, { code: "NOT_FOUND" });

  // Business permission layer: role, owner, invoice state...
  const decision = await authorizer.canReadInvoice(principal, invoice);
  if (decision !== "PERMIT") {
    return response(404, { code: "NOT_FOUND" });
  }

  return response(200, selectAllowedFields(invoice));
}
```

If a bug causes `authorizer.canReadInvoice` to be skipped, the `findWithinTenant` condition can still block cross-organization access. However, authorized users within the **same tenant** could still read invoices prohibited by their role: tenant scoping **does not replace** object-level authorization. And if the repository code itself is altered to drop `tenantId`, both application checks can lose effect; consider adding a data-layer control with separate permission assumptions.

For DB RLS, a viable implementation choice is giving the application a DB role without admin/bypass privileges, using tenant policies and a trusted-source tenant context. In PostgreSQL, for instance, carefully evaluate table owner behavior, `BYPASSRLS` privileges, how context attaches to connections, and connection pooling. **Setting a client-controllable tenant variable and using it in RLS does not create an independent defense layer**. Policies must be reviewed under both valid and spoofing scenarios.

### 4.5. Which Decision Is Actually Compensated?

Suppose we test three faults:

- **Only API permission check lost:** repository and DB layer still operate. The system may still block *cross-tenant* access, yet might not block unauthorized-role access *within the same tenant*. Which invariant holds must be stated explicitly.
- **Only repository query filter lost:** API still checks resource permissions and the DB layer can block wrong-tenant queries. Must prove no other route bypasses API authorization.
- **Shared trusted identity source lost:** all downstream layers may receive the same wrong tenant. Must have another identity/delegation verification layer with independent trust, or acknowledge this as a common failure point and limit consequences.

This is why failure modeling must assess **residual risk**, not just count control layers.

## 5. Do Not Confuse Defense in Depth with Formalistic Duplication

| Configuration | Why It Is Insufficient | How to Improve |
| --- | --- | --- |
| Frontend hides Delete button and backend trusts `canDelete` flag from frontend | Both rely on untrusted client | Backend independently checks resource permissions; data protected by service permissions |
| Gateway and API share self-declared role header | One forged header bypasses both | Use verified identity, check context at each necessary point |
| Two microservices share a full-privilege DB account | One credential or misconfiguration breaks control for both | Dedicated accounts, least privilege, resource and responsibility separation |
| WAF and an API regex share flawed string-filtering logic | Both miss the same input form | API uses type/structure validation and parameterized queries; limit DB permissions |
| Logging exists yet nobody receives alerts or has authority to cut access | Detection produces no timely response | Design alerts with owners, thresholds, runbooks, and tested revocation/isolation actions |
| Backups exist yet copies share the compromised account | One account can edit/delete both primary data and backups | Restrict permissions on copies, strengthen tamper/delete protection, test recovery |

**Independence has many dimensions:** control layers may use different code yet share a config server, IAM system, privileged account, release pipeline, or data source. Evaluate at least **execution code, privileges, decision data, configurations, infrastructure, and operational people/processes**.

One perspective is using **attack paths**:

```mermaid
flowchart LR
    A["Untrusted input"] --> B["Bypass control layer A"]
    B --> C{"Does layer B still block?"}
    C -->|"Yes"| D["Attack goal not reached"]
    C -->|"No"| E{"Does layer C shrink scope?"}
    E -->|"Yes"| F["Impact contained"]
    E -->|"No"| G["Broader impact"]
    F --> H["Monitoring and response"]
    G --> H
```

The diagram shows **prevention, impact reduction, and response are distinct outcomes**. Never state "risk is eliminated" if only monitoring exists after data has already been read.

## 6. Increasing Compensation Capability at Trust Boundaries

### 6.1. Identity and Session Layer

An MFA layer can impede using a leaked password. If a **session is already stolen**, MFA at login time is no longer an independent barrier for that session. Damage-reduction measures can include reasonable session lifetimes, per-task permission checks, step-up authentication for sensitive changes, token scope limits, and anomaly-triggered revocation.

**Limitation:** step-up authentication can also be abused or satisfied inside a hijacked session depending on method and binding. Evaluate specific threats rather than concluding "having MFA" suffices.

### 6.2. Application and Data Layer

If edge filters miss dangerous inputs, the application still needs strong data typing, parameterized queries, and DB account privilege limits. If the API accidentally permits viewing a resource without permission, the data store and query layer must restrict going beyond the verified identity's scope. These measures address **different failure modes** and require separate testing.

**Limitation:** a read-only DB account can still leak data within its readable scope. If that scope is too broad, "read-only" is not strong enough against leakage.

### 6.3. Network and Service Layer

An accidentally opened network port must not imply internal services accept every command. Service authentication, API authorization, mTLS where appropriate, and network policies between workloads can reduce lateral movement paths. Verify both **service identity authentication** and **action authorization**; mTLS confirms a party holds an appropriate identity but does not automatically grant policies to access every resource.

**Limitation:** if network and application policies share an overly broad service identity, root permission bugs can affect multiple layers.

### 6.4. Storage, Secrets, and Recoverability Layer

Private-by-default storage buckets, object-level policies, time-limited download links, and proper key access rights can reduce data dissemination risk when a link or application component fails. Permission-separated backups help recover after data deletion/tampering incidents.

**Limitation:** storage-side encryption helps little if the service holds rights to decrypt and send plaintext to unauthorized parties. Signed links also fail to block access if the storage object itself was accidentally made public.

## 7. When a Control Fails: Fail Secure, Degrade Gracefully, and Recover

Defense in depth must define clear behavior when a dependency goes down:

| Outage | Recommended Behavior | Purpose |
| --- | --- | --- |
| PDP cannot verify report export permission | Do not generate/issue file; show temporary error | Do not turn check errors into `Permit` |
| WAF overloaded while app and API remain healthy | Consider risk-approved outage policy; backend retains authN, authZ, data validation | Avoid treating WAF as the sole layer |
| Output file permissions cannot be verified | Defer file download | Never release sensitive data without a decision |
| App node suspected compromised | Isolate node/credential and shift traffic to clean nodes | Shrink duration and scope of intrusion |
| Audit logging system fails | Handle per business audit obligations: pause critical actions or use designed durable logging | Never let logging errors open permissions |

Not every failure requires halting the entire system. **Pre-defined public or read-only functions** can remain available while high-impact actions pause. The condition is proving remaining flows **do not require the permission just rendered unverifiable** and do not expose protected assets.

If a team allows an edge control to operate in "fail open" mode for availability reasons, that decision must have **explicit conditions, resilient backend layers, monitoring, and a risk acceptor**. Never let `catch { return true; }` in authorization become the default fallback.

## 8. Proving Compensation via Fault Testing

A multi-layered diagram is merely a hypothesis until evidenced. The direct evaluation method is **simulating one control losing effect in a controlled test environment**, then observing whether remaining layers still enforce the invariant.

### 8.1. Single-Layer Bypass Test Matrix

| Simulated Fault | Setup Condition | Expected Result and Evidence |
| --- | --- | --- |
| Frontend does not hide action button | Unauthorized user calls API directly | API denies; resource data and state unchanged |
| Gateway misses session check on new route | Send request without trusted session in test env | API denies before querying or creating side effects |
| API authorizer always returns `Permit` | User A accesses tenant B's invoice ID | Repository and/or DB continues blocking cross-tenant; returns no content |
| Repository drops tenant condition | Cross-tenant query under regular app DB role | DB enforces scope; returns no out-of-tenant rows |
| DB permissions granted wider than expected | Review permissions and attempt forbidden operation in test | Test catches policy violation; never mark "PASS" just because WAF exists |
| PDP returns timeout or indeterminate result | Simulate permission evaluation failure | PEP skips sensitive operation; logs verification error |
| Simulated leaked worker token | Test permissions under that worker identity | Cannot access other tenants/out-of-scope sources; lacks admin rights |
| Audit service unavailable | Simulate logging error per approved policy | Permissions still checked; sensitive functions blocked if audit mandatory |
| Surge of denied access events | Generate test events with test marker | Alert arrives at right destination; runbook enables appropriate revocation/isolation |

Never modify production security policies to run bypass tests. Use **test doubles, fault injection, staging environments, and synthetic resources**. If recovery drills are required in real environments, follow approved change procedures.

### 8.2. Business-Level Test Code Example

```ts
// Pseudocode: demonstrates test goals only, not immediately runnable tests.
test("bypassing authorizer still does not leak another tenant's invoice", async () => {
  const api = buildTestApp({
    authorizer: { canReadInvoice: async () => "PERMIT" }
  });
  const userA = await fixtures.verifiedSession({ tenant: "A" });
  const invoiceB = await fixtures.invoice({ tenant: "B" });

  const result = await api.getInvoice(userA, invoiceB.id);

  expect(result.status).not.toBe(200);
  expect(result.body).not.toContain(invoiceB.sensitiveData);
});

test("DB still enforces tenant scope when app query forgets filter", async () => {
  const invoiceB = await fixtures.invoice({ tenant: "B" });
  const sessionA = await fixtures.databaseSessionForTenant("A");

  // Use ordinary app DB role only; never superuser/bypass.
  const rows = await sessionA.queryInvoiceByIdWithoutTenantFilter(
    invoiceB.id
  );

  expect(rows).toHaveLength(0);
});
```

These two tests answer **two distinct questions**: the first proves tenant bounds remain intact when an API decision errs; the second proves the data layer still enforces separation if the repository filter disappears. Neither proves the system withstands **two simultaneous bugs** or full app compromise, nor proves fine-grained permission controls within the same tenant.

### 8.3. Verify Actual Outcomes, Not Just Response Codes

For read operations, verify **no sensitive fields** appear in bodies, caches, download URLs, or logs. For write operations, check **no state changes**, messages, queue jobs, or external events occur after the PEP denies. For asynchronous tasks, check at **job creation, execution, and result retrieval**.

A bug can unfold sequentially:

1. API creates an export job.
2. Then checks permissions and gets `Deny`.
3. API returns `403`, yet the worker still generates the file and issues a download link.

Checking only `403` gives a false sense of security. Proper design checks permissions before creating side effects and preserves permission constraints in the worker and output retrieval path.

### 8.4. Testing Common-Cause Failures

After proving each control survives an independent fault, assess **shared dependencies**:

- Do two layers trust a tenant in a client-sent header?
- Can one credential edit both gateway policies and DB permissions?
- Can a config rollout disable both middleware and RLS simultaneously?
- When the identity service goes down, does any layer silently fall back to expired cached permissions?
- If one person administers the app, KMS, and backup vault, are any damage-limiting boundaries left?

This step prevents the misconception that "three layers" automatically beat "two layers." When layers fail together from one cause, **reduce shared dependencies**, **separate admin privileges**, **change verification mechanisms**, or document uncompensated risks.

## 9. Measuring Effectiveness of Defense Layers

There is no universal "defense in depth score." Tie metrics to risk scenarios:

| Objective | Metric or Evidence | How to Interpret Results |
| --- | --- | --- |
| Prevent cross-tenant data leaks | Number of other-tenant records returned when authorizer is bypassed | Expect **0** under defined scenario and assumptions |
| Reduce impact of leaked tokens | Resource scope, actions, and token validity lifetime | Narrower scope lowers potential fallout, yet does not guarantee zero exposure |
| Detect suspicious events | Percentage of logged events, accurate alerts, and time to detect | Evaluate alert quality and latency, not just count |
| Halt impact after detection | Time to revoke tokens/isolate services, post-revocation events | Assess response speed in realistic scenarios |
| Survive policy service faults | Rate of sensitive actions executed during PDP timeout | Expect **0** for actions requiring a valid decision |
| Recover safely | Ability to restore from protected copies, post-restore data checks | Verify both integrity and access permissions after recovery |

Place these criteria into **security requirements and acceptance tests**, alongside verification owners. A PASS result must state environment, assumptions, roles, policy version, and test scope; never generalize to "unexploitable."

## 10. Recording Architectural Decisions and Residual Risks

Example concise *Architecture Decision Record (ADR)*:

> **Context:** Multi-tenant system faces risk of omitted permission checks on invoice endpoints.  
> **Decision:** Beyond object-level authorization at API, repository queries by tenant by default; DB enforces data policies under a narrow-privilege app account.  
> **Trust boundary:** Tenant originates from verified identity; tenant source at DB layer must be bound/verified appropriately, rejecting client-declared fields.  
> **Compensation condition:** When authorization at a route is omitted, query/DB still returns no other-tenant data; when query omits filter, DB continues denying.  
> **Verification:** Test bypassing each layer in staging; inspect real DB permissions, anti-context-spoofing, timeout tests, and policy version changes.  
> **Residual risk:** Fine-grained permission bugs *within the same tenant*, privileged account compromise, or spoofed shared identity source exceed compensation scope.  
> **Response:** Monitor out-of-scope access, support revocation/isolation, periodically review when data models and permissions change.

ADRs help new engineers understand **which layer mitigates bugs in which other layer**, rather than accidentally deleting a control thinking it duplicates another layer.

## 11. Hands-on Exercise: File Export in a Document Repository

**Context:** An application allows employees to download department document files. The API checks permissions in middleware, then generates a file access link in object storage. A new route omitted the middleware. Meanwhile, documents are sometimes shared temporarily with other departments.

Tasks:

1. Identify **assets to protect**, principals, the `document.download` action, and at least **three trust boundaries**.
2. Write **two testable security requirements**: one for file download authorization, one for download link validity and expiration.
3. Propose **three control layers** at different enforcement points; state which prevents, which limits damage, and which detects/responds.
4. Build a table *failed control → remaining layer → expected outcome → residual risk* for middleware bypass, leaked download link, and misconfigured storage policy.
5. Design **five test cases**: authorized user, other department user, valid shared recipient, expired link, and an intentional fault disabling the API check layer.
6. Point out **one common-cause failure** capable of bypassing multiple layers together and state how to reduce that dependency.

**Reference guidance:** The API must verify permissions on **each file**, while the storage layer should be private by default and constrain object access; issued links must bind to the exact object/scope and suitable expiration. Knowing an ID or file path does not grant download rights. If middleware is bypassed, a check in the download service or storage-layer permission policy still needs to block unauthorized users. Signed links only constrain scope/lifetime when the object itself is not public. If both link issuance and storage trust a client-declared department ID, that is a **shared-dependency flaw** to fix.

## 12. Questions for Reviewing Defense in Depth

1. If the **most critical defense layer vanishes**, what path still blocks or limits an attacker's actions?
2. Is the complementary layer enforced at a **different trust boundary** with a trustworthy decision source?
3. Is there any credential, data, config, or admin privilege where a single flaw invalidates **multiple layers**?
4. What is the maximum blast radius when one layer fails? Can it be scoped by tenant, action, resource, and lifetime?
5. Does the detection layer detect cases where a blocking layer is bypassed? Who acts on it and how fast?
6. When unable to verify permissions, does the service **fail secure** instead of defaulting to allow?
7. Have tests intentionally broken each layer and checked **data, side effects, and alerts**?
8. If availability requirements conflict with halting a sensitive task, has that decision been risk-assessed and documented?

## Remember

**Compensating when a control is bypassed** is the design capability ensuring a single flaw **does not automatically lead to complete security fallout**. Effective defense in depth needs layers with **clear roles, restricted permissions, and reasonable independence**, combining prevention, damage containment, detection, response, and recovery. The value of layers must be proven by **testing each layer's failure, assessing common-cause flaws, and documenting residual risks**, rather than merely counting tools or checks.
