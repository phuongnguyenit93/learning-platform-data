# Compromised Keys and Assessing the Scope of Affected Tokens

A compromised signing key can eliminate the basis for distinguishing tokens issued by Keycloak from tokens forged by an attacker. This is an incident affecting the trustworthiness of identities and access permissions, not merely an incident requiring changing a secret value.

This lesson belongs to the **Keys and Secrets** chapter and focuses on identifying the type of compromised key, isolating affected realms, tokens, and verification systems, and then narrowing the acceptance window for the old key. Principles apply to API gateways, web applications, polyglot services, federated identity providers, and systems integrating OIDC or SAML with Keycloak.

After this lesson, learners can:

- Distinguish realm signing key compromise, client secret compromise, individual token compromise, and public key exposure.
- Identify tokens that may have been forged or misused without confusing them with tokens proven to have been exploited.
- Assess the impact of JWKS caches, local validation, introspection, login sessions, and offline tokens.
- Plan key rotation, removal of trust in old keys, verification across each relying party, and post-incident recovery.

## 1. Identify Precisely What Was Compromised

Saying "a Keycloak key leaked" is insufficient to decide the response. You must determine what material was exposed, what actions it enables, and which systems trust it.

| Compromised material | Capability an attacker can gain | Scope to investigate first |
|---|---|---|
| Realm signing private key | Forge signatures matching the public key trusted by recipients | Token types, assertions, and verifiers using that key |
| Secret used for symmetric signing | Verify and create signatures with the same secret if algorithm and config permit | All parties holding and using that secret |
| Client secret | Impersonate the confidential client at endpoints accepting that auth method | Client, service account, grants, token exchange, and permissions granted to the client |
| Client authentication private key | Impersonate clients using that key, e.g., signed JWT client auth | Client and trust stores holding the corresponding public key |
| Specific access token | Use the token's permissions until expiration or recipient rejection | Subject, audience, permissions, and services accepting the token |
| Refresh token or offline token | Request new tokens per session state and active policies | Session, client, user, and subsequent derived tokens |
| Public key or public JWKS document | Cannot forge signatures from the public key alone in secure cryptography | Verify whether private key actually leaked or only inherently public data |
| Decryption private key | Decrypt data encrypted for that key if ciphertext and conditions are available | Captured encrypted data, protocol, and key management |
| Realm admin privilege or execution access on Keycloak host | Alter trust configs, grant permissions, extract secrets, or keep using signing capability | Both control plane and infrastructure, not limited to one key file |

**A leaked client secret does not automatically imply the ability to sign every realm access token.** An attacker must use endpoints, grants, and permissions allowed by configuration. Conversely, a leaked realm signing private key can permit crafting tokens that locally validating services trust even with no corresponding login or token-issuance event in Keycloak.

If Keycloak or its host remains under attacker control, rotating keys within that same environment may leave the new key exposed to misuse. Restoring control of the system is part of key incident handling.

## 2. Why a Valid Signature Is Not Enough to Trust a Token

In OIDC, access tokens and ID tokens are typically signed. Verifiers use a public key bound to the issuer to check the signature, then check conditions such as issuer, audience, time, token type, and authorization policy.

When a private key is compromised, an attacker can craft tokens with arbitrary claims and a signature valid under the corresponding public key. An API seeing only the token and trusted key set may be unable to distinguish this token from a legitimate one.

```mermaid
sequenceDiagram
    participant KC as Keycloak
    participant A as Holder of leaked private key
    participant API as Locally validating JWT API
    participant JWKS as Trusted public key source
    API->>JWKS: Load issuer public key
    KC-->>API: Valid token signed with key K1
    A-->>API: Self-crafted token, also signed with K1
    Note over API: Both can pass signature verification
    Note over API: Must remove trust in K1 and check all other constraints
```

The attacker must still satisfy conditions the recipient actually enforces. For instance, an API requiring an exact `iss`, `aud` containing the API name, and an allowlisted algorithm. However, claim values do not become trustworthy simply because they are signed with a compromised key.

### Role and Limitations of `kid`

`kid` is an identifier helping select a verification key. It is not a secret, proof of issuer origin, or an independent security boundary.

- `kid` is supplied by the token sender in the JOSE header and must be treated as untrusted input prior to validation.
- Changing `kid` while continuing to use the same compromised private key does not restore security.
- Blocking a single `kid` string may be insufficient if a verifier tries multiple keys, uses aliases, or ignores `kid` during key selection.
- Verifiers must bind keys to the issuer and allowed algorithms rather than trusting an arbitrary key pointed to by the token.

During investigation, map **issuer + key material / public-key fingerprint + algorithm + verifiers**. Use `kid` as a cross-reference index.

## 3. Scoping Impact Across Six Dimensions

A useful conclusion must answer "who can do what, on which systems, during what time window, based on what evidence".

### 3.1. Realms, Tenants, and Identity Providers

List the realm owning the key, issuer URLs, and everywhere the key is reused. Realms with distinct issuers are not inherently affected identically.

If each realm has independent keys and recipients validate issuer properly, compromising realm A's key does not automatically allow forging tokens for realm B. Scope expands when:

- Multiple realms or environments reuse the same private key.
- A trust store accepts the same public key for multiple issuers.
- Applications skip or loosely validate `iss`.
- The compromised realm acts as a federated identity source for other realms or apps.
- The attacker also gained admin privileges or infrastructure access holding other keys.

With Keycloak acting as an identity broker, identify trust direction. A compromised signing key of an external identity provider can lead to forged logins into Keycloak via that provider. A compromised Keycloak signing key affects parties trusting tokens or assertions issued by Keycloak. Both directions require different containment measures.

### 3.2. Artifact Type and Purpose

Do not lump every token string into one category.

| Artifact | Risk to assess when related key leaks | Conditions to verify |
|---|---|---|
| Signed access token | Forged identity, roles, scopes, or API access | Which key signs; how APIs check `iss`, `aud`, algorithm, time, and permissions |
| Signed ID token | Forged login info causing an app to establish a session | Whether RP verifies flow state, nonce, audience, issuer, and login context |
| Refresh token | Abuse of obtaining new access tokens | Whether Keycloak accepts the token and related session/client state |
| Offline token | Maintaining token issuance outside normal online session lifecycle | Offline sessions, expiration policy, revocation, and client permissions |
| Action token | Abuse of flows such as email verification or account actions if that token type uses the compromised key | Action type, additional conditions, lifetime, and token usage state |
| Signed SAML assertion or response | Forged login at service providers trusting that key | Actual key used, metadata/trust store, audience, recipient, and request/response checks |
| JWT signed by another system | Not directly forged with a Keycloak key not used by that system | Whether keys, brokers, or related trust chains are shared |

**Do not conclude that being able to sign a refresh token means Keycloak will definitely issue new tokens.** Refresh endpoints may also check session, client, user status, and other conditions. Test against the running version and configuration. At the same time, do not rely on this observation to overlook the risk of self-crafted access tokens at locally validating APIs.

Similarly, being able to create a validly signed ID token does not prove every application can be forged into logging in. Token reception flows and login bindings still play a role. If a forged login already created an application session, that session may persist after the old key is removed.

### 3.3. Verifiers and Key Distribution Method

Inventory both direct and intermediate components:

- API gateways, authenticating reverse proxies, and individual resource servers.
- Web applications handling logins and issuing their own session cookies.
- Internal services using the same issuer despite low traffic.
- Background jobs, operational tools, and partner systems.
- SAML service providers with manually configured metadata copies or certificates.

For each party, record whether it loads keys via dynamic JWKS, static files, config variables, secret stores, or SAML metadata. One service having updated keys does not represent the entire cluster or remaining services.

### 3.4. Time Windows

Separate the following milestones:

| Milestone | Meaning |
|---|---|
| Earliest possible exposure time | Lower bound for investigation based on available evidence |
| Detection time | When operations became aware of the incident |
| Leak containment time | When unauthorized extraction or key usage path was blocked |
| Time Keycloak stopped signing with old key | Stops new legitimate issuance using that key |
| Time each verifier stopped trusting old key | Stops accepting tokens using that key at each party |
| Time resulting sessions and permissions were remediated | Closes residual impact from successful accesses |

Do not use detection time as the default start point. A backup or build artifact containing the private key may have existed for weeks earlier.

Do not use active-key change time as the default end point. Forged tokens can still be created with the old key as long as recipients still trust it.

### 3.5. Permissions That May Be Forged or Appropriated

For a compromised signing key, do not merely list users with active sessions. At APIs trusting roles in JWTs, an attacker can attempt crafting `sub`, roles, or scopes that never appeared in Keycloak's token-issuance history.

Actual scope depends on how APIs enforce permissions. If an API checks additional permissions in a business database, account status, tenant, or independent policy, some actions may still be blocked. Those checks must be verified with evidence, not assumed.

For a compromised client secret, focus on service account roles, client scopes, enabled grants, exchange or impersonation permissions if configured, and resources accessible to that client.

### 3.6. Evidence and Confidence Levels

Separate conclusions into three categories:

1. **Potentially affected:** trusts the compromised key or accepts the leaked credential.
2. **Suspicious activity observed:** anomalous claims, access sources, frequencies, or behaviors appear.
3. **Confirmed exploited:** evidence shows unauthorized access or modification succeeded.

A locally validated forged token may leave no login or token-issuance event in Keycloak. Absence of a corresponding Keycloak event is an investigative signal, not proof that APIs were never accessed.

## 4. Major Trap: Token Lifetime Does Not Bound a Compromised Key

For legitimately issued tokens, `exp` along with clock skew and recipient policy limits usage duration. When the private key is compromised, an attacker can choose `exp` themselves on forged tokens.

Suppose a realm configures 5-minute access tokens. This governs tokens legitimately issued by Keycloak. It does not force an API checking only signature and `exp` to reject a forged token with a 30-day lifetime.

For an independent time bound, recipients must actually enforce corresponding rules, such as capping permitted lifetime length and token freshness, or blocking the compromised key. Even with a lifetime length cap, an attacker can continuously craft new tokens while the key remains accepted.

### `iat` Cannot Be Trusted to Determine When a Forged Token Was Created

`iat` is a claim set by the signer. After key compromise, an attacker can set fake issuance times, including backdating.

Therefore:

- Do not exclude tokens from investigation scope merely because `iat` precedes estimated exposure time.
- Do not view realm/client not-before as the sole defense against a compromised signing key.
- Do not use a formula like "detection + access token lifespan" as a general safe milestone.

Not-before is useful for parties that receive and enforce this policy, particularly for handling old legitimate tokens. A locally validating JWT API may not receive that update. And checking timestamps does not replace removing a key an attacker can still use to sign.

## 5. JWKS Caching and Old Keys in Passive State

In routine rotation, Keycloak can sign new tokens with a new key while continuing to publish the old key so recipients validate unexpired tokens. This supports system continuity.

When the old private key is compromised, continuing to trust the old public key equates to continuing to allow a source capable of forging identities.

Distinguish three actions:

1. **Stop using the old key for signing:** new legitimate tokens move to another key.
2. **Stop supplying the old key in the trust source:** JWKS or metadata no longer advertises that key per selected configuration.
3. **Force verifiers to reject the old key:** caches, static configurations, and all running replicas have actually applied the change.

These three actions do not necessarily complete simultaneously. Names and effects of key provider options must be verified on the running Keycloak version. Verify results in JWKS, new tokens, and each recipient rather than inferring from configuration labels.

### Questions You Must Answer About Caching

- How long is cache TTL and does it honor cache headers?
- Does it keep stale keys when JWKS refresh fails?
- Does it reload only upon seeing an unknown `kid`? Tokens using the old `kid` might not trigger a reload.
- Is there an active refresh or key eviction mechanism?
- Are there replicas, deployment regions, or long-lived workers that have not received the new configuration?
- Are there services statically pinning public keys or certificates via config?

If an API still accepts tokens using the old key from cache, checking JWKS in a browser and seeing the old key gone is not enough to close the incident.

## 6. How Much Do Token Revocation, Logout, and Introspection Solve?

### Logout and Session Revocation

Logging out or revoking sessions can block operations dependent on session state, such as many token-refresh cases. It also helps address hijacked sessions.

However, an API checking only signature, claims, and time of an access token does not necessarily know the session was revoked. That API can still accept the token until its own validation conditions are no longer met.

With a compromised signing key, simultaneously address:

- Trust in the key across recipients.
- Potentially hijacked sessions and credentials.
- Application sessions or business permissions created from forged logins.

### Introspection

Introspection delegates token state decisions back to the authorization server's endpoint. It can help recipients enforce checks that local JWT validation does not inherently possess.

Do not treat introspection as an absolute guarantee that every JWT self-signed with a compromised key will be rejected. Outcome still depends on token type, session checks, version, configuration, and whether the authorization server still trusts that key. If the realm or infrastructure remains compromised, the introspection decision itself is no longer an independent trust anchor.

If using introspection as part of incident response, test:

- Valid tokens before and after revocation time.
- Tokens using the old key after key configuration changes.
- Behavior when the introspection endpoint is unreachable.
- Cache duration of `active` results at gateways or resource servers.
- Load capacity and latency impact when introspection traffic rises.

A policy of ignoring check errors to continue permitting access can defeat this control.

### Offline Tokens

Offline tokens must be inventoried separately along with offline sessions. Do not assume logging out online sessions eliminates all ability to obtain new tokens via offline tokens.

Lifetime and revocation behavior depend on active offline session and client policies. During investigation, verify these states at Keycloak and test refresh after revocation. Do not use access token lifetime to infer offline access duration.

## 7. Assessment and Response Procedure

### Step 1: Confirm Compromised Material and Preserve Evidence

Record the key/secret type, involved realm/client, algorithm, public-key fingerprint, key provider ID, leak source, and evidenced timestamps.

Preserve audit logs, relevant configurations, deployment details, and evidence of where keys resided. Do not copy private keys or full bearer tokens into tickets, chat, or general reports. For correlation, use safe identifiers and traces, storing sensitive material in a controlled investigation area.

### Step 2: Inventory Relying Parties

An investigation table can be used:

| Recipient | Issuer/realm | Data type | Key source | Cache | Additional checks | Old-key block status |
|---|---|---|---|---|---|---|
| Public gateway | learning realm | Access token | JWKS | Needs verification | Audience, scope | Unverified |
| Grading API | learning realm | Access token | JWKS | Needs verification | Tenant and business perms | Unverified |
| Admin portal | learning realm | ID token | OIDC library | Needs verification | Flow nonce, app session | Unverified |
| Partner system | learning realm | SAML assertion | Statically configured cert | Does not auto-update | Audience, recipient | Needs coordinated update |

Do not mark "safe" merely because a recipient uses a popular library. Determine actual configuration and verify behavior.

### Step 3: Block Exploitation Path and Restore Safe Signing

If the realm signing private key is compromised:

1. Block the leak vector or unauthorized access; remediate affected accounts and infrastructure.
2. Create or bring a new key into service in a controlled environment.
3. Switch legitimate issuance to the new key and verify new tokens carry the right signature.
4. Remove trust in the old key at distribution sources and recipients.
5. Accept that valid tokens signed with the old key may also be rejected; prepare to require re-authentication and handle disruption.

If only a client secret was compromised, focus on rotating the client secret or credential, blocking abused grants/permissions, revoking related sessions/tokens, and auditing client activity. Replacing the entire realm signing key does not directly stop authentication using the old client secret.

### Step 4: Verify Each Recipient

In an authorized test environment, prepare a targeted test suite:

| Check | Expected post-remediation result |
|---|---|
| Valid token using new key, right issuer/audience | Accepted per actual permissions |
| Unexpired token signed with compromised key | Rejected at all parties where trust was removed |
| Token with wrong issuer or audience | Rejected even if signature matches a known key |
| Expired token or disallowed algorithm | Rejected |
| Refresh/offline token from revoked session | Does not issue new tokens per verified revocation policy |
| App session identified as unauthorized | No longer permits operations |
| Replica newly restarted or losing JWKS connectivity | Follows chosen safe policy; does not restore old key |

Do not craft tokens with admin privileges on a production system merely to prove risk without corresponding test authorization. Use test accounts and isolated resources to verify old-key rejection mechanisms.

### Step 5: Investigate Realized Impact

Correlate logs across APIs, gateways, applications, Keycloak, and business data. Look for signals such as:

- Subjects or roles inconsistent with account configuration at the corresponding time.
- `iss`, `aud`, `azp`, scopes, or token lifetimes differing from normal valid patterns.
- Privileged access without the expected login or token-issuance sequence.
- Use of locked identities or accounts with revoked permissions.
- Creation of admin accounts, role/group edits, client config changes, added identity providers, or secret changes.
- Data exports, payment detail modifications, or sensitive business actions.

Anomalous claims are signals, not perfect classifiers. An attacker can mimic normal claim patterns. Conclusions must combine authentication evidence with business outcomes.

### Step 6: Remediate Persistent Effects

A forged login can create an application session cookie; an API call can create a dedicated API key, new account, or permanent privilege grant. Removing the old public key does not automatically undo those changes.

Review and revoke unauthorized derived assets, restore configurations, assess accessed data, and confirm no related persistence paths remain.

## 8. Example: A Learning Realm and Three Verification Systems

A learning platform has realm `learning`, signing key K1, and three systems:

- A gateway fetching JWKS automatically.
- A grading API validating JWTs inside each replica.
- A partner reporting system accepting SAML with manually configured certificates.

At 10:00, operations discovers private key K1 inside a downloadable deployment package. That package has been present since 08:00. The team creates K2, switches new signing at 10:10, and stops publishing K1 at 10:15.

Cache investigation shows:

| System | Observation | Conclusion |
|---|---|---|
| Gateway | K1 tokens rejected from 10:18 | This point blocks K1 signatures after verification milestone |
| Grading API | One replica still accepts K1 tokens at 10:25 | Exposure remains open at that replica |
| Partner reporting | K1 certificate remains in trust store | Risk of accepting K1 assertions continues if configuration uses this key |

Three conclusions to avoid:

1. "Access tokens live 5 minutes so risk ends at 10:15." Forged tokens can carry attacker-chosen `exp`.
2. "JWKS no longer has K1 so everywhere is safe." Cached copies and static trust stores may not have changed.
3. "Keycloak has no weird logins so no unauthorized access occurred." Forged tokens can go straight to APIs.

A sounder conclusion: investigation scope starts at least at 08:00 per current evidence; the gateway has evidence of rejecting K1 from 10:18; the grading API and partner still require remediation. Simultaneously check application sessions and business changes occurring within the incident window.

If it is later discovered that the deployment package was built from an older backup, the investigation start point must be expanded. Do not keep the original scope merely because an initial report was issued.

## 9. Reading Metadata and JWKS to Aid Investigation

The commands below read only public information of an example realm; substitute hostname and realm for the authorized environment under inspection. Do not use this output to infer the private key is still safe.

```bash
# Read the discovery document to see published issuer and JWKS address.
curl --fail --silent --show-error \
  'https://sso.example.com/realms/learning/.well-known/openid-configuration' \
  | jq '{issuer, jwks_uri}'

# Inventory public keys currently published at the verified endpoint.
curl --fail --silent --show-error \
  'https://sso.example.com/realms/learning/protocol/openid-connect/certs' \
  | jq '.keys[] | {kid, kty, alg, use}'
```

These commands answer "what Keycloak currently publishes". They do not answer "what each verifier currently holds in memory". To know which keys are truly trusted, inspect caches/configurations or observe verification outcomes at recipients.

If decoding JWTs to inspect headers and claims during investigation, note clearly that it is **unauthenticated data** until signature verification and related constraints are completed. Avoid pasting real bearer tokens into online decoding tools.

## 10. When Can Emergency Handling Be Closed?

Closure criteria must rest on system behavior, not solely on having created a new key:

- Leak path and unauthorized key usage rights are blocked; the environment creating/using the new key is under control.
- In-scope recipients reject the compromised key, including caches, replicas, and static trust stores.
- Affected tokens/sessions have been handled by type, with refresh and offline access verified where applicable.
- Application sessions, credentials, and permissions derived from unauthorized access have been reviewed.
- Time windows, confidence levels, evidence, and unverified items are documented.
- Legitimate operations with the new key have been tested to confirm service restoration.

If a partner or low-traffic service has not been verified, document the open scope and apply appropriate blocking/isolation options. Never treat lack of data as proof of safety.

## 11. Hardening Design Post-Incident

After containing the incident, valuable improvements include:

- Use independent keys across environments and appropriate trust domains, avoiding broad private key reuse.
- Restrict private key exportability; consider dedicated key storage and usage systems per operational requirements.
- Inventory verifiers, key sources, and caching mechanisms so emergency trust removal is possible.
- Validate issuer, audience, and algorithm at each API; never let tokens dictate trusted key sources.
- Minimize client and service account permissions, restricting grants and token exchange paths as needed.
- Log enough to link authentication to business actions without storing raw bearer tokens or secrets.
- Conduct emergency rotation drills covering old-key rejection, offline session handling, and SAML partner updates.

The core point is separating two goals: **restoring issuance with a safe key** and **forcing all recipients to stop trusting the compromised key**. Scope assessment of affected tokens is complete only when considering authentication systems, session states, and realized business impact.
