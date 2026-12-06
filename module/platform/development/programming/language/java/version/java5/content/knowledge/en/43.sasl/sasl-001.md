# SASL and Protocol-Independent Authentication

## 1. What Problem Does SASL Solve?

SASL (Simple Authentication and Security Layer) is a framework for an application protocol to negotiate an authentication mechanism, exchange challenge/response messages, and optionally establish a post-authentication data protection layer. It helps applications use standardized authentication mechanisms instead of designing custom credential protocols from scratch.

In Java, the `javax.security.sasl` package provides APIs to create a SASL client/server, process challenges, retrieve credentials via callbacks, and protect data using `wrap`/`unwrap` when the negotiated mechanism supports a security layer.

SASL is independent of the application protocol. It can be integrated into LDAP, SMTP, IMAP, XMPP, or a custom protocol. Each protocol must still define how to send the mechanism name, challenges, responses, success/failure notifications, and application data over the transport.

The standard SASL API has been available since Java 5 and is still used in modern Java. You must choose a mechanism that remains appropriate, check the providers, and integrate properly with TLS; do not select a mechanism merely because an older runtime happens to provide it.

## 2. SASL Does Not Replace Transport or TLS

SASL and TLS solve different layers of problems:

| Component | Role |
|---|---|
| TCP/socket/channel | Transports bytes between both endpoints |
| TLS | Encrypts and protects transport integrity, authenticates peer certificates |
| SASL | Negotiates the authentication mechanism and can create a security layer for application data |
| Application protocol | Defines framing, messages, commands, and how SASL is integrated |

TLS usually protects the entire connection. SASL is typically integrated at a specific point in the protocol, such as the SMTP AUTH command or LDAP SASL bind.

A connection can use TLS and SASL at the same time. TLS can authenticate the server using certificates and encrypt the transport; SASL authenticates the user or service account according to the selected mechanism.

SASL is not a cryptographic algorithm. The framework invokes a mechanism provider; the mechanism itself determines how authentication works and whether a security layer exists.

## 3. Authentication Identity and Authorization Identity

SASL distinguishes two identities:

- **Authentication identity (authcid):** the identity proving who it is, such as a user or service account.
- **Authorization identity (authzid):** the identity on whose behalf the client wishes to act after authentication.

For example, a service might authenticate using the service account `billing-agent` but wish to access resources under the privileges of `billing-reader`. The server must check the policy allowing that mapping.

Do not automatically allow the client to choose an arbitrary authzid. Successful authentication only proves that credentials are valid according to the mechanism; authorization still requires a server decision.

In Java, `SaslClient` receives the requested authorization ID when the client is created; the server can retrieve the accepted authorization ID via `SaslServer.getAuthorizationID()` after authentication completes.

## 4. Roles of SASL Client and Server

| Side | Main Type | Responsibility |
|---|---|---|
| Client | `SaslClient` | Receives challenges, generates responses, and protects outgoing data |
| Server | `SaslServer` | Receives responses, generates challenges, and determines the authorization ID |
| Both | `Sasl` | Locates providers and creates client/server instances |
| Provider | `SaslClientFactory` / `SaslServerFactory` | Supplies implementations for mechanisms |
| Callback | `CallbackHandler` | Supplies credentials, realm, and authorization decisions |

SASL does not create sockets or send messages by itself. The application must transfer challenges/responses between the client and server according to the framing of the integrated protocol.

## 5. General Challenge/Response Flow

```text
Client application                         Server application
-----------------                         -----------------
Chọn mechanism  -------------------------> Chấp nhận mechanism
Tạo SaslClient                            Tạo SaslServer
     |                                           |
     |------ initial response (nếu có) -------->|
     |<---------------- challenge --------------|
     |------ response ------------------------->|
     |<--------------- challenge ---------------|
     |------ response ------------------------->|
     |                                           |
     |<---------- authentication success --------|
     |                                           |
     |<==== application data / security layer ===>|
```

The number of challenge rounds depends on the mechanism. Some mechanisms send an initial response; some start with a challenge from the server; some complete in fewer rounds.

The application protocol must specify how to represent the mechanism name, empty response, empty challenge, success result, and errors. Do not assume all protocols use the same wire format.

## 6. Core SASL APIs

| API | Purpose |
|---|---|
| `Sasl.createSaslClient` | Creates a client for a prioritized list of mechanisms |
| `Sasl.createSaslServer` | Creates a server for the selected mechanism |
| `SaslClient.evaluateChallenge` | Processes a challenge and generates a response |
| `SaslServer.evaluateResponse` | Processes a response and generates the next challenge if needed |
| `SaslClient.isComplete` / `SaslServer.isComplete` | Checks whether the authentication exchange has completed |
| `SaslClient.wrap` / `unwrap` | Protects application data on the client when a security layer is present |
| `SaslServer.wrap` / `unwrap` | Protects application data on the server when a security layer is present |
| `dispose` | Releases mechanism state and resources |

Wrap/unwrap may only be used after authentication completes and when the negotiated QOP requires a security layer.

## 7. Choosing an Appropriate Mechanism

SASL is a framework; the Java API does not guarantee every mechanism is available in every JDK or provider. You need to select a mechanism based on the protocol, threat model, identity infrastructure, and provider capabilities.

| Mechanism | Use Case | Points to Control |
|---|---|---|
| SCRAM-SHA-256 | Password challenge/response with salted verifier | Use a supporting provider; protect the verifier and choose an appropriate variant |
| SCRAM-SHA-256-PLUS | SCRAM with channel binding | Both sides must support the same channel binding type |
| GSSAPI | Kerberos integration and service identity | Service principal, ticket, realm, and GSS configuration |
| EXTERNAL | Uses an identity already authenticated at an outer layer, typically a TLS client certificate | Map certificate identity to account/authorization |
| OAUTHBEARER | Uses a bearer token in the OAuth ecosystem | Audience, expiry, scope, TLS, and token handling |
| PLAIN | Sends authcid/password in a simple mechanism format | Only use inside authenticated TLS |

The mechanisms above still require a corresponding provider. Do not assume the default JDK includes SCRAM, OAUTHBEARER, or all channel binding variants. Check providers on the actual runtime and verify that both client and server support the selected mechanism.

Do not put weak or obsolete password mechanisms into the allowlist solely for compatibility. If a peer only supports mechanisms that no longer meet policy, upgrade the peer or evaluate a strictly scoped exception separately.

## 8. Provider Discovery and Mechanism Listing

`Sasl.createSaslClient` searches registered factories that can create one of the requested client mechanisms. If no suitable provider exists, the method returns null.

You can list the mechanisms advertised by client factories:

```java
import java.util.Enumeration;
import java.util.HashMap;
import java.util.Map;
import javax.security.sasl.Sasl;
import javax.security.sasl.SaslClientFactory;

Map<String, Object> properties = new HashMap<String, Object>();

Enumeration<SaslClientFactory> factories =
        Sasl.getSaslClientFactories();

while (factories.hasMoreElements()) {
    SaslClientFactory factory = factories.nextElement();

    for (String mechanism : factory.getMechanismNames(properties)) {
        System.out.println(mechanism);
    }
}
```

The list of factories can vary by JDK, provider, classpath/module path, and runtime configuration. A mechanism appearing in the list does not prove it meets security policy. The application must still apply an allowlist and verify provider configuration.

## 9. Creating SaslClient

The client provides a prioritized list of mechanisms, desired authorization ID, service protocol name, server hostname, properties, and a CallbackHandler:

```java
import java.util.HashMap;
import java.util.Map;
import javax.security.auth.callback.CallbackHandler;
import javax.security.sasl.Sasl;
import javax.security.sasl.SaslClient;

String[] mechanisms = {
        "SCRAM-SHA-256-PLUS",
        "SCRAM-SHA-256"
};

Map<String, Object> properties = new HashMap<String, Object>();
properties.put(Sasl.QOP, "auth-conf,auth-int,auth");
properties.put(Sasl.POLICY_NOPLAINTEXT, "true");
properties.put(Sasl.SERVER_AUTH, "true");

CallbackHandler callbackHandler = createClientCallbackHandler();

SaslClient client = Sasl.createSaslClient(
        mechanisms,
        null,                   // Authzid mặc định theo mechanism.
        "imap",                 // Tên service/protocol.
        "mail.example.com",     // Hostname server.
        properties,
        callbackHandler);

if (client == null) {
    throw new IllegalStateException(
            "No installed SASL client provider supports the allowed mechanisms");
}
```

`createClientCallbackHandler` is an application-implemented method to securely retrieve credentials. If a PLUS mechanism requires channel binding, the provider must be configured according to its specific documentation; merely appending the PLUS suffix to the mechanism name does not automatically supply channel binding data.

If policy requires channel binding, do not silently fall back from SCRAM-PLUS to plain SCRAM when channel binding is unavailable.

## 10. Meaning of protocol and serverName

The two string parameters in the client/server creation methods have specific meanings:

- `protocol`: the name of the service/protocol using SASL, such as `ldap`, `imap`, `smtp`, or a system-defined service name.
- `serverName`: the server hostname according to the mechanism/provider convention, typically the canonical hostname of the service.

Do not pass a language name, full URL, or arbitrary address in place of these two parameters. With GSSAPI/Kerberos, the service name and hostname can affect the target principal; misconfiguration will cause authentication to fail or authenticate against the wrong service.

The client should use the canonical hostname determined from connection configuration and keep it consistent with the TLS endpoint identity.

## 11. Initial Response and hasInitialResponse

Some mechanisms require the client to send the first response without waiting for a server challenge. Check `SaslClient.hasInitialResponse`:

```java
if (client.hasInitialResponse()) {
    byte[] initialResponse = client.evaluateChallenge(new byte[0]);

    // Gửi initialResponse theo framing của protocol ứng dụng.
    sendInitialSaslResponse(initialResponse);
}
```

`evaluateChallenge` is still the API used to generate the response; an empty challenge is used to request the client's mechanism-specific initial response. The protocol may place the initial response along with the mechanism selection message or in the subsequent frame.

If the mechanism does not have an initial response, the client waits for the first challenge from the server before calling evaluateChallenge. Do not send an empty response merely because the application wants to initiate first.

## 12. Handling Challenges on the Client Side

Whenever the protocol receives a challenge from the server, pass the bytes to `evaluateChallenge` and send the response produced by the client:

```java
while (!client.isComplete()) {
    byte[] challenge = readSaslChallenge();

    byte[] response = client.evaluateChallenge(challenge);

    if (response != null) {
        sendSaslResponse(response);
    }
}
```

`readSaslChallenge` and `sendSaslResponse` are adapters defined by the application protocol; they must handle framing, encoding, and message size limits.

Do not convert challenge bytes to a UTF-8 String if the mechanism specifies binary data. Challenge/response values are byte arrays; only the protocol adapter decides how to package them onto the transport.

## 13. Creating SaslServer

The server creates a SASL server for the mechanism selected by the protocol and uses a CallbackHandler to retrieve credentials or make authorization decisions:

```java
import java.util.HashMap;
import java.util.Map;
import javax.security.auth.callback.CallbackHandler;
import javax.security.sasl.Sasl;
import javax.security.sasl.SaslServer;

Map<String, Object> properties = new HashMap<String, Object>();
properties.put(Sasl.QOP, "auth-conf,auth-int,auth");

CallbackHandler callbackHandler = createServerCallbackHandler();

SaslServer server = Sasl.createSaslServer(
        "SCRAM-SHA-256",
        "imap",
        "mail.example.com",
        properties,
        callbackHandler);

if (server == null) {
    throw new IllegalStateException(
            "No installed SASL server provider supports the selected mechanism");
}
```

The server should only create mechanisms permitted by policy and negotiated by the client/server protocol. Do not accept an arbitrary mechanism name from the client and create a server unrestrictedly.

For mechanisms requiring channel binding or external information, configure the corresponding provider and transport integration before processing responses.

## 14. Handling Responses on the Server Side

The server passes each response from the client to `evaluateResponse`. The method returns the next challenge or null if no challenge is needed:

```java
while (!server.isComplete()) {
    byte[] response = readSaslResponse();

    byte[] challenge = server.evaluateResponse(response);

    if (challenge != null) {
        sendSaslChallenge(challenge);
    }
}

String authorizationId = server.getAuthorizationID();
```

`getAuthorizationID` must only be called after the server reports authentication complete. If the mechanism fails, the provider may throw `SaslException`; the protocol adapter must send an authentication failure according to the wire protocol without disclosing internal details.

The server must ensure responses belong to the right SASL session and arrive in the right order. Do not mix responses from two connections or reuse server state for another request.

## 15. CallbackHandler Supplies Credentials

Providers should not read configuration files directly or prompt users directly. They request information through `CallbackHandler`. Common callbacks:

| Callback | Purpose |
|---|---|
| `NameCallback` | Obtains the authentication identity or username |
| `PasswordCallback` | Obtains the password as a char array |
| `RealmCallback` | Obtains the default realm |
| `RealmChoiceCallback` | Selects one realm from a list |
| `AuthorizeCallback` | Decides whether authcid is permitted to use authzid |

Not every mechanism requires all callbacks. A specific provider may require custom callbacks; the application must check the provider documentation and reject unsupported callbacks with `UnsupportedCallbackException`.

## 16. CallbackHandler Example for Passwords

The following example illustrates handling NameCallback and PasswordCallback. `CredentialStore` is an application abstraction, not a JDK API:

```java
import java.io.IOException;
import java.util.Arrays;
import javax.security.auth.callback.Callback;
import javax.security.auth.callback.CallbackHandler;
import javax.security.auth.callback.NameCallback;
import javax.security.auth.callback.PasswordCallback;
import javax.security.auth.callback.UnsupportedCallbackException;

public final class PasswordCallbacks implements CallbackHandler {
    private final CredentialStore credentialStore;

    public PasswordCallbacks(CredentialStore credentialStore) {
        this.credentialStore = credentialStore;
    }

    public void handle(Callback[] callbacks)
            throws IOException, UnsupportedCallbackException {
        for (Callback callback : callbacks) {
            if (callback instanceof NameCallback) {
                NameCallback name = (NameCallback) callback;
                name.setName(resolveIdentity(name));
            } else if (callback instanceof PasswordCallback) {
                PasswordCallback password =
                        (PasswordCallback) callback;

                char[] secret = credentialStore.loadPassword(
                        resolveIdentityFromContext());

                if (secret == null) {
                    throw new IOException("Credential is unavailable");
                }

                try {
                    password.setPassword(secret);
                } finally {
                    Arrays.fill(secret, '\0');
                }
            } else {
                throw new UnsupportedCallbackException(callback);
            }
        }
    }
}
```

`resolveIdentity`, `resolveIdentityFromContext`, and `CredentialStore` belong to the application. The example must be adapted to the actual callbacks emitted by the mechanism provider.

PasswordCallback stores the password as a char array and provides a `clearPassword` method. Do not convert passwords to String unnecessarily, do not log credentials, and clear temporary copies after passing them to the callback.

Not all SCRAM providers require plaintext passwords; the server may need a salted verifier or specialized credential data. Use the credential model required by the provider instead of inferring it from a password callback example.

## 17. AuthorizeCallback and Privilege Decisions

Authentication and authorization must be handled separately. The server may receive `AuthorizeCallback` to check whether authcid is permitted to act under the requested authzid:

```java
import javax.security.sasl.AuthorizeCallback;

AuthorizeCallback authorize = (AuthorizeCallback) callback;

String authenticationId = authorize.getAuthenticationID();
String requestedAuthorizationId = authorize.getAuthorizationID();

boolean allowed = authorizationPolicy.isAllowed(
        authenticationId,
        requestedAuthorizationId);

authorize.setAuthorized(allowed);

if (allowed) {
    authorize.setAuthorizedID(
            authorizationPolicy.canonicalIdentity(
                    authenticationId,
                    requestedAuthorizationId));
}
```

`authorizationPolicy` is the application's policy. When permitted, set the canonicalized authorization ID so that `SaslServer.getAuthorizationID` returns the identity the server actually accepts.

Do not allow by default if authzid is an empty string, differs from authcid, or does not exist. Default rules depend on the mechanism and protocol; the server must enforce an explicit policy.

## 18. QOP: Authentication, Integrity, and Confidentiality

Quality of Protection (QOP) specifies the level of data protection after authentication:

| QOP | Meaning | Protection |
|---|---|---|
| `auth` | Authentication | Authentication; no SASL security layer for data |
| `auth-int` | Authentication + integrity | Detects data tampering |
| `auth-conf` | Authentication + confidentiality | Encrypts data and protects integrity |

The client/server can configure the `Sasl.QOP` property with a list of permitted values, in the provider's preference order. The actual value must be verified after the handshake.

If the application requires confidentiality, do not accept `auth` or `auth-int` just because the peer does not support `auth-conf`. Reject the connection or apply another clearly defined policy.

TLS can provide confidentiality/integrity at the transport layer. Whether an additional SASL security layer is needed depends on the architecture, protocol, and threat model.

## 19. Checking the Negotiated QOP

After authentication completes, retrieve the negotiated `Sasl.QOP` property:

```java
if (!client.isComplete()) {
    throw new IllegalStateException("SASL exchange is incomplete");
}

String qop = (String) client.getNegotiatedProperty(Sasl.QOP);

if (!"auth-conf".equals(qop)) {
    throw new SecurityException(
            "This connection requires SASL confidentiality");
}
```

The example requires a policy that only accepts `auth-conf`. If the application accepts multiple QOPs, check the value against an allowlist rather than merely checking that it is non-null.

Do not read negotiated properties before authentication completes. The provider may throw IllegalStateException or not yet hold a valid value.

## 20. Using wrap/unwrap When a Security Layer Is Present

When QOP is `auth-int` or `auth-conf`, application data must pass through the SASL security layer:

```java
byte[] plain = encodeApplicationMessage(message);

byte[] protectedBytes = client.wrap(
        plain, 0, plain.length);

// Gửi protectedBytes qua transport theo framing của protocol.
```

On the server side:

```java
byte[] protectedBytes = readProtectedMessage();

byte[] plain = server.unwrap(
        protectedBytes, 0, protectedBytes.length);

ApplicationMessage message = decodeApplicationMessage(plain);
```

The reverse direction uses `SaslServer.wrap` on the server and `SaslClient.unwrap` on the client. When QOP is `auth`, there is no security layer to use for application data; the protocol sends data over the normal transport.

Do not call wrap/unwrap before isComplete returns true. Nor should you skip wrap/unwrap when `auth-int` or `auth-conf` has been negotiated, because data then must be protected by the layer established by the mechanism.

## 21. Security Layer Message Size and Buffers

The SASL security layer has data size limits. Some mechanisms advertise negotiated properties such as `Sasl.MAX_BUFFER` and `Sasl.RAW_SEND_SIZE`.

- MAX_BUFFER describes the receive buffer limit according to the mechanism/provider.
- RAW_SEND_SIZE describes the maximum data size that can be sent before chunking is required by the security layer.

Do not assume a large application message can be transmitted in a single wrap call. If the data exceeds the limit, split it into chunks according to the properties and protocol framing; on the receiving side, reassemble the message properly.

Size limits are also part of defense against resource exhaustion. Set a maximum frame size at the protocol layer and do not allocate arbitrary arrays based on a length sent by the peer.

## 22. Commonly Used Properties

`Sasl` defines several standard properties for the client/server to request or negotiate characteristics:

| Property | Purpose |
|---|---|
| `Sasl.QOP` | List of accepted QOP values |
| `Sasl.STRENGTH` | Strength level supported by the provider/mechanism |
| `Sasl.SERVER_AUTH` | Requests server authentication on the client side when supported by the mechanism |
| `Sasl.MAX_BUFFER` | Receive buffer limit |
| `Sasl.RAW_SEND_SIZE` | Limit on raw data that can be sent |
| `Sasl.POLICY_NOPLAINTEXT` | Excludes mechanisms sending plaintext passwords per policy |
| `Sasl.POLICY_NOACTIVE` | Excludes mechanisms vulnerable to active attacks per provider classification |
| `Sasl.POLICY_NODICTIONARY` | Excludes mechanisms vulnerable to dictionary attacks per provider classification |
| `Sasl.POLICY_NOANONYMOUS` | Excludes anonymous mechanisms |
| `Sasl.POLICY_FORWARD_SECRECY` | Requests forward secrecy properties per mechanism capability |
| `Sasl.POLICY_PASS_CREDENTIALS` | Policy related to passing credentials |

These properties are criteria for the provider/mechanism; they do not replace selecting a mechanism allowlist and evaluating cryptographic standards. A provider might not support a property, or a mechanism might not satisfy the policy as the application expects.

For example, configuring `POLICY_NOPLAINTEXT=true` does not turn a weak mechanism into a secure one and does not automatically enable TLS. Always verify the negotiated mechanism/QOP and actual provider configuration.

## 23. TLS Channel Binding and PLUS Mechanisms

Channel binding ties SASL authentication to an underlying secure channel, typically TLS. The goal is to mitigate scenarios where a TLS connection is relayed or substituted while SASL authenticates over a different channel.

SCRAM-PLUS is an example of a mechanism with channel binding. Both endpoints must agree on the channel binding type and compute the binding data from the exact same TLS connection.

Do not assume `SSLContext` or `SSLEngine` automatically passes channel binding data into every SASL provider. The standard SASL API does not guarantee all mechanisms/providers share the same way of configuring channel binding; check provider and protocol adapter documentation.

If policy requires channel binding, reject the connection when the provider does not support it or cannot verify the binding. Do not automatically fall back to a non-binding mechanism without a policy decision.

## 24. Integrating SASL Inside TLS

A common architecture is to complete TLS first, then perform SASL inside the protected connection:

```text
Client                                  Server
  |                                       |
  |========== TLS handshake =============>|
  |<========= TLS established ============|
  |                                       |
  |------ SASL mechanism negotiation ---->|
  |<------------- challenge --------------|
  |-------------- response -------------->|
  |<----------- authentication success ----|
  |                                       |
  |========== application protocol =======|
```

TLS protects challenges/responses and credentials in transport. SASL authenticates the user/service according to the application's mechanism. If PLAIN is used, TLS is a mandatory prerequisite so passwords are not sent over an unencrypted transport.

With SCRAM or mechanisms having a security layer, decide whether to use QOP `auth-int`/`auth-conf` inside TLS or rely solely on TLS. Do not configure two protection layers without understanding the impact on compatibility, performance, and framing.

## 25. Mechanism Negotiation and Downgrade Prevention

The client can offer multiple mechanisms in priority order, but the server/protocol must choose a mechanism present in both sides' allowlists.

Principles:

- Only advertise mechanisms allowed by policy.
- Verify that the selected mechanism is in the list sent by the client.
- Do not automatically fall back to a weaker mechanism when a strong mechanism fails.
- Do not allow the peer to alter the mechanism list or downgrade over an unprotected channel.
- Record the final mechanism and QOP for auditing without logging credentials/tokens.

An authentication failure caused by an unsupported mechanism is not a reason to enable legacy mechanisms. Fix the provider or align capabilities between client/server.

## 26. Protocol Framing Remains the Application's Responsibility

SASL exchanges byte arrays but does not define a single wire framing for all protocols. The protocol adapter must define:

- How to send the mechanism name.
- How to encode challenge/response bytes.
- How to represent an empty or null response.
- Frame length limits.
- Success/failure messages.
- When to transition from the authentication phase to application data.
- How to close or reset the SASL session.

For example, SMTP AUTH has its own syntax for encoding challenges/responses; LDAP SASL bind uses a separate protocol operation. Do not take one protocol's framing and apply it to another protocol.

For custom protocols, use length-prefixing or specified framing, enforce size limits, and handle partial reads/writes. Do not use `readLine()` for binary SASL data.

## 27. Errors and SASL Lifecycle

Common errors:

| Error Type | Cause |
|---|---|
| Unable to create client/server | Provider does not support the mechanism |
| `SaslException` during evaluate | Incorrect challenge/response, invalid credentials, or mechanism failure |
| `IOException` from callback | Credential store or external system encountered an error |
| `UnsupportedCallbackException` | CallbackHandler does not support a callback required by the provider |
| Incomplete authentication | Missing challenge/response or protocol ended prematurely |
| Wrap/unwrap failure | Invalid security layer or tampered data |

After ending a session or encountering an error, call `dispose` to release mechanism state:

```java
try {
    // Trao đổi challenge/response và application data.
} finally {
    if (client != null) {
        client.dispose();
    }
}
```

The server side does the same with `SaslServer.dispose`. Do not reuse a SaslClient/SaslServer for a new connection; create a separate instance for each authentication exchange.

## 28. Concurrency and Session Management

A SaslClient or SaslServer represents the state of a single SASL exchange. Do not share an instance across multiple connections or concurrent handshakes.

Manageable pattern:

- One client/server instance per SASL exchange.
- One CallbackHandler or credential context scoped to the exchange.
- One protocol state machine managing challenge/response ordering.
- Dispose upon success, failure, timeout, or connection close.
- Limit the number of concurrent exchanges and the time allowed to complete authentication.

Do not cache passwords, tokens, or challenges longer than necessary. If a callback handler calls a database/identity provider, set timeouts and limit concurrency so SASL handshakes do not exhaust the thread pool.

## 29. Credential and Mechanism Security

SASL is only secure when the mechanism, credential handling, and protocol integration are configured properly:

- Use current mechanisms such as SCRAM-SHA-256, GSSAPI, EXTERNAL, or OAUTHBEARER when supported by infrastructure.
- Only use PLAIN inside authenticated TLS.
- Do not log passwords, bearer tokens, SCRAM proofs, challenges, or sensitive responses.
- Use TLS hostname verification and standard truststores when protecting transport.
- Protect the credential store; do not store plaintext passwords if the mechanism supports an appropriate verifier.
- Apply rate limiting, lockout policies, and timeouts for authentication attempts.
- Limit frame/challenge sizes to prevent resource exhaustion.
- Do not write custom cryptographic mechanisms or alter challenge/response bytes.
- Check the authorization identity separately after authentication.

For bearer tokens, validate audience, issuer, expiry, and scope; do not treat a valid token as automatic authorization to access every resource.

## 30. Example of Checking Results and Authorization Identity on the Server

After the server completes authentication, retrieve the identity and check application privileges:

```java
if (!server.isComplete()) {
    throw new IllegalStateException("SASL is not complete");
}

String authenticatedAuthorizationId =
        server.getAuthorizationID();

if (!accessPolicy.mayOpenSession(authenticatedAuthorizationId)) {
    throw new SecurityException("Access denied");
}

// Chỉ tạo application session sau khi cả SASL và authorization thành công.
createApplicationSession(authenticatedAuthorizationId);
```

`accessPolicy` and `createApplicationSession` belong to the application. Do not create a session before checking authorization; authentication success does not mean the user is authorized to use a specific service or resource.

## 31. Common Pitfalls

| Pitfall | Consequence | Resolution |
|---|---|---|
| Assuming SASL sends challenges over sockets itself | Both sides cannot exchange messages | Integrate with protocol framing |
| Choosing a mechanism without checking providers | Runtime cannot create client/server | Perform discovery and provider testing |
| Letting the client choose mechanisms unrestrictedly | Downgrade or selection of weak mechanisms | Maintain a server-side allowlist |
| Using PLAIN over unencrypted transport | Password exposure | Only use inside authenticated TLS |
| Sharing SaslClient across connections | Mixed authentication states | Dedicated instance per exchange |
| Calling wrap before complete | State error | Complete handshake first |
| Skipping wrap when QOP is auth-int/auth-conf | Data lacks integrity/confidentiality | Use security layer for all messages |
| Confusing authcid with authzid | Granting privileges to the wrong identity | Check AuthorizeCallback and policy |
| Allowing any authzid | Privilege escalation | Explicit authorization mapping |
| Not limiting challenge/frame sizes | Memory exhaustion | Enforce size limits and timeouts |
| Logging challenges/responses/tokens | Credential leakage | Log non-sensitive metadata |
| Assuming SCRAM is built into every JDK | Cannot create mechanism | Install appropriate provider and verify |
| Falling back to weak mechanisms on error | Downgrade | Fail closed and fix capabilities |
| Not disposing client/server | Retains state/resources longer than necessary | Dispose in finally |
| Assuming TLS automatically creates SASL channel binding | PLUS mechanism is not bound to the right channel | Configure provider/protocol adapter explicitly |

## 32. Practice Exercises

**Scenario:** An internal mail service uses TLS to protect transport and SASL to authenticate users. The system has multiple providers and must control allowed mechanisms.

### Exercise A — Providers and Mechanisms

1. List the SaslClientFactory instances and mechanism names advertised by the runtime.
2. Identify the provider supporting SCRAM-SHA-256 or GSSAPI.
3. Create a client with a mechanism allowlist.
4. Handle the case where createSaslClient returns null.
5. Document deployed providers/mechanisms in each environment.

### Exercise B — Challenge/Response

1. Create SaslClient and SaslServer with the same mechanism.
2. Handle initial response if hasInitialResponse returns true.
3. Transfer challenge/response byte arrays through the protocol adapter.
4. Loop until both sides are complete.
5. Test authentication failure and timeout.

### Exercise C — Callbacks and Authorization

1. Write a CallbackHandler for NameCallback/PasswordCallback.
2. Load credentials from a secret store.
3. Do not convert passwords to String or log them.
4. Handle AuthorizeCallback.
5. Reject any authzid not permitted by policy.

### Exercise D — QOP and Security Layer

1. Request QOP according to policy.
2. Read the negotiated QOP after completion.
3. If auth-int/auth-conf, use wrap/unwrap.
4. Test messages larger than the raw send size.
5. Ensure plaintext is never sent when confidentiality is mandatory.

### Exercise E — TLS and Operations

1. Establish TLS before SASL.
2. Verify the server hostname and trust chain.
3. Test SCRAM-PLUS/channel binding if supported by the provider.
4. Test a provider missing the mechanism and verify fail-closed behavior.
5. Add timeouts, rate limits, audit metadata, and dispose.

**Completion criteria:** select the right provider/mechanism, exchange challenge/response per protocol framing, manage credentials via callbacks, distinguish authcid/authzid, check QOP, use the security layer appropriately, and integrate SASL with TLS securely.

## 33. Key Takeaways

- SASL is a protocol-independent authentication framework; the application must still transport challenges/responses.
- `Sasl.createSaslClient` and `createSaslServer` locate a provider supporting the selected mechanism.
- The SASL API does not guarantee every mechanism is available; verify providers and allowlists on the actual runtime.
- `SaslClient` processes challenges via `evaluateChallenge`; `SaslServer` processes responses via `evaluateResponse`.
- `hasInitialResponse` determines whether the client has an initial response before any challenge.
- Authentication identity and authorization identity are two separate concepts.
- CallbackHandler provides credentials and authorization decisions; handle unsupported callbacks with an explicit error.
- QOP auth, auth-int, and auth-conf represent authentication, integrity, and confidentiality respectively.
- After completion, verify QOP; use wrap/unwrap when a security layer is negotiated.
- PLAIN must only be used inside authenticated TLS; do not send passwords over unencrypted transport.
- SCRAM, GSSAPI, EXTERNAL, and OAUTHBEARER are options depending on provider/infrastructure; do not assume they are built into the default JDK.
- Channel binding requires compatible mechanism/provider and transport integration; it does not happen automatically just because TLS is used.
- The protocol adapter is responsible for framing, timeouts, size limits, and success/failure signaling.
- Create separate client/server instances for each exchange and call dispose upon completion.
- Check authorization after authentication; a successful mechanism exchange does not automatically grant business permissions.
- `javax.security.sasl` has been a standard API since Java 5 and remains applicable in modern Java.

### Standard References

- [Java SE API — Sasl](https://docs.oracle.com/en/java/javase/25/docs/api/java.security.sasl/javax/security/sasl/Sasl.html)
- [Java SE API — SaslClient](https://docs.oracle.com/en/java/javase/25/docs/api/java.security.sasl/javax/security/sasl/SaslClient.html)
- [Java SE API — SaslServer](https://docs.oracle.com/en/java/javase/25/docs/api/java.security.sasl/javax/security/sasl/SaslServer.html)
- [Java SE API — CallbackHandler](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/security/auth/callback/CallbackHandler.html)
- [Java SE API — AuthorizeCallback](https://docs.oracle.com/en/java/javase/25/docs/api/java.security.sasl/javax/security/sasl/AuthorizeCallback.html)
- [RFC 4422 — Simple Authentication and Security Layer (SASL)](https://www.rfc-editor.org/rfc/rfc4422.html)
- [RFC 5802 — Salted Challenge Response Authentication Mechanism (SCRAM)](https://www.rfc-editor.org/rfc/rfc5802.html)
- [RFC 7677 — SCRAM-SHA-256 and SCRAM-SHA-256-PLUS](https://www.rfc-editor.org/rfc/rfc7677.html)
- [RFC 7628 — A Set of SASL Mechanisms for OAuth](https://www.rfc-editor.org/rfc/rfc7628.html)
