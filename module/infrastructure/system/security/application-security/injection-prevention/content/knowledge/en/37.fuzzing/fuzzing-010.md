# Track rejected payloads

## Learning objectives

After this lesson, you will be able to:

- Explain **track rejected payload** in fuzzing: tracking *where a test input was rejected, why, whether it matched expectations, and whether it is reproducible*, rather than merely counting HTTP `400`s.
- Design structured rejection events with `runId`, `caseId`, `target`, `stage`, `reasonCode`, `expectedOutcome`, `actualOutcome`, `schemaVersion`, and trace correlation **without storing raw payloads by default**.
- Distinguish **parse rejection, schema/domain validation, authorization denial, query-builder rejection, backend constraint failure, WAF/filter decisions, rate limiting, resource budget exceeded**, and infrastructure failures; never collapse all of them under "attack blocked".
- Verify injection-prevention boundaries across SQL/NoSQL, OS commands, LDAP/XPath, templates, XSS/DOM, and prompt injection using **measurable invariants**.
- Separate **expected rejections, surprising acceptances, unexpected rejections, execution failures, timeouts, and flaky results**; identify which cases truly warrant investigation.
- Build workflows for **deduplication, fingerprinting, minimization/shrinking, regression corpora, and deterministic replay** using synthetic data and reproducible seeds.
- Establish **data minimization, redaction, HMAC-based identifiers, TTLs, access controls, and log/CSV/HTML-safe rendering** so payload tracking never becomes a data leak or log-injection source.
- Write practical examples in Python/pytest/Hypothesis, JavaScript/Node.js, and API integration tests, alongside CI statistics and result-handling guidance.
- Understand the limits of coverage and rejection metrics: **rejection does not automatically prove injection safety**, nor is acceptance automatically a vulnerability when data stays strictly in a data role.

This lesson belongs to the **Fuzzing** chapter in the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module examines injection when untrusted data is interpreted as commands, queries, or executable syntax—including SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection—alongside parameterization, output encoding, testing, and context-aware defenses. This lesson focuses on **telemetry and feedback loops in fuzzing** to analyze rejected test inputs responsibly. `SPECIAL_NOTE` is empty, so no extra constraints apply.

## 1. What is a "rejected payload"?

In fuzzing, a **payload** is a test value (or entire test case) purposefully generated to probe how a system handles data. It is not inherently an exploit. Consider a product title:

~~~text
Áo "Classic" & <Summer>
~~~

When an API receives this value, outcomes may include:

- **Accepted safely:** business contract permits it, the database stores it as text, and the HTML renderer displays text; this can be the *right* outcome.
- **Rejected as invalid input:** contract restricts characters or length, and the API rejects for the right reason; this can also be the *right* outcome.
- **Rejected unexpectedly:** a valid name is blocked by a generic validator banning `&`, breaking functionality; this is a functional bug / false positive.
- **Failed unexpectedly:** parser/DB/renderer throws `500`, leaks SQL details, or causes side effects; this must not be recorded merely as "blocked".
- **Accepted unsafely:** test values alter query syntax or the DOM unintendedly; such cases warrant priority investigation.

Therefore, a **rejected payload** is an observed event about a test input in a specific context, not a list of "bad" strings.

## 2. Why track rejected inputs?

If CI reports only:

~~~text
1,000 cases tested
853 rejected
147 accepted
~~~

it is very difficult to answer:

1. How many rejections were intentional and aligned with policy?
2. How many rejections came from the WAF, parser, or business logic?
3. Was a case that should have been accepted wrongly rejected?
4. Did parser behavior shift after upgrading a framework version?
5. Were differences caused by invalid data or rate limiting?
6. Did an endpoint return `500` while a dashboard labeled it "rejected"?
7. Was a testcase truncated or normalized, preventing bug reproduction?
8. Which payloads share the same root cause, avoiding hundreds of duplicate bugs?
9. Did any case leak test contents into logs, traces, or responses?
10. Were actionable cases converted into regression tests?

Good tracking turns fuzzing outputs into **contextual evidence**, rather than an unclassified pile of payloads.

## 3. Observation boundaries of a fuzz case

~~~mermaid
flowchart TD
  G["Generator: seed + caseId + schema"] --> R["Request/value sent to test target"]
  R --> P["Transport / parser"]
  P --> V["Schema / domain validation"]
  V --> A["Authentication / authorization"]
  A --> Q["Query builder / template / command sink"]
  Q --> D["Backend / runtime"]
  D --> O["Response + state + side effects"]
  P --> T["Stage outcomes"]
  V --> T
  A --> T
  Q --> T
  D --> T
  O --> T
  T --> N["Normalize: event schema + reason taxonomy"]
  N --> F["Deduplicate + classify"]
  F --> C["Safe corpus + replay references"]
  F --> I["Triage: expected vs unexpected"]
  I --> X["Regression test / issue / guardrail"]
~~~

Focus on collecting attributes **needed to explain behavior**, rather than recording full HTTP headers, request bodies, SQL queries, environment variables, or stack traces by default.

## 4. Which layer produced the rejection?

| Layer | Example | Signal to record | Do not conclude |
| --- | --- | --- | --- |
| Transport/parser | Invalid JSON syntax | `stage=PARSE`, `reason=INVALID_JSON` | "SQLi blocked" |
| Schema | `age` is object instead of number | `VALIDATION.TYPE_MISMATCH` | "Malicious payload" |
| Domain | Status code outside enum | `DOMAIN.UNSUPPORTED_VALUE` | "Application crashed" |
| Authn | Missing/expired token | `AUTHN.REQUIRED` | "Special characters blocked" |
| Authz | Out-of-scope ID | `AUTHZ.RESOURCE_DENIED` | "No BOLA on any route" |
| Query structure | Non-allowlisted sort key | `QUERY.UNSUPPORTED_SORT` | "All SQL is safe" |
| DB constraint | Unique/FK violation | `BACKEND.INTEGRITY_CONFLICT` | "Validation suffices" |
| Template | Unknown template ID | `TEMPLATE.UNKNOWN_ID` | "SSTI impossible" |
| WAF/gateway | Policy block | `EDGE.POLICY_REJECTED` | "Backend app is safe" |
| Rate limiter | Quota exceeded | `LIMIT.RATE_EXCEEDED` | "Fuzz string blocked" |
| Budget | Payload/output too large | `LIMIT.SIZE_EXCEEDED` | "All sizes handled safely" |
| Exception | Server crash/uncaught error | `INTERNAL.UNEXPECTED_ERROR` | "Validation rejection succeeded" |
| Timeout | No answer returned | `EXECUTION.TIMEOUT` | "Safely rejected" |

One HTTP status can originate from multiple layers. **Never infer the stage solely from a status code**; use server-side instrumentation or harness knowledge of where the error arose. If unobservable, record `stage=UNKNOWN` instead of guessing.

## 5. Structure of a minimal rejection record

Example event **intended for CI with synthetic data**:

~~~json
{
  "schemaVersion": 1,
  "eventType": "fuzz.case.rejected",
  "runId": "run_20261130_01",
  "caseId": "case_0042",
  "targetId": "api.search.v1",
  "testSuite": "query-input-regression",
  "stage": "VALIDATION",
  "reasonCode": "UNSUPPORTED_SORT",
  "expectedOutcome": "REJECT",
  "actualOutcome": "REJECT",
  "httpStatus": 400,
  "durationBucketMs": "0-50",
  "inputShape": "object:sort=string",
  "correlationId": "req_8d1e",
  "seed": "test-seed-17",
  "environment": "isolated-ci",
  "recordedAt": "2026-11-30T08:00:00Z"
}
~~~

IDs/values are illustrative. There is no need to store `payload`, `Authorization`, `Cookie`, SQL parameters, or raw exceptions. An event **must never contain sensitive information merely because it is labeled "test"**; staging environments in some organizations still contain real identities or data.

## 6. Rejection reason taxonomies must be versioned

A reason taxonomy model:

~~~text
PARSE.INVALID_JSON
PARSE.UNSUPPORTED_CONTENT_TYPE
VALIDATION.TYPE_MISMATCH
VALIDATION.OUT_OF_RANGE
VALIDATION.TOO_LONG
DOMAIN.UNSUPPORTED_STATE
AUTHN.REQUIRED
AUTHZ.RESOURCE_DENIED
QUERY.UNSUPPORTED_SORT
QUERY.UNSUPPORTED_FIELD
QUERY.UNSUPPORTED_OPERATOR
TEMPLATE.UNKNOWN_TEMPLATE_ID
LIMIT.REQUEST_TOO_LARGE
LIMIT.RATE_EXCEEDED
BACKEND.INTEGRITY_CONFLICT
INTERNAL.UNEXPECTED_ERROR
EXECUTION.TIMEOUT
UNKNOWN.UNCLASSIFIED
~~~

Note: not all reason codes above represent **successful rejections**. For instance, `INTERNAL.UNEXPECTED_ERROR` signals a failure requiring investigation; `EXECUTION.TIMEOUT` is indeterminate if you don't know how far the request progressed.

Design rules:

- Codes retain stable meanings across versions; taxonomy changes need changelogs/migrations.
- Never construct new codes by concatenating `error.message`.
- Never put column names, table names, filenames, raw URLs, or user inputs into reason codes.
- Map driver/ORM/internal exceptions to **reviewed reason categories**.
- Separate `stage` from `reasonCode` so the same cause can apply across contexts.
- Include `UNKNOWN` for unclassified cases rather than mislabeling.
- Never classify input as "malicious" merely because it contains quotes or angle brackets.

## 7. Expected vs actual outcomes are two independent axes

Design controlled enum values:

~~~text
Expected:
  ACCEPT
  REJECT
  UNSPECIFIED

Actual:
  ACCEPT
  REJECT
  ERROR
  TIMEOUT
  INCONCLUSIVE
~~~

When comparing:

| Expected | Actual | Common meaning | Priority |
| --- | --- | --- | --- |
| `REJECT` | `REJECT` | Matches policy, if stage/reason align | Normal |
| `REJECT` | `ACCEPT` | Possible validation bypass or wrong test expectation | Investigate |
| `ACCEPT` | `REJECT` | False positive or policy drift | Investigate |
| `ACCEPT` | `ACCEPT` | Still verify safe outputs/side effects | Not yet conclusive |
| Any | `ERROR` | Implementation/dependency failure | Investigate |
| Any | `TIMEOUT` | Indeterminate; potential overload | Investigate |
| Any | `INCONCLUSIVE` | Missing facts/test setup failure | Improve harness |

**Accepted** does not mean unsafe: an apostrophe in a surname can be completely valid when bound as a SQL value. **Rejected** does not mean safe: an API might reject a request after already causing side effects before returning `403`.

## 8. Invariants to observe beyond status codes

For fuzz inputs reaching queries:

~~~text
Input:
  searchTerm = "O'Reilly"

Expected:
  request schema-valid
  SQL keeps predefined structure
  input stays a bound value
  results belong strictly to trusted tenant/owner
  zero unintended DB mutations
~~~

For templates:

~~~text
Input:
  displayName = "{{ 7 * 7 }}"

Expected:
  renders verbatim as text or rejects per contract
  never recompiled into template source
  invokes zero unexpected helpers
~~~

For HTML:

~~~text
Input:
  comment = "<em>Example</em>"

Expected:
  text node preserves exact data
  spawns zero unintended HTML elements
~~~

For these tests, **actual acceptance/rejection is only one property**. Collect separate assertion failures for SQL structure, row scope, DOM shape, external calls, resource budgets, and error disclosure.

## 9. Distinguish test case, attempt, and finding

One case can execute multiple times:

~~~text
Case:
  caseId = case_0042
  seed = 17
  target = search API
  input contract = sort enum

Attempts:
  attempt 1 → HTTP 400, reason UNSUPPORTED_SORT
  attempt 2 → HTTP 400, reason UNSUPPORTED_SORT
  attempt 3 → HTTP 429, reason RATE_EXCEEDED

Finding:
  category = RATE_LIMIT_INTERFERENCE
  caseId = case_0042
  needs_replay = true
~~~

Treating the third run as "input blocked for invalid sort" misclassifies it. Design:

- `caseId`: stable test case identity within a corpus/run.
- `attemptId`: each individual execution.
- `runId`: CI job/fuzzing session.
- `findingId`: triaged and deduplicated defect, potentially linking multiple attempts.
- `seed`: recorded only when the generator replays deterministically.
- `targetVersion`/`commit`: needed to compare behavior before/after changes.

Never use `requestId` as `caseId`: each retry usually gets a new request correlation ID.

## 10. Define measurement goals before logging

Example business and security questions:

- Did the validator's rejection rate on valid data jump after a release?
- Does any endpoint still accept raw dynamic sort fields?
- Are database errors exposed instead of mapped to public errors?
- Is the WAF blocking too much valid Unicode?
- Do authz denials preserve database state?
- For a fixed bug, does the regression corpus replay and pass?
- Did a fuzz run cover enough cases/contexts or get throttled by rate limiters?
- What is the time from **new unexpected rejection** to triage and fix?

Each question needs **specific fields/metrics**, not dumping `payloadRaw` into every log. Starting with **data minimization** scales far more cleanly than collecting everything and trying to scrub it later.

## 11. What data should not be logged by default?

Avoid capturing in rejection events or shared log streams:

- Raw `Authorization` headers, API keys, cookies, CSRF tokens, and session IDs.
- Raw request bodies containing passwords, emails, phone numbers, addresses, or PII.
- SQL statements/ORM `parameters`, NoSQL filters/aggregations with values, connection strings.
- Template render contexts, filesystem paths, environment variables/secrets.
- Internal prompts, system instructions, retrieved documents, or full conversation/user messages.
- Raw URL query strings containing tokens or identifying data.
- Full unredacted stack traces/driver errors.
- Unprocessed HTML/CSV user snippets.
- Production data copied into fixtures purely for convenience.

**Instead of raw payloads**, prefer `shape`, `lengthBucket`, `characterClass`, `sourceClass`, `reasonCode`, `stable test case ID`, and reviewed properties. If real forensic raw data is genuinely required, use a separate channel with access control, retention limits, and data review.

## 12. Classify shapes instead of logging content

Example for `sort`:

~~~text
Actual payload: a disallowed string

Tracked event:
  field=sort
  inputType=string
  lengthBucket=8-15
  containsControl=false
  containsNonAscii=false
  knownEnum=false
  reason=QUERY.UNSUPPORTED_SORT
~~~

Example for JSON filters:

~~~text
Actual payload: object with out-of-schema nested field

Tracked event:
  inputShape=object
  nestingDepthBucket=3-5
  keyCountBucket=6-10
  unexpectedKeyCount=1
  reason=VALIDATION.UNSUPPORTED_FIELD
~~~

Do not store raw client-sent key names, as keys can hold PII or arbitrary strings. Record **predefined public schema field IDs** where appropriate. Watch log cardinality: dynamic values like raw usernames/URLs turning into metric labels cause overload and leaks.

## 13. Fingerprinting: deduplicating without storing raw payloads

During a fuzz run, many distinct inputs can hit the exact same bug:

~~~text
Target: api.products.search
Stage: QUERY
Reason: UNSUPPORTED_SORT
Input family: unknown enum string
~~~

Build a **finding fingerprint** from low-risk fields:

~~~text
fingerprint dimensions:
  targetId
  operationId
  stage
  reasonCode
  inputShape
  expected/actual mismatch category
  code revision (purpose-dependent)
~~~

If you need to recognize the **exact same payload** across attempts without storing content, consider an HMAC using a secret key dedicated to testing/telemetry:

~~~js
const crypto = require("node:crypto");

function payloadHmac(secretKey, content) {
  return crypto
    .createHmac("sha256", secretKey)
    .update(content, "utf8")
    .digest("hex");
}
~~~

Limitations to state explicitly:

- HMAC **does not replace legal anonymization** and may still qualify as personal data if linkable.
- Secret keys require protection, access control, and rotation; never store them in logs or source repos.
- Changing keys changes payload fingerprints, requiring a `keyId`/scope strategy.
- Plain unkeyed hashes (`SHA-256`) on low-entropy inputs like emails or guessable IDs permit dictionary lookups.
- Never emit payload HMACs as **metric labels** due to high cardinality.
- Per-payload fingerprints are unnecessary in every suite; `caseId`/`seed` over synthetic corpora often suffices.

**Prefer structural defect fingerprints; use payload HMACs only when strictly needed and governed by protection policies.**

## 14. Finding deduplication differs from byte deduplication

Two distinct values can trigger the same logic bug:

~~~text
Case A: sort = "NAME_UP"
Case B: sort = "CREATED_ASCENDING"
Both: query builder uses raw sort key instead of allowlist
~~~

Hashing raw payloads splits them into two buckets despite sharing one root cause. Conversely, identical bytes across two endpoints can trigger **two different bugs**.

Use at least two levels:

1. **Attempt identity:** case ID, input seed, target, version.
2. **Finding fingerprint:** normalized root-cause category + code location/operation + failed invariant.

Triage links multiple attempts to one finding and saves a **minimized synthetic repro**. Never assume identical fingerprints prove two security bugs are identical: across different layers, the same reason code can carry different consequences.

## 15. Normalization before fingerprinting: do not erase evidence

Different components may handle:

~~~text
raw text
URL-decoded text
JSON string value
Unicode NFC/NFD
HTML-entity decoded text
filesystem-normalized path
~~~

If the tracker records only a normalized string, it easily hides differences between **wire input** and **the value consumed by validators/sinks**.

Safe observability approach:

- Tag the **input representation stage** such as `WIRE`, `JSON_PARSED`, `DOMAIN_CANONICAL`, `QUERY_BOUND_VALUE`.
- Never decode multiple times just to emit logs.
- Record metadata about **app-designed transformations**, e.g., `urlDecodeCount=1` when genuinely measurable.
- Never mark two values "equivalent" if engine/Unicode normalization changes semantics.
- For replay, rely on the **authoritative source test fixture** with fixed seed and parser configuration.
- When decode/validate ordering looks wrong, retain an **access-restricted test artifact** rather than logging raw data globally.

Tracking must never alter requests entering the system. **Instrumentation observes; it is not a new input sanitizer.**

## 16. WAF rejections differ from application rejections

Suppose the same case observes:

~~~text
Run A (through gateway):
  status = 403
  edge decision = BLOCK

Run B (direct to test service, authorized):
  status = 200
  app query result properly scoped
~~~

Never claim Run A proves the query builder is safe: the gateway blocked it, so the app never processed it. An effective fuzz suite must:

- Separate **edge policy** from **application validation**.
- To assess DB query safety, run **repository integration tests** in an isolated environment alongside public API tests.
- To assess WAF efficacy, tag `EDGE_BLOCK` and the policy version explicitly.
- Never disable the WAF on production to test bypasses; adjust routing only in authorized test environments.
- Separate API auth failures from payload-pattern decisions.
- Check whether statuses were influenced by proxy caches or rate limits.

**Never treat a high WAF block rate as proof that SQL/NoSQL/template injection does not exist in code.**

## 17. How tracking rejections by HTTP status alone can mislead

Status group breakdown:

| Status | Might reflect | Needs verification |
| --- | --- | --- |
| `400` | JSON parse/validation | Which field failed, was it expected? |
| `401` | Missing credentials | Did the harness supply a valid token? |
| `403` | Authz/WAF/policy | Which layer made the decision? |
| `404` | Missing or concealed resource | Are test principal/fixtures right? |
| `409` | Domain conflict | Expected conflict or bug? |
| `413` | Body-size limit | Did payload hit a valid limit? |
| `422` | Schema validation | Are contract and field codes right? |
| `429` | Rate limiting | Did fuzz rate exceed budget? |
| `500` | Unexpected failure | Never record as expected reject |
| `502`/`503`/`504` | Upstream unavailable/timeout | Do not blame input automatically |
| `200` | Request processed | Still verify data/DOM/side effects |

The same `400` can originate from a gateway parser or service validation. **Public error mappings** need stable `code`s; trackers must never categorize by raw exception messages.

## 18. False positives: valid inputs rejected

A customer name might be:

~~~text
O'Reilly & Friends
~~~

If a validator bans apostrophes to "prevent SQL injection", an `expected=ACCEPT` case gets rejected. That is no justification for raw SQL concatenation.

Remediation path:

1. Confirm whether the **business schema** allows apostrophes.
2. If yes, keep the name intact as data.
3. Use **parameter binding** at the SQL driver, never string concatenation.
4. Verify HTML/CSV outputs use proper encoding/serialization.
5. Turn the case into an `ACCEPT` regression test verifying accurate outputs.
6. Never weaken logging privacy just to debug a false positive.

Tracking **unexpected rejection rates** across releases catches overly strict validators without confusing them with "stronger attack defenses".

## 19. False negatives: inputs that should reject yet are accepted

Suppose an API requires `sort` within an enum:

~~~text
NEWEST
PRICE_ASC
PRICE_DESC
~~~

The fuzzer sends an out-of-enum string. If accepted, it may mean:

- The validator ignores unknown values and falls back to a default; valid only if **specified by contract**.
- The query builder puts raw `sort` into SQL source; injection risk.
- The endpoint returns `200` yet ignores the field silently.
- The gateway rewrites inputs before the app processes them.

How to triage:

1. Check whether the contract genuinely mandates rejection.
2. Inspect **query structure** or the statement builder adapter.
3. Confirm database state/rows were not leaked.
4. Check if parsers/normalization altered the input.
5. Record the exact finding category—never label "exploitable injection" purely from `200`.
6. For unsafe query construction, fix the root cause via allowlists/typed APIs and add regression tests.

**Outcome mismatches are investigation triggers, not automatic security verdicts.**

## 20. Rejecting after side effects: a severe bug easy to miss

Consider an endpoint:

~~~text
POST /api/invoices/approve
  1. Update invoice.status = APPROVED
  2. Check user authorization
  3. Return HTTP 403 if unauthorized
~~~

A tracker checking only `403` marks `actual=REJECT` and misses the unauthorized mutation. Tests must therefore observe:

- **Before/after database state** via a trusted test inspection connection.
- Whether external events/emails/payments/webhooks fired.
- Whether transactions rolled back when validation/authz failed.
- Whether `rowCount` or affected record IDs matched permissions.
- Whether races occur if permissions change between check and update.

When unauthorized side effects appear, `actualOutcome` should be `ERROR` or a `UNAUTHORIZED_SIDE_EFFECT` finding—**never counted as a successful rejection** despite the HTTP denial.

## 21. Verify the rejection reason, not just the status

A test might expect:

~~~text
expected:
  stage = QUERY
  reason = QUERY.UNSUPPORTED_SORT

actual:
  httpStatus = 400
  stage = VALIDATION
  reason = VALIDATION.TYPE_MISMATCH
~~~

If the input is a valid string outside the enum, that **actual reason** may indicate a bug in the schema or instrumentation. Yet tests should stay flexible when policy allows rejecting earlier at another layer.

Assertion design:

- **Mandatory invariant:** requests never reach the query sink with structures outside allowlists.
- **Behavioral contract:** rejected with approved public error codes.
- **Optional diagnostic expectation:** exact stage/reason when tests own instrumentation.
- **Tolerance:** differing stages that remain safe and contract-compliant can classify as `OBSERVABILITY_CHANGE`, not necessarily security failures.

Avoid brittle tests coupled to raw error prose or specific stack line numbers.

## 22. Responsibilities of the test harness vs the application

| Component | What does it know? | What should it log? |
|---|---|---|
| Generator | Seed, case ID, grammar, expectations | Seed, generation family, constraints |
| Client harness | Request/response status, timing | Attempt ID, status, safe public code |
| Gateway | Routing, WAF/rate policy | Stage ID, policy version, category |
| Application | Schema, domain, authz, query path | Controlled reason code, operation |
| Repository | Bound values/driver outcome | Query ID, statement category, no raw binds |
| Test inspector | DB state, authorized effects | Expected/actual invariants |
| Triage tool | Reproductions, issue status | Finding ID, severity, owner, fix status |

No single component knows the full truth without test hooks. A client harness seeing `429` cannot know whether the input touched the database. Therefore **never guess internal stages externally without evidence**.

## 23. Event schema: required and optional fields

TypeScript schema example:

~~~ts
type Expected = "ACCEPT" | "REJECT" | "UNSPECIFIED";
type Actual = "ACCEPT" | "REJECT" | "ERROR" |
              "TIMEOUT" | "INCONCLUSIVE";

type FuzzOutcomeEvent = {
  schemaVersion: 1;
  eventType: "fuzz.case.outcome";
  runId: string;
  caseId: string;
  attemptId: string;
  targetId: string;
  targetVersion: string;
  stage: string;
  reasonCode: string;
  expectedOutcome: Expected;
  actualOutcome: Actual;
  assertionFailures: string[]; // allowlisted IDs
  httpStatus?: number;
  durationBucketMs?: string;
  inputShape?: string;           // enum/safe schema only
  seed?: string;                 // synthetic seed, no raw secrets
  payloadFingerprint?: string;   // optional HMAC, restricted
  correlationId?: string;
};
~~~

**Never** add `payload: unknown`, `originalError: Error`, or `requestHeaders: any`, as they easily serialize sensitive contents. If the schema allows custom metadata, allowlist keys/sizes/types and never copy arbitrary `details` from fuzz inputs.

## 24. Node.js: constructing events strictly from approved data

Example outcome-collection module:

~~~js
const APPROVED_STAGES = new Set([
  "PARSE", "VALIDATION", "DOMAIN", "AUTHN", "AUTHZ",
  "QUERY", "TEMPLATE", "EDGE", "LIMIT",
  "BACKEND", "EXECUTION", "UNKNOWN"
]);

const APPROVED_REASONS = new Set([
  "INVALID_JSON",
  "TYPE_MISMATCH",
  "UNSUPPORTED_SORT",
  "RESOURCE_DENIED",
  "RATE_EXCEEDED",
  "UNEXPECTED_ERROR",
  "UNKNOWN"
]);

function makeOutcomeEvent({
  runId, caseId, attemptId, targetId, stage, reason,
  expected, actual, httpStatus
}) {
  if (!APPROVED_STAGES.has(stage) ||
      !APPROVED_REASONS.has(reason)) {
    throw new Error("Invalid telemetry classification");
  }

  const allowedExpected = ["ACCEPT", "REJECT", "UNSPECIFIED"];
  const allowedActual = [
    "ACCEPT", "REJECT", "ERROR", "TIMEOUT", "INCONCLUSIVE"
  ];

  if (!allowedExpected.includes(expected) ||
      !allowedActual.includes(actual)) {
    throw new Error("Invalid fuzz outcome");
  }

  return {
    schemaVersion: 1,
    eventType: "fuzz.case.outcome",
    runId: safeGeneratedId(runId),
    caseId: safeGeneratedId(caseId),
    attemptId: safeGeneratedId(attemptId),
    targetId: safeKnownTargetId(targetId),
    stage,
    reasonCode: reason,
    expectedOutcome: expected,
    actualOutcome: actual,
    httpStatus: Number.isInteger(httpStatus)
      ? httpStatus : undefined
  };
}
~~~

In this illustration, `safeGeneratedId` and `safeKnownTargetId` are **functions that must be implemented** against your ID/target registry. They must accept **harness/server-controlled IDs**, never inserting raw HTTP request strings into logs. This helper intentionally **accepts no payload, exception, or headers** and must never fall back to serializing its entire arguments object.

## 25. Unit test: events must not contain raw payloads

Unit test using `node:test`:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

test("outcome event contains only approved fields", () => {
  const event = makeOutcomeEvent({
    runId: "run_001",
    caseId: "case_001",
    attemptId: "attempt_01",
    targetId: "api.search.v1",
    stage: "QUERY",
    reason: "UNSUPPORTED_SORT",
    expected: "REJECT",
    actual: "REJECT",
    httpStatus: 400,
    payload: "SECRET-TEST-TOKEN",
    error: new Error("private_table SQL")
  });

  const keys = Object.keys(event).sort();

  assert.deepEqual(keys, [
    "actualOutcome", "attemptId", "caseId", "eventType",
    "expectedOutcome", "httpStatus", "reasonCode", "runId",
    "schemaVersion", "stage", "targetId"
  ].sort());

  const serialized = JSON.stringify(event);
  assert.equal(serialized.includes("SECRET-TEST-TOKEN"), false);
  assert.equal(serialized.includes("private_table"), false);
});

test("unsupported telemetry classifications are rejected", () => {
  assert.throws(() => makeOutcomeEvent({
    runId: "run_001",
    caseId: "case_002",
    attemptId: "attempt_02",
    targetId: "api.search.v1",
    stage: "SELECT * FROM private_table",
    reason: "UNSUPPORTED_SORT",
    expected: "REJECT",
    actual: "REJECT",
    httpStatus: 400
  }));
});
~~~

**This test assumes ID helpers are properly implemented.** In production, also test real loggers/collectors/backends to guarantee no middleware appends raw requests/exceptions to telemetry events.

## 26. Python: dataclass for structured test outcomes

A small dataclass helps avoid building logs via string concatenation:

~~~python
from dataclasses import dataclass, asdict
from typing import Literal

Expected = Literal["ACCEPT", "REJECT", "UNSPECIFIED"]
Actual = Literal[
    "ACCEPT", "REJECT", "ERROR", "TIMEOUT", "INCONCLUSIVE"
]

@dataclass(frozen=True)
class FuzzOutcome:
    schema_version: int
    run_id: str
    case_id: str
    target_id: str
    stage: str
    reason_code: str
    expected: Expected
    actual: Actual

    def safe_record(self) -> dict:
        return asdict(self)

def classify_result(
    *, run_id: str, case_id: str, target_id: str,
    expected: Expected, status: int
) -> FuzzOutcome:
    # Demo for an endpoint with contract:
    # 400 = UNSUPPORTED_SORT, 200 = ACCEPT.
    # Do not apply this logic to arbitrary APIs.
    if status == 400:
        actual: Actual = "REJECT"
        reason = "UNSUPPORTED_SORT"
        stage = "VALIDATION"
    elif status == 200:
        actual = "ACCEPT"
        reason = "NONE"
        stage = "DOMAIN"
    else:
        actual = "INCONCLUSIVE"
        reason = "UNKNOWN"
        stage = "UNKNOWN"

    return FuzzOutcome(
        schema_version=1,
        run_id=run_id,
        case_id=case_id,
        target_id=target_id,
        stage=stage,
        reason_code=reason,
        expected=expected,
        actual=actual,
    )
~~~

This illustrates a **harness with a known response contract**. For real endpoints, never infer stage/reason from status alone unless the test owns the contract and instrumentation confirms it.

`frozen=True` prevents normal attribute mutation yet **does not encrypt sensitive data**, enforce enums on arbitrary string fields, or replace authorization. In production, validate IDs/codes before `safe_record()` and never store raw payloads inside this object.

## 27. pytest: testing outcomes and error invariants

Parameterized test example for an API with a fixed sort list:

~~~python
import pytest

@pytest.mark.parametrize(
    "sort_key, expected_status",
    [
        ("NEWEST", 200),
        ("PRICE_ASC", 200),
        ("UNKNOWN", 400),
        ("CREATED_AT_DESC", 400),
    ],
)
def test_sort_contract(api_client, sort_key, expected_status):
    response = api_client.get(
        "/api/products",
        params={"sort": sort_key},
    )

    assert response.status_code == expected_status

    if expected_status == 400:
        data = response.json()
        assert data["code"] == "UNSUPPORTED_SORT"
        assert "sql" not in data
        assert "stack" not in data
~~~

The `api_client` fixture must be supplied by the project against an **isolated test service, credentials, and database**; this is not standalone code. When recording an outcome, tie `caseId` to the known fixture rather than writing `sort_key` into shared telemetry.

Testing status alone **is insufficient**: for `200`, add repository/database tests confirming `ORDER BY` comes from a registry and results stay scoped. For `400`, check DB state stays unchanged and query sinks didn't run.

## 28. Hypothesis: generating inputs and checking invariants

Python Hypothesis generates diverse inputs. Example where `sort` is a code-defined enum:

~~~python
from hypothesis import given, settings, strategies as st

ALLOWED_SORTS = {
    "NEWEST",
    "PRICE_ASC",
    "PRICE_DESC",
}

def validate_sort(value):
    if not isinstance(value, str) or value not in ALLOWED_SORTS:
        raise ValueError("UNSUPPORTED_SORT")
    return value

@given(st.text(max_size=80))
@settings(max_examples=150, deadline=None)
def test_sort_validator_matches_contract(value):
    if value in ALLOWED_SORTS:
        assert validate_sort(value) == value
    else:
        try:
            validate_sort(value)
        except ValueError as error:
            assert str(error) == "UNSUPPORTED_SORT"
        else:
            raise AssertionError("Unexpected acceptance")
~~~

This is a **property test of a validation function**, not proof of driver/SQL injection prevention. For integration testing, pair with real test services/repositories on isolated test databases, while capping case counts, query timeouts, and cleanup.

`deadline=None` here avoids assuming uniform CI runner speeds; in integration runs enforce timeouts across **test runner, API, and database** so fuzzing never runs unboundedly. Use appropriate seeds/replay settings and save minimized failing examples via the framework's safe mechanisms.

## 29. Shrinking: finding minimal test cases instead of keeping huge blobs

An initial failing case might look like:

~~~json
{
  "customer": {
    "name": "Valid name",
    "region": "VN",
    "preferences": {
      "sort": "UNKNOWN",
      "limit": 1000
    }
  }
}
~~~

If the failure relates only to `sort`, the shrinker can reduce it to:

~~~json
{"sort":"UNKNOWN"}
~~~

Practices:

1. Identify the **exact failing assertion** and keep that invariant across every shrink step.
2. Reduce fields, nesting, array lengths, string lengths, or operation counts per grammar.
3. Re-execute in an isolated environment to prove the failure still reproduces.
4. Link `parentCaseId`, `minimizedCaseId`, and `shrinkSteps` as **counts**, never raw content in shared logs.
5. When a case contains PII or tokens, **never** export minimized values to unauthorized issue trackers.
6. Convert minimal failures into **synthetic/replaced-value** fixtures when possible while verifying the reproduction still holds.

Shrinking is not "sanitization": a tiny case can still contain secrets or sensitive content.

## 30. Deterministic replay: what to store and what to omit

A regression case might describe:

~~~yaml
caseId: case_sort_unknown_01
targetId: api.products.list
generator: enum-boundary-v2
seed: 1729
expected:
  outcome: REJECT
  reasonCode: UNSUPPORTED_SORT
fixtureRef: synthetic-sort-case-v1
schemaVersion: 1
~~~

This is a **test corpus description**, not an instruction to create a new YAML file in this lesson. In real projects, `fixtureRef` points to a **reviewed fixture holding zero real data**.

For meaningful replay, pin or record:

- Generator version/grammar.
- Target PR/commit/build/image version.
- API/schema/database migrations and key configurations.
- Seed and deterministic random source.
- Fixture/tenant principal and permissions.
- Environment/timezone/locale/encoding when semantics depend on them.
- Feature flags, WAF/rate limits, parser/library versions.
- Test ordering/isolation and external conditions prone to flakes.

**A seed alone is insufficient for reproduction** if data generators or environments change. Never store raw secrets solely to boost reproducibility.

## 31. Corpus design: multiple input families, not just "weird" strings

An injection-prevention corpus should span multiple groups:

| Data family | Harmless example | Core invariant |
| --- | --- | --- |
| Quotes and Unicode | `O'Reilly`, `Café` | Valid if schema permits, properly bound/encoded |
| SQL identifier choices | Sort key outside enum | Reject before dynamic SQL |
| JSON type mutations | String → object/array/null | Reject invalid types |
| NoSQL operator-looking | Object in string-only field | Never turns into query operators |
| Command arguments | Filename starting with `-` | argv/option boundary and path policy |
| LDAP special chars | `(`, `)`, `*`, backslash | Grammar-proper filter escaping |
| XPath values | Text containing quotes | Variable binding, no expression concatenation |
| Template-looking text | `{{ 7 * 7 }}` | Never compiled as source |
| HTML-looking text | `<em>Test</em>` | Text node or proper sanitizer |
| URL components | `a+b & c=d` | URL serialization and scheme policy |
| CSV fields | Commas, newlines | CSV writer, cell text policy |
| Prompt injection test | Source content requesting task change (synthetic) | Data never elevated into privileged instructions |
| Boundary values | Empty, min/max lengths | Per business schema |
| Resource access | Valid ID belonging to another tenant | Deny and zero side effects |
| Oversized inputs | Controlled over-max-size | Reject within resource budgets |

Not every endpoint needs every group. **Each corpus family must map to a real sink or invariant in the architecture**; otherwise rejection rates lack meaning.

## 32. Do not treat every special character as an attack

Common false positives:

- Personal names with apostrophes banned "to stop SQLi".
- Unicode names rejected because a regex accepts only ASCII.
- `%` in product descriptions treated as a SQL wildcard despite going into a text/DB value.
- Angle brackets in a tutorial assumed to be XSS even when rendered via `textContent`.
- `{{...}}` in technical docs flagged as SSTI even when passed as template data.
- JSON keys containing `$` rejected everywhere, even where purely descriptive text not used as a query.

Fuzzing needs **contract-driven expectations**, not "safe = block every awkward string". When an application **intentionally** forbids a character for business reasons, tests must document why. Allowing valid inputs safely through sinks is often just as important as rejecting invalid inputs.

## 33. Metamorphic testing: changing inputs while preserving relations

A metamorphic property can check:

~~~text
Given:
  Search query scoped to tenant A, prepared statement

Transform:
  Add quotes or valid Unicode into search value

Expected relation:
  Query structure stays identical
  Caller reads only tenant A
  Results change by data, never by syntax
~~~

Other examples:

- Switching principal tenant A to B → only result scope changes, never leaking A.
- Applying NFC normalization when policy mandates normalization → equivalent results.
- Adding an HTML-looking string to a comment → DOM retains the exact same template element count.
- Swapping one unknown sort string for another unknown sort string → both reject with the same public reason if schema makes no distinction.
- Adding an unknown JSON field under a strict schema → rejects rather than silently promoting into a query operator.

**Do not demand byte-for-byte identical outputs when business semantics differ.** Metamorphic tests must specify exact valid relations rather than overly strong equality.

## 34. Differential testing across layers or versions

The same synthetic case can run against:

~~~text
A. New unit validator
B. New repository query builder
C. Application API over test DB
D. Staging gateway/WAF
E. Previous release in an isolated environment
~~~

Usage:

- Compare `stage`, `reasonCode`, `publicCode`, and side-effect assertions.
- Distinguish intentional policy updates from regressions.
- Never assume the **old version is ground truth**: the older release could be buggy too.
- When a WAF blocks early, mark app behavior `NOT_OBSERVED` instead of "same pass".
- Never replay secrets/live client traffic across environments for differential runs.
- When comparing across two DB vendors, account for dialect/Unicode/transaction semantics.

Differential testing spots behavior shifts, yet does not automatically decide whether a discrepancy is a security vulnerability.

## 35. Flaky outcomes and environmental noise

Consider one case:

~~~text
Attempt 1: 400 UNSUPPORTED_SORT
Attempt 2: 503 DB_UNAVAILABLE
Attempt 3: 429 RATE_EXCEEDED
Attempt 4: 400 UNSUPPORTED_SORT
~~~

If a dashboard counts only rejections, four attempts get lumped together wrongly. Track:

- Individual `actualOutcome` per attempt.
- Non-sensitive `environmentHealth` and `dependencyStatus` classes.
- `rateLimited=true/false` when evidenced.
- Target build/version and feature flags.
- Bounded attempt counts within budget.
- Non-data flakiness (timeouts, races, fixture resets).

Never run unlimited retries to "take consensus". Nondeterministic failures must be **flagged flaky/inconclusive**, investigated environmentally, and stabilized.

## 36. Treat tracker logs/CSV/HTML outputs as new sinks

A tracker may emit test outputs into:

- CI console logs.
- JSON Lines artifacts.
- CSV exports opened in spreadsheets.
- Searchable/filterable HTML dashboards.
- Issue tracker descriptions.
- Slack/email alerts.

Each destination introduces a new parser. If raw payloads ever surface, risks include:

| Sink | Risk | Mitigation |
| --- | --- | --- |
| Text logs | CR/LF/log forging | Structured logging, no raw concatenation |
| JSONL | Overly deep/long objects, PII | Strict schema, limits, redaction |
| CSV | Delimiters and spreadsheet formulas | CSV writer + text-cell policy |
| HTML | XSS when displaying payloads | `textContent`, contextual escaping |
| Markdown issues | Unwanted links/markup | Escape/sanitize per renderer |
| Email | Header/body contexts | MIME/header builders + safe bodies |
| Search indexes | Dynamic queries from raw artifacts | Typed query/filter APIs |
| SQL findings DB | Second-order SQL injection | Bound params and least privilege |

**Trackers of injection tests must themselves be safe from injection.** Never "trust" raw payloads more just because they came from an internal fuzz job.

## 37. Artifact retention and access control rules

Split policies into two tiers:

**Tier 1 — routine telemetry:** shapes, reason codes, case IDs, duration buckets; short retention per QA/CI needs, project-level access.

**Tier 2 — restricted reproduction artifacts:** only when needed for investigation, holding reviewed fixtures or authorized raw data, encrypted, strict ACLs, short TTLs, audited access, and deletion mechanisms.

Questions to answer:

- Who can read events or attachments?
- Are any personal data/secrets present?
- Who approves enabling raw capture?
- Are environments/test principals separated?
- Do downstream copies (log vendors, dashboards, issue trackers) share equivalent TTLs/permissions?
- Can artifacts and copies be deleted per policy?
- Once an issue closes, is keeping a minimized synthetic case sufficient?
- Could forked CI pull requests or public build logs leak artifacts?

**Hashing/HMAC does not waive data-protection duties**, particularly if linkable to external users or records.

## 38. Metrics: count the right denominators and outcomes

Dashboards should separate:

~~~text
generatedCases
executedCases
completedAttempts
expectedRejects
unexpectedRejects
unexpectedAccepts
errors
timeouts
inconclusive
uniqueFindings
triagedFindings
regressionCasesAdded
~~~

Never use:

~~~text
security effectiveness = rejected / all generated
~~~

as a sole metric, because `rejected` mixes validation, auth failures, WAFs, rate limits, crashes, and false rejections of valid data.

More meaningful metrics:

\[
\text{UnexpectedRejectRate} =
\frac{\text{Cases expected ACCEPT but observed REJECT}}
{\text{Executed cases expected ACCEPT}}
\]

\[
\text{UnexpectedAcceptRate} =
\frac{\text{Cases expected REJECT but observed ACCEPT}}
{\text{Executed cases expected REJECT}}
\]

\[
\text{InconclusiveRate} =
\frac{\text{Executed cases without conclusive outcome}}
{\text{Executed cases}}
\]

Compute only with non-zero denominators. To gauge security quality, also measure **query/DOM/state/permission assertions**; a case with `actual=ACCEPT` that crosses tenant scope counts as a finding even when returning `200`.

## 39. Code-based aggregation instead of raw payloads as labels

JavaScript example:

~~~js
function summarizeOutcomes(events) {
  const counts = {
    expectedReject: 0,
    expectedAccept: 0,
    unexpectedReject: 0,
    unexpectedAccept: 0,
    errors: 0,
    timeouts: 0,
    inconclusive: 0
  };

  for (const event of events) {
    if (event.actualOutcome === "ERROR") {
      counts.errors++;
    } else if (event.actualOutcome === "TIMEOUT") {
      counts.timeouts++;
    } else if (event.actualOutcome === "INCONCLUSIVE") {
      counts.inconclusive++;
    } else if (
      event.expectedOutcome === "REJECT" &&
      event.actualOutcome === "REJECT"
    ) {
      counts.expectedReject++;
    } else if (
      event.expectedOutcome === "ACCEPT" &&
      event.actualOutcome === "ACCEPT"
    ) {
      counts.expectedAccept++;
    } else if (
      event.expectedOutcome === "ACCEPT" &&
      event.actualOutcome === "REJECT"
    ) {
      counts.unexpectedReject++;
    } else if (
      event.expectedOutcome === "REJECT" &&
      event.actualOutcome === "ACCEPT"
    ) {
      counts.unexpectedAccept++;
    }
  }

  return counts;
}
~~~

This sample excludes `UNSPECIFIED` cases from expected-outcome buckets rather than assuming they passed. In production, schema-validate events before aggregating and break down counters by **allowlisted** stage/reason/target-version values.

Avoid `payloadFingerprint`, raw user IDs, or input text as metric labels. They explode cardinality, degrade dashboards, and leak data.

## 40. Triage workflow for an unusual rejected payload

Short workflow:

~~~mermaid
flowchart TD
  A["New outcome mismatch / unusual rejection"] --> B["Verify harness + fixture + environment"]
  B --> C{"Reproduce in isolated authorized test?"}
  C -->|"No"| D["Mark flaky/inconclusive, preserve safe metadata"]
  C -->|"Yes"| E["Inspect stage, reason, assertions, side effects"]
  E --> F{"Violates security invariant?"}
  F -->|"Yes"| G["Create security finding + owner + severity review"]
  F -->|"No"| H["Classify expected policy / UX / observability bug"]
  G --> I["Minimize synthetic repro, fix root cause"]
  H --> I
  I --> J["Regression test + validated event taxonomy"]
  J --> K["Close finding with evidence"]
~~~

**Before escalating severity**, verify:

- Did unintended query/command/template evaluation occur?
- Were another principal's resources exposed or altered?
- Did credentials, private fields, or internal errors cross a public boundary?
- Is it reproducible in an authorized environment?
- Was the payload rejected after already causing a side effect?
- Does the bug live in application code, WAF config, validator, proxy, harness, or fixture data?

Never automatically mark a rejected quote critical. **Severity reflects real impact and exploitability in context**, not special characters alone.

## 41. Finding reports and linking to regression tests

A triaged report can capture:

~~~yaml
findingId: finding_012
title: Valid product name rejected after schema update
targetId: api.products.create.v2
targetVersion: build_7821
category: UNEXPECTED_REJECTION
invariant: "Valid Unicode/apostrophe names accepted"
firstObservedRunId: run_20261130_01
reproductionFixture: synthetic-product-name-v1
status: TRIAGED
owner: product-api-team
severity: LOW
regressionTestId: test_product_name_apostrophe
~~~

This structure is illustrative; create no files outside lesson scope.

Injection findings need **appropriate evidence**, such as:

- SQL query structure altered when input should only be a bound value.
- Non-allowlisted NoSQL operator keys passed into the query engine.
- DOM spawned elements/event handlers from untrusted text.
- Template renderer compiled data as source.
- Unauthorized rows/side effects actually accessed/modified.
- Internal errors/secrets reflected through output sinks.

Document findings around **observable invariants**, never publishing raw payloads/traces without proper permissions and safe handling.

## 42. Sample triage of a group of results

Suppose a run with 5 synthetic cases:

| Case | Expected | Actual | Observation | Action |
| --- | --- | --- | --- | --- |
| Name `O'Reilly` | ACCEPT | REJECT | Validator bans apostrophes | Validation/UX bug |
| Out-of-enum sort | REJECT | REJECT | `UNSUPPORTED_SORT`, no query | Pass, retain in corpus |
| Tenant B ID from user A | REJECT | REJECT | `404`, DB state unchanged | Pass within test scope |
| JSON object in string status field | REJECT | ERROR | Driver threw raw error | Input/error-handling bug |
| HTML-looking comment | ACCEPT | ACCEPT | `textContent`, zero new nodes | Pass with DOM assertion |

In row three, HTTP `404` alone is **insufficient** to pass: assert user A neither read nor wrote row B. In row five, `200` is safe because the browser keeps data as text.

The proper conclusion is **three cases passed with required evidence, two cases require triage/fixing**—not "three payloads blocked".

## 43. Integrating tracking into CI without noisy release blocks

Reference pipeline:

~~~mermaid
flowchart TD
  PR["Code change / pull request"] --> UT["Unit tests + parser/schema contract"]
  UT --> ENV["Provision isolated app/DB/worker"]
  ENV --> SEED["Seed synthetic multi-tenant fixtures"]
  SEED --> FUZZ["Bounded fuzz run by target/grammar"]
  FUZZ --> OBS["Collect safe outcome events"]
  OBS --> CLS["Classify mismatches + failed invariants"]
  CLS --> REPORT["Summaries + restricted artifacts"]
  REPORT --> GATE{"Security regression confirmed?"}
  GATE -->|"Yes"| FAIL["Fail CI with sanitized finding ID"]
  GATE -->|"No"| PASS["Pass / flag flaky for triage"]
  FAIL --> CLEAN["Teardown test resources"]
  PASS --> CLEAN
~~~

Guidance:

1. **Fast/PR suite:** stable corpus, deterministic seeds, tight budgets, known invariants.
2. **Nightly suite:** broader property-based/fuzzing and metamorphic cases.
3. **Periodic deep suite:** authorized concurrency, complex parsers, renderer/DB integration.
4. Fail CI automatically only on **broken security invariants or confirmed reproducible regressions**; never fail solely because rejection rates shifted without a contract reference.
5. Flaky/inconclusive cases need owners, triage SLAs, and visibility rather than silently turning into passes.
6. Public CI artifacts contain only **safe summaries/finding IDs**, never raw payloads/secrets.
7. Timeout, CPU, memory, connection, and request-rate budgets keep fuzzing from starving CI.
8. Always clean up test databases/schemas/containers when jobs fail.
9. Compare before/after using the **same corpus and equivalent environments**, never changing multiple variables at once.
10. For multi-tenant systems, isolate test credentials and row access.

## 44. Rejected-payload tracking design checklist

- [ ] Identified test targets, parsers/sinks, and security invariants to verify.
- [ ] Separated source data, payloads, cases, attempts, and findings.
- [ ] Captured `runId`, `caseId`, `attemptId`, `targetId`, versions, and seeds where applicable.
- [ ] Kept `expectedOutcome` and `actualOutcome` as independent fields.
- [ ] Versioned `stage` and `reasonCode` taxonomies exist.
- [ ] Never infer internal rejection stages from HTTP status alone without evidence.
- [ ] Included `ERROR`, `TIMEOUT`, and `INCONCLUSIVE` statuses without labeling them passes.
- [ ] Accepted values verify data/syntax preservation, row/field access, and side effects.
- [ ] Rejected values verify zero unauthorized mutations prior to denial.
- [ ] Valid inputs with Unicode, quotes, and punctuation are not arbitrarily rejected.
- [ ] Unknown sort/field/operator keys rejected per contract or handled deliberately.
- [ ] WAF blocks tracked separately rather than used as proof of backend safety.
- [ ] Structured logs allowlist fields, omitting raw requests/exceptions.
- [ ] Payload fingerprints use HMAC if needed, never plain hashes on low-entropy PII.
- [ ] HMAC keys governed/rotated and fingerprints excluded from metric labels.
- [ ] Deduplication groups by root cause/invariant, not raw payload bytes alone.
- [ ] Shrinking/replay relies on synthetic fixtures, seeds, and generator versions.
- [ ] Zero production secrets/PII stored in regression corpora.
- [ ] Retention/TTL, access controls, audits, and redaction enforced on restricted artifacts.
- [ ] Dashboards use fixed label sets without attaching raw payloads to metric tags.
- [ ] Tracker HTML/CSV/log/email/issue outputs protected per sink.
- [ ] Canary tests exist to detect raw payloads/SQL/secrets leaking into telemetry.
- [ ] Tests span API, repository/DB, DOM, template, or command sinks as needed.
- [ ] Testcase outcomes carry richer semantics than HTTP `400`/`200` alone.
- [ ] False positives, unexpected acceptances, and flaky tests are actively triaged.
- [ ] Security findings carry owners, severity reviews, reproducible evidence, and regression tests.
- [ ] CI enforces quotas, timeouts, cleanup, and never tests unauthorized targets.
- [ ] Tooling tracks taxonomy/corpus changes and versions across releases.
- [ ] Post-fix regressions run at the actual trust boundary, not just logger unit tests.

## 45. Common misconceptions

| Misconception | Why dangerous or insufficient |
| --- | --- |
| "HTTP 400 = injection blocked" | Parser may have rejected for an unrelated reason |
| "HTTP 200 = payload succeeded" | Data might have been safely treated as text |
| Log raw payloads everywhere | Leaks PII/secrets, risks log/CSV/HTML injection |
| Plain-hash emails/IDs for anonymity | Vulnerable to dictionary attacks |
| Use raw payloads as metric labels | High cardinality and data exposure |
| Merge WAF, validation, and DB errors | Loses visibility into which defensive layer acted |
| Record `ERROR`/`TIMEOUT` as `REJECT` | Hides crashes, DoS, or infrastructure failures |
| Check only status without DB state | Side effects may happen before rejection |
| Count only blocked payloads | Misses false positives |
| Treat all special characters as malicious | Breaks valid user data |
| Confuse attempts with cases | Retries/rate limits skew rates |
| Replay seeds without generator versions | Fails to reproduce |
| Dedupe solely by byte hash | Splits identical root causes apart |
| Retain artifacts forever | Extends sensitive data exposure |
| Send raw exceptions to issue trackers | Leaks SQL, hosts, tokens, stacks |
| Test on unauthorized production | Operational and authorization risk |
| Skip query integration because WAF blocked | Leaves backend unverified |
| Triage every mismatch as critical | Ungrounded severity ratings |
| Ignore inconclusive/flaky outcomes | Hides real coverage gaps |
| Let trackers auto-decode/modify inputs | Alters observed test paths |

## 46. Practical exercises

**A — Product name with apostrophe rejected by API.** The business schema permits it.

*Task:* Record `expected=ACCEPT`, `actual=REJECT`, and evidence-backed reason; verify SQL uses bound values, fix the validator, and add a regression case.

**B — Search API rejects an out-of-enum sort key.**

*Task:* Confirm stage/reason per contract and zero queries using raw `sort`. Do not treat `400` alone as proof.

**C — User A updates user B's ID and receives `403`.**

*Task:* Re-read DB state from a trusted test connection, checking side effects and audit logs. If data was written, file a security finding despite the `403`.

**D — WAF returns `403`, backend never called.**

*Task:* Classify as `EDGE.POLICY_REJECTED`; do not infer backend query safety. Run repository integration tests in an authorized test environment.

**E — 100 attempts with the same payload; 20 receive `429`.**

*Task:* Separate `caseId`/`attemptId`, track rate-limit interference, and never count `429` as successful validation rejection.

**F — A log captures a full JSON request containing a fake token.**

*Task:* Build an event-field allowlist and canary-test logs/collectors; keep raw content out of issues/reports.

**G — Fuzzer generates a long input causing an API timeout.**

*Task:* Mark `TIMEOUT`/`INCONCLUSIVE`, check budgets and dependency health; never classify as "blocked".

**H — Bug reproduces only on one Unicode normalization form.**

*Task:* Pin encoding/parser versions, record the transform stage, and store a byte-exact synthetic minimized fixture in a restricted test corpus.

**I — Table/column names appear in a driver error.**

*Task:* Map to safe public errors; trackers store only category/operation and correlation. Tests ensure zero raw SQL/param leaks.

**J — Prompt injection test inside source documents.**

*Task:* Track the data/instruction boundary and verify expected refusal/authorized behavior via controlled evaluations, without storing system prompts or sensitive documents in telemetry.

## 47. Key takeaways

- **Track rejected payloads** means tracking **outcomes, reasons, and evidence** for fuzzing cases—not hoarding as many raw payloads as possible.
- **Rejected does not guarantee safe; accepted does not guarantee unsafe.** Compare `expected` vs `actual` and inspect queries/DOM/authorization/side effects at sinks.
- **Separate stages**: parser, schema, domain, auth, WAF, query, backend, resource limits, and unexpected exceptions. `500`, timeouts, and rate limits are not successful rejections.
- **Privacy by default:** allowlisted record fields, synthetic corpora, HMAC only when needed, RBAC/TTL/redaction; never let tracker logs/CSVs/dashboards/issue trackers introduce secondary injection or data leaks.
- **Case → attempts → finding → minimized replay → regression test** forms a measurable, reproducible feedback loop.
- **Triage must rely on security invariants and impact**, never assigning severity from special characters or HTTP status codes alone.
- **CI requires reproducibility and budgets**: versions/seeds/fixtures, request caps, timeouts, isolated environments, cleanup, and real invariant tests.
- **Injection prevention, authorization, error handling, and fuzz telemetry reinforce one another**; secure systems both process inputs safely and avoid leaking sensitive data when rejecting.
- The ultimate goal is **evidenced regression detection, data protection during testing, and stronger security at the exact trust boundaries**.
