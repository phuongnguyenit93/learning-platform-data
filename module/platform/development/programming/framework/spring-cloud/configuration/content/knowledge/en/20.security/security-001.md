# Trust Boundaries Between Clients, Config Server, Git Repository, and Broker

Spring Cloud Config distributes configuration across multiple components and multiple connections. A Config Client calls Config Server to fetch configuration; Config Server reads data from Git or another backend; Spring Cloud Bus uses a broker to send refresh notifications to multiple instances. Operators and deployment pipelines can also modify configuration or issue administrative commands.

Each connection is a separate trust boundary. The fact that a component has authenticated with the next component does not mean it is allowed to read all configurations, write to any repository, or broadcast any event. Security must control identity, access permissions, data in transit, stored secrets, and administrative operations on every hop.

This lesson focuses on four main boundaries: **Config Client ↔ Config Server**, **Config Server ↔ Git**, **application ↔ broker**, and **operator/pipeline ↔ administrative API**. You will design separate identities for each connection, restrict read access per application, protect secrets, and test scenarios when a component is compromised.

After this lesson, you will be able to:

- Draw the data flow and identify trust boundaries in a Spring Cloud Config system.
- Distinguish authentication from authorization on each connection.
- Restrict a Config Client to reading only the configuration belonging to its authorized application and environment.
- Grant read-only permissions to Config Server when accessing Git and verify the Git server's identity.
- Protect connections and publish/consume permissions on the Spring Cloud Bus broker.
- Separate refresh administrative permissions from regular configuration read permissions.
- Manage encryption keys, credentials, audit logs, and revocation procedures during an incident.

## 1. Viewing the System Through Trust Boundaries

A typical system consists of the following components:

- **Config Client:** a Spring Boot application that needs to read configuration.
- **Config Server:** a central API that returns an `Environment` to clients.
- **Git provider:** where configuration files and change history are stored.
- **Message broker:** RabbitMQ or Kafka, used to deliver Spring Cloud Bus events.
- **Operator/pipeline:** a human identity or deployment system with permissions to release configuration, trigger refreshes, and operate the service.
- **Secret manager/identity provider:** where credentials, access tokens, and encryption keys are issued.

~~~mermaid
flowchart LR
    O["Operator / CI pipeline"] -->|"TLS + admin permissions"| S["Config Server API"]
    C["Config Client"] -->|"TLS + per-app identity"| S
    S -->|"HTTPS token or SSH deploy key"| G["Git provider"]
    C -->|"TLS + publish/consume ACL"| B[("RabbitMQ / Kafka")]
    S -->|"TLS + ACL if using Bus"| B
    V["Secret manager / Identity provider"] -->|"Provide runtime credentials"| C
    V -->|"Provide Git credentials and keys"| S
    O -->|"Audit / release approval"| G
~~~

In real deployments, Config Server may not participate directly in Spring Cloud Bus if the architecture does not require it. The diagram only illustrates connections that may exist; each service should only hold the permissions required for its role.

Four hops must be controlled independently:

| Connection | Identity to Verify | Permissions to Restrict |
|---|---|---|
| Config Client → Config Server | Workload identity of each application | Read only assigned application/profile/label |
| Config Server → Git | Service account or deploy key of Config Server | Clone/fetch only required repositories |
| Config Client/Bus participant → broker | Broker principal of each workload | Publish/consume only required destinations |
| Operator/pipeline → Config Server or Bus endpoint | Administrative user or service identity | Call only assigned administrative APIs |

Do not use a single shared password or token across all connections. If one credential is exposed, the blast radius must remain confined to a single specific role.

## 2. Authentication and Authorization Answer Two Different Questions

**Authentication** verifies who the caller is. **Authorization** decides what that identity is allowed to do and on which resources.

For example, Config Server successfully authenticating a client via HTTP Basic or JWT only proves the request has a valid identity. It does not prove the client is allowed to read the configuration of **payment-service**, **order-service**, or the production profile.

A policy that only requires a logged-in user:

~~~java
.authorizeHttpRequests(auth -> auth
    .anyRequest().authenticated()
)
~~~

may suffice for a simple internal API, but is insufficient when the repository contains per-application secrets. You need authorization based on identity and resource paths.

Permissions should be explicitly defined:

- Which application can be read.
- Which profile can be read, such as `dev`, `staging`, or `prod`.
- Which label/revision is allowed if there is a release boundary.
- Which identity can call administrative endpoints.
- Which identity is allowed to publish to or consume from a broker destination.

Do not treat the application name sent by the client in the URL as proof of identity. A client can alter the path segment itself if the server does not bind it to the authenticated principal.

## 3. Protecting Config Client → Config Server

Config Server supports multiple protection mechanisms, such as HTTP Basic and OAuth2/JWT Bearer tokens through Spring Security. For HTTP Basic, you can add Spring Security to the classpath and configure a username/password. When many clients need independent identities, OAuth2/JWT is often more convenient for issuing separate tokens per workload. See [Spring Cloud Config — Security](https://docs.spring.io/spring-cloud-config/reference/server/security.html).

### HTTP Basic for Simple Environments

Example of Config Server using a single user in a test environment:

~~~yaml
spring:
  security:
    user:
      name: order-service
      password: ${CONFIG_SERVER_PASSWORD}
~~~

The client declares access credentials from an environment variable provided by the platform:

~~~yaml
spring:
  config:
    import: "configserver:https://config.internal.example"
  cloud:
    config:
      username: order-service
      password: ${CONFIG_SERVER_PASSWORD}
~~~

This only illustrates how credentials are passed. In production, each application or workload should have its own identity, store passwords in a secret manager, and limit lifetime/usage scope. Avoid using a single shared account for all clients because it makes it hard for the server to differentiate permissions per application.

HTTP Basic must be used over TLS. If username/password are transmitted over unencrypted HTTP, anyone observing the traffic can capture the credential and impersonate the client.

### OAuth2/JWT for Multiple Clients

Config Server can act as an OAuth2 Resource Server. Example configuration verifying JWTs from an identity provider:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://identity.example.com/issuer
~~~

Add the corresponding Resource Server dependency:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
~~~

The identity provider issues access tokens to workloads. Config Server verifies the signature, issuer, expiration, and claims according to the Resource Server configuration. The application's authorization policy must still inspect claims or the principal to decide which resources the client is allowed to read.

Spring Cloud Config Client does not automatically fetch an OAuth2 token just because Config Server is configured as a Resource Server. The client needs a mechanism to acquire a token, such as OAuth2 Client with client credentials, and attach the Bearer token to Config Server requests. See [Spring Security — OAuth2](https://docs.spring.io/spring-security/reference/servlet/oauth2/).

## 4. Restricting Read Access by Application

This is a critical boundary. By default, an authenticated user can request the configuration of any application name if they know that application's name. If the repository contains service-specific database passwords or API tokens, this can leak secrets across services.

Spring Cloud Config recommends using a custom **SecurityFilterChain** or **RequestMatcher** to bind the application in the URL to the authenticated principal. The following example demonstrates HTTP Basic and restricts the principal to reading only the application whose name matches the principal:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.authorization.AuthorizationDecision;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ConfigServerSecurity {

    @Bean
    SecurityFilterChain configSecurity(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
            // Only permit if Actuator actually owns this health route.
            .requestMatchers("/actuator/health").permitAll()
            .requestMatchers("/actuator/**").hasRole("OPS")
            .requestMatchers("/encrypt", "/decrypt").hasRole("CONFIG_CRYPTO_ADMIN")
            .requestMatchers("/{application}/**").access((authentication, context) -> {
                String requestedApp = context.getVariables().get("application");
                String principal = authentication.get().getName();

                return new AuthorizationDecision(
                    principal.equals(requestedApp)
                );
            })
            .anyRequest().denyAll()
        );

        http.httpBasic(Customizer.withDefaults());
        return http.build();
    }
}
~~~

This example illustrates a simple rule. In a JWT-based system, the principal may be a subject or another claim; map the workload identity to a registered application ID. Never take an application ID from the request body or a client-supplied header as a trusted source.

If a client is only permitted to read the **dev** profile and not **prod**, the authorization policy must also check the profile. If access differs by label, check the corresponding label as well. Binding only the application name is insufficient for environment-based authorization models.

When implementing a policy, also test denial cases:

- Client **order-service** requests **order-service/dev**: allowed if granted.
- Client **order-service** requests **payment-service/prod**: must be denied.
- Expired token or wrong issuer: must be denied.
- Request missing application or with an invalid path: must be handled by a fail-closed deny policy.

## 5. Protecting TLS on Every Connection

TLS encrypts traffic and verifies server identity via certificates. TLS does not decide which application a user can read; authorization must still be enforced at the application layer.

There are at least three connections to consider:

| Connection | TLS Control |
|---|---|
| Client → Config Server | HTTPS; verify Config Server's certificate and hostname |
| Config Server → Git | HTTPS with certificate validation or SSH host key verification |
| Application → broker | TLS/SASL_SSL or the broker's corresponding TLS and authentication mechanism |

For Config Server, use Spring Boot's TLS configuration via **server.ssl.*** or place the server behind a reverse proxy/gateway with properly configured TLS. Do not allow credentials and configuration to travel over an internal network in plaintext just because the network is labeled private.

For Git HTTPS, keep certificate validation enabled. Spring Cloud Config has the **skipSslValidation** property, which defaults to **false**. Do not enable skipping certificate validation as a temporary workaround for certificate errors; install the proper CA chain and hostname instead. See [Git Backend — SSL Certificate Validation](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/git-backend.html).

For SSH, verify the Git server's host key. If using property-based SSH configuration, keep **strictHostKeyChecking=true** and provide a verified host key or `known_hosts` file. Disabling host key checking causes Config Server to accept any SSH server during the handshake, opening the risk of connecting to a spoofed server.

## 6. Config Server → Git: Dedicated Identity and Least Privilege

Config Server needs credentials to clone or fetch a private repository. These credentials belong to Config Server, not Config Client.

For HTTPS, declare the URI and credentials as separate properties:

~~~yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.com/platform/config-repo.git
          username: config-reader
          password: ${CONFIG_GIT_TOKEN}
          clone-on-start: true
~~~

Do not embed tokens in the Git URL. URLs can be logged into logs, exceptions, dashboards, process arguments, or monitoring systems. The Spring Cloud Config Git backend documentation instructs setting username and password separately. See [Spring Cloud Config — Git Backend Authentication](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/git-backend.html).

Config Server's Git identity should:

- Have read-only access to only the required repositories.
- Not have permissions to push, delete branches, or manage members.
- Use a dedicated deploy token/deploy key rather than a developer's personal token.
- Have a clearly scoped repository permission and an expiration/rotation cycle.
- Be provisioned from a secret manager or secret mount at runtime.

If using SSH, the private key must only be provisioned to Config Server. The public key is registered on the Git provider with read-only permissions if the provider supports it. The Git server's host key must be verified separately; the private key authenticates the client to Git, whereas the host key authenticates the Git server to Config Server.

Do not share the Git private key with Config Clients. If a client possesses Git credentials, it can bypass the centralized distribution architecture and access the repository directly outside Config Server's policies.

## 7. The Git Repository Is Also a Trust Boundary

Configuration files can change endpoints, logging, timeouts, feature flags, access permissions, and application connection behavior. Anyone with permission to edit the configuration repository can therefore impact the runtime of multiple services.

Protect the Git repository with a release workflow:

- Protect the production branch; require reviews before merging.
- Restrict who has write access and who has read-only access.
- Use CI to validate YAML, schemas, and policy rules before merging.
- Maintain change history and link commits to tickets or releases.
- Separate permissions to change configuration from permissions to deploy applications if separation of duties is required.
- Use specific labels or commits for rollouts requiring version control.
- Track who changed which file and when.

Do not let Config Server use credentials with repository write permissions simply because a single token is more convenient. If Config Server only clones/fetches, write permissions are unnecessary.

You must also protect the build and CI pipeline. A compromised pipeline can inject malicious configuration into a branch trusted by Config Server. Protect runners, CI secrets, merge permissions, and approval steps.

## 8. Secrets: Encryption at Rest and Restricted Distribution

Do not commit passwords, private keys, access tokens, or certificate private keys in plaintext to Git. There are two common approaches:

1. Store secrets in a secret manager such as Vault or the platform's secret store, then provide them to workloads at runtime.
2. Use Spring Cloud Config's configuration value encryption mechanism when ciphertext must be stored in the repository.

With Spring Cloud Config, values starting with **{cipher}** are decrypted on Config Server before being sent to the client over HTTP. The goal is to avoid leaving secrets in plaintext inside Git or storage. After decryption, the client still receives plaintext, so proper TLS and authorization are required. Encryption at rest does not replace read access controls. See [Spring Cloud Config — Encryption and Decryption](https://docs.spring.io/spring-cloud-config/reference/server/encryption-and-decryption.html).

Example repository containing ciphertext:

~~~yaml
spring:
  datasource:
    username: order_reader
    password: '{cipher}ENCRYPTED_VALUE_FROM_CONFIG_SERVER'
~~~

The decryption key must be kept outside the repository. Config Server supports a symmetric key or an asymmetric key pair. A symmetric key can be supplied via the **ENCRYPT_KEY** environment variable, or a keystore can be used with appropriate configuration. Do not commit keystore passwords, private keys, or encryption keys into the same repository that holds the ciphertext. See [Spring Cloud Config — Key Management](https://docs.spring.io/spring-cloud-config/reference/server/key-management.html).

The **/encrypt** and **/decrypt** endpoints handle sensitive data. Expose them and allow calls only from authorized identities. Do not allow regular Config Client users to call **/decrypt**.

If per-application/profile encryption is needed, design the locator and key mapping accordingly. Do not assume a single system-wide shared key serves as a secret isolation boundary between applications.

## 9. Protecting Application ↔ Broker in Spring Cloud Bus

Spring Cloud Bus uses a Spring Cloud Stream binder to communicate with the broker. Each workload connecting to the broker needs its own identity and should only be granted the permissions needed for its destinations.

With Kafka, you can enable TLS alongside SASL using **SASL_SSL**. For example:

~~~yaml
spring:
  cloud:
    stream:
      kafka:
        binder:
          configuration:
            security.protocol: SASL_SSL
            sasl.mechanism: SCRAM-SHA-512
            sasl.jaas.config: ${KAFKA_SASL_JAAS_CONFIG}
~~~

The JAAS value containing credentials must be supplied from a secret manager or deployment platform secret. Do not write passwords directly into committed YAML files. The Spring Cloud Stream Kafka binder lets you configure Kafka client security properties via **spring.cloud.stream.kafka.binder.configuration**. See [Spring Cloud Stream — Kafka Security Configuration](https://docs.spring.io/spring-cloud-stream/reference/kafka/kafka-binder/security-config.html).

With RabbitMQ, configure TLS, username/password, and vhost/queue/exchange permissions according to the Rabbit binder and broker policies. Do not use a single set of administrator credentials for all applications.

Broker ACLs should distinguish:

- Which producers can publish events to a destination.
- Which consumers can subscribe to a destination.
- Which workloads can create topics/queues or modify broker topology.
- Which operators have broker administration permissions.

Do not grant topic creation or broker admin rights to every Config Client if topics are already provisioned by infrastructure. Restricting publish rights is equally important: an unauthorized workload could broadcast refreshes or administrative events beyond its scope of responsibility.

## 10. Protecting Administrative and Actuator Endpoints

Spring Cloud Bus endpoints can impact multiple instances:

| Endpoint | Impact | Permission Level to Consider |
|---|---|---|
| **/actuator/busrefresh** | Requests instances to refresh configuration | Configuration operations permission |
| **/actuator/busenv** | Updates a key/value across multiple instances | Highly restricted configuration admin permission |
| **/actuator/busshutdown** | Requests applications to shut down | Special operational permission |
| **/actuator/bustrace** | Displays event and instance metadata | Operational read permission |

Only expose endpoints that are actually needed. For example:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,busrefresh
~~~

Do not use **include: "*"** in production without an explicit policy for each endpoint. Spring Boot notes that only **health** is exposed over HTTP by default; other endpoints must be protected by a firewall or Spring Security. If an application defines its own **SecurityFilterChain**, Spring Boot's automatic Actuator security configuration yields control to the custom configuration. See [Spring Boot — Actuator Endpoint Security](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html).

Separate health read permissions from refresh trigger permissions. For example, a monitoring system can read health but must not be able to call **busrefresh** or **busshutdown**. An operator with refresh permissions does not necessarily need permission to read secrets or modify the Git repository.

A specific note for Config Server: if Actuator is not on the classpath, requests to **/actuator/** may be misrouted into the configuration API matching **/{application}/{label}** and leak information. Add the Actuator dependency when using the health endpoint, and configure security so the health check user does not have permission to read the Config Server API. See [Spring Cloud Config — Actuator and Security](https://docs.spring.io/spring-cloud-config/reference/server/actuator-and-security.html).

## 11. Sample Permission Model for a System

A permission matrix helps verify whether each identity is receiving excessive privileges:

| Identity | Config Server API | Git Repository | Broker | Administrative API |
|---|---|---|---|---|
| order-service | Read order-service/dev and prod per policy | No direct access | Publish/consume assigned Bus destination | None |
| payment-service | Read assigned payment-service/profile | No direct access | Publish/consume dedicated destination | None |
| Config Server | No client permissions outside design | Read-only on config repos | Bus permissions only if architecture requires | Internal health |
| CI pipeline | Verify response/revision per permissions | Write branch via review process | No routine broker permissions | Can trigger refresh after release approval |
| Operator | Per assigned role | Review/merge per permissions | No default broker admin | Refresh or view trace per role |
| Monitoring | Required health/metrics | None | Read-only metrics if granted | Cannot call busrefresh |

This table is only an example permission layout. Actual permissions must match your system's topology, repository split, profiles, and broker destinations.

## 12. Compromise Scenarios and Blast Radius

| Incident | Risk | Controls to Reduce Impact |
|---|---|---|
| A Config Client's credential is exposed | Attacker impersonates the client and may attempt to read other configurations | Per-app authorization, short-lived tokens, credential revocation |
| Config Server is compromised | Attacker can read multiple configurations and Git credentials, decrypt secrets | Network isolation, read-only Git permissions, secret manager, auditing, and server hardening |
| Git token is exposed | Attacker reads repository or modifies configuration if token has write access | Read-only deploy identity, narrow scope, branch protection, and rotation |
| Spoofed Git server | Config Server may load configuration from an untrusted source | TLS certificate validation or SSH host key verification |
| Broker credential is exposed | Attacker can publish/consume unauthorized events | Broker TLS, per-destination ACLs, dedicated credentials |
| Operator token is exposed | Attacker triggers refreshes or alters state across many instances | Dedicated roles, MFA/short-lived identity, auditing, and approvals |
| Encryption key is exposed | Ciphertext in the repository can be decrypted | Keep key out of Git, restrict readers, rotation, and incident response |

The severity of impact depends on the privileges of the compromised identity. If every service shares one credential, a minor incident can spread across the entire system. If each hop has its own identity and scope, you can revoke a single credential without replacing all credentials across the system.

## 13. Auditing, Logging, and Rotation

Every production configuration change should be traceable to a specific person or workload. An audit record should include:

- Performing user or service identity.
- Relevant application, profile, label, and repository.
- Git commit or revision.
- Event ID if a Spring Cloud Bus event was emitted.
- Request timestamp and outcome.
- Scope of affected instances.
- Approval/ticket or release identifier.

Do not log Authorization headers, access tokens, passwords, private keys, encryption keys, or full responses containing secrets. For sensitive configuration, log the property name and change status rather than recording plaintext values.

The rotation workflow should match each credential type:

1. Create a new credential with the same least-privilege scope.
2. Provision the new credential into the secret manager.
3. Update workloads and roll out sequentially to avoid downtime.
4. Verify each connection using the new credential.
5. Revoke the old credential after instances have switched over.
6. Record the timestamp, owner, and verification results.

If a credential is exposed, revoke it immediately according to risk severity, identify where it was used, and inspect logs/audits. Simply replacing the token in the current file is not enough if the old value remains in Git history, build logs, images, or observability systems.

## 14. Testing Trust Boundaries

Security should not be tested solely with valid requests. Write negative tests proving the system rejects the wrong callers and wrong resources:

| Test Case | Expected Result |
|---|---|
| Request Config Server without credentials | 401 or rejected by authentication mechanism |
| Client order-service requests payment-service | 403 or rejected by policy |
| Client requests prod profile when authorized only for dev | Rejected |
| Expired JWT or wrong issuer | Token rejected |
| Config Server connects to Git with an expired token | No new revision picked up; if server retains a local clone, clearly recognize served data is a cached revision |
| Untrusted Git TLS certificate | Connection rejected |
| Mismatched SSH host key | Connection rejected |
| Broker principal without publish permission | Publish rejected |
| Monitoring calls busrefresh | Rejected |
| Operator with refresh permission calls busrefresh | Allowed and audit record emitted |
| Health check user calls Config Server API | Rejected |

Test both success and failure flows in staging. Verify status codes, masked sensitive data in logs, audit records, and broker ACLs. Do not use production credentials in tests.

## 15. Production Deployment Checklist

- Each Config Client has its own workload identity.
- Config Server authenticates and authorizes per application; profile/label are checked if environment boundaries exist.
- Clients connect to Config Server over HTTPS and verify the certificate.
- Config Server uses a read-only Git service account/deploy key.
- Git credentials are provided at runtime and are not stored in the URI, Git, or container images.
- Git HTTPS certificate validation and SSH host key verification are enabled.
- Encryption keys live outside the repository; encrypt/decrypt endpoints are protected.
- Secrets are distributed only to clients authorized to read them.
- The broker uses TLS and authentication; ACLs restrict publish/consume destinations.
- Bus and Actuator endpoints are exposed only when needed and gated by appropriate roles.
- Health checks do not have permission to read the Config Server API or secrets.
- Git changes enforce reviews, branch protection, and auditing.
- Rotation, revocation, and incident response procedures are in place.
- Negative tests cover wrong application/profile requests, expired tokens, and denied broker permissions.

## 16. Self-Check

1. How does authentication differ from authorization in a Config Client request to Config Server?
2. Why can an authenticated client still accidentally read another application's configuration without per-application authorization?
3. How does the Git token used by Config Server differ from a Config Client's credentials?
4. Why are read-only permissions appropriate for Config Server when it only clones/fetches the repository?
5. What does TLS protect, and which mechanisms does it not replace?
6. Which two sides of a connection do an SSH private key and an SSH host key verify?
7. Why shouldn't all Config Clients share a single broker principal?
8. How should the `busrefresh`, `busenv`, and `busshutdown` endpoints be authorized?
9. When Config Server decrypts a `{cipher}` value, why does the client still need TLS and authorization?
10. If a client's token is exposed, what layers of control prevent the client from reading secrets belonging to other services?

Set up a staging environment with Config Server, two Config Clients with separate identities, a private Git repository, and a broker. Configure the first client to read only its own configuration; try requesting the second application and verify it is denied. Next, use a read-only Git deploy identity and verify Config Server cannot push. Enable TLS for Config Server and the broker, and verify certificate validation. Finally, grant Bus refresh permission to an operator role, try calling the endpoint from a monitoring identity, and verify it is denied. Record audit events and verify logs contain no credentials or plaintext secrets.

## References

- [Spring Cloud Config — Security](https://docs.spring.io/spring-cloud-config/reference/server/security.html)
- [Spring Cloud Config — Git Backend](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/git-backend.html)
- [Spring Cloud Config — Encryption and Decryption](https://docs.spring.io/spring-cloud-config/reference/server/encryption-and-decryption.html)
- [Spring Cloud Config — Key Management](https://docs.spring.io/spring-cloud-config/reference/server/key-management.html)
- [Spring Cloud Config — Actuator and Security](https://docs.spring.io/spring-cloud-config/reference/server/actuator-and-security.html)
- [Spring Cloud Bus — Bus Endpoints](https://docs.spring.io/spring-cloud-bus/reference/spring-cloud-bus/bus-endpoints.html)
- [Spring Cloud Stream — Kafka Security Configuration](https://docs.spring.io/spring-cloud-stream/reference/kafka/kafka-binder/security-config.html)
- [Spring Boot — Actuator Endpoint Security](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
- [Spring Security — OAuth2](https://docs.spring.io/spring-security/reference/servlet/oauth2/)
