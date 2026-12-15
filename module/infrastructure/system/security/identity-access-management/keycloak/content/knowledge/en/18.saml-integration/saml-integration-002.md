# Entity ID, Metadata, and ACS Endpoints

A SAML integration often fails not because the user typed the wrong password, but because the two parties disagree on system identity or the address where messages should be received. Errors like `invalid issuer`, `invalid audience`, wrong destination, or responses sent to the wrong URL typically stem from three components: **Entity ID**, **metadata**, and **Assertion Consumer Service**, commonly called ACS.

To configure SAML correctly, you need to know which party is acting as the Identity Provider, which is the Service Provider, and where each value is used inside SAML messages. This lesson presents these concepts in the context of Keycloak, with examples independent of application language or framework.

## 1. Identify roles before entering URLs

In SAML:

- **Identity Provider, abbreviated IdP:** authenticates users and issues identity assertion messages.
- **Service Provider, abbreviated SP:** application or system that receives authentication results and establishes its own session.

Keycloak can hold both roles in different relationships.

| Relationship | Keycloak's role | Other party's role | Where is the ACS? |
|---|---|---|---|
| Application logs in via Keycloak using SAML | IdP | Application is SP | At the application |
| Keycloak delegates login to an external SAML IdP | SP | External system is IdP | At Keycloak's broker endpoint |

In the first case, the SAML application configuration is typically represented by a client in Keycloak. In the second case, the external system configuration resides in the identity provider section of Keycloak.

A system can be an SP in one relationship and an IdP in another. Therefore, the question "What is Keycloak's Entity ID?" only has a clear meaning once the relationship and role under consideration are specified.

## 2. Entity ID identifies the system, not the login address

**Entity ID** is the identifier of a SAML entity. In metadata, it appears in the `entityID` attribute of `EntityDescriptor`.

Examples:

```text
IdP Entity ID:
https://sso.example.org/realms/workforce

SP Entity ID:
urn:example:applications:expense:prod
```

An Entity ID usually takes the form of a URI. It may look like a URL or use a URN format. Not every Entity ID is a web page that can be opened in a browser.

An Entity ID serves purposes such as:

- Helping the receiving party identify which entity issued the message.
- Identifying the SP for which the assertion is intended.
- Associating trust configuration with a specific SAML partner.

An Entity ID does not carry cryptographic proof of the sender by itself. The receiver must still validate the message against configured keys, signatures, and constraints.

### 2.1. Entity ID values must be used consistently

The following values should not be treated as freely interchangeable:

```text
https://sso.example.org/realms/workforce
https://sso.example.org/realms/workforce/
http://sso.example.org/realms/workforce
```

A change in trailing slash, scheme, or path can cause a mismatch with the partner's configuration. Use the exact Entity ID string agreed upon and published, rather than normalizing it differently in each system.

Changing an Entity ID changes the partner's identity in the SAML relationship. It can affect multiple SPs or IdPs, not just a single login page.

### 2.2. Entity ID of a SAML client in Keycloak

When Keycloak is the IdP, the value identifying the SP is typically configured in the **Client ID** of the SAML client. That value must match the SP Entity ID that the application publishes and uses in the `Issuer` of `AuthnRequest`.

For example, if the application publishes:

```text
SP Entity ID = urn:example:applications:expense:prod
```

you should not enter the ACS URL into Client ID simply because both belong to the same application.

Field names may vary by version or UI. Always cross-check a field's meaning against the metadata and actual messages.

## 3. Distinguishing commonly confused addresses and identifiers

| Component | Purpose | Example |
|---|---|---|
| IdP Entity ID | Identifies the IdP | `https://sso.example.org/realms/workforce` |
| SP Entity ID | Identifies the SP | `urn:example:applications:expense:prod` |
| Metadata URL | Address to fetch the partner description document | `https://expense.example.org/saml/metadata` |
| IdP SSO endpoint | Receives AuthnRequest or initiates login processing per supported binding | `https://sso.example.org/realms/workforce/protocol/saml` |
| SP ACS endpoint | Receives and processes the SAML Response at the SP | `https://expense.example.org/saml/acs` |
| SLO endpoint | Handles SAML logout messages if configured | Published by each party's metadata |
| Application homepage | Entry point where users use the application | `https://expense.example.org/` |

Three values may share part of a path, yet serve distinct roles:

```text
Entity ID:   urn:example:applications:expense:prod
Metadata:    https://expense.example.org/saml/metadata
ACS:         https://expense.example.org/saml/acs
```

Do not use the metadata URL as the ACS. Metadata is a configuration document; ACS is an endpoint that processes login messages.

Likewise, do not assume the application homepage is the ACS. Only use a URL as the ACS if the application actually implements a SAML handler there.

## 4. What does the ACS receive and what must it verify?

The **Assertion Consumer Service** is the SP-side service that receives SAML messages containing authentication results. With the common HTTP-POST binding, the browser submits a form with a `SAMLResponse` field to the ACS.

An SP-initiated flow can be illustrated as follows:

```mermaid
sequenceDiagram
    participant B as Browser
    participant S as SP Application
    participant K as Keycloak IdP
    B->>S: Access resource requiring login
    S-->>B: Send AuthnRequest to SSO endpoint
    B->>K: Send AuthnRequest
    K->>K: Identify SP and authenticate user
    K-->>B: Form containing SAMLResponse
    B->>S: POST SAMLResponse to ACS
    S->>S: Validate message and correlate request
    S-->>B: Establish application session
```

Typically, the response passes through the browser. That does not mean the browser is allowed to arbitrarily choose the destination or identity contents.

The ACS must process and validate according to the SP's library, protocol, and policy, including appropriate factors such as:

- Signature and trusted key.
- Issuer matching the configured IdP.
- Audience matching the SP.
- Destination and Recipient matching the receiving endpoint.
- Validity time window.
- Correlation with `AuthnRequest` via `InResponseTo` when required by the flow.
- Replay protection and assertion processing per policy.

The ACS path is only the receiving point. A request arriving at the right URL does not prove the SAML Response is valid.

### 4.1. ACS is tied to a binding

Metadata can publish multiple ACS endpoints, each tied to a binding and an `index`. For example, an ACS receiving responses via HTTP-POST differs from an endpoint using another mechanism.

Both the URL and the binding must be agreed upon. Do not configure HTTP-Redirect merely because the SSO request uses Redirect; requests and responses can use different bindings by agreement.

With multiple ACS entries, do not assume both sides pick the same default endpoint. You must inspect `index`, `isDefault`, information inside `AuthnRequest`, and the selection rules of the actual product.

### 4.2. Opening the ACS in a browser is not a login test

Accessing the ACS with GET may return a method error, missing parameter error, or an error page because there is no SAML Response. That alone is not enough to conclude the endpoint is broken.

A complete test requires a real SAML flow with the right binding and a valid message. At the same time, verify that reverse proxies, WAFs, and middleware allow the request to reach the actual handler.

If the ACS is intercepted by another login layer before it processes the SAML Response, the system can fall into a login loop.

## 5. Metadata is a description of the integration relationship

SAML metadata is an XML document describing an entity and its services. Its contents typically include:

- Entity ID.
- IdP or SP role.
- Endpoints with their corresponding bindings.
- Public certificates used for purposes such as signature verification or encryption.
- Certain signature requirements and capabilities.
- Other information such as supported NameID formats.

Metadata helps reduce manual copy errors and provides a single reference to cross-check configuration. However, metadata is not a secret and should not contain private keys.

### 5.1. IdP-side metadata

The abbreviated example below illustrates Keycloak acting as IdP. Values are illustrative; the certificate is a placeholder to be replaced with real data.

```xml
<md:EntityDescriptor
    xmlns:md="urn:oasis:names:tc:SAML:2.0:metadata"
    xmlns:ds="http://www.w3.org/2000/09/xmldsig#"
    entityID="https://sso.example.org/realms/workforce">
  <md:IDPSSODescriptor
      protocolSupportEnumeration="urn:oasis:names:tc:SAML:2.0:protocol"
      WantAuthnRequestsSigned="true">
    <md:KeyDescriptor use="signing">
      <ds:KeyInfo>
        <ds:X509Data>
          <ds:X509Certificate>PUBLIC_CERTIFICATE_BASE64</ds:X509Certificate>
        </ds:X509Data>
      </ds:KeyInfo>
    </md:KeyDescriptor>
    <md:SingleSignOnService
        Binding="urn:oasis:names:tc:SAML:2.0:bindings:HTTP-Redirect"
        Location="https://sso.example.org/realms/workforce/protocol/saml" />
    <md:SingleSignOnService
        Binding="urn:oasis:names:tc:SAML:2.0:bindings:HTTP-POST"
        Location="https://sso.example.org/realms/workforce/protocol/saml" />
  </md:IDPSSODescriptor>
</md:EntityDescriptor>
```

Key points to read accurately:

- `entityID` identifies the IdP.
- `IDPSSODescriptor` indicates the IdP role.
- `SingleSignOnService` is where the SP sends login requests per the corresponding binding.
- The public key in `KeyDescriptor` serves the declared purpose.
- `WantAuthnRequestsSigned` expresses the requirement to sign `AuthnRequest` in this example.

This is not a file for direct deployment because the certificate is a placeholder and the document has been abbreviated.

### 5.2. SP-side metadata

An SP application may publish abbreviated metadata like the following:

```xml
<md:EntityDescriptor
    xmlns:md="urn:oasis:names:tc:SAML:2.0:metadata"
    xmlns:ds="http://www.w3.org/2000/09/xmldsig#"
    entityID="urn:example:applications:expense:prod">
  <md:SPSSODescriptor
      protocolSupportEnumeration="urn:oasis:names:tc:SAML:2.0:protocol"
      AuthnRequestsSigned="true"
      WantAssertionsSigned="true">
    <md:KeyDescriptor use="signing">
      <ds:KeyInfo>
        <ds:X509Data>
          <ds:X509Certificate>SP_PUBLIC_CERTIFICATE_BASE64</ds:X509Certificate>
        </ds:X509Data>
      </ds:KeyInfo>
    </md:KeyDescriptor>
    <md:AssertionConsumerService
        Binding="urn:oasis:names:tc:SAML:2.0:bindings:HTTP-POST"
        Location="https://expense.example.org/saml/acs"
        index="0"
        isDefault="true" />
  </md:SPSSODescriptor>
</md:EntityDescriptor>
```

In this example:

- The SP is identified by a URN.
- The SP declares that it signs `AuthnRequest` and wants assertions signed.
- The ACS receives SAML Responses via HTTP-POST.
- The SP signing certificate is a public key for the partner to verify messages signed by the SP; it is not a private key.

Importing metadata does not replace checking signature configurations on both sides. After import, you must verify that the requirements are actually saved and enforced according to the agreed policy.

## 6. Where do Entity ID and ACS appear in messages?

An illustrative `AuthnRequest`, with signature and details unnecessary for reading addresses omitted:

```xml
<samlp:AuthnRequest
    xmlns:samlp="urn:oasis:names:tc:SAML:2.0:protocol"
    xmlns:saml="urn:oasis:names:tc:SAML:2.0:assertion"
    ID="_request-example-001"
    Version="2.0"
    IssueInstant="2026-11-30T02:00:00Z"
    Destination="https://sso.example.org/realms/workforce/protocol/saml"
    AssertionConsumerServiceURL="https://expense.example.org/saml/acs"
    ProtocolBinding="urn:oasis:names:tc:SAML:2.0:bindings:HTTP-POST">
  <saml:Issuer>urn:example:applications:expense:prod</saml:Issuer>
</samlp:AuthnRequest>
```

If policy requires signing `AuthnRequest`, a production message must be signed using the proper binding mechanism; the example above is purely explanatory.

A reference table helps read both the request and response directions:

| Location in message | Expected value in example |
|---|---|
| AuthnRequest `Issuer` | SP Entity ID: `urn:example:applications:expense:prod` |
| AuthnRequest `Destination` | Keycloak's SSO endpoint |
| AuthnRequest `AssertionConsumerServiceURL`, if sent | Permitted ACS of the SP |
| Response or Assertion `Issuer` | Keycloak's IdP Entity ID per the corresponding message |
| Response `Destination` | ACS address receiving the response |
| SubjectConfirmationData `Recipient`, when applicable | Appropriate assertion-receiving address, typically the flow's ACS |
| Assertion `Audience` | SP Entity ID for which the assertion is intended |
| Response `InResponseTo`, when applicable to the flow | ID of the AuthnRequest to correlate with |

**Audience is typically the SP's Entity ID, not the ACS URL**, unless the SP intentionally uses the same string for both roles. Two values can happen to match without being conceptually synonymous.

Similarly, the IdP's Issuer is not the metadata URL just because the SP downloaded configuration from that URL.

## 7. Configuration when Keycloak is the IdP

Suppose the expense management application is the SP and Keycloak is the IdP. Information needs to be exchanged in both directions.

### 7.1. What the SP provides to Keycloak

At a minimum, confirm:

- SP Entity ID.
- ACS URL and binding.
- Other endpoints if corresponding features are used.
- Public key and request-signing policy if applicable.
- Response or assertion signing/encryption requirements per the actual integration.

You can import SP metadata if your version and UI support it, then review the imported values.

In the SAML client configuration:

- Client ID must match the SP Entity ID.
- ACS, processing URL, and valid URI fields must match the SP's receiving addresses as used by that version.
- The chosen binding must match the SP's receiving capability.
- Signature requirements must align with the agreed policy.

A field named "processing URL" or a default URL value does not mean every path on the application is allowed to receive responses. You must determine which endpoint is actually selected in the flow.

### 7.2. What Keycloak provides to the SP

The SP needs trusted IdP metadata or values cross-checked from that metadata:

- IdP Entity ID.
- SSO endpoint and binding.
- Public certificate for signature verification.
- Other endpoints and capabilities used by the integration.

With Keycloak's common public path layout, a realm's IdP metadata typically looks like:

```text
https://sso.example.org/realms/workforce/protocol/saml/descriptor
```

The SSO endpoint typically looks like:

```text
https://sso.example.org/realms/workforce/protocol/saml
```

These are examples following the common endpoint layout. If the deployment uses a custom context path or hostname configuration, use the URL published by the actual system and test from the network the partner accesses.

Do not derive the IdP Entity ID simply by chopping off the end of the metadata URL. Read the `entityID` attribute inside the metadata and cross-check the configuration.

## 8. Configuration when Keycloak is an SP to an external IdP

When Keycloak acts as a SAML identity broker, the trust flow reverses:

1. Keycloak acts as an SP sending a request to the external IdP.
2. The external IdP authenticates the user.
3. The response is sent to Keycloak's ACS.
4. Keycloak validates it and then handles user linking and the subsequent login flow.

In this case, the external IdP needs to know Keycloak's SP Entity ID and ACS. At the same time, Keycloak needs to know that IdP's Entity ID, SSO endpoint, and trust keys.

A common broker endpoint pattern:

```text
Keycloak's ACS for an identity provider alias:
https://sso.example.org/realms/workforce/broker/partner-saml/endpoint

SP metadata of the broker relationship:
https://sso.example.org/realms/workforce/broker/partner-saml/endpoint/descriptor
```

`partner-saml` is an illustrative alias, not a mandatory constant. Context paths and deployment configuration can make public URLs different.

Fetch the metadata or values published by the corresponding identity provider UI rather than guessing the SP Entity ID. Do not assume that the Entity ID used when Keycloak acts as an IdP is the same value to use when it acts as an SP.

Changing the alias or public path can change the ACS. Before making changes, coordinate updates on the external IdP side to prevent responses from continuing to be sent to the old endpoint.

## 9. Metadata must come from a trusted source

Metadata can supply keys used to verify messages. Therefore, trusting the wrong metadata can lead to trusting an unauthorized issuer.

### 9.1. Trust during initial exchange

Verify the partner through an authenticated channel, such as an official HTTPS URL confirmed by the integration owner or a file exchanged through a controlled process.

Items to verify include:

- The Entity ID belongs to the right organization and environment.
- Endpoints reside on approved domains and paths.
- Fingerprints or public certificates match confirmed information when required by the process.
- The document has not been altered or mistakenly taken from a test environment.

A metadata signature is only meaningful when the key verifying that signature already has an established trust anchor. You cannot trust a key simply because an untrusted document contains that key.

### 9.2. Distinguishing three types of certificates or signatures

| Component | Purpose |
|---|---|
| Server TLS certificate | Protects the HTTPS channel and verifies the server per TLS trust configuration |
| SAML signing key or certificate | Verifies SAML messages signed by the partner |
| Signature on the metadata document | Protects the integrity and origin of metadata under an appropriate trust model |

All three roles may relate to the same organization, yet they do not substitute for one another. A browser opening HTTPS does not prove an assertion was signed with a trusted SAML key. Conversely, trusting a SAML signing key does not justify skipping TLS verification when downloading metadata.

### 9.3. Metadata can change

Partners can rotate keys or change endpoints. You must know whether the integration is:

- Importing a static metadata snapshot.
- Reloading via a product-supported mechanism.
- Or updating through a manual operational process.

Do not assume that having imported a metadata URL once means keys will automatically update safely forever. Check version capabilities, refresh intervals, and change control.

During key rotation, a planned overlap period accepting both old and new keys may be required. Metadata publishing multiple keys does not guarantee every SP handles them identically; test with the real partner.

## 10. Restrict ACS to avoid sending messages to the wrong place

An `AuthnRequest` can supply an ACS URL or information to select an ACS. The IdP must validate that selection against policy and the SP's trust configuration.

A secure configuration must:

- Only allow ACS endpoints genuinely belonging to the registered SP.
- Use HTTPS in operating environments appropriate for data protection requirements.
- Limit overly broad patterns and avoid unnecessary wildcards.
- Separate endpoints across production, staging/testing, and development.
- Re-check endpoints whenever hostnames, tenants, or paths change.

For example, allowing all paths under all subdomains could include a service no longer controlled by the same team. A SAML Response containing identity data should not be sent there merely because a URL string matches a broad pattern.

If multiple tenants need separate endpoints, explicitly register each scope and verify ownership. Do not use a multi-tenant scenario as an excuse to bypass destination checks.

`RelayState` should also not be turned into an arbitrary redirect URL. It can help the application preserve post-login context, but it does not replace ACS and must not expand the trust scope on its own.

## 11. Reverse proxies, hostnames, and public paths

Keycloak or an SP often runs behind a load balancer, ingress, or reverse proxy. Two addresses can then exist:

```text
Internal address:
http://identity-node.internal:8080

Public address:
https://sso.example.org
```

Messages used by partners and browsers must reflect the address matching the public design, rather than accidentally publishing an internal hostname or wrong scheme.

Typical errors include:

- Metadata containing `http` while the partner is configured for `https`.
- ACS containing an internal hostname unreachable by the browser.
- Proxy adding or stripping a context path.
- Presence or absence of a trailing slash on a path-sensitive endpoint.
- Redirecting from one ACS to another, losing the POST form or failing destination checks.

Configure hostnames and proxy trust mechanisms according to the documentation for the version in use, and only trust headers from authorized proxies. Do not fix errors by disabling Issuer, Audience, or Destination checks.

Testing should be conducted from the network locations of both the partner and end-user browsers when the two environments have different paths.

## 12. Verification workflow before test runs

You can build a configuration sheet like the following:

| Item | Illustrative value |
|---|---|
| Relationship | Keycloak is IdP, Expense is SP |
| Environment | Production |
| IdP Entity ID | `https://sso.example.org/realms/workforce` |
| IdP metadata | `https://sso.example.org/realms/workforce/protocol/saml/descriptor` |
| IdP SSO binding | HTTP-Redirect for requests in this integration |
| SP Entity ID | `urn:example:applications:expense:prod` |
| SP ACS | `https://expense.example.org/saml/acs` |
| Response binding | HTTP-POST |
| Signature policy | Specify which messages are signed and which party verifies |
| Configuration owners | Identity team and application team |

Before testing login:

1. Confirm the right environment and roles.
2. Retrieve fresh metadata from a trusted source.
3. Cross-check Entity ID, ACS, SSO endpoint, and bindings on both sides.
4. Verify public certificates and signature policy.
5. Check DNS, HTTPS, and paths through proxies.
6. Confirm the ACS only accepts permitted destinations.
7. Prepare a minimum-privilege test account and an appropriate way to view errors.

After importing metadata, re-check the saved values. A product may not import every element or may retain certain old settings differently than expected.

## 13. Diagnosing errors by field

| Symptom | Values to cross-check |
|---|---|
| Client or SP not recognized | AuthnRequest Issuer, SP Entity ID, SAML client Client ID |
| SP reports invalid IdP or Issuer | Issuer in response/assertion and trusted IdP Entity ID |
| Invalid Audience | Audience in assertion vs. SP Entity ID |
| Invalid Destination or Recipient | Endpoint in message, configured ACS, and actual URL through proxy |
| Response sent to wrong endpoint | ACS in metadata, AuthnRequest, default settings, and binding |
| ACS returns method error | HTTP method, binding, path, and actual SAML handler |
| Login loop | ACS blocked by another protection layer, session not established, or message rejected |
| Invalid signature after key change | Trusted keys, updated metadata, rotation policy, and caching |
| Fails only in production | Whether Entity ID, domain, certificates, or metadata were mistakenly taken from test |

When inspecting messages, protect SAML Responses as sensitive authentication data. They can contain personal information and data sufficient to participate in a login flow during their validity window.

Do not upload real messages to an unapproved public decoding tool. Use appropriate internal tools, test data, and data redaction when sharing diagnostics.

For the HTTP-Redirect binding, the request encoding differs from simple Base64 decoding. Use tools or libraries that understand the binding properly to avoid misdiagnosing messages read with an unsuitable procedure.

## 14. Testing both success and rejection

A solid integration must demonstrate not only that login works, but also that critical mismatches are rejected.

| Test case | Expected result |
|---|---|
| Valid Entity ID, ACS, binding, and valid message | Login succeeds, session belongs to the right user |
| Unregistered SP Entity ID | Not processed as a valid SP |
| ACS outside permitted scope | No response issued to that target |
| Audience not intended for SP | SP rejects assertion |
| Issuer differs from trusted IdP | Receiver rejects |
| Destination or Recipient wrong per flow constraints | Receiver rejects |
| Invalid signature or untrusted key | Receiver rejects per policy |
| Mixing production and testing metadata | Caught during reconciliation and testing |
| Hostname change through proxy | Messages and metadata still use the approved address |

Tests involving modified messages and endpoints must be executed in authorized environments, with authorized data and scope. If you modify a signed message without re-signing it per the test scenario, the error may simply indicate a broken signature; that does not prove another check like Audience was tested independently.

## 15. Trust mapping exercise

An application has the following values:

```text
Application page:
https://reports.example.org/

SP Entity ID:
urn:example:reports:prod

SP Metadata:
https://reports.example.org/federation/metadata

ACS:
https://reports.example.org/federation/consume

Keycloak IdP metadata:
https://login.example.org/realms/staff/protocol/saml/descriptor
```

An administrator enters the SP metadata URL into Client ID and uses the application homepage as the ACS. Afterwards, the SP reports invalid Audience or the response is not processed.

Complete the following:

1. Identify the correct value for the SAML client's Client ID in this relationship.
2. Identify where the response must be sent and which binding needs confirmation.
3. State the expected value of Audience.
4. Explain where the IdP Entity ID must be read from instead of deriving it from the metadata URL.
5. List the remaining signature and endpoint checks that must still be performed after fixing the three values above.
6. Describe the changes that must be coordinated if the hostname `login.example.org` is replaced by another hostname.

The desired outcome is a clear map between the two systems' identities, the documents describing them, and the endpoints receiving each message. When that map is consistent, diagnosing and operating a SAML integration becomes far more grounded than trying URL swaps until login happens to work.