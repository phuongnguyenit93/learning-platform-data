# Third-party integration security — Security requirements for third-party integrations

## 1. Objective and scope

A third-party integration opens new paths for data, access privileges, and business decisions. An application may send customer data to a support service, call a payment provider, receive webhooks, or let a partner read data via APIs. Each path establishes a trust relationship that must be bounded and verified.

In the **Communication security** chapter, this lesson focuses on turning information security objectives and threat models into concrete security requirements for integration paths. The needed output is a specification that architecture, engineering, QA, and operations teams can all share: who may communicate, what data may be sent, which actions are allowed, how compliance is tested, and how the system responds when trust no longer holds.

After this lesson, learners will be able to:

- Identify assets, communication directions, and trust boundaries of an integration.
- Write requirements for authentication, authorization, data protection, logging, and recovery.
- Link each requirement to risks, enforcement components, and testing criteria.
- Define evidence needed before promoting an integration to operations and when changing providers.

Numbers in examples are **assumptions of an illustrative system**, requiring adjustment to real risk levels, contracts, and provider behavior. They are not mandatory thresholds for every system.

## 2. Viewing integrations as a chain of trust decisions

### 2.1. Distinguishing communication directions

| Integration direction | Example | Primary security questions |
|---|---|---|
| System calls outbound | Backend calls payment API | Is it connecting to the right provider? Is it sending excess data or privileges? |
| External system calls inbound | Provider sends webhook | Who created the message? Was it tampered with, replayed, or processed twice? |
| Partner consumes system API | Shipping carrier fetches order list | Which objects and which tenants may the partner read? |
| User delegates via provider | Linking an external service account | Are granted permissions scoped to the right purpose, duration, and account owner? |
| In-process library or SDK | SDK emits telemetry | Which app data, secrets, and networks can that code reach? |

A valid API key proves only that the caller holds that credential. It does not prove the caller is allowed to modify a specific order. TLS protects the connection, yet a response arriving over TLS can still carry bad data, excess fields, or dangerous values when used by the application.

An in-process SDK can also exercise the application's own privileges. Safe-communication requirements must therefore pair with dependency review, data minimization, and egress control; checking only the provider's URL is insufficient.

### 2.2. Running example: payment integration

Suppose a commerce platform calls provider PayPartner to create a payment session. PayPartner sends a webhook when payment succeeds. The system persists order status and may send selected details to a customer-support service.

Critical assets include:

- Credentials for payment creation and refunds.
- Order IDs, amounts, currencies, tenants, and payment status.
- Shared customer data.
- Ability to verify message validity and process each business effect only the permitted number of times.
- Logs sufficient for investigation without exposing secrets or personal data.

Trust boundaries lie between users and backend, backend and PayPartner, PayPartner and webhook ingress, ingress and internal queues, as well as across tenants.

```mermaid
flowchart LR
    U["User"] --> A["Backend and authorization checks"]
    A --> C["Integration adapter"]
    C --> E["Outbound connection controls"]
    E --> P["PayPartner"]
    P --> W["Webhook ingress: verification and schema checks"]
    W --> I["Durable inbox and deduplication"]
    I --> B["Business worker"]
    B --> D["Orders DB"]
    C --> S["Secret manager"]
    W --> L["Sanitized audit logs"]
    B --> L
```

The diagram shows where controls sit. Every arrow still needs specifications for identity, protocol, data, permissions, and failure behavior.

### 2.3. From threats to requirements

| Threat | Impact | Requirement to form |
|---|---|---|
| Attacker forges "paid" webhook | Fulfilling orders without payment | Authenticate message, verify transaction linkage, allow only valid state transitions |
| Credentials extracted from logs | Unauthorized reads or business calls | Never log secrets; bound scope; verifiable rotation and revocation |
| One tenant uses another tenant's transaction ID | Cross-tenant data exposure or mutation | Map principals and objects from trusted server-side data |
| Same event delivered multiple times | Duplicate refunds or fulfillments | Event deduplication and idempotent business effects |
| Provider returns a URL controlled by another party | SSRF, internal resource access | Bind target destinations and check every actual connection |
| Provider stops responding | Resource exhaustion and cascading failures | Timeouts, concurrency caps, budgeted retries, and reconciliation |
| Provider account compromised | Bad data accepted despite valid signatures | Business invariant checks, blast-radius limits, and kill-switch capability |

The final row is especially important: successful authentication does not mean all authenticated content is safe or business-valid.

## 3. Structure of a verifiable requirement

Saying "the integration must be secure" tells nobody what to build or test. A good requirement should state:

1. **ID and risk:** which threat the requirement addresses.
2. **Principal, object, and conditions:** who acts, on which data, over which communication path.
3. **Mandatory behavior:** what must be done and what must be rejected.
4. **Measurable bounds:** time, size, permissions, or processing counts.
5. **Enforcement point:** adapter, gateway, worker, DB, or provider configuration.
6. **Acceptance criteria and evidence:** test scenarios, configs, logs, or drill results.
7. **Owner:** team responsible for implementation, change approval, and incident handling.

Example:

> **TP-WH-01:** For every payment-status-changing webhook, ingress must verify the signature under the PayPartner contract over the exact specified byte sequence before recording the event for business processing. Messages missing signatures, failing signatures, or using unaccepted keys must be rejected and produce no order state changes.

Acceptance criteria include altering one body byte, changing a signed timestamp, omitting a required header, and using a revoked key. For each case, inspect both the ingress response and the absence of business side effects. Seeing HTTP 4xx alone does not prove downstream workers did not process the data.

Another example:

> **TP-AUTHZ-01:** Credentials used for payment-session creation must hold only permissions needed for that function. The backend must not use refund-capable credentials on the session-creation path. Evidence includes provider-side permission configs and test calls attempting out-of-scope operations using that credential.

If the provider does not support fine-grained permission splitting, document the limitation, assess residual risk, and identify compensating controls. Never mark "least privilege applied" when no enforcement mechanism exists.

## 4. Specifying requirements layer by layer

### 4.1. Communication targets and transport protection

For the example's server-to-server integration, specifications must require:

- Use HTTPS under organization-approved TLS policy; verify certificate chains and hostnames via platform mechanisms.
- No certificate-verification bypass flags in deployment configs. Connections with invalid certificates must fail.
- Each integration maintains a configured, change-controlled target list: scheme, hostname, port, and where needed, path or API group.
- Never forward credentials or sensitive headers automatically to new redirect targets. Permit redirects only when explicitly specified and new targets pass full validation.
- URLs from users, webhooks, or partner responses must never be dialed directly by default.
- For features forced to fetch URLs, control real resolved network addresses across IPv4, IPv6, and redirects; block internal resources, loopback, link-local, or metadata services outside allowed scope.
- Enforce egress at the network layer or target-enforcing proxy so application checks are not the sole line of defense.

Checking URL strings prior to DNS resolution does not stop real destinations from changing. Designs must eliminate gaps between address validation and socket open while accounting for HTTP client DNS, proxy, and redirect behavior.

Test criteria should include disallowed hostnames, mismatched-hostname certificates, expired certificates, redirects to other targets, and internal address variants. Tests must execute through the real HTTP client and egress config used in deployment.

### 4.2. Identities, credentials, and permissions

Select mechanisms matching partner capabilities and trust models:

| Mechanism | What to specify | What it does NOT solve automatically |
|---|---|---|
| API key | Scope, storage, transport, rotation, and revocation | Per-object permissions or anti-replay for a business operation |
| OAuth 2.0 access token | Appropriate grant flow, scopes, lifetimes, and how resource servers verify tokens | Data correctness or business rights beyond defined scopes |
| mTLS | Certificate-bound identity, trust stores, key replacement, and revocation | Action permissions per tenant or object |
| Message signatures | Algorithms, keys, signed scope, timestamps, and replay handling | Content confidentiality or compromised signers |

In the payment example:

- Secrets reside in a secret manager granted only to needed workloads; never embed in source code, frontends, build images, or logs.
- Separate credentials by environment and function where supported by the provider. Test credentials must never access live data.
- Never put secrets in query strings since URLs are logged across many intermediaries.
- Workload secret-read permissions must be checked independently of the credential's API permissions.
- Maintain proactive rotation and emergency revocation workflows; test both that new keys work and old keys fail past cutover.
- Never let credential loading or verification failures switch the system into an auth-bypass mode.

If a resource server accepts JWT access tokens, specify accepted algorithms, trusted key sources, issuer, audience, expiration, and scopes. For opaque tokens, define verification or introspection mechanisms. Never assume all access tokens are JWTs, and never substitute "decode payload" for verification.

For user account-linking flows, requirements must add binding the authorization session to the initiating user, callback validation, account-swap prevention, and revocation handling. Browser-supplied parameters must never dictate which internal tenant or account receives the link.

### 4.3. Authorization and business constraints

Authorization requirements must exist per operation, even when APIs sit behind gateways or webhooks carry valid signatures.

For a "payment succeeded" event, the backend must verify:

- The external transaction ID maps to a payment request created by the system.
- The merchant or provider account matches the active integration configuration.
- The order belongs to the tenant derived from server-side mapping.
- Amount, currency, and business-deciding attributes match stored records.
- Event type and state transition lie within the permitted set.
- Late or out-of-order events never regress state to an invalid step.

Never use `tenantId`, `role`, or permissions from a payload directly to establish internal context. Such fields may be used only after reconciliation against trusted sources and integration contracts.

For example, a validly signed webhook whose amount differs from the order must enter an exception workflow for reconciliation rather than silently altering the order amount to match. A "paid" status on a browser redirect page likewise never suffices as proof of payment.

### 4.4. Data contracts and sharing minimization

Every integration needs a data contract documenting at least:

| Item | Example specification |
|---|---|
| Purpose | Create payment sessions and receive outcomes |
| Sent fields | Reference ID, amount, currency; include customer fields only if business-required |
| Classification | Public, internal, personal data, secret |
| Prohibited fields | Passwords, internal access tokens, out-of-scope transaction data |
| Storage | Where stored, who may access, retention, and deletion verification |
| Onward sharing | Which subprocessors may receive data and under what conditions |
| Versioning | Schemas, compatible changes, and migration windows |
| Termination | Revoking access, disposing retained data, and completion evidence |

Partner inputs must be validated for type, length, size, value set, and schema structure. Unknown-field policy must be clear: safely ignore fields not affecting business logic, or reject when strict schemas apply. Avoid mass-binding full payloads directly into domain objects carrying privilege or sensitive-state fields.

In-transit protection must pair with limits on post-receipt data storage: databases, queues, dead-letter queues, tracing tools, backups, and customer-support systems. If webhook bodies must be saved for investigation, specify read access, encryption at rest, retention, and deletion.

Provider commitments on storage or deletion need appropriate evidence and review owners. An adapter unit test does not prove a provider deleted data inside their own systems.

## 5. Webhooks: message authentication and effect control

### 5.1. Specify verification before writing code

One signing formula never fits all providers. Contracts must pin down:

- Algorithm, signature format, and key selection.
- Signed message scope: raw body, timestamp, request target, or other fields.
- Concatenation rules, encoding, and canonicalization if any.
- Fields requiring integrity protection—especially event ID, tenant/merchant, amount, and timestamps.
- How message freshness is checked and retries handled.
- Key rotation, dual-acceptance windows, and revocation on key exposure.

If the contract signs raw body bytes, ingress must preserve those exact bytes. Parsing JSON and re-serializing can change whitespace, field order, or character escaping, breaking verification. Middleware that decompresses or transforms bodies must also be accounted for in the contract.

For HMAC, use reputable cryptographic libraries and proper constant-time comparison. Webhook signing secrets must be scoped and managed independently. IP allowlists may supplement when appropriate, yet never replace message signatures.

### 5.2. Replay and duplicate deliveries are related problems

**Replay** is re-sending captured messages to cause unauthorized effects. **Duplicate delivery** also happens in normal operations when providers miss responses or retry.

Therefore, combine:

1. Origin and integrity verification.
2. Freshness checks using signed timing data, if supported by the protocol.
3. Deduplication using stable event IDs bound to origin and integration account.
4. Safe idempotent business handling when re-running after errors.

For example, a contract may allow up to 5 minutes of clock skew if the provider mints a fresh timestamp and signature per send. If the provider keeps the original timestamp across retries spanning hours, a 5-minute threshold drops valid notifications. Clarify that behavior before locking requirements; never strip freshness checks simply upon seeing failed retries.

Deduplication retention must cover the agreed retry window plus needed recovery margins. For sensitive operations, business markers such as "this transaction was already refunded" may need to outlive event-dedup records.

The example's deduplication key is `(provider, integrationAccountId, eventId)`. The integration account must come from trusted configuration and authentication rather than solely from an arbitrary body field.

### 5.3. Durable intake flow

The pseudocode below illustrates responsibilities; exact signing protocol details must come from the verified integration contract:

```text
receiveWebhook(request):
    enforceBodySizeAndAdmissionLimits(request)
    rawBody = readBoundedRawBody(request)

    integration = resolveConfiguredIntegration(request.endpoint)
    verifyRequiredSignature(integration, request.headers, rawBody)
    verifyFreshnessAccordingToProviderContract(request.headers, rawBody)

    event = parseAndValidateSchema(rawBody)
    verifyProviderAccountBinding(integration, event)

    key = (integration.provider, integration.accountId, event.id)

    transaction:
        insertInboxIfAbsent(key, event, processingState = RECEIVED)
        # Unique constraint stops two concurrent requests from inserting twice.

    return providerCompatibleAcknowledgement()
    # Acknowledge success only after the inbox commits durably.

processInboxRecord(record):
    transaction:
        lockOrClaimForProcessing(record)
        if record.state == COMPLETED:
            return
        resolveInternalOrderFromTrustedMapping(record)
        verifyAmountCurrencyTenantAndAllowedTransition(record)
        applyBusinessChangesIdempotently(record)
        markRecordCompleted(record)
        appendOutboxIfExternalSideEffectNeeded(record)
```

Never mark an event "processed" before business changes persist successfully. If a worker dies mid-flight, received records must retry based on durable state.

When the effect is an outbound call, a database transaction cannot automatically make an HTTP call and local updates atomic. Use outboxes, target-side idempotency keys, and reconciliation. Never promise "exactly once" solely because the inbox has a unique constraint.

For duplicates already persisted durably, ingress may return an appropriate acknowledgement without creating further effects. If inbox persistence failed, responses must follow contract so the provider retries; never return success and silently drop events.

## 6. Fault tolerance, logging, and response

### 6.1. Fault limits and reconciliation

Recovery requirements must distinguish communication errors from unknown business outcomes.

For instance, a timeout while creating a payment does not prove the provider did not create the transaction. Retrying with a new idempotency key could create a second payment. Proper requirements maintain one stable key for the same logical operation within the provider's contract, store internal mappings, and query or reconcile when outcomes are unclear.

Illustrative limits:

| Component | Example requirement | Evidence |
|---|---|---|
| Session-creation call | 5s total deadline covering connect and response read | Simulate slow connect/read and measure termination time |
| Automatic retries | Max 2 retries when error type and idempotency permit; backoff and jitter inside time budget | Verify call counts, idempotency keys, and total time |
| Webhook intake | Max 256 KiB body; zero unbounded memory allocation before verification | Send oversized bodies and measure resources |
| Async processing | Concurrency and queue caps per approved capacity | High-load tests verifying backpressure and zero loss of ACKed events |
| Unknown outcome | Do not mark order "paid"; transition to pending-reconciliation state | Simulate timeout after provider already accepted request |

Once retry budgets expire, stop retrying infinitely. Provide observable state, exception-handling paths, and reconciliation against provider data.

If using circuit breakers, define open, half-open, and close conditions while ensuring blocking new transactions never prevents reconciling old ones. Webhook rate limiting must prevent forged traffic from exhausting intake capacity for legitimate notifications. Separate quotas and admission policies per architecture.

### 6.2. Logs and alerts

Each critical event type needs an approved log schema. Example:

- Integration name, environment, operation type, and internal correlation ID.
- Authentication, authorization, schema-check, and business-handling outcomes.
- Event ID or reference controlled per data classification.
- Normalized error codes, attempt counts, and latency.
- Changes to target configs, permissions, credentials, or integration enable/disable state.

Never log access tokens, API keys, authentication signatures, or raw payloads containing sensitive data. Filtering rules must apply equally across HTTP client error logs, gateways, APMs, and tracing. Partner-supplied fields logged for diagnostics must be sanitized to avoid breaking log structure or enabling log injection.

Example measurable requirement:

> **TP-OBS-01:** If the invalid-signature webhook rate exceeds the approved threshold within the observation window, the system must emit an alert to the designated operations channel within the specified deadline. Alerts contain only sanitized metadata and sufficient correlation IDs to investigate.

Thresholds, windows, and deadlines must be populated with concrete values in project specifications. Tests must generate sufficient signal to confirm alerts actually reach recipients rather than merely checking for one log line.

### 6.3. Disabling integrations and safe recovery

When suspecting provider or credential compromise, the system must be able to:

1. Halt new operations or affected scopes under operator authorization.
2. Revoke credentials at the provider and update internal secrets.
3. Block business effects from the suspected source per response policy; data retained for investigation must be quarantined and access-controlled.
4. Scope affected timeframes, accounts, tenants, and transactions.
5. Reconcile state prior to re-enabling.
6. Replay valid records idempotently with full auditing.

A UI disable toggle is insufficient if workers still use old credentials or queues keep creating effects. Requirements must specify enforcement points, activation rights, and effective propagation times.

For instance, a 15-minute emergency revocation target must be demonstrated via drills measuring from decision time until old credentials can no longer execute operations. If the provider supports only longer revocation windows, document the limitation and practical mitigations.

## 7. Requirement – risk – test traceability matrix

An initial requirement set for the example can be expressed as follows. In implementation specifications, each row must add an owner and where evidence is stored.

| ID | Core requirement | Addressed risk | Enforcement point | Representative verification criteria |
|---|---|---|---|---|
| TP-NET-01 | Connect only to approved targets over verified TLS | Target spoofing, eavesdropping, SSRF | Adapter and egress | Unknown targets, bad certs, and unauthorized redirects all blocked |
| TP-ID-01 | Scoped, centrally managed credentials | Secret exposure, overly broad privileges | Secret manager and partner config | Unauthorized paths cannot read secrets; out-of-scope calls fail |
| TP-WH-01 | Verify signatures before admitting for processing | Forged or tampered webhooks | Webhook ingress | Altering body or signed fields creates zero processing records |
| TP-WH-02 | Verify freshness per contract | Replay of stale messages | Webhook ingress | Out-of-window messages follow policy; valid retries still succeed |
| TP-IDEM-01 | Deduplication and idempotent business handling | Duplicate effects on retries or crashes | Inbox, worker, and DB | Concurrent requests and post-crash reruns create only permitted effects |
| TP-AUTHZ-02 | Verify tenant, transaction, amount, and state | Object swapping, business tampering | Domain service | Validly signed webhook with mismatched linkage never updates order |
| TP-DATA-01 | Send and store only approved fields | Over-sharing, excess data retention | Adapter and storage | Inspect actual requests, logs, queues, and retention configs |
| TP-RES-01 | Timeouts, bounded retries, and reconciliation | Cascading errors, unknown transaction outcomes | Adapter and reconciliation worker | Post-acceptance timeout recovers without creating duplicate transactions |
| TP-OBS-01 | Filtered logs and addressed alerts | Missed attacks, secret leaks in logs | Observability pipeline | Alerts arrive; scanning test records reveals zero secrets |
| TP-IR-01 | Drilled revocation and integration kill switch | Continued exploitation after detection | Control plane and partner | Old credentials fail within target deadline; recovery reconciles state |

Traceability matrices expose requirements lacking enforcement points, enforcement points lacking evidence, or unaddressed risks. Checking "has security middleware" never substitutes for these verifications.

## 8. Embedding requirements into the development lifecycle

### 8.1. Before integrating

Profile the provider by criticality: ingested data, granted permissions, authentication mechanisms, operational dependencies, data export/deletion capabilities, and replaceability. Evidence must match each claim; independent audit reports do not replace testing APIs or reviewing the integration's own data contract.

From the threat model, select mandatory requirements and residual risks. If a requirement cannot yet be met, record exception scope, risk acceptor, expiration, and review conditions.

### 8.2. During design and development

Map requirement IDs to architectural components and work items. Lock down signing contracts, schemas, retries, and idempotency before building workers.

Distinguish three kinds of evidence:

- **Automated:** tests for authorization, tampered webhooks, deduplication, and zero secret leaks.
- **Configuration or live integration:** provider-side scopes, certificates, egress, and revocation procedures.
- **Operational or contractual:** incident notification SLAs, retention, data deletion, and recovery drills.

Mocks help test faults and error branches, yet do not prove the provider's sandbox or production matches assumptions. Verify critical behavior in appropriate environments with authorized test data.

### 8.3. Before release and upon changes

Release evidence packages should show which requirements passed, which tests ran, which configurations are active, and who owns residual risks.

Re-evaluate when changing endpoints, API versions, signing algorithms, scopes, SDKs, data stores, subprocessors, or retry behaviors. Even a seemingly minor change like body-parsing middleware can break signature verification.

When decommissioning an integration, revoke credentials and access, stop related jobs or subscriptions, dispose of retained data per agreement, and confirm zero unintended outbound calls remain. Retain required audit evidence under approved policy.

## 9. Practice exercise

Suppose a system adds an external notification-delivery service. The backend sends recipient addresses and content; the provider sends delivery-status webhooks.

Create a brief specification containing:

1. A data-flow diagram with at least three trust boundaries and a list of shared fields.
2. Five threats covering forged webhooks, credential exposure, duplicates, cross-tenant access, and provider outages.
3. Eight requirements with IDs, enforcement conditions, and measurable acceptance criteria.
4. A traceability matrix to architectural components and evidence.
5. Scenarios for credential revocation, reconciling unknown outcomes, and decommissioning the service.

Use these situations to self-check your specification:

- Valid signature yet event belongs to another integration account.
- Two identical webhooks arrive concurrently.
- Worker stops after persisting business changes yet before marking processing complete.
- Provider times out even though it accepted the notification send.
- HTTP client accidentally logs the entire request on error.
- A URL inside a response points to an internal address.
- Old key still works past the rotation cutoff time.

The specification achieves its goal when every situation maps to clear behavior, an enforcement site, an accountable owner, and verifiable evidence. That establishes the foundation for building tests, architecture reviews, and risk management across the entire integration lifecycle.
