# FAPI and Selecting Profiles Based on Security Requirements

OAuth 2.0 and OpenID Connect (OIDC) provide foundational mechanisms for authorization and authentication. For typical applications, properly implementing the OAuth 2.0 Security Best Current Practice (BCP), OIDC Core, and standard protections can meet security needs. However, for high-value APIs, financial data, payments, or multi-organization ecosystems, systems require a stricter and more consistent set of security requirements.

Financial-grade API (FAPI) is a family of security profiles developed by the OpenID Foundation for APIs with high protection requirements. FAPI selects and tightens OAuth/OIDC mechanisms, defines how components interoperate, and establishes a basis for conformance testing. FAPI is neither a new authentication protocol nor a replacement for OAuth 2.0 or OIDC.

Profile selection must begin with resource risk, transaction types, client types, threat models, and regulatory/business requirements. Do not choose FAPI merely because of the word "financial", and do not cherry-pick a few individual mechanisms and declare the system FAPI-compliant. This lesson belongs to the SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC module: distinguishing the roles of OAuth/OIDC, standard baselines, and FAPI profiles; determining when high protection is needed; understanding mechanisms such as PAR, PKCE, and sender-constrained tokens; and planning implementation and testing. The content applies across platforms and does not depend on Java, Spring, or Spring Security.

## What Problem Does FAPI Solve?

High-value APIs typically face greater risks than an ordinary content-reading application:

- A stolen access token can allow viewing financial data or executing transactions.
- A modified authorization request can trick a user into approving the wrong resource, scope, or transaction details.
- Multiple independent parties participate together: third-party applications, authorization servers, resource servers, banks, or data providers.
- Requests and responses traverse multiple intermediaries, gateways, and different operational infrastructures.
- Organizations need a security contract that can be tested, certified, and verified across multiple vendors.

FAPI provides OAuth/OIDC profiles with elevated security requirements to shrink attack surfaces and improve interoperability among parties. These profiles target environments with sensitive data or transactions, such as open banking, payments, financial services, and APIs of comparable risk.

FAPI does not itself decide who may view an account, transfer limits, or which data is shared. The resource server must still enforce authorization based on user, client, tenant, resource, and transaction context. FAPI raises the security of token issuance and usage flows; business policies remain defined by the API provider's system.

## Distinguishing OAuth 2.0, OIDC, and FAPI

| Component | Primary Goal | Question Answered |
|---|---|---|
| OAuth 2.0 | Resource access authorization | Which APIs is the client allowed to call, and with what scopes? |
| OpenID Connect | User authentication and conveying login claims | Who is the authenticated user in the client's context? |
| FAPI | Security profiles for high-assurance OAuth/OIDC deployments | Which rule set must components follow to reduce risk and interoperate safely? |

A financial application might use OIDC to sign in users, OAuth 2.0 to grant access to data, and FAPI to tighten how authorization requests are made, clients are authenticated, tokens are protected, and APIs are called. FAPI does not turn an ID token into an access token and does not alter the principle that resource servers must accept only access tokens intended for them.

FAPI also does not replace controls outside OAuth/OIDC such as device protection, key management, anti-fraud, business authorization, transaction monitoring, network security, and operational procedures.

## Choosing Protection Levels from Risk

A profile should be selected after assessing the impact if credentials, requests, or sessions are compromised. A practical classification:

| Risk Level | Examples | Implementation Direction |
|---|---|---|
| Low | Public content, non-sensitive data, no write operations | OAuth/OIDC per current BCP, PKCE when using authorization code, exact redirect URIs, narrow token audience/scopes |
| Medium | Personal profiles, internal data, recoverable update operations | Add appropriate client authentication, refresh token rotation or sender constraints, session controls, monitoring, and revocation |
| High | Financial data, account details, payments, or transaction commands | Evaluate appropriate FAPI profile, mandate PAR and profile-specific controls, sender-constrained tokens, strong client authentication, conformance testing, and transaction monitoring |
| Very high or specifically regulated | High-value transfers, regulated open finance ecosystems, multi-party environments | Use the profile/version mandated by regulators or the ecosystem; add transaction confirmation, risk engines, audits, and incident response processes |

This is an assessment framework, not a legal taxonomy. Regulatory mandates, ecosystem agreements, data policies, and threat models may compel a specific profile even when an application appears simple.

## Profiles and How to Choose

### OAuth/OIDC Baseline per BCP

This is the foundation for most deployments. Systems must follow the OAuth 2.0 Security Best Current Practice, OIDC Core if login is involved, and related RFCs/profiles.

Baseline essentials include:

- Use Authorization Code Flow with PKCE, preferring S256.
- Do not use Implicit Grant or Resource Owner Password Credentials Grant for new applications.
- Strictly validate redirect URIs and prevent open redirects.
- Bind authorization responses to transactions with state; use nonce for OIDC as required.
- Verify issuer, audience, signature, expiration, and token type.
- Restrict scopes/resources and protect refresh tokens.
- Use TLS and client authentication appropriate to the client type.

BCP is a general security foundation; following it does not automatically equate to FAPI compliance.

### FAPI 1.0

FAPI 1.0 includes profiles such as Read-Only and Advanced, built for financial API ecosystems already deployed on this version. Advanced introduces stronger requirements for OAuth flows, client authentication, requests/responses, and token protection compared to the regular baseline.

If an ecosystem or integration contract requires FAPI 1.0, you must implement the exact required version, profile, errata, and conformance test suite. Do not selectively pull requirements from FAPI 2.0 into FAPI 1.0 and call the result compliant.

### FAPI 2.0 Security Profile

FAPI 2.0 Security Profile is a newer profile designed to protect high-risk APIs with modern OAuth requirements. Core mechanisms include authorization code, PKCE, Pushed Authorization Requests (PAR), strong client authentication, and sender-constrained access tokens per supported profiles/configurations.

When choosing FAPI 2.0, rely on the exact profile documentation and version accepted by the ecosystem. Do not infer that every extension common in FAPI 1.0 Advanced—such as a specific authorization response style—is automatically identical in FAPI 2.0. Implement the exact MUST/SHOULD requirements of the chosen version.

### FAPI 2.0 Message Signing

Message Signing is an additive profile for cases requiring application-level message integrity and origin protection—for instance, messages that must be signed and verified independently of the transport channel. This differs from merely verifying an access token.

Not every FAPI-enabled API needs Message Signing. Select it only when threat models and business needs require message-level signatures and participating parties can manage keys, canonicalization, signature verification, and certificate lifecycles. Message Signing does not replace TLS, OAuth authorization, or resource server permission checks.

## Key Mechanisms in High-Security Profiles

FAPI leverages OAuth/OIDC standards and related RFCs. Understand each mechanism's goal instead of treating them as interchangeable checkboxes.

| Mechanism | Related Standard | Role in Request Protection |
|---|---|---|
| Authorization Code + PKCE | OAuth 2.0 and PKCE | Binds the authorization code to the transaction-initiating client |
| Pushed Authorization Requests (PAR) | RFC 9126 | Sends authorization parameters over the back-channel to the authorization server; browser carries only a reference request_uri |
| JWT-Secured Authorization Request (JAR) | RFC 9101 | Wraps request parameters in a signed and/or encrypted request object per configuration |
| Sender-constrained tokens via mTLS | RFC 8705 | Binds tokens to client certificates to mitigate token copying and reuse elsewhere |
| DPoP | RFC 9449 | Uses proofs signed by a client key to bind tokens/requests to the key holder |
| Rich Authorization Requests (RAR) | RFC 9396 | Expresses structured fine-grained permissions, such as specific transaction types or resources |
| OAuth 2.0 Authorization Server Metadata | RFC 8414 | Advertises authorization server endpoints and capabilities via metadata |

A profile may require or restrict how specific mechanisms are used. Always check the exact FAPI specification and ecosystem profile; do not assume every mechanism in the table is mandatory in every profile.

## PAR: Moving Authorization Requests Out of the Front-Channel

In the standard flow, the browser is redirected to the authorization endpoint with multiple parameters such as client_id, scope, redirect_uri, state, and code_challenge. These parameters pass through the front-channel and can appear in URLs or navigation history.

Pushed Authorization Requests (PAR) allows the client to send authorization parameters directly to the authorization server's PAR endpoint over a protected back-channel. The server validates client/request and returns a short-lived request_uri. The browser is then directed to the authorization endpoint with client_id and request_uri instead of carrying the entire authorization request.

~~~mermaid
sequenceDiagram
    participant C as OAuth client
    participant AS as Authorization server
    participant B as Browser
    participant U as User
    C->>AS: PAR request via back-channel
    AS->>AS: Verify client and request parameters
    AS-->>C: request_uri and expires_in
    C->>B: Open authorization endpoint with request_uri
    B->>AS: Referenced authorization request
    AS->>U: Authentication and consent
    AS-->>B: Redirect with authorization response
    B-->>C: Callback to redirect URI
~~~

PAR reduces exposure or modification of authorization parameters on the front-channel and enables early validation by the authorization server. However, PAR does not automatically protect subsequent steps: clients still need PKCE, state, exact redirect URIs, response verification, and token protection.

request_uri is a time-limited reference, not an access token. Clients must use the exact URI returned by the PAR endpoint and respect provider lifetimes and usage rules. Never fabricate a request_uri or reuse an expired request.

## JAR: Protecting Authorization Requests with Request Objects

JWT-Secured Authorization Request (JAR) enables wrapping authorization parameters inside a JWT request object. Depending on configuration, the request object can be signed to prove origin/integrity and encrypted to protect contents.

JAR allows the authorization server to validate the request object against the registered client/key. PAR and JAR can be combined when required by a profile: the client submits the request object via the PAR endpoint, and the browser only references the request already pushed to the server.

A request object signature does not replace verifying the authorization response, PKCE, or access tokens. Systems must agree on algorithms, keys, lifetimes, audience, and request object processing rules per profile; never accept arbitrary JWT requests from clients.

## Sender-Constrained Tokens: Reducing Bearer Token Replay Risk

Bearer access tokens can be used by any party possessing the token. If a token is extracted from logs, memory, proxies, or devices, an attacker can attempt to replay the token from another machine before it expires.

Sender-constrained tokens bind the token to a key or certificate. When using the token, the client must prove corresponding possession:

- **mTLS-bound token:** the client presents a certificate/private key in TLS; the resource server verifies the token is bound to that certificate.
- **DPoP-bound token:** the client creates a fresh proof JWT for the request using a private key; the resource server verifies the proof and token binding.

Sender constraints make standalone stolen tokens hard to use elsewhere. They do not protect when an attacker controls both the client and its keys, or can trick the legitimate app into signing proofs on its behalf. Keys must be protected, rotated, and revoked; the resource server must actively verify the binding rather than accepting the token as an ordinary bearer token.

## Strong Client Authentication

Confidential clients must prove their identity at the token endpoint and other endpoints per profile requirements. Methods may include:

- private_key_jwt: client signs an assertion with a registered private key; the authorization server verifies with the public key.
- mTLS client authentication: client presents a trusted certificate during the TLS handshake.
- Client secret-based authentication only when allowed by profile and policy; requires secure secret management and rotation.

Public clients such as SPAs or native apps cannot keep shared client secrets confidential. Never embed secrets into binaries or JavaScript and treat that as strong client authentication. For public clients, follow profile-permitted client identification and protection controls, including PKCE and sender constraints/rotation where applicable.

## Scope, Resource, and Fine-Grained Permissions

High-security profiles do not automatically make scopes accurate. Clients still must request minimal permissions, and resource servers still must enforce permissions on specific objects.

Coarse-grained scope example:

~~~text
accounts.read
payments.create
payments.status.read
~~~

For sensitive operations, scopes may be insufficient to accurately describe a transaction. Rich Authorization Requests (RAR) enables expressing structured authorization_details—such as transaction type, source account, beneficiary, or transaction limits—using a schema agreed upon by the authorization server and resource server.

RAR does not automatically guarantee the user confirmed transaction details. Applications must clearly display critical details, bind consent to exact contents, and have backends verify permissions/transactions. Never trust account or beneficiary details solely from the client without server-side validation.

## Choosing FAPI 1.0 or FAPI 2.0

The decision depends on ecosystem mandates, provider capabilities, and system lifecycle:

| Criterion | FAPI 1.0 | FAPI 2.0 |
|---|---|---|
| Common scenario | Ecosystems already deployed on FAPI 1.0 profiles, contracts, or regulations mandating this version | New designs or upgrades to a more modern profile when the ecosystem/provider supports it |
| Profiles | Read-Only and Advanced | Security Profile; Message Signing is a separate profile when message protection is required |
| Compliance | Must strictly follow the exact required version/errata | Must strictly follow the accepted FAPI 2.0 profile and version |
| Upgrade | May need maintenance for compatibility with existing partners | Requires verifying support for PAR, PKCE, sender constraints, client auth, and conformance suites |
| Risk | Incorrect implementation or mixing requirements across versions | Assuming new profiles are automatically backward-compatible or fully supported by every provider |

Do not choose a profile based solely on version numbers. Before upgrading, build a partner matrix and confirm the authorization server, clients, gateways, resource servers, libraries, and certification systems all support the same profile.

## Profile Selection Workflow

A selection process can follow these steps:

1. **Classify data and actions:** determine whether APIs only read public data, handle personal data, or execute financial/write transactions.
2. **Assess impact:** estimate damage if credentials, requests, or sessions are compromised.
3. **Build threat model:** evaluate attackers across browser, device, network, client, authorization server, resource server, and intermediaries.
4. **Identify external requirements:** regulations, partner contracts, open banking/open finance ecosystems, and mandatory profile versions.
5. **Select baseline:** apply OAuth 2.0 Security BCP and OIDC Core first; identify gaps relative to risk level.
6. **Choose FAPI profile:** use FAPI 1.0 if mandated by the ecosystem; evaluate FAPI 2.0 Security Profile for new/high-risk deployments when parties support it.
7. **Select needed extensions:** PAR/JAR, mTLS or DPoP, RAR, and Message Signing per profile requirements and threat model.
8. **Verify provider capabilities:** check endpoints, algorithms, client authentication, token binding, metadata, and error behavior.
9. **Conformance testing:** run appropriate conformance tests, verify negative cases, and run end-to-end integration tests with partners.
10. **Operate and monitor:** manage keys, certificates, token lifetimes, revocation, anomalous events, and incident response processes.

~~~mermaid
flowchart TD
    A[Classify APIs and data] --> B[Impact assessment and threat model]
    B --> C{Regulatory/ecosystem mandates?}
    C -- Yes --> D[Select exact mandated profile/version]
    C -- No --> E[Apply OAuth BCP and OIDC baseline]
    E --> F{High risk level?}
    F -- Yes --> G[Evaluate FAPI 2.0 Security Profile]
    F -- No --> H[Keep baseline and appropriate controls]
    D --> I[Verify capabilities across parties]
    G --> I
    H --> I
    I --> J[Conformance and negative testing]
    J --> K[Deploy, monitor, and respond]
~~~

## Conformance and Negative Testing

FAPI has specific requirements; testing only happy paths is insufficient. You must also test malformed requests, invalid tokens, and non-compliant components.

Test categories:

- PAR requests missing mandatory parameters, wrong client authentication, expired request_uri, or improper reuse.
- PKCE missing code_verifier, verifier mismatching challenge, or disallowed challenge method.
- Redirect URI not matching exact registration, open redirects, or authorization responses sent to another client.
- Invalid issuer, audience, signature, expiration, or token type.
- Sender-constrained tokens sent without appropriate proof/certificate.
- DPoP proofs with wrong method/URL, expired, replayed, or invalid nonce when nonces are required.
- Client assertions expired, wrong audience, wrong issuer/subject, or replayed.
- Scope/resource/authorization_details exceeding grant or mismatching approved transaction.
- Signing keys or certificates rotated, expired, or revoked.
- Resource server receiving direct requests bypassing gateways or policy enforcement points.

Conformance testing validates adherence to a profile using the corresponding test suite. It does not replace threat modeling, application security testing, production configuration audits, or operational reviews. Certification of a single product also does not prove an entire integrated system is configured securely.

## Operating Keys, Certificates, and Tokens

High-security profiles raise key and certificate management demands. Organizations must:

- Store private keys in HSMs, key management services, or protections appropriate to the client type.
- Never share a single private key across multiple clients or unrelated environments.
- Maintain processes for public key registration, rotation, revocation, and recovery upon compromise.
- Track mTLS certificate expiration to prevent outages from expired certificates.
- Restrict algorithms and key lengths per profile, cryptographic standards, and organizational policy.
- Keep client assertions, DPoP proofs, authorization codes, and tokens out of logs.
- Set appropriate access token lifetimes; refresh tokens must rotate or be sender-constrained per profile/policy.
- Maintain grant/token revocation mechanisms and propagate status to resource servers as needed.
- Monitor error rates across PAR, token endpoint, introspection, signatures, client authentication, and DPoP/mTLS validation.

Never assume using private_key_jwt or mTLS finishes client security. If a private key is stolen, attackers can impersonate the client; restrict key privileges, detect anomalies, and maintain rapid credential revocation procedures.

## Example: Partner Payments API

An organization provides a Payments API to multiple fintech partners. The API supports creating payment orders and querying transaction status:

1. The product team classifies payments.create as a high-risk action because it initiates money movement.
2. The security team identifies a threat model covering client impersonation, token theft, authorization request tampering, and request replay.
3. The ecosystem requires FAPI 2.0 Security Profile; the authorization server and partners must support that exact profile.
4. Clients use Authorization Code with PKCE and PAR per profile requirements; client authentication and sender-constrained tokens are configured via the agreed method.
5. Users approve required permissions; if limits by account/beneficiary/transaction are needed, the system expresses authorization details using the agreed schema.
6. The resource server validates tokens, audience, scope, sender constraint, and account/transaction permissions.
7. Before executing the command, the backend validates transaction state, limits, beneficiary, and required transaction confirmation per policy.
8. The system writes audit logs and monitors replay, client anomalies, proof errors, and token revocations.
9. Integration teams run conformance tests and negative tests with each partner prior to production.

FAPI reduces attack risks against authorization and token usage flows, but it does not replace balance checks, limits, fraud prevention, beneficiary confirmation, or idempotency handling for payment orders.

## Common Mistakes

- Thinking FAPI is a protocol replacing OAuth 2.0/OIDC.
- Using an OIDC ID token as an access token to call APIs.
- Assuming all financial APIs mandate the exact same profile regardless of regulation/ecosystem.
- Choosing FAPI 2.0 when a partner supports only FAPI 1.0 with no compatibility plan.
- Picking a couple of mechanisms like PAR or mTLS and declaring FAPI compliance.
- Thinking PAR replaces PKCE, state, or redirect URI validation.
- Thinking JAR, JARM, PAR, and DPoP are just different names for the same mechanism.
- Issuing sender-constrained tokens without the resource server verifying proof/certificate binding.
- Thinking Message Signing is needed for every API or replaces TLS.
- Relying on conformance tests while skipping security testing and production operational checks.
- Assuming FAPI replaces business authorization, fraud prevention, or transaction confirmation.
- Lacking rotation/revocation processes for private keys and certificates.

## Selection and Implementation Checklist

- [ ] Classify data, actions, and impact if tokens/requests are exposed or altered.
- [ ] Build threat models covering clients, browsers/devices, authorization servers, resource servers, and networks.
- [ ] Identify regulatory, contractual, and ecosystem requirements regarding profiles/versions.
- [ ] Apply OAuth 2.0 Security BCP and OIDC Core as the baseline.
- [ ] Select exact FAPI 1.0 or FAPI 2.0 per requirements and partner capabilities.
- [ ] Cross-check every MUST/SHOULD requirement in the exact profile document and version.
- [ ] Configure Authorization Code + PKCE S256 and exact redirect URIs.
- [ ] Use PAR/JAR when required by profile and architecture; understand each mechanism's distinct role.
- [ ] Use appropriate client authentication and sender-constrained tokens; verify bindings at the resource server.
- [ ] Constrain scopes, audience/resources, and authorization details per transaction.
- [ ] Protect keys, certificates, client assertions, and tokens; maintain rotation/revocation workflows.
- [ ] Run conformance tests and negative testing with every integrated party.
- [ ] Operate monitoring, auditing, incident response, and working revocation in production.
- [ ] Never substitute profile certification for whole-system testing and business authorization.

## Self-Check

1. What distinct problems do OAuth 2.0, OIDC, and FAPI solve?
2. Why is FAPI considered a security profile rather than a new protocol?
3. When might an OAuth/OIDC baseline suffice, and when should FAPI be evaluated?
4. Under what constraints must FAPI 1.0 vs. FAPI 2.0 be chosen?
5. How does PAR protect authorization requests, and which mechanisms does it not replace?
6. How does JAR differ in role from PAR?
7. How do sender-constrained tokens reduce the risk of stolen bearer tokens?
8. When should RAR or Message Signing be considered?
9. Why does passing conformance tests not prove an entire production system is secure?
10. Which business controls in a payment API does FAPI not replace?

Learners master this lesson when they can assess API risk, select the baseline or right FAPI profile per ecosystem mandates, explain the roles of PAR/PKCE/JAR/sender constraints, and plan appropriate testing, key operations, and revocation.
