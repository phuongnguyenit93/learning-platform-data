# Selecting Mechanisms from Providers and Security Policies

## 1. Context and Objectives

SASL (Simple Authentication and Security Layer) decouples authentication from the application protocol. SMTP, IMAP, LDAP, XMPP, and many other protocols can use SASL to negotiate an authentication mechanism such as SCRAM, GSSAPI, EXTERNAL, or OAUTHBEARER.

In Java, the `javax.security.sasl` package provides APIs for applications to create a SASL client/server without implementing each mechanism from scratch. Specific mechanisms come from providers registered in the Java Security architecture. Therefore, a mechanism name existing in standards does not mean the current runtime has a supporting provider installed.

When selecting a mechanism, the application must combine three sources of information:

1. **Mechanisms advertised by the peer:** server and client must share a protocol to exchange lists of supported mechanisms.
2. **Mechanisms installed by providers:** the `SaslClientFactory` and `SaslServerFactory` implementations present in the runtime.
3. **The application's security policy:** allowlist, TLS requirements, channel binding, server authentication, QOP, and rules excluding weak or obsolete mechanisms.

Java 5 introduced the standard SASL API and provider mechanism. These APIs remain relevant in modern Java applications, but production deployments must run on a maintained JDK and use cryptographic mechanisms compliant with current policies.

After this lesson, you will be able to:

- List SASL factories registered by providers.
- Inspect mechanism names supported by factories.
- Intersect the peer-advertised mechanism list with a local allowlist.
- Create SASL client/server instances using `Sasl.createSaslClient()` and `createSaslServer()`.
- Use policy properties to filter mechanisms by security attributes.
- Distinguish authentication from the `auth`, `auth-int`, and `auth-conf` security layers.
- Choose current mechanisms based on deployment capability, TLS, and channel binding.
- Identify obsolete mechanisms or those intended only for legacy compatibility.

## 2. SASL Mechanisms and Providers

A SASL mechanism defines how two sides exchange challenges/responses and verify identities. For example:

- `SCRAM-SHA-256`: challenge-response authentication based on passwords and SHA-256.
- `GSSAPI`: integrates Kerberos/GSS-API authentication in suitable environments.
- `EXTERNAL`: uses authentication information already provided by an outer protection layer, typically a TLS client certificate.
- `OAUTHBEARER`: uses an OAuth 2.0 bearer token in supporting protocols.
- `PLAIN`: sends credentials in cleartext during the SASL exchange; use only when the underlying channel is already protected by TLS or an equivalent mechanism.

Java does not hard-code all mechanisms into the `Sasl` class. Providers implement factories:

| Factory | Role |
| --- | --- |
| `SaslClientFactory` | Creates `SaslClient` for the authentication-initiating side. |
| `SaslServerFactory` | Creates `SaslServer` for the authentication-receiving side. |

A provider may support one mechanism, multiple mechanisms, or no suitable mechanisms. The same application can run on different JDKs/providers and receive different sets of mechanisms.

Do not infer support from the JDK name, provider name, or documentation of a development machine. Inspect factories in the actual deployment runtime and verify through integration with a real peer.

## 3. Listing Factories Registered by Providers

The `Sasl` API allows iterating through client and server factories:

~~~java
import java.util.Enumeration;
import java.util.HashMap;
import java.util.Map;
import javax.security.sasl.Sasl;
import javax.security.sasl.SaslClientFactory;
import javax.security.sasl.SaslServerFactory;

Map<String, Object> props = new HashMap<String, Object>();
props.put(Sasl.POLICY_NOPLAINTEXT, "true");

Enumeration clientFactories = Sasl.getSaslClientFactories();
while (clientFactories.hasMoreElements()) {
    SaslClientFactory factory =
            (SaslClientFactory) clientFactories.nextElement();
    String[] mechanisms = factory.getMechanismNames(props);

    for (int i = 0; i < mechanisms.length; i++) {
        System.out.println("Client: " + mechanisms[i]);
    }
}

Enumeration serverFactories = Sasl.getSaslServerFactories();
while (serverFactories.hasMoreElements()) {
    SaslServerFactory factory =
            (SaslServerFactory) serverFactories.nextElement();
    String[] mechanisms = factory.getMechanismNames(props);

    for (int i = 0; i < mechanisms.length; i++) {
        System.out.println("Server: " + mechanisms[i]);
    }
}
~~~

`getSaslClientFactories()` and `getSaslServerFactories()` return factories registered via Java Security providers. `getMechanismNames(props)` returns the names of mechanisms that the factory can create under the supplied policy properties.

The example uses `POLICY_NOPLAINTEXT` to ask factories to exclude mechanisms that send plaintext passwords. This is a useful filter, but it does not replace an explicit allowlist and the application's TLS/QOP evaluation.

Listing results only show what factories claim to support. It does not prove a mechanism can complete authentication with the peer, credentials, TLS context, and callback handler in use.

## 4. Registered Mechanism Does Not Mean Available Mechanism

IANA maintains a registry of SASL mechanism names and usage statuses. The registry classifies intended usage as COMMON, LIMITED, or OBSOLETE; this is registration and usage-level information, not a certification that a mechanism is secure for every application.

Some common examples in modern systems:

| Mechanism | Role and Selection Policy |
| --- | --- |
| `SCRAM-SHA-256-PLUS` | Preferred when both sides properly support TLS channel binding. |
| `SCRAM-SHA-256` | Good challenge-response choice when no suitable channel-binding variant exists. |
| `GSSAPI` | Suited to Kerberos environments with managed tickets, principals, and realm configuration. |
| `EXTERNAL` | Suited when identity is already authenticated at an outer layer, such as mutual TLS. |
| `OAUTHBEARER` | Used when the protocol and provider support OAuth 2.0 bearer tokens; mandatory to protect tokens with TLS. |
| `PLAIN` | Only consider for compatibility when TLS is authenticated and fully protected; the mechanism itself provides neither encryption nor integrity. |

Some mechanisms to avoid in new designs:

- `DIGEST-MD5` is marked OBSOLETE by the registry.
- `LOGIN` and `XOAUTH2` are not current standard choices in the SASL registry; do not confuse a vendor-defined mechanism name with a standard mechanism.
- `CRAM-MD5` has limited usage and relies on MD5; do not choose it for new systems.
- `NTLM` has narrow compatibility scope and should not be the default for new designs.
- `SPNEGO` and `SPNEGO-PLUS` have MUST NOT be used status in the SASL registry; do not select them as new SASL mechanisms.

This list provides selection guidance. If a legacy protocol or system still requires an unsuitable mechanism, treat it as a time-bounded compatibility exception, isolate its scope, and plan its removal. Do not weaken system-wide policy just to let one legacy peer connect.

## 5. Retrieving the List of Mechanisms Advertised by the Peer

SASL does not define a single universal network command to retrieve the mechanism list across all protocols. The application protocol decides how the server advertises its list; for example, SMTP, IMAP, LDAP, and XMPP have distinct exchange rules.

The client application must:

1. Read the mechanism list from the peer per the protocol.
2. Normalize and validate names according to SASL rules.
3. Remove names not in the local allowlist.
4. Pass the remaining list to the SASL API in the client's preference order.
5. Handle the case where there is no common mechanism.

Do not trust the list advertised by the peer as a security policy. The server might not support strong mechanisms, be misconfigured, or be tampered with by an intermediary if negotiation is unprotected. The client must enforce its own allowlist and policy rather than automatically accepting the weakest mechanism shared by both sides.

### 5.1. Preference Order Belongs to Client Policy

Example allowlist in preference order:

~~~java
String[] localPreference = new String[] {
    "SCRAM-SHA-256-PLUS",
    "SCRAM-SHA-256",
    "GSSAPI",
    "EXTERNAL",
    "OAUTHBEARER"
};
~~~

The list above is only an illustrative policy. The application must omit mechanisms incompatible with the protocol, credentials, providers, or current TLS channel. For example, `EXTERNAL` only makes sense when an outer layer has authenticated the identity; `GSSAPI` requires a Kerberos environment; `OAUTHBEARER` requires tokens and an OAuth-integrated protocol.

Do not add `PLAIN` to a general fallback. If PLAIN must be supported for compatibility, enable it only in a dedicated configuration branch after verifying TLS is active and the server certificate has been checked.

### 5.2. Intersecting Peer List, Allowlist, and Providers

The example below builds a mechanism list in local preference order, keeping only mechanisms simultaneously advertised by the peer and backed by a client factory in the runtime:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Enumeration;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import javax.security.sasl.Sasl;
import javax.security.sasl.SaslClientFactory;

public static String[] selectClientMechanisms(
        String[] peerOffers,
        String[] localPreference,
        Map<String, ?> props) {

    Set<String> peer = new HashSet<String>(
            Arrays.asList(peerOffers));
    Set<String> installed = new HashSet<String>();

    Enumeration<SaslClientFactory> factories =
            Sasl.getSaslClientFactories();
    while (factories.hasMoreElements()) {
        SaslClientFactory factory = factories.nextElement();
        String[] names = factory.getMechanismNames(props);
        installed.addAll(Arrays.asList(names));
    }

    List<String> selected = new ArrayList<String>();
    for (int i = 0; i < localPreference.length; i++) {
        String mechanism = localPreference[i];
        if (peer.contains(mechanism) && installed.contains(mechanism)) {
            selected.add(mechanism);
        }
    }

    return selected.toArray(new String[selected.size()]);
}
~~~

This function only performs a three-way intersection. The allowlist is `localPreference`; `peerOffers` comes from the protocol parser; `installed` is gathered from runtime SASL factories. After selection, the application must still verify specific conditions such as TLS/channel binding, credentials, QOP, and per-mechanism policies.

If the resulting array is empty, no mechanism satisfies all three conditions simultaneously. Reject the connection or require proper peer/provider configuration; do not inject a weak mechanism to make the connection succeed.

## 6. Creating the SASL Client

Main signature:

~~~java
Sasl.createSaslClient(
        String[] mechanisms,
        String authorizationId,
        String protocol,
        String serverName,
        Map<String, ?> props,
        CallbackHandler callbackHandler)
~~~

Example:

~~~java
import java.util.HashMap;
import java.util.Map;
import javax.security.auth.callback.CallbackHandler;
import javax.security.sasl.Sasl;
import javax.security.sasl.SaslClient;
import javax.security.sasl.SaslException;

String[] mechanisms = new String[] {
    "SCRAM-SHA-256-PLUS",
    "SCRAM-SHA-256"
};

Map<String, Object> props = new HashMap<String, Object>();
props.put(Sasl.POLICY_NOPLAINTEXT, "true");
props.put(Sasl.SERVER_AUTH, "true");
props.put(Sasl.QOP, "auth");

CallbackHandler callbackHandler = credentialCallbackHandler;

SaslClient client = Sasl.createSaslClient(
        mechanisms,
        null,               // authorizationId: dùng mặc định theo cơ chế
        "my-protocol",
        "service.example.com",
        props,
        callbackHandler);

if (client == null) {
    throw new SaslException(
            "No installed provider can create an allowed SASL client");
}
~~~

`mechanisms` is the list in the client's preference order, after intersecting server-advertised mechanisms and the allowlist. `protocol` and `serverName` must match the service identifiers required by the protocol; they can affect Kerberos service principals or specific mechanisms.

`authorizationId` is the identity the client wishes to act on behalf of. It differs from the authentication identity verified by the mechanism. Only set this value when the protocol and server allow delegation; do not arbitrarily use it in place of the login username.

`createSaslClient()` can return `null` if no provider can create a client for the supplied mechanism list and properties. This differs from an authentication error: at that point the SASL exchange has not started. Record the requested provider/mechanism and handle fallback strictly within the allowlist without switching to a weaker mechanism.

## 7. Creating the SASL Server

The server should only create mechanisms allowed by deployment policy and chosen by the client during protocol negotiation:

~~~java
Map<String, Object> props = new HashMap<String, Object>();
props.put(Sasl.POLICY_NOPLAINTEXT, "true");
props.put(Sasl.QOP, "auth-conf,auth-int,auth");

SaslServer server = Sasl.createSaslServer(
        selectedMechanism,
        "my-protocol",
        "service.example.com",
        props,
        serverCallbackHandler);

if (server == null) {
    throw new SaslException(
            "No installed provider can create the selected SASL server");
}
~~~

The server must not accept any mechanism merely because a provider has a factory. `selectedMechanism` must be in the server's allowlist, permitted by the protocol, and compliant with TLS/QOP/credential policies. If the client picks a disallowed mechanism, reject authentication.

`createSaslServer()` returns `null` when no provider can create a server for that mechanism and configuration. Distinguish a missing-provider error from a credential error or a challenge-response failure.

## 8. SASL Policy Properties

Standard properties in the `Sasl` class allow requesting specific attributes. Providers may use them when listing mechanisms and creating client/server instances.

| Constant | Policy Meaning |
| --- | --- |
| `Sasl.POLICY_NOPLAINTEXT` | Do not use mechanisms that send plaintext passwords. |
| `Sasl.POLICY_NOACTIVE` | Do not use mechanisms vulnerable to active attacks per SASL policy definitions. |
| `Sasl.POLICY_NODICTIONARY` | Do not use mechanisms vulnerable to dictionary attacks per policy. |
| `Sasl.POLICY_NOANONYMOUS` | Do not permit anonymous mechanisms. |
| `Sasl.POLICY_FORWARD_SECRECY` | Request forward secrecy properties if supported by mechanism/provider. |
| `Sasl.POLICY_PASS_CREDENTIALS` | Request mechanisms capable of passing credentials per the SASL specification. |

Example:

~~~java
Map<String, Object> props = new HashMap<String, Object>();
props.put(Sasl.POLICY_NOPLAINTEXT, "true");
props.put(Sasl.POLICY_NOANONYMOUS, "true");
props.put(Sasl.POLICY_NODICTIONARY, "true");
props.put(Sasl.SERVER_AUTH, "true");
~~~

Policy flags are requirements communicated to the provider/mechanism, not independent checks performed by the application itself. Not every provider supports every property or interprets them identically across mechanisms. Check provider documentation, returned mechanism lists, and actual authentication behavior.

`POLICY_NOPLAINTEXT` does not mean all post-authentication data is encrypted. It relates to how the mechanism handles passwords; post-authentication application data protection is determined by the QOP security layer or TLS.

## 9. QOP: Authentication, Integrity, and Confidentiality

SASL has a Quality of Protection (QOP) property:

| Value | Meaning |
| --- | --- |
| `auth` | Authentication only; SASL provides no integrity/confidentiality layer for subsequent application data. |
| `auth-int` | Provides integrity protection for application data. |
| `auth-conf` | Provides integrity and confidentiality protection for application data. |

The client can pass a preference list:

~~~java
props.put(Sasl.QOP, "auth-conf,auth-int,auth");
~~~

The server also configures its accepted QOP set. Both sides negotiate a common value supported by the mechanism/provider. Upon completion, read the negotiated property:

~~~java
String qop = (String) client.getNegotiatedProperty(Sasl.QOP);
~~~

If the application requires `auth-conf`, do not proceed as if `auth` alone were sufficient when negotiation fails to meet the requirement. Reject the connection or select another mechanism/protection channel per policy.

QOP is a capability of the SASL mechanism. Not every mechanism provides a security layer. For example, OAUTHBEARER and PLAIN do not themselves protect integrity/confidentiality for post-authentication application data; TLS is still needed if channel protection is required.

## 10. TLS, Channel Binding, and Downgrade Prevention

SASL and TLS address different problem layers:

- TLS protects the transport channel, authenticates the server via certificates, and can authenticate the client via certificates.
- SASL authenticates at the application layer and can negotiate a security layer depending on the mechanism.
- Channel binding ties the SASL authentication outcome to the underlying secure channel to reduce the risk of an intermediary decoupling the two security layers.

If the peer advertises its mechanism list over an unprotected channel, an intermediary can strip strong mechanisms and leave only weaker ones. This is a downgrade attack. Policy should:

1. Establish TLS before SASL when supported by the protocol and validate certificates thoroughly.
2. Prefer channel-binding variants such as `SCRAM-SHA-256-PLUS` when both sides implement them properly.
3. Do not silently downgrade to a weak mechanism when the preferred mechanism fails due to authentication or security errors.
4. Protect the mechanism list and negotiation process according to protocol rules.
5. Log reasons for selection/rejection without logging passwords, bearer tokens, or sensitive challenges.

Channel binding must use data from the exact TLS session and the exact binding type specified by the mechanism. Do not fabricate a channel-binding string, reuse values from another connection, or treat the `-PLUS` name alone as proof that binding succeeded.

## 11. Selection Policy by Mechanism Group

### 11.1. SCRAM-SHA-256 and SCRAM-SHA-256-PLUS

SCRAM uses challenge-response and a salted password verifier instead of sending plaintext passwords in the SASL exchange. For new systems, SHA-256 is a more suitable choice than legacy SHA-1 variants.

- Prefer `SCRAM-SHA-256-PLUS` when channel binding is supported and properly configured.
- Use `SCRAM-SHA-256` when PLUS cannot be used yet policy is still met.
- Verify iteration count, salt, and server verifier storage per the RFC.
- Do not silently downgrade to SCRAM-SHA-1 or weaker mechanisms if policy mandates SHA-256.

SCRAM does not itself provide confidentiality for application data after authentication. If payload protection is needed, use TLS or a security layer actually supported by the mechanism.

### 11.2. GSSAPI

`GSSAPI` is typically used with Kerberos in domain/enterprise environments. Choosing it requires:

- A service principal matching the protocol and server name.
- Tickets and credentials managed per Kerberos policy.
- Proper time synchronization, realm, and trust configuration.
- Configuring QOP and verifying the negotiated security layer if wrap/unwrap is used.

Do not select GSSAPI just because it appears in a provider; if the system lacks Kerberos infrastructure or service principals do not match, the mechanism will fail to work.

### 11.3. EXTERNAL

`EXTERNAL` uses an identity already authenticated by an external layer. A common case is TLS mutual authentication, where the client certificate is validated prior to SASL.

SASL EXTERNAL does not itself prove the certificate is valid. The TLS layer must verify the certificate chain, hostname/identity, expiry, revocation policy, and map the certificate to an account per application policy. Do not let the client self-declare an authorization ID and treat it as an authenticated identity.

### 11.4. OAUTHBEARER

`OAUTHBEARER` carries an OAuth 2.0 bearer token over SASL. A bearer token can be used by any party holding it; therefore TLS is mandatory to protect the token in transit.

The application must also:

- Obtain the token from an authorization server via an appropriate flow.
- Validate audience, scope, issuer, expiry, and token privileges on the resource server.
- Never log tokens or challenge contents containing tokens.
- Handle token expiration/revocation per protocol and OAuth policy.

RFC 7628 specifies that OAUTHBEARER does not provide a post-authentication application data security layer. Use TLS or another channel protection mechanism for subsequent exchanges.

### 11.5. PLAIN Only Inside a Protected Channel

SASL PLAIN transmits the authorization identity, authentication identity, and password in a recoverable message. The mechanism itself provides neither encryption nor integrity protection.

Only use PLAIN when:

- TLS is established prior to SASL or an equivalent protection layer exists.
- The client verifies the server's certificate/identity.
- The server does not advertise PLAIN over unprotected connections.
- The application has an explicit compatibility requirement and no better mechanism is available.

Never enable PLAIN over plain TCP connections. Do not treat `POLICY_NOPLAINTEXT` as a substitute for verifying TLS.

## 12. Callbacks and Credential Management

SASL providers use `CallbackHandler` to retrieve information such as username, password, realm, or authorization decisions. Common callbacks:

- `NameCallback`: obtains the authentication name.
- `PasswordCallback`: obtains the password.
- `RealmCallback` and `RealmChoiceCallback`: selects the realm.
- `AuthorizeCallback`: checks whether the authentication identity is allowed to use the requested authorization identity.

Example callback handler that sets a password and clears its copy after the provider retrieves it:

~~~java
import javax.security.auth.callback.Callback;
import javax.security.auth.callback.CallbackHandler;
import javax.security.auth.callback.NameCallback;
import javax.security.auth.callback.PasswordCallback;
import javax.security.auth.callback.UnsupportedCallbackException;
import java.io.IOException;

public final class CredentialHandler implements CallbackHandler {
    private final String userName;
    private final char[] password;

    public CredentialHandler(String userName, char[] password) {
        this.userName = userName;
        this.password = (char[]) password.clone();
    }

    public void handle(Callback[] callbacks)
            throws IOException, UnsupportedCallbackException {
        for (int i = 0; i < callbacks.length; i++) {
            Callback callback = callbacks[i];

            if (callback instanceof NameCallback) {
                ((NameCallback) callback).setName(userName);
            } else if (callback instanceof PasswordCallback) {
                ((PasswordCallback) callback).setPassword(password);
            } else {
                throw new UnsupportedCallbackException(callback);
            }
        }
    }

    public void clear() {
        java.util.Arrays.fill(password, '\u0000');
    }
}
~~~

This condensed example illustrates basic callbacks. Providers may require other callbacks; production handlers must support the exact callback set of the selected mechanism and handle `AuthorizeCallback` per policy. Do not assume every SASL mechanism needs only username/password.

`PasswordCallback` has a `clearPassword()` method. Upon authentication completion or failure, clear passwords inside callbacks and copies still owned by the application. Never write credentials into logs, exception messages, or metric labels.

For OAUTHBEARER, the handler must supply the token per the provider's callback contract; do not pass a bearer token into `PasswordCallback` unless the provider and mechanism explicitly specify doing so.

## 13. SASL Exchange and Client/Server Lifecycle

The SASL API does not transport challenges/responses itself. The application protocol must transfer bytes between both sides:

~~~text
Client                                  Server
  |                                       |
  |---- mechanism / initial response ---->|
  |<------------- challenge --------------|
  |--------------- response ------------->|
  |<------------ challenge/result --------|
  |                                       |
  +---- authentication complete ----------+
~~~

On the client side, `SaslClient.evaluateChallenge(byte[])` takes a challenge and returns a response. On the server side, `SaslServer.evaluateResponse(byte[])` takes a response and may return the next challenge or `null` when no more bytes need to be sent. The application protocol decides packaging, size limits, and completion handling.

When `isComplete()` returns true, negotiated properties such as QOP can be read. If the mechanism provides a security layer, the application calls `wrap()` before sending data and `unwrap()` after receiving data. Do not invoke the security layer before authentication completes.

When finished, call `dispose()` to release client/server state and resources. Closing sockets or TLS connections remains managed separately by the protocol layer.

## 14. Handling Providers and Missing Common Mechanisms

Cases to distinguish:

| Scenario | Meaning | Resolution |
| --- | --- | --- |
| Factory lists no mechanisms | Provider advertises no support under current policy. | Check provider, configuration, and policy; do not assume the mechanism exists. |
| `createSaslClient()` returns `null` | No factory could create a matching client. | Report no common mechanism; retry only within the approved allowlist. |
| `createSaslServer()` returns `null` | Provider could not create a server for the selected mechanism. | Reject the mechanism and inspect server/provider deployment. |
| `SaslException` during creation or exchange | Mechanism, callback, configuration, or protocol exchange error. | Log safe error codes without secrets; close or reset session per protocol. |
| Peer lacks minimum mechanism | Neither side shares a policy-compliant option. | Reject connection; do not downgrade off policy. |

Do not automatically fall back after any `SaslException`. Wrong passwords, failed server authentication, or invalid channel bindings are not reasons to try PLAIN or a weaker mechanism.

## 15. Testing Selection Policies

A test suite should verify both valid selection and rejection behaviors:

| Scenario | Expected Outcome |
| --- | --- |
| Provider supports SCRAM-SHA-256-PLUS and peer advertises it | Select PLUS when TLS channel binding is valid. |
| Peer does not advertise PLUS but has SCRAM-SHA-256 | Select SCRAM-SHA-256 if allowed by policy. |
| Provider lacks mechanisms in the allowlist | No client/server created; report an explicit error. |
| Peer only advertises DIGEST-MD5 | Reject per current policy. |
| Peer only advertises PLAIN over non-TLS TCP | Reject. |
| PLAIN over authenticated TLS enabled for compatibility | Accept only if dedicated policy permits. |
| OAUTHBEARER missing TLS | Reject because the bearer token is unprotected. |
| Invalid server certificate | Abort before SASL or reject connection. |
| QOP requires auth-conf but outcome is only auth | Reject; do not continue as if confidentiality existed. |
| Callback does not support provider-required callback | Fail explicitly; add proper handler rather than ignoring callback. |
| Wrong credentials | Reject; do not fall back to a weaker mechanism. |

Tests must run against the exact JDK, providers, and TLS configuration expected in deployment. Tests relying solely on `getMechanismNames()` are insufficient; run full exchanges between client and server or with a compatible peer.

## 16. Common Pitfalls

| False Assumption | Reality |
| --- | --- |
| Mechanism is in the IANA registry, so the JDK surely supports it. | A provider must implement a factory; check the actual runtime. |
| Provider listing a mechanism means authentication will succeed. | Credentials, callbacks, TLS, server, and peer can still be incompatible. |
| Client should follow the mechanism order sent by the server. | Client applies local preferences and allowlist to prevent downgrade. |
| `POLICY_NOPLAINTEXT` protects all post-authentication data. | It filters mechanisms handling plaintext passwords; QOP/TLS protect payloads. |
| `auth` is equivalent to `auth-int` or `auth-conf`. | `auth` authenticates only; the other two provide integrity or confidentiality per mechanism. |
| SCRAM-SHA-256 encrypts application data itself. | SCRAM authenticates; use TLS or an appropriate security layer for payloads. |
| `-PLUS` is just another name for SCRAM. | The PLUS variant requires properly established channel binding. |
| OAUTHBEARER protects bearer tokens itself. | TLS must be used to protect tokens in transit. |
| PLAIN is safe because it is inside SASL. | PLAIN does not encrypt; only use over a protected and authenticated channel. |
| EXTERNAL verifies certificates itself. | The TLS layer must verify certificates and map identities. |
| Falling back to a weaker mechanism is fine after any error. | Credential, TLS, or binding errors must stop; do not downgrade off policy. |
| One username/password CallbackHandler works for every mechanism. | Providers may require realm, authorization, or other token callbacks. |

## 17. Self-Check Exercises

**Question 1.** Why must factories be checked at runtime instead of looking only at the IANA registry?

**Answer:** The registry records mechanism names and statuses; providers determine whether the runtime actually has an implementation factory to create a client/server.

**Question 2.** What is `Sasl.getSaslClientFactories()` used for?

**Answer:** Listing `SaslClientFactory` instances registered by Java Security providers.

**Question 3.** What does `Sasl.createSaslClient()` returning `null` mean?

**Answer:** No factory could create a client matching the supplied mechanism list and properties.

**Question 4.** Why does a client need its own allowlist rather than accepting the server's mechanism order?

**Answer:** To select only mechanisms approved by local policy and reduce downgrade risk.

**Question 5.** What is the difference between QOP `auth`, `auth-int`, and `auth-conf`?

**Answer:** `auth` authenticates only; `auth-int` adds integrity; `auth-conf` adds integrity and confidentiality for application data.

**Question 6.** When should `SCRAM-SHA-256-PLUS` be preferred?

**Answer:** When both sides support it and TLS channel binding is properly established and verified.

**Question 7.** Why does OAUTHBEARER require TLS?

**Answer:** Bearer tokens can be used by any party obtaining the token; TLS protects tokens during transmission.

**Question 8.** Can PLAIN be used over plain TCP?

**Answer:** No. PLAIN itself provides neither encryption nor integrity protection; consider it only over authenticated TLS or an equivalent protection layer.

## Key Takeaways

SASL mechanisms come from providers, not guaranteed to be available merely because they are standardized. Iterate `SaslClientFactory`/`SaslServerFactory`, inspect mechanism names, intersect peer-advertised lists with the local allowlist and preferences, then create client/server instances via the `Sasl` API. Use policy properties such as `POLICY_NOPLAINTEXT`, require an appropriate QOP, and verify negotiated results. Prefer SCRAM-SHA-256, PLUS variants when channel binding is valid, GSSAPI in Kerberos infrastructure, EXTERNAL when TLS identity is authenticated, and OAUTHBEARER over TLS. Only use PLAIN over a protected channel for controlled compatibility; reject obsolete mechanisms or policy-weakening fallbacks.

### References

- [IANA — SASL Mechanisms Registry](https://www.iana.org/assignments/sasl-mechanisms): mechanism names, intended usage, and registration status.
- [RFC 4422 — SASL Framework](https://www.rfc-editor.org/rfc/rfc4422): SASL architecture, mechanisms, and security layer.
- [RFC 7677 — SCRAM-SHA-256 and SCRAM-SHA-256-PLUS](https://www.rfc-editor.org/rfc/rfc7677): SCRAM SHA-256 and channel binding variants.
- [RFC 9266 — Channel Bindings for TLS](https://www.rfc-editor.org/rfc/rfc9266): updated TLS channel bindings used with authentication mechanisms.
- [RFC 4752 — GSSAPI SASL Mechanism](https://www.rfc-editor.org/rfc/rfc4752): GSS-API/Kerberos integration with SASL.
- [RFC 4616 — PLAIN SASL Mechanism](https://www.rfc-editor.org/rfc/rfc4616): security limitations and data protection layer requirements for PLAIN.
- [RFC 7628 — SASL OAuth Mechanisms](https://www.rfc-editor.org/rfc/rfc7628): OAUTHBEARER and bearer token protection requirements.
- [Java SE API — javax.security.sasl](https://docs.oracle.com/javase/8/docs/api/javax/security/sasl/package-summary.html): SASL factories, client/server, and policy properties in JCA.
