# Simple Authentication and Bearer Token Authentication Metadata

RSocket carries authentication information in the metadata of `SETUP` or in the metadata of an individual request. Spring Security integrates these metadata extensions with its reactive authentication mechanism to convert credentials into an `Authentication`, then applies authorization rules to routes and interactions.

Two common approaches are Simple Authentication and Bearer Token Authentication. Simple Authentication sends a username/password in RSocket's standard metadata format. Bearer Token sends an access token, typically a JWT, so the server can verify the signature and claims before building a principal. Both use RSocket's authentication MIME type and can be sent at connection setup or per request.

## 1. Authentication Metadata in RSocket

RSocket separates data and metadata in every payload. Data typically holds business content; metadata holds control or contextual information such as routing, tracing, and authentication.

Authentication metadata is identified by a standard MIME type:

<code>message/x.rsocket.authentication.v0</code>

In Java, this MIME type can be obtained via <code>WellKnownMimeType.MESSAGE_RSOCKET_AUTHENTICATION</code>. Do not invent a similar MIME type or use old deprecated constants.

Authentication metadata can be sent at two points:

| Timing | How It Is Sent | Suitable Use Case |
| --- | --- | --- |
| When opening connection | <code>setupMetadata(...)</code> | One connection bound to a single user or service identity. |
| Inside each request | <code>metadata(...)</code> on request spec | One connection shared across multiple users or principals. |
| Both points | Service credentials in SETUP and user credentials per request | Server needs to authenticate the connecting application and end user separately. |

If authenticating at SETUP, the identity is attached to the connection and can be reused for subsequent requests on that connection. If a connection is shared among multiple users, sending credentials per request lets the server identify the right principal for each operation.

~~~text
Authentication at SETUP
Client -- SETUP + authentication metadata --> Server
Client -- request A -----------------------> Server (connection principal)
Client -- request B -----------------------> Server (connection principal)

Authentication at request
Client -- SETUP ---------------------------> Server
Client -- request A + user A token --------> Server (principal A)
Client -- request B + user B token --------> Server (principal B)
~~~

Authentication and authorization are two distinct steps:

- Authentication verifies credentials and determines who the principal is.
- Authorization checks whether the principal has permission to execute the requested route or operation.

A valid token does not mean the user is allowed to invoke every route.

## 2. Comparing Simple Authentication and Bearer Token

| Criterion | Simple Authentication | Bearer Token |
| --- | --- | --- |
| Credentials | Username and password | Access token, typically JWT |
| Java Metadata | <code>UsernamePasswordMetadata</code> | <code>BearerTokenMetadata</code> |
| Client Encoder | <code>SimpleAuthenticationEncoder</code> | <code>BearerTokenAuthenticationEncoder</code> |
| Server Auth | <code>simpleAuthentication(...)</code> | <code>jwt(...)</code> |
| Verification Source | <code>ReactiveUserDetailsService</code> or <code>ReactiveAuthenticationManager</code> | <code>ReactiveJwtDecoder</code> and validators |
| Suitable Use Case | Internal systems, demos, or account-based client logins | OAuth 2.0/OIDC integration, service-to-service, or clients with access tokens |

Simple Authentication is RSocket's own authentication extension, not HTTP Basic Authentication. RSocket Basic Authentication was an older draft replaced by Simple Authentication and kept only for backward compatibility. The legacy <code>basicAuthentication(...)</code>, <code>BasicAuthenticationEncoder</code> APIs and old Basic MIME type are deprecated. For new projects, use Simple Authentication.

## 3. Simple Authentication Metadata Extension

Simple Authentication carries a username and password in a single metadata entry. The wire format consists of a one-byte username length, UTF-8 bytes of the username, followed by UTF-8 bytes of the password.

Spring Security provides two main types:

- <code>UsernamePasswordMetadata</code> holds the username and password on the client side.
- <code>SimpleAuthenticationEncoder</code> encodes this object into metadata per the standard extension.

The MIME type used for the authentication entry is <code>message/x.rsocket.authentication.v0</code>.

Example creating credentials:

~~~java
UsernamePasswordMetadata credentials =
    new UsernamePasswordMetadata(username, password);

MimeType authenticationMimeType = MimeTypeUtils.parseMimeType(
    WellKnownMimeType.MESSAGE_RSOCKET_AUTHENTICATION.getString()
);
~~~

Do not manually concatenate `username:password`, do not Base64-encode credentials like HTTP Basic, and do not use <code>UsernamePasswordMetadata.BASIC_AUTHENTICATION_MIME_TYPE</code>. Let Spring Security's encoder produce the proper metadata format.

### 3.1. Configuring Simple Authentication on the Server

Add the Spring Security RSocket and messaging dependencies alongside the RSocket and Security starters. When using Spring Boot dependency management, there is no need to specify versions for individual artifacts.

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-rsocket</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-security</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.security</groupId>
        <artifactId>spring-security-rsocket</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.security</groupId>
        <artifactId>spring-security-messaging</artifactId>
    </dependency>
</dependencies>
~~~

Declare <code>@EnableRSocketSecurity</code> and create a <code>PayloadSocketAcceptorInterceptor</code>:

~~~java
@Configuration
@EnableRSocketSecurity
public class RSocketSecurityConfig {

    @Bean
    PayloadSocketAcceptorInterceptor rsocketInterceptor(
            RSocketSecurity rsocket) {

        rsocket
            .simpleAuthentication(Customizer.withDefaults())
            .authorizePayload(authorize -> authorize
                .setup().authenticated()
                .anyRequest().authenticated()
                .anyExchange().permitAll()
            );

        return rsocket.build();
    }
}
~~~

<code>simpleAuthentication(...)</code> registers the authentication metadata converter so Spring Security reads <code>UsernamePasswordMetadata</code> and authenticates credentials. The <code>setup().authenticated()</code> rule requires a valid identity immediately when opening the connection; <code>anyRequest().authenticated()</code> requires requests with metadata to have an authenticated principal.

<code>anyExchange().permitAll()</code> in the example allows exchanges that do not match the preceding rules. If the application needs a stricter default policy, replace it with an appropriate rule and check SETUP, requests, and subsequent request-channel payloads. Rules are evaluated in order; the first matching rule applies.

Spring Boot can automatically attach <code>SecuritySocketAcceptorInterceptor</code> to the RSocket server when the matching integration dependencies are on the classpath. Without Boot auto-configuration, register the interceptor with an <code>RSocketServerCustomizer</code> so it actively handles incoming connections.

### 3.2. User Store and PasswordEncoder

In small examples, <code>MapReactiveUserDetailsService</code> can be used. Stored passwords must be hashed with a <code>PasswordEncoder</code>; never store raw passwords in databases or configuration files.

~~~java
@Bean
PasswordEncoder passwordEncoder() {
    return PasswordEncoderFactories.createDelegatingPasswordEncoder();
}

@Bean
MapReactiveUserDetailsService userDetailsService(
        PasswordEncoder passwordEncoder) {

    UserDetails user = User.withUsername("rsocket-client")
        .password(passwordEncoder.encode(passwordFromSecretStore))
        .roles("USER")
        .build();

    return new MapReactiveUserDetailsService(user);
}
~~~

<code>passwordFromSecretStore</code> represents a password retrieved from a secret store or secure configuration. This configuration illustrates a single account. In production, use a real reactive user store, manage account lifecycle, account locking, password changes, and credential policies per system requirements. Never use <code>User.withDefaultPasswordEncoder()</code> in production applications.

<code>PasswordEncoder</code> protects stored passwords. It does not encrypt passwords in transit over the network; the transport still requires TLS.

### 3.3. Sending Username/Password in SETUP

The client must register <code>SimpleAuthenticationEncoder</code> in <code>RSocketStrategies</code>. If the application already uses JSON or CBOR codecs, add the authentication encoder to the same strategies instance so business codecs are not lost.

~~~java
RSocketStrategies strategies = RSocketStrategies.builder()
    .encoders(encoders -> {
        encoders.add(new Jackson2JsonEncoder());
        encoders.add(new SimpleAuthenticationEncoder());
    })
    .decoders(decoders -> {
        decoders.add(new Jackson2JsonDecoder());
    })
    .build();

MimeType authenticationMimeType = MimeTypeUtils.parseMimeType(
    WellKnownMimeType.MESSAGE_RSOCKET_AUTHENTICATION.getString()
);

UsernamePasswordMetadata credentials =
    new UsernamePasswordMetadata(username, password);

Mono<RSocketRequester> requester = RSocketRequester.builder()
    .setupMetadata(credentials, authenticationMimeType)
    .rsocketStrategies(strategies)
    .connectTcp("localhost", 7000);
~~~

When the client connects, credentials are sent in SETUP. The server authenticates before accepting the connection per configured rules. If credentials are wrong or the account is invalid, setup can be rejected.

For WebSocket, replace the TCP transport with the corresponding WebSocket endpoint. Simple Authentication metadata encoding does not vary by transport; production links still require TLS, typically <code>wss://</code> for WebSocket.

### 3.4. Sending Username/Password Per Request

If an RSocket connection is shared across multiple users, do not authenticate a single user at SETUP and share that principal for everyone. Instead, send credentials in each request's metadata:

~~~java
Mono<OrderView> result = requester
    .route("orders.find")
    .metadata(credentials, authenticationMimeType)
    .data(new OrderQuery("ORD-2026-018"))
    .retrieveMono(OrderView.class);
~~~

The server uses the same <code>simpleAuthentication(...)</code> to decode authentication metadata on the request. Each request can be authenticated for its respective user.

With this approach, the server policy must allow unauthenticated SETUP via <code>setup().permitAll()</code> while still requiring <code>anyRequest().authenticated()</code>. The request-level configuration pattern in section 7 applies to both Simple Authentication and Bearer Token.

Sending username/password on every request increases credential transmission frequency and demands strict transport protection. For systems with an authorization server, access tokens are usually better suited for shared-connection models.

## 4. Bearer Token Authentication Metadata Extension

Bearer tokens allow clients to prove access rights using an access token issued by an authorization server. In Spring Security RSocket, configuring <code>.jwt(...)</code> enables JWT verification and uses token claims/authorities for authorization.

Common Java types:

- <code>BearerTokenMetadata</code> holds the string token.
- <code>BearerTokenAuthenticationEncoder</code> encodes the token into bearer authentication metadata.
- <code>ReactiveJwtDecoder</code> verifies and decodes JWTs on the server.

The standard MIME type remains <code>message/x.rsocket.authentication.v0</code>, obtained from <code>WellKnownMimeType.MESSAGE_RSOCKET_AUTHENTICATION</code>. Do not use <code>BearerTokenMetadata.BEARER_AUTHENTICATION_MIME_TYPE</code> because that constant is deprecated.

The token passed to <code>BearerTokenMetadata</code> is the raw access token value, without adding a <code>Bearer </code> prefix. The encoder is responsible for formatting the metadata per the extension.

## 5. Configuring JWT on the Server

To verify JWTs with Spring Security, add the OAuth 2.0 Resource Server starter:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
~~~

Declare a <code>ReactiveJwtDecoder</code> pointing to the authorization server's issuer:

~~~java
@Bean
ReactiveJwtDecoder jwtDecoder() {
    return ReactiveJwtDecoders.fromIssuerLocation(
        "https://identity.example.com/issuer"
    );
}
~~~

Replace the illustrative URL with the real issuer URI. Spring Security uses issuer metadata to discover verification keys and build the appropriate decoder. If OIDC discovery is not used, configure the decoder using a public key or custom verification mechanism.

Enable JWT authentication in RSocket Security:

~~~java
@Configuration
@EnableRSocketSecurity
public class RSocketJwtSecurityConfig {

    @Bean
    PayloadSocketAcceptorInterceptor rsocketInterceptor(
            RSocketSecurity rsocket) {

        rsocket
            .jwt(Customizer.withDefaults())
            .authorizePayload(authorize -> authorize
                .setup().permitAll()
                .anyRequest().authenticated()
                .anyExchange().permitAll()
            );

        return rsocket.build();
    }
}
~~~

This example allows unauthenticated SETUP and requires requests carrying metadata to be authenticated with a bearer token. To authenticate immediately upon connection creation, replace <code>setup().permitAll()</code> with <code>setup().authenticated()</code> and send the token in SETUP.

<code>jwt(Customizer.withDefaults())</code> automatically configures the converter to read bearer authentication metadata and use the <code>ReactiveJwtDecoder</code> present in the application context. Without an appropriate decoder, JWT configuration cannot verify tokens.

The <code>.jwt(...)</code> DSL focuses on JWTs. If the authorization server issues opaque access tokens, use an introspection mechanism or a custom <code>ReactiveAuthenticationManager</code> instead of trying to decode them with <code>ReactiveJwtDecoder</code>.

## 6. Sending a Bearer Token from the Client

The client must register <code>BearerTokenAuthenticationEncoder</code> in <code>RSocketStrategies</code>:

~~~java
RSocketStrategies strategies = RSocketStrategies.builder()
    .encoders(encoders -> {
        encoders.add(new Jackson2JsonEncoder());
        encoders.add(new BearerTokenAuthenticationEncoder());
    })
    .decoders(decoders -> {
        decoders.add(new Jackson2JsonDecoder());
    })
    .build();

MimeType authenticationMimeType = MimeTypeUtils.parseMimeType(
    WellKnownMimeType.MESSAGE_RSOCKET_AUTHENTICATION.getString()
);

BearerTokenMetadata token = new BearerTokenMetadata(accessToken);

Mono<RSocketRequester> requester = RSocketRequester.builder()
    .setupMetadata(token, authenticationMimeType)
    .rsocketStrategies(strategies)
    .connectTcp("localhost", 7000);
~~~

This example sends the token directly in SETUP. Obtain the token from the application's login flow or OAuth 2.0 client; never hardcode tokens in source code.

To send the token per request:

~~~java
Mono<OrderView> order = requester
    .route("orders.find")
    .metadata(
        new BearerTokenMetadata(accessToken),
        authenticationMimeType
    )
    .data(new OrderQuery("ORD-2026-018"))
    .retrieveMono(OrderView.class);
~~~

<code>BearerTokenAuthenticationEncoder</code> must be in the requester's strategies so Spring writes the token in the bearer extension format. Passing a plain <code>String</code> without the proper encoder/metadata format may prevent the server from recognizing the token.

## 7. Choosing Authentication at SETUP vs. Per Request

Choosing when to authenticate depends on how the application uses connections:

| Model | Authentication Approach | Benefits | Considerations |
| --- | --- | --- | --- |
| Dedicated mobile client | Token or credentials at SETUP | Single authentication for the user's connection | When switching users or credentials, connection lifecycle must be managed. |
| Backend sharing one connection | Token on every request | Each request carries the end user's principal | Client must attach the correct token on every request. |
| Service identity + user identity | Service credentials at SETUP, user token on request | Separates service connection permission from user operation permission | Authorization rules needed for both layers. |

Spring Security supports authenticating at SETUP, at request time, or both. For example, a connection may only be opened by a service holding the <code>SETUP</code> authority, while each end user is authenticated separately on requests. That way, end users do not need permission to open new connections.

### Rules for SETUP and Requests

If authenticating at SETUP:

~~~java
.authorizePayload(authorize -> authorize
    .setup().authenticated()
    .anyRequest().authenticated()
    .anyExchange().permitAll()
)
~~~

If authenticating per request and allowing connection creation first:

~~~java
.authorizePayload(authorize -> authorize
    .setup().permitAll()
    .anyRequest().authenticated()
    .anyExchange().permitAll()
)
~~~

<code>anyRequest()</code> matches request exchanges; <code>anyExchange()</code> is the fallback rule for remaining exchanges. Therefore, understand which payloads carry metadata and the rule evaluation order. With request-channel, the first request opens the interaction and subsequent payloads may not carry separate authentication metadata; if each element needs independent permission decisions, add business-layer permission checks per element.

## 8. Route and Authority Authorization

After successful authentication, Spring Security places the principal and authorities into the exchange's security context. <code>authorizePayload</code> restricts access by route, role, or authority.

Example:

~~~java
@Bean
PayloadSocketAcceptorInterceptor rsocketInterceptor(
        RSocketSecurity rsocket) {

    rsocket
        .jwt(Customizer.withDefaults())
        .authorizePayload(authorize -> authorize
            .setup().authenticated()
            .route("admin.users.delete").hasRole("ADMIN")
            .route("orders.read").hasAuthority("SCOPE_orders.read")
            .route("orders.write").hasAuthority("SCOPE_orders.write")
            .anyRequest().authenticated()
            .anyExchange().permitAll()
        );

    return rsocket.build();
}
~~~

Specific routes must be placed before <code>anyRequest()</code> because rules are evaluated in order and only the first matching rule executes. <code>hasRole("ADMIN")</code> checks the <code>ROLE_ADMIN</code> authority; <code>hasAuthority("SCOPE_orders.read")</code> matches the exact authority string.

With a JWT resource server, Spring Security maps claim scopes into <code>SCOPE_</code>-prefixed authorities by default. If the authorization server uses custom claims or role conventions, configure a JWT authentication converter to map claims to authorities per the application contract.

Do not rely solely on routes to decide data access rights. For example, route <code>orders.read</code> may be legitimately invoked, yet the service must still verify whether the user is allowed to view that specific <code>orderId</code> and whether the order belongs to the corresponding tenant.

## 9. Verifying and Validating JWTs

A JWT typically has three Base64URL-encoded parts: header, payload, and signature. The signature enables the server to verify the token was issued by a trusted issuer and has not been altered. JWS-signed JWTs do not encrypt the payload; anyone holding the token can read its claims.

Important properties to verify:

| Property | Purpose |
| --- | --- |
| Signature | Verify the token was signed by a trusted key. |
| <code>iss</code> | Verify the issuer matches the authorization server. |
| <code>exp</code> | Reject expired tokens. |
| <code>nbf</code> | Do not accept tokens before their valid-from timestamp. |
| <code>aud</code> | Verify the token was issued for the current resource server. |
| <code>scope</code> or role claims | Map permissions for authorization. |

<code>ReactiveJwtDecoders.fromIssuerLocation(...)</code> is a convenient factory for issuers with discovery metadata. If the system requires a specific audience, add an <code>aud</code> validator rather than assuming checking signature and issuer alone is sufficient.

Never put passwords, secrets, or sensitive data in the JWT payload. Avoid writing tokens into logs, traces, exception messages, or metric labels.

## 10. Access Token and Connection Lifecycle

Bearer tokens expire and can be revoked. Applications must coordinate token lifecycles with RSocket connection lifecycles:

1. The client obtains an access token from the authorization server via the appropriate OAuth 2.0/OIDC flow.
2. The client sends the token in SETUP or per-request metadata.
3. The server verifies the token and enforces authorization.
4. When the token nears expiration, the client fetches a new token per the configured OAuth flow.
5. With per-request authentication, the client uses the new token on subsequent requests.
6. With SETUP authentication, the application needs a policy to refresh or re-establish the connection when identity/credentials must be re-verified.

Do not send refresh tokens in RSocket metadata as access tokens. Refresh tokens should only be used with the authorization server in the designed flow. Access tokens are bearer credentials: anyone obtaining a token can attempt to use it during its validity window.

For systems needing immediate permission revocation, do not rely solely on JWT expiration. Short token lifetimes, introspection, or appropriate revocation/denylist mechanisms may be required depending on the security model.

## 11. Protecting Credentials on the Transport

Simple Authentication sends username and password in metadata in protocol format; the extension itself does not encrypt credentials. Bearer tokens are also bearer credentials and can be replayed if exposed.

Therefore:

- Use TLS for TCP and WSS for WebSocket in production environments.
- Do not treat Base64, metadata encoding, or JWT signatures as transport encryption.
- Never log usernames/passwords, access tokens, or refresh tokens.
- Never place credentials in routes, business data, or query parameters.
- Store passwords using dedicated password hashes like BCrypt or Argon2 via <code>PasswordEncoder</code>.
- Issue JWTs with minimum necessary scopes and lifetimes.
- Verify issuer, audience, expiry, and permissions before executing business logic.
- Handle token refresh and connection closure under a consistent policy.

If client/server connect through a proxy or gateway, ensure TLS terminates at a trusted point and the subsequent hop is also protected. Do not let authentication metadata travel over an unencrypted internal hop.

## 12. Testing Authentication and Authorization

Tests should verify that credentials are encoded correctly, the server authenticates properly, and routes reject principals lacking sufficient permissions.

| Test Case | Execution | Expected Result |
| --- | --- | --- |
| Valid Simple Authentication | Send <code>UsernamePasswordMetadata</code> with valid username/password | SETUP or request authenticated. |
| Wrong Simple Authentication password | Send mismatched password | Connection or request rejected per authentication timing. |
| Missing authentication metadata | Call route requiring authenticated | Authorization denies. |
| Valid JWT | Send bearer token with valid signature and claims | Principal created and route permits access. |
| Expired JWT | Send token with <code>exp</code> in the past | Authentication fails. |
| Wrong JWT issuer or audience | Send token not meant for resource server | Decoder/validator rejects. |
| JWT missing scope | Call route requiring specific scope | Authentication may succeed, but authorization is denied. |
| Per-request token change | Use shared connection and two principals | Each request authenticated with its respective token. |
| Admin route | Principal without <code>ROLE_ADMIN</code> calls <code>admin.*</code> | Access denied. |
| Multi-element channel | Send request-channel after authenticating initial request | Confirm explicit policy for subsequent payloads. |

For unit tests, test <code>ReactiveAuthenticationManager</code>, <code>ReactiveJwtDecoder</code>, and converters. For integration tests, spin up a real RSocket client/server to confirm metadata passes through encoders, decoders, authentication interceptors, and authorization rules.

## 13. Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Server cannot read username/password | <code>SimpleAuthenticationEncoder</code> not registered or wrong MIME type. | Add encoder to <code>RSocketStrategies</code> and use <code>MESSAGE_RSOCKET_AUTHENTICATION</code>. |
| Simple Authentication rejected despite right password | UserDetailsService cannot find user or password hash mismatches. | Check user lookup and <code>PasswordEncoder</code>. |
| Bearer token not recognized | Missing <code>BearerTokenAuthenticationEncoder</code> or malformed metadata. | Register encoder and use <code>BearerTokenMetadata</code>. |
| JWT always rejected | Missing <code>ReactiveJwtDecoder</code>, wrong issuer, or wrong verification key. | Check discovery URI, JWK Set, and validators. |
| Valid JWT but route denied | Authorities do not match rules. | Check scope/role mapping and authorization rule order. |
| Connection established but requests disallowed | Only SETUP allowed; request rules unconfigured. | Add <code>anyRequest()</code> or appropriate route rules. |
| User A sees User B's data | Multiple users share a connection authenticated at SETUP. | Authenticate per request and enforce permissions in service. |
| Token leaked in logs | Logging full metadata or credential objects. | Redact credentials and strip tokens from logs/traces. |
| Credentials sent in readable plaintext over network | Using TCP/WS without TLS. | Configure TLS/WSS and verify certificates. |

## 14. Implementation Checklist

- [ ] Choose Simple Authentication or Bearer Token based on client identity model.
- [ ] Use MIME type <code>message/x.rsocket.authentication.v0</code>.
- [ ] For Simple Authentication, register <code>SimpleAuthenticationEncoder</code>.
- [ ] For bearer tokens, register <code>BearerTokenAuthenticationEncoder</code>.
- [ ] Configure server with <code>simpleAuthentication(...)</code> or <code>jwt(...)</code>.
- [ ] Provide the corresponding <code>ReactiveUserDetailsService</code> or <code>ReactiveJwtDecoder</code>.
- [ ] Clearly define authentication at SETUP vs. per request.
- [ ] Write authorization rules for routes, setup, and metadata-less exchanges.
- [ ] Validate JWT issuer, audience, expiry, and scopes.
- [ ] Use TLS/WSS and never log credentials.
- [ ] Test invalid credentials, expired tokens, missing scopes, and request-channel.
- [ ] Define token refresh, revocation, and connection lifecycle policies.

## 15. Key Takeaways

- Simple Authentication uses <code>UsernamePasswordMetadata</code> and <code>SimpleAuthenticationEncoder</code>; do not use deprecated Basic Authentication APIs.
- Bearer tokens use <code>BearerTokenMetadata</code> and <code>BearerTokenAuthenticationEncoder</code>; pass the raw token value without adding the <code>Bearer </code> prefix.
- The standard MIME type for authentication metadata is <code>message/x.rsocket.authentication.v0</code>, obtained via <code>WellKnownMimeType.MESSAGE_RSOCKET_AUTHENTICATION</code>.
- Servers enable <code>.simpleAuthentication(...)</code> for username/password or <code>.jwt(...)</code> for JWT; JWT requires a <code>ReactiveJwtDecoder</code>.
- Authentication at SETUP fits one principal per connection; per-request authentication fits connections shared by multiple users.
- <code>authorizePayload</code> authorizes by setup, route, request, and exchange; rules are evaluated in order.
- A signed JWT does not mean its payload is encrypted; TLS/WSS is required to protect credentials in transit.
- Authentication does not replace route authorization and business resource permission checks.

## References

- [Spring Security — RSocket Security](https://docs.spring.io/spring-security/reference/reactive/integrations/rsocket.html)
- [Spring Security — RSocketSecurity API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/config/annotation/rsocket/RSocketSecurity.html)
- [Spring Security — SimpleAuthenticationEncoder API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/rsocket/metadata/SimpleAuthenticationEncoder.html)
- [Spring Security — BearerTokenAuthenticationEncoder API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/rsocket/metadata/BearerTokenAuthenticationEncoder.html)
- [Spring Security — UsernamePasswordMetadata API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/rsocket/metadata/UsernamePasswordMetadata.html)
- [Spring Security — BearerTokenMetadata API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/rsocket/metadata/BearerTokenMetadata.html)
- [RSocket — Authentication Metadata Extension](https://github.com/rsocket/rsocket/blob/master/Extensions/Security/README.md)