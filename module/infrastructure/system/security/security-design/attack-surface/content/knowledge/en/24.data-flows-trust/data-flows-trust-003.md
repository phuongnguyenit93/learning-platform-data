# Trust Level

## Learning Objectives

After this lesson, you will be able to:

- Explain the trust level of a source, component, piece of data, or data flow within a system architecture.
- Distinguish between identity authentication, integrity verification, data validation, and authorization.
- Assign trust levels based on evidence and usage boundaries, rather than domain name, network location, or an "internal" label.
- Identify where trust levels change as data crosses boundaries or is processed by other components.
- Select corresponding controls and document assumptions that require re-verification.

## 1. What Does a Trust Level Represent?

A trust level describes the degree to which a component can rely on a source, a message, or a processing result for a specific purpose. It answers the question: **what evidence does the system have to trust what, and how far is it permitted to rely on that evidence?**

In attack surface design, assigning trust levels to sources and data flows reveals where data moves from less-controlled zones into higher-privilege zones. This provides the basis for placing checks at the right boundaries, restricting the privileges of receiving components, and prioritizing tests along paths that could amplify the impact of malicious input.

Trust is not an absolute property. A service may be strongly authenticated when calling an internal API yet still send incorrect business data. An authenticated user can still submit malicious content. A file that passes malware scanning may still contain forged information or data unsuitable for the workflow. Therefore, always specify **trust in whom, in what context, and for which action**.

Nor does trust level replace other classifications:

| Concept | Key Question | Example |
|---|---|---|
| Trust level | What evidence exists to rely on this source or data? | Webhook with verified signature and replay protection |
| Sensitivity level | What is the consequence if this data is exposed? | Customer records, secret keys |
| Authentication | Who or which component is connecting? | Workload token identifying the calling service |
| Authorization | What is that principal permitted to do on which resources? | Service may only update orders within its assigned scope |
| Integrity | Has the data been altered without authorization? | Valid digital signature or MAC |

A source may be trustworthy in identity yet untrustworthy in content. A piece of data may not be confidential yet still require integrity checks. Never collapse all of these questions under a single "trusted" label.

## 2. Building a Trust Level Scale

No single scale fits every organization. Engineering teams must define a consistent convention, specify minimum evidence for each tier, and bind each tier to permitted actions. The table below is a four-tier reference model; names may be adapted, but the semantics and verification criteria must be preserved.

| Level | Interpretation | Example Sources or Data States | Safe Usage |
|---|---|---|---|
| **T0 – Untrusted** | Unverified source or externally controlled content. | URL parameters, form inputs, uploaded files, unverified webhooks, Internet-sourced data. | Treat as potentially attacker-controlled; enforce size limits, parse safely, validate structure, and do not grant privileges based on content. |
| **T1 – Source Identified** | Evidence identifies the sending principal or channel, but content and business meaning still require verification. | TLS connection to a partner, request with a valid token, authenticated workload. | Apply identity-based limits, verify signatures or integrity where needed, and validate data and permissions per resource. |
| **T2 – Contract Verified** | Source is identified; data has passed structural, business-rule, and required integrity checks for a specific purpose. | Webhook event with a valid signature, matching schema, valid timestamp window, and verified order state. | Allow only operations within the defined data contract and policy; continue restricting scope and logging. |
| **T3 – Controlled and Assured** | The data creation or processing pipeline operates within a controlled governance boundary with clear workload identity and traceable provenance and integrity. | Release artifact built from a hardened pipeline, signed, and verified prior to deployment. | May be used for sensitive decisions permitted by policy; still verify authorization, scope, lifetime, and operational conditions. |

T3 does not mean "absolute trust." A hardened pipeline can still suffer from misconfiguration or compromise. A high level simply indicates that defined controls and evidence criteria have been satisfied; it does not eliminate defense in depth.

When assigning a level, state three elements explicitly:

1. **Evidence:** what was verified, by which component, and through what mechanism?
2. **Scope:** does the evidence apply to identity, transport channel, content, specific fields, or the entire workflow?
3. **Limits:** which actions does this level permit the system to perform, for how long, and on which resources?

For instance, mTLS can provide strong evidence of service identity and channel protection. It does not prove that the `account_id` field in the request is valid, that the caller is authorized to access that account, or that a balance update is legitimate. Those must be checked separately.

## 3. Evaluating Trust Across Multiple Dimensions

A single number easily hides weaknesses. When analyzing a critical flow, examine at least the following dimensions:

| Dimension | What to Verify | Verification Question |
|---|---|---|
| Provenance | Who created the data and where did it travel? | Can the sending principal and original source be determined? |
| Identity | Is the connecting principal reliably identified? | Are tokens, certificates, or workload identities verified and scope-restricted? |
| Integrity | Could the data be altered in transit or at rest? | Are TLS, MAC/signatures, hash checks, or appropriate write controls in place? |
| Validity | Does content match structure and business rules? | Are types, ranges, sizes, cross-field relationships, and business states checked? |
| Freshness | Is the data still valid and protected from replay? | Are timestamps, nonces, expirations, sequence numbers, or idempotency mechanisms used? |
| Context and Authorization | Does the data fit the caller, resource, and current action? | Are permissions enforced server-side on the exact object and tenant? |
| Traceability | Can trust decisions be explained after an incident? | Are source, check outcomes, policy versions, and correlation IDs logged? |

Not every flow requires the same control intensity. Select dimensions aligned with risk and document which dimensions lack evidence. For high-privilege flows, financial data, identity systems, or software deployment, missing evidence on provenance, integrity, or authorization is typically a top-priority gap.

## 4. Trust Boundaries and Trust Level Transitions

A trust boundary appears whenever data or control moves from a domain with one set of security assumptions to a domain with another. Boundaries can exist between the Internet and an API gateway, between two microservices, between tenants, between cloud accounts, between a CI pipeline and production, or between an application and an external vendor.

A single flow often crosses multiple boundaries. For example, a browser sends data to an API; the API pushes an event onto a queue; a worker reads the event and writes to a database. Every handoff requires defining sender identity, receiver permissions, integrity, data contract, and error handling.

```mermaid
flowchart LR
    A[Browser / external source<br/>T0] --> B[API Gateway<br/>channel auth and request limits]
    B --> C[Business API<br/>schema and permission checks]
    C --> D[Queue<br/>producer / consumer controls]
    D --> E[Worker<br/>state and scope verification]
    E --> F[(Database)]
    B -.-> X[Logs and alerts]
    C -.-> X
    E -.-> X
```

The diagram illustrates control placement; actual T0–T3 levels must be assigned based on concrete evidence for each flow. Never automatically elevate trust simply because data passed through a gateway or an internal service.

### Trust Levels Are Not Automatically Inherited

When data passes through a component, its trust level changes only if that component performs specific checks and records the outcome. For example:

- An API that successfully validates a token may confirm the caller's identity. The `comment` field's content remains user-controlled input.
- A file parser confirming a valid PDF only confirms structure according to that parser. It does not prove the PDF's content is truthful or safe to render in every context.
- An internal service forwarding a message does not make an external source more trustworthy if the service does not verify provenance and content.
- Data aggregated from multiple sources must preserve per-part provenance or aggregation rules. A field of unknown origin is not "cleansed" by storing it in an internal database.

Maintain provenance (origin metadata) such as source ID, receipt timestamp, event identifier, schema version, verification results, and major transformation steps. When data is normalized, document exactly what was verified rather than attaching a generic "trusted" flag.

### When Must Trust Be Downgraded?

Downgrade trust or return data to a re-verification state when a signature is invalid, a token expires, the source changes, a schema is incompatible, data is stale, the processing chain breaks, scan results are inconclusive, or discrepancies appear. Whenever a condition can no longer be proven true, treat it as unmet.

## 5. Controls at Boundary Transitions

Controls should be placed where the system ingests data or grants authority to a component. Depending on the flow, combine:

1. **Source identification and authentication:** use appropriate mechanisms such as OAuth/OIDC, workload identity, mTLS, or webhook signatures. Verify issuer, audience, expiration, scope, and certificate/token status.
2. **Integrity protection:** use TLS for transport; use MACs or signatures when message verification must be independent of the channel. Compare signatures in constant time and manage keys in a secret store.
3. **Data validation:** enforce size and depth limits; validate schemas; check ranges, formats, encodings, cross-field relationships, and business rules. Canonicalize data before comparison or policy evaluation to avoid representation discrepancies.
4. **Replay protection:** verify timestamps or nonces, set reasonable time windows, record processed event IDs, and ensure idempotent operations. A valid signature on an old message does not make it a valid new request.
5. **Resource-level authorization:** enforce permissions server-side per resource, tenant, and action. Never use a client-supplied field as proof of ownership.
6. **Blast-radius limitation:** apply least privilege, quotas, rate limits, timeouts, record caps, and isolated processing environments. Accounts ingesting data should not hold system-wide administrative privileges.
7. **Logging and response:** log allow/deny decisions, sources, correlation IDs, and reason codes at a level sufficient for investigation; avoid logging tokens, secret keys, or verbatim sensitive data.

Checks must occur on the authoritative side. Browser checks improve UX, but APIs must independently verify. An API gateway can block anomalous requests, yet the business service must still enforce permissions on the resources it owns.

## 6. Real-World Example: Receiving a Partner Webhook

Suppose an e-commerce system receives a webhook reporting payment status. The partner sends a request to a public endpoint. If the application trusts only the IP address or the `payment_status` field in JSON, an attacker can forge notifications or replay an old message.

A secure processing flow checks sequentially:

1. Receive raw body and signature header; enforce request size limits before parsing content.
2. Verify the timestamp falls within the allowed time window.
3. Recompute the HMAC over the exact data string specified by the partner, then compare signatures using constant-time comparison.
4. Only after signature verification succeeds, parse JSON and validate schema, data types, partner ID, transaction ID, and value ranges.
5. Check whether the event ID has already been processed; handle idempotently so redelivered webhooks do not create duplicate transactions.
6. Reconcile the transaction against the server-side order, checking amount, currency, beneficiary, and current state.
7. Perform state transitions only if business rules allow; record the decision and correlation ID.

```mermaid
flowchart TD
    A[Partner webhook - T0] --> B[Enforce request limit and check timestamp]
    B --> C{Valid signature?}
    C -- No --> R[Reject and log]
    C -- Yes --> D[Parse JSON and validate schema]
    D --> E{Valid and unprocessed event?}
    E -- No --> R
    E -- Yes --> F[Reconcile order and update permissions]
    F --> G{Valid state?}
    G -- No --> R
    G -- Yes --> H[Idempotent update and audit log]
```

The following pseudocode illustrates the verification order. Function names are illustrative; implementations must use official cryptographic libraries and signing specifications from the provider.

```text
function handleWebhook(request):
    rawBody = request.rawBody
    if byteLength(rawBody) > MAX_WEBHOOK_BYTES:
        reject(413)

    timestamp = request.header("X-Webhook-Timestamp")
    signature = request.header("X-Webhook-Signature")
    if not timestampIsWithinWindow(timestamp, now(), allowedSkew):
        reject(401)

    expected = HMAC_SHA256(partnerSecret, timestamp + "." + rawBody)
    if not constantTimeEqual(expected, signature):
        reject(401)

    event = parseJson(rawBody)
    validateSchema(event)
    validatePartnerAndEventType(event)

    beginTransaction()
    if eventAlreadyProcessed(event.id):
        commit()
        return success()

    order = loadOrderFromDatabase(event.orderId)
    verifyAmountCurrencyAndAllowedTransition(order, event)
    updateOrderWithinPartnerScope(order, event)
    recordProcessedEvent(event.id)
    recordAuditDecision(event.id, order.id)
    commit()
    return success()
```

After signature and schema verification, the data can be considered contract-verified for webhook processing. Authorization to update the order must still be verified separately. A valid signature does not grant the partner permission to modify arbitrary orders, alter amounts, or bypass current state.

## 7. Real-World Example: User-Uploaded File

An authenticated user uploads a CSV file to the system. The login session identity may be at level T1, yet the file contents remain T0 because the user controls the data inside. The workflow may raise the trust level of specific attributes after checks, but should never promote the entire file to "trusted."

- The API authenticates the user and verifies upload permissions for the target workspace.
- The upload service limits size, file type, row count, and filename; stores the file outside executable paths.
- An isolated worker validates encoding, schema, data types, values, and dangerous content prior to processing.
- During ingestion, the system checks authorization per record and does not allow fields inside the file to choose the tenant or owner.
- Processing results record provenance, rule version, and check status; invalid records are quarantined for review.

Passing syntax checks only proves the file conforms to a structural contract. It does not prove the user is authorized to create every record inside it, nor that numbers and claims are accurate. If content is later rendered to HTML, SQL queries, or system commands, context-appropriate output encoding or parameterized APIs are still required.

## 8. Process for Assigning and Managing Trust Levels

Apply the following process when mapping data flows or reviewing an architectural change:

1. **List principals and data:** identify users, services, vendors, background jobs, input data, derived data, and target resources.
2. **Trace the path:** document sources, entry points, intermediaries, storage locations, consumers, and authorization boundaries. Mark synchronous flows, queues, webhooks, file transfers, and administrative channels.
3. **Document assumptions:** for each hop, state who controls the source, how identity is verified, where content is checked, and how long evidence remains valid.
4. **Assign levels by evidence:** use the agreed T0–T3 scale. When evidence is missing or scope is unclear, choose the lower level and note required additions.
5. **Define permitted actions:** map trust levels to data types and operations. Never allow a trust level to bypass authorization or business-rule checks.
6. **Place controls at boundaries:** apply source authentication, integrity checks, data validation, replay protection, authorization, and blast-radius limits based on risk.
7. **Test the path:** test spoofed sources, wrong-scope tokens, schema-invalid data, oversized payloads, stale messages, duplicate events, wrong tenants, and invalid business states.
8. **Track changes:** re-evaluate when adding new endpoints, partners, queues, service accounts, data fields, IAM permissions, network zones, or transformation steps.

A flow record should include at minimum: flow ID, source, destination, data type, boundaries, pre- and post-check levels, promotion/downgrade evidence, owner, permitted actions, controls, validity period, and test links. These fields help other teams understand why a flow holds its current classification.

## 9. Common Mistakes

| Mistake | Why It Is Dangerous | Fix |
|---|---|---|
| Treating the internal network as trusted | Internal hosts can be compromised; lateral movement still occurs. | Authenticate every workload, restrict permissions, and validate requests at each service. |
| Equating login with trusted data | Legitimate users can still submit malicious content or act beyond permissions. | Separate authentication, content validation, and resource authorization. |
| Trusting all data from internal services | Services may simply forward external data or be misconfigured. | Preserve provenance and enforce contract validation at the consumer. |
| Promoting trust after generic "sanitization" | Cleaning is context-dependent; a string safe in HTML may be unsafe in SQL or shell. | State exact transformations, target context, and verification evidence. |
| Checking signatures only | Signatures do not guarantee freshness, business validity, or resource correctness. | Add timestamps, replay protection, idempotency, and state checks. |
| Assigning permanent trust labels | Certificates, tokens, configs, and vendors can change. | Set expiration, revocation conditions, and re-evaluation triggers. |
| Not logging rejection reasons | Makes incident investigation hard and obscures attacks vs. integration errors. | Log reason codes, sources, and correlation IDs; never log secrets. |

## 10. Testing and Monitoring

Trust levels must be verified through system behavior. Useful indicators include percentage of classified flows, count of flows with unknown origin, requests rejected for signature or schema failures, replayed events, wrong-audience/scope token attempts, unexpected permission changes, and time to handle boundary alerts.

Never optimize metrics by lowering rejection counts. Rising rejection rates may indicate an attack, misconfiguration, or vendor contract change. Break down rejections by source, endpoint, application version, and reason code to identify root causes.

Security testing should include concrete negative cases:

- Requests with valid identity accessing a resource belonging to another tenant.
- Valid signatures with expired timestamps or previously processed event IDs.
- Schema-valid JSON where amounts, principals, or states mismatch server-side records.
- Messages passing through a queue where the producer lacks publish permissions on that queue.
- Files with valid extensions whose contents are malformed, oversized, or out of bounds.
- Intermediary services with altered configs or degraded source verification; the system must fail closed or route to a controlled review process.

When a control cannot be verified, the default behavior should be to deny, quarantine, or require another controlled verification path. Never silently downgrade security requirements just to keep a business flow running.

## 11. Data Flow Review Checklist

- [ ] Original source, sending principal, consumer, and flow owner are identified.
- [ ] All network, identity, tenant, and administrative boundaries are marked.
- [ ] Trust levels have explicit criteria, evidence, scope, and expiration.
- [ ] Source identity is authenticated with an appropriate mechanism and restricted scope/audience.
- [ ] Integrity, schema, size, encoding, and business rules are verified by the authoritative party.
- [ ] Replay protection and deduplication exist wherever flows can be redelivered.
- [ ] Permissions are checked per resource, tenant, and action on the server side.
- [ ] Derived data retains provenance and does not automatically inherit trust levels.
- [ ] Processing components operate with least privilege and bounded blast radius.
- [ ] Decision logs, alerts, negative tests, and change-driven re-evaluation processes are in place.

## 12. Self-Check

**Scenario 1:** A request arrives from an internal service over mTLS containing `user_id` and `role=admin`. Can the entire payload be treated as T3?

**Suggested answer:** No. mTLS provides evidence of workload identity and channel protection. `user_id` and `role` must still be verified against an authoritative source; permission to perform the action must be checked server-side. An internal service could also be compromised or merely forwarding external data.

**Scenario 2:** A webhook carries a valid signature, but its timestamp is stale and the event ID has already been processed. What should the system do?

**Suggested answer:** Reject it or handle it per defined idempotency rules without re-executing business side effects. A signature proves only that the message was created by a holder of the corresponding key and was not altered under that signing scheme; it does not prove freshness.

**Scenario 3:** A CSV file passes schema validation. Can the `owner_id` field inside the file determine the record owner?

**Suggested answer:** No. A schema validates structure only. Ownership must be derived from server-side authenticated identity and permissions, or from a controlled mapping rule. Uploader-supplied fields are not proof of authorization.

**Applied exercise:** Select a flow in your system, such as browser → API, partner → webhook, CI → production, or worker → database. Map the hops, assign T0–T3 at each point based on existing evidence, mark where trust changes, and list at least three negative test cases. For every trust elevation, state which check produces the evidence and the limits of relying on that evidence.

## Conclusion

Trust levels are a way to express security assumptions in verifiable criteria. By clearly defining provenance, identity, integrity, validity, freshness, and authorization at every boundary, teams can restrict where data is allowed to travel and which actions receiving components may perform. Treat trust levels as the output of concrete, scoped, and time-bounded evidence; any change in data flows or control enforcement is a reason to re-evaluate.
