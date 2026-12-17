# Brokered capability

> **Chapter:** Secure architecture patterns  
> **Topic:** Brokered capability (controlled capability issuance via a broker)  
> **Context:** Security Design — Secure Design Principles. Apply least privilege, secure defaults, defense in depth, and fail-secure error handling; establish trust boundaries, reduce attack surface, and validate architectural decisions before deployment.

## Learning objectives

After this lesson, learners can:

1. Explain **capability**, **capability broker**, and **brokered capability**, and their role in security architecture.
2. Contrast capability-based authorization with ambient authority, RBAC/ABAC, broad API keys, and typical access tokens.
3. Design trust boundaries so clients or services cannot claim privileges arbitrarily, receiving instead purpose-bound broker-issued capabilities.
4. Constrain capabilities by **resource, action, tenant, holder, audience, expiration, usage count, and context** per policy.
5. Analyze risks of confused deputy, bearer token leaks, replay, broker spoofing, privilege escalation, and lingering grants after user revocation.
6. Compare stateful opaque random tokens, verifiable signed tokens, and broker-mediated invocation models.
7. Build API contracts, issuance/redemption/revocation flows, auditing, and fail-secure error handling.
8. Perform threat modeling, negative testing, and pre-deployment architecture reviews.

## 1. What is a brokered capability?

A **capability** is a reference or authorization artifact enabling its holder to perform a defined set of operations on a specific resource under explicit constraints. A security-useful capability must be **unforgeable or infeasible to forge by design**, carry clear scope, and be verified at the point of use.

**Brokered capability** is an architectural pattern in which an authoritative **broker** evaluates requests on the system's behalf and **issues, delegates, or mediates a bounded capability**. Requesters never hold pre-existing broad access to all resources; they receive narrowed authority only when justified and strictly within granted bounds.

Example: an application allows users to download reports from object storage. Instead of handing bucket-wide read keys to the browser, the backend verifies account, tenant, and report permissions; a broker then generates a download capability able to read **one object** for **a short window**. The browser uses that temporary capability to fetch the file.

~~~text
Without brokered capability:
  Browser -> receives storage secret able to read entire bucket
  Browser -> picks any object key arbitrarily

With brokered capability:
  Browser -> Report API: requests download of report R7
  Report API -> Broker: checks actor + tenant + R7 + action=read
  Broker -> Browser: short-lived grant for that specific object
  Browser -> Storage/Redemption endpoint: redeems grant within scope
~~~

**Core idea:** the broker shifts the model from "this service always holds broad privileges" to "a specific action runs solely through a controlled, issued capability."

### 1.1. Distinguishing "authorized" from "completely safe"

Brokered capabilities shrink standing privileges and cap damage upon misuse, yet do not guarantee absolute safety:

- The broker itself can have bugs or be compromised.
- Bearer-style tokens can be stolen and used within their lifetime.
- Access links can be cached, logged, leaked via referrer headers, or shared.
- Once bytes are downloaded, copies cannot be automatically revoked.
- Small permissions invoked repeatedly can still inflict major harm.

Therefore, protect **both issuance and enforcement points**, instrument telemetry, support revocation checks, and apply complementary limits.

## 2. Foundations: capabilities bind authority to resources

In a capability model, access rights are represented by an object, handle, or token **presented** to perform an action. A capability may take the form of:

- An unforgeable object reference in an object-capability runtime.
- A high-entropy opaque random token looked up by servers in a database.
- A digitally signed credential carrying action, resource, audience, and expiration claims.
- A signed URL scoped to a concrete resource and operation.
- An OS/broker-provided file descriptor or handle passed to a sandboxed process.

### 2.1. Three elements of a capability

| Element | Meaning | Question |
|---|---|---|
| **Target object** | Specific resource or destination service | Which file, report, or object key? |
| **Rights** | Permitted set of operations | Read, append, write, delete, or sign? |
| **Proof / invocation authority** | Handle, reference, token, or cryptographic binding | How does the verifier know the right was not forged? |

Production designs often add constraints such as tenant, expiration, audience, holder binding, policy version, or usage limits. Not every capability requires every constraint; select based on the threat model.

### 2.2. A capability is not merely a resource name

An object ID like `report_id=R7` **is not automatically a capability**. If an API lets anyone who knows `R7` read the report, it has accidentally turned an identifier into a shared access secret. Valid capability designs must clarify:

- Is the identifier guessable?
- Is authorization proof separated from the resource ID?
- Are permissions checked against resource, tenant, and action?
- If the ID leaks, does exposure exceed allowed limits?

Hard-to-guess GUIDs or UUIDs do not substitute for authorization in standard access models.

## 3. What is a broker and where does it enforce control?

A **capability broker** is an intermediary responsible for verifying or selecting permissions and issuing capabilities. It may:

1. Authenticate the principal and business request.
2. Verify the requester's underlying authority.
3. Determine the minimum resource/action/scope required.
4. Mint an unforgeable, tamper-resistant capability.
5. Audit issuance, enforce caps, and handle revocation where supported.
6. Enable consumers to exercise scoped rights without receiving long-lived administrative credentials.

### 3.1. Two common broker models

**Issuance broker:** issues grants while consumers present them directly to resource servers—for example, a short-lived token to read one object.

**Mediating broker:** holds the underlying privileges and executes actions on the consumer's behalf after checking every request—for example, a sandbox opening a file only through a file-access broker without direct filesystem access.

| Property | Issuance broker | Mediating broker |
|---|---|---|
| Enforcement check points | At capability issuance (plus verifier check) | At consumer request and broker execution |
| Data access path | Consumer may contact resource server directly | Consumer routes through broker |
| Immediate revocation | Depends on token format and verifier statefulness | Can evaluate current policy on every call if designed to |
| Availability coupling | Broker need not be online while valid tokens exist | Broker typically must remain online for all calls |
| Primary risk | Token theft, wrong scope/TTL, slow revocation | Broker becomes a high-privilege choke point and bottleneck |

Never conflate both models into a blanket promise that "access can always be revoked instantly." Revocation depends on the actual architecture.

## 4. Why this pattern fits secure architecture patterns

Secure design principles demand:

- **Least privilege:** issue only the authority required for one task.
- **Secure defaults:** deny access without a valid capability.
- **Fail secure:** deny or defer when verification fails; never default-allow.
- **Defense in depth:** enforce controls at both broker and resource server.
- **Complete mediation:** eliminate direct paths bypassing checks.
- **Minimize attack surface:** keep broad credentials out of untrusted clients or plugins.
- **Separation of duties:** separate requesters, approvers, issuers, and executors where needed.

Brokered capabilities realize these principles via **controlled authority issuance**, provided capability paths and alternate access paths are governed consistently.

### 4.1. Where should broad authority live?

In sound architectures, broad credentials reside solely within tightly restricted domains such as the broker or authoritative service. Consumers receive strictly narrowed capabilities.

Example:

| Component | Privileges needed | Privileges unnecessary by default |
|---|---|---|
| Browser | Read exact object via short-lived grant | Read entire buckets, list other tenants' objects |
| Report API | Authenticate user, look up report, request grant | Mint grants for arbitrary resources without policy checks |
| Broker | Verify/issue grants per policy using protected signing keys | Alter user roles or access unrelated business data |
| Storage/resource server | Verify grant then serve exact object | Trust client-altered object keys or expired grants |
| Notification service | Send outcome notifications | Hold storage admin keys or mint arbitrary grants |

## 5. From ambient authority to on-demand scoped grants

**Ambient authority** is privilege sitting implicitly in an execution environment that code can exercise without receiving task-specific authorization—such as a process holding cloud credentials covering all buckets, or an in-app plugin able to read the user's whole filesystem.

When such a process handles lower-trust inputs, ambient authority creates **confused deputy** risks: a lower-privileged party steers a higher-privileged service into executing unauthorized actions.

### 5.1. Confused deputy example

A document-preview service holds permissions to read the entire storage repository. Clients supply arbitrary object names, and the service reads them under its own privileges.

~~~text
Attacker -> Preview API:
  object_key = tenant-B/private/report.pdf

Preview API:
  holds storage.read(all)
  trusts object_key from request
  returns data to attacker
~~~

The service acts as a deputy, exercising its broad authority on caller-controlled parameters. Obfuscating `object_key` into random strings does not fix the root flaw.

### 5.2. Fixing with brokered capabilities

- API resolves the user principal from authenticated context.
- API looks up resource `R7` inside the verified tenant.
- Policy checks whether the user may preview `R7`.
- Broker mints a short-lived capability: `action=read_preview`, `resource=R7`, `tenant=T9`, `audience=preview-service`.
- Preview service accepts only valid capabilities and binds them to the actual object.
- The service never accepts arbitrary object paths as sufficient proof to read.

A broker **does not automatically stop confused deputy attacks** if it lets callers request capabilities for any object, or if the preview service exposes another endpoint still using broad credentials.

## 6. Designing trust boundaries

~~~mermaid
flowchart LR
    C["Low-trust client / plugin"] --> A["Application/API"]
    A --> I["Identity verifier"]
    A --> P["Policy engine"]
    A --> B["Capability broker"]
    B --> K[("KMS or grant store")]
    B --> C
    C --> R["Resource server"]
    R --> K
    R --> D[("Object / data")]
    B --> AUD[("Issuance audit")]
    R --> USE[("Redemption audit")]
~~~

This diagram illustrates an issuance broker. Grants from broker to client may flow through the application/API or a controlled return channel. Not every path must call KMS on each redemption; that depends on how capabilities are verified.

### 6.1. Boundaries and trust conditions

| Boundary | Untrusted claims | Controls |
|---|---|---|
| Client -> API | Client-sent `user_id`, `tenant_id`, `resource_id`, `action` | Authentication, validation, resource-based authorization |
| API -> Broker | Service request to mint a grant | Workload identity, mint authorization, scope, policy binding |
| Broker -> Grant store/KMS | Secrets, signing keys, grant mappings | Least privilege, key protection, transactions, audit, rotation |
| Client -> Resource server | Token/grant, HTTP method, path, headers | Token verification, scope/audience/action/expiry, resource binding |
| Resource server -> Data store | Object key/path, data to return | Storage IAM, tenant isolation, path-traversal prevention |
| Services -> Audit | Actor, decision, `grant_id`, outcome | Tamper resistance, filtering tokens and sensitive data |

Crucially, the **issuance** boundary and **redemption** boundary do not always coincide. Checking permissions solely at issuance may fall short if resource ownership or policies change before redemption.

## 7. Defining capability scope

A narrow capability typically defines multiple dimensions:

~~~text
Capability =
  issuer,
  audience,
  subject or holder binding (if applicable),
  tenant,
  resource,
  action,
  constraints,
  issued_at,
  not_before,
  expires_at,
  grant_id or nonce,
  policy/version context (when needed)
~~~

Not every field must appear inside the token itself. With opaque tokens, most attributes reside server-side. Regardless of encoding, the resource server must understand and enforce them.

### 7.1. Minimum privilege scope

| Dimension | Overly broad privilege | Narrowed privilege |
|---|---|---|
| Resource | Bucket of all reports | Specific report `R7` / object `O9` |
| Action | `read`, `write`, `delete` | `read`/`download` |
| Tenant | All organizations | Tenant `T9` |
| Recipient | Any service | `audience=download-service` |
| Time | Non-expiring | Short window matching threat model |
| Usage | Unlimited uses | Single-use or quota-capped if enforced |
| Data scope | Entire file/DB | Required slice only, where infra supports |
| Delegation | Arbitrary onward delegation | Forbidden or strictly attenuated |
| Environment | All environments | Specific production resource |

Note that **a short TTL does not cure overly broad scope**. A token granting read access to an entire bucket for 60 seconds still enables massive data exfiltration.

### 7.2. Do not confuse scope with descriptive metadata

A claim like `purpose=report-export` helps document intent, yet provides security value only when verifiers **enforce policy against it**. If the resource server ignores the claim, it is merely decorative data.

Likewise, `tenant_id` inside a token fails to isolate tenants unless the resource server reconciles it against the actual object being read.

## 8. How can capabilities be represented?

### 8.1. Opaque random tokens

The broker generates a high-entropy random token and stores grant metadata in a separately protected store. Clients see only an unguessable string. Resource servers look up the token (or its digest) and verify state/permissions.

**Strengths:** straightforward per-grant revocation, use-count enforcement, and state updates when backed by an authoritative store.

**Trade-offs:** requires lookups, high availability, state storage, and grant-store security; verifiers depend on the broker/store.

### 8.2. Signed self-contained tokens

The broker signs claims covering issuer, audience, resource, action, and expiration. Resource servers verify signatures, trust anchors, and constraints without necessarily calling the broker on every request.

**Strengths:** local verification, reduced lookup overhead and runtime coupling to the issuer.

**Trade-offs:** early revocation requires denylists, state introspection, short TTLs, or key rotation; demands careful key management and rejection of wrong issuers/audiences/algorithms.

### 8.3. Object references or handles

In sandboxed/process environments, brokers can hand out **handles** such as file descriptors pointing to already-opened resources under verified permissions. Sandboxed code receives only the granted descriptor rather than filesystem-wide access.

**Strengths:** eliminates ambient filesystem rights and path-parsing bugs. **Limits:** platform/runtime-specific; descriptors must not leak across unintended boundaries.

### 8.4. Mediated invocation

Consumers never receive direct tokens for resource servers; instead, they ask the broker to perform actions. The broker holds infrastructure credentials and checks permissions on every call.

**Strengths:** per-call control, unified auditing, dynamic policy checks. **Trade-offs:** broker bears traffic load, availability burden, and payload-handling responsibilities.

### 8.5. Comparison matrix

| Property | Opaque token | Signed token | Mediated broker |
|---|---|---|---|
| Verification at use | State lookup | Verify signature/claims, optional state lookup | Broker checks before execution |
| Fast revocation | Feasible when all verifiers check current state | Requires denylist/introspection/short TTL/rotation | Can check current policy per call |
| Stolen token reusable? | Yes if bearer | Yes if bearer | Depends on session/capability to broker |
| Online state store dependency | Usually yes | Not strictly required | Broker usually must be online |
| Quotas / use counts | Stored transactionally | Requires state if exact counts needed | Counted directly at broker |
| Blast radius | Per-token scope and store permissions | Token scope and signing key | Broker privileges and execution controls |

## 9. Brokered capability and other authorization models

Capability-based security does not necessarily replace RBAC or ABAC. Many systems use **RBAC/ABAC to decide whether to issue a capability**, then use the capability to enforce narrow rights downstream.

| Model | Primary focus | Combined example |
|---|---|---|
| **RBAC** | Subject roles | `report-viewer` role may request grants for permitted reports |
| **ABAC** | Subject, resource, action, context attributes | Mint grant only if tenant matches, report is unlocked, and policy permits |
| **ACL** | Resource-attached permission lists | Broker checks ACL then mints read capability for that exact object |
| **Capability** | Scoped token/handle carrying object rights | Resource server accepts only grants matching exact resource/action |
| **Brokered capability** | Authoritative point issuing or mediating capabilities | Client lacks broad storage keys, receiving only short-lived grants |

A service presenting a valid capability may **not be the originating user**; when user identity matters, bind holder identity or delegation context per policy. Bearer capabilities prove possession of the token, not who is holding it.

## 10. Core example: brokered report downloads

Suppose a multi-tenant SaaS manages reports. User `U42` belongs to tenant `T9` and may read report `R7`. Object storage keeps the file at object `O7` in a controlled bucket.

### 10.1. Issuance and redemption flow

~~~mermaid
sequenceDiagram
    participant U as User
    participant API as Report API
    participant P as Policy
    participant B as Capability broker
    participant G as Grant store / Signer
    participant D as Download endpoint
    participant S as Object storage
    U->>API: Request download of R7
    API->>API: Verify session and tenant
    API->>P: authorize U42, read, R7
    P-->>API: allow or deny
    alt allow
        API->>B: Mint scoped read grant for O7/T9
        B->>B: Verify workload caller and requested scope
        B->>G: Create grant / sign claims
        B-->>API: Short-lived capability
        API-->>U: Capability + expiry
        U->>D: Redeem capability for download
        D->>D: Verify scope, audience, state, expiry
        D->>S: Read authorized object O7
        S-->>D: Data
        D-->>U: Authorized bytes
    else deny
        API-->>U: Deny download grant
    end
~~~

Multiple control points protect this flow:

1. **API** extracts user identity from verified authentication context.
2. **API/Policy** checks authorization on **actual report R7**, not just trusting client-supplied `report_id`.
3. **Broker** verifies the calling workload may mint grants and prevents scope inflation beyond original authority.
4. **Grant store/signer** creates an unforgeable credential scoped to resource/action/tenant/audience/expiry.
5. **Download endpoint** verifies the capability matches the exact current object.
6. **Storage IAM** restricts the endpoint to reading only needed object scopes where possible; browsers never receive broad access keys.
7. **Audit** logs issuance and redemption/failure decisions without storing secret token values.

### 10.2. Caveats regarding signed URLs

A pre-signed object-storage URL resembles a brokered capability if the backend issues it only after authorization and bounds object, HTTP method, TTL, and policies.

However:

- URLs are typically **bearer capabilities**: anyone possessing a valid URL can use it within bounds.
- Many storage backends lack instant per-URL revocation; revocation may require credential expiry, bucket policies, object versioning, or permission edits depending on platform.
- URLs can leak via logs, analytics, screenshots, clipboards, browser histories, or referrer headers in some flows.
- Once downloaded, deleting the URL does not erase copies already fetched.
- If user access is revoked after URL issuance, the architecture must define how long already-issued grants remain valid.

Never promise "instantaneous revocation" when redemption hits object storage directly without supporting controls.

## 11. Threat model specific to brokered capabilities

| Threat | Actor / exploit path | Control |
|---|---|---|
| **Unauthorized minting** | Under-privileged service asks broker for admin capabilities | Workload identity, action/resource/scope authorization, rate limits |
| **Scope escalation** | Caller requests `read_all` instead of `read R7` | Broker caps grants at or below original authority; policy validation |
| **Confused deputy** | Service with storage admin privileges reads client-supplied object keys | Resource binding checks and object-bound capabilities |
| **Token theft** | Bearer token leaks via logs, URLs, telemetry, crash dumps | Redaction, TLS, short TTLs, audience and holder binding where feasible |
| **Replay** | Reusing tokens or replaying events | Expirations, nonces/`jti`, replay state where needed, idempotency |
| **Cross-tenant** | `T9` capability used to fetch `T12` object | Tenant binding in both grant and resource server/DB |
| **Cross-service** | Download token presented to delete API | Audience/action binding and per-endpoint policies |
| **Resource substitution** | Client swaps object key after getting grant for `R7` | Server-bound resource IDs/object keys; reject arbitrary paths |
| **Excessive grant lifetime** | Stale tokens remain usable after permission changes | Bounded TTLs, revocation strategies, risk-matched re-checks |
| **Broker compromise** | Attacker steals signing key and mints freely | KMS/HSM, least privilege, approvals, audit, rotation, incident playbook |
| **Verifier misconfiguration** | Accepting tokens from wrong issuers or weak algorithms | Allowlist algorithms/issuers; verify signatures/audience/expiry |
| **Information leakage** | Errors reveal object names or confirm another tenant's report | Minimal responses, consistent 403/404 per threat model |
| **Availability abuse** | Flooding mint or redeem endpoints | Rate limits, quotas, circuit breakers, backpressure |
| **Internal bypass** | Service retains direct admin-credential access path | Network/IAM restrictions, complete mediation, tests across side paths |

Threat models must span **the broker, grants, resource servers, key management, data stores, logging paths, and any remaining broadly privileged components**.

## 12. Bearer capabilities and proof-of-possession

Many URL or opaque capabilities are **bearer**: possession grants use. They are convenient yet must be treated as sensitive secrets.

### 12.1. Bearer tokens do not identify the presenter

If `U42` forwards a URL to `U99`, and the system allows anyone holding that URL to download, the resource server may not distinguish `U42` from `U99`. This may be **intended sharing behavior** or a **policy violation**, and must be decided before selecting a capability format.

### 12.2. Sender-constrained capabilities

Some protocols bind tokens to proof of key possession, such as mutual TLS or proof-of-possession schemes like DPoP when properly implemented. Someone stealing the token without the matching private key cannot easily redeem it where verified.

Note carefully:

- Resource servers must verify holder proof on **every protected use**.
- Tokens and proofs must bind to exact audience, method, endpoint, and protocol constraints.
- Never let proof-of-possession replace resource authorization checks.
- In browsers, key storage, multi-device sync, and cross-origin behavior require separate review.
- Not all object-storage presigned URLs support custom holder binding.

### 12.3. Matching design to purpose

| Scenario | Appropriate capability |
|---|---|
| Sharing a time-limited public document view link | Narrow bearer grant may fit if resharing is allowed by policy |
| User downloading sensitive reports | Broker-mediated download or session/holder-bound grant where feasible |
| Service-to-service sensitive job execution | Scoped delegation bound to workload identity, action, and job state |
| Low-trust plugin reading one chosen file | Broker-issued specific handle avoiding broad filesystem exposure |

## 13. Narrowing authority during delegation (attenuation)

**Attenuation** means deriving a capability **no stronger than** the original capability. For instance, someone holding read/write access on a document can delegate **read-only for 2 minutes** to a helper service, never arbitrary admin access across all documents.

### 13.1. Subset relationship

If the original grant is:

~~~text
Parent capability:
  resource = report R7
  actions = {read, export}
  tenant = T9
  expires_at = 10:30
~~~

A valid attenuated delegation could be:

~~~text
Child capability:
  resource = report R7
  actions = {read}
  tenant = T9
  expires_at = 10:20
  audience = preview-service
~~~

Invalid if the child specifies `resource=all_reports`, `action=delete`, `tenant=T12`, or an expiration past the parent's without independent authority.

### 13.2. Rules for issuing child grants

- Target resources must be a subset of or equal to the parent grant.
- Actions may only narrow; never add ungranted sensitive actions.
- Expiration must not outlive the parent grant when chained.
- Tenant and audience must match delegation policies.
- Prevent unbounded delegation chains or consumer self-minting without broker/policy checks.
- Preserve parent/child traceability for audits and cascading revocation.
- Never trust caller-supplied `parent_grant_id` values without verifying actual authority.

Attenuation works well for agents, workers, plugins, and integrations, though wider delegation demands stricter clarity on who can hold and redeem capabilities.

## 14. Grant lifecycle: issuance, use, expiration, revocation

~~~mermaid
flowchart TD
    R["Request grant"] --> V["Verify caller and resource permissions"]
    V --> A{"Authorized?"}
    A -->|No| D["Deny; do not mint"]
    A -->|Yes| M["Mint narrowly scoped capability"]
    M --> S["Store metadata/audit and return grant"]
    S --> U["Redeem capability"]
    U --> C{"Valid scope + state + expiry?"}
    C -->|No| X["Deny; record safe outcome"]
    C -->|Yes| E["Execute granted action"]
    E --> T{"Still valid or uses left?"}
    T -->|Yes| U
    T -->|No| Z["Expire/revoke/consume"]
~~~

### 14.1. Expiration vs. revocation

**Expiry:** tokens are rejected past their scheduled expiration under bounded clock-skew rules.

**Revocation:** terminating access before expiration. Mechanisms depend on representation:

- Opaque tokens: verifiers look up state and reject revoked grants.
- Offline signed tokens: require denylists, state introspection, key rotation, short TTLs, or equivalent early-revocation schemes.
- Mediating brokers: can check current policy/state on every use.
- Signed storage URLs: depend on provider storage controls and signing mechanics; never assume individual URLs are revocable.

### 14.2. User permissions changing mid-flight

Suppose `U42` loses read permission on `R7` after receiving a grant. Three design options require explicit choice:

1. **Grant stays valid until short expiry:** accepts an explicit, approved exposure window.
2. **Re-check permissions at redemption:** blocks immediately once policy updates and verifiers query fresh state.
3. **Session/holder-bound grants or revocation events:** reduces risk at the cost of statefulness and complexity.

No single choice fits every sensitivity tier. Contracts must document behavior, exposure windows, and operational ownership.

## 15. Designing stateful opaque capabilities

In this pattern, the broker generates high-entropy random tokens. The database stores only **the token digest** alongside grant metadata, and access to the grant store is strictly restricted.

### 15.1. Grant metadata

~~~text
grant_id            g-817
token_digest        SHA256(token_256bit_random)
issuer              capability-broker
tenant_id           T9
resource_id         R7
action              report.read
audience            download-service
issued_to           U42 (if holder-bound)
issued_at           2026-11-07T10:00Z
expires_at          2026-11-07T10:05Z
status              ACTIVE
max_uses            1 (if single-use required)
policy_version      p23
created_by          report-api workload
~~~

Digesting **high-entropy** tokens enables lookup without storing plaintext bearer secrets. For low-entropy tokens, hashing alone does not resist guessing; CSPRNG generation is mandatory.

### 15.2. Issuance pseudocode

~~~python
# Illustrative pseudocode; incomplete error handling, IAM/KMS, and transaction details.
import hashlib
import secrets

def issue_download_capability(request, broker_identity):
    require_workload_permission(
        broker_identity,
        action="capability.issue",
        purpose="report.download",
    )
    principal = verified_end_user_context(request)
    report = load_report_with_tenant_scope(
        report_id=request.report_id,
        tenant_id=principal.tenant_id,
    )
    if report is None:
        raise NotFound()

    require_authorization(
        actor=principal,
        action="report.read",
        resource=report,
    )
    if report.state != "READY":
        raise Conflict("Report is not available")

    token = secrets.token_urlsafe(32)  # high-entropy bearer secret
    digest = hashlib.sha256(token.encode("ascii")).hexdigest()
    expiry = trusted_clock_now_plus_minutes(5)

    with grant_database.transaction() as tx:
        tx.create_grant(
            token_digest=digest,
            grant_id=new_grant_id(),
            tenant_id=report.tenant_id,
            resource_id=report.id,
            action="report.read",
            audience="download-service",
            expires_at=expiry,
            state="ACTIVE",
            issued_for=principal.id,
        )
        tx.append_issuance_audit(
            actor_id=principal.id,
            resource_id=report.id,
            action="report.read",
            outcome="issued",
        )

    return {"capability": token, "expires_at": expiry}
~~~

### 15.3. Redemption verification pseudocode

~~~python
def redeem_download_capability(token, requested_report_id, caller_context):
    digest = sha256_ascii(token)

    with grant_database.transaction() as tx:
        grant = tx.find_grant_by_digest_for_update(digest)
        if grant is None or grant.state != "ACTIVE":
            raise Forbidden()
        if trusted_clock_now() >= grant.expires_at:
            raise Forbidden()
        if grant.audience != "download-service":
            raise Forbidden()
        if grant.action != "report.read":
            raise Forbidden()
        if grant.resource_id != requested_report_id:
            raise Forbidden()

        report = tx.load_report(grant.resource_id, grant.tenant_id)
        if report is None or report.state != "READY":
            raise Forbidden()

        # If policy requires holder binding or re-authorization,
        # verify caller_context here.
        enforce_optional_holder_or_revocation_policy(grant, caller_context)

        # Single-use grants require atomic consumption/idempotency rules.
        tx.mark_consumed_if_one_time(grant)

    # Storage channel uses narrow IAM and resource binding.
    return stream_authorized_report(grant.tenant_id, grant.resource_id)
~~~

### 15.4. Limitations in this pseudocode

- If consumption occurs before streaming finishes and the network drops, users may lose download access. Define exact "single-use redemption" and recovery semantics.
- If reports are read outside transactions, resources can mutate between check and streaming (**TOCTOU**); use snapshots/versions, locks, or immutable object bindings.
- Callers may try swapping report IDs or tenants in requests; resource servers must always match grants against actual targets.
- Never write plaintext tokens into logs, audits, or databases.
- Rate limiting and brute-force protection add necessary defense layers.
- Production systems may need runtime safeguards preventing plaintext tokens from lingering in telemetry or memory dumps.
- Error messages should not reveal whether a token exists or which tenant owns it when that creates exposure.

**This code illustrates design structure**, not a complete security service ready for direct copy-paste into production.

## 16. Signed capabilities: verifying claims and algorithms

For signed tokens, resource servers must verify the full cryptographic and semantic contract:

- Signature verified under an allowlisted algorithm using trusted issuer keys.
- Issuer matches an authorized capability issuer.
- Audience matches the current resource server.
- Expiration, not-before, and issued-at match timing policies.
- Action, resource, tenant, and mandatory constraints match expectations.
- Reject tokens missing required fields or carrying unknown security versions.
- Never allow key IDs to fetch verification keys from arbitrary untrusted locations.
- Handle replay protection/revocation where warranted by the threat model.
- When delegated, verify the chain and confirm permissions never widened.

### 16.1. Illustrative claims

~~~json
{
  "iss": "capability-broker.prod",
  "aud": "download-service.prod",
  "sub": "U42",
  "tenant_id": "T9",
  "resource_id": "R7",
  "action": "report.read",
  "jti": "g-817",
  "iat": 1794045600,
  "nbf": 1794045600,
  "exp": 1794045900,
  "policy_version": "p23"
}
~~~

Timestamps are illustrative placeholders; do not copy literally. Claims carry meaning only once the resource server verifies **the signature and all required constraints**. Parsing token JSON without verification is not a control.

### 16.2. Signed does not mean safe for every action

A validly signed token can still:

- Be minted by a compromised broker.
- Grant an overly broad action.
- Lack tenant or resource bindings.
- Be replayed if bearer-based.
- Remain valid until expiry despite user permission revocation.
- Be accepted by a resource server for the wrong audience or issuer.

Signatures protect claim authenticity and integrity under key trust; they do not replace authorization checks at issuance or action enforcement at use.

## 17. Capabilities for asynchronous tasks

In distributed systems, users may enqueue an export job that a worker processes minutes later. Workers must not hold broad user tokens outliving user sessions and lacking job scope.

### 17.1. Per-operation grant

~~~text
operation_id = OP-81
issuer = capability-broker
subject = export-worker.production
tenant = T9
resource = report R7
action = report.export.once
audience = export-resource-service
expires_at = policy-defined deadline
replay_scope = OP-81
~~~

Workers may redeem a scoped capability or pass the operation ID to a broker for execution, depending on requirements. Contracts must clarify:

1. Who may enqueue jobs and how original authorization is proven.
2. Where the worker loads committed principal/resource details from.
3. Whether workers re-check revoked user permissions or honor approved grants until expiry.
4. How jobs arriving past expiry are cancelled, deferred, or re-requested.
5. How duplicate event deliveries maintain idempotency.
6. Whether stolen tokens/capabilities can be redeemed from other services.
7. Whether download capabilities for finished outputs are minted **fresh**, separate from job execution capabilities.

### 17.2. Never confuse job IDs with authorization

A job ID is a business identifier that frequently appears in logs. It must never authorize downloading sensitive outputs by itself. Job-status and download endpoints require authentication and authorization or dedicated scoped capabilities.

## 18. One-time capabilities, replay, and idempotency

Single-use tokens sound safer, yet distributed implementations must define precisely what "once" means.

### 18.1. Three distinct interpretations

- **One attempt:** token is consumed as soon as the request begins.
- **One successful authorization:** token is consumed once permission conditions pass.
- **One committed effect:** token counts as used only once the business effect commits.

These choices produce different outcomes when timeouts, broken streams, or unavailable dependencies occur.

### 18.2. One-time does not guarantee end-to-end exactly-once

If a consumer redeems a token, the server commits the effect, and the response drops, the consumer may retry. Rejecting retries because the token is marked consumed leaves the consumer blind to the outcome. Allowing unguarded retries risks duplicate effects.

Design should provide:

- Dedicated operation IDs for status lookup.
- Atomic state transitions when marking single-use grants consumed.
- Idempotent side effects or cached result lookups on retry.
- Policy-defined expirations and maximum attempt limits.
- Replay detection combined with safeguards ensuring resource mutations never duplicate unintentionally.

### 18.3. Downloads and permission updates

Streaming downloads lack clear commit boundaries like database transactions. Specify whether grants permit "starting one download session" or "completing one full download" and verify what the system can realistically enforce. Never promise guarantees the protocol cannot prove.

## 19. Revocation, rotation, and capability compromise incidents

Capabilities may require early invalidation when:

- User permissions are revoked.
- Resource data classification changes.
- Links are accidentally shared.
- Devices or workloads are compromised.
- Broker signing keys leak.
- Tenant policies or partner contracts change.

### 19.1. Revocation capability matrix

| Mechanism | What can be done? | What must be verified |
|---|---|---|
| Opaque token + state lookup | Mark revoked; reject subsequent redemptions | Do all verifiers read fresh state fast enough? |
| JWT / offline signed capability | Wait for expiry, denylist, introspection, or key rotation | Cache bounds, lifetimes, impact of rotating shared keys |
| Mediated broker | Block at broker upon use | Do any direct bypass paths reach the resource? |
| Signed storage URL | Rotate credentials, adjust policies/objects per provider features | Are per-URL revocations supported? Are other tokens affected? |
| OS handle | Close/revoke per runtime/OS mechanisms | Could the handle have been duplicated/transferred or already read? |

### 19.2. Signing-key compromise response procedure

1. Identify affected grant types, issuers, audiences, and environments.
2. Halt minting new grants from the suspected key.
3. Rotate/replace trust anchors cleanly and address outstanding tokens.
4. Review issuance/redemption audits for anomalies and determine real exposure.
5. Shut down exploitable paths; revoke/deny grants as supported.
6. Communicate and restore systems per incident playbooks.
7. Remediate the leak vector across IAM, logging, build pipelines, and operations.

**Key rotation does not revoke tokens signed by the old key while verifiers still accept that key.** Phasing out compromised keys must balance security against availability and version cutover policies.

## 20. Failing securely when brokers or policies fail

Brokers are sensitive components; error paths must never widen permissions just to keep traffic flowing.

| Failure | Recommended behavior | Anti-pattern |
|---|---|---|
| Caller cannot be authenticated | Refuse to mint grants; deny | Issuing anonymous tokens with internal rights |
| Policy service timeout | Deny/defer minting for sensitive actions | Treating timeout as `allow` |
| KMS/signing unavailable | Never sign with plaintext fallback keys | Using old hardcoded keys |
| Grant store unavailable | Never skip required revocation or use-count checks | Accepting any token when DB fails |
| Resource server cannot verify grant | Deny or defer per policy | Allowing object reads based on URL ID alone |
| Unknown token version/algorithm | Reject and emit event | Trying all algorithms or skipping signatures |
| Expired capability | Refuse execution; direct user to request new grant | Silently extending TTL during request |
| Broker returns broader scope than requested | Consumers should refuse/ignore anomalous grants and investigate | Using it because "the broker issued it" |
| Audit pipeline fails | Use approved durable buffering/queues, or halt action | Silently skipping mandatory evidence |
| Storage download fails mid-stream | Never claim completion; support safe retries if permitted | Granting bucket-wide rights for retries |

### 20.1. Degraded modes must be pre-designed

Previously issued, unexpired grants may continue working if local verifiers can still validate them. However, that must be an **explicit policy decision** accounting for stale-revocation risk. Never expand existing grants into permission to self-mint new capabilities without the broker.

### 20.2. Clock skew

`nbf` and `exp` claims depend on synchronized clocks. Small skew tolerances prevent false denials, yet overly generous windows extend exposure past intended expirations. Skew bounds belong in formal contracts and tests; never add hours of padding "just to avoid expiry errors."

## 21. Securing the broker as part of the TCB

The **Trusted Computing Base (TCB)** comprises components whose correctness underpins security guarantees. Because brokers and their keys mint access rights, they sit inside the TCB.

### 21.1. Required controls

- Scope minting permissions per workload identity, restricted by resource, action, and purpose.
- Isolate dev, staging, and production; never share signing keys needlessly across environments.
- Enforce separation of duties and authorization across grant, key, and policy administration.
- Protect sensitive key material inside KMS/HSM or dedicated key services.
- Restrict network egress; prevent brokers from calling arbitrary endpoints.
- Enforce structured logging with filters excluding bearer tokens, secrets, and signed URLs.
- Monitor minting volumes, anomalous scopes, audit gaps, and issuer edits.
- Review dependencies, artifact provenance, CI/CD pipelines, and deploy privileges.
- Govern backups/restores for grant state, key versions, and revocation policies.
- Run chaos/failure tests and maintain HA plans matching availability targets.

### 21.2. Separating roles

| Role | Necessary permissions |
|---|---|
| Grant requester (Report API) | Request specific grant types for user-authorized resources |
| Broker issuer | Validate scope, mint/record grant metadata; no broad business data reads |
| Policy engine | Evaluate policies from trusted facts |
| Resource verifier | Validate and execute grants; cannot self-mint |
| Security operations | Revoke/investigate per procedure; cannot mint arbitrarily |
| Key administrator | Manage key lifecycle; cannot read tenant data without separate rights |
| Auditor | Inspect appropriate audit trails without viewing plaintext tokens |

Separating duties reduces the risk of a single compromised account minting unlimited authority and erasing its own tracks.

## 22. Capability observability and auditing

Brokered capabilities form a decision chain: **request -> issuance -> transfer -> redemption -> expiry/revocation**. Investigating incidents requires visibility across the entire chain without exposing tokens.

### 22.1. Essential events

| Event | Appropriate fields |
|---|---|
| `grant.requested` | Request ID, verified initiator, purpose, resource, requested action |
| `grant.issued` | Non-secret `grant_id`, issuer, scope, expiry, decision |
| `grant.denied` | Actor/workload, action, safe reason code |
| `grant.redeemed` | `grant_id`, verifier, resource, action, outcome, timestamp |
| `grant.rejected` | Reason (`expired`/`revoked`/`wrong-audience`/`wrong-resource`) |
| `grant.revoked` | Authorized actor, `grant_id`, reason, result |
| `signing_key.rotated` | Key version and actor; never log private keys |
| `policy.changed` | Policy version, scope, approvals, and effect |

### 22.2. Operational metrics

- Grant issuance and denial rates by purpose.
- Count of grants with unusually wide scopes or long TTLs beyond baseline.
- Redemption failure counts broken down by audience/resource/expiry mismatches.
- Replay rates or anomalous holder/context redemptions.
- Revocation-to-enforcement lag across verifiers.
- Health and latency of broker, KMS, and grant stores.
- Audit dropouts or unexplained gaps between issued and redeemed grants.
- Rate-limit hits, retries, unknown outcomes, and job backlogs.

Keep grant IDs, user IDs, and tokens out of high-cardinality metric labels. Restricted-access event/audit logs serve per-grant investigations; metrics track aggregate trends.

### 22.3. Never log secrets

Bearer capabilities and signed URLs are live credentials. Never write full values to:

- Application access logs.
- HTTP proxy logs and trace attributes.
- Error reports / crash dumps.
- Browser analytics.
- Uncontrolled support chats, emails, or tickets.
- Broadly readable dead-letter queues.

Log a **non-authoritative grant ID** and safe outcome instead. For correlation, use dedicated opaque correlation IDs rather than plaintext tokens.

## 23. Testing a brokered capability architecture

Successful tests do not merely prove "the broker returns a token." They prove unauthorized parties **can neither mint nor redeem** capabilities.

| Test | Input / scenario | Expected outcome |
|---|---|---|
| Unauthenticated mint | Caller lacks valid session/workload identity | Denied; no grant minted |
| Wrong-role mint | User lacks permission to read R7 | Denied; no grant persisted |
| Cross-tenant mint | U42/T9 requests read grant for T12 resource | Denied; zero T12 metadata leaked |
| Scope inflation | Caller requests `read_all` when permitted only `read R7` | Never granted beyond original authority |
| Cross-audience redeem | Download grant sent to delete API | Verifier rejects |
| Resource substitution | R7 grant used to access R8 | Denied |
| Wrong tenant on redeem | Tenant altered in path/header | Denied; resource binding enforced |
| Stolen bearer token | Redeemed by another holder without holder binding | Risk documented; enforce holder binding if required by policy |
| Expired token | Redeemed past `exp` | Denied |
| Premature token | Redeemed before `nbf` | Denied per clock policy |
| Revoked grant | Revoke then redeem | Denied within committed revocation SLA |
| Unknown issuer/algorithm | Token signed by unknown issuer or weak algorithm | Rejected |
| Tampered signature | Action or resource modified in token | Rejected; zero privilege escalation |
| Replay single-use token | Two concurrent redemption requests | No duplicate side effects; matches contract semantics |
| Concurrent grant minting | Parallel requests with same intent | Never exceeds quota or granted permissions |
| Policy outage | Authorization unavailable | Broad grants refused; no fail-open |
| KMS/grant store outage | Mint and verify during network faults | Fail-secure behavior per design |
| Stale permission | User access revoked before redemption | Enforced per exposure window policy |
| Direct storage bypass | Client/plugin hits side endpoint bypassing checks | Blocked by IAM/network/authorization |
| Secrets in logs | Trigger errors in broker and redemption endpoints | Zero plaintext capabilities in logs/traces/DLQ |
| Key rotation | Old/new tokens during rotation window | Accepted/rejected accurately per key policy |
| Resource mutated | Report deleted or moved to another tenant post-issuance | Out-of-scope or invalid-state data never served |
| High-volume abuse | Flood mint/redeem endpoints | Rate limits/quotas and alerts trigger |

### 23.1. Property-based testing

Instead of hardcoding a few fixtures, generate diverse combinations of subject/resource/action/tenant/expiry to assert invariants:

- Every redeemed grant confers rights strictly **a subset** of original authority.
- Altering request fields/tokens never unlocks extra actions.
- Wrong-audience tokens produce zero side effects.
- Verification errors never fall back to `allow`.
- Using revoked tokens produces no policy-violating effects.
- Idempotent operations never duplicate side effects.

### 23.2. Verifying directly against storage

If tests only observe HTTP 403 while object storage still serves the file via another URL, the invariant remains unproven. Test primary endpoints, CDNs/caches, direct object paths, admin/batch tools, and any remaining broadly privileged service accounts.

## 24. Case study: plugin needing to read one document

**Context:** A learning platform lets third-party plugins analyze user-selected files. Plugins run in sandboxes without access to all documents or user credentials.

### 24.1. Poor design

~~~text
User selects file R7
Host app hands full user access token to plugin
Plugin can call Document API with user's full privileges
Plugin can read any document the user can view
~~~

Risk: a buggy or malicious plugin abuses ambient authority to harvest unselected documents.

### 24.2. Brokered capability design

1. User selects a specific file via the trusted host UI.
2. Host authenticates the principal and verifies rights on document `R7`.
3. Broker issues a handle/capability restricted to `action=read_selected_file`, `resource=R7`, `audience=plugin-instance-123`, bounded by time/context.
4. Plugin calls a restricted API without receiving raw user access tokens.
5. Resource server validates capability, data scope, and bounds.
6. When the session/plugin closes, the grant expires or is revoked per policy.
7. Audits record plugin instance, resource, and outcome without logging token values.

### 24.3. Why sandbox controls still matter

Capabilities can be leaked externally by a plugin, or the plugin can copy bytes elsewhere. Evaluate network egress, clipboard/file rights, data policies, consent, and exfiltration risks. **Granting read access to one document cannot control how an untrusted plugin uses the bytes once received.**

### 24.4. Capability transferability

If a plugin passes a bearer capability to another plugin, unauthorized use may follow. Bind audience, plugin identity, or use a mediating broker to restrict transferability where supported by the runtime and protocol.

## 25. Case study: multi-tenant SaaS data exports

A multi-tenant platform lets staff export reports while preventing `export-worker` from holding unrestricted read access across all tables.

### 25.1. Invariants to uphold

- Never export data outside the user's tenant.
- Never execute without valid `report.export` permission.
- Jobs execute strictly within approved authority scope.
- One operation never produces duplicate contract effects.
- If a document is unready or deleted, never substitute another file.
- Download grants cover only the exact output, never opening other buckets.
- Logs/audits never store raw bearer tokens or signed URLs.

### 25.2. Two distinct capabilities

~~~text
Capability A: execute-export-job
  holder = export-worker
  resource = report R7
  tenant = T9
  action = export
  operation = OP-81
  expiry = policy-defined

Capability B: download-export-output
  holder = U42 or bearer link per policy
  resource = output object O9
  tenant = T9
  action = read
  expiry = short
~~~

Never use Capability A to download files, and never use Capability B to re-run jobs. Each privilege is minted at its own business boundary under distinct policy.

### 25.3. Proper state flow

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as Report API
    participant B as Broker
    participant Q as Job queue
    participant W as Export worker
    participant S as Storage
    U->>A: Request export R7
    A->>A: Verify identity, tenant, authorization
    A->>B: Request scoped execution grant
    B-->>A: Execution grant
    A->>Q: Persist job with scoped authority reference
    A-->>U: Accepted + operation ID
    Q->>W: Deliver job (possibly duplicate)
    W->>W: Verify job, grant and current policy
    W->>S: Create scoped output
    W->>A: Mark completed and output reference
    U->>A: Request download
    A->>A: Recheck right to download output
    A->>B: Mint separate short read grant
    B-->>A: Download grant
    A-->>U: Grant for output object
~~~

### 25.4. A common pitfall

If the API mints the execution grant before committing the job and crashes, an orphaned capability unattached to any valid job may exist. Define issuance/commit ordering, bind grants to operation IDs, enforce TTLs and idempotency, handle cleanup/revocation, and ensure workers verify committed job records. Never treat minting a grant, writing a DB row, and publishing to a queue as **one ACID transaction** when spanning separate systems.

### 25.5. Resilience tests

- Policy changes between job creation and worker execution.
- Broker mints grant successfully, yet job DB transaction rolls back.
- Queue redelivers the same message repeatedly.
- Worker writes output, then response fails.
- Download link issued, then user loses rights or output is deleted.
- Storage returns wrong tenant due to key-mapping bug.
- Broker/KMS fails while production continues running.

Every scenario must yield safe behavior, explicit state, and reconciliation paths.

## 26. When should you not choose brokered capability?

This pattern is valuable, yet is not the default answer for every feature.

### 26.1. Situations requiring scrutiny

- Simple single-service systems owning both policy and data that already check authorization per request; adding a broker inflates TCB and complexity needlessly.
- Rapidly changing resource permissions needing near-instant revocation: long-lived offline tokens do not fit; prefer broker-mediated or stateful verification.
- Operations requiring verified human identity and latest state: unbound bearer capabilities may fail requirements.
- Resource servers incapable of verifying or constraining scope/actions accurately: brokered tokens cannot fix weak execution endpoints.
- Data already disclosed outside trusted boundaries cannot be recalled; capabilities govern **access**, not erasure of received knowledge.
- The broker itself holds ultra-broad credentials without isolation, tests, or operational rigor: overall risk may increase.

### 26.2. Alternatives

| Requirement | Suitable alternative |
|---|---|
| Normal operations inside a single service | Authorization at resource boundaries via RBAC/ABAC/ACL |
| Short-lived access to a specific resource | Issued scoped capability |
| Per-action control/revocation | Mediated broker or stateful authorization |
| Sharing data with untrusted partners | Narrow capability + data/retention controls and contractual terms |
| Sandboxed plugin opening a user-selected file | Host/broker file handle or per-resource API capability |
| Background job needing bounded actions | Scoped delegation / capability paired with operation state |

Choose patterns based on threat models and required invariants rather than the modern ring of the term "capability."

## 27. Sample Architecture Decision Record

~~~text
Title: Brokered capability for report downloads and exports

Assets:
  Tenant-sensitive reports, object storage, user identities.

Invariants:
  - No user/plugin/worker reads cross-tenant data.
  - No grant minted without authorization.
  - Tokens grant only approved action/resource/audience.
  - No bypass via storage keys or admin APIs.
  - Verification errors never turn into allow.

Actors:
  - User requests from browser
  - Report API (authenticated workload)
  - Capability Broker
  - Download verifier / Export Worker
  - Policy Service and Object Storage

Design:
  - Broker issues grants bound to action + resource + tenant + expiry.
  - Grants use opaque random tokens or signed tokens per use case.
  - Storage grants no broad credentials to browsers/plugins.
  - Export execution grants and download grants are strictly separated.

Authorization:
  - API authorizes user against real resource.
  - Broker checks mint permissions, resource binding, policy.
  - Resource server verifies audience/action/resource/tenant and state.
  - Revocation/re-authorization rules match risk tier.

Failure:
  - Policy/KMS/verification error => deny or defer.
  - Never fall back to raw storage keys.
  - Retries and unknown outcomes keyed by operation_id/idempotency.

Protection:
  - TLS, key isolation, zero bearer secrets in telemetry.
  - Workload least privilege, rate limits, quotas, audit, alerts.

Lifecycle:
  - TTLs, grant states, revocation, key rotation, backup/restore policies.
  - Distinguish already-downloaded files from revoked future download rights.

Validation:
  - Cross-tenant, forged/expired tokens, wrong audiences.
  - Bearer leaks, replays, policy outages, duplicate jobs.
  - Direct storage bypasses, key rotations, revoked users.

Owner:
  Product/Data owner + Application + Security + Platform.

Residual risks:
  - Bearer links can be forwarded within their lifetime.
  - Downloaded data cannot be recalled.
  - Broker and signing keys are critical TCB components.
~~~

A strong ADR documents **assumptions and validation tests**. Writing "use JWT/signed URLs" alone is insufficient for a secure decision.

## 28. Pre-deployment review checklist

- [ ] Assets, data sources, actors, and threat models are defined.
- [ ] Bearer, holder-bound, signed, opaque, and mediated capabilities are distinguished.
- [ ] Ambient authorities to eliminate or narrow are identified.
- [ ] Broker responsibilities, privileges, owners, and trust boundaries are explicit.
- [ ] Broker callers are authenticated; no unguarded public minting endpoints exist.
- [ ] Minting privileges are scoped by purpose, action, tenant, and resource.
- [ ] Broker verifies underlying authority; never mints scopes exceeding requester rights.
- [ ] Grants bind accurately to audience, resource, action, expiry, and tenant.
- [ ] Resource servers verify capabilities rather than merely decoding claims.
- [ ] Client-supplied resource IDs, object keys, or actor/tenant values are never trusted blindly.
- [ ] Delegation/attenuation rules prevent accidental privilege escalation.
- [ ] Explicit policies govern bearer transferability and holder binding when required.
- [ ] Replay protection, single-use semantics, and idempotency match operation type.
- [ ] Plans cover revocation, expiry, clock skew, and mid-flight permission changes.
- [ ] Storage/IAM and network policies block bypass paths.
- [ ] Broker signing keys/grant stores have protection, auditing, rotation, and backups per policy.
- [ ] Alerts detect wide-scope/long-TTL mints, issued/redeemed mismatches, and verification errors.
- [ ] Plaintext bearer tokens and signed URLs are never logged.
- [ ] Error responses never reveal cross-tenant resources or key details.
- [ ] Broker/KMS/policy outages never fall back to widening access.
- [ ] Jobs/queues/workers never hold broad user tokens, operating under operation scopes instead.
- [ ] Tests cover cross-tenant access, forged tokens, tampering, stale permissions, and token theft.
- [ ] Tests run directly against object storage, CDN, admin/batch, and side paths.
- [ ] Costs, bottlenecks, availability trade-offs, and alternatives have been evaluated.
- [ ] Residual risks and accountable owners are documented in the ADR.

## 29. Applied exercises

**Context:** You are building a document and training management platform. Users view private documents; third-party plugins analyze only user-selected documents; `export-worker` generates queued reports; support teams can issue emergency access per procedure. The platform serves multiple tenants.

Answer the following:

1. What ambient authorities could endanger browsers, plugins, and workers?
2. When is an issuance broker appropriate versus broker-mediated invocation?
3. What resource/action/audience/TTL should a capability to read `R7` of tenant `T9` carry?
4. If a plugin needs two documents, should you issue one workspace-wide grant or two narrow grants? Why?
5. How do you prevent a capability for `R7` from accessing `R8` or tenant `T12`?
6. If a bearer token leaks into logs, how could it be abused, and how should you respond?
7. If user permissions are revoked after grant issuance, which strategy do you pick and what are the trade-offs?
8. If a worker receives the same job twice, how must capabilities pair with idempotency?
9. If the broker's KMS fails, may it fall back to a storage admin key?
10. Which test cases verify direct storage bypasses and confused deputy flaws?
11. Can a signed URL always be revoked immediately? What determines that capability?
12. Once a user has downloaded data, what can a capability still guarantee and what can it no longer guarantee?

### 29.1. Suggested answers

- Never hand bucket-wide storage credentials to browsers or plugins; workers also need rights solely for assigned jobs/resources/tenants.
- Plugins can receive per-document handles or narrow grants; avoid permanent broad privileges.
- The broker checks principal/workload, actual resource, tenant, and policy prior to issuance.
- Resource servers must verify signatures plus action, resource, audience, expiry, and holder/revocation rules.
- Protect bearer links from logs, referrers, accidental sharing, and telemetry; keep TTLs short and plan platform-supported revocation.
- When rapid revocation is mandatory, consider stateful introspection or mediated brokers. Offline signed tokens cannot satisfy instant revocation alone.
- Pair operation IDs, idempotency, and job state to handle duplicates; single-use grants alone do not guarantee full consistency.
- When missing permissions or unable to verify, never expand rights or fall back to admin keys.
- Test real access paths and storage side effects rather than only broker HTTP responses.
- Granting or revoking future access does not retract bytes a recipient has already downloaded.

## 30. Summary

**Brokered capability** is an architectural pattern that delegates access rights through an authoritative broker. Instead of handing broad, long-lived credentials to clients, plugins, or workers, the system issues **capabilities constrained to exact resources, actions, tenants, lifetimes, and audiences** strictly as needed by business flows.

This pattern succeeds when both **issuance** and **redemption** enforce constraints, alternate access paths are controlled, token/key compromises are detected and contained, and fail-secure behavior is pre-defined. It complements RBAC/ABAC, authentication, tenant isolation, complete mediation, least privilege, and defense in depth—never replacing them.

During architectural reviews, ask: **"What exact capability does this lower-trust component truly need, who has authority to mint it, what is the capability bound to, what damage follows if it is stolen, and what still protects resources if permissions change or the broker fails?"** Those answers determine whether brokered capabilities genuinely shrink privileges and attack surface in your system.
