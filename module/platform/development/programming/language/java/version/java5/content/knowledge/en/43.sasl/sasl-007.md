# Negotiating Quality of Protection (QoP) in SASL

## 1. What Is QOP and Why Must Applications Care?

SASL (*Simple Authentication and Security Layer*) is a framework for two sides to negotiate an authentication mechanism and, if supported by the mechanism, establish a post-authentication data protection layer. A SASL session may merely authenticate identity, or also protect application data from modification and eavesdropping on the wire.

QOP (*Quality of Protection*) describes the level of protection that the SASL security layer provides for data exchanged after authentication completes. Java has provided the SASL API in the `javax.security.sasl` package since Java 5; these APIs still exist in modern JDKs.

Three commonly encountered standard QOP levels:

- `auth`: authentication only, creating no integrity or confidentiality protection layer for post-authentication application data.
- `auth-int`: integrity protection, enabling detection of modified data; contents are not encrypted for confidentiality.
- `auth-conf`: integrity and confidentiality protection; data is protected against modification and eavesdropping according to the SASL mechanism.

QOP is not the name of an encryption algorithm, nor is it a TLS version. The selected SASL mechanism determines the concrete implementation. Not every mechanism or provider supports all QOP levels.

In the `JAVA_VERSION_JAVA5` module, this lesson focuses on how to configure protection levels, understand the difference between requested QOP and actually negotiated QOP, and then enforce policy before permitting business data exchange.

After this lesson, you will be able to:

1. Distinguish `auth`, `auth-int`, and `auth-conf`.
2. Configure `Sasl.QOP` on client and server.
3. Understand the role of the mechanism/provider in negotiating QOP.
4. Check the actual QOP after SASL authentication completes.
5. Use `wrap()` and `unwrap()` when a security layer exists.
6. Limit data sizes, handle framing, and handle protection errors.
7. Build policies preventing unintended QOP downgrades.
8. Distinguish SASL data protection from TLS, authentication, and authorization.

## 2. Where Does QOP Sit in a SASL Session?

A SASL session typically consists of these phases:

1. Both sides select a usable SASL mechanism.
2. Client and server exchange challenges/responses per the mechanism.
3. The mechanism authenticates identities and negotiates supported properties, including QOP if supported by the mechanism.
4. Upon authentication completion, both sides inspect negotiated properties.
5. If a security layer is present, application data is protected via `wrap()` and `unwrap()`.
6. When the session ends, both sides release SASL state.

General diagram:

```mermaid
sequenceDiagram
    participant C as SASL Client
    participant S as SASL Server
    participant A as Application Data
    C->>S: Mechanism selection / initial response
    S-->>C: Challenge
    C->>S: Response
    S-->>C: Challenge or completion
    Note over C,S: Authentication and QOP negotiation
    C->>C: Check negotiated QOP
    S->>S: Check negotiated QOP
    A->>C: Plain application bytes
    C->>S: wrap() protected token
    S->>S: unwrap() and verify
    S->>A: Recovered application bytes
```

Message details depend on the mechanism and application protocol. The SASL API provides client/server objects to handle the exchange; the application is responsible for transferring challenges/responses over transport and must not send application data before authentication completes.

QOP is only meaningful when the mechanism supports a security layer. A session completing authentication with QOP `auth` does not automatically protect subsequent application messages.

## 3. Three Standard QOP Levels

| QOP | Authentication | Data Integrity | Data Confidentiality |
| --- | --- | --- | --- |
| `auth` | Yes | Not provided by the SASL security layer | Not provided by the SASL security layer |
| `auth-int` | Yes | Yes | No |
| `auth-conf` | Yes | Yes | Yes |

### 3.1. auth — Authentication Only

`auth` verifies identity according to the selected mechanism. Upon completion, application data is not protected by a SASL security layer against modification or eavesdropping.

This level can be appropriate when another protection layer already protects the entire transport, such as properly configured and verified TLS. However, do not infer that every connection using `auth` is secure; evaluate the actual transport.

If data contains sensitive information and no independent protection layer exists, `auth` does not satisfy confidentiality or integrity requirements for application data.

### 3.2. auth-int — Authentication and Integrity

`auth-int` provides integrity checking for data sent through the SASL security layer. The receiver can detect modified or forged messages according to the mechanism.

This level does not encrypt content. An observer on the wire can still read the payload if no other encryption layer exists.

Use `auth-int` when integrity requirements matter while confidentiality is addressed at another layer or the data does not need secrecy.

### 3.3. auth-conf — Authentication, Integrity, and Confidentiality

`auth-conf` adds confidentiality protection for data while maintaining integrity protection. This is usually the strongest SASL choice among the three standard QOP values.

This level is suited when the SASL security layer must protect application data itself over a transport that does not provide reliable encryption. Actual performance and algorithms depend on the mechanism/provider, message size, and configuration.

Do not assume `auth-conf` always replaces TLS. TLS also protects metadata and the entire transport channel in its own way; choosing which layer to use must be based on the threat model and protocol.

## 4. Requested QOP Differs from Actual QOP

Applications usually pass a list of desired QOPs via the `Sasl.QOP` property. This list expresses accepted levels and preference order per the SASL API/mechanism contract.

Example:

```java
Map<String, Object> props = new HashMap<String, Object>();
props.put(Sasl.QOP, "auth-conf,auth-int");
```

The configuration above indicates the application accepts `auth-conf` and `auth-int` in preference order. It does not prove the final session chose `auth-conf`.

The outcome also depends on:

- The selected mechanism.
- Capabilities of SASL providers on both sides.
- QOPs mutually accepted by client and server.
- Mechanism policy and selection behavior.
- Other limits negotiated during the session.

Therefore, after authentication completes, the application must read `Sasl.QOP` from negotiated properties and compare it against the minimum level permitted by policy. Do not rely solely on the list sent at initialization.

## 5. Configuring Sasl.QOP

`Sasl.QOP` is a standard property name in `javax.security.sasl.Sasl`. Its value is a comma-separated list of QOP strings; the standard values are `auth`, `auth-int`, and `auth-conf`.

Policy examples:

| Property Value | Meaning |
| --- | --- |
| `auth-conf` | Accept confidentiality only |
| `auth-conf,auth-int` | Prefer confidentiality, allow integrity |
| `auth-int,auth-conf` | Prefer integrity per declared order, still accept confidentiality |
| `auth` | Authentication only |
| Unconfigured | The SASL API mechanism default is `auth` |

List order serves as preference guidance for mechanism selection. Do not treat that order as proof that the mechanism certainly picked the first value; inspect the negotiated property.

If the system mandates data confidentiality, avoid leaving the property empty and relying on the `auth` default. Configure the minimum level explicitly and reject sessions that fail to meet it.

## 6. Configuring on the SASL Client

The client creates `SaslClient` via `Sasl.createSaslClient()`. The mechanism list expresses selection order; the properties map carries QOP policy and other options; `CallbackHandler` provides information needed by the mechanism.

Example configuring a client that accepts only `auth-conf`:

```java
import java.util.HashMap;
import java.util.Map;
import javax.security.auth.callback.CallbackHandler;
import javax.security.sasl.Sasl;
import javax.security.sasl.SaslClient;
import javax.security.sasl.SaslException;

Map<String, Object> props = new HashMap<String, Object>();
props.put(Sasl.QOP, "auth-conf");

String[] mechanisms = new String[] { "GSSAPI" };

SaslClient client = Sasl.createSaslClient(
        mechanisms,
        authorizationId,
        protocol,
        serverName,
        props,
        callbackHandler);

if (client == null) {
    throw new SaslException(
            "No SASL client mechanism is available");
}
```

`GSSAPI` is the mechanism name used in the example; deployment capability and configuration depend on the provider, Kerberos environment, and runtime. Applications should not assume every installed JDK includes the same mechanisms or the same QOP capabilities.

If the factory cannot find a suitable mechanism, `createSaslClient()` may return `null`. This is an authentication initialization error that must be handled explicitly without falling back to a weaker mechanism unless allowed by policy.

## 7. Configuring on the SASL Server

The server creates `SaslServer` for a specific mechanism. The server must define accepted QOP levels and verify negotiated properties before processing application data.

Example:

```java
import java.util.HashMap;
import java.util.Map;
import javax.security.auth.callback.CallbackHandler;
import javax.security.sasl.Sasl;
import javax.security.sasl.SaslException;
import javax.security.sasl.SaslServer;

Map<String, Object> props = new HashMap<String, Object>();
props.put(Sasl.QOP, "auth-conf");

SaslServer server = Sasl.createSaslServer(
        "GSSAPI",
        protocol,
        serverName,
        props,
        callbackHandler);

if (server == null) {
    throw new SaslException(
            "No SASL server mechanism is available");
}
```

The server must configure the mechanism and appropriate credential/trust context. The QOP property does not replace authentication callbacks or authorization policies.

For sensitive services, the server should enforce a minimum policy independently of the client. Do not let the client dictate that `auth` is sufficient merely because the client wants compatibility.

## 8. QOP Negotiation Between Both Sides

Suppose client and server have the following lists:

| Side | QOP List |
| --- | --- |
| Client | `auth-conf,auth-int` |
| Server | `auth-int,auth-conf` |

Both sides intersect on `auth-conf` and `auth-int`. The mechanism/provider makes the selection according to its rules and configured policies.

If the server only permits `auth-conf` while the client only offers `auth-int`, there is no common level. The application must treat this as a negotiation failure and reject the connection.

Do not automatically retry with `auth` when there is no common level. Such fallback behavior can silently lower protection without the operator realizing it.

Nor should you guess QOP from the mechanism name. A mechanism may have multiple protection levels or support only one level; the negotiated property is the value to use for the final decision.

## 9. Read Negotiated Properties Only After Authentication Completes

`SaslClient` and `SaslServer` expose completion state via `isComplete()`. Only read negotiated properties after the exchange has completed successfully.

Client:

```java
if (!client.isComplete()) {
    throw new IllegalStateException(
            "SASL authentication is not complete");
}

Object negotiatedQop =
        client.getNegotiatedProperty(Sasl.QOP);

if (!"auth-conf".equals(negotiatedQop)) {
    throw new SaslException(
            "Required SASL QOP was not negotiated");
}
```

The server checks similarly with `SaslServer`:

```java
if (!server.isComplete()) {
    throw new IllegalStateException(
            "SASL authentication is not complete");
}

Object negotiatedQop =
        server.getNegotiatedProperty(Sasl.QOP);

if (!"auth-conf".equals(negotiatedQop)) {
    throw new SaslException(
            "Server policy requires auth-conf");
}
```

If the property is absent or its value is not in the allowlist, do not interpret it as a safe default protection level. Reject the session or handle it per an approved and tested fallback policy.

Check both sides if the application controls both client and server. The server must enforce its own policy even if the client claims to have requested a strong QOP.

## 10. SASL Security Layer and wrap/unwrap

After authentication completes, if the negotiated QOP is `auth-int` or `auth-conf` and the mechanism provides a security layer, application data must pass through `wrap()` before sending and `unwrap()` after receiving.

Client-side example:

```java
byte[] message = applicationMessage;

byte[] protectedToken = client.wrap(
        message,
        0,
        message.length);

// Gửi protectedToken qua transport theo framing của giao thức.
```

Receiving side:

```java
byte[] protectedToken = readSaslTokenFromTransport();

byte[] plaintext = server.unwrap(
        protectedToken,
        0,
        protectedToken.length);

// Chỉ chuyển plaintext đã được kiểm tra tới application protocol.
```

`SaslServer` also provides `wrap()` and `unwrap()` for the reverse data direction. All operations must match the send/receive direction and session state of each SASL object.

With QOP `auth`, there is no SASL security layer protecting application data. Do not call wrap/unwrap as if authentication-only had encrypted or integrity-verified post-handshake data.

If wrap/unwrap fails, the message is rejected, or the token is invalid, handle it as a session security failure. Never pass unprotected raw data to the business layer when policy requires a security layer.

## 11. Framing and Transport After wrap

`wrap()` returns a byte token protected by the SASL mechanism. The transport must deliver this token intact to the peer, and the peer must pass the exact token to `unwrap()`.

TCP is a byte stream and does not preserve message boundaries. A single socket read may receive only part of a token or multiple concatenated tokens. Therefore, the application protocol must define clear framing, such as a token length prefix in an agreed format.

Receiving workflow:

1. Read the framing header.
2. Validate the token length against allowed limits.
3. Read the full token according to the validated length.
4. Pass the token into `unwrap()`.
5. Only pass decrypted and verified plaintext to upper layers.

Do not assume one `wrap()` call corresponds to one TCP packet or one `read()` call. Do not reassemble token fragments out of order or discard remaining bytes.

If the protocol already specifies its own SASL framing, adhere strictly to that standard. Do not invent new framing when integrating into an existing protocol.

## 12. Buffer Sizes and Token Limits

SASL provides size-related properties:

- `Sasl.MAX_BUFFER` describes the receive buffer limit configured/exchanged per the SASL API.
- `Sasl.RAW_SEND_SIZE` describes the maximum size of raw data that can be passed into the security layer for sending after accounting for protection mechanism overhead.

Applications should read negotiated properties using the data type returned by the provider, apply appropriate limits, and split large data into valid-sized chunks prior to wrapping.

Do not pass an unbounded byte array into wrap. You should limit:

- Plaintext size per message.
- Token size after wrap.
- Total pending data for send/receive.
- Number of queued tokens pending processing.
- Processing duration and concurrent session count.

SASL mechanism limits do not replace HTTP/TCP request limits or application memory limits. When a token exceeds the protocol threshold, reject or chunk the message per protocol framing rather than allocating unboundedly.

## 13. Policy for Selecting QOP by Data Sensitivity

QOP should be decided from the threat model and data type, not solely from performance.

| Scenario | Candidate Policy | Reason |
| --- | --- | --- |
| Sensitive data traversing an untrusted network without proper TLS | Require `auth-conf` | Needs both confidentiality and integrity |
| Content does not need confidentiality, yet tampering must be detected | `auth-int` | Provides integrity without encrypting the SASL payload |
| TLS already protects transport properly; SASL is only used for identity authentication | May use `auth` per threat model | TLS provides independent channel protection |
| No QOP meets minimum requirements | Reject connection | Never silently lower protection levels |
| Mechanism/provider lacks required level | Choose another approved mechanism/provider or reject | Do not assume support |

This table is a design guide; organizations must define explicit policies for each protocol and data type.

Do not select `auth-int` when the requirement is keeping content secret without TLS or another encryption layer. Integrity does not mean confidentiality.

## 14. QOP and TLS: Two Distinct Protection Layers

SASL QOP and TLS can coexist on the same connection, but they protect at different layers:

| Attribute | SASL QOP | TLS |
| --- | --- | --- |
| Scope | SASL security layer after authentication | Transport channel |
| Authentication | Per SASL mechanism | Per certificate/PSK and TLS configuration |
| Integrity | `auth-int` and `auth-conf` | TLS record protection |
| Confidentiality | `auth-conf` | TLS encryption |
| Configuration | SASL mechanism and QOP property | SSLContext, certificates, protocols, and cipher policies |

If TLS already protects the transport, the application may only need SASL authentication depending on architecture. However, verify that TLS is actually enabled, certificate chains are trusted, hostnames are checked, and no alternate plaintext path exists.

If SASL is used over an untrusted transport, `auth-conf` can provide a data protection layer if supported by the mechanism and properly configured.

Do not treat QOP `auth` as proof that TLS is protecting the connection. Nor should choosing `auth-conf` replace server identity verification in a protocol that requires TLS.

## 15. Preventing Unintended QOP Downgrades

Downgrades happen when one side accepts a weaker protection level than policy demands, often due to automatic fallback, overly broad configuration, or failing to check negotiation outcomes.

Countermeasures:

1. Server configures a QOP allowlist enforcing the minimum level.
2. Client sends a QOP list matching its policy.
3. After authentication, both sides inspect `getNegotiatedProperty(Sasl.QOP)`.
4. Reject the session if QOP does not meet the minimum level.
5. Do not retry with `auth` merely because `auth-conf` failed.
6. Protect negotiation and transport with verified TLS when required by architecture.
7. Use channel binding if supported by the mechanism and the protocol needs to bind SASL authentication to the TLS channel.
8. Record the actual mechanism and QOP to detect abnormally weak configurations.

Channel binding is a mechanism- and provider-dependent capability; not every SASL mechanism supports it. Do not arbitrarily splice TLS data into callbacks or properties and call it channel binding.

Checking negotiated QOP after completion is mandatory, but does not replace protecting the entire mechanism selection and challenge/response exchange.

## 16. Authentication, Authorization, and QOP Do Not Replace Each Other

Three distinct decisions:

- **Authentication:** who is the peer?
- **Authorization:** what is that identity allowed to do?
- **QOP:** at what level is post-authentication data protected?

The SASL server can return the authorization ID via `SaslServer.getAuthorizationID()` upon completion. The application must map that identity to a principal and check privileges at the business layer.

`auth-conf` does not grant admin privileges; `auth-int` does not prove a user is permitted to read data; nor does `auth` mean the application succeeded in authorization.

Do not place privilege-granting logic inside QOP selection logic. Each layer needs its own policies and tests.

## 17. Callbacks, Credentials, and Protecting Authentication Secrets

A SASL mechanism may request username, password, realm, authorization ID, or other credentials via `CallbackHandler`. The callback handler is the application's responsibility and must be protected as a secret-handling component.

Best practices:

- Retrieve credentials from a secret store or controlled provisioning mechanism.
- Never write passwords, tokens, or sensitive challenges to logs.
- Wipe PasswordCallback contents after use via the appropriate API.
- Do not store credentials in the properties map if the mechanism provides a dedicated callback.
- Restrict credential lifetime and access permissions.
- Do not use weak mechanisms merely because they are easy to configure.
- Separate user authentication from authorization ID per contract.

QOP does not make a weak credential strong. Choose a current mechanism, configure trust properly, and protect authentication secrets independently.

## 18. SASL Lifecycle and Error Management

`SaslClient` and `SaslServer` are stateful objects. Each object belongs to one SASL session and must be used in the mechanism's challenge/response order.

Principles:

- Do not use SASL objects before creation succeeds.
- Do not read negotiated properties before `isComplete()`.
- Do not transfer application data before authentication and QOP checks finish.
- Do not share a client/server instance across multiple connections or concurrent threads.
- When authentication or wrap/unwrap fails, stop the session and clean up resources.
- Call `dispose()` when the session ends to release mechanism resources.

Errors can appear as `SaslException` or exceptions from callbacks/transport. Categorize mechanism initialization errors, authentication failures, QOP policy mismatches, token integrity failures, framing errors, and I/O failures.

Do not retry indefinitely or automatically lower QOP upon error. Retries must be bounded and must not alter security policy.

## 19. Example Checking QOP Before Opening Application Data

The example below illustrates a policy requiring `auth-conf` on the client after the challenge/response exchange completes. Transport and mechanism loops are omitted because they depend on the protocol:

```java
import javax.security.sasl.Sasl;
import javax.security.sasl.SaslClient;
import javax.security.sasl.SaslException;

public final class SaslQopPolicy {
    public static void requireConfidentiality(SaslClient client)
            throws SaslException {

        if (!client.isComplete()) {
            throw new IllegalStateException(
                    "SASL exchange is not complete");
        }

        Object qop = client.getNegotiatedProperty(Sasl.QOP);

        if (!"auth-conf".equals(qop)) {
            throw new SaslException(
                    "SASL session does not meet confidentiality policy");
        }
    }
}
```

The server must perform an equivalent check with `SaslServer`. The check must occur before the application protocol accepts or processes messages.

If policy permits both `auth-conf` and `auth-int`, check against an explicit allowlist:

```java
private static boolean isAcceptedQop(Object qop) {
    return "auth-conf".equals(qop)
            || "auth-int".equals(qop);
}
```

Do not use string ordering comparisons or assume qop values can be sorted by name. Policy must list the exact accepted values.

## 20. Testing Negotiation and the Security Layer

The test suite must verify configuration and actual outcomes, not just check properties passed into the factory.

| Case | Expectation |
| --- | --- |
| Both client/server allow auth-conf | Session completes with a policy-accepted negotiated QOP |
| Client requests auth-conf, server allows only auth-int | Must not open application session if policy requires auth-conf |
| Server requires auth-conf, client supports only auth | Reject session |
| Provider lacks mechanism | Initialization fails explicitly |
| Mechanism does not support security layer | Do not assume wrap/unwrap provides protection |
| Negotiated QOP is auth | Do not send sensitive data over the SASL layer |
| auth-int | Token modification must be detected |
| auth-conf | Content is protected per mechanism |
| Truncated token or invalid framing | Reject token, do not pass plaintext |
| Oversized token | Rejected by limit prior to unbounded allocation |
| Wrong callback credentials | Authentication fails |
| Multiple concurrent sessions | No sharing of stateful client/server instances |
| Unexpectedly weak QOP | Log policy mismatch and close session |

Security layer tests must verify both directions. If the mechanism has an OS-dependent or Kerberos provider, use a suitable integration test environment; do not fake QOP outcomes by merely setting a variable in a test.

Do not use real credentials in unit tests and never log protected tokens or sensitive plaintext.

## 21. Observability and Operations

Record enough information to know which policy is being enforced:

- Selected SASL mechanism.
- Negotiated QOP.
- Authentication outcome.
- Authorization outcome.
- Counts of QOP mismatches or unavailable mechanisms.
- Counts of wrap/unwrap and framing errors.
- Token sizes, processing times, and concurrent session counts within permitted limits.

Never log credentials, passwords, secrets, sensitive challenges/responses, or application plaintext. Wrapped tokens should also not be logged casually because they may contain security data or create replay/credential-exposure risks depending on the specific mechanism.

Metrics should distinguish configuration errors from peer errors. For example, repeated QOP mismatches after a rollout may indicate client/server are running incompatible policies; do not lower protection levels just to make metrics look cleaner.

## 22. Common Pitfalls and Remedies

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Thinking auth means no authentication needed | Misunderstands QOP | auth means authentication-only |
| Thinking auth-int encrypts data | Contents can be read | Use auth-conf or TLS if confidentiality is needed |
| Thinking auth-conf is a specific cipher | Ignores mechanism/provider | Evaluate mechanism and negotiated properties |
| Configuring QOP only on client | Server may accept a weaker policy | Enforce policy on both sides |
| Trusting the sent QOP list | Session may select another level | Check negotiated property after isComplete |
| Leaving QOP empty despite needing data protection | May receive default auth | Explicitly configure the minimum level |
| Automatically falling back to auth on error | Silently downgrades protection | Fail closed when no suitable QOP exists |
| Calling wrap/unwrap with QOP auth | Assumes a security layer exists | Only use security layer when negotiated by mechanism |
| Letting TCP read boundaries define tokens | Tokens get merged/split incorrectly | Use protocol-defined framing |
| Not limiting token size | Exhausts memory and CPU | Apply max buffer, raw send size, and application limits |
| Using QOP instead of authorization | Wrong privilege assignment | Separate authentication, authorization, and data protection |
| Sharing SaslClient across connections | Corrupts state or causes races | One SASL instance per session |
| Assuming every provider supports every QOP | Runtime errors or weak configuration | Check providers and test on deployment runtime |

## 23. Production Checklist

1. Is the SASL mechanism selected from an approved provider and allowlist?
2. Do both client and server configure QOP explicitly?
3. Does the minimum QOP level match data sensitivity?
4. Is the `auth` default avoided when policy requires integrity/confidentiality?
5. Are negotiated properties checked after `isComplete()`?
6. Does the server independently verify QOP before opening an application session?
7. Is the connection rejected when no common QOP meets policy?
8. Are unintended weak fallbacks prohibited?
9. Are wrap/unwrap used properly when a security layer exists?
10. Does transport frame tokens according to the protocol?
11. Are token size, raw send size, queues, and concurrency bounded?
12. Are credentials and callbacks protected?
13. Are authentication and authorization verified separately?
14. Are TLS, certificate verification, and channel binding applied when required by architecture?
15. Does each SASL instance have a per-connection lifecycle?
16. Are resources disposed and sessions closed on error?
17. Do tests cover mismatch, downgrade, token corruption, truncation, and provider capabilities?
18. Do logs/metrics record negotiated QOP without leaking credentials or plaintext?

## 24. References

- [Java SE 26 API — Sasl](https://docs.oracle.com/en/java/javase/26/docs/api/java.security.sasl/javax/security/sasl/Sasl.html): QOP, buffer property names, and factory methods.
- [Java SE 26 API — SaslClient](https://docs.oracle.com/en/java/javase/26/docs/api/java.security.sasl/javax/security/sasl/SaslClient.html): client exchange, negotiated properties, wrap/unwrap, and lifecycle.
- [Java SE 26 API — SaslServer](https://docs.oracle.com/en/java/javase/26/docs/api/java.security.sasl/javax/security/sasl/SaslServer.html): server exchange, authorization ID, negotiated properties, and security layer.
- [Java SE 26 API — SaslException](https://docs.oracle.com/en/java/javase/26/docs/api/java.security.sasl/javax/security/sasl/SaslException.html): SASL exceptions.
- [RFC 4422 — Simple Authentication and Security Layer (SASL)](https://www.rfc-editor.org/rfc/rfc4422.html): SASL framework, security layer, and quality of protection.
- [RFC 4752 — The Kerberos V5 (“GSSAPI”) SASL Mechanism](https://www.rfc-editor.org/rfc/rfc4752.html): example GSSAPI mechanism and SASL protection layer.

**Key Takeaway:** `auth` authenticates only; `auth-int` adds integrity; `auth-conf` adds both integrity and confidentiality. The `Sasl.QOP` list is a request/preference, not the final outcome. After authentication completes, read the negotiated QOP on both sides, reject sessions below the minimum level, and only use wrap/unwrap when the mechanism has established a security layer.
