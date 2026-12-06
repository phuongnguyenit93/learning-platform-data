# CallbackHandler and Supplying Credentials

## 1. Where Does CallbackHandler Fit in SASL?

`CallbackHandler` is the bridge between a SASL mechanism and the running application. When a mechanism needs a username, password, realm, or authorization decision, it passes an array of `Callback` objects to the `handle(Callback[])` method. The application reads those requests, retrieves data from an appropriate credential source, and populates each callback.

`CallbackHandler` does not send passwords over the network, perform TLS handshakes, or decide the SASL algorithm. It only supplies local data or decisions requested by the SASL mechanism.

For example, a SASL client might need:

- A username via `NameCallback`.
- A password via `PasswordCallback`.
- A realm via `RealmCallback` or `RealmChoiceCallback`.

A SASL server might need:

- The identity name sent in the authentication message.
- A password or credential verifier fetched from an authentication store.
- A decision on whether an authentication identity is permitted to act under an authorization identity, via `AuthorizeCallback`.

`CallbackHandler` belongs to the JAAS package `javax.security.auth.callback`. The SASL API in `javax.security.sasl` was introduced in Java 5 and remains the standard API for mechanism-based authentication integration. The examples in this lesson use Java 5 syntax; real deployments must run on a supported JDK and choose SASL mechanisms aligned with current security policies.

## 2. SASL Authentication Flow and the Role of Callbacks

SASL is a framework for authentication and optionally establishing a security layer between client and server. The protocol application is responsible for transferring SASL tokens between both ends; the SASL mechanism handles challenge-response; CallbackHandler supplies local data when the mechanism needs it.

General flow:

1. Client and server agree on or select a SASL mechanism both support.
2. The application creates `SaslClient` or `SaslServer` with a corresponding `CallbackHandler`.
3. The client generates the first token if required by the mechanism.
4. The application sends the token over its protocol.
5. The server passes the token to `SaslServer.evaluateResponse(byte[])`.
6. When the mechanism needs credentials or a privilege decision, it invokes CallbackHandler.
7. The server generates the next challenge or marks authentication complete.
8. The client passes the challenge to `SaslClient.evaluateChallenge(byte[])`; CallbackHandler may be invoked to retrieve needed information.
9. Repeat until both sides finish the exchange.
10. If the mechanism negotiated a security layer, the application protects subsequent data using `wrap()` and `unwrap()`.

CallbackHandler is only invoked on the side needing local data or decisions. Not every mechanism requests the same callbacks, in the same order, or the same number of times.

### 2.1. Callbacks Are Local Requests, Not Network Tokens

A `NameCallback` or `PasswordCallback` object is not sent directly to the peer. It is an in-JVM object used by the mechanism to query the application.

After CallbackHandler fills in the data, the mechanism uses that data to produce or verify SASL tokens. It is the token that the protocol application transfers over the network.

Therefore, logging the callback array is not safe for observability. Callbacks can hold prompts, account names, realms, or sensitive authentication data.

### 2.2. Client and Server Have Different Responsibilities

| Side | Common Callbacks | Responsibility |
| --- | --- | --- |
| Client | NameCallback, PasswordCallback, RealmCallback, RealmChoiceCallback | Supplies the user's identity and secret |
| Server | NameCallback, PasswordCallback, AuthorizeCallback, mechanism-specific callbacks | Looks up credentials, verifies them, and decides access permissions |
| Both | Extended callbacks defined by provider or mechanism | Handle properly according to mechanism documentation |

The table only lists common cases. CallbackHandler must be designed for the configured mechanism rather than assuming every SASL provider uses only the callbacks above.

## 3. Contract of CallbackHandler

The interface has one method:

```java
public interface CallbackHandler {
    void handle(Callback[] callbacks)
            throws IOException, UnsupportedCallbackException;
}
```

Meaning of the components:

- `callbacks` contains the requests the mechanism wants the application to handle.
- `IOException` is used when data cannot be retrieved from the credential source or an I/O error occurs during handling.
- `UnsupportedCallbackException` is used when the handler does not support the requested callback type.

The handler must process every callback it recognizes and explicitly reject unsupported callbacks. Do not ignore an unfamiliar callback and return normally, because the mechanism might proceed with missing data.

### 3.1. Do Not Assume Callback Ordering

A single `handle()` call can contain multiple callbacks. The handler should not hardcode assumptions about element ordering in the array unless explicitly specified by the mechanism documentation.

For example, the server side might need to know the authentication ID before looking up a password. It can scan the array once to read NameCallback, then scan again to fill PasswordCallback and handle AuthorizeCallback.

### 3.2. A Handler Can Be Called Multiple Times

A mechanism may invoke the handler multiple times throughout authentication. Each invocation can request different data. Therefore:

- Do not assume the handler constructor maps to exactly one callback.
- Do not clear the secret immediately after the first callback if the mechanism still needs another callback.
- Have a policy to release the secret after the SASL exchange ends.
- Do not retain shared request state across multiple connections.

### 3.3. Failures Must Fail Closed

If the password cannot be retrieved, the realm cannot be determined, or authorization cannot be decided, the handler must report an error or reject. Never return a weak default value just to let the handshake continue.

A nonexistent account, an unavailable secret store, or an unsupported callback should all be classified as observable authentication failures at the application layer.

## 4. Common Callbacks in SASL

Specific callbacks depend on the SASL mechanism. Common standard callbacks:

| Callback | Data to Handle | Commonly Used Methods |
| --- | --- | --- |
| `NameCallback` | Authentication name or username | `getDefaultName()`, `getName()`, `setName(String)` |
| `PasswordCallback` | Password as a char array | `setPassword(char[])`, `getPassword()`, `clearPassword()` |
| `RealmCallback` | Realm as a string | `getDefaultText()`, `getText()`, `setText(String)` |
| `RealmChoiceCallback` | Selects one realm from a list | `getChoices()`, `getDefaultChoice()`, `setSelectedIndex(int)` |
| `AuthorizeCallback` | Decides authorization identity | `getAuthenticationID()`, `getAuthorizationID()`, `setAuthorized(boolean)`, `setAuthorizedID(String)` |

Other callbacks may be used by specific providers or mechanisms. The handler should support only the callbacks needed for the selected mechanism and reject unexpected callbacks.

## 5. NameCallback: Supplying the Authentication Identity

`NameCallback` carries a prompt and optionally a default name. The client usually fills in the account name chosen by the user or previously authenticated by the application.

Example:

```java
NameCallback nameCallback = (NameCallback) callbacks[i];

String defaultName = nameCallback.getDefaultName();

nameCallback.setName(configuredUserName);
```

In a real handler, the username should come from the session or an identity already authenticated at the application layer. Do not pull an arbitrary name from the callback prompt and treat it as a verified identity.

### 5.1. NameCallback Does Not Verify the User

`setName()` only fills in the name for the mechanism to use. It does not prove the sender owns that account. Proof of authentication comes from the SASL mechanism and its corresponding credentials.

On the server side, `getDefaultName()` may contain the authentication ID extracted from the message by the mechanism. The server uses that identifier to look up credentials; it still must verify the password, key, or corresponding proof.

### 5.2. Do Not Confuse Authentication ID with Authorization ID

Authentication ID indicates which principal proved its identity. Authorization ID indicates which identity the principal wants to act under. The two values may be identical, but do not have to be.

For example, a service might log in with a technical account yet be allowed to operate within a specific tenant or role. Such mapping must be approved by server policy.

## 6. PasswordCallback: Supplying and Protecting Passwords

`PasswordCallback` is used to request or pass a password as a `char[]`. The character array type lets the application overwrite memory after use, whereas `String` is immutable and its contents cannot be actively cleared.

Client handlers typically retrieve the secret from a controlled credential source and call `setPassword(char[])`:

```java
PasswordCallback passwordCallback =
        (PasswordCallback) callbacks[i];

char[] copy = storedPassword.clone();

try {
    passwordCallback.setPassword(copy);
} finally {
    Arrays.fill(copy, '\0');
}
```

`PasswordCallback.setPassword()` stores a copy of the password per the API contract. The handler can wipe the temporary copy right after the setter finishes. The handler's original secret still needs to be released when no longer needed.

### 6.1. Reading Passwords and Clearing Copies

`getPassword()` returns a copy of the password. If the application reads that value itself, clear the copy after use:

```java
char[] password = passwordCallback.getPassword();

try {
    // Chỉ sử dụng trong phạm vi cần thiết.
    verifyOrUse(password);
} finally {
    if (password != null) {
        Arrays.fill(password, '\0');
    }
    passwordCallback.clearPassword();
}
```

In practice, callbacks are usually managed by the mechanism, and the provider is responsible for using/clearing its data. The application should not interfere with the callback after returning control to the mechanism if it does not own that lifecycle. The example above illustrates handling when the application itself reads the password.

### 6.2. Do Not Convert Passwords to String

Avoid the following patterns:

```java
String passwordText = new String(password);
logger.info("password=" + passwordText);
```

Creating a String produces an immutable copy that may linger longer than expected. Never log passwords, tokens, SASL responses, or callback contents that could contain secrets.

### 6.3. Clearing Secrets in the Handler

A handler holding a password in a field needs an explicit clearing method:

```java
public synchronized void clear() {
    Arrays.fill(password, '\0');
}
```

Only call clear after the SASL exchange has finished or been canceled. If a handler is used concurrently across multiple exchanges, calling clear could break an in-flight exchange. Prefer per-authentication-session handlers or credential snapshots.

Wiping a character array reduces how long a secret stays in memory, rather than guaranteeing removal of every copy in the JVM, provider, or operating system.

## 7. RealmCallback and RealmChoiceCallback

Some SASL mechanisms require a realm to distinguish authentication domains. Depending on the protocol, a realm may represent a region, domain, or account namespace.

`RealmCallback` provides a default realm value or lets the handler set the realm:

```java
RealmCallback realmCallback =
        (RealmCallback) callbacks[i];

String realm = configuredRealm;

if (realm == null) {
    realm = realmCallback.getDefaultText();
}

if (realm == null) {
    throw new IOException("No SASL realm is configured");
}

realmCallback.setText(realm);
```

`RealmChoiceCallback` is used when the mechanism offers multiple realms to choose from. The handler must select according to configuration or account policy rather than arbitrarily picking the first element.

```java
RealmChoiceCallback choiceCallback =
        (RealmChoiceCallback) callbacks[i];

String[] choices = choiceCallback.getChoices();
int selectedIndex = -1;

for (int j = 0; j < choices.length; j++) {
    if (configuredRealm.equals(choices[j])) {
        selectedIndex = j;
        break;
    }
}

if (selectedIndex < 0) {
    throw new IOException("Configured realm is not available");
}

choiceCallback.setSelectedIndex(selectedIndex);
```

Realms are mechanism-specific data. Do not assume every SASL mechanism has a realm or interprets realms the same way.

## 8. AuthorizeCallback: Deciding Which Identity May Act

`AuthorizeCallback` is typically used on the server side after the mechanism determines the authentication identity. It carries two values:

- Authentication ID: the authenticated identity.
- Authorization ID: the identity the client wishes to use after authentication.

The server must check policy before calling `setAuthorized(true)`.

Example of a default rule allowing only identical identities:

```java
AuthorizeCallback authorizeCallback =
        (AuthorizeCallback) callbacks[i];

String authenticationId =
        authorizeCallback.getAuthenticationID();

String authorizationId =
        authorizeCallback.getAuthorizationID();

boolean allowed = authenticationId != null
        && authenticationId.equals(authorizationId);

authorizeCallback.setAuthorized(allowed);

if (allowed) {
    authorizeCallback.setAuthorizedID(authorizationId);
}
```

This is a minimal illustrative policy. An application may support impersonation or delegation, but must validate that relationship using ACLs, role mappings, or centralized authorization policies.

### 8.1. Do Not Automatically Accept the Authorization ID

Do not do the following:

```java
authorizeCallback.setAuthorized(true);
authorizeCallback.setAuthorizedID(
        authorizeCallback.getAuthorizationID()
);
```

This allows the client to pick its effective identity without any permission check. That is a severe authorization flaw.

### 8.2. The Authorization Identity Can Be Mapped

If policy permits a service account to act under a different identity, the server should return the canonicalized, policy-approved effective identity:

```java
String effectiveId = authorizationPolicy.authorize(
        authenticationId,
        authorizationId
);

if (effectiveId == null) {
    authorizeCallback.setAuthorized(false);
} else {
    authorizeCallback.setAuthorized(true);
    authorizeCallback.setAuthorizedID(effectiveId);
}
```

Do not use the client-requested value as the effective ID if the policy returns a different identity.

## 9. Client CallbackHandler: Java 5 Example

The example below handles NameCallback, PasswordCallback, and RealmCallback. The handler receives data from session configuration; in a real application, secrets should be loaded from a controlled credential store or secret manager.

```java
import java.io.IOException;
import java.util.Arrays;
import javax.security.auth.callback.Callback;
import javax.security.auth.callback.CallbackHandler;
import javax.security.auth.callback.NameCallback;
import javax.security.auth.callback.PasswordCallback;
import javax.security.sasl.RealmCallback;
import javax.security.auth.callback.UnsupportedCallbackException;

public class ClientSaslCallbackHandler
        implements CallbackHandler {

    private final String userName;
    private final String realm;
    private final char[] password;

    public ClientSaslCallbackHandler(
            String userName,
            String realm,
            char[] password) {

        if (userName == null || password == null) {
            throw new IllegalArgumentException(
                    "userName and password are required"
            );
        }

        this.userName = userName;
        this.realm = realm;
        this.password = (char[]) password.clone();
    }

    public synchronized void handle(Callback[] callbacks)
            throws IOException, UnsupportedCallbackException {

        for (int i = 0; i < callbacks.length; i++) {
            Callback callback = callbacks[i];

            if (callback instanceof NameCallback) {
                NameCallback name = (NameCallback) callback;
                name.setName(userName);

            } else if (callback instanceof PasswordCallback) {
                PasswordCallback passwordRequest =
                        (PasswordCallback) callback;

                char[] copy = (char[]) password.clone();

                try {
                    passwordRequest.setPassword(copy);
                } finally {
                    Arrays.fill(copy, '\0');
                }

            } else if (callback instanceof RealmCallback) {
                RealmCallback realmRequest =
                        (RealmCallback) callback;

                String selectedRealm = realm;

                if (selectedRealm == null) {
                    selectedRealm = realmRequest.getDefaultText();
                }

                if (selectedRealm == null) {
                    throw new IOException(
                            "No SASL realm is configured"
                    );
                }

                realmRequest.setText(selectedRealm);

            } else {
                throw new UnsupportedCallbackException(
                        callback,
                        "Unsupported SASL client callback"
                );
            }
        }
    }

    public synchronized void clear() {
        Arrays.fill(password, '\0');
    }
}
```

Notable points:

- The constructor clones the password so the handler owns its own memory buffer.
- `handle()` only handles callbacks designed for this client.
- Temporary copies are wiped in finally.
- Unsupported callbacks are explicitly rejected.
- `clear()` is only called after the SASL session ends.

If the mechanism uses `RealmChoiceCallback` or custom callbacks, add handling per the mechanism's documentation rather than ignoring them.

## 10. Server CallbackHandler: Retrieving Credentials and Checking Privileges

The server needs to look up credentials by authentication ID and let the SASL mechanism verify the client's proof. Avoid storing plaintext passwords if the deployment mechanism allows an appropriate credential verifier. Some mechanisms require the raw password or a specific verifier format; choose the credential store according to the exact requirements of the mechanism.

Example abstraction for a password store:

```java
public interface CredentialStore {
    // Trả về một char[] mới do caller sở hữu.
    char[] loadPassword(String authenticationId)
            throws IOException;
}

public interface AuthorizationPolicy {
    // Trả về effective authorization ID; null nghĩa là từ chối.
    String authorize(
            String authenticationId,
            String requestedAuthorizationId)
            throws IOException;
}
```

The server handler can process NameCallback, PasswordCallback, and AuthorizeCallback. To remain independent of callback ordering, first extract the authentication ID and then populate the password:

```java
import java.io.IOException;
import java.util.Arrays;
import javax.security.sasl.AuthorizeCallback;
import javax.security.auth.callback.Callback;
import javax.security.auth.callback.CallbackHandler;
import javax.security.auth.callback.NameCallback;
import javax.security.auth.callback.PasswordCallback;
import javax.security.auth.callback.UnsupportedCallbackException;

public class ServerSaslCallbackHandler
        implements CallbackHandler {

    private final CredentialStore credentialStore;
    private final AuthorizationPolicy authorizationPolicy;

    public ServerSaslCallbackHandler(
            CredentialStore credentialStore,
            AuthorizationPolicy authorizationPolicy) {

        if (credentialStore == null
                || authorizationPolicy == null) {
            throw new IllegalArgumentException(
                    "credentialStore and authorizationPolicy are required"
            );
        }

        this.credentialStore = credentialStore;
        this.authorizationPolicy = authorizationPolicy;
    }

    public void handle(Callback[] callbacks)
            throws IOException, UnsupportedCallbackException {

        String authenticationId = null;

        for (int i = 0; i < callbacks.length; i++) {
            if (callbacks[i] instanceof NameCallback) {
                NameCallback name = (NameCallback) callbacks[i];

                authenticationId = name.getDefaultName();

                if (authenticationId == null) {
                    authenticationId = name.getName();
                }
            }
        }

        for (int i = 0; i < callbacks.length; i++) {
            Callback callback = callbacks[i];

            if (callback instanceof NameCallback) {
                // Server dùng identity do mechanism cung cấp.
                if (authenticationId == null) {
                    throw new IOException(
                            "SASL authentication identity is missing"
                    );
                }

            } else if (callback instanceof PasswordCallback) {
                if (authenticationId == null) {
                    throw new IOException(
                            "Cannot load password without an identity"
                    );
                }

                PasswordCallback request =
                        (PasswordCallback) callback;

                char[] secret =
                        credentialStore.loadPassword(authenticationId);

                if (secret == null) {
                    throw new IOException(
                            "No credential is available for this identity"
                    );
                }

                try {
                    request.setPassword(secret);
                } finally {
                    Arrays.fill(secret, '\0');
                }

            } else if (callback instanceof AuthorizeCallback) {
                AuthorizeCallback request =
                        (AuthorizeCallback) callback;

                String authnId = request.getAuthenticationID();
                String authzId = request.getAuthorizationID();

                String effectiveId = authorizationPolicy.authorize(
                        authnId,
                        authzId
                );

                if (effectiveId == null) {
                    request.setAuthorized(false);
                } else {
                    request.setAuthorized(true);
                    request.setAuthorizedID(effectiveId);
                }

            } else {
                throw new UnsupportedCallbackException(
                        callback,
                        "Unsupported SASL server callback"
                );
            }
        }
    }
}
```

This example is an integration skeleton. CredentialStore must return a fresh array owned by the caller so it can be wiped; if the store returns a shared buffer, wiping it would corrupt data for other components. For mechanisms that do not require the original password, prefer verifiers or dedicated credential APIs rather than forcing plaintext storage.

### 10.1. Do Not Disclose Whether an Account Exists

Messages to the client should avoid overly detailed distinctions between nonexistent accounts and wrong passwords if that enables account enumeration. The server may write controlled internal diagnostics while returning a generic protocol error.

Do not log passwords, challenge responses, or credential verifiers.

## 11. Creating SaslClient and SaslServer with CallbackHandler

The SASL API takes a CallbackHandler when creating a client or server. The protocol application remains responsible for transferring tokens across the connection.

Example of creating a client:

```java
Map<String, Object> properties =
        new HashMap<String, Object>();

properties.put(Sasl.QOP, "auth");

SaslClient client = Sasl.createSaslClient(
        new String[] { "SCRAM-SHA-256" },
        null,
        "example-protocol",
        "server.example.com",
        properties,
        callbackHandler
);

if (client == null) {
    throw new IllegalStateException(
            "No provider supports the selected SASL mechanism"
    );
}
```

The mechanism name here is an example of a modern mechanism; deployment providers must be checked to confirm support. Do not assume every JDK comes with SCRAM-SHA-256 preinstalled.

Example of creating a server:

```java
SaslServer server = Sasl.createSaslServer(
        "SCRAM-SHA-256",
        "example-protocol",
        "server.example.com",
        properties,
        serverCallbackHandler
);

if (server == null) {
    throw new IllegalStateException(
            "No provider supports the selected SASL mechanism"
    );
}
```

If the factory returns null, no suitable provider exists for the mechanism. This is a configuration/provider error, not proof of a wrong password.

### 11.1. Authorization ID When Creating the Client

The authorization ID parameter may be null so the mechanism uses the default identity per its contract. If the application requires the client to act under another identity, pass the authorization ID explicitly and let the server verify it via AuthorizeCallback.

Do not treat the client's request for an authorization ID as an already-granted privilege.

### 11.2. Processing Challenges and Responses

Client processes a challenge:

```java
byte[] response = client.evaluateChallenge(challengeFromServer);
```

Server processes a response:

```java
byte[] challenge = server.evaluateResponse(responseFromClient);
```

The returned token is transferred to the peer by the protocol application. When `isComplete()` returns true, the SASL authentication exchange has completed per the mechanism. The application must still check the outcome and authorization policy before permitting business operations.

### 11.3. Disposing SASL Objects

After the connection ends or authentication fails, call `dispose()` on SaslClient/SaslServer if the object was created. Also call the application-managed handler's clear method once no further callbacks need secrets.

Do not share a SaslClient or SaslServer across multiple concurrent connection sessions. Each exchange needs its own state and callback context.

## 12. Selecting a SASL Mechanism and Protecting Credentials

CallbackHandler does not make a weak SASL mechanism secure. You must choose a mechanism based on the threat model and provider capabilities.

Some options encountered in modern systems:

- **SCRAM-SHA-256 or stronger variants supported by the system:** uses challenge-response and password verification as designed by SCRAM; confirm the actual provider and configuration.
- **GSSAPI:** integrates Kerberos and enterprise environment credentials; requires proper management of tickets, principals, and realms.
- **EXTERNAL:** uses an identity already authenticated by an outer layer, such as a client certificate in TLS; the SASL layer must verify how the identity is mapped.
- **PLAIN:** only transmits credentials when the channel is already protected by TLS with server verification and transport policy mandates encryption. Never use PLAIN over cleartext connections.

Do not design new systems around MD5-based digest mechanisms or obsolete authentication mechanisms. If a legacy system still forces interoperability, isolate it and plan to replace it; do not use those as standard examples for new deployments.

### 12.1. QOP and the Security Layer

SASL can negotiate a quality of protection:

| QOP | Meaning |
| --- | --- |
| `auth` | Authentication only |
| `auth-int` | Authentication and data integrity protection |
| `auth-conf` | Authentication, integrity, and data confidentiality |

Not every mechanism supports every QOP. The application must check the negotiated QOP after the exchange completes and only use the security layer if the mechanism provides it.

If the application uses TLS to protect the transport, QOP `auth` may be an appropriate choice for authentication-only SASL mechanisms; TLS must still be configured independently. Do not infer from the fact that the callback supplied a password that post-authentication data is encrypted.

### 12.2. Verifying Server Identity

The client must verify the right server before sending credentials. With TLS, validate the certificate chain and hostname; do not disable hostname verification to bypass certificate errors. SASL mechanisms with their own server authentication must also be configured and verified according to the mechanism.

## 13. Handling Unsupported and Custom Callbacks

A mechanism may request a callback not in the standard list supported by the handler. For example, a provider might use an extended callback to obtain specialized credentials or interact with a login system.

When receiving an unsupported callback:

```java
throw new UnsupportedCallbackException(
        callback,
        "Callback is not supported by this authentication flow"
);
```

Do not force an unfamiliar callback into NameCallback or PasswordCallback just because the prompt name looks similar. Inspect the class, provider contract, and mechanism documentation before adding support.

If a callback asks for interactive user input, clearly determine whether the environment has a UI. A headless server should not block on a console prompt in a request thread; credentials must come from an appropriate managed source.

## 14. Thread-Safety and Credential Lifecycle

`CallbackHandler` does not provide thread-safety guarantees by itself. If a handler holds a password, realm, or per-request state, sharing it across multiple connections can leak identities or secrets.

Principles:

- Create the handler per SASL session or per authentication context.
- Do not store the current password in a static field.
- Do not mutate identity or secret while handle is executing.
- Do not call clear while the exchange might still request callbacks.
- Synchronize if mutable state truly must be shared.
- Keep SASL client/server state isolated per connection.
- Release secrets and SASL objects upon success, failure, or timeout.

A stateless handler may be shared if all its dependencies are thread-safe and it holds no per-request credentials. However, verify how the provider calls the handler and ensure callbacks do not carry unintended shared state.

## 15. Classifying Authentication Errors and Operational Handling

| Scenario | Symptom | Resolution |
| --- | --- | --- |
| Unsupported callback | UnsupportedCallbackException | Check mechanism/provider and extend handler in a controlled way |
| Credential store failure | IOException | Stop exchange, log sanitized internal error |
| Credential not found | IOException or policy authentication error | Fail closed, avoid account disclosure |
| Wrong password | SASL authentication failure | Reject session, apply rate limit and audit |
| Authorization denied | AuthorizeCallback not authorized | Disallow business operations |
| Mechanism lacks provider | SaslClient/SaslServer factory returns null | Install or configure an approved provider |
| Invalid realm | Realm callback cannot be satisfied | Check configured realm and account |
| TLS or server verification failure | Transport/TLS layer error | Abort before sending credentials |
| Exchange timeout or canceled | Token exchange incomplete | Destroy state, dispose objects, and wipe secrets |

Do not retry indefinitely on wrong passwords. Apply rate limiting, backoff, auditing, and account lockout rules per system policy. Do not return credential store details to the client.

## 16. Common Pitfalls

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Thinking CallbackHandler sends passwords over the network itself | Misunderstands API responsibility | Handler only populates callbacks locally |
| Only handling NameCallback | Mechanisms needing Password/Realm will fail | Handle the mechanism's exact callbacks |
| Ignoring unknown callbacks | Exchange continues with missing data | Throw UnsupportedCallbackException |
| Using String for passwords | Secrets may linger in heap | Use char[] and wipe copies |
| Logging callbacks or tokens | Leaks authentication data | Log sanitized metadata |
| Using the same handler for multiple users | Mixes credentials across sessions | Separate handler per authentication context |
| Equating authentication ID and authorization ID | Allows off-policy impersonation | Verify via AuthorizeCallback |
| Always calling setAuthorized(true) | Privilege escalation | Check ACL/role mapping |
| Treating realm as mandatory for all mechanisms | Handler incompatible with other mechanisms | Handle per actual callbacks |
| Arbitrarily choosing the first realm | May authenticate against the wrong account domain | Choose realm from verified configuration |
| Using PLAIN over cleartext | Passwords can be read on the wire | Only use when TLS is verified |
| Treating SASL auth as data encryption | Post-authentication data may still be cleartext | Use TLS or appropriate QOP auth-int/auth-conf |
| Assuming every JDK has the same mechanisms | Factory returns null or providers differ | Check providers on the target runtime |
| Not disposing SASL objects | Retains state/resources longer than necessary | Dispose when exchange ends |
| Not wiping secrets on abort | Increases time secrets stay in memory | Clear buffers and destroy context |

## 17. CallbackHandler Implementation Checklist

- Has the SASL mechanism been chosen from an approved allowlist?
- Does the provider on the target JDK support that mechanism?
- Has the client verified the server before sending credentials?
- Does CallbackHandler handle the exact callbacks required by the mechanism?
- Are unsupported callbacks explicitly rejected?
- Are passwords handled with char[] and temporary copies wiped?
- Do credentials come from a secret store or appropriate managed source?
- Are authentication ID and authorization ID kept separate?
- Does AuthorizeCallback check ACL/role mappings?
- Is the realm chosen from trusted configuration?
- Are logs free of passwords, tokens, or sensitive callbacks?
- Are handler and SASL state isolated per session?
- Does TLS or SASL QOP protect post-authentication data as required?
- Does the exchange have appropriate timeouts, rate limits, and auditing?
- Are SaslClient/SaslServer disposed after completion or failure?
- Are secrets wiped when the session is canceled or ends?

## 18. Self-Check Exercises

1. What role does CallbackHandler play in SASL?
2. Are callbacks tokens sent over the network?
3. What is the signature of the main method in CallbackHandler?
4. When are IOException and UnsupportedCallbackException used?
5. What information does NameCallback supply?
6. What benefit does PasswordCallback gain from using char[]?
7. Why call clearPassword or wipe secret copies?
8. How does RealmCallback differ from RealmChoiceCallback?
9. Which identities does AuthorizeCallback distinguish?
10. Why does successful authentication not equate to successful authorization?
11. Why should a handler not depend on callback order?
12. Why must unsupported callbacks be rejected?
13. How do client and server callbacks typically differ?
14. Why should the same mutable handler not be shared across multiple sessions?
15. What protection conditions does SASL PLAIN require?
16. How do QOP auth, auth-int, and auth-conf differ?
17. Why verify the server before sending a password?
18. When the SaslClient factory returns null, what is the common cause?
19. Why must SaslClient/SaslServer be disposed?
20. Does CallbackHandler encrypt post-authentication application data itself?

**Suggested Answers:**

1. Supplies credentials or local decisions to the SASL mechanism.
2. No. Callbacks are local objects inside the JVM.
3. handle(Callback[]) throws IOException and UnsupportedCallbackException.
4. IOException for data retrieval/I/O errors; UnsupportedCallbackException for unsupported callbacks.
5. Authentication name or username.
6. Memory can be actively overwritten; String is immutable.
7. Reduces the duration secrets remain in memory.
8. RealmCallback sets a single realm; RealmChoiceCallback chooses from a list of realms.
9. Authentication ID and authorization ID.
10. Because an authenticated user might not be allowed to act under the requested identity.
11. Providers may pass callbacks in different orders.
12. To avoid continuing with missing or wrong authentication data.
13. Clients typically provide user/password/realm; servers look up credentials and decide authorization.
14. It can mix up identities or secrets between connections.
15. Must run over TLS with server verification and full transport protection.
16. auth authenticates only; auth-int adds integrity; auth-conf adds data confidentiality.
17. To avoid sending credentials to a spoofed server.
18. No provider supports the selected mechanism.
19. To release state and resources when the exchange ends.
20. No. The handler only supplies callbacks; TLS or the SASL security layer handles data protection.

## 19. References

- [Java SE API — CallbackHandler](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/security/auth/callback/CallbackHandler.html): handle contract and exceptions.
- [Java SE API — PasswordCallback](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/security/auth/callback/PasswordCallback.html): managing passwords as char arrays.
- [Java SE API — NameCallback](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/security/auth/callback/NameCallback.html): authentication name and default name.
- [Java SE API — AuthorizeCallback](https://docs.oracle.com/en/java/javase/25/docs/api/java.security.sasl/javax/security/sasl/AuthorizeCallback.html): authentication ID, authorization ID, and authorization decisions.
- [Java SE API — Sasl](https://docs.oracle.com/en/java/javase/25/docs/api/java.security.sasl/javax/security/sasl/Sasl.html): creating SASL client/server and configuration properties.
- [Java SE API — SaslClient](https://docs.oracle.com/en/java/javase/25/docs/api/java.security.sasl/javax/security/sasl/SaslClient.html): challenge-response, negotiated properties, and dispose.
- [Java SE API — SaslServer](https://docs.oracle.com/en/java/javase/25/docs/api/java.security.sasl/javax/security/sasl/SaslServer.html): processing responses, determining authorization ID, and dispose.
- [RFC 4422 — Simple Authentication and Security Layer (SASL)](https://www.rfc-editor.org/rfc/rfc4422): SASL model, mechanisms, and security layer.
- [RFC 5802 — Salted Challenge Response Authentication Mechanism (SCRAM)](https://www.rfc-editor.org/rfc/rfc5802): SCRAM challenge-response mechanism; for new deployments, choose a modern hash variant supported by the provider and protocol.
- [RFC 7677 — SCRAM-SHA-256 and SCRAM-SHA-256-PLUS](https://www.rfc-editor.org/rfc/rfc7677): definition of the SCRAM-SHA-256 variant.

**Key Takeaway:** CallbackHandler is the bridge between the SASL mechanism and the application's credential source. Handle callbacks according to the mechanism, use char[] for passwords, reject unsupported callbacks, separate authentication ID from authorization ID, and only grant access after policy confirmation. CallbackHandler does not replace TLS verification, safe mechanism selection, or a post-authentication security layer.
