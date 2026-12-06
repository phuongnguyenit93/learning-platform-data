# CryptoFactoryBean and Crypto Configuration for WSS4J

## 1. The Problem: SOAP Needs Message-Level Signing, Verification, and Sometimes Encryption

Suppose a Spring Boot application integrates with a partner's payment system via **Spring Web Services (Spring-WS)**. The XSD/WSDL defines `SubmitPaymentRequest`, `SubmitPaymentResponse`, and SOAP Faults. JAXB marshals Java DTOs to XML, `WebServiceTemplate` sends requests over HTTPS, and `@Endpoint` handles incoming messages on the server.

The partner requires adding **WS-Security**:

- The client must attach a timestamp and **sign the SOAP Body** with the private key belonging to the client certificate.
- The server must **verify the signature** against a client certificate within its configured trust boundary.
- The server's response is also signed so the client can verify it before consuming the data.
- A sensitive operation additionally requires **XML Encryption** of the payment payload using the recipient's public certificate.
- Keys and certificates must rotate on expiration or revocation without taking down the entire integration.

In this architecture, **Apache WSS4J**'s `org.apache.wss4j.common.crypto.Crypto` abstraction gives WSS4J access to cryptographic material: keys, certificates, certificate chains, and implementation-specific trust operations. **Spring-WS's `CryptoFactoryBean`** creates and configures a WSS4J `Crypto` as a **Spring bean**, typically backed by a Java keystore.

This lesson belongs to the **Certificates and Keys** chapter of the **SPRING_WEB_SERVICES** module, focusing on **"CryptoFactoryBean and Crypto Configuration for WSS4J"**. The module follows a **contract-first SOAP** approach covering XSD/WSDL, JAXB, endpoints/clients, SOAP Faults, interceptors, XML security, WS-Security, certificates, and interoperability testing for reliable enterprise integrations.

After this lesson, you will be able to:

1. Distinguish private keys, public keys, certificate chains, trust anchors, keystores, and truststores.
2. Explain the roles of `Crypto`, `CryptoFactoryBean`, `Wss4jSecurityInterceptor`, and passwords/aliases.
3. Configure **outbound signatures** and **inbound signature validation** with proper trust boundaries.
4. Distinguish `Crypto` instances for **signing**, **verification**, **encryption**, and **decryption**.
5. Understand the relationship between WS-Security and TLS/mTLS without conflating the two layers.
6. Design secret management, certificate rotation, fail-closed error handling, and real certificate tests.

**Example scope:** the aliases, keystore names, and URIs below are test data only. Never use production private keys, real passwords, or partner certificates in documentation.

## 2. Responsibility Diagram for WSS4J Crypto

```mermaid
flowchart LR
    A["Spring-WS WebServiceTemplate / Endpoint"] --> B["Wss4jSecurityInterceptor"]
    B --> C["Apache WSS4J engine"]
    C --> D["org.apache.wss4j.common.crypto.Crypto"]
    E["Spring CryptoFactoryBean"] --> D
    F["JKS / PKCS12 / provider"] --> E
    D --> G["Private key / X.509 cert chain / trust material"]
    B --> H["wsse:Security Header"]
    H --> I["ds:Signature / xenc:EncryptedData / wsu:Timestamp"]
```

**Key Boundaries:**

| Component | Responsibility | Not Responsible For |
|---|---|---|
| `Wss4jSecurityInterceptor` | Invokes WSS4J to secure outbound and validate inbound messages | Does not make domain authorization decisions |
| `Crypto` (WSS4J) | Accesses keys/certs and provider-specific trust verification | Not an HTTP sender or JAXB marshaller |
| `CryptoFactoryBean` (Spring-WS) | Builds a `Crypto` bean from provided configuration | Does not rotate certificates or query a secret manager on its own |
| JDK `KeyStore` | Container for private keys, certificate chains, and trusted certificate entries | Does not know which certificate belongs to which business partner |
| `WSPasswordCallback` or password config | Supplies secrets to unlock private keys/`UsernameToken` when requested | Does not replace credential vaults or rotation policies |
| `Trust material` | Defines trusted certificates/CAs for verifying peers/signatures | Does not enforce authorization on payment accounts |
| `SaajSoapMessageFactory` | Creates/parses SOAP Envelopes and Headers | Does not verify signatures |
| `Jaxb2Marshaller` | Java DTO ↔ XML Body payload | Does not sign messages by default |
| `WebServiceMessageSender` | HTTP(S) transport, timeouts, and TLS depending on implementation | Does not create XML Signatures |

### 2.1. Two Processing Directions in a Client

```mermaid
sequenceDiagram
    participant A as Application
    participant T as WebServiceTemplate
    participant W as Wss4jSecurityInterceptor
    participant K as Crypto / KeyStore
    participant P as Partner SOAP server
    A->>T: SubmitPaymentRequest JAXB
    T->>T: Marshal XML + SOAP message
    T->>W: Outbound securement
    W->>K: Retrieve client private key + certificate
    K-->>W: Key material per alias/policy
    W->>W: Timestamp + XML Signature
    T->>P: HTTPS + signed SOAP
    P-->>T: HTTPS + signed SOAP response
    T->>W: Inbound validation
    W->>K: Verify cert chain / trust anchor
    W-->>T: Proceed only if signature/policy valid
    T-->>A: Unmarshalled response / safe to process
```

This is a **logical diagram**, not a guarantee of exact method call order across all Spring-WS versions. Callback order, security interceptors, XML transforms, and JAXB behavior depend on the specific pipeline; **testing actual messages** is mandatory.

## 3. Cryptographic Foundations: Private Keys, Public Keys, and X.509 Certificates

### 3.1. A Private Key Differs from a Certificate

An asymmetric key pair consists of:

- **Private key:** kept secret, used to generate signatures or decrypt data encrypted for the corresponding public key.
- **Public key:** distributed to recipients to verify signatures or encrypt data for the private key holder.
- **X.509 certificate:** binds a public key to an identity along with attributes such as subject, issuer, serial, validity period, extensions, and the issuer's signature.

An X.509 certificate **does not contain a private key**. Holding a partner's certificate to verify signatures **does not grant** the ability to sign on the partner's behalf.

### 3.2. Certificate Chains and Trust Anchors

```mermaid
flowchart TD
    A["Root CA certificate: trust anchor"] --> B["Intermediate CA certificate"]
    B --> C["Partner leaf X.509 certificate"]
    C --> D["Public key used to verify signature"]
```

An organization may pin a specific **leaf certificate** or trust a **CA chain** per policy. This choice strongly affects rotation:

- Pinning the leaf limits trust to that exact certificate, yet requires updates whenever the leaf rotates.
- Trusting a CA is more flexible, yet requires constraining subject/SAN, issuer, key usage, certificate policy, and partner identity as needed.
- In WS-Security, **a certificate valid under a CA chain is not enough** to prove the signer is authorized for an operation or belongs to the right tenant.

### 3.3. X.509 Attributes to Inspect

| Attribute | Meaning During Review |
|---|---|
| `Subject` / `SAN` | Asserted identity; applied per system policy |
| `Issuer` | CA or entity that issued the certificate |
| `Serial number` | Certificate identifier within the issuer's scope |
| `NotBefore / NotAfter` | Certificate validity window |
| `KeyUsage` | Public key purpose such as `digitalSignature`/`keyEncipherment` |
| `ExtendedKeyUsage` | Additional purposes when required by profile/policy |
| `BasicConstraints` | Leaf vs CA; ability to sign child certificates |
| `Signature algorithm` | Algorithm used to sign the certificate |
| `Authority/Subject Key Identifier` | Key and chain linkage metadata |
| `Revocation information` | CRL/OCSP endpoints or applicable policy |

Do not infer business identity solely from a `CN` string; your authentication policy must specify certificate binding and how certificate renewal is handled.

## 4. KeyStore and Truststore: Different Functions, Potentially the Same Format

**Java `KeyStore`** is an API/container storing multiple entry types. **Keystore** and **truststore** usually describe roles:

| Store | Typical Entry | Typical Role |
|---|---|---|
| Client signing keystore | `PrivateKeyEntry`: private key + certificate chain | Outbound SOAP request signing |
| Partner verification store | `trustedCertEntry` or provider trust material | Verifying partner SOAP signatures |
| Partner encryption cert store | Partner's certificate/public key | Outbound SOAP encryption for partner |
| Server decryption keystore | Server's private key + certificate chain | Decrypting messages sent to server |
| TLS truststore | HTTPS server root/intermediate CA/cert | Verifying peer during TLS handshake |
| TLS identity keystore | Private key + client TLS certificate | mTLS client authentication |

There is no requirement that a keystore and truststore must be **two distinct file formats**, yet physical/logical separation reduces permission scope and keeps private keys away from places needing only public certificates.

### 4.1. JKS and PKCS#12

- **JKS:** traditional Java KeyStore format.
- **PKCS#12** (`.p12`, `.pfx`): widely supported standard container capable of holding private keys and cert chains.
- **PKCS#11/HSM:** key material lives inside hardware or a crypto provider; the application uses the abstraction **without exporting private keys** to disk.

Java's `KeyStore.getDefaultType()` can vary across JDKs or configurations; for critical applications, verify the actual **provider + store type** instead of guessing from `.jks` or `.p12` extensions.

### 4.2. An Alias Is an Entry Name, Not a Certificate Identity

For example, a signing keystore contains:

```text
Alias: outbound-client-v1
Entry type: PrivateKeyEntry
Certificate chain length: 2
```

WSS4J needs to know **which private key entry to sign with**. In typical configurations, the alias is chosen via `securementUsername` or related key-resolver properties. An alias is **not** automatically a subject, hostname, SAN, or trusted business ID.

A truststore contains:

```text
Alias: partner-2026-verification
Entry type: trustedCertEntry
```

That alias is simply an administrative name for the certificate entry. If the partner rotates its certificate, the alias may stay or change; what governs trust is the **certificate, trust policy, and authorized signer mapping**.

## 5. What Does WSS4J `Crypto` Do?

The modern WSS4J interface lives at:

```java
import org.apache.wss4j.common.crypto.Crypto;
```

This is the abstraction WSS4J uses to interact with keys, certificates, and trust. A common implementation is Apache WSS4J's **Merlin**:

```text
org.apache.wss4j.common.crypto.Merlin
```

`Crypto` enables WSS4J to:

- Look up certificates by alias, issuer/serial, or configured identifiers.
- Retrieve a private key from a keystore when signing or decrypting.
- Construct or retrieve certificate chains.
- Validate trust for a certificate/chain per provider rules and configuration.

**`Crypto` is not an HSM device.** A file-backed implementation may load the private key into JVM memory; another provider may use a token/HSM. Never assume a key is "non-exportable" merely because the Java API is named `Crypto`.

### 5.1. Multiple Roles, Multiple `Crypto` Instances

In a two-way integration, there are at least two distinct *roles*:

```text
Outbound request signature:
  Crypto holds CLIENT's private key and certificate chain.

Inbound response signature validation:
  Crypto holds trust material to validate PARTNER's certificate.
```

If WS-Security Encryption is also used:

```text
Outbound encryption:
  Holds PARTNER's public certificate/key.

Inbound decryption:
  Holds CLIENT's private key authorized to decrypt.
```

In real code, one `Crypto` can serve multiple roles if trust/key material and policy permit, yet **you should not throw every key into one keystore just "for simpler configuration"**. Read access to public certificates differs in sensitivity from access to private keys.

### 5.2. What Does `CryptoFactoryBean` Provide?

`CryptoFactoryBean` is a Spring `FactoryBean`: the bean is declared as a factory, yet **the object Spring injects wherever `Crypto` is requested** is the product created by the factory.

Typical package in Spring-WS/WSS4J2:

```java
import org.springframework.ws.soap.security.wss4j2.support.CryptoFactoryBean;
```

Do not confuse it with WSS4J's `CryptoFactory` (which builds `Crypto` from properties) or legacy `wss4j` packages from the WSS4J 1.x generation. **Verify the actual artifacts and Javadoc for your Spring-WS version**, especially when migrating older Spring Boot apps to modern Jakarta stacks.

## 6. Creating Test Keystores/Certificates Without Putting Passwords in Command History

To demonstrate signing flows, you can generate a **test-only key pair and self-signed X.509 certificate** using the JDK's `keytool`. Test certificates must never be used in production.

### 6.1. Creating a PKCS#12 Test Keystore

```bash
keytool -genkeypair \
  -alias outbound-client-v1 \
  -keyalg RSA \
  -keysize 3072 \
  -sigalg SHA256withRSA \
  -validity 30 \
  -dname "CN=SOAP Client TEST,OU=Integration,O=Example Test,L=Test,C=VN" \
  -storetype PKCS12 \
  -keystore client-signing-test.p12
```

`keytool` prompts interactively for passwords if omitted. **Never pass real passwords directly in `-storepass` or `-keypass` flags where they enter shell history, READMEs, or CI logs.** This data is for tests only, with secrets provided safely by the test harness.

### 6.2. Exporting the Public Certificate to Share Trust

```bash
keytool -exportcert \
  -rfc \
  -alias outbound-client-v1 \
  -keystore client-signing-test.p12 \
  -storetype PKCS12 \
  -file client-public-test.pem
```

`client-public-test.pem` contains **only the public certificate**; never share `client-signing-test.p12` with partners because it contains the private key. Even though a public cert is shareable, verify its fingerprint/origin over a trusted channel to prevent certificate substitution.

### 6.3. Importing the Certificate into a Test Truststore

```bash
keytool -importcert \
  -alias trusted-client-test \
  -file client-public-test.pem \
  -keystore server-trust-test.p12 \
  -storetype PKCS12
```

When importing, cross-check the fingerprint/issuer/subject against values received via a trusted channel. **Never blindly answer "yes" to any certificate without verifying it.**

### 6.4. Inspecting Entries

```bash
keytool -list -v \
  -keystore client-signing-test.p12 \
  -storetype PKCS12

keytool -list -v \
  -keystore server-trust-test.p12 \
  -storetype PKCS12
```

Expected:

| Store | Entry | Meaning |
|---|---|---|
| `client-signing-test.p12` | `PrivateKeyEntry` at signing alias | Has private key to create SOAP Signatures |
| `server-trust-test.p12` | `trustedCertEntry` | Has public certificate to verify signatures |

These commands are introductory CLI tools. **You do not need to run `keytool` or generate test files during STEP 4 of writing this lesson**; execution belongs to later lab exercises.

## 7. Configuring `CryptoFactoryBean` for Outbound Signing Keys

### 7.1. Bean Backed by a Java Keystore

Modern Spring-WS example using WSS4J2:

```java
package com.example.payment.soap.security;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.Resource;
import org.springframework.ws.soap.security.wss4j2.support.CryptoFactoryBean;

@Configuration
public class SoapSigningCryptoConfiguration {

    @Bean("clientSigningCrypto")
    public CryptoFactoryBean clientSigningCrypto(
            @Value("${partner.soap.signing.store-location}")
            Resource storeLocation,
            @Value("${partner.soap.signing.store-password}")
            String storePassword) {

        CryptoFactoryBean factory = new CryptoFactoryBean();
        factory.setKeyStoreLocation(storeLocation);
        factory.setKeyStorePassword(storePassword);
        factory.setKeyStoreType("PKCS12");
        return factory;
    }
}
```

**Meaning of Each Setting:**

| Setting | Example | Purpose |
|---|---|---|
| `setKeyStoreLocation(...)` | `Resource` pointing to authorized file | Specifies the keystore WSS4J should load |
| `setKeyStorePassword(...)` | Runtime-injected secret | Opens the keystore; not a certificate alias |
| `setKeyStoreType("PKCS12")` | Store type matching file/provider | Ensures `Crypto` opens the right format |
| `@Bean("clientSigningCrypto")` | Spring factory bean name | Interceptors can inject the produced `Crypto` object |

**Important version note:** this example illustrates the `wss4j2` API; if your project uses another Spring-WS/WSS4J generation, package names or setters may differ. Check the **exact signatures** of `CryptoFactoryBean` in your locked dependencies rather than mixing WSS4J1 and WSS4J2 setters.

### 7.2. How Is a Spring `FactoryBean` Injected?

`CryptoFactoryBean` implements Spring's factory mechanism: bean name `clientSigningCrypto` normally resolves to **the produced `Crypto` object**, not the factory itself.

```java
import org.apache.wss4j.common.crypto.Crypto;
import org.springframework.beans.factory.annotation.Qualifier;

public SecurityService(
        @Qualifier("clientSigningCrypto") Crypto signingCrypto) {
    this.signingCrypto = signingCrypto;
}
```

This is a constructor excerpt from a service holding a `Crypto signingCrypto` field. In Spring, if you ever need the **factory bean itself**, BeanFactory lookups use the `&` prefix; however, security interceptor configuration should inject **`Crypto`** directly rather than fetching the factory manually.

### 7.3. Never Hard-Code Passwords in Source Code

Anti-pattern:

```java
// DO NOT USE IN PRODUCTION.
factory.setKeyStorePassword("changeit");
```

Instead, use a secret manager, mounted secrets, or runtime-provided environment variables:

```yaml
partner:
  soap:
    signing:
      store-location: file:/run/secrets/soap/client-signing.p12
      store-password: ${SOAP_SIGNING_STORE_PASSWORD}
      key-alias: outbound-client-v1
      key-password: ${SOAP_SIGNING_KEY_PASSWORD}
```

The `partner.soap.*` keys are **application-defined properties**, not default Spring-WS auto-configuration keys. **The YAML file contains references only**; never commit real passwords. If an environment variable is missing, the application must **fail startup** or report a clear secret-resolution failure rather than falling back to unsafe defaults.

**Note:** `store-password` opens the keystore; `key-password` unlocks the private key entry when the two differ. Depending on format/provider, they may match or have constraints. Never guess, and never reuse one password everywhere out of habit.

### 7.4. Avoid Exposing Public/Private Key Metadata in Logs

`Resource#getURI()`, keystore provider exceptions, or diagnostic dumps can expose mount paths. Avoid placing detailed secret volume paths, passwords, or keystore contents into SOAP Faults or centralized application logs.

When emitting metrics, record:

```text
crypto_role = client_signing
crypto_store_alias = current
crypto_health = initialized
```

Log only **sanitized internal aliases** and aggregate status. If an alias or certificate subject contains sensitive details, map it to an approved internal profile/ID.

## 8. Crypto for Verifying Inbound Partner Signatures

Outbound signing `Crypto` holds your own private key; inbound verification `Crypto` needs to **trust the exact authorized signer**. These two roles must never be swapped.

### 8.1. Configuring a Dedicated Verification Crypto

Suppose the partner's public certificate or CA has been imported into `partner-verification.p12`:

```java
package com.example.payment.soap.security;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.Resource;
import org.springframework.ws.soap.security.wss4j2.support.CryptoFactoryBean;

@Configuration
public class PartnerVerificationCryptoConfiguration {

    @Bean("partnerVerificationCrypto")
    public CryptoFactoryBean partnerVerificationCrypto(
            @Value("${partner.soap.verification.store-location}")
            Resource storeLocation,
            @Value("${partner.soap.verification.store-password}")
            String storePassword) {

        CryptoFactoryBean factory = new CryptoFactoryBean();
        factory.setKeyStoreLocation(storeLocation);
        factory.setKeyStorePassword(storePassword);
        factory.setKeyStoreType("PKCS12");
        return factory;
    }
}
```

This example uses a **Java keystore containing trusted certificate entries** as the trust source for the `Crypto` provider. Some WSS4J Merlin configurations allow a separate truststore via properties and setters; verify with your implementation/provider that **trust anchors are actually enforced by WSS4J during verification**. Never treat the presence of a certificate file on the classpath as proof that WSS4J trusts it.

### 8.2. Never Verify a Signature Solely with a Public Key Embedded in the Message

A SOAP message can carry its own certificate:

```xml
<wsse:BinarySecurityToken
    xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"
    wsu:Id="partner-cert-token"
    xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd">
  ...Base64 DER certificate...
</wsse:BinarySecurityToken>
```

And the signature's `ds:KeyInfo` points to that token. To prevent a "sender supplies their own key and automatically gets trusted" flaw, the validator must:

1. Verify the XML signature with the required algorithms, references, and canonicalization.
2. Verify **trust** of the certificate/signer against the truststore, pinning, or CA policy.
3. Verify that the identity represented by the certificate matches the expected partner.
4. Verify certificate validity/revocation per policy as required.
5. Verify that the Body and critical headers are actually covered by the signature.
6. Only then map the signer identity to business permissions.

**Having a certificate in the SOAP Header does not mean the certificate is trusted.** Under some settings, a validator may check cryptographic signature math while missing identity or trust constraints required by the business.

### 8.3. Trust-All and Implicit Fallbacks Are Configuration Bugs

Never do this:

```text
If certificate validation fails:
  accept any presented X.509 certificate
  skip verifyTrust
  continue processing payment
```

When the truststore fails to open, a certificate is expired, or the signer is unauthorized, **fail closed**. Return a generic security SOAP Fault without leaking store paths, aliases, or chain contents to the caller.

## 9. How `Wss4jSecurityInterceptor` Uses `Crypto`

Spring-WS integrates Apache WSS4J via `Wss4jSecurityInterceptor`. Common package in WSS4J2 stacks:

```java
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;
```

The interceptor configures two directions of behavior:

- **Securement actions:** add protection to **outbound messages**, such as `Timestamp` and `Signature`.
- **Validation actions:** require and verify protection on **inbound messages**, such as `Timestamp` and `Signature`.

On a **SOAP client**, outbound is the request to the partner and inbound is the response from the partner. On a **SOAP server**, inbound is the request from the partner and outbound is the response back to the client.

### 9.1. Client: Sign Request, Verify Response

```java
package com.example.payment.soap.security;

import org.apache.wss4j.common.crypto.Crypto;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

@Configuration
public class PartnerSoapSecurityConfiguration {

    @Bean("partnerWss4jInterceptor")
    public Wss4jSecurityInterceptor partnerWss4jInterceptor(
            @Qualifier("clientSigningCrypto") Crypto signingCrypto,
            @Qualifier("partnerVerificationCrypto")
            Crypto verificationCrypto,
            @Value("${partner.soap.signing.key-alias}") String keyAlias,
            @Value("${partner.soap.signing.key-password}")
            String privateKeyPassword) {

        Wss4jSecurityInterceptor interceptor =
                new Wss4jSecurityInterceptor();

        // Outbound request: create Timestamp and XML Signature.
        interceptor.setSecurementActions("Timestamp Signature");
        interceptor.setSecurementUsername(keyAlias);
        interceptor.setSecurementPassword(privateKeyPassword);
        interceptor.setSecurementSignatureCrypto(signingCrypto);

        // Inbound response: require and verify Timestamp/Signature.
        interceptor.setValidationActions("Timestamp Signature");
        interceptor.setValidationSignatureCrypto(verificationCrypto);

        return interceptor;
    }
}
```

**Prerequisites:** the keystore genuinely holds a `PrivateKeyEntry` at `keyAlias` with the right key password; the verification store/provider holds the partner's trusted certificate/CA. `Timestamp`/`Signature` in the action string must match the **partner's WS-SecurityPolicy** rather than being copied blindly across services.

### 9.2. Wiring into `WebServiceTemplate`

```java
package com.example.payment.soap.client;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.client.support.interceptor.ClientInterceptor;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

@Configuration
public class PartnerSoapClientConfiguration {

    @Bean("paymentWebServiceTemplate")
    public WebServiceTemplate paymentWebServiceTemplate(
            SaajSoapMessageFactory messageFactory,
            @Qualifier("paymentMarshaller")
            Jaxb2Marshaller marshaller,
            @Qualifier("partnerWss4jInterceptor")
            Wss4jSecurityInterceptor security) {

        WebServiceTemplate template =
                new WebServiceTemplate(messageFactory);
        template.setMarshaller(marshaller);
        template.setUnmarshaller(marshaller);
        template.setDefaultUri(
                "https://partner.example.org/soap/payments");
        template.setInterceptors(new ClientInterceptor[] {
            security
        });
        return template;
    }
}
```

This is **client wiring**, not a full production setup. `paymentMarshaller`, message factory, and HTTP sender must still be configured with the right JAXB package, SOAP version, and transport. **Registering a `Crypto` bean does not automatically turn on signing** unless the interceptor is attached to the template's chain.

### 9.3. Server: Verify Request Before Invoking the Endpoint

The server configures its own interceptor:

```java
@Bean("serverRequestSecurity")
public Wss4jSecurityInterceptor serverRequestSecurity(
        @Qualifier("trustedClientCrypto") Crypto clientTrust,
        @Qualifier("serverSigningCrypto") Crypto serverSigning,
        @Value("${server.soap.signing.key-alias}") String alias,
        @Value("${server.soap.signing.key-password}") String keyPassword) {

    Wss4jSecurityInterceptor interceptor =
            new Wss4jSecurityInterceptor();

    interceptor.setValidationActions("Timestamp Signature");
    interceptor.setValidationSignatureCrypto(clientTrust);

    interceptor.setSecurementActions("Timestamp Signature");
    interceptor.setSecurementUsername(alias);
    interceptor.setSecurementPassword(keyPassword);
    interceptor.setSecurementSignatureCrypto(serverSigning);
    return interceptor;
}
```

This is a **snippet inside a `@Configuration` class** with imports for `Crypto`, `Wss4jSecurityInterceptor`, `@Bean`, `@Qualifier`, and `@Value` as in the client example. Register the interceptor with the **server endpoint chain**, not merely as an unreferenced bean.

Example using `WsConfigurer`:

```java
import java.util.List;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

@EnableWs
@Configuration
public class PaymentWsConfiguration implements WsConfigurer {
    private final Wss4jSecurityInterceptor security;

    public PaymentWsConfiguration(
            @Qualifier("serverRequestSecurity")
            Wss4jSecurityInterceptor security) {
        this.security = security;
    }

    @Override
    public void addInterceptors(List<EndpointInterceptor> interceptors) {
        interceptors.add(security);
    }
}
```

If an application has multiple endpoint mappings or per-operation security requirements, **verify the interceptor actually applies** to every protected operation. Any endpoint bypassing the security chain is an exposure, even if `@Endpoint` returns valid responses.

### 9.4. Never Mutate One Stateful Interceptor Across Partners

Most `WebServiceTemplate` and interceptor beans should be **configured once** at startup, never mutating aliases, passwords, or truststores between requests:

```java
// ANTI-PATTERN: singleton interceptor mutated per request.
security.setSecurementUsername(currentPartnerAlias);
return template.marshalSendAndReceive(request);
```

Two concurrent calls can end up using each other's alias/key. Create **per-partner template/interceptor profiles** or use a framework-supported per-invocation key resolution mechanism tested under concurrency without leaking secrets.

## 10. Signature Key Aliases, Passwords, and How Certificates Appear in SOAP

When WSS4J signs a request:

1. Selects the appropriate private key entry.
2. Unlocks the private key via password/callback.
3. Computes digests over the signed XML nodes.
4. Produces an XML Signature using policy-compliant algorithms and canonicalization.
5. Adds `wsse:Security` and `KeyInfo`/`SecurityTokenReference` metadata so the receiver can locate the public certificate.

### 10.1. A SOAP Header Signature (Abbreviated)

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"
    xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd"
    xmlns:ds="http://www.w3.org/2000/09/xmldsig#">
  <soap:Header>
    <wsse:Security soap:mustUnderstand="1">
      <wsu:Timestamp wsu:Id="ts-id">
        <wsu:Created>2026-11-27T02:00:00Z</wsu:Created>
        <wsu:Expires>2026-11-27T02:05:00Z</wsu:Expires>
      </wsu:Timestamp>
      <ds:Signature>
        <ds:SignedInfo>
          <!-- CanonicalizationMethod, SignatureMethod, Reference ... -->
        </ds:SignedInfo>
        <ds:SignatureValue>TEST_ONLY_NOT_A_REAL_SIGNATURE</ds:SignatureValue>
        <!-- KeyInfo/SecurityTokenReference ... -->
      </ds:Signature>
    </wsse:Security>
  </soap:Header>
  <soap:Body wsu:Id="body-id">
    <!-- Payload marshalled by JAXB per XSD -->
  </soap:Body>
</soap:Envelope>
```

This is an **abbreviated XML sketch**, not a valid transmittable signature. **Never manually assemble `ds:SignatureValue` as a string**, remove/reorder references, or alter signed nodes after WSS4J signs the message.

### 10.2. How Is Certificate KeyInfo Referenced?

WS-Security supports several ways of identifying keys/certificates, such as:

- `BinarySecurityToken` carrying an X.509 certificate referenced by `SecurityTokenReference`.
- `IssuerSerial` (issuer name + serial number).
- `ThumbprintSHA1` per matching profile.
- Other key identifier forms depending on policy/version.

The **KeyIdentifier** format must match between client and server; never switch to a "smaller" format on your own if the partner requires a specific one. Certificate references only help the receiver **locate the key**; trust validation still depends on policy.

### 10.3. Right Password with Wrong Alias Still Fails

If a keystore holds two private keys:

```text
outbound-client-v1 -> older key/cert
outbound-client-v2 -> newer key/cert
```

and the interceptor still points to `outbound-client-v1`, the signature may be **mathematically valid**, yet the server has retired trust for the older certificate. That failure is **certificate trust/rotation**, not XML syntax or WSDL.

Tests must verify **which certificate actually signed the request**, not merely that an injected `securementPassword` is non-empty.

## 11. What Gets Signed in SOAP? XML Signature Coverage and Wrapping Risk

An XML Signature protects **only the referenced nodes**, not implicitly every byte of the HTTP request or the entire SOAP Envelope.

### 11.1. Elements Commonly Required to Be Signed

Depending on WS-SecurityPolicy, you may need to sign:

- SOAP Body.
- `wsu:Timestamp`.
- WS-Addressing `wsa:Action`, `wsa:To`, `wsa:MessageID` when required by policy.
- Headers carrying partner identity, routing, or critical transaction metadata.
- MIME attachments when the profile/policy protects attachments.

```mermaid
flowchart TD
    A["SOAP Envelope"] --> B["SOAP Header"]
    A --> C["SOAP Body"]
    B --> D["wsu:Timestamp"]
    B --> E["wsa:Action / To / MessageID"]
    B --> F["wsse:Security / ds:Signature"]
    F --> G["Signature References"]
    G --> C
    G --> D
    G -. "Per policy" .-> E
```

### 11.2. Signature Parts Cannot Be Guessed from JAXB Classes

XSD/JAXB defines the XML payload, yet **does not ensure `ds:Reference` targets the Body/Headers requiring protection**. Spring-WS/WSS4J provides signature-part settings, callbacks, and policies depending on version.

Configuration points to check:

1. SOAP 1.1 vs SOAP 1.2, since Body namespaces differ.
2. Signing **Content** vs **Element** per security requirement.
3. Which WS-Addressing/WS-Security elements must carry IDs and be signed.
4. Any XSLT or interceptor that might alter the message **after signing**.
5. Ensuring the endpoint processes the **exact node that was verified**.

**Never assume signing the Body signs HTTP `SOAPAction` or MIME parts.** An HTTP header is not an XML node, and attachment signatures require separate profiles/transforms.

### 11.3. Defending Against XML Signature Wrapping

A distinct XML Signature threat occurs when an attacker injects multiple similar nodes into a message: the verifier validates one node while the application processes another if routing/ID resolution is loose.

To defend:

- Use up-to-date WSS4J/libraries with strict ID/reference handling and duplicate-ID checks.
- Enforce that the Body and required headers are actually signed per policy.
- Validate XML schema and namespaces, rejecting duplicate same-QName nodes outside expected positions.
- Never run an unvalidated secondary parser that picks up a different node after signature verification.
- Test payloads with duplicate IDs or an unsigned duplicate Body in an isolated test environment.

A test asserting `signature.verify() == true` is not sufficient proof of authorization or of which XML region the application processed.

## 12. Crypto for XML Encryption Differs from Crypto for SOAP Signing

A partner may require encrypting sensitive data inside the SOAP Body—for instance, sending account numbers or payment details so only the **recipient holding the private key** can decrypt them.

### 12.1. Key Direction in Both Flows

```mermaid
flowchart TD
    A["Client plaintext payment SOAP Body"] --> B["Encrypt with server's public cert"]
    B --> C["xenc:EncryptedData in SOAP"]
    C --> D["Server receives SOAP"]
    D --> E["Decrypt with server's private key"]
    E --> F["Verify/validate per security policy"]
    F --> G["Application service"]
```

**Cryptographic Rules:**

- **Outbound signing:** requires **sender's private key**; receiver uses sender's public certificate to verify.
- **Outbound encryption:** typically uses **recipient's public certificate**; receiver uses matching private key to decrypt.
- **Inbound verification:** requires trust material for the sender.
- **Inbound decryption:** requires the recipient's own private key.

| Action | Party Holding Private Key | Party Needing Public Cert |
|---|---|---|
| Client signs request | Client | Server to verify |
| Server signs response | Server | Client to verify |
| Client encrypts request for server | Server to decrypt | Client needs server's cert |
| Server encrypts response for client | Client to decrypt | Server needs client's cert |

**Do not use the client's private key to "encrypt for the server".** Public and private keys for each party must be chosen according to the **operation's purpose** and WS-SecurityPolicy.

### 12.2. Common WSS4J Configuration Points

In WSS4J2, the corresponding roles are typically configured via these setters:

```java
// Sender sketch: RECIPIENT's certificate for encryption.
interceptor.setSecurementActions("Timestamp Signature Encrypt");
interceptor.setSecurementSignatureCrypto(ownSigningCrypto);
interceptor.setSecurementEncryptionCrypto(recipientCrypto);
interceptor.setSecurementEncryptionUser("recipient-certificate-alias");

// Receiver sketch: OWN private key for decryption.
receiverInterceptor.setValidationActions(
        "Timestamp Signature Encrypt");
receiverInterceptor.setValidationSignatureCrypto(senderTrustCrypto);
receiverInterceptor.setValidationDecryptionCrypto(ownDecryptionCrypto);
```

**These lines are illustrative**, not a complete configuration class. Real usage also requires the signing alias/key password, a password callback for WSS4J to unlock decryption keys, key/data encryption algorithms, certificate references, signature parts, action order, and security policy. **Setter names, action order, and action values** must be checked against your locked Spring-WS/WSS4J version and tested with real messages.

### 12.3. Sign Then Encrypt, or Encrypt Then Sign?

WS-Security supports different combinations, such as *sign-before-encrypt* and *encrypt-before-sign*. They affect:

- Whether signed XML nodes are plaintext or ciphertext.
- Which headers remain visible outside the encrypted layer.
- Whether intermediate gateways can inspect/route messages.
- SOAP Fault handling and logging policies.
- Interoperability with the partner's WS-SecurityPolicy.

**Never flip `"Signature Encrypt"` to `"Encrypt Signature"` just to make a test stop failing**, because changing action order changes the security semantics. Read the formal policy, check WSS4J processing order, and run interop tests with the partner.

### 12.4. Decryption Crypto Must Not Be a Public-Only Truststore

If the receiver configures `validationDecryptionCrypto` with a store containing **only `trustedCertEntry` items**, WSS4J has no private key to decrypt with, causing errors like *cannot find private key* or *decryption failure*.

Prepare the **recipient's `PrivateKeyEntry`** along with a matching password callback/credential, keeping recipient identity distinct from request signer identity.

## 13. Two Configuration Paths: Spring `CryptoFactoryBean` vs WSS4J `CryptoFactory`

**Do not confuse these two similar-sounding names.**

| Component | Library | Typical Inputs | Result |
|---|---|---|---|
| `CryptoFactoryBean` | Spring-WS | Spring `Resource`, store password/type, and supported config | `Crypto` product via Spring `FactoryBean` |
| `CryptoFactory` | Apache WSS4J | `Properties`, config file/crypto provider | `Crypto` instance |
| `Merlin` | Apache WSS4J | Key/trust stores and provider properties | `Crypto` implementation |

Spring's approach gives clean `@Bean`/`@Qualifier` wiring, whereas WSS4J's factory suits specialized providers, migrations from older WSS4J setups, or HSM integrations.

### 13.1. WSS4J Merlin Properties (Reference Skeleton)

Common WSS4J2 Merlin properties:

```properties
org.apache.wss4j.crypto.provider=org.apache.wss4j.common.crypto.Merlin
org.apache.wss4j.crypto.merlin.keystore.type=pkcs12
org.apache.wss4j.crypto.merlin.keystore.alias=outbound-client-v1
org.apache.wss4j.crypto.merlin.keystore.file=security/client-signing-test.p12
```

**Never commit real passwords in `.properties` files in Git.** If the provider needs a password property, construct `Properties` **at runtime** from a secret manager or use an abstraction supporting secret loading. Also note whether the provider resolves paths from classpath or filesystem.

Property names and provider behavior can differ between WSS4J 1.x and 2.x, especially around **keystores, truststores, and password callbacks**. Never mix examples from the two major lines in the same stack.

### 13.2. Initializing via the WSS4J API (Illustrative Example)

```java
import java.util.Properties;
import org.apache.wss4j.common.crypto.Crypto;
import org.apache.wss4j.common.crypto.CryptoFactory;

Properties properties = new Properties();
properties.setProperty(
        "org.apache.wss4j.crypto.provider",
        "org.apache.wss4j.common.crypto.Merlin");
properties.setProperty(
        "org.apache.wss4j.crypto.merlin.keystore.type",
        "pkcs12");
properties.setProperty(
        "org.apache.wss4j.crypto.merlin.keystore.file",
        "security/client-signing-test.p12");

// Add password/alias per provider from a trusted secret source.
Crypto crypto = CryptoFactory.getInstance(properties);
```

This is an **API configuration pattern**, not a runnable snippet: if the keystore has a password and the `Crypto` provider requires it, code must supply the secret before loading the file. Never run it missing a password and fall back to an empty keystore.

### 13.3. When Should You Avoid Building a Custom `Crypto`?

If the goal is simply SOAP signing and verification using a standard PKCS#12/JKS store, `CryptoFactoryBean` offers:

- Clean bean lifecycle and dependency injection.
- Clear separation of signing, verification, and encryption profiles.
- Spring context startup failures if a store is missing or invalid.
- No duplicated keystore-loading code across endpoints.

Switch to a custom WSS4J `Crypto` factory/provider only for real requirements such as HSM/PKCS#11, specialized trust policies, or legacy compatibility. Customization increases testing surface and key material management complexity.

## 14. TLS/mTLS and WS-Security Crypto Are Not the Same Configuration

A common question: "I already configured the truststore for HTTPS—why does WSS4J still say it doesn't trust the certificate in the SOAP message?"

Because these are **two separate authentication layers**.

```mermaid
flowchart TD
    A["WebServiceTemplate calls HTTPS"] --> B["HTTP sender / JSSE SSLContext"]
    B --> C["TLS truststore: verifies HTTPS peer"]
    A --> D["Wss4jSecurityInterceptor"]
    D --> E["WSS4J Crypto: verifies SOAP signature"]
    E --> F["WS-Security trust material"]
    C --> G["Transport connection established"]
    F --> H["SOAP message accepted if policy passes"]
```

### 14.1. Comparison Table

| Dimension | HTTPS/mTLS | WS-Security Signature/Encryption |
|---|---|---|
| Layer | TLS transport connection | SOAP XML message/headers |
| Identity | Hostname/server cert, optional client cert | Signer certificate/Subject/claims per policy |
| Key material | JSSE `KeyManager`/`TrustManager`/`SSLContext` | WSS4J `Crypto`/keystore/trust |
| Data protection | Channel encryption between two TLS endpoints | XML Signature/Encryption over referenced parts |
| Intermediaries | TLS may terminate and re-originate across hops | Message protection persists across hops while signature holds |
| HTTP `SOAPAction` | Protected by TLS on the wire; not an XML node | Not automatically covered by XML Signature |
| Business authorization | Not handled automatically | Also not handled automatically |

### 14.2. Can Certificates Be Shared?

Technically, an organization can reuse the same key pair/certificate for TLS and SOAP signing if key usage and policy permit. Usually, however, you should **separate roles and lifecycles** to:

- Shrink the blast radius if one key is compromised.
- Decouple TLS rotation schedules from WS-Security integration contracts.
- Avoid confusing a `serverAuth` TLS certificate with a SOAP signing identity.
- Separate permissions for reading private keys vs reading trust material.

Do not share certificates merely for "fewer config files". Security and PKI policies must decide.

### 14.3. `SSLHandshakeException` Is Not a SOAP `FailedCheck`

| Symptom | Likely Layer |
|---|---|
| `javax.net.ssl.SSLHandshakeException` | JSSE/TLS: trust, hostname, mTLS, protocol/cipher |
| `SoapFaultClientException` with security fault | SOAP/WS-Security: signature, timestamp, decryption, trust |
| `WSSecurityException` in server logs | WSS4J processing on the receiver |
| `Keystore was tampered with, or password was incorrect` | Store/provider/secret configuration |
| `Cannot find key for alias` | WSS4J `Crypto`/alias/private key access |

Both stores can use the same JKS/PKCS#12 format, yet **they are injected in different places**. Do not set `javax.net.ssl.trustStore` on the JVM and expect `setValidationSignatureCrypto` to inherit it.

## 15. Password Callbacks, Private Key Access, and HSMs

### 15.1. Multiple Kinds of Secrets

| Secret | Role |
|---|---|
| Keystore password | Opens the keystore container |
| Private key entry password | Unlocks a private key by alias |
| PKCS#11 token PIN | Accesses key material inside a token/HSM |
| `UsernameToken` password | Authenticates WS-Security `UsernameToken` if required by policy |
| TLS client key password | Unlocks the private key used in mTLS |

Two or more secrets may share the same value in a test environment, yet **never assume they serve the same purpose**.

### 15.2. `setSecurementPassword` Is a Simple Example, Not a Complete Secret Design

Passing a `String` password into the interceptor:

```java
interceptor.setSecurementPassword(privateKeyPassword);
```

works for examples and certain stacks. In production, consider:

- Secret manager/vault source and read permissions.
- Whether secrets are provisioned at startup or per operation.
- Password callback handlers required by WSS4J for keys/`UsernameToken`.
- Rotating/reloading secrets without unsafely mutating singletons.
- Preventing secret leakage in startup errors or thread dumps.
- Never using defaults like `"password"` or `"changeit"`.

Java provides no guarantee of completely wiping `String` secrets from the heap; minimize lifetime and privileges, apply runtime protections, and evaluate an HSM for strict requirements.

### 15.3. `WSPasswordCallback` (Callback Pattern)

In WSS4J2, a password callback can be built with `WSPasswordCallback` and `CallbackHandler`:

```java
import java.io.IOException;
import javax.security.auth.callback.Callback;
import javax.security.auth.callback.CallbackHandler;
import javax.security.auth.callback.UnsupportedCallbackException;
import org.apache.wss4j.common.ext.WSPasswordCallback;

public final class ManagedKeyPasswordCallback
        implements CallbackHandler {

    private final KeyPasswordResolver passwords;

    public ManagedKeyPasswordCallback(KeyPasswordResolver passwords) {
        this.passwords = passwords;
    }

    @Override
    public void handle(Callback[] callbacks)
            throws IOException, UnsupportedCallbackException {
        for (Callback callback : callbacks) {
            if (!(callback instanceof WSPasswordCallback request)) {
                throw new UnsupportedCallbackException(callback);
            }

            String secret = passwords.passwordFor(
                    request.getIdentifier(), request.getUsage());
            if (secret == null) {
                throw new IOException("Unknown cryptographic key alias");
            }
            request.setPassword(secret);
        }
    }
}
```

`KeyPasswordResolver` is an application-defined interface querying the vault by **alias and allowed usage**. The example omits the resolver implementation. When applying this, inspect the **callback usage type** supplied by WSS4J to distinguish signing, decryption, and `UsernameToken`; never return the same secret for every request based solely on the alias text.

The password callback must fail closed on unauthorized aliases and never leak internal identifiers, secrets, or callback state into SOAP Faults.

### 15.4. HSM/PKCS#11 Is Not `setKeyStoreLocation("hsm")`

If policy mandates that private keys never leave hardware, you need a crypto provider supporting PKCS#11/HSM. Considerations include:

- Properly installed and configured provider, token/slot, PIN, and access controls.
- Key alias/identifier mapping and provider signing/decryption support.
- Throughput/latency and transient token errors.
- Key access authorization and auditing.
- Key rotation, failover, and disaster recovery.

`CryptoFactoryBean` constructs a `Crypto`, yet **cannot automatically turn file keystores into an HSM**. Depending on abstraction/provider support, you may need specialized Merlin/JCA provider configuration or a supported `Crypto` implementation with real PKCS#11 tests.

## 16. Algorithms: Never Let Defaults Dictate Security Policy

A signed SOAP message involves multiple algorithms:

- **Digest algorithm:** hashes referenced XML content.
- **Signature algorithm:** signs `SignedInfo` with the private key.
- **Canonicalization algorithm:** normalizes XML prior to hashing/signing.
- **Transformation algorithms:** normalizes/transforms referenced nodes.
- **Encryption algorithm:** encrypts data and/or keys when XML Encryption is used.

### 16.1. Do Not Confuse `SHA1` in a KeyIdentifier with SHA-1 Signatures

For example, `ThumbprintSHA1` describes a certificate identification method in a profile; it **does not mean** the XML signature itself uses `RSA-SHA1`. Still, in modern systems, SHA-1 for signatures/hashing and weak schemes should be restricted per security policy.

Configurations like **RSA-SHA256**, SHA-2 digests, and policy-approved encryption algorithms are typically preferred. **Never pick an algorithm just because your JVM accepts it**: partners may be constrained by WS-SecurityPolicy, WSS4J/provider support, or internal regulations.

### 16.2. Algorithm Downgrade Is an Interoperability and Security Bug

A client must not "silently fall back to SHA-1 if SHA-256 fails" without approval. When a partner rejects a signature:

1. Identify the algorithm URIs from policy and captured messages.
2. Check the keystore key algorithm and size.
3. Check JCA provider support for the algorithms.
4. Check WSS4J config and BSP profile.
5. Reject when policy is not satisfied rather than disabling validation.

### 16.3. BSP Compliance and WS-SecurityPolicy

WS-I Basic Security Profile (BSP) and WS-SecurityPolicy impose extra rules on message structure, tokens, references, algorithms, and timestamps. An XML signature can be **cryptographically valid** yet violate interoperability profiles.

Never disable BSP compliance or timestamp checks as a default workaround. Only adjust them per **approved contract and risk analysis**, backed by negative tests proving trust is not broadened unintentionally.

## 17. Timestamps, Clock Skew, and Replay Protection

`wsu:Timestamp` records creation and expiration times for a SOAP message, helping receivers reject stale or out-of-window messages per policy.

```xml
<wsu:Timestamp
    xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd"
    wsu:Id="ts-1001">
  <wsu:Created>2026-11-27T02:00:00Z</wsu:Created>
  <wsu:Expires>2026-11-27T02:05:00Z</wsu:Expires>
</wsu:Timestamp>
```

**These are example timestamps only.** In real SOAP messages, timestamps must be generated from the live clock, skew tolerances, and TTL per policy—never hard-code values from documentation.

### 17.1. What to Verify

- Timestamp is present when required by policy, with valid `Created`/`Expires`.
- Expired messages are rejected.
- An agreed clock-skew limit is enforced; never allow unbounded skew.
- Timestamp is **signed** when required by policy so attackers cannot alter expiration.
- Replay caches, nonces, or message-identity tracking are configured where needed.
- Retries of side-effecting operations carry a dedicated **business idempotency key**.

### 17.2. A Timestamp Alone Does Not Fully Prevent Replay

An attacker can replay the **exact same signed SOAP message** while its timestamp remains valid if replay defenses are absent. Policies therefore often require:

- A replay cache for `UsernameToken` nonces or message identities, depending on token type.
- Reasonable TTL and skew limits.
- Business-layer deduplication for side-effecting commands.
- Identity binding between signer, message, and resource.

Never treat `wsu:Timestamp`, `wsa:MessageID`, or a correlation ID as `SubmitPayment`'s business idempotency key.

## 18. Certificate Rotation: Swapping Keys Without Breaking Interoperability

Certificates and private keys have finite lifecycles. A certificate may expire, be re-issued, re-keyed, or be revoked due to suspected key compromise.

**`CryptoFactoryBean` does not automatically rotate** certificates or reload files on a schedule inside the JVM. The bean may load the keystore at startup; replacing the file on disk **does not guarantee** running `Crypto`/WSS4J instances pick up the new material.

### 18.1. Two-Phase Rotation Plan

```mermaid
flowchart TD
    A["Inventory current cert: v1"] --> B["Generate v2 key/cert via PKI"]
    B --> C["Verify chain, policy, fingerprint via trusted channel"]
    C --> D["Receiver trusts both v1 and v2 during overlap window"]
    D --> E["Sender switches signing alias to v2"]
    E --> F["Test live sign/verify with partner"]
    F --> G["Monitor traffic, failures, signer identity"]
    G --> H["After cutoff: remove v1 trust, revoke/delete v1 key per policy"]
```

### 18.2. Distinguishing Signing Rotation from Verification Rotation

**When the client rotates its signing certificate:**

1. Client generates a new private key/certificate.
2. Server imports/trusts the new certificate/CA per policy.
3. Client deploys the new signing alias.
4. Verify requests signed with the new cert are accepted by the server.
5. Remove the old cert only after the agreed overlap/cutoff window.

**When the partner rotates its response-signing certificate:**

1. Partner delivers the new certificate/chain over a trusted channel.
2. Client updates verification trust material to accept both valid certificates during the overlap window.
3. Partner switches signing to the new key.
4. Client monitors validation failures, signer fingerprints, and certificate expiry.
5. Remove the old certificate per policy.

**When the partner rotates its encryption certificate:**

- Sender must encrypt with the receiver's new public cert at send time.
- Receiver must temporarily retain the old private key if valid in-flight messages encrypted to the old cert remain queued.
- Define a backlog decryption window and cutoff; do not delete the old private key before migration finishes if undecrypted business payloads remain.

### 18.3. Never Rotate by Mutating Singleton Fields Mid-Flight

Anti-pattern:

```java
// DO NOT DO THIS: mutating key alias on a live interceptor handling traffic.
interceptor.setSecurementUsername(nextAlias);
// Concurrent requests may run with inconsistent configuration.
```

Safer approach:

- Deploy **versioned immutable configurations**.
- Build new `Crypto`/interceptor/template instances with the new key material.
- Shift traffic via canary/rolling deployment or a designed profile-switching mechanism.
- Let in-flight requests on the old version drain before retiring resources.
- Measure certificate error rates before and after cutover.

If using KMS/HSM or dynamic providers supporting reload, verify **per-invocation atomicity and consistency** rather than assuming safety just because a reload method exists.

### 18.4. Monitoring Expiry Before Connections Break

A certificate inventory should track:

| Attribute | Example |
|---|---|
| Certificate purpose | SOAP request signing |
| Partner/profile | `payment-partner-a` |
| SHA-256 cert fingerprint | Extracted from official certificate |
| Alias | `outbound-client-v2` |
| `NotAfter` | Actual expiration timestamp |
| Issuer / serial | From certificate chain |
| Key store owner | Platform security team |
| Rotation lead time | Per SLA/PKI policy |
| Distribution channels | Secret store, certificate management |
| Break-glass plan | Incident procedure if cert is revoked |

Inventories must never store private keys or passwords. Do not use SHA-1 fingerprints as new verification proof when policy requires SHA-256. Trigger alerts **ahead of** expiration with enough lead time for partners to update trust.

### 18.5. Revocation and Time Validity

`X509Certificate#checkValidity()` checks only `NotBefore/NotAfter` against the current time; it **does not prove the certificate has not been revoked**.

Revocation may require CRL/OCSP or pinning/trust updates per PKI policy. **Never assume WSS4J `Crypto`/providers enforce revocation by default** simply because they parse a certificate chain.

If OCSP/CRL is enabled, verify:

- Is outbound network access permitted to the required endpoints?
- What is the cache/timeout behavior if the revocation responder is down?
- Does security policy require soft-fail or hard-fail?
- In offline environments, are CRLs updated regularly?
- Do logs/Faults leak internal URLs, certificate chains, or secrets?

**Never enable arbitrary egress in the XML parser just to "make OCSP work".** PKI revocation checks and XML external entity resolution are **two completely different flows** requiring separate network controls.

## 19. Certificate and Key Lifecycle in Multi-Partner Environments

A single application may call ERP A, bank B, and invoicing system C, each with its own:

- Signing identity keystore.
- Trust anchors/certificate pinning.
- WS-Security action profile.
- SOAP version/WSDL binding.
- Certificate rotation schedule and SLAs.

### 19.1. Explicit Per-Partner Profiles

```text
Partner A
  paymentClientTemplate
  paymentSigningCryptoA
  paymentResponseTrustCryptoA
  paymentSecurityInterceptorA

Partner B
  bankingClientTemplate
  bankingSigningCryptoB
  bankingResponseTrustCryptoB
  bankingSecurityInterceptorB
```

**Never merge every partner's CA/certificate into one shared truststore** when tenant/partner isolation is required. If Partner B's signer is accepted on Partner A's route merely because they share a trusted chain, identity confusion can occur.

### 19.2. Select Profiles via Allowlist, Not Arbitrary URLs

```java
public enum PartnerProfile {
    PAYMENT_A,
    BANKING_B
}
```

The application uses a validated `PartnerProfile` to pick preconfigured gateways/templates. Never do this:

```java
// ANTI-PATTERN: caller input supplies keystore/endpoint directly.
String trustStore = request.getTrustStorePath();
String endpoint = request.getEndpointUrl();
```

Letting callers specify truststore paths, keystore aliases, or outbound URLs invites **confused-deputy, SSRF, or wrong-signer vulnerabilities**.

### 19.3. Keep Business Mappers Independent of Certificates

Domain models such as `PaymentCommand` or `PaymentReceipt` should never hold `X509Certificate`, `Crypto`, or `Wss4jSecurityInterceptor`. Recommended boundary:

```mermaid
flowchart LR
    A["Application PaymentService"] --> B["PaymentSoapGateway"]
    B --> C["JAXB/WSDL adapter"]
    B --> D["WebServiceTemplate"]
    D --> E["Wss4jSecurityInterceptor"]
    E --> F["Partner-specific Crypto"]
    D --> G["HTTPS sender"]
    G --> H["Partner SOAP API"]
```

This lets you rotate certificates or swap WSS4J providers without coupling the domain model to cryptography.

## 20. Testing Layers: From Keystore Loading to SOAP Interoperability

**Never assume WS-Security works just because `CryptoFactoryBean` initializes.** A keystore with the right password can still lack the signing alias, hold an expired certificate, or be wired to the wrong role.

### 20.1. Test Coverage Table

| Test Layer | What to Prove |
|---|---|
| Keystore unit | Store type/password, alias, `PrivateKeyEntry`, cert validity |
| Crypto factory | Real `Crypto` initializes from the right file/provider |
| Outbound WSS4J | SOAP request includes Timestamp/Signature per profile |
| Inbound WSS4J | Signed/trusted response is verified and accepted |
| Negative signature | Modifying bytes/signed XML nodes is rejected |
| Negative trust | Unknown signer with mathematically valid signature is rejected |
| Negative validity | Expired/not-yet-valid cert handled per policy |
| Negative key | Wrong alias/password or missing private key → fail-closed |
| Negative timestamp | Expired/future timestamp → rejected per policy |
| XML parser | XXE/DTD/XInclude/external resources blocked before security processing |
| SOAP Fault | Security errors never leak private keys, paths, or stack traces |
| TLS/mTLS | Peer certificate/hostname/client key verified independently |
| Integration interop | Spring-WS client and partner/.NET/other stack interoperate |
| Rotation | v1/v2 overlap followed by controlled retirement |
| Concurrency | Parallel requests never mix up signers or secrets |

### 20.2. JUnit 5: Inspecting a PKCS#12 Test Fixture

```java
package com.example.payment.soap.security;

import static org.junit.jupiter.api.Assertions.*;

import java.io.InputStream;
import java.security.KeyStore;
import java.security.cert.X509Certificate;
import java.util.Arrays;
import java.util.Date;
import org.junit.jupiter.api.Test;

class TestSigningKeyStoreTest {

    @Test
    void testStoreContainsUsableSigningEntry() throws Exception {
        String value = System.getenv("TEST_SIGNING_STORE_PASSWORD");
        assertNotNull(value, "Missing test-only signing store secret");
        char[] password = value.toCharArray();

        try {
            KeyStore store = KeyStore.getInstance("PKCS12");
            try (InputStream input = getClass().getResourceAsStream(
                    "/security/client-signing-test.p12")) {
                assertNotNull(input, "Missing test-only keystore fixture");
                store.load(input, password);
            }

            assertTrue(store.isKeyEntry("outbound-client-v1"));
            assertTrue(store.entryInstanceOf(
                    "outbound-client-v1",
                    KeyStore.PrivateKeyEntry.class));

            X509Certificate cert = (X509Certificate) store.getCertificate(
                    "outbound-client-v1");
            assertNotNull(cert);
            cert.checkValidity(new Date());
            assertNotNull(cert.getPublicKey());
        } finally {
            Arrays.fill(password, '\0');
        }
    }
}
```

This is a **test for a pre-generated `keytool` fixture**; it will not pass unless the fixture and `TEST_SIGNING_STORE_PASSWORD` are set up. It does **not** verify the private key password when the key entry password differs from the store password—cover that with a WSS4J signing test.

It also does not check KeyUsage/EKU, chain trust, revocation, or partner identity binding; those require dedicated policy tests.

### 20.3. Testing Spring Context Creation of `Crypto`

A bean test starting the real configuration:

```java
import static org.junit.jupiter.api.Assertions.assertNotNull;

import org.apache.wss4j.common.crypto.Crypto;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class CryptoFactoryBeanContextTest {

    @Autowired
    @Qualifier("clientSigningCrypto")
    private Crypto signingCrypto;

    @Autowired
    @Qualifier("partnerVerificationCrypto")
    private Crypto verificationCrypto;

    @Test
    void initializesBothCryptographicRoles() {
        assertNotNull(signingCrypto);
        assertNotNull(verificationCrypto);
    }
}
```

This test proves only that the Spring context builds both `Crypto` beans. Under the test profile, keystores, certificates, and secrets must be **dedicated fixtures**, never production keys. **A non-null bean does not mean signatures are valid**; integration tests are still required.

### 20.4. Test Signing and Verification with Two Independent Trust Profiles

Test environment setup:

```text
CLIENT test:
  PrivateKeyEntry: client-test
  Signs SubmitPaymentRequest

SERVER test:
  TrustedCertEntry: client-test public certificate
  Validates request signature

SERVER response:
  PrivateKeyEntry: server-test
  Signs SubmitPaymentResponse

CLIENT validation:
  TrustedCertEntry: server-test public certificate
  Validates response signature
```

With these fixtures, test:

1. Valid XSD SOAP request + valid client signature → endpoint invoked.
2. Valid XSD SOAP response + valid server signature → client unmarshals cleanly.
3. Strip `wsse:Security` from request → server rejects.
4. Tamper with a signed node (e.g., `amount` in `SubmitPaymentRequest`) → rejected.
5. Sign with **another** client's cert outside trust policy → rejected.
6. Valid key signature yet `@Endpoint` caller lacks account permission → **authorization** rejects.
7. Response signed by untrusted cert → client rejects even with valid JAXB payload.

**Never feed an unsigned sample XML response and expect it to pass when `validationActions="Timestamp Signature"` is active.** `MockWebServiceServer.withPayload(...)` returns raw XML without generating a WSS4J signature. SOAP-security tests need a test peer that **actually signs/verifies**, or signed fixtures generated for your message factory.

### 20.5. Testing XML Signatures Is Not String Matching

With digital signatures, changes to whitespace, namespace prefixes, canonicalization, ID attributes, or node order can affect digests depending on transforms. Use **XML-aware assertions** and real WSS4J validation, not just:

```java
assertTrue(soapXml.contains("<ds:Signature>"));
```

Prefixes can vary, and the mere presence of a `Signature` tag **does not prove the signature is valid**. Negative tamper tests and trust checks are what prove real security behavior.

### 20.6. HTTP/SOAP Integration Tests Remain Essential

`MockWebServiceClient` tests inbound endpoints; `MockWebServiceServer` tests outbound templates. Both are valuable yet can bypass networking, TLS, and certain transport behaviors.

To test the real production path:

- Send SOAP 1.1/1.2 over HTTP(S) to a local test server.
- Verify `Content-Type` and `SOAPAction`/WS-Addressing headers per WSDL.
- Verify signatures/verification run before application side effects.
- Run with real certificate truststores and mTLS.
- Block external file/network access in the XML parser.
- Measure connect/read timeouts and SOAP Fault responses.

**SOAP signatures do not replace contract validation:** even with a valid signature, a JAXB payload violating the XSD must still be rejected at the proper layer.

## 21. Contract-First: XSD/WSDL and WS-SecurityPolicy Do Not Replace Each Other

**Contract-first** means the XML contract is designed first and JAXB code is generated or configured to match it. However, an XSD describing `SubmitPaymentRequest` **does not specify** that SOAP requests require signatures, encryption, or timestamps.

### 21.1. XSD Describing Payment Data

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    targetNamespace="urn:example:payments:v1"
    xmlns:pay="urn:example:payments:v1"
    elementFormDefault="qualified">

  <xs:element name="SubmitPaymentRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="clientRequestId" type="xs:string"/>
        <xs:element name="accountId" type="xs:string"/>
        <xs:element name="amount" type="xs:decimal"/>
        <xs:element name="currency" type="xs:string"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="SubmitPaymentResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="paymentId" type="xs:string"/>
        <xs:element name="status" type="xs:string"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
```

This XSD **omits full business facets** such as positive amount constraints, ISO currency codes, or ID patterns—those belong in the real contract. `xs:decimal` should map to `BigDecimal` in JAXB; never convert money to `double`.

### 21.2. WSDL Binding Declaring SOAPAction and Endpoint

```xml
<!-- Illustrative snippet; not a complete WSDL. -->
<wsdl:binding
    name="PaymentsSoap11Binding"
    type="tns:PaymentsPortType">
  <soap:binding
      style="document"
      transport="http://schemas.xmlsoap.org/soap/http"/>
  <wsdl:operation name="SubmitPayment">
    <soap:operation
        soapAction="urn:example:payments:v1:SubmitPayment"/>
    <wsdl:input><soap:body use="literal"/></wsdl:input>
    <wsdl:output><soap:body use="literal"/></wsdl:output>
  </wsdl:operation>
</wsdl:binding>
```

Here `wsdl` is the WSDL 1.1 namespace, `soap` is `http://schemas.xmlsoap.org/wsdl/soap/`, and `tns` is the WSDL's target namespace.

This WSDL binding establishes the **SOAP version/binding and transport action**, yet a SOAP request does not automatically carry `wsse:Security` merely by conforming to the WSDL. Security requirements are typically specified separately via **WS-SecurityPolicy** or a documented integration agreement.

### 21.3. Security Policy Translated into Test Conditions

Example security profile requirements:

```text
Operation: SubmitPayment
SOAP: 1.1 document/literal
Client request:
  Timestamp required
  XML Signature required
  Signed SOAP Body and Timestamp
  X.509 signer certificate must belong to registered partner identity
  Reject expired/not-yet-valid timestamp/cert
Response:
  Timestamp + XML Signature required
  Signer must belong to registered server identity
Transport:
  HTTPS with server certificate validation
  mTLS only if partner policy requires it
```

These lines form an **illustrative profile**, not a formal WS-SecurityPolicy XML document. For real implementations, extract exact assertions and algorithms from the official policy: algorithm suite, signed parts, token references, timestamp/nonce rules, encryption requirements, and trust/identity binding.

**A WSS4J configuration can produce a valid signature that still violates the partner's policy** due to differences in signed elements, action order, `KeyIdentifier`, algorithms, or certificate identity. Interop testing with an independent client catches these mismatches.

### 21.4. Never Let the SOAP KeyStore Dictate Payment Authorization

Suppose two clients hold trusted certificates from the same CA, yet only Client A is allowed to call `SubmitPayment` for Tenant A's account. **A valid signature from Client B does not authorize Client B to pay on A's behalf.**

Right flow:

```mermaid
flowchart TD
    A["SOAP request"] --> B["Safe parser + WS-Security verify"]
    B --> C["Signer certificate/trust/identity mapping"]
    C --> D["XSD/schema and request validation"]
    D --> E["Partner/tenant/account authorization"]
    E --> F["Idempotency + domain service"]
    F --> G["Signed SOAP response"]
```

Exact ordering inside a framework may vary, yet **never execute side effects** before mandatory verification steps succeed. Likewise, the XML parser must be hardened at ingress because malicious XML can be parsed **before** the WS-Security interceptor runs.

## 22. Layered Diagnosis of `CryptoFactoryBean` and WSS4J Errors

| Symptom | Common Cause Area | Where to Inspect |
|---|---|---|
| `ClassNotFoundException` for WSS4J2 classes | Missing dependency or version mismatch | Spring-WS/WSS4J compatibility and packages |
| `CryptoFactoryBean` not found | Confusing legacy `wss4j` with `wss4j2` | Check active artifacts/APIs |
| `Crypto` bean not injected | Confusing `FactoryBean` with product, or wrong qualifier | `@Bean` name, `@Qualifier`, context wiring |
| `FileNotFoundException` for keystore | Wrong `Resource` / secret unmounted | Mount path, permissions, startup config |
| `IOException` loading PKCS#12 | Wrong store password, corrupt file, type/provider mismatch | Keystore type, password, file integrity |
| `UnrecoverableKeyException` | Wrong key entry password | Compare store password vs private key password |
| Alias not found | `securementUsername` differs from real alias | `keytool -list` on safe/test store |
| Alias is `trustedCertEntry` | No private key for signing | Use `PrivateKeyEntry` for signing/decryption |
| Verification truststore used for signing | Holds public certs only | Separate `Crypto` per role |
| Server rejects signed certificate | Cert outside trust anchor/pinning policy | Truststore, chain, signer identity |
| Signature generated yet server reports invalid | Signed parts, canonicalization, transforms, action order | WSS4J config and captured XML references |
| Signed response yet client fails | Client lacks partner signer trust or response misses required actions | `validationSignatureCrypto`, timestamp, trust |
| Signature mathematically valid yet business rejects | Partner/tenant/account authorization failure | Signer identity mapping and domain ACL |
| `CertificateExpiredException` | Cert past `NotAfter` | Certificate inventory, rotation/overlap |
| `CertificateNotYetValidException` | Clock skew / cert `NotBefore` | Clock sync and validity dates |
| Timestamp expired/future | Skew/TTL mismatch with policy | NTP, timestamp settings, signed timestamp |
| Encrypted yet server cannot decrypt | Wrong recipient cert or missing private key | Encryption alias / recipient decryption `Crypto` |
| `Encrypt` action breaks profile | Action order / encryption config | WSS4J supported actions / WS-SecurityPolicy |
| `wsse:Security` missing | Interceptor not wired into chain | Client `setInterceptors` / server `WsConfigurer` |
| `wsse:Security` present yet incomplete | Body/Timestamp unsigned, wrong `KeyIdentifier` | Signed references, BSP compliance, policy |
| XML Signature invalidated after XSLT | Transform ran after securement | Interceptor/callback ordering; sign last |
| SOAP Fault leaks file path | Exception resolver prints raw errors | Generic security Fault and redacted logs |
| `SSLHandshakeException` | TLS trust/mTLS failure | JSSE `SSLContext`, hostname, cert chain |
| SOAP Fault `FailedCheck` after HTTPS succeeds | WS-Security `Crypto`/trust/signature failure | Do not confuse TLS trust with WSS4J trust |
| MTOM attachment altered while Body signature passes | Attachments not signed per policy | Attachment Signature/Encryption profile |
| Fails only under concurrent requests | Interceptor/alias mutated per call | Immutable profiles, concurrency tests |
| Fails after certificate rotation | Missing trust overlap, stale alias, un-reloaded `Crypto` | v1/v2 plan and rolling deployment |
| HSM/token unavailable | PKCS#11 provider/session/permissions | HSM diagnostics without leaking PINs/keys |

### 22.1. Six-Step Debugging Workflow

1. **Verify contract/policy:** SOAP version, actions, XSD, WS-SecurityPolicy, signed parts, and algorithms.
2. **Verify key material:** path, store type, alias, entry type, cert chain, expiry, and secret injection.
3. **Verify `Crypto` bean:** bean initializes cleanly with right provider/role, truststore holds expected partner.
4. **Verify interceptor chain:** securement runs outbound; validation runs inbound; no endpoint bypasses the interceptor.
5. **Verify on-wire message:** `wsse:Security`, timestamp, signature references, `KeyInfo`/cert token, and encryption parts.
6. **Verify failure semantics:** unsigned/tampered/untrusted messages are rejected with no business side effects and no secret leakage.

Never start by disabling `validationActions` or trust checks. Turning off checks just to "make SOAP succeed" removes your primary security barrier.

### 22.2. Error Codes Must Be Categorized Without Logging Raw Private Details

Classify security failures into safe metadata, e.g.:

```text
category=WS_SECURITY_REJECTED
operation=submit-payment
partnerAlias=partner-a
correlation=integration-test-1001
```

Never log:

```text
key-store password
private key PEM/DER
UsernameToken password
raw SOAP Header containing tokens
full keystore filesystem path if restricted
unredacted certificate subject / identity when sensitive
```

SOAP Faults should use contract-compliant fault codes and safe public descriptions; never expose provider stack traces, secret mount details, or private certificate chains.

## 23. Operating Crypto in Enterprise Environments

### 23.1. Secret Injection and Permissions

A production application must:

- Mount secrets with least-privilege permissions so only the application process can read them.
- Never commit keystores containing private keys to Git or public artifacts.
- Never pass passwords via command-line arguments visible in process listings.
- Restrict secret manager access and audit every retrieval.
- Isolate staging, test, and production profiles; never share private keys across them.
- Define recovery procedures if a signing key is lost and revocation procedures if compromised.

For file-mounted keystores, check **owner/permission/read-only policies**. If container orchestration swaps files via symlinks during rotation, verify how `Crypto`/providers load and reload files so partially written files are never read.

### 23.2. Health Checks and Fail-Closed Behavior

A health indicator can verify:

- Signing `Crypto` is initialized and the alias exists.
- Certificates are unexpired and within SLA rotation lead time.
- Trust material contains expected signers.
- HSM provider is available when required.

**Never expose raw secrets or certificate chains on a public health endpoint.** A service must not report "READY" if a private key required for signing requests is unreadable or a required truststore is empty.

### 23.3. Useful Metrics

| Metric | Purpose |
|---|---|
| `soap_ws_security_validation_failure_total{reason}` | Track signature/trust/timestamp failures |
| `soap_ws_security_securement_failure_total{type}` | Detect signing/encryption errors |
| `soap_certificate_days_until_expiry{profile}` | Alert on certificate lifecycle |
| `soap_signature_latency_seconds{operation}` | Measure XML signing overhead |
| `soap_decryption_latency_seconds{profile}` | Measure encryption overhead |
| `soap_crypto_provider_unavailable_total` | Track HSM/keystore/provider outages |
| `soap_outbound_request_total{partner,operation}` | Request and error rates per integration |

**Metric labels must have bounded cardinality.** Never put full certificate subjects, request bodies, passwords, arbitrary MessageIDs, or raw provider errors into labels.

### 23.4. Backup and Disaster Recovery

Keystores containing private keys should not exist solely on a single host:

- If using filesystem/Vault, maintain encrypted backups and test restores per policy.
- If using an HSM, follow the vendor's backup/quorum/replication procedures.
- Maintain runbooks for key loss, revocation, certificate replacement, and partner notification.
- Periodically rehearse rotation and recovery in isolated environments.

However, **do not indiscriminately back up private keys** to uncontrolled object storage just for easy restores. Key-protection policies may require non-exportable HSM keys and key-replacement procedures instead of exported backups.

### 23.5. Logging and SOAP User Privacy

A SOAP payment message may contain account numbers, customer IDs, and transaction data. **Never enable raw SOAP message tracing in production** as routine debugging; it captures both sensitive payloads and security tokens.

When diagnosing signatures:

- Use synthetic signed fixtures in a test environment.
- Log approved error categories, signer profile aliases, and algorithm metadata.
- Inspect signed XML reference paths without dumping payload data.
- Mask/redact tokens, PII, and private material.
- Enforce log/trace retention and access controls.

### 23.6. Performance and Concurrency

XML Signature typically requires canonicalizing, hashing, and signing XML nodes. XML Encryption adds symmetric and asymmetric operations; for large SOAP messages or MTOM attachments, the cost can be substantial.

Measure:

- p50/p95/p99 latency for signing and verification.
- CPU/heap/GC under high concurrent SOAP traffic.
- Latency fetching private keys from an HSM.
- Max in-flight calls and thread-pool saturation.
- Failure rates when an HSM/token bottlenecks or exhausts sessions.

`CryptoFactoryBean` returning a shared `Crypto` bean does not imply every implementation, provider, or HSM client is **thread-safe** under your usage pattern. Check provider contracts and run real concurrency tests; avoid mutable aliases/passwords on shared interceptors.

## 24. Pre-Production Checklist for `CryptoFactoryBean` and WSS4J

### Contract and Dependencies

- [ ] XSD/WSDL valid; operations, `SOAPAction`, namespaces, and SOAP version locked down.
- [ ] WS-SecurityPolicy defines exact actions, signed parts, algorithms, and token references.
- [ ] Spring-WS, Spring Framework, WSS4J, JAXB, and SAAJ versions are compatible.
- [ ] Using `wss4j2` `CryptoFactoryBean`/`Wss4jSecurityInterceptor`, not mixing legacy WSS4J1 APIs.
- [ ] SOAP Body has the right QName/schema; signing/encryption does not mask contract bugs.

### Keystore and Crypto

- [ ] Signing store holds a `PrivateKeyEntry` at the target alias, not merely a `trustedCertEntry`.
- [ ] Certificate chain, validity, KeyUsage, and identity match the profile.
- [ ] Store type JKS/PKCS#12/provider explicitly configured and verified.
- [ ] Store password, key password, and callback usage separated where required by policy.
- [ ] Secrets sourced from a vault/secure runtime, absent from repositories and logs.
- [ ] Verification `Crypto` uses trust anchors scoped to the **right partner**.
- [ ] Self-asserted certificates inside SOAP Headers are never trusted without trust validation.
- [ ] Encryption `Crypto` holds the right recipient public certificate; decryption `Crypto` holds the right private key.
- [ ] Revocation, pinning, and chain policies defined; never assumed "secure by default".
- [ ] `Crypto` initialization failures never fall back to insecure modes.

### Spring-WS Interceptors and Messages

- [ ] `Wss4jSecurityInterceptor` is actively wired into the client and/or server chains requiring protection.
- [ ] `securementActions`/`validationActions` match request–response directions.
- [ ] Private key alias and password callback are accurate; interceptor never mutated per call.
- [ ] Timestamp, signature, encryption, and key identifiers match policy.
- [ ] Signatures cover SOAP Body and required headers; duplicate IDs and wrapping tested.
- [ ] When using WS-Addressing, `wsa:Action`/`To` coverage matches policy.
- [ ] XML parser, JAXB, XSD validation, and XSLT are hardened.
- [ ] No interceptor/XSLT alters signed XML after securement or before verification against policy.
- [ ] Error-path SOAP Faults are safe and omit raw keystore paths, passwords, and tokens.

### Transport, Rotation, and Operations

- [ ] HTTPS/mTLS configured **separately** from WSS4J `Crypto`, with hostname verification and trust checks.
- [ ] Certificate inventory and expiry alerts have owners, SLAs, and runbooks.
- [ ] Rotation plan covers v1/v2 trust overlap, cutoff, revocation, and old key cleanup.
- [ ] Never assume swapping a file on disk auto-reloads live `Crypto` instances.
- [ ] Regression tests cover signing, verification, encryption, decryption, and policy mismatches.
- [ ] Negative tests cover unknown cert, expired cert, wrong alias, tampered signed data, and replay.
- [ ] HTTP/TLS tests run against an independent partner stack plus concurrency tests.
- [ ] Failures monitored by category without dumping raw SOAP messages or private material.

## 25. Hands-On Exercises

### Exercise 1 — Identify the Four Material Types

Given these test files:

```text
client-signing-test.p12
client-public-test.pem
server-trust-test.p12
server-decryption-test.p12
```

Determine:

1. Which file may hold the **client's private key** to sign requests?
2. Which file should hold **only the client's public certificate** shared with the server?
3. Which store does the server use to **verify the client's signature**?
4. Which store holds the **server's private key** to decrypt requests encrypted for the server?
5. Why does a public certificate inside a SOAP Header not establish trust on its own?

Draw a bidirectional request/response diagram and assign each `Crypto` role accordingly.

### Exercise 2 — Configure Two `CryptoFactoryBean` Beans in Spring

Using PKCS#12 test fixtures, configure:

```text
@Bean("clientSigningCrypto") -> client's private key/cert
@Bean("partnerVerificationCrypto") -> trusted partner cert/CA
```

Requirements:

- Load store paths and passwords via test profile/secret injection.
- Never hard-code passwords in source code.
- Inject both `Crypto` beans using `@Qualifier`.
- Run context tests failing on wrong store file, wrong password, or wrong store type.
- Run `keytool -list` to verify aliases and entry types.
- Explain why each `Crypto` has a separate trust/key role.

### Exercise 3 — Sign SOAP Requests and Verify Responses

Configure a `WebServiceTemplate` with `Jaxb2Marshaller`, `SaajSoapMessageFactory`, and `Wss4jSecurityInterceptor`:

```text
Outbound actions: Timestamp Signature
Outbound Crypto:  clientSigningCrypto
Outbound alias:   outbound-client-v1

Inbound actions:  Timestamp Signature
Inbound Crypto:   partnerVerificationCrypto
```

Send a `SubmitPaymentRequest` from the sample XSD to a SOAP test server:

1. Verify `wsse:Security` is present.
2. Verify Body and Timestamp are signed per policy.
3. Server verifies the signer is in its truststore.
4. Server signs the response with the server's key.
5. Client unmarshals the response only after WSS4J validation passes.

Do not use an unsigned XML response fixture when the client requires `Signature`. Use a test peer capable of signing responses or an appropriately generated signed fixture.

### Exercise 4 — Signature Tamper Testing

Create a **valid, signed** SOAP message using test keys, then test each modification in an isolated environment:

- Change `amount` in the SOAP Body while keeping `SignatureValue` intact.
- Change `clientRequestId` inside a signed node.
- Change `wsa:Action` after signing when policy requires signing the action.
- Remove or alter the signed `wsu:Timestamp`.
- Duplicate the XML ID of a signed node or add another node with the same QName outside the signed region.

Assertions:

1. The message is rejected or handled safely per policy.
2. No business side effects occur prior to security validation.
3. The SOAP Fault leaks no raw exceptions or provider stack traces.
4. Tests verify the **exact signed references**, not merely the presence of a `ds:Signature` tag.

### Exercise 5 — SOAP Encryption and Decryption

Partner requires Body encryption:

1. Generate a test server public certificate and test server private key.
2. Configure client `Crypto` with the **server's public certificate** for encryption.
3. Configure server decryption `Crypto` with the **server's private key**.
4. Verify the server decrypts the message into the expected JAXB payload.
5. Switch the encryption recipient alias to a mismatched cert and confirm the server rejects it.
6. Check action ordering against WS-SecurityPolicy; never reorder signing/encryption arbitrarily.

Explain the difference between an **outbound signing private key** and an **inbound decryption private key** in the same application.

### Exercise 6 — Distinguishing TLS from WS-Security

Stand up an HTTPS test server with a test certificate, then run four cases:

| TLS | SOAP Signature | Expected |
|---|---|---|
| Valid | Valid, trusted signer | Passes if other policies match |
| Valid | No signature | Rejected if WS-Security is required |
| Valid | Mathematically valid signature, untrusted signer | Rejected |
| Untrusted TLS certificate | Valid SOAP signature | TLS connection rejected before SOAP |

Summarize why `javax.net.ssl.trustStore` does not replace `validationSignatureCrypto` and vice versa.

### Exercise 7 — Zero-Downtime Certificate Rotation

Suppose the client signs with `outbound-client-v1`, expiring in 20 days. Design a plan:

1. Generate `outbound-client-v2` with a new key pair.
2. Receiver trusts the new certificate before the client shifts traffic.
3. Configure two immutable profiles and a rolling/canary deployment.
4. Monitor verification rates, signer fingerprints, and SOAP Faults.
5. Shift 100% of traffic to v2.
6. After cutoff, retire v1, update the inventory, and revoke per policy.

Distinguish rotating a **signing certificate**, a **verification truststore**, and an **encryption recipient certificate**. For encryption, account for backlogged messages still needing the old private key for decryption.

### Exercise 8 — Separating Multiple Partners to Prevent Trust Confusion

An application calls partners A and B, both holding valid certificates from the same CA. Prove:

- Requests from A are processed only under A's endpoint/profile.
- B's certificate cannot authenticate requests on A's behalf.
- `securementUsername` is never mutated on a singleton interceptor during concurrent requests.
- Domain authorization still checks tenant and account after signature validation.
- Truststores/profiles have independent owners and rotation policies.

Design a negative test where signer B invokes an operation restricted to A.

### Exercise 9 — Symptom-Based Troubleshooting

A SOAP client encounters these errors one by one:

```text
1. UnrecoverableKeyException
2. Signature invalid
3. SSLHandshakeException
4. SOAP security Fault: timestamp expired
5. Cannot find certificate for alias
```

For each error, identify:

- Failing layer: keystore, XML signature, TLS, timestamp, or alias.
- First configuration setting to inspect.
- Independent test proving root cause.
- Details safe to log vs details that must be masked.
- Whether retrying is safe, and under what conditions.

Never fix these by disabling TLS verification or `validationActions`.

### Exercise 10 — From XSD to Security Contract Testing

Build a `SubmitPaymentRequest` XSD similar to section 21 and a SOAP 1.1 document/literal WSDL with a defined `soapAction`. Then:

1. Generate JAXB request/response classes.
2. Configure a Spring-WS client, endpoint, and test `CryptoFactoryBean`s.
3. Publish a security profile requiring Timestamp + Signature and a signed Body.
4. Send a valid request; verify XML Body schema and WSS4J verification.
5. Send an XSD-invalid request with a valid signature: must fail **contract validation**.
6. Send an XSD-valid request with an untrusted signer: must fail **security validation**.
7. Send a request from a trusted signer lacking payment permission: must fail **authorization**.
8. Run timeout/retry tests checking `clientRequestId`/idempotency, distinct from `wsu:Timestamp`.

The goal is to prove **XSD/WSDL, WS-Security, and business authorization** are three distinct validation layers, all mandatory for sensitive SOAP operations.

## 26. Summary

**`CryptoFactoryBean` lets Spring-WS build and manage an Apache WSS4J `Crypto` bean from keystore/provider configuration.** `Crypto` provides key/certificate retrieval and trust checks, while `Wss4jSecurityInterceptor` orchestrates **outbound securement** and **inbound validation** per the WS-Security actions agreed with your partner.

The central principle is **matching the right key to the right direction and purpose**: your private key signs outbound or decrypts inbound; a partner's public certificate verifies signatures or encrypts outbound—yet **signature verification must be paired with trust and identity policies**, not mere math checks. Signing aliases, key passwords, `KeyStore` types, certificate chains, and truststores are operational details that must be tested, never guessed.

**TLS/mTLS and WS-Security are two distinct layers.** HTTPS secures the transport connection; XML Signature/Encryption secures designated SOAP message parts per policy. XSD/WSDL still governs the XML contract, JAXB marshals payloads, endpoints/services enforce validation and authorization, and SOAP Faults must expose only safe error details. Never sign and let XSLT mutate content afterward, never trust a certificate merely because it sits in the SOAP Header, and never treat a timestamp as an idempotency key.

A resilient enterprise integration further requires **overlapping certificate rotation, secret management, expiry monitoring, fail-closed configs, tamper tests, untrusted-signer tests, secret-safe SOAP Faults, interop testing, and concurrency tests**. Once verified against real Spring-WS/WSS4J behavior, `CryptoFactoryBean` becomes a well-controlled component within the SOAP service's trust boundary rather than just file-loading boilerplate.
