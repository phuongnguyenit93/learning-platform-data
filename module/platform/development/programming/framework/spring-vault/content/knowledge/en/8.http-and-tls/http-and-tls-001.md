# Vault Address Scheme, Host, Port, and Prefix

## 1. What Does a Vault Address Describe?

A Java application using **Spring Vault** communicates with **HashiCorp Vault** over the HTTP API. Before `VaultTemplate` can read KV secrets, call Transit, request certificates from PKI, or manage tokens and leases, the HTTP client must know the **Vault server address** to connect to.

A base address typically takes the form:

```text
<scheme>://<host>[:<port>]
```

For example:

```text
http://127.0.0.1:8200
https://vault.example.internal:8200
https://vault.example.com
```

The base address is where requests are sent. It differs from the **API path** used to select a Vault operation. For example:

```text
https://vault.example.internal:8200/v1/secret/data/payments/database
└────────── base address ──────────┘└────────── API path ───────────┘
```

| Component | Example Value | Role |
| --- | --- | --- |
| Scheme | `https` | Specifies HTTP or HTTPS, determining whether TLS is used for the connection to the endpoint. |
| Host | `vault.example.internal` | DNS name or IP address reachable from the application. |
| Port | `8200` | The port on which the Vault API, load balancer, or reverse proxy is listening. |
| API prefix | `/v1` | The leading segment of the **HTTP API path** used by the Vault client. |
| Business path | `/secret/data/payments/database` | Indicates the `secret` mount, the KV v2 `data` route, and the secret path. |

When configuring the Vault endpoint for Spring Vault, normally only `https://vault.example.internal:8200` is passed. **Do not append `/v1`, `/secret`, `/transit`, or `/pki` to the base address**: those parts belong to the API request or mount configuration.

## 2. Scheme: `http` and `https`

The scheme is the part before `://`:

- `http://`: data is sent over unencrypted HTTP without TLS; best suited for a Vault dev server in an isolated testing environment.
- `https://`: HTTP connection protected by TLS; used in production and real operational environments, especially when exchanging tokens, secrets, and sensitive data.

The scheme must **match the actual protocol of the receiving endpoint**. For example, when the Vault listener only serves HTTPS on port 8200, configuring `http://vault.example.com:8200` is wrong even though the host and port are correct. Conversely, using `https` with an HTTP listener also causes a TLS handshake failure.

TLS also requires two independent conditions:

1. **Valid hostname:** the name Java connects to must match the Subject Alternative Name (SAN) of the TLS certificate at the terminating endpoint (Vault or the TLS-terminating proxy).
2. **Trusted certificate chain:** the HTTP client in the JVM must trust the CA that signed the certificate. For an internal CA, configure the truststore or appropriate HTTP client SSL settings.

A URL starting with `https://` **is not enough** to guarantee that TLS is configured properly. Never disable certificate verification as an operational workaround. For example, a certificate issued for `vault.example.com` is not automatically valid when the application connects using the IP address `10.0.1.20`.

> In a system with an ingress or load balancer terminating TLS, the scheme of the **address the application calls** reflects the connection from the application to the ingress/load balancer. How the proxy forwards traffic to Vault behind it should be examined separately.

## 3. Host: The Endpoint Name the Application Actually Sees

The host can be a public DNS name, internal DNS name, Kubernetes Service name, or IP address. Choose it based on the **network of the workload running Java**, not the administrator's location.

| Context | Example Host | Notes |
| --- | --- | --- |
| Vault dev server on the same machine as the app | `127.0.0.1` | Only valid when the application actually sees Vault over its own loopback interface. |
| Internal network | `vault.example.internal` | DNS must be resolvable from the application's runtime. |
| Kubernetes | `vault.vault.svc.cluster.local` | Service name and TLS certificate must be compatible. |
| Through ingress/load balancer | `vault.example.com` | The host is the entry point address; port is usually 443 if the ingress serves standard HTTPS. |

**Common pitfall:** `localhost` inside a container or Pod points to that container/Pod itself. If Vault runs in another service, `http://localhost:8200` will not route to Vault automatically. Similarly, `0.0.0.0` is typically a server-side **listener bind address**, not a host to put in client configuration for remote connections.

With Vault HA, applications typically connect to a DNS name/load balancer/Service configured for the cluster rather than hardcoding a single Pod or node. Vault's `api_addr` setting is the address Vault advertises for scenarios such as redirects; it does not replace setting the proper endpoint in the application.

## 4. Port: API Port and Internal Port Are Not the Same

The `port` value is the TCP port of the endpoint receiving HTTP requests:

| Port | Typical Scenario |
| --- | --- |
| `8200` | Common Vault HTTP API port when the listener uses standard configuration. |
| `8201` | Common Vault cluster communication port; **do not use as the HTTP API port for applications**. |
| `443` | HTTPS via load balancer/ingress; `:443` can be omitted in an `https://` URL. |
| `80` | Default port for `http://`; usually inappropriate for transmitting secrets outside isolated testing environments. |

`https://vault.example.com` and `https://vault.example.com:443` target the same TCP port 443. **HTTPS does not imply port 8200**: 8200 is merely Vault's common listener port, whereas HTTPS defaults to 443 when no port is specified in the URL.

If the system exposes Vault through a proxy on port 443, the application must use the **external port it connects to**, not backend port 8200 just because Vault listens there.

## 5. Understanding the Different Types of “Prefixes”

In the Vault/Spring ecosystem, several prefixes look similar in syntax but serve completely different roles:

| Prefix / Syntax | Example | Meaning |
| --- | --- | --- |
| `https://` or `http://` | `https://vault.example.com:8200` | Network URL scheme to the Vault API. |
| `/v1` | `/v1/sys/health` | Path prefix of the Vault HTTP API. |
| Mount path | `/secret`, `/transit`, `/pki` | Logical address of a secrets engine inside the API. |
| `vault://` | `spring.config.import: "vault://"` | **Spring Cloud Vault Config Data import** syntax; not a TCP/HTTP protocol to use as a Vault server URI. |
| Proxy prefix (if any) | `/vault` | A path added by a gateway; depends on rewrite rules and client support. |

### 5.1. `/v1` and Mount Paths Are Part of the API Request

The Vault HTTP API uses the `/v1` prefix. What follows depends on the engine, mount, and operation:

```text
GET  https://vault.example.internal:8200/v1/sys/health
GET  https://vault.example.internal:8200/v1/auth/token/lookup-self
GET  https://vault.example.internal:8200/v1/secret/data/payments/database
POST https://vault.example.internal:8200/v1/transit/encrypt/payment-key
POST https://vault.example.internal:8200/v1/pki/issue/web-server
```

These paths illustrate different APIs sharing **one Vault endpoint**. The mounts `secret`, `transit`, `pki` and the role/key names are only examples; on real systems they may have different names. In particular, `/data` in the KV v2 example is a KV v2 route segment, not a mandatory prefix for every secret type.

When using `VaultTemplate` and its corresponding operations, the library builds the required API URLs. Application authors should specify the mount and secret path in the appropriate operations API rather than embedding the full HTTP URL into a secret name.

### 5.2. `vault://` Does Not Replace `https://`

In an application using **Spring Cloud Vault** and the Config Data mechanism, you may see:

```yaml
spring:
  config:
    import: "vault://"
  cloud:
    vault:
      uri: "https://vault.example.internal:8200"
```

Here:

- `spring.config.import: "vault://"` instructs Config Data integration to fetch configuration from Vault (when the project has the supporting dependency/integration).
- `spring.cloud.vault.uri` is the actual HTTP(S) address of the Vault server.

Therefore, `vault://` must **not** be placed in `VAULT_ADDR`, `spring.cloud.vault.uri`, or the scheme of `VaultEndpoint`.

### 5.3. Proxy-Added Path Prefixes: Verify the Entire Path

Suppose a gateway exposes Vault at `https://gateway.example.com/vault`. Requests then pass through two mapping layers:

```text
Client  ->  https://gateway.example.com/vault/v1/sys/health
Gateway ->  https://vault-internal:8200/v1/sys/health
                (gateway strips the /vault prefix)
```

This route only works when the **gateway rewrites paths properly** and the HTTP client/Spring Vault configuration actually supports that base path. Do not assume that setting `spring.cloud.vault.uri: https://gateway.example.com/vault` alone will make every client version handle the path prefix correctly.

A simpler deployment option is to dedicate a hostname to Vault at the URL root, such as `https://vault.example.com`, so API routes start directly with `/v1`. If a proxy prefix must be used, verify the actual request URLs, redirects, and the gateway's rewrite contract.

**A namespace is not an arbitrary path prefix.** When using Vault Enterprise namespaces, a namespace is a separate context, typically sent via the `X-Vault-Namespace` header or the client's corresponding namespace configuration. Do not manually change the base address to `https://host/<namespace>/v1` without verifying against API docs and the actual configuration.

## 6. Configuration in Spring Vault and Vault Tools

### 6.1. Creating `VaultEndpoint` for `VaultTemplate`

For applications using **Spring Vault directly**, you can configure each component:

```java
import java.util.Objects;

import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultTemplate;

VaultEndpoint endpoint = new VaultEndpoint();
endpoint.setScheme("https");
endpoint.setHost("vault.example.internal");
endpoint.setPort(8200);

// Demonstrates authenticating with a token provided at runtime.
String token = Objects.requireNonNull(
    System.getenv("VAULT_TOKEN"), "VAULT_TOKEN is not configured");
ClientAuthentication authentication = new TokenAuthentication(token);

VaultTemplate vaultTemplate = new VaultTemplate(endpoint, authentication);
```

The example above solely illustrates creating an endpoint and passing a `ClientAuthentication` to `VaultTemplate`. In production environments, workloads can use Kubernetes authentication, AppRole, or another suitable authentication mechanism to avoid managing static tokens in source code. **The Vault address, authentication method, and Vault policy are three configurations with distinct responsibilities.**

If connecting over HTTPS with a private CA, the Java HTTP client also needs appropriate truststore/SSL configuration. Having the Vault CLI trust a CA does not automatically mean the HTTP client running inside the JVM trusts that CA.

### 6.2. With Spring Cloud Vault

When using Spring Cloud Vault to configure the connection, there are two common ways to declare the endpoint:

```yaml
# Option 1: declare the full URI
spring:
  cloud:
    vault:
      uri: "https://vault.example.internal:8200"
```

Or:

```yaml
# Option 2: declare the three components separately
spring:
  cloud:
    vault:
      scheme: https
      host: vault.example.internal
      port: 8200
```

Pick only **one approach** as the source of address configuration to avoid troubleshooting confusion. `uri` describes the full endpoint and takes precedence over separate host/port/scheme values in Spring Cloud Vault. These are **Spring Cloud Vault** properties; a project that only adds the Spring Vault library does not automatically receive this entire auto-configuration mechanism.

### 6.3. With the Vault CLI

The Vault CLI uses the `VAULT_ADDR` environment variable for the server address. Example in a Bash-style shell:

```bash
export VAULT_ADDR="https://vault.example.internal:8200"
export VAULT_CACERT="/etc/ssl/certs/vault-ca.pem" # if using an internal CA

vault status
```

`VAULT_ADDR` holds the **base address**, without appending `/v1`. `VAULT_CACERT` tells the **Vault CLI** which CA to use; do not confuse it with the Java application's truststore configuration.

## 7. Verify Layer by Layer Before Reading Secrets

Verify connectivity with a least-privileged endpoint first, then check secret access permissions. With Bash/curl:

```bash
# Only use --cacert if Vault uses a CA that must be explicitly specified.
curl --include --cacert /etc/ssl/certs/vault-ca.pem \
  "https://vault.example.internal:8200/v1/sys/health"
```

`sys/health` helps distinguish network/TLS errors from Vault's state. Depending on node state and health check parameters, the HTTP status may differ from `200` (e.g., standby, sealed, or uninitialized). Therefore, receiving an HTTP response from Vault does not mean Vault is ready to serve every API.

When accessing an actual secret, next verify the mount, engine version, authentication, and policy. A `403` error after a successful HTTPS connection usually points to token/policy issues, not an incorrect scheme or port.

| Symptom | Likely Cause | How to Check |
| --- | --- | --- |
| DNS cannot resolve host | Wrong DNS or workload lacks access to that DNS zone | Test host resolution from the application's actual runtime environment. |
| Connection refused / timeout | Wrong port, inactive listener, firewall, Service, or routing | Verify the target address and HTTP API port; do not confuse with cluster port 8201. |
| TLS handshake failure | HTTP/HTTPS mismatch, untrusted CA, or certificate host mismatch | Confirm scheme, SAN, certificate chain, and JVM truststore. |
| HTTP 404 | Wrong API route, wrong mount/KV version, or broken gateway rewrite | Compare the request path against `/v1` and the actual mount; check for duplicated prefixes. |
| HTTP 403 | Token lacks permissions, wrong auth context, or policy | Check authentication, namespace, and permissions on the exact API path. |
| Unexpected redirect | HA/leader node, inconsistent `api_addr`, or gateway misconfiguration | Inspect the response `Location` header and the address advertised by Vault. |

Never place tokens in URLs, query strings, or logs to “test connectivity”. For authenticated requests, tokens are sent via the client's proper authentication/header mechanism.

## 8. Self-Check with Three Scenarios

**Scenario A — Vault dev on the same machine:** HTTP listener on port 8200 and Java running on the same machine. Choose `http://127.0.0.1:8200`. Do not use this address once Java moves to another container or host unless Vault resides in the same loopback network namespace.

**Scenario B — Vault behind an HTTPS ingress:** users reach `https://vault.example.com` through an ingress on port 443; the ingress backend forwards to Vault on port 8200. Choose `https://vault.example.com` in the application. Do not change it to `:8200` unless port 8200 is actually exposed to clients.

**Scenario C — KV v2 and Transit on the same Vault:** `secret/data/app/db` and `transit/encrypt/app-key` are two API routes on the same server. Share `https://vault.example.internal:8200` as the endpoint and choose separate operations/mounts for each feature; do not create a “Vault URL” by hardcoding `/secret` onto the base URI.

### Key Takeaway

Whenever you encounter a Vault address, clearly separate **scheme + host + port** (where to connect), **`/v1` + mount + API path** (which operation to perform), and **`vault://`** (Spring Cloud Vault's Config Data prefix, if applicable). Separating these three layers makes it easy to pinpoint HTTP/TLS errors, avoid misconfiguration across deployment networks, and keep `VaultTemplate` operations for KV, tokens/leases, Transit, and PKI sharing one stable endpoint.
