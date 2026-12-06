# Protecting Connections with Authentication, Authorization, and Transport Encryption

## Learning Objectives

After this lesson, you will be able to:

- Trace the connection path from Spring Boot to Redis and identify **who is authenticated**, **who is authorized**, and **where data is encrypted**.
- Distinguish **application/user authentication**, **service-to-Redis authentication**, **Redis ACLs**, **business-layer tenant authorization**, and **network access controls**.
- Configure and verify **proper TLS**: trusted CA chains, hostnames in SANs, certificate expiration, and protection against rogue endpoints.
- Understand when **mTLS** is needed, how to provision/rotate connection credentials, and how to keep passwords out of code, URLs, shell history, and logs.
- Design **least privilege** for cache readers, writers, and maintenance tasks—never granting Redis `+@all` or global key patterns to every service out of habit.
- Integrate Spring Data Redis/Lettuce and contrast in-JVM Caffeine caches (which make no network connection to a cache).
- Verify Redis security across proxies, Sentinel/Cluster, multiple instances, and failovers; handle connection/TLS errors without accidentally bypassing security.
- Build test scenarios, metrics, alerts, and security checklists for production cache systems.

## 1. Why Is Cache Connection Security Part of Data Design?

In the **DATA_CACHING** module, we design keys, TTL, eviction, invalidation, stampede protection, and distributed caching, then apply **Caffeine, Redis, and Spring Cache** to reduce latency and origin load. A Redis cache typically stores data reused across services: product snapshots, session-like state, idempotency metadata, quotas, or query results. If an attacker eavesdrops, spoofs the server, or obtains connection credentials, they can:

- Read data/PII if the cache stores sensitive information.
- Modify or delete cache keys to corrupt data, trigger stale reads, or poison caches.
- Read idempotency/lock/version metadata and disrupt workflows.
- Issue expensive commands, exhaust memory, or degrade service availability.
- Access another tenant's data if namespaces and permissions are poorly designed.

**A cache is not "secondary data needing lighter protection than a database."** A cached value can hold an exact copy of sensitive origin data; improper write/invalidation access can cause multiple JVMs to serve wrong results together.

### Three Separate Questions

1. **Are you talking to the real server, and who can sniff packets?** → TLS, server certificate validation, routing, and network segmentation.
2. **Which commands and cache namespaces may this service execute?** → Redis AUTH/ACL, credential lifecycles, and least privilege.
3. **Which business data may this user or job read/modify?** → Application and authoritative-origin authentication/authorization, tenant isolation, and cache key scoping.

No single layer replaces all the others.

## 2. Trust Boundaries in a Multi-Tier Architecture

```mermaid
flowchart LR
    U[Browser / caller] -->|HTTPS + user identity| GW[API gateway / Spring Security]
    GW -->|authenticated request| S[Spring service]
    S --> L1[Caffeine L1 inside JVM]
    S -->|TLS + Redis credentials| RP[Redis endpoint / proxy]
    RP --> RC[(Redis cache nodes)]
    S -->|authenticated DB connection| DB[(Authoritative source)]
    S -.authorization by principal/tenant.-> POL[Business permission policy]
```

Protection boundaries differ:

| Hop | Primary Mechanism | What It Does Not Solve |
| --- | --- | --- |
| Browser → API | HTTPS, login/token/session, CSRF protection where appropriate, API authorization | Does not protect internal Redis connections |
| Spring → Redis | TLS, endpoint identity, ACL username/password or provider-supported identity | Does not verify which tenant's order the caller may read |
| Spring → Caffeine | In-JVM objects, no separate TCP/TLS for Caffeine | Does not prevent mutable references, heap PII, or unauthorized callers |
| Spring → database | DB connection security, transactions, business constraints | Does not automatically evict Redis/Caffeine on commit |
| Redis proxy → Redis nodes | TLS/mTLS or trusted channel per topology and provider | Client → proxy TLS does not automatically encrypt proxy → backend |
| Replicas/failover/backups | Node auth, internal TLS, role-based admin, backup encryption | Does not ensure freshness or replace business authorization with ACLs |

Never conclude "TLS enabled" simply because **client → load balancer** shows a padlock: inspect every hop carrying sensitive data.

## 3. Minimal Threat Model for a Networked Cache

A useful connection-security design identifies attackers and capabilities.

| Threat | Precondition | Impact | Primary Control |
| --- | --- | --- | --- |
| Traffic eavesdropping | Same network or compromised hop | Exposes keys/values/credentials | End-to-end TLS where needed, server verification |
| Rogue Redis endpoint (MITM) | DNS/routing/CA trust abused | Reads/alters responses, steals secrets | Hostname verification, trusted CAs, DNS/cert controls |
| Leaked Redis credentials | Secret in repo/log/URI, host access | Reads/writes/deletes namespaces | Secret manager, rotation, least-privilege ACLs |
| Lateral movement | Compromised workload in same VPC | Attacks Redis from another pod/VM | Network policies, firewalls, workload identity, ACLs |
| Over-privileged service | All apps use Redis admin user | Deletes other services' data, reads PII | Separate cache users/key prefixes/command ACLs |
| Cross-tenant key collision | Key lacks tenant or shared ACL too broad | Cross-tenant data leak | Business authorization + key scoping + testing |
| Cache poisoning | Untrusted writer, unvalidated parser/value | Serves fake/outdated data | Restricted writers, schema validation, version guards |
| DoS via expensive commands | App account holds uncontrolled admin/scan rights | Latency spikes / availability loss | Least privilege, quotas, monitoring, capacity |
| Expired cert/secret | Missing rotation operations | Cluster-wide connection failures | Expiry alerts, overlapping rollouts, pool reconnect tests |
| Failover to weaker endpoint | Misconfigured discovery/fallback | Silently skips TLS/ACL checks | Uniform security settings across all nodes/proxies |

**Choose controls from the threat model**—not merely ticking "Redis password configured." Passwords do not encrypt the wire, and TLS does not restrict what a stolen account can run.

## 4. Distinguishing Authentication, Authorization, and Encryption

- **Authentication (AuthN)** proves who is connecting: end users via Spring Security, Redis clients via ACL username/password, servers via TLS certificates, or mutual workload identity via mTLS if supported.
- **Authorization (AuthZ)** decides what that identity may do: Redis ACLs for commands/key patterns; Spring business policy for resource, tenant, and action permissions.
- **Encryption in transit** protects wire confidentiality; TLS also provides integrity and peer authentication per configuration.
- **Network controls** limit who can reach the Redis port, yet cannot identify business users or replace TLS when wire confidentiality is needed.

For instance, Alice is authenticated by the API yet lacks permission to read Bob's order:

```text
Alice -- HTTPS/JWT --> Spring API
  Spring checks which orders Alice may read.
  Spring -- TLS/ACL service-redis-reader --> Redis
  Redis knows "service-redis-reader", usually NOT "Alice".
```

Redis authenticates **service identity**, not Alice vs. Bob on a specific key. Even if Redis ACL permits `GET order:*`, Spring must still verify Alice's permission for the queried order.

## 5. Why Redis AUTH Alone Is Not Enough

Redis supports connection authentication, including ACL users in Redis 6+. However, `AUTH` mainly proves the client holds valid credentials; over **unencrypted** traffic, network observers may inspect traffic or credentials depending on context.

### Default User and ACL Users

- In legacy or compatibility setups, one shared password on the `default` user often grants sweeping privileges.
- Redis ACLs support **named users** with active/disabled status, passwords, key patterns, and command categories/commands.
- Managed Redis services may use provider-specific RBAC/identity and restrict raw ACL commands; follow provider documentation.
- Never assume every Redis 6/7/8, Redis-compatible cache, or serverless provider supports identical ACL syntax or commands.

**Principle:** a backend that only reads public catalogs has no business holding credentials capable of `FLUSHALL`, `CONFIG`, `ACL SETUSER`, `EVAL`, or accessing other services' keys. Never use an admin user for ordinary application traffic.

## 6. Designing Redis ACLs by Service and Responsibility

For an app reading only the public catalog:

```text
Redis user: catalog_reader
Allowed key prefix: catalog:public:*
Intended commands: read commands needed for cache lookup, PING/negotiation if needed
Denied: admin, arbitrary writes, deletes, other namespaces
```

A writer/invalidator may need `SET`, `DEL`, `UNLINK`, or version/CAS commands; never grant these automatically to readers.

| Identity | Key Scope | Intended Privileges | Risk If Over-Privileged |
| --- | --- | --- | --- |
| `catalog_reader` | `catalog:public:*` | GET/MGET and needed read commands | Leaks unrelated namespaces |
| `catalog_refresher` | `catalog:public:*`, related metadata | Read, guarded refresh writes | Cache poisoning if writer compromised |
| `order_projection_reader` | `order-view:<tenant-scope>:*` | Read projections per service policy | Tenant leak if app keys omit scope |
| `cache_maintenance` | Designated operational namespaces only | Controlled evict/audit workflows | Accidental whole-cache wipe |
| `redis_operator` | Admin, time-bound and restricted path | ACL/config/cluster ops per authorization | Full cluster takeover |

**Separate Redis rights** from business rules: ACL prefix `order-view:*` isolates services, **not making every order under that prefix readable by arbitrary callers**.

### Illustrative ACL Command (No Real Passwords)

```redis
ACL SETUSER catalog_reader reset on >REPLACE_WITH_STRONG_SECRET ~catalog:public:* +get +mget +pttl +ping
```

This is a **syntax illustration for administrators**, not a command to paste real passwords into production terminals. The value after `>` must be replaced with a secret generated/injected through secure workflows; typing it interactively leaves traces in shell history/audit logs. `reset` wipes prior permissions/credentials for that user; never run it against an active production account without a rotation plan.

Real clients may also send `HELLO`, `CLIENT SETINFO`, pipelining, `SCAN`, or cache-manager write commands. Overly narrow ACLs break handshakes or operations; **observe which commands the client actually emits** and grant the minimum required for your Redis/version/provider—never jump straight to `+@all`.

### ACLs Are Not a SQL/Business Sandbox

Even if a user can only `GET` under `~catalog:public:*`, values stored there can still contain sensitive data if the app **wrote the wrong thing**. Redis ACLs do not inspect schemas, classifications, or row-level authorization.

## 7. Matching Redis Commands to Spring Cache Access Patterns

Spring Cache does not always run just `GET` and `SET`:

- Cache-aside reads call `GET`; cache-miss writes call `SET`/`PSETEX`.
- TTLs, serializers, and key prefixes depend on `RedisCacheManager` configuration.
- `@CacheEvict` may invoke `DEL` or pattern-based clearing; region clears may use `SCAN`/`DEL` depending on implementation.
- Atomic put-if-absent, locking writers, or Redis scripts require additional commands.
- Connection setup may issue `HELLO`, `AUTH`, `PING`, and client metadata commands depending on driver/version.

If a service shares **one Redis connection identity** across read/write cache managers, a read-only ACL may fail. Separate connection factories/users/beans by role, or design the minimal command set for the actual workload and test it. **Never grant global admin merely because `@Cacheable` threw `NOPERM`.**

An ACL-permitted Redis command **never authorizes business mutations**: `DEL stock:sku42` only clears a cache entry and grants no authority over origin inventory.

## 8. What TLS Protects—and What It Does Not

TLS delivers three key guarantees for connection paths:

1. **Confidentiality:** reduces exposure of keys, values, and credentials on the network.
2. **Integrity:** detects in-transit tampering by third parties on the wire.
3. **Peer authentication:** verifies the server presents a certificate chain and name matching the expected endpoint.

TLS **does not** automatically:

- Stop a compromised, legitimately authenticated app from reading data it should not if ACLs are too broad.
- Encrypt data sitting in Redis memory, RDB/AOF snapshots, backups, or JVM heaps.
- Ensure cached values are fresh, tenant-matched, or not unpublished.
- Protect **other** links like Redis proxy → backend or backup → object storage unless separately configured.
- Replace application authorization, idempotency, or auditing.

### Real TLS Means More Than Turning Encryption On

A client accepting any server certificate (`trust-all`) or disabling hostname verification can still build an encrypted tunnel **to an impersonator**. For production Redis connections, validate the certificate chain against a trusted CA and match the endpoint hostname against the Subject Alternative Name (SAN).

## 9. Certificate Chains, Hostnames, and SNI

Typical verification path:

```text
Spring/Lettuce → cache.internal.example:6380
    |
    +-- TLS handshake
    +-- Server sends leaf certificate + intermediate chain
    +-- Client verifies valid CA trust anchor
    +-- Client checks hostname: cache.internal.example in SAN
    +-- Checks validity dates, algorithms/TLS policy per runtime
    +-- Handshake succeeds → only then start AUTH/Redis commands
```

**SNI** helps endpoints/proxies choose the right certificate when sharing IPs across domains. When discovery/cluster/Sentinel redirects across hostnames, verify every reachable target holds a valid certificate and the driver validates endpoints accurately.

Common failures:

- Certificate SAN lists `cache.prod.internal` while the client connects by IP `10.0.0.25`.
- Service switches to a new alias before updating certificate SANs.
- Root/intermediate CA is missing from the JVM/container trust store.
- Certificate expired or node clocks drifted significantly.
- Proxy terminates TLS and forwards plaintext to backend over an untrusted network.
- Client disables hostname verification "just to connect" instead of fixing DNS/certificates.

### Proper Remediation

Fix SANs/DNS and trust chains via certificate provisioning; never switch to `verifyPeer=false` or trust-all managers in production. With internal CAs, manage explicit trust anchors, rotate with overlap, and audit all worker/container images.

## 10. TLS Versions and Cipher Suites

Prefer modern TLS versions supported across client, proxy, and Redis endpoint per organizational security policy; **TLS 1.3** is usually preferred where available, and **TLS 1.2** may remain allowed with strong cryptographic settings. Never re-enable obsolete protocols/ciphers just for an unmanaged legacy client.

Do not copy hardcoded cipher lists from arbitrary blogs without checking your Java runtime, Redis/OpenSSL, and load balancer. Verify:

- Actual JDK and Redis/server versions.
- Enabled protocol/cipher lists and provider policies.
- Certificate key algorithms and key lengths per internal standards.
- Organizational compliance requirements.
- Handshake overhead under load; TLS session resumption/pooling where appropriate.
- Settings on standby/failover nodes and proxies too.

TLS handshakes cost CPU, **yet never disable TLS for latency**. Use sensible connection pooling, bounded long-lived connections, and monitor new-connection rates and latency. Caffeine L1 has no remote connections and incurs no TLS handshakes on cache lookups.

## 11. mTLS: When Both Client and Server Must Prove Identity

**Mutual TLS** requires both peers to present and validate certificates per policy. It fits when adding workload/certificate identity alongside username/password ACLs, or when supported by a service mesh or managed endpoint.

```mermaid
sequenceDiagram
    participant S as Spring app
    participant R as Redis endpoint / proxy
    S->>R: ClientHello, SNI
    R-->>S: Server certificate
    S->>S: Validate CA + hostname
    R-->>S: Request client certificate (if mTLS)
    S->>R: Client certificate + proof of private key
    R->>R: Validate client identity/policy
    S->>R: Redis AUTH/HELLO per design
    R-->>S: ACL-authorized connection
```

Never assume mTLS **automatically replaces Redis ACLs**. Proxies/endpoints may use client certs for network/workload access while Redis still enforces ACL usernames/passwords for command/key permissions. Some providers map cert/IAM identities differently—verify the exact mechanism.

### Managing Client Certificates

- Provision private keys only to workloads needing them, with tight file/secret-mount permissions.
- Never commit `*.key` or private-key bundles to repositories.
- Automate issuance and short-lived/periodic rotation.
- Avoid reusing one client certificate across all services/tenants if policy requires separation.
- Monitor expiration, chains, trust anchors, revocations, and failover behavior.
- Never print raw PEM private keys in logs, stacktraces, or crash reports.

## 12. Network Segmentation: Shrinking the Attack Surface

Place Redis on private networks—never expose it directly to the internet just because "a password is set." Implementation principles:

- VPC/subnets/security groups or firewalls allow traffic solely from authorized workloads/namespaces.
- Kubernetes NetworkPolicies (when enforced by the CNI) permit only required ingress/egress.
- Keep Redis admin/debug ports, metrics, and management endpoints inaccessible to general app workloads.
- Restrict operator access to dedicated, audited bastion/control planes.
- Control DNS/discovery so arbitrary pods cannot hijack Redis routes.
- Separately secure Redis Sentinel, Cluster gossip/bus, replication, and monitoring ports per topology.
- For managed Redis, use private endpoints and provider-specific firewall/RBAC/TLS controls.

**Network policies do not replace AuthN/AuthZ/TLS**: a compromised authorized pod still needs ACL and data-partitioning limits. Conversely, ACLs alone are not enough if a widely exposed Redis endpoint invites DoS or credential brute-forcing.

## 13. Spring Boot + Spring Data Redis: Configuring TLS Connections

For **Spring Boot 3.x** connecting to a TLS/ACL-enabled Redis endpoint, an illustrative `application.yml`:

```yaml
spring:
  data:
    redis:
      client-type: lettuce
      host: cache.internal.example
      port: 6380
      username: ${REDIS_USERNAME}
      password: ${REDIS_PASSWORD}
      ssl:
        enabled: true
      connect-timeout: 2s
      timeout: 1s
```

**This is a sample snippet, not a full production profile.**

- `cache.internal.example` is illustrative; DNS, port, and certificate SAN must match the real endpoint.
- `REDIS_USERNAME`/`REDIS_PASSWORD` must come from a trusted secret source; never commit real credentials in `application.yml`.
- `ssl.enabled: true` enables TLS per client/version mechanics; **CA and hostname verification must still be active**. Never disable certificate verification to silence handshake failures.
- `connect-timeout`/`timeout` are illustrative budgets; tune per SLO, topology, and workload to avoid hanging pools or retry storms.
- Spring Boot **2.x** uses `spring.redis.*` property names; newer versions support SSL bundles with additional properties. Check docs and config metadata **for your exact version** instead of copying YAML blindly across releases.
- For Cluster/Sentinel, never substitute a single fictional `host:port`—configure full topology discovery and security for **every connection target**.

### Never Overlook the Trust Store

If Redis uses an internal CA, configure the **JVM trust store** or **Spring SSL bundle** supported by your Boot version. Keep CA certificates separate from client private keys. Never turn the trust store into "trust all" or bake uncontrolled root CAs into container images.

When configuring Java trust stores, verify paths, formats, passwords, and file permissions for your runtime. A service talking to multiple upstreams must not accidentally replace the default trust store and break other HTTPS connections.

### `RedisCacheManager` Still Needs Its Own Data Policy

Spring Cache uses Redis with serializers, TTLs, key prefixes, and namespaces:

```java
@Configuration
@EnableCaching
class CacheConfiguration {

    @Bean
    RedisCacheManager cacheManager(
            RedisConnectionFactory connectionFactory) {
        RedisCacheConfiguration defaults =
            RedisCacheConfiguration.defaultCacheConfig()
                .entryTtl(Duration.ofMinutes(2))
                .disableCachingNullValues()
                .computePrefixWith(name -> "app:v3:" + name + "::");

        return RedisCacheManager.builder(connectionFactory)
            .cacheDefaults(defaults)
            .build();
    }
}
```

This illustrates `RedisCacheManager` configuration (with corresponding Spring Data Redis imports). Review serialization, allowed types, key design, and provider security for your version. **Cache prefixes do not replace Redis ACLs**, and 2-minute TTLs are merely examples; sensitive endpoints still need business-deadline and `sourceVersion` checks.

### Critical Boundary

`RedisConnectionFactory` connects to Redis using service credentials. HTTP callers must never supply Redis usernames/passwords or keyspaces. Enforce user permissions at the **application service boundary** before touching caches within the authorized scope.

## 14. Testing TLS Paths with `redis-cli`

When authorized operators test permitted environments:

```bash
redis-cli --tls \
  --cacert /run/secrets/redis-ca.pem \
  -h cache.internal.example -p 6380 \
  --user catalog_reader --askpass PING
```

Verification checkpoints:

1. TLS handshake succeeds and validates the server cert against the CA.
2. Connection hostname matches the certificate SAN; verify exact SNI/verification flags for your `redis-cli` version.
3. `catalog_reader` has valid credentials and ACL permission for `PING`.
4. Connection reaches the intended environment/endpoint—not accidentally staging vs. production.
5. Commands outside reader privileges are rejected; **never** escalate permissions just to make a health check pass.

`--askpass` avoids placing passwords in CLI arguments and shell history, though secret entry/provisioning must still follow endpoint security. Never run destructive tests in production; use test accounts and test namespaces.

### Inspecting Certificates Separately with OpenSSL

```bash
openssl s_client \
  -connect cache.internal.example:6380 \
  -servername cache.internal.example \
  -verify_hostname cache.internal.example \
  -CAfile /run/secrets/redis-ca.pem \
  -verify_return_error
```

This tests the TLS/certificate path (when the endpoint speaks TLS directly), **without authenticating Redis/ACLs**. Base conclusions on verification results, exit codes, and certificate details—seeing `CONNECTED` alone does not prove hostname/chain verification succeeded.

### Deliberately Testing a Failure

In a test environment, swap in a hostname alias **missing from the SAN** or an untrusted test CA and verify the client **rejects the handshake**. If the connection succeeds anyway due to `trust-all` or disabled hostname verification, that is a **security bug**, not "good compatibility."

## 15. Never Expose Secrets in URLs, Logs, or Metrics

Inline-secret connection string anti-pattern:

```text
redis://user:password@cache.internal.example:6379
```

Shown strictly as an **anti-pattern**: never embed real passwords in source code, shell commands, stacktraces, or URLs that may be logged. If a framework/provider uses secret URIs, verify all configs, logs, and telemetry redact them beforehand.

### Secret Provisioning Sources

| Method | Benefit | Risk to Manage |
| --- | --- | --- |
| Secret manager with workload identity | Access control, audit, rotation | Availability/permission dependency on secret service |
| Workload secret files / volume mounts | Keeps secrets out of Git, file permissions controllable | File access, lifecycle/mount permissions, hot-reload |
| Securely injected environment variables | Easy Spring integration | Exposed via process dumps, debug endpoints, or app configs |
| Hardcoded in source/image | Zero security benefit | **Never use** |
| Passed in CLI arguments | Convenient for tests, leaks in process listings/history | Avoid; use prompts or secret injection |

**No secret-delivery method is automatically safe in every deployment.** Choose based on orchestrator, OS isolation, threat model, and organizational policy; verify secrets stay out of crash dumps, diagnostic endpoints, heap dumps, and trace exporters.

### Sanitization and Logging

- Never log `RedisURI.toString()` if your library/version can include credentials.
- Never dump full configuration on startup.
- Never include passwords, bearer tokens, cookies, session IDs, or PII-bearing keys in metric labels.
- Redact driver exception details before sending HTTP error responses; restrict access to internal logs too.
- Never run `KEYS *` or `MONITOR` casually to debug production: they add load and expose key names/commands.
- Redis key names **leak sensitive metadata** even when values are encrypted: exclude emails, phone numbers, and tokens from keys.

## 16. Zero-Downtime Credential Rotation

Systems with dozens of Spring instances and connection pools need a practical **rotation** workflow:

```mermaid
flowchart LR
    A[Credential A active] --> B[Create Credential B with equivalent required permissions]
    B --> C[Deploy B to canary, verify TLS + ACL]
    C --> D[Roll out all instances / reconnect pools]
    D --> E[Monitor auth errors and remaining A connections]
    E --> F[Revoke A after transition window]
    F --> G[Audit and remove copies of Secret A]
```

### Step-by-Step Process

1. Provision credential B per policy with **identical command/key scopes**—never temporarily elevate to admin.
2. Canary-test B, verifying expected get/put/evict behaviors.
3. Rolling-deploy so pools reconnect with B; open pooled connections may retain identity A until recycled.
4. Check all app jobs, background refreshers, schedulers, and repair tasks.
5. Watch `NOAUTH`, `WRONGPASS`, `NOPERM`, and reconnect attempts.
6. Once old traffic drains, disable or delete credential A per policy.
7. Confirm old secrets do not linger in manifests, dumps/logs, scripts, or unauthorized backups.

**Never assume updating an environment variable updates already-open connections.** If the client lacks credential hot-reload, recreate connection factories/pools or perform controlled rolling restarts.

### When Certificates Rotate Too

Establish CA chain/trust overlap before swapping server certs; check new cert SANs, trust stores across every image/node, and mTLS client cert renewals. Test both active and failover paths; never wait until expiration to discover one node holds an old CA.

## 17. Redis Cluster, Sentinel, and Proxies: Every Connection Must Be Safe

In simple topologies, apps hit one Redis endpoint. With Cluster/Sentinel:

- Clients connect to **multiple discovered nodes**, not just the initial seed node.
- Redis Cluster `MOVED`/`ASK` redirects send requests to other nodes; drivers must enforce TLS/cert validation on target nodes too.
- Sentinel discovery uses endpoints/credentials/ports and security settings **distinct** from data nodes; check exact driver/provider behavior.
- Cluster node-to-node, replication, gossip, and admin ports carry their own security postures.
- Managed Redis proxies/load balancers may terminate TLS and speak to backends per provider design; know whether backend hops are encrypted, authenticated, or physically isolated.
- Failover reconnection must re-authenticate and never fall back to plaintext if a node lacks a valid cert.

### Hostname Risk Example

```text
Seed: cache-cluster.example.internal (valid cert SAN)
  |
  +-- Driver discovers node-01.internal:6380 (valid cert SAN?)
  +-- Driver discovers node-02.internal:6380 (valid cert SAN?)
  +-- Driver discovers IP 10.0.1.15:6380 (cert has IP SAN?)
```

If Cluster advertises IPs while certs carry only DNS SANs, handshakes fail. Fix advertised addresses, DNS, or cert issuance; **never disable verification**. For managed providers, use officially supported endpoints and driver modes.

## 18. mTLS and ACLs Behind a Service Mesh or Redis Proxy

A proxy might terminate mTLS and connect to Redis as one shared Redis user:

```text
Spring instance A -- mTLS identity A --> Redis proxy
Spring instance B -- mTLS identity B --> Redis proxy
Redis proxy       -- Redis AUTH user "shared_cache" --> Redis server
```

Observations:

- The proxy can distinguish A and B via workload certificates.
- The Redis backend sees only `shared_cache`, **unable to distinguish A from B** unless the proxy maps identities/ACLs properly.
- If the proxy lets every workload read `order:*`, mTLS does not stop A from reading B's orders.
- Redis audits show only the proxy identity; correlate trusted proxy logs/traces for attribution.
- If TLS ends at the proxy, the proxy → Redis link still needs protection per topology and threat model.

**Conclusion:** mTLS proves who called the proxy; **authorization must execute where required identity and resource scopes are known**—never expect Redis to enforce rules on principals it never sees.

## 19. Separating Environments, Namespaces, and Tenants

Separate at minimum:

```text
Environment: prod / staging / test
Service: catalog / checkout / order-projection
Tenant: tenant-9 / tenant-10
Data classification: public catalog / private order / authz metadata
Schema version: v3 / v4
```

Key pattern:

```text
prod:catalog:v3:public:tenant9:product42:vi
prod:order-view:v2:tenant9:order42
```

**Key prefixes reduce collisions; they are not access control.** If two services share Redis credentials allowing `~prod:*` on one endpoint, they can touch each other's data regardless of prefixes. Use per-service ACLs, network segmentation, or separate Redis deployments when risk or compliance demands.

### In Multi-Tenant Applications

- Derive tenant from an authenticated/authorized principal, never an unchecked raw `X-Tenant-ID`.
- Include tenant and all output-affecting variants (locale/currency/schema/permission scope) in keys.
- Cache hits **never bypass** current permission checks, especially for revocation-sensitive data.
- Prefix-based Redis ACLs constrain service-level key ranges; they rarely suffice as per-end-user row-level authorization.
- Background refreshers/evict events must carry accurate tenant namespaces.
- Never allow operators or bulk-delete scripts unapproved wildcards.

### Deciding When Not to Cache Sensitive Data

If values contain access tokens, private keys, PII, or financial accounts, ask whether they **belong in Redis at all**. If yes, beyond TLS you need data minimization, retention, provider encryption at rest, serializer allowlists, backup policies, and tight operator access. Sometimes caching **IDs or public projections** beats caching full objects.

## 20. Application Authorization Must Sit Outside Cacheable Hit Paths

A common bug when adding `@Cacheable`:

```java
@Cacheable(
    cacheNames = "privateOrders",
    key = "#tenantId + ':' + #orderId"
)
public OrderView readOrder(String tenantId, long orderId) {
    permissionService.assertCanReadCurrentOrder(
        SecurityContextHolder.getContext().getAuthentication(),
        tenantId, orderId);
    return repository.loadOrder(tenantId, orderId);
}
```

**Design flaw:** when Spring cache advice returns a hit without running the method body, `assertCanReadCurrentOrder` **is skipped**. If a cached value for a tenant/order is hit by an unauthorized principal, data leaks.

### Explicit Two-Service Boundary

```java
@Service
public class AuthorizedOrderReader {
    private final OrderPermissionService permissions;
    private final CachedOrderProjectionReader cached;

    public AuthorizedOrderReader(
            OrderPermissionService permissions,
            CachedOrderProjectionReader cached) {
        this.permissions = permissions;
        this.cached = cached;
    }

    public OrderView read(
            Authentication caller, String tenantId, long orderId) {
        permissions.requireCurrentReadPermission(
            caller, tenantId, orderId);
        return cached.load(tenantId, orderId);
    }
}

@Service
public class CachedOrderProjectionReader {
    private final OrderProjectionRepository repository;

    public CachedOrderProjectionReader(OrderProjectionRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "tenantOrderProjection",
        key = "#tenantId + ':' + #orderId",
        unless = "#result == null"
    )
    public OrderView load(String tenantId, long orderId) {
        return repository.loadProjection(tenantId, orderId);
    }
}
```

Illustrative Java/Spring code; domain types and beans are project-defined. Calling `cached.load` across **a separate bean** ensures execution passes through Spring's AOP proxy in standard mode. `OrderView` should be an immutable DTO free of JPA lazy proxies. Permission checks must honor your security **freshness contract**; if immediate revocation is required, never rely solely on stale cached grants.

### Two Remaining Risks

1. If `OrderView` differs by principal/role (e.g. hiding internal cost), `tenantId+orderId` **is not an adequate key**. Cache a common/public projection and apply field policies afterward, scope caches appropriately, or avoid shared-caching personalized responses.
2. Between permission check and value usage, **TOCTOU** can occur if origin permissions change. For strict needs, validate/write at the authority within one decision boundary; separating services does not automatically make authorization linearizable.

## 21. Cache Writes and Invalidation: Higher Privilege Than Reads

A service able to write caches can corrupt responses without even reading private data directly:

```text
Catalog read-only service compromised:
    Reads allowed keys, cannot DEL the namespace.

Catalog writer compromised:
    Can SET fake snapshots or DEL namespace keys.

Cache operator compromised:
    Can FLUSHDB/ACL/CONFIG if admin rights are unprotected.
```

Separate:

- **Reader identity** for `GET`/`MGET` and required TTL metadata.
- **Writer/loader identity** for namespace `SET`/expiry/CAS.
- **Invalidator identity** for `DEL`/`UNLINK` or authoritative generation/tombstone updates.
- **Operator identity** for ACL/maintenance/config, isolated from traffic and audited.

### Do Not Grant Uncontrolled Scripting Privileges

If using Redis Lua for compare-and-set, clients may need `EVAL`/`EVALSHA` or Redis Functions. These widen the attack surface; constrain script/function ACLs, key access, slot rules, and input validation. Never grant all admin commands merely because a Lua script failed permissions.

In Redis Cluster especially, multi-key scripts require same-slot routing/hash-slot design per Redis semantics, and still never commit atomically across Redis and an origin database.

## 22. Combining Security with `sourceVersion`, TTL, and Stale Fallback

TLS, ACLs, and cache consistency are **complementary guarantees**:

```text
TLS/ACL PASS:
    App reached real Redis and holds GET permission on key.

Data correctness FAILS if:
    Key holds an expired snapshot.
    Caller lacks resource read permission.
    SourceVersion is below minimumVersion.
    Product was unpublished or permission revoked.
```

Snapshots should carry at least:

```java
public record ProtectedSnapshot<T>(
    String tenantId,
    long sourceVersion,
    Instant sourceLoadedAt,
    Instant hardExpiresAt,
    T data
) {}
```

When using `stale-if-error` during Redis/DB unavailability, verify business validity, permissions, and hard deadlines. **Never use stale authz grants** to ignore an unavailable permission/origin authority on sensitive operations.

For read-your-writes, callers may require `minimumVersion`. Redis failover can regress cached values/version floors under async replication; protect with origin-issued version guards, reconciliation, or bypass/fail-closed when floors are untrusted.

**Local conclusion:** a secure connection does not guarantee valid data, and a once-valid value is invalid once the user loses permissions.

## 23. TLS/AuthN/ACL Failures: Handle Errors Properly Instead of Weakening Security

Connection failures can all look like "Redis unavailable," yet **their security causes and fixes differ sharply**:

| Symptom | Cause to Investigate | Safe Action |
| --- | --- | --- |
| TLS handshake failed | Untrusted CA, SAN mismatch, protocol/cipher, expired cert | Fix endpoint/certificate/trust; never disable verification |
| Hostname verification failed | Connected via IP/alias absent from SAN | Fix DNS, advertised address, or cert SANs |
| Authentication failed / `WRONGPASS` | Wrong/rotated credential | Verify secret version and rollout; never fall back to admin user |
| `NOAUTH` | Client omitted auth or lost auth on reconnect | Fix connection/client config; never open anonymous Redis |
| `NOPERM` | Authenticated user lacks command/key/channel right | Add minimum needed permission; never grant `+@all` |
| Connection refused/reset | Endpoint/SG/firewall/proxy or Redis down | Network diagnostics, bounded retries, alerts |
| Redis timeout after TLS/auth OK | Overload, network latency, or pool contention | Backpressure, origin bulkheads, latency metrics |
| Errors only after Cluster `MOVED`/`ASK` | Redirected node has differing TLS/DNS/credentials | Fix full topology; never fall back to plaintext |
| Errors only after secret rotation | Pool still holds old connections/credentials | Rolling reconnects, canary checks, and revocation timing |

### Avoid Dangerous "Temporary" Workarounds

Things to avoid:

```text
BAD: Enable trust-all for Redis TLS in production.
BAD: Disable hostname verification to connect to cluster IPs.
BAD: Switch from rediss/TLS to plaintext Redis when TLS breaks.
BAD: Use default/admin user when catalog_reader hits NOPERM.
BAD: Log real passwords to debug WRONGPASS.
BAD: On Redis auth error, serve cached private data skipping permissions.
```

If an operation is a public catalog `GET` and Redis fails, bounded Caffeine L1 or origin DB fallbacks may apply. If the operation governs authorization, idempotency, or transactional outcomes, **never treat unverified cached state as authoritative**. Separate transport errors from business decisions.

## 24. Observing Security and Operational Failures Accurately

| Metric / Alert | Meaning |
| --- | --- |
| `redis_connection_tls_handshake_failures_total` | Failed TLS handshakes |
| `redis_certificate_expiry_days` | Remaining time before cert/CA rotation |
| `redis_auth_failures_total` | Connections with bad user/credentials |
| `redis_acl_denied_total` | Denied commands/keys/channels—inspect app behavior |
| `redis_connection_reconnect_total` | Pool churning through reconnects/failovers? |
| `redis_new_connections_per_second` | Connection storms or TLS CPU spikes? |
| `redis_command_latency_p95/p99` | Network vs. Redis saturation? |
| `redis_pool_wait_p99` | Threads stalling for pool connections? |
| `redis_network_timeout_total` | Connected yet operations stalled |
| `redis_role_change_or_failover_total` | Target node and security-posture shifts |
| `redis_memory_eviction_total` | Capacity misses, not TLS issues |
| `cache_unauthorized_scope_rejected_total` | App rejected cached value with wrong tenant/permissions |
| `cache_stale_version_rejected_total` | Values below `minimumVersion` rejected |
| `secret_rotation_pending_instances` | Any app instances still using old credentials? |
| `api_authz_denied_total` | Business permission denials (distinct from Redis ACL denials) |

Metric names are **illustrative suggestions**; drivers/providers may not export them verbatim. On self-managed Redis, operators inspect `ACL LOG` and security audits under dedicated privileges—**never grant `ACL LOG` to regular app accounts**. On managed services, use provider audits/metrics.

### Metrics Must Never Contain Secrets

Safe labels: `environment`, `service`, `cache_namespace`, `error_class`, `region`, `client_pool`, or `node_role` within controlled cardinality.

Never label with raw Redis URLs containing passwords, sensitive cert subjects/internal names, PII keys, principal IDs, or full command arguments. For key-specific debugging, use sampled, redacted, access-controlled, retention-bounded logs/traces.

## 25. Security-Aware Health Checks and Readiness Probes

A readiness probe should not just test "can I open a TCP socket to Redis?" and declare connections healthy:

```text
Layer 1: TCP reachability?
Layer 2: TLS handshake + CA/hostname verification?
Layer 3: Redis AUTH/HELLO succeeded as intended user?
Layer 4: Required read/write command set permitted?
Layer 5: Small safe test-namespace operation works?
Layer 6: Business permissions and cache freshness still validated?
```

Guidance:

- Liveness: is the app process/event loop responsive? **Do not** crash-loop pods just because Redis is briefly down if bounded fallbacks exist.
- Readiness: can the service still meet core contracts? You might remain degraded-ready for public GETs while going unready for Redis-mandatory endpoints.
- Cache probes: use `PING` or safe `GET` within granted ACLs—never `FLUSHALL`/`KEYS *` to prove connectivity.
- TLS probes: verify server identity under the exact same trust policy as production traffic.
- Business authorization: excluded from Redis probes; tested separately against endpoints/permission sources.

During Redis outages, prevent every pod's health probe from creating a reconnect storm. Use backoff/jitter and connection limits; canaries after secret/cert rotation should exercise real connection lifecycles, not one-off connects.

## 26. Securing Redis Pub/Sub and Invalidation Channels

Many Caffeine L1 setups use Redis Pub/Sub for invalidation:

```text
Origin writer COMMITs product v18
    |
    v
Publisher sends "catalog:invalidate" (tenant, id, version)
    |
    +--> Service A invalidates local Caffeine
    +--> Service B invalidates local Caffeine
    +--> Service C invalidates local Caffeine
```

From a **security** standpoint:

- Separate `PUBLISH` and `SUBSCRIBE` rights per role; Redis ACLs support **channel permissions** on supported versions.
- Never let arbitrary services publish "permissions revoked" or "cache value v99" if they lack authority.
- Event payloads need schema validation, tenant/ID/version verification, and publisher controls.
- Pub/Sub is not a reliable log; offline subscribers miss events, requiring TTLs/generation reconciliation/outboxes per contract.
- Apply TLS, credentials, and ACLs to **Pub/Sub connections**, not solely GET/SET pools.

### Beware Spoofed Events

A compromised service holding broad `PUBLISH` rights can trigger mass cache wipes across JVMs or inject fake versions. Never trust version numbers solely because a message carried them; versions come from origin commits, with monotonic consumer validation and reliable reconciliation.

Matching a channel prefix does not make events "trusted" if any client can publish to it.

## 27. Redis Data at Rest and Backups: TLS Does Not Cover Them

TLS encrypts **in transit**, yet cached data can still reside in:

- Redis process memory or memory dumps.
- RDB/AOF snapshots (if persistence is enabled).
- Replica memory/disks and managed-provider backups.
- JVM Caffeine heaps, heap dumps, and core dumps.
- Logs/traces, diagnostic outputs, or debug endpoints.
- Monitoring/backup pipelines authorized to read Redis.

For private data:

1. **Data minimization:** exclude fields unnecessary for the use case.
2. **Value classification:** public/catalog, tenant-specific, restricted/PII, secrets.
3. **Encryption at rest:** via Redis/provider features, volume/backup encryption, and app-layer encryption with clear key lifecycles when needed.
4. **Retention/erasure:** TTLs/eviction do not satisfy backup/log/dump deletion duties.
5. **Key management:** KMS and rotation policies; never commit encryption keys alongside encrypted values.
6. **Least-privilege operator access:** restrict who can dump/restore/snapshot.
7. **Serializer allowlists/schemas:** never enable uncontrolled deserialization gadgets/polymorphic types just because Redis holds JSON.

Application-level value encryption adds CPU and key-rotation complexity; weigh against your threat model and never treat it as permission to disable TLS or skip Redis ACLs.

## 28. Common Attack Scenarios and Defenses

| Scenario | Vulnerability | Defense |
| --- | --- | --- |
| Attacker can sniff private network | Plaintext Redis | Proper end-to-end TLS, server verification |
| DNS redirected to rogue Redis | Client accepts any cert | CA + SAN hostname validation, DNS controls |
| Reader credential leaked | Reader holds `+@all` | Named ACL user scoped by key/command, rotation |
| App calls `DEL` on another namespace | Overbroad key patterns | Separate users/namespaces, separate deployments where needed |
| Maintenance job uses prod admin key | Admin secret embedded in code | Separate operator identity, time-bound access, audits |
| User B reads A's order on `@Cacheable` hit | AuthZ inside method body skipped | Authorize before cache, tenant keys, field policies |
| Cache key has only `orderId` | Multi-tenant collision | Namespace/tenant from trusted principal |
| Redis failover hits node with bad cert | Inconsistent cluster TLS discovery | Test full topology; fix SANs/advertised hosts |
| Secret rotation breaks service | Pool retains old connection, A revoked early | Dual-credential overlap, rolling rollout |
| Cache poisoned by compromised writer | Over-privileged writer | Restrict writers, validate schemas/versions, audit |
| Redis outage "fixed" by plaintext fallback | Drops transport security | Fail bounded; never downgrade security posture |
| Redis ACL throws `NOPERM` | Team grants `+@all` "to make it work" | Trace needed commands and grant minimal permissions |

### Cache Poisoning Without Compromising the Database

If a Redis writer is compromised and can write `catalog:public:product42`, it can inject fake JSON prices. TLS will not stop it because the client **is validly authenticated**. Limit impact via narrow service identities, writer/reader separation, schema validation, `sourceVersion`/generation guards, and checking final checkout prices at the Pricing authority instead of cached hints.

## 29. Integration Test Suite for TLS and ACLs

Run all destructive/reconfiguration tests solely against an **isolated test Redis instance/namespace**, never production.

| Test | Setup | PASS Criterion |
| --- | --- | --- |
| Valid TLS | Spring/Lettuce to server with valid CA + SAN | Connection/auth/commands succeed |
| Wrong CA | Test client trust store omits server CA | TLS handshake fails |
| Wrong SAN | Client connects via alias absent from cert SAN | Hostname validation fails |
| Expired cert | Test server presents expired cert | Connection rejected per TLS policy |
| TLS plaintext fallback | TLS-only endpoint, try non-TLS config | App refuses to downgrade to plaintext |
| Bad credentials | Valid username, wrong password | Auth fails without admin fallback |
| ACL allowed GET | Reader queries `catalog:public:test:1` | Succeeds |
| ACL denied SET | Reader attempts write to test key | Rejected by ACL |
| ACL denied namespace | Reader GETs `order:private:test:1` | Rejected; no value leaked |
| `RedisCacheManager` ops | Test get/miss/put/evict with designated user | Only actually needed commands permitted |
| Rotation overlap | Both A and B valid; roll out B | Zero outage, then A revoked |
| Active pool rotation | Existing connections use A | Reconnect/rollout drops A cleanly before revocation |
| Redis Cluster redirect | `MOVED`/`ASK` to test nodes with valid certs | All connections TLS+hostname verified |
| Redis Cluster bad cert | One target node has SAN mismatch | Verification not skipped even if seed node OK |
| Sentinel security | Test failover/discovery to Sentinel and data nodes | Right credentials/TLS for each node type |
| mTLS (if used) | Valid vs. invalid client cert | Only permitted identities connect |
| Pub/Sub ACL | Separate subscriber/publisher, right channel scope | Cannot publish/subscribe out of scope |
| App tenant test | Users A/B in different tenants, same entity ID | Never returns other tenant's data on cache hit |
| Permission revocation | Order still cached, caller revoked | Authorization denies per contract |
| Misconfigured admin user | App lacks maintenance command rights | Never auto-escalates via fallback |
| Secret leaks | Scan test logs/configs/traces | Zero passwords/tokens/private keys |

### Testing a Real Spring Context

Do not mock `RedisConnectionFactory` alone: mocks hide broken TLS/ACL configs, `NOPERM`, and hostname failures. Use a test Redis endpoint configured with real TLS/certificates (or equivalent integration setup) matching production Spring Boot/driver versions.

Asserting HTTP 200 is not enough: if Caffeine hits, Spring never touched Redis. Test **cold L1 + forced Redis lookup**, Redis command outcomes, TLS handshakes, and credential identities on real paths.

## 30. Hands-On Exercise: Isolating Services and Verifying Secure Connections

A system runs:

- **8 Spring Boot instances** (Caffeine L1).
- **Redis Cluster** shared by Catalog, Order Projection, and Background Refreshers.
- A proxy exposing the TLS endpoint; each Redis node holds its own internal certificate.
- Catalog data is tenant/locale-public; Order Projection contains user PII.
- Current Redis ACLs use one `default` user with `+@all` across all services.
- A recent deploy switched host config from DNS to IP, breaking TLS hostname validation.
- The team proposes disabling TLS verification for a "quick recovery," and later discovers stale cached roles let a revoked user view orders.

**Tasks:**

1. Diagram trust boundaries browser→Spring→Caffeine/Redis→database; where are TLS, AuthN, and AuthZ required?
2. Explain why `default +@all` is risky even on a private Redis network.
3. Design separate Redis identities: Catalog reader, Catalog writer/invalidator, Order reader, and operator, specifying key/command/channel scopes.
4. Analyze how Redis ACLs protect service-to-service boundaries without protecting Alice vs. Bob inside Spring.
5. Explain why switching DNS→IP triggers SAN mismatch and how to fix it without `verifyPeer=false`.
6. For Spring Boot 3.x, propose `spring.data.redis.ssl.enabled` configuration and non-hardcoded secret injection.
7. Write the `redis-cli --tls ... --askpass PING` command and explain why it does not test full `@CacheEvict` permissions.
8. Design negative tests: wrong CA, wrong hostname, expired cert, invalid password, denied command, wrong key prefix.
9. If Cluster redirects to an IP absent from SANs, what topology/cert fixes apply?
10. If a proxy terminates mTLS and uses a shared Redis user, does Redis know Spring service A vs. B? Which layer must enforce policy?
11. Design a zero-downtime A→B rotation handling pooled connections and revocation timing.
12. If the Order endpoint places `@Cacheable` with authorization inside the method body, why do hits bypass checks? Fix using the `AuthorizedOrderReader` pattern.
13. If order permissions are revoked, should stale cached grants be returned when Redis/auth origin fails?
14. During a Redis auth error with a healthy data source, which fallbacks preserve permissions and prevent stampedes?
15. Specify dashboard metrics/alerts for TLS handshakes, cert expiry, ACL denials, auth failures, pool reconnects, cross-tenant tests, and origin latency.
16. Design a review schedule for keys/values and backups per data classification without mistaking TLS for encryption at rest.

**Hints:** TLS secures channels and endpoint identity; Redis ACLs govern operations by service identity; Spring business authorization governs users and resources. Layers complement rather than replace each other. Fix certificates/DNS instead of disabling verification; retire shared admin credentials; keep authz checks outside cached methods; validate the entire topology across failovers.

## 31. Pre-Deployment Checklist

- [ ] Mapped all segments browser→API→Redis/proxy/nodes, identifying every TLS termination point.
- [ ] Understood Caffeine as in-JVM local cache requiring no Redis/TLS connections on local hits.
- [ ] Redis is never publicly exposed; VPC/firewalls/NetworkPolicies allow only required workloads.
- [ ] All Redis network hops use TLS or approved protections per threat model.
- [ ] Clients verify CA trust chains and SAN hostnames; no trust-all or disabled peer verification.
- [ ] TLS versions/ciphers comply with runtime/provider policies; certs monitored for expiry/rotation.
- [ ] If using mTLS, client certs/private keys are issued and rotated per distinct workload identity.
- [ ] Proxy TLS termination is never mistaken for backend encryption if proxy→Redis runs plaintext.
- [ ] Redis ACLs use named users per service/task, never shared `default`/admin accounts.
- [ ] ACLs scope key prefixes, commands, and Pub/Sub channels to actual privileges.
- [ ] Readers are never given wildcard write/admin rights just because `@Cacheable` lives in the same service.
- [ ] `RedisCacheManager` commands, health checks, and invalidators tested under minimal ACLs.
- [ ] Redis credentials come from secrets management, never hardcoded in Git configs/code.
- [ ] Passwords, tokens, and private keys never appear in URL logs, shell arguments, metrics, or traces.
- [ ] Credential rotation includes overlap, canary testing, rolling reconnects, and revocation scheduling.
- [ ] TLS/ACLs verified across Cluster redirects, Sentinel, failovers, and proxies.
- [ ] All HTTP callers authenticated/authorized in-app without relying on Redis ACLs for user permissions.
- [ ] `@Cacheable` hits never bypass mandatory application-boundary security checks.
- [ ] Tenant/scope/schema/locale dimensions affecting values appear in keys or projection policies.
- [ ] Sensitive cached responses never violate rules via shared/public HTTP caching.
- [ ] Cache values/serializers exclude unnecessary PII/secrets and apply appropriate encryption at rest/retention.
- [ ] Lookups/puts/evictions validate versions/hard deadlines per business rules; TLS never replaces data consistency.
- [ ] Certificate/auth/ACL failures never trigger plaintext fallbacks, admin accounts, or stale permissions.
- [ ] Bounded timeouts/retries, circuit breakers, and bulkheads guard Redis unavailability.
- [ ] Readiness probes validate real connections with proper identities without destructive commands.
- [ ] Integration tests cover negative TLS, ACL denials, tenant isolation, secret rotation, failovers, and revocation.
- [ ] Alerts configured for cert expiry, handshake failures, auth/ACL denials, reconnect storms, and pool saturation.
- [ ] Audit logs/metrics are redacted; operator/debug/backup privileges are separated and periodically reviewed.

## Conclusion

**Securing cache connections requires authenticating identities, bounding permissions, and encrypting transit simultaneously.** TLS with CA/hostname verification ensures Spring talks to the real Redis endpoint over a protected channel; mTLS strengthens workload authentication where supported; Redis ACLs restrict which commands and keys/channels a service can touch. Still, Redis generally sees only **service identity**, unaware which tenant data end users may read. Business authorization must therefore execute at the Spring/domain boundary even on `@Cacheable` hits. Managing secret/credential rotation, certificate expiry, Sentinel/Cluster redirects, network segmentation, and audits matters just as much as flipping an SSL property. Caffeine, Redis, and Spring Cache dramatically lower latency and origin load, **yet a secure wire connection never proves data is fresh, authorized, or valid for a transaction**—both security boundaries and cache consistency must be verified together.
