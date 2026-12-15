# Subject mapping — Mapping federated principals to internal accounts

An employee logs into a SaaS application using corporate SSO. The Identity Provider (IdP) returns a subject identifier; the application must determine which internal account this login corresponds to, which tenant it belongs to, and what permissions are granted. If mapped incorrectly, the employee could enter the wrong account, view another organization's data, or receive unintended administrative privileges. If email is used as the identifier key, an address change or mailbox reassignment can lead to account takeover.

**Subject mapping** is the process of translating a verified identity from a federated system into a stable internal principal/account. It bridges external authentication results with the application's user, tenant, role, and data models.

This lesson belongs to the **Federation** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** course. Its contents connect subject mapping to credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity linking, and account recovery. Learners will learn how to model trust boundaries, validate claims, prevent spoofing/replay, and design secure identity mapping.

## 1. Learning outcomes

After this lesson, learners will be able to:

- Distinguish external subject, internal user ID, tenant membership, account linking, and provisioning.
- Explain why OIDC typically uses the `iss + sub` pair as the external identity key and why email is not a stable key.
- Recognize public subjects, pairwise subjects, and SAML `NameID` formats.
- Design mapping tables with unique constraints, history, status, and tenant scoping.
- Verify tokens/assertions before mapping; never treat unverified claims as identifiers or permissions.
- Handle conflicts, email changes, name changes, tenant moves, deprovisioning, and subject reassignment.
- Separate subject mapping from account linking, authorization, and profile synchronization.
- Write test criteria for collisions, account takeover, issuer mix-up, tenant isolation, and identity lifecycle changes.

## 2. Identifiers in a federated system

A federated system typically has at least three layers of identifiers:

1. **External subject:** principal identifier issued by the IdP within the issuer/protocol scope.
2. **Internal principal:** stable identifier managed by the application itself, such as `user_id`.
3. **Membership/authorization context:** the relationship between the principal and tenants, organizations, roles, and resources.

Example:

```text
OIDC identity
    issuer  = https://id.example-corp.test/
    subject = 00u8x9...
            │ subject mapping
            ▼
Internal principal
    user_id = usr_7f31...
            │ membership mapping
            ├── tenant_id = tenant_acme, role = employee
            └── tenant_id = tenant_research, role = viewer
```

The external subject should not be used directly as the primary key across all business data. The application needs a stable internal ID to link orders, profiles, audit logs, and local credentials. When a user switches IdPs or adds login methods, the application can update the mapping table without rewriting every foreign key in its data.

### 2.1. A subject is not a username

Usernames, emails, display names, and phone numbers are typically used for lookup or user communication. They can change, be reassigned, collide, or vary in uniqueness scope. A subject is a protocol identifier issued by the IdP under specific rules; the application must store it alongside its issuer and trust scope.

### 2.2. Distinguishing identity from attributes and permissions

| Component | Example | How to use |
| --- | --- | --- |
| Subject identifier | OIDC `iss + sub`; SAML persistent `NameID` within agreed scope | Look up the verified external identity record |
| Profile attributes | `email`, `name`, `locale`, `phone_number` | Display/update profile per policy |
| Organization attributes | `groups`, `department`, `employee_number` | Input to membership/permission policies if verified and authorized |
| Internal principal ID | Application-generated `user_id` | Stable key for internal data and auditing |
| Authorization | Roles, scopes, resource permissions | Decided independently on the server; never inferred solely because the subject mapped |

A valid identity does not automatically hold access to every resource. Subject mapping answers **"which internal principal is this?"**; authorization answers **"what is this principal allowed to do?"**.

## 3. OIDC subject: issuer and sub

In OpenID Connect (OIDC), an ID token contains the claims:

- `iss` — issuer, identifying the issuing authority.
- `sub` — subject, identifying the user within the issuer's scope.

The **`(iss, sub)`** pair is the standard principal identification key for relying parties once the ID token has been verified. `sub` must be stable, unique within the issuer per OIDC guarantees, and never reassigned to another person. Applications must match `iss` exactly against trusted configuration; never ignore `iss` and search solely by `sub`.

Illustrative ID token payload example:

```json
{
  "iss": "https://login.example.test/",
  "sub": "248289761001",
  "aud": "saas-web-client",
  "exp": 1900003600,
  "iat": 1900000000,
  "nonce": "n-0S6_WzA2Mj"
}
```

This is an example payload only, not a usable token. Consume claims only after verifying signature, issuer, audience, expiration, nonce, and relevant OIDC conditions. A successful JSON decode is not identity verification.

### 3.1. Public subject

With a public subject, the IdP issues the same `sub` for a user across applicable clients. This makes identifying the same principal across applications convenient, though it can increase cross-service activity correlation.

### 3.2. Pairwise subject

With a pairwise subject, the IdP generates different subjects for the same user across different clients/sectors to limit relying parties from correlating user activity. One person may have:

```text
issuer + sub_for_app_A  -> same person
issuer + sub_for_app_B  -> same person
```

However, application A cannot deduce on its own that two subject values belong to the same person merely by comparing strings. Linking requires an IdP-supported mechanism and appropriate consent/proof, or an account linking workflow where the user proves control over both sides.

### 3.3. Sector identifier and client registration

Pairwise subjects may be generated based on a sector identifier defined in OIDC configuration. Changing a client ID, redirect URI, sector, or IdP configuration can alter the subject depending on provider implementation. When migrating applications/client registrations, inspect impacts on subject mapping and maintain a verified migration plan. Never merge a new subject with an old account solely based on matching email.

### 3.4. When is a provider connection ID also needed?

If the same issuer is configured across multiple distinct trust connections—such as two enterprise connections with independent tenant policies, client registrations, or administrative scopes—the data model may also require a `federation_connection_id` to identify the exact trust context. This field is an application-managed configuration boundary; it does not replace `iss + sub` and must never be used to validate an unverified issuer/token.

## 4. Subject in SAML

In SAML 2.0, principal identity is typically represented via `NameID` inside the assertion's Subject. `NameID` may carry `Format` and `NameQualifier`/`SPNameQualifier` depending on the profile and agreement between IdP and Service Provider (SP).

Common formats:

| NameID format | Typical meaning | Mapping notes |
| --- | --- | --- |
| `persistent` | Stable identifier specific to the IdP–SP relationship | Can serve as external subject if profile/agreement guarantees stability and no reassignment |
| `transient` | Temporary identifier for a single session/flow | Do not use as a long-term account ID |
| `emailAddress` | `NameID` formatted as an email address | Emails can change/be reassigned; do not assume a durable key |
| `unspecified` | Issuer does not specify a concrete format | Must rely on integration contract and IdP docs to determine semantics |

When mapping SAML, do not merely grab the `NameID` string. Verify the assertion:

- Signature per profile: assertion or response signed in the position required by the SP.
- Issuer matches the configured IdP.
- Audience restriction targets the SP.
- Recipient, Destination, and ACS endpoint match.
- `InResponseTo` matches a pending `AuthnRequest` in SP-initiated flows.
- Conditions, `NotBefore`, `NotOnOrAfter`, and clock skew.
- `SubjectConfirmationData` and confirmation method per profile.
- Assertion ID has not been processed previously to prevent replay.

`NameID` is meaningful only within the issuer context and federation agreement. If the IdP changes `NameID` format or values, controlled migration is required—never infer the same person from email.

## 5. Secure subject mapping workflow

A typical OIDC flow:

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant RP as Application / RP
    participant IdP as OpenID Provider
    participant DB as Identity store
    U->>B: Select SSO login
    B->>RP: Start login
    RP->>RP: Generate state, nonce, PKCE, and transaction
    RP-->>B: Redirect to IdP
    B->>IdP: Authorization request
    IdP->>U: Authenticate per policy
    IdP-->>B: Authorization code + state
    B->>RP: Callback
    RP->>IdP: Exchange code with PKCE
    IdP-->>RP: ID token
    RP->>RP: Verify token and federation context
    RP->>DB: Lookup external identity (iss, sub)
    DB-->>RP: Internal principal or unmapped
    RP->>RP: Check status, tenant, and policy
    RP-->>B: Create app session or require linking/provisioning
```

### Mandatory steps

1. **Select the right trust configuration:** determine IdP/connection, issuer, client ID, tenant context, and redirect URI from server configuration.
2. **Initiate transaction:** generate random `state`, `nonce`, and PKCE verifier per flow; store the transaction with TTL, intent, and browser/session binding.
3. **Verify result:** check code exchange, ID token signature, `iss`, `aud`, `azp` when applicable, `exp`, `iat`, `nonce`, and relevant claims.
4. **Extract external key:** use issuer/subject from the verified token; never read subject/email from query strings or forms.
5. **Look up mapping:** query external identity by exact key and trust context.
6. **Check status:** is the principal active? Is the mapping revoked/blocked? Is tenant membership valid? Is fresh authentication or step-up required?
7. **Handle unmapped identity:** follow JIT provisioning, onboarding, or account linking policies; never attach to an account solely due to matching email.
8. **Create session:** only after identity and policy permit; rotate session ID and record assurance/freshness accurately from the result.

If using SAML, replace the OIDC token step with full assertion/response verification before extracting `NameID` and attributes. Never use an unverified assertion to create accounts or update mappings.

## 6. Designing the mapping table

A minimal model separates internal users, external identities, and tenant memberships:

```sql
CREATE TABLE users (
    id              UUID PRIMARY KEY,
    status          VARCHAR(20) NOT NULL,
    created_at      TIMESTAMP NOT NULL
);

CREATE TABLE external_identities (
    id                    UUID PRIMARY KEY,
    user_id               UUID NOT NULL REFERENCES users(id),
    issuer                VARCHAR(1024) NOT NULL,
    subject               VARCHAR(1024) NOT NULL,
    federation_connection_id UUID,
    status                VARCHAR(20) NOT NULL,
    first_linked_at       TIMESTAMP NOT NULL,
    last_seen_at          TIMESTAMP,
    revoked_at            TIMESTAMP
);

CREATE UNIQUE INDEX uq_external_identity
ON external_identities(issuer, subject);

CREATE TABLE tenant_memberships (
    tenant_id       UUID NOT NULL,
    user_id         UUID NOT NULL REFERENCES users(id),
    status          VARCHAR(20) NOT NULL,
    role_source     VARCHAR(30) NOT NULL,
    PRIMARY KEY (tenant_id, user_id)
);
```

This is a structural example; if one issuer has independent namespaces/connections, the unique key must reflect the designed trust boundary, such as including connection ID when integration semantics require it. Never add `tenant` to the unique key arbitrarily: doing so could let the same external subject bind to multiple different principals without an explicit linking policy.

### Data principles

- `users.id` is application-generated and remains unchanged if the user changes emails or IdPs.
- External identity preserves exact verified issuer/subject values; do not normalize subjects by trimming, lowercasing, or arbitrary transformations.
- Issuers are compared per trusted metadata/config and protocol rules; never alter slashes, schemes, or hosts for "approximate matching."
- Database unique constraints prevent concurrent processes from creating duplicate mappings.
- Mapping status must support `active`, `revoked`/`blocked`, and audit history.
- Do not immediately purge mapping records upon unlink/deprovision if needed to block unauthorized re-linking or support investigations.
- Keep profile/attribute data separate from the identity key so it can be updated without changing the mapping.

## 7. Why not map by email?

Email is a profile attribute and potential communication channel, not a durable federation identifier. Emails can:

- Change when users change names or switch companies.
- Be revoked and reassigned to another person.
- Use aliases or multiple addresses for the same mailbox.
- Be supplied unverified by an IdP or with different semantics.
- Collide across two tenants/providers.
- Be omitted from tokens/assertions or hidden due to privacy policies.

Even the OIDC claim `email_verified: true` only states the IdP confirmed the email address under its own policy. It does not prove the email is a stable identifier in the application, nor does it prove the logging-in user has the right to claim an existing internal account.

**Account takeover example:** Employee Alice leaves the company, and the mailbox `alice@company.test` is reassigned to Bob. If the application automatically looks up users by email and attaches Bob's SSO login to Alice's account, Bob inherits Alice's old data and permissions. Subject mapping via verified issuer/subject, combined with HR/deprovisioning processes, prevents this misbinding.

Email can be used to hint to a user that an account might already exist, but linking must require proving control of both the existing account and the external identity in a protected flow.

## 8. Subject mapping, account linking, and provisioning

Three activities often go together yet must remain distinct:

| Activity | Question solved | Example |
| --- | --- | --- |
| **Subject mapping** | Which internal principal corresponds to this verified external subject? | `(iss, sub) → user_id` |
| **Account linking** | Did the user intentionally link another identity/credential to an existing account? | Logged in with password, adding corporate SSO |
| **Provisioning** | By which administrative source are accounts and memberships created/updated/disabled? | SCIM creates user, updates department, and disables upon offboarding |

### 8.1. Just-in-time provisioning

JIT provisioning creates a principal or membership the first time a user successfully logs in via SSO. Before creating, verify issuer/subject, connection, tenant, domain/organization conditions, HR status, and policies. Do not auto-create accounts from every valid assertion if the application admits only approved organization members.

### 8.2. SCIM provisioning

SCIM typically uses a Service Provider-assigned `id` and a client/IdP-managed `externalId` within the integration scope. `externalId` can help synchronize objects, but is not automatically an OIDC subject or global key. Document the namespace, owning source, and handling when `externalId` changes/collides.

Provisioning can update user/group/role status, while subject mapping resolves login identity. Never let a login automatically reactivate an account disabled by SCIM if the authoritative source still marks the user inactive.

### 8.3. Mapping claims to permissions

Claims like `groups`, `roles`, or `department` may be used to compute permissions only if:

- The claim originates from a trusted issuer/connection and verified token/assertion.
- Claim allowlists and governed mapping rules exist; never take arbitrary roles from user data.
- Mappings have explicit tenant scope and grant no permissions beyond what the IdP is authorized to manage.
- Group/permission changes have validity bounds, auditing, and revocation mechanisms.
- APIs still enforce server-side authorization for every resource.

Never map an `admin` string in an unsourced claim to system-wide administrative privileges.

## 9. Handling collisions, migrations, and identity changes

| Situation | Safe handling | What to avoid |
| --- | --- | --- |
| External subject already mapped to user A, user is logged into user B | Block linking; route to verified conflict resolution workflow | Automatically transferring mapping |
| Email changes, subject unchanged | Update profile per policy; keep mapping | Creating a new user because email differs |
| Subject changes due to IdP client/sector change | IdP-confirmed migration or two-sided authenticated account linking | Auto-merging by email/name |
| Two IdPs emit the same email | Keep two separate external identities until linking proof exists | Treating identical emails as the same person |
| User deprovisioned at IdP | Disable membership/sessions per policy; retain audit and mapping tombstone | Deleting mapping and letting someone else claim it |
| User rehired or subject reassigned | Verified reactivation workflow and anti-reassignment policy | Restoring old permissions solely from matching subject/email |
| Concurrent JIT requests create same mapping | Unique constraint and transaction; one consistent outcome | Checking existence only at application layer |
| Tenant changes IdP or connection | Planned transition, reconcile mappings and permissions | Altering issuer/connection in database without audit |

### 9.1. Collisions

A collision occurs when an external key is already bound to another principal or data from two sources conflicts. The system must fail closed: do not issue a session for the new principal, do not transfer the mapping, and do not merge data. Return a generic message to the user, emit a security event, and require support verification per procedure.

### 9.2. Migration

When switching IdPs or changing OIDC client registrations, plan carefully:

1. Identify old subjects and new subjects from a trustworthy IdP source.
2. Verify the user/organization is authorized to perform the migration.
3. Audit existing mappings, conflicts, and tenant memberships.
4. Create new links with auditing, retaining necessary history.
5. Test on a pilot group; monitor logins and permissions post-migration.
6. Revoke old login paths once transition completes and policy allows.

Never use email as the sole join key for bulk migrations without additional proof and exception handling.

## 10. Deprovisioning and mapping lifecycle

When an employee leaves, the authoritative source (IdP/HR/SCIM) may disable the user or remove membership. The application must distinguish:

- **Disable external identity:** stop accepting new logins from that external subject.
- **Disable internal principal:** lock the internal account per administrative decision.
- **Remove tenant membership:** revoke access in one organization while potentially still allowing access to another tenant.
- **Revoke sessions/tokens:** stop continued use of issued sessions and tokens.
- **Unlink identity:** remove a login association upon verified request; this does not mean deleting the user or business data.

Deprovisioning must take effect consistently across APIs and active sessions within SLA. A mapping row existing in the database does not mean it is still active; status and authoritative state must be checked.

Retain a tombstone/audit record for disabled external subjects to prevent a reassigned subject or an old request from accidentally recreating the account. Retention duration must align with data policies and privacy obligations.

## 11. Securing claims and IdP data

Even after verifying tokens/assertions, handle claims cautiously:

- Do not trust claims outside the defined schema/contract.
- Validate data types, lengths, and encoding; never inject claims directly into HTML or queries.
- Do not treat email, display name, or group name as unique unless guaranteed by the IdP.
- Do not automatically grant privileged roles from claims managed by multiple distinct IdPs.
- Fail closed on missing/inconsistent claims for sensitive decisions.
- Do not log full assertions/ID tokens or unnecessary personal information.
- Record source and update timestamp of attributes if needed for auditing, while avoiding redundant storage.

With OIDC, verify at least signature, issuer, audience, expiration, and nonce per flow; verify `azp`, `auth_time`, and `acr` when meaningful. With SAML, verify signature, issuer, audience, recipient, destination, expiration, `InResponseTo`, and assertion replay protection. Never perform subject mapping before authentication results are fully validated.

## 12. Pseudocode: resolving subject mapping

Illustrative OIDC backend example. Functions represent logical responsibilities, not a specific library API:

```ts
async function resolveFederatedLogin(idToken, transaction) {
  const claims = await oidcVerifier.verifyIdToken(idToken, {
    trustedIssuer: transaction.expectedIssuer,
    expectedAudience: transaction.clientId,
    expectedNonce: transaction.nonce
  });
  if (!claims) return rejectAuthentication();

  const externalKey = {
    issuer: claims.iss,
    subject: claims.sub
  };

  const mapping = await identityStore.findActiveMapping(externalKey);
  if (mapping) {
    const user = await userStore.findById(mapping.userId);
    if (!user?.active || !await membershipPolicy.allows(user, transaction)) {
      return rejectAuthentication();
    }
    return establishSession(user.id, claims);
  }

  if (await identityStore.hasBlockedOrTombstonedMapping(externalKey)) {
    return rejectAuthentication();
  }

  return handleUnmappedIdentity({
    externalKey,
    verifiedClaims: claims,
    tenantContext: transaction.tenantContext
  });
}
```

`handleUnmappedIdentity` must obey JIT provisioning/onboarding/linking policy. It must never search for a user by email and auto-attach the subject. When inserting a mapping, use a transaction and unique constraint to handle concurrent requests; upon collision, do not issue a session from the failed mapping.

### Example handling of an unmapped identity

```text
IF issuer/subject already has an active mapping:
    check principal and membership -> create session
ELSE IF mapping is blocked/tombstoned:
    reject and route to support workflow
ELSE IF tenant allows JIT provisioning:
    verify organization/claim allowlist -> create principal + mapping + membership
ELSE IF user is logged into an internal account and explicitly linking:
    reauthenticate target account + verify external identity -> create mapping
ELSE:
    require onboarding/admin approval or reject
```

## 13. Real-world scenario: multi-tenant SaaS using SSO

A project management SaaS serves two companies: Acme and Northwind. Both use SSO. One employee can be invited into multiple tenants with different roles.

### Appropriate model

- Each IdP/connection is configured with its own issuer, client ID, tenant, policies, and claim mappings.
- The application verifies the ID token against the exact connection initiated.
- The verified issuer/subject pair maps to a stable internal principal.
- Principal memberships in Acme and Northwind are stored separately; roles are determined per tenant and policy.
- When a user logs in from Acme, the application uses the verified tenant context; never accept an arbitrary tenant ID from query strings.

### Dangerous mistakes

1. Both IdPs return `alex@example.test`; the application merges by email and mixes accounts.
2. An Acme token is sent to Northwind's callback/connection; the application verifies only the signature and skips issuer/audience.
3. A `groups=["admins"]` claim from Acme's IdP is treated as system-wide admin permission.
4. An employee is disabled in Acme, yet local sessions and refresh tokens keep working indefinitely.
5. A new subject after migration is merged with an old user simply because display name/email match.

### Remediation

Verify trust context, map by external subject, isolate tenant memberships, enforce per-connection role allowlists, revoke sessions/tokens, and run evidenced migrations. One person can be an employee in one tenant and a guest in another; privileges must never automatically bleed across tenants.

## 14. Acceptance criteria and testing

| Scenario | Expected outcome |
| --- | --- |
| Valid OIDC ID token, exact issuer/audience/nonce, mapped subject | Sign into the exact internal principal |
| Validly signed token, but issuer differs from connection | Reject |
| Correct issuer, but wrong audience or nonce | Reject |
| Same `sub`, different issuer | Do not treat as the same external identity |
| Same email, different subject | Do not automatically link or merge accounts |
| Email changes, issuer/subject unchanged | Mapping stays intact; profile updates per policy |
| Different pairwise subjects across two clients | Do not infer same person; require verified linking/migration |
| SAML transient `NameID` | Do not use as long-term account key |
| SAML assertion with wrong audience, recipient, `InResponseTo`, or replayed | Reject, do not create mapping |
| Two concurrent requests create same mapping | Unique constraint ensures one consistent mapping |
| External identity linked to user A while logged into user B | Block link and handle collision |
| Tombstoned/blocked mapping | Do not recreate or issue session |
| User deprovisioned in tenant A | Revoke membership/sessions per policy; tenant B evaluated separately |
| `groups` claim contains out-of-allowlist value | Do not grant role from that claim |
| Client-altered tenant context | Server uses verified context; no cross-tenant access |
| IdP migration generates new subject | Transfer mapping only after verified workflow and audit |

### Operational metrics

Track new mappings, collisions, manual linking, failed JIT provisioning, post-migration subject changes, deprovisioning latency, sessions remaining active after disablement, and wrong-tenant login rates. Never write full tokens/assertions or unnecessary personal data to logs.

## 15. Self-check exercise

A SaaS platform accepts logins from two enterprise IdPs. IdP A emits `sub=abc123` and email `sam@company.test`; IdP B also emits `sub=abc123` but email `sam@partner.test`. The user already has a password-created local account and wants to add both SSOs. Later, the company changes its OIDC client registration, causing IdP A's pairwise subject to change.

Tasks:

1. Determine the external identity key for each IdP and explain why bare `sub` must not be used.
2. Design a workflow to link both IdPs to one internal principal without relying on matching emails.
3. Describe how to handle the changed pairwise subject after migration.
4. Distinguish subject mapping from tenant membership and role mapping.
5. Explain how to deprovision the user at IdP A while preserving valid access at IdP B if policy allows.
6. Write test cases for issuer mix-up, collision, replay, and JIT provisioning race conditions.

**Evaluation guide:** A strong answer specifies issuer/subject, trust connection, internal user ID, tenant membership, and claim sources. It explains how faulty mapping can cause account takeover or cross-tenant data exposure and how to fail closed on conflicts.

---

**Takeaway:** subject mapping turns a verified federated identity into an internal principal. For OIDC, use **issuer + subject** within the right trust context; for SAML, understand `NameID` format and scope. Keep internal user IDs stable, separate profiles/tenant memberships/authorization, never auto-merge by email, and govern collisions, migrations, and deprovisioning with audited workflows.
