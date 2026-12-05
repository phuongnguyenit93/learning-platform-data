# ACL Tokens, Secure Connections, and Behavior When Consul Fails

## 1. Three Layers to Protect When Reading Configuration from Consul

Spring Cloud Consul Config reads data from the Consul Key/Value Store and loads matching values into the Spring `Environment`. In production environments, the application must prove it is authorized to read the right configuration scope, connect to the right Consul agent/server, and have an explicit policy for handling Consul unavailability.

Three layers must be designed together:

1. **ACL tokens and policies** determine which keys an application can read in Consul KV.
2. **TLS/mTLS** protects data in transit and authenticates the peer; mTLS also authenticates the application if Consul requires client certificates.
3. **Failure policy** defines whether the application is allowed to start when Consul fails or must halt, how long it retries, and how it behaves if Consul disconnects after startup.

A valid token does not replace TLS. Successful TLS does not grant KV read permission. And allowing an application to start when Consul fails does not automatically produce a safe replacement configuration.

## 2. How Do Consul ACLs Work?

Consul Access Control Lists (ACLs) control access to Consul's API, CLI, UI, and resources. An ACL token is attached to one or more policies, roles, or service identities. When an application sends a request to Consul, the token determines which operations the request is permitted to perform.

Key concepts:

| Component | Role |
|---|---|
| ACL token | Credential sent by the client when calling the Consul API. SecretID is the sensitive value to keep secret. |
| AccessorID | Identifier for managing, looking up, or revoking a token; do not use instead of SecretID to authenticate requests. |
| Policy | Set of rules granting or denying permissions on KV, services, nodes, and other resources. |
| Role | Group of multiple policies assigned to tokens by role. |
| Default policy | Determines behavior when no rule matches. Production should use `deny`. |

ACLs can be enabled on Consul via agent configuration. Example:

```hcl
acl {
  enabled        = true
  default_policy = "deny"
}
```

`default_policy = "deny"` establishes an allowlist model: only explicitly granted operations are permitted. When enabling ACLs on an existing datacenter, plan the bootstrap token, assign tokens to agents, issue policies to applications, and roll out in sequence; do not switch the default policy while agents still lack required tokens.

## 3. Identifying the KV Paths the Application Needs to Read

Spring Cloud Consul Config defaults to prefix `config` and shared context `application`. The application name typically comes from `spring.application.name`, and profiles come from active profiles. For example, for `order-service` running with the `prod` profile, common contexts include:

```text
config/order-service,prod/
config/order-service/
config/application,prod/
config/application/
```

The exact contexts depend on `spring.cloud.consul.config.prefix`, `default-context`, `name`, `profile-separator`, profiles, and storage format. If using `YAML` or `PROPERTIES` format, file content is placed in a child key whose default name is `data`. If using `FILES`, filenames can become individual keys.

Before creating an ACL policy, inspect the actual keys in the Consul UI/API and record the exact prefixes the application must read. Do not copy sample policies blindly if your system changed the prefix, separator, or format.

## 4. Creating a Read-Only Configuration Policy

For example, `order-service` needs to read the shared `application` configuration and its own configuration. The policy can restrict access to those two context regions:

```hcl
# Shared configuration for all applications in this environment.
key_prefix "config/application" {
  policy = "read"
}

# Configuration owned by order-service.
key_prefix "config/order-service" {
  policy = "read"
}
```

`read` allows reading KV under the prefix without modifying or deleting data. An application that only reads configuration does not need `write`, `acl = "write"`, `operator`, `agent`, or cluster management permissions.

Create the policy with the Consul CLI:

```bash
consul acl policy create \
  -name "order-service-config-read" \
  -description "Read shared and order-service configuration" \
  -rules @order-service-config-read.hcl
```

If the system enables `acl.enable_key_list_policy`, recursive prefix reads may require `list` permission on the prefix. Check Consul's ACL configuration and the API used by your Spring Cloud Consul version; do not grant broader permissions simply to bypass `permission denied` errors.

### Permission Scope to Check

| Scenario | Policy to consider |
|---|---|
| Reading only a single service's configuration | Service-specific prefix and required profile contexts. |
| Also reading shared values | Corresponding `application` context prefix. |
| Using multiple profiles | Ensure policy matches contexts with the actual profile separator. |
| Using `FILES` format | Grant permissions on prefixes containing the corresponding file keys. |
| Same application uses both Config and Discovery | Separate KV read permissions and service lookup permissions where possible. |

A policy that reads all of `config/` may work for quick testing, but is usually too broad for production: one service's token could read other services' configurations if all reside under that prefix.

## 5. Creating a Dedicated Token per Workload

After creating the policy, issue a token for the workload:

```bash
consul acl token create \
  -description "order-service production config reader" \
  -policy-name "order-service-config-read"
```

Store the `SecretID` returned by Consul in a secret manager or the platform's secret injection system. Do not commit SecretID to Git, log it, or place tokens in URLs. `AccessorID` can be used for token administration, while requests require SecretID.

Prefer a separate token per service, environment, or workload. If all applications share one token, compromising one application makes it difficult to contain blast radius and revoke access for that application alone.

### Configuring the ACL Token in Spring Cloud Consul Config

Spring Cloud Consul has a dedicated property for the configuration read token:

```yaml
spring:
  cloud:
    consul:
      config:
        acl-token: ${CONSUL_CONFIG_ACL_TOKEN}
```

`spring.cloud.consul.config.acl-token` is used for KV fetches and Config Watch. Supply the value via environment variables, Kubernetes Secrets, Vault, or an appropriate secret manager. Do not place literal tokens in committed `application.yml` files.

If the application also uses Consul Service Discovery, that feature has its own token property:

```yaml
spring:
  cloud:
    consul:
      config:
        acl-token: ${CONSUL_CONFIG_ACL_TOKEN}
      discovery:
        acl-token: ${CONSUL_DISCOVERY_ACL_TOKEN}
```

A KV read token does not automatically grant permission to read the service catalog. Likewise, a discovery token does not automatically grant permission to read configuration. Tokens can be shared if the policy is intentionally designed that way, but separating tokens enforces least privilege and limits impact if one credential is exposed.

## 6. Verifying Tokens Before Running the Application

When encountering ACL errors, check in order:

1. Has the token been issued and not revoked or expired?
2. Is the application using the right property `spring.cloud.consul.config.acl-token`?
3. Does the token have the right policy attached?
4. Does the policy allow `read` on all contexts the application requests?
5. Do the prefix, profile separator, default context, and format match the actual KV paths?
6. Does the Consul agent have ACLs enabled with the appropriate default policy?
7. If using Config Watch, does the token have permission to read the watched prefixes?

You can verify permissions with a KV request using the token in an administrative environment. Do not run commands that display tokens on shared terminals or leave tokens in command history. If CLI token verification is needed, use your environment's secure secret input mechanism and mask output.

## 7. HTTPS Connections to the Consul Agent

Spring Cloud Consul defaults to connecting to the Consul agent at `localhost:8500` over HTTP. In production, configure the agent's HTTPS endpoint and a valid trust chain.

Connection configuration example:

```yaml
spring:
  cloud:
    consul:
      host: ${CONSUL_HOST}
      port: ${CONSUL_HTTPS_PORT:8501}
      scheme: https
      config:
        acl-token: ${CONSUL_CONFIG_ACL_TOKEN}
```

`scheme: https` selects the HTTP API over TLS; the HTTPS port is typically configured as `8501`, though you must use the exact listener port of the Consul agent in your deployment environment. If scheme is omitted, the client may use HTTP.

TLS protects data in transit and helps the client authenticate the server via certificate chain/hostname verification. Do not disable certificate or hostname verification to make a test connection succeed; install the internal CA properly and use a hostname matching the certificate's Subject Alternative Name.

## 8. Configuring Certificates and Keystores in Spring Cloud Consul

Spring Cloud Consul provides the `spring.cloud.consul.tls.*` property group for certificates and keystores. Common properties include:

| Property | Meaning |
|---|---|
| `spring.cloud.consul.tls.certificate-path` | Path to the certificate file configured for TLS. |
| `spring.cloud.consul.tls.certificate-password` | Password to open the certificate if the format requires one. |
| `spring.cloud.consul.tls.key-store-instance-type` | Keystore type, for example `PKCS12`. |
| `spring.cloud.consul.tls.key-store-path` | Path to the keystore containing key/certificate material. |
| `spring.cloud.consul.tls.key-store-password` | Password to open the keystore. |

Example configuration skeleton with a PKCS12 keystore:

```yaml
spring:
  cloud:
    consul:
      host: ${CONSUL_HOST}
      port: 8501
      scheme: https
      tls:
        certificate-path: ${CONSUL_CERTIFICATE_PATH}
        certificate-password: ${CONSUL_CERTIFICATE_PASSWORD:}
        key-store-instance-type: PKCS12
        key-store-path: ${CONSUL_KEYSTORE_PATH}
        key-store-password: ${CONSUL_KEYSTORE_PASSWORD}
```

This is an illustrative skeleton of property names. Exact certificate file, keystore semantics, and supported formats depend on the Spring Cloud Consul version and the HTTP client used by the release train. Consult the property appendix for your exact version, then test the handshake with Consul's CA/certificate before broad rollout. Do not put keystore passwords or private keys into repositories.

If Consul only requires HTTPS server authentication, the client needs to trust the CA that signed the server certificate. If Consul requires a client certificate, the client must also present a certificate/private key issued by a CA trusted by the agent. These two cases are distinct; having HTTPS does not mean mTLS is enabled.

## 9. Distinguishing TLS for HTTP API, Agent RPC, and Service Mesh

Consul has multiple communication planes. Configuring TLS on one plane does not automatically protect all other planes.

| Channel | Goal | Mechanisms to verify |
|---|---|---|
| Spring Boot client → Consul HTTP API | Protect KV/Discovery requests through agent HTTP(S). | `spring.cloud.consul.scheme`, port, CA trust, and client certificate if required by the agent. |
| Consul agent ↔ agent RPC | Protect internal communication among Consul nodes. | `tls.internal_rpc`, CA, certificates, `verify_incoming`, `verify_outgoing`, hostname verification. |
| Service mesh traffic | Protect workload/service-to-service traffic via proxy. | Mesh CA, service identity, mTLS, and service intentions. |
| Gossip between agents | Protect membership/gossip information. | Gossip encryption key, key management, and rotation. |

Example Consul agent using TLS for the HTTPS listener and requiring client certificates:

```hcl
addresses {
  https = "0.0.0.0"
}

ports {
  https = 8501
}

tls {
  https {
    ca_file                 = "/etc/consul/pki/ca.pem"
    cert_file               = "/etc/consul/pki/server.pem"
    key_file                = "/etc/consul/pki/server-key.pem"
    verify_incoming         = true
    verify_outgoing         = true
    verify_server_hostname  = true
  }
}
```

`verify_incoming = true` on the HTTPS listener requires the client to present a valid certificate signed by a trusted CA. If only encryption and server authentication are needed, the configuration may differ; the decision must align with the client configuration. `verify_server_hostname` verifies that the certificate belongs to the expected hostname, reducing the risk of misconnection or spoofing.

TLS between Consul agents and service mesh TLS are two separate mechanisms. Do not treat a Spring Boot client reaching port `8501` as proof that internal RPC or service-to-service traffic is protected.

## 10. Rotating ACL Tokens and Certificates

Do not use a single long-lived token for all applications. When a token is compromised, permissions change, or periodic rotation is required, follow a rollback-capable procedure:

1. Create a properly scoped policy and a new token.
2. Deliver the new SecretID via the secret manager/workload platform.
3. Roll out the new token to target applications; if the token is loaded during Config Data/bootstrap, determine whether instances must restart for the new token to take effect.
4. Verify applications read the right contexts and Config Watch works.
5. Revoke the old token after confirming no valid workload still uses it.
6. Check audit logs and confirm old requests are no longer accepted.

When rotating certificates/CAs:

1. Issue new certificates and prepare the trust chain for clients/agents.
2. Deploy the new CA into trust stores during the transition window if changing CAs.
3. Install the new certificates on the corresponding servers/agents and clients.
4. Verify TLS handshake, hostname, and mTLS before revoking old certificates.
5. Revoke old certificates, delete unused private keys, and verify every instance picked up the new configuration.

Do not revoke an old CA or token before required instances have switched to the new credentials. For compromised keys, prioritize incident response and emergency revocation per security policy.

## 11. When Consul Fails at Startup: Fail-Fast or Fallback?

Spring Cloud Consul Config can be used via Spring Boot Config Data import or legacy bootstrap. How the configuration source is declared directly affects startup behavior.

### Required Config Data Import

```yaml
spring:
  config:
    import: "consul:"
```

When the import omits `optional:`, Consul Config is a required source. If required configuration cannot be loaded, the application can fail startup. This is appropriate when missing centralized configuration prevents the service from running safely.

### Optional Config Data Import

```yaml
spring:
  config:
    import: "optional:consul:"
```

`optional:consul:` allows the application to continue starting when the Consul source is unavailable according to Config Data rules. The application must then have local/default configuration or another source sufficient to operate safely.

Do not use optional as a way to mask ACL or TLS errors. Invalid tokens, invalid certificates, hostname mismatches, or configuration data errors should be surfaced and tested according to your version's behavior. Test separately for Consul down, missing keys, rejected tokens, and TLS handshake failures.

### Legacy Bootstrap and Fail-Fast

In legacy configuration, there is the property:

```yaml
spring:
  cloud:
    consul:
      config:
        fail-fast: true
```

`spring.cloud.consul.config.fail-fast` defaults to `true` in the current property reference. If set to `false`, the module can log a warning and allow the application to continue when Consul cannot be read during configuration loading. With `spring-cloud-starter-bootstrap` or legacy bootstrap processing, the property must be placed in `bootstrap.yml` to take effect early enough.

Do not confuse `spring.cloud.consul.config.fail-fast` with `spring.cloud.consul.discovery.fail-fast`: one controls configuration loading, while the other controls service registration/Discovery.

## 12. Retry When Consul Is Temporarily Unavailable

Spring Cloud Consul has a retry property group:

```yaml
spring:
  cloud:
    consul:
      retry:
        enabled: true
        initial-interval: 1000
        max-attempts: 6
        max-interval: 2000
        multiplier: 1.1
```

The values above illustrate the common backoff configuration in the current property reference:

- `enabled`: enables/disables retry.
- `initial-interval`: initial wait interval, in milliseconds.
- `max-attempts`: maximum number of attempts.
- `max-interval`: cap on wait time between attempts.
- `multiplier`: exponential backoff multiplier.

Retry fits transient errors such as a slow-starting Consul agent or a brief network interruption. Retry cannot fix a wrong token, a policy lacking permissions, an expired certificate, or a hostname mismatch. Persistent configuration errors will keep failing until fixed.

Older release trains may require adding `spring-retry` and `spring-boot-starter-aop` to use retry; newer releases may have different mechanics. Manage versions with the Spring Cloud BOM and check the documentation for your exact release train before adding dependencies.

## 13. Config Watch While the Application Is Running

Config Watch monitors the loaded KV contexts. When Consul reports an index change, Spring Cloud Consul publishes a `RefreshEvent` so the application refreshes the Environment and refresh-capable beans.

Example configuration:

```yaml
spring:
  cloud:
    consul:
      config:
        watch:
          enabled: true
          delay: 1000
          wait-time: 55
```

Meaning:

- `watch.enabled`: enables/disables Config Watch; defaults to `true` in the current property reference.
- `watch.delay`: wait time between watch calls, in milliseconds; typically defaults to `1000`.
- `watch.wait-time`: long-poll wait duration for a Consul query, in seconds; typically defaults to `55` and must be smaller than the corresponding HTTP client timeout.

Watch uses blocking queries to reduce continuous polling requests. When the KV index changes, the client recognizes that the context changed and publishes a refresh event. Beans that need new values must still be rebound or use `@RefreshScope` according to their lifecycle.

## 14. What Happens If Consul Disconnects After Startup?

Unlike startup, a Consul error during watch normally does not stop the entire JVM. Config Watch continues retrying on subsequent cycles and logs warnings when queries fail. Values already loaded into the Spring `Environment` remain in memory; they do not vanish simply because Consul becomes temporarily unreachable.

Common consequences:

- The application continues processing requests using previously loaded configuration as long as other business dependencies remain healthy.
- New changes in Consul are not detected or refreshed yet.
- When Consul recovers, watch can detect the new index and emit a refresh event.
- If the application restarts while Consul is still failing, behavior depends on required/optional import and fail-fast policy.

This is why you must distinguish the ability to keep running with cached configuration from the ability to start new instances. A cluster may still have old instances serving traffic while an autoscaler or deployment cannot launch new instances because Consul is unavailable.

Do not let applications run indefinitely on stale configuration if a new change involves credential revocation, access restrictions, or emergency security controls. Establish an incident-response procedure and an explicit decision on whether continued serving is permitted.

## 15. Designing Safe Fallbacks

If the environment allows startup when Consul is unavailable, fallback configuration must be sufficient for correct operation without weakening security.

Example:

```yaml
spring:
  config:
    import: "optional:consul:"

orders:
  request-timeout: 3s
  max-items-per-request: 20
```

These local values should only be safe defaults for pre-designed environments and business rules. Never hardcode production passwords, API keys, private keys, or backup credentials into packaged configuration files.

For mandatory properties, use validation so the application fails clearly when valid values are missing:

```java
@Validated
@ConfigurationProperties(prefix = "orders")
public record OrdersProperties(
        @NotNull Duration requestTimeout,
        @Min(1) int maxItemsPerRequest) {
}
```

Fallbacks should be evaluated by configuration category:

| Configuration category | Is fallback acceptable? | Notes |
|---|---|---|
| Default timeout | Possibly | Choose a safe bounded value to avoid hanging requests. |
| Logging level | Usually yes | Use a controlled default level. |
| Data-affecting feature flags | Needs evaluation | Choose a business-safe default state. |
| Database password/API key | Never use dummy values | Valid secret required; if missing, fail startup or refuse traffic. |
| Authorization policy/secret rotation | Should not use stale values indefinitely | Handle per incident response and security policy. |

## 16. Distinguishing Config Failures from Service Discovery Failures

Spring Cloud Consul provides multiple independent features. An application may be able to read KV while failing to look up services, or register as a service successfully while failing to fetch configuration.

| Feature | Related properties | Typical ACL permissions |
|---|---|---|
| Reading KV config | `spring.cloud.consul.config.*` | `key_prefix` read on required contexts. |
| Config Watch | `spring.cloud.consul.config.watch.*` | KV read/watch permissions on corresponding contexts. |
| Service Discovery | `spring.cloud.consul.discovery.*` | Service/node/catalog read permissions per queries. |
| Service Registration | `spring.cloud.consul.discovery.register` and related properties | Required service/node write permissions. |

Do not grant `service_prefix "" { policy = "write" }` just so an application can read configuration. If an application does not register as a service, auto-registration can be disabled as needed while retaining only required KV permissions.

## 17. Common Troubleshooting

| Symptom | Causes to check | Resolution |
|---|---|---|
| HTTP 403 or `permission denied` reading KV | Token lacks `read` on the context or token is not sent. | Check `config.acl-token`, policy prefixes, and actual KV paths. |
| Missing properties with no error | Context/key does not exist, wrong prefix/profile/name, or policy filters keys. | Check Consul KV path, `default-context`, `name`, separator, and format. |
| 401/403 after token rotation | Workload still uses old SecretID or new token lacks attached policy. | Issue new token, roll out to clients, and verify before revoking old token. |
| TLS handshake failure | Untrusted CA, expired certificate, missing client cert, or invalid certificate chain. | Check trust chain, keystore, certificate validity, and agent mTLS config. |
| Hostname verification failure | Target host does not match certificate SAN. | Use a valid DNS name in the certificate or reissue certificate with proper SAN. |
| 404 or Config Data resource not found | Key/context does not exist, wrong path, or required import. | Check KV contexts and decide whether to use `optional:consul:`. |
| Application fails to start when Consul is down | Required import or `fail-fast=true`. | Choose fail-fast or fallback per environment; do not disable fail-fast indiscriminately. |
| Application starts but lacks properties | Optional/fail-fast false allows continuing with incomplete local config. | Add safe fallbacks and validation for mandatory properties. |
| Config Watch does not refresh | Watch disabled, token lacks read access, mismatched wait-time/timeout, or bean does not support refresh. | Check watch, ACLs, logs, Environment, and `@RefreshScope`/rebinding. |
| Config works but Discovery returns empty | Discovery token lacks permissions or service unregistered/critical health check. | Check `discovery.acl-token`, service policy, and health status. |

During investigation, never log tokens or secret contents. Record error codes, endpoints, contexts, profiles, TLS status, and relevant policy names for tracing.

## 18. Secure Operations Checklist

- [ ] ACLs enabled on Consul and `default_policy` set to `deny` per production policy.
- [ ] Each workload uses a dedicated token or an approved role-scoped token.
- [ ] Config token only has read permission on required KV prefixes.
- [ ] Discovery token is separated if the application needs service catalog/registration.
- [ ] SecretID delivered via secret manager and absent from Git, images, and logs.
- [ ] Consul HTTP API uses HTTPS with valid CA and hostname verification.
- [ ] mTLS enabled if client certificates are required; agent RPC and service mesh evaluated separately.
- [ ] Certificates, ACL tokens, and keys have rotation, revocation, and audit schedules.
- [ ] Startup policy explicitly chosen: mandatory/fail-fast or optional/fallback.
- [ ] Retry and Config Watch configured appropriately for timeouts and Consul load.
- [ ] Mandatory properties have validation; fallbacks contain no dummy credentials or stale secrets.
- [ ] Dashboards/log alerts exist for ACL, TLS, watch, and Consul availability errors.
- [ ] Consul unavailability and token/certificate rotation drills conducted.

## 19. Lab Exercises

### Step 1: Enable ACL with Default Deny

In a Consul dev cluster, enable ACLs, create a KV read policy for the test configuration prefix, and create a dedicated token for `order-service`.

**Expected outcome:** unauthenticated requests are rejected and the valid token can only read the granted prefixes.

### Step 2: Connect Spring Cloud Consul Config with Token

Add `spring-cloud-starter-consul-config`, configure `spring.config.import=consul:`, and pass the token via the `CONSUL_CONFIG_ACL_TOKEN` environment variable.

**Expected outcome:** the application reads its own context and the shared context; no literal token exists in the repository.

### Step 3: Test an Under-Privileged Token

Create a token with read permission on only a different prefix, run the application, and observe the error. Then update the policy to the proper scope.

**Expected outcome:** distinguish invalid-token errors from valid-token-insufficient-permission errors.

### Step 4: Enable HTTPS

Configure Consul's HTTPS listener with a test certificate, configure the client with `scheme: https`, the right port, and trust material. Test a mismatched CA or wrong hostname in the lab environment.

**Expected outcome:** verify the client connects only when the certificate chain and hostname are valid.

### Step 5: Compare Fail-Fast and Optional Import

Stop Consul and run with `consul:`; record whether the application stops. Run again with `optional:consul:` and prepared local fallbacks.

**Expected outcome:** understand how startup decisions affect behavior when the configuration source is unavailable.

### Step 6: Simulate a Post-Startup Outage

Start the application while Consul is healthy, then stop Consul and update a KV key. Monitor Config Watch logs, current values in the application, and behavior when Consul comes back online.

**Expected outcome:** understand how runtime watch outages differ from bootstrap errors at startup.

### Step 7: Rotate the Token

Create a new token attached to the same policy, deploy it to the workload, verify Config Watch/Config Data works, and then revoke the old token.

**Expected outcome:** swap credentials without causing unplanned access loss for the application.

## 20. Self-Check

1. How do an ACL token, a policy, and a role differ?
2. Why should production set Consul's `default_policy` to `deny`?
3. What KV permissions does a read-only configuration token need?
4. Why should `config.acl-token` and `discovery.acl-token` be separated?
5. How does SecretID differ from AccessorID?
6. Which connection properties do HTTPS and mTLS protect?
7. How does TLS between a Spring Boot client and the HTTP API differ from TLS between Consul agents and service mesh?
8. How does `spring.config.import=consul:` differ from `optional:consul:`?
9. Which phase does `spring.cloud.consul.config.fail-fast=false` affect?
10. Which errors can retry solve and which errors can it not solve?
11. How does Config Watch react when Consul loses connectivity after the application has started?
12. Why can an already-running application continue using cached configuration while a new instance fails to start?
13. What must be verified when Consul returns 403, TLS handshake fails, or a KV context is not found?
14. What steps make up a safe token rotation procedure?

Upon completing the exercises, learners can issue ACL tokens following least privilege, establish appropriate HTTPS/mTLS connections, choose controlled fail-fast or fallback policies, and operate applications safely when Consul is temporarily unavailable.

## References

- [Spring Cloud Consul – Common Application Properties](https://docs.spring.io/spring-cloud-consul/reference/appendix.html): ACL tokens, TLS, retry, Config Watch, and configuration properties.
- [Spring Cloud Consul – Distributed Configuration with Consul](https://docs.spring.io/spring-cloud-consul/reference/): Config Data import, fail-fast, Config Watch, and retry.
- [HashiCorp Consul – ACL Policies](https://developer.hashicorp.com/consul/docs/secure/acl/policy): policies, `key_prefix`, read/write/deny permissions, and token scoping.
- [HashiCorp Consul – ACL Bootstrap](https://developer.hashicorp.com/consul/docs/secure/acl/bootstrap): enabling ACLs, default deny, and bootstrap tokens.
- [HashiCorp Consul – Manage Agent mTLS Encryption](https://developer.hashicorp.com/consul/docs/secure/encryption/tls/mtls): CAs, certificates, mutual authentication, and TLS rotation.
- [HashiCorp Consul – TLS Configuration Parameters](https://developer.hashicorp.com/consul/docs/reference/agent/configuration-file/tls): `verify_incoming`, `verify_outgoing`, `verify_server_hostname`, and the TLS stanza.
