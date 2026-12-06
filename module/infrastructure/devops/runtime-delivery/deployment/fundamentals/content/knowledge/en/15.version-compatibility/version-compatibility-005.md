# User Session Formats and Shared Cache Data

During a rolling or blue-green deployment, old and new versions may serve requests simultaneously for a period of time. They often share a session store, Redis, a distributed cache, or another intermediate data store. If the two versions interpret data formats differently, a request may succeed on one instance yet fail when routed to another.

For example, the old version stores a session with the field **user_id**, while the new version renames it to **subject_id**. A login request hitting a new instance may create a session that an old instance cannot read. Similarly, the new version writes cache values in a new structure while the old instance still expects the old fields. The result can be users getting logged out, shopping carts disappearing, increased cache misses, failing requests, or overwritten data.

In **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, version compatibility must be evaluated across both application interfaces and data shared between instances. This lesson focuses on session formats and shared caches: how to design schemas that can coexist across versions, how to transition data incrementally, and how to preserve a rollback path while old versions can still read newly written data.

## 1. Why Do Sessions and Caches Cause Failures During Rollouts?

In a single-instance application, in-memory data can be created and read by the same version of code. When scaling out to multiple instances or running multiple versions in parallel, data may be written by one instance and read by another.

Common scenarios:

- Sessions are stored in Redis or a database so users do not lose state when requests reach different instances.
- Cookies carry a session payload signed or encrypted on the server side.
- Shared caches store query results, user profiles, shopping carts, or access permissions.
- Cache keys are used concurrently by multiple services or application versions.
- One version writes a new structure while the old version is still running.
- Cache invalidation or session renewal is executed by multiple versions simultaneously.

The core issue is that data outlives a single process. Code can be replaced in minutes, whereas sessions can persist for hours or days; caches can remain valid until TTL expiration or invalidation. Therefore, data lifecycles must be planned alongside deployment lifecycles.

### 1.1. Sessions and Caches Serve Different Purposes

| Attribute | Session | Shared cache |
|---|---|---|
| Purpose | Preserve state or context for a user session | Speed up access or reduce load on the primary data source |
| Lifecycle | Typically tied to login session or security expiration | Governed by TTL, invalidation, or cache policy |
| Contents | User identity, auth state, CSRF state, cart/session context | Query results, profiles, lookups, computed values |
| Key requirements | Continuity, access control, and revocation | Data correctness, reconstructability, and performance |
| On data loss | May force re-login or lose user state | Can usually be reloaded from the primary data source |
| Schema risk | Unreadable sessions can disrupt users | Unreadable cache entries can increase load or return wrong data |

A cache should not be the sole source of truth for critical business state unless the system has appropriate durability and recovery mechanisms. Sessions must also distinguish convenience data from authentication or authorization info with high security requirements.

## 2. Types of Session Storage

### 2.1. Server-Side Sessions

With server-side sessions, the client typically holds only a session identifier in a cookie. Session data is stored in Redis, a database, or a shared session store. When a request arrives, the application uses the identifier to load the session.

Advantages:

- Sessions can be revoked on the server side.
- Cookies remain small because they hold only an identifier or reference token.
- Sessions can be shared across multiple instances.
- Session data can be updated without requiring the client to resend the entire payload.

Deployment risks:

- Versions must understand the same record format in the session store.
- Serializer or schema changes can make old instances unable to read new records.
- Redis/databases may be written to by multiple versions in varying orders.
- TTL or refresh mechanics may change unexpectedly.

### 2.2. Cookie-Based Sessions

With cookie-based sessions, part or all of the payload is stored on the client inside a cookie. The server verifies a signature or decrypts the cookie upon receiving a request.

Advantages:

- Reduces the need to query a session store on every request.
- Can scale in a stateless pattern if designed properly.

Deployment risks:

- Old versions may not understand payloads issued by new versions.
- Cookies may exceed browser or proxy size limits.
- Signing or encryption keys must be used consistently during transitions.
- Format changes can invalidate all existing cookies.
- Clients may keep sending old cookies until they expire or are cleared.

Cookie signing only protects integrity and authenticates the issuer according to trusted keys; it does not encrypt the contents by itself. If the payload contains sensitive data, choose appropriate protection mechanisms and avoid placing unnecessary data inside cookies.

### 2.3. In-Memory Instance Sessions

Some applications store sessions directly inside process memory. This approach is simple, yet unsuitable if a load balancer can route subsequent requests to another instance or if instances are replaced during a rollout. Sticky sessions can reduce the chance of requests switching instances, but do not solve instance restarts, scale-ins, or traffic shifting to a new version.

For systems requiring high availability, use a shared session store or a controlled stateless session design. If keeping sessions in memory, clearly define state-loss boundaries and behavior when instances are replaced.

## 3. Schema Compatibility Across Multiple Versions

When changing a session or cache schema, consider both reading and writing directions:

- **Backward compatibility:** the new version can read data written by the old version.
- **Forward compatibility:** the old version can read or ignore data written by the new version.
- **Read compatibility:** readers understand the required supported schema versions.
- **Write compatibility:** writers do not produce data that breaks any still-running reader.

In a mixed rollout, ensuring the new version reads old data is not enough. Old instances may receive requests after new instances have written data. Therefore, identify the set of concurrently existing versions and ensure every reader in that set can handle data created by every writer.

### 3.1. Additive Changes

Changes generally easier to keep compatible:

- Adding an optional field with a safe default.
- Keeping the meaning and data type of existing fields intact.
- Adding an enum value when old readers can handle unknown values safely.
- Retaining old fields during the transition period.
- Allowing readers to ignore unrecognized fields if the schema permits.

High-risk changes:

- Renaming or removing fields currently used by old versions.
- Changing data types, such as integer to string.
- Changing units or semantics without changing the name/schema version.
- Flattening nested structures or nesting flat structures without maintaining compatibility.
- Changing how enums or timestamps are serialized.
- Changing key formats so old readers can no longer locate records.

### 3.2. Schema Envelopes and Version Markers

An easy-to-manage approach is storing the schema version alongside the data:

~~~json
{
  "schema_version": 2,
  "user_id": "u-2048",
  "auth_state": {
    "authenticated": true,
    "roles": ["buyer"]
  },
  "preferences": {
    "locale": "vi-VN"
  }
}
~~~

Readers can inspect the schema version and pick the right decoder. A version marker does not automatically create compatibility; code must still explicitly define which versions are supported, how conversions work, and how unrecognized versions are handled.

Do not silently read newer-version data by assuming missing fields take default values if doing so could alter access permissions or business state. For authentication data, ambiguous errors should be handled under a secure policy, such as requiring re-authentication or rejecting the session.

### 3.3. Ignoring Unknown Fields and Handling New Enums

Readers can be designed to ignore unrecognized fields to support field additions. However, new enums must be handled carefully. If an old version receives a **suspended** status while only understanding **active** and **disabled**, defaulting to **active** could improperly grant access.

For fields affecting security or business logic:

- Define explicit behavior for unrecognized values.
- Use domain-safe defaults.
- Emit metrics when encountering new schemas/enums.
- Never coerce an unrecognized value into a higher-privilege state.
- Test old readers against data produced by new writers.

## 4. Designing Session Formats for Mixed Rollouts

Suppose the old version stores:

~~~json
{
  "user_id": "u-2048",
  "roles": ["buyer"],
  "expires_at": "2026-12-02T10:00:00Z"
}
~~~

The new version wants to group authentication info into an **identity** object and add a locale:

~~~json
{
  "schema_version": 2,
  "identity": {
    "user_id": "u-2048",
    "roles": ["buyer"]
  },
  "locale": "vi-VN",
  "expires_at": "2026-12-02T10:00:00Z"
}
~~~

If the new version writes the second structure while the old version is still running, old readers will fail to find **user_id** or **roles**. A transition phase can be used:

~~~json
{
  "schema_version": 2,
  "user_id": "u-2048",
  "roles": ["buyer"],
  "identity": {
    "user_id": "u-2048",
    "roles": ["buyer"]
  },
  "locale": "vi-VN",
  "expires_at": "2026-12-02T10:00:00Z"
}
~~~

During this phase:

1. New readers prefer **identity**, yet can read old sessions containing only **user_id** and **roles**.
2. New writers write both the old fields and the new fields.
3. Old readers continue reading the old fields.
4. The system measures the count of sessions still using the old format.
5. Old fields are removed only once all old readers have stopped running and old sessions have expired or been converted.

Dual-writing increases payload size and can introduce inconsistency if two copies of the same field are not updated in sync. Therefore, keep one canonical value source in code, generate both representations from the same object, and test that they always remain equivalent.

### 4.1. Expiring Sessions Change the Migration Strategy

Sessions typically have a TTL. If the maximum lifetime is 12 hours, an old record can persist after all old instances have been replaced. Simply waiting for the rollout to finish is not enough to remove old readers.

You can choose to:

- Support reading the old format until existing sessions reach TTL expiration.
- Convert sessions on read and rewrite them in the new format.
- Run a controlled migration job if the store supports safe updates.
- Revoke sessions and require users to log in again when security changes or schemas cannot remain compatible.

Do not mass-delete sessions solely to simplify a rollout if the impact on users has not been evaluated and communicated appropriately.

### 4.2. Session Version and Session Revocation

Some systems use a session version or authentication epoch to revoke all sessions after a security change. This mechanism is distinct from schema versioning:

- Schema version tells how to decode the data structure.
- Session version/revocation version tells whether the session is still acceptable from a security standpoint.

Do not use schema version as a revocation mechanism without explicit design. Likewise, do not accept a session merely because its schema decoded cleanly; verify account status, current permissions, and revocation policies as required by the system.

## 5. Shared Cache Compatibility

Shared caches are typically accessed by multiple instances or services. A cache key and value can survive across multiple deployments, so key schemas, value schemas, and invalidation rules must all be managed.

### 5.1. Cache Keys Are Part of the Contract

Example old key:

~~~text
user:2048:profile
~~~

If a new version changes the value structure or semantics of the profile while keeping the same key, new writers writing new values can cause old readers to decode incorrectly. Namespaces can be separated:

~~~text
user:2048:profile:v1
user:2048:profile:v2
~~~

Versioned keys allow two schemas to coexist without overwriting each other. However, they can also increase cache misses when the new version starts using the fresh namespace. The primary data source must have sufficient capacity to serve cache misses during the transition.

### 5.2. Value Envelopes

Cache values can store schema metadata:

~~~json
{
  "schema_version": 2,
  "generated_at": "2026-12-02T09:30:00Z",
  "data": {
    "user_id": "u-2048",
    "display_name": "Nguyen An",
    "locale": "vi-VN"
  }
}
~~~

An envelope helps readers determine the format and supports metrics broken down by schema version. Without a version on cache values, readers may have to guess from fields or data types, which easily breaks as structures evolve.

### 5.3. Cache Key Versions vs. Cache Value Versions

These two version types solve different problems:

- Key versioning isolates storage space so versions do not overwrite the same key when schemas or semantics are incompatible.
- Value schema versioning tells the reader how to decode an entry's contents.

You can use one or both. If only value serialization changes while key semantics remain intact, value versioning may suffice. If data meaning or cache entry identification changes, consider a new namespace.

### 5.4. Cache Is Not a Source of Truth

Caches can always be evicted, expire via TTL, or be lost during failover. Applications must be able to reload data from the primary source. If a cache holds unique data or unrecoverable state, revisit the storage architecture and durability instead of treating it as a normal cache.

When changing a cache namespace, estimate the cache cold-start impact:

- How many requests will miss immediately after rollout?
- Can the database or origin service handle the increased query load?
- Can the cache be warmed in batches with rate limiting?
- Can the old namespace be retained during the rollback window?
- Will cache misses trigger multiple concurrent rebuild requests?

## 6. Cache Invalidation and Stale Data

A cache entry may be schema-valid yet no longer accurate in content. Version compatibility therefore needs to address both format and freshness.

### 6.1. TTL and Invalidation

TTL limits how long an entry is retained. Active invalidation deletes or marks entries invalid when source data changes.

During deployment:

- Do not shorten TTLs or flush the entire cache without estimating load on the data source.
- Determine which version has permission to invalidate and how invalidation events are propagated.
- Verify whether both versions share the same cache namespace.
- Prevent old versions from repopulating an entry in the old schema after the new version invalidated it.
- Monitor cache hit/miss ratios and origin load during the transition.

### 6.2. Cache Stampede

A cache stampede occurs when many requests simultaneously observe an expired or deleted entry and query the data source concurrently to rebuild it. During deployment, switching namespaces or flushing caches can cause numerous entries to miss at once, creating a load spike.

Mitigations:

- Warm the cache before shifting traffic.
- Use single-flight or request coalescing to merge concurrent rebuilds for the same key.
- Use distributed locks with TTLs when appropriate.
- Apply jitter to TTLs to avoid many keys expiring simultaneously.
- Limit rebuild concurrency and throughput.
- Use stale-while-revalidate if business logic permits serving slightly stale data briefly.

Stale data is not suitable for every data category. Access permissions, balances, payment states, or security data demand stricter freshness and invalidation than infrequently changing content.

### 6.3. Cross-Namespace Invalidation

When v1 and v2 coexist, a change in the primary data source may need to invalidate both namespaces. If only **profile:v2** is deleted, the old version may keep reading stale **profile:v1** data.

Options include:

- Invalidation events containing a logical entity ID understood by all versions.
- Shared generation/version tokens so readers verify whether an entry is still valid.
- Dual invalidation during the transition period.
- Shorter TTLs during the migration phase.

Do not rely solely on key versioning to solve freshness. Key versioning solves schema coexistence; invalidation still needs to handle changing data.

## 7. Schema Transition Strategy: Expand, Migrate, Contract

A safe way to change session or cache schemas is dividing the change into phases. The goal is avoiding requiring every instance and every record to switch at the exact same moment.

### Phase 1: Expand

- Add new fields or a new schema version.
- New readers can read both old and new formats.
- Keep old fields or old namespaces so old readers continue working.
- Do not delete or alter the semantics of old data yet.
- Test old readers with data created by new writers.

### Phase 2: Migrate

- Deploy new readers first or in the defined compatibility order.
- New writers write the new representation; if needed, dual-write the old representation during transition.
- Convert old records on-read or via a batch job.
- Monitor record counts by schema version.
- Confirm no old readers or writers still depend on the format slated for removal.

### Phase 3: Contract

- Stop writing old fields or namespaces.
- Wait for appropriate TTL/session lifetimes and the rollback window.
- Verify the percentage of old records is zero or within handled bounds.
- Remove code that reads the old format.
- Delete old fields/keys or clean up legacy data according to plan.

Contract is the step that can make rollback harder. Perform it only when the old version no longer needs to read that data and a recovery or roll-forward plan is ready.

~~~mermaid
flowchart LR
    A["Old schema"] --> B["Expand: reader understands old + new"]
    B --> C["Migrate: new writer / convert records"]
    C --> D["Measure and verify old records"]
    D --> E{"Old readers or records remain?"}
    E -->|Yes| D
    E -->|No| F["Contract: remove old format"]
~~~

## 8. Dual-Read, Dual-Write, and Read-Time Conversion

### 8.1. Dual-Read

The reader attempts the new format first; if absent or unsupported yet, it reads the old format and converts it in memory.

Example logic:

~~~text
value = read(cache_key_v2)
if value is missing:
    legacy = read(cache_key_v1)
    if legacy exists:
        value = convert_v1_to_v2(legacy)
        write(cache_key_v2, value)
return value
~~~

This is pseudocode. You must handle parse errors, TTLs, race conditions, and write permissions. Do not turn every v2 read failure into a v1 fallback if doing so masks corrupted data or access errors.

### 8.2. Dual-Write

The writer writes both new and old representations during coexistence. This keeps both old and new readers functioning, yet introduces additional issues:

- Two writes may not be atomic.
- One write may succeed while the other fails.
- Retries can produce out-of-order writes.
- Cache invalidation must cover both keys.
- Payload sizes and write loads increase.

If using dual-write, specify the canonical source of truth, write ordering, how partial failures are detected, and how reconciliation works. For reconstructible caches, some write failures can be tolerated and reloaded on miss; for sessions or critical data, tighter consistency design is required.

### 8.3. Read Repair or On-Read Migration

When a new reader encounters an old record, it converts it and writes it back in the new schema. This spreads migration cost over actual traffic, though infrequently accessed records may remain in the old format for a long time.

Combine with:

- Metrics counting reads per schema version.
- TTLs or deadlines for old records.
- Batch migration for infrequently accessed data requiring conversion.
- Compare-and-set/version checks to avoid overwriting newer updates.

### 8.4. Avoid Dual-Write as the Default Solution

Dual-write can be helpful during transition, yet it should not drag on indefinitely. It increases complexity and can create two out-of-sync data sources. Define exit criteria and an owner responsible for executing the contract phase.

## 9. Compatibility on Rollback

Application rollback can restore code to an older version while sessions or caches have already been written by the new version. Thus, the rollback plan must account for data surviving a version switch.

Before rollout, answer:

- Can old readers read sessions created by new writers?
- Can old code safely ignore new fields?
- Can the old version read new cache keys/values?
- If using a new namespace, does the old version still have its own cache data to serve?
- Are cookie signing/encryption keys still trusted by the old version?
- Are TTLs of new records longer than the rollback window?
- Is roll-forward viable if the old version cannot read new data?

### 9.1. Preserving Backward Readability During the Rollback Window

A common strategy:

1. Deploy new code with readers compatible with both old and new schemas.
2. During the rollback window, writers keep old fields or write the old representation alongside the new one.
3. Contract only after the rollback window closes and all old instances have stopped.
4. If rollback is needed, revert code while data remains in a format it understands.

Do not contract the schema in the same release that changed the writer without proof that the old version no longer needs the data. If backward compatibility cannot be preserved, prepare a roll-forward or controlled session invalidation.

### 9.2. Cookie Signing/Encryption Key Rotation

If cookie-based sessions use signing or encryption, rotating keys is also a version-compatibility change. Use a key ring containing:

- One current key to sign new cookies.
- One or more previous keys strictly to verify/decrypt already-issued cookies.
- Retention duration for old keys based on cookie `max-age` and the rollback window.
- An emergency revocation procedure if a key is compromised.

Never expose private keys or secrets in unprotected logs or configs. Multi-key support must be explicitly designed within the session library; do not blindly attempt decryption with arbitrary unidentified keys.

## 10. Testing Version Compatibility

Testing only the new version reading data it wrote itself misses mixed-version failures. Test across a writer-reader matrix.

### 10.1. Minimum Matrix

| Writer | Reader | Question |
|---|---|---|
| Old | Old | Is existing behavior still correct? |
| Old | New | Can the new version read old data? |
| New | Old | Can the old version read new data during rollout/rollback? |
| New | New | Does the new schema work properly? |
| Old and New writing concurrently | Old and New reading concurrently | Are there races, overwrites, or inconsistencies? |

Not every pair needs to be supported. If a new writer cannot produce data an old reader understands, the rollout must ensure old readers are removed before new writers start writing the new format.

### 10.2. Session Tests

- Create a session with the old version, read with the new version.
- Create a session with the new version, read with the old version if rollback requires it.
- Verify session expiration and refresh.
- Verify cookies signed with both current and previous keys during rotation.
- Verify missing fields, unfamiliar fields, unfamiliar enums, and corrupted payloads.
- Verify session revocation and permission changes.
- Verify concurrent requests updating the same session.

### 10.3. Shared Cache Tests

- Old writer creates value, new reader reads.
- New writer creates value, old reader reads if coexistence is needed.
- Verify v1/v2 cache keys and cross-namespace invalidation.
- Verify TTLs, stale entries, and cache misses.
- Verify cache stampede behavior when a new namespace is cold.
- Verify partial failure in dual-write.
- Verify fallbacks when cache is unavailable or payload parsing fails.

### 10.4. Real-World Rolling and Rollback Tests

In staging, deploy in the same sequence as production:

1. Keep some old instances active.
2. Introduce a subset of new instances.
3. Generate sessions and cache entries from both versions.
4. Route requests back and forth between old and new instances.
5. Practice pausing and rolling back after new data has been written.
6. Verify sessions, caches, access permissions, and business state.
7. Only then test the contract phase.

This test uncovers issues that isolated per-version unit tests cannot simulate.

## 11. Observing Schemas and Behavior During Transition

Do not rely on rollout completion to conclude old data no longer exists. Telemetry is needed to track the transition.

Useful metrics:

- Session counts by schema version.
- Session deserialization success/failure rate.
- Fallback counts from the new schema to the old schema.
- Sessions invalidated or forced to re-authenticate.
- Cache hit/miss rate by namespace and schema version.
- Cache parse errors and unknown schema versions.
- Dual-write partial failures.
- Invalidation lag across namespaces.
- Cache rebuild rate, stampedes, and database load.
- Remaining old records by TTL or creation time.

Logs and metrics should be tagged with service version, release ID, and schema version. Never write session payloads, cookies, tokens, or personal data to logs for troubleshooting; log only minimized metadata.

### 11.1. Migration Completion Criteria

Contract criteria can be set when:

- No instances are running the old version.
- No old requests or jobs write the old schema.
- Old session/cache record counts reach zero or pass their defined TTL.
- Fallback readers are no longer invoked over a sufficiently long observation window.
- Invalidation operates cleanly for the new namespace.
- The rollback window has closed, or an approved roll-forward plan is in place.
- Dashboards and release evidence confirm the conditions above.

If old data does not expire automatically, perform controlled migration or cleanup and verify before/after counts.

## 12. Example: Changing Sessions and Caches in a Rolling Deployment

Suppose the **account-api** service changes how it stores profiles and sessions.

Version **3.4**:

- Sessions use **user_id** and **roles**.
- Profile cache uses key **profile:{user_id}**.
- Values contain **name** and **email** fields.

Version **3.5**:

- Sessions add **schema_version** and an **identity** object.
- Profile cache adds `locale`, `status`, and normalizes field names.
- Wants to use a `v2` cache namespace.

Workflow:

1. **Prep release:** add readers in version 3.5 capable of reading old sessions and v1 cache.
2. **Expand:** deploy new readers while keeping compatible writers; old instances keep running.
3. **Mixed rollout:** new writers write sessions with both old fields and the new `identity` object. Cache v2 is populated in parallel; cache v1 is kept for old readers.
4. **Migrate:** requests read cache v2 first; on miss, read v1, convert, and write v2. Monitor fallback counts.
5. **Verify:** verify sessions are readable across both old and new instances, permissions remain unchanged, and cache invalidation updates both namespaces.
6. **Close rollback window:** once all old instances stop and old data expires past TTL, stop dual-writing.
7. **Contract:** remove v1 readers and clean up the old namespace per retention policy.

If an error occurs during mixed rollout, version 3.4 can still read the old session fields and v1 cache. The team can roll back code within the defined window without needing immediate reverse data conversion.

## 13. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Renaming session fields in a single release | Old instances cannot read new sessions | Expand, retain old fields, and contract later |
| Testing only new reader with new writer | Misses mixed-version failures | Test the old/new writer-reader matrix |
| Sharing cache keys for incompatible values | Old readers misparse or return wrong data | Versioned keys or value envelopes |
| Flushing the entire cache on deploy | Cache misses and database load spike | Warm-up, sampling, and controlled invalidation |
| Waiting only for rollout end to drop old schema | Old sessions outlive rollout | Factor in TTL/session lifetime and monitor schema distribution |
| Dual-writing without partial-failure handling | Two representations diverge | Single canonical value source, metrics, and reconciliation |
| Using sticky sessions instead of schema compatibility | Requests fail when instances rotate or sessions shift nodes | Use shared stores and compatible readers |
| Using schema version to bypass data validation | Invalid sessions may be accepted | Validate schemas and handle errors per security policy |
| Rotating signing keys without keeping old verification keys | Existing cookies are rejected en masse | Key rings and overlap matching `max-age` |
| Failing to invalidate across namespaces | Old versions keep reading stale cache | Shared invalidation events or generation tokens |
| Deleting old caches before rollback window ends | Rollback causes cold caches or read failures | Retain old namespaces per retention plan |

## 14. Session and Shared Cache Compatibility Checklist

### Schemas and Readers/Writers

- [ ] Documented current and target schemas.
- [ ] Identified versions that can coexist during rollout.
- [ ] New readers can read old data.
- [ ] Old readers handle new data if rollback/coexistence requires it.
- [ ] Fields, enums, and semantics have safe defaults.
- [ ] Unknown schema versions are handled intentionally.

### Sessions

- [ ] Determined server-side vs. cookie-based sessions.
- [ ] Factored session TTL and `max-age` into the migration window.
- [ ] Planned overlap/rotation for cookie signing/encryption keys.
- [ ] Separated session revocation from schema versioning.
- [ ] No credentials or session payloads written to logs.
- [ ] Controlled session conversion or revocation plan in place.

### Shared Caches

- [ ] Cache keys and value schemas are versioned where needed.
- [ ] Old namespaces retained long enough for old readers and rollback.
- [ ] Invalidation covers all active namespaces.
- [ ] Warm-up and cache stampede limits planned.
- [ ] Primary data source can absorb increased cache misses.
- [ ] Dual-write/read-repair includes error handling and exit criteria.

### Rollout and Recovery

- [ ] Tested old writer/new reader and new writer/old reader.
- [ ] Tested requests bouncing between old and new instances.
- [ ] Tested rollback after new data was written.
- [ ] Schema not contracted during the rollback window.
- [ ] Metrics track schema versions, fallbacks, parse errors, and cache misses.
- [ ] Clear criteria established to finish migration and clean up old formats.

## 15. Conclusion

Sessions and shared caches are data contracts between instances and must be managed as part of the compatibility plan. In a mixed rollout, old versions can read data written by new versions; sessions can outlive stopped old code; caches can hold stale entries or suffer cold starts when changing namespaces.

Designing versioned schemas, maintaining compatible readers, applying expand–migrate–contract, and testing writer-reader matrices allow multiple versions to operate safely together. For sessions, account for TTLs, revocation, and key rotation; for caches, manage key/value versioning, invalidation, warm-ups, and stampedes. Only remove old formats after verifying no readers or writers depend on them and the rollback window has been handled. That way, deployment and recovery proceed without disrupting user sessions or corrupting shared data.
