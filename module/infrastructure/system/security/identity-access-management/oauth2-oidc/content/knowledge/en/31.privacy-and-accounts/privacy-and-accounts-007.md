# Recycled Emails and Account Takeover Risks

Email addresses can change ownership over time. A corporate mailbox can be reassigned to a new employee; an email provider may allow re-registering a closed address; a domain can expire and be bought by another organization; aliases or shared mailboxes can be accessed by multiple people. Therefore, an email address is a contact attribute and potentially a login identifier, not a durable account identifier.

In OAuth 2.0 and OpenID Connect, applications should not use email as the primary key to identify federated users. In OIDC, the subject identifier is `sub` in the verified ID token, combined with issuer `iss`. The pair `(iss, sub)` identifies a subject within the issuer's scope. The `email` claim can change or be reused; `email_verified=true` indicates the OP performed steps to verify control of the address at verification time, not that the current user will retain that address forever.

If an application automatically merges accounts, transfers ownership, or grants full account recovery based solely on a matching email, the new recipient of that email can take over the former owner's account and data. Secure designs must separate identity from contact addresses, properly verify OIDC issuer/subject, manage email lifecycles, and require additional proof when linking, recovering, or transferring accounts.

This lesson belongs to the module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`. The module focuses on distinguishing OAuth 2.0 for authorization from OpenID Connect for authentication, covering authorization codes, PKCE, scopes, access tokens and ID tokens, token validation, session management, consent, refresh and revocation, and attack defenses for web, mobile, and services. The content applies at the general protocol and security architecture level; Java-, Spring-, or Spring Security-specific content is omitted.

## 1. Email is not a durable account identifier

Email is commonly used for contact, notifications, sign-in, or password recovery. These uses do not make email a stable identifier for a single human individual.

An email address can:

- Be reassigned by an organization when a former employee leaves.
- Be reissued by a provider after an old mailbox is closed.
- Point to a shared mailbox of a team or department.
- Be an alias forwarding to another mailbox.
- Lose owner control when a domain expires, DNS/mail routing changes, or the organization switches providers.
- Change when a user changes their name, switches providers, or updates their contact address.
- Be transferred by an organization administrator to a new person without involvement from applications holding account data.

Example: An works at `an.nguyen@corp.example`. When An leaves, the organization disables the mailbox and later assigns the exact same address to Binh. If an application uses email as the account key and allows "sign in with email" or "forgot password" based solely on current mailbox access, Binh may be treated as the owner of the account An previously created. An's historical data, invoices, documents, and access rights could be handed over to Binh.

Distinctions to keep clear:

| Attribute | Question it answers | Is it long-term stable? |
|---|---|---|
| Email | Where can mail be delivered? | Not guaranteed. |
| `email_verified` | Has the OP verified email control under its process? | Does not guarantee control will never change. |
| OIDC `sub` | Which subject is the issuer identifying? | Guaranteed by the issuer not to be reassigned within the issuer per OIDC. |
| OIDC `iss` | Which issuer issued the ID token? | Part of the trust context; must be verified exactly. |
| Local account ID | Which internal account record does the application manage? | Should be stable and independent of email. |

## 2. Account takeover risks when emails are recycled

Recycled emails can create several forms of account takeover or account confusion.

### 2.1 Password recovery for the new mailbox owner

An application stores An's account with email `an.nguyen@corp.example`. An leaves the organization and loses mailbox access. The organization reassigns the address to Binh. Binh clicks "Forgot password", receives a valid reset link at the current mailbox, and resets the password of An's old account.

The application verified that the current recipient controls the mailbox, but did not verify that this person has the right to inherit An's account data and identity. Current ability to receive email does not equal ownership of account history.

### 2.2 Auto-linking OIDC accounts by email

A user has a previously created local account. Later they sign in through an OIDC provider. If the application looks up accounts by `email` and automatically attaches the OIDC identity to the matched record, a recycled email can link the new person's identity to the former person's account.

### 2.3 Email overwriting and accidental account merging

If a system automatically updates the account's email every time it receives an ID token, a new or recycled email claim may overwrite the former owner's contact address. If the system has a uniqueness constraint and "merge on duplicate email" logic, two different people may be treated as the same account.

### 2.4 Lingering enterprise permissions

A corporate email may be reassigned before applications sync HR status, disable the old account, or revoke sessions and refresh tokens. The new person can access the former employee's resources if the application maps by email instead of a stable identity and lacks deprovisioning handling.

### 2.5 Hijacked domains or mailboxes

If a domain expires or mail routing is redirected to another party, whoever controls the new domain/mailbox can receive reset emails, magic links, or notifications containing sensitive data. Domain ownership does not prove the new controller is the same person who previously owned the account.

## 3. Using `(iss, sub)` as the OIDC linking key

In OpenID Connect, `sub` (Subject Identifier) is the user identifier issued by the OpenID Provider (OP). OIDC Core specifies that `sub` is locally unique and never reassigned within the issuer's scope. Applications should identify an OIDC identity by the pair:

```text
federated_identity_key = (issuer, subject)
                    = (iss, sub)
```

Never use `sub` globally on its own because two different issuers can issue the same `sub` string. Likewise, never rely solely on email because emails can change or be reused.

Example identity linking record:

```json
{
  "local_account_id": "acct_7f31d2",
  "federated_identities": [
    {
      "issuer": "https://id.example.test",
      "subject": "00u81exampleSubject",
      "linked_at": "2026-12-04T09:00:00Z"
    }
  ],
  "contact_email": "an.nguyen@example.net",
  "contact_email_verified_at": "2026-11-20T08:30:00Z"
}
```

`local_account_id` is the application's internal key; the external identity is a linked credential/federated identity attached to that account. Email is a separate contact attribute.

Before using `iss` and `sub`, the client must verify the ID token per OIDC: signature or trusted verification method, exact issuer, audience, expiration, `nonce` when applicable, and related conditions. Never read an unverified JWT payload and use `sub` or `email` as linking evidence.

### Public and pairwise subject identifiers

An OP may issue public subjects or pairwise subjects depending on configuration. Pairwise subjects restrict different clients from correlating the same user's activity. Consequently, the same person may receive different `sub` values across different clients/sectors. Applications should not infer that two different subjects are the same person solely because their emails match; if linking across multiple clients is needed, use a mechanism explicitly supported by the OP and identity management system.

If migrating to a new issuer, `iss` may change and the `(iss, sub)` pair changes too. Identity migration requires a controlled migration/reauthentication process, never automatic merging based on email.

## 4. What do `email` and `email_verified` mean?

OIDC may return `email` and `email_verified` claims when the client is authorized to receive them, typically via the `email` scope and UserInfo/ID Token per profile.

- `email` is the email address the OP associates with the End-User at claim issuance time.
- `email_verified` is a boolean indicating the OP performed verification steps for control of the email address under its own process.
- `email_verified=true` is not a durable identifier, does not prove ownership of the application account, and does not guarantee the mailbox will not be reassigned later.
- `email_verified=false` or an absent claim must never be interpreted as a verified email.
- Claim meaning and freshness depend on the OP, account management practices, and verification timing.

Example claims:

```json
{
  "iss": "https://id.example.test",
  "sub": "00u81exampleSubject",
  "email": "an.nguyen@corp.example",
  "email_verified": true,
  "aud": "client-portal",
  "exp": 1796386800
}
```

Applications may use a verified email to send notifications or display contact info. Never use that claim as sole evidence to:

- Merge two local accounts.
- Transfer an account from one `sub` to another `sub`.
- Recover data or administrative privileges.
- Re-grant enterprise roles.
- Bypass authenticating the existing account when linking identities.

## 5. Never auto-link accounts solely on matching email

A dangerous implementation pattern:

```text
onOidcLogin(idToken):
    claims = decode(idToken)  // missing full verification
    account = findAccountByEmail(claims.email)
    if account exists:
        attachIdentity(account, claims.iss, claims.sub)
        login(account)
```

This pattern both skips token verification and treats email as the identity key. Even after full ID token validation and `email_verified=true`, auto-linking by email alone can still fail when an email has been reassigned.

Safer rules:

1. Verify the ID token per OIDC.
2. Look up the federated identity by exact `(iss, sub)`.
3. If already linked, sign into the corresponding local account per policy.
4. If not yet linked, never automatically attach it to another local account solely due to matching email.
5. If linking is needed, require the user to prove access to the existing account via an authenticated session or sufficiently strong recovery mechanism.
6. Verify the new identity within the same flow with explicit confirmation.
7. Check conflicts, tenant, organizational policy, and audit before saving the link.

## 6. Secure identity linking workflow

Linking a new OIDC identity to a local account is a sensitive security action. Require proof of both the existing account and the new identity.

### Recommended workflow

1. The user signs into their current local account with a valid session.
2. For high-risk actions, require reauthentication or step-up via a previously registered factor.
3. The user selects "Link login identity" and clearly sees the issuer/provider being added.
4. The application initiates an OIDC Authorization Code Flow with appropriate `state`, PKCE, and `nonce`.
5. The callback is bound to the signed-in session; reject callbacks without a transaction.
6. Fully verify the ID token and extract `(iss, sub)`.
7. Check that this identity is not linked to another local account.
8. If the email matches the local account's email, treat it as informational only; still require proof of the existing account link.
9. Display a clear confirmation of the provider/identity to be linked and its consequences for signing in.
10. Persist the link inside a transaction, auditing actor, timestamp, issuer, subject, and outcome.
11. Notify via existing contact channels of the account, if permitted by policy.

```mermaid
sequenceDiagram
    actor U as User
    participant App as Application
    participant AS as OIDC Provider
    U->>App: Sign into existing local account
    App->>U: Require reauthentication/step-up if needed
    U->>App: Select link new provider
    App->>App: Create state, PKCE, nonce bound to session
    App-->>U: Redirect to OIDC Provider
    U->>AS: Authenticate provider account
    AS-->>U: Callback authorization response
    U->>App: Submit callback
    App->>App: Verify transaction and ID token
    App->>App: Extract (iss, sub), check conflicts
    App->>U: Confirm identity to link
    U->>App: Approve linking
    App->>App: Persist link + audit atomically
    App-->>U: Complete and notify
```

Never let the new OIDC callback select the target local account via an `account_id` in query parameters or request body. The target local account must come from the authenticated session and server-side transaction.

## 7. Recycled emails in enterprise systems

Corporate email is an acute risk case because the organization controls mailbox and employee lifecycles. When an employee leaves, related systems must coordinate:

- IdP/Directory disables the departing employee's identity per offboarding workflow.
- Applications receive appropriate deprovisioning events (e.g., SCIM) and disable the local account or enterprise permissions.
- Revoke sessions, refresh tokens/grants, and credentials of the former employee per policy.
- Keep audits/history bound to the old local account ID and subject; do not transfer data to the person reassigned the email.
- When a new employee receives the same email, create or link a new identity under `(iss, sub)` and a separate onboarding flow.
- Never automatically restore the former employee's permissions, groups, documents, or roles to the new mailbox owner.

Deprovisioning must be handled as an identity lifecycle event, not merely an email change. If the organization uses SCIM, verify user status and disable/delete semantics as agreed; never treat an email disappearing from the IdP as sole proof an account was revoked.

## 8. Designing safe email changes

When a user changes their email in the application:

1. Require a valid session; for sensitive accounts, require reauthentication/step-up.
2. Store the new address in pending state without promoting it to primary login/recovery address yet.
3. Send verification to the new address and complete only after the user proves control.
4. Notify the old address per policy to detect unauthorized changes, without sending sensitive data or takeover links to a mailbox the user may have lost control of.
5. Upon completion, update email and `verified_at` transactionally.
6. Evaluate revoking sessions, refresh tokens, or requiring reauthentication for other sessions.
7. Record an audit event and provide a recovery workflow if the user no longer accesses the old address.

Never change `sub` or local account ID when an email changes. An email change only updates a contact/login attribute per policy and does not create a new identity.

If email is synchronized from an IdP, define which data source has write authority. Never let an unexpected email claim overwrite a locally verified email used for recovery without an explicit sync policy.

## 9. Account recovery when a mailbox is reassigned

Password reset emails prove only that the current recipient controls the receiving mailbox. They do not prove that person created the account or has rights to the previous owner's data.

For accounts with sensitive data or privileges, recovery should rely on multiple appropriate proofs:

- Previously registered passkey or authenticator.
- Pre-issued and stored recovery codes.
- Trusted device/session bound to the account.
- Verification via a previously registered independent channel.
- Support workflow checking identity and supplemental evidence by risk level.
- For enterprise accounts, confirmation from an admin/IdP under audited offboarding/onboarding processes.

Never use a newly reassigned email as the sole way to bypass all recovery factors. For consumer accounts, recovery must balance accessibility against takeover risk; for organizational accounts, reassigning a mailbox must never automatically grant access to old data.

### Distinguishing forms of proof

| Proof | What it can prove | What it does not prove by itself |
|---|---|---|
| Receiving current email | Current recipient can read the mailbox | Same individual who created the account. |
| `email_verified=true` | OP verified email control per process at verification time | Email was never reassigned or control never changed. |
| Registered passkey/authenticator | User can prove possession of authenticator bound to account | Every action is legitimate; still requires policy and risk checks. |
| Linked OIDC `(iss, sub)` | Issuer identifies the same previously linked subject | Someone with a matching email is the same subject. |
| Organizational admin approval | Organizational workflow approved action under authority | Exemption from audit, tenant, or data scope checks. |

## 10. Email normalization and comparison rules

Email normalization must be designed carefully. Never apply one provider's rules to every domain.

- Email domains are case-insensitive per DNS; store in an appropriate normalized form.
- Local-part case sensitivity varies by protocol and provider behavior; never strip dots or `+tag` suffixes across all domains arbitrarily.
- Gmail-style dot/plus normalization is provider-specific; do not apply it to corporate domains or other providers.
- Never merge `user+tag@example.com` with `user@example.com` without a domain/provider verification policy.
- Store the original email for display/contact and a canonical value under a dedicated policy if needed for lookup/uniqueness constraints.
- Never use normalization to collapse two addresses belonging to potentially different mailboxes into one identity.
- When email changes, record history and verification timestamps; do not overwrite old trails needed for auditing/recovery.

A uniqueness constraint on email can help login UX, but should not serve as an identity linking mechanism. If two local accounts share an email from historical data or migration, resolve the conflict via a controlled workflow rather than auto-merging.

## 11. Shared accounts, aliases, and group mailboxes

One email may be accessed by multiple people—for example `support@company.example`, `finance@company.example`, or a mailing list. If a group address is used as an individual login identity, the application cannot know who performed an action.

For operations requiring individual accountability:

- Require personal identities from the IdP; never use a group mailbox as `sub`.
- Record individual actors and distinct clients/workloads in audits.
- If group notifications are needed, use the group email as a contact/distribution address, not a credential identity.
- Avoid recovery or MFA via mailboxes accessed by multiple people.
- For service accounts, use dedicated workload identities/credentials and clear governance lifecycles.

## 12. Never transfer account privileges when issuer or subject changes

Several situations cause federated identities to change:

- An organization migrates from an old IdP to a new IdP.
- A user is deleted and recreated at the IdP.
- The OP changes subject type or sector identifier, altering pairwise subjects.
- An application changes client registration or issuer.
- A user changes email while subject stays unchanged.

Never infer that a new identity is the old person from email alone. A migration workflow should include:

1. Authenticate the existing local account via a previously linked identity or sufficiently strong recovery.
2. Authenticate the new identity at the new issuer.
3. Explicitly confirm the transfer/link.
4. Verify the new identity is not linked to another local account.
5. Audit old/new mappings, issuer, subject, and actor.
6. Revoke the old identity or retain it in migration state per policy.
7. Verify tenant, roles, consent, and sessions post-migration.

With pairwise subjects, if an application needs to recognize the same user across multiple clients, design with the OP and privacy requirements; never try to reconstruct a global identifier by hashing email.

## 13. Account pre-hijacking and mis-linking risks

Account pre-hijacking can occur when an attacker pre-creates an account using the victim's email or attaches an identity they control, then waits for the victim to verify email or sign in. If the application auto-merges identities or fails to require confirmation when linking, the attacker can retain an access method after the victim completes onboarding.

Example:

1. Attacker creates a local account with the victim's email using a weak method.
2. Attacker links their OIDC identity to that local account.
3. Victim later signs in using a verified email or enterprise IdP.
4. Application auto-merges on email and preserves the attacker-controlled identity.

Mitigations:

- Never allow unverified-email accounts to access sensitive features or link identities.
- Never auto-link federated identities on matching email.
- Require authenticating the existing account before adding a new sign-in method.
- Notify when a new identity is linked and allow revocation through a trusted channel.
- Inspect attached identities on a local account prior to migration or account merging.
- Maintain audited workflows for duplicate accounts and account recovery.

## 14. Protecting sessions and tokens on email/identity changes

Email changes, identity linking, unlinking, or recovery are operations that can alter login paths. Afterward:

- Consider rotating the current session's session ID.
- Revoke or require reauthentication for other sessions based on risk level.
- Evaluate refresh tokens/grants and token families; revoke if compromise is detected.
- Notify both existing and new contact channels per policy.
- Never send tokens or recovery secrets in notification emails.
- Store audit events with actor, old/new identity, timestamp, and outcome; never log raw tokens.
- Maintain rollback/incident response mechanisms if an identity is mis-linked.

Do not assume every email change requires revoking all sessions; policy depends on risk. However, linking a new login identity or recovering an account after a mailbox changes hands typically warrants stronger controls than updating a newsletter address.

## 15. Example OIDC sign-in decision logic

```text
onOidcCallback(response, browserTransaction):
    tx = validateAndConsumeTransaction(response.state, browserTransaction)
    if tx is invalid:
        reject()

    idToken = validateIdToken(response.id_token, expectedIssuer=tx.issuer)
    if idToken is invalid:
        reject()

    federatedKey = (idToken.iss, idToken.sub)
    identity = findFederatedIdentity(federatedKey)

    if identity exists:
        account = loadLocalAccount(identity.localAccountId)
        if account.disabled:
            reject()
        createSessionFor(account)
        return success

    // Email is an informational attribute only, not an identity key.
    candidate = findPotentialAccountByContactEmail(idToken.email)
    if candidate exists:
        doNotAutoLink(candidate, federatedKey)
        requireExistingAccountProofAndExplicitLinking(candidate)
        return linkingFlow

    account = createNewLocalAccount(policyForNewUser(idToken))
    attachFederatedIdentity(account, federatedKey)
    createSessionFor(account)
    return success
```

Pseudocode illustrates the decision rule. Production applications must handle tenants, account status, email verification policy, duplicate identities, consent, and auditing. Do not create a new account if provider/tenant policy requires prior invitation or provisioning.

## 16. Implementation checklist

- [ ] Use a local account ID independent of email.
- [ ] Use the verified `(iss, sub)` pair as the federated identity key.
- [ ] Fully validate ID tokens before using any claims.
- [ ] Never use `sub` alone when multiple issuers exist.
- [ ] Never use `email` or `email_verified` as sole proof to merge/link accounts.
- [ ] Never overwrite local email from IdP claims without an explicit sync policy.
- [ ] Identity linking requires an existing account session and verifying the new identity.
- [ ] Enforce conflict checks if `(iss, sub)` is already attached to another local account.
- [ ] Email changes verify the new address and audit; retain history per policy.
- [ ] Recovery never relies solely on a mailbox that might be reassigned.
- [ ] Offboarding/deprovisioning disables old accounts, sessions, refresh tokens, and related permissions.
- [ ] Never transfer former employees' data/roles to new recipients of recycled emails.
- [ ] Maintain migration workflows when issuer/subject changes; never auto-match by email.
- [ ] Handle aliases, shared mailboxes, and normalization per specific domain/provider.
- [ ] Notify and audit on successful identity link/unlink or recovery.
- [ ] Test account takeover, account pre-hijacking, mailbox reuse, and duplicate emails.

## 17. Testing matrix

| Scenario | Expected result |
|---|---|
| Same `(iss, sub)` signs in later, valid ID token | Finds the exact federated identity and linked local account. |
| Two issuers issue the same `sub` string | Not merged because `iss` differs. |
| Matching email but different `sub` | Not auto-merged or assigned privileges. |
| `email_verified=true` but email was reassigned by org | Not treated as proof the new person owns the old local account. |
| `email_verified` missing or false | Not treated as verified address; apply appropriate verification policy. |
| ID token fails signature/issuer/audience/nonce | Reject callback; do not create/link account. |
| New identity already linked to another local account | Reject linking; require controlled recovery/migration workflow. |
| User links a new IdP while signed into existing account | Require authentication/step-up and explicit confirmation; record audit. |
| Corporate email reassigned to new employee | Create new identity under `(iss, sub)`; do not inherit former employee's data/roles. |
| Former employee is deprovisioned | Disable old account and revoke sessions/tokens per policy. |
| User changes email | Update contact email after verification; local account ID and OIDC subject remain unchanged. |
| Group mailbox used as email | Do not treat mailbox as personal identity; apply appropriate account type policy. |
| Email alias with `+` or dots | Do not auto-normalize using rules of a different provider. |
| Recovery using newly reassigned email | Require additional independent proof for sensitive accounts. |
| IdP migration changes issuer or subject | Link only after verified migration workflow and audit. |
| Two concurrent requests link the same identity | Transaction/unique constraint guarantees one valid link; no silent overwrite. |

## 18. Summary

Email is a contact attribute that can change or be reused; current ability to read a mailbox does not prove the recipient is the individual who originally created the account. In OIDC, use `(iss, sub)` from a verified ID token to identify federated identities; keep local account IDs independent of email. `email_verified=true` only reflects the OP's email control verification process at verification time, does not guarantee long-term control, and is insufficient to auto-merge accounts. Never auto-link a new identity solely because emails match. Require users to authenticate the existing account, authenticate the new identity, check conflicts, and confirm explicitly. When email changes or employees depart, handle lifecycle, deprovisioning, session/token revocation, and auditing; never transfer a former owner's data or privileges to someone reassigned the email. Recovery for sensitive accounts requires proof independent of a mailbox that may have changed hands.

## Reference standards

- OpenID Connect Core 1.0 — Claims, `sub`, `email`, `email_verified`, and ID Token Validation.
- RFC 7519 — *JSON Web Token (JWT)*, basic claim semantics; ID token validation remains governed by OpenID Connect Core.
- RFC 7643 — *System for Cross-domain Identity Management: Core Schema* (SCIM user lifecycle attributes).
- RFC 7644 — *System for Cross-domain Identity Management: Protocol* (provisioning/deprovisioning operations).
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*.
- OWASP Cheat Sheet Series — Authentication, Forgot Password, Account Recovery, and Session Management.
- NIST SP 800-63B — Digital Identity Guidelines: Authentication and Authenticator Management.
