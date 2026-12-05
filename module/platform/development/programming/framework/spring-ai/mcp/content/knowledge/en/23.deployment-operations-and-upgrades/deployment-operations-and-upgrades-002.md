# Configuring Secrets, Service Accounts, and OS Least Privilege

## Objectives and Context

Within the **Deployment, Operations, and Upgrades** chapter of the **SPRING_AI_MCP** module, this lesson focuses on three closely coupled layers of defense: **secrets management**, **service/workload identity**, and **operating system least privilege**.

Spring AI implements Model Context Protocol connectivity so AI applications can access **tools, resources, and prompts** through a shared contract. In real deployments, an MCP Server may read customer records, query databases, call payment APIs, or spawn local processes. An MCP Client inside a `ChatClient` application may send requests to one or more servers. Those capabilities are safe only when secrets never leak, each workload has its own identity and permissions, and processes/containers are granted no broader privileges than necessary.

**Primary goal:** a bug in a tool handler, a prompt injection, or a compromised external MCP Server **must never automatically open a path to the entire filesystem, credentials, or internal systems**.

After this lesson, you will be able to:

- Distinguish **secret**, **access token**, **OAuth client credential**, **service account**, **end-user principal**, **MCP session**, and **OS permissions**.
- Model threats across **STDIO**, **Streamable HTTP**, and connections between an MCP Server and backends.
- Build a secrets inventory covering **owner, scope, environment, purpose, lifetime, provisioning, and revocation**.
- Use appropriate mechanisms to supply secrets to Spring Boot apps: **secret manager/workload identity**, read-only file mounts, systemd credentials, or controlled environment variables.
- Configure **unprivileged service accounts**, read-only filesystems where appropriate, dedicated writable directories, network egress allowlists, and process limits.
- Understand how securing an **STDIO** process differs from securing a long-running HTTP server service.
- Design **systemd** and **Kubernetes securityContext** templates with practical attention to the JVM, readiness, protocol sessions, and secrets.
- Avoid confusing the host's service account with the **end-user identity** prompting `ChatClient`, or treating an API key as blanket authorization for every tool.
- Safely rotate credentials/certificates, validate configurations during deployment/upgrades, and respond to secret exposure incidents.
- Write negative tests proving a user or process genuinely **cannot** act outside its granted scope.

Running example throughout this lesson: the Spring AI application `support-host` connects to `orders-mcp`. The MCP Server provides `get_order_status` (read) and `cancel_order` (write). The Server needs a credential to call `orders-backend`, but it must not receive full database admin rights, read access to other workloads' credentials, or unrestricted outbound network access.

> **Version note:** Spring AI MCP starters, MCP Java SDK, Spring Boot, OAuth integrations, Linux/systemd versions, Kubernetes, and container runtimes evolve over time. The manifests, Java classes, commands, and HTTP messages below are **architectural and lab templates**; verify exact versions, transports, real APIs, and organizational policies before production use. MCP itself does not define how an OS sets file permissions, how Kubernetes mounts secrets, or how cloud IAM issues tokens. Parts of this material apply to the platform beneath Spring AI rather than a single `@McpTool` annotation feature.

## 1. Trust Boundaries and Accounts to Protect

```mermaid
flowchart LR
    U["End User"] --> H["Spring AI Host<br/>ChatClient + MCP Client"]
    H -->|"OAuth token for MCP resource<br/>over HTTPS"| S["orders-mcp<br/>MCP Server"]
    S -->|"Separate workload credential<br/>or service identity"| B["Orders backend"]
    B --> D["Database / authorized resources"]
    H -. "ToolCallback filtered by permissions" .-> S
    V["Secret manager / identity provider"] -->|"Issues secrets/tokens per policy"| H
    V -->|"Issues separate credential"| S
    OSH["OS/container host sandbox"] --> H
    OSS["OS/container server sandbox"] --> S
```

There are at least **four identity types**:

| Identity | Hypothetical Example | What Does It Prove? | What Does It NOT Prove? |
| --- | --- | --- | --- |
| **End user** | `employee-42` | Who logged in or authorized the task. | Does not automatically grant access to every MCP tool. |
| **MCP Client/workload identity** | `support-host-prod` | Which application is connecting to the MCP Server. | Does not automatically carry the privileges of every end user on the host. |
| **MCP Server workload identity** | `orders-mcp-prod` | Which process is calling the backend/API. | Does not make the server an admin over every database. |
| **OS/service account** | Unix `mcp-orders`, Windows service identity | Which local machine account the process runs under. | Does not identify the chatting user and does not provide OAuth delegation. |

**A process with a valid OS identity can still handle an unauthorized request.** Therefore, never substitute file permissions or service accounts for **application-level authorization by tool, tenant, and object**.

### Secrets and Capabilities Along the Path

- Tokens or credentials the host uses to call the MCP Server over HTTP.
- The credential `orders-mcp` uses to call the orders backend.
- The model provider API key, if the host uses an external provider.
- Signing keys, truststores, and private keys/certificates for TLS or mTLS.
- Database usernames/passwords or IAM permissions that issue database tokens.
- Container registry, deployment agent, and CI/CD credentials.
- Session cookies, refresh tokens, access tokens, or signing materials.
- Local file paths or process environments containing those values.

A prompt injection embedded in a `resources/read` or `tools/call` result **has no legitimate authority to demand credentials be printed**. Yet if the process can read arbitrary environment variables or secret directories and has an arbitrary shell tool, prompt injection combined with a tool flaw can cause a real leak. That is why **code policy + sandboxing + secrets isolation** must work together.

## 2. Secrets, Configuration, and Credentials Are Not the Same Thing

| Data Type | Example | Allowed in Repo/Logs? | How to Manage |
| --- | --- | --- | --- |
| **Non-secret config** | `streamable-http` transport, tool names, port, timeout | Potentially, if it does not expose sensitive topology per policy. | Versioned config, code review. |
| **Static secret** | Backend API key, password | **No** | Secret manager/secure mount, rotate/revoke. |
| **Short-lived credential** | OAuth access token, DB IAM token | **No** | Fetch from identity provider, cache safely with expiry and audience checks. |
| **Private key** | TLS/mTLS signing key | **No** | KMS/HSM or key store, strict access permissions. |
| **Public certificate/JWKS** | Issuer public certificate | Can be public, though trust/version still requires verification. | Pin trust/issuer or manage CA per policy. |
| **Identity name** | `orders-mcp-prod` | Typically non-secret; can still be sensitive. | Manage registration and roles. |
| **Token/session ID** | `Mcp-Session-Id`, cookie | Not always a granting secret, yet still abusable. | Keep out of logs/URLs; bind to principal/session. |
| **MCP tool argument** | `orderId`, `reason` | May contain personal data. | Validate; never treat as credential or principal. |

**Secrets must not appear in tool input schemas**, prompts, or resources—even if a tool is "internal only". If an LLM can populate an `apiKey` field, you have placed authentication inside an untrusted zone.

### Beware of "Encryption" and "Hiding with Base64"

Base64 is encoding, not encryption. A Base64 API key in `application.yml`, a Docker image layer, or a repository is still an exposed secret. Likewise, environment variables do not encrypt values; removing secrets from source code is only **one step**.

## 3. Threat Matrix for MCP Deployments

| Scenario | Risk Source | Consequence | Primary Controls |
| --- | --- | --- | --- |
| Hardcoding model API key in JAR | Build artifact/repo read | Shared credential leaked | Secret manager, never bake secrets into images, CI scanning. |
| STDIO server running as admin user | Tool exploited | Broad filesystem read/write or dangerous command execution | Dedicated process account, sandbox, restrict executables and network. |
| MCP HTTP Server skips token check | Any remote client | Unauthorized tool execution | OAuth-based HTTP auth or vetted custom auth, TLS. |
| Wrong token audience accepted | Token passthrough | Unauthorized access to protected resource | Validate issuer/audience/resource/scopes. |
| Single key shared across tenants | Key leaked or abused | Untraceable callers, overly broad access | Separate credentials, least privilege, and object authorization. |
| Kubernetes pod holds cluster-admin | Container compromised | Cluster-wide tampering | Minimal ServiceAccount and RBAC; disable API token mount if unneeded. |
| Root container with writable filesystem | RCE/tool abuse | Modify binaries/configs, scope escalation | Non-root, read-only rootfs, drop capabilities, seccomp. |
| Tool fetches arbitrary URLs | SSRF/prompt injection | Access to metadata service/internal endpoints | Egress allowlist, strict URL parsing, DNS/IP validation. |
| Secrets in child process environment | Uncontrolled Host STDIO launch | Third-party MCP Server reads host keys | Pass only required env vars; allowlist env on spawn. |
| Credentials in logs/traces | Debug instrumentation | Token leaked via log collector | Structured logging allowlist, redaction, access control. |
| Secret expires mid-session | Bad cache lifecycle | 401s, retry loops, or stale privileges | Refresh per expiry; sessions do not replace auth. |
| Swapping secrets with zero overlap | Unsynchronized rollout | Widespread connection outage | Dual-trust rotation window and rollback plan. |
| Service account has full DB write access | Buggy tool logic | Unrelated records altered or deleted | Business-scoped read/write roles; separate roles if needed. |

No single control covers the entire matrix. **OS sandboxing** limits blast radius if a process is compromised; **secret isolation** limits what credentials can be stolen; **OAuth/authorization** restricts callers and actions; **auditing/testing** catches configuration drift.

## 4. Designing a Secrets Inventory and Lifecycle

Every secret should have a management record **that never contains the actual value**.

```yaml
secretRef: orders-mcp/backend-read-credential
ownerTeam: order-platform
environment: production
consumerWorkload: orders-mcp-prod
targetResource: orders-backend
purpose: read-order-status
permissionScope: orders.read
storage: organization-approved-secret-manager
injection: readonly-mounted-file
rotationPolicy: versioned-credential-rollout
revocationOwner: security-platform
auditCategory: service-credential
```

This is an **organization-defined metadata template**, not an MCP or Kubernetes Secret schema. The name `orders.read` merely illustrates a backend-defined permission.

### Standard Lifecycle

```mermaid
flowchart LR
    A["Request + owner approval"] --> B["Provision / issue credential"]
    B --> C["Store in secret manager"]
    C --> D["Deliver only to authorized workload"]
    D --> E["Use with minimum scope"]
    E --> F["Monitor expiry / rotate"]
    F --> D
    F --> G["Revoke old version"]
    G --> H["Audit / retire"]
```

Operational steps:

1. **Identify owner and resource:** which backend, environment, and permissions the secret serves.
2. **Provision safely:** high-entropy random secret, registered service principal, or short-lived token from an identity provider.
3. **Store in an approved vault:** never commit to Git, JARs, Docker build args, or screenshots.
4. **Deliver per workload:** only the exact process/pod needing the value can read it.
5. **Enforce scope/audience:** never use an orders credential to call billing.
6. **Monitor lifecycle:** expiry, last used timestamp, auth errors, and active versions.
7. **Tested rotation:** issue new version, verify workload adoption, revoke old version.
8. **Revoke and purge cleanly:** prevent old secrets from lingering in backups, process memory, or old deployments.

**Secrets do not always need to be long-lived strings.** When the platform supports workload identity or dynamically issued short-lived credentials, prefer those to reduce distribution and manual rotation overhead.

## 5. Secret Configuration Sources: Prioritizing by Operating Model

| Option | Advantages | Key Risks | Guidance |
| --- | --- | --- | --- |
| Secret manager + workload identity | Centralized access control, auditing, rotation; supports short-lived tokens. | Depends on IAM/network/SDK; requires outage handling. | Preferred when platform supports it. |
| Read-only mounted secret file | Absent from command lines; platform can update files. | File permissions, symlinks/paths, reload and backup exposure. | Suitable for systemd/Kubernetes with tight ACLs. |
| Environment variables | Easy integration with frameworks, CI, and local dev. | Can leak via dumps, child processes, introspection, deployment metadata. | Use carefully; restrict inheritance by child processes. |
| Java keystore/truststore | JVM-native key/certificate management. | Keystore password also needs protection; wrong file ACLs. | TLS/mTLS/trust anchors per policy. |
| KMS/HSM | Private keys never leave hardware/service when supported. | API integration, quotas, latency, key-use permissions. | Sensitive signing/key workloads. |
| `application.yml` containing secret | Convenient during dev. | Git leaks, image layers, artifact reuse. | **Never use for real secrets**. |
| CLI args/URL query | Quick ad-hoc testing. | Exposed in shell history, process lists, access logs. | **Avoid**. |

### Comparing Environment Variables vs. File Mounts

Both are delivery mechanisms into a process, not a "vault" by themselves.

- **Environment variables** risk automatic inheritance by child processes; crash dumps and admin tools often capture them.
- **File mounts** require checking owner/group/mode, parent directories, symlinks, path traversal, and backup/log-collector access.
- **Secret manager SDKs** can return secrets directly in memory, yet still require caching, refresh, error handling, and log protection.
- **Dynamic workload tokens** reduce static secret exposure, but require checking issuer, audience, TTL, and refresh cadence.

Do not declare "files are always safer than env vars" across all platforms; evaluate against your threat model, access controls, and how the framework consumes the value.

## 6. Spring Boot: Separating Non-Secret Configuration from Secret Material

An example Spring Boot application calling `orders-backend`:

```yaml
# application.yml: stores only URLs and the path to the credential.
orders:
  backend:
    base-url: "https://orders.internal.example"
    credential-file: "${ORDERS_BACKEND_CREDENTIAL_FILE:/run/secrets/orders_backend_token}"

spring:
  main:
    banner-mode: "off"
```

In this file, `base-url` is an **illustrative** endpoint; `credential-file` is a runtime-injected path, not the credential itself. `spring.main.banner-mode` may be needed for STDIO, though **disabling the banner alone is insufficient** if Logback or libraries still write to stdout; an HTTP service has different logging needs.

If not using a mounted file, the application can retrieve credentials from a `CredentialProvider` backed by a secret manager/IAM. **Do not write a custom Spring file reader if your platform already offers a supported secure integration.**

### Typed Property Configuration

```java
package com.example.orders.config;

import java.net.URI;
import java.nio.file.Path;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "orders.backend")
public record OrdersBackendProperties(
        URI baseUrl,
        Path credentialFile) {}
```

To register this type in Spring Boot, use a supported mechanism such as `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties(OrdersBackendProperties.class)`. **Do not assume code becomes a bean automatically without configuration properties registration.**

### Reading a Secret File as a Dedicated Component

```java
package com.example.orders.security;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class FileSecretSource {

    public String readCurrent(Path configuredPath) {
        if (configuredPath == null) {
            throw new IllegalStateException(
                    "Backend credential path not configured");
        }

        try {
            // Path must come from trusted deployment config,
            // never from model or tool arguments.
            String token = Files.readString(
                    configuredPath, StandardCharsets.UTF_8).strip();

            if (token.isEmpty() || token.length() > 8192) {
                throw new IllegalStateException(
                        "Backend credential unavailable");
            }
            return token;
        } catch (IOException ex) {
            // NEVER log the path, raw exception, or secret content.
            throw new IllegalStateException(
                    "Backend credential unavailable");
        }
    }
}
```

**Limitations of this example:**

- This method reads a text secret to illustrate **separation of concerns**; it does not yet handle secret managers, TTLs, rotation, atomic reloads, or symlink restrictions.
- Java `String` is immutable and cannot be guaranteed wiped from the heap after use. For sensitive keys, evaluate appropriate cryptographic provider APIs and memory handling; Java char/byte arrays alone do not eliminate heap-dump risks either.
- Never return the secret `String` from an `@McpTool` handler, prompt, model context, result DTO, or logs.
- In production, paths should be **allowlisted/pinned** by deployment, mounted as dedicated secrets, and checked for symlinks/permissions per platform.
- If secrets change between releases, the reading/caching component needs an explicit **refresh and fallback** policy. Reading a file on every request adds overhead; caching without refreshing breaks rotation.

### Never Accidentally Leak Secrets in `toString()`

A data type like:

```java
public record BackendConfig(String baseUrl, String apiKey) {}
```

can leak secrets when a logger prints `BackendConfig.toString()`. Prefer **separating public config from secret providers**, avoiding records containing credentials with default `toString()`. If a secret-holding object is unavoidable, restrict its API, override `toString()`, and **never pass raw objects to loggers**.

## 7. OAuth Tokens and API Keys: HTTP Boundary vs. Internal Path

MCP over **Streamable HTTP** is typically protected via OAuth-based authorization aligned with the corresponding MCP specification version. The server acts as a protected resource / resource server, and the client sends a valid access token.

```http
POST /mcp HTTP/1.1
Host: mcp.orders.example
Authorization: Bearer <access-token-for-orders-mcp>
Content-Type: application/json
Accept: application/json, text/event-stream

{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}
```

### Two Different Credential Directions

| Connection | Who Issues/Verifies? | Appropriate Credential |
| --- | --- | --- |
| **Host → MCP Server** | Authorization server and MCP protected resource (or vetted private auth extension). | Token with matching issuer/audience/resource/scope, TLS. |
| **MCP Server → orders backend** | Backend/IAM/secret manager. | Workload token/API credential scoped to the backend; **never blindly forward inbound tokens**. |
| **Host → model provider** | Respective provider. | API key or workload credential **owned by host**, never given to MCP Server. |
| **MCP Server → database** | Database/IAM. | Scoped DB role or short-lived token, never superuser. |

**Never pass a user's access token issued for the host straight to an MCP Server**, or pass a token issued for the MCP Server to another backend when audiences do not match. That is the **token passthrough** vulnerability. When downstream user delegation is genuinely required, use an authorization-server-supported grant, token exchange, or on-behalf-of flow that issues a token scoped to the target resource.

### OAuth Client Secrets Also Have Scope

An OAuth client secret (if the client is a confidential client) authenticates the client to the authorization server; it is not a credential to pass in `tools/call.arguments`. Public clients can use PKCE and appropriate registration mechanisms rather than embedding a client secret in user-distributed apps. Do not equate "OAuth = every client has a client secret".

### Resource Servers Must Validate More Than Signatures

For JWTs:

- Verify signature/JWKS.
- Check issuer and validity window.
- Check **audience/resource** matches the target MCP Server.
- Check scopes/authorities and per-tool policies.
- Check **object-level permissions**, such as which tenant owns the order.

For opaque tokens, use introspection or another AS-provided verification mechanism. **An MCP session ID does not replace an access token**, and an open HTTP connection does not keep an expired token valid.

## 8. Separating Service-to-Service Identity from End-User Permissions

Suppose `support-host-prod` serves Alice and Bob inside the same JVM, and the host uses a single service token to call the MCP Server.

```text
MCP Server sees:
  client/workload = support-host-prod

Host application is handling:
  user = Alice or Bob
```

If the token only represents the workload, the server **cannot inherently tell** whether a request belongs to Alice or Bob. Two different architectural models apply:

1. **Delegated user authorization:** The MCP Client obtains a resource-scoped token representing the user via an AS-approved flow. The MCP Server enforces user/tenant permissions directly.
2. **Service-to-service authorization:** The MCP Server authenticates the client workload, grants limited permissions, and relies on the host to enforce user checks. Sensitive tools need additional safeguards, or the backend restricts operations to the workload's authorized scope. Never treat a self-asserted `X-User-Id` header as proof of user identity.

Never do this:

```json
{
  "name": "cancel_order",
  "arguments": {
    "orderId": "ORD-1001",
    "userId": "admin",
    "tenantId": "other-tenant",
    "isAuthorized": true
  }
}
```

`userId`/`tenantId`/`isAuthorized` inside arguments carry zero identity authority. Principals must be constructed from the **authenticated request context**, and the service must enforce authorization per tool and object.

## 9. Service Accounts and Least Privilege

A **service account** is a non-interactive workload identity. It must be granted **only the exact permissions a component requires to operate**.

### Implementation Principles

- Give each major workload its **own identity**; never share a single admin account across all MCP Servers.
- Separate **dev/test/prod** environments; test credentials must have zero production access.
- Restrict interactive logins and prevent using service credentials outside their intended workload.
- Never grant root/Administrator to a JVM just to bind a high port, read config, or write logs.
- Prevent any process from accessing credentials belonging to other workloads.
- Restrict read/write access to specific directories and backend APIs.
- Enforce filesystem ACLs, SELinux/AppArmor/seccomp, or supported sandboxes rather than relying purely on well-behaved code.
- Assign an owner, permission review cadence, and account revocation workflow.
- Verify effective permissions with **negative tests**, not just by reading config files.

### Sample Permissions Table

| Account | Allowed | Prohibited |
| --- | --- | --- |
| `support-host-prod` | Connect to approved MCP Servers; call model provider using host credentials. | Direct DB access; reading `orders-mcp` secrets. |
| `orders-mcp-prod` | Read orders within backend scope; execute cancellations when policy allows. | Managing all tenants; accessing billing backend; issuing OAuth tokens. |
| `knowledge-mcp-prod` | Read published documentation; no edits to source repositories. | Accessing orders; reading orders secrets. |
| `billing-mcp-prod` | Call billing APIs within strict scopes; audit write actions. | Reading orders/knowledge credentials; contacting non-allowlisted systems. |
| Deployment runner | Pull approved images; deploy into assigned namespaces. | Accessing arbitrary production secrets or unrestricted cluster-admin. |

Names and permissions are **examples** and must be tailored to your system. If `cancel_order` needs write access, do not grant `UPDATE` across every database table just because "the server needs to write".

## 10. STDIO: Child Process Permissions Are a Critical Line of Defense

In STDIO, the host typically launches the MCP Server as a **child process** and exchanges JSON-RPC over stdin/stdout. There is no default HTTP bearer header on this pipe channel.

```mermaid
flowchart LR
    H["Host process"] -->|"Approved launch command"| P["MCP STDIO child process"]
    H -->|"stdin: JSON-RPC"| P
    P -->|"stdout: JSON-RPC"| H
    P -. "stderr: safe diagnostics" .-> L["Log sink"]
    P -->|"Filesystem + network per OS account"| R["Allowlisted resources"]
```

### Classic Flaw: Child Process Inherits All Secrets

If the host spawns a child process with the current environment unfiltered, the child can inspect:

```text
MODEL_PROVIDER_API_KEY
HOST_OAUTH_CLIENT_SECRET
DATABASE_ADMIN_PASSWORD
ORDERS_BACKEND_TOKEN
OTHER_MCP_SERVER_SECRET
```

A third-party server or compromised server can read those variables even though **it has no business need for them**.

**Solution: pass only a server-specific environment allowlist.** Distinguish required runtime variables (a small set of system variables) from secrets that genuinely belong to that server.

### Java: Avoid Copying All Secrets into Child Env

```java
package com.example.host.mcp;

import java.io.IOException;
import java.nio.file.Path;
import java.util.Map;

public final class LocalMcpLauncher {

    public Process launchOrdersServer(
            Path jarFile, Map<String, String> runtimeConfig)
            throws IOException {

        // jarFile must belong to an approved executable/artifact list,
        // NEVER supplied by the LLM.
        ProcessBuilder builder = new ProcessBuilder(
                "/usr/bin/java",
                "-jar",
                jarFile.toAbsolutePath().toString());

        // Clear inherited environment before adding required variables.
        Map<String, String> childEnv = builder.environment();
        childEnv.clear();

        // Granted variables must come from an approved deployment registry
        // and credential provider.
        childEnv.put("HOME", "/var/empty");
        childEnv.put("ORDERS_BACKEND_CREDENTIAL_FILE",
                "/run/secrets/orders_backend_token");

        // runtimeConfig must never come straight from the model.
        // Do not blindly dump all of runtimeConfig here.
        builder.directory(jarFile.getParent().toFile());

        return builder.start();
    }
}
```

**Important clarifications:**

- This example illustrates **environment filtering**, not creating a new OS identity. A standard `ProcessBuilder` spawns processes under **the host process's OS permissions**. If the host is overly privileged, the child inherits those OS privileges even with a filtered env.
- `childEnv.clear()` may strip variables required by some runtimes/libraries; add back **only an allowlist of non-secret variables** verified by testing, never the full environment.
- Never use `Runtime.exec(String)` or model-generated shell commands to launch untrusted MCP servers.
- `jarFile` must pass checksum/signature/path-allowlist verification; an absolute path alone does not prove a JAR is trustworthy.
- On Windows, executable paths and environment variables differ; this snippet uses Unix paths.
- `HOME=/var/empty` is a sandbox assumption; ensure the directory exists and the JVM does not require writing to it.
- Passing a credential via a secret file is only safe if the child's OS account can read **that single file**, not the entire secrets directory.

### How to Enforce Separate OS Permissions

A child process spawned by a host normally **cannot drop or switch to another unprivileged account on its own**. To truly isolate OS privileges, use a supervisor/service manager, container, sandbox, or pre-configured OS process isolation. Never attempt to run a shell user-switch command using a model-supplied password.

### STDIO stdout and stderr

- `stdout`: strictly JSON-RPC MCP messages.
- `stderr`: redacted diagnostic logs.
- Never allow Spring Boot banners, `System.out.println`, or normal console appenders to corrupt stdout framing.
- Keeping stdout clean does not justify dumping raw `Authorization` headers, env vars, or tool results to stderr.

## 11. Minimal Filesystem Permissions for MCP Workloads

An MCP Server typically needs to read its JAR/config and perhaps write to a dedicated cache/temp directory; it **does not need** permission to modify source code, OS files, or other workloads' secrets.

### Desired Linux Permissions

| Resource | Intended Permission |
| --- | --- |
| Vetted JAR/package | Read/execute as needed by the JVM; **never writable by the process**. |
| Non-secret config | Read-only; owned by deployment management. |
| Dedicated secret file | Read-only for the authorized workload; unreadable by other users. |
| Working directory | Read-only if possible; grant write access only when strictly required. |
| Temporary directory | Isolated location with quotas and cleanup; avoid shared `/tmp` when feasible. |
| Audit/business state | Read/write strictly scoped by role and path. |
| Home/admin credential dirs | **No access**. |
| Docker socket, Kubernetes node socket | **Never mount or grant access** to normal MCP tools. |

### Operating System Hardening Principles

- Enable **no-new-privileges** wherever supported.
- Drop unnecessary Linux capabilities and never run privileged containers.
- Mount code and config read-only; isolate writes to dedicated paths.
- Use restrictive `umask` values and proper ACLs for newly created files.
- Constrain syscalls/capabilities with seccomp/AppArmor/SELinux when supported by the platform.
- Never mount broad host filesystems or cluster-wide credential directories.
- Enforce file descriptor, process, CPU, memory, and disk limits to mitigate DoS.
- Restrict outbound networking to approved backends; prevent tools from reaching metadata, loopback, or arbitrary internal URLs.

**Minimal file permissions do not replace data-layer security.** An MCP Server might only be able to read a single secret file, yet if that backend token holds database admin rights, the blast radius remains huge.

## 12. systemd: A Pattern for Running an Unprivileged HTTP MCP Server

When deploying an MCP Server as a **long-running HTTP service** on Linux, systemd can manage its user, secrets, sandbox, and lifecycle.

Example unit file:

```ini
[Unit]
Description=Orders MCP HTTP Server
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=mcp-orders
Group=mcp-orders
WorkingDirectory=/opt/mcp-orders
ExecStart=/usr/bin/java -jar /opt/mcp-orders/orders-mcp.jar

# systemd credential facility; requires a supporting systemd version.
LoadCredential=orders_backend_token:/etc/mcp-credentials/orders_backend_token
Environment=ORDERS_BACKEND_CREDENTIAL_FILE=%d/orders_backend_token

NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
ProtectKernelTunables=true
ProtectKernelModules=true
ProtectControlGroups=true
PrivateDevices=true
RestrictSUIDSGID=true
CapabilityBoundingSet=
AmbientCapabilities=
UMask=0077

StateDirectory=mcp-orders
Restart=on-failure
RestartSec=3

StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
```

### Understanding the Limits of This Template

1. **This is an HTTP service, not an STDIO server**; logging to `journal` is appropriate when structured and redacted. For STDIO, stdout is the MCP channel and must not receive app logs.
2. `User=mcp-orders`/`Group=mcp-orders` must reference a pre-provisioned unprivileged account.
3. `LoadCredential` uses the **systemd credential facility** on supported versions; the source path must be administrator-protected. `%d` expands to the unit's credential directory where supported. Verify behavior and file permissions on your actual systemd version.
4. `ProtectSystem=strict` mounts most of the filesystem read-only for the unit; `StateDirectory` provides managed writable storage. If the app needs additional writable paths, grant **specific paths**, rather than disabling the sandbox.
5. `PrivateTmp` and `PrivateDevices` can affect tools requiring special files/devices; relax only what is strictly necessary.
6. Hardening directives vary in support and interaction with JVMs/containers; test on your target distro and systemd version.
7. `Restart=on-failure` **does not prevent duplicate side effects** from write tools; application-level idempotency and recovery are still required.
8. Journald can still capture secrets if a logger dumps them. **No raw payload logging** remains mandatory.

### Illustrative Manual Verification Commands

```bash
# Check running process identity
ps -o user,group,pid,comm -p <PID>

# Check HTTP service status and startup errors
systemctl status mcp-orders

# Inspect unit configuration and hardening warnings
systemd-analyze security mcp-orders.service
```

In these commands, `<PID>` is a placeholder. Learners should not run admin commands on production; use an authorized test environment. `systemd-analyze security` assists configuration review—it **does not certify that an application is secure or free of secret leaks**.

## 13. Container Images: Zero Baked Secrets and Non-Root Execution

A Dockerfile template for an HTTP MCP Server running Java 21:

```dockerfile
FROM eclipse-temurin:21-jre

WORKDIR /app
COPY --chown=10001:10001 app.jar /app/app.jar

# Unprivileged UID/GID; do not run as root.
USER 10001:10001

EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

**What this template does and does not do:**

- Keeps secrets out of `ARG`, `ENV`, and `RUN` instructions.
- Runs the process under a non-root UID/GID.
- Avoids installing unnecessary shells or admin utilities where possible.
- Base image/tags must follow digest pinning, CVE policies, and trusted registries; `eclipse-temurin:21-jre` is an unpinned example.
- `EXPOSE` only documents the container port; it does not configure firewalls or grant access.
- A Dockerfile **does not enforce a read-only filesystem, network policy, or memory limits**; those must be set at runtime/orchestration.
- If the JDK/JVM/framework writes temp files, mount a dedicated writable volume before enabling `readOnlyRootFilesystem`; test startup and workloads handling uploads/temp files.

### Secrets Must Never Appear in Image Layers

Avoid:

```dockerfile
# ANTI-EXAMPLE: never put tokens in Dockerfiles or build args.
ARG BACKEND_API_KEY
ENV BACKEND_API_KEY=some-secret
RUN echo "token" > /app/secret.txt
```

Deleting a file in a later layer **does not remove the secret from image history or earlier layers**. If builds need credentials to fetch dependencies, use platform-supported build secret mounts and ensure nothing leaks into artifacts, caches, or CI logs.

### Never Mount the Docker Socket into an MCP Server

`/var/run/docker.sock` typically grants control over the Docker daemon, equivalent to broad host privileges. Normal MCP tools do not need this socket; mounting it "for convenient debugging" turns a prompt injection or handler bug into host compromise.

## 14. Kubernetes: Service Accounts, Secret Volumes, and `securityContext`

On Kubernetes, Pods can use a `ServiceAccount` to call the Kubernetes API or integrate with workload identity. **If an MCP Server only calls the orders backend, it does not need a Kubernetes API token.**

A trimmed Deployment template highlighting key boundaries:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-mcp
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-mcp
  template:
    metadata:
      labels:
        app: orders-mcp
    spec:
      serviceAccountName: orders-mcp
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 30
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: orders-mcp
          image: registry.example/orders-mcp:1.2.3
          ports:
            - name: http-mcp
              containerPort: 8080
          env:
            - name: ORDERS_BACKEND_CREDENTIAL_FILE
              value: /run/secrets/orders/orders_backend_token
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 100m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
          volumeMounts:
            - name: backend-secret
              mountPath: /run/secrets/orders
              readOnly: true
            - name: app-tmp
              mountPath: /tmp
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http-mcp
            periodSeconds: 10
      volumes:
        - name: backend-secret
          secret:
            secretName: orders-mcp-backend
            defaultMode: 0440
            items:
              - key: token
                path: orders_backend_token
        - name: app-tmp
          emptyDir:
            medium: Memory
```

**This is an illustrative manifest, not production-complete.** You still need the corresponding `Secret` and `ServiceAccount`, signed/scanned/digest-pinned images, Service/Ingress/Gateway/TLS/auth, namespace RBAC, NetworkPolicy, and environment-specific observability.

### Explaining Key Settings

| Setting | Role | What Must Be Verified |
| --- | --- | --- |
| `runAsNonRoot` + UID/GID | Prevents root execution. | Image/JAR/temp permissions. |
| `allowPrivilegeEscalation:false` | Restricts process privilege escalation. | Does not replace container escape and capability checks. |
| `capabilities.drop: ["ALL"]` | Drops unneeded Linux capabilities. | Does any tool need special devices/ports? Usually no. |
| `readOnlyRootFilesystem:true` | Blocks writes to the image rootfs. | Allow only required temp/state paths. |
| `seccompProfile: RuntimeDefault` | Applies the runtime's default seccomp profile. | Compatibility with JVM, node OS, and container runtime. |
| `automountServiceAccountToken:false` | Prevents auto-mounting Kubernetes API tokens. | If cloud workload identity needs projected tokens, configure explicitly. |
| `secret.defaultMode:0440` | Makes secret file read-only for owner/group. | `fsGroup`, effective permissions, and secret store policy. |
| `emptyDir.medium:Memory` | Isolated temp storage without writable rootfs. | Memory usage and file size bounds. |
| `readinessProbe` | Keeps traffic away until app is ready. | Real endpoint exists without leaking details; do not use MCP `initialize` as a substitute for health checks. |

**Safety note on `automountServiceAccountToken:false`:** appropriate when the Pod **does not need** a Kubernetes API token. Cloud workload identity solutions may rely on projected service account tokens or another credential projection; in that case, mount **only the required token and audience**, rather than blindly disabling it and later compensating with cluster-admin rights.

### A Kubernetes `Secret` Is Not a Complete Vault by Itself

Kubernetes `Secret` objects store data in the cluster API and are typically represented in YAML as Base64; **Base64 is not encryption**. You must:

- Enable encryption at rest for secret data in the datastore/etcd per cluster policy.
- Restrict RBAC `get/list/watch secrets`; avoid granting namespace-wide secret read access to applications.
- Use an external secret manager/CSI driver/controlled sync when required by organizational policy.
- Never commit manifests containing real `data`/`stringData` to public Git repositories.
- Test rotation and volume updates; **`subPath` mounts can block automatic secret updates**, so verify behavior.
- Never log secret contents while debugging mounts.
- Restrict node/host access, backups, and cluster-admin privileges; anyone with node/pod read access may reach secrets.

Do not treat `readOnly: true` as sufficient if the process runs with privileges to read other secrets or holds a broad cluster token.

## 15. Kubernetes RBAC: Workload Permissions vs. End-User Permissions

A normal MCP Server **does not need**:

```text
verbs: ["*"]
resources: ["*"]
cluster-admin
secrets: namespace-wide list/watch
pods: exec/attach across workloads
nodes: proxy
```

If a service genuinely needs the Kubernetes API (for example, a vetted internal ops tool), scope the role to the minimum **resource, namespace, and verb**, paired with application-layer authorization and approvals.

Illustrative RBAC example granting read access to a single specified ConfigMap:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-one-configmap
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["orders-public-config"]
    verbs: ["get"]
```

A `Role` **grants no permissions to a Pod** until bound via a `RoleBinding` to the right `ServiceAccount`; that is intentional here. Avoid adding `list`/`watch`, as many APIs do not enforce `resourceNames` the way people expect for those verbs; verify exact RBAC semantics.

If the `ServiceAccount` has no Kubernetes API token, this Role alone does not give the Pod API credentials. **Keep Kubernetes API identity separate from orders backend permissions and `ChatClient` end-user roles.**

## 16. Network Least Privilege and SSRF via Tool Arguments

Even with a read-only filesystem and read-only secrets, an MCP Server can be exploited as a **proxy to make HTTP calls into internal networks**.

Dangerous tool example:

```json
{
  "name": "fetch_url",
  "arguments": {
    "url": "http://169.254.169.254/"
  }
}
```

That address illustrates a **cloud metadata/link-local service** present in some cloud environments. Never probe or access real metadata services; the goal is recognizing the SSRF attack surface.

### Multi-Layered Defenses

- Avoid tools that let the model pick arbitrary URLs unless strictly required by business needs.
- When URLs must be accepted, parse them strictly and allowlist **scheme, host, port, and path/class**.
- Block redirects to disallowed hosts; validate after DNS resolution and across every redirect hop.
- Enforce outbound network restrictions at the **firewall/NetworkPolicy/security group**, not just in Java code.
- Block link-local/metadata, loopback, private ranges, and sensitive internal endpoints per policy.
- When calling private backends, open only the exact host/port and authenticate with the right audience.
- Allow DNS egress matching your policy; do not block all DNS and assume the app is properly configured.
- Bound timeouts, redirects, response sizes, and connection pools to prevent DoS.

### NetworkPolicy in Kubernetes

A policy can start with **default deny ingress/egress**, then allow exact traffic from the gateway and outbound to the orders backend, authorization server, and DNS. However, **NetworkPolicy YAML requires cluster-accurate selectors/IPBlocks**, a CNI that enforces NetworkPolicy, and proper DNS handling. This lesson does not invent arbitrary selectors and call them a complete policy.

**Verify with real tests:** from the `orders-mcp` Pod, verify connections to the approved backend (PASS) and to a non-allowlisted service (DENY), while confirming DNS, issuer/JWKS, and telemetry work per policy.

## 17. Windows Services and Local Application Accounts

Not every MCP deployment runs on Linux. On Windows:

- Use a **dedicated service identity**, virtual service account, or **gMSA** where domain/environment supports it, rather than `LocalSystem`/`Administrator`.
- Restrict NTFS permissions on executables, configs, temp folders, and secrets.
- Use Credential Manager/DPAPI or an organization-approved secret store; never place passwords directly in command lines or service arguments.
- Never grant read access to other user profiles or full system drives unless required by a tool.
- With MCP STDIO, child processes normally inherit the **parent process's security token**; do not assume each chat user gets a distinct Windows identity.
- Use Windows Firewall, AppContainer, Job Objects, or supported sandboxing when process isolation is required.
- Inspect Event Logs and diagnostics to ensure credentials and payloads never leak.
- When updating gMSAs or certificates, verify key permissions and service reload behavior.

A Windows service granted "Log on as a service" does not simultaneously need local administrator rights. **Every privilege granted to an identity must map to a specific task.**

## 18. Least Privilege for Databases and Downstream APIs

A common mistake is running an MCP Server as a non-root OS user while connecting with a **database superuser**; any SQL or tool flaw still yields broad impact.

### Scoping Permissions by Action Type

| MCP Capability | Minimal Backend Permission | Not Needed |
| --- | --- | --- |
| `get_order_status` | Read order status within authorized scope. | `DELETE`, user edits, schema administration. |
| `list_order_items` | Read related line items filtered by tenant. | Reading payment/card tables. |
| `cancel_order` | Execute conditional cancellation operation/endpoint. | Arbitrary `UPDATE` on all columns; bypassing audit/approval. |
| `get_policy_resource` | Read published documents. | Writing/deleting the policy repository. |
| `issue_refund` | Refund API with strict scope and monetary limits. | Creating/administering payment accounts or listing secrets. |

You can separate **read-only credentials** from **write-capable credentials** per tool/service, or isolate them into separate workloads when security requirements are high. **Never dynamically select a write credential** based on an `isAdmin` field supplied by the model.

### Combining Database Roles and Object Authorization

- Use minimal DB roles or scoped backend APIs.
- Enforce `tenantId` from the **verified principal**, never from tool arguments.
- Scope queries by tenant and object, e.g. `WHERE tenant_id = ? AND order_id = ?`.
- For write tools, enforce transactions, state checks, and idempotency; never blindly retry when responses drop.
- If the database supports Row-Level Security (RLS), it can serve as an extra layer, though session/context and connection pooling require great care.
- Never use migration credentials as runtime credentials; higher-privileged migration/deployment identities must stay separate.

**Least privilege spans the entire chain:** OS account, container, IAM, network, AS scopes, backend roles, and object-level authorization.

## 19. Secret Rotation: More Than Swapping an Environment Variable

A secret's lifecycle can change while the MCP Server is still running, while `ChatClient` holds an active MCP Client connection, or while HTTP sessions remain open.

### Safe Rotation Flow

```mermaid
sequenceDiagram
    participant O as Operator / secret manager
    participant A as Backend / IdP
    participant S as MCP Server
    participant C as MCP Client / Host
    O->>A: Issue new narrowly scoped credential version
    O->>S: Deliver new secret over secure channel
    S->>S: Reload/refresh credential atomically
    S->>A: Verify request with new credential
    A-->>S: Success
    S-->>O: Secret-free health / telemetry
    O->>A: Revoke old version after verification
    C->>S: Normal MCP request
    S-->>C: Result per auth/policy
```

**No single rotation sequence fits every secret.** For short-lived access tokens, AS/JWKS handles rollover; static API keys may require overlapping keys; mTLS private keys/certificates require updating trust chains and reloading sockets/TLS contexts.

### Two Credential Rotation Patterns

1. **Dual-valid window:** issue the new version, allow both old and new during a brief controlled window, switch workloads, then revoke the old version.
2. **Versioned cutover:** workloads switch to the new version at a coordinated point when the backend cannot accept two active versions simultaneously.

For **compromised** secrets, do not keep an overlap window open merely for deployment convenience; emergency revocation and a planned brief outage may be necessary.

### Secret Files Do Not Automatically Reload the Application

- Mounted secrets may be updated on disk by the platform on its own schedule.
- The JVM or HTTP client may cache tokens, `SSLContext`, or connection pools.
- Java `@Value` or `@ConfigurationProperties` bound at startup **do not automatically re-read secret files** after changes.
- Deployments using `subPath` mounts or env vars may **not update dynamically** as expected.
- To reload without restarting, build a **`CredentialProvider` refresh** mechanism with synchronized caching, circuit breakers/timeouts, and full lifecycle testing.
- If restarts are acceptable, perform rolling deployments with readiness probes and graceful shutdown, ensuring write operations are never cut mid-flight.

### TLS/JWKS Rollover

An HTTP MCP Server may verify JWTs via issuer/JWKS. When the authorization server rotates signing keys:

- The resource server must refresh trust/JWKS caches per AS rules; never pin an old key indefinitely.
- Accept only valid issuers/audiences; never "disable signature checks" to get past rollout errors.
- Ensure CA/truststores are aligned during certificate/mTLS updates.
- Handle clock skew within tight bounds; never extend token lifetimes indefinitely.
- Test both old tokens still valid during the grace window and newly issued tokens, then revoke per policy.

## 20. Controlled Deployment and Upgrade Sequence

A safe upgrade is more than swapping a JAR or image tag. It can alter:

- Spring AI/MCP Java SDK libraries, transports, and initialization behavior.
- JSON schemas and tool names.
- New file, temp, or network permission requirements.
- Credential types, key paths, or scopes.
- TLS/mTLS, authorization server discovery, and audience checks.
- Session/connection lifecycles and health checks.
- Logging/observation instrumentation and new risks of logging sensitive data.

### Pre-Rollout Checklist

1. **Freeze change scope:** image digest/JAR checksum, config version, supported MCP protocol/transport.
2. **Verify secret references:** file paths/secret manager refs exist, readable only by target workload, zero raw values in configs/artifacts.
3. **Verify service identity:** correct namespace/user/role, no admin privileges.
4. **Verify OS sandbox:** non-root, read-only paths, no-new-privileges, capabilities/seccomp.
5. **Verify network policy:** allows approved backends/AS/DNS/telemetry, blocks external targets.
6. **Verify OAuth:** issuer, audience, scope, token TTL, JWKS/cert rotation.
7. **Verify tool catalog:** `tools/list` matches schemas; tool renames have a compatibility plan.
8. **Verify read/write tools:** tenant/object permissions, approval flows, idempotency, error handling.
9. **Verify logs:** zero secrets, raw prompts, or `structuredContent` in traces.
10. **Verify health/readiness and graceful shutdown:** traffic withheld until ready; write operations drain cleanly.
11. **Verify rollback:** will the old artifact still receive valid credentials? Are schemas/databases backward compatible?
12. **Prepare observability:** metrics for auth errors, connection failures, p95/p99 latency, denied tools, 5xx responses, and credential expiry alerts.

### Canary/Rolling Rollout

```mermaid
flowchart LR
    A["Preflight policy & secret check"] --> B["Deploy test / staging"]
    B --> C["MCP Inspector / contract checks"]
    C --> D["Canary instance"]
    D --> E["Monitor auth, errors, latency, tool results"]
    E --> F{"Metrics within thresholds?"}
    F -->|Yes| G["Rolling rollout"]
    F -->|No| H["Rollback / stop traffic"]
    G --> I["Post-deploy validation"]
```

**A health endpoint returning 200 does not prove MCP works.** You can pair service readiness with synthetic `initialize`/`tools/list` checks, while synthetic tool calls must use a minimal-privilege test identity with zero side effects.

### Stateful MCP Sessions During Rolling Upgrades

Some Streamable HTTP deployments maintain session state or in-flight streams. When load balancing across multiple pods:

- Verify session/state compatibility between old and new versions.
- If session state lives in memory, enforce affinity or SDK/transport-supported resume/reconnect mechanisms; **never assume adding replicas is automatically safe**.
- Never share `Mcp-Session-Id` across different users/principals.
- Drain streams and cap shutdown windows; committed write tools may still lose their HTTP response.
- Keep idempotency/reconciliation independent of any single process instance.

## 21. Rollback Must Never Resurrect a Revoked Credential

Suppose v2 migrated to a new credential, and an operator rolls back to v1 using its old environment config:

```text
v1: backend_key_old
v2: backend_key_new
rotation: old key revoked
rollback to v1 with old config → 401 / outage
```

If v1 relied on an old compromised secret, **never reactivate it** just to make a rollback faster.

### Operational Approaches

- Decouple **application version** from **credential version** wherever architecture allows.
- On rollback, v1 must read the current secret ref, or you must deploy a rollback build updated to the safe credential configuration/provider.
- Maintain backward compatibility for config/secret file paths long enough when no compromise occurred.
- Never restore old database backups and old secret registries together if doing so restores revoked credentials.
- Monitor auth errors after rollback; never fall back to `permitAll()` or an admin key.
- If a secret was compromised, issue a new credential compatible with the rollback build or fix forward.

**Rollback is part of the security plan**, not just a functional plan.

## 22. Error Paths: Secrets Must Never Leak via Logs, Tool Results, or Health Endpoints

A tool handler might fail while connecting to a backend. Flawed design:

```java
// WRONG: exceptions often contain URLs, headers, or payloads.
return "Backend failed: " + exception.getMessage();
```

Safer design:

```java
// Domain handler idea (not a specific MCP API signature).
public ToolOperationOutcome toPublicOutcome(Throwable failure) {
    // Classify errors in a separate layer; never serialize Throwable.
    return new ToolOperationOutcome(
            "BACKEND_UNAVAILABLE",
            "The service is currently unavailable, please try again later.");
}

public record ToolOperationOutcome(
        String code,
        String message) {}
```

### Structured Logs Without Secret Dumps

```json
{
  "event": "mcp.backend.auth.failed",
  "service": "orders-mcp",
  "source": "orders-backend",
  "credentialRef": "orders-backend-read",
  "outcome": "UNAUTHORIZED",
  "traceRef": "trace-safe-101"
}
```

`credentialRef` is an approved internal reference name, not the token. Never log:

```text
Authorization: Bearer <raw-access-token>
backendPassword=<raw-password>
env={ALL_ENV_VARS}
toolResult={raw-content}
```

`<...>` in these examples are placeholders, not real values.

### Health Endpoints Must Be Safe

- Liveness can simply verify the process is not deadlocked.
- Readiness verifies required dependencies sufficiently to accept traffic, yet **never exposes secret endpoints, DB URLs, usernames, or raw token expiry claims**.
- Do not expose health actuators to the public Internet; protect them with network/auth policies.
- Avoid invoking write tools for health checks.
- A transient secret manager outage need not break every operation immediately if cached tokens remain valid; define clear cache expiry rules and fail closed when credentials become invalid.

## 23. Verifying Least Privilege with Negative Tests

Reading manifests or `systemd-analyze` output is not enough; you must prove the workload **cannot perform unauthorized actions**.

| Test | Setup | Expected Outcome |
| --- | --- | --- |
| **Non-root** | Inspect runtime UID/GID. | Not root/admin. |
| **Read-only code** | Process tries modifying JAR/config inside sandbox. | Denied. |
| **Secret isolation** | `orders-mcp` tries reading `knowledge-mcp` secret. | Read fails. |
| **Own secret read** | `orders-mcp` reads its own secret. | Succeeds via allowed provider/path. |
| **Temp write** | JVM creates temp file in permitted path. | Succeeds without opening full rootfs. |
| **Network allowlist** | Call orders backend and a non-allowlisted host. | Backend PASSES, external host DENIED. |
| **Metadata service** | Freeform URL tool targets link-local metadata. | Blocked by code/network policy. |
| **Kubernetes API token** | Pod does not need K8s API. | No auto-mounted token present. |
| **Kubernetes RBAC** | ServiceAccount tries listing secrets. | 403/denied. |
| **Database role** | Read-only credential tries `UPDATE`/`DELETE`. | Rejected by database. |
| **Tool authorization** | Read-only user invokes `cancel_order`. | Denied; zero side effects. |
| **Cross-tenant** | Tenant A caller reads tenant B order. | Denied even with valid read scope. |
| **Expired secret** | Token/API key expires or is revoked. | Session cannot bypass validation. |
| **Rotation** | Credential version changes while server runs. | Controlled refresh/restart; old secret stops being used. |
| **Wrong audience** | Billing token calls orders MCP. | Rejected. |
| **STDIO env** | Host holds 3 secrets; child needs only 1. | Child cannot see the other 2 secrets. |
| **STDIO stdout** | Server startup + tool call. | stdout holds only JSON-RPC; safe logs go to stderr. |
| **Read-only rootfs** | K8s container needs temp storage. | Only `/tmp` or state mount writable; no unexplained crashes. |
| **Heap/log dump** | Enable diagnostics in sandbox. | No raw credentials captured; verify dump policy. |
| **Secret absent** | Mount/secret manager returns no credential. | Fails closed; never calls backend with empty credential. |
| **Restart after commit** | Write tool commits then server restarts. | Effect is not re-executed; idempotency receipt used. |
| **Rollback** | Old build with new secret. | Compatibility plan works; revoked key is not restored. |

### Integration Given/When/Then

```text
Given orders-mcp runs under an unprivileged service account
And can only read its own secret and call the orders backend
And cannot read knowledge-mcp secrets

When MCP tool get_order_status is called with a valid principal
Then the server uses the orders backend credential
And reads only data within its granted scope
And logs contain only safe metadata

When the process attempts to open knowledge-mcp's secret
Then OS/container policy denies access

When a caller presents a token with a valid issuer but wrong audience
Then the MCP HTTP resource server rejects it before running handlers

When the MCP Client invokes cancel_order as a read-only user
Then policy rejects it; backend data remains unchanged

When the secret is rotated
Then the workload adopts the new version via refresh/restart per policy
And the old credential is revoked after verification

When the backend credential mount is missing
Then the server reports not-ready or a controlled error
And prints no secrets, config dumps, or sensitive stack traces
```

### Separating Test Levels

- **Unit:** secret provider validation, path allowlists, expiry/refresh, and error mapping.
- **Spring Boot integration:** config binding, secret mounts, auth context, health/readiness.
- **MCP contract:** `initialize`, `tools/list`, and `tools/call` over real transports; 401/403 and tool permissions.
- **OS/container:** UID/GID, ACLs, read-only rootfs, seccomp, cgroups, and network restrictions.
- **Security:** token audience/scope, tenant checks, prompt injection, SSRF, and secret exposure.
- **Chaos/upgrade:** secret manager outage, token revocation, session reconnect, pod restarts, rollback.
- **Observability:** logs/traces free of credentials, auth failure alerts, metrics, and audits.

**A test passing solely at the Java layer does not prove OS/container policies are active.** Run at least one test suite under the real service account and a production-like container/VM environment.

## 24. Operational Symptoms and Safe Troubleshooting

| Symptom | Possible Cause | Safe Investigation |
| --- | --- | --- |
| MCP Server boots as root in container. | Image `USER` overridden or Pod `securityContext` missing. | Check effective UID, image config, and deployment manifest. |
| Spring Boot fails reading secret file with `Permission denied`. | Wrong owner/GID/mode; `fsGroup` not applied as expected. | Inspect permission metadata; never print file contents. |
| Read-only tool returns 403 from backend. | Backend credential scope too narrow or wrong endpoint. | Check authorized roles/scopes; never swap in an admin key. |
| Valid MCP token returns 401. | Wrong audience/issuer, expired, stale JWKS. | Check policy/metadata against validated token claims; never log raw JWT. |
| STDIO client parse error right after startup. | Banner/log written to stdout. | Verify stderr/stdout separation. |
| Works in dev but fails on K8s temp files. | Read-only rootfs while JVM needs a temp path. | Mount a dedicated bounded temp volume. |
| Workload identity receives no token. | `automountServiceAccountToken:false` conflicts with token projection. | Configure scoped token projection with proper audience; do not re-enable full tokens. |
| Pod cannot reach AS to refresh tokens. | NetworkPolicy/egress missing DNS or AS endpoint. | Check egress allowlist + DNS; do not open the entire Internet. |
| Still using old key after secret rotation. | Cache or config binding did not reload; `subPath`/env static. | Check provider refresh, rolling restart, and safe credential version metadata. |
| Rollback triggers 401 on every request. | Older build references a revoked secret. | Deploy a rollback config compatible with active credentials. |
| Server can read multiple namespace secrets. | Cluster RBAC or volume mount policy too broad. | Narrow roles and volumes; audit service identity. |
| Tool accesses cloud metadata URL. | SSRF plus unrestricted network egress. | Block in URL validation and network policy; never test against production. |
| Access tokens appear in HTTP header log dumps. | Debug interceptor or proxy capturing raw headers. | Disable raw capture, rotate/revoke token, scrub log sinks. |
| User A reads User B's order despite non-root OS user. | Missing object-level authorization. | Fix tenant/ownership policy; do not loosen OS permissions. |
| App breaks during TLS certificate change. | Truststore, TLS context, or CA not reloaded. | Verify certificate chain and reload/rolling deployment. |

### Never Fix a Permission Error by Opening Every Permission

Never fix deployment errors with:

```text
runAsUser: 0
privileged: true
readOnlyRootFilesystem: false
automountServiceAccountToken: true
Role: cluster-admin
network egress: all
DB user: root/superuser
HTTP authentication: permitAll()
```

Those changes might make a demo "work again", yet they destroy security boundaries. The right fix is identifying **which exact permission is missing**, granting only that resource or adjusting deployment so the app no longer needs that privilege.

## 25. Incident Response Procedure for Exposed Secrets

This can occur if an operator captures a token in a screenshot, enables raw HTTP tracing, commits a config file, or lets an STDIO child process read unrelated environment variables.

### Minimum Response Steps

1. **Stop further spread:** disable debug/raw logging, shut down the exploited tool, restrict read access to artifacts and log collectors.
2. **Classify the secret and blast radius:** which API key, which resource/audience, what permissions, and since when it could have been exposed.
3. **Revoke/rotate:** issue a newly scoped credential and revoke the old one; never merely delete a log line.
4. **Assess impact:** audit backend calls, write tools, and signs of unauthorized access; never assume zero damage.
5. **Contain copies:** repository history, image layers, CI logs, traces, dashboards, backups, and screenshots.
6. **Tighten least privilege:** separate service accounts and narrow file/network/IAM scopes.
7. **Regression test:** old secret fails; other processes cannot read the new one; MCP Server/Client function with the rotated secret.
8. **Evaluate notification and evidence duties:** follow organizational policy and applicable legal requirements.
9. **Review root cause:** build pipeline, STDIO env inheritance, object logging, admin roles, or deployment drift.
10. **Record safe incident metadata:** trace IDs, affected components, secret references, and outcome; never paste raw secrets into tickets.

**Deleting a file containing a secret does not revoke the access of a leaked secret.** For long-lived credentials, immediate rotation/revocation is critical.

## 26. Hands-On Exercise: Deploying Orders MCP with Least Privilege

You are on a team deploying a customer-support assistant using `ChatClient` connected to:

- `orders-mcp` (Streamable HTTP): `get_order_status` and `cancel_order`.
- `knowledge-mcp` (local STDIO): `resources/read` for guide documents.
- The orders backend API uses a dedicated workload credential.
- The model provider is called by the host using credentials owned by `support-host`.
- Production runs on Kubernetes; a separate lab environment runs Linux/systemd.

### Part A — Architecture and Inventory

1. Diagram **host → MCP Client → MCP Server → backend** and identify the credential on each leg.
2. Build an inventory containing zero secret values: `secretRef`, owner, scope, resource, environment, rotation policy.
3. Distinguish the end-user principal from workload/OS identities; describe how `cancel_order` enforces tenant and approval checks.
4. Explain why backend tokens must never appear in `@McpTool` input schemas or prompts.

### Part B — Spring Boot and OS Configuration

5. Define non-secret configs such as backend URLs and secret file paths; describe a `CredentialProvider` for reading/refreshing.
6. For systemd, write an HTTP unit running as an unprivileged user, locking down the filesystem and injecting credentials through the appropriate facility.
7. For Docker/Kubernetes, enforce a non-root UID, read-only rootfs, temp volume, `drop: ["ALL"]` capabilities, and read-only secret mounts.
8. Choose `automountServiceAccountToken` appropriately; if using cloud workload identity, explain token projection and required audience.
9. Draft a NetworkPolicy permitting orders backend, AS/JWKS, DNS, and telemetry while blocking external hosts.
10. For STDIO, design a launcher passing an **environment allowlist** so the child process cannot see the model provider API key.

### Part C — Upgrades and Failure Handling

11. Describe rotating the backend key without keeping the old credential valid indefinitely.
12. Design a rolling upgrade from MCP Server v1 to v2 with canary/contract tests and a rollback that never revives revoked secrets.
13. Verify `Mcp-Session-Id` and bearer tokens independently; never let sessions bypass expired-token checks.
14. Model a dropped response after `cancel_order` commits and explain how to preserve an **idempotency key** without blind retries.

### Part D — Testing

15. Write at least **ten test cases** covering non-root, read-only rootfs, secret isolation, wrong audience, denied tool, wrong tenant, STDIO stdout, NetworkPolicy deny, secret rotation, and rollback.
16. Use a test client/MCP Inspector in a sandbox to verify `initialize`, `tools/list`, and `tools/call` with test credentials.
17. Prove logs/traces contain no raw tokens, credentials, or PII; error outputs return only safe error codes.
18. Prepare a runbook for when a backend key is discovered committed to Git and actively used in production.

**Acceptance criteria:** a tool bug cannot grant OS/root access or read unrelated secrets; each workload holds only resource-scoped credentials; HTTP authentication and object authorization are enforced; STDIO processes never inherit host secrets; rotation/rollback are tested; and write operations never duplicate on lost responses.

## 27. Summary

**Deploying Spring AI MCP securely requires least privilege across every layer, not merely storing an API key in an environment variable.** Secrets need owners, scopes, lifecycles, secure delivery, and rotation; workloads need distinct service identities; OS and containers must grant only the file, syscall, process, and network access truly required.

For **STDIO**, focus on child process permissions, environment allowlists, and keeping stdout exclusively for the protocol. For **Streamable HTTP**, protect connections with TLS and version-appropriate authentication/authorization, keeping inbound tokens separate from backend credentials. For **systemd/Kubernetes**, use non-root users, sandboxing, read-only secrets, minimal Kubernetes API access, network allowlists, and verification in the real target runtime.

Finally, **a service account is no substitute for end-user authorization**, a session is no substitute for a bearer token, and a file-protected secret remains dangerous if its backend permissions are too broad. Design rotation, rollouts, rollbacks, logging, and negative tests from day one; if a secret leaks, contain and revoke its authority rather than merely deleting text from a file.
