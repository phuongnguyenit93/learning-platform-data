# Authenticating with Environment-Appropriate Tokens or Workload Identities

HashiCorp Vault can store secrets and deliver them to Spring Boot applications via Spring Cloud Vault or to Spring Cloud Config Server via its Vault backend. Before reading secrets, the component connecting to Vault must prove its identity using an authentication method. Two common choices are **Vault tokens** and **workload identities** issued by the runtime environment such as Kubernetes or cloud IAM.

Choosing the right authentication method avoids embedding long-lived credentials in images or Git, restricts read permissions by application and environment, and supports revoking or rotating identities when workloads change. You must distinguish Config Server's identity when it reads Vault from a Config Client's identity when the client connects directly to Vault: these are two separate connections and two separate authorization decisions.

## 1. Authentication and Authorization in Vault

Vault authenticates callers through an auth method. Upon successful authentication, Vault issues a token bound to policies and a defined lifetime. That token is used to call APIs that read secrets or perform actions allowed by the policy.

Basic flow:

1. A workload or operator presents credentials/identity proof to Vault.
2. Vault verifies the credentials against the enabled auth method.
3. Vault maps the identity to a corresponding role and policies.
4. Vault issues a token with a TTL and granted permissions.
5. The application uses the token to read secrets within the policy's scope.
6. The token is renewed or re-logged in according to the configured lifecycle.

**Authentication** establishes who the caller is. **Authorization** determines which paths the caller may read, such as `orders-service` secrets in the `prod` environment. Holding a valid token does not mean that token can read every secret in Vault.

```mermaid
sequenceDiagram
    participant App as Spring Boot workload
    participant Auth as Vault auth method
    participant Vault as Vault server
    App->>Auth: Credential / workload identity proof
    Auth->>Vault: Validate identity and role binding
    Vault-->>App: Short-lived Vault token + policies
    App->>Vault: Read permitted secret path
    Vault-->>App: Secret data
```

## 2. Choosing Between Tokens and Workload Identities

The two approaches have different characteristics:

| Criterion | Token authentication | Workload identity |
|---|---|---|
| Identity proof | Pre-issued Vault token or token supplied by a bootstrap system. | Identity proof from runtime, such as a Kubernetes service account JWT or cloud IAM identity. |
| Credential storage | Requires protecting the token and its lifecycle. | Usually avoids baking long-lived Vault tokens into images; the runtime provides proof to log in. |
| Best suited for | Local development, simple setups, integrations with an existing secure token issuance flow. | Kubernetes, VMs, or clouds with managed workload identity/IAM. |
| Operations | Requires issuing, distributing, renewing, and revoking tokens. | Requires configuring role bindings, trust relationships, and workload permissions. |
| Primary risk | Token leaked or granted overly broad TTL/permissions. | Overly broad role bindings or spoofed/misused runtime identities. |

Workload identity is not automatically secure if a Vault role lets any service account or any workload in a namespace read the same set of secrets. You must bind the identity to the exact namespace, service account, audience, cloud role, or workload attributes, and attach least-privilege policies.

## 3. Token Authentication in Spring Cloud Vault

Token authentication is appropriate when an external system provisions a Vault token to the application via a secret manager, Vault Agent, or controlled bootstrap workflow. With Spring Cloud Vault and the Config Data API, a basic configuration can look like:

```yaml
spring:
  application:
    name: orders-service
  config:
    import: "vault://"
  cloud:
    vault:
      uri: https://vault.internal:8200
      authentication: TOKEN
      token: ${VAULT_TOKEN}
      kv:
        backend: secret
        default-context: application
```

In this example:

- `spring.config.import: "vault://"` tells Spring Cloud Vault to load configuration from Vault.
- `spring.cloud.vault.uri` specifies the Vault endpoint.
- `authentication: TOKEN` selects the token auth method.
- `token` receives the token from an environment variable provided by the runtime.
- `kv.backend` specifies the mount of the KV secrets engine.

Exact property names and behaviors may vary across Spring Cloud Vault versions. Use a dependency/release train compatible with Spring Boot and consult your project version's reference documentation when additionally configuring namespaces, auth mounts, or TLS.

Never place real tokens directly in `application.yml`, source code, Dockerfiles, container images, or command-line flags exposed in process listings. Environment variables are just one delivery mechanism; in production, prefer reading tokens from a protected secret mount or Vault Agent sink governed by platform policy.

## 4. Issuing Least-Privilege Tokens

Tokens used by applications should carry policies that only allow reading the required paths. Never use a root token for Config Server or Config Clients. Root tokens are reserved for emergency administrative actions and must be tightly protected and audited separately.

Example policy allowing `orders-service` to read only KV v2 secrets in production:

```hcl
path "secret/data/orders/prod/*" {
  capabilities = ["read"]
}
```

If an application needs to list metadata paths, grant only the genuinely necessary metadata permissions on the exact path; do not grant broad `list` across the entire mount simply because a library queries secrets.

Tokens should be issued with:

- Policies scoped to the exact application and environment.
- Short TTLs matching operational lifetime and renewal capabilities.
- Minimal renew/self-lookup permissions if the application manages token lifecycles.
- No permissions to create policies, mint arbitrary tokens, or read other applications' secrets.
- Audit devices enabled to trace authentication events and secret reads.

Vault tokens may be service tokens or other token types depending on architecture. Understand TTL, renewable, orphaning, and accessor semantics as used in your organization; do not assume every token auto-renews or lasts indefinitely.

## 5. Token Lifecycle, Renewal, and Revocation

Time-limited tokens limit blast radius if a credential is compromised. The application or token management layer must handle tokens nearing expiration, expired tokens, and revoked tokens.

A typical lifecycle:

1. Obtain the token via a secure bootstrap flow.
2. Use the token to read secrets permitted by policy.
3. Renew the token if it is renewable and policy allows it.
4. If the token cannot be renewed or has expired, re-authenticate via the configured auth method.
5. When a workload is deleted or suspected of compromise, revoke its tokens/credentials and issue a new identity.

Spring Cloud Vault has session/token management mechanisms depending on auth method and version. If supplying a static token via `spring.cloud.vault.token`, you need an external process to update the token when replaced; rotating the secret in a secret store does not automatically cause a running process to re-read the new value.

Vault Agent can handle Auto-Auth, renewal, and writing tokens to a protected sink. This pattern separates login from the application, but requires clear configuration of file permissions, sink access, and how the application reads the token. Do not give unrelated processes read access to the token sink.

## 6. AppRole When Native Workload Identity Is Unavailable

AppRole is an authentication method for machines or applications lacking a suitable identity provider. AppRole typically uses two components:

- `role_id`: identifier of the role.
- `secret_id`: secret credential proving the workload is authorized to log in with that role.

Example Spring Cloud Vault configuration:

```yaml
spring:
  config:
    import: "vault://"
  cloud:
    vault:
      uri: https://vault.internal:8200
      authentication: APPROLE
      app-role:
        role-id: ${VAULT_ROLE_ID}
        secret-id: ${VAULT_SECRET_ID}
```

`role_id` is not necessarily secret, whereas `secret_id` must be protected as a credential. Restrict SecretID TTL, usage limits, and CIDR bounds where appropriate; consider response wrapping to deliver SecretID once over a secure channel.

Never bake `secret_id` into container images or commit it to Git. When using AppRole, maintain procedures for issuing, distributing, revoking, and rotating SecretIDs. In environments with Kubernetes or cloud workload identity, prefer auth methods tied directly to runtime identity to reduce static secret distribution.

## 7. Kubernetes Workload Identity

In Kubernetes, Vault can authenticate workloads using service account JWTs. Pods send their service account token to Vault; Vault verifies the JWT via the configured Kubernetes auth method and checks role bindings.

A role should bind at minimum:

- Allowed service account names, such as `orders-service`.
- Specific namespaces, such as `production`.
- Audience matching Vault if the cluster and auth configuration enforce audience binding.
- Policies granting read access only to that application and environment's secrets.
- Reasonable token TTL.

Example role configuration on Vault:

```bash
vault write auth/kubernetes/role/orders-prod \
  bound_service_account_names=orders-service \
  bound_service_account_namespaces=production \
  policies=orders-prod \
  ttl=1h
```

This is an illustrative command for the default Kubernetes auth mount named `kubernetes`. If the auth method is mounted at another path, adjust the path accordingly. The Vault administrator must also configure the Kubernetes auth method so Vault can verify cluster service account JWTs.

Example client configuration:

```yaml
spring:
  application:
    name: orders-service
  config:
    import: "vault://"
  cloud:
    vault:
      uri: https://vault.internal:8200
      authentication: KUBERNETES
      kubernetes:
        role: orders-prod
```

Spring Cloud Vault normally reads the service account token from the default pod location; if the cluster uses a custom token path, configure the token file property according to your library version. Do not mount a single broad-privilege service account token across multiple applications. Each workload should have its own service account, and Vault roles must bind the exact namespace/service account.

## 8. Cloud Workload Identities

In the cloud, applications can authenticate to Vault using platform-managed identities instead of storing a long-lived Vault token in configuration.

| Platform | Typical Identity Mechanism | Attributes to Bind |
|---|---|---|
| AWS | IAM auth, workload role, or instance profile | IAM role ARN, account, region, and role binding conditions in Vault. |
| Azure | Azure auth based on managed identity/service principal | Tenant, subscription, resource, and allowed identity. |
| Google Cloud | GCP IAM auth or identity from workload/compute service account | Project, service account, instance/workload attributes, and matching audience. |
| Kubernetes | Kubernetes auth with service account JWT | Namespace, service account name, and audience. |

Cloud auth methods must first be enabled and configured on Vault. The workload must possess the right cloud role/managed identity; the Vault role must map that identity to a narrow policy. Simply running on AWS, Azure, or GCP does not grant secret read access unless Vault trusts the identity and attaches a policy.

Authentication mode names and exact properties in Spring Cloud Vault depend on version. Check the auth method enum and provider configuration for your release train; do not copy AWS IAM settings to Azure or GCP because each provider signs requests and verifies identities differently.

## 9. Distinguishing Config Server Identity from Config Client Identity

There are two common architectures when combining Vault with Spring Cloud Config:

**Config Server reads Vault:** Config Server uses the Vault backend to fetch secrets and return configuration to clients. In this model, Config Server is the workload authenticating to Vault. Config Clients authenticate separately to Config Server using HTTP Basic, OAuth2, mTLS, or another suitable mechanism. Not every client needs Vault credentials.

**Config Clients read Vault directly:** each application integrates Spring Cloud Vault and authenticates to Vault itself to read its own secrets. In this model, each client needs its own workload identity or token and its own Vault policy.

| Question | Config Server Reads Vault | Config Client Reads Vault Directly |
|---|---|---|
| Who authenticates to Vault? | Config Server. | Each Config Client. |
| Vault policies attach to | Config Server's workload or server identity. | Each application's individual identity. |
| Who enforces per-app read permissions? | Config Server needs internal policies so it doesn't return another app's secrets; Vault may only see the server's shared identity. | Vault can enforce policies directly per client workload identity. |
| Where do Vault credentials live? | Config Server runtime or a Vault Agent beside the server. | Each client's runtime or corresponding agent. |
| Best suited when | You want centralized secret access and control via Config Server. | You want each workload to read secrets directly with its own policy. |

If Config Server uses a single shared Vault identity permitted to read all secrets, enforce strict authorization at Config Server by application/profile and secure its endpoints. If Vault itself must verify each workload's distinct identity, direct client access or a well-designed token exchange/identity propagation model is more appropriate.

## 10. TLS, Namespaces, and Auth Mount Paths

Workload authentication does not replace verifying the Vault server. Connections to production Vault should use HTTPS and proper truststores/certificates:

```yaml
spring:
  cloud:
    vault:
      uri: https://vault.internal:8200
      ssl:
        trust-store: file:/run/secrets/vault-truststore.jks
        trust-store-password: ${VAULT_TRUSTSTORE_PASSWORD}
```

Detailed TLS properties depend on the Spring Cloud Vault version and HTTP client. Only disable certificate verification in isolated test environments; never disable TLS checks to bypass certificate errors in production.

Some Vault Enterprise environments use namespaces. Clients must send the exact namespace where the auth mount, role, and secret engine are configured. A wrong namespace can cause errors stating the auth mount, role, or secret path was not found even when the token/identity is valid in another namespace.

Auth methods can be mounted at default paths like `auth/kubernetes` or custom paths. When changing the mount path, update the client configuration accordingly. Manage these three concepts separately: Vault server URI, namespace, and auth mount path; they solve different parts of routing and authentication.

## 11. Attaching Policies by Application and Environment

A clear path convention helps restrict read access. Example KV v2 mount named `secret` containing:

```text
secret/
├── orders/
│   ├── dev/
│   └── prod/
└── inventory/
    ├── dev/
    └── prod/
```

Policy for the orders production workload:

```hcl
path "secret/data/orders/prod/*" {
  capabilities = ["read"]
}
```

Policy for orders development:

```hcl
path "secret/data/orders/dev/*" {
  capabilities = ["read"]
}
```

Do not attach both policies to one identity if the workload only needs one environment. Likewise, do not grant `secret/data/*` to every service just to simplify configuration.

With KV v2, the API path uses a `data` segment for secret contents and `metadata` for metadata/listing. Policies must match the secrets engine version. If an application only reads a known path, prefer granting `read` on the exact data path; add metadata permissions only when actually required by operations.

## 12. Fail-Fast, Optional Imports, and Authentication Error Handling

With Spring Cloud Vault Config Data, `spring.config.import: "vault://"` requires loading configuration from Vault during config loading. If Vault is a mandatory source, leave the import without `optional:` so the application catches authentication or access errors immediately at startup.

Only use:

```yaml
spring:
  config:
    import: "optional:vault://"
```

when the application can operate safely without secrets from Vault. If missing secrets cause wrong database connections or broken access controls, allowing startup to continue can mask configuration errors and leave the service running in an unsafe state.

Common errors:

| Error | Causes to Check |
|---|---|
| `permission denied` | Token authenticated, but policy denies reading the path. |
| `invalid token` or `token expired` | Wrong token, expired, revoked, or not renewed. |
| Kubernetes login rejected | Wrong role, namespace, service account, JWT, or audience. |
| AppRole login failed | Wrong RoleID/SecretID, expired, usage limit exhausted, or mismatched role. |
| Cloud IAM login failed | Workload lacks IAM role, mismatched claim/metadata, or wrong request signing. |
| Secret not found | Wrong Vault namespace, KV mount, KV version, or secret path. |
| TLS handshake failed | Incorrect truststore, CA chain, hostname, or certificate. |
| Works on one instance but fails on another | Inconsistent credentials, namespace, truststore, auth mount, or policy. |

Distinguish authentication errors from authorization errors: authentication errors occur when Vault rejects the identity proof; authorization errors typically happen after obtaining a token when that token lacks capabilities on the requested path.

## 13. Verification and Operations Workflow

Before promoting an application to production, verify in sequence:

1. Determine which component connects directly to Vault: Config Server or each Config Client.
2. Choose the auth method matching the environment: token, AppRole, Kubernetes, or cloud IAM.
3. Enable the auth method and create roles on the right Vault namespace/mount path.
4. Bind roles to specific identities and attach read-only policies for the required application/environment.
5. Configure HTTPS, truststores, Vault URI, and namespace for the workload.
6. Provision credentials securely; never bake tokens or SecretIDs into images/Git.
7. Test login, token TTL/renewal, and read permissions on required paths.
8. Verify clients receive only the right secrets; confirm logs contain no tokens or plaintext.
9. Test revoking credentials or restarting workloads to verify recovery procedures work.
10. Record roles, policy versions, auth methods, owners, and rotation schedules for auditing.

When investigating incidents, record the auth method, role, namespace, mount path, workload identity, and denied path. Do not place tokens, SecretIDs, full JWTs, or secret contents into support tickets or logs.

## 14. Summary

- Vault authenticates callers via tokens or workload-identity auth methods, then issues tokens bound to policies and TTLs.
- Token authentication is simple but requires processes to distribute, renew, revoke, and protect tokens.
- Workload identities like Kubernetes service accounts or cloud IAM reduce static credentials; Vault roles must still bind identities accurately.
- Spring Cloud Vault can use `authentication: TOKEN`, `APPROLE`, or `KUBERNETES` depending on environment and version.
- Never use a root token for applications; issue policies allowing reads only on paths of the exact application and environment.
- Distinguish Config Server reading Vault from Config Clients reading Vault directly; the two architectures have different identities and authorization boundaries.
- Protect HTTPS, namespaces, auth mount paths, secret mounts, and token renewal; never write credentials or plaintext into logs.
- Check authentication, authorization, TLS, and secret paths separately to pinpoint the exact cause when Vault rejects a request.
