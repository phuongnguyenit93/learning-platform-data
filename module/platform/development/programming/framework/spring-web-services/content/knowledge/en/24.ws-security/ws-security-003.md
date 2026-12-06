# Wss4jSecurityInterceptor and Apache WSS4J Integration

A SOAP endpoint built cleanly against an **XSD/WSDL** contract is still not secure simply because it runs over HTTPS. In enterprise integrations, requests may traverse gateways, ESBs, message queues, or multiple SOAP intermediaries. A service often needs to know **who signed the message, which parts of the SOAP Body/Header were actually signed, what content was encrypted, whether the timestamp is still valid, and whether a message has already been replayed**. These **SOAP message-level** requirements are addressed by **WS-Security**.

In **Spring Web Services (Spring-WS)**, `Wss4jSecurityInterceptor` integrates **Apache WSS4J** to secure outbound SOAP messages and validate inbound SOAP messages. It serves as an interceptor for both **Spring-WS endpoints** and **SOAP clients**. Proper configuration goes well beyond `securementActions="Signature"` or `validationActions="UsernameToken"`; it requires coordinating keystores/truststores, callback handlers, algorithms, signed-parts policies, replay protection, processing order, and interoperability tests.

This lesson belongs to the **WS-Security** chapter of the **SPRING_WEB_SERVICES** module, where we build **contract-first** SOAP services with XSD/WSDL, JAXB binding, endpoints and SOAP clients, SOAP Faults, interceptors, XML security, WS-Security, certificates, and compatibility testing. It focuses on **architecture, configuration, and integrating `Wss4jSecurityInterceptor` with Apache WSS4J**, while establishing clear boundaries between SOAP security, TLS/mTLS, schema validation, and business authorization.

## 1. Four Questions Before Configuring WS-Security

Every SOAP protection policy should answer:

1. **Authentication:** Who is the sending principal? Does identity come from a `UsernameToken`, an X.509 certificate/signature, SAML, or another trusted mechanism?
2. **Integrity:** Which exact XML elements must be signed? The SOAP Body, Timestamp, `wsa:Action`, `wsa:To`, tenant identifiers, or attachments?
3. **Confidentiality:** Which data must be encrypted, who holds the decryption private key, and which algorithms do both sides support?
4. **Replay protection:** Where are timestamps, nonces, message IDs, replay caches, and business idempotency enforced?

A SOAP request may carry `wsse:Security` yet **must still be rejected** if the password is wrong, the signature is untrusted, signed parts are incomplete, the timestamp is expired, or the token was reused. Conversely, a SOAP request with a schema-valid Body **is not automatically an authenticated message**.

| Mechanism | Layer | Primary guarantee | Does NOT automatically guarantee |
| --- | --- | --- | --- |
| TLS/HTTPS | Transport | Channel confidentiality and server auth when certificate is verified properly | Signed SOAP messages across intermediaries |
| mTLS | Transport | Client certificate in TLS handshake | Signed SOAP Body/Header or caller business permission |
| `UsernameToken` | SOAP Header | Proves shared secret per WS-Security profile/policy | Resource access permission or Body encryption |
| XML Digital Signature | SOAP/XML | Integrity and signer identity **over signed nodes** | Other nodes or MIME parts outside the signature |
| XML Encryption | SOAP/XML | Confidentiality for encrypted parts | Sender authorization or replay protection |
| `wsu:Timestamp` + replay cache | WS-Security processing | Limits stale/duplicate messages per policy | Exactly-once execution or business idempotency |
| XSD/JAXB validation | Application contract | XML types and structure conform to contract | Valid signature or token |
| Authorization | Domain/application | Principal has permission for operation/resource | Signature validity if unverified |

**Principle:** a security check is only meaningful for **the data actually consumed by the service**, not merely because a SOAP Header contains a plausible-looking string.

## 2. WS-Security Header in a SOAP Message

An illustrative **SOAP 1.1** example showing placement of UsernameToken and Timestamp. The password/digest values below are **invalid placeholders**—never use them to send real requests:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"
    xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd"
    xmlns:ord="urn:example:orders:v1">
  <soapenv:Header>
    <wsse:Security soapenv:mustUnderstand="1">
      <wsu:Timestamp wsu:Id="TS-1">
        <wsu:Created>2026-11-27T02:00:00Z</wsu:Created>
        <wsu:Expires>2026-11-27T02:05:00Z</wsu:Expires>
      </wsu:Timestamp>
      <wsse:UsernameToken wsu:Id="UT-1">
        <wsse:Username>partner-a</wsse:Username>
        <wsse:Password
            Type="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-username-token-profile-1.0#PasswordDigest">PLACEHOLDER</wsse:Password>
        <wsse:Nonce>PLACEHOLDER</wsse:Nonce>
        <wsu:Created>2026-11-27T02:00:00Z</wsu:Created>
      </wsse:UsernameToken>
    </wsse:Security>
  </soapenv:Header>
  <soapenv:Body>
    <ord:GetOrderRequest>
      <ord:orderId>ORD-1024</ord:orderId>
    </ord:GetOrderRequest>
  </soapenv:Body>
</soapenv:Envelope>
~~~

**Notes:**

- `wsse:Security` lives in the **SOAP Header**; business payload remains inside the **SOAP Body**.
- `wsu:Timestamp` and `wsse:UsernameToken` are distinct elements with distinct semantics; the `Created` timestamp inside UsernameToken does not replace Timestamp constraints.
- `mustUnderstand` is a SOAP processing rule, **not proof of authentication**.
- With X.509 signatures, the Header may also contain `ds:Signature`, `wsse:BinarySecurityToken`, and references. With encryption, `xenc:EncryptedData`/`EncryptedKey` may appear per profile.
- XML prefixes may vary (`wsse` vs. `sec`), but **namespace URIs and QNames** must match.

The example request above cannot pass validation merely because its XML is well-formed: the digest/nonce are placeholders, the timestamp may be expired, and the token is unverified. That is precisely what `Wss4jSecurityInterceptor` must verify at runtime.

## 3. Architecture of Integrating Spring-WS with Apache WSS4J

~~~mermaid
flowchart TD
    A["SOAP client<br/>WebServiceTemplate"] --> C["ClientInterceptor<br/>Wss4jSecurityInterceptor"]
    C --> D["SAAJ SOAP message<br/>outbound security"]
    D --> T["HTTP sender / TLS / mTLS"]
    T --> G["Gateway / intermediary"]
    G --> P["MessageDispatcherServlet<br/>XML parsing"]
    P --> M["EndpointMapping / interceptor chain"]
    M --> I["EndpointInterceptor<br/>Wss4jSecurityInterceptor"]
    I --> V{"WSS4J validation OK?"}
    V -->|No| F["Security SOAP Fault / rejection"]
    V -->|Yes| X["XSD / JAXB / authorization"]
    X --> E["@Endpoint and domain service"]
    E --> R["SOAP response / Fault"]
    R --> O["WSS4J outbound securement"]
    O --> T2["HTTP response"]
~~~

The diagram depicts **responsibility relationships**, without promising that every physical callback follows one linear path. The SOAP/XML parser must read the Header before WSS4J processes it. Endpoint mapping may occur prior to endpoint-bound interceptors; therefore, you must protect the parser, transport, routing, and requests that match no endpoint.

`Wss4jSecurityInterceptor` lives in package:

~~~java
org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor
~~~

This is the **Apache WSS4J 2.x** integration, and the class implements both `EndpointInterceptor` and `ClientInterceptor`. In Spring-WS 4.x, XML-related Javax/Jakarta APIs must stay aligned with the active Spring Framework/JAXB/SAAJ runtime. **Do not grab a class from the old `wss4j` package of a legacy Spring-WS project and rename it arbitrarily**; verify dependencies and version-specific Javadocs.

### 3.1. What Does WSS4J Do Underneath?

Apache WSS4J provides the core WS-Security processing components:

| Apache WSS4J component | Role |
| --- | --- |
| `WSSecurityEngine` | Processes/validates WS-Security on the SOAP DOM |
| WS-Security actions | Constructs UsernameToken, Timestamp, Signature, Encryption or validates them |
| `Crypto` | Works with certificates, trust material, and private keys |
| `CallbackHandler` | Supplies/looks up secrets, passwords, or handles policy callbacks |
| `WSPasswordCallback` | Password callback for UsernameToken, signing, or decryption depending on context |
| `ReplayCache` | Detects nonce/timestamp/signature replays per configuration |
| `WSSConfig`/processors/validators | Policies/algorithms and security token processing behavior |

Spring-WS handles **registering and coordinating the interceptor**; WSS4J performs the cryptographic and WS-Security standard operations. The integration still needs an application **principal-resolution and authorization layer**: a valid signature does not guarantee permission to call `CancelOrder`.

### 3.2. Inbound Differs from Outbound

| Interceptor role | Incoming SOAP | Outgoing SOAP |
| --- | --- | --- |
| **At SOAP server** | `validationActions`: validates **request** | `securementActions`: secures **response** |
| **At SOAP client** | `validationActions`: validates **response** | `securementActions`: secures **request** |

For instance, a server may require requests to carry Timestamp and signature while responses carry Timestamp and the **server's** signature. Both sides must configure **symmetric inbound/outbound pairs per contract**; never share a single bean across client and server when trust material, aliases, and policies differ.

## 4. SecurementActions and ValidationActions

The two primary properties:

~~~java
interceptor.setSecurementActions("Timestamp Signature");
interceptor.setValidationActions("Timestamp Signature");
~~~

Actions are **space-separated strings**. They are neither Java annotation names nor XPath expressions. The WSS4J action list documented by Spring-WS 4.1.4:

| Action | Outbound `securementActions` | Inbound `validationActions` |
| --- | --- | --- |
| `UsernameToken` | Creates username/password token | Validates UsernameToken |
| `UsernameTokenSignature` | Creates UsernameToken and signature per secret-key profile | Not used as a validation action of the same name |
| `Timestamp` | Adds `wsu:Timestamp` | Validates timestamp |
| `Signature` | Signs message/parts per configuration | Verifies XML Signature |
| `Encrypt` | Encrypts message/parts per configuration | Decrypts message |
| `NoSecurity` | Creates no SOAP security | Requires no WS-Security action |

**Action ordering matters:** WSS4J validates the order of security actions inbound according to validation configuration and strict action checking. `"Timestamp Signature Encrypt"` is not arbitrarily interchangeable with `"Encrypt Signature Timestamp"`. Design the order around **policy and the actual XML on the wire**, especially when combining signing and encryption; test against an independent partner.

### 4.1. Do Not Treat the Action List as a Complete Policy

`validationActions="Signature"` checks that **a valid Signature action occurred**; the action string alone does not specify:

- Which SOAP Body and Headers are **required** to be signed.
- Which partner identity the certificate chain belongs to, or which trust anchors are allowed.
- Which UsernameToken maps to the calling principal or tenant.
- Whether the signature covers **the exact node consumed by the endpoint/JAXB**.
- Whether `ReplyTo/FaultTo` callbacks fall within the required protection scope.

Therefore, **signed-parts coverage, X.509 trust, authorization, and message invariants** must be explicitly defined, verified with appropriate configuration/validators, and backed by negative tests. Never treat "passing `Signature`" as sufficient on its own.

## 5. Dependencies and Version Alignment

Illustrative Maven dependencies in a project with compatible Spring Boot/Spring dependency management:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.ws</groupId>
        <artifactId>spring-ws-core</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.ws</groupId>
        <artifactId>spring-ws-security</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.ws</groupId>
        <artifactId>spring-ws-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

This is **not a complete POM**; Spring-WS/WSS4J/SAAJ/JAXB dependencies and optional dependencies such as SAML/OpenSAML must be resolved via your chosen dependency management. Do not pin WSS4J and HttpClient versions independently of Spring-WS and assume APIs remain compatible.

Common errors from mismatched dependency graphs:

- `NoClassDefFoundError` for `org.apache.wss4j.*`.
- Mixing `org.apache.ws.security.*` (legacy WSS4J) with `org.apache.wss4j.*` (WSS4J 2.x).
- Mixing `javax.xml.soap`/`javax.xml.bind` with `jakarta.xml.soap`/`jakarta.xml.bind`.
- Missing SAAJ implementation or a security provider/algorithm required by policy.
- An XML security, OpenSAML, or cryptography provider library incompatible on the classpath.

During upgrades, inspect the BOM and release notes for **the exact Spring-WS / WSS4J pair**, and re-run signature/encryption interoperability tests. **Never swap XML parser/security libraries just to dodge a Fault without understanding the root cause.**

## 6. Registering Wss4jSecurityInterceptor on the SOAP Server

Example of a server requiring only **UsernameToken + Timestamp** inbound. The `CallbackHandler` below is a separate component that looks up passwords by partner identity (see Section 8):

~~~java
import javax.security.auth.callback.CallbackHandler;
import org.apache.wss4j.common.cache.ReplayCache;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

@Configuration
public class InboundSoapSecurityConfiguration {

    @Bean
    public Wss4jSecurityInterceptor inboundWsSecurity(
            CallbackHandler partnerSecretCallbacks,
            ReplayCache wsSecurityReplayCache) {

        Wss4jSecurityInterceptor interceptor =
                new Wss4jSecurityInterceptor();
        interceptor.setValidationActions("UsernameToken Timestamp");
        interceptor.setValidationCallbackHandler(partnerSecretCallbacks);
        interceptor.setTimestampStrict(true);
        interceptor.setValidationTimeToLive(300);
        interceptor.setFutureTimeToLive(60);
        interceptor.setValidationReplayCache(wsSecurityReplayCache);
        interceptor.setStrictActionChecking(true);
        interceptor.setBspCompliant(true);
        return interceptor;
    }
}
~~~

**Assumptions of this example:** `partnerSecretCallbacks` and `wsSecurityReplayCache` are separately implemented and managed beans with WSS4J-compatible semantics; Spring does not automatically generate both beans in every project. `ReplayCache` should generally be chosen based on **single-instance vs. multi-node server** needs; `setValidationReplayCache` controls detection for replay groups supported by WSS4J.

### 6.1. Attaching the Interceptor to the EndpointInterceptor Chain

~~~java
import java.util.List;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

@Configuration
@EnableWs
public class SoapEndpointConfiguration implements WsConfigurer {
    private final Wss4jSecurityInterceptor inboundWsSecurity;

    public SoapEndpointConfiguration(
            Wss4jSecurityInterceptor inboundWsSecurity) {
        this.inboundWsSecurity = inboundWsSecurity;
    }

    @Override
    public void addInterceptors(
            List<EndpointInterceptor> interceptors) {
        interceptors.add(inboundWsSecurity);
    }
}
~~~

In a Spring-WS application context, `WsConfigurer.addInterceptors(...)` adds the interceptor to the chain of framework-configured endpoint mappings. **Do not create two uncontrolled interceptor chains** through duplicate configuration; verify actual beans, mappings, ordering, and scope.

### 6.2. Limits of Endpoint-Bound Security

An `EndpointInterceptor` is tied to **paths with a matching endpoint mapping**. XML parser errors, SOAP version mismatches, HTTP gateway issues, or requests matching no endpoint can occur **before** the interceptor. Therefore:

- Harden the SOAP/XML parser and enforce request size/depth limits at ingress.
- Enforce TLS, mTLS, and HTTP auth at the appropriate layer when required.
- Do not let sensitive endpoints **fall outside the interceptor chain** due to another mapping/configuration.
- Do not treat `@PayloadRoot`/`@Action` as a substitute for authentication; they are routing only.
- Test both requests **matching no endpoint** and requests with valid SOAP Headers.

## 7. Using Wss4jSecurityInterceptor on the SOAP Client

A Spring-WS client can emit `UsernameToken` and `Timestamp` before sending a request:

~~~java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

@Configuration
public class OutboundSoapSecurityConfiguration {
    @Bean
    public Wss4jSecurityInterceptor outboundWsSecurity(
            @Value("${partner.soap.username}") String username,
            @Value("${partner.soap.password}") String password) {

        Wss4jSecurityInterceptor interceptor =
                new Wss4jSecurityInterceptor();
        interceptor.setSecurementActions("UsernameToken Timestamp");
        interceptor.setSecurementUsername(username);
        interceptor.setSecurementPassword(password);
        interceptor.setSecurementPasswordType("PasswordDigest");
        interceptor.setSecurementUsernameTokenNonce(true);
        interceptor.setSecurementUsernameTokenCreated(true);
        interceptor.setSecurementTimeToLive(300);
        return interceptor;
    }
}
~~~

**Important:** passwords must be injected from **secret management**; never store real passwords in Git, public configs, or logs. `PasswordDigest` is only a UsernameToken representation; **it does not replace TLS** and does not prove the Body is signed. Production integrations may require **Signature/Encrypt** instead of, or in addition to, UsernameToken depending on the partner.

Attach the client interceptor to `WebServiceTemplate`:

~~~java
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.client.support.interceptor.ClientInterceptor;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

WebServiceTemplate template = configuredWebServiceTemplate;
Wss4jSecurityInterceptor security = outboundWsSecurity;
template.setInterceptors(new ClientInterceptor[] {security});
~~~

`configuredWebServiceTemplate` and `outboundWsSecurity` represent pre-built beans, not standalone runnable code. `WebServiceTemplate` must be configured with `SaajSoapMessageFactory`, OXM/JAXB, an HTTP message sender, URI, and appropriate TLS/mTLS. **Securing outbound requests alone does not validate inbound responses**: if the partner signs or encrypts SOAP responses, the client must configure **`validationActions` and appropriate Crypto** to verify them.

### 7.1. Never Reuse One Singleton Interceptor Across Different Partner Policies

~~~text
Partner A: UsernameToken + Timestamp, shared secret A
Partner B: X.509 Signature + Encrypt, private key B, trust B
Partner C: SOAP 1.2, Signature and WS-Addressing signed headers
~~~

These three policies typically require **three separate configurations**. Never repeatedly mutate `setSecurementUsername(...)` or `setValidationSignatureCrypto(...)` on the same interceptor before concurrent requests: that causes **race conditions and identity leakage**. Create dedicated named template/interceptor beans per partner with configuration immutable after initialization.

## 8. UsernameToken, Callback Handlers, and Identity Sources

`UsernameToken` carries a username plus password proof per profile. With `PasswordText`, the password may appear directly in the SOAP Header unless protected by another mechanism; with `PasswordDigest`, the client computes a digest from **nonce/created/password** per profile, yet still requires transport protection, anti-replay, and safe secret storage.

### 8.1. Callback to Look Up Shared Secrets

A Java `CallbackHandler` can service WSS4J callbacks:

~~~java
import java.io.IOException;
import javax.security.auth.callback.Callback;
import javax.security.auth.callback.CallbackHandler;
import javax.security.auth.callback.UnsupportedCallbackException;
import org.apache.wss4j.common.ext.WSPasswordCallback;

public final class PartnerSecretCallbackHandler
        implements CallbackHandler {

    private final PartnerSecretStore secretStore;

    public PartnerSecretCallbackHandler(PartnerSecretStore secretStore) {
        this.secretStore = secretStore;
    }

    @Override
    public void handle(Callback[] callbacks)
            throws IOException, UnsupportedCallbackException {

        for (Callback callback : callbacks) {
            if (!(callback instanceof WSPasswordCallback passwordCallback)) {
                throw new UnsupportedCallbackException(callback);
            }

            String identity = passwordCallback.getIdentifier();
            String secret = secretStore.getActiveSecret(identity);
            if (secret == null) {
                // Do not distinguish "unknown user" from "wrong password"
                // in public responses.
                throw new IOException("Unable to verify SOAP credential");
            }
            passwordCallback.setPassword(secret);
        }
    }
}
~~~

This snippet uses Java 16+ pattern matching `instanceof`. `PartnerSecretStore` is an **application-defined** abstraction looking up secrets by permitted identity, while `WSPasswordCallback` is from WSS4J. This **illustrates the callback flow**, not a full production secret store:

- You may need to distinguish `WSPasswordCallback` usage modes (UsernameToken, private key signing/decryption) and **separate callbacks by purpose**, avoiding sharing one secret across all functions.
- PasswordDigest requires the verifier to compute/check the profile digest; a one-way DB password hash **is not automatically equivalent** to the shared secret WSS4J expects.
- Restrict accepted users/tenants, enforce rotation, and limit abuse/replay.
- Never log `getPassword()`, nonces, raw UsernameTokens, or any secrets.
- For internal users, check integration options with `SpringSecurityPasswordValidationCallbackHandler` and Spring Security principal/authentication contexts.

### 8.2. SimplePasswordValidationCallbackHandler for Test Environments Only

Spring-WS provides `SimplePasswordValidationCallbackHandler` to validate UsernameTokens against an in-memory `Properties` object. Example **strictly for unit/integration tests**:

~~~java
import java.util.Properties;
import org.springframework.ws.soap.security.wss4j2.callback.SimplePasswordValidationCallbackHandler;

SimplePasswordValidationCallbackHandler handler =
        new SimplePasswordValidationCallbackHandler();
Properties fixtureUsers = new Properties();
fixtureUsers.setProperty("test-client", "test-secret-only");
handler.setUsers(fixtureUsers);
~~~

Never ship an in-memory plaintext secret table like this to production. It is useful for proving requests missing UsernameToken or supplying the wrong password are rejected, but **it does not address account lifecycle, MFA, tenants, revocation, phishing, or rate limits**.

### 8.3. Spring Security and Business Permissions

`SpringSecurityPasswordValidationCallbackHandler` can use a `UserDetailsService` to authenticate UsernameTokens and integrate with `SecurityContextHolder` in a compatible request lifecycle. **This does not automatically grant permission to read/cancel all orders**:

~~~text
UsernameToken verified
          ↓
Trusted principal resolved
          ↓
Authorization: can this principal invoke GetOrder?
          ↓
Authorization: can this principal view orderId?
          ↓
XSD/JAXB/business validation and business execution
~~~

Extracting `wsse:Username` directly from XML and trusting it as a principal without verification is a critical flaw. When using message-level X.509, identity may come from the certificate/signature rather than UsernameToken; establish explicit identity-mapping policies.

## 9. Timestamps, Replay Caches, and Idempotency

`Timestamp` helps detect stale messages or invalid future `Created` timestamps. Notable setters in Spring-WS 4.1:

~~~java
interceptor.setValidationActions("Timestamp");
interceptor.setTimestampStrict(true);
interceptor.setValidationTimeToLive(300); // seconds
interceptor.setFutureTimeToLive(60);       // seconds
interceptor.setValidationReplayCache(wsSecurityReplayCache);
~~~

**These values are illustrative**, not default SLAs for every partner. If policy mandates 60 seconds and clocks drift by 70 seconds, arbitrarily raising TTL widens the replay window; synchronize clocks first and bound allowable clock skew.

### 9.1. Why Does a Valid Timestamp Still Need a Replay Cache?

Suppose an attacker intercepts a validly signed SOAP request with a `Timestamp` valid for 5 minutes. If the server checks only signature and time, the request can be replayed repeatedly **within those 5 minutes**. A replay cache stores necessary identifiers (nonces or signed/timestamp message identifiers per WSS4J) to detect duplicate requests.

Spring-WS/WSS4J's `setValidationReplayCache(ReplayCache)` hooks replay detection into UsernameToken nonces and supported timestamp/signature or SAML one-time-use mechanisms. Spring-WS offers `SpringReplayCache` backed by Spring's Cache abstraction.

**In multi-pod/multi-node clusters**, a per-node local cache will not see nonces already redeemed on another node. When cluster-wide replay prevention is required, design a shared cache/backend with appropriate TTL/quota/eviction and failure policies, and test replays across **two different nodes**.

### 9.2. WS-Security Replay Is Not Business Idempotency

Two distinct concepts:

| Protection | Prevents what? | Key/property |
| --- | --- | --- |
| **WS-Security replay detection** | Reuse of message/nonce/signature within the security window | Nonce/timestamp/signature per policy |
| **Business idempotency** | Creating two orders or charging twice from the same intent | Business request ID bound to caller and fingerprint |

When retrying a `PlaceOrder` operation after a timeout, the client may need to generate a **fresh valid WS-Security Timestamp/Nonce/Signature** while **preserving the same business idempotency key**. Never disable replay protection to "fix" rejected retries.

## 10. Crypto, Keystores, Truststores, and Certificate Lifecycles

To **sign/decrypt**, you need material tied to the actor's private key. To **verify signatures / encrypt for a partner**, you need the counterparty's certificate/public key under an explicit trust policy.

| Operation | Primary material | Interceptor property |
| --- | --- | --- |
| Client **signs request** | Client private key + certificate | `securementSignatureCrypto`, signing alias |
| Server **verifies request** | Client public certs/trust anchors | `validationSignatureCrypto` |
| Client **encrypts request for server** | Server public cert | `securementEncryptionCrypto`, recipient alias |
| Server **decrypts request** | Server private key | `validationDecryptionCrypto` and password callback as needed |
| Server **signs response** | Server private key | `securementSignatureCrypto`, signing alias |
| Client **verifies response** | Server public certs/trust anchors | `validationSignatureCrypto` |

**This is SOAP message-level trust/identity**; do not conflate it with HTTP TLS/mTLS keystores/truststores. An application may reuse or separate certificates by design, but lifecycles and key usages must be explicitly approved.

### 10.1. CryptoFactoryBean

Spring-WS provides `org.springframework.ws.soap.security.wss4j2.support.CryptoFactoryBean` to create `org.apache.wss4j.common.crypto.Crypto`.

Example showing how Spring builds Crypto from configured keystores/truststores:

~~~java
import java.io.IOException;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.core.io.Resource;
import org.springframework.ws.soap.security.wss4j2.support.CryptoFactoryBean;

@Bean
public CryptoFactoryBean partnerTrustCrypto(
        @Value("${ws.security.partner-trust-location}") Resource location,
        @Value("${ws.security.partner-trust-password}") String password)
        throws IOException {

    CryptoFactoryBean factory = new CryptoFactoryBean();
    factory.setKeyStoreLocation(location);
    factory.setKeyStorePassword(password);
    return factory;
}
~~~

This bean **produces a WSS4J `Crypto`** used to verify signer trust per policy. This is wiring only, omitting specific keystore files; `ws.security.*` must come from secure configuration. For PKCS#12/JKS or custom providers, specify type/provider and verify runtime compatibility.

**Never commit private keys, truststore passwords, sensitive key aliases, or signing secrets into repositories.** Best practice is to separate trust material from private signing/decryption material operationally, use a secret manager or HSM/KMS when required by policy, and plan certificate rotation.

### 10.2. Server X.509 Signature Validation Example

~~~java
import org.apache.wss4j.common.cache.ReplayCache;
import org.apache.wss4j.common.crypto.Crypto;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

public Wss4jSecurityInterceptor serverSignatureValidation(
        Crypto partnerTrustCrypto,
        ReplayCache replayCache) {

    Wss4jSecurityInterceptor interceptor =
            new Wss4jSecurityInterceptor();
    interceptor.setValidationActions("Timestamp Signature");
    interceptor.setValidationSignatureCrypto(partnerTrustCrypto);
    interceptor.setValidationReplayCache(replayCache);
    interceptor.setTimestampStrict(true);
    interceptor.setValidationTimeToLive(300);
    interceptor.setFutureTimeToLive(60);
    interceptor.setBspCompliant(true);
    interceptor.setStrictActionChecking(true);
    return interceptor;
}
~~~

This snippet shows method configuration, **not a complete production `@Bean`**: register the interceptor in the chain as in Section 6 and construct `Crypto`/`ReplayCache` from trust policy. If the signer truststore contains multiple partners, bind **signer certificate ↔ partner/tenant/operation**: a valid signature under any trusted cert does not prove the signer is allowed to call every operation.

### 10.3. Outbound Signing

With a provisioned private key alias for the signer:

~~~java
import org.apache.wss4j.common.crypto.Crypto;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

public Wss4jSecurityInterceptor clientSignatureSecurement(
        Crypto clientSigningCrypto,
        String signingAlias,
        String privateKeyPassword) {

    Wss4jSecurityInterceptor interceptor =
            new Wss4jSecurityInterceptor();
    interceptor.setSecurementActions("Timestamp Signature");
    interceptor.setSecurementSignatureCrypto(clientSigningCrypto);
    interceptor.setSecurementSignatureUser(signingAlias);
    interceptor.setSecurementPassword(privateKeyPassword);
    interceptor.setSecurementSignatureKeyIdentifier("DirectReference");
    interceptor.setSecurementTimeToLive(300);
    return interceptor;
}
~~~

`DirectReference` references the certificate token per profile; some partners use `IssuerSerial`. Both sides must agree on key identifiers, trust chains, signature/digest algorithms, and signed parts. `setSecurementPassword` here is the **private-key credential**, not necessarily a UsernameToken password. When combining multiple actions/identities, design separate secrets and aliases to prevent ambiguity.

### 10.4. Certificate Trust and Revocation

When verifying signatures, check the **certificate chain**, issuer/subject constraints, effective key usage, validity, chain trust, and identity constraints per policy. Spring-WS 4.1 provides `setValidationSubjectDnConstraints(...)` and `setEnableRevocation(...)` for related settings; CRL/OCSP requirements and offline behavior depend on your PKI/provider setup.

Never assume "cryptographically valid signature" means the cert has not been revoked or the signer is authorized. Explicitly enforce these checks and include negative tests for revoked/expired/wrong signers.

## 11. XML Encryption: Outbound Encrypt, Inbound Encrypt

In Spring-WS action names, **`Encrypt`** means different things by direction:

- In `securementActions`: **encrypt** outgoing XML elements/content.
- In `validationActions`: **decrypt** incoming parts and validate corresponding security structures.

Example of a client encrypting a request for the server using **the server's public cert**:

~~~java
import org.apache.wss4j.common.crypto.Crypto;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

public Wss4jSecurityInterceptor clientEncryption(
        Crypto recipientPublicCrypto,
        String recipientCertificateAlias) {

    Wss4jSecurityInterceptor interceptor =
            new Wss4jSecurityInterceptor();
    interceptor.setSecurementActions("Encrypt");
    interceptor.setSecurementEncryptionCrypto(recipientPublicCrypto);
    interceptor.setSecurementEncryptionUser(recipientCertificateAlias);
    interceptor.setSecurementEncryptionKeyTransportAlgorithm(
            "http://www.w3.org/2001/04/xmlenc#rsa-oaep-mgf1p");
    return interceptor;
}
~~~

**This example chooses RSA-OAEP key transport per profile/interoperability**, without specifying every algorithm, encryption part, or SOAP binding. For real use, select a mutually supported algorithm suite compliant with standards/policy (e.g., strong AES for content), specify element vs. content encryption, recipient certificates, and negative tests.

On the server receiving encrypted messages:

~~~java
import javax.security.auth.callback.CallbackHandler;
import org.apache.wss4j.common.crypto.Crypto;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

public Wss4jSecurityInterceptor serverDecryption(
        Crypto serverPrivateCrypto,
        CallbackHandler privateKeyPasswords) {

    Wss4jSecurityInterceptor interceptor =
            new Wss4jSecurityInterceptor();
    interceptor.setValidationActions("Encrypt");
    interceptor.setValidationDecryptionCrypto(serverPrivateCrypto);
    interceptor.setValidationCallbackHandler(privateKeyPasswords);
    return interceptor;
}
~~~

`validationDecryptionCrypto` needs the private key matching the message recipient; the callback provides the decryption credential when requested by the provider. **Never use a public-only truststore pretending to be a private decryption keystore.**

### 11.1. Never Re-Enable Legacy Algorithms Just to Clear an Error

Spring-WS 4.1/WSS4J disallows **RSA PKCS#1 v1.5 XML Encryption key transport** by default via `setAllowRSA15KeyTransportAlgorithm(false)`. For new partners, prefer RSA-OAEP or a PKI/security-approved alternative. If a legacy party only supports RSA 1.5, treat that as a **risk-bearing compatibility exception**, not a default config to copy.

Similarly, avoid weak signature/digest algorithms, skipping certificate trust checks, or disabling `bspCompliant`. Any exception requires formal risk review, migration deadlines, and negative tests ensuring out-of-policy messages are rejected.

## 12. Signed Parts: A Security Condition More Important Than "Has Signature"

Suppose a SOAP request contains:

~~~xml
<soapenv:Body wsu:Id="body-1"
              xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
              xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd">
    <ord:TransferFundsRequest xmlns:ord="urn:example:payments:v1">
        <!-- Data used by business service -->
    </ord:TransferFundsRequest>
</soapenv:Body>
~~~

WSS4J can confirm `ds:Signature` is valid, yet business safety holds only if the signature **covers the exact Body node actually consumed by the endpoint/JAXB** as well as SOAP Headers influencing permissions/routing.

### 12.1. Outbound: securementSignatureParts

Spring-WS supports configuring `setSecurementSignatureParts(String)`. By default, WSS4J signs the **SOAP Body**; if the contract requires signing Timestamp or WS-Addressing Headers as well, declare signed parts accurately and inspect the wire message.

Example **explicitly signing only the SOAP 1.1 Body**:

~~~java
interceptor.setSecurementSignatureParts(
        "{}{http://schemas.xmlsoap.org/soap/envelope/}Body");
~~~

WSS4J's signed-part string consists of semicolon-separated entries; syntax follows `{}{namespace}localName` in this API example. For SOAP 1.2, **the Body namespace must change** to `http://www.w3.org/2003/05/soap-envelope`. Never copy a hard-coded SOAP 1.1 namespace into a SOAP 1.2 client.

For a `wsa:Action` Header, the Header namespace is `http://www.w3.org/2005/08/addressing`. If policy requires signing Action, include **that exact Header node** in signed parts. Attaching an `ActionCallback` after the signature is generated can break policy compliance; test interceptor/callback ordering on your actual Spring-WS version.

### 12.2. Inbound: Validating Signature Does Not Prove Coverage

`setValidationActions("Signature")` tells WSS4J to process signatures and check results. Yet checking for the **presence or mathematical validity of a signature** does not satisfy **coverage**.

A thorough verification suite must confirm:

1. **Signer:** which certificate/identity was used, and is it in the trust policy / allowed partner set?
2. **Signed Body:** is the exact SOAP Body consumed by the handler signed?
3. **Signed Headers:** are headers determining operation, destination, principal, tenant, or routing signed/protected?
4. **Reference resolution:** does `ds:Reference URI` resolve to a single unique element without duplicate IDs or pointing to another node?
5. **Transforms/algorithms:** are algorithms and XML canonicalization on the policy allowlist?
6. **Replay:** were timestamp/nonce/signature identity checked against the replay policy?
7. **Authorization:** is the signer permitted to execute **that operation and affect that resource**?

### 12.3. XML Signature Wrapping (XSW)

An XSW attack can preserve a **signed** node while inserting or relocating an **unsigned** node so the SOAP framework consumes the forged node. The security engine reports a valid signature while business logic reads attacker-modified data.

~~~mermaid
flowchart TD
    A["SOAP message with ds:Signature"] --> B["WSS4J verifies signature"]
    B --> C{"Signer and signature valid?"}
    C -->|No| X["Reject"]
    C -->|Yes| D{"Signature covers actual Body/Headers used?"}
    D -->|No| Y["Reject: coverage/XSW risk"]
    D -->|Yes| E{"Principal permitted to call operation?"}
    E -->|No| Z["Reject: authorization"]
    E -->|Yes| F["XSD/JAXB + business validation<br/>only then side effects"]
~~~

**Never "fix" XSW by finding `ds:Signature` via XPath and trusting the message.** Use up-to-date WSS4J, a hardened XML parser, proper ID resolution/coverage checks, explicit signature policies, and negative tests modifying **unsigned nodes**. If the service performs XML transformations before/after verification, guarantee the verified object is the consumed object.

## 13. Combining Signature and Encrypt in the Right Order

Two commonly referenced patterns:

| Pattern | General meaning | Risks/conditions |
| --- | --- | --- |
| **Sign then encrypt** | Sign data, then encrypt sensitive parts | Receiver decrypts before verifying per profile; check signed target |
| **Encrypt then sign** | Encrypt content, then sign the agreed representation | Signature may cover ciphertext; policy must specify verification steps |

**There is no single action string valid for all partners.** Standards/profiles and SOAP stacks determine compatible combinations; ordering in `securementActions` and `validationActions` must match how security elements are constructed/processed. `"Timestamp Signature Encrypt"` and `"Encrypt Signature Timestamp"` **are not equivalent**, and changing order arbitrarily can cause WSS4J rejections.

### 13.1. A Complete Configuration Must Declare Multiple Pieces

~~~text
Outbound policy:
  Timestamp
  Signature: signing identity + Crypto + signed Body/Headers + algorithms
  Encrypt: recipient public key + selected XML parts + algorithms

Inbound policy:
  Validation action ordering
  Trusted signer Crypto + certificate constraints
  Decryption Crypto + private-key callback
  Timestamp validity + ReplayCache
  Signature/ID/coverage checks + BSP
  Principal mapping + authorization
~~~

This is a **configuration checklist**, not production code to copy while skipping steps. Configuring only `setSecurementActions("Signature Encrypt")` without specifying signer, private key, or recipient certificate will fail initialization or fail at send time.

### 13.2. SignatureConfirmation

In certain profiles, the sender wants confirmation in the response that the receiver processed the request's signature. Spring-WS supports `setEnableSignatureConfirmation(true)`.

This feature is tied to **request–response pairs**, requiring both inbound validation and outbound securement/response handling as documented in official specs. **Do not enable it merely because "confirmation" sounds safe**: verify your SOAP exchange pattern, WS-Addressing callbacks, and support on both sides. A response containing `SignatureConfirmation` does not replace a business acknowledgment or transaction commit.

### 13.3. BSP and Algorithms

Spring-WS/WSS4J includes:

~~~java
interceptor.setBspCompliant(true);
interceptor.setAllowRSA15KeyTransportAlgorithm(false);
interceptor.setStrictActionChecking(true);
~~~

These are WSS4J-level policy enforcement options; some are defaults in Spring-WS 4.1, yet **do not rely solely on defaults when compliance is mandated**. BSP filters out messages violating the WS-I Basic Security Profile; it does not replace certificate trust or authorization. Algorithm choices must be reviewed against enterprise security policy and interoperability.

## 14. SOAP Faults and Security Errors in the Interceptor

Security failures are not ordinary business-data validation errors. Spring-WS/WSS4J can throw:

| Category | Exception | Context |
| --- | --- | --- |
| **Inbound validation** | `WsSecurityValidationException` | Invalid UsernameToken, invalid signature, bad timestamp, decryption failed |
| **Outbound securement** | `WsSecuritySecurementException` | Missing private key, misconfigured Crypto/algorithm, unable to sign/encrypt |
| **Business/domain** | Service exceptions | Order not found, caller unauthorized, DB error |
| **HTTP/TLS transport** | I/O or TLS exceptions | Connection failed, proxy error, mTLS handshake failure |
| **XML parser/contract** | Parsing/JAXB/schema exceptions | Malformed XML, request fails XSD |

Per Spring-WS Reference 4.1, security exceptions follow **interceptor-specific handling** and do not necessarily pass through the endpoint's `SoapFaultMappingExceptionResolver`. By default, `handleValidationException` creates a **SOAP 1.1 Client** or **SOAP 1.2 Sender** Fault. `handleSecurementException` typically logs the error and halts message processing.

### 14.1. Illustrative SOAP Fault Response

~~~xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/">
    <soapenv:Body>
        <soapenv:Fault>
            <faultcode>soapenv:Client</faultcode>
            <faultstring>Message does not satisfy security policy</faultstring>
        </soapenv:Fault>
    </soapenv:Body>
</soapenv:Envelope>
~~~

This is a **structural example**, not a guarantee of Spring-WS's exact default Fault text. Never let public messages reveal that "alias signing-key-prod does not exist," "truststore contains CA X," or "user tenant B exists with wrong password."

### 14.2. Failure Branches That May Produce No SOAP Fault

Some failures occur **before SOAP processing**:

- Invalid TLS handshake / mTLS client certificate.
- HTTP reverse proxy rejects request size or returns 502/504.
- XML parser cannot read the Envelope or request is blocked before the dispatcher.
- Server crashes/times out before writing a response.

These failures may return an HTTP error, reset the connection, or time out **with no SOAP Fault**. Clients must not catch every `WebServiceIOException` and force-read a `SoapFault`.

### 14.3. Do Not Let Security Faults Trigger Dangerous Callbacks

If a request carries a non-anonymous WS-Addressing `FaultTo`, the server might be asked to send Faults to a caller-supplied URI. **Never send security failures to an untrusted URI** before verifying identity/destination. When using out-of-band replies, configure ordering carefully between WSS4J and WS-Addressing interceptors alongside a callback destination allowlist.

## 15. WS-Addressing, SOAP Headers, and Interceptor Ordering

WS-Addressing uses `wsa:Action`, `To`, `MessageID`, `ReplyTo`, and `FaultTo`. WSS4J uses `wsse:Security`. If an action/target is driven by an unverified Header, safety depends on **how that Header is protected and processed**.

~~~mermaid
flowchart TD
    A["SOAP Header with wsa:Action/To/ReplyTo"] --> B["SOAP parser + route discovery"]
    B --> C["WSS4J verifies signature/credential"]
    C --> D{"Critical Header signed/protected?"}
    D -->|No| E["Reject or do not trust Header"]
    D -->|Yes| F["Authorization + destination policy"]
    F --> G["@Action endpoint / response callback"]
~~~

This diagram is a **trust model**, not a physical guarantee that endpoint mapping runs after signature validation. Some mappings read Action first to pick an endpoint. Thus, **prevent side effects and outbound callbacks until WSS4J has verified security per policy**.

### 15.1. Which Headers Should Typically Be Protected?

| Header | Why consider protecting it? |
| --- | --- |
| `wsu:Timestamp` | Prevent attackers from extending validity window |
| `wsa:Action` | Prevent altering operation intent |
| `wsa:To` | Prevent altering logical destination/tenant routing |
| `wsa:ReplyTo`, `FaultTo` | Prevent tampering with callback destination, SSRF/data exfiltration |
| Custom `TenantId`, `CorrelationId` | Trustworthy only if properly protected/bound |
| SOAP Body | Primary business payload must be protected per policy |

An arbitrary `CorrelationId`, even if logged, **is not authentication evidence**. If it influences authorization or idempotency, bind it to the principal/body per policy.

### 15.2. Interceptor Registration Order

When using `WsConfigurer.addInterceptors(...)`, interceptors participate in `handleRequest`, `handleResponse`, `handleFault`, and `afterCompletion` per the Spring-WS lifecycle. Understand that:

- Outbound security **must protect the final version** of the SOAP Body/Headers sent on the wire.
- Adding/editing a signed Header after signing invalidates the signature.
- Input validation, payload logging, or domain interceptors must never **trust unverified data**.
- Spring-WS out-of-band WS-Addressing requires special care: **security interceptor before addressing interceptor** so Faults are never sent to an attacker-chosen `FaultTo`.
- When an interceptor returns `false` or throws an exception, remaining callbacks/response behavior depend on lifecycle rules; test **both success and failure paths**.

Never reorder interceptors merely to add a convenient logging Header to the response; re-verify security coverage and fault paths.

## 16. XSD/JAXB, XML Parsers, MTOM, and WS-Security

In a contract-first module, XSD/JAXB and WSS4J both inspect the SOAP message with **different responsibilities**:

~~~text
TLS/HTTP request bounds
  ↓
Safe XML/SOAP parsing + attachment bounds
  ↓
WS-Security validation/decryption/signature coverage
  ↓
XSD validation + JAXB unmarshal
  ↓
Authentication identity + authorization
  ↓
Business rules / transaction / idempotency
  ↓
JAXB marshal response / schema checks
  ↓
WS-Security outbound securement + transport
~~~

This is a **logical safety ordering**, not a rigid API call sequence. Some parser/endpoint mapping callbacks run earlier; XML parsing at minimum must precede signature verification. The invariant is **zero business side effects before required security checks pass**.

### 16.1. XML Security Independent of WSS4J

WSS4J is no excuse to allow XML External Entities (XXE), external DTDs, or arbitrary internet schema imports in the parser. You must:

- Configure parsers/transformers/JAXB to block XXE/SSRF and XML entity expansion.
- Cap SOAP message size, depth, nodes, headers, attachments, and timeouts.
- Use trusted schema catalogs/import resolution.
- Control XML canonicalization, ID attributes, and signature references.
- Never trust decrypted payloads until verification/authorization completes per policy.

### 16.2. MTOM Attachment Signatures/Encryption

When a SOAP message uses **MTOM/XOP**, binary data may live in MIME parts outside the XML root part. **Signing the SOAP Body does not automatically protect attachments**: protection depends on signature/XOP transforms and the agreed security profile.

Spring-WS 4.1 provides:

~~~java
interceptor.setAttachmentCallbackHandler(attachmentCallbacks);
~~~

`setAttachmentCallbackHandler(CallbackHandler)` lets WSS4J handle attachment signing/encryption as supported by the stack. `attachmentCallbacks` must implement MIME/attachment callback semantics and be paired **with a SOAP message factory supporting attachments**. Having the setter does not mean every MTOM attachment is automatically signed.

To verify, test with a **binary file of known checksum**, then flip one byte in the MIME part. If the contract requires signed/encrypted attachments, server/client **must reject** the tampered version. Also test a valid Body signature with an unprotected attachment to expose coverage gaps.

### 16.3. Do Not Treat Base64 Decoding as Signature Verification

JAXB can decode `xs:base64Binary` into `byte[]` or `DataHandler`; successful decoding only proves XML/MIME parsed cleanly. Even a **client-supplied** SHA-256 hash can be tampered with alongside the file unless protected by a trusted signature/policy. Hashes help verify end-to-end integrity in tests; **they do not replace origin-authenticating signatures**.

## 17. Partner-Based Authentication and Authorization Architecture

Suppose `GetOrder` and `CancelOrder` share `/soap/orders`. Partner A may view tenant A's data; Partner B may cancel tenant B's orders. After WS-Security validation:

~~~text
X509 signer fingerprint / UsernameToken principal
          ↓
VerifiedPartnerIdentity { partnerId, tenantId, capabilities }
          ↓
Check SOAP Action + Body QName policy
          ↓
Check operation permission
          ↓
Check resource ownership of orderId
          ↓
Domain operation
~~~

**Never map identity from a caller-asserted Header** unless that Header is protected. Certificate subject DNs or aliases must also map via **trust policy and allowlist**, not `substring("CN=")` blindly trusted.

| Scenario | Mandatory check |
| --- | --- |
| Partner holds valid cert but contract was terminated | Revocation/allowlist and account status |
| Partner A attempts Partner B's CancelOrder | Authorization by principal + resource/tenant |
| SOAP Body signed properly yet `wsa:Action` tampered | Action/Body/Signature coverage |
| Valid UsernameToken without required role | Authentication succeeds, authorization fails |
| Another tenant's order queried via GetOrder | Never leak existence or contents |
| Request times out after writing data | Business idempotency and reconciliation |

Authorization should return standardized error codes/Faults without leaking internal conditions such as "tenant B exists" to unauthorized callers.

## 18. WSS4J Integration Testing Strategy

A plain unit test:

~~~java
endpoint.getOrder(request);
~~~

**does not test WS-Security**: direct calls bypass SOAP Headers, WSS4J interceptors, HTTP senders, certificate trust, and Fault processing. Test across layers.

| Test layer | Tool | What it proves |
| --- | --- | --- |
| **Key material and Crypto** | Test keystore/certificate fixtures | Aliases exist, private/public keys match, trust chain and expiry match policy |
| **WSS4J processing** | Spring test context, live interceptor | UsernameToken, Timestamp, Signature, Encrypt generated/verified per config |
| **SOAP Server** | `MockWebServiceClient` | Inbound requests pass through endpoint mappings/interceptors to produce success/Fault |
| **SOAP Client** | `MockWebServiceServer` | `WebServiceTemplate` builds WS-Security Headers and handles inbound responses/Faults |
| **HTTP(S) integration** | Embedded HTTPS test endpoint/proxy | TLS/mTLS and SOAP security operate together without conflating layers |
| **Cross-platform** | Java, .NET/WCF, partner ESB/SOAP stack | Interoperability on SOAP version, key identifiers, algorithms, canonicalization |
| **Load/security negative** | Controlled test harness | Replay, clock skew, XSW, throughput, file/attachment and signature limits |

### 18.1. Server Test: Request Missing WS-Security Header

Suppose the Spring test context registers an `@Endpoint` with payload root `{urn:example:orders:v1}GetOrderRequest` and **inbound security requiring UsernameToken/Timestamp**:

~~~java
import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.clientOrSenderFault;

import org.springframework.xml.transform.StringSource;
import org.springframework.ws.test.server.MockWebServiceClient;

String xml = """
    <ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
        <ord:orderId>ORD-1024</ord:orderId>
    </ord:GetOrderRequest>
    """;

MockWebServiceClient client =
        MockWebServiceClient.createClient(applicationContext);

client.sendRequest(withPayload(new StringSource(xml)))
        .andExpect(clientOrSenderFault());
~~~

This is an **abbreviated test example**: `applicationContext` must be initialized in the test, endpoint mapping must select a handler, and the security interceptor must be in the chain. If the request matches no endpoint, it might not traverse WSS4J as intended. Assert additionally that **the domain service was never invoked and no transactions/side effects occurred**. When matching Faults, verify API method names against your `spring-ws-test` version.

**Key takeaway:** `withPayload(...)` **only creates the SOAP Body**, not UsernameToken or Signature. It is suited for "missing security header" negative tests, **not positive WS-Security tests**.

### 18.2. Positive Server Test Using a Real Signing SOAP Client

To verify signature trust and cryptography:

1. Create a **test CA**, signer certificate, and keystore fixture; never use production private keys.
2. Configure a `WebServiceTemplate` or WSS4J client interceptor to sign a valid `GetOrderRequest`.
3. Send to a test server running `Wss4jSecurityInterceptor` with a truststore holding the matching certificate/trust anchor.
4. Assert the request succeeds, the endpoint runs **once**, and the response conforms to XSD.
5. Capture the SOAP request in the test environment and verify `ds:Signature` covers Body/Headers per policy.
6. Swap the public cert/truststore to an untrusted one: the request must fail and domain logic must not run.

Never take an empty `<wsse:Security/>` fixture and call it a "signed request." Real signatures depend on private keys, canonicalization, digests, references, and certificates.

### 18.3. Client-Side Testing with MockWebServiceServer

`MockWebServiceServer` tests **client-side** `WebServiceTemplate`:

- Does the outbound `ClientInterceptor` generate `wsu:Timestamp`, `wsse:UsernameToken`, or `ds:Signature`?
- Does the JAXB Body keep the right QName and content after securement?
- When the server returns a SOAP Fault, does the client classify it cleanly instead of treating Fault as a success DTO?
- When the server returns a signed response, does the client actually verify the signature before using the data?

**Limitation:** a response stubbed merely with `withPayload(...)` normally lacks a complete signature/WS-Security Header; if the client requires signed responses, that test will **fail as required by policy**. To test inbound signatures, construct genuinely signed SOAP responses with a test WSS4J responder or fixtures built from test keystores rather than disabling validation to pass tests.

### 18.4. Testing SOAP 1.1 / 1.2 Versions

| Property | SOAP 1.1 | SOAP 1.2 |
| --- | --- | --- |
| Envelope | `http://schemas.xmlsoap.org/soap/envelope/` | `http://www.w3.org/2003/05/soap-envelope` |
| MustUnderstand | `soapenv:mustUnderstand="1"` | SOAP 1.2 processes attribute per SOAP 1.2 |
| Client fault category | `Client` | `Sender` |
| Fault structure | `faultcode/faultstring` | `Code/Reason` |
| WS-Security | `wsse:Security` with agreed policy | `wsse:Security` with agreed policy |

Never change only `Content-Type` while leaving a SOAP 1.1 Envelope when migrating to SOAP 1.2. Signature/encryption parts must use the **Body QName namespace** matching the SOAP version.

## 19. WS-Security Negative Test Matrix

A strong security suite proves **bad inputs are rejected**. The matrix below applies to partner integrations using UsernameToken, Timestamp, and X.509 Signature; omit rows outside your published policy.

| Category | How the request is invalid | Expected behavior |
| --- | --- | --- |
| **Missing header** | No `wsse:Security` | Rejected before business logic |
| **Wrong username** | Username outside allowlist | Rejected without leaking user existence |
| **Wrong password** | Invalid PasswordText/Digest | Rejected; domain not invoked |
| **Wrong PasswordType** | Swapping Text ↔ Digest against policy | Rejected or handled strictly per policy; no downgrade |
| **Duplicate nonce** | Re-sending the same UsernameToken nonce | Replay detection rejects |
| **Expired timestamp** | `Expires` in the past | Rejected per policy |
| **Future timestamp** | `Created` beyond allowed clock skew | Rejected |
| **Cross-node replay** | Sending same signed message to two server pods | Not re-processed when replay policy applies |
| **Untrusted signer** | Cert from another CA or partner | Rejected per trust/identity binding |
| **Expired cert** | Past NotAfter | Rejected per PKI policy |
| **Revoked cert** | Revoked cert per policy | Rejected if revocation is enforced |
| **Broken signature** | Modifying one character in signed Body | Signature invalid, no side effects |
| **Unsigned header** | Modifying `wsa:Action` or `TenantId` outside coverage | Rejected if Header affects security decisions |
| **XML Signature Wrapping** | Inserting another Body while keeping old signed node | Unsigned Body is never used |
| **Duplicate ID** | Two nodes sharing the same `wsu:Id` | Parser/verifier rejects ambiguous references |
| **Weak digest** | Substituting disallowed algorithm URI | Rejected |
| **Wrong action order** | Reordering WSS4J actions vs. policy | Strict validation rejects |
| **BSP violation** | Non-BSP-compliant token structure | Rejected when BSP enforcement is enabled |
| **Inbound RSA 1.5** | Using banned key transport | Rejected; no arbitrary exceptions enabled |
| **Decryption wrong key** | EncryptedKey targeting mismatched recipient | Fails decryption / does not run business logic |
| **Tampered attachment bytes** | Modifying one byte of a policy-protected MIME part | Signature/attachment validation rejects |
| **Wrong SOAP version** | Envelope 1.2 sent to 1.1-only stack | Appropriate VersionMismatch/HTTP error |
| **Secret logged in header** | Enabling payload tracing in test env | Redaction tests/audits confirm no leaked credentials |
| **Missing authz** | Valid signer calling out-of-scope operation | Authorization rejects |
| **Security Fault + internal FaultTo** | Setting `FaultTo=http://127.0.0.1/...` | No outbound connection to untrusted URI |

**Never pass a test solely because HTTP status is 500.** Verify the domain service **was never invoked**, no orders/accounts changed, no SSRF callbacks fired, and no trust/password internals leaked. Match exact HTTP status/Faults against SOAP version and error-handling path.

### 19.1. The Most Important Negative Test: Valid Signature That Is Insufficient

Design a test containing a **cryptographically valid signature on one node** while the **consumed SOAP Body contains unsigned content**, or Action/To was modified after signing. The goal is not to break WSS4J; the goal is to prove the application/framework **does not trust data outside signed coverage**.

Depending on the SOAP stack, crafting XSW fixtures may require specialized security tooling; use isolated test environments and synthetic data. Never use production private keys or send malformed signed requests to external systems without authorization.

## 20. Interoperability: Spring-WS with .NET/WCF, ESBs, and Other SOAP Stacks

WS-Security is a standard, yet different toolkits can default to different **profiles, algorithms, key identifiers, and Header placements**.

| Dimension | Sender and receiver must agree on |
| --- | --- |
| SOAP version | 1.1 or 1.2, Envelope/Content-Type/Fault behavior |
| WS-Security version | Contract-accurate token profiles and namespaces |
| UsernameToken | PasswordText/Digest, Nonce, Created, timestamp/replay policy |
| X.509 key reference | `IssuerSerial`, `DirectReference`, `BinarySecurityToken` profile |
| Signature | Signed Body/Headers, canonicalization, SignatureMethod, DigestMethod |
| Encryption | Content/Element scope, AES mode, RSA-OAEP/key transport |
| Certificate trust | CA chain, partner identity mapping, expiration/revocation |
| Timestamp | TTL, clock skew, time synchronization |
| WS-Addressing | `Action/To/ReplyTo/FaultTo`, signature coverage |
| MTOM | Signature/encryption of SOAP and MIME attachments, XOP transforms |
| SOAP Fault | Accurate security failure classification, no leaked internals |

### 20.1. What an Interoperability Fixture Suite Should Include

~~~text
1. Unsecured request    → must be rejected if security is required
2. Valid signed request → must be accepted
3. Wrong signer request → must be rejected
4. Expired timestamp    → must be rejected
5. Exact replay         → must be rejected per policy
6. Signed request + bad Header outside coverage
                       → rejected if Header affects security
7. Secured response     → client can verify/decrypt
8. Security SOAP Fault  → client handles cleanly without leaking secrets
9. Large/MTOM message   → coverage per attachment policy
10. SOAP 1.2 equivalent → right Envelope/Fault/version policy
~~~

Especially with .NET/WCF, a SOAP stack may require **signed timestamps**, X.509 tokens in `BinarySecurityToken`, or specific canonicalization options; never infer these requirements from the Body XSD alone. **Use the WSDL/WS-Policy and a mutually verified capture request** as the testing baseline.

### 20.2. Capturing Evidence Without Leaking Secrets

In a test lab, you may record:

- WSDL/XSD/WS-Policy versions.
- Algorithm names/URIs, key identifier types, and **public** certificate fingerprints.
- List of QNames for signed/encrypted parts.
- Fault codes, validation failure categories, timestamp/replay outcomes.
- Sanitized correlation IDs, latencies, and payload sizes.

**Never store** private keys, key passwords, UsernameToken plaintext/digests, raw Authorization headers, full signed requests containing PII, or real customer data in tickets, dashboards, or repositories.

## 21. Observability, Operations, and Performance Tuning

WS-Security consumes CPU/RAM for canonicalization, XML parsing, cryptography, attachments, and certificate chain validation. **Adding `Signature`/`Encrypt` is not free**; under high load, benchmark rather than assuming throughput matches an unsecured SOAP client/server.

### 21.1. Metrics to Collect

| Metric | Purpose |
| --- | --- |
| `soap.security.validation.count` by outcome | Accept/reject ratios per partner |
| `soap.security.validation.latency` | Time spent verifying/decrypting |
| `soap.security.securement.latency` | Time spent signing/encrypting outbound |
| `soap.security.replay.rejected` | Number of rejected replay attempts |
| `soap.security.timestamp.rejected` | Expired/future timestamp rejections |
| Certificate expiry remaining days | Proactive rotation |
| Cache hit/eviction/size | Whether replay detection has sufficient memory/TTL |
| SOAP request/response bytes | Size limits, load, and attachment overhead |
| SOAP Fault codes | Breakdown of protocol/security/business errors |
| Failed authentication by partner | Abuse detection while avoiding high-cardinality raw usernames |

These are **suggested application-defined metric names**, not built-in metrics automatically emitted by WSS4J. Never put raw UsernameToken usernames/nonces or raw certificate subject strings into uncontrolled metric labels, which leaks sensitive data and causes high cardinality.

### 21.2. Logging Principles

- Log **error category**, operation, SOAP version, verified partner ID (if any), and sanitized correlation ID.
- Redact `wsse:Security`, passwords, nonces, tokens, private key/cert secrets; be especially careful with `SoapEnvelopeLoggingInterceptor` or HTTP wire logs.
- Never log decrypted sensitive Bodies by default in production.
- Distinguish validation errors, securement errors, transport errors, and business Faults.
- For certificate errors, log minimal sanitized diagnostics internally and return neutral Faults to clients.
- Manage log retention/audit access per organizational data-protection rules.

### 21.3. Certificate/Key Rotation

A rotation procedure should:

1. Publish the new public certificate and fingerprint through a trusted channel.
2. Allow server/client truststores to accept **both certificates during a transition window** if policy permits.
3. Switch signing aliases/private keys in configuration on schedule.
4. Test success and failure with both old and new signers.
5. Remove the old trust entry after the transition window and verify revocation/expiry.
6. Monitor both TLS connections and SOAP signatures; WS-Security key rotation **does not rotate TLS certs**.

Never switch all partners to "trust all certs" during a rotation issue. When using HSM/KMS, design how WSS4J `Crypto`/providers use keys without exporting private keys to uncontrolled files.

## 22. Troubleshooting `Wss4jSecurityInterceptor` Errors

| Symptom | Primary suspect | How to verify |
| --- | --- | --- |
| No `wsse:Security` present | Interceptor not wired to template/endpoint or `securementActions` empty | Runtime bean, interceptor chain, SOAP message |
| `No endpoint found` | SOAP routing runs before endpoint interceptor | QName, SOAPAction/WS-A, mappings |
| `InvalidSecurity` | Non-compliant token profile, broken signature/decryption | Fault + sanitized WSS4J logs, test fixture |
| Wrong UsernameToken despite valid username | Mismatched PasswordType/Digest/nonce/callback secret | CallbackHandler, token profile, clock |
| Retried request rejected as replay | Reused nonce/timestamp/signed message | Retry policy, replay cache, business idempotency |
| Replay accepted on another pod | Local single-node cache | Cross-node replay test, distributed cache |
| Signature verification failed | Wrong truststore, cert, signed bytes, or canonicalization | Crypto, cert chain, SOAP namespace, XML transforms |
| Signature valid yet wrong tenant | Signer identity not bound to tenant/operation | Authorization + coverage policy |
| `KeyStoreException` / wrong alias | Wrong keystore type/password/alias | `CryptoFactoryBean` config, local test keys |
| Private key unavailable | Only public trust cert present; missing signer/decrypter key | Separate signing/decryption key material |
| Decryption failed | Wrong recipient alias/key transport/algorithm | Encrypted envelope parts, private key mapping |
| Wrong action order | `validationActions` mismatches actual WS-Security order | Compare WSS4J action processing order |
| SOAP 1.1 works yet 1.2 fails | Body namespace/Content-Type and signature parts hard-coded to 1.1 | SOAP factory, QName signed parts |
| WS-Addressing Header altered after signing | Wrong callback/interceptor order or proxy rewrite | Signature references, Action/To, proxy |
| SOAP Fault skips resolver | Security exception handled inside interceptor | `handleValidationException` and Fault branch |
| HTTP 502 without SOAP Fault | Proxy/transport error before SOAP processing | HTTP/TLS/gateway logs |
| Valid UsernameToken rejected by domain | Authorization failed | Principal/roles/tenant/resource policy |
| Tests pass yet .NET/WCF fails | Different canonicalization, key identifier, or WS-Policy | Compare wire XML and policy; test bidirectionally |
| MTOM file received yet signature omits bytes | Attachment-specific coverage not configured | Tamper binary MIME part, WSS4J callback profile |
| High heap usage signing large files | DOM/canonicalization/buffering/attachments | Heap profiler, concurrency, streaming limits |
| Missing-class errors | Version skew across WSS4J/SAAJ/XML-Security | Align dependency management with Spring-WS version |

### Layered Root-Cause Flowchart

~~~mermaid
flowchart TD
    A["SOAP call failed"] --> B{"TLS/HTTP and XML parse OK?"}
    B -->|No| C["Truststore/mTLS/proxy/XML hardening"]
    B -->|Yes| D{"Endpoint has security interceptor?"}
    D -->|No| E["WsConfigurer/mapping/template config"]
    D -->|Yes| F{"Token, timestamp, replay OK?"}
    F -->|No| G["UsernameToken/callback/TTL/cache"]
    F -->|Yes| H{"Signature/decryption and trust OK?"}
    H -->|No| I["Crypto, alias, algorithms, signed parts"]
    H -->|Yes| J{"Is signed data the data app consumes?"}
    J -->|No| K["Reject: XSW, header/body coverage"]
    J -->|Yes| L{"Is principal authorized?"}
    L -->|No| M["Authorization fault"]
    L -->|Yes| N["XSD/JAXB + domain → secured response"]
~~~

This is a **diagnostic workflow**, not the physical security callback sequence in every runtime. The crucial requirement is ensuring no alternate error branch or mapping **bypasses security policy**.

## 23. Self-Assessment Exercises

### Exercise 1 — Configure UsernameToken/Timestamp

Create a client-side `Wss4jSecurityInterceptor` with `securementActions="UsernameToken Timestamp"`, nonce/created, and a password from a test secret. On the server, configure matching `validationActions` and a callback handler. Test valid secret, wrong secret, missing Header, and expired timestamp.

### Exercise 2 — Switch to X.509 Signatures

Use a test keystore holding a private key/certificate and a truststore holding the trusted certificate. Configure the client to sign the SOAP Body and the server to verify. Alter one character in the Body; the test must reject it and `OrderService` must not run.

### Exercise 3 — Verify Signed Parts

Add `wsa:Action` and `TenantId` Headers affecting authorization. Design a policy signing the Body along with required Headers; tamper with each Header after signing. Explain why `validationActions="Signature"` alone is insufficient.

### Exercise 4 — Replay Cache in a Cluster

Deploy two server instances receiving the same request with UsernameToken nonce/signature. Demonstrate how per-node local caches can re-accept the request; design an appropriate shared `ReplayCache`, enforce TTL/quota, and test that retries do not duplicate business actions.

### Exercise 5 — Bidirectional Signing and Encryption

Design Partner A signing requests with private key A and encrypting for the server with public cert S; the server decrypts with private key S and verifies signatures with trust A. The server signs responses with private key S, and the client verifies with trust S. Diagram the placement of all four Crypto/certificate sets.

### Exercise 6 — SOAP Faults and Privacy

Test requests with missing UsernameToken, untrusted signer, expired Timestamp, and unavailable DB. Predict whether each failure occurs in the interceptor or domain; design Faults hiding key aliases/SQL while keeping sufficient internal audit details for incident response.

### Exercise 7 — WS-Addressing FaultTo and SSRF

An invalid client sends `FaultTo=http://127.0.0.1:8080/admin`. Design controls so no callback fires before WSS4J validation, and enforce allowlists, DNS checks, redirect restrictions, and outbound TLS policies on callback destinations.

### Exercise 8 — MTOM Attachment Integrity

Send a file over MTOM with a policy requiring binary attachment protection. Modify one byte in the MIME part after signing; the receiving test must detect and reject it rather than relying solely on a valid XML Body signature.

### Exercise 9 — .NET/ESB Interoperability

Take a validly signed partner request and WS-Policy parameters. Build a Spring-WS client reproducing SOAP version, Timestamp, key identifier, signature/digest algorithms, signed parts, and `wsa:Action`. Test signed responses/Faults and signature breakage behind a reverse proxy.

### Exercise 10 — Security Hardening Review

Review a configuration with `setBspCompliant(false)`, `setAllowRSA15KeyTransportAlgorithm(true)`, no replay cache, and raw SOAP Body logging. List each risk, prioritize fixes, and design negative tests verifying zero regressions.

## 24. Production Readiness Checklist

| Category | Acceptance criteria |
| --- | --- |
| **Contract** | XSD/WSDL/SOAP version and WS-Policy/security action combinations explicitly published |
| **Dependencies** | Compatible `spring-ws-security`, Apache WSS4J/SAAJ/JAXB runtime |
| **Interceptor** | Proper `@Endpoint` mappings and `WebServiceTemplate` wire interceptors on all protected paths |
| **Inbound** | Accurate validationActions/ordering, strict checking, and BSP compliance |
| **Outbound** | Accurate securementActions; aliases/secrets/Crypto/parts/algorithms fully configured |
| **UsernameToken** | PasswordText/Digest, nonce/created, callback secrets, principal identity per policy |
| **Timestamp** | Clock sync, TTL, future skew, expired rejection, and replay detection |
| **Cluster replay** | Cache has TTL/quota and prevents replay across multiple nodes |
| **Signature** | Trusted cert/signer identity, proper Body/Header coverage, XSW/duplicate-ID defenses |
| **Encryption** | Policy-compliant key transport and AES/recipient certs; decryption private key protected |
| **Certificate lifecycle** | Trust anchors, rotation, expiry/revocation/identity binding audited |
| **Authorization** | Verified principal → scope/tenant/operation/resource checks |
| **Transport** | TLS/mTLS, hostname verification, HTTP timeouts, and proxy rules independent of WS-Security |
| **XML/attachments** | Parser hardening, quotas, XSD/JAXB validation, MTOM parts protected when required |
| **WS-Addressing** | Action/To/ReplyTo/FaultTo coverage, callback allowlist, security before out-of-band |
| **SOAP Fault** | Security faults hide internals; client separates Faults from TLS/HTTP errors |
| **Testing** | Positive/negative signed requests, tampering, replay, bad certs, XSW, SOAP 1.1/1.2, interop |
| **Observability** | Metrics and redacted logs, alerts for certificate expiry and security rejections |
| **Reliability** | Retry/idempotency separated from replay; never creates duplicate transactions |

## 25. Authoritative References for API and Security Alignment

Examples in this lesson use common Java/Spring-WS APIs from **Spring-WS 4.1.x**, though setters, WSS4J versions, algorithm policies, and extension points can vary. Before implementation, verify against official docs:

- [Spring Web Services 4.1.4 — Wss4jSecurityInterceptor JavaDoc](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/soap/security/wss4j2/Wss4jSecurityInterceptor.html): validation/securement actions, Crypto, callbacks, signed parts, replay cache, BSP, and attachment callbacks.
- [Spring Web Services 4.1.4 — Reference: Securing Your Web Services](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/): UsernameToken, certificate trust, Timestamp, Signature, Encryption, and security faults.
- [Spring-WS — WsConfigurer](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/config/annotation/WsConfigurer.html): registering endpoint interceptors.
- [Apache WSS4J](https://ws.apache.org/wss4j/): WS-Security engine, Crypto, configuration, DOM/StAX processing, and token profiles.
- [OASIS Web Services Security](https://docs.oasis-open.org/wss/): WS-Security SOAP Message Security and token profiles.
- [W3C XML Signature](https://www.w3.org/TR/xmldsig-core1/) and [XML Encryption](https://www.w3.org/TR/xmlenc-core1/): signed references/canonicalization and encrypted parts.
- [OWASP XML Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_Security_Cheat_Sheet.html): parser hardening/XXE and principles for processing untrusted XML.

**Conclusion:** `Wss4jSecurityInterceptor` bridges **SPRING_WEB_SERVICES** SOAP pipelines with **Apache WSS4J**. It **creates** outbound WS-Security protections and **verifies/decrypts** inbound messages via `securementActions`/`validationActions`, UsernameToken callbacks, `Crypto`, Timestamps, and ReplayCache. Yet **a valid signature is not authorization**, and **a `wsse:Security` Header does not prove the Body/Headers are fully protected**. For resilient enterprise integrations, define per-partner policies, enforce signed-parts coverage and signer identity, harden parsers/TLS/MTOM, block cluster-wide replays, govern keys/certificates, and test requests, responses, and SOAP Faults on the real wire.
