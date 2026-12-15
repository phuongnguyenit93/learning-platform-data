# Storing and Accessing External Tokens with Restricted Permissions

## Objectives and Context

In **Identity brokering**, Keycloak can receive tokens or authentication responses from an external identity provider. Ordinary applications only need tokens issued by Keycloak to use the platform. Some specialized workflows also need to call external system APIs on behalf of the user, creating a need to store and retrieve the external IdP's tokens.

This capability expands the protection boundary. External tokens may allow reading profiles, calendars, documents, or enterprise data outside Keycloak. If tokens are stored or returned to too many clients, a flaw in one internal application can cascade into an incident in another system.

This lesson explains how to weigh token storage, understand read permissions in Keycloak, restrict which clients can access them, and manage external token lifecycles. Content applies to OIDC/SAML architectures generally, independent of application programming languages or frameworks.

After this lesson, learners will be able to:

- Distinguish Keycloak tokens from external IdP tokens/assertions.
- Determine when `Store Tokens` is genuinely needed.
- Understand the role of the `broker` client, `read-token` role, scopes, and audiences.
- Design backends accessing tokens with least privilege, without broadcasting external tokens.
- Test expired tokens, revocation, multi-IdP links, and authorization errors.

## 1. Distinguishing Token Types

```mermaid
flowchart LR
    I[External IdP] -->|External token or assertion| K[Keycloak broker]
    K -->|Keycloak token| B[Approved backend]
    B -->|Uses Keycloak token to request stored token| K
    K -->|External token per read permission| B
    B -->|External token with proper audience/scope| X[External system API]
```

| Data | Issuing Party | Purpose |
|---|---|---|
| Keycloak access token | Keycloak realm | Calls APIs/endpoints trusting that issuer and audience |
| Keycloak ID token | Keycloak realm | Delivers authentication results to OIDC client per flow |
| External IdP access token | External provider | Calls resource servers trusting that token, with right audience/scope |
| External IdP refresh token | External provider if issued | Obtains fresh external tokens per provider policy |
| External IdP ID token | External provider | Serves authentication relationship with broker's OIDC client |
| External SAML assertion | SAML IdP | Authentication/attribute response in corresponding SAML context |

Never use an ID token as an access token merely because it is a JWT. Never send a Keycloak token to an external API that only trusts the corporate IdP's issuer. Never assume a stored SAML assertion can act as an OAuth bearer token to call arbitrary APIs.

Both external tokens and Keycloak tokens may relate to the same person, yet hold different issuers, audiences, permission scopes, and lifetimes.

## 2. Store Tokens Only When Explicitly Needed

Applications needing only login via an external IdP to use internal services usually do not need external tokens. Keycloak can handle the broker relationship and issue its own tokens without exposing external IdP credentials to applications.

Before enabling storage, answer:

1. Which application needs the external token and to call which API?
2. Which token type, issuer, and audience does that API accept?
3. Does the user consent to the required access scope per provider mechanisms?
4. Is the token needed only during the active session or for long-running background tasks?
5. Is there an alternative integration with narrower scope?
6. Who is responsible for revoking access and handling unlinked accounts?

Do not turn on storage for every IdP "just in case it's needed later." Minimizing stored tokens in databases, backups, and application paths limits blast radius during incidents.

### Needing to Read Data Does Not Mean Needing All Scopes

If the backend only reads a learning calendar, do not request scopes for sending emails or managing profiles. If used only in an interactive session, do not ask for long-lived offline access by default.

Refresh tokens and scopes allowing access while the user is absent carry provider-specific semantics. Never add `offline_access` out of habit or assume the provider accepting a scope resolves consent and revocation policies.

## 3. Configuring Token Storage on an Identity Provider

In the realm's identity provider settings, Keycloak offers a **Store Tokens** option for supported providers. When enabled, external authentication data can be stored alongside the linked identity relationship per provider mechanisms.

Stored data and return formats depend on protocol/provider and version. For OIDC, it can involve token responses including access tokens and other tokens issued by the IdP. For SAML, data may be the corresponding assertion/response. Never build applications assuming every provider returns identical JSON.

Some configurations also have **Stored Tokens Readable**. This option relates to granting users the ability to read stored tokens per broker mechanisms. Never enable it across the board just to test connectivity; understand the permission impact on your deployed version and check users' effective roles after import/linking flows.

Enabling `Store Tokens` and granting read access are two distinct decisions:

| Decision | Question to Answer |
|---|---|
| Store tokens | Acceptable to retain external credentials in systems and backups? |
| Grant users read permission | Which accounts have a legitimate need? |
| Let client receive that permission in tokens | Which applications may perform the read? |
| Let backend forward data | What business operations may the backend perform with external tokens? |

After changing configuration, test new users, existing users, and accounts that just linked an additional IdP. Do not assume flipping a switch instantaneously updates all existing links or previously stored external tokens.

## 4. External Token Read Endpoint and User Context

A common broker endpoint pattern to retrieve stored tokens is:

```http
GET /realms/{realm}/broker/{provider-alias}/token
Authorization: Bearer {keycloak-access-token}
```

Hosts, path prefixes, and exact requirements follow the deployed instance. The example above contains no real credentials and does not represent an executed call.

Crucially, the bearer token in the header is a **Keycloak access token authorized to call the endpoint**, not the external IdP token being fetched.

The endpoint executes within the authenticated subject's context. The user must have a link to that provider and suitable stored token data to read. Guessing an alias does not grant access, and this endpoint is not a general API where passing arbitrary user IDs fetches anyone's tokens.

A service account using client credentials represents that service account itself. Do not assume simply granting a permission to a service account lets it fetch external tokens for all users. If business workflows must act on behalf of users, explicitly design supported flows and delegation mechanisms.

## 5. Understanding `broker` and `read-token`

Keycloak uses the system `broker` client and `read-token` client role to govern reading external tokens. This is a **client role belonging to the `broker` client**, not an arbitrary realm role sharing the same name.

For a call to be valid, user permissions, clients permitted to carry that permission, the actual token, and other endpoint checks in the running version must align.

| Control Layer | Details |
|---|---|
| User | Has token-reading permission per policy and matching linked identity |
| Client role | `read-token` role under client `broker` is properly assigned/effective |
| Calling client's scope | Only approved clients receive the related permission in access tokens |
| Audience | Token satisfies audience checks of the endpoint/deployment, not merely a role string |
| Session and validity | Access token is unexpired and satisfies validation checks |
| Provider | Correct alias, storage enabled, and corresponding link/token exist |

An illustrative token structure showing the permission inside `resource_access`:

```json
{
  "iss": "https://sso.example.org/realms/learning",
  "sub": "keycloak-user-example",
  "aud": ["broker"],
  "resource_access": {
    "broker": {
      "roles": ["read-token"]
    }
  }
}
```

This is a conceptual excerpt, not a usable token or a configuration guaranteed sufficient across all versions. Inspect actual issued tokens, audience settings, and endpoint requirements. Never tamper with JWT payloads directly to add roles; permissions must come through valid config and Keycloak-signed tokens.

### Why Client Scopes Matter

If a user holds `broker.read-token` and every client receives all user roles, an unrelated application could gain the ability to call the external token read endpoint. Review role scope mappings, full-scope settings, and audience mappers according to your client model.

Granting a role to a user does not limit that permission to a single application. Inspect access tokens of both authorized clients and unauthorized clients.

Never add `broker.read-token` to broad default roles/default scopes as a quick fix for a permission error. That can expose token-reading capability to far more clients and people than intended.

## 6. Read Permission Does Not Narrow the External Token

There are at least four independent permission systems:

| Permission System | What Does It Decide? |
|---|---|
| Roles/scopes in Keycloak | Who / which client can retrieve stored tokens |
| Scopes/consent at external IdP | What scopes the external token was granted |
| External token audience | Which resource servers should accept the token |
| Business authorization at external API | What the user may do with specific resources |

`broker.read-token` does not shrink an overly broad token into a read-only token for one data type. Reading from storage typically returns stored data per provider mechanisms; it does not automatically mint a downscoped access token per backend call.

If narrower tokens are needed, evaluate token issuance, resource/audience, scope, or exchange mechanisms supported by both sides. Do not assume a given Keycloak version's token exchange feature covers every scenario for pulling tokens from external IdPs. Support scope and policies of each mechanism must be verified separately.

Likewise, do not treat the read role as a policy automatically scoped per provider alias or per external API. If strong isolation per IdP, tenant, or workflow is needed, design and test corresponding controls. An alias is a configuration identifier, not a security secret.

## 7. Backend Token-Holding Architecture Pattern

A suitable pattern for workflows needing external tokens is a backend or backend-for-frontend holding credentials and returning only business results to the browser.

```mermaid
sequenceDiagram
    participant U as Browser
    participant B as Approved Backend
    participant K as Keycloak
    participant X as External API
    U->>B: Request to view learning schedule
    B->>B: Check session and business permissions
    B->>K: Fetch external token using authorized user context
    K-->>B: External token per provider
    B->>X: Call API with external token matching audience/scope
    X-->>B: Schedule data
    B->>B: Filter data as needed
    B-->>U: Business result
```

Key principles:

- Only approved backends/clients can receive token-reading permissions.
- Do not return raw external token responses to the frontend if the workflow only needs schedule data.
- Never store external tokens in `localStorage`, URLs, analytics, or error messages.
- The backend verifies business permissions on every request; holding a token does not bypass resource checks.
- Never build a proxy endpoint accepting arbitrary URLs and attaching external tokens to any destination.
- Cache tokens only if truly necessary and protect them like credentials, with clear lifetimes and access scopes.

If the frontend still receives access tokens carrying `broker.read-token`, hiding a UI button or restricting backend routes will not stop the frontend from calling Keycloak endpoints directly. Controls must reside in tokens and real policies, not solely UI paths.

Similarly, a gateway allowing only one alias is not complete protection if the same bearer token can hit Keycloak directly via another path. Inspect the full access surface before concluding provider isolation is achieved.

## 8. Protecting Token Data at Rest and in Transit

External tokens are credentials whether formatted as JWTs, opaque strings, or assertions. A signed JWT typically has a readable payload; signing does not encrypt contents.

Protect:

- Backend-to-Keycloak connections with verified TLS.
- Connections to external IdPs/APIs with TLS and hostname validation.
- Databases, replicas, exports, support bundles, and backups that may hold token data.
- Memory, application caches, and observability tools.
- Administrative permissions over IdP config and data stores.

Do not assume stored tokens are always encrypted across every storage path simply because the UI hides them. Encryption/redaction behavior depends on version, configuration, and tooling. Verify using test data, protect copies, and manage encryption keys if applicable.

Example sanitized log recording outcome:

```json
{
  "correlation_id": "external-call-example-001",
  "provider_alias": "workforce",
  "operation": "read_schedule",
  "token_lookup_result": "success",
  "external_api_result": "accepted"
}
```

Never log `access_token`, `refresh_token`, `id_token`, assertions, `Authorization` headers, or full responses from broker endpoints. Error trackers and APMs must also filter, as they may automatically capture requests/responses.

Never paste tokens into public decoding tools or support chat channels. When inspecting claims, use test tokens and suitable tools within controlled environments.

## 9. Token Expiration and Refresh: Two Distinct Lifecycles

Keycloak access tokens used to call the broker endpoint have their own lifetime. Returned external tokens have separate lifetimes and renewal capabilities governed by the provider.

| Scenario | Must Not Be Inferred |
|---|---|
| Keycloak access token is valid | External token is also valid |
| Broker endpoint returns token successfully | External API will definitely accept the token |
| Keycloak token refresh succeeds | External token was refreshed |
| An external refresh token exists in storage | Keycloak/backend automatically uses it per policy |
| User logs back into the application | A fresh authentication always occurred at external IdP |

External token update/refresh behavior depends on provider and version. Do not assume every call to the read endpoint auto-renews tokens, nor assume reading a stored token equals minting a fresh token from the IdP.

Backends must handle explicit states:

1. No matching link/token exists.
2. Token exists, yet external API rejects due to expiration or revocation.
3. User must re-authorize/re-authenticate per supported mechanisms.
4. Transient connectivity errors must not turn into login loops.
5. Scope/consent changes require renewed processing.

If external refresh tokens use rotation, concurrent use across multiple copies can invalidate one copy or trigger provider protections. Never let multiple workers refresh concurrently without explicit synchronization and ownership design.

## 10. Logout, Unlinking, and Revocation

The following actions are not equivalent:

| Action | Scope to Evaluate |
|---|---|
| Log out of application | Local application session |
| Log out of Keycloak | Keycloak session and integrated logout mechanisms |
| Log out at external IdP | Provider-side SSO session per supported capabilities |
| Delete/unlink identity | Relationship and related data in Keycloak per implementation |
| Revoke external token | Token usability at external system per provider policy |
| Revoke external app consent/permissions | Continued credential issuance/usage rights per provider |

Do not assume Keycloak logout revokes all copied external access or refresh tokens. Deleting stored records in Keycloak does not automatically invalidate a token sitting in backend caches or already stolen.

Design must state when to call provider revocation mechanisms if available, when to clear caches, when to prompt users for re-authorization, and how to respond if token compromise is suspected.

When changing config or disabling `Store Tokens`, inspect existing data state per version. Never claim all old tokens are deleted/revoked based solely on a toggle state.

Backups may hold revoked credentials or old relationship records. Restore procedures must address data scrubbing/updating to avoid accidentally reactivating disallowed integrations.

## 11. Multiple IdPs, Multiple Clients, and Multiple Tenants

A user can link multiple IdPs. Each provider has different token types, scopes, and lifecycles. Backends must explicitly know which workflow uses which alias and which target API.

Avoid designs like:

```text
User submits arbitrary providerAlias and targetUrl.
Backend fetches matching token and sends it to that targetUrl.
```

This design can become a token-harvesting or token-leaking tool. Instead, the backend pre-defines a fixed set of operations:

```text
read_schedule
    -> approved provider
    -> configured calendar API
    -> required scopes/audience
    -> user permission checks
```

In multi-tenant environments, verify realm, bearer token issuer, user link, and provider configuration belong to the right tenant. Never use alias or email as sole proof that a request belongs to that tenant.

If sharing a backend, caches must partition accurately by user/realm/provider context—never key caches solely by alias. Cache-key bugs can return someone else's token even when Keycloak's broker endpoint checked permissions properly.

## 12. Example of Restricting Permissions for a Schedule Viewer

The learning portal needs to call a corporate calendar API for instructors linked to IdP `workforce`. Other course-viewing apps have no need to read external tokens.

Design:

1. Register the broker client at the IdP with scopes/audiences covering only the needed calendar API.
2. Enable token storage for this provider after approving storage and lifecycle models.
3. Grant read permissions only to users needing them, and allow only the calendar backend to receive that permission in tokens via proper scope/audience config.
4. Frontend uses sessions and business APIs; never receives tokens carrying external token-reading rights if unnecessary.
5. Backend verifies user can view schedules, fetches token under the exact user context, calls the configured calendar API.
6. Backend returns filtered schedule data, never returning broker token responses.
7. If API rejects external token, backend requests reconnection via supported flows instead of broadening scopes or using someone else's token.
8. When deprovisioning integration, revoke/delete data per policies across Keycloak, backend, and provider.

Another client used by the same user must not receive `broker.read-token` in its access token unless approved. This is an essential test: a user having permission in one workflow should not let every app used by that user read external tokens.

## 13. Testing Authorization and Lifecycle

### Testing Keycloak Permissions

- Approved client with permitted user reads successfully when a valid stored token exists.
- Unpermitted user is denied.
- Unapproved client does not receive read capability in tokens, even for the same user.
- Expired, wrong-issuer, or wrong-audience tokens are rejected per applicable checks.
- A similarly named realm role is not mistaken for valid broker permissions.
- Service accounts cannot arbitrarily fetch a user's external token.

### Testing Providers and Data

- Missing alias, unlinked account, or absent stored token handled cleanly.
- Two providers for the same user do not return mismatched tokens.
- OIDC and SAML are not assumed to share identical response formats.
- Storage/readable configuration changes tested on both new and existing users.
- External API rejects wrong-audience, expired, or revoked tokens; backend does not bypass.

### Testing Application Scope

- Frontend never receives external tokens in responses, URLs, or debug payloads.
- Backend rejects arbitrary target URLs for credential attachment.
- Logs/APM/error trackers contain no tokens or sensitive headers.
- Caches isolate realm/user/provider properly and expire per policy.
- Logout, unlinking, cache clearing, and revocation tested as separate actions.
- Concurrent refreshes and token rotation do not cause improper duplicate credential use.

Record results with Keycloak version, provider, client type, role scope/audience config, and token status. A single successful call using an admin account does not substitute for least-privilege testing with realistic users.

## 14. Diagnosing Common Errors

| Symptom | What to Cross-Check |
|---|---|
| Endpoint reports insufficient permissions | Client role `broker/read-token`, user permissions, client scopes, and audience in actual token |
| User has role yet client still cannot call | Is the role issued in that client's access token; is token right type and unexpired? |
| Retrieved data yet external API returns 401/403 | Token type, issuer, audience, scope, expiration, revocation, and external API business rights |
| Errors with only one provider | Alias, link, Store Tokens, format, and provider behavior |
| Fresh Keycloak token yet external token remains stale | Separate refresh lifecycles and provider storage/update behavior |
| External token still works after logout | Logout and external token revocation are not the same operation |
| Unrelated client can also read | Overbroad role grants, unrestrictive scopes/audiences, or default config |
| One user receives another user's data | Backend session context and cache keys, not just Keycloak endpoints |

Never fix permission errors by mass-granting admin roles or opening all scopes. Identify the failing layer first: broker read permissions, stored data, token lifecycle, or external API authorization.

## 15. Principles to Remember

- Logging in via a broker does not create a need to hand external tokens to applications.
- Storing tokens, letting users read them, and letting clients carry that permission are separate decisions.
- `read-token` is a client role of `broker`; inspect actual tokens, scopes, and audiences.
- Token-reading permission does not narrow external token scopes/audiences or enforce business limits.
- Prefer backends holding credentials and returning business results, keeping external tokens out of browsers when unneeded.
- Keycloak tokens and external tokens have separate refresh and revocation lifecycles.
- Logout, unlinking, purging stored data, and provider revocation must be designed individually.
- Testing unauthorized clients, multiple providers, caches, and logs is mandatory to verify permissions are truly constrained.
