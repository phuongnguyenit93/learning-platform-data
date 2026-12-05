# Path Results: Splitting Nodes and Relationships for Mapping

In Neo4j, a path is a sequence of nodes connected by relationships in a defined order. When a query returns an entire path, the result is no longer a single node but a structure composed of multiple nodes and multiple relationships. To turn this result into useful Java data, the application must understand how to split the two components and map them while preserving the order of the path.

Spring Data Neo4j (SDN) maps nodes and relationships into entities when the query result has a shape that matches the domain model. For queries that need to handle a path as an independent structure, `Neo4jClient` combined with the Neo4j Java Driver lets you read the `Path` value, iterate over its nodes and relationships, and convert them into a DTO or custom result model. This approach is especially useful for queries finding routes, dependency chains, connection flows, or multi-hop paths.

## 1. What Components Make Up a Path?

A path alternates between nodes and relationships:

```mermaid
flowchart LR
    A[Node A] -->|Relationship 1| B[Node B]
    B -->|Relationship 2| C[Node C]
    C -->|Relationship 3| D[Node D]
```

For a path with `n` relationships, the path has `n + 1` nodes. The order of nodes and relationships reflects the traversal order along the path. For example:

```cypher
MATCH path = (a:Station {code: 'SGN'})-[:CONNECTS*1..4]->(b:Station {code: 'DAD'})
RETURN path;
```

The `path` variable is a composite value. It contains the nodes and relationships traversed from station `SGN` to station `DAD`. When returning `path`, the application can read each node and each edge instead of receiving only the final node.

## 2. Distinguishing Path Results from Entity Results

Not every result containing nodes should be mapped to a single entity.

| Cypher Return Shape | Meaning | Usually Suitable Mapping Approach |
|---|---|---|
| `RETURN n` | One node | Corresponding `@Node` entity |
| `RETURN n, m` | Two separate nodes | Multiple entities or a projection as needed |
| `RETURN r` | One relationship | Relationship data or an appropriate DTO |
| `RETURN path` | A path containing multiple nodes and relationships | Read `Path` via the driver and split into a DTO or result structure |
| `RETURN nodes(path), relationships(path)` | Two lists of path components | Map each list in its corresponding order |

If the goal is to load a domain entity, let SDN map the node and required relationships according to entity metadata. If the goal is to return an entire route with ordered lists of nodes and edges, a path DTO usually expresses the intent more clearly. Do not force a multi-node path into a single entity, as doing so loses the path structure.

## 3. Modeling a Path Result with a DTO

Suppose the application manages stations and connecting routes. A `Station` node has `code` and `name`; a `CONNECTS` relationship has a `distanceKm` property.

The Java result can be represented by three types:

```java
import java.util.List;

public record StationView(String code, String name) {
}

public record ConnectionView(String type, double distanceKm) {
}

public record RouteView(
    List<StationView> stations,
    List<ConnectionView> connections
) {
}
```

`RouteView` keeps the list of nodes and the list of relationships separate. The element positions in the two lists correspond to each other: `connections[i]` connects `stations[i]` to `stations[i + 1]` in the order of the path. For a valid non-empty path, the number of stations equals the number of connections plus one.

This DTO only represents a query result. It does not have to be an SDN-managed entity or saved back into Neo4j.

## 4. Querying Paths with Cypher

The following query finds paths of one to four relationships between two stations:

```cypher
MATCH path = (origin:Station {code: $from})-[:CONNECTS*1..4]->(destination:Station {code: $to})
RETURN path;
```

Key points:

- `path = ...` assigns the entire path to the variable `path`.
- `*1..4` restricts path length from one to four relationships.
- The arrow `->` specifies the traversal direction of the relationship.
- `$from` and `$to` are value parameters bound from the application.
- Each result row can hold one path; the query can return multiple paths if multiple matching routes exist.

If you need to inspect the two components separately on the Cypher side, you can use:

```cypher
MATCH path = (origin:Station {code: $from})-[:CONNECTS*1..4]->(destination:Station {code: $to})
RETURN nodes(path) AS pathNodes,
       relationships(path) AS pathRelationships;
```

`nodes(path)` returns the list of nodes in path order; `relationships(path)` returns the list of relationships in the corresponding order. Do not independently `UNWIND` both lists and combine them without controlling row counts, because two `UNWIND` clauses can create a Cartesian product and duplicate data.

## 5. Splitting Nodes and Relationships with Neo4jClient

When Cypher returns `path`, `Neo4jClient` can read that value as the Neo4j Java Driver `Path` type. Then, iterate over `path.nodes()` and `path.relationships()` to map each component separately.

```java
import java.util.ArrayList;
import java.util.List;

import org.neo4j.driver.types.Node;
import org.neo4j.driver.types.Path;
import org.neo4j.driver.types.Relationship;
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Repository;

@Repository
public class RouteQueryRepository {

    private final Neo4jClient neo4jClient;

    public RouteQueryRepository(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    public List<RouteView> findRoutes(String from, String to) {
        return neo4jClient.query("""
                MATCH path = (origin:Station {code: $from})
                    -[:CONNECTS*1..4]->
                    (destination:Station {code: $to})
                RETURN path
                """)
            .bind(from).to("from")
            .bind(to).to("to")
            .fetchAs(RouteView.class)
            .mappedBy((typeSystem, record) -> {
                Path path = record.get("path").asPath();

                List<StationView> stations = new ArrayList<>();
                for (Node node : path.nodes()) {
                    stations.add(new StationView(
                        node.get("code").asString(),
                        node.get("name").asString()
                    ));
                }

                List<ConnectionView> connections = new ArrayList<>();
                for (Relationship relationship : path.relationships()) {
                    connections.add(new ConnectionView(
                        relationship.type(),
                        relationship.get("distanceKm").asDouble()
                    ));
                }

                return new RouteView(stations, connections);
            })
            .all();
    }
}
```

In this example:

1. `record.get("path").asPath()` reads the path value from the record.
2. `path.nodes()` provides the nodes in path order.
3. `path.relationships()` provides the relationships in path order.
4. Each node is converted into a `StationView`; each relationship into a `ConnectionView`.
5. `RouteView` packages the two lists into one complete result.

The query assumes `code`, `name`, and `distanceKm` exist on the corresponding nodes/relationships. If a property can be absent, check for null before calling `asString()` or `asDouble()`, then choose a nullable type or default value according to business rules. Do not arbitrarily default a meaningful metric like distance to `0` when the actual value is unknown.

## 6. Preserving Positional Correspondence Between Nodes and Relationships

When splitting a path, do not create two unordered sets. You must preserve both the order and adjacency between elements:

```text
stations:     [A, B, C, D]
connections:  [AB, BC, CD]
```

`connections[0]` connects `stations[0]` to `stations[1]`; `connections[1]` connects `stations[1]` to `stations[2]`, and so on. If you sort the two lists independently or deduplicate elements improperly, the result may no longer accurately represent the original path.

A path can visit the same node multiple times depending on the pattern and query rules. If you use `DISTINCT` or convert nodes into a `Set`, you can lose ordering or occurrence count information. Keep lists in path order when traversal order is part of the business logic.

## 7. Reading Relationship Direction Correctly

A path has a traversal order; relationships in Neo4j also have a stored direction. With a directed pattern such as `-[:CONNECTS]->`, the order of nodes and relationships in the path matches the pattern direction.

If a query uses an undirected relationship such as `-[:CONNECTS]-`, an edge can be traversed opposite to the stored direction of the relationship. When you need to represent the direction of travel, rely on the order of nodes in the path and understand the traversal direction rather than inferring business direction from `relationship.type()` alone.

When you need to know the stored direction of a relationship, the Neo4j Java Driver provides the relationship's endpoint information. Compare the endpoints with two consecutive nodes in the path to determine whether the edge is traversed along or against its stored direction. For route queries, the simplest approach is to write an explicitly directed pattern from the start.

## 8. When to Use SDN Entity Mapping

If a query needs to return a `Station` entity along with relationships modeled on the entity, let SDN map it according to the domain model. A custom repository query typically returns the node or the graph components required for mapping:

```java
import java.util.Optional;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface StationRepository extends Neo4jRepository<Station, Long> {

    @Query("""
        MATCH (station:Station {code: $code})
        RETURN station
        """)
    Optional<Station> findStationByCode(@Param("code") String code);
}
```

For a path composed of multiple nodes and relationships, returning `path` yields a composite value. If the goal is a DTO describing the route, process the path explicitly via `Neo4jClient` as in the example above. If the goal is mapping nodes into entities, design the query to return the required nodes and relationships in a shape SDN can map into the return type; avoid assuming that a `Path` object automatically turns into a domain entity.

## 9. Handling Multiple Paths and Repeated Nodes

A query can return multiple paths. Each record should be mapped into an independent `RouteView`. Do not merge all nodes from every record into one global list if the application needs to keep each route separate.

Different paths may share nodes or relationships. If you need to optimize the returned payload, you can construct a graph DTO with a list of unique nodes and a list of edges referencing nodes by a stable key. However, that structure still needs to preserve the sequence of each individual path. Only deduplicate when the use case truly calls for a shared graph model; for individual routes, sequential lists are usually simpler and more accurate.

Do not use the driver's internal element ID as a public business key. If you need to reference nodes across results or APIs, use a stable application identifier property such as `code` or a UUID protected by a uniqueness constraint.

## 10. Performance and Path Length Limits

Path queries can produce many results when a graph has high branching. A length bound like `*1..4` narrows the search space, but it does not guarantee a small number of paths. A densely connected graph can generate huge numbers of combinations even at low depth.

Key guidelines:

- Filter start and end nodes using indexed properties, such as `Station.code`.
- Bound path length according to business requirements; avoid unbounded path queries on large graphs.
- Return only the properties you use if full nodes/relationships are unnecessary.
- Avoid `UNWIND`ing multiple independent lists if doing so creates a Cartesian product.
- Use `EXPLAIN` or `PROFILE` to inspect row counts, operators, and execution cost.
- Consider returning a bounded result set or paginating using an appropriate query pattern.

## 11. Common Mistakes

| Mistake | Consequence | How to Handle |
|---|---|---|
| Treating a path as a single node | Loses intermediate nodes and edges | Read the path and extract `nodes()` and `relationships()` |
| Mapping a path to a single entity | Return type does not reflect the path structure | Use a path DTO or return entities suited to each node |
| Iterating two lists without preserving order | Edges can be mismatched with nodes | Keep lists in path order; node count equals edge count plus one |
| Independent `UNWIND nodes(path)` and `UNWIND relationships(path)` | Creates a Cartesian product and duplicates rows | Return the path directly or process both lists within the same record |
| Using `Set` to deduplicate nodes | Loses order and occurrence count in the path | Use `List` when path order matters |
| Unbounded path length queries | Path count explodes on branching graphs | Set bounds and analyze with `PROFILE` |
| Assuming entity mapping automatically normalizes paths | Results do not match custom requirements | Write explicit conversion steps in the mapper |

## 12. Self-Check

1. How many nodes does a path have if it contains four relationships?
2. What do `nodes(path)` and `relationships(path)` return, and in what order?
3. Why is `RETURN path` well suited for building a path DTO via `Neo4jClient`?
4. Why should you avoid `UNWIND`ing two independent lists of nodes and relationships in the same query without controlling row counts?
5. If a path visits a node more than once, why can converting the node list into a `Set` produce wrong results?
6. When should you use SDN entity mapping, and when should you manually map a path to a DTO?

By splitting a path into lists of nodes and relationships while preserving their order, an application can accurately represent the traversal structure. Choose entity mapping when the result is a domain entity; use `Neo4jClient` and a DTO when you need explicit control over every node, edge, and traversal order.
