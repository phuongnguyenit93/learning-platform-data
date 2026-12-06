# Isolating Data by Organization in Keys, Queries, and Returned Results

A learning platform serves multiple organizations: **org-A** and **org-B** both store a course with code **course-100**. A user belonging to org-A sends a request to look up the course; the application reads MongoDB, fetches pricing from Redis, queries relationships in Neo4j, and searches content in Elasticsearch/OpenSearch. If any step uses only **courseId** and omits the **authorized tenantId**, the result may return org-B's data even though the endpoint is protected by login.

This is the **tenant isolation** problem, not merely adding a prefix to a Redis key. A secure design must protect across three boundaries:

1. **Keys and identities (key/identity boundary):** storage keys, cache keys, document IDs, partition keys, and graph identities must not collide across organizations; meanwhile, users must not be able to forge tenant scope.
2. **Queries and operations (query/write boundary):** every lookup, search, count, aggregate, join, graph traversal, update, delete, batch, cursor, and stream must be constrained by the **authenticated and authorized tenant**, not merely filtered after reading.
3. **Returned results (response boundary):** never return raw documents containing internal information; verify ownership/scope before mapping into DTOs, avoiding leaks of other tenants through data, counts, error messages, caches, or auxiliary APIs.

This lesson belongs to the **Access Security** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module. The module examines how Java applications access NoSQL document, key-value, wide-column, and graph models via MongoDB, Redis, Cassandra, and Neo4j, while addressing indexing, consistency, transactions, scaling, and error handling. This lesson applies a unified tenant-isolation model across those databases, while also covering search projections and synchronization flows when they affect access rights.

After this lesson, you will be able to:

- Distinguish **authentication**, **tenant authorization**, **object-level authorization**, and **data filtering**.
- Construct a **trusted tenant scope** from the authenticated principal without treating `tenantId` in the request as proof of permission.
- Choose among **shared collection/table**, **schema/database per tenant**, and **deployment per tenant** based on risk, cost, and operations.
- Design **MongoDB compound keys/indexes**, **Redis namespaced keys**, **Cassandra partition keys**, and **Neo4j relationship/path constraints**.
- Protect **reads/writes/updates/deletes/upserts/bulk/aggregations/pagination**, not just a single `findById` method.
- Protect search, cache, streams/CDC, and response DTOs against cross-tenant data leakage.
- Write Java patterns for authorizers, repositories, and response mappers; test IDOR/BOLA, tenant switching, stale caches, and race conditions.

## 1. Cross-Tenant Scenarios Despite Authentication

Suppose MongoDB holds two documents:

~~~json
[
  {
    "tenantId": "org-A",
    "courseId": "course-100",
    "title": "Java Fundamentals",
    "status": "PUBLISHED"
  },
  {
    "tenantId": "org-B",
    "courseId": "course-100",
    "title": "Internal Enterprise Java",
    "status": "PRIVATE"
  }
]
~~~

An endpoint:

~~~text
GET /tenants/org-A/courses/course-100
Authorization: Bearer <access token>
~~~

Faulty query:

~~~javascript
db.courses.findOne({ courseId: "course-100" })
~~~

Because **courseId** is unique only within **one** tenant, querying without `tenantId` can return org-B's document or yield unpredictable results. Even if `courseId` is a random UUID, if the API lets a user supply an object ID belonging to another organization, **object-level authorization** remains mandatory; hard-to-guess IDs are not an authorization mechanism.

Query with tenant scope:

~~~javascript
db.courses.findOne({
  tenantId: "org-A",
  courseId: "course-100"
})
~~~

Yet a question **precedes the query**: is the caller actually allowed to view org-A's data? If the app takes `tenantId` directly from the URL and passes it into the query, an attacker can change the path to **/tenants/org-B/**. Therefore, adding `tenantId` to the filter without checking permissions is still a vulnerability.

### 1.1. Proper Protection Flow

~~~mermaid
flowchart TD
    A["HTTP request + access token"] --> B["Authentication: verify signature, issuer, audience, expiry"]
    B --> C["Authorization: which tenants and permissions does the user/service have?"]
    C --> D["Trusted TenantScope"]
    D --> E["Tenant-scoped key / query / write"]
    E --> F["DB/cache/search results"]
    F --> G["Ownership + visibility check"]
    G --> H["Allowlisted response DTO"]
    H --> I["HTTP response"]
    C -- "Unauthorized" --> X["Fail closed: 403/404 per policy"]
    G -- "Wrong scope" --> Y["Return no data, alert incident"]
~~~

**Tenant isolation is not a single WHERE predicate**, but an **invariant spanning request → storage → response**.

### 1.2. Four Distinct Identifier Types

| Identifier | Example | Controlled By | Role |
| --- | --- | --- | --- |
| **Principal/user ID** | user-7 | Authenticated identity system | Who is calling |
| **Tenant ID** | org-A | Organization/membership system | Data scope |
| **Resource ID** | course-100 | Domain service | Object within tenant |
| **Operation/trace ID** | req-901 | Gateway/service | Request tracing, idempotency |

Never use **traceId** to determine the tenant; never treat **request tenantId** as user identity; never let **resourceId** imply permission merely by validating UUID format.

## 2. Three Architectural Options for Tenant Isolation

| Model | Example | Advantages | Risks/Costs |
| --- | --- | --- | --- |
| **Shared collection/table/index** | One MongoDB collection with `tenantId`; one shared Redis database | Economical operations and infrastructure, scales easily across many tenants | Missing filter/key scope causes cross-reads; noisy neighbor |
| **Database/schema/keyspace/index per tenant** | Separate database, keyspace, or index | Cleaner data/quota/backup boundaries | Many objects, migrations, connections, complex catalog management |
| **Cluster/deployment per tenant** | Dedicated MongoDB/Redis/Cassandra/Neo4j per organization | Limits blast radius, suits strict isolation requirements | High infrastructure, provisioning, monitoring, and operational cost |

**None of these models replaces authorization automatically.** If the application picks the wrong cluster/tenant database from unvalidated input, wrongful access still occurs. Shared storage requires application enforcement plus supporting database controls; dedicated storage shrinks blast radius but does not guarantee every access path is right.

### 2.1. Choosing a Model by Risk

Ask:

- Does the data contain PII, confidential documents, sensitive records, or specific regulatory mandates?
- How many tenants exist, and how many records/how much traffic does each generate?
- Do you need per-tenant backup/restore or full data deletion?
- Do you need tenant-specific encryption keys, key rotation, or data residency?
- Can you operationally manage separate databases/keyspaces/indexes for thousands of tenants?
- Can **noisy neighbors** be bounded using quotas and partitioning?
- Do you need independent auditing and separated service credentials?

For a learning platform with thousands of small organizations, **shared tables with `tenantId`** may make sense, provided testing and authorization span the entire API. For organizations demanding strong isolation, **dedicated deployments** may fit better. This is a risk-based architectural decision, not a question of "which NoSQL engine is more secure."

### 2.2. Shared Storage Requires Unified Business Keys

A pragmatic rule:

~~~text
Business identity of Course = (tenantId, courseId)

MongoDB document key: (tenantId, courseId) or deterministic _id from key pair
Redis cache key:      app:env:service:v1:t:<tenant>:course:<course>
Cassandra primary key: partition includes tenant and domain lookup key
Neo4j node ownership: Tenant -> OWNS -> Course
Search document ID:  deterministic tenant+course key
~~~

**Composite business keys do not replace permission checks.** They prevent data collisions and clarify query scope; who is allowed to use that key pair is still decided by the authorization layer.

## 3. TenantScope Must Be Constructed from Trusted Sources

### 3.1. Where `tenantId` Must Never Be Implicitly Trusted

These inputs **do not prove access rights on their own**:

- **Path variable:** `/tenants/org-B/courses`.
- **Query parameter:** `?tenantId=org-B`.
- **HTTP header:** `X-Tenant-ID: org-B`.
- **JSON body:** `{"tenantId":"org-B"}`.
- **Decoded-only JWT payload**, before verifying signature/issuer/audience/expiration.
- **Redis cache value**, NoSQL document, or event from an unverified source.
- **ThreadLocal/Reactor Context** populated from request inputs bypassing security checks.

A validly verified JWT proves issuer-asserted identity/claims, **yet authorization still requires checking current membership/role/entitlements** per system policy. Permission for org-A does not grant permission for org-B.

### 3.2. API Contract: Tenants May Be Requested, but Must Be Authorized

A user may belong to multiple organizations and deliberately switch to org-B. This is valid if:

1. The token/session is authenticated by a trusted provider.
2. The system resolves the list of tenants the user is permitted to access (or queries the authorization service directly).
3. The user's requested tenant via path/header is **checked against** membership.
4. Roles and resource policies for the action (read, edit, delete, export...) are verified.
5. Only after passing is a **trusted tenant scope** passed down to storage adapters.

Never silently **fall back to a default tenant** when a header is missing or membership lookup fails. Fail closed per policy, especially on multi-tenant admin/export APIs.

### 3.3. Java: Checking Membership Before Building Scope

~~~java
import java.util.Set;
import org.springframework.security.access.AccessDeniedException;

// This principal is constructed solely by security authentication infrastructure.
record TenantPrincipal(
    String userId,
    Set<String> readableTenantIds,
    Set<String> writableTenantIds
) {}

// Domain value. Instantiating the object does not perform authorization itself.
record TenantScope(String tenantId) {
    TenantScope {
        if (tenantId == null
                || !tenantId.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Invalid tenant ID");
        }
    }
}

final class TenantAccessGuard {
    TenantScope requireRead(
            TenantPrincipal principal, String requestedTenant) {
        if (principal == null
                || requestedTenant == null
                || requestedTenant.isBlank()
                || principal.readableTenantIds() == null
                || !principal.readableTenantIds()
                    .contains(requestedTenant)) {
            throw new AccessDeniedException("Tenant access denied");
        }
        return new TenantScope(requestedTenant);
    }

    TenantScope requireWrite(
            TenantPrincipal principal, String requestedTenant) {
        if (principal == null
                || requestedTenant == null
                || requestedTenant.isBlank()
                || principal.writableTenantIds() == null
                || !principal.writableTenantIds()
                    .contains(requestedTenant)) {
            throw new AccessDeniedException("Tenant write denied");
        }
        return new TenantScope(requestedTenant);
    }
}
~~~

**This code illustrates an authorization boundary**: `TenantPrincipal` **must originate from Spring Security or a verified identity provider**, never deserialized from an HTTP body. Membership lists must be retrieved/checked with appropriate freshness; if permissions can be revoked immediately, relying solely on long-lived cached claims is insufficient.

In production, restrict `TenantScope` instantiation to a controlled security module and consider naming it `AuthorizedTenantContext` to clarify intent. The fact that someone could invoke `new TenantScope("org-B")` proves a value object **is not enough to create security**; storage entrypoints must only receive scopes from authorized flows and test the invariant.

### 3.4. Object-Level Permissions Are Separate from Tenant Permissions

Permission to view a tenant does not imply permission to view **every** document inside that tenant. For example:

~~~text
Tenant org-A
  course-100: PUBLIC to members
  course-200: PRIVATE to instructors
  course-300: DRAFT only for owner and reviewer
~~~

A course query targeting the right tenant yet lacking **visibility/role/owner predicates** can still expose course-200 to a basic member. Define clear policies, push them into queries where possible, and re-verify before responding. For sensitive actions, re-check current state/permissions at the authoritative source.

## 4. Three Defense Rings: Pre-Query, In-Query, and Post-Query

| Ring | Goal | Example |
| --- | --- | --- |
| **Pre-query authorization** | Block unauthorized tenant/resource selection | `TenantAccessGuard.requireRead` |
| **Tenant-scoped query/key** | Never query another organization's data by mistake | Mongo `tenantId` filter, Redis namespace, Cassandra partition key |
| **Result validation + DTO** | Never return out-of-scope data or sensitive fields | Check `tenantId`, visibility, allowlist mapping |

**Never use post-filtering at ring 3 to replace ring 2.** If a query already read org-B's data and Java filtered it afterward, it may have already:

- Read/decrypted unauthorized sensitive data.
- Leaked information via **counts, aggregations, timing, caches, logs, or metrics**.
- Created hot keys, large scans, or consumed another tenant's quota.
- Forwarded data to downstream services before filtering.

Ring 3 is **defense in depth** to catch bugs or drift; rings 1 and 2 remain mandatory.

## 5. MongoDB: Tenant Must Appear in Filters, Indexes, and Writes

MongoDB stores flexible documents well suited for Course aggregates. In the **shared collection** model, `tenantId` is part of identity and every read/write operation must include the tenant condition.

### 5.1. Creating Compound Unique Indexes

~~~javascript
db.courses.createIndex(
  { tenantId: 1, courseId: 1 },
  { unique: true, name: "uq_tenant_course" }
);

db.courses.createIndex(
  { tenantId: 1, status: 1, publishedAt: -1, courseId: 1 },
  { name: "ix_tenant_status_published" }
);
~~~

The first index lets **org-A/course-100** and **org-B/course-100** coexist while preventing duplicate `courseId` values **within a single tenant**. The second fits listing published courses by tenant and date. Final index selection must consider workload/query plans and sharding topology; rules for **unique indexes on sharded collections** depend on the shard key and MongoDB version—never assume any compound unique index is valid automatically.

**Never create a unique index on `courseId` alone** if `courseId` is defined as unique per tenant. Nor should a unique index be treated as authorization: it only enforces uniqueness.

### 5.2. Synchronous Java Repository: Filter on the Server Before Returning Results

~~~java
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import org.bson.conversions.Bson;
import static com.mongodb.client.model.Filters.*;

final class MongoCourseReader {
    private final MongoCollection<Document> courses;

    MongoCourseReader(MongoCollection<Document> courses) {
        this.courses = courses;
    }

    Document findPublic(
            TenantScope scope, String courseId) {
        Bson query = and(
            eq("tenantId", scope.tenantId()),
            eq("courseId", courseId),
            eq("status", "PUBLISHED")
        );
        return courses.find(query).first();
    }
}
~~~

This uses the synchronous driver; in Spring WebFlux, never call it directly on the Netty event loop. Use the reactive MongoDB driver or offload blocking calls onto an appropriate scheduler. **Thread scheduling is distinct from data permissions**: even in reactive/async code, tenant and status predicates are required.

**A common bug:**

~~~java
// WRONG: the query already read out-of-scope data before post-filtering.
Document found = courses.find(
    eq("courseId", courseId)).first();
if (found != null
        && !scope.tenantId().equals(
            found.getString("tenantId"))) {
    return null;
}
~~~

This can return wrong results or mask bugs only after reading; performance and side channels also become hard to control. Queries must bind the tenant **up front**.

### 5.3. List Queries Must Also Include Tenant

~~~javascript
db.courses.find(
  {
    tenantId: "org-A",
    status: "PUBLISHED",
    level: "INTERMEDIATE"
  },
  {
    _id: 0,
    tenantId: 1,
    courseId: 1,
    title: 1,
    publishedAt: 1
  }
).sort({ publishedAt: -1, courseId: 1 }).limit(20);
~~~

**MongoDB projection** retrieves only the fields needed by the application layer (including `tenantId` for internal checks). Omitting a field from projection **does not create a security policy** against a credential permitted to read the collection; true authorization must still be enforced at security/database layers.

### 5.4. Updates and Deletes Must Be Scoped, Not Just GETs

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import com.mongodb.client.result.DeleteResult;
import org.bson.Document;
import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Updates.*;

final class MongoCourseWriter {
    private final MongoCollection<Document> courses;

    MongoCourseWriter(MongoCollection<Document> courses) {
        this.courses = courses;
    }

    boolean rename(
            TenantScope scope,
            String courseId,
            long expectedRevision,
            String newTitle) {
        UpdateResult r = courses.updateOne(
            and(
                eq("tenantId", scope.tenantId()),
                eq("courseId", courseId),
                eq("revision", expectedRevision)),
            combine(
                set("title", newTitle),
                inc("revision", 1)));
        return r.getMatchedCount() == 1;
    }

    boolean deleteDraft(
            TenantScope scope, String courseId) {
        DeleteResult r = courses.deleteOne(
            and(
                eq("tenantId", scope.tenantId()),
                eq("courseId", courseId),
                eq("status", "DRAFT")));
        return r.getDeletedCount() == 1;
    }
}
~~~

This illustrates **tenant-scoped mutations**; callers must still hold EDIT/DELETE permissions, and workflow-state checks must follow domain policy. `expectedRevision` provides optimistic concurrency: an update with a stale revision will not overwrite newer edits. Never allow HTTP clients to supply arbitrary field names to overwrite `tenantId`, owner rights, or visibility.

**Critical bug:**

~~~javascript
// WRONG: deletes every document with courseId across all tenants.
db.courses.deleteMany({ courseId: "course-100" });

// WRONG: updateMany without tenant constraint.
db.courses.updateMany(
  { status: "DRAFT" },
  { $set: { status: "ARCHIVED" } }
);
~~~

**updateMany/deleteMany/bulkWrite** operations carry a huge blast radius if missing tenant scope. Cross-organization admin tasks require **separate permissions, explicit scopes, dry-runs, expected counts, auditing, and batch limits**; never reuse normal user endpoints with a bypass flag.

### 5.5. Upserts Easily Create Objects in the Wrong Tenant

With upserts, if an application takes filter criteria from a request **without adding `tenantId`**, it can insert a tenantless record or cause key collisions. When using upserts:

- The filter must contain the authorized `tenantId` and full identity.
- Inserted documents must carry an immutable `tenantId` **that the HTTP body cannot override**.
- For update operators, allowlist fields and prevent input from setting `tenantId`/owner.
- Back with a compound unique index to guard against races between two upserts with the same key.
- Inspect `matchedCount/upsertedId` and conflict semantics so users cannot create resources in unauthorized tenants.

~~~javascript
// Proper pattern for business key and insert-only tenant.
db.courses.updateOne(
  { tenantId: "org-A", courseId: "course-100" },
  {
    $set: { title: "Java Basics" },
    $setOnInsert: { status: "DRAFT" }
  },
  { upsert: true }
);
~~~

This illustrates the intent—**never let clients supply raw JSON updates or raw queries directly**. In MongoDB modifier upserts, inserted documents inherit equality predicates from the filter before applying update operators per engine semantics; verify exact driver/server version behavior and avoid update operators mutating identity fields. For tenant identities, separate create/insert paths plus tightly filtered updates are often easier to review than generic upserts.

### 5.6. Dynamic Filters Must Never Override the Tenant Predicate

A dangerous anti-pattern:

~~~java
// WRONG: final merged query map depends on duplicate keys.
var query = new java.util.HashMap<String, Object>();
query.put("tenantId", scope.tenantId());
query.putAll(userSuppliedFilters);
~~~

A client can pass `tenantId=org-B` to overwrite the entry. With raw NoSQL query expressions (containing `$or`, `$where`, operator objects), impact is even wider. Instead:

1. Parse requests into a **DTO with approved fields** such as `level`, `status`, `priceRange`.
2. Validate enums/ranges/cardinality.
3. Build `Filters.and(tenantPredicate, allowlistedPredicates...)` using typed APIs, never merging raw documents.
4. Reject requests passing `tenantId` as a generic filter when the tenant is already in the path; path tenants are authorized upfront.
5. Test payloads containing duplicate keys, `$or`, nested queries, and forged BSON documents.

### 5.7. Aggregations and `$lookup` Must Also Preserve Tenant Scope

A MongoDB aggregation with `$match` on tenant in the main pipeline can still read data from another collection via `$lookup` if the lookup pipeline omits tenant checks on the join target. Example:

~~~javascript
db.courses.aggregate([
  {
    $match: {
      tenantId: "org-A",
      status: "PUBLISHED"
    }
  },
  {
    $lookup: {
      from: "courseReviews",
      let: {
        wantedTenant: "$tenantId",
        wantedCourse: "$courseId"
      },
      pipeline: [
        {
          $match: {
            $expr: {
              $and: [
                { $eq: ["$tenantId", "$$wantedTenant"] },
                { $eq: ["$courseId", "$$wantedCourse"] }
              ]
            }
          }
        }
      ],
      as: "reviews"
    }
  },
  {
    $project: {
      _id: 0,
      tenantId: 1,
      courseId: 1,
      title: 1,
      reviewCount: { $size: "$reviews" }
    }
  }
]);
~~~

**Both sides of the join bind tenant.** Joining solely on `courseId` mixes org-B/course-100 reviews into org-A's count. Note that the pipeline above may load large review arrays; in production, prefer an aggregated count inside `$lookup` or a precomputed read model, while preserving the tenant predicate and separate review-visibility policies.

**Other operations requiring review:** `distinct`, `countDocuments`, `mapReduce`/aggregation, `$facet`, `$unionWith`, `$graphLookup`, search index aggregations, full-text queries, exports, and background backfills. Any unscoped read path is a leak candidate.

## 6. Redis: Tenant-Scoped Key Names, Yet Prefixes Are Not Authorization

Redis is commonly used for caching, sessions, rate limits, idempotency, or locks. In Redis key-value stores, keys usually carry **the entire scope**: identical `courseId`s across two organizations must map to distinct keys.

### 6.1. Key Naming Convention

~~~text
lp:prod:courses:v2:t:<tenant-key>:course:<course-key>
  |   |      |    | |           |      |
  app env   owner  v tenant     type   resource

Logical example:
  org-A + course-100 -> ...:t:b3JnLUE:course:Y291cnNlLTEwMA
  org-B + course-100 -> ...:t:b3JnLUI:course:Y291cnNlLTEwMA
~~~

In this example, dynamic segments are encoded with **unpadded URL-safe Base64** to avoid delimiters, wildcards, spaces, pattern-breaking characters, and inconsistent string parsing. Base64 **is not secret encryption** and does not hide tenant IDs from anyone viewing logs/keyspaces; if keys contain sensitive identifiers, consider hashing/HMAC or appropriate data policies.

Never use:

~~~text
course:course-100
~~~

in a Redis cache shared by multiple tenants. An org-A user could cache `course-100`, and org-B would fetch the exact same key and receive org-A's data. **Cache-key collision** leaks data even when MongoDB queries are spotless.

### 6.2. Java: Centralized KeyFactory

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Base64;

final class TenantRedisKeys {
    private static final String PREFIX = "lp:prod:courses:v2";

    private static String encode(String raw) {
        if (raw == null || raw.isBlank()
                || raw.length() > 128) {
            throw new IllegalArgumentException(
                "Invalid key component");
        }
        return Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(
                raw.getBytes(StandardCharsets.UTF_8));
    }

    static String course(TenantScope scope, String courseId) {
        return PREFIX
            + ":t:" + encode(scope.tenantId())
            + ":course:" + encode(courseId);
    }

    static String idempotency(
            TenantScope scope, String operationId) {
        return PREFIX
            + ":t:" + encode(scope.tenantId())
            + ":idempotency:" + encode(operationId);
    }
}
~~~

**A single KeyFactory** reduces mistakes when services share Redis. Keys are namespaced by app, environment, service, schema version, tenant, resource type, and ID. Never let HTTP clients pass raw Redis keys; the backend builds keys only after authorizing `TenantScope`.

**Note:** Base64 encoding dynamic parts prevents delimiter ambiguities in key conventions, yet **does not stop users from accessing another tenant** if they can freely choose the scope. The `KeyFactory` also needs domain canonical-ID rules (Unicode normalization, casing, stable IDs) so the same logical object does not produce multiple keys.

### 6.3. Cache Values Must Also Carry Tenant Identity

A cache entry:

~~~json
{
  "tenantId": "org-A",
  "courseId": "course-100",
  "title": "Java Fundamentals",
  "visibility": "PUBLIC",
  "revision": 14
}
~~~

When reading Redis, the adapter should verify that `value.tenantId` and `value.courseId` match the requested scope/key; otherwise raise a contract error or quarantine the cache entry. This provides defense in depth to detect key-generation bugs, deserialization faults, or miswritten stale entries.

**Never send raw cached values straight to clients** if they contain fields like `internalNotes`, `ownerEmail`, or `enrollmentSecrets`; map to allowlisted DTOs. Cached visibility can go stale; endpoints serving sensitive content must still verify current permissions.

### 6.4. Spring Reactive Redis: Catching Tenant Mismatch in Values

~~~java
import org.springframework.data.redis.core.ReactiveStringRedisTemplate;
import reactor.core.publisher.Mono;

record CachedCourse(
    String tenantId,
    String courseId,
    String title,
    long revision
) {}

interface CourseCacheDecoder {
    CachedCourse decode(String json);
}

final class TenantCourseCache {
    private final ReactiveStringRedisTemplate redis;
    private final CourseCacheDecoder decoder;

    TenantCourseCache(
            ReactiveStringRedisTemplate redis,
            CourseCacheDecoder decoder) {
        this.redis = redis;
        this.decoder = decoder;
    }

    Mono<CachedCourse> find(
            TenantScope scope, String courseId) {
        String key = TenantRedisKeys.course(scope, courseId);
        return redis.opsForValue().get(key)
            .map(decoder::decode)
            .flatMap(value -> {
                if (!scope.tenantId()
                        .equals(value.tenantId())
                    || !courseId.equals(value.courseId())) {
                    return Mono.error(
                        new IllegalStateException(
                            "Tenant cache scope mismatch"));
                }
                return Mono.just(value);
            });
    }
}
~~~

**This code is an integrable skeleton**; the decoder implementation must validate schemas, payload sizes, and parse errors. Returning `Mono.empty()` on a cache miss is valid; never use `onErrorResume(e -> Mono.empty())` across network failures, auth errors, or scope mismatches, as doing so hides incidents. Caches require TTLs/invalidation and stale-data policies.

**Spring Reactive Redis** in WebFlux differs from synchronous `StringRedisTemplate`; wrapping blocking calls in `Mono.just` still blocks the caller. Never fix tenant isolation by introducing event-loop blocking bugs.

### 6.5. Redis ACLs, Prefixes, and Clusters

**Redis key prefixes are not a security boundary.** If a Redis credential is permitted to run `GET` on all keys, buggy code can still read org-B's keys regardless of clean naming. **Redis ACL key patterns** and separated credentials/namespaces can shrink blast radius where applicable, yet a single application credential shared across all tenants cannot know which HTTP user is acting to block wrong-tenant keys sent by the app.

With **Redis Cluster**, `{...}` hash tags affect slot placement. Avoid putting an entire large tenant ID in one hash tag, as all keys for that tenant collapse onto a single hash slot, creating a hot slot. When Lua/multi-key commands need co-located slots, scope hash tags to small bounded aggregates and never derive slot structures from uncontrolled raw user input.

### 6.6. SCAN, Cache Deletion, and TTLs

Never run:

~~~text
FLUSHDB
KEYS *course*
DEL course:course-100
~~~

to "clear cache for one tenant" in a shared Redis database. `FLUSHDB` wipes the entire database; `KEYS` on large keyspaces hurts latency and provides no authorization; unscoped keys risk deleting another organization's entry.

Better approaches:

- Delete the **exact tenant-scoped key** when `courseId` is known.
- Use **TTLs** and cache versions/namespaces to bound staleness.
- If per-tenant clearing is needed, maintain proper **per-tenant index keys** or run bounded prefix `SCAN` with reconciliation; `SCAN` is not a consistent snapshot and requires cluster topology awareness.
- Never let a cache-eviction job holding "all-key" permissions act as a bypass around HTTP tenant authorization.
- Emit metrics for namespace errors, key collisions, and cache-value scope mismatches.

### 6.7. Idempotency, Rate-Limit, and Lock Keys Also Need Tenants

Not just course caches. If the same client-supplied `operationId` across two organizations shares a key:

~~~text
idempotency:purchase-100
~~~

org-B may receive org-A's cached response or cause a valid request to fail as duplicate. Use:

~~~text
...:t:<tenant>:idempotency:<operation>
...:t:<tenant>:rate-limit:<user>
...:t:<tenant>:lock:<aggregate>
~~~

For rate limits, you may need **per-user**, **per-tenant**, and **global** limits—three separate policies rather than one key. Give lock keys proper scope and TTL/ownership tokens; tenant-scoped keys alone do not protect distributed locks from races or mistaken unlocks.

## 7. Cassandra: Tenant Belongs in Partition Keys and Query Paths

Cassandra is modeled around **access patterns**. If the application identifies courses by `(tenantId, courseId)`, the ID lookup table can place both in the partition key:

~~~sql
CREATE TABLE courses_by_id (
    tenant_id text,
    course_id text,
    title text,
    status text,
    revision bigint,
    PRIMARY KEY ((tenant_id, course_id))
);
~~~

Proper lookup:

~~~sql
SELECT tenant_id, course_id, title, status, revision
FROM courses_by_id
WHERE tenant_id = ? AND course_id = ?;
~~~

**Both values must be bound after authorization.** With composite partition keys, omitting `tenant_id` is usually not even a valid partition lookup; never work around it with `ALLOW FILTERING` or cluster-wide scans to locate `courseId`.

### 7.1. Java Prepared Statements for Tenant-Scoped Lookups

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import reactor.core.publisher.Mono;

final class CassandraCourseReader {
    private final CqlSession session;
    private final PreparedStatement findById;

    CassandraCourseReader(CqlSession session) {
        this.session = session;
        this.findById = session.prepare(
            "SELECT tenant_id, course_id, title, status " +
            "FROM courses_by_id " +
            "WHERE tenant_id = ? AND course_id = ?");
    }

    Mono<Row> find(
            TenantScope scope, String courseId) {
        var bound = findById.bind(
            scope.tenantId(), courseId);

        return Mono.defer(() ->
            Mono.fromCompletionStage(
                session.executeAsync(bound)))
            .flatMap(result ->
                Mono.justOrEmpty(result.one()))
            .doOnNext(row -> {
                if (!scope.tenantId()
                        .equals(row.getString("tenant_id"))) {
                    throw new IllegalStateException(
                        "Cassandra tenant mismatch");
                }
            });
    }
}
~~~

`CqlSession.prepare` in the constructor is initialization work that can perform I/O or wait; never create readers or prepare statements per request on the WebFlux event loop. Once initialized, `executeAsync` returns a `CompletionStage` per the driver API. This pattern reads a single row/partition; multi-page reads require `AsyncResultSet` paging and resource budgets.

**Prepared statements** prevent concatenating `tenantId`/`courseId` into CQL syntax, yet **do not replace permission checks**. If a caller constructs an invalid `TenantScope` for org-B, bound CQL still reads org-B.

### 7.2. Listing Tables Require Bounded Partitions

A tenant may own millions of courses; avoid defaulting to `PRIMARY KEY ((tenant_id), ...)` for every item, because large tenants create **wide/hot partitions**. Design listings with buckets:

~~~sql
CREATE TABLE courses_by_tenant_month (
    tenant_id text,
    month_bucket text,
    published_at timestamp,
    course_id text,
    title text,
    PRIMARY KEY (
        (tenant_id, month_bucket),
        published_at,
        course_id
    )
) WITH CLUSTERING ORDER BY (
    published_at DESC,
    course_id ASC
);
~~~

Example query:

~~~sql
SELECT course_id, title, published_at
FROM courses_by_tenant_month
WHERE tenant_id = ?
  AND month_bucket = ?
LIMIT 20;
~~~

`month_bucket` is a controlled bucket (e.g. `"2026-11"`) computed per domain policy with bounded bucket reads. A tenant with high monthly volume can still create hot partitions; add further sharding/bucketing matching the workload. Listing across multiple months requires explicit fan-out/cursor algorithms and limits—never assume CQL joins/sorts across partitions like relational SQL.

### 7.3. Cassandra Writes, Batches, and LWTs Must Also Be Scoped

~~~sql
UPDATE courses_by_id
SET title = ?, revision = ?
WHERE tenant_id = ?
  AND course_id = ?
IF revision = ?;
~~~

This is a **conceptual conditional-update pattern**; before deploying, verify table structure, syntax, features, and consistency semantics on your exact Cassandra version/driver. The application must compute `nextRevision` monotonically, bind both new and expected revisions, and handle compare-and-set/unknown outcomes properly—never update `title` while forgetting to increment `revision`.

Notes:

- Scope batches by tenant/partition and limit size; **logged batches do not turn multi-partition writes into general ACID transactions**.
- CQL `DELETE` must include full tenant+course identity; never query/delete by `courseId` alone unless modeled safely.
- Denormalized tables like `courses_by_id` and `courses_by_tenant_month` must stay synchronized and recover from failures cleanly, preventing leaked courses switched to `PRIVATE`.
- Cassandra authorization/RBAC operates at keyspace/table/role levels and does not natively provide **row-level tenant policies** for shared tables. Apps must enforce tenant isolation, or evaluate separate keyspaces when high security is required.
- Tenant IDs should use **stable internal identifiers**, never mutable display organization names as partition keys.

## 8. Neo4j: Graph Paths Must Preserve Organizational Boundaries

Neo4j models nodes and relationships. A common vulnerability is filtering the tenant only at the **starting node**, then traversing into another organization's nodes via shared relationships or mislinked data.

Suppose the model is:

~~~text
(:Tenant {tenantId:"org-A"})-[:OWNS]->(:Course {tenantId:"org-A"})
                                      |
                                      +--[:HAS_REVIEW]--> (:Review)

(:Tenant {tenantId:"org-B"})-[:OWNS]->(:Course {tenantId:"org-B"})
~~~

If `Course`/`Review` IDs are unique only per tenant, matching by `courseId`/`reviewId` **without verifying tenant/ownership** can match the wrong node or traverse across tenants.

### 8.1. Querying Courses via Ownership Relationships

~~~cypher
MATCH (t:Tenant {tenantId: $tenantId})-[:OWNS]->
      (c:Course {courseId: $courseId})
WHERE c.tenantId = $tenantId
  AND c.status = "PUBLISHED"
RETURN c.courseId AS courseId,
       c.title AS title,
       c.tenantId AS tenantId
~~~

Checking both `Tenant-[:OWNS]->Course` and `c.tenantId` provides a useful cross-check when the data model stores both relationship and property. However, if graph data lags behind or PUBLIC/PRIVATE rules vary by role, this query alone is insufficient. Organizations contain multiple users/instructors with differing privileges; check role/relationship policies as well.

### 8.2. Faulty Queries and Locking Down Traversals

~~~cypher
// WRONG: courseId can collide across tenants.
MATCH (c:Course {courseId: $courseId})
RETURN c
~~~

~~~cypher
// DANGEROUS: starts at the right tenant, yet traversal
// does not verify whether target Reviews belong to that tenant.
MATCH (t:Tenant {tenantId: $tenantId})-[:OWNS]->
      (c:Course)-[:HAS_REVIEW]->(r:Review)
RETURN r
~~~

A query preserving the same tenant across owned entities:

~~~cypher
MATCH (t:Tenant {tenantId: $tenantId})-[:OWNS]->
      (c:Course {courseId: $courseId})
MATCH (c)-[:HAS_REVIEW]->(r:Review)
WHERE c.tenantId = $tenantId
  AND r.tenantId = $tenantId
RETURN r.reviewId AS reviewId,
       r.rating AS rating
LIMIT 100
~~~

**Legitimately shared data** such as public taxonomies, topics, or shared skill nodes may lack `tenantId`. Avoid blindly asserting "every node must carry `tenantId`"; instead, define **permitted relationship types and traversal scopes**. If a graph path can step through a shared node into another tenant's private Course, constrain targets and any intermediate edges capable of leaking data.

### 8.3. Java Neo4j Driver: Parameterize and Verify Results

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Values;
import java.util.Optional;

record GraphCourse(
    String tenantId,
    String courseId,
    String title
) {}

final class Neo4jCourseReader {
    private final Driver driver;

    Neo4jCourseReader(Driver driver) {
        this.driver = driver;
    }

    Optional<GraphCourse> findPublic(
            TenantScope scope, String courseId) {
        try (var session = driver.session()) {
            return session.executeRead(tx -> {
                var result = tx.run(
                    "MATCH (t:Tenant {tenantId: $tenantId})" +
                    "-[:OWNS]->(c:Course {courseId: $courseId}) " +
                    "WHERE c.tenantId = $tenantId " +
                    "AND c.status = 'PUBLISHED' " +
                    "RETURN c.tenantId AS tenantId, " +
                    "c.courseId AS courseId, c.title AS title",
                    Values.parameters(
                        "tenantId", scope.tenantId(),
                        "courseId", courseId));

                if (!result.hasNext()) {
                    return Optional.<GraphCourse>empty();
                }
                var row = result.next();
                String actualTenant =
                    row.get("tenantId").asString();
                if (!scope.tenantId().equals(actualTenant)) {
                    throw new SecurityException(
                        "Neo4j tenant mismatch");
                }
                return Optional.of(new GraphCourse(
                    actualTenant,
                    row.get("courseId").asString(),
                    row.get("title").asString()));
            });
        }
    }
}
~~~

This is a synchronous Neo4j driver example; in WebFlux applications requiring non-blocking I/O, use the version-appropriate reactive/async driver API or offload properly. **Never concatenate arbitrary label names, relationship names, properties, or Cypher fragments from HTTP users.** Use parameters for values; if dynamic labels/properties are genuinely needed, use allowlisted/code-defined query templates.

### 8.4. Relationship Writes and Deletes Also Need Scope

For an endpoint "delete review," never run:

~~~cypher
// WRONG: matches only review ID.
MATCH (r:Review {reviewId: $reviewId})
DETACH DELETE r
~~~

Replace with an ownership-verifying path:

~~~cypher
MATCH (t:Tenant {tenantId: $tenantId})-[:OWNS]->
      (c:Course {courseId: $courseId})
      -[:HAS_REVIEW]->(r:Review {reviewId: $reviewId})
WHERE c.tenantId = $tenantId
  AND r.tenantId = $tenantId
DETACH DELETE r
~~~

`DETACH DELETE` removes all relationships attached to the review; use it only when that matches domain intent and the caller is authorized. For shared nodes/relationships, accidentally deleting a shared node poses another risk. Design transactions, cardinality, and path-level permissions before mutating.

### 8.5. Uniqueness Constraints and Tenant-Scoped Graph IDs

Enforce uniqueness on `Tenant.tenantId` and resource identities per model. Cypher example:

~~~cypher
CREATE CONSTRAINT tenant_id_unique IF NOT EXISTS
FOR (t:Tenant)
REQUIRE t.tenantId IS UNIQUE;
~~~

If Course identity is unique per `(tenantId, courseId)`, consider a **composite uniqueness constraint** supported by your Neo4j version/edition or a normalized deterministic composite key. Never assume constraints block cross-tenant reads; they only guard graph integrity.

## 9. Search Indexes: Filters Must Protect Hits, Counts, and Facets

A search projection may hold courses from multiple tenants in a single Elasticsearch/OpenSearch index. A search API cannot rely solely on text matching; it must constrain **`tenantId`, status/visibility, and other policies** before computing results.

### 9.1. Mapping for Exact Tenant Filtering

~~~json
{
  "mappings": {
    "properties": {
      "tenantId": { "type": "keyword" },
      "courseId": { "type": "keyword" },
      "title": { "type": "text" },
      "status": { "type": "keyword" },
      "tags": { "type": "keyword" },
      "publishedAt": { "type": "date" },
      "revision": { "type": "long" }
    }
  }
}
~~~

This is an illustrative mapping fragment; exact tenant queries must use **`term` on `keyword`**, never full-text match on `text`. Field names, aliases, and analyzers must match the deployed index contract.

### 9.2. Queries Must Place Tenant in `bool.filter`

~~~json
{
  "size": 20,
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "java",
            "fields": ["title"]
          }
        }
      ],
      "filter": [
        { "term": { "tenantId": "org-A" } },
        { "term": { "status": "PUBLISHED" } }
      ]
    }
  },
  "_source": [
    "tenantId", "courseId", "title",
    "status", "publishedAt", "revision"
  ],
  "aggs": {
    "tags": {
      "terms": {
        "field": "tags",
        "size": 10
      }
    }
  },
  "sort": [
    { "_score": { "order": "desc" } },
    { "courseId": { "order": "asc" } }
  ]
}
~~~

**`tenantId` in `query.filter`** restricts the dataset used for both **hits and aggregations**. Putting tenant only in `post_filter` allows aggregations to count tags/levels across other tenants, leaking information through facets/counts even though the hits list was filtered.

### 9.3. Filtered Aliases Do Not Replace Authorization

A per-tenant alias with a predefined filter can act as an extra barrier in an appropriate index design, yet if the application credential can still query the base index or another tenant's alias, relying on aliases alone is insufficient. The backend must:

- Authorize the tenant before choosing an alias/index.
- Permit only **backend-configured index/alias names**, never raw paths from HTTP.
- Apply and verify the tenant predicate in queries or enforce a stronger verified access boundary.
- Configure appropriate credentials/roles on the search cluster.
- Never return raw search DSL or raw `_source` containing internal fields to clients.

### 9.4. Search Indexes Can Lag Behind the Source

An org-A course may just switch to `PRIVATE` while outbox/CDC has not updated the index yet. A `status=PUBLISHED` query can still see the stale document. This is a **freshness and visibility risk**, not purely a filter bug:

- For public catalogue pages, define maximum acceptable lag and fast update/delete paths.
- For video download, payment, or private-document APIs, **verify current permissions and state at the source-of-truth**.
- Use revisions and tombstones/version-aware indexing so stale events cannot resurrect revoked documents.
- Monitor lag and reconcile the index with the source; fail closed when necessary.

### 9.5. Pagination, Sorting, and Multi-Search

`search_after`, PIT, and continuation tokens must be bound to the authorized tenant, permission scope, query, sort, and pageSize. A next-page token from org-A must not be reused after switching to org-B; reject it or require starting pagination fresh. A multi-search carrying multiple queries must enforce tenant scope on **every individual query**, not just the outer HTTP request.

## 10. Document Keys, Index Keys, and Synced Data Must Agree on Tenant

A projection/CDC consumer may receive an event:

~~~json
{
  "eventId": "evt-9001",
  "tenantId": "org-A",
  "courseId": "course-100",
  "revision": 18,
  "status": "PUBLISHED"
}
~~~

If the indexer builds Elasticsearch document IDs solely from `courseId`, an event for `org-B/course-100` can **overwrite** org-A's document. Use a deterministic ID:

~~~text
documentKey = stableComposite(tenantId, courseId)

org-A/course-100 -> key A
org-B/course-100 -> key B
~~~

`stableComposite` must encode or length-prefix segments to prevent collisions rather than concatenating raw IDs with `:` if IDs can contain delimiters. Even a hyphen in tenant/resource IDs can collide under naive concatenation. Never rely on unverified short/collision-prone hashes for access decisions.

For consumers:

- Verify valid event provenance (broker credentials, topic rights, schema/provenance).
- Never accept an event's `tenantId` as proof that the producer was authorized to mutate that tenant if the producer lacks permission.
- When re-hydrating from source, query by **`tenantId + resourceId`**; never fetch by `resourceId` alone.
- When writing target projections, use **tenant-scoped keys** and version-aware upserts/deletes.
- For `DELETE`/`PRIVATE` events, preserve tombstones/watermarks so older events never resurrect deleted data.
- CDC snapshots and backfills must scope by tenant, verify revisions, support deletes, and never omit tenants in joins.
- Consumer groups/DLQs/metrics must not expose other tenants' payloads on shared dashboards.

**An event arriving via a durable broker does not make it authorized.** Security checks must span source, transport, consumer, and target.

## 11. Result Boundary: Verify Ownership and Map Allowlisted DTOs

A document returned by the database does not mean every field inside it may be exposed. Example:

~~~json
{
  "tenantId": "org-A",
  "courseId": "course-100",
  "title": "Java Fundamentals",
  "status": "PUBLISHED",
  "ownerUserId": "user-12",
  "internalNotes": "Investigating payment issue",
  "reviewerEmails": ["reviewer@internal.example"],
  "pricingRules": {
    "partnerDiscount": 0.27
  },
  "revision": 18
}
~~~

A public response must not return `ownerUserId`, `internalNotes`, `reviewerEmails`, or `pricingRules` simply because the framework can serialize whole `Document` objects to JSON. Define an explicit **output DTO allowlist** distinct from the persistence model.

### 11.1. Java Mapper Verifying Scope Before Creating DTOs

~~~java
import java.util.Objects;
import org.bson.Document;

record PublicCourseDto(String courseId, String title) {}

final class CourseResponseMapper {
    PublicCourseDto publicCourse(
            TenantScope scope, Document document) {
        if (document == null) {
            throw new IllegalArgumentException(
                "Document is required");
        }

        String actualTenant =
            document.getString("tenantId");
        if (!Objects.equals(
                scope.tenantId(), actualTenant)) {
            // Never log raw document: may contain another tenant's PII.
            throw new IllegalStateException(
                "Tenant result scope mismatch");
        }

        if (!"PUBLISHED".equals(
                document.getString("status"))) {
            throw new IllegalStateException(
                "Unexpected document visibility");
        }

        return new PublicCourseDto(
            document.getString("courseId"),
            document.getString("title"));
    }
}
~~~

**Important:** this mapper runs **after** the backend applied tenant/status filters. It acts as **defense in depth** to detect anomalous data or an unscoped query. Never let clients request `fields=internalNotes,reviewerEmails` and auto-serialize raw Mongo Documents.

If fields are non-null or type-constrained, enforce validation and mapping errors per schema contract. On a scope mismatch, return a safe error response and trigger metrics/alerts—**never swallow the error and return an empty document as if it were a cache miss**, as that hides a security failure.

### 11.2. Spring REST Controller: Authorization Before Storage

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
final class CourseController {
    private final TenantAccessGuard tenantAccess;
    private final MongoCourseReader reader;
    private final CourseResponseMapper mapper;

    CourseController(
            TenantAccessGuard tenantAccess,
            MongoCourseReader reader,
            CourseResponseMapper mapper) {
        this.tenantAccess = tenantAccess;
        this.reader = reader;
        this.mapper = mapper;
    }

    @GetMapping("/tenants/{tenant}/courses/{id}")
    PublicCourseDto getCourse(
            Authentication authentication,
            @PathVariable String tenant,
            @PathVariable String id) {
        if (authentication == null
                || !(authentication.getPrincipal()
                    instanceof TenantPrincipal principal)) {
            throw new AccessDeniedException(
                "Authentication required");
        }

        TenantScope scope =
            tenantAccess.requireRead(principal, tenant);
        var result = reader.findPublic(scope, id);
        if (result == null) {
            throw new ResponseStatusException(
                HttpStatus.NOT_FOUND);
        }
        return mapper.publicCourse(scope, result);
    }
}
~~~

This is an **illustrative synchronous Spring MVC controller**, not a WebFlux pipeline. `MongoCourseReader` uses the synchronous MongoDB driver. For Spring WebFlux projects, switch to the reactive driver or offload properly; **security invariants remain unchanged**.

`TenantPrincipal` is valid only if `Authentication` was produced by Spring Security after verifying identity and membership; never accept a `Principal` deserialized from HTTP JSON. In production, a **live membership lookup** may be needed when permissions can be revoked rapidly or access tokens are long-lived.

### 11.3. 403 or 404 When an Object Belongs to Another Tenant?

Two scenarios arise:

- User requests org-B in the URL while only authorized for org-A → **tenant authorization failure**. Return `403` (or `404` under a policy hiding tenant existence).
- User is authorized for org-A, yet `courseId` belongs to org-B → querying under org-A returns **not found**; return `404` per contract rather than querying globally and replying "this course belongs to org-B."

**Never reveal that an object exists in another tenant** via messages like `"course-100 belongs to Beta org, please switch orgs"`. On sensitive APIs, align error messages, status codes, and timing/rate-limit policies to reduce existence inference.

### 11.4. Protecting Nested Fields and Related Objects

A Course response may include lessons, instructors, reviews, enrollments, or attachments. Each related object can have its own:

- **Tenant** or explicit shared/public policy.
- **Owner/role** rules (instructors see drafts; learners do not).
- **Visibility/consent** rules (anonymous reviews, internal files).
- **Deletion/revocation state**.

Never check only the Course and then dump all nested documents. When hydrating relations, every query/join must apply tenant or explicit shared-resource rules, and every nested DTO must contain only permitted fields.

## 12. Pagination, Counts, and Aggregations Are Also Permissioned Data

An API might withhold org-B's course list yet still reveal **"org-B has 520 courses"**, secret tags, or publication timestamps via counts/facets. This is an **aggregated-information / side-channel** leak.

### 12.1. Counts Must Be Tenant-Scoped

~~~javascript
// WRONG if returned to an org-A user:
db.courses.countDocuments({ status: "PUBLISHED" });

// Correct tenant boundary:
db.courses.countDocuments({
  tenantId: "org-A",
  status: "PUBLISHED"
});
~~~

Counts may also need filters for **role, membership, document visibility, and `deletedAt`**. Never let clients submit raw aggregation pipelines to compute statistics across other tenants.

### 12.2. Cursors and Continuation Tokens Must Bind Scope

Suppose the UI fetches 20 Courses in org-A and receives a `nextCursor`. The user then switches to org-B and submits org-A's cursor alongside tenant org-B. If the backend trusts cursor document IDs blindly and keeps reading, it can:

- Return documents from another tenant.
- Miscalculate pages and totals.
- Let users probe key ordering of the previous tenant.
- Bypass quotas/rate limits or trigger anomalous queries.

Continuation tokens should contain or reference:

~~~json
{
  "version": 1,
  "tenantId": "org-A",
  "queryFingerprint": "hash-of-validated-filter-and-sort",
  "pageSize": 20,
  "lastKey": {
    "publishedAt": "2026-11-29T09:00:00Z",
    "courseId": "course-100"
  },
  "expiresAt": "2026-11-29T09:05:00Z"
}
~~~

This shows **conceptual contents**, not an unprotected plaintext token to accept directly. Real tokens need **cryptographic signatures/tamper protection or server-side state**, bounded TTLs, size caps, and bindings to **principal/tenant/role/query/sort** per policy. Unauthenticated Base64 is neither encrypted nor tamper-proof. On subsequent page requests, **re-authorize the tenant**, verify the token, and keep the tenant filter in the query. Never use scope embedded inside the token to skip current permission checks.

### 12.3. Offsets, Sorting, and Duplicate Results

Even with tenant filtering, pagination breaks if sorting only by a non-unique field:

~~~text
sort: publishedAt DESC
tenant org-A:
  C1 and C2 share the same publishedAt.
~~~

Add `courseId` as a tie-breaker within the tenant (or global key for cross-tenant admin queries), check mappings/indexes, and use keyset/cursor or `search_after`. **Stable sorting does not create an immutable snapshot** if data changes between pages; for strict consistency workloads, use snapshots/PIT/transactions/cursors per engine support.

### 12.4. Exports and Reports Must Enforce the Same Authorization

An endpoint:

~~~text
GET /tenants/org-A/courses/export.csv
~~~

must not run an "all-tenants" admin query just because the export runs in the background. Export jobs must capture the **principal/authorized tenant scope and policy version/expiry** per design, verify permissions at execution/download time, and never write files into public buckets. Object storage keys also need tenant-scoped paths, bucket/prefix permissions, and appropriately scoped signed URLs. **A filename containing a tenant name does not restrict download permissions.**

**Excel/CSV outputs** also require appropriate escaping to mitigate CSV formula injection alongside tenant isolation and field allowlisting.

## 13. Never Treat Tenant Filters as Optional Accessories

Many vulnerabilities stem from APIs accepting **nullable** tenant parameters:

~~~java
// WRONG: missing tenant turns into a full-collection query.
Document query = new Document();
if (tenantId != null) {
    query.append("tenantId", tenantId);
}
return collection.find(query);
~~~

Replace with **fail-closed**:

~~~java
if (scope == null
        || scope.tenantId() == null
        || scope.tenantId().isBlank()) {
    throw new SecurityException(
        "Authorized tenant required");
}
~~~

**A request lacking a tenant is not a request to "search all tenants"**, unless it is an explicit administrative operation with independent authorization, API, and auditing.

### 13.1. Administrative Cross-Tenant Access Is a Distinct Capability

Support/admin personnel needing to inspect multiple tenants may have valid reasons, but require:

- A separate endpoint/service—never a `skipTenantCheck=true` flag on normal APIs.
- Explicit roles/capabilities and policy approvals, potentially time-limited break-glass access.
- Audits recording **who, why, which tenant, when, and what action**.
- Read-only rights when sufficient, avoiding unnecessary raw PII output.
- Bounded queries, rate limits, export size caps, and sensitive-field masking.
- Scoping to specific target tenants or subsets rather than "everything" when unnecessary.

This is **tenant admin access**, not a `TenantScope=null` pretending data has no owner. If code reuses a common repository, define a separate interface/authorization context with unit/integration tests verifying it cannot be bypassed.

### 13.2. Never Mix Tenants in Batch Jobs

A worker receives:

~~~json
{
  "tenantId": "org-B",
  "courseId": "course-100",
  "action": "REBUILD_INDEX"
}
~~~

The worker must verify job-producer provenance, check service-account permissions for that tenant, and build **tenant-scoped queries/writes**. When processing jobs concurrently, never store the tenant in a global mutable field or unreset `ThreadLocal`; otherwise job A can inherit job B's scope.

Systems using **Reactor Context** or executors/virtual threads must propagate trusted context cleanly across the lifecycle. Context is merely a **carrier**, not proof of permission if populated from raw messages.

## 14. Race Conditions and Permission Changes Between Operations

A user holds org-A rights at T1, and membership is revoked at T2 while a large export runs. Several design choices exist:

- **Authorize at start** and keep an authorization snapshot for the request duration if business policy permits.
- **Re-authorize periodically/per batch** for long-running jobs or sensitive permissions.
- **Cancel/expire jobs** upon revocation or token expiration.
- **Bound duration and data volume** of access grants.

No single policy fits all systems. Specify concrete requirements for revocation latency, already-emitted data, and cancellable actions. An already downloaded file **cannot be "revoked" simply by clearing cache**; distinguish future access rights from already released copies.

### 14.1. Time-of-Check-to-Time-of-Use (TOCTOU)

~~~text
T1: check user can edit course-100.
T2: role revoked.
T3: updateOne course-100.
~~~

If this window is unacceptable, use an appropriate authorization/transaction/version protocol rather than trusting stale checks. In shared NoSQL storage, attach `ownerId/roleVersion/visibilityVersion` preconditions to mutations where domain fields support them, or verify permissions at commit time via source policy engines/transactions. Never claim an out-of-transaction auth check is atomic with a write.

### 14.2. Caches and Read Models Are Potentially Stale Copies

- Caches may still serve a Course as `PUBLISHED` after the source turned `PRIVATE`.
- Elasticsearch/OpenSearch has refresh/CDC lag.
- Neo4j projections may retain stale relationships.
- Redis invalidation notifications can be lost.

Therefore, for confidential material, enrollments/payments, or file downloads, endpoints must verify **current permissions/state** at the authoritative system or via an equivalent guaranteed authorization mechanism. Tenant prefixes in caches partition data, **they do not solve freshness**.

## 15. Defense in Depth: Credentials, Networks, Encryption, and Quotas

**Application-level tenant checks are mandatory in shared datastores**, yet security must not hinge on a single query predicate. Code bugs, misconfigurations, or leaked credentials can bypass application boundaries.

### 15.1. Scoping Service Accounts to Exact Resources

| Component | Minimum Boundary to Consider | Not Guaranteed by Default |
| --- | --- | --- |
| MongoDB | Role/privilege by database/collection, operations | Row/document-level tenant isolation in shared collections |
| Redis | ACL users, key patterns, command categories, TLS | ACL checking which HTTP user owns a tenant |
| Cassandra | Roles/`GRANT` by keyspace/table/operations | Row-level tenant policy on shared tables |
| Neo4j | Roles/database/graph privileges per version/edition | Every Cypher traversal self-limiting to one tenant |
| Elasticsearch/OpenSearch | Index/alias privileges, API credentials, network | Preventing apps from querying base index unfiltered |
| Messaging/CDC | Topic/stream/service permissions, producer/consumer identity | Every event containing `tenantId` having trusted provenance |

A catalogue-reading service must not hold permissions to drop entire databases, flush Redis, or manage all tenants' secrets. With **dedicated databases/indexes/clusters per tenant**, separate credentials and network controls shrink blast radius. In shared collections/indexes, DB privileges stop at a coarser resource level than individual tenants; the app must still enforce per-tenant data access.

### 15.2. Tenant Keys and Encryption Keys Are Different

**Redis key namespaces** and **MongoDB compound keys** address identification and lookup, **they do not encrypt data**. For sensitive data, evaluate:

- TLS for connections app → Mongo/Redis/Cassandra/Neo4j/search/broker.
- Encryption at rest for disks/snapshots/backups.
- Secret management and rotation for DB credentials/API keys.
- When strict isolation is needed, **per-tenant envelope encryption/key management** with an appropriate KMS; store key identifiers/metadata and control decrypt permissions.
- Key rotation, tenant decommissioning, and procedures that avoid losing access to valid data.

Never place encryption keys, access tokens, PII, or full BSON documents inside Redis key names, HTTP logs, traces, or message headers. Key names and metadata can be observed by operators.

### 15.3. Bounding Noisy Neighbors

One tenant generating millions of requests can exhaust connection pools, CPU, hot partitions, or Redis memory for other tenants. Even without data leaks, this breaks **availability isolation**. Consider:

- Per-tenant request rate/concurrency quotas.
- Bounds on `pageSize`, batch size, query complexity, graph depth, and scan scope.
- Service-level connection pools, circuit breakers, and timeouts.
- Sharding/bucketing for large tenants, balancing partitions and hot slots.
- Per-tenant usage metrics with controlled cardinality and access permissions.
- Graceful degradation when caches/search are unavailable without bypassing tenant auth.

**Quotas protect resources**; they never replace scope filters. A fast query reading org-B's data is still a security breach.

## 16. Tenant Context in Reactive, Async, and Background Jobs

### 16.1. ThreadLocal Does Not Automatically Follow Every Thread

Imperative Java systems sometimes hold the current tenant in a `ThreadLocal`. Across Reactor `subscribeOn/publishOn`, `CompletionStage`, driver callbacks, custom executors, or pooled worker threads, `ThreadLocal` may:

- Be missing on the new thread.
- Retain a stale value if cleanup fails.
- Be overwritten by another request in non-thread-safe designs.

**Never fall back to a global or "public" tenant when `ThreadLocal` is empty.** Ideally, pass `TenantScope` explicitly as a required parameter into repositories and `KeyFactory` methods. In reactive apps, Reactor Context can carry metadata, provided the authorization boundary is enforced at entry.

### 16.2. Reactor Context Carries Scope, Not Authority

~~~java
import reactor.core.publisher.Mono;
import reactor.util.context.Context;

Mono<String> findTenant() {
    return Mono.deferContextual(ctx -> {
        TenantScope scope = ctx.get("authorizedTenant");
        return Mono.just(scope.tenantId());
    });
}

Mono<String> requestScoped(
        TenantScope authorizedScope) {
    return findTenant().contextWrite(
        Context.of("authorizedTenant", authorizedScope));
}
~~~

This shows **context propagation**. `authorizedScope` must be created after authentication and authorization. If a controller reads raw `tenantId` from HTTP JSON and writes it straight into Reactor Context, users can still request another tenant. Likewise, Context does not handle mid-flight membership revocation.

For security-critical operations, **an explicit typed `TenantScope` parameter at the storage boundary is easier to audit than an implicit Context/`ThreadLocal` dependency**. When using Context, define fail-closed behavior if scope is missing, mistyped, or mutated.

### 16.3. Message Consumers and Schedulers

A Search worker may consume events from multiple tenants concurrently:

~~~text
event A: org-A/course-100
event B: org-B/course-100
event C: org-A/course-101
~~~

Never store the tenant in a singleton variable like `currentTenant` read/written across threads. Each message must:

1. Verify message origin and producer permissions/capabilities.
2. Validate `tenantId`, `eventId`, `resourceId`, and `schemaVersion`.
3. Carry an immutable tenant scope in **that message's own** context.
4. Query the source and update projections using the `(tenant, resource)` pair.
5. Guard against duplicate/out-of-order events via revisions and idempotency.
6. Never ACK/checkpoint before corresponding side effects succeed.

If a consumer receives valid messages yet is only permitted to update **a specific subset of tenants** per its service account, verify the tenant is in that subset. Trusting `tenantId` in event JSON solely because it came from a queue lets a compromised producer affect other organizations.

## 17. Backups, Tenant Migration, and Data Deletion

Key/query isolation must extend into **backup/restore, data migration, GDPR/privacy deletion, and enterprise offboarding**. A successful delete API call does not prove every copy disappeared.

### 17.1. Copies to Inventory

~~~text
MongoDB source            Course, reviews, attachments metadata
Cassandra read models     courses_by_id, courses_by_tenant_month
Redis                     cache, rate limit, session, idempotency
Neo4j                     Course nodes and relationships
Search index              Public/private document projection
Events/CDC/outbox         Change records, delete events, DLQ
Object storage            Exports, videos, backups, snapshots
Observability             Logs, traces, metrics
~~~

Each layer has its own retention/replication/backup lifecycle. When a tenant leaves the platform:

- Identify **source authority** and deletion state with idempotency/operation IDs.
- Revoke access and/or delete data per policy.
- Delete/hide at the source and emit **tenant-scoped** events for projections.
- Reconcile Cassandra/Redis/Neo4j/search using matching keys and revisions.
- Manage deletion across exports, snapshots, backups, and logs per regulations/retention.
- Ensure stale events/backfills cannot resurrect deleted records.
- Confirm outcomes and retain only minimal allowed audit logs.

### 17.2. Tenant Migration Can Change Keys/Partitions

When moving org-A from a shared cluster to a dedicated cluster:

1. Identify the **stable tenant identity** invariant across both environments.
2. Provision new schemas/indexes/roles/credentials.
3. Snapshot/backfill with a tenant filter at the source.
4. Catch up post-snapshot mutations using revisions/checkpoints.
5. Reconcile document IDs, counts, nested relationships, caches, search, and deletes.
6. Switch routing/config for org-A only after data parity is verified.
7. Monitor dual reads/writes if used, with controlled rollback.
8. Revoke old credentials/routes and handle old copies per retention.

Never extract data from shared MongoDB using an **unfiltered query** and filter at the destination. Copying another tenant's data into memory, temp files, or migration logs already constitutes unnecessary cross-tenant access.

### 17.3. Backup Restores Can Cause Cross-Tenant Overwrites

A per-tenant restore requires knowing the exact **target tenant ID/cluster**, migration mapping, and resource identifiers. Restoring org-A into a database shared with org-B using upserts keyed on **`courseId` alone** can overwrite org-B's data. Before restoring, run dry-runs, enforce tenant-aware unique keys, check expected item counts, and validate post-restore.

## 18. Real-World Security Bugs and Failure Modes

| Bug | Cause | Mitigation |
| --- | --- | --- |
| **BOLA/IDOR** | org-A user calls `/courses/{idB}` and backend runs `findById` without tenant | Authorize tenant + object, query with `(tenant, ID)` |
| **Mass assignment** | JSON body allows editing `tenantId`/`ownerId`/`status` freely | Allowlisted input DTOs, immutable tenant, role checks |
| **NoSQL query injection** | Merging raw filters, accepting dynamic operators/field names from clients | Typed query builders, allowlists, validation |
| **Cache-key collision** | Redis key contains only `courseId` | `KeyFactory` enforcing tenant+resource |
| **Cache value mismatch** | Right key yet value contains org-B's document | Verify tenant/ID before DTO mapping; alert/quarantine |
| **Overly broad update/delete** | `updateMany`/`deleteMany` without tenant | Scope predicates + authorization + count limits |
| **Aggregation leak** | Count/facet/`$lookup` missing tenant | Tenant scope in pipeline and every join target |
| **Graph traversal leak** | Start node in org-A reaches target in org-B | Path/edge/target tenant policies |
| **Cassandra hot tenant** | Partition keyed only on `tenantId` grows too large | Bucket/shard by access pattern, quotas |
| **Search alias bypass** | App accepts raw index names | Backend-controlled indexes, credentials, and `query.filter` |
| **Cross-tenant cursor replay** | Token lacks scope binding | Signed/stateful cursors bound to tenant/principal/query |
| **Stale visibility** | `PRIVATE`/delete event has not reached cache/index | Source reauthorization, lag SLOs, fail closed |
| **Tenant context contamination** | `ThreadLocal`/global variable reuse | Explicit immutable scope, proper Context propagation |
| **Export/backup leak** | Unscoped job/bucket paths | Job authorization and storage permissions |
| **Forged event payload** | Consumer trusts `tenantId` in raw message | Authenticated producers, ACLs, schema/provenance |
| **Timing/existence side channel** | Differing 403/404/counts/errors reveal objects | Consistent error policy, rate limits, and testing |

### 18.1. Distinguishing BOLA/IDOR from Injection

If an API calls `findById(courseId)` and returns someone else's document, that is **broken object-level authorization (BOLA) / insecure direct object reference (IDOR)** even without special characters or injection payloads.

If an API takes raw query JSON and a user injects `$or`, `$ne`, or overwrites `tenantId` to bypass predicates, that is **NoSQL query injection / filter manipulation**. Both can coexist and demand different fixes: **authorization invariants** for BOLA, **typed parameterization/allowlists** for injection.

### 18.2. Incidents Requiring Fail-Closed Behavior

Situations where queries must not proceed with a default tenant or serve raw cached data:

- Principal or tenant membership cannot be determined.
- Authorization policy cannot be read when policy requires current verification.
- `TenantScope` is missing or mismatches returned documents.
- Cursor belongs to another tenant, is expired, or fails signature checks.
- Event producer is unauthorized to submit changes for that tenant.
- Database credentials/ACLs/tenant routers are misconfigured.

**Fail closed does not mean returning 500 for everything.** Choose `401`, `403`, `404`, or `503` per API contract and acceptable disclosure level, never using infrastructure/security errors as an excuse to drop tenant boundaries.

## 19. Testing Tenant Isolation: Prioritize Negative Tests

Single-tenant tests rarely catch isolation bugs. Test datasets need **at least two tenants with colliding business IDs**, mixed private/public records, and mislinked cross-tenant relationships to verify guardrails.

### 19.1. Deliberate Dataset

| Key | Tenant | Course | Status | Title | Expectation |
| --- | --- | --- | --- | --- | --- |
| A1 | org-A | course-100 | PUBLISHED | Java Fundamentals A | org-A user can read |
| B1 | org-B | course-100 | PUBLISHED | Advanced Java B | org-A user cannot see |
| A2 | org-A | course-200 | PRIVATE | Internal Java A | Regular student cannot see |
| B2 | org-B | course-300 | DRAFT | Security B | Hidden from public |
| A3 | org-A | course-400 | PUBLISHED | Data Structures A | Displayed and counted properly |

Also seed Redis cache entries for both tenants with the **same `courseId`**, deliberately miswired cross-tenant Neo4j relationships, identically named Cassandra course partitions, and search documents with matching logical IDs from different source tenants. Include a `PRIVATE`/`DELETE` event and a stale cache/search projection.

### 19.2. Authorization Boundary Unit Test

~~~java
import java.util.Set;
import org.junit.jupiter.api.Test;
import org.springframework.security.access.AccessDeniedException;
import static org.junit.jupiter.api.Assertions.*;

class TenantAccessGuardTest {
    private final TenantAccessGuard guard =
        new TenantAccessGuard();

    @Test
    void allowsMembershipForRead() {
        var principal = new TenantPrincipal(
            "user-1", Set.of("org-A"), Set.of());
        TenantScope scope =
            guard.requireRead(principal, "org-A");
        assertEquals("org-A", scope.tenantId());
    }

    @Test
    void deniesAnotherTenantEvenWhenPathIsValid() {
        var principal = new TenantPrincipal(
            "user-1", Set.of("org-A"), Set.of());
        assertThrows(AccessDeniedException.class,
            () -> guard.requireRead(principal, "org-B"));
    }

    @Test
    void readMembershipDoesNotImplyWritePermission() {
        var principal = new TenantPrincipal(
            "user-1", Set.of("org-A"), Set.of());
        assertThrows(AccessDeniedException.class,
            () -> guard.requireWrite(principal, "org-A"));
    }

    @Test
    void missingPrincipalFailsClosed() {
        assertThrows(AccessDeniedException.class,
            () -> guard.requireRead(null, "org-A"));
    }
}
~~~

These tests verify basic membership logic; they **do not prove tokens were verified** or memberships are fresh. Add Spring Security integration tests with real tokens/sessions matching your security config plus permission-revocation tests.

### 19.3. Redis KeyFactory Unit Test

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class TenantRedisKeysTest {
    @Test
    void sameCourseIdAcrossTenantsHasDifferentKeys() {
        String a = TenantRedisKeys.course(
            new TenantScope("org-A"), "course-100");
        String b = TenantRedisKeys.course(
            new TenantScope("org-B"), "course-100");

        assertNotEquals(a, b);
        assertTrue(a.contains(":t:"));
        assertTrue(a.contains(":course:"));
    }

    @Test
    void differentResourceTypesDoNotCollide() {
        var scope = new TenantScope("org-A");
        assertNotEquals(
            TenantRedisKeys.course(scope, "same-id"),
            TenantRedisKeys.idempotency(scope, "same-id"));
    }

    @Test
    void rejectsMissingDynamicId() {
        assertThrows(IllegalArgumentException.class,
            () -> TenantRedisKeys.course(
                new TenantScope("org-A"), ""));
    }
}
~~~

A key-differentiation unit test **does not prove** caches can never leak: integration tests are still needed for value scoping, Redis ACLs, TTLs, invalidation, and stale entries. Never log raw keys if they hold protected metadata.

### 19.4. Result Mapper Unit Test Ensuring No Internal Fields Leak

~~~java
import org.bson.Document;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class CourseResponseMapperTest {
    private final CourseResponseMapper mapper =
        new CourseResponseMapper();

    @Test
    void mapsOnlyPublicFields() {
        Document source = new Document()
            .append("tenantId", "org-A")
            .append("courseId", "course-100")
            .append("title", "Java Fundamentals")
            .append("status", "PUBLISHED")
            .append("internalNotes", "private note")
            .append("reviewerEmails",
                java.util.List.of("private@example.invalid"));

        PublicCourseDto dto = mapper.publicCourse(
            new TenantScope("org-A"), source);

        assertEquals("course-100", dto.courseId());
        assertEquals("Java Fundamentals", dto.title());
        assertEquals(2,
            PublicCourseDto.class
                .getRecordComponents().length);
    }

    @Test
    void rejectsResultWithDifferentTenant() {
        Document other = new Document()
            .append("tenantId", "org-B")
            .append("courseId", "course-100")
            .append("title", "Forbidden")
            .append("status", "PUBLISHED");

        assertThrows(IllegalStateException.class,
            () -> mapper.publicCourse(
                new TenantScope("org-A"), other));
    }

    @Test
    void rejectsPrivateCourseForPublicResponse() {
        Document privateCourse = new Document()
            .append("tenantId", "org-A")
            .append("courseId", "course-200")
            .append("title", "Internal")
            .append("status", "PRIVATE");

        assertThrows(IllegalStateException.class,
            () -> mapper.publicCourse(
                new TenantScope("org-A"), privateCourse));
    }
}
~~~

**These are unit tests for DTO allowlisting and defense-in-depth guards.** They do not prove MongoDB queries carried tenant predicates; verify repositories/drivers via integration tests or contract spies. When serializing JSON, inspect actual HTTP responses to ensure framework configurations or custom serializers do not expose unexpected fields.

### 19.5. Integration Test Matrix

| Access Path | Simulated Request | Must Confirm |
| --- | --- | --- |
| **HTTP path** | org-A token, org-B path | Rejected before DB query |
| **Object lookup** | org-A token, `courseId` existing only in org-B | Returns `404` or policy hiding existence |
| **Mongo list** | Tenant org-A + status filter | Zero org-B documents |
| **Mongo update** | org-A token, update org-B course | `MatchedCount=0`; org-B unchanged |
| **Mongo bulk** | Payload mixing A/B IDs | Rejected or processes only A per policy; B untouched |
| **Mongo aggregation/`$lookup`** | Course/review with same `courseId` across tenants | Reviews/counts stay unmixed |
| **Redis cache** | Two tenants, same `courseId` | Distinct keys, value check passes |
| **Redis cached payload** | Poison org-A key with org-B value | Mismatch caught, DTO withheld |
| **Cassandra lookup** | Tenant A + B's `courseId` | Zero B rows |
| **Cassandra list** | Tenant A/bucket A, B shares same ID | Zero B records |
| **Neo4j traversal** | Graph has wrong edge to B node | Query/path blocks and flags data-integrity issue |
| **Search hits** | Multi-tenant index, query `"Java"` | Only org-A hits |
| **Search facets/counts** | Tag existing only in org-B | Counts/tags do not leak B |
| **Cursor** | Reuse A's cursor with tenant B | Rejected, stops paging |
| **Export** | User A triggers worker to export B | Denied; no file containing B created |
| **Event/CDC** | Event carrying forged `tenantId` | Does not update another tenant's projection |
| **PRIVATE/delete** | Source becomes `PRIVATE`, stale cache/index | Sensitive endpoint checks current permissions |
| **Missing scope** | Null `TenantScope` or auth lookup error | Fails closed |
| **Admin** | Normal user attempts admin export/bypass flag | Denied, properly audited |

With real data stores, also test **positive cases**: org-B users must still read their own courses; overly strict filters blocking everyone are functional bugs, not design success.

### 19.6. Concurrency and Failure Scenarios

Test:

1. Two tenants concurrently writing the same `courseId`; verify unique constraints do not collide.
2. Two concurrent updates on the same revision within one tenant; verify optimistic concurrency.
3. One user switching tenants rapidly across concurrent requests/streams; verify zero `ThreadLocal`/shared-state leaks.
4. Redis cache returning a stale entry after source became `PRIVATE`; verify sensitive content endpoints.
5. CDC backfill reading v17 after event v18; verify projection is not overwritten backward.
6. Broker consumer crashing before ACK; replayed event must be idempotent and stay in the right tenant.
7. User sending raw JSON containing `$or`, `$ne`, or duplicate `tenantId` to bypass filters; DTO/query builder must reject.
8. Tampered, expired, or cross-tenant/cross-role cursors; application must reject.
9. Driver timeouts/connection failures; verify no fallback to unrestricted finds.
10. Cancelled mid-flight exports; verify temp files and logs contain no out-of-tenant data.

**Never run fault/injection tests against production**, and never place unapproved real customer data into logs or test fixtures.

## 20. Observing and Alerting on Tenant Isolation

A tenant-scope violation rarely surfaces as an obvious 500 error; sometimes it looks like a valid cache hit or search response. Monitor these signals:

| Signal | Meaning |
| --- | --- |
| **Authorization deny count** | Requests blocked or misconfigured clients |
| **Cross-tenant result mismatch** | Query/cache/index returned out-of-scope record — high severity |
| **Missing `TenantScope`** | Access path bypassing the security boundary |
| **Unscoped storage query detection** | Repository query lacking a tenant predicate |
| **Redis key/value scope mismatch** | Mixed cache namespaces or stale miswritten data |
| **Cursor tenant mismatch/replay** | Token switched scopes or tampered with |
| **Cross-scope export attempt** | Endpoints/jobs risking out-of-scope data extraction |
| **`PRIVATE`/delete propagation lag** | Search/cache still exposing stale metadata |
| **Tenant DB pool/latency quotas** | Noisy neighbors and capacity isolation |
| **Security audit events** | Who accessed which tenant, operation, and decision |

**Cardinality and observability permissions:** never put raw `tenantId`/`userId`/email into uncontrolled metric labels, nor log PII payloads to shared dashboards. Use trace IDs, hashed IDs, event types, decision codes, and service/operation labels with proper access policies. Full audits belong in restricted, retention-governed channels.

### 20.1. Response When a Mismatch Is Detected

~~~text
1. Do not return the suspect document to the client.
2. Emit a sanitized tenant-scope violation alert.
3. Record traceId, authorized tenant, and backend/query shape.
4. Inspect cache/KeyFactory/query builder/indexer for bugs.
5. Restrict endpoint/credentials if ongoing leakage risk exists.
6. Reconcile affected data and assess impact per incident policy.
7. Fix logic, add regression tests, and audit similar code paths.
~~~

Never let handlers silently swallow mismatches and return `Mono.empty()` on every request; doing so can mask a breach for months. Even when returning a fail-safe response to the caller, report and observe the incident internally.

## 21. Implementation Checklist for Every NoSQL Endpoint

- Defined a stable tenant identity and storage isolation model?
- User/service **authenticated** prior to tenant selection?
- Requested tenant **authorized** for the role/operation?
- Object-level visibility/owner policies enforced?
- No raw path/header/body `tenantId` treated as scope without verification?
- Repositories/`KeyFactory` require **non-null `TenantScope`**, failing closed if absent?
- All MongoDB filters/reads/writes/deletes/counts/aggregations include `tenantId`?
- MongoDB compound indexes/unique keys match business identity?
- Updates/upserts prevent clients from overwriting `tenantId` or owner/role fields?
- Redis keys encode app/env/service/version/tenant/resource deterministically?
- Cache values checked for tenant/resource; TTLs/invalidation managed?
- Redis ACLs/command rights, credentials, and keyspaces restricted where feasible?
- Cassandra partition keys include tenant and match access patterns?
- Cassandra queries avoid unrestricted `ALLOW FILTERING`/scans lacking tenant?
- Neo4j traversals verify tenant/ownership across relevant nodes and relationships?
- Search queries place tenant in filter context; facets/counts/PIT/multi-search also scoped?
- CDC/outbox/consumer keys, event revisions, and deletes preserve tenant identity?
- Pagination tokens bind tenant/principal/query/sort with tamper protection?
- Outputs use allowlisted DTOs, never serializing raw DB/Graph/Search documents?
- Embedded relations, download URLs, and exports enforce tenant/visibility policies?
- Error messages avoid differing responses that leak cross-tenant object existence?
- Cross-tenant admin capabilities are separated and audited?
- Background/reactive contexts avoid global mutable tenants or unmanaged `ThreadLocal`s?
- Stale permissions/`PRIVATE` status re-verified at source before sensitive actions?
- Per-tenant quotas, deadlines, and bounded queries/pagination in place?
- Credentials/TLS/encryption/backups/retention match data sensitivity?
- Negative integration tests cover **two tenants sharing `courseId`** and cross-tenant relationships?
- Alerts and incident runbooks exist for scope mismatches?

## 22. Common Misconceptions

**"The user is logged in, so they can read any Course."** False. Authentication proves identity; it does not grant all tenant or object permissions.

**"Having `tenantId` in the URL is enough."** No. URL values are client-controlled and must be verified against memberships and roles.

**"A JWT containing `tenantId` is always trustworthy."** Not if the token is unverified; even with valid tokens, permissions may be revoked or lack entitlements for the action.

**"A `TenantScope` object grants permission because the class is named `AuthorizedTenant`."** No. Authority comes from security flows/authorizers, not constructors or class names.

**"Random UUIDs make IDOR impossible."** False. Unpredictable IDs do not replace object-level authorization.

**"Adding `tenantId` to every response ensures isolation."** False. Tenant must be checked prior to querying and responding; echoing `tenantId` does not stop leaks.

**"Adding a tenant filter to `findById` is sufficient."** No. You also have lists, counts, updates, deletes, bulk ops, aggregations, exports, search, caches, and jobs.

**"Reading the whole collection and filtering in Java is still safe."** No. Out-of-scope data was already accessed, risking leaks via logs/counts/timing/caches plus heavy load.

**"`unique(courseId)` is best for all tenants."** No. If `courseId` is unique only per tenant, use compound identities and matching unique constraints.

**"MongoDB indexes enforce user permissions."** No. Indexes aid integrity and performance; authorization lives in security layers and DB privileges.

**"Merging raw filters after the tenant predicate always preserves tenant scope."** False. Duplicate keys, operators, and `OR` logic can overwrite or dilute predicates.

**"Using prepared statements prevents cross-tenant reads."** No. Parameterization prevents injection, yet the tenant parameter itself still needs authorization.

**"Redis prefixes isolate tenant permissions completely."** False. A credential allowed to `GET` all keys can cross-read if the app constructs the wrong key.

**"Base64 key IDs encrypt `tenantId`."** False. Base64 is reversible encoding.

**"If a Redis cache value has the wrong tenant, just return empty and ignore it."** Never hide contract/security faults; quarantine/alert and return no data.

**"Cassandra is NoSQL, so queries don't need partition keys."** False. Cassandra relies on access-path and partition modeling; scans cannot substitute for post-filtered authorization.

**"A partition key of just `tenantId` is always optimal."** No. Large tenants create hot/wide partitions; use appropriate buckets/shards.

**"A Neo4j query starting at a `Tenant` node guarantees the whole traversal stays in that tenant."** No. Wrong edges or shared nodes can reach other tenants' targets; enforce path policies.

**"Search hits filtered by tenant mean aggregations cannot leak."** False if tenant sits only in `post_filter` or unscoped sub-queries.

**"Filtered search aliases replace authentication/authorization."** No. Queries against the base index or wrong aliases or broad credentials remain risky.

**"Pagination cursors only need an ID, not tenant."** No. Tokens must bind tenant/principal/query, prevent tampering, and re-check permissions.

**"HTTP 404 and 403 should always reveal detailed causes."** No. Weigh object-existence leaks and enforce consistent policies.

**"Every Document field can be serialized to JSON."** False. Map to allowlisted DTOs and inspect nested fields.

**"A `PUBLISHED` course in the search index is guaranteed still `PUBLIC` at the source."** False. Indexes/caches can lag behind `PRIVATE`/delete events.

**"If an event carries `tenantId`, the consumer is allowed to update that tenant."** False. Verify producer provenance/rights and payload scope.

**"Reactor Context behaves like `ThreadLocal` and proves the user belongs to the tenant."** False. Context propagation and authorization are separate concerns.

**"Admins access everything, so pass `tenantId=null` to the normal repository."** Bad practice. Build separate admin capabilities/endpoints with auditing.

**"Deleting data in MongoDB removes Redis/search/backups too."** False. Every copy has its own retention, deletion, and reconciliation flow.

**"Strong quotas eliminate the need for tenant filters."** False. Quotas protect availability isolation, not data confidentiality.

## 23. Case Exercises

**Q1 — Authentication vs. authorization.** An API requires a valid access token yet does not check tenant. An org-A user calls org-B's path. What is missing?

**Q2 — HTTP inputs.** A service reads `X-Tenant-ID` from requests and passes it straight into a MongoDB filter. Why is this unsafe?

**Q3 — Multi-membership.** A user can read org-A and org-B yet can only edit org-A. Describe the two different checks for `GET` and `PATCH`.

**Q4 — Object-level permissions.** A user belongs to org-A yet is not the instructor of `course-200` (`DRAFT`). Is a tenant filter enough?

**Q5 — Colliding IDs.** `org-A/course-100` and `org-B/course-100` coexist. What problem occurs if MongoDB creates a unique index on `courseId` alone?

**Q6 — MongoDB read.** `findById(courseId)` returns org-B's document before Java checks the tenant. Why fix the query instead of keeping post-filtering?

**Q7 — MongoDB mutation.** `updateMany({status:"DRAFT"}, {$set:{status:"ARCHIVED"}})` runs from an org-A user. What is the risk?

**Q8 — Mass assignment.** A `PATCH` request accepts `tenantId`, `ownerUserId`, and `internalNotes`. How should the input DTO be designed?

**Q9 — NoSQL injection.** A query builder puts `tenantId` into a map first, then calls `putAll(userFilters)` where `userFilters` contains `tenantId=org-B`. Outcome?

**Q10 — MongoDB `$lookup`.** The main pipeline matches `tenantId`, yet the review lookup joins solely on `courseId`. What can leak?

**Q11 — Redis cache key.** The key is `course:course-100`. How can results leak between org-A and org-B?

**Q12 — Redis namespace.** Keys carry a Base64 tenant prefix. Can you conclude `tenantId` is encrypted and ACLs are unnecessary?

**Q13 — Redis cache value.** An org-A request reads org-A's key, yet the payload holds `tenantId=org-B`. How should it be handled?

**Q14 — Idempotency key.** Both organizations use `operationId=purchase-7`. What failure can `idempotency:purchase-7` cause?

**Q15 — Redis Cluster.** All keys of a huge tenant use the same `{org-A}` hash tag. What performance risk arises?

**Q16 — Cassandra query.** Table `courses_by_id` has partition key `(tenant_id, course_id)`. The service knows only `course_id` and tries `ALLOW FILTERING`. Where is the design flaw?

**Q17 — Cassandra hot partition.** A listing table partitions solely by `tenant_id`, and org-A has 50 million rows. What design fix applies?

**Q18 — Neo4j direct match.** Is `MATCH (c:Course {courseId:$id}) RETURN c` safe when IDs are unique only per tenant?

**Q19 — Neo4j traversal.** Matching from an org-A Course to Reviews lacks a tenant filter on Review. A wrong edge links to an org-B Review. What happens?

**Q20 — Search facets.** The backend puts `tenantId` in `post_filter`, while tag aggregations run over the whole index. What data can leak?

**Q21 — Search alias.** An org-A user can pick a raw index/alias name via query param. Why is this dangerous?

**Q22 — Continuation token.** A page-two token from org-A is sent after the user switches to org-B. What must the backend do?

**Q23 — Result projection.** A Mongo document has `internalNotes`, `reviewerEmails`, and `pricingRules`. Should a public API return the raw `Document`?

**Q24 — 404 vs. 403.** A `courseId` exists only in another tenant. Should the real tenant name be returned to help debugging?

**Q25 — Export.** An org-A user starts an export job; the worker runs with admin rights and no tenant filter. What is the threat?

**Q26 — Async `ThreadLocal`.** Requests for tenants A and B interleave across Reactor Schedulers. What happens if code reads tenant from a global mutable variable?

**Q27 — Reactor Context.** A controller puts raw `tenantId` from JSON into Reactor Context and storage reads it. Does Context prove authorization?

**Q28 — CDC event.** An indexer processes org-B's `course-100` event using target ID `course-100` alone. What can happen?

**Q29 — Stale visibility.** A course turns `PRIVATE` in MongoDB, yet the Search index stays `PUBLISHED` for 5 seconds. Can a video-download endpoint rely on the Search hit?

**Q30 — Tenant deletion.** MongoDB deletes all org-A documents, while Redis/search/event logs/exports still hold data. What must be done?

**Q31 — Cross-tenant support.** Support admins need to inspect multiple tenants during incidents. Should `tenantId=null` be used in normal repositories?

**Q32 — Quotas.** org-A sends many slow queries, raising org-B's p99 latency even though tenant filters are intact. Which protection layer is missing?

**Q33 — Response mismatch.** Due to a cache bug, the backend fetches another tenant's document. The mapper detects the mismatch. Should it log the raw payload and return success?

**Q34 — Revocation.** A user's rights are revoked mid-way through a large export. Which design options mitigate the risk?

**Q35 — Unique identifiers.** If `courseId` is a globally unique UUID, can you omit tenant filters because collision risk is tiny?

**Q36 — Ownership graph.** A taxonomy node is legitimately shared across tenants. Must every node carry `tenantId`? If not, how do you constrain traversals?

**Q37 — Aggregated counts.** A dashboard returns only total course count without `courseId`s. Is that insensitive enough to compute across all tenants?

**Q38 — Migration.** Migrating org-A to a dedicated DB, a backfill job runs `SELECT *` and filters in Java at the destination. What is wrong?

**Q39 — Cache fallback.** The MongoDB query lacks tenant scope, yet the Redis key includes tenant. Is a cache miss safe?

**Q40 — Security testing.** Why can a single-tenant test suite with globally unique IDs pass while production leaks data?

### Answer Hints

1. **Tenant authorization** (membership and action) is missing, risking BOLA/IDOR despite valid tokens.
2. `X-Tenant-ID` is client-controlled; authenticate the principal, verify tenant access, and construct a trusted scope before querying.
3. **GET** requires membership/read entitlement; **PATCH** requires write entitlement plus current object/state permissions; read does not imply write.
4. No. Enforce **object-level visibility/owner/role policies** in queries/filters or pre-response permission checks.
5. Unique on `courseId` alone rejects valid documents in a second tenant; identity requires `(tenantId, courseId)` with a matching compound unique index.
6. Post-filtering happens after accessing out-of-scope data and can leak via logs, counts, caches, and timing; queries must be tenant-scoped prior to I/O.
7. Can overwrite drafts across **all tenants**. Require tenant predicates, bulk authorization policies, audits, and affected-row caps.
8. Accept only editable fields like `title`/`description`; `tenantId`/`ownerId`/visibility must come from server/domain policy; validate roles and revisions.
9. `userFilters` can overwrite the tenant predicate; use allowlisted DTOs and `Filters.and(trustedTenantFilter, ...)`.
10. org-B reviews sharing `courseId` can be counted or returned with org-A's Course; bind tenant on the join target too.
11. Keys collide across tenants; cache hits serve another tenant's data. Use tenant-scoped namespaces/`KeyFactory`.
12. No. Base64 is decodable encoding; prefixes are not authorization. Enforce app checks, TLS, and proper ACLs/credentials.
13. **Withhold** data; report scope mismatch, inspect/quarantine the entry, and alert. Never disguise it as a normal cache miss.
14. org-B requests may be treated as org-A duplicates or receive A's cached response; idempotency keys require tenant and context.
15. Collapses many keys into one Redis Cluster hash slot, causing hot slots and imbalance; tag per aggregate/bucket when multi-key ops require it.
16. Lacks tenant scope and access-path key, breaking partition design. Authorize tenant and bind **the full partition key**; avoid `ALLOW FILTERING`.
17. Use **time/shard bucketing** matching access patterns, bound fan-out and quotas, and monitor partition sizes/hot partitions.
18. No. May match multiple Courses or another tenant's Course; match via Tenant ownership and/or `tenantId` plus object policies.
19. Can return org-B Reviews across the wrong edge. Filter target tenant and verify relationship/visibility policies along the path.
20. Aggregations can leak other tenants' tags/counts. Put the tenant predicate in `query.filter` covering both hits and aggregations.
21. Users can target base indexes or other tenants; index names must be backend-selected alongside proper authz/credentials/filters.
22. **Reject mismatched-scope cursors** or require starting from page 1, re-authorizing the tenant; tokens need tamper protection and query binding.
23. No. Return **allowlisted DTOs** exposing only public fields and verify nested visibility; raw `Document`s leak internal/PII data.
24. Do not reveal tenant/resource existence by default. Return `404` or errors per consistent policy, keeping debug details in protected audits.
25. Jobs with broad DB rights can dump all tenants; persist/verify authorization scopes and run tenant-scoped queries inside workers.
26. Threads/requests mix each other's scopes. Pass immutable `TenantScope` explicitly or propagate context properly without global mutable state.
27. Not yet. Context only transports values; tenants must be authenticated and authorized first.
28. Event B can overwrite A's search document; use deterministic composite keys `(tenant, course)` and revisions.
29. No. Search is an eventual projection; sensitive endpoints must check authoritative sources/current permissions or fail closed.
30. Inventory and purge **every copy**, manage event/backup retention, tombstones, reconciliation, audits, and prevent replay resurrection.
31. No. Design **separate admin capabilities/endpoints** with explicit scopes, least privilege, audits, and break-glass policies.
32. **Availability isolation** is missing: per-tenant quotas/concurrency, resource budgets, partitioning, and circuit breakers.
33. No. Fail closed, withhold the document, emit sanitized alerts/logs, and investigate the mismatch source; never log raw PII.
34. Choose a revocation policy: per-batch reauthorization, job grant TTLs, link/export expiration, output bounds, and source validation.
35. No. Hard-to-guess IDs cannot replace object-level authorization, especially since IDs can leak via logs, links, or events.
36. Not necessarily. Shared nodes need explicit policies; constrain paths and target resources to the tenant so traversals never step into another tenant's private data.
37. No. Counts/facets are also permissioned information and must be computed within authorized tenant/visibility scopes.
38. The job already read out-of-scope tenant data into memory/IO, causing leaks and excess load; filter in the **source query** to copy only org-A.
39. No. Cache misses fall back to the unscoped MongoDB query and can return another tenant's Course; both layers must enforce tenant boundaries.
40. Without colliding IDs or negative cases, repositories missing tenant predicates still pass. Test **two tenants sharing `resourceId`**, differing roles, caches/keys/facets/graphs, and denied assertions.

## Key Takeaways

**Tenant data isolation must be guaranteed from keys, through queries, to returned results.** In Java, authenticate principals, check memberships and action permissions before constructing a **trusted `TenantScope`**. In MongoDB, apply **tenant-scoped filters and compound indexes** across reads, writes, deletes, and aggregations; in Redis, enforce **tenant-scoped key namespaces and cache-value checks** without treating prefixes as ACLs; in Cassandra, design **partition/access keys** with tenant; in Neo4j, constrain **ownership paths and traversed nodes/relationships**; in search and CDC, use **tenant-aware document IDs, query filters, event keys, and revisions**. Before returning HTTP responses, verify scope/visibility and map to **allowlisted DTOs**, covering nested objects, counts, pagination, exports, and background jobs. Because caches/indexes can go stale, sensitive actions must verify **current permissions at the authoritative source**. Test using at least two tenants **sharing identical resource IDs**, focus on out-of-scope cases, and alert on every tenant mismatch instead of masking errors.
