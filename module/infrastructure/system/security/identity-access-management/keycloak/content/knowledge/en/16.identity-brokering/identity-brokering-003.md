# Configuring Metadata, Endpoints, Secrets, and Trusted Keys

## Objectives and Context

In **Identity brokering**, Keycloak receives authentication results from an external identity provider and then issues identities to its own applications. For this process to be secure, Keycloak must know who it is communicating with, where to send requests, what credentials to use to authenticate itself, and which keys to use to verify responses.

Four configuration groups are frequently confused: metadata, endpoints, client credentials, and trusted keys. A successful HTTPS connection does not prove a token has the right issuer. A valid signature is meaningless if the verification key is fetched from a source chosen by an attacker. Metadata full of endpoints does not substitute for registering the right callback either.

This lesson presents OIDC and SAML configuration in Keycloak using language-agnostic principles suitable for single-realm or multi-tenant environments, from testing to high-availability cluster operations.

After this lesson, learners will be able to:

- Distinguish Keycloak's role on the external IdP side and on the internal application side.
- Read metadata to identify issuer/entity IDs, endpoints, and signing keys.
- Register correct callbacks, protect credentials, and establish trustworthy key sources.
- Test signatures, audiences, transaction correlation, and misconfiguration cases.
- Prepare secret, certificate, and signing key rotations without losing trust control.

## 1. Two Trust Sides of Keycloak

```mermaid
flowchart LR
    A[Application] -->|Login via OIDC/SAML| K[Keycloak realm]
    K -->|Broker: OIDC client or SAML SP| I[External IdP]
    I -->|Verified authentication result| K
    K -->|Keycloak token/assertion| A
```

On the application side, Keycloak is the identity provider. On the external provider side, Keycloak is an OIDC client or SAML service provider. Configurations on the two sides are related but not identical.

| Component | External IdP Side | Application Side |
|---|---|---|
| OIDC Issuer | External IdP's issuer | Keycloak realm's issuer |
| OIDC Client ID | Keycloak's registered identifier at external IdP | Application's identifier at Keycloak |
| Callback | Keycloak's broker endpoint | Application's callback endpoint |
| Verification Key | External IdP's signing key | Keycloak's signing key |
| SAML Entity ID | IdP's Entity ID and broker SP's Entity ID | Entity ID per Keycloak–application relationship |
| Secret/Private Key | Credential Keycloak uses with external IdP | Application credential when required |

Do not place an internal application's client secret into the broker configuration simply because both use OIDC. Do not use Keycloak's JWKS to verify an ID token issued by another IdP.

## 2. Four Configuration Groups and Protection Responsibilities

| Group | Examples | What Needs Protection? |
|---|---|---|
| Metadata | OIDC discovery document, SAML metadata XML | Authenticity, integrity, exact environment, and exact partner |
| Endpoints | Authorization, token, JWKS, SSO, SLO, ACS | Destination, HTTPS, binding/method, and connectivity |
| Secrets/Credentials | Client secret, private key, client auth certificate | Confidentiality, usage scope, read access, and lifecycle |
| Trusted Keys | JWKS public keys, SAML signing certificates | Origin, intended purpose, algorithm, and rotation |

Public keys do not need to be hidden like private keys, but they must be protected from substitution. An unauthorized change to a verification key can cause the system to accept forged identities.

A server's TLS certificate, a SAML signing certificate, and a JWT signing key may use similar certificate/key formats, yet they serve different layers. Do not swap them simply because they all look like a PEM block.

## 3. Establish the Trust Source Before Importing Metadata

Metadata reduces manual entry but does not create trust on its own. First, you must know that the metadata endpoint or received file genuinely belongs to the intended IdP.

The process should include:

1. Receive the issuer, entity ID, and metadata URL via a trusted administrative channel from the partner.
2. Confirm the environment: production, staging, or specific tenant.
3. Verify HTTPS, hostname, and certificate chain when fetching over the network.
4. Cross-check the issuer/entity ID along with key endpoints and certificates against confirmed information.
5. If metadata is signed, verify it with a pre-trusted trust anchor according to supported mechanisms.
6. Record the owner, retrieval timestamp, and update procedure.

An XML file containing a certificate and self-signed with that very certificate does not prove it belongs to the partner. There must be a way to bind the certificate or metadata source to a party already trusted by the organization.

Do not accept arbitrary discovery URLs from logging-in users and let the server fetch them unchecked. Server-side URL fetching can create SSRF risks, especially if the URL targets internal networks or infrastructure metadata services. Only authorized administrators should configure IdPs; apply egress controls and destination checks according to deployment architecture.

## 4. Reading OIDC Metadata

An OIDC IdP typically exposes a discovery document at a published URL for the issuer. The example below only illustrates common fields, not a complete Keycloak configuration:

```json
{
  "issuer": "https://idp.example.net/realms/workforce",
  "authorization_endpoint": "https://idp.example.net/realms/workforce/protocol/openid-connect/auth",
  "token_endpoint": "https://idp.example.net/realms/workforce/protocol/openid-connect/token",
  "userinfo_endpoint": "https://idp.example.net/realms/workforce/protocol/openid-connect/userinfo",
  "jwks_uri": "https://idp.example.net/realms/workforce/protocol/openid-connect/certs",
  "response_types_supported": ["code"],
  "subject_types_supported": ["public"],
  "id_token_signing_alg_values_supported": ["RS256"]
}
```

### Issuer Is the Issuing Party's Identity

The `issuer` value must correspond to the configured IdP/tenant and match the token's `iss` per protocol rules. Do not disable issuer verification to work around errors caused by using an internal URL, wrong realm, or wrong public hostname.

Two different issuers might run the same software and similar endpoint structures yet still be two separate trust domains. In multi-tenant setups, having the right host with the wrong realm path still means the wrong partner.

### Endpoints Have Distinct Roles

| Endpoint | Typical Accessor | Main Data / Activity |
|---|---|---|
| Authorization | User's browser | Initiates authentication, redirects, and correlates transactions |
| Token | Keycloak via back channel | Exchanges authorization code for tokens and authenticates client per registered method |
| JWKS | Keycloak | Fetches public key set used for signature verification per configuration |
| UserInfo | Keycloak when flow/config uses it | Fetches user details using an appropriate token |
| Logout | Browser or back channel depending on protocol | Participates in logout according to both parties' capabilities |

Do not treat all endpoints as predictable variations of a single base URL. Some providers use different hosts for different functions. Verify that it is a valid partner design, protected by TLS, and allowed by network policy.

Discovery may also advertise token endpoint auth methods, algorithms, PKCE, and other capabilities. Metadata advertising support does not mean the current broker config already uses that capability. Compare against actual options in your Keycloak version.

## 5. Registering Keycloak as an OIDC Client at the External IdP

At the external IdP, create a client registration dedicated to the Keycloak broker. Information typically includes client ID, flow type, client authentication method, and allowed callbacks.

### Callbacks Must Come from Actual Configuration

Keycloak typically displays the redirect URI for an identity provider in the Admin Console. Use that URI when registering with the IdP. A common path format looks like:

```text
https://sso.example.org/realms/learning/broker/workforce/endpoint
```

This is an example. Hostnames, context paths, realms, and aliases depend on deployment; a system may use a different path prefix. Do not copy sample URLs or use the application's callback URL instead of the broker callback.

Callbacks should:

- Use Keycloak's exact public hostname and HTTPS in production.
- Match the IdP's redirect registration rules exactly.
- Have a stable alias; changing the alias can change the callback and affect existing links.
- Not include emails or extra profile info to identify users.
- Avoid broad wildcards unless there is a specific need and corresponding controls.

In a multi-node cluster, typically use the service's public URL behind a load balancer rather than registering per-pod addresses. Proxy, hostname, and path configurations must make Keycloak generate consistent URIs.

### Choosing a Client Authentication Method

Methods may include a secret via a registered method, or private-key authentication if supported by both sides and versions. It must match the IdP's configuration; do not try methods at random and settle on whichever stops erroring.

Client IDs are usually not secret. Client secrets and private keys are secrets. A client authentication secret does not automatically replace the public key used to verify the IdP's signatures. If symmetric algorithms are used in a specific design, evaluate key sharing and algorithm restrictions separately; do not let systems arbitrarily interpret the same key material for different purposes.

With the authorization code flow, verify `state`, `nonce`, PKCE if applicable, token endpoint auth method, and scope requirements. Do not use a secret as a substitute for transaction correlation controls.

## 6. Configuring an OIDC Identity Provider in Keycloak

General procedure:

1. Select the right realm and create an appropriate OIDC identity provider.
2. Set a stable alias containing no secrets or personal data.
3. Import discovery per version capabilities, or enter confirmed endpoints.
4. Configure issuer, client ID, and corresponding auth method/credentials.
5. Enable signature verification and configure the key source/algorithm per supported mechanisms.
6. Select minimal scopes for identity; verify how data is pulled from ID token and UserInfo.
7. Separately configure mappers, first login flow, and account linking policies.
8. Test login with a test account before opening to all users.

Field names, default options, and import behavior can vary between Keycloak versions. Do not assume importing discovery will automatically update every field forever. Determine which fields were saved statically as config and which are dynamically fetched/updated at runtime.

### Token Checks That Must Be Maintained

Verification policy must include appropriate OIDC flow conditions, such as:

- Valid signature using keys from the right IdP and an accepted algorithm.
- `iss` matching the configured issuing party.
- `aud`, and where applicable `azp`, matching the client relationship.
- Expiration and valid time conditions.
- `nonce` or corresponding transaction binding checked per flow.
- User data across sources in the same transaction consistent per protocol requirements.

Do not use UserInfo or an email claim to bypass token verification. Accurate metadata does not make responses received through a browser trustworthy if these checks are disabled.

## 7. JWKS, `kid`, and the OIDC Key Lifecycle

JWKS contains public keys. A token may carry a `kid` in its header to help select the right key. `kid` is a selection hint, not self-proving trust evidence.

Keycloak must fetch keys from the source configured/trusted for the IdP. Do not allow fields like `jku` or `x5u` in untrusted tokens to dictate an arbitrary URL for fetching keys. Never accept a key attached by the token sender solely because it verifies the token's own signature.

### Healthy Rotation Scenario

1. IdP publishes the new public key alongside the old key in JWKS.
2. Verifying parties have the opportunity to retrieve the new key per cache/refresh mechanisms.
3. IdP begins signing tokens with the new key and corresponding `kid`.
4. The old key is retained long enough for already-issued tokens and valid clock skew.
5. The old key is removed on schedule once no longer needed.

Cache details, refresh rates, and handling of unknown `kid` values depend on version/configuration. Test those behaviors rather than assuming key changes are always instantaneous. Fetching JWKS too frequently can also create unnecessary network dependencies and load.

When JWKS is unreachable, a system may continue verifying using cached keys depending on implementation behavior. However, it must never fall back to accepting unverified tokens to keep logins working. Availability must be addressed through proper cache, network, provider, and operational planning.

If statically imported keys are used, a clear update procedure is required. Static keys simplify retrieval sources but easily cause outages when the IdP rotates keys before the broker is updated.

## 8. Reading SAML Metadata

SAML uses XML metadata to describe entities and communication capabilities. For an external IdP, key details typically reside inside `EntityDescriptor` and `IDPSSODescriptor`.

| Field / Element | Meaning |
|---|---|
| `entityID` | Entity identifier; not necessarily a reachable URL |
| `SingleSignOnService` | Login endpoint and supported binding |
| `SingleLogoutService` | Logout endpoint if published/supported |
| `KeyDescriptor use="signing"` | Key/certificate published for signing purposes |
| `KeyDescriptor use="encryption"` | Key/certificate used for encryption per respective role |
| `WantAuthnRequestsSigned` | Preference/requirement regarding request signatures per metadata and partner config |
| `NameIDFormat` | Published NameID formats |

Do not treat `entityID` as an SSO URL. Do not use an encryption certificate in place of a signature verification certificate simply because both appear in the same metadata.

Metadata may contain multiple entities or multiple keys. You must select the exact IdP entity and intended usage. During rotation windows, multiple signing keys coexisting is a valid scenario; do not arbitrarily keep only a single certificate if that contradicts the partner's plan.

Importing metadata is just one configuration step. Confirm whether your Keycloak version auto-updates metadata/certificates or imports only a static snapshot. Do not assume OIDC's JWKS refresh capability means SAML metadata refreshes under the same mechanism.

## 9. Two-Way SAML Metadata Exchange

In the broker relationship, Keycloak is the SAML SP to the external IdP. Thus two sets of information are needed:

- Keycloak receives IdP metadata: entity ID, SSO/SLO, signing keys, and bindings.
- IdP receives Keycloak's SP metadata: SP entity ID, ACS, and corresponding keys/capabilities.

Export SP metadata or take the values displayed by Keycloak via your deployment version's mechanism. Do not use an internal application client's SAML metadata as the broker SP metadata.

### Points to Agree Upon

| Item | What Must Match |
|---|---|
| SP entity ID | Value the IdP uses as audience for assertions sent to the broker |
| ACS | Response-receiving endpoint on Keycloak, exact public URL and binding |
| IdP entity ID | Issuer expected by Keycloak |
| Binding | HTTP-Redirect, HTTP-POST, or other capability both sides actually support |
| AuthnRequest signature | Whether Keycloak signs, what the IdP requires, and which key the IdP uses to verify |
| Response/assertion signature | Keycloak's verification policy and how the IdP signs responses |
| Assertion encryption | If required, IdP must use the right public key and Keycloak must hold the matching private key |
| NameID/attributes | Format and stability needed for user linking |

Keycloak keys used to sign requests or decrypt assertions belong to the SP side. IdP keys used to sign assertions belong to the IdP side. Changing one side may require updating metadata on the other side.

### Validating SAML Responses

Configuration must maintain signature verification per policy, issuer, audience, destination/recipient, time bounds, and request correlation when required by the flow. `InResponseTo` plays a role in SP-initiated flows; IdP-initiated login is a separate option to evaluate, not a reason to drop correlation checks across all flows.

Do not assume the mere presence of a signature element in XML suffices. Supported libraries and flows must verify the exact element used for authentication to avoid accepting unprotected content. Never write a naive XML parser to replace Keycloak's SAML validation mechanisms.

## 10. Managing Secrets and Private Keys

Client secrets, private keys, and passphrases protecting key material must be managed throughout their lifecycle. Never put them into repositories, container images, tickets, or configuration logs.

Determine:

- Who has permission to create, view, update, and revoke credentials.
- Which realm, IdP, and environment a secret is issued for.
- How values are injected into Keycloak.
- Whether databases, exports, backups, and deployment tools retain copies.
- How to test using a new credential and roll back if a switchover fails.

If using a secret store or vault, verify that the corresponding broker/provider config fields actually support that reference mechanism. Do not assume reference syntax that works in another config type automatically works here.

Masking a secret field in the Admin Console does not prove the value is excluded from all exports, backups, or API logs. Test actual behavior with dummy data and protect administrative artifacts at the appropriate sensitivity level.

### Rotating Client Secrets

If the IdP allows two active secrets simultaneously, create the new secret, update the broker, test flows across the cluster, and then revoke the old secret. If only one secret can be active, establish a cutover plan and appropriate maintenance window. Never document a rollback step that is impossible once the old secret has been revoked.

### Rotating SAML Keys

For the IdP's signing key, update the broker's trusted key set using an overlapping schedule if supported. For Keycloak's signing/decryption keys, exchange updated metadata or public keys with the IdP before putting them into active use. Track which keys are active, which verify legacy data only, and when old keys are retired.

Never resolve rotation errors by disabling signature verification. If key compromise is suspected, incident response may require rapid revocation and reviewing active sessions and issued responses rather than following a standard overlapping schedule.

## 11. Networking, Hostnames, and Multi-Node Clusters

Brokering involves both front-channel and back-channel traffic. The browser needs to reach authorization/SSO endpoints; Keycloak nodes need to reach token, JWKS, UserInfo, or other back-channel endpoints used.

Opening an IdP page in a browser does not prove Keycloak can call the token endpoint. Similarly, one node reaching JWKS does not prove every node in the cluster has identical DNS, CA trusts, and egress policies.

Verify:

- DNS and connectivity from the nodes actually handling logins.
- Trust store / trust mechanism per version—never trust all certificates blindly.
- Outbound proxies if required by the environment.
- Timeouts and behavior when the IdP or JWKS is slow.
- System clocks across hosts for token/assertion validity checks.
- Keycloak's public hostname, forwarded headers, and context path.
- Key caching and behavior after configuration updates across the whole cluster.

Only allow egress to destinations required by the architecture. If a provider uses multiple valid hosts, the allowlist must reflect that design; do not accidentally block token/JWKS hosts while allowing only the login host.

## 12. Metadata Does Not Replace Identity Policy

A successfully verified token/assertion proves data came from a trusted party under the configured relationship. It does not automatically answer every business question.

Separately configure:

- Which external identifier is used to link accounts.
- First login flow and how duplicate-email accounts are handled.
- Whether the IdP's email verified status is trusted.
- Which attributes/roles/groups are mapped and which source holds authority.
- Whether authentication level or MFA meets access requirements.
- Attribute sync policy on subsequent logins.

With OIDC, `sub` is meaningful within the issuer's context; emails can change. With SAML, agree on a NameID or identifier attribute with suitable stability. Do not auto-merge users just because two responses share an email if the linking policy lacks sufficiently strong evidence.

Moreover, an external IdP supporting MFA does not mean every transaction used MFA. If the business requires a specific assurance level, agree on how to request and validate assurance data per protocol/implementation capabilities instead of inferring it from the provider's name.

## 13. Testing Configuration and Intentional Errors

This list is for deployment testing and does not assert that all options share identical names or defaults across versions.

| Group | Scenario to Test | Expectation |
|---|---|---|
| Metadata source | Wrong tenant, wrong issuer/entity ID, or altered metadata | Not put into use as the valid partner |
| Callback | Wrong realm, alias, hostname, or unregistered redirect | Rejected per protocol; do not loosen wildcards as a quick fix |
| OIDC signature | Token signed with another key, disallowed algorithm | Authentication fails |
| OIDC content | Wrong issuer/audience, expired, wrong nonce per flow | Authentication fails |
| JWKS | New `kid`, JWKS outage, old key removed | Cache/refresh behavior observed without disabling signature verification |
| Client credential | Wrong secret, revoked secret, wrong auth method | Code exchange fails clearly in sanitized logs |
| SAML signature | Missing/invalid signature per policy | Unprotected data not used for login |
| SAML context | Wrong audience, destination, issuer, or expired | Rejected by applicable checks |
| SAML request | Mismatched response correlation to request | Rejected in flows requiring correlation |
| Cluster | Initiated on node A, callback handled on node B | Operates per cluster design without diverging node configs |
| Rotation | Switching keys/secrets in test environment | Completes as planned with an audit trail |

When testing cryptographic or token errors, use authorized environments and test accounts. Never paste real tokens onto public decoding websites or into tickets for troubleshooting.

## 14. Diagnosing Common Errors

| Symptom | What to Cross-Check |
|---|---|
| Browser reports invalid redirect URI | Broker callback shown in Keycloak, URI registered at IdP, realm/alias, and public URL |
| IdP login finishes but broker errors | Token endpoint, client ID/secret, auth method, state/nonce, and issuer |
| Errors occur only when IdP rotates keys | `kid`, trusted JWKS/certificate set, cache, network, and overlap plan |
| TLS error on back channel | Hostname, certificate chain, trusted CAs, and outbound proxy config |
| SAML reports wrong audience or destination | SP entity ID, ACS, metadata at IdP, and Keycloak hostname |
| SAML errors only when signing requests | Active Keycloak key, exchanged SP certificate, and algorithms/bindings accepted by partner |
| One node succeeds, another fails | Trust config, DNS, egress, clocks, and deployment state/cache |
| User created but wrongly linked | First login/linking policies and mappers; do not check only metadata |

Diagnostic logs should use correlation IDs, appropriate realm/alias, and error types while avoiding raw ID tokens, SAML assertions, authorization codes, or secrets. Distinguish connectivity errors, client authentication errors, response validation errors, and user linking errors; these four categories require different remedies.

## 15. Example Trust Configuration for a Learning Portal

The learning portal uses Keycloak realm `learning`. Employees log in via the corporate IdP with broker alias `workforce`.

A design record might state:

```text
Relationship: Keycloak learning -> IdP workforce production
Protocol: OIDC authorization code
Expected Issuer: https://idp.example.net/realms/workforce
Callback: taken from identity provider configuration on Keycloak
Client ID at IdP: learning-broker
Credential: provisioned via supported secret store/workflow
Key source: confirmed IdP JWKS
Owner: identity management team
Mandatory tests: wrong issuer, wrong audience, new key, new secret, multi-node
```

The record contains no real secrets. The implementation team cross-checks metadata, registers the exact callback, validates tokens, and tests key rotation. Application teams trust only tokens issued by their Keycloak realm; they do not need broker secrets or direct trust in every external IdP's keys.

If migrating to SAML later, entity IDs, ACS, bindings, and metadata/key exchanges must be redesigned according to SAML. You cannot just swap a token endpoint and keep OIDC assumptions intact.

## 16. Principles to Remember

- Importing metadata imports a technical description from a source that must be trusted beforehand; it does not replace the trust decision.
- Issuer/entity ID, endpoints, and callbacks serve distinct roles and must match both environment and tenant.
- Client secrets authenticate Keycloak to the IdP; the IdP's public keys verify responses. Never swap responsibilities.
- TLS certificates, signing keys, and encryption keys protect different layers.
- Public keys require integrity protection; private keys and secrets require confidentiality protection as well.
- Signature verification must accompany appropriate issuer, audience, expiration, and transaction correlation checks.
- Key/secret rotation, caching, and multi-node clusters must be tested prior to production rollout.
- Valid metadata alone is insufficient to link accounts, trust emails, map permissions, or conclude MFA occurred.
