# Stable error codes — Specifying error codes as a security contract

## 1. Objectives and scope

A stable error code is a public identifier with defined semantics, managed over time, that consumers can rely on to take appropriate action. Stability is not just keeping a string unchanged. If the string stays the same while its trigger conditions, disclosure level, or handling guidance silently change, the contract has still changed.

In the **Error handling** chapter of the `SECURITY_SECURITY_DESIGN_SECURITY_REQUIREMENTS` module, this lesson translates information security objectives and threat models into concrete, measurable, and verifiable error-code requirements. It focuses on:

- Distinguishing public codes, internal cause codes, protocol statuses, and correlation IDs.
- Specifying semantics, scope, and client behaviors that consumers can depend on.
- Avoiding using error codes to leak accounts, tenants, permission configurations, or data.
- Managing catalogs, compatibility, versioning, and deprecation/retirement.
- Linking requirements to architecture, logging, retries, and testing.

The code names, structures, and durations in this lesson are examples for a hypothetical system. They are not a mandatory standard catalog for all services.

## 2. End-to-end scenario and risks

A learning platform serves multiple organizations, each of which is a `tenant`. The API allows authorized users to create progress exports, check status, and download results. Consumers include a web interface, customer applications, and operational tools.

Initially, the API used developer-chosen strings:

```text
EXPORT_ERROR
ExportNotFoundException
REPORT_ERROR_12
Report not found
```

After a refactor, exception names changed. The UI stopped displaying the right instructions. An integration tool treated every unknown error as retryable, spawning excessive export jobs. On another endpoint, the code `REPORT_OF_OTHER_TENANT` confirmed the existence of out-of-scope data.

This is a security and contract problem, not merely a naming convention.

| Risk ID | Scenario | Consequence |
| --- | --- | --- |
| R-01 | Public codes depend on exception names or storage structures | Refactoring alters consumer behavior |
| R-02 | Codes distinguish nonexistent resources from unauthorized resources | Enumeration of accounts, reports, or tenants |
| R-03 | Code stays unchanged while meaning or retry conditions change | Incorrect retries, duplicated side effects |
| R-04 | Reusing a retired code for a new meaning | Old clients execute actions no longer appropriate |
| R-05 | Messages, locales, or HTTP statuses used in place of codes | Behavior shifts across translations or intermediaries |
| R-06 | Internal details embedded in codes or metadata | Disclosure of permission configs, secrets, and data |
| R-07 | Logging fails to link public codes to internal causes | Misdiagnosis or pressure to expose sensitive details to callers |
| R-08 | Unknown codes cause clients to allow by default or retry infinitely | Privilege expansion or resource exhaustion |

Requirements must address both server behavior and how clients consume the contract. A tidy catalog that is not enforced at the API boundary does not stop arbitrary codes from leaking out.

## 3. Distinguishing four types of identifiers

| Component | Question answered | Example | Property |
| --- | --- | --- | --- |
| Public error code | What failure category may the caller know? | `REPORT.NOT_AVAILABLE` | Stable within contract scope |
| Internal cause code | What cause did the component observe? | `TENANT_SCOPE_MISMATCH` | Restricted to channels with appropriate permissions |
| Protocol status | At which communication layer did the request fail? | HTTP 404 | Must remain consistent with endpoint contract |
| Correlation ID | Which execution instance needs lookup? | `req_c84e17` | Unique per execution; grants no privileges |

One public code can group multiple internal causes. For instance, `REPORT.NOT_AVAILABLE` is used for both "export does not exist" and "caller is not permitted to know whether that export exists."

Conversely, HTTP 409 can pair with multiple distinct business codes if the contract defines different conflict types requiring different actions. HTTP status does not replace the entire code catalog.

A correlation ID is neither an error code nor a secret key. Holding a `requestId` does not permit a user to read logs or view another user's resources.

### 3.1. Do not turn internal causes into contracts

Non-compliant example:

```json
{
  "code": "POSTGRES_EXPORT_ROW_TENANT_42_NOT_MATCHED",
  "message": "ExportRepository.findById failed",
  "requestId": "req_c84e17"
}
```

This code is tied to technology, tenant data, and query structure. Changing the storage engine or fixing tenant isolation could change the code even though what callers are permitted to know has not changed.

The design should separate the mapping layer:

```text
Controlled cause -> disclosure policy -> public code -> response
                 -> authorized internal event
```

The server must never accept an error code sent by a client and treat it as authoritative. Public codes are outputs of processing and policy, not authorization directives.

## 4. Along which dimensions must "stability" be defined?

### 4.1. Parts of the contract

| Dimension | What must be specified | Risky change example |
| --- | --- | --- |
| Identifier | String and uniqueness scope | Changing uppercase to lowercase |
| Semantics | Failure category represented by the code | Changing from input error to dependency error |
| Trigger conditions | When the code is emitted | Using a "not started" error for an operation that may have committed |
| Disclosure | Information callers can infer | Splitting a code in a way that reveals cross-tenant exports |
| Client action | Stop, fix data, re-authenticate, reconcile, or conditional retry | Switching from stop to retrying side effects |
| Protocol binding | Status and envelope per endpoint and version | Changing 403 to 200 so clients treat it as success |
| Structured details | Fields, types, sensitivity, and optionality | Making a new field mandatory that old clients ignore |

Display messages can be improved or translated without changing the code if meaning stays intact. Clients must rely on `code` and specified machine-readable fields, never parse strings out of `message`.

### 4.2. Commitment boundaries

Example commitment for `REPORT.NOT_AVAILABLE`:

> For report-lookup or download endpoints in the Report API v1 contract, the caller cannot be provided the requested export. The code does not confirm whether the export exists. The client stops the current request; it does not switch tenants or probe other IDs automatically.

The commitment does not state that the resource was deleted, does not claim the error is permanent, and does not reveal the specific internal cause.

"Stability" also does not mean preserving a vulnerable behavior. When an information leak is discovered, fix the policy and deploy the security change. The team must analyze impact, update contracts, and test; never preserve a vulnerability just because clients previously relied on information that should not have been public.

## 5. Designing a catalog with owners

### 5.1. Illustrative naming rules

The example catalog uses:

- Two segments `NAMESPACE.REASON`, using only ASCII uppercase letters, digits, and underscores in each segment.
- Total code length from 3 to 64 characters.
- Namespaces reflect public capabilities or domains, never hostnames, libraries, database tables, or class names.
- Each code has exactly one definition within the contract scope.
- Retired codes are reserved permanently and never reused with a different meaning.

You do not need a separate public code for every exception. Split codes only when callers are allowed to know the difference and have distinct valid actions based on that difference.

### 5.2. Catalog record

The example record below is design data, not a permission configuration:

```yaml
code: REPORT.NOT_AVAILABLE
meaning: The caller cannot be provided the requested export.
scope: Report API v1
audience: report-api-client
conditions:
  - Export does not exist
  - Policy prohibits disclosing the export to the caller
disclosurePolicy: HIDE_REPORT_EXISTENCE_V1
clientAction: STOP_CURRENT_REQUEST
httpBindings:
  - operation: getReport
    status: 404
  - operation: downloadReport
    status: 404
detailsSchema: NONE
owner: report-api-team
introducedIn: v1
lifecycle: ACTIVE
reusePolicy: RESERVED_AFTER_RETIREMENT
```

Catalogs should document valid examples, prohibited examples, related security requirements, and key consumers. Team names are illustrative; real deployments need concrete accountable owners.

Separate public definitions from internal operational documentation. Do not automatically publish the entire internal-cause mapping table into customer-facing documentation.

### 5.3. A sufficient core set of codes

| Code | Public meaning | Action callers may rely on |
| --- | --- | --- |
| `REQUEST.INVALID` | Request data fails contract | Fix data per permitted details |
| `AUTH.AUTHENTICATION_REQUIRED` | No valid authentication state to proceed | Perform a supported authentication flow |
| `ACCESS.DENIED` | Operation denied where disclosing the permission decision is allowed | Stop; do not escalate scope |
| `REPORT.NOT_AVAILABLE` | Export cannot be provided; existence unconfirmed | Stop current request |
| `REPORT.STATE_CONFLICT` | State prohibits the current operation | Re-read state under current permissions and decide |
| `COMMON.RATE_LIMITED` | Request throttled per contract | Wait per effective guidance and retry budget |
| `COMMON.TEMPORARILY_UNAVAILABLE` | Required capability currently unavailable | Follow operation rules; do not infer absence of side effects |
| `COMMON.INTERNAL_ERROR` | Unexpected error whose details cannot be disclosed | Show safe error, keep correlation ID; do not retry infinitely |

`ACCESS.DENIED` must not be used on endpoints committed to hiding existence if that distinction leaks resources. Re-authentication flows must likewise avoid infinite loops when the identity system itself is failing.

## 6. Envelope, translations, and error details

### 6.1. Response example

```json
{
  "error": {
    "code": "REQUEST.INVALID",
    "message": "Invalid report date range.",
    "requestId": "req_c84e17",
    "details": {
      "fields": [
        {
          "name": "dateRange",
          "code": "INVALID_RANGE"
        }
      ]
    }
  }
}
```

The primary code describes the failure category. Detail codes like `INVALID_RANGE` are also part of the contract if clients depend on them; define and manage changes to them similarly. Never let `details` become an arbitrary dumping ground for leftover data.

The example requirement caps errors at **10 field errors** and **2 KiB for the entire error body**. Field names and detail codes come from allowlists; never reflect sensitive caller-supplied values. When limits are exceeded, return a schema-valid summary rather than raw-truncating JSON strings.

### 6.2. Translations change only the presentation layer

The same situation may return:

```text
code: REQUEST.INVALID
message (vi): Dữ liệu yêu cầu không hợp lệ.
message (en): The request data is invalid.
```

The code stays identical when only language changes. Messages must never sneak in internal details in a less-reviewed translation.

Clients must not compare `message == "The request data is invalid."` to branch logic. Punctuation or phrasing in messages may change while code semantics remain constant.

### 6.3. No data leakage through codes or metadata

Prohibit dynamic-data codes such as:

```text
USER_nguyen@example.com_NOT_FOUND
REPORT_TENANT_928_DENIED
SQL_STATE_..._TOKEN_...
```

Request identifiers, wait durations, or field errors belong in typed fields with dedicated policies when needed. Never embed data inside code names to avoid declaring a schema.

A syntactically "optional" new field can still breach privacy boundaries. Adding `actualTenant`, `requiredRole`, or table names can expose what the public code intentionally hides.

## 7. Mapping errors at the trust boundary

### 7.1. Authoritative mapping point

A shared library can provide the catalog and schema, but disclosure policies require endpoint context and caller identity. Never apply a context-free mapping everywhere.

Example:

```text
mapFailure(internalReason, endpointPolicy, callerContext):
    if endpointPolicy.hidesReportExistence
       and internalReason in {REPORT_ABSENT, TENANT_SCOPE_MISMATCH, REPORT_READ_DENIED}:
        return REPORT.NOT_AVAILABLE

    if internalReason is KNOWN_PUBLIC_VALIDATION_FAILURE:
        return REQUEST.INVALID with allowlisted details

    if internalReason is APPROVED_PUBLIC_FAILURE:
        return codeFromCatalog

    return COMMON.INTERNAL_ERROR with no internal details
```

The pseudocode expresses policy, not authorization replacement. When authorization fails to return a valid decision, the protected operation must be blocked per requirement; code selection only decides what information is returned.

### 7.2. External dependencies do not dictate the public contract

A provider may return `VENDOR_ACCOUNT_771_BLOCKED` or a stack trace. The API does not forward that raw code and payload to clients. The adapter classifies results within known bounds and maps to the system's catalog.

If the provider's error falls into an unknown category, emit a generic error and uphold non-escalation rules. Do not treat every unknown code as a transient retryable error by default.

Gateways, parsers, middleware, and workers can also generate errors outside controllers. Specify which channels use the public envelope, which use internal event schemas, and how they correlate.

### 7.3. Endpoint and version are part of context

One code can be reused across multiple endpoints if it preserves the same public meaning. HTTP bindings and operation-specific actions must be documented. Do not assume encountering the same code always permits the same retry strategy, regardless of whether the operation is read or write.

Consistency across endpoints does not require disclosing the same level of detail. Where different disclosure levels are needed, specify the policy clearly and prevent callers from inferring unauthorized facts by comparing call paths.

## 8. Error codes, retries, and execution outcomes are separate concepts

### 8.1. An error code does not prove absence of side effects

Suppose the export-creation API committed a job but lost the connection before returning a response. The call may finish with a timeout or `COMMON.TEMPORARILY_UNAVAILABLE`. Clients must not infer the job does not exist.

Separate:

| Information | Example | Role |
| --- | --- | --- |
| Public failure type | `COMMON.TEMPORARILY_UNAVAILABLE` | Describes the permitted failure class |
| Business state | `QUEUED`, `RUNNING`, `COMPLETED` | Supplied by the authoritative job-state source |
| Execution certainty | Not started, confirmed, unknown | Guides reconciliation and anti-duplication controls |
| Resubmission policy | Same idempotency key within permitted window | Limits duplicate side effects |

Do not put `RUNNING` in the error catalog just because an operation has not finished. Normal processing states need their own model.

If certainty levels or retry hints are exposed in the envelope, those fields also need schemas, semantics, and disclosure policies. Never add a boolean `retryable: true` while ignoring operation type, idempotency, and execution state.

### 8.2. Conditions for retrying write operations

The export-creation API example uses an idempotency key scoped by caller identity, tenant, and operation type:

- Same key and same payload within the supported window do not create a second logical job.
- Same key with a different payload returns a conflict per contract.
- Returning the existing job ID or result still verifies current permissions.
- When outcome is unknown, clients reconcile or resend with the same key per contract; never swap keys to bypass conflicts.
- Permission denials must never turn into a retry loop waiting to be allowed.

The code catalog must link to each operation's retry contract. It does not replace idempotency, transaction, or reconciliation requirements.

## 9. Clients must handle unknown codes safely

### 9.1. Never assume the catalog will not grow

A new code may appear before a client updates. Responses can also come from proxies and break the expected schema. Clients need two distinct branches: unknown codes in a valid envelope, and responses unreadable under the contract.

Pseudocode:

```text
handleFailure(response):
    parsed = parseErrorWithinSizeAndSchemaLimits(response)

    if parsed is invalid:
        showGenericFailure()
        stopAutomaticSideEffectRetry()
        keepApprovedSupportReferenceIfAvailable()
        return

    switch parsed.error.code:
        case REQUEST.INVALID:
            showAllowlistedValidationDetails()
        case AUTH.AUTHENTICATION_REQUIRED:
            offerSupportedAuthenticationFlowWithoutLoop()
        case REPORT.NOT_AVAILABLE:
            showUnavailableMessage()
        case REPORT.STATE_CONFLICT:
            offerAuthorizedStateRefresh()
        default:
            showGenericFailure()
            stopAutomaticSideEffectRetry()
            keepApprovedSupportReference()
```

This is contract-level logic; rate limits or transient errors must follow endpoint rules where supported. The default branch never turns an error into success, grants privileges, or auto-retries infinitely.

Server messages still require safe rendering. Never render arbitrary HTML or execute returned data simply because the envelope has a valid code.

### 9.2. Compatibility with added codes is not automatic

Adding a code can often be deployed without changing versions if clients commit to handling unknown values and disclosure does not increase. However, clients using closed enums, strict decoders, or switches without defaults can crash.

Therefore, concluding "adding a code is non-breaking" requires evidence from contracts and consumer tests. Without compatibility mechanisms, adjust the rollout plan or API version.

In the example, **Report API v1 requires consumers to implement safe fallbacks for unknown codes from day one**. The public code set is extensible; the envelope schema defines mandatory parts and how unknown optional fields are handled.

## 10. Lifecycle and version management

### 10.1. States of a code

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> ACTIVE: Approve meaning and policy
    ACTIVE --> DEPRECATED: Retirement plan established
    DEPRECATED --> RETIRED_RESERVED: End-of-support criteria met
    RETIRED_RESERVED --> [*]
```

- **DRAFT:** not yet emitted externally.
- **ACTIVE:** used within its published scope.
- **DEPRECATED:** old meaning must still be maintained during transition.
- **RETIRED_RESERVED:** no longer emitted in the defined scope, but the identifier is permanently reserved and never reused for a new meaning.

Consumers may still encounter old codes in historical records or un-upgraded environments. Stopping new emissions does not justify deleting all ability to read old data.

### 10.2. Evaluating types of changes

| Change | Assessment | Handling |
| --- | --- | --- |
| Fix typo in message, keeping meaning and disclosure | Usually compatible | Test translations and verify clients do not parse messages |
| Rename internal exception while keeping public mapping | Compatible if mapping holds | Regression test mapper and consumers |
| Add a code with committed safe fallback | Potentially compatible | Test old clients; review disclosure and actions |
| Rename a public code | Contract change | Keep old code or release version per roadmap |
| Keep code but change action from stop to retry | Semantic change | Design new code or version with clear transition |
| Split generic code into two revealing existence | Disclosure policy change | Assess risk; may be disallowed even if clients parse it |
| Merge codes losing necessary remediation guidance | Can break consumer behavior | Assess use cases, not just schema checks |
| Add optional field containing real tenant | Can increase disclosure | Check permissions and data policy before adding |
| Change HTTP binding so clients take success path | Major protocol change | Test full contract; choose appropriate migration path |
| Reuse retired code for a different meaning | Disallowed in the example | Create a new identifier |

Stability applies to both producers and consumers. Documentation alone cannot fix an actual client branching on prefixes or messages.

### 10.3. Transitioning without emitting two conflicting meanings at once

Suppose an old code `EXPORT.ERROR` bundles multiple errors and you want a clearer catalog. You can retain the old mapping for the v1 contract while using new codes in a new contract version. Each contract must identify one authoritative primary code per error.

If aliases exist, aliases link only identifiers with **genuinely identical meaning and disclosure policy**. Never alias a "not executed" error to one that may have committed. Never put two primary codes with different meanings in one response for the client to pick from.

Contract version info must not let clients bypass permissions. Requesting an older version is no reason to keep disclosing information identified as a vulnerability.

### 10.4. Conditions for ending support

Plans must state consumer scope, commitment dates, agreed communication channels, and upgrade evidence. Do not use "saw no traffic yesterday" as proof that no old clients remain.

Catalog history must retain definitions, bindings, and effective dates to interpret historical events. Never retroactively edit descriptions so past errors get reinterpreted with a different meaning.

## 11. Implementation architecture and logging

### 11.1. The catalog lives beyond documentation

An architecture may use:

```mermaid
flowchart LR
    A[Code and schema spec] --> B[Catalog validation]
    B --> C[Server-side mapper]
    B --> D[Docs and client constants]
    C --> E[Public envelope]
    C --> F[Minimal internal event]
    E --> G[Consumers and safe fallbacks]
    F --> H[Authorized diagnostic store]
```

Artifacts may be generated from a single source or verified automatically. The key requirement is tracing deployed codes back to approved definitions; no specific code-generation tool is mandated.

Do not force clients and servers to always upgrade simultaneously. Shared libraries reduce typos but do not replace cross-version compatibility handling.

### 11.2. Linking public and internal via correlation IDs

Internal event example:

```json
{
  "eventType": "PUBLIC_ERROR_MAPPED",
  "requestId": "req_c84e17",
  "publicCode": "REPORT.NOT_AVAILABLE",
  "internalReason": "TENANT_SCOPE_MISMATCH",
  "contractVersion": "report-v1",
  "operation": "getReport",
  "outcome": "DENIED"
}
```

The event omits tokens, full bodies, or export contents. `internalReason` comes from a controlled set and appears only in channels with appropriate permissions. Do not let callers look up events by `requestId` while bypassing authentication, tenant, and support permissions.

For unknown errors, log an internal category like `UNCLASSIFIED` alongside a protected diagnostic reference. Never use exception names or free-form messages as public codes or metric labels.

### 11.3. Observing drift and recovering the catalog

Metrics keyed by `publicCode` are useful when the value set is controlled. Out-of-catalog codes must go to a finite tracking bucket and trigger alerts, avoiding spawning new metric series from arbitrary data.

Teams must detect both invalid codes and wrong mappings: every code could be valid while an authorization timeout gets mapped to `REPORT.NOT_AVAILABLE`, masking an operational outage. Internal logs must preserve accurate allowed classifications even when causes are grouped externally.

During software rollbacks, restore mapper configs compatible with the running version. Catalog history and retired-code reservations must not be erased on rollback. Replaying old events must interpret them under the contract version active when created.

## 12. Verifiable security requirements suite

The following requirements apply to the example's Report API v1. "Approved" means having a definition, owner, and policy established before emitting the code externally.

| Requirement ID | Requirement and measurable criteria | Risk | Enforcement point, owner |
| --- | --- | --- | --- |
| EC-01 | Every code emitted in error envelopes has exactly one catalog record; zero out-of-catalog codes in tested flows | R-01, R-06 | Catalog and mapper; API team |
| EC-02 | ASCII codes formatted `NAMESPACE.REASON`, 3–64 chars, containing no dynamic data; rules verified at contract validation | R-01, R-06 | Catalog validator; platform team |
| EC-03 | Internal refactoring, language changes, or message edits do not change code, meaning, binding, or committed action for the same scenario | R-01, R-05 | Mapper and contract tests; API and UI teams |
| EC-04 | `getReport` and `downloadReport` collapse absent and out-of-scope resources into `REPORT.NOT_AVAILABLE`; no cause leaks via details, headers, or related endpoints | R-02, R-06 | API boundary, lookup policy; authorization team |
| EC-05 | Never reuse `RETIRED_RESERVED` codes or alter old codes' meaning in the same contract; all changes carry impact classification | R-03, R-04 | Catalog history, change review; contract owner |
| EC-06 | v1 consumers have fallbacks for unknown codes and malformed envelopes: never treat as success, grant privileges, or retry side effects infinitely | R-08 | Official clients and compatibility suite; consumer teams |
| EC-07 | Every code defines client action and per-operation binding; error codes never substitute for execution certainty or idempotency conditions | R-03, R-08 | Operation specs, client retry logic; jobs team |
| EC-08 | Return details only per approved schema; max 10 field errors, max 2 KiB error body; never reflect tokens, sensitive inputs, or internal causes | R-05, R-06 | Error serializer; API team |
| EC-09 | Every error mapping at the app boundary emits a minimal event linking `publicCode`, `requestId`, contract version, and cause category; logs contain no secrets | R-07 | Logger and lookup permissions; operations team |
| EC-10 | Vendor codes or unclassified exceptions never pass through verbatim; emit public fallback and preserve authorization controls | R-01, R-06, R-08 | Adapters, gateway, handlers; integration team |
| EC-11 | Code-addition changes are considered compatible only when old consumer tests and disclosure policy checks pass; never infer from schema parseability alone | R-02, R-03, R-08 | Version testing; contract owner |
| EC-12 | Recovery or rollback preserves old code definitions, reserved codes, and matching mappings; historical events are interpreted per original version | R-04, R-07 | Version store and runbook; operations team |

EC-01 does not rest solely on test-run counts. Implementation evidence also requires fallback paths, restrictions on where codes are constructed, and release controls. EC-04 requires testing response attributes and related access paths; matching code strings alone is insufficient.

EC-09 describes operational evidence and does not imply every validation error requires mandatory transaction auditing. If a sensitive action needs durable audit before execution or publication, write separate requirements for write timing and audit-store failure handling.

## 13. Test matrix and acceptance evidence

| Case | Action | Expected result | Requirement |
| --- | --- | --- | --- |
| AT-01 | Scan catalog for duplicates, bad formats, and unowned codes | Zero errors; retired codes remain reserved | EC-01, EC-02, EC-05 |
| AT-02 | Rename internal exceptions or adapters while keeping business scenario | Public code, meaning, and committed bindings unchanged | EC-03 |
| AT-03 | Trigger same error in `vi` and `en` locales | Code and schema unchanged; message translated without adding internal data | EC-03, EC-08 |
| AT-04 | Compare nonexistent report with another tenant's report | Identical public disclosure class; no leaks via details, headers, listings, or downloads | EC-04 |
| AT-05 | Propose reusing a retired code or changing `clientAction` of an existing code | Flagged as disallowed or breaking contract change requiring handling | EC-05 |
| AT-06 | Feed valid new code and, separately, proxy HTML body to an older client | Safe fallback; never parses messages to infer permissions or retries | EC-06, EC-11 |
| AT-07 | Commit job then lose response before client | Does not infer non-execution; reconciles or reuses same key per contract | EC-07 |
| AT-08 | Send validation payload with synthetic token, many fields, and long input | No token leak; schema-valid and within 2 KiB / 10-field-error limits | EC-08 |
| AT-09 | Provider returns code containing account ID and internal message | Raw code/payload suppressed publicly; internal event bounded | EC-09, EC-10 |
| AT-10 | Authorization checker times out or returns unknown error | Operation blocked without permissions; code reflects only publicly permitted result | EC-07, EC-10 |
| AT-11 | Deploy new code against consumer using closed enum | Compatibility break detected; not assumed safe | EC-11 |
| AT-12 | Roll back server and read events from previous version | Compatible mappings; historical events interpreted per original definition without reusing codes | EC-12 |
| AT-13 | Induce parser, middleware, gateway, and handler errors | Each boundary follows specified behavior; no exception names or out-of-contract debug pages | EC-01, EC-10 |
| AT-14 | Query `requestId` as user lacking support role or in wrong tenant | No logs, internal causes, or other users' data exposed | EC-09 |

Contract tests must compare machine-readable fields and meaningful properties rather than snapshotting full responses with timestamps, `requestId`, and `message` and treating any diff as breaking. Conversely, asserting code equality alone misses changes to HTTP status, `details`, or side effects.

For existence hiding, examine size, caching, redirects, timing, and related channels per the threat model. Timing tests use predefined sample sets and load conditions; do not claim zero leaks from a single request pair.

Acceptance evidence should include the approved catalog, producer/consumer test results, sanitized responses, and minimal internal events. Use synthetic data; never inject real secrets into tests to probe for leaks.

## 14. Applying across the development lifecycle

### 14.1. During requirements analysis and design

For each anticipated public error, the team answers:

1. Which distinction is the caller permitted to know?
2. Does the code drive a valid, distinct client action compared to existing codes?
3. Are execution conditions and side effects accurately represented?
4. Which endpoints, versions, and caller groups are in scope?
5. How will older consumers react if they encounter a new code?

Incorporate codes and policies into API design before consumers depend on ad-hoc behavior. Link them to risks, requirements, and test IDs.

### 14.2. During implementation and release

Developers select codes from the catalog rather than inventing them from exception strings. Reviews inspect semantics and disclosure in addition to naming and format.

Releases must include the catalog, mappers, and compatibility docs. If generating client constants, verify generation does not turn an extensible code set into a closed enum lacking fallbacks.

Emergency security fixes still require impact notes, rollout of fixes, and verification of affected consumers. The goal is stopping leaks or wrong access while maintaining safe compatibility where feasible.

### 14.3. During operations

Monitor out-of-catalog codes, fallback rates, code distribution shifts, and consumer reports. Never rely solely on `publicCode` to diagnose root causes: one code may group multiple causes for privacy policy reasons.

When a mis-mapping occurs, determine what data was disclosed and what actions clients took. Changing the code string alone does not retract disclosed data or undo side effects.

## 15. Common mistakes

| Mistake | Why non-compliant | Fix |
| --- | --- | --- |
| Keeping string while changing meaning | Clients act under the old contract | Assess semantics; mint new code or version when needed |
| Using exception names as codes | Internal refactors become public breaking changes | Map through an owned catalog |
| Creating a code per internal cause | Over-discloses and multiplies compatibility burden | Group by valid action and disclosure policy |
| Clients branching on code prefixes | Namespaces do not guarantee uniform handling | Rely on individual definitions and specified fallbacks |
| Branching on translated messages | Copy edits break client logic | Branch on codes and schemas |
| Auto-retrying unknown codes | Can repeat side effects or amplify load | Safe fallback; apply operation contract |
| Adding `details` without review | New fields can leak what the code hides | Schema, field allowlists, permission analysis |
| Reusing retired codes | Old consumers apply old semantics | Reserve permanently; mint new identifiers |
| Assuming shared library equals compatibility | Client and server may run different versions | Test cross-version and unknown codes |
| Dumping everything in logs to keep API clean | Moves leak point from responses to log stores | Minimal logs, authorized diagnostic channels |

## 16. Applied exercise

An API uses `EXPORT_404` for both not found and unauthorized. The team wants to split it into `EXPORT_NOT_FOUND` and `EXPORT_WRONG_TENANT`. Clients currently retry any code prefixed with `EXPORT_`, and the English translation adds the table name to `message`. A retired code is being proposed for reuse on timeout errors.

Develop:

1. A risk table for the changes above, naming affected assets and behaviors.
2. A definition for a public code that hides existence, including scope, conditions, client action, and bindings.
3. A `details` schema that reflects no sensitive data, plus translation rules.
4. A migration plan for old consumers covering closed enums and unknown codes.
5. Five measurable requirements linked to enforcement points and test cases.
6. Logging design linking public codes to internal causes without opening log stores to callers.

Self-assessment hint: a stable code must enable consumers to act correctly across versions, preserve disclosure limits, and never substitute for authorization checks or execution-outcome determination. Evidence must verify semantics, compatibility, and observable effects.
