# Combining Transport Security with Credential Protection

## 1. TLS and SASL Protect Two Different Layers

In networked Java applications, identity authentication and protection of transmitted data are related requirements, yet not identical. TLS protects the transmission channel through encryption and integrity checks, and can authenticate the server or both sides via certificates. SASL provides a framework for negotiating authentication mechanisms and, depending on the mechanism, can create an additional message protection layer.

Java introduced the SASL API in Java 5 in the `javax.security.sasl` package. This API is still present in modern Java. However, the standard API only provides the integration framework; concrete SASL mechanisms depend on providers, libraries, and the application protocol.

In new deployments, coordinate the layers according to their goals:

- Use modern TLS to protect transport, verify certificates, and verify hostnames according to role.
- Use SASL to authenticate user/service identities and negotiate access rights.
- Use the SASL security layer only when the protocol or architecture requires integrity/confidentiality at the SASL layer.
- Manage passwords, tokens, keytabs, and certificates through controlled secret sources.
- Choose current mechanisms supported by both client and server; do not assume mechanisms are available merely because the JDK has the SASL API.

Java 5 is the milestone when the API appeared, not a recommendation to run an old Java 5 runtime in production. Core examples use Java 5 syntax; modern TLS configuration and additional mechanisms are explicitly noted as JDK/provider-dependent.

## 2. Distinguishing TLS and SASL Roles

| Capability | TLS | SASL |
| --- | --- | --- |
| Encrypts data in transit | Yes, via record protocol | Only when the mechanism negotiates a QOP with confidentiality |
| Integrity protection | Yes, via TLS records | Possible with QOP auth-int/auth-conf |
| Server authentication | Via certificate path and hostname verification | Depends on mechanism and server authentication property |
| User/service authentication | Possible via client certificate | Primary goal of SASL |
| Authorization ID | Does not directly define the SASL authorization ID model | Can distinguish authentication identity and authorization identity |
| Protection beyond a TLS-terminating proxy | Does not automatically extend past a TLS terminator proxy | SASL security layer can continue protecting between two SASL endpoints if supported by architecture and mechanism |

TLS answers the question: is data traversing an encrypted channel and is the TLS peer verified per policy? SASL answers the question: by which mechanism is the peer or user proving its identity, and under which authorization identity is that identity allowed to operate?

Do not use success at one layer to infer the other layer has completed. A successful TLS handshake does not automatically authenticate an application account. Successful SASL authentication does not automatically encrypt every application byte.

## 3. Recommended Architecture: Establish TLS First, Run SASL Inside TLS

For application protocols supporting TLS, the common sequence is:

1. Open the TCP connection.
2. Complete the TLS handshake and verify the certificate/hostname.
3. Only after TLS is ready, begin the SASL exchange.
4. Authenticate the mechanism, check server authentication, and verify authorization.
5. Negotiate QOP; determine whether a SASL security layer exists.
6. Exchange application data through the agreed layers.

~~~mermaid
flowchart TD
    A[TCP connection] --> B[TLS handshake]
    B --> C{Certificate and hostname valid?}
    C -->|No| X[Abort connection]
    C -->|Yes| D[SASL mechanism exchange]
    D --> E{SASL authentication complete?}
    E -->|No| X
    E -->|Yes| F[Check authorization identity]
    F --> G{Negotiated QOP}
    G -->|auth| H[Application data over TLS]
    G -->|auth-int or auth-conf| I[SASL security layer]
    I --> J[TLS transport]
    H --> J
    J --> K[Peer]
~~~

The diagram depicts a connection in which both SASL messages and application data traverse TLS. If the protocol uses STARTTLS, the TLS upgrade must complete before sending SASL authentication data. Never send passwords, tokens, or a SASL initial response before TLS is verified.

## 4. What Does TLS Protect?

Modern TLS provides:

- Confidentiality: third parties on the wire cannot read contents.
- Integrity: modifications during transmission are detected.
- Server authentication: the client validates the server certificate and hostname.
- Optional mutual authentication: the server requests a client certificate when needed by the deployment model.

TLS does not itself decide which tenant, topic, mailbox, or API a user is allowed to access. After authenticating at TLS or SASL, the application still needs authorization by principal, role, scope, and resource.

For new deployments, use a supported JDK, enable TLS 1.2/1.3 per compatibility policy, use managed trust stores, and keep weak algorithms in the runtime's disabled list. TLS 1.3 requires a modern runtime; do not assume it exists in Java 5 merely because this module studies an API introduced in that version.

Example configuring an HTTPS client on JDK 7 or later, setting endpoint identification before starting the handshake:

~~~java
SSLSocket socket = (SSLSocket)
        SSLSocketFactory.getDefault().createSocket(host, port);

socket.setUseClientMode(true);

SSLParameters parameters = socket.getSSLParameters();
parameters.setEndpointIdentificationAlgorithm("HTTPS");
socket.setSSLParameters(parameters);

socket.startHandshake();
~~~

This code uses JDK 7+ endpoint identification APIs and illustrates the HTTPS protocol. For other protocols, use hostname verification rules appropriate to that protocol. Do not disable hostname verification to work around certificate errors; if the application uses STARTTLS, perform equivalent configuration on the socket after upgrading and before sending SASL credentials.

## 5. SASL Authentication Does Not Encrypt Application Data by Default

SASL is a framework for negotiating authentication mechanisms. Some mechanisms only authenticate; some can additionally provide integrity or confidentiality via the SASL security layer.

After authentication completes, read the negotiated QOP via `getNegotiatedProperty(Sasl.QOP)`. Do not guess QOP from the mechanism name or desired configuration.

If QOP is `auth`, SASL has authenticated but creates no wrap/unwrap protection layer for messages. In that case, TLS must handle encryption and integrity for data in transit.

If QOP is `auth-int`, the SASL security layer provides integrity. If QOP is `auth-conf`, the SASL layer provides integrity and confidentiality. These levels are only available when supported by the mechanism/provider and successfully negotiated by both sides.

## 6. Three SASL QOP Levels

The `Sasl.QOP` property describes the quality of protection accepted by client/server:

| Value | Meaning | Coordination |
| --- | --- | --- |
| `auth` | Authentication only; no SASL message security layer | Usually appropriate when TLS already protects the entire channel |
| `auth-int` | Authentication and message integrity | Used when an integrity layer at SASL endpoints is needed |
| `auth-conf` | Authentication, integrity, and confidentiality | Used when supported by the mechanism and message protection at the SASL layer is needed |

When a SASL security layer is needed, both sides must configure compatible QOPs. For example, client and server may accept the list `auth-conf,auth-int,auth` in the application's policy order. The actual outcome is still determined by the mechanism/provider and negotiation.

Do not blindly require `auth-conf` if the mechanism does not support it. Inspect negotiated QOP after authentication completes and reject the connection if the outcome falls below security requirements.

## 7. Selecting Appropriate SASL Mechanisms

The mechanism name sent in the protocol must be supported on both sides. For modern systems, the following groups can be considered depending on infrastructure:

| Mechanism | Use Case | Security Notes |
| --- | --- | --- |
| `SCRAM-SHA-256` | Challenge-response password authentication | Does not send raw passwords directly; use TLS for confidentiality |
| `SCRAM-SHA-256-PLUS` | SCRAM with channel binding | Select only when client, server, and provider properly support channel binding |
| `GSSAPI` | Kerberos/SSO integration in enterprise environments | Strictly manage principals, tickets, keytabs, and service names |
| `OAUTHBEARER` | Authentication using OAuth 2.0 bearer tokens in supporting protocols | Mandatory to protect tokens with TLS; validate audience, scope, expiry |
| `EXTERNAL` | Uses identity authenticated by an outer layer, typically a TLS client certificate | Use only when TLS peer authentication and identity mapping are configured properly |

These are contextual options, not a list every provider implements out of the box. SCRAM, OAUTHBEARER, or channel-binding variants may require additional SASL providers. GSSAPI requires appropriate Kerberos configuration. EXTERNAL is meaningful only when the outer authentication layer truly supplies a trusted identity.

Do not select a mechanism just because it appears in a provider list. Avoid mechanisms based on obsolete digests or weak challenge-response such as CRAM-MD5 and DIGEST-MD5; do not use them as new choices. Nor should you treat an authentication-only mechanism as transport encryption.

## 8. The Java SASL API Is a Framework, Not a Complete Mechanism Suite

Key classes in Java:

- `Sasl`: creates SASL client/server instances and defines standard property names.
- `SaslClient`: exchange initiator; processes challenges and generates responses.
- `SaslServer`: verifies responses and generates challenges.
- `SaslClientFactory` and `SaslServerFactory`: provider creating instances by mechanism.
- `CallbackHandler`: supplies authentication data or handles authorization callbacks.
- `SaslException`: error during SASL creation or operation.

`Sasl.createSaslClient()` does not itself guarantee the JDK includes the mechanism requested by the application. Providers are discovered through the Java Security Provider mechanism. Inspect factory/mechanism names in the deployment runtime and keep provider configuration identical between test and production environments.

## 9. Checking Mechanisms Supported by Providers

Installed factories in the runtime can be iterated:

~~~java
import java.util.Enumeration;
import java.util.HashMap;
import java.util.Map;
import javax.security.sasl.SaslClientFactory;
import javax.security.sasl.SaslServerFactory;

Map<String, String> properties =
        new HashMap<String, String>();

Enumeration<SaslClientFactory> clients =
        Sasl.getSaslClientFactories();

while (clients.hasMoreElements()) {
    SaslClientFactory factory = clients.nextElement();
    String[] names = factory.getMechanismNames(properties);

    for (int i = 0; i < names.length; i++) {
        System.out.println("Client mechanism: " + names[i]);
    }
}

Enumeration<SaslServerFactory> servers =
        Sasl.getSaslServerFactories();

while (servers.hasMoreElements()) {
    SaslServerFactory factory = servers.nextElement();
    String[] names = factory.getMechanismNames(properties);

    for (int i = 0; i < names.length; i++) {
        System.out.println("Server mechanism: " + names[i]);
    }
}
~~~

The factory list can vary by provider, JDK, security configuration, and classpath. Confirm that the mechanism has both a client factory and a server factory if the application operates in both roles.

Do not automatically choose the first returned mechanism. Use an evaluated mechanism allowlist and verify the current runtime satisfies that allowlist. If no sufficiently strong mechanism exists, fail startup or reject connections rather than downgrading to a weaker mechanism.

## 10. Creating SaslClient with Allowed Mechanisms

Example creating a client using SCRAM-SHA-256 when supported by a provider:

~~~java
import java.util.HashMap;
import java.util.Map;
import javax.security.sasl.Sasl;
import javax.security.sasl.SaslClient;
import javax.security.sasl.SaslException;

String[] allowedMechanisms =
        new String[] { "SCRAM-SHA-256" };

Map<String, String> properties =
        new HashMap<String, String>();

// TLS đã bảo vệ đường truyền; mechanism này chỉ cần SASL authentication.
properties.put(Sasl.QOP, "auth");

// Yêu cầu mechanism xác thực server nếu mechanism hỗ trợ thuộc tính này.
properties.put(Sasl.SERVER_AUTH, "true");

SaslClient client = Sasl.createSaslClient(
        allowedMechanisms,
        null,
        "example-service",
        serverHost,
        properties,
        callbackHandler);

if (client == null) {
    throw new SaslException(
            "No configured SASL client mechanism is available");
}
~~~

The `authorizationId` passed in is the identity the client wishes to be authorized as after authentication; `null` typically means using the authentication identity as the authorization identity per the mechanism. `protocol` is the service name of the protocol, and `serverName` is the hostname used by the mechanism in the authentication context.

`Sasl.SERVER_AUTH` requests server authentication in mechanisms supporting this property. It does not replace TLS certificate and hostname checks.

## 11. Challenge-Response Loop of SaslClient

A SASL exchange consists of challenge/response tokens. How tokens are framed on the network is defined by the application protocol; the Java SASL API does not create TCP framing for the application.

General flow:

1. Create `SaslClient` with the mechanism allowlist and callback handler.
2. Check `hasInitialResponse()`.
3. If an initial response exists, call `evaluateChallenge()` with an empty challenge per protocol/mechanism rules and send the response.
4. Receive the next challenge from the protocol.
5. Call `evaluateChallenge(challenge)` and send the response.
6. Loop until `isComplete()` returns true.
7. Check server authentication and negotiated properties before permitting application operations.

~~~java
if (client.hasInitialResponse()) {
    byte[] initialResponse =
            client.evaluateChallenge(new byte[0]);

    if (initialResponse != null) {
        protocol.sendSaslResponse(initialResponse);
    }
}

while (!client.isComplete()) {
    byte[] challenge = protocol.receiveSaslChallenge();
    byte[] response = client.evaluateChallenge(challenge);

    if (response != null) {
        protocol.sendSaslResponse(response);
    }
}
~~~

`protocol.receiveSaslChallenge()` and `protocol.sendSaslResponse()` belong to the application protocol's own framing, not JDK methods. Some protocols send the first challenge from the server; other protocols support an initial response. Follow the wire protocol specification instead of mechanically applying a sample loop.

## 12. Creating SaslServer and Verifying Responses

The server creates `SaslServer` for an allowlisted mechanism:

~~~java
SaslServer server = Sasl.createSaslServer(
        "SCRAM-SHA-256",
        "example-service",
        serverHost,
        properties,
        callbackHandler);

if (server == null) {
    throw new SaslException(
            "No configured SASL server mechanism is available");
}
~~~

The server receives the response token from the protocol and calls `evaluateResponse()`:

~~~java
byte[] challenge = server.evaluateResponse(clientResponse);

if (challenge != null) {
    protocol.sendSaslChallenge(challenge);
}

if (server.isComplete()) {
    String authorizationId = server.getAuthorizationID();
    authorizationService.checkAccess(authorizationId);
}
~~~

This snippet illustrates one exchange step; a real protocol must loop challenges/responses until the server completes and sends the final success status per the wire protocol. Do not announce authentication success to the client before both the mechanism and protocol exchange complete.

The server must verify the authorization identity and enforce privilege policy. Authentication proves identity; authorization decides what that identity is allowed to do.

## 13. CallbackHandler Manages Credentials

SASL providers should not pull passwords or tokens from hardcoded strings in source code. Providers request information via `CallbackHandler`. Depending on the mechanism, callbacks may include:

- `NameCallback`: authentication identity or username.
- `PasswordCallback`: password required by the mechanism.
- `RealmCallback` and `RealmChoiceCallback`: realm in supporting mechanisms.
- `AuthorizeCallback`: authorization identity decision on the server.
- Provider-specific callbacks for tokens, tickets, or specialized credentials.

The handler must handle only known callbacks and throw `UnsupportedCallbackException` for unsupported callbacks. Do not return fake or default data for unrecognized callbacks.

Example client-side handler structure:

~~~java
public void handle(Callback[] callbacks)
        throws IOException, UnsupportedCallbackException {

    for (int i = 0; i < callbacks.length; i++) {
        Callback callback = callbacks[i];

        if (callback instanceof NameCallback) {
            NameCallback name = (NameCallback) callback;
            name.setName(authenticationId);
        } else if (callback instanceof PasswordCallback) {
            PasswordCallback password =
                    (PasswordCallback) callback;

            char[] secret =
                    credentialStore.loadPassword(authenticationId);

            if (secret == null) {
                throw new IOException("Credential is unavailable");
            }

            password.setPassword(secret);
            java.util.Arrays.fill(secret, '\0');
        } else {
            throw new UnsupportedCallbackException(callback);
        }
    }
}
~~~

`credentialStore` is an application abstraction for retrieving secrets from a secret manager or protected credential store. The example only illustrates how data is passed; add callbacks per the deployed mechanism/provider. Never log callbacks, passwords, tokens, or response tokens.

## 14. Distinguishing Authentication Identity and Authorization Identity

SASL can distinguish:

- Authentication identity: the identity that proved its credentials, often called authcid.
- Authorization identity: the identity on whose behalf the client wishes to act, often called authzid.

For example, a service logs in with a service account yet needs access to a delegated mailbox or resource. The server must not automatically accept every authorization ID requested by the client.

The server uses `AuthorizeCallback` or equivalent authorization logic to verify delegation. Only set authorized true when permitted by policy. When there is no valid impersonation/delegation mechanism, keep the authorization ID equal to the authentication identity.

Do not treat the client-sent authorization ID as a trusted role or tenant. Map it to an internal principal and check resource access at the application layer.

## 15. Negotiating and Checking QOP After Authentication

After the client completes:

~~~java
if (!client.isComplete()) {
    throw new SaslException("SASL exchange is incomplete");
}

String qop = (String) client.getNegotiatedProperty(Sasl.QOP);

if (qop == null) {
    throw new SaslException("SASL QOP was not negotiated");
}

if (!"auth".equals(qop)
        && !"auth-int".equals(qop)
        && !"auth-conf".equals(qop)) {
    throw new SaslException("Unsupported negotiated QOP");
}
~~~

The server must also check `server.getNegotiatedProperty(Sasl.QOP)`. Do not check only the client; both sides must enforce the same minimum policy.

If the architecture relies on TLS as the transport protection layer, QOP `auth` may suffice for an authentication-only SASL mechanism. If a SASL security layer is required, accept `auth-int` or `auth-conf` per policy, and reject if the provider only negotiates `auth`.

## 16. When to Use SASL wrap/unwrap?

Only call `SaslClient.wrap()` and `unwrap()` after the client finishes authentication and the negotiated QOP confirms the mechanism has an appropriate security layer.

Example of the client sending a message through the SASL security layer:

~~~java
if (!"auth-conf".equals(qop)) {
    throw new SaslException(
            "This operation requires SASL confidentiality");
}

byte[] protectedMessage =
        client.wrap(message, 0, message.length);

tlsOutput.write(protectedMessage);
tlsOutput.flush();
~~~

On the server side, bytes read from the TLS input stream have already been decrypted by TLS; the server then uses `SaslServer.unwrap()` to recover the SASL plaintext. The reverse direction uses `SaslServer.wrap()` and `SaslClient.unwrap()`.

If QOP is `auth`, there is no SASL security layer to wrap/unwrap application data. Application data still passes through the TLS stream. Do not call wrap/unwrap merely because the methods exist.

## 17. Data Layer Ordering When Combining TLS and SASL

When QOP is `auth-conf` or `auth-int`, message processing order is typically:

**Sending:**

1. Application creates plaintext message.
2. SASL client wraps message into a SASL-protected token.
3. Token enters the TLS output stream.
4. TLS encrypts token into records and sends over TCP.

**Receiving:**

1. TCP receives TLS records.
2. TLS verifies integrity and decrypts records.
3. SASL server unwraps the token.
4. Application receives plaintext message.

~~~mermaid
flowchart LR
    A[Application plaintext] --> B[SASL wrap]
    B --> C[TLS encrypt]
    C --> D[TCP network]
    D --> E[TLS decrypt]
    E --> F[SASL unwrap]
    F --> G[Application plaintext]
~~~

If QOP is `auth`, omit the SASL wrap/unwrap step; application data remains inside TLS. Do not invert layer order: receiving must decrypt TLS first and then unwrap SASL because SASL tokens are carried inside TLS.

## 18. Do TLS and the SASL Security Layer Need Double Encryption?

If TLS protects end-to-end from client to server and the SASL endpoints coincide with the TLS endpoints, QOP `auth` usually avoids unnecessary double encryption. TLS already provides confidentiality and integrity for the channel.

However, a SASL security layer can be useful when TLS terminates at a proxy while the SASL endpoint sits behind it, or when the architecture requires integrity/confidentiality between two SASL peers across an intermediate zone. In that case, accurately evaluate trust boundaries, actual endpoints, and how the proxy handles tokens.

Double encryption does not automatically make a system more secure. It can increase CPU usage, latency, and key management complexity. Choose QOP based on the threat model, actual endpoints, and protocol requirements; do not enable auth-conf just to feel "stronger."

## 19. Channel Binding Reduces the Risk of Decoupling Authentication from the TLS Channel

Some mechanisms support channel binding, such as SCRAM variants with the `-PLUS` suffix. Channel binding ties the SASL proof to properties of the TLS channel, helping reduce the risk of a man-in-the-middle attacker terminating a separate TLS channel and forwarding the SASL exchange to another channel.

Use channel-binding variants only when:

- Client and server both support the exact PLUS mechanism.
- TLS channel binding data is extracted and passed per the API/provider contract.
- Both sides verify the same channel binding type and corresponding data.
- The application rejects downgrading to a non-binding mechanism when policy requires binding.

The standard Java SASL API is a framework; not every provider offers the same way of configuring channel binding. Consult specific mechanism/provider documentation and test over real connections. Do not fabricate a channel-binding value by concatenating certificates or TLS session strings.

## 20. Protecting Passwords, Tokens, and Kerberos Credentials

SASL exchanges may require passwords, OAuth tokens, or Kerberos credentials. Manage these items as secrets:

- Retrieve passwords/tokens from a secret manager or controlled credential store.
- Use short lifetimes, narrow audiences, and narrow scopes for OAuth access tokens.
- Never write secrets to logs, exception messages, metrics labels, or trace attributes.
- Do not put passwords/tokens in system properties or command lines.
- Do not store credentials in a mutable singleton shared across tenants/requests.
- Restrict read permissions on keytabs and Kerberos principal configurations.
- Wipe temporary char[] arrays when no longer needed; minimize copies and heap lifetime.
- Maintain processes for rotation, revocation, and compromised credential response.

TLS protects secrets in transit, not secrets stored in config files, heap dumps, logs, or secret stores. Each storage location must be protected separately.

## 21. OAUTHBEARER and Token Lifecycle

`OAUTHBEARER` enables using OAuth 2.0 bearer tokens in a SASL exchange for supporting protocols. A token is a credential carrying rights to act for a subject/scope; any party obtaining the token can use it within its permitted scope.

When using it:

- Only send tokens over peer-verified TLS.
- Validate issuer, audience, expiry, and scope on the server per the OAuth system.
- Use short-lived tokens and least privilege.
- Refresh tokens through a dedicated OAuth flow; do not reuse expired tokens.
- Handle invalid-token errors per protocol without disclosing the token.
- Verify that the SASL provider actually supports OAUTHBEARER and the required callback/token format.

SASL does not replace the authorization server or claims validation. The application server must verify the token per trust policy; do not accept a token merely because the client sent it in a SASL frame.

## 22. GSSAPI/Kerberos in Enterprise Environments

`GSSAPI` is typically used to integrate SASL with Kerberos. It fits environments with domain identities, service principals, tickets, and a managed key distribution center.

Items to manage:

- The service principal must match the service name and hostname the client authenticates.
- Keytabs must only be readable by the required OS account.
- Tickets must have clear lifetime and renewal policies.
- Synchronize clocks across systems.
- Do not distribute keytabs broadly or bake keytab contents into images/logs.
- Check mutual authentication and actual QOP after negotiation.

GSSAPI can support a SASL security layer depending on provider and configuration. Verify the negotiated QOP; do not infer confidentiality solely from using Kerberos.

## 23. EXTERNAL and Identity from TLS Client Certificates

`EXTERNAL` uses an identity already established by a security layer outside SASL, typically a TLS client certificate. This mechanism does not establish TLS itself and does not verify certificates itself.

To use properly:

1. The TLS server requests a client certificate per policy.
2. The client sends its certificate during the TLS handshake.
3. The server validates certificate path, usage, validity, and revocation policy.
4. The server maps the certificate identity to an internal principal.
5. SASL EXTERNAL uses that external identity.
6. The authorization layer checks whether the principal has permission to perform the operation.

If TLS does not require client authentication, EXTERNAL cannot produce a trusted client identity on its own. Do not map arbitrary subject DNs to roles; certificate identity mapping must be managed and controlled.

## 24. STARTTLS, Downgrade, and Authentication Ordering

Some protocols start on an unencrypted connection and then upgrade to TLS via a STARTTLS command. The application must enforce clear state transitions:

- Issue STARTTLS per the protocol.
- Confirm the server accepts and initiates the TLS handshake.
- Verify certificate and hostname.
- Only after TLS completes, advertise/select usable SASL mechanisms.
- Never send a SASL initial response or credentials before TLS.
- If TLS is mandatory and the server lacks support, close the connection rather than continuing in cleartext.
- Prevent the client from automatically falling back to weaker endpoints or mechanisms without policy approval.

Do not treat a server reply of "STARTTLS supported" as proof that TLS is active. Only transition state to secure after the TLS handshake succeeds and peer verification finishes.

## 25. Error Handling, Dispose, and Closing Sessions

SASL client/server instances maintain state throughout the exchange. Upon completion or error, release resources:

~~~java
SaslClient client = null;

try {
    client = Sasl.createSaslClient(
            mechanisms,
            authorizationId,
            protocol,
            serverName,
            properties,
            callbackHandler);

    if (client == null) {
        throw new SaslException("No SASL mechanism available");
    }

    // Thực hiện exchange theo framing của application protocol.
} finally {
    if (client != null) {
        try {
            client.dispose();
        } catch (SaslException e) {
            // Ghi nhận lỗi cleanup đã được làm sạch, không log secret.
        }
    }
}
~~~

Similarly, call `SaslServer.dispose()` when the server-side exchange and security layer are no longer needed. Never reuse the same SaslClient/SaslServer for a new connection.

If the SASL exchange fails, do not allow application operations to proceed under an unauthenticated identity. Close or reset the connection per protocol rules; do not skip the final challenge or assume sending a response equates to authentication success.

## 26. Thread Safety and Ownership Scope

`SaslClient` and `SaslServer` are stateful objects tied to a single exchange/connection. Do not share one instance across multiple connections or invoke it concurrently from multiple threads unless the provider publishes a support contract.

A manageable model:

- Each connection owns one TLS session/socket or engine.
- Each SASL exchange has its own SaslClient or SaslServer.
- One event loop or thread owns connection state.
- Delegated/background work is handed back to the owner thread before advancing the state machine.
- Do not share mutable callback handlers across tenants/requests if the handler retains current credentials or identities.
- Cache only immutable configuration and provider metadata; never cache SASL sessions as singletons.

If using thread pools, clean up connections and SASL objects within the task lifecycle. Do not let authentication state from a previous request remain in a worker context for a subsequent request.

## 27. Testing TLS and SASL Integration

The test suite should cover each layer and combination order:

1. Valid TLS certificate and matching hostname.
2. Expired, hostname-mismatched, or untrusted certificates must be rejected.
3. Failed TLS handshake must never transmit SASL credentials.
4. Valid SASL password/token completes the exchange.
5. Wrong password/token is rejected and grants no authorization.
6. Mechanisms outside the allowlist are rejected.
7. Missing required mechanism in provider causes clear startup/connection failure.
8. Negotiated QOP lower than policy is rejected.
9. QOP auth does not call SASL wrap/unwrap.
10. QOP auth-int/auth-conf properly protects bidirectional data if supported by the mechanism.
11. Channel binding mismatch is rejected when PLUS is required.
12. OAuth token with wrong audience, expired, or wrong scope is rejected.
13. GSSAPI with wrong service principal or expired ticket is rejected.
14. EXTERNAL without a valid client certificate is rejected.
15. Rejected STARTTLS or disallowed downgrade closes the connection.
16. Proxy TLS termination is tested against the exact trust boundary.
17. Secrets do not appear in logs, traces, exceptions, or metrics.
18. Dispose and reconnect do not reuse stale SASL state.
19. Partial I/O and mid-challenge-response disconnects are handled safely.
20. Client and server on different providers/versions still negotiate per policy.

Successful tests must verify not only `isComplete()`, but also negotiated mechanism, QOP, server authentication, authorization identity, and TLS state.

## 28. Common Pitfalls

| Pitfall | Consequence | Resolution |
| --- | --- | --- |
| Assuming SASL always encrypts application data | Data may only be authenticated | Use TLS and check QOP |
| Thinking TLS authentication replaces SASL authorization | Users may lack application privilege checks | Map principal and verify privileges separately |
| Sending SASL before STARTTLS | Credentials may be exposed on the network | Complete TLS before the exchange |
| Choosing the first mechanism returned by a provider | May pick an off-policy mechanism | Use an evaluated mechanism allowlist |
| Assuming JDK includes SCRAM/OAUTHBEARER | Factory may fail to create client/server | Inspect providers and fail explicitly |
| Configuring QOP without reading negotiated value | Both sides may use a lower level than expected | Check negotiated property on both sides |
| Calling wrap/unwrap when QOP is auth | No corresponding security layer exists | Call only when supported by QOP and mechanism |
| Using long-lived or overly broad tokens | Increases blast radius on token leak | Short-lived tokens, narrow audience/scope |
| Trusting client-supplied authorization ID | Impersonation or unauthorized access | Use AuthorizeCallback and server policy |
| Assuming EXTERNAL verifies certificates itself | Accepts unproven identities | Validate TLS client certificates first |
| Inconsistent channel binding usage | Client/server not bound to the same TLS channel | Verify provider, type, and binding data |
| Sharing SaslClient across connections | Challenge states get mixed | Dedicated instance per exchange |
| Logging challenges/responses | Leaks credential-derived material | Redact all SASL tokens |
| Falling back on TLS/mechanism errors | Security downgrade | Fail closed per policy |
| Forgetting dispose | Retains credentials and state longer than needed | Clean up in finally/lifecycle |

## 29. Practice Exercises

A Java client connects to a service over TLS and then authenticates using SASL. The service supports SCRAM-SHA-256 and OAUTHBEARER. The system requires data to be encrypted in transit, tokens never leaked, and only users with a valid authorization ID allowed to access resources.

**Questions:**

1. Which distinct responsibilities do TLS and SASL handle?
2. Why must the TLS handshake complete before the SASL exchange?
3. Does SASL QOP auth encrypt application data?
4. When are auth-int or auth-conf needed?
5. Why must the negotiated QOP be checked?
6. Does the JDK SASL API guarantee SCRAM-SHA-256 is built in?
7. What constraint does SCRAM-SHA-256-PLUS add?
8. Which token properties must OAUTHBEARER validate?
9. Which environments is GSSAPI suited for?
10. Which authentication layer does EXTERNAL rely on?
11. How does authentication identity differ from authorization identity?
12. What is the role of CallbackHandler?
13. Why not put passwords/tokens in the properties map?
14. With QOP auth-conf, what is the ordering of TLS and SASL wrapping when sending?
15. If the server does not support mandatory TLS, what should the client do?
16. Why must SaslClient be scoped separately per connection?

### Suggested Answers

1. TLS protects the channel and TLS peers; SASL authenticates mechanisms and authorization identities, occasionally providing a security layer.
2. So credentials and tokens are never sent over a cleartext transport.
3. No; auth authenticates only, and TLS must protect confidentiality/integrity.
4. When a SASL security layer between two SASL endpoints is required or mandated by the protocol.
5. To verify the actual protection level meets policy, not just what was requested.
6. No; mechanisms depend on providers.
7. Channel binding ties the SASL proof to the TLS channel.
8. Issuer, audience, expiry, scope, and signature/validity per trust configuration.
9. Enterprise environments using Kerberos and service principals.
10. An already-authenticated outer layer, typically a TLS client certificate.
11. Authentication identity proves credentials; authorization identity is the identity permitted to act.
12. Supplies username/password/realm or handles authorization callbacks per mechanism.
13. Because it easily leaks via logs, dumps, or configuration; use a secret store and callbacks.
14. Application → SASL wrap → TLS encrypt; on receive, TLS decrypt → SASL unwrap.
15. Close the connection; never fall back to cleartext.
16. SaslClient is stateful, holding challenge-response progress and negotiated state.

## 30. Deployment Checklist

Before bringing a TLS/SASL combination into production, verify:

1. **Runtime:** using a supported JDK and verified providers?
2. **TLS:** protocol, trust store, certificate path, and hostname verification correct?
3. **Ordering:** SASL begins only after a successful TLS handshake?
4. **Mechanism:** allowlist contains only approved modern mechanisms?
5. **Provider:** both client/server factories include required mechanisms?
6. **Server auth:** client verifies server per mechanism and TLS?
7. **Credentials:** passwords/tokens/keytabs fetched from controlled secret sources?
8. **Authorization:** authentication ID and authorization ID checked separately?
9. **QOP:** negotiated QOP read and compared against policy?
10. **Security layer:** wrap/unwrap invoked only when supported by mechanism and QOP?
11. **Channel binding:** PLUS mechanisms configured and verified properly if required by policy?
12. **OAuth:** short-lived tokens, narrow audience/scope, and expiry validated?
13. **Kerberos:** principals, keytabs, ticket lifetimes, and time sync managed?
14. **EXTERNAL:** TLS client identity verified with explicit mapping?
15. **Fallback:** weak or unsupported TLS/mechanisms fail closed?
16. **Lifecycle:** SaslClient/SaslServer disposed and never shared across connections?
17. **Logging:** no logging of passwords, tokens, challenges, or responses?
18. **Testing:** tests exist for TLS failure, SASL failure, QOP downgrade, token expiry, and authorization denial?
19. **Boundaries:** TLS termination, SASL endpoints, and where plaintext appears are clearly defined?
20. **Operations:** rotation, revocation, metrics, and alerts exist for authentication errors?

Combining TLS and SASL properly requires clearly separating each layer's responsibilities. TLS protects the transmission channel and verifies peers; SASL authenticates application identities, checks authorization, and only provides a message protection layer when the mechanism negotiates the corresponding QOP. Use TLS before SASL, choose current provider-supported mechanisms, verify negotiated QOP, protect secrets, and fail closed when policy is not met. This is how Java SASL integration remains suitable for modern Java systems.
