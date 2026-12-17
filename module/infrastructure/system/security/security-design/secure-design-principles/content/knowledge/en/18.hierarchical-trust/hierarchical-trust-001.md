# What Is Hierarchical Trust

## Learning Objectives

After completing this lesson, you can:

- Explain **hierarchical trust** (tiered trust / chain of delegation) and the roles of **trust anchor**, **trust relationship**, **delegation**, and **trust boundary** in secure system design.
- Distinguish between **identity verification**, **integrity/provenance verification**, **authorization**, **administrative roles**, and trust levels for each decision; avoid treating "already trusted at a higher tier" as unlimited privilege.
- Illustrate **chain of trust** mechanisms in PKI/certificates, verified boot chains, and relationships among identity providers, services, and workloads.
- Describe why a chain only has value when **every delegation step is verified, properly scoped, still valid, and rooted in an appropriate trust anchor**.
- Identify risks of spoofing, over-scoped delegation, audience confusion, misconfigured anchors, overly broad inherited permissions, compromised keys, and invalidly inferred **trust transitivity**.
- Build a threat model, negative test criteria, and an architecture review checklist before deployment.

## 1. The Concept of Hierarchical Trust

**Hierarchical trust** is a way of organizing trust relationships into **levels or verification chains with a designated starting point**, in which a component is accepted because valid evidence connects it to a preconfigured source of trust.

A familiar example is a browser connecting over HTTPS to a server: the browser holds a list of **trusted root certificates** (trust anchors), validates a certificate path from the server through intermediate certificate authorities to an appropriate anchor, and then verifies other conditions such as hostname, validity period, and intended key usage. When validation succeeds, the browser has grounds to authenticate **the server within the context of the TLS session**, rather than proving that all content or operations on the server are safe.

In application architecture, similar relationships can appear across multiple layers: hardware root of trust → verified boot components → operating system → workload; identity governance organization → accepted issuer → user token → service; or organization-level administrative permission → project-scoped permission → permission to perform a single action. However, these systems **do not use the same algorithm or share the same underlying nature**. What they have in common is a **proven and bounded trust relationship**.

> **Key takeaway:** Hierarchical trust does not mean "everyone above has permission over everything below." It is a way to **prove the origin and boundaries of a trust assertion**, after which **actions, resources, and context** must still be verified against policy.

### A Simple Mental Model

Suppose a system only trusts issuer I to issue tokens for an invoicing application:

1. The system configures **issuer I** and its corresponding public keys/certificates as an accepted verification source.
2. Issuer I issues a signed token for user A with `subject=A`, `audience=billing-api`, and a defined expiration time.
3. Billing API verifies the **signature, issuer, audience, expiration, and required conditions**.
4. The API fetches metadata for invoice X from a server-controlled source and checks **whether A is permitted to read X**.
5. Only when a valid authorization decision is obtained does the API read the content or generate a download capability.

Thus, a valid token only proves that certain claims were issued by an accepted issuer **within the scope of the check**. It **does not automatically grant** permission to read every invoice, even if the issuer is considered "high-level" in the diagram.

## 2. Components of a Hierarchical Trust Relationship

| Component | Role | Review Questions |
| --- | --- | --- |
| **Trust anchor** | Initial source of trust that the system accepts via configuration or protection mechanisms | Why is this anchor accepted? Who is allowed to change it? |
| **Subject / entity** | Component to be verified: server, workload, firmware, user, key | What exact identity is being asserted? |
| **Issuer / attester / delegator** | Principal that signs, attests, or delegates to another component | Is there evidence this principal is authorized to assert this type of information? |
| **Credential / attestation** | Certificate, token, signature, measurement result, delegated privilege | Is the evidence intact, unexpired, and bound to the right target? |
| **Trust chain / path** | Chain of relationships verified back to an accepted anchor | Are there missing links or delegation scope violations? |
| **Scope / constraints** | Limits on purpose, identity, audience, action, validity window | Are constraints preserved across every step? |
| **Relying party** | Component deciding whether to trust the evidence and act on it | Does it check the right context and local policy? |
| **Trust boundary** | Where data/privilege crosses from a less-trusted zone into one requiring verification | Who performs the check, and what data cannot be trusted merely for crossing the boundary? |
| **Revocation / lifecycle** | How trust relationships are invalidated or updated | Can revoked keys/tokens/permissions continue to be used? |

**Do not confuse trust relationships with an org chart.** A senior administrator may hold tenant administration permissions without implicitly having the right to extract signing keys or alter infrastructure policies. A CA trusted to issue TLS certificates is not implicitly authorized to approve money transfers.

### "Trust" Has Multiple Distinct Meanings

Specify **what is being trusted**:

- **Identity trust:** there is valid evidence of a principal's identity.
- **Integrity trust:** a component or data has not been tampered with relative to its expected value.
- **Delegation trust:** a principal is authorized to grant a specific type of privilege or assertion within defined bounds.
- **Operational trust:** there is an expectation about how a service operates, but it requires verification and monitoring rather than assuming it cannot fail or be compromised.
- **Authorization decision:** whether an action on a resource is permitted under policy.

A statement like "Service X is trusted" is **too vague** to serve as an architectural decision. Instead, write: "Accept tokens signed by issuer I, with audience `billing-api` and valid expiration; permission to read an invoice must still be evaluated at the API."

## 3. Chain of Trust Diagram and Boundaries

Example of a simple certificate chain:

```mermaid
flowchart TD
    A["Trust anchor: Configured Root CA"] -->|"Constrained issuance/delegation"| B["Intermediate CA"]
    B -->|"Signs server certificate"| C["Leaf certificate for api.example.test"]
    C -->|"Server proves private key possession"| D["TLS endpoint"]
    D -->|"Application must still authenticate/authorize"| E["Business operation"]
    P["Relying party / client"] -->|"Verifies certificate path + hostname + usage + validity"| C
    P -.->|"Separate security rules"| E
```

The diagram depicts a **verification path**, not an unconditional propagation of trust from the Root CA to every action inside the application.

For a trust path to be meaningful, a system typically needs to prove:

1. **The right anchor is selected:** do not trust an arbitrary CA/issuer specified by untrusted input.
2. **Links are authenticated:** signatures, issuer–subject bindings, keys, algorithms, and related checks are valid.
3. **Each node has appropriate authority:** intermediaries are authorized to sign/certify that object type; constraints are not exceeded.
4. **Names and purposes match:** a certificate for server A cannot arbitrarily be used as the identity of server B.
5. **The path is currently valid:** expiration, revocation, and update policies are evaluated as required.
6. **The relying target enforces policy:** a successful identity proof does not replace resource-level authorization checks.

The principle can be expressed as:

```text
Accept evidence = accepted anchor
                AND every link verified
                AND matching subject/purpose/scope
                AND validity conditions satisfied
                AND compliant with verifier policy

Permit operation = required evidence accepted
                 AND permission for exact action/resource/context
                 AND valid resource state
```

This is a **conceptual formula**, not an algorithm to replace a vetted TLS library or certificate validator.

## 4. Example 1: PKI, Certificates, and Trust Delegation via CA

**Public Key Infrastructure (PKI)** is a classic example of a trust hierarchy. In a standard TLS certificate chain:

- **Root CA:** root certificate accepted by the relying party as a trust anchor via a trust store/policy.
- **Intermediate CA:** intermediate certificate signed by an upper-tier CA, typically with constraints permitting it to sign subordinate certificates.
- **End-entity/leaf certificate:** certificate of a server or workload; binds a public key and verified identity within usage constraints.
- **Relying party:** browser, proxy, or service that needs to verify the certificate.

### What Is Actually Verified?

When calling `https://api.example.test`, the client must use a **trusted TLS/certificate validator** and ensure:

- The server certificate matches the requested name (for example, the name in Subject Alternative Name).
- The certificate chain has a valid path to an **appropriate trust anchor**.
- Signatures, algorithms, validity period, key usage, and certificate constraints are checked.
- Revocation status policies are applied according to context and system capabilities.
- The endpoint proves possession of the corresponding private key during the TLS handshake.

**A valid certificate does not prove that the API enforces authorization properly.** An attacker who owns a legitimate server with a certificate issued for their own domain does not thereby become a valid backend for another organization.

### Common Mistakes

| Mistake | Consequence | Sound Approach |
| --- | --- | --- |
| Disabling certificate verification because "internal network" | Connections can be made to spoofed endpoints | Verify service identity appropriately in internal environments |
| Accepting any certificate sent by the client as a root | Swaps the trust anchor based on untrusted input | Only use managed trust stores/policies |
| Treating a certificate from a trusted CA as automatic admin privilege | Confuses identity trust with authorization | Check action/resource/role independently |
| Skipping hostname or usage checks | Certificate has a valid signature but belongs to the wrong entity | Verify name/usage per protocol |
| Granting an intermediate CA overly broad authority | One compromised key can issue unintended identities | Constrain authority, lifecycle, and issuance |
| Having no key rotation or revocation plan | Continues trusting compromised/expired credentials | Manage rotation, revocation, and replacement drills |

PKI can be a **graph of certificate paths**, not always a single tree; multiple trust anchors, cross-signing, and path-building rules may exist. When learning the principles, we often use the root → intermediate → leaf model for clarity, but must not assume every real-world deployment has exactly one root or one unique path.

## 5. Example 2: Root of Trust and Verified Boot Chain

In platform security, a **root of trust** can be a key, initial boot code, or function protected by hardware/firmware and used as the basis for verifying subsequent components.

A *verified boot* model:

```mermaid
flowchart TD
    H["Root of trust: hardware/firmware and protected key"] --> F{"Verify next-stage firmware"}
    F -->|"Valid"| B["Accepted bootloader"]
    F -->|"Invalid"| X["Halt or enter controlled recovery mode"]
    B --> K{"Verify kernel / boot components"}
    K -->|"Valid"| OS["OS boots with accepted components"]
    K -->|"Invalid"| X
    OS --> W["Workload / service"]
    W -.->|"Still requires"| A["Runtime authn/authz, isolation, updates"]
```

In this model, **each stage is responsible for verifying the next stage** according to policy. However:

- **Secure Boot/verified boot** can prevent unapproved boot components according to a rule set, but does not guarantee that applications running afterward are vulnerability-free.
- **Measured boot** collects measurement evidence; some architectures use it for **attestation** rather than actively blocking every component at boot time.
- **Remote attestation** is only trustworthy when the verifier checks that evidence originates from an appropriate source, matches accepted state/measurements, is fresh, and satisfies relevant constraints.
- A misconfigured root of trust or overly permissive acceptance policy can undermine the entire chain.

**Architectural lesson:** the more influential the anchor, the more critical it is to protect its keys, update policies, recovery paths, and administrative access. A single weak link can render trust assertions at subsequent layers meaningless.

## 6. Example 3: Identity and Delegation in Microservices

A SaaS system may use an identity provider (IdP), API, policy service, worker, and storage. The trust path involves multiple types of evidence and **is not a chain where "service A trusts service B, so everyone trusts each other."**

```mermaid
sequenceDiagram
    actor U as User A
    participant IDP as Identity Provider
    participant API as Billing API
    participant PDP as Policy Service
    participant DB as Metadata DB
    participant S as Private Storage
    U->>IDP: Sign in
    IDP-->>U: Token with issuer/audience/expiry
    U->>API: GET /invoices/B1 + token
    API->>API: Verify token and identity
    API->>DB: Read tenant/owner/state of B1
    DB-->>API: B1 belongs to tenant B
    API->>PDP: authorize(A, invoice:read, B1, tenant B)
    PDP-->>API: DENY
    API-->>U: Return no bytes or download link
    Note over API,S: Storage must not be used to serve B1 data
```

In this example, the **IdP is only a source of identity/claims per contract**. The Billing API receives the evidence and decides to invoke policy. The Policy service is the authorization decision source according to deployed rules. Storage may trust the API's machine identity to accept commands within IAM scope, but must not treat machine privileges as unlimited end-user privileges.

### Boundaries That Must Be Clearly Defined

1. **Client → API:** any self-asserted header, body field, `tenantId`, or `role` from the client is untrusted data; the token must be verified in the proper context.
2. **API → IdP/JWKS:** key sources and issuer metadata must be from trusted configuration; do not fetch key endpoints from uncontrolled input.
3. **API → Policy:** an `ALLOW` decision must bind to the specific request and resource; timeouts or unexpected values must not turn into permission.
4. **API → Metadata:** tenant, owner, and state must come from an authoritative server source; do not use client-supplied object metadata as proof of authorization.
5. **API/Worker → Storage:** workload identity has least privilege, separated where needed; emitted files/URLs must match scope.
6. **Queue → Worker:** an event is input data; job scope and permissions must come from trusted evidence/sources, not an arbitrary `approved=true` flag.

### Do Not Confuse a "Trusted Service" with a "Trusted Request"

A service authenticated via mTLS only proves workload identity within the connection context. If that service forwards a user request, the receiver also needs to know **who the requester is, what action is delegated, and what data has been verified**. Never assume every request from a known service carries full user authorization.

## 7. Trust Hierarchy Does Not Equal a Privilege Hierarchy

Terms like "upper-tier," "trusted," "root," and "admin" easily invite invalid inferences. Keep them separate:

- **Trusting an assertion source:** IdP I is authorized to issue tokens for the application.
- **Trusting workload identity:** service A is authenticated with identity `invoice-exporter`.
- **Trusting policy:** policy P is the authority for document actions within a specific tenant.
- **Permitting an operation:** `invoice:export` permission on the exact invoice in a valid state.
- **Administrative privilege:** ability to configure policies, manage keys, or handle incidents, typically requiring separate approval and auditing.

There is no universal rule that a "higher-level admin" can read every secret. In many systems, **infrastructure administration and customer data read access are intentionally separated**; break-glass access may be a monitored exception, not a standing privilege.

### Example of Delegation Limits

A tenant admin may be allowed to:

- Invite users into tenant A.
- Grant invoice-viewing roles **for tenant A** within policy limits.
- Revoke granted permissions within tenant A.

They **should not automatically**:

- Grant permission to read tenant B's invoices.
- Create a new policy allowing everyone to read system-wide storage.
- Access the identity provider's signing keys or change production trust anchors.
- Grant someone else a privilege exceeding what they are authorized to delegate.

**Delegated permissions must have boundaries:** who delegates, what permission, which assets, what duration, and whether the recipient may further delegate.

## 8. The Principle of Non-Transitivity of Trust

In mathematics, a relation is transitive if A relating to B and B relating to C implies A relates to C. **Security trust relationships must not be assumed to be generally transitive**, unless the protocol/policy explicitly defines it and every condition is verified.

For example:

- The API **trusts** the IdP regarding token signatures.
- The IdP **trusts** that user A has signed in.
- It does not follow that the API must **allow** A to access every invoice.

Similarly:

- The API trusts that the worker has a valid machine identity.
- The worker trusts events delivered from the queue.
- It does not follow that every `documentId` inside an event is authorized to be read.

### Rule to Eliminate Implicit Trust

```text
Fact: A verified that B is a valid workload.
DOES NOT IMPLY: B has permission to perform every action on every resource.

Fact: B can issue a signed assertion about user C.
DOES NOT IMPLY: C is permitted to do everything at relying party A.

Fact: a request was checked at the gateway.
DOES NOT IMPLY: workers/storage on another path can skip guards.
```

To conclude an action is valid, **sufficient evidence and policy for that exact action** must be checked. This is the intersection between hierarchical trust and **complete mediation** and **non-bypassability**.

## 9. Hierarchical Trust Models in System Design

| Model | Trust Anchor / Authority Source | Links to Verify | Characteristic Risks |
| --- | --- | --- | --- |
| PKI TLS | Relying party's root/intermediate trust policy | Signatures, CA path, hostname, purpose, expiry, revocation | Compromised CA/key, wrong name, tampered trust store |
| Verified boot | Root of trust and boot policy | Correct firmware/bootloader/kernel versions, signatures/measurements | Weak firmware or recovery path |
| Workload identity | Configured issuer/CA/attestation | Service identity, audience, scope, channel, and validity | Token replay, overly broad machine identity |
| Token delegation | Issuer and delegation policy | Actor, subject, audience, action, resource, expiry | Unbounded delegation or subject confusion |
| Organization/tenant | Organization authorization policy | Tenant admin privileges, scope of user role grants | Cross-tenant privilege escalation |
| Artifact supply chain | Signer key/identity, selected provenance source | Artifact digest, signature, build source, acceptance policy | Trusting an artifact merely because it has any signature |
| Service-to-service | Per-service identity and policy | Caller identity and request authorization | Confused deputy, unconditional trust of internal sources |

An architecture typically contains **multiple intersecting trust chains**, not a single unified tree. For example, a valid user token, a valid workload certificate, and valid storage IAM are **three pieces of evidence serving distinct goals**.

## 10. Common Threats

### 10.1. Unintended Trust Anchor Modification

If a client reads its root CA list or JWKS issuer from attacker-controlled configuration, a "valid" signature may simply be the attacker's own signature. Configuration sources, update paths, administrative privileges, and key-source authentication must be protected.

### 10.2. Over-Scoped Delegation

An intermediate CA or tenant admin is granted broader authority than needed; a compromised key or account can issue improper permissions or assertions. Constrain `scope`, audience, purpose, lifetime, and re-delegation rights.

### 10.3. Audience Confusion

A token validly signed for service A is presented to service B. If B only checks the signature and omits matching `audience` or issuer, the token may be accepted for the wrong purpose.

### 10.4. Trusting Stale Results

A credential expires or a role is revoked, yet a cache still holds `ALLOW`. Define validity periods, TTL/invalidation, key rotation procedures, and revocation handling commensurate with risk.

### 10.5. Bypass Paths Around Control Points

The gateway verifies tokens, yet a GraphQL resolver or worker can access storage directly. Even if the "chain of trust" at the gateway is sound, the system fails **complete mediation** because alternate paths lack equivalent enforcement.

### 10.6. Confused Deputy via Trusted Workload

A user without permission on document B submits a job with `documentId=B` to a worker holding system-wide machine privileges. The worker is a valid workload, yet **the request origin and action scope are unauthorized**. Trusting the workload does not mean trusting every request it receives.

### 10.7. High-Tier Points with Large Blast Radius

A root signing key, policy admin, or all-powerful service account can affect many principals. When designing hierarchies, minimize privileges, separate duties, protect changes, rotate keys, and monitor high-impact points.

## 11. Step-by-Step Trust Boundary Design

For a sensitive flow, walk through these questions:

1. **Who is requesting?** What is the verified identity; what is merely self-asserted caller data?
2. **Who is authorized to assert that identity?** Which issuer/CA/anchor is accepted, and over which channel?
3. **Does the evidence match the context?** Are subject, audience, purpose, scope, TTL, environment, and tenant appropriate?
4. **Who has authority to decide permissions?** Which component manages the policy source and resource metadata?
5. **What exact permission is being requested?** Separate read, export, write, share, delete, and admin.
6. **Which paths enforce the decision?** REST, GraphQL, signed URL, worker, queue, or admin API.
7. **What happens if verification fails?** Are there fail-open branches, insecure fallbacks, or stale ALLOW reuse?
8. **What happens when permissions change?** How long do issued tokens/URLs/jobs live, and what are the revocation conditions?
9. **What is the impact if a shared point is compromised?** How many tenants are affected by one key, issuer, worker, or admin role?
10. **What is the test evidence?** Are there negative tests for wrong issuer, audience, scope, tenant, and bypass paths?

### Sample ADR for a Trust Boundary

```yaml
# Illustrative decision record, not a live configuration file.
decision_id: ADR-TRUST-001
title: verify-token-and-object-authorization
status: proposed
trust_anchor:
  - approved-identity-issuer
accepted_evidence:
  - verified-signature
  - expected-issuer
  - expected-audience
  - valid-time-window
authorization:
  - require-object-level-policy-for-each-sensitive-action
  - bind-request-to-server-controlled-tenant-and-resource
failure_mode:
  - reject-or-temporarily-fail-when-verification-unavailable
delegation:
  - no-implicit-admin-or-cross-tenant-delegation
verification:
  - invalid-issuer-rejected
  - wrong-audience-rejected
  - cross-tenant-read-rejected
  - policy-timeout-produces-no-content
residual_risk:
  - issuer-key-compromise-and-revocation-handling
owner: identity-and-billing-teams
```

An ADR helps an independent reviewer understand **what is trusted, why, its scope, and how it is proven**. It does not replace actual code, configuration, and testing.

## 12. Pseudocode: Verify Evidence Before Authorizing

Never hand-roll signature or X.509/JWT verification logic in production. The example below intentionally uses a **vetted verifier** as a dependency and only illustrates connecting its result to business authorization.

```python
from dataclasses import dataclass
from enum import Enum


class Decision(Enum):
    ALLOW = "allow"
    DENY = "deny"
    INDETERMINATE = "indeterminate"


@dataclass(frozen=True)
class VerifiedIdentity:
    subject: str
    issuer: str
    audience: str


def read_invoice(raw_token, invoice_id, verifier, repo, authorizer, storage):
    # The verifier is responsible for validating signature, issuer, audience,
    # expiration, and required conditions from trust configuration.
    # Do not trust unverified claims.
    try:
        identity = verifier.verify(
            raw_token,
            expected_issuer="approved-idp",
            expected_audience="billing-api",
        )
    except VerificationError:
        raise Unauthorized()
    except VerificationUnavailable:
        raise SecurityDependencyUnavailable()

    if not isinstance(identity, VerifiedIdentity):
        raise Unauthorized()

    invoice = repo.get_authoritative_metadata(invoice_id)
    if invoice is None:
        raise NotFoundOrForbidden()

    try:
        decision = authorizer.evaluate(
            principal=identity.subject,
            action="invoice:read",
            resource=invoice.id,
            tenant=invoice.tenant_id,
        )
    except AuthorizationUnavailable:
        raise SecurityDependencyUnavailable()

    if decision is Decision.DENY:
        raise NotFoundOrForbidden()
    if decision is not Decision.ALLOW:
        raise SecurityDependencyUnavailable()

    # Storage identity still needs to be scoped to the task.
    # Production must handle consistency/TOCTOU between check and read.
    return storage.read_scoped(invoice.storage_key, invoice.version)
```

**Note:** `VerificationError`, `VerificationUnavailable`, `AuthorizationUnavailable`, and the methods are hypothetical to illustrate the concept. This code is not production-ready; it does not handle all exceptions, audit propagation, response bounds, or consistency. **Successful verification alone does not open read access**; the authorizer step also checks the target object of the action.

### Counter-Example: Invalid Trust Inference

```python
# COUNTER-EXAMPLE: DO NOT use in real systems.
def unsafe_download(request, storage):
    # Wrong: client could inject tenant or role into the request.
    # Wrong: "came through gateway" is treated as permission to read any object.
    if request.headers.get("X-From-Trusted-Gateway") == "yes":
        return storage.read(request.query["invoice_id"])
    raise Forbidden()
```

If the origin has another path to the backend, or if the gateway authenticates without authorizing, a principal can read unauthorized resources. Even if the gateway truly authenticated the user, **a "trusted" header is not bound to per-invoice and per-action permissions**. A verified identity at the appropriate boundary and object-level authorization are required.

## 13. Relationship to Zero Trust and Other Secure Design Principles

"Hierarchical trust" is sometimes misunderstood as "the more internal/higher-tier a component is, the more unconditionally it is trusted." This **conflicts** with **zero trust** thinking, where network location or a single prior check does not automatically serve as proof for every subsequent action.

The two approaches complement each other:

- **Hierarchical trust:** specifies which sources/evidence are accepted and how to verify a delegation chain.
- **Zero trust:** every access request must be evaluated based on identity, permissions, context, and applicable policy; no default permissions merely from location.
- **Least privilege:** even trusted components hold only the minimum privileges needed for their task.
- **Complete mediation:** every sensitive operation path is controlled, not just the start of the chain.
- **Non-bypassability:** alternate routes cannot evade controls by using a "trusted" component.
- **Defense in depth:** beyond provenance verification, enforce IAM, network isolation, data boundaries, and auditing.
- **Fail secure:** when a trust link or verification check fails, do not default to ALLOW.
- **Open design:** the trust chain can be clearly described for independent review; what must remain secret are the actual keys/credentials, not the verification mechanism.

**Memorable example:** "Token signed by a trusted issuer" solves part of **authentication**; "Is A permitted to read invoice B?" is an **authorization** problem; "Can the ZIP export worker skip checks?" is **non-bypassability**; "If the worker is compromised, can it read the whole bucket?" is **least privilege/defense in depth**.

## 14. Testing the Trust Chain and Assumptions

A test matrix should begin with the **evidence to be verified**, then exercise conditions that invalidate that evidence.

| ID | Test Condition | Expected Outcome | Evidence Layer |
| --- | --- | --- | --- |
| T01 | Valid certificate/token, matching issuer and audience | Identity verified per contract | Verifier integration |
| T02 | Token with invalid signature or unconfigured issuer | No verified identity created | Verifier + API |
| T03 | Valid token but wrong audience | Rejected at current service | API + auth trace |
| T04 | Expired, not-yet-valid, or policy-revoked token | Invalidated privilege does not continue | Verifier + lifecycle |
| T05 | Certificate chain missing intermediate/corrupted signature | TLS/path validation fails per configuration | TLS client test |
| T06 | Valid certificate but mismatched hostname | Wrongly named endpoint is rejected | TLS hostname validation |
| T07 | Validly signed tenant A token requesting invoice B | No bytes/URL of B returned | API + storage |
| T08 | Admin A attempts to delegate permission on tenant B | No out-of-scope grant created | Policy/ACL + audit |
| T09 | Worker receives out-of-scope job or untrusted approved flag | Unauthorized operation is not executed | Job store + worker + storage |
| T10 | Issuer/JWKS unavailable | Unverified tokens are not accepted via unsafe fallback | Fault injection |
| T11 | Policy service timeout | No new ALLOW or unauthorized artifact created | API + queue + storage |
| T12 | Role revoked while job is pending | Complies with defined validity policy | Job + policy + artifact |
| T13 | Trust anchor change or key rotation | Correct key selected and old key invalidated per procedure | Config + integration |
| T14 | Direct origin or GraphQL route missing guard | Blocked or has equivalent enforcement | Alternate-route test |

Not every application has its own PKI or verified boot; select only rows **relevant to the real architecture**. For untested cases, mark `UNKNOWN` rather than treating "we have a library" or "we have a root CA" as sufficient evidence.

### Illustrative Given–When–Then

```text
Given: Billing API only accepts issuer I and audience billing-api.
When: Client sends a token with a valid signature but audience for another service.
Then: API does not accept the token as an identity for this request.

Given: A belongs to tenant A and holds a valid token.
And: Invoice B1 belongs to tenant B; A has no read permission.
When: A calls GET /invoices/B1.
Then: Return neither content nor a valid signed URL for B1.

Given: Worker receives an event from the queue with a document ID outside job scope.
When: Worker checks job state and scope.
Then: Do not use machine identity to read out-of-scope documents.

Given: Policy service is unresponsive.
When: API processes a sensitive request.
Then: Do not default to ALLOW and do not generate downloadable artifacts.
```

## 15. Trust Hierarchy Design and Review Process

### Step 1 — Identify Principals and Assets

List users, workloads, admin services, CAs/issuers, keys, tokens, customer data, and sensitive functions. Record specifically **who needs to trust what** and **why**.

### Step 2 — Select Trusted Authorities

Which trust anchors are accepted, who administers them, how are keys updated, and what controls prevent unauthorized anchor changes? Do not let client-asserted endpoints, issuers, or keys dictate the trust source.

### Step 3 — Map Chains and Boundaries

Draw the evidence path from anchor to subject and the execution path from client to asset. Mark **where verification occurs** and **where data becomes authoritative**, not merely service-to-service call relationships.

### Step 4 — Define Constraints at Each Step

Record issuer, audience, subject, action, resource, tenant, scope, expiration, and further delegation rules. If a step does not pass sufficient information, do not infer permissions at later steps.

### Step 5 — Design Denial and Failure Branches

When a signature is invalid, the chain cannot be verified, a key is missing, the token has the wrong audience, or the policy service times out, the action must stop at the appropriate control point. Avoid `skip_verify=true` or `allow_on_error` in production.

### Step 6 — Constrain High-Privilege Points

Separate duties across root/admin/issuer roles, protect keys and configuration changes, restrict service account permissions, and audit operations affecting multiple tenants. Plan for rotation, revocation, and safe recovery.

### Step 7 — Write Negative Tests and Check Side Effects

Test not only HTTP responses but also IAM, DB, queue, signed URLs, and data returned from storage. If the API returns an error yet the worker still generates an unauthorized export, the architecture still fails.

### Step 8 — Document Assumptions and Residual Risks

For example: "Tokens have a maximum TTL of X, revocation has policy-defined propagation delay, every export job rechecks permissions at execution; permission changes between check and read must be verified via version binding." Never write "all internal components are trusted."

## 16. Practical Exercise: Trust Chain Analysis for an Invoicing SaaS

**Context:** An invoicing system has Identity Provider I, Billing API, Export Worker, Policy Service, and Object Storage. The API accepts JWT tokens from I. Once a user is signed in, the API only verifies the token signature and allows downloading invoices by ID. Export Worker receives messages with `tenantId` and `approved=true`, using a service account that can read the entire bucket. One team proposes: "I is a high-level IdP, so all downstream services should trust all token claims without further checks."

### Requirements

1. **Draw the trust graph** distinguishing the identity evidence path (I → token → API) from the resource authorization path (API → policy/metadata → storage).
2. **Identify at least five issues:** signature-only check, missing audience check, trusting client-sent tenant, missing object check, self-asserted `approved` in worker messages, overly broad machine privileges, and lack of revocation rules.
3. **Design clear trust boundaries:** what is trusted from the IdP, and what must be verified at the API, worker, policy service, and storage.
4. **Propose a delegation model:** what permissions a tenant admin can and cannot grant; what actor, action, scope, expiry/version an export job requires.
5. **Write six negative tests:** wrong-issuer token, wrong-audience token, A reading B's invoice, A creating a job containing B, worker receiving a forged message, and policy timeout.
6. **Propose blast-radius reductions:** restricted storage IAM permissions, authoritative job controls, separating admin from data-read permissions, and auditing.
7. **Write a short ADR:** trust anchors, where authorization decisions live, failure conditions, and residual risks.

### Solution Guidance

IdP I only proves the claims it has authority to issue and that the API **verified against the expected audience/issuer/expiry/signature**. That does not prove the user may read an arbitrary invoice. The API must use authoritative metadata and object-level policy to decide `invoice:read`/`invoice:export`. The worker fetches jobs from a trusted source, verifies scope and validity against policy, and does not rely on `approved=true` from the payload. Storage uses a least-privileged machine identity; do not grant full-bucket access merely because the worker runs in the internal network.

**Residual risks** may include compromised IdP keys, tampered trust store configuration, stale permission caches, TOCTOU, compromised worker credentials, or revocation mechanisms falling short of business requirements. Address these through operational controls, testing, and architectural review.

## 17. Pre-Deployment Hierarchical Trust Checklist

- [ ] Clearly documented **what is trusted** and in what context; no vague "trusted" labels substituting for policy.
- [ ] Trust anchors/issuers/CAs/roots of trust are selected from managed configuration; untrusted inputs cannot swap anchors.
- [ ] Sufficient evidence exists for every link in the chain; no unconditional transitive trust inferences.
- [ ] Subject, issuer, audience, purpose, scope, expiry, and revocation are verified according to credential type.
- [ ] For PKI/TLS, standard validators are used and hostname/path/usage are verified in context; verification is never disabled for convenience.
- [ ] For secure/verified boot or attestation, exact guarantees verified and out-of-scope assurances are explicitly defined.
- [ ] Valid tokens/certificates are not treated as automatic permission over every resource.
- [ ] Delegation constrains actor, action, resource, tenant, lifetime, and re-delegation rights.
- [ ] Admin/issuer/service identities follow least privilege and separation of duties where needed.
- [ ] Every sensitive access path has enforcement, including GraphQL, workers, jobs, signed URLs, and admin paths where applicable.
- [ ] Only a valid `ALLOW` decision for the exact context proceeds; timeouts, wrong scope, missing keys, or indeterminate values never grant access.
- [ ] Key rotation, revocation, trust store updates, and incident recovery have owners, tests, and audit trails.
- [ ] Actual side effects are checked: bytes, signed URLs, jobs, DB, and IAM show no unauthorized changes after a rejected request.
- [ ] Impact of compromising an anchor, issuer, admin, or service account is analyzed with appropriate defense in depth.
- [ ] Negative tests cover wrong issuer/audience, cross-tenant access, out-of-scope delegation, forged jobs, revoked permissions, and failure branches.
- [ ] Unverified assumptions and risks are documented with an owner and re-review conditions.

## Conclusion

**Hierarchical trust** is a way to organize and verify trust relationships based on **sources of authority, chains of evidence, and delegation limits**. It is valuable when verifying PKI certificates, boot chains, workload identities, or relationships between issuers, APIs, and policy services. However, **trusting an origin does not mean granting permission to do everything**: secure design still requires verifying context, checking action/resource/tenant, minimizing privilege, and refusing to infer transitivity beyond what is proven. Combining trust hierarchies with **least privilege, secure defaults, fail secure, complete mediation, non-bypassability, open design, and defense in depth** produces clear trust boundaries and well-founded architectural decisions prior to deployment.
