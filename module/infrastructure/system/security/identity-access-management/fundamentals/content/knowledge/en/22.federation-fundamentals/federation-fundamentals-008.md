# Federation Metadata: Configuration Data for Identity Federation

## 1. What Is Federation Metadata?

**Federation metadata** is data describing a party participating in identity federation and the technical information required to integrate with that party: identifiers, roles, endpoints, public keys, protocol capabilities, and related conditions.

In an integration, an application needs to know whom authentication results come from, where to send users, where to receive responses, and which keys to verify with. Metadata conveys this information in a machine-processable structure, rather than exchanging individual values solely by hand.

For example, an enterprise application integrates An Phu company's IdP. When the IdP performs a planned signing-key rotation or endpoint change, the application must update its corresponding configuration. If both sides keep only an old email, sign-ins can break or the trust configuration can become stale.

Metadata solves the problem of **describing and distributing configuration**, but does not on its own prove that the described party is a trusted partner. Accepting a metadata source must begin from a trust relationship established through an appropriate process.

Three layers can be separated:

| Layer | Role |
| --- | --- |
| Metadata | Describes participants, endpoints, keys, and capabilities |
| Local trust configuration | Decides which sources are accepted, how they are verified, and within what scope |
| Sign-in messages | Carry results of a specific authentication transaction, requiring protocol verification |

Downloading and reading metadata does not equate to having completed verification of a sign-in attempt.

## 2. Metadata Is Not a Token, User Profile, or Authorization Policy

Metadata typically describes **systems or protocol entities**, not a specific employee.

| Data | Example | Purpose |
| --- | --- | --- |
| IdP or OIDC provider metadata | Issuer identifier, endpoints, key retrieval address | Establish and maintain integration |
| SP metadata or client registration config | Application identifier, callback endpoints, registered methods | Identify participating application and related conditions |
| Assertion or ID Token | Subject, issuer, recipient, validity period | Provide the result within an authentication transaction |
| User attributes | Department, groups, display name | Supply identity data within the agreed scope |
| Authorization policy | Who may perform what actions on which resources | Decide access permissions |

Metadata may describe supported attributes or algorithms, yet does not automatically grant business permissions to users.

Similarly, a list of algorithms published by a provider does not force the application to accept all of them. Local configuration must select options that satisfy the integration's policy.

Do not exchange private keys or client secrets as part of public metadata documents. Public keys and certificate information used for verification serve a different role from secrets used for signing, decryption, or client authentication.

## 3. Questions Metadata Helps Answer

An integration dataset typically helps answer:

- By what value is this party identified?
- Does this party act as an IdP, SP, OIDC provider, or client?
- Which endpoint is used to initiate authentication, exchange results, or receive callbacks?
- Which protocols and message transports are supported?
- Which public keys are published for corresponding signing or encryption purposes?
- Is there information on metadata expiration, caching policy, or update mechanisms?
- Who manages the data source and who is responsible when changes occur?

Field names, representations, and mandatory levels differ between SAML and OIDC. One should not take one protocol's schema and apply it directly to the other protocol.

An important principle is that **identifiers are not endpoints**. A URI serving as an entity identifier may not be the address to call for sign-in or configuration downloads. Applications must use each field for its intended purpose.

## 4. SAML Metadata

SAML metadata is typically represented in XML. It can describe a single entity or a collection of multiple entities with different protocol roles.

### 4.1. Common Elements

| Element | Meaning |
| --- | --- |
| EntityDescriptor | Describes a SAML entity |
| entityID | Identifier of the entity |
| IDPSSODescriptor | Describes the IdP role supporting federated sign-in |
| SPSSODescriptor | Describes the SP role |
| SingleSignOnService | Endpoint and binding for the IdP's sign-in service |
| AssertionConsumerService — ACS | Point where the SP receives results per corresponding binding |
| SingleLogoutService | Logout service details if published |
| KeyDescriptor | Public key details for the described purpose |
| NameIDFormat | Subject identifier formats advertised as supported |
| validUntil, cacheDuration | Validity or cache duration info per SAML metadata semantics |

**Binding** describes how protocol messages are transported. Two endpoints serving the same role using different bindings must not be treated as arbitrarily interchangeable.

The SP and IdP have separate metadata. The SP needs the IdP's endpoints and appropriate keys; the IdP needs the SP's identifier and permitted response-receiving endpoints. Importing one side does not prove the other side has complete configuration.

### 4.2. Trimmed IdP Metadata Example

The snippet below illustrates structure only. The certificate section is a placeholder, not deployment-ready metadata:

```xml
<md:EntityDescriptor
    xmlns:md="urn:oasis:names:tc:SAML:2.0:metadata"
    xmlns:ds="http://www.w3.org/2000/09/xmldsig#"
    entityID="https://idp.anphu.example/saml">
    <md:IDPSSODescriptor
        protocolSupportEnumeration="urn:oasis:names:tc:SAML:2.0:protocol">
        <md:KeyDescriptor use="signing">
            <ds:KeyInfo>
                <ds:X509Data>
                    <ds:X509Certificate>PUBLIC_CERTIFICATE_PLACEHOLDER</ds:X509Certificate>
                </ds:X509Data>
            </ds:KeyInfo>
        </md:KeyDescriptor>
        <md:SingleSignOnService
            Binding="urn:oasis:names:tc:SAML:2.0:bindings:HTTP-Redirect"
            Location="https://idp.anphu.example/saml/sso"/>
    </md:IDPSSODescriptor>
</md:EntityDescriptor>
```

In the example:

- `entityID` identifies the IdP; it should not be treated as the endpoint handling all requests.
- `Location` is the address of the advertised sign-in service.
- `Binding` specifies how that endpoint is used in the protocol.
- `KeyDescriptor` publishes key details for signing purposes in the example.

An implementation still must fully verify metadata, trust policies, and actual protocol messages. Successfully parsing XML proves only that the document is readable at some level.

### 4.3. Certificates in Metadata and TLS Certificates

Certificates or public keys used to verify SAML signatures serve a different role from a website's TLS certificate.

TLS protects the connection to the endpoint according to its mechanisms. Message signatures or metadata signatures protect data according to the corresponding trust relationship. One should not deduce that having valid TLS suffices to trust every assertion or every key supplied by an endpoint.

How signing certificates in SAML are evaluated depends on the deployment's trust model, profile, and policy. Do not assume every certificate in metadata must be handled like a TLS certificate from a public CA, or that every product applies identical certificate expiration rules.

### 4.4. Signed Metadata

Metadata can be signed by the issuing entity or a trusted metadata distributor. In that case, the receiving party needs to know in advance the key or trust chain used to verify the metadata signature.

The metadata signing key is not necessarily the same key used to sign assertions. The two duties must be distinguished in configuration and operational workflows.

If a document embeds a key and uses that same untrusted key to prove "the document is trustworthy," verification fails to establish an initial root of trust. A pre-established trust anchor or an out-of-band verification process is required.

For aggregates containing multiple entities, it is also necessary to specify which entities the publisher has authority to describe and which entities the application is permitted to consume. Trusting an aggregate source should not turn into accepting every partner for every tenant.

## 5. OIDC Discovery and Provider Configuration Documents

In OpenID Connect, discovery can provide a JSON configuration document describing the provider. The document address is determined per discovery rules relative to the issuer; one should not replace those rules with arbitrary URL string concatenation.

Common fields include:

| Field | Meaning |
| --- | --- |
| issuer | Provider identifier; tied to issuer checks in messages |
| authorization_endpoint | Endpoint to start authentication/authorization requests per protocol |
| token_endpoint | Endpoint for exchanges per supported grants/flows |
| jwks_uri | Location publishing the JWK key set |
| response_types_supported | Response types advertised as supported |
| subject_types_supported | Subject identifier types supported |
| id_token_signing_alg_values_supported | ID Token signing algorithms advertised as supported |
| token_endpoint_auth_methods_supported | Client authentication methods advertised at the token endpoint |

Not all fields carry the same mandatory status across all profiles. The discovery document also does not replace client-specific configurations, such as registered redirect URIs or client authentication secrets.

Illustrative trimmed document example:

```json
{
  "issuer": "https://login.anphu.example",
  "authorization_endpoint": "https://login.anphu.example/authorize",
  "token_endpoint": "https://login.anphu.example/token",
  "jwks_uri": "https://login.anphu.example/keys",
  "response_types_supported": ["code"],
  "subject_types_supported": ["public"],
  "id_token_signing_alg_values_supported": ["RS256"],
  "token_endpoint_auth_methods_supported": ["client_secret_basic"]
}
```

This is a data example, not a recommendation for choosing an algorithm or client authentication method for every application.

### 5.1. Issuer Must Match the Configured Party

The application must match the received issuer against the issuer it expects to integrate with per protocol rules. One should not accept a different party merely because the identifier string shares a prefix or a similar-looking domain name.

An issuer can include a path and carry distinct semantics in multi-tenant systems. Arbitrary normalization, stripping paths, or altering delimiters can distort identity boundaries. Use protocol matching libraries and rules instead of approximate matching.

### 5.2. Endpoints May Reside on a Different Domain

A provider may publish endpoints or key addresses on a hostname different from the hostname in the issuer. This is not automatically wrong; it must be evaluated against configuration, discovery source, and integration policy.

Conversely, sharing the same hostname does not prove a URL is an authorized endpoint. Decisions must rest on the accepted configuration set, not merely a simple domain-name comparison.

## 6. What Is JWKS and How Does It Relate to Discovery?

A **JSON Web Key Set — JWKS** is a collection of keys represented in the JWK structure. The OIDC discovery document may point to this key set via `jwks_uri`.

A JWKS can publish multiple keys, such as during key transitions. Common fields in a JWK include key type, key identifier, and public information needed for the corresponding cryptographic operations.

`kid` is an identifier aiding key selection. It is not proof of trust on its own, need not be considered globally unique across all issuers, and does not replace signature verification.

One can visualize:

```text
Issuer accepted by the application
    -> verified discovery document
    -> jwks_uri belongs to accepted configuration
    -> issuer's public key set
    -> select matching key per rules and policy
    -> verify message along with protocol constraints
```

A token self-declaring a `kid` or a key URL must not have authority to expand the set of trusted issuers. Key retrieval must remain tied to the defined issuer and trust configuration.

JWKS also does not replace checks such as audience, timestamps, token type, and transaction binding. Verifying a signature is only one part of accepting a message.

## 7. Ingesting Metadata Without Breaking Trust Boundaries

An ingestion workflow can be organized as follows:

```mermaid
flowchart TD
    A["Identify partner, tenant, environment, and role"] --> B["Verify metadata source per procedure"]
    B --> C["Fetch or receive document within permitted scope"]
    C --> D["Validate format, origin protection, and validity"]
    D --> E["Match identifiers, endpoints, keys, and capabilities"]
    E --> F["Select configuration matching local policy"]
    F --> G["Apply with controls and test integration"]
    G --> H["Monitor updates, expiration, and key changes"]
```

### 7.1. Identify the Right Party and Environment

Before importing, it is necessary to know which of the following the document belongs to:

- The right organization or partner.
- The right tenant, if the provider is multi-tenant.
- The right environment, test or production.
- The right role: IdP, SP, or OIDC provider.
- The right application or integration group within permitted scope.

Two similarly named environments can have different issuers, entityIDs, clients, or keys. Copying test metadata into production without verification can break sign-in or wrongly expand identity acceptance scope.

A filename like `production-metadata.xml` is not proof of environment. Contents must be matched against verified configuration sources.

### 7.2. Verify the Distribution Source

Metadata may be received via file or downloaded from a defined URL. Depending on the protocol and trust model, verification may rely on a properly established HTTPS source, a metadata signature with a pre-trusted key, or a managed exchange process.

A checksum helps verify whether two document copies match. If the checksum and the document are both fetched from an untrusted source, the checksum does not prove the issuing origin.

Do not take an arbitrary URL from user input and let the server immediately download and import it. Beyond trust issues, metadata-fetching features must control outbound network access, redirects, internal destinations, and processing resource limits per system design.

### 7.3. Inspect the Document Before Applying

Check groups to consider include:

| Check Group | Example |
| --- | --- |
| Format | Valid JSON/XML with required structure |
| Parser safety | Size and structure limits; XML processing preventing untrusted input from accessing unintended external resources |
| Origin and protection | Right receiving channel, metadata signature verified when model requires |
| Identifiers | Issuer/entityID matches expected party and environment |
| Endpoints | Right role, binding, address, and network policy |
| Keys | Right purpose, key type, and policy conditions |
| Protocol capabilities | Compatible options that the application is permitted to use |
| Time | Metadata still valid per applicable mechanism |
| Scope | Does not add tenants, partners, or roles outside integration scope |

Just because a new field appears does not mean the corresponding feature must be enabled. Metadata advertises capabilities, while the application decides which capabilities are used in a specific integration.

### 7.4. Keep Local Configuration Under Ownership

It is necessary to define who may edit issuers, entityIDs, endpoints, keys, metadata-fetching mechanisms, and automatic-application conditions. These changes can affect identity spoofing risks or break sign-in.

Information received via metadata should also not automatically overwrite all local rules. For example, a broader capability list must not silently enable an algorithm not yet permitted by application policy.

## 8. Metadata Changes Over Time

### 8.1. Manual File Import vs. Automatic URL Updates

| Usage Method | Advantage | What Must Be Managed |
| --- | --- | --- |
| Static file import | Easy to save reviewed version and control change timing | Easy to overlook when keys or endpoints change |
| URL updates | Can receive planned changes without exchanging files each time | Must manage source, caching, validation, and update-failure behavior |
| Hybrid | Can store verified copy alongside update reception mechanism | Must clarify which version is active and how diffs are handled |

Automation does not remove governance responsibility. It is necessary to specify which changes may be applied via an approved mechanism, which changes require separate handling, and which evidence is retained.

For example, adding a new key in a trusted source on schedule can be part of an automated key-rollover mechanism. Changing the issuer to a different organization is an identity-relationship change and should not be treated as a routine refresh.

### 8.2. Caching Is Not Token Lifetime

A system can maintain different intervals:

- Metadata validity period.
- Metadata cache or refresh schedule.
- Key-set cache interval.
- Assertion or token validity period.
- Application session lifetime.

These values are not automatically equal and do not substitute for one another.

In SAML metadata, `validUntil` and `cacheDuration` serve different roles: validity information is not identical to cache-duration guidance. Appropriate semantics must be applied along with any enclosing-structure constraints, if present.

Do not force a SAML-style `validUntil` field onto OIDC discovery and treat it as a universal standard field across all providers. With discovery and JWKS, caching mechanisms also involve HTTP responses, libraries, configuration, and deployment policies.

### 8.3. When a New Copy Cannot Be Fetched

If a refresh temporarily fails, the system may hold a previously verified copy. Continuing to use that copy must stay within defined validity bounds and policies, rather than extending indefinitely merely to avoid sign-in errors.

Distinctions must be drawn among:

- Having no trusted copy to begin with.
- Having a still-valid copy while refresh temporarily fails.
- Existing copy has expired or exceeded usage limits.
- Receiving a new copy that fails validation.
- Receiving an incident notice requiring removal of a key or trust source.

A faulty new copy should not overwrite a valid active copy with empty data. Conversely, retaining an old copy is not the right response if a key in it has been confirmed compromised and must no longer be trusted.

## 9. Key Rollover in Federation

**Key rollover** is the process of changing keys while ensuring parties continue using the right required keys during the transition period.

### 9.1. Planned Signing-Key Rollover

Suppose an IdP is signing with key K1 and wants to transition to K2. A conceptual plan can be:

1. Publish public key K2 through the trusted metadata or key-set mechanism.
2. Confirm receiving parties can recognize and use K2.
3. Begin signing new messages with K2 per schedule.
4. Maintain ability to verify valid messages still using K1 during an appropriate transition window.
5. Remove K1 once conditions regarding old messages, caches, and policies are met.
6. Verify nodes and receiving parties reflect the desired state.

This is a coordination principle, not a fixed timeline for every system. Overlap duration depends on message lifetimes, update frequency, distribution latency, key policy, and party capabilities.

Metadata may publish multiple keys simultaneously. Receiving parties should not arbitrarily pick the "first key" for every message if the protocol and key data call for a different selection method.

### 9.2. Do Not Confuse Routine Rollover with Key Compromise

If K1 is compromised, continuing to accept K1 just to preserve continuity can continue allowing forged messages to be accepted.

Incident response needs to define the scope of trust cessation, how to update receiving parties, and impacts on already-formed tokens or sessions. Removing a key from a source document does not prove all nodes have stopped using a cached key.

Nor should one infer that deleting a verification key ends all application sessions. Sessions may have been created after tokens were verified and carry independent lifecycles.

### 9.3. Signing Keys and Encryption Keys Have Opposite Usage Directions

For signatures, the issuer holds the private key to sign; the verifier needs the corresponding public key information.

For messages encrypted to a recipient, the sender uses the recipient's public key information; the recipient needs to hold the corresponding private key to decrypt.

Therefore, key publication timing, when to begin using the new key, and how long to retain the old private key can differ between signing-key rollover and encryption-key rollover. Do not apply a single plan verbatim to both purposes without checking the usage flow.

## 10. Example: Handling a Partner's Metadata Change

A project management application accepts An Phu's IdP within An Phu's tenant. New metadata contains three changes:

| Change | Questions to Handle |
| --- | --- |
| Added signing key K2, kept K1 | Does this match the key rollover plan and the right update source? Have receiving parties updated? |
| Changed sign-in endpoint | Is the new target an authorized change, matching protocol and network policies? |
| Changed issuer/entityID | Is this an intentional identifier change? Does it affect account links and tenant boundaries? |

These three changes should not be treated as having identical impact.

Adding a key via a managed mechanism differs from changing the issuer. If the application uses the issuer and subject pair to link users, changing the issuer can make users appear as different identities. Workflows need proper link migration design rather than automatically merging by email.

A change record should preserve:

```text
Partner and tenant: An Phu
Environment: production
Metadata source: verified address or channel
Active version: version ID or content digest
Proposed version: reception timestamp and validation results
Diff: identifiers, endpoints, keys, capabilities, expiration
Decision to apply: rationale and authorized person/mechanism
Outcome: application timestamp, nodes updated, and integration checks
Remaining issues: errors, observability limits, and owner
```

Content digests such as hashes assist in comparing and tracing changes. They do not replace verifying the document source or signature when required by the trust model.

Ability to roll back to a previous configuration can be useful when operational changes fail. However, do not roll back to a key or source whose trust was revoked due to an incident simply because the old version used to work.

## 11. Diagnosing Common Errors

| Symptom | Possibilities to Check | What Not to Do |
| --- | --- | --- |
| Sign-in fails after IdP changes keys | Stale key cache, update not reaching all nodes, wrong key selection | Disable signature checks to let sign-ins pass |
| Some nodes sign in fine, some fail | Metadata/JWKS state or refresh timing differs | Conclude tokens randomly pass/fail without comparing nodes |
| Issuer mismatch | Wrong tenant, environment, discovery source, or identifier config | Ignore issuer or switch to approximate matching |
| Key not found by kid | Key rollover, stale cache, message not from permitted source | Fetch keys from whatever URL the message points to |
| Response delivered to wrong application | Wrong client, entityID, ACS, or redirect URI registration | Open all callback addresses to dodge the error |
| Metadata downloads but source verification fails | Wrong signature, trusted key, altered document, or wrong source | Accept merely because XML/JSON parses |
| Sign-in still works after deleting source key | Cache still retains key or application session already exists | Infer that the source action revoked all access |
| Token has valid signature but is rejected | Invalid audience, time, transaction, token type, or other condition | Drop remaining checks because signature passed |

An unknown `kid` can appear from a legitimate key rollover, or from invalid input. Refresh mechanisms must be rate-limited and bound to the accepted configuration source, avoiding letting every unknown input trigger uncontrolled metadata fetches.

Operational logs should record the integrated party, refresh time, version or content digest, change type, and verification result. There is no need to log private keys, client secrets, full assertions, or full tokens to diagnose most configuration errors.

## 12. Key Points to Keep Clear in the Model

Federation metadata describes the configuration of participating parties; local trust relationships determine which parts of that description are accepted and used.

SAML metadata, OIDC discovery, and JWKS relate to the same integration problem yet have distinct schemas and roles. Discovery can point to JWKS; JWKS supplies keys; sign-in messages still must be fully verified per protocol.

Updating metadata must ensure the right source, right identifiers, right scope, and the ability to handle changes over time. A stable integration requires managing the active version, key rollover schedules, caches, update failures, and sessions or tokens with independent lifecycles.
