# Distinguishing Authentication ID from Authorization ID

SASL (Simple Authentication and Security Layer) is a framework for negotiating an authentication mechanism between client and server. Within a SASL session, two identities must be distinguished:

- **Authentication identity (authcid):** the identity proven by the SASL mechanism, such as the principal or account that actually supplied the credentials.
- **Authorization identity (authzid):** the identity under whose privileges the connection session requests permission to act.

The two identities may be the same, but do not have to be. A service may authenticate operator Alice and then allow Alice to act on behalf of a service account within a granted scope. The server must check delegation permission before accepting authzid. Sending an authzid from the client does not automatically grant impersonation privileges.

Java has provided the SASL API in `javax.security.sasl` since Java 5, including `SaslClient`, `SaslServer`, `Sasl`, and `AuthorizeCallback`. These APIs remain useful with modern SASL mechanisms supported by providers. You must select a secure mechanism, configure the transport channel, and enforce a separate authorization policy; do not rely on legacy mechanisms merely because they once existed in the JDK.

## 1. Authentication and Authorization Are Two Decisions

Authentication answers the question: **which identity has the peer proven?**

Authorization answers the question: **what is that identity allowed to do, on which resources, and in which context?**

Example:

| Information | Value |
| --- | --- |
| Logged-in user | Alice |
| Authentication identity | `alice@example.test` |
| Requested authorization identity | `billing-service` |
| Server decision | Accept only if Alice is permitted to act on behalf of billing-service |
| Session principal after approval | `billing-service` |

SASL may authenticate Alice successfully while the server still rejects the request to assume the privileges of billing-service. In that case authentication verified the credentials, but the session is not granted the requested authorization identity.

Do not use a "SASL complete" flag as proof that the user holds every permission in the application. Completing SASL only finishes the authentication exchange and protection layer negotiation per the mechanism; business authorization still requires separate verification.

## 2. Authcid and Authzid in SASL

SASL defines two important identifiers:

| Term | Role | Who supplies/verifies |
| --- | --- | --- |
| Authentication identity (authcid) | Identity proven by the authentication mechanism | Determined by mechanism and credential callbacks |
| Authorization identity (authzid) | Identity the client wants the session to act on behalf of | Requested by client; server decides whether to permit |

If the client does not request a separate authzid, the mechanism typically uses authcid as the default authorization identity per mechanism rules. If the client requests a different authzid, the server must check the permission relationship between authcid and authzid.

Examples:

- Authcid is `alice@example.test`.
- Empty authzid: the session usually acts under Alice's identity after server acceptance.
- Authzid is `report-reader`: the server accepts only if Alice is granted permission to act on behalf of report-reader.
- Authzid is `admin`: must not be automatically accepted merely because the client sent that string.

Authzid is a request for a privilege context. It is not a password, secret token, or proof that the sender owns the requested identity.

## 3. Delegation Decision Workflow

A server should process in the following order:

1. Negotiate a mechanism permitted by policy.
2. Complete the SASL exchange and verify the peer's credentials.
3. Obtain the authentication identity determined by the mechanism.
4. Obtain the requested authorization identity.
5. Normalize identifiers according to consistent system rules.
6. Check policy: is authcid allowed to act on behalf of authzid in this service, tenant, and scope?
7. Only upon approval, bind the effective identity to the session's security context.
8. Record an audit event containing both the authenticated identity and the effective authorization identity.

Diagram:

```text
SASL exchange completes
          |
          v
  Authentication identity
          |
          v
  Requested authorization ID
          |
          v
  Authorization policy
       /       \\
    deny       allow
     |           |
 reject       set effective
 session      authorization ID
                 |
                 v
          application session
```

If authorization is denied, do not create an application session with the requested authzid. Do not silently fall back to a default privileged identity; if the mechanism specifies falling back to authcid when authzid is empty, apply that exact rule and record the effective identity.

## 4. Java SASL API

Main components:

| API | Role |
| --- | --- |
| `Sasl` | Creates SASL client/server from mechanism and installed providers |
| `SaslClient` | Client side, processes server challenges and generates responses |
| `SaslServer` | Server side, processes client responses and generates challenges |
| `CallbackHandler` | Supplies credentials or answers mechanism requests |
| `AuthorizeCallback` | Passes authentication ID and authorization ID to server policy |
| `SaslException` | Reports errors during SASL processing |

`Sasl.createSaslClient()` and `Sasl.createSaslServer()` locate a provider capable of creating the requested mechanism. If no suitable provider exists, the factory may return `null`. The application must handle this explicitly; do not silently downgrade to a weaker off-policy mechanism.

The SASL API does not define network framing for every protocol. The integrating application or protocol must specify how challenges/responses are transferred, message lengths, timeouts, and frame ordering.

## 5. Client Requests Authorization Identity

The client passes the authorization ID to `Sasl.createSaslClient()`:

```java
String[] mechanisms = new String[] { "GSSAPI" };
String authorizationId = "report-reader";
String protocol = "my-service";
String serverName = "service.example.test";

Map<String, String> properties =
        new HashMap<String, String>();
properties.put(Sasl.QOP, "auth-conf");

SaslClient client = Sasl.createSaslClient(
        mechanisms,
        authorizationId,
        protocol,
        serverName,
        properties,
        clientCallbackHandler);

if (client == null) {
    throw new SaslException(
            "No SASL provider supports the requested mechanism");
}
```

In the example, the client requests the session use authzid `report-reader`. The server still has to authenticate credentials and decide whether that authcid is permitted to act on behalf of report-reader.

`clientCallbackHandler` handles callbacks needed by the mechanism, such as credentials or realm information. With GSSAPI, the identity typically relies on Kerberos credentials/cache and principal configuration; exact behavior depends on the provider.

Do not take an authzid from a request field and trust that it has been granted permission. It is untrusted input that must be checked by the server.

## 6. Server Creates the SASL Mechanism

The server creates `SaslServer` with the mechanism, service name, server name, and callback handler:

```java
String mechanism = "GSSAPI";
String protocol = "my-service";
String serverName = "service.example.test";

Map<String, String> properties =
        new HashMap<String, String>();
properties.put(Sasl.QOP, "auth-conf");

SaslServer server = Sasl.createSaslServer(
        mechanism,
        protocol,
        serverName,
        properties,
        serverCallbackHandler);

if (server == null) {
    throw new SaslException(
            "No SASL server provider for " + mechanism);
}
```

`protocol` is the service name in the SASL context; `serverName` identifies the target server per the mechanism. Values must match the client and the corresponding Kerberos/TLS/protocol configuration.

The server callback handler may receive credential callbacks or authorization callbacks. Do not log passwords, keytabs, tokens, or credential contents.

## 7. AuthorizeCallback Decides Delegation Permission

`AuthorizeCallback` carries two values:

- `getAuthenticationID()`: the identity the mechanism just authenticated.
- `getAuthorizationID()`: the identity the client requests the session to represent.

The server returns its decision via `setAuthorized(boolean)`. If accepted, call `setAuthorizedID(String)` to set the canonicalized effective identity:

```java
final AuthorizationPolicy policy =
        applicationAuthorizationPolicy;

CallbackHandler authorizationHandler =
        new CallbackHandler() {
    public void handle(Callback[] callbacks)
            throws IOException, UnsupportedCallbackException {
        for (int i = 0; i < callbacks.length; i++) {
            if (callbacks[i] instanceof AuthorizeCallback) {
                AuthorizeCallback callback =
                        (AuthorizeCallback) callbacks[i];

                String authenticationId =
                        callback.getAuthenticationID();
                String requestedAuthorizationId =
                        callback.getAuthorizationID();

                String effectiveId =
                        requestedAuthorizationId == null
                        || requestedAuthorizationId.length() == 0
                        ? authenticationId
                        : requestedAuthorizationId;

                boolean allowed = policy.canActAs(
                        authenticationId, effectiveId);

                callback.setAuthorized(allowed);
                if (allowed) {
                    callback.setAuthorizedID(effectiveId);
                }
            } else {
                throw new UnsupportedCallbackException(callbacks[i]);
            }
        }
    }
};
```

`AuthorizationPolicy` is an application business interface, not a JDK class. Example:

```java
public interface AuthorizationPolicy {
    boolean canActAs(
            String authenticationId,
            String authorizationId);
}
```

The callback snippet above only illustrates `AuthorizeCallback` handling. A real callback handler must also handle credential callbacks required by the active mechanism, or delegate them to a dedicated credential handler. Unsupported callbacks must be explicitly rejected.

Policies should deny by default. Do not use rules like "allow if authzid is non-empty," do not check via loose string prefix matching, and do not allow every principal in the same realm to impersonate any service account.

## 8. Using the Authorization ID After SASL Completes

The server retrieves the authorization ID only after the SASL exchange completes:

```java
byte[] challenge = server.evaluateResponse(clientResponse);

if (server.isComplete()) {
    String effectiveAuthorizationId =
            server.getAuthorizationID();

    establishApplicationSession(effectiveAuthorizationId);
}
```

In an actual loop, the server sends `challenge` to the client per protocol framing, receives the next response, and calls `evaluateResponse()` until `isComplete()` returns true. Some mechanisms complete after one response; others require multiple challenge/response rounds.

Do not call `getAuthorizationID()` before `isComplete()`. If authorization is denied, the mechanism must fail or the server must refuse to create a session per provider semantics.

`SaslServer.getAuthorizationID()` returns the identity verified by the mechanism and accepted by the authorization callback. The application should use this effective value as the session's principal, while keeping authcid separately for auditing and tracing.

## 9. Challenge-Response and Client State

The client handles challenges via `evaluateChallenge()`:

```java
byte[] response = new byte[0];

if (client.hasInitialResponse()) {
    response = client.evaluateChallenge(new byte[0]);
}

// Gửi response qua protocol framing của ứng dụng.
// Khi nhận challenge tiếp theo:
byte[] nextResponse = client.evaluateChallenge(serverChallenge);

if (client.isComplete()) {
    Object negotiatedQop =
            client.getNegotiatedProperty(Sasl.QOP);
}
```

The code only illustrates the SASL API; the network protocol must specify when to send an initial response, how to represent an empty response, and how to handle null challenges/responses. Do not add an empty frame unless the specific protocol requires it.

The client must also inspect the negotiated mechanism and protection properties after completion. Do not infer that the server granted all application privileges just because the client reports `isComplete()`.

## 10. QOP: Authentication, Integrity, and Confidentiality

SASL can negotiate Quality of Protection (QOP):

| QOP | Meaning |
| --- | --- |
| `auth` | Authentication; provides no SASL integrity/confidentiality layer for post-handshake data |
| `auth-int` | Authentication and integrity protection for post-handshake data |
| `auth-conf` | Authentication, integrity, and confidentiality protection for post-handshake data |

The `Sasl.QOP` property can take a list of permitted values, such as `auth-conf,auth-int`. Both sides must negotiate a common value per policy. Upon completion, check `getNegotiatedProperty(Sasl.QOP)` instead of assuming the provider picked the desired level.

When the mechanism negotiates a security layer, application data must pass through `SaslClient.wrap()/unwrap()` or `SaslServer.wrap()/unwrap()` correspondingly. If QOP is only `auth`, post-SASL data is neither encrypted nor integrity-protected by SASL.

TLS may still be necessary to protect the entire transport, authenticate the server, and protect metadata. Do not confuse QOP auth with encryption. If using TLS and a SASL security layer simultaneously, clearly define which layer is responsible for confidentiality/integrity and verify configuration on both endpoints.

## 11. Selecting an Appropriate Mechanism

SASL is a framework; security depends on the mechanism, provider, credentials, and configuration:

| Mechanism | Usage | Notes |
| --- | --- | --- |
| GSSAPI | Kerberos-based authentication, commonly used in enterprise environments | Requires correct principal, ticket, and realm/service configuration |
| SCRAM-SHA-256 | Challenge-response based on salted password verifier | Choose a supporting provider; use current SHA-256 profile and store verifiers properly |
| EXTERNAL | Relies on an identity established by an outer protection layer, typically a TLS client certificate | Must verify certificate chain, hostname/identity mapping, and revocation per policy |
| OAUTHBEARER | Uses a bearer token in ecosystems supporting the mechanism | Verify issuer, audience, expiry, scope, and token status |
| PLAIN | Sends authcid/password in SASL PLAIN format | Only use over a protected channel such as TLS; never use over unencrypted connections |

Actual available mechanisms depend on installed providers and the integrated protocol. `Sasl.createSaslClient()` or `createSaslServer()` does not guarantee every JDK includes SCRAM-SHA-256 or OAUTHBEARER. Check providers and deployed versions.

Avoid legacy or weak mechanisms such as CRAM-MD5 and DIGEST-MD5 in new systems. Do not enable anonymous or passwordless mechanisms if the application requires user identification. Never automatically fall back from a strong mechanism to PLAIN or a weaker mechanism when negotiation fails.

## 12. SASL PLAIN and Transport Protection

SASL PLAIN has a logical payload of three fields separated by NUL bytes:

```text
authorization-id NUL authentication-id NUL password
```

It does not encrypt the password itself. If PLAIN is used, the channel must be protected by TLS that properly authenticates the server and has a valid certificate configuration. Never write payloads or passwords to logs, traces, or exceptions.

Even when TLS is enabled, hostname and certificate chain verification must still be performed. If the client connects to a spoofed server, TLS does not protect credentials from that spoofed endpoint.

With password-based mechanisms, use credential callbacks and a secure secret store. Avoid storing plaintext passwords; verifier storage must match the specific mechanism. Do not use fast general-purpose hashes as password storage.

## 13. Delegation Privileges and Preventing Confused Deputy

Delegation creates confused deputy risks: a service with broad privileges gets exploited by a user to act on behalf of another principal.

Policy should check at minimum:

- Is the authenticated authcid permitted to act on behalf of authzid?
- Is the delegation scope the entire service or only a subset of operations?
- Are permissions restricted by tenant, resource, expiration, or request context?
- Is the target identity locked, revoked, or disabled?
- Is separate approval required for admin privileges or sensitive operations?

For example, Alice being allowed to act on behalf of `report-reader` to read reports in tenant A does not mean Alice is allowed to act on behalf of `billing-admin` or access tenant B.

Do not treat the client-requested authzid directly as a role. Map the identity to an internal principal, then apply authorization policy for every operation and resource.

## 14. Canonicalization and Audit Identity

Two identity strings may look similar yet differ in letter case, Unicode normalization, realm, alias, or domain. Comparison policies must be consistent:

- Define a canonical format for principals.
- Specify realm/domain and case-sensitivity rules.
- Resolve aliases against a trusted directory or identity provider.
- Do not strip realm or tenant parts if they carry security significance.
- Do not normalize strings in a way that merges two distinct principals into one.

Audit events should retain at minimum:

| Field | Purpose |
| --- | --- |
| Authenticated identity | Who proved their credentials |
| Requested authorization identity | Who the client requested to act on behalf of |
| Effective authorization identity | Under which identity the session was actually granted |
| SASL mechanism | Negotiated mechanism |
| QOP | Negotiated data protection level |
| Service/server identity | Target service |
| Decision and reason code | Accept/deny and reason |
| Timestamp and connection/request ID | Event tracing |

Never log passwords, raw tokens, keytabs, secret challenges, or payloads containing credentials. Logs must be protected from tampering and access-restricted.

## 15. Lifecycle, Errors, and Concurrency

`SaslClient` and `SaslServer` are stateful objects for a single session. Do not share one instance across multiple connections or concurrent processing threads.

Practices:

- Create separate SASL client/server instances for each connection.
- Limit challenge-response rounds, token sizes, and handshake duration.
- Handle `SaslException` as an authentication/protocol failure; do not continue an incomplete session.
- Close or dispose SASL state along the connection lifecycle via `dispose()` upon completion.
- Transition to the application protocol only after the exchange completes and authorization is accepted.
- If a SASL security layer is negotiated, apply wrap/unwrap to every message within the protection scope.
- Do not call wrap/unwrap after dispose or while the session is incomplete.

Providers may throw different exceptions depending on the mechanism. Handle errors per policy, return sufficiently generic external messages, and keep technical details in protected logs.

## 16. Common Pitfalls

| Pitfall | Consequence | Resolution |
| --- | --- | --- |
| Using authcid as application privileges without policy checks | Authentication confused with authorization | Separate authenticated principal and effective principal |
| Trusting client-sent authzid | Users can request acting as privileged accounts | Use AuthorizeCallback and deny by default |
| Allowing any authcid to act as any authzid | Creates impersonation/confused deputy paths | Policy scoped by principal, service, tenant, and scope |
| Calling getAuthorizationID() before complete | Session has no effective identity yet | Only read after isComplete() |
| Logging only authzid in audits | Loses track of who actually logged in | Log both authenticated ID and effective authorization ID |
| Using PLAIN without TLS | Passwords readable on the wire | Only use PLAIN over authenticated TLS |
| Thinking QOP auth encrypts | Post-SASL data may be unprotected | Check negotiated QOP; use TLS or auth-int/auth-conf per policy |
| Not checking provider-supported mechanisms | Factory may return null or mechanism is unimplemented | Check providers and fail if no permitted mechanism exists |
| Falling back to weak mechanisms | Downgrade attack or policy bypass | Accept only the configured mechanism list |
| Sharing SaslServer across connections | Mixes challenge state and identities | Create a separate instance per connection |
| Not canonicalizing identities | Policy bypass due to differing aliases/case/realms | Normalize per directory and realm rules |
| Treating SASL authorization as permission for all operations | Valid principal may exceed resource privileges | Check authorization per operation/resource |
| Logging credentials or tokens | Leaks authentication secrets | Redact secrets, restrict and protect audit logs |

## 17. Practice Exercises

### Exercise 1 — Distinguishing authcid and authzid

Alice authenticates successfully yet requests authzid `billing-admin`. What roles do these two values play?

**Answer:** authcid is Alice's proven identity; authzid is the identity the session requests to act on behalf of. The server must check whether Alice has permission to represent billing-admin.

### Exercise 2 — AuthorizeCallback

Which callback passes authcid and authzid to server policy?

**Answer:** `AuthorizeCallback`; read via `getAuthenticationID()` and `getAuthorizationID()`, return the result via `setAuthorized()`.

### Exercise 3 — Effective Identity

When should the server call `SaslServer.getAuthorizationID()`?

**Answer:** After `server.isComplete()` returns true and authorization has been accepted by the mechanism/callback.

### Exercise 4 — Deny by Default

Policy finds no relationship between authcid and authzid. Should it accept or reject?

**Answer:** Reject. Only grant delegation privilege when an explicit grant exists.

### Exercise 5 — QOP

How do `auth`, `auth-int`, and `auth-conf` differ?

**Answer:** auth authenticates only; auth-int adds integrity; auth-conf adds integrity and confidentiality for the SASL security layer.

### Exercise 6 — PLAIN

Does SASL PLAIN encrypt passwords itself?

**Answer:** No. Use only over server-authenticated TLS or an equivalent protected channel.

### Exercise 7 — Mechanism Providers

The application requests SCRAM-SHA-256, but the factory returns null. Should it automatically fall back to CRAM-MD5?

**Answer:** No. Report that no provider supports policy-allowed mechanisms and install an appropriate provider.

### Exercise 8 — Audit

Which identities should a service-account delegation session record?

**Answer:** The actor's authenticated identity, the requested authorization identity, and the effective authorization identity once approved by policy.

## Key Takeaways

- Authcid answers who authenticated; authzid answers which identity the session requests to act under.
- Successful authentication does not mean authorization was accepted.
- Client-sent authzid is an untrusted request until verified by the server.
- `AuthorizeCallback` is the integration point for authcid → authzid policy in Java SASL.
- Only use `SaslServer.getAuthorizationID()` after the exchange completes; use the effective identity for the session and keep authcid for auditing.
- Java has had `javax.security.sasl` since Java 5; actual providers/mechanisms depend on the runtime and installed libraries.
- Prefer current mechanisms such as GSSAPI, SCRAM-SHA-256, EXTERNAL, or OAUTHBEARER when supported by the ecosystem; PLAIN only over protected channels.
- QOP auth does not encrypt data; verify negotiated QOP and use TLS/an appropriate security layer.
- Delegation must have explicit scope, tenant, resource, and expiration boundaries; deny by default to prevent confused deputy.
- Audit authenticated identity, requested authzid, and effective authzid; never log credentials or tokens.
