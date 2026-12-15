# User identity

**User identity** is the representation of a human user within a system domain, enabling the system to distinguish that person from other subjects and associate relevant profile information, authentication evidence, history, and permissions. User identity underpins login via passwords, MFA, passkeys, and certificates, identity federation with external providers, session maintenance, and access recovery.

A system can know "which user is being referenced" without knowing whether that person has **proven control of the identity**. Conversely, a successful login only confirms evidence under a specific authentication mechanism; it does not automatically prove legal name, organizational role, or permission to access every resource.

After this lesson, learners can describe the components of user identity, select stable identifiers, distinguish identity proofing from authentication, evaluate the trustworthiness of identity attributes, and securely design mappings from authenticated identities to internal users.

## 1. Where does user identity sit in a system?

For example, an employee uses a corporate email to log into a learning system. At least four layers of information (alongside session and authorization) must be distinguished:

| Concept | Question answered | Example |
| --- | --- | --- |
| **Real-world person** | Which human is interacting? | An employee named Mai. |
| **User identity** | How does the system represent and distinguish that subject? | `user_identity_id=usr-8c5`, linked to `(issuer, subject)`. |
| **Account** | Through which record does the service manage the user's access state and data? | An active learning account in tenant `org-7`. |
| **Authenticator / credential** | What evidence does the user present to prove control? | Password, passkey, TOTP, key on device. |
| **Principal / session** | After authentication, on whose behalf does the server handle requests? | Session bound to the resolved account and tenant. |
| **Authorization** | What can this principal do on a specific resource? | Allowed to view only assigned courses. |

One person may have multiple user identities across different systems or organizations. One user identity may link multiple login methods; similarly, a single account may need to manage multiple identity links per application policy. These relationships **are not necessarily one-to-one**.

In product code, the term *user* sometimes means "user record" and sometimes means "authenticated user." When designing APIs and data models, name things explicitly: `user_identity_id`, `account_id`, `authenticator_id`, and `principal`; avoid using a single generic `user` variable across every step.

## 2. Components of a user identity

A digital identity typically consists of one or more **identifiers**, a set of **attributes/claims**, and **links** to identity sources. Crucially, each piece of information requires an appropriate **issuing source, timestamp, and verification state**.

### 2.1. Identifier: distinguishing the subject

An identifier is a value recognizing a subject within a **defined scope**.

- **Internal identifier:** `user_identity_id` or an application-generated user ID. Should be stable, unpredictable where beneficial for security, free of emails/phone numbers, and never reused for another subject.
- **Identity Provider (IdP) identifier:** in OpenID Connect (OIDC), typically the `(iss, sub)` pair: `iss` identifies the issuer and `sub` identifies the subject within that issuer's domain.
- **Login name:** username or email to help users remember and enter their login; may change, collide across domains, or be reassigned.
- **Business identifier:** employee ID, student ID, or customer ID governed by its own issuance rules; clarify its stability and scope before using it to anchor identity.

If one person holds two identities at two IdPs, you cannot conclude the two records represent the same person merely because they share a display name or email. Some IdPs also issue different `sub` values for the same person across different client applications.

### 2.2. Attributes and claims: describing the subject

An **attribute** is a property such as display name, contact email, phone number, department, or job title. A **claim** is an assertion about a subject made by a source; in OIDC tokens, `sub`, `email`, and `email_verified` are examples.

| Attribute / claim | What can it be used for? | What should NOT be inferred? |
| --- | --- | --- |
| `sub` with verified `iss` | Map the IdP subject to a stored identity link. | Does not inherently prove real-world legal identity. |
| `email` | Display, contact, login hint. | Does not automatically determine ownership of another account. |
| `email_verified=true` | Know the IdP asserts the email was verified under its process. | Does not guarantee the email still belongs to the same person, or that email can merge accounts. |
| `name`, `picture` | UI presentation and user experience. | Neither authentication evidence nor a source of permissions. |
| `groups`, `department` | Hint or input to policy when the source is sufficiently trusted. | Not automatically valid across every tenant or at all times. |
| `auth_time`, `amr`, `acr` (if present) | Assess certain properties/timing of the authentication event per agreement with the IdP. | Does not imply real-world identity proofing or sufficient authority for sensitive actions. |

A conceptual representation:

```json
{
  "tenant_id": "org-7",
  "user_identity_id": "usr-8c5",
  "state": "active",
  "external_subjects": [
    {
      "issuer": "https://identity.example.org/org-7",
      "subject": "00u-b23"
    }
  ],
  "attributes": {
    "display_name": {
      "value": "Trần Mai",
      "source": "hr-directory",
      "last_confirmed_at": "2026-10-01T08:00:00Z"
    },
    "email": {
      "value": "mai@example.org",
      "source": "enterprise-idp",
      "verified_at": "2026-10-01T08:00:00Z"
    }
  }
}
```

This is an illustrative structure, not a mandatory schema. The main point is that an identity has its **own identifier** and attributes carry **provenance**. Never place passwords, private keys, OTP codes, or full ID tokens into a profile as ordinary display fields.

### 2.3. Trustworthiness, provenance, and freshness

When using a claim to make a decision, ask:

1. **Who issued it?** Is it an IdP or system of record accepted by the organization for this type of information?
2. **Was the message verified?** Are the token, signature, and transport channel valid and intended for this service?
3. **What does it actually state?** `email_verified` is a specific assertion, not a certificate of data access permission.
4. **Is it still valid?** Job title, group membership, or phone number may change after a token is issued.
5. **What is its scope?** A claim from tenant A does not automatically grant permissions in tenant B.

**No identity attribute is trustworthy simply because it appears in JSON.** A client can submit any name, email, or role. Applications should use sensitive claims only when they come from a verified source, within the right scope, and at the required trust level.

## 3. How does identity proofing differ from authentication?

Three frequently confused activities:

| Activity | Goal | Practical question |
| --- | --- | --- |
| **Identity proofing** | Collect and verify evidence to link a digital identity to a real-world person or entity per business requirements. | "Is the registrant truly the employee eligible for this access?" |
| **Authentication** | Verify that the logging-in user proves control of an authenticator bound to the declared identity. | "Do they hold the passkey or know the required secret?" |
| **Authorization** | Determine whether the principal may perform an action on a specific resource. | "Can the user who just logged in edit records in another department?" |

For instance, a forum may let users create an identity with an alias, contact email, and passkey without checking government ID. A professional licensing system may need to inspect physical records first, then bind the verified person to an internal identifier. Both systems can use strong MFA, yet their real-world identity proofing levels still differ.

Assurance requirements can be analyzed along three dimensions: **identity proofing assurance**, **authentication assurance**, and **assurance of information transfer across parties** (identity federation). These dimensions are related but do not substitute for one another. A phishing-resistant passkey protects authentication, yet does not by itself verify legal name or employee status.

## 4. From login to internal user identity

In an IdP-backed architecture, the application must verify evidence first, then map the trusted subject to an internal user identity. Reference flow:

```mermaid
flowchart TD
    U["User requests login"] --> A["Authenticator / IdP"]
    A --> B{"Evidence verified for source and purpose?"}
    B -- "No" --> D["Deny or require re-authentication"]
    B -- "Yes" --> C["Extract verified subject"]
    C --> E{"Valid identity link exists in tenant?"}
    E -- "No" --> O["Register or link with appropriate verification"]
    E -- "Yes" --> F["Load internal user identity and account"]
    F --> G{"State and policy permit?"}
    G -- "No" --> D
    G -- "Yes" --> H["Establish scoped principal / session"]
    H --> I["Check permissions on every operation"]
```

Notable trust boundaries:

- **User → authentication service:** Email, user ID, and codes supplied by the client are inputs only. Passwords, passkeys, MFA, or certificates must be verified by the corresponding mechanism with anti-replay, anti-phishing, and anti-abuse controls.
- **IdP → relying party (application):** With OIDC, the application must verify the ID token according to the protocol and flow in use: signature, trusted issuer keys, `iss`, `aud`, expiration, and `nonce` when required. Other protocol checks such as `state`, PKCE, and redirect verification also belong to proper flow implementation.
- **External subject → user identity:** Look up only legitimately established links, such as `(tenant_id, issuer, subject)`. Do not auto-merge identities based on matching email.
- **User identity → account / principal:** Even after successful authentication, check locked accounts, tenant restrictions, user state, and current policy.
- **Principal → resource:** Every request requires server-side authorization checks; a valid identifier does not replace authorization.

Illustrative pseudocode:

```text
authenticateViaIdp(tenantId, idToken, requestContext):
    claims = verifyOidcResponse(idToken, requestContext)
    # verifyOidcResponse performs all required protocol checks.

    binding = findBinding(tenantId, claims.iss, claims.sub)
    if binding is absent:
        return requireVerifiedRegistrationOrLinking()

    identity = loadUserIdentity(tenantId, binding.userIdentityId)
    account = resolvePermittedAccount(tenantId, identity)

    if identity.state != "active" or account is absent:
        return deny()

    return establishScopedPrincipal(tenantId, identity.id, account.id)
```

In systems directly managing passwords or passkeys, verification happens internally; the application must still bind the credential to a registered identifier, verify user/account state, and establish a principal for the right trust domain. **An ID token used for login must not be treated by default as a valid access token for any API.**

## 5. Designing and storing stable identifiers

A conceptual data model separating user identity from IdP bindings (PostgreSQL):

```sql
CREATE TABLE user_identities (
    tenant_id         UUID NOT NULL,
    user_identity_id  UUID NOT NULL,
    state             TEXT NOT NULL
                      CHECK (state IN ('pending', 'active', 'suspended', 'closed')),
    created_at        TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, user_identity_id)
);

CREATE TABLE external_identity_bindings (
    tenant_id         UUID NOT NULL,
    issuer            TEXT NOT NULL,
    subject           TEXT NOT NULL,
    user_identity_id  UUID NOT NULL,
    linked_at         TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, issuer, subject),
    FOREIGN KEY (tenant_id, user_identity_id)
        REFERENCES user_identities (tenant_id, user_identity_id)
);
```

In this design:

- `user_identity_id` is a service-owned identifier; changing an email or login method does not alter this key.
- The `(tenant_id, issuer, subject)` key ensures an IdP subject maps to only one user identity within the same tenant; one user identity can have multiple external links.
- Contact info, verification evidence, credentials, attribute change history, and permissions are managed in separate components/tables with appropriate retention policies.
- Accounts and access permissions can be modeled separately from user identity. Never grant permissions solely because an identity record exists.
- If the application uses globally unique identifiers instead of tenant-scoped ones, it must still verify tenant and access permissions on every resource.

Avoid using email, username, or employee ID as a foreign key for business data if those values can change, collide, or be reassigned. When placing unique constraints on login names, define matching rules, tenant scope, Unicode/case handling, and conflict resolution at the database layer. Arbitrary email normalization can merge two addresses that a mail provider treats as distinct.

## 6. Lifecycle of a user identity

An identity must be managed from creation until invalidation. The states below are examples; actual workflows vary by product.

| Stage | What must be managed | Typical risks |
| --- | --- | --- |
| **Registration/provisioning** | Create identifier, determine tenant, control who gets an identity. | Bulk sign-ups, duplicate identities, wrong tenant assignment. |
| **Identity proofing (if needed)** | Verify evidence about real person or organizational status, record source and timestamp. | Trusting forged documents or treating email verification as sufficient for sensitive workflows. |
| **Authenticator binding** | Register password, MFA, passkey, or certificate; protect add/remove actions. | Attacker binds their own authenticator to someone else's identity. |
| **Active login** | Check evidence, login risk, identity/account status, and sessions. | Phishing, password guessing, replay, privilege bypass via wrong token type. |
| **Attribute updates** | Change name, email, phone, groups; record change source and re-verify when needed. | Reassigned address; stale permissions persisting after department transfer. |
| **IdP linking/unlinking** | Confirm control of old and new identities per risk; audit events. | Account takeover from auto-linking matching emails. |
| **Recovery** | Evaluate evidence, restore control, notify on change, and manage old sessions. | Hijacking email/SIM or abusing support flows to seize an account. |
| **Suspension/closure** | Block login, handle issued sessions and tokens, remove permissions, and retain/delete data per policy. | Departed user keeps using old sessions; permissions not revoked in time. |

**Changing an attribute does not mean changing the subject.** If a user legitimately changes their email address, data and logs can continue referencing the same `user_identity_id`. Conversely, when an email address is reassigned to someone else, do not transfer history or permissions from the old identity to the new one.

**Access recovery is also an identity-binding decision.** When a passkey or MFA device is lost, the system must evaluate recovery requests commensurately with risk. Receiving an SMS or email should not be treated as absolute proof of the original identity owner. Sensitive changes may require re-authentication, out-of-band notifications, and session revocation per policy.

## 7. Risks in user identity management

| Design flaw | What can happen | Countermeasure |
| --- | --- | --- |
| Auto-merging two identities on matching email | A new mailbox owner or a weak IdP can take over the old user's data. | Link by verified subject; require proof of control of target identity. |
| Storing only `sub`, dropping `iss` | Subject collisions across providers or incorrect mapping. | Key links by issuer and subject, adding tenant per data model. |
| Treating `email_verified` as legal identity proofing | Wrongly accepting personal or organizational status. | Define identity proofing requirements separately; understand claim provenance and assurance. |
| Trusting client-sent `user_id`/`role` or unverified decoded JWT | Principal impersonation, privilege escalation, or IDOR. | Verify evidence per protocol, construct principal server-side, check resource authorization. |
| Accepting tokens from wrong issuer or audience | A token issued for another service is used for unauthorized login. | Restrict trusted IdPs, verify `iss`, `aud`, and usage context. |
| Failing to update identity/account when user leaves | Existing sessions continue accessing resources. | Manage deactivation, session lifetimes, and appropriate revocation mechanisms. |
| Leaving linking or recovery flows unprotected | Attacker attaches their credential/IdP to a valid identity. | Re-authenticate when needed, prevent request forgery, control lifecycle, log and notify. |
| Placing emails, claims, tokens, or secrets in URLs/public logs | Exposure of personal data and authentication secrets. | Minimize data, mask sensitive info, never log tokens/secrets. |
| Using tenant A's identity to access tenant B's resources | Cross-organization data leak. | Bind tenant to principal, scope queries and check permissions server-side. |

Defenses against phishing, replay, credential stuffing, and automated login abuse must be implemented at the corresponding authentication layer. Proper identity management ensures the system knows *which evidence belongs to which subject* and *where that subject's permissions apply*.

## 8. Privacy and governance of identity attributes

User identities typically contain personal data. Security and privacy goals must be considered together:

1. **Minimal collection:** store only attributes needed for business operations. If an app only needs a user ID and a contact method, do not request ID documents or sensitive info without justification.
2. **Purpose separation:** a notification email may differ from a login name; a display claim must not automatically grant permissions.
3. **Restrict read/write access:** do not let every service or support agent access the entire identity profile. Authorize view, edit, link, and export operations alike.
4. **Track provenance and change history:** know where attributes came from, who modified them, when they were verified, and how to handle sources that are no longer trusted.
5. **Manage retention periods:** define deletion/anonymization upon account closure while keeping minimal logs for security needs and applicable obligations.
6. **Avoid cross-context user correlation:** use appropriately scoped identifiers; do not arbitrarily join data across services merely because emails or IdPs match.

A stable subject enables consistent data referencing, yet that very stability can create cross-service tracking risks. When designing federation, consider application-specific identifiers (*pairwise subjects*) if the provider supports them and privacy needs call for them.

## 9. Practical scenario: reassigned email

**Context:** Ha has identity `U1` on a training platform in tenant `T1`. Ha previously linked the company IdP with `iss=I1`, `sub=S1`, and email `ha@company.example`. After Ha leaves the company, that email is reassigned to a new employee, Nam; the IdP assigns Nam a new subject `S2`. The system automatically links identities whenever the email in a token matches a stored email.

**Analysis:**

1. Nam's token may be valid, yet it proves a **different** subject: `(I1, S2)`. `email_verified=true` does not turn Nam into Ha.
2. If the app looks up `U1` by email and attaches `S2` to it, Nam can take over Ha's profile, learning progress, and previous access rights.
3. The app must verify the token per protocol and look up links via `(tenant_id, issuer, subject)`. When no link exists, require a new identity creation or a strongly verified linking flow—never look up `U1` by matching email.
4. Offboarding must suspend permissions and handle Ha's active sessions. The email can be changed or reassigned while Ha's records continue referencing `U1` per retention policy.

**Extension:** Nam is also invited into tenant `T2`. Even though Nam uses the same IdP and subject, Nam's permissions in `T1` do not automatically apply in `T2`. Include tenant in identity or membership resolution and enforce authorization separately per tenant.

## 10. Checklist for user identity design

- [ ] Clearly define user identity, account, authenticator, principal, and the scope of each identifier.
- [ ] Maintain a stable internal identifier rather than relying on mutable or reassignable emails/phone numbers.
- [ ] Store or trace provenance and verification level for claims used in security decisions.
- [ ] Distinguish identity proofing, authentication, and authorization based on business risk.
- [ ] Verify login evidence/ID token before extracting subject; trust only properly configured issuers and audiences.
- [ ] Link new IdPs/credentials via proof-of-control workflows; never auto-merge on email.
- [ ] Always check tenant, identity/account state, and permissions on specific resources.
- [ ] Implement workflows for attribute updates, suspension, recovery, session revocation, and user offboarding.
- [ ] Enforce privacy controls, log data minimization, retention limits, and change auditability.
- [ ] Test cases for reassigned email, same `sub` across different issuers, same identity across multiple tenants, and concurrent linking.

## 11. Self-check questions

**1. If someone logs in with a passkey, are they considered legally identity-proofed?**  
No. A passkey proves control of an authenticator bound to an account/identity per relying party configuration; verifying legal identity is a separate workflow when required by the business.

**2. Why is `email_verified=true` insufficient to merge two user identities?**  
The claim reflects an email verification assertion from the issuer; emails can still change owners, and ownership of the target account has not been proven.

**3. In OIDC, what should be used to identify an external subject?**  
The `(iss, sub)` pair from a verified message, combined with tenant scope if required by system policy.

**4. When a user changes their email, should `user_identity_id` change?**  
Usually no. Email is a mutable attribute; the internal key stays stable to reference the right subject.

**5. Does "successful authentication" mean "permitted to edit all courses in the tenant"?**  
No. The application must resolve the right principal, account, and tenant, and then check authorization for every resource and action.

**Key takeaway:** User identity is how a system represents and distinguishes users within a trust domain. Stable identifiers, provenance-tracked claims, verified IdP links, and well-managed lifecycles enable passwords, MFA, passkeys, tokens, sessions, and account recovery to protect the right user in the right context.
