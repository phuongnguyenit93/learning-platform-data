# Keycloak as an Identity Provider or as a SAML Broker

Keycloak can directly provide SAML login for applications, or receive login results from an external SAML Identity Provider and then supply identities to applications in the realm. These two approaches differ in protocol roles, the metadata that needs to be exchanged, the party issuing authentication information, and where login policies are decided.

Understanding the difference helps avoid a common configuration mistake: creating a SAML client when you actually need to connect an Identity Provider, or importing an application's metadata into the slot intended for an identity provider.

This lesson covers both models, how to choose between them, their operational flows, and what must be verified when introducing SAML into a centralized identity management platform. The content applies independently of the application's language or framework.

## 1. Three concepts to distinguish

| Concept | Role |
|---|---|
| Identity Provider, abbreviated IdP | Authenticates users and issues SAML responses/assertions to relying parties |
| Service Provider, abbreviated SP | Application or service that requests login, validates the SAML result, and creates a usage session |
| Identity broker | Intermediary that consumes identity from an external IdP, applies internal rules, and serves downstream applications |

A broker is not a separate type of SAML message. When Keycloak connects to an external SAML IdP, Keycloak acts as an SP on that connection. When Keycloak serves a downstream SAML application, it acts as an IdP on the connection with that application.

Therefore, the same Keycloak realm can simultaneously be an SP to an enterprise IdP and an IdP to a SAML application. If a downstream application uses OIDC, Keycloak serves it in the role of an OpenID Provider; there is no need to force the application to switch to SAML just because the login source is SAML.

## 2. Model A: Keycloak as a SAML Identity Provider

In this model, the application is the SP and trusts Keycloak. Keycloak authenticates users using mechanisms configured in the realm, such as local passwords, user federation, MFA, or another identity source in a broader design.

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as SAML SP Application
    participant K as Keycloak IdP
    B->>A: Access resource requiring login
    A-->>B: Redirect with AuthnRequest
    B->>K: Send AuthnRequest
    K->>B: Authenticate or use valid SSO session
    K-->>B: SAML Response for the application
    B->>A: Send Response to ACS
    A->>A: Validate SAML and create application session
    A-->>B: Grant access based on permissions
```

This is the common SP-initiated flow. The actual binding is chosen according to the capabilities and configuration of both parties; for example, the request over HTTP-Redirect and the response over HTTP-POST.

In Keycloak, this application configuration is represented by a **client with the SAML protocol**. The application uses Keycloak's IdP metadata; Keycloak needs the application's SP information.

### Practical example

A legacy HR management system only supports SAML. The enterprise wants to bring it into the SSO system alongside other applications:

```text
HR application: SAML SP
Keycloak: SAML IdP
User source: per realm configuration
Application permissions: designed roles/groups and mappers
```

The application must validate the assertion issued by Keycloak and create its own session. It does not need to know whether users in Keycloak are stored locally or authenticated via LDAP.

## 3. Model B: Keycloak as a broker to an external SAML IdP

In this model, the login source can be an enterprise IdP, a partner IdP, or an existing identity system. Keycloak directs the user to that source, receives and validates the SAML result, and then links or creates the user in the realm according to policy.

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as Application
    participant K as Keycloak broker
    participant I as External SAML IdP
    B->>A: Access application
    A-->>B: Start login with Keycloak
    B->>K: Login request
    K-->>B: Redirect with AuthnRequest to IdP
    B->>I: Send AuthnRequest
    I->>B: Authenticate or use valid IdP session
    I-->>B: SAML Response for Keycloak
    B->>K: Send Response to broker endpoint
    K->>K: Validate SAML, link account, apply policies
    K-->>B: New login result for the application
    B->>A: Complete protocol with application
    A->>A: Validate result and create session
```

The application → Keycloak connection can be OIDC or SAML. The diagram does not imply that the same assertion is forwarded intact across both connections.

In Keycloak, this source is configured under **Identity Providers**, using a SAML-type provider and a specific alias. On that connection:

- The external IdP issues an assertion with Keycloak's SP as the audience according to the metadata agreement.
- Keycloak validates the response/assertion and receives the external identity.
- Keycloak applies the first login flow, account linking, and mappers.
- Keycloak generates its own login result for the downstream client.

### Practical example

An enterprise already has a SAML IdP serving employees but wants new applications to use OIDC:

```text
Enterprise IdP -- SAML --> Keycloak -- OIDC --> New applications
```

The applications trust Keycloak's issuer and keys. They do not validate the enterprise IdP's SAML assertion. Conversely, the enterprise IdP trusts Keycloak's SP configuration and does not need to register each downstream OIDC application as a separate SAML SP.

## 4. Comparison to choose the right configuration

| Question | Keycloak as IdP for a SAML application | Keycloak as broker to a SAML IdP |
|---|---|---|
| Party initiating the request with Keycloak | The SP application or a supported login flow | Downstream application, then Keycloak selects the login source |
| Keycloak's SAML role on the connection under consideration | IdP | SP |
| Main configuration in the realm | SAML client | SAML Identity Provider |
| Metadata imported into Keycloak | Application's SP metadata | External IdP metadata |
| Metadata given to the other party | Keycloak's IdP metadata | Keycloak's SP/broker metadata |
| Party issuing the assertion sent to Keycloak | Not applicable to the IdP → application connection alone | External SAML IdP |
| Party issuing the result to the downstream application | Keycloak | Keycloak |
| Where external account linking is handled | Only needed if the design also includes a broker | Keycloak's broker flow |
| Downstream application protocol | SAML in the model under consideration | OIDC or SAML |

If an application team says "we need the IdP metadata to integrate SAML", they usually need Model A. If the identity team says "give us Keycloak's SP metadata to connect the enterprise IdP", they usually need Model B.

## 5. Metadata: exchanging the right roles and environments

Metadata is a structured protocol description, typically including:

- The Entity ID of the IdP or SP.
- Supported endpoints and bindings.
- Public certificates for signature verification or encryption.
- Information about NameID formats and logout capabilities, depending on the metadata.

Metadata reduces manual entry but does not by itself prove that the provider is trustworthy. It must be obtained from a verified source, checked for the right environment, and have its key information verified according to the organization's trust management process.

### 5.1. When Keycloak is the IdP

Typical details that must be agreed upon:

| Information | Role |
|---|---|
| SP Entity ID | Identifier of the SP application; typically corresponds to Client ID in the SAML client configuration |
| ACS URL | Application endpoint receiving the SAML response |
| ACS binding | How the response is delivered to the application |
| IdP Entity ID and SSO endpoint | Keycloak details that the application must trust |
| IdP signing certificate | Public key for the application to verify messages signed by Keycloak |
| Logout endpoint and binding | Used when both parties implement compatible logout |

A common realm IdP metadata address:

```text
https://sso.example.org/realms/workforce/protocol/saml/descriptor
```

The address must reflect the actual public URL of the deployment. If the system is configured with a different root path, the corresponding address must be used rather than copying the example as a constant.

### 5.2. When Keycloak is the broker

Keycloak needs the external IdP's metadata to know its issuer, endpoints, and verification keys. The external IdP needs the broker connection's SP metadata to know Keycloak's audience, ACS, and keys when required.

The broker result-receiving endpoint typically has the form:

```text
https://sso.example.org/realms/workforce/broker/corporate-saml/endpoint
```

Where `corporate-saml` is the Identity Provider alias. Use the SP descriptor/metadata information that Keycloak provides for that provider to configure the external party, rather than guessing the Entity ID or endpoint from examples.

A realm with multiple SAML providers can have multiple aliases and corresponding receiving paths. The alias, realm, and hostname must match the environment registered at the external IdP.

### 5.3. Public URLs must be consistent

Reverse proxies, hostnames, and TLS termination can cause the system to generate internal URLs or URLs with the wrong scheme if misconfigured. The consequences typically appear as mismatched Destination, ACS, Recipient, or redirects to an unreachable hostname.

Metadata must be checked as loaded from the real user's side, not only from the internal network. Testing and production environments should have separate metadata, keys, and trust configurations by design.

## 6. SAML is not just "signed XML"

A valid response must be validated in full protocol context. The receiving party must use a trusted, properly configured SAML implementation instead of manually reading a few XML fields and creating a session.

Key checks include:

| Component | Purpose |
|---|---|
| Issuer | Confirms the message came from an IdP configured as trusted |
| Signature and trusted key | Verifies the integrity and origin of the data actually being used |
| Audience | The assertion is intended for the right SP |
| Destination and Recipient | The message was sent to the intended endpoint |
| InResponseTo | Correlates with a pending login request in request-initiated flows |
| Time conditions | Blocks assertions that are not yet valid or have expired, with controlled clock skew |
| Subject confirmation | Confirms the assertion usage conditions per the applicable profile |
| Replay protection | Prevents reusing a result outside the permitted context |
| Status | Does not create a successful session from an error response |

Merely seeing a `Signature` element is not enough. You must ensure that the data used to establish identity is the exact data that was verified and bound to the right context. This is especially critical for XML signature wrapping and unsafe XML processing patterns.

When Keycloak acts as IdP, the SP application is responsible for performing the receiving-side checks. When Keycloak acts as broker, Keycloak is responsible for validating responses from the external IdP; downstream applications must still validate the results issued by Keycloak on their own connections.

### Signatures, encryption, and TLS serve different purposes

- Signatures protect integrity and origin.
- Assertion encryption protects contents from parties that do not hold the decryption key.
- TLS protects the transport channel between connection endpoints.

Do not use encryption as a substitute for signature verification, nor use HTTPS to skip SAML validation. The SAML signing certificate and the HTTPS certificate do not have to be the same certificate or share the same lifecycle.

Choose algorithms based on compatibility and the current security policies of both parties; avoid keeping weak algorithms simply because a legacy configuration once worked.

## 7. NameID and attributes: identity first, authorization second

SAML NameID represents the subject in a format agreed upon by both parties. Formats such as persistent, transient, or email have different semantics.

| Choice | Considerations |
|---|---|
| Persistent | Suitable when a stable link is needed per the semantics and scope agreed by IdP/SP |
| Transient | Should not be used as a long-term profile key if the value changes per session |
| Email | Easy to understand, but emails can change, be reused, or lack uniqueness depending on policy |

Do not choose a NameID simply because the application happens to have a field named `username`. You must determine stability, uniqueness scope, and behavior when users change emails or accounts are recreated.

### When Keycloak is the IdP

Client SAML mappers determine which attributes are placed into the assertion, such as email, full name, groups, or roles. Attribute names, name formats, and multi-valued representations must be agreed upon with the SP.

Having a role in Keycloak does not guarantee the SP automatically understands that role. Both sides must agree on which data is sent and the authorization meaning of each value.

### When Keycloak is the broker

Identity Provider mappers map external source information into users or permissions in the realm. Afterwards, client-side mappers decide which data is issued to each application.

```text
External IdP attributes
    ↓ Identity Provider mapper
User/permission data in the realm
    ↓ client mappers and policies
OIDC claims or SAML attributes for the application
```

These are two independent steps. There is no need to forward all external attributes to every client, especially personal data or unrelated groups.

Do not arbitrarily map a group string supplied by an external source to realm administration privileges. Each source must have a clearly defined scope of data and permissions it is allowed to influence.

## 8. Account linking is the security boundary of the broker

On a user's first login through an external IdP, Keycloak needs to determine whether this person:

- Is a new user to be created in the realm.
- Already has an account and needs the new login source linked.
- Or is providing data that collides with someone else without sufficient proof for linking.

A valid assertion proves that the trusted IdP made a claim about the subject. It does not by itself prove that the subject owns an arbitrary local account merely because the email matches.

Example:

```text
Local account has email: admin@example.org
Partner IdP sends email: admin@example.org

Do not automatically infer this is the same owner unless trust policies,
email controls, and the linking workflow guarantee it.
```

You must design an appropriate First Broker Login flow and verification/linking mechanism. Avoid disabling ownership-proof steps just to have fewer screens in the first-login flow.

Additionally, you must agree on:

- Whether attributes are imported only on first login or updated on subsequent logins.
- Which source wins when local data differs from IdP data.
- Which source identifier is used to maintain the link when an email changes.
- The policy when an account is disabled or deleted at the IdP.
- Which permissions are granted from the external source and which are managed by the realm.

Brokering does not mean Keycloak is allowed to read or change passwords at the external IdP. Passwords usually remain owned by that authentication source.

## 9. MFA policies and authentication levels must be proven

If users log in at an external IdP, you should not assume by default that they have performed MFA as required by every downstream application.

You must determine:

1. Which factors the external IdP enforces and under what policy.
2. Whether there is `AuthnContext` information or an authentication level signal that both sides mutually understand.
3. Whether Keycloak can request or verify the required context in that specific integration.
4. Whether the application requires fresh authentication or accepts an existing SSO session.
5. Whether an additional authentication step at Keycloak is required by design.

Fresh authentication or MFA requirements are only meaningful when enforced and verified end-to-end across the entire flow. A role name like `mfa-user` or a self-declared attribute does not substitute for proof of the actual authentication event.

## 10. SSO sessions and logout have multiple layers

In a broker model, multiple layers can coexist:

```text
Session at the external IdP
SSO session at Keycloak
Session at the application
Issued tokens or assertions
```

Logging out of an application does not automatically terminate both the Keycloak session and the external IdP session. Logging out of Keycloak also does not guarantee that every application has cleared its session if they do not support or have not configured the corresponding logout mechanism.

SAML Single Logout requires compatibility in endpoints, bindings, signatures, session identifiers, and the behavior of both parties. In a broker chain, both connections must be tested rather than treating a single sent `LogoutRequest` as proof that the entire process is complete.

If the external IdP session still exists, the user can return to Keycloak and be logged back in without entering a password. This may be correct SSO behavior, but it does not satisfy a "complete logout" requirement if the organization has not addressed the external source layer.

## 11. SP-initiated and IdP-initiated flows must be evaluated separately

SP-initiated login starts from the application, creates a login request, and receives a response in a transaction that can be correlated by request ID.

IdP-initiated login starts from the IdP or an application portal and can send a response without a corresponding pending `AuthnRequest` at the SP. This flow requires explicit configuration support and separate evaluation for correlation, replay protection, routing, and destination binding.

Do not relax response validation system-wide just to make one IdP-initiated link work. If it must be supported, restrict it to the specific client/provider and verify it with the integrating party.

`RelayState` can help maintain state or a post-login destination, but it is not proof of authentication. Navigation targets must be constrained and validated to prevent turning the login flow into an arbitrary open redirect.

## 12. IdP model configuration workflow

1. **Gather the SP contract.** Entity ID, ACS URL, binding, signing/encryption requirements, NameID, attributes, and logout.
2. **Create or import the SAML client.** Double-check values after importing metadata, especially endpoints and URL scopes.
3. **Establish key trust.** Agree on the request verification key if required and the key for the SP to verify responses/assertions; configure encryption where appropriate.
4. **Design mappers.** Send the exact attributes and roles needed by the application.
5. **Provide the realm's IdP metadata to the SP.** Verify hostnames, certificates, and environment.
6. **Test with a low-privilege account.** Verify login, permissions, error handling, timing, and logout.

Do not broaden ACS or valid URLs with wide wildcards just to get past a configuration error. Endpoints allowed to receive login results are part of the trust boundary.

## 13. Broker model configuration workflow

1. **Gather the external IdP's metadata and policies.** Check issuer, endpoints, keys, NameID, attributes, and authentication level.
2. **Create the SAML Identity Provider in the realm.** Choose a stable alias and enter verified source information.
3. **Register Keycloak as an SP on the source side.** Use the SP metadata of the exact provider/realm, including ACS and required key information.
4. **Design the First Broker Login flow.** Decide on user creation, verification, and account linking.
5. **Design mappers and data updates.** Limit the attributes/permissions the external source is allowed to affect.
6. **Choose how to route to the source.** Display the login option or use appropriate routing rules; routing does not replace source verification.
7. **Configure downstream applications independently.** OIDC or SAML clients still require separate contracts and verification.
8. **Test the entire chain.** Observe results from the external source through the Keycloak session to actual permissions at the application.

## 14. Pre-production verification checklist

The table below is a test plan, not executed test results:

| Scenario | Expected outcome to verify |
|---|---|
| Normal login | Correct subject, correct application, and correct permissions |
| Response from a different issuer | No valid session created |
| Invalid signature or untrusted key | Rejected |
| Wrong Audience or Recipient | Rejected |
| Expired response or excessive clock skew | Rejected |
| Reusing a result out of context | No session granted outside policy |
| Local account with same email as external source | Not linked without proof per design |
| Email change at external IdP | Identity link maintained or updated properly without creating a duplicate user |
| Out-of-scope group/role attributes | No unintended permissions granted |
| External IdP session still exists after app logout | Re-login behavior matches stated requirements |
| Signing certificate rotation | Both sides continue verifying per the key rotation plan |
| External IdP unreachable | Clear error and no fallback to a weaker login path |

When recording evidence, avoid storing assertions containing personal data or data that can still be reused. Use test accounts and test data, and control access to diagnostic logs.

## 15. Trust operations and key rotation

SAML signing certificates can change independently of HTTPS certificates. You need to know which party provides new keys, how the other party updates them, and whether a grace period accepting both keys simultaneously is needed.

Do not assume that importing metadata from a URL means all subsequent changes will update automatically on time. The update mechanism, caching, and behavior of each party must be verified.

An operational plan should include:

- An inventory of trusted parties, entity IDs, endpoints, and responsible owners.
- Time synchronization across participating components.
- Monitoring for signature, issuer, audience, timing, and account-linking errors.
- Testing key rotation and configuration rollback in an appropriate environment.
- Evaluating each realm, provider, and client separately when serving multiple tenants or partners.

The core difference lies in the direction of trust: when acting as an IdP, Keycloak issues SAML identities to applications; when acting as a SAML broker, Keycloak receives identities from an external IdP and establishes separate trust relationships with downstream applications. A sound design must specify the role of each connection, the source of identifiers and permissions, and session behavior across the entire chain.