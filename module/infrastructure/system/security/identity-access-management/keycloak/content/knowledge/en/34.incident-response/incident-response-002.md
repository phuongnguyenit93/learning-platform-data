# Compromised Client Secret, Signing Key, or Token

## 1. Objectives and Scope

An exposed identity secret can allow someone else to request tokens, use sessions, or forge authentication material. The impact depends on the secret type, associated permissions, and how receiving systems validate the evidence.

Three scenarios are frequently mismanaged as if they were identical:

- **Exposed client secret:** Another party can authenticate as the client within the flows configured for that client.
- **Exposed private signing key:** Another party can create signatures that may be trusted by recipients within the scope of the associated key and acceptance policy.
- **Exposed token:** Another party can exercise the permissions or refresh capability carried by that token, unless additional constraints prevent it.

Rotating a client secret does not automatically revoke all access tokens. Switching to a new signing key does not automatically make recipients stop trusting a cached old key. Logging out does not guarantee that every API performing local JWT verification immediately rejects already-issued tokens.

This lesson guides classification, containment, eliminating the usability of old secrets, and service recovery in systems using Keycloak. The content is a general IAM workflow, independent of programming language or framework.

## 2. Classifying the Exposed Object Accurately

| Object | Potential Abuse | Scope to Examine |
|---|---|---|
| Client secret | Client authentication, token requests, or use of allowed grants | Client, service account, token issuance flows, and apps holding the secret |
| Issuer private signing key | Signing forged tokens/assertions that recipients may accept | Realm/issuer, all parties trusting the key, and the data they protect |
| Access token | Calling resources within the token's permissions and constraints | Audience, scope, role, tenant, and acceptance lifetime |
| Refresh token | Requesting new tokens while still eligible | Session/client/user and rotation/revocation policies |
| Offline token | Maintaining token issuance capability under offline policy | Offline session, client, and granted permissions |
| ID token | Exposure of identity attributes; can be abused in mishandled integrations or permissive contexts | Receiving client, related sessions, and personal data |
| Session cookie | Can reuse the session per the application or Keycloak mechanism | Session, host, application, and related controls |

A public key or public certificate used to verify signatures is not a secret that must be kept confidential. Discovering a public key in JWKS does not prove the private key was compromised.

It is also necessary to distinguish token signing keys, SAML signing keys, client request signing keys, decryption keys, and TLS keys. They have different purposes, trusting parties, and replacement procedures, even though they may sometimes be managed by the same system.

## 3. Determining Urgency by Potential for Abuse

Assess based on evidence and appropriate conservative assumptions:

1. Was the secret genuinely exposed in full or only in masked form?
2. Who or which systems could have read it?
3. Is the secret still valid?
4. What permissions, clients, issuers, and tenants are involved?
5. Can it be used to mint additional tokens or more durable privileges?
6. Is there evidence of anomalous usage yet?
7. Are possession constraints such as mTLS or DPoP properly implemented, and are the associated keys still secure?

No observed sign of usage is insufficient to prove no usage occurred. In particular, tokens forged by someone holding an exposed signing key can be accepted by APIs without appearing in Keycloak's token issuance logs.

On the other hand, not every token type permits doing everything. An ID token does not automatically become a valid access token for every API. Each recipient's validation contract must be checked to determine actual impact.

## 4. Organizing the Response and Preserving Essential Evidence

Designate a coordinator and teams responsible for Keycloak, applications, APIs, infrastructure, and investigation. Choose a communication channel where unauthorized parties cannot read new secrets or recovery plans.

Record a minimal timeline:

```text
T0: Earliest time exposure could have occurred
T1: Time of discovery
T2: Containment measures take effect
T3: Old credentials or trust disabled across relevant parties
T4: Service restored and verification completed
```

Time of discovery is not necessarily the start of exposure. A token timestamp created by someone holding a signing key is also not reliable proof of when the token was actually created.

Useful evidence includes credential/key identifiers, client, realm, discovery location, who had access, event logs, configuration changes, and related requests. Do not copy raw secrets or tokens into tickets, chats, or reports as “evidence.”

If originals must be retained for investigation, use a controlled evidence repository with appropriate access procedures. Do not delay containing ongoing harmful activity just to gather every detail first.

## 5. Overall Workflow

```mermaid
flowchart TD
    D[Detect and classify] --> S[Determine scope and preserve essential evidence]
    S --> C[Contain continued usage]
    C --> R[Replace secret or remove compromised trust]
    R --> E[Eliminate root cause and persistence paths]
    E --> V[Verify from Keycloak and recipient sides]
    V --> P[Recover within scope]
    P --> M[Monitor and close incident when criteria met]
```

Steps may proceed in parallel depending on urgency. What matters is that every measure has a defined scope, owner, and proof of effectiveness.

Do not mark the incident complete merely because a new credential was generated. You must prove the old credential can no longer be used to gain unintended access while legitimate service is restored.

## 6. When a Client Secret Is Exposed

### 6.1. Determine What the Client Is Allowed to Do

Check the client type, client authentication method, and enabled grants/flows. If a service account is used, inspect its effective permissions through roles, groups, or designed mechanisms.

An exposed client secret does not automatically allow someone to log in as every user. However, it can enable authenticating as the client, requesting tokens for a service account if that flow is permitted, or using other grants/credentials the party possesses.

Also evaluate tokens already issued to the client during the exposure window. Rotating only the secret can block subsequent client authentications but does not automatically invalidate all prior tokens at APIs.

### 6.2. Containment

Depending on impact, you may pause the client, restrict token issuance flows, narrow permissions, or block access to related resources. Choose the smallest scope that still halts the identified behavior.

Assess business impact before disabling a client shared across multiple services. If a client holds broad permissions and is being abused, keeping full access running solely to avoid disruption can increase damage.

### 6.3. Rotate the Secret and Remove the Old Secret

1. Generate a new secret in a trusted administrative environment.
2. Distribute it through a secret manager or controlled deployment channel.
3. Update all legitimate instances and jobs that need to use it.
4. Disable the old secret using the mechanism supported by the deployment.
5. Verify the old secret is rejected and the new secret works within the intended scope.
6. Handle tokens/sessions that may have been created with the old secret.

Some rotation mechanisms allow two credentials to remain valid simultaneously during a transition period. When the old credential has been compromised, that overlap window remains time during which it can be abused. Do not mechanically apply a routine scheduled-rotation plan to a compromise scenario.

Do not push the new secret into the same repository, logs, tickets, or channel that leaked the old secret. If a public application cannot keep a secret confidential, fix the client model accordingly instead of continuing to embed a new secret in code running on user devices.

## 7. When a Private Signing Key Is Exposed

### 7.1. Why Can the Impact Be Broader Than an Exposed Token?

Someone holding the signing key can craft new credentials with arbitrary claims wherever recipients lack additional controls. They can forge subjects, roles, audiences, or lifetimes for APIs that only verify signatures and accepted claims.

Therefore, you cannot simply wait for old legitimate tokens to expire under current settings. An attacker can set arbitrary expiration times unless recipients enforce independent controls that prevent it.

Identify all parties trusting the key: APIs, gateways, SAML applications, federated systems, and parties using hard-pinned keys in configuration.

### 7.2. Creating a New Key Is Not Enough

In normal key rotation, an old key may remain published to validate previously issued tokens. For a compromised key, continuing to trust the old key means continuing to accept material forged with it.

Two actions must be distinguished:

```text
Switching new signing to a safe key
                ≠
All parties have stopped trusting the exposed key
```

Depending on version capabilities and the key management mechanism, stop using the old key for signing, remove or disable trust in that key, and update all recipients.

Do not arbitrarily delete all realm keys. Identify the exact key, algorithm, protocols, and dependent data before executing controlled emergency actions.

### 7.3. JWKS Caching and Pinned Key Configurations

Many APIs cache public keys. If the exposed key is already cached, removing it from JWKS on the server does not guarantee APIs immediately stop using the cached copy.

Some parties only reload JWKS upon encountering an unknown `kid`. Forged tokens using a known old `kid` may not trigger a refresh. Therefore:

- Inventory where keys are cached or pinned.
- Apply the trust-refresh/removal mechanism supported by the software.
- Verify from each critical recipient group.
- Confirm the new key is trusted and the old key is rejected.
- Monitor for usage of tokens still bearing the removed key.

Do not work around this by letting APIs fetch keys from an arbitrary URL embedded in the token. The key source must remain bound to the governed issuer and trust configuration.

### 7.4. For SAML

Metadata and signing certificates may be statically imported at partners. Trust must be updated at the relevant SP/IdP according to their exact roles and Response/Assertion/request signing policies.

Replacing metadata in Keycloak does not prove every SP has received the new copy. Confirm each partner group and test new messages through authorized workflows. The old-key removal plan must also account for caches and static configurations outside direct administrative control.

## 8. When an Access Token Is Exposed

Identify the token's issuer, audience, permissions, tenant, expiration, and binding type. Do not paste the token into a public tool to decode its payload.

With a bearer access token, whoever holds the token can use it under the conditions accepted by the API. With a sender-constrained token, evaluate both the proof-of-possession mechanism and the status of the associated key; do not simply look at the mechanism name and assume the token is definitely useless to anyone else.

Measures may include:

- Terminating the related session or grant according to deployment capabilities.
- Blocking the permissions or subject at the API/gateway layer when early enforcement is required.
- Using a revocation/denylist mechanism or state lookup actually supported by the recipient.
- Limiting impact within the remaining token acceptance window.
- Rotating the source credential if it was also compromised.

If an API only validates JWTs locally, logging out in Keycloak may not cause that token to be rejected immediately. You must check the actual mechanism and document residual risk rather than merely watching the session disappear in the Admin Console.

Do not rotate the realm-wide signing key as a default reaction to every exposed access token. That is a high-impact measure requiring justification and a coordination plan for all parties trusting the key.

## 9. When a Refresh Token or Offline Token Is Exposed

A refresh token can allow maintaining privileges by requesting new access tokens. Stopping use of the current access token is insufficient if the other party can still refresh.

Identify the session, client, user, and token type. Revoke or terminate the exact associated state using mechanisms supported by the version, then verify in a controlled validation environment that refreshing with the old credential is rejected.

Do not assume rotation policies always automatically detect and revoke the entire token family in every scenario. Reuse handling depends on configuration and deployment. A legitimate user successfully refreshing does not prove someone holding an old copy has lost all access capability.

For offline tokens, inspect offline sessions and active jobs separately. Regular interactive session logout may not equate to removing all offline capabilities; appropriately scoped actions and evidence are required.

If both a client secret and a refresh token are exposed, address both. Rotating only the secret may not block tokens across all client types, while revoking only one session may not stop someone holding the secret from continuing to use another permitted flow.

## 10. Measures Without Uniform Effect

| Measure | Additional Verification Needed |
|---|---|
| Rotate client secret | Are already-issued tokens still accepted by APIs? Is an old credential still valid simultaneously? |
| Logout session | Do APIs check state or only validate JWTs locally? |
| Call token revocation endpoint | Which token types are handled and do recipients observe the change? |
| Set not-before or similar cutoff | Do recipients enforce that cutoff and how do they update? |
| Change active signing key | Where is the old key still published, cached, or pinned? |
| Remove key from published source | Have parties holding caches stopped trusting it? |
| Reduce token lifespan | Are old tokens or tokens self-signed with a compromised key affected? |
| Delete secret from repository/logs | Are there copies, history, artifacts, or people who read it earlier? |

Mechanisms can be useful, but their conditions of effectiveness must be understood. A typical JWT verifier does not automatically know Keycloak's not-before or logout state without corresponding integration.

## 11. Eliminating Root Causes and Persistence Paths

Rotating credentials without fixing the leak source can expose the new secret immediately.

Inspect sources consistent with the evidence:

- Repositories, commit history, configuration files, and image layers.
- CI output, artifacts, secret injection, and runner permissions.
- Application, proxy, APM, HAR logs, and support bundles.
- Secret managers, admin accounts, and host access permissions.
- Backups, snapshots, working directories, and temporary files.
- Browser extensions, application code, or workstations capable of harvesting tokens.

If there are signs the control plane or host was compromised, do not treat generating new keys on the same uncleaned environment as complete recovery. Trust boundaries must be restored so unauthorized parties cannot continue reading new credentials.

In Keycloak, check for persistent changes that could maintain access: new admin accounts, unusual roles/groups, new clients, redirect URIs, credentials, Identity Providers, authentication flows, and related extensions.

Merely changing one account's password does not remove an unauthorized client or identity provider added earlier.

## 12. Tenant Scope and High-Availability Clusters

A secret is usually bound to a client, yet a client may serve multiple tenants. A signing key may serve an entire realm, so blast radius can extend beyond a single application.

Clarify:

- Which tenants can be accessed with the exposed permissions?
- Which realms/issuers use the compromised key?
- Do shared APIs enforce independent tenant isolation?
- Are clients or secrets reused across environments?
- Are external partners trusting the same key?

In a multi-node cluster, confirm all nodes have received the appropriate configuration and revocation state. One stale node, one job with an unupdated secret, or one gateway holding an old key can leave containment incomplete.

Do not test only from the administrator's vantage point. Verify from the actual access paths used by clients, users, and APIs.

## 13. Verifying Before Broad Recovery

Build an evidence matrix based on the exposed object:

| Verification Check | Required Outcome |
|---|---|
| Client auth with old secret | Rejected after the defined removal timestamp |
| Client auth with new secret | Succeeds strictly within the required scope |
| Refresh with revoked refresh/offline token | Rejected according to the chosen mechanism and scope |
| Use of tokens still within valid window | Result matches containment mechanism and residual risk is documented |
| Verification with removed key | Critical recipients no longer accept it |
| Verification with new key | Legitimate flows work |
| Routing requests across nodes/gateways | No unintended stale configuration points remain |
| Issuing new tokens/sessions with legitimate accounts | Permissions and tenants match policy |
| Logs and deployment channels | Do not continue exposing new credentials |

Execute checks using controlled data and permissions. Do not forge tokens with production admin rights “just to be sure.” Removal of trust can be proven using fixtures, verification tools, or representative environments, followed by confirming configuration and behavior across recipients within authorized scope.

If a group of partners still has not updated the key, clearly record the uncontained scope, compensating controls, and owner. Do not mark the entire incident complete based on results from a single API.

## 14. Post-Change Monitoring

Monitor for both attack indicators and recovery failures:

- Attempts to use old credentials or disabled clients.
- Client authentication errors from unupdated instances.
- Tokens using removed keys or unexpected issuer sources.
- Anomalous refresh, token issuance, or API traffic.
- New changes to permissions, memberships, clients, or identity configurations.
- Background jobs, partners, and login flows failing to recover.

Keycloak token issuance logs are insufficient to assess the impact of an exposed signing key. Correlate logs at APIs, gateways, data systems, and business changes, since forged tokens can be created outside Keycloak.

Do not trust every claim inside a suspicious token as investigative evidence. When a signing key is compromised, the subject or timestamps inside the token may have been set by the attacker; correlate against independent evidence.

## 15. Decision Record and Residual Risk

Document every significant decision clearly:

```text
Exposed object:
Potentially affected scope:
Evidence and assumptions:
Measures applied:
Effective timestamp:
Verified parties:
Unverified points or residual risk:
Owner and next steps:
```

For example, an API performing only local access token validation without immediate revocation may still accept tokens up to a defined limit. This must be part of the assessment and compensating controls, never described as “logged out so tokens are invalid.”

For an exposed signing key, do not apply standard token-lifetime assumptions to bound risk while recipients still trust that key without independent controls. Closure criteria must tie back to removing the compromised trust.

## 16. Three Applied Scenarios

### 16.1. Client Secret Appears in CI Logs

A client used for a synchronization job has write permissions to API A. The secret is still active and the log artifact may have been read by multiple accounts.

The response path is to determine the client's scope, contain if needed, issue and distribute a new secret securely, remove the old secret, check tokens issued during the exposure window, and fix the CI logging path. Deleting the log line does not replace invalidating the credential.

### 16.2. Signing Key Exposed While API Still Has Cache

Keycloak has switched to a new key. An API continues accepting tokens signed with the old key because the public key remains in cache.

The incident is not yet contained at that API. The old trust must be cleared via the API's supported mechanism, metadata/JWKS and cache state verified, and testing performed from the recipient side. Observing Keycloak sign new tokens with the new key does not satisfy the objective.

### 16.3. Refresh Token Copied from a HAR File

A HAR file shared for support contains a refresh token. The user is still logged in and able to continue refreshing.

Handle the related session/grant per policy, inspect offline sessions if present, verify old refresh capability is blocked, and handle the shared HAR artifact. A legitimate user refreshing successfully once does not automatically prove the copy is useless in every configuration.

## 17. Exercise: Designing a Response Plan

A realm serves three tenants and multiple APIs. The private signing key is suspected of having been read from the server. Operations switched to a new key and removed the old key from the published endpoint. Two APIs use JWKS caching, one SAML SP imports a static certificate, and a background job may hold a user's refresh token.

Design a plan answering:

1. Which parties need trust updates and verification?
2. Why is waiting for normal access tokens to expire insufficient?
3. How should this be handled if the management host is not yet confirmed clean?
4. Is the SAML key necessarily the same exposed key, and how do you determine that?
5. Must all refresh tokens be revoked, or is further evidence needed on compromise scope?
6. Which logs help investigate forged tokens that bypassed the token endpoint?
7. What criteria allow declaring that forgery with the old key is blocked within system scope?

A sound plan inventories the exact keys and trusting parties, restores the secret-generation environment, removes old trust across all relevant parties, and verifies behavior. Broader revocation decisions are grounded in the attacker's actual reach rather than treating every credential type as a single undifferentiated object.

## 18. Key Principles to Remember

Responding to an exposed secret requires blocking both continued use of the old secret and generation of further access from it. Appropriate measures depend on whether a client secret, signing key, or token was exposed.

Verify from the recipient side, account for caches and sessions, remediate the leak source, and recover on a trustworthy environment. A new credential is only part of the outcome; proof that unauthorized access paths have been eliminated is what determines how well the incident is controlled.
