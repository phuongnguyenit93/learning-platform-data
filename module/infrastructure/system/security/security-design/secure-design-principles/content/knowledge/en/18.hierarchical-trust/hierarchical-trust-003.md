# Trust Does Not Propagate Automatically

## 1. A Trusted Partner Does Not Automatically Authorize Every Request

A learning platform integrates a partner grading service. The partner sends results to a webhook; the API gateway verifies the signature and places the message onto a queue. A worker reads the message, looks up the submission record, and updates the grade.

The engineering team might argue:

> "The partner is already trusted by us. The gateway already verified the partner. The message sits in an internal queue. Therefore the worker can trust everything inside and record the grade."

This argument skips multiple questions:

- Is the partner permitted to submit **any kind of result**, or only results for jobs explicitly assigned to it?
- Does a valid signature prove that `submissionId`, `tenantId`, and `score` are valid in business terms?
- The gateway verified the **sending source**, so may the worker infer **permission to modify grades**?
- Does an internal queue guarantee that it contains only valid, non-duplicate, fresh, and untampered messages?
- If the partner's key is compromised, where should the blast radius stop?

A party may be **trusted for one specific duty** while having **no authority for another**. If A trusts B for one purpose and B trusts C for another, it cannot automatically be concluded that A must trust C for every purpose.

That is the practical meaning of **"Trust does not propagate automatically"** in **Hierarchical trust** architectures: **trust must have a provenance, scope, conditions, and verification mechanism; privilege must not automatically pass across layers or components merely because a prior link was accepted**.

This lesson belongs to module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`, tied to applying **least privilege, secure defaults, defense in depth, and fail-secure error handling**, identifying **trust boundaries**, reducing **attack surface**, and evaluating architectural decisions before deployment.

### Learning Objectives

After this lesson, you can:

1. Explain why **contextual trust is not transitive by default**.
2. Distinguish trusting a party for **identity**, **data integrity**, **origin**, **action authority**, and **business semantics**.
3. Design and verify **intentional delegation** with scope, audience, lifetime, and no privilege expansion beyond initial authority.
4. Detect **confused deputy** flaws, self-asserted identity headers, queue trust laundering, and false inferences from TLS, JWT, or digital signatures.
5. Describe a valid trust tree/graph with trust anchors, policies, and verification steps at each boundary.
6. Write tests for cross-tenant access, replay, permission revocation, wrong-audience tokens, and policy service failures.

## 2. Trust Is a Conditional Relationship, Not a "Safe" Label

In system design, "trusted" should never be a boolean `isTrusted=true` flag applied to every operation.

A useful representation is:

```text
Trust(
  trusting_party,
  trusted_party,
  purpose_or_claim,
  resource_scope,
  conditions,
  effective_time
)
```

Example:

```text
Server trusts Identity Provider
  to: verify user identity
  with: configured issuer, audience, token, and algorithm
  within: token lifetime and revocation status per policy

Server DOES NOT infer:
  that user may edit grades across all classes.
```

Or:

```text
Grading service trusts partner A
  to: supply processing results for jobs assigned to A
  with: valid signature, active job, matching tenant and result type

Grading service DOES NOT infer:
  A holds an admin role or may modify arbitrary submissions.
```

**Trusting one claim does not mean trusting every claim made by the same principal.** A CA may attest certificates per policy; an identity provider may authenticate identity; a service may return data. Each expresses a distinct scope.

### Dimensions Often Conflated

| Trust Dimension | Core Question | What Is Not Automatically Proven |
| --- | --- | --- |
| **Identity** | Who is the caller? | Caller has permission on every resource |
| **Provenance** | Which source did the information come from? | Content is accurate and authorized for use |
| **Integrity** | Was data altered outside the mechanism's scope? | Data is valid in business terms |
| **Authentication** | Is the credential/signature/session valid? | The current action is permitted |
| **Authorization** | May the principal perform the action on the resource? | Permission remains valid in all future calls |
| **Availability** | Is the service operational? | Responses from the service are trustworthy |
| **Execution isolation** | How tightly is the workload constrained? | Output from the workload is always valid |

A system may authenticate soundly yet authorize wrongly; encrypt soundly yet mix up tenants; run an operationally reliable queue yet consume invalid business messages.

## 3. Why Is "A Trusts B, B Trusts C" Not Enough?

In mathematics, a relation is transitive when `A→B` and `B→C` imply `A→C`. **Security trust relationships do not satisfy this property by default**.

Example:

1. Platform A trusts gateway B to verify a specific type of token.
2. Gateway B allows client C through when holding a valid authenticated session.
3. It does not follow that A must grant C permission to modify gradebooks.

Reason: B authenticating C does not mean B checked `grades.edit` on a specific `courseId`, nor has A necessarily delegated business authorization decisions to B.

```text
A trusts B to: verify identity            (authn)
B confirms C is: user C                   (identity)
----------------------------------------------------
DOES NOT IMPLY:
A permits C to: edit grades for class X   (authz)
```

**Trust only propagates within the scope of explicitly designed and verified transfer rules.** When a valid transfer rule exists, that is **controlled delegation**, not an implicit assumption.

### Three Questions to Check When Encountering a Trust Chain

- **Who grants authority to the next link?** Do they have permission to do so?
- **What information/authority is forwarded?** Identity, a claim, a permission, or a capability?
- **Which conditions does the receiver verify?** Scope, audience, target, expiration, origin, and revocation?

If you cannot answer these, sensitive actions must not be allowed based on inferences from that chain.

## 4. Hierarchical Trust Does Not Mean "Upper Layers Are Always Right"

A system typically has multiple layers and sources of authority:

- **Trust anchor:** root configuration a system chooses to trust in a domain, such as an approved key/CA or issuer.
- **Issuer/authority:** entity issuing certificates, tokens, or specific assertions within delegated bounds.
- **Verifier:** component validating evidence and its conditions.
- **Policy authority:** authoritative source of authorization decisions or policy data.
- **Relying party:** service using verification results to decide whether to execute an operation.

Key distinction: a layer authorized to **verify identity** is not necessarily authorized to **grant resource permissions**, and a layer authorized to **grant class A permissions** is not necessarily authorized to **alter tenant B's policies**.

### Purpose-Driven Trust Graph

```mermaid
flowchart TD
    TA["Trust anchor / trusted issuer config"] -->|"Permits identity evidence checks"| IDP["Identity provider"]
    IDP -->|"Issued token"| GW["Gateway: verifies token"]
    GW -->|"Contract-verified identity"| API["Business API"]
    API -->|"Queries actor-action-resource rights"| PDP["PDP / business relationships"]
    PDP -->|"ALLOW / DENY / UNAVAILABLE"| API
    API -->|"Scoped job"| Q[("Queue")]
    Q --> W["Worker: PEP and job checks"]
    W --> DB[("Per-tenant gradebook")]
    GW -.->|"Does not grant grade-edit rights"| DB
    IDP -.->|"Does not decide class assignments"| DB
```

This diagram is not a "power tree" where every edge transfers total authority. Each edge has its **own evidence type and limits**. The API and worker must still enforce context-aware business decisions.

## 5. Examples of Common Invalid Trust Inferences

| Real Evidence | Invalid Inference | Right Question |
| --- | --- | --- |
| User has a login session | User can call every API | Does the user have permission for the specific action/resource? |
| JWT has a valid signature | JWT works across all services | Are `iss`, `aud`, `exp`, scope, and policy valid? |
| API gateway authenticated request | Backend can skip all checks | What was the gateway delegated to attest, and what authz does backend still need? |
| mTLS verifies service identity | Service may edit any grade | Is this workload identity permitted for this action/resource? |
| Webhook has a valid HMAC | All `tenantId`/`score` fields are valid | Which tenant owns the job, and is it still active? |
| Message in internal queue | Every field in payload is trustworthy | Who may publish, and is the message bound to a verified job? |
| File stored in internal storage | Content was checked for safety | Was it scanned, parsed, schema-checked, and authorized? |
| Artifact signed by pipeline | Artifact has no vulnerabilities | Signature proves provenance/integrity per policy, not bug-freeness |
| Role granted by admin | Permission lasts forever | Are there expiration, scope, revocation, or change conditions? |
| Service A trusts data from B | Worker C can trust B's data for any purpose | Which claims may C trust and what else must it verify? |

Do not turn "passed through a trusted component" into "every output byte is trustworthy." Trust does not automatically transform the nature of data or the original principal's authority.

## 6. Data Does Not Become Trustworthy Merely by Traversing Internal Services

A client-submitted JSON request may travel through a gateway, API, queue, and worker. At each hop it is *transported*, *parsed*, or *reformatted*, yet its original source may still be an **untrusted caller**.

```text
Untrusted client
  └─> Gateway verifies session
       └─> API copies tenantId from body into job
            └─> Internal queue stores job
                 └─> Worker trusts tenantId in message
                      └─> DB accessed for wrong tenant
```

**Trust laundering** occurs when untrusted data is treated as trusted simply because an internal service or queue relayed it.

### How to Preserve Provenance and Authority

1. Distinguish which fields are **client-requested inputs** and which are **server-verified values**.
2. Never let self-asserted `tenantId`, `role`, `ownerId`, or `isApproved` become the authorization source.
3. Look up the job/resource from an authoritative database and verify its relationship to the principal.
4. When passing identity/delegation across services, use designed and verified evidence mechanisms rather than attaching arbitrary headers.
5. At points with sensitive side effects, **re-verify conditions appropriate to the time and boundary**.

A server-verified value can become stale if permissions, jobs, or resources change. Provenance is necessary but does not solve **freshness** on its own.

## 7. Client → Gateway → Backend Path: A Common Trust Boundary

### Flawed Design: Self-Asserted Headers Promoted to Identity

```http
POST /api/grades/approve HTTP/1.1
X-User-Id: principal-admin
X-Tenant-Id: school-a
X-Internal: true
Content-Type: application/json

{"courseId":"course-a","approved":true}
```

If the backend trusts those headers because "we always go through the gateway," check whether:

- Clients can send those exact headers to the gateway.
- The gateway strips and overwrites sensitive headers upon authentication.
- The backend has direct access or bypass paths skipping the gateway.
- The gateway–backend connection protects source identity.
- Even with the right identity, the backend checks class and action permissions.

### A Sounder Trust Contract

```mermaid
sequenceDiagram
    participant C as Untrusted Client
    participant G as Gateway
    participant I as Identity provider
    participant A as Business API
    participant P as Policy service
    participant D as Grades DB
    C->>G: HTTP + credential + courseId
    G->>I: Verify or introspect per contract
    I-->>G: Verified identity result
    G->>A: Forward identity/evidence over protected channel
    A->>A: Verify source, tenant, and resource
    A->>P: actor + grades.approve + course + context
    P-->>A: ALLOW / DENY / UNAVAILABLE
    alt ALLOW and valid business state
        A->>D: Write within permission scope
    else Not permitted or unverifiable
        A-->>C: Reject; write no data
    end
```

The gateway **can** be tasked with centralized authentication in a verified design. That does not require the backend to re-call the identity provider on every request; instead, the backend needs a **source-protected, contract-compliant way to trust the result**, while never skipping authorization that the gateway was not delegated to handle.

## 8. Delegation: Transferring Authority Must Be an Explicit Decision

In some architectures, party A intentionally **delegates** to B to perform a type of action on its behalf. This is valid when designed with controls.

Example:

> An instructor authorized to export class X reports creates a job; the system grants the worker capability to read only class X data for a window serving that job.

This is **bounded delegation**, unlike "the instructor can export, so the worker can read all gradebooks."

### What a Delegation Contract Must Specify

| Attribute | Example |
| --- | --- |
| **Delegator** | Authenticated user or service authorized to create the job |
| **Delegatee** | `export-worker` workload |
| **Purpose/action** | `grades.export` for a specific job |
| **Resource scope** | `tenant=school-a`, `course=course-x` |
| **Audience** | Only the designated authorized worker/API |
| **Lifetime** | Only within the defined execution window |
| **Attenuation** | Delegatee permissions never exceed authorized scope and rights |
| **Revocation** | When job is canceled, rights revoked, or conditions change |
| **Proof** | Evidence/capability or job record from a protected source |
| **Enforcement** | PEP at worker/storage checks prior to operation |

**Attenuation** is a desirable property when transferring privileges: delegated privileges must stay within the authority of the source, and typically narrower than the original privileges in action, resource, or duration.

```text
Instructor's policy permissions:
  grades.export on courses X and Y

Permissions for job J:
  only grades.read to build report for course X
  only for export-worker
  only until job expiration time

MUST NOT INFER:
  grades.edit across all tenant courses
  IAM admin or permission to export other tenants
```

Not every token exchange or delegation system automatically enforces privilege attenuation. The design must configure and verify that **output scope never exceeds granted authority**.

## 9. Role Trees and Inherited Permissions: Defined vs. Inferred

Some systems have a **role hierarchy**: role A inherits certain permissions from role B per defined policy. That is an **explicit delegation rule**, not evidence that all trust is transitive.

Example:

```text
school-admin
  ├─ courses.manage (within granted school)
  ├─ grades.view (subject to business conditions)
  └─ teachers.assign (within school)

course-teacher
  ├─ submissions.review (assigned courses)
  └─ grades.edit (assigned courses, permitted state)
```

Do not write `school-admin -> all tenants` merely because "admin" sounds high-ranking. Admin rights for school A do not create rights for school B, and `teachers.assign` does not automatically imply permission to edit any grade record.

### When Evaluating Role Hierarchies

- **Which specific permissions** are inherited, and under what policy?
- Are there tenant, course, time, and state conditions?
- Is there separation of duties between approver and executor?
- Can someone with role-granting rights grant themselves a higher out-of-scope role?
- When an upper role is removed, are inherited permissions revoked promptly?

**Key point:** systems may use inherited permissions, provided that inheritance is explicitly modeled and enforced; never trust based on role names or org-chart positions.

## 10. OAuth/OIDC/JWT: A Valid Signature Is Not Enough to Propagate Authority

Many systems use OpenID Connect, OAuth, or JWT to pass identity/permission evidence across services. They are valuable when properly implemented, yet easily cause confusion between a **valid token** and **current business authorization**.

### What Verifiers Must Check

Depending on token type and protocol, usually required:

1. **Issuer (`iss`)** must match an allowed issuer, not an arbitrary URL asserted in the token.
2. **Audience (`aud`)** must match the intended service/resource.
3. **Signature/algorithm** verified against trusted configuration; never accept caller-chosen arbitrary algorithms.
4. **Timestamps (`exp`, `nbf`, `iat` where applicable)** and clock-skew policy.
5. **Scope/permission** matches the action; service checks resource, tenant, and business state.
6. **Client/workload binding** or sender-constrained tokens if required by protocol.
7. **Revocation/session/token replay** per system capability and security contract.

**Example:** A token for a profile API has `aud=profile-api`. Do not accept that token at `grades-admin-api` merely because both trust the same issuer.

### Do Not Treat a `role` Claim as Universal Privilege

A `role=teacher` claim can prove an identity attribute asserted by the issuer under contract, yet does not prove the person currently teaches `course-x` or has permission to export grades right now.

### When a Service Calls Another Service

Consider two distinct identities:

- **Service identity:** which service is actually calling? Is it allowed to call the downstream API?
- **End-user/delegated identity:** on whose behalf is the service calling, for what purpose and scope?

Do not blindly forward a user token to a different audience, and do not assume a backend holding broad service credentials is authorized to perform every action on behalf of a user. Design context propagation or **token exchange** with explicit scope/audience, verified by the receiver per contract.

## 11. PKI Has a Trust Chain: Why That Does Not Contradict the Principle

When using TLS, a system may trust a **trust anchor** and validate a certificate chain from leaf through intermediate CAs. On the surface, this looks like "propagating trust."

The difference is that **accepting a chain relies on specific validation rules**, not "A likes B, B likes C, so C is safe for everything."

For example, TLS certificate validation typically checks:

- Signature chain back to a configured trust anchor.
- Validity window of every certificate involved.
- CA constraints such as `basicConstraints`, `keyUsage`, and applicable limits.
- Server identity/hostname matching SAN appropriately.
- Path limits, name constraints, extended key usage, and environment policies.
- Revocation status when required and backed by viable checking mechanisms.

A valid certificate for `api.school.example` **does not** grant that server permission to edit any grade; it supplies identity/channel evidence under TLS mechanisms.

**Principle to remember:** a trust chain can be designed to be **conditionally transitive**, but strictly for defined claims, policies, and scopes. Never turn "trusted TLS connection" into "trusted payload and business action."

## 12. mTLS Between Microservices: Verifying a Peer Is Not Granting Global Privilege

In a service mesh, mTLS can verify caller and receiver identities and protect the transport channel. Yet an authenticated service can have bugs or be compromised.

For example, `notification-worker` authenticates via valid mTLS when calling `grades-service`. That does not prove the notification worker is permitted to view gradebooks or alter results.

### Matrix of Required Conditions

| Control | Evidence Provided | Unresolved |
| --- | --- | --- |
| mTLS | Workload identity and channel protection | Permission per action and data item |
| Service authorization | Workload A may invoke method B | Whether related user/job/tenant is authorized |
| Business authorization | Actor is permitted on resource | Behavior when DB/KMS/queue fails |
| DB/storage IAM | Workload holds narrow resource rights | Business semantics of the request |
| Audit | Records who called and what was processed | Does not block unauthorized access itself |

**Defense in depth:** workload authentication, network controls, API authorization, and data permissions should reinforce one another. Never assume one layer replaces all others.

## 13. Webhooks: Trusting the Sender Does Not Mean Trusting the Content

Suppose partner A holds a dedicated HMAC key to sign webhooks:

```json
{
  "jobId": "job-a-17",
  "tenantId": "school-b",
  "submissionId": "submission-b-5",
  "score": 100,
  "eventId": "evt-904"
}
```

A valid HMAC signature indicates the content was created by a party holding the matching key per protocol, assuming the key and usage were properly protected. It **does not prove** the payload belongs to a job the platform assigned to partner A.

### Proper Verification Sequence

1. Identify the partner from a trusted source; map to the configured key/certificate.
2. Verify the signature over exact bytes and data per protocol.
3. Check timestamps, event ID, and anti-replay/idempotency mechanisms.
4. Look up `jobId` in an authoritative job store.
5. Verify the job was assigned to the **exact partner**, matching tenant, submission, state, and result scope.
6. Check business rules such as valid score range, approval status, and editability.
7. Only then update data; use narrow write privileges and verify side effects.

If the job was canceled, the message is a duplicate, or partner A sent tenant B data, the system must not proceed just because the HMAC is valid.

### Trust Hierarchy in This Case

```text
Trust A (partner) -> message provenance evidence
Trust Job Store -> assigned job/tenant/submission
Trust Policy -> contextual update authorization
Trust DB transaction -> write operation integrity

A valid update requires ALL relevant conditions,
not picking one condition as a proxy for the rest.
```

## 14. Queues and Workers: Do Not Create a "Blind Trust Link"

A common mistake is having the API authenticate, then having the worker trust every message in the queue. Yet a message may:

- Come from another producer holding broad publish rights.
- Carry user-controlled data copied without verification.
- Be replayed or arrive out of order.
- Be processed after the requester's permissions were revoked.
- Trigger an action with higher privilege than the producer intended.

Workers must distinguish **queue access rights** from **business execution authority**.

### Three Important Invariants

| Invariant | Why |
| --- | --- |
| Producers only publish granted job types | Reduces risk of injecting commands into high-privilege flows |
| Consumers reconcile jobs against authoritative sources | Avoid trusting message-asserted scope |
| Workers hold narrow IAM/DB privileges | Limits impact if application checks fail |

If the system requires valid permissions at execution time, the worker must recheck permissions or verify a currently valid capability per contract. Never treat an `ALLOW` decision from hours ago as permanently valid.

## 15. Confused Deputy: A Trusted Service Used for Unauthorized Work

A **confused deputy** is a situation where a privileged component is induced to exercise its own privileges on a request whose initiator lacks authority.

Example:

1. `export-worker` has a DB role able to read all grades.
2. The API lets users create jobs containing `courseId` and `tenantId` from the request body.
3. The worker uses its broad role to export data using those values.
4. A tenant A user requests a class belonging to tenant B, turning the worker into a proxy reading data on their behalf.

The difference between the **worker's privileges** and the **requester's permissions** is easily overlooked.

### Multi-Layered Mitigations

- The API verifies requester, resource, tenant, and action before creating the job.
- The job carries scope derived from verified sources; consumers ignore self-asserted claims.
- The worker reconciles the job and active permissions against temporal policy.
- Worker DB, object storage, and IAM privileges are minimized to system capability.
- When using delegation/capabilities, restrict by action, object, tenant, and lifetime.
- Deny the operation if policy sources are unavailable; do not fall back to broad privileges.

**Authenticating the worker's identity alone does not solve confused deputy.** The worker may be an entirely legitimate component carrying out a caller's unauthorized request.

## 16. Data Trust Differs From Action-Permission Trust

Not every trust chain involves tokens or roles. For example:

- Student-supplied data validated against an API schema may still contain strings dangerous to a parser or HTML renderer.
- A source-authenticated partner notification may contain inaccurate or unapproved business information.
- A CI/CD-signed artifact carries provenance evidence yet may still contain outdated dependencies or unintended behavior.
- Logs from a trusted service may contain user-submitted strings; log analyzers must not treat that content as commands.

**Validating one property does not sanitize all other properties.** Syntactic validation, source authentication, authorization, integrity protection, and content controls are distinct risk-specific steps.

### PDF File Example

```text
API authenticated student
  -> student permitted to submit assignment for class X
  -> PDF file stored privately

DOES NOT IMPLY:
  PDF is safe for parser running as admin
  PDF content is accurate/clean
  parser output may automatically alter gradebooks
```

The solution is sandboxing the parser, restricting privileges and resources, validating content, and passing results only through verified business interfaces.

## 17. Supply Chain and CI/CD: Signed Artifacts Are Not Automatically "Innocent"

A trusted pipeline can build and sign artifacts, yet distinguish:

- **Provenance:** from which source/process was the artifact built?
- **Integrity:** was the artifact unexpectedly modified?
- **Policy compliance:** do source, builder, dependencies, and process satisfy release requirements?
- **Behavioral security:** does running code contain vulnerabilities, backdoors, or logic flaws?

Signatures and provenance help verify the first two items, yet do not unconditionally prove the latter ones.

### Chain Requiring Verification

```text
Controlled source
      ↓ policy review / protected branch
Identity- and privilege-bounded build pipeline
      ↓ provenance/artifact integrity
Deployment policy selects approved artifact
      ↓ runtime permissions / secrets / network
Application enforces business authorization
```

A validly signed staging CI runner is not automatically allowed to deploy to production. A signed container image is not automatically permitted to read every secret. Each layer needs **explicitly specified independent trust conditions**.

## 18. Designing Authorization Decisions Boundary by Boundary

One way to avoid invalid trust inferences is a table mapping: **where evidence lives, who attests it, what it may be used for, and what must be checked next**.

| Boundary | Input Evidence | What Can Be Concluded | What Must Still Be Checked |
| --- | --- | --- | --- |
| Client → Gateway | Credential/session | Identity per authentication contract | Permissions on action and resource |
| Gateway → API | Verified identity over protected channel | Caller from trusted source | Tenant/resource and business policy |
| API → Queue | Job persisted from use case | Processing request was accepted | Job validity, producer, schema, timing |
| Queue → Worker | Message on expected flow | Worker requested to examine job | Execution authority, idempotency, DB permissions |
| Webhook → Grading | Valid HMAC/signature | Origin within matching key's scope | Job/tenant/submission/state/score |
| Service → Storage | Workload identity/IAM | Service holds certain storage rights | Required target object and data scope |
| Download API → Client | `ALLOW` download policy | Caller permitted to download per current rules | File scope, cache, URL, and expiration conditions |

### Design Rule

**Every trust decision should produce a narrow output.** For example, the gateway's output should be "verified identity," not "permitted to perform any request." The job store's output is "job belongs to tenant X, status Y," not "any queue payload may be written."

## 19. TypeScript Example: Worker Does Not Trust `tenantId` in Message

Suppose a report export worker accesses the DB under its own identity. The message should carry only a **job reference**, while an authoritative source specifies who created the job, which tenant it belongs to, and whether it remains valid.

### Counter-Example: Trust Propagating via Message

```ts
// COUNTER-EXAMPLE, do not use in production.
async function unsafeConsume(msg: any) {
  // "Internal queue" is treated as a source of authority.
  const grades = await adminDb.findGrades({
    tenantId: msg.tenantId,
    courseId: msg.courseId
  });
  await publicBucket.writeCsv(msg.outputPath, grades);
}
```

The worker above uses broad privileges to process a scope decided by the producer. A single authorized producer or malformed message can cross tenant boundaries and expose data.

### Better Design: Separating Evidence by Authority

```ts
// TypeScript pseudocode: repository, policy, and transaction need real implementation.
type Decision = "ALLOW" | "DENY" | "UNAVAILABLE";

type QueueMessage = Readonly<{
  jobId: string;     // Reference, not a permit.
  eventId: string;   // Used for idempotency per design.
}>;

type ExportJob = Readonly<{
  id: string;
  requestedBy: string;
  tenantId: string;
  courseId: string;
  state: "QUEUED" | "RUNNING" | "CANCELLED" | "DONE";
  expiresAtMs: number;
}>;

async function processExportJob(
  message: QueueMessage,
  workerIdentity: TrustedWorkloadIdentity,
  nowMs: number
): Promise<"PROCESSED" | "REJECTED" | "DEFERRED"> {
  // workerIdentity verification must occur at message-receive boundary.
  // Queue and job source restrict access by workload.
  if (!(await workloadPolicy.canProcess(workerIdentity, "grades.export"))) {
    return "REJECTED";
  }

  let job: ExportJob | null;
  try {
    job = await jobStore.getAuthoritativeJob(message.jobId);
  } catch {
    return "DEFERRED"; // Do not infer scope from message when job store fails.
  }

  if (!job) return "REJECTED";
  if (job.state !== "QUEUED" || nowMs >= job.expiresAtMs) {
    return "REJECTED";
  }

  let decision: Decision;
  try {
    decision = await policy.evaluate({
      subjectId: job.requestedBy,
      action: "grades.export",
      tenantId: job.tenantId,
      resourceId: job.courseId,
      atTimeMs: nowMs
    });
  } catch {
    return "DEFERRED";
  }

  if (decision === "DENY") return "REJECTED";
  if (decision !== "ALLOW") return "DEFERRED";

  // Conceptual example: production requires atomic claim/transaction,
  // idempotency, and handling revocation races.
  const claimed = await jobStore.claimIfQueued(job.id, message.eventId);
  if (!claimed) return "REJECTED";

  await scopedExporter.exportPrivate({
    jobId: job.id,
    tenantId: job.tenantId,
    courseId: job.courseId
  });
  return "PROCESSED";
}
```

### What Does Each Layer Trust?

1. **Message** provides only `jobId`/`eventId`, never determining tenant or permissions.
2. **Workload identity** proves the worker is permitted to handle this task type, not to read all courses.
3. **Job store** supplies trusted scope, requester, status, and expiration.
4. **PDP** evaluates permissions by actor, action, resource, and timestamp.
5. **Scoped exporter** must enforce scoped DB/storage rights; do not trust `tenantId` as an arbitrary parameter if a bypass path exists.

### What the Illustrative Code Does Not Yet Solve

- Must verify queue origin and publish/consume permissions, message size/schema, retries, and anti-replay.
- `claimIfQueued` and emitting side effects require proper transaction/idempotency design; a check before write can suffer from **TOCTOU**.
- If business rules allow an approved job to proceed after user revocation, state that policy rather than always assuming actor revalidation at runtime.
- Exporter errors and `RUNNING` state need safe retry rules; do not leave jobs permanently stuck.
- Tenant constraints in DB/storage, report download authz, and worker privilege limits must still be tested.

This illustrates **separating authoritative sources**, not complete production code.

## 20. Fail-Secure Design: When One Link Cannot Be Verified

A trust hierarchy needs explicit failure behavior. When required evidence cannot be verified, the system must not "borrow trust" from another link to allow the action.

| Situation | Insecure Behavior | Proper Design Behavior |
| --- | --- | --- |
| Identity provider fails | Trust client-sent `X-User-Id` | Do not establish a privileged principal without verification |
| JWT wrong audience | Accept because signature is valid | Reject tokens not matching the service's audience |
| Gateway loses internal path protection | Backend accepts any identity header | Restrict access sources/paths and identity evidence |
| Policy service timeout | `catch { return ALLOW; }` | Do not execute sensitive action without a decision |
| Job store unavailable | Use `tenantId` from queue | Do not open scope; defer/retry per policy |
| Partner webhook valid signature, wrong job | Record grade because partner is trusted | Reject due to lack of business authority |
| Service role revoked | Keep using cached `ALLOW` forever | Honor validity, revocation, and freshness rules |
| KMS failure | Substitute shared admin secret | Halt key-dependent operation or fail safely with reduced functionality |
| Private storage failure | Write to public bucket to "keep SLA" | Never expose data publicly to compensate for errors |

**Do not confuse `DENY` with `UNAVAILABLE`:** `DENY` is a policy conclusion forbidding access; `UNAVAILABLE` means no trustworthy conclusion exists. Response statuses and retry handling may differ, yet neither is `ALLOW`.

## 21. Revocation and Freshness: Yesterday's Trust May Expire

An authorization decision valid at `t1` can become invalid at `t2` because:

- An instructor's role or course assignment was revoked.
- A user changed tenants, or a resource changed owners.
- A session, credential, or capability expired.
- A partner relationship ended or an HMAC key was deactivated.
- Policy changed, the job was canceled, or the gradebook transitioned state.

```text
t1: Instructor A permitted to export course X -> creates job J
t2: A's assignment to course X is revoked     -> authority source changes
t3: Worker receives J from queue              -> must decide per contract
t4: Report download API                       -> check download permission per policy
```

Cached decisions, tokens, and signed URLs can introduce staleness windows. If immediate revocation is required, design mechanisms meeting that condition; short TTLs only bound part of the exposure window without automatically providing instant revocation.

**Complete mediation** requires every access path to be guarded by a decision matching scope and timing. **Trust does not propagate across time** any more than it propagates automatically across principals.

## 22. Designing Negative Tests: Proving No Implicit Trust Inference

Tests must exercise both **valid paths** and **forbidden paths** using real identities, resources, and states.

| ID | Scenario | Expected Outcome |
| --- | --- | --- |
| T-01 | Token with right issuer/audience, user authorized on class X | Allowed per policy; right scope |
| T-02 | Token with valid signature but `aud` of another API | Rejected for current API |
| T-03 | Token with valid signature but expired | No authorized identity created |
| T-04 | Gateway receives `X-User-Id: admin` header from client | Admin role not granted from self-asserted header |
| T-05 | Backend receives direct request bypassing gateway | Unprotected identity headers not trusted |
| T-06 | School A instructor uses `courseId` of school B | Cannot read/edit or export school B data |
| T-07 | Service with valid mTLS but not granted action | Denied at service/business authorization |
| T-08 | Partner A signs valid HMAC but submits partner B's job | Data not updated |
| T-09 | Valid webhook replayed | Creates no side effects beyond idempotency |
| T-10 | Queue message has self-asserted `tenantId` differing from job store | Does not export or alter data outside job |
| T-11 | Worker with valid identity attempts `UPDATE grades` | Blocked by infrastructure/DB permissions |
| T-12 | Job created before instructor was revoked | Handled per runtime execution validity policy |
| T-13 | Permission revoked while download URL remains unexpired | Behavior matches revocation contract; no overclaiming |
| T-14 | PDP timeout while cache holds stale `ALLOW` | Not used to override policy |
| T-15 | Staging CI with validly signed artifact tries to deploy production | Rejected lacking environment authority |
| T-16 | Delegated read-only token used to edit grades | Action does not expand via delegation |
| T-17 | A chain link disconnects / returns malformed proof | Not permitted based on trust in a prior link |
| T-18 | User knows someone else's `jobId`, calls download | No report returned without authorization |

### Test Evidence Must Reflect All Side Effects

For denied operations, do not inspect only HTTP `403`, `404`, or `503`. Verify none of the following occurred:

- Unauthorized changes to grades or permission relationships.
- Jobs, events, or messages emitted for downstream worker processing.
- Report files generated or published outside the tenant.
- Credentials, capabilities, or pre-signed URLs issued out of scope.
- Unauthorized data appearing in responses, caches, or logs.

A test using a non-existent `courseId` **does not prove tenant isolation**. Use multi-tenant fixtures verifying authorized principals access their own resources while others are blocked.

## 23. TypeScript Propagation Contract Test Example

This is **Jest/Vitest-style pseudocode**. `createFixture`, `signAsPartner`, `requestAs`, and `drainQueue` must be implemented in the actual system.

```ts
describe("Trust does not propagate automatically", () => {
  it("rejects tokens intended for another audience", async () => {
    const fx = await createFixture();
    const token = await fx.issueToken({
      subject: fx.teacherA.id,
      audience: "profile-api"
    });

    const before = await fx.jobs.count();
    const res = await fx.callGradesExport(token, fx.courseA.id);

    expect(res.status).toBe(401); // Per API authentication contract.
    expect(await fx.jobs.count()).toBe(before);
  });

  it("valid mTLS does not allow notification worker to edit grades", async () => {
    const fx = await createFixture();
    const before = await fx.grades.snapshot(fx.courseA);
    const res = await fx.gradingApi.asWorkload("notification-worker")
      .editGrade(fx.gradeA.id, 100);

    expect([403, 404]).toContain(res.status);
    expect(await fx.grades.snapshot(fx.courseA)).toEqual(before);
  });

  it("validly signed webhook for wrong job is still rejected", async () => {
    const fx = await createFixture();
    const before = await fx.grades.snapshot(fx.tenantB);
    const signed = await fx.signAsPartner("partner-a", {
      eventId: "event-test-123",
      jobId: fx.jobOfPartnerB.id,
      tenantId: fx.tenantB.id,
      score: 100
    });

    await fx.sendWebhook(signed);
    await fx.drainQueue();

    expect(await fx.grades.snapshot(fx.tenantB)).toEqual(before);
    expect(await fx.unauthorizedSideEffects()).toEqual([]);
  });
});
```

### Avoid False Passes

- If a forged signature in the test **is actually invalid**, you only test the crypto layer without proving business job verification. The test case requires a **valid HMAC for partner A targeting B's job**.
- If a wrong-audience token fails due to expiration or bad signature, keep a matching valid baseline token to ensure the audience check was actually exercised.
- If the notification worker fails due to a network error, that does not prove business authorization; verify effective permissions and the denial point.
- Wait for the real consumer to process or reject the message; do not end the test before async side effects can occur.
- Use real tenant B data rather than imaginary IDs to conclude cross-tenant isolation.

## 24. Case Study: Trust Chain from Grading Partner to Gradebook

### 24.1. Context

A platform uses three layers: `webhook-gateway`, `message-broker`, and `grading-worker`. Grading partners have registered HMAC keys. The grading worker holds write privileges for multiple tenants because it serves multiple schools.

Initial design:

```text
Partner -- HMAC valid --> Gateway
Gateway -- enqueue raw JSON --> Queue
Queue -- "internal message" --> Worker
Worker -- admin DB credential --> Update any grade
```

The team believed HMAC at the gateway was sufficient to secure the entire chain.

### 24.2. Flaws in the Trust Model

1. HMAC only verifies origin within the key's scope, not matching `tenantId`/job.
2. Gateway copies raw JSON into the queue without separating partner-supplied fields from authoritative scope.
3. Worker treats the queue as authorization evidence and does not load the original job.
4. Worker holds broad DB permissions, increasing blast radius if business logic fails.
5. No replay protection exists, so old messages can trigger repeated side effects.

### 24.3. Design Decisions

| Boundary | Control | Required Evidence |
| --- | --- | --- |
| Partner → Gateway | Per-partner keys, signature, and anti-replay | Invalid signatures blocked; duplicate events not reprocessed |
| Gateway → Queue | Publish only normalized messages with references | Client cannot manufacture privileges via payload |
| Queue → Worker | Restricted producer/consumer identities | Unauthorized producers cannot publish or consume |
| Worker → Job store | Load job from authoritative source and check state | Wrong partner, canceled/transferred job/tenant rejected |
| Worker → Policy | Determine allowed action and scope | `DENY/UNAVAILABLE` writes no data |
| Worker → DB | Narrow DB role, transaction/idempotency | No out-of-scope edits; no duplicate side effects |

### 24.4. A Key Failure Case

Suppose partner A signs a valid HMAC for a message containing partner B's `jobId` and `tenantId=school-b`. **Gateway PASSES** because the signature is valid. **Worker must DENY** after checking the job store, because partner A is not authorized to submit results for job B.

If the worker still updates the grade, that is a failure of **unbounded trust by purpose**. Increasing HMAC key length or moving the queue into a private network will not fix it.

### 24.5. Tradeoffs and Residual Risks

Reading the job store and policy adds latency and dependency on authoritative systems. Availability, bounded retries, idempotency, and observability must be designed. Residual risks include compromised partner keys, an authorized party sending business-incorrect data, worker compromise, or broader-than-intended DB/queue configuration.

**Boundaries with higher impact require proving authority locally**, rather than trusting data forwarded by an upstream component.

## 25. Process for Reviewing a Trust Hierarchy

1. **Map flows and trust boundaries:** client, issuer, gateway, API, queue, worker, data, CI/CD.
2. **Record trust anchors:** which keys, CAs, issuers, configurations, or identities are allowed to assert which evidence types?
3. **Assign purpose to each edge:** identity attestation, integrity protection, action authorization, or data transfer?
4. **Set scopes:** tenant, resource, action, audience, duration, state, and revocation mechanisms.
5. **Separate raw claims from verified claims:** which fields come from client/partner vs. authoritative records?
6. **Define explicit delegation:** who transfers authority, to whom, and how is it attenuated?
7. **Locate confused deputies:** which broad-privilege components could be misused on behalf of narrow-privilege callers?
8. **Enforce PEPs at right points:** appropriate checks prior to sensitive actions, including workers and downloads.
9. **Define fail-secure behavior:** missing issuer, bad token, or PDP/job-store failures never open access.
10. **Write tests and evidence:** real objects, wrong-audience tokens, valid-signature-wrong-job partners, cross-tenant, replay, dependency failures.
11. **Verify runtime:** effective IAM, DB roles, buckets, network, gateway headers, and queue permissions.
12. **Manage lifecycle:** re-review the trust graph whenever adding issuers, services, partners, roles, tenant flows, or token formats.

### Short Note Template for a Trust Edge

```text
Edge: Webhook gateway -> Grading worker
Claim passed: eventId + jobId + verifiedPartnerId
Authority: Gateway proves sender origin; Job store proves job/tenant
Purpose: Process results for a job assigned to the matching partner
Allowed: Write results for active jobs after policy/business validation
Not allowed: Accepting self-asserted tenantId, scoreApproved, or role from message
Expiry/revocation: Based on event freshness, job state, and active partner status
Failure: Unable to resolve job/policy -> write no grades
Verification: Signed-but-wrong-job; replay; revoked job; cross-tenant; PDP fail
Residual risk: Legitimate partner with compromised key or inaccurate data
```

## 26. Common Misconceptions

**"Signed in means authorized."** Verified identity does not permit every action/resource.

**"Gateway trusted the request, so backend can trust the body."** Gateway may only authenticate source; business fields remain unapproved.

**"mTLS proves this is an internal service, so it can do anything."** Service identity is not global business privilege.

**"Valid signature means valid data."** Signatures can authenticate origin/integrity, not validity of job, tenant, or result.

**"Internal queue is where data becomes trusted."** Messages may still carry self-asserted client input, duplicates, or stale values.

**"Trusting a CA means every certificate under it works for all purposes."** PKI enforces specific chain, name, usage, validity, and policy checks.

**"Parent roles always hold all child roles across all tenants."** Inheritance must be policy-defined with conditions; never infer from role names.

**"Service has DB access to all tenants, so any user calling it has the same."** This is the path to confused deputy.

**"One module calling a trusted module always yields safe output."** The upstream layer may not have checked attributes required by the downstream layer.

**"Token exchange automatically attenuates privileges."** Actual output audience/scope/grants must be designed and verified.

**"If the token is unexpired, permission cannot be revoked."** Resource rights and relationships can change before token expiry; handle per freshness policy.

**"On policy failure, trust the prior cached result to preserve uptime."** Stale `ALLOW` caches can exceed accepted revocation delays.

**"A `403` test proves there is no bug."** Side effects in DB, queues, and storage must be checked.

## 27. Practical Exercise: Finding Invalid Propagated Trust

A platform has two chains:

```text
Browser -> API gateway -> Export API -> Queue -> Export worker -> Object storage
Partner -> Webhook gateway -> Grading queue -> Grading worker -> Grade DB
```

Current state:

- API gateway verifies login and adds `X-User-Id`, yet the backend also accepts that header over direct routes.
- Export API trusts `role=teacher` and `tenantId` sent by the client.
- Export worker uses a DB account reading all tenants and does not verify jobs at execution time.
- Grading webhook verifies HMAC, yet the worker accepts `jobId` and `tenantId` asserted by the partner.
- Pre-signed report download URLs are long-lived without a clear revocation policy.
- On PDP timeout, several APIs use cached `ALLOW` indefinitely.

### Requirements

1. List **at least six invalid trust inferences**.
2. Redraw the trust graph and specify for each edge **which claims may be trusted and which may not**.
3. Write a delegation contract for a job exporting class X of tenant A.
4. Propose **two positive tests and eight negative/fault tests**.
5. Identify one confused deputy risk, one TOCTOU issue, and two residual risks after redesign.

### Reference Guidance

**Invalid inferences:** trusting self-asserted identity headers; treating body role/tenant as permissions; gateway identity replacing authz; queue treated as authorization proof; worker exercising broad DB role per user request; signed webhook substituting for job validation; unexpired URL replacing current permissions; indefinite cached `ALLOW` on PDP failure.

**Valid delegation:** job J authorizes `export-worker` only to read course X of tenant A to build a private report, within an approved time window, from an authorized actor; job store is the scope source, worker cannot edit grades or read tenant B, download route checks permissions per contract.

**Positive tests:** authorized instructor A exports class X and downloads own report; partner A validly signs results for a job truly assigned to A and grading updates under valid state.

**Negative/fault tests:** forged `X-User-Id` header; self-asserted role; course in tenant B; wrong-audience token; worker attempting grade updates; queue job with wrong `tenantId`; valid partner HMAC for wrong job; webhook replay; PDP timeout with stale cached `ALLOW`; user permissions revoked followed by URL download attempt per business policy.

**Confused deputy:** worker using broad DB role to export data beyond user permissions. **TOCTOU:** user permissions revoked between job creation and execution/download. **Residual risks:** compromised partner keys, misuse of genuinely authorized accounts, overly broad workload configuration, or non-instant revocation of already-issued URLs.

## 28. Checklist for Evaluating "Trust Does Not Propagate Automatically"

- [ ] Identified trust anchors, issuers, and components authorized to attest each claim type?
- [ ] Every trust relationship specifies explicit purpose, scope, resource, lifetime, and conditions?
- [ ] Distinguished identity, integrity, provenance, authentication, and authorization?
- [ ] Business permissions are never inferred solely from a signed token or valid TLS connection?
- [ ] Checked token issuer, audience, algorithm, expiration, and scope appropriately?
- [ ] Gateway identity headers originate from a trusted source and cannot be bypassed by clients?
- [ ] Clients, queues, and partners cannot self-assert `tenantId`/role as proof of privilege?
- [ ] All delegation is explicitly authorized and never broader than the source scope?
- [ ] Role hierarchies specify inheritance rules and tenant/resource limits rather than relying on role names?
- [ ] Service identity and end-user authority are separated and checked at the right times?
- [ ] Workers/consumers verify jobs against authoritative sources prior to side effects?
- [ ] Checked for confused deputy flaws on workloads holding broad DB/storage privileges?
- [ ] Validly signed webhooks still undergo job/tenant/state validation and anti-replay?
- [ ] PKI/mTLS is used strictly for peer/channel authentication, not substituting for business authz?
- [ ] Data relayed by internal APIs/queues/modules retains provenance and trust-level tracking?
- [ ] Caches, tokens, and signed URLs have explicit freshness, revocation, and lifetime policies?
- [ ] PDP/job store/KMS failures never cause fallback to `ALLOW` or admin privileges?
- [ ] Tested wrong-audience tokens, signed-but-wrong-job webhooks, cross-tenant access, and replay?
- [ ] Negative tests verify DB, jobs, events, files, and side effects remain unchanged?
- [ ] Verified effective IAM, DB grants, queue producers/consumers, proxies, and storage permissions?
- [ ] Residual risks, evidence, and owners are documented in architectural decisions?
- [ ] Review triggers exist when adding partners, token issuers, services, roles, tenants, or delegation flows?

## 29. Key Takeaways

**Trust does not propagate automatically** because every trust relationship is meaningful only for **one type of evidence, one permission scope, and specific conditions**. The gateway authenticating a user does not grant them permission to edit grades; mTLS authenticating a service does not grant business authority; a valid HMAC does not turn a payload into a valid tenant result; a message sitting in an internal queue is not a license for a worker to exercise broad privileges. **Delegation and trust chains can be valid when explicitly designed, constrained, and verified at each link**, rather than relying on "chained" implicit trust. To design securely, maintain trust boundaries, identify the authoritative source of every claim, check actor–action–resource–context at execution time, fail securely, and prove via positive/negative tests that a trusted link cannot be exploited to escalate privileges at the next link.
