# Least-Privilege Policies, Namespaces, and Secret Access Boundaries

When Spring Cloud Config Server uses HashiCorp Vault as a backend, Config Server reads configuration values and secrets from Vault and distributes them to Config Clients. This design creates an important security boundary: Vault authenticates Config Server's identity and restricts which paths the server may read; Config Server, in turn, authenticates clients and decides which applications are permitted to receive each configuration group.

You should not issue a Vault token with read access to all secrets for Config Server and assume every Config Client can only see its own data. Clients normally do not authenticate directly to Vault in this model. If Config Server has broad permissions, it can become an intermediary capable of exposing secrets across multiple applications. You must design policies, namespaces, runtime identities, and authorization on both sides.

## 1. Learning Objectives

After this lesson, you will be able to:

- Describe the access boundaries between Config Client, Config Server, and Vault.
- Design Vault ACL policies following the principle of least privilege.
- Distinguish KV v1 and KV v2 policy paths, specifically the `/data/` and `/metadata/` segments.
- Separate secrets by application, profile, and environment group.
- Explain Vault namespaces and version support limitations.
- Provision Config Server's identity using an appropriate token or workload authentication method.
- Prevent Config Clients from reading another application's secrets through Config Server.
- Safely audit, rotate tokens, back up, and verify access permissions.

## 2. Security Boundaries of the Config Server – Vault Model

In the common model, Config Server is the only component connecting to Vault. Config Clients call Config Server over HTTP(S), while Config Server uses its own identity to read secrets.

```mermaid
flowchart LR
    ClientA[Config Client: orders] -->|HTTPS + client authentication| Config[Config Server]
    ClientB[Config Client: payments] -->|HTTPS + client authentication| Config
    Config -->|Vault token / workload identity| Vault[Vault namespace]
    Vault --> Policy[ACL policy: allowed secret paths]
    Policy --> Secrets[(KV secrets)]
    Config -->|Environment only for authorized application| ClientA
    Config -->|Environment only for authorized application| ClientB
```

There are two separate authorization layers:

1. **Vault → Config Server:** Vault verifies Config Server's identity and ACL policies to determine which paths the server can read.
2. **Config Server → Config Client:** Config Server authenticates the client and restricts which application/profile/label the client may request.

Vault policies do not automatically apply per Config Client if clients do not call Vault directly. Vault sees Config Server's identity, not necessarily the identity of the end application requesting configuration.

For example, if Config Server holds a token able to read `kv/data/orders/*` and `kv/data/payments/*`, an improperly protected client could try requesting `/payments/prod` even though it is `orders`. Therefore, you must protect the Config Server API with authentication/authorization and consider isolating Config Server instances or Vault identities by trust boundary.

## 3. Principle of Least Privilege in Vault

Vault ACL policies deny ungranted operations by default. Policies should grant only the necessary capabilities for the exact paths and identities.

Common capabilities:

| Capability | Meaning | Needed by Config Server to read secrets? |
| --- | --- | --- |
| `read` | Read data at the path | Yes, if the backend needs to retrieve values |
| `list` | List child paths/keys | Grant only if the actual flow requires listing |
| `create` | Create new data | Not needed for a read-only Config Server |
| `update` | Write or update data | Not needed for a read-only Config Server |
| `delete` | Delete data | Not needed for a read-only Config Server |
| `sudo` | Permit certain privileged operations | Do not grant to standard Config Server runtimes |

A read-only policy normally does not need `create`, `update`, `delete`, or `sudo`. Nor should you grant `list` across an entire mount if the server only needs to read known paths. `list` can reveal secret names and application structure even when values are not read.

Separate identities by duty:

- Config Server runtime: read only the paths it needs to distribute.
- Secret update pipeline: write only the paths it manages.
- Vault operators: administer auth methods, policies, namespaces, and secret engines under approved roles.
- Backup/restore workflows: dedicated permissions, never reusing Config Server's runtime token.

Never use a root token in applications, containers, CI/CD, or configuration files. Root tokens are reserved for special bootstrap/administrative tasks and must be protected under Vault governance procedures.

## 4. Understanding KV v1 and KV v2 Paths

Before writing policies, identify which KV version the secret engine uses. The same secret can have different API paths between KV v1 and KV v2.

Suppose the mount path is `kv` and the logical secret is `orders/prod`.

| Aspect | KV v1 | KV v2 |
| --- | --- | --- |
| Data path in ACL/API | `kv/orders/prod` | `kv/data/orders/prod` |
| Metadata path | No KV v2 metadata layer | `kv/metadata/orders/prod` |
| Reading values | `read` on secret path | `read` on path with `/data/` |
| Listing secrets | `list` on corresponding path | `list` on `/metadata/` path |
| Data versioning | No KV v2 version history | Supports versions, soft delete, and metadata per configuration |

The CLI command `vault kv get -mount=kv orders/prod` hides the `/data/` portion of the KV v2 API. When writing ACL policies, use the exact API path rather than mechanically copying the path shown in CLI commands.

Example KV v2 policy:

```hcl
path "kv/data/orders/prod" {
  capabilities = ["read"]
}
```

This policy only allows reading the `orders/prod` secret on the `kv` mount. It does not allow reading `payments/prod`, nor does it allow creating, modifying, or deleting secrets.

With KV v1, the corresponding path would be:

```hcl
path "kv/orders/prod" {
  capabilities = ["read"]
}
```

Before applying policies, confirm the mount path, KV version, and how Spring Cloud Config constructs paths from application/profile. Do not assume `secret` is the mount name in every environment.

## 5. Designing Paths by Application and Profile

A manageable organization separates shared configuration, application-specific configuration, and environment-specific configuration.

Example KV v2 mount named `kv`:

```text
kv/
├── application
├── orders/
│   ├── default
│   ├── dev
│   └── prod
└── payments/
    ├── default
    ├── dev
    └── prod
```

Meaning:

- `application`: shared properties if the team intentionally shares them.
- `orders/default`: baseline secrets for `orders`.
- `orders/prod`: secrets specific to `orders` in production.
- `payments/prod`: secrets specific to `payments` in production.

Spring Cloud Config's Vault backend provides properties such as `backend`, `default-key`, `profile-separator`, and `kv-version` to control the mount, default key, profile joining, and KV version. Example:

```yaml
spring:
  cloud:
    config:
      server:
        vault:
          host: vault.example.internal
          port: 8200
          scheme: https
          backend: kv
          kv-version: 2
          default-key: application
          profile-separator: /
```

This is an illustrative configuration. The exact paths queried by Config Server depend on the Spring Cloud Config version and how `profile-separator` is set. Inspect endpoints and backend logs in a test environment before authoring production policies.

Do not use a catch-all shared path like `kv/data/shared/*` for all secrets simply because multiple services share a few properties. If shared secrets are truly needed, define an owner, consumer list, and scoped read permissions; if only non-sensitive configuration is needed, consider keeping it in Git.

## 6. Example ACL Policy for a Single Application

Suppose Config Server only serves the `orders` application and needs to read:

- Baseline `application` secrets.
- Baseline secrets for `orders`.
- Profile-specific secrets `orders/prod`.

With a KV v2 mount `kv`, the policy can be:

```hcl
path "kv/data/application" {
  capabilities = ["read"]
}

path "kv/data/orders/default" {
  capabilities = ["read"]
}

path "kv/data/orders/prod" {
  capabilities = ["read"]
}
```

This policy does not grant read access to `kv/data/payments/prod`. If the actual backend reads paths with a different structure, adjust strictly to the observed requests. Do not broaden it to:

```hcl
path "kv/data/*" {
  capabilities = ["read"]
}
```

unless there is an approved reason and the trust boundary genuinely requires whole-mount read access. Broad wildcards amplify the impact if Config Server is compromised or if authorization at the Config Server layer is misconfigured.

If the backend needs to list secrets, grant `list` only on the specific KV v2 metadata paths required. For example:

```hcl
path "kv/metadata/orders/*" {
  capabilities = ["list"]
}
```

Only add this rule after confirming the backend or administrative workflow truly needs list. Do not grant broad `list` on `kv/metadata/*` out of habit.

## 7. Shared Policies for Multiple Applications: Boundary Considerations

A Config Server serving multiple applications may need to read multiple paths. You can create a policy listing specific paths:

```hcl
path "kv/data/application" {
  capabilities = ["read"]
}

path "kv/data/orders/*" {
  capabilities = ["read"]
}

path "kv/data/payments/*" {
  capabilities = ["read"]
}
```

This policy is scoped to certain application branches yet still lets Config Server's token read secrets for both `orders` and `payments`. It is only appropriate if Config Server is trusted as a shared secret broker and the Config Server API enforces sufficiently strict authorization.

If stronger boundaries are needed, consider:

- Separate Config Server instances or deployments for application groups with different trust levels.
- A dedicated Vault identity/policy per Config Server deployment.
- Dedicated namespaces per tenant or domain if Vault Enterprise is in use.
- Not distributing secrets via Config Server if applications can fetch them directly from Vault using their own workload identities and the architecture permits it.

Do not treat `spring.application.name` in a request as proof of identity. Clients can alter request URLs if Config Server does not authenticate clients and restrict which applications each client is allowed to request.

## 8. What Is a Namespace in Vault?

Vault Enterprise supports namespaces to create logical administrative and data boundaries. Each namespace can have its own auth methods, policies, secret engines, entities, and configuration. Namespaces allow multiple teams or tenants to share a Vault cluster while isolating management spaces.

Example structure:

```text
root
├── platform
│   ├── orders
│   │   └── kv (secret engine)
│   └── payments
│       └── kv (secret engine)
└── shared-services
    └── kv (secret engine)
```

Namespace `platform/orders` can have its own `kv` mount and policies; namespace `platform/payments` can also have a mount named `kv`, yet its data and policies are managed inside a separate namespace.

A namespace is not merely a directory prefix. It is a Vault administrative and access context. The same mount path like `kv` in two different namespaces does not mean the same secret engine or the same data.

Namespaces are a feature of Vault Enterprise and Vault services supporting namespaces; not every Vault OSS edition provides this capability. If your platform does not support namespaces, use mount paths, policies, auth methods, and potentially separate clusters to establish proper boundaries.

## 9. Binding Config Server to the Right Namespace

When Config Server accesses a Vault Enterprise namespace, requests must be sent within the appropriate namespace. Vault uses the `X-Vault-Namespace` header to select the namespace. Spring Cloud Config's Vault backend provides a namespace property in supported versions; exact property names and configuration must be checked against your release's reference documentation.

Illustrative example:

```yaml
spring:
  cloud:
    config:
      server:
        vault:
          host: vault.example.internal
          port: 8200
          scheme: https
          namespace: platform/orders
          backend: kv
          kv-version: 2
```

If no namespace is configured, requests may hit the default/root namespace depending on endpoint and deployment. This can result in `permission denied`, `secret not found`, or reading the wrong data region if policies reside in a different namespace.

Principles:

- Specify the namespace explicitly for each Config Server deployment.
- Do not accept arbitrary namespaces from Config Client request parameters.
- Do not use a token spanning multiple namespaces if the application only needs one namespace.
- Check both the namespace and mount path when investigating errors.
- Document the namespace in operational runbooks, but never document tokens or secrets.

## 10. Namespaces Do Not Replace Policies

Namespaces establish boundaries between administrative domains. Policies still dictate what an identity inside a namespace is allowed to do.

For example:

- Namespace `platform/orders` may contain the `kv` secret engine.
- Policy `orders-config-read` inside that namespace only allows reading `kv/data/application` and `kv/data/orders/*`.
- Config Server's token is granted this policy.
- The token is not automatically allowed to read secrets in namespace `platform/payments`.

Do not place every service in one namespace and grant a whole-mount `read` policy if those services have different trust levels. Conversely, there is no need to create a namespace for every key if applications belong to the same domain, same owner, and share the same security policy. Choose boundaries by tenant, operations team, environment, or sensitivity level.

## 11. Provisioning Config Server's Identity

Config Server must authenticate to Vault to obtain a token or credentials. Common options include:

| Method | Description | Operational Notes |
| --- | --- | --- |
| Token | Config Server receives a pre-issued Vault token | Token needs narrow policy, TTL/renewal, and revocation procedures; avoid broad long-lived tokens |
| AppRole | Workload authenticates with Role ID and Secret ID | Protect Secret ID, restrict response wrapping/TTL, and rotate per policy |
| Kubernetes auth | Pod uses service account token to authenticate to Vault | Bind role to exact namespace, service account, and matching audience |
| Cloud IAM auth | Workload uses cloud provider machine identity | Avoid issuing static credentials; scope roles by workload and environment |
| Vault Agent auto-auth | Agent obtains/renews tokens for the workload and writes to a sink | Protect the sink, file permissions, and token lifecycle |

Actual supported methods depend on the versions of Spring Cloud Config, Spring Vault, and the deployment platform. Choose an auth method officially supported by your release.

Simple development example using a provisioned token:

```yaml
spring:
  cloud:
    config:
      server:
        vault:
          host: vault.example.internal
          port: 8200
          scheme: https
          authentication: TOKEN
          token: ${CONFIG_SERVER_VAULT_TOKEN}
          backend: kv
          kv-version: 2
```

In this example, the token is passed via an environment variable rather than hardcoded in YAML. In production, prefer workload identity or an organization-approved short-lived token issuance mechanism. Never put tokens into Docker images, exposed command-line flags, Git, or logs.

## 12. Restricting Runtime Token Permissions

Config Server's token only needs capabilities to read the paths Config Server actually serves. Do not grant permissions to manage auth methods, create policies, mount secret engines, or read system endpoints unless required by the application.

Example creating a KV v2 policy:

```bash
vault policy write orders-config-read orders-config-read.hcl
```

Then attach the policy to the workload identity through the chosen auth method. The illustrative command only creates the policy; how the policy binds to a role/token depends on the auth method.

Recommended constraints:

- Short token TTL aligned with renewal capability and operations.
- Ability to revoke the token if Config Server is compromised.
- Policy has no `write`, `delete`, `sudo`, or `root` unless an approved exception exists.
- Auth role binds exact workload identity, namespace, and service account.
- Each environment has a distinct identity to limit impact if credentials leak.
- Monitor token renewals, expirations, and authentication failures.

If using Vault Agent, secure the sink file and ensure only the Config Server process can read its own token. Never mount a single shared administrative token across all Pods.

## 13. Protecting the Config Server – Config Client Boundary

This is the most critical point when Vault sits behind Config Server. Vault policies control the token Config Server uses; they do not automatically filter responses by Config Client identity.

Insecure example:

1. Config Server holds a token able to read `kv/data/orders/*` and `kv/data/payments/*`.
2. Config Server exposes its configuration endpoint without requiring authentication.
3. A client can call `/payments/prod` and receive payment secrets.

Required safeguards:

- Enable authentication on Config Server using an appropriate mechanism such as OAuth2 resource server, mTLS, or a platform-supported mechanism.
- Identify the client principal/service identity and map it to its allowed application list.
- Prevent clients from arbitrarily choosing any application/profile/label outside their permissions.
- Restrict network access to Config Server; only approved workloads should connect.
- Protect Actuator, refresh, and diagnostic endpoints.
- Use TLS/mTLS on client–server and server–Vault connections per security requirements.
- Never log secrets in response logs, traces, exceptions, or metric labels.

If per-application authorization cannot be implemented inside a shared Config Server, split Config Server deployments and Vault policies by trust boundary. This is usually a clearer choice than trying to infer authorization solely from the application name in the URL.

## 14. Secret Versioning and Change Lifecycle

KV v2 retains multiple secret versions according to engine configuration. This supports reviewing versions, soft deletes, and version recovery within retention limits. However, versioning does not replace Vault backups and does not automatically create a Git-like review workflow.

When changing a secret:

1. Identify the owner and reason for change.
2. Write the new secret via a pipeline or controlled administrative workflow.
3. Verify policies and that applications can receive the secret.
4. Trigger refreshes or rollouts in the manner supported by the application.
5. Verify Config Server reads the right version and clients applied it.
6. Monitor connectivity, authentication, and business errors.
7. Revoke the old secret after an appropriate transition window.

Do not assume Config Server detects every Vault change instantaneously. Refresh behavior depends on the backend, read timing, caching, client refresh, and how beans consume values. For critical secrets, actively trigger refreshes and verify each instance.

## 15. Auditing and Access Monitoring

Vault audit devices record request and response metadata for investigations. Audit logs may contain paths, operations, identities, and metadata; do not treat audit logs as a safe storage location for secret values.

What to monitor:

- Config Server identities logging into Vault and token renewals.
- Paths read and capabilities exercised.
- `permission denied` events or out-of-policy path accesses.
- Changes to policies, auth roles, namespaces, and secret engines.
- New secret versions, delete/undelete operations, and retention changes.
- TLS errors or Vault connectivity failures.
- Which application and client principal Config Server served configuration to.

Audit logs must be protected against unauthorized modification/deletion, retained per policy, and restricted in access. Audit configuration should avoid recording unnecessary sensitive data and comply with organizational policy.

## 16. Testing Policies Before Deployment

Vault provides a command to inspect a token's capabilities on a specific path:

```bash
vault token capabilities kv/data/orders/prod
```

The command returns the capabilities the current token holds on that path. During testing, use a token from the exact Config Server role, not a root token, because root token results do not reflect runtime permissions.

Cases to test:

| Check | Expected Result |
| --- | --- |
| Read `kv/data/orders/prod` | `read` allowed |
| Read `kv/data/payments/prod` with orders-only policy | `deny` |
| Write `kv/data/orders/prod` with Config Server token | `deny` |
| Delete secret with Config Server token | `deny` |
| List unnecessary metadata paths | `deny` |
| Access the same mount in another namespace | `deny` if token is not authorized in that namespace |

Beyond ACL checks, call Config Server using the `orders` client identity and attempt to request the `payments` application. The request must be rejected at the Config Server layer if the client is unauthorized. This test proves the end-to-end boundary rather than Vault policies alone.

## 17. Backup and Recovery

Policies and namespaces only matter if required data, auth methods, and configuration can be recovered. A backup plan should cover:

- Secret data and version metadata.
- ACL policies and auth roles/methods needed to reissue tokens.
- Namespaces, mount paths, and secret engine configuration.
- Audit configuration and required operational metadata.
- Snapshots/storage backups matching the Vault architecture in use.

With Integrated Storage (Raft), take snapshots following Vault guidance, store them in an isolated location, encrypt them, and restrict access. With other storage backends, use the backup/restore procedures for that backend and Vault version.

Test restoring into an isolated environment. After restoring, verify:

1. Namespaces and secret engines exist.
2. Required secret versions remain readable.
3. Policies and auth methods were restored properly.
4. Config Server can authenticate with the new runtime identity.
5. Tokens can read only permitted paths.
6. Config Server serves the right application/profile and does not leak secrets to other applications.

Replication improves availability; backups enable recovery when data is deleted or corrupted. The two mechanisms do not replace each other.

## 18. Troubleshooting Common Errors

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Vault returns `permission denied` | Policy missing capability or wrong path | Check KV version, mount path, `/data/`, and namespace |
| Secret exists but Config Server reports not found | Wrong namespace, backend mount, application/profile, or profile separator | Inspect request paths in logs and test with Vault CLI/API |
| Able to read another application's secrets | Overly broad policy or missing Config Server authorization | Narrow ACLs and test client principal/application mapping |
| KV v2 policy denies reads | Policy uses CLI path instead of API path with `/data/` | Update policy to `mount/data/secret-path` |
| `list` denied | Backend or admin operation needs metadata listing | Grant `list` only on a narrow metadata path if truly needed |
| Token expired | Incorrect TTL/renewal or auto-auth configuration | Check auth method, token renewal, and Vault Agent |
| AppRole login failed | Wrong Role ID/Secret ID, expired, or role constraints mismatched | Check secret injection, wrapping TTL, and role constraints |
| Pod accesses wrong namespace | Incorrect namespace header/property | Check Config Server namespace and identity provisioned in that namespace |
| Config Client receives stale configuration | Config Server hasn't read new version or client hasn't refreshed | Check Vault value, Config Server response, refresh event, and bean lifecycle |
| Audit log missing requests | Audit device inactive or log sink failing | Check audit device status, storage, and alerts |

Never fix `permission denied` by granting `root` or `*`. Identify the exact denied operation/path and add only the minimum required capability.

## 19. Policy and Namespace Rollout Workflow

1. **Classify secrets:** determine what data truly belongs in Vault, its owners, and its consumers.
2. **Choose boundaries:** decide mount paths, namespaces, and separation by application/environment.
3. **Choose KV version:** confirm KV v1/v2 and desired retention/versioning.
4. **Design paths:** document exact paths Config Server will read for application, default profile, and active profiles.
5. **Author policies:** grant only `read` on required paths; add `list` on narrow metadata paths only if proven necessary.
6. **Create auth identity:** use workload identity, AppRole, or token per policy; never use a root token.
7. **Configure Config Server:** set backend, namespace, KV version, and auth method matching your release.
8. **Protect client boundary:** enable authentication/authorization and restrict which applications each client can request.
9. **Test denial:** confirm secrets outside allowed paths, namespaces, or applications cannot be read.
10. **Enable auditing and monitoring:** track logins, path accesses, policy denials, and secret changes.
11. **Establish rotation/backups:** define TTLs, token renewal, secret version retention, snapshots, and restore tests.
12. **Verify after refresh:** inspect Config Server responses, Config Client Environments, and bean behavior on each instance.

## 20. Production Checklist

- [ ] Config Server uses a dedicated Vault identity, not a root token.
- [ ] ACL policies grant only the necessary paths and capabilities.
- [ ] Config Server runtime has no `create`, `update`, `delete`, or `sudo` unless an approved exception exists.
- [ ] KV v1 and KV v2 are properly distinguished, using `/data/` and `/metadata/` paths accordingly.
- [ ] `list` is granted only on narrow metadata paths when needed.
- [ ] Secrets are separated by application, profile, and sensitivity level.
- [ ] Namespaces are configured explicitly if supported by Vault Enterprise.
- [ ] Arbitrary namespaces or secret paths are not accepted from Config Clients.
- [ ] Auth method binds workload identity and has appropriate token TTL/renewal.
- [ ] Tokens, AppRole Secret IDs, and private credentials are not in Git, images, or logs.
- [ ] Config Server authenticates clients and restricts which applications/profiles clients can request.
- [ ] Tested the `orders` client requesting `payments` secrets and confirmed rejection.
- [ ] Config Server–Vault and Config Client–Config Server connections are protected with TLS as required.
- [ ] Audit devices and denied-access alerts are active.
- [ ] Procedures exist to rotate tokens, certificates, and secrets.
- [ ] Backups/snapshots exist and restores have been tested.
- [ ] Verified that refreshes deliver new secrets to the right application and instances.

## 21. References

- [Spring Cloud Config — Vault Backend](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/vault-backend.html)
- [HashiCorp Vault — Policies](https://developer.hashicorp.com/vault/docs/concepts/policies)
- [HashiCorp Vault — Namespaces](https://developer.hashicorp.com/vault/docs/enterprise/namespaces)
- [HashiCorp Vault — KV Secrets Engine Version 2](https://developer.hashicorp.com/vault/docs/secrets/kv/kv-v2)
- [HashiCorp Vault — Authentication](https://developer.hashicorp.com/vault/docs/auth)
- [HashiCorp Vault — Audit Devices](https://developer.hashicorp.com/vault/docs/audit)
