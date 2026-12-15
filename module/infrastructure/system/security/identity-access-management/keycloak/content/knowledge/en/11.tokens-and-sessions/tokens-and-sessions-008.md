# Offline Access, Offline Tokens, and Protection Responsibilities

Offline access allows a client to keep requesting tokens under an offline policy after the user's interactive online session is no longer in use. This capability is useful for synchronization, processing authorized work, and tasks that must continue when the user does not have the application open.

In Keycloak, an offline token is a type of refresh credential bound to an offline session. It is not a forever-usable access token, does not mean the application works without network access, and must not be treated like an ordinary UI preference.

This lesson belongs to the **Tokens and Sessions** chapter, focusing on issuing, using, protecting, and revoking offline access in a centralized identity platform. The content applies across applications and services, independent of programming language or security framework.

## 1. What Does "Offline" Mean in This Context?

The word `offline` indicates that the client can continue operating under a delegation that does not depend entirely on the user's normal interactive online session.

It does not mean:

- No connection to Keycloak is needed to request new access tokens.
- Signature/audience verification can be skipped at APIs.
- The user granted all permissions to the client.
- Tokens never expire or cannot be revoked.
- The app can read all data cached on a device without network connectivity.

For example, a service authorized by a student to sync class schedules may need to fetch an access token overnight. Using offline access, it still calls the token endpoint when needing a new token and operates only within granted permissions.

## 2. How Offline Tokens Differ from Access Tokens and Normal Refresh Tokens

| Component | Purpose | Lifecycle to inspect |
|---|---|---|
| Access token | Call APIs within permitted scope | Token lifetime, audience, permissions, and resource revocation mechanisms |
| Online refresh token | Request new tokens under normal session/flow | SSO/client session and related refresh policy |
| Offline token | Request new tokens under offline session | Offline session idle/max, client, status, and revocation policy |

Offline tokens are used with the refresh grant. In protocol responses, they typically appear in the `refresh_token` field, not a mandatory field named `offline_token`.

```json
{
  "access_token": "<short-lived-access-token>",
  "token_type": "Bearer",
  "expires_in": 300,
  "refresh_token": "<offline-refresh-token>",
  "scope": "openid offline_access"
}
```

This is an illustrative shape. Actual values and fields depend on flow/configuration. Never infer that an offline token lives forever solely from refresh expiration metadata; server-side session limits must still be checked.

## 3. Relationship to Offline Sessions

Keycloak manages offline state per user and client to support offline access. Distinguish this from online SSO/client sessions:

```text
User identity
├── Online session state
│   └── Participating clients within SSO context
└── Granted offline state
    └── Client and token-issuance capability per offline policy
```

An offline token can continue working after the user logs out of online sessions, as long as the offline state and related conditions remain valid. This is an important distinction, not a reason to skip logout.

Standard SSO Idle/Max policies must not be used to deduce all offline access lifetimes. Offline sessions have dedicated settings.

### 3.1. Not dependent on browser cookies in the same way

SSO cookies help browsers participate in interactive flows. A backend holding an offline token can refresh per design without the user keeping that browser open.

Clearing cookies or closing windows does not automatically revoke all issued offline credentials.

## 4. When Should Offline Access Be Used?

It may fit when a client genuinely needs to keep acting within user-granted context after initial interaction, such as:

- Scheduled data synchronization for a user.
- Completing long-running processing within authorized scope.
- Integrations requiring persistent account linkage with clear revocation controls.

Do not request it by default merely to prompt users to log in less often when the real need is simply a normal interactive session.

### 4.1. Different from Remember Me

Remember Me relates to preserving SSO across browser restarts per policy. It does not automatically issue offline tokens.

Offline access relates to the ability to request tokens under an offline session. It can outlive normal interactive session lifecycles and carries dedicated protection responsibilities.

### 4.2. Different from machine identities

A purely system-level task that does not need to act under individual user authorization should typically use an appropriate machine identity such as client credentials.

Never obtain an offline token for an administrator and share it as a general identity across all workers. That couples machine tasks to personal permissions and complicates revocation and auditing.

If your version/architecture supports refresh for service accounts, analyze it separately. Do not infer from the word `offline` that every flow shares the same user context.

## 5. Conditions for Issuing Offline Access in Keycloak

Verify simultaneously:

1. Are the client and flow permitted to request this capability?
2. Is the `offline_access` scope configured and applied appropriately?
3. Does the user hold required roles/conditions, including the `offline_access` role when required by Keycloak config?
4. Do client scopes and role scope mappings allow the corresponding scope?
5. Are client consent and policies satisfied?
6. Does the user hold the business permissions required for the task?

Realms may have differing default mappings. Never assume every user has eligibility automatically just by having an account.

### 5.1. Requesting in the code flow

An authorization request may ask for:

```text
scope=openid profile offline_access
```

The rest of the code flow—including PKCE, state, nonce, callback, and client authentication per client type—must still be implemented properly.

Appending `offline_access` to a request does not bypass policy or create business permissions the user lacks.

### 5.2. Consent must describe the capability accurately

If interactive consent is prompted, explain that the application can continue accessing data within granted scope and policy when the user is no longer actively interacting.

Do not use a mild label like `Remember layout` for a capability that runs background jobs. Nor describe it as permanent access when limits and revocation exist.

## 6. Using an Offline Token to Request Access Tokens

Refresh request shape for a public client:

```http
POST /realms/learning/protocol/openid-connect/token HTTP/1.1
Host: sso.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&client_id=learning-mobile&refresh_token=<offline-token>
```

Public clients do not embed a shared secret inside the app. They must still protect the token as a sensitive credential appropriate to the platform.

For a confidential client using `client_secret_basic`:

```http
POST /realms/learning/protocol/openid-connect/token HTTP/1.1
Host: sso.example.com
Authorization: Basic <encoded-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<offline-token>
```

Use the exact configured authentication method. If the client uses a private key or another supported method, follow that method.

Never send offline tokens to business APIs. APIs receive new access tokens, verify them, and check resource permissions.

## 7. Offline Session Idle and Offline Session Max

### 7.1. Offline Session Idle

The idle limit requires the offline session to be used/updated via valid mechanisms within the allowed window. Non-use past the threshold can invalidate refresh capability.

Applications must understand job schedules and lifetimes so they know when to prompt users to reconnect/re-authorize. Never design a refresh loop solely to circumvent policy intent when no approved usage remains.

### 7.2. Offline Session Max

If a maximum limit is enabled and configured, steady activity does not extend the session past max. Keycloak versions may offer options such as Offline Session Max Limited and a corresponding max duration.

If no max limit is set via supported mechanisms, idle and other revocation conditions still apply. Never interpret this as meaning a token can never lose validity.

### 7.3. Client-level limits

Some configurations allow setting client-related offline idle/max values. Check inheritance, overrides, and realm policy bounds on your running version.

Never look solely at a client number while ignoring the realm, or vice versa.

### 7.4. Conceptual example

Suppose an organization picks a specific idle interval and a max shorter than the desired integration lifespan. The application must provide a re-authorization flow when max is reached, even if prior refreshes ran regularly.

Thresholds must be chosen based on purpose, permissions, and recoverability—not copied from defaults without understanding the consequences.

## 8. Storing Offline Tokens as Long-Lived Credentials

Offline tokens typically carry high operational value because they support minting new access tokens long past normal interactive sessions.

### 8.1. Backends and services

Require:

- Storage protected and encrypted per suitable infrastructure standards.
- Read permissions restricted strictly to workloads that need them.
- Clear linkage among token, issuer, client, subject, and integration purpose.
- Mechanisms to persist new tokens when rotation occurs.
- Capabilities to revoke, delete, and record disconnection state.
- Controls on logs, backups, and support tooling.

Never put tokens in repositories, public config files, or URL paths. A strong secret manager is useless if the application prints the token into logs when an error occurs.

### 8.2. Native applications

Use platform-provided secure storage as designed. Do not treat a token residing inside a native app rather than a browser as automatically safe.

Handle lost devices, logout, account disconnection, and local data wiping. Compromised credentials may require server-side revocation rather than merely deleting a copy on one device.

### 8.3. Public does not mean the token needs no protection

Public clients cannot hold a shared secret as confidential client proof. That does not make refresh/offline tokens any less sensitive.

For confidential clients, whether an attacker also needs client credentials depends on configuration and endpoints. Never skip protecting offline tokens just because a secret exists, and never store both where every component can read them.

## 9. Rotation, Reuse, and Atomic Updates

If policy requires single-use refresh tokens or issues replacement tokens, clients must persist the new token per the response. This can apply to offline tokens depending on Keycloak configuration.

```text
Current token T1
→ valid refresh
→ receive replacement token T2
→ persist T2 as active version
→ do not continue using T1 outside policy allowances
```

### 9.1. Multiple workers can break the refresh chain

Two workers reading T1 and refreshing concurrently can trigger reuse errors or cause one worker to overwrite the new version with stale state.

Use appropriate coordination—such as a single refresh owner per logical connection, time-bounded locks, or conditional updates in the state store.

Do not assume every version shares the same grace/reuse mechanics. Verify actual policy and concurrent request behavior.

### 9.2. Timeouts create indeterminate outcomes

If Keycloak issued T2 while the response was lost, the application store may still only hold T1. Do not retry infinitely or treat every `invalid_grant` as a network error.

Follow a recovery workflow per your library/policy. In some situations, the application must prompt the user to reconnect rather than being able to regenerate the offline token automatically.

### 9.3. No automatic distributed transaction

The token endpoint and the application's secret/state store are two separate systems. Saving the replacement token does not share an atomic transaction with Keycloak accepting the refresh. Design to detect partial failures and avoid leaking tokens during investigation.

## 10. Deliberate Revocation of Offline Access

Determine the revocation scope:

- A single user–client connection.
- One or more affected offline sessions.
- All account access capabilities per incident requirements.
- Data already received by the application requiring follow-up handling.

Do not merely remove a scope from future requests or drop a role and assume all issued offline tokens are revoked. Behavior for already issued credentials must be verified and paired with explicit revocation actions.

### 10.1. Admin UI and Account Console

Depending on version and permissions, offline sessions or app access can be managed through supported interfaces. Read clearly whether an action revokes tokens, sessions, consent, or a combination.

Never take a generically labeled button and promise it deletes data already transferred to the application. Business data lifecycle is a separate responsibility.

### 10.2. Revocation endpoint

Illustrative request shape for a confidential client using Basic:

```http
POST /realms/learning/protocol/openid-connect/revoke HTTP/1.1
Host: sso.example.com
Authorization: Basic <encoded-client-credentials>
Content-Type: application/x-www-form-urlencoded

token=<offline-token>&token_type_hint=refresh_token
```

Authentication method and exact behavior must match version, client type, and policy. Revoking a refresh token can affect client state/consent depending on deployment mechanics; do not assume it only deletes a single string with zero side effects.

A successful response alone does not prove the token was previously valid or that all related tokens stopped working across all APIs. Test refreshing after revocation and test old access tokens separately.

### 10.3. Access tokens issued prior to revocation

Old JWTs keep their claims and signatures. If APIs verify only locally, they may continue accepting them for their remaining lifetime per design.

If faster blocking is required, implement appropriate revocation/status mechanisms at resources. Offline revocation and instant termination of all access must not be treated as the same thing.

## 11. Observing Offline Sessions

Example admin endpoint reading a user's offline sessions associated with a client:

```http
GET /admin/realms/{realm}/users/{user-id}/offline-sessions/{client-uuid} HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
Accept: application/json
```

The client identifier is the internal UUID expected by the endpoint, not automatically the Client ID string. Check representation, pagination, and time units on your live version.

Online session lists do not substitute for offline queries. Nor do they inventory every token copy retained by applications.

Monitoring should answer:

```text
Who was granted offline access?
Which client holds that capability?
For what purpose is it used?
When was the most recent activity?
What idle/max limits apply?
Who can revoke it and how does the application respond?
```

## 12. HA Operations, Storage, and Recovery

Offline sessions use storage/caching mechanisms depending on Keycloak version and configuration. Test restarts, failovers, and behavior through load balancers against deployment targets.

At the same time, the application's token store must have matching availability and consistency. Keycloak still holding an offline session does not help an application automatically recover a lost token unless the app has a recovery workflow.

Backups containing credentials are also sensitive data. During restores, reconcile revocation/account-closure events that occurred after the backup timestamp to avoid unintentionally reinstating old access capabilities.

Never manually edit Keycloak session data to extend or restore offline access. Use supported mechanisms and re-establish authorization when needed.

## 13. Handling Suspected Token Compromise

Reference procedure:

1. Identify affected issuer, client, subject, and integration purpose.
2. Revoke offline capability within the determined scope.
3. If client credentials were also leaked, handle those credentials as well.
4. Evaluate already issued access tokens and blocking requirements at APIs.
5. Audit refresh history and business actions within the investigation window.
6. Eliminate leak sources in logs, storage, or transit paths.
7. Re-authorize only through proper procedures and store new credentials securely.

Rotating a client secret does not replace offline tokens or erase issued access tokens. Different credentials must be handled within their respective scopes.

## 14. Testing Before Enabling the Feature

| Scenario | What to confirm |
|---|---|
| Client requests `offline_access` meeting conditions | Receives result per configuration, scope, and consent |
| User/client lacks conditions | Not granted merely by appending scope name |
| User logs out of online session | Observe offline token separately per policy |
| Exceed offline idle | Refresh stops beyond limit |
| Reach offline max when capped | Activity does not extend infinitely |
| Rotation issues replacement token | Consumer persists and uses right generation |
| Two workers refresh concurrently | Does not break token chain or bypass reuse policy |
| Revoke offline access | Old token stops refreshing per defined criteria |
| Access tokens issued before revocation | Access behavior matches lifetime/revocation design |
| Account closed or policy changed | Does not continue access against applied decision |
| Restart/failover | IAM state and app token store behave per targets |
| User disconnects integration | Credentials and background jobs stop; data handled per separate duty |

Testing should use non-production clients, data, and tokens. Never write real values into test reports.

## 15. Hands-On Lab

In a test realm, create a client with an explicit offline purpose and a least-privilege user:

1. Configure `offline_access` eligibility and appropriate consent.
2. Log in via code flow with PKCE requesting the corresponding scope.
3. Store tokens inside a controlled tool without pasting them into external utilities.
4. Use the refresh grant to fetch a new access token and call a permitted API.
5. Log out of the online session, then observe offline capability per configuration.
6. Test idle/max using short lab lifetimes.
7. Revoke offline capability via a supported mechanism.
8. Retry refresh and inspect old access tokens separately.
9. If rotation is enabled, simulate two consumers and verify safe token updates.

The target outcome is treating an offline token as a delegated capability with a lifecycle, not an infinite login-persistence trick. The IAM team owns policy and revocation; the application team owns protecting credentials, bounding jobs, and handling disconnection cleanly across the entire integration lifecycle.