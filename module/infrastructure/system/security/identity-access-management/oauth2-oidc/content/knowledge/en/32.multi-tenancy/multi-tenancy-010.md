# Testing Identical Identities Across Different Issuers

A multi-tenant system can allow users to sign in through multiple OpenID Providers (OPs) or Identity Providers (IdPs). For example, Tenant A uses Enterprise A's identity provider, Tenant B uses Enterprise B's identity provider, and a SaaS application may also support personal account logins. Different issuers can emit claims that look identical—such as the same `sub` value, the same email, or the same display name.

Matching claims do not prove two identities belong to the same person. In OpenID Connect (OIDC), a subject's identity is defined within the scope of its issuer. Therefore, the **issuer (`iss`) and subject (`sub`) pair** is the fundamental identifier key for an external identity. Two different issuers can both emit `sub=user-123` for two completely different people; the system must keep them as two separate identities.

Testing must confirm that the application does not accidentally merge users, place an identity into the wrong tenant, or let tokens from one issuer access another tenant's resources. This lesson shows how to build a test matrix for multiple issuers, multiple tenants, and overlapping-claim scenarios in OAuth 2.0/OIDC.

After this lesson, learners will be able to:

- Explain why `sub` is not a globally unique identifier independent of the issuer.
- Design external identity keys from the `(iss, sub)` pair.
- Distinguish external identity, application account, and tenant membership.
- Test cases where multiple issuers emit identical `sub`, email, or display name values.
- Verify issuer, audience, `nonce`, signature, and tenant context in OIDC flows.
- Verify separation of data, permissions, and sessions across tenants.
- Design negative tests for issuer mix-up, account collision, JIT provisioning, and account linking.
- Interpret test results to detect identity-merging bugs or cross-tenant access.

## 1. Why Does the Same Subject Not Mean the Same Person?

In an OIDC ID token, `sub` is an issuer-assigned subject identifier. This value is meaningful only within that issuer's identifier namespace. Example:

~~~json
{
  "iss": "https://idp.alpha.example",
  "sub": "user-123",
  "aud": "saas-client",
  "email": "alex@example.net"
}
~~~

Another issuer might emit:

~~~json
{
  "iss": "https://login.beta.example",
  "sub": "user-123",
  "aud": "saas-client",
  "email": "alex@example.net"
}
~~~

Even though `sub` and `email` match, the two ID tokens come from two different issuers. If the application uses `sub` or `email` alone as the account key, it can mis-bind identities, overwrite profiles, or grant access into someone else's account.

External identity keys should rely on the pair:

~~~text
external_identity_key = (issuer, subject)
~~~

In the database, enforce a unique constraint:

~~~sql
UNIQUE (issuer, subject)
~~~

This identifies the external identity. The application account is the internal object that can link one or more external identities per policy. Tenant membership is the relationship defining which accounts or identities may operate in which tenants. These three objects must be modeled separately so overlapping claims never automatically trigger account merges or privilege expansion.

### 1.1. Issuer Is Part of the Identifier

`iss` identifies the OpenID Provider issuing the ID token. Clients must compare the token's issuer against the configured and trusted issuer for the transaction. Never accept an issuer merely because a domain name, email, or login UI looks familiar.

The Issuer Identifier in OIDC is an HTTPS URL configured via trusted metadata. During verification, compare issuer values strictly per protocol; never normalize by stripping paths, changing casing, or arbitrarily dropping trailing slashes. Two differing issuer strings must not be treated as identical merely because they may point to the same infrastructure.

Never take an arbitrary issuer from a query parameter, form, header, or callback payload to automatically download discovery metadata. Tenants need a pre-governed issuer list or a verified and approved issuer onboarding mechanism.

### 1.2. Subjects May Be Public or Pairwise

OIDC supports two forms of subject identifiers:

- **Public subject:** the issuer may reuse the same subject identifier for a user across multiple clients.
- **Pairwise subject:** the issuer generates different subjects for different clients or sectors to reduce cross-application user tracking.

Consequently:

- Same issuer and same `sub` means the same external identity per OIDC identification.
- Same issuer yet different `sub` means different external identities, unless a separate verified linking mechanism exists.
- Same real person with different pairwise `sub` values cannot be automatically recognized as one person solely from tokens.
- Same `sub` from two different issuers represents two distinct external identities.

Applications should not infer human relationships from subject values. If a product needs to link multiple external identities to one application account, use account linking with proof of control over both the existing account and the new identity.

### 1.3. Email and Display Name Are Not Identifier Keys

Email, `preferred_username`, display name, and phone number are profile attributes. They can change, be reassigned, be shared, or carry differing semantics across issuers.

Even when both tokens contain `email_verified=true`, that indicates only that each respective issuer verified the email under its own policies. It does not prove both issuers manage the same unique identity, nor does it justify merging two application accounts.

A system may use email as a suggestion signal when users actively initiate account linking, yet never use it to automatically merge identities or bypass verification.

## 2. Distinguishing External Identity, Application Account, and Tenant Membership

Multi-tenant designs must separate three data layers:

| Object | Typical Key or Relationship | Question Answered |
|---|---|---|
| External identity | `(iss, sub)` | Which issuer authenticated which subject? |
| Application account | Internal `account_id` | Which internal profile and data belong to the user in the service? |
| Tenant membership | `(tenant_id, account_id)` or equivalent | Which tenants may the account join and with what permissions? |

For example, the same application account may be permitted to join two tenants if the product supports that model. A single tenant can also allow multiple external identities to sign into the same account once those identities are verified and linked.

Illustrative data model:

~~~text
ExternalIdentity
  identity_id
  issuer
  subject
  created_at
  verified_at

ApplicationAccount
  account_id
  status
  profile_reference

AccountIdentityLink
  account_id
  identity_id
  linked_at
  link_method

TenantMembership
  tenant_id
  account_id
  status
  role
  joined_at
~~~

Tables may be implemented differently, yet constraints and responsibilities must remain clear:

- One `(issuer, subject)` pair must never inadvertently produce two external identity records.
- One external identity must never automatically transfer to another account.
- Membership must be checked independently of authentication success.
- Roles and permissions must belong to the exact tenant context.
- When an account joins multiple tenants, data and permissions for each membership must remain separated.

In some products, an external identity may sign into multiple tenants without creating a global application account; the relationship key may then include the tenant. Regardless of model, never drop `iss` from OIDC identification and never use `sub` alone to distinguish users across issuers.

## 3. Binding Issuers to Tenants

A tenant must define which issuers are permitted to authenticate its users. This is trust configuration and must be governed like any other security configuration.

Example:

| Tenant | Permitted Issuer | Policy |
|---|---|---|
| `tenant-alpha` | `https://idp.alpha.example` | Enterprise Alpha SSO only |
| `tenant-beta` | `https://login.beta.example` | Enterprise Beta SSO only |
| `tenant-public` | `https://accounts.example.net` | Personal account login |

When a user begins sign-in from tenant Alpha, the application must pick the issuer from Alpha's configuration. The callback must remain bound to that exact chosen tenant and issuer. Never allow users to tamper with `iss` or `tenant` parameters in the URL to change the identity source mid-flow.

### 3.1. Tenant Context Must Be Stored in the Transaction

An authorization transaction should store at minimum:

- Selected Tenant ID.
- Expected issuer.
- Client ID.
- Authorization endpoint and token endpoint retrieved from trusted metadata.
- Registered redirect URI.
- `state`, `nonce`, and PKCE verifier if using Authorization Code Flow.
- Creation time, expiration, and `pending`/`consumed` status.
- Transaction purpose: `login`, `link identity`, or another operation.

When the callback returns, the client looks up the transaction by `state` and reads tenant/issuer from the transaction record. Never read the target tenant from a tamperable query parameter, and never let the callback pick the token endpoint.

### 3.2. Checking Issuer Prior to Token Exchange

If a client supports multiple authorization servers, mitigate authorization server mix-up:

- Bind the expected issuer to the transaction from the start.
- Validate the authorization response `iss` parameter per RFC 9207 strictly when supported.
- Optionally use dedicated redirect URIs per issuer to create explicit boundaries.
- Send the authorization code only to the token endpoint belonging to the chosen issuer.
- Verify `iss` in the ID token after token exchange before establishing a session.
- Never rely solely on `iss` in the ID token if the code was already sent to the wrong token endpoint earlier.

Discovery metadata must be fetched from the configured issuer or a trusted onboarding source. Verify that the metadata `issuer` field matches the expected issuer. Never let callbacks or unverified claims dictate discovery URLs or token endpoints.

### 3.3. One Issuer Serving Multiple Tenants

An enterprise or SaaS may use one shared issuer across multiple tenants. In that case, the issuer alone cannot determine tenant membership. The application needs an explicit tenant resolution rule, for example:

- Tenant is pre-selected and bound to the transaction.
- A tenant claim emitted by the issuer per an agreed schema and verified.
- Membership is queried from an authoritative data store after authentication.

Never trust a `tenant_id` sent directly by the client in the request body or header. If the issuer emits a tenant claim, clearly establish which tenant it represents, whether it can hold multiple tenants, and whether it is authoritative for current membership.

## 4. Authentication Flow and Membership Decisions

Successful user authentication only proves that the issuer authenticated a subject. It does not automatically grant membership or permissions in every tenant.

A multi-tenant login flow may proceed as follows:

~~~mermaid
sequenceDiagram
    participant U as User
    participant APP as Multi-tenant application
    participant CFG as Tenant configuration
    participant OP as OpenID Provider
    participant DB as Identity and membership store

    U->>APP: Select tenant Alpha
    APP->>CFG: Fetch Alpha's permitted issuer
    CFG-->>APP: Trusted issuer and OIDC metadata
    APP->>APP: Create transaction binding tenant, issuer, state, nonce, PKCE
    APP->>OP: Authorization request
    OP->>OP: Authenticate user
    OP-->>APP: Callback code + state + issuer
    APP->>APP: Verify transaction and issuer
    APP->>OP: Token request + code_verifier
    OP-->>APP: ID token
    APP->>APP: Verify signature, iss, aud, exp, nonce
    APP->>DB: Look up external identity by (iss, sub)
    DB-->>APP: Identity/account mapping
    APP->>DB: Check account membership in tenant Alpha
    DB-->>APP: Membership and status
    APP->>APP: Create session with verified tenant context
~~~

Decisions to separate:

1. **Authentication:** Is the ID token valid and the issuer trusted?
2. **Identity resolution:** Which external identity and application account does `(iss, sub)` map to?
3. **Tenant authorization:** Does the account hold an active membership in the selected tenant?
4. **Resource authorization:** Does the account have permissions on the specific resource within that tenant?

If the user authenticates successfully yet lacks membership, the application must deny tenant access or route them through a controlled invitation/onboarding workflow. Never automatically grant administrative privileges or membership simply because the issuer authenticated the user.

## 5. Test Case: Same `sub` from Two Different Issuers

This is the centerpiece test case of the lesson. Prepare two trusted issuers in the test environment:

- Issuer Alpha: `https://idp.alpha.example`.
- Issuer Beta: `https://login.beta.example`.

Both return the exact same `sub=user-123`, and even the exact same email. The expected outcome is two distinct external identities.

### 5.1. Fixture Data

~~~json
[
  {
    "iss": "https://idp.alpha.example",
    "sub": "user-123",
    "aud": "saas-client",
    "email": "alex@example.net",
    "email_verified": true
  },
  {
    "iss": "https://login.beta.example",
    "sub": "user-123",
    "aud": "saas-client",
    "email": "alex@example.net",
    "email_verified": true
  }
]
~~~

Fixtures must be signed with each issuer's own test key and verified against their respective metadata/JWKS. Do not merely swap JWT payloads and decode them to fake a passing outcome; the test must execute full signature and issuer verification.

Expected data outcome:

| Issuer | Subject | External Identity |
|---|---|---|
| Alpha | `user-123` | `identity-alpha-123` |
| Beta | `user-123` | `identity-beta-123` |

Both records must exist independently. If the database enforces a unique constraint solely on `sub`, the test will expose a collision or overwrite. The proper global constraint for external identity is typically the `(issuer, subject)` pair.

### 5.2. Required Assertions

After verifying both tokens:

- Both ID tokens are accepted only when signature, issuer, audience, expiration, and `nonce` are all valid.
- The two tokens create or resolve two distinct external identities.
- Alpha's profile is not overwritten by Beta's data and vice versa.
- Signing in via issuer Alpha does not automatically create membership in tenant Beta.
- Signing in via issuer Beta does not inherit roles from tenant Alpha.
- Identical emails do not trigger automatic account merging or account linking.
- Audit records retain the exact issuer and tenant context of each transaction.

If the product allows the same person to link two external identities, the test must go through the dedicated linking workflow that verifies the current application account and both identities per policy. Having identical emails or `sub` values in two fixtures must not bypass this workflow.

## 6. Test Matrix for Overlapping-Claim Scenarios

Do not test only the single case of matching `sub`. Build a matrix to verify the system handles every common combination properly.

| Case | Data | Expected Outcome |
|---|---|---|
| Same `sub`, different issuer | `Alpha/user-123` and `Beta/user-123` | Two separate external identities |
| Same email, different issuer | `Alpha/a1` and `Beta/b9`, same email | No automatic merge |
| Same display name | Two issuers, same display name | Never use name for identification |
| Same issuer, same `sub` | Two logins with same issuer and subject | Same external identity |
| Same issuer, different `sub` | `Alpha/a1` and `Alpha/a2` | Two external identities |
| Same person, different pairwise `sub` | Issuer emits different subjects per sector/client | Do not auto-infer same person |
| Same external identity, different tenants | One `(iss, sub)` allowed in multiple tenants | Membership checked separately per tenant |
| Issuer not allowed for tenant | Tenant Alpha receives Beta's token | Rejected per trust mapping |
| Token with right issuer, wrong audience | ID token intended for another client | Rejected |
| Token with wrong `nonce` | `nonce` from another transaction | Rejected |
| Swapped response issuer | Callback issuer mismatches transaction | Rejected prior to token exchange when possible |
| Revoked membership | Valid identity yet inactive tenant membership | Tenant access denied |

Run the test matrix across multiple layers: unit tests for identity keys and mappings; integration tests for OIDC callbacks, database, and memberships; end-to-end tests for tenant selection and real login flows.

## 7. Testing ID Token and Issuer Verification

Two identities cannot be declared distinct simply by comparing payloads. Each ID token must undergo full OIDC validation before its data is used.

### 7.1. Signatures and JWKS

For each issuer:

- Fetch JWKS from the endpoint published in trusted discovery metadata.
- Verify metadata `issuer` matches the expected issuer exactly.
- Select the key by `kid` from within the trusted key set.
- Accept only algorithms configured for the issuer/client.
- Verify the ID token signature.
- Test key rotation and missing `kid` scenarios.

Never fetch JWKS from an arbitrary URL inside the JWT header or from a client-supplied issuer. If Alpha and Beta share the same `kid` value, that does not mean their keys are identical; keys must be fetched from the exact issuer's JWKS.

### 7.2. Issuer, Audience, and `nonce`

Negative tests must include:

- `iss` in the token differs from the transaction's issuer.
- `aud` does not contain the client ID.
- Invalid `azp` when multiple audiences exist per OIDC rules.
- Missing `nonce` or `nonce` mismatching the transaction.
- Expired `exp` or invalid time claims.
- Signature created with another issuer's key.
- Token issued for another client or environment.

A token signed by Beta must not be accepted in a transaction trusting only Alpha, even though Beta is a valid issuer for another tenant. Trust must be evaluated against the current transaction and tenant context, not merely against a global issuer list.

### 7.3. Issuer Identifiers Must Be Matched Exactly

Write tests for look-alike values:

- `https://idp.alpha.example`
- `https://idp.alpha.example/`
- `https://idp.alpha.example/tenant-a`
- `http://idp.alpha.example`
- `https://idp.alpha.example.attacker.invalid`

Only the exact value matching the configured issuer may be accepted. Never use `startsWith`, `contains`, or scheme/path-ignoring comparisons to identify issuers.

## 8. Testing Post-Authentication Tenant Isolation

Even when external identities are correctly identified, an application can still leak data if tenant context is derived wrongly or omitted at the API layer.

For instance, an account holds membership in Alpha but not in Beta. The user signs in via issuer Alpha and alters the tenant ID in the request to Beta. The API must not return Beta's data merely because the token is valid.

Checks to perform:

- Session tenant context is derived from verified transaction and membership.
- API resolves tenant from a trusted context or authenticated routing.
- Tenant ID in the request is compared against tenant context; never used to override context.
- Data queries always constrain tenant per policy.
- Cache keys include tenant context when data is tenant-dependent.
- Background jobs, exports, webhooks, and service-to-service requests preserve exact tenant context.
- Roles bind to specific memberships, never globally to external identities when permissions are tenant-scoped.

A valid access token may target a shared API, yet that does not imply the principal holds membership in every tenant. The resource server must check tenant authorization and resource permissions against authoritative data.

## 9. JIT Provisioning and Handling Non-Existent Identities

Some systems create an application account or tenant membership on first login—known as Just-in-Time (JIT) provisioning. JIT is convenient, yet can provision accounts into the wrong tenant if issuer-to-tenant mapping is loose.

Before creating a new record, verify:

1. The issuer is permitted by the tenant and metadata is verified.
2. The ID token is valid for the current client.
3. The `(iss, sub)` pair has no existing external identity mapping.
4. Tenant policy permits JIT provisioning.
5. Email domain or group claims, if used, are issuer-contract signals and verified; never treat an email domain itself as membership proof.
6. Default roles grant least privilege; never auto-grant admin.
7. Record audit events for identity, account, and membership creation.

If the same `sub` from another issuer already exists, never overwrite the old record. Create a separate external identity or reject per policy if the issuer is not permitted by the tenant.

For concurrent JIT requests, enforce uniqueness constraints and atomic writes. Two simultaneous callbacks must not create two unintended application accounts or attach an identity to two tenants violating policy.

## 10. Account Linking Across Issuers

Sometimes one person genuinely wants to use two issuers to access the same application account—such as a local account and an enterprise SSO. This is intentional account linking, not an automatic consequence of matching claims.

A linking workflow must:

- Confirm the user is authenticated and controls the target application account.
- Require re-authentication or step-up for sensitive actions.
- Create a dedicated linking transaction with fresh `state`, `nonce`, PKCE, and expected issuer.
- Verify the ID token from the new issuer.
- Look up the external identity via `(iss, sub)`.
- Check that the identity does not already belong to another account.
- Display the identity about to be linked and require explicit confirmation.
- Persist the link atomically, record audit logs, and send notifications.
- Check the account's tenant memberships on subsequent logins.

Never let clients send an arbitrary `account_id` to attach an identity to that account. The target account must come from the authenticated session and server-side transaction record.

When two external identities link to the same account, tenant access must still be governed by membership and policy. Linking a Beta identity to an account with Alpha membership does not automatically grant Beta membership.

## 11. Common Mistakes

### Using `sub` as the Sole Unique Key

**Mistake:** The database places a unique constraint on `sub` without including `issuer`.

**Risk:** Two issuers both issuing `user-123` cause collisions, overwrites, or wrongly linked accounts.

**Fix:** Identify external identities by the `(iss, sub)` pair; test two issuers with the same subject.

### Using Email as the Account Key

**Mistake:** Automatically merging identities when emails match or `email_verified` is true.

**Risk:** Emails can be reassigned, shared, or carry differing semantics across issuers.

**Fix:** Identify by issuer/subject; account linking requires two-sided proof and explicit confirmation.

### Checking Only Against a Global Issuer List

**Mistake:** Any issuer supported by the system can sign into any tenant.

**Risk:** Users from one tenant can use another tenant's issuer to enter the wrong data space.

**Fix:** Bind issuers to tenants or explicit policies; check transaction and membership.

### Accepting Issuers via Loose String Comparison

**Mistake:** Using `startsWith` or `contains` to match issuers.

**Risk:** Spoofed issuers with similar names or differing paths can bypass checks.

**Fix:** Match issuer strictly against trusted configuration and verify metadata `issuer`.

### Reading Tenant from the Request

**Mistake:** The API trusts `X-Tenant-Id` or a body tenant field without checking session/membership.

**Risk:** Users edit the tenant ID to access another tenant's data.

**Fix:** Use verified tenant context and enforce server-side membership and resource authorization.

### Auto-Creating Membership on Login Success

**Mistake:** Every successfully authenticated identity receives a default membership and role.

**Risk:** Users can be added to tenants they do not belong to or gain unintended high privileges.

**Fix:** Enable JIT provisioning strictly by policy; verify tenant eligibility, assign least privilege, and audit.

### Merging Pairwise Subjects by Email

**Mistake:** Same email with different pairwise `sub` values is treated as the same external identity.

**Risk:** The application correlates user activity across clients or issuers without proof.

**Fix:** Keep identities separate; link only through verified workflows with explicit user consent.

### Failing to Verify Issuer Before Code Exchange

**Mistake:** The client receives a callback from another issuer yet uses a default token endpoint.

**Risk:** Authorization server mix-up can leak codes or attach the wrong identity.

**Fix:** Store issuer and token endpoint in the transaction; validate response issuer prior to token exchange, then verify the ID token.

### Skipping Membership Checks After Authentication

**Mistake:** A valid ID token is treated as sufficient for tenant access.

**Risk:** Successfully authenticated users without tenant permissions still access data.

**Fix:** Separate authentication from tenant authorization; check active membership and resource policies.

## 12. Checklist and Suggested Test Suite

Before releasing multi-issuer and multi-tenant features, verify:

| Category | Item to Verify |
|---|---|
| Identity key | Uses `(iss, sub)` with an appropriate unique constraint |
| Issuer trust | Each tenant accepts only its configured issuers |
| Discovery | Metadata `issuer` and JWKS originate from trusted sources |
| ID token | Signature, `iss`, `aud`, `exp`, `nonce`, and `azp` are verified |
| Transaction | `state`, `nonce`, PKCE, tenant, and issuer bind to each transaction |
| Identity mapping | Identical `sub` from different issuers creates separate identities |
| Email | No automatic merging or linking by email |
| Membership | Login does not auto-grant memberships or roles |
| JIT | Enforces policy, uniqueness, and least privilege |
| Linking | Verifies current account, new identity, and target account |
| Tenant isolation | Sessions, APIs, queries, caches, and background jobs preserve tenant context |
| Auditing | Logs issuer, tenant, and outcomes without storing tokens |

Test cases can be organized into the following scenarios:

1. Alpha and Beta issue the same `sub`; confirm two distinct identities.
2. Alpha and Beta issue the same email, even with `email_verified=true`; confirm no automatic merge.
3. Same issuer and `sub` sign in multiple times; confirm lookup finds the existing identity.
4. Same issuer with different `sub`; confirm separate identities are created.
5. Token with a look-alike yet inexact issuer; confirm rejection.
6. Token signed by Beta's key when transaction trusts Alpha; confirm rejection.
7. Token with wrong audience or `nonce`; confirm rejection.
8. Tenant Alpha receives a callback from an issuer configured only for Beta; confirm rejection.
9. Valid identity lacking membership; confirm no tenant session is created.
10. Alpha membership active while Beta inactive; confirm access only to Alpha.
11. User alters tenant ID in request; confirm API does not switch tenant context.
12. Two concurrent JIT requests for the same `(iss, sub)`; confirm no duplicate mappings created.
13. Two accounts concurrently request linking one identity; confirm only one succeeds.
14. Identity already linked to another account; confirm no automatic reassignment.
15. Caches or background jobs omitting tenant context; confirm no cross-tenant data leakage.

### 12.1. Pseudo-Test Example

~~~text
test_same_subject_from_different_issuers_creates_distinct_identities:

    alphaToken = issueIdToken(
        issuer = "https://idp.alpha.example",
        subject = "user-123",
        audience = "saas-client"
    )

    betaToken = issueIdToken(
        issuer = "https://login.beta.example",
        subject = "user-123",
        audience = "saas-client"
    )

    alphaIdentity = authenticateAndResolve(alphaToken, tenantAlpha)
    betaIdentity = authenticateAndResolve(betaToken, tenantBeta)

    assert alphaIdentity.issuer != betaIdentity.issuer
    assert alphaIdentity.subject == betaIdentity.subject
    assert alphaIdentity.identityId != betaIdentity.identityId

    assert lookupIdentity(
        "https://idp.alpha.example",
        "user-123"
    ) == alphaIdentity

    assert lookupIdentity(
        "https://login.beta.example",
        "user-123"
    ) == betaIdentity

    assert noAutomaticAccountMerge(alphaIdentity, betaIdentity)
    assert tenantMembershipIsCheckedSeparately()
~~~

The pseudo-test merely illustrates testing intent. Actual test suites must use ID tokens signed by each issuer's test key, execute real token validation, and assert database/membership state afterward.

## 13. Real-World Scenario

A SaaS platform serves multiple enterprises. Tenant Alpha signs in via company Alpha's issuer, while Tenant Beta uses company Beta's issuer. Both IdPs happen to assign `sub=employee-42` and the exact same email to two different employees.

Version one of the application used `sub` as the unique key. When Beta's employee signed in, Alpha's record was matched and the wrong application account was loaded. The user could see profiles or data belonging to the other tenant.

The team fixed the design:

- Key external identities by `(iss, sub)`.
- Bind permitted issuers per tenant.
- Store tenant and issuer in the transaction prior to redirect.
- Verify issuer, audience, `nonce`, and ID token signature.
- Separate external identity from application account and tenant membership.
- Create memberships solely via verified invitations or JIT policies.
- Enforce tenant context checks in APIs and data queries.
- Add tests for matching `sub`, matching email, wrong issuer, revoked membership, and callback mix-up.

After the fix, both employees have separate external identities despite matching claims. Each accesses only tenants where they hold active membership. If one person genuinely needs to use both identities on the same application account, they must complete verified account linking with explicit confirmation; the application never infers it from email.

## 14. Self-Check

**Scenario 1:** Two different issuers both emit `sub=user-123`. Should the application look up one global user by `sub`?

No. A subject is meaningful only within its issuer's scope. Use `(iss, sub)` to identify the external identity.

**Scenario 2:** Two ID tokens from two issuers share the same email and both have `email_verified=true`. Can the application accounts be auto-merged?

No. An email claim does not prove two external identities belong to the same account. Account linking with proof of control over both the existing account and the new identity is required.

**Scenario 3:** A user authenticates successfully with a system-supported issuer, yet that issuer is not on the selected tenant's allowlist. Should a tenant session be created?

No. The issuer must be allowed within the transaction's tenant context. A global issuer list does not automatically grant access to every tenant.

**Scenario 4:** A valid authenticated identity holds an application account, yet their membership in the tenant was revoked. Can they access tenant data?

No. Authentication and tenant authorization are separate decisions. Inactive membership must result in denying tenant access.

**Scenario 5:** The same user has different pairwise subjects at two clients of the same issuer. Can the application conclude both subjects belong to the same person?

Not from the subjects alone. Pairwise identifiers are designed to limit cross-client correlation. An issuer- and app-supported correlation or account linking mechanism with proper verification is required.

**Scenario 6:** Tenant Alpha's callback contains a code, yet the response issuer is Beta. What should the client do?

Reject the transaction before sending the code to the token endpoint when the response issuer mismatches the transaction. Never switch tenant or token endpoint based on an untrusted callback.

**Scenario 7:** An API receives a valid access token, yet the request contains a client-modified `X-Tenant-Id` targeting another tenant. Should the API use that header value?

No. The API must rely on the verified tenant context and check membership/resource authorization. Client-sent headers cannot override a trusted context.

## 15. Key Takeaways

- In OIDC, external identities are identified by the issuer and subject pair `(iss, sub)`.
- Identical `sub`, email, or display name across two different issuers does not prove the same person.
- Application accounts and tenant memberships are distinct layers from external identities.
- Tenants must have policies defining which issuers are permitted to authenticate users.
- Store issuer and tenant in the transaction; validate the response issuer before token exchange when supporting multiple authorization servers.
- Verify ID token signature, issuer, audience, `nonce`, and expiration before using claims.
- Successful login does not automatically create memberships or grant roles across all tenants.
- JIT provisioning requires policies, uniqueness, eligibility checks, and least privilege.
- Cross-issuer account linking requires two-sided proof and explicit confirmation; never auto-merge by email.
- Enforce tenant membership and resource authorization server-side on every request.
