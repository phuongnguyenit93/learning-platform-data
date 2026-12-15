# Revoking Sessions, Disabling Clients, and Rotating Secret Material

When an account, token, or credential is compromised, the first objective is to block continued access and prevent new access privileges from being created. In Keycloak, revoking sessions, disabling clients, and rotating secret material affect different parts of the system. Performing a single action and seeing the Console report success is insufficient to conclude the incident has been stopped.

In the **Incident Response** chapter of the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_KEYCLOAK` module, this lesson presents how to select measures by type of exposed material, execute at the right scope, and verify outcomes in both Keycloak and token consumers. The content applies to general IAM systems, including OIDC, SAML, service accounts, and identity brokering, independent of programming language or framework.

## 1. Learning Outcomes

After this lesson, you will be able to:

- Distinguish terminating sessions, blocking new token issuance, and preventing use of already-issued tokens.
- Choose a remediation scope by single session, user, client, or realm.
- Inventory and revoke both relevant online and offline access paths.
- Rotate client secrets without leaving old secrets still accepted.
- Distinguish token exposure from signing private key exposure and choose an appropriate trust-termination approach.
- Confirm the abused access path is blocked before reopening service.

API and configuration examples reference Keycloak 26.8.1. Cross-check your exact version, features, and integrated components before incorporating them into a runbook.

## 2. Three Layers That Must Be Controlled

```mermaid
flowchart LR
    A[Credential or secret material] --> B[Authentication and new token issuance]
    B --> C[Sessions and refresh privileges]
    B --> D[Issued access tokens]
    C --> D
    D --> E[Gateway, API, or application session]
```

During an incident, three independent questions must be answered:

| Layer | Question | Example Measures |
| --- | --- | --- |
| Access creation source | Can the attacker still authenticate or obtain new tokens? | Lock account, disable client, rotate exposed credential |
| Sessions and grants | Are session, refresh, or offline access rights still active? | Terminate sessions, revoke relevant grants or offline sessions |
| Recipient | Can existing tokens or application sessions still access resources? | Apply API-supported revocation controls, terminate app sessions, block relevant scopes |

For example, rotating a client secret may prevent using the old secret to request new tokens, yet an access token already issued with that secret may still be accepted by a locally validating API until expiration. Terminating a session also does not automatically notify every API in the world that a JWT is no longer usable.

Runbooks must document the expected effect and latency of each layer. Do not use the same word “revoke” for every operation and ignore this distinction.

## 3. Classifying Exposed Material Before Choosing Measures

| Affected Material or Object | Primary Risk | Remediation Group to Consider |
| --- | --- | --- |
| Access token | Exercise of permissions while still accepted by recipients | Block token/scope at recipients, assess leak source and re-issuance capability |
| Refresh or offline token | Continued acquisition of new access tokens | Revoke related sessions/grants, handle issued access tokens |
| User password, auth factor, or recovery credential | Re-login and creation of new sessions | Isolate account, replace exposed factors, handle sessions and recovery paths |
| Client secret of a confidential client | Client impersonation in permitted flows | Disable client if needed, rotate secret, remove old secret, review issued tokens |
| Private key for client authentication | Forging client authentication assertions | Rotate keys and trust for that specific client, verify old key is rejected |
| Realm signing private key | Forging tokens/messages within the key's trust scope | Emergency key rotation, end trust in old key at verifiers, assess realm scope |
| Database, IdP, email, or infrastructure credential | Access to dependencies or continued reading of new secrets | Rotate at the authoritative system and update all consumers |

Public keys and public certificates are not secrets. Conversely, a private key used to sign tokens has a vastly different blast radius than a single bearer token. Do not rotate the realm-wide signing key simply because an access token was logged unless there is evidence or valid justification of key compromise.

For a public client such as a browser app, a string placed in frontend code cannot be treated as a confidential client secret. When a frontend or device is compromised, address the deployed code, tokens, sessions, and token-reacquisition paths; creating another secret and embedding it in the frontend does not solve the root cause.

## 4. Determining Scope and Recording Containment Milestones

In the initial phase, determine at minimum:

- Affected realm, user ID, session ID, or client.
- Type of credential/token, suspected exposure time, and usable permissions.
- Issuing client, audience, and affected APIs/SPs or applications.
- Whether online sessions, offline access, service accounts, or token exchange are involved.
- Whether one or multiple workloads share the credential.
- Whether the incident-management channel is independent of the client or account about to be disabled.

Preserve essential evidence such as timestamps, session identifiers, `kid`, client ID, admin events, and request IDs. Do not place new secrets, private keys, or still-valid bearer tokens into general incident logs.

When abuse is active, information gathering must support containment rather than delaying justified blocking actions just for a perfect record. Timestamp every operation so you can later correlate whether a token or request appeared before or after a measure took effect.

A narrow scope reduces disruption, but must still be sufficient to block the attack path. If a credential is shared across multiple clients or environments, handling only one client may be insufficient. Conversely, a realm-wide logout causes broad impact if the incident is limited to a single account.

## 5. Session Revocation: Targeting the Right Object and Re-verifying

### 5.1. Single Session, Single User, and Entire Realm

Keycloak provides Console and Admin REST API tools for managing sessions. Some endpoints to cross-check in a runbook:

| Target | Illustrative Endpoint |
| --- | --- |
| Read user sessions | `GET /admin/realms/{realm}/users/{user-id}/sessions` |
| Terminate a single session | `DELETE /admin/realms/{realm}/sessions/{session}` |
| Admin logout of a user's sessions | `POST /admin/realms/{realm}/users/{user-id}/logout` |
| Realm-wide logout | `POST /admin/realms/{realm}/logout-all` |

Values inside `{...}` are identifiers that must be retrieved and confirmed in the exact realm. Do not substitute username for user ID, or delete a session simply because its display details look similar to the target session.

After the operation, re-read session state and test the corresponding refresh/SSO path with controlled tools. For realm-wide impact, inspect both notification delivery to clients and actual behavior at applications. Version documentation specifies the limits of sign-out with respect to already-issued access tokens; see [session management and revocation](https://www.keycloak.org/docs/26.8.1/server_admin/#_user_session_management).

### 5.2. Do Not Overlook Offline Access

Offline access is designed to operate beyond normal browser session lifecycles. Do not infer that logging a user out of the browser invalidates all offline tokens.

Inventory offline sessions/grants for the exact user and client. The Admin API provides a read endpoint:

```http
GET /admin/realms/{realm}/users/{user-id}/offline-sessions/{clientUuid}
```

The endpoint for deleting a session has an `isOffline` parameter; in supported versions, the exact session type must be specified when handling offline sessions. The Console also provides corresponding consent/offline access controls. Verify the effect of the exact administrative action in your deployed version and prove that using the old offline token to refresh is blocked.

Do not assert that all logout paths have identical effect on offline tokens. Version, specific action, and revocation policies can create differences. The goal is to prove offline grants within incident scope are no longer usable, not merely that the online session list is empty.

### 5.3. When Revoking Tokens via the OAuth Endpoint

Keycloak provides a revocation endpoint in the OIDC endpoint group. When applications call this endpoint, they must adhere to client authentication and the token types supported by the version; see [OIDC endpoints](https://www.keycloak.org/securing-apps/oidc-layers).

Per RFC 7009, a successful response does not necessarily distinguish a valid revoked token from an invalid token submitted. Therefore, HTTP 200 alone is not proof that you targeted the right token or blocked access. Verify refresh behavior and resource recipients; see [OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html#section-2.2).

## 6. Blocking Use of Already-Issued Access Tokens

### 6.1. Understand Each Recipient's Verifier

| How the Recipient Operates | What Must Be Verified During Response |
| --- | --- |
| Local JWT verification | Does it check revocation state beyond signature/expiration? |
| Introspection or backend state lookup | How quickly is revocation reflected, and is caching used? |
| Gateway applying centralized policy | Do all paths to the resource traverse that gateway? |
| Application maintaining its own session | Is the app session terminated or marked invalid? |
| SAML SP maintaining session | How are logout/session-termination operations actually supported and handled by the SP? |

With an API performing only local JWT checks, an access token with a valid signature and unexpired lifetime may continue to be accepted even after the Keycloak session ends. If blocking prior to expiration is required, a mechanism actually supported by the access path is needed: an appropriately scoped deny policy, queried revocation state, or blocking the resource/access source within incident scope.

Do not assume claims like `sid`, `jti`, or a timestamp will automatically be read by the API. Revocation policies must be implemented, distributed, and tested on the enforcing side. Where early blocking is unavailable, document the remaining token lifetime window and compensating controls commensurate with severity.

### 6.2. Not-Before and Push Revocation Have Integration Limits

Keycloak supports timestamp-based revocation policies for supported scopes. However, an API reading JWTs via a generic library does not automatically learn a not-before timestamp stored in Keycloak.

Similarly, the Push operation only takes effect for integrations that understand and handle that mechanism. Do not take a successful Console response as proof that every OIDC/SAML API received and enforced a revocation command.

Measure effectiveness from an access perspective:

```text
T0: incident detected
T1: source of new token acquisition blocked
T2: relevant sessions/grants handled
T3: old tokens can no longer access APIs within required scope
```

Containment is incomplete if T1/T2 are achieved while critical APIs continue accepting exposed tokens beyond an acceptable risk window.

## 7. Disabling Clients for the Right Purpose

### 7.1. Disable Differs from Delete

When a confidential client or workload is compromised, temporarily disabling the client may be necessary to block continued use of its flows during remediation. Preserve configuration and evidence for investigation; deleting the client is not the default replacement for containment.

Example structure for updating a client in a chosen environment:

```http
PUT /admin/realms/{realm}/clients/{client-uuid}
Authorization: Bearer <incident-admin-token>
Content-Type: application/json

{"enabled": false}
```

This is a configuration-modifying operation and must be executed using confirmed permissions and identifiers within incident scope. `client-uuid` in the path is the internal ID, not the displayed Client ID string. Use the [exact version's Admin REST API](https://www.keycloak.org/docs-api/26.8.1/rest-api/index.html#_clients) to confirm schema and effects.

Re-read the client after the update and test relevant flows: authorization, client credentials, refresh, or exchange according to the client's capabilities. Do not stop at an HTTP 204 from the management operation.

### 7.2. Disabling a Client Does Not Replace API-Side Revocation

Distinguish a client receiving tokens from a resource server represented by another client:

```text
portal-web receives an access token to call orders-api.
```

Disabling `portal-web` does not automatically make APIs forget old tokens issued to it. Disabling the client representing `orders-api` also does not stop the API process or block network paths into that API.

If tokens have spread across multiple systems, coordinate blocking at relevant recipients. If an application uses SSO across multiple clients, evaluate other paths that could still mint new access for the same identity.

In a multi-tenant model, a shared client may serve multiple organizations. Document the impact of disabling it and pick a containment scope strong enough without confusing business tenant boundaries with client boundaries.

## 8. Rotating Client Secrets in an Exposure Scenario

### 8.1. Eliminate the Source Continuing to Leak the Secret

Before re-enabling a client with a new secret, determine where the secret was taken: repositories, CI logs, artifacts, config files, secret stores, or application hosts. If the workload remains under attacker control, it can read the new secret as well.

Deploy the new credential via an appropriate secret distribution channel, update workloads, and verify read permissions. Record the secret version or change identifier in the incident record—never the secret value.

### 8.2. Watch Out for the Two-Secret Window

Keycloak supports a client secret rotation policy that can allow two secrets to be accepted simultaneously during a transition window. Rotation is triggered via update/regenerate actions according to configuration, not merely by waiting for an automatic background schedule. See [Client Secret Rotation](https://www.keycloak.org/docs/26.8.1/server_admin/#_client_secret_rotation).

In normal deployments, the overlap window helps transition workloads with minimal disruption. In a secret-exposure incident, that very window allows the attacker to continue authenticating with the old secret.

The runbook must specify:

1. Generate a new secret for the exact client.
2. Update remediated workloads and confirm the new secret works.
3. Invalidate the old secret, including any rotated/secondary secret if present.
4. Separately test the old and new secrets from a controlled environment.
5. Handle tokens/sessions created prior to containment.

In an emergency response, it may be necessary to remove the old secret immediately and accept disruption while updating workloads. The exact sequence depends on abuse severity and architecture; the requirement is never to leave an identified exposed secret usable outside containment decisions.

If the client is disabled, testing that the new secret succeeds must wait until controlled re-enablement. While the client remains disabled, both old and new secrets being rejected does not prove specifically that the old secret has been removed from authentication configuration.

### 8.3. API Operations to Distinguish

| Operation | Endpoint |
| --- | --- |
| Generate new secret | `POST /admin/realms/{realm}/clients/{client-uuid}/client-secret` |
| Invalidate rotated secret | `DELETE /admin/realms/{realm}/clients/{client-uuid}/client-secret/rotated` |

The secret-generation endpoint returns sensitive data. Do not enable response logging or allow deployment tools to print raw values into job histories. If you must test whether the old secret is still accepted, do so in a restricted channel and do not store credentials in command history or reports.

Rotating a client secret does not rotate the realm signing key. Tokens issued by Keycloak are signed by the realm's configured signing material, not by the client secret just replaced.

## 9. Other Material Types Requiring Distinct Workflows

### 9.1. User Credentials and Federated Identities

For a compromised account, assess password, MFA, passkeys, recovery codes, recovery email, and IdP links. Resetting a password does not prove all sessions/tokens were eliminated or that recovery factors remain safe.

If credentials reside in LDAP or an external IdP, replace them at the authoritative source. Logging out in Keycloak does not guarantee the upstream session ended; the user or attacker may return through the broker if that source still accepts the identity.

Do not delete broker links merely to force users to enter a new password without a recovery and ownership-verification plan. That may be the legitimate account's sole login method.

### 9.2. Client Authentication Keys

If a client uses signed assertions or a key-based authentication mechanism, regenerating a client secret will not block that private key. Generate a new key pair, update the public key/trust source Keycloak uses, and stop accepting the old key per the client's mechanism.

Check key caches and test authentication using an assertion signed with the old key. Updating a JWKS file at the source does not prove every verifier has reloaded it.

### 9.3. Exposed Realm Signing Key

This is a token/message trust-boundary incident that can extend well beyond a single user or client. Anyone holding the private key can forge content; you cannot rely solely on `sub`, `iat`, or `jti` inside such tokens to assume they reflect data legitimately issued by Keycloak.

Generate a new key in a trusted environment and cease using/trusting the exposed key per emergency procedures. Do not keep the exposed key in a passive state merely because that is the familiar step in routine rotation. Reference [Compromised keys](https://www.keycloak.org/docs/26.8.1/server_admin/#_compromised_keys).

Simultaneously act on the recipient side: APIs caching the old public key, SPs pinning certificates, and other integrations. Removing a key from JWKS does not purge cached public keys. Not-before alone also does not fully address forgery using a private key that remains trusted.

Verify that tokens signed with the exposed key are rejected on critical paths, the new key works, and affected credentials/sessions are handled within incident scope. This workflow differs from graceful rotation where old tokens remain alive throughout a transition period.

## 10. Coordinating with Applications and Infrastructure

A complete containment plan must designate who implements each control, not just list Keycloak actions:

| Executing Party | Work Potentially Needed |
| --- | --- |
| Keycloak | Sessions, grants, clients, credentials, and trust configuration |
| Gateway/API | Blocking issued access, state checks, policies, and caches |
| Web app/SP | Terminating local sessions and handling re-authentication |
| IdP/LDAP | Upstream credentials and sessions |
| Secret store/CI/workload | Distributing new secrets and eliminating leak paths |
| Network infrastructure | Restricting abused paths within necessary scope |

Successfully delivering a logout notification does not prove the application deleted its session. Test re-accessing using old cookies or application sessions. For SAML and different logout mechanisms, test the exact capabilities of the deployed SP.

In a cluster or multi-region setup, observe every critical routing path. One node receiving changes while a gateway in another region uses a stale policy cache leaves containment uneven.

If data restore operations occur during recovery, cross-check to avoid reintroducing secrets, signing keys, permissions, or sessions removed due to the incident. A backup that is clean in integrity is not necessarily clean regarding current security state.

## 11. Response Case: Exposed Client Secret of a Report-Export Service

Suppose `report-exporter` uses client credentials, its secret appears in a public artifact, and there are signs of unexpected API calls. A handling sequence may include:

1. Record realm, client UUID, service account, API audience, and exposure timestamp; preserve sufficient investigative evidence.
2. Disable the exact client to block continued use of its flows during remediation.
3. Restrict access at the API/gateway for the abused scope using mechanisms supported by the system.
4. Inventory tokens, grants, and offline access if configuration permits; handle associated states.
5. Remove the leaking artifact/configuration and remediate the workload before issuing a new secret.
6. Generate a new secret, distribute it to trusted workloads, and invalidate the old/rotated secret.
7. Once the leak source is remediated and old credentials are removed, re-enable the client under designed trial access limits; verify the old secret is rejected, the new secret works, and old tokens remain blocked at APIs.
8. Lift containment limits gradually only after criteria are met, then monitor token issuance and API usage behavior.

If you only generate a new secret while overlooking a still-valid secondary secret, the attacker can continue requesting tokens. If you only disable the client while ignoring already-issued access tokens, locally validating APIs may continue accepting access. The scenario requires verifying both sides.

## 12. Verification Matrix Before Closing Containment

| Verification Check | Required Outcome |
| --- | --- |
| Old credentials | Can no longer authenticate on relevant paths |
| Disabled client | Flows in scope no longer issue tokens successfully |
| Old refresh tokens | Can no longer obtain access tokens per revocation decision |
| Offline tokens in scope | No longer usable or handled per confirmed specific policy |
| Exposed access tokens | Rejected at critical APIs within required containment timeframe |
| Old application sessions | Can no longer access outside response decisions |
| New secrets/keys | Usable only by legitimate workloads or identities |
| Exposed signing key, if applicable | No longer trusted by verifiers |
| Unrelated users/clients | Unaffected outside the assessed scope |
| Regions/nodes/routes | Containment outcomes consistent with architecture |

If a check cannot be executed, document the limitation, compensating control, and re-evaluation time. Do not change incident status to “fully revoked” simply because a management operation returned 2xx.

## 13. Controlled Recovery and Post-Action Record

Reopen access paths only after continued intrusion sources are resolved, new secrets are properly distributed, and old paths are blocked. Restoring an application does not include re-accepting a credential identified as exposed just to reduce temporary errors.

The record should capture:

```text
Incident and scope: realm / user / client / session / API
Affected material: type and identifier, without recording secret values
Detection milestone and containment milestones
Actions: who executed, which target, result, and related request/event
Verification: new token issuance / refresh / offline / API access / app session
New material: deployed version or identifier
Reopening conditions and remaining limitations
```

After recovery, review why the material was exposed, whether associated identity permissions were broader than needed, and how to shrink the abuse window next time. Improvements may include narrower client permissions, better secret management, appropriate token lifespans, and pre-tested API revocation mechanisms.

A complete response workflow must block the access-creation source, handle related sessions/grants, and prove recipients no longer accept the abused access path. Revocation, disabling, and rotation only have value when their effectiveness is confirmed across the entire actual execution path.
