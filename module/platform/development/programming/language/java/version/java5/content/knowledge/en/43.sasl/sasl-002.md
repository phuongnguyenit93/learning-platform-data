# Roles of SaslClient and SaslServer

SASL (Simple Authentication and Security Layer) is a framework for two connection endpoints to negotiate an authentication mechanism and exchange challenge-response tokens. In Java, `SaslClient` represents the authentication initiator: it receives challenges from the server and generates responses. `SaslServer` represents the verifier: it receives responses, validates authentication data, and may issue subsequent challenges. Once the mechanism completes, the two sides may merely authenticate identities or continue using a security layer to protect application data.

SASL does not open sockets itself, does not package tokens according to application protocol framing, and does not replace TLS. The application or protocol adapter must transfer tokens between client/server, decide allowed mechanisms, supply credentials via callbacks, and handle post-authentication data. The `javax.security.sasl` APIs were introduced in Java 5 and are still used in modern Java.

This lesson belongs to the **SASL** chapter of the `JAVA_VERSION_JAVA5` module. The module systematizes Java 5 foundations that remain practical today; this lesson focuses on the roles of the two endpoints, the challenge-response lifecycle, authentication and authorization, callbacks, QOP, the security layer, and secure implementation principles.

## 1. What Does SASL Solve?

A client/server application requiring authentication typically has to solve several problems: selecting an authentication mechanism, exchanging challenges and responses, verifying credentials, determining which identity the user is allowed to act under, and potentially protecting data after authentication.

SASL standardizes the framework and API contract so that application protocols can use multiple authentication mechanisms through a single model. The specific SASL mechanism determines how tokens are generated, the cryptographic algorithms, the number of exchange rounds, and the ability to provide integrity/confidentiality.

SASL commonly appears in client/server protocols such as mail, directory, messaging, and database protocols. The application must choose a mechanism suited to the protocol, identities, security policy, and installed providers.

## 2. Two Symmetric Roles with Different Duties

| Component | Role | Main Work |
| --- | --- | --- |
| `SaslClient` | Authentication-initiating endpoint | Receives challenges, generates responses, tracks client state |
| `SaslServer` | Authentication-verifying endpoint | Receives responses, validates credentials, issues next challenges |
| `SaslClientFactory` | Client-side factory | Creates a client for a suitable mechanism |
| `SaslServerFactory` | Server-side factory | Creates a server for the selected mechanism |

The client does not decide whether the server accepts the identity. The server is the side that evaluates responses according to the mechanism and the system's authentication policy. Conversely, the server does not generate responses on behalf of the client; it only sends challenges and verifies received tokens.

## 3. Challenge-Response Diagram

```text
Client application                         Server application
       |                                           |
       |---- đề xuất/chọn mechanism -------------->|
       |                                           |
       | SaslClient                                | SaslServer
       |                                           |
       |---- initial response (nếu có) ----------->|
       |                                           | evaluateResponse()
       |<---------------- challenge ---------------|
       | evaluateChallenge()                       |
       |                                           |
       |---------------- response ---------------->|
       |                                           | evaluateResponse()
       |<------------ challenge tiếp theo ---------|
       |              ...                          |
       |                                           |
       |<------ xác thực hoàn tất theo protocol --->|
       |                                           |
       |==== application data / security layer ====|
```

The number of rounds is not fixed. A mechanism may have an initial response, one or more challenges, a final server token, or require no further challenges. The protocol adapter must transfer tokens until the mechanism completes according to its state machine.

## 4. SASL Does Not Replace Protocol Framing

`SaslClient` and `SaslServer` only process byte tokens. They do not prescribe how tokens are transmitted over TCP, TLS, WebSocket, or a specific protocol frame.

The protocol layer must define for itself:

- How to send mechanism names and the set of supported mechanisms.
- How to represent empty tokens, null tokens, and token lengths.
- How to frame tokens so the receiver knows message boundaries.
- How to report authentication errors or mechanism rejections.
- How to distinguish the final handshake token from application data.

Do not concatenate tokens into an arbitrary text string or assume each socket read corresponds to exactly one token. TCP is a byte stream; framing must be handled by the protocol layer.

## 5. Creating SaslClient via Factory

A client application typically calls `Sasl.createSaslClient()` with a list of permitted mechanisms:

```java
String[] mechanisms = configuredMechanisms;
String authorizationId = requestedAuthorizationId;
String protocol = "example-protocol";
String serverName = expectedServerName;
Map<String, String> properties = new HashMap<String, String>();
CallbackHandler callbackHandler = clientCallbackHandler;

SaslClient client = Sasl.createSaslClient(
    mechanisms,
    authorizationId,
    protocol,
    serverName,
    properties,
    callbackHandler
);

if (client == null) {
    throw new SaslException("No supported client mechanism");
}
```

`Sasl.createSaslClient()` searches for a factory from installed SASL providers and creates a client for a suitable mechanism in the list. A `null` result means no compatible factory was found; the application needs to report a configuration error or renegotiate according to protocol policy.

The mechanism list should be ordered by the client's preference. The server must still validate and pick a mechanism from its own allowlist; the order sent by the client cannot override server policy.

`protocol` and `serverName` are contextual information used by the mechanism when needed, such as identifying the target service and host. They are not socket addresses and do not replace server identity verification at the TLS layer or corresponding authentication mechanism.

## 6. Creating SaslServer for the Selected Mechanism

The server creates `SaslServer` with the mechanism chosen by the protocol:

```java
String mechanism = selectedMechanism;
String protocol = "example-protocol";
String serverName = configuredServiceName;
Map<String, String> properties = new HashMap<String, String>();
CallbackHandler callbackHandler = serverCallbackHandler;

SaslServer server = Sasl.createSaslServer(
    mechanism,
    protocol,
    serverName,
    properties,
    callbackHandler
);

if (server == null) {
    throw new SaslException("No server factory for mechanism");
}
```

`Sasl.createSaslServer()` returns `null` if no provider/factory supports the requested mechanism. The server must verify that the mechanism is in the allowlist and permitted by policy before creating an instance.

Do not choose a mechanism merely because the client proposed it. The server must decide acceptable mechanisms based on protection level, provider capabilities, identity, algorithms, and deployment policy.

## 7. Factory and Provider Discovery

`SaslClientFactory` and `SaslServerFactory` are SPIs for providers to supply SASL mechanisms. `Sasl` can locate factories through the Java Security provider mechanism.

Discovery APIs:

- `Sasl.getSaslClientFactories()` lists registered client factories.
- `Sasl.getSaslServerFactories()` lists registered server factories.
- `Sasl.createSaslClient()` creates a client from matching factories.
- `Sasl.createSaslServer()` creates a server for a specific mechanism.

A mechanism name appearing in application configuration does not guarantee the runtime has a supporting provider. Check providers in the deployment environment and test against the actual JDK/library version.

## 8. SASL Mechanisms and Mechanism Selection

A mechanism defines the specific authentication protocol: how challenges are generated, responses computed, secrets verified, replay protection applied, and optionally a security layer created.

When choosing a mechanism, evaluate:

- Is the mechanism accepted by current standards and organizational policy?
- Do both client and server providers support the same mechanism?
- Does the mechanism satisfy mutual authentication requirements?
- Does the mechanism support the required QOP?
- Does the mechanism depend on TLS, Kerberos, a credential store, or any external configuration?
- How are keys/secrets managed, rotated, and revoked?

Do not use a weak or obsolete mechanism just because it is available on an old runtime. The mechanism list must be explicitly configured, tested periodically, and updated per current security standards.

## 9. Initial Response of SaslClient

Some mechanisms require the client to send the first token before the server sends a challenge. Check `hasInitialResponse()`:

```java
if (client.hasInitialResponse()) {
    byte[] initialResponse = client.evaluateChallenge(new byte[0]);
    if (initialResponse != null) {
        sendSaslToken(initialResponse);
    }
}
```

If `hasInitialResponse()` returns false, the client waits for the first challenge from the server. If it returns true, the protocol adapter obtains the initial response by calling `evaluateChallenge()` with an empty challenge per the API contract.

Distinguish a zero-length byte array from `null`. An empty token can still be a valid message; protocol framing must preserve the difference between an empty token, no token, and a completion state.

## 10. Client Challenge Processing via evaluateChallenge()

Upon receiving a challenge from the server, the client passes the token to `evaluateChallenge()`:

```java
byte[] response = client.evaluateChallenge(challenge);
if (response != null) {
    sendSaslToken(response);
}
```

The method updates the mechanism's internal state and returns the response to send back. It may return `null` if the mechanism does not need to send a response at that step; the protocol adapter must handle this according to protocol framing and the state machine without turning null into an empty string.

Do not interpret challenge contents or compute responses outside the mechanism. Doing so breaks provider encapsulation and easily introduces cryptographic bugs.

## 11. Server Response Processing via evaluateResponse()

The server feeds the client-sent token into `evaluateResponse()`:

```java
byte[] nextChallenge = server.evaluateResponse(response);
if (nextChallenge != null) {
    sendSaslToken(nextChallenge);
}
```

The method validates the response according to the SASL mechanism and may return the next challenge. If it returns `null`, there is no challenge to send at that step; this does not automatically mean the handshake is complete. Check `server.isComplete()` to know the authentication state.

Do not accept an identity merely because the method did not throw an exception. The application must confirm completion status and retrieve the authorization identity after the mechanism finishes.

## 12. Tracking isComplete() on Both Sides

`SaslClient.isComplete()` and `SaslServer.isComplete()` indicate whether each endpoint's authentication process has finished.

Client and server may transition to complete at different times because a mechanism might require a final token from one side. The protocol adapter must transfer the final challenge/response according to the mechanism and only switch to the application protocol when both sides satisfy completion conditions.

Do not stop the exchange simply because one side is complete if the mechanism still requires a final token or the protocol needs confirmation on the other side. Conversely, do not continue calling evaluate methods after the mechanism is complete.

## 13. Authentication Identity and Authorization Identity

SASL distinguishes two identities:

- **Authentication identity (authcid)**: the account or principal proving its credentials.
- **Authorization identity (authzid)**: the identity the client wants permission to act on behalf of after authentication.

The client passes the authorization ID to the factory when creating `SaslClient`. A `null` value typically requests using the authentication identity as the authorization identity. An empty string is a distinct value; do not automatically equate it with `null`, and instead follow the conventions of the mechanism and protocol.

The server only accepts authzid if policy permits authcid to act on behalf of that identity. Do not automatically treat a valid authcid as having access to every authzid. This is an important boundary between authentication and authorization.

## 14. Retrieving Identity After Authentication

After `SaslServer.isComplete()` returns true, the server can retrieve the authorization identity:

```java
if (!server.isComplete()) {
    throw new SaslException("SASL exchange is incomplete");
}

String authorizationId = server.getAuthorizationID();
authorizeApplicationAccess(authorizationId);
```

`SaslClient` does not have a `getAuthorizationID()` method. The client only knows the authorization ID the application requested when creating the instance; the requested value is not proof the server approved it. The server retrieves the authorized identity via `SaslServer.getAuthorizationID()` after `isComplete()` returns true, then applies the application's authorization policy.

The authorization ID is an input to application policy: checking roles, tenants, scopes, ACLs, or resource permissions. Successful SASL authentication does not mean the user has permission to perform every operation.

## 15. CallbackHandler Keeps Credentials Out of Protocol Code

SASL uses `CallbackHandler` so the mechanism can request needed information from the application. Common callbacks depend on the mechanism:

| Callback | Purpose |
| --- | --- |
| `NameCallback` | Retrieves the username or authentication identity |
| `PasswordCallback` | Retrieves the password/secret when required by the mechanism |
| `RealmCallback` | Retrieves the default or required realm |
| `RealmChoiceCallback` | Selects one realm from a list |
| `AuthorizeCallback` | Checks whether authcid is permitted to use authzid |

Not every mechanism uses all callbacks. `CallbackHandler` must handle the exact callback types required by the provider and reject unsupported callbacks instead of returning dummy data.

## 16. Client-Side Callbacks

Client callbacks typically retrieve the username, secret, and realm from a credential store or the application's login mechanism:

```java
public void handle(Callback[] callbacks)
        throws IOException, UnsupportedCallbackException {
    for (int i = 0; i < callbacks.length; i++) {
        Callback callback = callbacks[i];

        if (callback instanceof NameCallback) {
            ((NameCallback) callback).setName(loadUserName());
        } else if (callback instanceof PasswordCallback) {
            char[] password = loadPassword();
            ((PasswordCallback) callback).setPassword(password);
            Arrays.fill(password, (char) 0);
        } else {
            throw new UnsupportedCallbackException(callback);
        }
    }
}
```

This is an illustrative skeleton. `PasswordCallback.setPassword()` stores a copy of the character array, so the source array can be cleared immediately after calling this method. The callback's internal copy still needs to be cleared via `PasswordCallback.clearPassword()` after the mechanism finishes reading it. The callback handler may retain a reference to the PasswordCallback supplied during the current SASL call and provide a cleanup step after the corresponding `evaluateChallenge()` or `evaluateResponse()` call returns; do not call `clearPassword()` directly inside `handle()` before the provider reads the callback. In production code, handle cases where the credential store returns no password, avoid leaving multiple secret copies lingering, and never write passwords, tokens, or sensitive challenges to logs.

## 17. Server-Side Callbacks and Authorization Checks

Server callbacks can look up credential verifiers, check realms, and verify delegation rights:

```java
if (callback instanceof AuthorizeCallback) {
    AuthorizeCallback authorize = (AuthorizeCallback) callback;
    String authcid = authorize.getAuthenticationID();
    String authzid = authorize.getAuthorizationID();

    boolean allowed = authorizationService
        .mayActAs(authcid, authzid);

    authorize.setAuthorized(allowed);
    if (allowed) {
        authorize.setAuthorizedID(authzid);
    }
}
```

In real applications, do not store plaintext passwords for direct comparison. Choose a credential storage mechanism suited to the SASL mechanism, use a secure secret verifier, and apply account lockout, rate limiting, rotation, and audit policies.

If the callback rejects authzid, the server must deny authorization. Do not automatically switch to a privileged account or skip the callback to let the handshake proceed.

## 18. Properties Controlling SASL Policy

The `props` parameter passed to the factory lets the application request protection levels or restrict mechanisms. Commonly used standard keys:

| Property | Meaning |
| --- | --- |
| `Sasl.QOP` | Accepted Quality of Protection, such as `auth`, `auth-int`, `auth-conf` |
| `Sasl.SERVER_AUTH` | Client requests server authentication when supported by the mechanism |
| `Sasl.POLICY_NOPLAINTEXT` | Excludes mechanisms vulnerable to simple passive attacks, such as mechanisms exposing passwords |
| `Sasl.POLICY_NOANONYMOUS` | Excludes anonymous mechanisms |
| `Sasl.MAX_BUFFER` | Receive buffer limit for the security layer if supported by the mechanism |
| `Sasl.RAW_SEND_SIZE` | Limit on raw data size sent in the security layer |

Providers and mechanisms may support different sets of properties. Do not assume every mechanism understands every property; check provider documentation and verify negotiated properties upon completion.

## 19. QOP: auth, auth-int, and auth-conf

QOP describes the post-authentication data protection level:

| QOP | Protection | Meaning |
| --- | --- | --- |
| `auth` | Authentication | Authenticates identity; provides no integrity/confidentiality for application data via the SASL layer |
| `auth-int` | Integrity | Detects modified data |
| `auth-conf` | Confidentiality and integrity | Encrypts and verifies data integrity |

Client and server can supply prioritized lists of QOPs, but the final outcome is negotiated by the mechanism/provider. If the application requires confidentiality, verify that the negotiated QOP is `auth-conf`; do not infer it from authentication success.

## 20. Checking Negotiated Properties

After the client/server completes, read the negotiated QOP:

```java
if (!client.isComplete()) {
    throw new SaslException("Client exchange is incomplete");
}

Object qopValue = client.getNegotiatedProperty(Sasl.QOP);
String qop = qopValue == null ? null : qopValue.toString();

if (!"auth-conf".equals(qop)) {
    throw new SaslException("Confidentiality is required");
}
```

The server should also check negotiated properties against its policy. If the client requests `auth-conf` but the result is only `auth` or `auth-int`, reject the connection if confidentiality is mandatory.

Do not assume property values are available before `isComplete()` returns true. Prior to that point, the mechanism has not finished negotiating.

## 21. wrap() and unwrap() When a Security Layer Is Present

If the negotiated QOP is `auth-int` or `auth-conf`, application data must pass through the SASL security layer:

```java
byte[] protectedData = client.wrap(
    plainData, 0, plainData.length
);
sendApplicationFrame(protectedData);

byte[] plainReceived = client.unwrap(
    protectedFrame, 0, protectedFrame.length
);
processApplicationData(plainReceived);
```

The server uses `SaslServer.wrap()` and `SaslServer.unwrap()` correspondingly. Only call these methods after authentication completes and the mechanism has negotiated a security layer. If QOP is `auth`, transmit application data over the normal transport/protocol; do not assume `wrap()`/`unwrap()` are always available.

SASL handshake tokens and protected application data are two distinct message types. The protocol adapter must track state so it does not pass application frames into `evaluateChallenge()` or mistake the final challenge for application data.

## 22. Distinguishing the SASL Security Layer from TLS

TLS protects the transmission channel at the transport layer: encryption, integrity, and usually server authentication via certificates. SASL performs mechanism-based authentication and can provide a security layer at the application layer.

| Capability | TLS | SASL |
| --- | --- | --- |
| Transport protection | Yes | Does not create transport itself |
| Server authentication | Usually via certificate and hostname validation | Yes if supported by mechanism and requested |
| User/service authentication | Not the primary goal of TLS server certificates | Primary goal of SASL |
| Application data integrity/confidentiality | Protects the entire TLS channel | Only when corresponding QOP/security layer is negotiated |

SASL does not replace TLS when full-connection protection, transport metadata protection, or PKI-based server verification is needed. Some mechanisms do not create a security layer; in those cases TLS is usually the appropriate protection layer. If both are used, clearly define which layer is responsible for each security property.

## 23. Handling Errors and Authentication Rejections

Errors can occur at multiple stages:

- No suitable provider or factory.
- Mechanism not permitted by the server.
- Callback failed to retrieve credentials.
- Incorrect response or invalid challenge.
- Authentication succeeded, but authorization was denied.
- Negotiated QOP does not satisfy policy.
- Token exceeds limits or framing is invalid.
- Peer disconnected mid-handshake.

Do not disclose internal details such as whether a username exists, partial password correctness, verifiers, or challenge contents. Return an appropriate protocol error and write security logs at a level sufficient for investigation without containing secrets.

## 24. Dispose and Instance Lifecycle

After the handshake finishes or when an error occurs, call `dispose()` so the mechanism can release resources:

```java
try {
    // Chạy challenge-response và application exchange.
} finally {
    if (client != null) {
        client.dispose();
    }
}
```

The server calls `server.dispose()` similarly. Ensure disposal happens on handshake failure, timeout, or peer connection closure. Do not reuse a disposed instance for another authentication session; create a new instance for each exchange.

## 25. Do Not Share Instances Across Multiple Connections

`SaslClient` and `SaslServer` hold the state of a challenge-response session, including the current step, negotiated properties, and security layer state. Design each instance for one connection session; do not share a client/server object across multiple users or concurrent sockets.

Separate factories/providers (which can be used to create instances) from authentication instances (which are tied to a specific session). Arbitrary synchronization around a shared instance cannot substitute for per-connection lifecycle design.

## 26. Protocol-Adapter-Level State Machine Example

A protocol adapter can organize the exchange loop as follows:

```text
1. Server kiểm tra mechanism trong allowlist và tạo SaslServer.
2. Client tạo SaslClient từ danh sách mechanism được phép.
3. Nếu client.hasInitialResponse(), client tạo token ban đầu và gửi.
4. Server nhận token, gọi evaluateResponse(), gửi challenge nếu có.
5. Client nhận challenge, gọi evaluateChallenge(), gửi response nếu có.
6. Lặp bước 4-5 theo framing và state machine của protocol.
7. Chuyển final token nếu mechanism yêu cầu.
8. Xác nhận client.isComplete() và server.isComplete().
9. Kiểm tra authorization ID và negotiated QOP ở hai phía.
10. Chuyển sang application data; wrap/unwrap nếu có security layer.
11. Dispose instance khi phiên kết thúc.
```

This is a general sequence, not a byte-for-byte loop applicable to every mechanism. Some protocols have separate success messages or represent the final token under specific rules; the adapter must follow the protocol and mechanism specifications.

## 27. Client QOP and Policy Configuration

Example of a client requiring confidentiality, requesting server authentication, and excluding anonymous/plaintext mechanisms per policy:

```java
Map<String, String> properties = new HashMap<String, String>();
properties.put(Sasl.QOP, "auth-conf");
properties.put(Sasl.SERVER_AUTH, "true");
properties.put(Sasl.POLICY_NOANONYMOUS, "true");
properties.put(Sasl.POLICY_NOPLAINTEXT, "true");
```

The example only permits `auth-conf` because confidentiality is mandatory. If business rules allow fallback, a prioritized QOP list may be configured; after the handshake, you must still verify the negotiated QOP and reject the session if the result falls below policy.

`POLICY_NOPLAINTEXT` is a policy that filters mechanisms by their mechanism characteristics; it does not replace TLS and does not guarantee all other credentials/tokens are encrypted on the transport. When a mechanism does not provide confidentiality, use TLS if channel protection is required.

## 28. Testing Both Sides and Token Exchange

A SASL test should verify both client and server using the same provider/mechanism:

1. Create `SaslClient` with the configured mechanism.
2. Create `SaslServer` for the exact mechanism.
3. Send the initial response if the client has one.
4. Pass each token between `evaluateChallenge()` and `evaluateResponse()`.
5. Verify both sides complete according to the protocol.
6. Check the authorization ID and negotiated QOP.
7. If QOP has a security layer, test `wrap()`/`unwrap()` round-trips.
8. Dispose both instances across all exit paths.

Do not merely mock `SaslClient` or `SaslServer` and claim authentication works. Write integration tests with real providers, test credentials, and actual protocol framing.

## 29. Testing Errors and Token Limits

Beyond the happy path, tests should cover:

- Mechanism unsupported by providers.
- Server rejecting a mechanism outside the allowlist.
- Wrong password or credential verifier.
- Callback receiving an unsupported callback type.
- Valid authcid but disallowed authzid.
- Out-of-order, duplicated, or invalid tokens.
- Tokens exceeding protocol size limits.
- Peer closing the connection between challenge-response rounds.
- Negotiated QOP lower than required.
- Security layer detecting tampered data or invalid tokens.

Limit token sizes before allocating large buffers. Do not allow an unauthenticated peer to force the server to retain unbounded memory by sending huge tokens or dragging out the handshake indefinitely. Set timeouts and round limits per protocol/mechanism where appropriate.

## 30. Logging and Operational Observability

Operational logs should help identify the mechanism and outcome without exposing secrets:

- Log the selected mechanism, protocol/service name, and handshake duration.
- Log success/failure outcome and normalized reason categories.
- Log the negotiated QOP and authorization ID according to data policy.
- Log round counts/token sizes if useful, without logging token contents.
- Never log passwords, challenge-responses, credential verifiers, or key material.
- Track error rates by mechanism/provider and timeouts.

Do not return detailed error messages that help an attacker distinguish nonexistent accounts from wrong passwords. More detail may be recorded in controlled internal logs, provided secrets are stripped and access is restricted.

## 31. Common Pitfalls

| Pitfall | Consequence | Resolution |
| --- | --- | --- |
| Thinking SASL opens sockets itself | Nowhere to transmit tokens | Protocol adapter transports and frames tokens |
| Assuming the server automatically picks safely | Client might force weak mechanisms if server does not filter | Server uses allowlist and policy |
| Treating `evaluateResponse()` returning null as complete | Skips final token or state | Check `isComplete()` and protocol state |
| Checking only client complete | Server might not have finished verifying | Track both sides and final exchange |
| Confusing authcid with authzid | Wrong delegation privileges granted | Verify authorization separately |
| Failing to handle callbacks | Cannot obtain credentials or skips privilege checks | Implement CallbackHandler per mechanism |
| Writing secrets/tokens to logs | Leaks credentials or authentication data | Log sanitized metadata |
| Thinking QOP auth means encrypted | Application data may be unprotected | Check negotiated QOP |
| Calling wrap/unwrap before complete | Security layer not ready | Only use after handshake and when QOP supports it |
| Using SASL instead of TLS for all data | May leave full transport unprotected | Combine with TLS as required |
| Sharing instances across multiple sockets | Mixes state across sessions | One instance per exchange |
| Not disposing on error | Retains resources or secrets longer than necessary | Dispose during cleanup |

## 32. Practice Exercises

### Exercise 1: Client Role

**Question:** What does `SaslClient.evaluateChallenge()` take and return?

**Answer:** It takes challenge bytes from the server and returns response bytes the client must send back, or null if no response is needed for that step.

### Exercise 2: Server Role

**Question:** `SaslServer.evaluateResponse()` can return null. Can we conclude authentication is complete?

**Answer:** No. Check `SaslServer.isComplete()` and protocol state; null only indicates there is no challenge to send for the current step.

### Exercise 3: Two Identities

**Question:** How do Authentication ID and Authorization ID differ?

**Answer:** Authentication ID proves credentials; Authorization ID is the identity the client wishes to represent. The server must verify delegation permission.

### Exercise 4: QOP

**Question:** Does QOP `auth` encrypt application data using SASL?

**Answer:** No. It only authenticates; integrity/confidentiality via the SASL layer requires `auth-int` or `auth-conf`.

### Exercise 5: Provider

**Question:** `Sasl.createSaslServer()` returns null. What is the common cause?

**Answer:** No server factory/provider supports the requested mechanism in the current runtime.

### Exercise 6: Lifecycle

**Question:** Can a `SaslClient` be reused for the next connection after dispose?

**Answer:** No. Create a new instance for each authentication session and dispose the old instance upon completion.

## 33. Rules for Applying in Modern Java

1. Use `SaslClient` on the authentication-initiating side and `SaslServer` on the verifying side.
2. Let factories/providers create instances; check for missing suitable providers.
3. Let the server select the mechanism from an allowlist according to security policy.
4. Let the protocol adapter handle framing, token transport, and final success messages.
5. Use `hasInitialResponse()`, `evaluateChallenge()`, `evaluateResponse()`, and `isComplete()` according to the state machine.
6. Distinguish authentication identity from authorization identity; check delegation permissions on the server.
7. Use `CallbackHandler` to retrieve credentials and verify authorization; do not hardcode secrets.
8. Check negotiated QOP before transitioning to application data.
9. Only call `wrap()`/`unwrap()` when a security layer has been negotiated and completed.
10. Use TLS when full transport protection is needed or when the mechanism does not provide confidentiality.
11. Limit tokens, rounds, and handshake duration; do not log secrets/tokens.
12. Dispose each instance and create a separate instance per connection.

`SaslClient` and `SaslServer` are two halves of the same authentication mechanism. The client generates responses to challenges, and the server verifies and orchestrates the outcome; the protocol adapter connects both sides and manages framing. By clearly separating authentication, authorization, QOP, and TLS, Java applications can use SASL in its proper role, control mechanisms, and avoid confusing successful authentication with an encrypted transmission channel.

## API References

- [SaslClient — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.security.sasl/javax/security/sasl/SaslClient.html)
- [SaslServer — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.security.sasl/javax/security/sasl/SaslServer.html)
- [Sasl — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.security.sasl/javax/security/sasl/Sasl.html)
- [CallbackHandler — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/security/auth/callback/CallbackHandler.html)
- [AuthorizeCallback — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.security.sasl/javax/security/sasl/AuthorizeCallback.html)
