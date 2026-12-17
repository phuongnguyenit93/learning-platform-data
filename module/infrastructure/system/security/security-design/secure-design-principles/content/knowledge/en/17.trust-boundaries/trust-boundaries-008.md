# Conditions Required for Data Crossing a Boundary

## Learning Objectives

After this lesson, you will be able to:

1. Identify **trust boundaries** between clients, gateways, services, queues, workers, databases, object storage, and third parties.
2. Explain the conditions required before allowing data across a boundary: **provenance, identity, authorization, scope, format, integrity, freshness, confidentiality, and intended use**.
3. Distinguish **authentication (AuthN)**, **authorization (AuthZ)**, **source/message verification**, **input validation**, and **output controls**; never substitute one condition for the others.
4. Design safe handling of untrusted data across APIs, webhooks, queues, files, databases, caches, and callbacks without accidentally expanding privileges.
5. Apply **least privilege, secure defaults, complete mediation, defense in depth**, and **fail securely** when a boundary fails or is attacked.
6. Build negative test tables, data flow diagrams, and **Architecture Decision Records (ADRs)** to evaluate architectural decisions before deployment.

## 1. Opening Story: "Internal" Data That Cannot Be Trusted

A document-management SaaS platform has the flow:

```text
Browser → Public API → Queue → PDF Worker → Object Storage → Email Service
```

When a user requests a report export, the API puts a message onto the queue:

```json
{
  "userId": "u-17",
  "tenantId": "tenant-A",
  "documentId": "doc-901",
  "outputPath": "exports/doc-901.pdf",
  "role": "admin"
}
```

The worker reads the message and assumes that because it came from an "internal queue," every field is trustworthy. It selects the tenant, opens the document, and writes the file to `outputPath` from the message. However, another producer permitted to publish to the queue was compromised; the attacker sends organization B's `tenantId`, swaps `documentId`, and picks an out-of-job storage path.

**The queue transported the message properly. The bug lies in how the worker decided to trust the data after it crossed a boundary.**

To prevent this flaw, the worker must distinguish:

- **Message provenance:** Who is the authenticated producer? Are they allowed to create this type of job?
- **Business context:** Is the job real, still valid, and approved by an authoritative system?
- **Data permissions:** Are the actor/job permitted to read that specific document in that specific tenant?
- **Control data:** Are `outputPath`, `role`, and `tenantId` treated as self-authorizing?
- **Output:** Where may the worker write results, who may download them, and how long will files persist?

> **Core message:** Data crossing a trust boundary should only be accepted and used **within its verified scope**. "On the internal network," "sent over TLS," "valid JSON," or "has a token" are never sufficient to conclude data is safe for every purpose.

## 2. What Is a Trust Boundary a Boundary Of?

A **trust boundary** is the point where data or requests move between zones with **different trust levels, control, identities, or policies**. When data crosses a boundary, the receiving side must re-decide which attributes are trusted, which must be verified, and which actions are permitted.

Boundaries can lie between:

- The Internet and a public API.
- Browser/mobile clients and the backend.
- A gateway and downstream microservices.
- Two services with different identities and privileges.
- An API and a worker consuming jobs from a queue.
- A workload and a secret manager or database.
- A service and a third-party provider's system.
- An untrusted file-parsing process and a higher-privilege host/container.
- Two tenants sharing a database or cache.
- Build/test environments and production.
- The data plane and an administrative control plane.

### 2.1. "Internal" is not a security property

A service running in the same VPC, cluster, or namespace **is not automatically a trusted source**. Network paths restrict reachability, yet do not prove a caller is permitted to access a specific document. Likewise, properly configured TLS protects transit, yet does not prove the inner JSON is business-valid.

Examples:

| Observation | What can be inferred | What is not yet guaranteed |
| --- | --- | --- |
| HTTPS connection succeeds | Channel and peer meet configured TLS conditions | Caller has data permissions or payload is valid |
| mTLS authenticates workload | Peer holds an accepted workload identity | Which end user stands behind it, or permissions on which document |
| JWT passes signature check | Token passes corresponding cryptographic checks | Issuer/audience/scope/expiry if unchecked; whether data is accessible |
| Message on private queue | Broker accepted/stored/delivered under current config | Producer holds business permission, or grant remains active |
| JSON parses into object | Data conforms to parser syntax | Schema correctness, bounds, provenance, and business validity |
| DB query returns record | Credentials and query held technical rights | Request's actor is authorized to receive that record |
| File ends in `.pdf` | Filename carries an extension | File is safe, well-formed, and free of attack payloads |

### 2.2. Separate four questions

1. **Who is speaking?** — authenticate caller, issuer, producer, or workload identity.
2. **What are they allowed to do?** — permissions across action, resource, tenant, lifetime, and context.
3. **Is the data usable?** — format, size, encoding, semantics, provenance, integrity, freshness.
4. **Should this data move onward?** — purpose, allowed fields, data classification, storage/logging, and lifetime.

Never substitute one answer for another. An authenticated user can still send malicious payloads; a validated file can still contain data they are not authorized to access.

## 3. Checklist of Conditions for Data Crossing a Boundary

Conditions apply differently depending on sensitivity and source; not every system needs per-message signing. Nevertheless, designs must have **explicit answers** to these questions.

| Condition | Design question | Common mechanisms |
| --- | --- | --- |
| **Provenance and identity** | Who sent it, on what evidence, can spoofing be blocked? | TLS/mTLS, verified tokens, message signatures/HMAC, IAM |
| **Authority and purpose** | May the principal request this action on this data? | Action/resource/tenant AuthZ, policy at receiver |
| **Schema and size** | Does data match structure, types, bounds, and version? | Schema validation, field allowlists, content-length/size limits |
| **Semantics and state** | Does ID exist, is resource in scope, is state still valid? | Business invariants, scoped queries, transactions, state machines |
| **Integrity** | Was data altered without authorization in transit/storage? | TLS, MAC/signatures per threat model, integrity checks |
| **Freshness / anti-replay** | Is data stale, duplicate, expired, or reused out of purpose? | Timestamps, nonces, TTLs, replay stores, idempotency |
| **Confidentiality** | Should anyone along the path not see the content? | TLS, appropriate encryption, secret handling, access controls |
| **Minimization** | Which fields does the receiver actually need? | DTO/event allowlists, projection, data minimization |
| **Context-appropriate formatting** | Must content be encoded/escaped for its target sink? | Parameterized SQL, HTML escaping, safe file APIs |
| **Resources and rate** | Can it overload CPU, memory, storage, queues, or downstream? | Quotas, timeouts, max depth, concurrency/rate limits |
| **Audit and revocation** | Can we trace who requested and stop granted rights? | Enforcement-point audits, grant IDs, revocation policy |
| **Failure behavior** | How do we deny when evidence is missing or dependencies fail? | Fail securely, bounded retries, deny by default |

This is an **evaluation framework**, not a "just tick boxes and you're safe" checklist. For example, an event whose producer was authenticated by the broker still requires job authorization and cross-tenant checks at the consumer.

### 3.1. Conditions depend on direction of travel

**Ingress** — data entering a trust zone: authenticate source, validate inputs, limit resources, and authorize prior to sensitive actions.

**Egress** — data leaving a trust zone: verify recipient, purpose, release rights, classification, and strip extra fields; avoid leaking secrets via logs, messages, responses, or third parties.

**East–west** — data moving between internal services: both sender and receiver share responsibility. Senders send no more than needed; receivers do not blindly trust internal sources and auto-grant permissions.

## 4. Drawing Data Flows and Marking Trust Boundaries

```mermaid
flowchart LR
    USER["Browser / Client<br/>untrusted payload"]
    EDGE["API Gateway<br/>AuthN + rate limit"]
    DOC["Document Service<br/>AuthZ + schema"]
    JOB["Job Store / Queue<br/>producer ACL"]
    W["PDF Worker<br/>dedicated identity"]
    DATA["Data API<br/>grant + tenant scope"]
    DB[("Documents DB<br/>restricted DB role")]
    OUT["Object Storage<br/>job-scoped writes"]
    EXT["External Provider<br/>different trust zone"]

    USER -->|"B1: public request"| EDGE
    EDGE -->|"B2: identity context"| DOC
    DOC -->|"B3: job ID + scope"| JOB
    JOB -->|"B4: job event"| W
    W -->|"B5: job grant"| DATA
    DATA -->|"B6: scoped query"| DB
    W -->|"B7: restricted output"| OUT
    DOC -->|"B8: outbound data"| EXT
```

Each edge B1–B8 must be evaluated. Never assume every edge shares the same trust level just because all sit on a private network.

### 4.1. Per-boundary matrix

| Boundary | Data / source | Especially critical conditions | Enforcement point |
| --- | --- | --- | --- |
| **B1 Client → Gateway** | Body, cookies, headers, URL | Size, AuthN, rate limits; never trust client roles/tenants | Gateway/API |
| **B2 Gateway → Service** | Principal, claims, trace context | Trusted link, strip spoofed headers, resource AuthZ | Service |
| **B3 Service → Queue** | Job ID, actor, approved scope | Only allowed producers, minimal payload, durable job record | Service and broker |
| **B4 Queue → Worker** | Potentially stale or replayed event | Verify job, state, idempotency, TTL, and scope | Worker and job/grant service |
| **B5 Worker → Data API** | Workload identity and grant | Audience, action, resource, tenant, expiry, revocation | Data API |
| **B6 Data API → DB** | Scoped query | DB privileges, transactions, row scope, SQL parameter binding | Repository/DB |
| **B7 Worker → Storage** | Generated file | Server-issued object key, minimal write rights, quotas, retention | Storage API/policy |
| **B8 Service → Provider** | Data needed by third party | Data minimization, approved destinations, partner credentials, audit | Service/egress gateway |

### 4.2. Draw more than just "happy path" arrows

Look for secondary paths to the same data:

- Does the worker hold direct DB credentials bypassing the Data API?
- Can exports be downloaded via signed URLs without checking at download time?
- Do logs, search indexes, caches, DLQs, or backups hold copies outside the main path?
- Do admin endpoints/batch scripts skip policies?
- Do clients call object stores or providers directly unobserved by the service?

If a permission bypass remains, adding validation at the main API **does not finish boundary design**.

## 5. Ensuring Identity and Provenance Without Trusting Self-Declared Labels

### 5.1. AuthN is an input to decisions, not AuthZ

Suppose a token proves user `u-17` belongs to tenant A. A request must still be denied if the user tries deleting a document they may only read, or a document belonging to tenant B.

Principles:

- Verify **evidence** (sessions/tokens/workload identities) rather than trusting `userId` fields.
- Check permissions on the **actual action and resource** at the receiver.
- Never let parsed data or TypeScript principal types replace runtime evidence.
- When supporting delegation, verify issuer, actor, audience, scope, TTL, and resources; never let services self-assert `actingAsAdmin`.

### 5.2. Never trust client-controllable headers

```http
GET /documents/doc-901 HTTP/1.1
Host: api.example.invalid
X-User-Id: admin
X-Tenant-Id: tenant-B
X-Role: owner
```

These headers **are not permission evidence**. Systems may let a gateway inject verified-context headers only when the gateway strips/overwrites all client-supplied values and the backend accepts requests solely over an authenticated link with no direct unguarded access.

In service-to-service calls, mTLS authenticates workloads; carrying end-user identity requires verified delegation/token mechanisms at the receiving service. **mTLS proves caller workload, not user permissions on specific documents.**

### 5.3. Queue producer identity differs from job authority

A broker may identify the producer as `document-api` and permit publishing. Yet the initiating user may lose permissions after enqueue; producer authentication **does not replace checking job state at execution time**.

Safer messages usually carry a **job ID and required identifiers**, while the worker retrieves scope from an authoritative job store. If using self-contained grants, verify issuer, audience, action, resource, expiry, and revocation rules.

## 6. Schemas, Types, Bounds, and Canonicalization

### 6.1. Still validate after parsing

A syntactically valid JSON request can still contain:

- `tenantId` intentionally targeting another tenant.
- `role: "admin"` attempting self-escalation.
- `maxItems: 100000000` causing resource exhaustion.
- `sortField` or `filter` steering SQL statements if concatenated unsafely.
- `filePath: "../another-tenant/secrets"` attempting out-of-directory access.
- Deeply nested objects or arrays with millions of elements.
- Unknown fields not in the contract that get mapped straight to the database.

Validation should include **pre-parse body limits**, schemas/versions, types, lengths, value domains, structural depth limits, field allowlists, and business rules; for files, also decompression limits and processing time bounds.

### 6.2. Allowlist, never mass assignment

```json
{
  "title": "Quarterly Report",
  "isPublished": true,
  "ownerUserId": "someone-else",
  "tenantId": "tenant-B",
  "role": "admin"
}
```

If an API updates documents via `UPDATE document SET ...spread(req.body)`, clients can modify administrative fields outside their editing rights.

**Approach:** user edit contracts accept only fields like `title` and `description`. Values like `ownerUserId`, `tenantId`, and `role` must derive from business workflows/trusted sources with matching permissions—never taken from bodies to grant authority.

### 6.3. Canonicalization and multiple representations

The same meaning can take multiple forms: URL-encoding, Unicode normalization, differing path separators, case folding, special whitespace, duplicate JSON keys, or alternate hostname formats.

If gateway, application, and storage interpret them differently, attackers exploit **parser differentials**: one layer checks string A while a downstream layer executes meaning B.

Mitigations:

1. Pick one explicit parser/contract per format; reject ambiguous inputs or duplicate sensitive keys per policy.
2. Canonicalize strictly per the **data type's semantics** using identical rules across compared layers; never normalize identifiers arbitrarily if doing so alters identity.
3. Validate the data form that **will actually be used**, after controlled decoding/canonicalization.
4. For file paths/object keys, never trust client-constructed paths; map verified IDs to server-determined locations.
5. Avoid inconsistent multi-pass decoding; limit decoding passes and conventions.

**No generic `sanitize()` function is safe for all contexts.** Distinguish input validation from context-specific output encoding/escaping.

### 6.4. Validation and output encoding solve two different problems

- **SQL:** use prepared statements/parameter binding; never concatenate arbitrary `sortField` values. For non-bindable column identifiers, use an allowlist of valid values.
- **HTML:** context-encode data for HTML text/attribute sinks at render time; never trust upstream "tag stripping."
- **Shell:** avoid building shell commands from input; use APIs taking separate arguments and restrict invoked binaries.
- **URL:** parse with standard APIs, check scheme/host/port/destination, and handle redirects before fetching; never rely solely on `startsWith()`.
- **Filesystem:** use safe APIs and path resolution within sandboxes/permissions; consider symlinks, mounts, and races per threat model.

A valid value like document title "`<b>Report</b>`" can still cause XSS if inserted raw into HTML as markup. That value need not be banned on input; it must be rendered **as text** on output.

## 7. API Example: Authenticating Principal, Validating Payload, and Scoping DB

This is **architectural TypeScript pseudocode**, not a standalone runnable handler. It assumes trusted middleware verified the request, schema/policy helpers are properly implemented, and repositories use parameterized queries.

```ts
type VerifiedPrincipal = {
  userId: string;
  tenantId: string;
};

type UpdateDocumentInput = {
  title: string;
  expectedVersion: number;
};

async function updateDocumentBoundary(
  principal: VerifiedPrincipal,
  rawBody: unknown,
  documentId: string
): Promise<UpdatedDocument> {
  // HTTP body limits already enforced prior to JSON parsing.
  if (!principal.userId || !principal.tenantId) {
    throw new UnauthorizedError();
  }

  // Schema: object with EXACTLY permitted fields, bounded title length,
  // and valid integer expectedVersion.
  const input: UpdateDocumentInput =
    updateDocumentSchema.strict().parse(rawBody);

  const current = await documentsRepository.findInTenant(
    principal.tenantId,
    documentId
  );
  if (!current) {
    throw new NotFoundError();
  }

  if (!(await documentPolicy.canEdit(principal, current))) {
    throw new ForbiddenError();
  }

  // At write time, still bind tenant, state, and current version.
  const updated = await documentsRepository.updateIfAuthorized({
    tenantId: principal.tenantId,
    actorId: principal.userId,
    documentId,
    expectedVersion: input.expectedVersion,
    newTitle: input.title
  });
  if (!updated) {
    // Conflict or permission/state change: do not confirm success.
    throw new ConflictOrForbiddenError();
  }
  return updated;
}
```

### 7.1. Repository SQL rules

```sql
UPDATE documents
SET title = :validated_title,
    version = version + 1
WHERE document_id = :document_id
  AND tenant_id = :verified_tenant_id
  AND owner_user_id = :verified_actor_id
  AND status = 'draft'
  AND version = :expected_version
RETURNING document_id, version;
```

The SQL assumes **owners may edit only drafts**. If permissions depend on sharing tables, memberships, or other state, enforce those rules within the appropriate transaction/execution point.

Write-time conditional predicates mitigate **time-of-check to time-of-use (TOCTOU)**. Checking permissions at read time followed by unconditional updates can fail if rights/state shift in between.

### 7.2. What the example does not guarantee yet

- TypeScript's `VerifiedPrincipal` is not proof; it must be produced by real authentication.
- `strict()` illustrates schema validators rejecting extra fields; use tested libraries/versions.
- Repository and policy in the same process do not create independent isolation if RCE hits and DB credentials are overly broad.
- Database roles, data-access services, and RLS (if used) must be independently configured and tested per threat model.
- Never log `rawBody` or tokens when schema validation fails.

## 8. Integrity, Message Authentication, and Anti-Replay

### 8.1. TLS protects channels, not business permissions

Properly configured and verified TLS protects confidentiality/integrity over a **single connection leg**. If a message is decrypted at a proxy, queued, and read by consumers, evaluate every boundary past the proxy.

For webhooks, HTTPS does not prove a POST came from the expected provider, especially on public endpoints accepting any caller. Provider signature/HMAC verification, mTLS, or provider-supported authentication may be required.

### 8.2. Verifying webhooks over exact bytes

Signed webhook workflows typically involve:

1. Cap request size and capture the **raw request body** exactly as required by the provider, prior to transforms altering signed bytes.
2. Look up verification keys from **trusted configuration**, never raw keys or key URLs from the request.
3. Compute or verify MAC/signature using the **exact algorithm and format specified by the provider**; use constant-time comparison where required.
4. Check timestamp/freshness or nonce/replay protection if specified by the protocol and threat model.
5. Only after verification succeeds, parse schemas and evaluate **business permissions/state**.
6. Ensure idempotent processing so valid retries never duplicate side effects.

Never invent custom signing/HMAC formats instead of following the provider's spec. Never substitute `JSON.stringify(parsedBody)` for raw bytes if the protocol signs raw bodies, as key order, encoding, or whitespace may differ.

### 8.3. A valid signature can still be an invalid message

A validly signed message that:

- Is expired or replayed.
- Targets an audience for another service.
- Requests resources outside the producer's scope.
- Was created before permissions were revoked.
- Repeats a request ID causing double execution.

… may still need rejection. **Authenticity does not imply authorization or freshness.**

### 8.4. Replay and idempotency are not identical

**Replay protection** stops stale messages or spent nonces from being accepted again within a policy window. **Idempotency** ensures multiple deliveries of the same business request never trigger unintended duplicate effects.

For webhook/provider retries, systems typically need idempotency; never blindly reject valid redeliveries allowed by the provider's retry contract. Store event IDs and processing state durably using uniqueness constraints/transactions to avoid duplicate business effects. Replay-store TTLs must align with retry windows and data policies.

### 8.5. Never rely on clocks as sole proof

Timestamps detect overly old events, yet depend on clock sync and skew tolerances. If an adversary holds a valid token/signature whose timestamp remains inside the window, timestamps **alone do not stop replays**. Evaluate nonces, grant states, event IDs, session revocation, and idempotency as required.

## 9. Queues and Workers: Arriving on the Right Queue Does Not Mean Authorized

### 9.1. Separate transport, producer, actor, and job

A broker message carries at least four context layers:

- **Transport:** broker delivered a message per configuration.
- **Producer:** which workload sent it, and which topics/queues may it publish to?
- **Actor or delegation:** who initiated the business operation and with what permissions?
- **Job:** specific processing request, state, tenant, resource, and lifetime.

Broker ACLs solve only **one piece**: who can publish/subscribe. They do not verify whether `documentId` in the payload belongs to the user's scope, or whether the job was canceled before the worker received it.

### 9.2. Messages should carry verified references, not arbitrary privileges

```json
{
  "eventType": "document.export.requested.v1",
  "eventId": "evt-631",
  "jobId": "job-2048",
  "createdAt": "2026-12-03T03:30:00Z"
}
```

The worker uses `jobId` to query the **Job Service** under its workload identity. That authoritative service defines the job's tenant, approver, readable documents, current validity, completion/cancellation state, and issued grants.

**Do not treat switching from full payloads to job IDs as automatic security.** If the Job Service hands any job to any workload, or the worker holds broad DB privileges to read arbitrary jobs/tenants, the vulnerability persists.

### 9.3. Worker pseudocode with execution boundaries

```ts
type VerifiedWorker = {
  workloadId: string; // From workload AuthN, never from message.
};

type ExportEvent = {
  eventType: "document.export.requested.v1";
  eventId: string;
  jobId: string;
};

async function processExportEvent(
  worker: VerifiedWorker,
  rawEvent: unknown
): Promise<void> {
  const event: ExportEvent = exportEventSchema.strict().parse(rawEvent);

  // Job Service verifies worker rights, job state, and issues
  // grants scoped strictly to the exact resource/action and approved TTL.
  const job = await jobService.acquireAuthorizedJob({
    workerIdentity: worker.workloadId,
    jobId: event.jobId
  });
  if (!job || job.state !== "running") {
    throw new JobNotAuthorizedError();
  }

  // Data API must verify grant and scope at the receiving end.
  const document = await dataApi.readForExport({
    grant: job.readGrant,
    documentId: job.documentId
  });

  const result = await renderInSandbox(document);

  // Object key and write grant are decided by backend/Job Service.
  await outputStore.putForAuthorizedJob({
    writeGrant: job.writeGrant,
    objectKey: job.outputKey,
    bytes: result
  });

  // Record completion durably, supporting redelivered messages.
  await jobService.completeIfCurrent(job.id, job.leaseVersion);
}
```

**This pseudocode illustrates responsibilities**: methods must execute on target services with audience/TTL/revocation checks and retry/transaction handling. `acquireAuthorizedJob` needs **atomic claim/lease** mechanics when workers compete; `completeIfCurrent` must block updates using stale leases. Output writing and job completion ordering must integrate cleanup/idempotency to prevent orphaned outputs on mid-flight worker crashes.

### 9.4. Controlling redelivery and dead-letter queues

- Messages may be delivered multiple times; never assume queues guarantee exactly-once **business effects**.
- Every handler needs idempotency/deduplication or conditional writes.
- DLQs may hold sensitive payloads, metadata, and errors; restrict read access, retention, and redaction.
- New consumers must never default to subscribing/replaying entire topics carrying all tenants' data.
- Never log full messages on schema failure; log event IDs, error types, and minimal permitted metadata.

## 10. Data Leaving a Boundary: Protecting Egress and Avoiding Over-Sharing

Checking inbound data is only half the problem. A service that legitimately retrieves data can still cause incidents by sending excess fields to downstream consumers.

### 10.1. Provide only fields the recipient needs

Suppose Notification Service needs to notify that a document was published. If Document Service emits the full entity—including private contents, customer names, ACLs, and storage keys—the event unnecessarily expands data exposure.

```ts
type DocumentRecord = {
  documentId: string;
  tenantId: string;
  title: string;
  ownerEmail: string;
  privateBody: string;
  internalReviewNotes: string;
};

function toNotificationDetails(doc: DocumentRecord) {
  // Allowlist: only fields needed for this use case.
  return {
    documentId: doc.documentId,
    title: doc.title,
    recipientEmail: doc.ownerEmail
  };
}
```

**Note:** emails can be sensitive data; a slimmer DTO does not automatically permit sharing with anyone. Consumers still need proper identity, purpose, scope, and retention policies.

### 10.2. When sending to third parties

Before an outbound request to email/payment/analytics providers, verify:

1. Does the provider actually need **plaintext** or just a reference or aggregated data?
2. Do contracts and data policies permit processing at that provider/region?
3. Are provider URLs/endpoints configured from trusted sources rather than caller-chosen?
4. Do provider credentials have narrow scope/quotas and protection from logs?
5. Does the provider retain request payloads, metadata, or retry logs?
6. When the provider fails, can payloads spill into exceptions, retry queues, or DLQs?
7. Can issued credentials/links be audited and revoked?

**Outbound filtering** must never rely solely on "authenticated service" or "HTTPS." Data can travel over TLS straight to **an attacker-specified server** if the service allows arbitrary URLs.

## 11. Confused Deputy: Service Privileges Exploited

A **confused deputy** occurs when a privileged component is persuaded to use its authority on behalf of an unauthorized lower-privilege actor.

Example: PDF Worker holds rights to read internal buckets. The API accepts `sourceUrl` from a user, and the worker fetches any URL passed there using its internal credentials and network access. The user cannot reach buckets or metadata services directly, yet exploits the worker as an intermediary.

### 11.1. Three-dimensional defense

- **Never trust declared rights:** clients may only request processing an authorized `fileId`, never pick raw internal URLs.
- **Grant no excess capabilities:** workers hold no broad network egress or cloud credentials beyond their task.
- **Enforce at receiver:** data services and object storage verify grant scope, never trusting that "internal worker" may read all objects.

### 11.2. SSRF at the URL boundary

Services fetching user/partner-specified URLs need controls before and at connection time:

| Factor | Risk | Controls to consider |
| --- | --- | --- |
| Scheme | Unexpected protocols or local resource access | Allow only required schemes/protocols |
| Host/domain | URL points internally or to unapproved targets | Purpose-driven allowlists, egress proxies |
| DNS | DNS changes, resolving to internal IP after check | Verify/pin destination at actual connection, network policies |
| IP/port | Link-local, loopback, private IPs, metadata endpoints | Enforce IP and port limits on connection path, IPv4/IPv6 |
| Redirect | Initial URL safe yet redirects to forbidden target | Disable redirects or re-validate every hop |
| Proxy/headers | Forwarding sensitive credentials/headers to other hosts | Never forward headers/tokens outside audience |
| Response | Downloaded file has payloads, huge size, or parser risks | Size/time caps, sandboxes, content validation |

Never rely solely on `url.startsWith("https://trusted")` to determine safety. Use standard URL parsers, protect against target changes between validation and connection, enforce infrastructure egress controls, and avoid hand-rolling SSRF checks lacking IPv6, redirect, or DNS-rebinding coverage.

### 11.3. IDOR is the same class of bug for referenced resources

Replacing `sourceUrl` with `documentId` is still unsafe if the service takes a valid ID and queries across all tenants with global DB rights. **A syntactically valid identifier** does not mean the actor has permission on that object.

The receiving point must verify **tenant, resource, action, and state**; when legitimate cross-tenant sharing applies, use explicit verified grants rather than dropping global tenant filters.

## 12. File Uploads: A Boundary Spanning Content, Metadata, and Parsers

File uploads clearly illustrate data requiring both validation and safe processing.

### 12.1. Aspects to examine

- **Uploader:** permitted to upload into that tenant/document/project?
- **Size:** total body cap, file size, file count, decompression ratio, page count, or structural depth.
- **Format:** verify file type using appropriate parsers, not just extensions or client-sent `Content-Type` headers.
- **Filename:** treat as untrusted metadata; never use directly as filesystem paths or privileged object keys.
- **Content:** can parsers have bugs or process active content; is sandbox/runtime isolation needed?
- **Storage location:** server-issued paths/keys, tenant-bound, encryption, access controls, retention, and quotas.
- **Outputs:** generated previews/thumbnails/PDFs may hold active content or sensitive data; control release.
- **Malware scanning:** where used, this is a mitigation layer, **not proof a file is completely safe**.

### 12.2. Better input contract

Instead of letting clients pass arbitrary read/write paths:

```json
{
  "documentId": "doc-901",
  "uploadSessionId": "upload-402",
  "requestedOperation": "render-preview"
}
```

The backend verifies upload session, document rights, and operation validity. Physical filenames/object keys and storage grants are generated by authoritative server systems, never copied verbatim from clients.

If accepting client-supplied URLs instead of direct files, add threat modeling for **SSRF, redirects, DNS, and egress**.

### 12.3. Boundary of processed outputs

A PDF/HTML preview generated from a user's document does not automatically become trusted content. When delivering to browsers, define content type, attachment/inline policy, active content handling, CSP/response headers, and context-aware output encoding when rendering in HTML.

A file produced by a trusted worker can still carry untrusted data copied from inputs. **Trusting the worker does not mean trusting the content the worker forwards.**

## 13. Storage and Cache Boundaries

### 13.1. Repositories must enforce scope

When APIs call repositories, the boundary transitions from **business decisions** to **data-query capability**. Never let user requests pick `tenantId` and have repositories query any table solely by ID.

Example:

```sql
SELECT document_id, tenant_id, title, status
FROM documents
WHERE tenant_id = :verified_tenant_id
  AND document_id = :requested_document_id
LIMIT 1;
```

A broad DB account with tenant-scoped code stops some coding mistakes, yet **not RCE within the same process**. If strong isolation is needed, evaluate DB roles, RLS, separate data services, or tenant partitioning.

### 13.2. DB results are not automatically trustworthy

Database contents may come from unnormalized inputs, batch imports, replication, third-party syncs, or unauthorized modifications. When data **moves into a new context**—such as HTML or shell arguments—still apply proper encoding/handling.

Never follow "already in DB so no escaping needed." That misconception drives **stored XSS**, downstream pipeline injection, and parser differentials across components.

### 13.3. Caching by actor/tenant and permission timing

Caches can cross boundaries when user A's response is served to user B. Key `document:<id>` does not separate tenants, users, or policy versions.

```ts
// Insufficient for per-user authorized responses:
const unsafeCacheKey = "document:" + documentId;

// Reduces tenant collisions, yet still needs permission check on return:
const tenantCacheKey =
  "tenant:" + verifiedPrincipal.tenantId + ":document:" + documentId;
```

If permissions differ **within the same tenant**, adding tenant to the cache key is not enough. Cache raw data and evaluate permissions at delivery, or include policy versions/invalidation in keys. Explicitly design handling for ACL changes, TTLs, and revocation lag.

### 13.4. CDNs, object storage, and signed URLs

A signed URL is a **temporary bearer credential**: anyone holding the URL can exercise its signed permissions and lifetime. URLs can leak via referrers, proxy logs, browser history, or forwarding.

If business rules require immediate download revocation when a user is locked, long-lived links bypassing download-time authorization will fall short. Use short TTLs, narrow object/action scope, re-checking gateways, or platform-supported invalidation.

Data already downloaded by a recipient cannot be pulled back merely by expiring the URL. Thus evaluating **permission to release data externally** matters just as much as verifying read permissions.

## 14. Secrets, Privacy, and Data Minimization

### 14.1. Not all information is a secret

| Category | Examples | What needs protection |
| --- | --- | --- |
| **Secret/credential** | Private keys, DB passwords, access tokens | Prevent unauthorized principals from knowing or using |
| **Personal/business data** | Emails, invoice numbers, contracts, document content | Share strictly by purpose, recipient, and data policy |
| **Sensitive metadata** | Tenant IDs, transaction timestamps, partner names, counts | Prevent inference/harvesting via search, logs, or analytics |
| **Public identifier** | Public keys, public API versions | Can be public per function; never treat as permission evidence |

A service needing only `documentId` rarely needs emails or document bodies. An analytics pipeline may need aggregates instead of raw records.

### 14.2. Data minimization at ingress, internal, and egress

**Ingress:** avoid collecting unused info; reject unknown fields that could alter privileges.

**Internal:** avoid passing entire ORM entities or HTTP request contexts between modules; use use-case DTOs/events.

**Egress:** before calling providers or sending emails/webhooks, strip excess fields and identifiers while controlling retention and recipient rights.

**Observability:** logs should exclude raw bodies, tokens, cookies, signed URLs, or sensitive data irrelevant to investigations.

### 14.3. Logging is also a boundary

If an application writes full requests to centralized logs, it moves data from the **application boundary** to the **observability system boundary** with different viewers and retention.

Log minimal metadata: event ID, action, policy-approved principal/tenant/resource IDs, timestamp, decision, outcome, correlation ID, and error class. For sensitive values, apply tested allowlists/redaction; validation-failure logs must not become copies of malicious payloads.

Tracing `requestId` correlates events, yet **never proves who the actor is** if client-set or unbound to verified evidence.

## 15. Boundary Between User Privileges and Workload Privileges

A backend may hold a database account or cloud identity with higher rights than end users. When handling requests, the backend acts as a **deputy**: permitted to use system privileges **only to carry out authorized tasks**.

To prevent privilege abuse:

1. Distinguish `actor` (initiator), `executor` (executing workload), and `delegation/job`.
2. Verify actor/delegation evidence at appropriate points; never merely put `userId` in a header and trust it.
3. Check action and resource **before** exercising privileged credentials.
4. Ensure downstream data services/DB/storage still bound scope if the backend faults.
5. Audit both actor and workload, logging decisions/outcomes; never equate "DB user" with end user.
6. Never let workloads alter IAM, service accounts, or policies granting their own privileges.

An `export-worker` workload token authenticates **the worker**. It does not prove user u-17 may export tenant A's data without valid delegation context and policy approval.

### 15.1. Separating control plane and data plane

Runtime APIs may need to read records without needing rights to edit IAM, issue credentials, alter NetworkPolicies, or delete audits. If a runtime token handles both data and infrastructure control, boundaries are mixed.

Maintain separate identities and approvals for deploys, IAM edits, break-glass, secret management, and daily business traffic. A process hit by RCE must not be able to dismantle the guardrails confining it.

## 16. When Permissions or Data Change Between Check and Use

A critical issue as data crosses multiple boundaries is **time-of-check to time-of-use (TOCTOU)**:

1. API verifies user has permission to export document.
2. API enqueues job.
3. User's permission is revoked or document moves to a non-exportable state.
4. Worker runs hours later and treats the stale decision as permanent authority.

Designs must clarify:

- Are permissions **locked at job creation** per business rules or must they be **re-checked at processing time**?
- If grants expire, where does expiration/revocation take effect and with what acceptable lag?
- If operations span multiple steps, which transaction or conditional update binds permissions/state?
- May an in-flight job finish after cancellation or revocation?
- Can exported data be revoked further or only future downloads blocked?

There is no rule saying "re-check everything every microsecond." Define clear **consistency and permission-timing policies** per task. For instance, legal hold exports may be approved independently of browser session lifetime; use dedicated job authorization rather than copying session tokens forever.

### 16.1. Integrity at execution time

When reading permissions and modifying data together, use transactions, optimistic locking, conditional updates, or appropriate synchronization. Merely putting `if (allowed)` before an `UPDATE` fails to protect if permissions can change in between.

When resources span separate systems (DB and object storage), distributed transactions may be impractical; use grants, leases, job states, idempotency, and cleanup to bound inconsistency windows.

## 17. Safe Behavior When Boundary Conditions Fail

When a check fails, the system must never "just proceed" with broader privileges. **Fail securely** means errors do not drop controls over sensitive operations.

| Failure at boundary | Typical safe behavior | Dangerous failure path |
| --- | --- | --- |
| Missing AuthN evidence | Deny access to private resources | Create default principal with admin role |
| Token wrong issuer/audience | Reject even if signature looks valid | Accept token issued for another service |
| Scope/resource/tenant mismatch | Neither read nor export record | Drop tenant predicate so query "works" |
| Invalid or oversized schema | Reject before expensive processing | Parse unbounded then log full raw input |
| Invalid webhook signature | Execute no business effects | Parse and process first before verifying signature |
| Duplicate or overly stale event | Handle per replay/idempotency contract without doubling effects | Create order / transition state again |
| Canceled job or expired grant | Grant no new data access | Trust tenant ID inside queue payload |
| Policy service timeout | Grant no unverified sensitive permissions | `catch { return ALLOW; }` |
| Secret manager/KMS unavailable | Return controlled error; use valid cache only if designed | Use hardcoded admin key or skip encryption |
| File parser crash | Isolate/halt job, cap retries, clean up | Run parser directly on privileged host |
| Unapproved outbound destination | Send neither request nor credentials there | Drop allowlist because "customers need URLs" |
| Mandatory log/audit unavailable | Policy-driven behavior: deny special ops or use approved durable fallback | Treat sensitive action as audited despite recording failure |
| DB or storage unresponsive | Never claim data written or permissions verified | Return false success and skip cleanup |

**Not every feature must halt** when a security dependency fails. Public features or ones independent of that control may continue per policy. What is forbidden is opening access to sensitive data just to preserve availability.

### 17.1. Distinguish technical errors from permission denials

- **401** typically fits missing or invalid authentication credentials per API protocol.
- **403** typically applies when the caller is identified yet unauthorized for the action.
- **404** is sometimes used to avoid disclosing whether out-of-scope resources exist.
- **400/422** may fit data/schema errors per contract.
- **409** may fit version/state conflicts.
- **429** applies rate limiting; **503** reflects temporary dependency unavailability.

Never leak secrets or full policies in error responses. Pick consistent responses to avoid **enumeration oracles**. Exact HTTP codes are API design choices; what matters is **executing no unauthorized actions**.

### 17.2. Minimize information in error logs

A schema-violating request may carry tokens, passwords, sensitive URLs, or massive strings. Never print whole bodies to logs. Instead, log:

```json
{
  "event": "boundary.validation_rejected",
  "boundary": "public-api.document-update",
  "requestId": "req-720",
  "reason": "SCHEMA_MISMATCH",
  "actorId": "verified-user-id-if-available",
  "resourceType": "document",
  "decision": "DENY"
}
```

This audit schema is illustrative; not every rejected request needs an unverified actor ID logged. When AuthN evidence is absent, logs must distinguish **unknown/unauthenticated** from verified identities.

## 18. Designing Boundaries with Defense in Depth

### 18.1. One check does not replace all others

Suppose the API verifies the user and checks document read rights. If a service bug skips the check, tenant/resource predicates in repositories, restricted DB roles, and separate object storage policies limit the impact.

| Layer | Defensive role | Does not protect on its own against |
| --- | --- | --- |
| Input/schema validation | Blocks malformed, oversized, or disallowed fields | Valid actors reading unauthorized resources |
| API AuthN/AuthZ | Decides actions by actor and resource | Downstream code bypasses or overly broad credentials |
| Service policy | Understands business rules / document state | RCE attackers bypassing service calls |
| Repository scope | Constrains queries by tenant, ID, conditions | Processes holding DB admin credentials running raw SQL |
| DB roles/RLS where fit | Enforces data scope at storage | Bypass rights, bad context, or uncovered policies |
| Workload IAM and grants | Restricts which secrets/APIs services/workers use | Abuse of data already within an active grant |
| Network policy | Restricts reachability, ingress/egress | APIs permitting unauthorized actions on allowed connections |
| Independent audit | Detection, tracing, and forensics | Does not necessarily block access in real time |

**Independence is essential.** Three check functions in the same process sharing one DB admin credential block logic bugs yet do not provide three independent boundaries against RCE. Evaluate **effective** privileges of a compromised process.

### 18.2. Do not treat "zero trust" as a slogan

Never write "zero trust" on a diagram and assume every request is controlled. Explicitly specify evidence, actions, scopes, lifetimes, enforcement points, and behavior when a component is compromised.

A trust boundary can be protected by many techniques; the criterion is **verifiably reduced risk**, not product names or proxy counts.

## 19. Testing: Invalid Data Must Be Rejected at the Right Point

When evaluating boundaries, build a **case matrix** spanning actors, data sources, actions, resources, states, and entry points. Include positive tests confirming legitimate functionality still works.

| Boundary | Test scenario | Expected outcome |
| --- | --- | --- |
| **Public API** | User missing session/token accesses private document | Returns no data |
| **API → Service** | Client sends `X-Role: admin` or tenant B's `tenantId` | Never used as authority |
| **Schema** | JSON has out-of-contract admin fields | Rejected or ignored per proven policy; no mass assignment |
| **Payload size** | Oversized body/file or deeply nested structure | Bounded without crashing workers/nodes |
| **Data integrity** | Webhook body altered after signing | Invalid signature/MAC; zero business execution |
| **Freshness** | Expired webhook/token, overly old timestamp | Rejected per policy |
| **Replay** | Same event ID sent repeatedly | Zero duplicate effects; valid retry contract handled |
| **Service AuthZ** | Tenant A user requests tenant B document | Returns no out-of-scope data or metadata |
| **Repository** | Query with valid ID yet wrong tenant | Returns no unauthorized rows |
| **Concurrent update** | Permissions/state/version change after check | Executes no invariant-violating operation |
| **Queue** | Producer lacking ACL publishes message | Broker rejects |
| **Queue → Worker** | Canceled job or out-of-assigned scope | Worker/Data API rejects |
| **Workload → KMS** | Worker tries reading signing keys under its identity | IAM/KMS rejects |
| **Object storage** | Worker writes outside job prefix or reads other tenant | Storage policy rejects |
| **Cache** | User B reads cached entry approved for user A | Returns no unauthorized data |
| **Search/metadata** | Unauthorized user searches private documents | Leaks no sensitive snippets/counts |
| **SSRF/egress** | URL redirect/DNS resolves to forbidden internal target | Connects to no disallowed destination |
| **Third-party egress** | Consumer attempts sending full document to notification provider | Data minimization/policy blocks extra fields |
| **Logs** | AuthN/parser/webhook errors contain tokens/raw bodies | Logs contain no secrets or unneeded sensitive data |
| **Policy outage** | AuthZ / Job Grant Service unresponsive | Grants no out-of-policy permissions |
| **Happy path** | Authorized user requests export of valid document | Creates job, delivers right output, audited per scope |

### 19.1. Multi-level testing

**Unit tests:** schema validation, parser behavior, DTO mapping, policy logic, error handling, and edge cases.

**Integration tests:** real repositories, DB roles/RLS where present, queue ACLs, secret managers/KMS, object store policies, and race conditions.

**End-to-end tests:** traversing client/gateway, API, queue, worker, storage, download path, cache, and audit using real granted identities.

A unit test checking `policy.canRead()` returns `false` **does not prove** workers or new endpoints actually invoke the policy. Test end-to-end paths from unprivileged callers.

### 19.2. Property-based and mutation tests

State an invariant:

> For any actor in tenant A lacking a valid sharing grant and any document in tenant B, read, search, export, and file-download paths never emit tenant B document information.

In an authorized test environment, temporarily remove a `tenant_id` predicate or grant check and confirm **tests fail**. If all tests stay green, the suite does not yet prove that boundary.

Similarly, add a `privateBody` field to the source entity: contract tests must ensure notification DTOs **do not** automatically include it.

### 19.3. Measuring cost and legitimate health

Validation and authorization incur overhead. Monitor:

- Acceptance rate and false-rejection rate of legitimate requests.
- Latency of policy/grant checks at boundaries.
- Volume of schema rejections, webhook signature errors, and replay duplicates.
- Unauthorized jobs, expired jobs, or rejected outputs.
- Parser resource usage, queue backlogs, and timeouts.
- Drift between approved policies and effective permissions.

Never relax security by dropping AuthZ when latency spikes. Instead, optimize policy structure, bounded/invalidated caching, scoped queries, or grant mechanisms.

## 20. When a Boundary Is Breached: Detection and Response

Suppose a worker is compromised and tries reading out of scope or sending data to an unapproved endpoint.

1. **Detect:** via Data API audits, network deny events, KMS/IAM denies, invalid grants, or anomalous signals.
2. **Contain:** revoke grants/credentials, isolate workload, or halt jobs per runbook.
3. **Scope:** which data could the worker see, which credentials did it hold, what connections and queries actually ran?
4. **Preserve evidence:** logs and audits outside the workload's edit/delete reach, correlated by job/request.
5. **Recover:** deploy clean workloads, reissue narrow credentials, inspect storage outputs, clean temp files.
6. **Prevent recurrence:** close bypasses, fix IAM/network policies, schemas, and tests; review similar components.
7. **Verify:** unauthorized paths fail under old and new credentials; legitimate functions still operate.

Once data has been downloaded or exfiltrated to an unauthorized third party, revoking tokens or signed URLs **cannot pull leaked data back**. Thus reducing data crossing boundaries and limiting privileges prior to incidents is vital.

## 21. Practice Exercise: Evaluating a Multi-Tenant PDF Export Flow

### 21.1. Current system

```text
Internet -> Gateway -> Document API -> Queue -> PDF Worker -> Storage
                         |                            |
                         v                            v
                      Shared DB <---------------- Shared DB

Gateway:
  - Authenticates session, then forwards all X-User-Id/X-Tenant-Id headers.

Document API:
  - Accepts { documentId, tenantId, outputPath, role } from client.
  - Checks documentId format only; skips permission checks.
  - Enqueues message holding the entire request body.

Queue:
  - Any service in the cluster may publish.
  - DLQ retains full messages and error bodies for 30 days.

PDF Worker:
  - Uses shared DB admin credential.
  - Trusts tenantId and outputPath from queue.
  - On Job Service errors, continues running by default.
  - Has network connectivity to every namespace and the Internet.

Storage:
  - Worker can write to every bucket and every tenant.
  - Generates 30-day signed download URLs.

Notification:
  - Sends full DocumentEntity to email provider for template formatting.
```

### 21.2. Tasks

1. **Draw trust-boundary diagram:** mark at least six boundaries; list bypasses through DB, storage, queue, and DLQ.
2. **Build condition matrix:** for each boundary, identify AuthN, AuthZ, schema, data minimization, freshness/replay, quotas, and audits needed.
3. **Classify inputs:** which fields may come from clients vs. which must be decided by backend/job store?
4. **Design queue contract:** minimal message and Job Service/grants by tenant, document, action, audience, expiry.
5. **Close escalation paths:** propose replacing DB admin credentials, bounding storage objects, and worker egress.
6. **Protect outputs:** rules for issuing signed URLs, TTLs, download permissions, and permission revocation.
7. **Design fail-secure:** when policy/grant services stop responding, what must the worker do with queued jobs?
8. **Write tests:** at least eight negative tests covering wrong tenant, wrong scope, event replay, metadata/log leaks, file overload, and TOCTOU; add two positive tests.
9. **Assess blast radius:** if the worker suffers RCE after adding controls, which assets can still be affected and what residual risks remain?
10. **Write an ADR:** document chosen option, rejected options, trade-offs, verification, and rollout plan.

### 21.3. Reference solution guide

**Key boundaries:** Client → Gateway; Gateway → Document API; API → Queue; Queue → Worker; Worker → Job/Data API; Data API → DB; Worker → Object Storage; Storage → downloader; service → email provider.

**Never use client fields as authority:** `tenantId`, `role`, and `outputPath` must be derived/verified from trusted context or job records. Clients may request `documentId` and operation, while the API checks permissions on the specific object.

**Queue:** permit only approved producers; messages carry job ID/version and minimal metadata; worker authenticates identity and requests resource/time-scoped grants; handle replays/duplicates idempotently. Job Service outages must never cause workers to fabricate `ALLOW` decisions.

**Data/Storage:** workers do not directly run unrestricted DB queries; Data API/DB roles enforce tenant/resource scope; storage prefixes/objects are job-allocated, never client-supplied; short-lived signed URLs and explicit download-permission policies.

**Egress:** notifications receive only approved DTOs; providers never get `DocumentEntity` or secrets. Logs and DLQs do not copy sensitive full payloads. A compromised worker can still expose data belonging to **its currently granted job**, requiring sandboxing, network limits, quotas, grant TTLs, detection, and isolation.

## 22. Architecture Decision Record Template

```text
ADR-073: Data Controls Across Trust Boundaries in Document Platform

Context:
- Multi-tenant platform spanning APIs, queues, workers, storage, and providers.
- Components hold differing trust levels and technical privileges.
- Client payloads, messages, and files can be spoofed, replayed, or carry
  data beyond the caller's scope.

Decision:
- Every receiving point verifies provenance/identity per threat model.
- AuthZ by actor/workload, action, tenant, resource, state, and TTL
  enforced at point of use; never trust self-declared role/tenant fields.
- Inbound data enforces schemas/versions, size limits, appropriate
  canonicalization, and validation prior to use.
- Webhooks use provider verification on exact raw bodies,
  checking freshness/replay and idempotency where needed.
- Queues pass minimal event/job IDs; workers fetch scope from Job
  Service or verified grants with TTL and revocation.
- Services/workers do not hold broad DB/storage admin credentials;
  repositories and storage enforce resource scoping.
- Outbound data uses DTO allowlists, approved destinations, and recipient
  authorization; never send secrets/raw entities to unneeded consumers.
- TLS protects channels; logs and DLQs omit excess sensitive bodies/creds.
- Timeouts, signature failures, missing scopes, and policy outages never
  default sensitive permissions open.

Rejected options:
- Trusting all data past gateway/queue solely for being on private networks.
- Passing full DocumentEntity and shared admin credentials across services.

Trade-offs:
- Adds schema contracts, grant/Job Service, IAM, and storage policies.
- Increases AuthZ, rotation, latency, and retry/idempotency overhead.
- Requires versioning/event migration planning and drift monitoring.

Acceptance tests:
- Clients cannot set roles/tenants to read or export out-of-scope docs.
- Bad-signature, expired, or replayed webhooks trigger no unauthorized work.
- Workers cannot apply a job grant to other documents/tenants.
- Storage and DB deny unprivileged actors/workloads.
- Caches, events, logs, and outbound payloads leak no out-of-contract fields.
- Policy outages do not flip fail-open.
- Legitimate requests succeed, produce right outputs, and log minimal audits.

Residual risks:
- Compromised workers can read data within active valid grants.
- IdP, Job/Grant Service, and control plane are critical security
  dependencies; require privilege limits, audits, patching, and IR.
```

## 23. Pre-Deployment Design Review Checklist

- [ ] Data flows are drawn marking boundaries across client, gateway, service, job, DB, storage, and providers.
- [ ] Assets, sensitivity levels, owners, and actors/consumers are listed for every data flow.
- [ ] Each boundary specifies appropriate identity/provenance verification; never trusts network location alone.
- [ ] Permissions over actions, resources, tenants, and states are enforced **at the receiver/point of use**.
- [ ] User/delegation context is verified; arbitrary `X-Role`, `X-Tenant-Id`, or queue JSON headers are ignored.
- [ ] APIs, webhooks, and messages enforce schemas/versions, size limits, allowed fields, and semantic validation.
- [ ] Parsing, decoding, and canonicalization are consistent; no obvious parser differentials.
- [ ] No mass assignment of owner, role, permission, or tenant fields from inputs.
- [ ] SQL uses parameter binding; HTML/shell/URL/file paths are handled for their specific output context.
- [ ] Webhooks/signatures are verified on exact data format; issuer/algorithm/keys come from trusted sources.
- [ ] Freshness, replay, nonce/idempotency, and TTL rules match protocols.
- [ ] Queue broker ACLs are restricted; job status/grants are re-checked during execution.
- [ ] Workers hold no excess DB, IAM, KMS, or network privileges beyond their tasks.
- [ ] Outbound data applies DTO allowlists and recipient permissions; third parties get no extra fields/secrets.
- [ ] SSRF, redirects, DNS, egress destinations, and header/token forwarding are reviewed.
- [ ] File uploads enforce size/format/metadata validation, sandboxes, and resource quotas per risk.
- [ ] Data services/repositories/DBs/storage enforce resource scopes and real privileges.
- [ ] Caches, search, CDNs, and signed URLs create no permission bypasses after ACL changes.
- [ ] Logs, metrics, traces, and DLQs omit raw tokens, cookies, credentials, or excess sensitive payloads.
- [ ] Runtime accounts cannot alter policies protecting themselves or delete audit evidence.
- [ ] Permission evaluation timing, TOCTOU, transactions/leases, and revocation strategies are defined.
- [ ] Boundary failures, timeouts, and dependency outages have protective behaviors defined.
- [ ] Positive and negative tests cover API, queue, Data API, DB, storage, and network using real identities.
- [ ] Contract tests run when adding sensitive fields or changing client/consumer versions.
- [ ] Compromised workloads were simulated to assess blast radius and out-of-scope data exfiltration paths.
- [ ] Final configs and effective IAM/network/broker policies are inspected with post-deploy drift detection.
- [ ] Architectural decisions, trade-offs, limits, and owners are documented in ADRs.

## 24. Self-Assessment Questions

1. Why can data coming from an internal queue still be untrusted?
2. How do AuthN, AuthZ, schema validation, and integrity checks differ?
3. Which properties do HTTPS/mTLS protect, and which business permissions do they not prove?
4. When should a service verify a token's issuer, audience, scope, expiry, and target resource?
5. Why is a `tenantId` field in a request or message not proof of tenant scope?
6. What can happen when a gateway and backend decode URLs or handle duplicate fields differently?
7. Why is field allowlisting better than spreading a raw entity and deleting a few sensitive fields?
8. Under what circumstances might a webhook with a valid signature still need to be rejected?
9. How are replay protection and idempotency similar and different?
10. If a worker has permission to read all DB rows yet is programmed to read only one document, what is the RCE risk?
11. Why does a valid unexpired signed URL not automatically obey user permission revocation?
12. How can an external target URL lead to SSRF via DNS or redirects?
13. Why does data stored in a DB still require output encoding when placed into HTML?
14. How does TOCTOU occur when an export job runs later after a user's permission is revoked?
15. Why is an unavailable policy service never a valid reason to skip AuthZ?
16. How do you verify audits do not log raw tokens while retaining enough actor/workload/job detail for forensics?
17. What is the difference between a check in same-process code and a boundary enforced independently by DB/IAM?
18. What test would you design to prove no data-export path leaks another tenant's information?

**Key takeaway:** **Data crossing a trust boundary is safe only when its provenance and permissions are verified, its structure and semantics fit, integrity/freshness are protected where needed, and the transferred scope matches its purpose.** Each receiving point must enforce its own preconditions; each sender must minimize data, protect credentials, and control destinations. Never equate TLS, internal networks, valid JSON, or a single prior check with permanent authority. Combining complete mediation, least privilege, secure defaults, defense in depth, fail-secure error handling, and negative testing makes it hard for a fault at one boundary to become system-wide access.
