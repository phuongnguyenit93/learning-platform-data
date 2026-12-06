# Verification Failures, SOAP Faults, and Protecting Responses by Capability Support

## Learning objectives

This lesson belongs to the **WS-Security** chapter in the **SPRING_WEB_SERVICES** module. The context is a **contract-first** SOAP service: XSD/WSDL defines requests, responses, and typed Faults; JAXB maps XML to Java; Spring-WS uses `MessageDispatcher`, endpoints/interceptors, and `WebServiceTemplate`; Apache WSS4J handles XML signatures, encryption, UsernameToken, timestamps, and certificates.

The focus is not "adding `wsse:Security` just to have a header", but **handling security failures properly**: who detects the failure, who creates the SOAP Fault, whether the Fault is protected by signature/encryption, and whether the client is capable of verifying that response. Two things very easily confused are **signing a normal success response** and **signing a SOAP Fault**; in Spring-WS 4.1.4, they do not share the same default processing path.

After this lesson, you will be able to:

1. Distinguish among WS-Security verification failures, response securement failures, SOAP protocol Faults, business errors, and HTTP/TLS errors.
2. Describe the `Wss4jSecurityInterceptor` lifecycle on both **server** and **client**, including `validateRequest`, `secureResponse`, `secureRequest`, and `validateResponse`.
3. Understand the `handleValidationException`, `handleSecurementException`, and `handleFaultException` callbacks and why they differ from a domain `EndpointExceptionResolver`.
4. Read **SOAP 1.1/1.2 Faults** produced by validation failures and OASIS WS-Security fault codes without confusing generic `Client/Sender` with specialized subcodes.
5. Explain why default `handleFault(...)` on the server **does not secure SOAP Faults** and why client-side `handleFault(...)` **does not validate SOAP Faults** in Spring-WS 4.1.4.
6. Build a **fail-closed** policy when no private key is available to sign a response or no trusted public key is available to encrypt for the recipient.
7. Configure WSS4J validation, normal response signing, and response encryption per policy without disabling security checks to "fix errors".
8. Produce public SOAP Fault reasons that do not leak tokens, private keys, keystore paths, signature verification internals, or resource identities.
9. Design tests verifying signature failures, timestamps, replay, encryption, response signing, fault security, and interoperability with WSDL-generated clients.
10. Follow an operational checklist covering certificate trust, WS-SecurityPolicy, attachments, message size, audit logs, retries/idempotency, and library upgrades.

## 1. Scenario: request is rejected, yet the client cannot read the Fault

A partner application calls the `GetOrder` operation over HTTPS. The document/literal WSDL publishes `GetOrderRequest`, `GetOrderResponse`, and `OrderNotFoundFault`. The sender includes:

- `wsu:Timestamp` with creation and expiration times.
- `wsse:BinarySecurityToken` or a reference to the signing certificate.
- `ds:Signature` covering the SOAP Body and headers required by policy.
- Possibly `xenc:EncryptedData` if the request must be encrypted.

If the signature is invalid, you may observe three very different outcomes:

1. **The server rejects the request and sends a SOAP 1.1 Client / SOAP 1.2 Sender Fault.**
2. **The server rejects the request but cannot create/send a SOAP Fault** due to a transport, parser, or key-material failure.
3. **The server sends a valid SOAP XML Fault, yet the client requires responses to be signed/encrypted**, so the client rejects the Fault.

The third outcome cannot be fixed merely by changing `faultstring`. You must treat **normal response**, **business Fault**, and **security Fault** protection policies as distinct cases.

### 1.1. Business contract and security policy are not identical

WSDL/XSD may describe a typed `OrderNotFoundFault`, yet:

- It **does not automatically stipulate** that signature failures become `OrderNotFoundFault`.
- WSDL 1.1 describes detailed security requirements only when paired with suitable extensions/policies such as WS-Policy/WS-SecurityPolicy.
- A client generated from WSDL may deserialize typed business Faults while lacking WSS4J/certificate/trust configuration.
- The mere presence of a `wsse:Security` header does not prove the XML was signed/encrypted over the proper **signed parts** or that the receiver can decrypt it.

**Principle:** Fault generation capability, correctness with respect to SOAP version, and trustworthiness of the Fault must be verified independently.

## 2. Four boundaries in a secured SOAP call

```mermaid
flowchart TD
    C["SOAP client + WSS4J"] --> T["TLS/mTLS, HTTP/gateway"]
    T --> P["SOAP/XML/MIME message parsing"]
    P --> M["MessageDispatcher / EndpointMapping"]
    M --> W["Wss4jSecurityInterceptor: validate request"]
    W -->|Valid| A["EndpointAdapter / @Endpoint"]
    W -->|Failed| VF["Validation handler: Fault or halt"]
    A -->|Normal| R["SOAP response"]
    A -->|Business exception| BF["Business SOAP Fault"]
    R --> S["secureResponse: sign/encrypt if policy requires"]
    BF --> HF["handleFault: by default DOES NOT secure Fault"]
    VF --> O["HTTP/SOAP send if a valid response exists"]
    HF --> O
    S --> O
    O --> CL["Client: validateResponse or handleFault"]
```

**This is a responsibility diagram**, not a guarantee that every request traverses every box. The SOAP header verification path may never run if the TLS handshake fails, HTTP 413 is blocked at the gateway, or the XML parser rejects the payload before a `MessageContext` is created.

### 2.1. What do transport security and WS-Security protect?

| Layer | Protects | Does not solve by itself |
| --- | --- | --- |
| HTTPS/TLS | Confidentiality, integrity, and peer authentication on configured TLS hops. | Does not guarantee end-to-end SOAP XML signatures after a TLS-terminating gateway. |
| mTLS | Adds client certificate authentication at the TLS hop. | Does not replace tenant/resource authorization or a signed SOAP Body. |
| WS-Security Signature | Verifies integrity/origin of **signed XML parts** per trust policy. | Does not encrypt data or guarantee every attachment is signed. |
| WS-Security Encryption | Keeps encrypted SOAP parts confidential for the intended recipient. | Does not authenticate the caller without other checks. |
| Timestamp + replay cache | Bounds the time window and detects certain replays. | Does not replace signatures, authentication, authorization, or idempotency. |
| XSD/WSDL/JAXB | Operation/payload contract. | Does not prove caller permission or a valid signature. |

### 2.2. Verification ordering has security significance

An endpoint may be selected before the interceptor runs. Consequently, `@PayloadRoot` or `@SoapAction` mapping **is not an authentication step**, and some routing metadata may come from untrusted input. Once WSS4J verifies the message, authorization must rely on the verified principal/trust data to decide access for the operation, tenant, and resource.

Never run business logic that produces side effects before authentication/authorization succeeds. Nor assume a WS-Security interceptor protects against oversized HTTP bodies if the message factory already buffered the XML before calling the interceptor.

## 3. What exactly does `Wss4jSecurityInterceptor` do?

In Spring-WS 4.1.4, the class is located at:

```java
org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor
```

It extends `AbstractWsSecurityInterceptor` and implements both **`EndpointInterceptor`** (server) and **`ClientInterceptor`** (client). It is the same class, with methods invoked in two opposite directions.

### 3.1. Server and client callback matrix

| Side | Callback | When | Default behavior by flag |
| --- | --- | --- | --- |
| Server inbound | `handleRequest(MessageContext, Object)` | Request has been dispatched to the endpoint interceptor. | `validateRequest=true` → validates WS-Security request. |
| Server normal outbound | `handleResponse(MessageContext, Object)` | Endpoint produced a normal response. | `secureResponse=true` → secures response. |
| Server Fault outbound | `handleFault(MessageContext, Object)` | Dispatcher entered the normal SOAP Fault path. | **Returns `true`, does not secure Fault**. |
| Client outbound | `handleRequest(MessageContext)` | Client prepares to send request. | `secureRequest=true` → secures request. |
| Client normal inbound | `handleResponse(MessageContext)` | Client received a normal response. | `validateResponse=true` → validates response. |
| Client Fault inbound | `handleFault(MessageContext)` | Client handles a SOAP Fault response. | **Returns `true`, does not validate Fault**. |

These booleans are **path enable/disable flags**; they do not by themselves supply keystores, recipient certificates, WSS4J actions, or SecurityPolicy. The API docs state that all four flags—`validateRequest`, `secureResponse`, `secureRequest`, `validateResponse`—default to **`true`**. To actually verify/sign/encrypt, you must also configure `validationActions`, `securementActions`, `Crypto`, and suitable callbacks/keystores.

### 3.2. Fault defaults are a critical boundary

The Spring-WS 4.1.4 `AbstractWsSecurityInterceptor` Javadoc explicitly notes:

- Server `handleFault(MessageContext,Object)`: returns `true` and **fault responses are not secured**.
- Client `handleFault(MessageContext)`: returns `true` and **fault responses are not validated**.

Therefore, claiming "`secureResponse=true` signs SOAP Faults too" is **false under default behavior**. Likewise, claiming "`validateResponse=true` means the client verified signatures on all Faults" is false.

**Do not infer that setting `setSecureResponse(true)` or `setValidateResponse(true)` enables fault signing/validation.** If the profile genuinely requires signed/encrypted Faults, you must design and test a **dedicated Fault-handling path**, rather than silently emitting unprotected Faults.

### 3.3. Is the default behavior ever appropriate?

Yes. For instance, an integration protocol over HTTPS/mTLS might require signatures on **normal responses** while permitting **unsigned security rejection Faults** with a generic reason that leaks no data. However, that must be an **explicitly agreed-upon, tested policy** between both parties—not an accidental assumption driven by library defaults.

## 4. Categories of WS-Security verification failures

Do not return the same typed business fault for every kind of failure.

| Failure category | Example | Where detected | Desired behavior |
| --- | --- | --- | --- |
| Missing security header | `wsse:Security` absent despite mandatory policy. | WSS4J/interceptor. | Reject; do not call endpoint. |
| Invalid UsernameToken | Invalid password digest/nonce. | Callback + WSS4J. | Reject without revealing password/username validity. |
| Invalid signature | Digest/reference mismatch, untrusted certificate. | WSS4J signature validation. | Reject; log a safe internal failure category. |
| Timestamp/replay | Past `Expires`, `Created` too far out, duplicate nonce. | WSS4J timestamp/replay cache. | Reject with no side effects. |
| Encryption/decryption | Missing decryption private key, decryption failure. | WSS4J XML Encryption. | Reject; distinguish request errors from server config errors. |
| Policy mismatch | Wrong algorithm, token, signed parts, or action. | WSS4J + application policy. | Reject; never silently downgrade security. |
| XML parser, SOAP version | Malformed Envelope, `VersionMismatch`. | Parser/SOAP layer. | No guarantee the WS-Security interceptor runs. |
| HTTP/TLS | HTTP 413, mTLS handshake failure, timeout. | Transport/gateway. | No SOAP Fault by default. |
| Business exception | `OrderNotFoundException` after valid request. | Application service/resolver. | Typed business Fault per WSDL. |
| Response securement | Unreadable keystore or expired/missing private key. | Outbound WSS4J. | **Never emit a plaintext/success response instead**. |

### 4.1. Never use the exception message as the public reason

A validation exception may include class names, certificate Subject DNs, keystore paths, algorithms, digest/reference IDs, or details revealing "whether the account exists". Such details are useful in internal logs, **not necessarily safe to return to the caller**.

### 4.2. Authentication differs from authorization

A valid signature proves an accepted key under the trust policy signed the verified message parts. It does not prove the caller is authorized to read another tenant's `orderId=ORD-000042`. Authorization belongs to the application/security domain, enforced after receiving the verified principal/identity.

## 5. Error-handling callbacks of `AbstractWsSecurityInterceptor`

This area is easily confused with a standard `@ControllerAdvice` or `EndpointExceptionResolver`.

### 5.1. `handleValidationException`

Protected signature:

```java
protected boolean handleValidationException(
        WsSecurityValidationException ex,
        MessageContext messageContext);
```

According to the Spring-WS 4.1.4 Javadoc, the default implementation:

1. Logs the error.
2. If an `exceptionResolver` was provided via `setExceptionResolver(...)`, **delegates handling to that resolver**.
3. If no resolver is configured, creates a SOAP 1.1 **Client** or SOAP 1.2 **Sender** Fault.
4. The default reason may take the **exception message**.
5. Returns `false`, meaning endpoint processing does not proceed.

**Security implication:** if the exception message carries overly verbose diagnostics, the default Fault may leak information. Configure a custom resolver or custom protected handler returning a generic reason, and test the actual response on your Spring-WS version.

### 5.2. `handleSecurementException`

```java
protected boolean handleSecurementException(
        WsSecuritySecurementException ex,
        MessageContext messageContext);
```

By default it **logs and returns `false`**, halting processing. That **does not mean** the framework guarantees generating a SOAP Fault saying "cannot sign response". The reason is simple: securement itself failed; even creating a different Fault and signing it with the same broken private key is impossible.

**Never** catch a securement exception and set `secureResponse=false` to emit plaintext business data instead of a promised signed/encrypted response.

### 5.3. `handleFaultException`

```java
protected boolean handleFaultException(
        WsSecurityFaultException ex,
        MessageContext messageContext);
```

This is the category of WSS4J exceptions requiring a specialized Fault. The default implementation logs, builds a SOAP Fault from the exception's properties, and returns `false`. It differs from an ordinary `WsSecurityValidationException`.

If you need to standardize public messages or conform to WS-Security Fault codes, evaluate **both handling paths**. Never assume a domain `EndpointExceptionResolver` catches every `WsSecurityFaultException` properly.

### 5.4. `true`/`false` in handlers are not business outcome codes

- `false` in `handleValidationException` usually means **stop the chain before the endpoint**; a SOAP Fault may already have been created.
- `false` in `handleSecurementException` usually means **stop sending an unsecured response**.
- Returning `true` from an arbitrary override could continue processing the request/response in an unverified state: extremely dangerous.
- `EndpointExceptionResolver.resolveException(...)` uses `true`/`false` to mean **whether the resolver handled the exception**; that is a different API contract.

Therefore, **never copy boolean semantics from a resolver into an interceptor handler** without reading the exact Javadoc/callback contract.

## 6. A WS-Security SOAP Fault is not a business Fault

Suppose WSDL publishes:

```xml
<wsdl:operation name="GetOrder">
    <wsdl:input message="tns:GetOrderInput"/>
    <wsdl:output message="tns:GetOrderOutput"/>
    <wsdl:fault name="OrderNotFound"
                message="tns:OrderNotFoundMessage"/>
</wsdl:operation>
```

This is a **fragment** inside a valid `wsdl:portType`; namespaces, messages, binding/fault, service, and schema declarations are still required. It describes the **business fault** `OrderNotFound`, not failures inside `wsse:Security`.

A request with an invalid signature must be blocked **before** the application service—never look up the order and return `OrderNotFound`. Doing the reverse can leak information about other tenants' resources or expose unauthenticated business execution paths.

### 6.1. SOAP 1.1 Fault on policy rejection

Example illustrating the **generic Fault code** Spring-WS may produce by default:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
  <soap:Body>
    <soap:Fault>
      <faultcode>soap:Client</faultcode>
      <faultstring>Security validation failed</faultstring>
    </soap:Fault>
  </soap:Body>
</soap:Envelope>
```

The XML above uses a **recommended fixed reason**; in default Spring-WS, the actual reason may include the exception message unless customized. Do not assume this example is your server's default wire transcript.

### 6.2. Equivalent SOAP 1.2 Fault

```xml
<?xml version="1.0" encoding="UTF-8"?>
<env:Envelope
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    xmlns:xml="http://www.w3.org/XML/1998/namespace">
  <env:Body>
    <env:Fault>
      <env:Code>
        <env:Value>env:Sender</env:Value>
      </env:Code>
      <env:Reason>
        <env:Text xml:lang="en">
          Security validation failed
        </env:Text>
      </env:Reason>
    </env:Fault>
  </env:Body>
</env:Envelope>
```

SOAP 1.2 uses `Code/Reason` and optionally `Subcode`; SOAP 1.1 uses `faultcode/faultstring`. **SOAP 1.1 and 1.2 do not differ only in fault code names**; Envelope namespaces and HTTP Content-Type/binding also differ.

### 6.3. A SOAP Fault is not an HTTP status code

An HTTP response may carry a SOAP Fault; however, an mTLS failure, gateway HTTP 413, or HTTP 502 will not necessarily contain a SOAP Envelope. A production SOAP client must handle **transport errors**, **SOAP Faults**, and **WS-Security verification errors** separately.

## 7. OASIS WS-Security-specific Fault codes

OASIS WS-Security SOAP Message Security defines specific error codes beyond returning a generic `soap:Client`.

| Category | OASIS fault code | Meaning |
| --- | --- | --- |
| Unsupported | `wsse:UnsupportedSecurityToken` | Unsupported token type. |
| Unsupported | `wsse:UnsupportedAlgorithm` | Unsupported signature/encryption algorithm. |
| Failure | `wsse:InvalidSecurity` | Error processing the `wsse:Security` header. |
| Failure | `wsse:InvalidSecurityToken` | Security token is invalid. |
| Failure | `wsse:FailedAuthentication` | Token could not be authenticated/authorized. |
| Failure | `wsse:FailedCheck` | Signature or decryption failed verification. |
| Failure | `wsse:SecurityTokenUnavailable` | Referenced token was not found. |
| Failure | `wsse:MessageExpired` | Message has expired (per specification version). |

**These are specification-defined codes, not a guarantee that default Spring-WS emits every specialized code automatically.** Spring-WS's default validation handler may emit only Client/Sender. If specialized WSS Faults are needed, you need a compatible profile and tested Fault-generation mechanism.

### 7.1. SOAP 1.2 Subcodes under WS-Security

OASIS defines mapping `wsse:...` codes into SOAP 1.2 `env:Code/env:Subcode` beneath `env:Sender`.

Example **solely to illustrate profile structure**, not claiming default Spring-WS generates it automatically:

```xml
<env:Fault
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"
    xmlns:xml="http://www.w3.org/XML/1998/namespace">
  <env:Code>
    <env:Value>env:Sender</env:Value>
    <env:Subcode>
      <env:Value>wsse:FailedCheck</env:Value>
    </env:Subcode>
  </env:Code>
  <env:Reason>
    <env:Text xml:lang="en">Security validation failed</env:Text>
  </env:Reason>
</env:Fault>
```

In SOAP 1.1, specialized WS-Security codes may appear in `faultcode` per the WS-Security specification/profile. Do not take a `wsse:FailedCheck` QName and merely swap a generic Fault's `faultstring` assuming you meet conformance.

### 7.2. Which errors should be returned?

OASIS notes that some systems **may choose not to send any response** on security failures to avoid creating an oracle or DoS amplification. When sending a Fault, conform to the agreed SOAP/WS-Security profile. Avoid overly specific reasons such as "valid password but wrong nonce" or "valid certificate chain but Subject DN failed policy".

## 8. Response securement path: why might a Fault not be produced?

Suppose an endpoint creates a valid `GetOrderResponse`, yet WSS4J must sign it per `securementActions="Signature"`. If the private key is missing, the key password is wrong, or the crypto provider fails:

```text
Business method succeeds
 → JAXB builds SOAP response
 → WSS4J secureResponse attempts to sign
 → WsSecuritySecurementException
 → handleSecurementException: logs, returns false
 → no guarantee of a signed SOAP Fault or success reply
```

**Never** do this:

```java
try {
    signResponse();
} catch (Exception ex) {
    sendUnprotectedResponse();
}
```

This is a **deliberate anti-pattern**: a response carrying business data that the contract requires to be signed/encrypted is sent in plaintext/unsigned when securement fails.

### 8.1. Failures to catch at startup

- Keystore cannot be opened.
- Private key alias does not exist.
- Wrong key password or revoked by secret manager.
- Certificate expired or no longer trusted by the partner.
- Algorithm disabled/rejected in the runtime.
- Missing trusted recipient public certificate for encryption.

If response signing is mandatory for an operation, **startup/integration readiness** should check key material/certificate profiles beforehand rather than discovering it on the first production call.

### 8.2. Is signing the Body always sufficient?

WSS4J may default to signing the SOAP Body when `securementSignatureParts` is omitted. However, the contract may require signing:

- SOAP Body.
- `wsu:Timestamp`.
- `wsa:Action`/`wsa:To`.
- Specific custom headers.
- Attachments per security profile.

Configuring `Signature` without covering a required signed part **still fails policy**. Test exact QNames and signed reference URIs.

## 9. What does protecting responses "by capability support" mean?

**By capability support** does not mean that whenever a client cannot verify signatures, the server automatically turns signatures off for that client. What it truly means is that **before opening an integration**, both parties agree explicitly on:

- Which requests must be signed, encrypted, timestamped, and include UsernameToken.
- Whether normal responses must be signed/encrypted, and whether the client holds appropriate public/private keys.
- Whether business Faults and security Faults are allowed to be unsigned or require a dedicated protection mechanism.
- When a required capability is missing, whether to **fail closed** or use a separately agreed, tested profile.
- Which SOAP version, WS-Addressing, WSS4J algorithms, certificate rotation, and trust policies apply.

**Never** allow an unverified request header to select a weaker security profile.

### 9.1. Decision matrix

| Scenario | Appropriate response | What must not be assumed |
| --- | --- | --- |
| Valid request, normal response must be signed and server holds private key. | Sign exact required signed parts. | `Signature` automatically signs all SOAP Headers/attachments. |
| Normal response must be encrypted, recipient certificate is provisioned/trusted. | Encrypt per negotiated policy. | Using a certificate supplied in an **unverified** request. |
| Request has invalid signature, no trusted identity yet. | Halt or return generic security Fault if profile allows. | Encrypting for any self-asserted certificate. |
| Valid request, but business service throws an exception. | Typed SOAP Fault per WSDL; protect Fault via **separate path** if required. | `secureResponse=true` automatically signs Faults. |
| Server lacks private key/cannot sign. | Halt response, log internal incident, fail closed. | Sending a plaintext success response to "avoid errors". |
| Client receives an external SOAP Fault without Fault verification. | Treat as a message **lacking end-to-end WS-Security guarantees**. | `validateResponse=true` already verified the Fault. |

### 9.2. Example contract profile

```yaml
# Illustrates an agreed profile only;
# NOT a configuration automatically loaded by Spring-WS.
partner: approved-erp
soapVersion: SOAP_11
request:
  requireSignature: true
  requireTimestamp: true
  bodyMustBeSigned: true
normalResponse:
  requireSignature: true
  requireEncryption: false
securityFault:
  mayBeUnsignedOverAuthenticatedTls: true
  publicReason: "Security validation failed"
businessFault:
  requireSignature: false
unknownRecipient:
  action: REJECT
```

In production, profiles must be bound to **configured and authenticated endpoints/partners/tenants**, versioned, and enforced by WSS4J/transport/application policies. This is not a toggle to disable checks per request.

## 10. Server configuration verifying signatures and Timestamps

Spring-WS 4.1.4 uses the class:

```java
org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor
```

Example `@Configuration` using `WsConfigurer` to register the interceptor blocking requests missing signatures/timestamps.

**`InboundWsSecurityConfig.java`**:

```java
package com.example.orders.soapsecurity;

import java.util.List;

import org.apache.wss4j.common.crypto.Crypto;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

@Configuration
@EnableWs
public class InboundWsSecurityConfig implements WsConfigurer {

    private final Crypto trustedPartnerCrypto;

    public InboundWsSecurityConfig(Crypto trustedPartnerCrypto) {
        this.trustedPartnerCrypto = trustedPartnerCrypto;
    }

    @Bean
    public Wss4jSecurityInterceptor inboundSecurity() {
        Wss4jSecurityInterceptor security =
                new Wss4jSecurityInterceptor();

        security.setValidationActions("Timestamp Signature");
        security.setValidationSignatureCrypto(trustedPartnerCrypto);
        security.setValidateRequest(true);
        security.setSkipValidationIfNoHeaderPresent(false);

        // ONLY for profiles where normal responses do not require signing.
        security.setSecureResponse(false);

        security.setExceptionResolver(
                new SafeWsSecurityFaultResolver());
        security.setOrder(-200);

        return security;
    }

    @Override
    public void addInterceptors(
            List<EndpointInterceptor> interceptors) {
        interceptors.add(inboundSecurity());
    }
}
```

This is an **inbound-only policy** example, not a configuration satisfying response-signing requirements. The `trustedPartnerCrypto` bean must be supplied from a separate truststore/provisioning setup. Caller identity, signed parts, Timestamp TTL, replay cache, certificate constraints, and authorization must all be configured explicitly; never treat `validationActions` as proof all of those requirements are satisfied.

### 10.1. Optional flags that can weaken the defense line

- `setSkipValidationIfNoHeaderPresent(true)`: allows skipping validation when the header is absent; **unsuitable** for operations where security is mandatory.
- `setStrictActionChecking(false)`, available since 4.1.4: permits extra security actions in a message; **does not mean** skipping required Signature/Timestamp.
- `setValidateRequest(false)`: skips request checking in this interceptor; justified only if the route is already protected by another mechanism and policy permits.
- `setBspCompliant(false)`: relaxes WS-I Basic Security Profile checks; never enable merely for an incompatible client without risk review.
- `setAllowRSA15KeyTransportAlgorithm(true)`: allows legacy key transport intentionally rejected by default; requires risk acceptance.

**Never place the interceptor after an interceptor with side effects**, data writes, or responses before security header validation. Verify interceptor/mapping ordering and log blocked security events.

## 11. Safely customizing the public SOAP Fault reason

The Spring-WS 4.1.4 API supports `AbstractWsSecurityInterceptor.setExceptionResolver(...)` to handle validation exceptions via a directly configured resolver. This **does not mean** a global domain exception resolver automatically catches every WS-Security failure.

**`SafeWsSecurityFaultResolver.java`**:

```java
package com.example.orders.soapsecurity;

import java.util.Locale;

import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.EndpointExceptionResolver;
import org.springframework.ws.soap.SoapMessage;
import org.springframework.ws.soap.security.WsSecurityValidationException;

public final class SafeWsSecurityFaultResolver
        implements EndpointExceptionResolver {

    @Override
    public boolean resolveException(
            MessageContext context,
            Object endpoint,
            Exception exception) {

        if (!(exception instanceof WsSecurityValidationException)) {
            return false;
        }

        if (!(context.getResponse() instanceof SoapMessage soap)) {
            return false;
        }

        soap.getSoapBody().addClientOrSenderFault(
                "Security validation failed", Locale.ENGLISH);

        return true;
    }
}
```

This code **only produces a generic Fault reason**; it does not validate signatures itself. `MessageContext.getResponse()` may create a response lazily; `addClientOrSenderFault` creates a SOAP 1.1 Client or SOAP 1.2 Sender Fault. When the resolver returns `true`, it means **the exception was handled**, not "the request was verified". The default `handleValidationException` still halts the request by returning `false`.

### 11.1. Limitations of a custom resolver

- `WsSecurityFaultException` has its own `handleFaultException`; do not assume all security failures go through the resolver above.
- XML parsing, TLS, or gateway errors can occur before the security interceptor runs.
- A generic Fault reason does not by itself produce a **WS-Security signed/encrypted Fault**.
- Never put `exception.getMessage()`, certificate Subject DNs, aliases, keystore paths, stack traces, or tokens into a public SOAP Fault.
- If policy requires OASIS-specific fault codes/subcodes, a dedicated implementation and tests are needed; the class above only produces a generic Client/Sender Fault.

### 11.2. Why never let `handleValidationException` return `true`?

In an interceptor handler, returning `true` can allow request processing to continue even though security validation failed. Returning `false` by default **prevents the endpoint/business service from running**; never change it to `true` just because a Fault was written.

### 11.3. Do not emit overly detailed Faults that aid attackers

Reasons like `"Certificate alias partner-prod-a not found"` or `"Incorrect nonce for existing account"` provide exploitable signals. Use a generic reason; classify root causes in controlled **security audit logs** tied to a server-generated correlation ID.

## 12. Signing normal responses when policy requires

Once inbound trust configuration and a server signing key are in place, the bean configuration can add:

```java
@Bean
public Wss4jSecurityInterceptor signedResponseSecurity(
        Crypto trustedCallerCrypto,
        Crypto serverSigningCrypto,
        @Value("${soap.signing.alias}") String signingAlias,
        @Value("${soap.signing.key-password}") String keyPassword) {

    Wss4jSecurityInterceptor security =
            new Wss4jSecurityInterceptor();

    security.setValidationActions("Timestamp Signature");
    security.setValidationSignatureCrypto(trustedCallerCrypto);

    security.setSecureResponse(true);
    security.setSecurementActions("Timestamp Signature");
    security.setSecurementSignatureCrypto(serverSigningCrypto);
    security.setSecurementSignatureUser(signingAlias);
    security.setSecurementPassword(keyPassword);

    security.setExceptionResolver(
            new SafeWsSecurityFaultResolver());

    return security;
}
```

This is a **replacement bean for Section 10**, not a second interceptor attached simultaneously to the same chain. It must be registered via `WsConfigurer` or the applied endpoint mapping; when multiple `Crypto` beans exist, use `@Qualifier` to distinguish the truststore from the signing keystore.

**Imports for this abbreviated snippet:** `org.springframework.context.annotation.Bean`, `org.springframework.beans.factory.annotation.Value`, `org.apache.wss4j.common.crypto.Crypto`, `Wss4jSecurityInterceptor`. Password variables must be loaded from a secret manager/environment—**never hardcoded** in Java or committed configuration files.

### 12.1. Signing key differs from inbound truststore

- `validationSignatureCrypto`: verifies the caller's signature using allowed certificates/trust policies.
- `securementSignatureCrypto`: locates the **server's** private key/certificate to sign responses.
- `securementSignatureUser`: alias of the signing key.
- `securementPassword`: credential unlocking the private key (must be protected in a secret manager).
- `setSecureResponse(true)`: enables the normal-response securement path.
- `securementActions="Timestamp Signature"`: actions executed in the configured order.

**Do not** conclude everything is complete merely because `ds:Signature` is present. Verify the signature is valid and **the signed QNames/IDs** match the contract. WSS4J commonly defaults to signing the SOAP Body if `securementSignatureParts` is unset, yet security policies may also require signing Timestamp or WS-Addressing Headers.

### 12.2. When signed parts must be specified explicitly

The API exposes `setSecurementSignatureParts(String)`. Example illustrating the SOAP 1.1 Body:

```java
security.setSecurementSignatureParts(
    "{}{http://schemas.xmlsoap.org/soap/envelope/}Body");
```

**Never copy the SOAP 1.1 namespace for SOAP 1.2**; SOAP 1.2 uses `http://www.w3.org/2003/05/soap-envelope`. If policy requires `Timestamp`, `wsa:Action`, `wsa:To`, or attachments to be signed as well, add the corresponding parts/attachment callbacks and verify on the wire.

### 12.3. When response signing fails

`handleSecurementException` logs and halts by default. **Never catch that failure to emit an unsigned normal response.** Design health/readiness checks validating the private key, alias, certificate expiry/rotation, HSM, or Crypto provider before accepting traffic.

## 13. Configuring `CryptoFactoryBean` and certificate lifecycles

Spring-WS 4.1.4 provides `org.springframework.ws.soap.security.wss4j2.support.CryptoFactoryBean`, a Spring `FactoryBean<Crypto>`.

Example bean loading a keystore/truststore from configuration:

```java
import java.io.IOException;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.core.io.Resource;
import org.springframework.ws.soap.security.wss4j2.support.CryptoFactoryBean;

@Bean("trustedPartnerCrypto")
public CryptoFactoryBean trustedPartnerCrypto(
        @Value("${soap.truststore.location}") Resource store,
        @Value("${soap.truststore.password}") String password)
        throws IOException {

    CryptoFactoryBean factory = new CryptoFactoryBean();
    factory.setKeyStoreLocation(store);
    factory.setKeyStorePassword(password);
    factory.setKeyStoreType("PKCS12");
    return factory;
}
```

This is a **bean snippet**, not a complete Spring configuration file. To run in practice, you need provisioned keystores/truststores, certificate chain/issuer/subject/revocation validation policies, and passwords from a secret manager. Never deploy using sample documentation passwords.

### 13.1. Certificate info supplied by the client is untrusted initially

A `wsse:BinarySecurityToken` can carry a self-asserted certificate. The server trusts an identity only after verifying the signature, trust chain, certificate constraints/usage, and the actual XML parts processed by the endpoint. Never use a certificate from an **unverified** request to select an encryption recipient or grant tenant access.

### 13.2. Key and certificate rotation is more than swapping a file

- Maintain overlapping trust during the agreed rotation window.
- Enforce certificate expiry and revocation policies.
- If the signing key alias changes, update across nodes/containers in proper sequence.
- Test clients using both old and new certificates during the transition window.
- Never log private keys, key passwords, tokens, or raw `wsse:Security`.
- If a mandatory key is unavailable, the route should **fail readiness/halt processing** rather than running unprotected.

## 14. Encrypt normal responses only for a trusted recipient

WSS4J provides the `Encrypt` action and two primary setters:

```java
security.setSecurementEncryptionCrypto(recipientCrypto);
security.setSecurementEncryptionUser(recipientAlias);
```

When a profile requires both signing and encrypting responses:

```java
security.setSecureResponse(true);
security.setSecurementActions("Timestamp Signature Encrypt");

// Must also configure signing key fully as in Section 12.
security.setSecurementEncryptionCrypto(recipientCrypto);
security.setSecurementEncryptionUser(recipientAlias);
```

`recipientCrypto` must contain the **partner's provisioned/trusted public certificate**, not an arbitrary certificate taken from an unverified request. In a multi-tenant system, mapping the verified principal/partner to the proper certificate must be carefully reviewed and tested so data is never encrypted for the wrong recipient.

### 14.1. Algorithms and processing order are part of the profile

Choose encryption algorithms, key transport (typically preferring RSA-OAEP in compliant profiles), canonicalization, signing/encryption parts, and action order according to policy/compliance and actual support on both sides. Setting `setSecurementActions("Encrypt")` alone does not prove every sensitive element is covered in encrypted parts.

In Spring-WS 4.1.4, inbound RSA PKCS#1 v1.5 key transport is not accepted by default; never lower security with `setAllowRSA15KeyTransportAlgorithm(true)` without formal risk acceptance.

### 14.2. What if no recipient certificate is available?

When the server cannot identify a trusted recipient for encryption:

- **Do not** disable Encrypt and send plaintext.
- **Do not** arbitrarily substitute the server signing certificate as recipient.
- **Do not** pull an arbitrary public certificate from an unverified XML request.
- Halt the response/mark the integration unavailable; resolve trust/key provisioning and retry per policy.

A Fault may not be encryptable if the request itself was rejected before the server verified the recipient identity. That is why many security profiles use generic Faults over a trusted transport or suppress responses for certain security failures.

## 15. `handleFault` does not protect Faults by default

The `AbstractWsSecurityInterceptor` 4.1.4 API documentation states clearly:

```text
Server handleResponse(context, endpoint)
  → normal response is secured if secureResponse=true.

Server handleFault(context, endpoint)
  → returns true by default; Faults are NOT secured.

Client handleResponse(context)
  → normal response is validated if validateResponse=true.

Client handleFault(context)
  → returns true by default; Faults are NOT validated.
```

### 15.1. Normal response path versus business Fault path

```text
Successful GetOrder:
  endpoint builds response
  → server handleResponse → sign/encrypt (if configured)
  → client handleResponse → validate

OrderNotFoundException:
  EndpointExceptionResolver creates SOAP Fault
  → server handleFault → stock WSS4J DOES NOT sign/encrypt
  → client handleFault → stock WSS4J DOES NOT validate
```

If security policy requires **business Faults to be signed as well**, simply setting `secureResponse=true` on the interceptor is **not enough**.

### 15.2. Security validation Faults may not traverse the same callback chain

When security validation fails inside `handleRequest`, the interceptor can create a Fault and return `false` before the endpoint is invoked. Do not assume every downstream `handleFault` callback or custom post-processing runs in this case.

### 15.3. When policy requires signed/encrypted Faults

You must design a **dedicated Fault-processing path**:

1. Identify clearly which Fault categories require protection (business, security, SOAP protocol).
2. Ensure a server signing key is available independently of whether the caller was verified.
3. If encryption is required, use only a trusted/provisioned recipient public key.
4. Select the component that signs/encrypts after the Fault is built yet **before sending**, without creating an infinite re-signing loop if securement fails.
5. Cover Faults from missing WS-Security headers, invalid signatures, business exceptions, and outbound securement errors that the architecture can handle.
6. On the client, build a corresponding **Fault verification path**; the stock WSS4J interceptor's `handleFault` does not validate them.
7. Test signature references, signed/unsigned tampering, keystore outages, SOAP 1.1/1.2, and interoperability with the partner's stack.
8. If the current stack **cannot meet the policy**, never claim conformance or expose routes requiring protected Faults.

**Never** blindly override `handleFault` and call `handleResponse` without verifying lifecycle/final methods, double signing, fault representation, and trust. That is not a default behavior promised by Spring-WS.

## 16. Unsigned Faults: under which profiles are they acceptable?

Some B2B integrations agree on generic security Faults carrying no WS-Security signature when a request lacks an authenticated identity. This can be acceptable **only when**:

- The transport channel is appropriately secured per policy and every hop has been reviewed.
- The Fault contains no business data, user/tenant information, or crypto details.
- The client treats it as an **end-to-end unverified Fault**, never using it as proof of authorization.
- The profile clearly documents when unsigned Faults are allowed.
- No downgrade is triggered by a caller-supplied request header.

Example of a sufficiently generic reason:

```xml
<faultstring>Security validation failed</faultstring>
```

Remember that a reverse proxy may terminate TLS and open a separate internal connection; receiving a Fault over HTTPS does not by itself prove an end-to-end SOAP message signature.

### 16.1. When OASIS permits returning no Fault

OASIS WS-Security recognizes that some security failures may **return no response** to reduce oracle or Denial of Service risks. If your profile requires a specific SOAP Fault, ensure the implementation supports it and transport layers do not block it beforehand.

### 16.2. When unsigned Faults cannot be used

If the contract/WS-SecurityPolicy states **all responses including Faults must be signed**, never silently send unsigned Faults just because the library defaults that way. Implement a policy-compliant solution or refuse to support that integration until both parties agree on an updated contract.

## 17. Fault signing must be paired with client-side Fault verification

Signed output is only **half** of the policy.

In Spring-WS 4.1.4 on the client side, default `handleFault(MessageContext)` returns `true` **without running validation**. Therefore:

- A Fault containing `ds:Signature` does not prove the client checked the signature.
- `SoapFaultClientException` may be thrown when the parser reads a SOAP Fault; that exception does not mean the Fault is trusted.
- If a Fault influences payment decisions, transaction state, or retries, require independent verification before trusting its details.

### 17.1. Approach when signed Faults are mandatory

You must implement and test a **security-aware fault-processing component** on the client before interpreting Faults, matching the agreed security policy. This may be a custom `ClientInterceptor.handleFault`, a dedicated security adapter, or a full-featured SOAP stack/profile. Calling WSS4J APIs must verify signed parts per policy, not merely check for the existence of a Signature element.

If verification fails, **fail closed**: never use untrusted Fault details for business decisions.

### 17.2. Never disable `validateResponse` to work around compatibility errors

Disabling validation weakens **normal response** security, whereas stock client Faults already take a different path. Resolve issues via an agreed profile, proper keys/algorithms, and a Fault verification path—never by lowering security standards.

## 18. Configuring WS-Security on the SOAP client

`WebServiceTemplate` can register `Wss4jSecurityInterceptor` as a `ClientInterceptor`. Abbreviated configuration:

```java
Wss4jSecurityInterceptor clientSecurity =
        new Wss4jSecurityInterceptor();

clientSecurity.setSecureRequest(true);
clientSecurity.setSecurementActions("Timestamp Signature");
clientSecurity.setSecurementSignatureCrypto(clientSigningCrypto);
clientSecurity.setSecurementSignatureUser(clientSigningAlias);
clientSecurity.setSecurementPassword(clientKeyPassword);

clientSecurity.setValidateResponse(true);
clientSecurity.setValidationActions("Timestamp Signature");
clientSecurity.setValidationSignatureCrypto(serverTrustCrypto);

template.setInterceptors(
        new org.springframework.ws.client.support.interceptor.ClientInterceptor[] {
            clientSecurity
        });
```

This snippet assumes an enclosing method/config already providing `template`, `Crypto`, alias, password, and dependency injection; **it is not a standalone Java file**. You must also configure the sender/TLS, WSDL binding, JAXB, SOAPAction, timestamp strictness, and keystore trust.

### 18.1. When the server returns a SOAP Fault

`SoapFaultMessageResolver` may throw:

```java
org.springframework.ws.soap.client.SoapFaultClientException
```

From that object, the client can read the SOAP Fault code/reason at the XML parser level, **without default proof that a WS-Security signature was verified**. Do not catch the exception and return an empty `GetOrderResponse`. Separate security validation, business Faults, and HTTP/TLS errors.

### 18.2. Replay protection and idempotency are distinct

Timestamps/nonces/replay caches block certain replays of the exact same message. However, a client can generate **two fresh valid requests** for the same write operation. Thus `SubmitOrder`/`CancelOrder` still need idempotency keys, transaction boundaries, and reconciliation when timeouts, Faults, or dropped connections occur.

## 19. Interaction with a business `EndpointExceptionResolver`

A WS-Security failure occurs in the interceptor **before the endpoint**. A business exception typically arises **after the request has been verified**. Hence their handling paths and information policies differ.

### 19.1. Same SOAP Body, two different failures

Suppose:

```xml
<ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
    <ord:orderId>ORD-000042</ord:orderId>
</ord:GetOrderRequest>
```

- **Invalid signature**: the request is rejected by the security interceptor; `OrderLookupService` is not called.
- **Valid signature but order does not exist**: the application service may throw `OrderNotFoundException`, mapped by the domain `EndpointExceptionResolver` to `OrderNotFoundFault`.
- **Valid signature but caller lacks tenant permission**: the authorization layer rejects per policy without leaking whether the order exists.
- **Request blocked with 413 at gateway**: Spring-WS never even reads the SOAP request to produce an application Fault.

### 19.2. Do not reuse business Faults for security failures

Contraindicated pattern:

```text
Wss4jSecurityValidationException
    → OrderNotFoundFault
```

Wrong on two counts: it conflates security root causes with business errors, and it may let an attacker infer resource existence or system behavior from responses. Define a separate policy for security failures.

### 19.3. Business exception resolvers do not automatically cover every error

`Wss4jSecurityInterceptor` handles certain failures with its own protected handlers. The Spring-WS API provides `setExceptionResolver(...)` for validation failures, yet that does not turn transport/XML/securement exceptions into domain exceptions. When troubleshooting, identify **which callback actually ran** before adjusting global resolver ordering.

## 20. Role of `mustUnderstand`, actor, and role

A `wsse:Security` SOAP header commonly carries `soap:mustUnderstand`:

```xml
<soap:Header
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd">
  <wsse:Security soap:mustUnderstand="1">
    <!-- Timestamp, BinarySecurityToken, Signature... -->
  </wsse:Security>
</soap:Header>
```

If a SOAP node receives a mandatory header targeted at it that it does not understand, the SOAP protocol may require a **MustUnderstand Fault**. That is not necessarily an invalid signature. When actor/role attributes are used to target security headers, ensure the server processes **the exact header targeted at this node**, rather than treating a `wsse:Security` element under a different role as proof the request was verified.

### 20.1. Distinguishing the two cases

| Scenario | Nature |
| --- | --- |
| Node does not understand a `mustUnderstand` header | SOAP protocol/header processing; likely a MustUnderstand Fault. |
| Node understands WS-Security header, yet signature/digest/timestamp fails | WS-Security validation failure; Fault or rejection per policy. |

### 20.2. Do not "fix" errors by turning off `mustUnderstand` arbitrarily

`Wss4jSecurityInterceptor.setSecurementMustUnderstand(boolean)` controls the `mustUnderstand` attribute on outbound security headers. Disabling it to make a partner error go away may mask **role, namespace, SOAP version, or missing WSS4J support** issues. Evaluate the profile before changing it.

## 21. WS-Addressing and protecting routing metadata

Many integrations use all three together:

- SOAP 1.1 HTTP `SOAPAction`.
- WS-Addressing SOAP Headers `wsa:Action`, `wsa:To`, or `wsa:ReplyTo`.
- WS-Security signature over the SOAP Body and selected headers.

### 21.1. Actions are not authentication proof

A client can set `SOAPAction` arbitrarily. If a gateway uses the action to route to operations with different policies, enforce consistency across **action/payload/signed headers**. Never let a request pick a security-bypass branch just by altering a header.

### 21.2. When the security profile requires signing `wsa:Action`

`setSecurementSignatureParts(...)` must specify the exact QName/namespace and URI references per WSS4J conventions; do not sign only the Body assuming routing headers are automatically protected. Between SOAP 1.1 and SOAP 1.2, header namespaces and bindings can differ.

### 21.3. Out-of-band replies/faults

If `wsa:ReplyTo` or `wsa:FaultTo` directs responses to another endpoint, the reply no longer travels solely back over the original HTTP connection. Enforce **destination allowlists**, client certificate/HTTP sender policies, and SSRF controls; never send signed/encrypted data to a self-asserted URI before verifying sender/trust and routing rules.

A signed Fault sent to the wrong recipient is still a security breach.

## 22. MTOM/attachments and verification failures

In SOAP with Attachments or MTOM/XOP, binary bytes may reside in MIME parts. A `ds:Signature` over a SOAP Body containing:

```xml
<xop:Include
    href="cid:pdf-42@example.test"
    xmlns:xop="http://www.w3.org/2004/08/xop/include"/>
```

does not automatically guarantee the PDF attachment was signed per security profile.

### 22.1. Failure modes

- Missing attachment or swapped Content-ID.
- Valid SOAP Body signature while the binary part was modified.
- Multiple MIME parts reusing duplicate Content-IDs, causing parser and security validator disagreement.
- XML Signature Wrapping leading the validator to check a different element than business logic consumes.
- Large files or compressed archives exhausting memory before WSS4J runs.
- Response signing/encryption failing when the MTOM serializer does not support signed attachments required by policy.

### 22.2. What must be verified?

1. Which data/parts belong to the signature reference set?
2. Are IDs/CIDs/QNames canonicalized and resolved consistently?
3. If an attachment signature profile is used, are callbacks/configs properly set and tested against real bytes?
4. If a signed file hash is used, is the hash computed from the actual bytes and checked against signed metadata?
5. Do MIME packaging and HTTP transport enforce size and part-count limits?

Spring-WS 4.1.4 exposes `Wss4jSecurityInterceptor.setAttachmentCallbackHandler(...)`, yet having the setter does not guarantee every WS-Security attachment scenario works properly. Test with real WSS4J/MTOM/security profiles.

## 23. Safe logging, metrics, and diagnostics

An application needs to know what failed to fix keystores/clocks/trust, yet **must never turn SOAP Faults into a disclosure channel for verification internals**.

### 23.1. Internal audit event examples

```text
correlationId=d841...
operation=GetOrder
stage=WS_SECURITY_REQUEST_VALIDATION
outcome=REJECTED
internalCategory=SIGNATURE_VERIFICATION_FAILED
partnerAlias=approved-erp
soapVersion=SOAP_11
durationMs=18
```

Another example:

```text
correlationId=d842...
stage=WS_SECURITY_RESPONSE_SECUREMENT
outcome=FAILED
internalCategory=SERVER_SIGNING_KEY_UNAVAILABLE
responseReleased=false
```

**These are log templates only**; never log raw XML signatures, raw UsernameTokens, secrets, key passwords, private keys, sensitive SOAP payloads, or certificate bytes. Partner/alias references must also obey personal-data and log-retention policies.

### 23.2. Recommended metrics

| Metric | Meaning |
| --- | --- |
| `soap_wssec_validation_failed_total` | Requests failing validation, grouped by safe internal reason. |
| `soap_wssec_securement_failed_total` | Responses failing outbound securement. |
| `soap_wssec_unsigned_fault_total` | Faults sent without WS-Security protection when profile permits. |
| `soap_wssec_invalid_signed_parts_total` | Requests rejected for invalid/missing signed parts. |
| `soap_wssec_replay_rejected_total` | Rejections from replay/nonce/timestamp policies. |
| `soap_wssec_key_readiness` | Health of server key material and trust setup. |
| `soap_fault_verification_failed_total` | Faults rejected by client verification when a dedicated Fault check path exists. |

Metric labels should include only normalized operation/profile/error-class values. Never put raw tokens, full certificate Subject DNs, Content-IDs, request UUIDs, or error messages into metric labels, as that leaks data or causes cardinality explosion.

### 23.3. Public Fault vs. internal audit

| Attribute | Public SOAP Fault | Server audit |
| --- | --- | --- |
| Security error occurred? | May state generically "Security validation failed". | Records internal failure class per policy. |
| Certificate alias/path? | No. | May record normalized alias; never log password/private key. |
| User/tenant identity? | Only when verified and contract allows. | Restricted by access control and retention. |
| Correlation ID? | May include server-generated ID if contract permits. | Included for correlation. |
| Full raw request? | No. | Off by default; only via approved capture procedures. |

## 24. Testing SOAP security failures on the server

### 24.1. Testing with `MockWebServiceClient`

Spring-WS Test supports `withSoapEnvelope(Source)` to send a complete SOAP Envelope including Headers rather than only a payload. Example:

```java
import static org.springframework.ws.test.server.RequestCreators.withSoapEnvelope;
import static org.springframework.ws.test.server.ResponseMatchers.clientOrSenderFault;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;
import org.springframework.ws.test.server.MockWebServiceClient;
import org.springframework.xml.transform.StringSource;

@SpringJUnitConfig(classes = TestSoapSecurityConfiguration.class)
class WsSecurityFaultTest {

    @Autowired
    ApplicationContext context;

    @Test
    void rejectsMissingRequiredSecurityHeader() {
        String envelope = """
            <soap:Envelope
              xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
              xmlns:ord="urn:example:orders:v1">
              <soap:Body>
                <ord:GetOrderRequest>
                  <ord:orderId>ORD-000042</ord:orderId>
                </ord:GetOrderRequest>
              </soap:Body>
            </soap:Envelope>
            """;

        MockWebServiceClient client =
                MockWebServiceClient.createClient(context);

        client.sendRequest(
                withSoapEnvelope(new StringSource(envelope)))
              .andExpect(clientOrSenderFault(
                      "Security validation failed"));
    }
}
```

**Precondition:** `TestSoapSecurityConfiguration` is a real test context containing `@EnableWs`, endpoint mapping for `GetOrderRequest`, the WSS4J interceptor as in Section 10, test trust Crypto, and `SafeWsSecurityFaultResolver`. Because it is not fully defined inside the snippet, this is an **integration test skeleton to wire with your project's test configuration**, not a standalone runnable file.

For rigorous security tests, add a `spy/mock` application service and verify `getOrder` **was not invoked** when WS-Security validation fails. Asserting only HTTP/SOAP Faults is insufficient to prove no side effects occurred.

### 24.2. Negative tests with synthetic test data

| Test | Variation | Expected outcome |
| --- | --- | --- |
| Missing security header | Omit `wsse:Security` from a signed-required request. | Reject; endpoint never runs. |
| Invalid signature | Sign validly with test key, then alter signed Body content. | Reject; no side effects. |
| Wrong certificate | Use key outside the trust policy. | Reject without leaking trusted certificate details. |
| Wrong signed parts | Sign an arbitrary Header while omitting required Body. | Reject even though `ds:Signature` exists in XML. |
| Expired Timestamp | `Expires` in the past. | Reject per timestamp policy. |
| Future Timestamp | `Created` beyond allowed clock skew. | Reject. |
| Replay | Resend the same token/signature within the replay window. | Reject per replay policy if enabled. |
| Invalid UsernameToken | Invalid password digest/nonce. | Reject without revealing valid usernames. |
| Missing decryption key | Server lacks required private key. | No plaintext fallback; readiness/secure failure. |
| Unsupported key transport | Use an algorithm rejected by profile. | Reject; never auto-enable weak algorithms. |
| SOAP 1.2 vs SOAP 1.1 | Incompatible Envelope/binding mismatch. | Layer-appropriate protocol/transport error, not a domain Fault. |
| Business Fault after valid signature | Service throws `OrderNotFoundException`. | Typed WSDL Fault with profile-compliant Fault security. |

**Never** use payloads with production certificates/private keys to build negative tests. Run these tests with ephemeral/test keystores, stubbed HTTP, and bounded message sizes in authorized environments.

### 24.3. Testing Fault reasons for zero leakage

Suppose a validation exception message contains `"Cannot open C:/secrets/server-sign.p12"`. The public SOAP Fault must contain only the generic reason. Tests should assert the response **does not contain** `C:/secrets`, tokens, SQL, stack traces, or raw usernames. Never swap in raw exception messages for convenience.

## 25. Testing normal responses for proper signature/encryption

After producing a normal response in an endpoint:

1. Test client sends a valid signed request using WSS4J/test keystore.
2. Server verifies successfully and executes the application service.
3. Server `handleResponse` signs and/or encrypts per `securementActions`.
4. Client decrypts if profile requires, verifying the signature against an **independent test truststore**.
5. Verify signed reference URIs point to the **exact SOAP Body and Headers** consumed by the application.
6. Tamper with a signed byte/field on the wire and verify the client **rejects** it.
7. Test expired/untrusted certificates and missing signing keys.
8. Test parallel requests, timestamp skew, and replay/nonce cache scope.

**Never rely solely on XPath `//*[local-name()='Signature']` to check signature presence.** Any client can insert an element named Signature. You must execute real WSS4J signature validation matching the security profile.

### 25.1. Testing protected vs. unprotected Faults per profile

The test matrix should explicitly capture:

| Fault kind | Server signs? | Client verifies? | Expected outcome |
| --- | --- | --- | --- |
| Generic security Fault, profile allows unsigned | No | No, yet client recognizes Fault is unverified | Reports generic failure only; never trusts details as authenticated data. |
| Business Fault, profile does not require signed Fault | No | No | Client handles typed Fault while maintaining trust boundaries. |
| Business Fault, profile **requires** signed Fault | Yes, via implemented dedicated path | Yes, via Fault verification path | Verification passes; tampering test fails. |
| Security Fault requiring signature while server lacks signing key | Cannot emit protected Fault | N/A | Fail closed/do not claim conformance; never leak plaintext data. |
| Encrypted Fault, unverified recipient cert | Insufficient basis to pick key | N/A | Reject rather than encrypting to the wrong recipient. |

Never alter client expectations without testing interoperability across different SOAP stacks (Apache CXF/JAX-WS/.NET WCF) when interacting with real partners.

## 26. Testing over real HTTP/TLS/MTOM, not just mock dispatchers

`MockWebServiceClient` exercises the Spring ApplicationContext and dispatcher, yet **does not create real HTTP/TLS sockets**. It may miss:

- mTLS handshakes and truststores/keystores on reverse proxies.
- HTTP 400/401/403/413, `Content-Type`/SOAPAction, and gateway redirects.
- WS-Addressing ReplyTo/FaultTo dispatched over a separate transport.
- Chunked framing and SOAP 1.1/1.2 binding interoperability.
- Key rotation and HSM/remote-signing providers.
- MTOM attachments/signature references on the MIME wire.
- Client-side `handleFault` validation **absent from stock behavior**.

Therefore, run end-to-end tests with real senders/receivers, test keystores, and partner profiles; document when no SOAP Fault is expected so you do not misdiagnose `EndpointExceptionResolver`.

### 26.1. Classifying client failures during debugging

```text
Client receives error
  ↓
Is there an HTTP response?
  ├─ No: TLS/connection/timeout/transport failure.
  └─ Yes:
      ├─ HTTP error without SOAP Envelope:
      │     gateway/transport policy.
      └─ Contains SOAP Envelope:
          ├─ Normal response:
          │     validateResponse / decrypt / verify signed parts.
          └─ SOAP Fault:
                stock handleFault does not validate.
                does the profile allow unsigned Faults?
                if not, Fault-specific verification is required.
```

### 26.2. Attention to write-operation state

For `SubmitOrder` or `CancelOrder`, if the server commits and then response signing fails, the client may only observe a timeout or closed connection. Never assume the transaction rolled back. Implement idempotency keys, status lookup, and reconciliation; never retry blindly simply because no signed normal response arrived.

## 27. Troubleshooting by layer and callback

| Symptom | Possible cause | First thing to check |
| --- | --- | --- |
| SOAP Fault `Security validation failed` even on valid request | Misconfigured validationActions/part order/algorithm or trust config. | Safe WSS4J debug logs, signed reference tests. |
| Endpoint runs without WS-Security header | Validation disabled, skip-if-no-header enabled, or interceptor not applied. | `WsConfigurer`/endpoint mapping, bean order, negative tests. |
| Signature present yet modified Body is processed | Body omitted from signed parts or XML Signature Wrapping. | Verify reference IDs and elements consumed by application. |
| Signature validation fails even with cert in request | Untrusted certificate, invalid signature, or constraint mismatch. | Truststore/chain/validation policy. |
| Fresh timestamp rejected | Clock skew, TTL, timestamp strictness, or replay. | Time synchronization and configured limits. |
| Replay succeeds across another node | Cache is local-only in a cluster. | Replay cache sharing/TTL. |
| SOAP Fault leaks keystore path | Default validation Fault reason uses exception message. | Generic safe resolver/handler; response redaction tests. |
| Valid Security Fault yet unsigned | Default `handleFault` does not secure Faults. | Contract/profile; dedicated Fault protection path if required. |
| Client accepts tampered signed Fault | Stock client `handleFault` does not validate Faults. | Fault-specific verification path/tampering test. |
| Server success response unsigned | Missing securementActions/crypto or interceptor skipped. | `secureResponse`, `handleResponse`, bean chain. |
| Response signing fails yet client receives plaintext success | Insecure custom fallback code. | Remove plaintext fallback; fail closed. |
| Encrypted for wrong client | Recipient cert chosen from unverified input. | Recipient mapping keyed by authenticated partner. |
| Client cannot decrypt response | Wrong recipient cert/private key/algorithm profile. | Encryption user, Crypto, key transport, signed/encrypted parts. |
| SOAP 1.1 test passes, SOAP 1.2 fails | Different Fault XML/binding/namespace/role. | Envelope version, Content-Type, Code/Subcode. |
| `MustUnderstand` Fault instead of `FailedCheck` | SOAP node doesn't understand or role/actor mismatch. | WS-Security Header namespace/role/mustUnderstand. |
| HTTP 413 with no SOAP Fault | Gateway/connector rejected before dispatcher. | HTTP request size policy, proxy logs. |
| mTLS handshake fails | TLS trust, client cert/expiry/protocol. | TLS transport, not WSS4J resolver. |
| Server sent SOAP Fault yet client retries infinitely | Client treats every Fault as transient. | Fault taxonomy + retry policy + idempotency. |
| Signed MTOM yet binary unprotected | Signature only covers Body/reference. | Attachment signature/hash policy and MIME tests. |
| `SoapFaultClientException` assumed to be a trusted Fault | Parser reads Fault without checking WS-Security. | ClientInterceptor Fault callback and trust boundary. |

### 27.1. Concise investigation sequence

```text
1. Did the failure come from HTTP/TLS or a SOAP Envelope?
2. Was the endpoint mapped and did the WSS4J interceptor execute?
3. Do ValidationActions match the contract?
4. Are the Body + required headers actually signed?
5. Are the certificate chain/alias, clock skew, and replay cache valid?
6. Did handling enter handleValidationException, handleFaultException,
   handleSecurementException, or a business resolver?
7. Do the Fault code/reason fit the SOAP version and public policy?
8. Does the contract require this Fault to be signed/encrypted?
9. If so, does the client ACTUALLY verify/decrypt Faults?
10. Are side effects, rollbacks, and retries/idempotency safe?
```

## 28. Anti-patterns to avoid

### 28.1. "`ds:Signature` is present, so the message is authenticated"

False: signatures can be forged, invalid, cover the wrong parts, or use untrusted certificates. Always verify WSS4J signature, signed parts, and authenticated identity.

### 28.2. "On invalid WS-Security, catch the exception and run the endpoint anyway"

False: validation failures must **block** business execution. Never override `handleValidationException` to return `true`.

### 28.3. "All Faults go through the domain `EndpointExceptionResolver`"

False: WSS4J has its own protected handlers; HTTP/TLS/parse failures may happen outside the Spring-WS SOAP dispatcher.

### 28.4. "`secureResponse=true` signs SOAP Faults too"

False for stock `AbstractWsSecurityInterceptor.handleFault` in Spring-WS 4.1.4.

### 28.5. "`validateResponse=true` verifies SOAP Faults too"

False for stock client `handleFault` in Spring-WS 4.1.4.

### 28.6. "If no trusted recipient cert exists, just send plaintext"

False when policy mandates Encrypt. Fail closed; never downgrade.

### 28.7. "Client sends `X-Allow-Unsigned-Fault`, so allow it"

False: an untrusted request header must never weaken server security policy.

### 28.8. "Log raw Security Headers for faster debugging"

This can expose UsernameTokens, certificates, secrets, or sensitive payloads. Use reason categories, correlation IDs, log masking, and retention limits.

### 28.9. "The TLS certificate is the WS-Security signature certificate"

Not necessarily. TLS protects the channel/hop while XML signatures protect selected message parts; keys and trust policies may differ.

### 28.10. "Enabling WSS4J suffices to protect all attachments"

Untrue unless attachment bytes are covered by signed parts/an attachment security profile.

### 28.11. "Disable BSP, RSA policy, or strict checks for compatibility"

That is a security-impacting policy change; do it only after formal risk assessment and regression tests, never as a default workaround.

### 28.12. "A SOAP Fault implies transaction rollback"

No. The server may commit before response securement fails. Idempotency and reconciliation are required.

## 29. Practice exercises and answers

### Exercise 1 — Validation vs. securement

An incoming request has an invalid signature, and an outgoing response fails to sign because the server lost its private key. Which handler handles each error?

**Answer:** Request validation failures go through `handleValidationException` (or `handleFaultException` for specialized fault types). Response signing failures go through `handleSecurementException`. Neither guarantees a SOAP Fault by default.

### Exercise 2 — SOAP 1.1/1.2

The default validation handler creates a Client Fault in SOAP 1.1. In SOAP 1.2, what is the corresponding code?

**Answer:** `Sender`. SOAP 1.2 uses `env:Code/env:Value` and `env:Reason/env:Text`, unlike SOAP 1.1's `faultcode/faultstring`.

### Exercise 3 — OASIS-specific subcodes

A partner requires SOAP 1.2 `env:Sender` with a `wsse:FailedCheck` subcode. Is configuring `SafeWsSecurityFaultResolver` from Section 11 sufficient?

**Answer:** No. That example creates a **generic Sender Fault**. Producing a `wsse:FailedCheck` subcode requires implementing and testing the full SOAP 1.2 Fault profile, not just changing the reason text.

### Exercise 4 — Fault signing

The server sets `secureResponse=true` and `securementActions="Signature"`. Can you assert that a Fault thrown from `OrderNotFoundException` is signed?

**Answer:** No. Default `handleFault` does not secure Faults; a dedicated path is needed if policy requires it.

### Exercise 5 — Client verification

The client sets `validateResponse=true` and receives a SOAP Fault containing `ds:Signature`. Can the signature be assumed verified?

**Answer:** No. Stock client `handleFault` returns `true` without validating. If policy requires it, a Fault-specific verification path is mandatory.

### Exercise 6 — Missing WS-Security Header

A route requires a signature, yet `setSkipValidationIfNoHeaderPresent(true)` is set. What is the risk?

**Answer:** Validation is skipped whenever the header is omitted, letting the endpoint process policy-violating requests. Keep it `false` and write negative tests.

### Exercise 7 — Lost private key

An endpoint returns customer data, and response signing fails. Should it fall back to returning an unsigned SOAP response so the client still works?

**Answer:** No. When the contract requires signatures, halt/fail closed and alert operations rather than transmitting unprotected data.

### Exercise 8 — Recipient selection

A client's signature is invalid, yet the message carries a `BinarySecurityToken` containing a public certificate. Should the server encrypt the Fault for that certificate?

**Answer:** An untrusted self-asserted certificate cannot be treated as a trusted recipient identity. Use only provisioned/verified key mappings per policy; return a generic Fault or halt per profile.

### Exercise 9 — WSDL fault types

`OrderNotFoundException` is thrown by business logic and `Wss4jSecurityValidationException` arises from an invalid signature. Should both return `OrderNotFoundFault`?

**Answer:** No. Typed WSDL business Faults apply only to business errors after request verification; handle security failures separately to avoid leaking order/tenant existence.

### Exercise 10 — Authenticated but unauthorized caller

The signature is valid and the certificate is trusted, yet the caller lacks permission to cancel the order. May `CancelOrder` run?

**Answer:** No. Signature verification is not authorization over operations, tenants, and resources.

### Exercise 11 — Timestamp replay

An old SOAP request has a valid signature, yet its timestamp has expired. Should it be accepted because the signature checks out?

**Answer:** No. Enforce timestamp validity windows and replay caches per security profile, not just signature bytes.

### Exercise 12 — Signed parts

A SOAP Body contains two elements sharing the same ID or an attacker-injected payload, while the signature covers only a copy unused by the endpoint. What is the risk?

**Answer:** XML Signature Wrapping / ID ambiguity. Verify that the XML nodes actually consumed by the application match the signed references—not just that a Signature node exists.

### Exercise 13 — HTTPS and signed Faults

A partner requires end-to-end signed Faults, yet the application merely runs HTTPS through a gateway and emits unsigned Faults. Does it comply?

**Answer:** No. HTTPS protects TLS hops only; it does not replace contract-mandated SOAP Fault signatures.

### Exercise 14 — SOAP Fault vs. TLS error

An mTLS handshake fails and the client receives no SOAP Envelope. Does this mean `handleValidationException` is misconfigured?

**Answer:** Not necessarily. The failure happens at TLS before SOAP processing; the WSS4J interceptor cannot be relied upon to produce a Fault here.

### Exercise 15 — Signature confirmation

WSS4J enables signature confirmation by default. Should it be disabled if a legacy client is incompatible?

**Answer:** Only after reviewing the WS-Security profile, interoperability, and risks. Never disable unconditionally; align supported capabilities on both sides.

### Exercise 16 — Information disclosure in Faults

One Fault returns `"Certificate alias client-a trusted, nonce expired"` while another says `"username not found"`. What is the risk?

**Answer:** It creates an oracle distinguishing credential and account states; use a uniform public reason and keep details in controlled logs.

### Exercise 17 — Business commit and response signing

`SubmitOrder` commits to the database, then response signing fails. The client times out and retries. Can duplicate orders occur?

**Answer:** Yes. A WS-Security securement failure does not roll back an already committed transaction; idempotency keys and reconciliation are required.

### Exercise 18 — MTOM signed attachments

The SOAP Body is signed and `xop:Include` references a PDF. Can you conclude the PDF bytes are protected?

**Answer:** No. Verify attachment signature policies or signed hashes validated against the actual bytes.

## 30. Checklist before deploying WS-Security to production

- [ ] XSD/WSDL/WS-SecurityPolicy clearly specify request, normal response, business Fault, and security Fault requirements.
- [ ] Compatible SOAP 1.1/1.2 binding, WS-Addressing Action, actor/role, and mustUnderstand settings are selected.
- [ ] WSS4J interceptor is attached to all intended routes/endpoint mappings, ordered before side effects.
- [ ] `validationActions` checks required Signature, Timestamp, UsernameToken, and Encrypt actions per profile.
- [ ] Missing headers are rejected; skip-if-no-header is disabled on protected operations.
- [ ] BSP, strict action checking, or RSA key transport policies are never relaxed without risk acceptance.
- [ ] Inbound signatures are verified using caller-appropriate trust configurations; certificate chains/constraints/revocation are evaluated.
- [ ] Signed parts cover the exact SOAP Body and headers consumed by the application, preventing XML Signature Wrapping.
- [ ] Timestamp TTL/clock skew/replay cache suit the cluster topology and profile.
- [ ] Verified principals are mapped to operation/tenant/resource authorization.
- [ ] Public validation Fault reasons omit exception messages, keystore aliases/paths, and tokens.
- [ ] `handleValidationException`, `handleFaultException`, and `handleSecurementException` behavior has been verified.
- [ ] HTTP/TLS/parse/security exceptions are not left to a global domain resolver alone.
- [ ] Required signed/encrypted normal responses configure `securementActions`, Crypto, key aliases, and trusted recipient certificates properly.
- [ ] No plaintext/unsigned fallback exists when mandatory securement fails.
- [ ] Readiness/monitoring detects certificate expiry, missing keys, and HSM outages while supporting rotation.
- [ ] Team understands server default `handleFault` does not secure Faults.
- [ ] Team understands client default `handleFault` does not validate Faults.
- [ ] When signed Faults are mandatory, **both server and client implement dedicated paths tested against tampering**.
- [ ] When generic unsigned Faults are permitted, the profile specifies trust boundaries and allowable public messages.
- [ ] Unverified request certificates or headers are never used to select encryption recipients or security policies.
- [ ] SOAP Fault codes/reasons conform to SOAP version and WS-Security profile without masquerading as business Faults.
- [ ] Negative tests cover invalid signatures, untrusted certs, expired/future timestamps, replay, missing headers, and policy mismatches.
- [ ] Positive tests cover signed/encrypted normal responses, exact signed parts, and algorithms.
- [ ] Tests cover SOAP 1.1/1.2, MTOM/attachments, mTLS/gateways, and partner SOAP clients.
- [ ] XML/MIME body size limits prevent parser OOM before the security interceptor runs.
- [ ] Logs/metrics exclude raw `wsse:Security`, private keys, SOAP payloads, and unnecessary PII.
- [ ] Write operations implement idempotency and transaction/reconciliation when responses drop or securement fails.
- [ ] Regression suites re-verify Fault handling and protection behavior upon Spring-WS/WSS4J/JDK upgrades.

## 31. Official references

WSS4J/interceptor behaviors in this lesson were verified against **Spring Web Services 4.1.4**. When using another version, consult its Javadocs and check changes affecting `handleFault`, algorithms, SecurityPolicy, and message factories.

1. [Spring Web Services 4.1.4 Reference — Securing Your Web services with Spring-WS](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/#security) — `Wss4jSecurityInterceptor`, validation/securement actions, certificates, signatures, encryption, and `Security Exception Handling`.
2. [Spring-WS 4.1.4 — AbstractWsSecurityInterceptor API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/soap/security/AbstractWsSecurityInterceptor.html) — four boolean flags, `handleRequest`, `handleResponse`, server/client `handleFault`, and error handlers.
3. [Spring-WS 4.1.4 — Wss4jSecurityInterceptor API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/soap/security/wss4j2/Wss4jSecurityInterceptor.html) — `validationActions`, `securementActions`, signature/encryption Crypto, timestamps, signature confirmation, strict action checking.
4. [Spring-WS 4.1.4 — WsSecurityValidationException](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/soap/security/WsSecurityValidationException.html) — validation exception hierarchy.
5. [Spring-WS 4.1.4 — WsSecuritySecurementException](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/soap/security/WsSecuritySecurementException.html) — outbound securement exception hierarchy.
6. [Spring-WS 4.1.4 — WsSecurityFaultException](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/soap/security/WsSecurityFaultException.html) — WS-Security fault exception hierarchy.
7. [Spring-WS 4.1.4 — CryptoFactoryBean](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/soap/security/wss4j2/support/CryptoFactoryBean.html) — building WSS4J `Crypto` from keystores/truststores.
8. [Spring-WS 4.1.4 — SoapBody API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/soap/SoapBody.html) — creating SOAP 1.1 Client / SOAP 1.2 Sender Faults.
9. [Spring-WS 4.1.4 — MessageContext API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/context/MessageContext.html) — lazily created request/response handling.
10. [Spring-WS 4.1.4 — MockWebServiceClient and RequestCreators](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/test/server/MockWebServiceClient.html) — testing the Spring-WS dispatcher with full SOAP Envelopes.
11. [Spring-WS 4.1.4 — ResponseMatchers](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/test/server/ResponseMatchers.html) — `clientOrSenderFault`, `serverOrReceiverFault`, XPath, and SOAP Envelope matchers.
12. [Spring-WS 4.1.4 — SoapFaultClientException](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/soap/client/SoapFaultClientException.html) — SOAP Fault parsed by the client, not by itself proof of signature validation.
13. [OASIS — WS-Security: SOAP Message Security 1.1.1](https://docs.oasis-open.org/wss-m/wss/v1.1.1/cs01/wss-SOAPMessageSecurity-v1.1.1-cs01.html) — WS-Security error codes, SOAP 1.1 Fault codes, SOAP 1.2 Subcodes, and message security.
14. [OASIS — WS-Security X.509 Token Profile](https://docs.oasis-open.org/wss-m/wss/v1.1.1/os/wss-X509TokenProfile-v1.1.1-os.html) — certificate references/trust.
15. [OASIS — WS-SecurityPolicy 1.3](https://docs.oasis-open.org/ws-sx/ws-securitypolicy/200702/ws-securitypolicy-1.3-spec-os.html) — policy assertions and protection requirements.
16. [W3C — SOAP 1.2 Part 1](https://www.w3.org/TR/soap12-part1/) — Fault `Code/Reason/Subcode`, header roles.
17. [W3C — WSDL 1.1](https://www.w3.org/TR/wsdl11/) — typed business Faults and SOAP service contracts.
18. [Apache WSS4J Documentation](https://ws.apache.org/wss4j/) — token validation, signatures, encryption, trust, replay cache, and security interoperability.
19. [OWASP — XML Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_Security_Cheat_Sheet.html) — preventing XXE, XML Signature Wrapping, and XML resource exhaustion.

**Example scope:** `Crypto` classes, keystores, business `@Endpoint` beans, and test contexts must be supplied in a real project. Code blocks are instructional material not run with Maven/Gradle/JUnit or verified against a live SOAP runtime in the workspace. Before deployment, run end-to-end interoperability tests with your partners' exact versions, certificates, and profiles.

## Summary

**WS-Security verification errors, response securement errors, and SOAP Faults do not travel the exact same handling path.** In Spring-WS 4.1.4, `Wss4jSecurityInterceptor` blocks requests failing validation with dedicated handlers; by default it may build a SOAP Client/Sender Fault carrying the exception message, so public disclosure must be controlled. When signing/encrypting a normal response fails, always **fail closed**—never send unprotected data.

Most importantly: **`secureResponse=true` does not automatically protect SOAP Faults and `validateResponse=true` does not automatically verify SOAP Faults** in stock `AbstractWsSecurityInterceptor.handleFault`. Any requirement for signed/encrypted Faults must be explicitly designed, implemented, and tested on both server and client; when unsupported, return an unsigned generic Fault or halt the response **only if the agreed profile permits it**. WSDL contracts, WS-SecurityPolicy, trust/certificates, authenticated principals, authorization, HTTP/TLS, and idempotency must fit together cleanly so SOAP services operate securely and interoperably across enterprise systems.
