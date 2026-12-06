# `TokenAuthentication` with Externally Issued Tokens

In the **Authentication Foundations** chapter of **Spring Vault**, there is a simple case that is easy to misunderstand: **the Java application has already received a Vault token from another system before calling Vault**. Instead of logging in itself using a Kubernetes JWT, AppRole, or certificate, the application passes the pre-existing token to `TokenAuthentication`, then uses `VaultTemplate` to read KV secrets, call Transit encryption, or request PKI certificates according to the permissions granted to that token.

This approach is especially useful when another process or service is already responsible for authenticating with HashiCorp Vault, such as Vault Agent, a workload bootstrap system, or a test harness. However, **being supplied a token** is different from **having the token lifecycle managed**: who issues, rotates, revokes, and replaces the token must be explicitly decided.

## 1. What Does an "Externally Issued" Token Actually Mean?

"External" here means **outside the Java process**, not fabricated by an arbitrary provider. The credential passed to `TokenAuthentication` must be a **Vault token issued or accepted by Vault**, valid for the Vault server/namespace the application accesses.

Distinguish three kinds of inputs:

| Input | Nature | Proper usage in Spring Vault |
|---|---|---|
| Pre-issued **Vault token** | Credential for calling Vault APIs | Pass to `TokenAuthentication` |
| Kubernetes ServiceAccount JWT | Workload identity proof, **not yet** a Vault token | Use Kubernetes auth to **exchange for** a Vault token |
| AppRole `RoleID` + `SecretID` | AppRole login proof, **not yet** a Vault token | Use AppRole auth to **exchange for** a Vault token |

Passing a JWT directly to `new TokenAuthentication(jwt)` does not make Vault validate the JWT via Kubernetes/JWT auth. `TokenAuthentication` does not know how to exchange input credentials; it treats the string it receives as **already being a Vault token**.

### Two Flows to Distinguish

```mermaid
flowchart TB
    subgraph A["Application logs in to Vault itself"]
        W[Workload JWT / AppRole / Certificate] --> CA[Auth-method ClientAuthentication]
        CA --> LG[Vault auth login endpoint]
        LG --> TK[Vault token]
    end
    subgraph B["Externally issued token"]
        P[Vault Agent / provisioning / test setup] --> EX[Issued Vault token]
        EX --> TA[TokenAuthentication]
    end
    TK --> S[SessionManager]
    TA --> S
    S --> T[VaultTemplate]
    T --> V[Vault KV / Transit / PKI]
```

Both flows require a **valid token and appropriate policies** when API calls are made. The difference is that `TokenAuthentication` does not perform the login step against an auth endpoint inside the application process.

## 2. The Contract of `TokenAuthentication`

Spring Vault provides `org.springframework.vault.authentication.TokenAuthentication`, which implements the `ClientAuthentication` interface. The interface contract is summarized below:

```java
// Excerpted contract for illustration; do not redeclare the interface.
public interface ClientAuthentication {
    VaultToken login() throws VaultException;
}
```

When using `TokenAuthentication`, the `login()` method **returns the token passed to its constructor**. It does not send an HTTP request to `auth/token/create`, does not call `auth/kubernetes/login`, and does not prove that the token has been verified by the Vault server.

```java
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.support.VaultToken;

public final class ExistingTokenExample {
    public static VaultToken suppliedToken() {
        // Use a dummy token to illustrate the API; never hardcode real tokens.
        ClientAuthentication authentication =
                new TokenAuthentication("example-token-not-valid");

        // Only returns the in-memory token; not yet verified against Vault.
        return authentication.login();
    }
}
```

Key points to remember:

1. **Input:** `TokenAuthentication` accepts a pre-prepared token. You can use a constructor taking a string or a `VaultToken` depending on your library version's API.
2. **Output:** `login()` returns a `VaultToken` containing the credential value used for subsequent requests.
3. **Local operation:** `login()` itself does not require Vault to be reachable.
4. **No implicit permission check:** an invalid, expired, revoked, or under-privileged token will be rejected by Vault on the first authenticated API call.
5. **No input source refresh:** a `TokenAuthentication` instance holds the token passed into it; changing an environment variable or editing a source file **does not automatically change the token inside an existing instance**.

Consequently, the method name `login()` can be misleading: for login-based auth methods, it executes the login protocol; for `TokenAuthentication`, it simply hands back the pre-supplied token.

## 3. Choosing a Trusted Token Source

External token provisioning must have a clear **chain of trust**, because the application does not verify the token's origin through `TokenAuthentication`.

| Source | Practical example | Controls required |
|---|---|---|
| **Vault Agent auto-auth** | Agent logs in via Kubernetes/AppRole and writes the token to a sink file | File read permissions, token ownership, TTL, token refresh, and when the application re-reads it |
| **Workload bootstrap system** | Bootstrap/provisioning service issues a narrowly scoped token over a trusted channel | Who may request issuance, secure transport, lifetime, and revocation |
| **CI/CD pipeline** | Job receives a short-lived token to read secrets needed during build/deploy | Token scoped to the job, short expiration, excluded from logs, artifacts, and images |
| **Test harness** | Fixture or Vault test instance mints a token with minimal policies | Isolated from production Vault, cleaned up/revoked, no real credentials in tests |
| **Manual setup for local development** | Developer receives a tightly scoped token | Never use a root token; never commit to `application.yml`, shell history, or repo |

Do not confuse "there is a token in an environment variable" with "the initial identity bootstrap problem is solved". You must be able to trace **who created the token, based on which identity, what policies/TTL it carries, and who is responsible when it becomes unusable**.

### Example: Vault Agent and Java Application

```mermaid
sequenceDiagram
    participant P as Workload platform
    participant A as Vault Agent
    participant V as HashiCorp Vault
    participant F as Token sink file
    participant J as Java / Spring Vault
    P->>A: Provide workload credential
    A->>V: Auto-auth using configured auth method
    V-->>A: Vault token + lifecycle
    A->>F: Write token to protected location
    J->>F: Read token during client setup
    J->>V: Call KV/Transit/PKI with token
    V-->>J: Policy-governed response
    Note over A,F: Agent may renew or replace the token later
    Note over J,F: Java needs a strategy to pick up file changes
```

If Agent renews **the same token**, an application holding that token string can keep using it as Vault accepts it. If Agent **re-authenticates and issues a different token**, an application still holding the old token will not automatically switch to the new one. This is a common architectural pitfall when combining a sink file with `TokenAuthentication`.

## 4. Using `TokenAuthentication` in Plain Spring Vault

Suppose the platform provides a file containing a Vault token at `/run/secrets/vault/client-token`. The file is mounted into the container with read permission only for the Java runtime account. Example creating a `VaultTemplate` from a pre-supplied token:

```java
import java.io.IOException;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultTemplate;

public final class ExternalTokenVaultFactory {
    private ExternalTokenVaultFactory() {}

    public static VaultTemplate create(String vaultUrl, Path tokenFile)
            throws IOException {

        URI uri = URI.create(vaultUrl);
        if (!"https".equalsIgnoreCase(uri.getScheme())) {
            throw new IllegalArgumentException("Vault endpoint must use HTTPS");
        }

        String value = Files.readString(tokenFile, StandardCharsets.UTF_8).strip();
        if (value.isBlank()) {
            throw new IllegalStateException("Vault token file is empty");
        }

        // Already a Vault token; this method does not perform an auth login.
        ClientAuthentication authentication = new TokenAuthentication(value);
        VaultEndpoint endpoint = VaultEndpoint.from(uri);

        return new VaultTemplate(endpoint, authentication);
    }
}
```

**Example assumptions:** the file is provided by a trusted source and the JVM's TLS configuration trusts the CA that signed Vault's certificate. If using an internal CA, configure the truststore/HTTP client accordingly; never disable TLS verification. The code above reads the file **once** at initialization time. It demonstrates how to consume a pre-issued token, **not** an automatic file-reload solution when the token is replaced.

Creating a client to read a KV v2 secret:

```java
import java.nio.file.Path;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

public final class VerifyVaultAccess {
    public static void main(String[] args) throws Exception {
        VaultTemplate vault = ExternalTokenVaultFactory.create(
                "https://vault.example.internal:8200",
                Path.of("/run/secrets/vault/client-token"));

        // KV v2 mount named "kv"; the API path includes "/data/".
        VaultResponse response = vault.read("kv/data/orders-api/database");

        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Expected secret is missing");
        }

        // Confirm data is present only; never print secret contents.
        System.out.println("Vault KV read completed");
    }
}
```

The path `kv/data/orders-api/database` here is the **KV v2 API path**, not a generic pattern for every secrets engine. For Transit and PKI, the application uses Spring Vault's respective APIs while sharing the same session token. A token granted KV read access **does not automatically** have permission to encrypt data or issue certificates.

> Operational warning: if the file is mounted by an Agent or orchestrator, verify file permissions, synchronization for when the file becomes ready, and the strategy when the token changes. Do not rely on arbitrary `Thread.sleep(...)` calls to "wait for the token" or log file contents on startup failure.

## 5. Configuring via Spring Cloud Vault

If a Spring Boot application uses **Spring Cloud Vault** (an integration layer built on top of Spring Vault), the `TOKEN` authentication mode can read the token from configuration:

```yaml
spring:
  cloud:
    vault:
      uri: ${VAULT_URI}
      authentication: TOKEN
      token: ${VAULT_TOKEN}
```

This example only shows **configuration properties** and contains no real token. At runtime, `VAULT_URI` and `VAULT_TOKEN` must be supplied securely; the `spring.cloud.vault.token` value may be retained inside the application's configuration objects. Putting tokens in environment variables still carries exposure risks via process inspection, dumps, or diagnostic tools with sufficient privileges.

Things to verify:

- The Spring Cloud Vault dependency is present and compatible with your Spring Boot version; **`spring-vault-core` alone does not automatically interpret `spring.cloud.vault.*` properties**.
- If the token must change at runtime, the configuration mechanism must actively refresh or replace the client; **merely updating a container environment variable does not change the value already read by the Java process**.
- Do not expose actuator endpoints, debug config dumps, or startup logs that reveal `spring.cloud.vault.token`.
- If the token is supposed to come from workload-identity login, use the corresponding auth method instead of trying to stuff a JWT or SecretID into `token`.

### When to Choose Plain Configuration vs. Spring Cloud Vault?

| Need | Suitable choice |
|---|---|
Token-oriented Java app wanting explicit control over Vault API calls | `VaultTemplate` with `TokenAuthentication` and HTTP/TLS configuration
Spring Boot app wanting Spring Cloud convention-based configuration | Spring Cloud Vault with `authentication: TOKEN`
App needing to log in itself via workload JWT/Kubernetes | Kubernetes/JWT auth method; do **not** use `TOKEN` with a JWT
Vault Agent already owns renewal and may issue new tokens | Design an explicit token-update path or use a supported Agent/proxy integration pattern

## 6. `VaultToken`, `LoginToken`, and Metadata with Pre-Supplied Tokens

`TokenAuthentication.login()` typically returns a `VaultToken` representing the **token value**. Unlike a `LoginToken` received from a login response, a plain `VaultToken` does not carry TTL or renewability getters.

```java
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.support.VaultToken;

public class SuppliedTokenMetadata {
    public static void main(String[] args) {
        ClientAuthentication authentication =
                new TokenAuthentication("example-token-not-valid");

        VaultToken token = authentication.login();

        // token.getToken() exists, but it is sensitive data.
        // The following calls do NOT exist on VaultToken:
        // token.getLeaseDuration();
        // token.isRenewable();

        System.out.println("Token was supplied locally");
    }
}
```

**Missing metadata does not mean the token never expires.** The real token may have a TTL of a few minutes, be renewable, be revoked, or hit max TTL. To determine its real state, perform the corresponding lookup/renew API call on Vault with appropriate permissions, or obtain metadata from the issuer that supplied the token.

| What is known when holding only a `VaultToken` | What is **not** known for sure |
|---|---|
You have the token string to send to Vault | Whether the token is still valid on the server
You know which token Java currently holds | Remaining TTL and expiration timestamp
You can put the token into a Spring Vault session | Whether it is a service/batch token or renewable
You can start calling Vault APIs | Which policies/capabilities it holds on KV, Transit, or PKI

Even if the token supplier provides an initial TTL, do not construct a `LoginToken` with guessed values and treat it as Vault's live state: a token can be revoked before TTL expiration or renewed externally.

## 7. Who Manages the Token Lifecycle?

Separate **who supplies the token** from **who manages the token**. Both roles can belong to the same component, but ownership must be explicitly assigned.

| Model | Token supplier/issuer | Manager of TTL, renewal, and replacement | Java responsibility |
|---|---|---|---|
Vault Agent auto-auth and token sink | Vault after Agent login | Agent per configuration | Read token safely, handle replacement, avoid interfering with Agent's lifecycle
Provisioning issues token and hands over management | Vault/provisioning | Must have an explicit agreement | May use lifecycle manager if authorized to handle lookup/renew/revoke
CI job with short-lived token | Vault/job allocator | CI/orchestrator for job duration | Use only within job scope; never retain longer than needed
Local development | Vault/operator issuing minimal token | Developer/dev workflow | Never commit to Git; detect expiration and request a new one

### `SimpleSessionManager`: Using a Supplied Token

If another system already manages the token and runtime is short or restarts when the token changes, `SimpleSessionManager` provides a simple session model:

```java
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.SessionManager;
import org.springframework.vault.authentication.SimpleSessionManager;
import org.springframework.vault.authentication.TokenAuthentication;

public class SuppliedSession {
    public static SessionManager create(String tokenFromTrustedSource) {
        ClientAuthentication authentication =
                new TokenAuthentication(tokenFromTrustedSource);

        return new SimpleSessionManager(authentication);
    }
}
```

`SimpleSessionManager` holds the session token and **does not schedule TTL-based renewal or re-login**. Thus, if an application runs for days with a token valid for only a few minutes, simply "having a `SessionManager`" is not enough to prevent expiration failures.

### `LifecycleAwareSessionManager`: Watch Out for Ownership

`LifecycleAwareSessionManager` includes mechanisms to track TTL and renew/re-login when appropriate. For a `VaultToken` lacking metadata, the manager can query `auth/token/lookup-self` to obtain lifecycle info, depending on version and configuration. Lookup or renewal requires the token to have permission and the server to allow it.

However, note **two distinct pitfalls**:

1. If the token is supplied by an Agent, letting both the Agent and Java independently decide to renew/revoke/replace the token can cause conflicts. Designate a single lifecycle owner; if the Agent manages it, Java typically only consumes the token per the Agent's contract.
2. When the manager needs to call `ClientAuthentication.login()` again, **`TokenAuthentication` still returns the original token**. If that token has been revoked, that kind of "re-login" **does not produce a new token**. Merely switching to a lifecycle-aware manager does not automatically re-read a changed sink file or environment variable.

### What Must Happen When the Token File Is Updated?

Suppose at startup the file contains token **A**, and 30 minutes later the Agent writes token **B**:

```text
t0  Java reads file: A -> new TokenAuthentication(A)
t1  Agent renews A; Java using A may still work
t2  Agent re-authenticates, writes B to file
t3  Java still holds A, even though the file now contains B
t4  A is revoked/expired -> Java receives 403 from Vault
```

The solution must be an **intentional mechanism to replace the client/session token**, for example:

- Restart the workload when a new token is issued (if compatible with availability requirements).
- Use an integration that supports dynamic token reading / synchronized session replacement after the token sink updates, handling concurrency with in-flight requests.
- Delegate auth/token responsibilities entirely to Vault Agent or a proxy under a supported architecture so the application never holds long-lived tokens.

Reading the file on every single request is not a complete solution: you can read a half-written file, degrade performance, struggle with consistency, and fail to synchronize cached tokens. If hot reload is needed, design **atomic** updates and test concurrent request flows.

## 8. TTL, Renewal, Revocation, and Policies for Externally Issued Tokens

Regardless of who originally obtained a Vault token, it remains governed by Vault rules:

- **Current TTL:** how long the token remains valid according to Vault at observation time. After renewal, the new TTL may differ from the initial TTL.
- **Max TTL / explicit max TTL:** can cap total renewal lifetime. `renewable=true` does not guarantee endless renewal.
- **Revoke:** a token can be invalidated early; related leases may also be affected.
- **Service/batch tokens:** batch tokens do not support service-token renewal and have other restrictions regarding accessors and revocation.
- **Policy:** determines API paths and capabilities; a valid token lacking `read` on KV still receives an authorization error.
- **Num uses (if configured):** a token may be restricted to a fixed number of uses; even before TTL expires, it stops working once the limit is reached.

Minimal policy example allowing `orders-api` to read exactly one KV v2 key:

```hcl
path "kv/data/orders-api/database" {
  capabilities = ["read"]
}
```

The policy above **does not** automatically grant rights to write other keys, use Transit, or issue PKI certificates. If the session manager needs `lookup-self` or `renew-self`, confirm that the token and Vault configuration permit those APIs; do not open up all of `auth/token/*` just to silence errors.

### A Quick Decision Table

| Symptom | What to check first | What NOT to do |
|---|---|---|
Token read from file, yet Vault returns `403` | Is the token valid, does the policy match the path, is it revoked/expired | Do not switch to a root token
Works for 20 minutes, then `403` | TTL, max TTL, renewal owner, whether Java still holds the old token | Do not retry login infinitely with the same revoked token
Vault returns connection/TLS errors | Endpoint, CA, truststore, network, availability | Do not disable TLS verification
KV reads succeed, but Transit is denied | Policy for the corresponding Transit endpoint | Do not grant `sudo` or wildcards across all of Vault
File contains token B, yet Java still holds token A | How the instance initializes/caches tokens and the refresh design | Do not assume `TokenAuthentication` re-reads the file automatically
Token is a batch token and cannot renew | Token type, TTL, and ability to request a new token externally | Do not "force" `renewable=true` in a Java object

## 9. Protecting Tokens Across Provisioning and Usage

An externally issued token is a **bearer credential**: anyone who obtains a valid token string can perform whatever operations its policies and constraints allow. Protecting both the issuing side and the receiving side is therefore central to the design.

### In Pipelines, Containers, and Runtime

1. **Never commit** tokens to Git, version-controlled YAML, Java source, Dockerfiles, Docker layers, or runbook docs.
2. **Avoid command-line arguments** containing tokens; process lists and monitoring tools can record them.
3. **Prefer secure delivery channels:** volumes/files with tight permissions, platform secret injection, or authenticated internal APIs; evaluate risks carefully when using environment variables.
4. **Restrict token scope:** narrow roles/policies, reasonable TTLs, avoid root tokens for services.
5. **Verify the Vault endpoint with TLS:** truststore/CA and hostname verification must be properly configured; avoid sending tokens to untrusted endpoints.
6. **Never record tokens in logs/traces/metrics:** including `VaultToken.getToken()`, raw `X-Vault-Token` HTTP headers, config dumps, and errors containing full requests.
7. **Design for revocation:** have a way to revoke compromised tokens and issue replacements without entering dangerous fallback loops.
8. **Separate environments:** dev, staging, and production tokens must remain strictly isolated; never reuse tokens across different applications.

Some Vault tokens can be further constrained by CIDR, use counts, or token type. These constraints reduce blast radius upon compromise, but they do not replace least-privilege policies and secure transport channels.

## 10. Common Integration Mistakes

### Mistake 1: "`login()` succeeded, so the token is definitely valid"

False. With `TokenAuthentication`, `login()` is a local operation. Succeeding only means code has a token value. To verify Vault accepts it, make an authenticated API call, such as an authorized read or `lookup-self` when permitted by policy. Errors returned at that point reveal token or permission problems.

### Mistake 2: "Agent wrote a new token, so the application automatically uses it"

False. `TokenAuthentication` initialized with string token A keeps holding A even after the file is overwritten with B. You need an explicit hot-reload, restart, or session-swap contract, along with clear ownership of renewal and revocation.

### Mistake 3: "With a pre-existing token, auth or policy configuration isn't needed"

The application may skip **logging in again**, yet Vault still checks the token, namespace, policies, and secrets engine. If Vault issued the token to a role lacking permission to read `kv/data/orders-api/database`, `VaultTemplate.read(...)` will be rejected.

### Mistake 4: "Holding a short-lived token with `SimpleSessionManager` is enough for a long-running service"

False when there is no external mechanism keeping the token valid or replacing the session. `SimpleSessionManager` does not renew on its own. Switching managers also will not pick up token B if `TokenAuthentication` always returns A.

### Mistake 5: "A token from another environment can be used against any Vault"

Tokens belong to a specific Vault server/namespace and auth setup. The same string on the wrong cluster or namespace proves no access rights. Never copy production tokens into tests just to avoid configuring test auth.

## 11. Contract and Integration Testing

### Unit Test: Confirming `login()` Uses the Supplied Token

The following JUnit 5 example **does not require a running Vault instance**:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.support.VaultToken;

class TokenAuthenticationTest {

    @Test
    void loginReturnsSuppliedTokenWithoutNetworkRequest() {
        String supplied = "test-only-token";
        ClientAuthentication authentication =
                new TokenAuthentication(supplied);

        VaultToken actual = authentication.login();

        assertEquals(VaultToken.of(supplied), actual);
    }
}
```

This test **only verifies the Java contract**; it does not confirm that the token was issued by Vault, is still valid, or has the right policies. Do not confuse this with auth/authorization integration testing.

### Integration Scenarios to Verify

| Test case | Setup | Expected outcome |
|---|---|---|
Valid token and correct policy | Vault test instance issues a token restricted to reading one KV v2 path | Read succeeds on the exact path
Valid token but policy lacks permission | Use a token allowed only on key A to read key B | Vault rejects the request for B
Fake or revoked token | Construct client with an invalid token | Local `login()` may return the token; Vault API returns an auth error
Valid TTL but exhausted uses | Issue a token with a low `num_uses` in the test environment | Requests beyond the limit are rejected
Token rotated from A to B | Initialize client with A, overwrite file contents with B | Old client still holds A until a refresh/restart mechanism runs
Temporary Vault/network outage | Interrupt connectivity in the test environment | Error is classified, bounded retries apply; token is not logged
Invalid TLS trust | Use an untrusted test CA | Handshake fails; system does not silently downgrade to HTTP

You can run Vault in an isolated test environment with dedicated tokens per test case. Record request paths, operation outcomes, and error categories, and **never** store real tokens or secret-containing responses in test reports.

## 12. Practice Lab: Vault Agent Supplying Tokens to `orders-api`

**Context.** `orders-api` is a Spring Boot application running on Kubernetes. The platform team configured Vault Agent auto-auth using the Pod's ServiceAccount. Agent writes the token to `/run/secrets/vault/client-token`. The service only needs to read KV v2 `kv/data/orders-api/database` and runs continuously for days.

**Requirements:**

1. Explain why an application receiving a file containing a **Vault token** can use `TokenAuthentication`, whereas an application receiving only a ServiceAccount JWT cannot.
2. Write the `VaultTemplate` or Spring Cloud Vault configuration using the supplied token, and describe proper TLS configuration.
3. State exactly which component is responsible for renewal/re-authentication, who may revoke the token, and who updates the client when the file changes tokens.
4. Describe the consequence when Java holds token A while Agent has already written token B, and A then expires.
5. Specify the minimal policy to read only the single KV v2 path.
6. Propose a test that distinguishes an expired-token error from an insufficient-policy error.

**Reference solution:**

- The token file written by Agent contains a Vault-issued credential, so Java can load it into `TokenAuthentication`. A ServiceAccount JWT is proof for **logging in**; Kubernetes auth must be used if Java handles login directly.
- Build `VaultTemplate` with an HTTPS `VaultEndpoint` and `TokenAuthentication`, or use Spring Cloud Vault `authentication: TOKEN` injecting the value from a secure source. CA and hostname verification must function properly.
- Per the scenario, Agent owns auth/renewal. The application needs a synchronization strategy when the token sink changes: a suitable integration setup or controlled restart/session swap; avoid two conflicting token-management mechanisms.
- Java initialized once with A will continue sending A. Once A expires or is revoked, Vault rejects requests even though the file already holds B; the client/session token must be replaced.
- Grant `read` only on `kv/data/orders-api/database`; do not open wildcards across the entire KV mount or auth/system APIs.
- With a revoked token, requests to **previously allowed** paths also fail. With a valid token lacking policy, requests to unauthorized paths fail while permitted paths continue to succeed.

### Operations Handoff Checklist

- [ ] Identify the exact Vault server, namespace (if any), auth role, and environment.
- [ ] Document the token issuing source and the lifecycle owner.
- [ ] Ensure tokens never appear in images, Git, logs, traces, reports, or process arguments.
- [ ] Enforce file permissions and readiness timing policies for the token sink file.
- [ ] Implement a mechanism to replace the token in Java when credentials change.
- [ ] Scope policies to actual API paths and assign appropriate TTLs.
- [ ] Monitor auth/authorization error counts and Vault call latency without using raw tokens as labels.
- [ ] Test token expiration, token replacement, and temporary Vault unavailability.

## 13. Self-Check Questions

1. In `TokenAuthentication`, what does "externally issued" mean regarding who minted the token? Why can't you pass a Kubernetes JWT directly to the constructor?
2. Does `TokenAuthentication.login()` necessarily send a request to Vault? When is a bogus token actually detected?
3. Why doesn't the `VaultToken` returned by `TokenAuthentication` tell you TTL and `renewable` by itself?
4. If a Vault Agent renews the same token, how does the outcome differ from Agent re-logging in and replacing the token?
5. Does `SimpleSessionManager` renew tokens automatically? Can `LifecycleAwareSessionManager` automatically pick up token B from a `TokenAuthentication(A)` instance?
6. Is a token with `read` on `kv/data/orders-api/database` sufficient to call Transit encrypt or PKI issue?
7. Why shouldn't an application use a root token to "quickly test" a `403` error?
8. To test properly, how do you separate local `login()` results from `VaultTemplate.read()` results?
9. If a token is placed in `spring.cloud.vault.token`, which leak paths need auditing?
10. Who should be responsible for revoking tokens after a workload terminates abruptly?

**Key takeaway:** `TokenAuthentication` is **the bridge that brings an existing Vault token into Spring Vault**, not a mechanism for converting JWTs or SecretIDs into tokens, nor does it verify, renew, or watch the token source on its own. For reliable operation, properly connect **token source -> token replacement mechanism -> session management -> Vault policies -> `VaultTemplate` requests**.

## References

- [Spring Vault — Authentication](https://docs.spring.io/spring-vault/reference/vault/authentication.html): `TokenAuthentication`, authentication methods, and token lifecycle management.
- [Spring Vault API — `TokenAuthentication`](https://docs.spring.io/spring-vault/docs/current/api/org/springframework/vault/authentication/TokenAuthentication.html): constructors and `ClientAuthentication` contract.
- [Spring Vault API — `VaultTemplate`](https://docs.spring.io/spring-vault/docs/current/api/org/springframework/vault/core/VaultTemplate.html): Vault operation methods and constructors.
- [HashiCorp Vault — Tokens](https://developer.hashicorp.com/vault/docs/concepts/tokens): token TTL, service/batch, revocation, and token accessors.
- [HashiCorp Vault — Vault Agent Auto-Auth](https://developer.hashicorp.com/vault/docs/agent-and-proxy/autoauth): Agent credential provisioning, token sinks, and auto-auth lifecycle.
- [HashiCorp Vault — KV Secrets Engine v2 API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2): `/data/` paths and policies for KV v2 APIs.
