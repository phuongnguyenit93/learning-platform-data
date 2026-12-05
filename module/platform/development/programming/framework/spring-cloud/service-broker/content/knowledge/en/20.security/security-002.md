# Authenticating the Platform with HTTP Basic per the OSB Contract and Implementing TLS

A service broker receives requests from the platform to serve the catalog, provision service instances, update, deprovision, create bindings, and track operations. These requests can create resources, issue credentials, or delete production data. Therefore, the broker must authenticate the platform before processing the API. The Open Service Broker API (OSB API) defines an HTTP Basic Authentication mechanism for the platform calling the broker; TLS protects credentials and data in transit.

In this model, the platform is the broker's client. When registering the broker, the platform is configured with the URL and authentication credentials issued by the broker. The platform sends username/password in the Authorization header of OSB requests. The broker validates the credential pair, maps it to the registered platform identity, and applies the corresponding access permissions. TLS authenticates the broker server to the platform and encrypts the transport channel; mutual TLS can be added if the infrastructure supports it.

HTTP Basic only encodes username/password in Base64 for representation in the header; Base64 is not cryptographic encryption. Therefore, Basic Authentication is only safe when requests travel over HTTPS with properly validated TLS certificates. Broker credentials must never be sent over plain HTTP.

## 1. The Role of Authentication in Service Broker Architecture

There are several types of credentials in a broker system, and they must be kept separate:

| Credential | Used By | Purpose |
|---|---|---|
| OSB broker credentials | Platform sending to broker | Authenticates the platform to the broker |
| Provider credentials | Broker sending to Cloud API or control plane | Allows the broker to create, update, and revoke backend resources |
| Service binding credentials | Consumer application | Allows the application to connect to a database, queue, or service |
| TLS server private key | Broker or TLS ingress | Proves the identity of the broker server |
| TLS client certificate (if using mTLS) | Platform | Adds client authentication at the TLS layer |

These credential types have different lifecycles and permission scopes. Never use a database binding password as the Basic password for the platform. Never use a provider API token as the OSB broker password. Never use a TLS private key as an HTTP Basic password.

Basic trust flow:

    Platform -- HTTPS + Basic --> TLS endpoint --> Service Broker
    Service Broker -- separate provider credentials --> Provider API

TLS and HTTP Basic solve two complementary parts: TLS protects the channel and authenticates the server; Basic Authentication authenticates the platform client at the HTTP layer. A valid HTTPS connection does not by itself prove that the caller is permitted to operate on a service instance. Conversely, a valid pair of Basic credentials cannot protect the password if sent over HTTP.

## 2. The OSB API HTTP Basic Contract

When a platform registers a service broker, the platform stores the broker authentication credentials and sends them in the Authorization header of requests to the broker. Header format:

    Authorization: Basic <base64(username:password)>

The value after the Basic keyword is the Base64 encoding of the username, a colon, and the password. Illustrative example:

    username = platform-a
    password = <secret>
    raw value = platform-a:<secret>
    header = Authorization: Basic <base64-encoded-value>

Do not manually build Base64 by concatenating username/password in logs or scripts and then storing the result as a new secret. Base64 can be decoded directly back to the original value.

The broker must support Basic authentication per the OSB API contract and verify credentials on every protected OSB endpoint, including:

- GET catalog.
- PUT provision and PATCH update service instance.
- DELETE deprovision.
- PUT and DELETE service binding.
- GET retrieve service instance or binding when the broker advertises the corresponding capability.
- GET last_operation for asynchronous operations.

Do not protect only endpoints that create or delete resources. Catalog and read endpoints can also expose services, plans, metadata, state, or binding information. A consistent authentication policy must be applied across the entire OSB API.

Internal management endpoints, actuators, or health checks are not automatically OSB endpoints. They require separate access policies restricted by network and operator permissions. Never accidentally leave management endpoints public just because Basic auth was configured for the `/v2/**` path.

### 2.1. Basic Authentication Is Not Encryption

Base64 merely transforms data into another representation. Anyone who obtains the header can decode it to retrieve the username and password. Therefore:

- Only accept Basic credentials over HTTPS.
- Disable public HTTP listeners or block HTTP at the ingress/firewall.
- Do not rely on redirecting from HTTP to HTTPS to protect credentials; the initial HTTP request can already leak the header.
- Never write the Authorization header to application logs, access logs, tracing, or error reports.
- Never place username/password in query parameters or request bodies.
- Never send Basic credentials to a hostname not configured by the platform as the broker.

### 2.2. Credentials Tied to Platform Registration

Each platform registration should have its own username or credential identity. Upon successful authentication, the broker maps that identity to the corresponding platform account or installation. This enables:

- Revoking one platform's access without affecting other platforms.
- Rotating credentials per registration.
- Recording in audit logs which platform a request came from.
- Applying rate limits and access policies per platform.
- Preventing a shared credential from becoming a single point of compromise for the entire broker.

Never take the platform identity from a caller-supplied field in JSON and treat it as an authenticated identity. Identity must be derived from the verified credential or an additional trusted mechanism.

## 3. Authentication and Authorization Are Two Separate Steps

Authentication answers who the caller is. Authorization determines what that caller is allowed to do and within what scope.

Once Basic credentials are valid, the broker should construct an internal principal containing information such as:

| Attribute | Example | Purpose |
|---|---|---|
| principal ID | broker-client-17 | Identifies the authenticated client |
| platform ID | cf-prod-east | Platform registration scope |
| username | cf-prod-east-broker | Looks up the credential record |
| roles/authorities | OSB_PLATFORM | Permission to call the OSB API |
| status | ACTIVE | Whether the credential is still permitted for use |
| credential version | 4 | Tracks rotation and revocation |
| expires/rotated at | Timestamp | Credential lifecycle policy |

In a multi-platform model, check that the service instance or binding belongs to the principal's platform scope. For example, platform A must not be able to retrieve a binding belonging to platform B merely by guessing the instance ID and binding ID.

A typical authorization check:

1. Authenticate username/password.
2. Retrieve the platform ID bound to the credential record.
3. Load the service instance by the pair of platform ID and service instance ID.
4. Verify that the service, plan, and instance state match the operation.
5. Only then call the provider or return data.

Do not treat knowledge of a URL, instance ID, binding ID, or operation ID as proof of access rights. These IDs are resource identifiers, not authentication secrets.

## 4. TLS Protects the Platform-to-Broker Channel

TLS provides encryption, data integrity, and server authentication via digital certificates. When the platform connects to the broker over HTTPS, the platform must verify:

- The certificate is valid and not expired.
- The hostname in the URL matches the certificate's Subject Alternative Name (SAN).
- The certificate chain leads to a CA trusted by the platform.
- The certificate has not been revoked according to the environment's checking policy.
- The TLS protocol and cipher suites meet the organization's security baseline.

Use TLS 1.2 or higher; prefer TLS 1.3 when supported by both the platform and the broker. Disable legacy SSL and insecure TLS versions. Do not use self-signed certificates unless the platform is explicitly configured to trust that CA/certificate.

### 4.1. Server Certificate and Private Key

The broker or TLS ingress needs a certificate with a SAN matching the hostname used by the platform. The private key must be protected as a high-value secret:

- Store it in a secret manager, keystore, or the platform's key management mechanism.
- Restrict read permissions on the private key to the required process.
- Never commit private keys or keystore passwords to Git.
- Never print private keys, certificate chains containing sensitive details, or keystore passwords to logs.
- Maintain a schedule to renew and replace certificates before expiration.
- Verify the chain and hostname from the exact network path the platform uses to call the broker.

Example Spring Boot configuration with a keystore mounted from a secret:

    server:
      port: 8443
      ssl:
        enabled: true
        key-store: file:/run/secrets/broker-keystore.p12
        key-store-type: PKCS12
        key-store-password: "<injected-keystore-secret>"
        key-alias: service-broker

This is an illustrative configuration. In production, the password value must be injected from a secret manager or secret volume, not stored in plaintext in `application.yml`. If TLS is terminated at the ingress, the certificate configuration resides on the ingress; the hop from the ingress to the application must also be protected according to the system's network model.

### 4.2. Do Not Downgrade to HTTP

If a certificate expires, the hostname is wrong, or the CA is untrusted, fix the certificate/trust configuration. Never instruct the platform to disable certificate validation or use options equivalent to `curl -k` to make the connection work.

Plain HTTP must not be allowed to carry the Authorization header. Ideally, only open an HTTPS listener on the public endpoint. If HTTP is needed between the ingress and the application in an internal environment, restrict it with network policies and consider TLS/mTLS on the internal hop; never allow external clients to reach that listener directly.

## 5. TLS Termination at the Ingress or Reverse Proxy

Many deployments place a load balancer, ingress controller, or reverse proxy in front of the Spring application:

    Platform -- HTTPS --> Ingress -- HTTPS or private protected hop --> Spring Broker

In this model, the platform validates the ingress certificate. The ingress decrypts TLS and forwards the request to the application. The broker needs to know the original request arrived over HTTPS to enforce security policies, but it must not trust arbitrary forwarded headers from any random client.

Principles:

- Only accept traffic on the application port from trusted ingress/proxies.
- Only trusted proxies may add or overwrite `Forwarded` / `X-Forwarded-Proto`.
- Strip client-supplied forwarded headers sent from outside before the proxy writes its own headers.
- Never treat `X-Forwarded-Proto` from the Internet as proof that a request used HTTPS.
- Configure Spring forwarded-header handling to match the topology; do not enable trust-all mode if the application can receive direct traffic.
- When possible, use TLS on both hops and authenticate the proxy/application via network identity or mTLS.

Do not rely on redirecting a Basic request from HTTP to HTTPS as the sole protection. The client may already have sent the Authorization header over HTTP before receiving the redirect. Block HTTP requests before they reach the Basic Authentication layer.

## 6. Mutual TLS as an Additional Defense Layer

HTTP Basic is a client authentication mechanism at the HTTP layer. Mutual TLS (mTLS) adds client authentication at the TLS layer using the platform's certificate. When mTLS is enabled:

1. The broker presents its server certificate to the platform.
2. The platform verifies the broker's certificate.
3. The broker requests a client certificate.
4. The platform sends its certificate.
5. The broker or ingress validates the chain, issuer, SAN, and certificate status.
6. After the TLS handshake succeeds, HTTP Basic can still be used to map the platform registration per the OSB contract.

mTLS is useful when device/system authentication at the connection layer is required, but it increases certificate, trust store, renewal, and revocation management overhead. Never treat a valid certificate alone as permission to access all service instances; identity mapping and authorization are still required.

Not every platform supports mTLS for Service Broker registration. Enable client certificate requirements only when both the platform and ingress are configured consistently. Otherwise, the platform will fail to establish a connection even when Basic credentials are valid.

## 7. Implementing HTTP Basic with Spring Security

Spring Security can protect OSB routes using HTTP Basic. Because the broker API is stateless, each request carries an Authorization header; there is no need to create browser sessions.

Baseline configuration example:

    @Configuration
    @EnableWebSecurity
    public class BrokerSecurityConfiguration {

        @Bean
        SecurityFilterChain osbApiSecurity(HttpSecurity http) throws Exception {
            http
                .securityMatcher("/v2/**")
                .authorizeHttpRequests(auth -> auth
                    .anyRequest().authenticated())
                .httpBasic(Customizer.withDefaults())
                .sessionManagement(session -> session
                    .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
                .csrf(csrf -> csrf.disable());

            return http.build();
        }
    }

This example assumes OSB endpoints live under `/v2/**` and the broker does not use cookies/sessions for API authentication. CSRF can be disabled for stateless APIs using Basic credentials in the Authorization header, but this configuration must not be applied to an admin UI using cookie sessions. An admin UI requires a separate filter chain and CSRF policy.

### 7.1. Credential Storage

In real environments, never use Spring Boot's default user or auto-generated password. Platform credentials must be managed per registration and looked up from a protected database or secret store.

A credential record may include:

    BrokerClientCredential
      username
      passwordHash
      platformId
      active
      credentialVersion
      createdAt
      expiresAt
      lastAuthenticatedAt

Passwords should be high-entropy random secrets stored as salted hashes using a suitable password hashing function such as BCrypt, Argon2id, or scrypt. Do not use plain SHA-256 as a password hash because it is too fast against password guessing. For long, random machine-to-machine secrets, the choice of algorithm and parameters should align with libraries, operational policies, and organizational audit requirements.

Spring Security can use `UserDetailsService` and `PasswordEncoder` for authentication. Illustrative example:

    @Bean
    PasswordEncoder passwordEncoder() {
        return new BCryptPasswordEncoder(12);
    }

    @Bean
    UserDetailsService brokerUsers(BrokerCredentialRepository repository) {
        return username -> repository.findActiveByUsername(username)
            .map(record -> User.withUsername(record.username())
                .password(record.passwordHash())
                .authorities("OSB_PLATFORM")
                .disabled(!record.active())
                .build())
            .orElseThrow(() ->
                new UsernameNotFoundException("Invalid credentials"));
    }

This is a structural example. In production, handle missing usernames so that response-time differences are not easily exploitable, use the password encoder properly, and check credential status/expiry. When serving multiple platforms, the `Authentication` principal should contain the platform ID looked up from the credential record.

### 7.2. Do Not Write a Custom Basic Parser Unnecessarily

Spring Security already handles header syntax, decoding, and authentication manager integration. Writing a custom filter to decode Base64 and compare password strings is error-prone:

- Accepting malformed headers.
- Comparing secrets with an unsafe comparison.
- Bypassing the password encoder.
- Failing to handle disabled accounts or credential rotation.
- Accidentally logging headers or login details.
- Creating distinguishable responses for existing versus non-existent usernames.

Only write a custom `AuthenticationProvider` when you need to look up credentials by platform registration or integrate with a secret manager. Still let Spring Security manage the filter chain and authentication lifecycle.

## 8. Configuring TLS in Spring Boot and Deployment Environments

If Spring Boot terminates TLS directly, configure server SSL and the keystore in a secret mount. If the ingress terminates TLS, the application must restrict network access and configure forwarded headers for trusted proxies.

YAML configuration example:

    server:
      port: 8443
      ssl:
        enabled: true
        key-store: file:/run/secrets/broker-keystore.p12
        key-store-type: PKCS12
        key-store-password: "<injected-secret>"
        enabled-protocols:
          - TLSv1.3
          - TLSv1.2

Verify property names against the Spring Boot version in use. Not every ingress or runtime requires the application to terminate TLS itself. Establish a clear TLS termination point and protect every subsequent hop.

In Kubernetes:

- Store TLS certificates/private keys in a Kubernetes Secret or integrate an external secret manager.
- Restrict RBAC so only the required ingress/controller or broker pod can read the secret.
- Use `NetworkPolicy` so only the ingress and trusted management components can reach the broker service.
- Never put Basic passwords in a ConfigMap; use a Secret or external secret.
- Do not mount an entire secret into a container if the process only needs one specific credential.

In Cloud Foundry:

- Register the broker using an HTTPS URL and broker-issued credentials.
- Use the platform's mechanism for managing broker login credentials.
- Verify the certificate chain along the network path from the Cloud Controller/platform to the broker.
- When changing credentials or certificates, follow the registration and rotation workflow supported by the platform.

## 9. Managing and Rotating Basic Credentials

Broker credentials can remain in platform configuration for a long time. If leaked, an attacker can call APIs with that platform registration's permissions. Establish a periodic rotation policy as well as an emergency policy when compromise is suspected.

A safe rotation workflow may include:

1. Create a new credential for the same platform registration or create a new credential version.
2. Store the new password in the secret manager and update platform configuration using the supported process.
3. During transition, allow both old and new credentials to work only if the system requires overlap; set a short overlap window and audit usage.
4. Verify that new requests authenticate with the new credential.
5. Revoke the old credential.
6. Record the timestamp, actor, platform registration, and credential version.

Do not rotate credentials for all platforms at once if only one registration is affected. Never send new passwords via email or logs. Never store plaintext passwords so they can be displayed again; display them once at creation or deliver them via a secret manager.

If a credential compromise is detected:

- Disable the affected credential according to urgency.
- Issue a replacement credential and update the platform.
- Inspect audit logs to identify anomalous requests.
- Review binding/instance operations invoked during the suspected window.
- Rotate other secrets if there is evidence they were exposed at the same time.

## 10. Preventing Password Guessing and API Abuse

An OSB broker is a machine-to-machine API, yet it can still be targeted by credential guessing or excessive requests. Appropriate defenses include:

- Use long, random, per-platform usernames and passwords.
- Rate limit by source network, platform identity, or credential identity.
- Monitor failed authentication counts and alert when thresholds are exceeded.
- Apply lockouts or cooldowns carefully; avoid letting an attacker deliberately lock out valid credentials by continuously sending wrong passwords.
- Limit request body size, processing time, and concurrent requests.
- Expose OSB endpoints only on required networks.
- Keep Spring Boot, Spring Security, TLS libraries, and reverse proxies up to date.
- Never enable debug logging for security headers in production.

Do not rely solely on IP allowlists because platforms may run on infrastructure with changing IPs or behind NAT. Network restrictions are an additional layer; Basic Authentication and TLS still must be configured properly.

## 11. Handling Responses When Authentication Fails

When the Authorization header is missing, malformed, or credentials are invalid, the broker must reject the request before invoking business logic or providers. The response typically uses HTTP 401 Unauthorized; with HTTP Basic, a challenge may be returned:

    HTTP/1.1 401 Unauthorized
    WWW-Authenticate: Basic realm="service-broker"
    Content-Type: application/json

    {
      "error": "Unauthorized",
      "description": "Valid broker credentials are required."
    }

If the caller is authenticated but lacks permissions for the platform scope or resource, return 403 Forbidden. Do not return 404 merely to hide authorization if doing so breaks the contract or confuses the platform; any resource-existence hiding policy must be applied consistently and must not leak data.

Responses must not distinguish whether a username exists with a wrong password or the username does not exist. Keep descriptions generic. Never include passwords, sensitive usernames, hashes, credential versions, or provider authentication details in responses.

Authentication failure must stop before any side effects. A request with invalid Basic credentials must never create an operation, call a provider, modify a binding, or update service instance state.

## 12. Protecting Logs, Traces, and Telemetry

Authorization is a sensitive header. Many reverse proxies, access loggers, and tracing agents log request headers by default. Audit the entire request path:

- Disable or mask `Authorization` in access logs.
- Never log raw request headers in exception handlers.
- Never put usernames/passwords or Base64 tokens into trace attributes.
- Never record Basic credentials in metric labels.
- Never store request dumps in support systems without stripping secrets.
- Restrict log access permissions and apply appropriate retention.
- Log the principal ID, platform ID, and authentication result instead of the credential.

Useful log output may include:

    event=broker_authentication
    principal_id=broker-client-17
    platform_id=cf-prod-east
    result=SUCCESS
    request_id=req-82f1
    timestamp=2026-11-27T10:00:00Z

Do not log the `Authorization` header. On failure, you may log source network, generic outcome, and correlation ID; never log passwords or decoded headers.

## 13. Testing HTTP Basic and TLS

Testing should cover authentication, authorization, and transport security:

1. An HTTPS request with valid Basic credentials can access the catalog.
2. A request missing `Authorization` receives 401 and an appropriate Basic challenge.
3. An incorrect username/password receives 401 with a generic message.
4. A disabled or expired credential cannot call the OSB API.
5. Platform A's credential cannot read or modify an instance belonging to platform B.
6. All `/v2/**` endpoints require authentication, including catalog and `last_operation`.
7. An authenticated request lacking permissions receives 403.
8. Plain HTTP requests are blocked before the `Authorization` header reaches the application.
9. Expired certificates, wrong hostnames, or untrusted CAs cause the TLS handshake to fail.
10. A valid certificate with the right SAN connects successfully.
11. If using mTLS, an untrusted client certificate is rejected during the TLS handshake.
12. Weak TLS protocols are disabled per the environment baseline.
13. Credential rotation allows switching smoothly per workflow and revokes the old credential on time.
14. Access logs, application logs, and traces do not contain the `Authorization` header.
15. Authentication failures do not create operations or call the provider.
16. The reverse proxy strips untrusted forwarded headers and only writes headers from the configured proxy.

Example check with curl:

    curl --cacert broker-ca.pem \
      --user platform-a \
      https://broker.example.com/v2/catalog

When omitting the password after the username, curl prompts for the password interactively. Never use flags that skip certificate validation in production tests. With mTLS, supply the client certificate and private key per platform configuration:

    curl --cacert broker-ca.pem \
      --cert platform-client.crt \
      --key platform-client.key \
      --user platform-a \
      https://broker.example.com/v2/catalog

Never pass passwords directly on the command line because process lists, shell history, or logs may record the value. Use interactive prompts, a secret manager, or the test environment's credential injection mechanism.

## 14. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
|---|---|---|
| Using Basic over HTTP | Username/password can be read in transit | Allow HTTPS only and block HTTP before processing |
| Thinking Base64 is encryption | Credentials exposed by decoding the header | Treat Authorization as a secret and protect with TLS |
| Protecting only mutation endpoints | Catalog or `last_operation` can be accessed without authorization | Enforce auth across the entire OSB API |
| Sharing one credential across all platforms | Hard to revoke and audit per platform | Issue separate credentials per registration |
| Using a provider token as the broker password | Mixes two trust boundaries and permission scopes | Manage separate credentials for each connection |
| Storing plaintext passwords in database/config | Increases secret exposure risk | Use password hashing or an appropriate secret manager |
| Logging the Authorization header | Exposes Basic credentials in logs/traces | Mask or strip the header at every layer |
| Authenticating without checking platform scope | One platform can access another platform's resources | Bind the principal to a platform ID and check ownership |
| Redirecting HTTP to HTTPS after receiving the request | The header may already have crossed HTTP | Block HTTP at the ingress/listener |
| Trusting every `X-Forwarded-Proto` | Clients can spoof scheme information | Trust forwarded headers only from trusted proxies |
| Enabling mTLS before the platform supports it | The platform cannot connect to the broker | Enable only after both sides are configured together |
| Lacking a rotation workflow | Old credentials remain valid too long | Rotate with a short overlap and audited revocation |

## 15. Implementation Checklist

Before putting the broker into service, verify:

- Platform registration has an HTTPS URL and dedicated credentials.
- Basic Authentication is enabled for all OSB endpoints.
- Credentials are stored and compared using secure mechanisms.
- The authenticated principal is bound to a platform scope.
- The broker verifies permissions on the service instance and binding before acting.
- The TLS certificate has the right SAN, trusted chain, and valid expiration.
- Weak TLS protocols are disabled.
- Plain HTTP is blocked, not merely redirected.
- TLS termination and forwarded-header trust are configured properly.
- Provider credentials and application binding credentials are managed separately.
- The `Authorization` header is excluded from logs, traces, and metrics.
- Workflows exist for issuance, rotation, revocation, and compromise response.
- Tests cover auth failures, TLS failures, cross-platform access, and credential rotation.

## 16. Conclusion

Per the OSB contract, the platform authenticates to the service broker using HTTP Basic Authentication. The broker must verify credentials across the entire OSB API, map the caller to a platform identity, and enforce permissions on every service instance/binding. Because Basic only uses Base64 to represent username/password, all requests must pass over HTTPS with TLS certificates validated for the right hostname and trust chain. Spring Security can protect `/v2/**` routes in a stateless model; credentials must be managed separately per platform registration, stored securely, rotated, and excluded from logs. Mutual TLS can add connection-layer client authentication when supported by the platform. Properly combining Basic Authentication, TLS, and platform-scoped authorization enables the broker to protect provision, update, deprovision, and binding operations in Cloud Foundry or Kubernetes environments.
