# Account linking errors via identity broker

Users sign in successfully at an external identity provider, yet when returning to Keycloak they encounter an "account already exists" message, cannot verify the account, or get linked to the wrong user. These symptoms typically relate to how Keycloak links an external identity to an account in the realm, though they can also stem from callbacks, profile data, or authentication flows after broker login.

In the **Diagnostics and Testing** chapter of the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_KEYCLOAK` module, this lesson presents how to classify errors, gather evidence, and restore links to the rightful owner. Scope includes both OIDC and SAML brokers, local accounts, federated user sources, and multi-tenant environments; independent of application language or framework.

## 1. Learning outcomes

After this lesson, you can:

- Distinguish IdP authentication errors, callback ingestion errors, and account linking errors.
- Identify the exact Keycloak account, IdP alias, and external identifier.
- Diagnose email/username conflicts, first broker login flow, and existing links.
- Fix configuration while preserving proof of account ownership.
- Verify subsequent logins, existing sessions, and business permissions after fixing.

Option names and examples reference Keycloak 26.8.1 documentation. Always check your actual version, especially if applications use the legacy client-initiated account linking protocol.

## 2. What relationship is account linking?

One person may use multiple authentication methods yet still need to land in the same Keycloak account. For example, `linh` has a local account and later links a corporate account at IdP `corp-oidc`.

```text
Realm: workforce
Keycloak user ID: kc-user-017
Keycloak username: linh

External link:
  IdP alias: corp-oidc
  External user ID: ext-8841
  External username: linh@corp.example
```

The values above are synthetic data. `kc-user-017` and `ext-8841` belong to two separate identifier spaces and are not interchangeable.

| Data | Diagnostic purpose |
| --- | --- |
| Realm | Identifies where the account and IdP are configured |
| Keycloak user ID | Identifies the internal account to link |
| IdP alias | Identifies which broker configuration produced the external identity |
| External user ID | Identifies the external identity received by the broker |
| Email/username | Profile data or candidate lookup input, may change |
| Organization/tenant | Business scope requiring separate verification |

For OIDC, compare the issuer and subject from the issuing party. The OIDC spec treats the `iss` and `sub` pair as the stable identifier; email and `preferred_username` lack the same uniqueness or stability guarantees. See [OpenID Connect Core, Claim Stability and Uniqueness](https://openid.net/specs/openid-connect-core-1_0.html#ClaimStability).

For SAML, inspect the identifier the broker configuration actually uses, such as NameID or a chosen attribute. Do not assume a transient NameID remains stable across logins.

In Keycloak, match external links under the exact realm and exact provider alias. The same external user ID string coming from two different IdPs is not proof it is the same person.

## 3. Isolating errors by stage

```mermaid
flowchart TD
    A[App redirects user to Keycloak] --> B[Redirect to external IdP]
    B --> C[IdP authenticates and returns result]
    C --> D[Keycloak validates response]
    D --> E{Correct link already exists?}
    E -->|Yes| F[Select linked account]
    E -->|No| G[First broker login flow]
    G --> H[Create account or verify link to existing account]
    H --> I[Post login and additional steps]
    F --> I
    I --> J[Keycloak returns result to app]
```

Successful authentication at the IdP only proves the user passed stage C. Find the last stage that succeeded before changing configuration.

| Symptom | Priority investigation branch |
| --- | --- |
| IdP rejects redirect URI | Broker app config at IdP, callback, and hostname |
| Keycloak rejects response | Issuer, signature, keys, audience, expiration, auth state/session |
| Redirected to profile completion page | Required fields and profile mappers |
| Account with same email/username already exists | First broker login and proof of existing account ownership |
| IdP reports login succeeded, Keycloak picks wrong user | Active IdP session, external ID, and stored link |
| Link is right, yet prompted for MFA or denied further | Post login flow, required actions, or membership policy |
| Keycloak returned token, application still fails | App callback, token checks, or business permissions |

Separating errors at stage D from stage G/H avoids changing the first broker login flow when the real cause is OIDC/SAML configuration.

## 4. Gathering sufficient evidence

Before a controlled reproduction, record:

- Keycloak version, realm, application client, and IdP alias.
- Whether the user is attempting to create a new account, sign in again, or actively link an account.
- Expected Keycloak user ID, expected external identity, and current links.
- First Login Flow and Post Login Flow currently used by the IdP.
- Failure timestamp, last successful step, and relevant events/logs.
- Recent changes: mappers, alias, upstream client, issuer, NameID, or flows.

In the browser, observe the redirect chain and where the error renders. Distinguish two callbacks:

1. Callback from IdP to Keycloak, typically related to the alias's broker endpoint.
2. Callback from Keycloak to the application client after login finishes.

Redirect URIs registered for the application client do not substitute for the callback the IdP must use to return to Keycloak. Take the exact URI from the environment's broker configuration, not by manually assembling an internal hostname.

When extra logging is needed in a lab, set verbosity for the right functional packages:

```text
bin/kc.[sh|bat] start --log-level="INFO,org.keycloak.broker:DEBUG,org.keycloak.authentication:DEBUG"
```

This is a logging option snippet to merge into an appropriate startup configuration, not a complete production config. See [official logging guide](https://www.keycloak.org/server/logging). Limit how long DEBUG is active and control log read access since profile info can appear in diagnostic output.

Do not attach active authorization codes, tokens, session cookies, or full assertions to reports. Do not replay old callback URLs repeatedly: codes and auth state may be single-use or expired. Start a fresh login journey.

## 5. Pre-linking error branch: callbacks and IdP responses

If Keycloak has not yet accepted the external response, check protocol configuration first:

| OIDC broker | SAML broker |
| --- | --- |
| Environment-accurate issuer and discovery | Accurate Entity ID and metadata for both sides |
| Keycloak Client ID/credentials registered upstream | Appropriate certificates and signature settings |
| Broker redirect URI allowed upstream | ACS/Recipient/Destination match configuration |
| Verification keys and token lifetimes | Assertion lifetimes and clock skew |
| Subject and UserInfo consistency per protocol | NameID/identifying attribute carries right value |

An error caused by IdP key rotation is not fixed by disabling signature validation. An issuer error is not fixed by arbitrarily trusting multiple sources. Compare metadata, environment configuration, and system clocks.

If the error appears after changing domains or reverse proxies, inspect the public URLs Keycloak generates, HTTPS scheme, and proxy configuration. If it happens only when rotating across nodes, check cluster config, consistency, and session state; do not jump to blaming link records.

Only after upstream authenticates and Keycloak accepts the response should you move on to analyzing first broker login or existing links.

## 6. Error branch: account with same email or username already exists

### 6.1. A conflict is not automatically a configuration bug

Suppose local account `linh` has email `linh@corp.example`, while an identity from `corp-oidc` also returns that email without an existing link. Keycloak must decide whether this is the owner of the existing account or another identity merely sharing profile attributes.

An "account already exists" message may be an account-takeover prevention mechanism working properly. The fix goal is helping the legitimate owner prove ownership, not stripping all verification steps to make the flow finish faster.

### 6.2. Inspecting the First Login Flow actually in use

In **Identity Providers**, select the right alias and check **First Login Flow**. Then inspect the flow under **Authentication**, especially executions and requirements.

Components typically needing review:

| Component | Diagnostic meaning |
| --- | --- |
| Review Profile | Collects or reviews incoming profile |
| Create User If Unique | Handles user creation when no username/email conflict exists |
| Confirm Link Existing Account | Lets user confirm intent to link |
| Verify Existing Account By Email | Confirms linking via email channel per configuration |
| Verify Existing Account By Re-authentication | Proves ownership of existing account via re-authentication |

Do not just read the flow name. Check `REQUIRED`, `ALTERNATIVE`, `DISABLED` requirements and subflow positions. For instance, setting Create User If Unique to REQUIRED can make a conflict terminate on an error page instead of taking the existing-account branch. This may be an intentional policy requiring users to link from the Account Console.

When adjustments are needed, duplicate the flow to test, scope it to a test IdP, and record the previous binding. Editing a shared flow can affect every IdP referencing it. See [First login flow](https://www.keycloak.org/docs/26.8.1/server_admin/#_identity_broker_first_login).

### 6.3. Confirming intent differs from verifying ownership

A screen asking "do you want to link?" only records choice. It does not itself prove the person controlling the external identity owns the existing Keycloak account.

With email verification, check SMTP, actual recipient address, expiration, and ability to open the confirmation journey in the right session. With re-authentication, check whether the user has a valid authentication method for the old account: password, passkey, additional factors, or another already-linked IdP per supported flow.

If the old account has no local password because it previously only used another IdP, requiring local password entry may not be a viable recovery path. Use an established method or verified support workflow, without arbitrarily creating a password for a requester solely because emails match.

## 7. Do not use matching email as proof for auto-linking

Auto-linking by email can be dangerous when an IdP allows self-declared emails, email addresses get recycled, or two organizations have different naming rules. Even `email_verified=true` must be interpreted within the issuer's trust boundary and the policy agreed upon by both parties.

Distinguish:

- **Trust Email:** how Keycloak trusts and handles email verification status from an IdP per version/config.
- **First Login Flow:** how identities are created or linked to existing accounts.
- **Business permissions:** which data and actions that account can access.

Enabling Trust Email is not a plan for verifying ownership of a local account. Switching Sync Mode to `force` does not solve this either; sync mode mainly controls updating attributes synchronized by mappers.

If you see **Automatically Set Existing User** in a flow, assess the data source used to pick the account and evidence established prior to that step. Keycloak docs warn AutoLink is dangerous in environments allowing self-registration with arbitrary usernames/emails. Use auto-linking designs only when identity sources and provisioning are controlled under a clear trust model.

In multi-tenant models, sharing an email domain does not prove membership or access to a tenant. A successfully linked account must still pass the application's membership and authorization checks.

## 8. Error branch: link already exists or external identifier changed

### 8.1. The IdP is returning a different user

If the browser already holds an active session at the IdP, the redirect may silently reuse that account. The user believes they are linking corporate account A while the IdP returns already-logged-in account B.

Compare the external user ID and account info displayed at the IdP. Use an isolated browser session or account-selection/re-auth prompts supported by the IdP to verify. Do not rely solely on display names on the application page.

### 8.2. External identity is already attached to another Keycloak user

If the external ID already belongs to another user in the realm, do not immediately delete that link to move it to the reporting user. The existing record might be correct, or an incorrect link occurred previously.

Build a comparison table of both accounts:

```text
Account A:
  Keycloak user ID, creation source, roles/groups, current links

Account B:
  Keycloak user ID, creation source, roles/groups, current links

External identity:
  IdP alias, issuer/source, external user ID, proof of ownership
```

Before deciding to move a link, identify which business account must be retained and verify proof that the user controls both the existing identity and the external identity. Two accounts having the same email does not replace that verification step.

### 8.3. Subject or alias changed

Changes like recreating an upstream client, changing subject generation, using pairwise subjects with new config, changing IdP tenants, or changing NameID can cause the same person to look like a new identity to the broker.

Compare external IDs before and after the change. With OIDC pairwise subjects, do not assume a user's subject stays identical across clients. If an IdP alias changed or the provider was recreated under another alias, assess the impact on existing links as well.

This is an identity migration problem. It requires an evidence-backed old-to-new mapping plan and full inventory, not merely editing emails so the flow finds the old account.

### 8.4. Replacing an account within the same provider

Linking a new account from the same IdP to a user who already has an old link can be a replacement operation. Some versions/flows support a **Confirm Override Existing Link** step once the Keycloak account has been appropriately identified.

Confirmation of replacement must never precede verification of the target account. Assess fallback login paths, impact of the old link, and active permissions remaining in previously issued sessions.

## 9. Accounts from LDAP and policies forbidding new user creation

If an organization permits only pre-provisioned users from an authoritative directory to sign in, default flows creating accounts upon seeing new identities may be unsuitable.

Check three independent points:

1. Does the account to link exist and get queried properly from the user source?
2. Which data writes do that source and Keycloak config allow?
3. Is First broker login designed to link existing users or create new users?

Disabling **User Registration** on the realm does not automatically stop brokers from creating users. Self-registration and IdP account creation are separate configuration paths.

With read-only LDAP or centralized provisioning workflows, design the flow for existing accounts and verify appropriate re-authentication methods. If logs show attribute writes to a read-only source failing, identify which mapper or required action triggers the write; do not conclude every broker error comes from a wrong link.

Changing sync mode can affect multiple attributes on subsequent logins. Therefore, test with a representative identity and check before/after data instead of bulk-changing settings to bypass a profile error.

## 10. Users proactively linking from Account Console or application

### 10.1. Linking path when the Keycloak account is already identified

A solid workflow for existing account owners is signing into the exact Keycloak account via an existing method, opening Account Console, and initiating linking to the IdP. After authenticating at the IdP, verify the link was recorded against the right Keycloak user ID.

This separates selecting the Keycloak account from authenticating the external identity. Still, verify which account is active in the Keycloak session and which account is selected at the IdP.

### 10.2. Client initiated account linking via AIA

26.8.1 documentation describes the Application-Initiated Action mechanism with this parameter in the OIDC authentication request:

```text
kc_action=idp_link:corp-oidc
```

This is only an action parameter, not a complete login URL. The application must run an OIDC flow with redirect URI and corresponding protections. The user needs appropriate roles from the `account` client, such as `manage-account-links` or `manage-account`, and the client must be scoped for required roles. See [Client initiated account linking](https://www.keycloak.org/docs/26.8.1/server_development/#_client_initiated_account_linking).

If linking works in Account Console yet fails from the application, check:

- Did the app send the exact `kc_action` and exact provider alias?
- Is the IdP configured and enabled in the right realm?
- Does the user hold required roles and does the client have matching role scope mappings?
- Are the application's redirect URI and AIA result handling correct?
- Is the application calling a legacy linking API instead of the version-recommended mechanism?

26.8.1 documentation notes legacy linking is disabled by default. Do not reuse nonce/hash formulas from old guides without checking version and rationale for selecting that protocol.

`kc_idp_hint=corp-oidc` directs the login flow to an IdP; it does not mean a proactive account linking request. Confusing these two intents can send the application into first broker login instead of attaching to the active account.

### 10.3. Checking provider options

**Hide on Login Page** and **Account Linking Only** serve different purposes. If a provider is configured strictly for linking, do not use its inability to act as a regular login option as proof that linking is broken. Conversely, hiding a button on the login page is not an admin isolation or tenant restriction mechanism.

## 11. Inspecting link records via Admin REST API

To read a user's links, the API provides:

```http
GET /admin/realms/workforce/users/kc-user-017/federated-identity
Authorization: Bearer <admin-access-token>
Accept: application/json
```

The values above are examples; substitute actual user ID and realm. `admin-access-token` must belong to an identity permitted to read the corresponding resource.

Illustrative record:

```json
[
  {
    "identityProvider": "corp-oidc",
    "userId": "ext-8841",
    "userName": "linh@corp.example"
  }
]
```

In this record context, `userId` is the external identity's identifier. Keycloak's internal user ID is in the request path. `userName` is separate metadata; do not use it in place of external ID when modifying links.

The API also provides add/remove federated identity operations, but API permissions do not replace owner verification. If manual correction is necessary, use supported endpoints and save before/after evidence; never update live database tables directly. See [Admin REST API](https://www.keycloak.org/docs-api/26.8.1/rest-api/index.html#_users).

Unlinking does not delete the Keycloak account. Nor is it a workflow to merge two accounts, transfer business data, or revoke all previously issued sessions/tokens. Those impacts must be handled and verified separately.

## 12. Complete diagnostic case

Symptom: `linh` can log in locally, but logging in via `corp-oidc` hits "account with same email already exists." No `corp-oidc` link exists in the user profile.

Workflow to execute:

1. Confirm Keycloak accepted the IdP response; failure occurs at first broker login.
2. Identify `linh`'s Keycloak user ID, the external ID from the IdP, and evidence sources on both sides.
3. Inspect `corp-oidc`'s First Login Flow binding and execution requirements.
4. If config intentionally requires linking via Account Console, keep that policy and guide the rightful owner through the authenticated linking path.
5. If the flow was intended to verify existing accounts, fix the missing branch or email/re-auth config, testing within an appropriate scope.
6. Re-read federated identities for that exact user ID after linking finishes.
7. Start a fresh IdP login and confirm landing in the same Keycloak account without creating a duplicate user.
8. Test that a user with the same email who cannot prove ownership cannot claim that account.

In this case, turning on email auto-link or removing verification steps alters security policy. A good fix resolves the linking path for the rightful owner while still rejecting anyone lacking sufficient proof.

## 13. Post-fix verification matrix

| Test case | Expected result |
| --- | --- |
| New user, no conflict | Created or rejected per provisioning policy |
| Existing local user, owner proves both sides | Linked to exact Keycloak user ID |
| Matching email without proving ownership of old account | Cannot hijack existing account |
| Already linked external ID | Subsequent logins enter right account, no duplicate created |
| Browser logged into a different IdP account | Does not silently swap links without verified intent |
| Provider or subject changed | Clear migration path, no blind merge based on email |
| Read-only source account | No disallowed write operations triggered |
| User belonging to another tenant | Receives no out-of-policy memberships/permissions |
| Unlinking or replacing link | Approved recovery/access path remains and sessions handled properly |
| Link is right, post-login requires MFA | Must still complete additional authentication policy |

Do not declare completion from a single successful redirect back to the app. Confirm the link is saved properly, fresh logins pick the right account, business permissions remain unchanged unintentionally, and hijacking cases remain blocked.

The incident report should state the specific root cause: wrong alias, external ID change, wrong flow binding, missing verification method, or application using legacy linking protocol. Include the applied fix and before/after evidence using properly protected identifiers. What matters is preserving identity continuity for the right person alongside the authentication and authorization boundaries committed by the system.
