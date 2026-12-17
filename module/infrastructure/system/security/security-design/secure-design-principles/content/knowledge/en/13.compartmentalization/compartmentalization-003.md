# Need-to-Know Between Components

## Learning Objectives

After this lesson, you can:

1. Explain **compartmentalization** and the **need-to-know** principle in security design across components, services, workers, data stores, and the control plane.
2. Distinguish **network reachability**, **authentication**, **authorization to perform an operation**, and **actually needing to know the data**; avoid falsely assuming that an internal network or valid token allows reading all information.
3. Design data/API/event contracts that exchange only the fields required for the task, with explicit **resource scope, identity, lifetime, and purpose**.
4. Limit the ability of a compromised component to read secrets, query other tenants' data, move laterally, or seize administrative control.
5. Evaluate risks from shared databases, event buses, caches, logs, batch jobs, metadata, and deployment environments; verify actual defense layers.
6. Write architecture decision records and negative tests verifying need-to-know boundaries **before production deployment**.

## 1. Does one component really need to know everything?

An invoicing SaaS platform has these components:

- **Invoice API:** users create, view, and edit invoices.
- **PDF Renderer:** generates PDFs from authorized data.
- **Notification Service:** sends "invoice issued" notifications.
- **Analytics Service:** aggregates counts, statuses, and revenue.
- **Audit Service:** records security action trails.

If all five components hold credentials to read the entire `invoices` table (including payment account numbers, addresses, and customer data), a vulnerability in **Notification Service** can expose data that this service **never needed** just to send an email.

This is the **need-to-know** problem: each component should receive or access **only the information required** to perform its defined task. It ties directly to **compartmentalization**: separating data, privileges, functions, and trust boundaries so an incident in one compartment does not inherently spread to every other compartment.

> **Core question:** If component A is compromised with code execution, what data, credentials, cached results, and functions can it read that A's legitimate work never needed?

Compartmentalization is not about creating as many microservices as possible. A system split into 20 services sharing one full-privilege DB account, one admin secret, and one message topic carrying all fields is **not necessarily** better compartmentalized than a system with fewer parts whose privilege boundaries are rigorously enforced.

## 2. Distinguishing complementary principles

| Principle | Primary question | Example |
| --- | --- | --- |
| **Compartmentalization** | If one component fails, where is the impact contained? | Image-processing worker has no path to payment tables |
| **Need-to-know** | Which data fields or resources must a component **know** to finish its job? | Notification receives invoice ID and recipient email, not payment account numbers |
| **Least privilege** | Which **actions** may a component perform, on which resources, and for how long? | Worker only has permission to read the job's input file and write output |
| **Complete mediation** | Does every sensitive access pass appropriate authorization checks? | Repository and data service check tenant and scope before returning data |
| **Defense in depth** | If one control layer is bypassed, what independent layer protects it? | NetworkPolicy, identity, data grants, and database privileges |
| **Separation of duties** | Can any single identity both consume data and grant itself more permissions? | Deployment pipeline cannot alter IAM or data roles |
| **Secure defaults** | Without explicit config/authorization, is data allowed or denied? | New consumers cannot subscribe to sensitive events by default |

**Need-to-know does not mean "hiding fields in the UI."** A field hidden from display that still appears in the JSON response, event payload, logs, or cache has already left the source compartment. Any receiving component risks storing, logging, copying, or leaking that data.

### 2.1. Connectivity is not authorization, and authorization does not mean need-to-know

A service may be:

1. **Connected to an API** over the network without being authenticated.
2. **Authenticated as a workload identity** without permission to read a resource.
3. **Authorized** to read a resource yet still not needing every field of that resource to complete its task.
4. **Needing one specific field** briefly; that does not justify permanent read access to the source database.

Good design must answer **all four levels**. Stopping at "service B has a valid token and sits in the same VPC" usually leaves the security boundary too wide.

## 3. Defining security compartments by data and purpose

Compartments do not have to match containers, namespaces, or microservices. A useful compartment needs **assets**, **accessing subjects**, **permission scope**, **data paths**, **enforcement points**, and **compromise recovery**.

Example partitioning for an invoicing platform:

| Compartment | Primary assets | Components permitted to know | Components that do not need to know |
| --- | --- | --- | --- |
| **Identity** | Identities, session state, auth credentials | IdP, verification services per function | PDF renderer and analytics do not need passwords/refresh tokens |
| **Invoice** | Invoice content and status | Invoice API; renderer only for exact job data | Notification does not need the entire invoice content |
| **Payment** | Sensitive payment data, reconciliation info | Payment Service per task | Notification, preview worker, document search service |
| **Notification** | Recipient address, template, delivery status | Notification Service | Does not need token-signing secrets or full invoices |
| **Analytics** | Aggregated or de-identified metrics | Analytics Service per policy | Should not receive all raw data by default |
| **Operations** | IAM, deployment, network config, backups | Separately controlled admin accounts | App/worker runtime identities |
| **Audit** | Security events and access trails | Audit writer/reader per function | Runtime accounts must not arbitrarily delete history |

### 3.1. Data classification labels to guide decisions

One model classifies information into:

- **Public:** intentionally published information, e.g., public API docs.
- **Internal:** internal operational data not meant for broad distribution.
- **Confidential:** customer records, business data, or sensitive metadata.
- **Restricted:** authentication secrets, private keys, payment data, or information causing severe impact if leaked.

This is an **illustrative** classification, not a mandatory label table. Organizations must define classifications according to their actual risks, owners, and legal/contractual obligations. The same field can change sensitivity by context: an isolated invoice number may be low-sensitivity, whereas a sequence of invoice numbers combined with tenant, timestamps, and revenue can reveal business relationships.

### 3.2. "Who needs to know what" matrix

| Data | Invoice API | PDF Renderer | Notification | Analytics | Audit |
| --- | :---: | :---: | :---: | :---: | :---: |
| Invoice content for valid request | Yes, per resource | Yes, per job | No | Not by default | No |
| Notification recipient email | When business-needed | Not by default | Yes, per job | No | Not by default |
| Invoice ID and status | Yes | Yes, per job | Yes | Aggregated where appropriate | Appropriate ID/event |
| Full payment details | Only when strictly needed | Per document policy | No | No | No |
| Refresh tokens, private signing keys | No | No | No | No | No |
| Daily total invoice count | When feature exists | No | No | Yes | No |
| Actor identity and security action | May emit events | May emit events | May emit events | Not by default | Yes, per purpose |

Do not treat this matrix as a direct deployment ACL. It is **input for designing policies and data contracts**. "Yes" cells still require conditions on tenant, actor, job, expiration, and environment.

## 4. Trust diagram: keep data in the source compartment when possible

Suppose a client requests issuing an invoice. Instead of letting every consumer query the invoice database directly, Invoice Service can emit a **minimal event** and provide scoped data endpoints for operations that truly need more fields.

```mermaid
flowchart LR
    U["User<br/>untrusted client"]
    API["Invoice API<br/>AuthN + AuthZ"]
    STORE[("Invoice Data Store<br/>tenant-scoped")]
    EVENT["Event Broker<br/>per-topic/consumer ACL"]
    N["Notification Service<br/>notification info only"]
    P["PDF Renderer<br/>per-job grant"]
    A["Analytics Pipeline<br/>aggregate/limited fields"]
    KMS["KMS / Secret Manager<br/>per-workload scope"]
    AUD[("Audit Store<br/>minimal log")]

    U --> API
    API -->|"Query by tenant/resource"| STORE
    API -->|"InvoiceIssued:<br/>minimal event"| EVENT
    EVENT -->|"Authorized events only"| N
    EVENT -->|"Job ID / scope"| P
    EVENT -->|"Classified data"| A
    P -->|"Read document via narrow grant"| API
    API --> KMS
    API -.->|"Security event"| AUD
    N -.->|"Send status"| AUD
```

Some paths above are only **reference patterns**. For example, the renderer could call a separate Data Access Service instead of Invoice API. What matters is that the chosen access layer **authenticates identity, restricts fields, and enforces scope on the source side**, rather than trusting consumer-declared fields.

### 4.1. Marking boundaries across every interface

For every arrow in the diagram, document:

1. Who are the **sender** and **receiver**?
2. How are workload identity proof and, if applicable, user identity propagated?
3. Which fields are in the payload; which are required and which can be omitted?
4. How long may the receiver store the data, and for what purposes may it reuse it?
5. Are **tenant, resource, action, audience, and TTL** bounded?
6. If the receiver is compromised, what additional data can it request from the sender?
7. If a message is replayed, leaked, or misrouted to the wrong consumer, does the system remain safe?
8. Who can alter policies, ACLs, or interfaces to expand the shared data?

Communication protected by TLS and service auth that still sends a full customer profile to a component needing only an ID remains a **need-to-know violation**.

## 5. Designing API contracts: return the right data for the job

### 5.1. Counterexample: returning the raw object

Suppose Invoice API stores a record with many fields:

```json
{
  "invoiceId": "inv-1402",
  "tenantId": "tenant-A",
  "status": "issued",
  "recipientEmail": "recipient@example.invalid",
  "totalAmount": 1250000,
  "paymentAccount": "SENSITIVE_PAYMENT_DATA",
  "internalRiskNotes": "INTERNAL_ONLY",
  "providerCredential": "NEVER_RETURN_THIS"
}
```

If the notification component only needs the recipient and the fact that the invoice was issued, returning the entire record "to avoid writing a DTO" increases data exposed through logs, crash dumps, or consumer permissions.

### 5.2. Switching to a purpose-built DTO

```json
{
  "eventId": "evt-2048",
  "type": "invoice.issued.v1",
  "invoiceId": "inv-1402",
  "recipientEmail": "recipient@example.invalid",
  "locale": "vi-VN"
}
```

The second payload reduces exposed fields, though `recipientEmail` still requires protection. If a consumer does not need the raw email because a specialized delivery service handles addressing, replace it with a **notification job ID** or a scoped reference.

In particular, **never place private keys, access tokens, or DB credentials** inside an event payload so "the worker can query the source itself." If data is needed at processing time, the consumer can request a short-lived, narrowly scoped grant through a trusted service.

### 5.3. Data Transfer Objects and explicit allowlists

In TypeScript, avoid returning raw repository entities/ORM records directly to consumers:

```ts
type InvoiceRecord = {
  invoiceId: string;
  tenantId: string;
  status: "draft" | "issued" | "paid";
  recipientEmail: string;
  amount: number;
  paymentAccount: string;
  internalRiskNotes: string;
};

type NotificationPayload = {
  invoiceId: string;
  recipientEmail: string;
  locale: string;
};

function toNotificationPayload(
  invoice: InvoiceRecord,
  locale: string
): NotificationPayload {
  // Explicit allowlist: only fields serving notification.
  return {
    invoiceId: invoice.invoiceId,
    recipientEmail: invoice.recipientEmail,
    locale
  };
}
```

**Limitations of the example:** DTOs reduce data only **after** the service reads the record. If Notification Service directly holds a credential to read the whole database, changing the DTO does not reduce the real privileges of a compromised service. Place DTO projection at the **data-owning component**, emit only classified data across interfaces, and enforce access controls at the source and broker.

### 5.4. Avoid "denylisting disallowed fields"

A dangerous pattern is cloning the entire object and deleting a few fields:

```ts
// AVOID for sensitive data: new fields added to the entity
// may accidentally leak when the schema grows.
const unsafePayload = { ...invoice } as Record<string, unknown>;
delete unsafePayload.paymentAccount;
delete unsafePayload.internalRiskNotes;

// Prefer constructing a new object from an approved allowlist.
const safePayload = toNotificationPayload(invoice, "vi-VN");
```

Even an allowlist must be reviewed whenever processing purposes change. "Contains no secrets" does not mean all personal or business data can be shared indiscriminately.

## 6. Data-scoped authorization, not just service names

A service can require different permission levels by operation:

| Component | Needs to do | Must not do just because it shares the network |
| --- | --- | --- |
| Notification | Send notifications for accepted jobs | List all invoices or read payment details |
| PDF Renderer | Read authorized data for one job's PDF | Query all tenants or fetch IdP secrets |
| Analytics | Read metrics from approved datasets | Pull raw personal data beyond statistical needs |
| Search | Index/return results matching actor's view rights | Expose snippets or counts of private documents |
| Backup Agent | Perform backups under dedicated privileges | Grant itself DB admin or delete all backups uncontrolled |
| Deploy Pipeline | Deploy approved artifacts to designated workloads | Modify IAM, widen data access, or delete audit logs |

To enforce permissions at each boundary, consider:

- **Dedicated workload identities** instead of one shared credential across components.
- **Token audience** bound to the receiving service; an access token for Data API cannot automatically work on Admin API.
- **Action/resource scope:** `invoice:read-for-pdf` may cover a single invoice, not `invoice:*`.
- **Lifetime:** credentials/grants stay valid only as long as truly needed; revoke when a job cancels.
- **Network:** permit connections only to necessary target services, both ingress and egress.
- **Data boundary:** source repository, DB, or service enforces tenant/resource predicates; never trust client-supplied `tenantId`.
- **Audit:** record sensitive data reads, permission changes, and out-of-scope attempts without logging raw sensitive payloads.

**A valid identity does not automatically grant permission to read data.** And permission to read an invoice does not mean Notification should receive the entire invoice when it only needs status updates.

## 7. Tenant- and resource-scoped data access patterns

Suppose Renderer may read data only to produce a PDF for an authorized invoice. Invoice Service can issue a bounded grant:

```json
{
  "issuer": "trusted-job-grant-service",
  "subject": "pdf-renderer-workload",
  "audience": "invoice-data-service",
  "tenantId": "tenant-A",
  "invoiceId": "inv-1402",
  "actions": ["invoice:read-for-render"],
  "expiresAt": "2026-12-03T09:10:00Z",
  "grantId": "grant-2048"
}
```

This is only a **conceptual payload**, not a complete security-grade token. In a real system, the grant issuer verifies authorization and job state; the verifier checks signature/authentication, issuer, audience, subject, action, resource, expiration, and revocation. Renderer must not hold the signing secret or extend grants indefinitely on its own.

### 7.1. Service checking policy before returning data

```ts
type VerifiedWorkload = {
  workloadId: string;
};

type VerifiedJobGrant = {
  subject: string;
  tenantId: string;
  invoiceId: string;
  actions: ReadonlyArray<string>;
  expiresAtMs: number;
  grantId: string;
};

async function getInvoiceForPdf(
  worker: VerifiedWorkload,
  rawGrant: string,
  requestedInvoiceId: string
): Promise<InvoicePdfData> {
  // Provided by a supported verifier; checks issuer/audience,
  // verifies token authenticity, timestamps, and allowed grant type.
  const grant: VerifiedJobGrant =
    await trustedGrantVerifier.verify(rawGrant, "invoice-data-service");

  if (
    grant.subject !== worker.workloadId ||
    grant.invoiceId !== requestedInvoiceId ||
    !grant.actions.includes("invoice:read-for-render") ||
    !Number.isSafeInteger(grant.expiresAtMs) ||
    Date.now() >= grant.expiresAtMs
  ) {
    throw new ForbiddenError();
  }

  // If the job was canceled or the grant revoked, do not return data.
  const validJob = await jobPolicy.isActiveAndAuthorized(grant.grantId);
  if (!validJob) {
    throw new ForbiddenError();
  }

  // Scope is enforced in the query from the verified grant, not worker request parameters.
  const invoice = await invoiceRepository.findForPdf(
    grant.tenantId,
    grant.invoiceId
  );
  if (!invoice) {
    throw new NotFoundError();
  }

  // Project only a DTO containing fields truly needed for rendering.
  return invoicePdfMapper.toPdfData(invoice);
}
```

This is **architectural pseudocode**, assuming `VerifiedWorkload` comes from a trusted workload-authentication channel and library components are properly implemented. Failures of `jobPolicy` and the verifier must fail closed, behavior under long jobs or changing permissions must be checked, and raw database entities with extra fields must never be returned.

### 7.2. Constraints at the repository/data boundary

```sql
SELECT invoice_id, issued_at, recipient_name, line_items, total_amount
FROM invoices
WHERE tenant_id = :verified_tenant_id
  AND invoice_id = :grant_invoice_id
LIMIT 1;
```

In this example, both parameters must come from the **verified grant**, not `tenantId` and `invoiceId` values a worker can freely supply and have trusted. SQL queries must use driver parameter binding and proper structures.

Database scoping also depends on document policies: even within one tenant, not every invoice has the same read permissions. For complex access rules, the source service must apply ownership, delegation, and state policies before returning information.

### 7.3. Why grants in code alone are not enough

If Renderer is compromised **and** also holds a SQL credential that can read every tenant, it can bypass the function above and query directly. Broad DB paths must be removed from Renderer, or independent database privilege boundaries must be enforced. The goal is **no easy alternative path to the same data**.

## 8. Event bus and queues: leaks can happen through fan-out

Event-driven systems decouple producers and consumers, yet they also spread data widely. Sending an event to many consumers does not mean every consumer needs the same payload.

### 8.1. Mandatory questions for a topic/event

1. **To whom** is the event broadcast, and how is consumer identity verified?
2. Does the broker enforce appropriate topic/partition/subscription ACLs?
3. Does the payload carry personal data, secrets, or financial details?
4. Which consumers need raw data, and which only need state notifications?
5. How long are events retained; can replaying from the beginning leak old data to a new consumer?
6. Do DLQs (dead-letter queues), monitoring, or debug sinks receive the **full payload**?
7. Are tenant isolation and data classification preserved when replicating to analytics/test?
8. When a consumer's privileges are revoked, how are credentials/ACLs, existing subscribers, and copied data handled?

### 8.2. Splitting contracts by purpose

Instead of a single `InvoiceEverythingChanged` event containing all fields, use:

- `InvoiceIssued`: event ID, invoice ID, status; source sends only fields needed by approved subscribers.
- `NotificationRequested`: notification ID, template, and minimally scoped recipient details.
- `PdfRenderRequested`: job ID, invoice ID; renderer fetches its allowed DTO via a grant.
- `InvoiceMetricsUpdated`: aggregated values or classified metrics for analytics.

**There is no universal structure for every system.** Splitting topics/events must balance ordering, consistency, idempotency, and consumer count. If you split topics while every service still shares a full-privilege broker account and a DLQ storing full payloads accessible to everyone, boundaries can still break.

### 8.3. Never trust queue payloads as proof of authorization

```json
{
  "jobId": "job-381",
  "tenantId": "tenant-A",
  "invoiceId": "inv-1402",
  "requestedBy": "user-12"
}
```

The payload above is merely **job-descriptive data**; it does not prove `user-12` is authorized to read the invoice or that the job is still valid. Workers should fetch the job record from a trusted source or verify a policy-issued grant. If an actor can enqueue arbitrary messages, trusting `tenantId` in JSON becomes an authorization bypass.

## 9. Shared databases: easy during development, hard to bound privileges

When multiple services share one database and one full-privilege user, code-level compartmentalization may **not be enforced**.

### 9.1. Three common options

| Model | Advantages | Risks / trade-offs |
| --- | --- | --- |
| **Shared DB, shared account** | Easy to start, minimal ops | One credential can read/write data outside its responsibility |
| **Shared DB, scoped roles/schemas** | Can restrict tables/actions per service | Managing grants, migrations, indirect permissions, and privileged statements |
| **Data owner API / service boundary** | Consumers access data via API with policies and purpose-built DTOs | Added dependency, latency, need to secure service-to-service calls |
| **Database partitioning by data/tenant** | Can increase isolation upon credential compromise | Data management, connections, backups, migrations, and cost complexity |

No single model is mandatory for all apps. Yet if your threat model views Notification as an exposed surface, giving Notification SQL read rights over all invoices is a **risk to address**, even if current code does not query those tables.

### 9.2. Example: limiting database permissions by task

Suppose Notification only needs to read delivery status stored in a dedicated schema. A DB role for Notification can be limited to notification-status tables, with no read access to payment tables or secrets.

```sql
-- Conceptual illustration only. Execute under authorized DB management workflows.
GRANT USAGE ON SCHEMA notification TO notification_app;
GRANT SELECT, INSERT, UPDATE
ON notification.delivery_status TO notification_app;

-- Do not grant SELECT on invoice.payment_details,
-- identity.credentials, or other tables to notification_app.
```

This is not a complete deployment script: beforehand you must create the role, configure default privileges and role inheritance, inspect public grants, views/functions that could expose data, sequence permissions, and bypass mechanisms. Exact requirements depend on the database engine and actual schema.

If using an Invoice Data API instead of direct DB access, the source component must check **workload identity, job grant, tenant, and action** rather than exposing a `GET /invoices/all` endpoint to every internal service.

### 9.3. Row-Level Security and the limits of tenant context

RLS can be a useful layer against queries that forget a tenant filter; however, if a service account can bypass RLS or a compromised process can set an arbitrary tenant context and run arbitrary SQL, RLS **may not** prevent cross-tenant access.

To evaluate, check:

- Does the actual DB role have RLS bypass, table ownership, or out-of-scope privileges?
- How is tenant context bound to the verified identity?
- Can connection pooling leak tenant context across requests?
- Do users/workflows **within the same tenant** have different permissions?
- Do migration, backup, or analytics accounts hold broad rights and receive separate protection?

Do not treat the name "RLS" as sufficient proof; test with the **actual DB identity and real access paths**.

## 10. Metadata, logs, and observability also require need-to-know

A system can lock down database rows and still leak data through:

- Search indexes and snippets containing sensitive data.
- Invoice counts, total revenue, or customer names in metric labels.
- Distributed tracing capturing request/response bodies or tokens.
- Logs containing `Authorization` headers, session cookies, or full event payloads.
- Error reporting saving stack traces alongside environment variables/credentials.
- Audit events embedding copies of customer profiles instead of minimal action details.

### 10.1. Scoping purpose for each observability store

| Component | Needed information | Information normally not needed |
| --- | --- | --- |
| Metrics | Request counts, latency, aggregated errors | Customer names, access tokens, invoice contents |
| Tracing | Correlation/span IDs, dependencies, timing | Raw payment bodies or secrets |
| Application logs | Error types, task codes, status, allowed identifiers | Passwords, cookies, private keys, personal data unneeded for investigation |
| Audit | Who performed the sensitive action, resource, timestamp, outcome | Copies of full document contents or secrets |
| Alerting | Incident type, blast zone, investigation reference | Raw datasets pushed to lower-privilege notification channels |

**Strip fields before emitting events**, rather than emitting full objects and hoping every consumer redacts properly. Manage retention, access permissions, exports, and prevent production data from being copied to test environments.

### 10.2. Do not turn correlation IDs into sensitive data

Correlation IDs should be opaque identifiers that reveal neither secrets nor business data. Never use session tokens, full emails, or capability strings as request IDs. When user correlation is needed, use policy-compliant identifiers and control who can view them.

## 11. Caches, CDNs, and temporary files: easily overlooked boundaries

### 11.1. Caching results by authorization

A cache keyed solely by `invoice:<invoiceId>` can return data for the wrong tenant or user if IDs are not globally unique or policies change. Adding tenant to the key reduces some risk, yet is **insufficient** for private documents within the same tenant.

```ts
// Counterexample: caching a response approved for user A
// and returning it to user B without authorization checks.
const unsafeCacheKey = "invoice:" + invoiceId;

// One piece of a scoped design, not a replacement for AuthZ:
const scopedCacheKey =
  "tenant:" + principal.tenantId + ":invoice:" + invoiceId;
```

You can cache classified data while still enforcing authorization at the delivery point, or key caches by actor/permission version with reliable invalidation. Specify revocation mechanics and acceptable staleness latency.

### 11.2. CDNs and signed URLs

A PDF for tenant A must not be cached as public content if recipient authentication is required. An active signed URL is a **temporary bearer credential**; if leaked in logs or shared, anyone holding the link can access it within the granted scope.

Design must address:

- Appropriate TTL, object scope, and action restrictions.
- Cache headers and how the CDN distinguishes private from public responses.
- Behavior when a user loses permission or a job is canceled.
- Cleanup of exported files and temporary copies, including error-recovery paths.

You cannot revoke a PDF already downloaded by a recipient simply by expiring its link. Need-to-know also asks **whether exporting data out of the system is truly necessary**.

## 12. Compromised component: limiting the blast radius

Assume the file-parsing library in PDF Renderer suffers a code-execution vulnerability. The attacker can run code inside the **renderer workload**.

### 12.1. Uncompartmentalized design

```text
Malicious file
   ↓
Renderer compromised
   ↓
Shared service account + full-privilege DB credential
   ↓
Reads all invoices, payments, identities, and secrets
   ↓
Connects freely to control plane / backups / logs
   ↓
Nearly entire SaaS impacted
```

### 12.2. Design with need-to-know

| Boundary | Design decision | Contained damage |
| --- | --- | --- |
| **Task grant** | Renderer can read only the job's data briefly | Cannot list or read arbitrary invoices |
| **Workload identity** | Dedicated identity, no Invoice API credentials | Compromising renderer does not yield API privileges |
| **Data boundary** | Data API/DB verifies tenant/resource/action | Does not rely solely on renderer-supplied parameters |
| **Network egress** | Allow calls only to needed services; block control plane and external destinations | Reduces lateral movement and exfiltration |
| **Secret management** | Do not mount signing keys, DB admin credentials, or cloud root | Limits post-RCE capabilities |
| **Runtime isolation** | Appropriate sandbox, filesystem/process permissions, and quotas | Reduces impact on host and neighboring workloads |
| **Audit** | Permission and data-download events stored outside renderer's delete rights | Preserves detection and forensics |
| **Recovery** | Ability to stop worker, revoke grants, rotate image/credentials | Reduces abuse window |

**Trade-off:** Renderer still has to see the plaintext of the **document currently being rendered**, so an RCE at that exact moment can expose that job's data. Compartmentalization **narrows the scope**; it cannot make a component actively processing sensitive data completely immune.

### 12.3. Independent enforcement or mere promises in code?

If Renderer holds a full-privilege SQL key while current code happens to call only `findByIdAndTenant`, an attacker with code execution can simply issue different queries. Code-level boundaries are not independent of a compromised process.

If Renderer holds only a per-job grant and the data store denies every other resource, the attacker must bypass an **enforcement point external to Renderer**. That is the crucial difference between a "coding convention" and a real security boundary.

## 13. Temporal compartmentalization and control privileges

Need-to-know also has a **temporal** dimension:

- A worker needs data while processing, not permanently after the job finishes.
- An integration needs credentials when calling a provider, not production credentials baked into build images.
- An operator needs incident-investigation rights during an approved window, not standing permanent admin access.
- A new event consumer needs data from onboarding onward or within an allowed replay window, not automatic access to all historical data.

### 13.1. Release privileges must not include data-grant privileges

A pipeline may deploy Notification Service, yet **should not** have permission to grant Notification a DB role reading payment tables or edit broker ACLs to consume sensitive topics.

Permission changes must go through appropriate policies and approvals; deploying a new manifest must not implicitly expand workload identity, secret mounts, or data-read rights beyond baseline.

Even when deploy and IAM permissions are separated, deploying **arbitrary code** into a service that already holds data-read rights can abuse that service's legitimate scope. Therefore, verify artifact provenance, runtime privileges, and networking—not just the deploy role's name.

## 14. Integration paths: do not open the whole database for a small need

Suppose an SMS provider needs **a phone number and message text**. It does not need permission to query the customer database, fetch invoices, or read audit logs.

A safer flow:

1. Notification Service verifies the job and sending policy.
2. Fetches only the allowed recipient address and template from Data Service within scope.
3. Sends the minimal payload to the provider over an authenticated TLS API.
4. Receives delivery status, stores required metadata, and limits retention.
5. Never sends sessions, passwords, private keys, or payment details to the provider.

If the provider carries its own risks or processes data in another region, integration decisions must account for contracts, data residency, retention, and applicable business policies. Never confuse "the provider uses HTTPS" with "the provider needs all the data."

## 15. Checking scope expansion through metadata

A seemingly minimal flow can still leak information:

- **Tenant ID** combined with a list of invoice IDs can allow inferring business activity.
- **Event timestamps and frequency** can reveal transaction cadence.
- **Object storage paths** can embed customer names or personal data.
- **Search snippets** can disclose content a user is not authorized to view.
- **Error messages** can reveal whether an invoice or account exists.

Need-to-know must evaluate **metadata**, not just `password` or `paymentAccount` fields. Use opaque IDs, aggregated metrics, stripped metadata, consistent error responses, and search/log access policies.

Do not assume that replacing emails with a fast hash achieves anonymization. Hashed values can be guessed or re-linked depending on context. When statistical metrics are needed, evaluate aggregation levels and re-identification risk for the use case.

## 16. Negative testing: proving components do not know what they do not need

A test proving "renderer successfully generates a PDF" does not prove it cannot read out-of-job data. Add tests running under **each component's real identity** at protected boundaries.

| Scenario | Test within authorized bounds | Expected outcome |
| --- | --- | --- |
| Renderer tries reading another job's invoice | Use valid grant for invoice A to access invoice B | Data API denies |
| Renderer tries reading another tenant | Use same identity/grant against tenant B | No data returned |
| Notification tries reading payments | Use notification identity to call Payment API/DB | Denied |
| Notification receives extra event fields | Diff event schema against approved allowlist | Contains no payment data, secrets, or extra fields |
| Unknown consumer subscribes to topic | Create consumer without ACL in test environment | Broker denies |
| Canceled job | Cancel job then request new grant or reuse revoked grant | Denied/unable to read further per policy |
| Cross-tenant cache | Tenant B actor requests tenant A's cached item | Does not receive unauthorized response |
| Analytics accesses raw data | Use analytics identity to query out-of-scope detailed dataset | Denied |
| Search/metadata | User without permission searches private documents | No snippet, count, or existence leaked |
| Workload queries vault | Use renderer/notification identity to list/get admin secrets | Denied |
| Lateral egress | Workload calls admin/internal endpoint outside allowlist | Network or API denies |
| Audit | Application tries deleting logs of its own access | No permission |
| Policy outage | Simulate Data/Grant Policy Service failure | Does not release sensitive data without verification |
| Schema evolution | Add a sensitive field to the source entity | DTO/event does not automatically expose the new field |

### 16.1. Testing services and repositories independently

In **service tests**, verify DTO mapping and policies return only permitted fields. In **repository integration tests**, seed at least two tenants and actors with different roles to verify queries/DB roles do not exceed scope. In **end-to-end tests**, exercise the real API, event topics, workers, object store, and cache.

Testing only that a `canRead()` helper returns `false` is not enough: a new endpoint might simply **forget to call** that helper. Exercise the access path directly from the unauthorized component.

### 16.2. Property-based and mutation testing

A worthwhile invariant to verify:

> For any render job granted permission only to read invoice A, every request to read invoice B != A must be denied, even when B belongs to the same tenant.

To check whether tests are sensitive enough, intentionally drop the `invoice_id` predicate or add a sensitive field to the entity in a test branch and verify the suite fails. This catches "false-green" test suites that only cover happy paths.

## 17. Post-deployment drift and common-mode compromise

An initially well-compartmentalized architecture can degrade:

- A shared secret is temporarily granted to multiple services and never revoked.
- New IAM/RBAC or broker ACLs let a consumer read the entire topic.
- NetworkPolicy is opened to the whole namespace to work around a timeout.
- A `getAll` endpoint is added to Data API for "internal use" without AuthZ.
- Event schemas gain sensitive fields that existing consumers still receive.
- A worker gets bound to a higher-privilege service account due to a deployment mistake.
- Production data is copied to test, analytics, or inadequately protected debug storage.

### 17.1. Reconciling three states

| State | What to compare |
| --- | --- |
| **Security baseline** | What components must not read; invariants for scope, network, and control privileges |
| **Desired state** | Approved IAM, broker ACLs, manifests, API schemas, secret mounts, and policies |
| **Actual state** | Live credentials, running workloads, actual access, data in events/caches/logs, and effective permissions |

A line of config in Git does not guarantee runtime matches it. Check at the end of pipelines and post-deploy; detect lingering temporary rights, new topics missing ACLs, and consumers receiving unapproved fields.

### 17.2. Shared dependencies to evaluate

Multiple components can live in separate repositories yet still share:

- One identity provider or service account authorized to mint all credentials.
- One admin token modifying IAM, broker ACLs, database grants, and audit.
- One KMS key decrypting data across every tenant and service.
- One CI pipeline authorized to deploy arbitrary code to every workload.
- One log/backup account able to erase all evidence and recovery data.

These are **common-mode compromise points**. Compartmentalization is not just splitting data on a diagram; it also means limiting the privileges of systems **that can alter boundaries**.

## 18. Architectural trade-offs

| Option | Benefits | Cost or residual risk |
| --- | --- | --- |
| Per-consumer minimal DTOs | Less data spreads to other components | Schema and feature-change management |
| Short-lived per-job grants | Reduces exposure window and scope | Extra issuance, verification, and revocation overhead |
| Data owner API | Centralized policy at data owner, easier auditing | Added dependency, latency, and load on source service |
| Separate DB roles/schemas | Reduces exposure from a compromised credential | Complex role, grant, and migration management |
| RLS or data partitioning | Bounds cross-tenant queries when properly configured | Role bypasses, context leaks, and operational cost to evaluate |
| Per-data-class topics/ACLs | Bounds consumers and broad replays | More topics, permission management, and schemas |
| Aggregated analytics data | Reduces volume of raw sensitive data | Granular ad-hoc analysis capability may drop |
| Separate control plane/runtime | Workloads cannot self-escalate | Requires approval and recovery workflows |
| Network egress limits | Reduces lateral movement and exfiltration | Requires dependency inventory to avoid breaking valid flows |

**Smaller pieces are not automatically safer.** Compartmentalization adds APIs, identities, dependencies, and misconfiguration points. Every boundary needs a threat model, an owner, and tests proving its value. If two services still share all privileges, splitting their deployments increases operational work without shrinking the blast radius.

## 19. Practical scenario: redesigning an invoicing platform

### 19.1. Current state

```text
Internet -> API Gateway -> Invoice API -> Shared PostgreSQL
                                      -> Notification Service
                                      -> PDF Renderer
                                      -> Analytics Service

DB Account:
  app_shared can read/write every table of every tenant.

Events:
  invoice.updated contains the entire InvoiceRecord
  (including address, payment details, internal notes).
  All consumers use the same broker credential.

Secrets:
  One MASTER_SECRET is present in all containers.

Jobs:
  Queue payload contains tenantId, invoiceId, userId.
  Workers trust those fields and call the DB using app_shared.

Logging:
  Every service logs full event payloads in debug mode.

Deployment:
  CI can modify service accounts, IAM, and broker ACLs.
```

### 19.2. Tasks

1. Identify at least **six paths** where data or privileges cross need-to-know boundaries.
2. Redraw compartments for **Invoice**, **Notification**, **PDF**, **Analytics**, **Identity/Secrets**, and **Operations**; state who may access which source.
3. Define a minimal `InvoiceIssued` payload and a dedicated DTO for PDF Renderer. Explain why they should not contain the same data.
4. Propose a per-job grant issuance and Data Service verification mechanism; explain how wrong-tenant or wrong-invoice requests are rejected.
5. Design DB roles/API policies and broker ACLs; evaluate indirect privileges through deployment.
6. Write at least **five negative tests** and one positive test proving business operations still work.
7. Name two residual risks after redesign and how to monitor, revoke, or recover.

### 19.3. Reference solution guidance

**Out-of-scope paths:** Notification reads payment data via shared DB; Renderer reads every tenant using broad credentials; events send full entities to unneeded consumers; shared broker credential spans all topics; `MASTER_SECRET` resides inside workers handling untrusted input; logs retain full payloads; CI can widen any component's privileges; queues trust `tenantId` modifiable by producers/consumers.

**Alternative design:** Invoice Service owns invoice data and enforces resource-level AuthZ; Notification receives minimal recipient info or a job ID; PDF Renderer uses a per-invoice/job grant to request the exact DTO; Analytics receives approved aggregates or datasets; dedicated secrets and roles per workload; narrowed broker ACLs, egress, and deploy rights.

**Negative tests:** Notification reading the payment table must be denied; Renderer using a grant for A to read B must be denied; a new consumer cannot subscribe to sensitive topics; worker cannot obtain `MASTER_SECRET`; logs contain no payment fields; canceled jobs receive no new grants; CI cannot attach a data-reading IAM role to itself.

**Positive test:** a valid invoice is issued, notification is delivered, and renderer generates the PDF for the exact job while analytics still receives approved metrics.

**Residual risks:** a compromised Renderer holding an active grant can expose that job's data; mitigate with sandboxing, short lifetimes, network controls, and monitoring. The grant-issuing service or infrastructure admin accounts can concentrate authority; mitigate with separation of duties, auditing, and independent protections.

## 20. Sample Architecture Decision Record (ADR)

```text
ADR-052: Need-to-know across Invoice Platform components

Context:
- Multi-tenant SaaS comprising Invoice API, Notification, PDF, and Analytics.
- Shared DB role, broker credentials, and MASTER_SECRET create risk
  that one compromised component can read data outside its task.

Decision:
- Invoice Service owns invoice data and enforces resource-level AuthZ.
- Consumers receive purpose-scoped minimal events/DTOs and topic ACLs.
- Renderer uses its own workload identity and short-lived per-job/invoice grants.
- Remove global DB access from renderer and notification.
- Separate DB, broker, secret, and network rights by service and environment.
- Omit unnecessary sensitive data from logs, metrics, and DLQs.
- CI/deploy identity cannot self-grant IAM, edit ACLs, or mount broad secrets.
- Verify actual state and detect drift post-deployment.

Alternative not chosen:
- Keep all components sharing the entire DB/secrets for simplicity.

Trade-offs:
- More data contracts, policies, and integration tests.
- Must design caching, retries, and behavior when Data Service is unavailable.

Acceptance tests:
- Components cannot read data or secrets outside their purpose.
- Wrong-tenant, wrong-invoice, expired, and revoked grants are rejected.
- Events/schemas do not automatically expose sensitive fields when source models expand.
- Consumers cannot subscribe to unauthorized topics.
- PDF generation, notifications, and analytics continue working properly.

Residual risks:
- A compromised Renderer can read data for its currently granted job.
- Grant Service and control plane remain sensitive points requiring protection.
```

## 21. Pre-implementation design review checklist

- [ ] Data is classified and security compartments are defined by function/asset.
- [ ] Each component knows only the fields strictly required for its task.
- [ ] Every component-to-component path verifies identity, action, resource, and audience.
- [ ] Events/DTOs use allowlists and never return raw entities with sensitive fields.
- [ ] Queue payloads are never treated as self-standing proof of authorization.
- [ ] Broker ACLs restrict topics/subscriptions/replay and DLQ access.
- [ ] Database roles or Data APIs do not grant consumers read access to all tables for convenience.
- [ ] Service and repository layers enforce tenant/resource scope on queries.
- [ ] Permissions among users in the same tenant and cross-tenant sharing grants are policy-checked.
- [ ] Credentials/secrets are separated by service, environment, and purpose; no unnecessary shared master keys.
- [ ] Per-job grants have TTLs, revocation status, and scope enforcement at the receiver.
- [ ] Caches, CDNs, search, temp files, and signed URLs do not leak data outside actor/tenant.
- [ ] Logs, metrics, traces, and audit capture only purpose-needed data and no raw secrets.
- [ ] Network ingress/egress restricts each component's communication paths.
- [ ] Runtime identities cannot alter their own IAM/roles, broker ACLs, secret mounts, or policies.
- [ ] Data Service / Policy Service error handling never turns missing checks into new privileges.
- [ ] Real negative tests cover cross-tenant, cross-job, broker, secrets, and workload scenarios.
- [ ] Compromised-component scenarios exist with evidence of bounded blast radius.
- [ ] Drift is monitored across IAM, DB grants, event schemas, networks, and deployment configs.
- [ ] Trade-offs, shared dependencies, and residual risks are recorded in an ADR.

## 22. Self-assessment questions

1. How does need-to-know differ from least privilege, and how do they reinforce each other?
2. Should a component with a TLS connection and valid token automatically receive the entire entity?
3. Why does splitting into many microservices while sharing one DB admin account fail to ensure compartmentalization?
4. What do allowlist DTOs protect, and why do DTOs not replace access controls at the data source?
5. In what ways can an event bus leak data through topics, DLQs, or replay?
6. Why do `tenantId` and `userId` in a queue payload not prove a job is authorized?
7. Does RLS protect against every case of a compromised service process? What else must be checked?
8. When Analytics only needs aggregated figures, why not grant read access to all raw invoices?
9. What risks remain if Renderer is compromised while holding an active grant for one invoice?
10. Why must data in logs, metrics, and search snippets also follow need-to-know?
11. If a CI token can mount secrets and widen IAM for every workload, which compartmentalization boundary has weakened?
12. How would you test to prove Notification cannot read any tenant's payment data?

**Remember:** **Need-to-know between components means ensuring each part receives, accesses, and retains only the information serving its exact task.** Compartmentalization must go beyond microservice diagrams: constrain data in APIs/events, permissions at data boundaries, secrets and workload identities, storage/observability, time windows, and the control plane. By combining least privilege, complete mediation, secure defaults, and compromised-component testing, systems dramatically shrink the blast radius even when one defense layer fails.
