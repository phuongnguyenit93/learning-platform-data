# Distinguishing the Cubbyhole Secrets Engine from CubbyholeAuthentication

In HashiCorp Vault, the word **Cubbyhole** appears in two related places that are not synonymous: the **Cubbyhole secrets engine** is a private data storage area per Vault token; whereas **`CubbyholeAuthentication`** is a **Spring Vault** `ClientAuthentication` implementation that uses an initial token to retrieve the login token the Java application will use. Response wrapping often connects these two concepts.

Distinguishing them accurately is essential when designing a workflow to **deliver initial login credentials to a workload** (secure introduction), controlling token lifetimes, authenticating applications via `VaultTemplate`, and preventing token exposure during deployment. This lesson belongs to the **Cubbyhole and wrapping** chapter of the `SPRING_VAULT` module, focusing on reading flow diagrams, practicing with the Vault CLI, configuring Spring Vault, and identifying operational errors.

## 1. Three Concepts Often Lumped Together as "Cubbyhole"

| Concept | Nature | Provided by | Primary purpose |
|---|---|---|---|
| **Cubbyhole secrets engine** | Secrets engine storing data under the namespace of **the calling token itself** | HashiCorp Vault server | Store/read temporary data tied to a token's lifecycle |
| **Response wrapping** | Mechanism where Vault wraps an **API response** inside the cubbyhole of a single-use wrapping token | HashiCorp Vault server/API | Deliver secrets across an intermediary, with a TTL and early-unwrap detection |
| **`CubbyholeAuthentication`** | `ClientAuthentication` implementation that retrieves a **login token** from a wrapping token or a cubbyhole path | Spring Vault library in Java | Provide a `VaultToken` for subsequent Vault requests |

**There is no separate Vault authentication mount named `cubbyhole`.** Cubbyhole is a **secrets engine**, while Spring Vault's `CubbyholeAuthentication` uses existing Vault primitives (primarily tokens and wrapping) to perform the initial credential retrieval step.

Quick comparison by question:

- **"Where does the secret live?"** → `cubbyhole/…` refers to the Vault-managed storage area, scoped per token.
- **"How do we issue a token without letting an intermediary see the real token?"** → use response wrapping, handing the short-lived wrapping token to the recipient.
- **"Which Java object turns a wrapping token into `VaultTemplate`'s working token?"** → `CubbyholeAuthentication`, together with the session manager configured for Spring Vault.

## 2. How Does the Cubbyhole Secrets Engine Work?

### 2.1. Private Space per Vault Token

Vault mounts Cubbyhole at `cubbyhole/` by default. This engine is enabled out of the box and cannot (and need not) be mounted a second time, moved, or disabled in the usual way.

Consider two different tokens:

```text
Token A:
  cubbyhole/demo = { "message": "readable only by token A" }

Token B:
  cubbyhole/demo = (no data yet)
```

Even though both call the API path `cubbyhole/demo`, Token B **does not see** the data written by Token A. Vault routes Cubbyhole data based on the **current token identity**, so isolation is enforced directly at the secrets engine regardless of whether two callers know the same path name.

```mermaid
flowchart TB
    A["Client A<br/>Vault token A"] --> PA["cubbyhole/demo"]
    B["Client B<br/>Vault token B"] --> PB["cubbyhole/demo"]
    PA --> SA[("Token A's private store<br/>message=A")]
    PB --> SB[("Token B's private store<br/>no value from A")]
```

Cubbyhole is suited for short-lived token-scoped data, not a shared secret store across multiple services like a regular KV mount. Key properties to keep in mind:

1. **Token scoping:** one token cannot read another token's cubbyhole, even on the same secret path.
2. **Data lifecycle:** when a token becomes invalid due to expiration or revocation, its cubbyhole is destroyed. Values inside have no individual lease/TTL to renew like dynamic secrets.
3. **Overwriting:** writing again to the same path replaces the previous value; there is no KV v2-style version history.
4. **Access permissions:** a token still needs appropriate Vault ACL capabilities on the Cubbyhole path to read or write; token scoping does not implicitly grant permissions.
5. **No automatic sharing:** creating a second token, even with the same policy or login entity, does not make the two tokens share a cubbyhole.

This leads to a common mistake: an operator writes `cubbyhole/token` using an operator token, then hands a different token to the application expecting it to read that value. **The content was written into the operator token's cubbyhole**, so the application token does not have that data.

### 2.2. Minimal Two-Token Practice

Run this example only on a test Vault using two separate tokens with policies allowing cubbyhole operations. In the CLI, open two separate terminals and authenticate with **two different tokens**.

**Terminal A:**

```bash
# Authenticated as Token A, with read/create/update permissions on cubbyhole/demo.
vault write cubbyhole/demo message=from-A
vault read cubbyhole/demo
```

**Terminal B:**

```bash
# Authenticated as Token B, different from Token A.
vault read cubbyhole/demo
```

Expected outcome: A reads `from-A`; B does not see A's content. B may receive `404` because the path is empty in B's cubbyhole, or `403` if B's ACL denies reading; distinguish these two errors. If B writes to the same path name, B only modifies data inside B's cubbyhole.

To test permissions, you can use a policy restricted to the test path:

```hcl
path "cubbyhole/demo" {
  capabilities = ["create", "read", "update", "delete"]
}
```

Do not infer from this test result that the token can access shared data under `secret/` or `transit/`. Each secrets engine has its own paths and ACLs.

## 3. How Does Response Wrapping Use Cubbyhole?

In a normal flow, a client calls a Vault API and receives a response containing sensitive data. With **response wrapping**, the client asks Vault to create a short-TTL **wrapping token**; Vault stores the real response in the cubbyhole corresponding to that wrapping token and **returns only the wrapping token** to the caller.

```mermaid
sequenceDiagram
    participant O as Operator / Provisioner
    participant V as Vault
    participant D as Delivery channel
    participant J as Java workload
    O->>V: Create login token, request wrap-ttl=5m
    V->>V: Store response containing login token in wrapping token's cubbyhole
    V-->>O: wrapping token W + TTL + creation_path
    O->>D: Deliver W, without login token T
    D-->>J: Receives W
    J->>V: POST /sys/wrapping/unwrap using W
    V-->>J: Return original response containing T, revoke W
    J->>V: Use T to access KV/Transit/PKI per policy
```

There are three **distinct** tokens or token roles:

| Symbol | Meaning | What is it allowed to do? |
|---|---|---|
| `P` — provisioner token | Operator token calling the token-creation API | Used only in the provisioning tool; never handed to the workload |
| `W` — wrapping token | Temporary, single-use token with a wrapping TTL | Used solely to unwrap and retrieve the wrapped response |
| `T` — login token | Real token inside the original response | Used for application Vault requests after being unwrapped |

`W` is not an alias for `T`. Typically, **W's TTL is short** to limit the handoff window, while **T's TTL and policy** are decided separately when T is created. For example, W expires in 5 minutes and T expires in 1 hour; T's lifetime counts from when T was created, not reset from when it is unwrapped.

### 3.1. Example: Issuing a Token via Response Wrapping

First, the operator has created a least-privilege policy named `profile-reader`. In a lab environment, an operator permitted to create tokens runs:

```bash
# Modern Vault CLI syntax:
vault token create \
  -policy=profile-reader \
  -ttl=1h \
  -wrap-ttl=5m
```

The response contains the **wrapping token**, `wrapping_token_ttl`, creation timestamp, and details such as `wrapped_accessor`. **The application token T is not printed directly** in the wrapped response.

Deliver wrapping token W to the workload over a recipient-restricted channel, such as an orchestrator/secret-delivery injection mechanism; never put W in Git, committed `application.yml`, logs, URL query parameters, or unprotected message queues.

The recipient (or `CubbyholeAuthentication` in Java) uses W to unwrap:

```bash
# Run once only in the lab, on the recipient side:
vault unwrap "<wrapping-token-W>"
```

The output of `vault unwrap` **contains the real token**, so running it manually can expose T on screen, in terminal logs, or in capture history. In real environments, the application should receive and process the result securely in memory.

At the API level, the standard unwrap request is:

```http
POST /v1/sys/wrapping/unwrap
X-Vault-Token: <wrapping-token-W>
```

**Do not send the same W both as the header token and in the `token` field of the body.** Those are two different ways of specifying a token; passing both for the same W can consume the token without returning the response.

### 3.2. Why Does Wrapping Help Detect Tampered Delivery?

**A wrapping token can only be unwrapped once.** If an intermediary or attacker unwraps it first, the legitimate recipient will fail to unwrap it again. This is a critical signal to investigate, never to silently treat as normal token expiration.

The recipient can call `sys/wrapping/lookup` **before** unwrapping to inspect non-secret metadata such as `creation_path` and remaining TTL. When expecting a response from `auth/token/create`, compare the exact creation path against the contract; never accept an arbitrary wrapping token just because it has not expired.

Sample secure flow:

1. Receive W over an authenticated delivery channel and verify the sender.
2. Lookup W and verify `creation_path`, creation time, TTL, and issuing source against policy.
3. If valid, unwrap **once** and use T under a concise policy.
4. If lookup/unwrap fails or `creation_path` looks unexpected, halt initialization and report a delivery incident; never fall back to a default/admin token.
5. Discard copies of W after completion; never keep W as a runtime credential.

Response wrapping **does not by itself prove** that whoever sent W has the right identity if the delivery channel was spoofed. Metadata lookup is an extra verification layer, not a substitute for authenticating the delivery system.

## 4. What Does Spring Vault's CubbyholeAuthentication Actually Do?

`CubbyholeAuthentication` resides in the package:

```java
org.springframework.vault.authentication.CubbyholeAuthentication
```

It implements `ClientAuthentication` (and `AuthenticationStepsFactory` in current Spring Vault versions). Its primary method is `login()`, returning a `VaultToken` used for subsequent Vault requests. It **does not provide a CRUD API for the Cubbyhole secrets engine** and **does not create a new auth mount on Vault**.

This class supports **two ways to obtain a login token**:

| Mode | What is `initialToken`? | Where does `CubbyholeAuthentication` read data? | Characteristics |
|---|---|---|---|
| **Wrapped response** | W, a wrapping token issued by Vault | Unwraps the response at `sys/wrapping/unwrap` | Single-use by default, short TTL, suited for bootstrapping |
| **Stored token** | Token A with permission to read A's own cubbyhole | Configured path, e.g. `cubbyhole/token` | Reads the `token` field from data stored in A's Cubbyhole |

In **wrapped response** mode, you do not write `cubbyhole/response` yourself: Vault response wrapping places the response in W's cubbyhole automatically. In **stored token** mode, an explicit provisioning step must write T into `cubbyhole/token` **using the exact initial token A** before the app reads it.

### 4.1. Wrapped Mode: Typical Integration

The application's input is just W. Spring Vault reads W from secure bootstrap configuration and retrieves T from Vault:

```java
import java.net.URI;

import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.CubbyholeAuthentication;
import org.springframework.vault.authentication.CubbyholeAuthenticationOptions;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.config.AbstractVaultConfiguration;
import org.springframework.vault.support.VaultToken;

@Configuration
public class WrappedVaultConfiguration extends AbstractVaultConfiguration {

    @Override
    public VaultEndpoint vaultEndpoint() {
        // Example URL; production requires TLS and certificate verification.
        return VaultEndpoint.from(
            URI.create(requiredEnv("VAULT_ADDR")));
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        // Wrapping token W is injected via a dedicated bootstrap channel.
        String initialWrappingToken = requiredEnv("VAULT_WRAPPING_TOKEN");

        CubbyholeAuthenticationOptions options =
            CubbyholeAuthenticationOptions.builder()
                .initialToken(VaultToken.of(initialWrappingToken))
                .wrapped()
                .build();

        return new CubbyholeAuthentication(options, vaultClient());
    }

    private static String requiredEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing " + key);
        }
        return value;
    }
}
```

`AbstractVaultConfiguration` provides standard Spring Vault beans such as `VaultTemplate` and the session manager; `clientAuthentication()` plugs the logic for fetching T into the authentication chain. Using `vaultClient()` matches newer Spring Vault API documentation; in older Spring Vault versions, the constructor taking `RestOperations` is the corresponding variant. When adopting this in a project, match the API to your dependency version.

**Never hardcode the wrapping token in source code.** Using `System.getenv` only illustrates reading a bootstrap input; environment variables themselves carry exposure risks via process-inspection tools or container configurations, so choose an injection mechanism matching your threat model. Never print tokens to logs, exception messages, or Actuator endpoints.

After authentication, application code uses `VaultTemplate` just as with other authentication methods:

```java
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.Versioned;

@Service
class RuntimeVaultReader {

    private final VaultOperations vault;

    RuntimeVaultReader(VaultOperations vault) {
        this.vault = vault;
    }

    Versioned<Map<String, Object>> readKvV2(String relativePath) {
        // Runtime uses T according to T's policy.
        // relativePath is the key path inside the KV v2 mount, without data/.
        return vault.opsForVersionedKeyValue("secret")
                    .get(relativePath);
    }
}
```

Token T determines which endpoints the service is allowed to call; `CubbyholeAuthentication` only supplies T—it grants no extra permissions to read `secret/`, `transit/`, `pki/`, or `cubbyhole/`.

### 4.2. Stored Token Mode: Reading from an Existing Cubbyhole

Suppose the operator has created token T with the application's policy, then created initial token A and placed T inside **A's cubbyhole**. In a shell session authenticated as A:

```bash
# To illustrate the flow; <login-token-T> is the workload's token.
# This is a provisioning operation, not a step run inside the application.
vault write cubbyhole/token token="<login-token-T>"
vault read cubbyhole/token
```

If `vault write` is invoked under operator token P instead of A, the application using A will be unable to read the value; this is a very common mistake caused by thinking of Cubbyhole as a shared KV.

Spring Vault is configured as follows (replacing `clientAuthentication()` above):

```java
@Override
public ClientAuthentication clientAuthentication() {
    // Token A has permission to read the path inside A's own cubbyhole.
    String initialToken = requiredEnv("VAULT_INITIAL_TOKEN");

    CubbyholeAuthenticationOptions options =
        CubbyholeAuthenticationOptions.builder()
            .initialToken(VaultToken.of(initialToken))
            .path("cubbyhole/token")
            .build();

    return new CubbyholeAuthentication(options, vaultClient());
}
```

This mode **does not automatically create a wrapping token**, and a normal `cubbyhole/token` read **has no one-time unwrap guarantee**. Token T is stored under the `token` field and returned like an ordinary secret value. If you want single-use semantics, use response wrapping instead of assuming that property from the name Cubbyhole.

## 5. Separating the Two Flows with Diagrams

### Flow A — Regular Cubbyhole Value Read

```mermaid
sequenceDiagram
    participant J as Application
    participant V as Vault Cubbyhole
    Note over J,V: Application already holds token A
    J->>V: GET cubbyhole/demo (Token A)
    V-->>J: Data within A's scope
    Note over J,V: No login token exchange occurs
```

### Flow B — `CubbyholeAuthentication` with Wrapping

```mermaid
sequenceDiagram
    participant J as Spring Vault
    participant V as Vault
    Note over J,V: Application receives wrapping token W
    J->>V: login() -> unwrap W
    V-->>J: VaultToken T
    Note over J,V: T carries the workload's policy
    J->>V: VaultTemplate request with T
    V-->>J: Response per T's permissions
```

The difference lies in the **outcome**: flow A retrieves data from a secrets engine using an existing token; flow B is the process of obtaining **a new token for Spring Vault to make subsequent requests**.

## 6. Tokens, TTL, Refresh, and Restart Issues

This is the most common source of production failures, because the Cubbyhole lifecycle and the retrieved token's lifecycle may not align.

### 6.1. Three Timelines to Track

| Value | Managed by | Impact on expiration |
|---|---|---|
| **TTL of wrapping token W** | Vault response wrapping | Cannot unwrap the response; wrapped data is lost with W |
| **TTL of login token T** | Vault token store / auth role | Requests using T are rejected; requires renewal or a new login |
| **Cubbyhole lifetime on initial token A** | A's lifecycle | Data stored at `cubbyhole/token` in A's scope is lost when A becomes invalid |

For example, suppose W has 5 minutes and T has 1 hour. The application unwrapping W after 4 minutes does not mean T still has a full hour: T may already have lost 4 minutes of TTL. Spring Vault has a `self lookup` mechanism to inspect remaining TTL and renewability of the obtained token when needed; the token's permissions/policies and session manager configuration determine whether lookup/renewal succeeds.

Spring Vault's `LifecycleAwareSessionManager` can manage the current token and attempt renewals within TTL/renewability limits. However, **an unwrapped W cannot be used to log in again**. If the JVM restarts, the session exhausts renewal limits, or login must run again after T expires, there must be a process to **issue a new W or use another authentication method**. Keeping the old W string in the deployment environment does not yield a reusable bootstrap credential.

### 6.2. Do Not Confuse a Renewable Token with a Wrapping Token

- **Renew T:** if token T allows renewal, Vault can extend T's lifetime within configured limits. This is a runtime session operation.
- **Unwrap W:** use W once to retrieve T from the response. W cannot be renewed as a continuous login mechanism.
- **Revoke T:** invalidates T and affects all active requests using T.
- **Revoke/expire A:** removes A's cubbyhole; this does not necessarily revoke T as well if T was created independently. Parent/child token relationships, if any, are managed separately by Vault's token hierarchy.

When designing long-lived bootstrapping on Kubernetes or in the cloud, consider Kubernetes, AppRole, JWT, AWS, or other authentication methods that identify workloads directly. Response wrapping is especially useful when distributing **an initial secret/token** through an intermediary delivery channel with enforced single-use semantics.

## 7. Scenarios for Choosing the Right Tool

| Need | Recommended choice | Why |
|---|---|---|
| One token needs to store temporary data readable only by itself | Cubbyhole secrets engine | Scoped to the token and destroyed when the token expires |
| Two services need to share long-lived configuration | KV secrets engine with ACLs | Two tokens' Cubbyholes do not share data |
| Hand off a login token to a new service without exposing T to the forwarder | Vault response wrapping | Returns W with a TTL and single unwrap |
| Spring Vault needs to receive W and bootstrap the token used by `VaultTemplate` | `CubbyholeAuthentication` in `wrapped()` mode | Handles retrieving T from the wrapping response |
| Spring Vault already has A and T pre-stored under A's `cubbyhole/token` | `CubbyholeAuthentication` in `path(...)` mode | Reads T from A's cubbyhole |
| A service must re-authenticate on every restart without being issued a new W | An appropriate workload auth method | Wrapping token W is a single-use credential |
| Verify read permission for a KV key | Login token T's policy | `CubbyholeAuthentication` cannot bypass policies |

**Typical anti-pattern:** using `CubbyholeAuthentication` simply because the application wants to read/write `cubbyhole/demo`. If the application already holds a valid token and only needs Cubbyhole CRUD, use a Vault client with that token. There is no need to build a second login-token retrieval flow.

## 8. Common Errors and Troubleshooting

| Symptom | Possible cause | Investigation/remediation |
|---|---|---|
| `vault read cubbyhole/token` sees no data | Value was written with a different token | Verify the identity/token used for write and read; rewrite with A if in a lab |
| `403 permission denied` | A's policy lacks cubbyhole permission or T lacks application permissions | Inspect effective policy and API path; do not infer from class names alone |
| `404` on `cubbyhole/token` | Key was not written in A's scope or A just changed | Match the provisioning token with the initial token |
| `sys/wrapping/unwrap` fails | W expired, was already unwrapped, or wrong token | Stop bootstrapping; check lookup/audit logs and the token delivery workflow |
| App cannot re-login after restart | Still using an already-consumed W | Provision a new W on bootstrap or switch to a suitable auth method |
| Unwrap returns a response that is not a login token | Operator wrapped the wrong API, e.g., `kv get` | Verify `creation_path` and expected payload during provisioning |
| T has overly broad/root privileges unexpectedly | Provisioner created T with excessive policies | Create T from a restricted role/policy; verify effective policies |
| Freshly unwrapped T is nearly expired | T was created much earlier; delivery took too long | Shorten issuance-to-delivery time, lookup TTL, and adjust TTL per policy |
| Token leaked in logs | CLI stdout, env dump, HTTP debug/trace, or exception body | Redact, disable body logging, protect terminal/secret delivery; revoke the leaked token |

**Do not classify an unwrap failure as "wrong password" and blindly retry with the same W.** Because W is single-use, retrying after a network error is unsafe: the server may have consumed W before the client received the response. Put event verification and W re-issuance in your provisioning workflow, along with idempotency controls on the issuer side.

### Monitoring and Auditing

Monitor: login success/failure rates, HTTP `403`/`404` causes, expired wrapping tokens, bootstrap latency, token renewal failures, and abnormal unwrap counts. Audit logs must be protected and filtered for sensitive data; never write plaintext W, T, or token responses into application logs. When a valid-looking token cannot be unwrapped before its deadline, check for signs of prior consumption rather than ignoring it.

## 9. Repeatable Integration Test

Run on a test Vault using tokens with only the required permissions. Never use a root token or production tokens for lab exercises. For the Spring Vault part, build a test application using `CubbyholeAuthentication` and a dummy KV key.

1. **Cubbyhole isolation:** create two distinct tokens A and B, write `cubbyhole/demo` with A; reading with A sees the data, reading with B does not see A's data.
2. **Create W:** provision token T with a policy granting read-only access to the test KV key and request response wrapping with a 5-minute TTL; verify the CLI returns only W, not T.
3. **Pre-unwrap check:** call wrapping lookup (if permitted) and match `creation_path` to the token-creation API and an unexpired TTL.
4. **Spring bootstrap:** pass W to `.wrapped()`, start the service, and verify `VaultTemplate` reads the exact key permitted by T.
5. **Restricted permissions:** with the same token T, attempt to read another KV path without ACL permission; Vault must deny it.
6. **One-time use:** attempt to unwrap W a second time; it must fail. Do not log T while performing this step.
7. **TTL:** create a short-TTL W in the test environment, wait for it to expire, and verify bootstrapping cannot use the expired W.
8. **Stored token:** write a `token` field containing T to `cubbyhole/token` under token A, configure `.path("cubbyhole/token")`, and verify login retrieves T.
9. **Wrong token:** create A2 and configure A2 while data resides in A's cubbyhole; login must fail because A2 cannot read A's data.
10. **Restart:** after W is consumed, restart the service with only the old W; confirm it cannot unwrap again. Verify the workflow for issuing a new W or switching auth methods for restarts.

A PASS result must verify **two layers**: (1) Cubbyhole isolates per token and wrapping works once; (2) login token T is authorized only for what its policy permits, even after `VaultTemplate` initializes successfully.

## 10. Self-Check Questions

1. Why can two tokens calling `cubbyhole/token` receive different results even though there is no tenant ID in the URL?
2. Does the Cubbyhole secrets engine itself provide a new login/auth method on the Vault server?
3. When an operator creates token T with `-wrap-ttl=5m`, what is returned to the operator—T or W?
4. How does `CubbyholeAuthenticationOptions.builder().wrapped()` differ from `.path("cubbyhole/token")`?
5. If a wrapping token is unwrapped before reaching the legitimate application, what signal helps detect that delivery may have been tampered with?
6. When `LifecycleAwareSessionManager` successfully renews T, does that make an already-used W valid again?
7. Why might an application bootstrap successfully yet still receive `403` when calling Transit or KV?
8. When should you choose a Kubernetes/AppRole auth method instead of relying perpetually on an initial wrapping token?

**Key takeaway:** the **Cubbyhole secrets engine** solves *private per-token storage*; **response wrapping** solves *time-limited, single-open delivery of a secret response*; and **Spring Vault `CubbyholeAuthentication`** solves *retrieving a login token from one of those mechanisms so the application can access Vault under a policy*. Understanding the scope and lifecycle of each piece prevents accidentally sharing tokens, reusing wrapping tokens, or granting overly broad privileges.

## Official Resources for Further Learning

- [HashiCorp Vault — Cubbyhole secrets engine](https://developer.hashicorp.com/vault/docs/secrets/cubbyhole)
- [HashiCorp Vault — Response wrapping](https://developer.hashicorp.com/vault/docs/concepts/response-wrapping)
- [HashiCorp Vault — Unwrap CLI command](https://developer.hashicorp.com/vault/docs/commands/unwrap)
- [HashiCorp Vault — Wrapping unwrap HTTP API](https://developer.hashicorp.com/vault/api-docs/system/wrapping-unwrap)
- [Spring Vault — Authentication methods (Cubbyhole authentication)](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
- [Spring Vault — CubbyholeAuthentication API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/CubbyholeAuthentication.html)
- [Spring Vault — CubbyholeAuthenticationOptions API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/CubbyholeAuthenticationOptions.html)
- [Spring Vault — AbstractVaultConfiguration API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/config/AbstractVaultConfiguration.html)
