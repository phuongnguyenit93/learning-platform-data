# Assessing Exposure, Reachability, and Exploitation Prerequisites

## 1. When a Critical Alert Is Not Necessarily the First Risk to Fix

A development team receives three results from the same staging deployment. Semgrep flags an untrusted data path to an SQL query operation inside a worker that runs only when importing partner data. CodeQL warns about a missing authorization check when looking up orders by ID on a public API. ZAP finds a missing protective header on the login page response; meanwhile, a controlled A/B account test confirms that user B can read A's order.

Sorting solely by each tool's `Critical/High/Medium` label can cause the team to fix items in the wrong order or mistakenly close an important alert because it "could not be reproduced". To decide accurately, you need to answer:

- **Exposure:** in which environment is the component present, over which network or data surface is it exposed, and who can interact with it?
- **Reachability:** from an actor's position and privileges, can requests/inputs actually reach the **affected code path or resource**?
- **Exploitation prerequisites:** to cause a policy-violating impact, what privileges, state, data, user actions, or technical conditions are still required?
- **Impact and confidence:** if conditions are satisfied, what is the confidentiality/integrity/availability impact, and how far has evidence been verified?

This lesson belongs to the **Triage and Prioritization** chapter of the **DEVSECOPS_SAST_DAST** module. The module teaches how to distinguish **SAST** from **DAST**, use tools such as **Semgrep, CodeQL, and OWASP ZAP**, read and verify results, handle false alarms, and bring checks into CI/CD. In this lesson, the goal is not "guessing a risk score" but **building a defensible assessment that states assumptions clearly and updates when new evidence arrives**.

### Learning Outcomes

After this lesson, learners will be able to:

1. Distinguish exposure, network reachability, route reachability, code-path reachability, exploitability, impact, and confidence.
2. Map trust boundaries from actor to API/gateway/worker and the vulnerable point.
3. Use SAST, DAST, configuration inventories, and logs to assess execution paths without inferring from a single HTTP status code.
4. List **required conditions**, **verified conditions**, **unknown conditions**, and **independent mitigations**.
5. Verify safely on staging using test accounts/fixtures, positive controls, negative controls, and request IDs.
6. Prioritize by impact, exposure, evidence, and time-to-impact without equating scanner severity with remediation decisions.
7. Properly document false positive, false negative, not covered, risk accepted, and residual risk.
8. Establish re-evaluation triggers when routes, WAFs, feature flags, permissions, dependencies, or deployments change.

## 2. Six Concepts That Must Be Kept Separate

| Concept | Core question | Example | Does not equal |
|---|---|---|---|
| **Exposure** | From which zone and by what actor types can the affected surface be reached? | Internet API, VPN-only API, or internal worker. | Does not prove the flaw can be triggered. |
| **Network reachability** | Is there a network/DNS/TLS path to the relevant entrypoint? | Connecting to staging gateway over port 443. | Does not prove the backend handler received the request. |
| **Route/handler reachability** | Can the right method/route be invoked and pass auth/gateway to the handler? | `GET /orders/{id}` returns JSON from the service. | Uncertain whether the buggy branch executed. |
| **Code/data-flow reachability** | Can data or calls reach the vulnerable sink/branch? | Input flows controller -> service -> SQL sink. | Insufficient alone to prove successful exploitation. |
| **Exploitability** | Can the actor satisfy prerequisites and cause policy-violating impact? | Customer B uses fixture A's ID and receives A's data. | Does not automatically determine total loss scale. |
| **Impact** | Consequence if exploitation succeeds? | Cross-tenant record leak, modified transaction, service disruption. | Not likelihood or attack frequency. |

**Conclusion confidence** is a separate property of **evidence**, not a category of impact. A vulnerability untested because a scanner lacked credentials **does not automatically become low risk**; it requires an insufficient-evidence label along with a testing plan.

### 2.1. "Reachable" Also Has Multiple Levels

```mermaid
flowchart TD
    A["Actor from defined position"] --> B{"DNS, route, port, TLS?"}
    B -- "No" --> Z1["Not reachable via evaluated path"]
    B -- "Yes" --> C{"Gateway/WAF/auth allows through?"}
    C -- "No" --> Z2["Reached edge; did not reach handler"]
    C -- "Yes" --> D{"Method/handler/feature flag enabled?"}
    D -- "No" --> Z3["Code path not reached under these conditions"]
    D -- "Yes" --> E{"Input/operation reaches flagged branch or sink?"}
    E -- "No" --> Z4["Handler reached, sink not reached"]
    E -- "Yes" --> F{"Exploitation prerequisites satisfied?"}
    F -- "No or unclear" --> Z5["Assess prerequisites"]
    F -- "Yes" --> G["Assess impact and policy violation evidence"]
```

A single check might verify reachability only at the **edge**, not at the **sink**. When reporting, state explicitly which level is confirmed and which remains an assumption.

## 3. Assessment Context: Environment, Build, and Actor

### 3.1. Locking a Finding's Context

The same snippet can carry different exposure when running locally, on staging, or in production. Minimum record:

```text
Finding: AUTHZ-ORDER-017
Build/commit: orders-demo-17
Environment: staging / production
Entrypoint: https://staging.example.test/api/v1/orders/{id}
Service/route: gateway -> orders-service -> getOrder
Actor: unauthenticated / customer / staff / service identity
Asset: Order, tenant-bound
Finding type: object authorization
Policy: caller can view own orders only
Evidence timestamp: 2026-12-07T00:00:00Z (illustrative)
```

Timestamps and builds here are **illustrative mock data**, not verified facts about a real system.

### 3.2. Foundational Questions

1. **Which environments are actually affected?** Is the flawed source code present in the production image? Are configs/profiles different?
2. **Who is the actor?** Anonymous Internet user, logged-in customer, VPN user, integration partner, staff member, job/service identity?
3. **Actor's starting privileges?** No account needed, self-registration allowed, approval needed, admin, or third-party credentials?
4. **What assets sit behind it?** Customer data, secrets, transaction functions, high-IAM-privilege workers, admin systems?
5. **At what layers is the entrypoint protected?** CDN/WAF, gateway, mTLS, network policy, authentication, authorization, egress?
6. **What conditions gate the code branch?** Feature flags, file types, queue events, business state, dependency versions, parser settings?

A triage missing build or entrypoint details can mislead decisions—such as declaring "not exposed" from staging when production has a different public gateway.

## 4. Mapping Exposure Along Trust Boundaries

### 4.1. Common Access Zones

| Zone | Example | What to verify |
|---|---|---|
| Public Internet | Public API via CDN/gateway | Active DNS, TLS, host/port, auth, route, rate limits, and WAF policies. |
| Partner network | Partner-only API with mTLS and allowlist | Who receives certs/source IPs; can partners forward user input? |
| VPN/corporate network | Admin console only from corp network | VPN membership, MFA, split tunneling, public bypasses, and effective account privileges. |
| Private VPC/Kubernetes | Service-to-service endpoint | Namespace/network policies, IAM, service identities, and whether other services can call it. |
| Batch/queue worker | No public HTTP entrypoint | Who can enqueue messages/files/jobs processed by the worker? |
| Client asset | JavaScript bundles/source maps/public object storage | Who can download the files; do they hold secrets or only public code? |
| Logs/telemetry | APM, log aggregation, object storage reports | Who can view them, retention, sensitive data, downstream sharing? |

**"Internal only" does not mean "zero risk".** An internal service may process Internet-sourced data passed via another API or queue; a compromised employee account can hit it. Trace both **data flows** and **direct network paths**.

### 4.2. Tracing the Path from Actor to Asset

```mermaid
flowchart LR
    U["Customer / partner / staff"] --> C["CDN + WAF"]
    C --> G["API Gateway + Authentication"]
    G --> S["Orders Service + Authorization"]
    S --> D[("Tenant-bound database")]
    G --> Q["Queue: import jobs"]
    Q --> W["Worker + privileged client"]
    W --> X["Remote endpoint / internal dependency"]
    V["VPN staff"] --> A["Admin gateway"]
    A --> S
```

For an alert inside a worker, ask: **who can push data into the queue**, not just "does the worker have a public IP?". For an API alert, verify routes actually reach **the exact service and branch**.

### 4.3. Exposure Changes Over Time

Exposure is a deployment state that can shift when:

- Adding a gateway route or toggling a feature flag.
- Opening a subnet/VPN or editing security groups/network policies.
- Deploying a new build with different controllers or libraries.
- Changing public DNS, CDN, reverse proxy, or WAF rules.
- Releasing a new container/worker consuming the same queue.
- Promoting data from staging to production or enabling partner integrations.

Store **point-in-time assessment evidence** and set triggers to recheck whenever the surface changes.

## 5. Data Exposure Differs from Endpoint Exposure

A public API does not automatically expose sensitive data. Conversely, a private endpoint or log accessed by a small group can still hold highly sensitive credentials.

| Surface | Analytical focus |
|---|---|
| Public read-only catalog endpoint | May be an intended feature; input bug impact is lower than account data, yet injection/rate-limit risks remain. |
| Authenticated account-management API | Internet-facing, yet principal must sign in; consider account creation and scope. |
| API response containing secret fields | Exposes data if the recipient is unauthorized, even when route/auth works. |
| VPN-only debug route | Narrower network exposure than Internet; impact can still be severe if returning credentials/config. |
| Secret in logs | Evaluate log viewers, vendor exports, retention, and downstream permissions. |
| Static asset containing private key | If browsers can download it, the secret has crossed the trust boundary; no backend route access needed. |
| Scheduled-job-only worker | Exposed via inputs/job authors/queue permissions; do not evaluate by URL alone. |

Good triage separates **access surface** from **exposed assets and privileges**.

## 6. Properly Verifying Network and Route Reachability

### 6.1. An HTTP Chain Can Be Blocked at Many Layers

```text
Client -> DNS -> TCP/TLS -> CDN/WAF -> API Gateway -> Auth
       -> Route handler -> Business branch -> Vulnerable operation
```

| Observation | Supported conclusion | What remains unproven |
|---|---|---|
| DNS does not resolve from runner | Runner lacks an appropriate DNS route. | Service does not exist or nobody else can reach it. |
| TCP timeout | Network path from scanner location failed. | No path exists from another actor zone. |
| `302` to login | Request reached routing/login layer. | Reached the protected handler. |
| `401` | Missing/invalid auth per responding layer. | Object authorization was checked. |
| `403` from WAF | WAF blocked request at edge. | Backend is safe against equivalent input. |
| `404` | Route/object not found or hidden by policy. | Affected code is definitely not deployed. |
| `200 text/html` | HTML response returned, possibly SPA fallback. | Target JSON API or code path ran. |
| `200 application/json` | JSON response returned. | Data belongs to caller, sink reached, or zero side effects. |
| `429` | Rate limit/bot policy intervened. | No bug exists or scanner could bypass rate limit. |
| `502/504` | Upstream connection error or timeout. | Cause lies in the flagged code path. |

Distinguishing **network reachable**, **gateway reachable**, **handler reached**, and **vulnerable branch executed** prevents misclosing findings from status codes alone.

### 6.2. A Safe Smoke Test

In authorized staging, use a read URL without side effects to verify **connectivity**, without attack payloads:

```bash
# Staging only and in-scope read endpoint.
# TEST_TOKEN_A is a test token retrieved from secret manager/test harness.
curl --silent --show-error \
  --header "Authorization: Bearer $TEST_TOKEN_A" \
  --header "Accept: application/json" \
  --header "X-Request-ID: lab-exposure-003" \
  "https://staging.example.test/api/v1/orders/ORD-A-17"
```

If the test returns `200` JSON for the proper owner and service traces confirm the handler, you have evidence that **this GET path is reachable by User A**. It **does not prove** an injection finding, BOLA, or that every API branch is reachable.

Do not write raw tokens/cookies into logs or tickets. Never call out-of-scope endpoints or substitute real customer IDs to test reachability.

### 6.3. Reconciling Three Observation Points

- **ZAP/Browser:** requests and responses seen by the client.
- **Gateway/WAF:** routes, challenges, blocks/rate limits, upstream targets, and request IDs.
- **Service/application:** actual executed handler, decoded principal, and entered logic branches.

When the three sources conflict, clarify the **origin of the response** before judging risk.

## 7. Code-Path Reachability: What Path Does SAST Report?

SAST may spot a suspicious sink in source, yet triage must determine whether a valid execution path leads to that sink from **actor-controlled input**.

### 7.1. Java/Spring Source-to-Sink Illustration

```java
@RestController
class OrdersSearchController {
    private final JdbcTemplate jdbc;

    OrdersSearchController(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @GetMapping("/api/v1/orders/search")
    List<Map<String, Object>> search(@RequestParam String keyword) {
        // INTENTIONALLY UNSAFE: concatenates input directly into SQL.
        String sql = "SELECT id FROM orders WHERE title = '" + keyword + "'";
        return jdbc.queryForList(sql);
    }
}
```

From this illustrative code, a SAST finding might indicate:

```text
@ReqParam keyword    [untrusted source]
       |
       v
String concatenation [propagation]
       |
       v
JdbcTemplate query   [SQL sink]
```

Before prioritizing, verify:

1. Is the controller included in the **deployed artifact**?
2. Is the route exposed by the gateway, and gated by which roles/tenants/feature flags?
3. Does `keyword` reach the SQL construction under normal conditions?
4. Is there an intermediate service/policy omitted from the snippet?
5. What privileges does the DB user hold, and what data could be affected?
6. Does a WAF/query guard or network boundary block the request path from the evaluated actor?
7. Did Semgrep/CodeQL genuinely trace source -> sink, or merely match a function name pattern?

**Root-cause remediation** via parameterized queries and proper authorization remains far more durable than relying solely on a WAF. A network path blocked in staging does not prove this code is harmless when the route is enabled elsewhere.

### 7.2. Code Reachability Table

| Question | Preferred evidence |
|---|---|
| Does the code exist in the repository? | Source path, commit, rule/query, and build scope. |
| Is the code in the running build? | Build manifest/image digest, dependency tree, matching bytecode/artifact mapping. |
| Can the function be invoked? | Controller mappings, call graphs, job handlers, event consumers, feature flags. |
| Is the input actor-controlled? | Taint/path traces, API contracts, and source input tests. |
| Does input pass validation/normalization? | Validator implementation, unit corpus, service policy. |
| Does the sink execute in the workflow? | Service traces, instrumented test harness, or appropriate runtime evidence. |
| What permissions/impact does the sink carry? | DB role, IAM, resource scope, outbound egress, and object access. |

A method in a vulnerable library **is not automatically invoked merely because the library is in the dependency graph**. Conversely, lacking proof of invocation is insufficient to close a finding if tracing/inventory fails to cover workers or the right build.

## 8. Reachability of Dependencies and Third-Party Code

A CVE in a dependency can affect systems differently depending on:

- Which version is actually packaged and loaded at runtime.
- Whether the affected class/module/function is actually used.
- Whether external-actor input can reach the vulnerable functionality.
- Enabled/disabled feature settings, parser modes, protocols, or decoders.
- Process privileges when the function executes.
- Whether the dependency is build/test-only or present at runtime.
- Network/identity boundaries between the input source and the package.

### 8.1. Four Tracking States

| State | Meaning | Action |
|---|---|---|
| **PRESENT_ONLY** | Package/version is present; unknown whether affected function runs. | Cross-check advisory, artifact, and usage. |
| **FUNCTION_USED** | Application calls the referenced functionality. | Verify inputs and preconditions. |
| **ATTACKER_INPUT_REACHES** | Proven untrusted input can reach the affected function. | Prioritize review and safe testing per policy. |
| **IMPACT_VERIFIED** | Evidence of policy-violating behavior in lab. | Handle according to verified impact and scope. |

These are **illustrative internal labels**, not standard statuses across all scanners/SBOMs. An "unreachable" result from a call-graph analyzer may miss dynamic dispatch, reflection, deserialization, plugin loading, or cross-language calls. Therefore, record **confidence and model limits**.

### 8.2. When Reachability Cannot Be Proven

Never convert `UNKNOWN` into `NOT_AFFECTED`. Mark **needs investigation**, elevate priority per potential impact, or apply safe patches/isolation while verifying—especially if the component holds high privileges.

## 9. Exploitation Prerequisites: The Doors That Must Still Open

"Bug exists in code" and "actor can cause impact" are two separate questions. A helpful triage template:

```text
Actor capability
  + Entry point access
  + Required authentication / role
  + Required input control
  + Required business/application state
  + Technical conditions (parser, dependency, configuration)
  + Effective route to affected operation
  => Possibility of policy-violating behavior
```

### 9.1. Classifying Prerequisites by Controllability

| Prerequisite | Example | Who controls / needs clarification |
|---|---|---|
| **Authentication** | Customer account vs. Admin required? | Can outsiders self-register? Is approval required? |
| **Privileges** | Needs `orders.write` scope or project admin rights? | Valid token may still be scoped by object/tenant. |
| **User interaction** | Victim must open a page or view a file? | Must another user be tricked/navigated? |
| **Attacker-controlled input** | URL, JSON body, file upload, webhook message, query. | Can the actor actually put values into the sink? |
| **Application state** | Order in draft status, import feature enabled. | Does this state exist or can it be legitimately created? |
| **Timing/race** | Two concurrent updates, queue retries, or stale cache. | Stability and reproducibility of the condition. |
| **Environment/config** | Parser bug only under specific version/option. | True in the running build? |
| **Third-party action** | Partner or staff must import a file. | Can outsiders indirectly influence the file? |
| **Network access** | Must enter via VPN, subnet, or specific egress path. | Reliably restricted by firewall/mTLS/identity? |

Distinguish prerequisites **required by design** from conditions occurring incidentally during one test run. For instance, a request blocked by a WAF during a scan does not mean every legitimate use of that feature is blocked.

### 9.2. A Prerequisites Form

```yaml
# Internal pseudodata; not ZAP/CodeQL schema.
prerequisites:
  actor: customer-test
  authentication: "required, self-registration available in this lab"
  required_role: "SCOPE_orders.read"
  input_control: "orderId path variable"
  application_state: "an existing order owned by another test user"
  network_access: "public gateway"
  user_interaction: "none in this tested case"
  implementation_dependency: "owner check on repository lookup"
  evidence:
    authentication: VERIFIED
    input_control: VERIFIED
    application_state: VERIFIED
    backend_reached: VERIFIED
    owner_violation: VERIFIED
```

Example values apply only to the **lab**. Accurate assessment must bind to policy and test accounts; never assume self-registration exists in production.

## 10. Do Not Equate Difficult Conditions with Zero Exploitability

A vulnerability requiring admin rights may have fewer direct external attackers than an anonymous flaw. Still:

- Admin privileges can be abused by insiders or compromised from another account.
- An admin feature might process **indirect input** submitted by customers via queues/files.
- Self-registered accounts may be "authenticated" while representing a low practical barrier.
- A partner-only endpoint may serve **multiple partners** with varying trust levels.
- A rare race condition does not mean low impact.
- A feature disabled in staging might be enabled in production or about to launch next release.

### 10.1. Example of Indirect Input Dependency

```mermaid
flowchart LR
    U["Customer uploads file"] --> API["Public upload API"]
    API --> Q["Team-managed queue"]
    Q --> W["Internal parser worker"]
    W --> P["Library with finding"]
    P --> DB[("Data store")]
```

The worker opens no public listener, yet **untrusted files still flow from the Internet to the parser**. Triage looking only at the worker's firewall underestimates reachability; trace **indirect data flows** and transformation steps.

## 11. Role of WAF, Gateway, and Compensating Controls

### 11.1. Root-Cause Fix Differs from Compensating Control

| Layer | Example | What can it do? | What does it NOT prove? |
|---|---|---|---|
| **Code fix** | Parameterized query, owner check at repository. | Directly eliminates or bounds root cause. | Not proven properly deployed without regression tests. |
| **WAF rule** | Blocks suspicious request patterns. | Reduces exposure for traffic traversing the WAF. | Does not prove backend code lacks the flaw. |
| **Gateway authorization** | Validates token/scope before service. | Blocks some actors/operations. | Does not automatically enforce object-level BOLA checks. |
| **Network ACL/VPN** | Allows only specific source subnets. | Restricts actors with direct connectivity. | Does not stop actors on valid subnets or inputs via other services. |
| **Egress allowlist** | Worker connects only to approved destinations. | Limits outbound SSRF impact. | Does not fix URL validation, DNS/redirects, or all routes. |
| **Read-only IAM/DB user** | Restricts data writes. | Reduces ability to alter state. | Does not prevent read leaks or disruption. |
| **Feature flag off** | Disables affected call path. | Can render branch unreachable while off. | Does not guarantee flag isn't turned on elsewhere. |
| **Rate limiting** | Throttles requests per actor. | Reduces load and some iterative attacks. | Does not remove logic bugs triggerable in a single request. |

Compensating controls should record **actual enforcement state, owner, scope, and verification method**. Never accept "behind a WAF" as a reason to close all input findings.

### 11.2. Checking Where Traffic Stops Without Trying to Bypass

When ZAP sends an authorized test request and gets `403`, cross-check:

1. Did the WAF log a block rule ID for that exact request ID?
2. Did the gateway forward the request to the service?
3. Do service logs/traces prove the handler did not run? Is logging sampled?
4. Does the rule apply to every exposed host, method, path, and protocol?
5. Is there another **authorized** route in inventory bypassing that blocking layer?
6. Does another internal/queue flow feed the same input into the sink?

If unclear, conclude **"WAF blocked tested case; backend exploitability not yet verified"**, not "finding false positive".

## 12. Principles for Verifying Without Out-of-Scope Impact

### 12.1. Before Testing

- Use **staging/lab** with explicit authorization and time window.
- Prepare accounts A/B, roles, tenants, and synthetic resources with known owners.
- Document expected policy (allow/deny) and business state.
- Confirm tools, requests/second, timeouts, and side-effect limits.
- Never place real credentials in logs, HARs, ZAP sessions, or CI artifacts.
- For write operations, ensure transactions/cleanup and owner observation.
- For outbound callbacks, use only team-owned collectors.
- For out-of-scope systems (IdP, payments, partners), do not active-scan without approval.

### 12.2. During Testing

**Use positive controls:** an authorized actor accesses a valid fixture. **Use negative controls:** an unauthorized actor tests a known fixture per policy. Change **only one condition** at a time so results clearly map to role, object, state, or route.

You do not need to prove issues by taking over accounts, reading real data, or disrupting services. Many BOLA/config bugs can be verified using responses and logs on **test data**. If unexpected side effects occur, stop and coordinate with the owner.

### 12.3. After Testing

- Correlate responses with gateway/service logs and fixture readbacks.
- Record evidence stripped of sensitive data; never print raw tokens.
- Clean up jobs, data fixtures, callback messages, and test files.
- Clearly state what was proven and **what was not tested**.
- If test setup failed, classify as **SCAN_ERROR/NOT_COVERED**, not "not exploitable".

## 13. Evidence Scale for Reachability and Exploitability

To avoid vague claims, use an internal scale:

| Level | Evidence | Interpretation |
|---|---|---|
| **E0 — scanner signal** | Semgrep/CodeQL/ZAP/SCA reports pattern/CVE. | Needs investigation; runtime path unverified. |
| **E1 — artifact/config matched** | Confirmed code/dependency and effective config exist in deployment. | Surface conditions exist; actor reach unproven. |
| **E2 — edge or input reachability** | Request/input path to gateway or queue confirmed. | Uncertain whether handler/sink executed. |
| **E3 — affected operation reached** | Service trace/test proves flagged branch or affected function ran with valid test input. | Does not automatically prove security violation. |
| **E4 — policy-violating behavior verified** | Policy-violating behavior reproduced on lab fixture and reconciled. | Confirmed finding for tested case; broader impact still needs analysis. |

This is a **reference governance scale**, not severity or CVSS. Do not force every finding to E4 through exploitation: a secret exposed in a frontend bundle is verified via artifact inspection; weak TLS configuration is verified via handshake policy; a severe vulnerability may need priority patching without running an exploit test.

### 13.1. Confidence Must Be Recorded Per Claim

You can record:

```text
Version affected in deployed artifact: HIGH confidence
Public route exposed: HIGH confidence
Attacker input reaches affected function: MEDIUM confidence
Exploitability with ordinary customer role: UNKNOWN
Potential impact on confidential data: HIGH if condition met
Observed malicious exploitation: NOT ASSESSED
```

Never turn `UNKNOWN` into "Low" just for lack of data. A good report identifies **which evidence is missing** so teams can target getting it.

## 14. From Exploitability to Real-World Impact

### 14.1. Three Core Impact Dimensions

- **Confidentiality:** can PII, customer records, API secrets, or multi-tenant data be read?
- **Integrity:** can owners, permissions, orders, prices, transactions, or operations be modified against policy?
- **Availability:** can workers be saturated, data lost, widespread errors triggered, or essential features disrupted?

Assess **blast radius**: one test user and one object prove one flawed case, yet do not prove every object is exposed. Evaluate scope through permission design, queries, segmentation, and affected data; distinguish **observed impact** from **substantiated potential impact**.

### 14.2. Never Ignore the Privileges of the Affected Component

| Component | If impacted, what to ask |
|---|---|
| Frontend bundle | Does it contain real secrets or server-only data? |
| Customer API | Are data/operations scoped by principal/tenant? |
| Admin API | Does the actor need admin rights? Where can admin be granted? |
| Import worker | Does it read untrusted files? Does the process hold high credential/IAM/DB rights? |
| Notification service | Can it send unintended email/SMS or leak content? |
| Analytics/log service | Does it store sensitive data, and to whom is it exported? |
| Shared library | Do multiple services use the same affected function/version? |

Do not automatically mark "High" merely because keywords like "admin", "RCE", or "SQLi" appear in an alert. Still, if hypothesized impact is severe and reachability is unclear, **prioritize rapid investigation** rather than waiting by default.

### 14.3. Exposure and Impact Tell Two Independent Stories

A minor info bug on a public API may warrant fixing due to wide surface and easy exploitation. A flaw requiring VPN might threaten a production secret vault and require urgent action. **A narrow surface does not make impact low; high impact does not prove an actor meets exploitation prerequisites.**

## 15. CVSS, EPSS, and Internal Priority: Using Each for Its Intended Purpose

Finding management systems may display CVSS, exploitation likelihood scores, or organization-defined priority. These serve **different questions**.

### 15.1. CVSS Does Not Equal "Certainty of Exploitation"

CVSS provides a framework to describe **technical characteristics and impact of a vulnerability** per version, with version-specific metrics. For instance, in **CVSS v3.1**, Base factors cover Attack Vector, Attack Complexity, Privileges Required, User Interaction, Scope, and Confidentiality/Integrity/Availability impacts. CVSS v4.0 organizes metrics and conditions differently; never mix metrics/versions when scoring.

Notes:

- `AV:N` (network) **does not mean a public Internet endpoint**; it describes the attack vector per scoring rules, not the current firewall map.
- `PR:L` or `PR:H` reflects privilege levels required to exploit under scoring definitions, not merely presence of a request token.
- User Interaction, complexity, attack requirements, and context must match the CVSS version used.
- CVSS Base does not replace deployment data, compensating controls, assets, SLAs, or organizational risk appetite.
- If prerequisites are unclear, **do not fabricate an exact CVSS vector** just to fill a dashboard field.

### 15.2. EPSS or Public Exploitation Intelligence

If your organization uses **EPSS**, understand it as a model estimating the probability of real-world exploitation within a model-defined window—**not** an impact metric, nor proof a specific app is reachable. When using known-exploited catalogs or vendor advisories, check **update dates, exact CVEs, and affected builds/versions**.

A CVE with widespread active exploitation may warrant urgent investigation/remediation even without testing in production. Never use stale dynamic intelligence as current figures without checking authoritative sources.

### 15.3. Internal Priority

**Priority** is an operational decision: remediation order, owner, milestones, and interim controls. It shifts with exposure, reachability, prerequisites, impact, confidence, and applied controls. **Scanner severity != CVSS != priority != exploit probability**.

## 16. Auditable Qualitative Prioritization Matrix

A practical approach scores four dimensions independently alongside confidence:

| Dimension | Low/Restricted | Medium/Conditional | High/Broad |
|---|---|---|---|
| **Exposure** | Test/offline component only, verified restrictions. | VPN/partner/internal or authenticated public. | Internet-facing or untrusted inputs from many channels. |
| **Reachability** | Affected function path disabled with verified proof. | Route/handler exists, yet sink unverified or indirect flow. | Actor/test fixture reached affected operation/sink. |
| **Prerequisites** | Rare privileges or difficult event chain, evidenced. | Needs login/role/state or another user's interaction. | Easy prerequisites, no/few privileges or self-signup. |
| **Impact** | Limited and recoverable effects. | Narrow-scope data read/write or feature disruption. | Threatens sensitive multi-tenant data, high privileges, or critical services. |

This is **not a CVSS scoring scale**; Low/Medium/High labels only express relative tiers within an organization. Any dimension may be **UNKNOWN** and require verification investment.

### 16.1. Decision Workflow

1. Lock down finding, build, affected component, and **policy**.
2. Assess effective exposure surface by actor.
3. Prove reachability at the highest safe tier possible.
4. List exploitation prerequisites with statuses **verified / plausible / unknown / not satisfied**.
5. Assess CIA impact and asset criticality; separate observed from potential.
6. Check compensating controls and whether they are verified for the full scope.
7. Decide priority with **rationale, confidence, owner, and review deadline**.
8. Attach action: root-cause fix, immediate mitigation, further research, regression, or conditional risk acceptance.

### 16.2. Sample Handling Tiers, Not a Universal Standard

| Priority level | When to consider | Action |
|---|---|---|
| **P0 — Urgent** | Confirmed severe policy violation on broad surface; or very large risk with credible urgent threat/evidence. | Trigger response process, restrict exposure immediately, controlled fix/rollback. |
| **P1 — High** | Actor can reach affected function, prerequisites fairly easy or significant impact; or strong evidence needing early action. | Clear owner, prioritized remediation, regression tests, deployment verification. |
| **P2 — Medium** | Multiple prerequisites or verified limited exposure, moderate impact, evidenced compensating controls. | Schedule fix per SLA, monitor condition changes. |
| **P3 — Low/Improvement** | Low impact or non-sensitive hardening finding with verified context. | Owned backlog and periodic review. |
| **REVIEW_REQUIRED** | Missing key evidence; route/actor/impact unknown. | Gather data before specific deadline; **never default to P3**. |

These labels are **illustrative conventions**, not mandatory SLAs. For a dangerous vulnerability with active exploitation intelligence, protective actions may need to begin **while** detailed verification proceeds to minimize exposure time.

## 17. Comparing Six Findings on the Same System

All are **hypothetical scenarios**, not findings on a real system:

| ID | Description | Exposure / Reachability | Prerequisites | Illustrative impact/priority |
|---|---|---|---|---|
| **F01** | Customer B reads A's order by ID. | Public API; valid token B reaches service; response holds fixture A. | Needs only Customer account, known test ID for A; no sharing. | Multi-tenant confidentiality; **P0/P1 per sensitivity and process**. |
| **F02** | String-concatenated SQL sink in import worker. | Internal worker reads files from public upload queue; code path not fully traced. | Properly formatted file, worker/feature flag active. | Potentially high; **REVIEW_REQUIRED prioritize investigation** and durable remediation. |
| **F03** | Admin debug endpoint returns stack trace. | Gateway only via VPN, MFA, admin role; real route verified. | Must hold granted admin role. | Potentially P2 if non-sensitive; raise priority if secrets present. |
| **F04** | Theme cookie lacks HttpOnly. | Public browser; cookie stores theme only, unused for auth. | Page script could read theme. | Potential **FP/valid exception** for rule; not a session bug. |
| **F05** | SSRF sink in preview service. | Public preview API; egress policy already blocks collectors outside allowlist. | User-entered URL; outbound network outside allowlist blocked. | Code risk remains; **assess residual risk and fix**; do not close FP solely due to firewall. |
| **F06** | Vulnerable dependency in disabled feature. | Version in artifact; flag off in staging, production unclear. | Must enable flag/call affected function. | **UNKNOWN/REVIEW_REQUIRED** for production, do not auto-P3. |

### 17.1. Practical Investigation Order

A team might:

1. **Handle F01 immediately** because policy-violating data leakage is already confirmed.
2. **Investigate F02 and F06 rapidly**, because potential impact is high despite lacking runtime proof.
3. **Ensure defense-in-depth for F05** and schedule input/egress fixes; monitor any policy changes.
4. **Inspect F03's actual payload**, VPN/admin scope, and whether secrets leak; do not auto-downgrade for being private.
5. **Classify F04 by cookie purpose**, tune rule or document an appropriate exception if strictly theme-only.

Record **why** one finding precedes another. Never order strictly by CVSS, risk label, or scanner request counts.

## 18. Deep-Dive Scenario A: BOLA Confirmed via DAST

### 18.1. Staging Fixture

```text
Customer A, Tenant Alpha  -> order ORD-A-17
Customer B, Tenant Beta   -> order ORD-B-19

Policy: only owner may read order, except authorized support.
API: GET /api/v1/orders/{orderId}
```

Positive controls:

- Customer A reads `ORD-A-17` -> `200 JSON` matching A.
- Customer B reads `ORD-B-19` -> `200 JSON` matching B.

Authorized negative control: keep token B, call `ORD-A-17`, and record:

```http
GET /api/v1/orders/ORD-A-17 HTTP/1.1
Host: staging.example.test
Authorization: Bearer <redacted-test-token-B>
Accept: application/json
X-Request-ID: lab-f01
```

Simulated response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
X-Request-ID: lab-f01

{"id":"ORD-A-17","owner":"customer-A-test","tenant":"Alpha"}
```

### 18.2. Four-Dimension Assessment

**Exposure:** public API, yet requires a valid Customer account. **Reachability:** request with token B reaches the service and returns object A; check service traces to rule out stale caching. **Prerequisites:** Customer account and known object ID; consider whether others' IDs are obtainable via normal features without guessing real IDs. **Impact:** in the tested case, A's data leaks to B. Potential scope across other objects must be checked via repository queries and policies.

**Priority:** high due to confirmed policy violation; exact tier depends on data sensitivity and blast radius. No need to prove all orders are exposed by accessing real data.

### 18.3. Java/Spring Remediation Direction

Insufficient example:

```java
// Intentionally missing object authorization check.
@GetMapping("/api/v1/orders/{id}")
public OrderResponse get(@PathVariable String id) {
    return mapper.toResponse(orderRepository.findById(id).orElseThrow());
}
```

Approach aligned with an **owner-only policy**:

```java
@GetMapping("/api/v1/orders/{id}")
public OrderPublicResponse get(
        @PathVariable String id,
        Authentication authentication) {
    String subject = authentication.getName();
    OrderEntity order = orderRepository.findByIdAndOwnerSubject(id, subject)
        .orElseThrow(() -> new ResponseStatusException(
            HttpStatus.NOT_FOUND));
    return mapper.toPublicResponse(order);
}
```

This is an **illustrative snippet** needing real project repository/mapper/security config and fixtures; safety depends on an authenticated `subject`, a query genuinely binding owner/tenant, and a DTO returning only permitted fields. If business rules allow sharing or support staff, expand policy **under control** rather than writing an owner-only rule that breaks the contract.

## 19. Deep-Dive Scenario B: WAF Blocks Request, Code Risk Remains

### 19.1. Two-Source Observation

Semgrep/CodeQL shows query input can reach an unparameterized SQL sink. A test request **containing no dangerous payload** receives 403 from the WAF due to its own policy.

```http
GET /api/v1/orders/search?keyword=LAB_SENTINEL HTTP/1.1
Host: staging.example.test
Authorization: Bearer <redacted-test-token-A>
```

```http
HTTP/1.1 403 Forbidden
Content-Type: text/html

<html><body>Blocked by policy</body></html>
```

**Do not conclude** the SQL finding is gone because the test was blocked; also do not conclude another input would definitely bypass the WAF. The right conclusion is **edge reached; handler/sink not verified in this case**.

### 19.2. Investigation Path

1. Verify source/commit and image containing the SQL sink.
2. Determine whether WAF/gateway-blocked requests are forwarded to the service.
3. Review how SQL is constructed; if concatenating without parameterization, fix root cause per policy.
4. Use non-attack unit/integration tests to assert query parameterization after fixing.
5. If deeper runtime testing is needed, coordinate with security in an approved isolated test environment; never bypass production WAFs yourself.
6. Record the WAF as a **compensating control** with scope, expiry, and owner—do not label false positive.

### 19.3. Key Takeaway

A finding can have **high potential impact with unclear runtime reachability**. Appropriate status is **NEEDS_REVIEW, remediation recommended**; priority depends on data sensitivity and current evidence, not "low because WAF".

## 20. Deep-Dive Scenario C: Worker Has No Public Route

An import worker uses a parser library with a vulnerability. The pod exposes no Internet port. Yet customers can upload a file to an API; a queue then forwards the file to the worker.

### 20.1. Two Interpretations

**Wrong:** "No public endpoint on the worker, so unreachable."

**Better:** "The worker has no direct inbound route, yet we must inspect **data-flow from the upload API to the parser**. If customer-controlled files can enter the parser and trigger the affected operation, an **indirect** exploitation path may exist."

### 20.2. What to Verify

- Does the upload endpoint restrict role/file type/size?
- Is the file stored and passed via queue to the exact parser version?
- Does the worker enable the relevant parser feature?
- Does the parser actually process the content subset affected per the advisory?
- Under what OS/IAM/DB privileges does the worker run, and where does it have network egress?
- Is there upstream antivirus/sandboxing/validation, and does it inspect the right content type?
- Can a **benign fixture file** test the ingestion route without triggering dangerous behavior?
- Is a vendor patch/version upgrade available and within SLA?

If package version matches yet parser invocation is unclear, keep **PRESENT_ONLY + INVESTIGATION_REQUIRED**; do not affirmatively declare "unreachable".

## 21. Deep-Dive Scenario D: SSRF and Outbound Reachability

A preview API accepts user-entered URLs; a worker uses an HTTP client to fetch the resource. Staging DAST uses only a team-owned callback collector:

```text
Input: URL belonging to collector.staging.example.test
Expected policy: call only catalog.staging.example.test
Observed: egress firewall DENY to collector
App response: 400 / blocked by policy
```

This result may prove **one blocking layer is active for one test target**, yet does not guarantee the code validator is safe or all redirects/DNS are handled properly. You must:

- Inspect the **application policy** and where URLs are validated.
- Check auto-follow redirects, connect-time DNS, IPv4/IPv6, and proxy routing.
- Check which process/namespace the egress rule applies to and whether legitimate bypass paths exist.
- Determine the worker's identity/privileges.
- Use unit tests with mocked DNS/HTTP servers and integration tests with a team-owned collector.
- Never probe internal addresses, metadata, third-party resources, or out-of-scope hosts.

Classification: **suspicious sink in code; egress control partially verified; exploitability against forbidden targets unproven**. Decide root-cause fix and investigation priority by potential impact; never turn the finding into FP.

## 22. False Positive, False Negative, Not Covered, and Risk Accepted

### 22.1. Terminology Table

| Label | Definition | Example |
|---|---|---|
| **VERIFIED_ISSUE** | Policy-violating behavior supported by appropriate evidence. | Customer B receives A's order in fixture test. |
| **VALID_FINDING_NOT_EXPLOITED** | Code/config flaw confirmed, yet exploitation not run / unnecessary. | SQL string concatenation in deployed code; runtime not deeply probed. |
| **FALSE_POSITIVE** | Detector applied wrong conclusion to an inspected case. | Rule flags token on key `theme`, yet value is strictly UI styling. |
| **FALSE_NEGATIVE** | Real confirmed vulnerability missed by a check within its committed scope. | IDOR rule fails to model path body and misses a proven case. |
| **NOT_COVERED** | Operation, role, branch, or environment not yet tested. | DAST hit 401 and never reached worker. |
| **SCAN_ERROR** | Tool/connection/parser/credentials failed; output unreliable. | ZAP could not resolve staging DNS. |
| **NEEDS_REVIEW** | Signal exists, yet one or more key pieces of evidence are missing. | Affected dependency version present, call usage unknown. |
| **RISK_ACCEPTED** | Real risk accepted per process with conditions and expiry. | Unfixed finding with mitigation + business approval. |
| **NOT_APPLICABLE** | Product/technical conditions make advisory inapplicable, with proof. | Vulnerable module absent from deployed build. |

**Never use false positive to mean "not yet exploited", "behind WAF", or "no bandwidth to fix".** Those are different decisions/states.

### 22.2. False Negative Differs from Coverage Gap

If DAST has not tested an endpoint because token B was missing, you cannot say the scanner "missed BOLA" in the sense of a proven FN. First, that is **NOT_COVERED**. Once a confirmed BOLA flaw exists and a check expected to cover it fails to detect it, you have grounds to analyze FN.

### 22.3. Risk Acceptance Must Have Bounds

An exception should record approving owner, affected data/endpoints, residual risk, compensating controls, expiry, re-evaluation triggers, and escalation path. **Risk accepted does not make the finding disappear**; reducing exposure and monitoring remain technical obligations.

## 23. Triage and Prioritization Record Template

```yaml
# Illustrative internal schema, not a ZAP/Semgrep/CodeQL config file.
finding:
  id: AUTHZ-ORDER-017
  service: orders-service
  build: orders-demo-17
  environment: staging
  scanner_sources: [CodeQL, ZAP, api-test]
  vulnerability_class: BOLA
  affected_operation: "GET /api/v1/orders/{orderId}"
  asset: "order data for separate tenants"
  exposure:
    entrypoint: public-api-gateway
    actor: customer-with-valid-test-account
    network_boundary: internet-to-resource-server
    verified: true
  reachability:
    gateway: verified
    handler: verified
    affected_lookup: verified
    observed_policy_violation: verified
  prerequisites:
    authentication: required
    required_scope: orders.read
    object_fixture: "order owned by a different test customer"
    required_user_interaction: none
    unknowns:
      - "how broadly object identifiers circulate in real workflows"
  impact:
    observed: "unauthorized read of one staging fixture"
    potential: "confidential order data across tenant boundary"
    unverified: "number of production objects impacted"
  compensating_controls:
    - "gateway verifies token; does not enforce object ownership"
  confidence: high-for-staging-case
  classification: VERIFIED_ISSUE
  priority: P1
  priority_rationale: "public entrypoint, low required role, confirmed BOLA"
  owner: team-orders
  recommended_fix: "scope repository lookup by subject/tenant"
  regression:
    - "A reads own order"
    - "B cannot read A's order"
  next_review_trigger: "fix deployed or gateway/auth policy changed"
```

All fields are illustrative mock data. **Do not generalize** from staging to production without deployment proof. For real findings, store references to redacted logs, source lines, build digests, and test cases rather than stuffing raw tokens/bodies into YAML.

## 24. Turning Assessments into Remediation Decisions

### 24.1. Action Patterns

| Conclusion | Right direction |
|---|---|
| Confirmed data leak via public API | Fix authorization/DTO, assess scope, and deploy urgent controls if needed. |
| Code sink exists, yet WAF blocks case | Fix root cause; keep/test WAF as mitigation; investigate alternate paths. |
| Package affected, function call unclear | Review build, runtime usage, advisory; consider early patching if impact is high. |
| Internal-only via VPN, yet highly sensitive data | Review VPN/MFA/roles and impact; do not auto-downgrade severity. |
| Header/cookie rule flags non-sensitive value | Triage FP or document valid configuration exception; tune rule if needed. |
| DAST 401/403 from gateway, missing backend coverage | Fix test auth/fixtures, classify NOT_COVERED, do not close issue. |
| Flaw in worker fed indirectly via queue | Fix parser/validation/sandboxing and check data sources/queue permissions. |
| Unclear whether production enables feature flag | Verify deployment/config authoritatively, hold as REVIEW_REQUIRED. |

### 24.2. Remediation Must Be Re-Verified

After fixing, test:

1. **Positive control** still works properly (valid functionality unbroken).
2. **Negative control** no longer violates security policy.
3. Requests with the right principal/route actually reached the **expected processing layer**.
4. New code/build is genuinely deployed; SAST also shows no dangerous path or has documented explanation.
5. Side effects, stored data/cache/queues, and other accounts are unaffected.
6. Monitoring exists if configuration/feature flags/routes change.

An alert disappearing after a scanner lost credentials is not proof of successful remediation.

## 25. Integrating Triage and Reachability Changes into CI/CD

```mermaid
flowchart TD
    A["PR source/config/dependency"] --> B["Semgrep / CodeQL / SCA + tests"]
    B --> C["Build artifact & deploy metadata"]
    C --> D["Staging: network + auth smoke"]
    D --> E["Scoped DAST/ZAP with fixtures"]
    E --> F["Correlate gateway/service/coverage"]
    F --> G["Triage exposure/reachability/prerequisites/impact"]
    G --> H{"Confirmed finding or severe unknown?"}
    H -- "Yes" --> I["Block/review per policy + mitigation"]
    H -- "No; required coverage met" --> J["Release evidence"]
    I --> K["Fix root cause + regression"]
    K --> A
```

### 25.1. Splitting Gates by Evidence Type

| Gate | Check | On failure |
|---|---|---|
| Source/SAST | Rules ran on all source roots; findings triaged. | Never treat scan parser errors as "0 findings". |
| SCA/build | Affected versions in artifact and runtime usage assessed. | Hold needs-review if reachability undetermined. |
| Deployment | Route/gateway/feature flag/identity/egress match build. | Block release or recheck exposure per policy. |
| Authentication | Valid test tokens, API JSON matches right principal. | AUTH_NOT_READY, do not count authenticated DAST coverage. |
| DAST/API tests | Cases have owner/role/fixture, backend trace, and assertions. | Track NOT_COVERED/SCAN_ERROR separately from findings. |
| Triage | Exposure, reachability, prerequisites, and impact have owner/confidence. | REVIEW_REQUIRED, prioritize gathering evidence. |
| Remediation | Positive/negative regressions, code fix, and deployed build. | Do not close ticket just because scanner stopped alerting. |

### 25.2. Mandatory Re-Evaluation Triggers

- New public route/host/port.
- Changes to WAF, gateway authorization, VPN, firewall, or egress.
- Enabling a feature flag or moving a module from admin-only to customer-facing.
- Changes in how users register accounts or receive roles.
- New dependencies or advisories changing affected scope.
- New workflows passing public API data into internal workers.
- Unauthorized access incidents, log leaks, or credential exposures.
- A previously "not reachable" finding now shows a service trace/callback.
- Expanding processed data types or altering retention.
- Regression failures, scanner losing authentication, or coverage drops.

Do not wait until the next scheduled review if a change just increased exposure or urgent threat evidence emerged.

## 26. Practice Lab: Prioritizing Without Inferring from Severity

### 26.1. Lab Scenario

The team owns a staging system with a public Orders API, a VPN-only Admin API, an internal import worker, and a frontend page. All six alerts below use **synthetic data**:

| ID | Tool/signal | Existing evidence | Unknowns |
|---|---|---|---|
| T01 | ZAP/API test: customer views another tenant's order | A/B fixtures and service trace prove policy-violating read. | Number of affected production objects. |
| T02 | Semgrep: SQL concatenated from input | Source in current commit; WAF blocks test request. | Whether handler/sink is publicly reachable at runtime. |
| T03 | SCA: affected parser dependency | Package is in worker image; upload API pushes files to queue. | Whether affected function actually processes real files. |
| T04 | ZAP: theme cookie lacks HttpOnly | Cookie holds theme only; separate session cookie has HttpOnly. | Whether policy permits a rule exception. |
| T05 | Code review: debug route returns config data | Route only via VPN/MFA; response body not yet inspected. | Whether real secrets/tokens appear in response. |
| T06 | SAST: SSRF URL into HTTP client | Preview API takes URL input; egress DENY to non-allowlisted collector. | Whether redirect/DNS bypass or other egress paths exist. |

### 26.2. Questions

1. For T01, which level is proven: network reachable, handler reachable, or policy violation?
2. T02 received 403 from the WAF; is there sufficient basis to close as false positive? Why?
3. T03 has no public port on the worker; can you declare it "not reachable"?
4. How does T04 relate to cookie purpose? Does it automatically create session risk?
5. Should T05 be deprioritized solely for VPN/MFA, or must response contents be checked first?
6. What has T06 proven about egress, and what has it not proven about URL validation?
7. Pick two findings to fix/investigate first, justifying based on available evidence.
8. Propose one positive control and one negative control for T01 on staging.
9. Name one deployment change that could increase exposure for T03/T05/T06.
10. Write a short record for T02 separating `confidence` across source, gateway, handler, and exploitability.
11. If ZAP receives 401 throughout a run after a token expires, what is the appropriate status?
12. Why is "high CVSS" insufficient as the sole answer when ordering remediation?

### 26.3. Solution Guide

| ID | Appropriate assessment |
|---|---|
| T01 | **Verified BOLA policy violation** in A/B test; high priority since reached and exposed unauthorized data. |
| T02 | **Code risk still needs fixing; WAF blocked DAST test**. Do not conclude sink is safe or auto-mark FP. |
| T03 | Indirect path upload -> queue -> parser may exist; **investigate affected function**. |
| T04 | Theme cookie carries no credentials so missing HttpOnly is not automatically a session bug; check policy and rule. |
| T05 | VPN/MFA limits actors, yet impact could be high if response holds secrets; inspect content safely. |
| T06 | Egress DENY verified for one test target; code validator/redirect/DNS and other routes remain uncovered. |

A reasonable action plan is **fix T01 immediately** while **rapidly investigating T03/T02** given high potential impact despite unknown reachability. T05/T06 need context/mitigation analysis; T04 may close as FP if evidence and policy agree. This is **not an absolute priority order**: if T05 leaks production secrets or T03 shows active exploitation evidence, the order changes immediately.

### 26.4. Exercise Record Template

```text
Finding ID:
Build/environment:
Actor/source:
Exposure: VERIFIED / PLAUSIBLE / UNKNOWN
Network/route reachability:
Code-path reachability:
Prerequisites (verified/unknown):
Security impact (observed/potential):
Compensating controls and limits:
Evidence references (redacted):
Priority and rationale:
Owner + next action:
Re-evaluation trigger:
```

Learners must supply evidence or write **UNKNOWN**; never guess just to fill fields.

## 27. Common Misconceptions

**"Scanner-assigned severity is the mandatory patching order."** False. Priority also depends on assets, exposure, reachability, prerequisites, and operational context.

**"Vulnerable code in the repository means production is definitely exploitable."** False. You must verify build, route, feature flags, and input paths.

**"No public IP means it cannot be attacked."** False. Queues, file imports, and service-to-service calls can carry untrusted input to workers.

**"WAF 403 proves the backend bug is gone."** False. It proves one request was blocked at one specific layer.

**"Requiring authentication means attack vector is no longer network."** Incorrect. Privileges and network location are separate factors; apply the exact scoring model definitions.

**"Must exploit production successfully before prioritizing a fix."** False. You can confirm via source, lab, and deployment evidence, especially when potential impact is high.

**"A 200 response proves the affected sink ran."** False. It could be cache, mock, HTML fallback, or another branch.

**"Not reproduced means false positive."** False. It could be missing auth/fixtures, WAF blocking, or unsupported tooling.

**"Rare exploitation paths always mean low impact."** False. Prerequisites and impact are independent dimensions.

**"CVSS or EPSS replaces context review."** False. Must check version, actor, asset, compensating controls, and evidence.

**"A rule disabled in staging proves production is safe."** False. Inspect the exact environment/config.

**"Accept risk equals false positive."** False. Risk acceptance confirms a lingering risk requiring an owner and time bound.

**"No DAST alerts means a vulnerable library is unreachable."** False. The scanner may not reach the worker or that code branch.

**"One WAF deny for SSRF means all addresses/hops are blocked."** False. Redirects/DNS/IPv6/proxies and route changes must be evaluated separately.

**"Once code is fixed, the ticket closes automatically."** False. You must verify the deployed build, positive/negative regressions, and remaining exposure.

## 28. Checklist Before Finalizing Priority

| Topic | Self-check question |
|---|---|
| **Metadata** | Tool/rule, commit/build, environment, timestamp, owner complete? |
| **Asset** | Which data, privileges, or functions could be impacted? |
| **Actor** | Anonymous, self-registered customer, partner, VPN user, admin, or service identity? |
| **Entrypoint** | Public origin/route, queue/job, client artifact, or log access? |
| **Exposure** | Public/private/partner boundary on current path verified? |
| **Network** | Do DNS/TCP/TLS/gateway reach the right destination? |
| **Routing** | Does WAF/gateway block before backend? Any allowed alternate paths? |
| **Handler** | Which service/controller/job actually runs, per which trace/build? |
| **Source-to-sink** | Does untrusted input reach the affected function under required conditions? |
| **Prerequisites** | Authentication, privileges, state, user interaction, race/config, dependency? |
| **Indirect input** | Does the worker receive data from public APIs/queues/partners? |
| **Compensating controls** | Are WAF/IAM/network/egress/feature flags verified within proper scope? |
| **Impact** | CIA, asset sensitivity, blast radius; observed and potential separated? |
| **Evidence** | SAST paths, DAST HTTP, logs, positive/negative controls, and confidence? |
| **Uncertainty** | Were unknown fields mistakenly downgraded to low risk? |
| **Classification** | FP, FN, NOT_COVERED, SCAN_ERROR, valid finding, risk acceptance used accurately? |
| **Priority** | Do rationale/owner/action/deadline reflect context rather than severity alone? |
| **Safety** | Are tests scoped, using synthetic fixtures, throttled/cleaned, with no tokens/PII logged? |
| **Remediation** | Root-cause fix, temporary mitigation, and regressions defined? |
| **Reassessment** | Triggers set when code, routes, WAF, dependencies, privileges, or exposure change? |

## 29. Summary

**Evaluating a finding requires separating three questions:** what surface is exposed and to whom (**exposure**), whether actors and data can reach the affected route/execution branch (**reachability**), and what privileges, states, or conditions are still needed to cause impact (**exploitation prerequisites**). Only then assess **impact**, compensating controls, confidence, and operational priority. A suspicious source snippet, a `200` response, or a WAF `403` are each only **one piece of evidence**, not the final conclusion.

In the **DEVSECOPS_SAST_DAST** module, **Semgrep/CodeQL** help identify data sources, execution paths, and sinks in code; **OWASP ZAP and API tests** help observe request/response paths, authentication states, and runtime behavior. Combining them with gateway/WAF configurations, logs, asset inventories, and authorized fixtures separates **real findings, false alarms, coverage gaps, and risks still needing verification**. You do not need to run dangerous payloads on production to build a sound assessment.

A valuable triage record clearly presents **what is verified, what is unknown, observed impact, potential impact, active controls, and priority rationale**. Bringing those records, regression tests, and re-evaluation triggers into CI/CD enables teams to address risks in the right order without being misled solely by scanner severity or an incomplete test run.
