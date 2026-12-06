# Separating Operational Clients from Application Identities in Spring Vault

## 1. Problem and Objectives

In a Java system using **HashiCorp Vault**, a business service typically only needs to read certain KV secrets, call Transit to encrypt data, request dynamic credentials, or obtain PKI certificates. Conversely, an operational tool may need to list mounts, inspect auth methods, manage ACL policies, or enable a secrets engine. Both workloads share the same Vault server, yet **must not share an administrative identity**.

**Spring Vault** provides **VaultOperations** (usually implemented by **VaultTemplate**) and APIs such as **opsForKeyValue(...)**, **opsForTransit(...)**, **opsForPki(...)**, and **opsForSys()**. They merely provide a way to invoke HTTP APIs; **Vault ACLs and the identity attached to the token** ultimately decide which requests are allowed.

If an application configures an administrative token on the default **VaultTemplate**, every service that injects that bean can wield a token with far broader permissions than business logic requires. A logic bug, an exploited endpoint, or a configuration leak can escalate into a Vault-wide incident.

Lesson objectives:

- Distinguish **runtime clients** from **operations/provisioning clients** by responsibility and privilege.
- Design **two VaultTemplate beans using two distinct identities**, managing authentication/sessions separately and injecting the right bean.
- Understand why two Java beans alone do not form a security boundary if both tokens still live in the same process.
- Configure **least-privilege** ACL policies, including **sys/** paths for operational tasks.
- Verify via tests that the application can perform its authorized tasks while being denied when calling the System API.
- Safely operate tokens/leases, TLS connections, auditing, and workload deployments.

Running example:

- **order-api**: a Spring Boot application that needs to read KV v2 **kv-app/data/orders/config** and encrypt via **transit/encrypt/orders**.
- **vault-ops**: an independent operational job that needs to read the secrets engine list **sys/mounts** and auth methods **sys/auth**. When an approved change occurs, a separate provisioning job may be granted permissions to create a test mount.

## 2. True Separation Means Identity Separation

~~~mermaid
flowchart TB
    subgraph App["Workload: order-api"]
        S["Business service"]
        S --> VT1["VaultTemplate runtime"]
        VT1 --> AU1["Auth: role order-api"]
    end
    subgraph Ops["Workload: vault-ops"]
        J["Inventory / provisioning job"]
        J --> VT2["VaultTemplate ops"]
        VT2 --> AU2["Auth: role vault-ops"]
    end
    AU1 --> P1["ACL: KV/Transit as needed"]
    AU2 --> P2["ACL: required sys/ endpoints"]
    P1 --> V["HashiCorp Vault"]
    P2 --> V
~~~

Both clients can connect to the **same Vault cluster**, trust the **same TLS CA**, and use the same **spring-vault-core** library. The decisive point is that they log in using **two workload identities** bound to **two different policy sets**.

| Property | Application Client | Operational Client |
| --- | --- | --- |
| Purpose | Read secrets, encrypt/decrypt, request certs/credentials | Inspect system state, manage mounts/auth/policies when assigned |
| Identity | Role and service account of **order-api** | Role and service account of **vault-ops** |
| Token | Business permissions only | Required ops permissions only |
| Runtime location | Request-serving process | Isolated operational job/service |
| Execution schedule | Continuous | Scheduled, task-based, or event-driven |
| Audit | Identifies the business service | Identifies the job/operator and action |
| Outcome calling sys API | Normally **403** | Permitted on specific endpoints |
| Risk if token leaks | Bounded to app permissions | Bounded to granted ops scope |

**Two differently named VaultTemplate beans using the same token do not separate permissions.** Even two distinct tokens do not establish a strong boundary if **order-api** can read the ops token from environment variables, Secret volumes, memory, or shared configuration. Place ops credentials in a **separate workload** inaccessible to order-api.

## 3. Least-Privilege Policies in Vault

### 3.1 Runtime Policy

Example **order-api.hcl** file:

~~~hcl
path "kv-app/data/orders/config" {
  capabilities = ["read"]
}

path "transit/encrypt/orders" {
  capabilities = ["update"]
}
~~~

KV v2 uses the **data/** endpoint to read values. **transit/encrypt/** uses the **update** capability. This policy does not allow reading other secrets, does not allow decryption, and grants no **sys/** access. If the application needs additional features, open only exact paths after reviewing the use case; never add **path "*"**.

### 3.2 Observation Ops Policy

Example **vault-ops-observe.hcl** file:

~~~hcl
path "sys/mounts" {
  capabilities = ["read"]
}

path "sys/auth" {
  capabilities = ["read"]
}
~~~

A job with this policy can call the defined observation endpoints without permission to create or delete mounts. With **VaultSysOperations**, the corresponding methods are **getMounts()** and **getAuthMounts()**.

When creating a mount in a test environment, grant permissions on **one specific path** strictly to the provisioning job, for example:

~~~hcl
path "sys/mounts/kv-sandbox" {
  capabilities = ["create", "update", "delete", "sudo"]
}
~~~

Some root-protected endpoints require the **sudo** capability alongside the corresponding action capability. **sudo** in Vault ACLs is not Linux sudo. Mount **delete** permission affects data/leases and should never be given to an always-on observation identity. Verify exact permissions against your Vault version and called APIs.

An authorized administrator can install both policies:

~~~bash
vault policy write order-api order-api.hcl
vault policy write vault-ops-observe vault-ops-observe.hcl
~~~

**Writing policies is not enough:** you must attach each policy to **two distinct auth roles or two distinct workload identities**. If both roles receive the same broad policy set, separating Java bean names does not reduce actual privileges.

### 3.3 Verifying Effective Capabilities

From a CLI session authenticated specifically as **order-api**:

~~~bash
vault token capabilities kv-app/data/orders/config
vault token capabilities transit/encrypt/orders
vault token capabilities sys/mounts
vault token capabilities sys/mounts/kv-sandbox
~~~

Expected results are **read**, **update**, **deny**, and **deny** respectively (when the token holds only the example policy).

With the **vault-ops-observe** token:

~~~bash
vault token capabilities sys/mounts
vault token capabilities sys/auth
vault token capabilities kv-app/data/orders/config
vault token capabilities sys/mounts/kv-sandbox
~~~

Expected: **read**, **read**, **deny**, **deny**. Vault can also attach policies via identity entities/groups, namespaces, or other constraints; therefore, always verify the **actual token in use** rather than reading HCL files alone.

## 4. Recommended Deployment Architecture

Prefer **two independent deployments**:

1. **order-api** runs under an application Kubernetes ServiceAccount/JWT/AppRole and authenticates to Vault via role **order-api**.
2. **vault-ops** runs under its own identity, receiving **vault-ops-observe** or a task-scoped provisioning policy.
3. Each workload creates its own **VaultTemplate**, **ClientAuthentication**, and **SessionManager**.
4. Runtime code never receives ops credentials; the ops job never needs to know business secrets.
5. Logs/audits and metrics distinguish request origins across the two identities.

~~~mermaid
sequenceDiagram
    participant A as order-api
    participant O as vault-ops
    participant V as Vault
    A->>V: Login with runtime role
    V-->>A: Token A, policy order-api
    O->>V: Login with ops role
    V-->>O: Token B, policy vault-ops-observe
    A->>V: GET kv-app/data/orders/config with A
    V-->>A: 200 (permitted secret)
    A->>V: GET sys/mounts with A
    V-->>A: 403 permission denied
    O->>V: GET sys/mounts with B
    V-->>O: 200 (mount inventory)
~~~

**A 403 when runtime calls sys/mounts is the desired behavior.** A test verifying denial is just as valuable as a happy-path business test because it verifies the privilege boundary.

## 5. Spring Vault Example with Deployment-Separated Configurations

The following example uses **org.springframework.vault:spring-vault-core** and the widely supported **VaultTemplate(VaultEndpoint, ClientAuthentication)** constructor. **TokenAuthentication** assumes the token is **supplied externally**, such as by a bootstrap system or agent. Production workloads should use workload authentication (Kubernetes/JWT/AppRole) with proper rotation/renewal; never hardcode static tokens in source code.

Both configuration classes live in the same repository for instructional clarity, but they must be **deployed as two separate workloads**. Profiles only select Java beans; Vault permissions and credential isolation are the real security controls.

### 5.1 Runtime VaultTemplate Configuration

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.core.env.Environment;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultTemplate;

@Configuration(proxyBeanMethods = false)
@Profile("app-runtime")
public class RuntimeVaultConfiguration {

    @Bean("runtimeVaultOperations")
    VaultOperations runtimeVaultOperations(Environment env) {
        String address = env.getRequiredProperty("app.vault.uri");
        String token = env.getRequiredProperty("app.vault.runtime-token");

        return new VaultTemplate(
                VaultEndpoint.from(address),
                new TokenAuthentication(token)
        );
    }
}
~~~

Only the **order-api** deployment receives the secret property **app.vault.runtime-token** through a trusted secret-management mechanism. This deployment **must never receive** the **app.vault.ops-token** property.

### 5.2 Operations VaultTemplate Configuration

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.core.env.Environment;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultTemplate;

@Configuration(proxyBeanMethods = false)
@Profile("ops-job")
public class OperationsVaultConfiguration {

    @Bean("opsVaultOperations")
    VaultOperations opsVaultOperations(Environment env) {
        String address = env.getRequiredProperty("app.vault.uri");
        String token = env.getRequiredProperty("app.vault.ops-token");

        return new VaultTemplate(
                VaultEndpoint.from(address),
                new TokenAuthentication(token)
        );
    }
}
~~~

The **vault-ops** deployment activates **ops-job**, receives its dedicated ops token, and receives no app-only secrets. Avoid activating both profiles simultaneously in a real deployment.

**Connection settings:** URIs should use HTTPS, e.g., **https://vault.internal.example:8200**. Before deploying to real environments, configure the truststore for Vault's CA, timeouts, and connection pooling appropriately. If using Spring Cloud Vault auto-configuration, audit default beans and verify which client gets autowired, never marking the ops bean **@Primary** for every component.

### 5.3 Runtime Service Uses Only the Runtime Bean

~~~java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public class OrderConfigurationService {

    private final VaultOperations vault;

    public OrderConfigurationService(
            @Qualifier("runtimeVaultOperations") VaultOperations vault) {
        this.vault = vault;
    }

    public VaultResponse loadConfiguration() {
        // KV v2 uses endpoint <mount>/data/<path>.
        return vault.read("kv-app/data/orders/config");
    }
}
~~~

**@Qualifier** ensures the business service receives the intended bean. Never return a raw secret-bearing **VaultResponse** over a public REST API or log the object. With KV v2, the actual payload normally lives inside **data.data** of Vault's JSON response.

### 5.4 Operations Service Uses Only the Ops Bean

~~~java
import java.util.Map;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultSysOperations;
import org.springframework.vault.support.VaultMount;

@Service
public class VaultMountInventoryService {

    private final VaultSysOperations sys;

    public VaultMountInventoryService(
            @Qualifier("opsVaultOperations") VaultOperations operations) {
        this.sys = operations.opsForSys();
    }

    public Map<String, VaultMount> listMounts() {
        return sys.getMounts();
    }
}
~~~

This inventory class lives in the ops deployment, not in the HTTP request path of **order-api**. Never expose an endpoint like **/admin/vault?path=...** accepting arbitrary paths and executing caller requests with the ops token. If an application must trigger an ops task, expose only **one specific operation** with authentication/authorization, input validation, mutation approval, and complete auditing.

**Boundary to remember:** two differently named beans in the same JVM can still be accessed across boundaries if the JVM is compromised. Separating processes/containers/service accounts and blocking runtime from reading ops credentials solves the root problem.

## 6. Separating ClientAuthentication and SessionManager

**ClientAuthentication** handles logging in or supplying a Vault token. **SessionManager** governs how tokens are re-acquired and managed throughout a session. Both objects must bind to **each workload's own identity**; never share a session manager or Vault token between runtime and ops.

~~~mermaid
flowchart LR
    A["Auth runtime"] --> B["SessionManager runtime"]
    B --> C["VaultTemplate runtime"]
    D["Auth ops"] --> E["SessionManager ops"]
    E --> F["VaultTemplate ops"]
    C --> G["Vault cluster"]
    F --> G
~~~

In Spring Vault:

- **SimpleSessionManager** obtains a token from **ClientAuthentication** and reuses it without proactively scheduling renewals or revocation.
- **LifecycleAwareSessionManager** manages lifecycle, scheduling renewals for renewable tokens and revoking login tokens on session close when appropriate, depending on token type and configuration.

The earlier example uses **TokenAuthentication** to illustrate the boundary and **does not handle automatic token refresh**. If a short-lived static token expires, use a purpose-built replacement mechanism or workload login. Never solve TTL failures by handing an ops token to runtime.

**Token TTL** differs from **dynamic secret lease TTL**, **wrapping token TTL**, and PKI certificate validity. When setting up a new client, verify token renewal, token revocation, re-login, JWT/role credential sources, and how the app behaves when Vault is temporarily unavailable.

An effective deployment pattern: an ops job obtains a short-lived per-run token, completes its assigned observation/provisioning task, logs audit details, and exits; **there is no need to keep administrative tokens resident in a runtime service's memory**.

## 7. Example Workload Authorization with Kubernetes

Assume Kubernetes Auth is enabled and configured to trust the cluster in Vault. Use two ServiceAccounts:

- **order-api-sa** in namespace **orders**, bound to Vault role **order-api**.
- **vault-ops-sa** in namespace **platform-ops**, bound to Vault role **vault-ops**.

An administrator can configure the roles:

~~~bash
vault write auth/kubernetes/role/order-api \
  bound_service_account_names="order-api-sa" \
  bound_service_account_namespaces="orders" \
  policies="order-api" \
  ttl="15m"

vault write auth/kubernetes/role/vault-ops \
  bound_service_account_names="vault-ops-sa" \
  bound_service_account_namespaces="platform-ops" \
  policies="vault-ops-observe" \
  ttl="10m"
~~~

This illustrates **role** bindings and omits Kubernetes auth engine setup, projected service account tokens, or **KubernetesAuthentication** in Spring Vault. When using KubernetesAuthentication, each deployment must specify its own role and authenticate with a workload-specific service account JWT.

Similarly, with AppRole or JWT/OIDC, each job gets its own role, bound claims/audience, token lifetime, and policies. In CI/CD, never reuse a static root token across all pipelines; grant ops privileges only to the appropriate job, tied to the target environment and deployment conditions.

If Vault uses namespaces, each VaultTemplate must target its corresponding namespace and policy. Two requests with identical paths in different namespaces can reach different resources; never infer equivalence from mount names alone.

## 8. Common Design Mistakes

| Practice | Issue | Fix |
| --- | --- | --- |
| A single VaultTemplate using a root token | Business service carries full Vault admin rights | Split runtime and ops identities with least-privilege ACLs |
| Two beans sharing the same token | Vault sees one identity; no real privilege boundary | Use two distinct auth roles and two truly separate tokens |
| Two distinct tokens inside the runtime container | Runtime can read and use the ops token | Deploy ops separately; isolate Secret volumes/environment |
| Relying on **@Profile** as a security control | Enabling the wrong profile or mounting the wrong secret still leaks privileges | Enforce workload identity, RBAC, secret distribution, and ACLs |
| Marking opsVaultOperations **@Primary** | Autowired components may silently receive the wrong client | Use explicit bean names and **@Qualifier**; separate deployments |
| Granting **sys/** wildcard to microservices | Opens permissions to alter many Vault components | Scope permissions by exact endpoint, method, and use case |
| Using the ops client as an arbitrary-path proxy | Callers can abuse the ops token | Expose only specific authorized actions with auditing |
| Testing only successful secret reads | Fails to catch excessive admin rights on runtime | Add tests asserting **403** on System APIs |
| Failing to manage token TTL/rotation | Operations fail once tokens expire | Use workload authentication and independent session management |
| Logging request bodies or X-Vault-Token | Leaks secrets/tokens into observability systems | Log minimal metadata and scrub sensitive fields |

## 9. Integration Testing Actual Permissions

Identity separation cannot be tested merely by mocking **VaultOperations**. You need a test Vault with two real identities, matching policies, KV v2 **kv-app**, and a dummy secret **orders/config**.

### 9.1 Runtime Can Read Only Its Permitted Secret

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.vault.VaultException;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@SpringBootTest
@ActiveProfiles("app-runtime")
class RuntimeVaultPermissionsIT {

    @Autowired
    @Qualifier("runtimeVaultOperations")
    VaultOperations runtime;

    @Test
    void readsAllowedKvAndCannotListSystemMounts() {
        VaultResponse response = runtime.read("kv-app/data/orders/config");
        assertThat(response).isNotNull();

        assertThatThrownBy(() -> runtime.opsForSys().getMounts())
                .as("Runtime token must not read sys/mounts")
                .isInstanceOf(VaultException.class)
                .hasMessageContaining("403");
    }
}
~~~

**Critical condition:** the test must receive **403 permission denied** from Vault. The snippet checks **VaultException**'s message in the way Spring Vault commonly surfaces it; depending on version, you may inspect the exact status on the exception/response. Timeouts, TLS failures, or a sealed Vault **must not count as PASS** for an authorization test.

### 9.2 Ops Reads Only Granted Metadata

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultMount;

@SpringBootTest
@ActiveProfiles("ops-job")
class OpsVaultPermissionsIT {

    @Autowired
    @Qualifier("opsVaultOperations")
    VaultOperations ops;

    @Test
    void listsMountsWithOperationsIdentity() {
        Map<String, VaultMount> mounts = ops.opsForSys().getMounts();
        assertThat(mounts).containsKey("sys/");
    }
}
~~~

This test only reads metadata and requires only the **vault-ops-observe** policy. Never call **mount(...)**, **unmount(...)**, **seal()**, **initialize(...)**, or **deletePolicy(...)** in tests running on a shared environment.

### 9.3 Expected Permission Matrix

| Request | order-api Token | vault-ops-observe Token |
| --- | --- | --- |
| GET **kv-app/data/orders/config** | Allowed | Denied |
| POST **transit/encrypt/orders** | Allowed | Denied |
| GET **sys/mounts** | Denied | Allowed |
| GET **sys/auth** | Denied | Allowed |
| POST **sys/mounts/kv-sandbox** | Denied | Denied |
| DELETE **sys/mounts/kv-sandbox** | Denied | Denied |

This matrix assumes tokens carry **no extra policies** widening access. If you must verify a provisioning job, use a third identity strictly inside a lab Vault with scoped mount paths and an isolated cleanup procedure.

## 10. Monitoring, Error Handling, and Safe Changes

**When runtime gets 403 on a sys API:** this is usually the intended boundary. Never "fix" it by adding ops policies to the runtime role.

**When ops gets 403 on sys/mounts:** confirm it received the right auth role, the token is valid, the namespace matches, and it holds **read** capability on the exact path. Some other sys endpoints have dedicated **sudo** rules, so grant permissions only after verifying the exact endpoint.

**When both clients hit connection failures:** inspect DNS, Vault address, CA/truststore, timeouts, Vault sealed/standby state, and network policies. Do not treat every exception as a permission error.

**When a client loses access after a policy update:** re-check the token's effective capabilities, verify entity/group bindings, and distinguish already-issued tokens from fresh logins. Vault policies can affect active sessions immediately.

**When an ops mutation times out:** Vault may have applied the change even though the client never received the response. Before retrying, read back the resource state, check audit logs, verify idempotency, and follow the runbook.

Suggested log format for correlation:

~~~text
service=order-api operation=kv-read status=200
service=order-api operation=sys-mounts-list status=403
service=vault-ops operation=sys-mounts-list status=200
~~~

Log only operation, status, timestamp, correlation ID, and logical identity; never log **Vault tokens**, JWTs, Secret IDs, private keys, KV plaintext, secret-bearing responses, or full paths if paths are sensitive. Restrict access to Vault audit logs and protect audit data under organizational policy.

If Spring Cloud Vault creates a default bean and bootstraps secrets at startup, audit auto-configuration so two Vault clients do not compete for **@Primary** or accidentally use an admin token. For sensitive applications, keep ops code out of runtime artifacts altogether whenever possible.

## 11. Practice Checklist

1. List only the endpoints runtime genuinely needs (KV, Transit, PKI, token/lease); never grant **sys/** permissions by default.
2. Assign separate auth roles for **runtime** and **ops**, with distinct policies, TTLs, namespaces, and credential sources.
3. Place the **runtime VaultTemplate** inside the application workload; place the **ops VaultTemplate** inside an independent operational job/service.
4. Use **@Qualifier** to select the right bean and never make the ops client the default bean for business services.
5. Choose **ClientAuthentication/SessionManager** matching token issuance, renew/revoke, TTL, and re-authentication needs for each workload.
6. Isolate ServiceAccounts/Secret volumes, RBAC, networking, TLS trust, and audit log access.
7. Test **allow** for valid paths and **403 deny** for out-of-scope paths; distinguish 403 from infrastructure failures.
8. Grant mutation rights only to specific jobs, with pre/post-change verification, auditing, and rollback plans.

**Technical conclusion:** separating operational clients from application identities in **SPRING_VAULT** spans two layers. In Java, use distinct **VaultOperations/VaultTemplate** beans and explicit dependency injection. In Vault and infrastructure, separate **workload identities, ACL policies, tokens/sessions, and credential-hosting environments**. Only when both layers are enforced can runtime handle KV, Transit, PKI, and secret lifecycles without holding Vault administrative power.

## Official References

- [Spring Vault — Introduction to VaultTemplate](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html).
- [Spring Vault — VaultTemplate API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultTemplate.html).
- [Spring Vault — VaultSysOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultSysOperations.html).
- [Spring Vault — Authentication Methods](https://docs.spring.io/spring-vault/reference/vault/authentication.html).
- [Spring Vault — SessionManager API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/SessionManager.html).
- [HashiCorp Vault — Policies](https://developer.hashicorp.com/vault/docs/concepts/policies).
- [HashiCorp Vault — System Mounts API](https://developer.hashicorp.com/vault/api-docs/system/mounts).
