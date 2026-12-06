# Preparing Isolated Policies and Identities for Each Test Group

## 1. Why Shouldn't Every Test Run with One Vault Root Token?

In a Java application using **Spring Vault**, testing can cover reading KV secrets, creating fixture data, AppRole/Kubernetes authentication, renewing tokens or leases, Transit encryption, issuing PKI certificates, and verifying denied operations. An easy yet dangerous shortcut is running all tests with the root token on a Vault dev server or an administrative staging token.

If every test uses the same identity with `sudo`/`root` privileges, cases that should return `403 permission denied` will accidentally succeed. Buggy tests can delete another suite's data, alter roles, revoke leases, or leak credentials through logs. The result is **green tests that fail to prove production workload policies are right**.

The topic of this **Testing** chapter is **preparing isolated Vault policies and identities for each test group**. In the **SPRING_VAULT** module, you will apply permission boundaries to `VaultTemplate`/`VaultOperations`, workload authentication, and hands-on practices for KV, Transit, PKI, tokens/leases, error handling, and integration testing.

Lesson objectives:

1. Classify test suites and define a **principal** (token/workload identity) matching each test's responsibility.
2. Separate fixture administration permissions, application permissions, denied-access test permissions, and cleanup permissions.
3. Author ACL HCL policies with explicitly scoped KV v2, Transit, PKI, lease, and role paths.
4. Prepare auth roles and short-lived test credentials without distributing the root token.
5. Run Spring Vault tests with the appropriate group token and write meaningful positive/negative assertions.
6. Isolate parallel CI runs, revoke resources, and handle sensitive data safely.

**Principle:** If a test aims to prove the permissions of `orders-service`, Vault calls inside assertions must run under an **identity equivalent to `orders-service`**, not an administrative identity that bypasses ACLs.

## 2. Which Test Groups Need Which Identities?

You do not necessarily need a separate token per JUnit method; a practical granularity is **by permission group/workload type and by test run**.

| Group | Goal | Recommended Vault Identity | Required Permissions |
| --- | --- | --- | --- |
| Mock-based unit tests | Verify mapping and exception handling in Java. | **None** (no Vault token needed). | No connection to real Vault. |
| Bootstrap/infrastructure setup | Create mounts, auth methods, roles, and policies in an isolated Vault. | Bootstrap admin used only during setup. | Scoped admin permissions in the test environment; never passed to application tests. |
| Fixture writer | Create/update KV test data for read cases. | `it-orders-fixture`. | `create/update` on the exact fixture prefix. |
| Application read test | Verify application reads the right KV keys. | `it-orders-reader`. | `read` on the assigned test data prefix. |
| Negative authorization test | Confirm missing read/write/other secret permissions. | `it-orders-negative`. | No sensitive permissions, or explicit `deny` on tested paths. |
| Transit test | Encrypt-only or encrypt/decrypt round-trip. | `it-transit-encrypt`, `it-transit-crypt`. | Only `update` on the required encrypt/decrypt endpoints. |
| PKI test | Issue/sign certificates on allowed role and reject other roles. | `it-pki-issuer`, `it-pki-denied`. | `update` on one allowed test role. |
| Dynamic secrets/token lifecycle | Read credentials/leases, renew/revoke when authorized. | `it-db-reader`, `it-lease-operator`. | Exact endpoints and capabilities required by the test case. |
| Cleanup | Clean up data, roles/keys/leases created during the run. | `it-cleanup` or dedicated bootstrap job. | Only resources scoped to the run; no permission to alter other environments. |

Do not use a single `it-all-tests` identity with read/write access across every mount for all suites. Likewise, do not hand a bootstrap token to the Spring application context and expect negative tests to fail properly.

A useful rule is **separating the path that creates test data from the path where the application consumes data**. The fixture writer has permission to write test secrets; the application only reads. Access denial must be tested using an identity that genuinely lacks that permission.

## 3. Environment Boundaries: Isolated Vault, Namespaces, and Run Prefixes

~~~text
CI / Local Test Runner
│
├── Bootstrap job (test-only admin, short-lived)
│     ├── Mount KV v2 / Transit / PKI / DB in test Vault
│     ├── Create policies and auth roles for each suite
│     └── Seed fixtures, deliver suite credentials over a protected channel
│
├── Suite A: KV reader          → reader token, read-only
├── Suite B: KV negative        → denied token
├── Suite C: Transit encrypt    → encrypt-only token
├── Suite D: PKI issue          → token limited to test role
└── Cleanup job                → cleanup token, deletes run scope
~~~

Prefer an **isolated Vault test server per pipeline** (e.g., an ephemeral container) when testing engine enablement, creating test CAs, or revoking leases. Never run tests with side effects against production or shared staging Vault.

If using a shared test Vault:

- Use environment-specific mount/role names and prefixes: `secret/ci/<run-id>/...`, `transit-ci/`, `pki-ci/`, or isolated test mounts.
- Generate a fresh `run-id` from a trusted orchestrator (e.g., job execution ID + nonce), used only within controlled paths; never accept arbitrary values from untrusted PRs as policy paths.
- Bind a **policy restricted to the exact `run-id`** to test tokens; never use wildcard policies spanning all runs.
- With Vault Enterprise, you can add dedicated namespaces if the organization has the feature and permissions to create namespaces; **Community does not have Enterprise namespaces**, so use appropriate mount/path isolation.
- Each run is responsible for cleaning up created secrets/leases/tokens, with backup cleanup for canceled jobs.

**Do not treat prefixes as boundaries if ACLs still allow accessing another run's prefix.** Verify with cross-run negative tests rather than merely naming directories differently.

## 4. HCL Policy Examples for KV v2 Groups

Assume the test Vault has KV v2 mounted at `secret/` and the current run has ID `run-7fd3`. Configuration data read by `orders` lives at the logical path:

~~~text
ci/run-7fd3/orders/config
~~~

The KV v2 HTTP path is `secret/data/ci/run-7fd3/orders/config`, while listing/metadata uses `secret/metadata/...`. Policies must specify the **actual API path**, not just the logical path passed to `kv.get`.

### 4.1. Reader: read only the current run's fixtures

~~~hcl
# it-orders-reader.hcl
path "secret/data/ci/run-7fd3/orders/*" {
  capabilities = ["read"]
}
~~~

If the reader needs only one exact key, narrow it further:

~~~hcl
path "secret/data/ci/run-7fd3/orders/config" {
  capabilities = ["read"]
}
~~~

In subsequent examples, assume the single-key read policy for `config` is used. This token cannot write/delete data or read `ci/run-another/...`.

**Note:** The `list` capability on `secret/metadata/...` can reveal **key names** even if the user lacks permission to read values. Grant it only when the test genuinely needs listing; do not grant `list` by default.

### 4.2. Fixture writer: write only the run's data

~~~hcl
# it-orders-fixture.hcl
path "secret/data/ci/run-7fd3/orders/*" {
  capabilities = ["create", "update", "read"]
}
~~~

The writer cannot configure `sys/mounts`, create policies, issue tokens for other services, or read production data. In a pipeline, a bootstrap job can run commands to seed fixtures before starting application tests; the runtime test does not receive the writer token.

### 4.3. Negative identity: assert missing permissions

~~~hcl
# it-orders-negative.hcl
path "secret/data/ci/run-7fd3/orders/*" {
  capabilities = ["deny"]
}
~~~

A token with no policy granting access on the test path can also serve negative tests; an explicit `deny` policy here expresses intent clearly. `deny` takes precedence over other capabilities on the matching path. However, inspect **all policies attached to the token**: if a test only checks one path while the token still holds broad permissions elsewhere, overall authorization is not safe.

### 4.4. Cleanup: separate data-destruction permissions

In KV v2, deleting a version and deleting metadata mean different things. A dedicated cleanup job can be granted `delete` on the metadata path under the run prefix:

~~~hcl
# it-orders-cleanup.hcl
path "secret/metadata/ci/run-7fd3/orders/*" {
  capabilities = ["delete", "list", "read"]
}

path "secret/metadata/ci/run-7fd3/orders" {
  capabilities = ["list"]
}
~~~

Deleting metadata in KV v2 **permanently destroys all versions and metadata of the key**, unlike soft-deleting a single version. Only use this on an isolated test run after validating the real run prefix. Cleanup tokens must not have permission to delete metadata from other runs.

### 4.5. Why not use one policy for both reader and writer?

If the reader has `create/update` "for convenience when seeding data before tests", tests will miss over-privileged production configurations. In a clean model, data is written by a bootstrap/fixture identity, then read by the application with a read-only token. Negative tests use another identity to verify denial behavior.

## 5. Extending to Transit, PKI, and Dynamic Secrets

Enable these engines only in a controlled test Vault. Creating Transit keys, CA issuers, or DB roles typically requires admin setup; runtime tests only exercise the prepared endpoints.

### 5.1. Transit: testing encrypt permissions separately from decrypt

~~~hcl
# it-transit-encrypt.hcl
path "transit-ci/encrypt/ci-orders-key" {
  capabilities = ["update"]
}
~~~

This token has no access to `transit-ci/decrypt/ci-orders-key`. Another suite requiring an encrypt-decrypt round-trip can receive:

~~~hcl
# it-transit-crypt.hcl
path "transit-ci/encrypt/ci-orders-key" {
  capabilities = ["update"]
}

path "transit-ci/decrypt/ci-orders-key" {
  capabilities = ["update"]
}
~~~

Encrypt and decrypt in Transit are POST operations, so they use the `update` capability. Tests verify an encrypt-only token cannot decrypt. Do not grant `transit-ci/keys/*` or key export/backup permissions to application tests.

### 5.2. PKI: issuing certificates on a dedicated role

~~~hcl
# it-pki-issuer.hcl
path "pki-ci/issue/ci-client" {
  capabilities = ["update"]
}
~~~

The CA/issuer and `ci-client` role are created during **test environment setup**; the role constrains SANs, TTL, and key usage. Tests issue certificates with this token, then attempt to call `pki-ci/issue/ci-admin` (not granted) to confirm rejection. Never create test root CAs on a production mount.

If tests sign CSRs, use `pki-ci/sign/ci-client` and the corresponding `update` policy rather than substituting `issue` permissions arbitrarily. When testing rotation/CAs, use a separate ephemeral environment because those operations affect the entire issuer/trust chain.

### 5.3. Dynamic database credentials

~~~hcl
# it-db-reader.hcl
path "database-ci/creds/ci-readonly" {
  capabilities = ["read"]
}
~~~

Calling `GET database-ci/creds/ci-readonly` **creates new credentials and a lease**, even though the HTTP method is GET. Thus the capability is `read`, yet every test run allocates resources requiring revocation/cleanup. Never use this endpoint as a liveness probe and never reuse production databases.

Renewal/revocation tests require permissions on the corresponding system endpoints per your requirements and Vault version; do not grant wildcard `sys/leases/*` to the entire reader group if you only need credential issuance tests. Separate an `it-lease-operator` identity for lease-control cases, verifying both permissions and real backend enforcement.

### 5.4. Token authentication and self endpoints

When testing `auth/token/lookup-self`, `auth/token/renew-self`, or `sys/capabilities-self`, verify the corresponding `read` or `update` permissions against the token's policies (including the `default` policy). Merely observing that a token is valid or self-lookup succeeds **does not imply** the token can read business secrets. Never grant `auth/token/create` or unnecessary token-management privileges to application tests.

## 6. Creating Isolated Policies and AppRoles for Test Suites

The commands below run strictly via the bootstrap identity in an **isolated development/test Vault**. The HCL snippets above represent policies managed by the test/IaC team; runtime workers never modify policies themselves.

### 6.1. Bootstrapping policies

~~~bash
# Executed against test Vault authenticated as bootstrap admin.
vault policy write it-orders-reader it-orders-reader.hcl
vault policy write it-orders-fixture it-orders-fixture.hcl
vault policy write it-orders-negative it-orders-negative.hcl
vault policy write it-transit-encrypt it-transit-encrypt.hcl
vault policy write it-pki-issuer it-pki-issuer.hcl
~~~

In an isolated lab, HCL files can be generated from declared definitions; when running multiple suites in parallel, **policy/role names must also include the `run-id`** so run B does not overwrite run A's policies. Names like `it-orders-reader` in the examples are kept simple for readability.

### 6.2. AppRole with per-suite permissions and TTLs

~~~bash
# Enable test auth mount if not already enabled.
vault auth enable -path=approle-ci approle

# Grant only the reader policy; both SecretID and token are short-lived.
vault write auth/approle-ci/role/it-orders-reader \
  token_policies="it-orders-reader" \
  token_ttl="15m" \
  token_max_ttl="30m" \
  secret_id_ttl="5m" \
  secret_id_num_uses=1

vault write auth/approle-ci/role/it-orders-negative \
  token_policies="it-orders-negative" \
  token_ttl="15m" \
  token_max_ttl="30m" \
  secret_id_ttl="5m" \
  secret_id_num_uses=1
~~~

Replace `it-orders-reader` with a name containing `run-id` when running parallel CI jobs on a shared Vault. The AppRole role determines which policies are attached to the token at login; **policies do not automatically apply to all tokens sharing a service name**.

Use a responsible bootstrap procedure to fetch the RoleID and issue a SecretID, for example:

~~~bash
# RoleID can be distributed through a controlled configuration channel.
vault read -field=role_id auth/approle-ci/role/it-orders-reader/role-id

# SecretID is returned via response wrapping with a 120-second TTL.
vault write -wrap-ttl=120s -f \
  auth/approle-ci/role/it-orders-reader/secret-id
~~~

The pipeline only passes the **wrapping token**, without printing the raw SecretID to console/logs. The workload receives that token, verifies `creation_path`, and unwraps it once before AppRole login. A wrapping token is also a bearer credential that must be protected. RoleID, SecretID, and Vault tokens **must never be committed** to the repository or included in test reports.

Real environments may use Kubernetes auth or CI JWT/OIDC instead of AppRole. When CI supports identity federation, prefer short-lived tokens issued by Vault from trusted claims rather than storing long-lived SecretIDs. Bind JWT roles tightly to audience, repository/project, branch/ref, environment, and job identity; exact claim names depend on the OIDC provider. **Never allow untrusted pull requests to obtain administrative tokens** simply because they run in CI.

### 6.3. TokenAuthentication in integration tests

In local integration tests or ephemeral Vault instances, bootstrap can issue a dedicated **short-lived test token** and pass it to the test process over a protected channel. With Spring Vault, `TokenAuthentication` is suited for testing *authorization* of a specific token. To test the AppRole/Kubernetes authentication mechanism itself, use real `AppRoleAuthentication` or `KubernetesAuthentication`—never substitute `TokenAuthentication` and call it an authentication test.

Ensure each test suite receives a token issued with **the exact policy under test**, never mixed with the bootstrap token.

## 7. Spring Vault: Each Suite Uses Its Own VaultOperations

A test verifying a reader token must use a `VaultTemplate` built with the **reader identity's** client authentication. Illustrative JUnit 5 example:

~~~java
import java.net.URI;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.authentication.VaultToken;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

import static org.junit.jupiter.api.Assertions.*;

class KvReaderAuthorizationIT {

    private VaultTemplate readerTemplate() {
        // Test harness supplies a dedicated token via a secure channel.
        // Never use the root/admin token reserved for bootstrap.
        String token = System.getenv("IT_KV_READER_TOKEN");
        if (token == null || token.isBlank()) {
            throw new IllegalStateException(
                    "Missing reader token for integration test");
        }

        String vaultUri = System.getenv("IT_VAULT_URI");
        if (vaultUri == null || vaultUri.isBlank()) {
            throw new IllegalStateException("Missing Vault test URI");
        }

        VaultEndpoint endpoint = VaultEndpoint.from(
                URI.create(vaultUri));

        return new VaultTemplate(
                endpoint,
                new TokenAuthentication(VaultToken.of(token)));
    }

    @Test
    void readerCanReadOnlyItsFixture() {
        VaultTemplate vault = readerTemplate();
        VaultKeyValueOperations kv = vault.opsForKeyValue(
                "secret", KeyValueBackend.KV_2);

        VaultResponse response =
                kv.get("ci/run-7fd3/orders/config");

        assertNotNull(response);
        Map<String, Object> data = response.getData();
        assertNotNull(data);
        assertEquals("staging-test", data.get("environment"));
    }
}
~~~

The environment variables here illustrate the contract between test harness and test process and are **not** fixed requirements of Spring Vault. Test secrets should be **non-sensitive dummy values**. For TLS-enabled test Vaults, the Java client must be configured with the proper CA truststore and hostname. Never downgrade TLS validation simply because tests run in CI.

**Important for `VaultTemplate`:** do not create one singleton bean using a bootstrap token and share it across all JUnit tests. When a `@SpringBootTest` uses Spring Cloud Vault auto-configuration, verify which `VaultOperations` instance is injected and which credentials it holds; never assume overriding one property swaps authentication on already-constructed beans.

### 7.1. Negative test proving the reader cannot write

A flawed test often asserts "cannot write a non-existent secret". That easily confuses `404` and `403`, leading to inaccurate conclusions about permissions. First create an existing fixture using the writer, then use the **reader token** to attempt an unauthorized operation on the exact path.

~~~java
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.vault.VaultException;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;

import static org.junit.jupiter.api.Assertions.assertThrows;

class KvNegativeAuthorizationIT {

    // Provided by the test harness using the reader identity.
    private VaultTemplate readerTemplate() {
        throw new UnsupportedOperationException("Test harness wiring");
    }

    @Test
    void readerCannotOverwriteFixture() {
        VaultTemplate reader = readerTemplate();

        assertThrows(VaultException.class, () ->
                reader.opsForKeyValue("secret", KeyValueBackend.KV_2)
                        .put("ci/run-7fd3/orders/config",
                             Map.of("environment", "should-not-write")));
    }
}
~~~

This snippet **illustrates the assertion only** and is not a standalone runnable class because token wiring is left as a placeholder. In a real integration suite, use a reader-token helper like the previous example and verify the error is **permission denied**, not just any `VaultException` from network/mount/schema issues; inspect the Vault HTTP status/exception matching your client version. After the denied request, read again with the reader to confirm the fixture was not modified.

Authorization testing must distinguish:

- **Positive:** required permissions genuinely work with the target identity.
- **Negative:** disallowed permissions are genuinely denied with the target identity.
- **Cross-run:** run A's reader cannot read/write run B's data.
- **Side effect:** a denied request does not alter secrets/leases/keys/certificates.

Do not use `assertThrows(Exception.class, ...)` that lets tests pass while Vault is down.

## 8. Avoiding Shared Identities Across Parallel Tests

Hard-to-reproduce failures occur when multiple suites run concurrently:

- Suite A rotates a Transit key while Suite B is decrypting.
- Suite A deletes KV metadata belonging to Suite B because they share a path.
- Suite A's cleanup revokes a token that Suite B is still using.
- One JUnit test mutates a process-wide `VAULT_TOKEN` and another test picks it up by mistake.
- `@DirtiesContext` or Spring context caching retains the previous suite's `VaultOperations`.
- TTL/lease tests share an AppRole with `secret_id_num_uses=1`, causing one suite to consume another suite's SecretID.

Solutions:

1. Generate a distinct `run-id` and restrict paths strictly to policy-allowed prefixes.
2. Create dedicated tokens/roles per suite or parallel execution scope when needed.
3. Use dedicated mounts for tests that mutate CA state, key rotation, or engine configuration.
4. Never mutate JVM-global environment variables or static fields between parallel tests.
5. In Spring, use distinct test configurations/beans or separate application contexts when auth/endpoints differ; only reuse contexts when identity and configuration are truly identical.
6. Never share a single-use SecretID across multiple instances; issue separate SecretIDs or use per-pod workload auth.
7. Cleanup may only touch resources created by its own run; verify safe prefixes before deleting.

**Test isolation is not merely data isolation.** If all suites share one token, one test can invalidate credentials for another even if data directories are separated.

## 9. Testing Workload Authentication Instead of Only ACLs

`TokenAuthentication` is a good tool when you only want to verify permissions. However, when testing **Kubernetes/AppRole/JWT authentication**, tests must actually perform login through that auth method, using a distinct role for each workload type.

| Group | What to Verify |
| --- | --- |
| AppRole positive | Valid RoleID + unexpired/unused SecretID → token carries expected policies. |
| AppRole negative | Wrong/expired/exhausted SecretID → login rejected. |
| Kubernetes auth | ServiceAccount/namespace/audience bound accurately; tokens from other service accounts cannot assume the same role. |
| CI JWT/OIDC | Audience, issuer, bound claims, branch/environment, and expiration enforced; untrusted PRs never receive privileged tokens. |
| Token lifecycle | TTL/max TTL/renewability/re-login follow the auth method; no admin tokens issued outside policy. |

For example, AppRole role `it-orders-reader` with `secret_id_num_uses=1` allows only one login per SecretID; that limit governs the **SecretID**, not the KV `read` API permission of the resulting token. The token used for KV API calls has its own TTL. If two tests must log in concurrently, issue two separate SecretIDs rather than raising usage limits unconditionally.

In Vault Enterprise, each namespace has its own auth mounts and policies; requests require the appropriate namespace. A test simulating a wrong namespace must never run with a root-namespace token and be treated as representative of a real workload.

## 10. Combining Policy Tests with Engine Contracts

Test **real API paths** and engine side effects, not just role/policy names.

| Engine | Positive Test | Negative Test | Cleanup Required |
| --- | --- | --- | --- |
| KV v2 | Reader reads `secret/data/ci/run-7fd3/orders/config`. | Reader cannot write `data/` or list `metadata/` unless granted. | Clean up key metadata/versions belonging to the run. |
| Transit | Encrypt-only token calls `transit-ci/encrypt/ci-orders-key`. | Encrypt-only cannot decrypt or export key. | Test key in ephemeral mount; delete/rotate via dedicated admin test when appropriate. |
| PKI | Issuer token calls `pki-ci/issue/ci-client` with allowed SAN. | Cannot issue for another role or disallowed SAN. | Track serials/revoke if needed and destroy test CA. |
| Database dynamic | Reader calls `database-ci/creds/ci-readonly`, credentials work. | Token lacking `read` cannot generate credentials. | Revoke leases/DB accounts, clean up test role. |
| Token/lease | Auth token carries right policy; renews self when allowed. | Token cannot create/manage other policies/secrets. | Revoke tokens and leases tied to run; handle intentional orphans. |
| Wrong namespace KV/Transit/PKI | Only tokens matching namespace/path succeed. | Identities from other namespaces cannot reach resource. | Clean up within the exact namespace. |

With `GET database-ci/creds/...`, the HTTP method is GET yet it **has the side effect of creating dynamic credentials**, so never use it as a continuous health probe. Similarly, PKI `issue` creates certificates/keypairs; do not invoke it in every test's `beforeEach` unless the test actually needs one.

A negative test for "policy lacks permission" differs from "role has permission but request violates constraints":

- ACL: token lacks `update` on `pki-ci/issue/ci-client` → rejected before or during authorization.
- Role constraint: token has `update` but requests a SAN outside allowed domains → rejected by the Vault PKI role.

Both need separate tests; do not collapse `403`, `400`, and `404` status codes into the same conclusion.

## 11. Multi-Stage CI Workflow Without Distributing Admin Tokens

~~~mermaid
sequenceDiagram
    autonumber
    participant B as Bootstrap job
    participant V as Test Vault
    participant F as Fixture writer
    participant R as Reader suite
    participant N as Negative suite
    participant C as Cleanup job
    B->>V: Setup mounts, policies, roles for run-id
    B->>F: Deliver short-lived fixture credentials
    F->>V: Write KV test fixtures
    B->>R: Deliver reader token/role credentials
    B->>N: Deliver denied token
    R->>V: Read KV / perform allowed operations
    N->>V: Attempt read/write on forbidden path
    V-->>N: Permission denied
    R-->>B: Test results without secrets
    N-->>B: Test results without secrets
    B->>C: Request cleanup for exact run-id
    C->>V: Revoke tokens/leases and delete test data
~~~

Operations teams should separate execution environments and secret scopes between bootstrap and application tests. A pipeline job with permission to create tokens should not pass an environment holding an admin token down to test runners for convenience.

An implementation flow:

1. **Bootstrap** (authorized to administer test Vault): creates mounts if needed, HCL policies, AppRole/JWT roles, data, and suite identities.
2. **Fixture**: writes test data using the writer identity, then revokes the writer token.
3. **Run**: each suite uses its own credentials, executing positive/negative cases per its permissions.
4. **Report**: outputs assertion results, latency, HTTP error categories, and environment versions; attaches no tokens/keys/passwords.
5. **Cleanup**: revokes leases/tokens and deletes test secrets/policies/roles/mounts in scope after suites finish, even if the pipeline fails.
6. **Audit**: stores safe audit metadata to verify which principal called which path; do not rely on a token's display name as proof if the token was shared.

Tests running from untrusted forks/PRs should use a completely isolated Vault or credentials with zero access to internal resources. JWT/OIDC roles must tightly bind claims and branches, especially for workflows with deployment privileges.

### 11.1. Never store test credentials in logs and artifacts

Values to mask: `VAULT_TOKEN`, SecretID, JWT assertions, wrapping tokens, database passwords, PKI private keys, Transit plaintext, and any JSON response containing credentials. Do not enable full HTTP wire logging on Vault endpoints.

When verifying policies, log **policy names**, logical `run-id`, capability outcomes, and status codes; never log tokens. Keep this discipline even in isolated test environments so habits do not accidentally leak secrets when working with staging/production.

## 12. Pre-Test Capability Checks: Helpful Yet Insufficient

You can run Vault CLI with the suite's exact identity:

~~~bash
# VAULT_TOKEN must be the test's reader token, not the bootstrap token.
vault token capabilities secret/data/ci/run-7fd3/orders/config

# Check a path that must be denied.
vault token capabilities secret/data/ci/run-other/orders/config

# For Transit encrypt-only:
vault token capabilities transit-ci/encrypt/ci-orders-key
vault token capabilities transit-ci/decrypt/ci-orders-key
~~~

If a command runs under an admin token, capability results describe the admin, not the reader. Run using the suite's actual credentials or call `sys/capabilities-self` from that exact session.

**Capability checks do not replace integration tests:** `read` on a path does not prove the secret exists, `update` on `pki/issue` does not prove the PKI role permits a specific SAN, and a plugin may not even be mounted even when a policy grants access. After capability checks, run the appropriate positive and negative operations.

Do not grant `sys/mounts` read access across every suite. Inventory is managed by bootstrap or dedicated admin tests; runtime tests need only business endpoints.

## 13. Cleaning Up Resources and Revoking Identities After Tests

Cleanup is part of test security, not an optional chore.

- Revoke short-lived tokens/credentials when tests finish; if a token already expired, explicit revocation may be unnecessary, though auxiliary credentials still need tracking.
- For dynamic DB credentials, record lease metadata and revoke/clean up via backend mechanisms; verify test DB accounts are disabled.
- For KV v2, distinguish soft-deleting individual versions from permanently deleting metadata; only delete the current run's prefix.
- For PKI, track test serials/CAs/roles without touching staging/production CAs. Issued certificates may remain valid until expiration even if the role is deleted; test revocation as needed.
- For Transit, keys generally cannot be deleted unless deletion is explicitly enabled; do not enable deletion globally just for cleanup. Use an ephemeral mount and remove the mount via admin in the test environment.
- For auth roles/policies, never delete a role used by another active run; include `run-id` in names.
- Design a finalizer/TTL cleanup job to reclaim resources if CI is killed before normal cleanup runs.

If you choose **one dedicated Vault dev container per job**, cleanup can simply destroy the entire container and test data when tests finish. Only rely on that when the environment is genuinely ephemeral and stores no production state/secrets.

## 14. Recommended Authorization Test Suite

| Test ID | Identity | Endpoint / Behavior | Expectation |
| --- | --- | --- | --- |
| KV-01 | Reader | `read secret/data/ci/run-7fd3/orders/config` | Succeeds; fixture data accurate. |
| KV-02 | Reader | `write` same path | Denied due to missing create/update; data unchanged. |
| KV-03 | Negative | `read` same path where fixture exists | Denied; no content leaked. |
| KV-04 | Run A reader | `read` run B's path | Denied by policy, not merely missing key. |
| KV-05 | Fixture writer | Write fixture under run prefix | Succeeds; cannot write outside run prefix. |
| TRANSIT-01 | Encrypt-only | Encrypt with key `ci-orders-key` | Succeeds; properly formatted ciphertext. |
| TRANSIT-02 | Encrypt-only | Decrypt prepared ciphertext | Denied due to missing decrypt permission. |
| PKI-01 | Issuer | Issue certificate with role `ci-client`, valid SAN | Succeeds; valid certificate chain. |
| PKI-02 | Issuer | Issue with role `ci-admin` | Denied due to missing permission on other role. |
| PKI-03 | Issuer | Issue `ci-client` with disallowed SAN | Rejected by role validation. |
| DB-01 | DB reader | Issue dynamic credentials via role `ci-readonly` | Succeeds; lease and DB permissions accurate. |
| DB-02 | DB denied | Issue credentials via same role | Denied; no new account created. |
| AUTH-01 | AppRole reader | Valid RoleID + SecretID | Receives short-TTL token with only required policies. |
| AUTH-02 | AppRole reader | Exhausted/expired SecretID | Login rejected. |
| CLEAN-01 | Cleanup | Clean up exact run A prefix | Succeeds; run B unaffected. |

**Reliability of negative tests:** ensure test setup succeeded (engine/role/fixture exist). If calling the wrong path or the backend is down, a `VaultException` does not prove authorization works. Verify status/error category and side effects using the test application itself.

## 15. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Every suite uses the root token. | Authorization tests falsely pass; tests can mutate global config. | Dedicated bootstrap admin; least-privilege suite tokens at runtime. |
| Fixture writer and reader share a token. | Cannot test that the reader lacks write permissions. | Separate writer and reader roles/tokens. |
| Negative test asserts any exception. | Network errors/404s also make the test "pass". | Verify permission denied and that the resource exists. |
| Sharing a single-use SecretID across parallel tests. | Login tests collide, causing flaky results. | Issue per-session SecretIDs or use proper workload auth. |
| Policy paths use logical KV v2 paths missing `data/`. | Data exists yet ACLs fail to match endpoints. | Author policies against real HTTP API paths. |
| Wildcard policy across all `secret/*`. | One suite reads another suite's data. | Restrict to exact paths/run prefixes; test cross-run access. |
| Reusing `VaultTemplate` from Spring context with admin token. | Does not reflect real workload identity. | Inject/configure test clients per group role. |
| Skipping cleanup after test failures. | Accumulated tokens, leases, certificates, DB accounts. | Finalizers, TTLs, ephemeral containers. |
| Untrusted PR CI runner receives staging credentials. | PR code can extract secrets outside test scope. | JWT/OIDC bound claims; isolate untrusted environments. |
| Calling database/PKI issue in liveness probes. | Allocates unintended resources repeatedly. | Only test side-effecting endpoints in suites managing cleanup. |

## 16. Comprehensive Exercise

An `orders-service` project uses KV v2 for configuration, Transit to encrypt sensitive data, and PKI to issue client certificates. You need to prepare three test groups: **reader**, **security negative**, and **PKI/Transit integration**.

Design them in order:

1. Start an isolated test Vault, enabling `secret/` KV v2, `transit-ci/`, and `pki-ci/`.
2. Create run-id `run-7fd3`, the HCL policies introduced above, and dedicated auth roles.
3. Have the bootstrap writer identity write `ci/run-7fd3/orders/config` with dummy values, then revoke the writer token.
4. Reader test uses a token with only `read`, calls `VaultTemplate`/`opsForKeyValue`, and reads successfully.
5. Negative test uses the deny token, verifying it cannot read the same **existing** fixture; reader also cannot write.
6. Encrypt-only test encrypts successfully but cannot decrypt; does not request Transit key export permissions.
7. PKI issuer test issues only for role `ci-client` with valid SANs, failing on other roles or policy-violating SANs.
8. Verify cross-run access is rejected: run A cannot see run B's data.
9. Clean up tokens, leases, KV metadata, and PKI/Transit resources in test Vault without accidentally deleting another run.
10. Output a test report listing role/policy names, run-id, and results; redact tokens/SecretIDs/private keys.

Acceptance criteria:

| Requirement | Passing Evidence |
| --- | --- |
| Identity separation | Each suite obtains tokens from the auth role/policy matching its responsibility. |
| Least privilege | Allowed operations succeed and over-privileged operations are denied. |
| Run isolation | Run A's token cannot read, modify, or delete run B's data. |
| Engine contracts | KV/Transit/PKI return accurate responses using real tokens. |
| CI safety | Bootstrap/admin tokens never enter workload test runners. |
| Cleanup | No secrets/tokens/leases remain outside controlled debugging scope. |
| No data leaks | Test reports, logs, traces, and metrics contain no plaintext credentials. |

## 17. Self-Assessment Questions

1. Why do mock-based unit tests need no Vault token, while integration tests require isolated identities?
2. If a reader test uses the root token, which ACL assertions lose their value?
3. On a KV v2 mount `secret/`, how does logical path `ci/run-7fd3/orders/config` differ from the ACL path?
4. Why does a fixture writer need different permissions from a reader, and why does cleanup need permissions distinct from both?
5. Should an `it-transit-encrypt` token be allowed to decrypt? Which capability is used for encrypt?
6. Why are a PKI test with a disallowed SAN and a test missing the `issue` ACL two distinct failure cases?
7. Since `GET database-ci/creds/...` has side effects, why shouldn't it be used as a health probe?
8. How do you use AppRole SecretIDs with `secret_id_num_uses=1` across multiple parallel suites?
9. When should you choose an ephemeral Vault versus Enterprise namespaces or run prefixes?
10. Why must a permission-denied test verify both that the fixture exists and that the error is permission denied?
11. Can `TokenAuthentication` verify real Kubernetes/AppRole Vault auth methods?
12. How do you prevent untrusted PRs from reaching root/admin credentials in CI?
13. Which resources must be revoked/deleted after testing dynamic secrets, PKI, or Transit?
14. What should a PASS report record to prove each test used the right workload identity?

## References

- [Spring Vault — Introduction to VaultTemplate](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html)
- [Spring Vault — VaultTemplate Java API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultTemplate.html)
- [Spring Vault — Authentication](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
- [Spring Vault — Testing / Testcontainers reference](https://docs.spring.io/spring-vault/reference/)
- [Spring Vault — KV Secrets Engine](https://docs.spring.io/spring-vault/reference/vault/vault-secret-engines.html)
- [HashiCorp Vault — ACL policies, capabilities, and deny](https://developer.hashicorp.com/vault/docs/concepts/policies)
- [HashiCorp Vault — AppRole auth method](https://developer.hashicorp.com/vault/docs/auth/approle)
- [HashiCorp Vault — AppRole API, TTL, and SecretID usage](https://developer.hashicorp.com/vault/api-docs/auth/approle)
- [HashiCorp Vault — KV v2 API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2)
- [HashiCorp Vault — Token Capabilities](https://developer.hashicorp.com/vault/docs/commands/token/capabilities)
- [HashiCorp Vault — Response Wrapping](https://developer.hashicorp.com/vault/docs/concepts/response-wrapping)
- [HashiCorp Vault — Kubernetes Auth](https://developer.hashicorp.com/vault/docs/auth/kubernetes)
- [HashiCorp Vault — JWT/OIDC Auth](https://developer.hashicorp.com/vault/docs/auth/jwt)
