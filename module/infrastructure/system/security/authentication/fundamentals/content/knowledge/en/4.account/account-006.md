# Account Linking

A person may hold an internal application account, a corporate identity provider account, a social media account, and several different sign-in methods. **Account linking** is the process of establishing a verified relationship between those identities so the application knows different authentication events can lead to **the same application account**.

This is a sensitive operation: if an attacker's identity is mistakenly linked to a victim's account, the attacker can sign in using their own method without knowing the victim's password. Conversely, proper linking helps users transition from passwords to passkeys or enterprise sign-in, preserve data, and avoid having to create new accounts repeatedly.

This lesson belongs to the **Account** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** course. Its content connects knowledge of credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity linking, and account recovery toward a shared goal: understanding trust boundaries and designing authentication flows resistant to phishing, replay, and sign-in abuse.

## 1. Learning outcomes

After this lesson, learners can:

- Explain the difference between **account linking**, **federated login**, **account merging**, and **binding an additional authentication method**.
- Identify which identity data is stable enough to store links and why **matching emails do not prove two accounts belong to the same person**.
- Design a linking flow requiring valid evidence on both the application account side and the identity provider side.
- Prevent account takeover via callbacks, implicit linking, provider mix-up, replay, session fixation, session hijacking, and recovery procedures.
- Specify how to detect conflicts, unlink accounts, revoke access, audit, and test race conditions.

## 2. Distinguishing easily confused concepts

| Concept | Nature | Example |
| --- | --- | --- |
| **Account (application account)** | Internal object attached to data, permissions, and lifecycle in the system | `user_id = u_1042` owns profile, orders, and in-app permissions |
| **External identity** | Identity identified and authenticated by an external provider | A `sub` issued by an OpenID Provider |
| **Federated login / SSO** | Sign-in based on authentication results from an identity provider | Employee uses corporate IdP to enter SaaS |
| **Account linking** | Recording that an external identity belongs to a specific application account after verification | Linking `(issuer, subject)` with `u_1042` |
| **Account merging** | Combining data, permissions, or history of two already-existing application accounts | Merging two profiles with separate invoices and data |
| **Authenticator binding** | Enrolling an additional authentication factor/method for an account | Adding a passkey, security key, or MFA method |

These actions may appear on the same screen yet carry different risks and rules. Signing in via an IdP **does not automatically** grant permission to link to an older account. Linking two identities **does not automatically** permit merging two datasets; account merging requires dedicated policies on data conflicts, ownership, and reversibility.

For passkeys, adding a WebAuthn credential to an account is typically **authenticator binding**, not linking to a social account. In both cases, operations that change who can sign in require sensitive controls.

## 3. Identity model: keeping the internal account as the anchor

Applications need a stable internal identifier independent of email or sign-in providers. For example:

```text
Application account: user_id = u_1042
    ├── Internal password (if still supported)
    ├── Registered passkey
    ├── External identity: issuer A + subject 8xQ...
    └── External identity: issuer B + subject 29P...

Organization/authorization: checked separately by user_id and tenant_id
```

In OpenID Connect (OIDC), the **`iss` (issuer) and `sub` (subject)** pair is the primary identifier for recognizing a subject at an issuer. `sub` is meaningful only within the verified issuer's scope; two IdPs may issue the same `sub` string to two different people. Some IdPs use **pairwise subjects**: the same person can receive different `sub` values across different applications. Therefore, never use `sub` alone or try to infer cross-app relationships via email.

A minimal table storing links might look like:

```sql
-- Structural illustration; adjust data types per DBMS.
CREATE TABLE external_identity_links (
    link_id          UUID PRIMARY KEY,
    user_id          UUID NOT NULL REFERENCES users(id),
    provider_key     VARCHAR(120) NOT NULL,
    issuer           VARCHAR(1024) NOT NULL,
    subject          VARCHAR(1024) NOT NULL,
    linked_at        TIMESTAMP NOT NULL,
    linked_by        UUID NOT NULL,
    status           VARCHAR(20) NOT NULL,
    UNIQUE (issuer, subject)
);
```

`provider_key` is used to look up trusted IdP configuration, while `issuer + subject` is the protocol-verified identifier key. When a system uses multiple client scopes or providers with non-standard subject rules, model that identifier scope explicitly and preserve the invariant that **one external identity is never arbitrarily attached to two internal accounts**. Database constraints prevent two concurrent linking processes from creating contradictory state.

### Why not use email as the linking key?

Emails can change, be revoked, be reassigned, be shared, or remain unverified. Even the claim `email_verified: true` only reflects the evidence the provider holds about the email address under their own policy; it does not prove an older application account belongs to the same owner. Moreover, two organizations may govern domains and accounts under different policies.

**Counterexample:** Alice has an application account `alice@example.com`. Another party controls a new identity at an IdP with the same email (due to mailbox reassignment, misconfiguration, or an unverified provider). If the application auto-links by email, the other party can sign in to Alice's account. The safe approach is requiring the application account owner to **authenticate separately** before accepting the link.

Display name, username, phone number, or email domain are likewise not default substitutes for an IdP's stable identifier pair. They may be used to **suggest** linking in the UI, but never as standalone proof.

## 4. Common linking flows

### 4.1. Signed-in user wants to add an IdP

This is the easiest flow to control because the application already knows the target internal account:

1. User signs in to the application account and opens **Security → Sign-in methods → Link**.
2. Server verifies current session, operation permission, and, where risk warrants, requires sufficiently recent **re-authentication/step-up**—such as a verified password, passkey, or appropriate MFA.
3. Server creates a time-limited, single-use **linking transaction** bound to `user_id`, session, chosen IdP, and `LINK` intent; generates random protocol values required.
4. Browser redirects to the IdP via a supported sign-in flow. User authenticates with **the exact IdP account** they want to link.
5. Callback is fully verified server-side. Service extracts the verified `issuer + subject` and confirms this identity is not linked to another account.
6. If valid, service saves the link in a DB transaction, writes an audit log, and clearly notifies the user of the outcome.

```mermaid
sequenceDiagram
    actor U as User
    participant App as Application
    participant IdP as Identity Provider
    participant DB as Database
    U->>App: Request to link IdP in current session
    App->>App: Verify session and step-up if needed
    App->>App: Save LINK transaction with state, PKCE, nonce, TTL
    App-->>U: Redirect to IdP
    U->>IdP: Authenticate external identity
    IdP-->>App: Callback with authorization code and state
    App->>App: Verify transaction, token, and identity
    App->>DB: Store link with unique constraint
    DB-->>App: Success or conflict
    App-->>U: Confirm result and send notification
```

Merely showing an IdP picker screen or receiving a successful callback **is insufficient** to record a link. The final decision must rely on both the authenticated target account session and valid proof from the IdP.

### 4.2. User starts from a “Sign in with X” button

After the user authenticates with the IdP, the application looks up the `issuer + subject` pair:

- **Link exists:** sign in to the exact stored `user_id`, then create an application session per policy.
- **No link yet, new account creation permitted:** create a new account only if the user journey, registration policy, and required evidence allow it.
- **No link yet, user wants to use an existing app account:** require them to sign in and prove control of the **existing account**, then initiate a dedicated linking transaction. Do not silently link due to matching email.
- **Identity already linked to another account:** do not reattach; require a verified conflict-resolution/support flow.

Never use browser-supplied parameters like `user_id`, `email`, or `link=true` as the basis for picking the target account. The server must store the **login vs. link intent** and bind it to the transaction prior to redirection.

### 4.3. Linking in enterprises and multi-tenant environments

For B2B SaaS, internal users may need to link with an organization's SSO identity:

- Verify the IdP configuration belongs to the right organization, matching `issuer`, user identifier, and relevant tenant constraints.
- Distinguish **authentication** from **organization membership**: an IdP authenticating Alice does not automatically grant Alice access to all customer data.
- Check memberships, roles, and resources server-side under a reliably determined `tenant_id`; do not rely on email domains or browser-side tenant selection.
- For provisioning/deprovisioning (e.g., via SCIM or dedicated sync), define authoritative data sources, offboarding rules, and session/token revocation timing.

If two tenants have users with the same email, the system must not merge their data or permissions based solely on that address. You may use one global `user_id` with a separate tenant membership table, or another explicitly designed model; the key invariant is that **identity linking never crosses authorization boundaries between organizations**.

## 5. Callback verification and trust boundaries

For providers supporting **OIDC Authorization Code Flow**, a trustworthy implementation typically needs:

| Control | Role |
| --- | --- |
| Unpredictable, single-use random `state` | Binds callback to initiated transaction; prevents login CSRF, link CSRF, and transaction confusion. |
| PKCE (`code_verifier`, `code_challenge`) | Binds the authorization code to the initial request, mitigating code interception and unauthorized exchange. |
| `nonce` when used in OIDC flows | Binds the ID token to the associated auth request, reducing token replay or substitution risk. |
| Verify `iss`, `aud`, signature, `exp`, `iat`, and relevant claims | Accept only valid tokens issued by the right IdP for the right application; check `azp`, `auth_time`, `acr` when context/protocol requires. |
| Pin IdP config to transaction | Prevents issuer confusion, tenant mix-up, endpoint confusion, or mixing responses across providers. |
| Exact registered redirect URI; exchange code in trusted component | Avoids callbacks to untrusted endpoints and avoids leaking secrets/tokens. |
| Valid target account session and exact `LINK` transaction | Prevents attackers from arbitrarily picking internal accounts to link. |

When using session cookies, state-changing requests need CSRF protection; cookies should have `Secure`, `HttpOnly`, and appropriate `SameSite` attributes. Linking transactions must never rely solely on cookies without `state` and server-stored intent checks. After linking a new authentication factor, consider rotating the session or re-evaluating existing sessions per risk policy.

**Protocol note:** OAuth 2.0 primarily addresses delegated resource access, not proving user identity by itself. If a provider supports only OAuth without an OIDC ID token, the application must use the identity endpoint and trusted verification mechanisms per the provider's documentation; never treat an arbitrary access token as identity proof, nor trust browser-submitted profile info.

### Boundaries to model

```text
[Browser / device]
    └─ linking request, potentially attacker-controlled or phished
           │  (untrusted boundary)
           ▼
[Application server] ── internal LINK transaction/session ──> [Account DB]
           │
           └─ verified OIDC code + token
                      │  (external IdP boundary)
                      ▼
              [Identity Provider]
```

The application server is responsible for deciding **which external identity links to which internal account**. The IdP is responsible for authenticating the external identity per its policy; the IdP's result does not inherently confirm the acting person owns an older application account.

## 6. Mandatory safety rules when persisting links

Before saving, verify all of the following simultaneously:

1. **Right target account:** `user_id` comes from the verified session and stored transaction, never from a query string or callback email.
2. **Deliberate intent:** the user actively chose to link the specific IdP; the transaction is time-bound and processed only once.
3. **Appropriate authentication freshness:** the target account is re-authenticated when required, especially for privileged accounts or when old sessions risk compromise.
4. **Valid proof from IdP:** use only `issuer + subject` extracted from verified authentication results.
5. **No conflicting link:** the same external identity does not already belong to another account. If it matches the current account, idempotent success may be returned.
6. **No privilege escalation:** linking a sign-in method never directly alters tenant, admin rights, roles, or data ownership.
7. **Atomic operation:** check and write the link inside a transaction; rely on unique constraints to resolve contention between concurrent requests.

Pseudocode illustrating the callback flow; functions are named by responsibility rather than a specific library:

```ts
async function completeAccountLink(callback, requestSession) {
  // Fetch transaction from server-side store, check TTL, and mark consumed.
  const tx = await consumeLinkTransaction(callback.state);
  require(tx?.intent === "LINK");
  require(tx?.boundSession === requestSession.binding);
  require(tx?.targetUserId === requestSession.userId);
  require(await isRecentAuthentication(requestSession, tx.requiredAssurance));

  // Exchange authorization code with PKCE and IdP config pinned in tx.
  const idToken = await exchangeAndValidateOidcCode({
    code: callback.code,
    providerConfig: tx.providerConfig,
    pkceVerifier: tx.pkceVerifier,
    expectedNonce: tx.nonce,
    expectedIssuer: tx.issuer,
    expectedAudience: tx.clientId
  });
  require(idToken.subject);

  await database.transaction(async (db) => {
    const existing = await db.findExternalIdentity(
      idToken.issuer, idToken.subject
    );
    if (existing && existing.userId !== tx.targetUserId) {
      throw new Error("IDENTITY_ALREADY_LINKED");
    }
    if (!existing) {
      await db.insertExternalIdentity({
        userId: tx.targetUserId,
        issuer: idToken.issuer,
        subject: idToken.subject
      }); // UNIQUE(issuer, subject) prevents race conditions
    }
    await db.recordSecurityEvent("ACCOUNT_LINKED", tx.targetUserId);
  });
}
```

In a real implementation, handle IdP error callbacks, defend against **mix-up** when integrating multiple IdPs, follow token validation rules of your chosen library, handle session rotation after step-up, and choose notification/session-revocation policies. **Never log authorization codes, access tokens, refresh tokens, ID tokens, passwords, OTPs, or full `state` values.** The pseudocode also omits rate limiting and anti-abuse policy.

## 7. Handling conflicts and edge cases

| Situation | Appropriate Handling | What to Avoid |
| --- | --- | --- |
| Unlinked external identity | Save once both sides are authenticated and transaction is valid | Looking up `user_id` by email automatically |
| External identity already linked to the target account | Return clear outcome; repeat may be idempotent, log per policy | Creating duplicate rows, escalating privileges, or creating a new account |
| External identity already linked to another account | Block linking; provide an ownership-verified resolution flow | Automatically “transferring” the link or merging two accounts |
| Provider email changes | Keep recognition via verified identifier key; update profile per policy | Treating new email as a new identity or auto-linking by email |
| User abandons callback or callback arrives late | Expire transaction; allow restarting from scratch | Accepting stale `state` or consumed codes |
| Two browsers submit link concurrently | Rely on unique constraints and atomic transactions; handle conflicts consistently | Checking “not exists” only before writing |
| IdP disconnected or misconfigured | Preserve link record safely, report error, re-verify configuration | Skipping signature, issuer, or audience checks as a “temporary workaround” |
| Two app accounts already hold separate data | Start a dedicated, approved **account merging** flow | Merging data and permissions merely because an IdP was linked |

A dangerous bug is “log in first, then auto-bind to whoever has the tab open.” On shared devices or in session-swapping scenarios, a user can accidentally link someone else's IdP account to the open app session. The UI should clearly display **both the target internal account and the provider identity being linked**, requiring confirmation when appropriate; the server must still rely on verified data rather than browser-rendered display content.

## 8. Unlinking, revocation, and account recovery

**Unlinking** is also a security operation. A “remove this sign-in method” request can cause account lockout or loss of traceability, especially if the account has only one sign-in method.

- Verify the requester holds a valid session, has operation permissions, and authenticated recently enough when policy requires.
- **Disallow removing the last sign-in/recovery method** unless a safe replacement method is configured; for enterprise-SSO-only accounts, a dedicated administrative procedure may be required.
- If removing a link due to suspected compromise, consider revoking app sessions, tokens, or related credentials and requiring re-authentication on active devices. Revoking at the app **does not equal** signing out of the IdP.
- Keep an audit trail of who, when, from which session/device, and which link changed; notify via verified channels while avoiding leaking tokens or sensitive info.
- When a user loses access to their IdP, do not let support bypass all verification steps. Recovery requires independent evidence, anti-impersonation procedures, and dispute resolution.
- For org-managed links, an employee offboarding or being disabled at the IdP may require revoking app permissions and active sessions. Define lifetimes, re-check policies, provisioning, and revocation events.

Distinguish **unlinking a sign-in method** from **deleting an application account**: unlinking removes only one sign-in path and should not silently delete profiles, invoices, history, or legal entitlements. Data must be handled by an independent account lifecycle process.

## 9. Threats and countermeasures

| Threat | Scenario | Countermeasure |
| --- | --- | --- |
| **Email-based takeover** | External account with matching email auto-binds to old app account | Require authentication of old account; link by stable IdP identifier |
| **Link CSRF** | Attacker tricks victim's browser into completing callback for attacker's identity | Server-side `LINK` transaction, single-use `state`, session binding, and intent confirmation |
| **Authorization-code injection / replay** | Code substituted or reused | PKCE, exact callback/redirect, single-use codes, transaction verification |
| **Token substitution / issuer mix-up** | App accepts token from wrong IdP or meant for another client | Pin IdP per transaction; verify signature, `iss`, `aud`, nonce, and relevant claims |
| **Session hijacking** | Attacker holds an old session cookie and adds their own sign-in method | Fresh step-up, CSRF protection, secure cookies, monitoring sensitive events |
| **Cross-tenant identity collision** | Two people share an email or have same `sub` at different issuers | Key identifiers with issuer; isolate tenant permissions; never link by email |
| **Recovery/helpdesk bypass** | Calling support to move link due to “lost device” | Independent verification, least-privilege support tools, logging, and alerts |
| **Race condition** | Two requests link the same external identity to two accounts simultaneously | DB transactions, unique constraints, conflict handling |

These defenses must be verified on **server behavior**, not merely by hiding a “Link” button in the UI. Contextually rate-limit link initiation, factor changes, callbacks, and recovery to reduce abuse; overly aggressive limits can also create denial-of-service risks for legitimate users.

## 10. Real-world example: project management SaaS with SSO

The project management system **WorkBoard** has user `u_1042` signing in with password and MFA. Their company rolls out SSO via a corporate IdP. The user wants to keep seeing their existing projects when signing in with SSO.

### Correct flow

1. User signs in to `u_1042` using their current method and opens the security page.
2. Application requires recent re-authentication, then creates a linking transaction with the corporate IdP configured for the organization.
3. User authenticates with the IdP. Server verifies a valid token for the right client, right issuer, and subject `s_789`.
4. Server checks `(corporate_issuer, s_789)` is not linked to another account and saves the link to `u_1042`.
5. Subsequently, whenever SSO returns the same verified identifier pair, the application authenticates the user as `u_1042`. Project view permissions are still checked by organization and role on every request.

### Flawed flow

The application receives email `linh@company.example` from SSO and searches for any internal account with the same email to auto-link. If that email was reassigned to a newcomer or the IdP/application is misconfigured, the newcomer can sign in to the old profile. That is an account takeover arising from **equating email with identity ownership**.

### Extension

Suppose `s_789` is already linked to `u_9876`, an account holding other projects. The system must reject the new link and route the user through a governed conflict-resolution/data-merge workflow. Never transfer the link to `u_1042` just because they are currently signed in, nor automatically delete `u_9876`.

## 11. Acceptance criteria and testing

A useful test suite covers success, failure, and concurrent operations:

| Test Case | Expected Outcome |
| --- | --- |
| Valid internal session, step-up satisfied, OIDC returns new identity | Exactly one link to current account; audit event recorded |
| Unauthenticated browser directly calls `LINK` endpoint | No link created; redirected to appropriate target-account auth flow |
| Matching email but different `issuer + subject` | No auto-linking or data merging |
| Wrong, missing, expired, or reused `state` | Callback rejected, no data modified |
| Reused authorization code or PKCE mismatch | No link created; no unauthorized new session issued |
| ID token with wrong issuer, audience, signature, nonce, or expired | Link rejected |
| Same external identity already linked to another account | Controlled rejection; no ownership transfer |
| Two concurrent requests try linking the same identity to two accounts | At most one transaction succeeds per unique constraint |
| User unlinks final method without a valid recovery path | Rejected or requires setting up an alternative method |
| Account has access revoked in tenant A | Cannot access tenant A with disallowed sessions/tokens, even if still holding valid identity in tenant B |
| Support agent requests moving a link without ownership proof | Link must not be changed |
| User unlinks and then signs in again with that IdP | App does not auto-restore old link; follows sign-in/create/recovery per policy |

Operational metrics to monitor include: link completion rate by IdP and device, identity conflict counts, related support ticket volume, callback failure rates by reason, time to detect and remediate unauthorized links, sensitive factor change counts, and accidental lockout rates. Metrics should separate legitimate users from automated traffic and never record secrets in telemetry.

## 12. Self-check exercise

An e-commerce platform has internal accounts registered via email. The platform adds a “Sign in with corporate account” button. There are three scenarios:

1. A signed-in user intentionally wants to link their corporate account.
2. An unauthenticated user signs in, and the IdP returns an email matching an existing internal account.
3. An `issuer + subject` is already linked to account A, yet the user is signed in to account B and clicks link.

Design the handling for each scenario: **evidence verified on both sides**, stored link data, rejection cases, and user feedback. Then add two attack scenarios via `state`/callback and one scenario involving loss of the final sign-in method.

**Suggested answers:** (1) Require an internal account session, appropriate step-up, and a valid IdP authentication; store link via `issuer + subject` after conflict checks. (2) Do not auto-link by email; require proving ownership of the internal account or follow the new-account creation flow per policy. (3) Reject linking because it already belongs to A; use a separate conflict-resolution flow. For callbacks, validate single-use transactions, session binding, and full appropriate OIDC/PKCE checks. For the final method, require a trusted replacement or recovery mechanism before allowing removal.

---

**Key takeaway:** account linking is a **decision that alters how someone can prove control over an application account**. Link only after proving authority over both the **target account** and the **external identity**, store clearly scoped identifier keys, defend against replay and conflicts, and keep authorization and account lifecycle in separate verification mechanisms.
