# Lease APIs and the Impact of Path-Based Revocation

## 1. Why Are Leases Part of the System API?

In a Java system using **Spring Vault** to call **HashiCorp Vault** via `VaultTemplate` or `VaultOperations`, dynamic credentials for databases, cloud providers, or other secrets engines may be short-lived. When returning dynamic credentials, Vault normally attaches a **lease** describing its lifetime and renewability. When a lease expires or is revoked, Vault executes the backend's corresponding revocation mechanism, such as deleting or disabling the issued database account.

Revoking **a single lease** typically affects one credential; revoking **by path (prefix)** can affect many credentials, multiple applications actively using them, or even related tokens. Consequently, the `sys/leases` endpoint group in the **System API** chapter must be understood in terms of **API syntax, blast radius, and operational safety**.

This lesson belongs to the **SPRING_VAULT** module and connects lease management with workload authentication, Vault ACLs, token lifecycle, KV secrets, Transit, PKI, error handling, monitoring, and integration testing. It serves both developers managing individual leases and operators responsible for broad revocation tasks.

After this lesson, you will be able to:

- Identify `lease_id`, `lease_duration`, `renewable`, lifetime, and state of a dynamic secret.
- Use `sys/leases/lookup`, `sys/leases/renew`, and `sys/leases/revoke` to inspect, renew, and revoke a single lease.
- Distinguish **listing leases by prefix**, **revoke-prefix**, and **revoke-force**.
- Determine revocation scope via the `lease_id` prefix and analyze impact on target systems and Java applications.
- Separate operational and workload permissions in Vault policies, and build verification and recovery runbooks.

## 2. Lease Mechanics and Issuance Paths

A dynamic secret response may look like this (illustrative data):

```json
{
  "lease_id": "database/creds/orders-readonly/Xh6mExampleLeaseId",
  "lease_duration": 3600,
  "renewable": true,
  "data": {
    "username": "v-orders-readonly-example",
    "password": "<SECRET_FROM_VAULT>"
  }
}
```

**Lease ID** is the identifier issued by Vault to manage a dynamic secret. The leading portion of a lease ID typically reflects **the path where the secret was requested**—in this example, `database/creds/orders-readonly/`. The trailing portion identifies the specific lease. This makes prefixes both convenient for finding a group of leases and risky for overly broad revocations.

| Field/Concept | Meaning | Implementation Note |
| --- | --- | --- |
| `lease_id` | Identifier used to look up, renew, and revoke one lease. | Preserve verbatim; never fabricate or slice off just the suffix when calling APIs. |
| `lease_duration` | Lifetime returned by Vault, typically in seconds. | Validity for the current issuance/renewal, not a guarantee of indefinite existence. |
| `renewable` | Whether lease renewal can be requested. | `true` remains bounded by TTL limits, policies, and secrets engine capabilities. |
| `ttl` from lookup | Remaining lifetime at inspection time. | Counts down; never assume it equals the initial `lease_duration`. |
| `issue_time`, `expire_time` | Creation and expiration timestamps in lease metadata. | Useful for scheduling, investigation, and clock checks. |
| Prefix | Leading string in the lease ID or related issuance path. | A broad prefix can span multiple roles, applications, and environments. |

**Not every secret has a revocable lease:** KV stores static data and does not create a dynamic lease merely because a response carries a duration field. For login tokens, use the appropriate token management endpoints, such as `auth/token/renew-self`, `auth/token/revoke-self`, or administrative token APIs. `sys/leases/renew` is for **secret leases**, not for renewing auth tokens.

### 2.1. Illustrating Scope by Path

Suppose Vault holds these leases:

```text
database/creds/orders-readonly/lease-A
database/creds/orders-readonly/lease-B
database/creds/orders-readwrite/lease-C
database/creds/payments-readonly/lease-D
aws/creds/exports/lease-E
```

Revocation scope levels:

| Target Scope | Example | Illustrative Affected Leases |
| --- | --- | --- |
| **Single lease** | `database/creds/orders-readonly/lease-A` | Only `lease-A`. |
| **Single role prefix** | `database/creds/orders-readonly/` | `lease-A`, `lease-B`. |
| **Multi-role prefix** | `database/creds/orders-` | `lease-A`, `lease-B`, `lease-C`. |
| **Whole credential group prefix** | `database/creds/` | `lease-A`, `lease-B`, `lease-C`, `lease-D`. |
| **Broader mount prefix** | `database/` | Can affect every matching lease under the `database` mount. |

This table only illustrates **prefix matching**; in practice, affected scope also depends on namespace, mount, backend, and tokens with matching paths. **Never use fuzzy `startsWith` logic to auto-generate a revoke-prefix command in an application.** Prefixes must be independently approved, verified, and tightly scoped to the intended role and environment.

## 3. Overview of `sys/leases` Endpoints

| Task | HTTP method and endpoint | Target / Effect |
| --- | --- | --- |
| Read metadata for one lease | `POST /v1/sys/leases/lookup` | Returns lease state for `lease_id`; does not mutate the lease. |
| List leases by path | `LIST /v1/sys/leases/lookup/:prefix` | Lists entries under prefix; **requires `sudo`**. |
| Renew one lease | `POST /v1/sys/leases/renew` | Requests extending a valid, renewable lease. |
| Revoke one lease | `POST /v1/sys/leases/revoke` | Revokes the lease by `lease_id` and triggers engine cleanup. |
| Revoke an entire prefix | `POST /v1/sys/leases/revoke-prefix/:prefix` | Revokes all leases/objects matching the prefix; **requires `sudo`**. |
| Force revocation | `POST /v1/sys/leases/revoke-force/:prefix` | Ignores backend revocation errors; incident response only; **requires `sudo`**. |

In the HTTP API, these use `POST`; the Vault CLI sometimes uses `vault write` (an update operation) or dedicated `vault lease lookup/renew/revoke` commands. Do not infer from "read/lookup" in the endpoint name that HTTP `GET` works for `sys/leases/lookup`.

### 3.1. Lease Lookup

Request:

```http
POST /v1/sys/leases/lookup
Content-Type: application/json
X-Vault-Token: <AUTHORIZED_TOKEN>

{
  "lease_id": "database/creds/orders-readonly/lease-A"
}
```

Example `data` section of Vault's response (abbreviated):

```json
{
  "data": {
    "id": "database/creds/orders-readonly/lease-A",
    "issue_time": "2026-11-25T07:00:00Z",
    "expire_time": "2026-11-25T08:00:00Z",
    "renewable": true,
    "ttl": 3300
  }
}
```

`lookup` **does not renew** and does not extend a secret's lifetime. Even though the API only returns metadata, the calling identity still needs an allowing policy; never grant bulk lease lookup/listing permissions to every workload. Exact fields and data types may vary by Vault version and backend.

### 3.2. Renew: `increment` Is a Request, Not Time Addition

```http
POST /v1/sys/leases/renew
Content-Type: application/json
X-Vault-Token: <AUTHORIZED_TOKEN>

{
  "lease_id": "database/creds/orders-readonly/lease-A",
  "increment": 1800
}
```

`increment=1800` requests a new TTL of roughly **1,800 seconds from the time of renewal**, not adding 1,800 seconds onto the old `expire_time`. The backend may clamp this value based on max TTL, role rules, and renewability; the application must read `lease_duration`/status after renewal rather than assuming a successful request yielded the exact requested TTL.

### 3.3. Revoke: Single Lease and `sync`

```http
POST /v1/sys/leases/revoke
Content-Type: application/json
X-Vault-Token: <AUTHORIZED_TOKEN>

{
  "lease_id": "database/creds/orders-readonly/lease-A",
  "sync": true
}
```

Revoking a lease means Vault asks the backend to invalidate the corresponding secret, such as running a revoke/drop-user statement via the database plugin. `sync=true` asks Vault to process and respond only upon completion or failure; **by default, revocations may be queued**. Hence, an HTTP success under default async behavior does not prove the target system has already cleaned up the credential at the instant the response arrives.

## 4. CLI Practice: Observing a Lease Before Revoking

Assume a lab environment has the database secrets engine mounted at `database/`, role `orders-readonly` exists, and connectivity to a test database is configured. The examples below **contain no real credentials** and are not meant to run in production.

### 4.1. Acquiring a Dynamic Credential and Recording the Lease ID

```bash
# Workload identity authorized to read the database role.
vault read database/creds/orders-readonly
```

The response includes `lease_id`, `lease_duration`, `lease_renewable`, and `username`/`password` data. For subsequent steps, use the **actual lease ID returned by Vault**; values like `lease-A` in this text are purely illustrative.

```bash
# Example: LEASE_ID passed securely, without printing credentials.
vault lease lookup "$LEASE_ID"
vault lease renew -increment=900 "$LEASE_ID"
vault lease lookup "$LEASE_ID"
```

After renewal, read back `ttl` and `renewable` to confirm actual values. A lease with `renewable=false` must not be treated as perpetually renewable; the application must plan to request a fresh credential and switch connections over before the old one expires.

### 4.2. Revoking a Single Credential

```bash
# Test only with leases created in a test environment.
vault lease revoke "$LEASE_ID"
```

If the credential has not expired yet, Vault asks the backend to revoke it. For the database engine, this usually runs statements to revoke/drop the user or its grants. **Already-open connections** may behave differently depending on the DBMS, privileges, session state, and plugin configuration; never assume every open connection drops instantaneously. Test against your actual DBMS.

### 4.3. Listing Leases Under a Role (Operational Privilege)

```bash
# Use only an operational identity with appropriate LIST and sudo rights.
vault list sys/leases/lookup/database/creds/orders-readonly/
```

This command returns **key suffixes under the prefix**, without returning usernames or passwords. From the list, operators can correlate the lease ID under investigation, issuance timestamp, and target system identity. Calling `LIST` here does not revoke any leases.

**Do not grant listing and revoke-prefix permissions to application tokens** just so an app can manage its own credentials. Spring Vault provides much better lifecycle mechanisms for normal workloads.

## 5. Revoking by Prefix: A High-Impact Operation

When all credentials issued by `orders-readonly` must be revoked (for example, due to leaked access), an administrator can run:

```bash
# LAB example: revoke all leases under the selected role.
vault lease revoke -prefix database/creds/orders-readonly/
```

Or via HTTP API:

```http
POST /v1/sys/leases/revoke-prefix/database/creds/orders-readonly/
X-Vault-Token: <ADMIN_OPERATOR_TOKEN>
Content-Type: application/json

{
  "sync": true
}
```

**Impact:** every secret whose lease ID matches the prefix enters the revocation scope. With a broader prefix, this can affect **multiple roles and multiple workloads**; the API can also revoke tokens based on token issuance-path attributes per Vault rules. Subsequent secret reads can still issue new credentials if the role and read policies remain active. Revoke-prefix does not inherently block an application from immediately requesting a new credential.

```mermaid
flowchart TD
    A["Request revoke-prefix database/creds/orders-readonly/"]
    A --> B["Vault identifies leases matching prefix"]
    B --> C["Lease A: pod orders-1"]
    B --> D["Lease B: pod orders-2"]
    B --> E["Lease C: batch orders"]
    C --> F["DB plugin revokes credential A"]
    D --> G["DB plugin revokes credential B"]
    E --> H["DB plugin revokes credential C"]
    F --> I["Apps must obtain new credentials if still authorized"]
    G --> I
    H --> I
```

### 5.1. Impact on Running Systems

| Component | What Can Happen After Revoke-Prefix | Preparation Action |
| --- | --- | --- |
| **Database** | Dynamic accounts/credentials are dropped or disabled by revocation statements. | Verify plugin/SQL revocation statements, inspect connection pools and active sessions. |
| **Java microservice** | New connections fail using old credentials; some existing connections may linger temporarily. | Design credential rotation, pool configuration, and bounded retries. |
| **Batch/job** | Running jobs may fail mid-flight if they need to open new connections. | Plan clean stops, safe retries, and idempotent re-execution. |
| **Cloud credentials** | Dynamic keys/tokens are revoked on the provider side, subject to plugin behavior and propagation delay. | Check provider propagation times; avoid assuming instant consistency. |
| **Vault tokens** | Can be affected if the prefix matches a token-creation path; when a parent token is revoked, its token tree may also be affected. | Clarify whether the target is a secret lease or an auth/session token. |
| **Monitoring/audit** | Spikes in 401/403, connection failures, or secret re-issuance rate. | Monitor immediately after running the command and cross-check both Vault and backend. |

### 5.2. Common Path Mistakes

- `database/creds/orders-readonly/` is a **lease ID prefix generated by the secret issuance endpoint**, not a database username or physical folder.
- `database/creds/` is broader than one role; it can revoke credentials for other applications sharing the same engine.
- `database/` is broader still and can touch many lease sets across the mount.
- `sys/leases/lookup/database/creds/orders-readonly/` is the **listing path**, not the prefix to pass verbatim into `revoke-prefix`.
- Modifying/deleting a Vault policy or cutting role read permissions **is not equivalent** to immediately invalidating all already-issued dynamic credentials. During an incident, choose the exact operations needed to stop new issuance and/or revoke existing credentials.

Operators must use prefixes **verified and authorized by a runbook**, ensuring no confusion across mounts, namespaces, or production/staging environments. In namespace-enabled deployments, identical path strings can belong to different namespaces; always verify the Vault namespace before acting.

## 6. How Does Revoke-Prefix Differ from Revoke-Force?

The two endpoints look similar by name yet carry very different consequences:

| Aspect | `revoke-prefix` | `revoke-force` |
| --- | --- | --- |
| Objective | Revoke secrets/tokens with matching paths. | Attempt to revoke the same prefix scope during backend failures. |
| Backend error handling | Records and returns errors; failing leases may remain for retry. | **Ignores backend revocation errors** and may delete lease records from Vault. |
| Guarantee of credential cleanup on target | Must verify backend, especially with queued processing. | **No guarantee**: credentials may stay active if the backend rejected or was unreachable. |
| Privileges | Requires `sudo` on the prefix endpoint. | Requires `sudo`; restrict to even fewer emergency identities. |
| Appropriate scenario | Revoking a group of credentials while the engine works normally. | Incident recovery when normal revocation fails and manual backend cleanup is in place. |

Example force command (**for recognition only**, never run in normal application flows):

```bash
# Emergency admin example; never execute casually.
vault lease revoke -force -prefix database/creds/orders-readonly/
```

Why is it dangerous? Suppose Vault cannot reach the database to execute `DROP ROLE`. Under force, Vault can **forget the lease** while the DB user still exists and remains usable. Thus, force is not a "stronger revoke" on the DB credential itself. It is primarily a way to clear stuck/irrevocable lease state inside Vault; operators must manually verify or revoke the credential at the provider/DB.

**Never automatically fall back from `revoke-prefix` to `revoke-force` upon timeout or HTTP 500.** Revocation failures call for investigating backend health and following proper recovery procedures. If *irrevocable leases* appear, consult Vault's guidance and verify cleanup directly on target systems.

### 6.1. What Does `sync` Affect?

For `sys/leases/revoke` and `sys/leases/revoke-prefix`, requests can set `sync=true` so Vault processes synchronously and waits for the result; by default, the command may queue revocation. Even when synchronous execution succeeds, still observe **actual backend state** and application connections. Do not mistake `sync=true` for a distributed transaction guaranteeing every external connection has closed.

## 7. Least-Privilege Access Control

An application token only needs to read dynamic credentials and use permitted renewal mechanics; only an operator token needs listing and prefix-revocation permissions. Never bundle both into a broad shared policy across deployments.

Illustrative policy for **reading dynamic credentials**:

```hcl
path "database/creds/orders-readonly" {
  capabilities = ["read"]
}
```

If business requirements dictate that an application manage individual leases via the System API, grant the corresponding permissions under tight control; **assess scope carefully because endpoints accept dynamic `lease_id` values in the request body**:

```hcl
# Reference example for a dedicated lease-management identity,
# not for broad workload assignment.
path "sys/leases/lookup" {
  capabilities = ["update"]
}

path "sys/leases/renew" {
  capabilities = ["update"]
}

path "sys/leases/revoke" {
  capabilities = ["update"]
}
```

Policies for **dedicated operations teams** must be managed separately. Prefix-listing and prefix-revocation endpoints require `sudo` and matching capabilities; example policy scoped to one role branch in a lab:

```hcl
# Strictly for an operator identity within an audited scope.
path "sys/leases/lookup/database/creds/orders-readonly/*" {
  capabilities = ["list", "sudo"]
}

path "sys/leases/revoke-prefix/database/creds/orders-readonly/*" {
  capabilities = ["update", "sudo"]
}
```

With Vault ACLs, verify exact policy matching on base paths with or without trailing `/` and permitted prefix variants. Do not assume this sample policy alone blocks every out-of-scope path across all Vault versions. **Never grant `sys/leases/revoke-force/*` to everyday workloads.** Force requires its own emergency policy and authorization workflow.

`sudo` in Vault ACLs is an extra capability for endpoints requiring it; do not confuse it with the OS `sudo` command. Granting `update` alone on a `sudo`-protected endpoint is insufficient.

## 8. Java with Spring Vault: Looking Up, Renewing, and Revoking a Single Lease

The example below shows a Java application using `VaultOperations` via a bean configured with TLS, workload-based Vault authentication, and appropriate ACLs. It **explicitly manages single lease IDs only**; prefix revocation stays in dedicated operational tooling to avoid sweeping across multiple workloads.

```java
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public class SingleLeaseAdminService {

    private static final String ROLE_LEASE_PREFIX =
            "database/creds/orders-readonly/";

    private final VaultOperations vault;

    public SingleLeaseAdminService(VaultOperations vault) {
        this.vault = vault;
    }

    public record LeaseMetadata(
            String id, long ttlSeconds, boolean renewable) {}

    public LeaseMetadata lookup(String leaseId) {
        requireExpectedLeaseId(leaseId);

        VaultResponse response = vault.write(
                "sys/leases/lookup",
                Map.of("lease_id", leaseId));

        Map<String, Object> data = requiredData(response);
        String id = requiredString(data, "id");
        long ttl = requiredLong(data, "ttl");
        Object renewableValue = data.get("renewable");
        if (!leaseId.equals(id)
                || !(renewableValue instanceof Boolean renewable)) {
            throw new IllegalStateException(
                    "Vault returned inconsistent lease metadata");
        }
        return new LeaseMetadata(id, ttl, (Boolean) renewableValue);
    }

    public VaultResponse renew(String leaseId, long incrementSeconds) {
        requireExpectedLeaseId(leaseId);
        if (incrementSeconds <= 0 || incrementSeconds > 3600) {
            throw new IllegalArgumentException("Invalid renewal increment");
        }

        VaultResponse response = vault.write(
                "sys/leases/renew",
                Map.of("lease_id", leaseId,
                       "increment", incrementSeconds));

        if (response == null) {
            throw new IllegalStateException("Vault returned no renew response");
        }
        // Inspect actual lease_duration and renewable from response,
        // or look up again to schedule the next check.
        return response;
    }

    public void revokeOne(String leaseId) {
        requireExpectedLeaseId(leaseId);

        // sync=true asks Vault to wait for revocation completion.
        vault.write("sys/leases/revoke",
                Map.of("lease_id", leaseId, "sync", true));
    }

    private static void requireExpectedLeaseId(String leaseId) {
        if (leaseId == null
                || !leaseId.startsWith(ROLE_LEASE_PREFIX)
                || leaseId.length() <= ROLE_LEASE_PREFIX.length()) {
            throw new IllegalArgumentException(
                    "Lease ID is outside expected role prefix");
        }
    }

    private static Map<String, Object> requiredData(VaultResponse response) {
        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Vault returned no lease data");
        }
        return response.getData();
    }

    private static String requiredString(
            Map<String, Object> data, String field) {
        Object raw = data.get(field);
        if (!(raw instanceof String text) || text.isBlank()) {
            throw new IllegalStateException(
                    "Vault response missing " + field);
        }
        return text;
    }

    private static long requiredLong(
            Map<String, Object> data, String field) {
        Object raw = data.get(field);
        if (raw instanceof Number number) {
            return number.longValue();
        }
        throw new IllegalStateException(
                "Vault response missing numeric " + field);
    }
}
```

This code uses Java 17+ features (`record` and pattern matching `instanceof`). Note:

- `VaultOperations.write(...)` submits requests to system backend update endpoints; response shapes differ across lookup, renew, and revoke.
- `requiredData` applies only to **lookup**; a successful revoke may omit the `data` field, so do not reuse the same validator.
- `ROLE_LEASE_PREFIX` is defense-in-depth inside the application, **not a replacement for Vault policies**. For `sys/leases/revoke`, ACLs on the system path do not enforce constraints on the `lease_id` inside the request body.
- Never log `lease_id` or credentials unless permitted by security policy. Lease IDs are operationally sensitive identifiers that can disclose mount names, roles, or environments.
- `renew` must handle exceptions when a lease expires, is non-renewable, lacks permission, or fails at the backend; never return an expired credential as if it were still valid.
- When a lease list is needed, Spring Vault offers `VaultOperations.list("sys/leases/lookup/<prefix>")`, though that endpoint **requires `sudo`** and belongs in separate operator tooling.

### 8.1. Obtaining `lease_id` from the Initial Secret Issuance

```java
VaultResponse secret = vaultOperations.read(
        "database/creds/orders-readonly");

if (secret == null || secret.getLeaseId() == null
        || secret.getLeaseId().isBlank()) {
    throw new IllegalStateException("Dynamic secret has no lease ID");
}

String leaseId = secret.getLeaseId();
boolean renewable = secret.isRenewable();
// Use leaseId for tracking; never print secret.getData() to logs.
```

Each call to a dynamic credentials endpoint can generate **a brand-new credential and lease**. Therefore, never call `vaultOperations.read` just to "look up an existing lease"; use `sys/leases/lookup` with the lease ID you already received.

## 9. Spring Vault: Automatic Lease Management with SecretLeaseContainer

Most Java applications do not need to write custom second-by-second `lookup`/`renew` loops. Spring Vault provides **`SecretLeaseContainer`** to request and track dynamic secrets, renew eligible leases, and publish lifecycle events.

Conceptual container usage:

```java
// Conceptual example assuming SecretLeaseContainer bean is configured
// by Spring with lifecycle, TaskScheduler, and VaultOperations.

secretLeaseContainer.requestRenewableSecret(
        "database/creds/orders-readonly");

// Or use rotating mode to request a fresh secret
// when a lease cannot be renewed or nears expiry.
secretLeaseContainer.requestRotatingSecret(
        "database/creds/orders-readonly");
```

**Meaning of the two modes:**

- **Renewable:** The container attempts to renew the lease while eligible, though the lease will eventually expire.
- **Rotating:** The container tracks lifecycle and requests a new secret when credentials must rotate; the application must actively listen to events and update credentials in its connection pool rather than assuming every datasource updates automatically simply because the container runs.

You can configure expiry thresholds, minimum renewal intervals, and listeners for `SecretLeaseCreatedEvent`, `SecretLeaseRenewedEvent`, `SecretLeaseExpiredEvent`, or corresponding error events. **Vault does not push events proactively to the JVM**; the container schedules work from TTLs and local clocks, so applications must still handle network drops, JVM restarts, token expiration, and out-of-band operator revocations.

Use `SessionManager`/the appropriate authentication mechanism for **workload tokens**. Vault client token lifecycles and dynamic secret lease lifecycles are related yet distinct; revoking a session token can cascade into revoking secret leases created under that token.

**Separation of duties:** Code running in the JVM manages the application's own leases; operators use the System API with `sudo` when an entire prefix of leases must be revoked during an incident.

## 10. Safe Path-Based Revocation Runbook

In environments where multiple services share Vault, prefix revocation is a potentially disruptive operational action. A well-informed runbook verifies impact both before and after execution:

1. **Identify the target:** incident ID, affected service/role, exact Vault cluster, namespace, and mount.
2. **Bound the scope:** determine the full lease ID prefix, e.g., `database/creds/orders-readonly/`; verify it does not overlap adjacent roles.
3. **Investigate beforehand:** using an operator identity with `LIST sys/leases/lookup/:prefix`, inspect relevant leases and cross-check target systems.
4. **Plan recovery:** identify applications, connection pools, running jobs, and replacement credential sources; coordinate with service owners.
5. **Prevent unwanted re-issuance if needed:** adjust policies/roles or disable issuance per runbook if the incident requires it; verify permissions before acting.
6. **Revoke with minimal scope:** prefer single-lease revocation when sufficient; use `revoke-prefix` only when an entire group is needed, with `sync=true` when waiting on completion.
7. **Verify afterward:** re-check the lease list, revocation results, backend user/credential state, and application connection errors.
8. **Recover and monitor:** issue valid replacement credentials, refresh pools, watch error rates/latency, and handle any irrevocable leases.
9. **Report:** record prefix, number of affected leases, operator identity, timestamp, Vault result, and backend verification; redact sensitive data.

Never expose a `revoke-prefix` action directly to end users via a microservice API endpoint. When automated inside operations tooling, enforce scoped identities and approval/control gates proportional to the blast radius.

## 11. Common Errors and Resolution

| Symptom | Possible Cause | Appropriate Action |
| --- | --- | --- |
| `lookup` returns 404 / lease not found | Lease expired, already revoked, or wrong ID. | Stop using the old credential; request a new secret when permitted. |
| `renew` is rejected | Lease is non-renewable, exceeded max TTL, token lacks permissions, or backend failed. | Check `renewable`, TTL, and permissions; use rotation instead of infinite retries. |
| `revoke` succeeds yet DB user lingers briefly | Async revocation, slow backend, or active connection still open. | Check revocation queue/jobs, use `sync` when appropriate, verify DB directly. |
| `revoke-prefix` returns 403 | Missing `sudo` capability or wrong policy scope. | Use an appropriately authorized operator identity; never elevate everyday workload tokens. |
| `revoke-prefix` hits multiple apps | Prefix too broad or multiple roles share a mount. | Recover credentials for impacted apps, fix runbook, and narrow permissions. |
| Revocation fails due to unreachable backend | Vault cannot clean up user/key on target. | Check plugin connectivity/config, resolve backend outage, avoid jumping to force. |
| `revoke-force` succeeds yet provider credential stays active | Vault ignored errors and dropped lease state while target resource remained. | Revoke manually on provider, audit, and reconcile leftover state. |
| Leases keep getting re-issued after `revoke-prefix` | Role and dynamic-credential read permissions remain active. | Review issuance controls and resolve the root cause of the incident. |
| Widespread app failures after token revocation | Secret leases tied to the session token were revoked with it. | Inspect session/token lifecycle and safely re-initialize dynamic credentials. |

When implementing retries, distinguish `429`/timeouts/`5xx` from `400`/`403` or expired leases. For `revoke`/`revoke-prefix`, a timeout may occur **after the server already accepted the operation**, so never treat mass retries as side-effect-free. Check real state before deciding the next step.

## 12. Integration Testing and Exercise

Use a test Vault paired with a sandbox/test database where the secrets engine has rights to create and revoke users. Never test broad revocation impact against a production Vault.

Required test cases:

1. **Real lease:** read `database/creds/orders-readonly`, confirm non-empty `lease_id`, configured TTL, and `renewable` flag.
2. **Lookup:** call `sys/leases/lookup` with the real ID, receiving the same ID and lifetime metadata without creating a new credential.
3. **Renew:** renew a renewable lease and inspect actual returned `lease_duration` rather than assuming additive TTL.
4. **Single revoke:** revoke one lease and verify the corresponding DB user/key is dropped or disabled while other leases survive.
5. **Prefix listing:** an operator with `sudo` lists leases under `database/creds/orders-readonly/` without changing counts.
6. **Revoke-prefix:** create two leases in one role and one in another role; revoke the first role's prefix and verify only leases in scope are affected.
7. **Overly broad prefix:** in the lab, demonstrate `database/creds/` has a wider scope; ensure applications never auto-trigger broad commands.
8. **Missing `sudo`:** a workload token is denied on `LIST` or `revoke-prefix` even though it can read credentials.
9. **Backend failure:** simulate a temporarily unreachable DB to observe revocation failure; do not auto-run force in default tests.
10. **Lease expiration:** verify the application stops using expired credentials and listeners/rotation trigger per config.
11. **Session revocation:** verify leases tied to a session token and application recovery after re-authentication.
12. **Schema/network failures:** mock empty/malformed lookup responses, timeouts, and HTTP errors; verify categorized error reporting.

**Architecture exercise:** A system has `orders-api`, `orders-worker`, and `payments-api` sharing the `database/` mount, each with its own role. Design a table tracking `lease_id`, role, workload, TTL, owner, and status; a runbook to revoke only `orders-worker` leases; and a verification plan proving `payments-api` retains connectivity afterward. Explain clearly how to handle the case where prefix revocation cannot complete because the database is unavailable.

## 13. Pre-Operations Checklist

- [ ] Distinguished dynamic secret leases, client token leases, and static KV secrets.
- [ ] Recorded `lease_id` accurately; inspected `renewable`, TTL, and actual renewal outputs.
- [ ] Used `lookup`, `renew`, and `revoke` for single leases within granted permissions.
- [ ] Verified exact prefix and namespace before running `LIST`/`revoke-prefix`.
- [ ] Separated workload and operator ACLs; prefix endpoints require `sudo`.
- [ ] Understood default revocation may queue, and `sync=true` waits for completion yet still warrants backend verification.
- [ ] Never called `revoke-force` automatically to swallow errors; verified credentials on target systems.
- [ ] Prepared connection replacement, rotation, session/token handling, and post-revocation monitoring.
- [ ] Tested blast radius across multiple roles and replicas before automating.

**Key takeaway:** `sys/leases` lets you inspect, renew, and revoke dynamic secret lifecycles, while **prefix revocation** is an operational action affecting *an entire group* of matching credentials/tokens. Safety depends on picking exact prefixes, restricting `sudo`, coordinating with target backends, and verifying cleanup rather than trusting an HTTP response alone.

### References

- HashiCorp Vault — System Leases HTTP API: https://developer.hashicorp.com/vault/api-docs/system/leases
- HashiCorp Vault — Lease, renew and revoke: https://developer.hashicorp.com/vault/docs/concepts/lease
- HashiCorp Vault — CLI lease revoke: https://developer.hashicorp.com/vault/docs/commands/lease/revoke
- Spring Vault — Credentials Rotation: https://docs.spring.io/spring-vault/reference/vault/credential-rotation.html
