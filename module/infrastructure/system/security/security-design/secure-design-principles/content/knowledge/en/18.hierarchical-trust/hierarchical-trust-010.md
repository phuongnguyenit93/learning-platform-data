# Verifying Trust Relationships

## Learning Objectives

After this lesson, you can:

1. Describe **hierarchical trust** using concrete components: **trust anchors**, issuers, verifiers, subjects, evidence sources, and protected resources.
2. Distinguish **trusting an identity**, **trusting a claim**, **authorizing an action**, and **trusting authority forwarding**; avoid inferring that trusting A means trusting everything A trusts.
3. Verify a trust relationship across **target recipient, purpose, issuer, audience, subject, scope, resource, time, delegation path, and revocation status**.
4. Analyze canonical examples: **TLS/PKI**, **OIDC/JWT**, **mTLS workload identity**, **CI/CD federation**, inter-service rights, and tenant boundaries.
5. Detect flaws like over-broad issuers, confusing ID tokens with access tokens, trusting unverified claims, abusing intermediate tokens, granting by transitivity, or letting a component edit the policy governing itself.
6. Build a **trust graph, threat model, test matrix, checklist, and Architecture Decision Record (ADR)** to verify trust boundaries prior to deployment.

## 1. Scenario: Valid Signature, Yet Still Wrong Permissions

An organization runs a multi-tenant document management platform. It uses an Identity Provider (IdP) for tokens, an API Gateway for authentication, and three services:

- **Document API** allowing users to read and edit documents.
- **Export Worker** processing export requests from a queue.
- **Admin API** managing permissions, tenants, and configurations.

An engineer implements a JWT signature verification function using the IdP's public key. Any token passing this check is accepted across services. Result:

- An **ID token** meant for client sign-in works as an **access token** to call the Data API.
- Tokens with `aud` intended for Document API are accepted by Admin API.
- Export Worker holds a token proving workload identity, yet the API infers the worker may view **all documents**.
- A token issued by the staging environment's issuer is accepted in production because both environments share keys or issuer lists are unbound.

In all four cases, the signature may be **valid for the key used**, yet the trust relationship **is out of scope**.

> **Key question:** Who is the system trusting **to speak**, what **are they authorized to assert**, for **which recipient**, and does it truly authorize **the action on the current resource**?

**Verifying a trust relationship** is not just "TLS authenticated" or "JWT verified." It means proving that a concrete trust relationship exists, remains valid, and **is not being used outside its authorized purpose**.

## 2. A Trust Relationship Is Conditional

Suppose system A receives data from B. Saying "A trusts B" is too vague; state:

> **A trusts B, based on evidence E, to assert attribute X about subject S, for action or purpose P, within scope R and timeframe T, per policy V.**

A relationship may be valid for `authentication` yet invalid for `authorization`. A CA may attest a public key bound to a workload name; that **does not grant the workload database read access**.

### 2.1. Roles in a Trust Relationship

| Component | Question to Answer | Example |
|---|---|---|
| **Trust anchor** | What initial basis does the receiver configure or accept? | Approved Root CA, IdP issuer metadata/keys, workload naming policy |
| **Issuer / attester** | Who issues or attests the evidence? | IdP, intermediate CA, per-job grant system |
| **Subject** | Which identity does the assertion describe? | `user-17`, `report-worker-prod` |
| **Verifier / relying party** | Who checks the evidence and decides? | Document API, Admin API, Data API |
| **Audience / destination** | Where was the evidence created to be used? | `document-api`, `admin-api`, a resource server |
| **Action / scope** | Which actions does the receiver permit? | `document:read`, `job:write-output` |
| **Resource / tenant** | Which objects and organizations does permission cover? | `tenant-A/document-91` |
| **Time / status** | Is evidence active and unrevoked? | `exp`, session, grant, or certificate status |
| **Delegation** | Who may forward or represent authority, under what bounds? | Service A granted capability to call Service B for one job |
| **Audit / policy owner** | Who edits the relationship and verifies actual use? | Identity team, data owner, security policy service |

An identity or certificate can be valid **yet still insufficient** for a specific resource. All conditions required by the system's security contract must be verified.

### 2.2. Trust Must Bind to a Purpose

| Vague Statement | Verifiable Description |
|---|---|
| "Trust all IdP tokens" | Document API accepts only tokens with matching issuer, audience, token type, and expiration, then checks document rights |
| "Trust the Certificate Authority" | TLS verifier trusts only chains and hostnames/SANs matching configured roots, appropriate EKU, validity, and cert policy |
| "Trust internal network" | Data API authenticates workload, token/grant targeting Data API, and verifies resource permissions |
| "Trust admins" | Admins authenticate, hold dedicated permissions for this action, and cannot alter their own audit/approval flow |
| "Trust the queue" | Producers hold publish rights; consumers still verify job, rights, tenant, state, and idempotency |
| "Trust CI" | Cloud trusts OIDC tokens from approved issuer only when subject/ref/environment match production deploy policy |

**Bottom line:** Trust is bound by **claim, purpose, and scope**, never applied by default to every action of a principal.

## 3. Trust Graphs and Hierarchical Trust Relationships

A multi-tier system can rely on roots/anchors, issuers, and verifying services. Document **who is allowed to assert what** and which links are genuinely needed.

```mermaid
flowchart TD
    ROOT["Trust Anchor<br/>root CA / issuer policy"]
    IDP["Identity Provider<br/>approved issuer"]
    CA["Workload Intermediate CA<br/>specific scope"]
    USER["User identity<br/>authenticated subject"]
    WORK["Worker identity<br/>SAN / workload ID"]
    GW["Gateway / Verifier"]
    DATA["Data API<br/>Resource-level AuthZ"]
    JOB["Job Grant Service<br/>per-job grants"]
    DB[("Documents DB<br/>roles and scope")]

    ROOT -->|"Issuer acceptance policy"| IDP
    ROOT -->|"Constrained PKI chain"| CA
    IDP -->|"Purpose-fit token"| USER
    CA -->|"Workload cert"| WORK
    USER -->|"Authentication evidence"| GW
    GW -->|"Verified identity context"| DATA
    WORK -->|"mTLS workload authn"| JOB
    JOB -->|"Per-job and action grant"| DATA
    DATA -->|"Scoped query"| DB
```

This is a **logical diagram** combining two distinct attestation systems (OIDC and PKI). The edge from `ROOT` to IdP represents **issuer acceptance policy**, not that a root CA signs JWTs for the IdP. In real deployments, each edge carries its **own evidence type and verification mechanism**.

### 3.1. Trust Is Not Unconditionally Transitive

From:

1. A trusts B to authenticate user identity.
2. B trusts C to run certain internal tasks.

**Do not infer:** A grants C account-admin privileges or permission to mint tokens for all users.

To permit forwarding authority, an **explicit delegation mechanism** is needed: who is delegated, which attributes may be asserted, where it can be forwarded, for how long, and what evidence the receiver checks.

For instance, PKI can allow an intermediate CA to issue certificates within path-length/name-constraint/usage bounds. That is **delegation defined by policy and extensions**, not "any certificate holder can sign further certificates."

Similarly, in service-to-service calls, Workload A holding rights to call Data API **does not give A authority to mint grants** for Workload B. If A is permitted token exchange, exchange rights must carry conditions and scope never exceeding delegated authority.

### 3.2. Do Not Confuse Hierarchy Position With Privilege Level

A component at a "higher tier" on an org diagram is not automatically allowed to read every lower tier's data. An edge gateway may handle authentication, yet tenant document policies must still be enforced by the service/data owner.

Hierarchical trust is a way to **organize assurance sources and delegation chains**, not a model where "upper tiers can do anything."

## 4. Verifying a Trust Edge: Mandatory Questions

For an `Issuer → Verifier` edge, check:

1. **Trust anchor origin:** where do public keys/issuers/CAs or trust configurations come from? Who may alter them?
2. **Identity binding:** which identity does the evidence contain, and does it match the real peer/subject?
3. **Authenticity and integrity:** are signatures, MACs, or channels verified using standard mechanisms?
4. **Right issuer:** does the issuer belong to the set approved **for this exact use case**?
5. **Right audience:** was the evidence created for the receiving service/API?
6. **Right purpose:** is this an ID token, access token, client certificate, or job grant, and is it used as its intended type?
7. **Scope and resources:** do action/scope, tenant, resource, environment, and policy match the current request?
8. **Time and state:** how are not-before, expiry, clock skew, and revocation/session/job states handled?
9. **Delegation chain:** do intermediate hops transfer authority? Is each hop approved and within scope?
10. **Enforcement point:** does the data-using component actually enforce checks, or is there merely an uncalled helper in code?
11. **Bypass paths:** can direct credentials, caches, queues, admin APIs, or object stores bypass?
12. **Audit and drift:** can you detect when policies/issuers/roles change and verify actual production state?

### 4.1. Evidence Matrix

| Evidence | What It Verifies | What It Cannot Replace |
|---|---|---|
| Valid TLS certificate chain | Endpoint/peer identity per PKI/TLS rules and trust store | User permission to read a document |
| mTLS client identity | Workload proved private-key possession for an accepted identity | Delegated end-user authorization |
| Verified OIDC ID token | User identity to the client/audience per OIDC | Access token for a resource server |
| Audience/scope-bound access token | Presented to right resource server per system policy | ACL/resource rights if token lacks them |
| Queue ACL | Producer/consumer holds technical rights on queue/topic | Whether job is valid, active, or in this tenant |
| CI OIDC subject match | Workflow identity meets cloud-role issuance rules | Whether artifact was actually reviewed and safe |
| Webhook signature | Message satisfies provider verification scheme | Non-replay and business-value correctness |
| Policy test | Policy logic handles test cases | Whether live IAM/DB/network enforce as expected |

A trust relationship is proven **only within the limits of its evidence**. Never infer extra privileges from a single passing check.

## 5. Verifying TLS/PKI: Valid Chains Must Match Target and Purpose

PKI clearly illustrates hierarchical trust: a trusted root CA can delegate to an intermediate CA, which then signs server or workload certificates per policy.

```mermaid
flowchart TB
    ROOT["Root CA<br/>configured trust"]
    INT["Intermediate CA<br/>CA:TRUE, path constraints"]
    LEAF["Server Certificate<br/>SAN, EKU, validity"]
    CLIENT["TLS Client / Verifier<br/>hostname + policy"]

    ROOT -->|"Verify signature/constraints"| INT
    INT -->|"Verify signature/constraints"| LEAF
    LEAF -->|"Peer presents cert and proves private key"| CLIENT
```

Certificate verification design must cover:

- **Trust anchor:** root CA or trust policy genuinely configured on the client.
- **Certificate path:** chain builds to a trusted anchor; signatures, intermediates, and related rules are valid.
- **Basic Constraints and path length:** only CAs may sign further certificates within matching limits.
- **Key Usage / Extended Key Usage (EKU):** certificate fits server/client authentication per TLS policy.
- **Identity binding:** server hostname must match **Subject Alternative Name (SAN)** per name-verification rules; never check signatures alone.
- **Validity:** certificate is not expired, not before `notBefore`, and meets time policy.
- **Revocation:** evaluate CRL/OCSP or equivalent operational controls per risk and platform; define behavior when revocation status is unreachable.
- **Algorithms and keys:** verifier uses a trusted TLS/PKI stack restricting algorithms/key lengths per policy.

**Never hand-write path-building, signature checks, or hostname matching.** Use a maintained TLS/PKI stack explicitly configured with verification targets.

### 5.1. Valid Signature, Wrong Name Must Still Fail

Suppose a certificate for `api.tenant-a.example.invalid` is issued by a trusted CA, yet the client connects to `admin.example.invalid`. If the name/SAN mismatches, the connection **must not be accepted** merely because the signature chain is valid.

Similarly, a client certificate for workload A must not implicitly represent workload B or permit database writes. PKI solves **policy-governed identity attestation**, not business authorization.

### 5.2. One Trusted CA Can Be Overly Broad

If all staging and production workloads trust the same CA without policy distinguishing SAN/workload namespace/identity, a staging-issued certificate can be mistakenly accepted by production services.

Mitigate by binding **workload identity, trust domain, environment, audience, and API rights**, and consider partitioning issuers/CAs or scoping policies per threat model. Using a single root is not automatically wrong; what is dangerous is **treating every certificate under that root as holding equal privileges**.

### 5.3. Pinning and Key Rotation

Certificate/public-key pinning can fit certain apps or threat models, yet creates **connectivity outage risks during key/certificate rotation** without backup/update plans. Never blindly pin leaf certificates and forget rotation. Pinning decisions must account for operations, revocation, root CA risks, and client update agility.

## 6. Verifying OIDC/JWT: Check Issuer, Audience, and Token Type

A three-part JWT structure does not mean the token is trustworthy. Parsing or decoding the payload **does not verify the signature**.

For API-calling tokens, services must specify the **accepted format and protocol**: JWT access tokens per issuer/resource-server contract, opaque access tokens via introspection, or another mechanism. Never assume every JWT is an access token.

### 6.1. Access Token Verification Checklist

- Issuer (`iss`) must **strictly match the issuer configured for the service/environment**.
- Audience (`aud`) must include the exact target resource server; never merely check it was signed by a "familiar IdP."
- Token must verify using **policy-accepted** algorithms/keys; never accept header-driven `alg` as a policy choice.
- Handle `exp` and `nbf` (where applicable), clock skew, and protocol requirements.
- `sub` or workload identity must carry meaning fitting the token type, never empty or misinterpreted.
- Scope/permission/grant per contract must allow the action; service checks **resource and tenant** at point of use.
- Enforce `typ`/token-use/authorized-party or anti-token-confusion constraints if required by profile/protocol.
- Evaluate revocation, login sessions, token binding, or locked-user policies per threat model.
- For `cnf`/proof-of-possession tokens, the service must actually verify possession proof; never treat the claim itself as enough.

**A valid signature is only one step.** A validly signed JWT aimed at another client, another environment, or another action must still be rejected.

### 6.2. ID Tokens and Access Tokens Are Not Interchangeable

| Token Type | Primary Purpose | Common Mistake |
|---|---|---|
| **OIDC ID token** | Gives client proof of user authn session and OIDC claims | Resource API accepts ID token as data access proof |
| **OAuth access token** | Resource server evaluates access rights by scope/policy | Client treats access token as user profile or uses across any API |
| **Refresh token** | Requests new access tokens under IdP rules | Sending refresh tokens to resource servers or logging them |
| **Job grant / delegated token** | Permits narrow actions for specific job and audience | Using it to escalate into service admin |

Some systems issue access tokens carrying custom identity and profile claims. Even so, resource servers must apply **verification rules for the exact token type**, never inferring solely from `sub`'s presence.

### 6.3. Sample JSON: Validly Signed Token With Wrong Audience

```json
{
  "iss": "https://id.example.invalid/realms/production",
  "sub": "user-17",
  "aud": "document-api",
  "scope": "document:read",
  "exp": 1796277600
}
```

This payload illustrates claims only; it is not a usable signed JWT. **Admin API** must reject this token even though it shares `iss` and verifies cryptographically: `aud` targets `document-api` and `scope` grants no admin rights.

Even Document API must still verify whether the user holds permission to **read the specific requested document**, as `document:read` scope may express only broad capability.

### 6.4. Metadata, JWKS, and Key Rotation

Verifiers may fetch issuer metadata and **JSON Web Key Sets (JWKS)** over configured channels; avoid:

- Trusting JWKS URLs or issuers specified inside the token/HTTP request without policy.
- Treating `kid` as an arbitrary filesystem path or URL.
- Using keys from the wrong issuer, wrong purpose, or wrong algorithm.
- Accepting tokens when signatures cannot be verified merely to avoid outages.
- Caching keys indefinitely or lacking rotation/replacement procedures.

JWKS changes when issuers rotate keys. Verifiers need sensible caching and refetch policies while **never failing open** on unknown keys. A newly appearing key does not automatically mean every token signed by it can access every resource server.

### 6.5. Do Not Treat a JWT Library as a Tool to Invent Protocols

For OIDC, OAuth, or JWT access tokens, prefer **standard SDKs, middleware, and profiles supported by the issuer/resource server**. Manually comparing `iss` and `aud` covers only part of a verifier; cryptography, algorithm confusion, token types, key management, and session state introduce further requirements.

## 7. Workload Identity and mTLS: Trust the Right Service, Not Implicitly the End User

In microservices, mTLS lets a service authenticate peers via client certificates and TLS channels. For example, Data API accepts connections from `export-worker-prod`; when certificate and workload identity match policy, Data API knows **which workload is calling**.

Yet that **does not answer**:

- Who requested the export?
- Which job is the worker running, and for which tenant?
- Should the worker read one document or all documents?
- Are permissions granted at job creation still valid when the worker runs?
- Can the worker request privileges for other workloads or mint extra grants?

### 7.1. Workload Identities Must Bind to Destinations

An example policy:

| Caller Identity | Destination | Action Evaluated | Additional Conditions |
|---|---|---|---|
| `document-api-prod` | Job Service | `job:create` | Authenticated actor, approved action/resource |
| `export-worker-prod` | Data API | `document:read-for-export` | Grant matching job, document, tenant, and TTL |
| `notification-prod` | Notification Data API | `notification-details:read` | Permitted job, purpose-scoped DTO |
| `analytics-prod` | Aggregate API | `metrics:read` | Dataset/tenant and analytics rights |
| `export-worker-staging` | Production Data API | Not granted | Different environment, even if CAs relate |

In implementation, Data API must read identity **from an authenticated channel** (e.g., client cert verified by TLS proxy and passed securely internally), never directly trusting client-sent `X-Workload-Id` strings.

### 7.2. mTLS Certificates Do Not Grant Admin Rights

A certificate with the right SAN for `export-worker-prod` can **authenticate** the worker. The receiving service must map identity to **concrete privileges** and verify grants. If middleware checks only "peer holds a cert signed by the shared CA," all workloads holding valid certs under that CA get treated equally.

That is an **over-broad trust anchor**: trusting a CA to attest valid workloads, then accidentally inferring all workloads hold identical permissions.

### 7.3. End-User Identity Delegated Across Layers

In `User → Gateway → Document API → Export Worker → Data API`, never forward the user's access token across all services for workers to use indefinitely. Depending on architecture, you can:

1. Gateway authenticates user and passes **tamper-protected** context to Document API.
2. Document API verifies export rights and persists a **job record** capturing actor, tenant, document, action, and policy version.
3. Job Service issues a narrow grant for `export-worker-prod`, targeting Data API, resource, and lifetime.
4. Worker presents its own workload identity **alongside the grant**, rather than pretending to be the user.
5. Data API verifies **both worker identity and job grant**, constraining data at query/storage.
6. Audit records **initiating actor, executing workload, job/grant, and outcome**, never collapsing all into "admin."

When standard OAuth delegation is needed, use IdP-supported flows (such as token exchange under an appropriate profile). Never stick an `actingAsUserId` claim into JSON and treat it as delegation proof.

## 8. Bounded Delegation: Permissions Must Not Expand Along the Chain

A trust relationship may have hops:

```text
User ──[job creation right]──> Document API
Document API ──[approved job enqueue right]──> Job Service
Job Service ──[read grant for doc-91]──> Export Worker
Export Worker ──[workload identity + grant]──> Data API
Data API ──[scoped data access]──> Database
```

**Every hop needs a contract**: which actor can pass what data, what the receiver must prove, and whether scope can expand.

### 8.1. Do Not Turn Delegation Into Unrestricted Re-Issuance

Suppose `document-api` may create an export job for `doc-91`. That does not authorize it to issue a `tenant:admin` token or pass the token to `billing-api`. Receivers must verify:

- Which principal is allowed to **request a grant**?
- Is there evidence the user or job was approved?
- Is the new grant's scope/action/resource **no broader** than source rights?
- Does the grant bind to the exact **subject and audience**?
- Are expiration, job state, and revocation mechanisms enforced?
- Are **delegation depth** or re-delegation prohibited?

If a workflow uses an intermediary token-minting service, that service is a **sensitive authority point**. It needs its own identity, anti-self-elevation policy, and independent audits.

### 8.2. Hypothetical Grant Example

```json
{
  "grantId": "grant-951",
  "issuer": "trusted-job-grant-service",
  "subject": "export-worker-prod",
  "audience": "document-data-api-prod",
  "tenantId": "tenant-A",
  "documentId": "doc-91",
  "actions": ["document:read-for-export"],
  "jobId": "job-4002",
  "expiresAt": "2026-12-03T04:20:00Z",
  "delegationAllowed": false
}
```

This is purely an **illustrative data model**, not a signed, encrypted token or standard grant format. In implementation, verifiers must use appropriate protocols/libraries to verify issuer, audience, subject, action, resource, time, and revocation/job state. Never treat fields from unverified JSON as a grant.

### 8.3. Service Owners Must Still Check Data

Even with a grant carrying `tenantId=tenant-A` and `documentId=doc-91`, Data API must confirm the resource actually belongs to tenant A, the action matches the method, the document state allows export, and the workload may use that grant.

Scoped query example:

```sql
SELECT document_id, tenant_id, title, content
FROM documents
WHERE tenant_id = :grant_verified_tenant_id
  AND document_id = :grant_verified_document_id
  AND status = 'published'
LIMIT 1;
```

If access also depends on ACLs, document types, or lock status, Data API must enforce matching policy. A grant should never override business invariants.

## 9. CI/CD and Cloud Federation: Which Workflow, on Which Branch?

In CI/CD, a cloud provider may accept OIDC tokens issued by the CI platform and exchange them for short-lived cloud credentials. This eliminates **long-lived cloud access keys** across many workflows, yet is safe only when trust policies **bind very specific workflow identities**.

### 9.1. The Mistake of "Trusting Any Workflow in the Organization"

An overly broad hypothetical trust policy:

```text
issuer = ci.example.invalid
subject starts with "organization/my-company/"
→ allowed to assume production-deployer role
```

If a test repo or unprotected pull request satisfies the condition, actors can run CI code to claim production deploy rights. The token comes from a valid issuer, yet **the trust relationship fails to scope the exact workflow and context**.

### 9.2. Conditions Requiring Verification

| Attribute | Question |
|---|---|
| **Issuer** | Is it the exact approved CI platform with trusted URL/metadata? |
| **Audience** | Does the token target this cloud federation endpoint/role? |
| **Subject** | Do repo, workflow, branch/tag, or environment match requirements? |
| **Executable code** | Who can edit workflows, actions, build scripts, and executable dependencies? |
| **Event trigger** | Can pull requests from forks request production roles? |
| **Environment gate** | Are reviews/approvals required before production deploy? |
| **Trust policy owner** | Who can edit federation conditions and self-open permissions? |
| **Role scope** | Does the role only deploy approved artifacts, or can it edit IAM, audits, DB? |
| **Audit** | Are run ID, source commit, workflow, and role session reliably logged? |

### 9.3. Conceptual Policy Template

```yaml
# DESIGN TEMPLATE, not a cloud-specific IAM format.
trustRelationship:
  relyingParty: production-deploy-role
  acceptedIssuer: https://ci.example.invalid/oidc
  requiredAudience: cloud-workload-federation
  subjectRules:
    repository: organization/approved-service
    environment: production
    workflow: release-approved
    protectedReference: main
  allowedActions:
    - deploy-reviewed-artifact
  forbiddenActions:
    - change-iam-trust-policy
    - delete-audit-logs
    - read-production-user-data
  requireIndependentApproval: true
```

This policy illustrates **security intent**; fields like `workflow`, `environment`, and `protectedReference` are trustworthy only if the issuer genuinely emits those claims with verified semantics and cloud trust policies can enforce them. Never assume all CI platforms emit identical claims or share identical branch protections.

### 9.4. Integrity of Build Dependencies

Even when OIDC subject matches the workflow, if dependency install scripts execute inside a job holding deploy credentials, they can abuse those credentials. Separate **build** from **deploy** or protect credential issuance timing, use artifacts with proper provenance, and restrict workflow/approval edits.

Cloud trust policies **do not prove an artifact was reviewed**. That is a separate trust relationship requiring verification.

## 10. Tenant Boundaries: Trusting the Issuer Does Not Mean Cross-Tenant Trust

One IdP can authenticate users across many organizations. Yet in multi-tenant SaaS, valid users must not pick `tenantId` in URLs/bodies to read another tenant's documents.

### 10.1. Distinct Relationships

- **Identity:** user `u-17` authenticated by IdP.
- **Membership:** does the user have a valid relationship with tenant A or B?
- **Role:** which roles does the user hold in that exact tenant/resource?
- **Action:** do role/ACL permit read, edit, export, share?
- **Resource:** which tenant owns `doc-91`; is it locked or shared?
- **Time:** were membership/role or share grants revoked?

A `tenant_id` claim inside a token can help scope when issued per valid contract, yet services still need business policy, authoritative data, and permission-change tracking. Never treat client-sent `X-Tenant-Id` as proof of membership.

### 10.2. When Legitimate Cross-Tenant Sharing Exists

Do not enable legitimate sharing by **dropping tenant filters** on all queries. Define explicit share grants capturing owner, recipient, resource, action, expiry, and revocation policy; verify along the exact sharing path.

For example, a tenant B user is invited to read a single document in tenant A. That grant does not permit user B to read all tenant A documents, alter ACLs, or use document A to reach billing data.

### 10.3. Cross-Tenant Trust Must Not "Spread" Organization-Wide

An organization trusting a partner to view report `R1` does not mean it trusts all partner users/apps across all reports. Bind identity, tenant, resource, action, and duration at the **data distribution point**.

## 11. Trust Relationship Verification as an Ordered Process

An effective workflow starts from the **receiver**: what is the service asked to do, and under what policy may it accept evidence?

### 11.1. Ten Steps for a Decision

1. **Define the action:** e.g., `read-for-export` on `tenant-A/doc-91`, not just "logged in."
2. **Determine trust policy:** valid issuers, CAs, audiences, token types, protocols, and identities for this endpoint.
3. **Authenticate evidence:** use proper libraries/protocols including signatures/keys or channels, not just payload parsing.
4. **Bind principal:** derive user/workload from verified evidence, not untrusted body/headers.
5. **Check issuer/authority:** is the issuer permitted to assert **this claim type** for **this environment/tenant/use case**?
6. **Check audience/purpose:** is the token/certificate/grant meant for the invoked service and action?
7. **Check time/state:** expiry, not-before, session, grant, job, revocation, and anti-replay policy.
8. **Check resource:** tenant, ACL, owner, action, and resource state at execution time.
9. **Execute scoped operation:** conditional queries, transactions/optimistic locking where needed; zero bypass paths.
10. **Audit and reconcile:** log actor, workload, decision, resource, outcome, and policy version from trusted sources.

**If any mandatory condition fails or cannot be verified, grant no new access to sensitive data.** Distinguish invalid-request errors from dependency errors to return fitting responses, yet never flip to "allow."

### 11.2. Target-Side Binding Template (Conceptual)

```json
{
  "relyingParty": "document-data-api-prod",
  "acceptedEvidence": {
    "workloadIssuer": "approved-workload-identity-domain",
    "jobGrantIssuer": "trusted-job-grant-service",
    "expectedGrantAudience": "document-data-api-prod"
  },
  "allowedCaller": "export-worker-prod",
  "requiredAction": "document:read-for-export",
  "resource": {
    "tenantId": "tenant-A",
    "documentId": "doc-91"
  },
  "requireActiveJob": true,
  "denyIfUnverifiable": true
}
```

This is **not a production policy file**; it aids reviewing frequently missed conditions. Values must be protected as configuration and state issued from **trusted sources**, never accepting a policy object submitted with a client request.

### 11.3. TypeScript Example at Data API

The snippet assumes signature, token profile, issuer, audience, and workload identity checks were already handled by **trusted middleware/libraries** prior to constructing `Verified...` types. Do not use this in place of a standard OIDC/TLS verifier.

```ts
type VerifiedWorkload = {
  workloadId: string;
  trustDomain: string;
};

type VerifiedExportGrant = {
  grantId: string;
  issuer: string;
  audience: string;
  subject: string;
  tenantId: string;
  documentId: string;
  actions: ReadonlyArray<string>;
  expiresAtMs: number;
};

async function readDocumentForExport(
  caller: VerifiedWorkload,
  rawGrant: string,
  requestedDocumentId: string
): Promise<ExportDocumentView> {
  if (
    caller.trustDomain !== "approved-prod-domain" ||
    caller.workloadId !== "export-worker-prod"
  ) {
    throw new ForbiddenError();
  }

  // Standard verifier preconfigured with expected issuer, audience,
  // token type, crypto profile, and timestamps.
  const grant: VerifiedExportGrant = await trustedGrantVerifier.verify(
    rawGrant,
    { audience: "document-data-api-prod" }
  );

  if (
    grant.issuer !== "trusted-job-grant-service" ||
    grant.audience !== "document-data-api-prod" ||
    grant.subject !== caller.workloadId ||
    grant.documentId !== requestedDocumentId ||
    !grant.tenantId ||
    !grant.actions.includes("document:read-for-export") ||
    !Number.isSafeInteger(grant.expiresAtMs) ||
    Date.now() >= grant.expiresAtMs
  ) {
    throw new ForbiddenError();
  }

  // Job revocation/authorization checked against independent source.
  const active = await jobPolicy.isActiveAuthorizedGrant(grant.grantId);
  if (!active) {
    throw new ForbiddenError();
  }

  // Query binds tenant, document, and data policy.
  const document = await scopedRepository.readExportable({
    tenantId: grant.tenantId,
    documentId: grant.documentId
  });
  if (!document) {
    throw new NotFoundError();
  }

  return exportMapper.toApprovedView(document);
}
```

**Limitations to remember:**

- TypeScript types do not create real identity; only authoritative middleware/verifiers may instantiate verified values.
- `jobPolicy` failures must not default to `true`. Define outage behavior and audit output.
- Document state or permissions may change between check and read; repositories must protect invariants at use per threat model.
- If the same process holds an all-powerful DB credential, an RCE attacker can call the DB directly; add an independent data boundary when risk demands.
- Returning filtered DTO fields is necessary, yet **every other read path** (caches, exports, search, object storage) must obey policy too.

## 12. "Who May Trust Whom?" — Clear-Ownership Trust Policy Model

In practice, trust relationships easily sprawl as services or environments grow. Structure policies into responsibility layers:

| Decision | Appropriate Owner | Verification Mechanism |
|---|---|---|
| Which Root CAs/issuers are trusted? | Identity/security/platform team | Trust store/metadata, policy review, rotation |
| Which workload identities are issued? | Authorized platform/IAM process | Attestation/federation, workload binding |
| Which users hold roles in a tenant? | Tenant/business admin and right identity system | Membership/role store, audit, revocation |
| Who may read a document? | Document/data owner | Resource policy/ACL, scoped queries |
| Which jobs remain valid? | Job Service and use-case owner | Job state, grants, TTL, idempotency |
| Who may deploy and edit trust policies? | CI/platform/security with separation of duties | IAM, branch/environment gates, audit |
| Who may view/delete audits? | Security/operations independent of app runtime | Separate write/read/delete rights, retention |

An IdP issuing valid tokens **should not** simultaneously decide all business rules across all documents unless contracts and authorization architecture explicitly assign that role. Trust anchors only grant **authority to attest required attributes**, not unlimited power.

### 12.1. Trust Policy Is Also an Asset Requiring Protection

If a workload can add issuers, widen allowed audiences, edit role mappings, or attach privileged service accounts, it can **rewrite trust boundaries** instead of crossing them.

Therefore:

- Separate rights to **use** a service from rights to **alter its policy**.
- CI/CD builds and deploys must not modify their own IAM trust relationships.
- Changes to roots/issuers/CAs/JWKS endpoints, role bindings, and policies need proper review/auditing.
- Alert on anomalous changes, verify **actual** post-deploy state, and maintain safe configuration revocation/rollback.

### 12.2. Shared Trust Stores Are Not Automatically Wrong

Using a shared IdP or root CA aids standardization and governance. Yet **privileges derived from shared evidence must stay bounded**. Often you can share an issuer while isolating via audience, client/workload identity, tenant/resource scope, environment, and IAM policy. If compromising one issuer allows forging tokens across all boundaries, evaluate adding trust-domain partitioning or independent protections.

## 13. Rotation, Revocation, and Changes in the Trust Chain

Trust relationships have a lifecycle; they are not "set-and-forget" configurations.

### 13.1. Common Events

| Event | Risk | Required Response |
|---|---|---|
| Root/intermediate CA expires | Parties can no longer build valid certificate paths | Anchor/cert chain replacement plan, compatibility tests |
| Issuer private key compromised | Adversaries can forge evidence within that key's scope | Revoke/remove trust properly, rotate keys, incident response |
| New key appears in JWKS | Verifiers unaware of key reject valid tokens | Policy-governed cache/refetch, verify metadata/issuer |
| Key removed from JWKS | Old tokens fail verification or need revocation | Key/token lifecycle policy, avoid accepting unapproved keys |
| User locked or leaves org | Unexpired tokens remain accepted without fast revocation | Revocation/session policy, fitting TTL, point-of-use authz |
| Worker rights revoked | Running grants/jobs may remain active | Block new grants, handle active grants per revocation lag |
| CI repo/branch changes owner | Subject/trust conditions may point to a new party | Revalidate identity bindings and trust policy |
| Service changes trust domain | Peer identity or federation audience shifts | Controlled migration and negative tests for old domain |
| Tenant membership changes | Cached roles/ACLs become stale | Invalidation or live permission checks at data boundary |
| Staging/production configs mixed | Low-trust env tokens accepted in production | Issuer/audience/env isolation and drift detection |

### 13.2. Rotation Differs From Revocation

- **Rotation:** introduce new keys or credentials, update consumers, and phase out old ones on schedule.
- **Revocation:** stop evidence/credentials from being accepted at enforcement points.
- **Trust removal:** drop an issuer, root, CA, or delegation relation from trusted lists; typically broad impact.

Rotating a secret in a vault **does not invalidate stolen copies** if resource servers still accept the old credential. Likewise, deleting a user in an admin UI does not ensure unexpired access tokens are rejected unless policy includes revocation.

### 13.3. Revocation Policies Involve Tradeoffs

Short-TTL self-contained access tokens bound the abuse window yet are hard to revoke instantly if resource servers verify only signatures/expiry. Introspection or session/grant state lookups allow faster updates yet add dependencies requiring fail-secure handling when policy services fail.

For TLS certificates, CRL/OCSP revocation capabilities and behaviors vary by platform and config. Never write "revocation is enabled" if clients actually **skip checking status** or fail-open when unreachable.

**Choose policy based on risk and required revocation speed**, document acceptable lag, and test real behavior.

### 13.4. Never Resolve Incidents by Opening Trust

When an issuer/CA fails or JWKS fails to load, these actions are dangerous:

- Disabling signature verification to keep APIs online.
- Accepting any issuer, audience, or algorithm.
- Switching to staging trust stores without review.
- Skipping client certificate verification in mTLS.
- Hardcoding a master/admin credential for all requests.

Instead, define bounded cache policies on trusted sources, approved fallbacks, or reject sensitive actions when unable to verify.

## 14. Trust Relationships Commonly Expanded Unintentionally

| Flawed Design | Unintended Trust Expansion | Required Change |
|---|---|---|
| API checks only JWT signature | Any token under same key works at API | Verify token type, issuer, audience, expiry, scope, and resource |
| Admin API accepts Document API token | Lower-audience token usable at high-privilege target | Audience/resource-server separation |
| Production trusts staging CA and all SANs | Low-trust workloads treated as production | Workload identity/trust domain/env policy |
| Data API trusts any mTLS service | Any cert-holding service reads out-of-duty data | Identity-to-action/resource mapping and grants |
| Gateway sends unprotected `X-User-Id` | Clients can spoof other users | Header stripping, trusted channel, delegation verification |
| Worker trusts queue `userId`/`tenantId` | Any authorized publisher escalates to reading data | Verify job/grant at receiver; scope at Data API |
| Cloud role trusts all org repos | Test repos or unreviewed workflows deploy production | Match repo/workflow/environment/ref and scope role |
| Tenant A user views all tenants | Membership inferred as system-wide privilege | Per-use-case resource/tenant policy |
| Service can edit its own policy | Workload can self-grant new privileges | Separation of duties, protected control plane |
| Shared signing key for all tokens | Key leak forges multiple token types/purposes | Separate issuers/keys/purposes where fit, token-type checks |
| Indefinite `ALLOW` cache | Revoked rights keep working | TTL, policy version, invalidation/re-evaluation |
| Adding issuer to trust store for quick fix | Broad new token set stays trusted long-term | Constrain purpose, owner, exception expiry, and audit |

### 14.1. "Inherited Trust" in Modules and Infrastructure

A component can guard its public API properly yet leave direct DB admin paths open. When a caller is compromised or holds broad runtime rights, it **does not need to cross** API trust policy to take data.

Verifying trust relationships must examine **every path capable of using that capability**, linking hierarchical trust with **least common mechanism, complete mediation, compartmentalization, and defense in depth**.

### 14.2. Data From the Right Origin Still Needs Verification in New Contexts

An IdP-verified user profile may carry a user-chosen display name. When rendered into HTML, that name still needs output encoding against XSS. When evaluating admin rights, user-editable profile fields must never act as privilege claims.

**Trusting a source for one fact does not mean trusting every field for every purpose.** Trust relationships must specify **which exact claims** the source guarantees.

## 15. Threat Model for a Compromised Trust Chain

Consider a hypothetical platform with an IdP, workload CA, Job Service, and Data API. An attacker compromises a low-privilege service or steals a worker credential.

### 15.1. Adversary Goals

- Issue or replay tokens under another person's identity.
- Use a low-privilege API token to call Admin API.
- Expand a job grant from one document to an entire tenant.
- Use a staging workload identity to connect to production.
- Read another tenant's data via IDs or shared DB credentials.
- Alter trust policy/CI workflows to mint production credentials.
- Use a leaked intermediate key to attest forged workloads.
- Erase change trails and keep using old credentials post-revocation.

### 15.2. Determining Blast Radius

| Compromised Asset | What Attacker May Try | Independent Protective Layers Needed |
|---|---|---|
| User token | Call out-of-audience/action APIs or cross tenants | Verifier and per-resource AuthZ |
| Worker RCE | Use all in-process credentials, call Data API or DB | Narrow workload identity, per-job grants, data access boundaries |
| CI workflow | Swap artifacts, claim cloud role, or alter IAM | Source/workflow protection, federation conditions, limited deploy rights |
| Intermediate CA | Mint forged certs within trusted scope | CA constraints, trust domain mapping, issuer revocation/rekey |
| Job Grant Service | Issue forged or over-broad grants | Separate grant issuance, independent audit, policy constraints, monitoring |
| IdP issuer | Issue forged identity assertions within domain | Resource-level service limits, trust partitioning where needed, issuer compromise response |
| Shared database account | Query outside app interfaces | Role/tenant isolation, tested RLS, Data API or partitioning |
| Control plane/IAM admin | Alter policies to open trust | Separation of duties, approvals, and audits beyond editor's reach |

Never assume "malware must forge a certificate chain" if the worker already holds a **valid credential reading all data**. Threat models must evaluate capabilities immediately available when a component falls.

### 15.3. Risk Concentration Points

A system may run many separate services yet rely on one token-signing issuer, one CA minting all certificates, one KMS key decrypting all tenants, and one CI role altering IAM. These are **common-mode dependencies**.

You need not duplicate every system. Assess compromise risk, bound central component privileges, partition trust domains where warranted, enforce change controls, plan recovery, and monitor incidents.

## 16. Testing the Right Relationships, Not Just "Login Succeeded"

### 16.1. Negative Test Matrix

| Target | Case to Test in Authorized Environment | Expected Outcome |
|---|---|---|
| **Issuer** | Validly signed token from staging issuer sent to production | Rejected |
| **Audience** | Document API token sent to Admin API | Rejected |
| **Token type** | OIDC ID token used to call resource API | Rejected per token policy |
| **Algorithm** | JWT header requests disallowed algorithm | Rejected, never switches algorithm |
| **Unknown key** | `kid` absent from valid issuer key set | No fail-open; refetch strictly per policy |
| **Time** | Expired token or before `nbf` | Rejected per time rules |
| **Subject** | User A token presented as workload B | Rejected |
| **Workload mTLS** | Workload A cert calls B-only action | Rejected at policy |
| **Certificate identity** | Cert from right CA with mismatched SAN | TLS/identity verifier rejects |
| **Certificate purpose** | Cert has wrong EKU/usage per policy | Rejected |
| **Delegation** | Grant for doc-91 used on doc-92 | Rejected at Data API |
| **Tenant** | Tenant A user reads tenant B doc without grant | Rejected, no content leaked |
| **Revocation** | User/job revoked prior to operation | No new access outside policy |
| **Replay** | Same job/event executed multiple times | No unintended duplicate effects |
| **CI federation** | Unapproved repo/branch/env workflow requests prod role | Cloud trust policy rejects |
| **Header spoofing** | Client sends `X-User-Id: admin` | Backend does not treat as verified identity |
| **Direct DB** | Worker uses real identity to query other tenant | DB/Data API denies per architecture |
| **Policy outage** | Issuer metadata/Job Policy Service unavailable | No sensitive access granted without verification |
| **Audit** | Workload attempts editing/deleting its own grant history | Audit store/IAM denies |
| **Trust drift** | Manifest/deploy account tries adding unapproved issuer or role | Policy gate/alert detects and blocks if enforced |

**Never use a mock token with `sub=admin` and test only the parser.** Real security tests must exercise the verifier, policy, and resource endpoint using **valid or intentionally invalid** evidence at the exact boundaries.

### 16.2. Positive Testing

To prevent an "everything-blocked" policy masquerading as secure, verify:

1. Tenant A user authorized to read doc-91 with right issuer/audience access token succeeds at Document API.
2. Export Worker with production identity and valid job grant reads exact doc-91; Data API returns **approved DTO**.
3. Approved CI workflow on protected ref/environment assumes narrow deploy role and deploys valid artifact.
4. Planned key/certificate rotation causes no service disruption beyond designed windows.
5. Revoking user A does not break legitimate access for user B or unrelated workloads.

### 16.3. Test Execution Paths, Not Just Helpers

A unit test checking `isAuthorized()` returns false does not prove a new endpoint **actually called** it. Include:

- **Verifier tests:** tokens/certs against issuer, audience, type, expiry, key rotation.
- **Policy tests:** action/resource/tenant/delegation and role changes.
- **Integration tests:** Data API, DB roles/RLS, Job Service, KMS/IAM with real identities.
- **End-to-end tests:** user → gateway → service → job → worker → storage.
- **Drift tests:** live post-deploy IAM/mesh/CA/trust policies match approved state.

### 16.4. Mutation Testing to Confirm Tests Catch Real Bugs

In an authorized test environment, temporarily:

1. Remove the verifier's `audience` check.
2. Remove the grant's `documentId` constraint.
3. Broaden CI federation from one workflow to the entire organization.
4. Add `export-worker-staging` to the production workload allowlist.

At each step, the test suite must fail. If it stays green, tests likely cover only the happy path or disconnected helpers.

Never run unauthorized exploitation tests on production or out-of-scope systems.

## 17. When Trust Verifiers or Issuers Fail: Fail Securely

| Failure | Safe Design | Common Mistake |
|---|---|---|
| Cannot fetch JWKS | Use only policy-trusted cached keys, or reject unverified tokens | Disabling signature verification |
| Issuer URL changes | Verify approved config and metadata source | Reading issuer from token and fetching arbitrary key URL |
| Certificate expired | Reject invalid peer and rotate on schedule | Disabling certificate verification |
| OCSP/CRL unavailable | Enforce approved revocation policy by risk tier | Defaulting to "not revoked" without checking |
| Job Policy Service timeout | Grant no unverified read permissions | Using `tenantId` from queue as authority |
| Clock skew | Allow small protocol-governed skew | Extending token validity indefinitely |
| Grant lacks audience | Reject if profile requires audience | Letting all APIs accept the same grant |
| Tenant mismatch | Return no data; audit denial per policy | Dropping tenant filter so query returns rows |
| CI OIDC fails | Grant no deploy role from unproven source | Reusing shared hardcoded cloud admin key |
| User revoked | Enforce session/grant/resource policy | Treating unexpired token as immutable privilege |
| Mandatory audit fails | Reject special operation or use approved durable channel | Allowing sensitive actions with zero trail |

**Fail securely** does not mean all requests must stop if an issuer has an outage. Public unauthenticated features can continue. Yet wherever trust evidence is required, **never manufacture evidence or open new privileges**.

### 17.1. Be Careful With Trust Decision Caches

Caching token verification, membership, or policy results improves performance yet requires:

- Keys binding issuer, audience, token profile, subject, and policy version.
- TTL no longer than committed validity/revocation bounds.
- Invalidation rules when roles, memberships, or issuers change.
- Never reusing tenant A's `ALLOW` result for actor or tenant B.
- Tested fallback behavior when cache is unavailable.

A verified token does not mean resource authorization remains **eternally** valid.

## 18. Observing and Detecting Post-Deployment Trust Drift

Suppose the approved architecture states:

- Admin API accepts only audience `admin-api-prod`.
- Export Worker uses only workload identity `export-worker-prod`.
- CI production role grants only to one approved release workflow.
- Data API verifies job grants and tenants on every read.

Six months later, a "quick fix" enables wildcard audiences, a ServiceAccount gets extra DB grants, and staging shares the production CA. The system operates smoothly while **trust relationships have drifted**.

### 18.1. Reconciling Three States

| State | Required Evidence |
|---|---|
| **Security baseline** | List of issuers/anchors, audiences, workload IDs, permissions, and forbidden edges |
| **Desired configuration** | IdP/client configs, CA/mesh policies, IAM trust, Kubernetes RBAC, CI workflows, resource grants |
| **Actual configuration** | Live accepted issuers/keys/roles and effective runtime permissions |

Verify by reading configs **and executing controlled probes**: wrong-audience tokens rejected, staging identities blocked from production, workers barred from cross-tenant reads, and unapproved-branch CI denied roles.

### 18.2. Warning Signs

- New unapproved issuer/CA appears in trust stores.
- Role trust policies widen from one repo to wildcards.
- App A's access tokens start working on API B.
- Spikes in wrong-audience/issuer tokens or certificate identity mismatches.
- Workers attempting to mint grants for out-of-job documents.
- Unusual spikes in Admin API or KMS calls from low-privilege workloads.
- Revoked keys still observed being accepted by resource servers.
- Deploy accounts holding rights to edit the IAM or audits governing themselves.

Never log raw tokens/private keys for debugging convenience. Telemetry should capture identifiers, actor/workload, issuer ID, audience, action, decision, and reason codes within allowed bounds.

### 18.3. What Do Audits Prove?

Logging `iss=trusted-idp` and `signature=valid` helps, yet does not prove resource authorization. Execution-point audits should link:

- Verified actor or workload identity.
- Token/grant issuer and matching evidence type.
- Audience, action, resource/tenant, policy version, and decision.
- Job/delegation ID if present.
- Timestamp, request correlation, and actual outcome.

Audits must exclude raw tokens, credentials, or unnecessary sensitive contents. Rights to edit/delete evidence must stay isolated from logged workloads.

## 19. Practical Exercise: Verifying the Trust Chain of a Document Platform

### 19.1. Current State

A SaaS platform runs development, staging, and production. Users authenticate via OIDC; services talk over mTLS; workers pull jobs from queues and use grants to read data.

```text
User -> Browser -> Gateway -> Document API -> Queue -> Export Worker
                                                |           |
                                                v           v
                                               IdP      Data API
                                                         |
                                                         v
                                                      Documents DB

CI -> Cloud Federation -> Production Deploy Role

Current configuration:
  1. Document API and Admin API share the same JWT verifier function.
     It checks only signatures via JWKS, ignoring audience/token type.
  2. Staging and production workloads share one mTLS trust store.
     Data API checks only that certs have a valid CA, ignoring workload SAN.
  3. Queue lets any internal service publish.
     Payload holds tenantId, documentId, actorId, role, jobId.
  4. Export Worker trusts the full payload and queries DB via app_shared.
     app_shared holds SELECT on all tables of all tenants.
  5. Job Service issues grants based on queue tenantId/documentId
     without verifying user permissions or job status.
  6. CI production role accepts any OIDC subject starting with
     the organization name, including experimental repo workflows.
  7. A deploy account can edit the CI trust policy itself.
  8. When JWKS fails to load, API skips signature verification for 60 seconds.
  9. AuthZ cache retains ALLOW for 24 hours without revocation invalidation.
 10. Audit logs only "executor=app_shared" with no trusted actor/job.
```

### 19.2. Tasks

1. **Draw the trust graph:** specify trust anchors, issuers, verifiers, subjects, audiences, delegation hops, and data boundaries.
2. **Distinguish each relationship:** at least six cases having "valid evidence" yet **insufficient authority**.
3. **Propose JWT policies:** which token types/audiences may Document API and Admin API accept? Where are ID tokens used?
4. **Bind mTLS:** how to check workload identity/tenant/trust domain at Data API; why is a valid CA not enough?
5. **Design Job Service:** define authoritative sources for actor, tenant, document, job status, and scoped worker grants, preventing self-widening.
6. **Split DB credentials:** replace `app_shared` or route data access through one scoped executor; note limitations if unsplit immediately.
7. **Narrow CI federation:** define repo, workflow, environment/ref, owner, and production deploy role limits.
8. **Choose fail-secure and revocation rules:** fix JWKS outages, permission revocations, and cache lifetimes.
9. **Design audits:** capture actor, executor, issuer, audience, job, resource, decision/outcome; exclude raw tokens.
10. **Write tests:** at least eight negative tests, three positive tests, and one mutation test proving the suite catches policy widening.
11. **Write an ADR:** accepted trust anchors, authority forwarding rules, tradeoffs, and residual risks.

### 19.3. Reference Solution Guidance

**Core flaws:** JWT verifier fails to bind tokens to audience/purpose; mTLS trusts shared CA without distinguishing workloads; queue payloads act as authority; shared DB credentials bypass data owners; Job Service issues grants from caller-asserted data; CI trust policy is overly broad; deploy account can self-open privileges; fail-open on JWKS failure; overly long ALLOW caches; audits lack provenance.

**Target architecture:** Each resource API verifies tokens against exact issuer/audience/type and enforces resource AuthZ. Data API authenticates concrete workloads and checks grants by job/tenant/document/action/TTL/subject. Job Service reads authorized job records rather than trusting queue roles/tenants; DB roles or Data API enforce scope. CI accepts only approved workflows/refs/environments with narrow deploy rights; trust policy changes go through separate identities/workflows. Never skip verification on JWKS outages; bound caches and add invalidation.

**Sample negative tests:** ID token calling Data API rejected; Document API token calling Admin API rejected; staging mTLS workload denied by production Data API; worker using doc-91 grant to read doc-92 denied; canceled job reads no further data; unauthorized producer cannot enqueue jobs; test-repo CI workflow denied production role; post-revocation cached requests blocked beyond policy bounds.

**Sample positive tests:** Authorized user reads doc-91 with right-audience access token; production Export Worker with valid job/grant exports exact doc-91; approved release workflow deploys valid artifact without cloud admin role.

**Residual risks:** Compromising an issuer or Job Grant Service lets attackers forge multiple proofs; protect keys, grant-issuance rights, point-of-use resource bounds, and independent audits. A worker holding a valid grant can expose data within its active job upon RCE; enforce runtime isolation, quotas, and revocation capability.

## 20. Sample Architecture Decision Record

```text
ADR-079: Verifying Trust Relationships for APIs, Workers, and CI Federation

Context:
- Multi-tenant SaaS spans OIDC, mTLS, queues, data services, and CI/CD.
- A valid signature/certificate does not guarantee resource authorization.
- Every receiver must verify issuer, subject, audience, scope, trust domain,
  and delegation paths fitting the use case.

Decision:
- Each API enforces its own token verifier with supported profile, expected
  issuer, audience, token type, algorithms/keys, and validity rules.
- Never accept OIDC ID tokens as access tokens at resource servers.
- mTLS authenticates workloads; AuthZ separately determines action/resource.
- Never grant permissions merely because certs share a common CA.
- Job Grant Service issues grants strictly from approved job records/actors;
  grants bind workload subject, Data API audience, tenant, document,
  action, TTL, and revocation state.
- Data API and storage enforce scope at point of use; workers must not
  query DB with shared admin credentials.
- CI production federation requires valid repo/workflow/ref/environment,
  narrow deploy rights, and approvals; CI cannot edit its own trust policy.
- Never widen issuer, audience, CA, scope, or skip signatures on verifier errors.
- Trust anchors, role bindings, and policies change via separate review/audit.
- Periodically verify actual state, key rotation, revocation, and trust drift.

Options Not Chosen:
- Trusting any token signed by one issuer across all APIs.
- Treating every cert under the same CA as identical workload privilege.
- Letting queue payloads or shared DB roles determine job scope.
- Giving CI roles permission to alter the trust policy protecting them.

Tradeoffs:
- Adds per-service verifier configs, grant lifecycle, and policy overhead.
- Introduces Job/Policy Service call latency and issuer/key rotation complexity.
- Must handle outages, caching, and revocation without failing open.

Acceptance Tests:
- Wrong issuer, audience, token type, key, SAN, scope, and tenant rejected.
- Jobs with wrong document, expired, or canceled cannot read data.
- Staging workloads/CI receive zero production privileges.
- DB/Data API deny out-of-scope access using real credentials.
- JWKS or grant policy outages create no new sensitive privileges.
- Legitimate requests and pipelines continue working.
- Audits link actor, executor, grant, action, resource, decision, and outcome.

Residual Risks:
- Issuers/CAs/Job Grant Service concentrate authority; protect keys,
  partition trust appropriately, and maintain revocation/response runbooks.
- Active tokens/grants or already-emitted data can be abused within valid
  privilege bounds; enforce short TTLs and egress controls.
```

## 21. Pre-Deployment Trust Relationship Verification Checklist

- [ ] Built a trust graph clearly classifying trust anchors, issuers/CAs, verifiers, subjects, audiences, and delegation hops.
- [ ] For every trust edge, stated the **exact attributes** the issuer is authorized to assert.
- [ ] Never inferred resource AuthZ from passing AuthN or signature verification.
- [ ] Distinguished ID tokens, access tokens, refresh tokens, client certificates, and job grants.
- [ ] Resource APIs verify issuer/audience/token type, timestamps, and algorithms/keys via trusted verifiers.
- [ ] Verifiers never adopt arbitrary issuers/JWKS/algorithms from tokens or requests without policy.
- [ ] Defined JWKS metadata, caching, key rotation, and unknown-key/outage policies.
- [ ] TLS/PKI verifies certificate chains, hostnames/SANs, validity, and usage per suitable profile.
- [ ] mTLS client identities map to specific workloads/trust domains and actions, never a shared CA alone.
- [ ] Staging/dev workloads cannot implicitly use production identities or trust.
- [ ] User identity, membership, roles, and resources are evaluated separately in multi-tenant contexts.
- [ ] All delegations/job grants constrain subject, audience, action, resource, tenant, and lifetime.
- [ ] Delegated services cannot re-issue broader privileges or forward out of policy.
- [ ] Queue producer ACLs are never treated as job/tenant authorization proof.
- [ ] Data APIs/repositories/DB/storage restrict access to exact resources without routine shared-admin bypasses.
- [ ] CI/cloud federation binds issuer, audience, repo, workflow, ref/environment, and approvals.
- [ ] Build/deploy identities cannot widen their own IAM trust relationships.
- [ ] Revocation policies and acceptable revocation lag exist for tokens, certificates, jobs, and memberships.
- [ ] `ALLOW` decision caches have bounds/invalidation and never cross actor/tenant/audience boundaries.
- [ ] Verifier, IdP, PKI, policy, or network dependency failures never automatically widen trust.
- [ ] Root CAs, issuers, trust stores, signing keys, and role policies have owners, change workflows, and audits.
- [ ] Post-deploy monitoring checks trust drift, actual permissions, and live credential-issuance rights.
- [ ] Audits separate actor, executing workload, delegation/job, action, resource, policy version, and outcome.
- [ ] Logs exclude raw tokens, private keys, secrets, and unnecessary documents.
- [ ] Negative tests cover wrong issuer, audience, token type, SAN, scope, tenant, expiry, and revocation.
- [ ] Tested unauthorized staging/PR/workflow CI attempts and control-plane privileges using real identities.
- [ ] Positive tests cover legitimate users, jobs, and workflows; rotation causes no unplanned outages.
- [ ] Incident response plans exist if an issuer/CA/Job Grant Service or deploy account is compromised.
- [ ] Decisions, tradeoffs, shared dependencies, and residual risks are recorded in an ADR.

## 22. Self-Assessment Questions

1. Does a validly signed token prove a user may read every document? Why?
2. How do trust anchor, issuer, verifier, subject, and audience differ?
3. Why does A trusting B to verify identity not mean A allows B to grant admin roles to C?
4. In TLS/PKI, why must a valid chain with a mismatched SAN still be rejected?
5. Do certificates signed by the same CA give two workloads identical permissions?
6. What is the core difference between an ID token and an access token?
7. Why is verifying a JWT signature without checking issuer/audience/token type insufficient?
8. What vulnerabilities arise if a verifier fetches the JWKS URL from a caller-sent token?
9. What does mTLS prove about a calling service? What does it leave unproven about the end user?
10. When Document API creates an export job, should the worker trust the queue's `tenantId` as proof of permission?
11. Which attributes should a delegated grant bind to prevent privilege expansion?
12. When service A receives a grant intended for Data API, may it forward that grant to Admin API?
13. Why is restricting CI federation solely by `issuer=trusted-ci` insufficient?
14. What risk remains when a protected production workflow runs malicious build dependencies?
15. How do RLS/DB roles help if an application service is compromised? What limits remain?
16. How do rotation, revocation, and removing a trust anchor differ?
17. Why can long-lived `ALLOW` caches break permission revocation policies?
18. When JWKS fails to load, why is skipping signature checks a fail-open flaw?
19. What must be verified to prove production does not unexpectedly trust staging workloads?
20. Which fields should audits record to distinguish initiating user from executing worker?
21. How can tests prove a new API not only **contains** an authorization helper, but genuinely **enforces** it?
22. If an issuer or Job Grant Service is compromised, which independent defenses shrink the blast radius?

**Key takeaway:** **Verifying a trust relationship means verifying scoped, purpose-bound, and time-bounded trust — never just checking a signature or encrypted connection.** An issuer, CA, or workload trusted for authentication is not implicitly authorized to grant data access, admin rights, or onward delegation. Bind exact issuer, subject, audience, action, tenant, resource, and delegation at each receiver; protect trust anchors and policies from self-expansion; verify revocation, fail-secure behavior, actual state, and bypass paths. Combining point-of-use authorization, least privilege, compartmentalization, defense in depth, and negative testing makes hierarchical trust an architecture that can be rigorously evaluated and safely operated.
