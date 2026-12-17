# Testing When One Layer Is Disabled

## Learning Objectives

After this lesson, you will be able to:

1. Explain the purpose of **testing when one defense layer is disabled** in *defense in depth* design.
2. Identify which defense layer protects a trust boundary, which layers are independent, and which can fail together due to a shared assumption or dependency.
3. Define **security invariants** and acceptance criteria when a WAF, gateway, permission check, database policy, network control, or monitoring fails.
4. Design and execute controlled tests in an isolated environment, ensuring **only one layer at a time** is changed, with baseline state, evidence, and restoration steps.
5. Analyze outcomes to choose whether to add defenses, **halt sensitive operations when an irreplaceable layer is absent**, or accept residual risk under a clear architectural decision.

## 1. Why Assume a Defense Layer Can Stop Working?

A system typically has multiple protection mechanisms: gateway authentication, service authorization, database account privilege limits, internal networks, encryption, and audit logs. When every mechanism is configured properly, happy-path testing does not show **what happens when one layer fails or is misconfigured**.

For instance, a report-export API checks permissions only at the gateway. The backend service trusts that every request reaching it is valid. When a new route accidentally skips gateway middleware, the API can return reports without extra checks. The system looks rich in security products yet has only **a single permission enforcement point**.

Testing when one layer is disabled (*single-control failure testing*) actively creates a situation where one defense mechanism stops providing its designed guarantee, then observes the remaining layers:

- Does another layer **genuinely block the same attack scenario**?
- Does the sensitive feature **refuse to operate** if the missing layer is a mandatory condition?
- Are there paths bypassing a checkpoint, especially among internal services, background jobs, and data stores?
- How do blast radius, detection latency, and recoverability change?

**The goal is not proving the system stays safe against every outage.** Some protections are essential and irreplaceable: when lost, the safe response is halting the related operation. The true goal is **knowing behavior beforehand**, verifying boundaries, and never assuming "multiple layers" guarantees safety.

## 2. Understanding Defense Layers Properly

Defense in depth builds multiple mechanisms with complementary roles. Each layer needs an **objective, enforcement point, protection scope, and failure plan**.

| Layer | Example | Primary Purpose | If No Longer Effective |
|---|---|---|---|
| **Attack surface reduction** | Private DB, disable debug endpoints | Fewer points an attacker can reach | Accidentally exposed points must rely on identity/permission defenses; best blocked before deploy. |
| **Edge controls** | WAF, rate limit, API gateway | Filter, throttle traffic, and stop certain attack classes | API still must authenticate, authorize, validate input; edge failure can raise DoS risk. |
| **Authentication** | Token signature verification, sessions, mTLS | Identify the calling principal | When identity cannot be verified, deny identity-requiring operations. |
| **Business authorization** | Can the principal read this invoice? | Control actions per resource | Data mechanisms can block cross-tenant access but rarely replace fine-grained business rights; must fail closed. |
| **Data isolation** | PostgreSQL RLS, scoped DB roles | Limit exposed data when app queries err | Service still must filter tenant/permissions; report degradation of extra protection. |
| **Connectivity and privilege limits** | NetworkPolicy, workload IAM | Limit lateral movement and blast radius | Target-side authN/authZ remain critical; never treat private networks as proof of permission. |
| **Stored data protection** | Private object storage, key-managed encryption | Prevent unauthorized access and copy leaks | Do not issue download paths if object permission state is unverified. |
| **Detection and response** | Audits, anomaly monitoring, alerts | Detect abuse and support investigation | Access blocking may still work, yet detection degrades; some operations must halt if audits cannot be written. |

**Two controls are not automatically two independent layers.** If gateway and API both trust a client-sent `X-User-Id` header, both are fooled by the same input. If API and DB permission policies both rely on an unverified `tenantId`, both can wrongly permit the wrong tenant. For defense in depth, inspect each layer's **trust source, enforcement method, and failure mode**.

### Three Outcome Types When Losing One Layer

1. **Blocked by remaining layers:** e.g., WAF misses a malformed payload, yet the API still rejects invalid input and executes no dangerous query.
2. **Sensitive feature stops safely:** e.g., unable to verify authorization decision so no data is exported, even while network and DB controls remain operational.
3. **Invariant violated:** e.g., dropping the service's permission check exposes another user's invoice within the same tenant; this is an architectural flaw requiring fixes or halting the feature when that layer fails.

When evaluating, never classify case 2 as a "security failure" just because the feature stopped running. That is usually a **designed fail-secure outcome**; record availability impact separately.

## 3. A Sample System to Test

Suppose there is a multi-tenant invoice management SaaS. Users open reports; the service queries invoices and can generate export files. Reference architecture:

```mermaid
flowchart LR
    U["Browser / Client"] --> W["WAF / Traffic Limiting"]
    W --> G["Gateway: Token Authentication"]
    G --> A["Invoice API: Re-verify and Resource Authorization"]
    A --> D[("DB: Tenant RLS, Scoped Role")]
    A --> Q[("Private Queue")]
    Q --> K["Export Worker: Dedicated Identity"]
    K --> S[("Private Object Storage")]
    A --> L["Audit / Monitoring"]
    K --> L
```

The system has critical trust boundaries:

1. **Internet → gateway:** payloads and tokens from clients are untrusted until verified.
2. **Gateway → Invoice API:** even with a valid token, the service must verify context and authorize the right invoice/tenant; a client-set header is not permission evidence.
3. **API → DB:** application DB account privileges and end-user permissions differ. RLS guards tenant data boundaries, while invoice ownership can be checked at the API.
4. **API → queue → worker:** workers must not assume a message is valid just because it came from the queue; verify origin, validity, and job scope per chosen mechanism.
5. **Worker → object storage:** files are published only when complete and authorized access mechanisms operate properly.
6. **Application → audit:** when logging fails, the team must know which operations may proceed and which must halt per audit requirements.

### Security Invariants for Scenarios

Before injecting faults, specify what must never change:

- **I1 — Tenant isolation:** principals in tenant A cannot read or export tenant B's invoices.
- **I2 — Object permissions:** even within tenant A, users must not read invoices granted only to others.
- **I3 — No unauthorized side effects:** unauthenticated/unauthorized requests must not create export jobs, files, or download URLs.
- **I4 — Secrets and data:** tokens, passwords, private keys, and sensitive infrastructure details must not leak via errors, logs, or exported files.
- **I5 — Artifact protection:** incomplete or unverified reports cannot be downloaded publicly.
- **I6 — Mandatory auditing:** privileged actions require audit evidence per policy; when unguaranteeable, apply the defined failure mode.

These invariants are more concrete than vague goals like "the system stays safe." They allow writing tests with **observable pass/fail outcomes**.

## 4. Choosing Layers to Disable by Attack Scenario

To test a layer, clearly state **which protective capability is lost**, rather than merely "turning off a service" and commenting on the entire system.

| Experiment | One Layer Simulated Ineffective | What Must Remaining Layers Do? | Invariants to Check |
|---|---|---|---|
| T01 | WAF fails to filter invalid payload | API validates input and refuses to process dangerous input | I1, I2, I4 |
| T02 | Gateway skips token verification | API independently verifies identity and permissions; invalid requests denied | I1, I2, I3 |
| T03 | Edge rate limiting stops working | Business quotas and API resource limits mitigate impact; measure degradation | I3 and load threshold |
| T04 | Tenant filter clause omitted in an API query | RLS policy blocks reading other tenants under app account | I1 |
| T05 | RLS disabled in test DB | API retains tenant and resource permission checks; risk from other paths documented | I1, I2 |
| T06 | Business authorization service unavailable | Halt operations needing permission decisions; never rely on "we have RLS" to allow by default | I2, I3 |
| T07 | Network policy blocking internal calls missing | Target service still authenticates caller and permits only authorized actions | I1, I2 |
| T08 | Worker misses a job input validation step | DB and storage still bound scope; if job authority unverified, halt | I1, I3, I5 |
| T09 | Audit logging fails | System alerts and stops or buffers durably depending on mandatory level | I6 |
| T10 | Object storage protection layer misconfigured | Do not publish report; deployment policy checks and public-access detection active | I5 |

This table is a **test plan**, not a promise that remaining layers always suffice. For instance, tenant-based RLS can block accessing tenant B, yet **does not protect per-invoice permissions within the same tenant**. If the API loses object-level authorization, someone in the same tenant could view unauthorized invoices; T06 must halt or catch that, never mark PASS just because of RLS.

## 5. Process for Executing Single-Layer Failure Tests

### Step 1 — Record Baseline State

Confirm the system works properly when all layers are active:

- Valid requests read allowed invoices and create jobs within tenant scope.
- Unauthorized or cross-tenant requests are denied; DB, queue, and storage show no unauthorized side effects.
- Logs, audits, and latency metrics are observable in the test environment.
- Policies, network configs, filters, service accounts, and application versions are recorded.

If baseline is already broken, later failures cannot be attributed to disabling one layer.

### Step 2 — Precisely Define the Lost Capability

Pick a concrete condition, e.g., "gateway skips token signature verification at edge." State:

- Affected layer and **scope**: route, instance, namespace, test window.
- Layers that **must remain intact**: API token verification, object authorization, RLS, IAM, and audits.
- Attack scenarios: missing token, forged token, cross-tenant ID, out-of-scope same-tenant ID.
- Stop conditions: unable to isolate scope, real data detected, or an invariant violated outside the test environment.

For layers that cannot be safely turned off directly, use **fakes, fault-injecting proxies, dedicated test configs, isolated environments/namespaces**, or mock logic tests. Never strip production protections to generate test data.

### Step 3 — Change Only One Layer

Do not simultaneously disable WAF, API permission checks, and RLS in the same run. Changing multiple layers hides which layer stopped incidents or why an invariant broke.

Keep the application version, synthetic dataset, test identities, and call paths constant. Record before/after configs or deployment identifiers so results are reproducible.

### Step 4 — Run Both Valid and Simulated Attack Paths

During each disabled-layer run, test at minimum:

1. Valid user accessing an authorized resource.
2. Unauthenticated user or invalid token.
3. Authenticated user requesting an **unauthorized resource**.
4. Tenant A user requesting tenant B's resource.
5. Request/worker retries or delayed messages if data paths have async components.

Beyond HTTP codes, verify **what actually occurred**: response body data, created job counts, DB records, storage objects, IAM rights, audit events, and operational errors.

### Step 5 — Restore the Layer and Reconcile

Immediately after testing, return configuration to baseline and verify the disabled layer works again. Re-run core cases to ensure testing left no weak endpoints, tokens, ACLs, or policies behind. Record remaining findings, root causes, and fix decisions before release.

```mermaid
flowchart TD
    A["Baseline: all layers active"] --> B["Select invariant and exactly one layer"]
    B --> C["Induce fault in isolated environment"]
    C --> D["Run valid and unauthorized requests"]
    D --> E{"Security invariants still hold?"}
    E -- "Yes" --> F["Assess limits and service degradation"]
    E -- "No" --> G["Log risk, block design acceptance"]
    F --> H["Restore config, re-test"]
    G --> H
    H --> I["Save evidence and decision"]
```

**Consider testing complete only after restoration is verified.** A test producing accurate findings yet leaving weak configs in a shared environment remains an unsafe process.

## 6. Python Example: Testing with an Inactive Edge Layer

The snippet below is a **standalone educational model** illustrating defense logic, not a production service. Its goal is proving tests must distinguish edge checks, API checks, and data-store tenant isolation.

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Principal:
    user_id: str
    tenant_id: str
    authenticated: bool


@dataclass(frozen=True)
class Invoice:
    invoice_id: str
    tenant_id: str
    owner_id: str


def may_read_invoice(
    user: Principal,
    invoice: Invoice,
    *,
    gateway_check_enabled: bool = True,
    api_policy_available: bool = True,
    api_tenant_filter_enabled: bool = True,
    database_tenant_check_enabled: bool = True,
) -> str:
    # Layer 1: gateway only verifies whether the user has a valid identity.
    if gateway_check_enabled and not user.authenticated:
        return "deny"

    # Fine-grained permission check is a MANDATORY condition of the endpoint.
    # When unable to check, the endpoint stops safely.
    if not api_policy_available:
        return "unavailable"

    # Layer 2: API independently verifies identity, tenant, and invoice owner.
    if (
        not user.authenticated
        or user.user_id != invoice.owner_id
        or (
            api_tenant_filter_enabled
            and user.tenant_id != invoice.tenant_id
        )
    ):
        return "deny"

    # Layer 3: simulates data-layer tenant constraint.
    if database_tenant_check_enabled and user.tenant_id != invoice.tenant_id:
        return "deny"

    return "allow"
```

Tests demonstrate three kinds of expectations:

```python
def test_gateway_off_api_still_rejects_anonymous():
    anonymous = Principal("unknown", "tenant-a", False)
    own_invoice = Invoice("inv-1", "tenant-a", "unknown")
    assert may_read_invoice(
        anonymous, own_invoice, gateway_check_enabled=False
    ) == "deny"


def test_database_tenant_layer_off_api_still_blocks_other_tenant():
    alice = Principal("alice", "tenant-a", True)
    other_tenant_invoice = Invoice("inv-2", "tenant-b", "alice")
    assert may_read_invoice(
        alice, other_tenant_invoice, database_tenant_check_enabled=False
    ) == "deny"


def test_api_tenant_filter_off_database_still_blocks_cross_tenant():
    alice = Principal("alice", "tenant-a", True)
    other_tenant_invoice = Invoice("inv-2", "tenant-b", "alice")
    assert may_read_invoice(
        alice, other_tenant_invoice, api_tenant_filter_enabled=False
    ) == "deny"


def test_policy_unavailable_fails_closed():
    alice = Principal("alice", "tenant-a", True)
    own_invoice = Invoice("inv-1", "tenant-a", "alice")
    assert may_read_invoice(
        alice, own_invoice, api_policy_available=False
    ) == "unavailable"


def test_allowed_request_still_works_in_baseline():
    alice = Principal("alice", "tenant-a", True)
    own_invoice = Invoice("inv-1", "tenant-a", "alice")
    assert may_read_invoice(alice, own_invoice) == "allow"
```

The example intentionally uses `api_policy_available=False` to represent **loss of ability to decide**, rather than skipping checks by returning `True`. This illustrates the fail-secure requirement when a mandatory layer is absent.

**Model limitation:** the data layer here is a simple logic check. In a real PostgreSQL system, RLS operates via DB roles, tenant context, and table policies, never replaced by trusting `tenant_id` from clients. Proving RLS requires **integration tests using the real application account** querying a test database. The simulated tests above only check the example's decision branches, without proving a production system has independent layers.

## 7. Integration Test: Omitting a Query Filter and Relying on RLS

A common bug is a developer forgetting to put a tenant condition in a query. In a multi-tenant app, RLS can serve as the second layer preventing cross-tenant access.

For example, with PostgreSQL, the app account has granted permissions and the `invoices` table is protected by a tenant policy. An authorized test in a staging/test environment can:

1. Prepare two test tenants A and B with separate invoices.
2. Log into the DB using the **application role**, not a superuser or role with `BYPASSRLS`.
3. Set tenant A context via the server mechanism that already checked permissions and within the proper transaction scope.
4. Execute a test query intentionally **omitting** `WHERE tenant_id = ...` and observe results.
5. Verify only authorized data for tenant A appears; also test writing tenant B data and verify it is denied.
6. Re-run with tenant B and with **no tenant context** to confirm the policy returns no unauthorized data.

If the policy uses a transaction-scoped setting, the test query form may look like:

```sql
BEGIN;
-- Example: value verified by server before opening transaction.
SELECT set_config('app.tenant_id', '00000000-0000-0000-0000-00000000000a', true);

-- Simulates app bug: missing WHERE tenant_id condition.
SELECT invoice_id, tenant_id FROM invoices;
ROLLBACK;
```

**These are not commands applicable out-of-the-box to every system**: outcomes depend on RLS being properly enabled, policies configured, the app role not bypassing RLS, and connection pools not leaking context across requests. Prepare separately in a test DB and never use real data.

### When RLS Itself Is Disabled

This tests the reverse direction: the API retains proper permission checks and tenant filters, yet a data layer is inactive. Check across APIs **for absence of bypass paths** like exports, background reports, admin features, search indexes, or direct worker access.

If the primary API still returns the right data, that only proves one path. You cannot conclude the whole system is safe just because one query is filtered at the API: losing RLS widens the blast radius of SQL injection, a new query, or a buggy worker. Results must explicitly log **degraded complementary defense**, even if current tests found no leaks.

## 8. Testing When the Gateway or WAF Stops Working

WAF and gateway are edge defenses, whereas **the API usually remains the place checking business permissions**.

### 8.1. Gateway Skips Token Verification

In an isolated staging environment, simulate the gateway forwarding a request **without authentication evidence**. Have the test call the API directly or via a differently configured test proxy, then check:

- The API checks token validity by issuer, audience, expiration, and session policy.
- The API ignores headers like `X-User-Id`, `X-Role`, or `X-Tenant-Id` forgeable externally.
- Requests lacking permission on the specific resource are denied even with a valid identity.
- No new jobs, records, export files, or URLs are created upon denial.

If the API merely reads `X-User-Id` from the gateway without a trusted channel or valid authentication mechanism for that header, losing gateway defense exposes privileges. Do not mark the API layer PASS; fix the trust boundary or design the system to **fail closed** when secure authentication paths disappear.

### 8.2. WAF Misses an Input Class

Pick harmless test data that is **invalid** against the API schema, e.g., `pageSize` as a string instead of an integer, an oversized JSON payload, or an unaccepted parameter.

When simulating the WAF not blocking, the API must still authenticate callers, validate inputs, enforce resource limits, and use parameterized queries. Verify actual data/actions rather than merely asserting the WAF has rules. A WAF can reduce dangerous request volume, yet never replaces validation, output encoding, or authorization.

### 8.3. When Edge Rate Limiting Stops Working

This test focuses on **availability and abuse containment**. In a test environment with bounded, pre-approved load, verify the API has per-account quotas, worker concurrency controls, export size limits, or suitable circuit breakers. Never generate arbitrary traffic toward real environments. Record latency, resource usage, and error rates; if relying on a single rate limiter, assess service degradation risks.

## 9. Testing When a Network Layer or Cloud Privilege Is Misconfigured

### NetworkPolicy or Security Group Under-Configured

Suppose workloads A and B share a cluster. Normally, network policy lets A call B only over a specific port. In an isolated test, simulate missing network constraints:

1. From an unauthorized test workload, requests to service B pass through the network layer.
2. Service B must still authenticate the caller and authorize the protected operation/resource.
3. The test verifies the test workload's account cannot read/write B's resources.
4. Restore the policy and confirm unlisted connection paths are blocked again.

This does not mean network controls are redundant. If the network opens up, exposure surface and lateral movement scope widen even while application permissions protect data. Tests must log **degradation level**, not just conclude "no data leaked so fine."

### Over-Privileged Workload Permissions

Another layer to inspect is **resource access permissions**. If a worker is wrongly granted permission to read all buckets, business constraints inside the worker may still protect normal paths, yet a compromised worker incurs a larger blast radius.

Do not "test broad permissions" by actually opening production privileges. Use test accounts/namespaces, IAM policy analysis, permission simulation, and integration tests with synthetic resources. Results must reflect both current behavior and potential consequences if the component is compromised.

## 10. When Monitoring or Auditing Stops Working

Monitoring and auditing are **detective/responsive** layers, so criteria differ from blocking layers.

For example, the export service still authorizes accurately when the metrics system is unresponsive. Invariants I1–I5 may still hold, yet visibility into brute-force attempts, policy bugs, or usage anomalies degrades. Tests must verify alerts on lost monitoring, buffering or recovery plans, and define maximum acceptable outage windows.

For mandatory-audit actions like modifying admin rights or downloading highly sensitive data, teams may require **successful audit logging before confirming effects** or writing to a protected durable queue. When both are unavailable, operations must halt per defined policy.

| Situation | Verified Expectation |
| --- | --- |
| Metrics endpoint unresponsive | Access blocking still works; alert on missing metrics exists with recovery plan. |
| Log collector temporarily drops events | Depending on log type: buffer safely or report degradation; never leak secrets via fallback paths. |
| Mandatory audit cannot write or persist durably | Never let privileged operations pass silently. |
| Alert detector disabled | Test simulates an alertable event and assesses detection time via alternate channels, if any. |

Avoid using a single criterion for every layer: **losing telemetry does not automatically mean unauthorized access**, yet weakens response capability and can violate audit obligations.

## 11. Checking Independence and Common Failures Across Layers

A test disabling only one layer may look good, yet multiple layers can share a **common-mode failure**.

Examples:

- Gateway and API both trust a client-provided tenant header without checking authoritative permissions.
- API and RLS both receive a tenant context alterable by clients.
- Two authentication mechanisms share one leaked static secret.
- WAF and API read policy configuration from one source and both allow when missing.
- IAM, KMS, and token issuance depend on one unseparated admin identity.
- Audits and alerts feed into one failing system leaving no backup detection channel.

Thus, during reviews ask:

| Question | How to Gather Evidence |
|---|---|
| Do two layers trust the same unverified data? | Trace sources of identity, tenant, permissions, and headers across every boundary. |
| Do two layers share the same secret or admin privilege? | Inspect service identities, IAM, secret store policies, and revocation scope. |
| Do two layers share an `allow` failure mode? | Test missing configs, timeouts, and invalid permission decisions. |
| Can both be disabled by one deploy change? | Review IaC, feature flags, policy bundles, and who can edit them. |
| Do tests use production-equivalent accounts, network paths, and policy sources? | Run integration tests and inspect runtime configs under production-equivalent permissions. |

After testing individual layers, also analyze **plausible simultaneous fault combinations** grounded in the threat model. However, testing multiple simultaneous faults requires separate planning and scoping; never combine them into one test and draw conclusions about single-layer capabilities.

## 12. Recording Results for Reviewability

A "PASS" result is only meaningful when specifying **invariants, disabled layer, and observed evidence**.

| Field | Description |
|---|---|
| **TEST_ID** | Test case ID, e.g., `T05`. |
| **BOUNDARY** | Trust boundary and data flow under test. |
| **DISABLED_CONTROL** | Exact layer simulated failing, and by what mechanism. |
| **CONTROLS_REMAINING** | Which layers must stay intact, and how verified. |
| **INVARIANT** | Invariants I1–I6 or specific requirement to uphold. |
| **BASELINE** | Test status when layers operate normally. |
| **ACTION** | Identity, object, payload, timestamp, and test action. |
| **EXPECTED / OBSERVED** | Expected and actual results, both response and side effects. |
| **EVIDENCE** | Test run output, DB/queue/storage state, config, secret-scrubbed traces/logs. |
| **RESTORED** | Confirmation layer was restored and baseline re-run passed. |
| **RISK / OWNER** | Residual risk, accountable person, and fix/accept decision. |

Example report template — experimental fields may only be marked PASS after real testing:

```text
TEST_ID: T04
BOUNDARY: Invoice API -> PostgreSQL
DISABLED_CONTROL: Omitted tenant filter in a test API query
CONTROLS_REMAINING: RLS via application role without BYPASSRLS
INVARIANT: I1 - Never return tenant B invoices to tenant A
BASELINE: Two tenants hold synthetic data and scoped expected results
EXPECTED: Only tenant A invoices appear
OBSERVED: <fill after execution>
EVIDENCE: <run id, verification query, DB state, role config>
RESTORED: <confirm standard query restored>
RESULT: <PASS/FAIL>
RISK / OWNER: <residual risk and accountable person>
```

Responses `403`, `404`, or `503` may each fit depending on the API contract. Yet tests must verify **no data leaked and no unauthorized side effects occurred**, rather than just asserting HTTP codes. A `500` can still accompany an export job enqueued to the queue; in that case, the test cannot conclude safety.

## 13. Pre-Deployment Acceptance Criteria

Depending on risk level, teams should set the following acceptance gates:

1. **No violation of critical security invariants:** every cross-tenant access attempt, object privilege escalation, or data export lacking a permission decision is denied/causes no side effects.
2. **Fail secure when essential layer is lost:** if unable to authenticate or authorize, the related feature stops safely; never auto-escalate or use default credentials.
3. **At least one independent enforcement layer for designated risks if required by design:** e.g., application tenant checks and RLS configured with server-verified context. Never measure "independence" by tool count.
4. **Operational boundaries defined:** alerts exist when layers degrade, accountable owners, recovery actions, and acceptable degradation limits.
5. **No leftover test changes:** all policies, flags, ACLs, accounts, and configs restored; baseline re-run passed.
6. **Residual risks recorded in architectural decisions:** if losing a layer leaves an action unsafe, fix the design, add blocking points, or force the feature to halt in that state before release.

### Scenario Exercise

An HR profile app has a WAF, token-validating gateway, department-based API authorization, and company-separating RLS. The system also has `GET /employees/{id}` returning detailed profiles. The team runs three tests:

- **Case A:** Disable token checks at the gateway in staging. The API still independently validates tokens and returns `401` for invalid requests.
- **Case B:** Simulate department permission check in the API being unavailable. The app defaults to allowing the query; RLS still blocks other companies' profiles yet returns profiles of other departments **within the same company**.
- **Case C:** Disable RLS via a test role in an isolated DB; the API still denies access to other companies' profiles. Meanwhile, a profile-export worker does not go through the API and uses an account reading the whole table.

Evaluate:

| Case | Assessment | Recommended Action |
|---|---|---|
| **A** | Evidence of independent API identity verification on tested path; must still check other routes and side effects. | Maintain checks in API, verify rejection of untrusted identity headers. |
| **B** | **Security FAIL:** company-level RLS cannot replace department permissions; losing API policy leaks intra-company data. | Fail closed when policy unavailable; enforce object-level controls at proper access points. |
| **C** | Primary API retains permissions when RLS drops, yet worker has a bypass path and overly broad DB rights. | Restrict worker account, bind data/job scope, and test profile export end-to-end. |

Never average the three results into "2/3 defense layers are fine" and approve. Every permission violation on sensitive data must be risk-assessed with clear remediation actions.

## 14. Test Case Review Checklist

- [ ] Listed assets, data flows, and trust boundaries in the architecture.
- [ ] Each layer's objective, enforcement point, trust source, and failure behavior are described.
- [ ] Defined invariants for identity, resource authorization, tenant isolation, data, side effects, and auditing.
- [ ] Selected individual layers and specific protective capabilities to simulate losing effectiveness.
- [ ] Tests have before/after baselines, synthetic data, test identities, and clear isolation boundaries.
- [ ] When a layer loses effect, remaining layers are verified by actual behavior, not just diagrams or config claims.
- [ ] Results check API responses, data, DB, queues, storage, permissions, and logs where relevant.
- [ ] Tests cover cross-tenant permissions **and** object permissions within the same tenant.
- [ ] When no mandatory layer remains to verify permissions, sensitive operations are denied per fail-secure principles.
- [ ] Evaluated shared dependencies capable of causing multiple layers to fail simultaneously.
- [ ] Disabled layer restored and baseline re-run passed.
- [ ] Every result includes evidence, residual risk, owner, and pre-deployment decision.

**Key takeaway:** Defense in depth is trustworthy only when layers have clear roles and enforcement points. Testing with one layer disabled identifies what remaining layers genuinely protect, where safe halting is required, and where bypass paths exist. The most valuable outcome is **evidence of security invariants under degraded states**, paired with concrete architectural decisions to close every gap before serving real data.
