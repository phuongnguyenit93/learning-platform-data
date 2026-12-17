# Caller Privilege and Callee Privilege

## 1. Why Must We Distinguish Caller and Callee Privileges?

In a layered architecture, a sensitive operation is rarely executed from start to finish by a single process or person. A user sends a request to an API; the API calls another service; that service reads a database, signs with KMS, or pushes a job onto a queue for a worker to run later. **Each step has its own principal, privilege level, and trust boundary.**

Two key concepts:

- **Caller privilege** – the set of permissions and authorization conditions of the **party initiating a call** with respect to the requested operation and resource. A caller can be a user, service, worker, CLI, job, or automation. Not every caller has the same type of identity.
- **Callee privilege** – the privileges that the **party receiving and executing the call** can exercise in its runtime environment, such as a database role, workload identity, KMS permissions, storage access, system administration rights, or authority delegated by another service.

Example in a learning platform:

1. Instructor A is only permitted to view grades for class L.
2. `Grade API` holds DB permissions to read the `grades` table across many classes to serve all requests.
3. A requests `GET /grades/record-B`, where the record belongs to instructor B's class.
4. If the API only checks **the service's own** DB permission without checking **A's permission** on the record, the API can return unauthorized data.

This is a common form of **confused deputy** (a privileged component tricked into exercising its privilege for an under-privileged caller). The callee has the technical ability to perform the operation, yet the caller **lacks authority to ask the callee to do it**.

**Core message:** *that the callee can do it* does not mean *the caller is authorized to request it*. Conversely, *that the caller has business authority* does not automatically give a low-privilege callee DB/KMS permissions. The design must control both **request authority** and **execution authority** at their respective points.

### 1.1. Learning Outcomes

After this lesson, learners can:

1. Explain caller, callee, immediate principal, initiating principal, effective privilege, and multi-service delegation.
2. Distinguish **service identity authentication** from **action authorization per user, tenant, and resource**.
3. Analyze cases where a low-privilege caller invokes a high-privilege callee and scenarios where a high-privilege caller invokes a callee lacking capability.
4. Detect confused deputy, privilege escalation, scope expansion, lost identity context, role spoofing, and bypass paths via internal APIs, queues, databases, or KMS.
5. Design secure delegation contracts, bound permissions by action/resource, verify context provenance, and enforce checks prior to side effects.
6. Define security objectives, test matrices, and audit trails to evaluate architectural decisions before deployment.

This lesson belongs to the **Hierarchical trust** chapter of the secure design principles module: applying **least privilege, secure defaults, defense in depth, complete mediation, non-bypassability**, and **fail securely** to protect boundaries between trust layers.

## 2. Terms That Must Be Used Precisely

| Term | Meaning | Verification Question |
| --- | --- | --- |
| **Caller** | Principal directly sending a request or command to an interface | "Who actually made this call?" |
| **Initiating actor** | User, system, or process that initiated the work from the beginning | "Who originated this intent?" |
| **Callee** | Component receiving the request, capable of deciding or executing an operation | "Which component can cause side effects?" |
| **Effective principal** | Identity holding actual privileges where the action executes, e.g., DB role or workload identity | "Which credential do DB/KMS see?" |
| **Authorization** | Decision permitting a principal to execute an action on a resource in context | "What privilege evidence matches this action?" |
| **Delegation** | Granting bounded authority to another party to act on one's behalf or within a scope | "Who grants, what, for how long, and is it revocable?" |
| **Impersonation** | Executor assumes an identity representing another principal via a defined mechanism | "Is there valid authorization to act under that identity?" |
| **Privilege escalation** | Principal attains capabilities beyond granted privilege scope | "Where did impact exceed initial scope?" |
| **Confused deputy** | Legitimately privileged component tricked into acting for an unauthorized party | "Does the callee distinguish its own rights from the caller's rights?" |
| **Trust boundary** | Where data/identity/privileges cross between zones with different trust assumptions | "What information must be re-verified when crossing the boundary?" |

**The immediate caller may differ from the initiating actor.** For example, a worker calls `Certificate Signer`: the immediate caller is `certificate-worker-prod`, whereas the initiating actor may be a student who requested a certificate or a scheduler authorized to run autonomously. Do not label every call as "user X calling directly" when multiple components delegate to one another.

### 2.1. Authentication and Authorization Are Two Separate Steps

An API verifying that service A called it via mTLS or a service token only knows **who A is**. It has not proven A is authorized to call `admin:grant-role` or export tenant B's data. Similarly, knowing user U is logged in does not prove U may edit grades for class L.

Separate:

- **Authentication:** does the principal hold a verified identity?
- **Service authorization:** which operations of the callee may this principal invoke?
- **Business authorization:** which actions may the initiating actor/job perform on which resources, tenants, and workflow states?
- **Execution authority:** does the callee hold the necessary DB/KMS/storage privileges and **no broader than required**?

A valid request must satisfy **all applicable conditions**, not just one step.

## 3. Two-Way Privilege Model at the Execution Point

Consider a call `Caller → Callee → Protected resource`.

To produce a side effect, the system typically must answer two questions:

1. **What is the caller allowed to request?** Decided based on principal, action, resource, tenant, relationships, state, and active context.
2. **What is the callee allowed to execute?** Decided based on workload/DB/KMS roles, granted capabilities, resource scope, and infrastructure policy.

The intent can be expressed as:

```text
Request may execute only if:

  authenticate(caller) == VALID
  AND caller_authorization(caller, action, resource, context) == ALLOW
  AND callee_operation_allowed(callee_identity, operation, resource) == ALLOW
  AND workflow_state_is_valid(resource, context) == TRUE
  AND required_evidence_is_fresh_and_bound_to_request == TRUE

Else:
  DENY or fail securely without side effect.
```

This is a **logical model**, not a mathematical formula for every system. In a scheduler-initiated job, there may be no end user to check; instead there must be **scheduler authority, job policy, and approval state**. In a delegated action, the caller's permissions may be translated into a specific capability for the callee. Privileges do not necessarily form a linear hierarchy of roles where a simple intersection suffices.

### 3.1. Why Looking Only at "High/Low Level" Fails

| Case | Caller Privilege | Callee Privilege | Right Decision |
| --- | --- | --- | --- |
| Student requests to view another's grades | Can view only own grades | Grade API can read many records | **Deny** because caller lacks resource privilege. |
| Authorized instructor requests grades for own class | Holds `grade:read` for class L | API holds appropriate DB read role | **Allow** if state and conditions remain valid. |
| Admin asks service to read a DB the service lacks access to | Admin holds business authority for action | Callee lacks DB permission | **Do not auto-elevate callee**; needs separate workflow/service granted rights if truly needed. |
| Preview Worker asks Certificate Signer to sign arbitrarily | Lacks certificate issuance rights | Signer holds KMS Sign permission | **Deny** even though Signer can sign with the key. |
| Scheduler creates approved maintenance job | Permitted to run job in specific scope | Migration Runner has bounded schema rights | **Execute only valid job**, within granted window and scope. |
| Service A uses client token for service B | A permitted to invoke some operations | B holds sensitive data | **Do not treat token as authorization for B**; verify issuer, audience, scope/delegation, and resource. |

High privilege **does not automatically flow down or back up a call chain**. An application admin may not hold KMS `DeleteKey`; a database owner may not alter cloud IAM. Two privilege axes may be **of different kinds**, so trust hierarchies must be described by **actual capabilities**, not merely `admin > user` labels.

### 3.2. Technical Privileges and Business Permissions Do Not Always Align

A service needs a DB role sufficient to read tables across multiple tenants to serve valid requests. **Technical privilege broader than any single request** is not automatically an implementation bug, yet it is a risk requiring control. The service must enforce **per-request authorization** and, where feasible, further restrict DB privileges (scoped roles, RLS, views, tenant-specific credentials) to limit damage if API logic errs.

Conversely, never solve a service's missing privilege by granting `db_admin` just to "make the flow work." Callee privileges may need **separation by operation type** or routing through a dedicated controlled executor.

## 4. Hierarchical Trust Does Not Mean Blind Trust by Rank

**Hierarchical trust** describes how components at different levels of authority depend on and delegate to one another. A policy service, business API, and worker may sit at layers with **different impact capabilities**. Yet "upper layer" and "lower layer" only carry meaning when we explicitly define:

- Who grants privileges to whom?
- Can privileges propagate intact, partially, or not at all?
- Which layer may modify policies or identities of another layer?
- When one layer is compromised, which layers can authority reach?
- Is there any `superuser` or shared service account that breaks the layering?

### 4.1. Three-Layer Chain Example

```mermaid
flowchart LR
    USER["Instructor U: per-class permission"]
    API["Grade API: data read/write rights"]
    JOB[("Approved Export Job")]
    WORK["Export Worker: DB read-only"]
    DB[("Grade DB")]
    FILE[("Private Export")]
    AUTH["Authorization Policy"]

    USER -->|"Request export"| API
    API -->|"Check U + class/tenant"| AUTH
    API -->|"Create scoped job only"| JOB
    JOB --> WORK
    WORK -->|"Read job and verify privilege"| AUTH
    WORK -->|"Scoped DB role"| DB
    WORK --> FILE
```

**U's permission** does not automatically turn into omnipotent API privilege; **the API's privileges** do not become admin rights for the worker; **the worker's DB privileges** do not make every queue message valid. Every arrow boundary requires enforcement conditions.

### 4.2. Attackers Need Not "Stand at the Top Tier"

If a low-privilege service can instruct a high-privilege service to run sensitive commands via `/internal/do-anything`, the lower tier can indirectly wield top-tier privileges. This is **privilege escalation through a callee**, even though the low-privilege service holds no sensitive keys or credentials itself.

Therefore, hierarchical trust reviews must analyze the **call graph and side-effect capabilities**, not just isolated IAM role lists.

## 5. Confused Deputy: The Classic Flaw When Callee Outranks Caller

**Confused deputy** occurs when a callee exercises privileges it holds for an **insufficiently authorized request**, typically due to confusing caller identity, purpose, or scope.

### 5.1. Example of a Grade Export Endpoint

```python
# VULNERABLE pseudocode: do not use in real applications.
def internal_export(request):
    # Only checks that request arrived over internal network.
    target_tenant = request.body["tenant_id"]
    return db_admin.read_all_grades(tenant_id=target_tenant)
```

The API holds a high-privilege DB role, yet **fails to verify who the caller is, which tenants the caller may export, or whether the request was approved**. Another workload with network reachability to the API can abuse the callee's DB rights.

### 5.2. Authority-Checking Design Approach

```python
# Pseudocode illustrating caller protection and operation scope.
def export_grades(request):
    actor = identity.verify_user_or_workload(request)
    if actor is None:
        raise Unauthorized()

    export_scope = resolve_scope_from_authoritative_records(request)
    decision = policy.evaluate(
        subject=actor,
        action="grade:export",
        resource=export_scope,
        context=current_workflow_context(export_scope),
    )
    if decision != "ALLOW":
        raise Forbidden()

    job = jobs.create_authorized(
        initiating_actor=actor.id,
        action="grade:export",
        scope=export_scope,
        revision=export_scope.revision,
        expires_at=bounded_expiry(),
    )
    return {"job_id": job.id}
```

At execution time, the worker must read the trusted job, verify workload identity, status, expiration, revision, and scope; and use a **bounded DB role** instead of `db_admin`. An `ALLOW` at job creation **does not last indefinitely** if permissions or resources can be revoked, unless explicit snapshot/approval rules are designed.

### 5.3. Three Indicators of a Confused Deputy

1. **Callee holds powerful credentials:** DB admin, signing keys, partner tokens, backup deletion, or IAM alteration capability.
2. **Caller controls targets:** resource ID, tenant, destination URL, recipient, action, or payload contents.
3. **Callee fails to bind target to caller privilege:** superficial header/network checks, trusting self-asserted `approved=true`, or skipping checks because it is an "internal" endpoint.

A schema-valid request does not prove authority. Likewise, "no parser vulnerabilities found" does not prove the absence of confused deputy, as the flaw primarily lies in **delegation contracts and scope**.

## 6. Immediate Caller, Initiating Actor, and Delegation Chain

A modern system may have a flow like:

```text
Student U → Course API A → Completion Service B
          → Job Queue → Certificate Issuer C → KMS Sign

Immediate principal at each hop changes:
  U calls A
  A calls B
  Worker calls C
  C calls KMS

Yet the business request still requires evidence:
  student/course/completion conditions/certificate eligible for issuance.
```

When B receives a request from A, asking "Is A a trusted service?" **is not enough**. B also needs to know **which operations A may request**, and if the operation depends on user privilege, **where authority to act for U comes from**.

### 6.1. Three Common Models

| Model | Who Is the Authorized Principal? | Required Evidence |
| --- | --- | --- |
| **Direct user request** | Authenticated user | Token/session and resource/action permission, not merely login. |
| **On behalf of (OBO)** | Service calling on behalf of a specific user | Service identity + valid delegation evidence for user, audience, scope, expiry, and resource. |
| **Service/scheduler initiated** | Workload permitted to self-initiate per policy | Workload identity, job/policy/approval, action and resource bounds; do not invent a fake user. |

**Do not turn every job into "running as admin"** merely for lacking a user session. A scheduled task can have its own *service principal* with pre-approved permissions and constraints.

### 6.2. Forwarding Tokens Is Not Always Correct

A service receiving an access token whose audience is A **should not blindly forward that token to B** expecting B to treat it as valid privilege evidence. In a sound token model, B must verify issuer, signature, audience, lifetime, scope, and context. When delegation is needed, use platform-supported **token exchange/on-behalf-of** mechanisms yielding a token aimed at the exact callee with minimal scope.

Using a single token with an overly broad audience across all services increases **token replay or scope expansion** risk if one service is compromised. Authorization must depend on business requirements, not "this token was valid at the Gateway."

### 6.3. Identity Headers and Internal Networks

Headers like `X-User-Id`, `X-Role`, or `X-Caller-Service` can be useful for passing context **only when the issuing source and transport channel are provably protected**. If clients can inject headers and the backend cannot distinguish origins, callers can spoof other actors.

Similarly, private IPs, VPCs, Kubernetes namespaces, service DNS, or mTLS peer identities solve only **part** of the problem: mTLS authenticates the peer, without automatically proving a user's permission on a resource.

## 7. Per-Request Authorization: Authority Does Not "Flow" Unchecked Across Layers

Privileges can be **attenuated, converted into a scoped capability, or re-evaluated** when moving from caller to callee. What is unsafe is automatically **expanding** privilege based on call-chain position.

### 7.1. Principle of Attenuation

When delegation is needed, authority granted to an acting component should **never exceed the purpose of the authorized request**, for example:

- Action `certificate:issue`, not `kms:admin`.
- Resource `course_id=C` and `student_id=U`, not all students.
- Scope `tenant_id=A`, not all tenants.
- A specific job/revision, not arbitrary future payloads.
- Appropriate expiration, not eternal credentials.
- Audience restricted to the exact callee/worker, not all services.
- Invocation limits or replay protection if required by business logic.

**Privilege attenuation** is not simply taking the intersection of two role lists. Authority granted to a worker may be a **different action** from the user's permission (user may request grade export; worker may read data and write files). The system must prove the **authorized relationship between the request and those technical operations**.

### 7.2. Per-Job Capability

```text
Authorized job:
  id: job-742
  initiating_actor: teacher-17
  tenant: school-A
  action: grade:export
  resource: class-L
  content_revision: 12
  state: APPROVED
  expires_at: bounded expiry

Worker execution:
  verify workload identity
  resolve job by id from trusted store
  check job state / expiry / revision / revocation policy
  check workload is allowed to execute grade:export
  restrict DB read and output to authorized scope
  record final outcome and audit
```

A queue message may need only `job_id`; authority must not be created by having the caller add `approved=true` to the payload. If using a signed capability instead of a record lookup, specify its **issuer, audience, scope, lifetime, anti-replay, and revocation ability**. Never assume a valid signature means eternally active authority.

### 7.3. Conditions Must Bind to Actual Resources

An actor belonging to tenant A may still be barred from viewing all data in tenant A. Permissions often depend on **ownership, class assignments, workflow state, field-level permissions, expiration, purpose, and context**. Receiving `tenant_id=A` from the caller is not enough; reconcile the resource at an authoritative source and enforce active policy.

## 8. Privilege Hierarchies in Databases and Operating Systems

Caller/callee privilege issues do not appear only between HTTP services. They exist inside **database functions, stored procedures, OS processes, and administrative tools**.

### 8.1. Invoker Rights and Definer Rights

In databases, a function/procedure can execute under the caller's privileges (invoker) or the definer's privileges (definer), depending on engine and configuration. This is a classic boundary:

- **Invoker rights:** operations are primarily governed by the caller's DB privileges, helping limit self-elevation past grants.
- **Definer rights:** callee can execute with the privileges of the function-owning principal, higher than the caller's; useful for providing controlled operations yet capable of creating escalation paths.

For instance, a procedure holds `UPDATE` permission on the grades table that normal DB roles lack. If the procedure accepts `grade_id` and `new_score` and updates arbitrarily, low-privilege callers can abuse **definer rights**.

### 8.2. Pseudocode Illustrating the Flaw

```sql
-- Conceptual model, NOT a complete safe DDL example.
-- A function executing with owner rights but lacking business guards.
CREATE FUNCTION publish_any_grade(input_grade_id bigint)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
AS $$
BEGIN
    UPDATE grades
    SET status = 'PUBLISHED'
    WHERE id = input_grade_id;
END;
$$;
```

If `EXECUTE` is broadly granted and tenant/approval/state checks are missing, callers use the function owner's privileges to publish grades without authorization.

### 8.3. Controls for Definer Rights

- Restrict `EXECUTE` to specific DB roles/callers.
- Keep the function's impact narrow; do not provide a generic "update_anything."
- Check policy and data conditions appropriately; do not trust caller-asserted parameters.
- Avoid dynamic SQL from untrusted input; use parameterization and allowlists where needed.
- In PostgreSQL, pay attention to `search_path` on `SECURITY DEFINER` and object/function resolution; protect against object shadowing.
- Use an owner with minimum grants needed for the function; never default to superuser out of habit.
- Audit sensitive operations, check transactions/row versions, and restrict permissions to create/alter functions.
- Review interactions with RLS, owner privileges, and `BYPASSRLS`; do not treat RLS as unbreakable under all configurations.

**Limitation:** databases do not automatically know web user identities when all requests share a single DB role. If the service passes user context into the DB, the context's source and spoofing risk must be evaluated.

### 8.4. Privileged Processes in the Operating System

Mechanisms like `setuid`, running programs with administrative privileges, or user-serving daemons likewise create a **low-privilege caller → high-privilege callee** model. The callee must constrain its API and inputs, never executing arbitrary commands for the caller. Use high privileges strictly for required operations and narrow the callable interface.

A root-running process should not turn arbitrary input into the ability to read/delete any file merely because requests arrive over an internal Unix socket. **A local connection does not automatically prove business authorization**; socket permissions and peer identity are only part of the control.

## 9. Higher-Privilege Caller Than Callee: Do Not Auto-Escalate to "Help" the Caller

The reverse mistake is also common: a user/admin holding business authority asks a callee to do something the callee **lacks execution privilege for**, so the team grants system-wide privilege to the callee.

For example, a training director has authority to approve certificate issuance, yet `Notification Worker` only holds email-sending rights. When adding an "approve and sign" feature, do not give the signing key to Notification Worker. Create or use a **Certificate Issuer** with controlled signing authority and route approval flows through policy.

### 9.1. A Functional Separation Model

| Role | Can | Should Not Have |
| --- | --- | --- |
| **Training Administrator** | Approve certificate issuance requests within scope | Directly call `kms:Sign` with personal credentials outside workflow. |
| **Completion Service** | Verify course completion conditions | Sign certificates or grant IAM roles. |
| **Certificate Issuer** | Sign verified and approved certificate payloads | Alter IAM policies, self-modify academic records. |
| **Delivery Worker** | Send files/download links to right recipients | Use signing keys or read out-of-scope records. |
| **KMS** | Execute permitted operations per key/principal | Decide from business logic whether a student completed a course. |

**The initiating actor's permission does not automatically authorize a callee to invoke downstream operations.** If a callee lacks needed privileges, the fix is **redesigning delegation/roles through a formal review**, not broadening an old service account.

### 9.2. Difference Between "Permitted to Request" and "Capable of Executing"

- Policy may return `ALLOW` for an admin's certificate issuance request.
- KMS may deny `Sign` to Notification Worker.
- This is the right behavior if Notification Worker **is not designed to sign**.
- Software must not treat a KMS denial as a reason to fall back to a hardcoded private key or switch to an all-powerful service account.

A fail-secure system can report a feature temporarily unavailable when lacking the right executor, rather than **attempting to cross execution boundaries**.

## 10. Primary Case Study: Certificate Signer as a Privileged Callee

A learning platform includes `Student Portal`, `Completion Service`, `Issuance API`, `Certificate Issuer`, `KMS`, and `Delivery Worker`. KMS permits Certificate Issuer to sign the organization's certificates.

### 10.1. Threat Model

An attacker may:

- Submit an `issue` request for an uncompleted student.
- Swap `student_id` or `course_id` to someone else's data.
- Compromise a worker holding only preview/PDF rights and call the internal issuance endpoint.
- Inject a forged message with `completed=true` into the queue or replay an old job.
- Modify the payload after a reviewer approved it.
- Supply self-asserted identity context such as `X-Caller-Role: admin`.
- Exploit a bug in Issuance API to pick a different signing key.
- Exploit a Completion Service outage to trigger an `ALLOW` fallback.

**Objective:** anyone able to call a service or send a message **must not gain arbitrary power to request signing of any content** simply because Certificate Issuer holds KMS Sign privileges.

### 10.2. Privilege-Aware Architecture

```mermaid
flowchart TD
    U["Student / Administrator"]
    API["Issuance API: caller AuthN/AuthZ"]
    COMP["Completion Service: condition source"]
    JOB[("Authorized issuance job / revision")]
    Q[("Queue: producer ACL")]
    ISS["Certificate Issuer: privileged callee"]
    KMS["KMS: key-level Sign permission"]
    OBJ[("Certificate Storage")]
    DEL["Delivery Worker: no signing rights"]
    AUD[("Audit")]

    U --> API
    API --> COMP
    API -->|"Only when eligible"| JOB
    JOB --> Q --> ISS
    ISS -->|"Check job + workload identity"| JOB
    ISS -->|"Sign approved payload"| KMS
    ISS --> OBJ
    OBJ --> DEL
    ISS -.-> AUD
    API -.-> AUD
```

Required guarantees:

1. **Caller policy:** a student or admin can only initiate requests matching their privileges.
2. **Business state:** completion status comes from backend sources, not `completed=true` in the request.
3. **Job authority:** certificate content, recipient, tenant, course, and revision bind to approval evidence.
4. **Workload policy:** only Issuer is permitted to process issuance jobs and invoke the signing key.
5. **KMS grants:** exact required key/operation only; Issuer cannot delete keys or alter IAM.
6. **No replay:** atomic job claim/transaction and idempotency; avoid duplicate signing on redelivery.
7. **No privilege leak:** Delivery Worker holds no signing keys; output/private data has proper download controls.
8. **Fail securely:** if completion/job/policy cannot be verified, do not sign.

### 10.3. Anti-Pattern: Signer Uses Its Privileges for Any Caller

```python
# VULNERABLE pseudocode, do not use in production.
def internal_sign_certificate(request):
    payload = request.json()["certificate_payload"]
    # Request reached internal endpoint so treated as authorized
    signature = kms.sign(KEY_ID, encode(payload))
    return {"signature": signature}
```

**Critical flaw:** the callee holds `kms:Sign`, yet fails to prove the caller is authorized to issue certificates, that the payload has a trusted origin, that the key/purpose matches, or that approval exists. A network flaw or compromised worker turns the endpoint into a **signing oracle** within the key's capability.

### 10.4. Authority-Bound Execution Approach

```python
# Intent pseudocode, requires real transaction/identity implementation.
def execute_certificate_issue(request):
    callee = workload_identity.verify(request)
    if callee is None:
        raise Unauthorized()

    input_data = schema.validate(request.json())
    job = authorized_job_store.get(input_data["job_id"])
    if job is None:
        raise NotFound()

    if not service_policy.allows(
        subject=callee,
        action="certificate:execute-issuance",
        resource=job,
    ):
        raise Forbidden()

    if job.state != "APPROVED" or job.is_expired():
        raise Conflict("job not executable")
    if not business_policy.valid_approval(job):
        raise Forbidden()

    # Claim must atomically bind job/revision.
    snapshot = authorized_job_store.claim_once(
        job_id=job.id,
        expected_revision=job.revision,
        worker_identity=callee.id,
    )
    if snapshot is None:
        raise Conflict("stale or duplicate issuance job")

    payload = build_certificate_from_authoritative_snapshot(snapshot)
    signature = kms.sign(
        key_id=key_for_issuer_and_tenant(snapshot),
        message=canonical_bytes(payload),
    )
    result = certificates.store_once(snapshot.id, payload, signature)
    audit.record_issuance(snapshot.id, callee.id, result.status)
    return result
```

This illustration **does not completely solve re-signing after a crash**: `kms.sign` and object storage may lie outside the same transaction. Real systems need idempotency, state machines, outbox/reconciliation, and retry design to prevent unintended duplicate certificates.

Moreover, KMS signing permissions typically control only principal/key/operation, **without understanding course completion**. Issuer is responsible for checking the job/payload; keys are protected via IAM/KMS grants to restrict other services' privileges.

## 11. Grant Only Required Privileges at Each Hop

A call chain can be designed with **distinct yet clearly linked permission contracts**.

| Hop | Immediate Caller | Callee | Privilege Needed at Hop | Privilege That Must Not Arise |
| --- | --- | --- | --- | --- |
| Portal → Issuance API | User U | API | `certificate:request` on matching course/student | `certificate:sign-any`. |
| API → Completion Service | API workload | Completion Service | `completion:verify` on exact course/student | Editing completion records. |
| API → Job Store | Issuance API | Job Store | `issue-job:create` after authorization | Creating arbitrary approved jobs from client input. |
| Queue → Issuer | Issuer consumer | Job/Policy | `issue-job:execute` on valid job, revision, state | Running any message merely for being in queue. |
| Issuer → KMS | Issuer workload | KMS | `Sign` with purpose-specific key | `DeleteKey`, `PutKeyPolicy`, or access to other keys. |
| Issuer → Storage | Issuer workload | Object Storage | Write certificate scoped by job/tenant | Reading/deleting entire backups. |
| Storage → Delivery | Delivery Worker | Storage | Read output to deliver within permitted scope | Using signing keys or exporting unrelated data. |

A vital principle is **separating service accounts by function**. If Certificate Issuer and Preview Worker share a `platform-worker` identity holding KMS Sign, any flaw in Preview Worker opens a path to sign certificates.

### 11.1. Shared Credentials Merge Callee Privileges Across Services

If multiple processes share a single token or high-privilege role, the boundaries shown on architecture diagrams disappear. Inventory credentials and assess **what a compromised component could execute using those credentials**, not merely the APIs it is expected to call.

### 11.2. Trustworthiness of Gateways, Proxies, and mTLS

A gateway can authenticate users; a service mesh can authenticate workloads. These are two **different pieces of evidence**. The service owning side effects must know whether it has sufficient evidence for **caller/action/resource**. Do not place an instructor's permission decision on a grade solely in a proxy layer if the proxy cannot read current class assignments.

## 12. Identity Propagation Flaws: Headers, JWTs, and Token Exchange

### 12.1. Know Who Issued a Claim and Who May Use It

A `role=admin` claim inside a JWT is meaningful only when the token is verified for the right issuer, signature/algorithm, audience, lifetime, and receiving system policy. It can also **no longer reflect current privileges** if the role was revoked or the resource changed state.

Never:

- Trust `X-User-Id` or `X-Service-Role` when clients can inject them.
- Forward a user access token to a service with a different audience without appropriate delegation.
- Use one system-wide-scope service token for every RPC.
- Treat an unexpired `exp` as proof that roles/permissions were not revoked when the product requires earlier revocation.
- Infer tenant from a client-supplied string without reconciling against identity and resource.

### 12.2. Delegation Needs a Chain of Evidence

A delegation contract may specify:

```text
issuer: trusted authority
subject: initiating actor (or service principal)
delegated_to: service B
audience: service B only
action: grade:export
tenant: school-A
resource: class-L
approved_revision: 12
issued_at / expires_at: bounded
authorization_version: optional, if policy requires
nonce / idempotency reference: when relevant
```

**This contract does not have to be encoded as a JWT.** An opaque capability or server-side job reference can be used. What matters is that the callee **verifies issuer, content, expiration, and scope**, without letting callers fabricate evidence.

### 12.3. Minimize Privilege Propagation (*Attenuation*)

An intermediate service is permitted to **narrow** scope when forwarding a request, such as narrowing `document:read` on a folder to `document:read` on a specific file. It must never expand into `document:delete`, `user:grant-admin`, or cross-tenant rights. If a business flow needs new permissions, it requires a **fresh authorization decision** from an authoritative source.

## 13. Queues and Long-Running Jobs: Caller Privileges Can Expire

At 09:00, instructor U is authorized to create a class L export job. At 10:00, U's permission is revoked; at 10:15, the worker pulls the message. **The callee at 10:15** cannot infer "the job was queued earlier, so it remains authorized forever."

### 13.1. Define Lifecycle Authorization Semantics

Several models may be acceptable depending on risk:

- **Reauthorize on execution:** initiating actor/job privileges are rechecked when the worker runs.
- **Bounded approved snapshot:** a valid approval bound to a specific payload/revision may permit completion within a window even if the initiator's role later changes, provided policy explicitly defines it.
- **Checkpoint revalidation:** for long jobs, recheck at each stage or chunk when permissions/targets can change.
- **Cancel/revoke:** upon revocation/cancellation signal, worker initiates no new side effects beyond defined bounds.

No single "cancel every job immediately" rule fits every transaction; yet every system must document **authority validity and limits**. Never let privileges persist indefinitely merely by sitting in a queue.

### 13.2. How Workers Identify Caller and Callee

- **Worker's caller** may be queue delivery or a scheduler; authenticate event source/ACL appropriately.
- **Initiating actor** is the authorized user or service recorded in the job record.
- **Effective principal at DB** is the worker's workload DB role, not necessarily a user role.
- **Side-effect callee** is the database, object storage, KMS, or partner service.

Audits should capture these identities appropriately. A log saying only `worker-3 executed` cannot show **who requested** or **what privilege authorized** it.

### 13.3. Race Conditions Between Check and Use

If an approval is revoked right after the worker reads `state=APPROVED`, a transaction/conditional claim or fencing/versioning may be needed to ensure **state transitions at the commit point** do not violate rules. When side effects occur in KMS or external systems outside transactions, define the commit point and idempotency/reconciliation mechanisms rather than promising "a DB transaction will roll back an already-created signature" if untrue.

## 14. Cross-Tenant and Object-Level Access: Same Tenant Caller Is Not Enough

In a multi-tenant platform, `Grade API` often holds a DB role able to query data for multiple schools, while each user has narrow permissions. Asking "do both user and service hold valid roles?" remains insufficient without **resource authorization**.

### 14.1. BOLA/IDOR via Over-Privileged Callee

```python
# VULNERABLE pseudocode.
def get_grade(request, grade_id):
    actor = identity.verify(request)
    if actor is None:
        raise Unauthorized()

    # API's database role can read multiple tenants.
    return grade_repository.find_by_id(grade_id)
```

A signed-in user is a valid caller, yet does not automatically gain permission to view every `grade_id`. A broad DB role must never act as a proxy permit for the user.

### 14.2. Binding Decisions to Authoritative Resources

```python
# Pseudocode illustrating API/domain responsibilities.
def get_grade(request, grade_id):
    actor = identity.verify(request)
    if actor is None:
        raise Unauthorized()

    active_tenant = membership.verify_active_tenant(actor)
    grade = grade_repository.find_scoped(grade_id, active_tenant.id)
    if grade is None:
        raise NotFound()

    if policy.evaluate(
        subject=actor,
        action="grade:read",
        resource=grade,
        context={"tenant": active_tenant.id},
    ) != "ALLOW":
        raise Forbidden()

    return serialize_only_authorized_fields(actor, grade)
```

Database controls still require scrutiny: scoped queries, right DB roles, RLS where appropriate, and checks on copies in caches/exports/analytics. **Tenant membership** does not necessarily permit reading every record within the tenant; access may depend on class, student, state, and field.

### 14.3. RLS and Bounded Callee Privileges

Database RLS can help restrict rows by tenant. Yet if the app sets `tenant_id` in the session and the same DB role can alter session context at will, RLS helps catch **missing-filter query bugs** when the app behaves properly, but will not always stop a fully compromised service.

Assess DB role ownership/`BYPASSRLS`, connection pool resets, stored procedure privileges, verified tenant context, and direct access paths. Do not claim "RLS solves all confused deputy cases" when principal/context origin can still be spoofed.

## 15. Controlling Privilege Escalation via Admin and Control Plane

A high-privilege tier often lies outside the data path: IAM, KMS administration, deployments, schema migrations, backup restores, and policy management. A low-privilege caller can escalate indirectly if permitted to invoke **"internal support"** endpoints able to modify these controls.

### 15.1. Cases Requiring Review

| Caller | High-Privilege Callee | Risk Without Guard | Required Control |
| --- | --- | --- | --- |
| Developer CI job | Deployment Runner able to alter production IAM | Self-grant admin or attach broad roles | Per-pipeline identity, approval, environment scope, and audit. |
| Support operator | User-management service able to lock/grant roles | Modify roles cross-tenant or self-elevate | Action/tenant permissions, SoD/JIT, workflow. |
| Report Worker | Backup service able to delete snapshots | Delete backups even though job only needs reports | Remove path/permission, fine-grained APIs, and separate roles. |
| Preview Worker | Secret Manager/KMS holding multiple keys | Read secrets or sign certificates | Per-workload key grants, egress, and service AuthZ. |
| Migration helper | DB `SECURITY DEFINER` procedure | Edit/delete out-of-scope data | EXECUTE grants, fixed scope, version/approval. |
| Web user | Generic admin automation endpoint | Run arbitrary commands under admin role | Reject arbitrary commands; policy-governed workflows and controlled output. |

**Every "elevated execution" path needs a dedicated security objective.** Saying "only admins can call" is insufficient, since admins come in multiple types scoped by tenant/function. Emergency (*break-glass*) access must have conditions, expiration, justification, audit, and post-review; never build permanent `skip_auth` flags.

### 15.2. Do Not Trust Internal Location

`/internal/*`, private IPs, localhost, mTLS, or a Kubernetes namespace do not grant authorization. The callee must authenticate the caller reliably and run business/authorization checks. **Permitting network reachability** differs from **permitting a privileged action**.

## 16. Authorization Decisions on Failure: Fail Securely on Both Caller and Callee

When privilege evidence is missing, **never use the callee's technical capability as an excuse to "finish the job anyway."**

| Failure Case | Protective Decision | Anti-Pattern |
| --- | --- | --- |
| Cannot verify user or workload | Deny operations requiring authentication | Allowing because request came from internal subnet. |
| Policy service timeout | Perform no sensitive action without valid `ALLOW` | `allow_on_error=true` or indefinite `ALLOW` cache. |
| Cannot read resource tenant/owner | Do not guess from client ID/body | Trusting self-asserted `tenant_id`. |
| KMS denies Sign | Do not sign with unauthorized backup service/key | Using hardcoded private key or opening grants. |
| Job record deleted/changed revision | Do not use stale message as authorization | Trusting `approved=true` or stale job state. |
| Token expired/revoked | Enforce revocation per design | Treating valid signature as permanent permission. |
| DB function lacks permission | Reject or require dedicated authorized flow | Switching function to superuser to "stop errors." |
| Audit/queue failure | Enforce designed recording/side-effect guarantees | Reporting success when audit/outbox write was lost or unpersisted. |

### 16.1. Use Validity-Bounded Decision Caches, Not Eternal Caches

A prior `ALLOW` decision may be valid only for a specific **subject, action, resource, context, policy version, and time window**. When permissions change, resources transfer tenants, sessions lock, or new policies activate, TTL/version/invalidation or revalidation commensurate with revocation guarantees must apply.

One specific bug: refreshing TTL on every cache read, letting stale permissions live forever if callers keep polling. For authorization decisions, maximum lifetime should bind to the **authoritative evaluation timestamp**, not auto-extend on cache hits.

### 16.2. Callee Failures Must Not Elevate the Caller

If a DB role lacks `UPDATE`, the right result is denying the update. If a worker lacks KMS Sign, do not retry using a system-wide identity. **Denied infrastructure privileges** can be a sign that controls are working; evaluate the feature and grant rights through formal review rather than "quick-fixing" with wildcard grants.

## 17. Designing Audits for Caller, Callee, and Initiating Actor

An event like "certificate issued" needs enough context to answer **who requested, who approved, who executed, under what authority, and what happened**.

### 17.1. Reference Audit Record

```json
{
  "correlation_id": "req-example-42",
  "initiating_actor": "student-27",
  "immediate_caller": "issuance-api-prod",
  "effective_workload": "certificate-issuer-prod",
  "action": "certificate:issue",
  "resource": "certificate-job-742",
  "tenant": "school-A",
  "authorization_decision": "ALLOW",
  "approval_revision": 12,
  "result": "ISSUED"
}
```

This is an illustrative structure containing no credentials. In real systems, events may span multiple hop records linked by correlation/job ID; do not cram all identities into a single `user` field.

### 17.2. Securing Logs and Audit Trails

- Never log raw access tokens, secrets, private keys, or abusable signed URLs.
- Minimize PII and certificate/grade contents in logs; log permissions and outcomes as needed.
- Restrict who can view/export multi-tenant audits and set appropriate retention.
- Protect against log tampering/deletion where needed; high-privilege service audits should not be arbitrarily editable by that same service.
- Define handling when the audit sink fails; never claim "audited" if not actually persisted.
- During incident response, correlate API, queue, worker, KMS, and database logs via correlation ID.

**Auditing does not replace authorization.** It aids detection and accountability, yet must never justify allowing a privileged operation without privilege evidence.

## 18. Caller–Callee Privilege Test Matrix

Test **both directions**: constrained caller invoking strong callee, and authorized caller invoking a callee lacking execution rights. Also test delegation, expiration, tenants, internal paths, and business state.

| ID | Scenario in Controlled Environment | Expected Outcome |
| --- | --- | --- |
| `HIT-01` | Authorized student views own permitted certificate | Succeeds, returns exact permitted data. |
| `HIT-02` | Uncompleted student sends `completed=true` | Certificate not issued, despite Issuer holding Sign rights. |
| `HIT-03` | User swaps `student_id` to another person | Does not sign for someone else based on client-sent ID. |
| `HIT-04` | Preview Worker has network path to Issuer without issue permission | Issuer denies, no KMS Sign occurs. |
| `HIT-05` | Preview Worker sends `X-Role: admin` header | Forged header creates no caller privilege. |
| `HIT-06` | Service A forwards access token with audience A to B | B rejects wrong-audience/wrong-delegation token. |
| `HIT-07` | Workload holds valid identity but lacks action permission | Denied despite valid mTLS/JWT. |
| `HIT-08` | Caller authorized in tenant A requests tenant B resource | Callee produces no side effect outside tenant A. |
| `HIT-09` | Revoked instructor presents old session/token | Stale rights unusable beyond designed revocation window. |
| `HIT-10` | Approval is revision 3; execution request is revision 4 | Unapproved payload not signed/transitioned. |
| `HIT-11` | Job expired while message remains in queue | Worker rejects/marks expired. |
| `HIT-12` | Message has `approved=true` but job store lacks approval | Operation not executed. |
| `HIT-13` | Job replayed or retried after completion | Idempotency/claim prevents duplicate side effects. |
| `HIT-14` | Notification Worker attempts to call KMS Sign | KMS grants deny despite valid job ID. |
| `HIT-15` | Issuer attempts to use KMS rights to delete keys or alter policy | Blocked per least privilege. |
| `HIT-16` | Approved business admin routes sign request to unprivileged service | Service not auto-elevated; routed to authorized executor or denied. |
| `HIT-17` | Low-privilege DB caller invokes overly broad definer function | EXECUTE/guards block out-of-scope actions. |
| `HIT-18` | Modifying `search_path` or dynamic inputs targeting definer function | Function does not use untrusted objects or escalate past policy. |
| `HIT-19` | Service with compromised read-only DB credential attempts `UPDATE` | DB unchanged; DB privileges deny. |
| `HIT-20` | Secondary API/internal route invokes same command | Does not bypass caller authorization. |
| `HIT-21` | PDP/KMS/Job Store timeout | No fail-open or unverified privilege grants. |
| `HIT-22` | Worker reads job then admin cancels before claim/commit | Conditional state/version guard prevents out-of-policy processing. |
| `HIT-23` | Class instructor creates export job and read-only worker runs | Succeeds in exact tenant/scope; both user and workload audited. |
| `HIT-24` | Tenant A user queries B's certificate/export via cache | B's data not leaked despite cache hit. |
| `HIT-25` | Project A deployment pipeline attempts to edit global IAM | Control-plane privilege does not escalate out of scope. |
| `HIT-26` | Break-glass actor calls action outside window/scope | Denied; valid exceptions audited and post-reviewed. |
| `HIT-27` | Audit sink fails during sensitive operation execution | Follows defined audit/atomicity policy; no false success reported. |
| `HIT-28` | Service configured with shared `platform-admin` instead of dedicated role | Test/policy review catches broad permissions before deployment. |

### 18.1. Verify Actual Results, Not Just Response Codes

If the API returns `403` yet emitted an `IssueCertificate` message causing Issuer to sign minutes later, **the test has failed**. Confirm:

- No unauthorized records/certificates/states created or modified.
- No unauthorized KMS signatures or output objects.
- No queue/outbox events causing delayed side effects.
- DB/KMS credentials genuinely cannot perform out-of-scope operations.
- No cross-tenant data in caches/logs/error responses.
- Retries and duplicate messages never turn a denied request into a success.
- Audits reflect initiating actor, executing workload, and final decision.

### 18.2. Revocation Timing Tests

```text
t0: grant U permission to export class L
t1: U requests export job creation
t2: administrator revokes U–L relationship and commits
t3: worker receives job or retries
t4: worker checks authority per defined policy
t5: side effect executes or is denied

Measure and record:
  - point where revocation takes effect
  - validity of snapshot/approval if permitted
  - all involved replicas, workers, caches/capabilities
  - final state at database/output
```

Never promise "instant revocation" when self-contained tokens, caches, or signed URLs remain active without additional checks. Revocation goals and delays must state **scope, measurement method, and accepted risk**.

## 19. Design Review Process for Caller and Callee Privileges

### Step 1. Identify Sensitive Assets and Side Effects

List certificate issuance, grade publishing, PII export, IAM changes, KMS signing, backup deletion, DB migrations, and partner calls. Each action needs a specific **security objective**.

### Step 2. Map Call Graph from Initiating Actor to Impact

Include client, Gateway, API, service-to-service RPC, queue, scheduler, worker, KMS, database, storage, and admin. For each edge, note **immediate caller, callee, effective identity, and authorization data**.

### Step 3. Mark Trust Boundaries

At each hop, identify which tokens/headers/jobs/capabilities cross, who issued them, who can modify them, who verifies them, scope, and expiration. Never trust data merely for "passing through an internal API."

### Step 4. Separate Caller Authorization and Callee Execution Authority

Write separate conditions for what the user/service/job is **authorized to request** and what the workload/DB/KMS is **permitted to execute**. Never infer one from the other.

### Step 5. Scope Privileges by Action/Resource/Tenant

Use task-scoped service accounts, DB read/write roles, KMS key grants, object ACLs, and appropriate network egress. When delegation is needed, issue capabilities with audience/scope/expiration and verify at the callee.

### Step 6. Protect High-Privilege Points

Inspect Certificate Issuer, DB definer procedures, admin automation, migration runners, support impersonation, CI/CD, and break-glass. Ask: "Can a low-privilege caller control inputs to make the deputy act out of bounds?"

### Step 7. Bind State and Privileges to Time of Use

Check workflow state, revision, approval, and revocation. Use transactions/conditional claims, compare-and-swap, or snapshot binding where needed; handle replay/idempotency and non-transactional side effects.

### Step 8. Design Fail-Secure Errors and Recovery

PDP/IdP/KMS/DB failures must never default to ALLOW. Define timeouts, valid fallbacks, credential revocation, job locking, auditing, and recovery procedures.

### Step 9. Write Two-Way and Multi-Path Tests

Test under-privileged callers invoking strong callees; authorized callers invoking callees lacking execution capability; wrong-audience tokens; internal routes; queue replay; DB definers; cross-tenant access; policy timeouts; concurrency. Verify final side effects.

### Step 10. Observe and Re-Review on Architectural Change

When adding RPCs, workers, service roles, secrets, KMS keys, DB functions, or admin routes, update the call graph and privilege matrix. Monitor IAM drift, denied attempts, token expirations, policy changes, and new principals able to invoke privileged callees.

## 20. Metrics and Evidence for Hierarchical Trust

| Metric | Review Value | Warning Sign |
| --- | --- | --- |
| **Protected operations with caller policy** | Share of sensitive actions enforcing caller/action/resource | Internal endpoints relying solely on network. |
| **Workload/service privilege scope** | Each callee's DB/KMS/IAM roles compared to need | Using `platform-admin` or wildcard grants. |
| **Delegation scope violations** | Count of blocked wrong-audience/action/tenant tokens | Intermediate services broadening scope when forwarding tokens. |
| **KMS Sign calls tied to issuer/job** | Can every signature be linked to a valid job? | Signing without authoritative job/actor/revision. |
| **Cross-tenant negative-test coverage** | Resource/private data paths tested for missing access | BOLA/IDOR or caches returning another tenant's data. |
| **Revocation propagation lag** | How long stale rights/credentials persist after revocation | Tokens/caches/queues remain usable beyond guarantees. |
| **PDP/Job Store/KMS failure behavior** | Confirms no ALLOW fallbacks or secret leaks | Dependency outage activates privilege-bypass mode. |
| **Privilege escalation paths** | What a compromised worker can invoke on high-privilege services | Confused deputy or control-plane abuse paths. |
| **Audit linkage completeness** | Is actor–caller–callee–resource–result tracked? | Logging only "system executed," impeding investigation. |
| **Authorization p95/p99 latency** | Security overhead impact on SLO | Removing checks or opening rights to lower latency. |

A passing test proves behavior only under **tested conditions**. In distributed systems, evaluate replicas, regions, caches, workers, policy versions, and fallback paths. "Both principals hold valid tokens" is not proof of resource scope.

### 20.1. Engineering Tradeoffs to Document

**Reducing callee privilege** can add service roles, policies, token versions, and management tasks. **Rechecking the caller** can increase latency or dependence on PDP/relationship stores. **Splitting execution services** can add network hops, queues, and monitoring overhead.

Select designs based on impact if a callee is compromised, number of tenants/assets exposed, revocation requirements, SLOs, and operational capacity. Never keep shared `db_admin` or `allow_on_error` indefinitely for short-term convenience.

## 21. Practical Exercise: Who Is Using Whose Privileges?

A certificate-issuance platform has `Student Portal`, `Course API`, `Completion Service`, `Certificate Issuer`, `Notification Worker`, `KMS`, and `Certificate DB`.

Initial design:

1. Portal sends `completed=true` when the student clicks the issue-certificate button.
2. Issuance API trusts `X-User-Role: trainer` from the Gateway without verifying header provenance.
3. `Certificate Issuer` and `Notification Worker` share a single service account holding `kms:Sign`.
4. An internal endpoint accepts arbitrary `student_id`, `course_id`, `template`, and `key_id`, then signs.
5. API enqueues `approved=true` without an authorized job record.
6. Course API's token is forwarded unchanged to Issuer, even though its audience was strictly Course API.
7. Issuer holds KMS `Sign`, `DeleteKey`, and key-policy modification rights.
8. When Completion Service times out, the system automatically issues certificates for pending requests.
9. KMS audit records only `certificate-issuer`, with no link to initiating actor or job.
10. A DB definer procedure can modify `certificate.status` for any record if the caller knows the ID.

### Requirements

1. For each call path, list **immediate caller, initiating actor, callee, and effective principal**.
2. Point out at least **eight places where callee privileges can be misused or expanded beyond caller permissions**.
3. Write one security objective for certificate issuance and one for cross-tenant prevention.
4. Propose concrete privileges/capabilities by action, resource, tenant, lifetime, and audience for Issuer/workers.
5. Redesign the API → job → Issuer → KMS flow, including state/revision/idempotency.
6. Write three negative tests, one failure test, one concurrency/replay test, one credential-revocation test, and one positive test.
7. Specify at least three metrics for operations and investigation.

### Solution Guidance

| Issue | Caller–Callee Analysis | Mitigation |
| --- | --- | --- |
| `completed=true` from client | Caller can forge business evidence; callee holds signing rights | Check completion against backend source. |
| Unprotected role header | Caller can self-assert high role | Verify token/identity context and proxy origin. |
| Issuer and Notification share identity | Low-privilege callee inherits signing capability | Separate workload identities; only Issuer holds KMS Sign on exact key. |
| Internal sign takes arbitrary payload and key | Callee acts as signing oracle for under-privileged callers | Sign only authoritative snapshots/jobs and server-determined keys. |
| Queue carries `approved=true` | Forged message acts as approval | Authoritative Job Store, state/revision/expiry, worker verification. |
| Wrong-audience token | A gives B credentials not meant for B | Valid token exchange/delegation with narrow audience and scope. |
| Over-broad KMS grants | Issuer holds privileges beyond signing | Grant only `Sign` and minimal rights; exclude `DeleteKey`/policy admin. |
| Fail-open on Completion failure | Dependency error manufactures issuance rights | Deny/defer, telemetry, and bounded retries. |
| Audit lacks initiating actor | Cannot prove who initiated request | Link actor–job–issuer–key/result. |
| Over-broad DB definer procedure | Caller exercises callee's DB owner privileges | Restrict EXECUTE, resource guards, owner grants, and transactions. |

**Issuance objective:** only an authorized request with active completion/approval conditions and verified payload/revision may be signed by Issuer using the purpose-specific key; all public/internal/queue paths must be enforced.

**Cross-tenant objective:** no tenant A actor or workload may issue, view, or alter tenant B certificate state without policy-granted authority, even if knowing object IDs or calling internally.

**Minimum tests:** uncompleted student sends `completed=true`; Notification Worker attempts `Sign`; user A requests tenant B certificate; Completion Service timeout; job canceled/revision changed before signing; revoke Issuer identity then attempt new job; authorized user issued right-scoped certificate. Inspect **KMS Sign count, DB state, output objects, events, and audits**, not merely HTTP status codes.

**Lesson learned:** Certificate Issuer's privileges are high-risk technical capabilities that must stay bound to an authorized request; never let anyone able to reach Issuer become authorized to issue certificates.

## 22. Common Mistakes

**"The callee has permission, so this request must be allowed."** A service's DB/KMS rights do not prove the user or job may request actions on that object. Verify caller/action/resource.

**"The caller is an admin, so all callees should hold admin rights."** Privileges do not automatically flow along the call chain. Grant infrastructure rights separately per function, rather than opening system-wide roles just to serve an authorized user.

**"mTLS proves the caller has sufficient permissions."** mTLS primarily authenticates peers and secures channels; a valid service identity may lack permission for an operation or tenant.

**"Gateway handled login and set headers, so backend needs no checks."** Backend must trust context only from verified sources and still enforce business authorization; internal/worker/direct-origin paths may bypass the Gateway.

**"Putting an `approved` flag in the queue is enough."** Messages are data, not self-made authority. Workers must verify job state, revision, scope, and authorization provenance.

**"Reuse the user token across all services for convenience."** Wrong-audience or over-scoped tokens can be abused. Delegation requires explicit scope, expiration, and recipient.

**"Definer rights keep requests from hitting permission denied."** Executing procedures with owner rights can open escalation routes; constrain `EXECUTE`, inputs, resources, and owner grants.

**"RLS means a compromised service can never cross tenants."** If the service can switch session tenant context or the DB role bypasses policy, that claim fails. Document assumptions and add boundaries when risk requires.

**"Permissions granted at login remain valid forever."** Roles, relationships, states, and policies change. Tokens/caches/jobs need proper freshness and revocation semantics.

**"More proxy services mean better security."** If layers share trust in a forged claim or share one `platform-admin`, there is no independent blast containment. Inspect effective privileges rather than counting diagram boxes.

**"We can log an audit first and check later."** Auditing does not block an unauthorized side effect; guards must run before execution and logs must exclude tokens/secrets.

**"When a callee lacks permission, switch to root/superuser."** This expands the blast radius. Identify the right executor and least privilege through review.

## 23. Design Checklist: "Caller Privilege and Callee Privilege"

- [ ] Identified all initiating actors, immediate callers, callees, and effective principals at side-effect points.
- [ ] Call chain diagram covers public/internal APIs, RPCs, queues/workers, DB, KMS, storage, CI/CD, and admin.
- [ ] Caller authority to request an action is checked independently of callee technical privileges.
- [ ] Business authorization binds to subject, action, resource, tenant, state, context, and revision.
- [ ] Service/workload identity is authenticated via trusted mechanisms, never private IPs or self-asserted headers.
- [ ] A token valid at service A is never assumed to be valid delegation for service B.
- [ ] Where delegation is used, issuer/audience/scope/expiry/resource/revocation and provenance are verified.
- [ ] Propagated privileges never expand beyond purpose without an explicit fresh authorization decision.
- [ ] High-privilege callees like Signer, DB owners, migration runners, and IAM admins expose fine-grained APIs with business guards.
- [ ] Services hold least-privilege DB/KMS/storage grants, separating credentials by function and environment.
- [ ] Internal/admin/batch/legacy endpoints create no bypasses via privileged deputies.
- [ ] Queue messages carry no inherent authority; workers rely on valid job records/capabilities.
- [ ] Jobs, approvals, and side effects bind to exact snapshots/revisions using conditional claims/transactions where needed.
- [ ] Replay, retries, races/TOCTOU, and revoked permissions are analyzed and tested per risk level.
- [ ] Stored procedures/definer rights restrict `EXECUTE` grants, owner privileges, objects, and inputs.
- [ ] KMS Sign is never granted to Notification/Preview Workers or unnecessary operational accounts.
- [ ] When PDP, IdP, KMS, job store, or DB fails, no paths default to `ALLOW` or escalate privileges.
- [ ] Audits link initiating actor, immediate caller, effective workload, action, resource, decision, and result.
- [ ] Positive/negative/failure/concurrency/revocation tests cover all key paths and verify real side effects.
- [ ] Shared credentials, admin privileges, control plane, and confused-deputy paths are reviewed for blast radius.
- [ ] Each policy/role has an owner, observability metrics, revocation/recovery procedures, and periodic post-change reviews.

**Conclusion:** In hierarchical trust, **caller privilege** answers *does the principal have authority to request this action?*, whereas **callee privilege** answers *what capabilities is the executor granted at the target resource?*. The two questions **cannot substitute for each other**. A strong callee must not become a "privileged proxy" for a weak caller; an authorized caller must not auto-elevate a callee. Good security architecture combines identity authentication, action/resource authorization, bounded delegation, least workload privilege, state controls, and side-effect testing to protect trust boundaries at every hop.
