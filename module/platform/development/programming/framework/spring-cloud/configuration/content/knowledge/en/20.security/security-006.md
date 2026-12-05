# Managing Git Tokens, Broker Passwords, and Client Credentials

Spring Cloud Config centralizes configuration for multiple applications, yet to operate safely, each connection requires its own authentication credentials. Config Server must be able to read the Git repository; Config Server and Config Clients participating in Spring Cloud Bus must connect to the message broker; and Config Clients must be permitted to read configuration from Config Server. These three credential groups serve distinct trust boundaries and must be issued, stored, and rotated independently.

This article covers how to manage Git tokens, RabbitMQ or Kafka passwords, client-to-Config-Server credentials, runtime secret injection, least-privilege permissions, transport protection, and credential rotation. Examples use Git over HTTPS, RabbitMQ, and HTTP Basic for illustration; real deployments can substitute SSH deploy keys, Kafka ACLs, an OAuth2 gateway, or mTLS depending on the platform.

## 1. Distinguishing the Three Credential Groups

Never use one token or password across all connections. Each credential should have its own owner, permission scope, and lifecycle.

| Credential | Consuming Component | Purpose | Minimum Permissions to Grant |
| --- | --- | --- | --- |
| Git token or deploy key | Config Server | Read configuration repository | Read-only on required repositories |
| Broker username/password or client certificate | Config Server and Bus-participating Config Clients | Publish/consume Bus events | Access only required virtual hosts, topics, or resources |
| Client credential or certificate | Config Client | Authenticate when calling Config Server | Read only authorized applications/profiles |
| Config Server credential for Vault or secret manager | Config Server | Read configuration secrets | Read only assigned secret paths |

For example, `orders-service` can read configuration from Config Server using its own identity; Config Server uses a Git token to read the repository and another identity to connect to RabbitMQ. The Git token is never sent to clients. Likewise, the RabbitMQ password is never used as Config Server's HTTP Basic password.

Separating credentials lets you revoke one permission without replacing every connection. If a Git token is exposed, you can revoke repository read access without changing broker passwords or client credentials.

## 2. Managing Git Tokens for Config Server

Git backends typically use HTTPS username/password or an SSH key to clone and fetch repositories. With Git providers requiring a personal access token (PAT), the token is normally passed in the password field alongside the provider-appropriate username.

Example Git backend configuration:

~~~yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.com/platform/config-repo.git
          default-label: main
          clone-on-start: true
          username: ${CONFIG_GIT_USERNAME}
          password: ${CONFIG_GIT_TOKEN}
~~~

The placeholders in the example only reference runtime variables; never put real tokens into committed YAML files. For PATs, select a read-only scope limited to the contents of the required configuration repository. If your provider supports narrowly scoped deploy tokens or project access tokens, prefer a dedicated Config Server identity over an employee's personal token.

Key principles:

- Create separate tokens per environment or per Config Server workload when permission isolation is needed.
- Grant repository read-only access; do not grant push, member management, or organization admin rights.
- Set appropriate expirations and schedule rotation reminders before expiry.
- Do not embed tokens in URLs like `https://user:token@git.example.com/...`; URLs can appear in logs, exceptions, or process diagnostics.
- Avoid passing tokens via command-line arguments whenever possible, as command history and process listings can expose the value.
- Never write tokens into Dockerfiles, image layers, Git, CI logs, or shared configuration files.

If using an SSH deploy key, generate a dedicated key for the repository with read-only permissions. Verify the Git server's host key using a managed `known_hosts` file; do not disable host key checking just to bypass a connection error. The private key and passphrase must be supplied to Config Server at runtime via a secret manager or secret volume.

## 3. Injecting Git Credentials at Runtime

During local development, you can use environment variables set outside the repository. PowerShell example:

~~~powershell
$env:CONFIG_GIT_USERNAME = "config-reader"
$env:CONFIG_GIT_TOKEN = "<token-from-secret-store>"
java -jar config-server.jar
~~~

This only illustrates variable names; avoid putting real tokens into long-lived scripts or shared terminal transcripts. Environment variables can also be read by processes running under the same privileges or appear in diagnostics, so production should prefer a secret manager or the platform's secret injection mechanism.

With Kubernetes, use a `Secret` and reference keys in the container:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: config-server
spec:
  containers:
    - name: config-server
      image: example/config-server:1.0
      env:
        - name: CONFIG_GIT_USERNAME
          valueFrom:
            secretKeyRef:
              name: config-server-git
              key: username
        - name: CONFIG_GIT_TOKEN
          valueFrom:
            secretKeyRef:
              name: config-server-git
              key: token
~~~

Kubernetes Secrets must be protected by RBAC, encryption at rest in the control plane, and read access restricted by namespace/service account. Using a `Secret` object alone does not guarantee confidentiality if overly broad users or workloads can read it.

With Docker Compose, secrets can be mounted as read-only files. Spring Boot does not automatically convert every Compose secret file into an environment variable; read files through a suitable mechanism such as Config Data `configtree:` or secret-manager integration code. Example:

~~~yaml
spring:
  config:
    import: "configtree:/run/secrets/"
~~~

Filenames in the secret directory can represent property keys, such as `spring.cloud.config.server.git.password`. Verify file read permissions and confirm Config Server binds the property properly without printing secret values to logs.

## 4. Granting Least-Privilege Git Repository Read Access

Config Server typically only needs to fetch and read configuration contents. Never grant write permissions to this credential. If a repository holds configuration for multiple applications, consider splitting repositories by ownership domain or using the Git provider's access controls to limit blast radius if a token leaks.

Across GitHub, GitLab, Bitbucket, or internal Git servers, scope names and token creation steps differ. Choose the permission equivalent to reading repository contents rather than copying a generic scope list across providers. Test the token with a clone/fetch from a test environment targeting only the required repository.

If Config Server serves multiple repositories, each repository may require its own credential. Avoid configuring a single organization-wide token with read access to every repository purely for deployment convenience. Note that credential properties configured on the server may be inherited or applied more broadly than intended; inspect per-repository settings and clone logs.

## 5. Managing Usernames and Passwords for RabbitMQ

Spring Cloud Bus requires a message broker to distribute refresh events. With RabbitMQ, Config Server and Bus-participating Config Clients must connect to the broker using a username/password or equivalent authentication mechanism.

Example:

~~~yaml
spring:
  rabbitmq:
    host: rabbitmq.internal
    port: 5671
    virtual-host: /config-bus
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    ssl:
      enabled: true
~~~

Port 5671 is conventionally used for AMQPS; verify the broker listener and TLS certificate against your actual setup. Using an unencrypted port on an internal network still leaves risks of eavesdropping or credential theft; production deployments should protect transport with TLS.

Never use the default `guest` account for services. Create separate accounts for Config Server and each client group, for example:

- `config-server-bus`: publishes events from Config Server and receives events if the architecture requires.
- `orders-service-bus`: participates in the Bus for order-service instances.
- `payment-service-bus`: participates in the Bus for payment-service instances.

Place these accounts inside a dedicated virtual host such as `/config-bus`. Grant minimal configure/write/read permissions on the exchanges, queues, and bindings Spring Cloud Bus needs. Exact resource names and patterns may vary by Bus version, binder, and broker topology; verify your actual topology before tightening ACLs too aggressively. Never grant broker administrator rights to application accounts.

## 6. Configuring RabbitMQ and Permissions

Application accounts should not be administrators. Broker administrators create the virtual host, users, and permissions according to platform procedures. Illustrative commands:

~~~bash
rabbitmqctl add_vhost /config-bus
rabbitmqctl add_user orders-service-bus '<password-from-secret-manager>'
rabbitmqctl set_permissions -p /config-bus orders-service-bus '<configure-pattern>' '<write-pattern>' '<read-pattern>'
~~~

The patterns in the command must match the exchanges/queues actually used by Bus. Do not use broad expressions like `.*` for all permissions in production without evaluating scope. Accounts that create topology may need configure permissions; if topology is pre-provisioned by operators, configure permissions can be reduced depending on your deployment approach.

Across multiple services, use separate users so you can revoke or rotate one service without disrupting the entire Bus. If multiple replicas of the same service share one user, a credential incident can impact all replicas of that service; split further by workload or environment if finer-grained auditing is required.

With Kafka, the analogous pattern is separate principals, proper TLS/SASL, and ACLs restricting topics/consumer groups. Never share one principal with read/write access to all topics across every application.

## 7. Protecting Config Client Credentials Calling Config Server

Config Clients must authenticate to Config Server when endpoints disallow anonymous access. With HTTP Basic, Config Server can configure Spring Security and service accounts:

~~~yaml
spring:
  security:
    user:
      name: config-client
      password: ${CONFIG_CLIENT_PASSWORD}
~~~

Config Client declares its own credentials:

~~~yaml
spring:
  application:
    name: orders-service
  config:
    import: "configserver:https://config.example.internal"
  cloud:
    config:
      username: ${CONFIG_SERVER_USERNAME}
      password: ${CONFIG_SERVER_PASSWORD}
~~~

This is a minimal authentication example. In multi-application environments, do not share a single username/password across all clients when per-service revocation and auditing are required. Create distinct identities for `orders-service`, `payment-service`, and other workloads; apply authorization policies restricting which application/profile each identity can read.

HTTP Basic only protects credentials in transit when sent over TLS. Never send Basic credentials over plain HTTP, even inside a private network, unless an equivalent verified transport encryption layer is present.

Configuring username/password above does not automatically create per-application read authorization. Default Spring Security authenticates callers, while restricting each client to specific Config Server endpoints requires authorization rules, gateway policies, or an equivalent access control mechanism. Verify both authentication and authorization; successful authentication does not mean the caller is allowed to read every configuration.

## 8. When to Use mTLS or OAuth2?

HTTP Basic can fit small systems or simple management networks when paired with TLS, secret injection, and separate accounts. For systems with many workloads, stronger identity mechanisms are available:

- **mTLS**: client and server verify each other's certificates; certificates are issued, renewed, and revoked via organizational PKI.
- **OAuth2 client credentials**: workloads fetch access tokens from an identity provider; a gateway or Config Server security configuration validates tokens and scopes.
- **Workload identity**: the platform issues an identity to a pod/service without embedding long-lived passwords in images.

Do not assume that merely adding an OAuth2 dependency to Config Client automatically configures the entire authentication flow with Config Server. You must design the resource server/gateway, token audience, scopes, certificate trust, and corresponding authorization policies. For mTLS, protect both truststores/keystores and certificate rotation workflows.

## 9. Separating Credentials Across Environments and Applications

Dev, staging, and production credentials should remain independent. Never reuse the same Git token, RabbitMQ password, or client password across all environments. If a dev secret leaks, the blast radius must not extend into production.

A simple permission matrix:

| Workload | Git Read | RabbitMQ | Config Server |
| --- | --- | --- | --- |
| Config Server dev | Read-only token for dev repo | User on dev vhost | Internal dev endpoint |
| Config Server prod | Read-only token for required prod repo | User on prod vhost | Internal prod endpoint |
| orders-service prod | No Git token needed | orders Bus user | Identity reading only orders config |
| payment-service prod | No Git token needed | payment Bus user | Identity reading only payment config |

Clients do not need a Git token just to retrieve configuration from Config Server. Giving Git tokens to clients widens repository access and defeats the purpose of centralized distribution.

If one Config Server serves multiple applications, enforce authorization by application and profile. If sufficiently granular authorization cannot be implemented, consider splitting Config Servers or repositories by trust zone to reduce the impact of a leaked credential.

## 10. Rotating Git Tokens

Tokens expire, get revoked, or require periodic replacement. A safe rotation procedure should avoid any window where Config Server loses repository read access.

1. Create a new token with the same or narrower permission scope than the old token.
2. Store the new token in the secret manager under a new version.
3. Update Config Server's secret reference.
4. Perform a rolling restart or credential reload using a mechanism verified for your Git backend and application version.
5. Verify Config Server can clone/fetch the repository and return the expected application/profile/label.
6. Monitor Git backend logs and refresh errors over an observation window.
7. Revoke the old token once every replica is using the new token.

Do not assume the Git backend automatically re-reads the token when the secret manager updates a version. If credentials are bound at startup or the Git client caches sessions, redeploy Config Server safely. With multiple replicas, update in batches to maintain availability.

## 11. Rotating Broker Passwords

Broker password rotation requires coordination between the broker and all Bus-participating services. A low-disruption approach is creating a new user/password, granting equivalent permissions, updating workloads one by one, and then revoking the old user.

1. Create a new broker user or new credential version.
2. Grant minimal permissions on the exact virtual host and resources.
3. Update secrets for Config Server and Bus-participating Config Clients.
4. Perform a rolling restart or reconnect workloads so they adopt the new credentials.
5. Verify broker connections, queues/subscriptions, and sending/receiving Bus events.
6. Confirm every instance has switched to the new user.
7. Revoke the old user and audit any lingering connections.

Do not change the password of a user actively shared by multiple services expecting existing connections to update automatically. Already-open connections may stay alive until closed, while the next reconnect fails. Monitor connections by username and timestamp to confirm rotation is complete.

## 12. Rotating Config Client Credentials

When clients use HTTP Basic or tokens to call Config Server, you can introduce a new identity during the transition window:

1. Create a new user or credential for the service.
2. Grant read permission for the proper application/profile.
3. Update the secret reference in the client's deployment.
4. Perform a rolling restart of the client or refresh its credential mechanism if supported and tested.
5. Verify the client fetches configuration and no requests remain authenticating with the old credential.
6. Revoke the old credential.

If using mTLS, issue a new certificate, distribute the matching trust chain, migrate workloads to the new certificate, and revoke the old certificate after all clients have switched over. Monitor expirations so you do not wait until a certificate expires to act.

## 13. Handling Exposed Credentials

If a Git token, broker password, or client credential appears in Git, logs, tickets, or screenshots, treat the credential as compromised. Deleting the line containing the secret from the current file neither revokes the credential nor removes copies from Git history.

Response procedure:

- Revoke or disable the exposed credential as soon as possible.
- Create a replacement credential with least privilege.
- Update Config Server, clients, or broker for the affected group.
- Inspect Git provider, broker, and Config Server audit logs for anomalous access.
- Identify repositories, artifacts, logs, caches, and backups that may contain the secret.
- Scrub Git history and copies per incident response procedures, while still treating the old secret as compromised until revoked.
- Check whether the secret was reused in other environments or systems.
- Document root cause, blast radius, and preventive measures.

Never paste credentials into chat or send them over email for troubleshooting. Use an organization-approved secret-sharing channel and omit real values from incident reports.

## 14. Protecting Logs, Actuator, and Pipelines

Credentials can leak outside configuration files via logs, diagnostic endpoints, or pipelines. Audit the secret's entire path:

- Never log HTTP `Authorization` headers, query strings containing tokens, or request bodies containing plaintext secrets.
- Never enable debug logging for HTTP clients, Git transports, or AMQP if loggers may print credentials.
- Sanitize Actuator `env` and `configprops`; expose them only on management networks with authentication and authorization.
- Never print all environment variables inside CI jobs.
- Mask secrets in pipeline output, but do not treat masking as a storage control.
- Restrict read access to artifacts, build logs, and crash dumps.
- Avoid passing secrets as command-line arguments when secret files or a secret manager are available.
- Audit who read or modified secrets, when, and through which workload.

In particular, Config Server can return decrypted configuration to clients. Control Environment endpoints by application/profile and do not allow an account to read another service's configuration without an operational justification.

## 15. Verifying Connectivity Without Exposing Secrets

When testing Git, never print URLs containing tokens or enable traces printing `Authorization` headers. Verify via logs showing clone/fetch success, HTTP status, and fetched revision; if needed, run a test command from an environment receiving the secret without echoing variables.

When testing RabbitMQ, use health/connection metrics or an authorized management UI to verify user, vhost, and connection state. Never print passwords in diagnostic commands. Verify Bus by emitting a non-sensitive test event and confirming clients receive it.

When testing Config Server, call endpoints using a secure authentication mechanism and inspect status codes and metadata. Never save responses containing decrypted secrets into artifacts or tickets. Test authorization separately per client to ensure one service cannot read configuration outside its scope.

A verification checklist:

| Check | Expected Outcome |
| --- | --- |
| Config Server Git fetch | Reads only authorized repositories |
| Config Server broker connection | Uses dedicated user, right vhost, and TLS |
| Config Client broker connection | Participates only in the matching environment's Bus |
| Config Client calling Config Server | Authenticates successfully over TLS |
| Client reading another application | Denied if unauthorized |
| Logs and Actuator | Disclose no tokens/passwords/plaintext |
| Rotation | Old credentials no longer used once complete |

## 16. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Config Server cannot clone Git | Expired token, wrong scope, wrong username, or wrong URL | Check repository read permissions and credential version |
| Clones on dev machine but fails in container | Secret not injected, wrong file mount, or unreadable by user | Check secret mount, file permissions, and runtime property binding |
| Git returns 401/403 | Invalid credential or lacking repository permission | Issue a read-only token scoped to the right repository, not org-wide |
| Config Server cannot connect to RabbitMQ | Wrong host, port, TLS, vhost, or password | Check broker listener, certificates, and credentials |
| Bus does not receive events | User lacks read/write permissions or clients point to different brokers | Check topology, ACLs, and connection logs |
| Config Client receives 401 | Wrong client credential or server security policy | Check client identity and authentication configuration |
| Client receives 403 | Authenticated successfully but disallowed from reading application/profile | Check authorization rules and granted scope |
| Rotation disrupts connections | Unsynchronized secret update or stale connections not reconnecting | Use an overlap window and rolling restarts |
| Secrets appear in logs | HTTP/AMQP debug logging or overly exposed Actuator | Disable sensitive logging, rotate secrets, and audit access |

Troubleshoot one boundary at a time: Git backend, broker, client-to-server, and secret injection. Do not swap multiple credentials simultaneously, as that obscures the root cause. Every change should have a dedicated connectivity check and a record confirming which credential version is active.

## 17. Operational Principles

- Use read-only Git tokens or dedicated deploy keys for Config Server.
- Use separate broker identities per service or workload group; restrict virtual hosts, topics, and permissions.
- Use dedicated client identities when calling Config Server and authorize by application/profile.
- Never share a single credential across Git, broker, and HTTP clients.
- Supply secrets from a secret manager or platform secret mechanism; never commit real values.
- Protect every connection with TLS; consider mTLS or workload identity when appropriate.
- Rotate credentials following an overlap, rollout, verification, and revocation workflow.
- Audit secret reads, changes, and credential usage.
- Never let logs, Actuator, pipelines, or artifacts retain secrets.
- When credentials leak, revoke and replace them; deleting from a file or Git history is not enough.

Strong credential management ensures Config Server reads the right configuration sources, applications exchange Bus events securely, and Config Clients only receive data within their permitted scope. Git tokens, broker passwords, and client credentials must be issued separately, least-privileged, and rotated independently. When secrets are injected safely at runtime, connections are encrypted, logs are sanitized, and every rotation is verified, centralized configuration operates reliably without turning a shared credential into a single point of compromise across every application.
