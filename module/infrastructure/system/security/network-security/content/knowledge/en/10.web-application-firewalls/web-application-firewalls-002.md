# Managed Rules and Custom Rules

> **Chapter:** Web application firewall  
> **Module:** SECURITY_NETWORK_SECURITY  
> **Focus:** Building and operating Web Application Firewall (WAF) policies by combining managed rule sets and organization-authored custom rules; controlling coverage, precedence order, exceptions, application impact, logging, and related network defense layers.

## 1. Why Are Two Types of Rules Needed in a WAF?

A **Web Application Firewall (WAF)** observes and processes HTTP/HTTPS traffic at an appropriate deployment point, such as a CDN, reverse proxy, load balancer, or API gateway. A WAF policy typically consists of **managed rules** (rules/rule sets maintained by a vendor or community) and **custom rules** (rules defined by the operations team for their own applications).

Managed rules provide a detection baseline for common web attack patterns, speeding up deployment and benefiting from signature or detection logic updates. Custom rules express **what only the organization knows**: which admin endpoints must be restricted, which APIs accept only JSON, which customers have dedicated access limits, or which network ranges must not call a service.

The two rule types **complement** each other:

- Use managed rules to reduce the effort of maintaining known attack patterns and gain broad baseline coverage.
- Use custom rules to enforce access policies, API contracts, behavioral limits, and application-specific scenarios.
- Test and monitor both, because signatures can miss malicious behavior while custom conditions can wrongly block legitimate customers.

**Key principle:** Having managed rules does not mean a system is secure. Having custom rules does not prove access paths are protected. Actual protection depends on **traffic genuinely traversing the WAF**, the WAF's ability to read requests, how rules interact, and the verification of application behavior.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish managed rules, managed rule groups, custom rules, and exceptions/overrides.
2. Choose rule combinations based on risk, endpoint, HTTP method, traffic source, and application state.
3. Analyze precedence, terminating actions, log-only actions, and the consequences of overly broad allow rules.
4. Tune false positives while keeping sensitive endpoints protected.
5. Design a workflow to put rules into monitor mode, test, enforce blocking, monitor, and roll back.
6. Integrate the WAF with segmentation, L3/L4 firewalls, VPN, DNS, cloud, IDS/IPS, and threat modeling.

## 2. Terminology and Decision Scope

| Term | Explanation | Example |
|---|---|---|
| **Managed rule** | Detection rule provided or maintained by a third party; used per the WAF's conditions and mechanics | Detecting a payload class with SQL injection indicators |
| **Managed rule group / rule set** | Collection of rules grouped by topic, version, or policy | Common web attack protection group |
| **Custom rule** | Conditions and actions designed by the operations team | Blocking methods other than GET/POST on a specific API |
| **Rule ID** | Identifier used for logging, documentation cross-referencing, tuning, and testing | `MY-API-METHOD-001` |
| **Match condition** | Criteria for a rule to identify a request | Host, URI path, method, source IP, header, body, score |
| **Action** | How the WAF handles a matching request | Allow, Block, Count/Log, Challenge, Rate limit depending on product |
| **Priority / order** | How the engine decides which rule or group is evaluated first | A high-priority rule runs before a default group |
| **Override / exclusion** | Adjusting the action or inspected fields of a managed rule per platform capabilities | Switching a specific rule to Count mode on one endpoint |
| **Scope-down** | Narrowing the set of requests to which a rule group applies | Applying a rule group only to host `api.example.com` |
| **False positive** | A legitimate request wrongly detected/blocked | An article body containing code snippets treated as an exploit |
| **False negative** | A malicious request passing through undetected | An attack scenario without a signature or unparseable by the WAF |

These terms describe **general concepts**. Every WAF has its own group structures, priorities, overrides, actions, and request-parsing mechanics; you cannot copy a vendor's policy verbatim to another vendor without verifying semantics.

## 3. Comparing Managed Rules and Custom Rules

| Criterion | Managed Rule | Custom Rule |
|---|---|---|
| **Who maintains the logic?** | Selected vendor, community, or third party | Application, network security, or WAF operations team |
| **Typical targets** | Exploit patterns, protocol anomalies, known bots or behaviors | Domain-, endpoint-, tenant-, identity-, and quota-specific policies |
| **Deployment speed** | Fast if compatible with the application | Requires scoping, design, review, and testing |
| **Coverage** | Relatively broad across supported behavior classes | Narrow or broad depending on authored conditions |
| **Adjustment** | Enable/disable groups, versions, scopes, overrides, exclusions if supported | Directly edit conditions, thresholds, and actions |
| **Primary risks** | False positives, updates altering behavior, blind spots outside signature scope | Flawed rule logic, overly broad allows, wrong ordering, stale rules |
| **Maintenance** | Track update notices, regression tests, and exceptions | Tied to changes in APIs, products, access permissions, and traffic |
| **Effectiveness evidence** | Events by rule ID, attack category, test and investigation results | Policy traceability, endpoint-specific tests, logs, and ownership |

**Do not equate “managed” with “infallible.”** Every rule set makes assumptions about HTTP parsing, supported traffic types, request body limits, and false-positive strategies. Furthermore, applications face risks like **Broken Object Level Authorization (BOLA)** or business abuse that generic web signatures will not recognize.

## 4. How Do Managed Rules Work?

A managed rule group typically bundles multiple rules or detection logic maintained by the provider. Depending on the engine, matching may rely on **signatures**, **anomaly scoring**, **reputation**, **bot signals**, **malformed protocol detection**, or combinations thereof.

### 4.1. Common Protection Groups

| Group | Illustrative Signals | Limitations |
|---|---|---|
| **SQL injection (SQLi)** | Suspicious input strings and structures related to query syntax | Does not replace prepared statements and least-privilege DB access |
| **Cross-Site Scripting (XSS)** | Payloads showing signs of executable content injection | Does not eliminate DOM XSS, bad output encoding, or all variants |
| **Path traversal / local file inclusion** | Requests attempting to access paths/files outside allowed scope | Depends on URI normalization and origin path resolution |
| **Command injection / RCE indicators** | Input indicators potentially leading to command execution | Does not replace safe APIs, validation, and sandboxing |
| **Protocol/HTTP anomalies** | Anomalous headers/bodies, invalid methods, or request framing | May wrongly block legacy clients or rare valid cases |
| **Reputation / automation / bot** | Risky IP/ASN, fingerprints, rates, or behavioral patterns | Cannot determine identity or intent from a single signal |
| **Known-vulnerability patterns** | Payloads resembling common product or CVE exploits | Requires proper coverage, patches, and origin vulnerability remediation |

Some rule groups apply an **anomaly score threshold**: multiple indicators contribute to a score before the engine decides to block. In other mechanisms, individual rules block immediately. Therefore, during investigations you must determine **whether a request was blocked by a specific rule or by the aggregate threshold**, along with the active version and configuration.

### 4.2. Versions, Updates, and Lifecycle

Providers may update managed rules to add detections, reduce false positives, or address newly disclosed vulnerabilities. This improves protection but can also alter how legitimate application traffic is handled.

When an update arrives, the operations team needs to know:

- **Which version/group is active?** Does the platform auto-update, pin versions, or allow scheduled transitions?
- **What is the scope of changes?** Added rule IDs, changed actions, parser fixes, increased/decreased sensitivity, or deprecated older versions?
- **What is the API impact?** Uploads, nested JSON, paths containing code snippets, or partner APIs may hit false positives.
- **How is rollback performed?** Can you revert to a prior version, override actions, or restore saved policies within the required window?

**Do not treat a rule group's name as a guarantee of protecting every endpoint.** Ensure the group is attached to the right resource/host, in the right mode, with logging enabled and enforcement permitted.

## 5. What Needs Do Custom Rules Solve?

Custom rules are suited for expressing requirements tailored to an application or service segment. Common types include:

1. **By path and method:** e.g., allowing only GET/POST on an API with a stable contract.
2. **By host/domain:** separating `admin.example.com` policies from `api.example.com`.
3. **By IP/CIDR or network zone:** protecting internal endpoints, limiting unnecessary client sources; avoid treating IP allowlists as authentication.
4. **By HTTP attributes:** `Content-Type`, normalized headers, request size, query parameters, or body format.
5. **By rate/quota:** protecting `/login`, `/search`, `/export`, or resource-intensive APIs.
6. **By labels and detection results:** combining managed rule/bot detection signals if supported by the engine.
7. **By version or tenant:** protecting beta, partner, or specialized service endpoints.

**Warning on client-supplied headers:** never permit administrative access simply because a request contains a header like `X-Internal-User: true`. If a client can forge the header, the rule can be bypassed. Use verified identity at trusted gateways (VPN/ZTNA, mTLS, IAM, API gateway) and trust headers only from authenticated proxies with proper header stripping/overwriting.

### 5.1. Examples of Custom Rules

| ID | Scope | Primary Condition | Intended Action | Verification Points |
|---|---|---|---|---|
| C-001 | `api.example.com/v1/orders` | Method outside API-supported set | Block or let app return 405 per contract | OPTIONS/CORS, PATCH, or extension endpoints |
| C-002 | `api.example.com/v1/orders` | `Content-Type` outside supported formats for requests with a body | Selective block | Content negotiation, charset, and API clients |
| C-003 | `app.example.com/admin/*` | Client not arriving via authenticated admin channel | Deny or redirect via admin gateway per architecture | Never trust unverified IP/headers; app authz still mandatory |
| C-004 | `api.example.com/v1/search` | High request rate from a client/tenant | Rate limit/challenge | Shared NAT, legitimate bursts, verified token/tenant ID |
| C-005 | Specific domain | Verified abusive IP range | Time-bound block with review | IP churn, shared hosting, collateral blocking risk |
| C-006 | Upload API | Body exceeding limit for a test endpoint | Block or return appropriate error | WAF body inspection limit, streaming, multipart |

Avoid stuffing every case into one generic rule. Whenever possible, use **narrow scope, clear naming, an owner, and API contract evidence** to prevent unintended effects on other endpoints.

## 6. How WAFs Combine Managed and Custom Rules

Conceptual model:

~~~mermaid
flowchart TD
    A[HTTPS request arrives at WAF] --> B[TLS termination / HTTP parsing]
    B --> C[Custom controls for path and source]
    C --> D{Terminating result per policy?}
    D -- Yes --> E[Allow / Block / Challenge per engine]
    D -- No --> F[Managed rule groups]
    F --> G[Signals, signatures, or anomaly score]
    G --> H{Exceeds block condition?}
    H -- Yes --> I[Block or challenge]
    H -- No --> J[Other rules / default action]
    J --> K[Application / API gateway]
    E --> L[WAF logging and metrics]
    I --> L
    K --> L
~~~

This diagram illustrates **decision layers** only and does not dictate evaluation order across all vendors. Some WAFs evaluate custom rules before managed groups, others attach policies by phase or anomaly score; in some, **ALLOW terminates evaluation** while **COUNT only records and continues**. Read your engine's documentation and test the exact execution order.

### 6.1. Precedence and Terminating Actions

Suppose a WAF uses a **first terminating action** mechanism (halting upon encountering a terminating action). Consider this example:

| Order | Rule | Action | Consequence |
|---|---|---|---|
| 10 | If source is in “trusted office IP” | ALLOW | May **skip** downstream managed rules for this request |
| 20 | Managed SQLi/XSS group | BLOCK on match | Never evaluated for requests already ALLOWED above |
| 30 | Default action | ALLOW | Applied only if no other terminating action matched |

To reduce risk, **avoid placing an early ALLOW on a broad CIDR just to silence false positives**, unless you have fully verified how ALLOW behaves in that engine. A better approach is **excluding only the specific variable/field or rule ID causing false blocks**, or narrowing scope by endpoint while keeping other managed rules active.

### 6.2. Differences Between Override, Exclusion, and Scope-Down

| Mechanism | What Changes | Risk If Overused |
|---|---|---|
| **Override action** | Changes how a rule or group result is handled, e.g., BLOCK to COUNT per product | Requests are still detected but no longer blocked |
| **Exclusion** | Removes a specific variable/field from inspection by a rule/group when supported | Creates a blind spot for data inside the excluded field |
| **Scope-down** | Skips applying a managed group to requests outside predefined conditions | Out-of-scope endpoints lose the group's protection |
| **Custom allow rule** | Permits a set of requests; may terminate evaluation depending on engine | Can inadvertently bypass all subsequent inspection layers |
| **Custom block rule** | Denies requests matching specific conditions | Can block legitimate customers if conditions/confidence are wrong |

When choosing, assess: **how many requests are affected**, **which attack paths lose inspection**, **what evidence proves this is a false positive**, and **who holds approval authority**.

## 7. Example Architecture: Protecting a Website and API

Suppose a company operates an e-commerce website and HTTP API:

- `app.example.com`: public web pages and login page.
- `api.example.com`: order, search, and file-upload APIs.
- Origin runs in a private cloud subnet; DB sits in a more restricted subnet.
- Administrators connect via VPN/ZTNA and the identity system; SOC receives logs and alerts.

~~~mermaid
flowchart TB
    U[Internet clients] -->|HTTPS| W[CDN / WAF]
    W -->|Controlled HTTPS| A[Private application / API origin]
    A -->|Appropriate DB port and identity| D[(Database)]
    P[Admin VPN or ZTNA] --> J[Admin gateway / bastion]
    J --> M[Admin application]
    W -. Rule events .-> S[SOC / SIEM]
    A -. Application and auth logs .-> S
    J -. Admin access logs .-> S
~~~

**Network segmentation and L3/L4 firewalls** must ensure the origin accepts traffic only from authorized proxy/gateway paths; if the origin exposes a public IP allowing direct access, WAF policies are easily bypassed. DNS pointing to the WAF is merely an endpoint discovery mechanism, **not an enforcement control forcing traffic through the WAF**.

### 7.1. A Combined Policy Matrix

| Layer | Illustrative Rule | Purpose | Recommended Initial Mode |
|---|---|---|---|
| Network / origin | Only trusted edge proxies reach origin HTTPS; deny direct paths | Force public flows through the inspection point | Test enforcement separately |
| Managed | Web attack baseline: SQLi, XSS, traversal, protocol anomalies | Mitigate common exploit patterns | Monitor then selectively enable BLOCK |
| Managed | Bot/reputation signals if available | Add anti-automation signals | Monitor match rates and false positives |
| Custom | `/admin/*` reachable only via authenticated admin gateway | Reduce public administrative surface | Test allow/deny and authz |
| Custom | `/v1/orders` restricts method, `Content-Type` per API contract | Enforce expected API behavior | Count then block per endpoint |
| Custom | `/login` and `/search` rate-limited per baseline | Curb request floods and abuse | Monitor/tune thresholds first |
| Custom | Narrow exception for one field on the upload endpoint | Address specific false positive | Require owner, expiry, regression test |
| Application | Permissions per user, token, tenant, and object | Prevent BOLA/IDOR and business abuse | Always enforce in application/API |
| Detection | Correlate WAF events with app/auth/network logs | Investigate and assess residual risk | Continuous monitoring |

This is a **logical policy matrix**, not vendor-specific rule syntax. Ordering and action chaining must be defined for the specific WAF; rule count limits, request body limits, and processing overhead also shape the architecture.

### 7.2. Policy Profile in Pseudocode

~~~yaml
# Pseudocode for design purposes; not a direct WAF configuration
policy_id: WAF-WEB-API-002
application: "Web and API"
owners: ["Network Security", "Application Team"]
environment: "production"
hosts: ["app.example.com", "api.example.com"]
baseline_managed_group:
  enabled: true
  version_policy: "Track provider release and test before rollout where possible"
  initial_mode: "count"
  targeted_action_after_validation: "block"
custom_rules:
  - id: "C-001"
    scope: "api.example.com/v1/orders"
    condition: "method not permitted by the current API contract"
    action_after_validation: "block"
  - id: "C-002"
    scope: "app.example.com/login"
    condition: "request rate exceeds measured per-client threshold"
    action_after_validation: "rate_limit"
  - id: "C-003"
    scope: "app.example.com/admin/*"
    condition: "request not from verified admin access path"
    action_after_validation: "block"
exceptions:
  - managed_rule_id: "example-managed-id"
    scope: "specific endpoint and parsed field"
    reason: "Confirmed false positive with reproducible test"
    expires: "Reviewed on the next release"
logging:
  correlate_with: ["reverse_proxy", "api_gateway", "application", "identity"]
validation:
  allow_cases: ["Legitimate order API calls", "Known benign upload"]
  deny_cases: ["Forbidden method", "Unauthorized admin access path"]
  rollback: "Restore previous versioned policy"
~~~

The pseudocode expresses **protection intent**. On a real system, concepts like “verified admin access path,” rule groups, rule quotas, priorities, variable names, and overrides depend entirely on the engine.

## 8. Designing Custom Rules Around API Context

### 8.1. URL and Method

Allowing only the methods an API truly supports, such as GET and POST on an order endpoint, helps reduce exposure. However, never blindly block **OPTIONS** when browser clients need CORS preflight, or block PATCH/DELETE on endpoints where they are valid operations.

When the WAF and origin normalize paths differently, a simple URI string rule may miss equivalent paths or misblock traffic. Account for URL decoding, encoded slashes, case sensitivity, query strings, and how the application router resolves paths.

### 8.2. Headers and Body

Validate `Content-Type`, body size, and JSON schemas per endpoint. File uploads or multipart forms typically need different limits than JSON APIs. Some WAFs only **inspect a prefix of the request body** or apply special handling when size limits are exceeded; never treat uninspected body portions as protected.

The API gateway and application must still validate data at the execution boundary. A request passing the WAF **does not prove** the payload is valid or the user is authorized.

### 8.3. Rate Limits

Choose appropriate quota keys: **verified client IP**, account, tenant, validated API key, or a combination of signals. IP-based rate limits can wrongly block multiple employees sharing NAT and can be bypassed by distributing load across many IPs.

Set thresholds from **actual baselines**, accounting for legitimate bursts, automatic retries, and peak traffic. Actions may include 429, challenges, temporary blocks, or gateway throttling depending on the platform. Do not apply a single threshold across endpoints with vastly different processing costs.

### 8.4. Geo/IP Filtering and Bot Signals

Geo/IP-reputation policies are merely **risk signals**, not user authentication or intent verification. VPNs, proxies, mobile carriers, cloud hosting, and NAT can make the visible IP differ from actual location. Combine stronger factors like identity, session, behavior, and application verification where needed.

## 9. False Positives: When Managed Rules Block Legitimate Traffic

Scenario: an application lets users post programming tutorials. Articles contain sample strings resembling XSS or SQLi payloads, causing managed rules to flag a risk and the WAF to return 403.

**Do not immediately disable all managed rules.** First verify:

1. Did the request hit the expected host, endpoint, and WAF policy?
2. What are the rule ID, group, version, action, match field, and timestamp?
3. Is the content genuinely valid per the API contract, safely handled by the application, and submitted by an authorized account?
4. Did the error come from the WAF, API gateway, or the application itself? Check the correlation/request ID.
5. Can the exception be narrowed to **a specific data field, endpoint, rule ID, and version**?

### 9.1. Priority Order for Fixing False Positives

| Option | When to Consider | What to Watch Out For |
|---|---|---|
| Fix the app/contract if anomaly stems from poor design | Application sends inconsistent requests or lacks clear validation | Do not force the app to break legitimate behavior just to appease a signature |
| Tune rule/threshold per vendor guidance | WAF offers sensitivity parameters or suitable anomaly thresholds | May reduce detection coverage broadly |
| Switch one managed rule to COUNT in a narrow scope | Need observation while confirming false positives | Requests matching attack patterns won't be blocked by that rule in this scope |
| Exclude only the verified field or variable | A single field like article body triggers frequent matches | Data in the excluded field could carry other payloads |
| Scope-down a rule group by endpoint | Group fits only certain surveyed routes | Excluded routes lose the group's protection |
| Disable whole managed group / Allow full IP | Only as an evaluated, controlled emergency measure | Creates a large blind spot, may bypass downstream rules |

All exceptions should record an **owner**, justification, sanitized legitimate request evidence, **review expiration**, related rule version, and regression test.

### 9.2. Distinguishing COUNT Logs from Actual Blocks

**COUNT/LOG/MONITOR** mode may log signature matches while still letting the request proceed through other rules or to the origin, depending on the engine. Looking only at “match” counts without checking the final action can mislead you into thinking attacks were blocked. Dashboards should show **matched rule**, **rule action**, and **final request disposition** when provided by the platform.

## 10. False Negatives and Blind Spots Beyond Signatures

Even popular managed rules can miss threats:

- Malicious requests altered via **encoding transformations** or differing from how the WAF parser reads content.
- **Request bodies exceeding limits** where the WAF inspects only a prefix, or API protocols not deeply parsed.
- Traffic reaching the **origin directly**, via routes/VPN/peering or hostnames lacking a WAF policy.
- **BOLA/IDOR**, broken authorization, payment logic flaws, or data leaks via valid endpoints.
- **HTTP request desynchronization**, when proxy/WAF and origin interpret framing inconsistently.
- Traffic over **WebSocket, gRPC, GraphQL, HTTP/2, HTTP/3** where WAF feature support is incomplete.

When threat modeling, define **what the WAF protects** and **what falls to network firewalls, identity, API gateway, and application code**. Defense in depth limits impact when a rule fails to match or an inspection point is bypassed.

## 11. Logging and Evidence for Rule Evaluation

A WAF policy must be able to **explain why a request was allowed or blocked**. Commonly needed observability fields:

| Log/Metric Field | Meaning |
|---|---|
| UTC timestamp, edge/region, policy version | Correlate exact time and which config was active |
| Request/correlation ID | Link WAF → reverse proxy → API → application logs |
| Trusted client IP, proxy chain context | Pinpoint source across verified proxy boundaries |
| Host, path, method, HTTP status | Identify endpoint and resulting activity |
| Managed group ID, rule ID, label/anomaly score | Identify detection signal and relevant rule category |
| Custom rule ID and match condition | Trace application-specific policies |
| Rule action and final action | Distinguish COUNT from final BLOCK/ALLOW |
| Origin status, latency, response size (if available) | Distinguish WAF errors from upstream issues |
| Verified tenant/session, if permitted to log | Correlate data with business behavior |

**Sensitive data:** requests may contain Authorization headers, cookies, tokens, personal data, or business payloads. Limit body logging, mask/redact secrets and PII, and enforce log read permissions, retention, and access auditing. Never paste active tokens into support tickets or dashboards.

### 11.1. Operational Metrics

- **Allow/block/challenge/count rates** by hostname, endpoint, and rule ID.
- **Verified false-positive rate**, active exceptions, and expired exceptions.
- **403/429/5xx** and response latency before/after every rule change.
- Percentage of public APIs/hostnames **actually traversing the WAF**, including direct-origin checks.
- Number of managed rule updates pending regression testing and custom rules lacking an owner.
- Log completeness, correlation ID coverage, and delivery latency to SIEM/SOC.

Do not interpret rising block counts as proof of a more effective WAF: it could equally reflect increased bot traffic, post-release false positives, or a change in counting semantics.

## 12. Safe Rule Release Workflow

A policy can disrupt real transactions. Therefore, the release process should unite application teams, Network Security, SOC, and service owners.

~~~mermaid
flowchart TD
    A[Inventory and API contract] --> B[Threat model / select managed groups]
    B --> C[Design custom rules and test cases]
    C --> D[Review priority, scope, exceptions]
    D --> E[Deploy in COUNT/MONITOR if supported]
    E --> F[Analyze legitimate traffic and matched events]
    F --> G[Tune false positives]
    G --> H[Enable selective BLOCK/challenge]
    H --> I[Test allow/deny and origin bypass]
    I --> J[Monitor, roll back if needed, and review changes]
    J --> B
~~~

### Step 1 — Inventory

List domains, APIs, methods, `Content-Type`s, uploads, WebSocket/gRPC if applicable, partner traffic, and admin paths. Identify TLS termination, forwarded headers, and origin endpoints. If non-WAF access paths exist, address them concurrently via firewalls/routing/origin authentication.

### Step 2 — Design and Review

Select managed groups tailored to the app, evaluate rules known to cause false positives, and design custom rules for specific needs. Review **priority, final action, default action, matched data, rate keys, and application impact**.

### Step 3 — Monitor and Test

Enable COUNT/MONITOR if supported by the platform. Observe seasonal legitimate traffic, mobile app requests, partners, corporate NATs, and rarely used endpoints. Inspect **rules that matched even when the final action did not block**.

### Step 4 — Enable Enforcement Incrementally

Roll out via pilot/canary, endpoint, or rule group where supported. Maintain a **previous policy version**, rollback authority, secure management channels, and outage contingency plans. Do not turn on blocking for all managed rules simultaneously without knowing the impact.

### Step 5 — Post-Change Testing and Monitoring

Test allowed and denied flows, API errors, log pipelines, 403/429/5xx rates, and latency. During incidents, use rule ID, request ID, and policy version to isolate scope; roll back or fix the offending rule.

### Step 6 — Maintain Through Changes

Whenever API schemas, methods, paths, or rates change; when providers update managed sets; or when new vulnerabilities/incidents arise, re-evaluate rules and exceptions. Track **live configuration against policy-as-code** to prevent drift or unreviewed direct edits.

## 13. Testing Matrix for Managed and Custom Rules

Testing should run **on authorized systems**, preferring staging or test endpoints with safe data. The goal is verifying mechanics without generating attack load against live systems.

| Test | Type | Scenario | Expected Result | Evidence |
|---|---|---|---|---|
| T-01 | Managed | Valid request containing normal data | Not wrongly blocked | Application success, WAF final action |
| T-02 | Managed | Benign test pattern verified by vendor/internal process to trigger a rule | COUNT/BLOCK per configured mode | Group ID, rule ID, event, and final action |
| T-03 | Managed | Valid content containing code snippets prone to false positives | Not unexpectedly blocked after tuning | Match field, narrow exclusion/override |
| T-04 | Custom | API uses method supported by contract | Processed successfully | HTTP status, WAF log, origin log |
| T-05 | Custom | API receives unsupported method | Rejected per contract at WAF/app | Rule ID or 405 from application |
| T-06 | Custom | Legitimate client reaches normal peak traffic | Not mass rate-limited | Rate metrics, client/tenant context |
| T-07 | Custom | Test endpoint safely exceeds quota | Rate-limited per configuration | Action, quota metric, HTTP response |
| T-08 | Combined | Request matches custom COUNT and managed BLOCK | Final action follows verified semantics | Evaluation order, managed event, and final action |
| T-09 | Combined | Request matches early custom ALLOW and managed group | Reviewed outcome without unintended bypass | Event/trace confirming whether group ran |
| T-10 | Exception | Valid request on excluded field | Allowed while preserving other protections | Exclusion scope, remaining active rules |
| T-11 | Network | Direct origin access under approved test | Blocked by network/origin policy | Firewall log, route, and origin log |
| T-12 | Update | Managed group version upgrade | Business flows do not regress | Regression suite, rule diff, metrics |
| T-13 | Operations | Rollback to prior policy | Service recovers, correct version active | Policy change log, performance, and events |

### 13.1. Basic HTTP Testing Commands

These commands illustrate routine requests only. They do not verify deep anti-exploit effectiveness and should not target state-changing production endpoints without proper data/authorization.

~~~bash
# Check public website over HTTPS and inspect status/headers
curl -sS -i https://app.example.com/

# Check CORS preflight for an API per expected contract
curl -sS -i -X OPTIONS 'https://api.example.com/v1/orders' \
  -H 'Origin: https://app.example.com' \
  -H 'Access-Control-Request-Method: POST'

# Verify an unsupported method per endpoint design
curl -sS -i -X TRACE 'https://api.example.com/v1/orders'

# Measure status and timing to compare before/after policy changes
curl -sS -o /dev/null -w 'http=%{http_code} total=%{time_total}\n' \
  https://app.example.com/
~~~

HTTP **403** may come from the WAF, API gateway, or application; **429** may come from the WAF or another rate limiter. Status alone is insufficient to attribute a rule: you need correlation IDs, per-hop logs, and final actions.

## 14. Rule Governance and Infrastructure as Code

A WAF with many rules easily accumulates **duplicate rules, non-expiring exceptions, untested changes, and configuration drift**. Policy-as-code aids review and traceability, though it does not guarantee every change deploys as intended.

Each rule or exception should record:

| Attribute | Why It Matters |
|---|---|
| **Rule ID/name** | Track in logs and test results |
| **Type and group** | Managed group/version versus custom policy |
| **Owner and change ticket** | Identify accountable person and rationale |
| **Host/endpoint/field/identity scope** | Know exact traffic affected |
| **Action and priority** | Avoid unintended permits or blocks |
| **Design evidence** | API contract, threat model, and addressed risk |
| **Rollout status** | Monitor, canary, block, rollback, or paused |
| **Validation/metrics** | Evidence of valid traffic and deny cases passing |
| **Review/expiration date** | Prune temporary exceptions and obsolete rules |
| **Residual risk** | Scenarios still able to bypass the control |

Review processes should flag: **broad ALLOWs preceding managed rules**, ownerless custom rules, domain-wide exceptions created to fix one field, managed groups left permanently in COUNT without risk acceptance, or new endpoints outside policy scope.

## 15. Combining WAF with Network Security Layers

A WAF is one layer of **defense in depth**. Different assets and attack paths require controls where sufficient context exists:

| Layer | Role Relative to Managed/Custom Rules |
|---|---|
| **Network segmentation, VLAN/subnet, cloud VPC/VNet** | Restrict traffic between Internet, apps, DBs, and admin zones; prevent WAF bypass paths |
| **L3/L4 firewall, security group, NACL** | Permit only edge/proxy traffic to origin ports; deny direct paths as needed |
| **VPN/ZTNA and authentication** | Enforce user and device identity for admin interfaces; never substitute IP allowlists for MFA |
| **API gateway and application** | Schema validation, quotas, user/tenant/object authn/authz, business logic protection |
| **IDS/IPS/NDR** | Observe non-HTTP behaviors and east–west flows outside the WAF |
| **DNS security** | Manage public hostnames, resolvers, records, and DNS changes; DNS alone does not force traffic through WAF |
| **Wi-Fi/NAC/endpoint** | Control internal devices and lateral movement invisible to public WAFs |
| **Anti-DDoS/CDN/ISP** | Absorb volumetric floods and connection saturation ahead of HTTP when required |
| **SOC/SIEM and incident response** | Correlate WAF rule events with application, identity, and infrastructure telemetry |

### Why Is a WAF Alone Not Enough?

When an attacker holds a valid account, they can invoke an API with syntactically valid requests to access **another user's objects** if the application lacks authorization checks. Managed signatures are unlikely to flag this; path/method custom rules likewise lack business permission awareness. You must enforce **application authorization**, log user/object access, and evaluate abuse in the threat model.

Conversely, an overly strict WAF can block health checks, uploads, CORS, API clients, or valid VPN traffic; the system looks “secure on paper” while losing availability. Blocking decisions must accompany operational testing.

## 16. Three Real-World Handling Scenarios

### Scenario A — Managed SQLi Rule Wrongly Blocks Product Description Field

An application allows entering product descriptions containing valid SQL examples. After a managed rule group update, many POST requests receive 403.

**Investigation:** correlate update timestamp, group/rule ID, match field, final action, and request ID; verify the application encodes/validates safely. Then apply a **narrow exclusion or override** for the exact field, route, and offending rule, and run regression tests covering valid requests and authorized risk scenarios.

**Avoid:** disabling the entire managed group or ALLOWing all office IPs due to one broken endpoint.

### Scenario B — Custom ALLOW for a Partner Disables Managed Rule Inspection

Operations added a custom ALLOW for all partner IPs ahead of managed groups. In an engine with terminating actions, requests from those IPs skip web-exploit pattern checks.

**Investigation:** inspect precedence and final-action semantics, which traffic truly warrants trust, whether the partner shares NAT, and the risk of partner account/device compromise. Replace the policy with a **narrow endpoint/rule exception** or appropriate trust model; preserve required WAF checks and verify via tests T-08/T-09.

**Lesson:** a “trusted source” does not mean every payload from that source is safe.

### Scenario C — Custom Rate Limit Locks Out Users Behind NAT

A website sets an IP-based limit on `/login`. During a morning login surge, multiple employees behind an office NAT receive 429 despite normal individual request rates.

**Investigation:** check time-series baselines, trusted client IP extraction, number of users sharing NAT, bot signals, retry volume, and options to limit by valid identity/session. Tune keys and thresholds, distinguishing pre-auth and post-auth limits; monitor 429s and login success rates post-rollout.

**Avoid:** whitelisting the entire corporate network from all anti-abuse rules just to eliminate 429s.

## 17. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| “Managed rules are on, so every endpoint is protected.” | Still depends on scope, mode, path, version, parser, and WAF limits. |
| “Vendor-managed rules don’t need testing.” | Updates can alter behavior and introduce false positives/negatives. |
| “High-priority custom rules always improve security.” | Precedence and terminating actions can create bypasses if ALLOW is too broad. |
| “COUNT logging an attack means it was blocked.” | COUNT/monitor usually just observes; always check the final action. |
| “You can exclude an entire endpoint when one field gets misblocked.” | Keep exclusions as narrow as needed to fix the cause without losing other protections. |
| “IP allowlists authenticate identity.” | IPs can be shared, dynamic, or represent proxies/NAT; use proper identity and authentication. |
| “A SQLi rule set guarantees no data leaks.” | Risks also stem from authz, misconfiguration, logic flaws, and non-WAF paths. |
| “Pointing DNS to the WAF prevents bypass.” | Network/origin enforcement is required; direct-origin paths may still exist. |
| “One rule set fits every API.” | Contracts, methods, payloads, clients, and protocol limits vary. |

## 18. Pre-Production Policy Checklist

- [ ] Clearly identify which endpoints, domains, API contracts, and traffic actually traverse the WAF.
- [ ] Confirm TLS termination, trusted client IP extraction, and the engine's body-reading capabilities.
- [ ] Attach the right managed groups, versions, modes, and protection scopes.
- [ ] Verify custom rules by hostname, path, method, body/headers, identity, and thresholds.
- [ ] Check precedence order, terminating actions, and any ALLOW rules that might skip managed groups.
- [ ] Create overrides/exclusions only for rules, endpoints, and fields with false-positive evidence.
- [ ] Assign owner, review deadline, justification, and test cases for each exception.
- [ ] Avoid rigid IP-only rate limits where NAT, proxies, or multi-tenancy exist.
- [ ] Test valid requests, forbidden requests, combined COUNT/ALLOW cases, and origin bypass.
- [ ] Include regression tests whenever APIs, proxies, TLS, or managed rule groups change.
- [ ] Correlate WAF, proxy, application, identity, and firewall logs using suitable correlation IDs.
- [ ] Protect sensitive log fields; never paste tokens/passwords into tickets.
- [ ] Monitor 403/429/5xx rates, latency, error rates, and false positives post-rollout.
- [ ] Protect policy management permissions with IAM/MFA, change control, and audit history.
- [ ] Keep prior policy versions, tested rollbacks, and contingency plans for edge/WAF outages.
- [ ] Combine network segmentation, origin ACLs, IDS/IPS, VPN/ZTNA, and application authorization.

## 19. Self-Check Questions

**1. How do managed rules and custom rules differ?**  
Managed rules are maintained by a vendor/community and typically address common threat patterns; custom rules are designed by the organization for specific endpoints, APIs, traffic sources, and constraints. Both require testing.

**2. Why can an early custom ALLOW weaken protection?**  
In WAFs where ALLOW is a terminating action, matching requests will not continue through subsequent managed groups. Always verify exact product semantics.

**3. When a description field containing valid code snippets is blocked by a managed rule, what should you do?**  
Confirm the false positive via rule ID, match field, and app logs, then prefer a **narrow** exclusion/override with an owner, expiry, and regression test; avoid disabling the whole rule group.

**4. Is COUNT equivalent to BLOCK?**  
No. COUNT/monitor logs per platform mechanics; requests may continue processing. Always check the final action.

**5. Why can a rule allowing only POST on an API break a browser application?**  
Browsers may send OPTIONS for CORS preflight; the contract might also require GET/PATCH/DELETE. Verify actual methods before blocking.

**6. If a WAF already runs managed SQLi rules, are prepared statements still necessary?**  
Yes. A WAF cannot block every variant and can be bypassed; applications must use parameterized queries and least-privilege DB permissions.

**7. How do you verify that a managed rule group update is safe?**  
Compare versions and diffs, run allow/deny tests, check events/403/429/5xx and performance, prepare a rollback, and monitor real users and false positives post-rollout.

**8. Why are network segmentation and origin firewalls needed despite a CDN WAF?**  
The WAF cannot control traffic sent directly to the origin or via internal paths. Routing, security groups, ACLs, and edge-origin authentication must enforce the intended traffic path.

## 20. References

- [OWASP Core Rule Set (CRS)](https://coreruleset.org/): example of a managed/open-source rule set using pattern detection and anomaly scoring.
- [OWASP Web Application Firewall](https://owasp.org/www-community/Web_Application_Firewall): WAF concepts and role in application defense.
- [OWASP Top 10](https://owasp.org/www-project-top-ten/): context on web application risk categories.
- [OWASP API Security](https://owasp.org/API-Security/): API threats, especially access control flaws unsolvable by WAF signatures alone.
- [OWASP Application Security Verification Standard (ASVS)](https://owasp.org/www-project-application-security-verification-standard/): foundation for verifying web application and API security.
- [NIST SP 800-41 Rev. 1 — Guidelines on Firewalls and Firewall Policy](https://csrc.nist.gov/pubs/sp/800/41/r1/final): policy governance, rule management, and network defense.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP semantics, methods, and response status codes.

**Key takeaway:** Managed rules provide broad detection capabilities; custom rules align the WAF with application architecture and needs. An effective policy requires **accurate coverage, proper actions and ordering, narrow exceptions, testing evidence, and update tracking**, while relying on authentication, application authorization, network firewalls, segmentation, and monitoring to manage residual risk.
