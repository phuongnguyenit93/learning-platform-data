# wrap and unwrap When a Security Layer Is Negotiated

## 1. Data Protection Layer in SASL

SASL (Simple Authentication and Security Layer) provides a framework for negotiating an authentication mechanism between client and server. Some mechanisms only authenticate identity; others can also negotiate a data protection layer after the handshake completes.

Two methods, `wrap()` and `unwrap()`, implement that protection layer:

- `wrap()` takes application data as bytes and produces a SASL token for transmission.
- `unwrap()` takes a token from the peer and recovers the original application data after verifying the protection layer.

In the client → server direction, the client calls `SaslClient.wrap()` and the server calls `SaslServer.unwrap()`. In the server → client direction, the server calls `SaslServer.wrap()` and the client calls `SaslClient.unwrap()`.

`wrap()`/`unwrap()` do not send data over a socket themselves, do not construct application protocol frames, and do not replace connection management. The application must still deliver tokens intact to the peer and preserve data ordering.

## 2. Quality of Protection (QOP)

Whether the protection layer can be used depends on the QOP (quality of protection) negotiated by both sides during authentication:

| QOP | Meaning | Can use wrap/unwrap |
| --- | --- | --- |
| `auth` | Authentication only; no SASL data protection layer | No |
| `auth-int` | Integrity protection; detects modified data | Yes |
| `auth-conf` | Integrity and confidentiality protection via encryption | Yes |

`auth-int` does not encrypt content. An observer on the wire can still read the payload if the transport has no other encryption layer. If data requires secrecy, require `auth-conf` or use a secure channel such as TLS according to system design.

`auth-conf` provides both integrity and confidentiality according to the chosen SASL mechanism. Algorithm details, overhead size, and message limits depend on the specific SASL mechanism.

## 3. Configuring QOP Before Creating a SASL Session

The Java SASL API uses the `Sasl.QOP` property to configure a list of accepted QOPs. The list is comma-separated values in preference order:

```java
import java.util.HashMap;
import java.util.Map;
import javax.security.sasl.Sasl;

Map<String, String> props = new HashMap<String, String>();
props.put(Sasl.QOP, "auth-conf,auth-int");
```

This example expresses a policy accepting data protection, preferring confidentiality before integrity-only. Compatible policies must be applied on both client and server; the actual mechanism must support at least one common value.

If business requirements mandate encryption at the SASL layer, allow only:

```java
props.put(Sasl.QOP, "auth-conf");
```

If `auth` is appended at the end of the list, the system may negotiate down to authentication-only when the two sides share no stronger QOP. This is a policy decision and should not be added as an unconditional fallback.

Do not infer the chosen QOP solely from the input configuration. After the handshake completes, read the actual negotiated value via `getNegotiatedProperty(Sasl.QOP)`.

## 4. Only wrap/unwrap After the Handshake Completes

The SASL workflow consists of an authentication phase and an application data transfer phase:

1. Client and server create SASL sessions with compatible mechanisms and policies.
2. Both sides exchange challenges/responses until authentication completes.
3. Check `isComplete()` and the actual QOP.
4. If QOP is `auth-int` or `auth-conf`, use `wrap()`/`unwrap()` for application data.
5. When the session ends, call `dispose()` to release SASL context resources.

During the handshake, challenge/response data is processed using `evaluateChallenge()` and `evaluateResponse()`. Do not pass handshake tokens through `unwrap()` as if they were wrapped application data.

`wrap()`/`unwrap()` are only valid after authentication completes and the mechanism has negotiated a QOP with a protection layer. Calling them too early or when QOP is `auth` can throw `IllegalStateException`.

## 5. Checking the Negotiated QOP

A shared validation helper can be written for client or server:

```java
import javax.security.sasl.Sasl;
import javax.security.sasl.SaslClient;
import javax.security.sasl.SaslServer;

static String requireSecurityLayer(Object saslSession) {
    String qop;

    if (saslSession instanceof SaslClient) {
        SaslClient client = (SaslClient) saslSession;
        if (!client.isComplete()) {
            throw new IllegalStateException(
                    "SASL client authentication is incomplete");
        }
        qop = (String) client.getNegotiatedProperty(Sasl.QOP);
    } else if (saslSession instanceof SaslServer) {
        SaslServer server = (SaslServer) saslSession;
        if (!server.isComplete()) {
            throw new IllegalStateException(
                    "SASL server authentication is incomplete");
        }
        qop = (String) server.getNegotiatedProperty(Sasl.QOP);
    } else {
        throw new IllegalArgumentException("Unsupported SASL session");
    }

    if (!"auth-int".equals(qop) && !"auth-conf".equals(qop)) {
        throw new IllegalStateException(
                "Negotiated QOP does not provide a SASL security layer");
    }
    return qop;
}
```

In a real application, you can write two strongly typed helpers to avoid `instanceof` checks. The key point is verifying the negotiated QOP rather than trusting that the initially requested configuration was certainly chosen.

## 6. Client wrap and Server unwrap

When the client sends an application message, the client protects the message with `SaslClient.wrap()`:

```java
import javax.security.sasl.Sasl;
import javax.security.sasl.SaslClient;
import javax.security.sasl.SaslException;

static byte[] protectClientMessage(
        SaslClient client, byte[] plaintext)
        throws SaslException {

    if (!client.isComplete()) {
        throw new IllegalStateException("SASL handshake is incomplete");
    }

    String qop = (String) client.getNegotiatedProperty(Sasl.QOP);
    if (!"auth-int".equals(qop) && !"auth-conf".equals(qop)) {
        throw new IllegalStateException("SASL security layer is unavailable");
    }

    return client.wrap(plaintext, 0, plaintext.length);
}
```

The server receives the token delivered over transport and calls `SaslServer.unwrap()`:

```java
import javax.security.sasl.Sasl;
import javax.security.sasl.SaslServer;
import javax.security.sasl.SaslException;

static byte[] recoverAtServer(
        SaslServer server, byte[] token)
        throws SaslException {

    if (!server.isComplete()) {
        throw new IllegalStateException("SASL handshake is incomplete");
    }

    String qop = (String) server.getNegotiatedProperty(Sasl.QOP);
    if (!"auth-int".equals(qop) && !"auth-conf".equals(qop)) {
        throw new IllegalStateException("SASL security layer is unavailable");
    }

    return server.unwrap(token, 0, token.length);
}
```

The output of `unwrap()` is the original payload if the token is valid and the session state matches. If the integrity check fails, the token is malformed, or the mechanism detects a protection error, the method may throw `SaslException`.

## 7. Server wrap and Client unwrap Direction

The protection layer operates bidirectionally. When the server returns application data, the server calls `SaslServer.wrap()`:

```java
import javax.security.sasl.Sasl;
import javax.security.sasl.SaslException;
import javax.security.sasl.SaslServer;

static byte[] protectServerMessage(
        SaslServer server, byte[] plaintext)
        throws SaslException {

    if (!server.isComplete()) {
        throw new IllegalStateException("SASL handshake is incomplete");
    }

    String qop = (String) server.getNegotiatedProperty(Sasl.QOP);
    if (!"auth-int".equals(qop) && !"auth-conf".equals(qop)) {
        throw new IllegalStateException("SASL security layer is unavailable");
    }

    return server.wrap(plaintext, 0, plaintext.length);
}
```

The client receives the token and calls `SaslClient.unwrap()`:

```java
import javax.security.sasl.Sasl;
import javax.security.sasl.SaslClient;
import javax.security.sasl.SaslException;

static byte[] recoverAtClient(
        SaslClient client, byte[] token)
        throws SaslException {

    if (!client.isComplete()) {
        throw new IllegalStateException("SASL handshake is incomplete");
    }

    String qop = (String) client.getNegotiatedProperty(Sasl.QOP);
    if (!"auth-int".equals(qop) && !"auth-conf".equals(qop)) {
        throw new IllegalStateException("SASL security layer is unavailable");
    }

    return client.unwrap(token, 0, token.length);
}
```

Both endpoints must use the exact pair of sessions that completed the handshake on the same connection. Do not create a new SASL session to unwrap tokens produced by another session.

## 8. SASL Tokens and Transport Framing

`wrap()` returns a byte array token. Over TCP, sockets only provide a byte stream and do not preserve message boundaries. The application must use the existing protocol's framing or define its own frame so the receiver knows where a token begins and ends.

Example of a simple frame with a 4-byte length prefix:

```java
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.IOException;

static final int MAX_TOKEN_BYTES = 1024 * 1024;

static void writeToken(
        DataOutputStream output, byte[] token)
        throws IOException {

    if (token == null || token.length > MAX_TOKEN_BYTES) {
        throw new IOException("Invalid SASL token size");
    }

    output.writeInt(token.length);
    output.write(token);
    output.flush();
}

static byte[] readToken(DataInputStream input)
        throws IOException {

    int length = input.readInt();
    if (length < 0 || length > MAX_TOKEN_BYTES) {
        throw new IOException("Invalid SASL token length");
    }

    byte[] token = new byte[length];
    input.readFully(token);
    return token;
}
```

This is an application-defined framing example, not a mandatory SASL frame format. If the protocol in use already has a length prefix or message boundaries, use that protocol's framing rather than adding an unnecessary layer.

Do not use delimiter characters like newline to split binary tokens. Tokens can contain any byte value. When reading from a TCP stream, read the entire frame before calling `unwrap()`; a single `read()` is not guaranteed to return the full requested byte count.

Validating frame size before allocating arrays helps prevent abnormal input lengths from exhausting memory. The limit must suit the protocol, SASL mechanism, and application resource limits.

## 9. Data Size and Buffer Limits

A token after `wrap()` is usually larger than the plaintext because it may include headers, an integrity tag, padding, or mechanism metadata. Do not assume:

- Token size equals plaintext size.
- A large message can always be transmitted with a single `wrap()` call.
- The application's `MAX_TOKEN_BYTES` automatically equals the SASL buffer limit.

SASL defines size-related properties such as `Sasl.MAX_BUFFER` and `Sasl.RAW_SEND_SIZE`. After negotiation, the application can read the corresponding negotiated properties to learn the limits agreed upon by the mechanism. Specific names and meanings must be understood per the JDK/provider contract in use.

If the payload exceeds the session's raw send limit:

1. Split application data into messages/chunks fitting within the limit.
2. Call `wrap()` separately for each chunk.
3. Package each token with protocol framing.
4. The receiver reads each full token and calls `unwrap()` in exact order.
5. Reassemble plaintext chunks per the application's message protocol.

Do not split a wrapped token into multiple pieces and call `unwrap()` separately on each piece. Transport may fragment the byte stream in transit, but the receiver must reconstruct the intact token before passing it to SASL.

## 10. Preserving Ordering and Session State

Mechanisms with an integrity/confidentiality layer typically maintain per-session state, such as sequence numbers or replay-protection state. Therefore:

- Preserve token order in the sending direction.
- Do not invoke `wrap()` concurrently on the same session if it could reorder messages.
- Do not invoke `unwrap()` concurrently or out of order on the same session.
- Do not reuse a SASL client/server context across multiple independent connections.
- Do not skip a failed token and continue decrypting subsequent tokens as though the session remained synchronized.

A simple and safe design is to serialize protection/recovery operations per SASL session while giving other connections separate sessions.

Do not treat the returned byte array as data that can be arbitrarily modified before sending. Any alteration to the token can cause integrity verification to fail.

## 11. Handling Errors and Ending the Session

Common errors:

| Scenario | Typical Result/Exception | Handling |
| --- | --- | --- |
| Handshake incomplete | `IllegalStateException` | Complete authentication before wrap/unwrap |
| QOP is `auth` | No security layer; wrap/unwrap invalid | Negotiate a protective QOP or do not call these methods |
| Token tampered or wrong mechanism | `SaslException` | Reject message and handle session per security policy |
| Truncated token or invalid frame | Framing error or `SaslException` | Treat as protocol error; do not pass incomplete payload to unwrap |
| Message exceeds limit | `SaslException` or protocol/provider limit error | Chunk according to negotiated limits |
| Both sides use different sessions | Integrity/decryption failure | Synchronize session lifecycle and handshake |

Upon an integrity or unwrap error, never automatically switch to sending plaintext to rescue the connection. Such fallback removes protection and can create a downgrade path. Depending on the protocol, close the connection or mark the session unusable.

When finished, call `dispose()` on `SaslClient` or `SaslServer` to release resources and sensitive state managed by the implementation. Do not continue using the session after dispose.

## 12. QOP and Security Policy

Choose QOP based on data and threat model:

| Need | Policy |
| --- | --- |
| Authentication only, transport already protected by TLS | May use `auth` if allowed by architecture and policy |
| Need tampering detection at SASL layer while content may be readable | `auth-int` |
| Need both integrity and confidentiality at SASL layer | `auth-conf` |
| Do not accept downgrading away from confidentiality | Allow only `auth-conf`; reject if not negotiated |

TLS and a SASL security layer can coexist in one architecture. Define which layer is responsible for peer authentication, encryption, integrity, and channel binding. Never assume `auth-conf` replaces TLS configuration, certificate validation, or endpoint authentication requirements.

Do not log sensitive plaintext, authentication tokens, or full binary tokens in application logs. If diagnostics are needed, log sizes, QOP type, non-sensitive session identifiers, and error states per policy.

## 13. Bidirectional Data Flow Example

Suppose client and server have completed the handshake, confirmed QOP is `auth-conf`, and transport has frame send/receive helpers:

```java
// Client gửi request.
byte[] request = "GET-ACCOUNT".getBytes("UTF-8");
byte[] requestToken = client.wrap(
        request, 0, request.length);
writeToken(clientOutput, requestToken);

// Server nhận và khôi phục request.
byte[] receivedRequestToken = readToken(serverInput);
byte[] receivedRequest = server.unwrap(
        receivedRequestToken, 0, receivedRequestToken.length);

// Server tạo response và wrap.
byte[] response = "ACCOUNT-OK".getBytes("UTF-8");
byte[] responseToken = server.wrap(
        response, 0, response.length);
writeToken(serverOutput, responseToken);

// Client nhận và khôi phục response.
byte[] receivedResponseToken = readToken(clientInput);
byte[] receivedResponse = client.unwrap(
        receivedResponseToken, 0, receivedResponseToken.length);
```

This is the post-handshake data layer; the client, server, streams, and framing must come from the same real connection. Complete code must handle exceptions, message size limits, protocol charsets, and session cleanup.

## 14. Common Pitfalls

| Mistake | Why It Is Wrong | Resolution |
| --- | --- | --- |
| Calling `wrap()` before handshake completes | Negotiated keys/protection state do not exist yet | Only use after `isComplete()` |
| Assuming QOP `auth` can also wrap | `auth` is authentication only | Verify negotiated QOP is `auth-int` or `auth-conf` |
| Configuring QOP only on the client | Server may reject or pick another policy | Configure compatible policy on both sides |
| Trusting requested QOP | Actual value may differ due to negotiation | Read `getNegotiatedProperty(Sasl.QOP)` |
| Thinking `auth-int` encrypts payloads | Integrity does not mean confidentiality | Use `auth-conf` or TLS if secrecy is needed |
| Sending tokens without framing | TCP does not preserve message boundaries | Use protocol frames or length prefixes |
| Using text delimiters for binary tokens | Token bytes may contain the delimiter | Use length-based framing or existing framing |
| Calling `unwrap()` on each TCP fragment | One read does not necessarily equal a full token | Reconstruct frame before unwrapping |
| Reordering tokens | Can break sequence state or message order | Serialize per session |
| Sharing a session across connections | Protection state no longer matches | Give each connection its own SASL session |
| Ignoring unwrap errors and continuing | Can desynchronize and mask attacks | Reject message, typically close session |
| Falling back to plaintext on wrap error | Creates downgrade and loses protection | Fail closed per policy |
| Not calling `dispose()` | Retains resources/session state | Dispose when connection ends |

## 15. Self-Check Exercises

### Exercise 1: QOP

Which QOP authenticates only without providing a SASL security layer?

**Answer:** `auth`. `wrap()`/`unwrap()` require a QOP with integrity or confidentiality.

### Exercise 2: Integrity and Confidentiality

How does `auth-int` differ from `auth-conf`?

**Answer:** `auth-int` protects integrity; `auth-conf` protects both integrity and confidentiality.

### Exercise 3: Client → Server Direction

Which method does the client call to protect a message, and which does the server call to recover it?

**Answer:** Client calls `SaslClient.wrap()`, server calls `SaslServer.unwrap()`.

### Exercise 4: Checking Negotiation

Why read `getNegotiatedProperty(Sasl.QOP)` after the handshake?

**Answer:** Configuration is a desired/accepted list; actual QOP is the result negotiated between both peers and the mechanism.

### Exercise 5: Framing

Why can't we assume one `SocketInputStream.read()` returns a complete token?

**Answer:** TCP is a byte stream and does not preserve message boundaries. Read a full frame per the protocol before unwrapping.

### Exercise 6: Large Tokens

If plaintext exceeds `Sasl.RAW_SEND_SIZE`, what should the application do?

**Answer:** Split application data into suitable chunks, wrap each chunk, and transmit each token per framing; never slice a wrapped token into sub-tokens.

### Exercise 7: Integrity Errors

When `unwrap()` fails due to an invalid token, should you try parsing the token as plaintext?

**Answer:** No. Reject the data and handle the session per policy; plaintext fallback can create a downgrade vulnerability.

### Exercise 8: Session Lifecycle

When a connection closes, which API releases the SASL client/server context?

**Answer:** Call `dispose()` on `SaslClient` or `SaslServer`.

## 16. Reference Documentation

- [Java SE 25 API — SaslClient](https://docs.oracle.com/en/java/javase/25/docs/api/java.security.sasl/javax/security/sasl/SaslClient.html): handshake, wrap, unwrap, negotiated properties, and dispose.
- [Java SE 25 API — SaslServer](https://docs.oracle.com/en/java/javase/25/docs/api/java.security.sasl/javax/security/sasl/SaslServer.html): server-side wrap/unwrap and lifecycle.
- [Java SE 25 API — Sasl](https://docs.oracle.com/en/java/javase/25/docs/api/java.security.sasl/javax/security/sasl/Sasl.html): QOP, buffer properties, and SASL constants.
- [RFC 4422 — Simple Authentication and Security Layer (SASL)](https://www.rfc-editor.org/rfc/rfc4422): SASL framework, security layer, and quality of protection.
- [RFC 4752 — Security Mechanisms for the Internet Key Exchange Protocol](https://www.rfc-editor.org/rfc/rfc4752): example SASL mechanism and QOP negotiation in a specific protocol.

**Key Takeaway:** Only use wrap/unwrap after the handshake completes and actual QOP is auth-int or auth-conf. Client wraps / server unwraps in the request direction; server wraps / client unwraps in the response direction. Tokens need intact framing, size limits, and order preservation per session. When integrity fails, fail closed and dispose the session upon completion.
