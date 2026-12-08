# Assessing Affected Objects, Tenants, and Workflows

In the **Incident Response API** chapter of the `SECURITY_API_SECURITY` module, when unauthorized API access is detected, impact must be evaluated across three layers: **objects** (specific data entities), **tenants** (customer/organization boundaries), and **workflows** (business step sequences and resulting side effects). Simply counting failed requests or exploited endpoints is insufficient to determine which data was read, which resources were modified, and which transactions require reconciliation.

An incident may begin with an object-level authorization flaw on `GET /invoices/{invoiceId}` yet spread across multiple tenants if IDs are guessable. A flaw on `POST /transfers` can create a transaction, emit messages, invoke a payment provider, and update a ledger; rolling back a single API record does not necessarily reverse the entire workflow. Therefore, the investigation must reconstruct the path from principal and request to object, tenant, before/after state, and downstream systems.

The goal of the assessment step is to produce an evidence-backed impact list: which objects have proof of access or modification, which tenants are involved, which steps each workflow executed, what data may have been exposed, and what remediation actions are safe. Clearly distinguish **confirmed impact**, **probable impact**, and **unknown**; never turn missing logs into a conclusion of no impact.

## Three Impact Scope Layers

### 1. Object: Specific Data Accessed or Modified

An object is a resource operated on by the API, such as an invoice, account, document, profile, transfer, order, API key, or permission assignment. For each object, determine:

- Internal object ID and resource type.
- Legitimate tenant/owner at the time of the incident.
- Action performed: read, list, create, update, delete, export, approve, refund, or share.
- State before and after the operation.
- Data fields that may have been read or modified, and their sensitivity classification.
- Executing principal/client and related authorization decisions.
- Request/event/transaction IDs to link with audit trails and downstream systems.

A successful `GET` may be evidence that data was returned, yet an access log recording only status `200` does not prove which fields the response body contained. Conversely, a `403` log usually proves the request was rejected at one layer, yet you must confirm no side effects occurred prior to rejection. Document the certainty level for each conclusion.

### 2. Tenant: Data Boundaries and Ownership

Tenants typically represent customers, organizations, workspaces, or isolated data environments. The assessment must identify both the principal's tenant and the tenant owning the object at request time. Do not look only at the current tenant, because an object may have changed ownership, been merged, or been deleted after the incident.

Key questions:

- Which tenant does the principal belong to according to the identity provider and internal records?
- Which tenant claims/headers did the request carry, and were those values verified by the server or merely client-supplied?
- Which tenant owned the object at the time of the operation?
- Was there cross-tenant access, or same-tenant access exceeding owner/role permissions?
- Was a service account or broad-privilege support/admin principal involved?
- Was one tenant affected directly, or did another tenant's data appear in responses, exports, or caches?

A tenant ID inside a JWT or request header does not by itself prove rights over an object. Correlate the principal–tenant–object relationship at the incident timestamp, along with the applied policy version.

### 3. Workflow: Business Sequence and Side Effects

A workflow consists of linked steps across multiple endpoints, events, queues, workers, or external services. For instance, a refund flow might involve checking permissions, creating a refund request, recording a ledger entry, calling a payment provider, receiving a webhook, and updating order status.

For each workflow, reconstruct:

- Entry point and initiating principal.
- Endpoints and actions invoked.
- Valid state transitions vs. actual state transitions.
- Emitted events/messages, which consumers processed them, and related retries/DLQs.
- External side effects such as payments, notifications, permission grants, or file exports.
- Idempotency keys, transaction IDs, and correlation IDs.
- Which steps are reversible, require compensation, or are irreversible.

An object's database state may not yet have changed even though the workflow already sent an email, triggered a webhook, or called a provider. Assessment is complete only after checking external side effects beyond the core system.

## Distinguishing Levels of Evidence

Do not lump every entity matched by a search query into "compromised." Use consistent conclusion levels:

| Level | Meaning | Example Evidence |
|---|---|---|
| Confirmed affected | Direct evidence shows the unauthorized request succeeded or data/side effects occurred | Audit allow event + response/DB change; provider confirms refund; export object created |
| Probable affected | Data indicates high likelihood of impact, though one confirmation link is missing | Successful request to sensitive route, response body unlogged, principal/object correlation exists |
| Exposed but not confirmed accessed | Object lay within reachable scope, yet no evidence shows the caller retrieved the data | BOLA allowed reading cross-tenant IDs, but no reliable access record exists |
| Attempted/blocked | An attempt occurred, but controls blocked it before data or side effects were impacted | Authorization deny fully logged and no side effects occurred |
| Unknown | Telemetry, retention, or data relationships are insufficient to conclude | Log gaps, trace sampling, unmappable IDs, or downstream system lacks audits |

Distinguishing `exposed` from `accessed` is critical for customer notifications and evaluating data-handling obligations. If verification is impossible due to missing logs, state the limitation clearly and keep the status as unknown; never interpret it as "no access."

## Step-by-Step Assessment Process

```mermaid
flowchart TD
    A[Detect API incident] --> B[Lock time window and evidence sources]
    B --> C[Identify principal, client, and endpoint]
    C --> D[Link requests to objects and tenants]
    D --> E[Reconstruct state transitions and workflows]
    E --> F[Inspect downstreams, events, and side effects]
    F --> G[Classify confirmed / probable / unknown]
    G --> H[Estimate data exposure and integrity impact]
    H --> I[Contain and remediate by scope]
    I --> J[Reconcile, verify, and close incident]
```

### Step 1: Lock the Time Window and Preserve Evidence

Determine detection time, earliest plausible exploitation time, and containment time. Do not use only alert timestamps: check when flawed code/config/policy was first deployed, when abnormal requests first appeared, and when credentials could have been exposed.

Specify timezones and normalize timestamps to UTC. Check clock skew among gateways, applications, databases, message brokers, and providers. If clocks diverge, establish error margins instead of assuming absolute event ordering.

Before modifying systems, preserve relevant logs, audit events, traces, database audits, deployment manifests, policy versions, gateway configs, identity events, and provider reports. Export evidence via approved procedures, retaining source metadata, collection timestamps, collectors, and checksums if integrity proof is required.

Never copy raw tokens, passwords, or sensitive payloads into tickets/chats. If evidence contains PII or secrets, store it in a restricted incident repository; use redacted references and masked identifiers in coordination documents. Evidence preservation must never delay containment when active exploitation continues.

### Step 2: Identify Principal, Client, and Entry Point

Collect identifiers capable of linking requests:

- User/service principal ID, issuer, client ID, workload identity, or API key ID.
- Authentication method, authentication timestamp, token/key version, and revocation status.
- Source IP determined from a trusted proxy chain; never trust client-supplied forwarding headers.
- Request ID, trace ID, session reference, and correlation ID.
- Gateway route, HTTP method, route template, API version, and receiving service.
- Policy/authentication configuration version at event time.

Never rely on IP as sole identity. One IP can represent many users behind NAT; attackers rotate IPs via proxies; service accounts call from multiple nodes. Combine principal, credential ID, network context, and behavior.

If a credential is likely exposed, identify every service/tenant using that credential, granted permissions, validity window, and refreshes/rotations. An API key shared across integrations creates a larger blast radius than a per-client credential.

### Step 3: Link Requests to Objects and Tenants

Build an investigative dataset across these dimensions:

1. Suspected principal/client.
2. Flawed route and action or bypassed policy.
3. Relevant time window.
4. Object ID, resource type, and tenant context.
5. Decision events, response statuses, and query/database outcomes.

Prefer route templates over full URLs when grouping requests, while keeping protected resource references in the evidence store if individual objects must be identified. Cross-check request IDs against object owners/tenants at the incident timestamp rather than relying on unverified tenant headers.

An impact ledger table can use the following structure:

| Field | Content |
|---|---|
| `incidentId` | Incident ID |
| `principalRef` | Verified or investigated user/client/service |
| `tenantRef` | Owning tenant or related tenant context |
| `resourceType` / `resourceRef` | Object read/modified or reachable |
| `action` | Read/update/delete/export/approve/refund... |
| `firstSeen` / `lastSeen` | Observed timeframe |
| `evidenceRefs` | Request, decision, DB audit, event, or provider references |
| `impactLevel` | Confirmed/probable/exposed/blocked/unknown |
| `dataClass` | Relevant data classification |
| `workflowRef` | Affected transaction or workflow |
| `remediationState` | Unhandled/isolated/reconciled/restored |

Impact ledgers must reside in access-controlled, audited storage. Never use widely shared spreadsheets containing raw customer IDs, PII, or payloads.

### Step 4: Distinguish Potentially Accessible vs. Actually Accessed Objects

For BOLA/IDOR flaws, scope can extend beyond IDs appearing in logs. Determine how an attacker could generate or discover IDs:

- Sequential IDs, UUIDs, slugs, search filters, export endpoints, or bulk operations.
- Do list/search endpoints return object references across multiple tenants?
- Do nested resources enforce independent permission checks, e.g., `/accounts/{id}/documents/{docId}`?
- Do batch APIs check authorization per element or only at the request level?
- Do GraphQL resolvers, download URLs, attachments, or caches bypass the main route's policy?
- Do secondary endpoints like previews, counts, autocomplete, webhook status, or report exports expose the same objects?

Separate these sets:

- **Observed objects:** objects with specific requests/events in evidence.
- **Potentially accessible objects:** objects within the domain a policy flaw could permit accessing.
- **Confirmed read objects:** objects with evidence that responses/data were returned or retrieved without authorization.
- **Modified objects:** objects with evidence that states/fields were altered.

Do not assume every object with a numeric ID in a range was read. Conversely, if a bulk/list endpoint returns many records in a single response, one request can expose thousands of objects even though logs show only one line. Determine endpoint semantics and returned record counts.

### Step 5: Reconstruct State Transitions and Workflows

For each write operation, compare before/after states from authoritative data sources: database audits, event sourcing logs, ledgers, outboxes, message brokers, provider APIs, or business audit events.

Check:

- Was an object created, updated, deleted, ownership-transferred, or moved across tenants?
- Were roles, permissions, API keys, memberships, or account settings altered?
- Did state transitions bypass valid state-machine sequences, e.g., `PENDING` directly to `SETTLED` without confirmation?
- Were side effects triggered, such as payments, refunds, invoice issuance, emails, file generation, or webhook calls?
- Did retries create duplicate records or side effects?
- Did events enter queues, retry queues, or DLQs; which consumers processed them?
- Did async tasks execute after containment using commands enqueued earlier?

Do not inspect only the final state. A workflow may have passed through a sensitive step before rolling back. State transition history, commit timestamps, event sequences, and downstream confirmations are required.

### Step 6: Evaluate Data Exposure and Integrity Impact

Assess confidentiality, integrity, and availability separately:

| Impact Group | Investigative Questions |
|---|---|
| Confidentiality | What data was returned, exported, downloaded, or sent to unauthorized clients? |
| Integrity | Which objects, owners, permissions, balances, statuses, or workflows were altered? |
| Availability | Were objects deleted/locked, quotas exhausted, queues saturated, or APIs disrupted? |
| Credential | Which tokens, keys, or sessions were used without authorization or may have leaked? |
| Downstream | Do search indexes, caches, data lakes, emails, webhooks, or providers hold copies or side effects? |

Classify data by actual content: public, internal, confidential, personal data, financial/regulated, or secret. Assess affected subjects, tenant counts, field types, and timeframes. Never rely solely on object counts to gauge severity; a single object holding signing keys or payment details can carry greater impact than many low-sensitivity records.

### Step 7: Determine Tenant Boundaries and Blast Radius

Build a tenant × principal × action × resource type matrix. The goal is to identify source tenants, target tenants, and whether horizontal (cross-tenant) access occurred.

Example matrix:

| Principal | Principal's Tenant | Object's Tenant | Action | Preliminary Conclusion |
|---|---|---|---|---|
| User A | Tenant A | Tenant A | `invoice:read` | Same tenant; still verify owner/role |
| User A | Tenant A | Tenant B | `invoice:read` | Cross-tenant; verify response and policy |
| Service X | System scope | Tenant B | `invoice:export` | Check workload permissions and job purpose |
| Admin/support | Support scope | Tenant C | `account:update` | Check approvals, break-glass, and audit trail |

Do not automatically treat a service account accessing multiple tenants as abnormal if it is designed as a multi-tenant worker. Compare against its workload identity, scope, job assignment, and approved policies. Conversely, a broad-privilege service account does not prove all of its accesses were legitimate.

Look for propagation paths:

- Tenant IDs taken from request bodies/headers instead of principal context.
- Cache keys missing tenant or principal scope.
- Shared search indexes missing tenant filters.
- Exports/reports running under broad-privilege service identities.
- Objects shared via public links/URLs or overly long-lived signed URLs.
- Events/queues lacking trusted tenant context or consumers failing to verify it.

### Step 8: Identify Telemetry Limitations

Before concluding no access occurred, confirm logs have sufficient coverage:

- Are access logs enabled across all gateways, regions, and replicas?
- Do authorization decision events log both ALLOW and DENY for sensitive actions?
- Were logs sampled, dropped, buffer-overflowed, or expired from retention?
- Can requests bypass the gateway directly to the backend?
- Are database audits, object storage access logs, and provider audits enabled?
- Are trace IDs propagated across services without alteration?
- Are clocks skewed across systems?
- Were collectors disrupted during deployments or the incident?

Document telemetry gaps clearly in the report. If an endpoint omits response sizes or object references, returned record counts may be indeterminable. Without downstream audits, API logs alone cannot confirm a provider did not execute a transaction.

## Containment Based on Impact Scope

Assessment and containment typically run in parallel. If exploitation is ongoing, apply blocking controls immediately per runbook while continuing to expand the impact ledger. Choose the narrowest measure sufficient to stop the behavior, avoiding unnecessary outages across all tenants or destruction of evidence.

Options may include:

- Revoking/rotating suspected credentials, API keys, sessions, or signing keys.
- Disabling specific routes, methods, or features via gateway policies or feature flags.
- Tightening object-level/tenant authorization at the data-owning service.
- Pausing exports, bulk operations, refunds, or workflows with side effects.
- Blocking specific principals/clients or narrowing scopes; block IPs/subnets only when supported by evidence.
- Pausing related consumers/workers if malicious commands remain in queues; preserve messages and metadata before processing.
- Invalidating active signed URLs or share links.
- Increasing monitoring on high-risk objects, tenants, and routes.

Never delete objects, queues, or logs to "clean up" an incident before preserving evidence and assessing side effects. Never perform bulk state resets without understanding the state machine and financial/legal implications.

## Example: BOLA Exposing Invoices Between Two Tenants

Suppose an endpoint is:

```http
GET /api/invoices/{invoiceId}
Authorization: Bearer <token>
```

The application validates the JWT properly, yet queries invoices solely by `invoiceId` without binding tenant/owner. An attacker in Tenant A can guess or harvest Tenant B invoice IDs.

### Investigation Approach

1. Identify when the code version lacking the tenant predicate was deployed and when the fix took effect.
2. Search requests to the route template by principal/client, verified IP from the proxy chain, time, and request ID.
3. Cross-reference invoice IDs in logs or query audits with the owner/tenant at access time.
4. Compare principal tenant against object tenant; flag cross-tenant requests.
5. Verify actual responses: status, response size, field set, download/export events, or gateway/trace evidence.
6. Classify each invoice: confirmed read, probable read, attempted/blocked, or unknown.
7. Check related endpoints such as invoice lists, PDF downloads, attachments, exports, and search.
8. Inspect cache keys, CDNs, signed URLs, and copies in search indexes.
9. Identify affected tenants and sensitive data inside those invoices.

The investigative query below is pseudocode, not production-ready SQL:

```sql
SELECT
    request_id,
    principal_ref,
    principal_tenant_ref,
    resource_ref,
    resource_tenant_at_event,
    decision,
    occurred_at
FROM security_access_events
WHERE route_template = 'GET /api/invoices/{invoiceId}'
  AND occurred_at BETWEEN :incident_start AND :containment_time
  AND principal_tenant_ref <> resource_tenant_at_event;
```

Queries must run against an access-controlled evidence store using accurate timestamps, schemas, and historical tenant mappings. If event logs lack `resource_tenant_at_event`, join against audit/history tables or reliable historical sources; never blindly rely on current tenant ownership.

### Containment and Recovery

- Fix authorization in the invoice-owning service: check principal, action, and tenant/owner on every request.
- Temporarily disable download/export routes if permissions cannot be verified safely right away.
- Revoke credentials of compromised principals if compromise is proven; never lock out all of Tenant A simply because one user in that tenant caused the incident.
- Check whether invoice data was downloaded or exfiltrated; verify CDNs, caches, and signed URLs.
- For read-only exposure, do not alter invoice contents as a "fix"; handle notifications and data measures per privacy/legal assessment.
- If objects were modified, restore from audit history or approved business workflows; reconcile downstream side effects.
- Run regression tests with a Tenant A principal accessing Tenant B invoices, alongside valid owner/admin/support cases.

## Assessing Workflows with Financial or Privilege Side Effects

For workflows like fund transfers, refunds, role grants, credential resets, or tenant membership changes, inspect the entire event chain.

| Component | Evidence to Reconcile |
|---|---|
| API request | Principal, action, object, idempotency key, request/trace ID |
| Authorization | Decision, policy version, scope, tenant/owner context |
| Database | Transaction commit, before/after state, actor, audit sequence |
| Outbox/message broker | Event ID, topic, partition/offset, publish/consume times, retry/DLQ |
| Worker | Workload identity, command validation, processing state, retry count |
| External provider | Provider transaction/reference, status, amount, destination, webhook callback |
| Notification/export | Email/SMS recipients, generated files, download/share events |

When reversing transactions, use approved business compensating actions. Never delete events or manually patch ledgers just to make displayed state look "correct." For payments, reconcile provider settlements with ledgers; for privileges, identify all tokens/sessions issued before roles were revoked.

## Reporting Assessment Results

An incident report should contain these sections:

1. **Summary:** API flaw type, timing, containment status, and certainty level.
2. **Root cause:** faulty endpoint, policy/code/config, and exploitation conditions.
3. **Principal/client:** involved users, API clients, service accounts, or credentials.
4. **Object impact:** object types, counts, actions, and confirmed/probable/unknown status.
5. **Tenant impact:** source/target tenants, cross-tenant exposure, and affected tenant counts.
6. **Workflow impact:** state transitions, events, workers, providers, and side effects.
7. **Data impact:** field types, sensitivity, confidentiality/integrity/availability.
8. **Evidence and gaps:** log sources, retention, sampling, timestamp skew, and conclusion limits.
9. **Containment/recovery:** actions taken, reconciled objects, rotated credentials, and remaining steps.
10. **Follow-up:** code/policy fixes, regression tests, monitoring, owners, and deadlines.

Include only minimal details in broadly distributed reports. Specific object/tenant lists or evidence containing PII belong in restricted appendices.

## Testing Impact Assessment Capabilities

Do not test only the code fix; verify whether the system produces enough evidence for responders to pinpoint affected objects, tenants, and workflows.

| Drill Scenario | Expected Evidence |
|---|---|
| Tenant A user reads Tenant B object | Authorization allow/deny decision, principal tenant, object tenant, and request ID |
| Same-tenant non-owner user | Owner/relationship context and reason code |
| Bulk export returning many objects | Export job ID, object list/count, tenant scope, and download audit |
| Successful object update | Before/after state or bounded audit diff |
| Workflow emitting async events | Event ID, producer/consumer identity, offset/status, and retry history |
| Refund via provider | Internal transaction ID and provider reference/status |
| Service account credential revoked | Revocation time, last request, and all workloads using the credential |
| Gateway bypassed | Backend access logs and network evidence identifying direct entry |
| Log sampling / collector outage | Report reflects telemetry gap rather than concluding no impact |
| Cache returns wrong tenant's object | Cache key, tenant context, hit/miss, and object reference |
| Post-incident data restore | Audit history, deletion/permission state, and reconciled side effects |

Run drills using synthetic tenants, principals, and objects in test environments. Never test cross-tenant access against production data without proper scope and approval.

## Common Mistakes

- Counting only `401/403` requests without checking which `200` requests read or modified objects.
- Treating tenant IDs in request headers/bodies as sources of truth.
- Using current tenant ownership to conclude permissions at the time of the incident.
- Assuming one request corresponds to one object; overlooking bulk/list/export responses.
- Checking only the database while forgetting queues, workers, providers, emails, caches, and signed URLs.
- Treating an `ALLOW` event as proof that side effects committed successfully.
- Treating absent logs as no access despite collector sampling or expired retention.
- Merging all potentially accessible objects into the list of confirmed read objects.
- Blocking entire tenants or broad subnets without evidence supporting that scope.
- Rolling back data directly without checking state machines, ledgers, and downstream effects.
- Deleting logs/messages before preserving evidence.
- Sending impact ledgers containing PII or object IDs to broad communication channels.

## Assessment Checklist

- [ ] Locked incident window, UTC timezone, clock skew, and containment timestamp.
- [ ] Preserved access logs, authn/authz decisions, database audits, traces, broker, and provider evidence.
- [ ] Identified principals, clients, credentials, issuers, source IPs via trusted proxies, and endpoints/versions.
- [ ] Linked requests to objects and tenants as of the exact event timestamp.
- [ ] Distinguished observed, potentially accessible, confirmed read, and modified objects.
- [ ] Checked object-level authorization, owner relationships, nested resources, list/bulk/exports, and caches.
- [ ] Reconstructed workflow state transitions, events, retries, workers, and downstream side effects.
- [ ] Evaluated confidentiality, integrity, availability, credentials, and data classifications.
- [ ] Built a tenant impact matrix and identified cross-tenant exposure.
- [ ] Marked confirmed/probable/exposed/blocked/unknown with supporting evidence for each conclusion.
- [ ] Documented telemetry gaps and conclusion limitations.
- [ ] Contained with narrow scope without destroying evidence or causing new side effects.
- [ ] Reconciled transactions, privileges, exports, providers, and notifications before closing the incident.
- [ ] Created regression tests and follow-up reports with owners and deadlines.

API incident assessment is trustworthy only when caller identities are linked to objects, tenants, and all related workflows. Build an evidence-backed impact ledger, distinguish potentially accessible data from confirmed accessed data, inspect downstream side effects, and explicitly note telemetry gaps. This approach enables accurately scoped containment, safe recovery, and verifiable conclusions.
