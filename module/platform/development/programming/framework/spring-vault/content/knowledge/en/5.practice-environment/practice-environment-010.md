# Designing Reproducible and Self-Contained Practice Exercises

## 1. Why Build a Self-Contained Practice Exercise?

In **Spring Vault**, a Java application can use **VaultTemplate** to read KV secrets, authenticate using workload identities, manage tokens and leases, call Transit encryption, or request PKI certificates. Examples only deliver lasting learning value when learners can spin up the required environment **without depending on previous lessons, leftover data, or someone else's tokens**.

A practice exercise that lacks independence creates hard-to-diagnose issues: it passes on the author's machine because a KV v2 mount already existed; in CI it returns 404; "authorization" tests pass because they use the root token; re-running a seed command bumps the KV version and breaks assertions; or a cleanup command disables a secrets engine shared with another lesson.

This lesson aims to design **an end-to-end reproducible practice unit**: define inputs, launch Vault, initialize fixtures, grant least-privilege identities, run tests, collect results, and tear down **strictly within owned scope**. The baseline example reads Orders configuration from KV v2; Transit, PKI, AppRole, and TLS are presented as independent optional modules.

After studying this lesson, you will be able to:

1. Write a "practice contract" specifying preconditions, operations, outputs, and pass/fail criteria.
2. Choose an appropriate isolation level for local Vault, test containers, and CI; avoid depending on pre-existing resources.
3. Design **bootstrap** and **teardown** with state checks instead of assuming every command is idempotent.
4. Write synthetic data, KV v2 mounts, and policies in a verifiable manner.
5. Use restricted tokens with **VaultTemplate** and test both permitted and denied scenarios.
6. Structure tests to run standalone, in any order, and in parallel when needed.
7. Separate the mandatory foundation from optional extensions on AppRole, tokens/leases, Transit, PKI, TLS, observability, and integration faults.

**Safety boundary:** Examples use loopback Vault dev mode and **mock data only**. Never mechanically apply dev root tokens, unencrypted HTTP, or mount/volume deletion commands to staging/production Vaults. Sample paths and credentials are not real assets.

## 2. Defining "Reproducible" and "Independent"

### 2.1. Five Properties of a Good Lab

| Property | Verifiable meaning | Anti-example |
| --- | --- | --- |
| **Self-contained** | All mounts, keys, policies, and roles needed are defined/provisioned inside the lab | "Reuse the secret created in yesterday's lesson" |
| **Reproducible** | From a clean state, following the same steps yields the same resource structure and expected outcomes | Having to guess KV versions or mount names |
| **Isolated** | Does not alter data belonging to other lessons, other learners, or real environments | Tests sharing one Vault and overwriting the same key |
| **Observable** | Every step has a verification command and categorizable failures | Java program only prints "failed" |
| **Cleanable** | Clear inventory of exercise-owned resources and impact of revocation/deletion | Running **secrets disable** just to delete one key |

**Reproducible does not mean every byte of output must be identical.** Vault-issued tokens, secret timestamps, Transit ciphertexts, and PKI certificate serial numbers can vary across runs. A good exercise asserts **invariant properties** (such as policy enforcement, logical keys, data schema, and successful decryption) rather than comparing random or time-dependent values.

**Independent does not mean every component must live in a single container.** You can use Docker Compose, Testcontainers, or a dedicated lab environment; what matters is that the exercise's inputs and resources do not depend on undeclared external resources.

### 2.2. Input and Output Contract

Before writing commands, define the exercise as a contract:

| Component | Convention in sample exercise |
| --- | --- |
| Tooling | Docker Engine/Desktop, Compose v2; JDK and Spring Vault Core if running Java |
| Infrastructure | Dedicated dev Vault container, host port **127.0.0.1:8200** |
| Required mount | **lab010-kv/**, KV v2 engine |
| Primary key | **apps/orders/config** |
| Control key | **apps/billing/config** |
| Data | Synthetic data only; never call real services |
| Policy | **lab010-orders-reader** grants read access only to Orders |
| Application credential | Short-lived token, separate from bootstrap root token |
| Success output | CLI and `VaultTemplate` reads match sample values |
| Denial output | Billing read and Orders write using reader token are denied |
| Cleanup scope | Token and **lab010-*** resources inside dedicated Compose project |

The **lab010** name is a sample prefix indicating ownership. Learners can choose another name when cloning the lab, provided they update **mounts, policies, verification commands, and code** consistently. Avoid prefixes containing usernames or personal data unless necessary.

~~~mermaid
flowchart LR
    A["Clean environment<br/>Docker + JDK"] --> B["Start dev Vault<br/>dedicated lab project"]
    B --> C["Bootstrap<br/>KV v2 + fixtures + policy"]
    C --> D["Issue read-only token"]
    D --> E["CLI and VaultTemplate<br/>positive + negative tests"]
    E --> F["Verify outcomes<br/>and record state"]
    F --> G["Revoke token + teardown<br/>exact project"]
~~~

### 2.3. Things That Must Be *Explicitly Documented*, Never Guessed

Every guide should clearly state **tested tool versions**, Bash vs. PowerShell command differences, working directory for commands, host vs. container addresses, mount names, KV type (v1 or v2), bootstrap credentials vs. application credentials, clean vs. pre-populated initial state, and which operations destroy data.

Pinning image or dependency versions reduces drift across runs, though it does not guarantee absolute reproducibility. For long-lived exercises, consider pinning **image digests**, JDK/Spring/Testcontainers versions, committing lockfiles where available, and testing after upgrades. Here **hashicorp/vault:1.19.0** is an illustrative lab tag, not a claim that it is the latest release.

## 3. Minimal "Lab-as-Code" Structure

An exercise can be stored alongside non-secret documentation and configuration files:

~~~text
spring-vault-lab010/
├── README.md                     # Objectives, preflight, run/cleanup commands
├── compose.yaml                  # Vault container strictly for the lab
├── policies/
│   └── orders-reader.hcl         # Narrowly scoped policy
├── examples/
│   └── application-local.yml     # Non-secret values
├── scripts/
│   ├── bootstrap.example         # Init order with state checks
│   ├── verify.example            # Positive/negative tests and outcomes
│   └── teardown.example          # Removes only owned resources
├── .env.example                  # Placeholders only, no real tokens
└── .gitignore
~~~

This layout is a **content blueprint**, not a requirement to create every file when practicing manually. When automating, scripts must handle errors properly, enforce target guards, and use valid shell variables; never dump ad-hoc commands into a script and assume it is safe to run repeatedly.

**Should be version-controlled:** Compose files, HCL policies, Java/test code, diagrams, documentation, mock data. **Must never be committed:** root tokens, client tokens, AppRole secret IDs, private keys, unseal keys, **.env** files containing credentials, real database dumps, or logs containing secrets.

Example **.gitignore** for the lab directory:

~~~gitignore
.env
.env.*
!.env.example
*.key
*.p12
logs/
secrets/
~~~

Never rely on **.gitignore** to protect a credential already committed earlier; revoke/rotate the credential and scrub copies following incident response procedures.

## 4. Running Dev Vault in a Named Compose Project

### 4.1. Server Configuration

Create **compose.yaml** in a dedicated lab directory:

~~~yaml
services:
  vault:
    image: hashicorp/vault:1.19.0
    cap_add:
      - IPC_LOCK
    command: server -dev -dev-listen-address=0.0.0.0:8200
    environment:
      VAULT_DEV_ROOT_TOKEN_ID: dev-root-only
      VAULT_ADDR: http://127.0.0.1:8200
      VAULT_TOKEN: dev-root-only
    ports:
      - "127.0.0.1:8200:8200"
    restart: "no"
~~~

From the directory containing **compose.yaml**, use a fixed project name **sv-lab010**:

~~~bash
docker compose -p sv-lab010 up -d
docker compose -p sv-lab010 ps
docker compose -p sv-lab010 logs --tail=60 vault
docker compose -p sv-lab010 exec -T vault vault status
~~~

Expected: dev Vault is initialized and unsealed. On a single machine running multiple exercises, **host port 8200 remains a shared resource**: only one service can bind **127.0.0.1:8200** at a time. To run multiple labs concurrently, assign different host ports or use dynamic ports via Testcontainers and pass the matching URL to clients.

**Note:** Naming the Compose project prevents container/network name collisions across labs, yet **does not isolate everything automatically** if you still share external volumes, the same host port, or target another Vault server. Never let another lab's **VAULT_ADDR** drive these commands.

### 4.2. Verifying Target and Status Before Bootstrapping

~~~bash
docker compose -p sv-lab010 exec -T vault vault status
docker compose -p sv-lab010 exec -T vault vault secrets list -detailed
curl -i http://127.0.0.1:8200/v1/sys/health
~~~

**vault status** and the health API serve two views: one reports instance status, while the other returns HTTP health codes. In clean dev mode, health is normally **200**. In non-dev, **501** can indicate uninitialized, **503** sealed, and **429** standby by default. Never run operator init or unseal on a non-lab cluster simply because you see a non-200 code.

Inside the container, **vault ...** commands pick up the dev root token from Compose for bootstrapping. That is an admin privilege inside an ephemeral environment; when testing workload permissions, override the token and never let Java use the root token.

## 5. Minimal Bootstrap: KV v2, Data Fixtures, and Policy

### 5.1. Defining Target State

Sample exercise resources:

~~~text
Vault dev lab010
└── lab010-kv/                          # KV version 2
    └── apps/
        ├── orders/
        │   └── config                 # Read by orders-api
        └── billing/
            └── config                 # Denied to orders-api

Policy: lab010-orders-reader
Token: client token with 15-minute TTL carrying the policy above
~~~

Orders fixture fields:

| Field | Mock value | Purpose |
| --- | --- | --- |
| **app_name** | **orders-training** | Verify reading the right key |
| **service_url** | **https://orders.example.invalid/api** | Avoid calling real services |
| **timeout_ms** | **1500** | Validate configuration data |
| **env_label** | **lab010** | Detect reading the wrong lab |

The Billing fixture contains **app_name=billing-training**, **api_token=fake-token-unused**, and is not granted to the Orders token. Never copy production secrets or live tokens just to make exercises "feel realistic."

### 5.2. Inspecting Mounts and Enabling Only When Absent

First:

~~~bash
docker compose -p sv-lab010 exec -T vault vault secrets list -detailed
~~~

If **lab010-kv/** does not exist yet in the fresh lab:

~~~bash
docker compose -p sv-lab010 exec -T vault vault secrets enable -path=lab010-kv kv-v2
docker compose -p sv-lab010 exec -T vault vault secrets list -detailed
~~~

Expected engine type is **kv** with version **2**. If a mount already occupies that path with a different type or version, **stop bootstrapping** and report misconfiguration; never disable or overwrite the mount to "fix" it.

### 5.3. Seeding Two Mock Secrets

~~~bash
docker compose -p sv-lab010 exec -T vault vault kv put -mount=lab010-kv apps/orders/config app_name=orders-training service_url=https://orders.example.invalid/api timeout_ms=1500 env_label=lab010

docker compose -p sv-lab010 exec -T vault vault kv put -mount=lab010-kv apps/billing/config app_name=billing-training api_token=fake-token-unused env_label=lab010

docker compose -p sv-lab010 exec -T vault vault kv get -mount=lab010-kv apps/orders/config
docker compose -p sv-lab010 exec -T vault vault kv get -mount=lab010-kv apps/billing/config
~~~

These commands supply everything needed for **a single bootstrap on a clean Vault**. With KV v2, calling **kv put** again on an existing key creates a new version. Thus, *a seed script is not automatically idempotent* merely because it writes the same key and values.

To support **reconcile-style** re-runs, read state first:

1. If the key does not exist yet, create the initial fixture.
2. If the key already exists with matching **app_name**, **env_label**, and schema, leave it untouched; do not create extra versions.
3. If the key exists with different data, **fail with a clear message** or require an explicit lab reset mode after verifying ownership; never overwrite or delete data blindly on mismatch.
4. To test versioning, use a dedicated exercise whose expectations account for initial state.

**KV v2 paths:** CLI uses **-mount=lab010-kv** and logical key **apps/orders/config**; the matching HTTP data API is **/v1/lab010-kv/data/apps/orders/config**. Metadata/list operations use **lab010-kv/metadata/...**. Policies must match the **API path** without the **/v1/** URL prefix.

### 5.4. Read-Only Policy Enabling Negative Tests

Create **policies/orders-reader.hcl**:

~~~hcl
path "lab010-kv/data/apps/orders/config" {
  capabilities = ["read"]
}
~~~

Load the policy into the container:

~~~bash
docker compose -p sv-lab010 cp policies/orders-reader.hcl vault:/tmp/orders-reader.hcl
docker compose -p sv-lab010 exec -T vault vault policy write lab010-orders-reader /tmp/orders-reader.hcl
docker compose -p sv-lab010 exec -T vault vault policy read lab010-orders-reader
~~~

No permission is granted to read Billing or write Orders. **list** on metadata is also omitted because the app reads a known logical key. If an exercise needs listing, grant **list** on the exact **lab010-kv/metadata/apps/orders** path rather than opening the whole mount just to make one read work.

### 5.5. Issuing a Short-Lived Token, Separating Admin from App

~~~bash
docker compose -p sv-lab010 exec -T vault vault token create -policy=lab010-orders-reader -ttl=15m -field=token
~~~

The command prints a token for the test workload. On Bash/zsh, store it in a terminal session variable:

~~~bash
export LAB010_APP_TOKEN="<newly-created-reader-token>"
~~~

On PowerShell:

~~~powershell
$env:LAB010_APP_TOKEN = "<newly-created-reader-token>"
~~~

Never put the client token into **compose.yaml**, Java code, policy files, chat/issue trackers, CI logs, or source control. Creating tokens with admin rights is solely for **bootstrapping**; application tests must run with the restricted token. When the token's TTL expires, issue a new token or use an auth method with workload-appropriate login/renewal.

## 6. Verifying Results: Must Test Both Permitted and Denied Cases

### 6.1. Verifying via CLI with the Exact Application Token

Inside the Vault container, Compose sets **VAULT_TOKEN=dev-root-only**. Unless overridden, permission tests will return misleading passes. Before running, verify **LAB010_APP_TOKEN** holds the newly issued non-root token.

Commands for Bash/zsh:

~~~bash
# Permitted case: read Orders
docker compose -p sv-lab010 exec -T -e "VAULT_TOKEN=$LAB010_APP_TOKEN" vault vault kv get -mount=lab010-kv apps/orders/config

# Must be denied: read Billing
docker compose -p sv-lab010 exec -T -e "VAULT_TOKEN=$LAB010_APP_TOKEN" vault vault kv get -mount=lab010-kv apps/billing/config

# Must be denied: write Orders
docker compose -p sv-lab010 exec -T -e "VAULT_TOKEN=$LAB010_APP_TOKEN" vault vault kv put -mount=lab010-kv apps/orders/config app_name=should-be-denied
~~~

When running in PowerShell, use **-e "VAULT_TOKEN=$env:LAB010_APP_TOKEN"**:

~~~powershell
docker compose -p sv-lab010 exec -T -e "VAULT_TOKEN=$env:LAB010_APP_TOKEN" vault vault kv get -mount=lab010-kv apps/orders/config
~~~

| Test | Expected result | Meaning |
| --- | --- | --- |
| Read Orders | **Success**, field **app_name=orders-training** | Right data path, token, mount |
| Read Billing | **403 permission denied** | Token has no access to other keys |
| Put Orders | **403 permission denied** | Token lacks **create/update** |
| Read KV metadata with reader token | Likely **403** | Policy does not grant metadata read/list |
| Re-read Orders with bootstrap root token | No unwanted version written | Denied `put` did not create a version |

After the negative tests, inspect Orders versions using the root token **strictly inside the lab container**:

~~~bash
docker compose -p sv-lab010 exec -T vault vault kv metadata get -mount=lab010-kv apps/orders/config
~~~

On a clean bootstrap with no prior writes, the current version should be **1**. Do not hardcode an assertion expecting version 1 if your tests reuse a pre-existing Vault; instead, capture version numbers before and after the denied write test.

**A 403 error alone does not pinpoint the cause.** The token may be expired, revoked, tied to a different policy, or missing **data/** for KV v2. Check the exact credential and endpoint before deciding to widen permissions.

### 6.2. Accurately Answering "Is the Exercise Complete?"

Do not rely solely on **Vault health returning 200** or Java throwing no exceptions. Outputs must simultaneously satisfy:

1. **Right Vault target:** endpoint belongs to the verified lab Compose project.
2. **Right fixtures:** both logical keys contain mock data matching the defined schema.
3. **Right permissions:** Orders read succeeds; Billing read and Orders put are denied.
4. **No unexpected side effects:** read-only checks do not create KV versions, broad tokens, or stray certificates.
5. **Repeatable:** tearing down and re-running yields the same structure and outcomes.

Tokens, timestamps, and request IDs naturally vary per run. Comparing those values byte-for-byte makes tests brittle without proving Spring Vault behavior.

## 7. Running the Same Fixture Through `VaultTemplate`

### 7.1. Minimal Java Example

Include **org.springframework.vault:spring-vault-core** at a version matching your project's Spring Framework/Spring Boot stack. The example below needs no Spring Boot context; it verifies **VaultTemplate** reads KV v2 accurately with a least-privilege token.

~~~java
import java.net.URI;
import java.util.Map;

import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.Versioned;

public final class Lab010VaultCheck {

    public static void main(String[] args) {
        String address = System.getenv("VAULT_ADDR");
        String token = System.getenv("LAB010_APP_TOKEN");

        if (address == null || address.isBlank()
                || token == null || token.isBlank()) {
            throw new IllegalStateException(
                    "VAULT_ADDR and LAB010_APP_TOKEN are required");
        }

        VaultEndpoint endpoint = VaultEndpoint.from(URI.create(address));
        VaultTemplate template = new VaultTemplate(
                endpoint, new TokenAuthentication(token));

        Versioned<Map<String, Object>> response = template
                .opsForVersionedKeyValue("lab010-kv")
                .get("apps/orders/config");

        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Orders fixture is missing");
        }

        Map<String, Object> values = response.getData();
        if (!"orders-training".equals(values.get("app_name"))
                || !"lab010".equals(values.get("env_label"))) {
            throw new IllegalStateException(
                    "Unexpected fixture or wrong Vault environment");
        }

        // Do not log raw Vault responses, secrets, or client tokens.
        System.out.println("Lab010 KV read: PASS");
    }
}
~~~

When running Java on the host, set:

~~~bash
# Bash / zsh
export VAULT_ADDR="http://127.0.0.1:8200"
# LAB010_APP_TOKEN was issued during bootstrap.
~~~

~~~powershell
# PowerShell
$env:VAULT_ADDR = "http://127.0.0.1:8200"
# LAB010_APP_TOKEN was issued during bootstrap.
~~~

The code reads **lab010-kv/data/apps/orders/config** because KV v2 appends **data/** after the mount. With **opsForVersionedKeyValue("lab010-kv")**, the key argument is simply **apps/orders/config**; do not manually add **data/** to the key.

If you change the key in Java to **apps/billing/config** while keeping the reader token, the call must fail with a permission error. If the Orders key is missing while the token is authorized, the SDK may return **null** or an endpoint error depending on the API call; both must be handled explicitly without switching mounts or falling back to a root token.

### 7.2. Separating Environment Settings from Business Logic

The Java snippet above hardcodes mount/key so a beginner can run it standalone. In real apps, externalize them from source code:

~~~yaml
# application-local.yml of the lab app
training:
  vault:
    uri: ${LAB_VAULT_URI:http://127.0.0.1:8200}
    mount: ${LAB_VAULT_MOUNT:lab010-kv}
    orders-key: apps/orders/config
~~~

**training.vault.*** keys are **custom** properties: the application must bind them and pass them into **VaultEndpoint/VaultTemplate**; YAML declarations do not cause Spring Vault Core to read them automatically. With Spring Cloud Vault, property import from Vault is a separate integration requiring version-appropriate configuration. Never assume both secret-loading models work identically.

In deployment environments, never use loopback HTTP URLs or dev credentials. To preserve independence, each profile must declare its URI, mount, namespace (if any), auth method, and CA trust explicitly—with zero fallback from staging/production to `lab010`.

**TokenAuthentication** here is strictly for smoke tests. Tokens have TTLs and can expire or be revoked. Long-running applications require workload authentication and proper session management (**ClientAuthentication**, **SessionManager**) for controlled login, renewal, and re-authentication.

### 7.3. Never Turn Preflight into a Mutating Operation

A readiness check only needs to GET a mock secret or a mandatory configuration entry. Avoid routinely running **kv put**, creating Transit keys, issuing PKI certificates, or allocating dynamic credentials inside readiness checks; those operations have side effects and generate new versions, leases, or certificates every time a health checker fires.

If a real application lacks permission or has no need for a dedicated preflight key, design health checks around its actual business needs. Never grant extra write permissions merely because a smoke test was written without least privilege in mind.

## 8. Recreating from Scratch vs. Re-Running on Existing State

### 8.1. Two Distinct Modes

| Mode | Starting condition | Allowed actions | Avoid |
| --- | --- | --- | --- |
| **Fresh run** | Dedicated dev Vault newly created, no fixtures yet | Enable mount, seed, policy, issue token | Reusing tokens or data from a prior run |
| **Rerun/verify** | Same Vault still running, fixtures already exist | Check mount/type, read fixtures, test permissions | Blindly re-running every **kv put** and recreating CA/Transit keys |
| **Reset-owned-lab** | Ownership of entire Compose project confirmed | Stop/recreate lab project and re-seed cleanly | Deleting volumes/mounts of a shared Vault |

For this lesson, **dev mode keeps state in memory**. After stopping with **docker compose -p sv-lab010 down** and restarting, fixtures and tokens must be re-seeded. Running **docker compose -p sv-lab010 up -d** while the old container is still alive preserves old state; do not call that a fresh run.

If a test strictly requires starting at version 1, the cleanest approach is using a **fresh ephemeral Vault** for that test. When working against an existing Vault, capture the metadata version before the test and assert expected deltas rather than assuming the current version number.

### 8.2. Idempotency by Resource Type

| Bootstrap action | Effect on re-run | Controlled handling |
| --- | --- | --- |
| **secrets enable -path=...** | Fails if mount already exists | Check mount list and type first |
| **kv put** | Creates a new KV v2 version | Read first and write only when needed; fail on conflict |
| **policy write** | Creates/updates named policy | Verify policy compatibility and owner |
| **token create** | Issues a brand-new token | Issue only as needed; bound TTL and active token count |
| **auth enable** | Fails if auth path already exists | Check **auth list** first |
| **Transit keys create** | Keys carry internal state; re-running may not fit | Inspect key metadata and rotation policy |
| **PKI issue** | Issues a new certificate on every call | Issue only when needed; store output securely |
| **non-dev `operator init`** | Must not be used to "refresh" an initialized Vault | Run only on brand-new clusters under admin procedure |

**A command succeeding with exit 0 does not prove idempotency.** Check pre-/post-state: version counts must not grow during verify-only runs, extra tokens/certificates must not spawn unexpectedly, policies must not be widened, and no elevated permissions should be requested.

### 8.3. Sources of Nondeterminism

Common sources of test flakiness include **system clocks**, token/lease TTLs, nonces, keys/ciphertexts, host ports, test execution order, image pulls, expiring certificates, and shared resources across suites. Sound assertion practices:

- For TTLs: assert remaining duration **falls within an expected window**, not an exact second-by-second equality.
- For Transit: verify **`decrypt(ciphertext)` returns the original plaintext** (when role permits), rather than comparing ciphertext against a hardcoded string.
- For PKI: check **SAN, issuer, validity window, and role constraints**; never assert a fixed serial number from a previous run.
- For ports: read the address provided by the container/test runner; never hardcode the author's local port.
- For KV data: check schema and seeded mock values without depending on version increments from unrelated tests.

**Behavioral reproducibility matters more than reproducing random bytes.**

## 9. Organizing Independent Integration Tests in CI

### 9.1. Every Test Must Know Who Owns Its Fixtures

**Unit tests** for Orders business logic do not strictly need a real Vault: you can mock the config-reading adapter and test business rules directly. **Spring Vault integration tests** need real Vault APIs and policies to validate behavior accurately. Avoid turning every unit test into a Vault/network-dependent test, which slows suites down and lowers reliability.

Three common isolation levels:

| Isolation level | Advantages | Risks to manage |
| --- | --- | --- |
| One test Vault container **per test case** | Cleanest state, trivial parallelism | Higher container startup overhead |
| One test Vault container **per test class/suite** | Reduced startup time | Must reset fixtures or isolate keys between test methods |
| Shared test Vault across multiple jobs | Saves infrastructure | Easy mount/key/token collisions; demands strict namespaces, naming, and teardown |

For learning exercises, prefer **one container per test suite**. When running in parallel, suites must never write to the same prefix or share bootstrap tokens. Never connect tests to staging/production Vault without an explicit, controlled reason.

### 9.2. Standard Testcontainers Sequence

~~~mermaid
sequenceDiagram
    participant T as JUnit/Test runner
    participant V as VaultContainer
    participant B as Bootstrap fixture
    participant J as VaultTemplate

    T->>V: Start container (dynamic port)
    V-->>T: Host/port + ready
    T->>B: Enable ci-kv, seed, and policy
    B->>V: Write mock data, issue test token
    V-->>B: Restricted client token
    B-->>T: Endpoint + app token
    T->>J: Build VaultTemplate with test identity
    J->>V: GET /v1/ci-kv/data/apps/orders/config
    V-->>J: Orders fixture
    T->>J: Attempt Billing read / Orders write
    V-->>J: 403 permission denied
    T->>V: Revoke token and stop container
~~~

**Ordering matters:** bootstrap mounts/data/policies/tokens **before Spring instantiates beans that may call Vault**, not merely before an arbitrary test method. If your application imports secrets during `ApplicationContext` startup, a JUnit **@BeforeAll** may run too late. In that case, use a lifecycle hook that starts and bootstraps the container before context initialization, or a test configuration supplying an already bootstrapped client.

### 9.3. Java Testcontainers Skeleton

Structural example with **JUnit Jupiter** and the **Testcontainers Vault** module:

~~~java
import org.junit.jupiter.api.Test;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.vault.VaultContainer;

@Testcontainers
class IsolatedVaultLabTest {

    @Container
    static final VaultContainer<?> vault =
            new VaultContainer<>("hashicorp/vault:1.19.0")
                    .withVaultToken("ci-bootstrap-only");

    @Test
    void readsFixtureWithRestrictedToken() {
        String address = "http://" + vault.getHost()
                + ":" + vault.getMappedPort(8200);

        // Fixture step: invoke Vault CLI/API to create ci-kv,
        // write Orders/Billing, and load the reader policy.
        // Identity step: issue a read-only app token from the bootstrap token.
        // Construct VaultTemplate with address + app token; NEVER
        // use ci-bootstrap-only as the business runtime credential.
        // Assert: Orders read succeeds; Billing/put return 403.
    }
}
~~~

This skeleton is **not yet a complete runnable test**: you need Testcontainers/JUnit dependencies, resource initialization steps, token issuance, and assertions. It illustrates how to read the **dynamic host/port** from `VaultContainer`. Every concrete implementation must run bootstrap steps and supply the app token **before** constructing `VaultTemplate`.

When using **@SpringBootTest** with **@DynamicPropertySource**, bind the test container's URI to the exact property your application reads. **@DynamicPropertySource does not issue tokens or create mounts on its own**. A dedicated test configuration can provide the test token's **ClientAuthentication**; never let Spring tests pick up production beans or environment variables from a developer's machine.

### 9.4. Order Independence Across Tests

A solid test suite continues to pass when:

- Running **a single test alone** in the IDE.
- Running the suite in a different order.
- Re-running the suite after a previous test failed.
- Running suites in parallel with dynamically allocated ports.
- Running on a fresh CI runner with no prior Docker volumes or manual tokens.

**Anti-pattern:** Test A creates a key, Test B updates it, Test C reads version 2 and passes only when A → B → C runs in order. **Redesign:** each test provisions its own required state in an isolated fixture, or the suite explicitly declares a single sequential scenario without pretending its cases are independent.

If a test verifies KV v2 rollback, it should create those exact keys/versions inside its own isolated namespace. Never pick up an existing shared key's version and assume it happens to be version 2.

### 9.5. Testing Data, Permissions, and System Faults

| Test group | Suite-owned input | Useful assertion |
| --- | --- | --- |
| **KV read** | **ci-kv/** mount + Orders key | Matches expected schema and test label |
| **KV write denied** | Read-only token | Request rejected; no new version created |
| **Isolation** | Billing key + Orders token | Billing read rejected |
| **Missing key** | Unseeded key | Client handles null/404 cleanly |
| **Token lifecycle** | Short-TTL or revoked token | Client handles expired session as designed |
| **Connectivity** | Stop suite's own container | Connection error/timeout properly categorized |
| **TLS** | HTTPS test Vault with own CA/SAN | Valid CA passes; wrong CA/hostname blocked |
| **Transit** | Isolated Transit test key and policy | Encrypts cleanly; decrypt works only when authorized |
| **PKI** | Isolated test CA/role/certificate | SAN/TTL/role constraints enforced |

When a negative test expects 403, **assert the exact authorization failure** rather than treating any exception as a pass. For instance, `connection refused` does not prove a policy denied a write.

## 10. Extending the Exercise Without Breaking Independence

The core KV v2 lab already suffices to practice **VaultTemplate + policy**. The modules below can be enabled as needed; each keeps its own fixtures, permissions, outcomes, and teardown. Never turn them into **hidden preconditions** for the core exercise.

### 10.1. Authenticating with AppRole Instead of Manual Tokens

Add an auth mount **lab010-approle/** in the test Vault if not yet present:

~~~bash
docker compose -p sv-lab010 exec -T vault vault auth list
docker compose -p sv-lab010 exec -T vault vault auth enable -path=lab010-approle approle

docker compose -p sv-lab010 exec -T vault vault write auth/lab010-approle/role/orders-api bind_secret_id=true token_policies=lab010-orders-reader token_ttl=15m token_max_ttl=1h secret_id_ttl=30m secret_id_num_uses=1
~~~

Run **auth enable** only if that mount does not exist yet. The administrator reads **role_id** and issues a fresh **secret_id** for login. The workload calls **auth/lab010-approle/login** with that pair, receives a client token carrying the **lab010-orders-reader** policy, and reads the exact same Orders key as the core exercise.

Conditions to verify:

- **role_id** identifies the role, whereas **secret_id** is a sensitive credential; never commit it.
- With **secret_id_num_uses=1**, reusing the same secret ID for a second login must fail; a new secret ID is required.
- The issued client token has its own TTL/renew/revoke lifecycle; exhausting the secret ID does not immediately expire an already issued token.
- Never enable auth mounts or create roles using application credentials. That belongs to bootstrap/admin setup.

When running on Kubernetes, cloud platforms, or environments with workload identity, you can swap AppRole for the platform's auth method **without changing KV read logic**. Only replace the auth adapter and identity issuance flow; policies continue scoping accessible endpoints.

### 10.2. Transit Module: Encrypting with an Exercise-Owned Key

If **lab010-transit/** does not exist yet, the lab admin creates the mount and key:

~~~bash
docker compose -p sv-lab010 exec -T vault vault secrets enable -path=lab010-transit transit
docker compose -p sv-lab010 exec -T vault vault write -f lab010-transit/keys/orders-lab
~~~

On a clean Vault, the key is created in its dedicated mount. Do not re-run enable if the mount already exists; on reruns, inspect key metadata and intent before making changes.

Test encrypting the synthetic string **ping-test**; plaintext must be Base64-encoded (**cGluZy10ZXN0**):

~~~bash
docker compose -p sv-lab010 exec -T vault vault write -field=ciphertext lab010-transit/encrypt/orders-lab plaintext=cGluZy10ZXN0
~~~

The output is ciphertext formatted as **vault:v1:...**. With an appropriate decrypt policy, send that actual ciphertext to **lab010-transit/decrypt/orders-lab** and verify the returned Base64 plaintext decodes back to **ping-test**. Never hardcode ciphertext from a previous run: Transit may produce different ciphertext across encryptions.

A workload policy **that only needs encryption** should grant **update** on **lab010-transit/encrypt/orders-lab**, **without** granting **decrypt**, key modification rights, or KV data read access. During cleanup, never delete a Transit key if ciphertexts from another exercise still require decryption.

### 10.3. PKI Module: Issuing Bounded, Role-Constrained Certificates

Strictly inside a test Vault **owned by the exercise**, you may enable the PKI engine:

~~~bash
docker compose -p sv-lab010 exec -T vault vault secrets enable -path=lab010-pki pki
docker compose -p sv-lab010 exec -T vault vault secrets tune -max-lease-ttl=8760h lab010-pki
docker compose -p sv-lab010 exec -T vault vault write -field=certificate lab010-pki/root/generate/internal common_name=lab010.internal ttl=8760h
docker compose -p sv-lab010 exec -T vault vault write lab010-pki/roles/orders-server allowed_domains=lab010.internal allow_subdomains=true max_ttl=24h
~~~

Issue a test certificate for **orders.lab010.internal**:

~~~bash
docker compose -p sv-lab010 exec -T vault vault write -field=certificate lab010-pki/issue/orders-server common_name=orders.lab010.internal ttl=1h
~~~

Use **-field=certificate** to avoid printing the private key to the terminal. Do not treat `issue` as a "read": each `issue` call creates a new certificate. Tests should verify subject names, validity windows, and role constraints without hardcoding serial numbers. Access to **lab010-pki/issue/orders-server** is governed by Vault policy, while allowed domains and TTLs are restricted by the **PKI role**.

**Application PKI differs from the Vault listener's own HTTPS certificate.** To test TLS, prepare the Vault server's listener certificate/CA and the JVM truststore before clients connect; never assume a Vault-PKI-issued certificate can bootstrap Vault itself across every architecture.

### 10.4. Tokens and Dynamic Leases: Use the Right Engine

KV v2 stores versioned secrets, yet **reading a static KV secret does not issue a dynamic lease**. If the goal is studying lease renewal and revocation, add an engine that issues dynamic credentials (such as the database secrets engine with a suite-owned **mock/test database container**). Provision the full backend, role, TTL, and dynamic-account cleanup; never invent fake lease IDs or treat KV versions as leases.

A lifecycle exercise should distinguish:

| Component | What to check | Cleanup scope |
| --- | --- | --- |
| **AppRole secret ID** | TTL/use limit, single-use vs. multi-use login | Revoke secret IDs created by the exercise |
| **Client token** | TTL, renewability, revocation, and re-login | Revoke application tokens |
| **Dynamic lease** | `lease_id`, TTL, renew/revoke when engine supports it | Revoke exact leases generated by the exercise |
| **KV v2 version** | New version, soft delete/undelete/destroy | Target exact key/version, not lease revocation |
| **PKI certificate** | Validity, role, issuance/re-issuance | Follow dedicated certificate revocation workflow |

Never assume token renewal succeeds indefinitely. **max_ttl**, auth roles, parent tokens, and Vault policies can all cap renewal. In CI, use short TTLs long enough for the suite to finish, and never print raw token/lease credentials to logs.

### 10.5. TLS Module: Test Separately Without Disabling Verification

The local core lab uses loopback HTTP. A dedicated HTTPS module must generate a lab CA, a server certificate with SANs matching the target address, configure Vault's TLS listener, and load the CA into the JVM truststore or Spring Vault HTTP client's `SSLContext`.

Test at least three cases:

1. **Valid CA and SAN:** handshake succeeds; policies then govern business permissions.
2. **Wrong CA:** client rejects the certificate before reaching the Vault token layer.
3. **Wrong hostname/SAN:** client rejects the certificate even if signed by a trusted CA.

Never use **curl -k**, a trust-all `SSLContext`, or disabled hostname verification to force tests to pass. **VAULT_CACERT** for the Vault CLI does not automatically configure the JVM truststore.

## 11. Inventoried and Scope-Limited Teardown

### 11.1. Separating Lifecycles by Resource Type

No single delete command fits everything inside Vault. First inventory resources created by **this exercise itself**:

| Resource | Owned by sample exercise? | Expected teardown |
| --- | --- | --- |
| Compose project **sv-lab010** | Yes, if created exclusively for the exercise | Stop/remove project containers and networks |
| Mount **lab010-kv/** | Yes inside dedicated dev Vault | Disappears when dev container stops; never delete shared mounts |
| Orders/Billing keys | Yes | Inspect/delete individually if keeping Vault running |
| Policy **lab010-orders-reader** | Yes | Consider deleting once no tokens/roles depend on it |
| Token **LAB010_APP_TOKEN** | Yes | Revoke token or let TTL expire; do not record value |
| Extended AppRole auth mount | Only if created and owned by the AppRole module | Clean up role/secret ID; disable mount only if completely isolated |
| Extended Transit key | Only if created by the exercise | Never delete while ciphertexts still need decryption |
| Extended PKI CA/role/certificates | Only if created by the exercise | Follow PKI lifecycle; never delete a shared CA |
| Host config files, logs, tokens | Managed by the learner | Inspect individually; `compose down` leaves host files intact |
| Production or staging Vault | **No** | Never touch |

If **the entire dev Vault** belongs to this exercise's Compose project and holds no one else's resources, the simplest teardown is stopping the project:

~~~bash
docker compose -p sv-lab010 down
~~~

With the sample dev Compose setup in section 4, Vault has no persistent volume; in-memory state disappears when the server exits. The **down** command does not automatically delete **compose.yaml**, policies, Java code, or values printed to logs, clipboards, or host environment variables.

**Do not add `-v` out of habit.** If you later switch to a non-dev Vault with a named volume, **docker compose down -v** deletes volumes and destroys persistent data; it is no longer equivalent to stopping a dev server. In shared environments, never wipe volumes or mounts just to wrap up one exercise.

### 11.2. Revoking Tokens Before Stopping Vault

Once the reader token is confirmed to belong to this exercise and not to be the root token, it can **self-revoke**:

~~~bash
# Bash / zsh: run only after verifying the variable holds a valid app token.
docker compose -p sv-lab010 exec -T -e "VAULT_TOKEN=$LAB010_APP_TOKEN" vault vault token lookup
docker compose -p sv-lab010 exec -T -e "VAULT_TOKEN=$LAB010_APP_TOKEN" vault vault token revoke -self
~~~

In PowerShell, use **-e "VAULT_TOKEN=$env:LAB010_APP_TOKEN"**. Never run these commands when the variable is empty or before verifying the token belongs to the exercise; the container defaults to the root token, so verify carefully. If the token already expired, revocation may fail because it is no longer valid; that does not require granting extra privileges.

After handling the token, remove the variable from your active shell session:

~~~bash
# Bash / zsh
unset LAB010_APP_TOKEN
~~~

~~~powershell
# PowerShell
Remove-Item Env:LAB010_APP_TOKEN
~~~

Clearing the variable from the current shell does **not** erase tokens captured in history, logs, or other processes. For exposed real credentials, revoke/rotate following incident response procedures.

### 11.3. If Keeping the Server Running: Clean Up by Key, Not Whole Mount

Sometimes multiple exercises share a local Vault. In that case, do not run **docker compose down** on the shared server and do not run **secrets disable lab010-kv** if the mount contains out-of-scope resources. Manage only the exact keys created by this exercise.

Example admin inspection before deleting:

~~~bash
docker compose -p sv-lab010 exec -T vault vault kv metadata get -mount=lab010-kv apps/orders/config
docker compose -p sv-lab010 exec -T vault vault kv metadata get -mount=lab010-kv apps/billing/config
~~~

Once verified these are strictly **this exercise's own two keys** and all versions should be permanently removed, use KV v2 syntax:

~~~bash
# Destructive: use only inside a lab Vault owned by you.
docker compose -p sv-lab010 exec -T vault vault kv metadata delete -mount=lab010-kv apps/orders/config
docker compose -p sv-lab010 exec -T vault vault kv metadata delete -mount=lab010-kv apps/billing/config
~~~

**metadata delete** removes the key's entire version history, unlike **vault kv delete** which soft-deletes the latest version and allows undelete before destruction. Only use permanent deletion when you are certain recovery is unneeded and no workloads remain dependent. On Vaults with real data, follow retention/backup policies rather than lab cleanup commands.

### 11.4. When Tests Fail Mid-Run

Teardown must not run only when every assertion passes. In test code, use lifecycle hooks or **try/finally** blocks to close HTTP clients, stop containers, and release resources even when tests throw exceptions. At the same time, avoid wiping diagnostic logs **before** capturing enough non-sensitive information to diagnose the failure.

In CI, Testcontainers handles automatic container cleanup, yet you must still track test tokens, temporary volumes, TLS/CA files, and external resources created by the suite. If a test creates dynamic accounts in an external database, stopping the Vault container does not automatically prove those accounts were revoked.

## 12. Documenting Outcomes and Troubleshooting

### 12.1. Sample Result Record

A result log should include:

~~~text
Lab: spring-vault-lab010
Scope: Vault dev container owned by this run
Image: hashicorp/vault:1.19.0
Profile: local (contains no credentials)
KV engine: lab010-kv, version 2
Fixture: Orders + Billing (synthetic only)
Expected positive: Orders read -> PASS
Expected negative: Billing read -> 403 -> PASS
Expected negative: Orders put -> 403 -> PASS
Spring Vault smoke: PASS
Teardown: token revoked; project stopped
Credential values: NOT RECORDED
~~~

For CI, you can also log commit/build ID, timestamp, JDK/Spring/Testcontainers versions, duration, and error categories. Never record tokens, AppRole secret IDs, passwords, plaintext, private keys, or raw Vault responses.

**Important:** Never mark PASS by default without running the actual commands. Authors may state expectations, while experimental pass status must only be recorded after the target environment has executed and verified them.

### 12.2. Common Root-Cause Reference Table

| Symptom | Common cause | Layer-appropriate fix |
| --- | --- | --- |
| Container fails to start | Port 8200 already in use, image pull failure, Docker stopped | Check Compose ps/logs, host port, and Docker |
| Vault health is not 200 | Node sealed/uninitialized/standby or service unready | Read status/health and HA context; never switch to root |
| **secrets enable** says path exists | Lab is no longer in fresh state | Inspect existing mount and engine version |
| Fixture read returns unexpected data | Hit another Vault or earlier test modified key | Check Compose project, mount, `env_label` |
| KV version bumps unexpectedly | Re-ran **kv put** or tests share a key | Check metadata and fixture ordering |
| **403** on Orders read | Wrong/expired token or missing **data/** in policy | Check auth, TTL, and policy |
| Billing read succeeds with reader token | Likely using root token or overly broad token | Check **-e VAULT_TOKEN** and token policies |
| Java cannot find KV | Wrong URI, mount/key, or startup ran before bootstrap | Cross-check CLI/API/Java and sequencing |
| **Connection refused/timeout** | Vault not running, wrong host/port, or network issue | Check TCP before touching policies |
| Java **PKIX** or hostname mismatch | JVM truststore lacks CA or SAN mismatch | Fix truststore/URI; never disable TLS checks |
| Token works then expires | Short TTL with no renew/re-login | Issue fresh token in lab; configure `SessionManager` as needed |
| Transit decrypt fails | Wrong key/mount, ciphertext, or missing permission | Check exact endpoint and decrypt policy |
| PKI issue fails | CN/TTL outside role limits or policy lacks update | Check PKI role and issue API path |
| Lab cleanup wipes unrelated data | Deleted shared mount/volume or wrong project | Restore from backup if available; add ownership guards |

**Never fix the wrong layer:** DNS errors are not fixed by policies; TLS errors are not fixed by tokens; missing keys are not fixed by infinite retries; and 403 is never a reason to enable root access.

### 12.3. Minimal Observability Without Leaking Secrets

Even an independent exercise should observe state clearly:

- **Vault status/health** for connectivity and seal/active state.
- **HTTP status and latency** of requests made with the app token.
- **Error category**: network, TLS, authentication, authorization, missing data, rate/timeout.
- **Created resources**: known mount/key/role names and version metadata, never raw secrets.
- **Cleanup**: confirmation that the token is unusable and the container/project stopped within scope.

For production workloads, telemetry, audit devices, retention, and alerts require dedicated governance. A 403 log entry is a diagnostic signal, never an invitation to also log the client token to "see what went wrong."

## 13. End-to-End Practice Runbook

Here is a concise execution sequence for learners **without requiring any prior lesson**:

1. **Prepare:** Docker/Compose/JDK, a dedicated lab folder, verify port 8200 is free; never use a real Vault.
2. **Start server:** save **compose.yaml** and run **docker compose -p sv-lab010 up -d**.
3. **Preflight:** run **vault status**, inspect health and mount list. Proceed only when targeting the right server in valid dev state.
4. **Bootstrap:** enable **lab010-kv/** if absent; seed **apps/orders/config** and **apps/billing/config** with mock data.
5. **Attach permissions:** load **lab010-orders-reader** with `read` on the exact **data/** path; issue a short-TTL token.
6. **CLI verify:** pass the app token via **-e VAULT_TOKEN** to verify Orders reads succeed while Billing reads and Orders writes are denied.
7. **Java verify:** run **VaultTemplate** with the same URI/token, validate **app_name** and **env_label**, and never log secrets.
8. **Optional:** practice AppRole, Transit, PKI, or TLS in isolated fixtures without letting optional modules alter core lab outcomes.
9. **Record results:** log PASS/FAIL, error categories, versions, and owned resources; omit credentials.
10. **Teardown:** revoke the lab token if still valid, unset environment variables, then run **docker compose -p sv-lab010 down**.
11. **Reproduce:** repeat from step 2 against a fresh dev Vault; verify identical behavior while accepting fresh tokens/timestamps.

### 13.1. Acceptance Verification Matrix

| Criterion | Verification check | Passing condition |
| --- | --- | --- |
| Reproducible bootstrap | Fresh lab without resources from other lessons | KV v2 mount exists; both keys match schema |
| Correct targeting | Cross-check URI/mount/fixture label | Never reads from another Vault |
| Least privilege | App token only holds Orders read | Orders read succeeds; Billing/put return 403 |
| Java integration | `VaultTemplate` uses exact mount and key | Mock values match; no secrets logged |
| Retry/rerun behavior | Run verify a second time on existing state | No extra KV versions created |
| Independent execution | Run suite standalone and on fresh CI | Needs no prior manual data |
| Cleanup safety | Stop only the target Compose project | Zero impact on other Vaults |
| Optional extensions | AppRole/Transit/PKI/TLS define own preconditions | Core lab still runs when extensions are skipped |

## 14. Exercises and Extension Scenarios

**Exercise 1 — Writing a Fixture Contract.** Design an independent exercise for a **billing-service** that needs to read **apps/billing/config**. List mount, key, mock fields, policy, positive/negative tests, initial state, and cleanup scope. Do not assume another learner's Orders key or policy already exists.

**Exercise 2 — Re-Running Without Bumping Versions.** Run KV v2 bootstrap on a clean Vault and record the version. Re-run only verification without running `put`. To build a rerunnable seed script, outline a **read/compare/create-or-fail** algorithm and explain why re-writing identical values still creates a new version.

**Exercise 3 — Restricted Token Testing.** Issue an Orders read-only token and run the three checks: read Orders, read Billing, write Orders. Explain why a test that only checks a successful read with the root token fails to verify permissions.

**Exercise 4 — Parallel Tests.** Two suites both want to write **apps/orders/config**. Choose two isolation approaches (separate containers or independent prefixes) and analyze their effects on version assertions, tokens, network ports, and teardown.

**Exercise 5 — AppRole Lifecycle.** Create a test AppRole attached to the Orders policy with a single-use secret ID. Log in, then try logging in again with the same secret ID. Distinguish secret ID lifetime from client token lifetime and describe how to re-issue credentials without hardcoding them.

**Exercise 6 — Transit Without Fixed Ciphertexts.** Encrypt **ping-test** with the lab Transit key, decrypt with an authorized role, and verify the plaintext. Explain why asserting ciphertext equality against a stored string is brittle.

**Exercise 7 — PKI and TLS.** Design a test requesting a certificate for **orders.lab010.internal**, checking SAN/TTL/role constraints and distinguishing it from the Vault listener's certificate. Describe how to isolate the test CA/truststore without touching production CAs or credentials.

**Exercise 8 — Ownership-Scoped Cleanup.** Suppose **lab010-kv/** also holds keys created by another team. Choose the right deletion commands at the end of the core lab; explain why **secrets disable** or deleting the entire volume is wrong if you do not own the full mount or cluster.

## 15. Lesson Completion Checklist

- [ ] Exercise defines an input contract, fixtures, verification commands, outputs, and completion criteria.
- [ ] Vault runs in an isolated project/environment, never connected to production or real data.
- [ ] Verified Vault health, mount type, and KV version before bootstrapping.
- [ ] Fixtures are built from synthetic data; no copies of real secrets required.
- [ ] App token differs from bootstrap root token, carries least-privilege policy, and has an appropriate TTL.
- [ ] CLI verified both **permitted** and **denied** operations.
- [ ] `VaultTemplate` reads the right KV v2 data path, handles missing data, and never logs secrets.
- [ ] Exercise distinguishes fresh run, rerun/verify, and reset, and identifies non-idempotent commands.
- [ ] Tests can run independently of prior tests without fixed ports or manual tokens in CI.
- [ ] AppRole, Transit, PKI, TLS, and lease modules (if used) maintain separate fixtures and cleanup.
- [ ] Outcomes are asserted on stable properties rather than random tokens, ciphertexts, or serial numbers.
- [ ] Resource inventory lists exercise-owned items and teardown stays within scope.
- [ ] No tokens, private keys, secret IDs, plaintext, or real passwords appear in source code or logs.

**Conclusion:** A high-quality Spring Vault practice exercise is more than a sequence of commands that happened to work once. It establishes **an independent environment**, rebuilds from a clean state, uses **mock data and least privilege**, verifies both success and failure paths, and **cleans up strictly what it owns**. Applying these principles lets learners practice KV, token/lease lifecycles, Transit, PKI, TLS, and integration testing in a repeatable, observable, and safer way.
