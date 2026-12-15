# Third-party data flow

In the **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE** module, this lesson belongs to the **Data Flows and Trust** chapter. It explains how to identify and protect data flows passing through vendors, SaaS platforms, payment processors, analytics systems, identity providers, and partner APIs. These flows extend the attack surface beyond infrastructure directly operated by your organization, so they must be inventoried, classified, constrained, and monitored throughout the integration lifecycle.

## 1. What Is a Third-Party Data Flow?

A third-party data flow is any flow where an organization's application or system sends data to, receives data from, or exchanges data through a third party. A third party can be a service provider, business partner, cloud platform, payment gateway, email/SMS provider, identity system, monitoring tool, analytics SDK, or a vendor's subprocessor.

An integration often involves multiple data directions:

- **Outbound:** the system sends data to a vendor's API or platform, such as sending order details to a payment gateway.
- **Inbound:** the system receives data from a third party, such as payment outcomes or webhook events.
- **Bidirectional:** both sides synchronize state, such as a customer relationship management (CRM) system exchanging contact details and support status.
- **Delegated processing:** a vendor processes data on the organization's behalf and either returns results or stores data inside a service account.

Never assume an integration is safe simply because a vendor has a major brand, security certifications, or HTTPS connectivity. Risk depends on what data is shared, credential privileges, message verification, tenant configuration, subprocessors, retention periods, and incident response readiness if the vendor suffers a breach.

## 2. Why Third-Party Flows Expand the Attack Surface

When data leaves the system, the organization loses some direct control over storage locations, personnel access, backups, logs, and processing workflows. When data enters from outside, the system confronts payloads, identities, and states it did not generate itself. Common risks include:

| Risk | Scenario | Potential Consequences |
|---|---|---|
| Data leakage | Sending excessive customer fields to an analytics tool | Exposure of personal data or trade secrets |
| Compromised credentials | API key committed to a repository or leaked in logs | Attackers call partner APIs under the organization's authority |
| Callback spoofing | Attacker sends a forged webhook claiming payment succeeded | Goods shipped or entitlements granted without payment |
| Compromised integration | Vendor administrative account hijacked | Unauthorized access to organizational data or actions |
| Overly broad privileges | Token holds read/write permissions across the entire partner account | One integration bug causes wide-ranging damage |
| Outbound abuse | User-controlled input causes the server to call internal addresses | SSRF, network scanning, or internal data leakage |
| Data inconsistency | Vendor sends duplicate, delayed, or out-of-order events | Inconsistent business state |
| Subprocessor risk | Vendor forwards data to another processor | Sharing scope and processing locations exceed initial understanding |
| Service outage | Partner API slows down, errors, or changes contract | Hung transactions, growing queues, or disrupted workflows |

The key is evaluating both directions. Outbound controls minimize exposed data and stop the server from issuing arbitrary requests. Inbound controls stop forged messages, malicious payloads, or stale events from corrupting business state.

## 3. Mapping Data Flows and Trust Boundaries

For each integration, identify the source system, destination system, business owner, vendor, data types, transmission direction, protocol, service identity, granted permissions, storage locations, and retention periods. Mark boundaries where data leaves organizational control and where vendor data enters internal systems.

The diagram below illustrates a payment gateway integration. Callbacks from the provider must be verified independently before updating order status.

```mermaid
flowchart LR
    subgraph ORG[Organization system]
        A[Order service]
        Q[Integration queue]
        V[Webhook verifier]
        P[Payment state handler]
        DB[(Order database)]
        A --> Q
        Q -->|Outbound API request| EXT
        V --> P --> DB
    end
    subgraph THIRD[Third-party domain]
        EXT[Payment provider API]
        EVT[Provider event service]
        EXT --> EVT
    end
    EVT -->|Inbound webhook| V
    DB --> A
```

In real diagrams, include gateways, secret managers, key management systems, dead-letter queues, log stores, and vendor storage locations whenever they affect the flow. Annotate checkpoints at every boundary: credential authentication, signature verification, schema validation, authorization checks, egress filtering, encryption, and audit logging.

A minimal inventory record may include:

| Field | Details to Record |
|---|---|
| Integration ID | Stable identifier for the integration |
| Provider and service | Legal entity, product name, and environment used |
| Business owner / technical owner | Accountable business and technical owners |
| Data subjects | Customers, employees, users, or affected systems |
| Data categories | Identity, contact, financial, telemetry, secrets, or public data |
| Direction and endpoints | Flow direction, hostnames, endpoints, and protocols |
| Identity and permissions | Service accounts, OAuth clients, certificates, scopes, and resource rights |
| Storage and region | Confirmed processing locations, storage, copies, and geography |
| Retention and deletion | Duration, deletion triggers, and deletion proof if available |
| Subprocessors | Subprocessors involved in handling the data |
| Security controls | Encryption, message verification, egress filtering, audits, and limits |
| Lifecycle | Approval date, review date, status, and planned retirement date |

If a field is unconfirmed, mark it explicitly as unknown with an assignee to verify. Never infer storage locations or subprocessors from a product name alone.

## 4. Data Classification and Purpose Limitation

Before connecting, determine which data genuinely needs to be sent to fulfill the business purpose. Classify data into internal policy categories such as public, internal, personal, financial, and authentication secrets. Assess sensitivity, record volume, identifiability, and impact if exposed.

Apply data minimization principles:

- Send only fields needed for the approved purpose.
- Strip unused fields, debug details, tokens, and secrets from payloads.
- Use pseudonymous identifiers or aggregated data when vendors do not need real identities.
- Mask or reduce granularity of telemetry—for example, avoid sending emails, phone numbers, or user input contents to analytics without valid justification.
- Bound record counts, sync frequency, and retention periods to the purpose.
- Inspect data across requests, responses, logs, traces, copies, and exports.

For instance, an email provider needs the recipient address and approved message content. It does not need the user's access tokens, full payment history, or entire customer profile. An analytics tool may need only event codes, timestamps, and pseudonymized attributes instead of full business requests.

Do not treat encryption as an excuse to share unnecessary data. Encryption reduces unauthorized reading in certain scenarios, but does not eliminate risks from valid accounts, vendor personnel access, or purpose misuse.

## 5. Protecting Outbound Flows

### Service Authentication and Credential Management

Each integration needs a dedicated identity per environment and purpose. Prefer workload identity mechanisms or narrowly scoped OAuth client credentials where supported by the vendor. If static API keys or secrets must be used, store them in a secret manager, restrict permissions, restrict allowed source IPs/origins if supported, set expirations, and maintain rotation and revocation procedures.

Never embed secrets in frontend code, mobile apps, public config files, container images, repositories, URLs, or error messages. Client code distributed to user devices can be extracted; shared secrets cannot remain secret there. Never share one credential across multiple integrations or environments when separation is feasible.

### Destination and Egress Controls

Servers should connect only to approved hostnames and endpoints. Use egress policies, firewalls, or proxies to restrict destinations, ports, and protocols. Check DNS and resolved IP addresses; block requests to loopback, link-local, metadata endpoints, private networks, or disallowed addresses whenever URLs can be influenced by input data.

In particular, never let users supply arbitrary URLs for the backend to fetch without safeguards. That is the classic SSRF pattern. If business requirements demand fetching resources from URLs, enforce hostname allowlists, scheme and port restrictions, post-resolution IP checks across all resolved addresses, safe redirect handling, size and timeout limits, and network-layer blocks against internal networks. String checks on URLs alone fail to prevent DNS rebinding or redirects to forbidden addresses.

### Transport Protection and Response Handling

Use TLS with proper certificate validation. For integrations requiring mutual identity assurance, consider mutual TLS (mTLS) along with certificate issuance, renewal, and revocation workflows. Never disable hostname verification or ignore certificate errors as a temporary workaround.

Vendor responses are also external data. Validate schemas, types, sizes, status codes, and element counts. Never trust response content to alter sensitive privileges or state without verifying against business rules. Avoid logging full responses; strip personal data, tokens, and payment details.

## 6. Protecting Inbound Flows and Webhooks

Webhooks and callbacks typically travel from vendors to public endpoints. They can trigger payments, shipping, refunds, entitlement grants, or state syncs. Never trust a payload merely because it contains a valid transaction ID or claims to originate from a vendor URL.

A webhook verification workflow should execute these steps:

1. Identify the vendor and load the verification config matching the receiving endpoint.
2. Read the exact raw request body required by the signing algorithm; avoid parsing and re-serializing before checking signatures if doing so alters raw bytes.
3. Verify the signature using a secret or public key fetched from a trusted source, using constant-time comparison where applicable.
4. Check timestamps, nonces, or event identifiers to mitigate replay per vendor-supported mechanisms.
5. Validate schema, event version, payload size, event type, and required fields.
6. Reconcile the event against internal transactions via stable identifiers; verify amount, currency, merchant account, and expected state.
7. Persist unique event IDs and process idempotently so redelivered webhooks do not trigger duplicate business effects.
8. Only after full verification passes, pass the event into state-update logic and write appropriate audit logs.

An example webhook request might look like this; exact header names and algorithms must follow the vendor's official docs:

```http
POST /integrations/payment/webhook
Content-Type: application/json
X-Provider-Timestamp: 1795867200
X-Provider-Signature: v1=<signature>

{
  "event_id": "evt_83920",
  "type": "payment.succeeded",
  "payment_id": "pay_482",
  "order_reference": "ord_482",
  "amount": 125000,
  "currency": "VND"
}
```

Illustrative pseudocode:

```text
raw_body = request.read_raw_body(max_bytes = WEBHOOK_LIMIT)
timestamp = request.header("X-Provider-Timestamp")
signature = request.header("X-Provider-Signature")

if not timestamp_is_within_allowed_window(timestamp):
    reject_request()

if not verify_provider_signature(raw_body, timestamp, signature, provider_key):
    reject_request()

event = parse_and_validate_schema(raw_body)

if event_already_processed(event.event_id):
    return success_without_repeating_side_effects()

payment = load_payment_by_provider_reference(event.payment_id)
if not matches_expected_merchant_amount_currency(event, payment):
    quarantine_event_and_alert()
else:
    process_event_idempotently(event, payment)
```

This is pseudocode, not a substitute for vendor-specific authentication docs. Some providers sign a string combining timestamp and raw body; others use different formats or keys. Implement the exact algorithm, key rotation mechanism, and time window specified by the provider. Source IP allowlists can serve as an extra filter, but should never replace signature verification because network addresses do not prove payload integrity.

## 7. Access Control, Tenants, and Scope

Integration credentials require the minimum privileges needed for the task. Separate read, write, refund, administrative, and personal-data permissions. Where a vendor supports scopes, resource-level permissions, or sub-accounts, configure the exact scope required. Avoid using account-wide admin tokens for a simple sync job.

For multi-tenant platforms, explicitly bind internal tenants to third-party accounts or workspaces. When processing callbacks, never pick the tenant solely from a self-asserted `tenantId` field inside the payload. Reconcile against merchant account, credential, stored mappings, and internal transaction objects. Enforce authorization both when issuing requests and when handling responses or events.

If an integration supports user-delegated access, store the binding among subject, tenant, consent, scope, and credential. When a user revokes access or leaves the organization, revoke tokens, halt syncs, and handle stored data per policy.

## 8. Vendors, Subprocessors, and Data Lifecycle

Evaluate vendors based on data types, service criticality, and impact if the integration is compromised or goes down. Questions requiring concrete answers and evidence include:

- Where is data processed, and does it cross geographic regions?
- Which subprocessors does the vendor use, and is there advance notification when that list changes?
- Who at the vendor can access data, and how is access approved, logged, and reviewed?
- How is data encrypted in transit and at rest; who controls the keys?
- What are retention periods, backups, and data deletion workflows upon termination?
- Through which channels and timelines does the vendor notify of security incidents?
- Is there a track record of API versioning, patching, security testing, and independent reports?
- Can data be exported, credentials revoked, and service terminated without losing essential operations?

Contracts, Data Processing Agreements (DPAs), security commitments, and incident notification clauses must match data types and applicable obligations. Vendor certifications or audit reports are supporting evidence; inspect their scope, validity dates, exclusions, and exact covered services.

Plan the data lifecycle upfront: collection, transmission, processing, storage, access, onward sharing, backups, deletion, and deletion confirmation. Upon terminating an integration, revoke credentials, disable webhooks, delete or request deletion of data per agreement, clean up copies and logs, and update asset inventories and flow diagrams.

## 9. Reliability, Failures, and Resilience

Third parties can slow down, go offline, return flaky errors, or alter APIs. Integration designs must bound timeouts, retry counts, exponential backoff, and total retry durations. Retry only safe operations or requests carrying idempotency keys; uncontrolled retries on transaction-creating commands can cause duplicate effects.

For asynchronous handling, use durable queues, dead-letter queues, and reconciliation jobs. Track latency, retry counts, error counts, queue depth, and state drift between systems. Never let a failing vendor exhaust worker pools or block unrelated flows; consider circuit breakers and concurrency caps.

Identify the authoritative source for each state. If a vendor delivers events late or out of order, never assume a later arrival is always newer. You may need version checks, business timestamps, current state checks, and reconciliation queries against the official API. Refunds, cancellations, and state reversals require explicit transition rules.

## 10. Example: Payment Gateway Integration

Suppose an application creates orders and uses a payment provider. The flow splits into two phases:

**Sending payment requests:** the order service validates the order, calculates amount and currency from internal data, and hands the request to an integration service. The integration service uses a dedicated, narrowly scoped credential to call the provider API over TLS, passing an internal reference and idempotency key. Logs record only correlation IDs and needed outcomes, never secrets or card data.

**Receiving results:** the provider sends a webhook. The webhook verifier validates signature and timestamp, checks event ID, and reconciles payment reference, merchant account, amount, and currency. The event is persisted durably before processing. The handler updates order status within a transaction or conditional update, ensuring one event cannot credit payment twice.

```text
create_payment(order_id, principal):
    order = load_order(order_id)
    authorize(principal, "payment:create", order)
    assert order.status == "PENDING_PAYMENT"

    amount = calculate_amount_from_server_data(order)
    key = stable_idempotency_key(order.id, order.payment_attempt)

    provider_result = payment_provider.create_payment(
        merchant_reference = order.id,
        amount = amount,
        currency = order.currency,
        idempotency_key = key
    )

    save_provider_reference(order.id, provider_result.reference)
```

Never transition an order to `PAID` merely because creating a checkout session succeeded or the client returned to a confirmation page. Update paid status only upon verified evidence per design—such as a verified webhook or direct transaction-status query to the provider API. When two sources report conflicting states, route to reconciliation and exception handling.

## 11. Testing and Monitoring Third-Party Flows

Testing must cover normal cases, malformed data, invalid credentials, vendor outages, and replayed events. Test only in sandboxes or authorized environments; never generate live transactions or send real personal data without proper approvals and controls.

Test scenarios should include:

1. Expired, revoked, wrong-scope, or cross-environment credentials must be rejected.
2. Outbound endpoints cannot reach hostnames, IPs, ports, or schemes outside the allowlist.
3. User-supplied URLs cannot trick the server into accessing loopback, internal networks, metadata endpoints, or blocked destinations via redirects.
4. Webhooks with bad signatures, missing timestamps, stale timestamps, or malformed payloads must not mutate business state.
5. Replayed valid webhooks trigger only one effect; out-of-order events follow state transition rules.
6. Events with mismatched merchant, tenant, amount, currency, or reference are quarantined and alerted.
7. Oversized, schema-invalid, extra-field, or malicious payloads fail input validation.
8. Provider API timeouts, 429s, 5xx errors, or dropped connections trigger bounded retries without creating duplicate transactions.
9. Logs, traces, dead-letter queues, and error messages leak no secrets or sensitive data.
10. Revoking credentials or disabling integrations blocks new flows and triggers data deletion per policy.

Monitor per integration ID and environment. Track request counts, error rates, latency, timeouts, retries, webhook signature failures, duplicate events, quarantined events, queue depth, and last credential rotation. Attach correlation IDs across requests and events for investigation, without using tokens or personal data as correlation IDs.

When anomalies appear, maintain the ability to pause the integration, revoke or rotate credentials, block endpoints, quarantine events, reconcile transactions, and notify owners. Record timestamps, affected data, involved systems, and recovery decisions. Incident procedures should be rehearsed before real incidents strike.

## 12. Third-Party Data Flow Design Checklist

- [ ] Integration has a business owner, technical owner, and approved purpose.
- [ ] Outbound paths, inbound paths, storage locations, and trust boundaries are mapped.
- [ ] Data is classified, minimized, and restricted to the approved purpose.
- [ ] Processing regions, retention limits, subprocessors, and deletion workflows are confirmed.
- [ ] Each integration uses a dedicated identity and credential with least privilege, secure storage, and rotation.
- [ ] Outbound calls enforce TLS, certificate validation, egress allowlists, and SSRF controls for input URLs.
- [ ] Inbound webhooks verify signatures, timestamps, schemas, event IDs, and idempotency.
- [ ] Tenants, merchants, resources, amounts, and states reconcile against authoritative records.
- [ ] Timeouts, retries, rate limits, queues, dead-letter queues, and reconciliation are engineered.
- [ ] Logs, traces, and alerts do not leak secrets or unnecessary data.
- [ ] Tests cover bad credentials, forged payloads, replays, inconsistent data, and vendor outages.
- [ ] Procedures exist to pause integrations, revoke credentials, respond to incidents, and offboard services.
- [ ] Inventories and diagrams are reviewed whenever endpoints, scopes, data, or subprocessors change.

## Conclusion

Every third-party connection adds a data path and a trust boundary that must be governed. Know what data goes where, who can access it, which privileges credentials carry, how messages are verified, and how long data is retained. Controlling outbound flows, inbound flows, permissions, subprocessors, resilience, and offboarding limits the blast radius when an external component fails or is compromised.
