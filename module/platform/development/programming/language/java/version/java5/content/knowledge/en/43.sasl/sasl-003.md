# Challenge-Response Exchanges and Completion State

## 1. SASL Is a Stateful Exchange Protocol

SASL (Simple Authentication and Security Layer) is a framework standardizing how applications negotiate an authentication mechanism and exchange authentication data over an underlying protocol. SASL does not itself define a single password format or a single authentication algorithm. It provides a frame for client and server to select a mechanism, send challenges/responses, and determine when authentication is complete.

A SASL session typically consists of:

1. The server advertises accepted mechanisms.
2. The client chooses a mechanism compliant with policy.
3. Client and server exchange challenge/response messages in the order required by the mechanism.
4. Both sides determine completion state.
5. The server maps the authenticated identity to an authorization identity.
6. If an appropriate quality of protection is negotiated, both sides can use a security layer to protect post-authentication data.

In Java, the `javax.security.sasl` package has provided the SASL API since Java 5. These interfaces are still used in modern Java; the concrete mechanism depends on the provider and application policy.

## 2. What Are Challenges and Responses?

A challenge is data sent by one side to ask the other side to prove its ability to authenticate. A response is data answering the challenge according to the algorithm of the selected mechanism.

Conceptual example:

~~~text
Server -> Client: challenge-1
Client -> Server: response-1
Server -> Client: challenge-2
Client -> Server: response-2
Server -> Client: success / final challenge
Client -> Server: final response (nếu mechanism yêu cầu)
~~~

The number of exchange rounds is not fixed. A mechanism may need one round, multiple rounds, or have an initial response from the client before the server's first challenge. Some mechanisms also have a final verification step from the server so the client knows it is communicating with a valid server.

Do not assume every SASL mechanism always has exactly one challenge/response pair. Message structure and content are defined by the mechanism.

## 3. Challenge/Response Data Is Opaque Bytes

In the Java SASL API, challenges and responses are represented as `byte[]`. The application passes the raw byte array between client and server without parsing the mechanism structure itself.

Principles:

- Do not convert `byte[]` to String using the default charset.
- Do not trim, change encoding, or normalize bytes.
- Do not concatenate multiple tokens unless protocol framing specifies it.
- Do not log challenges/responses containing authentication data.
- Do not assume payloads are JSON, XML, Base64, or username/password strings.

If the underlying protocol is text-based, it may require encoding or Base64 at the framing layer. Encoding/decoding must follow the underlying protocol, then pass the exact payload bytes to the SASL engine.

## 4. Client and Server Have Separate State Machines

Java defines two interfaces:

- `SaslClient`: holds client-side state and generates responses from challenges.
- `SaslServer`: holds server-side state and generates challenges from responses.

Both sides progress independently but must follow the message ordering of the underlying protocol. The client must not conclude authentication succeeded merely because it sent the final response. Nor should the server grant access before the mechanism reports complete and authorization is approved.

Each connection session needs its own client/server instances. Do not share a single instance across multiple connections or concurrent exchange threads.

## 5. Role of SaslClient

Key methods:

| API | Role |
| --- | --- |
| `hasInitialResponse()` | Indicates whether the mechanism has an initial response from the client |
| `evaluateChallenge(byte[])` | Processes a challenge and generates the next response |
| `isComplete()` | Indicates whether the client-side exchange has completed |
| `getMechanismName()` | Name of the mechanism in use |
| `getNegotiatedProperty(String)` | Reads a negotiated property |
| `wrap(byte[], int, int)` | Protects outgoing data if a security layer was negotiated |
| `unwrap(byte[], int, int)` | Unprotects received data |
| `dispose()` | Releases client state/resources |

`evaluateChallenge` can be called multiple times in one session, according to the mechanism's state machine. Calling it after the exchange is complete or passing challenges out of order can cause a SaslException or state error.

By the API contract, `evaluateChallenge` returns `null` when the client-side exchange is complete and no further response needs to be sent. A `byte[0]` is a zero-length token; it differs from `null`, and the adapter must preserve this distinction when packaging messages per the underlying protocol.

## 6. Role of SaslServer

Key methods:

| API | Role |
| --- | --- |
| `evaluateResponse(byte[])` | Processes a response and generates the next challenge if needed |
| `isComplete()` | Indicates whether the server-side exchange has completed |
| `getMechanismName()` | Name of the selected mechanism |
| `getAuthorizationID()` | Authorization identity after authentication completes |
| `getNegotiatedProperty(String)` | Reads a negotiated property |
| `wrap(byte[], int, int)` | Protects outgoing data if a security layer was negotiated |
| `unwrap(byte[], int, int)` | Unprotects received data |
| `dispose()` | Releases server state/resources |

`evaluateResponse` returns a challenge to send back to the client; by the API contract, it returns `null` when the server-side authentication exchange is complete and no further challenge needs to be sent. The application should still check `isComplete()`, perform authorization, and follow the success/final data signaling of the underlying protocol before granting a session.

Similarly to the client side, a `byte[0]` challenge is a real empty challenge, whereas `null` from the API indicates there is no further challenge because the server-side exchange is complete. Do not convert these two cases into the same state in the transport adapter.

## 7. Initial Response Is Not the Same as First Challenge

Some mechanisms allow the client to send data immediately at the start. `SaslClient.hasInitialResponse()` indicates whether this step exists.

If it returns true, the application calls `evaluateChallenge(new byte[0])` to obtain the initial response per the SASL API contract. The empty byte array in this case is an initialization signal; it does not mean the user is sending an empty password.

If it returns false, the application waits for the first challenge from the server and then calls evaluateChallenge with the received payload.

Do not send an initial response when the mechanism does not require one. The underlying protocol also needs to distinguish "no initial response" from "zero-length initial response"; how these two cases are represented depends on protocol framing.

Example of handling subsequent responses on the client:

~~~java
byte[] response = client.evaluateChallenge(challenge);
if (response == null) {
    // Client-side exchange đã complete; không gửi token response mới.
} else {
    // Kể cả response.length == 0, đây vẫn là token rỗng cần encode
    // theo quy tắc framing của protocol nền.
    sendSaslToken(response);
}
~~~

The server side applies the same rule to the return value of `evaluateResponse`: null means the server-side exchange is complete; an empty byte array is still an empty challenge that must be handled according to the protocol.

## 8. General Exchange Flow

Pseudocode describing how the two engines coordinate:

~~~text
client = create SaslClient(mechanism, callbacks, properties)
server = create SaslServer(mechanism, callbacks, properties)

if client.hasInitialResponse:
    send client.evaluateChallenge(empty bytes) as initial response
else:
    wait for the initial challenge defined by the server mechanism/protocol

while client or server is not complete:
    deliver server challenge to client
    clientResponse = client.evaluateChallenge(challenge)
    send clientResponse to server

    serverChallenge = server.evaluateResponse(clientResponse)
    if serverChallenge exists:
        send serverChallenge to client

    process any mechanism-specific final token
    check client.isComplete and server.isComplete

if both sides are complete:
    continue with authorization and negotiated security policy
else:
    fail the authentication exchange
~~~

This is an orchestration outline, not a complete byte-for-byte wire protocol algorithm. Some protocols package initial responses, empty challenges, final success, and final data in their own ways. The SASL adapter must follow the RFC/underlying protocol being implemented.

## 9. What Does the Complete State Mean?

`isComplete()` returns true when the engine has finished its mechanism-level authentication exchange. It does not by itself prove the application has granted access.

Distinguish three states:

- Authentication exchange complete: the SASL mechanism has finished its steps.
- Authorization accepted: the server accepts the requested authorization identity.
- Application session ready: the application has completed additional policies such as roles, tenants, account state, and the security layer.

Only transition the connection to authenticated/authorized state when server-side SASL is complete and the application's authorization step succeeds. The client should also wait for the final success signal per the underlying protocol; do not treat sending the final response as sufficient.

## 10. Final Challenge and Final Response

Some mechanisms require the server to send a final token after receiving the client's response. This token can help the client verify that the server computed the same transcript/credential context and is not being spoofed.

The application must pass the final challenge through `SaslClient.evaluateChallenge` even if the client previously sent a response. The client may return an empty final response or another payload depending on the mechanism; the adapter must obey protocol framing.

Do not skip the final token just because server-side isComplete is already true. Server and client can reach complete at different times according to mechanism and protocol semantics. Only mark the entire exchange successful when the underlying protocol has confirmed the final state per its contract.

## 11. Creating SaslClient and SaslServer

Java uses the `Sasl` factory to locate mechanism providers:

~~~java
Map<String, Object> properties = new HashMap<String, Object>();

SaslClient client = Sasl.createSaslClient(
        new String[] { "SCRAM-SHA-256" },
        authorizationId,
        protocol,
        serverName,
        properties,
        clientCallbackHandler);

if (client == null) {
    throw new SaslException("No client provider for requested mechanism");
}

SaslServer server = Sasl.createSaslServer(
        "SCRAM-SHA-256",
        protocol,
        serverName,
        properties,
        serverCallbackHandler);

if (server == null) {
    throw new SaslException("No server provider for requested mechanism");
}
~~~

The example illustrates a modern mechanism if supported by installed providers. Not every default JDK provides SCRAM-SHA-256; the application must check providers and actual deployment versions.

The factory can return null if no suitable provider exists. This differs from SaslException: null usually indicates no matching mechanism implementation was found; SaslException reports an engine creation or configuration error.

Variables such as `authorizationId`, `protocol`, `serverName`, and the two CallbackHandlers in the snippet are application-supplied configuration. Callers of the factory must handle `SaslException` and must not fall back to mechanisms outside the allow-list.

## 12. Policy-Based Mechanism Selection

Do not choose a mechanism merely because it appears in the server's advertised list. The client should enforce a minimum policy:

- Only accept approved mechanisms.
- Prefer mechanisms with replay protection and appropriate credential protection.
- Verify server identity when required by the mechanism/protocol.
- Do not silently downgrade to a weaker mechanism.
- Use TLS properly when the mechanism sends readable credentials on the wire.
- Verify that the provider actually implements the mechanism and required properties.

SCRAM-SHA-256 is a modern challenge-response choice when supported by the provider. GSSAPI suits Kerberos/SSO environments. EXTERNAL uses an identity already established by an outer security layer such as client certificates. PLAIN should only be used over TLS with server authentication and proper configuration.

Avoid new deployments based on legacy or weak mechanisms such as DIGEST-MD5, CRAM-MD5, or mechanisms that no longer meet modern security policies.

## 13. CallbackHandler Supplies Authentication Information

Java SASL uses `javax.security.auth.callback.CallbackHandler` to decouple credential retrieval from the SASL mechanism. Providers may request callbacks such as:

- `NameCallback`: username.
- `PasswordCallback`: password/secret.
- `RealmCallback` or `RealmChoiceCallback`: realm in mechanisms requiring realms.
- `AuthorizeCallback`: server decides whether the authentication identity is allowed to use the requested authorization identity.

Specific callbacks depend on the mechanism. Do not assume every mechanism requires username/password; GSSAPI or EXTERNAL may rely on other credentials/contexts.

CallbackHandler must retrieve credentials from a secure store, must not hard-code passwords in source code, and must not write passwords/tokens to logs. Clear PasswordCallback contents once the provider no longer needs them per the API lifecycle.

## 14. Authentication Identity and Authorization Identity

Authentication identity (authcid) is the identity the client proves during the SASL process. Authorization identity (authzid) is the identity the client wants permission to act on behalf of.

The two values may be the same or different. The server must apply policy to decide whether authcid is allowed to use that authzid.

`AuthorizeCallback` enables the server to make this decision:

~~~java
public void handle(Callback[] callbacks)
        throws IOException, UnsupportedCallbackException {
    for (int i = 0; i < callbacks.length; i++) {
        if (callbacks[i] instanceof AuthorizeCallback) {
            AuthorizeCallback callback =
                    (AuthorizeCallback) callbacks[i];

            boolean allowed = authorizationPolicy.allows(
                    callback.getAuthenticationID(),
                    callback.getAuthorizationID());

            callback.setAuthorized(allowed);
            if (allowed) {
                callback.setAuthorizedID(
                        callback.getAuthorizationID());
            }
        } else {
            throw new UnsupportedCallbackException(callbacks[i]);
        }
    }
}
~~~

`SaslServer.getAuthorizationID()` should only be used after the authentication exchange is complete and authorization has been approved. Do not use a client-sent username as proof of authorization.

## 15. Negotiated Property: QOP

`Sasl.QOP` specifies the negotiated quality of protection:

| Value | Meaning |
| --- | --- |
| `auth` | Authentication only; no integrity/confidentiality layer from SASL |
| `auth-int` | Provides integrity protection for post-authentication data |
| `auth-conf` | Provides integrity and confidentiality protection |

An application may request a set of accepted QOPs through properties when creating the engine, but the actual result depends on the mechanism/provider and both sides' policies.

After completion, read the negotiated property from client/server and verify it falls within the level permitted by the application. If the application requires auth-conf and the result is only auth, reject the session instead of continuing to transmit sensitive data.

Example client-side check:

~~~java
String qop = (String) saslClient.getNegotiatedProperty(Sasl.QOP);
if (!"auth-conf".equals(qop)) {
    throw new SaslException("Required confidentiality was not negotiated");
}
~~~

The server must also apply corresponding policy before marking the session ready. If the protocol allows multiple QOP levels, specify the accepted list when creating the engine and verify the actual result after completion.

Do not confuse QOP auth with TLS. QOP auth does not encrypt traffic; if confidentiality is required, use TLS or SASL auth-conf per an evaluated design.

## 16. Security Layer: wrap and unwrap

If the negotiated QOP is auth-int or auth-conf, the SASL mechanism can provide a security layer for application data:

~~~java
byte[] protectedData = saslClient.wrap(
        message, 0, message.length);

byte[] plainData = saslClient.unwrap(
        receivedData, 0, receivedData.length);
~~~

On the server, use the corresponding methods on SaslServer. Only call wrap/unwrap after the exchange is complete and the mechanism has negotiated an appropriate security layer.

If QOP is auth, the application must not assume wrap/unwrap will provide encryption or integrity. Always verify negotiated properties before sending data that needs protection.

## 17. Data Framing After the SASL Security Layer

The output of wrap is a protected byte array. The underlying protocol must frame these tokens into messages transmissible over a socket/stream. Upon receipt, the adapter extracts exactly one framed token and passes it to unwrap.

Principles:

- Do not merge or split tokens arbitrarily if framing does not permit it.
- Respect token size limits and negotiated buffer sizes.
- Handle partial network reads/writes at the transport layer.
- Do not feed SASL ciphertext to the application parser before unwrapping.
- Do not ignore integrity/decryption errors.

`Sasl.MAX_BUFFER` and `Sasl.RAW_SEND_SIZE` can provide mechanism buffer limit information. These are properties to check after negotiation; the application still needs its own hard limits to avoid unbounded allocations.

## 18. TLS and Channel Binding

SASL typically runs inside a protocol such as LDAP, SMTP, IMAP, XMPP, or a custom application protocol. TLS and SASL address different layers:

- TLS protects the transport channel, authenticates the server via certificates, and encrypts data in transit.
- SASL authenticates the client/application identity and can negotiate a separate security layer.
- Channel binding, if supported by the mechanism, binds SASL authentication to a specific TLS channel to mitigate relay/MITM risks.

Not every SASL mechanism or JDK provider supports channel binding via a single universal standard property. Check the specific mechanism and provider; do not assume merely enabling TLS provides channel binding.

If PLAIN is used, verify server identity and establish TLS before sending credentials. If using GSSAPI or a SCRAM mechanism with a channel-binding variant, follow the exact configuration of the provider and underlying protocol.

## 19. Errors and Failures During the Exchange

Common errors:

| Scenario | Handling |
| --- | --- |
| Mechanism provider not found | Factory returns null; reject or select another mechanism per policy |
| Invalid challenge/response state | Abort the exchange; do not continue with stale tokens |
| Wrong credentials | Return a generic authentication error per protocol |
| Server rejects authzid | Do not grant authorization |
| QOP below policy | Reject the session |
| Malformed/oversized token | Reject and limit resources |
| SaslException | Mark exchange failed and clean up |
| Transport EOF/timeout | Abort exchange and release state |

Do not retry the same challenge/response on an instance that has entered an error state. Start a new session per policy, with rate limiting and backoff; avoid turning the authentication endpoint into an oracle leaking credentials or account existence.

## 20. Timeouts, Limits, and Replay Protection

A SASL exchange may require multiple round trips. Each connection should limit:

- Total duration of the authentication exchange.
- Wait time per challenge/response.
- Maximum size of each token.
- Number of exchange rounds if the protocol can bound them.
- Number of concurrent authentication sessions.
- Failure counts per account, source, or connection.
- Memory holding state and credential callbacks.

Replay protection depends on the mechanism and protocol. Choose mechanisms with proper nonce/challenge/transcript semantics; do not tack on external nonces unless standardized. Never reuse a response from one session in another session.

## 21. Cleanup and Engine Lifecycle

After success or failure, release the SASL engine:

~~~java
try {
    // Thực hiện challenge/response theo protocol.
    runAuthenticationExchange(client, server);
} finally {
    if (client != null) {
        client.dispose();
    }
    if (server != null) {
        server.dispose();
    }
}
~~~

This example illustrates cleanup; the two variables client/server only appear together if the application manages both sides in a test harness. In production, client and server usually reside in separate processes.

`dispose()` can throw `SaslException`; the enclosing method must declare or handle cleanup errors. If both the exchange and dispose fail, preserve the exchange error as the primary cause and log/record the cleanup error separately to avoid masking the original failure.

Do not reuse SaslClient/SaslServer after dispose. Each connection needs a new instance and separate state. Credential callbacks, sensitive byte arrays, and temporary buffers should be kept for the shortest scope possible; wipe erasable contents upon completion.

## 22. Safe Logging and Diagnostics

Logs should suffice for diagnostics without exposing authentication data:

Should log:
- Separately generated request/connection ID.
- Selected mechanism.
- Negotiated QOP.
- High-level success/failure outcome.
- Reason a provider/configuration failed to meet policy.
- Exchange duration and number of exchange rounds.

Do not log:
- Passwords, bearer tokens, secret keys.
- Challenge/response payloads.
- Raw credential callbacks.
- Tokens after wrap/unwrap.
- Authorization data or identities if policy classifies them as sensitive.

Do not return stack traces, internal provider names, or credential details to the client. Use generic protocol error codes and keep detailed diagnostics in protected logs.

## 23. Common Pitfalls

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Assuming every mechanism has only one challenge | Broken state machine | Follow the specific mechanism/protocol |
| Ignoring initial response | Client/server out of sync | Check hasInitialResponse |
| Treating byte[] as String | Corrupts payload or leaks credentials | Pass raw bytes intact |
| Treating final response as authentication success | Skips final verification | Wait for complete and protocol success |
| Treating isComplete as authorization | Excessive privileges granted | Check authzid/role/tenant separately |
| Sharing SaslClient across connections | Mixed state and races | Dedicated instance per session |
| Not checking for null from provider | NullPointerException or off-policy fallback | Check factory return value |
| Choosing weak mechanisms for compatibility | Weakens protection | Allow-list modern mechanisms |
| Using PLAIN without TLS | Credentials readable on the wire | Only use over TLS with server auth |
| Ignoring QOP | Transmits data without required protection | Check negotiated property |
| Calling wrap/unwrap before complete | Invalid state or engine error | Only use after negotiation |
| Skipping final challenge | Fails to verify server | Process final token per mechanism |
| Returning arbitrary null from callback | Provider cannot resolve credentials/identity | Handle callbacks by type and policy |
| Not disposing engine | Retains state/credentials longer than needed | Clean up on all paths |
| Logging challenges/responses | Leaks authentication data | Redact payloads and credentials |

## 24. Practice Exercises

**Exercise 1 — Draw the state machine.** Choose a modern SASL mechanism supported by a provider. Document the initial response, challenges, responses, and final token; mark when client/server isComplete becomes true.

**Exercise 2 — Client/server APIs.** Create SaslClient and SaslServer using the Sasl factory in a test harness. Test the case where the provider lacks the mechanism and handle null.

**Exercise 3 — Initial response.** Write an adapter checking hasInitialResponse. Compare mechanisms with and without an initial response; distinguish an empty byte array from no message.

**Exercise 4 — Final verification.** Simulate the server sending a final challenge. Ensure the client calls evaluateChallenge on the final token before the protocol reports success.

**Exercise 5 — Authorization ID.** Use AuthorizeCallback to allow authcid to use authzid per policy. Test the rejection case and verify no privileged session is created.

**Exercise 6 — QOP.** Negotiate auth, auth-int, and auth-conf if supported by the provider. Check negotiated properties and only call wrap/unwrap when an appropriate security layer exists.

**Exercise 7 — Transport framing.** Frame challenge/response byte[] values into a test protocol's framing. Test partial reads/writes, empty tokens, and oversized tokens.

**Exercise 8 — TLS policy.** Test the PLAIN mechanism only after TLS server identity is verified. Verify the application rejects insecure transport.

**Exercise 9 — Cleanup and timeout.** Simulate timeouts, wrong credentials, and mid-exchange transport closure. Verify dispose is called and state is not reused.

**Exercise 10 — Security logging.** Verify logs contain no passwords, challenges, responses, tokens, or secrets after failed/successful authentication.

## 25. Takeaways

- SASL is a stateful authentication framework; the number of challenge/response rounds depends on the mechanism and underlying protocol.
- Challenges/responses in Java are opaque `byte[]`; never decode, trim, or log payloads.
- SaslClient processes challenges with evaluateChallenge; SaslServer processes responses with evaluateResponse.
- hasInitialResponse determines whether an initial response exists; an empty byte array does not mean no message.
- isComplete only indicates the exchange finished; authorization and application session readiness are separate steps.
- The server must check authcid/authzid against policy, typically via AuthorizeCallback.
- Only use the wrap/unwrap security layer after the exchange is complete and QOP is verified.
- auth, auth-int, and auth-conf provide different protection levels; never assume auth provides encryption.
- TLS protects transport; channel binding depends on mechanism/provider and is not a universal property supported by every provider.
- Choose modern mechanisms per allow-list/provider; avoid legacy or weak mechanisms in new deployments.
- Limit tokens, duration, rounds, and sessions; clean up with dispose on both success and failure.
- The javax.security.sasl package and client/server APIs have existed since Java 5 and remain applicable in modern Java.
