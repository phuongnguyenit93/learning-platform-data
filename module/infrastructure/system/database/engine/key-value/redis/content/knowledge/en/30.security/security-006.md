# Password, Certificate, and Secret Rotation Management

Redis often sits between applications and heavily accessed data: sessions, caches, queues, counters, Sorted Set rankings, and event Streams. When Redis supports those workloads, **passwords, TLS certificates, and infrastructure secrets** must never be treated as static one-time config lines left untouched for years. Secrets can leak through config files, container images, logs, CI/CD systems, shared admin accounts, or developer laptops; certificates can expire right as Sentinel promotes a primary; and rotating a password on the primary while forgetting a replica can halt replication.

This lesson belongs to the **Security** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module: understanding Redis as a key-value database with String, Hash, Set, Sorted Set, Streams, TTL, and persistence, deployed alongside Java clients, replication, Sentinel/Cluster, and monitoring. The focus here is **lifecycle management** of authentication material, not just `AUTH` syntax. We will design policies spanning creation, provisioning, usage, auditing, rotation, revocation, and recovery when changes fail.

> **Technical scope:** examples primarily target modern Redis Open Source with ACLs (Redis 6+), TLS compiled/supported since Redis 6, Sentinel ACL since Redis 6.2, and per-build TLS capabilities. Redis Cloud/Redis Software/managed services may use separate management APIs, disallowing many `ACL SETUSER` or `CONFIG SET` commands available in Redis OSS. Names like `NEW_SECRET`/`OLD_SECRET` below are **placeholders**, never passwords for use outside a learning environment.

## 1. Learning objectives

After this lesson, you can:

1. Distinguish application passwords, ACL users, replication, Sentinel, Redis Cluster, TLS private keys, and CA trust.
2. Design dedicated per-service identities following **least privilege**, without sharing a full-privilege `default` account.
3. Understand `AUTH username password`, `ACL SETUSER`, `ACL GETUSER`, `ACL LIST`, `ACL DRYRUN`, `ACL LOG`, and how to protect sensitive outputs.
4. Understand ACL syntax `>password`, `<password`, `#SHA256`, `!SHA256`, `resetpass`, and multiple coexisting passwords.
5. Plan **add → distribute → switch → verify → revoke** for zero-downtime credential rotation.
6. Distinguish secret rotation via **two passwords on one user** vs. **versioned users** with equivalent permissions.
7. Configure TLS server, CA trust, mutual TLS (mTLS), SAN/hostname verification, and TLS for replication/Cluster/Sentinel.
8. Design certificate lifecycles with validity periods, alerts, overlap windows, and CA rollovers.
9. Recognize the risks of updating only one Redis primary while overlooking replicas or Sentinels eligible for promotion.
10. Configure Java/Jedis or Lettuce to load secrets from managed stores, replace connection pools post-rotation, and test new connections.
11. Identify `NOAUTH`, `WRONGPASS`, `NOPERM`, TLS handshake failures, and post-failover privilege errors.
12. Write runbooks for secret rotation, leak response, and isolated rotation testing.

## 2. Threat model: which secrets must be protected?

Not every "Redis password" shares the same privileges or impact upon exposure.

| Component | Purpose | Where used | Risk if exposed |
| --- | --- | --- | --- |
| **Application Redis ACL user** | Read/write service keys | Java service → Redis data node | Reading or altering data within ACL scope |
| **Admin ACL user** | Manage users, config, failover | Operator/automation → Redis | Server takeover, altering security policy |
| **Replication credential** | Replica authenticates to primary | Replica → Primary | Abusing replication protocol, data leakage |
| **Sentinel monitor credential** | Sentinel monitors and coordinates data nodes | Sentinel → Redis primary/replica | Topology manipulation, control-plane takeover |
| **Sentinel mesh credential** | Sentinel talks to peer Sentinels | Sentinel ↔ Sentinel | Spoofing or tampering with control plane |
| **Sentinel discovery credential** | App discovers primary | Java → Sentinel | Metadata reads; disruption if over-privileged |
| **TLS private key** | Proves TLS endpoint identity | Redis/Sentinel/client | Endpoint impersonation if paired with cert/trust chain |
| **CA private key** | Signs peer-trusted certificates | PKI system, never placed in Redis | Mass issuance of fraudulent certificates |
| **CA trust bundle** | Trusts issuing CAs | Redis/Sentinel/Java | If tampered, may accept malicious CAs |
| **Secret manager token/identity** | Fetches secrets from vault | Workload/operator | Exposes secrets beyond a single Redis |

### 2.1. Separating data plane and control plane

```mermaid
flowchart TB
    J["Java app"] -->|"Redis user + TLS"| P["Redis primary"]
    P -->|"Replication stream TLS"| R["Redis replica"]
    R -->|"Replica user + TLS"| P
    J -->|"Discovery user + TLS"| S1["Sentinel S1"]
    S1 -->|"Monitor user + TLS"| P
    S1 -->|"Monitor user + TLS"| R
    S1 <-->|"Mesh user + TLS"| S2["Sentinel S2"]
    V["Secret manager / PKI"] -.->|"Delivers secret/cert via authorized identity"| J
    V -.->|"Delivers secret/cert"| S1
    V -.->|"Delivers secret/cert"| P
```

The **data plane** processes `GET`, `SET`, `HSET`, `XADD`...; the **control plane** handles discovery, replica sync, Sentinel failover, and configuration. Protecting only the Java password while leaving Redis admin/Sentinel open to the network still leaves a severe vulnerability.

### 2.2. Common leak paths

- Passwords hardcoded in Java source, `application.yml`, test fixtures, or Git history.
- Transmitting passwords over HTTP/plaintext Redis connections instead of TLS.
- Passing passwords directly in shell arguments and exposing them via history/process lists.
- Overly broad read permissions on `redis.conf`, `sentinel.conf`, ACL files, or backups.
- Environment variables printed into crash dumps, debug endpoints, or support bundles.
- Kubernetes Secret YAML committed to repositories; **base64 is not encryption**.
- Certificate private keys baked into container images or unprotected shared filesystems.
- CI/CD logs, command traces, APM metadata, or `CLIENT LIST`/application logs containing connection strings.
- `default` account with `nopass +@all ~* &*` still enabled after deploying ACLs.
- Overly broad secret-manager tokens granted to workloads: permitted to read secrets of unrelated services.

A sound policy must restrict both **how secrets can be obtained** and **what each secret permits**.

## 3. Redis AUTH and ACLs since Redis 6

Redis ACL creates named users with permissions by command, key pattern, and Pub/Sub channel pattern. Applications authenticate via:

```redis
AUTH app_orders <APP_ORDERS_SECRET>
```

In RESP3, clients can use `HELLO 3 AUTH username password` where supported. Most Redis Java clients provide username/password options in connection configs; **you do not need to send raw `AUTH` for every `GET`**.

### 3.1. Principle of least privilege

A service that only reads/writes `orders:*` keys must not receive:

```text
user app_orders on nopass ~* &* +@all
```

Instead, an ACL model (illustrative, created in test Redis via an admin connection):

```redis
ACL SETUSER app_orders reset on >APP_ORDERS_SECRET ~orders:* resetchannels -@all +get +set +del +expire
```

Explanation:

- `reset` clears all previous rules before rebuilding — **risky if modifying a production user with live connections**.
- `on` enables the user; `>...` adds a password stored server-side as a SHA-256 hash.
- `~orders:*` allows only matching keys, **not JSON field-level filtering**.
- `resetchannels` disallows Pub/Sub channels for the user.
- `-@all` blocks all commands initially; `+get +set +del +expire` grants strictly approved commands.

If read-only suffices:

```redis
ACL SETUSER app_orders_ro reset on >READ_ONLY_SECRET ~orders:* resetchannels -@all +get +mget +exists +ttl
```

This is a simple pattern; `MGET` can touch multiple keys, requiring verification of **all keys** in the namespace plus Redis Cluster same-slot constraints. Actual commands required by a Java library also depend on client handshakes, health checks, transactions/pipelines, and version.

### 3.2. Watch out for `>` and `<` in shells

Inside an **interactive `redis-cli`** session, ACL rule `>PASSWORD` is a single argument. Copying directly:

```bash
redis-cli ACL SETUSER app_orders >APP_ORDERS_SECRET
```

into a shell causes `>` to be interpreted as **shell output redirection**, failing to send the password rule properly. Never do this. Use an admin mechanism that passes arguments safely and masks secrets, avoiding exposing secrets in shell history or process lists.

### 3.3. Never share one user across all roles

Split users by purpose, for example:

| Redis ACL user | Where used | Permissions |
| --- | --- | --- |
| `app_orders` | Java orders service | `~orders:*` and needed commands |
| `app_cache_read` | Query service | Read-only keys `~cache:*` |
| `redis_replica` | Replicas | `+psync +replconf +ping` per version/config |
| `redis_sentinel_monitor` | Sentinels | Minimal monitor/failover commands, hello channel |
| `redis_ops_admin` | Controlled administration | Needed ACL/CONFIG commands; restricted users and network |

**Operators must not use app credentials** to run `ACL SETUSER`, and applications must never receive `+config`, `+acl`, `+debug`, or `+module` merely for debugging convenience.

## 4. Understanding ACL password rules

Redis allows one user to hold **multiple valid passwords simultaneously**, providing a very useful rotation mechanism. Understand the exact syntax before using it.

| Rule | Effect |
| --- | --- |
| `>plaintext` | Adds a plaintext password to the valid password list; Redis stores its hash |
| `<plaintext` | Removes a plaintext password from the valid password list |
| `#SHA256_HEX` | Adds a precomputed SHA-256 hash |
| `!SHA256_HEX` | Removes the matching SHA-256 hash |
| `resetpass` | Deletes all passwords and removes `nopass` status |
| `nopass` | Allows login without password: **dangerous with sensitive data** |
| `on`/`off` | Enables/disables login for the user; turning off does not automatically kill authenticated connections |
| `reset` | Resets all permissions, patterns, passwords, and state; **not just password change** |

### 4.1. Redis stores hashes, yet passwords remain shared secrets

When added via `>plaintext`, Redis stores a SHA-256 hash and may display it in `ACL GETUSER`/`ACL LIST`. **Never confuse "server does not store plaintext" with "no need to protect `AUTH` connections."** Any client knowing the plaintext can still log in while the user holds rights.

The SHA-256 hash Redis uses here acts as a verifier for high-entropy secrets, **not slow password hashing designed for human passwords**. Always use **sufficiently long random tokens**, never short guessable passwords just because "Redis hashes them."

### 4.2. ACL SETUSER appends rules

Suppose a user already has `+get` and pattern `~orders:*`; the command:

```redis
ACL SETUSER app_orders >NEW_SECRET
```

only **adds a password** without removing the old password or resetting command/key patterns. This allows gradual client cutover to the new secret.

Using:

```redis
ACL SETUSER app_orders resetpass >NEW_SECRET
```

destroys the old password **immediately** with zero overlap; new/reconnecting clients using the old secret will fail login. That fits **emergency revocation post-compromise** or the end of an approved rollout, **never step one** of a zero-downtime rotation.

### 4.3. Setting a user off does not automatically kick all clients

In Redis, `ACL SETUSER some_user off` causes new logins to fail, while **previously authenticated connections can keep running**. `ACL DELUSER` disconnects authenticated connections of the deleted user; operators can also use `CLIENT KILL USER user` after evaluating impact.

Thus, never claim "changing the password immediately cuts off all connections using the old secret." During leak response, plan both **credential revocation** *and* **closing untrusted connections**, while restoring legitimate applications.

### 4.4. Redis 6/7/8 and managed services

The rules above apply on Redis OSS. Some managed Redis services restrict subcommands and user/password management; for example, Redis Software has its own API/UI and disallows `ACL SETUSER` via data endpoints in the same OSS manner. Verify the exact **Redis product and version** before applying any runbook.

## 5. Designing a secret's lifecycle

A secret has more than two states ("created" and "changed"). Manage it as a lifecycle object:

```mermaid
flowchart LR
    A["Generate random secret"] --> B["Store in secret manager"]
    B --> C["Provision to server"]
    C --> D["Deploy client / validate new connection"]
    D --> E["Monitor adoption"]
    E --> F["Revoke old secret"]
    F --> G["Audit and close rotation"]
    E -->|"Failure"| H["Rollback / controlled recovery"]
    H --> D
```

### 5.1. Generate: require high entropy and a secure random source

A Redis application secret should be a **random string generated from a CSPRNG**, long enough to resist online guessing or offline analysis if hashes leak. Redis OSS provides:

```redis
ACL GENPASS 256
```

This generates a random password with requested entropy (default 256 bits if omitted). Its output is a **real secret**, not harmless numbers; if run in an admin session, never paste it into public tickets/logs. An organization-approved secret manager/KMS or CSPRNG can also generate secrets instead of Redis.

**Never generate** secrets from timestamps, hostnames, user emails, weak PRNGs, or reuse passwords from test environments in production.

### 5.2. Store: restrict access by workload identity

A secret record should include metadata:

| Field | Illustrative example |
| --- | --- |
| Secret ID | `/prod/orders/redis/app-credential` |
| Owner | Orders Team + SRE |
| Scope | Production Redis Cluster, keys `orders:*` |
| Consumer | Java orders application |
| Rotation version | `v17` |
| Creation time | Audited issuance timestamp |
| Expiration policy | Per org standard and event schedule |
| Rollback version | Old version kept only during controlled overlap |
| Review | Approver and privilege verification evidence |

The secret manager may be Vault, a cloud secrets service, or an internal equivalent. What matters is not the product name, but **identity + policy + audit + versioning + rotation**.

### 5.3. Distribute: avoid copying secrets across many channels

Deliver secrets to workloads via identity-scoped mechanisms, such as:

- Processes with workload identity authorized to fetch an exact secret subset.
- Kubernetes ServiceAccount and workload identity with RBAC/secret-store integration.
- Read-only mounted files scoped to the service account.
- Java runtime loading secrets via a controlled plugin/provider.

Never send plaintext in group chats, unprotected emails, public tickets, or build artifacts. If environment variables must be used, remember they can leak via debug tooling, process introspection, or runtime logs.

### 5.4. Use: protect secrets while in use

- Connect to Redis/Sentinel only over trusted networks, preferring TLS.
- Never log connection URIs containing usernames/passwords.
- Restrict debug dumps, heap dumps, support bundles, and `/proc` access.
- Never place secrets in metric labels or traces.
- Do not let unrelated components in a pod read the secret file.
- Every microservice uses its own account; never share a `redis-admin` password across all apps.

### 5.5. Revoke: revoke everywhere and clean up traces

A rotation is complete only when:

1. Redis/servers no longer accept the **old credential** for new logins.
2. Untrusted old connections have been handled per policy.
3. Old secret manager versions are revoked/disabled appropriately.
4. Deployments and CI/CD no longer reference the old secret.
5. Restart, reconnect, and failover scenarios all use the new version.
6. Audit evidence records changes, verification, and approvers.

If the old password still works against another replica, rotation is **incomplete** even if clients connect to the primary with the new password.

## 6. Zero-downtime password rotation: two passwords on one ACL user

This is the baseline pattern when Redis OSS supports multiple passwords per user and you prefer not changing the username used in Java.

### 6.1. Scenario

The `orders-service` application logs into Redis with:

```text
username = app_orders
password = OLD_SECRET
```

Goal: transition all instances to `NEW_SECRET` **without freezing all requests simultaneously**.

### 6.2. Step 0 — Preconditions

- Dedicated admin user and verified emergency access path.
- Complete inventory of Redis **primaries + replicas + promotable nodes**.
- Knowledge of how ACLs persist: `aclfile`, inline `user` config, management API, or managed service.
- New secret generated in secret manager, never hardcoded.
- Metrics covering auth errors, timeouts, Redis clients, and business requests.
- Mechanism to redeploy Java or reinitialize connection pools.

### 6.3. Step 1 — Add the new password before removing the old one

In an **interactive `redis-cli` in a test environment** or via an admin API passing arguments safely:

```redis
ACL SETUSER app_orders >NEW_SECRET
```

Because `ACL SETUSER` accumulates rules, both `OLD_SECRET` and `NEW_SECRET` become valid when both are present on the user. Do not alter command/key patterns in this step.

**Redis Cluster:** ACLs live per Redis process; provision changes to **every node the app may dial**, never assuming creating a user on one primary syncs to others. **Sentinel:** since replicas can become primary, add the new user and password on replicas too before switching clients.

### 6.4. Step 2 — Test new logins, not just already-open connections

Open a **new connection** from a test client configured with TLS/CA/username and the new secret:

```bash
redis-cli --tls \
  --cacert /secure/redis-ca.crt \
  --user app_orders --askpass \
  -h redis-primary.internal -p 6379 PING
```

Enter the new secret at the secure prompt. If the server requires mTLS, add valid `--cert` and `--key`. Verify an **allowed** command on a test namespace, and test a **denied** command to catch over-granted privileges.

A `PING` over a pre-existing live connection **does not prove the new credential can `AUTH`**, because that session was already authenticated.

### 6.5. Step 3 — Switch the application to the new secret version

- Secret manager marks the new version active for the workload.
- Update deployment/secret mounts or reload client configs.
- Recreate/reconnect **pool connections** so they `AUTH` with the new password.
- Canary roll out, then expand instance share; monitor Redis `WRONGPASS`/`NOPERM`, app P99, and failed requests.
- Test reconnects after network drops, failover, and container restarts.

Never assume a **running connection pool automatically picks up a new password** just because an environment variable or mounted file changed.

### 6.6. Step 4 — Confirm no consumers still need the old password

Keep the overlap window bounded and observable. Do not inspect only the main app deployment; check:

- Background workers, cron jobs, Lambda/serverless instances.
- Clients reading from replicas.
- Idle standby sites.
- Operational tooling and canary tests.
- Infrequently active services that reconnect during incidents.

If uncertain whether revocation is safe, build an inventory of remaining consumers using the old credential and own the impact before revoking.

### 6.7. Step 5 — Remove the old credential

In an authorized admin environment, Redis ACL provides:

```redis
ACL SETUSER app_orders <OLD_SECRET
```

Syntax `<...` deletes the matching plaintext password. Note: **this is an ACL rule**, not a comparison operator or shell redirect; send it via a client/API passing arguments properly.

Instead of re-transmitting the old secret's plaintext, admins can use `!<SHA256_HEX>` to remove the known hash per approved workflows. Never paste hashes into unprotected tickets: they are credential verification material requiring careful handling.

After this step, **new** connections using `OLD_SECRET` are rejected. However, **previously authenticated connections may stay active**; if security risk is high, plan to sever/restart untrusted connections.

### 6.8. Step 6 — Persist and verify

Inspect:

```redis
ACL GETUSER app_orders
ACL LOG 10
```

Check hash list/password count and user permissions, **never dumping full hash lists into public logs**. Run the appropriate ACL save mechanism (`ACL SAVE` for external `aclfile`, or re-sync config management per deployment source).

Test across **all Redis nodes** and across failover/restart cases. Finally close the incident/change record with timestamp, scope, test results, old password revocation, and expiration time.

### 6.9. Should connections be killed immediately after Step 5?

If the goal is **routine rotation** and trusted clients have switched, old connections can cycle out naturally via rollout/pool restarts. If the goal is **response to compromise**, connections authenticated with the old secret may belong to an attacker; removing the password alone is insufficient. In that case, consider killing connections by user, IP, client name, or process, noting **`CLIENT KILL USER app_orders` also disconnects new clients using the same username**. Coordinate rollback and business SLAs.

## 7. Rotating with versioned users: changing the username as well

When you need to **revoke all connections of the old user** with minimal disruption to the new user, a solid strategy is creating a new versioned account:

```text
app_orders_v17  -> OLD_SECRET
app_orders_v18  -> NEW_SECRET
```

### 7.1. Create the new user with matching approved permissions

```redis
ACL SETUSER app_orders_v18 reset on >NEW_SECRET ~orders:* resetchannels -@all +get +set +del +expire
```

Never grant `+@all` just to skip permission matching. Compare old ACLs and new policies against the approved command/namespace list, test real reads/writes in a **test environment**, then deploy `v18`.

### 7.2. Gradual transition

1. Provision `v18` across the full topology.
2. Verify fresh logins over TLS, key restrictions, and client reconnects.
3. Roll out Java `v18` via canary/rolling updates.
4. Monitor `v17` consumers and confirm zero clients still need `v17`.
5. Revoke `v17`.

In Redis OSS:

```redis
ACL SETUSER app_orders_v17 off
```

blocks new `AUTH` logins yet **does not automatically close all old connections**. When ready and authorized:

```redis
ACL DELUSER app_orders_v17
```

Per Redis behavior, deleting a user disconnects connections authenticated as that user. This is an impactful action, so perform it only after `v18` is fully verified.

### 7.3. Comparing the two strategies

| Criterion | One user, two overlapping passwords | Versioned users |
| --- | --- | --- |
| Client username must change | No | Yes |
| Multi-version app rollout | Easy | Easy if client config is flexible |
| Distinguish v17/v18 connections via ACL user | Hard | Clear |
| Revoke old version's connections | May impact new users too | Can sever old user independently |
| Update permissions simultaneously | Not recommended | Can build newly reviewed permissions |
| Managed Redis compatibility | Depends on multi-password support | Depends on user creation/deletion API |
| Risk | Old sessions remain under same username | Config/user sprawl if cleanup forgotten |

**Decision:** for routine rotation with minimal app changes, multi-password mode works well. When strong audit separation and decisive connection revocation are needed, versioned users are easier to control. Both require **server-side provisioning before client-side switching**.

## 8. ACL persistence and consistency across restarts

A subtle bug occurs when Redis accepts `ACL SETUSER`, yet reverts to the old state upon restart. Because ACL users can live in the config file or an **external ACL file**, identify the **source of truth**.

### 8.1. External ACL file

Example:

```conf
aclfile /secure/redis/users.acl
```

In `aclfile` mode, after updating via `ACL SETUSER` and verifying, run `ACL SAVE` to persist current rules to the ACL file when authorized. `ACL LOAD` reloads the file's contents, **potentially overwriting live ACL state**; never run it casually on production.

```redis
ACL SAVE
```

Never grant normal applications `ACL SAVE` or `ACL LOAD`. Files storing user definitions and password hashes need least-privilege read/write permissions and proper backups.

### 8.2. Inline user rules in redis.conf

Some deployments store `user` directives in `redis.conf` or configuration management tools. Persistence depends on startup config and your Redis version's `CONFIG REWRITE` policy. **Do not treat `ACL SAVE` as universal when no `aclfile` exists**, and avoid uncontrolled manual config edits that overwrite runtime changes.

If using IaC/GitOps, after rotation:

- Update managed config or secret references—**never commit plaintext**.
- Restart a replica/canary node to verify users persist.
- After failover, confirm clients still authenticate to the new primary.
- Keep an audit trail linking secret manager versions to running ACL state.

### 8.3. Never assume ACLs replicate via Redis replication

Replication streams dataset data/commands, **not a mechanism to deploy uniform users/secrets across the entire Redis topology**. Provision ACLs per node via management tooling and verify each candidate primary.

A rotation changing ACLs on P while forgetting R can appear healthy until R is promoted and apps suddenly fail with `WRONGPASS` or `NOPERM`.

## 9. TLS: server certificates, private keys, and CA trust

Redis supports TLS since Redis 6 when compiled with TLS support. TLS encrypts and authenticates Redis client/data connections, replication, Cluster bus, and Sentinel per configuration.

### 9.1. TLS server configuration

A test Redis data node can be configured as:

```conf
port 0
tls-port 6379
tls-cert-file /secure/redis/tls/server.crt
tls-key-file /secure/redis/tls/server.key
tls-ca-cert-file /secure/redis/tls/trusted-ca-bundle.crt
tls-auth-clients yes
```

| Directive | Meaning |
| --- | --- |
| `port 0` | Disables plaintext listener |
| `tls-port 6379` | Opens TLS listener on chosen port |
| `tls-cert-file` | Server's certificate |
| `tls-key-file` | Private key matching certificate |
| `tls-ca-cert-file` | CA bundle for verifying peers |
| `tls-auth-clients yes` | Requires client certificate authentication (mTLS) |

When both `port 6379` **and** `tls-port 6380` are active, Redis still exposes a **plaintext** listener on 6379. "TLS is enabled" does not mean all traffic uses TLS. If TLS-only is the goal, verify actual listeners, firewalls, and routes.

### 9.2. CA is not a server certificate

A PKI comprises:

```text
CA certificate + CA private key  -> signs leaf certificates
Redis server certificate + private key -> Redis proves identity
Java client certificate + private key -> Java proves identity under mTLS
CA trust bundle -> Java/Redis verifies peers
```

**The CA private key must never sit on Redis servers or Java pods** for normal request handling. Keep it inside a protected PKI/HSM with tightly controlled, audited signing rights.

### 9.3. SAN/hostname verification

Suppose Java connects to `redis-primary.internal`. Redis's certificate must carry an appropriate SAN, e.g.:

```text
subjectAltName = DNS:redis-primary.internal
```

If Sentinel returns `10.20.0.12` after failover while the promoted replica's certificate lists only `DNS:redis-replica-2.internal`, a client properly validating identity rejects the handshake when connecting by IP without a matching IP SAN.

Solutions:

- Issue certificates with SANs matching actual names/addresses clients use.
- Configure Redis/Sentinel to announce stable hostnames and DNS where supported by clients.
- Test the **new primary after failover**.

Never "fix" this by disabling hostname checks or installing trust-all certificate verifiers in production.

### 9.4. mTLS and Redis ACL are two separate layers

With `tls-auth-clients yes`, Redis defaults to requiring a client certificate verified by a trusted CA. After the TLS handshake, the application **must still `AUTH` to Redis** per ACL policy.

| TLS | Redis ACL | Outcome |
| --- | --- | --- |
| Certificate verification fails | Never reaches ACL | TLS handshake error |
| TLS succeeds | Wrong username/password | `WRONGPASS` or `NOAUTH` |
| TLS succeeds | Auth valid yet lacks `GET`/key right | `NOPERM` |
| TLS succeeds | User and command/key granted | Operation processed per server state |

`tls-auth-clients no` removes the client certificate requirement; **it does not disable ACL**. Use it only when your organization accepts server-auth-only TLS backed by appropriate authentication/network policies.

## 10. Secure certificate issuance and storage workflow

Certificate rotations fail more often due to PKI mistakes than Redis bugs. A valid certificate requires:

- **SAN** matching the actual DNS/IP used.
- **Validity window**: neither expired nor starting in the future due to clock skew.
- Valid **signature and intermediate CA chain**.
- **Key Usage / Extended Key Usage (EKU)** matching server/client TLS roles.
- **Private key** matching the certificate with org-approved algorithm/key size.
- **Trust bundle** on peers containing the matching CA.
- Automated re-issuance and pre-expiry alerting.

### 10.1. Recommended file layout

```text
/secure/redis/tls/
  server.crt            # public cert + required chain
  server.key            # private key - readable only by Redis service account
  trusted-ca-bundle.crt # public CA certificates
```

`server.key` should be delivered via secret volume/mount with minimal permissions, such as Unix mode `0600` owned by the Redis user where applicable. Config files holding credentials like `redis.conf`/`sentinel.conf` or `users.acl` must never be world-readable either.

**Never place private keys in Docker images, Git repos, CI artifacts, unencrypted backups, or support bundles.** When mounting Kubernetes Secrets, protect RBAC, encryption at rest, namespace isolation, and mount permissions; base64 encoding alone provides zero secrecy.

### 10.2. Never self-sign production CAs just for convenience

In a lab, a self-signed CA helps teach TLS. Production requires:

- Organization- or provider-managed PKI.
- Approved cert issuance/revocation processes.
- CA trust distribution and audit logs.
- Separation between cert-issuing rights and workload access rights.
- Recovery plan if a CA is compromised.

Never share one cert and private key across **all** Redis nodes/Java services if that violates distinct-identity principles; one node's key compromise should not force equal exposure on all others.

### 10.3. Server certificates vs. client certificates

In mTLS:

- Redis servers need certificates so clients verify server identity.
- Java/replicas/Sentinels may need client certificates trusted by servers.
- DNS/SAN is verified in the **server** role against the dialed endpoint.
- Reusing one keypair for both server and client depends on EKU/PKI policies; never assume any cert works bidirectionally.

For example, a Redis replica connecting to a primary over TLS needs `tls-replication yes` and matching cert/CA if the primary enforces mTLS. Rotating certs on the primary while forgetting the replica can break replication.

## 11. TLS for replication, Sentinel, and Redis Cluster

Applications are not the only peers. Configure TLS across every transport path.

### 11.1. Replication

In replica configuration:

```conf
replicaof redis-primary.internal 6379
masteruser redis_replica
masterauth <REPLICA_SECRET>
tls-replication yes
```

`tls-replication yes` makes the replica use TLS for outbound replication links; matching certs/trust are still needed if the primary uses mTLS. `masteruser`/`masterauth` are **replication Redis ACL credentials**, not TLS private keys.

### 11.2. Redis Cluster

For TLS-enabled Redis Cluster, configure:

```conf
tls-cluster yes
```

`tls-cluster yes` applies TLS to the Cluster bus and corresponding cross-node connections. Beyond the data port, Cluster uses a **bus port**, announce addresses, and routing that must be verified. A Cluster with Java → Redis TLS yet a plaintext or broken inter-node bus fails uniform protection goals.

### 11.3. Sentinel

Sentinel inherits many Redis TLS/network parameters. In TLS deployments, configuration typically includes:

```conf
port 0
tls-port 26379
tls-cert-file /secure/sentinel/tls/sentinel.crt
tls-key-file /secure/sentinel/tls/sentinel.key
tls-ca-cert-file /secure/sentinel/tls/trusted-ca-bundle.crt
tls-auth-clients yes
tls-replication yes
```

Per Redis docs, `tls-replication` also determines whether Sentinel uses TLS when connecting to monitored Redis nodes and peer Sentinels. Verify version capabilities, announced hostnames, and TLS identities across all three endpoint groups.

### 11.4. Matrix that must PASS before swapping certs

| Connection | Username/secret | TLS identity that must match |
| --- | --- | --- |
| Java → Redis primary | App data ACL user | Current primary, and promotable nodes |
| Java → Sentinel | Sentinel discovery user | Every Sentinel endpoint the client may query |
| Sentinel → Redis | Monitor ACL user | Redis primary + replicas |
| Sentinel ↔ Sentinel | Mesh ACL user | All Sentinel peers |
| Replica → Primary | Replication ACL user | Current primary and post-failover |
| Cluster node ↔ Cluster node | Cluster bus/network trust | All communicating nodes in cluster |

Rotating a node's cert is never complete just because `redis-cli PING` works from an admin laptop; test **all role-specific flows**.

## 12. Rotating certificates under the same CA: replacing leaf certificates

Simplest case: the CA stays the same, only renewing a Redis/Sentinel endpoint's leaf certificate/private key.

### 12.1. Preparation

1. Generate a **new private key** inside an authorized PKI system; never email private keys.
2. Issue a new cert with matching current DNS/IP SANs, validity, and EKU.
3. Distribute cert, chain, and new key to protected secret volumes/files.
4. Verify the Redis server/client supports that algorithm/key/cert.
5. Record old/new expiry dates and the rollback plan.

### 12.2. Phased rollout

```mermaid
flowchart LR
    A["Issue new leaf cert"] --> B["Install new file/cert version"]
    B --> C["Reload / rolling restart per version"]
    C --> D["Test new TLS connections"]
    D --> E["Test app and replication"]
    E --> F["Canary failover / validate peer roles"]
    F --> G["Revoke old leaf when safe"]
```

**Runtime certificate reload** behavior depends on Redis version, operational setup, and config provider. Some deployments need rolling restarts; some TLS settings update via supported admin methods. **Never assume overwriting a cert file immediately updates live connections.** Check your version/manager docs and measure with a **new TLS handshake** post-change.

### 12.3. Beware connection reuse

A TLS handshake that succeeded on an old connection does not prove the server presents the new leaf cert. To verify rotation:

- Open a **new** connection to the actual endpoint.
- Enable hostname verification and CA trust.
- Confirm the new cert's serial/fingerprint and expected expiry.
- Test Redis `AUTH`/ACL with the proper user.
- Test traffic and failover paths.

Never log private keys or plaintext passwords to prove rotation worked.

## 13. Rotating a CA: harder than replacing leaf certificates

**CA rotation** impacts both **certificate issuers** and **certificate verifiers**. Changing the server's CA before Java/replicas/Sentinels trust the new CA causes new connections to fail handshakes en masse.

### 13.1. Dual-CA overlap workflow

```text
T0: Peers trust CA_OLD; leaf certs are signed by CA_OLD.
T1: Distribute trust bundle {CA_OLD, CA_NEW} to all peers.
T2: Verify peers still connect cleanly with old certs.
T3: Issue new leaf certs signed by CA_NEW.
T4: Rotate leaf certs node by node, verifying with new connections.
T5: Once no endpoints use CA_OLD,
    remove CA_OLD from trust bundles per plan.
T6: Re-test after restart/failover and conclude overlap.
```

### 13.2. Why trust the new CA first?

CA trust defines which issuers a client recognizes. If the server switches to a cert signed by the new CA while clients trust only the old CA, client TLS handshakes to the server fail **before Redis ever receives `AUTH`**. Diagnose TLS then, rather than broadening Redis ACLs.

### 13.3. CA compromise differs from scheduled rotation

If a **CA private key is compromised**, continuing to trust the old CA poses severe risk. Emergency rollover may require revoking trust earlier, bulk-reissuing certs, and accepting a controlled SLA impact.

Never chase zero downtime by leaving a compromised CA trusted indefinitely. Decisions rest with the incident commander/security owner based on breach scope and risk.

### 13.4. Certificate pinning and rollovers

Apps using rigid certificate/public-key pinning face harder leaf or CA swaps. If pinning is chosen, design **backup pins, overlap windows, and rotation hooks**. For many internal services, managing CA truststores/hostname validation is more sustainable than hardcoding a single leaf cert fingerprint in Java.

## 14. Verifying TLS with redis-cli and PKI tools

In an **authorized test or production environment**, use CLI with CA trust and password prompted interactively:

```bash
redis-cli --tls \
  --cacert /secure/ca-bundle.crt \
  --cert /secure/client.crt \
  --key /secure/client.key \
  --user app_orders --askpass \
  -h redis-primary.internal -p 6379 PING
```

Example uses mTLS; if server policy does not require client certs, `--cert` and `--key` can be omitted. `--askpass` keeps passwords out of visible arguments.

To check SAN, expiry, and chain of issued certs, PKI teams can run `openssl x509`/`openssl verify` separately without printing private keys. To verify the server actually serves the new cert, perform a handshake against the real DNS/port endpoint—not just reading the file on disk.

### 14.1. Key distinctions when errors occur

| Symptom | Which layer failed? | What to check |
| --- | --- | --- |
| `certificate verify failed` | TLS CA/chain | Trust bundle, chain, expiry |
| `hostname mismatch` | TLS identity | SAN, DNS, Sentinel announce, IP |
| `handshake failure` | TLS version/cipher/mTLS | Client cert/key, EKU, server TLS settings |
| `NOAUTH` | Redis application auth | Whether username/password were sent |
| `WRONGPASS` | ACL auth | Wrong secret/user or user off |
| `NOPERM` | ACL authorization | Key/command/channel permissions |
| `READONLY` post-promotion | Routing/role | Sentinel/Cluster discovery, new endpoint |
| `NOREPLICAS` | Replication health gate | Minimum replicas/ACK lag, not just a password issue |

A TLS error **should never be fixed by disabling ACL**, and a `NOPERM` error **should never be fixed by skipping TLS verification**.

## 15. Rotating replication credentials: primaries and replicas swap roles

A replica connects to its primary with:

```conf
masteruser redis_replica
masterauth <REPLICA_SECRET>
```

The Redis primary needs a matching ACL user (e.g., `+psync +replconf +ping` depending on features, config, and Redis version). **Never use an app data password as the replication password**, as replicas represent a dedicated system identity.

### 15.1. Multi-node configuration challenge

```text
Primary P (current)
  ├── Replica R1 (eligible for promotion)
  └── Replica R2 (eligible for promotion)
```

If you change the password only on P:

- R1/R2 still use old `masterauth` on reconnect.
- After restart/network glitch, replication links fail with `WRONGPASS`.
- If R1 is promoted, other replicas cannot authenticate to R1 if ACL users/secrets diverge.

Provision policies on **all nodes capable of acting as primary**, both current and prospective.

### 15.2. Safe rotation workflow

1. Create a new secret in the secret manager scoped to replication.
2. On all Redis data nodes, **add the new secret** to the replication ACL user, keeping the old secret during overlap.
3. Update `masterauth` (and `masteruser` if using versioned users) on replicas node by node.
4. Refresh replication links per supported method and change plan; test **full sync/partial sync**.
5. Inspect `INFO replication` on primary and every replica.
6. Once all replicas/candidate primaries use the new secret, revoke the old secret across all nodes.
7. Run a failover test in staging or an authorized canary.

**Never intentionally break production replication links just to prove a new password works**; verify first on a new test/staging connection, then update replicas one by one per runbook.

### 15.3. State to observe

```redis
INFO replication
ROLE
```

On the primary, check replica state, offset, and `lag`; on replicas, check `master_link_status`, `master_last_io_seconds_ago`, and `master_sync_in_progress`. An existing connection can mask an old secret still in config; test **fresh authentication** and recovery paths, not just steady-state metrics.

## 16. Rotating Sentinel: three distinct accounts

With Redis Sentinel, a password change can touch **three credential sets**:

| Credential | Where configured? | Purpose |
| --- | --- | --- |
| `sentinel auth-user mymaster ...` + `sentinel auth-pass mymaster ...` | Sentinel config | Sentinel logs into Redis primary/replicas |
| `sentinel sentinel-user ...` + `sentinel sentinel-pass ...` | Sentinel config | Sentinel logs into peer Sentinels |
| Redis ACL discovery user on Sentinel port | Sentinel instance ACL | Java/clients query master address |

These differ from replica `masteruser`/`masterauth`.

### 16.1. Sentinel monitor user on data nodes

Following the least-privilege example in Redis Sentinel docs, grant across **all monitored Redis data nodes**:

```redis
ACL SETUSER redis_sentinel_monitor on >MONITOR_SECRET resetchannels &__sentinel__:hello +multi +slaveof +ping +exec +subscribe +config|rewrite +role +publish +info +client|setname +client|kill +script|kill
```

In `sentinel.conf`:

```conf
sentinel monitor mymaster redis-primary.internal 6379 2
sentinel auth-user mymaster redis_sentinel_monitor
sentinel auth-pass mymaster <MONITOR_SECRET>
```

`mymaster` is the monitored master group name. This secret **is not the password for apps connecting to Sentinel port 26379**.

During rotation:

1. Add the new monitor secret on **all primaries/replicas**.
2. Update `sentinel auth-pass` on each Sentinel in phases.
3. Monitor P/R supervision, Pub/Sub discovery, and Sentinel state changes.
4. Test valid full failover/reconnect.
5. Revoke the old monitor secret across all data nodes.

If Sentinel S1 uses the new secret while S2/S3 have not switched, removing the old password prematurely stops remaining Sentinels from monitoring Redis.

### 16.2. Protecting the `__sentinel__:hello` channel

Sentinels use Redis Pub/Sub channel `__sentinel__:hello` to discover each other. Redis docs warn `HELLO` payloads lack independent authentication and are trusted by Sentinels. Therefore:

- The monitor user receives only `&__sentinel__:hello` for this channel.
- **Every non-Sentinel user** on monitored Redis data nodes must have **no publish/subscribe rights** on this channel, including legacy `default`.
- Never grant `allchannels`/`&*` to app users on Sentinel-managed nodes.
- Audit channel ACLs before/after rotation and new app-user rollouts.

If an app can publish to this internal channel, rotating the app password alone fails to fix the root cause: **channel ACLs remain too broad**.

### 16.3. Sentinel mesh user on Sentinel instances themselves

Sentinel endpoints maintain separate ACLs (Redis 6.2+). A mesh admin user can follow the Redis docs pattern:

```redis
ACL SETUSER sentinel_mesh_admin on >MESH_SECRET allchannels +@all
```

Once the new user is thoroughly verified, Sentinels set:

```conf
sentinel sentinel-user sentinel_mesh_admin
sentinel sentinel-pass <MESH_SECRET>
```

`+@all` here applies strictly to the **inter-Sentinel coordination user on Sentinel endpoints**—a highly sensitive privilege never shared with Java discovery users or Redis monitor users.

Once the full mesh uses the new credential, audit `default` privileges and revoke old mesh users/passwords per plan. Legacy password-only Sentinel uses `requirepass` for inbound clients and peer connections; **never arbitrarily mix password-only mode and ACL mode** within a Sentinel group.

### 16.4. Sentinel discovery user for applications

A typical Java client needs only the discovery command:

```redis
SENTINEL get-master-addr-by-name mymaster
```

The Sentinel discovery user needs minimal command ACLs, e.g., `+sentinel|get-master-addr-by-name +ping` plus whatever handshake/refresh commands Jedis/Lettuce actually invoke. Never grant `+sentinel|failover`, `+config`, or `+acl` to apps.

When rotating the discovery credential, **Java updates its Sentinel connection config**, not the Redis data password unless also needed. Test that the app can both **discover the primary** and **authenticate to the primary**, as those are two separate connections.

## 17. Redis Cluster: secrets must stay consistent across all involved nodes

Redis Cluster may span multiple primaries and replicas; clients encounter `MOVED`/`ASK` redirects or new primaries after failover. When updating a Redis ACL user:

- Provision the new user/password on **all primaries** clients may hit.
- Provision on **all replicas promotable** to primary.
- For read-from-replica clients, provision matching rights on current replicas as well.
- Maintain consistent TLS identity, hostname, CA trust, and `tls-cluster yes`.
- Measure reconnect/redirect behavior post-reshard or failover.

### 17.1. Never assume one ACL SETUSER propagates Cluster-wide

Running `ACL SETUSER` on primary P1 does not push ACL policy to P2/P3. Redis Cluster is not a distributed account-secret manager. Deployment tooling must enforce **identical users/permissions/passwords on each process** per policy.

### 17.2. Rotating secrets while a cluster is resharding

During resharding, clients connect to newly owning nodes. If P1 has the new credential while P2 does not, requests across hash slots succeed/fail unevenly.

Follow **server-side add across all nodes**, verify new auth everywhere, then **client-side switch**, and finally **server-side old-secret revocation**. Avoid altering credentials and migrating massive hash-slot ranges concurrently without tight coordination and rollback.

### 17.3. Distinct from Cluster bus trust

Redis app passwords handle ACL authentication on data connections. The Cluster bus is secured via `tls-cluster yes` and matching PKI/networking; never think app passwords "encrypt the Cluster bus." After CA rotation, test both app → data and inter-node links.

## 18. Java Jedis: loading secrets at connection creation

Java clients should fetch usernames/passwords from a valid secret provider rather than embedding them in source. Example Jedis configuration:

```java
import redis.clients.jedis.DefaultJedisClientConfig;
import redis.clients.jedis.HostAndPort;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisClientConfig;

public final class RedisSecureClientExample {

    private static String requiredEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                "Missing Redis client configuration: " + key);
        }
        return value;
    }

    public static void main(String[] args) {
        String host = requiredEnv("REDIS_HOST");
        int port = Integer.parseInt(requiredEnv("REDIS_PORT"));

        // Demo environment variables; production should use a secret provider
        // and fully configured TLS truststore/keystore.
        JedisClientConfig config =
            DefaultJedisClientConfig.builder()
                .user(requiredEnv("REDIS_USERNAME"))
                .password(requiredEnv("REDIS_PASSWORD"))
                .ssl(true)
                .build();

        try (Jedis jedis = new Jedis(new HostAndPort(host, port), config)) {
            // Test a least-privilege command instead of using an admin user.
            String value = jedis.get("orders:health");
            System.out.println("Redis health key exists: " + (value != null));
        }
    }
}
```

Example uses modern Jedis APIs; verify your project's exact version. `ssl(true)` enables TLS, yet **does not automatically ensure** the JVM has an internal CA truststore, mTLS client cert/keystore, or org-compliant hostname verification. Newer Jedis versions may use `SslOptions` instead of legacy SSL flags.

### 18.1. Environment secrets are only one delivery mechanism

Passwords read via `System.getenv` are not hardcoded in source, yet can still leak through:

- Environment dumps or diagnostic scripts.
- Debug sessions and container admin access.
- Misconfigured monitoring/exception handlers printing env vars.
- Overly permissive `kubectl describe`, manifests, or CI environments.

If using Vault/cloud secret managers, use workload identity to fetch the **exact secret ID** with secure caching/reloading. Never let Java log a secret just to identify its active config version; log **secret version ID** instead of plaintext.

### 18.2. Never "rotate a secret" by updating a variable while keeping the old pool

Authenticated Redis connections hold auth state. When a secret version changes:

1. Secret provider signals the new version.
2. Build a **new client config/pool** with the new username/password.
3. Open a **new connection** and test TLS, `AUTH`, and a permitted read/write command.
4. Shift new traffic to the new pool via canary.
5. Let in-flight requests on the old pool drain within timeout.
6. Close the old pool and confirm zero old connections linger beyond overlap.

On failure, roll back pool/client config cleanly while **the server still accepts the old credential**. Once the server revokes the old secret, client rollback to the old password cannot succeed.

### 18.3. Connection pool rotation pseudocode

```text
onNewSecretVersion(newVersion):
    newConfig = readApprovedSecretVersion(newVersion)
    candidatePool = constructPool(newConfig)

    try:
        with candidatePool.borrow() as client:
            verifyTLSCertificateAndHostname(client)
            verifyACLReadOnlyProbe(client)
        atomicallyPublishCandidatePool(candidatePool)
        drainAndClosePreviousPool()
        recordRotationVersion(newVersion)
    catch error:
        close(candidatePool)
        alertRotationFailed(errorWithoutSecrets)
        keepUsingCurrentPoolIfPolicyAllows()
```

This is **design pseudocode**, not a specific Java SDK. `verifyTLSCertificateAndHostname` belongs in the TLS handshake layer, not a Redis command checking hostnames. For non-idempotent operations, let in-flight calls settle/reconcile rather than retrying `INCR`/`XADD` and causing duplicates.

### 18.4. Sentinel-aware Java client

With Sentinel, an application may need:

```text
redisDataUser + redisDataPassword
sentinelDiscoveryUser + sentinelDiscoveryPassword
TLS trust / mTLS configs for both Redis and Sentinel
masterGroup = mymaster
sentinelEndpoints = s1, s2, s3
```

Jedis provides Sentinel-aware APIs accepting separate client configs for Redis data and Sentinel. Lettuce/Spring Data Redis support equivalent concepts depending on version. Never feed the Sentinel discovery password to Redis data connections or the Redis admin password to discovery.

### 18.5. When Java reconnects after failover

Secret migration is successful only when:

- The new primary is discovered from Sentinel/Cluster.
- DNS/port and certificate SAN of the new primary pass verification.
- The new credential exists with matching user/permissions on the new node.
- Java connection pools reconnect without falling back to a revoked password.
- Requests timing out during failover are handled via idempotency or reconciliation.

A single `PING` on initial P1 is insufficient to guarantee the app works after R1 is promoted.

## 19. Spring Boot/Lettuce and auto-reload policies

In Spring Data Redis, connection factories/pools are typically instantiated from config at app startup. Updating a Kubernetes Secret or secret manager record **does not automatically make existing beans/pools open fresh connections**.

A reliable deployment strategy:

1. Embed the **secret version reference** into deployment config.
2. Start a canary with the new version after Redis is provisioned with the new user/password.
3. Run a side-effect-free readiness probe covering TLS+`AUTH`+read test.
4. Gradually shift traffic to the canary and roll out remaining instances.
5. Ensure old pools close per lifecycle with zero retries using old secrets.
6. After overlap, revoke the old secret across the entire topology.

### 19.1. Do not assume Spring property names stay fixed across versions

Redis/Sentinel SSL and username/password properties vary across Spring Boot/Spring Data Redis versions and providers. Check exact library docs and test config binding; never copy generic YAML templates onto managed Redis without verifying semantics.

### 19.2. TLS truststore and client keystore

- **Truststore** holds trusted CAs (or runtime/PKI-approved trust roots).
- **Keystore/client keypair** may be needed for mTLS.
- Never configure Java apps to "trust all certificates."
- During CA rollover, roll out trust for **both old and new CAs** before servers switch leaf certs to the new CA.
- Test SSL handshakes on **new connections**, not pre-pooled connections.

In Redis Cluster, certificates must match host addresses received after `MOVED`/`ASK`, not just the bootstrap endpoint.

## 20. Secret rotation and application write characteristics

Rotation affects more than reads. Some commands have side effects:

```redis
INCR billing:counter
XADD audit:stream * operation refund id 124
LPUSH queue:jobs job-124
```

If a network drop occurs between command and reply while pools swap credentials, the client may **not know whether the command ran**. Blindly resending can double-increment counters or create duplicate events/jobs.

### 20.1. Designing applications with operation IDs

For critical workflows:

- Include a business operation ID/idempotency key.
- Execute Redis writes via Lua/Functions designed to detect duplicate operations where appropriate.
- Maintain a persistent ledger/outbox in the source of truth when durability is critical.
- Distinguish **authentication rejected pre-execution** from **transport timeouts with unknown outcomes** in retry logic.
- Separate draining the old pool from aborting in-flight requests.

### 20.2. When does rollback become risky?

Once a new secret is live and the old password is revoked, rolling back a deployment to an older binary **without the new secret config** can break Redis connectivity for every instance. Keep rollback independent of code version or maintain credential compatibility for runnable app releases.

### 20.3. Limit overlap duration

Extended overlap avoids downtime yet leaves **two valid credentials exposed to abuse**. Define a strict window, alert if an old credential remains active past expiry, and require approval for exceptions/rollbacks.

## 21. Auditing ACLs and privileges after every secret change

Rotating a secret is only sound if the **new account preserves least privilege**. The following checks apply for operators in test Redis or authorized monitoring environments.

### 21.1. ACL GETUSER, ACL LIST, ACL WHOAMI

```redis
ACL GETUSER app_orders
ACL WHOAMI
ACL LIST
```

- `ACL GETUSER` lists a user's settings: status, password hashes, commands, key/channel patterns.
- `ACL WHOAMI` shows the authenticated account of the current connection.
- `ACL LIST` dumps server ACL rules; output can expose hash verifiers, role topology, and usernames.

Protect introspection commands; never expose raw output to apps or unprivileged logs. Hashes are not plaintext passwords, yet remain security-sensitive data usable to evaluate password policies.

### 21.2. ACL DRYRUN (Redis 7+)

Redis 7.0+ offers:

```redis
ACL DRYRUN app_orders GET orders:123
ACL DRYRUN app_orders SET orders:123 updated
ACL DRYRUN app_orders GET billing:secret
ACL DRYRUN app_orders CONFIG SET maxmemory 1000000
```

`ACL DRYRUN` simulates authorization decisions **without executing the tested command's side effects**. Under policy `~orders:* +get +set +del +expire`:

| Simulation | Expected |
| --- | --- |
| `GET orders:123` | Allowed |
| `SET orders:123 updated` | Allowed |
| `GET billing:secret` | Denied by key pattern |
| `CONFIG SET ...` | Denied by command permission |

This is a **far safer** way to test privileges than issuing a destructive admin command from an account suspected of excess rights. However, `ACL DRYRUN` only checks permissions; it **does not prove business-level data operations succeed** and may not exist on older Redis versions.

### 21.3. ACL LOG

```redis
ACL LOG 10
```

`ACL LOG` aids investigating auth/authorization errors, such as a user connecting yet hitting `NOPERM` on a disallowed command or key pattern. During rotation:

- Rising `WRONGPASS` can indicate an instance missed the new secret or a consumer still uses the old secret.
- Rising `NOPERM` can indicate a `v18` user received fewer rights than required.
- Empty `ACL LOG` alongside TLS handshake failures points to errors happening **before Redis AUTH**.
- Uninvestigated app errors mean rotation lacks sufficient evidence of success.

`ACL LOG RESET` wipes recent investigative data; never run it just to make dashboards look "clean." Never test production by intentionally firing batches of bad passwords that trigger alerts.

### 21.4. Checking the default user

Long-lived Redis deployments may still hold:

```text
user default on nopass ~* &* +@all
```

If Redis networking is exposed, that account is hazardous. Once apps, replicas, and Sentinels migrate to dedicated accounts, admins can disable or restrict `default` per policy. **Never disable `default` before verifying an admin recovery path and confirming system clients no longer depend on it.**

### 21.5. Checking config drift

Compare at minimum:

```text
Desired state (IaC / secret manager)
          ↕ compare
Running ACL on Redis P/R/Cluster nodes
          ↕ compare
Stored ACL file / config, service restart state
          ↕ compare
Application/Sentinel/replica secret references
```

Divergence between desired state and runtime is a top cause of "rotation passed today, restart failed tomorrow."

## 22. Continuous monitoring of secrets and certificates

Many outages happen **not during rotation**, but weeks later when idle nodes reconnect with stale credentials. Monitoring must track both "credential adoption" and "TLS validity."

### 22.1. Recommended signals

| Category | Signal | Meaningful alert |
| --- | --- | --- |
| Redis ACL | `WRONGPASS`, `NOAUTH`, `NOPERM` rate | Auth errors rising after deploy or rotation |
| Redis connections | Connected clients, disconnects/reconnects | Abnormal reconnect waves |
| Replicas | `master_link_status`, replication offsets/lag | Replica disconnected after `masterauth` change |
| Sentinel | Quorum/peer count, monitor state, failover events | Sentinel lost access after monitor/mesh user change |
| Cluster | Node link/down, redirects, handshakes | Peer node missing ACL/cert |
| Java | Connection failures, pool borrow wait, TLS errors | Out-of-sync client config/truststore |
| PKI | Days-to-expiry, CA expiry, cert fingerprint/serial | Scheduled renewal warnings |
| Secret manager | Version age, consumer reads, audit events | Old secret still read past overlap window |
| Deployment | Instances on new/old versions | Straggler pods/cron workers using old creds |

### 22.2. Expiry alerts

An **illustrative** policy example, not Redis defaults:

```text
T-30 days:  alert certificate approaching renewal
T-14 days:  require confirmation new certificate issued
T-7 days:   escalate if rollout not yet complete
T-0 days:   incident due to expired or revoked certificate
```

Lead times should match cert issuance speed, lead times, maintenance windows, and SLAs. CA trust rollovers need more buffer than leaf certificate renewals.

### 22.3. Include inactive/standby nodes

Monitoring only the live Redis primary leaves a backup replica or third Sentinel holding an expired certificate undetected until failover strikes.

Inventory **all endpoints capable of becoming active**, verify certificates via **new connections** to each node, and match SANs against client-used hostnames.

### 22.4. Never let metrics expose secrets

Log:

```text
redis_user=app_orders_v18
secret_version=v18
tls_cert_serial=...
tls_days_to_expiry=...
auth_success=true
```

Never log:

```text
redis_password=<actual secret>
tls_private_key=<actual private key>
redis_uri=rediss://user:password@host:6379
```

Even passwordless URLs may reveal sensitive hostnames/topologies; restrict access to logs and metrics per policy.

## 23. Runbook when a Redis password leak is discovered

Scenario: `app_orders`'s token leaked in CI/CD logs or a Git repository. This is a **security incident**, not merely a routine rotation request.

### Step 1 — Containment

- Identify which secret, user, and key/command/channel scope leaked.
- List all nodes accepting that credential, including replicas/standbys/Cluster primaries.
- Determine the exposure window and where the secret was copied.
- Temporarily restrict network access from suspected sources where possible.

### Step 2 — Issue replacement credentials

- Generate a new secret via CSPRNG/secret manager.
- If all old sessions must be cut, prefer a dedicated **versioned user** to distinguish new vs. compromised connections.
- Provision the new user/secret across all required nodes.
- Verify TLS login and least-privilege ACL.

### Step 3 — Migrate legitimate consumers

- Canary/rolling redeploy Java clients.
- Recreate connection pools with the new auth.
- Test commands in the proper namespace and post-failover cases.
- Monitor auth errors and business request outcomes.

### Step 4 — Prompt revocation

- Revoke the old password/user per severity.
- If needed, sever connections still authenticated as the compromised user per change plan; recognize `CLIENT KILL USER` and `ACL DELUSER` cause real disruption.
- Check Sentinel/replication connections if the leaked secret belonged to the control plane.
- If privilege escalation is suspected, consider isolating and investigating affected hosts.

### Step 5 — Investigate and clean leak sources

- Gather authorized ACL/auth/TLS events, logs, and network evidence.
- Look for anomalous transactions, keyspace mutations, admin commands, or backup access.
- Remove the secret from code/logs where possible, yet **never mistake removing from Git HEAD for revoking the secret**: Git history, forks, caches, and old artifacts still hold it.
- Audit copies in secret managers, CI/CD, laptops, images, and tickets.

### Step 6 — Closure and prevention

- Confirm the old credential can no longer `AUTH` on any node.
- Confirm all new clients, Sentinel, replication, and Cluster work.
- Maintain incident-scoped monitoring.
- Review granted ACLs; trim excess privileges to limit future impact.
- Complete a postmortem covering leak cause, remediations, and owners.

**If the leaked secret belonged to an admin, Sentinel monitor, or CA private key**, impact exceeds an app account. Trigger emergency security/incident response rather than waiting for routine rotation schedules.

## 24. Runbook when locked out due to a botched secret change

Scenario: an operator disabled `default` or ran `resetpass` on the admin account before verifying the new admin user, leaving zero valid admin connections.

### 24.1. Recovery principles

1. Do not brute-force random passwords/`AUTH` indefinitely, flooding auth logs and risking policy lockouts.
2. Identify Redis OSS/managed service, node scope, ACL file, and config source.
3. Use the **organization-approved emergency admin path**; never paste recovery secrets into public chats/tickets.
4. On self-managed OSS, controlled edits to config/ACL files and rolling restarts per runbook may be needed; understand data loss/downtime and persistence risks.
5. On managed Redis, use the provider's control plane/API and granted admin rights rather than assuming SSH node access.
6. Before resuming production traffic, test new auth, least-privilege ACLs, and replication/Sentinel/Cluster paths.

### 24.2. Why not simply "re-enable default nopass" as a standard fix?

Setting `default` back to `nopass +@all` opens an unauthenticated admin path; if Redis sits on an insufficiently isolated network, the resulting security breach can be far worse. Use only limited, audited, short-lived emergency access per organizational policy.

### 24.3. Restoring passwords without restoring privileges

A user can pass `AUTH` yet still hit `NOPERM` if commands are missing. Check **both**:

```redis
ACL GETUSER app_orders
ACL DRYRUN app_orders GET orders:123
```

Never grant `+@all` just to turn `NOPERM` into `OK` without confirming exact commands/keys needed.

### 24.4. Rollback cutoff point

A secret-change procedure must define:

- Until when rolling clients back to the old credential is allowed.
- When the old credential is revoked, making old-password rollback **no longer valid**.
- When to choose recover-forward (re-issuing a new secret) instead of rollback.
- Who holds authority to approve connection-disrupting or failover actions.

Do not rely solely on "reverting the old YAML file" as rollback, because **Redis runtime state**, secret managers, and client pools may have already diverged.

## 25. Controlled rotation test suite

This test suite is for an **isolated test Redis OSS** with ACL/TLS and three simulated primary/replica/standby nodes. Never run user deletions, cert swaps, or forced failovers in production without an approved plan.

### Case A — Creating a least-privilege user

Create test user `app_orders_v18` and test:

```redis
ACL DRYRUN app_orders_v18 GET orders:123
ACL DRYRUN app_orders_v18 SET orders:123 updated
ACL DRYRUN app_orders_v18 GET billing:secret
ACL DRYRUN app_orders_v18 CONFIG SET maxmemory 1000000
```

**Expected:** the two in-namespace commands are allowed; the remaining two are denied. This is a permission dry-run causing no real data changes.

### Case B — Adding new password before revoking old

1. User `app_orders` currently holds secret A.
2. Add secret B via `ACL SETUSER app_orders >NEW_SECRET`.
3. Open a new connection with secret A and a new connection with secret B.

**Expected:** both succeed during overlap; user permissions remain unchanged.

### Case C — Revoking secret A

In test, remove A via `ACL SETUSER app_orders <OLD_SECRET`. Open **new connections** with A and with B.

**Expected:** A is rejected on new `AUTH`; B still works. **Previously authenticated** connections using A may still remain; the test must distinguish that behavior.

### Case D — Versioned user isolation

Create `app_orders_v19` with a new secret; switch test clients to `v19`, then run `ACL DELUSER app_orders_v18`.

**Expected:** `v18` connections disconnect; `v19` stays unaffected directly. Measure in-flight requests at disconnect time if required by policy.

### Case E — Persisting ACLs across test node restart

In a test with an external `aclfile`:

1. Update ACL.
2. Run `ACL SAVE` as admin.
3. Restart the test instance cleanly.
4. Verify the new user authenticates and the old user fails.

**Expected:** does not revert to pre-rotation config. Without an `aclfile`, verify your deployment's persistence mechanism instead of forcing `ACL SAVE`.

### Case F — TLS certificate renewal

1. Issue a new leaf cert with valid SAN and CA.
2. Swap the cert on test Redis via the version-supported method.
3. Open a **new** TLS connection with right hostname, `AUTH`, and read a test key.

**Expected:** new cert is presented; CA, hostname, and Redis `AUTH` all pass.

### Case G — CA rollover

1. Test client trust bundle holds old CA + new CA.
2. Swap Redis leaf cert to one signed by new CA.
3. Test a new connection; then remove old CA from test client.

**Expected:** connections succeed continuously across each phase; rollback before dropping old trust is tested.

### Case H — mTLS missing client certificate

When `tls-auth-clients yes`:

- Test client lacking a client cert fails at TLS handshake.
- Client with valid cert/key and right Redis credentials proceeds to ACL checks.

**Expected:** TLS client auth and Redis ACL act as independent layers.

### Case I — Sentinel monitor rotation

In a three-Sentinel, two-data-node test setup:

- Provision new monitor secret on P/R first.
- Switch each Sentinel to the new `auth-pass`.
- Verify monitor state and quorum.
- Revoke old monitor secret once all three Sentinels switched.

**Expected:** Sentinels still discover primary/replicas, client discovery works, and failover tests pass.

### Case J — Replica auth after failover

In test, use new replication credentials and promote R1 via managed controls. R2 must authenticate to the new primary.

**Expected:** replication link comes up, offsets advance, and apps connect to R1 with the new app credential.

### Case K — Cluster ACL consistency

Create `v2` user on all test primaries/replicas. Read keys across multiple slots via a cluster-aware client and run a canary redirect/failover.

**Expected:** no shard returns `WRONGPASS`/`NOPERM` due to missing the new user.

### Case L — Java pool and credential refresh

Switch secret provider to `v2`, build new pool, verify new connection, shift traffic, drain old pool, revoke `v1`.

**Expected:** business operations stay within SLO, no false timeout spikes, and zero connections need `v1` post-overlap.

### 25.1. Recording matrix

| Case | Server ACL | New TLS handshake | Client AUTH | Failover/reconnect | PASS/FAIL |
| --- | --- | --- | --- | --- | --- |
| A/B/C: ACL/password | Right privileges, right overlap | Per policy | A/B as expected | New connections | Record after test |
| D: versioned user | V19 right, V18 deleted | Per policy | V19 pass | V18 disconnected | Record after test |
| E: ACL persistence | Config survives restart | Per policy | New pass | Restart pass | Record after test |
| F/G/H: cert/CA/mTLS | Unchanged | Right cert, CA, SAN | Auth works post-TLS | Reconnect pass | Record after test |
| I/J: Sentinel/replication | Monitor/replica right | All peer links pass | Full AUTH | Failover pass | Record after test |
| K/L: Cluster/Java | All shards/roles right | New node passes | New version passes | Pool rotation pass | Record after test |

These are **expectations**, not live test results. Never mark PASS simply from reading the guide; collect test-environment evidence during execution.

## 26. Design decisions requiring trade-offs

A strong security program does not merely mandate "rotate every X days"; it explains how each choice affects reliability.

### 26.1. One account across multiple microservices?

Suppose three services exist:

```text
orders-service     -> orders:*
inventory-service  -> inventory:*
analytics-service  -> analytics:*
```

If all three use `default` or `app_shared` with `+@all ~*`, a leak in analytics lets someone alter inventory or orders. A better option is three ACL users with independent command/key patterns. That adds provisioning/rotation work, yet **shrinks blast radius** and improves auditing.

### 26.2. Separate users for staging and production?

**Yes.** Reusing passwords between staging and production lets leaks from less-hardened test environments reach production. Maintain distinct secret records, ACL users, PKI identities, and policies per environment, even when Java code and namespaces match.

### 26.3. Rely on automatic secret expiration?

A secret manager may enforce leases/TTLs, yet a Redis ACL user does not know a secret-manager version expired unless revoked server-side or managed by a provider integration. Keep processes synchronized:

```text
Secret manager marks old version retired
       +
Redis ACL removes old password/user
       +
Java/replica/Sentinel clients stop using old version
```

Updating secret-store metadata without revoking the password in Redis does not stop an attacker from continuing to `AUTH` with the old password.

### 26.4. Simultaneous vs. rolling rotation?

- **Rolling** suits app clients, replicas, and multi-node Redis: supports canaries and observation.
- **Simultaneous** may be needed in severe compromises when the old secret must die fast, accepting potential disruption.
- **CA trust rollover** generally needs rolling order: trust-add → leaf-rotate → trust-remove.

Never pick rollout timing just to keep a script short. Prioritize data-risk bounds and acceptable recovery times.

### 26.5. Password rotation differs from encryption key rotation

A Redis `AUTH` password is a **Redis access-control credential**. It is not an encryption key that automatically encrypts/decrypts the entire dataset, AOF, or RDB.

If data on disk is protected by **disk encryption/KMS keys**, rotating the Redis ACL password **does not rotate disk keys**. If the application encrypts fields before Redis, application-level encryption keys require separate key versioning/decrypt compatibility/re-encryption workflows.

### 26.6. Compromised TLS private key vs. expired certificate

| Event | Preferred response |
| --- | --- |
| Leaf certificate nearing expiry, key uncompromised | Renew leaf on schedule, test new handshake |
| Leaf private key exposed | Issue new keypair, revoke old cert, investigate, switch quickly |
| CA trust bundle nearing expiry | Plan CA renewal/trust rollover |
| CA private key exposed | Broad PKI incident, assess emergency trust revocation |
| Redis app password leaked | Rotate/revoke ACL and connections; audit access |
| Sentinel monitor password leaked | Rotate on all data nodes and Sentinel configs, verify topology |

Using one playbook for every event overlooks distinct risks.

## 27. Practice exercises and check questions

### Exercise 1 — Roles of TLS and ACL

A client connects to Redis over TLS cleanly, yet `SET orders:1 paid` gets `NOPERM`. Should you disable TLS verification?

**Answer:** No. TLS already succeeded; the error is Redis ACL command/key permission. Check user, `ACL GETUSER`, and `ACL DRYRUN`.

### Exercise 2 — New and old passwords

Does `ACL SETUSER app_orders >NEW_SECRET` automatically delete `OLD_SECRET`?

**Answer:** No. `ACL SETUSER` appends password rules, leaving both valid during overlap.

### Exercise 3 — Revoking the old password

Which Redis ACL rule removes `OLD_SECRET` without clearing all user privileges?

**Answer:** `ACL SETUSER app_orders <OLD_SECRET`, passed cleanly as an argument via a secure admin client.

### Exercise 4 — resetpass

What happens if at the start of rollout you run `ACL SETUSER app_orders resetpass >NEW_SECRET`?

**Answer:** The old password is wiped immediately. New/reconnecting connections still using the old password fail; there is zero overlap window.

### Exercise 5 — Existing connections

The old password was removed, yet a previously authenticated connection still runs `GET`. Is Redis ignoring ACLs?

**Answer:** No. Removing a password affects new authentications; already-authenticated sessions may stay active. Killing suspected compromised connections requires a separate step.

### Exercise 6 — Versioned users

What advantage does `app_orders_v19` offer over keeping `app_orders` and swapping passwords?

**Answer:** Easy to distinguish and sever all old-user connections independently without disconnecting new-user connections; changing usernames requires client rollout.

### Exercise 7 — disable vs. delete

Do `ACL SETUSER old_user off` and `ACL DELUSER old_user` have identical effects on logged-in connections?

**Answer:** No. Setting a user `off` blocks new logins while prior connections can persist; deleting a user disconnects sessions authenticated as that user.

### Exercise 8 — ACL DRYRUN

In Redis 7+, which command checks whether a user may run `SET billing:secret abc` **without executing `SET`**?

**Answer:** `ACL DRYRUN app_orders SET billing:secret abc`, run from an account authorized for ACL management.

### Exercise 9 — Password hashing

Redis stores ACL passwords as SHA-256. Can you use a guessable password like `123456` because it's "already hashed"?

**Answer:** No. Passwords are shared secrets; fast hashes do not protect weak secrets from guessing/offline analysis if verifiers leak. Use a CSPRNG and long tokens.

### Exercise 10 — Source of truth

`ACL SETUSER` returned `OK`, yet after restart the new account vanished. Where do you investigate?

**Answer:** Check whether `aclfile`/`ACL SAVE` or config/IaC/provider control plane persisted properly; never assume runtime ACLs persist automatically.

### Exercise 11 — Replicas

P has the new replication user/password, yet R still keeps the old `masterauth`. What happens on network reconnect?

**Answer:** Replication authentication fails; rotate both server-side ACL and replica-side credentials in add-first, switch-second order.

### Exercise 12 — Sentinel

Do `sentinel auth-pass mymaster ...` and `sentinel sentinel-pass ...` mean the same thing?

**Answer:** No. `auth-pass` is for Sentinel → Redis data nodes; `sentinel-pass` is for inter-Sentinel in ACL mode.

### Exercise 13 — HELLO channel

Why must app users not be allowed to publish to `__sentinel__:hello`?

**Answer:** The channel carries Sentinel discovery data trusted by peers and can be abused if app users hold broad publish permissions.

### Exercise 14 — TLS listener

Redis has `port 6379` and `tls-port 6380`. Can you claim all traffic uses TLS?

**Answer:** No. Port 6379 remains plaintext unless disabled; evaluate `port 0` and network policies.

### Exercise 15 — mTLS

Redis enables `tls-auth-clients yes`; a client has the right Redis password yet lacks a client certificate. Can `AUTH` run?

**Answer:** No if the handshake is rejected; TLS client certificates are verified before Redis `AUTH`.

### Exercise 16 — CA rollover

Why must a trust bundle holding old + new CAs be rolled out before Redis starts presenting certs signed by the new CA?

**Answer:** Clients not yet trusting the new CA will reject TLS handshakes as soon as the server switches certificates.

### Exercise 17 — SAN after failover

Jedis connected to the old primary via `redis-p1.internal`; Sentinel promotes R1 and returns `10.20.0.12`; R1's cert only lists `DNS:redis-r1.internal`. What is the issue?

**Answer:** Potential hostname/IP SAN mismatch. Fix endpoint announcements/DNS or cert SAN; never disable identity verification.

### Exercise 18 — Java connection pool

A Kubernetes Secret updated, yet the Java pool keeps using connections built with the old password. Is rotation finished?

**Answer:** Not yet. Ensure new pools/connections `AUTH` with the new credential, drain old pools, revoke server-side old secrets, and test reconnects.

### Exercise 19 — Cloud managed Redis

Redis Cloud/Software disallows `ACL SETUSER`. Should you try `CONFIG SET` to bypass it?

**Answer:** No. Use the provider's API/UI/RBAC, granted admin rights, and official rotation processes.

### Exercise 20 — Secret leaked in Git

Is deleting the password line in a new commit enough to secure the secret?

**Answer:** No. Git history, forks, caches, and artifacts retain the old secret; revoke/rotate and investigate.

### Exercise 21 — Auditing

A client hits `WRONGPASS` post-rollout, yet `ACL LOG` is empty and TLS handshakes also fail. Where should you start?

**Answer:** Check TLS handshakes/CA/SAN/client certificates first, since failures can occur before Redis `AUTH`/ACL. Never treat a generic client error as proof of an ACL cause.

### Exercise 22 — Accidental admin lockout

An operator wants to run `ACL SETUSER default off` before testing the new admin user. Is that wise?

**Answer:** No. Verify admin recovery and new login first to avoid locking out access.

### Exercise 23 — Key rotation

Does rotating a Redis ACL password also rotate encryption keys for disk/RDB/AOF?

**Answer:** No. ACL credentials and encryption keys are separate systems; disk/app encryption rotation needs its own workflow.

### Exercise 24 — Cluster

A client connects to P1 with the new secret yet gets `WRONGPASS` on P2. Most likely cause?

**Answer:** ACL/secret was not provisioned consistently on P2 or candidate roles; deploy and verify across the entire topology.

### Exercise 25 — Privilege bounds

An app only runs `GET orders:*`, yet its user has `+@all ~* &*`. Does this meet least privilege?

**Answer:** No. Restrict commands, key patterns, and channel access appropriately.

## 28. Common implementation mistakes and misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "Redis passwords only need configuring once." | Manage the full lifecycle with rotation and auditing |
| "With TLS, AUTH/ACL is unnecessary." | TLS identity/transport differs from command/key authorization |
| "With ACL, traffic cannot be sniffed." | Redis `AUTH` on plaintext stays exposed; use TLS |
| "One shared admin password simplifies support." | Widens blast radius; separate identities and apply least privilege |
| "`ACL SETUSER >new` always replaces old password." | Appends password; old remains valid until revoked |
| "`resetpass` is the add step in zero-downtime rotation." | It revokes all existing passwords immediately |
| "`off` disconnects all old clients." | Already-authenticated connections may stay active |
| "Revoking the password ensures attackers lost access." | Must address old authenticated sessions and network containment |
| "SHA-256 in ACL means weak passwords are safe." | Need CSPRNG/high entropy; hashes are verifiers |
| "`ACL SAVE` works without an aclfile." | `ACL SAVE` applies when Redis uses an external ACL file |
| "Primary ACLs auto-copy to all Cluster nodes." | Must provision each process per deployment |
| "New server TLS cert means Java pool swapped TLS." | Verify handshake on **new connections** |
| "Keeping CA private key in Redis container is convenient." | CA signing key belongs in PKI/HSM, never on Redis nodes |
| "Enabling `tls-port` removes plaintext." | Non-zero `port` leaves a non-TLS listener open |
| "Enabling mTLS replaces Redis user permissions." | mTLS and ACL are independent |
| "Right CA means SAN checks aren't needed." | Hostname/IP identity must still match |
| "Swap leaf certs and CA trust in any order." | Trust the new CA before switching leaf certs |
| "Base64 Kubernetes Secrets are encrypted." | Base64 is encoding; enforce RBAC/encryption/network controls |
| "Updating Secret volume makes Jedis pool re-AUTH." | Pools hold old connections; design explicit reloads |
| "Sentinel discovery password equals Redis data password." | Two distinct connections and ACL domains |
| "Testing only current primary is enough." | Test candidate primaries, replicas, and Sentinel/Cluster redirects |
| "Rotation passed because old connection PING worked." | Test **new auth/new TLS handshakes** |
| "Deleting secret from Git HEAD revokes it." | Rotate/revoke and handle history/artifacts |
| "Every reconnect error is a wrong password." | Could be TLS/CA/SAN, network, role, replication, or ACL permissions |
| "Rolling back binary rolls back credentials." | Redis runtime, secret store, and client pools may have moved on |

## 29. Production deployment checklist

- [ ] Inventoried all Redis primaries, replicas, Sentinels, Cluster nodes, Java clients, automation, and standby endpoints.
- [ ] Identified Redis OSS/managed version and deployment ACL/TLS capabilities.
- [ ] Mapped **data plane vs. control plane** with separate identities/secrets.
- [ ] Disabled/avoided `default nopass +@all` as a public/general access path.
- [ ] Application users hold only approved commands, key patterns, and channel permissions.
- [ ] Redis admin accounts separated from apps, with emergency recovery and auditing.
- [ ] Every environment/service has independent secrets, never shared between staging and production.
- [ ] Secrets generated via CSPRNG and stored in a least-privilege secret manager.
- [ ] Every secret records owner, scope, version, creation time, review schedule, and rotation target.
- [ ] No plaintext passwords/private keys in Git, CI logs, container images, URLs, or tickets.
- [ ] Redis/Sentinel configs and ACL files protected by strict read/write permissions and properly persisted.
- [ ] Supported multi-password overlap or versioned-user mechanism established.
- [ ] Server-side **add** across all nodes happens before client-side **switch**.
- [ ] New `AUTH` tested via **new connections**, not pre-existing connections.
- [ ] Canary/rolling deployment swaps Jedis/Lettuce pools and drains old connections.
- [ ] Overlap window, rollback cutoff, approving owner, and SLA defined.
- [ ] Old credentials revoked across **all** primary/replica/candidate nodes post-cutover.
- [ ] On leaks, procedures exist to sever untrusted existing connections.
- [ ] `ACL GETUSER`/`ACL DRYRUN`/`ACL LOG` used with valid audit privileges.
- [ ] ACL persistence tested across restarts, not just runtime `OK`.
- [ ] Replica `masteruser`/`masterauth` synced with users/secrets on all potential primaries.
- [ ] Sentinel monitor, mesh, and discovery users/passwords managed **separately**.
- [ ] Application users cannot publish to `__sentinel__:hello` on Sentinel-monitored data nodes.
- [ ] TLS enabled on data ports and replication/Cluster bus/Sentinel paths per policy.
- [ ] If TLS-only, verified `port 0` or plaintext listeners properly blocked.
- [ ] Certificate SAN/EKU/validity/chain match DNS/IP clients actually dial.
- [ ] Under mTLS, peers carry valid client certs/keys and CA trust.
- [ ] CA private key is absent from Redis/Sentinel/Java nodes.
- [ ] CA rollover trusts both old and new CAs before swapping leaf certs.
- [ ] New leaf certs verified with **new TLS handshakes**, including post-failover.
- [ ] Verified Sentinel and Cluster DNS/announce endpoints after promote/redirect.
- [ ] Certificate expiry monitoring covers idle/standby nodes too.
- [ ] Tested ACL, TLS, replication, Sentinel quorum, and Cluster reconnect in isolation.
- [ ] Alerts configured for auth failures, ACL denies, TLS failures, secret version drift, and stale consumers.
- [ ] Java retries handle uncertain-outcome timeouts via idempotency/reconciliation, never blind repeats.
- [ ] Runbooks exist for compromise, lockout, rollback, and recover-forward.
- [ ] Post-rotation: retired old secret manager versions, cleaned deployment refs, and archived audit evidence.

**Key takeaways:** Redis security does not stop at `AUTH` or `tls-port`. A trustworthy strategy demands **separated identities, minimal ACLs, versioned secret management, TLS peer verification, safe rotation ordering, sync across replicas/Sentinel/Cluster, and genuine Java reconnects using new credentials**. For passwords, execute **add → switch → verify → revoke**; for CAs, execute **trust-new → rotate-leaf → verify → untrust-old**. During compromises, address authenticated sessions and node-wide scope, not just deleting a password line from a file.

## References

- [Redis — ACL: managing users, passwords, keys/channels, and persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/security/acl/)
- [Redis — ACL SETUSER: >, <, #, !, resetpass, and user on/off rules](https://redis.io/docs/latest/commands/acl-setuser/)
- [Redis — ACL GENPASS: generating random secrets](https://redis.io/docs/latest/commands/acl-genpass/)
- [Redis — ACL DRYRUN: testing privileges without side effects](https://redis.io/docs/latest/commands/acl-dryrun/)
- [Redis — ACL GETUSER: inspecting user configs](https://redis.io/docs/latest/commands/acl-getuser/)
- [Redis — ACL LOG: auditing authorization/authentication failures](https://redis.io/docs/latest/commands/acl-log/)
- [Redis — ACL SAVE: saving ACLs when using external aclfile](https://redis.io/docs/latest/commands/acl-save/)
- [Redis — CLIENT KILL USER: disconnecting user connections](https://redis.io/docs/latest/commands/client-kill/)
- [Redis — Security: auth, network isolation, and ACL](https://redis.io/docs/latest/operate/oss_and_stack/management/security/)
- [Redis — TLS encryption: certificates, CA, mTLS, replication, Cluster, Sentinel](https://redis.io/docs/latest/operate/oss_and_stack/management/security/encryption/)
- [Redis — Sentinel: monitor ACL, inter-Sentinel, HELLO channel, and auth](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/)
- [Redis — Replication: masterauth details and link status](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/)
- [Redis — Redis Cluster specification: node topology/failover](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
- [Redis — redis-cli: TLS and authentication](https://redis.io/docs/latest/develop/tools/cli/)
- [Redis — Jedis client: connection, authentication, TLS](https://redis.io/docs/latest/develop/clients/jedis/connect/)
- [Redis — Redis Software ACL: differences from Redis Open Source](https://redis.io/docs/latest/operate/rs/security/access-control/redis-acl-overview/)
