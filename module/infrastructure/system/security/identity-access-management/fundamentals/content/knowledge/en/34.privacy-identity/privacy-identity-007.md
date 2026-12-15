# PII in Logs

## 1. Why Are IAM Logs Prone to Containing Identifying Data?

**PII** in this lesson refers to information that can identify an individual directly or when combined with other data. In IAM, logs are generated right at identity-handling steps: sign-in, MFA, account linking, session issuance, permission checks, and account provisioning.

A log line may contain an email, phone number, or username. Even when those fields are omitted, the combination of user ID, access timestamp, application name, and network address can still link to a specific person within the system's context.

For example, a system logs the entire request on failed sign-ins for "easy debugging." The request may contain passwords, cookies, verification codes, or information in callback URLs. Data is then shipped to collectors, search stores, and support exports. A single logging action creates many more places that must be protected.

The design goal is to preserve sufficient evidence for operations and auditing while reducing personal data and secrets copied to observability systems. This lesson focuses on technical controls; specific classification scopes and handling requirements must be defined according to policies applicable to the system.

## 2. Classifying Data Before Deciding to Log

PII and authentication secrets overlap, but they are not the same concept. A workload API key may not identify an individual yet still must not appear in ordinary logs.

| Data Category | Examples in IAM | Considerations When Designing Logs |
| --- | --- | --- |
| Direct identifiers | Email, phone number, full name | Log only with a clear purpose and no lower-data alternative |
| Linkable identifiers | Subject ID, employee ID, device identifier | Still evaluate reverse-lookup or correlation capability |
| Context data | IP, sign-in timestamp, accessed app, inferred location | Assess combination risk and granularity genuinely needed |
| Profile or org attributes | Unit, job title, groups, account status | Do not log entire profiles just to explain a single decision |
| Secrets and authorization credentials | Passwords, OTP codes, session cookies, access tokens, refresh tokens, private keys | Exclude from logs; treat exposure as an incident per data category |
| Bounded operational outcomes | Event type, outcome category, duration, policy code | Usually more suitable for observability, yet still requires context control |

Attributes such as groups or accessed applications can reveal more than a username. For instance, a group name can reflect a privileged role or personal classification that log viewers have no need to know.

Do not assume "an internal ID is not an email" means identifiability has been eliminated. If operations staff can look up that ID in the directory, the data can still be linked back to a user.

## 3. Often-Overlooked Paths That Put PII into Logs

### Logging Entire Requests, Responses, or Objects

Calls that log request bodies, header maps, principal objects, or IdP responses easily copy more data than needed. An object that initially had few fields may later gain tokens or sensitive attributes as features expand; legacy log calls continue outputting everything.

Do not treat `toString()` methods or default serialization of security objects as a safe log format. Use a dedicated observability representation with explicitly selected fields.

### URLs, Callbacks, and Headers

URLs can contain query parameters from authentication flows. Headers can contain authorization credentials, cookies, or externally supplied identifiers. Besides application logs, gateways, reverse proxies, and access loggers can also record these values.

In SSO flows, having the application avoid logging tokens is not enough if a proxy still logs full callback URLs or a tracing tool automatically captures responses. Inspect the data path at every layer capable of recording.

### Exceptions and Dependency Logs

Directory error messages may include distinguished names, usernames, or query filters. HTTP client exceptions may include URLs and response payloads. Writing `exception.message` into a generic field named `details` does not make the contents inside any less sensitive.

Stack traces should also be evaluated alongside error messages and metadata automatically attached by tracing tools. A collector may capture local variables or request contents depending on configuration; checking only log statements in application code will miss that part.

### Audits, Traces, and Support Exports

Calling a record an "audit" does not make every piece of data inside it necessary. Trace spans, breadcrumbs, message queue metadata, and diagnostic bundles are also places where data can be copied.

A dashboard may mask emails on display while downloadable JSON exports still keep intact emails. Display controls and storage/export controls are separate layers.

## 4. Designing Events with Field Allowlists

A more proactive approach than filtering sensitive strings everywhere is defining log schemas per event type. Each field needs a purpose, data source, and value boundaries.

For example, to know why a login failed at a dependency step, an event could include:

```json
{
  "event": "authentication.completed",
  "service": "iam-login",
  "environment": "production",
  "correlation_id": "auth-demo-01",
  "outcome": "dependency_failure",
  "stage": "directory_lookup",
  "error_category": "dependency_timeout",
  "duration_ms": 850,
  "policy_version": "login-policy-4"
}
```

IDs in this example are for illustration only. The event does not need to log email, password, directory query, or full response to indicate the point of failure.

A minimal schema can be evaluated as follows:

| Field | Reason for Logging | What to Avoid |
| --- | --- | --- |
| `event` | Identify action type | Using free-form strings containing user content |
| `outcome` | Distinguish success, denial, and error | Concatenating raw exception messages |
| `error_category` | Group errors for aggregation and investigation | Copying usernames or filters into error codes |
| `correlation_id` | Connect events within a transaction | Encoding emails or tokens into the ID |
| `duration_ms` | Assess performance impact | Logging full payloads just to explain duration |
| `policy_version` | Correlate policy changes | Logging raw expressions with interpolated personal data |

If an audit event genuinely needs to identify a subject, use a controlled reference rather than copying the full profile. Looking up from reference to identity should have separate permissions and an appropriate access trail.

Do not add an unbounded `details` field and let every component stuff arbitrary data into it. Extension fields need explicit contracts; otherwise the outer allowlist becomes purely nominal.

## 5. What Are the Limits of Masking, Hashing, and Pseudonymization?

Data transformation techniques can help, but they do not automatically turn every record into anonymous data.

| Technique | How Can It Help? | Limitations |
| --- | --- | --- |
| Field omission | Avoid storing unused data | Must verify data is not copied elsewhere |
| Masking | Reduce visible portion, e.g., showing only part of an email | Remaining pattern and context can still identify |
| Truncation or granularity reduction | Reduce retained context data | Does not guarantee unlinkability |
| Unkeyed hash | Produce deterministic derived value | Guessable data like emails can easily be matched against candidate lists |
| Governed pseudonymization | Replace identifier with scoped code | Holders of mappings or related data can still identify subject |
| Encryption | Protect data from parties without key per design | Authorized decryptors still see data; collected volume does not decrease |

Hashing emails with an unkeyed hash is not enough to claim anonymization. Anyone with a list of candidate emails can compute corresponding hashes and compare them. Adding a public value does not eliminate that matching capability on its own.

If events need correlation by subject without exposing direct identifiers, the design can consider surrogate codes or scoped keyed derivations. In that case, manage keys, mappings, access permissions, and correlation purposes. Using the same code across all applications, tenants, and long periods still enables broad tracking.

Do not hash passwords, tokens, or OTP codes and write them to logs to be "safer." Those values have no need to appear even in derived form in ordinary operational logs; creating additional stable traces can open unnecessary matching risks.

## 6. Controlling from Source to Query Layer

An observability data flow can span multiple hops:

```mermaid
flowchart LR
    A[Applications and IAM adapters] --> B[Schema-compliant events]
    B --> C[Collectors and validation]
    C --> D[Access-controlled log store]
    D --> E[Operational lookup]
    D --> F[Audit and investigation]
    D --> G[Controlled exports]
```

### Reducing Data at the Source

Strip unnecessary information before passing it to loggers or tracing tools. This is where context is best for knowing which fields are actually needed.

A conceptual processing pattern:

```text
onAuthenticationFinished(transaction, result):
    event = newAllowedEvent("authentication.completed")
    event.correlation_id = transaction.observationReference
    event.outcome = mapToAllowedOutcome(result)
    event.error_category = mapToAllowedErrorCategory(result)
    event.duration_ms = transaction.elapsedTime

    emitStructuredEvent(event)
```

Do not add `transaction.request`, `result.rawResponse`, or `exception.message` to the event via a convenient debug branch. If additional diagnostic info is needed, design explicit fields and evaluate them under the same principles.

### Checking at the Collector

Collectors can validate schemas, drop or mask out-of-contract fields, and detect unexpected data patterns. This is a supplementary layer, not permission for applications to emit all data and rely on downstream filtering.

If PII has already been sent to a collector, it may already reside in buffers, disk spools, queues, or error sinks before filters run. Checks must account for processing order and error paths, not just final output.

### Authorization at Storage and Query Points

Operations staff may need to view technical outcomes without needing full identities. Investigators may need deeper reconciliation capabilities within a specific scope. Separating these permissions applies least privilege to the logging system itself.

In multi-tenant environments, tenant filters must be enforced from the querier's permissions. Do not rely on tool users manually applying the right filters. Download permissions, dashboard sharing, public link creation, and support bundle exports must also be controlled.

## 7. Redaction and Structured Logs Do Not Solve Everything

A filter might strip a field named `password` yet miss the exact same value inside `requestBody`, `description`, or an error message. Attributes can be renamed, deeply nested, or appear in another encoding representation.

Pattern-matching expressions can help detect emails or phone numbers, but they suffer both false negatives and false positives. They struggle to understand the semantics of subject IDs, internal groups, or callback strings. Therefore, schema-based allowlists and deliberate event emission are usually easier to control than relying solely on regex.

Structured JSON logs prevent arbitrary string concatenation and aid querying. However, JSON can still hold entire profiles or tokens if applications put them in. Structured format does not mean minimized content.

User inputs must also be handled so they cannot inject extra log lines or event fields. Use appropriate serializers and logging mechanisms, limit lengths, and never treat input data as log structure. This issue differs from PII: escaping characters protects format yet preserves personal information verbatim.

## 8. Debugging and Investigating Without Unbounded Collection

During an incident, operations teams often want to turn on debugging to see more data. A good debug mode still uses approved schemas and adds only fields needed for the specific issue.

It can be bounded by time, component, environment, and relevant transaction group. However, those limits do not make logging tokens or passwords necessary. Do not use real user data as samples to test data-masking filters when synthetic data can be used.

Correlation IDs narrow the set of events for a transaction without searching by email across every log line. When identifying a subject is genuinely required, appropriately authorized tools can reconcile with the identity store instead of duplicating identifiers into every log record.

Sampling is also not a PII removal measure. It reduces collection volume, but remaining samples still contain sensitive data if schemas are uncontrolled. Conversely, for audit data required to be complete under system contracts, arbitrary sampling can drop necessary evidence.

## 9. Retention, Copies, and Handling Detected Leaks

Retention periods should match the purpose of each log category: short-term operations, investigation, auditing, or other defined needs. There is no single day count appropriate for all IAM log types.

Policies must cover primary logs, search indexes, caches, replicas, backups, exports, and support bundles. Removing a field from the UI does not mean raw copies disappeared from these places.

If PII or authentication secrets are found in logs, a technical process can include:

1. Stop the inappropriate log source through a scoped change.
2. Identify data types, timeframes, and destinations that received it, including copies and exports.
3. Restrict access to the affected dataset while handling the incident.
4. If valid credentials are involved, assess and invalidate or rotate them per credential type.
5. Process already-recorded data per incident and retention policy, verifying results.
6. Add controls so the same logging path does not recur.

Do not unilaterally wipe all logs broadly to cover an incident. Evidence preservation and copy remediation must be coordinated within proper scope. Similarly, removing a token from one index does not make an exposed token unusable.

## 10. Verifying the Design with Synthetic Data

Log designs must be tested on success, denial, and error paths. Error paths often collect more data due to exceptions and tracing tools automatically attaching context.

A verification scenario set can include:

| Scenario | What to Confirm |
| --- | --- |
| Successful and failed sign-ins | No passwords, cookies, or credential payloads |
| Wrong or expired MFA code | No OTP codes, enrollment secrets, or recovery codes |
| Failed SSO callback | No tokens, authorization codes, or entire sensitive queries |
| Unresponsive directory | No bind details, DNs, or filters containing out-of-scope identifiers exposed |
| Denied permission check | Only data needed to explain decision, not full profile |
| Debug capture and exports | Data limits still enforced at actual outputs |
| Cross-tenant lookups | Viewers cannot cross boundaries by knowing IDs or altering filters |

Recognizable synthetic values can be used to search whether they appear in outputs. Inspect collectors, storage, and exports in authorized test environments, not just the application's console output.

Not finding a synthetic pattern does not prove all PII has been eliminated. It is one piece of evidence combined with schemas, dependency controls, and reviewing new changes. When a library enables request capture or a profile object gains fields, the log contract needs review too.

## 11. Example Applied to an IAM Flow

Suppose an application needs to investigate directory-related login failures. The initial design logged email, full request, and full exception on one line. Operations actually only needed to know which transaction failed, at which step it failed, wait time, and error category.

The design is adjusted according to these principles:

- Operational events record correlation ID, step type, outcome category, and duration.
- Subject-identifying data appears only in records with a clear purpose and appropriate lookup permissions.
- Adapters map dependency errors to a finite set of codes, avoiding copying messages containing input data.
- Gateways and tracing tools apply the same restrictions to sensitive headers, queries, and bodies.
- Support exports preserve corresponding data restrictions and access controls.

As a result, operators can still connect transaction steps and pinpoint failure paths without each component storing another profile copy. When identity reconciliation is needed, they go through controlled mechanisms instead of searching direct identifiers in every log line.

IAM logs are useful when they answer operational and audit questions with the right amount of data. That quality comes from selecting fields at the source, controlling the entire transport path, and restricting who can view or export the data.
