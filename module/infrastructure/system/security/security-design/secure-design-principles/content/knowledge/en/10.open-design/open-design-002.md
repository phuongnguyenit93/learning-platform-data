# Not Relying on Implementation Secrecy

## 1. Open Design: Secure Even When the Mechanism Is Known

**Open design** is a security design principle requiring that **a system's security does not depend primarily on keeping how the system is designed or implemented secret**. Even if an attacker knows the algorithms, verification flows, protocols, API structure, or most of the source code, the system must still properly protect sensitive assets and operations.

This principle is closely tied to **Kerckhoffs's principle** in cryptography: a good cryptosystem must remain secure even if the adversary knows its method of operation, except for secrets that must be protected such as keys. In software engineering, this idea extends to authentication, authorization, protocols, session management, resources, approval workflows, and trust boundaries.

For example, a learning platform exposes the endpoint `GET /api/grades/{grade_id}`. A weak design hopes nobody outside the development team knows this endpoint or can guess `grade_id`. An open design assumes anyone may know the URL, request structure, and permission-checking logic; **the server still returns grades only when the principal is authorized for that specific record**.

> **Core Question:** If tomorrow the application's source code, protocol design, and all endpoint names were made public, would any access or operation that ought to be denied become allowed?

If the answer is "yes" because the system relies on secret URLs, custom algorithms, or unpublished parameter names, that is a clear sign the system needs redesign.

### 1.1. Learning Outcomes

After this lesson, learners will be able to:

- Explain open design and distinguish **keeping mechanisms hidden** from **protecting true secrets** such as keys, passwords, or tokens.
- Identify security assumptions that depend on an adversary "not knowing" the implementation.
- Evaluate cases such as hidden endpoints, hard-to-guess IDs, proprietary encryption algorithms, client-side authorization, and internal services.
- Design controls that preserve trust boundaries, least privilege, secure defaults, and fail-secure behavior even when the mechanism is fully understood.
- Write security objectives alongside positive, negative, and failure tests to verify them.

**Open design does not require making all source code public.** Closed-source systems can still follow this principle if protection does not rest on the belief that no one knows how they work. Conversely, open-source software does not automatically become secure if the implementation has bugs or misconfigurations.

## 2. Which Secrets Must Be Kept and What Should Not Be the Security Foundation?

Not everything labeled "secret" plays the same role. Proper design distinguishes **mandatory secrets**, **internal information whose sharing can be restricted**, and **mechanism details that an adversary can infer**.

| Component | How Should It Be Protected? | Can It Be Treated as the Sole Security Gate? |
| --- | --- | --- |
| **Cryptographic keys, signing keys, KMS secrets** | Restrict usage permissions, manage lifecycle, store in an appropriate key management mechanism, audit, and rotate | Keys must stay secret; **algorithms and protocols** do not need secrecy to preserve design security. |
| **Passwords, recovery codes, API keys, access tokens** | Do not log, transmit and store securely, limit scope/lifetime, revoke when needed | True credentials that require protection; per-operation authorization on sensitive actions is still mandatory. |
| **Endpoint names, request formats, API schemas** | Manage documentation and publication scope as needed | **No**: knowing an endpoint name must not equate to having permission to call it. |
| **Record IDs or filenames** | Non-sequential IDs may be used to hinder guessing; always enforce permissions | **No**: unpredictability does not replace object-level authorization. |
| **Source code, business algorithms, custom protocols** | Protect intellectual property and change workflows where needed | **No**: a logic flaw must still be fixed even if the source is private. |
| **Infrastructure config, network diagrams, internal runbooks** | Limit distribution when containing sensitive details or attack-aiding specifics | **No**: effective authentication, network controls, IAM, and authorization must still exist. |
| **Personal data, exam scores, student profiles** | Treat as protected assets; restrict purpose and authorized consumers | These are the **assets to protect**, not "mechanism secrets" used to shield something else. |
| **Authorization rules and workflow states** | Control modifications, source of truth, and policy administration rights | Should not rely on actors not knowing the rules; must be enforced accurately server-side. |

**Practical rule:** you may keep plenty of operational details private to reduce unnecessary exposure, but every critical control must continue working if implementation details leak. In particular, **data encryption** does not mean **hiding the algorithm**; the proper secret is a managed key or credential.

### 2.1. Is Security Through Obscurity Completely Useless?

**Security through obscurity** is relying on an adversary not knowing details or paths to prevent attacks. Reducing information exposure can still be helpful **as an auxiliary layer**: for example, not exposing administrative tools on the public Internet, limiting error detail, and avoiding unnecessary resource listings.

However, such details **can be guessed, enumerated, inferred, leaked through logs, or disclosed by insiders**. If merely finding a path allows someone to alter grades or export data, the design has an unreliable security gate.

Distinguish two scenarios:

- **Right:** the administrative interface is not publicly advertised, **and** it enforces strong authentication, role/resource authorization, network segmentation, and auditing.
- **Wrong:** the administrative interface is open to all connections, but uses a very long URL so it skips login and permission checks.

Open design does not forbid reducing attack-surface discoverability; it requires **not making obscurity the sole condition for security**.

## 3. Why Implementation Secrecy Is Rarely Sustainable

Applications run in environments with many ways to observe behavior. Even with a private repository, parts of an implementation can often be deduced through:

1. **Client-side applications:** JavaScript, mobile apps, binaries, source maps, browser storage, and network requests can reveal extensive details.
2. **APIs and protocols:** legitimate clients must know how to send requests; route names, payload structures, and responses can be observed or reconstructed.
3. **Configuration and deployment errors:** debug endpoints, verbose error messages, backup files, build artifacts, or logs can leak internals.
4. **Third-party components:** SDKs, libraries, standard protocols, and plugins mean significant portions of logic are widely shared.
5. **Users and privileged staff:** documentation, code access, support operations, or security incidents can expose internal knowledge.
6. **Behavioral analysis:** many system decisions can be inferred from allow/deny outcomes, response times, or product limits.

Designers must **assume the adversary understands the mechanism well enough** to probe sensitive paths, rather than betting they will not find them. This is a design assumption to improve resilience, not a claim that every attacker knows the entire system or can do anything.

### 3.1. Threat Modeling Under a "Known Mechanism" Assumption

During a review, replace "is this endpoint hard to find?" with:

- If an actor knows the full path and parameters, **what conditions does the server check before executing the operation**?
- If an actor is logged in but does not belong to the tenant or project, what blocks changing `resource_id`?
- If a token is stolen, how far do scope, audience, expiry, session limits, and data permissions **contain the blast radius**?
- If an attacker knows the encryption algorithm, does lacking the key prevent decryption and message forgery?
- If an actor understands every workflow step, can they call a status-update endpoint and bypass the approver?
- If an internal service is compromised, do IAM, network policies, and database privileges prevent reading out-of-scope data?

These questions connect open design to **trust boundaries**, least privilege, complete mediation, and defense in depth. A flow can be completely known and still reliably deny unauthorized actors.

## 4. Recognizing Anti-Patterns Based on Implementation Secrecy

| Anti-Pattern | False Assumption | Consequence | Proper Control Direction |
| --- | --- | --- | --- |
| **"Hidden" endpoint without authorization** | "Nobody knows `/internal/export-all`." | Anyone discovering the path can export data. | AuthN/AuthZ, network restrictions, dedicated export permissions, auditing. |
| **Relying on unpredictable UUIDs** | "No one can guess `document_id`, so no owner check needed." | IDs leaked via email, logs, or URLs open read access. | Backend object-level and tenant-level authorization. |
| **Client-declared roles or tenants** | "The official client won't send `is_admin=true` falsely." | Clients can be modified or spoofed. | Derive identity/attributes from verified authoritative sources. |
| **Custom secret encryption algorithm** | "Attackers don't know how we transform data." | Once the scheme is inferred, the whole system may break. | Vetted cryptographic primitives/protocols and key management. |
| **Hiding sensitive field names** | "Nobody knows `approved` or `price_override`." | Hand-crafted requests or other API paths alter state. | Enforce server-owned fields, state transitions, and SoD. |
| **Using encoding instead of encryption** | "Base64/hex makes data unreadable." | Anyone holding the data can decode the representation. | TLS, proper encryption, access control, and key management. |
| **Assuming internal networks are safe** | "Outsiders don't know internal IPs or routes." | A compromised workload can make internal calls. | Service identity, mTLS where appropriate, network segmentation, AuthZ. |
| **Trusting hidden UI buttons** | "Users can't see the delete button so they can't delete." | Direct HTTP requests can still call the endpoint. | Server-side action/resource checks at time of use. |
| **Hardcoded shared key only** | "The key is inside the binary so nobody can find it." | Keys can be extracted; all instances are affected. | KMS/secret manager, scoped keys, rotation, and auditing. |
| **"Internal code needs no review"** | "Only a few people know the algorithm, so there's no risk." | Untested logic flaws persist long-term. | Threat modeling, reviews, negative tests, change verification. |

These examples do not mean you must publish admin paths, tokens, or infrastructure details to everyone. The principle is **reducing unnecessary exposure where sensible, without substituting secrecy for mandatory controls**.

## 5. Designing Authorization When Callers Know Every Endpoint

Suppose a system lets students view their submissions. It exposes:

```text
GET /api/submissions/{submission_id}
```

An insecure implementation:

```python
# VULNERABLE pseudocode: do not use in production.
def get_submission(request, submission_id):
    if not request.has_valid_login():
        raise Unauthorized()

    # Does not check which student or tenant owns the submission!
    return repository.get_any_submission(submission_id)
```

If a valid ID leaks, another actor can view the submission. This is **Broken Object Level Authorization (BOLA/IDOR)**. Hiding the endpoint name, changing the ID format, or displaying IDs only in the UI does not fix the root flaw.

An open-design approach:

```python
# Pseudocode illustrating control logic; not production code.
def get_submission(request, submission_id):
    actor = verify_identity(request)
    if actor is None:
        raise Unauthorized()

    tenant_id = verify_active_tenant(actor)

    submission = repository.find_scoped(
        id=submission_id,
        tenant_id=tenant_id,
    )
    if submission is None:
        raise NotFound()

    decision = policy.can_read_submission(actor, submission)
    if decision is not True:  # DENY/UNKNOWN/ERROR all withhold permission.
        raise Forbidden()

    audit.record_access(actor.id, submission.id, "read", "allowed")
    return serialize_authorized_fields(actor, submission)
```

Here:

- The actor is authenticated via a trustworthy mechanism, never taking `user_id` from self-asserted input.
- The resource is queried within the verified tenant; **knowing the ID creates no right**.
- Authorization evaluates **subject – action – resource – context** server-side.
- Returned data includes only fields the subject is allowed to see.
- Error states never turn into `ALLOW`; audit logs capture necessary context without leaking sensitive payloads.

**Scope limitation of the example:** equivalent checks are needed across `download`, `export`, admin APIs, caches, GraphQL resolvers, webhooks, queues, and workers. If a secondary endpoint skips checks, overall system security may still rest on that path remaining undiscovered.

### 5.1. Do Signed URLs and Random Tokens Contradict Open Design?

No. A **bearer token or signed URL** can be a valid authorization mechanism: anyone holding a sufficiently strong, unexpired, properly scoped secret value can perform the delegated action. Security then rests on **the secrecy and unforgeability of the credential**, not on hiding the issuance algorithm or endpoint name.

Clarify the limits:

- Signed URLs should restrict resource, action, and lifetime appropriately; avoid non-expiring URLs for sensitive data.
- A URL is a **bearer capability**: anyone possessing a valid URL can usually exercise its granted scope; weigh forwarding, logging, and revocation risks.
- If user-identity binding is required, a signed URL alone may be insufficient; additional authentication/authorization at the receiver may be necessary by design.
- Tokens must be protected in transit and at rest; never send them to analytics, logs, or leak-prone locations.
- Never invent a "signature" via ad-hoc transformations on a secret string; use vetted cryptographic mechanisms and APIs.

The core point: an adversary may know **the exact generation and verification logic of the URL**, yet still cannot mint a valid credential without the required secret or permission.

## 6. Cryptography: Hide the Key, Not the Algorithm

Cryptography gives the clearest illustration of open design. Widely studied algorithms and protocols can be described publicly and still provide protection when **keys are properly managed** and implementations satisfy security conditions.

### 6.1. Appropriate Design Choices

- **Encryption in transit:** use supported TLS with certificate and peer verification; never write a custom handshake protocol.
- **Encryption at rest:** select encryption mechanisms matching the threat model; protect keys in KMS/HSM/secret manager where appropriate.
- **Authenticated encryption:** for application data needing confidentiality and integrity, use well-supported AEAD schemes such as AES-GCM or ChaCha20-Poly1305. Adhere strictly to nonce, key, and associated authenticated data requirements.
- **Password hashing:** use dedicated password-hashing functions such as Argon2id with appropriate cost parameters; do not use reversible encryption when only password verification is needed.
- **Signatures and tokens:** use supported standards and libraries; validate accepted algorithms, issuer, audience, expiration, and token type per context.
- **Key rotation and recovery:** plan issuance/revocation, rotation, key versioning, and backups before handling real data.

Never conclude a design is safe merely because "it uses AES" or "it has JWT": nonce misuse, cross-purpose key reuse, skipped signature verification, leaked secrets, or broken authorization still expose data.

### 6.2. Example: Encryption with a Public Algorithm

```mermaid
flowchart LR
    P["Plaintext"]
    E["Public encryption algorithm"]
    K["Protected secret key"]
    C["Ciphertext + metadata"]
    D["Decrypt / verify with valid key"]
    O["Plaintext for authorized subject"]

    P --> E
    K --> E
    E --> C
    C --> D
    K --> D
    D --> O
```

An adversary knowing the algorithm and ciphertext format does not have the key or permission to use it. The system must **restrict who can invoke decryption** and protect the plaintext return path; if an API returns decrypted data to any logged-in account, cryptography cannot rescue flawed authorization.

An implementation may keep source code closed for intellectual property reasons, but security criteria must be evaluated under the assumption an attacker can deduce the encryption logic. Never stake long-term security on a "proprietary" byte transform or substitution table.

### 6.3. Why Not Invent a "Simple Encryption"?

A homegrown cipher may pass an eye test where "encrypted data looks unreadable," yet lack guarantees of **confidentiality, integrity, authenticity, replay resistance, and multi-use key safety**. Once the algorithm is discovered, no reliable defense remains.

Both economy of mechanism and open design point toward widely scrutinized mechanisms, minimizing custom logic, verifying real configurations, and focusing on key management, privileges, and trust boundaries.

## 7. Separating Legitimate Secrets from System Information

### 7.1. Keys, Credentials, Capabilities, and Protected Data

Protecting credentials **does not contradict** open design. An authentication protocol must accept that how requests are formatted can be public; what stays secret is proof of authority such as keys, passwords, tokens, or signing capability.

Even so, avoid relying **solely** on credential secrecy across all scenarios. If an API key leaks, least privilege, scope, expiration, quotas, environment constraints, and monitoring limit the damage.

For example, an email-sending worker should not share the same database admin credentials; if the worker is compromised, an attacker may know the protocol and every endpoint, yet **the worker credential's permissions** still cannot delete student records.

### 7.2. Secrets Must Not Ship in Releases

True secrets require a lifecycle: generation, provisioning, usage, rotation, revocation, and destruction. Never hardcode keys or tokens in source code, public build variables, documentation, container images, browser-delivered JavaScript, or logs.

A mobile or client app is not a safe vault for a **server-side master secret**: device owners can inspect and reverse-engineer the client. If a client needs data access, the backend should grant identity-based access or short-lived scoped credentials rather than shipping a shared admin key in every install.

### 7.3. Limiting Information Disclosure Still Matters

Open design does not ask API responses to expose stack traces, database schemas, internal IPs, or entire policies to unauthorized callers. **Information disclosure** can help adversaries exploit other bugs. Suppressing unneeded details remains a sensible control, provided sensitive actions do not depend on that suppression for security.

For instance, a server may return generic error messages to avoid disclosing whether out-of-scope files exist while recording controlled internal audit logs. That is data minimization, **not using vague errors as an authorization mechanism**.

## 8. Defense-in-Depth Architecture Assuming Implementation Exposure

A multi-tenant learning platform consists of clients, Gateway, Enrollment API, Course Service, database, queue, and Notification Worker. Assume an actor knows all routes and message structures.

```mermaid
flowchart TD
    U["Client / user"]
    G["Gateway: TLS + identity"]
    A["Enrollment API: object-level authorization"]
    S["Course Service: business verification"]
    DB[("Tenant-scoped database")]
    Q[("Notification Queue")]
    W["Worker: restricted service identity"]
    M[("Audit / Alert")]

    U -->|"Known request format"| G
    G --> A
    A -->|"Verified permissions and tenant"| S
    S --> DB
    S -->|"Controlled event"| Q
    Q --> W
    A -.-> M
    S -.-> M
    W -.-> M
```

Boundaries to inspect:

| Trust Boundary | What Adversaries May Know | Controls That Must Hold |
| --- | --- | --- |
| **Client → Gateway** | URLs, HTTP methods, headers, UI JavaScript | TLS, authentication, rate limiting, distrusting self-asserted claims. |
| **Gateway → API** | How the gateway forwards principals and requests | Verify trusted context origin; API checks action/resource. |
| **API → Course Service** | RPC names, message schemas, operation list | Service identity, call permissions, and business invariants. |
| **Service → Database** | Table names, schemas, query patterns | Functional DB privileges, tenant scoping, blocking unauthorized actions. |
| **Service → Queue → Worker** | Topics, event schemas, job names | Producer/consumer ACLs, job verification, idempotency, and workload scope. |
| **Service → Audit/Monitoring** | Event names and logging patterns | Log integrity protection, avoiding credentials or excess data, alerting. |

**One control cannot replace all others.** TLS protects the transport channel; it does not check which grades a user may view. Disk encryption does not stop a service from reading unauthorized rows. A WAF does not understand complete enrollment rules. Open design helps teams **articulate why each layer exists** instead of assuming any layer is safe merely because it is unpublished.

### 8.1. Common Failure Modes and Blast Radius

If every service trusts a `tenant_id` header sent by the client, multiple checking layers can fail together. Separate:

- **Verified identity** from validated tokens/sessions or workload identities.
- **Tenant scope and resource rights** verified from authoritative sources.
- **Incoming requests** may provide a `resource_id` for lookup, never as proof of ownership.
- **Service infrastructure privileges** scoped strictly to its job, reducing blast radius if compromised.

This structure remains meaningful even when everyone knows the exact endpoints, schemas, and policy names.

## 9. Case Study: Paid Courses and "Secret" Content Download Paths

A platform hosts paid video lectures. Version 1 uses URLs like:

```text
https://media.example.invalid/courses/intro-architecture/lessons/
  hidden-9f2ab4/video.mp4
```

Although the filename is hard to guess, the storage server allows anyone with the URL to download directly, with no expiration and no binding to an account or course entitlement. An authorized student can share the URL with non-purchasers; the link can appear in logs or leak elsewhere.

**Note:** the URL above uses `example.invalid` for illustration and does not represent a real system. If a product intentionally designs a **bearer link** for low-sensitivity material, link sharing by holders might be accepted under the threat model. But if the business requirement is **only students with valid enrollment may view the video**, a long URL alone does not meet the objective.

### 9.1. Explicit Security Objective

> `OBJ-CONTENT-01`: Videos are accessible only within the user's entitlement scope or via an intentionally issued valid capability. Knowing the URL, filename, client code, and link-generation algorithm is insufficient to gain out-of-scope read access.

Verification conditions include active enrollment status, matching tenant, link issuance restricted to authorized actors, link lifetime if using bearer capabilities, storage permissions, and appropriate revocation or access-window bounds.

### 9.2. Redesign with Explicit Layers

1. **Request initiation:** client sends `course_id` and `lesson_id`; backend ignores any client-asserted `enrolled=true`.
2. **Authentication:** verify valid user/session or client credentials.
3. **Authorization:** check enrollment and course state against the resource in the correct tenant.
4. **Download grant:** if valid, backend serves content through a protected path or issues a signed URL with appropriate scope and expiration.
5. **Storage:** video store denies arbitrary public access; only designated components hold permission to serve or sign capabilities.
6. **Observability:** log access attempts and authorization outcomes without recording full tokens/sensitive links.
7. **Revocation and errors:** when entitlement ends or cannot be verified, issue no new links; previously issued links obey the semantics and expiration window of the chosen mechanism.

### 9.3. Testing Under the Assumption Users Know the Implementation

| Test | Input | Expected Outcome |
| --- | --- | --- |
| **Positive** | Enrolled student requests a video in their course | Receives content or properly scoped capability. |
| **Negative – Direct URL** | Non-purchaser knows the exact storage file path | Cannot read private file. |
| **Negative – Forged privilege** | Client sends `enrolled=true` or alters `user_id` in request | Self-asserted fields grant no access. |
| **Negative – Cross-tenant** | Tenant A user requests a private video from tenant B | Denied. |
| **Negative – Invalid token** | Expired token, wrong audience, or invalid signature | Not authenticated / not authorized. |
| **Negative – Expired capability** | Uses signed URL after expiration | Rejected per the chosen signing mechanism. |
| **Failure – Dependency error** | Enrollment service or policy engine unresponsive | Does not issue new links by skipping checks. |
| **Workload scope** | Notification Worker tries to call the link-issuance/signing API | Denied if it does not require that capability. |
| **Audit** | Use test token and inspect logs | No tokens, signed URLs, or unnecessary personal data exposed. |

A test proving "guessing URLs failed" is **insufficient**: it only shows the URL pattern resisted guessing in those trials. Stronger evidence shows a tester who already knows the **exact** valid path or ID is still blocked when unauthorized.

## 10. Open Design and Authentication, Signing, and Anti-Forgery Mechanisms

Some mechanisms must keep **keys or credentials** secret, while the protocol itself can be completely public.

### 10.1. Message Signatures: Anyone Knows the Method, Nobody Without the Key Can Forge

Suppose a provider webhook carries an event and authentication signature. A sound design typically needs:

- Signature verification using properly managed keys/credentials, never relying solely on source IP or a self-asserted header.
- Exact specification of the signed bytes/canonical representation, accepted algorithms, and key version.
- Replay controls as needed, such as timestamps/nonces or deduplicated event IDs.
- Business checks ensuring event content matches **transaction state and business permissions** at the receiver.
- Controlled rejection on invalid signatures, missing keys, malformed payloads, and out-of-window timestamps.

**Do not invent a custom signature protocol when a standard flow is published.** The objective is not to craft an obscure header name, but to build unforgeable proof under the threat model.

### 10.2. Signed Tokens Do Not Automatically Guarantee Confidentiality or Authorization

A properly signed JWT lets the receiver verify integrity and issuer under its verification config, **not encrypt claim contents**. Therefore:

- Do not place secrets in claims assuming recipients cannot read them.
- Receivers must validate signatures against accepted algorithms, issuer, audience, expiry, and relevant constraints.
- Having a `role` in the token may still be insufficient for per-`document_id` access; evaluate against the resource and current state.
- Systems must manage revocation, rotation, and permissions on issued tokens according to risk.

This aligns completely with open design: knowing the JWT format and verification logic does not let an actor mint trusted tokens or reach out-of-scope resources.

## 11. Open Design, Open Source, and Engineering Transparency

Three concepts must remain distinct:

| Concept | Core Meaning | What Cannot Be Inferred |
| --- | --- | --- |
| **Open design (security principle)** | Security does not rely on hiding the mechanism. | Does not mandate all source/config be public. |
| **Open source (software distribution model)** | Source code is provided under a given license. | Does not automatically prove code is bug-free or thoroughly reviewed. |
| **Transparency and design review** | Architecture, policies, and assumptions are evaluated by responsible reviewers. | Does not mean publishing secrets, sensitive logs, or customer data. |

Publishing source code can broaden inspection and feedback, yet outcomes still depend on review quality, testing, maintenance, delivery pipeline, and configuration. An unmaintained open library can carry serious risk; a closed-source implementation built to standards, tested, and independently audited can satisfy open design.

**Never cite "closed source" as security evidence.** Engineering teams need clear documentation of security objectives, trust boundaries, permission checks, and failure behaviors so reviewers can evaluate the system whether the repository is public or not.

### 11.1. Managing Responsible Disclosure

Distinguish **accessible review** from **publishing every secret**. Designs, protection logic, and API contracts can be shared with authorized reviewers while restricting sensitive operational details per policy. When receiving vulnerability reports, processes should support investigation, remediation, and coordinated disclosure—never treating discovery of endpoint structure as a flaw on the reporter's part.

Keeping credentials secret remains mandatory; algorithm transparency never permits putting private keys, production tokens, KMS secrets, or personal data into repositories or public docs.

## 12. Relationship to Other Secure Design Principles

Open design operates within a mutually reinforcing set of principles:

| Principle | Connection |
| --- | --- |
| **Least privilege** | When actors know the mechanism, restricting user/workload permissions limits damage if a credential or service is abused. |
| **Secure defaults** | New accounts, APIs, buckets, and features are restricted by default; do not treat unpublished status as safety. |
| **Defense in depth** | Use multiple layers to prevent, limit, detect, and recover rather than relying on a single assumption. |
| **Fail securely** | Failures in auth, authz, KMS, or signature verification must never fall back to allow or plaintext. |
| **Complete mediation** | Every access path to sensitive resources is checked, including secondary endpoints, workers, caches, and admin APIs. |
| **Economy of mechanism** | Prefer well-understood, simple, reviewable mechanisms; minimize custom protocols, ciphers, and special-case branches. |
| **Separation of duties** | Knowing an approval workflow does not let a maker self-approve; independence must be enforced on server and executor. |
| **Attack surface reduction** | Disable unused endpoints/ports/components and trim permissions; exposure reduction is an extra layer, not sole security. |

A sound architecture typically expresses **publicly statable conditions**—such as "only assigned instructors may edit grades for their own class"—paired with concrete enforcement, rather than hoping nobody knows the route.

## 13. Architecture Review Workflow Under Open Design

### Step 1. Identify Assets and Security Objectives

List data, administrative privileges, financial actions, releases, recovery capabilities, and consequences of disclosure or tampering. Express objectives in testable terms: "actors outside a tenant cannot read its data," "creators cannot self-approve," "workers cannot modify IAM."

### Step 2. Map Paths and Mark Trust Boundaries

Include clients, Gateway, APIs, backends, queues, workers, storage, databases, secret services, partners, logs, and CI/CD. For each flow, identify **identity, data, permissions, and decision points**.

### Step 3. List "Adversary Doesn't Know" Assumptions

Watch for statements like:

- "This API isn't in the docs."
- "We use an internal algorithm."
- "IDs are very long so nobody can guess them."
- "Roles live in JavaScript so users can't change them."
- "The service runs in a private VPC."
- "Only admins know the support port."
- "Nobody has read the source yet."

Convert each assumption into a test: **once that detail is known, what control blocks unauthorized behavior?**

### Step 4. Identify True Secrets and Their Lifecycle

Flag items acting as credentials: encryption keys, signing keys, tokens, passwords, service secrets. Review generation, storage, provisioning, privilege scope, rotation, revocation, auditing, and backup/recovery. Keep them out of client code and logs.

### Step 5. Design Enforcement Points Independent of Mechanism Secrecy

Ensure authentication, object-level authorization, service IAM, network policies, encryption, and approval workflows sit in the right places. Only return **ALLOW** after verifying all conditions; unknown states or sensitive errors must result in controlled denial.

### Step 6. Write Tests Assuming Full Implementation Knowledge

Use direct test clients rather than the UI alone; supply real IDs of out-of-scope resources, call "internal" endpoints with unprivileged identities, inject spoofed/duplicate events in test environments, pass invalid tokens, and assume schema knowledge. Verify **data state and side effects**, not only HTTP status codes.

### Step 7. Review Residual Risk and Operationalize

Evaluate shared dependencies, compromise blast radius of credentials, policy-service latency/availability, manual grants, logging, anomaly detection, and revocation speed. Integrate checks into pipelines and re-evaluate whenever adding endpoints, services, vendors, privileges, or data types.

## 14. Test Matrix: Implementation Known, Permissions Still Enforced

| Code | Test Scenario | What Must Be Proven |
| --- | --- | --- |
| `OD-01` | Valid user accesses their own resource | Authorized functionality continues working. |
| `OD-02` | User knows another user's resource ID | Denied by object-level authorization, independent of ID unpredictability. |
| `OD-03` | User directly calls a leaked "internal" route | Action is not executed without matching identity/role/scope. |
| `OD-04` | Client spoofs `is_admin=true`, `tenant_id`, or `approved=true` | Server never treats self-asserted claims as proof of authority. |
| `OD-05` | Worker knows full schema and tries reading out-of-scope data with its credential | IAM/DB/storage denies and logs properly. |
| `OD-06` | Private resource has legacy/GraphQL/export download paths | Every path enforces equivalent policy. |
| `OD-07` | Forged request with invalid signature/audience/expired token | Rejected without skipping verification. |
| `OD-08` | Adversary knows encryption algorithm but lacks the key | Cannot decrypt or forge valid messages within the chosen threat model. |
| `OD-09` | KMS/policy engine unresponsive | No plaintext fallback or speculative allow. |
| `OD-10` | Properly scoped signed URL past expiration | Operation no longer permitted under the designed mechanism. |
| `OD-11` | Actor knows event name and injects a fake event onto the queue | Worker verifies source, job, permissions, and state before side effects. |
| `OD-12` | Maker knows approval workflow details and calls approve endpoint | Cannot self-approve or skip states. |
| `OD-13` | Read-only credential leaks; actor tries to delete or grant permissions | Privilege boundaries block out-of-scope operations. |
| `OD-14` | Submit test data containing dummy tokens and inspect logs | Logs and traces do not store credentials improperly. |
| `OD-15` | New deployment from template after publishing the design | Secure defaults hold; no unauthorized public routes or buckets created. |

**Note on cryptographic testing:** you cannot "prove absolute security" from a few failed decryption attempts. Evidence must rest on appropriate algorithms and modes, threat model analysis, proper library usage, nonce/key management, and implementation checks. Likewise, passing a set of negative tests does not guarantee all BOLA bugs are gone; every data-access path must be evaluated.

## 15. Practice Exercise: Certificate Issuance and Result Download System

A learning system has `Certificate API`, `Credential Service`, `Object Storage`, and `Delivery Worker`. Certificates can be private or intentionally made public by learner choice. Current design:

- Backend serves certificate downloads at `/private-certs/{random_id}` with no authorization because "IDs are unguessable."
- The mobile app embeds a shared API key to call `/internal/issue-certificate`.
- Certificate QR codes contain all personal data encoded in Base64.
- Signature verification uses an unreviewed custom algorithm, with the signing key inside the container image.
- `Delivery Worker` has permissions to create, modify, and delete all certificates and read all secrets.
- The UI hides the "Issue" button for incomplete learners, but the API trusts `completed=true` from the client.
- When Credential Service is unresponsive, the API self-issues certificates in "compatibility" mode.

**Tasks:**

1. Identify at least six places where the design relies on implementation secrecy, hidden endpoint names, or exposed credentials.
2. Distinguish legitimate secrets needing management from mechanism details that can be public while remaining safe.
3. Propose two security objectives: one for issuance, one for certificate download or verification.
4. Draw at least three trust boundaries and identify enforcement points.
5. Write three negative tests, one failure test, and one test for intentional public certificate sharing.
6. Explain why changing sequential IDs to UUIDs **does not by itself fix** unauthorized access.

### Suggested Answers

| Issue | Appropriate Improvement | Verification Evidence |
| --- | --- | --- |
| Relying solely on `random_id` | Private resources require owner/tenant authorization or intentionally issued capabilities | User A knowing B's ID still cannot download private certificates. |
| Admin API key in mobile app | Never ship master credentials to clients; issuance API verifies identity and business state server-side | Modified client requests cannot self-issue certificates. |
| Personal data in Base64 QR | Include only minimal reference/verification ID or learner-approved content; protect underlying data | QR scanners see nothing beyond defined public scope. |
| Custom signature, key in image | Use a reviewed signing/attestation mechanism; keep keys in a key manager with minimal IAM | Unprivileged identities cannot sign; key rotation workflow exists. |
| Over-privileged worker | Dedicated workload identity scoped only to consume jobs and send notifications | Worker cannot sign/alter certificates or read unrelated secrets. |
| UI-only `completed=true` check | Read enrollment/completion from trusted server source and verify at issuance | Requests spoofing `completed` are rejected. |
| Unchecked fallback | Fail securely when status source is unavailable | Credential Service timeout creates no invalid certificates. |

**Issuance objective:** only authorized backend components may issue certificates after verifying completion and required approval conditions; knowing endpoint names, algorithms, and parameters must not enable self-issuance.

**Download objective:** private certificates are viewable only by authorized actors or valid capabilities; intentionally public certificates can be verified via limited information without exposing unauthorized personal data.

**Negative tests:** another user fetches a private certificate using its exact ID; client sends `completed=true` before completion; Delivery Worker attempts to use its credentials to sign a certificate. **Failure test:** completion verification source times out—no new certificate issued. **Positive test:** eligible learner receives a certificate, and when opting to publish approved fields, the public verification path displays only permitted content.

All tests must inspect the database, object storage, KMS permissions, and logs so no hidden side effects or disclosures occur outside the direct API response.

## 16. Open Design Review Checklist

- [ ] Security objectives describe permitted/forbidden behavior, not technology names or implementation secrecy.
- [ ] The architecture remains secure when an actor knows endpoints, message schemas, algorithms, and data flows.
- [ ] Hard-to-guess URLs, long IDs, private function names, or hidden UI elements are never used as the sole authorization check.
- [ ] Identity, tenant, ownership, and resource state are verified from authoritative sources, never client-asserted claims.
- [ ] Every path capable of reading or modifying sensitive data enforces authorization, including exports, queues, workers, and admin/legacy endpoints.
- [ ] True secrets (keys/tokens/passwords) follow proper lifecycle management and do not live in client code, images, logs, or public docs.
- [ ] Cryptography and token validation use vetted mechanisms/libraries and verify peers, signatures, scope, and expiry.
- [ ] New resources have secure defaults, least-privilege workload permissions, and fail-secure behavior when verification sources are missing.
- [ ] Auxiliary controls like network segmentation, WAF, encrypted storage, or unpublicized routes are not treated as replacements for business AuthZ.
- [ ] Trust boundaries and shared failure modes are documented so multiple layers do not trust the same spoofable data.
- [ ] Positive, negative, and failure tests exist under the assumption the actor knows implementation details and exact IDs.
- [ ] Auditing, observability, and documentation support review without exposing credentials or unnecessary personal data.
- [ ] Credential compromise scenarios are addressed: scope, lifetime, revocation, rotation, and blast radius.
- [ ] Architectural changes, new endpoints, clients, jobs, or partners undergo re-evaluation before deployment.

**Conclusion:** Open design is not a call to publish every detail of a system. It is putting **the correctness of security controls** above implementation secrecy: algorithms, endpoints, or diagrams may be known, yet an actor still cannot bypass authentication, authorization, resource boundaries, approval workflows, and key controls. Designing under this assumption from the start reduces reliance on fragile secrets, shrinks the attack surface, and provides a solid basis for evaluating architecture securely before deployment.
