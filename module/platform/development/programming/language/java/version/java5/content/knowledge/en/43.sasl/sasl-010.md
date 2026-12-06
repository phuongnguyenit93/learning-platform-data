# Disposing Contexts and Handling Authentication Failures

## 1. Why Does SASL Need Explicit Lifecycle Management?

SASL (Simple Authentication and Security Layer) is a framework for applications to negotiate an authentication mechanism and, depending on the chosen mechanism and quality of protection, establish a post-authentication data protection layer. Java provides the SASL API in the javax.security.sasl package since Java 5.

The two core interfaces are:

- SaslClient: holds client-side authentication state, processes challenges from the server, and generates responses.
- SaslServer: holds server-side authentication state, processes responses from the client, and generates subsequent challenges.

Both have a dispose() method. This method allows the implementation to release resources and sensitive data held by the SASL mechanism. If not released in a timely manner, the application may retain buffers, mechanism state, temporary credentials, or internal resources longer than necessary.

This lesson belongs to the **SASL** chapter of the **JAVA_VERSION_JAVA5** module. The content focuses on the SaslClient/SaslServer lifecycle, when to dispose, handling SaslException and callback errors, distinguishing authentication from authorization, protecting passwords, handling QOP and the security layer, as well as cleanup upon timeout/cancellation/connection closure. The standard SASL API from Java 5 remains valuable; examples do not rely on obsolete or provider-specific authentication mechanisms.

## 2. SASL Lifecycle Phases

A SASL session typically goes through these phases:

~~~text
Tạo SaslClient / SaslServer
          |
          v
Trao đổi challenge <-> response
          |
          v
Handshake SASL hoàn tất?
      /          \
    chưa          rồi
     |             |
tiếp tục           v
challenge       Đọc negotiated properties
                  |
                  v
          Có security layer?
             /        \
           có          không
           |             |
      wrap/unwrap      Dùng transport
      cho mỗi message  bảo vệ riêng
           \            /
            v          v
           Kết thúc kết nối
                  |
                  v
                dispose()
~~~

Dispose is the final step ending the lifecycle of a SASL object. Do not call dispose immediately when the handshake completes if the application still needs that object's security layer to wrap/unwrap data.

If the handshake fails, the application aborts the connection, or the task is canceled, any created SASL object must still be released. Do not keep using a context in an error state as if it could be arbitrarily recovered.

## 3. What Does dispose() Do?

SaslClient.dispose() and SaslServer.dispose() ask the implementation to release system resources or sensitive information used by the SASL object. Both methods can throw SaslException.

Types of state that may need releasing depending on mechanism/provider:

- Buffers containing challenge/response data.
- Internal state of the authentication process.
- Temporary credential data.
- Cryptographic or native resources managed by the provider.
- Message protection state such as sequence numbers or security-layer context.

Do not assume every implementation always retains all of the data types above; those are provider details. The important point is that the application must call dispose when ownership of the object ends so the provider has the opportunity to clean up.

Dispose is not a socket-closing operation. The application must still close transports, channels, streams, and network buffers under their own ownership.

After dispose, do not continue calling evaluateChallenge(), evaluateResponse(), wrap(), unwrap(), or reading negotiated properties. Treat the object as having reached the end of its lifecycle. The API does not guarantee dispose is safe to call repeatedly; manage lifecycle so dispose is invoked only once.

## 4. When to Call dispose()?

| Scenario | Action |
|---|---|
| SASL handshake fails | Dispose the created object and close/reset the transport session |
| Authentication completes, QOP is auth | Read needed properties; dispose once the SASL session is no longer used |
| QOP is auth-int or auth-conf | Retain the object for wrap/unwrap until the security layer ends |
| Client/server closes connection | Dispose the object and release transport |
| Request times out or is canceled | Stop tasks, close transport per policy, dispose object |
| Callback or provider throws an error | Do not reuse the failed context; dispose and handle error |
| Connection unexpectedly closed by peer | Dispose the context during connection cleanup |

If the application uses SASL only for authentication and all subsequent data protection is handled by TLS, it can dispose after the handshake completes and required negotiated properties have been read. If a SASL security layer was negotiated, keep the object until no more messages need wrap/unwrap.

Do not dispose an object while another thread is still using it. SaslClient/SaslServer are stateful objects; do not assume they are thread-safe or reentrant. Each connection should have clear ownership and serialize operations on the same context.

## 5. Creating SaslClient and Checking Supported Mechanisms

Sasl.createSaslClient() locates a provider capable of creating one of the requested mechanisms:

~~~java
import java.util.HashMap;
import java.util.Map;
import javax.security.sasl.Sasl;
import javax.security.sasl.SaslClient;
import javax.security.sasl.SaslException;

String[] mechanisms = new String[] {
    "SCRAM-SHA-256",
    "GSSAPI"
};

Map<String, Object> properties =
    new HashMap<String, Object>();

SaslClient client = Sasl.createSaslClient(
    mechanisms,
    authorizationId,
    "my-protocol",
    serverName,
    properties,
    clientCallbackHandler
);

if (client == null) {
    throw new SaslException(
        "Không có SASL provider hỗ trợ mechanism được phép"
    );
}
~~~

The example illustrates a list of mechanisms permitted by the application. The actual mechanism must be chosen based on the server, providers, and deployment policy. Do not assume every JDK installs the same providers or mechanisms.

If no matching mechanism exists, createSaslClient() may return null. This case must be handled explicitly; do not continue as though the client had been created.

Do not automatically try a weaker mechanism after authentication fails. Uncontrolled fallback can create a downgrade path. Allowed mechanisms must be preconfigured, and the server must choose from the set accepted by the client.

## 6. Creating SaslServer and Handling Unavailable Mechanisms

The server creates SaslServer for the mechanism selected in the application protocol:

~~~java
import javax.security.sasl.Sasl;
import javax.security.sasl.SaslException;
import javax.security.sasl.SaslServer;

SaslServer server = Sasl.createSaslServer(
    selectedMechanism,
    "my-protocol",
    serverName,
    serverProperties,
    serverCallbackHandler
);

if (server == null) {
    throw new SaslException(
        "Server không có provider cho mechanism đã chọn"
    );
}
~~~

SaslServer should only be created after the server confirms the mechanism belongs to its allowlist. Do not blindly trust a mechanism name sent by the client without checking.

If the server does not support the mechanism, reject the authentication session with an appropriate protocol error. Do not switch to another mechanism that the client did not request or that is outside policy.

SaslServer holds the state of a single authentication session. Create a separate instance for each connection/authentication exchange; never share one object across multiple clients.

## 7. Challenge-Response and the Role of isComplete()

SaslClient and SaslServer manage handshake state. The client uses:

- hasInitialResponse() to know whether the mechanism has an initial response.
- evaluateChallenge() to process a challenge and generate a response.
- isComplete() to know whether the authentication exchange has finished.

The server uses:

- evaluateResponse() to process a response and generate the next challenge if needed.
- isComplete() to know whether the authentication exchange has finished.
- getAuthorizationID() to obtain the authorization identity after completion.

The application protocol must define how mechanism names, challenges, responses, empty tokens, and success/failure signals are transmitted. The SASL API does not send bytes over sockets itself and does not prescribe framing for every protocol.

Client-side pseudo-code example:

~~~java
if (client.hasInitialResponse()) {
    byte[] initial = client.evaluateChallenge(new byte[0]);
    transport.sendSaslResponse(initial);
}

while (!client.isComplete()) {
    byte[] challenge = transport.readSaslChallenge();
    byte[] response = client.evaluateChallenge(challenge);
    transport.sendSaslResponse(response);
}
~~~

This is pseudo-code because transport framing depends on the specific protocol. Some protocols distinguish a null token from a zero-length token; do not convert null to an empty array or vice versa unless allowed by the protocol specification.

The server must also call evaluateResponse() in the exact response order defined by the protocol. Only treat authentication as successful when the SASL object reports complete and the application protocol has processed the final outcome per its framing.

## 8. Handshake Completion Does Not Mean the Connection Is Closed

After client.isComplete() or server.isComplete() returns true, the authentication exchange has finished. However, the connection may continue using the SASL security layer.

Post-handshake steps typically are:

1. Read negotiated properties.
2. Determine the selected QOP.
3. If QOP is auth, use transport protection (typically TLS) for subsequent data.
4. If QOP is auth-int or auth-conf, use SaslClient/SaslServer wrap/unwrap for application data per protocol.
5. Keep the SASL object until the security layer is no longer in use.
6. Dispose when closing the connection or ending context ownership.

Do not dispose immediately after isComplete() if wrap/unwrap is still needed. Authentication completion and security layer usage are two separate milestones.

## 9. Reading Negotiated Properties Upon Completion

Negotiated properties are only meaningful after the authentication exchange completes. Example for QOP:

~~~java
if (!client.isComplete()) {
    throw new IllegalStateException(
        "Chưa thể đọc negotiated properties"
    );
}

Object qopValue = client.getNegotiatedProperty(Sasl.QOP);

if (qopValue == null) {
    throw new SaslException(
        "Provider không cung cấp negotiated QOP"
    );
}

String qop = qopValue.toString();
~~~

Sasl.QOP can take the standard values:

| QOP | Meaning |
|---|---|
| auth | Authentication |
| auth-int | Authentication and integrity for messages |
| auth-conf | Authentication, integrity, and confidentiality for messages |

Do not infer QOP from requested configuration. Inspect the actual negotiated value. Client and server need compatible policies; if the application requires integrity or confidentiality, reject the connection if the outcome is auth.

Do not read negotiated properties before completion, and do not keep the object alive solely to read properties after it has already been disposed.

## 10. Configuring QOP According to Protection Requirements

The application can pass properties when creating client/server:

~~~java
Map<String, Object> properties =
    new HashMap<String, Object>();

properties.put(
    Sasl.QOP,
    "auth-conf,auth-int"
);
~~~

This example asks the provider to negotiate one of the integrity-enabled levels; it does not allow authentication-only. The server must also be configured with a matching policy.

If the application accepts QOP auth because TLS protects the entire transport, explicitly document that decision in policy. SASL QOP auth does not itself provide integrity or confidentiality for messages.

Do not request auth-int/auth-conf and then skip calling wrap()/unwrap(). When a security layer is negotiated, every application message within the SASL scope must pass through the corresponding protection layer per protocol.

## 11. wrap() and unwrap() After Authentication

When QOP requires a security layer, client and server use wrap/unwrap to protect data:

~~~java
byte[] protectedMessage = client.wrap(
    applicationBytes,
    0,
    applicationBytes.length
);

transport.send(protectedMessage);
~~~

Receiving side:

~~~java
byte[] protectedMessage = transport.readProtectedMessage();

byte[] applicationMessage = server.unwrap(
    protectedMessage,
    0,
    protectedMessage.length
);
~~~

The code is illustrative; client/server must use the corresponding objects and exact protocol framing.

Wrap/unwrap are stateful. The application must preserve message ordering and must not let multiple threads call them concurrently on the same SASL object unless the provider guarantees thread safety. Do not mix wrapped messages with raw messages on the same security-layer stream.

When the connection ends, stop all producers/consumers using the SASL object before disposing.

## 12. Distinguishing Authentication Errors from Transport Errors

Not all errors during a SASL exchange share the same root cause:

| Error Category | Example | Resolution |
|---|---|---|
| Mechanism/authentication | Wrong credentials, invalid challenge, proof mismatch | Reject authentication, dispose context |
| Callback | Unsupported callback, credential store error | Stop exchange, record internal error |
| Transport | Socket closed, timeout, I/O error | Close/reset connection, dispose context |
| Protocol/framing | Out-of-order token, invalid length | Reject session, stop parsing tokens |
| Policy | Disallowed mechanism/QOP | Reject, do not fall back weaker |
| Cleanup | dispose() throws SaslException | Record cleanup failure without masking primary error |

SaslException is the primary SASL mechanism exception and may contain a cause. Transport read/write errors are typically IOException. CallbackHandler.handle() may throw IOException or UnsupportedCallbackException.

Do not send verbatim stack traces, account names, passwords, or credential store details to the peer. The client should receive only a suitably generic authentication failure message; internal logs need correlation IDs and sanitized technical details.

## 13. Handling SaslException During Challenge-Response

SaslException can occur when evaluateChallenge(), evaluateResponse(), wrap(), unwrap(), or dispose() encounters a mechanism/provider error.

Client-side example:

~~~java
try {
    byte[] response = client.evaluateChallenge(challenge);
    transport.sendSaslResponse(response);
} catch (SaslException e) {
    auditAuthenticationFailure(
        client.getMechanismName(),
        "SASL mechanism failed"
    );

    closeConnection();
    throw e;
}
~~~

After a mechanism error, do not continue using the same client object to try another challenge unless the mechanism specification and provider explicitly allow it. For a failed authentication exchange, the safe policy is usually to end the session, dispose the object, and require a new session if permitted.

Never log raw challenges/responses. Tokens may contain proofs, nonces, identity data, or information reusable in security analysis.

## 14. CallbackHandler and Callback Errors

CallbackHandler is the bridge between the SASL mechanism and the application to fetch information such as username, password, realm, or authorization decisions.

Common callbacks:

- NameCallback: retrieves username or identity.
- PasswordCallback: retrieves password/secret needed for the mechanism.
- RealmCallback and RealmChoiceCallback: selects realm if required by the mechanism.
- AuthorizeCallback: decides whether the authentication identity is allowed for the requested authorization identity.

CallbackHandler.handle() may throw IOException or UnsupportedCallbackException. Do not return default values upon encountering an unfamiliar callback; reject if that callback is needed for policy.

Example of handling PasswordCallback by wiping the temporary copy in the handler and calling `clearPassword()` only after the SASL exchange has finished reading the callback:

~~~java
PasswordCallback passwordCallback =
    (PasswordCallback) callback;

char[] password = loadPasswordForUser(userName);

try {
    passwordCallback.setPassword(password);
} finally {
    java.util.Arrays.fill(password, '\0');
}
// Note: call passwordCallback.clearPassword() only after
// evaluateChallenge()/evaluateResponse() returns, not inside handle().
~~~

The example assumes the password comes from a trusted credential store. If loadPasswordForUser returns null or errors, treat it as an internal credential failure. Do not log passwords, and do not convert them to String unnecessarily because String contents cannot be actively wiped.

The SASL mechanism may hold internal copies of credentials or cryptographic derivations. dispose() gives the provider a chance to release that state; it does not replace the application clearing copies it created itself.

## 15. Authentication Identity and Authorization Identity

Authentication answers "who did the peer prove itself to be?". Authorization answers "under which identity is the peer permitted to act?".

SASL can accept an authorization ID from the client and use AuthorizeCallback on the server to decide the mapping:

~~~java
AuthorizeCallback authorize =
    (AuthorizeCallback) callback;

String authenticationId = authorize.getAuthenticationID();
String requestedAuthorizationId = authorize.getAuthorizationID();

String mappedId = mapIdentity(
    authenticationId,
    requestedAuthorizationId
);

if (mappedId != null) {
    authorize.setAuthorized(true);
    authorize.setAuthorizedID(mappedId);
} else {
    authorize.setAuthorized(false);
}
~~~

The server must not accept an arbitrary authorization ID merely because authentication succeeded. Mapping must be based on managed policies, tenants, roles, or service identities.

After SaslServer.isComplete() returns true, server.getAuthorizationID() can be read. Do not call it before complete; the authorization identity is not yet established.

Dispose does not delete or replace the application's login session. The application must still manage principals, sessions, tokens, and access rights under their own lifecycles.

## 16. Protecting Credentials and Sensitive Data

Rules when handling credentials in SASL:

- Use callbacks to retrieve secrets from a credential store rather than hard-coding in source code.
- Clear PasswordCallback via clearPassword() once the mechanism finishes using it.
- Wipe application-created char[] arrays when no longer needed.
- Minimize the number of password copies and their lifetime in memory.
- Never log challenges, responses, passwords, derived keys, or security tokens.
- Do not include credentials in exception messages.
- Use mechanisms aligned with TLS and the system's authentication policy.
- Do not pick a mechanism just because it is easy to implement if it fails security requirements.

SASL PLAIN transmits credentials in a form recoverable from the mechanism payload; use it only when protected by TLS with verified server identity and allowed by policy. Never use PLAIN over unencrypted connections.

Do not place obsolete or deprecated mechanisms into preference lists. Check providers and platform documentation to choose mechanisms currently supported.

## 17. Disposing When Connection Succeeds Without a Security Layer

If QOP is auth and TLS or another transport handles integrity/confidentiality, the SASL object can be disposed after:

1. Handshake completes.
2. Application reads required negotiated properties.
3. Authorization identity is verified and mapped to a principal.
4. No further wrap()/unwrap() calls will occur on the object.

Then the application continues the protocol session using the selected transport protection layer.

Do not dispose before retrieving the authorization ID or required negotiated properties. Do not keep the object around longer just because the connection remains open if the SASL object is no longer used.

## 18. Disposing When a SASL Security Layer Exists

If QOP is auth-int or auth-conf, the SASL object remains needed after authentication to protect messages. Workflow:

1. Keep the client/server object bound to the connection.
2. Serialize wrap()/unwrap() according to protocol order.
3. Treat security layer errors as connection errors.
4. When closing the connection, stop running operations.
5. Call dispose() exactly once.
6. Release buffers and transport.

If the application disposes right after authentication, subsequent messages will no longer be protected by SASL. If the application calls wrap/unwrap after dispose, behavior is undefined.

Never share the same SASL object across multiple connections or multiple users.

## 19. Timeouts, Cancellation, and Connection Closure

The SASL API does not manage overall timeouts for sockets or protocol exchanges itself. The application must bound challenge/response wait times at the transport and orchestration layers.

Upon timeout or cancellation:

- Mark the exchange canceled so no further challenges are accepted.
- Close or reset the connection per protocol.
- Prevent other threads from calling evaluate/wrap/unwrap.
- Dispose the SASL object.
- Cancel read/write tasks and release buffers.
- Record timeout/cancellation separately from invalid credentials.

Do not reuse the same SaslClient/SaslServer after a mid-handshake timeout. A late-arriving challenge could leave the state machine out of sync with the peer.

If cancellation occurs while dispose is already running, do not invoke dispose a second time from another cleanup branch. Use clear ownership or a synchronized lifecycle flag so one place owns cleanup.

## 20. Cleanup Pattern Using try/finally

Java 5 does not have try-with-resources or suppressed exceptions. The application must preserve the primary error and prevent a dispose error from accidentally masking authentication/transport errors.

A helper can log cleanup errors:

~~~java
import java.util.logging.Level;
import java.util.logging.Logger;
import javax.security.sasl.SaslClient;
import javax.security.sasl.SaslException;

public final class SaslCleanup {

    private static final Logger LOG =
        Logger.getLogger(SaslCleanup.class.getName());

    public static void disposeClient(
            SaslClient client,
            Throwable primaryFailure) throws SaslException {

        if (client == null) {
            return;
        }

        try {
            client.dispose();
        } catch (SaslException cleanupFailure) {
            if (primaryFailure == null) {
                throw cleanupFailure;
            }

            LOG.log(
                Level.WARNING,
                "SASL client dispose failed while handling another error",
                cleanupFailure
            );
        }
    }
}
~~~

Usage within a client-owning scope:

~~~java
SaslClient client = createClient();
Throwable primaryFailure = null;

try {
    runAuthenticationAndConnection(client);
} catch (SaslException e) {
    primaryFailure = e;
    throw e;
} catch (IOException e) {
    primaryFailure = e;
    throw e;
} catch (RuntimeException e) {
    primaryFailure = e;
    throw e;
} catch (Error e) {
    primaryFailure = e;
    throw e;
} finally {
    SaslCleanup.disposeClient(client, primaryFailure);
}
~~~

This example retains the object throughout runAuthenticationAndConnection(), including while the security layer is active. If dispose is the sole error, the helper throws SaslException; if a primary error already occurred, the cleanup failure is logged so it does not replace the original error.

On Java 7+, Throwable.addSuppressed() can attach cleanup errors to the primary exception. That API did not exist in Java 5, so it is not used in Java 5-compatible examples.

The server applies the same principle with SaslServer.dispose(). Do not let multiple layers jointly own one object without deciding who performs final cleanup.

## 21. Do Not Retry with a Weaker Mechanism After Authentication Failure

A credential error or invalid challenge is not a reason to automatically switch to a weaker mechanism.

Example of a dangerous flow:

~~~text
Mechanism mạnh thất bại
        |
        v
Thử mechanism khác ít bảo vệ hơn
        |
        v
Chấp nhận đăng nhập
~~~

This approach can create a downgrade attack or allow authentication policy to be bypassed when a peer deliberately triggers errors.

Appropriate handling:

- Only negotiate mechanisms in the allowlist.
- Client pre-determines acceptable mechanisms.
- Server selects a mechanism in the intersection per policy.
- If the selected mechanism fails, end the exchange.
- If retry is needed, start a new connection/session per policy without lowering protection levels.
- Record reasons internally without disclosing credential details to the peer.

Do not fall back from an authentication mechanism with integrity/confidentiality to auth-only if the application requires a security layer.

## 22. Testing Dispose and Authentication Failures

Lifecycle tests must verify dispose is called on both success and failure paths:

| Scenario | Expected Result |
|---|---|
| Client handshake succeeds, QOP auth | Read properties, map identity, then dispose |
| Client handshake succeeds, QOP auth-int | Retain client until connection ends |
| Server handshake succeeds, QOP auth-conf | Retain server to unwrap/wrap messages |
| No provider for mechanism | Reject; do not use null object |
| Wrong credentials | Stop exchange and dispose |
| Unsupported callback | Stop exchange and clean up |
| Transport closed mid-challenge | Dispose and close/reset connection |
| Timeout mid-handshake | Do not reuse context |
| dispose() throws SaslException | Record cleanup failure |
| Primary error plus dispose error | Preserve primary error, log cleanup failure |
| Client canceled during wrap | Serialize/cancel operation then dispose |
| Disallowed Authorization ID | Deny authorization even though authentication succeeded |
| QOP fails policy | Reject before sending application data |
| Strong mechanism fails | No automatic downgrade |
| Normal connection close | Stop I/O then dispose exactly once |

Use controlled test providers or test mechanisms to simulate dispose failures, callback failures, and handshake failures. Never store real credentials or tokens in test fixtures.

## 23. Common Pitfalls

| Pitfall | Consequence | Resolution |
|---|---|---|
| Not calling dispose | Retains resources/secrets longer than needed | Dispose during connection cleanup |
| Disposing immediately after isComplete | Loses wrap/unwrap capability if a security layer exists | Keep object until connection ends |
| Calling wrap/unwrap after dispose | Uses an expired-lifecycle context | Bind ownership and lifecycle |
| Sharing SaslClient across multiple threads | Races in state and sequences | Serialize or use one object per connection |
| Not handling createSaslClient returning null | NullPointerException or policy bypass | Reject if no provider exists |
| Not checking isComplete | Reads negotiated properties too early | Wait for handshake completion |
| Swallowing SaslException | Continues using a broken context | Stop exchange, dispose |
| Logging challenges/responses | Leaks authentication data | Log sanitized metadata |
| Not clearing PasswordCallback | Credentials remain in memory longer | clearPassword and wipe char[] copies |
| Accepting arbitrary authorization IDs | Authentication mistaken for access privilege | AuthorizeCallback and policy mapping |
| QOP required yet skipping wrap/unwrap | Messages unprotected contrary to policy | Check QOP and apply security layer |
| Falling back to weak mechanisms | Downgrade | Allowlist and fail closed |
| Dispose failure masking primary error | Loses root cause | Preserve primary exception, log cleanup failure |
| Closing socket but forgetting dispose | Leaves SASL state in the application | Clean up both transport and SASL context |

## 24. Self-Check Exercises

### Exercise 1 — dispose()

What are SaslClient.dispose() and SaslServer.dispose() used for?

**Answer:** Asking the SASL provider to release resources and sensitive data currently used by the context.

### Exercise 2 — When to Dispose

Should you dispose immediately when isComplete() returns true?

**Answer:** Only when the context is no longer needed. If QOP is auth-int or auth-conf, keep the object to wrap/unwrap messages until the connection ends.

### Exercise 3 — Unsupported Provider

What does Sasl.createSaslClient() returning null mean?

**Answer:** No provider could create a client for the requested mechanism list and configuration. The application must reject or handle per policy.

### Exercise 4 — QOP

How does auth-int differ from auth?

**Answer:** auth-int adds message integrity; auth authenticates only and provides no security-layer integrity/confidentiality.

### Exercise 5 — Callbacks

After supplying a password to PasswordCallback, what should the application do?

**Answer:** Call clearPassword() and wipe application-created char[] copies when no longer needed.

### Exercise 6 — Authentication and Authorization

Does successful authentication automatically allow any authorization ID?

**Answer:** No. The server must verify AuthorizeCallback and enforce separate mapping policy.

### Exercise 7 — Cleanup Failure

If dispose() throws SaslException while handling a transport error, what should the application do?

**Answer:** Preserve the transport error as the primary error, log the cleanup failure, and prevent the cleanup error from masking the original cause.

### Exercise 8 — Downgrade

Should you automatically try a weaker mechanism when a strong mechanism fails?

**Answer:** No. Only negotiate mechanisms in the allowlist; authentication failure must end the exchange per policy.

## 25. Takeaways for Modern Java

**dispose() ends the lifecycle of SaslClient/SaslServer and gives the provider an opportunity to release state and sensitive data.** Call dispose during cleanup on handshake failure, connection closure, timeout, or cancellation. Do not dispose immediately after isComplete if the SASL security layer is still needed to wrap/unwrap messages.

Authentication, authorization, and transport are three separate concerns. Check isComplete before reading negotiated properties; verify the authorization identity against policy; check actual QOP and use the security layer if auth-int/auth-conf was negotiated. If QOP is only auth, the transport such as TLS must handle data protection.

Handle SaslException, IOException, and CallbackHandler errors at their appropriate layers; never log tokens or passwords; clear PasswordCallback and credential copies. Preserve the primary error if dispose also fails, never reuse a failed context, and never downgrade to a weaker mechanism. The SASL API from Java 5 remains usable in modern applications when paired with supported mechanisms/providers and sound TLS policies.
