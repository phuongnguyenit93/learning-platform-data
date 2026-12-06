# Minimizing Sensitive Data in Scopes, Snapshots, and Logs

*Chapter: Flow Security · Module: SPRING_WEB_FLOW*

A multi-step flow can retain data across requests so users can continue entering data, step back, or confirm transactions. That data may live in `viewScope`, `flowScope`, `conversationScope`, the HTTP session, or repository-managed execution state. Placing too much sensitive information in these areas allows data to outlive its original purpose and appear in snapshots, session replicas, logs, monitoring systems, or backups.

Securing a flow therefore starts with deciding which data genuinely needs to be retained. A flow typically needs only record IDs, user choices, a compact DTO, and references to data stored in a controlled location. Passwords, verification codes, full payment details, access tokens, and secret payloads should not become model properties merely for convenience in the next step.

The SPRING_WEB_FLOW module covers modeling web journeys using states, events, transitions, and subflows, alongside form binding, validation, scope and session management, Spring MVC integration, testing, and error recovery. This lesson focuses on minimizing sensitive data in scopes, snapshots, and logs so flows continue working across multiple steps without expanding the data-leakage surface.

After this lesson, you will be able to:

- Identify sensitive data that can enter models, scopes, snapshots, and logs.
- Choose the minimal data to retain at each step of a flow.
- Store IDs or time-limited references instead of secrets and full-data objects.
- Understand why execution snapshots and session replication must be treated as data storage.
- Log using an allowlist of fields, avoiding dumping requests or flow scope.
- Apply encryption, authorization, retention limits, and testing to reduce data exposure risks.

## 1. Sensitive Data in a Multi-Step Flow

A registration, payment, approval, or profile update workflow may handle many kinds of data. Not all data carries the same risk level.

| Data Category | Examples | Preferred Handling |
|---|---|---|
| Authentication secrets | Passwords, OTP codes, recovery codes, access tokens, refresh tokens | Never keep in flow scope or logs; pass directly to dedicated auth components |
| Payment data | Full card numbers, CVVs, bank account details | Use a payment provider or vault; flow holds only required business references |
| Personal identifiers | ID numbers, dates of birth, home addresses, profile records | Keep only necessary fields; restrict access rights and retention |
| Business data | Order ID, status, shipping option, quantity | Keep in a small DTO if needed across steps |
| Technical references | Flow ID, state ID, correlation ID, execution key | Log only necessary fields; execution keys and continuation tokens must be treated as capability-bearing |
| Public or low-sensitivity data | Product category names, UI labels | Can be displayed and logged under standard policy |

Sensitivity must be judged in context. A customer code might not be secret on its own, yet combined with an address, order, or health info it can identify an individual. Even partially masked data can remain sensitive if linkable to other sources.

Do not look only for fields named `password` or `token`. Inspect the entire object graph: a DTO might reference an entity, which in turn links to a personal profile or a credential-holding object. Putting that object graph in scope turns all referenced data into part of the flow state.

## 2. Why Are Scopes and Snapshots a Storage Surface?

Scopes are where a flow holds data by lifecycle. Common scopes include:

| Scope | Typical Lifecycle | Security Question |
|---|---|---|
| `requestScope` | Current request | Can data be processed and discarded immediately? |
| `flashScope` | Across the next redirect/render | Could messages accidentally include personal data or secrets? |
| `viewScope` | While the view state remains active | Does the view truly need this entire object? |
| `flowScope` | Throughout the flow execution | Does this data need to survive across every step? |
| `conversationScope` | Parent conversation and related subflows | Which subflows can see this data? |
| `applicationScope` | Shared across the application | Is the data genuinely public, immutable, and safe to share? |

Placing a value in scope means it can outlive the request that created it. Putting something in `flowScope` does not automatically encrypt it or restrict access to it. Scopes solve lifecycle and visibility within the flow model; they do not replace security controls.

The flow execution repository manages saving and restoring executions. Depending on repository, configuration, and version, state may reside in the server-side HTTP session, be serialized into snapshots/continuations, or pass through another storage backend. When session replication, persistence, or snapshots are enabled, objects inside an execution can be copied or persisted longer than the original request.

Therefore, treat every object in scope as data liable to be persisted, replicated, or inspected by infrastructure components with access to that tier. Never assume `flowScope` data exists solely in RAM for one request. Verify the actual repository in use and where snapshots/sessions are stored, while following the safe rule of keeping unnecessary secrets out of executions.

A snapshot is not a copy containing only the fields currently rendered in the view. When a snapshot serializes execution state, the entire object graph in scope can be included. Removing a field from the UI does not remove it from snapshots or logs.

## 3. Minimizing Data Step by Step

Before adding a property to a flow model, determine which steps need it and for how long. If needed only for verification in one action, pass it to the service in that request and discard it. If needed across multiple steps, consider keeping a draft stripped of sensitive fields. If full data is required, store it in a specialized backend system and hold a controlled reference.

For instance, a checkout flow may need:

- Order ID to reload business data.
- Chosen payment method.
- Masked payment method label for user confirmation.
- A provider-issued payment reference if the workflow must resume payment status.

The flow does not need full card numbers, CVVs, banking passwords, OTPs, or provider access tokens. Those values should be handled directly by components authorized to receive them without passing through unrelated flow steps.

A lean DTO might look like:

~~~java
public class CheckoutDraft {
    private String orderId;
    private String paymentMethod;
    private String paymentReferenceId;
    private String maskedPaymentLabel;
    private boolean termsAccepted;

    // getters and setters
}
~~~

This object holds the order ID and choice fields needed by the flow. `paymentReferenceId` is merely a reference to a transaction managed in the payment system; it should not be a credential usable freely to execute payments. If a provider returns a token granting transaction authority, treat that token as a secret: keep it short-lived, scope its permissions, never log it, and store it in a backend vault/service instead of flow scope.

The flow can initialize the draft and store it in `flowScope`:

~~~xml
<on-start>
    <evaluate expression="checkoutService.createDraft()"
              result="flowScope.checkoutDraft"/>
</on-start>

<view-state id="paymentChoice" view="checkout/payment-choice">
    <binder>
        <binding property="paymentMethod"/>
        <binding property="termsAccepted"/>
    </binder>
    <transition on="continue" to="review">
        <evaluate expression="checkoutService.preparePayment(
            flowScope.checkoutDraft)"/>
    </transition>
</view-state>
~~~

The binder permits only fields the user is allowed to change. Never bind `paymentReferenceId`, `orderId`, or server-determined payment status just because those properties exist on the DTO. The service must verify permissions, order status, and payment references itself before acting.

## 4. Holding References Instead of Full Data

When one step requires sensitive data and later steps must continue, store that data in a controlled server-side system. The flow holds only a random ID or handle to look up the data when needed.

For example, rather than placing an entire verification dossier into `flowScope`, the service can create a `verificationRecordId`. When the flow reaches the check step, the service loads the record by ID, verifies the current user's access rights, and returns only the fields the view needs to display.

A safe reference should have these properties:

- Hard to guess; use strong randomness or non-sequential internal IDs.
- Bound to the proper user, tenant, or business subject.
- Subject to expiration and revocation status.
- Scoped only to the required operation.
- Checked for authorization in the service on every use.
- Absent from logs, public URLs, and error messages.

An unpredictable ID does not replace authorization. Users can tamper with requests, submit an ID from another flow, or reuse an expired ID. Services must verify owner, status, and permissions at operation time.

Example service returning only summarized data:

~~~java
public VerificationSummary loadSummary(
        String verificationRecordId,
        UserPrincipal currentUser) {

    VerificationRecord record =
            verificationRepository.findById(verificationRecordId)
                    .orElseThrow(VerificationNotFoundException::new);

    authorizationService.checkCanView(record, currentUser);

    return new VerificationSummary(
            record.getPublicReference(),
            record.getMaskedDocumentLabel(),
            record.getStatus());
}
~~~

The flow holds `VerificationSummary` or `verificationRecordId`. The service never returns the full entity containing document numbers and attachments when the view only needs a masked label and status.

## 5. Reducing Data in Snapshots and Sessions

Snapshots can capture flow state at a point in time to support continuation, back navigation, or execution recovery. If objects in `flowScope` contain secrets, snapshots become another copy of those secrets. Similarly, session replication, caches, persistence stores, and backups can extend data retention.

Design principles:

1. Never put passwords, OTPs, CVVs, private keys, refresh tokens, or long-lived access tokens in scope.
2. Never put entity graphs containing sensitive data into a flow just so a view can read a few fields.
3. Keep only compact DTOs with curated fields.
4. For data requiring longer retention, use a dedicated encrypted store with access control and TTLs.
5. Never serialize requests, responses, security contexts, or open resources alongside executions.
6. Inspect repository configuration and where snapshots are physically stored before choosing safeguards.

Encrypting snapshots or session storage reduces risk if storage is breached, but does not replace data minimization. The application still has to decrypt data for processing; application accounts or users with runtime access can view it. Retaining less data remains the most effective impact-reduction measure.

If snapshots are stored in a database or cache, apply least-privilege access, encryption at rest, separate key management, and backup/retention policies. If state is carried by the client under a specific deployment mechanism, verify integrity, authenticity, and confidentiality; never put secrets into client-carried state merely because the payload is signed or encrypted.

## 6. Protecting `flashScope` and Step-Transition Messages

`flashScope` is often used to pass messages across a single redirect. Because it is short-lived, it is tempting to treat it as a safe place for temporary data. However, messages can still be rendered into HTML, saved in the session, or appear in logs if the app logs models.

Appropriate messages:

- Changes saved.
- Unable to continue because your session has expired.
- Operation is being processed; please check status shortly.
- Data has changed; please reload before confirming.

Inappropriate messages:

- Echoing back OTP codes or access tokens.
- Displaying full document numbers or account numbers.
- Including full exception details or request dumps.
- Attaching URLs with session continuation tokens or password reset tokens.

Put message codes or controlled short sentences in `flashScope`. Never put an exception object into scope and let views call `getMessage()`. Keep technical details in protected logs, giving users only what they need to proceed.

## 7. Allowlist-Based Logging

Logs help investigate incidents and trace flows, yet logging entire requests, models, or scopes turns logs into a sensitive data store. Debug statements printing all of `flowScope`, request parameters, headers, cookies, or DTO `toString()` output are especially hazardous.

Instead of logging everything and trying to scrub a few fields afterward, pre-select safe fields allowed to be logged:

| Fields Permitted per Policy | Fields to Avoid or Strictly Control |
|---|---|
| Approved flow names, state IDs, event names from fixed lists | Full request bodies or models |
| Processing outcome, normalized exception type | Exception messages that may contain user data |
| Processing duration, internal correlation ID | Passwords, OTPs, CVVs, access/refresh tokens |
| Pseudonymized business IDs or non-privileged reference codes | Document numbers, account numbers, or full payment details |
| Error codes and application version | Cookies, `Authorization` headers, session IDs, and execution keys |

Flow IDs and state IDs are useful for diagnostics, but should never embed usernames, emails, personally identifying order numbers, or secrets. Event names should come from application-defined sets rather than logging arbitrary client-sent strings.

Example allowlist-based logging:

~~~java
logger.info(
        "flow_transition flow={} state={} event={} outcome={} correlationId={}",
        safeFlowId,
        safeStateId,
        knownEventName,
        outcome,
        correlationId);
~~~

`safeFlowId`, `safeStateId`, and `knownEventName` must come from controlled metadata, never raw untrusted request strings. `correlationId` is an internal tracing ID carrying no flow-continuation authority. Never pass entire DTOs or scopes as logger arguments.

When logging errors:

~~~java
logger.error(
        "flow_action_failed flow={} state={} errorType={} correlationId={}",
        safeFlowId,
        safeStateId,
        exception.getClass().getSimpleName(),
        correlationId);
~~~

This snippet logs only the exception type. When full stack traces are needed, route details to a restricted diagnostic system with proper access control, redaction, retention, and auditing. Exception messages or stack traces can contain SQL, paths, input values, or sensitive data; never send them automatically to broadly accessible logs.

## 8. Redaction, Masking, and Pseudonymization

These three techniques serve distinct purposes:

- **Masking** hides part of a value for display, such as showing only the last four characters of a reference code. Masking does not remove the original data from the object.
- **Redaction** removes a field or replaces content with placeholders before logging or exporting data.
- **Pseudonymization** replaces direct identifiers with substitute codes; re-identification remains possible if mapping tables or keys exist.

Never treat masking as storage protection. If a DTO still holds the full account number and only the view masks it, snapshots or object-dump logs can still expose the raw value. Strip sensitive fields from DTOs before placing them in scope.

When logging an identifier to correlate events, use internal reference codes or pseudonymous identifiers. If hashing, watch out for low-entropy inputs; plain hashes of emails or phone numbers can be dictionary-attacked. Use HMAC with a separately managed key when a stable identifier is needed without exposing raw values.

Redaction should occur before data reaches log appenders, trace exporters, or analytics pipelines. Filtering only in the dashboard UI is too late because raw records are already stored.

## 9. Encryption, Authorization, and Retention Limits

If sensitive data genuinely must be stored on the backend, protect it both in transit and at rest:

- Use TLS for requests and connections to storage systems.
- Encrypt sensitive data at rest using platform-supported mechanisms.
- Manage keys in a secret manager or KMS; never store keys alongside snapshot files or repositories.
- Restrict read/write permissions by service account and operational role.
- Audit reads and modifications of highly sensitive data.
- Define TTLs and deletion procedures across storage, caches, snapshots, logs, and backups.

Encryption does not stop an application holding decryption rights from writing plaintext into logs. Thus, allowlist logging and data-flow controls remain essential.

Flow execution timeouts and session timeouts do not automatically purge data copies everywhere. Snapshots, backups, logs, caches, and external stores each have their own lifecycles. Define expiration windows per tier, deletion processes for expired records, and backup handling per retention policy.

When a user logs out, invalidate the session per the application's security configuration. Session cookies should use appropriate attributes such as `Secure`, `HttpOnly`, and `SameSite` matching the authentication flow. Upon successful login or privilege changes, enforce session management policies to mitigate session fixation. These controls complement minimizing data in scope.

## 10. Avoiding Leaks via URLs, Exceptions, and UI

Sensitive data can leak even when outside `flowScope`:

- Query strings can remain in browser history, access logs, proxy logs, and `Referer` headers.
- Redirect URLs can accidentally carry tokens or personal data.
- Error pages can render exception messages, stack traces, or binding inputs.
- Hidden fields remain client-controlled and can be read or modified.
- HTML source and JavaScript state can embed values the user does not need to see.
- Framework debug logs can record request parameters or models if configured too broadly.

Never pass passwords, OTPs, access tokens, or reset tokens in URLs. Never treat hidden inputs as secret storage. Sensitive data should travel over proper channels, be validated, and be processed immediately on the server.

If a value is returned to a view, display only the portion the user needs to confirm. Never place an entire object into the model when the template only needs a label. For binding errors, show normalized error messages rather than echoing back sensitive rejected inputs.

## 11. Re-Checking Authorization on Every Data Read

Storing an ID in `flowScope` does not grant the user permanent access to that record. Permissions can be revoked, records can change owners, or statuses can change between steps.

When a service loads data by reference, it must:

1. Identify the current user from the trusted security context.
2. Load the record by ID or handle.
3. Verify access permissions and tenant scope.
4. Verify current business status.
5. Return only a DTO containing fields needed for the current state.
6. Re-check before writes or actions with side effects.

Never use a form-submitted `ownerId` as the sole basis for authorization. Ownership must come from the record or server-side security context. Never skip permission checks in later steps merely because the flow authenticated the user at the start.

## 12. Testing for Sensitive Data in Scopes, Snapshots, and Logs

Tests must confirm secrets never enter disallowed locations, not merely verify that a view masks data.

| Scenario | How to Test | Expected Result |
|---|---|---|
| Form receives auth data | Inspect model and scope after binding | Retains minimal state only; no raw secrets kept |
| Flow creates snapshot/continuation | Inspect persisted data per repository config | No unnecessary secrets in object graph |
| Flow transitions into subflow | Inspect inputs/outputs and `conversationScope` | Shares only permitted data |
| Transition logging | Capture logs during test | Contains no request bodies, cookies, tokens, or sensitive data |
| Exception containing input data | Inspect logs and responses | User receives safe message; logs follow redaction rules |
| Client tampers with reference | Call service with another user's ID | Authorization denies access |
| Expired execution | Resume using old execution key | Never restores another user's data |
| Temporary data exceeds TTL | Run cleanup or query storage | Expired records deleted or invalidated per policy |
| Session replication/backup | Inspect config and test records in controlled environment | Snapshots and backups protected with clear retention |

You can use a synthetic sentinel string, such as `SECRET-SHOULD-NOT-APPEAR`, in tests to assert that value never surfaces in captured logs or snapshot tests. Use synthetic dummy data only—never use production secrets in tests.

Tests should also confirm that masking applies only to presentation while sensitive fields are absent from DTOs/scopes when unneeded. A UI test showing only the last four characters does not prove snapshots lack the full value.

## 13. Common Design Mistakes

| Practice | Risk | Adjustment |
|---|---|---|
| Storing full entities or requests in `flowScope` | Snapshots and logs may pull in sensitive fields | Use small DTOs keeping only required fields |
| Assuming `flowScope` is never persisted | Data may live in sessions, snapshots, or repositories | Inspect execution storage config and design assuming data may be persisted |
| Masking data only in the UI | Raw values remain in models and snapshots | Remove sensitive fields from DTOs before binding or storing |
| Logging entire `flowScope` for debugging | Logs become a replica of user data | Log via allowlist and reference codes |
| Logging execution keys | Can expose ability to resume flows | Mask or omit from logs |
| Putting tokens in `flashScope` for next step | Tokens may appear in sessions, views, or snapshots | Keep in backend services/vaults and pass only references |
| Checking permissions only at first step | Permissions may change before final action | Re-check permissions on every read or write |
| Relying solely on session timeout to delete data | Snapshots, logs, and backups may outlive sessions | Define independent retention and cleanup per store |

## 14. Secure Flow Design Process

When building or auditing a flow handling sensitive data, proceed in order:

1. Inventory all fields received, created, re-read, and logged in each state.
2. Classify data by sensitivity level and define its purpose.
3. Strip unnecessary fields; replace full data with IDs, summaries, or time-limited references.
4. Restrict binders so clients can update only permitted fields.
5. Choose the shortest viable scope lifecycle and share data with subflows only when needed.
6. Audit the execution repository, snapshots, session replication, caches, and backups.
7. Design allowlist logging; mask or omit capability-bearing identifiers.
8. Protect storage with encryption, access control, auditing, and retention policies.
9. Re-verify authorization and data state every time a service dereferences an ID.
10. Write tests scanning for sentinels in scopes, snapshots, and logs, and test flow expiration and cleanup.

A well-designed flow lets the engineering team answer clearly: what data is kept, who can read it, how long it lives, where it is stored, and how it is deleted. If you cannot answer these questions, shrink the model data and clarify storage responsibilities before expanding the flow.

## Conclusion

Scopes, execution snapshots, sessions, and logs can all become unintended stores of sensitive data. The most important safeguard is retaining only the data necessary for the journey: compact DTOs, IDs, and time-limited references. Authentication secrets and full payment details should be handled by dedicated components rather than passing through states that do not need them.

Combining data minimization with restricted binders, authorization on every access, allowlist logging, encryption, retention policies, and leak tests enables flows to span multiple requests while sharply reducing exposure across scopes, snapshots, and observability systems.
