# Connecting Applications via OAuth and Managing Granted Permissions

A development team may connect **Bitbucket Cloud** to a code quality dashboard, issue tracker, pull request (PR) event receiver, code review analytics platform, or internal application. Rather than asking users to hand over their Bitbucket passwords to the application, **OAuth 2.0** allows an app to request scoped access, receive tokens, and call the REST API within the authorized boundaries.

However, OAuth does not mean "the application is completely trusted." An OAuth consumer configured with excessive scopes, a leaked client secret, or an authorized app left unmanaged can expose source code, branches, PRs, webhooks, and workspace data to risk. This lesson walks through **registering an OAuth consumer, connecting an application, scoping permissions minimally, verifying effective permissions, managing access/refresh tokens, and revoking authorizations**.

This lesson belongs to the **Extensions and Integrations** chapter of the **`COLLABORATION_BITBUCKET`** module: learning collaborative development on Bitbucket through workspaces, Git repositories, permissions, branches, PRs, code review, merge checks, Pipelines, webhooks, runners, and security.

> **Scope:** Focuses on **Bitbucket Cloud OAuth 2.0** and REST API 2.0. Do not apply paths or grant flows verbatim to **Bitbucket Data Center**, Jira/Confluence Cloud OAuth, or other products. Domains like `app.example.org`, repository `payments-api`, users, scopes, and callbacks below are illustrative only. Atlassian changed OAuth behavior in **May 2026**; follow current Developer documentation and do not reuse legacy tutorials on implicit/password flows.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **OAuth consumer**, **client ID/key**, **client secret**, **authorization code**, **access token**, **refresh token**, and **user authorization**.
2. Choose **Authorization Code (3-legged OAuth)** when an app acts on behalf of a user, versus **Client Credentials** when an app executes under its own app identity.
3. Register a consumer in a workspace, configure a callback URL, and select minimum scopes.
4. Explain why OAuth scopes **never elevate** the authorizing user's permissions on a repository or workspace.
5. Implement the login/consent flow: redirect the user, receive the code, exchange it for tokens, and call APIs using the Bearer header.
6. Handle **access token expiration, refresh token rotation**, and concurrent refresh requests.
7. Distinguish traditional Bitbucket Cloud OAuth scopes from **granular scopes** used by Atlassian API tokens or Forge.
8. Inspect authorized applications and **revoke App authorization** on a personal account.
9. Administer, rotate secrets for, or **delete an OAuth consumer** upon retirement or incident, understanding the impact on associated tokens.
10. Test permissions, callbacks, 401/403 states, HTTPS, CSRF, logging, and revocation workflows for production integrations.

## 2. OAuth Is Controlled Authorization, Not Password Sharing

Suppose an internal **PR Review Metrics** dashboard needs to list PRs in `acme-engineering/payments-api`. The wrong approach is asking every developer to enter their Bitbucket password into the dashboard and storing it long-term in a database. The OAuth approach:

1. The dashboard registers an **OAuth consumer** in the Bitbucket workspace.
2. The user clicks **Connect Bitbucket**.
3. The browser redirects to Bitbucket's consent page.
4. The user reviews the application and requested permission scope, then approves.
5. Bitbucket returns an **authorization code** to the registered callback.
6. The dashboard backend exchanges the code for an **access token** and **refresh token**.
7. The dashboard calls the Bitbucket REST API with the access token to read PRs within granted access.
8. Users or administrators can disconnect authorization, revoke credentials, or delete the consumer depending on role.

~~~mermaid
sequenceDiagram
    participant U as "User"
    participant A as "PR Review Metrics App"
    participant O as "Bitbucket OAuth"
    participant B as "Bitbucket REST API"
    U->>A: "Connect Bitbucket"
    A-->>U: "Redirect to authorize"
    U->>O: "Sign in and approve permissions"
    O-->>U: "Redirect to callback with code"
    U->>A: "Callback code + state"
    A->>O: "Exchange code for access/refresh token"
    O-->>A: "Tokens"
    A->>B: "GET pullrequests + Bearer access token"
    B-->>A: "PRs per scope/effective permissions"
    A-->>U: "Dashboard results"
~~~

**Critical boundary:** Tokens issued by Bitbucket are not web login passwords. They are still **bearer credentials that can be abused if leaked**, so they must be kept confidential and managed throughout their lifecycle.

## 3. Entities in OAuth

| Term | Where is it created/managed? | Meaning |
| --- | --- | --- |
| **Resource owner** | Bitbucket user in the 3LO flow. | Person approving the app to act within permitted bounds. |
| **OAuth consumer/client** | Workspace Settings → OAuth consumers. | Application identity plus scope/callback configuration. |
| **Client ID / consumer key** | Generated when registering the consumer. | Public app identifier; not a secret by itself. |
| **Client secret** | Provided by Bitbucket when creating the consumer. | Secret authenticating the app at the token endpoint; keep on backend only. |
| **Redirect/callback URL** | Configured on the consumer. | Destination where Bitbucket returns the user after consent. |
| **Authorization code** | Returned to callback in the Authorization Code flow. | Short-lived code exchanged by backend for tokens; not an access token. |
| **Access token** | OAuth token endpoint. | Credential sent to the REST API in the Authorization header. |
| **Refresh token** | Token response when supported by the flow. | Requests a new access token without immediate re-consent. |
| **Scope** | Configured on the consumer. | Restricts which categories of API operations the app may perform. |
| **App authorization/grant** | User consent recorded in Bitbucket. | Permission the user granted the app; revocable. |
| **Repository permissions** | Workspace/project/repository settings. | Underlying user/resource permissions that still constrain API access. |

### 3.1. Two Permission Layers: Scopes and User Permissions

Suppose the dashboard requests the `pullrequest` scope, yet the user lacks access to another private repository. **The `pullrequest` scope does not let the dashboard read private PRs the user cannot see.** Conversely, if a user has repository admin privileges while the consumer only has PR read scope, the dashboard cannot edit branch restrictions.

In the 3LO flow, effective access is generally the **intersection of consumer/token scopes and the authorizing user's permissions**, combined with endpoint policies.

~~~text
Usable permissions = Consumer/token scopes
                   ∩ Authorized identity permissions
                   ∩ Resource/endpoint policies
~~~

This is a mental model, not a literal Bitbucket formula. When verifying exact behavior, check **Scopes** on the REST operation and test with an appropriately permissioned identity.

## 4. When to Use 3LO, Client Credentials, API Tokens, or OIDC?

| Scenario | Suitable mechanism | Why |
| --- | --- | --- |
| Dashboard shows PRs per signed-in user's access | **OAuth Authorization Code (3LO)** | Users consent to the app; results align with each user's permissions. |
| Autonomous backend integration not representing a specific user | **OAuth Client Credentials** if supported by contract | Token represents the app/consumer owner, not individual users. |
| Simple admin scripts or approved personal tools | **Atlassian API token** with appropriate scopes | Avoids interactive 3LO consent, though tied to a personal identity. |
| CI bot needing a single repository without acting for a user | **Repository access token** if endpoint supports it | Narrows blast radius to a single repo/resource. |
| Pipelines needing temporary cloud deployment credentials | **Pipelines OIDC**, not a standard OAuth consumer | CI workload identity verified by resource servers via issuer/audience/subject. |
| New extension on Atlassian Cloud | **Forge authentication model** | Forge is Atlassian's preferred extension platform today. |

**Do not choose Client Credentials just to skip user consent** when the business case genuinely requires per-user authorization. Per changes effective **May 2026**, client-credentials tokens authenticate as **`app_user`**; for consumers owned by personal workspaces, resource access is bounded to the owning workspace. Never assume it acts as a global Bitbucket admin token.

### 4.1. Distinguishing Connect and Forge

Atlassian announced that **Bitbucket Connect** is being phased out; starting **February 2, 2026**, new Connect apps can no longer be registered or installed into workspaces. **Forge** is the preferred platform for new extensions. This lesson still covers **OAuth consumers** because they remain a direct REST integration mechanism used in active systems.

Do not take legacy Connect JWT exchange examples and treat them as the default way to build new integrations. Forge has its own permission/app and managed-auth contracts.

Sources: [Atlassian — OAuth consumer module / Connect lifecycle](https://developer.atlassian.com/cloud/bitbucket/modules/oauth-consumer/) and [Integrating with Bitbucket Cloud](https://developer.atlassian.com/cloud/bitbucket/).

## 5. Registering an OAuth Consumer in a Workspace

Per Bitbucket Cloud documentation:

1. Sign in with an account authorized to manage workspace consumers.
2. Open the target workspace, e.g., `acme-engineering`.
3. Navigate to **Workspace settings → Apps and features → OAuth consumers**.
4. Click **Add consumer**.
5. Enter **Name** (e.g., `PR Review Metrics`) and a clear **Description** stating function and owner.
6. Enter the backend's HTTPS **Callback URL**, e.g., `https://app.example.org/oauth/bitbucket/callback`.
7. Select the **minimum Permissions/Scopes** the consumer needs.
8. Save the configuration, then store the **Key/Client ID** and **Secret** securely.
9. Record an inventory entry: workspace, app owner, callback, scopes, secret location, review date, and revocation procedure.
10. Test with a sandbox workspace/repository before asking production users to grant access.

**Purpose of Description:** helps users understand why the application wants to read repositories or PRs. An app lacking an owner or clear rationale for its scopes should be questioned before granting access.

### 5.1. Callback URL Is a Security Boundary

Example callback:

~~~text
https://app.example.org/oauth/bitbucket/callback
~~~

Principles:
- Use **HTTPS** outside approved local development environments.
- Register an explicit host and path; never allow request callers to supply arbitrary callback URLs.
- Per Bitbucket docs, if a callback is passed in the request it must match under the registered consumer callback rules; the app itself should still enforce an **exact-match allowlist** for redirect targets.
- Prevent **open redirects** from the callback to arbitrary query-parameter URLs.
- Never send authorization codes to analytics URLs, third-party scripts, or unnecessary logs.
- Use a `state` parameter binding the authorization request to the initiating user session.
- For browser/mobile OAuth clients, never embed client secrets in frontend code; use only flows genuinely supported by Bitbucket and current security guidance.

### 5.2. Separating Consumers by Environment

| Consumer | Callback | Suggested scopes | Purpose |
| --- | --- | --- | --- |
| `pr-metrics-test` | `https://staging.app.example.org/oauth/bitbucket/callback` | Read PRs, plus user read if needed. | Development testing. |
| `pr-metrics-prod` | `https://app.example.org/oauth/bitbucket/callback` | Minimum PR read scope. | Production app. |
| `pr-commenter-prod` | Dedicated callback of commenter service. | Scope required for commenting per current API. | Controlled PR commenting. |

Never share one production consumer and secret across developer laptops, staging, and production. If test environments are compromised, only the test consumer should be affected.

Source: [Atlassian — Use OAuth on Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/use-oauth-on-bitbucket-cloud/).

## 6. Choosing Minimum Scopes and Understanding Implications

Bitbucket Cloud uses **traditional OAuth scopes** such as `repository`, `repository:write`, `pullrequest`, `pullrequest:write`, `webhook`, and `pipeline`. These **differ** from granular scopes for API tokens or Forge such as `read:repository:bitbucket` or `read:pullrequest:bitbucket`.

### 6.1. Business Need to OAuth Scope Matrix

| Integration need | Typical OAuth scope | Caveats |
| --- | --- | --- |
| Read source/repo metadata | `repository` | Highly sensitive for private repos; omit if only PRs are needed. |
| Read PR lists and comments/tasks via API | `pullrequest` | Implicitly includes destination repo read per legacy OAuth docs; still bound by user access. |
| Create/merge/decline PRs | `pullrequest:write` | Broad write scope; implies other privileges per OAuth specification. |
| Push code over HTTPS | `repository:write` | Implies `repository`; never grant to read-only dashboards. |
| Repository admin actions | `repository:admin` | Does not implicitly grant source read/write; controls highly sensitive settings. |
| View and manage webhooks | `webhook` plus resource/event scopes when required by API | Can read/configure subscriptions; omit if unused. |
| Read necessary account info | `account` or `email` per endpoint | Personal data; request only required fields. |
| Operate Pipelines | `pipeline` or `pipeline:write` per operation | Omit for PR-only display apps. |
| Manage runners or pipeline variables | Dedicated API scopes | Risks CI secret/infrastructure access; requires special review. |

**Common misconceptions:**
- The **`repository`** scope does not automatically grant access to the **pull requests API**; PRs have their own `pullrequest` scope.
- The **`pullrequest:write`** scope carries modification/merge capabilities not meant for PR-reading integrations.
- The **`repository:admin`** scope is a powerful administrative privilege; unnecessary for cloning.
- The **`webhook`** scope permits inspecting subscriptions, while creating webhooks for specific event types may require **additional matching resource scopes**.
- Missing scopes trigger API errors; never fix them by turning on **all** scopes without review.

Source: [Atlassian Developer — Bitbucket Cloud REST API scopes](https://developer.atlassian.com/cloud/bitbucket/bitbucket-cloud-rest-api-scopes/).

### 6.2. Scopes Are Configured on the Consumer, Not Narrowed Arbitrarily at Token Request

This is a vital distinction in Bitbucket OAuth:
- Scopes are defined on the **OAuth consumer**.
- Passing a `scope` parameter on a single OAuth grant **does not restrict the token to a subset** if the consumer itself is configured with broader scopes.
- Requesting scopes beyond the consumer's config can be rejected by Bitbucket.
- Never write app code assuming "asking only for `pullrequest` this time" constrains a consumer that already holds `repository:admin`.

**Architectural consequence:** To separate a PR-reading app from a webhook-managing app, create **two separate consumers** with distinct scopes rather than one over-privileged consumer relying on login-time `scope` parameters.

### 6.3. Decision Template Before Adding a Scope

Before adding a scope, document:
1. Exact capability users need.
2. Exact REST endpoints to be called.
3. Required scope per endpoint documentation.
4. Blast radius if a token is stolen.
5. Which users can grant consent; should admin accounts be restricted?
6. Review, negative-testing, and rollback plans.

Scopes must track **business needs**, not a wishlist of "might need later."

## 7. Authorization Code Grant: User Grants Consent

### 7.1. Step 1 — Redirecting the User to the Authorize Endpoint

Bitbucket OAuth endpoint:

~~~text
https://bitbucket.org/site/oauth2/authorize
~~~

Example URL (unsubstituted placeholders, do not use literally):

~~~text
https://bitbucket.org/site/oauth2/authorize?client_id=CLIENT_KEY&response_type=code&state=UNGUESSABLE_STATE
~~~

In a real application:
1. The backend generates a high-entropy random `state` bound to the **authenticated user session initiating the connection**.
2. Store `state` in a short-TTL session store marked **single-use**.
3. Build the redirect URL using the configured consumer key.
4. Send the user to Bitbucket to review permissions and approve.
5. Never allow callers to override client ID, redirect destination, or scopes from unvalidated query parameters.

**`state` prevents CSRF/cross-account linking:** a callback from another user's authorization flow must never bind to the current session.

### 7.2. Step 2 — Callback Receiving the Code

Illustrative callback:

~~~text
https://app.example.org/oauth/bitbucket/callback?code=AUTHORIZATION_CODE&state=UNGUESSABLE_STATE
~~~

The backend must:
- Verify `state` belongs to the active user session, is unexpired, and is unused.
- Distinguish successful callbacks from denied/error OAuth callbacks.
- Treat `code` as sensitive; **never log it**.
- Keep `code` out of frontend analytics, query tracking, or external redirects.
- Accept callbacks only on the registered HTTPS endpoint.
- Mark `state` consumed once token exchange completes or on denial.

### 7.3. Step 3 — Exchanging the Code for Tokens on the Backend

Token endpoint:

~~~text
https://bitbucket.org/site/oauth2/access_token
~~~

Per Atlassian docs, the backend sends an **HTTP POST** with client ID/secret client authentication and form body:

~~~http
POST /site/oauth2/access_token HTTP/1.1
Host: bitbucket.org
Authorization: Basic <base64(client_id:client_secret)>
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=AUTHORIZATION_CODE
~~~

This illustrates the **wire format**, not a literal request to copy. Client secrets must stay in the **backend/secret manager**, never in URLs, frontend JavaScript, or mobile apps. Use a trusted OAuth library and pass client credentials through HTTP client mechanisms that do not leak into CLI arguments or debug logs.

Simple `curl` example for learning syntax, never for CI logs:

~~~bash
# OAUTH_CLIENT_ID/OAUTH_CLIENT_SECRET come from a secret manager.
# OAUTH_AUTH_CODE is the code just received at the backend callback.
curl --fail --show-error --silent \
  --request POST \
  --url "https://bitbucket.org/site/oauth2/access_token" \
  --user "$OAUTH_CLIENT_ID:$OAUTH_CLIENT_SECRET" \
  --data-urlencode "grant_type=authorization_code" \
  --data-urlencode "code=$OAUTH_AUTH_CODE"
~~~

**Warning:** `curl --user` can expose credentials in process arguments or observability tools in some environments. This is a syntax example; in production prefer SDKs/HTTP clients that protect secrets, avoid shell tracing, command history, and logging token responses. If CLI usage is unavoidable, run in an isolated runner using a secret file/credential helper and never print responses.

### 7.4. Step 4 — Calling the REST API with Bearer Auth

Once the backend stores the access token securely:

~~~http
GET /2.0/repositories/acme-engineering/payments-api/pullrequests HTTP/1.1
Host: api.bitbucket.org
Authorization: Bearer ACCESS_TOKEN
Accept: application/json
~~~

Or via curl with a token from a credential store:

~~~bash
curl --fail --show-error --silent \
  --request GET \
  --url "https://api.bitbucket.org/2.0/repositories/acme-engineering/payments-api/pullrequests" \
  --header "Authorization: Bearer $OAUTH_ACCESS_TOKEN" \
  --header "Accept: application/json"
~~~

**Current rule as of May 4, 2026:**
- Send OAuth-protected API calls to **`https://api.bitbucket.org`**.
- The access token must be in the **`Authorization: Bearer` header**.
- Never pass OAuth access tokens via URL query parameters or form bodies.
- The two endpoints under `bitbucket.org/site/oauth2/...` remain for **authorization and token exchange**; do not confuse them with the REST API hostname.

Sources: [Atlassian Developer — Authentication methods](https://developer.atlassian.com/cloud/bitbucket/rest/) and [OAuth & API authentication changes 2026](https://community.developer.atlassian.com/t/oauth-2-0-and-api-authentication-changes-for-bitbucket-cloud/99003).

## 8. Token Lifecycle: Expiration and Refresh Token Rotation

### 8.1. Short-Lived Access Tokens

Per updated Bitbucket Cloud REST API Developer documentation, OAuth access tokens typically **expire after about one hour**. Upon expiration, the REST API may return `401 Unauthorized`. Do not hardcode stale "two hours" values from un-updated support pages. Always read `expires_in` from the token response and subtract a safety margin before expiry.

Abbreviated response example:

~~~json
{
  "access_token": "ACCESS_TOKEN_PLACEHOLDER",
  "token_type": "bearer",
  "expires_in": 3600,
  "refresh_token": "REFRESH_TOKEN_PLACEHOLDER",
  "scope": "pullrequest"
}
~~~

This illustrates structure only, not real tokens. **Do not rely on decoding the access token to read the `scope` claim as a stable contract.** On **December 10, 2026**, Atlassian announced that how scopes are represented in tokens may change and may become an opaque claim; to verify permissions, use Atlassian-supported introspection/metadata APIs or handle endpoint responses rather than parsing undocumented token layouts.

### 8.2. Refresh Tokens Must Also Be Managed as Secrets

The token endpoint accepts:

~~~http
POST /site/oauth2/access_token HTTP/1.1
Host: bitbucket.org
Authorization: Basic <base64(client_id:client_secret)>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=REFRESH_TOKEN
~~~

Key documented rules:
- The `authorization_code` grant response normally includes a refresh token.
- When using a refresh token to obtain a new access token, Bitbucket issues a **new refresh token**.
- The old refresh token expires shortly thereafter and **should not be reused**.
- Refresh tokens **unused for three months** may expire, requiring the user to repeat the authorization flow.
- `client_credentials` after the May 2026 changes **does not issue a refresh token**; request a new access token via client credentials on expiry.

### 8.3. Preventing Concurrent Refresh Races

A classic bug:

~~~text
10:00 User dashboard sees access token nearing expiration.
10:01 Worker A uses refresh_token_1 --> gets access_token_2 + refresh_token_2.
10:01 Worker B also uses refresh_token_1 --> may fail due to rotation.
10:02 Worker A writes new tokens; Worker B overwrites with stale state or loops errors.
~~~

Proper design:
1. Store tokens keyed by **user connection ID + consumer**, encrypted at rest.
2. Allow only **one refresh operation** per connection at a time (lock/single-flight).
3. Persist the **new access token and new refresh token atomically**.
4. Use versioning/compare-and-swap so stale workers cannot overwrite newer tokens.
5. If another worker already stored fresh tokens, adopt them instead of retrying with the old refresh token.
6. If refresh fails due to revocation/expiration, mark the connection **re-authorize required** rather than looping indefinitely.
7. Never store refresh tokens in browser localStorage, logs, traces, or CI artifacts.

### 8.4. Controlled Handling of 401/403

| Error | Possible cause | Handling |
| --- | --- | --- |
| **401** after some time | Access token expired. | Refresh once per flow, save rotated tokens, retry safe GET. |
| **401** after refresh | Refresh token expired, grant revoked, or invalid token. | Stop retrying; prompt user to reconnect. |
| **403** reading private repo | User lacks repo permission or consumer lacks scope. | Verify user permissions and consumer scopes; never auto-escalate to admin. |
| **403** creating/merging PR | App only has read scopes or branch/merge checks block it. | Check API scopes and merge policy; never bypass. |
| **400 invalid_grant** | Code reused/expired, stale refresh token, or mismatched callback/flow. | Start fresh flow; check clocks, state, storage, and rotation. |
| **429** | Resource/client/user quota exceeded. | Backoff with jitter, reduce polling, cache, use webhooks. |
| **5xx/timeout** | Network/server outage. | Bounded retry for safe requests; reconcile writes. |

**Do not refresh on every 403.** If repo permissions were revoked or scopes are missing, getting a new access token from the same consumer will not magically grant that access.

## 9. Client Credentials Grant Does Not Replace User Consent

The Client Credentials Grant obtains tokens for the application/consumer itself, **not representing an interactive end user**.

Illustrative request:

~~~http
POST /site/oauth2/access_token HTTP/1.1
Host: bitbucket.org
Authorization: Basic <base64(client_id:client_secret)>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials
~~~

Fictitious example:
- A workspace-approved backend integration needs to sync metadata on a schedule.
- The consumer has sufficient scopes and a verified owner.
- The app requests a token as needed, calls the API, and requests a fresh token upon expiration.
- Never use this grant to impersonate a user clicking an approval button.

Changes effective May 2026:
- Tokens from **client_credentials** do not include a **refresh token**.
- API calls execute as **`app_user`** rather than assuming a natural user.
- For consumers under a **personal workspace**, access is restricted to data within the owning workspace.
- OAuth access tokens still must be sent via Bearer header to `api.bitbucket.org`.

Verify actual `app_user`/consumer permissions on repositories, workspaces, and endpoints. **Never assume an OAuth consumer automatically accesses every workspace's resources** just by existing.

## 10. Viewing and Revoking User-Granted App Authorizations

A commonly overlooked risk: users authorized apps for past projects, and those apps remain active in their authorization list even though no one monitors them.

### 10.1. Users Managing App Authorizations

Per Bitbucket Cloud docs:
1. Sign in at `https://bitbucket.org` with the exact account that granted access.
2. Open **Personal Bitbucket Settings** (menu placement may evolve over time).
3. Select **App authorizations**.
4. Review the names of authorized applications.
5. Verify each app's owner, purpose, and displayed scopes/permissions.
6. For any unneeded or unrecognized app, click **Revoke**.
7. Confirm revocation, then verify the app can no longer access resources with that grant.
8. If the app supports a critical workflow, notify its owner to handle reconnection if needed.

Direct URL published by Atlassian:

~~~text
https://bitbucket.org/account/settings/app-authorizations/
~~~

**Revoke App authorization** is a **user-level** action on their own grant. It does not let a user delete the consumer from a workspace or revoke other users' tokens.

Source: [Atlassian — Revoke App Authorization from a Bitbucket Account](https://support.atlassian.com/bitbucket-cloud/kb/revoke-app-authorization-from-a-bitbucket-account/).

### 10.2. Signs That Revocation Is Needed

- The app is unused or the project was decommissioned.
- No app owner or vendor can be identified.
- The app requests repository admin/write, while the current workflow only needs read.
- Suspected leak of client secret or refresh token.
- The user no longer wants the app acting on their behalf.
- An app changed operator/domain or data policy without re-review.
- Unusual API calls, PR comments, or unexpected webhooks linked to the app.

Do not wait for an incident to audit granted permissions. Maintain a **periodic inventory** of active connections.

## 11. Administering OAuth Consumers at the Workspace Level

Users revoke personal grants; **authorized workspace admins/owners** manage workspace consumers.

### 11.1. Inventorying Existing Consumers

Under **Workspace settings → Apps and features → OAuth consumers**, track for each consumer:

| Inventory field | Example | Purpose |
| --- | --- | --- |
| Consumer name | `pr-review-metrics-prod` | Identify the owner easily. |
| Workspace | `acme-engineering` | Confirm consumer creation scope. |
| App owner | Platform Integrations | Technical accountable party. |
| Business owner | Engineering Productivity | Confirms ongoing business need. |
| Callback | `https://app.example.org/oauth/bitbucket/callback` | Prevents redirects to unknown hosts. |
| OAuth scopes | `pullrequest` | Evaluates least privilege. |
| Storage/rotation owner | Secret manager, integration team | Tracks client secret custody. |
| Users/connections | Per approved internal list | Estimates impact of changes. |
| Function | PR reading dashboard | Maps scopes to purpose. |
| Review date | Per internal schedule | Ensures timely audits and revocation. |

**Never store client secrets in the inventory table.** Record only the secret path/location, rotation/expiry metadata, and responsible owner.

### 11.2. Changing Scopes or Consumer Config Is a Security Change

When an app requests adding `repository:write` or `webhook`:
1. The change request specifies exact endpoints and justification.
2. Assess which users granted consent and which resources could be affected.
3. Consider creating a **new least-privilege consumer** dedicated solely to the new capability.
4. Test in a staging/sandbox repository.
5. Verify whether consent/reauthorization is required under actual Bitbucket behavior.
6. Record the PR/changelog, approver, rollback plan, and next review date.
7. Never "enable all scopes to stop 403 errors."

If one consumer is shared across multiple apps, adding a scope for one feature **expands privileges for every other feature** sharing that consumer. This is why separating consumers by purpose and trust level is best practice.

### 11.3. Deleting an OAuth Consumer on Retirement

Atlassian docs:
1. Open the workspace where the consumer was created.
2. Go to **Workspace settings → OAuth consumers**.
3. Locate the target consumer.
4. Choose **Delete** from the actions menu and confirm.

**Deleting a consumer also invalidates tokens associated with that consumer.** Consequently, all user integrations/app workflows using that consumer lose access. Before deleting:
- Verify whether the consumer is still active in production.
- Notify owners/teams beforehand per policy.
- Check that no other consumer ambiguously shares secrets or callbacks.
- If credential compromise is suspected, prioritize security response over routine change windows.
- Retain an audit log of who deleted it, when, and which connections must be rebuilt.

Source: [Atlassian — Use OAuth on Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/use-oauth-on-bitbucket-cloud/).

## 12. Distinguishing Three Revocation Actions

| Action | Who performs it? | Blast radius | When to use |
| --- | --- | --- | --- |
| **Revoke App authorization** | User in Personal Bitbucket Settings. | Revokes that user's consent for the app. | User withdraws consent or wants a clean reconnect. |
| **Rotate client secret/consumer credential** | Consumer admin via supported UI/process. | Replaces backend client secret; breaks legacy callers until updated. | Leaked secret, scheduled rotation, owner handoff. |
| **Delete OAuth consumer** | Authorized workspace admin. | Terminates the consumer and all linked tokens. | App retired or severe incident. |

Additionally, **repository/project/workspace access tokens** are a **different** credential type from OAuth consumers, with their own **Access tokens → Revoke** page at each resource level. **Personal Atlassian API tokens** also have their own management page in Atlassian Account. Do not confuse the four systems.

### 12.1. Revoking a Grant Does Not Erase Previously Copied Data

If an app already used read access to pull source code, PR metadata, or account info, revoking **prevents future authorized calls per enforcement rules**, but it does not automatically erase data the app already saved in its database or exported externally. During offboarding:
- Require the app to purge/expire cached data per policy.
- Revoke any webhooks and secondary credentials created.
- Audit repository permissions and deploy keys if the app ever modified them.
- Review write actions taken: comments, PRs, webhooks, pipelines, etc.
- Audit logs and data retained by third-party vendors.

## 13. Webhooks and OAuth Are Two Separate Mechanisms

An integration can simultaneously read PRs via OAuth and receive events via webhooks:
- **OAuth:** the app calls the **Bitbucket REST API**; requires proper tokens/scopes/permissions.
- **Webhook:** Bitbucket sends events **to the app's endpoint**; the receiver must validate events, origin, and secrets/signatures as supported.

Dashboard example:
1. User grants `pullrequest` via OAuth so the dashboard can read data.
2. Repo admin configures a PR-created/updated webhook pointing to the receiver.
3. Webhook wakes up a processing queue.
4. Worker uses a valid access token to GET PR details as needed.
5. Once the user revokes authorization, the worker must stop calling APIs on their behalf.
6. When retiring the entire integration, clean up leftover webhook configs too.

**Do not assume revoking an OAuth token automatically deletes webhooks** created in the past. Webhook subscriptions are independent resources; review and remove them via authorized UI/API when no longer needed.

### 13.1. Webhook Scope Must Be Evaluated Separately

The `webhook` scope allows viewing/configuring subscriptions; creating webhooks for repo/issue tracker events can also require corresponding resource scopes. Never request `webhook` for a dashboard that only GETs PRs if the app does not actually manage subscriptions.

### 13.2. Reducing Polling and Rate Limits

Webhooks help apps avoid constant polling. Since webhooks can redeliver events on errors, receivers should:
- Verify origin/signatures per the webhook contract.
- Store event IDs or deduplication markers to prevent duplicate processing.
- Dispatch processing through a queue.
- Rate-limit API calls per credential/resource.
- Retry safe GETs with backoff and jitter on 429/5xx.
- Never trigger PR write/merge actions without explicit business policies.

## 14. OAuth Does Not Replace PR, Merge, or Pipeline Permissions

| Layer | What it controls | What OAuth does not replace |
| --- | --- | --- |
| **Consumer scopes** | Which API groups the app can invoke. | Actual repo/PR permissions. |
| **User grant** | That the user allowed the app to act. | Whether the app should stay active forever. |
| **Repository permission** | Whether the user/app can read/write a repo. | Token least privilege. |
| **Branch restrictions** | Who may push/merge to a branch. | OAuth cannot bypass protected branches. |
| **Merge checks** | Builds, approvals, tasks, and merge policies. | Write scope does not imply permission to merge. |
| **Pipelines permissions** | Who may trigger/edit CI and deployments. | A client secret is not a deployment approval. |
| **Runner/secret isolation** | Where scripts run and what resources they touch. | OAuth scopes do not sandbox untrusted code. |
| **Webhook validation** | Proves an inbound event came from the right source. | OAuth tokens do not verify inbound events. |

**Wrong assumption:** "The consumer has `pullrequest:write`, so the bot can merge any PR even on a protected branch." In reality, the API still enforces permissions, branch restrictions, and merge policies. Never use admin consumers or admin users just to bypass quality gates.

## 15. Protecting Client Secrets, Tokens, and Callbacks

### 15.1. Risk Surfaces

| Component | Risk | Mitigation |
| --- | --- | --- |
| **Client secret** | Committed to Git, frontend bundles, or CI logs. | Keep only in backend/secret manager, rotate, and audit. |
| **Authorization code** | Leaked via callback/query logs or open redirects. | HTTPS, `state`, TTL, single-use, never log codes. |
| **Access token** | Abused to call APIs if exposed. | Bearer header, server-side storage, HTTPS, short lifetime. |
| **Refresh token** | Grants persistent access if stolen. | Encryption at rest, atomic rotation, single-flight locking. |
| **Callback URL** | Redirecting to untrusted websites. | Strict host/path allowlist, prevent open redirects. |
| **Scopes** | Overly broad admin/merge/write privileges. | Separate consumers, scope reviews, negative tests. |
| **Runners** | PR scripts reading host env vars or saved secrets. | Isolate trust zones; never expose OAuth secrets to untrusted PRs. |
| **Webhook receiver** | Spoofed events triggering privileged actions. | Validate origin/signatures; authorize downstream actions. |
| **Token responses/logs** | Access/refresh tokens printed to stdout. | Redact, disable shell tracing, never log HTTP auth bodies. |
| **Cached data** | Repo data lingering after revocation. | TTLs, deletion policies, and offboarding checklists. |

### 15.2. Protecting Sessions and `state`

On the backend:
- Bind every OAuth request to an authenticated user session.
- Generate unpredictable random `state` with short TTL and **single-use** enforcement.
- Validate that callbacks match the initiated flow; never bind user A's token to user B's account.
- Never rely on `Referer` or display names to authenticate callbacks.
- On logout or disconnect, delete local session/token records and handle revocation appropriately.
- If a framework supports PKCE with a **specific Bitbucket flow**, follow provider docs; **do not assume** Bitbucket consumers support every OAuth extension automatically.
- Use confidential backend clients whenever client secrets exist; never embed secrets in browser/mobile apps.

### 15.3. Watch Out for Redirects and Hostnames When Sending Bearer Headers

When an HTTP client follows redirects automatically, **never forward the Authorization header to hostnames outside an allowlist**. The default Bitbucket Cloud REST host is `api.bitbucket.org`; if using an internal proxy, audit trust and network boundaries explicitly, and never extract arbitrary URLs from webhook payloads to send tokens to.

## 16. Data Design for Managing Granted Permissions

Internal applications should store sufficient connection metadata for governance instead of dumping raw tokens and forgetting them.

Illustrative **logical schema** (not a Bitbucket-generated table or JSON):

~~~json
{
  "connection_id": "conn-payments-user-042",
  "consumer_name": "pr-review-metrics-prod",
  "bitbucket_workspace": "acme-engineering",
  "bitbucket_user_id": "example-stable-id",
  "granted_scopes": ["pullrequest"],
  "status": "active",
  "last_successful_api_call": "2026-12-15T03:00:00Z",
  "access_token_secret_ref": "vault/bitbucket/connections/042/access",
  "refresh_token_secret_ref": "vault/bitbucket/connections/042/refresh",
  "review_owner": "engineering-productivity"
}
~~~

**Note:** `granted_scopes` is metadata recorded/verified by the integration per token/grant documentation, not blindly parsed from guessed JWT structures. Never store raw access/refresh tokens directly inside metadata tables. Store **secret references**, encrypt at rest, and apply separate ACLs.

### 16.1. Connection States

| State | Meaning | Action |
| --- | --- | --- |
| `pending_authorization` | User has not finished the flow or callback invalid. | Purge state after TTL expires. |
| `active` | Token valid and usable. | Monitor last-used timestamp and scope. |
| `refreshing` | A worker is rotating the refresh token. | Lock/single-flight; forbid parallel refreshes. |
| `reauthorization_required` | Refresh/grant expired or user revoked. | Halt API calls and prompt user to reconnect. |
| `revoked` | Connection revoked or user disconnected. | Wipe local credentials; purge cached data per policy. |
| `retired` | Application decommissioned. | Revoke grants/consumer per authority, clean data, and audit. |

These states are a **recommended application model**, not official Bitbucket OAuth API states.

## 17. Practice Exercise: PR Review Metrics Application

### 17.1. Context

The Payments team needs a dashboard reading PRs in `acme-engineering/payments-api`, charting review times, and alerting on PRs awaiting reviewers. The dashboard **must not merge, push, delete repositories, or manage webhooks**. The team wants users to be able to disconnect themselves.

### 17.2. Implementation Requirements

1. Select Bitbucket Cloud and **OAuth Authorization Code (3LO)**; explain why client credentials are inappropriate here.
2. Identify needed read endpoints and the **`pullrequest`** scope; omit `pullrequest:write` and `repository:admin`.
3. Register a test consumer in a test workspace with an approved HTTPS callback.
4. Store the client secret in a secret manager; keep it out of frontend/README/Git.
5. Build a **Connect Bitbucket** flow with random, short-TTL, single-use `state`.
6. Sign in with a test user having repo read access and approve the grant.
7. On the backend, exchange the authorization code for access/refresh tokens; ensure logs redact tokens.
8. GET the PR list with a Bearer header at `api.bitbucket.org/2.0`.
9. Test a user lacking repo permission: verify `pullrequest` scope alone cannot read a private repo.
10. Attempt a write action in the test environment to confirm the read-only app cannot merge/push.
11. Test access token expiry and refresh token rotation with concurrency locking.
12. Build a **Disconnect** feature: stop API calls, delete local tokens, and guide the user to revoke under App authorizations.
13. After revocation, verify the app loses access and enters a reauthorization-required state.
14. Verify that an admin deleting the consumer in the **test** workspace invalidates all linked connections.
15. If webhooks are used, inspect leftover webhooks independently of OAuth revocation.
16. Create a consumer/grant inventory listing owner, scopes, callback, last-used date, and review cadence.
17. Submit a report covering the OAuth flow, test results, secret policy, and incident plan.

### 17.3. Test Matrix

| Case | Scenario | Expected outcome |
| --- | --- | --- |
| **T1** | User has repo Read, consumer has `pullrequest` | Can GET PRs within user permissions. |
| **T2** | User lacks access to private repo | Cannot read PRs via consumer scope alone. |
| **T3** | Read-only PR consumer attempts PR merge | Insufficient scope/permission; rejected. |
| **T4** | Callback carries invalid `state` | Backend rejects without saving tokens. |
| **T5** | Callback tries redirecting to external domain | Blocked by allowlist/URL validation. |
| **T6** | Reused or expired authorization code | Token exchange fails; fresh flow required. |
| **T7** | Access token expired | Refreshes once; uses new token for GET. |
| **T8** | Two workers refresh concurrently | Only one real refresh runs; new refresh token not overwritten. |
| **T9** | Refresh token expired/revoked | Retries stop; user prompted to re-authorize. |
| **T10** | User revokes in App authorizations | Connection loses access; app handles disconnect cleanly. |
| **T11** | Admin deletes test consumer | Consumer-linked tokens invalidated; affected users logged. |
| **T12** | App has `pullrequest` and attempts to create webhook | Lacks webhook scope/endpoint requirements; do not blindly escalate. |
| **T13** | Client sends access token in query string | Violates current API rules; switch to Bearer header. |
| **T14** | Client Credentials expects a refresh token | Do not expect refresh tokens in this flow after 2026 changes. |
| **T15** | Callback/token appears in job logs | Fails security check; redact and rotate secret if needed. |
| **T16** | App revoked while webhook still fires | Inspect and clean up webhook subscription separately. |

**Important:** Run negative tests only against **approved test repos/consumers**. Never attempt test merges or webhook edits on production repositories to demonstrate permission errors.

## 18. Diagnosing Common Errors

| Symptom | Likely cause | Remediation |
| --- | --- | --- |
| Authorize page fails to open | Wrong client ID, consumer/callback, or URL. | Check consumer settings and endpoint. |
| Redirects to unexpected URL | Bad callback or open redirect in app. | Lock HTTPS callback, allowlist host/path, validate `state`. |
| Callback lacks `code` | User denied consent or authorization error. | Handle error response; never assume success. |
| Callback reports invalid state | State reused, expired TTL, or wrong browser session. | Restart flow; never disable state validation. |
| Token exchange returns `invalid_grant` | Bad/expired/reused code or stale refresh token. | Check callback, rotation, clocks. |
| Token exchange returns `invalid_client` | Wrong consumer key/secret or client auth failure. | Check secret store and rotation; never log secret. |
| GET API returns 401 | Expired/revoked token, missing Bearer, or wrong host. | Refresh once validly or prompt reauthorization. |
| GET PR returns 403 | Consumer lacks `pullrequest` or user lacks repo permission. | Check scopes and user permissions; don't escalate to admin. |
| Client calls `bitbucket.org` for Bearer REST API | Non-compliant with post-May 4, 2026 OAuth API rules. | Call `api.bitbucket.org` with Bearer header. |
| App requests fewer scopes at token exchange yet retains broad access | Consumer scopes are fixed. | Create a least-privilege consumer or trim consumer scopes after review. |
| Client Credentials lacks refresh token | May 2026 platform change. | Request a fresh access token via client credentials when needed. |
| Refresh fails with multiple workers | Reused already-rotated refresh token. | Single-flight lock / atomic storage update. |
| User revoked yet app still shows old data | App cached data locally; token no longer needed to view cache. | Expire/purge cache per retention/deletion policy and update UI. |
| App authorizations does not list expected consumer | Wrong account/flow, user hasn't consented, or client credentials. | Check exact user and 3LO vs. app-user flow. |
| Deleting consumer breaks multiple dashboards | Consumer shared across integrations. | Track owners/dependencies and separate consumers by purpose. |
| Access token `scope` claim differs from old docs | OAuth token layout unstable per Dec 10, 2026 changelog. | Do not parse JWTs manually; use Atlassian-supported permission checks. |
| 429 due to polling | Too many API calls on one OAuth consumer. | Use webhooks, pagination, caching, backoff, lower concurrency. |

**Diagnostic order:** right provider/consumer → callback/state → code exchange → access/refresh tokens → Bearer header/host → scopes → user permissions → branch/PR policies → app grant/revocation → logs/audit.

## 19. Security Checklist Before Releasing an Integration

**Consumers and Permissions**
- [ ] Confirmed whether the app uses 3LO, client credentials, or Forge.
- [ ] Consumer has owner, purpose, HTTPS callback, and environment isolation.
- [ ] Scopes match required API operations; no `repository:admin`/write for read-only apps.
- [ ] Aware that scopes live on the consumer and aren't narrowed by token requests.
- [ ] Not confusing OAuth scopes with API token/Forge granular scopes.
- [ ] Verified user permissions across individual private repositories.

**Authorization Flow**
- [ ] Authorization Code flow used for end-user consent.
- [ ] CSRF-preventing `state` with TTL and single-use enforced.
- [ ] HTTPS callback validated with zero open redirects.
- [ ] Client secret kept strictly in backend/secret manager.
- [ ] Deprecated implicit/password flows avoided.
- [ ] REST API always receives Bearer header at `api.bitbucket.org`, never via URL/body.

**Token Lifecycle**
- [ ] Access token expiry tracked via `expires_in`.
- [ ] Refresh tokens rotated, stored atomically, and guarded against concurrent refreshes.
- [ ] Client credentials not expected to return refresh tokens.
- [ ] 401/403/429 classified with bounded retries.
- [ ] Access token `scope` claim not parsed as a stable schema.
- [ ] Tokens/codes/secrets absent from logs, browser storage, caches, and artifacts.

**Managing Granted Permissions**
- [ ] Users instructed how to inspect App authorizations and Revoke.
- [ ] Disconnect feature wipes local credentials and manages cached data.
- [ ] Workspace admins periodically inventory consumers, scopes, and owners.
- [ ] Aware that deleting a consumer revokes tokens for all linked users.
- [ ] Procedures exist for leaked client secrets, rotation, and revocation.
- [ ] On integration retirement, webhooks and auxiliary credentials handled separately.

**Operations and Testing**
- [ ] Tested users with and without repo permissions.
- [ ] Tested read-only scopes cannot merge/push.
- [ ] Tested invalid callback `state` and disallowed redirects.
- [ ] Tested token expiry, refresh rotation, revocation, and consumer deletion in test env.
- [ ] Audit logs, incident response, and owner handoff process established.
- [ ] Untrusted PRs/runs blocked from self-hosted runners holding production OAuth secrets.
- [ ] Merge checks, branch restrictions, and permissions verified independently.

## 20. Official References

1. [Atlassian Developer — Bitbucket Cloud REST API authentication and OAuth 2.0](https://developer.atlassian.com/cloud/bitbucket/rest/) — authorization code, client credentials, token rotation, access token lifetime, and Bearer rules at `api.bitbucket.org`.
2. [Atlassian Support — Use OAuth on Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/use-oauth-on-bitbucket-cloud/) — creating/deleting workspace OAuth consumers, callback URLs, and scope setup. **Note:** older details on implicit flow/token lifetime no longer match the 2026 Developer reference; prioritize updated Developer docs.
3. [Atlassian Developer — Scopes for the Bitbucket Cloud REST API](https://developer.atlassian.com/cloud/bitbucket/bitbucket-cloud-rest-api-scopes/) — `repository`, `pullrequest`, `webhook`, `pipeline`, and scope implications.
4. [Atlassian Support — Revoke App Authorization from a Bitbucket Account](https://support.atlassian.com/bitbucket-cloud/kb/revoke-app-authorization-from-a-bitbucket-account/) — how users revoke access under `App authorizations`.
5. [Atlassian Developer — Bitbucket Cloud changelog](https://developer.atlassian.com/cloud/bitbucket/changelog/) — Dec 10, 2026 update regarding `scope` claim/token format; do not treat unpublished layouts as contracts.
6. [Atlassian Developer Community — OAuth 2.0 and API authentication changes for Bitbucket Cloud](https://community.developer.atlassian.com/t/oauth-2-0-and-api-authentication-changes-for-bitbucket-cloud/99003) — requirements effective May 4, 2026, `app_user` client credentials, refresh rotation, and header-based access tokens.
7. [Atlassian Developer — OAuth consumer / Connect lifecycle](https://developer.atlassian.com/cloud/bitbucket/modules/oauth-consumer/) — Connect/Forge lifecycle, callbacks, and consumers.
8. [Atlassian Support — Integrate another application through OAuth](https://support.atlassian.com/bitbucket-cloud/docs/integrate-another-application-through-oauth/) — apps connecting via workspace consumers.
9. [Atlassian Support — Bitbucket Cloud apps overview](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-cloud-apps-overview/) — distinguishing app installation scopes from OAuth consumer permissions.
10. [Atlassian Developer — Integrating with Bitbucket Cloud](https://developer.atlassian.com/cloud/bitbucket/) — Forge, 3LO OAuth, extension ecosystem, and security.

## 21. Key Takeaways

**Connecting apps to Bitbucket via OAuth is controlled delegation, not account sharing.** Applications register an OAuth consumer with an HTTPS callback and minimum scopes; users approve the Authorization Code flow; backends exchange codes for tokens and send **Bearer access tokens to `api.bitbucket.org`**. Scopes live on the **consumer**, cannot be narrowed per token request, and never exceed the user's real permissions on repositories/PRs. Access tokens are short-lived, and refresh tokens must **rotate, stay confidential, and handle concurrency safely**. Users revoke consent in **App authorizations**; workspace admins can **delete consumers**, invalidating associated tokens. When retiring an app, clean up caches, webhooks, auxiliary credentials, and permission inventories. Finally, guard Git branches, reviews, merge checks, runners, and CI secrets as separate control layers: a valid OAuth token does not prove a change or deployment is approved.
