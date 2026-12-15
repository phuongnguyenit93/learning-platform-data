# Signing Requests, Responses, Assertions, and Trust Configuration

In SAML, a signature is only valuable when the receiver knows precisely who is permitted to sign, which key is trusted, and which portion of the data was protected. A message containing a `Signature` element or carrying a certificate does not automatically become a trustworthy login result.

With Keycloak, three decisions must be separated: whether the Service Provider signs `AuthnRequest`, whether Keycloak signs `Response`, and whether Keycloak signs `Assertion`. When Keycloak brokers to an external IdP, the direction of issuance and verification reverses according to Keycloak's role on that connection.

This lesson explains the scope of each signature type, how to design trust configurations, and how to operate keys in an SSO system. The content applies independently of the application's programming language.

## 1. What does a SAML signature protect?

A valid digital signature allows the receiver to verify:

- The signed portion of data has not been altered according to the corresponding cryptographic check.
- The signature was created using the private key corresponding to the public key used for verification.

To conclude that "the data came from an IdP/SP the system trusts," the receiver must also have a trust mapping from the issuer/connection to that public key.

A signature does not by itself guarantee:

- That the assertion is intended for the right application.
- That the message is still within its validity window.
- That the response is answering a valid request.
- That the user has permission to access all resources.
- That the contents were kept confidential.
- That the result has not already been reused.

Therefore, signature configuration must be paired with checks for issuer, audience, recipient, destination, timing, request correlation, and replay protection.

## 2. Determining signing direction by role

### 2.1. Keycloak as Identity Provider

```mermaid
flowchart LR
    S[SP Application] -->|AuthnRequest: SP signs when required| K[Keycloak IdP]
    K -->|Response and/or Assertion: Keycloak signs| S
    SC[Registered SP public key] -.-> K
    KC[Distributed Keycloak public key] -.-> S
```

| Message/data portion | Who holds signing private key? | Who verifies? | Which key must receiver trust? |
|---|---|---|---|
| `AuthnRequest` | SP | Keycloak | Registered signing key of the SP |
| `Response` | Keycloak | SP | Signing key of the Keycloak IdP |
| `Assertion` | Keycloak | SP | Signing key of the Keycloak IdP |

Never give Keycloak's private key to the SP. The SP only needs the public key/certificate to verify. Similarly, Keycloak does not need the SP's private key to verify requests.

### 2.2. Keycloak as broker to an external SAML IdP

On the external source connection, Keycloak is the SP:

| Message/data portion | Who signs? | Who verifies? |
|---|---|---|
| `AuthnRequest` sent to external source | Keycloak, if configuration requires | External IdP |
| `Response` from external source | External IdP per contract | Keycloak |
| `Assertion` from external source | External IdP per contract | Keycloak |

If downstream applications also use SAML, Keycloak issues separate responses/assertions for those applications. The two connections have separate issuers, audiences, endpoints, signature policies, and trust relationships. Never forward the external source's response verbatim as the result for the application.

## 3. Signing AuthnRequest: protecting requests from the SP

`AuthnRequest` can contain issuer, request ID, destination, and requests for ACS, NameID, or authentication context. When properly signed, the IdP can verify that the request came from the SP owning the registered key and that the signed parts were not modified.

Example contract:

```text
SP Entity ID: https://reports.example.org/saml/metadata
IdP: Keycloak realm workforce
Request binding: HTTP-Redirect
SP signs AuthnRequest: yes
Keycloak requires client signature: yes
SP public key: taken from verified SP metadata
Valid ACS: https://reports.example.org/saml/acs
```

Even when the signature is valid, Keycloak must still check the ACS and other values against client configuration. An SP with a valid key must not be allowed to request sending assertions to an arbitrary URL.

### When should request signing be required?

Base this on the security contract and SP capabilities. Signing requests is especially helpful when protecting request parameters, authenticating the request's origin, and limiting request tampering in transit.

However, request signatures do not replace:

- Registering permitted endpoints.
- Restricting supported clients and bindings.
- Authenticating users at the IdP.
- Validating responses at the SP.

If a partner does not support signing requests, evaluate the configuration and required constraints separately. Never use an SP's inability to sign requests as an excuse to disable response/assertion signature verification in the opposite direction.

## 4. Signing Response: protecting the outer result message

`Response` is the protocol envelope, typically containing:

- Response ID and issuer.
- `Destination`.
- `InResponseTo`.
- `Status`.
- Inner assertion or encrypted assertion.

When a response is signed, the protection scope depends on the signature's references and transforms. When properly issued and processed, a response signature protects the response's contents per that scope, including the covered inner data.

The receiver must use the exact response that was verified for subsequent processing. Never verify one element and then read another element with similar content.

Signing the response is useful when the SP requires integrity checks on the outer envelope. However, the SP must still check audience, timing, and assertion conditions; a signed response does not render those conditions unnecessary.

## 5. Signing Assertion: protecting claims about the subject

`Assertion` contains issuer, subject, conditions, and statements such as authentication information or attributes. An assertion signature protects that claim itself according to the signature's reference.

This allows the receiver to verify subject and attribute data issued by the IdP. However, if only the assertion is signed, do not automatically treat all outer response fields as protected by that signature.

Example:

```text
Response
├── Destination
├── InResponseTo
├── Status
└── Assertion  ← signed portion in an assertion-only signing model
    ├── Issuer
    ├── Subject and SubjectConfirmationData
    ├── Conditions and AudienceRestriction
    └── AuthnStatement / AttributeStatement
```

The receiver must still apply appropriate Web Browser SSO rules. Recipient, request, and timing constraints inside subject confirmation are also vital, especially for bearer assertions.

### Sign Response, Assertion, or both?

| Policy | May be appropriate when | What must be verified |
|---|---|---|
| Sign Response | SP accepts the response-signing model and processes the assertion within the protected scope | SP actually verifies the right response and all assertion conditions |
| Sign Assertion | SP requires assertions to have their own signature | Handling of the outer envelope and all profile constraints remains secure |
| Sign both | SP contract requires it or both verification forms must be satisfied explicitly | Both sides are compatible and verify accurately per policy |

There is no rule that "any single signature is enough" for every SP. Nor should one conclude that every deployment must sign both while ignoring the chosen profile and contract.

## 6. XML Signature works by reference

An XML signature does not simply sign the entire XML string as it appears on screen. A conceptual structure includes:

```xml
<ds:Signature xmlns:ds="http://www.w3.org/2000/09/xmldsig#">
  <ds:SignedInfo>
    <ds:CanonicalizationMethod Algorithm="..."/>
    <ds:SignatureMethod Algorithm="..."/>
    <ds:Reference URI="#ID_OF_ELEMENT_TO_PROTECT">
      <ds:Transforms>...</ds:Transforms>
      <ds:DigestMethod Algorithm="..."/>
      <ds:DigestValue>...</ds:DigestValue>
    </ds:Reference>
  </ds:SignedInfo>
  <ds:SignatureValue>...</ds:SignatureValue>
  <ds:KeyInfo>...</ds:KeyInfo>
</ds:Signature>
```

This is a structural diagram, not a verifiable signature.

The verification process must cover both aspects:

1. The `Reference` must point to the exact data being processed, with valid transforms and digest.
2. The signature over `SignedInfo` must be valid under an allowed algorithm and trusted key.

Canonicalization brings XML into a standardized representation before the corresponding checks. It does not make all text alterations harmless. Pretty-printing, changing namespaces, transforming documents, or passing XML through an intermediary layer can affect the result.

### Risk of verifying one part and using another

A receiver can fail if it:

```text
Finds the first Signature → verifies successfully
Finds the first Assertion via another query → uses it to create an account
```

The two queries may not select the same protected element. This belongs to the class of XML signature wrapping issues and unsafe XML ID/structure handling.

The solution is not adding a few extra search conditions to a custom parser. Use a maintained, patched SAML implementation and configure it to properly verify the profile, references, and the element used to establish identity.

## 7. HTTP-Redirect and HTTP-POST sign differently

### 7.1. Redirect binding

With HTTP-Redirect, the binding signature typically resides in URL parameters, alongside fields such as:

```text
SAMLRequest=...
RelayState=...        (if present)
SigAlg=...
Signature=...
```

The signature is computed over the parameter string and binding encoding rules. Never extract the decompressed XML and validate it as though it were always an embedded XML signature inside the document.

Common errors:

- A proxy or intermediary layer alters query encoding.
- A library reorders or reconstructs parameters violating the rules.
- The two sides disagree on the algorithm.
- Only looking at decoded XML and concluding the request is "unsigned" because no `Signature` element appears.

Therefore, when diagnosing Redirect binding issues, inspect the binding parameters in a controlled manner, not just the XML contents.

### 7.2. POST binding

With HTTP-POST commonly used in Web Browser SSO, XML is Base64-encoded in a form; XML signatures may reside in the response or assertion per the selected policy.

Base64 does not protect data and does not prove origin. The browser submitting a form to the ACS does not replace SAML validation by the SP.

Do not apply the Redirect binding's signing method to a POST message or vice versa. Let a standards-compliant SAML library handle the binding.

## 8. Keycloak-side configuration when acting as IdP

For a SAML client, common options relate to:

| Goal | Common configuration label | Direction of effect |
|---|---|---|
| Require SP to sign requests | Client Signature Required | Keycloak validates incoming messages from the client per the requirement |
| Sign response/document sent to SP | Sign Documents | Keycloak issues signed documents per supported flows |
| Sign assertions individually | Sign Assertions | Keycloak signs assertions before sending to SP |
| Encrypt assertions | Encrypt Assertions | Keycloak uses the SP's encryption public key when configured |
| Select signing algorithm and related key/signature format | Algorithm, certificate, and key fields in the active configuration | Align compatibility and policy |

Label names or locations can change across versions; read them by message direction. For example, requiring client signatures checks the inbound direction and does not automatically enable Keycloak's outbound signing.

A policy-level illustrative configuration:

```text
Client: reports-saml
Keycloak is: IdP
SP must sign AuthnRequest: yes
SP verification key: registered signing certificate
Keycloak signs Response: yes
Keycloak signs Assertion: per SP contract
Algorithms: chosen from set supported by both parties and allowed by organization
ACS: restricted strictly to application endpoints
```

This is not an API payload. Actual settings must be cross-checked against the SP's metadata and capabilities.

## 9. Keycloak-side configuration when acting as a SAML broker

In a SAML Identity Provider, separate these requirements:

| Goal | Direction of trust |
|---|---|
| Sign AuthnRequests sent by Keycloak | External IdP trusts Keycloak SP's public key |
| Verify external source signature | Keycloak trusts external IdP's signing key |
| Require signed assertions per contract | Keycloak accepts only results meeting that policy |
| Require/allow encrypted assertions | IdP uses Keycloak's public key; Keycloak holds the decryption private key |

Labels such as requiring signed AuthnRequests, Validate Signature, or requiring signed assertions must be read in the role where Keycloak is the SP. Do not copy values verbatim from a SAML client assuming they act in the same direction.

When encryption is needed, the decryption key and signature verification key serve two different purposes. Some deployments may use the same key material by configuration, yet one should never confuse them as one permission or one operation.

If the external source signs responses while the contract requires signed assertions, both sides must align the configuration. Never resolve it by accepting arbitrary data after disabling verification.

## 10. Public certificates do not create trust on their own

An X.509 certificate is commonly used to package a public key in SAML metadata or configuration. Distinguish:

| Object | Function |
|---|---|
| Signing private key | Creates signatures; must be protected and used only by the issuer |
| Signing certificate/public key | Allows receivers to verify signatures |
| Decryption private key | Reads content encrypted for the receiver |
| Encryption certificate/public key | Allows senders to encrypt data intended for the receiver |
| TLS certificate | Authenticates and protects HTTPS connections per TLS mechanisms |

SAML and TLS certificates do not have to be the same certificate. They can also have different rotation schedules and trust roots.

### 10.1. KeyInfo is a hint, not self-asserted trust

A message can carry `KeyInfo`, certificates, or key selection hints. The receiver must never accept any arbitrary key carried by the message itself.

Doing so would allow an untrusted sender to generate a key pair, self-sign data, and attach its own public key. The signature would be cryptographically valid yet would not prove the identity of the registered partner.

The key must match a configured trust anchor: verified metadata, a registered certificate, or an organizationally approved trust verification mechanism.

### 10.2. Self-signed does not mean unusable for SAML

In a model pinning keys/certificates from verified metadata, a self-signed certificate can serve SAML verification. The deciding factor is how the key is distributed and bound to the right trusted party, not merely whether it chains to a public CA like HTTPS.

Conversely, a certificate issued by a public CA does not by itself grant its holder permission to issue assertions for the organization's realm or SP.

How certificate expiration and chains are checked can vary across SAML products. Do not assume behavior from HTTPS browsers; define explicit policies and tests for expiration, key replacement, and trust revocation.

## 11. Metadata is a security configuration document

Metadata can supply entity IDs, endpoints, and keys for signing or encryption. Importing metadata reduces manual errors, yet you must check:

1. Whether the metadata source is truly the confirmed partner.
2. Whether Entity IDs and endpoints belong to the right environment.
3. Which keys are for signing and which are for encryption.
4. Whether multiple keys exist due to an active rotation or an unintended setting.
5. Whether metadata is signed and its signature is verified against an appropriate trust anchor.
6. Whether updates are manual or automatic, and what caching or latency applies.

HTTPS when fetching metadata protects the channel per TLS settings, but does not substitute for knowing that the URL belongs to the right partner and purpose. Likewise, signed metadata is only helpful when the metadata-signing key is already established as trusted.

Importing metadata once does not mean the partner's new keys will automatically be accepted later. You must know the actual mechanism of both Keycloak and the peer SP/IdP.

## 12. Algorithms and compatibility policy

Policy should allow only algorithms currently approved by the organization and correctly implemented by both sides. Signing algorithms, digest algorithms, canonicalization, and key identification mechanisms can all cause compatibility failures.

A practical rule:

```text
Partner proposes algorithm
→ check allowed policy
→ check support in Keycloak and partner product
→ test messages needing signatures in both directions
→ document contract
```

Never downgrade to weak algorithms just because a legacy configuration uses them or an old guide shows them in an example. If legacy system constraints exist, address upgrade plans or integration scope explicitly instead of silently lowering the realm's global policy.

Signatures and digests are two distinct checks. Changing a single algorithm field does not mean the entire cryptographic configuration is aligned.

## 13. Planned key rotation

Key rotation requires coordinated changes on both the issuing and verifying sides. A sound plan typically has phases:

### Phase 1: prepare the new key

- Generate or introduce the new key into the key management system in use.
- Identify which key will sign and the scope of affected clients/providers.
- Distribute the new public key via trusted channels or metadata per the agreed mechanism.
- Verify receivers have loaded the new key, including caches and multiple application nodes.

### Phase 2: switch to issuing with the new key

- Switch the signing key per deployment configuration.
- Execute affected signed login and logout flows.
- Check error logs and critical SPs/IdPs, not just a single test client.

### Phase 3: conclude the transition period

- Keep verifying the old key for as long as needed per message lifecycles and policy.
- For decryption keys, separately ensure ability to still read content encrypted for the old key during transition.
- Remove the old key once decommission criteria are met.
- Archive evidence and update inventory.

Do not confuse "a key is no longer used for new signatures" with "the old public key must immediately be deleted from every receiver." In a key compromise event, emergency procedures may require faster trust revocation accepting service impact; evaluate separately.

## 14. Suspected private key compromise

A compromised signing private key can allow forged messages under the key owner's identity if receivers still trust that key.

Response must include:

- Stopping use of the suspected key and generating a replacement key.
- Updating trust at affected partners.
- Assessing messages, accounts, sessions, and permissions that may have been abused.
- Handling sessions/tokens per incident scope; rotating keys does not automatically clear previously created application sessions.
- Identifying the root cause of compromise and fixing key management paths.

Never send private keys in emails, tickets, or logs to help the other party verify. Such a request indicates confusion over key usage direction and must be corrected by distributing the public key properly.

## 15. Signature and trust verification matrix

The table below is a test plan, not executed test results:

| Case | Outcome to confirm |
|---|---|
| Request properly signed with registered SP key | Keycloak accepts if other conditions are valid |
| Missing signature when client signature is required | Rejected |
| Request altered after signing | Rejected |
| Response/assertion signed with untrusted IdP key | Rejected |
| Message carries self-chosen certificate in `KeyInfo` | Not automatically accepted as a new trusted party |
| Valid signature but wrong audience | Rejected |
| Valid signature but expired assertion | Rejected |
| Response signed only while SP requires signed assertion | Not treated as satisfying the contract |
| Redirect binding parameter encoding altered | Verification failure caught, not bypassed by disabling checks |
| New key distributed | Both sides and relevant nodes verify properly |
| Old key removed after transition period | Messages under removed key are no longer accepted |
| Signed logout | Logout flow complies with separately agreed policy |

Tests involving tampered or missing signatures should use test accounts and test environments with controlled data. There is no need to record raw assertions containing personal data in reports to prove a signature error.

## 16. Diagnosing errors without weakening configuration

| Symptom | Priority checks |
|---|---|
| No `Signature` seen in request XML | Does the request use Redirect binding query signatures? |
| Invalid signature after key change | Does the receiver have the new key yet; are caches or multiple nodes stale? |
| Signature valid in a tool yet rejected by product | Are there differences in algorithm policy, references, structure, or issuer trust? |
| Response signed yet SP reports unsigned assertion | SP requires assertion-level signature, not just response envelope |
| Metadata loads yet key is not used | Check update mechanism, key usage, and key selection settings |
| Fails only behind proxy | Query encoding, public URLs, and message modification in transit |
| Valid signature yet login still fails | Audience, recipient, request correlation, timing, and NameID |

During diagnosis, change one factor at a time with a clear hypothesis and keep before/after evidence. Disabling signature verification merely removes a trust boundary; it does not prove the integration issue is fixed.

A trustworthy SAML configuration documents both directions: who signs with which key, and who is allowed to trust that key for which message types. Signing requests, signing responses, and signing assertions are distinct decisions that must align with Keycloak's role, bindings, partner contracts, and key management lifecycles.