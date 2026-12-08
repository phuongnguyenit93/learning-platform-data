# Checking Environment Configuration and Serialization Compatibility Errors

An application that runs fine locally yet fails to read Redis data in a deployed environment may be hitting two distinct problem classes. It may be connecting to the wrong endpoint, logical database, or namespace. Or it may be reading the exact right key, yet failing to decode bytes written by a different version of the application.

Verify the full data path before swapping serializers, wiping caches, or bumping timeouts. This lesson builds a diagnostic workflow from effective configuration down to Redis data types, byte contracts, and cross-version compatibility in Spring. The goal is to fix the root cause while preserving safe data recovery paths.

Property examples use Spring Boot 3.2 as a baseline; Jackson examples use Spring Data Redis 3.2 and Jackson 2. These serve as concrete API reference points rather than claims about property names or serializer classes across every version line.

## 1. Map the Path from Request to Read Bytes

A product read must align across multiple layers:

```text
Effective profile and configuration sources
    -> actual injected template / cache manager bean
    -> connection factory and client
    -> Redis endpoint or topology
    -> logical database and namespace
    -> key bytes
    -> Redis data type
    -> value or field bytes
    -> deserializer and business schema
```

A failure in an earlier layer can masquerade as a failure in a later one. For instance, a missing key in database 0 does not prove the serializer is wrong; the writer may have targeted database 1. Conversely, a successful `PING` does not prove the reader can decode stored values.

A minimal investigation record should capture non-sensitive context:

| Category | Information Needed |
|---|---|
| Deployment | Build ID, Boot/Spring Data/client line, rollout timestamp |
| Environment | Active profiles, expected config sources, application namespace |
| Connectivity | Topology, target endpoint, port, TLS, and logical database |
| Data component | Template or cache manager bean, cache name if applicable |
| Byte contract | Key/value/hash-field serializers, DTO type, schema version |
| Symptom | Operation type, root exception, cache miss vs. unreadable payload |

Never put passwords, tokens, credential-bearing URIs, or full payloads into default diagnostic logs.

## 2. Classify Symptoms Before Changing Anything

| Symptom | First Area to Check |
|---|---|
| Host cannot be resolved | DNS and hostname resolution from the Java runtime environment |
| Connection refused or connect timeout | Endpoint, port, routing, and whether Redis is listening |
| TLS handshake error | TLS mode, trust store, certificate chain, and hostname verification |
| `NOAUTH` or `WRONGPASS` | Identity and effective secret values |
| `NOPERM` | Command and key-pattern ACL permissions |
| `GET` succeeds but returns no value | Endpoint, logical database, namespace, TTL, and key bytes |
| `WRONGTYPE` | Command does not match the key's Redis data type |
| `SerializationException` or parse failure | Do writer and reader share the same byte contract? |
| `ClassCastException` after read | Actual deserialized object type differs from expected type |
| Fails only while old and new pods coexist | Data contract across deployed versions |
| Fails only on certain older keys | Unmigrated legacy serializer or schema format |

Exceptions can be wrapped across multiple layers by Spring and the client driver. Read the inner root cause and exact failing operation instead of treating every error as a generic `RedisConnectionFailureException`.

Never catch all exceptions and return `null` just to keep an API error-free. Doing so makes cache misses, schema mismatches, permission denials, and network outages indistinguishable.

## 3. Verify Active Profiles and Configuration Namespaces

Example Boot configuration at this lesson's baseline:

```yaml
spring:
  data:
    redis:
      client-type: lettuce
      host: ${REDIS_HOST}
      port: ${REDIS_PORT:6379}
      username: ${REDIS_USERNAME}
      password: ${REDIS_PASSWORD}
      database: 0
      connect-timeout: 2s
      timeout: 1s
      ssl:
        enabled: true
```

This example assumes the endpoint requires TLS and ACL username/password. Systems without those mechanisms must match their real contract rather than copying the template verbatim and ignoring placeholder or handshake failures.

Common configuration pitfalls:

- The deployment profile is not activated, so `application-prod.yml` is never loaded.
- Environment variables or command-line flags override file values.
- The app runs Boot 3.2 while following an older Boot example using `spring.redis`.
- A `.env` file exists, yet the launcher never loads it into the Java process environment.
- An effective connection URI specifies a different endpoint than the YAML host/port fields.
- A custom bean hard-codes an endpoint and ignores standard Boot properties.

Verify effective runtime values with secrets redacted rather than inspecting source YAML files alone. When using Actuator to inspect configuration, ensure access controls and secret masking are properly configured; never expose diagnostic endpoints broadly just to read passwords.

## 4. Evaluate Host Reachability from the Java Process

`localhost` inside a container usually resolves to the application container itself—not a sibling Redis container or the developer host machine.

A successful connection from a laptop does not prove the pod shares the same DNS, routing, and certificate trust store. Test from an environment matching the application's actual network conditions.

With Sentinel, data endpoints advertised by Sentinel must be reachable, not only the Sentinel seeds. Sentinel credentials and data-node credentials may also differ.

With Cluster, seed nodes are merely discovery entry points; every redirected node must have valid addresses and certificates. Redis Cluster uses database 0. A standalone client throwing `MOVED` errors is not a serializer bug to fix in `ObjectMapper`.

Avoid swapping endpoints repeatedly by guesswork while testing the same keys. Record the topology and environment identity explicitly so you do not accidentally read or pollute a different Redis instance.

## 5. Identify Which Bean Actually Executes the Operation

One application can simultaneously contain:

```text
StringRedisTemplate
RedisTemplate<String, ProductSnapshot>
RedisCacheManager for @Cacheable
Redis Repositories with dedicated mapping
ReactiveRedisTemplate
A manually instantiated Lettuce or Jedis client
```

These do not automatically share serializers and may not even share the same connection factory.

Questions to answer:

1. Which bean is injected into the failing service? Are qualifiers or `@Primary` involved?
2. Did a manual factory or client bean cause auto-configuration to skip default beans?
3. Which namespace and serialization pairs does the cache manager use?
4. What Hash mapping does a Repository use, and how does it differ from a template's JSON String?
5. Does the reactive pipeline define its own serialization context?

For example, changing `setValueSerializer` on a `RedisTemplate` does not update `@Cacheable`'s serializer. Redis Repositories also do not use that template value serializer to store whole entities as JSON Strings.

When multiple independent Redis instances exist, keep bean names, qualifiers, and resource ownership unambiguous. Inspecting one factory while requests actually hit another produces misleading evidence.

## 6. Verify Whether Keys Match Byte-for-Byte

Identical Java strings do not guarantee identical key bytes. A UTF-8 String serializer and a Java native serializer generate different byte sequences from the same literal in source code.

Beyond serializers, keys can diverge due to:

- Environment prefixes or cache names.
- Namespace versions.
- Tenant, locale, or currency segments.
- Case sensitivity, whitespace, or Unicode normalization.
- Delimiters or ID formatting.
- Spring Cache's `KeyGenerator`.

Example:

```text
catalog:v1:product:815
shop:v1:productById::815
catalog:v2:product:815
```

These are three distinct keys. Not seeing the first key does not mean an entry written by `@Cacheable` under the second key vanished.

To inspect key serialization, use a non-sensitive diagnostic key name and compare the generated bytes. Never dump raw bytes of arbitrary business keys to logs.

If legacy keys were written with Java native serialization, plain String patterns will not find them as expected. Even then, never launch unbounded `KEYS` scans across production; narrow the scope and use controlled inspection tools.

## 7. Distinguish Missing Keys from Unreadable Values

On an identified and authorized key:

```redis
TYPE catalog:v1:product:815
PTTL catalog:v1:product:815
```

If it is a Redis String:

```redis
STRLEN catalog:v1:product:815
GET catalog:v1:product:815
```

If it is a Redis Hash:

```redis
HGETALL catalog:v1:product:815
```

Each command answers a specific question:

- `TYPE` reveals the Redis structure, not the Java class.
- Positive `PTTL` is remaining lifetime in milliseconds; `-1` means no TTL, `-2` means missing key at inspection time.
- `STRLEN` shows byte length of a String without printing the payload.
- `GET` or `HGETALL` inspects values within authorized limits.

Data can mutate between commands, so separate existence and read checks do not form an atomic snapshot. For stricter consistency during investigation, use an appropriate capture or scoped query mechanism.

A Redis String containing a JSON object is still a String, not a Hash. Running `HGETALL` on it returns `WRONGTYPE`; adjusting trust stores or increasing command timeouts will never fix that.

### 7.1. CLI Display Output Is Not Always Raw Stored Bytes

Command-line tools often add outer quotes and escape characters when rendering bytes. Seeing `\"` on screen does not automatically prove JSON was double-encoded.

Inspect display mode, byte length, and actual raw bytes for an authorized payload. Raw output is helpful for confirmed safe text, but avoid printing raw binary or sensitive values to terminals or logs.

## 8. Recognizing Commonly Confused Payload Formats

| Stored Format | Expected by Reader | Typical Symptom |
|---|---|---|
| Plain UTF-8 text | JSON object | Parse error because text is not valid JSON |
| JSON object | Java native serialization | Invalid stream header |
| Java native serialization | JSON | Leading binary bytes are not valid JSON |
| JSON object without type metadata | Generic reader expecting metadata | Unknown type or generic map returned |
| JSON with old Java class name | Reader lacking that class | Type ID resolution or class-not-found error |
| JSON String containing JSON text | Reader expecting a DTO object | String token encountered instead of object start token |
| `Map`/`List` from generic reader | Code casting directly to DTO | `ClassCastException` |
| JSON-quoted numeric string | Redis `INCR` command | Value is not a valid integer |

A single-version round-trip test only proves the writer and reader agree with themselves. It does not prove compatibility with payloads written by older deployments or services in other languages.

Java native serialization also couples tightly to class compatibility and trust boundaries. Never deserialize untrusted or unknown-origin payloads just to guess types. When handling legacy data, verify its origin, know its exact format, and enforce an explicit class allowlist per application security policy.

Likewise, never enable unrestricted polymorphic deserialization simply to make an exception go away. Runtime object instantiation from external bytes must obey clear trust boundaries.

## 9. Defining a Strongly Typed JSON Contract

Suppose a cached DTO is:

```java
import java.time.Instant;

public record ProductSnapshot(
        int schemaVersion,
        String id,
        String displayName,
        Instant updatedAt) {
}
```

Sample document:

```json
{
  "schemaVersion": 1,
  "id": "815",
  "displayName": "Compact keyboard",
  "updatedAt": "2026-11-29T10:15:00Z"
}
```

The contract must also specify required fields, timestamp conventions, accepted schema versions, and handling of new fields. Syntactically valid JSON does not automatically constitute a valid `ProductSnapshot`.

Configuring a typed serializer at this lesson's Spring Data Redis baseline:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(new JavaTimeModule());
mapper.disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);

var serializer = new Jackson2JsonRedisSerializer<>(
        mapper, ProductSnapshot.class);
```

These classes come from Jackson, Jackson's Java Time module, and Spring Data Redis serializers. Keep dependencies aligned with project version management.

Never implicitly mix a writer emitting ISO-8601 dates with a reader expecting numeric epoch timestamps. Likewise, never assume two `ObjectMapper` instances behave identically merely because both are Jackson; modules, naming strategies, date formats, and type metadata settings can all differ.

Declaring `RedisTemplate<String, ProductSnapshot>` does not wire this serializer automatically. Attach it explicitly to the value serializer slot and configure the key serializer separately. For Hashes, configure hash-key/hash-value serializers or repository mapping accordingly.

## 10. Checking Compatibility Across Each Dimension of Schema Change

Not all schema changes carry equal risk:

| Change | What to Verify |
|---|---|
| Adding an optional field | How older readers handle unknown fields |
| Adding a required field | How older stored payloads missing the field are handled |
| Renaming a field | Whether readers have aliases or a migration plan |
| Changing a String to an object | Whether older readers can still parse it |
| Changing currency or time units | Semantic drift even though JSON types look identical |
| Changing package/class in type metadata | Whether old type IDs still resolve |
| Changing key serializer | Whether new writers compute different physical keys |
| Switching Redis String to Hash | Whether all readers/writers switch structures together |

Ignoring unknown JSON properties supports certain additive changes. It does not solve missing required fields or fields whose meaning changed under the same name.

Verify numeric field ranges and precision across languages. A Java `long` does not guarantee every non-Java reader preserves exact integer precision in its default numeric type.

## 11. Compatibility Matrix for Rollouts and Rollbacks

During rolling deployments, old and new writers coexist. Redis entries also outlive terminated pods.

Minimal compatibility matrix:

| Writer | Reader | Question |
|---|---|---|
| Old version | Old version | Is the current baseline working? |
| Old version | New version | Can the new reader decode existing stored data? |
| New version | Old version | Can old pods or a rolled-back binary decode new data? |
| New version | New version | Does the new contract work end to end? |

Test against real sample payloads from the legacy contract or controlled fixtures. Serializing with the new writer and immediately deserializing with the new reader leaves both cross-version cells untested.

If backward reading is unsupported, isolate incompatible formats using versioned namespaces or planned cutovers. Rolling back binaries while leaving incompatible payloads behind can keep the rolled-back version failing.

TTLs will not always clear the problem for you: keys may lack TTLs, rewrites may extend TTLs, or business data may outlive rollout windows.

## 12. Connectivity Probes vs. Data Probes Serve Different Goals

A successful `PING` proves a basic command path works under current credentials. It does not validate DTO serializers, key prefixes, write permissions in business namespaces, or compatibility with legacy data.

A data probe can write a non-sensitive diagnostic value through the exact target template under a dedicated key with a short TTL, then read it back via the same path. Conceptual example:

```text
key: diag:{probe:<unique-id>}:value
value: a non-sensitive sample payload
TTL: short and bounded
```

Keep probes inside authorized diagnostic namespaces, avoid real keys, and ensure cleanup. Never overwrite production product keys just to run diagnostics.

A self-written, self-read probe verifies only the current code path. To check cross-version compatibility, add reads against fixtures created under the prior writer's contract.

Inspecting the same key via both `StringRedisTemplate` and a typed template helps compare raw text bytes against typed mapping. Never use that technique in request paths to silently accept arbitrary unknown formats.

## 13. Recovery Workflow When Incompatibility Is Detected

First classify the data's role:

| Data Role | Suitable Recovery Direction |
|---|---|
| Cache backed by authoritative source | New namespace, rate-limited repopulation, or scoped eviction of broken entries |
| Reconstructible ephemeral data | Rebuild per contract and lifecycle rules |
| In-flight job/work data | Preserve payloads, transform safely, and reconcile outcomes |
| Primary business data with no external copy | Full migration, backup, and recovery plan |

Never flush all of Redis simply because one cache throws decode errors. The same instance may hold sessions, locks, Streams, or primary state.

A new namespace plan might look like:

```text
catalog:v1:product:815
catalog:v2:product:815
```

Execution steps:

1. Define the `v2` schema, serializer, and TTL.
2. Decide whether to rebuild `v2` from the source of truth or convert `v1` using the known legacy decoder.
3. Deploy readers and writers aligned with the transition compatibility phases.
4. Rate-limit backfill/repopulation to protect Redis and backing stores.
5. Monitor misses, decode errors, latency, and data quality.
6. Preserve rollback options; delete `v1` only after the transition and recovery window ends.

Dual-reading must be explicit. If falling back from `v2` miss to `v1`, the reader must know the exact `v1` format and validate conversion. Never chain "try JSON, try Java serialization, try casting" and accept whichever succeeds.

## 14. Preserving TTLs and Avoiding Stale Overwrites During Migration

Reading legacy bytes and rewriting them under a new serializer can accidentally:

- Turn an expiring key into a persistent key without TTL.
- Reset a full TTL, artificially extending nearly expired data.
- Delete a persistent key by misinterpreting a negative `PTTL`.
- Overwrite newer data written concurrently by another request.

Interpret `PTTL` across all three distinct states. Time also advances between reading TTL and writing back, so copying a number does not freeze the exact original expiration instant.

For caches, rebuilding `v2` from the source of truth with fresh TTLs is often cleaner and intentional. For data whose exact expiration deadline must be preserved, use a deadline-preserving and concurrency-safe strategy.

When migrating in place while writers remain active, verify version conditions or compare prior bytes before overwriting. In Redis Cluster, any multi-key Lua script or transaction must respect slot constraints.

Serializer migration is a data workflow. Changing a bean in application code is not proof that stored bytes migrated safely.

## 15. Never Use Fallbacks to Mask Broken Deployments

A cache may permit falling back to the source of truth during Redis outages. However, if serializer errors are silently treated as cache misses without metrics, a broken deployment can dump 100% of traffic onto the database while continuing to write unreadable bytes.

Keep error policies narrow and observable:

```text
cache miss -> query source per design
transient connection failure -> bounded fallback or retry
schema/serializer error -> record error type, handle entry per policy
permission error -> fix configuration; do not hot-retry
source business error -> propagate business error faithfully
```

When evicting unreadable cache entries is permitted, bound the scope, guard against infinite reload loops, and confirm current readers and writers agree on format. Deleting and immediately rewriting via the same broken writer only fuels a tight error loop.

Never increase timeouts to fix malformed data. Never widen Redis ACLs to fix a `ClassCastException`. Every fix must correspond to evidence from the failing layer.

## 16. Monitoring to Catch Environment Drift Early

Useful metrics include:

- Connection, authentication, and permission errors by operation type.
- Serializer errors tagged by namespace, known schema version, and app build.
- Cache hits, misses, fallbacks, and backing source load.
- Payload sizes and encode/decode latencies.
- Errors emerging specifically during rollout windows or after config changes.
- Migration progress: converted, failed, and remaining entries.

Keep metric labels bounded. Never put per-event IDs, full keys, or arbitrary exception messages into metric tags.

Logs should carry enough context to correlate failures to build, bean, and data contract without exposing credentials or full payloads. Recording schema version, byte size, and policy-approved fingerprints can help; even fingerprints must be reviewed carefully if source values are sensitive or low-entropy.

Monitor fallback-handled decode errors too. HTTP 200 responses do not prove cache configuration is healthy.

## 17. Repeatable Short Diagnostic Checklist

When investigating a concrete issue:

1. Record the operation, build version, and observed root exception or cache miss.
2. Verify active profiles and effective configuration without printing secrets.
3. Confirm the exact bean, connection factory, topology, and logical database.
4. Confirm the namespace and physical key bytes, including cache prefixes.
5. Inspect Redis type, TTL, and payload within authorized bounds.
6. Compare stored payload bytes against the active reader's serializer and schema.
7. Identify which writer version produced the bytes and check the cross-version matrix.
8. Choose a configuration fix, decoder fix, or data migration backed by evidence.
9. Verify by reading back through the exact application path and watch post-fix error/fallback metrics.

Pre-deployment test cases should cover overridden profiles, wrong passwords, wrong logical databases, String keys vs. Java-serialized keys, double-encoded JSON, missing DTO fields, legacy class metadata, payloads from prior writers, and rolling pods running old and new versions together.

A sound diagnosis pinpoints how far the application traveled down the data path, which bytes were read, and which contract broke. Separating environment configuration from serializer compatibility turns Spring Redis troubleshooting into scoped, evidence-driven verification rather than guesswork over configs or wiping data.
