# Repeated rejected input: monitoring repeatedly rejected inputs to detect injection probing

## 1. What is repeated rejected input?

An application receives data via HTTP, WebSockets, GraphQL, gRPC, CLI, queues, webhooks, or file imports. Sometimes data is **invalid or unauthorized** and gets rejected at a control boundary:

- A request body fails JSON Schema matching.
- An ID or enum falls outside accepted values.
- A filter contains an out-of-allowlist operator/field.
- A URL uses a disallowed scheme/host.
- A filename includes forbidden path segments.
- A query is too deep or resource-intensive.
- A WAF/API gateway rule flags anomalous expressions.
- A caller exceeds rate limits or lacks resource permissions.

**Repeated rejected input** describes **input-rejection events recurring across one or more related patterns**—such as the same source, API operation, violation type, or tenant cohort over a time window.

Key emphasis: **a single rejection does not prove an attack**, and **a streak of rejections still does not conclusively prove the source is exploiting injection**.

An outdated SDK, a client missing fields after an upgrade, a misconfigured sync job, or a browser form re-submitting requests can also generate numerous 400/422 errors. Good monitoring spots risk signals **while separating technical bugs from legitimate traffic**.

This lesson belongs to the **Monitoring** chapter of `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. The module covers injection flaws where untrusted data is interpreted as commands, queries, or executable syntax—SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection—alongside parameterization, output encoding, testing, and context-aware defense. Here, the focus is **behavioral detection and defensive operations** when inputs are rejected; monitoring must never replace safe APIs.

### Learning objectives

After this lesson, learners will be able to:

1. Define a **rejection event** clear enough for aggregation without capturing sensitive raw payloads.
2. Distinguish **validation rejection**, **authorization denial**, **WAF block**, **rate limit**, and **internal error**.
3. Choose appropriate **identity/correlation keys** across IP, principal, API key, tenant, session, and route.
4. Design **count, ratio, unique target, diversity, burst, and trend** metrics over time windows.
5. Apply sliding windows, minimum floors, deduplication, and baselines to curb false positives.
6. Understand limitations of in-memory counting compared to Redis, stream processors, and distributed workers.
7. Design structured logs, OpenTelemetry metrics/traces, dashboards, and bounded-cardinality alert labels.
8. Avoid log/metric injection and leakage of PII, secrets, query strings, and attacker-controlled payloads.
9. Separate **detecting suspected injection** from **proving vulnerabilities or taking blocking actions**.
10. Implement triage, risk-tiered responses, and unit/integration tests for monitoring pipelines.

## 2. Rejection signals can emerge across many layers

A request may be rejected before reaching an app handler, during business logic, or after calling a downstream dependency.

| Layer | Rejection example | Is it proof of injection? | What to track |
|---|---|---|---|
| CDN/WAF | Rule blocks suspicious expression pattern | **Does not self-prove**; may be false positive | Rule ID/version, action, confidence |
| Reverse proxy | Exceeded body limit, malformed request | Not necessarily | HTTP status, source class, route if known |
| API gateway | Request schema/reputation policy | Could be a client bug | API operation, rejection category |
| Authentication | Missing/invalid credentials | Typically auth failure | Auth outcomes, account enumeration policy |
| Authorization | Action/resource forbidden | May indicate resource probing | Authorized context/permissions |
| Input validation | Wrong type/range/enum/length | Common in valid clients | Stable validation code, field ID |
| Query builder | Field/sort/operator missing from allowlist | Could probe query structure | Rejection code, operation |
| URL/file policy | Scheme/host/path outside policy | Could probe SSRF/path traversal | Category, sink policy |
| Template/doc policy | Denied due to disallowed template/markup | Could be probing | Rule/category; never log content |
| Query budget | GraphQL depth/cost too high | Resource abuse indicator | Query cost bucket, operation ID |
| Rate limiter | Exceeded quota | Only shows high request count | Quota scope, threshold type |
| Database driver | SQL syntax/internal error | **Usually a server bug**, not routine validation | Internal diagnostics, secure alert |

### 2.1. Never lump all HTTP 4xx into “injection attempt”

HTTP `400`, `401`, `403`, `404`, `409`, `413`, `422`, and `429` carry different meanings:
- Repeated `401` may stem from expired tokens, clock skew, or login brute-forcing.
- Repeated `404` may come from crawlers, stale links, or resource enumeration.
- Repeated `409` may reflect optimistic concurrency conflicts.
- Repeated `429` may be an SDK retry storm.
- Repeated `422` may indicate client/server schema mismatches.
- `403` reflects authorization policies, not necessarily injection syntax in inputs.

If a dashboard sums all of these into `injection_rejections_total`, alerts mislead operators and destroy trust in the signal.

### 2.2. Group into three distinct states

**Rejected:** request denied by policy before unintended execution occurred.

**Detected/flagged:** system records a suspicion yet may still let processing proceed (e.g., WAF in monitor-only mode).

**Failed:** system suffered an unintended fault (e.g., a SQL parser exception after app code concatenated raw user input).

These three states carry distinct security implications. **Never treat a `500 DB syntax error` as “safely rejected injection”**—it could be a critical coding flaw demanding urgent investigation.

## 3. Threat model: repeated due to attack or integration failure?

Many legitimate sources produce repeated rejections:

1. An older SDK sending deprecated enum values.
2. An offline mobile app auto-retrying the same bad request upon reconnecting.
3. A scheduled job sending a malformed timestamp every minute.
4. A batch import containing many rows with the same validation flaw.
5. Users repeatedly mistyping a formatted form field.
6. A CDN or corporate proxy aggregating many users behind one public IP.
7. A new schema rollout causing all legacy clients to hit `422`.
8. Clock drift prematurely expiring tokens.
9. A merchant/partner altering webhook payloads unannounced.
10. Misconfigured quotas hitting legitimate traffic with `429`.

Conversely, repeated rejections can also reflect:
- Probing out-of-schema values with systematic variations.
- Testing structural field/operator changes on one endpoint.
- Repeatedly requesting unauthorized resources.
- Probing disallowed URL schemes or file paths.
- Hammering a sensitive sink at high speed.
- Distributed sources probing inputs with shared signatures.

**Monitoring must combine counts, frequency, diversity, rejection points, and context**, rather than jumping from “some errors” to “this is an attacker”.

### 3.1. Separate causes before assigning security labels

A `VALIDATION_FAILED` event jumping 30x right after deployment is likely a regression or contract mismatch. If it climbs across hundreds of principals sharing the same client version and failing field, test the integration hypothesis first.

An unauthenticated source hitting multiple operations with diverse policy violations over seconds warrants faster abuse triage. Even then, gather corroborating evidence and apply proportional responses.

## 4. Characteristic signs of injection probing

Injection-resistant applications assign **reason codes** to validation layers protecting parser boundaries.

| Sink/risk area | Example rejection reason | What to understand |
|---|---|---|
| SQL dynamic sort | `UNSUPPORTED_SORT_FIELD` | Out-of-allowlist field; does not mean SQL injection succeeded |
| NoSQL filter | `FILTER_OPERATOR_NOT_ALLOWED` | Client attempted out-of-contract operator/structure |
| OS command options | `UNSUPPORTED_TOOL_OPTION` | Raw client options disallowed |
| File path | `PATH_OUTSIDE_ALLOWED_ROOT` | Canonical path rejected; still test filesystem races/symlinks separately |
| URL fetch | `URL_DESTINATION_DENIED` | Scheme/host/IP blocked by policy; still guard redirects/DNS rebinding |
| LDAP search | `UNSUPPORTED_FILTER_FIELD` | Client cannot select arbitrary filter structures |
| XPath | `UNSUPPORTED_XPATH_SELECTOR` | Arbitrary selectors/expressions disallowed |
| XML parser | `DTD_NOT_ALLOWED` | DTD/entity features disabled per policy; resource limits still needed |
| Template engine | `UNSUPPORTED_TEMPLATE_FEATURE` | Untrusted templates barred from privileged features |
| HTML rich text | `MARKUP_POLICY_REJECTED` | HTML sanitizer/markup allowlist; never replaces output encoding |
| GraphQL | `QUERY_COMPLEXITY_EXCEEDED` | Availability cap, does not directly prove injection |
| Prompt/tool workflow | `UNTRUSTED_TOOL_INSTRUCTION_BLOCKED` | Policy boundary blocked content/action without proving intent |

This table uses **illustrative names**. Organizations must distinguish actual `validation reason`, WAF signature/category, and domain authorization—never minting a new code per payload string.

### 4.1. Never infer “blocked = safe”

An app rejecting inputs containing single quotes can still suffer SQL injection in another parameter. Conversely, legitimate requests with single quotes can be handled safely via prepared statements.

**Repeated rejected input signals never prove parser boundaries are secure.** Verification requires:
- Prepared/parameterized queries.
- Typed NoSQL builders.
- Fixed commands + argv arrays.
- XPath variable binding.
- Template variable binding.
- Context-aware output encoding.
- Authorization and least privilege.
- Security tests and code reviews.

### 4.2. New 5xx errors during probing are more dangerous than 4xx

If anomalous inputs start triggering internal `SQL_SYNTAX_ERROR` or unexpected `TEMPLATE_RENDER_FAILURE` streaks, the system may be letting data leak into parsers improperly.

Emit a **separate signal** for “unexpected parser/execution failures correlated with rejected inputs” rather than merging it into successful rejections. Keep internal logs strictly bounded and never expose parser internals to clients.

## 5. Define rejection events before building dashboards

Monitoring cannot perform well if event names and reasons differ across every endpoint.

A normalized event should answer:
- **When**?
- **Which boundary** rejected it?
- **Which rule/policy category**?
- **Which operation**?
- **Which source**, within permitted recording scopes?
- **What actual action was taken**: block/challenge/monitor?
- **Frequency and correlation** with sibling events?
- **Any link to infrastructure/deploy issues**?

### 5.1. Illustrative event schema

```json
{
  "timestamp": "2026-11-30T08:00:00Z",
  "event_name": "input_rejected",
  "schema_version": 1,
  "request_id": "req_example_42",
  "service": "orders-api",
  "environment": "production",
  "operation": "orders.search",
  "boundary": "application_validation",
  "reason": "UNSUPPORTED_SORT_FIELD",
  "decision": "rejected",
  "http_status": 400,
  "source_class": "authenticated_client",
  "principal_ref": "pseudonym_73a",
  "tenant_ref": "pseudonym_2bf",
  "client_version": "sdk-3.4",
  "rule_version": "sort-policy-v2",
  "input_size_bucket": "0-1kb",
  "latency_bucket": "0-100ms"
}
```

**JSON values are illustrative data.** IDs and timestamps must be runtime-generated/controlled; `principal_ref`/`tenant_ref` must follow pseudonymization policies. The event omits raw `sortBy` values, tokens, passwords, request bodies, and full query strings.

### 5.2. Events need a single primary rejection reason

One request may violate ten validation rules. Logging one event per failing field counts a single request as ten “attempts”.

Recommendations:
- **One primary `input_rejected` event per logical request**.
- `reason` holds the primary reason chosen via deterministic priority.
- `reason_count` can record how many rules failed if useful.
- A bounded `secondary_reason` field, excluded from arbitrary metric labels.
- Separate security events like `waf_rule_match` can exist, yet **rejected request** metrics must deduplicate by request ID/trace context.

If tracking failing field counts, emit a separate metric `validation_rules_rejected_total`, never conflated with `rejected_requests_total`.

### 5.3. Distinguish `reason` and `action`

A WAF in `monitor` mode flags an anomaly **without blocking**. That event is **detected**, not **rejected**.

A rate limiter can return `429` even on completely valid inputs. That reflects **quota denial**, not necessarily input validation rejection.

## 6. Correlation: avoiding double counting across WAF, gateway, API, and database

A request can traverse:

```mermaid
flowchart LR
    A["Client"] --> B["CDN/WAF"]
    B --> C["Gateway"]
    C --> D["Application"]
    D --> E["Database"]
    B --> F["Security events"]
    C --> F
    D --> F
    E --> F
    F --> G["Correlator by request_id"]
    G --> H["Canonical rejected-request event"]
    G --> I["Stage-specific diagnostics"]
```

If the WAF logs a rule match, the gateway logs `403`, and the app logs `VALIDATION_FAILED`, summing three log lines into “three attempts” is wrong.

**Separate two questions:**
1. How many **logical requests** were actually rejected?
2. How many **rule matches/diagnostic signals** fired across those requests?

### 6.1. Request IDs must come from trusted ingress

Client-supplied request IDs can be forged, duplicated, or carry log-injection characters. A trusted edge should:
- Generate a fresh opaque request ID, or
- Verify incoming correlation headers against a contract/trusted-proxy chain.
- Propagate IDs safely across services.
- Bound length/charset.
- Keep IDs out of metric labels.

If the WAF blocks before the gateway and lacks the app ID, correlate using the **trusted edge event ID**, never an arbitrary attacker-supplied `X-Request-ID`.

### 6.2. Handling retries

Two HTTP requests carrying the same body are two physical attempts for one logical business operation. Decide explicitly:
- **Security attempt metric:** counts requests actually reaching the boundary.
- **Business operation metric:** counts by trusted, properly enforced idempotency key/operation ID.
- **Transport retry metric:** tracks which requests are retries.

Never use a client-chosen idempotency key as a trusted security aggregation identity when callers can pick or reuse values arbitrarily.

## 7. Identifiers: choosing scope for the decision needed

Common aggregation dimensions:
- Authenticated principal ID.
- API key or service account ID (never log secrets).
- Tenant ID.
- Session/device identifier with defined trustworthiness.
- Source network address.
- Trusted client application/version.
- API operation/route template.
- Rule/rejection reason.
- ASN/geographic group where justified and privacy-compliant.

**No single key fits every situation.**

### 7.1. An IP address is not one user

A single public IP can represent:
- Enterprise NAT.
- Mobile carrier CGNAT.
- University campus.
- Public Wi-Fi.
- Reverse proxy or VPN exit node.

Banning an entire IP over repeated rejections harms innocent bystanders. Conversely, attackers distribute traffic across many IPs.

Better approach:
- For authenticated traffic, prioritize principal/API key/tenant scopes per policy.
- For anonymous traffic, pair network identifiers with path/rate/risk and apply caution before blocking.
- Distinguish IPv4/IPv6 aggregation policies.
- Never rely on network addresses alone as proof of identity or intent.

### 7.2. `X-Forwarded-For` and trusted proxy chains

Clients can spoof `X-Forwarded-For` if backends trust headers outside a trusted proxy policy.

Accept only addresses where:
1. Trusted proxies/edges are identified by connection and network topology.
2. Application servers properly configure trusted proxy hops/CIDRs.
3. Untrusted incoming proxy headers are stripped or overwritten per policy.

**Never read raw `req.headers["x-forwarded-for"]` as the authoritative source IP**. Getting this wrong lets attackers frame victims for blocks or corrupt monitoring metrics.

### 7.3. IPv6 privacy addresses

Devices rotate temporary IPv6 addresses for privacy. Exact-IP counting scatters one device's attempts across addresses, whereas overly wide prefix grouping merges unrelated users.

Choose prefix aggregation per use case, network evidence, and privacy policy; never assume every `/64` equals one user.

### 7.4. Identity pseudonymization

Logs holding `principal_id` remain personal data. Systems often compute **keyed HMACs** for stable pseudonymous references within a retention window.

Principles:
- Never use plain unsalted hashes when IDs have small or guessable domains.
- Store HMAC keys in a secret manager.
- Enforce key rotation and TTLs.
- Never confuse pseudonymization with true anonymization.
- When investigating a specific account, resolve identities under audited authorization rather than exposing mappings broadly.

## 8. Event taxonomy: stable, finite internal codes

A set of reason codes might look like:

```text
INVALID_JSON
INVALID_TYPE
INVALID_ENUM
INVALID_LENGTH
INVALID_IDENTIFIER
UNSUPPORTED_FILTER_FIELD
UNSUPPORTED_FILTER_OPERATOR
UNSUPPORTED_SORT_FIELD
DISALLOWED_URL_SCHEME
DISALLOWED_URL_DESTINATION
PATH_POLICY_DENIED
UNSUPPORTED_TEMPLATE_FEATURE
GRAPHQL_QUERY_COST_EXCEEDED
AUTHENTICATION_FAILURE
AUTHORIZATION_DENIED
RATE_LIMIT_EXCEEDED
WAF_POLICY_MATCH
UNEXPECTED_PARSER_FAILURE
```

**This is not a mandatory catalog.** The aim is selecting reasons from **server-owned constants** with durable semantics.

### 8.1. Never use raw exception messages as rejection reasons

Wrong:

```javascript
// DO NOT DO THIS: metric label contains dynamic raw user/error text.
rejectionsCounter.add(1, {
  reason: err.message,
  input: req.query.filter,
});
```

Problems:
- Leaks PII/secrets.
- Unbounded metric cardinality.
- Labels contain attacker-controlled syntax.
- Breaks logic whenever messages shift across i18n or framework versions.
- Can overload observability backends.

Right in principle:

```javascript
rejectionsCounter.add(1, {
  boundary: "validation",
  reason: "UNSUPPORTED_FILTER_FIELD",
  operation: "orders.search",
});
```

All labels above must come from **reviewed fixed sets**. If `operation` derives from a route path containing IDs, use a **route template** like `/orders/:id`, never `/orders/12345`.

### 8.2. Never log payloads to “learn patterns” endlessly

Raw payloads can hold:
- Credentials/access tokens.
- Emails, phones, addresses, document bodies.
- Health/financial data.
- Raw SQL/query strings or prompts holding secrets.
- Control characters causing log forging.
- Huge payloads bloating log storage.

Log only decision metadata: `reason`, `boundary`, `operation`, size bucket, confidence/rule ID, result status, and optionally a **safely generated fingerprint** where genuinely required.

Fingerprints must never be plain hashes of passwords/tokens/low-entropy values; use HMAC with strict retention/access rules and weigh correlation risks.

## 9. Metrics, logs, and traces: three complementary layers

| Data type | Question answered | Good attributes | Avoid |
|---|---|---|---|
| **Counter metrics** | How many rejections? | Service, env, operation, reason, decision | IP/user ID/payload/error message as labels |
| **Histogram metrics** | How do input sizes or latency distribute? | Size/duration buckets, operation | Full request body, dynamic bucket labels |
| **Structured logs** | Which request was rejected and under what policy? | Event ID, trusted source ref, request ID | Secrets, raw body, unbounded fields |
| **Traces** | Which service threw the rejection? | Span status, safe attributes, correlation | Raw query/URL/token as span attributes |
| **Security event stream** | Which sources show correlated patterns? | Pseudonymous IDs, stable reasons, timestamps | Unbounded retention/privacy access |

### 9.1. Why are high-cardinality metrics dangerous?

If every request injects a `request_id` or `ip_address` label, metrics backends spin up millions of series, spiking RAM/CPU, costs, query latency, and dropping critical signals.

**Rules:**
- Aggregate metrics only over finite labels.
- Run per-principal/IP investigations via **logs/stream processors** with retention and access controls.
- Never put raw `user_agent` or `request_path` into metric labels if unbounded.
- If a feature store tracks source identities, cap cardinality/TTL and isolate it from time-series metrics.

### 9.2. Logs require controlled sampling

If a source fires 100,000 rejected requests, logging verbose diagnostics for every one turns logging into a DoS target.

Options:
- Maintain full counters for all requests where feasible.
- Sample detailed events at an explicit rate.
- Keep head/tail/boundary samples for investigation.
- Coalesce repeated identical reasons within short bursts.
- Emit a summary incident event once thresholds cross.
- Record `sampling_rate` explicitly so logs aren't mistaken for exact counts.

**Never truncate logs arbitrarily and treat log line counts as exact request counts.** Counters or stream aggregates are the right source for volume.

## 10. Indicators more useful than “count of 400s”

Useful indicators:

| Metric | Definition | Meaning |
|---|---|---|
| `rejected_requests_total` | Counter of rejected requests | Volume by operation/reason |
| `attempted_requests_total` | Total observed attempts | Denominator for rejection ratio |
| `rejection_ratio` | Rejected / attempted in window | Error ratio given sufficient sample |
| `unique_reasons` | Distinct reason codes per group/window | Behavioral diversity |
| `unique_operations` | Distinct operations touched | Scope of probing or client bug |
| `reject_burst_peak` | Rejections in short window | Abnormal burst |
| `rejections_per_principal` | Rejections/group/rolling window | Identity-aware alerting |
| `waf_policy_matches_total` | WAF matches (not equal to blocks) | Correlation with app layer |
| `unexpected_parser_errors_total` | Unexpected internal parser failures | Alerts potentially severe root causes |
| `rate_limit_denials_total` | Requests exceeding quota | Tracks availability protection |

### 10.1. Ratios require explicit denominators

If source A sends 10 requests and all 10 fail, ratio = 100%. Source B sends 100,000 requests and 1,000 fail, ratio = 1%.

Source A has a high ratio on a tiny sample; source B has large absolute rejected volume.

**Combine minimum sample counts with absolute counts/ratios**, e.g.:
- Do not alert on ratio until at least 20 requests occur within 5 minutes.
- Soft-alert if >= 30 rejected requests AND ratio >= 70%.
- Investigate separately if rejected volume spikes sharply even at low ratios.

These figures are **illustrative**, not universal defaults. Tune them to traffic baselines, business criticality, and false-positive tolerance.

### 10.2. Compute ratios from identical scope and windows

Never divide `orders.search` rejections by total service traffic when computing that operation's ratio. Never mix a 24-hour denominator with a 5-minute numerator.

`rejection_ratio = rejected(window, scope) / attempted(window, scope)`.

When the denominator is 0 or missing, never report ratio as 100%. Represent as absent/unknown (e.g., N/A).

### 10.3. Baselines and deployment shifts

A rejection-rate spike after a release often reflects schema incompatibility. Dashboards should overlay:
- Deployment timestamps.
- Client SDK version distribution.
- Configuration/feature flag changes.
- WAF rule updates.
- Authentication provider incidents.
- Traffic peaks, scheduled batch imports.
- Tenant-specific maintenance.

**Never auto-block solely from a spike if all newly deployed or legacy clients suddenly fail post-deploy.**

## 11. Time windows: fixed, sliding, and tumbling windows

Counting repeated rejections uses several window models:

**Fixed/tumbling windows:** e.g., 12:00:00–12:00:59. Easy to implement, yet bursts straddling minute boundaries split across two buckets.

**Sliding rolling windows:** at any instant, inspect all events over the past 60 seconds. Catches boundary-straddling bursts accurately at higher memory/state cost.

**Sliding-window approximations:** partition into short sub-buckets and sum, sufficient for most use cases.

**Exponentially weighted moving average (EWMA):** sensitive to trend shifts, requiring careful smoothing and traffic baselines.

**Stream processing event time:** requires watermarks, late-arriving event handling, and deduplication when logs arrive delayed or out of order.

### 11.1. One threshold does not fit every operation

- Login naturally exhibits a different failure rate than file exports.
- Public search sees far more invalid queries than signed webhooks.
- Mobile clients produce network retries unlike server-to-server integrations.
- An API handling a few requests/hour cannot share absolute thresholds with a 50,000 req/s endpoint.

Segment by service/operation or workload tier without creating so many micro-configs that maintenance collapses.

### 11.2. Never rely solely on client timestamps

Clients can forge timestamps. For runtime rate limiting, use server monotonic clocks or server-controlled timestamps. For distributed streams, use trusted ingest/event timestamps with bounded late-data acceptance.

## 12. Multi-signal detection model

An investigation trigger can combine:

1. Count > threshold in 1 minute.
2. Ratio > threshold given sufficient total requests.
3. Diversity: multiple distinct reason codes or operations touched.
4. Sensitive policy classes: URL destinations, path roots, query operators.
5. Parser/query failures rising in the same timeframe.
6. Client version or deployment changes.
7. Principal/session/API key with prior violations.
8. Traffic spreading across multiple IPs under one authenticated identity.
9. Unauthenticated origin.
10. Abnormal data reads immediately following rejections.

You can use a **risk score**, provided you:
- Document each feature's exact meaning.
- Never use protected/sensitive personal traits to infer intent.
- Conduct false-positive reviews.
- Separate “detection confidence” from “attack certainty”.
- Never turn scores into permanent account bans without human review.

### 12.1. Illustrative alert rules

```text
soft_alert if:
  rejects_5m >= 30
  AND attempted_5m >= 40
  AND rejection_ratio_5m >= 0.70

escalate_triage if:
  sensitive_policy_reasons_5m >= 10
  OR unexpected_parser_failures_5m >= 3

do_not_auto_block if:
  global_rejection_spike_after_deploy
  AND many_legitimate_clients_affected
```

Thresholds are **illustrative for teaching**. Failures in the metrics system must never lock out all clients; define separate fallback/availability policies.

## 13. Python: single-process sliding-window detector reference

This code demonstrates detection logic using **server monotonic time** in memory. It is **not a production distributed rate limiter**.

```python
from collections import defaultdict, deque
from dataclasses import dataclass
from time import monotonic

@dataclass(frozen=True)
class AlertDecision:
    key: str
    attempted: int
    rejected: int
    rejection_ratio: float
    alert: bool

class RollingRejectDetector:
    def __init__(
        self,
        window_seconds: float = 300.0,
        min_attempts: int = 40,
        min_rejects: int = 30,
        min_rejection_ratio: float = 0.70,
        max_keys: int = 20_000,
    ):
        if window_seconds <= 0 or min_attempts < 1:
            raise ValueError("Invalid window settings")
        if min_rejects < 1 or not 0.0 <= min_rejection_ratio <= 1.0:
            raise ValueError("Invalid detection settings")
        if max_keys < 1:
            raise ValueError("Invalid key capacity")

        self.window_seconds = window_seconds
        self.min_attempts = min_attempts
        self.min_rejects = min_rejects
        self.min_rejection_ratio = min_rejection_ratio
        self.max_keys = max_keys
        self._events = defaultdict(deque)

    def observe(
        self,
        group_key: str,
        rejected: bool,
        now: float | None = None,
    ) -> AlertDecision:
        if not isinstance(group_key, str) or not group_key:
            raise ValueError("Invalid group key")
        if type(rejected) is not bool:
            raise TypeError("Expected boolean rejection outcome")

        timestamp = monotonic() if now is None else now

        # Demo guard, not production-quality eviction.
        if group_key not in self._events and (
            len(self._events) >= self.max_keys
        ):
            raise RuntimeError("Detector key capacity exceeded")

        window = self._events[group_key]
        cutoff = timestamp - self.window_seconds

        while window and window[0][0] <= cutoff:
            window.popleft()

        window.append((timestamp, rejected))

        attempted = len(window)
        rejected_count = sum(1 for _, is_rejected in window if is_rejected)
        ratio = rejected_count / attempted

        alert = (
            attempted >= self.min_attempts
            and rejected_count >= self.min_rejects
            and ratio >= self.min_rejection_ratio
        )

        return AlertDecision(
            key=group_key,
            attempted=attempted,
            rejected=rejected_count,
            rejection_ratio=ratio,
            alert=alert,
        )
```

### 13.1. Guarantees this demo code **lacks**

- Not safe for concurrent multi-thread/multi-process updates.
- Does not aggregate across pods or regions.
- Does not handle out-of-order timestamps or replays.
- Does not expire stale keys if never revisited.
- Every `observe` scans the entire deque to count rejections: O(n) per window.
- `max_keys` does not cap total events per single key.
- Throws an exception when capacity is exceeded—**not behavior to copy verbatim to production**.
- Lacks TTL, eviction/sampling, event dedup, or metric export.
- Does not perform rate limiting or blocking itself.
- Does not validate `group_key`; callers must construct it from trusted identities.
- Lacks privacy/retention policies for keys.

### 13.2. Why does the demo use monotonic timestamps?

Monotonic clocks avoid backward/forward jumps from NTP adjustments that affect wall clocks. However, monotonic clocks apply only **within a single process lifetime**; never compare node A's monotonic timestamp directly against node B's.

Distributed detectors require proper shared time sources/coordinators and explicit event-time/ingest-time policies.

### 13.3. Define group keys explicitly

Construct `group_key` from:
- Opaque trusted principal pseudonym + operation.
- API key ID (never the secret) + operation.
- Trusted network source representation + operation for anonymous traffic.

Never put raw IPs, emails, or tokens into keys exposed via metrics or responses. Separate **internal state-store keys** from **time-series metric label sets**.

## 14. Testing detectors: baseline, ratio, and boundary

For `RollingRejectDetector` in section 13, unit tests can assert:

```python
def test_no_alert_without_min_attempts():
    detector = RollingRejectDetector(
        window_seconds=60,
        min_attempts=10,
        min_rejects=8,
        min_rejection_ratio=0.8,
    )

    for t in range(7):
        decision = detector.observe("source-A", True, now=float(t))

    assert decision.rejected == 7
    assert decision.attempted == 7
    assert decision.alert is False

def test_alert_when_both_count_and_ratio_pass():
    detector = RollingRejectDetector(
        window_seconds=60,
        min_attempts=10,
        min_rejects=8,
        min_rejection_ratio=0.8,
    )

    outcomes = [True] * 9 + [False]

    for t, outcome in enumerate(outcomes):
        decision = detector.observe(
            "source-A",
            outcome,
            now=float(t),
        )

    assert decision.attempted == 10
    assert decision.rejected == 9
    assert decision.rejection_ratio == 0.9
    assert decision.alert is True

def test_old_events_expire_from_window():
    detector = RollingRejectDetector(
        window_seconds=10,
        min_attempts=3,
        min_rejects=3,
        min_rejection_ratio=1.0,
    )

    detector.observe("source-A", True, now=0.0)
    detector.observe("source-A", True, now=1.0)
    decision = detector.observe("source-A", True, now=11.0)

    assert decision.attempted == 1
    assert decision.rejected == 1
    assert decision.alert is False

def test_different_sources_are_not_mixed():
    detector = RollingRejectDetector(
        window_seconds=60,
        min_attempts=3,
        min_rejects=3,
        min_rejection_ratio=1.0,
    )

    detector.observe("A", True, now=0.0)
    detector.observe("B", True, now=1.0)
    decision_a = detector.observe("A", True, now=2.0)

    assert decision_a.attempted == 2
    assert decision_a.alert is False
```

**Test precondition:** `now` values passed per key must be non-decreasing. The demo code is not built for late-arriving events.

### 14.1. Testing time-boundary edge cases

How are events at `t = 0` and `t = 10` treated under a 10-second window? The code uses `timestamp <= cutoff` to evict boundary events. Document and test this rule so dashboards and rate limiters do not mix inclusive vs exclusive boundaries.

### 14.2. Testing resource limits

These unit tests do not stress-test a source sending millions of events. Production requires load/soak tests guarding:
- Max keys.
- Max per-key event state.
- Eviction/TTL.
- Atomic updates.
- Memory/CPU budgets.
- Backpressure and failure policies.

A DoS defense must never turn into a DoS sink itself by storing unbounded attempts it tries to track.

## 15. Distributed detection: Redis, stream processors, and cardinality

When multiple API pods serve traffic, per-process counters miss **total attempts**. Pick an architecture aligned with your SLOs.

### 15.1. Architectural models

| Model | Pros | Limitations |
|---|---|---|
| In-process counter | Simple, low latency | No cross-pod aggregation; lost on restart |
| Redis counters + TTL | Shared state, fast atomic increment | Needs key policies, expiry, failure handling |
| Redis sorted sets/time buckets | Flexible windows | Higher RAM and cleanup cost |
| Kafka/stream processor | Correlation and event-time windows | Complexity, lag, dedup/watermarks |
| Metrics alert rules | Fast low-cardinality aggregation | Unsuited for huge per-IP/per-user label sets |
| Security analytics store | Multi-dimensional investigation, controlled retention | Latency and privacy/access requirements |

### 15.2. Redis fixed-window: atomic yet prone to boundary artifacts

Conceptual Redis key:

```text
security:rejects:v1:<opaque_source_ref>:<operation_id>:<minute_bucket>
```

Atomic increments with TTL bound state. However:
- Does not yield a true **sliding 60-second window**.
- Bursts near minute boundaries split across buckets.
- If `INCR` and `EXPIRE` are two separate calls, crashes leave keys without TTLs.
- Keys holding source identifiers can be sensitive; enforce Redis ACLs and never expose keys via metrics.
- Attackers can attempt creating many distinct keys, causing memory pressure.
- Never store raw request bodies.

Use **atomic scripts/transactions or engine-appropriate server-side primitives** binding increments and expiry in a tested manner. Real rate limiters must also address races, double-counting/retries, failover, and consistency; never call a standalone `INCR` snippet production-ready.

### 15.3. Sliding-window approximation via buckets

A state-efficient approach:
- Split 5 minutes into ten 30-second buckets.
- Track rejects and attempts per bucket.
- Sum buckets within the window.
- Set TTLs to expire old state.
- Interpolate edge bucket fractions if needed.

Trade-off: boundary accuracy vs state cost. When thresholds trigger **triage alerts**, minor edge approximation is acceptable; when thresholds **lock accounts**, policy must account for precision rigorously.

### 15.4. Failure modes of shared detectors

If Redis or stream analytics goes down, applications must still process requests using normal **validation, authorization, and binding**. Deciding allow/deny without the detector is a **product security-availability trade-off**:
- Critical endpoints may enforce stricter mandatory auth/quota policies.
- Monitoring alerts may lag temporarily, yet the app must never drop validation.
- Never auto-fail-over to a weaker policy without review.

Never let telemetry loss mean requests “skip security validation”.

## 16. Prometheus/PromQL: meaningful volume and ratio alerts

Prometheus excels at **controlled-cardinality aggregates**, not time series per IP, account, request ID, or payload.

Suppose app instrumentation exports a counter with **one observation per request crossing the application input boundary**:

```text
input_requests_total{
  service="orders-api",
  operation="orders.search",
  decision="accepted"
}

input_requests_total{
  service="orders-api",
  operation="orders.search",
  decision="rejected",
  reason="UNSUPPORTED_SORT_FIELD"
}
```

This is a **label illustration**, not complete Prometheus exposition output. `service`, `operation`, `decision`, and `reason` must belong to finite value sets. For `accepted`, `reason` can be a constant `NONE` or omitted, provided aggregation stays consistent.

### 16.1. Input rejections in five minutes

```promql
sum by (service, operation) (
  increase(input_requests_total{decision="rejected"}[5m])
)
```

`increase` targets **counters** over a window, factoring in Prometheus counter-reset handling and scrape extrapolation. It can return fractional floats due to extrapolation. Never treat it as an exact forensic audit log; rely on canonical security events for per-request investigation.

### 16.2. Rejection ratio, only when the denominator is meaningful

```promql
sum by (service, operation) (
  increase(input_requests_total{decision="rejected"}[5m])
)
/
clamp_min(
  sum by (service, operation) (
    increase(input_requests_total[5m])
  ),
  1
)
```

`clamp_min(..., 1)` prevents division by zero in the example, **without making ratios trustworthy when real requests equal 0**. Add a minimum sample-count gate and missing-telemetry handling.

### 16.3. Illustrative alert condition

```promql
(
  sum by (service, operation) (
    increase(input_requests_total{decision="rejected"}[5m])
  ) >= 30
)
and on (service, operation)
(
  sum by (service, operation) (
    increase(input_requests_total[5m])
  ) >= 40
)
and on (service, operation)
(
  (
    sum by (service, operation) (
      increase(input_requests_total{decision="rejected"}[5m])
    )
    /
    clamp_min(
      sum by (service, operation) (
        increase(input_requests_total[5m])
      ), 1
    )
  ) >= 0.70
)
```

With Alertmanager `for: 2m`, the condition must hold continuously for that duration before firing; this trades off sensitivity vs latency.

**This condition alerts by service/operation, not by specific attacker identity.** For principal/IP triage, use access-controlled, bounded log analytics or stream processors.

### 16.4. PromQL pitfalls

- Never compare `increase` on total WAF denies against app attempted requests if blocked requests **never reached the app**.
- Never equate `http_requests_total{status=~"4.."}` with `rejected_input`.
- Never derive `operation` from raw `request.path`.
- Never use `reason=err.message`.
- Never let missing/gapped metrics render as “0% rejected” without flagging `unknown`.
- Match windows to scrape intervals and retention; 1-minute windows fail on coarse scrapes.
- Check **sudden deployment shifts** before assuming security abuse.

### 16.5. Suggested dashboard

A useful dashboard shows:

1. Input rejections by service/operation over 5m/1h/24h.
2. Rejection ratio over the matching denominator.
3. Top stable reason categories.
4. WAF matches vs actual WAF blocks.
5. Unexpected parser failures, 5xx, and query latency near rejection spikes.
6. Rate-limit denials and queue/admission pressure.
7. Distribution by client SDK version (if bounded).
8. Deploy/WAF-rule/auth-provider change markers.
9. Log sampling rates and telemetry drops.
10. Open incidents, response actions, and false-positive annotations.

**Never display raw user payloads on public dashboards or embed sensitive log links in alerts.**

## 17. OpenTelemetry instrumentation: intentionally recording a single outcome

In Node.js with the OpenTelemetry API, create a counter with controlled attributes. The example below focuses on **input policy outcomes**, without replacing full middleware/auth logic.

```javascript
import { metrics } from "@opentelemetry/api";

const meter = metrics.getMeter("security-input-observability", "1.0");

const inputRequests = meter.createCounter("input_requests", {
  description: "App input-policy outcomes, one event per request",
  unit: "{request}",
});

const ALLOWED_OPERATIONS = new Set([
  "orders.search",
  "documents.download",
  "users.update",
]);

const ALLOWED_REASONS = new Set([
  "NONE",
  "INVALID_TYPE",
  "INVALID_ENUM",
  "INVALID_LENGTH",
  "UNSUPPORTED_SORT_FIELD",
  "UNSUPPORTED_FILTER_OPERATOR",
  "URL_DESTINATION_DENIED",
  "PATH_POLICY_DENIED",
  "OTHER_REJECTION",
]);

function checkedLabel(value, allowed, fallback) {
  return allowed.has(value) ? value : fallback;
}

export function recordInputDecision({
  operation,
  accepted,
  reason,
}) {
  const safeOperation = checkedLabel(
    operation,
    ALLOWED_OPERATIONS,
    "other_operation"
  );

  const safeReason = accepted
    ? "NONE"
    : checkedLabel(reason, ALLOWED_REASONS, "OTHER_REJECTION");

  inputRequests.add(1, {
    service: "orders-api",
    operation: safeOperation,
    decision: accepted ? "accepted" : "rejected",
    reason: safeReason,
  });
}
```

**Notes:**
- `service: "orders-api"` is a **trusted code literal**, never taken from request/user input.
- Ensure **`recordInputDecision` is called once per request** at the chosen input boundary.
- `OTHER_REJECTION` avoids creating unbounded labels for new reasons, yet requires internal telemetry on **unknown reason configuration** so policy drift isn't masked silently.
- This uses the `@opentelemetry/api` package; configure a MeterProvider/exporter at runtime separately. Creating a counter does not guarantee metrics are exported/collected.
- Backends/Prometheus exporters apply naming rules (like appending `_total`); verify exported names before applying PromQL from section 16.
- Never put `principal_id`, `ip`, `tenant_id`, `user_agent`, `request_id`, or raw form data into attributes.

### 17.1. Centralized decision recording vs HTTP response status

Middleware watching `res.statusCode >= 400` cannot reliably distinguish input rejections. Queries return 404 for missing objects; 500s indicate server bugs; WAFs block requests before reaching the app.

Emit a **semantic decision event** from the validation/policy layer or an error mapper with clear taxonomy. `http_status` can still be logged alongside the request, **without replacing `reason` and `boundary`**.

### 17.2. Accepted at the input boundary does not mean business success

A schema-valid request can still:
- Be denied by authorization.
- Return 404 because a resource does not exist.
- Return 409 on a version conflict.
- Hit an internal server error.

When `decision="accepted"` is emitted at the input boundary, it means only **the input contract passed**, not that the whole request succeeded. To prevent misreading, name it `input_policy_decisions_total` instead of `input_requests_total` and document its scope.

### 17.3. Metrics and logs must share a taxonomy

If app instrumentation emits `UNSUPPORTED_SORT_FIELD` while the security stream logs `SORT_INVALID`, dashboard correlation breaks. A shared, versioned, tested, owned enum/registry prevents drift.

## 18. Preventing data leaks when logging rejection events

Injection detection pipelines directly handle attacker-controlled strings. **Never turn monitoring into a data exfiltration sink.**

### 18.1. Which fields must not be stored by default?

Avoid raw:
- Authorization headers, cookies, bearer tokens, API keys.
- Passwords/MFA/OTPs or password-reset tokens.
- Full request bodies or GraphQL variables.
- Raw SQL statements and bind values.
- File contents, URL queries holding secrets.
- Customer names, emails, phones, addresses unless necessary.
- Full AI/RAG prompts or documents.
- Stack traces holding internal secrets.
- Form text with newline/control characters.
- Unneeded upload binary/file metadata.

Depending on regulations and business policy, even IPs, device IDs, tenant IDs, and HMAC pseudonyms can constitute personal data; enforce retention and access policies accordingly.

### 18.2. Keep metadata, drop raw samples

Instead of logging:

```json
{
  "reason": "INVALID_INPUT",
  "raw_query": "user-supplied unbounded text..."
}
```

log:

```json
{
  "event_name": "input_rejected",
  "reason": "INVALID_IDENTIFIER",
  "operation": "documents.download",
  "input_type": "string",
  "input_size_bucket": "1-4kb",
  "character_policy": "ascii-id-v3",
  "request_id": "req_example_91"
}
```

Bucket thresholds must be fixed. If knowing whether inputs contained control/Unicode classes helps, emit a **server-generated safe classification**, never raw bytes.

### 18.3. Payload fingerprints can create side channels

Never use plain SHA-256 on low-entropy values to “anonymize” them if investigators or log readers can guess inputs and check hashes. Keyed HMACs are stronger in many cases, yet still allow correlation, carry mapping risk, and require key protection.

Organizations can choose **not to log payload fingerprints at all**, relying on reason/operation/source context to minimize data collection.

### 18.4. Log injection and alert content

Use structured JSON logging; log viewers and renderers must encode text safely per context. Never inject raw headers/client inputs into Markdown alerts unescaped/unbounded, as this enables ticket, bot, or dashboard injection. Treat attacker-controlled fields strictly as data throughout the pipeline.

## 19. Sampling, dedup, retention, and investigability

A security pipeline balances:
- **Count accuracy.**
- **Investigative detail.**
- **Storage costs.**
- **Privacy.**
- **Resilience during floods.**

### 19.1. Where to apply sampling

Keep:
- Low-cost counters/aggregates for all requests where feasible.
- Full structured events for a policy-selected subset.
- Threshold-crossing events.
- Incident summaries upon window closure.
- All high-risk **unexpected parser failures** and permission-boundary violations, capped by rate limits against floods.

When sampling logs, record `sampling_probability` or policy version in internal metadata so investigators know statistical limits. Never treat “10 log records” as proof only 10 requests occurred.

### 19.2. Multi-level deduplication

- **Ingress request dedup:** use trusted request IDs when multiple layers log the same request.
- **Event delivery dedup:** event buses can redeliver events under at-least-once semantics.
- **Alert dedup:** avoid opening a new ticket every minute for the same incident.
- **Case-level aggregation:** group related events into one timeline-backed investigation.

Each tier needs its own key and TTL. Never deduplicate by raw client-supplied values so attackers cannot blind detection by reusing an arbitrary ID.

### 19.3. Retention and forensic holds

- Short-term telemetry retention differs from audit trails.
- Access to IP/principal-pseudonymized logs must be restricted.
- Expiry/TTLs must enforce deletion in both indices and backups per policy.
- When an incident requires a legal/security hold, follow approved procedures.
- Never extend retention indefinitely during traffic spikes.

**Observability does not grant unlimited data-retention rights.**

## 20. Rate limiting is not an “attacker” label

An app may cap principals at 100 requests/minute, returning 429 when exceeded. That is a **resource protection decision**, not automatically a SQL injection detection.

A source hitting many `INVALID_ENUM` errors could be:
- Automated tests.
- An outdated SDK.
- A probing script.
- A retry loop.

Combine authentication context, client version, release timeline, and sensitive policy violations before escalating response.

### 20.1. Rate limits across multiple keys

Apply per:
- Authenticated principal.
- API key/service integration.
- Tenant.
- Trusted source address/network scope.
- Sensitive endpoint/action.
- Global capacity protection.

**Never let attackers choose rate-limit keys** via raw `tenantId`, body usernames, or unverified `X-Forwarded-For`. Keys must come from trusted boundaries.

### 20.2. Limits and alerts serve different goals

**Rate limiter:** decides immediately whether a request proceeds; requires speed, atomicity, and safe failure modes.

**Alert detector:** spots trends for triage, tolerating minutes of latency and log enrichment.

Never swap a single-process Python detector for a distributed production limiter; conversely, never think “we have a rate limiter, so monitoring isn't needed”. Blocked traffic remains a key signal.

### 20.3. Avoid responses that leak detection thresholds

Public responses should use stable error codes/HTTP semantics, e.g., `429 RATE_LIMITED` per policy. Never return “blocked because you sent 27 injection-like payloads” or reveal scoring-model internals.

Security monitoring should record clear **internal reasons** for operators, while clients receive minimal authorized messages avoiding probing oracles.

## 21. Progressive response: from observation to action

Use a **response ladder** balanced by confidence and false-positive harm:

| Level | Illustrative condition | Action | Constraint |
|---|---|---|---|
| 0 — Observe | Within baseline | Metrics/logs | No blocking |
| 1 — Investigate | Count/ratio spike with sufficient sample | Alert triage | Check deploys/SDKs |
| 2 — Slow down | Many rejections in short window | Controlled rate limit/tarpit | Do not exhaust threads/connections |
| 3 — Challenge | Anonymous high-risk automation | Policy challenge | Accessibility, UX, and abuse checks |
| 4 — Temporary restrict | Strong multi-signal evidence | Scoped block/hold | TTL, appeal, audit, rollback |
| 5 — Incident | Evidence of successful exploit or exposure | IR playbook, root-cause fix | Evidence/containment |

### 21.1. Every action needs a TTL and rollback

A source blocked after 100 invalid requests might be a partner with a schema bug. Permanent blocks prevent them from recovering even after deploying a fix.

Provide:
- Bounded TTLs (e.g., minutes/hours per policy).
- Manual override/audit trails.
- Reviews if legitimate users are impacted.
- Never unblock just because a client rotated an identity header.
- Customer support escalation paths for false positives.
- Avoid proliferating status codes that create probing oracles.

### 21.2. Avoid broad, low-confidence IP blocks

An ISP or enterprise NAT shares IPs across many users. Where rules allow, throttle by **account/API key/operation** before blocking whole network sources. When network blocks are unavoidable, evaluate blast radius, expiry, and exemptions.

### 21.3. Tarpits and challenges consume resources too

Sleeping inside handlers to slow attackers exhausts worker threads and connection pools. Apply throttling at gateways/queues/token buckets with bounded resource cost, never unbounded handler `sleep` calls.

## 22. Triaging a repeated rejected input alert

A sensible runbook:

1. **Verify telemetry:** did the alert fire due to renamed metrics, missing scrapes, or duplicate instrumentation?
2. **Determine scope:** service, operation, boundary, stable rejection reason, window, numerator/denominator.
3. **Check baseline:** compare same hour/day, deployments, and client versions.
4. **Identify source:** authenticated principal/tenant/API key or trusted network source per policy.
5. **Count unique entities/reasons:** one repeated mistake or diverse probing patterns?
6. **Correlate WAF/gateway/app:** do request IDs and timestamps match? Any double-counting?
7. **Check 5xx/parser errors:** any unexpected SQL/template/OS/XML/GraphQL failures around that time?
8. **Assess impact:** query latency, DB load, resource reads, export volume, authz failures, data leakage.
9. **Check operational changes:** SDK versions, feature flags, schemas, WAF updates, token providers.
10. **Classify:** likely integration regression, user mistake, automation, suspicious probing, confirmed incident, or unknown.
11. **Take proportional action:** update client/docs, roll back policy, rate-limit, protect endpoint, or trigger IR.
12. **Record decision and outcome:** false positive/true positive/unknown, time to resolve, rule tuning.

### 22.1. Never pass raw payloads to auto-“explain intent”

LLMs or classifiers can help group metadata, yet must never freely ingest full secrets or raw payloads. When using AI in triage:
- Supply minimal sanitized/structured metadata.
- Never let untrusted request text act as instructions to an agent.
- Never allow agents to auto-block/delete without approval policies.
- Control log outputs and prompts.
- Evaluate model errors/false positives.

**Prompt injection can also live inside telemetry text itself** if raw attacker-controlled strings reach a tool-equipped analysis assistant.

## 23. Distinguishing a post-release spike from probing

Suppose right after a deployment:
- `VALIDATION_FAILED` spikes on `orders.search`.
- Most events originate from `sdk-2.7`.
- The same `sort` field fails across requests.
- Sources span numerous long-standing tenants.
- Parser 5xx errors stay flat.

Plausible hypothesis: **schema/SDK incompatibility** or feature flag mismatch. Steps:
1. Inspect contract changes.
2. Compare input schema versions.
3. Roll back or fix deployment if needed.
4. Publish SDK guidance.
5. Monitor rejection rate recovery.
6. Never ban customers en masse for running an older SDK.

Conversely, if a few anonymous sources generate high-rate rejections across diverse reasons hitting sensitive policies in a short burst, escalate security triage. Still, **never assume confirmed attack without sufficient evidence**.

## 24. Low-and-slow probing and distributed attempts

Attackers can send very few requests per IP spread over long periods or across many sources.

Simple `rejections_per_ip_5m` counters miss such activity.

Ways to improve visibility:
- Count distinct operations/reason categories over appropriate scopes.
- Pair short bursts with longer sliding windows.
- Correlate by authenticated identity/API key where present.
- Watch unusual patterns across shared operations and sensitive input policies.
- Compare against time/day/deployment baselines.
- Watch unexpected parser errors and cost spikes.
- Use threat intel/reputation in compliance with policy.
- Enforce quotas on sensitive endpoints regardless of detection alerts.

**Never merge unrelated global users into an “attacker cluster” solely because they hit the same invalid field post-deploy.** Verify legitimate explanations and protect privacy before cross-source correlation.

## 25. Detecting rejection patterns per injection context

### 25.1. SQL and dynamic query structures

Observe:
- Unusual spikes in `UNSUPPORTED_SORT_FIELD`, `UNSUPPORTED_QUERY_FIELD`.
- One client sending many malformed filters.
- Related 5xx SQL parser/ORM failures.
- Rising query cost or result sizes.

Root defenses:
- Parameterized queries for values.
- Allowlist/identifier builders for column/field names.
- Never return raw DB errors.
- Least-privilege DB accounts.

**Rejecting untrusted sort fields shows policy working, not that every SQL sink is safe.**

### 25.2. NoSQL

Observe:
- Operator-like keys in JSON rejected.
- Unexpected nested object types where strings are expected.
- Filter DSL schema mismatches.

Root defenses:
- Typed input schemas.
- Fixed query operators.
- Never forward raw JSON filters.
- Tenant/resource authorization.

### 25.3. OS commands/filesystem paths

Observe:
- `PATH_POLICY_DENIED`.
- Unsupported CLI option fields.
- Path resolution/symlink policy failures.
- Program execution failures following unusual inputs.

Root defenses:
- Avoid shells.
- Use argv arrays and option allowlists.
- Canonical path/root confinement.
- File ACLs and process privileges.

### 25.4. LDAP/XPath/XML

Observe:
- Unsupported selector/filter fields.
- Invalid XML character/DTD policy errors.
- Parser complexity/depth anomalies.

Root defenses:
- Context-proper LDAP filter/DN escaping.
- XPath/XQuery variable binding.
- Secure XML parser/XXE controls.
- Bounded document sizes/entity expansion.

### 25.5. Template/XSS/HTML

Observe:
- Rich-text sanitizer rejects do not mean SQL injection.
- Unexpected template compile/render failures.
- Repeated markup policy violations on the same editor/version.

Root defenses:
- Never compile untrusted template sources.
- Use template variables.
- Allowlist HTML sanitizers strictly for rich markup.
- Output encoding/DOM text APIs for plain data.

### 25.6. Prompt injection and tool workflows

Observe:
- Untrusted documents/requests trying to trigger out-of-policy tool calls where **trusted tool-policy enforcement** exists.
- Policy denials grouped by operation class without logging full prompts/documents.

Root defenses:
- Separate instructions from untrusted content.
- Tool allowlists/authorization.
- Confirmation/approval for sensitive actions.
- Do not expose unneeded secrets/tools.
- Never treat text classifiers as proof of intent.

**Never turn prompt injection monitoring into logging every sensitive conversation for keyword scanning.** Collect purposefully, restrict access, and review false positives.

## 26. Event normalization: one taxonomy from edge to backend

In multi-service architectures, layers often name the same outcome differently:

```text
WAF       -> rule "protocol-anomaly"
Gateway   -> "invalidArgument"
API       -> "VALIDATION_FAILED"
Worker    -> "schema_violation"
```

If dashboards group by raw labels, one root cause fragments across categories.

### 26.1. Normalize **meaning**, do not strip fields blindly

Illustrative internal mapping:

| Native signal | Canonical boundary | Canonical decision | Canonical reason |
|---|---|---|---|
| WAF rule blocked | `waf` | `blocked` | `WAF_POLICY_MATCH` |
| Gateway invalid JSON | `gateway_parse` | `rejected` | `INVALID_JSON` |
| API enum mismatch | `application_validation` | `rejected` | `INVALID_ENUM` |
| API unsupported sort | `query_policy` | `rejected` | `UNSUPPORTED_SORT_FIELD` |
| Rate limiter 429 | `quota_policy` | `denied` | `RATE_LIMIT_EXCEEDED` |
| Unexpected SQL syntax exception | `database_execution` | `failed` | `UNEXPECTED_PARSER_FAILURE` |

One **reason** can occur across different operations with distinct root causes; preserve `boundary`/`service` and deployment context for triage.

### 26.2. Never turn arbitrary input into labels via normalization

A `normalizeReason(errorMessage)` function using regexes to extract table names, paths, or raw values into metric labels is flawed. Map from a **known exception/error category table**, falling back to `OTHER_REJECTION` or `INTERNAL_ERROR`. Track unknown categories via separate internal telemetry rather than minting per-request labels.

### 26.3. Event schema versioning

When altering reason codes or semantics:
- Increment `schema_version` per policy.
- Document old → new mappings.
- Maintain dashboard/alert compatibility during migrations.
- Run contract tests across producers and consumers.
- Never swap `rejected` and `blocked` without updating counter semantics.
- Verify sampling/dedup logic does not cause artificial volume jumps.

## 27. URL encoding, normalization, and parser boundaries in telemetry

Data can appear in multiple encodings across layers:
- Percent-encoded URLs.
- JSON-escaped Unicode.
- HTML entity text.
- Raw UTF-8 bytes.
- Double-encoded strings.
- Unicode normalization variants.

During triage, never compare raw strings across WAF/gateway/app and assume strict equivalence or divergence without checking decode stages.

### 27.1. Avoid double-decoding inside the monitoring pipeline

If the application URL-decodes query params once while analytics percent-decodes a second time, dashboards display content **different from what the app processed**.

Best practices:
1. Have producers declare `representation_stage` where needed.
2. Let application parsers handle protocol decoding.
3. Prioritize **semantic outcomes** and **validator rule IDs** in security events.
4. Never reinterpret raw payloads from events as HTML/XML/SQL.
5. Where exceptional forensic raw capture exists, document access controls and encoding semantics explicitly.

**Telemetry must never become a second, uncontrolled parser.**

### 27.2. Fingerprinting and normalization can cause collisions

Stripping whitespace, lowercasing, removing punctuation, and hashing can collapse genuinely distinct values onto one fingerprint. Using fingerprints to **block users** risks severe false positives from collisions.

Prefer **rejection reason + operation + trusted source key** for common detection rather than opaque “sanitized payload hashes”.

## 28. Availability: never let the monitoring pipeline become a weak point

Attackers can trigger high rejection volumes to:
- Fill log storage.
- Trigger metric time-series explosions.
- Saturate collectors/exporters.
- Create millions of Redis keys.
- Force SIEMs into expensive queries.
- Trigger alert storms overwhelming operators.
- Slow down APIs via synchronous logging.

Design explicit observability **budgets**:

| Resource | Safeguard |
|---|---|
| Log bytes | Field allowlists, max event size, sampling |
| Metric series | Stable operation/reason labels, avoid dynamic IDs |
| Correlation state | TTLs, max keys, bounded per-key state |
| Queue/storage | Batch writes, backpressure, retention |
| Collector CPU/RAM | Limits, load tests, queue sizing |
| Alert volume | Grouping, dedup, cooldowns, suppression |
| Investigator time | Severity tiers, runbooks, rollout markers |
| Response latency | Non-blocking telemetry where policy allows |

### 28.1. Backpressure must never break validation

If analytics slows down, input validation and authorization must continue enforcing normally. There is never any excuse to let raw user filters enter SQL simply because the security event queue is full.

### 28.2. Fail-open vs fail-closed depends on function

**Monitoring-only enrichment** should degrade gracefully to preserve app availability.

**Mandatory security policy enforcement** such as authn/authz/transactional quotas may require fail-closed behavior when critical dependencies fail.

Never use a blanket rule “telemetry down = block everything” or “telemetry down = drop all security checks”. Classify each component explicitly as:
- Observability only.
- Advisory risk signal.
- Synchronous enforcement.
- Critical authorization control.

### 28.3. Telemetry ingestion lag

If the event stream lags by two minutes, live alerts reflect events from two minutes ago. Dashboards should display ingest lag and coverage; automated responders must never assume zero-latency streams.

## 29. SQL querying events: aggregating by safe metadata

In a security event store, aggregate by **operation/reason** without raw payloads. Example on a SQLite test database:

```python
def top_rejections(conn, start_iso, end_iso, minimum_count=10):
    if minimum_count < 1 or minimum_count > 100_000:
        raise ValueError("Invalid minimum_count")

    return conn.execute(
        """
        SELECT
            operation,
            reason,
            COUNT(*) AS rejected_count
        FROM input_rejection_events
        WHERE event_timestamp >= ?
          AND event_timestamp < ?
        GROUP BY operation, reason
        HAVING COUNT(*) >= ?
        ORDER BY rejected_count DESC
        LIMIT 100
        """,
        (start_iso, end_iso, minimum_count),
    ).fetchall()
```

**Conditions for sound interpretation:**
- `event_timestamp` is a **trusted canonical UTC timestamp** in ISO format lexically comparable per contract; production should use native DB timestamp types.
- The table holds **deduplicated canonical events**; otherwise `COUNT(*)` counts deliveries/log lines rather than requests.
- `start_iso`/`end_iso` pass timestamp schema validation while still **parameterized**.
- `operation`/`reason` come from a server-owned catalog, never raw user strings.
- If events are sampled, counts carry bias; use pre-aggregated counters for exact volumes.
- Run queries under an account authorized to read telemetry; never expose sensitive source metadata to public users.

**Even monitoring analytics must use SQL bind parameters.** This directly bridges the lesson topic with database-layer injection prevention.

## 30. Case study: report search filters rejected after a release

### 30.1. Background

A multi-tenant platform exposes:

```http
POST /api/reports/search
Content-Type: application/json
Authorization: Bearer ...
```

Valid request:

```json
{
  "status": "PAID",
  "sortBy": "created",
  "direction": "desc",
  "limit": 50
}
```

The server:
- Validates JSON types and enums.
- Allowlists `sortBy`/`direction`.
- Derives tenant from the authenticated principal.
- Uses SQL prepared statements for values.
- Queries authorized reporting views only.
- Enforces max result rows and timeouts.

The API begins logging `UNSUPPORTED_SORT_FIELD` across many requests.

### 30.2. Initial alert

```text
service: reporting-api
operation: reports.search
window: 5 minutes
attempts: 2,000
rejections: 900
ratio: 45%
reason: UNSUPPORTED_SORT_FIELD
alert: elevated rejections
```

Looking only at `900`, operations might assume a major attack.

Triage reveals:
- The spike started right after deploying `web-client-v4`.
- Most failing requests came from `web-client-v3`.
- Older clients still send `sortBy="lastUpdated"` while the updated server accepts only `"created"`/`"total"`.
- Sources span many long-standing tenants.
- No spikes in `UNEXPECTED_PARSER_FAILURE` or exfiltration signals.
- WAF shows no significant increase in related policy matches.

**Appropriate conclusion:** likely a **client/server contract regression**, insufficient proof of an injection attack. Action: restore backward compatibility or update client/schema, watch rejection rates recover, and avoid locking out customers.

### 30.3. A different alert

In the same system, a cluster of anonymous requests repeatedly:
- Submits out-of-allowlist sort/filter values.
- Probes multiple disparate operations in a short span.
- Triggers `PATH_POLICY_DENIED` and `URL_DESTINATION_DENIED` spikes on related endpoints.
- Lacks valid SDK versions.
- Correlates with unexpected parser failures on another service.

This **warrants deeper investigation**, while still requiring:
1. Correlating trusted source/request metadata.
2. Checking false positives (authorized QA/pentest, misconfig, internal fuzzing).
3. Reviewing parser failures and SQL construction in the other service.
4. Checking whether any privilege was bypassed or data read.
5. Throttling sources by risk/TTL without blindly banning shared NAT/IPs.
6. Fixing root causes if actual injection exists.

### 30.4. Response flow model

```mermaid
flowchart TD
    A["Policy rejects input"] --> B["Canonical event: stable reason + request ID"]
    B --> C["Metrics + bounded stream state"]
    C --> D{"Threshold + context?"}
    D -->|"No"| E["Observe baseline"]
    D -->|"Yes"| F["Correlate deploy/client/WAF/parser"]
    F --> G{"Likely cause?"}
    G -->|"Integration regression"| H["Fix SDK/schema/rollback"]
    G -->|"Suspected abuse"| I["Triage + scoped mitigation"]
    G -->|"Confirmed exploit"| J["Incident response + fix parser boundary"]
    K["Tenant-safe authz + SQL binding"] --- A
    L["Privacy-safe logs + TTL"] --- B
```

### 30.5. What must not be forgotten

A repeated rejected-input alert **never guarantees accepted requests are safe**. If SQL concatenation exists in another parameter or query, completely schema-valid inputs can still exploit it. **Monitoring does not replace prevention and security testing.**

## 31. Execution testing: from events to alerts

A detection codebase can pass counter unit tests while miscounting system-wide. Test across layers.

### 31.1. Event taxonomy unit tests

Verify:
- Unknown reason codes fall back to a finite label.
- Inputs with control characters never reach metric labels.
- `operation` uses trusted route IDs, never raw paths with dynamic IDs.
- `accepted` carries reason `NONE`.
- `rejected` is never recorded as `failed`.
- Monitor-only WAF matches do not increment blocked-request counts.
- Multiple failing fields on one request count as one rejected request.
- Raw passwords/tokens/bodies are omitted.

### 31.2. Detector and threshold unit tests

Beyond section 14 tests:
- Exact thresholds: equal, just below, just above.
- Window edges: `t=0`, `t=59.999`, `t=60.0` for a 60s window.
- Rejection ratios: 8/10, 9/10, 1/1, and zero denominator in aggregators.
- Source isolation: two principals behind shared NAT/IP remain distinct.
- Out-of-order time/events.
- Duplicate event IDs.
- High-cardinality keys and cap behavior.
- Long key strings, Unicode, or invalid identifiers.
- Clock shifts/late arrivals under event-time processing.
- Recovery after detector restarts or Redis failovers.

### 31.3. Integration tests across gateway + app

Send controlled requests in a test environment:
1. Valid request → input-accepted metric increments once.
2. Invalid enum → exact canonical reject reason and HTTP status.
3. Edge WAF block → not counted as app accepted request.
4. WAF monitor-only match → match metric rises while `blocked requests` stays flat.
5. One request with multiple invalid fields → 1 rejected request and separate rule count.
6. Network retry of same request → counted per attempt rules without duplicating event delivery.
7. App 500 exception → internal failure signal, not validation rejection.
8. Logged events contain no raw form secrets or request bodies.
9. WAF/gateway/app correlation avoids triple-counting.
10. Telemetry sink unavailable → app retains validation/authz enforcement.
11. Multi-region events → state/window/bucket behavior matches design.
12. Alerts fire when crossing thresholds without auto-blocking on low-confidence signals.

### 31.4. Valid-traffic testing to prevent false positives

Often overlooked—test:
- Old SDKs sending deprecated fields.
- Client retry storms after network drops.
- Batch imports with numerous invalid rows.
- Users repeatedly mistyping forms.
- Multiple users sharing NAT egress.
- Authorized QA/security tests with internal tags.
- Deployments changing validation schemas.
- Public API docs examples containing stale formats.

Verify the system detects anomalies **without over-blocking**. Maintain mechanisms to review/tune false positives without exposing enforcement bypasses.

### 31.5. Resource-budget stress tests during floods

Stress test:
- Metric cardinality caps.
- Redis key/state limits.
- Queue backpressure and exporter lag.
- Event size/rate caps.
- Collector/detector memory and CPU.
- Zero continuous stack-trace/raw-payload log spam.
- No security bypasses when telemetry fails.
- Automated action rollback/TTL enforcement.

**A detector that collapses under rejection floods fails right when needed most.**

## 32. Measuring post-deployment detection quality

Quality is more than “how many alerts fired”:

| Metric | Meaning | Caveat |
|---|---|---|
| True positive investigations | Cases confirmed relevant | Requires ground truth and review |
| False positive rate | Alerts turning out legitimate | Some cases lack sufficient data |
| Alert precision | Confirmed positives / reviewed alerts | Biased if reviewing high severity only |
| Detection recall | Fraction of attacks detected | Hard to measure without knowing all attacks |
| Time to triage | Time until initial investigation | Must not trade off via alert overload |
| Time to mitigation | Time to appropriate action | Weigh action quality too |
| Block collateral damage | Legitimate users impacted | Priority check for auto-blocking |
| Telemetry coverage | % traffic emitting canonical events | Coverage gaps cause false negatives |
| Observability cost | Storage/series/CPU/alerts | Must stay budgeted |
| Rule drift | Unmapped new reasons | Prevents losing signal across schema shifts |

### 32.1. Do not treat all unconfirmed alerts as false positives

Some cases lack forensic evidence to decide. Use labels:
- Confirmed attack.
- Likely malicious.
- Likely benign integration/client issue.
- Confirmed benign.
- Unknown/insufficient evidence.

Ground labels using security reviews, bug tickets, deployment timelines, and authorized test campaigns where available. **Never treat a detector's own block action as proof the detector was right**.

### 32.2. Tune thresholds using data and impact

Before auto-enforcing:
- Run in monitor-only/shadow mode.
- Inspect legitimate client distributions.
- Assess false-positive blast radius (especially NATs, paid partners).
- Define TTL/review processes.
- Test response logic, proxy behavior, and performance.
- Roll out incrementally to small cohorts if suitable.
- Maintain emergency rollback capability.

Never publish a single rigid cross-API threshold like “10 rejects per minute is definitely an attack”. Thresholds require evidence and ongoing review.

## 33. Concise runbook: when is urgent action needed?

### 33.1. Routine investigation tier

Signals:
- Validation rejections spike on one field/SDK.
- Zero parser 5xx or data-access anomalies.
- Many legitimate users affected.

Actions:
1. Check releases and schema versions.
2. Contact the endpoint-owning team.
3. Evaluate rollback/fix.
4. Annotate dashboards to curb false alarms.
5. Monitor recovery.

### 33.2. Priority security triage tier

Signals:
- Repeated sensitive policy denials.
- Operation diversity mismatched with client workflows.
- Intense bursts or distributed low-and-slow patterns.
- Some unexpected 5xx parser/query failures.

Actions:
1. Correlate safe telemetry by trusted IDs.
2. Inspect parser boundaries for bugs.
3. Tighten safeguards on at-risk endpoints, scoped by principal/operation.
4. Investigate data exposure, side effects, and DB privileges.
5. Open an incident if impact is confirmed or indicators are strong.
6. Preserve evidence per retention/IR policies.

### 33.3. Incident tier

Signals:
- Confirmed successful injection.
- Unauthorized data reads.
- Unauthorized actions or service compromise.
- Significant availability degradation.

Actions:
1. Activate the incident response process.
2. Contain along the blast radius without destroying needed evidence.
3. Patch/remove the injection path; disable the endpoint if needed.
4. Audit authorization, least privilege, output encoding, and downstream sinks.
5. Rotate credentials if exposure is plausible.
6. Assess impact on data, logs, backups, and tenants.
7. Deploy regression tests and verify recovery.
8. Run a post-incident review covering detection gaps and false positives.

**Repeated rejected input is an investigative input signal, not sufficient evidence to declare an incident.**

## 34. Common anti-patterns

| Anti-pattern | Why it is wrong | Replacement |
|---|---|---|
| Labeling all HTTP 4xx as injection | 4xx has diverse causes | Semantic reason taxonomy |
| Counting WAF + gateway + app as three attempts | Counts one request thrice | Canonical events + correlation |
| Treating 500 SQL error as “safely rejected” | Could be a parser bug | Separate unexpected-failure alert |
| Using raw exception messages as reason labels | Data leaks / cardinality | Server-owned reason constants |
| Labeling metrics with IP/user/email | Series explosion / privacy | Low-cardinality metrics; access-controlled logs |
| Trusting client `X-Forwarded-For` | Spoofable source keys | Trusted proxy configuration |
| Banning shared NAT IPs after a few errors | Collateral damage | Principal/API-key scope and review |
| Alerting on 100% ratio from 1/1 | Sample too small | Minimum attempts and volume |
| Using counts alone, ignoring denominators | High volume can be normal | Count + ratio + baseline |
| One threshold for all endpoints | Workloads vary widely | Per-operation policies |
| Using only 1-minute windows | Misses low-and-slow probes | Short + long windows |
| Storing every raw request payload | Privacy/security/log DoS | Safe metadata + bounded collection |
| Hashing raw tokens without secrets | Guessable / dictionary risk | Omit payload hashes, or use HMAC if needed |
| Treating sampled logs as true counts | Biased volume | Counters/pre-aggregates |
| Redis keys without TTL | Memory leaks | Atomic TTLs and eviction policies |
| Single-process counters for distributed clusters | Misses cluster-wide traffic | Shared aggregation/streams |
| Synchronous blocking loggers on request paths | Telemetry causes latency/DoS | Async bounded pipelines |
| Auto-blocking all post-release spikes | Client regressions | Deploy correlation and triage |
| Long `sleep` tarpits inside workers | Exhausts connections | Gateway throttling/admission |
| Responses revealing rule thresholds | Detection oracle | Generic safe public codes |
| Feeding raw payloads to tool-enabled LLM triage | Prompt injection / secret leaks | Sanitized metadata, limited tools |
| Relying on WAF alone and skipping prepared SQL | Prevention stays essential | Binding + typed builders + authz |
| Substituting monitoring for privacy/access control | Data can still leak | Data governance + ACLs |
| Skipping false-positive tests | Locks out valid users | Benign-traffic integration tests |
| Missing rollback/TTL on responses | Prolonged wrongful blocks | Scoped, reversible mitigations |
| Treating lost metrics as zero attacks | Telemetry may be down | Coverage/ingest-lag checks |
| Alert storms opening infinite tickets | Burnout, missed incidents | Grouping, dedup, cooldowns |

## 35. Code review and operations checklist

1. **Definitions:** Are `rejected input`, auth denials, quotas, and internal failures clearly separated?
2. **Schema:** Are canonical events versioned with stable reason codes?
3. **Boundaries:** Is it clear which of WAF/gateway/app/DB emits each event?
4. **Actions:** Are block, challenge, monitor-only, and failure distinguished?
5. **Counting:** Is each logically rejected request counted once in canonical counters?
6. **Dedup:** Do event delivery retries avoid double-counting?
7. **Correlation:** Are request IDs managed by trusted ingress?
8. **Routes:** Are operation labels code-owned templates, never raw paths?
9. **Labels:** Do metric dimensions have finite cardinality?
10. **PII:** Are raw bodies, passwords, tokens, and queries excluded from logs?
11. **IPs:** Is trusted proxy configuration in place, accounting for NAT/shared IPs?
12. **Principals:** Do aggregation keys originate from trusted auth contexts?
13. **Tenants:** Are source/tenant IDs pseudonymized/protected per policy?
14. **Fingerprints:** Are plain hashes of low-entropy secrets avoided?
15. **Metrics:** Are rejected counts, attempted counts, ratios, reasons, and failure signals tracked?
16. **Windows:** Are short/long windows tailored per workload?
17. **Denominators:** Do ratios match scope/time with minimum sample guards?
18. **Baselines:** Are comparisons aligned with deployments, SDKs, business cycles, and traffic?
19. **Errors:** Do 5xx/parser failures have separate alerts apart from rejections?
20. **WAF:** Are rule matches kept distinct from confirmed blocks?
21. **Sampling:** Does log sampling avoid skewing volume estimates?
22. **Retention:** Are TTLs, retention, access controls, and audits defined for telemetry?
23. **Metrics exporter:** Are coverage, lag, and drop monitoring active?
24. **Store limits:** Are Redis state keys, event sizes, queues, and collector memory capped?
25. **Distributed:** Are cross-pod/region count semantics verified?
26. **Late events:** Are ingest-time/event-time policies and clock assumptions explicit?
27. **Alerts:** Do thresholds pair with minimum counts, ratios, and false-positive evidence?
28. **Rule ownership:** Is a security/platform/product team assigned ownership?
29. **Client regressions:** Are SDK/deploy/feature-flag checks run prior to blocking?
30. **Automation:** Are risk scores explainable and barred from asserting certainty without evidence?
31. **Response:** Do blocks/throttles enforce scope, TTL, rollback, and appeal paths?
32. **Public errors:** Do responses withhold detection rules and internal parser details?
33. **Authorization:** Does monitoring complement rather than replace principal/resource/tenant ACLs?
34. **SQL/NoSQL:** Do queries enforce binding, typed builders, and allowlists?
35. **OS/XPath/templates:** Are sink APIs safe per interpreter?
36. **Output encoding:** Are payloads entering HTML/logs/tickets/LLMs strictly treated as data?
37. **Tests:** Are positive, negative, threshold boundaries, ratios, duplicates, and latency tested?
38. **False positives:** Are shared NAT, old SDKs, batch imports, and retry storms tested?
39. **Failure modes:** Does telemetry failure leave mandatory security controls enforcing?
40. **Reviews:** Are incident/false-positive outcomes logged to tune rules?
41. **Capacity:** Can the monitoring pipeline sustain rejection floods within SLO?
42. **Operations:** Are runbooks, owners, dashboards, and on-call routing in place?
43. **Privacy compliance:** Are collection purposes and retention formally approved?
44. **Versioning:** Do metric/reason renames include migrations and contract tests?
45. **Evidence:** Are suspicious patterns clearly separated from confirmed exploits?

**A simple “block after N errors” rule does not make quality anti-injection monitoring.** Know what errors are counted, who is impacted, how context is evaluated, and what happens when detectors are wrong or unavailable.

## 36. Self-check questions

1. How does repeated rejected input differ from a single rejected request?
2. Why don't repeated 400/422 errors automatically prove SQL injection?
3. How can an old SDK causing 1,000 validation errors mimic an attack?
4. Does `WAF_POLICY_MATCH` in monitor-only mode mean the request was blocked?
5. Why shouldn't a 500 SQL parser exception be treated as a validation rejection?
6. If a request has three invalid fields, how many rejected requests should be counted?
7. Why does edge/gateway/app correlation require trusted request IDs?
8. What risks arise if clients control `X-Request-ID` and `X-Forwarded-For`?
9. Does one public IP reliably represent one user?
10. How do IPv6 temporary addresses affect per-IP counting?
11. Why prefer principal/API key context for authenticated traffic?
12. How do reason codes differ from raw exception messages?
13. Why omit IPs, emails, and request IDs from Prometheus labels?
14. Does structured logging automatically prevent PII leaks?
15. When logs are sampled, do log line counts equal exact rejected counts?
16. How do rejection count and rejection ratio complement each other?
17. Why is 1/1 = 100% insufficient for high-severity alerting?
18. What boundary artifact affects fixed windows?
19. What memory trade-off applies to sliding windows?
20. Why are in-process detectors insufficient for cross-pod traffic?
21. What risk arises from Redis `INCR` without atomic TTL?
22. If metrics/Redis go down, should validation and authorization be skipped?
23. Why separate monitor-only signals from enforcing rate limits?
24. Does a `429` necessarily reflect malicious input?
25. When should SDK/deployment timelines be checked before rate-limiting?
26. How can a user behind shared NAT suffer collateral blocking?
27. Why do low-and-slow probes evade 5-minute IP thresholds?
28. Why separate `unexpected_parser_failures_total`?
29. Should raw payloads be logged to collect common injection strings?
30. Why do plain hashes of tokens/emails fail to protect privacy?
31. How can monitoring itself suffer log/metric injection?
32. What risk arises when passing raw attacker requests to tool-equipped LLMs?
33. Do GraphQL query-cost rejections mean the same thing as SQL injection?
34. Why don't rejection counts prove accepted requests are safe?
35. Why does a progressive response require TTL and rollback?
36. How do rate limiting and alert detection differ in purpose?
37. What should you inspect when rejections spike right after a deploy?
38. What limitation affects an alert reporting 100 rejected requests without an attempted denominator?
39. How does PromQL counter `increase` differ from counting audit log events?
40. How much internal rule ID/threshold detail should public responses reveal?
41. What false-positive tests matter for partner APIs?
42. How do you stop rejection floods from breaking the observability pipeline?
43. When might repeated rejected input require activating incident response?
44. Which preventive controls must remain intact even when monitoring works well?
45. What data is needed to distinguish suspicious probing from confirmed exploitation?

## 37. Summary

**Repeated rejected input** is a **behavioral monitoring signal**: recurring policy rejections by source, operation, or reason within a window may indicate injection probing, automation abuse, **or** client/SDK regressions and normal workflow errors. Design event schemas and detection pipelines to separate **rejected**, **detected/monitor-only**, **rate-limited**, and **unexpected failed** outcomes.

Reliable systems use **stable reason codes**, **trusted identities**, **canonical request-level correlation**, low-cardinality metrics, and privacy-safe structured events. For detection, combine **counts + ratios + minimum samples + baselines + diverse signals** across short and long windows; never conclude attacker identity from a single IP or 4xx spike. Prometheus/PromQL suits service/operation aggregates, while per-principal investigations belong in TTL-governed, access-controlled analytics stores. Distributed counters require atomicity, expiry, load limits, and explicit failure policies.

Responses must be **proportional and reversible**: observe, alert, triage, throttle, challenge, or apply scoped/TTL restrictions. Check deployments, SDKs, and batch jobs to curb false positives; never auto-ban broadly over a validation schema regression. Never log raw payloads/credentials or feed attack inputs into metric labels or tool-capable prompts.

Most importantly, **monitoring is not a form of parameterization or authorization**. Input validation, prepared SQL/typed NoSQL filters, safe OS argv, XPath variable binding, template controls, output encoding, least privilege, and resource budgets must protect the application even when detectors lose data or miss signals.

**Core code review question:** “Are we detecting **which requests were truly rejected**, using **trustworthy signals that leak no data**, or merely counting HTTP errors and locking out users—and if monitoring fails or misfires, do our anti-injection boundaries still hold?”
