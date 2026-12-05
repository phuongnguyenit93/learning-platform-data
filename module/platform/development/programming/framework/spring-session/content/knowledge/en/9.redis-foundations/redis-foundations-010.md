# Inspecting Data with Redis Tools Without Exposing Identifiers or Attributes

Spring Session stores sessions in Redis so multiple instances of an application can share state. During operations, teams need to observe session counts, TTLs, memory usage, expiration rates, and connection health. However, a session's Redis key can contain or reveal the session ID, and the stored values can contain login credentials, principals, access permissions, or personal data. Even a seemingly harmless inspection command can leak credentials if keys or values are printed to terminals, logs, screenshots, or support tickets.

The goal of safe inspection is to gather enough aggregate data and minimal metadata to diagnose the system while preserving the confidentiality of session IDs and session attributes. This lesson covers choosing Redis commands, handling output safely, restricting access permissions, and designing internal tools for Spring Session operations.

## 1. Understand Which Data Must Be Protected

A Spring Session entry typically spans several stored parts: the session identifier, lifecycle metadata, application-stored attributes, Spring Security authentication details, and auxiliary structures for TTL, indexes, or events. Exact key names and layouts depend on the repository implementation, configuration, and Spring Session version.

| Data | Examples | How to Handle During Inspection |
|---|---|---|
| Session ID | Identifier string in cookies or keys | Treat as a credential; never print, share, or log in raw form |
| Principal/user identifier | Username, email, user ID | Sensitive data; use only with clear purpose and authorization |
| Session attributes | SecurityContext, cart, tenant, workflow state | Do not read in bulk; may contain secrets or personal data |
| Session Redis key | Key with namespace and identifier segment | Can expose the session ID; never output raw key lists |
| TTL/expiration metadata | Remaining seconds or expiration timestamp | Safe to inspect in aggregate or for a controlled sample |
| Redis metrics | Memory, expired keys, evictions, hits/misses | Prefer aggregate metrics not tied to individuals |

A session ID is a bearer credential: anyone holding a valid ID can be recognized by the system as the session owner. Do not treat it as a harmless technical code. Even if a key does not display the ID in plain text, never assume internal keys or values cannot reveal sensitive information.

## 2. Principles of Safe Observation

Before running any command, define the operational question you need to answer. If the question is "Is Redis still up?", you do not need to read keys. If the question is "Is the session namespace growing abnormally?", key counts and aggregate metrics may suffice. If you must investigate a specific session, use an authenticated internal API that returns only filtered metadata.

Apply these principles:

1. **Prefer aggregate data:** Key counts, memory, expired keys, evictions, latency, and hit/miss ratios usually suffice for health checks.
2. **Read only necessary metadata:** If you need a TTL, retrieve only the numeric TTL; do not read values or attributes.
3. **Never output raw identifiers:** Avoid printing keys containing session IDs, cookies, principal names, or session contents.
4. **Limit scope:** Inspect only the specific Redis deployment, database, and namespace of the application under investigation.
5. **Minimize privileges:** Use a Redis ACL account with only the required commands; separate the observer account from the application's write account.
6. **Control output:** Terminals, shell history, CI logs, screenshots, clipboards, and tickets can all become storage locations for leaked sensitive data.
7. **Record intent:** Log who performed the check, when, in which environment, the operational question, and aggregate findings; never record raw session IDs or attributes.

## 3. Start with Redis Commands That Do Not Read Session Values

The following commands provide server- or database-level health details. They are usually good starting points because they do not fetch session attributes.

```text
PING
INFO server
INFO memory
INFO stats
INFO keyspace
```

| Command | Primary Information | Notes |
|---|---|---|
| `PING` | Whether Redis responds | Provides no session details |
| `INFO server` | Version, uptime, and server details | Do not share full output if infrastructure details are restricted |
| `INFO memory` | Used memory, peak memory, maxmemory config | Used to monitor memory pressure |
| `INFO stats` | Total requests, expired keys, evicted keys, keyspace hits/misses, and other counters | Used to spot trends; compare over time |
| `INFO keyspace` | Key count and keys with expiration per database | Aggregate statistics; does not list key names |

`INFO keyspace` may return a line such as:

```text
db0:keys=12000,expires=11800,avg_ttl=1740000
```

This is an illustrative example. `keys` is the key count in the database, `expires` is the number of keys with an expiration, and `avg_ttl` is the average TTL in milliseconds for keys with an expiry as reported by Redis. These numbers include other workloads if the database is shared; do not assume they represent Spring Session alone. When namespace-specific figures are needed, use a filtered counting method with constrained output as shown next.

`INFO` is a point-in-time snapshot, not a historical report. To spot trends, collect metrics periodically via your monitoring system and compare equivalent time windows.

## 4. Counting Keys by Namespace Without Displaying Key Names

`SCAN` iterates over keys in batches and can filter by pattern. It is safer than `KEYS` on a Redis serving live traffic because it avoids scanning every key in a single long blocking command. However, `SCAN` still returns key names to the client. If Spring Session keys contain session IDs, printing the output can expose identifiers.

In PowerShell, you can pipe scan results directly into a line counter so the terminal displays only the count:

```powershell
redis-cli --scan --pattern 'storefront:sessions:*' | Measure-Object -Line
```

In Unix-style shells:

```bash
redis-cli --scan --pattern 'storefront:sessions:*' | wc -l
```

Both examples assume the configured namespace is `storefront:sessions`. Replace the pattern with your application's actual namespace. The counter prints only a line count, though key names still pass through the local process pipeline. Do not enable tracing modes that log pipelines, redirect raw output to shared files, or take screenshots of intermediate processes.

Notes when counting:

- `SCAN` is an iterative cursor traversal that can return duplicate keys in certain cases when keys mutate during the scan; counts are observational estimates, not exact transactional snapshots.
- The `COUNT` parameter is a hint for elements per batch, not a cap on total keys.
- Patterns must be narrow enough to avoid scanning unrelated applications or workloads.
- If the Redis database holds multiple key types, a namespace count does not equal the number of valid sessions. The repository may maintain auxiliary keys for expirations or indexes.
- With Redis Cluster, use cluster-aware tooling and ensure scans cover all primary nodes. Never infer cluster-wide totals from a single node.

Never run the following command in production to list keys:

```text
KEYS *
```

`KEYS` can block Redis when the keyspace is large and prints key names directly to output. Also avoid copying key lists from Redis Insight or GUI tools into tickets.

## 5. Observing TTL Without Reading Attributes

TTL is useful metadata for understanding expiration. Redis provides `TTL` in seconds and `PTTL` in milliseconds. When using them, capture only the numeric TTL for a specific key identified through an approved investigation workflow; never print the key or values in reports.

```text
TTL <key-selected-in-secure-session>
PTTL <key-selected-in-secure-session>
```

Common return values:

| Result | Meaning |
|---|---|
| Positive number | Remaining seconds before the key expires |
| `-1` | Key exists but has no expiration |
| `-2` | Key does not exist at the time of inspection |

Do not infer that a session is still valid solely from the TTL of an auxiliary key. A Redis repository may maintain several keys with distinct roles; Spring Session expiration and cleanup may not remove every key at the exact same instant. Verify session validity through the Spring Session API whenever an authoritative answer is required.

If a key embeds the session ID, even putting that key on the command line can record it in shell history, process lists, or audit logs. Use an internal tool with secure input handling that returns only the TTL, or run the command inside a controlled administrative session. Never paste real keys into docs, chat, screenshots, or incident reports.

## 6. Commands to Avoid When Inspecting Production Sessions

Several commands useful during development can expose session data or degrade performance when run in production.

| Command/Practice | Risk | Safer Alternative |
|---|---|---|
| `GET`, `HGETALL`, `LRANGE`, `SMEMBERS` on session keys | Directly reads values or attributes that may contain sensitive data | Use a Spring Session API that returns only required metadata |
| `DUMP` | Outputs the full serialized content of a key | Use aggregate metadata or test in an isolated environment |
| `MONITOR` | Streams live commands and arguments; may include keys, IDs, or values | Use metrics, filtered tracing, or redacted application logs |
| `KEYS *` | Scans the keyspace in a way that can block Redis and expose key names | Use `SCAN` with a narrow pattern and count output without printing |
| Redis Insight/GUI viewing raw values | Easily exposes keys, attributes, or auth data on screens and clipboards | Use aggregate dashboards or filtered metadata views |
| Exporting all keys/values | Creates copies of session data outside the repository | Never export production sessions; use synthetic data in test environments |

`SLOWLOG GET` also warrants caution: the slow log can retain command names and arguments of slow commands. If arguments include session keys or sensitive values, viewing raw slow logs exposes them. Use it only in controlled workflows, restrict access, and filter/redact before sharing. Never leave `MONITOR` enabled as a routine diagnostic tool.

Never run `FLUSHDB`, `FLUSHALL`, bulk `DEL`, or ad-hoc scripts to delete session keys during an "inspection." Those are mutating operations that can cause mass logouts or corrupt index/expiration structures. Use session management APIs and controlled operational procedures if sessions genuinely need revocation.

## 7. Using Redis ACLs and Least-Privilege Observer Accounts

Redis ACLs let you restrict users by command, key pattern, and channel. An observer account should be separate from the account the application uses to write sessions. Exact configuration depends on your Redis version and how the repository operates; never copy a sample ACL straight into production without verifying the commands actually needed.

An appropriate workflow includes:

1. Create a dedicated user for monitoring/diagnostics.
2. Grant only connection permission and required metadata-reading commands such as `PING`, `INFO`, `SCAN`, or appropriate metrics commands.
3. Restrict key patterns to the application's namespace if specific key access is needed; remember that reading key names can still reveal identifiers.
4. Never grant `FLUSHDB`, `FLUSHALL`, `CONFIG`, `EVAL`, `DEL`, `SET`, or unnecessary admin privileges to an observer account.
5. Protect ACL credentials, use TLS where appropriate, and rotate credentials per organizational policy.
6. Test ACLs in staging with the real repository to verify the application account still has every permission needed to run.

Illustrative example creating a user limited to a few aggregate read commands (verify syntax and command categories for your Redis version):

```text
ACL SETUSER session-observer on >REPLACE_WITH_SECRET \
  +ping +info +scan
```

Never place real secrets in shell history or documentation. In environments with strict ACL governance, provision users through a secret manager or audited admin tooling. The sample command above is not a complete policy for every Redis version or dashboard.

## 8. Building a Diagnostic Endpoint That Returns Only Filtered Metadata

Operations teams often need to know whether a session exists, when it was created, its last access time, and its timeout. You can build an internal endpoint using `SessionRepository` to read the session while returning only permitted fields. Never return raw session IDs or full attributes.

Example service returning minimal metadata:

```java
import java.time.Duration;
import java.time.Instant;
import java.util.Optional;

import org.springframework.session.Session;
import org.springframework.session.SessionRepository;
import org.springframework.stereotype.Service;

@Service
class SessionDiagnosticsService {

    private final SessionRepository<? extends Session> repository;

    SessionDiagnosticsService(SessionRepository<? extends Session> repository) {
        this.repository = repository;
    }

    Optional<SessionMetadata> inspect(String sessionId) {
        Session session = repository.findById(sessionId);
        if (session == null) {
            return Optional.empty();
        }

        return Optional.of(new SessionMetadata(
                session.getCreationTime(),
                session.getLastAccessedTime(),
                session.getMaxInactiveInterval()));
    }

    record SessionMetadata(
            Instant createdAt,
            Instant lastAccessedAt,
            Duration maxInactiveInterval) {
    }
}
```

This is only an illustrative service; any endpoint calling it requires strong authentication, role-based access restricted to operations staff, rate limiting, access auditing, and careful handling of how the session ID is passed. When showing results to support staff, return only `found`, session age, idle duration, and timeout; never return the ID or attributes. An API that accepts a session ID must still treat the input ID as a secret and avoid writing it to access logs.

When only statistics are needed, use aggregate metrics instead of individual session lookups. When looking up sessions by principal, use an indexed repository and an authorized administrative workflow; never let clients arbitrarily query other principals.

## 9. Anonymizing Identifiers When Correlating Logs

Sometimes you need to know whether two log entries belong to the same session without revealing the session ID. You can generate a fingerprint using HMAC with an environment-specific secret. HMAC is safer than an unkeyed hash for potentially guessable identifiers because log readers cannot easily brute-force common IDs without the secret.

```java
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

final class SessionFingerprint {

    static String of(String sessionId, byte[] hmacSecret) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(hmacSecret, "HmacSHA256"));
            byte[] digest = mac.doFinal(
                    sessionId.getBytes(StandardCharsets.UTF_8));
            return Base64.getUrlEncoder().withoutPadding()
                    .encodeToString(digest);
        } catch (Exception ex) {
            throw new IllegalStateException("Cannot create session fingerprint", ex);
        }
    }
}
```

The HMAC secret must come from a secret manager, never hardcoded in source code or written to logs. Use distinct secrets across production, staging, and development so fingerprints cannot correlate across environments. When long-term correlation is unnecessary, rotate fingerprints daily or per incident to reduce cross-time behavioral correlation.

A fingerprint can still link actions within the same session, so avoid putting it in high-cardinality metric labels or sharing it broadly. Store it only in access-restricted logs with appropriate retention limits.

## 10. Dashboards and Metrics Suitable for Spring Session

Operational dashboards should focus on system health rather than displaying user lists or session IDs.

| Category | Metrics to Display | Avoid Displaying |
|---|---|---|
| Redis health | Availability, ping latency, reconnects, command errors | Credentials, client command arguments |
| Memory | Used memory, peak memory, maxmemory headroom, fragmentation | Raw key/value samples |
| Keyspace | Total keys, keys with expiration, key count trends by namespace | Lists of keys containing session IDs |
| Expiration | `expired_keys`, TTL histogram distribution if safely measurable | IDs of recently expired sessions |
| Eviction | `evicted_keys`, eviction rate | Contents of evicted keys |
| Application | Session lookup hits/misses, create/delete/expire counts, repository latency | Session IDs or principals as labels |
| Serialization | Serialize/deserialize errors by exception type | Full error payloads if they contain session data |

Metrics should use bounded labels such as `service`, `environment`, `instance`, or `operation`. Avoid labels by session ID, username, email, arbitrary tenant, or Redis key because cardinality explodes quickly and can leak data. In serialization error logs, record only the necessary class name or error type; never dump the object or payload.

## 11. Workflow for Investigating a Session Incident

When users report unexpected logouts or sessions not sharing across instances, work from aggregate data down to minimal metadata:

1. Check Redis `PING`, availability, latency, and connection errors.
2. Inspect `INFO memory`, `INFO stats`, and `INFO keyspace` to spot memory pressure, evictions, abnormal expiration spikes, or key count shifts.
3. Compare Redis endpoint, database, namespace, cookie name, and serializer configuration across instances.
4. Inspect request/response cookies in a secure environment; mask cookie values before saving screenshots or sending reports.
5. Use an authorized diagnostic API to inspect session state without returning attributes.
6. When log correlation is needed, use HMAC fingerprints instead of raw session IDs.
7. If serializer issues are suspected, inspect exception types and involved classes in a restricted environment; do not print payloads.
8. If sessions must be revoked, use Spring Session APIs or controlled admin tools rather than bulk scan-and-delete operations.

Expand detail at each step only when existing evidence does not yet answer the question. Never start by dumping the entire Redis keyspace or session data.

## 12. Testing Observability Tooling

Before using a dashboard or script in production, test it with synthetic data in staging and confirm outputs contain no session IDs, principals, or attributes.

Checks to include:

- Create a test session with synthetic attributes, then verify the dashboard displays only permitted counts/TTLs/metadata.
- Run the scan command piped to a line counter and confirm the terminal shows only the count, not raw keys.
- Verify shell, CI, and audit logs do not store command arguments containing keys or session IDs.
- Confirm the Redis observer ACL cannot write or delete data beyond its intended scope.
- Test the diagnostics endpoint as an unauthorized user (must be rejected) and verify authorized access is audited.
- Confirm HMAC fingerprints cannot be generated without the secret and the secret never appears in logs.
- Test against Redis Cluster if production uses clustering; confirm scan tools and metrics cover all primary nodes.
- Verify dashboards have no labels containing session IDs, usernames, or Redis keys.

Never use real user sessions to test raw data viewers. Create synthetic data with IDs and attributes that carry no personal information.

## 13. Command Quick-Reference Table

| Need | Command/Practice | Safe Output to Retain |
|---|---|---|
| Check if Redis is alive | `PING` | `PONG` or connection error |
| View memory usage | `INFO memory` | Aggregate memory statistics |
| View overall key counts | `INFO keyspace` | Key count, expiring key count, average TTL |
| View expiration/eviction stats | `INFO stats` | Aggregate counters |
| Count namespace keys | `SCAN`/`--scan` piped to counter | Count only; do not save raw key list |
| Check TTL of an approved key | `TTL` or `PTTL` via secure tooling | Numeric TTL only, without logging the key |
| Verify session validity | Authorized `SessionRepository` API | Found/not found and filtered metadata |
| Correlate logs for one session | HMAC fingerprint | Access-restricted fingerprint, not the session ID |

Avoid `KEYS *`, `MONITOR`, `GET`/`HGETALL`/`DUMP` on production sessions, and any bulk delete operations solely for observation.

## 14. Key Principles to Remember

- Redis keys and session IDs must be treated as sensitive data; session attributes can hold credentials or personal information.
- Start with `PING`, `INFO memory`, `INFO stats`, and `INFO keyspace` to gather aggregate numbers.
- Use `SCAN` with a narrow namespace; pipe output straight to a counter so raw key names are never printed.
- Run `TTL`/`PTTL` only on keys selected through a secure workflow; retain only the numeric result and keep real keys out of history/logs.
- Never routinely use `KEYS *`, `MONITOR`, or value-reading commands to inspect production sessions.
- Separate the Redis observer account, enforce ACLs and least privilege, and never grant write/delete permissions to observation-only tools.
- Diagnostic endpoints must authenticate, authorize, audit, and return only permitted metadata.
- Use HMAC fingerprints when log correlation is required; protect the secret and limit retention.
- Dashboards should use aggregate metrics, never session IDs or principals as labels.
- When checking whether a session is valid, use the Spring Session API; do not infer validity merely from a Redis key's existence.
