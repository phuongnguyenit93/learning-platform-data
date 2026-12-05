# Authorizing Configuration Reads by Application and Environment

Config Server centralizes configuration for multiple Spring Boot applications. That also means a single endpoint can return information belonging to many services and many environments. If every client shares one account with read access to the entire repository, one service can accidentally or intentionally query another service's configuration, including sensitive production values.

Therefore, protecting Config Server requires two layers: **authentication** to know who is calling, and **authorization** to decide which application, profile, and label that identity is permitted to read. Policies must be enforced on the server side for every request, rather than relying on the client honestly declaring its own application name.

## 1. Scope to Protect

Config Server typically serves configuration using three selectors:

- **Application:** the application name, usually `spring.application.name`, such as `orders-service` or `inventory-service`.
- **Profile:** the environment or configuration group, such as `dev`, `test`, `staging`, `prod`.
- **Label:** the configuration source version, typically a branch, tag, or commit when using Git.

Common Environment endpoints have the form:

```text
/{application}/{profile}
/{application}/{profile}/{label}
```

Examples:

```text
/orders-service/dev/main
/orders-service/prod/release-2026.11
```

A client authorized to read `orders-service/dev` should not implicitly be allowed to read `orders-service/prod`, and an `orders-service` client should not implicitly be allowed to read `payment-service`. Permissions should be granted per service identity, application, and specific environment.

## 2. Authentication Differs from Authorization

**Authentication** answers the question "who does the request come from?". Config Server can authenticate via HTTP Basic, OAuth 2.0 bearer token/JWT, mTLS at the gateway, or the platform's identity mechanism.

**Authorization** answers the question "what is that identity allowed to do?". After authentication, the server must verify read permissions for the application/profile/label in the URL before returning configuration.

| Layer | Example | Required Outcome |
|---|---|---|
| Authentication | Service account `orders-service`, JWT with workload subject, or client certificate. | Establish a stable caller identity. |
| Per-application authorization | `orders-service` only reads `orders-service`. | Cannot read `inventory-service` or `payment-service` configuration. |
| Per-environment authorization | Dev workload only reads `dev`; production workload has permission to read `prod`. | Cannot escalate privileges by altering the profile in the URL. |
| Per-label authorization | Only release agents can read release tags or approved labels. | Restrict access to special configuration versions. |

A valid username/password only proves the caller possesses an issued identity. If every service shares one account that can read all applications, the system still lacks per-application authorization.

## 3. Designing a Permission Matrix

Before configuring Spring Security, define a permission matrix at the business level. For example:

| Identity | Application | Profile | Permission |
|---|---|---|---|
| `orders-dev` | `orders-service` | `dev`, `test` | Read |
| `orders-prod` | `orders-service` | `prod` | Read |
| `inventory-runtime` | `inventory-service` | `dev`, `test`, `prod` | Read within granted workload scope |
| `release-operator` | Applications in the release | Approved profiles | Read and verify versions |
| `config-admin` | All applications | All profiles/labels | Separately controlled admin permissions |

The matrix serves as input to the authorization policy. Permissions can be represented as roles, authorities, OAuth scopes, JWT claims, or policies stored in an administration service. Example authorities:

- `CONFIG_APP_ORDERS_READ`
- `CONFIG_APP_INVENTORY_READ`
- `CONFIG_ENV_DEV_READ`
- `CONFIG_ENV_PROD_READ`
- `CONFIG_LABEL_RELEASE_READ`

In large systems, avoid creating roles for every application/profile combination if the count grows rapidly. You can use a data-driven policy with `subject`, `applications`, `profiles`, and `labels` fields, and write an authorization component that evaluates each request.

## 4. Enabling Spring Security on Config Server

Add Spring Security to Config Server to protect endpoints. Gradle example:

```gradle
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-security'
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-resource-server'
}
```

If the system uses JWTs from an identity provider, configure the resource server:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://identity.example.internal/issuer
```

Config Server verifies the signature and claims according to the issuer/JWK configuration. Successful token verification still does not decide which application/profile can be read; the authorization policy must next inspect the selectors in the request.

For small internal systems, HTTP Basic may serve as an example or temporary solution when paired with TLS and dedicated credentials per workload. Do not rely on a single default account shared by all clients. If Spring Security auto-generates a user/password on startup, that is not a production authorization model by application and environment.

## 5. Authorizing Based on Application and Profile in the URL

Config Server receives the application and profile from the URL. An authorization manager can extract path variables from the request matcher and compare them against the caller's permissions.

Example Spring Security 6 configuration using `MvcRequestMatcher` for the two Environment endpoint forms:

```java
@Configuration
@EnableWebSecurity
public class ConfigServerSecurity {

    @Bean
    SecurityFilterChain configServerFilterChain(
            HttpSecurity http,
            HandlerMappingIntrospector introspector,
            ConfigReadPolicy configReadPolicy) throws Exception {

        MvcRequestMatcher.Builder mvc =
            new MvcRequestMatcher.Builder(introspector);

        AuthorizationManager<RequestAuthorizationContext> readConfig =
            (authentication, context) -> {
                String application =
                    context.getVariables().get("application");
                String profile =
                    context.getVariables().get("profile");

                boolean allowed = configReadPolicy.canRead(
                    authentication.get(), application, profile);

                return new AuthorizationDecision(allowed);
            };

        http.authorizeHttpRequests(authorize -> authorize
            .requestMatchers(mvc.pattern(HttpMethod.GET, "/actuator/health"))
                .permitAll()
            .requestMatchers(
                mvc.pattern(HttpMethod.GET, "/{application}/{profile}"),
                mvc.pattern(HttpMethod.GET, "/{application}/{profile}/{label}"))
                .access(readConfig)
            .anyRequest().denyAll()
        );

        http.oauth2ResourceServer(oauth2 -> oauth2.jwt());
        return http.build();
    }
}
```

`ConfigReadPolicy` is an application-implemented component that checks the identity and permission matrix. The snippet illustrates the two JSON Environment endpoint forms; YAML/properties endpoints or custom routes must be given matchers and subjected to the same policy if enabled. `anyRequest().denyAll()` ensures undeclared routes are denied.

Conceptual policy example:

```java
public boolean canRead(
        Authentication authentication,
        String application,
        String profile) {

    if (application == null || profile == null) {
        return false;
    }

    if (application.contains("*") || profile.contains("*")) {
        return false;
    }

    return accessPolicy.isAllowed(
        authentication.getName(), application, profile);
}
```

In real implementations, normalize profile lists, check labels if a label policy applies, and safely handle aliases/encoding/path traversal. Do not treat `spring.application.name` sent by the client as proof of identity; identity must come from a verified token, certificate, or authenticated credential.

## 6. Controlling the Production Profile

Profiles form a critical boundary because `prod` files typically contain more sensitive endpoints, integration details, and operational parameters than `dev`. Do not let every service account read every profile just because they belong to the same application.

Policy example:

```text
orders-dev:
  application: orders-service
  profiles: [dev, test]

orders-prod:
  application: orders-service
  profiles: [prod]

inventory-runtime:
  application: inventory-service
  profiles: [prod]
```

If a client sends multiple profiles, such as `prod,region-apac`, the policy must define clear handling rules. A safe option is to allow the request only when every profile in the list falls within the granted profile set. Do not merely check whether the string contains `prod` or `dev`, because naive substring matching can introduce vulnerabilities such as spoofed or composite profiles.

A profile is not an environment authentication mechanism. A dev workload could alter the URL to `/orders-service/prod` if the server does not verify permissions. The server must rely on the authenticated workload identity to determine allowed profiles.

## 7. Protecting Shared Configuration and Wildcards

Config Server can combine shared files such as `application.yml` with app-specific files such as `orders-service.yml`. When a client requests configuration for `orders-service`, the response may contain both shared and app-specific property sources. Therefore, application read permissions must account for all configuration sources returned in that request.

In particular, control:

- Direct requests to the shared application such as `application`.
- Application wildcards or selectors spanning multiple services.
- Profile lists containing both permitted and unpermitted profiles.
- Wildcard labels or labels pointing to experimental branches outside policy.
- YAML/properties endpoints or compatible endpoints accessing the same data.

Do not grant direct read access to `application` or wildcards to ordinary service accounts just to fetch a few shared values. An application's client should query its own application; Config Server merges shared property sources automatically according to repository rules.

If an operations group needs to read shared configuration, grant a dedicated scoped permission with clear auditing. Every endpoint representing the same data must pass through the same authorization policy; protecting JSON endpoints while overlooking YAML endpoints creates a bypass.

## 8. Authorizing Labels and Configuration Versions

Labels are typically branches, tags, or commits in a Git backend. In some organizations, the `main` branch serves development environments while approved release tags serve production.

Policies can add rules such as:

| Caller | Application | Profile | Label |
|---|---|---|---|
| Developer | Team's applications | `dev`, `test` | `main`, permitted feature branches |
| Production runtime | Assigned application | `prod` | Approved tag/release label |
| Release operator | Applications in release | Approved profiles | Specified tag or commit |

If no label is present in the URL, Config Server may use a default label. The authorization policy must handle this case under the same rules rather than treating an omitted label as automatically safe. You can normalize the default label prior to evaluation or restrict production clients to a dedicated endpoint/release policy.

With the Native backend, labels may only participate in path resolution if `search-locations` uses the `{label}` placeholder; it does not carry commit semantics like Git. Policies must understand the active backend to avoid invalid assumptions about versions.

## 9. Authenticating Clients with Service Identities

Each application should have its own identity when accessing Config Server. Common models include:

- OAuth 2.0 client credentials: each workload has a client identity and receives an access token with appropriate scopes.
- mTLS: the workload uses a client certificate; the gateway or Config Server validates the certificate and maps it to a principal/authority.
- HTTP Basic: each application uses dedicated credentials stored in a secret manager and transmitted only over TLS.
- Platform workload identity: uses an identity bound to a pod, VM, or service account to issue short-lived tokens.

Avoid sharing one username/password across all Config Clients. When a credential is exposed, separate accounts let you revoke the affected application cleanly and minimize blast radius.

With HTTP Basic in legacy bootstrap, credentials can be declared via `spring.cloud.config.username` and `spring.cloud.config.password`. Values must come from a secret store or environment variables; never commit them to Git. With the Config Data API, configure credentials using the mechanism supported by your Spring Cloud Config version.

Tokens should have appropriate lifetimes, an audience targeting Config Server, and read-only configuration scopes. Do not give ordinary runtime clients administrative tokens authorized for `/encrypt`, `/decrypt`, `/monitor`, or Actuator.

## 10. Separating Configuration Read Permissions from Administrative Permissions

Config Server exposes endpoint groups with different sensitivity levels:

| Endpoint | Purpose | Recommended Permission Group |
|---|---|---|
| `/{application}/{profile}[/{label}]` | Read application Environment | Config reader scoped by application/profile |
| `/{application}-{profile}.yml` or `.properties` | Read file-formatted configuration | Same policy as Environment endpoint |
| `/encrypt` | Encrypt values | Authorized secret/configuration operator |
| `/decrypt` | Decrypt and return plaintext | Highly restricted group, usually only security/config admins |
| `/monitor` | Receive repository change webhooks | Verified webhook identity or dedicated gateway |
| `/actuator/health` | Health checks | Monitoring or internal access per policy |
| Administrative Actuator endpoints | Server management and diagnostics | Separate operator/admin group |

Do not allow all Config Clients to call all endpoints merely because they need to read configuration. In particular, `/decrypt` can return plaintext and `/monitor` can trigger refreshes. These endpoints require dedicated authorization, auditing, and network restrictions.

## 11. Client Configuration and Least Privilege

A client only needs permission to read its own application/profile/label. Example `orders-service` client:

```yaml
spring:
  application:
    name: orders-service
  config:
    import: "configserver:https://config.example.internal"
```

The application name in the request helps Config Server locate the right documents; it does not grant permission by itself. The server validates the token/certificate first, then compares the principal against `orders-service` and the requested profile.

A service account should not be granted read access to all applications merely because it needs one shared property. If `orders-service` needs shared configuration, Config Server merges `application.yml` into the response per repository rules. If an application must directly read configuration from `application` or another service, it requires an explicit rationale and separately approved permissions.

## 12. Testing Authorization

Before deploying to production, test both permitted and denied scenarios. Minimum test matrix:

| Identity | Request | Expected Result |
|---|---|---|
| `orders-dev` | `/orders-service/dev/main` | Allowed |
| `orders-dev` | `/orders-service/prod/main` | Denied |
| `orders-dev` | `/payment-service/dev/main` | Denied |
| `orders-prod` | `/orders-service/prod/release-2026.11` | Allowed if label is within policy |
| `orders-prod` | `/orders-service/dev/main` | Denied if not granted the dev profile |
| `orders-dev` | `/application/prod/main` | Denied if lacking permission to read shared config directly |
| Anonymous | `/orders-service/dev/main` | Denied or requires authentication |
| Config Client | `/decrypt` | Denied |

Also test:

- Requests omitting the label and requests using the default label.
- Multi-value profile lists containing an unauthorized profile.
- JSON, YAML, and properties formats if the server exposes multiple endpoints.
- URL encoding, hyphens, dots, and special characters in selectors.
- Revoked accounts or expired tokens.
- Policies failing to match an application/profile must deny by default.

Do not check only HTTP `401` and `403`; verify that responses contain no property sources or sensitive data when a request is rejected.

## 13. Auditing and Operating Access Permissions

Authorization must be maintained as part of the application lifecycle:

1. Provision a dedicated service identity when deploying an application.
2. Assign application/profile/label access following least privilege.
3. Require authorized reviewers for production access and sensitive configuration read permissions.
4. Log principal, application, profile, label, timestamp, and authorization outcome.
5. Never log tokens, passwords, plaintext secrets, or full configuration responses.
6. Monitor anomalous denied requests and out-of-scope application access attempts.
7. Revoke credentials when a workload is deleted, replaced, or suspected of compromise.
8. Periodically review active permissions and remove privileges no longer needed.

In multi-tenant or multi-team environments, manage policies from a versioned source with a review workflow. Production permission changes require an audit trail comparable to business configuration changes.

## 14. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Client reads another application's config | Shared credentials or authentication without path-based authorization. | Use separate service identities and per-application authorization. |
| Dev reads the prod profile | Policy checks only the application and ignores the profile. | Validate both application and every profile in the request. |
| JSON is blocked but YAML still works | Policy not applied across all configuration endpoint representations. | Add matchers for YAML/properties and equivalent routes. |
| `application` request returns shared config to ordinary services | Direct wildcard/shared application access permitted. | Deny broad selectors; grant dedicated shared read access only when truly required. |
| Valid client receives `403` | Authority/claim mapped incorrectly or policy fails to recognize application/profile. | Inspect token claims, role mappings, and policy evaluation logs. |
| Client receives `401` | Token/credential missing, expired, or invalid. | Check issuer, audience, signature, credentials, and TLS. |
| New permissions not taking effect | Policy cache or old token still valid. | Check TTL/cache invalidation and revoke tokens/credentials per procedure. |

## 15. Summary

- Config Server must authenticate callers and authorize by application, profile, and label; successful authentication does not grant access to all configurations.
- Use separate service identities per workload and apply least privilege.
- Policies must evaluate URL selectors on the server side; never trust a client-asserted application name.
- Separate dev/test permissions from production and define rules for profile lists, default labels, and wildcards.
- Protect all JSON, YAML, and properties endpoints; prevent bypasses via `/application` or broad selectors.
- Separate configuration read permissions from `/encrypt`, `/decrypt`, `/monitor`, and administrative Actuator endpoints.
- Test both allowed and denied requests, and verify error responses leak no data.
- Audit permissions, revoke credentials, and review policies periodically to preserve security as the system grows.
