# Recording Consent Versions

A user connects the **Sales Report** application to the orders system in September. At that time, the screen says: "Allow application to view orders", corresponding to permission **orders:read**. In November, the product adds **orders:export**, changes the copy to "View and export order data", and still stores only **consented=true** in the database. When a dispute arises asking "When did I agree to data export?", the system cannot answer: which wording did the user see, which permissions, belonging to which client/tenant, and under which policy version?

That is why **recording consent versions** is necessary. Beyond storing "the user clicked Allow", the Authorization Server or authorization management system must know **the exact content and permission scope that decision was bound to at decision time**. When content, permissions, purposes, tenants, or policies change, recorded versions help the system decide **whether an old grant remains valid, needs narrowing, needs re-issuance, or requires fresh consent**.

**Core principle:** store the **approval/denial decision alongside an immutable version of the presented content and a snapshot of the permissions actually reviewed**, bound to the exact principal, OAuth client, resource, tenant, timestamp, and grant state. Consent versions are application business/audit data; **OAuth 2.0 does not define a mandatory standard claim named consent_version in every access token**.

This lesson belongs to the **Consent** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. It connects consent versioning with the trust model and token lifecycle: JWT/opaque access tokens, refresh tokens, OAuth 2.0/OpenID Connect (OIDC), issuer, scope, audience, issuance, verification, revocation, and preventing credential abuse or replay.

After this lesson, you will be able to classify which versions to store, design consent records/events, bind versions to screens and OAuth transactions, evaluate which changes require re-prompting, implement concurrency controls, and test the full lifecycle from **Approve → Grant → Issue token → Revoke/Re-consent**.

## 1. What Problem Does Recording Consent Versions Solve?

Consent in an OAuth flow is typically a **decision allowing a client to exercise described permissions**, when flow type and policy require it. **Versioning** answers an extra question: "On **which exact content and permission set** was that decision made?"

Three questions must be answered independently:

| Question | Example | Supporting Evidence |
|---|---|---|
| **Who decided?** | user-42 in tenant-A | Trusted subject/actor, decision method/authority |
| **What was decided?** | Allow Sales Report to read orders, not export data | Client, resource, scope, and snapshot of presented terms |
| **Under which version and state?** | Consent screen v2, policy v5, grant revision 3 | Version identifiers, immutable content or durable references, timestamps, and change events |

Having only:

~~~json
{
  "userId": "user-42",
  "clientId": "sales-report",
  "consented": true
}
~~~

leaves unknown which permissions were approved, which content version, which tenant, when, whether the decider had authority, or whether consent was revoked. Such a boolean easily causes **new permissions to accidentally inherit old approval**.

**Recording versions does not automatically legitimize access.** Saving a tidy consent record still does not replace AS grant verification and Resource Server authorization.

## 2. Consent, Grant, Token, and Version Are Not the Same Object

In a system with an Authorization Server (AS), related layers follow separate lifecycles:

| Object | Meaning | Why Separate Versions? |
|---|---|---|
| **Consent presentation** | Exact content actually displayed to the decider | Copy, language, app name, and permission descriptions can change |
| **Consent decision event** | Approve/Deny action or decision from an authorized source | Historical event needing full original context preserved |
| **Authorization grant** | Authorization basis accepted by AS to issue tokens | Can be constrained, superseded, expanded, expired, or revoked |
| **Grant revision** | Incremental mutation to grant state/permissions | Supports concurrency control and tracing effective rights |
| **Access token** | Credential calling Resource Server with granted audience/scope/TTL | May remain valid until expiry despite grant changes without state checks |
| **Refresh token** | Credential requesting new access tokens at token endpoint where permitted | Requires checking active grant, client binding, and revocation |

For instance, **presentation version 2** does not mean "access token generation 2". When the AS edits consent wording, old access tokens **do not mutate**; when the AS revokes a grant, **presentation version history must still remain intact** to prove what the user previously saw.

Likewise, a **grant revision** incrementing due to revocation, scope edits, or new decisions **does not mean every access token refresh must re-show the consent screen**. Re-consent depends on **authorization policy**, not merely a revision counter.

## 3. What Should Be Versioned?

A single **consent_version=3** field is rarely enough because multiple artifacts evolve independently. Clarify **which object's version** is tracked:

| Version Type | Question It Answers | Example |
|---|---|---|
| **Presentation/content version** | Which exact description did the user see? | consent-screen-v3 |
| **Scope catalog version** | How was scope **orders:read** defined/enforced then? | scope-catalog-v4 |
| **Grant revision** | How many times did grant permissions/state change? | revision=7 |
| **Authorization policy version** | Which AS policy governed max allowable permissions? | authz-policy-v12 |
| **Client registration version** | What were the client's name, publisher, redirects, and allowed rights then? | client-reg-v5 |
| **Localized content version** | Which exact Vietnamese/English rendering was displayed? | vi-VN-v3 / en-US-v3 |
| **Terms/privacy document version** | Which terms or privacy notice was presented if any? | notice-2026-11 |

Not every system needs **every field** in this table. Actual needs depend on product, authorization workflows, audits, contracts, and compliance obligations. Whenever information **alters the meaning of an authorization decision**, there must be a matching version or snapshot proof.

**Never conflate OAuth consent with consent under personal data laws.** An OAuth consent screen version helps audit API delegation decisions; it **does not prove** valid legal consent for arbitrary data processing, marketing, or legal terms. If your system governs those consents, build dedicated models, purposes, and evidentiary records.

### Version Numbers, Hashes, and Snapshots Play Different Roles

- **Version numbers** identify and compare releases under governance rules.
- **Content hashes** detect whether bytes/documents changed relative to stored snapshots.
- **Immutable snapshots** or references to immutable content let auditors re-read exactly what was displayed.

A hash **alone does not prove** the right person saw the document or clicked Approve. A trustworthy evidence chain also requires **transaction binding, auditing, content publishing controls, and storage integrity**.

## 4. Illustrating Version History: Never Elevate Rights Using Old Consent

Suppose Sales Report evolves through three stages:

| Date | Consent Presentation Version | Permissions Described/Requested | Consequence |
|---|---|---|---|
| 09/01 | **v1** | orders:read | User could only approve read permission |
| 10/01 | **v2** | orders:read, detailed read data description | Copy clarification; requires materiality assessment |
| 11/01 | **v3** | orders:read + orders:export | Adds export capability; v1 users must not be assumed to allow it |

Scenario:

~~~text
User: user-42, Tenant: tenant-A
Prior approval:
  presentation_version = v1
  approved_scopes      = [orders:read]
  resource             = orders-api

New authorization request:
  requested_scopes     = [orders:read, orders:export]
~~~

The system **must not** merely see an **APPROVED** record and grant both scopes. The AS must check:

1. Is the client allowed to **request orders:export** under client registration?
2. Is the user/tenant permitted to authorize order exports?
3. Does the current grant cover orders:export? **No**.
4. Does policy require displaying and obtaining approval for **v3** or a fresh authorization decision?
5. If the user denies the extra permission, is the prior read grant **still valid** per policy?

**v1 consent does not automatically expand into v3 consent.** Conversely, fixing a typo that preserves permission meaning might not require forcing every user to re-confirm—that call belongs to **governed policy**, not mechanical version-number comparisons.

## 5. Consent Versions Must Bind to Specific OAuth Transactions

In Authorization Code + PKCE Flow, consent happens at the **authorization endpoint**, before the client exchanges the authorization code at the token endpoint.

~~~mermaid
sequenceDiagram
    actor U as User
    participant C as OAuth Client
    participant AS as Authorization Server
    participant DB as Consent/Grant Store
    participant RS as Resource Server
    C->>AS: Authorization request + state + PKCE challenge
    AS->>AS: Authenticate user, validate client/scope/resource
    AS->>DB: Load active permitted presentation version
    DB-->>AS: v3 + immutable content digest
    AS->>U: Display exact v3 with requested permissions
    U->>AS: Approve/Deny for this transaction
    AS->>DB: Atomic check version, actor, policy, and grant
    DB-->>AS: Decision event + grant revision if approved
    alt Valid approve
        AS-->>C: Authorization code + state
        C->>AS: POST token endpoint, code + PKCE verifier
        AS->>AS: Check code/grant/client/redirect and bound rights
        AS-->>C: Access token with right audience/scope
        C->>RS: Bearer access token
        RS->>RS: Validate token and resource permissions
    else Deny
        AS-->>C: access_denied to valid redirect
    end
~~~

What must be stored **per exact authorization transaction**:

~~~text
transaction_id        = tx-901
expected_issuer       = https://auth.example.org
client_id             = sales-report
subject_ref           = user-42
tenant_ref            = tenant-A
redirect_uri          = https://app.example.org/oauth/callback
requested_resource    = orders-api
requested_scopes      = orders:read orders:export
presentation_version  = consent-screen-v3
presentation_digest   = sha256:<content-hash>
presentation_locale   = vi-VN
pkce_challenge_ref    = <bound-to-authorization-code>
status                = WAITING_FOR_DECISION
~~~

Values are illustrative, not an OAuth schema. The OAuth client's **`state`**, **PKCE**, and **consent transaction ID** guard distinct boundaries: the client verifies the response belongs to its session; the AS verifies code redemption proof; the AS binds the approval decision to the exact content/transaction.

**Never accept a browser-submitted consent_version and trust it as what was displayed.** The AS must store it in server-side state or an integrity-protected payload bound to the authenticated transaction session.

## 6. Proving Displayed Content: Snapshots and Digests

A consent version can span multiple languages, UI layouts, or accessibility formats. When the goal is answering "what did the user see?", saving **only the current document name** can fall short.

### Example Immutable Release

~~~json
{
  "presentation_id": "sales-report-orders-consent",
  "version": "3.0.0",
  "locale": "vi-VN",
  "title": "Kết nối Sales Report",
  "requested_permissions": [
    {
      "resource": "orders-api",
      "scope": "orders:read",
      "display_text": "Xem danh sách đơn hàng"
    },
    {
      "resource": "orders-api",
      "scope": "orders:export",
      "display_text": "Xuất dữ liệu đơn hàng"
    }
  ],
  "content_sha256": "<digest-of-canonical-published-content>",
  "published_at": "2026-11-23T09:00:00Z",
  "status": "PUBLISHED"
}
~~~

**This is an illustrative internal structure**, not a standard OAuth JSON response. The hash is a placeholder, not a real SHA-256 digest.

Sound workflow:

1. Consent content is reviewed and **published as an immutable revision**.
2. Generate bytes to hash via **fixed canonicalization rules**; never hash non-deterministic JSON field ordering/encoding expecting reliable verification later.
3. Store the hash alongside the **snapshot or immutable content reference** and locale.
4. When rendering consent for a transaction, the AS records the **exact revision retrieved and displayed**.
5. When the user decides, the AS checks the revision/transaction against trusted records rather than form-edited versions.
6. Subsequent releases v4, v5 **are created as new records**; never edit v3 content under the v3 label.

### Why Hashes Alone Are Insufficient

If v3 content is edited directly in the database and the hash updated by the same privileged insider, verification still "passes". You also need **separated publishing permissions, audits, append-only/immutable storage**, and for higher threat models, **digital signatures or independent evidence vaults**. Hashes prove consistency between bytes and digests, **not human actions by themselves**.

### Languages and Versions

If **vi-VN v3** and **en-US v3** explain permissions differently, `version=3` alone is ambiguous. Use a composite key **presentation_id + version + locale + digest**, paired with translation reviews. Translation edits that alter permission semantics must be treated as material content changes, never dismissed as harmless copy tweaks.

## 7. Designing Immutable Consent Decision Events

A **decision event** proves a decision occurred. Separate **event history** from **current grant state**.

Example Approve event:

~~~json
{
  "event_id": "consent-event-219",
  "transaction_ref": "tx-901",
  "event_type": "APPROVED",
  "decision_source": "RESOURCE_OWNER",
  "actor_ref": "user-42",
  "subject_ref": "user-42",
  "tenant_ref": "tenant-A",
  "issuer_ref": "auth-main",
  "client_id": "sales-report",
  "resource": "orders-api",
  "requested_scopes": ["orders:read", "orders:export"],
  "approved_scopes": ["orders:read", "orders:export"],
  "presentation_id": "sales-report-orders-consent",
  "presentation_version": "3.0.0",
  "presentation_locale": "vi-VN",
  "presentation_digest": "<content-sha256>",
  "authorization_policy_version": "policy-12",
  "decided_at": "2026-11-23T09:03:22Z",
  "recorded_at": "2026-11-23T09:03:23Z",
  "result": "COMMITTED"
}
~~~

Key details:

- **actor_ref**: who actually made the decision, e.g., user or administrator.
- **subject_ref**: principal whose data/permissions are delegated; may differ from actor in admin consent.
- **decision_source**: Resource Owner, admin, organizational policy, or another authorized source. **Never falsify** a policy grant as "user clicked allow".
- **requested_scopes**: permissions the client asked for.
- **approved_scopes**: permissions actually allowed, never blindly copied from requested_scopes.
- **presentation_version/digest**: content displayed as the basis for the decision.
- **decided_at vs recorded_at**: when the decision occurred vs. when persisted. Clock skew and source trust must be defined.

**Event type APPROVED does not mean the grant lasts forever.** A REVOKED event or policy shift can transition current state to disallowed; the historical APPROVED event still explains past actions.

### Never Write Access Tokens into Events

Consent events should store **grant_ref, request_id, client_id, scopes, and versions** under proper data protection, never **raw authorization codes, PKCE code_verifiers, access tokens, refresh tokens, ID tokens, or private keys**. Those credentials carry separate lifecycles and risk exploitation if leaked into audit logs.

## 8. One Grant Can Have Multiple Versions and Multiple Events

Suppose user-42 approves read v1, later expands to v3, and eventually revokes:

~~~text
T1: APPROVED v1 -> grant revision 1
    scopes = [orders:read]
    status = ACTIVE

T2: APPROVED v3 -> grant revision 2
    scopes = [orders:read, orders:export]
    status = ACTIVE

T3: REVOKED    -> grant revision 3
    scopes = [] in current-state model
    status = REVOKED
~~~

**Presentation version** and **grant revision** advance under **two different rules**. If a grant is revoked without any new consent UI, **grant revision increments**, with zero reason to invent a **new presentation version**. If UI copy changes while existing grants remain valid, **presentation version increments** while grants may stay unchanged.

A clean model:

| Component | What to Store | How to Update |
|---|---|---|
| **Consent presentation registry** | Published content/locale/version, digest, lifecycle | Create new revision; never edit published versions |
| **Consent decision events** | APPROVED/DENIED/REVOKED plus immutable context | **Append-only** per retention/audit policy |
| **Current grant** | Effective permission scope, status, revision, expiry | Update with concurrency control |
| **Token lineage** | Issued tokens/grants and internal links | Used for revocation or policy impact assessment |

**Denying a scope-expansion request does not necessarily revoke an existing read-only grant.** The system must explicitly define whether Deny rejects only the **current request** or means "disconnect app", preventing accidental permission deletion or silently retaining access after the user chose to revoke.

## 9. Re-Consent Rules: When Does a New Version Require a New Decision?

Never write:

~~~text
if currentPresentationVersion != recordedPresentationVersion:
    forceConsentForEveryone()
~~~

That rule annoys users over punctuation fixes while still missing serious risks if the scope catalog changes without bumping the screen version. **Re-consent is a policy decision driven by material changes**, not a naive version-number inequality check.

### Change Evaluation Matrix

| Change | Recommended Handling | Reason |
|---|---|---|
| Typo fix without altering permission meaning | Re-consent may be skipped | Authorization boundary unchanged |
| Description tweaked to clarify existing rights | Assess materiality and policy | Do not assume permissions increased |
| Added **orders:export** | Usually requires fresh valid authorization decision | Expands data usage capabilities |
| Changed from read to write/delete | Tighter policy/consent, possibly step-up | Higher risk |
| Added new Resource Server or audience | Evaluate separate grant/resource, likely re-prompt | Permissions reach new recipient |
| Changed authorized client/publisher | Never transfer old consent to another client | Trust identity changed |
| Switched tenant/account | Re-verify exact principal and authority | Consent does not span tenants by default |
| Policy tightens rules or bans old permission | Enforce tightening/revocation per policy; never wait for user consent | Must not fail open |
| Grant expired/revoked | Never reuse; require valid new flow if allowed | Prior decision no longer valid |
| Translation changes wording meaning | Evaluate as material content change | Users may understand rights differently |

### Two Directions to Distinguish

- **When permissions expand:** assess whether a fresh decision is needed from the proper authorized principal.
- **When permissions tighten:** AS/RS must enforce the stricter policy **without waiting for user consent to ban an old permission**.

A client must never pass **consent_version=latest** in a token request to bypass re-consent. That decision belongs to the AS/policy and must link to a **real grant**.

## 10. How Do OIDC prompt=consent and offline_access Relate?

In OpenID Connect, **prompt=consent** is an authorization request parameter asking the OpenID Provider to invoke the consent UI per profile rules. It **is not a consent version number** and never auto-expands rights.

Example:

~~~http
GET /authorize?response_type=code&client_id=shop-web&redirect_uri=https%3A%2F%2Fapp.example.org%2Fcallback&scope=openid%20orders%3Aread&state=<random-state>&code_challenge=<S256-challenge>&code_challenge_method=S256&prompt=consent HTTP/1.1
Host: auth.example.org
~~~

If the AS determines the user must view a new content version, it initiates the appropriate flow and pins the **presentation version** to the transaction. Yet **prompt=consent** proves neither that the user approved nor that the client can write consent records.

For **offline_access**, OIDC specifies consent rules and refresh-token issuance conditions. The system may need to clearly disclose **ongoing access when the user is absent**. However:

- Requesting **offline_access** does not guarantee the AS issues a refresh token.
- Refresh tokens can expire, be revoked, rotate, or be sender-constrained per policy.
- New versions changing offline capabilities may trigger a fresh decision.
- A consent record for **orders:read** does not imply indefinite access or arbitrary audiences.

**OIDC ID tokens** let clients verify login; they are neither Resource Server access tokens nor standard proofs carrying full consent version history.

## 11. Should Consent Version Be Embedded in Access Tokens?

**Not by default.** OAuth 2.0 does not require access tokens to carry a **consent_version** claim. If a system adds internal claims, issuer, audience, meaning, and Resource Server consumption must be explicitly agreed.

Example **illustrative internal** JWT access token:

~~~json
{
  "iss": "https://auth.example.org",
  "sub": "user-42",
  "aud": "orders-api",
  "client_id": "sales-report",
  "scope": "orders:read",
  "iat": 1795400000,
  "exp": 1795400900,
  "jti": "at-example-104",
  "grant_ref": "grant-example-017",
  "grant_revision": 2
}
~~~

These are merely JSON claims, **not a signed JWT**. **grant_ref** and **grant_revision** are custom claims in a hypothetical system, not default OAuth 2.0 fields. If adopting the **RFC 9068** JWT access token profile, comply with its header, signature, and claim requirements.

### Trade-Offs and Limitations

| Design Choice | Advantages | Limitations / Risks |
|---|---|---|
| **Version stored only at AS/consent store** | Less data exposed in tokens, simpler API contract | RS struggles to detect current grant revision immediately without state queries |
| **Include grant revision in token** | Supports state reconciliation if RS holds a policy/grant version source | Self-contained JWT carries stale revision until `exp` unless RS checks state |
| **Opaque token + introspection** | AS returns active status and allowed metadata | Introspection cache can add revocation lag |
| **RS checks current policy/grant state when needed** | Enables fast revocation and live permission checks | Adds complexity and state-source dependency |

**Signing a consent_version claim does not make consent current.** A validly signed JWT still reflects state at issuance time. To reject immediately when grant revision changes, the RS needs a **current state/epoch source or denylist** and matching validation policy.

Never embed full consent text, usernames, emails, audit trails, or refresh tokens into JWTs just for tracing; standard JWS JWT payloads are **readable** and must not be treated as encrypted.

## 12. Refresh Tokens and Version Changes After Grant Issuance

A client may receive a refresh token after user consent per flow/policy. Later, the AS publishes **presentation v4** and expands requested permissions.

When the client sends:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.org
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<refresh-token>&client_id=sales-report
~~~

The AS must not treat "unexpired refresh token" as authority to grant v4's new scopes. Verify:

1. Refresh token binds to the **exact client/grant**, is active, and is unrevoked.
2. Current grant remains permitted across **subject, tenant, policy, and resource**.
3. Requested/issued scopes **never exceed the approved grant**.
4. If policy demands **re-consent due to material changes**, the AS refuses silently issuing new rights via refresh.
5. If refresh token rotation is enabled, handle **single-use/reuse detection** and state atomically.

### When Can Old Permissions Be Refreshed?

Depends on policy:

- **Keep old permissions** if still allowed and the new presentation does not affect the granted rights.
- **Narrow permissions** if policy reduced rights while part of the grant remains valid per contract.
- **Reject refresh, require re-authorization** if the grant requires fresh consent or was revoked.

There is no universal rule that "bumping consent version automatically invalidates refresh tokens" across every AS. Still, **permissions must never auto-escalate** merely because a client holds a valid refresh token.

**Revoking refresh tokens/grants does not immediately invalidate old JWT access tokens** at Resource Servers verifying only signatures and `exp`. Use token revocation/epochs/denylists or fitting TTLs if early cut-off is required.

## 13. Storage Design: Presentation Registry, Decision Log, and Current Grant

A controllable organization splits data into three groups instead of dumping everything into one **user_consented** table.

### 13.1. Published Content Registry

~~~sql
-- Illustrative PostgreSQL; omits full access-control policies.
CREATE TABLE consent_presentations (
    presentation_id       TEXT NOT NULL,
    version               TEXT NOT NULL,
    locale                TEXT NOT NULL,
    canonical_content     TEXT NOT NULL,
    content_sha256        TEXT NOT NULL,
    scope_catalog_version TEXT NOT NULL,
    published_at          TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (presentation_id, version, locale)
);
~~~

**Design rule:** published releases must be **business-immutable**; insert a new row on content edits. Digest storage must pair with protections blocking unauthorized updates/deletes. Never rely on a PRIMARY KEY alone to ensure immutability since anyone with UPDATE rights can overwrite rows in place.

### 13.2. Decision Events for Audit

~~~sql
CREATE TABLE consent_decision_events (
    event_id              TEXT PRIMARY KEY,
    transaction_ref       TEXT NOT NULL UNIQUE,
    grant_ref             TEXT,
    event_type            TEXT NOT NULL,
    actor_ref             TEXT NOT NULL,
    subject_ref           TEXT NOT NULL,
    tenant_ref            TEXT,
    client_id             TEXT NOT NULL,
    resource_ref          TEXT NOT NULL,
    requested_scopes_json JSONB NOT NULL,
    approved_scopes_json  JSONB NOT NULL,
    presentation_id       TEXT,
    presentation_version  TEXT,
    presentation_locale   TEXT,
    presentation_digest   TEXT,
    policy_version        TEXT NOT NULL,
    decided_at            TIMESTAMPTZ NOT NULL,
    recorded_at           TIMESTAMPTZ NOT NULL
);
~~~

This is an **illustrative design**, not a standard schema; nullability, foreign keys, event types, identity tables, and retention must be carefully engineered. **`UNIQUE transaction_ref`** here assumes **one terminal decision per transaction**; systems recording intermediate events need separate **decision transaction IDs** or event models rather than forcing everything under that UNIQUE key.

**DENIED** should emit its own event with an **empty approved scopes** set, never creating an APPROVED grant from a rejected request. **REVOKED** events can reference an existing grant via an independent transaction/command.

### 13.3. Current Grant for Permission Checks

~~~sql
CREATE TABLE current_oauth_grants (
    grant_ref              TEXT PRIMARY KEY,
    subject_ref            TEXT NOT NULL,
    tenant_ref             TEXT,
    client_id              TEXT NOT NULL,
    resource_ref           TEXT NOT NULL,
    approved_scopes_json   JSONB NOT NULL,
    status                 TEXT NOT NULL,
    revision               BIGINT NOT NULL DEFAULT 1,
    last_decision_event_id TEXT NOT NULL,
    expires_at             TIMESTAMPTZ,
    revoked_at             TIMESTAMPTZ
);
~~~

In production, add **CHECK constraints/foreign keys**, client/subject/tenant indexes, appropriate encryption/ACLs, and duplicate-grant prevention. User identifiers can be personal data requiring dedicated lifecycle management.

**Separate the two purposes:** at runtime, the AS reads **current_oauth_grants** to evaluate token issuance; during audits, inspect **consent_decision_events** and **consent_presentations** to trace which decision and content produced the grant.

## 14. Atomicity: Never Turn a v2 Screen Approval into v3 Permissions

A dangerous race condition:

~~~text
10:00:00  User opens consent screen v2, permissions [orders:read]
10:00:02  Deployment publishes v3, permissions [orders:read, orders:export]
10:00:04  User clicks Approve on v2 tab
10:00:05  AS reads "latest scopes" from v3 and persists grant with orders:export
~~~

This is **consent version confusion**: the user neither saw nor approved export rights.

Prevention:

1. At render time, the AS **pins the presentation version and requested/eligible scope snapshot** onto the transaction.
2. Upon Approve, the AS loads the **server-side transaction**, confirming it is unexpired/unfinished and session/actor match.
3. The AS recomputes mandatory policies to guarantee **no forbidden rights are issued**.
4. **Never widen granted permissions beyond what was displayed and validly decided.**
5. If changes invalidate the displayed content, **abort/restart the transaction** or re-render the new version.
6. Write the decision event and current grant **within one consistent transaction**.
7. Repeated or competing Approve/Deny requests must resolve to a single policy-compliant outcome.

~~~mermaid
flowchart TD
    A["User submits Approve for transaction T"] --> B["AS loads + locks transaction T"]
    B --> C{"T unexpired, incomplete, right actor?"}
    C -->|No| X["Reject, grant nothing"]
    C -->|Yes| D["Load presentation version pinned on T"]
    D --> E{"Content digest, tenant, client, resource match?"}
    E -->|No| X
    E -->|Yes| F["Evaluate current authorization policy"]
    F --> G{"Policy still permits displayed scope?"}
    G -->|No| R["Require fresh decision or Deny"]
    G -->|Yes| H["Atomically commit decision event + grant revision"]
    H --> I["Issue code/grant with approved scopes"]
~~~

If a new policy **tightens** rights, the AS can reject or issue only the permitted subset per contract; never silently use a newer release to expand permissions.

### Never Rely Solely on Frontend Optimistic Revisions

A form field **version=3** sent by the browser is insufficient. If an attacker modifies it to 99, the AS must ignore the untrusted value or validate strictly against the server-side snapshot. **CSRF tokens, session binding, anti-clickjacking, and single-use transactions** remain essential to protect approval actions.

## 15. Java: Verifying Versions and Persisting Transaction Decisions

The Java snippet below is **Java/Spring-style pseudocode** for the consent management layer. Classes **TransactionRepository, GrantRepository, DecisionEventRepository, PolicyEngine** are illustrative, **not a complete OAuth library**.

~~~java
@Transactional
public ConsentResult approve(
        String transactionId,
        AuthenticatedActor actor
) {
    // Lock server-side record; distrust browser-supplied scope/version.
    ConsentTransaction tx =
            transactionRepository.findByIdForUpdate(transactionId);

    if (tx == null || tx.isExpired() || tx.isCompleted()) {
        throw new InvalidConsentTransaction();
    }
    if (!tx.mayBeDecidedBy(actor)) {
        throw new ForbiddenConsentDecision();
    }

    PublishedPresentation presentation =
            presentationRepository.findImmutableVersion(
                    tx.presentationId(),
                    tx.presentationVersion(),
                    tx.locale()
            );
    if (presentation == null ||
            !presentation.digest().equals(tx.presentationDigest())) {
        throw new StaleConsentPresentation();
    }

    ClientRegistration client = clientRegistry.requireActive(tx.clientId());
    PolicyDecision current = policyEngine.evaluate(
            actor, client, tx.tenant(), tx.resource()
    );

    // Ensure no scope is granted that was never displayed.
    Set<String> approved = intersect(
            tx.scopesActuallyShownToActor(),
            current.eligibleScopes()
    );
    if (approved.isEmpty() || current.requiresNewPresentation()) {
        throw new ConsentMustRestart();
    }

    ConsentDecisionEvent event = decisionEvents.appendApproved(
            tx, actor, approved, current.policyVersion()
    );
    OAuthGrant grant = grantRepository.upsertWithRevision(
            tx.subject(), tx.tenant(), client.id(),
            tx.resource(), approved, event.id()
    );
    tx.completeExactlyOnce(event.id());

    return new ConsentResult(grant.id(), grant.revision());
}
~~~

**What must be real in production:**

- **`@Transactional`** works properly only when repositories, transaction managers, isolation, and locking are correctly configured. In multi-instance AS deployments, never rely on an in-memory mutex for concurrency safety.
- **`intersect`** illustrates permission bounding and **does not authorize partial approval** if UI and policy mandate explicit all-or-nothing user agreement. When a fresh decision is needed, halt and re-display.
- **`scopesActuallyShownToActor()`** must come from the trusted transaction, never browser parameters.
- **`upsertWithRevision`** must explicitly define cumulative merging, replacement, narrowing, or creating a new grant; never merge scopes from an old grant without checking policy/consent.
- **Grant/token issuance** afterwards still must verify client, authorization code, PKCE, redirect URI, issuer, and other OAuth constraints.

### Optimistic Concurrency on Current Grants

Example conditional revision update:

~~~sql
UPDATE current_oauth_grants
SET approved_scopes_json = :new_scopes_json,
    revision = revision + 1,
    last_decision_event_id = :new_event_id
WHERE grant_ref = :grant_ref
  AND revision = :expected_revision
  AND status = 'ACTIVE';
~~~

Only when updated row count equals **1** does the concurrent update succeed. Execute within one transaction alongside events/conditions; never record a `"COMMITTED"` decision event if the grant update failed unless an explicit event-sourcing architecture handles it.

## 16. Multi-Tenant and Admin Consent Versioning

In enterprise systems, an administrator can approve an application **for an organization**:

~~~text
actor_ref         = admin-7
decision_source   = TENANT_ADMIN
subject_ref       = tenant-A (or tenant-level permission owner)
tenant_ref        = tenant-A
client_id         = sales-report
approved_scopes   = orders:read
presentation_v    = tenant-consent-v2
~~~

This is an **illustrative model**. Depending on the platform, subject/actor/resource owner may be modeled differently. Key points:

- **Actor** is the person or workload actually executing the decision.
- **Decision source** indicates whether approval authority came from user, admin, or policy.
- **Tenant boundary** must bind to the decision.
- **Presentation version** must match the permissions shown for **admin consent**, never pretending it was individual consent from every user.

If an admin has authority only in tenant-A, their record must never grant permissions in tenant-B. When the admin loses authority or the organization updates policy, the system must evaluate grant status under explicit rules rather than relying on an old **`approved=true`**.

**Admin consent does not turn application permissions into user-delegated permissions.** With Client Credentials grants, rights belong to the client/service principal per registration/policy; access tokens do not necessarily represent an end user. The Resource Server still verifies tenant, audience, scope, and business permissions.

## 17. Audit, Privacy, and Retention of Consent Versions

Versioning aids auditing yet creates records tying **who did what, when, with which app**. Design access controls and retention proportionately.

### Store Only as Needed

- **Decision ID / transaction ID / grant_ref** containing no real tokens.
- **Actor/subject references** verified by the trusted system, plus tenant when relevant.
- **Client identity** and authorized registration metadata from that point in time.
- **Requested/approved scopes, resource, and policy version**.
- **Presentation ID, version, locale, digest**, linked to the immutable snapshot.
- **Decision type** APPROVE/DENY/REVOKE, timestamps, commit outcome.
- **Normalized reason codes** and critical authorization conditions per audit policy.

### Never Store Out of Habit

~~~text
Authorization: Bearer <access-token>
refresh_token=<refresh-token>
id_token=<id-token>
authorization_code=<code>
code_verifier=<pkce-verifier>
client_secret=<secret>
session_cookie=<cookie>
raw JWT / raw token endpoint request and response
~~~

Never use raw tokens as event primary keys or correlation IDs. With JWS JWTs, payloads are typically **readable**; logging entire JWTs leaks unnecessary claims. **Refresh tokens** sustain long-lived access and are especially dangerous inside logs or shared audit stores.

### Retention and Erasure Rights

Depending on audit needs, legal obligations, and service type, data may require defined retention windows followed by deletion, minimization, or pseudonymization per workflow. **Immutable audits** at the application layer do not mean "retain all personal identifiers forever without privacy safeguards".

Separate permissions across roles that **publish content**, **read audits**, **manage grants**, and **revoke tokens**. Monitor audit access and administrative edits. Where high tamper-resistance is required, use independent append-only log stores and clear operational governance rather than relying on a lone hash.

## 18. Consent Phishing and Version Confusion

One abuse vector is **consent phishing**: attackers register an OAuth client, lure victims onto the genuine Authorization Server, and trick them into approving the client's permissions. **Versioning alone does not stop phishing**, yet helps investigators determine:

- Which **client name and publisher** did the victim see?
- Which scopes/resources were displayed?
- Which Vietnamese/English wording was shown?
- Did client registration or permission descriptions change right before approval?
- Which account/tenant recorded consent and under what policy?

### Discrepancies to Prevent

| Discrepancy | Risk | Defense |
|---|---|---|
| UI shows v2 yet server records v3 | User receives unviewed permissions | Pin version/digest and scope snapshot to transaction |
| Client changes name/logo after user approves | Audit shows new metadata and corrupts history | Store or reference registration metadata at decision time |
| Scope catalog changes meaning without workflow updates | Old permissions interpreted more broadly | Version catalog/policy; assess impact on existing grants |
| App switches tenant between display and commit | Decision applies to wrong tenant | Server-side tenant/subject/client binding |
| User clicks Deny yet API gets new token | Consent failed yet grant/token opened | Atomic state, check token issuance, and negative tests |
| Replay/duplicate approve events | Writes multiple grants or conflicting permissions | Idempotent transaction handling and concurrency control |
| Using `prompt=consent` to self-escalate scopes | Over-privileged grant | AS verifies scope/resource/policy independently of request params |

**Many values in authorization requests and consent forms come from the client/browser and cannot be trusted to prove "what was approved".** The AS must derive decision semantics from trusted state, registries, and policies.

## 19. When Investigating or Responding to Incidents

Suppose the system discovers Sales Report received an access token with **orders:export**, yet the user has only a v1 APPROVED event for **orders:read**.

Response procedure:

1. **Trace grant and token lineage:** client, subject, tenant, resource, token issuance timeline; never expose raw tokens.
2. **Reconcile versions:** presentation v1/v3, content digest, scope catalog/policy versions, and decision events.
3. **Locate the escalation source:** did the AS miscompute eligible scopes, did a refresh escalate rights, was there separate admin consent, a migration bug, or broken token validation?
4. **Stop further impact:** tighten policy, block new grants/tokens, revoke affected refresh tokens or grants.
5. **Handle unexpired access tokens:** apply appropriate revocation/denylists/epochs/introspection; never assume deleting a consent record kills old JWTs.
6. **Inspect the Resource Server:** determine whether exports actually occurred and whether API permissions were checked post-token validation.
7. **Correct data and evidence properly:** append a correction event if audit records erred; avoid silently rewriting v1 history into v3.
8. **Add regression tests:** permission escalation, stale versions, replay, caching, and concurrency.

**Never conflate two incident types:** wrong consent versions are usually **grant/policy/audit integrity** bugs; they do not imply the AS's private signing key leaked. If evidence indicates signing-key compromise, follow a separate trust-revocation incident plan.

## 20. Test Matrix for Recording Consent Versions

| ID | Scenario | Expected Outcome |
|---|---|---|
| **S01** | User views v1, Approves matching client/scope/resource | Event references v1/digest/locale; grant matches permissions |
| **S02** | User views new v3 and actively Approves expanded permissions | New event records v3; grant revision increments per policy |
| **S03** | User Denies a new request | DENIED event records exact version; no token issued for that request |
| **S04** | Revoke previously Approved grant | Records REVOKED, current grant inactive per policy; APPROVED history remains queryable |
| **S05** | Non-material copy edit and policy permits grant reuse | No auto-escalation of scopes; reuse decision audited per policy |
| **F01** | UI renders v2, server saves v3 by reading latest at submit | Blocked; never grants unshown scopes |
| **F02** | Browser modifies `presentation_version` in form | Modified value ignored; reconciled against server-side transaction |
| **F03** | Browser modifies `approved_scope` from read to export | Never grants unshown/unpermitted scope |
| **F04** | Client A uses client B's consent record | Rejected |
| **F05** | User A/tenant-A record attached to user B/tenant-B | Rejected |
| **F06** | Content snapshot modified without bumping version | Detects digest mismatch/integrity failure; refuses treating as valid old version |
| **F07** | One locale changes meaning while keeping old version/digest | Catches broken publish process; never silently applies |
| **F08** | Grant v1 `orders:read`, new request asks `orders:export` | Never auto-escalates from old grant |
| **F09** | New policy bans old scope | AS/RS tightens per policy without waiting for user Approval of banned rights |
| **F10** | Authorization transaction expires before Approve is clicked | Rejected, creates no new grant |
| **F11** | Two tabs submit Approve on same transaction | Single consistent final decision |
| **F12** | Competing Approve and Deny on same transaction | Never writes conflicting results or issues policy-violating tokens |
| **F13** | Event commit succeeds yet grant update fails | Never reports false COMMITTED status or applies designed consistency handling |
| **F14** | Current grant revision changed before update | Conditional update fails; never overwrites newer revision |
| **F15** | Client sends old refresh token asking for new scope | Never issues beyond approved grant |
| **F16** | Consent revoked while client still holds refresh token | Token endpoint rejects per revoke/client policy |
| **F17** | Old JWT access token after grant revocation | RS follows revocation/TTL policy; never assumes old claims updated |
| **F18** | Access token has right scope yet wrong audience | RS rejects |
| **F19** | Access token has right audience/scope yet another tenant's resource | RS denies per object-level policy |
| **F20** | ID token or refresh token sent as Bearer to API | RS rejects wrong credential type |
| **F21** | Tenant-A admin approves for tenant-B | AS denies lacking authority |
| **F22** | OIDC `prompt=consent` sent yet user hasn't approved | Never treats request parameter as APPROVED decision event |
| **F23** | App changes metadata/name after old approval | Audit still recovers historical metadata/presentation |
| **F24** | APM/logs/tracing debug enabled during Approve/token exchange | Zero raw codes/verifiers/access/refresh tokens or session cookies |
| **F25** | Consent snapshot lost or digest unverifiable | Never fabricates old content; reports missing evidence/applies policy |
| **F26** | Two AS nodes concurrently update one grant | Revision/transaction controls prevent lost events or unauthorized escalation |
| **F27** | New DENY decision while prior grant is ACTIVE | Behaves per policy; never assumes Deny revokes all prior tokens |
| **F28** | Permission granted by admin via policy | Event specifies `decision_source`; never falsely labels as user approval |

**Evaluate tests via actual state**: presentation digest, decision event, current grant, issued tokens, and Resource Server outcome. HTTP 200/400 alone is insufficient; a failing request may still have committed a wrong grant or issued tokens prior to rollback.

### Illustrative Test: Version Changes While Form Is Open

~~~text
Given:
  Transaction T pins presentation v2, scopes=[orders:read]
  User is viewing v2.
  System publishes v3, adding orders:export.

When:
  User clicks Approve on v2 form.

Then:
  Granted permissions do not include orders:export just because latest=v3.
  Event records exact v2 and v2 digest if decision remains valid.
  If policy requires v3, T is rejected/restarted to show v3.
  No tokens are issued for unapproved permissions.
~~~

## 21. Consent Versioning Implementation Checklist

1. **Concepts:** Have presentation version, grant revision, policy version, and scope catalog version been separated?
2. **Snapshots:** Can every decision reconstruct the exact content/locale/scopes/resource actually displayed?
3. **Immutability:** Does published content get a new revision rather than mutating in place?
4. **Digests:** Are canonicalization rules, digest verification, and snapshot edit/delete protections enforced?
5. **Actor/subject:** Are decider and authorized principal accurately recorded, separating user/admin/policy?
6. **Client/tenant:** Is consent bound to the exact OAuth client, account/tenant, and resource?
7. **Transaction binding:** Does the AS pin presentation/scopes at render time, distrusting browser versions/scopes?
8. **Policy:** Are materiality/re-consent rules defined for privilege increases, resource changes, or purpose shifts?
9. **Deny:** Is denying a new request distinguished from revoking an existing grant?
10. **Grant:** Does the current grant track version/revision, ACTIVE/EXPIRED/REVOKED state, and validity bounds?
11. **Concurrency:** Are Approve/Deny, content publishing, grant updates, and code exchange protected by transactions/locking?
12. **Token endpoint:** Does code exchange or refresh never issue scopes/audiences exceeding the grant?
13. **Token validation:** Does the RS enforce issuer, audience, expiration, token type, scope, and object-level authorization?
14. **Revocation:** Are policies defined for refresh tokens, JWT/opaque access tokens, and caches post-revocation?
15. **OIDC:** Are `prompt=consent`/`offline_access` distinguished from approval versions or immutable refresh tokens?
16. **Multi-tenant:** Does admin consent stay isolated per tenant without turning service rights into user delegation?
17. **Audit:** Do decision events capture evidence, timestamps, policy versions, and safe correlation IDs?
18. **Privacy:** Are retention, access, deletion/pseudonymization handled without collecting raw credentials?
19. **Security:** Does the consent screen have CSRF/clickjacking protection, trusted client metadata, and anti-phishing UX?
20. **Regression:** Are there tests for stale versions, scope escalation, tampering, double submit, replay, revocation, token leakage, and RS enforcement?

## 22. Self-Assessment Questions

**1. Why is storing only `consented=true` insufficient?** Because it fails to record which permissions the user approved, under which screen version, for which client/tenant/resource, and when.

**2. Is consent presentation version the same as access token version?** No. Presentation version describes displayed content; tokens have independent lifecycles and claims.

**3. Does fixing a typo from v2 to v3 force every user to re-consent?** Not by default. Policy should classify whether the change materially affects permissions.

**4. If v3 adds orders:export, does a v1 orders:read grant automatically escalate?** No. The AS must apply the appropriate fresh approval/grant policy.

**5. Does a consent content hash prove the user saw and agreed to it?** No. Hashes only verify content integrity; actor, session/transaction binding, decision events, and storage protections are also needed.

**6. Why store locale?** Because translations and phrasing can differ; auditors need to know which language version the decider actually saw.

**7. When a user Denies a scope-expansion request, are all prior grants automatically revoked?** No. Denying a new request and revoking an existing connection are separate actions needing explicit semantics.

**8. Does incrementing grant revision upon revocation require creating a new consent presentation version?** No. Changing grant rights/status does not mean the consent screen changed.

**9. Should `consent_version` be placed in every JWT access token?** Not required by OAuth. Even with internal claims, the RS still must check current state when early revocation is needed.

**10. Why don't refresh tokens automatically permit requesting scopes from a new presentation?** Because refresh tokens bind to the issued grant and must pass AS checks; a new presentation version never widens rights automatically.

**11. Can a tenant-A admin's consent record be used for tenant-B?** No if the decider lacks authority in tenant-B; records must bind strictly to tenant.

**12. What is the single most important test for version confusion?** Render v2, publish v3 while the form is open, then Approve v2: the system must grant zero permissions introduced only in v3.

**Takeaway:** **Recording consent versions preserves the exact meaning of authorization decisions over time.** To achieve that, a system needs **immutable published content, versions/locales/digests, snapshots of displayed permissions, decision events, and revisioned current grants**, all bound to the right **actor, subject, client, tenant, resource, and authorization transaction**. When scopes, policies, or content change, the AS must evaluate **reuse, re-consent, narrowing, or revocation** rather than auto-escalating rights. Access tokens and refresh tokens continue obeying independent lifecycles; **the Resource Server still must check issuer, audience, scope, expiration, and resource permissions**, even when consent versions are thoroughly recorded.
