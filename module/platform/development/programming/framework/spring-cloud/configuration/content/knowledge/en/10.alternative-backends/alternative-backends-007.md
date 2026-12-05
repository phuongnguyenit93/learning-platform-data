# Vault, CredHub, and Secret Stores as Config Server Backends

Spring Cloud Config typically uses Git to manage configuration with commit history, branches, and tags. However, many systems also need a dedicated place to store passwords, tokens, certificates, and sensitive values. HashiCorp Vault and Cloud Foundry CredHub are two backends that can integrate with Config Server to provide these properties by application and profile.

When Config Server uses a secret store as a backend, it acts as an intermediary layer between applications and the secret management system. Config Server authenticates with Vault or CredHub, reads the permitted values, and returns them to Config Clients as property sources. This allows clients to connect only to Config Server, while also making Config Server a trusted component that must be protected accordingly.

This lesson covers the roles of Vault and CredHub, organizing secrets by application/profile, backend configuration, authentication and authorization, secret lifecycles, limitations of using a secret store as a configuration source, and choosing the right access model.

After this lesson, you will be able to:

- Explain why a secret manager is used instead of storing plaintext secrets in Git.
- Distinguish between Config Server reading secrets on behalf of clients and applications accessing Vault/CredHub directly.
- Describe how Vault and CredHub map secrets into property sources.
- Configure basic backend connectivity and protect Config Server's identity.
- Design policies, read scopes, rotation, and secret revocation.
- Handle backend errors, verify returned configuration, and choose where to store each type of property.

## 1. Why Do We Need a Dedicated Backend for Secrets?

A Git repository is well suited for storing reviewable, versioned configuration, such as:

- Log levels, timeouts, processing limits, and feature flags.
- Non-sensitive internal service addresses.
- Queue, topic, or consumer group names.
- Shared configuration conventions across applications.

Values like database passwords, API tokens, private keys, signing keys, and certificates require stricter protection. If plaintext secrets are committed to Git, anyone with read access to the repository can retrieve them. Git history also retains content that was deleted in later commits. Even a private repository does not replace a secret management system.

Secret managers provide specialized capabilities:

- Authenticating user or workload identities.
- Granting read permissions by path, application, or group.
- Recording audit logs for access operations.
- Rotating, revoking, or updating secrets.
- Managing versions of sensitive data.
- For certain secret types, generating short-lived dynamic credentials.

Vault and CredHub can serve as property sources for Config Server. Config Server retrieves data from the backend per request and returns it to clients. This keeps secrets out of Git while leveraging the existing configuration distribution mechanism.

Remember that once Config Server returns a secret to a client, that value exists in application memory and may appear in diagnostic channels if unprotected. Using a secret manager does not remove the responsibility to protect data after the application receives it.

## 2. Two Models: Config Server as Intermediary or Direct Application Access?

There are two common architectural patterns.

### Config Server as Intermediary

~~~mermaid
flowchart TD
    A["Spring Boot Application"] -->|"Request application/profile"| B["Config Server"]
    B -->|"Authenticate via workload identity"| C["Vault or CredHub"]
    C -->|"Permitted secrets"| B
    B -->|"Environment / property sources"| A
~~~

In this model:

1. Config Server has an identity granted read access to specific paths in Vault or CredHub.
2. Config Clients call Config Server using the platform's authentication mechanism.
3. Config Server resolves the application/profile and queries the backend.
4. Secrets are converted into properties and returned to the client.
5. The application consumes the properties like any other Spring configuration.

The advantage is that clients do not need to know the endpoints, tokens, or protocols of each secret manager. Backend integration is centralized in Config Server.

In exchange, Config Server holds read access to many secrets and can become a concentrated point of risk. If a Config Server account or process is compromised, the blast radius depends on the policies granted to it. Restrict read permissions to what is needed, protect endpoints, enforce TLS, and audit access.

### Applications Accessing the Secret Manager Directly

~~~mermaid
flowchart TD
    A["Spring Boot Application"] -->|"Regular configuration"| B["Config Server / Git"]
    A -->|"Own workload identity"| C["Vault or CredHub"]
    C -->|"Secrets scoped to application permissions"| A
~~~

In this model, Config Server distributes regular configuration; each application uses its own identity to access the secret manager directly, such as through an integration library or platform agent.

Advantages:

- Each service can be granted read access only to its own secrets.
- Config Server does not need to hold read access to every application's secrets.
- Some systems can use leases, renewals, or direct secret updates better aligned with credential lifecycles.

In exchange, each application must configure its secret manager identity, connectivity, and error handling. The team must standardize integration patterns so each service does not build a different mechanism.

### Which Model Should You Choose?

| Criterion | Config Server as Intermediary | Direct Application Access |
|---|---|---|
| Identity to secret manager | Centralized in Config Server | Separate per workload |
| Read permissions | Server needs permissions for all distributed secrets | Can be scoped per individual application |
| Client integration | Simpler | Each application needs integration |
| Auditing | Backend access is mainly tied to server identity; request context must be preserved | Tied directly to the workload identity |
| Dynamic credentials and renewal | Must verify whether backend/client supports the desired lifecycle | Often better suited when applications must manage leases directly |
| Blast radius if server is compromised | Potentially broad if policies are overly permissive | Limited to each application's own permissions |

There is no single mandatory choice for every system. Choose based on secret types, rotation requirements, permission scopes, and operational capacity. A system can also combine both models: Config Server distributes general configuration, while applications fetch short-lived credentials directly from Vault.

## 3. Vault Backend in Spring Cloud Config

HashiCorp Vault is a secret management system supporting workload authentication, policy enforcement, auditing, and multiple secret types. Spring Cloud Config Server includes a Vault backend to read data from a secrets engine, typically Key/Value (KV).

### Mapping Application and Profile

With Vault KV, teams can organize data by application name and profile. An illustrative convention:

~~~text
Vault KV mount: secret

secret/
├── application
├── application,prod
├── orders-service
├── orders-service,prod
├── inventory-service
└── inventory-service,prod
~~~

Exact path names depend on backend configuration, Spring Cloud Config version, and how the profile separator is set. The example above uses a comma as the profile separator to illustrate a common convention. You can configure a different separator if it fits your organization.

Meaning:

- <code>application</code>: properties shared across applications.
- <code>application,prod</code>: shared properties for the production profile.
- <code>orders-service</code>: secrets specific to orders in the default scope.
- <code>orders-service,prod</code>: secrets specific to orders in the production profile.

A request to Config Server with application <code>orders-service</code> and profile <code>prod</code> is used by the backend to look up matching paths. Found secrets are converted into property sources for the client.

### Configuring the Vault Backend

Basic configuration example for Config Server:

~~~yaml
server:
  port: 8888

spring:
  cloud:
    config:
      server:
        vault:
          host: vault.internal
          port: 8200
          scheme: https
          backend: secret
          default-key: application
          profile-separator: ","
          kv-version: 2
          authentication: TOKEN
          token: ${CONFIG_SERVER_VAULT_TOKEN}
~~~

Important properties:

| Property | Meaning |
|---|---|
| <code>host</code> | Vault hostname |
| <code>port</code> | Vault port |
| <code>scheme</code> | Connection protocol; production should use HTTPS |
| <code>backend</code> | Configured KV mount or backend name |
| <code>default-key</code> | Key name used for shared default configuration, usually <code>application</code> |
| <code>profile-separator</code> | Separator between application and profile in path conventions |
| <code>kv-version</code> | KV engine version, usually 1 or 2 |

Property names and supported options may vary by Spring Cloud Config version. Cross-check against the exact dependency version used in your deployment.

In this example, <code>CONFIG_SERVER_VAULT_TOKEN</code> is an environment variable on the Config Server process itself. It is injected at deployment time and must never have its real value committed to Git. The TOKEN method is suitable for examples or test environments; production should prefer a platform-supported workload authentication method with read-only policies.

### KV Version 1 and Version 2

Vault KV has two common versions:

- **KV v1:** stores simple key/value pairs without version history as in KV v2.
- **KV v2:** supports secret versions, metadata, and version restoration depending on Vault configuration.

Config Server must be configured with the matching engine version. If the actual mount is KV v2 but the backend is declared as KV v1, queries can fail due to API structure differences. Conversely, declaring KV v2 for a KV v1 mount also causes read errors.

Do not manually add <code>/data/</code> to the backend name just because the internal KV v2 API uses that path segment. Declare the mount as required by Spring Cloud Config's backend settings; the integration library handles the corresponding API details.

### Example Data in Vault

You can store non-sensitive properties alongside a sensitive secret in the same credential path if policies and ownership align. However, separating them by sensitivity level and lifecycle is usually better.

Example data for the orders service:

~~~json
{
  "orders.inventory.base-url": "https://inventory.internal",
  "orders.database.username": "orders_app",
  "orders.database.password": "secret-value-managed-by-vault"
}
~~~

This is illustrative data, not a password for real use. Config Server can return key/value pairs as Spring properties. Applications can bind them using <code>@ConfigurationProperties</code> just like other properties.

## 4. Authentication and Policies for Vault

Config Server needs a dedicated identity to read Vault. This identity should not be a full-privilege administrative token.

Vault supports multiple authentication methods, such as token, AppRole, Kubernetes auth, or platform-integrated mechanisms. Choose a method that the environment can issue and rotate securely. Exact property names, enums, and configuration fields depend on the Spring Cloud Config / Spring Vault version.

Several principles:

- Use a workload identity instead of an engineer's personal token.
- Grant read permissions only on paths Config Server needs to distribute.
- Separate policies for dev, staging, and production environments.
- Do not grant create, update, or delete permissions if Config Server only needs to read.
- Set clear credential lifetimes and revocation procedures.
- Enable auditing in Vault to track which identity accessed which path.
- Do not log tokens or secret values.

Example policy permitting read access to specific paths only:

~~~hcl
path "secret/data/application" {
  capabilities = ["read"]
}

path "secret/data/application,prod" {
  capabilities = ["read"]
}

path "secret/data/orders-service" {
  capabilities = ["read"]
}

path "secret/data/orders-service,prod" {
  capabilities = ["read"]
}
~~~

This is an illustrative example for a KV v2 policy path. Adjust paths to match your actual mount, profile separator, and organization. For production, scope permissions tightly to required paths rather than using broad wildcards.

If Config Server serves multiple application teams, do not grant a single token read access to an entire mount by default. You can split Config Server instances along trust boundaries or use multiple identities/backend mappings if your architecture and version support it.

## 5. CredHub Backend in Spring Cloud Config

CredHub is a credential management service commonly found in the Cloud Foundry ecosystem. It stores and distributes credential types such as passwords, values, JSON, and certificates under the platform's permission model.

Spring Cloud Config Server has a built-in CredHub backend. Config Server connects to CredHub, looks up credentials by application/profile name, and transforms the data into property sources.

### Credential Naming Conventions

An illustrative convention names credentials by application and profile:

~~~text
/application/default
/orders-service/default
/orders-service/prod
/inventory-service/default
/inventory-service/prod
~~~

Exact naming and mapping rules must follow the CredHub backend in your Spring Cloud Config version. Do not assume Git capabilities like branches, tags, or commits exist in CredHub. CredHub uses credential names and access permissions instead of Git's history model.

### Configuring the CredHub Backend

Endpoint configuration example:

~~~yaml
spring:
  cloud:
    config:
      server:
        credhub:
          url: https://credhub.internal
~~~

Config Server must be configured to authenticate with CredHub using the platform's mechanism, typically tied to application identity and permissions on Cloud Foundry/UAA or supported OAuth2 settings. Do not store long-lived plaintext access tokens in Git.

A CredHub credential can be JSON containing multiple properties:

~~~json
{
  "orders.database.username": "orders_app",
  "orders.database.password": "secret-value-managed-by-credhub",
  "orders.provider.api-key": "example-secret"
}
~~~

The backend can read JSON credentials and expose elements as properties to Config Clients. Verify credential naming, supported credential types, and mapping rules for the version in use.

### When Is CredHub Suitable?

CredHub is typically suitable when the platform already runs Cloud Foundry and has identity provisioning, access control, and credential management through CredHub. If the system runs on Kubernetes or another infrastructure, Vault or a secret manager native to that platform may be a more natural fit.

Do not choose CredHub simply because it sounds similar to Vault. Consider the target ecosystem, identity integration, auditing, backups, rotation, and the team's operational skills.

## 6. Organizing Regular Configuration and Secrets by Source

Not every property needs to be placed in a secret manager. Regular configuration and secrets have different lifecycle requirements.

A reference split:

| Data | Typical Suitable Source | Examples |
|---|---|---|
| Low-sensitivity config needing review and history | Git | Log levels, default timeouts, feature flags |
| Static secrets | Vault/CredHub | DB passwords, API keys |
| Certificates and private keys | Secret manager or PKI | TLS certificates, signing keys |
| Dynamic, leased credentials | Vault or dedicated service | Temporary database users |
| Environment-specific non-sensitive config | Git profiles/labels | Internal URLs, pool sizes |
| References to secrets | Git or Config Server | Secret path names, aliases |

When using multiple sources, Config Server can support a composite repository to combine configuration from multiple backends in appropriate configurations. Define precedence order and behavior when one backend is unavailable. If a secret backend fails, do not let the server silently return incomplete configuration allowing applications to start with unsafe defaults.

An important rule is never to duplicate secrets between Git and a secret manager. Git may store reference names, paths, or non-sensitive metadata; real values stay inside the protected system.

## 7. Static Secrets, Dynamic Secrets, and Credential Lifecycles

Secret managers can provide data types with different lifecycles.

### Static Secrets

Static secrets are pre-created values retained until updated or revoked, such as a vendor API key or application password. Operational steps should include:

1. Create the secret in Vault/CredHub.
2. Grant read permission to the proper identity.
3. Verify that Config Server or the application can read the value.
4. Deploy or refresh the application to load the new value.
5. Confirm operations succeed with the new secret.
6. Revoke the old value after all instances have transitioned.

Do not revoke an old secret before confirming all consumers have switched to the new one, unless a security incident requires emergency revocation.

### Dynamic Secrets

Some backends like Vault can generate dynamic credentials with a time limit or lease, such as temporary database accounts. Dynamic secrets reduce credential lifetimes and improve auditability.

However, Config Server simply reading and distributing property sources does not automatically ensure applications renew leases, swap credentials inside connection pools, or close old credentials on time. If applications require a dynamic lifecycle, verify whether the backend integration supports lease/renewal in that specific version. If not, have the application or a dedicated agent manage leases directly.

Do not treat a dynamic secret like an immutable configuration string that can be loaded once at startup and used indefinitely.

### Rotation and Revocation

When rotating a secret:

- Identify every service and instance using the secret.
- Generate the new value or update the credential according to procedure.
- Update the source and trigger appropriate refreshes/redeploys.
- Confirm new connections succeed across all instances.
- Revoke the old value.
- Record timestamps, owners, and verification results.

If a secret has been exposed, prioritize revoking or rotating it under incident response procedures. Merely deleting a secret from Git or from a current path is insufficient if copies or history remain.

## 8. Securing Transport and Config Server

In the intermediary Config Server model, secrets are read from the backend and sent to clients over HTTP responses. Therefore, protect both hops:

1. Config Server to Vault/CredHub.
2. Config Client to Config Server.

Use HTTPS and certificate verification on both connections. If the backend requires mutual TLS, manage keystores/truststores and private keys through the platform's secret mechanism. Never disable certificate validation as a temporary workaround.

On the Config Server side:

- Protect configuration endpoints with authentication and authorization.
- Allow clients to read only their required application scopes.
- Restrict network access to Config Server.
- Protect logs, heap dumps, traces, and Actuator endpoints.
- Never return secrets to unauthorized clients.
- Separate the identity that reads Vault/CredHub from server administration identities.
- Enable auditing in the secret manager and retain Config Server access logs.

On the client side:

- Grant configuration read access only to legitimate workloads.
- Do not write secrets into logs or exceptions.
- Restrict access to processes, containers, debug endpoints, and heap dumps.
- Never place secret values in metric labels, tracing tags, or error messages.
- Treat missing required secrets as startup failures.

TLS protects data in transit, but it does not replace authorization. An authenticated client still needs permission limited strictly to its own configuration.

## 9. Common Errors and Diagnosis

| Symptom | Possible Cause | Diagnostic Steps |
|---|---|---|
| Config Server cannot connect to Vault | DNS, routing, port, TLS, or Vault sealed/unavailable | Check connectivity from Config Server itself and Vault status |
| HTTP 403 from Vault | Policy denies path read or token has wrong scope | Check audit logs and policies for the server identity |
| Secret not found | Wrong backend mount, path, application/profile, or key | Cross-check naming conventions and data in the secret store |
| KV v1/v2 error | Wrong engine version configured | Confirm actual mount type and the `kv-version` property |
| Config Server starts but requests fail | Backend accessed only on request or credentials expired | Inspect logs by request ID |
| Config Client receives missing properties | Credential JSON/path missing keys or wrong mapping | Inspect property sources and client validation |
| Old secret is still in use | Client has not refreshed/redeployed or cache/bean holds old value | Verify load time and effective values on each instance |
| Some instances succeed while others fail | Inconsistent credentials or truststores | Compare runtime configuration across replicas |
| CredHub returns 401/403 | Invalid OAuth/UAA identity or credential permission | Check bindings, token lifecycle, and permissions |
| Application fails after rotation | New secret not propagated consistently or consumer did not reload | Check rotation order, refresh, and new connections |

Investigation should proceed in order:

1. Confirm the client is requesting the right application, profile, and label.
2. Call the Config Server endpoint and see which property sources are returned, avoiding printing secrets on shared screens.
3. Determine whether the error occurs at Config Server or at the backend.
4. Check the identity Config Server uses to access the secret store.
5. Check policies, paths, engine type, and version.
6. Confirm the client loaded and bound the new value.
7. After recovery, inspect all replicas and revoke old credentials if needed.

Do not test reading a secret with a personal admin account and conclude that Config Server's service account has access. Test using the exact runtime identity and record audit trails.

## 10. Designing Fallbacks When the Secret Backend Is Unavailable

A secret backend may experience network failures, maintenance, expired credentials, or service outages. Decide in advance how applications should react.

For required properties such as DB passwords, signing keys, or API tokens, missing secrets should prevent the application from becoming ready or starting up. Using an empty or dummy default value can cause failures to surface later and become harder to diagnose.

For optional properties, an approved fallback can be used if that behavior is safe. Never use fallbacks to mask backend errors when a service needs the secret to operate.

Areas to design:

- Bounded timeouts and retries for backend connections.
- Fail-fast policy when required secrets cannot be fetched.
- Health/readiness reflecting the ability to provide required configuration.
- Alerts when credentials near expiration or the backend becomes unresponsive.
- Secret recovery and rollback plans.
- Application behavior when secrets are rotated while running.

Do not assume Config Server will always serve cached old secrets when the backend loses connectivity. Behavior depends on the specific backend, caching, version, and configuration. If stale-value fallback is needed, design and test it explicitly, including time limits and security risks.

## 11. Integration and Operational Testing

Before moving a secret backend into production, test both read paths and access controls.

### Functional Testing

- Config Server connects to the correct Vault mount or CredHub endpoint.
- Requests by application/profile return the expected property sources.
- Shared and specific configurations merge as expected.
- Unauthorized secret reads are denied.
- Missing required secrets cause client validation to fail.
- Secret changes are picked up after refresh/redeploy via the chosen mechanism.
- Unauthorized clients cannot read another application's configuration.

### Security Testing

- Config Server uses a workload identity rather than personal accounts.
- Policies allow reading only the required paths.
- TLS is verified on both hops.
- Tokens and secrets do not appear in logs.
- Actuator endpoints are restricted.
- Audit logs record the accessing identity and paths.
- Secret rotation and revocation have been rehearsed.

### Resilience Testing

- Backend temporarily unresponsive.
- Expired or revoked credentials.
- One Config Server replica loses connectivity to the secret store.
- Secret rotated while multiple clients are running.
- Application starts up when a required secret is missing.

Test results must clearly show whether applications fail fast or fall back, time to error detection, blast radius, and recovery steps. Checking HTTP 200 from Config Server alone is insufficient; verify that applications receive the right properties and can connect to required resources.

## 12. Vault/CredHub Backend Design Checklist

- [ ] Explicitly decided between Config Server as intermediary or direct secret manager access per application.
- [ ] Selected Vault or CredHub matching the platform and operational capabilities.
- [ ] Agreed on path/credential naming conventions by application and profile.
- [ ] Configured the right Vault mount and KV version if using Vault.
- [ ] Verified backend support for profiles, labels, and mappings in the target version.
- [ ] Config Server uses a workload identity and read-only policies scoped to required secrets.
- [ ] Both client-to-Config-Server and Config-Server-to-backend connections use TLS.
- [ ] No plaintext tokens, passwords, or private keys stored in Git.
- [ ] Auditing, rotation, revocation, and ownership defined for each secret.
- [ ] Identified which secrets are static and which require leases/renewals.
- [ ] Tested backend failures, missing secrets, and fail-fast/fallback behavior.
- [ ] Verified that refresh/redeploy updates values across all instances.
- [ ] Logs, Actuator, traces, and heap dumps do not leak secrets.

Vault and CredHub keep secrets out of configuration repositories and provide authentication, authorization, auditing, and secret lifecycle management. When integrating them with Spring Cloud Config, the team must clarify whether Config Server or applications access the backend, restrict permissions as needed, and control value distribution to clients. Combining a secret manager with validation, TLS, rotation, and resilience testing keeps centralized configuration secure and consistent in operation.
