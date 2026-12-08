# Sensitive field masking — Masking sensitive data fields

## Lesson objectives

In the **Privacy Rules** chapter, sensitive field masking is the transformation of how a sensitive field is represented so that only the permitted portion of information is disclosed to a specific viewer, purpose, and usage channel. For example, a support agent may need to verify the trailing digits of a contact number without reading the entire number.

In business logic security, masking is more than replacing a few characters with asterisks. The system must decide which objects the caller is authorized to read, which fields they may see, at what level, and whether they may escalate to a full view. This decision must also remain accurate as data passes through APIs, logs, caches, exports, and background tasks.

After this lesson, you will be able to:

- Distinguish masking from authorization, field omission, encryption, and tokenization.
- Build disclosure policies by object, field, purpose, and channel.
- Design output DTOs, full-view flows, and update flows that do not overwrite data with masked values.
- Identify leaks through auxiliary data, search, caches, and varying masking styles.
- Test using observable results rather than merely confirming a masking function ran.

## 1. Scenario: a functional API that over-discloses

Suppose a platform has a customer support screen. Staff are permitted to view the display name, order status, and partial contact info to verify the caller. The API currently returns the entire customer entity, while the UI uses JavaScript to mask the phone number.

The screen looks safe, yet the full data still exists in the HTTP response. Users can read it via network tools, an alternate client, or an export feature. If the entity is also logged during error handling, the data appears in observability systems accessible to operations staff.

Proper masking must occur before data crosses the boundary to a recipient not authorized to view the full value. When policy allows displaying the trailing digits, the server constructs a separate representation; it does not attach the original value in hidden attributes, HTML, JavaScript code, or a secondary field.

On the other hand, a customer belonging to organization B does not become readable simply because the API masks the phone number. The caller must still be authorized on the object itself before any representation of it is returned.

## 2. What does masking protect and what are its limits?

| Mechanism | Role | Distinction to note |
|---|---|---|
| Object-level authorization | Determines whether caller can access the object | Must not be bypassed because data is masked. |
| Field-level authorization | Determines which fields can be read and at what level | Someone permitted to view an order may not see full contact details. |
| Masking | Displays only a portion or reduced-detail representation | Visible parts, length, and linkability can still be sensitive. |
| Redaction or omission | Replaces with a neutral marker or omits field entirely | Must choose per contract, including whether field existence may be disclosed. |
| Encryption | Protects data at rest or in transit under a key model | After decryption, the app can still over-return or over-log. |
| Tokenization | Replaces value with a scoped reference | Tokens and mapping tables still need protection; stable tokens can link records. |
| Pseudonymized or transformed copies | Reduces use of raw values in certain flows | Does not prove related individuals cannot be re-identified. |

Do not call a dataset anonymous merely because emails or contact numbers contain asterisks. Combining name, address, transaction time, and remaining trailing characters may suffice to deduce a person.

Dynamic masking produces context-specific representations while original data remains stored per business needs. Static masking produces a transformed copy, such as for test environments. Static copies still require assessment of structured fields, free-form content, and linkability; running a function over a few columns does not guarantee all sensitive data is gone.

## 3. Invariants to write before implementation

A design can start from these mandatory conditions:

1. Never return any representation of an object when the caller lacks access rights to that object.
2. Never return the full value to a recipient permitted only to see a masked representation.
3. Never place raw values into secondary fields, errors, logs, or artifacts within the same restricted context.
4. Never let the client choose disclosure level by sending `masked=false`, switching roles, or asserting an arbitrary purpose.
5. Never overwrite original data with a masked display string in update flows.
6. Never turn a full-view action into an indefinitely granted right or apply it to other objects.
7. Never return full data from caches or stale results after current permissions no longer allow it.
8. New fields or fields without a policy must not automatically be exposed under a default-allow mechanism.

These invariants tie object permissions to field permissions and the business lifecycle. A correct string-processing function is still insufficient if serializers, exports, or admin flows bypass them.

## 4. Defining the disclosure policy

### 4.1. Decision inputs

A decision should evaluate at least:

```text
Authenticated subject
+ relationship to object and organization
+ action being performed
+ field type and sensitivity level
+ system-accepted purpose
+ data receiving channel
+ business state and approval conditions
-> permitted disclosure level
```

For instance, the “support contact verification” purpose may be fixed by the endpoint or bound to a verified support record. A client-sent string `purpose=fraud_investigation` is not proof that the caller may view full data.

Role is an input, not the sole answer. The same support agent might view data in organization A but not B; a shipping task might need delivery details without needing payment history.

### 4.2. Output levels

| Level | Representation | When appropriate |
|---|---|---|
| `OMIT` | Field absent from result | Recipient does not need the field or must not know its presence state. |
| `REDACT` | Fixed marker such as `[REDACTED]` | Contract allows knowing a restricted field exists, without seeing value components. |
| `MASKED` | Only permitted part, e.g., `***6789` | That part aids verification and disclosure risk is accepted. |
| `FULL` | Full value | Permissions, purpose, object, and channel all permit it. |

There is no rule that every sensitive field should retain its last four characters. For passwords, OTPs, integration secrets, or usable access tokens, do not default to partial display just because they share a masking utility. Fields not serving output should be excluded from output; secret provisioning features, if any, require dedicated design.

### 4.3. Example matrix

This is an illustrative policy for one product, not a universal rule for all systems:

| Context | Object permission | Full contact | Required representation |
|---|---|---|---|
| Customer viewing own profile | Correct account and access state | May be allowed per profile flow | Fields approved for that purpose. |
| Support staff viewing list | Correct organization, support permission | No | Display name and permitted contact suffix. |
| Staff viewing a sensitive record | Has object permission but lacks field permission | No | Omit field or fixed marker. |
| Authorized notification worker | Valid job and recipient | May be needed to send | Only required contact inside protected internal channel. |
| Organization A user requesting B's customer | No | No | Deny object access; do not return masked record. |
| Aggregate report viewer | Within report scope | Not implicitly | Only reporting data, without unnecessary raw records. |

## 5. API contracts must separate display representation from write data

### 5.1. Return intentional DTOs

The following values are purely illustrative data; the string `DEMO-PHONE-6789` is not a real contact number:

```json
{
  "customerId": "cus_demo_17",
  "tenantId": "org_A",
  "displayName": "Demo Customer",
  "phone": "DEMO-PHONE-6789",
  "email": "customer.demo@example.test"
}
```

A support list representation might return only:

```json
{
  "customerId": "cus_demo_17",
  "displayName": "Demo Customer",
  "phoneDisplay": "***6789"
}
```

Do not include `phoneRaw`, `originalPhone`, an HTML attribute containing the original value, or full data inside a nested object. Renaming a field or placing it off-screen does not reduce actual access.

A name like `phoneDisplay` helps distinguish display representations from inputs used for updates. For dates of birth, a separate birth-year field permitted by policy may be needed; do not put asterisk strings into a field contracted as a valid date. Similarly, do not replace a sensitive numeric value with `0` if that could be interpreted as a real business value.

### 5.2. Null, absent fields, and masked markers carry different meanings

If `null` means “not provided,” do not reuse that exact value for every “no read permission” case without specifying the contract. However, returning extra `hasValue=true` or `MASKED` statuses can also disclose information the recipient is not supposed to know.

Choose representation based on whether field presence itself may be disclosed. Some fields should always be absent for unauthorized users; others may show a fixed marker. Never let differences in responses, errors, or list counts become an oracle for checking whether a sensitive attribute exists.

### 5.3. Do not send masked representations back into write flows

Suppose the UI receives `phoneDisplay = "***6789"`. If it submits the entire object back through an update command and the backend maps every property onto the entity, the real contact number can be overwritten with the display string.

Safer design:

- Read DTOs and write DTOs are separate contracts.
- Display fields are treated as read-only and never mapped back to original data.
- Update commands contain only modifiable, domain-validated fields.
- For PATCH, clearly distinguish omitted fields from requests to clear values.
- Do not treat the client echoing asterisks as proof to preserve old data; keeping data unchanged is expressed by omitting changes or via explicit commands.

Full read permission and update permission are also two separate permissions. Someone may submit an update request through a verification flow without being able to read the current value; the backend must act per policy rather than inferring one permission from the other.

## 6. Masking function in Java: limiting scope of responsibility

A suffix-preserving helper may be used after policy allows that representation type:

```java
final class DisplayMask {
    private static final String REDACTED = "[REDACTED]";

    static String suffix(
            String value,
            int visibleCodePoints,
            int minimumCodePoints) {

        if (visibleCodePoints < 0
                || minimumCodePoints <= visibleCodePoints) {
            throw new IllegalArgumentException("Invalid mask configuration");
        }

        if (value == null) {
            return null;
        }

        int size = value.codePointCount(0, value.length());
        if (visibleCodePoints == 0 || size < minimumCodePoints) {
            return REDACTED;
        }

        int suffixStart = value.offsetByCodePoints(
            0, size - visibleCodePoints
        );
        return "***" + value.substring(suffixStart);
    }
}
```

Example with illustrative configuration `visibleCodePoints = 4`, `minimumCodePoints = 8`:

| Input | Result |
|---|---|
| `DEMO-PHONE-6789` | `***6789` |
| `1234` | `[REDACTED]` |
| Empty string | `[REDACTED]` |
| `null` | `null`, use only if contract permits disclosing this state |

Length thresholds are per-field configuration, not universal security rules. Keeping the suffix of a very short value can make a naive helper expose the entire value; here such cases are replaced with a fixed marker.

The fixed prefix `***` avoids directly encoding the length of the masked part. A string with asterisks matching the exact count of replaced characters leaks original length. Even so, the suffix and distinguishing short values still disclose information; policy must weigh this before selecting the function.

Using code points avoids slicing inside a Java surrogate pair, though it does not preserve every complex grapheme cluster. For formatted fields like contact numbers or identifiers, operate on the business-verified canonical representation. For free text, omitting the field or redaction is usually easier to control than a generic suffix formula.

This function performs no authorization, does not normalize emails, does not check tenants, and does not guarantee anonymity. Its parameters must never come arbitrarily from requests. Outputs must still be output-encoded for the rendering context; masking does not replace injection or XSS defenses.

## 7. Organizing enforcement points in the backend

A read flow may be structured as follows:

```text
Authenticate caller
  -> determine organization from trusted context
  -> load minimal info to evaluate object permission
  -> check object-level authorization
  -> compute disclosure plan by field, purpose, and channel
  -> load only data actually needed to build representation
  -> construct output DTO using allowlisted fields
  -> validate contract and serialize DTO
```

Illustrative Java pseudocode:

```java
CustomerSummaryView getSupportSummary(Actor actor, CustomerId id) {
    CustomerAccessRef ref = customers.loadAccessRef(actor.tenantId(), id);
    authorization.requireRead(actor, ref);

    FieldPlan plan = privacyPolicy.plan(
        actor,
        ref,
        Purpose.SUPPORT_SUMMARY,
        Channel.API
    );

    CustomerDisplayData data = customers.loadForDisplay(ref, plan);
    return views.supportSummary(data, plan);
}
```

This is an architectural contract, not a standalone runnable program. `Purpose.SUPPORT_SUMMARY` is determined by the business flow; clients cannot switch to a higher-privilege purpose via query parameters. Reading and evaluating states affecting authorization require appropriate consistency, especially in full-view flows.

Prefer not loading original data if output does not need it. If loading is needed to extract a suffix, keep that data in a narrow processing scope and never place it into a shared object that gets serialized or logged. Another option is a query-layer controlled projection, which must still enforce the viewer's policy.

Do not return storage entities directly and rely solely on a static annotation. Annotations can help for fields permanently banned from output, yet dynamic policies also depend on object, purpose, and channel. List endpoints, detail endpoints, GraphQL, exports, and admin APIs must share the same policy definition even if each uses a different DTO.

When adding a new field to an entity, that field must not automatically appear in responses. Constructing DTOs via allowlists helps reduce accidental disclosure expansion.

## 8. Full-view flow is a separate business action

A “Show data” button changes the disclosure level, so it must not be controlled solely by browser state. The backend needs an action with explicit authorization and scope.

Example workflow for highly sensitive fields:

```text
User opens masked record
  -> requests to view a specific set of fields
  -> server checks object permission, field permission, and purpose
  -> additional verification or approval if required by policy
  -> re-checks current conditions and state
  -> logs metadata of disclosure decision
  -> returns only the fields granted for the current request
```

If approvals or verification evidence are used, bind them to viewer, organization, object, field set, purpose, and expiration. Do not use a global `verified=true` flag for all customers or allow swapping `customerId` after approval.

The request state machine may include `REQUESTED -> APPROVED -> FULFILLED`, with `REJECTED`, `EXPIRED`, or `REVOKED` branches. Approved status does not permit returning data if the caller no longer holds object permission or conditions have changed.

Transactions can protect version checks, consuming single-use authorizations, and recording decisions against a consistent snapshot. If an approval binds to a specific data version, changed data requires re-evaluation under policy rather than implicitly disclosing new values via old approvals.

Never keep a transaction open waiting for user interaction. Granting and exercising access are designed as durable steps with re-verification. Furthermore, a transaction cannot retract data already sent externally; grant timing and validity limits must be stated honestly.

### Idempotency does not turn old permissions into perpetual rights

Retries of the same full-view command may need recognition so multiple decisions are not created or one approval consumed multiple times. However, each data return must still verify the caller and current permissions.

Do not store the full raw-data response in a shared idempotency store and replay it simply because the key matches. If the viewer lost permission, a memoized result is no excuse to keep disclosing. Decision metadata and references can be stored instead of copying sensitive values.

Auditing a single decision and auditing access occurrences are separate needs. A deduplicated command does not mean subsequent data reads can be omitted from the access trail.

Rate-limiting full views and detecting bulk access are additional anti-abuse layers. They do not replace authorization and do not prove that a read below threshold is legitimate.

## 9. Caches and artifacts must preserve context

### 9.1. Response caching

A common bug is caching by a key containing only `customerId`. A full-privilege user accesses first, caching the full response; then an agent permitted only masked access receives the same response.

If caching representations, keys and check mechanisms must distinguish relevant attributes such as tenant, recipient or equivalent permission tier, purpose, field set, disclosure level, and policy version. Never let clients assert these permission attributes.

Even when keys include versions, the system still needs to know the trusted current version to avoid using stale decisions. Permission revocation must have explicit behavior against eligible caches. Never skip object-level permission checks because of a cache hit.

Internal data caches and user-facing response caches are two different boundaries. Original data in internal caches remains sensitive and requires access limits; it must not be returned directly as an authorized DTO.

For full-view responses, HTTP headers like `Cache-Control: no-store` help restrict storage in compliant HTTP caches. It does not erase logs, prevent screenshots, or control copies already created. Never treat a header as the entire protection mechanism.

### 9.2. Asynchronous exports

Someone authorized to view masked lists is not automatically permitted to export full data. Export jobs must store requester context, object scope, and output policy, not just a table name and an `isAdmin` flag at creation time.

Under a prudent contract, permissions are checked at job creation, job execution, and artifact download. A worker having technical privileges to read data does not mean it may expand export data on the requester's behalf.

Artifacts need defined recipients or recipient groups, expiration, and proper download controls. A direct-download URL backed by an issued token has its own validity window; if immediate revocation is required, choose a download architecture able to check current permissions rather than assuming every issued link is immediately invalidated.

Removing permission after a file is downloaded does not retract the copy on the recipient's machine. This makes minimizing data before artifact creation even more critical. Do not pre-build a full file and only mask column names on the download screen.

## 10. Logs, errors, events, and copies outside APIs

Masking in responses does not protect data logged earlier in the pipeline. For instance, middleware logging request bodies before controllers run can store full contact info; an exception can contain a loaded entity or query with parameters.

Surfaces requiring control include:

- Access logs, application logs, and admin operation histories.
- Request/response captures in APM, traces, and error reporting tools.
- Email notifications, messaging content, and payloads sent to support systems.
- Events, queues, dead-letter queues, and message inspection tools.
- Reports, temporary files, test data copies, and search results.
- URLs, query strings, filenames, and artifact metadata.

Prefer logging via an allowlist of necessary data such as operation ID, appropriate internal IDs, reason codes, and statuses. Blocklists of a few field names easily miss new fields, nested objects, or alternate names for the same data type. Never log entire entities via `toString()` expecting response masking helpers to cover them.

Errors returned to clients should carry appropriate codes and support info without raw offending values. Internal traces also need data reduction and access control; never treat “only in logs” as an excuse to store arbitrary values.

A notification-sending consumer may genuinely need full contact info. In that case, use a scoped internal channel with proper recipients and permissions, transmitting only needed data. Never publish that full payload onto a general topic for analytics or consumers needing only business status.

Do not place sensitive data into metric labels whose values vary per individual. Pseudonymous identifiers or hashes can still create linkability and still require review.

## 11. Leaks beyond raw full values

### 11.1. Combining multiple representations can reconstruct values

Given illustrative value `ABCD1234`:

```text
Screen A: ABCD****
Export B: ****1234
Combined: ABCD1234
```

Each place is “masked,” yet total disclosed information exceeds policy. Evaluate visible parts across every channel the same recipient can access. Do not randomly rotate masked segments and inadvertently allow collecting all segments over multiple calls.

A stable suffix can also link records together. That may be an accepted reconciliation need, but it should not appear by default in every report just for convenience.

### 11.2. Search and filters can become oracles

Suppose an API does not return full emails, yet lets a user without field permission filter `email = some_value` and returns result counts. That user can test guessed values without reading the field.

Read, search, filter, and sort permissions per field must be evaluated separately. Autocomplete suggestions, counts, facets, and duplicate notices can also disclose the presence or relationships of sensitive data. Masking values inside each row does not fix these channels.

### 11.3. Hashing does not replace masking or authorization

Values with small guessable spaces can be brute-forced offline if hashed only using a public method. A stable hash can also link the same person across multiple datasets.

If a stable reference is needed, design appropriate scope and usage rights, such as a system-managed reference for a specific purpose. Whichever technique is chosen, never treat that reference as public data or permission to read the source object.

### 11.4. Indirect actions can also leak

A “send notification to customer” feature may not need to return the recipient address to the operator. The backend resolves the recipient from the authorized object, dispatches via the proper service, and returns only needed status.

If the API accepts an arbitrary address and reveals whether it belongs to an account, or returns errors containing the real address, the indirect flow becomes a data-reading oracle. Both response content and effect-creation permissions must be examined, not just displayed fields.

## 12. Common design mistakes table

| Mistake | Impact | Remediation |
|---|---|---|
| Masking only with CSS or JavaScript | Original value already reached client | Build permitted representation on backend before sending. |
| Returning storage entities directly | New or nested fields exposed | Allowlisted DTOs and projections. |
| Using `role == ADMIN` to return all fields | Bypasses scope, purpose, and field rights | Policy based on context and object. |
| Letting client set `masked=false` | Caller escalates own disclosure level | Full-view action has separate authorization check. |
| Keeping last four characters of every value | Short values fully exposed; secrets unnecessarily leaked | Per-field strategy and length thresholds. |
| Masking response while logging raw entity | Secondary channel keeps disclosing fully | Reduce data at log collection and protect observability. |
| Caching only by object ID | Mixes representations across permissions or tenants | Proper cache context and read-time permission checks. |
| Running exports with full worker privileges | Data exceeds requester's permissions | Carry context, re-check, and restrict artifacts. |
| Resubmitting masked DTO for updates | Overwrites original data with asterisks | Separate read/write contracts and explicit updates. |
| Memoizing full raw response for idempotency | Replays data after permissions change | Store proper metadata and check permissions before every return. |
| Testing only field values | Misses filters, counts, suggestions, and metadata | Test all data inference channels as well. |

## 13. Testing against invariants and logic attack scenarios

### 13.1. Permission and representation matrix

Create test subjects: data owner, support agent permitted only masked view, user with properly scoped full view, and user in another organization. For each group, test lists, details, nested objects, admin endpoints, and exports.

| Scenario | Result to verify |
|---|---|
| Support agent reading customer in right organization | Contains only permitted fields and value portions. |
| Switching customer ID to another organization | Object denied; no masked record or unauthorized metadata returned. |
| Sending `masked=false`, fake purpose, or self-asserted role | Does not change disclosure level. |
| User with object permission but no field permission | No raw value in any response branch. |
| Value shorter than or equal to visible portion | Does not accidentally return full value. |
| Empty, null, or nonexistent value | Matches presence-disclosure contract. |
| Contains Unicode and control characters | Does not slice wrongly per contract; no content injection at display. |
| New field added to entity | Does not automatically appear in DTO lacking policy. |

### 13.2. Checking leak channels

Use fake sensitive strings with distinct canary markers in test environments. Collect responses, errors, logs, traces, events, and artifacts from contexts without full-view permission, then verify no original values appear outside permitted places.

Do not check only the UI or search for one literal form of a string. Values can appear via escaping or another serialization format. Inspect decoded data per actual format, and verify that permitted fragments cannot be combined across channels to reconstruct the full value.

A canary test does not prove all system data is safe. It must accompany a path matrix and output contracts, especially error branches and asynchronous tasks.

### 13.3. Cache, concurrency, and idempotency

1. Full-privilege user accesses first, then masked-only user accesses same object: cache does not return full data to the second user.
2. Concurrent requests from two organizations with similar object IDs: never share representations or permission context.
3. Full-view request approved, then permission revoked before execution: backend enforces current checks per designed boundary rather than trusting stale approval flags.
4. Retry same command after permission revocation: idempotency store does not replay raw response.
5. Same command with altered object or field set: conflict or new decision required; stale permission not reused.
6. Two requests race for a single-use authorization: consumption mechanism follows contract, never granting twice due to read-before-update.
7. Export job created before permission change: properly checks at creation, execution, and download per policy; worker never self-escalates.

### 13.4. Write flows and inference

- Submit `phoneDisplay` in an update command: original data is not overwritten.
- Omit field in PATCH: not mistaken for deletion.
- User without field permission attempts search, filter, count, or suggestions: cannot infer out-of-bounds values through those features.
- Invoke notification-sending action: does not receive original address if only permitted constrained action creation.
- Combine info from list, detail, and export: total visible portion does not exceed policy.

Inspect persisted data state and all relevant outputs. A `mask()` call or asterisks in the response do not prove the invariants are protected.

## 14. Design exercise

A support agent may view customer contact suffixes within organization A. They can create a masked-list export job and request full view of a field to handle a specific record. While the job is pending, their support permissions are revoked.

Design the handling and answer:

1. Where are object permissions and field-level disclosure plans evaluated?
2. Can a full-viewer's cached representation be shared with this user; if not, what boundary prevents mixing data?
3. How do export job execution and download behave after permissions change?
4. Which attributes must a full-view approval bind to so it cannot be used for another customer or field?
5. May retrying the same command replay original data from an old result?
6. Which logs and events genuinely need full contact info, and who may access them?
7. How do you ensure profile updates never write `***6789` into the original contact field?
8. Which tests prove callers cannot combine multiple representations or use filters to infer unauthorized data?
