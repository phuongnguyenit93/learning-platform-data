# Reconciling Policies with Additional Endpoints Called by Upgraded Clients

## 1. Context: Code Worked Before the Upgrade, Now Returns 403

In **SPRING_VAULT**, a Java application connects to HashiCorp Vault via `VaultTemplate`, `ReactiveVaultTemplate`, or specialized APIs to read KV secrets, authenticate workloads, manage tokens/leases, and call Transit encryption and PKI. When upgrading Spring Vault, Spring Cloud Vault, Spring Boot, or refactoring business flows, **the actual set of endpoints called by the client can change**. A policy that sufficed earlier may no longer cover the new operations.

For example, an application previously ran smoothly with:

```text
GET /v1/kv/data/orders/config
```

Workload policy:

```hcl
path "kv/data/orders/config" {
  capabilities = ["read"]
}
```

After an upgrade or refactor, a new feature adds **key listing** in KV v2:

```text
LIST /v1/kv/metadata/orders
```

The secret GET request still succeeds, yet LIST returns 403 because `read` on `kv/data/orders/config` **does not grant** `list` on `kv/metadata/orders`.

**Core point:** do not assume “the upgrade broke Vault permissions” or “just add `sys/*`”. Identify *which new requests actually appear*, *which Vault paths ACL checks*, *which capabilities the endpoint requires*, and *which policies bind to the token*.

This lesson belongs to the **Upgrade and Compatibility** chapter. Its goal is to establish a repeatable workflow to reconcile **pre- and post-upgrade client API call contracts** against least-privilege ACLs, backed by negative testing, operational observability, and a rollback plan.

## 2. What Changes Can Introduce New Endpoints?

Not every library upgrade automatically sends extra HTTP requests. New calls can originate from **configured behaviors**, **changed API usage**, or **server/client versions**:

| Source of Change | Example | Impact to Verify |
| --- | --- | --- |
| Switching raw KV API to specialized KV API | `VaultTemplate.read(...)` → `opsForKeyValue(...)` | KV v1/v2 paths, metadata, data, potential mount discovery |
| New business behavior | From reading one secret to listing keys or reading version metadata | Requires `list` or `read` on a different branch |
| Adding session mechanisms | Enabling token/lease management, renew, or lookup via config | May call additional token/lease endpoints |
| Changing auth method or auth mount | From static token to Kubernetes/AppRole | Introduces `auth/<mount>/login` requests and role constraints |
| Upgrading or reconfiguring Spring Cloud Vault | Changing property-source loading or context profiles | May read extra secret paths during bootstrap |
| Adding Transit/PKI | Encrypt, decrypt, sign, issue, revoke | Dedicated endpoints, often with side effects |
| Adding health/diagnostics | Checking Vault, mounts, or token metadata | Can emit system requests absent in legacy flows |
| Changing Vault namespace or mount name | Environment switch or Enterprise partitioning | Same relative path yet different ACL and data scope |

**Do not guess endpoints from method names or version numbers.** Spring Vault and the Vault CLI may call APIs differently; real applications also include custom clients, actuators, property-source loaders, or plugins. Capture the **observed request set** in both old and new versions under the same business scenario.

### 2.1. Separate Three Compatibility Layers

1. **Java API compatibility:** method signatures, data types, reactive/imperative models, dependency changes.
2. **Vault HTTP/API compatibility:** endpoints, methods, bodies/responses, KV version, server feature support.
3. **Security compatibility:** auth roles, token TTLs, namespaces, and Vault ACLs on the *logical paths* actually called.

Compiling unit tests only partially verifies layer (1). New requests can still hit 403 even when code compiles and the Vault server runs normally. To be sure, test (2) and (3).

## 3. Understanding How Vault Evaluates Permissions

Vault enforces **ACL capabilities by logical path**, not Java class names. In the REST URL `/v1/kv/data/orders/config`, the policy path is `kv/data/orders/config` — **without `/v1/`**.

| Capability | Basic Meaning | Important Notes |
| --- | --- | --- |
| `read` | Read values/configs | Usually associated with GET |
| `list` | List key/resource names | `LIST` is a distinct operation, not implied by `read` |
| `create` | Create new entries | Confirm against endpoint contract |
| `update` | Write/perform actions | Certain POST calls (signing certs, encrypting, renewing) require `update` |
| `patch` | Partial update where supported | Not supported on every endpoint/version |
| `delete` | Delete resources per API contract | Do not assume every “delete” action uses HTTP DELETE |
| `sudo` | Additional gate on root-protected endpoints | Does not replace the action capability itself |
| `deny` | Explicit denial | Overrides allow rules |

**The HTTP method is only an initial hint**: an HTTP POST can require `create` or `update` depending on the endpoint. Deleting a KV v2 version can be a POST to `kv/delete/...` requiring `update`, not `delete` on `kv/data/...`. Check the **Capabilities** section of the exact HTTP API endpoint for your running Vault version.

### 3.1. Mounts, Namespaces, and Wildcards

- Mount `kv/` differs from mount `secret/`. Changing mounts without updating policies leaves tokens without permissions on the new path.
- KV v2 uses `data/`, `metadata/`, `delete/`, `undelete/`, and `destroy/` branches depending on operation; KV v1 lacks that layout.
- Vault Enterprise namespaces scope tokens and policies. The same `kv/data/orders/config` path in two namespaces does not mean the same secret or same access.
- An ACL wildcard `*` does not automatically cover parent paths. For example, a policy granting `kv/metadata/orders/*` must be tested to confirm whether it matches a LIST request at `kv/metadata/orders` or `kv/metadata/orders/`.
- Never treat `GET /v1/sys/health` as proof that a token can read KV: the health endpoint has separate semantics and access rules.

When seeing 403, confirm the token is **actually valid** before concluding an ACL is missing. Vault returns 403 both for expired/revoked tokens and for valid tokens lacking a capability.

## 4. Building a Pre- and Post-Upgrade Endpoint Comparison Table

An **endpoint inventory** belongs in the upgrade dossier without storing secret values. Collect across every phase: bootstrap, login, secret reads, token refreshes, lease renewals, encryption, PKI, and health checks.

| Phase | Pre-Upgrade Client | Post-Upgrade Client | Conclusion |
| --- | --- | --- | --- |
| Bootstrap | GET `kv/data/orders/config` | Same GET | Existing `read` policy may remain sufficient |
| Load config list | Not called | LIST `kv/metadata/orders` | **Check `list` capability on metadata path** |
| Read version metadata | Not called | GET `kv/metadata/orders/config` | May require `read` on metadata path |
| Token | Uses workload-issued token | Adds renew/lookup per configuration | Verify endpoint, token role, and effective ACLs |
| Monitoring | Does not call Vault directly | Adds health or status probe | Separate public endpoints from privileged ones |

This table is an **illustrative scenario**, not a claim that Spring Vault always emits these exact requests on a given version bump. Actual endpoints must be verified through tests and traffic observation.

For each observed request, keep at minimum these fields:

```text
flow                : config-bootstrap
client_release      : candidate
logical_path_group  : kv/metadata/orders
operation           : LIST
caller_identity     : orders-service
vault_namespace     : app-team
required_capability : list
policy_decision     : denied
evidence            : filtered test + Vault audit
```

All values above are synthetic. Never insert real Vault tokens, Secret IDs, KV values, PKI/Transit bodies, or lease IDs into the table. Paths containing customer/tenant IDs should be **normalized** to avoid leaking information.

### 4.1. Where to Gather Evidence

1. **Source API inventory:** scan calls to `VaultTemplate.read/write`, `VaultKeyValueOperations`, Transit/PKI, reactive clients, and Spring Cloud Vault config. This only predicts candidates; actual requests still need measurement.
2. **HTTP client observations:** record method, grouped path, status, and client version while **never logging `X-Vault-Token` headers or bodies**. Pay special attention to bootstrap calls before HTTP endpoints open.
3. **Vault audit devices:** authorized operators inspect request paths, operations, namespaces, errors, and callers in audit logs per policy. Sensitive fields must remain protected by audit hashing and access controls.
4. **Integration tests:** run the same use-case suite for legacy and candidate releases against identical test Vaults to compare. Include negative permission tests, not just happy paths.

**Never enable raw wire logging or TRACE body dumps** solely to discover new endpoints; that can log credentials and secrets. If low-level logging is unavoidable in a lab, apply masking, limit duration, restrict read access, and purge logs right after investigation.

## 5. Common Mapping Matrix: Application Actions to Vault Policies

Examples assume the corresponding mount exists and the caller is authenticated. Replace mount names, paths, and engine versions to match your deployment.

| Business Action | Example Logical Path | Capability to Check |
| --- | --- | --- |
| Read KV v1 | `secret/orders/config` | `read` |
| Read KV v2 value | `kv/data/orders/config` | `read` |
| LIST KV v2 keys | `kv/metadata/orders` | `list` |
| Read KV v2 metadata/version | `kv/metadata/orders/config` | `read` |
| Write KV v2 | `kv/data/orders/config` | `create`/`update` depending on action |
| Soft-delete KV v2 version via version API | `kv/delete/orders/config` | Typically `update` |
| Permanently destroy KV v2 version | `kv/destroy/orders/config` | Typically `update`; irreversible impact |
| Fetch dynamic DB credentials | `database/creds/reporting` | `read` |
| Transit encrypt | `transit/encrypt/orders-key` | Typically `update` |
| Transit decrypt | `transit/decrypt/orders-key` | Typically `update`, granted separately from encrypt |
| Transit rotate key | `transit/keys/orders-key/rotate` | Typically `update`; key-admin privilege |
| PKI sign CSR | `pki/sign/web-server` | Typically `update` |
| PKI issue certificate | `pki/issue/web-server` | Typically `update`; evaluate private key handling |
| PKI revoke certificate | `pki/revoke` | Typically `update`; sensitive privilege |
| Lookup current token | `auth/token/lookup-self` | Per token API contract |
| Renew current token | `auth/token/renew-self` | Per token API contract and renewability |
| Renew dynamic lease | `sys/leases/renew` | Per lease API contract and allowed lease |
| Revoke dynamic lease | `sys/leases/revoke` | Per lease API contract; check side effects |
| List system mounts | `sys/mounts` | `read` and possibly `sudo` on root-protected endpoints |

**Never grant this entire matrix to a single token.** Each workload needs only the rows matching its actual behavior. Specifically, `Transit encrypt` does not imply `decrypt`; an app that only signs CSRs does not need `pki/issue` or `pki/revoke`; a secret-reading app does not need `sys/mounts`.

For **token/lease endpoints**, permission rules and behavior also depend on token type, caller privileges, session lifecycle, and Vault version. Verify against endpoint docs and test with a role-issued token. Never grant broad `sys/leases/*` just to make a single renewal call work.

## 6. Deep-Dive Scenario: Adding KV v2 LIST After Refactoring

### 6.1. Legacy Version Reading a Single Key

In the existing application:

```java
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

public class OrdersSecretsV1 {
    private final VaultTemplate vault;

    public OrdersSecretsV1(VaultTemplate vault) {
        this.vault = vault;
    }

    public VaultResponse readConfig() {
        return vault.read("kv/data/orders/config");
    }
}
```

Minimal sufficient policy:

```hcl
path "kv/data/orders/config" {
  capabilities = ["read"]
}
```

### 6.2. New Version Using Specialized KV API and Adding LIST

Java 17+ example:

```java
import java.util.List;

import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

public class OrdersSecretsV2 {
    private final VaultKeyValueOperations kv;

    public OrdersSecretsV2(VaultTemplate vault) {
        this.kv = vault.opsForKeyValue("kv", KeyValueBackend.KV_2);
    }

    public VaultResponse readConfig() {
        // Spring Vault selects the KV v2 data endpoint.
        return kv.get("orders/config");
    }

    public List<String> listKeys() {
        // This is a LIST operation, not a secret GET.
        return kv.list("orders");
    }
}
```

Here `get("orders/config")` and `list("orders")` are **two distinct operations**. `list` can issue a LIST against `kv/metadata/orders`, whereas `get` uses the data path. Never assume a library issues the exact same single HTTP request across all methods, versions, and configs; verify via filtered traces and audits when needed.

Recommended policy scoped to this use case:

```hcl
# Keep read access scoped strictly to the required config secret.
path "kv/data/orders/config" {
  capabilities = ["read"]
}

# Grant LIST only on the prefix the client actually calls.
path "kv/metadata/orders" {
  capabilities = ["list"]
}

# If the app also lists nested subfolders:
# path "kv/metadata/orders/*" {
#   capabilities = ["list"]
# }
```

**Watch trailing slashes `/`:** if audit logs show the actual endpoint is `kv/metadata/orders/` rather than `kv/metadata/orders`, check how your Vault version normalizes routes and ACL matching. Test with the exact path rather than guessing from folder names, and keep wildcards narrow if business logic only lists one specific folder.

If the app also calls GET `kv/metadata/orders/config` to inspect versions, it needs **metadata read permission**; granting `list` on the folder does not automatically grant `read` on a key's metadata.

### 6.3. Why Not Fix It with a Broad Wildcard?

A lazy workaround:

```hcl
# DO NOT DO THIS: overly broad access just to fix one LIST error.
path "kv/*" {
  capabilities = ["create", "read", "update", "delete", "list"]
}
```

This policy permits reading, writing, and deleting secrets outside `orders`, mutating metadata, and calling side-effecting paths. That is not compatibility—it is **expanding the attack surface**.

In reviews, state explicitly: “The new version needs LIST under `orders` to discover keys; grant `list` on that exact prefix without expanding `read` or `update` to other secrets.”

## 7. Reconciling Permissions When Clients Call Extra Auth, Token, and Lease Endpoints

Upgrading or changing workload authentication configuration can surface requests that did not appear before:

```text
POST /v1/auth/kubernetes/login
GET  /v1/auth/token/lookup-self
POST /v1/auth/token/renew-self
POST /v1/sys/leases/renew
```

**These are examples of related endpoints**, not a fixed sequence Spring Vault calls in every setup. Actual calls depend on the auth method, lifecycle manager, Vault server, and leased operations.

Distinguish clearly:

- **Auth method login:** Vault evaluates workload credentials (JWT, Role ID/Secret ID, bound claims, role config). A denied login cannot be fixed by adding `read` permissions on a secrets engine.
- **Token lookup/renew:** applies to the active token and its renewability. Tokens carry their own TTL, `renewable` flag, and policies; not every token is renewable.
- **Secret lease renew/revoke:** uses lease endpoints per contract, acting on a `lease_id` issued for a dynamic secret. Renewing an auth token does not automatically renew every secret lease.
- **Static KV v2 secrets:** do not imply a dynamic secret lease requiring renewal.

Never guess at policy edits when a POST to `sys/leases/renew` returns 403. First verify **the token is still valid**, which workload owns the lease, whether the role permits renewal, and whether the client API matches the contract.

### 7.1. Successful Login Does Not Guarantee New Requests Are Authorized

Suppose the Kubernetes role `orders-service` still mints a valid token after upgrading. If the new startup flow also reads `kv/data/orders/feature-flags`, Vault ACLs still check that path. A successful login only proves the auth method accepted the workload; it does not grant every business permission.

Conversely, a 403 on `auth/kubernetes/login` from a bad role or JWT is not evidence that `kv/data/orders/*` lacks `read`. Separate authentication from authorization when recording test outcomes.

## 8. When Must Policies Change for Transit, PKI, and System APIs?

An upgrade often ships alongside business logic changes rather than library bumps alone. For example:

| Before | After | What to Evaluate |
| --- | --- | --- |
| Only `transit/encrypt/orders-key` | Adds `transit/decrypt/orders-key` | Should this workload decrypt? Split identities if needed |
| Only CSR signing via `pki/sign/web-server` | Switches to `pki/issue/web-server` | `issue` can return private keys; review threat model and key storage |
| Only reading DB credentials | Adds lease renewal | Check permissions/TTL without granting `revoke-prefix` |
| Only reading KV | Adds `sys/mounts` as a “health check” | Does business code truly need privileged System APIs? |
| Only reading config | Adds KV v2 writes with CAS | Review `create`/`update`, version/CAS logic, and minimal write scope |

Not every change should be solved by **granting more permissions**. Often the right move is to:

1. Remove unnecessary administrative requests from business applications.
2. Move sensitive operations to a dedicated admin service with its own token and role.
3. Use specialized Spring Vault APIs to avoid accidentally calling wrong endpoints.
4. Separate encrypt workloads from decrypt workloads, or split PKI roles by responsibility.
5. Keep health endpoints minimal without calling Vault to mint new secrets or leases.

**Policy reconciliation is verifying trust boundaries, not silencing 403s.**

## 9. Checking Effective Permissions with Vault CLI

In a test Vault or authorized diagnostic environment, use the **token of the workload under test**, never swapping in a root/admin token:

```bash
# These commands inspect the permissions of the current caller token.
vault token lookup -self

vault token capabilities -self kv/data/orders/config
vault token capabilities -self kv/metadata/orders
vault token capabilities -self kv/metadata/orders/config
vault token capabilities -self transit/encrypt/orders-key
vault token capabilities -self transit/decrypt/orders-key

# Negative control: out-of-scope paths must lack arbitrary access.
vault token capabilities -self kv/data/payments/config
```

If the token has already expired, `lookup -self` or `capabilities -self` may fail. In that case the root cause may lie in **token/session lifecycle** rather than missing policy rules. In Vault Enterprise, verify namespace and token scope before comparing.

You can also query the System API `sys/capabilities-self` for effective capabilities on one or more paths:

```http
POST /v1/sys/capabilities-self
X-Vault-Token: <WORKLOAD_TOKEN_IN_SECURE_CHANNEL>
Content-Type: application/json

{
  "paths": [
    "kv/data/orders/config",
    "kv/metadata/orders",
    "kv/data/payments/config"
  ]
}
```

**Illustrative** example response, not live observed data:

```json
{
  "data": {
    "kv/data/orders/config": ["read"],
    "kv/metadata/orders": ["list"],
    "kv/data/payments/config": ["deny"]
  }
}
```

In production, avoid passing real tokens through chat, tickets, shell history, or debug scripts that log output. Use an authorized auth session and store evidence with **IDs, tokens, and secrets redacted**.

### 9.1. Do Not Confuse `capabilities-self` with a Successful Business Call

`capabilities-self` reports ACL capabilities on paths at check time. It does not guarantee a new request succeeds if the mount is missing, KV version mismatches, a role is unconfigured, the request body is invalid, the token expires afterward, or the server lacks the API. Run **both capability checks and real endpoint calls**.

### 9.2. Managing Policies Bound to Tokens

Inspect from the actual role:

- Kubernetes auth: service account, namespace, audience, and role name used at login.
- AppRole: Role ID/Secret ID, auth mount, token policies, and constraints.
- Token auth: who issued the token, attached policies, and TTL.
- Identity policies: entities/groups can attach extra policies beyond token policies; check **effective permissions**.

Editing an HCL policy **does not automatically mean** every existing token immediately reflects the intended change in every scenario, especially when changing **role-to-policy mappings** or issuing new tokens. Verify using the workload's real token after the change workflow.

## 10. Regression Testing Under Least-Privilege Policies

### 10.1. Positive and Negative Test Matrix

| Scenario | Token / Role | Expected Outcome |
| --- | --- | --- |
| Read `kv/data/orders/config` | Orders workload | Succeeds when secret exists |
| LIST `kv/metadata/orders` post-upgrade | Orders workload granted `list` | Succeeds |
| Read `kv/data/payments/config` | Orders workload | Denied |
| Write `kv/data/orders/config` | Read-only workload | Denied |
| Transit decrypt | Encrypt-only workload | Denied |
| Call `sys/mounts/:path/tune` | Business workload | Denied |
| Login with wrong service account | Orders Kubernetes role | Denied at auth method |
| Expired/revoked token | Legacy workload | Session handles cleanly with no retry loop |

**Negative tests are mandatory:** if tests only verify the new LIST call succeeds, a developer could accidentally grant a broad wildcard without noticing. Assert simultaneously that the workload still **cannot** read, write, or administer out-of-scope resources.

### 10.2. Integration Test Scenario

On an isolated test Vault (e.g., via Testcontainers):

1. **Pin versions** of the Vault image and Spring Vault dependency set matching your target matrix. Never pull unpinned `latest` in CI.
2. Enable KV v2 at `kv/`, creating `orders/config` plus a control secret `payments/config`.
3. Create the legacy read-only role/policy and log in using test credentials—**never a root token**.
4. Run the legacy client: verify secret GET succeeds and no unwanted admin requests fire.
5. Run the candidate client: enable LIST and observe `kv/metadata/orders` failing while unauthorized.
6. Add **only** the `list` capability on the observed prefix; re-run and confirm LIST succeeds.
7. Run negative tests: verify reads on payments, secret writes, and `sys/mounts` calls fail.
8. If the candidate changes auth/session handling, test token TTL expiry, auth failures, and lease renew/revoke using **dedicated test credentials and leases**.
9. For Transit/PKI, test encrypt/decrypt and sign/issue with proper roles and verify side effects/cleanup.
10. Inspect audit and CI logs to confirm zero JWTs, Vault tokens, passwords, plaintext DEKs, or private keys appear.

Every test must know its **actual identity and namespace**. Running tests with a root token defeats policy verification because root tokens bypass workload boundaries.

### 10.3. Unit and Contract Tests Are Useful, Not Sufficient

Mocking `VaultOperations` / `ReactiveVaultOperations` tests response mapping, error handling, and retries without spinning up real infrastructure. HTTP stubs confirm the client sends GET vs. LIST or hits `data` vs. `metadata`. Yet **only a real Vault with test tokens and policies** validates ACL matching and genuine 403 behavior.

In reactive apps, use `StepVerifier` to assert emitted items or error signals; a legitimate 403 must fail closed rather than turning into `Mono.empty()`. In imperative apps, assert expected exception types/statuses with bounded retries.

## 11. Triaging When Candidates Receive 403, 404, or Other Errors

| Observation | Check First | What Not to Do |
| --- | --- | --- |
| Auth method login denied | Role/JWT/Secret ID, auth mount, and bound claims | Grant `kv/*` to “fix login” |
| Legacy KV GET succeeds, new LIST gets 403 | `list` ACL on `kv/metadata/...` and exact path | Grant `create/update/delete` across the whole mount |
| Metadata GET gets 403 | `read` on that metadata key and token validity | Assume `list` implies `read` on metadata |
| Current Vault token rejected | TTL, revocation, renew/re-login, namespace | Jump straight to assuming missing policy |
| 404 after switching KV API | KV version/mount/path, `data`/`metadata`, secret existence | Replace 404 with unchecked defaults |
| 403 on `sys/mounts` | Whether endpoint is really needed, ACL/`sudo`, operator identity | Grant `sudo` to every microservice |
| 429/5xx or timeout | Vault availability, rate limits, HTTP client | Retry indefinitely or turn on TRACE body logging |
| Old behavior still fails after rollback | Policies/roles/namespaces modified outside the client | Roll back JARs alone without checking Vault config |

Always separate **authentication failures** from **authorization failures**, and both from schema/config bugs. HTTP 403 can reflect an invalid/expired token or an ACL denial. Gather evidence of the endpoint, token validity, path capabilities, and service state.

## 12. Rollback Design and Safe Deployment

An upgrade plan can follow this sequence:

```mermaid
flowchart TD
    A[Lock legacy client baseline] --> B[Collect endpoint and policy inventory]
    B --> C[Run candidate on test Vault]
    C --> D[Diff old vs. new endpoints]
    D --> E{Any new endpoints?}
    E -->|No| F[Run auth, lease, and error regression checks]
    E -->|Yes| G[Audit capabilities and risks]
    G --> H[Apply narrow policy change and review]
    H --> I[Run positive and negative tests]
    F --> I
    I --> J{Pass?}
    J -->|No| K[Fix client/policy or halt upgrade]
    J -->|Yes| L[Canary with workload identity]
    L --> M[Monitor 403, latency, renew, 5xx]
    M --> N{Stable?}
    N -->|No| O[Roll back app/config per runbook]
    N -->|Yes| P[Complete and archive reconciliation record]
```

### 12.1. Pre-Canary Checklist

- [ ] Recorded tested versions of **Spring Vault, Spring Boot/Spring Cloud Vault (if used), Java, and Vault server**; reviewed target release notes and compatibility matrix.
- [ ] Documented mount paths, auth mounts, namespaces, KV versions, and effective token policies per role.
- [ ] Executed identical startup and business flows on legacy and candidate clients, comparing logical paths and operations.
- [ ] Every new endpoint has a clear business justification; unnecessary calls are removed instead of loosening ACLs.
- [ ] New policies grant only minimal capabilities on exact prefixes—never broadening to `sys/*` or `kv/*`.
- [ ] Includes **negative authorization** and expired-token/auth-failure tests, not just happy paths.
- [ ] Evaluated retry/idempotency for dynamic credentials, Transit, PKI, and leases so timeouts never mint duplicate resources.
- [ ] Audits/metrics sanitize sensitive data and distinguish login failures, 403 ACL denials, 404 path errors, and 5xx errors.
- [ ] Policy approver, rollback runbook, and post-deploy verification steps are assigned.

### 12.2. Rollback Must Cover Policies and Configuration

Rolling back code **does not automatically** roll back changes inside Vault: policies, roles, mounts, TTLs, and secret schemas may have changed independently. Likewise, revoking a new policy immediately while candidate Pods still call the new endpoint can trigger a wave of 403s.

Safe approach:

1. Halt the rollout and count remaining active candidate workloads.
2. Revert to the prior client/config and verify legacy requests succeed.
3. Revoke newly added capabilities only after no active consumer calls that endpoint.
4. Monitor 403s, token renewal errors, 5xxs, and impacts on leases/PKI/Transit.
5. Document findings for the next upgrade attempt.

Permission edits never replace server rollback or data-recovery plans when an engine migration has destructive effects.

## 13. Classic Mistakes

**Mistake 1: “`VaultTemplate` worked before, so every new method should work too.”**  
Wrong. `VaultTemplate` reuses connections and tokens; it does not elevate ACLs. Metadata LIST uses a different operation and path than data GET.

**Mistake 2: “On 403, grant permissions across the broadest mount.”**  
Wrong. The token may be expired, the role wrong, the path wrong, or only `list` missing. Gather token and request evidence first.

**Mistake 3: “Reading source code or release notes tells me all new requests.”**  
Insufficient. Clients can emit extra requests from configuration, profiles, health probes, or session management. Measure real traffic and test.

**Mistake 4: “`read` on `kv/data/*` also covers KV v2 LIST.”**  
Wrong. LIST hits `kv/metadata/...` with its own capability. Verify the exact prefix called.

**Mistake 5: “Grant `sys/mounts` to workloads so KV APIs work.”**  
Not automatically true. Mount administration normally belongs to operators. Check whether a System API request is genuinely required.

**Mistake 6: “Mocks return 200, so the policy is valid.”**  
Wrong. Mocks validate app logic, not Vault ACL enforcement.

**Mistake 7: “Rolling back the JAR restores everything.”**  
Wrong. Policies, auth roles, Vault settings, and secret schemas may remain in the new state.

## 14. Self-Check Scenarios

**Q1:** The old version reads `kv/data/orders/config`; the new version adds `list("orders")` and gets 403. Which capability must be checked, and where?

**Answer:** Check `list` on the KV v2 metadata endpoint actually called by the client, such as `kv/metadata/orders`. Confirm the token is valid and avoid opening permissions on the entire mount.

**Q2:** After upgrading, the client sends `POST auth/kubernetes/login` and gets rejected. Will adding `read` on `kv/data/orders/*` fix it?

**Answer:** No. That occurs during workload authentication; inspect the role, JWT, service account, namespace, audience, or auth mount. KV ACLs apply only after a valid token is issued.

**Q3:** A candidate switches from Transit encrypt to decrypt and receives 403. Should both capabilities always sit on one token?

**Answer:** Only when business logic genuinely needs decryption and the threat model allows it. Consider separating tokens/roles, and grant only the exact `transit/decrypt/:key` endpoint rather than wildcards.

**Q4:** Testing with a root token shows the candidate works completely. Does that prove the service account's policy is sufficient?

**Answer:** No. A root token does not represent the workload. Test with the real workload token/role in the target namespace alongside negative tests.

**Q5:** After rolling back the client, some Pods still get 403. What should you inspect?

**Answer:** Whether candidate Pods are still running, whether auth roles/policies changed, namespace/mount mismatches, token validity, and actual paths in audit logs. Rolling back code does not necessarily revert Vault state.

## 15. Summary

**Reconciling policies after an upgrade means matching the endpoints actually called against the effective privileges of the right workload.** Start from the legacy baseline, measure candidate requests, normalize logical paths/operations, check capabilities in API docs, verify with `capabilities-self` and **integration tests using restricted tokens**, and only then make narrow policy updates.

Commonly overlooked endpoints include `kv/metadata/...` when moving from READ to LIST, token/lease requests when switching lifecycle managers, decrypt/sign/issue/revoke endpoints when adding Transit/PKI, and administrative System APIs. Every change requires negative tests, 403/5xx monitoring, and a rollback plan covering both application and permission configs—never shortcuts with wildcards or root tokens.

### Reference Materials

- [Spring Vault — Reference Documentation](https://docs.spring.io/spring-vault/reference/)
- [Spring Vault — Key-Value Operations](https://docs.spring.io/spring-vault/reference/vault/vault-key-value.html)
- [HashiCorp Vault — ACL Policies](https://developer.hashicorp.com/vault/docs/concepts/policies)
- [HashiCorp Vault — KV Secrets Engine API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2)
- [HashiCorp Vault — System API](https://developer.hashicorp.com/vault/api-docs/system)
- [HashiCorp Vault — Token Capabilities CLI](https://developer.hashicorp.com/vault/docs/commands/token/capabilities)
