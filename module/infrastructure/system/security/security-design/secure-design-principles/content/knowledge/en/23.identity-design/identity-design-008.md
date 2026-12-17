# Relationship Between Authentication and Authorization

## 1. Why Must Authentication and Authorization Be Designed Together?

In systems with login, users often assume "logged in" means "able to do whatever I want." Yet a successful login only establishes **who the subject is** at a certain assurance level; it never proves the subject is allowed to view all records, alter grades, export personal data, or grant privileges to others.

Two foundational concepts:

- **Authentication (AuthN):** verifying identity or evidence that a caller holds a credential bound to a **principal**. Question: **"Who is calling, and is their identity proof trustworthy?"**
- **Authorization (AuthZ):** deciding which actions an identified principal, in a specific context, **is permitted to perform on which resources**, under what conditions. Question: **"Does that caller have permission to do this to this resource right now?"**

Learning-platform example:

1. Instructor An logs in successfully with a registered account.
2. The system validates the session and creates `VerifiedPrincipal(id=teacher-An)`.
3. An calls `GET /v1/grades/grade-B`, where `grade-B` belongs to a class An is not assigned to.
4. **AuthN succeeded**, yet **AuthZ must deny**. If the API returns data merely because An has `role=teacher`, it suffers from BOLA/IDOR (missing object-level authorization).

**Non-interchangeability rule:** `authenticated == true` never equals `authorized(action, resource) == true`. Conversely, a user being allowed to do something at the business layer does not mean the executing service automatically holds DB/KMS permissions for it.

### 1.1. Place in Security Architecture

This lesson belongs to the **Identity design** chapter of module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. Its goal is applying **least privilege, secure defaults, defense in depth, and fail securely** when designing trust boundaries, shrinking attack surfaces, and evaluating decisions pre-implementation.

### 1.2. Learning Outcomes

After this lesson, learners will be able to:

1. Explain relationships among identity, credentials, sessions, AuthN, AuthZ, and audits.
2. Distinguish **user identity**, **workload identity**, **initiating actor**, **effective principal**, and delegation/on-behalf-of.
3. Determine where flows require authentication versus action/resource/tenant/state authorization.
4. Distinguish OAuth 2.0, OpenID Connect (OIDC), access tokens, ID tokens, session cookies, and mTLS by proper role.
5. Build authorization policies using RBAC, ABAC, ReBAC, and combinations thereof.
6. Detect broken access control, BOLA/IDOR, confused deputies, stale permissions, missing mediation, and fail-open paths.
7. Design positive, negative, concurrency, revocation, and failure tests grounded in **actual side effects**.

## 2. Terms Not to Conflate

| Term | Meaning | Distinguish From |
|---|---|---|
| **Principal / subject** | User, service, device, job, or entity recognized by the system | Self-declared ID string from client |
| **Credential** | Evidence proving identity, e.g., password + factor, key, token, client cert | Permission policy on resources |
| **Identity provider (IdP)** | Service issuing or verifying identity assertions per defined mechanism | PDP making business permission decisions |
| **Authentication (AuthN)** | Verifying the caller and trustworthiness of their evidence | Permissions per action/resource |
| **Authorization (AuthZ)** | `ALLOW`/`DENY` decision based on subject, action, resource, environment/context | Knowing only that the user logged in |
| **Entitlement/permission** | Right or attribute participating in decisions | Single request's runtime decision |
| **Role** | Group of rights/attributes in an RBAC system | Access to every record or every tenant |
| **Resource** | Protected object, e.g., class, gradebook, certificate, export job | Unvalidated raw object ID |
| **Scope** | Bounded actions or objects in a specific token/delegation contract | Entire business policy of a resource server |
| **Policy** | Rules evaluating subject/action/resource/context | Caller-issued credential |
| **PEP** | Policy Enforcement Point — enforces decisions | UI hiding a button |
| **PDP** | Policy Decision Point — computes permission decisions | Middleware checking only a role and returning a generic boolean |
| **Delegation** | Granting bounded authority to an intermediary acting on behalf of another | Forwarding arbitrary tokens to arbitrary services |
| **Revocation** | Invalidating authentication capability or permissions per designed mechanism and SLA | Assuming logging out on one device immediately kills all copies |
| **Audit** | Trail of who requested, under what authority, what happened, and outcome | Mechanism blocking access prior to side effects |

### 2.1. "Having an Account" Does Not Mean Currently Authenticated

A `users` row in the database proves an identity exists, not that the current request comes from its owner. Conversely, a workload presenting a valid certificate is authenticated yet **is not an end user**.

### 2.2. "Holding a Role" Does Not Mean Permitted

An instructor holding `role=teacher` remains constrained by tenant, assigned classes, grading windows, grade status, and allowed fields. A role is a **policy input**, not a universal license.

## 3. Logical Relationship: AuthN Supplies Identity, AuthZ Decides Permission

```mermaid
flowchart TD
    REQ["Request from caller"]
    AUTHN{"Authenticate caller?"}
    IDENT["Verified principal + assurance"]
    RES["Load authoritative resource/context"]
    AUTHZ{"Authorize action on resource?"}
    EXEC["Guarded execution + least-privilege workload"]
    DENY["Deny / no unauthorized side effect"]
    OUT["Scoped response / committed outcome"]

    REQ --> AUTHN
    AUTHN -->|"Missing / invalid"| DENY
    AUTHN -->|"Valid evidence"| IDENT
    IDENT --> RES --> AUTHZ
    AUTHZ -->|"Explicit ALLOW"| EXEC --> OUT
    AUTHZ -->|"DENY / ERROR"| DENY
```

In typical user request flows, identity authentication is usually a **prerequisite** to applying user-based permission policies. Still, **not every resource requires a logged-in user**: a public catalog page may allow an anonymous principal to read; a scheduler-triggered job may authorize via service identity without a user session.

Thus, the accurate rule is:

> Every protected action needs a **principal and authority source suited to that action**; if policy requires verified identity, authenticate before use, and AuthZ must inspect full subject/action/resource/context.

### 3.1. Counter-Intuitive Cases

| Scenario | AuthN | AuthZ | Outcome |
|---|---|---|---|
| User enters valid password yet tries viewing another's grades | Succeeds | Denies | Zero data returned. |
| Anonymous visitor reads public catalog | No user login; anonymous context | Permits public catalog read | Returns strictly public data. |
| Workload with valid mTLS requests out-of-task KMS Sign | Workload AuthN succeeds | Denies at service/key policy | No signature produced. |
| Admin authorized to approve business step, yet worker lacks DB write grant | Admin AuthN/AuthZ may pass | Execution authority missing | Never auto-elevate worker. |
| Validly signed token with audience for another service | **Fails token AuthN criteria for this API** | Not evaluated under wrong-purpose token | Rejected. |
| Valid instructor edits right class grade after grading closes | Succeeds | Denies due to state | Record unchanged. |

### 3.2. AuthN, AuthZ, and Audit Are Three Responsibilities

AuthN establishes the principal, AuthZ determines permissions, and auditing provides accountability evidence. Never **log audits instead of checking permissions**, or **check a role and infer identity** from self-declared strings.

## 4. Permission Decision Model: Subject, Action, Resource, Context

An explicit AuthZ decision can be modeled as:

```text
authorize(
  subject = verified_principal,
  action = "grades:edit-draft",
  resource = authoritative_grade,
  context = {
    active_tenant,
    assignment,
    grade_status,
    policy_version,
    relevant_security_conditions
  }
)
  -> ALLOW | DENY | ERROR
```

**Only an explicit, properly scoped, current `ALLOW` unlocks the protected operation.** An `ERROR` from failing to load class assignments or policy timeouts is never `ALLOW`.

### 4.1. AuthZ Means More Than Checking One Role

Example security objective:

> A user may edit a draft grade only if assigned as instructor for **that exact class**, in the matching tenant, with `status=OPEN`, targeting the current revision.

Real policies combine **subject (instructor), relationship (assignment), resource (grade), action (edit), tenant, state, and time**.

### 4.2. Resource Permissions Can Change Over Time

A user is assigned a class today and reassigned tomorrow. A record locks upon approval. A tenant changes ownership. A past `ALLOW` **does not stay valid forever**. Design must specify freshness, policy versions, cache TTLs, and revocation semantics.

## 5. Authenticating Whom? User, Service, Job, and Device

Across a call chain, the "caller" shifts constantly. Distinguish:

- **Immediate caller:** direct caller of an API, e.g., `grade-api-prod` calling `enrollment-prod`.
- **Initiating actor:** human or system triggering the work, e.g., `teacher-17`.
- **Effective principal:** credential actually seen by the database, KMS, or storage, e.g., DB role `report-reader-prod`.
- **Delegated principal/context:** proof allowing an intermediary to act for an actor within bounded scope.

```mermaid
flowchart LR
    U["Teacher U / user identity"]
    A["Grade API / workload A"]
    B["Enrollment / workload B"]
    J[("Authorized export job")]
    W["Export Worker / workload W"]
    D[("Grade DB / DB role W")]

    U -->|"User session + grade:export request"| A
    A -->|"mTLS workload A + scoped request"| B
    A -->|"Approved job with initiating actor"| J
    J --> W
    W -->|"Scoped read under DB role"| D
```

An mTLS connection proves service A on hop A→B; **it never proves** every teacher using A may access every class B knows. B must enforce service authorization and verify delegated user authority where required.

### 5.1. One Identity Field Is Insufficient for Audits

If audits log only "system exported report," you cannot tell who requested it or which workload executed it. A proper trail typically captures `initiating_actor`, `immediate_caller`, `effective_workload`, `action`, `resource`, `decision`, `outcome`, and correlation/job IDs within allowed data limits.

### 5.2. Schedulers Never Need to Spoof Admin Users

A scheduled report can run under a **dedicated service principal** granted rights over pre-approved datasets and schedules. Never fake `user_id=admin` to bypass permission checks; instead, model service-initiated workflows explicitly with clear scope and audits.

## 6. Authentication: Evidence Sources and Assurance Levels

Authentication uses varied mechanisms: passwords, MFA, passkeys, server sessions, bearer tokens, client certs, workload identities, or protocol-signed challenges. Each carries its own threat model.

| Mechanism | Primary Evidence | Risks to Consider |
|---|---|---|
| Password | Secret known by claimant | Phishing, credential stuffing, reuse, weak storage |
| MFA | Combined factors per policy | Phishing/relay on non-phishing-resistant factors, recovery bypass |
| Passkey/FIDO2/WebAuthn | Key proof-of-possession bound to RP/origin | Device/account recovery, enrollment, device lifecycle |
| Session cookie | Server-issued bearer session identifier | Theft, fixation, CSRF, cookie scope, revocation |
| OAuth access token | Credential representing access per issuer/audience/scope | Token theft, audience confusion, stale claims, overbroad scope |
| OIDC ID token | Authentication assertion for client/RP per OIDC | Misuse as bearer access token on resource APIs |
| mTLS client certificate | Connecting peer proves private-key possession | Issuance/CA trust, key exposure, shared workload identities |
| Signed service request | Cryptographic proof over canonicalized fields | Replay, key lifecycle, signature coverage, clock skew |

**No single mechanism replaces object-level authorization.** WebAuthn yields strong authentication, yet never lets a student edit grades merely because they logged in with a passkey.

### 6.1. Authentication Assurance Can Feed AuthZ

High-risk operations such as granting admin roles may require recent login or phishing-resistant MFA. AuthZ then evaluates **both entitlements and required authentication assurance**. This does not blur the boundary: MFA proves stronger authentication, while permissions still govern what may be done.

### 6.2. Recovery Is Part of Identity Design

Password resets, lost MFA devices, email changes, and account recovery can undermine all of AuthN if a weak channel allows identity takeover. They also affect AuthZ when high-role accounts are involved; review recovery workflows, audits, and privilege guards.

## 7. Sessions and Cookies: Authenticating Requests Does Not Grant Unlimited Rights

In web apps, after login, the server creates a session and sets a cookie holding an **opaque session identifier** (or uses tokens). Browsers attach cookies according to browser rules.

### 7.1. Controls Needed for Valid Sessions

- Sessions created by trusted backend/identity authority, never from a body `user_id`.
- High-entropy session IDs protected in storage and transit.
- Mitigate **session fixation** and rotate/renew at login and privilege elevation.
- Cookies carry `Secure`, `HttpOnly`, `SameSite`, `Path`, `Domain`, and lifetimes fitting the use case.
- Server enforces idle/absolute timeouts, logout/revocation semantics, and suspected compromise response.
- Every protected request still checks **current permissions**, never just `session.valid`.

```http
Set-Cookie: __Host-session=<opaque-example>; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
```

This is an **illustrative example**. With `__Host-` prefix cookies, omit `Domain` and set `Path=/` plus `Secure` per browser rules. `SameSite` must match workflow needs and does not replace all CSRF defenses.

### 7.2. Session State and Permission State Stay Separate

A session may remain valid after a user is removed from a class or stripped of a role. Storing `is_admin=true` inside the session indefinitely lets revoked permissions linger. Design **entitlement refreshes/rechecks**, versions, or session invalidation aligned with risk.

### 7.3. Logout Cannot Erase Already-Copied Data

Revoking a session stops further use of that session credential, yet cannot "revoke" already-downloaded files, client caches, or previously shared exports. **Authorization guards subsequent accesses and side effects**, paired with data minimization and retention to contain exposure.

## 8. OAuth 2.0, OIDC, Access Tokens, and ID Tokens: Distinct Purposes

These terms are often conflated into "OAuth login," causing APIs to validate the wrong token type.

### 8.1. Distinct Roles

- **OAuth 2.0:** authorization framework letting clients obtain access tokens to reach protected resources under grants and policy; OAuth 2.0 itself **is not a full user authentication protocol**.
- **OpenID Connect (OIDC):** identity layer atop OAuth 2.0 supporting end-user authentication and claims via defined flows/artifacts.
- **Access token:** credential intended for **resource servers/APIs**, carrying or referencing claims for access checks against issuer, audience, and policy.
- **ID token:** OIDC token intended for the **client/relying party** to verify end-user authentication under OIDC; **not by default a bearer API access token**.
- **Refresh token:** credential allowing authorized clients to mint fresh access tokens per policy; protect with rotation/revocation.

### 8.2. Three Frequent Confusions

| Confusion | Why It Fails | Correct Approach |
|---|---|---|
| "The ID token has a user ID, so the API should accept it." | ID token audience/purpose is the client/RP, not API authorization | Resource servers accept only tokens matching API contract and audience. |
| "The access token has a valid signature, so the user gets all endpoints." | Signature does not prove matching scope/action/resource or validity | Verify issuer, audience, expiry, scope, and resource policy. |
| "Scope `read` means reading all records." | Scope typically describes action class; record boundaries come elsewhere | Combine action scope with tenant, owner, relationship, and state. |

### 8.3. Authorization Code With PKCE

In suitable browser/mobile architectures, OIDC/OAuth Authorization Code flow with PKCE mitigates authorization code interception. Protect `state`, `nonce` where OIDC applies, `redirect_uri`, token storage, and session binding per standards. **PKCE never replaces resource authorization** when APIs fetch records.

### 8.4. Never Forward Tokens to the Wrong Audience

If an access token was minted for `grade-api`, that service must not forward it verbatim to `certificate-issuer` expecting acceptance. When acting for a user downstream, use platform-supported **delegation/token exchange/on-behalf-of** bounded in audience, scope, lifetime, and resource.

## 9. Access Token Validation: Is the Authentication Context Trustworthy?

Resource servers may validate JWT access tokens locally per policy, or introspect opaque tokens with the authorization server. **Never guess token types or trust claims simply because base64 decodes to JSON.**

### 9.1. Contract Checklist for JWT Access Tokens

1. Accept only configured token types and **issuers**.
2. Verify cryptographic signatures using allowlisted algorithms and keys—never trust attacker-chosen algorithms or key pointers.
3. Verify **audience** targets the receiving API; reject tokens minted for other clients/services.
4. Check `exp`, `nbf`, and time rules with bounded clock skew.
5. Check scopes/permissions match the requested action; avoid treating arbitrary claims as business authority.
6. Where applicable, verify `azp`/client ID, token type, subject, proof-of-possession/confirmation, and profile constraints.
7. Maintain key rotation, trusted metadata/JWKS handling, and revocation/freshness strategies.
8. Distinguish **invalid tokens** from **valid identities lacking permission for the action**.

### 9.2. Anti-Confusion Pseudocode Example

```python
# Illustrative pseudocode: not a complete JWT validator.
def authenticate_api_request(request):
    token = extract_one_bearer_token(request)  # reject ambiguity
    claims = jwt_verifier.verify(
        token,
        allowed_issuers=APPROVED_ISSUERS,
        expected_audience="grade-api",
        allowed_algorithms=APPROVED_ALGORITHMS,
    )
    return verified_identity_from_claims(claims)

def get_grade(request, grade_id):
    actor = authenticate_api_request(request)
    grade = grade_store.find_authoritative(grade_id)

    if policy.evaluate(
        subject=actor,
        action="grades:read",
        resource=grade,
        context=current_access_context(actor, grade)
    ) != "ALLOW":
        raise Forbidden()

    return grade_view.authorized_fields(actor, grade)
```

Never write custom production cryptography or JWT parsers from this snippet. Use actively maintained libraries configured with profile validation, and test wrong issuer/audience/signature/claims.

### 9.3. Differences Between JWTs and Opaque Tokens

JWTs allow local verification in some architectures, lowering runtime IdP dependency while making **revocation and claim freshness** harder. Opaque tokens support centralized introspection/policy when configured, trading off extra network dependency/latency and requiring cache, outage, and lifetime semantics. No single choice fits every risk profile.

## 10. Authorization Policies: RBAC, ABAC, ReBAC, and Business Conditions

A solid authorization model defines **entitlement provenance**, **resource binding**, and **time/state conditions**—not merely picking an acronym.

### 10.1. Role-Based Access Control (RBAC)

RBAC maps users to roles and roles to permissions. Example:

```text
Role: teacher
  candidate permissions: grades:read, grades:edit-draft
Role: reviewer
  candidate permission: grades:approve
Role: learner
  candidate permission: grades:read-own
```

RBAC simplifies managing common job functions, yet **role `teacher` does not identify which class**. Checking `role=teacher` followed by `UPDATE grades WHERE id=?` still leaves BOLA wide open.

### 10.2. Attribute-Based Access Control (ABAC)

ABAC evaluates attributes of subject, resource, action, and environment—such as tenant, data classification, `OPEN` status, authentication strength, or time. Attributes must come from **trusted, fresh sources**, never self-declared JSON.

### 10.3. Relationship-Based Access Control (ReBAC)

ReBAC captures relationships like `teacher_of(class-L)`, `owner_of(document-X)`, `member_of(tenant-A)`, or `reviewer_for(batch-7)`. It suits hierarchical or collaborative data well, requiring careful handling of **revoked relationships, inheritance, and graph consistency**.

### 10.4. Combining Models

```text
ALLOW grades:edit-draft only if:
  actor_authenticated
  AND role includes "teacher"
  AND active_membership(actor, grade.tenant_id)
  AND assigned_to_class(actor, grade.class_id)
  AND grade.status == "OPEN"
  AND grade.version == request.expected_version
  AND session_assurance_meets_policy_if_needed
```

Each term has its own authoritative source and constraint. **Never reuse an `ALLOW` for `grades:read` to permit `grades:edit-draft`.**

## 11. PEP, PDP, PIP, and PAP: Who Decides, Who Enforces?

A system may structure components as:

- **PEP (Policy Enforcement Point):** blocks or permits operations per decision; placed at APIs, domain commands, gateways, DB boundaries, or workloads.
- **PDP (Policy Decision Point):** evaluates policy and returns `ALLOW`/`DENY`/`ERROR`.
- **PIP (Policy Information Point):** supplies trusted attributes/relationships needed by the PDP, e.g., tenant memberships, assignments, owners, state.
- **PAP (Policy Administration Point):** defines, reviews, updates, and governs policy lifecycles.

```mermaid
sequenceDiagram
    participant U as Teacher
    participant API as API / PEP
    participant ID as AuthN authority
    participant R as Resource / PIP
    participant PDP as Policy decision
    participant DB as Grade DB

    U->>API: edit grade(grade_id, score, revision)
    API->>ID: Verify session/token
    ID-->>API: Verified principal or invalid
    API->>R: Load grade + assignment/tenant/state
    R-->>API: Authoritative facts
    API->>PDP: subject, action, resource, context
    PDP-->>API: ALLOW / DENY / ERROR
    alt Explicit ALLOW
        API->>DB: Conditional write with state/version
        DB-->>API: Commit or conflict
    else DENY / ERROR
        API-->>U: No authorized side effect
    end
```

### 11.1. Having Middleware Does Not Mean Complete Mediation

Middleware may authenticate tokens and check coarse roles, yet **GraphQL resolvers, workers, admin scripts, and export endpoints** might touch the same database without traversing that middleware. Enumerate **every entry path to side effects**, enforce equivalent checks, and prove with negative tests.

### 11.2. Policies Should Not Return Just an Ambiguous `boolean`

A `false` return could mean policy `DENY`, IdP unavailable, or resource not found. For sensitive actions, **evaluation errors never turn into `ALLOW`**. Use explicit result/error types for auditing and triage without leaking resource details to callers.

### 11.3. Policy Administration Also Requires AuthZ

Viewing grades does not confer permission to edit class assignments or role grants. PAP/IAM/policy config is a **highly privileged control plane** requiring least privilege, reviews, separation of duties where applicable, and auditing.

## 12. Trust Boundaries Between Public APIs, Gateways, and Backends

A gateway may authenticate users and forward identity context to backends. Still, **`X-User-ID` is never inherently trustworthy** if callers can inject identical headers.

### 12.1. Anti-Pattern

```python
# VULNERABLE pseudocode.
def publish_grade(request):
    user = request.headers["X-User-ID"]
    tenant = request.headers["X-Tenant-ID"]
    if request.headers.get("X-Role") == "teacher":
        db.publish_all(tenant=tenant)
```

Here identity, tenant, and role are all caller-controlled. The API also skips resource, state, and approval checks.

### 12.2. Safer Design

1. Gateway authenticates users per policy and **strips/overwrites reserved identity headers** from clients.
2. Backend authenticates the gateway connection/identity or independently verifies context; block direct-origin paths that can spoof headers.
3. Construct `VerifiedPrincipal` from trusted sources—never deserialize raw headers/bodies into a principal.
4. Backend still enforces **action/resource/tenant AuthZ** using authoritative records.
5. Backend service accounts and DB roles hold only required technical privileges.
6. Audit admin, gRPC, queue, batch, legacy, and fallback paths for bypasses.

### 12.3. TLS/mTLS Does Not Replace Resource Policies

mTLS authenticates peer workloads over connections; a valid cert for `grade-api-prod` does not prove `teacher-17` can view `grade-42`. TLS may also terminate at proxies; downstream hops require their own trust boundaries.

## 13. Tenant Boundaries and BOLA/IDOR

**Broken Object Level Authorization (BOLA)** occurs when an API operates on an object ID supplied by a caller without verifying the caller is permitted to access **that specific object**. IDOR commonly describes many direct unauthorized object accesses.

### 13.1. Example: Valid Login, Reading Someone Else's Data

```python
# VULNERABLE: AuthN exists, object AuthZ is missing.
def get_grade(request, grade_id):
    actor = verify_user_token(request)
    return grade_repository.find_by_id(grade_id)
```

An authenticated learner can probe another person's `grade_id`. Holding a valid credential only identifies the actor; it grants zero rights on arbitrary records.

### 13.2. Properly Scoped Guard

```python
# Pseudocode: tenant comes from authoritative membership.
def get_grade(request, grade_id):
    actor = verify_user_token(request)
    tenant = memberships.verify_active_tenant(actor)
    grade = grade_repository.find_scoped(grade_id, tenant.id)
    if grade is None:
        raise NotFound()

    if policy.decide(actor, "grades:read", grade) != "ALLOW":
        raise Forbidden()

    return serialize_authorized_grade_fields(actor, grade)
```

**Same tenant is not enough**: users may only be allowed to view their own grades or assigned classes. `grade_id` and `tenant_id` are identifiers, **not bearer capabilities**.

### 13.3. Field-Level Authorization

Permission to view `grade_summary` does not imply permission to read `teacher_private_notes`, phone numbers, or special records. Return use-case-specific response DTOs; avoid serializing raw DB entities that accidentally expose new fields added during schema changes.

### 13.4. Caching Is Another AuthZ Path

A response cached for user A must never be served to user B solely because URLs match. For sensitive data, consider `Cache-Control: no-store`; when caching, scope keys to permissions and handle invalidation/revocation.

## 14. Privileged Callees and Confused Deputies: Services Stronger Than Callers

A `Certificate Issuer` holds KMS Sign access; a `Grade API` holds a multi-tenant DB role. If they execute requests from low-privilege callers **without checking the caller's authority over the target**, they become *confused deputies*.

### 14.1. Two Separate Questions

1. **Caller authorization:** does the user/service/job have authority to request `certificate:issue` for `student-27`?
2. **Callee execution authority:** does `certificate-issuer-prod` hold KMS Sign permission on the key assigned to this certificate/tenant?

Both must pass business conditions; **holding KMS Sign does not replace certificate issuance authorization**, and **business admin rights do not grant KMS Sign to Notification Worker**.

### 14.2. Anti-Pattern

```python
# VULNERABLE pseudocode.
def internal_issue(request):
    if request.headers["X-Internal"] == "true":
        return kms.sign(
            key_id=request.json()["key_id"],
            data=request.json()["payload"]
        )
```

The caller picks any key and payload. Even mTLS or a private network only verifies transport peers, not permission to sign that content.

### 14.3. Narrow Privileged API

```text
execute_approved_certificate_job(job_id)

Identity:
  verified certificate-issuer workload
Authority:
  job record from trusted store
Policy:
  authorized action, student/course/tenant,
  completion, approval, revision, expiry
Execution:
  server-selected key, least-privilege KMS grants
Failure:
  no unauthorized signature
Audit:
  initiating actor + job + executor + result
```

Use **narrow interfaces and dedicated roles** so callers cannot abuse a callee's privileges.

## 15. Delegation and On-Behalf-Of Between Services

Services often call other services **on behalf of** users. Explicitly specify whether the service uses:

- **Service-to-service authority:** workload authorized to invoke specific scoped operations itself.
- **On-behalf-of (OBO) delegation:** authority allowing service B to act for user U within tight limits.
- **Approved job/capability:** work authorized at creation time, bound to action/resource/expiry/revision.
- **System/scheduler authority:** service-initiated task under policy with no specific end user.

### 15.1. Do Not Forward Wrong-Audience Access Tokens

```text
Teacher U → Grade API A → Report Service B

Bad:
  B accepts any access token that A forwards,
  even if aud is only A.

Safer:
  B authenticates A workload,
  verifies B-specific delegated authorization or approved job,
  and checks action/resource/tenant under B policy.
```

A token minted for API A never becomes valid for B's audience. Platform-supported token exchange/OBO can mint a proper token, or B can validate a trusted job/capability under policy.

### 15.2. Delegated Rights Should Be Narrowed

A capability might allow only `grades:export` on class L in tenant A, within a window, strictly for Report Worker, bound to job/revision. It must never expand into `grades:delete-any` or `iam:grant-admin`.

### 15.3. Successful Service AuthN Is Insufficient

B receives valid mTLS identity `grade-api-prod`, yet still needs to know **which operation, which resource, which user/job authority, and whether it is allowed**. Pair mesh-level workload policies with in-service business PEPs.

## 16. Asynchronous Jobs: Who Holds Permission After the User Leaves?

An API creates a job at 09:00, a worker runs at 10:00, and the instructor was removed from the class at 09:30. An AuthZ decision at creation time **does not stay valid across all workflows**.

```mermaid
sequenceDiagram
    participant U as Teacher / initiating actor
    participant A as Grade API
    participant J as Authorized Job Store
    participant Q as Queue
    participant W as Export Worker
    participant P as AuthZ Policy
    participant D as Grade DB

    U->>A: Request export class L
    A->>P: Verify actor and scope
    P-->>A: ALLOW
    A->>J: Create scoped/expiring job
    A->>Q: job_id
    Q->>W: job_id
    W->>J: Load current job/revision/state
    W->>P: Check workload + job authority as required
    P-->>W: ALLOW / DENY / ERROR
    alt Valid job + policy
        W->>D: Scoped read / guarded output
    else Invalid / revoked / error
        W->>W: No unauthorized side effect
    end
```

### 16.1. Two Valid Models Depending on Requirements

- **Reauthorize on execution:** recheck actor/workload permissions and current state before the worker executes.
- **Bounded approved snapshot:** an issued approval may permit completion against an immutable snapshot within a defined window even if initiator rights later change, **when policy explicitly documents those semantics**.

Never assume "every job runs forever once queued." Enforce expiries, cancellation/revocation, immutable scopes, idempotency, and audits.

### 16.2. Queue Headers Are Not Authority

Messages containing `approved=true`, `user_id=admin`, and `tenant_id=A` **are just data** unless provenance and scope are cryptographically/architecturally verified. Workers should generally load job records from an authoritative store by `job_id` rather than deserializing raw messages into an `AuthorizedCommand`.

### 16.3. Consumer Workloads Hold Different Permissions Than Users

The DB sees DB role `report-reader-prod`, not user U directly. Workers must constrain queries/exports to **job scope**, while DB grants/RLS/ACLs add defense-in-depth where appropriate.

## 17. Step-Up Authentication: Increasing Assurance, Not Expanding Permissions

Certain actions carry higher risk: editing admin roles, viewing sensitive student records, deleting backups, altering KMS policies, or transferring funds. They may demand **stronger MFA or fresh re-authentication near execution time**.

### 17.1. Policy Example

```text
ALLOW iam:grant-tenant-admin only if:
  actor_authenticated
  AND actor_has_tenant_admin_grant_permission
  AND target_tenant_in_scope
  AND change_approved_if_required
  AND recent_phishing_resistant_authentication_if_required
  AND operation_within_policy_window
```

**Authentication assurance** is merely **one condition of AuthZ**. Passing MFA does not grant an admin role. Conversely, an admin holding a weak session may be prompted for step-up prior to acting.

### 17.2. Never Trust Client-Sent `mfa=true`

Servers/RPs must verify authentication-strength/timestamp indicators from an authoritative source. Claims like `amr` or `acr` must be interpreted per issuer/profile policy—never assume identical string meanings across IdPs.

### 17.3. Match Assurance to Risk

Do not demand MFA re-verification to read a public catalog. Select high-risk actions, step-up TTLs, session transitions, and UX thoughtfully. Audit fallback/recovery paths so a weak link cannot bypass step-up.

## 18. Permissions Can Expire: Caches, Tokens, Roles, and Revocation

AuthN and AuthZ have **distinct lifecycles**:

- Passwords/credentials can rotate or leak.
- Sessions can expire, log out, be revoked, or locked.
- Access tokens have lifetimes and audiences; self-contained tokens do not query the IdP every call.
- Roles, assignments, tenant memberships, and resource states can change **before tokens expire**.
- Jobs, signed URLs, and cached decisions can outlive underlying permission changes.

### 18.1. Decision Caches Must Key on Full Scope

```text
AuthZ cache key:
  verified principal
  + action
  + authoritative resource
  + tenant
  + relevant policy/resource version and context

Cache value:
  ALLOW/DENY
  + evaluated_at
  + bounded absolute_expiry
  + relevant revocation information
```

Never reuse `ALLOW` across different actions, resources, or tenants. Never indefinitely extend an `ALLOW` TTL merely because cache entries keep getting read.

### 18.2. Revocation Lag Must Be Explicitly Bounded

With self-contained tokens lacking live lookups, revoked rights/credentials may remain usable for a configured window. Choose **max token lifetime, session invalidation, policy versions, introspection, denylists, or revalidation** matching risk. Never promise "instant logout/role revocation" unless the architecture actually enforces it.

### 18.3. Stale Replicas and Relationship Data

If a PDP reads assignments from a lagging read replica, a stripped user may continue getting `ALLOW`. Where strict revocation matters, align read sources, quorums, versions, or freshness guarantees with security objectives rather than assuming short TTLs fix consistency.

### 18.4. Valid Identities Can Still Be Policy-Blocked

Accounts may be suspended, under review, device-restricted, or locked during incident response. Depending on architecture, these rules live in authentication/session policies or authorization constraints; express them **accurately at enforcement points**.

## 19. TOCTOU: Checking Permissions Before Writing Does Not Guarantee Invariants

**Time of Check to Time of Use (TOCTOU)** happens when permissions/state are checked at T1 yet the side effect executes at T2 after conditions changed.

Example:

1. Teacher is permitted to edit grades while `status=OPEN`.
2. Approval service closes the grading window and updates state.
3. Teacher's request already past the PEP writes anyway using a stale snapshot.

### 19.1. Conditional Writes

```sql
-- SQL pseudocode: tenant and permissions already verified per policy.
UPDATE learning.grades
SET score = :new_score,
    version = version + 1
WHERE id = :grade_id
  AND tenant_id = :verified_tenant_id
  AND status = 'OPEN'
  AND version = :expected_version;
```

Always check **affected row counts** and transaction commits. If zero rows update, return `CONFLICT` or reject appropriately—never report success.

### 19.2. Limitations to Keep in Mind

`WHERE status='OPEN'` does not check instructor class assignments if relationships live in another service. Local transactions cannot lock permission state inside external IdPs/PDPs. When needed, combine policy versions, authoritative transactions, snapshot bindings, conditional claims, or consistency controls.

### 19.3. Side Effects Outside the Transaction

DB commits and KMS Sign, file uploads, emails, or broker publishes **do not automatically share one ACID transaction**. Use state machines, transactional outboxes, idempotency, retries/reconciliation, and audits. An API returning `403` after publishing a job beforehand still violates invariants.

## 20. Databases, RLS, and Effective Permissions

Apps typically connect to databases using a **workload DB role**, not individual student DB roles. Thus the DB sees `grade-api-prod` able to read many rows while each caller should see only a subset.

### 20.1. Additional Defense Layers

- AuthN verifies users/sessions or workloads at the API.
- AuthZ checks subject/action/resource/tenant/relationships.
- Database roles grant `SELECT`/`UPDATE` only on needed schemas/operations.
- Parameterized queries block SQL syntax injection; **they do not replace object AuthZ**.
- Row-Level Security (RLS), views, and scoped queries bound tenant access when configured properly.
- Conditional writes and constraints protect invariants at commit.
- Audits record who requested and which workload executed.

### 20.2. RLS Must Account for Tenant Context Provenance

A DB policy may inspect a session variable set by the app per tenant. If the app connects with a DB role allowed to set any tenant arbitrarily, RLS relying solely on that variable reduces coding mistakes in normal paths **yet may not resist full service compromise**. Audit `BYPASSRLS`, table owners, `SECURITY DEFINER` procedures, connection-pool resets, and admin/migration paths.

### 20.3. Do Not Perform Privilege Changes With Root Accounts

Never promote `grade-api-prod` to DB superuser just because a report needs a new query. For privileged admin tasks, use dedicated executors with approvals, narrow roles, and audits instead of sharing root credentials across all requests.

## 21. HTTP Semantics: 401, 403, and 404 Mean Different Things

APIs should communicate errors clearly to callers without leaking information about out-of-scope resources.

| Scenario | Typically Appropriate Response | Notes |
|---|---|---|
| Missing or invalid credential on protected API | `401 Unauthorized` | May require matching `WWW-Authenticate` per HTTP; historical name "Unauthorized" does not mean AuthZ |
| Authenticated principal lacking permission | `403 Forbidden` | Avoid hinting at sensitive missing permissions or internal policies |
| Object missing, or policy hides existence | `404 Not Found` | Useful to avoid disclosing out-of-scope resources; apply consistently |
| Valid request yet state/revision no longer fits | `409 Conflict` | Avoid leaking details of unreadable resources |
| AuthN/AuthZ dependency error | `503` or contract-defined safe error | Never turn `ERROR` into `ALLOW` |
| Public catalog requiring no user login | `200` for public data | Still enforce appropriate data scoping and rate/abuse controls |

**Important:** HTTP codes only report outcomes. `403` never proves no DB write or queue event ran beforehand. Design and tests must check actual side effects.

### 21.1. Separate Missing Authentication from Missing Authorization

If every failure returns `401`, clients loop trying to re-login even when the user simply lacks permission. If every failure returns `403`, clients do not know their token expired. Map consistently without leaking policy internals.

### 21.2. Never Expose Sensitive Data in Error Responses

Avoid returning raw JWTs, SQL queries, other tenants' record owners, emails, secrets, or stack traces. Internal logs/audits can store reason codes under proper ACLs without dumping full policy decision traces to untrusted callers.

## 22. Browser Security: CORS and CSRF Are Not AuthN/AuthZ

Cookie-based web apps may need CSRF defenses; browser-called REST APIs may need CORS. Both complement authentication/authorization without replacing them.

### 22.1. CORS

CORS is a browser-enforced mechanism controlling whether JavaScript from an origin may read cross-origin responses. It **does not prove who the caller is**. Non-browser clients send requests freely regardless of browser CORS policies.

Never use `Access-Control-Allow-Origin: *` as a substitute for "API authorization." Configure CORS allowlists and credentials per use case while enforcing AuthN/AuthZ in the backend on every protected action.

### 22.2. CSRF

CSRF addresses browsers automatically attaching credentials like cookies in cross-site requests. Mitigate with CSRF tokens, appropriate `SameSite`, policy-backed `Origin`/`Referer` checks, and side-effect-free `GET` handlers. **Passing a CSRF check never proves the user is authorized to modify that record.**

### 22.3. UI Hiding

Hiding an "Approve" button when a user lacks a role helps UX, yet clients can call APIs directly. **Server-side PEPs are mandatory** for all protected operations, including GraphQL, mobile clients, internal APIs, and batch jobs.

## 23. Fail Securely: Missing Identity or Permission Evidence Must Never Become ALLOW

Architectures face IdP outages, policy engine timeouts, unreadable tenant relations, clock skew, revoked credentials, or corrupted caches. Failures must yield **safe, operable outcomes**.

| Failure | Protective Behavior | Anti-pattern |
|---|---|---|
| Missing token or wrong issuer/audience | Reject protected request | Decode JWT and trust `sub`/role |
| Invalid or expired session | Do not recover identity from headers | Trust `X-User-ID` as credential |
| Logged-in user lacks role/relationship | `DENY` action/resource | `isAuthenticated` → `ALLOW` all objects |
| Policy store timeout | Grant no new `ALLOW` for sensitive actions | `allow_on_error=true` |
| Unreadable tenant/resource | Never substitute self-declared `tenant_id` | Cross-tenant fallback |
| Worker cannot find approved job | Do not execute | Trust queue `approved=true` |
| DB/KMS denies execution | Never elevate workload to admin | Use `db_superuser` or fallback signing key |
| Stale approval/state/revision | Conflict / revalidate | Publish/edit using stale snapshot |
| Unscoped AuthZ cache | Never reuse `ALLOW` from another principal | Cache by role only |
| Audit/outbox unavailable | Follow defined durability/guarantee contract | Report committed and audited without proof |

### 23.1. No Need to Halt the Entire System Unconditionally

A **public catalog** can keep serving while a private-grade PDP degrades. The goal is **protected operations never failing open**, not crashing unrelated features on a single dependency failure.

### 23.2. Conditional Cached Decisions

Some architectures allow short-lived, properly scoped cached `ALLOW` decisions during brief PDP outages when approved under risk/revocation policy. Never infer from a timeout that "internal calls are allowed," and never extend `ALLOW` indefinitely.

## 24. Case Study: Multi-Tenant Grade Service and Certificate Issuer

### 24.1. Context

A platform serves Schools A and B with:

- **Teacher Portal:** OIDC/web session login.
- **API Gateway:** validates sessions/tokens and routes.
- **Grade API:** reads/edits/publishes grades using a DB role.
- **Enrollment Service:** stores instructor, class, and tenant relationships.
- **Policy Service:** evaluates action/resource/state.
- **Export Worker:** runs async reports by job.
- **Certificate Issuer:** invokes KMS Sign to sign approved certificates.
- **Message Broker / Grade DB / Cache / Audit:** supporting data and infra.

```mermaid
flowchart TB
    USER["Teacher U"]
    GW["Gateway: user AuthN"]
    API["Grade API: resource AuthZ/PEP"]
    ENT["Enrollment / relationship PIP"]
    PDP["Policy decision"]
    DB[("Grade DB")]
    JOB[("Approved export job")]
    Q[("Queue")]
    WORK["Report Worker: workload AuthN/AuthZ"]
    ISS["Certificate Issuer: scoped authority"]
    KMS["KMS: key grants"]
    AUD[("Audit")]
    USER --> GW --> API
    API --> ENT
    API --> PDP
    API -->|"Guarded write / read"| DB
    API --> JOB --> Q --> WORK
    WORK -->|"Scoped DB read"| DB
    API -->|"Authorized issuance job"| ISS
    ISS -->|"KMS Sign only after job checks"| KMS
    API -.-> AUD
    WORK -.-> AUD
    ISS -.-> AUD
```

### 24.2. Flawed Initial Design

1. Gateway validates only token signature, ignoring issuer/audience.
2. Controller uses `isAuthenticated()` to let any teacher read any grade ID.
3. Backend takes `X-Tenant-ID` from the browser and queries the grade table.
4. `role=teacher` permits editing grades across every class in the tenant.
5. Permissions cache strictly by `user_id` and role without action or resource.
6. `POST /internal/export` lets any mTLS service pass an arbitrary `tenant_id`.
7. Queue messages contain `approved=true`, trusted by workers without loading jobs.
8. `Certificate Issuer` lets callers supply arbitrary `key_id`/payloads.
9. On PDP timeout, API returns `ALLOW` for internal requests.
10. When a class locks, requests already past AuthZ still `UPDATE` due to missing revision/state guards.
11. Audit logs record only `system`, losing initiating user and executor linkage.
12. Revoked users keep using old tokens/caches beyond approved bounds.

### 24.3. Security Objectives

> **OBJ-ID-01 – Identity provenance:** Every protected API verifies identities from valid issuer/audience/session/workload sources; self-declared headers, JSON, or queue strings never establish identity.

> **OBJ-ID-02 – Object authorization:** Actor A cannot read or edit grades of class or tenant B without current resource permission, even when logged in and knowing the ID.

> **OBJ-ID-03 – Workflow permission:** Only assigned principals edit grades in permitted states; only approved batches matching the exact revision may publish.

> **OBJ-ID-04 – Privileged callee:** Report Worker and Certificate Issuer exercise DB/KMS grants strictly for authoritative actions/jobs, never arbitrary low-privilege caller requests.

> **OBJ-ID-05 – Revocation and failure:** Expired, revoked, or unverifiable tokens/caches/jobs never create new `ALLOW` decisions or unauthorized side effects.

### 24.4. Improved Design

| Component | AuthN Responsibility | AuthZ Responsibility |
|---|---|---|
| Browser/Gateway | Authenticate user/session against exact IdP, strip spoofed headers | Coarse route checks possible, **insufficient** for grade resources. |
| Grade API | Trust verified provenance context or verify directly | PEP over user, action, grade/class/tenant/state. |
| Enrollment | Authenticate Grade API workload | Scope relationship queries by operation/scope. |
| Policy Service | Authenticate caller or trusted policy client | Evaluate role+assignment+tenant+state; return `ALLOW`/`DENY`/`ERROR`. |
| Grade DB | DB role/workload credential per driver | DB grants, scoped writes, constraints/RLS where suitable. |
| Export Worker | Distinct workload identity; never spoof admin user | Job authority, tenant/scope/expiry, read-only DB. |
| Certificate Issuer | Distinct workload identity | Approved issuance job, content/revision, key purpose. |
| KMS | Authenticate principal per KMS service | Key-level Sign grants, never `DeleteKey` or policy admin. |
| Audit | Authenticate producers/readers | Read/write permissions and log protection; no token storage. |

### 24.5. Safe Draft-Grade Edit Flow

```python
# Architectural pseudocode, not a complete production app.
def edit_draft_grade(request, grade_id):
    actor = authenticate_request(request)
    change = validate_score_change(request.json)

    with grade_db.transaction() as tx:
        grade = tx.load_scoped_for_update(
            grade_id=grade_id,
            tenant=active_tenant_from_authority(actor)
        )
        if grade is None:
            raise NotFound()

        decision = policy.evaluate(
            subject=actor,
            action="grades:edit-draft",
            resource=grade,
            context=current_assignment_and_workflow(actor, grade)
        )
        if decision != "ALLOW":
            raise Forbidden()

        if grade.status != "OPEN":
            raise Conflict()
        if grade.version != change.expected_version:
            raise Conflict()

        updated = tx.update_if_state_and_version(
            grade_id, change.score, grade.version, "OPEN"
        )
        if not updated:
            raise Conflict()

        tx.write_audit_outbox(actor.id, grade_id, "grades:edit-draft")

    return {"status": "committed"}
```

**Technical caveat:** if assignments/policies live in another service, this DB transaction alone does not prevent those relationships from changing before commit. Match consistency/freshness to risk. The snippet illustrates **independent AuthN, resource AuthZ, and state guards near side effects**.

## 25. AuthN–AuthZ and Identity Design Test Matrix

Test in an **isolated environment with synthetic data**. Verify both responses and **DB, queues, KMS, caches, outputs, and audits**—never treat a `403` alone as proof.

| ID | Test Scenario | Expected Outcome |
|---|---|---|
| `IA-01` | Valid teacher reads assigned class grade | Succeeds with exact tenant, fields, and audit. |
| `IA-02` | Private grades API called without credentials | Authentication rejected, zero data leaked. |
| `IA-03` | Token with invalid signature | No verified principal created. |
| `IA-04` | Validly signed JWT from untrusted issuer | Token rejected. |
| `IA-05` | Access token minted for another service (wrong audience) | API rejects token. |
| `IA-06` | OIDC ID token sent as bearer API access token | Rejected unless explicitly fitting accepted token type. |
| `IA-07` | Expired or not-yet-valid token | Rejected per validation policy. |
| `IA-08` | Two conflicting `Authorization` headers | Rejected unambiguously; never bypasses AuthN. |
| `IA-09` | User sends `X-User-ID=admin` | Does not become admin. |
| `IA-10` | User sends `X-Tenant-ID=school-B` | Gains zero access to B's data. |
| `IA-11` | Validly logged-in learner attempts to edit grades | AuthZ denies. |
| `IA-12` | User holds teacher role but is unassigned to the class | Cannot read/edit out-of-relationship record. |
| `IA-13` | Teacher A queries B's grade ID directly | BOLA/IDOR blocked. |
| `IA-14` | Tenant A user queries tenant B grade ID | Cross-tenant access blocked across all routes. |
| `IA-15` | User permitted to view summary tries reading private notes | Field-level policy withholds private notes. |
| `IA-16` | User tries patching `role`, `tenant_id`, `approved` | Server-owned fields protected from mass assignment. |
| `IA-17` | User holding `grades:read` attempts `grades:publish` | Read rights never satisfy publish rights. |
| `IA-18` | Session remains valid after role/assignment revocation | Adheres to revocation/freshness objective; no stale `ALLOW`. |
| `IA-19` | Cached `ALLOW` from grade L used for grade M | Reuse across resources/scopes denied. |
| `IA-20` | Cached `ALLOW` for read action used for update | Reuse across actions denied. |
| `IA-21` | Resource changes tenant/owner after permission check | Guard/recheck upholds invariant. |
| `IA-22` | Grade changes `OPEN → CLOSED` before commit | Write blocked by state/version guard. |
| `IA-23` | Approval covers revision 4 while payload is revision 5 | Unapproved content never published. |
| `IA-24` | Admin user holds session lacking required step-up | Demands stronger auth; grants no automatic right. |
| `IA-25` | User completes MFA yet lacks resource permission | AuthZ still returns `DENY`. |
| `IA-26` | Service holds valid mTLS yet lacks action permission | Service AuthZ denies. |
| `IA-27` | Client token minted for A forwarded to service B | B rejects due to wrong audience/delegation. |
| `IA-28` | Internal endpoint bypasses Gateway while trusting `X-Role` | Cannot bypass AuthN/AuthZ. |
| `IA-29` | Queue message carries `approved=true` absent from Job Store | Worker refuses execution. |
| `IA-30` | Job expires/cancels before worker receives it | Zero unauthorized side effects. |
| `IA-31` | Two workers claim the same job | Idempotency/lease prevents duplicate side effects. |
| `IA-32` | Preview Worker asks Issuer to sign raw payload | Signer/KMS rejects per role/action/job. |
| `IA-33` | Notification Worker tries calling KMS Sign | KMS grant blocks. |
| `IA-34` | PDP timeout or unreadable class relationship | Does not fail open. |
| `IA-35` | IdP/authentication backend unavailable | Never synthesizes identity from headers/user IDs. |
| `IA-36` | User B served A's cached grade view | Cache isolation prevents data leak. |
| `IA-37` | REST and GraphQL/legacy invoke same side effect | Equivalent guards enforced; zero bypasses. |
| `IA-38` | Admin script modifies data outside approved workflow | Restricted or requires dedicated authority/audit. |
| `IA-39` | Public catalog called unauthenticated | Permitted within anonymous/public scope. |
| `IA-40` | Valid request across API → job → worker | Accurate outcome, scope, and complete actor/workload audit. |

### 25.1. Four Additional Test Axes

- **Identity:** missing tokens, wrong issuer/audience, expired tokens, revoked sessions, wrong workload identities, missing step-up.
- **Authorization:** missing roles, missing relationships, wrong tenant, wrong resource, field-level permissions, approval mismatches.
- **Entry paths:** REST, GraphQL, gRPC, direct-origin, queues, workers, admin tools, DB procedures, caches/exports.
- **State/failures:** unavailable policies, stale replicas, concurrent updates, duplicate events, KMS failures, job expiry/revocation.

### 25.2. Inspecting Side Effects After Denials

For all negative tests, confirm zero unauthorized DB row mutations, audit/outbox/queue events, KMS Sign calls, signed download capabilities, or cross-tenant cache entries. For delayed jobs, verify outcomes **after retries and replays**.

### 25.3. Property-Based Authorization Testing

```python
# Pseudocode: expected oracle must stay independent of production policy.
for actor, action, resource, state in generated_test_matrix:
    expected = specification.evaluate(actor, action, resource, state)
    result = system.perform_under_test_identity(
        actor, action, resource, state
    )

    assert result.permission_outcome == expected.permission_outcome
    if expected.permission_outcome != "ALLOW":
        assert not result.unauthorized_side_effects
```

Avoid having the specification call **the very policy implementation under test**, or bugs in the policy will make both agree erroneously. Use an independent specification matrix or fixtures for expected results.

## 26. Logging, Auditing, and Observability: Never Leak Identity Credentials

AuthN/AuthZ block unauthorized operations; audits explain decisions and support incident investigations. An audit event may record:

```json
{
  "correlation_id": "req-example-42",
  "initiating_actor": "teacher-17",
  "immediate_caller": "grade-api-prod",
  "effective_workload": "grade-writer-prod",
  "action": "grades:edit-draft",
  "resource_ref": "grade-42",
  "tenant_scope": "school-A",
  "authorization_decision": "ALLOW",
  "result": "COMMITTED",
  "policy_revision": "rev-19"
}
```

This is an **illustrative structure**—log fields only if allowed by data classification. Never log raw passwords, session cookies, access/refresh tokens, full JWTs, private keys, health info, or personal grades unnecessarily.

### 26.1. Useful Metrics

| Metric | Usage | Warning Sign |
|---|---|---|
| **Protected endpoint coverage** | Share of sensitive entry paths with AuthN/AuthZ and tests | A worker/admin/legacy route skips guards. |
| **Invalid token causes** | Wrong issuer, audience, signature, expiry | Misconfiguration or anomalous traffic probing. |
| **AuthZ `DENY` by action/resource** | Detect out-of-scope access attempts | BOLA/privilege probing or policy drift. |
| **Cross-tenant negative-test coverage** | Protects per-resource/route/cache isolation | Tests check only login, omitting object rights. |
| **Policy evaluation `ERROR` rate** | Surfaces IdP/PDP/PIP outages | Fail-open fallbacks getting triggered. |
| **Revocation propagation lag** | Measures how long old permissions persist | Exceeding maximum accepted window. |
| **Stale decision / cache incidents** | Audits object/action cache keys and versions | `ALLOW` reused on wrong resource. |
| **Step-up completion/denial** | Balances assurance and UX | Admin action succeeds without required step-up. |
| **Service account privilege drift** | Compares DB/KMS/IAM grants against duties | Wildcard grants and shared admin roles. |
| **Unauthorized side effect count** | Reconciles DB/KMS/outbox evidence | `DENY` response accompanied by mutated state. |
| **AuthN/AuthZ p95/p99 latency** | Tracks SLOs and legitimate optimization | Teams stripping checks to shave latency. |
| **Audit linkage completeness** | Actor–caller–executor–resource–outcome | Logs showing only "system changed record." |

### 26.2. Monitoring Does Not Replace Permission Enforcement

A SIEM alert firing after an unauthorized admin role grant did not stop the change. You need PEPs blocking prior to side effects, narrow DB/KMS grants limiting blast radius, and audits to detect and investigate anything that happens.

## 27. Pre-Implementation AuthN–AuthZ Architecture Review Process

### Step 1. Define Assets and Security Objectives

List grades, personal records, private documents, certificates, IAM roles, signing keys, backups, and exports. Write **who may perform which actions on which resources in which states**, and what must be blocked.

### Step 2. Map Principals

List users, anonymous visitors, API clients, workloads, schedulers, CI/CD, operators, and admin tools. Separate initiating actor, immediate caller, delegated authority, and DB/KMS execution principal.

### Step 3. Inventory Credentials and Identity Authorities

User sessions, OIDC issuers, access/ID tokens, API keys, mTLS certs, DB credentials, and KMS principals. Record issuers, audiences, TTLs, key/secret lifecycles, rotation, and revocation.

### Step 4. Draw Data Flow Diagrams and Trust Boundaries

Clients, CDNs, Gateways, public APIs, internal RPCs, policy/relationship stores, workers, brokers, databases, caches, logging, and partners. Mark who can inject headers, alter messages, supply identities, or issue permissions.

### Step 5. Choose AuthN Contracts per Entry Path

Public browsers, mobile apps, workload mTLS, webhooks, scheduled jobs, and admin consoles **do not all share the same authentication method**. Each contract needs caller type, credential validation, and failure semantics.

### Step 6. Build Action/Resource AuthZ Policies

Combine roles, relationships, tenants, ownership, states, approvals, and time from authoritative sources. Avoid checking only `role=admin` or `isAuthenticated`.

### Step 7. Identify PEP/PDP/PIP and Bypass Paths

Mark enforcement points, decision points, attribute sources, and policy owners. Inspect every route to side effects, including batches, GraphQL, workers, internal APIs, and migrations.

### Step 8. Design Freshness and Revocation Authority

Token TTLs, session expiries, role/version changes, policy caches, replica consistency, job snapshot/reauthorization, and revalidation checkpoints. Document max revocation lag per threat model.

### Step 9. Protect Commits and Execution Authority

DB roles/RLS, conditional writes, outboxes, idempotency, KMS grants, object ACLs, service account isolation, and admin workflows. Controller AuthN/AuthZ fails if callees hold unrestricted power and are easily tricked.

### Step 10. Define Failure Semantics

Invalid tokens, unavailable PDPs, DB timeouts, KMS denials, stale jobs: only explicit `ALLOW` proceeds with protected operations. Error messages disclose zero sensitive internals.

### Step 11. Combined and Regression Testing

Run `identity × action × resource × entry path × state/failure` matrices. Test direct-origin, cross-tenant, wrong audience, role revocation, concurrency, and actual side effects.

### Step 12. Evaluate Operations, Tradeoffs, and Governance

Measure latency, availability, key/role lifecycles, privilege drift, and audits. Trigger reviews on changes to schemas, identity providers, service roles, tenant models, APIs, or policies. Assign explicit owners for AuthN, AuthZ, DB grants, and incident response.

## 28. Practice Exercise: "Logged In"—But Truly Authorized?

A learning platform runs `Teacher Portal`, `Grade API`, `Enrollment Service`, `Report Worker`, `Certificate Issuer`, `Policy Service`, `Grade DB`, and KMS.

Initial design:

1. Browsers log in with OIDC; the API accepts any JWT signed by a broad key set without checking audience.
2. Gateway forwards `X-User-ID`, while the backend also accepts headers over a direct-origin route.
3. Teachers with `role=teacher` can read any grade ID.
4. `tenant_id` is read from the JSON body.
5. Edit permissions are cached strictly by `user_id`.
6. After approving revision 4, the API still publishes revision 5.
7. `Report Worker` reads queue messages containing `approved=true` and exports the entire tenant.
8. `Certificate Issuer` signs raw payloads sent by Notification Worker because its mTLS is valid.
9. On PDP timeout, the system allows internal calls to run.
10. Permissions are revoked, yet old tokens/jobs lack explicit validity bounds.
11. The DB shares `platform-admin` across APIs, workers, and migrations.
12. Audits log only `system`, losing the initiating user.

### 28.1. Tasks

1. For each flaw, classify whether it is an **AuthN failure, AuthZ failure, delegation failure, or execution privilege failure** (several can apply at once).
2. Write three security objectives: identity provenance, object/tenant authorization, and privileged execution.
3. Propose token validation for Grade API; explain why ID tokens and access tokens serve different purposes.
4. Design an AuthZ policy for `grades:edit-draft` covering role, assignment, tenant, `status=OPEN`, and revision.
5. Write a contract for `Grade API → Report Worker` specifying initiating actor, workload identity, job scope, expiry, revocation, and idempotency.
6. Propose how Certificate Issuer prevents confused deputies and limits KMS grants.
7. List four negative tests, two failure tests, one concurrency/replay test, and one positive test checking DB/KMS/queues/outputs.
8. Identify four metrics and one tradeoff among permission freshness, latency, and availability.

### 28.2. Solution Hints

| Flaw | Nature | Control |
|---|---|---|
| Wrong-audience JWT | Token validation / AuthN context | Profile-compliant issuer/audience/type/signature/expiry. |
| Self-declared identity header | Identity provenance | Strip reserved headers, verified gateway hop, block direct-origin. |
| Teacher reads any grade | Object AuthZ | Subject/action/resource/assignment, tenant/relationship. |
| Tenant in body | Trust boundary / AuthZ | Resolve tenant from authoritative membership/resource. |
| Permissions cached by user | AuthZ freshness / scoping | Key cache on action/resource/context/version/expiry. |
| Stale approval | Workflow authorization | Bind approval to revision; guarded state transitions. |
| Queue `approved=true` | Delegation / job authority | Load approved job, scope, expiry/revocation, workload rights. |
| Signer trusts mTLS | Confused deputy | Narrow issued-job API, server-chosen keys, KMS grants. |
| PDP timeout → allow | Fail-open | Only explicit `ALLOW`; return error/defer. |
| Revoked permissions still work | Identity/permission lifecycle | TTLs, reauthorization / approved-snapshot semantics. |
| Shared DB admin | Execution least privilege | DB roles per workload and operation. |
| Audit logs only `system` | Accountability | Link actor/caller/executor/action/resource/outcome. |

**Sample objectives:**

- `OBJ-LAB-ID`: no request can establish a verified identity using wrong-audience tokens or self-declared headers.
- `OBJ-LAB-AUTHZ`: actors cannot read/edit grades outside designated tenant, class, permissions, and state even after logging in.
- `OBJ-LAB-EXEC`: workers and Issuer execute only scoped approved jobs, never applying DB/KMS grants to arbitrary payloads.

**Sample tests:** wrong-audience access token; teacher role on unassigned class; user A querying B's grade; Notification Worker requesting Sign; PDP timeout; IdP outage / direct-origin; two workers claiming same job revision; valid teacher editing valid draft. Check **DB rows, queue/outbox, KMS Sign count, outputs, and audits**.

## 29. Common Mistakes

**1. "Authenticated equals authorized."** Login or a valid token never grants access to every object. Check action/resource/tenant/state.

**2. "Admin roles always hold all permissions."** Admin access can be scoped by tenant, environment, or function; control planes have separate boundaries too.

**3. "ID tokens work for all APIs."** OIDC ID tokens and OAuth access tokens differ in audience, purpose, and validation contracts.

**4. "A validly signed JWT needs no further checks."** Check issuer, audience, lifetime, token type/profile, scopes, and business policies.

**5. "Scope `read` means reading all records."** Action scopes do not grant rights on arbitrary objects whose IDs a caller knows.

**6. "mTLS means the service can do anything."** mTLS authenticates the connecting workload; business AuthZ and delegated user context remain mandatory.

**7. "We already checked permissions at the gateway."** Gateways often lack relationship/approval data and cannot guard worker/DB bypass paths.

**8. "The tenant in the header or body must be accurate."** Tenant context requires provenance and verification against memberships/resources.

**9. "Strong MFA lets us skip resource permissions."** Higher assurance never mints entitlements.

**10. "An unexpired token guarantees the role is still valid."** Permissions can be revoked or resources modified; freshness/revocation semantics are needed.

**11. "A queue message carrying `approved=true` is authority."** Workers must verify job authority and workload identity.

**12. "Sharing a DB admin role is more convenient."** Overbroad callee privileges widen blast radius and enable confused deputies.

**13. "Returning `403` proves zero side effects happened."** Events may have fired prior to the check; test DB/KMS/outbox state.

**14. "On policy timeout, default `ALLOW` to stay online."** That is fail-open; protected actions must halt without a valid `ALLOW`.

**15. "CORS or hiding UI buttons protects APIs."** Browser rules and UI elements are helpers; backends must enforce AuthN/AuthZ.

**16. "Permission caches only need user ID."** Key on action, resource, tenant, policy version/context, and TTL.

**17. "Anonymous means no policy."** Public actions still need data scoping and rate/abuse controls.

**18. "Testing only the happy path is enough."** Real risks hide in wrong tenants, stale roles, token confusion, bypasses, concurrency, and outages.

## 30. Review Checklist: Relationship Between Authentication and Authorization

- [ ] Clearly defined **principal, credential, verified identity, resource, action, and context** for each protected operation.
- [ ] Separated AuthN (who calls) and AuthZ (what may be done on which resource) in contracts, code, and tests.
- [ ] Restricted anonymous access strictly to defined public resources rather than assuming all endpoints need or skip login.
- [ ] Public APIs validate token issuer/audience/expiry/type per contract, blocking ID token misuse.
- [ ] Workload mTLS/API keys/credentials hold distinct identities rather than merging with user identities or business admin roles.
- [ ] Identity/tenant/role headers have trusted provenance with direct-origin spoofing blocked.
- [ ] Permission policies use authoritative roles, relationships, tenants, owners, states, and time/approvals.
- [ ] Every action/resource enforces dedicated AuthZ rather than a global `isAuthenticated` boolean.
- [ ] `grades:read` never grants `grades:publish`; field-level permissions and output DTOs are enforced.
- [ ] RBAC/ABAC/ReBAC chosen appropriately without letting roles/claims override object relationships.
- [ ] PEP/PDP/PIP ownership and enforcement cover REST, gRPC, GraphQL, workers, batches, and admin paths.
- [ ] User sessions enforce lifetimes, cookie flags, CSRF policy, rotation, and revocation.
- [ ] Delegation/OBO enforces right issuer/audience/scope/resource/expiry without forwarding wrong-audience tokens.
- [ ] Service-initiated jobs use dedicated principals/policies instead of spoofing fake admin users.
- [ ] Jobs/messages never create authority; workers verify job state, revision, expiry, and identity.
- [ ] Callee DB/KMS/storage grants follow least privilege instead of sharing root/admin roles across services.
- [ ] State/revision/approval conditions hold at write time with concurrency/TOCTOU guards.
- [ ] Token/session/role/assignment revocation, decision caching, and replica staleness have measurable bounds.
- [ ] Step-up MFA serves as an assurance precondition where needed without elevating roles or skipping resource authz.
- [ ] PDP/IdP/DB/KMS failures never yield `ALLOW` or high-privilege credential fallbacks.
- [ ] API distinguishes invalid credentials, denied permissions, hidden resources, and conflicts per security/error contract.
- [ ] CORS, CSRF, caching, logging, and browser behaviors reviewed without replacing backend AuthZ.
- [ ] Audits link initiating actor, immediate caller, executor, action/resource/decision/outcome without logging credentials.
- [ ] Positive/negative/failure/concurrency/revocation tests cover wrong issuer/audience, BOLA, cross-tenant, and stale permissions.
- [ ] Tests inspect **final side effects** beyond status codes: DB, queues, KMS, caches, files, and audits.
- [ ] Metrics, owners, and security reviews exist for IdP, token scope, role, policy, worker, or DB grant changes.
- [ ] Trust boundary assumptions, revocation lag, credential/CA compromise risks, and operational tradeoffs are documented.

**Conclusion:** **Authentication** establishes an evidence-backed identity; **authorization** decides whether that identity **is allowed to perform a specific action on a specific resource in the current context**. The two functions are tightly linked yet non-interchangeable: strong AuthN fails when AuthZ lacks object/tenant guards, while sound AuthZ fails if identities or attributes can be spoofed. Secure identity design requires **trusted identity sources, action/resource policies, non-bypassable enforcement, minimal workload privileges, revocation capability, and protective failure handling**. Final assurance must be proven through tests and side-effect trails across every path in the architecture.
