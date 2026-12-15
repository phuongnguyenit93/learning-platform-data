# Denylists and limits

## 1. What problem does a denylist solve?

A denylist is a set of values, patterns, or conditions that the system has explicitly determined must be rejected. When input matches an active entry, the system applies the prescribed action: reject the operation, quarantine the object, require additional checks, or emit an observability signal.

For example, a service might forbid project codes `ADMIN`, `ROOT`, `SYSTEM` because they are reserved for the system. An authentication mechanism might reject a revoked session identifier. An edge filter might detect a request pattern associated with a known type of abuse.

These examples share the identification of known items to block, yet differ in certainty and consequence. Reserved codes are a clear business policy. A pattern detecting suspicious behavior is often only a signal and may falsely block valid data. Security requirements design must reflect that difference.

In the Input Validation chapter, a denylist should be understood as a scoped tool. Not matching a denylist means only that the input has not matched the conditions currently checked; it does not prove the input is valid, the caller is authorized, or the operation will be safe at every point of use.

The goal of this lesson is to help learners choose the right role for denylists, describe their limitations, and turn those choices into implementable, measurable, and verifiable requirements.

## 2. Rejection model and permitted conclusions

### 2.1. A forbidden set does not define a valid set

Let `D` be the set of values forbidden by a policy. If only the check below is performed:

```text
x in D     -> reject per policy D
x not in D -> not yet rejected by policy D
```

then the second branch is insufficient to conclude `x` belongs to the application's valid domain. For a project code field, beyond not being on the reserved list, the value must also have the right type, length, structure, and business rules.

A combined contract can be expressed as:

```text
Passes value validation =
    correct type and structure
    AND belongs to supported input domain
    AND not in active forbidden set
    AND satisfies business relationships between fields
```

After that step, other responsibilities remain, such as authorization checks, rate limits, consistency during data writes, and safe handling at the point of use.

### 2.2. Policy depends on representation and context

A denylist entry does not exist independently of how comparison works. Specify whether it matches the full value or a substring, whether it is case-sensitive, whether Unicode normalization applies, and whether it depends on tenant or operation type.

For instance, the rule "forbid `ADMIN`" has at least four interpretations:

- Forbid the exact token `ADMIN`.
- Forbid that token case-insensitively.
- Forbid any string containing the substring `ADMIN`.
- Forbid a value after a specified normalization step.

These interpretations produce different blocked domains. Implementers must not be left to pick `contains()` or `toUpperCase()` on their own while the requirements document merely says "block sensitive words."

Context used to select policies must also be trustworthy. If per-tenant denylists exist, the tenant must come from server-side identity and configuration, not directly from an uncontrolled request attribute.

## 3. Appropriate roles for denylists

| Role | Decision source | Value of the mechanism | Limits to state explicitly |
| --- | --- | --- | --- |
| Reserved names or codes | Product policy | Prevents squatting on namespaces reserved for the system | Does not define full valid code syntax |
| Revoked identifiers | Session, key, or permission management systems | Blocks an object decided to be no longer valid | Requires accurate object identification, bounded propagation lag, and consistency |
| Verified abuse indicators | Investigation and response workflows | Reduces exposure to sources or objects known to be problematic | Indicators may expire or be shared with legitimate users |
| Suspicious request detection patterns | Edge detection rules | Assists in blocking or observing certain known behaviors | Can miss variants and cause false positives |
| Prohibited content fingerprints | Content classification workflows | Re-identifies the exact object per chosen algorithm | Modified content may no longer match; fingerprint scope must be clear |

A revoked session identifier list does not need to detect every attack type to be useful: its specific job is to recognize revoked sessions. However, that list is only meaningful after the system has verified credentials per protocol, identified the right issuer and subject, and applied relevant validity policies.

Similarly, a list of reserved codes is not an attack-detection heuristic. It is part of the namespace contract. When the requirement is narrowly scoped and the forbidden set is fully managed within that scope, exact matching is an explainable and verifiable implementation.

## 4. Why do broad denylists often miss things?

### 4.1. The representation space is larger than a pattern list

A string can pass through decoding, normalization, parsing, and concatenation layers before use. If the filter and execution component interpret the string differently, failing to match at the first layer does not guarantee the later layer sees the same value.

Common sources of divergence include:

- One layer is case-sensitive while a later layer is case-insensitive.
- One layer sees the encoded string while a later layer sees the decoded value.
- Components pick different values when query parameters or JSON keys repeat.
- One layer inspects a filename while a later layer resolves names or paths after another transformation.
- Layers use different Unicode rules or identifier comparison semantics.

The required fix here is not adding infinite variants to the list. Align the parser contract, the representation validated, and the representation used downstream, while keeping specialized controls at the point of use.

### 4.2. Substrings do not equal dangerous semantics

A word that looks like a query keyword can still be valid data inside prose. Conversely, a value without any forbidden keyword can still cause issues if the application uses it to construct command structure without control.

For SQL, the core requirement for data values is proper bind parameters. For structural parts that cannot take arbitrary values, such as sort column names, the application should map allowed choices to predefined expressions. Character or keyword denylists do not replace those responsibilities.

A person's name like `O'Connor` illustrates a familiar false positive: a single quote can be valid business data. Banning that character across all fields breaks functionality without proving all system queries are safe.

### 4.3. Known patterns do not cover undescribed risks

A set of detection rules reflects only the scope designed and configured. New input types, alternative entry paths, or library changes can produce behavior not yet covered by the list.

Therefore, do not write completion criteria like "if a request is not blocked by the WAF, it is considered safe data." Gateways and WAFs can be supporting layers, while the application must still define and enforce its own input contract.

### 4.4. Identical data can have different meanings by location

A string allowed in a description is not necessarily allowed as a filename. A syntactically valid hostname does not prove the connection target complies with network policy. A properly formatted ID does not prove permission to read the resource bearing that ID.

A shared denylist across all fields easily loses context. Requirements should specify the source, field, and point of use to which a rule applies, rather than routing all data through a "filter dangerous input" function without a concrete contract.

## 5. False positives, false negatives, and measuring limits

A false positive is valid data or an operation flagged and handled by a rule as a violation. A false negative is a case actually belonging to the target violation class that the rule fails to identify.

To measure both error types, you first need ground-truth labels or an evaluation process. The count of blocked requests in logs alone does not tell how many were blocked accurately.

Suppose a labeled evaluation set has 10,000 valid requests and 100 requests in the violation class under test. A rule blocks 80 violating requests while mistakenly blocking 50 valid requests:

| Outcome | Count |
| --- | ---: |
| Violating and blocked | 80 |
| Violating and not blocked | 20 |
| Valid and blocked | 50 |
| Valid and not blocked | 9,950 |

From this, the detection rate within the violating set is `80 / 100 = 80%`. The false-block rate within the valid set is `50 / 10,000 = 0.5%`. Among the 130 blocked requests, the proportion labeled as violations is only about `61.5%`.

These numbers describe only this evaluation set. They do not prove the rule will perform identically on production traffic, another attack type, or a different user distribution. A small false-block rate can still generate many functional failures when legitimate traffic is high.

Observability requirements should distinguish:

- Coverage against the defined behavior class.
- False-block rate on labeled datasets and relevant user groups.
- Processing cost, latency, and resource consumption.
- Number of cases where users must recover or contact support.
- Time to detect a faulty rule and time to disable it safely.

No single threshold suits every denylist. A namespace reservation policy can use well-defined example sets; a behavioral detection rule must evaluate both detection effectiveness and impact on legitimate users.

## 6. Specifying each rule to avoid arbitrary interpretation

A denylist entry may need more information than a plain text string:

```text
Rule ID: PROJECT-CODE-RESERVED-01
Purpose: reserve identifiers for system functions.
Scope: code field of the project creation operation.
Base domain: uppercase ASCII code, 3..32 characters, per published schema.
Forbidden set: ADMIN, ROOT, SYSTEM.
Matching mode: full match, case-sensitive.
Normalization: no trimming, no case folding, no additional decoding.
Action: reject project creation with code PROJECT_CODE_RESERVED.
Permitted effect: log rejection event per observability policy.
Prohibited effects: do not persist project, do not emit ProjectCreated event.
Owner: namespace policy management team.
Version: tied to the policy snapshot used at check time.
```

The base domain determines whether a value has the right project code shape. The denylist determines whether a well-formed code falls within the reserved portion of the namespace. The two rejection reasons should be surfaced distinctly so callers can correct data properly.

### 6.1. Exact match, prefix, glob, and regex are different contracts

| Match type | Semantics to define | Risk if mischosen |
| --- | --- | --- |
| Exact match | Entire value equals a declared entry | Using substring match blocks more broadly than policy |
| Prefix | Value starts with a prefix | Too broad a prefix can claim nearly the whole namespace |
| Glob | Wildcard pattern per published syntax | Syntax and escape character differences cause misinterpretation |
| Regex | Pattern per specified engine, flags, and match mode | Can cause false blocks or excessive processing cost |
| Match parsed identifier | Compare structured components or objects | Inconsistent parsing or normalization breaks policy |

Do not convert literal entries into regexes without a requirement. If an entry is a literal string, dots, parentheses, or other characters in it must be treated literally. Accepting regexes from a configuration-privileged source is a stronger capability and must be governed accordingly.

### 6.2. Block or observe only?

The action is part of the policy, not merely an engine technical setting. For a reserved value that is definitely invalid, rejection is a clear outcome. For a new pattern whose false-block rate is unknown, an observation mode can be rolled out per agreed process before enabling blocking.

Observation mode must not be reported as having prevented risk. Reports and dashboards must distinguish detection events, blocking decisions, and final request outcomes.

## 7. Example: project code with a base domain and reserved set

Suppose a service exposes a project creation API. Product requirements state:

1. `code` must be a JSON string.
2. Code length is 3 to 32 ASCII characters, starting with an uppercase letter `A..Z`.
3. Subsequent characters consist only of uppercase ASCII letters, ASCII digits, and `_`.
4. Do not auto-trim or change case.
5. Codes `ADMIN`, `ROOT`, `SYSTEM` are reserved.
6. Any other code only passes value validation; creating a project still requires authorization and per-tenant uniqueness checks.

Illustrative outcomes:

| Input | Result under code policy |
| --- | --- |
| `PAYMENTS_2026` | Passes value validation |
| `ADMIN` | Rejected due to reserved code |
| `ADMIN_TEAM` | Passes value validation if only exact match `ADMIN` is forbidden |
| `admin` | Rejected due to invalid character domain |
| ` ADMIN` | Rejected due to invalid character domain |
| `ＡＤＭＩＮ` | Rejected because not ASCII |
| `AB` | Rejected because below minimum length |
| `null` in JSON | Rejected due to missing valid value |

`ADMIN_TEAM` is a useful case for catching an implementation that accidentally uses `contains("ADMIN")`. If the product genuinely wants to reserve the entire prefix, the requirement must say so explicitly and the example set must be updated to match the new policy.

### 7.1. Requirements with identifiers

```text
SEC-CODE-01: Adapter rejects JSON types other than string, null, and duplicate code fields.
SEC-CODE-02: Backend checks character domain and length of code.
SEC-CODE-03: Backend rejects exact matches against reserved entries in the active snapshot.
SEC-CODE-04: A single evaluation uses exactly one immutable policy snapshot.
SEC-CODE-05: Rejected requests create no project or project-created events.
SEC-CODE-06: Passing the code policy must not be used as a substitute for authorization checks.
SEC-CODE-07: Per-tenant uniqueness is protected at the write operation with concurrency control.
SEC-CODE-08: Malformed configurations must not activate into a policy that accepts every code.
```

A snapshot is the consistent policy version used by a single evaluation. If the list is mutated mid-iteration or steps read different versions, it is hard to explain which rules governed a request's decision.

### 7.2. Java illustration

The following code illustrates only the value policy for `code`. The HTTP adapter is responsible for checking native JSON types, duplicate keys, request schema, and body size limits before calling this class. The application service is responsible for authorization and project creation.

```java
import java.util.Set;
import java.util.regex.Pattern;

public final class ProjectCodePolicy {
    private static final Pattern CODE_SYNTAX =
            Pattern.compile("[A-Z][A-Z0-9_]{2,31}");

    private final long version;
    private final Set<String> reservedCodes;

    public ProjectCodePolicy(long version, Set<String> reservedCodes) {
        if (version <= 0 || reservedCodes == null) {
            throw new IllegalArgumentException("INVALID_POLICY_CONFIG");
        }

        Set<String> snapshot = Set.copyOf(reservedCodes);
        for (String code : snapshot) {
            if (code.length() < 3
                    || code.length() > 32
                    || !CODE_SYNTAX.matcher(code).matches()) {
                throw new IllegalArgumentException("INVALID_RESERVED_CODE");
            }
        }

        this.version = version;
        this.reservedCodes = snapshot;
    }

    public Decision evaluate(String rawCode) {
        if (rawCode == null
                || rawCode.length() < 3
                || rawCode.length() > 32
                || !CODE_SYNTAX.matcher(rawCode).matches()) {
            return new Decision(false, "PROJECT_CODE_INVALID", version);
        }

        if (reservedCodes.contains(rawCode)) {
            return new Decision(false, "PROJECT_CODE_RESERVED", version);
        }

        return new Decision(true, "PROJECT_CODE_POLICY_ACCEPTED", version);
    }

    public record Decision(
            boolean accepted,
            String reasonCode,
            long policyVersion) {
    }
}
```

An illustrative snapshot is created with:

```java
ProjectCodePolicy policy = new ProjectCodePolicy(
        7L, Set.of("ADMIN", "ROOT", "SYSTEM"));

ProjectCodePolicy.Decision result = policy.evaluate("ADMIN_TEAM");
// accepted = true; policyVersion = 7
```

Key characteristics to note:

- The syntax pattern defines the base domain, while `Set.contains()` enforces the exact-match denylist.
- Length checks run before the regex; the pattern has bounded length and simple structure.
- Input is not auto-transformed; `admin` is not converted to `ADMIN`.
- The configuration collection is copied into an immutable set; null data or invalid entries fail snapshot construction.
- The decision carries the policy version so outcomes can be tied to the configuration used.
- Error codes do not contain raw input values and the evaluator performs no logging on its own.

At the configuration loading layer, build and validate the new snapshot before replacing the active snapshot. If construction fails, do not catch the error and replace it with `Set.of()` because that turns a configuration error into wiping the entire forbidden set.

An empty set may be a valid product state if explicitly allowed. What must be distinguished is "an approved policy with an empty forbidden set" versus "a data-loading error interpreted as an empty forbidden set." This illustrative class does not manage configuration sources, expiration windows, or approval workflows itself.

### 7.3. Time-of-use constraints

If the policy changes while a request is in flight, the system must define when the change takes effect. It can apply the snapshot selected at request start across the entire request; some business operations may also require re-checking right before a sensitive effect.

If a code was just added to the reserved set, decide whether existing projects with that code are kept as-is, restricted, or migrated. A denylist for creation operations does not implicitly authorize modifying or deleting existing data.

Code uniqueness is a separate requirement. Two concurrent requests can both pass a "code does not exist yet" check before writing. Appropriate uniqueness protection at the data or transaction layer is needed; adding a denylist does not solve this race condition.

## 8. Operating dynamic denylists

### 8.1. Entry lifecycle

For lists that change based on events or investigations, each entry needs sufficient provenance and scope for operations. Fields may include rule ID, object type, applicable scope, reason, start time, expiration time, owner, and policy version.

Not every list needs the same expiration window. Reserved namespace codes can persist long-term. A network address flagged for abuse may change owners or serve multiple users, thus requiring an appropriate review workflow.

For expirations, specify how timestamps and clock skew are handled. Physical deletion of an expired entry can be a background task, but request decisions must obey the validity contract regardless of whether the cleanup job has run yet.

### 8.2. Propagation lag and caching

When multiple instances serve requests, a denylist update does not automatically appear on all instances simultaneously. Requirements must define acceptable lag, how stale caches are detected, and behavior when thresholds are exceeded.

For example, the requirement "revoked sessions must not continue to be used" lacks a time bound and measurement method. Describe the maximum duration from the revocation decision until relevant authentication paths must reject it, assumed operating conditions, and handling when the system cannot verify status.

Threshold values depend on risk and architecture. Caching reduces query latency yet can extend the window during which a new entry is not yet enforced; requirements must record that trade-off rather than simply saying "cached."

### 8.3. Behavior when the policy source fails

There is no single failure mode right for every denylist. Evaluate the role of the policy and remaining controls:

| Policy | Questions to answer when the source fails |
| --- | --- |
| Sensitive credential revocation | May operations proceed when revocation status cannot be verified? If not, where do we reject? |
| Reserved namespaces | Is a verified stale snapshot allowed, and for how long? |
| Supplementary detection signals | Should losing the signal block the whole service, or continue with baseline controls and alerts? |
| Prohibited integration targets | Which policy actually defines allowed destinations and controls connections when prohibition data fails to load? |

If a denylist is a mandatory precondition before a sensitive operation, failing to load it must not silently become "no forbidden entries." If an engine provides only observability signals, losing that engine should also not be described as losing the entire authentication or validation mechanism.

Documentation must lock down concrete behavior, stale snapshot limits, alerts, and recovery ownership. These choices must be linked to business safety and availability goals.

## 9. Resource limits of the filtering mechanism itself

Denylists also consume resources and can become a source of failure if unbounded. A very long request, a large number of fields, or a configuration with too many patterns can all increase check cost.

With regexes, specify the engine and usage. Certain constructs can cause costly backtracking on adversely chosen inputs. Do not assume every matching function runs in linear time or can be safely interrupted solely by a timeout at the caller layer.

Resource requirements can include:

- Cap request bytes before reading or parsing excessive data.
- Cap field length and element count before scanning lists.
- Cap number and size of active policy entries.
- Do not recompile all regexes on every request.
- Evaluate pattern cost before activation and measure latency on representative datasets.
- Provide isolation or choose an appropriate engine if complex rules configured by another party are allowed.

Do not replace exact-match entries with regexes just to standardize on one engine. A set of literal values can be stored and compared directly, keeping the contract clearer and reducing unnecessary complexity.

## 10. Required testing evidence

This section describes criteria to verify requirements; it does not substitute for implementing and executing the project's test suite.

### 10.1. Matching semantics tests

For the project code policy, test every forbidden code, a valid non-forbidden code, a value containing a forbidden code without equaling it, and length boundaries. Case variations, whitespace, non-ASCII Unicode, missing fields, and wrong JSON types must have clear expected outcomes.

Do not merely check "the system rejected it." Distinguish rejections due to invalid base domain, belonging to the reserved set, lacking permission, or resource already existing. That proves requirements are enforced at the right responsibilities.

### 10.2. Policy lifecycle tests

| Scenario | Evidence to collect |
| --- | --- |
| Valid new snapshot activated | Requests use the new version per rollout contract |
| Configuration with malformed entry | New snapshot is not activated; fallback behavior matches specification |
| Configuration source unavailable | System uses stale snapshot or rejects per agreed policy |
| Snapshot past allowed age | No longer used past defined limit |
| Expired entry | Decision is accurate on both sides of the effective boundary |
| Multiple instances updating at different times | Propagation lag stays within required bounds |
| Requests arriving via consumer or batch | Corresponding policy is still enforced at that entry path |
| Policy change mid-processing | Uses the specified snapshot and check timing |

If a list is scoped by tenant or issuer, include cases with the same value under different scopes to prove there is no false blocking or bypass due to missing identifying components.

### 10.3. Side-effect and observability tests

Rejected requests must produce no out-of-contract business side effects. For the project creation API, evidence includes no new project record and no project-created event. A rejection event may be logged if permitted and compliant with data policy.

Logs should include rule ID, policy version, decision outcome, and correlation ID where appropriate. Do not log raw credentials, sensitive data, or unbounded input. Logged fields must be structured and bounded so caller data cannot corrupt log formatting.

For heuristic detection rules, add evaluation sets of valid and violating traffic, analyzing false positives, false negatives, and effectiveness across input path groups. Rule match count alone is an operational metric, not complete evidence of security effectiveness.

## 11. Misleading requirements and clearer phrasing

| Unclear phrasing | Verifiable specification direction |
| --- | --- |
| "Block all dangerous characters" | Specify each field's type, value domain, and point of use; define corresponding safety controls |
| "Ban the word ADMIN" | Specify exact match, prefix, or other match mode, plus case and Unicode policy |
| "Data without forbidden keywords is safe" | State that denylist decides only defined violations; retain validation and point-of-use controls |
| "Revocation takes effect immediately" | Lock down effective start time, propagation bounds, and behavior when status cannot be verified |
| "If the list fails, use an empty list" | Separate a valid empty policy from load failures and specify failure mode by risk |
| "WAF is responsible for validation" | Specify what the WAF detects; backend still enforces schema and business rules |
| "All updates apply to legacy data" | Define scope across creation, reading, editing, and handling existing data |

During requirements review, ask "what does this rule prove?" and "what remains uncontrolled?" If the answer is only that some familiar strings were blocked, do not elevate that conclusion into a guarantee against all attacks on a data type.

## 12. Choosing the denylist's role in overall design

An evidence-defensible design starts from the business's valid data domain, then adds clearly justified exceptions to forbid. When known abuse detection is needed, place detection rules at the right layer and record confidence, action, and impact evaluation methods.

For each denylist, documentation should specify the forbidden target, identification method, scope, policy source, lifecycle, failure mode, and remaining controls. Those factors distinguish a concrete rejection policy from an overly broad security promise.

A denylist is valuable when the system knows precisely what to reject and enforces it within that exact scope. Its limits must appear in the requirements: values not yet forbidden still must pass the input contract, authorization checks, and safe data usage mechanisms before producing business effects.
