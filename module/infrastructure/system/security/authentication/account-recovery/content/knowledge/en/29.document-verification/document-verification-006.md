# Document verification vendor

A document verification vendor provides technology or operational services to capture, inspect identity documents, and return evidence about identity. In an account recovery flow, this service can assist users who have lost their password, MFA, passkey, or authentication device. However, a passing identity verification result is only an input to the system's recovery decision.

This lesson focuses on how to define vendor responsibilities, select suitable capabilities, and integrate results into a secure recovery flow. The data models, states, and policies below are illustrative designs for a recovery system, not a universal protocol or a feature guarantee across all vendors.

## 1. Distinguish verified identity from account ownership

Three independent questions must be answered:

1. **Is the document trustworthy?** For example: is the document type supported, is the data consistent, and are there signs of tampering?
2. **Is the person performing the flow connected to the document?** Depending on the product and configuration, this may require face matching, presence checks, or operator review.
3. **Does that identity have recovery rights to the target account?** This is the responsibility of the platform owning the account.

A vendor can answer the first two questions well and still lack the data to answer the third. An attacker using their own genuine document can still pass identity verification. That does not grant them rights to change MFA on someone else's account.

For example, an account was created with an email address and has never had a verified legal identity. A recovery requester submits a document whose name matches the account's display name. Two matching names do not constitute sufficiently strong binding evidence: display names can be self-chosen, duplicated, or previously modified. The system needs another ownership-proof option or a dedicated review flow; it must never treat a display name as a previously verified identity.

If the account already has a previously verified identity profile, the system can match against that policy and trusted data source. Name changes, new documents, and spelling differences must be handled through an evidence-backed workflow. Never automatically overwrite old profiles with new data provided by the person currently requesting recovery.

## 2. Which parts can a vendor handle?

Service scope should be defined by specific capability rather than a generic label like "eKYC passed."

| Capability | Value in recovery | What to clarify |
| --- | --- | --- |
| Recognition and data extraction | Reduces manual entry, supports profile matching | Reading text accurately does not prove the document is genuine |
| Document checks | Detects certain signs of invalidity or forgery | Document types, versions, countries, and check limitations |
| Person-to-document matching | Adds evidence linking the person to the document photo | Capture conditions, error rates, handling of uncertain results |
| Presence and capture-source checks | Reduces some forms of screen display, replay, or media injection | Evaluated scenarios, SDK limits, and supported devices |
| Manual review | Handles difficult or exceptional cases | Staff access permissions, turnaround times, decision trails |
| Session and result management | Helps the app integrate an asynchronous workflow | Lookup APIs, webhooks, states, versioning, and traceability |

Do not assume a document check package includes every row in the table. A vendor offers multiple inspection configurations; a "successful" outcome must be interpreted according to the actual configuration executed.

A concrete example of a session model: Stripe Identity describes a `VerificationSession` to track the inspection flow and provide outcomes. Its documentation also notes that the client secret is sensitive data and must not be logged or placed in URLs. This is specific to Stripe's integration, not a mandatory field name for other vendors. [Stripe Verification Sessions documentation](https://docs.stripe.com/identity/verification-sessions).

## 3. Define requirements before comparing providers

Before viewing demos, product and security teams need to align on these questions:

- Which loss-of-access scenarios are permitted to use document verification?
- Does the target account already have a trusted identity profile for comparison?
- Which documents, languages, and devices do the user groups rely on?
- How sensitive are post-recovery actions: setting a password, removing MFA, adding a passkey, or accessing assets?
- Which data is truly necessary to collect, and where may it be processed?
- When users lack a qualifying document or cannot capture photos, what is the accessible fallback?
- Who is responsible for handling appeals, suspected fraud, and vendor outages?

Do not require every user to submit documents simply because a service was purchased. Collecting more sensitive data adds cost and operational obligations without necessarily improving proof of account ownership.

A policy may prioritize recovery codes, still-signed-in devices, or sufficiently trusted backup factors first, considering documents only when appropriate for the account model. Route selection must be decided server-side per policy; requesters must not pick a weaker route to bypass controls.

## 4. Evaluate vendors using verifiable criteria

### 4.1. Set mandatory requirements before scoring

Mandatory requirements may include: support for target document groups, authenticated result notifications, separation of test and production environments, staff access controls, data deletion mechanisms, and outage fallback options.

If a mandatory requirement is unmet, low pricing or sleek UX cannot compensate for that gap. When a vendor lacks an adequate webhook mechanism, an option using only authenticated server-to-server APIs to poll results can be evaluated; unauthenticated notifications must never be treated as trusted results.

After mandatory criteria, score criteria such as coverage, UX, latency, exception-handling quality, integration ergonomics, and total cost. Weights must reflect the product's users and risks rather than copying vendor marketing materials.

### 4.2. Clarify denominators of metrics

| Metric | Alignment needed |
| --- | --- |
| False acceptance | Among identified invalid or fraudulent cases, how many were accepted |
| False rejection | Among identified legitimate users, how many were rejected |
| Completion rate | Among those who started, how many finished; separate drop-offs from failed checks |
| Time to result | Measured from which milestone, and does it include retakes and manual review |
| Manual review rate | How many sessions require human review and how long queues back up |
| Cost per successful recovery | Includes failed sessions, retries, support, and related operations |

A single blended "accuracy" figure does not reveal whether the system mistakenly accepts fraudsters or blocks legitimate users. Evaluation samples must reflect real documents, lighting conditions, cameras, languages, and accessibility needs. Low-sample segments must be marked as insufficient evidence rather than drawing firm conclusions from flattering percentages.

Notably, vendor pass rate differs from legitimate account-owner recovery rate. Operations teams must track post-recovery complaints and incidents to understand end-to-end flow outcomes. Measuring this must protect personal data and use authorized datasets.

### 4.3. Specify evidence and responsibilities in contracts

Identify who acts as data processor, which sub-processors may participate, which regions data may traverse, and which personnel can access it. Certification claims must be checked against exact service scope, validity periods, and supporting evidence; a certification alone does not guarantee the application's recovery flow is secure.

Clarify incident notification mechanisms, algorithm or configuration changes, API versioning changes, investigation support, data export, and contract termination. Retention periods and legal requirements must be determined by deployment context rather than using a fixed day count as a universal rule.

## 5. Choose capture integration mode and define trust boundaries

Architecturally, three integration patterns are common:

| Capture approach | Potential benefits | Responsibilities to evaluate |
| --- | --- | --- |
| Vendor-hosted capture page | Reduces UI and image processing inside the app | Correct domain redirects, session binding, user notices, customization limits |
| In-app embedded SDK | Seamless experience, guided capture workflow | Camera permissions, SDK behavior, dependency versions, outbound data |
| App receives files and calls API | Full control over UI and data flow | Untrusted file intake, image storage, access control, copy lifecycle |

A hosted page does not eliminate the platform's data-governance responsibilities. An SDK also does not turn the user's device into a fully trusted environment. In all three modes, the recovery decision stays on the platform's server.

Minimum boundaries requiring protection include browser to recovery backend, backend to vendor API, webhooks to event receiver, and vendor admin portal to operations staff. Privileged API keys and webhook verification secrets are managed server-side, separated by environment and permission scope. Frontend tokens hold only the minimum privileges needed for a specific session.

## 6. Illustrative integration flow

```mermaid
sequenceDiagram
    participant U as Requester
    participant R as Recovery Backend
    participant V as Vendor
    participant P as Recovery Decision Engine
    U->>R: Open recovery request
    R->>R: Check eligibility, abuse controls
    R->>V: Create session with server key
    V-->>R: Session ID and capture start info
    R->>R: Persist session binding to current request
    R-->>U: Scoped permission to start session
    U->>V: Provide evidence per workflow
    V-->>R: Asynchronous result notification
    R->>R: Authenticate, durably persist, deduplicate effects
    R->>V: Retrieve result via authenticated API
    V-->>R: Outcome and executed check configuration
    R->>P: Evidence plus account-binding data
    P-->>R: Wait, reject, review, or permit next step
    R-->>U: Recovery status from backend
```

### 6.1. Create the request first, then the vendor session

The backend must create an internal recovery request, determine the target account, and assess risk before opening a verification session. The requester's continuation session is a restricted recovery session, not a full login session.

Each vendor session creation needs a stable operation key to handle API timeouts. If the vendor supports idempotency, use it per their contract. When unsure whether a prior call succeeded, reconcile state; do not immediately spin up numerous new sessions and incur duplicate charges.

A design may allow only one active session per recovery attempt. Users needing a retake continue the current session when supported by the vendor and permitted by policy. When a replacement session is needed, the prior session must be marked invalidated for the internal request.

### 6.2. Persist bindings server-side

Illustrative minimal attributes:

```text
VerificationBinding
  recoveryRequestId
  recoveryAttemptVersion
  accountId
  vendorName
  vendorTenantId
  environment
  vendorSessionId
  expectedVerificationProfile
  createdAt
  expiresAt
  bindingState
```

`vendorSessionId` must resolve back to the server-created binding. Never read `accountId` from a redirect query string or an arbitrary frontend-submitted field and update that account directly.

`recoveryAttemptVersion` distinguishes the current attempt from cancelled or superseded ones. `expectedVerificationProfile` helps catch missing mandatory checks or misapplied configurations. `vendorTenantId` and `environment` prevent results from other tenants or sandboxes from entering production flows.

References sent to the vendor should be opaque identifiers carrying only necessary data. Having a metadata field does not mean you should stuff emails, document numbers, or full account profiles into it.

### 6.3. Never treat the return page as proof of completion

Users can return to the app while the vendor is still processing, close the tab, or alter the URL. A parameter like `verified=true` is purely client-side data.

The return page must query the backend for the status of the recovery request bound to the requester's restricted session. Redirects serve UX only. The platform needs an authoritative server-side result source to decide next steps.

Stripe describes identity verification as an asynchronous workflow with status-change events and webhooks for applications to receive results. In concrete integrations, use the exact state and event names of the API version in use. [Stripe handle verification outcomes documentation](https://docs.stripe.com/identity/handle-verification-outcomes).

## 7. Ingest webhooks without opening wrong authorization paths

Webhooks travel across the network and must be authenticated per the vendor's mechanism. A valid signature confirms origin under that mechanism; it does not prove the recovery request is still valid or the identity matches the target account.

The ingestion pipeline should perform the following:

1. Bound request size and processing resources; preserve raw payloads if the signature protocol requires it.
2. Verify signatures, keys, timestamps, and replay-protection conditions per vendor documentation. Never invent header names or algorithms instead of the real protocol.
3. Verify event type, environment, and tenant; resolve the session via internal bindings.
4. Persist authenticated events in a durable inbox with a unique key, such as `(vendor, tenant, environment, eventId)`.
5. Acknowledge success only after durable persistence or confirming a duplicate event is already saved. If persistence fails, respond per the retry contract rather than silently dropping the outcome.
6. Run business processing via internal workers and reconciliation; never remove MFA directly inside the webhook endpoint.

Verifying with raw input bytes intact is an explicit requirement in many signing protocols. For example, Stripe's documentation requires passing the raw request body, `Stripe-Signature` header value, and endpoint secret into the verification function. Never parse JSON and re-serialize it before verifying signatures. [Stripe manage webhook endpoints documentation](https://docs.stripe.com/events/manage-webhook-endpoints).

### 7.1. Separate event ingestion from evidence application

The pseudocode below illustrates responsibility boundaries, not runnable code against a specific SDK:

```text
receiveWebhook(rawBody, headers):
    event = vendorAdapter.verifyAndDecode(rawBody, headers)
    require event.type is supported
    require event.environment and event.tenant are expected

    transaction:
        insert inbox(event.key, minimizedEventData)
            with uniqueness constraint on event.key
        # If duplicate, preserve the already stored event.
    acknowledge according to vendor contract

processInbox(eventKey):
    event = inbox.load(eventKey)
    binding = bindings.findByVendorSession(event.sessionId)
    if binding is absent:
        record restricted diagnostic; stop

    result = vendorAdapter.retrieveResult(binding.vendorSessionId)

    transaction:
        lock current recovery request and binding
        require binding still belongs to current request and attempt
        require request is active and binding has not expired
        require result matches tenant, environment and expected profile
        apply result only if its version/state transition is acceptable
        record normalized evidence and its provenance
        enqueue recovery policy evaluation in a transactional outbox
        mark inbox item processed
```

API retrieval runs outside the long transaction; internal state must then be re-checked inside the transaction because the user might cancel the request during the network call. If processing fails, the event remains for retry. Writing evidence, marking processed, and enqueueing the outbox must be consistent to prevent lost work or duplicate application.

Re-fetching via API is a design choice in this example to retrieve authoritative server state. If a vendor uses a different event contract, the adapter must clarify the canonical result source, versioning rules, and update handling. Do not assume every API returns the latest state immediately after a webhook.

### 7.2. Handle duplicates, late arrivals, and out-of-order events

The same event may arrive multiple times, two distinct events may arrive for one session, or an old result may arrive after request cancellation. Never rely on arrival order as the sole business ordering.

Persona documents that webhook delivery order may differ from event creation order and that retries occur. Thus, integrations with this service must account for duplicate and out-of-order events; other vendors must be checked against their own contracts. [Persona webhooks documentation](https://docs.withpersona.com/webhooks).

Beyond deduplicating by event ID, request state and grant issuance must also be idempotent. Two events with different IDs must still never issue two recovery grants. Late passing events may be logged for audit per policy, but must not reopen an expired or cancelled request.

## 8. Normalize outcomes while preserving meaning

An adapter can translate vendor outcomes into internal evidence statuses:

| Illustrative internal status | Meaning | Recovery behavior |
| --- | --- | --- |
| `PENDING` | Full result not yet available | Continue waiting within allowed deadline |
| `ACTION_REQUIRED` | Additional info or retake needed | Guide within retry limits |
| `PASSED` | Required checks satisfied | Forward evidence to decision engine |
| `FAILED` | Failed executed checks | Handle per reason and policy |
| `REVIEW_REQUIRED` | Result insufficient for automated decision | Route to appropriate review workflow |
| `UNAVAILABLE` | Undetermined due to technical issue | Keep request unapproved |

These statuses are application-defined; do not map by similar-sounding names and assume identical semantics. In particular, "submitted," "processing complete," or HTTP `200` does not mean the document passed verification.

Evidence records should retain inspection timestamp, vendor session, configuration ID, relevant API or policy version, executed check groups, and normalized reason codes. Copying all biometric data or document contents is unnecessary to prove a decision occurred.

Scores across two vendors may differ in scale, calibration dataset, and meaning. Never apply a threshold from vendor A to vendor B simply because both return 0 to 100. Use evaluated, versioned mappings; when data is missing, fall back to an insufficient-evidence status.

## 9. From evidence to recovery decision

An illustrative reasoning model is:

```text
Eligible to proceed =
    vendor evidence satisfies exact required checks
    AND trusted identity binding to account
    AND request and attempt remain active
    AND current risk policy permits
```

This expression clarifies control gates; it is not a universal scoring formula for every system.

For example, a user has a valid document matching an old profile, yet the account just received a recovery-email change request from an unfamiliar device. The decision engine may require a waiting period, notifications to previously established channels, or authorized human review. A support agent must not bypass those gates simply because the vendor dashboard shows green.

If eligible, the system may issue a **purpose-scoped recovery grant**, short-lived and single-use. The grant must bind to the request, account, valid continuation session, and permitted action, such as setting up a new authentication factor. Vendor session IDs or result screenshots never act as recovery tokens.

Grant consumption and factor changes must be atomic or equivalent to prevent two requests from using one privilege. Recovery policies must also handle old sessions, refresh tokens, existing recovery tokens, and security notifications. Vendor signals should never directly open a full login session or automatically strip all authentication factors.

## 10. Minimize sensitive data and access rights

Map data across both the primary path and copies: on-device photos, payloads sent to the vendor, webhook results, inboxes, log systems, support tools, dashboard exports, and backups. Do not inspect only the primary business database.

Design choices to consider include:

- Collect only the information needed for recovery and explain this to users beforehand.
- Prefer excluding document photos, facial photos, full document numbers, or client tokens from logs, analytics, and support tickets.
- Where sensitive data must be stored, isolate storage, encrypt, restrict access, and enforce appropriate retention periods per data type.
- Configure minimal webhook payloads if supported by the vendor; stored event data also needs a lifecycle.
- Grant admin portal access by role, protect staff accounts, and monitor access or exports.
- Clarify how deletion requests propagate to the vendor, sub-processors, and contractual copies.

Standard hashes of document numbers with guessable domains do not render that data anonymous. If a matching index is needed, assess the threat model, key management, and intended purpose; continue governing the data at an appropriate sensitivity level.

Retention for raw images can differ from retention for minimized decision trails. A design must define which evidence suffices to handle disputes after images are deleted, rather than keeping images indefinitely for investigative convenience.

## 11. Operating when vendors fail or require replacement

### 11.1. Outages never become bypass privileges

Timeouts, API errors, rate limits, or delayed webhooks must lead to a pending or indeterminate state. Never treat "no document errors observed" as "valid document," and never downgrade to secret-question verification merely because a vendor is down.

Implement staged timeouts, bounded retries with backoff, circuit breakers for prolonged outages, reconciliation for stuck sessions, and clear user messaging. Retries must account for cost, vendor rate limits, and prior call status.

If an alternative support branch exists, it must be designed and approved under its own risk model. Operations staff must not invent ad-hoc exceptions during an outage. Users unable to use documents need an accessible path, yet that path must still prove account ownership.

### 11.2. Monitor end-to-end flow signals

Useful metrics include time-to-result, API error rates, unauthenticated webhook rates, inbox backlog, expired sessions, attempts per request, manual review rates, and post-recovery complaints. Dashboards should slice by environment and appropriate user cohorts while preventing analytics data from exposing identities.

Rate limits should consider multiple dimensions such as account, request, session, and access source. IP-only limits affect users sharing networks; account-only limits can be abused to disrupt victims. Collecting additional anti-abuse signals also requires clear purpose and retention limits.

### 11.3. Prepare for provider switching

Adapters decouple vendor protocols from the decision engine, but do not guarantee drop-in equivalence. Switching vendors requires re-evaluating status semantics, mandatory checks, document coverage, error rates, webhook behavior, and data handling.

Do not let requesters cycle through vendors to find the easiest one to pass. Attempt counts and provider selection must be governed at the recovery-request level. For in-flight sessions, define clear continuation or cancellation policies; outcomes from an old session must never inadvertently apply to a new one.

## 12. End-to-end decision example

A user loses the phone containing their MFA app and no longer has recovery codes. The account previously had a verified identity profile. The backend permits opening a document verification session after eligibility and abuse checks.

1. The system creates request `R1`, attempt `A1`, and persists vendor session `V1` bound to the account and required inspection profile.
2. The user completes the flow. The return page displays processing status based on backend state.
3. The vendor sends a passing notification. The backend authenticates it, persists to the inbox, and retrieves the result per server protocol.
4. The processor confirms `R1/A1/V1` remains valid, checks ran under the right configuration, and the identity links reliably to the prior profile.
5. The decision engine evaluates risk and additional safeguards. Only when all conditions pass does the backend grant scoped permission to enroll a new factor.
6. After that permission is successfully consumed, the system handles sessions per policy and sends security notifications via appropriate pre-established channels.

If the user cancelled `R1` before step 3, a passing webhook arriving later does not reopen the request. If the document is genuine yet fails trusted identity binding, no recovery privilege is granted. If the vendor suffers an outage, the request remains in an insufficient-evidence state. These outcomes reflect the vendor's true role: providing specialized evidence inside a workflow where the platform retains responsibility for account recovery authorization.