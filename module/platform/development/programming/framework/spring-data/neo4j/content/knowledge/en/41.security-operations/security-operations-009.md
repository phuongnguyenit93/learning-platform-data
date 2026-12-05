# Protecting Graph Endpoints from Deep Queries and Oversized Payloads

Graph-returning endpoints can generate heavy load even from a tiny initial request. A client only needs to send a single node ID and request expansion across multiple relationship hops; if each node has many neighbors, the number of traversed nodes grows rapidly with depth. This can exhaust database CPU and memory, inflate Bolt network traffic, force SDN to hydrate large object graphs, and produce oversized HTTP responses.

When building APIs on Spring Data Neo4j (SDN), you must simultaneously control **request inputs**, **Cypher traversal scope**, **returned node/relationship counts**, **access rights across every branch of the graph**, and **execution time**. Do not merely cap element counts in Java after the database has already traversed an unbounded graph.

## 1. Why Are Graph Endpoints Easily Overloaded?

Suppose each node has an average of 20 outgoing relationships. If an endpoint expands 4 hops, the number of nodes inspected can theoretically grow exponentially:

```text
Depth 0:       1 node
Depth 1:      20 nodes
Depth 2:     400 nodes
Depth 3:   8,000 nodes
Depth 4: 160,000 nodes
```

This is only an illustrative model, since real graphs have overlapping nodes, cycles, and uneven degree distributions. Nevertheless, it demonstrates how an unbounded `depth` parameter can cause one request to trigger massive work.

Common sources of risk:

- Unbounded variable-length paths, such as `[:KNOWS*]`.
- Returning the full entity graph when the UI needs only a few properties.
- Letting clients freely pick relationship types, labels, sort fields, or Cypher fragments.
- Missing limits on page size, path count, or node count in the response.
- Checking permissions only on the root node while skipping intermediate and target nodes.
- Allowing many heavy graph requests to run concurrently without rate limits or timeouts.

## 2. Setting a Per-Request Budget

Before writing queries, define the maximum budget an endpoint may consume. The examples below use illustrative limits; adjust them to your graph size, SLA, and real system load.

| Item | Illustrative Limit | Purpose |
|---|---:|---|
| Traversal depth | 0–3 | Bounds the number of relationship hops |
| Returned paths | 1–32 | Bounds how many paths are returned |
| Maximum nodes in response | 97 | 1 root + at most 32 paths × 3 hops |
| Maximum relationships | 96 | At most 32 paths × 3 relationships |
| Transaction duration | 3 seconds | Cuts off operations exceeding the time budget |
| Page size for root listings | 1–100 | Prevents loading unbounded lists |

The budget must be enforced across layers. Controllers validate parameters, Cypher bounds traversal, services cap response structure, and transaction timeouts plus rate limiting protect resources under concurrent load.

## 3. Never Let Clients Choose the Maximum Limit

Clients may request a smaller depth than the system limit, but must never be allowed to raise the ceiling. A simple approach is defining shared constants:

```java
public final class GraphLimits {

    public static final int MAX_DEPTH = 3;
    public static final int MAX_PATHS = 32;
    public static final int MAX_NODES = 1 + MAX_PATHS * MAX_DEPTH;
    public static final int MAX_EDGES = MAX_PATHS * MAX_DEPTH;

    private GraphLimits() {
    }
}
```

These values serve as hard API limits. If they need to vary by environment, bind them via `@ConfigurationProperties`, while still validating configured values at startup so overly large ceilings are not accidentally permitted.

Never accept an arbitrary `maxDepth` parameter and pass it straight into a query. The API should accept only values within a server-approved range.

## 4. Validating Parameters Right at the Controller

Spring MVC can use Jakarta Bean Validation to reject invalid requests before invoking the service. Example endpoint accepting ID, depth, and max paths:

```java
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;

import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/people")
@Validated
public class PersonGraphController {

    private final PersonGraphService graphService;
    private final CurrentTenant currentTenant;

    public PersonGraphController(
            PersonGraphService graphService,
            CurrentTenant currentTenant) {
        this.graphService = graphService;
        this.currentTenant = currentTenant;
    }

    @GetMapping("/{personId}/graph")
    public GraphResponse graph(
            @PathVariable @NotBlank String personId,
            @RequestParam(defaultValue = "2")
            @Min(0) @Max(GraphLimits.MAX_DEPTH) int depth,
            @RequestParam(defaultValue = "20")
            @Min(1) @Max(GraphLimits.MAX_PATHS) int maxPaths) {

        String tenantId = currentTenant.requireTenantId();
        return graphService.loadGraph(personId, tenantId, depth, maxPaths);
    }
}
```

`CurrentTenant` is an application-defined abstraction that resolves the tenant from the authenticated principal. Never read the tenant from a client-supplied query parameter, since a client could alter it to probe another tenant's graph.

The application needs the Bean Validation dependency and method validation configured for your Spring version. When parameters violate `@Min` or `@Max`, return `400 Bad Request` with a concise message without hitting the database. Do not silently clamp invalid inputs down to the max limit; returning an error informs clients of the API contract.

## 5. Returning DTOs Instead of Serializing Entity Graphs Directly

Do not return SDN entities directly from graph endpoints when clients need only a specific read model. Entities can carry unrelated relationships, reference cycles, and internal properties.

Define compact response DTOs:

Each record below resides in its own Java file (`GraphNode.java`, `GraphEdge.java`, and `GraphResponse.java`):

```java
import java.util.List;

public record GraphNode(String id, String name) {}

public record GraphEdge(String source, String target, String type) {}

public record GraphResponse(
    String rootId,
    int requestedDepth,
    List<GraphNode> nodes,
    List<GraphEdge> edges,
    boolean truncated
) {}
```

DTOs allow the endpoint to expose precisely the permitted fields. Do not include password hashes, tokens, internal flags, tenant metadata, or sensitive properties in node projections simply because they exist on the entity.

If the client needs only a few fields, select projections or scalar properties in Cypher. Avoid `RETURN p` and serializing the full object graph for a screen that only displays `personId` and `name`.

## 6. Bounding Traversal Directly in Cypher

Suppose the graph has `Person` nodes and `KNOWS` relationships. An unbounded query like:

```cypher
MATCH p = (root:Person {personId: $personId})-[:KNOWS*]-(target:Person)
RETURN p
```

can traverse arbitrarily deep. Place a fixed upper bound in the pattern and use a validated parameter to request a depth less than or equal to that bound:

```cypher
MATCH (root:Person {personId: $personId, tenantId: $tenantId})
MATCH p = (root)-[:KNOWS*1..3]-(target:Person)
WHERE length(p) <= $depth
  AND all(n IN nodes(p) WHERE n.tenantId = $tenantId)
WITH p, target
ORDER BY length(p), target.personId
LIMIT $pathLimit
RETURN [n IN nodes(p) | {id: n.personId, name: n.name}] AS nodes,
       [r IN relationships(p) | {
           source: startNode(r).personId,
           target: endNode(r).personId,
           type: type(r)
       }] AS edges,
       length(p) AS hops;
```

In this query:

1. `*1..3` sets a hard traversal ceiling in the database independent of the client.
2. `$depth` only narrows the hard ceiling, e.g., when the client asks for 1 or 2 hops.
3. `all(n IN nodes(p) ...)` checks the tenant on every node in the path, including intermediate nodes.
4. `LIMIT $pathLimit` caps how many paths are returned.
5. Map projections in `RETURN` extract only the IDs, names, and edge metadata needed for the response.

`depth = 0` means returning only the root node; the service still includes the root in the response even if the 1-to-3-hop path query returns no rows. Here, `LIMIT` caps path count rather than unique node count. The service deduplicates nodes and edges when merging paths.

Note: `LIMIT` does not replace a depth bound. A query may still explore many candidate paths before collecting enough results. Combine shallow depth, fixed relationship types, tenant predicates, indexes for root lookup, timeouts, and query plan inspection.

## 7. Mapping Cypher Results with `Neo4jClient`

Create an internal DTO for each returned path row:

```java
import java.util.List;

public record GraphPathRow(
    List<GraphNode> nodes,
    List<GraphEdge> edges,
    int hops
) {}
```

The DAO uses `Neo4jClient` to bind parameters and map records:

```java
import java.util.List;

import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Repository;

@Repository
public class PersonGraphDao {

    private final Neo4jClient neo4jClient;

    public PersonGraphDao(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    public List<GraphPathRow> findPaths(
            String personId,
            String tenantId,
            int depth,
            int pathLimit) {

        return neo4jClient.query("""
            MATCH (root:Person {personId: $personId, tenantId: $tenantId})
            MATCH p = (root)-[:KNOWS*1..3]-(target:Person)
            WHERE length(p) <= $depth
              AND all(n IN nodes(p) WHERE n.tenantId = $tenantId)
            WITH p, target
            ORDER BY length(p), target.personId
            LIMIT $pathLimit
            RETURN [n IN nodes(p) | {id: n.personId, name: n.name}] AS nodes,
                   [r IN relationships(p) | {
                       source: startNode(r).personId,
                       target: endNode(r).personId,
                       type: type(r)
                   }] AS edges,
                   length(p) AS hops
            """)
            .bind(personId).to("personId")
            .bind(tenantId).to("tenantId")
            .bind(depth).to("depth")
            .bind(pathLimit).to("pathLimit")
            .fetchAs(GraphPathRow.class)
            .mappedBy((typeSystem, record) -> new GraphPathRow(
                record.get("nodes").asList(node -> new GraphNode(
                    node.get("id").asString(),
                    node.get("name").isNull()
                        ? null
                        : node.get("name").asString()
                )),
                record.get("edges").asList(edge -> new GraphEdge(
                    edge.get("source").asString(),
                    edge.get("target").asString(),
                    edge.get("type").asString()
                )),
                record.get("hops").asInt()
            ))
            .all()
            .stream()
            .toList();
    }
}
```

The `Person` label and `KNOWS` relationship type are fixed in the query. Only data values such as IDs, tenant, depth, and limit are bound as parameters. Never concatenate client-submitted labels, relationship types, or Cypher fragments into the query.

## 8. Merging Paths and Applying Response Limits

A node may appear in multiple paths. Use ID-keyed maps to deduplicate and enforce limits on returned nodes and edges.

Root repository:

```java
import java.util.Optional;

import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonRepository extends Neo4jRepository<Person, String> {
    Optional<Person> findByPersonIdAndTenantId(String personId, String tenantId);
}
```

Minimal entity used for the root verification step:

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    private String personId;

    private String tenantId;
    private String name;

    protected Person() {
    }

    public String getPersonId() {
        return personId;
    }

    public String getName() {
        return name;
    }
}
```

The service returns only a root belonging to the current tenant, retrieves at most `maxPaths` paths, and merges nodes/edges:

```java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PersonGraphService {

    private final PersonRepository personRepository;
    private final PersonGraphDao graphDao;

    public PersonGraphService(
            PersonRepository personRepository,
            PersonGraphDao graphDao) {
        this.personRepository = personRepository;
        this.graphDao = graphDao;
    }

    @Transactional(readOnly = true, timeout = 3)
    public GraphResponse loadGraph(
            String personId,
            String tenantId,
            int depth,
            int maxPaths) {

        if (depth < 0 || depth > GraphLimits.MAX_DEPTH
                || maxPaths < 1 || maxPaths > GraphLimits.MAX_PATHS) {
            throw new InvalidGraphRequestException("Invalid graph limits");
        }

        Person root = personRepository
            .findByPersonIdAndTenantId(personId, tenantId)
            .orElseThrow(() -> new PersonNotFoundException(personId));

        List<GraphPathRow> rows = graphDao.findPaths(
            personId, tenantId, depth, maxPaths + 1
        );

        boolean truncated = rows.size() > maxPaths;
        Map<String, GraphNode> nodes = new LinkedHashMap<>();
        Map<String, GraphEdge> edges = new LinkedHashMap<>();

        nodes.put(root.getPersonId(),
            new GraphNode(root.getPersonId(), root.getName()));

        for (GraphPathRow row : rows.stream().limit(maxPaths).toList()) {
            for (GraphNode node : row.nodes()) {
                nodes.putIfAbsent(node.id(), node);
            }
            for (GraphEdge edge : row.edges()) {
                String key = edge.source() + "|" + edge.type() + "|" + edge.target();
                edges.putIfAbsent(key, edge);
            }
        }

        return new GraphResponse(
            root.getPersonId(),
            depth,
            List.copyOf(nodes.values()),
            List.copyOf(edges.values()),
            truncated
        );
    }
}
```

Since `depth <= 3` and `maxPaths <= 32`, the theoretical maximum unique nodes is `1 + 32 × 3 = 97`; maximum edges is `32 × 3 = 96`. The query fetches one extra path (`maxPaths + 1`) to detect whether additional results were truncated, while the service includes at most `maxPaths` paths in the response.

`timeout = 3` is a transaction timeout in seconds in Spring's transaction configuration. Confirm that your transaction manager/driver honors the timeout as expected; still enforce time limits at the driver/server or gateway. Timeouts do not replace depth and response size limits.

`PersonNotFoundException` and `CurrentTenant` are application-defined business components. Returning the same not-found result for a nonexistent root and a root belonging to another tenant avoids leaking the existence of another tenant's data.

## 9. Protecting Every Node Along the Path, Not Just the Root

Checking permissions on the root is not enough. A path can start at a node the user is allowed to see yet traverse an intermediate or target node belonging to another tenant.

The example query uses:

```cypher
AND all(n IN nodes(p) WHERE n.tenantId = $tenantId)
```

This predicate requires every node in the path to share the same tenant. For richer authorization models, you may also need to check:

- Each node's tenant or organization.
- Relationship access permissions, if relationships carry their own ACL or status.
- Whether nodes are hidden, soft-deleted, or unpublished.
- Whether the user is authorized to view sensitive data classes along each branch.

Never load the graph first and filter forbidden nodes in Java when the database can enforce the predicate inside the query. Filtering after loading can leak data via logs, caches, metrics, or processing costs, and produces inconsistent graph responses.

## 10. Restricting Returned Relationship Types and Properties

Do not allow clients to freely pass relationship type or label names into patterns. If the API supports multiple traversal modes, use a server-side allowlist:

```java
public enum GraphView {
    FRIENDS,
    TEAMMATES,
    FOLLOWERS
}
```

Each `GraphView` maps to a vetted fixed query or fixed query branch. Never concatenate `request.getRelationshipType()` into Cypher.

Similarly, return only properties needed by the use case. For instance, node responses contain only `id` and `name`; do not return full `properties(n)` if the graph contains emails, phone numbers, access tokens, or internal metadata.

## 11. Limiting Page Size on Graph Root Listing Endpoints

Endpoints listing multiple root nodes must also cap page size. Never accept an arbitrary `size` or call `findAll()` on large datasets.

Example using `Pageable` with a maximum bound:

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

public class GraphPagePolicy {

    public PageRequest safePageRequest(int page, int size) {
        if (page < 0 || size < 1 || size > 100) {
            throw new InvalidGraphRequestException("Invalid page or size");
        }

        return PageRequest.of(
            page,
            size,
            Sort.by(Sort.Direction.ASC, "personId")
        );
    }
}
```

Allow sorting only by allowlisted fields. Never pass arbitrary client property names into `Sort.by` if those properties are not part of the API contract. For very large lists, consider keyset scrolling instead of deep page numbers.

## 12. Do Not Use Legacy Neo4j-OGM `@Depth` to Protect Modern SDN

Legacy Neo4j-OGM examples may use `@Depth` or session depth parameters to limit graph mapping. Modern Spring Data Neo4j uses entity mapping, aggregate boundaries, projections, and custom Cypher; do not copy OGM's `@Depth` annotation into SDN applications.

In particular, capping mapping in Java does not replace bounding traversal in Cypher. If a query traverses millions of paths and the mapper keeps only a few nodes, the database still pays the full cost of finding and processing those paths.

## 13. Using Projections for Endpoints Needing a Single View

If an endpoint needs only a few properties and a specific relationship, define a projection instead of loading the full aggregate:

```java
public interface PersonCard {
    String getPersonId();
    String getName();

    TeamCard getTeam();

    interface TeamCard {
        String getTeamId();
        String getName();
    }
}
```

The repository can return the projection:

```java
import java.util.List;

List<PersonCard> findByTenantId(String tenantId);
```

This is an additional method on the `PersonRepository` declared in section 8, not a second repository with the same name.

Projections bound the properties and relationships SDN hydrates to match the read contract. They fit screens or APIs with fixed structure. For variable graph traversals parameterized by depth and fan-out, custom Cypher is usually easier to bound explicitly.

## 14. Limiting Query Complexity in GraphQL Endpoints

When returning graphs over GraphQL, in addition to database-level depth bounds, you must bound the depth and complexity of the GraphQL selection set itself.

For example, a client can request:

```graphql
query {
  person(id: "P-100") {
    friends(first: 100) {
      friends(first: 100) {
        friends(first: 100) {
          id
          name
        }
      }
    }
  }
}
```

Even when each resolver supports pagination, multiple levels of nested fields can trigger massive query fan-out. GraphQL endpoints should enforce:

- Maximum query depth.
- Query complexity/cost limits weighted by collection fields.
- Maximum page size on every connection/list field.
- Resolver batching or DataLoader to prevent N+1 queries.
- Timeouts, rate limits, and concurrency caps.
- Authorization inside every resolver and database query, not only the root resolver.

GraphQL libraries provide their own instrumentation/validation mechanisms; exact configuration depends on the library version. Whether using REST or GraphQL, traversal bounds and authorization in Cypher must still be enforced.

## 15. Timeouts and Query Cancellation

A depth-bounded request can still take a long time if a root node has very high degree or an inefficient query plan is chosen. Layer multiple time safeguards:

1. Transaction timeout in the Spring transaction definition.
2. Driver or server transaction/query timeout where supported by the deployment configuration.
3. HTTP request timeout at the reverse proxy or API gateway.
4. Cancellation when the client disconnects, if your web stack and driver propagate cancellation to the database operation.

Do not set overly long timeouts just to hide errors. A graph endpoint should have a clear SLA and return an appropriate timeout error when exceeding its budget. For heavy queries, inspect `EXPLAIN` and `PROFILE` to fix the root cause instead of merely raising timeouts.

## 16. Rate Limiting and Concurrency Limits

Per-request limits are insufficient if one client can fire hundreds of graph requests simultaneously. Apply rate limits by user, API key, or tenant at the gateway or application layer.

Illustrative policy:

| Request Type | Example Policy |
|---|---|
| Graph depth 0–1 | Higher quota |
| Graph depth 2–3 | Lower quota or higher cost weight |
| Request with large `maxPaths` | Adds extra weight to request cost |
| Tenant exceeding concurrency limit | Return `429 Too Many Requests` or `503` per policy |
| Repeated requests with identical parameters | Caching allowed if data and access rules permit |

Do not assign the same quota to a single-node lookup and a three-hop graph expansion. You can compute a simple cost from `depth`, `maxPaths`, and page size, then feed that cost into the rate limiter.

## 17. Conditional Caching of Graph Responses

Caching reduces load for infrequently changing graphs, provided access rights are part of the cache key. If cached solely by `personId`, a user in tenant A could receive tenant B's cached response.

Cache keys should include every factor affecting the output, such as:

- Tenant and authorization scope.
- Root ID.
- Graph view/relationship allowlist.
- Depth and `maxPaths`/page size.
- Data version or cache invalidation token.

Do not cache responses containing sensitive personal data in shared caches without an explicit policy. When nodes or relationships change, use proper invalidation or a short TTL matching acceptable staleness.

## 18. Indexes and Query Plans for Root Lookup

Graph traversals normally start from a root node. Ensure the root lookup condition uses an ID or property backed by an appropriate index or constraint.

Example constraint for `personId`:

```cypher
CREATE CONSTRAINT person_id_unique IF NOT EXISTS
FOR (p:Person)
REQUIRE p.personId IS UNIQUE;
```

Constraints speed up root lookup by `personId` and enforce uniqueness. If tenant lookup is another frequent predicate, evaluate an appropriate index based on real queries; avoid creating indexes indiscriminately on every property.

Run `PROFILE` on production-like data to check:

- Whether root lookup uses an index/constraint seek.
- Intermediate row counts after each relationship expansion.
- DB hits and elapsed time per operator.
- Whether the query produces Cartesian products or redundant path traversals.
- At which stage of the execution plan `LIMIT` is applied.

In Cypher, `LIMIT` caps output rows—it does not guarantee upstream operators only process that many items. Inspect plans and control fan-out via patterns, filters, and query design.

## 19. Testing Limits and Access Controls

Integration tests should verify that endpoints reject out-of-bounds requests and never return data outside authorized scopes.

Cases to test:

1. `depth = 0` returns only the root node.
2. `depth = 1` does not return second-hop nodes.
3. `depth` greater than `MAX_DEPTH` is rejected before querying.
4. `maxPaths` greater than `MAX_PATHS` is rejected.
5. A root with many paths does not cause the response to exceed configured node/edge limits.
6. Paths traversing nodes belonging to another tenant do not appear in the response.
7. A root ID belonging to another tenant returns not-found or a response that does not reveal existence.
8. Sensitive properties never appear in DTO/JSON output.
9. Request timeouts and rate limits behave according to the API contract.
10. Query plans on large data do not generate intermediate row counts exceeding operational budgets.
11. Overly deep or complex GraphQL selection sets are rejected before resolvers run.
12. Caches never serve data across tenants or differing authorization scopes.

Do not check status codes alone. Inspect returned node, edge, and property counts, and verify query logs to confirm the database itself was bounded.

## 20. Common Mistakes

| Symptom | Possible Cause | Fix |
|---|---|---|
| Small request causes a very slow query | Unbounded variable-length path or high fan-out | Set hard depth bounds, relationship allowlists, and timeouts. |
| Oversized JSON response | Returning full entity graphs or unbounded page sizes | Use DTOs/projections, bound nodes/edges and page size. |
| Client sends `depth=1000` | Missing controller parameter validation | Enforce `@Min`/`@Max` and hard upper bounds in Cypher. |
| Foreign tenant nodes appear in graph | Permissions checked only at the root | Enforce tenant/ACL checks on every node and relationship in the path. |
| Query burns CPU despite `LIMIT` | Database explores many candidate paths before limiting | Reduce depth/fan-out, filter early, and inspect `PROFILE`. |
| Arbitrary relationship types can be passed | Concatenating request strings into Cypher | Use enums/allowlists and fixed queries. |
| Concurrent graph requests stall the DB | Only per-request bounds, no aggregate quota | Add per-user/tenant rate limits and concurrency caps. |
| Cache returns wrong tenant's data | Cache key omits tenant or authorization scope | Include tenant/scope and graph parameters in the cache key. |
| Using `@Depth` without bounding the query | Confusing legacy Neo4j-OGM APIs with modern SDN | Use projections, aggregate boundaries, and Cypher bounded traversal. |

## 21. Workflow for Securing Graph Endpoints

1. Define the graph view and properties returned for each endpoint.
2. Set hard limits for depth, paths, nodes, edges, and page size.
3. Validate parameters at the controller before calling the service.
4. Obtain tenant/authorization scope from the authenticated principal, never from the client.
5. Restrict relationship types, labels, and filters via allowlists.
6. Use Cypher with fixed upper bounds, per-node path authorization filters, and path `LIMIT`.
7. Map to compact DTOs; deduplicate nodes/edges and verify responses stay within budget.
8. Configure appropriate transaction/query timeouts and HTTP timeouts.
9. Enforce per-user or per-tenant rate limits and concurrency caps.
10. Verify indexes and execution plans using `PROFILE` on sufficiently large datasets.
11. If using GraphQL, add query depth/complexity limits and pagination on every list field.
12. Test boundaries, tenant isolation, response sizes, timeouts, rate limits, and cache isolation.

## 22. Key Takeaways

Graph-returning endpoints must bound data from request intake through query execution and response assembly. Validate depth and page size, enforce fixed upper bounds in Cypher, cap path and node/edge counts, use DTOs/projections to return only required properties, and verify access permissions on every node along the path. Never allow clients to supply labels, relationship types, or Cypher fragments.

`LIMIT` only caps returned results and does not guarantee cheap upstream traversal; combine shallow depth, controlled fan-out, root indexes, timeouts, and `PROFILE`. Rate limits, concurrency caps, and tenant-scoped cache keys protect the system against heavy concurrent traffic. If using GraphQL, add query depth/complexity limits at the GraphQL layer as well. Together, these controls keep responses small, prevent unauthorized graph exposure, and sustain stable performance as data grows.

## References

- [Spring Data Neo4j – Projections](https://docs.spring.io/spring-data/neo4j/reference/projections/sdn-projections.html)
- [Spring Data Neo4j – Custom Queries](https://docs.spring.io/spring-data/neo4j/reference/appendix/custom-queries.html)
- [Neo4j Cypher Manual – Variable-length patterns](https://neo4j.com/docs/cypher-manual/current/patterns/variable-length-patterns/)
- [Neo4j Cypher Manual – PROFILE and EXPLAIN](https://neo4j.com/docs/cypher-manual/current/planning-and-tuning/execution-plans/)
- [Spring Framework – Validation](https://docs.spring.io/spring-framework/reference/core/validation/beanvalidation.html)
