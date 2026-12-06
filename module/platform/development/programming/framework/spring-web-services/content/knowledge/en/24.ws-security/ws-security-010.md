# Encryption, Decryption, and Sign–Encrypt Ordering Between Two Parties

In an enterprise SOAP integration, **encryption** and **digital signatures** answer two different questions: *who is allowed to read the data?* and *who signed the data, and has it been modified?* When combining them on a SOAP message, the order—**sign then encrypt** or **encrypt then sign**—determines what content is actually signed, what appears on the wire, and how the receiver must process it under policy. A misconfiguration can let the server decrypt the XML yet fail signature verification, or produce a mathematically valid signature that does not cover the XML element consumed by the endpoint.

This lesson belongs to the **WS-Security** chapter of the `SPRING_WEB_SERVICES` module. In **contract-first** development, XSD/WSDL define the SOAP Body, requests/responses, endpoints, and SOAP Faults; JAXB/OXM maps data; `WebServiceTemplate` and `@Endpoint` implement sender and receiver; and `Wss4jSecurityInterceptor` provides message-level security via **XML Signature, XML Encryption, X.509, and WS-Security**. TLS/mTLS, resource authorization, WS-Addressing, certificates, and compatibility testing are related layers that **do not automatically replace** message-security checks.

Examples target **Spring Web Services 4.1.x**, Apache WSS4J 2.x, Java 17+, and Jakarta JAXB. Referenced standards include OASIS Web Services Security, WSS X.509 Token Profile, WS-SecurityPolicy, and W3C XML Signature/XML Encryption. **There is no single order universally right for every partner**: `SignBeforeEncrypting` and `EncryptBeforeSigning` are policy choices that both sides must explicitly agree upon and verify against real XML. Sample algorithms, aliases, and URIs here are illustrative; never use sample passwords/keystores in production.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **integrity, authentication, confidentiality, and authorization** in SOAP message security.
2. Explain the roles of **private signing keys**, **public verification certificates**, **recipient public encryption keys**, **recipient private decryption keys**, and trust anchors.
3. Describe `ds:Signature`, `ds:Reference`, `wsu:Id`, `xenc:EncryptedData`, `xenc:EncryptedKey`, and `wsse:SecurityTokenReference` inside an Envelope.
4. Trace **sign → encrypt** and **encrypt → sign** flows, as well as how the receiver decrypts and verifies per policy.
5. Interpret `securementActions` and `validationActions` on `Wss4jSecurityInterceptor` without confusing action tokens with business commands.
6. Configure SOAP **clients** and **servers** separately so requests and responses are signed/encrypted using **keys in the right direction**.
7. Specify **XML parts to sign/encrypt**, check coverage, and prevent XML signature wrapping, header tampering, or misrouted payloads.
8. Design truststores/keystores, AES/RSA-OAEP, certificate rotation, replay windows, Timestamps, and safe SOAP Faults.
9. Write tests for tampering, wrong keys, wrong policy ordering, missing signatures, decryption failures, SOAP versions, and Java/.NET interoperability.
10. Explain how MTOM/attachments, SOAP intermediaries, and WS-Addressing affect signature/encryption scope.

## 1. Scenario: System A Calls System B's OrderService

Suppose **A** is a SOAP client sending `SubmitOrderRequest` containing sensitive data to **B**, a Spring-WS server; B returns `SubmitOrderResponse` with order details. Contract-first defines:

~~~text
Namespace: urn:example:orders:v1

{urn:example:orders:v1}SubmitOrderRequest
{urn:example:orders:v1}SubmitOrderResponse
{urn:example:orders:v1}OrderFault

WSDL 1.1 operation: SubmitOrder
SOAP binding: 1.1 or 1.2 per contract
WS-SecurityPolicy: sign Body, encrypt Body; Timestamp;
                   requires signer identity and protection order
~~~

Unprotected Body example:

~~~xml
<ord:SubmitOrderRequest xmlns:ord="urn:example:orders:v1">
  <ord:requestId>REQ-2030-015</ord:requestId>
  <ord:buyerId>BUYER-42</ord:buyerId>
  <ord:amount>1250000</ord:amount>
  <ord:currency>VND</ord:currency>
</ord:SubmitOrderRequest>
~~~

**Never** expose `buyerId` and `amount` verbatim in SOAP Faults or logs if restricted by policy. When A signs, only A or a holder of a valid signing key can create that signature; when A encrypts using B's public key, only B holding the matching private decryption key can decrypt (under valid cryptographic algorithms and key governance).

### 1.1. What Each Mechanism Guarantees

| Mechanism | Provides | Does NOT automatically provide |
| --- | --- | --- |
| TLS | Channel confidentiality between TLS endpoints; server auth via cert | Message integrity across TLS-terminating proxies or store-and-forward |
| mTLS | Transport-layer client auth via certificate | Signing individual SOAP elements or signing on behalf of another caller |
| XML Signature | Integrity of signed `ds:Reference` targets; identifies signing key | Data confidentiality; signing every Header by default |
| XML Encryption | Confidentiality of encrypted parts per recipient keys | Proof that sender signed or is authorized |
| WS-Security UsernameToken | Carries/validates credentials per profile | Encrypting the Body; replacing SOAP signature policies |
| Timestamp + replay cache | Limits replay within time window when properly configured | Exactly-once business execution |
| Application authorization | Can caller execute operation on `buyerId`? | Does not replace signature/encryption checks |
| Idempotency key in Body | Reduces duplicate order risk for identical intent when server enforces | Does not replace MessageID, Timestamp, or signatures |

A schema-valid SOAP Body **does not prove** the caller is trusted. Conversely, a valid signature **does not prove** `amount` is within business limits or the caller is authorized to create orders.

### 1.2. Bidirectional Exchanges Are Two Distinct Protections

~~~mermaid
sequenceDiagram
    autonumber
    participant A as SOAP Client A
    participant B as Spring-WS Server B
    A->>A: Sign with A's private key
    A->>A: Encrypt for B's public key
    A->>B: Secured SubmitOrderRequest
    B->>B: Decrypt with B's private key
    B->>B: Verify A's signature + trust/coverage
    B->>B: XSD / authorization / application service
    B->>B: Sign response with B's private key
    B->>B: Encrypt response for A's public key
    B-->>A: Secured SubmitOrderResponse
    A->>A: Decrypt with A's private key
    A->>A: Verify B's signature + trust/coverage
~~~

These steps show a **sign-then-encrypt profile**. If partners select encrypt-then-sign, the order and what gets signed change. You cannot use the same `securementEncryptionUser` on both sides: **requests are encrypted for B**, while **responses are encrypted for A**.

## 2. Four Key Types and Their Roles in Both Directions

### 2.1. Request A → B

| Task | Key/certificate used | Performed by |
| --- | --- | --- |
| **Sign request** | A's **private signing key** | A |
| **Verify request** | A's **public cert/trust chain** | B |
| **Encrypt request** | B's **public encryption cert** | A |
| **Decrypt request** | B's **private decryption key** | B |

### 2.2. Response B → A

| Task | Key/certificate used | Performed by |
| --- | --- | --- |
| **Sign response** | B's **private signing key** | B |
| **Verify response** | B's **public cert/trust chain** | A |
| **Encrypt response** | A's **public encryption cert** | B |
| **Decrypt response** | A's **private decryption key** | A |

Never confuse "encrypting with a private key" with digital signatures: XML Signature uses asymmetric signing per agreed algorithm; XML Encryption typically encrypts data with a **symmetric session key** and then wraps (transports) that session key using **the recipient's public key**. `xenc:EncryptedKey` and `xenc:EncryptedData` link via KeyInfo/references. A does not need B's private encryption key to send a request.

### 2.3. Keystores, Truststores, and Crypto

| Store | Contents | Used for |
| --- | --- | --- |
| A signing keystore/HSM | A's private signing key + cert/chain | Generating `ds:Signature` |
| B signature truststore/crypto | A's trusted cert/CA chain | Verifying request signer |
| A encryption-recipient crypto | B's public encryption cert/chain | Selecting recipient B |
| B decryption keystore/HSM | B's private decryption key | Decrypting `EncryptedKey` |
| B signing keystore/HSM | B's private signing key | Signing response |
| A signature truststore/crypto | B's trusted signer cert/CA chain | Verifying response |
| B encryption-recipient crypto | A's public encryption cert | Encrypting response for A |
| A decryption keystore/HSM | A's private decryption key | Decrypting response |

One physical keystore can hold multiple entries or let one keypair serve two roles if policy permits, yet **never merge logical roles** in your design. Keep bean/alias names descriptive of purpose and confirm certificates permit the usage under key usage/EKU/trust policies.

## 3. How WS-Security Uses XML Signature and XML Encryption

SOAP security metadata usually resides in `<wsse:Security>` inside the **SOAP Header**, while sensitive Body content may be replaced by `<xenc:EncryptedData>` when encrypted.

### 3.1. Signature Structure

A **diagrammatic fragment**, not a verifiable signature since values are omitted:

~~~xml
<wsse:Security
    xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"
    xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd"
    xmlns:ds="http://www.w3.org/2000/09/xmldsig#">
  <wsu:Timestamp wsu:Id="TS-1">
    <wsu:Created>2030-01-01T01:00:00Z</wsu:Created>
    <wsu:Expires>2030-01-01T01:05:00Z</wsu:Expires>
  </wsu:Timestamp>

  <ds:Signature>
    <ds:SignedInfo>
      <ds:CanonicalizationMethod Algorithm="..."/>
      <ds:SignatureMethod Algorithm="..."/>
      <ds:Reference URI="#Body-1">
        <ds:Transforms>...</ds:Transforms>
        <ds:DigestMethod Algorithm="..."/>
        <ds:DigestValue>...</ds:DigestValue>
      </ds:Reference>
      <ds:Reference URI="#TS-1">
        <ds:Transforms>...</ds:Transforms>
        <ds:DigestMethod Algorithm="..."/>
        <ds:DigestValue>...</ds:DigestValue>
      </ds:Reference>
    </ds:SignedInfo>
    <ds:SignatureValue>...</ds:SignatureValue>
    <ds:KeyInfo>
      <wsse:SecurityTokenReference>...</wsse:SecurityTokenReference>
    </ds:KeyInfo>
  </ds:Signature>
</wsse:Security>
~~~

- `ds:Reference URI="#Body-1"` points to a **resolver-recognized ID node**, typically `wsu:Id` on the SOAP Body.
- `ds:DigestValue` verifies reference content after transforms/canonicalization.
- `ds:SignatureValue` authenticates `SignedInfo` with the signing key.
- `KeyInfo/SecurityTokenReference` locates the certificate/key (e.g., BinarySecurityToken); **it does not mean the certificate is trusted**.
- A valid signature protects only **the references actually signed**; adding a critical unsigned Header introduces target/operation tampering risks.

Never construct `ds:Signature` via string concatenation or custom canonicalization. WSS4J/Santuario handles XML Signature; the application verifies **signed scope, trust, and consumed nodes** per policy.

### 3.2. Encryption Structure

XML Encryption layout (placeholder values):

~~~xml
<soap:Body
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:xenc="http://www.w3.org/2001/04/xmlenc#"
    xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd"
    wsu:Id="Body-1">
  <xenc:EncryptedData Id="ED-1" Type="http://www.w3.org/2001/04/xmlenc#Content">
    <xenc:EncryptionMethod Algorithm="...AES-GCM..."/>
    <xenc:CipherData>
      <xenc:CipherValue>...base64-ciphertext...</xenc:CipherValue>
    </xenc:CipherData>
  </xenc:EncryptedData>
</soap:Body>
~~~

In a security Header block, `xenc:EncryptedKey` carries the session key encrypted with **the recipient's public key**:

~~~xml
<xenc:EncryptedKey xmlns:xenc="http://www.w3.org/2001/04/xmlenc#">
  <xenc:EncryptionMethod Algorithm="...RSA-OAEP..."/>
  <xenc:CipherData>
    <xenc:CipherValue>...wrapped-key...</xenc:CipherValue>
  </xenc:CipherData>
  <xenc:ReferenceList>
    <xenc:DataReference URI="#ED-1"/>
  </xenc:ReferenceList>
</xenc:EncryptedKey>
~~~

This is a **structural fragment**, not a runnable SOAP message complete with KeyInfo, WS-Security headers, and algorithms. When encrypting **Body content**, the `soap:Body` element remains while its children become `xenc:EncryptedData`; when encrypting an **element**, the element itself is replaced. `Content` vs. `Element` encryption impacts QNames, routing, and validation, so agree with your partner.

### 3.3. A Signature and a Ciphertext Alone Are Not Enough to Trust a Message

Ask further:

- Does the signature cover **the right Body** plus `To`, `Action`, `MessageID`, and `Timestamp` per policy?
- **Whose certificate**, trust chain, and signer authorization is the receiver verifying?
- Does the recipient key match the private decryption key and intended partner?
- Can algorithms be downgraded to RSA v1.5 / SHA-1 / 3DES via an unsafe configuration?
- Is the SOAP Body processed by JAXB truly **the exact node** decrypted and verified?
- Are WS-Security replay/caches and time windows enforced?
- Are MIME attachments outside `ds:Reference`/`xenc:DataReference`?

## 4. Sign First, Then Encrypt: `SignBeforeEncrypting`

**`SignBeforeEncrypting`** is the default order in **WS-SecurityPolicy 1.3 Protection Order** when policy is used without an explicit alternative. Conceptually:

1. Construct SOAP Body/Headers in **plaintext**.
2. Compute digests/canonicalization and create `ds:Signature` over selected parts.
3. Encrypt the Body/parts needing confidentiality using the appropriate key/session key.
4. Depending on policy, **encrypt the signature as well** (`EncryptSignature`), not only the Body.
5. Send the protected SOAP security envelope.

~~~mermaid
flowchart LR
    A["Plain SOAP Body + signed Headers"] --> B["XML Signature with A's private key"]
    B --> C["Encrypt Body/parts for B's public key"]
    C --> D["If policy: Encrypt Signature"]
    D --> E["Wire SOAP message"]
~~~

### 4.1. Which Data Is Signed?

With sign-then-encrypt, **the signature is computed over plaintext** of the selected nodes. Encryption then hides that plaintext. The receiver must decrypt the encrypted parts to **recover the signed data** and verify the signature against its references/transforms.

Never assume a signature is missing just because a packet capture shows the Body as `EncryptedData`. The signature sits in `wsse:Security`, and even the signature itself can be encrypted under an `EncryptSignature` policy.

### 4.2. Why Do Many Systems Choose `SignBeforeEncrypting`?

- The signature expresses the integrity of the **decrypted business payload**, closely matching what the endpoint consumes.
- Supports **signature protection** policies, hiding signature metadata when required.
- It is the WS-SecurityPolicy 1.3 default when protection order is specified.
- Fits well when both parties align and test the profile/policy.

On the flip side, an intermediary lacking the decryption key may **not be able to fully verify** signatures over plaintext; never build a gateway expecting "verify before decrypt" by guesswork if a sign-before-encrypt profile wraps signed contents in encryption.

### 4.3. Common Failure Case

If A signs `<ord:SubmitOrderRequest>` yet B after decryption consumes a **different node absent from references**, the signature reports valid for the original node while business logic runs on the spoofed node—a form of XML Signature Wrapping. Enforce exact signed-part coverage, ID uniqueness, and binding to the JAXB-mapped node.

An unsigned `wsa:To` header can still be altered by an intermediary; if the server routes on `To`, sign it or protect it via a reviewed trust/transport policy. Never assume "Body is signed so all metadata is safe."

## 5. Encrypt First, Then Sign: `EncryptBeforeSigning`

With **`EncryptBeforeSigning`**, protection proceeds in reverse:

1. Construct plaintext SOAP Body/parts.
2. Encrypt selected parts into **ciphertext/`EncryptedData`** using B's public key.
3. Compute `ds:Signature` over the **resulting encrypted XML** or parts per WS-SecurityPolicy.
4. Send the message carrying encrypted parts and the corresponding signature.

~~~mermaid
flowchart LR
    A["Plain SOAP Body + headers"] --> B["Encrypt Body/parts for B's public key"]
    B --> C["Signature over ciphertext with A's private key"]
    C --> D["Wire SOAP message"]
~~~

### 5.1. Differences from Sign-Then-Encrypt

| Property | `SignBeforeEncrypting` | `EncryptBeforeSigning` |
| --- | --- | --- |
| Signature computed over | Plaintext of selected parts | Ciphertext of selected parts |
| Message creation order | Sign → Encrypt | Encrypt → Sign |
| What receiver needs to verify | Usually must decrypt first to access signed plaintext | Can verify ciphertext before decrypting when references/policy align |
| Who reads plaintext? | Authorized recipient after decrypt | Same; ciphertext signature reveals no plaintext |
| Is the signature encrypted? | Possibly, per `EncryptSignature` policy | Outer ciphertext signature usually stays visible; other policies may protect further |
| Notable benefit | Signs clear business content prior to encryption | Verifier can check ciphertext integrity without reading plaintext |
| Caution | Signatures/references after decryption | Verify exact ciphertext and bind it to decrypted plaintext |

This is a **conceptual difference**, not a guarantee that any proxy can verify without the recipient key. Whether verification works before decryption depends on signature references, token visibility, algorithms, policies, and whether anything else is encrypted.

### 5.2. Neither Ordering Makes a Message "Automatically Bulletproof"

- Sign-before-encrypt signing the wrong node still leaves real JAXB data unprotected.
- Encrypt-before-sign without checking signer trust still fails to authenticate the sender.
- Encrypting one sensitive field while leaving plaintext tokens/PII in Headers leaks data.
- A signature over ciphertext does not protect unreferenced Headers.
- Without replay protection, a validly signed message can still be replayed.
- Without TLS/hostname verification, metadata/endpoint routing stays exposed despite Body encryption.

**Pick the ordering from your partner's WSDL/WS-SecurityPolicy and threat model**, never swapping it because a config flag seems faster.

### 5.3. Policy Is a Contract, Not a Suggestion

Typical WS-SecurityPolicy assertions:

~~~xml
<!-- Illustrative fragment; NOT a complete WS-Policy. -->
<sp:AsymmetricBinding
    xmlns:sp="http://docs.oasis-open.org/ws-sx/ws-securitypolicy/200702">
  <wsp:Policy xmlns:wsp="http://www.w3.org/ns/ws-policy">
    <sp:InitiatorToken>...</sp:InitiatorToken>
    <sp:RecipientToken>...</sp:RecipientToken>
    <sp:AlgorithmSuite>...</sp:AlgorithmSuite>
    <sp:Layout>...</sp:Layout>
    <sp:IncludeTimestamp/>
    <sp:SignBeforeEncrypting/>
    <sp:EncryptSignature/>
  </wsp:Policy>
</sp:AsymmetricBinding>
~~~

The `...` entries are placeholders; this fragment cannot be parsed/validated as a real policy. By design, a policy may use `sp:EncryptBeforeSigning` instead of `sp:SignBeforeEncrypting`, specify `SignedParts`/`EncryptedParts`, token inclusion, algorithm suites, and signature protection. Verify your partner's WS-Policy/SecurityPolicy namespace versions before applying.

## 6. In What Order Does the Receiver Decrypt and Verify?

**The creation order of signatures/encryption** and **the processing order to recover/verify a message** are distinct concepts. Cryptographic analysis:

| Sender policy | Message creation sequence | Logical receiver sequence | Key condition |
| --- | --- | --- | --- |
| `SignBeforeEncrypting` | Sign plaintext → encrypt signed parts | Decrypt relevant parts → verify plaintext signature | Pass plaintext to business logic **only after verification** |
| `EncryptBeforeSigning` | Encrypt plaintext → sign ciphertext | Verify signature over ciphertext → decrypt | Verify the exact ciphertext/node being decrypted |
| `Signature` only | Sign selected parts | Verify signature/trust/coverage | Confidentiality is not provided |
| `Encrypt` only | Encrypt selected parts | Decrypt with private key | No sender signature proof |
| `Timestamp Signature Encrypt` | Create Timestamp then sign/encrypt per profile | Check timestamp/replay, decrypt/verify per profile | Signature must cover Timestamp if contracted |

In Spring-WS/WSS4J, **never manually implement `decrypt()` then `verify()` inside `@Endpoint`**. WSS4J parses `wsse:Security`, XML Encryption references, signatures, and security actions; the server configures `validationActions` and Crypto/callbacks properly. The table shows *logical dependencies between protections*, not a claim that `validationActions` is always the **reversed** `securementActions` string.

### 6.1. Why Never Mechanically Reverse the Action String?

Suppose A configures:

~~~text
securementActions = "Timestamp Signature Encrypt"
~~~

A tempting mistake:

~~~text
Server validationActions = "Encrypt Signature Timestamp"
~~~

**Do not** treat reversing that string as a formula. Spring-WS checks sender action ordering against receiver `validationActions` based on the security results produced by WSS4J. Configuration ordering **must match your profile and WSS4J receiver behavior**; internally the engine may decrypt to verify a signature while comparing action results against policy rather than manual cryptographic steps. Therefore:

1. Agree on outbound protection order and signed/encrypted parts.
2. Configure `validationActions` to match the **expected sender action sequence** and WSS4J version behavior.
3. Test real signed/encrypted messages with both parties' certificates and algorithms.
4. Inspect WSS4J/signed-reference errors to fix order/policy rather than "fixing by disabling checks."
5. Also enforce **coverage**: having the `Signature` action is insufficient if the signature signed the wrong node.

In configuration examples below, both sides illustrate a `Timestamp Signature Encrypt` profile; **always test** against your WSS4J/provider and real partner WSDL/WS-SecurityPolicy.

### 6.2. Never Run Business Logic on Unverified Data

~~~mermaid
flowchart TD
    A["Inbound SOAP over TLS"] --> B["Hardened MIME / XML parser"]
    B --> C["WSS4J: process XML Encryption / Signature"]
    C --> D{"Keys, algorithms, signature, trust valid?"}
    D -- "No" --> E["Reject / safe SOAP security fault"]
    D -- "Yes" --> F{"Timestamp, replay, and signed coverage valid?"}
    F -- "No" --> E
    F -- "Yes" --> G["XSD validation + JAXB mapping"]
    G --> H{"Authorization/business rules pass?"}
    H -- "No" --> I["Business/authorization SOAP fault"]
    H -- "Yes" --> J["@Endpoint → application service"]
~~~

A SOAP Fault may arise **before endpoint mapping resolves a method**, or from the security interceptor prior to the application layer; never force every error through a single business exception resolver.

## 7. Spring-WS: `securementActions` and `validationActions`

### 7.1. `Wss4jSecurityInterceptor` Performs Two Roles

`org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor` configures two sets:

| Setting | Used when | Role |
| --- | --- | --- |
| `setSecurementActions(...)` | **Outgoing**: client request or server response | E.g. `"Timestamp Signature Encrypt"` |
| `setValidationActions(...)` | **Incoming**: server request or client response | Enforces security action chain |
| `setSecurementSignatureCrypto(...)` | Outbound signing | Crypto holding local sender's private signing key |
| `setSecurementSignatureUser(...)` | Outbound signing | Keystore alias of signer |
| `setSecurementPassword(...)` | Signing/key securement | Private key passphrase from secret manager |
| `setSecurementEncryptionCrypto(...)` | Outbound encrypt | Crypto holding **recipient public certificate** |
| `setSecurementEncryptionUser(...)` | Outbound encrypt | Public cert alias of recipient |
| `setValidationSignatureCrypto(...)` | Inbound verify | Peer signer trust/cert crypto |
| `setValidationDecryptionCrypto(...)` | Inbound decrypt | Local private decryption key |
| `setValidationCallbackHandler(...)` | Inbound decrypt | Supplies private key passphrase |
| `setSecurementSignatureParts(...)` | Outbound sign | Body, Timestamp, Header QNames per policy |
| `setSecurementEncryptionParts(...)` | Outbound encrypt | Content/Element QNames to protect |
| `setValidationReplayCache(...)` | Inbound validate | Nonce/timestamp/replay cache per WSS4J |

Both **client** and **server** have outgoing and incoming directions. **Never** set `securementActions` only on the server expecting client requests to be signed. Wiring beans into `WebServiceTemplate.setInterceptors(...)` on the client and into the endpoint interceptor chain on the server are **two separate steps**.

### 7.2. Validation Action `Encrypt` Means Decrypt

~~~text
Outgoing setSecurementActions("Signature Encrypt")
  Signature  → sign outgoing message
  Encrypt    → encrypt outgoing message

Incoming setValidationActions("Signature Encrypt")
  Signature  → verify peer's signature
  Encrypt    → decrypt incoming message
~~~

`Encrypt` in `validationActions` **does not cause the receiver to re-encrypt the incoming request**. It tells WSS4J to expect and decrypt an encrypted incoming message. Likewise, `Signature` in validation **verifies** rather than re-signing.

### 7.3. Action Names, Order, and Strict Checking

- Spring-WS accepts **space-separated action strings**, e.g., `"Timestamp Signature Encrypt"`.
- WSS4J verifies the required security actions appear in **policy order**; mismatched order may be rejected.
- Spring-WS **4.1.4** includes `setStrictActionChecking(boolean)` enforcing strict action checks by default; disabling it can allow extra actions, **never meaning signatures can be skipped**. Never disable it merely to hide misconfiguration.
- `setBspCompliant(boolean)` defaults to **true**; disabling it weakens WS-I Basic Security Profile compliance.
- `setAllowRSA15KeyTransportAlgorithm(boolean)` defaults to **false** in Spring-WS 4.1.x; never enable RSA PKCS#1 v1.5 just to avoid using RSA-OAEP.
- When changing algorithm suites, verify signing, digest, encryption, key transport, and trust together rather than editing only action strings.

### 7.4. Four Action Directions in Request–Response

~~~text
A → B request:
  A outgoing securementActions
  B incoming validationActions

B → A response:
  B outgoing securementActions
  A incoming validationActions
~~~

A SOAP Fault response from B may also require protection per **fault policy**. However, very early security errors (before identifying the peer or when unable to encrypt for the client's key) may return minimal rejections or transport errors; never promise every Fault is signed/encrypted identically to a normal response.

## 8. Spring-WS Client: Sign Requests and Encrypt for Server

An illustrative **Side A** configuration bean targeting Spring-WS 4.1.x APIs. `Crypto` is `org.apache.wss4j.common.crypto.Crypto`, obtained from `CryptoFactoryBean` or an appropriate key provider. `OrderKeySecrets` is a **hypothetical application interface** backed by a secret manager rather than hard-coded passwords.

~~~java
import javax.security.auth.callback.CallbackHandler;
import org.apache.wss4j.common.crypto.Crypto;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

@Configuration(proxyBeanMethods = false)
public class OrdersClientSecurityConfig {

    @Bean
    Wss4jSecurityInterceptor ordersClientWss4j(
            @Qualifier("clientSigningCrypto") Crypto ownSigning,
            @Qualifier("serverEncryptionCrypto") Crypto serverPublic,
            @Qualifier("serverSignatureTrustCrypto") Crypto serverTrust,
            @Qualifier("clientDecryptionCrypto") Crypto ownDecrypt,
            @Qualifier("clientKeyCallback") CallbackHandler decryptHandler,
            OrderKeySecrets secrets) {

        var security = new Wss4jSecurityInterceptor();

        // Protect request A -> B: timestamp, sign, encrypt.
        security.setSecurementActions("Timestamp Signature Encrypt");
        security.setSecurementSignatureUser("client-signing");
        security.setSecurementSignatureCrypto(ownSigning);
        security.setSecurementPassword(
            secrets.clientSigningKeyPassword());

        // B's public cert: A does not need B's private key.
        security.setSecurementEncryptionUser("server-encryption");
        security.setSecurementEncryptionCrypto(serverPublic);

        // Validate response B -> A.
        security.setValidationActions("Timestamp Signature Encrypt");
        security.setValidationDecryptionCrypto(ownDecrypt);
        security.setValidationSignatureCrypto(serverTrust);
        security.setValidationCallbackHandler(decryptHandler);

        // To sign Timestamp and WS-A Headers too,
        // declare explicit signed parts (Section 10).
        return security;
    }
}
~~~

**Limitations of this example:** by default WSS4J signs/encrypts the SOAP Body when no parts are specified; `Timestamp` appears in the message yet **is not automatically signed**. `OrderKeySecrets` must be implemented in your application; never commit passwords to source/logs. `clientSigningCrypto` holds A's private signing key; `serverEncryptionCrypto` holds B's public certificate; `serverSignatureTrustCrypto` verifies B's signature; `clientDecryptionCrypto` holds A's private decryption key; `clientKeyCallback` supplies the decryption key passphrase per policy.

This bean **is not automatically registered** on the template. Example:

~~~java
@Bean
WebServiceTemplate ordersClientTemplate(
        Jaxb2Marshaller marshaller,
        @Qualifier("ordersClientWss4j")
        Wss4jSecurityInterceptor security) {

    WebServiceTemplate template =
        new WebServiceTemplate(marshaller);
    template.setDefaultUri(
        "https://orders.partner.example.test/soap");
    template.setInterceptors(
        new ClientInterceptor[] { security });
    return template;
}
~~~

Add imports for `org.springframework.ws.client.core.WebServiceTemplate`, `org.springframework.ws.client.support.interceptor.ClientInterceptor`, and `org.springframework.oxm.jaxb.Jaxb2Marshaller`. Configure beans **before use**; never mutate `securementEncryptionUser` or keystores across concurrent calls. For multiple security profiles/tenants, separate templates/interceptors/senders or use a verified thread-safe per-invocation mechanism.

### 8.1. `CryptoFactoryBean` and Decryption Callbacks

Per Spring-WS APIs, `CryptoFactoryBean` builds `Crypto` from keystores. Illustrative XML fragment:

~~~xml
<!-- Spring XML fragment: EXTERNAL_SECRET is not a real password. -->
<bean id="clientSigningCrypto"
      class="org.springframework.ws.soap.security.wss4j2.support.CryptoFactoryBean">
  <property name="keyStoreLocation"
            value="file:/secure/keystores/client-signing.p12"/>
  <property name="keyStorePassword" value="EXTERNAL_SECRET"/>
  <property name="keyStoreType" value="PKCS12"/>
</bean>
~~~

Paths, aliases, types, and certificate trust constraints must be provisioned and verified; the fragment does not wire a secret manager or key rotation. `org.springframework.ws.soap.security.wss4j2.callback.KeyStoreCallbackHandler` exposes `setPrivateKeyPassword(...)` so WSS4J can unlock private decryption keys; substitute an HSM/vault handler as required by security policy.

### 8.2. Choosing Secure Algorithms per Profile

~~~java
security.setSecurementEncryptionKeyTransportAlgorithm(
    "http://www.w3.org/2001/04/xmlenc#rsa-oaep-mgf1p");
~~~

This URI specifies **RSA-OAEP key transport**, **not AES content encryption**. `setSecurementEncryptionSymAlgorithm(...)`, `setSecurementSignatureAlgorithm(...)`, and `setSecurementSignatureDigestAlgorithm(...)` are **separate settings** that must match your peer's algorithm suite. Prefer modern choices like SHA-256+, strong AES (AEAD like AES-GCM when supported by profile), RSA-OAEP, and strong key lengths. Never revert to SHA-1/3DES/RSA1.5 merely because an old test environment works easily with them.

### 8.3. Being Able to Decrypt Does Not Prove Who Sent the Message

A holds the private key to decrypt a response addressed to A, yet **that does not prove B sent the response**. A must verify B's signature, trust chain/identity, exact signed parts, and time window/replay per policy. Similarly, B decrypting A's request does not mean A is authorized to place an order.

## 9. Spring-WS Server: Decrypt Requests and Sign Responses

**Side B** must perform four tasks **with the right key roles**:

- Inbound request A → B: decrypt with **B's private decryption key** and verify signature with **A's trusted signer certificate**.
- Outbound response B → A: sign with **B's private signing key** and encrypt with **A's public encryption certificate**.

Server-side Spring bean:

~~~java
import javax.security.auth.callback.CallbackHandler;
import org.apache.wss4j.common.crypto.Crypto;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

@Configuration(proxyBeanMethods = false)
public class OrdersServerSecurityConfig {

    @Bean
    Wss4jSecurityInterceptor ordersServerWss4j(
            @Qualifier("clientSignatureTrustCrypto") Crypto clientTrust,
            @Qualifier("serverDecryptionCrypto") Crypto ownDecrypt,
            @Qualifier("serverKeyCallback") CallbackHandler decryptHandler,
            @Qualifier("serverSigningCrypto") Crypto ownSigning,
            @Qualifier("clientEncryptionCrypto") Crypto clientPublic,
            OrderKeySecrets secrets) {

        var security = new Wss4jSecurityInterceptor();

        security.setValidationActions("Timestamp Signature Encrypt");
        security.setValidationSignatureCrypto(clientTrust);
        security.setValidationDecryptionCrypto(ownDecrypt);
        security.setValidationCallbackHandler(decryptHandler);

        security.setSecurementActions("Timestamp Signature Encrypt");
        security.setSecurementSignatureUser("server-signing");
        security.setSecurementSignatureCrypto(ownSigning);
        security.setSecurementPassword(
            secrets.serverSigningKeyPassword());

        security.setSecurementEncryptionUser("client-encryption");
        security.setSecurementEncryptionCrypto(clientPublic);
        return security;
    }
}
~~~

This code only **declares the bean**; it does not register it in the endpoint interceptor chain. With `@EnableWs`/Spring config, attach the interceptor via `WsConfigurer.addInterceptors(List<EndpointInterceptor>)` or matching endpoint mappings. Verify execution ordering across XML validation, security, business authorization, and logging. Never let `@Endpoint` read unauthenticated plaintext.

### 9.1. Cross-Referencing the `Crypto` Beans

| Side A | Side B | Effect |
| --- | --- | --- |
| `clientSigningCrypto` | `clientSignatureTrustCrypto` | B verifies A's request signature |
| `serverEncryptionCrypto` | `serverDecryptionCrypto` | A encrypts for B; B decrypts |
| `serverSignatureTrustCrypto` | `serverSigningCrypto` | A verifies B's response signature |
| `clientDecryptionCrypto` | `clientEncryptionCrypto` | B encrypts for A; A decrypts |

Each bean name denotes a **logical role**, not eight separate keystore files. Signing and encryption keypairs may be identical or separate per policy, yet private keys stay solely with their respective owners while public certificates are exchanged over authenticated channels.

### 9.2. Requests and Responses Can Have Different Profiles

~~~text
Request A -> B:
  Signed + encrypted Body, signed Timestamp and WS-Addressing

Response B -> A:
  Signed Body + Timestamp, optionally encrypted if containing PII
~~~

This is merely an **example of asymmetric profiles**; never drop response encryption if WS-SecurityPolicy requires it. SOAP Faults may also require signing/encryption to protect fault-detail confidentiality. Failures occurring before peer identity or recipient certs are resolved may allow only minimal rejections or transport errors.

### 9.3. Registering Security in Two Different Places

- Client A: `Wss4jSecurityInterceptor` must be in `WebServiceTemplate.setInterceptors(...)`; secures outgoing requests and validates incoming responses.
- Server B: interceptor lives at Spring-WS's `EndpointInterceptor` layer; validates incoming requests and secures outgoing responses.
- If a single process both receives and calls SOAP (a gateway), isolate beans and aliases per security profile; never mutate `securementUsername`, private keys, or encryption recipients on a singleton bean across concurrent requests.
- Custom `CallbackHandler` and secret providers must also be thread-safe, holding zero mutable `currentTenant`/`currentPassword` fields.

## 10. Signed/Encrypted Scope: Body, Timestamp, and WS-Addressing

WSS4J can report **valid signature** on a valid `ds:Reference` that **is not the XML element the application consumes**. Therefore, design **signed/encrypted parts** together with action ordering.

### 10.1. Parts Configuration Syntax

`setSecurementSignatureParts(String)` and `setSecurementEncryptionParts(String)` take `;`-separated entries:

~~~text
{mode}{namespaceURI}LocalName
~~~

- For encryption, `{Content}` encrypts **inner content** and `{Element}` encrypts **the entire element**; Content is the default when omitted.
- For signatures, the leading `{}` is typically empty, followed by namespace URI and local name: `{}{namespaceURI}LocalName`.
- `namespaceURI` is the expanded URI, **not an XML prefix** like `soap:` or `wsu:`.
- Element names and namespaces are case-sensitive.
- SOAP 1.1 and 1.2 use different namespaces; select according to binding.

### 10.2. SOAP 1.1: Signing Body and Timestamp

~~~java
String SOAP11 = "http://schemas.xmlsoap.org/soap/envelope/";
String WSU =
    "http://docs.oasis-open.org/wss/2004/01/"
  + "oasis-200401-wss-wssecurity-utility-1.0.xsd";

security.setSecurementSignatureParts(
    "{}{" + SOAP11 + "}Body;"
  + "{}{" + WSU + "}Timestamp");

security.setSecurementEncryptionParts(
    "{Content}{" + SOAP11 + "}Body");
~~~

If policy requires **SignedTimestamp**, ensure `Timestamp` actually appears in signature references. Adding `"Timestamp"` to `securementActions` alone **does not mean the timestamp is signed**. The receiver must check not only timestamp presence, but also required coverage per policy.

### 10.3. SOAP 1.2 and Routing-Critical Headers

For SOAP 1.2:

~~~java
String SOAP12 = "http://www.w3.org/2003/05/soap-envelope";
~~~

When using **WS-Addressing 1.0**, you may need to sign `Action`, `To`, and `MessageID` in addition to Body/Timestamp:

~~~java
String WSA = "http://www.w3.org/2005/08/addressing";

security.setSecurementSignatureParts(
    "{}{" + SOAP12 + "}Body;"
  + "{}{" + WSU + "}Timestamp;"
  + "{}{" + WSA + "}Action;"
  + "{}{" + WSA + "}To;"
  + "{}{" + WSA + "}MessageID");
~~~

Depending on contract, also sign `ReplyTo`, `FaultTo`, `RelatesTo`, or authorization-critical headers. **Naming the right part on the sender** is insufficient: the receiver must validate references, uniqueness, and coverage, and the application must consume **those exact signed nodes**.

Note interceptor ordering: if WSS4J signs `wsa:To` and a callback/gateway later modifies `To`, signature verification fails. If security runs before WS-Addressing Headers exist, the Header is omitted from the signature. Verify with wire tests.

### 10.4. Content vs. Element Encryption Differ

| Mode | What gets replaced | What to watch out for |
| --- | --- | --- |
| `{Content}` | Content inside element | Parent/attributes remain visible |
| `{Element}` | Whole element | QName is hidden prior to decryption |
| Sign Body only | Data stays plaintext | Fails confidentiality |
| Encrypt Body only | Sender unauthenticated by signature | Fails signer identity requirement |

SOAP Body Content encryption preserves the `soap:Body` node and replaces child elements with `xenc:EncryptedData`. If encrypting the business root element or headers, verify your dispatch/decryption pipeline: components running **before decryption** cannot read `PayloadRoot` and may fail endpoint mapping.

### 10.5. Defending Against XML Signature Wrapping

A subtle flaw arises when an attacker places a **signed node** elsewhere while inserting an **unsigned payload** where the endpoint looks. The verifier validates the first node's signature while JAXB consumes the second.

~~~xml
<!-- Attack sketch; not a complete SOAP Envelope. -->
<soap:Header>
  <ord:SubmitOrderRequest wsu:Id="SignedPayload-1">
    <!-- Validly signed content -->
  </ord:SubmitOrderRequest>
</soap:Header>
<soap:Body>
  <ord:SubmitOrderRequest>
    <!-- Different content, NOT covered by signature -->
  </ord:SubmitOrderRequest>
</soap:Body>
~~~

Mandatory defenses:

1. Reject duplicate/ambiguous `wsu:Id` and unexpected Body/Header elements.
2. Resolve signature references with a namespace-aware hardened XML parser, never `local-name()`-only XPath.
3. Enforce Body/Header coverage per policy, not merely `Signature` action presence.
4. Guarantee the node read by JAXB/endpoint **is the exact verified node**.
5. Check signer trust and authorization on the exact operation/tenant.
6. Actively test SOAP messages containing a signed decoy + unsigned business payload.

### 10.6. Attachments/MTOM Are Not Automatically Signed in Every Profile

When a Body uses `xop:Include href="cid:..."` or SOAP with Attachments, XML Body signatures may not protect MIME bytes as expected. WSS4J supports signing/encrypting attachments via callbacks and SwA profiles (such as the `cid:Attachments` selector for all attachments in WSS4J); Spring-WS 4.1.x exposes `setAttachmentCallbackHandler(...)`. **Never** assume signing the Body alone protects binary files, Content-IDs, MIME headers, and attachment content.

Verify policies with tamper tests on binary MIME parts. When Java/.NET partners combine MTOM with WS-Security, test the exact WSS4J/provider versions, as serialization and reference transforms can differ.

## 11. Certificates, Trust, and Key Lifecycles

### 11.1. Certificates in WS-Security Headers Are Not Inherently Trusted

`wsse:BinarySecurityToken` can carry an X.509 certificate for public-key lookup. Yet **a certificate appearing in SOAP does not make it a trusted signer**. Receivers must verify:

- Certificate chain to a policy-approved CA/pinned certificate.
- `NotBefore`/`NotAfter`, key size/algorithm, and key usage/EKU.
- Signer identity/subject/issuer/serial/SKI maps to **the exact partner/tenant**.
- Revocation (CRL/OCSP) when required by policy.
- That the validly signing partner **is authorized** for this operation and `buyerId`.
- Rotation: bounded overlap accepting old/new certs during transitions.

A truststore with a shared CA can trust many certificates; you still need separate identity-to-role/resource authorization mapping. `validationSignatureCrypto` does not replace authorization policies.

### 11.2. mTLS and WS-Security X.509 Protect Different Scopes

| Criterion | TLS/mTLS | XML Signature / XML Encryption |
| --- | --- | --- |
| Scope | Channel between TLS endpoints | Selected SOAP XML parts |
| Identity | Server cert, optionally client cert | Signer/recipient cert per WS-Security |
| TLS-terminating proxy | Old channel ends at proxy | Message signature can cross intact and verify |
| Confidentiality | TLS channel | `EncryptedData` for sensitive parts |
| Business authorization | Not automatic | Not automatic |
| Business anti-replay | Not automatic | Timestamp/replay cache still differs from idempotency |

Even when TLS and WS-Security share **the same certificate**, chain, identity, and usage verification differ at each layer.

### 11.3. Private Keys and Secret Management

- Signing private keys remain strictly with the signer; decryption private keys remain strictly in authorized recipients/HSMs/KMS.
- Never commit `keyStorePassword`/`securementPassword` or private keys to repositories, YAML, logs, or SOAP Faults.
- Lock down ACLs on keystores, container volumes, service accounts, and HSM access.
- Use clear aliases such as `client-signing` and `server-decryption`; never reuse aliases arbitrarily.
- Keep callback handlers thread-safe with zero shared mutable `currentTenantPassword` fields.
- Perform rotation by deploying updated configs/profiles and draining old requests—never mutating singleton interceptors mid-flight.

### 11.4. Protection Algorithms

| Group | Suitable options | Notes |
| --- | --- | --- |
| XML Signature | RSA-SHA256 or modern peer-supported algorithm | Avoid SHA-1/MD5 unless covered by reviewed exception |
| Digest | SHA-256+ | Inspect actual `ds:DigestMethod` |
| XML Encryption content | AES per algorithm suite; AES-GCM where supported | CBC needs integrity/anti-oracle controls |
| Key transport | RSA-OAEP | Avoid RSA v1.5; `allowRSA15` defaults false |
| TLS | TLS 1.2+/1.3 per partner | Does not replace XML message protection |
| X.509 | Cert chain, revocation, key usage/identity | Valid certificate ≠ authorized |

`setSecurementEncryptionKeyTransportAlgorithm(...)` configures **session-key protection**, not content encryption. `setSecurementEncryptionSymAlgorithm(...)` configures data encryption. `setSecurementSignatureAlgorithm(...)` and `setSecurementSignatureDigestAlgorithm(...)` govern signing and digests; compare wire Algorithm URIs against policy rather than trusting setter names alone.

### 11.5. Rotation on Sender and Receiver

~~~mermaid
flowchart TD
    A["Partner publishes new cert"] --> B["Verify fingerprint/chain over trusted channel"]
    B --> C["Provision trusted signer + encryption public cert"]
    C --> D["Test old/new keys in staging"]
    D --> E["Switch profile and drain old sessions"]
    E --> F["Monitor signature/decrypt failures"]
    F --> G["Retire old cert on schedule"]
~~~

If B rotates its private encryption key while A still encrypts with the old public cert, B fails to decrypt requests. If B rotates its signing cert before A trusts it, A decrypts responses yet **signature verification fails**. Each failure produces distinct symptoms.

## 12. Timestamps, Replay Protection, and Trust Boundaries

### 12.1. Timestamps Must Be Verified and Signed When Required by Policy

`wsu:Timestamp` typically holds `Created`/`Expires`; Spring-WS/WSS4J support `setTimestampStrict(true)`, validation TTL, and future clock skew per API version. A validly signed yet expired message must still fail time checks. If Timestamp is unsigned, attackers can edit `Created`/`Expires`—so whenever contracts require signed Timestamps, protect **the exact `wsu:Timestamp` reference**.

Manage clock skew/NTP and acceptance windows tightly; never widen TTLs indefinitely just because a partner's clock drifts.

### 12.2. Replay Caches Are Not Business Idempotency

`Wss4jSecurityInterceptor.setValidationReplayCache(ReplayCache)` provides replay state for nonces/timestamps and supported one-time-use checks in Spring-WS 4.1.4. Yet:

- It does not persist `SubmitOrder` transaction results.
- It does not replace unique business `requestId` keys and durable idempotency stores.
- Across multiple server instances, replay caches need consistency, TTLs, and capacity sizing.
- A client can resend the same business intent with a fresh `MessageID`/Timestamp, which the idempotency layer must deduplicate.

~~~text
Security replay attack:
  Signature/Timestamp/Nonce/ReplayCache per threat model

Valid retry after network timeout:
  Business requestId + durable state + GetStatus
~~~

### 12.3. Never Let Endpoints Process Unverified Data

~~~mermaid
flowchart TD
    A["TLS + bounded safe parser"] --> B["WSS4J decrypt/verify/trust"]
    B --> C{"Signature, algorithms, signed coverage valid?"}
    C -- "No" --> D["Reject / safe fault"]
    C -- "Yes" --> E{"Timestamp and replay valid?"}
    E -- "No" --> D
    E -- "Yes" --> F["XSD/JAXB + authorization"]
    F --> G["Application service / DB"]
~~~

**Verify the actual ordering of Spring-WS endpoint mappings/interceptors.** If `PayloadRoot` mapping relies on reading the plaintext Body while the Body is still ciphertext before decryption, endpoint lookup fails; design compatible mappings (SOAPAction/WS-Addressing) or run security early in the stack rather than disabling validation to work around mapping errors.

## 13. SOAP Faults and Failures in the Security Pipeline

### 13.1. Failure Modes by Layer

| Case | Failure layer | Observable behavior |
| --- | --- | --- |
| Wrong TLS cert/hostname | Transport handshake | Connection failure, **no SOAP Fault** |
| Recipient lacks private decryption key | WSS4J + keystore | Decryption error, security fault, or transport failure |
| `EncryptedKey` alias/cert mismatch | XML Encryption | Unable to unwrap session key |
| Tampered ciphertext/auth tag | XML Encryption | Integrity/decryption failure |
| Untrusted signer certificate | XML Signature/trust | Validation exception/Fault |
| Signature bytes/namespace/C14N mismatch | XML Signature | Digest/signature mismatch |
| Outbound action order violates policy | WS-Security actions | Security rejection |
| Valid signature omitting actual Body | Signed-part coverage | **Must reject**; zero business execution |
| Expired timestamp or replay | WSS4J replay/time checks | Security rejection |
| Tampered `wsa:To` or `ReplyTo` | Header integrity/routing | Reject when protected by policy |
| XSD failure after decryption | Payload validation | SOAP Client/Sender Fault |
| Schema-valid yet unauthorized | Authorization | Business/security Fault per contract |
| Backend commits yet response lost | Transport post-app | Timeout, indeterminate status |
| Asymmetric cert rotation drift | Crypto/keystore | Verify/decrypt failures |

### 13.2. Error Details Must Never Become a Cryptographic Oracle

A message like:

~~~text
Keystore /etc/private/server-key.p12: wrong key password
RSA decrypt of key transport failed near WSS4J ...
~~~

must **never** be sent verbatim to partners. Public Faults can return "Request does not meet security policy" with a benign correlation ID, while internal logs record standardized error categories (`DECRYPT_FAILURE`, `SIGNATURE_TRUST_FAILURE`) under access controls and redaction.

Never put private paths, SQL, sensitive key aliases, tokens, stack traces, full plaintext SOAP, or secret-bearing elements into public reasons/details. While WS-Security defines fault codes like `FailedCheck`/`InvalidSecurityToken`, evaluate public granularity against your threat model: distinguishing "wrong padding" from "wrong certificate" too specifically can assist oracle/brute-force attacks.

### 13.3. Not Every Fault Runs Through Application Resolvers

A SOAP message can fail **before endpoint mapping or JAXB unmarshalling**. Thus `SoapFaultMappingExceptionResolver` and `@SoapFault` on business exceptions **do not** handle every TLS, parser, XML Encryption, or WSS4J error.

When returning Faults, follow **fault protection policies**: sign/encrypt if required, or minimize details when peer identity/recipient certs are unverified. Never assume a security failure produces a SOAP Fault signed identically to a normal response; on TLS/HTTP errors, clients see only transport exceptions.

### 13.4. Post-Commit Failures Do Not Imply Rollback

A request can pass WS-Security, invoke the service, and commit to the DB, then fail during response signing/encryption or transport delivery so the client sees a `Receiver/Server` Fault or timeout. For side-effecting commands, clients must reuse **the same business idempotency key**, query status via WSDL, or run agreed recovery—never minting a new key and re-executing blindly.

## 14. SOAP 1.1/1.2, WS-Addressing, and Attachment Compatibility

### 14.1. SOAP Version Changes the Body QName

| Element | SOAP 1.1 | SOAP 1.2 |
| --- | --- | --- |
| Envelope namespace | `http://schemas.xmlsoap.org/soap/envelope/` | `http://www.w3.org/2003/05/soap-envelope` |
| Client/server fault codes | `Client`/`Server` | `Sender`/`Receiver` |
| Body QName to sign | SOAP 1.1 Body | SOAP 1.2 Body |
| HTTP binding action | `SOAPAction` header | Content-Type `action` parameter per binding |
| WS-Security header | OASIS WSSE namespace/profile | Same, with SOAP 1.2 role/mustUnderstand semantics |

Never use `setSecurementSignatureParts("{}{SOAP11_NS}Body")` for SOAP 1.2 expecting the signer to find the element. Verify expanded QNames, transforms/canonicalization, `wsu:Id`, and wire signature references rather than serializer-chosen prefixes.

### 14.2. WS-Addressing Headers Affect Permissions and Routing

For `wsa:Action`, `wsa:To`, `wsa:MessageID`, `wsa:ReplyTo`, `wsa:FaultTo`, and `wsa:RelatesTo`, altering an unsigned header can hijack operations, targets, or response/Fault destinations. Specify **signed headers** per policy and ensure gateways never rewrite them post-signing without trust/reauthorization.

WS-Security Timestamp, WS-Addressing MessageID, and business `requestId` serve different goals:

| Field | Goal |
| --- | --- |
| `wsu:Timestamp` | Bounds message lifetime per security profile |
| `wsa:MessageID` | Message identification / correlation |
| `wsa:RelatesTo` | Links replies/Faults to requests |
| Body `requestId` | Idempotency for identical business intent when server enforces |

Never use `MessageID` as a password or proof of caller authentication.

### 14.3. MTOM/XOP and SwA: Body Signatures Alone Are Insufficient

When SOAP carries `xop:Include`/`cid:...` and binary MIME attachments, signing the XML Body **may omit attachment bytes**. WSS4J supports attachment signing/encryption via `AttachmentCallbackHandler` and selectors/profiles, and Spring-WS 4.1.x provides `setAttachmentCallbackHandler(...)`.

Test:

- Flipping one byte inside the MIME attachment while keeping the XML Body intact.
- Altering `Content-ID`, duplicate MIME parts, and header metadata per profile.
- Confirming the verified byte stream matches the stream scanned/persisted by the app.
- Memory/temp-file behavior for XML Signature/Encryption + MTOM with multiple attachments.
- Java/.NET interoperability, especially signed/encrypted attachment transforms and SOAP 1.1/1.2.

### 14.4. WS-SecurityPolicy Is the Cross-Platform Contract Source

The contract between A and B should define clearly:

1. `SignBeforeEncrypting` vs. `EncryptBeforeSigning`.
2. Which Body/Headers/attachments belong to `SignedParts`/`EncryptedParts`.
3. XML Signature, Digest, AES, and RSA key-transport algorithms.
4. Token/certificate profile and KeyIdentifier/IssuerSerial/DirectReference.
5. Timestamp TTL, signed Timestamp requirement, and replay cache.
6. Signature protection: whether the signature itself is encrypted.
7. SOAP version, WS-Addressing, and binding/fault protection.
8. Mutual trust, cert rotation, and identity-to-tenant mapping.
9. Public SOAP Fault detail bounds on validation/decrypt failures.
10. Test vectors: XML produced by A and verified by B, and vice versa.

Compiling `@Endpoint` or `WebServiceTemplate` **does not prove** WS-SecurityPolicy is enforced; configure and test Spring-WS interceptors separately, and ensure the partner's WSDL/WS-Policy matches.

## 15. Testing Encryption, Decryption, and Action Ordering

### 15.1. Bidirectional Test Matrix

| Case | A → B request | B → A response | Expected |
| --- | --- | --- | --- |
| Compliant `SignBeforeEncrypting` | B decrypts, verifies A | A decrypts, verifies B | Passes and Body matches schema |
| Compliant `EncryptBeforeSigning` | B verifies ciphertext/decrypts | A verifies ciphertext/decrypts | Passes when both sides support |
| A sends `SignBeforeEncrypting`, B requires `EncryptBeforeSigning` | Order mismatch | Does not reach business logic | Rejects without silent downgrade |
| Signed only when policy requires encryption | Plaintext Body | — | Rejects despite valid signature |
| Encrypted only when policy requires signature | Ciphertext Body | — | Rejects for missing identity/integrity |
| Signature covers only minor Header | B sees unsigned Body | — | Rejects per coverage |
| B decrypts yet signer A is untrusted | Decryption passes, signature trust fails | — | Use case never runs |
| A signs with wrong private key | Signature verification fails | — | Safe security fault |
| A encrypts with B's old cert | B cannot unwrap `EncryptedKey` | — | Reject/decrypt error |
| B signs response with new cert A does not trust yet | Request passes | A signature trust fails | Client rejects response |
| B encrypts response for wrong recipient | Request passes | A decrypt fails | Client reports security error |
| Body altered after signing | Digest mismatch | — | Rejects |
| XML Signature Wrapping | Signed decoy + unsigned Body | — | Rejects; endpoint never reads unsigned Body |
| WS-Addressing `To` altered after signing | Signed Header mismatch | — | Rejects |
| Expired Timestamp | Time/replay failure | — | Endpoint never runs |
| Replayed nonce/message in replay window | Cache detects when enabled | — | Rejects per policy |
| Duplicate `wsu:Id` | Reference ambiguity | — | Rejects |
| SOAP 1.2 using SOAP 1.1 Body QName in signing config | Signature omits Body | — | Rejects / fails to build valid message |
| Schema-invalid payload with valid crypto | Signature/decrypt passes, XSD fails | — | Client/Sender Fault |
| Attachment bytes altered | WSS4J attachment signature fails when protected | — | Document not saved |
| TLS handshake fails | No SOAP exchange created | — | Transport error, not SOAP Fault |
| Server commits then response encryption fails | Request passes | No valid response | Client queries status / idempotent retry |
| Multi-tenant concurrent calls | Keys/profiles isolated | Right tenant response | Zero credential leakage |
| Rotation overlap window | Old/new accepted per policy | Mutual trust intact | Zero compatibility loss |

Confirm every outcome using **wire XML and runtime behavior**, not merely seeing a Java method throw an exception. For action ordering, test both Signature→Encryption and Encryption→Signature XML inputs to prove the receiver **never silently accepts** the wrong profile.

### 15.2. Practical Test Implementation Steps

1. **Key fixtures:** generate dedicated test cert/key pairs for A and B with separate trust chains and aliases; never use production private keys.
2. **Client outgoing:** generate real SOAP requests via `WebServiceTemplate` + `Wss4jSecurityInterceptor`; capture post-security, pre-transport messages in a controlled harness.
3. **Wire assertions:** verify `wsse:Security`, `ds:Signature`, `xenc:EncryptedData`, `xenc:EncryptedKey`, `Timestamp`, and Algorithm URIs against policy.
4. **Server inbound:** send to a Spring-WS dispatcher/server with a live security interceptor; assert crypto verification runs before business use cases.
5. **Server outbound:** receive `SubmitOrderResponse`/fault per profile and let client A decrypt/verify.
6. **Tampering:** mutate Body/ciphertext, headers, signature references, Timestamps, and attachments; every mutation must fail at the right layer.
7. **Negative trust:** swap signer certs, recipient certs, expired certs, key passwords, and rotation states.
8. **Fault protection:** assert public faults leak no keystore paths/tokens/plaintext; test transport failures separately.
9. **Interoperability:** run shared vectors on Java Spring-WS/WSS4J and at least one alternate stack like .NET/WCF when integrating externally.
10. **Load:** run concurrent calls and large/MTOM messages, monitoring heap, latency, thread pools, replay caches, and file descriptors.

### 15.3. Spring-WS Test APIs

`MockWebServiceClient` supports server endpoint tests; `MockWebServiceServer` supports client `WebServiceTemplate` tests. They are helpful for standard request/response/Fault flows, **yet** a unit test mocking `Wss4jSecurityInterceptor.validateMessage` or bypassing `Crypto` **does not prove** XML Signature/Encryption works.

For security, run **integration tests using a real message factory, WSS4J, and real Crypto**, paired with namespace/QName-aware wire assertions. Test flow diagram:

~~~text
Test client A Wss4jSecurityInterceptor
        |
        | actual signed + encrypted SOAP request
        v
HTTP test server B / Spring-WS
  ├── reject before useCase if trust/coverage invalid
  ├── decrypt + signature verify + replay checks
  ├── business response builder
  └── sign + encrypt response
        |
        v
Test client A decrypt/verify
  └── JAXB response or expected SOAP Fault
~~~

If tests skip real HTTP, verify the message factory/serializer and security interceptors still run. Mock transports omit portions of HTTP/TLS behavior; add dedicated TLS/mTLS tests whenever required.

### 15.4. Assert by QName and Certificate, Never by Prefix

A `ds:Reference` using `URI="#id-123"` must resolve to the exact node `wsu:Id=id-123`. When validators or assertions inspect XML:

- Use a hardened, namespace-aware XML parser rejecting duplicate IDs.
- Compare **namespace URI + local name**, never raw `<wsse:Security>` text since prefixes vary.
- Verify exact `ds:Reference` entries for Body and mandatory Headers, not merely reference counts.
- Verify Algorithm URIs match approved algorithms/cipher suites.
- Verify signer fingerprint/trust/identity per partner, not only mathematical signature validity.
- Verify decrypted plaintext produces the expected JAXB/XSD object with no unsigned node processed by business code.
- Keep private keys/bytes and full SOAP Headers/Bodies out of test logs and reports.

### 15.5. Testing Response Encryption Failure After Business Commit

This failure is rarely seen in "happy path" tests:

~~~mermaid
flowchart TD
    A["Request decrypted/verified"] --> B["SubmitOrder commits DB"]
    B --> C["Response marshalled"]
    C --> D{"Response sign / encrypt succeeds?"}
    D -- "No" --> E["Client sees Fault/timeout"]
    D -- "Yes" --> F["Transport sends response"]
    F --> G{"Client receives?"}
    G -- "No" --> E
    G -- "Yes" --> H["Client handles success"]
    E --> I["Reuse business requestId / GetOrderStatus"]
~~~

Even if the client never sees the result, the transaction may have committed. Use the business idempotency key and status queries instead of retrying with a fresh key. The security stack must never return a fake success when signing/encrypting fails.

## 16. Anti-Patterns to Avoid

| Mistake | Risk | Right design |
| --- | --- | --- |
| "Encryption gives authentication" | Anyone can encrypt with B's public cert | Require signatures/trust per policy |
| "Signatures give confidentiality" | Plaintext exposed on wire/relays | Encrypt selected parts |
| Blindly reversing `validationActions` | Policy/action mismatch | Align with WSS4J observed actions + wire tests |
| Assuming `Timestamp` action signs itself | Header can be tampered | Explicitly include Timestamp in signed parts |
| Signing minor Header, omitting Body | Endpoint reads unprotected data | Enforce signed Body coverage |
| Signing Body yet leaving critical `ReplyTo/FaultTo` unsigned | Callback hijack | Sign Headers per threat model |
| Trusting certs in `BinarySecurityToken` | Attacker attaches self-signed cert | Enforce chain trust + identity mapping |
| Encrypting request with client's own public cert | Server B cannot decrypt | Encrypt for recipient B |
| Encrypting response with server B's public cert | Client A cannot decrypt | Encrypt for recipient A |
| Using `setSecurementEncryptionUser` for private signing alias | Wrong key role | Separate signing and encryption identities |
| Disabling `strictActionChecking` to accept missing signatures | Security downgrade | Fix partner profile/ordering properly |
| Enabling RSA 1.5 transport for easy interop | Legacy crypto vulnerability | Use RSA-OAEP when peer supports |
| Using SHA-1 hashes/digests without exception review | Weak algorithm | Enforce SHA-256+ per policy |
| Assuming SOAP Faults are always protected like normal responses | Can leak security diagnostics | Enforce fault protection + safe fallbacks |
| Using `local-name()` in XML parsers to select payloads | XML Signature Wrapping | Use QNames + exact verified nodes |
| Mutating shared secret/cert profiles on singletons across calls | Cross-tenant leakage | Isolate profiles/beans/senders |
| Checking signature validity without authorization | Unauthorized valid signer executes | Enforce identity-to-resource policies |
| Signing XML Body assuming binary attachments are signed | MIME parts left unprotected | Enforce attachment signing/profile tests |
| Logging full SOAP containing UsernameTokens/private metadata | Secret/PII exposure | Redact + enforce access controls |
| Hand-crafting `ds:Signature` via string concatenation | Broken canonicalization/references | Use WSS4J/Santuario |
| Retrying SOAP command with new `requestId` after timeout | Duplicate side effects | Idempotent retries / status queries |
| Testing only identical Java versions | Misses C14N/interop bugs | Test Java/.NET vectors |

## 17. Review Checklist and Exercises

~~~mermaid
flowchart TD
    A["Define SOAP binding + WSDL/XSD"] --> B["Agree WS-SecurityPolicy between A/B"]
    B --> C["Choose protection order and protected parts"]
    C --> D["Provision signing/decryption keys and peer certs"]
    D --> E["Configure client securement + response validation"]
    E --> F["Configure server request validation + response securement"]
    F --> G["Enforce signed coverage + identity + replay"]
    G --> H["Tamper tests and Java/.NET interoperability"]
    H --> I["Fault policy, rotation, monitoring, and idempotency"]
~~~

### Production Checklist

1. **WSDL/SOAP:** contract-first Request/Response/Fault, SOAP 1.1/1.2, and namespaces accurate?
2. **Protection order:** `SignBeforeEncrypting` vs. `EncryptBeforeSigning` confirmed by policy and wire tests on both sides?
3. **Request keys:** A private signing, B public encryption, B private decryption, A signer trusted at B?
4. **Response keys:** B private signing, A public encryption, A private decryption, B signer trusted at A?
5. **Securement/validation:** actions configured on right client/server sides in WSS4J-accepted order?
6. **Protected parts:** Body, Timestamp, WS-A routing headers, and attachments signed/encrypted in exact scope?
7. **XML safety:** parser blocks XXE, duplicate IDs, wrapping, namespace confusion, and resource abuse?
8. **Algorithms:** signature, digest, AES, RSA-OAEP/recipient keys meet suite with zero downgrades?
9. **Trust:** chains, validity, identity mapping, revocation/rotation, and authorization checked?
10. **Replay:** Timestamp signed, TTL/skew bounded, nonce/timestamp cache separate from business idempotency?
11. **Faults:** TLS/security/validation/business errors separated without leaking sensitive diagnostics?
12. **Responses:** server signs/encrypts successes/faults per policy; client verifies/decrypts all responses?
13. **Interoperability:** Java/.NET tested across protection orders, SOAP versions, signed parts, and MTOM?
14. **Operations:** secret management, certificate rotation, metrics, and post-commit failure retries designed?

### Self-Check Exercises

**Exercise 1.** A signs and encrypts a request for B. Fill in the exact private/public keys of A and B for signing, encrypting, decrypting, and verifying.

**Exercise 2.** B decrypts a request successfully yet signature verification fails. Should `SubmitOrder` execute because the Body still passes XSD? Why or why not?

**Exercise 3.** Diagram `SignBeforeEncrypting` and `EncryptBeforeSigning`. In each sequence, does the signature sign plaintext or ciphertext?

**Exercise 4.** Why can you not simply set `validationActions` to the reverse of `securementActions`? What must you test?

**Exercise 5.** A `wsu:Timestamp` is present yet absent from `ds:Reference`. If the contract requires a signed Timestamp, does the request satisfy policy?

**Exercise 6.** A message signs `soap:Body` without signing `wsa:FaultTo`, and the server sends out-of-band Faults. What is the risk, and how do you mitigate it?

**Exercise 7.** What distinct purposes do the two certificate/aliases `securementEncryptionUser` and `securementSignatureUser` serve?

**Exercise 8.** B rotates its encryption certificate before A updates; does failure happen during key decryption or signature verification? What if B rotates its signing certificate?

**Exercise 9.** Why does a cert embedded inside `wsse:BinarySecurityToken` not prove the sender is trusted or authorized?

**Exercise 10.** An attacker puts a signed decoy Body in the Header alongside an unsigned business Body. Which checks stop XML Signature Wrapping?

**Exercise 11.** Across SOAP 1.1 and 1.2, how does `signatureParts` configuration for the Body differ?

**Exercise 12.** A SOAP Body contains `xop:Include` pointing to a MIME part. Why might signing the Body fail to protect all attachment bytes?

**Exercise 13.** After an order commits, the server fails encrypting the response and the client times out. Is it safe for the client to retry with a new key?

**Exercise 14.** What distinct problems do a WS-Security Timestamp replay cache and an application `requestId` solve?

**Exercise 15.** Design a minimal bidirectional request/response test suite covering 1-byte ciphertext tampering, swapped certs, stripped Signature, and mismatched protection order.

## References

- [Spring Web Services Reference 4.1.4 — Securing Your Web Services](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/) — `Wss4jSecurityInterceptor`, encryption/decryption, signatures, certificates, timestamps.
- [Spring-WS 4.1.4 API — Wss4jSecurityInterceptor](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/soap/security/wss4j2/Wss4jSecurityInterceptor.html) — `securementActions`, `validationActions`, crypto/parts, replay caches, strict action checking.
- [Spring-WS 4.1.4 API — CryptoFactoryBean](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/soap/security/wss4j2/support/CryptoFactoryBean.html) — keystores/truststores for `Crypto`.
- [Apache WSS4J — User Guide](https://ws.apache.org/wss4j/user_guide.html) — action-based security, attachment signing/encryption, and profiles.
- [Apache WSS4J — Configuration](https://ws.apache.org/wss4j/config.html) — action names, algorithms, and configuration constants.
- [OASIS — WS-SecurityPolicy 1.3](https://docs.oasis-open.org/ws-sx/ws-securitypolicy/v1.3/ws-securitypolicy.pdf) — `SignBeforeEncrypting`, `EncryptBeforeSigning`, `EncryptSignature`, and signed/encrypted parts.
- [W3C — XML Signature Syntax and Processing 1.1](https://www.w3.org/TR/xmldsig-core1/) — `SignedInfo`, `Reference`, `DigestMethod`, and canonicalization.
- [W3C — XML Encryption Syntax and Processing 1.1](https://www.w3.org/TR/xmlenc-core1/) — `EncryptedData`, `EncryptedKey`, and XML encryption methods.

**Takeaway:** **Signatures prove integrity/origin of referenced parts, while encryption hides content for the chosen recipient; neither replaces authorization, replay protection, or business idempotency.** In Spring-WS, align protection order between A and B, configure the right keys/`Crypto` for both request **and** response, align `validationActions` with WSS4J policy, verify **the exact Body and Headers/attachments signed**, emit safe SOAP Faults, and test tampering of content, certificates, and algorithms on both sides.
