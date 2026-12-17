# Signing Out and Deleting Local Credentials

Signing out of a device application or command-line interface (CLI) involves multiple operations with distinct lifecycles. The application must end the local session, delete tokens and authentication material from device storage, and optionally ask the OpenID Provider (OP) to terminate the SSO session and the authorization server to revoke grants or tokens. **Deleting credentials on the device does not automatically revoke tokens on the server; revoking tokens on the server does not automatically delete local copies on the device.** To complete sign-out properly, handle both sides according to protocol and provider capabilities.

In OAuth 2.0, access tokens authorize calls to resource servers; refresh tokens can obtain new access tokens. In OpenID Connect (OIDC), ID tokens carry authentication information intended for the client. These tokens have different purposes and lifecycles. A CLI may store tokens in an OS keychain, credential manager, or encrypted store; a device app may use OS secure storage. When a user chooses to sign out, the application must identify which credentials belong to the selected account, issuer, client, and tenant so it deletes the exact data.

In module SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC, this lesson focuses on device applications, CLIs, and workloads in general. The principles apply across web, mobile, desktop, terminal, and services, independent of Java, Spring, or any specific framework.

## Sign-Out Has Multiple Scopes

A Logout button or command is often assumed to mean "no longer signed in," yet OAuth/OIDC involves several independent states:

| Scope | State terminated | Responsible component |
| --- | --- | --- |
| Local application session | Login state maintained by the app in memory or its own session store. | App/CLI on the device. |
| Local credentials | Saved access tokens, refresh tokens, ID tokens, caches, and transaction data. | App and the device's secure storage. |
| Grants/tokens at the authorization server | Granted permissions and ability to continue using refresh tokens or access tokens. | Authorization server via revocation or admin policy. |
| SSO session at the OpenID Provider | User's sign-in session at the OP, potentially shared across multiple apps. | OP via RP-Initiated Logout or supported logout mechanisms. |
| Session at the resource server | Local state or cache used by APIs to accept tokens. | Resource server, introspection, denylist, or revocation sync mechanisms. |

These scopes do not automatically terminate together. For example, deleting a token from a CLI stops that CLI from using that copy, yet a refresh token remains valid if someone else copied it. Calling the revocation endpoint can block future token use, yet a token copy still sits on disk until the application deletes it. Signing out of the OP may end a browser SSO session, yet it does not necessarily purge the CLI's token cache or immediately invalidate already-issued JWT access tokens.

Therefore, clearly define the intended user experience:

- **Sign out this CLI/device:** ends the current application session and deletes the account's credentials on this device.
- **Sign out from provider:** asks the OP to terminate the user's SSO session.
- **Revoke access:** revokes grants or tokens issued to the client.
- **Disconnect application:** removes the application connection from the account or tenant management page, typically including revoking granted permissions.

A product may combine these actions under one Logout command, provided it accurately describes the scope performed and handles step-by-step failures.

## Distinguishing Local Logout, OP Logout, and Token Revocation

| Action | Primary effect | What does it NOT guarantee? |
| --- | --- | --- |
| Local logout | Deletes session state and credentials held by the app on the device. | Does not automatically invalidate copied tokens or grants at the authorization server. |
| OIDC RP-Initiated Logout | Asks the OP to end the SSO login session associated with the client. | Does not automatically clear local token caches or guarantee every issued access token immediately becomes invalid. |
| OAuth token revocation | Asks the authorization server to revoke the specified token and may affect other tokens under the same grant per policy. | Does not remove token copies from the device; effectiveness against self-verifying JWTs depends on how the resource server checks revocation. |
| Grant/consent removal | Prevents the client from relying on stored authorization decisions going forward. | Does not necessarily block every in-flight request or every issued JWT immediately. |

Local logout is something the application can proactively execute even offline. OP logout and token revocation require contacting the provider, so they can fail due to being offline, timeouts, or endpoint configuration. The application should end the session and delete local credentials as requested by the user, while clearly reporting if remote revocation could not be confirmed.

## Which Credentials Need to Be Deleted?

A device app or CLI may hold several types of authentication data. Distinguish long-lived credentials from temporary transaction data.

| Data | Role | On sign-out |
| --- | --- | --- |
| Access token | Calls resource servers within granted scope. | Delete from memory, token cache, and secure storage for that account. May send revocation if provider supports and policy requires. |
| Refresh token | Requests new access tokens when current one expires. | Revoke before deleting if remote revocation is needed; then delete all local copies. |
| ID token | Holds OIDC authentication result for the client; usable as `id_token_hint` during logout. | Retain temporarily just long enough to run RP-Initiated Logout if needed, then purge from cache. Never use to call APIs. |
| Session cookie or session handle | Maintains app session or provider session in browser context. | Destroy app-managed cookies/sessions; system browser cookies may lie outside the CLI's control. |
| Token cache and sensitive metadata | Helps the app locate tokens by account, issuer, tenant, resource, and scope. | Delete records bound to the account/session; retain non-sensitive configuration if needed. |
| Authorization code, device code, user code, PKCE verifier, state, nonce | Short-lived data bound to a single login transaction. | Purge immediately when the transaction completes, fails, expires, or is canceled. Never retain as long-lived credentials. |
| Client secret or private key | Authenticates a confidential client or workload. | Routine user logout does not necessarily delete a shared machine identity. Delete/revoke only when the credential belongs to the disconnected account or the client is decommissioned/compromised. |

A public CLI client cannot securely hold a shared client secret embedded in a publicly distributed binary or package. Never treat secrets embedded in desktop/mobile apps as confidential. For M2M workloads, a private key or workload credential may represent service identity; user logout must not wipe a shared service credential without an explicit decommission decision.

## Safe Sign-Out Sequence

A logout workflow can follow this sequence. Exact steps depend on the provider and application type, though the general principle is to use credentials while still needed for remote calls, then delete local copies.

1. **Prevent new requests.** Mark the session as signing out, stop background refreshes, stop starting new authorization transactions, and block token-using operations.
2. **Snapshot needed state in memory.** Identify issuer, client, account, tenant, and refresh/access tokens to revoke. Never write credentials to temp files or logs.
3. **Revoke tokens if possible.** Call the revocation endpoint with the appropriate token; authenticate the client per its registered method. When needed, revoke the refresh token first because it can keep minting new access tokens.
4. **End the OP session if requested.** Use OIDC RP-Initiated Logout with the discovered/verified `end_session_endpoint` and ID token hint if supported by the provider.
5. **Destroy the app session.** Clear session handles, app-managed cookies, in-memory login state, and related subscriptions/background tasks.
6. **Delete local credentials.** Delete token caches, access/refresh/ID tokens, transaction state, PKCE verifiers, device codes, and secret data belonging to the current account from secure storage.
7. **Verify the result.** Confirm the cache holds no remaining credentials for the signed-out account; subsequent API/refresh calls must require re-authentication or be denied per policy.
8. **Report status honestly.** Distinguish "cleared on device," "revocation request sent," and "provider confirmed/applied revocation" where the provider supplies verifiable status.

~~~mermaid
flowchart TD
    A[User selects Logout] --> B[Mark session as closing]
    B --> C[Stop new requests and refreshes]
    C --> D{Tokens to revoke and endpoint supported?}
    D -- Yes --> E[Send revocation request over HTTPS]
    D -- No --> F[Skip remote revocation step]
    E --> G{Need to end SSO session at OP?}
    F --> G
    G -- Yes --> H[RP-Initiated Logout per OP config]
    G -- No --> I[Destroy app session]
    H --> I
    I --> J[Delete token cache and local credentials]
    J --> K[Delete transaction/session data]
    K --> L[Verify cache is clean and report status]
~~~

If the device is offline, remote revocation cannot be confirmed. The application can still delete local credentials immediately. If you need to retry revocation later, store only a token-free task status—or instruct the user to revoke via the account management page; never leave secret tokens sitting in a temporary file just for retries.

## Revoking Tokens via the OAuth Revocation Endpoint

OAuth Token Revocation is defined in RFC 7009. An authorization server may publish its revocation endpoint in metadata or integration documentation. The client sends the token to revoke over HTTPS, accompanied by client authentication if required by its registration method.

Illustrative example:

~~~http
POST /revoke HTTP/1.1
Host: id.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic CLIENT_AUTHENTICATION

token=REFRESH_TOKEN_VALUE&token_type_hint=refresh_token
~~~

Key points to remember:

- The `token` parameter is the credential to revoke; never place tokens in the URL or query string.
- `token_type_hint` is merely a hint of token type, e.g., `refresh_token` or `access_token`; the server must still process the token per its rules.
- Client authentication must match the client type and registered method.
- The endpoint must be called over HTTPS; never log the request body or `Authorization` header.
- Per RFC 7009, a successful response is normally HTTP 200 even if the token was already invalid or unrecognized. Therefore, 200 does not prove the token was active before the call.
- If the token is a refresh token, the authorization server SHOULD revoke access tokens based on the same authorization grant where possible. Actual support and propagation lag depend on implementation.

Revoking the refresh token is usually the priority to prevent the client from obtaining new access tokens. Separate revocation requests for access tokens can be sent if supported by the provider, though you must not assume every provider immediately invalidates every access token.

### JWT Access Tokens and Revocation Latency

A JWT access token can be validated offline by resource servers using signatures and claims. If a resource server does not query token state, already-issued tokens may continue to be accepted until expiration even after the refresh token is revoked. To make revocation take effect rapidly, architectures can use:

- Short access token TTLs.
- Opaque tokens and introspection per RFC 7662.
- Denylists or token/grant state shared across resource servers.
- Revocation events propagated to relevant APIs and caches.
- Sender-constrained tokens like mTLS or DPoP when supported by the provider/resource server.

Each option has trade-offs in latency, availability, and complexity. The design should state the maximum window during which a token could still be accepted after a user logs out or an administrator revokes access.

## Ending SSO Sessions with OIDC RP-Initiated Logout

OIDC RP-Initiated Logout lets a Relying Party (RP)—the OIDC client—request that the OpenID Provider end the user's sign-in session. The OP may advertise `end_session_endpoint` in OpenID Provider metadata. The client must use the endpoint retrieved from a trusted issuer and obey its registration configuration.

A request may contain:

| Parameter | Purpose |
| --- | --- |
| `id_token_hint` | Previously issued ID token helping the OP identify the relevant user/client session. |
| `post_logout_redirect_uri` | Registered URI to which the OP redirects the browser after logout completes. |
| `state` | Client-generated value binding the logout response to the pending transaction. |
| `client_id` | May be used per profile/provider when omitting `id_token_hint` or when required by the provider. |

Illustrative URL example:

~~~text
https://id.example.com/logout?
  id_token_hint=ID_TOKEN_VALUE&
  post_logout_redirect_uri=https%3A%2F%2Fcli.example.com%2Flogout-complete&
  state=RANDOM_LOGOUT_STATE
~~~

This only illustrates parameters; the client should navigate the user-agent to the endpoint as supported by the provider and avoid letting tokens appear in URL history logs. Never construct endpoints by concatenating strings onto the issuer or accept arbitrary logout URLs from untrusted responses.

Key principles:

- `post_logout_redirect_uri` must match a registered URI per provider rules; never accept arbitrary redirect URLs from user input.
- `state` must be random, bound to the transaction, and verified upon callback return.
- `id_token_hint` is sensitive data; use it only in the logout request over HTTPS and never log it.
- If the provider does not support `end_session_endpoint`, the app must still perform local logout and token revocation as possible.
- OP logout may end the provider's SSO session, yet it does not automatically wipe device tokens or guarantee issued access tokens are invalidated right away.

For a CLI using the system browser, the OP session belongs to the browser and may be shared with other applications. The CLI should not wipe all system browser cookies because that affects other apps and typically falls outside the CLI's control. If the user asks for SSO sign-out, launch the registered RP-Initiated Logout flow; if signing out only of the CLI, end the local session and delete the CLI's credentials.

## Handling Errors and Asynchronous States

Logout may span multiple remote requests and local operations. Network connectivity might drop after the authorization server processed revocation yet before the client received the response. Therefore, the client cannot always know with certainty whether a token has been revoked.

| Situation | Handling |
| --- | --- |
| Device offline | Delete local credentials; report that remote revocation could not be confirmed. Guide user to revoke via account page if needed. |
| Revocation endpoint timeout | Do not claim the token was revoked. Never persist tokens in logs or temp files; handle per safe retry policy. |
| Provider returns HTTP 200 | Record that the endpoint responded per protocol; do not infer the token was previously active or that all access tokens are immediately invalid. |
| OP logout unsupported | Local logout still completes; clearly note that the provider SSO session may remain active. |
| Logout callback missing/invalid `state` | Do not trust callback; keep app in locally logged-out state and treat OP outcome as unverified. |
| Token already expired | Still clear token cache; revocation may be unnecessary or provider may return a generic response. |
| Refresh token rotation in progress | Use only the latest successfully saved token; handle old tokens per provider rotation/reuse-detection policy. |
| Secure storage deletion fails | Do not report logout complete; restrict any further operations using remaining tokens, report specific error, and require safe retry. |

A logout operation should track internal states such as `local_cleared`, `revocation_requested`, `provider_logout_completed`, or `remote_status_unknown`. These are app-managed internal states, not standard OAuth claims. Never use a single `logged_out=true` flag to mask incomplete revocation or OP logout.

## Deleting Credentials Safely on Devices

Credentials should be stored in platform-appropriate locations:

| Platform | Preferred storage | Deletion considerations |
| --- | --- | --- |
| Desktop CLI | OS credential manager/keychain or encrypted secret store with restricted access. | Delete only records matching issuer, client, account, and tenant; do not delete other apps' credentials. |
| Mobile | Secure storage backed by Keychain/Keystore or equivalent OS security mechanisms. | Delete key/token entries belonging to the app and account; account for platform backup/sync behavior. |
| Web with backend | Server-side session/token store; browser session cookie. | Destroy server session and clear cookies per domain/path; do not clear only UI state. |
| Container/job | Secret manager, workload identity, or controlled temporary volume. | Remove mounted secrets/caches per workload lifecycle; never bake tokens into images or layers. |
| Shared machine | Credential store separated by OS user and account. | Delete the right profile; ensure subsequent users cannot read the previous user's cache. |

Never store tokens in plaintext inside config files, project directories, source control, shell history, crash dumps, or logs. If a file cache is unavoidable, encrypt with a key protected by the OS keystore, restrict permissions to the right user, and enforce a TTL. Never pass tokens via command-line arguments where they can appear in process lists or OS telemetry.

### Deleting a File Is Not Secure Erasure

On SSDs, journaled filesystems, copy-on-write filesystems, snapshots, backups, or cloud sync, overwriting a file does not guarantee every physical copy disappears. Therefore:

- Avoid creating unnecessary copies of tokens in the first place.
- Encrypt sensitive data at rest; manage keys separately and design for cryptographic key destruction.
- Delete entries/keys in secure storage and clean caches, temporary files, and backups/sync per platform capabilities.
- Never claim "permanently erased everywhere" if you do not control snapshots, backups, and synced copies.
- Prioritize server-side token revocation so any lingering copies lose long-term usefulness.

## Protecting Multi-Account and Multi-Tenant Setups

A CLI may be signed into multiple accounts, issuers, or tenants. Logout commands must allow clear scope selection: the active account, a specific profile, or all accounts managed by the CLI.

Each credential record should be bound to appropriate partitioning keys, for example:

~~~text
issuer + client_id + account_subject + tenant_id + resource
~~~

This is an illustrative partition key. Never use email addresses or display names as unique identifiers because they can change or collide. With OIDC, the `iss` and `sub` pair forms the basis of identity binding; in multi-tenant apps, add tenant context per the provider's model.

When a user chooses "Logout account A," delete only tokens and sessions belonging to account A. Never wipe the entire keychain or account B's cache. When choosing "Logout all accounts," the application can iterate through each grant to request revocation per policy, then delete all credentials managed by the application itself. If an error occurs on one account, report that account individually rather than claiming all were revoked.

## Device Authorization Grant and Temporary Data

Input-constrained devices or CLIs may use the Device Authorization Grant per RFC 8628. In this flow, the device receives `device_code` and `user_code`, and the user completes authentication/consent on another browser or device. These codes are short-lived and used solely for the pending transaction.

- Never store `device_code` or `user_code` in long-term token caches.
- When the user cancels login or the transaction expires, stop polling and delete temporary codes.
- Do not continue polling after receiving `access_denied`, `expired_token`, or an equivalent terminal state.
- Do not treat deleting a local device code as revoking access/refresh tokens already issued after user approval.
- If the flow completed and a refresh token was issued, manage the refresh token as a long-lived credential and revoke/delete it on logout.

`device_code` and `user_code` are not refresh tokens. Clearing a pending transaction only stops the sign-in attempt on the device; if tokens were already issued, handle those tokens separately.

## Handling Refresh Token Rotation During Logout

Some authorization servers rotate refresh tokens: upon each successful refresh, the client receives a new refresh token and the old one is invalidated. If an application retains the stale copy due to non-atomic cache writes, logout may send the wrong token or miss the active one.

Principles:

1. Upon successful refresh, write the new token to secure storage atomically before deleting the old token.
2. Only one process may refresh a given token at a time; prevent races between CLI commands and background tasks.
3. Logout must block new refreshes, wait for or cancel in-flight refreshes by design, and then revoke the latest saved token.
4. If the provider supports token-family/grant revocation, prefer revoking the entire related family/grant.
5. If reuse of an old token is detected, handle per provider policy; the entire token family may be invalidated, requiring re-authentication.

Never retry indefinitely with an old refresh token after rotation. Reuse may be treated as an indicator of token theft and trigger revocation of the entire family.

## CLI Logout: Command Design Example

A CLI can expose clearly scoped commands. The command names below are design examples, not standard OAuth/OIDC commands:

~~~text
tool auth status
tool auth logout
tool auth logout --account account-alias
tool auth logout --all
tool auth disconnect --account account-alias
~~~

Behaviors should be clearly documented:

| Example command | Behavior |
| --- | --- |
| `auth status` | Shows non-sensitive issuer/account/tenant and session status; never prints tokens. |
| `auth logout` | Signs the active account out of the CLI, attempts token revocation per policy, and deletes local credentials. |
| `auth logout --account` | Processes only the selected account. |
| `auth logout --all` | Iterates across CLI-managed accounts, reporting outcomes individually per account. |
| `auth disconnect` | May include revoking grants/consent at the provider and removing the connection; must explain its broader scope compared to local logout. |

Never print tokens in status or logout output. Never ask users to paste refresh tokens into command-line arguments. When confirmation is needed for high-impact actions like disconnecting an entire tenant, require explicit scope confirmation before proceeding.

## Logout Pseudocode Example

The pseudocode below illustrates separating remote actions from local cleanup. Function names and data structures are conceptual, not APIs of a specific framework.

~~~text
function logout(account):
    session = mark_session_closing(account)
    stop_new_api_requests(account)
    stop_background_refresh(account)

    credentials = load_from_secure_store(account)
    remote_revocation = "not_attempted"
    provider_logout = "not_requested"

    if credentials.refresh_token exists:
        remote_revocation = revoke_at_authorization_server(
            credentials.refresh_token
        )

    if user_requested_provider_sso_logout
       and credentials.id_token exists
       and provider_has_end_session_endpoint:
        provider_logout = start_rp_initiated_logout(
            credentials.id_token,
            registered_post_logout_uri,
            transaction_state
        )

    destroy_local_session(session)
    delete_account_token_cache(account)
    delete_account_credentials_from_secure_store(account)
    delete_temporary_authorization_transactions(account)

    verify_no_local_credentials(account)
    return {
        local_cleanup: "completed",
        revocation: remote_revocation,
        provider_logout: provider_logout
    }
~~~

In real implementations, do not keep `credentials` alive in memory longer than necessary; clear references or zero memory according to runtime capabilities. If revocation times out, still proceed with local cleanup per the user's request and report remote status as `unknown`. If OP logout requires an interactive browser, the CLI command can launch the system user-agent and complete the callback; do not assume a background HTTP request can terminate an SSO session across all providers.

## Logging, Auditing, and User Notifications

Logout is a useful security event for investigations, yet logs must never become credential storage.

Log:

- Timestamp and action type: local logout, token revocation request, OP logout, or disconnect.
- Client ID, issuer alias, and minimized or pseudonymized account/tenant ID per policy.
- Per-step outcome: `completed`, `failed`, `unknown`, or `unsupported`.
- Correlation ID and non-sensitive error codes.
- Request origin: user, administrator, policy, or decommission operation.

Do NOT log:

- Access tokens, refresh tokens, ID tokens, or authorization codes.
- Device codes, user codes, PKCE verifiers, private keys, or client secrets.
- Cookies, session credentials, or full request/response bodies containing tokens.

User messages should distinguish outcomes. For example: "Signed out of CLI and deleted credentials on this device. Unable to reach the authorization server to confirm token revocation; you can revoke the application in your account settings." This phrasing is far more accurate than claiming "Completely signed out" when the device is offline.

## Logout and Credential Deletion Test Matrix

| Case | Expected outcome |
| --- | --- |
| Logout while online, valid refresh token | Sends revocation per policy, ends session, and deletes local tokens. |
| Logout while offline | Clears local session/credentials; reports remote revocation could not be confirmed. |
| Revocation endpoint returns 200 | Records response; does not infer all access tokens immediately lost validity. |
| Revocation endpoint times out | Does not claim revocation succeeded; still completes local cleanup per request. |
| OP lacks RP-Initiated Logout support | Local logout still completes; clearly states provider SSO session may persist. |
| Logout callback has wrong `state` | Distrusts callback; refuses arbitrary redirects. |
| Multiple accounts present | Logging out selected account leaves other accounts' tokens untouched. |
| Multiple tenants present | Deletes exact credentials matching tenant/client/issuer context. |
| Refresh token rotation just happened | Revokes the latest token; does not reuse the stale token. |
| Background refresh running | Issues no new tokens once logout begins; handles concurrency races safely. |
| Device flow pending | Stops polling and deletes temporary device/user codes. |
| Disk token cache present | Account cache and secure storage purged; no tokens in logs/history. |
| Shared machine | Other users cannot read the signed-out account's credentials. |
| API receives revoked access token | Resource server enforces designed state/TTL mechanism; behavior matches revocation requirement. |
| Secure storage deletion fails | Reports error; does not claim local cleanup succeeded. |

Testing should cover concurrent requests, timeouts after server processing, abrupt CLI termination, and device reboots. Verify that tokens never appear in process arguments, shell history, crash dumps, or logs.

## Common Design Mistakes

- **Deleting only local tokens and assuming tokens are revoked.** Copied tokens can still be used; send revocation when supported by the provider and required by policy.
- **Revoking only on the server while leaving tokens on the device.** Delete all local copies to prevent apps or other users from continuing to use them.
- **Treating OP logout as token revocation.** Ending an SSO session and revoking tokens are two separate operations.
- **Treating HTTP 200 from revocation as proof the token was active and all tokens immediately expired.** RFC 7009 returns a generic response; evaluate access token revocability based on architecture.
- **Deleting the ID token before sending RP-Initiated Logout.** If `id_token_hint` is needed, keep it in memory just long enough to send over HTTPS, then delete it.
- **Wiping the entire keychain or all browser cookies.** Delete only records belonging to the app/account; avoid affecting other apps' credentials.
- **Storing plaintext tokens in files or shell history.** Use secure storage and avoid command-line arguments and logs.
- **Ignoring refresh token rotation.** Revoke the latest token, handle token families, and prevent refreshes from racing with logout.
- **Failing to distinguish account logout from logout all.** Display scope clearly and delete only the selected credentials.
- **Claiming permanent erasure from all copies.** Backups, snapshots, and sync may keep copies; combine encryption, key management, and server-side revocation.
- **Having the CLI wipe the entire browser's SSO session.** Use the registered OP logout flow if requested by the user; do not wipe shared system browser cookies.

Secure sign-out requires terminating the application session, revoking grants/tokens at the authorization server when possible, and deleting local credentials belonging to the exact account. OIDC logout handles the provider SSO session; OAuth revocation handles tokens/grants; local cleanup removes copies on the device. Separating these three operations, handling network errors honestly, and storing credentials in secure storage ensures the device/CLI cannot continue using old tokens while minimizing impact on other accounts and applications.
