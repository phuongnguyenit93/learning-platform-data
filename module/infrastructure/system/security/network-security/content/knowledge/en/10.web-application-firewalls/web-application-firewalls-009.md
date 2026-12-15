# False Positives in Web Application Firewalls: Detection, Investigation, and Reducing Misblocks

A customer sends a valid request to an application yet receives **HTTP 403** because the Web Application Firewall (WAF) mistakenly classifies that request as malicious. This is called a **false positive**. The problem is not merely a technical alert: users may be unable to log in, search features stop working, partner APIs throw errors, or transactions fail. Conversely, disabling too many rules just to avoid misblocks can let real attacks slip through.

In the **SECURITY_NETWORK_SECURITY** module, a WAF is a web-application protection layer complementing network segmentation, network-layer firewalls, VPNs, IDS/IPS, DNS security, Wi-Fi, and cloud architecture. Analyzing false positives requires combining **traffic visibility, business-flow understanding, threat modeling, and policy governance**. The goal is **minimizing disruption to legitimate traffic without stripping essential protections**.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **true positives, false positives, true negatives, and false negatives** in WAF outcomes.
2. Explain why signatures, anomaly scoring, bot detection, and rate limits can trigger false positives.
3. Verify a misblock case using **request ID, rule ID, action, WAF logs, and application context**, rather than status codes alone.
4. Compute and interpret **false positive rate (FPR), precision, and recall**, while measuring user impact.
5. Propose **minimal-scope tuning** with an owner, expiration, regression tests, and rollback capability.
6. Separate WAF errors from errors caused by reverse proxies, API gateways, network firewalls, authentication, or the application itself.

## 2. How a WAF Observes Traffic and Makes Decisions

A **Web Application Firewall** inspects HTTP/HTTPS at a point able to read relevant data, typically a CDN, reverse proxy, application gateway, or cloud WAF service. Depending on the platform, it inspects URLs, HTTP methods, headers, cookies, query strings, bodies, session attributes, IP/client signals, and request rates.

~~~text
               User / API client
                      │
                    HTTPS
                      │
              [CDN / WAF edge]
                      │
        Decrypt HTTP if permitted
                      │
         Evaluate rules & context
              /                 \
      Allow / Log           Block / Challenge
           │                      │
           ▼                      └── Log event
     [Load balancer]
           │
       [Application]
           │
         [Data]
~~~

A WAF can execute several action types:

| Action | Meaning | Relationship to False Positives |
|---|---|---|
| **Log / Count / Monitor** | Logs signal without blocking directly via that rule | May be a **false alarm**, not yet a false block |
| **Block / Deny** | Rejects request, typically returning HTTP 403 or custom error page | Causes business errors if the request is valid |
| **Challenge** | Demands extra proof such as browser checks or CAPTCHA | Valid users and API clients may fail to complete it |
| **Rate limit / Throttle** | Caps frequency, potentially returning HTTP 429 | Batch jobs, shared-NAT users, or valid APIs can be throttled wrongly |
| **Allow / Skip checks** | Permits request or skips certain checks | Must be tightly controlled to prevent rising false negatives |

Not every WAF product supports every action. **HTTP 403 alone does not prove the WAF blocked the request**: that status can also originate from the application, CDN, API gateway, IAM, reverse proxy, or another control layer.

### HTTPS and Inspection Points

To inspect HTTP bodies inside HTTPS, the WAF normally sits at a **TLS termination point** or has access to decrypted data. A device seeing only encrypted TLS flows on the wire cannot automatically read HTTP parameters. For HTTP/2 and HTTP/3/QUIC, inspection capabilities and pipelines depend on the specific proxy/WAF design.

## 3. Distinguishing FP, TP, FN, and TN

Two independent aspects must be assessed: the **true nature of the request** and the **WAF's classification outcome**.

| Reality | WAF Flags as Malicious | WAF Treats as Valid |
|---|---|---|
| **Genuinely malicious request** | **True Positive (TP):** correctly detected | **False Negative (FN):** missed |
| **Genuinely legitimate request** | **False Positive (FP):** wrongly flagged | **True Negative (TN):** correctly passed |

Examples:

- A user searches technical documentation containing SQL-like syntax. An injection rule misidentifies and blocks it. Once confirmed valid, this is an **FP**.
- A real exploit request detected and blocked by the WAF is a **TP**.
- A legitimate request permitted and handled normally by the application is a **TN**.
- A real exploit request missed by the WAF is an **FN**, even if the application or another layer still stops it.

To classify an event as a **false positive**, you need evidence the request is genuinely valid. A rule match returning 403 is only a **signal**, not a final verdict. Also separate **detection FPs** from **false blocks**: if the WAF only logs without blocking, user impact differs completely from denying a valid request.

## 4. Common Causes of False Positives

### 4.1. Signatures Matching Strings Without Business Context

Rules detecting injection, XSS, or anomalous patterns often inspect keywords and special characters. However, valid inputs also contain them:

- Searches in programming, database, or SQL-tutorial systems.
- Markdown, HTML, code-snippet editors, and technical posts.
- Text containing brackets, quotes, slashes, expressions, and Unicode characters.
- APIs serializing documentation or encoded content into JSON.

An SQL keyword inside an **article body field** does not carry the same semantics as input concatenated into a backend database command. A WAF cannot always discern the application's **data-versus-code boundary**.

### 4.2. Anomaly Scoring and Blocking Thresholds

Some rule sets, such as deployments of the **OWASP Core Rule Set (CRS)**, accumulate points across multiple rules. When the total reaches the configured threshold, the request is blocked.

~~~text
Valid request with several hard-to-classify traits
                      │
              Rule A matches (+a)
                      │
              Rule B matches (+b)
                      │
              Rule C matches (+c)
                      │
                      ▼
                 Total score
                      │
        Compare against policy threshold
                      │
               Allow or Block
~~~

This is a conceptual model, not a uniform formula across all WAFs. False positives can emerge from **multiple rules compounding**. Raising the threshold site-wide reduces misblocks while simultaneously **weakening detection of real attacks** on unrelated endpoints.

### 4.3. Data Structures and Protocols Breaking Assumptions

| Legitimate Flow | Why It May Be Misflagged | What to Check |
|---|---|---|
| Advanced search | Operators or strings resembling query syntax | Search field schema and how backend uses input |
| HTML/Markdown editors | Tags, symbols, and code match signatures | Storage field, output encoding, and matched rules |
| JSON APIs | Nested fields, escape sequences, or large bodies | `Content-Type`, parser, size, matched field |
| Multipart uploads | Filenames, metadata, formats, and size | Upload limits, file types, application flow |
| GraphQL | Long structured queries or many objects | Schema, method, depth, and valid operations |
| SSO/OIDC/SAML callbacks | Long tokens/cookies/query strings, encoded structures | Auth flow logs; avoid exposing tokens |
| Batch/webhook APIs | High request volume in short windows | Quotas, client identity, retry logic, and NAT |
| Multilingual data | Unicode, normalization, and encoding differences | How client, WAF, and backend decode |

Never blindly exclude an **entire request body** simply because one field legitimately carries special characters.

### 4.4. Endpoint-Agnostic Policies

A rule appropriate for login may be overly strict for batch APIs or content editors. When a WAF fails to differentiate **host, path, HTTP method, content type, role, or client type**, a single global policy easily breaks unrelated functions.

For instance, sharing one request-rate threshold across login and data-sync APIs will disrupt valid batch jobs. Tuning should align with each flow's true purpose.

### 4.5. Bot Signals, Reputation, and Rate Limiting

Some WAF or bot-management layers evaluate reputation, behavior, challenges, CAPTCHAs, and request velocity. Misclassifications arise from:

- Users sharing a public NAT IP.
- Partner APIs unable to solve JavaScript challenges.
- Legitimate traffic spikes during launches or campaigns.
- Valid monitoring systems/crawlers exhibiting non-browser patterns.
- Inaccurate geo, `User-Agent`, or IP reputation signals.

For this group, tweaking an injection signature will **not fix** the misblock. Identify the actual decision mechanism.

## 5. Investigation Clues and Isolating the Failing Layer

Signs suggesting a false positive:

1. HTTP 403/429 or challenge rates jump immediately after a managed rules update.
2. Only one endpoint or valid content pattern fails while other flows succeed.
3. WAF logs a rule ID and action matching the failed request's timestamp.
4. The backend has no record of the request while the WAF edge logged a block with the same request ID.
5. Authenticated users hit repeated challenges, or machine-to-machine APIs receive unsolvable challenges.
6. Rate limits trigger when valid users share a NAT IP.

Yet **these are only hypotheses**. Pinpoint the exact decision point:

~~~text
Client
  │
  ├── DNS/TLS failed? ─────> Check DNS, network, certificates
  │
  ▼
CDN / Reverse proxy / WAF
  │
  ├── WAF action = BLOCK? ─> Check rule, scope, logs
  ├── Rate limit? ─────────> Check quotas and client identity
  ▼
Load balancer / API gateway
  │
  ├── Gateway returned 403? > Check auth/authz and quotas
  ▼
Application
  │
  ├── App returned 403/422? > Permissions or invalid input
  ▼
Backend
~~~

A request may pass the WAF cleanly and be **rightly rejected by the application** per policy. Adjusting the WAF in that case targets the wrong layer.

## 6. Collecting Sufficient, Accurate Evidence

| Log Field | Why Needed? |
|---|---|
| **Timestamp and timezone** | Correlate events across client, CDN/WAF, proxy, and app |
| **Request ID / trace ID** | Match the exact same request across layers |
| **Host, path, HTTP method** | Identify endpoint and business flow |
| **Rule ID / group / version** | Identify which policy applied |
| **Action, HTTP status** | Separate log/count, block, challenge, and rate limit |
| **Matched variable / field** | Locate exact query, header, cookie, or JSON field matched |
| **Client IP and trusted proxy chain** | Pinpoint source per real config, ignoring forged headers |
| **Score and behavioral signals** | Understand multi-rule scoring where supported |
| **User/session/operation** | Confirm the request's business intent |
| **Origin reached / backend log** | Verify whether the request reached the app or stopped earlier |

**Simulated log example:**

~~~text
timestamp:       2026-11-28T10:12:30+07:00
request_id:      req-lab-1052
host:            docs.example.test
method:          POST
path:            /api/articles/search
client_class:    authenticated-employee
rule_id:         rule-search-example
ruleset_version: managed-2026-11
matched_field:   json.body.search_text
action:          BLOCK
response_status: 403
origin_reached:  false
business_event:  document-search
~~~

This is an **illustrative log**, not a specific vendor's schema. `origin_reached` must be verified against proxy/application logs rather than inferred solely from HTTP 403.

### Protecting Data During Investigations

Payloads may carry access tokens, cookies, emails, customer data, or sensitive search terms. When filing tickets:

- Prefer request IDs, field names, metadata, and redacted values.
- Never copy **raw `Authorization` headers, passwords, session cookies, or active tokens**.
- Enforce log read permissions, retention limits, and secure evidence-sharing channels.
- Avoid copying real internal data into unauthorized labs or external tools.

Headers like **`X-Forwarded-For`** are trustworthy only when a **`trusted proxy chain`** is configured properly. Clients can spoof this header; never treat it alone as identity for allowlists or quotas.

## 7. Workflow for Triaging a False Positive

1. **Assess impact:** which feature broke, request percentage, affected users/partners, start time, and business priority.
2. **Locate the blocker:** match request ID, inspect WAF action, rule ID, policy version; verify whether origin received the request.
3. **Verify legitimacy:** app owner confirms method/path/schema, business need, and safe backend handling; investigate if malicious indicators remain.
4. **Reproduce safely:** use lab accounts and non-sensitive data to replay the corresponding valid request.
5. **Identify root cause:** signature, anomaly score, parser, `Content-Type`, upload limit, rate limit, bot challenge, or app change.
6. **Assess tuning risk:** if a check is relaxed, which attack requests might lose detection?
7. **Propose minimal change:** target exact host/path/method/field/rule; set owner, expiry/review, logging, and rollback.
8. **Run verification tests:** valid requests must succeed while approved security test cases remain detected/blocked.
9. **Post-change monitoring:** compare business errors and WAF signals before/after; close the ticket once evidence suffices.

### Structured Ticket Template

~~~text
Incident:          WAF-FP-01
Time window:       [timestamp + timezone]
Endpoint:          [host, method, path]
Business impact:   [affected users/transactions/error rate]
Request reference: [request ID, redacted data]
WAF observation:   [rule ID, version, matched field, action]
Validity evidence: [business flow, schema, app owner confirmation]
Root cause:        [signature, threshold, parser, bot, quota...]
Proposed change:   [narrowest scope, owner, review date]
Security impact:   [what protection changes and residual risk]
Tests:             [valid and security tests]
Rollback:          [reversion procedure]
Conclusion:        [CONFIRMED FP / UNCONFIRMED / NOT FP]
~~~

**UNCONFIRMED** matters when request legitimacy is unproven. Never disable broad protections merely to guess at a root cause.

## 8. Metrics: FPR, Precision, Recall, and False Block Rate

| Metric | Formula | Meaning |
|---|---|---|
| **False Positive Rate (FPR)** | `FP / (FP + TN)` | Out of valid requests, what share was wrongly flagged? |
| **Precision** | `TP / (TP + FP)` | Out of requests flagged malicious, what share truly was malicious? |
| **Recall / True Positive Rate (TPR)** | `TP / (TP + FN)` | Out of genuinely malicious requests, how many were caught? |
| **False Negative Rate (FNR)** | `FN / (TP + FN)` | Share of malicious requests missed |
| **False block rate** | `Valid requests BLOCKED / total valid requests` | Impact of **blocking**, excluding non-blocking alerts |

**Numeric example:** An independently labeled evaluation set holds **10,000 valid requests** and **100 malicious requests**. The WAF catches **80** malicious (TP), misses **20** (FN), misflags **50** valid (FP), and passes **9,950** valid (TN).

~~~text
FPR       = 50 / (50 + 9950) = 0.5%
Precision = 80 / (80 + 50)    ≈ 61.54%
Recall    = 80 / (80 + 20)    = 80%
FNR       = 20 / (80 + 20)    = 20%
~~~

Even a **0.5%** FPR causes major pain at high traffic volume or on critical checkout/login flows. Precision depends heavily on **base rate**: valid requests vastly outnumber genuine attacks.

**Production measurement limits:** true ground-truth labels rarely exist for all live traffic, especially FN/TN. Figures are usually **estimates from labeled samples** or test suites, not exact global production rates. Alongside request counts, track **affected users, failed transaction rates, recovery time, and false challenges**.

## 9. Bounded Tuning: Fix the Actual Root Cause First

The principle is changing the **smallest condition necessary** to resolve the false positive while keeping other controls active.

### Order of Preference

1. **Fix app/client if data breaks conventions:** wrong `Content-Type`, schema violations, aggressive retries, or inconsistent proxy forwarding.
2. **Scope by endpoint:** exact host/path/method legitimately accepting the misflagged data type.
3. **Scope by field and rule:** where supported, exclude only the specific field from the specific FP rule so other rules still inspect it.
4. **Consider localized threshold or action adjustment:** use log/count temporarily under risk policy if further observation is required.
5. **Avoid global relaxations unless truly necessary:** disabling entire managed rule groups or lowering site-wide sensitivity increases FN.

### Conceptual Exception Policy Example

An application accepts free-form text in the JSON field **`search_text`** on **`POST /api/articles/search`**. An injection rule wrongly flags technical documentation searches. After verifying safe backend schema handling, security may propose:

~~~yaml
# Conceptual example, NOT executable syntax for a real WAF.
scope:
  host: docs.example.test
  path: /api/articles/search
  method: POST
  content_type: application/json
  field: json.body.search_text
exception:
  affected_rule: rule-search-example
  action: exclude_only_this_field_from_this_rule
  remaining_rules: keep_enabled
governance:
  owner: security-and-application-team
  reason: verified-legitimate-search
  review: after-next-ruleset-update
  logging: keep-decision-metadata
~~~

Not every WAF supports exclusions at this granularity. If yours does not, consider adjusting application structure or choosing an alternative mitigation **after risk assessment**.

**Avoid overly broad fixes:**

~~~text
ALLOW all traffic to /api/articles/*
DISABLE all managed rules for the entire website
ALLOW all requests from a shared public NAT IP range
~~~

These skip inspection across unrelated endpoints and fields. Creating a WAF exception also **never replaces** backend input validation, parameterized queries, output encoding, authentication, and authorization.

### Rate Limits and Bot Challenges Require Different Tuning

For **HTTP 429**, review quotas/rates per IP, API key, or user. When partner APIs share NAT IPs, IP quotas misrepresent real client counts. For **challenges hitting machine-to-machine clients**, implement proper client auth/classification rather than unconditional allowlists.

## 10. Impact of Exceptions on the Threat Model

Every WAF rule mitigates a class of risky requests. When exempting a field or endpoint, ask:

- Which assets are exposed: user accounts, data, transactions, availability, or admin APIs?
- If the app ever handles that input unsafely, does the **potential exploit path** widen?
- Which compensating controls remain active: schema validation, prepared statements, output encoding, authorization, rate limits, IDS/IPS?
- Could the exception create a bypass for unintended operations, methods, or roles?
- Are decrypted data, CDN/WAF routing, and direct-to-origin paths consistently guarded?
- Can exception abuse be detected via logs, metrics, or regression tests?

Not all exceptions carry equal risk. Exposure hinges on **input trust level, backend handling, client authentication, scope, and remaining defense layers**. Sound WAF tuning unites application and security teams.

## 11. From Detection to Safe Deployment

| Phase | Required Output | Safety Condition |
|---|---|---|
| Detection | Ticket with endpoint, request ID, rule/action, impact | Do not share sensitive payloads |
| Verification | Evidence of request legitimacy and blocking point | Do not infer from 403 alone |
| Risk analysis | Threat covered by rule and protection lost | Reviewed by app owner and security reviewer |
| Proposal | Minimal change, rationale, and scope | Assigned owner, review date, and rollback |
| Testing | Approved valid and security test cases | No real user data or unauthorized exploit probes |
| Deployment | Versioned configuration | Monitor errors, WAF logs, and application |
| Post-check | Before/after metric comparison | Other protective layers remain intact |
| Periodic review | Confirm exception still needed or remove | Prevent indefinite exceptions |

Some WAFs offer **monitor/log/count mode** to test new rules before blocking. This helps within acceptable risk bounds. However, for rules guarding critical active threats, do not downgrade the whole site to observe mode over a few false alerts.

### When Emergency Changes Are Necessary

If a false positive halts critical business transactions, still:

1. Confirm the WAF is the cause and measure impact.
2. Choose the **narrowest** exception; avoid site-wide exemptions.
3. Record approver, expiration, rollback procedure, and residual risk.
4. Increase monitoring on the relaxed endpoint.
5. Test immediately after the change and schedule exception review.

## 12. Regression Testing: Reduce FP Without Raising FN

Re-running only the previously blocked request is **insufficient**. Test suites need both legitimate requests and approved security scenarios:

| Test Group | Scenario | Expectation |
|---|---|---|
| Legitimate-01 | Valid text search previously blocked by WAF | Application succeeds normally |
| Legitimate-02 | Simple search without special characters | Unaffected |
| Legitimate-03 | Uploads and other endpoints outside exception scope | Existing protection decisions unchanged |
| Security-01 | Lab-approved security test requests | Required rules still detect/block as designed |
| Security-02 | Unauthorized application access | Application authorization still denies |
| Scope-01 | Similar payload on a different path | Must not inherit out-of-scope exception |
| Scope-02 | Different method, field, or `Content-Type` | Must not accidentally drop inspection |
| Operations-01 | Logs, request IDs, and metrics post-tuning | Observability evidence stays complete |

### Test Report Template

~~~text
Test ID:         WAF-FP-REG-01
Environment:     [lab / staging / production approved]
Policy version:  [before and after]
Request ID:      [redacted ID]
Host / path:     [verified values]
Method:          [GET / POST ...]
Matched rule:    [rule ID or none]
WAF action:      [log / count / allow / block / challenge]
Origin outcome:  [HTTP code and business result]
Expected:        [desired outcome]
Observed:        [actual outcome]
Evidence:        [WAF/app log, trace]
Result:          [PASS / FAIL / INCONCLUSIVE]
~~~

Use **INCONCLUSIVE** when you cannot prove the request traversed the intended WAF/policy or cannot separate WAF vs. app errors. Never mark PASS merely because a request failed without evidence a security rule stopped it.

## 13. Case Study: Document Search Feature Blocked

**Hypothetical context:** An enterprise deploys a CDN WAF in front of an internal documentation portal. Authenticated staff use **`POST /api/articles/search`** to look up technical articles. Following a managed rules update, some valid technical searches start returning HTTP 403, never reaching the application.

~~~text
Before update:
  /api/articles/search -> HTTP 200 for valid users
After update:
  Some requests -> HTTP 403 at WAF
  Rule ID: rule-search-example
  Action: BLOCK
  Field: json.body.search_text
  App log: no matching request_id
  Business impact: portion of document searches failing
~~~

This is **simulated** data, not alleging a defect in any specific product.

### Resolution Workflow

1. Correlate ruleset update time with when errors began.
2. Match request ID, method, path, field, rule ID, and WAF action; verify origin never received the requests.
3. App owner confirms **`search_text`** permits free-form technical text and the backend handles it safely.
4. Inspect the triggering rule or anomaly score, separating signatures from bot/rate-limit rules.
5. Design an exception scoped to **that exact field/rule/route** or an app fix; keep other rules active.
6. Re-run valid requests, related flows, and approved security test suites.
7. Monitor 403 rates, user error counts, and attack indicators post-change.
8. Schedule exception review upon backend or managed-rule updates.

If requests turn out to violate schema or fail backend authorization, the WAF did not misblock. Fix the actual failing layer rather than adding an unjustified WAF exception.

### Practice Questions

1. If the WAF only COUNTs a valid request while the app returns HTTP 200, is that a **false block**?
2. Why do rule ID and matched field enable better exclusions than looking only at user IP?
3. Why should you not raise the global anomaly threshold just to fix one search endpoint?
4. If post-tuning valid requests pass yet a security test stops being detected, has the change met its goal?
5. If HTTP 403 came from the application itself, which WAF rule should ops change?

## 14. False Positives Across Layers: WAF, Firewall, IDS/IPS, and Cloud

| Component | Primary Role | Why Easily Confused with WAF? |
|---|---|---|
| **L3/L4 stateful firewall** | Controls connections by IP/port/state | Drops or times out before requests reach the WAF |
| **WAF / reverse proxy** | Inspects HTTP/HTTPS and app rules | Can return HTTP 403/challenges directly |
| **IDS/IPS** | Detects/blocks activity at monitoring points | One request can trigger alerts across multiple tools |
| **NAC/VPN** | Authenticates users/devices and network paths | Valid VPN users can still hit WAF or backend blocks |
| **DNS/CDN** | Routes domains and edge traffic | Caches, routes, or edge policies return distinct errors |
| **API gateway/IAM** | AuthN, authZ, quotas | Emits HTTP 401/403/429 unrelated to WAF |
| **Application** | Validation, sessions, business logic | 403/422 errors may reflect intended app rules |

**A request permitted by the WAF is not automatically authorized by the application.** Backends must keep input validation, parameterized queries, output encoding, authentication, and authorization. Nor does a perimeter WAF see internal **east–west** service traffic bypassing it.

With multiple WAFs (CDN edge, gateway, host-based), map **TLS termination points, policy enforcement locations, routing, rule versions, and log sources**. Logs from one device cannot prove global policy enforcement if alternate paths exist.

## 15. Preventing False Positives by Design

- **Document APIs:** define HTTP methods, schemas, body limits, free-text fields, and valid client types.
- **Engage app owners:** security must understand uploads, HTML editors, batch APIs, and domain quirks.
- **End-to-end correlation IDs:** CDN/WAF → gateway → application → monitoring.
- **Separate policies by intent:** browser bot challenges rarely suit machine-to-machine APIs.
- **Stage managed rule updates:** evaluate in staging or monitor/log mode within approved bounds using sanitized sample traffic.
- **Govern exceptions:** owner, rationale, scope, review date, version, and test results.
- **Track business KPIs:** login success, search success, payment completion, API latency alongside block counts.
- **Preserve backend defenses:** WAF tuning never replaces input sanitization and authorization.
- **Account for IPv4/IPv6, VPNs, proxies, and cloud:** the same feature can traverse different enforcement points.

### Tuning Request Review Checklist

| Question | Expected Standard |
|---|---|
| Evidence of valid request and exact WAF action? | Request ID, rule ID, matched field, app owner confirmation |
| Separated false alert from false block/challenge? | Recorded real client impact |
| Exception scoped to host/path/method/field/rule? | No broader than necessary |
| Assessed increased false-negative risk? | Security reviewer and security tests |
| Tested unrelated endpoints? | Regression suite covers out-of-scope paths |
| Rollback, owner, and review schedule defined? | Exception can be revoked rapidly |
| Do logs protect personal data and secrets? | No sensitive tokens/payloads shared |
| Before/after metrics measured? | Error rates, affected users, rule hits |

## 16. Common Mistakes

| Mistake | Why Wrong or Dangerous | Appropriate Handling |
|---|---|---|
| “HTTP 403 is always the WAF” | Apps/gateways/IAM also return 403 | Correlate request ID, action, and per-layer logs |
| “Rule match means real attack” | Signatures misflag valid inputs | Verify business flow, schema, and context |
| “Log/count is a false block” | No direct blocking occurred | Separate detection FP from client impact |
| “Turning off the whole WAF is fastest” | FN risk spikes site-wide | Narrow exclusions, monitoring, and rollback |
| “Raising global anomaly threshold is always safe” | Other endpoints lose detection | Tune per field/route/rule where suitable |
| “IP allowlisting authenticates partners” | NAT, proxies, IP churn, and spoofed headers | Identity/API keys/mTLS and least privilege |
| “One valid request succeeding means done” | Protections against malicious requests may have vanished | Regression test valid and security cases |
| “No app log means WAF blocked it” | DNS, routing, proxies, or logging drops also hide traces | Check WAF actions and traces |
| “Small FPR isn’t worth worrying about” | Small rates at high volume cause many errors | Measure affected users, transactions, and MTTR |
| “Create an exception once and keep forever” | Apps, rules, and risks change | Owner, expiry/review, periodic audits |

## 17. Self-Check Questions

1. A valid request is flagged by the WAF with action COUNT only, not blocked. Which outcome category is this? Is it a false block?
2. Why can a code snippet in an article body trigger an injection-rule FP?
3. Given **20 FPs and 3,980 TNs**, what is the FPR? Given **60 TPs and 20 FPs**, what is precision?
4. Why must you confirm whether a request reached the origin or stopped at the edge?
5. Why is the matched field more valuable than looking solely at user IP?
6. List three risks of allowlisting an entire public NAT IP range.
7. A partner API receives HTTP 429: what data distinguishes API quota limits from WAF rate limits?
8. Why is excluding one field on one endpoint usually safer than disabling a whole rule group?
9. Which test cases prove tuning reduced FP without unexpectedly expanding FN?
10. What should a ticket contain so another team can safely revoke an exception months later?

## 18. Core Takeaways

**A WAF false positive occurs when a genuinely valid request is misclassified as malicious.** It can cause false alerts, misblocks, disruptive challenges, or unintended throttling. **Not every 403/429 comes from the WAF, and not every rule match is a real attack.** Cross-check request IDs, rules/actions, blocking point, app logs, and business context before concluding.

Effective remediation **tunes the true cause, exact rule, exact field, and tightest scope**, weighing both user impact and false-negative risk. Processes require privacy-safe evidence, verification, risk review, minimal exceptions, regression testing, monitoring, rollback, and periodic review. A WAF remains **one layer in a defense architecture**: firewalls, segmentation, NAC, VPNs, IDS/IPS, DNS security, and backend controls must run in parallel.
