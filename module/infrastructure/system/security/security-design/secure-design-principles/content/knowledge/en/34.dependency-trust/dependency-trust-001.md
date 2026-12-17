# Trusted Components in Design

> **Chapter:** Dependency trust  
> **Topic:** Trusted Components in Design  
> **Scope:** Security Design — Secure Design Principles. Designing systems with least privilege, secure defaults, defense in depth, fail-secure error handling, identifying trust boundaries, reducing attack surface, and evaluating architectural decisions before deployment.

## Learning Objectives

After this lesson, learners can:

1. Explain **trusted component**, **trust boundary**, **trust anchor**, and **trusted computing base (TCB)**, and distinguish between being granted trust and actually being trustworthy.
2. Identify components whose correctness is a precondition for maintaining a security property.
3. Analyze trust relationships across the frontend, gateway, identity provider, policy engine, business services, data stores, KMS, release pipeline, and third-party services.
4. Restrict privileges, data access, and policy-modification capabilities of trusted components to reduce the blast radius when an incident occurs.
5. Design verification of workload, artifact, and message identity and integrity across trust boundaries.
6. Apply complete mediation, secure defaults, defense in depth, and fail-secure behavior in synchronous and asynchronous flows and when dependencies are unavailable.
7. Establish testing requirements, monitoring, update procedures, trust revocation, and an architecture review checklist.
8. Practice making decisions about trusted components on a multi-tenant SaaS platform.

## 1. What Is a Trusted Component?

A **trusted component** is a component in which the architecture **places trust to perform a security-relevant role**. If that component is flawed, compromised, or behaves outside its assumptions, one or more security objectives may no longer be guaranteed.

For example, an API delegates user identification to an identity provider (IdP). When the API accepts a valid token from the IdP, it trusts a set of attributes asserted by the IdP. If the IdP is compromised and issues unauthorized tokens, the API may grant access to the wrong principal. The IdP is therefore a critical link in the trust chain for identity authenticity.

Similarly:

- A **policy engine** is trusted to return authorization decisions according to the active policy.
- A **KMS/HSM** is trusted within the scope of protecting, managing, or performing operations with cryptographic keys.
- A **database** is trusted to preserve certain properties regarding transactions and committed data.
- An **artifact registry and CI/CD pipeline** may be trusted to publish the right approved image or package.
- A **service mesh / API gateway** may be trusted for a set of functions such as service-to-service authentication, rate limiting, or ingress controls.

Note this critical distinction:

> **Being trusted in a design does not mean being proven completely secure.** It means the architecture currently depends on that component's behavior for a specific security outcome.

Therefore, the design question must shift from "Do we trust this library or service?" to:

**"Which property are we trusting this component to uphold, based on what evidence, with how much authority, at which boundary, and what happens if that assumption is wrong?"**

### 1.1. Trusted vs. Trustworthy

| Term | Meaning in Architecture Review |
|---|---|
| **Trusted** | The architecture delegates a security responsibility or authority to the component. |
| **Trustworthy** | There is evidence and characteristics supporting that trust at the required level: design, testing, protection, operations, and assessment. |
| **Verified** | A property or condition has been checked within a defined scope, point in time, and method. |
| **Authorized** | The component is permitted by policy to perform a specific action on a specific resource. |
| **Healthy/available** | The component is operational or returning responses; this does not itself prove identity, integrity, or authorization. |

A service consistently returning HTTP 200 may be **available** yet completely **unauthorized** to read another tenant's data. A validly signed artifact may be confirmed as coming from a known pipeline, yet the signature does not prove the source code is free of vulnerabilities. A well-known vendor may have strong operational capabilities, yet you must still restrict what it is allowed to do within your system.

## 2. Trusted Components as Part of a Trust Model

To design securely, three layers must be examined:

1. **Assumptions:** What does the system assume must hold true?
2. **Delegation of authority:** Which components have the ability to make that true or false?
3. **Evidence:** How are assumptions verified at design time, at runtime, and after an incident?

For example, the assumption "no user of T1 can read documents of T2" depends on:

- The identity service verifying the principal and tenant membership.
- The API retrieving the right resource scoped to the tenant.
- The authorization service checking the action on the actual resource.
- The database or data layer enforcing query constraints and permissions where applicable.
- Admin, batch, and worker paths not bypassing checks.
- Deployment configuration not exposing a direct access path that violates policy.

If every service assumes "I trust the request was already checked elsewhere" without clear agreements and boundaries, the trust chain easily breaks.

### 2.1. Trust Is Always Scoped

Never mark a dependency as `trusted = true` for everything. A service may be trusted to:

- Verify the validity of a token.
- Provide operational timestamps.
- Return permission information within a tenant.
- Store transactions with specific transactional guarantees.
- Publish artifacts from a controlled process.

From that, it **does not follow** that the service is allowed to read all documents, sign any artifact, alter policies, or mint administrative identities.

A trust relationship should be written according to this template:

~~~text
Consumer: report-api
Provider: identity-service
Trusted assertion: authenticated subject_id and authentication context
Proof: verified signed token with issuer/audience/expiry checks
Scope: production tenant access only
Not delegated: permission to export any report
Failure: reject unauthenticated request
Review owner: Identity + Security
~~~

Here `identity-service` supports **authentication**, while `report-api` or policy enforcement must still perform **resource-level authorization**.

## 3. Trusted Computing Base (TCB)

The **Trusted Computing Base (TCB)** is the set of hardware, firmware, software components, and protection mechanisms whose correct behavior is necessary to enforce a security policy or uphold a defined security property.

There is no single absolute TCB list for all systems. The set of components depends on the **property to be protected** and the **boundaries of the analysis model**.

Examples:

| Security Property | Components That May Belong to the Relevant TCB |
|---|---|
| Only authenticated users may use the API | IdP, token verifier, signing key management, trust anchor configuration. |
| Only tenant members may view reports | Authorization layer, data query layer, policy state, membership source. |
| Data encryption keys are not exposed | KMS/HSM, key-invocation authorization, OS/runtime within the threat scope. |
| Deployed images come from a valid release process | Source control permissions, build pipeline, signing identity, registry, verifier/deployment policy. |
| Audit evidence cannot be altered by an application account | Audit writer, storage controls, IAM, retention policy, key governance system, and independent processes. |

A dependency being inside the TCB for one property does not mean every feature of that dependency is trustworthy. Designing a **small, narrowly privileged, inspectable TCB** reduces the number of places where a single flaw can break policy.

### 3.1. Properties of a Reference Monitor

An access control point can be viewed under the **reference monitor** model with three classic objectives:

1. **Complete mediation:** every access within the protected scope is checked; there are no bypass paths.
2. **Tamper resistance:** controlled subjects cannot arbitrarily modify or disable the mechanism.
3. **Verifiability / small enough to analyze:** the mechanism is clear enough to be reviewed, tested, and evaluated for correctness.

For example, an API that only hides the "Delete" button on the frontend does not achieve complete mediation. If a user calls the delete endpoint directly and the backend does not check permissions, the protection mechanism is bypassed.

### 3.2. Taking "Smaller TCB Is Better" Practically

Minimizing the TCB **does not necessarily mean reducing the number of packages on disk**. The goal is to reduce the number of components whose compromise can directly violate a security property.

For example, a chart-rendering library should not hold JWT signing keys, should not have permission to modify policies, and should not have database access. In that case, a vulnerability in the charting library still needs to be addressed, but narrow privileges limit its impact.

## 4. Trust Boundaries and Data Flows

A **trust boundary** is the boundary between domains that have different assumptions, privileges, or levels of control. Data crossing a boundary must be validated appropriately for its purpose.

~~~mermaid
flowchart LR
    C["Untrusted Browser"] --> G["Edge / Gateway"]
    G --> A["Business API"]
    A --> P["Policy service"]
    A --> D[("Business database")]
    A --> Q["Queue"]
    Q --> W["Worker"]
    W --> S[("Object storage")]
    I["Identity provider"] --> A
    K["KMS / Key service"] --> A
    CI["CI/CD + Artifact registry"] --> DEP["Deployment control"]
    DEP --> A
    DEP --> W
~~~

The lines above do not imply that all components automatically belong to the same trust domain. Each arrow must be examined: which side controls the transmitted data, which mechanism verifies the source, which decisions are delegated, and which security objectives depend on it.

### 4.1. Checks at Boundaries

| Boundary | Inputs Not Trusted by Default | Controls to Consider |
|---|---|---|
| Browser → API | `user_id`, role, tenant, self-declared headers, payload. | Authentication, schema validation, resource-level authorization. |
| API → IdP | Returned claims/tokens or tokens from the client. | Signature, issuer, audience, expiry, key rotation, algorithm and token-type policy. |
| API → policy service | Principal, action, resource, policy decision. | Service authentication, policy binding, versioning, request integrity. |
| API → queue → worker | Job payload, initiator, permissions granted at an earlier time. | Workload identity, capability scope, replay protection, reauthorization when needed. |
| Service → database | SQL/queries, tenant selector, transaction context. | Parameterized queries, least-privilege DB permissions, tenant isolation and constraints. |
| Build → registry → deploy | Image, digest, provenance metadata, and deploy permissions. | Signature/provenance verification, allowlisted source, policy enforcement. |
| Service → KMS | Encryption/decryption requests and key identifier. | Key-level Authn/Authz, purpose, network boundary, audit, and quotas. |
| Service → third party | Requests or webhooks from the vendor. | Endpoint verification, message authentication, data scope, timeouts, replay controls. |

**Claiming to be internal is not proof of trustworthiness.** A service running inside a private VPC or cluster can still be exploited or misconfigured.

## 5. When Is a Component Permitted to Be Trusted?

Trust decisions should be based on **capability, evidence, privilege level, and the consequences of failure**, rather than an "official" label, vendor name, or open/closed source status.

### 5.1. Mandatory Questions

- Which security function does the component fulfill?
- Is there an option to reduce the number of properties we must trust it for?
- Who owns the source code, artifacts, configuration, and operational permissions?
- How is the component's identity verified at build, deploy, and runtime?
- Which resources can the component read/write? Does it hold broad administrative privileges?
- Are there mechanisms for verifying behavior, auditing, updating, and revoking privileges?
- When it fails or is compromised, what can the system still protect?
- What transitive dependencies does that component trust?
- What signals indicate that a trust assumption has been violated?

### 5.2. Evaluation Matrix

| Criterion | Required Evidence | Signals Requiring Further Review |
|---|---|---|
| Identity | Verified workload identity/certificate; managed identity issuer. | Trusting hostname, IP, or plain headers alone. |
| Software integrity | Artifact digest/provenance and verification at deployment. | Automatically running artifacts of unknown origin or uncontrolled mutable tags. |
| Authorization | Permissions by action/resource/tenant; clear duration and scope. | Service account with system-wide admin privileges. |
| Isolation | Process, container, network, tenant, and data separation. | A single service flaw can read all customer data. |
| Change management | Review, approval, rollout, rollback, and audit. | Changing policy/keys/production through untraceable actions. |
| Dependency governance | Inventory, source, version, update process, and vulnerability response. | Unowned dependencies or uncontrolled auto-updates. |
| Failure behavior | Timeout, fallback, retry, circuit breaker, and fail-secure state. | Bypassing authentication/authorization when a dependency fails. |
| Observability | Security events, integrity signals, source health, investigation support. | Inability to detect if a component was replaced or disconnected. |

Do not turn the matrix into a "trusted 95/100" score that bypasses scrutiny. Critical factors such as the ability to spoof identity or sign tokens can be absolute blockers.

## 6. Least Privilege for Trusted Components

The more privilege a component is trusted with, the greater the impact if it is compromised. **Least privilege** is therefore vital even for highly trusted components.

For example, a service that sends email notifications of learning outcomes only needs permission to send templated notifications to verified addresses; it typically does not need:

- Permission to read all learning materials.
- Permission to modify user roles.
- Access to authentication token signing keys.
- Permission to view system-wide audit history.
- Permission to change firewall or deployment configurations.

### 6.1. Dimensions of Privilege Restriction

| Privilege Dimension | Appropriate Restriction |
|---|---|
| Subject | Only the specific workload identity is permitted to execute the action. |
| Action | Read, append, update, delete, decrypt, and sign are separated by need. |
| Resource | Specific key, bucket, database, tenant, API, or file. |
| Time | Short-lived credentials, temporary permissions, automatic expiration. |
| Environment | Test cannot access production secrets or production storage. |
| Network | Only required outbound destinations. |
| Data | Only the fields/rows/resources needed for the purpose. |
| Delegation | Only permitted to act on behalf of a user within granted actions/scopes. |

### 6.2. Blast Radius

**Blast radius** is the scope of consequences when a component fails or is compromised. If a log collector has database read permissions and uses cloud admin credentials, losing control of the collector can affect data and infrastructure far beyond observability.

Reduce blast radius by:

1. Separating workload identities and environments.
2. Separating access to keys, databases, audit storage, and CI/CD.
3. Managing secrets according to need and lifecycle.
4. Restricting network egress/ingress and API call permissions.
5. Avoiding shared admin tokens across multiple services.
6. Having fast credential revocation/rotation mechanisms with recovery plans.
7. Testing permissions via denied actions, not merely configuration on paper.

## 7. An Identity Provider Is a Trusted Component, Not a Policy Engine

An IdP is trusted to authenticate principals or issue claims per configuration; it does not automatically hold authority to grant access to every business resource.

### 7.1. Token Verification Chain

An API receives a bearer token and must verify the appropriate conditions:

- Signature using an accepted algorithm and the proper key.
- Issuer matching an issuer trusted by the API.
- Audience matching the receiving resource or application.
- Expiry, not-before, and appropriate time constraints.
- Token type/scopes and claims required for the purpose.
- Key rotation and revocation/session invalidation procedures aligned with the threat model.
- Tenant, membership, and resource permissions **from a trusted source at the appropriate time**.

**Decoding a JWT does not mean validating the JWT.** Nor should you trust role information sent directly by the client in the request body or headers.

### 7.2. Incorrect vs. Correct Example

Insecure:

~~~python
def export_report(request):
    actor = request.json["user_id"]
    tenant = request.headers["X-Tenant-Id"]
    if request.json["is_admin"]:
        return storage.export(tenant, request.json["report_id"])
~~~

Here every datum used to grant access resides in a client-controlled request.

Better design thinking:

~~~python
# Illustrative pseudocode: auth, policy, and DB functions must be implemented separately.
def export_report(request):
    principal = verify_authentication(request)
    report = load_report_scoped_to_tenant(
        report_id=request.path_report_id,
        tenant_id=principal.tenant_id,
    )
    if report is None:
        raise NotFound()

    decision = authorize(
        principal=principal,
        action="report.export",
        resource=report,
    )
    if not decision.allowed:
        record_security_decision(principal, report, decision)
        raise Forbidden()

    return create_export_job(
        initiated_by=principal.id,
        tenant_id=principal.tenant_id,
        report_id=report.id,
    )
~~~

**Trusted identity does not replace resource authorization.** Even a validly signed token does not permit bypassing tenant isolation or current policy state.

## 8. Trust in Gateways and Its Limits

An API gateway or service mesh can handle TLS, mTLS, edge authentication, routing, and rate limiting. However, you must define **which assertions** downstream components trust and how to prevent client spoofing.

A common mistake:

~~~text
Client:
  GET /admin/action
  X-Authenticated-User: admin

Backend:
  trust X-Authenticated-User header -> allow
~~~

If the client can reach the backend directly or the gateway fails to strip/overwrite the header, the user can self-assert an admin identity.

### 8.1. Mitigations

- The gateway strips or overwrites client-supplied identity headers.
- The backend accepts connections only from protected paths, accompanied by appropriate workload authentication.
- A mechanism verifies user context forwarded from the gateway, such as an audience/scope-restricted internal token when needed.
- The backend checks authorization on the actual resource; the gateway does not know all business state.
- Test for bypasses via direct service URLs, internal load balancers, job runners, and admin endpoints.
- When the gateway or identity bridge fails, the backend must not infer a valid principal on its own.

**mTLS proves workload identity within the configured PKI**, not that the workload is authorized to do everything. Authorization must still rely on identity, action, and resource.

## 9. Policy Engine and Complete Mediation

A policy engine can be a trusted component because multiple services depend on its allow/deny decisions. However, a policy engine is secure only if:

1. It receives trusted sources for principal/resource/action.
2. Policies and input data are the right version and context.
3. All relevant execution paths check authorization.
4. Decisions cannot be modified by clients or intermediary services.
5. Deny, error, and unknown outcomes are handled safely.

### 9.1. Decision Is Not Execution

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as Business API
    participant P as Policy engine
    participant D as Database
    participant X as Audit outbox
    U->>A: Request change role
    A->>P: Check actor + resource + action
    P-->>A: allow / deny / error
    alt allow
        A->>D: Commit role change
        A->>X: Record durable audit with transaction
        A-->>U: Applied after commit
    else deny or invalid decision
        A-->>U: Denied / not applied
    end
~~~

The diagram emphasizes the concept, while the transactional outbox must sit within the appropriate commit boundary when atomicity is required. Do not report success merely because the policy engine returned `allow`; execution must also be verified.

### 9.2. When the Policy Engine Is Unavailable

| Operation | Secure Behavior to Define |
|---|---|
| Accessing unverified sensitive data | Deny or defer; do not default to allow. |
| Changing roles, keys, or policies | Do not commit if required authorization cannot be determined. |
| Reading public resources by explicit definition | May continue under a defined public policy, not by relying on policy engine failure. |
| Tasks requiring special availability | Only use valid cached decisions/capabilities per pre-approved design with bounded scope, duration, and revocation conditions. |

**Fail secure does not mean shutting down the entire system whenever a metric fails.** What must be avoided is transitioning from "unable to verify" to "permitted" outside policy.

### 9.3. Authorization Caches Are Also a Trusted Dependency

A policy cache can become stale after permissions are revoked. TTL, consistency, and re-verification cases must be defined. An administrative action or sensitive data export may require a fresher decision than a low-risk read. Evaluate the risk of stale allows and cache invalidation strategies.

## 10. Dependency Trust in Service-to-Service Communication

One service calling another does not inherently form a valid authorization chain. Distinguish:

- **Caller identity:** which service originated the request.
- **End-user identity:** which user initiated the business action.
- **Executor identity:** which service performs the side effect.
- **Delegation:** whether the service is permitted to act on behalf of the user and in what scope.
- **Resource authorization:** permissions on the actual resource.

For instance, an API creates a data export job, and a worker executes it 20 minutes later. Knowing the request came from the API is not sufficient to prove the user is still authorized to export when the job runs.

### 10.1. Three Models to Consider

| Model | How It Works | Risks to Control |
|---|---|---|
| Worker rechecks policy | At execution time, the worker fetches trusted job data and reauthorizes. | Policies may change; jobs created prior to revocation must be handled. |
| Scoped capability | The job carries a signed/bound capability specifying action, scope, and expiration. | Must prevent replay and over-scoped grants; protect the signing authority. |
| Recorded delegation/approval | The job carries an approval/reference, and the worker verifies it is still valid. | Must verify approval source, version, and revocation rights. |

There is no single model for all workflows. For sensitive exports, explicitly specify **whether permissions are evaluated at request creation time, at execution time, or both**.

### 10.2. Do Not Blindly Trust the Message Queue

A queue may guarantee delivery and routing per configuration, yet the payload remains data that could be forged by a compromised producer. Workers should validate the source, action, tenant, idempotency key, job state, and execution scope. The system should control publish/consume permissions per topic and prevent unrelated services from enqueuing administrative jobs.

## 11. Third-Party Libraries and Packages

Dependency trust is not limited to network services. A library running inside the application process can inherit **all privileges of that process** if not isolated: reading environment variables, accessing files, memory, network, and secrets within the runtime scope.

### 11.1. Why Popular Dependencies Still Need Review

- A package or maintainer account may be compromised.
- A version may contain an undiscovered vulnerability.
- Transitive dependencies may change unexpectedly.
- Install/build scripts may execute code in the CI environment.
- Similar package names can lead to dependency confusion or typosquatting.
- A legitimate dependency may request overly broad privileges relative to its purpose.

**Public availability, high download counts, or a compatible license do not prove a package is secure.** They are only part of the selection context.

### 11.2. Design and Operational Controls

| Stage | Control |
|---|---|
| Selection | Determine necessity, impact if compromised, maintenance policy, and origin. |
| Declaration | Pin versions via manifests/lockfiles per ecosystem; avoid ambiguous tags. |
| Retrieval | Approved registries, integrity verification per ecosystem mechanisms. |
| Build | Restrict network/secret access for install scripts and build jobs. |
| Analysis | Inventory/SBOM, vulnerability and risk assessment in actual usage context. |
| Release | Appropriate artifact provenance/signing and verification at deployment. |
| Operations | Monitor changes, update safely, rollback, and recover. |
| Removal | Remove unused or unmaintained dependencies. |

An SBOM is an **inventory of components**, useful for determining blast radius when a vulnerability advisory is published; by itself it does not prove all components are safe. A lockfile helps make dependency resolution repeatable, but it does not guarantee the code has been security-verified.

### 11.3. Reducing Build and Runtime Privileges

A UI rendering package should not have production database permissions. A CI job does not need to read production token signing keys. Where possible, build in isolated environments using short-lived credentials. For plugins capable of executing arbitrary code, consider sandboxing, permission manifests, and network/filesystem restrictions.

## 12. The Software Supply Chain as a Trust Chain

Trust in an artifact does not begin when a container starts. It involves multiple links:

~~~mermaid
flowchart LR
    DEV["Developer identity"] --> SRC["Source repository"]
    SRC --> BUILD["Build runner"]
    DEP["Dependencies"] --> BUILD
    BUILD --> ART["Artifact + provenance"]
    ART --> REG["Registry"]
    REG --> V["Deployment verifier"]
    V --> RUN["Runtime workload"]
    POL["Release policy"] --> V
~~~

For each link, you must know who is permitted to modify it, how identity is verified, and what the consumer checks.

### 12.1. Limits of Signatures

A digital signature on an artifact can prove that the artifact was signed by the corresponding key and has not been altered since signing, provided the verification process and key are trusted. It **does not by itself prove**:

- The source code has no vulnerabilities.
- The signer reviewed the business logic.
- The build environment was not compromised.
- Package dependencies contain no malicious code.
- The artifact is authorized to run in every tenant or environment.

Therefore, additional policy is needed: **who is authorized to sign, from which repository/branch it was built, which pipeline is accepted, and which version/digest is permitted for deployment**.

### 12.2. Immutability at Deployment

Using image digests or immutable artifact identifiers identifies the exact bytes. Tags such as `latest` can change contents over time. Verify provenance/digest at the deployment boundary, manage exceptions, and maintain a rollback procedure to an approved artifact.

A signed artifact built from the wrong source/branch or for the wrong environment may still violate release policy.

## 13. Trust Anchors, PKI, and Key Management

A **trust anchor** is a starting point that a system explicitly accepts to verify a trust chain—for example, a root certificate in a trust store or a token issuer's public key configured as trusted.

Trust anchors are critical security assumptions: if a root CA or signing key is compromised, many downstream assertions may be invalidated.

### 13.1. Questions to Answer

- Which roots/keys are in the trust store and who can modify them?
- Are issuer/audience/hostname/usage constraints enforced?
- Are chain, expiry, key usage, and protocol constraints checked?
- Are there rotation/revocation policies and procedures for handling expired certificates?
- Is there a mechanism to remove a compromised anchor from the system?
- Where are private keys stored, who can use them, and is usage audited?
- Through what process are workloads issued credentials, and how long do those credentials live?

### 13.2. Within What Scope Is a KMS/HSM Trusted?

A KMS or HSM can provide controlled key custody and cryptographic operations. Still, security requires coordination:

1. IAM controls who can invoke key operations.
2. Policies restrict context, purpose, and environment.
3. Applications do not inadvertently log plaintext or secrets.
4. Network, runtime, and caller identity are protected.
5. Rotation, disabling, recovery, auditing, and monitoring are in place.
6. Risks when the key service is unavailable are accounted for.

A KMS can protect key material very well, yet if a service account is granted overly broad decrypt permissions, compromising that service can still result in data disclosure.

## 14. Hardware, Boot Chain, and Attestation

In systems with high assurance requirements, hardware, firmware, and the boot process may also form part of the trust chain. Key concepts include:

- **Root of trust:** foundational mechanisms trusted by the system to initiate measurement/verification of a chain.
- **Secure/verified boot:** mechanisms that verify boot components against policy, restricting execution of invalid images.
- **Measured boot:** recording measurements of components in the boot chain for later evaluation.
- **Remote attestation:** providing evidence from the runtime environment to a verifier under a specific model.

These measures help assess the runtime environment but **do not by themselves prove all application logic is secure**. Attestation has scope, assumptions, a threat model, and limits: verifiers, root keys, result acceptance policies, side-channel risks, and lifecycle all require consideration.

There is no need to apply TEEs or attestation to every web service. Introduce this complexity only when risk objectives and asset sensitivity warrant it.

## 15. External Services and SaaS as Dependency Trust

A system may depend on external email, payment, search, analytics, mapping, authentication, or storage services. These typically lie outside direct administrative control.

### 15.1. Do Not Grant Permissions Based on Vendor Reputation

Before integrating, determine:

- What data leaves the system and for what purpose?
- What rights does the vendor have to store, process, copy, or forward that data?
- What credentials are used; can they be scoped and revoked?
- Does the API enforce strong authentication, request limits, and schema-validated responses?
- How are downtime, rate limits, timeouts, duplicate callbacks, and API changes handled?
- Are storage region controls, retention limits, and vendor staff access controls required?
- If the third party is compromised, what is the blast radius on internal systems?

### 15.2. Trust Boundaries at Webhooks

An incoming webhook to an API must be treated as **data from another system**. A secure implementation needs:

1. Verification of the signature/HMAC or protocol-supported authentication method.
2. Binding the signature to the raw payload and the correct version/secret information.
3. Checking timestamp, nonce, or event ID to mitigate replay per policy.
4. Schema parsing with length and data-type limits.
5. Looking up or reconciling business state from a trusted source when needed.
6. Idempotent handling because the sender may retry.
7. Never using fields such as `actor_role` or `is_paid` in the payload as the sole decision basis without required business guarantees.

A vendor signature proves the message originated from a holder of the key, **not necessarily that its contents are authorized to bypass internal policies**.

## 16. DNS, Networking, and Service Discovery: What Must Not Be Inferred

A hostname resolving to an IP address or a service running inside a private network does not mean the caller is authenticated or authorized.

- DNS helps locate endpoints; appropriate endpoint verification mechanisms such as TLS hostname verification and trust anchors are still required when connecting.
- IP allowlists can reduce exposure, but they do not replace authentication and authorization, especially in dynamic environments.
- A Kubernetes namespace, VPC, or subnet is an administrative/network boundary and **does not automatically guarantee tenant isolation** at the application layer.
- Sidecars and mesh proxies can authenticate workloads, yet routing, bypass paths, and policy configurations must still be verified.
- Service discovery does not ensure a component holds execution permissions merely because it is reachable.

### 16.1. Contextual Zero Trust

In zero-trust thinking, authority is never granted merely because the origin resides on a network labeled "internal." Each request or session should be evaluated based on identity, permissions, device/workload posture, and appropriate context. This does not mean prompting a dialog for every packet; rather, it means designing effective, consistent control points and authorization mechanisms.

## 17. Decisions That Must Not Be Delegated to the Wrong Component

One of the greatest risks is **trust expansion**: a component trusted for task A is gradually given tasks B and C without review.

| Component | May Be Trusted For | Should Not Be Trusted by Default For |
|---|---|---|
| Frontend | Presenting options and UI state. | Deciding whether a user has administrative privileges. |
| API gateway | Edge TLS, routing, rate limiting, edge authentication. | Deciding all resource permissions known only to domain services. |
| Identity provider | Authenticating identity and issuing appropriate claims. | Deciding permissions to delete specific documents across all apps. |
| Queue | Delivering messages per configured mechanisms. | Proving job contents remain validly authorized. |
| Policy engine | Evaluating policy within a defined scope. | Proving a transaction committed or data was exported. |
| Artifact signer | Validating a signature using a trusted key. | Proving code was thoroughly tested and is bug-free. |
| KMS | Protecting and executing authorized key operations. | Preventing a service with broad decrypt rights from misusing the result. |
| Monitoring agent | Collecting signals and system health. | Holding full rights to modify production data or policies. |
| External webhook | Delivering events attested by the sender. | Minting permissions on internal resources without policy checks. |

This applies **separation of duties** to architecture: segregating decisions and authorities whose combination could lead to security violations.

## 18. Trust Chain in a Multi-Tenant System

**Scenario:** An enterprise learning platform serves tenants T9 and T12. Users can export progress reports; a background worker generates files and delivers links to object storage. The system uses an external IdP and a policy service.

### 18.1. Normal Flow

~~~mermaid
sequenceDiagram
    participant U as User
    participant API as Report API
    participant I as Identity verifier
    participant P as Policy
    participant DB as Tenant DB
    participant Q as Queue
    participant W as Worker
    participant S as Storage
    U->>API: Export report T9
    API->>I: Verify identity and token claims
    I-->>API: Principal U42 / tenant scope
    API->>DB: Load report scoped to T9
    DB-->>API: Resource report R7
    API->>P: Check action + principal + R7
    P-->>API: Allow / Deny
    alt Allow
        API->>Q: Create export job scoped to T9
        Q->>W: Deliver job
        W->>P: Recheck or verify scoped capability
        W->>S: Write object in tenant-scoped location
        W-->>API: Outcome
    else Deny
        API-->>U: No export
    end
~~~

### 18.2. Questionable Assumptions

- If the IdP returns a valid token, yet the user belongs to T12, does `report-api` scope the resource to T9?
- If the backend reads the tenant from the request body, what prevents U42 from changing `tenant_id`?
- If the policy engine returns `allow` before the user's permission is revoked, is the worker allowed to execute one hour later?
- If the worker runs under a service account with access to all buckets, what prevents it from writing to another tenant?
- If object storage issues a signed URL, are its download permissions and expiration appropriate?
- If an unrelated service publishes a message to the queue, does the worker verify the source and job status?
- If the audit store fails, is the sensitive action still allowed to commit under policy?

### 18.3. Narrowing Trust

1. The identity verifier validates the token; the API derives the principal from verified context.
2. The API queries the resource with tenant scoping and checks policy against the actual resource.
3. The job stores initiator, tenant, report ID, operation ID, and policy context from a trusted source.
4. The worker verifies the job, authorization/delegation credentials, resource bounds, and state.
5. Storage has tenant-scoped permissions and paths; avoid a single overly broad bucket credential whenever feasible.
6. Access links carry only the required expiration and scope; do not log credentials or tokenized URLs.
7. Maintain audit logs for requests, decisions, jobs, and actual outcomes; monitor dependency failures.

## 19. Fail Secure and Graceful Degradation

Dependencies can always time out, suffer misconfiguration, have expired certificates, hit rate limits, or return invalid data. Failure plans must be defined **before deployment**, especially for components trusted with security decisions.

| Failing Dependency | Security Expectation | Technical Approach |
|---|---|---|
| IdP or token verifier | If principal cannot be determined, do not grant authenticated access. | Deny/defer; safe retry notice; monitor. |
| Policy engine | Do not infer `allow` when permissions cannot be verified. | Fail closed for controlled actions; bounded cache only if pre-designed. |
| KMS | Do not fall back to unapproved plaintext keys. | Buffer/defer key-dependent operations; evaluated degraded mode. |
| Artifact registry | Do not run unverified images or pull from arbitrary sources. | Retain approved versions or defer deployment. |
| External notification | Do not let email delivery failure create false success for sensitive actions. | Outbox and retry; separate business state from notification state. |
| Audit pipeline | Do not silently drop mandatory evidence. | Durable outbox, retry; for certain high-risk actions, defer or deny. |
| DNS/service discovery | Do not fail over to unauthenticated endpoints. | Circuit breaker, bounded retries, policy-driven failure. |

**Graceful degradation** is safe only when the degraded behavior has been analyzed. For example, if the system cannot send notification emails, it can still update permissions after commit and retry notification; however, if it cannot authenticate a user, it must not return private data merely to preserve availability.

### 19.1. Retries and Circuit Breakers Do Not Replace Authorization

Retries help handle transient failures but can repeat an action that already succeeded. For operations with side effects, require idempotency keys, operation state tracking, and safeguards against duplicate permission grants or charges.

A circuit breaker limits requests to a failing dependency, yet it must never flip an authorization decision to `allow`. When a circuit is open, responses must follow the defined failure policy.

## 20. Change Governance, Updates, and Trust Revocation

A component trusted today may need its trust revoked tomorrow due to key compromise, vulnerabilities, policy violations, or vendor changes.

### 20.1. Lifecycle Process

~~~mermaid
flowchart LR
    S["Select component and trust objective"] --> E["Assess evidence / risk"]
    E --> A["Grant least privilege"]
    A --> D["Deploy approved artifact"]
    D --> M["Monitor identity, integrity, behavior"]
    M --> R{"Change or risk signal?"}
    R -->|Yes| V["Review, rotate, revoke, patch"]
    V --> E
    R -->|No| M
~~~

When a component is suspected of compromise:

1. Identify policies and properties that depend on that component.
2. Contain the workload identity, credentials, keys, and accessible resources.
3. Revoke/rotate appropriate credentials without unnecessarily breaking recovery capabilities.
4. Replace the artifact/configuration with a verified version or disable the dependency.
5. Re-examine data, access permissions, audits, and business outcomes that may have been affected.
6. Investigate root cause, trust boundary gaps, and strengthen controls.
7. Record the recovery decision and accountable approver.

### 20.2. Changing Trust Anchors Is a Sensitive Change

Adding a root CA, permitting a new issuer, changing a token-signing public key, or modifying artifact-signing policy requires review commensurate with risk. A mistaken trust store change can cause the system to accept unauthorized identities or artifacts.

## 21. Observability of Trusted Components

Without observability, an organization may fail to detect when a trust chain is broken. Signals to consider include:

| Signal | Question |
|---|---|
| `authentication_verification_failures` | Are there tokens/certificates with wrong issuer, audience, expiry, or signature? |
| `authorization_decision_errors` | Is the policy service timing out, failing schema checks, or returning abnormal states? |
| `privileged_service_actions` | Is a workload using sensitive permissions beyond baseline? |
| `key_access_denied` / `key_usage` | Are there unauthorized KMS queries or out-of-scope key usage? |
| `deployment_verification_failures` | Are there images/signatures/provenance failing policy checks? |
| `dependency_version_drift` | Is runtime running the approved version/digest? |
| `queue_invalid_jobs` / `replay` | Are there jobs with wrong origin, replays, or invalid scope? |
| `cross_tenant_access_denied` | Are there signs of cross-tenant or out-of-scope resource access? |
| `trust_anchor_config_changes` | Who changed issuers, root CAs, signing policies, or keys? |
| `collector/source_missing` | Are audit/telemetry sources disabled or disrupted? |

Distinguish **mandatory security audits** from sampled debug logs/traces. Do not write access tokens, secret keys, cookies, or credentialed URLs into telemetry. Keep metric cardinality appropriate and avoid using `user_id` as a label by default.

### 21.1. Zero Alerts Does Not Prove Zero Incidents

Silence may result from disabled log sources, failed collectors, sampled data, or an attacker compromising event emission. Measure coverage, ingest latency, missing sources, and reconcile against business state.

## 22. Testing Trust Assumptions

A useful test must attempt to **break trust assumptions**, not just verify the happy path.

| Scenario | Test Method | Expected Outcome |
|---|---|---|
| Wrong token issuer | Send a token from an issuer outside the allowlist. | Reject authentication; grant no permissions. |
| Wrong token audience | Send a valid token intended for another system. | Reject; do not misaccept the token. |
| Expired token | Use a token past its validity period. | Reject per policy; log safe error code. |
| Spoofed identity header | Client sets `X-Authenticated-User=admin`. | Backend does not trust self-declared headers. |
| Gateway bypass | Call internal service directly where a technical path exists. | Blocked or enforced with equivalent checks. |
| Cross-tenant | User of T9 requests a resource of T12. | Denied, no data leaked, appropriate event logged. |
| Policy timeout | Sever connectivity to the policy engine. | Does not fail open to allow; responds fail-secure. |
| Stale authorization | Revoke role while worker/job is queued. | Handled per defined validity policy with explicit tests. |
| Queue spoofing | Unprivileged producer sends an admin job. | Publish rejected or worker refuses execution. |
| Unsigned artifact | Deploy an image lacking required evidence. | Deployment policy blocks it. |
| Signed but wrong origin | Use an image with a valid signature from a different pipeline. | Origin/attestation policy blocks it. |
| Wrong secret scope | Service uses another service's or tenant's key. | KMS denies access. |
| External webhook replay | Replay the same message. | Blocked or handled idempotently without duplicating side effects. |
| Audit pipeline outage | Disconnect collector during test. | Backlog/alert or deny audit-mandatory operations per policy. |
| Dependency compromise simulation | Assume one service is compromised in test. | Confirm blast radius matches restricted permissions. |
| Unauthorized config change | Attempt to modify trust anchor/policy using insufficient identity. | Blocked and audited. |

Tests use synthetic data in controlled environments. Inspect actual state across APIs, DBs, permissions, and audits; checking only status codes or logger calls is insufficient.

## 23. Design Scenario: Compromised Email Service

**Context:** A learning platform uses a notification service to send report-export confirmation emails. For "convenience," the notification service was granted read access to all reports, object storage access, and an API admin token to look up user names.

When the notification service is compromised, an adversary can download sensitive data, alter permissions, distribute forged links, and even modify configurations of other services. This is a failure of **trust expansion and excessive privilege**, not merely a library bug.

### 23.1. Improved Design

- The business API produces a minimized notification payload: template type, verified recipient, operation ID, and required metadata.
- The notification service only has permission to consume messages from the relevant topic and invoke the email provider within the required scope.
- Do not grant read access to the reports database or general administrative privileges.
- When URLs are needed, generate scoped, time-limited links in an authorized service; avoid logging tokenized URLs.
- Authenticate producers so arbitrary services cannot send messages impersonating the system.
- Enforce anti-replay/idempotency for send requests, rate limits, and anomaly alerts on traffic spikes.
- If the email provider fails, the business workflow retains an appropriate "processed, notification pending" state rather than opening permissions or re-exporting data.

### 23.2. Investigation Questions

- Which IAM actions were granted to the service?
- Does it have network egress to databases or KMS?
- How are production credentials stored, rotated, and audited?
- Can you determine which notifications and data were accessed?
- Can the notification service be isolated without breaking authentication/authorization for the rest of the system?

This scenario shows how a low-sensitivity component can become a dangerous entry point if granted excessive privileges.

## 24. Roles and Architectural Decisions

A trusted component needs an **owner of its trust assumptions**, not just an owner of uptime.

| Role | Responsibility |
|---|---|
| System/security architect | Define assets, TCB, trust boundaries, trust assumptions, and blast-radius controls. |
| Identity/IAM owner | Govern principals, tokens, certificates, service identities, policies, delegation, and revocation. |
| Development owner | Validate inputs, enforce tenant/resource scoping, implement fail-secure handling, and test all execution paths. |
| Platform/SRE | Manage runtime, secrets, registries, CI/CD, deployment configs, observability, and recovery. |
| Data owner | Decide read/write permissions, sensitivity classification, retention, and tenant scoping. |
| Incident response | Investigate compromises, scope impact, preserve evidence, and coordinate revocation. |
| Vendor/integration owner | Assess providers, outbound data, technical contracts, exit plans, and risk. |

### 24.1. Sample Architecture Decision Record

~~~text
Title: Trusted Components for Report API Authorization
Assets: Enterprise accounts and tenant-scoped reports
Security Property: Only valid, authorized principals may export reports

Trusted dependencies:
  - Identity issuer: issues and signs tokens per policy
  - Token verifier: checks issuer, audience, signature, expiry
  - Policy enforcement: checks action on resource and tenant
  - KMS: performs key operations within granted scope

Not delegated:
  - Frontend self-declaring roles or tenants
  - Gateway deciding all resource-level permissions
  - Worker using system-wide export privileges
  - Notification service reading the report database

Trust boundaries:
  - Client -> API
  - API -> IdP / policy / data store
  - API -> queue -> worker
  - Build -> registry -> deploy

Evidence:
  - Workload identity and TLS authentication
  - Artifact digest/provenance per release policy
  - IAM policies, auth tests, audit logs, restore tests

Failure:
  - Token/policy unverifiable => deny / defer per policy
  - KMS unavailable => no plaintext fallback
  - Audit unavailable => adhere to durable storage rules and approved behavior

Change owner: Identity + Security + Platform
Residual risks: IdP compromise, stolen signer key, stale rights, metadata leaks
Review triggers: New issuer, new signing key, new role, new runtime,
                 new vendor, cross-tenant feature or incident
~~~

An ADR should document actual choices alongside verified evidence. A single line reading "we trust vendor X" does not prove the architecture protects assets.

## 25. Trusted Component Review Checklist

- [ ] Assets and security properties to uphold are clearly defined.
- [ ] Components whose correct behavior is required to uphold those properties are listed.
- [ ] Distinctions among trusted, trustworthy, verified, authorized, and available are clear.
- [ ] Trust boundaries are mapped across client, gateway, app, IdP, policy, database, queue, worker, KMS, CI/CD, and relevant third parties.
- [ ] Each trust relationship has a purpose, proof mechanism, scope, and owner.
- [ ] The TCB is appropriately minimized; auxiliary components lack unnecessary admin privileges.
- [ ] Principal, issuer, audience, signature, expiry, and resource policies are verified per protocol.
- [ ] Client-declared actor, tenant, role, or approval fields are never trusted.
- [ ] Service-to-service communication uses workload identity and action/resource authorization.
- [ ] Queues/workers defend against forged messages, replay, stale authorization, and duplicate side effects.
- [ ] Gateways, admin APIs, batch jobs, migrations, and CLIs introduce no policy bypasses.
- [ ] Secrets and keys enforce separation of privilege; rotation, revocation, audit, and recovery plans exist.
- [ ] Packages/dependencies are governed for source, version, integrity, and risk-based updates.
- [ ] Artifact deployments verify digest/provenance/signature per applicable policy.
- [ ] Trust anchors and signing/release policies have restricted modification permissions.
- [ ] Third-party providers have minimal data/privilege scopes and outage handling plans.
- [ ] Timeouts, retries, circuit breakers, caching, and fail-secure behavior are defined for critical dependencies.
- [ ] Observability covers privilege changes, trust anchors, artifacts, and missing audit sources.
- [ ] Simulated compromises have been tested to estimate blast radius.
- [ ] Revoke/rotate, containment, rollback, and investigation plans exist.
- [ ] Residual risks and unverified assumptions are documented in architectural decisions.

## 26. Practice Exercise

**Context:** You are designing a multi-tenant SaaS for managing documents and training progress. The system uses external SSO, a gateway, a business API, a policy service, a database, a queue/worker for report exports, object storage, an email provider, and a CI/CD pipeline.

Scenario: an email service is compromised, an employee's export permission is revoked while a job remains in the queue, and the IdP rotates its token signing key. Design:

1. The list of trusted components for the property "no one can export another tenant's report."
2. Which trust boundaries require source authentication and authorization checks?
3. Least privileges for the notification service, export worker, and policy service.
4. Mechanisms to handle token issuer/key rotation while still rejecting invalid tokens.
5. Strategy for handling revoked permissions while a job is pending: reauthorization or scoped capability?
6. Artifact trust controls in the pipeline to block unapproved images.
7. When the policy engine, KMS, registry, or audit pipeline fails, which operations are deferred or denied?
8. Which events must be logged to investigate a service compromise and policy changes?
9. How to verify that a compromised service cannot use its credentials to read all tenants.
10. A plan for containment, credential revocation, and recovery when a trust anchor is compromised.

### 26.1. Solution Hints

- Define the security property first and derive the TCB: IdP/verifier, policy enforcement, membership/resource data, worker authorization, and storage scoping play clear roles.
- Every hop receiving a principal or policy decision must verify source and scope rather than trusting the client or message queue by name.
- The email service receives only the notification payload and send permission; it has no token signing keys, no access to read all reports, and no administrative rights.
- Workers use execution-time reauthorization or a capability appropriately scoped to action, tenant, report, and expiry; policy defines revocation handling.
- Runtime runs only images whose origin and integrity are verified per release policy, with a rollback path.
- Never fall back to `allow` when permissions are undetermined. Monitor queues, policy errors, key usage, and trust anchor changes.
- Test cross-tenant access via APIs, job payloads, direct storage access, and compromised-service simulations in controlled environments.

## 27. Key Takeaways

A **trusted component** is one the system relies upon to guarantee a security outcome. Every trust decision must explicitly specify **whom to trust, for what assertion, on what evidence, within what scope, and with what consequences if wrong**. Granting trust to a component does not automatically make it completely secure.

Secure architectures keep the TCB and required privileges manageable; verify identity and integrity at boundaries; enforce resource-level authorization; never expand trust solely because a service resides on an internal network or a package is popular; protect the build–deploy–runtime chain; and define fail-secure behavior when dependencies fail.

During design reviews, ask: **"If this component fails or is compromised, which policy breaks, who detects it, how far does the damage spread, and can the system revoke trust while still protecting data?"** Answering that question turns dependency trust into a verifiable architectural decision.
