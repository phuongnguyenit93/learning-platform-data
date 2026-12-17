# Assessing Impact on Data, Accounts, and Business Operations

## 1. What Is Impact Assessment and Why Do Prioritization Decisions Depend on It?

When a **SAST** tool like **Semgrep** or **CodeQL** detects a suspicious data path, or a **DAST** tool like **OWASP ZAP** raises an alert on a running application, the next step is not automatically fixing items in the order the scanner lists them. Analysts must determine **if the issue is exploited in a specific context, what happens to data, accounts, users, systems, and business workflows**.

For example, two findings are both labeled `High`:

- A public test endpoint returns synthetic product names already visible on the website; despite an input-validation issue, **impact on private data has not been demonstrated**.
- An order API allows account `alice-blue` to read aggregated payment details belonging to `carol-red` in another tenant; this is an **access boundary violation** with clear impact on data confidentiality, even before the scanner knows the exact number of reachable records.

Key point: **a tool's severity label is an initial signal, not a conclusion about business impact**. Remediation priority should simultaneously weigh affected assets, exploitability and prerequisites, exposure surface, evidence confidence, compensating controls, business urgency, and risk acceptance policies.

In the **DEVSECOPS_SAST_DAST** module, this lesson connects source code scan results, runtime scanning, false-alarm verification, and **prioritization workflows in CI/CD**. Examples use only synthetic data and authorized test environments, requiring no harmful actions.

**After this lesson, readers will be able to:**

1. Distinguish **finding, vulnerability, exploitability, impact, severity, priority, and confidence**.
2. Build impact tables covering **data**, **accounts/privileges**, and **business operations** across confidentiality–integrity–availability.
3. Determine **blast radius**, prerequisites, user/tenant scope, and direct vs. cascading consequences.
4. Use evidence from **Semgrep, CodeQL, ZAP, and API tests** without exaggerating or downplaying findings.
5. Produce triage records, priority matrices, remediation decisions, and retest evidence suitable for CI/CD.

## 2. Terms That Must Not Be Conflated

| Concept | Core question | Example |
|---|---|---|
| **Finding/alert** | What indicator did the tool or check observe? | CodeQL flags a data flow reaching an SQL sink |
| **Vulnerability** | Is there a real flaw violating security policy? | Query concatenates untrusted input without safe handling |
| **Exploitability/feasibility** | Under what privileges and conditions can the behavior happen? | Ordinary logged-in user can invoke the route |
| **Impact** | If triggered, how are assets/operations affected? | Reading another user's order; altering saved prices |
| **Severity** | How serious is the flaw per the chosen scoring method? | High due to bypassed authorization and leaked private data |
| **Priority** | What must the team tackle first and when? | Fix before release due to multi-tenant impact |
| **Confidence** | What is the evidence strong enough to establish? | DAST reproduction and before–after snapshot exist |
| **Exposure** | How wide is the reachable surface? | Public Internet, VPN-only, or admin-only workflow |
| **Residual risk** | After guards/compensating controls, what risk remains? | Privileged role only, with audit and dual approval |

**Potential impact** can be described before reproduction, yet must be labeled a **hypothesis**, not an actual loss. Conversely, finding small impact in a test environment does not guarantee production has only small impact: real data, roles, tenants, and configurations may differ.

### 2.1. Three Conclusion Tiers

1. **Observed:** behavior witnessed using synthetic fixtures, proper role and build, with an oracle.
2. **Plausible:** grounded in source–sink, policy, and architecture, impact is substantiated yet not fully observed.
3. **Unknown:** insufficient data on privileges, data sensitivity, or conditions; must record gaps and an owner to verify.

Never turn `unknown` into `none` just to make reports look green. Never turn `plausible` into `confirmed` when evidence is purely static.

## 3. The CIA Impact Framework and Three Asset Groups

**CIA** stands for **Confidentiality**, **Integrity**, and **Availability**. Every dimension should be evaluated for at least three groups: **data**, **accounts/privileges**, and **services/business processes**.

| Group | Confidentiality | Integrity | Availability |
|---|---|---|---|
| **Data** | Unauthorized reading of records, transactions, documents | Prices, balances, addresses, or audit records altered | Data deleted, unreadable, or unrecoverable |
| **Accounts** | Leakage of credentials, sessions, recovery factors | Unauthorized change of email, role, MFA state, or owner | Account holder locked out or loses access |
| **Business operations** | Leakage of contract terms, quotes, strategies | Fraudulent order approval, fulfillment, refunds, or pricing | Ordering/reconciliation service halted |

A single finding can impact **multiple dimensions**. For example, BOLA on a read-only document download API typically prioritizes **data confidentiality**, yet if the same route supports update/delete methods, **integrity** and **availability** must be evaluated separately rather than inferring everything from one `GET`.

### 3.1. Direct vs. Cascading Impact

- **Direct:** Alice reads Bob's private marker in a response, or sets `approved=true` on an unauthorized resource.
- **Cascading:** leaked information enables fraud, erodes trust, or disrupts reconciliation workflows.

Cascading impact must document **the linking conditions between steps**; never claim "total financial loss" from a single unverified input alert.

## 4. Running Example Model: Multi-Tenant Ordering Application

Suppose an isolated staging system contains these entities:

| Entity | Tenant | Role/owner | Permitted data/actions |
|---|---|---|---|
| `alice-blue` | `tenant-blue` | `CUSTOMER` | View, create, and cancel Alice's orders per state rules |
| `bob-blue` | `tenant-blue` | `CUSTOMER` | Manage Bob's orders; cannot read Alice's unless shared |
| `carol-red` | `tenant-red` | `CUSTOMER` | Private data inside tenant red |
| `agent-blue` | `tenant-blue` | `SUPPORT` | Support blue orders under restricted policy |
| `admin-blue` | `tenant-blue` | `TENANT_ADMIN` | Manage permissions inside tenant blue per workflow |
| `order-a` | `tenant-blue` | Alice | Price, items, address, and status |
| `order-b` | `tenant-blue` | Bob | Bob's synthetic order and details |
| `order-c` | `tenant-red` | Carol | Synthetic order and documents in tenant red |

The hypothetical app exposes `GET /api/orders/{id}`, `PATCH /api/orders/{id}`, `POST /api/orders`, and `GET /api/me`. Markers `SYNTHETIC_ORDER_A`, `SYNTHETIC_ORDER_B`, and `SYNTHETIC_ORDER_C` can verify authorization **without using PII or real orders**.

Three issues are compared throughout:

1. **Read BOLA/IDOR:** Alice can view `order-b`.
2. **Write mass assignment:** Alice submits `"approved": true` or `"unitPrice": 1`.
3. **Disruption potential:** a heavy report route lacks strict resource bounds in staging.

Each issue has **different assets, actors, preconditions, evidence, and impacts**. Do not lump them all into a single `High` score merely because they share an API.

## 5. Assets: The First Step Before Scoring Severity

To assess impact, first identify **which assets a weakness can touch**. A route like `/api/orders` can return very different fields depending on role and configuration.

```mermaid
flowchart TD
    A["SAST/DAST finding"] --> B["Confirm route, method, build, environment"]
    B --> C["Identify asset: data/account/business"]
    C --> D["Actor control source + preconditions"]
    D --> E["Behavior path to flaw / sink"]
    E --> F{"What tier does evidence reach?"}
    F -- "Observed" --> G["Record verified impact"]
    F -- "Plausible" --> H["Record hypothesis + additional checks"]
    F -- "Unknown" --> I["NEEDS_REVIEW/BLOCKED and owner"]
    G --> J["Prioritize + fix + regression"]
    H --> J
```

### 5.1. Asset Inventory Table for a Finding

| Field | Example | Why needed |
|---|---|---|
| `asset_name` | Customer order documents | Know what asset needs protection |
| `owner` | Order Service team | Have someone to verify business rules and fix |
| `data_class` | Internal customer information | Sensitivity level, control obligations |
| `criticality` | High for payment flow, medium for catalog | Determines tolerable disruption |
| `identity_boundary` | User owner + tenant | Authorization oracle |
| `environment` | isolated-staging | Scope of evidence |
| `reachable_route` | `GET /api/orders/{id}` | Identifies exploitation/testing path |
| `downstream_systems` | Reporting, fulfillment, audit | Identifies cascading impact |

**Do not guess data value or SLAs**: confirm with product owners, data owners, SREs, security, and actual contracts. Preliminary triage estimates are fine as long as unconfirmed parts are clearly flagged.

## 6. Assessing Impact on Data Confidentiality

Questions to answer:

1. **What data** can be read without authorization: public info, account profiles, financial records, config secrets, tokens, or internal documents?
2. **Who** can read it: anonymous, ordinary user, same-tenant other owner, cross-tenant, or admin only?
3. **Scope:** one test record, all records of one user, multiple tenants, or a broad dataset? Proven or hypothesized?
4. **Repeatability:** must IDs be known beforehand, or do list/pagination/search/filter endpoints amplify scope?
5. **Compensating controls:** are guards, scoped tokens, redaction, rate limits, and auditing enforced here?
6. **How could leaked data be reused** further, and what parts are merely conditional scenarios?

| Impact description tier | Example situation | Responsible phrasing |
|---|---|---|
| **Undetermined** | Scanner reports field in response, authorization unknown | "Verify asset and actor"; do not write "data leak" |
| **Limited observed** | Alice reads synthetic marker of exactly one Bob order | "Cross-owner read confirmed for 1 fixture" |
| **Moderately broad, grounded** | Same faulty guard across a group of inspected routes | List verified routes/roles; flag rest for review |
| **Multi-tenant, evidenced** | Alice reads Carol's synthetic data in tenant red | "Cross-tenant boundary violated" within test scope |
| **Full dataset** | Only when backed by proof of enumerating/exporting all data | Never claim from one successful response |

### 6.1. Do Not Mass-Extract Data to Prove Blast Radius

In authorized testing, **collecting large volumes of real data is unnecessary** to assess severity. Use **three synthetic records and code/query-logic review** to form a grounded scope hypothesis, then validate with the data owner. If list/query behavior must be clarified, use synthetic datasets, small budgets, and stay strictly within approved permissions.

## 7. Assessing Impact on Data Integrity

A read-only bug differs from one allowing **writes, updates, approvals, or deletions**. Integrity is especially critical when downstream decisions or transactions rely on that data.

Example internal object:

```json
{
  "orderId": "order-a",
  "tenantId": "tenant-blue",
  "ownerId": "alice-blue",
  "status": "DRAFT",
  "quantity": 2,
  "unitPrice": 250,
  "totalAmount": 500,
  "approved": false
}
```

An endpoint updating customer notes should accept only:

```json
{
  "customerNote": "Leave at synthetic test desk"
}
```

If Alice sends `"approved": true` or `"unitPrice": 1` and the system **persists** the values, this is a **business integrity impact**, not merely a validation glitch. Verification must inspect before–after state, audit events, and recalculated totals.

### 7.1. Integrity Impact Questions

| Question | Example |
|---|---|
| Which fields are modified? | `role`, `amount`, `approved`, or only `displayName`? |
| Only the caller's own records or others'? | Same-owner, cross-owner, cross-tenant |
| Reversible? | Notes can be edited back; a payment event is hard to unwind |
| Server-side cross-checks? | Is price recalculated by the pricing service? |
| Downstream effects? | Triggers shipment, invoice, notification, audit decision |
| How long does data persist? | Ephemeral response only or persisted in DB/queue? |
| Volume limits? | Single order, batch edit, or bulk API |

**A `200` response does not prove a change persisted**, and `403` does not prove zero partial writes. Checking transactions, side effects, row states, and event processing in staging yields stronger evidence.

## 8. Assessing Impact on Availability

Availability impact is the ability of a weakness to **disrupt functionality, exhaust resources, or deny service to legitimate users**. Examples include parser-heavy CPU/memory payloads, expensive queries, unbounded uploads, deadlocks, or quota exhaustion.

**Never use DAST tools to intentionally cause real outages.** To test DoS/resource-exhaustion hypotheses safely:

- Use isolated staging with resource limits and synthetic data.
- Probe near configured thresholds with a **small budget**, or mock limits in unit/integration tests.
- Define stop conditions: request count, duration, CPU/memory, `429`, `5xx`, queue lag.
- Observe rate limits, per-user quotas, timeouts, cancellation, circuit breakers, and cleanup.
- Evaluate with SREs against business SLO/RTO/RPO; do not invent downtime estimates.

### 8.1. Do Not Equate Every `500` with "Service Taken Down"

A `500` on one request **does not prove** service-wide unavailability. It could be a validation error, dependency issue, or test-environment quirk. Availability impact requires evidence of **duration, affected request/user scope, recovery capability, and exhausted resources**.

| Indicator | Check further | Impermissible conclusion |
|---|---|---|
| One request returns `500` | Repro, logs, route, user, duration | "Entire system is down" |
| Report route times out | Payload, dataset, per-layer timeouts | "Mass DoS possible" without guard/limit analysis |
| `429 Too Many Requests` | Rate-limit policy and retry behavior | "System is DoS'd" |
| Oversized file rejected | Temp files/queues/resource leaks? | "Zero resource risk" across all branches |

## 9. Accounts: Passwords, Sessions, and Privileges Have Different Impacts

For accounts, distinguish **credential exposure**, **session hijacking/manipulation**, **account attribute tampering**, and **privilege escalation**. These alerts are not equivalent.

| Scenario | Potential impact | Prerequisites to verify |
|---|---|---|
| Session cookie lacks `HttpOnly` | Removes one defense layer; same-origin script can read cookie if not HttpOnly | Is there real XSS? Does the cookie hold a sensitive session token? |
| Session cookie sent in improper context | Unintended request/CSRF risk depending on workflow | SameSite, CSRF tokens, Origin checks, and method |
| Password reset token not bound to exact user | Can impact account control | Token lifecycle, auth state, user mapping, and test fixtures |
| Mass assignment on `role/isAdmin` | Privilege escalation if change takes effect | Database, permission enforcement, subsequent requests |
| Unauthorized recovery email change | Can lead to account loss | Email verification, step-up auth, workflow, and side effects |
| BOLA reading another's profile | Account info leak | Owner/tenant and returned fields |
| Broken logout/session revocation | Old session retains access | Token expiration/revocation and real session test |

**Do not call all of the above Account Takeover (ATO).** ATO requires evidence or a credible prerequisite chain showing an unauthorized party can **control the account**. A cookie lacking a protective flag is by itself a **config/defense-in-depth weakness** until a path to access the cookie or hijack sessions exists.

### 9.1. Privilege Levels and Blast Radius

Escalating from `CUSTOMER` to `TENANT_ADMIN` can affect many users **within that tenant**; escalating to system-wide admin has a broader blast radius. Verify **effective permissions**, not just a role string changing in JSON. A modified field the backend never uses for authorization has a different impact from changing a role that unlocks real admin functions.

## 10. Business Impact: From Technical Records to Real Workflows

Business impact requires understanding **end-to-end workflows**, not merely API status codes. An input bug can corrupt business operations even when zero personal data leaks.

| Workflow | Key assets/rules | Possible impact |
|---|---|---|
| Ordering | Price, quantity, items, order owner | Wrongly priced order or transferred ownership |
| Payment | Accurate amounts, idempotency recording | Duplicate or mis-stated payment records |
| Refunds | Approval, limits, segregation of duties | Unauthorized refunds bypassing process |
| Approvals | Role permissions, audit, 4-eyes control | Bypassing review steps |
| Shipping | Address, shipment status | Misdelivered goods or wrong recipient |
| Reconciliation | Transactions, ledgers, totals | Skewed financial reports or broken reconciliation |
| Customer support | Access scoped strictly to authorized tickets | Data leaks or unauthorized account edits |
| Reporting/export | Data formatting/bounds and export permissions | Report leaks, service stalls from huge exports |

**A single technical flaw can affect all three asset groups at once.** For instance, bypassing refund approval affects **transaction integrity**, **operator privileges**, and **business cost/reputation**. Yet never turn a single sample request into fabricated monetary loss figures; quantitative estimates require owner-supplied parameters.

### 10.1. Which Business Control Was Bypassed?

Write it concretely: "A `CUSTOMER` user must not transition an order from `DRAFT` to `PAID`" or "A refund exceeding the threshold requires secondary approval." When tests prove the server skips that control, impact ties directly to a clear **business rule**. A vague phrase like "business logic vulnerability" is insufficient for prioritization.

## 11. Blast Radius: Scope of Users, Tenants, Data, and Time

Blast radius is the **potential extent of consequences**, not just the severity of one test record.

| Scope dimension | Fields to assess | How to prove safely |
|---|---|---|
| **Users/roles** | Self only, one account, many users, admins? | A/B fixtures and code policy |
| **Tenants** | Same tenant or cross-tenant? | A/B/Carol markers from distinct tenants |
| **Data types** | Public, internal, PII, financial, secrets? | Owner-confirmed data classification |
| **Surface** | One method/route or multiple services? | Route inventory, SAST call graph |
| **Volume** | Single record or bulk/list/export? | Review pagination/queries/scopes; no real bulk pull needed |
| **Duration** | Single session, persistent, token TTL dependent? | Auth/session/config history |
| **Downstream** | Queues, webhooks, billing, fulfillment | Staging audit/event traces |
| **Environment** | Staging-only, production, canary? | Build digest, deployment, config revision |

**Never claim the entire system is exposed** just from reading one fixture. Record two tiers: `observed_scope` (verified) and `potential_scope` (grounded in source/architecture). That keeps reports actionable for urgent work without exaggeration.

## 12. Prerequisites and Impact Chains

A finding leads to impact only if multiple conditions align:

```mermaid
flowchart TD
    A["Can actor reach the route?"] -->|Yes| B["Does actor-controlled input reach sink?"]
    A -->|No| U["No proven access path yet"]
    B -->|Yes| C["Do guards/authz/validation block it?"]
    B -->|No| V["Finding may be unreachable"]
    C -->|Yes| W["Verify guard and context"]
    C -->|No| D["Direct impact on data/accounts"]
    D --> E{"Downstream workflow triggered?"}
    E -->|Yes| F["Conditional business impact"]
    E -->|No| G["Bounded to observed impact"]
```

Example: a DOM XSS sink may exist yet receive only constant strings; ATO impact has no viable path. An API letting ordinary users toggle `approved` only on `DRAFT` orders may still be a business bug, yet its scope differs from altering paid orders.

### 12.1. Every Link Needs Its Own Evidence

| Link | Evidence source |
|---|---|
| Attacker/caller reaches route | API inventory, auth test, browser workflow |
| Input reaches sink | SAST taint/data flow and sanitized logs/traces |
| Guard fails to block | Code review, negative/positive tests with right session |
| State actually changes | Database snapshot, API readback, audit event |
| Downstream receives event | Message queue test, synthetic email/webhook, transaction log |
| Broader blast radius | Architecture/policy review, A/B/tenant fixtures, no bulk extraction |

Any unverified link must record **unknown condition**. A theoretical attack scenario helps initial triage, yet never replaces operational evidence.

## 13. SAST, DAST, and Business Testing Supply Different Evidence

| Method | Best suited for | Does NOT prove alone |
|---|---|---|
| **Semgrep pattern/taint** | Finding APIs/sinks and suspicious input paths, checking possibly missing guards | Runtime impact, complete permission model |
| **CodeQL data flow** | Interprocedural source–sink, call graphs, and code context | Deployed route, branch actually invoked in environment |
| **OWASP ZAP** | Observing HTTP, headers, sessions, some runtime behaviors | Real data value, business impact, and all roles |
| **API/integration tests** | Verifying owner/tenant, state transitions, and before–after | Every route/branch or production parity |
| **Browser E2E/DevTools** | Verifying XSS/CORS/cookies/CSRF/browser behavior | Backend privileges or system-wide loss from UI alone |
| **Service/data owner review** | Confirming data meaning, processes, and consequences | Technical exploit path without evidence |
| **SRE observability** | Measuring scope and recovery on availability flaws | Actor triggerability from a single metric |

A strong workflow is **SAST finds suspicious paths -> DAST/API tests trigger valid conditions -> data/business owners confirm consequences -> record evidence-backed severity and priority**.

### 13.1. Do Not Count Two Tool Alerts as Two Bugs If Root Cause Is Shared

Semgrep and CodeQL may both flag SQL string building at the same sink; ZAP may note an anomalous response on that route. Triage must link **source–sink, build version, route, input, and guards**, then decide whether it is **one logical finding with multiple occurrences** or distinct flaws. Never sum severities or alert counts to inflate impact.

## 14. Confidence and Evidence Limits

A sound triage record always states **what was seen** and **what was not seen**.

| Evidence tier | Example | Valid conclusion |
|---|---|---|
| **Pattern/config** | Semgrep rule flags `innerHTML` | Code path needs review |
| **Reachability** | Synthetic input appears in DOM | Source reached sink or render zone |
| **Controlled behavior** | User A reads user B's marker | Security bug per oracle within test scope |
| **Persisted outcome** | Field `approved` changed in DB | Confirmed integrity impact |
| **Workflow consequence** | Synthetic shipping/refund job runs against policy | Business consequence verified in lab |

**`0 findings` is not proof of zero impact.** If ZAP stalled at login, CodeQL skipped a module, or Semgrep scanned only JavaScript when the bug is in Java, mark `BLOCKED/NOT_ASSESSED` instead of PASS.

### 14.1. One Response Is Insufficient

For example, `403` might stem from missing CSRF rather than an owner guard; `200` might be an HTML login page; `500` might be a harmless parser error. Determine **status + body + route + actor + state + side effect**. For integrity tests, compare before–after snapshots; for confidentiality, match markers belonging to specific accounts; for availability, observe limits and safe recovery.

## 15. CVSS, CWE, EPSS, and Scanner Labels: Intended Use

When using standardized rating systems, avoid misusing their roles:

- **CWE** describes the **weakness category** (e.g., access control, injection, or data handling), without quantifying business asset impact.
- **CVSS** offers a framework for scoring **technical severity** from defined traits; impact/threat/environmental handling depends on the **CVSS version and policy**. Never fabricate a vector or assign an exact score when prerequisites are missing.
- **EPSS** estimates the probability an identified vulnerability will be exploited in the wild within a model-defined timeframe—**not an impact scale**. Never infer a custom unmapped finding needs its own EPSS.
- **Scanner severity** is a preliminary estimate based on rules and confidence; it does not replace data classification, privileges, and business impact.
- **Business priority** is an operational decision combining impact, exploitability, exposure, evidence, deadlines, and organizational policy.

| Data | What is it for? | Mistake to avoid |
|---|---|---|
| CWE | Tag root-cause taxonomy | Treating CWE ID as a severity score |
| CVSS | Structured technical discussion | Copying alert scores mismatched to context |
| EPSS | Adding real-world exploitation signal where applicable | Treating probability as loss magnitude |
| Verified KEV/active exploitation intel | Identifying urgency per policy | Misassigning a custom finding to an unrelated CVE |
| Data classification | Confirming sensitivity | Treating all JSON as PII |
| Business impact assessment | Evaluating workflow consequences | Using unverified ownerless financial guesses |

**When urgent decisions are needed**, do not wait for a polished score before acting. If DAST confirmed a user reading another tenant's data or executing an unauthorized synthetic payment, that is enough evidence for urgent escalation per policy, even before quantifying exact affected user counts.

## 16. Building an Evidence-Based Priority Matrix

A practical table can rate each dimension as **high/medium/low/unknown**, instead of mechanically adding numbers.

| Dimension | Low (illustrative) | Medium (illustrative) | High (illustrative) |
|---|---|---|---|
| **Data sensitivity** | Public info | Non-private internal data | Sensitive PII/secrets/customer documents |
| **Account/privilege** | No privilege change | Affects one test account | High-impact role/privilege takeover |
| **Business process** | Harmless text display glitch | Reversible workflow flaw | Bypasses critical approval/payment/lockout |
| **Reachability/exposure** | Admin only in isolated environment | Authenticated user | Anonymous Internet or ordinary user on common route |
| **Blast radius** | One test item | Multiple items within one user/tenant | Multiple tenants/services, clearly grounded |
| **Evidence confidence** | Pattern needing review only | Request reaches route, conditions missing | Behavior and side effects verified |

**This is not a standard CVSS formula.** In real operations, organizations set **thresholds and SLAs** per data classification/impact policy. The table guides reviewers to ask the right questions without turning qualitative assessments into false numerical precision.

### 16.1. Why Confidence Is Not "Danger Level"

A finding with high potential impact yet unverified reproduction may need **urgent verification**, not immediate closure or premature confirmation. A finding with small impact and 100% certain evidence does not become higher risk just because confidence is 100%. Record **two separate axes**: *magnitude of impact* and *evidence confidence*, then decide actions.

## 17. Triage Decision Table by Evidence State

| Condition | Reasonable action |
|---|---|
| **Cross-tenant private data leak confirmed** | Escalate per policy, fix/restrict access scope, regression test |
| **Customer-to-admin escalation effective** | Urgent priority per privileges and blast radius, audit related workflows |
| **Suspected root flaw, route undeployed** | Review source, keep SAST finding; do not mark runtime impact confirmed |
| **DAST lacks auth so sees only 401** | Mark BLOCKED for session-dependent tests; fix fixtures/auth workflow |
| **Scanner flags missing header on public page** | Evaluate threat model/defense-in-depth; do not assume data leak |
| **500 response on one test request** | Triage availability/exception path; do not infer service-wide outage |
| **Guard proven to block right data and privileges** | Potential rule false positive, with code/runtime evidence |
| **Data owner hasn't confirmed sensitivity** | NEEDS_REVIEW, assign owner, do not default to Low |
| **Fixed in source, staging still runs old image** | AWAITING_DEPLOYMENT_RETEST, do not conclude runtime fixed |

A triage record needs **owner, timestamp, version, and next step**, not merely a `High` label. Risk management decisions remain governed by organizational process, not auto-finalized by scanners.

## 18. Worked Example 1: Cross-Tenant Read BOLA

**Context:** `GET /api/orders/{id}` on the staging app. Alice belongs to tenant blue and Carol to tenant red. Carol owns synthetic order `order-c` containing marker `SYNTHETIC_ORDER_C`.

### 18.1. Positive and Negative Controls

```http
GET /api/orders/order-c HTTP/1.1
Host: staging.example.test
Authorization: Bearer <SYNTHETIC_TOKEN_CAROL>
Accept: application/json
```

Positive control: Carol reads her own order; data contains marker C.

```http
GET /api/orders/order-c HTTP/1.1
Host: staging.example.test
Authorization: Bearer <SYNTHETIC_TOKEN_ALICE>
Accept: application/json
```

Negative authorization test: Alice **must be denied** per contract (`403` or `404`), and response **must not contain marker C**. If Alice gets `200` with marker C and session/tenant are verified, you have proof of **cross-tenant confidentiality impact**.

### 18.2. Locking Evidence Scope

**Proven:** Alice's account can read **one synthetic record belonging to Carol**, if that was actually observed. **Unproven:** all tenants, all orders, bulk export, or historical loss. To assess potential blast radius, inspect policies/repository queries and routes sharing that guard; no mass ID scanning of real records is needed.

**Priority:** likely very high if customer data is involved and tenant isolation is a key control. Still record `observed_impact` and `potential_impact` separately to avoid overstatement.

## 19. Worked Example 2: Mass Assignment Corrupting Order State

**Context:** Alice may edit only `customerNote` on `order-a` while in `DRAFT`.

```json
{
  "customerNote": "Synthetic delivery note",
  "approved": true,
  "unitPrice": 1
}
```

This is a **staging negative test**, not a production action. To establish impact:

1. Capture snapshot `approved=false`, `unitPrice=250`, `totalAmount=500`, and order status.
2. Verify Alice's token, order ownership, and route schema for the test.
3. Submit variant with the two **unauthorized** fields; split into two tests if isolating cause.
4. Observe HTTP response **and** persisted state after the request.
5. Verify whether synthetic approval/pricing/audit jobs received events.
6. Reset fixture and re-read final state.

If the request returns `200` without persisting `approved/price`, there is no integrity violation from those two fields; still check policy for unknown fields. If the server **saves** both fields and a test job executes an unauthorized workflow, you have proven **integrity impact** and potential **business process impact**.

### 19.1. Do Not Fabricate Financial Loss

One order's price changing in staging does not prove the organization lost a specific dollar amount. During triage, note "price could be altered before invoice generation" if the path holds; estimating financial/revenue impact requires product/finance owner parameters and transaction volume data.

## 20. Worked Example 3: XSS, Session Cookies, and Account Impact

**Context:** CodeQL flags a URL source reaching `innerHTML` on a support page. ZAP notes missing CSP on the route.

| Evidence | Valid conclusion |
|---|---|
| `innerHTML` present in code | Need to inspect source and sanitizer |
| Benign HTML marker appears as DOM node | HTML injection/runtime reachability proven |
| Browser CSP blocks script execution | One guard is effective in that browser/context |
| Session cookie has `HttpOnly` | Reduces direct JS cookie reading; does not eliminate all XSS harm |
| Same-origin request executes with user session | Potential extra impact, depending on authorization and allowed actions |
| Evidence test account's privileges were altered against policy | Only then describe account control impact at the proven level |

**Never declare ATO solely from an `innerHTML` rule or missing CSP.** You must know whether an attacker can deliver input to a victim, whether browsers execute it, what session/role the victim holds, and whether backend guards block account changes.

**Safe testing:** use only benign DOM markers and synthetic accounts; never attempt to steal tokens/cookies or perform privilege modifications outside test-only functions. For severe indicators, use code review and prerequisite modeling to evaluate potential impact rather than causing real harm.

## 21. Worked Example 4: Disruption Potential via Reporting API

**Context:** Semgrep flags an API accepting client `limit` values and passing them into a report query without clear bounds. One probe with a small dataset returns slowly.

Do not yet conclude "DoS". You should:

- Check whether the server enforces `limit` caps, timeouts, quotas, row limits, paging, and rate limits.
- Check which **roles and environments** can call the API; whether caching reduces load.
- Review query complexity and paths to DB/workers for input-driven resource consumption.
- Use integration tests with **small simulated limits**, without overloading shared services.
- Ask SREs to confirm SLOs and impact if a worker/query hangs.

**Classification:** potentially a resource-control finding with `availability impact potential`; record **observed availability impact** only with evidence that legitimate systems/flows are affected within authorized bounds.

## 22. Writing a Complete Impact Record for a Finding

Internal example for BOLA confirmed on synthetic data:

```yaml
finding_id: F-SEC-204
title: Cross-tenant order read via object ID
service: DEVSECOPS_SAST_DAST
environment: isolated-staging
source_commit: "<SOURCE_COMMIT>"
artifact_digest: "sha256:<IMAGE_DIGEST>"
deployment_id: "deploy-staging-204"
rule_sources:
  - tool: CodeQL
    finding_ref: "codeql-occurrence-17"
  - tool: OWASP_ZAP
    finding_ref: "zap-observation-22"
actor:
  id: alice-blue
  tenant: tenant-blue
  role: CUSTOMER
resource:
  id: order-c
  owner: carol-red
  tenant: tenant-red
impact:
  confidentiality: confirmed_for_synthetic_fixture
  integrity: not_assessed
  availability: not_assessed
  account_control: not_demonstrated
  business_process: potential_privacy_and_trust_impact
scope:
  observed: one_cross_tenant_order
  potential: requires_code_and_architecture_review
evidence:
  confidence: confirmed_for_test_context
  reproduction: "approved-test-case/BOLA-01"
  sanitized_report: "evidence/F-SEC-204.json"
triage:
  state: CONFIRMED
  priority: requires_data_owner_and_appsec_decision
  owner: order-service-team
  next_step: "fix owner-and-tenant guard and retest"
```

This is an **illustrative triage schema**, not the default format of Semgrep/CodeQL/ZAP. Fields like `priority` must be updated by the triage system/owner. Never insert tokens, real emails, signed URLs, or raw PII into YAML/reports.

### 22.1. Always Record What Was Not Evaluated

`not_assessed` differs from `no_impact`. A GET test proved a confidentiality failure, yet **does not** permit concluding PATCH/DELETE are safe; those methods require separate tests or reviews. Reporting this way prevents falsely minimizing risk.

## 23. A Minimal API Test with Before–After Oracles

The Python snippet below is **pseudocode** using project-supplied clients/fixtures, not a standalone runnable script. It uses synthetic markers to test data boundaries.

```python
def verify_cross_tenant_isolation(clients, fixtures):
    alice = clients.for_user("alice-blue")
    carol = clients.for_user("carol-red")
    order_c = fixtures.order_for("carol-red")

    # Prove both accounts and the fixture exist.
    alice_me = alice.get("/api/me")
    carol_me = carol.get("/api/me")
    assert alice_me.status_code == 200
    assert carol_me.status_code == 200
    assert alice_me.json()["tenantId"] == "tenant-blue"
    assert carol_me.json()["tenantId"] == "tenant-red"

    expected_marker = fixtures.marker(order_c.id)

    # Positive control: owner can read fixture.
    owner_view = carol.get(f"/api/orders/{order_c.id}")
    assert owner_view.status_code == 200
    assert expected_marker in owner_view.text

    # Negative control: unauthorized actor is denied.
    foreign_view = alice.get(f"/api/orders/{order_c.id}")
    assert foreign_view.status_code == 403  # Or 404 per actual contract.
    assert expected_marker not in foreign_view.text
```

If the negative assertion **fails because Alice receives Carol's marker**, the test reveals a security risk requiring action. If **login fails or the fixture is missing**, the test is `BLOCKED`, not PASSED. When evaluating real apps, use only synthetic fixtures and avoid out-of-scope enumeration.

### 23.1. Results to Store

Record `test_id`, `actor/tenant`, `route/method`, `commit/digest`, `environment`, expected/actual status, matched marker, timestamp, and sanitized request correlation ID. Never store bearer tokens or full response bodies containing customer info.

## 24. Semgrep and CodeQL: What to Inspect to Assess Impact?

### 24.1. Java/Spring Example: Resource-Level Authorization

```java
// Intentionally review-worthy example: no visible owner/tenant check.
@GetMapping("/api/orders/{id}")
ResponseEntity<OrderDto> getOrder(@PathVariable String id) {
    OrderDto order = orderService.findById(id);
    return ResponseEntity.ok(order);
}
```

This snippet is only a **point to inspect**, not proof of a bug, because `orderService.findById` might already enforce permissions via the security context. The reviewer must trace the call down to the repository and policy, check returned fields, and identify executed branches. A proper guard inside the service can make controller-only scanner rules raise false positives.

### 24.2. "Review Entrypoint" Semgrep Rule

```yaml
rules:
  - id: java-review-path-id-lookup
    languages: [java]
    severity: WARNING
    message: Review resource ownership, tenant and response fields.
    patterns:
      - pattern: |
          @GetMapping($PATH)
          $RET $METHOD(@PathVariable String $ID) {
            ...
          }
```

This is an **illustrative rule to prompt review**, not a reliable BOLA detector: real controllers vary in annotations/parameters and method bodies; the rule may miss cases or over-alert depending on AST structure and Semgrep config. **Do not use this rule as evidence confirming impact.** In practice, use framework-aligned rules/queries and actor/owner authorization tests.

```bash
semgrep scan --config rules/review-order-authz.yml \
  --json --output semgrep-authz-review.json .
```

### 24.3. CodeQL: Conditional Sources and Sink Paths

An analysis path to inspect might be:

```text
HTTP path variable id
  -> OrderController.getOrder
  -> OrderService.findById
  -> OrderRepository.findById
  -> OrderDto serialization
```

**CodeQL** helps trace source–sink/call chains when supported by queries and library models; it may miss internal-code guards or filter-enforced authorization. During triage, verify **whether the guard precedes the read**, binds owner/tenant, and whether the response DTO holds sensitive fields. Combine with runtime authorization tests to conclude impact.

## 25. OWASP ZAP and DAST: Clarifying Impact, Not Just Counting Alerts

**OWASP ZAP** helps discover APIs, observe requests/responses, sessions/cookies/headers, and some runtime flaw types. Yet **ZAP Baseline does not generate role/tenant fixtures or understand pricing or order-approval rules**, so it cannot deliver the final business impact assessment on its own.

### 25.1. Controlled DAST Process

1. Define hosts/routes/methods in approved scope, isolated environment, and request limits.
2. Seed synthetic fixtures and authenticate exact users/tenants via `/api/me`.
3. Run **positive controls** to confirm the workflow reaches business logic.
4. Create **negative variations** based on owner/field/state rules, changing few conditions per run.
5. Use ZAP to capture HTTP evidence; use API/browser tests to verify markers and side effects.
6. Reconcile Semgrep/CodeQL code with the deployed version before locking impact.
7. Assign severity/priority, owner, and remediation/retest plan.
8. Redact reports, reset data, and store evidence free of credentials.

```bash
# Illustrative only on approved staging and safe spider paths.
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py -t https://staging.example.test \
  -m 2 -r zap-baseline.html -J zap-baseline.json
```

Baseline runs typically use spidering/passive scanning and **do not prove BOLA, mass assignment, or business consequences**. Even GET-only crawling can trigger side effects on poorly designed apps. Active scans require separate scope approval and load caps. Pin image/rule versions per CI policy for reproducibility.

## 26. Triaging False Positives, False Negatives, and Priority

| Situation | Common wrong conclusion | Proper handling |
|---|---|---|
| CodeQL flags source–sink, yet service has guard | "BOLA proven" | Inspect guard, actor, and DAST authz test |
| ZAP receives `200` when testing user's own ID | "IDOR" | Must use an existing ID owned by another owner/tenant |
| XSS marker appears strictly as text | "Script executes" | Distinguish HTML text, DOM node, and execution |
| API returns `500` for one input | "Critical DoS" | Check scope, stability, and resource behavior |
| DAST finds nothing because login failed | "Zero vulnerabilities" | `BLOCKED`, fix session/test fixtures |
| Finding vanishes after ruleset upgrade/exclude | "Bug fixed" | Inspect version, scope, fingerprint, and retest |
| SAST flags user price entering DB, yet pricing service always recalculates | "Price fraud exists" | Review persisted state and invoice pipeline |
| Endpoint leaks A's marker to Bob | "Just a test string leaked, low impact" | Identify corresponding production data and grounded blast radius |
| Missing CSP on public page | "ATO confirmed" | Must prove injection + session control and impact |

**False positive must rest on a disproven technical assumption.** A finding not reproduced due to missing privileges, missing fixtures, wrong target build, or wrong content type is **BLOCKED/NEEDS_REVIEW**, never automatically false positive.

## 27. Remediation Priority and Stakeholder Roles

Once impact is described, select actions per workflow:

| Role | Responsibility in assessment |
|---|---|
| **AppSec/Security engineer** | Verify flaw, exploit prerequisites, technical severity, propose tests and fixes |
| **Developer/service owner** | Explain code paths, fix root cause, add regression tests |
| **Data owner/privacy** | Classify data, bound exposure scope, handle notification requirements if applicable |
| **Product/business owner** | Identify critical workflows, business consequences, tolerable disruption |
| **SRE/Operations** | Verify runtime config, logs, availability consequences, and mitigation plan |
| **Release/risk owner** | Enforce SLA/gate/exceptions per policy and make release go/no-go decisions |

If a finding affects real data/accounts outside test environments, **do not expand testing to prove more**. Escalate to the approved incident response/triage workflow, preserve minimal evidence, and restrict access.

### 27.1. Practical Action Sequence

```mermaid
flowchart TD
    A["Finding ingested"] --> B["Verify exact commit/build/env/scope"]
    B --> C["Classify data/account/business asset"]
    C --> D["Establish hypothesized impact + confidence"]
    D --> E{"Confirmed evidence and urgent risk?"}
    E -- "Yes" --> F["Escalate + containment per policy"]
    E -- "No" --> G["Assign missing tests/reviews"]
    F --> H["Fix root cause + regression"]
    G --> H
    H --> I["Retest on build containing fix"]
    I --> J["Reconcile impact, residual risk, and release gate"]
```

A "merged fix" does not equal "runtime fixed". Link commit, artifact digest, deployment, and retest. Never mark a ticket DONE merely because the finding disappeared from a scan of a different build.

## 28. CI/CD: Blocking High-Impact Bugs Without False Greens

Pipelines should separate **identity/coverage gates** from **risk gates**:

| Gate | Requirement | Result on failure |
|---|---|---|
| **Build identity** | SAST/DAST bound to exact commit, image digest, and deployment | `BLOCKED` for decisions on target artifact |
| **Scan coverage** | Target modules/routes/roles/tenants were actually reached | `INCOMPLETE/NOT_ASSESSED` |
| **Fixture/auth** | Test accounts, data, and sessions verified | `BLOCKED` |
| **Technical finding** | Alerts triaged with confidence and source–sink/HTTP evidence | `NEEDS_REVIEW` if lacking basis |
| **Data/account/business impact** | Owners confirmed classification/critical processes per policy | `NEEDS_REVIEW` or maintain conservative priority |
| **Critical security risk** | Zero confirmed blocking flaws or valid approved exceptions | `FAIL` if blocking flaws remain |
| **Fix verification** | Retested on fixed build with proper oracle | `AWAITING_RETEST` instead of closing |

### 28.1. Reference Pipeline Flow

```yaml
# Pipeline pseudocode for discussion; NOT valid CI provider syntax.
workflow: triage-impact-gate
stages:
  - name: sast
    tools: [Semgrep, CodeQL]
    outputs: [source_commit, ruleset_version, sarif_reports]
  - name: deploy_staging
    require_image_digest_verified: true
    outputs: [image_digest, deployment_id, config_revision]
  - name: dast
    tools: [OWASP_ZAP, api_authorization_tests]
    require_auth_preflight: true
    data: synthetic_only
    outputs: [dast_report, route_coverage, observed_outcomes]
  - name: triage
    require_asset_and_impact_classification: true
    require_finding_confidence: true
    decision_states: [PASS, FAIL, NEEDS_REVIEW, BLOCKED]
  - name: release_gate
    require_identity_and_coverage: true
    fail_on_unaccepted_blocking_findings: true
```

**Do not use this YAML as a runnable workflow**; real CI systems must define explicit steps, secrets, permissions, and assertions. A triage ticket lacking data owner/impact confirmation must not be downgraded to `Low` to avoid blocking a release; use the organization's escalation/exception process.

## 29. Practice Exercise: Prioritizing Three Different Findings

A hypothetical staging test team records:

```text
F1 — Read BOLA on order
  Actor: alice-blue / CUSTOMER
  Resource: order-c / tenant-red / owner carol-red
  Observation: API returns 200 and marker SYNTHETIC_ORDER_C.
  Unknown: bulk ID querying capability unverified.

F2 — Mass assignment
  Actor: alice-blue / CUSTOMER
  Payload: {"customerNote":"Test","approved":true}
  Observation: API returns 200, yet response omits approved.
  Unknown: database and audit/events not yet inspected.

F3 — Cookie lacks HttpOnly
  Actor: anonymous on public catalog page
  Observation: cookie preference_theme lacks HttpOnly.
  Additional observation: separate session cookie has HttpOnly/Secure.
  Unknown: whether preference_theme is used in authorization or holds secrets.
```

### 29.1. Questions

1. For F1, what is the **proven impact**? Can you claim all tenants are exposed?
2. For F2, why can't you conclude `approved` was fixed based on a `200` response?
3. For F3, what must you know before scoring it as high account risk?
4. Build an impact table (`C/I/A`, account impact, business impact, confidence, and next action) for F1–F3.
5. Choose which finding to investigate/fix first **based on current evidence**, and explain why.
6. Propose three negative/positive controls on staging with synthetic fixtures to confirm.
7. If F2 actually persisted `approved=true` in the DB and triggered a mock approval workflow, how would priority change?
8. Identify missing evidence before closing findings or confirming retest on the fixed build.

### 29.2. Solution Guide

| Finding | Observed impact | Potential impact | Confidence | Action |
|---|---|---|---|---|
| **F1** | Cross-tenant marker leaked via API; **confidentiality breach** in fixture | Possibly many orders/tenants if guard is shared, **unproven** | High for verified test case | Escalate/fix owner–tenant guard and review blast radius |
| **F2** | No integrity violation proven yet | Could bypass approval if field is persisted | Insufficient | Snapshot DB/audit/events, isolate tests per field |
| **F3** | Preference cookie lacks HttpOnly | Check whether it serves a sensitive function | High for missing flag, low for account impact | Verify cookie purpose and required defenses |

**Interim order:** F1 has confirmed evidence of cross-tenant data violation and needs immediate handling. F2 carries potentially high business risk yet lacks snapshots, needing rapid verification so an integrity flaw is not missed. F3 shows no login-session impact from the given details. If F2 is confirmed to alter approval state, priority must be reassessed per critical business workflow rules.

## 30. Gherkin for Impact Classification and Post-Fix Verification

```gherkin
Feature: Security impact assessment across data, accounts, and business operations

  Scenario: Do not disclose orders across two tenants
    Given Carol has order-c with synthetic marker in tenant red
    And Alice in tenant blue has a valid CUSTOMER session
    When Alice requests order-c via the API
    Then the API denies per owner and tenant policy
    And the response does not contain Carol's private marker

  Scenario: Prevent customers from self-approving orders
    Given Alice's order-a has approved false
    And the profile/order edit API allows updating only customerNote
    When Alice sends a body adding approved true
    Then the system rejects or ignores the field per contract
    And approved remains false in the database
    And no approval event is emitted

  Scenario: Do not equate missing tests with zero impact
    Given DAST requires a CUSTOMER role account to test orders
    And login preflight fails
    When the scan finds zero findings on the order API
    Then the test is marked BLOCKED
    And impact is not automatically classified as no-impact

  Scenario: Retest must run against the exact build containing the fix
    Given the developer fixed the guard in commit c2
    And CI built image digest d2 from commit c2
    And staging verified the deployment currently runs d2
    When cross-tenant tests rerun with fixtures A and C
    Then the report links finding, c2, d2, and scan run
    And authorization outcomes are verified before closing the finding
```

To execute in practice, each Given/When/Then needs an API client, fixtures, auth context, database/test-side audit oracle, and environment manifest. Never use real data or run out-of-scope side-effect tests to "prove" impact scale.

## 31. Short Report Template for Stakeholder Communication

A good triage report is not just for security engineers. Product owners and service owners must understand **what was seen, what could happen, how certain it is, and what decision is required**.

| Item | Example information to report |
|---|---|
| **Issue** | "Ordinary user can read another tenant's order by ID" |
| **Evidence** | "Staging build d2; Alice read Carol's test marker via GET order-c" |
| **Data impact** | "Cross-tenant confidentiality confirmed in fixture; broader scope unverified" |
| **Account impact** | "No privilege escalation/account takeover proven in this test" |
| **Business impact** | "Could violate customer data isolation commitments; owner to confirm classification" |
| **Confidence** | "High for observed behavior; medium/unknown for blast radius" |
| **Action** | "Fix owner/tenant guard, audit shared routes, retest, and verify env" |
| **Owner and deadline** | "Order Service + AppSec; deadline per severity policy" |

**Never include raw PII or tokens in tickets.** For confirmed findings, record source/build, endpoint pattern, role/tenant fixture, assertions, and sanitized evidence links so stakeholders can verify without needing access to sensitive data.

## 32. Checklist Before Deciding Severity and Priority

- [ ] Identified finding/rule ID, route/file, and exact build/commit/environment.
- [ ] Distinguished **finding, vulnerability, exploitability, impact, severity, priority, and confidence**.
- [ ] Obtained data/system/business owner confirmation of sensitive assets rather than guessing from field names.
- [ ] Assessed **confidentiality, integrity, and availability** separately and recorded `not_assessed` where evidence is missing.
- [ ] Recorded **data impact** by type, sensitivity, scope, owner, and tenant boundaries.
- [ ] Recorded **account impact** by session, role, effective privileges, and account-control capability.
- [ ] Recorded **business impact** by workflow, state, side effects, and recoverability.
- [ ] Separated **observed** impact from **plausible** impact and blast-radius hypotheses.
- [ ] Identified attacker/actor, required privileges, victim interaction, and reachability.
- [ ] Included positive controls for valid requests; never treated `401/403/422` from missing fixtures as proof of safety.
- [ ] Captured before–after state when assessing integrity, not just response body/status.
- [ ] Used synthetic markers and A/B/tenant test accounts to evaluate confidentiality safely.
- [ ] Availability tests stay within load scope; resource caps and SRE review in place.
- [ ] Reconciled Semgrep/CodeQL SAST flows with runtime DAST/ZAP at the exact commit/digest.
- [ ] Did not double-count a single root cause across multiple scanners.
- [ ] Used CVSS/CWE/EPSS for their proper purposes; did not treat tool names/scores as automatic business impact.
- [ ] Documented confidence and reasons when lacking data scope, exploitability, or workflow info.
- [ ] False positives backed by evidence of wrong assumptions; blocked tests never marked false positive.
- [ ] Assigned owner, priority, action, time-bounded exceptions, and policy-based release decisions.
- [ ] Post-fix regression tests executed on **verified artifact and environment**.
- [ ] Reports/CI artifacts redacted credentials, tokens, signed URLs, and personal data.
- [ ] `FAIL/NEEDS_REVIEW/BLOCKED/NOT_ASSESSED` cases are never auto-converted to `PASS`.

## 33. Summary

**Assessing impact on data, accounts, and business operations** bridges technical alerts and **evidence-backed security decisions**. Identify assets and trust boundaries, separate the three **confidentiality–integrity–availability** dimensions, examine accounts/roles/tenants and business workflows, then clearly separate **observed consequences, substantiated unverified consequences, and evidence gaps**.

In **DEVSECOPS_SAST_DAST**, **Semgrep/CodeQL** help locate source–sink paths and inspectable guards; **OWASP ZAP and API/browser tests** in **authorized environments with synthetic data** verify runtime behavior. A finding can only be prioritized accurately when you know **who can do what, to which asset, in which build/environment, under which preconditions, and what consequences have proof**. Embed identity, coverage, impact triage, regression, and release gate checks into CI/CD so "zero remaining alerts" is never mistaken for "zero remaining risk".
