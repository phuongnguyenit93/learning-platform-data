# Secret Leases

A **secret lease** is a mechanism for issuing a secret or credential for a bounded duration. Upon issuance, the lease management system returns the secret to be used along with metadata describing its duration, renewability, and a lease identifier. When the lease expires or is revoked, the management system invalidates the credential or executes the corresponding revocation action.

Leases reduce the window during which a credential can be abused if exposed. Instead of creating a shared database account and keeping its password in configuration indefinitely, an application can request dynamic credentials with a short TTL, use them within the scope of its work, and let the management system revoke them upon expiration.

A lease is neither the secret itself nor a cryptographic key. It is a lifecycle management contract attached to an issued secret. In key management systems, lease thinking also helps limit the duration for which credentials or access to key operations are granted, without replacing the separate lifecycle of key material.

## 1. What Is a Lease?

A lease describes permission to use a resource or secret for a period of time. When issuing a lease, a secret manager or secrets engine may return:

- **Secret data:** the value to use, such as a database username/password or service credential.
- **Lease ID:** a unique identifier to manage the lease, typically used for renewal or revocation.
- **Lease duration (TTL):** the time span the lease remains valid from issuance or renewal.
- **Renewable:** indicates whether the lease is permitted to be renewed.
- **Metadata:** details about role, secrets engine, version, or issuance timestamp depending on the system.

For example, an application needs to connect to a database. Rather than reading a shared password stored for years, the application authenticates to the secret manager using workload identity and requests a set of dynamic login credentials. The secret manager creates a database account per the configured role and returns the credentials alongside a time-bounded lease. When the application no longer needs the credentials, it can revoke the lease; otherwise, the system revokes it when the lease expires according to backend mechanics.

Leases are commonly used with dynamic secrets, though not every secret manager implements the same lease model. Some systems manage static secrets using versions and rotation schedules; some issue short-lived credentials without exposing a separate lease ID. Understand the exact capabilities of the platform in use.

## 2. How Leases Differ from Secrets, Tokens, and Keys

These objects are related but not synonymous:

| Object | Role | Examples |
|---|---|---|
| **Secret** | Confidential value used to authenticate or perform an operation | Database password, API credential |
| **Lease** | Governs duration and lifecycle of an issued secret | 30-minute lease TTL |
| **Lease ID** | Lease identifier used to renew or revoke | ID returned by the secret manager |
| **Access token** | Credential proving permission to call an API or service | OAuth bearer token |
| **Cryptographic key** | Cryptographic material used for encryption, signing, MAC, or key agreement | AES key, HMAC key, private key |

An access token can have its own lifetime, and a lease may be tied to the token that issued it. However, a token's TTL and a lease's TTL are not inherently identical. Revoking an authentication token may stop an application from requesting new secrets, yet it does not always automatically revoke every secret already issued earlier. Conversely, revoking a credential's lease does not necessarily revoke tokens used to call other APIs.

A lease ID is also neither a password nor an access token. It is a lease management identifier. Even so, protect lease IDs from logs and unauthorized personnel because someone with suitable permissions could use it to renew or revoke credentials.

A cryptographic key can be granted via a lease or time-bounded access policy, yet a lease does not change the algorithm, key length, or key material. Lease expiration can block usage permissions or revoke associated credentials; destroying keys, handling copies, and preserving decryption of historical data still require separate key management processes.

## 3. TTL and Expiration Time

**TTL (time to live)** is the duration for which a lease remains valid. If the system issues a lease with a 30-minute TTL, the expected expiration time is issuance time plus 30 minutes. Upon successful renewal, the system returns a new validity duration or updated lease info per its protocol.

Distinguish between:

- **TTL:** validity duration granted in a single issuance or renewal.
- **Expiration time:** expiration timestamp computed by the application or returned by the system.
- **Maximum TTL:** upper bound permitted by policy or the secrets engine for how long a lease can exist.
- **Credential expiry:** separate expiration enforced by the target system for the credential itself.

Lease TTL and backend credential expiration must stay synchronized. If the secret manager considers a lease valid while the database has already disabled the credential, the application can still encounter connection errors. If the backend credential stays valid after the lease expires, the actual abuse window can exceed expectations. Designs must verify actual backend revocation behavior.

Do not simply store a single TTL number and assume the application can use the secret right up to the final second. Server clocks may drift, requests may lag, and target systems may begin rejecting before the timestamp calculated by the application. Schedule refreshes earlier than expiration by a safety margin.

## 4. Dynamic Secrets vs. Static Secrets

Leases are especially valuable when secrets are generated dynamically per workload or session.

| Characteristic | Dynamic Secret | Static Secret |
|---|---|---|
| Issuance | System generates a new credential per role or request | Pre-existing value is stored and distributed |
| Scope | Can be dedicated per application or session | May be shared by multiple consumers if poorly designed |
| Revocation | Can be revoked via the lease | Typically requires rotation or revocation at the source system |
| Lifetime | Usually carries TTL and lease metadata | May have no lease; lifetime governed by separate policy |
| Examples | Temporary database user, short-lived cloud credential | Static API key, long-lived service password |

With dynamic database credentials, the secrets engine can create a dedicated user per role, set SQL privileges and TTL, and revoke the user when the lease ends. This reduces password sharing and enables workload-level traceability.

With static secrets such as vendor-issued API keys, placing the secret into a vault does not make it expire automatically. The secret manager can store versions and trigger rotation reminders, yet the source system must still issue a new key and invalidate the old one. If a platform offers a lease feature for static secrets, verify whether it only limits distribution or actually revokes the credential at the target system.

## 5. Lifecycle of a Lease

A lease typically passes through the following states:

1. **Issue:** the workload authenticates to the secret manager and requests a secret per a role or policy.
2. **Active:** the secret is returned, and the lease has an ID and TTL. The application uses the credential within granted permissions.
3. **Renew:** if the lease is renewable, the workload requests extending usage time prior to expiration.
4. **Revoke:** the application or an administrator proactively requests revoking the lease when the secret is no longer needed or upon suspected exposure.
5. **Expire:** if not renewed, the lease expires and the secrets engine executes the configured expiration action.
6. **Cleanup:** the application clears the secret from memory and closes related connections or resources; the backend confirms the credential has been invalidated within its capabilities.

Not every lease is renewable. A `renewable` field or equivalent metadata indicates this capability. Non-renewable leases must be used within their time limit, requesting a new lease if work must continue.

Some systems allow multiple renewals yet still enforce a **maximum TTL**. Upon hitting that limit, the lease cannot be extended further; the application must request a new credential and switch to it before the old lease expires.

## 6. Issue: Provisioning Secrets with Leases

When requesting a secret, a workload must authenticate using an identity authorized for the right role. Never give an application read access to the entire secret store just because it needs one database credential.

A lease response might conceptually look like:

~~~json
{
  "lease_id": "database/creds/orders/7f31...",
  "lease_duration": 1800,
  "renewable": true,
  "data": {
    "username": "v-orders-ephemeral",
    "password": "<secret-value>"
  }
}
~~~

The example illustrates metadata commonly found in dynamic secret issuance APIs; actual field names and formats depend on the platform. The password value is secret. The lease ID is operationally sensitive metadata and should not appear in public logs.

Upon receiving the response, the application should:

- Verify the request went to the right secret manager over TLS and workload identity was authenticated.
- Verify whether the role, scope, and duration match the job.
- Store the lease ID, TTL/expiration, and `renewable` flag in the lifecycle management component.
- Pass the secret only to the intended consumer, avoiding logs, metric labels, traces, or exceptions.
- Hold the secret in memory only as long as needed.

For database credentials, create roles restricted to the schemas, tables, or operations the application requires. A short TTL cannot compensate for overly broad privileges.

## 7. Renew: Extending a Lease

Renewing requests extending the validity window of an active lease. Applications should renew only when:

- The lease is marked renewable.
- The workload still needs the secret for ongoing work.
- Identity and policy still permit renewal.
- The lease has neither expired nor been revoked.
- The extension stays within secrets engine limits and maximum TTL.

A renewal cycle typically sends the lease ID and extension details per the API, receives the new lifetime, and updates expiration in the lease manager. Never assume a renewal succeeded merely because the request was sent; the application must inspect the response and updated status.

Renew ahead of expiration with a buffer for network latency, processing time, and clock skew. Across multiple instances, add jitter so all workloads do not send renewal requests simultaneously. On transient errors, retry with bounded backoff; never retry indefinitely or keep using a credential after expiration.

Do not renew continuously just to hold a credential forever. Renewal must reflect business need, maximum TTL, and policy. When a task finishes, revoke the lease instead of waiting for TTL.

## 8. Revoke and Expire

**Revoke** is the proactive action of revoking a lease before its TTL elapses. It may occur when:

- The application finishes work early.
- A workload is compromised or loses authorization.
- A secret is exposed or suspected of exposure.
- A credential requires urgent replacement.
- An administrator needs to terminate a consumer's access.

**Expire** occurs when the TTL elapses without lease renewal. The secrets engine or management system executes the configured expiration action, such as deleting a dynamically created database user or revoking an issued credential.

Revoking a lease does not always immediately disconnect all open connections. For example, dropping a database user can prevent new logins while behavior for existing sessions depends on the database and backend revocation mechanism. Applications must close connection pools and handle sessions according to target system policies.

For dynamic credential leases, the backend must support revocation operations. If the secrets engine cannot reach the target system, the credential might not be invalidated on time. Monitor revocation errors, maintain manual remediation procedures, and assess how long the credential actually remains usable.

## 9. Managing Leases in Java Applications

Applications should encapsulate secrets alongside lease metadata in an abstraction. Consumers need the secret, lease ID, expiration, and renewability without duplicating secret manager protocol logic across many places.

The following example illustrates a generic interface. A `SecretLeaseClient` implementation calls the specific secret manager API:

~~~java
import java.time.Instant;
import java.util.Arrays;

public final class LeaseContracts {
    private LeaseContracts() {
    }

    public interface SecretLease<T> extends AutoCloseable {
        T value();

        String leaseId();

        Instant expiresAt();

        boolean renewable();

        @Override
        void close() throws Exception;
    }

    public interface SecretLeaseClient {
        SecretLease<DatabaseCredentials> issueDatabaseCredentials(String role);

        LeaseMetadata renew(String leaseId);

        void revoke(String leaseId) throws Exception;
    }

    public static final class LeaseMetadata {
        private final Instant expiresAt;
        private final boolean renewable;

        public LeaseMetadata(Instant expiresAt, boolean renewable) {
            this.expiresAt = expiresAt;
            this.renewable = renewable;
        }

        public Instant expiresAt() {
            return expiresAt;
        }

        public boolean renewable() {
            return renewable;
        }
    }

    public static final class DatabaseCredentials {
        private final String username;
        private final char[] password;

        public DatabaseCredentials(String username, char[] password) {
            this.username = username;
            this.password = password.clone();
        }

        public String username() {
            return username;
        }

        public char[] passwordCopy() {
            return password.clone();
        }

        public void destroy() {
            Arrays.fill(password, (char) 0);
        }
    }
}
~~~

Example using a lease in a short task:

~~~java
public final class DatabaseJob {
    private DatabaseJob() {
    }

    public static void run(LeaseContracts.SecretLeaseClient leaseClient)
            throws Exception {
        try (LeaseContracts.SecretLease<LeaseContracts.DatabaseCredentials> lease =
                 leaseClient.issueDatabaseCredentials("orders-readonly")) {

            LeaseContracts.DatabaseCredentials credentials = lease.value();
            char[] password = credentials.passwordCopy();

            try {
                connectAndRunQuery(credentials.username(), password);
            } finally {
                java.util.Arrays.fill(password, (char) 0);
                credentials.destroy();
            }
        }
    }

    private static void connectAndRunQuery(String username, char[] password) {
        // Integrate with JDBC or the application's connection pool.
    }
}
~~~

These interfaces are design contracts, not an implementation for a specific provider. A `close()` implementation needs documented revocation behavior, clear error handling, and must not lose lease tracking if revocation fails. In long-running systems, do not hold a `try-with-resources` block open indefinitely; run a dedicated lease manager to monitor expiration, renew, and revoke when the workload stops.

On renewal, the application must replace lease state from the new response and transition consumers to new credentials if the backend re-issues values. Never keep using stale credentials merely because the lease ID remained the same. Post-renewal behavior depends on the secrets engine and must be verified in the adapter.

A lease manager might apply the following logic:

~~~java
if (!activeLease.renewable()) {
    throw new IllegalStateException("Lease is not renewable");
}

LeaseContracts.LeaseMetadata metadata =
    leaseClient.renew(activeLease.leaseId());

if (!metadata.expiresAt().isAfter(clock.instant())) {
    throw new IllegalStateException("Lease already expired after renewal");
}

activeLeaseMetadata = metadata;
~~~

This snippet only illustrates updating metadata after renewal; in production, verify renewability, handle network errors, enforce renewal limits, replace credentials if the backend returns new values, and synchronize state across instances.

## 10. Lease Managers and Connection Pool Coordination

An application may serve many concurrent requests while sharing one leased credential set. In that case, the lease management component must coordinate credential lifecycles with the connection pool.

Key principles:

- Store expiration and initiate renewal ahead of expiry by a configured safety margin.
- Assign only one thread or instance to renew a given lease, avoiding unnecessary concurrent renewals.
- After receiving new credentials, update the pool safely; avoid dropping connections currently serving requests if policy allows draining.
- Stop opening new connections with old credentials when nearing expiration or upon revocation.
- When a lease is revoked, close or evict connections and caches depending on that credential.
- Upon application shutdown, attempt to revoke the lease and clear secrets in memory; if revocation fails, emit a security event for administrative handling.

In multi-replica environments, each replica can hold its own lease, or a replica group can share a lease. Dedicated leases provide stronger permission isolation and traceability, at the cost of more credentials and higher secret manager load. Shared leases reduce volume, yet expand the blast radius and complicate recovery if one replica is compromised. Choose based on isolation requirements and backend capacity.

## 11. Error Handling and Edge Cases

| Scenario | Risk | Mitigation |
|---|---|---|
| Secret manager unresponsive on issue | Application lacks new credentials | Never fall back to image-embedded credentials; return errors or use an approved fallback mechanism |
| Transient renewal failure | Lease may expire before recovery | Retry with backoff within a safety window; alert as expiration nears |
| Lease not renewable | Application loses access when TTL ends | Request a new lease and transition consumers before old lease expires |
| Lease already expired | Credentials may be rejected by backend | Request a new lease; stop using old credentials |
| Revocation fails | Credentials may remain valid at backend | Log lease, retry under control, and alert for handling |
| Workload crashes before revoking | Lease persists until TTL expires | Use reasonable TTLs, monitor orphaned leases, and rely on backend cleanup |
| Credential renewed yet pool keeps old credential | New connections may fail | Update pool and drain connections per policy |
| Workload clock skew | Renewal happens too late or too early | Use server-returned timestamps, synchronize clocks, and set safety margins |

Never fall back to a broad-privilege unmanaged static credential during secret manager outages. Any fallback mechanism must be pre-designed with least privilege, expiration bounds, and separate auditing. For sensitive systems, failing closed can be safer than continuing with an unmanaged secret.

## 12. Leases in Key Management Systems

Leases are most commonly discussed when issuing dynamic secrets, yet time-bounding access is also valuable in key management:

- Granting permission to use a key for a bounded duration or session.
- Issuing short-lived credentials for workloads calling a KMS.
- Issuing temporary certificates or credentials for a workload.
- Limiting how long an application can access a private key or execute signing operations.

However, distinguish an **access permission lease** from a **key's lifecycle**. When an access lease expires, an application may lose permission to call the KMS while the underlying key continues to exist for other authorized workloads. When a dynamic database credential lease expires, the credential may be revoked, which has nothing to do with destroying an AES key protecting data.

For encryption keys, revocation or destruction must consider dependent data. Deleting keys too early can render backups or stored data undecryptable. For private signing keys, terminating signing rights does not mean deleting published public keys; old public keys may still be needed to verify earlier signatures.

## 13. Monitoring and Auditing Leases

A lease system must provide observability across its lifecycle from issuance to revocation/expiration. Record enough metadata for investigation:

- Lease ID or an identifier masked/encrypted per policy.
- Requesting workload identity and role.
- Secrets engine or source system.
- Issuance time, TTL, renewal times, and expiration time.
- Outcomes of renewal, revocation, and cleanup.
- Revocation reasons or backend errors.
- Whether consumers or connection pools switched to new credentials.

Never record secret values, passwords, access tokens, or private keys in audit logs. Lease IDs should also not appear in public logs or widely accessible metric labels. Use a masked identifier or dedicated correlation ID to link events.

Useful metrics include active lease counts, leases nearing expiration, failed renewals, failed revocations, leases surviving past expected TTL, and uncleaned dynamic credentials. Alerts should route to responsible operators.

## 14. Common Mistakes and How to Prevent Them

| Mistake | Consequence | Prevention |
|---|---|---|
| Treating lease ID as secret value or access token | Wrong APIs and privilege boundaries used | Distinguish lease IDs, secret data, and authentication tokens |
| Ignoring TTL | Workload uses expired credentials | Track expiration and refresh ahead of deadline |
| Renewing every lease indefinitely | Credentials live longer than needed | Tie renewals to business need and maximum TTL |
| Skipping `renewable` checks | Sending renewal calls for non-renewable leases | Check metadata before renewing |
| Deleting secret from memory without revoking | Credentials can remain valid at backend | Revoke lease and verify cleanup |
| Revoking while keeping old connection pools | Connections or requests continue using old credentials | Drain/close pools per backend policy |
| Sharing one lease across too many workloads | Hard to attribute and expands blast radius | Issue leases per workload or cleanly bounded group |
| Ignoring revocation errors | Orphaned leases persist until TTL or longer if backend fails | Controlled retries, alerts, and cleanup procedures |
| Assuming every secret manager implements leases | Design relies on nonexistent features | Verify provider and secrets engine semantics |
| Confusing access leases with key destruction | Premature key deletion or false belief a key was destroyed | Manage access rights and key lifecycles separately |

## 15. Secure Implementation Principles

- Prefer dynamic credentials with short TTLs and least privilege for workloads when supported by backends.
- Authenticate workloads before issuance; allow requesting only appropriately scoped roles and secrets.
- Track lease ID, TTL, expiration, and `renewable` in a lease manager; protect management metadata.
- Renew ahead of expiration with a safety margin, backoff, and jitter; respect maximum TTL.
- Revoke promptly when work completes or secret exposure is suspected; do not merely clear values from memory.
- Coordinate leases with connection pools, caches, sessions, and credential consumers.
- Monitor renewals, revocations, expirations, and cleanup; maintain procedures for when backends fail to revoke credentials.
- Never use broad-privilege static fallback credentials without dedicated policy and controls.
- Separate credential or access leases from cryptographic key lifecycles.
- Test workload crashes, secret manager disconnects, lease expirations, and rotations in multi-replica environments.

Secret leases bound how long a credential is permitted to exist and establish a lifecycle mechanism supporting renewal or revocation. A lease's value depends on the secrets engine actually revoking the credential at the target system, applications tracking TTL accurately, and consumers transitioning safely. When combined with workload identity, least privilege, auditing, and key management practices, systems shrink secret exposure windows and limit impact when credentials are compromised.
