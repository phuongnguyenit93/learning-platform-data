# Recognizing Full Scans, Excessive Traversal Depth, and Cartesian Products

Graph query performance depends heavily on how Neo4j locates starting nodes, expands relationships, and combines patterns. A query can be slow even when it returns only a few rows because the database scanned millions of nodes, traversed a huge region of the graph, or generated an enormous number of intermediate combinations before filtering the final results.

In Spring Data Neo4j (SDN), these queries can originate from derived queries, @Query, Cypher-DSL, or Neo4jClient. SDN maps and executes Cypher; choosing access paths and execution operators is handled by Neo4j's Cypher planner. Therefore, inspect the execution plan of the exact Cypher statement executed with representative data and parameters.

This lesson focuses on three common warning signs: full scans, traversals with too many hops or branches, and Cartesian products across disconnected patterns. The goal is to find the right root cause, fix the query while preserving business semantics, and re-measure effectiveness.

## 1. Three Common Sources of Overhead

A graph query usually consists of three parts:

1. Finding starting nodes or relationships.
2. Expanding across relationships to retrieve the relevant subgraph.
3. Combining, filtering, sorting, and returning results.

The three issues in this lesson typically appear in these parts:

| Symptom | What Happens | Consequence |
| --- | --- | --- |
| Full scan | Neo4j inspects all nodes or all nodes with a label to find matching data | High DB Hits and latency on large datasets |
| Overly broad traversal | The query expands across many relationships, hops, or branches | Path count and intermediate nodes grow rapidly |
| Cartesian product | Two independent pattern sets are combined into every possible pair | Intermediate row count equals the product of both set sizes |

A query returning 10 rows does not mean it only processed 10 items. Inspect row counts and DB Hits at each operator in the execution plan, not just the final result count.

## 2. Reading Execution Plans with EXPLAIN and PROFILE

EXPLAIN asks Neo4j to build an execution plan without running the query. It is useful to see whether the planner intends to use a scan, index seek, traversal, or join strategy.

PROFILE executes the query and returns per-operator metrics. Use PROFILE on read queries over representative data to inspect actual row counts, DB Hits, timing, and page cache info. For write queries, PROFILE can mutate data; only run it in test environments or on safe data.

Example:

~~~cypher
EXPLAIN
MATCH (person:Person)
WHERE person.email = $email
RETURN person
~~~

~~~cypher
PROFILE
MATCH (person:Person)
WHERE person.email = $email
RETURN person
~~~

When reading a plan, pay attention to these metrics:

| Metric | How to Understand It |
| --- | --- |
| Operator | The operation chosen by the planner, such as scan, seek, expand, sort, or CartesianProduct |
| Estimated Rows | Number of rows the planner estimates the operator will emit |
| Rows | Actual number of rows emitted by the operator during PROFILE |
| DB Hits | Number of times the operator accesses storage engine data structures; this is not the number of disk reads |
| Page Cache Hits/Misses | Page cache access metrics if provided by the version and plan display |
| Time | Execution time recorded for the operator or query |
| Memory | Memory used by the operator if displayed by the plan |

Plans are usually displayed as a tree. Trace from the input operators at the bottom up to the result operator at the top. An operator emitting a huge number of Rows can force every operator above it to process much larger data volumes.

High DB Hits are a signal to investigate, but do not by themselves prove high disk I/O. Likewise, an operator producing many Rows may be appropriate if the application truly requires all of those results. Compare metrics against the query's intent.

Operator names can vary across Neo4j versions and planner strategies. The names in this lesson are common operators, not a fixed list for every version.

## 3. Recognizing Full Scans

A full scan occurs when Neo4j must inspect a large set of nodes to find matching ones. In a plan, operators to watch for include:

| Operator | Meaning |
| --- | --- |
| AllNodesScan | Scans every node in the database |
| NodeByLabelScan | Scans nodes carrying a specific label |
| NodeIndexScan | Traverses index entries instead of seeking to a selective range |
| NodeIndexSeek | Uses an index to locate entries matching a predicate |

NodeByLabelScan is not identical to AllNodesScan: it restricts the scan to one label, though it can still be expensive if that label holds most of the graph. NodeIndexScan is also not synonymous with a selective lookup; this operator may read many index entries. NodeIndexSeek usually indicates the planner could target entries via a suitable predicate.

### 3.1. Queries Without a Selective Anchor

Example: finding a Person by email:

~~~cypher
MATCH (person:Person)
WHERE person.email = $email
RETURN person
~~~

Without a suitable index on Person.email, the plan may use NodeByLabelScan followed by Filter. If the Person label has millions of nodes, the database must check many nodes even though only one person matches.

Create an appropriate range index:

~~~cypher
CREATE RANGE INDEX person_email IF NOT EXISTS
FOR (person:Person)
ON (person.email)
~~~

Once the index is ONLINE, re-run PROFILE with the same parameter. The planner can use NodeIndexSeek to locate Person by email.

If email must be unique, choose a uniqueness constraint from the start instead of the standalone index in the example above:

~~~cypher
CREATE CONSTRAINT person_email_unique IF NOT EXISTS
FOR (person:Person)
REQUIRE person.email IS UNIQUE
~~~

A constraint enforces uniqueness and is backed by an index managed by Neo4j. Do not create a redundant index for the same purpose if a constraint already provides the needed index.

### 3.2. Missing Labels or Predicates That Cannot Leverage an Index

The following query searches all nodes with an email property without restricting the label:

~~~cypher
MATCH (node)
WHERE node.email = $email
RETURN node
~~~

If the domain only stores emails on Person nodes, adding the label narrows the scope:

~~~cypher
MATCH (person:Person)
WHERE person.email = $email
RETURN person
~~~

An expression applying a function to a property can also prevent the planner from using a standard index as expected:

~~~cypher
MATCH (person:Person)
WHERE toLower(person.email) = toLower($email)
RETURN person
~~~

If the application needs case-insensitive comparison, consider normalizing email on write and normalizing the parameter before querying, then comparing the property directly with the parameter. Only do so if the normalization rule fits the domain and existing data has been backfilled.

Do not omit labels or predicates just to make a query shorter. Labels, property predicates, and indexes work together to help the planner identify a good starting point.

### 3.3. A Full Scan Is Not Always a Bug

Scanning can be reasonable when the dataset is small, the query needs most of the nodes, the predicate has low selectivity, or the cost of seeking plus reading results exceeds scanning. A reporting query that reads all Person nodes may not improve simply by adding an index.

Do not aim to eliminate every scan. The goal is to avoid unnecessary large scans in queries that could start from a more selective subset.

## 4. Recognizing Traversals with Too Many Hops

Graph traversal starts at nodes and follows relationships. A traversal can become expensive when:

- Crossing too many relationship hops.
- Using overly broad relationship types or omitting direction.
- Starting from a large set of nodes rather than a selective anchor node.
- Encountering high degree, where one node connects to very many others.
- Using variable-length paths with deep or unbounded limits.
- Retaining many intermediate paths when business logic only needs target nodes or a yes/no answer.

Common operators in the plan include Expand(All), VarLengthExpand(All), Expand(Into), or version-specific variants. Inspect Rows and DB Hits after each expansion step to see where the graph explodes.

### 4.1. Overly Broad Variable-Length Traversal

Example: finding everyone reachable from a Person via KNOWS relationships:

~~~cypher
MATCH (start:Person {businessId: $personId})
MATCH path = (start)-[:KNOWS*1..8]->(target:Person)
RETURN path
~~~

If each person averages dozens of KNOWS relationships, the number of branches can explode with depth. This is combinatorial growth across hops and degree, not merely linear cost with path length.

If the use case only needs people within at most three hops, bound the depth properly:

~~~cypher
MATCH (start:Person {businessId: $personId})
MATCH (start)-[:KNOWS*1..3]->(target:Person)
RETURN DISTINCT target
~~~

Depth limits must come from business rules. Do not arbitrarily shrink the bound if the application genuinely needs longer paths.

If you only need to check whether a path exists, use EXISTS instead of returning all paths:

~~~cypher
MATCH (start:Person {businessId: $personId})
RETURN EXISTS {
    MATCH (start)-[:KNOWS*1..3]->(:Person {businessId: $targetId})
} AS connected
~~~

This clearly expresses an existence check and avoids sending full paths to the client.

### 4.2. Specifying Relationship Type and Direction

A pattern without an explicit relationship type or direction can traverse far more edges than the business logic needs:

~~~cypher
MATCH (start:Person {businessId: $personId})-[relationship*1..3]-(target)
RETURN target
~~~

If the business rule only follows referrals from referrer to referee, specify both relationship type and direction:

~~~cypher
MATCH (start:Person {businessId: $personId})
      -[:REFERRED_TO*1..3]->
      (target:Person)
RETURN DISTINCT target
~~~

Specifying type and direction narrows the set of traversable edges. Only apply a direction if the data model genuinely carries directional semantics; never alter direction just for speed at the cost of wrong results.

### 4.3. Starting from a Selective Node

If a query starts with all Person nodes before filtering deep into the graph, the number of nodes expanded can be huge.

For example, start from a node identified by an indexed business key:

~~~cypher
MATCH (start:Person {
    tenantId: $tenantId,
    businessId: $personId
})
MATCH (start)-[:MEMBER_OF]->(team:Team)
WHERE team.status = "ACTIVE"
RETURN team
~~~

An index on the combination of tenantId and businessId helps locate the starting point in a shared database. The query then expands only from that node.

If a query must start from multiple nodes, measure the input node count and consider filtering them prior to traversal. Reducing starting nodes is often more effective than trimming a single step near the end of the graph.

### 4.4. Avoid Materializing Paths When Only Nodes or a Boolean Are Needed

If a query returns paths:

~~~cypher
MATCH path = (start:Person {businessId: $personId})
             -[:KNOWS*1..4]->
             (target:Person)
RETURN path
~~~

Neo4j must retain path metadata to return it. If the application only needs the list of target nodes, return target nodes and deduplicate if semantics require it:

~~~cypher
MATCH (start:Person {businessId: $personId})
      -[:KNOWS*1..4]->
      (target:Person)
RETURN DISTINCT target
~~~

DISTINCT incurs deduplication cost and may require memory. Only use it when business logic wants each target once; if path counts or connection counts are required results, do not deduplicate them away.

## 5. Understanding Traversal Growth

Suppose a node has on average b matching relationships per step. Up to depth d, the branch count can grow roughly like b + b² + ... + bᵈ in a simple tree case. This is only an intuitive estimation model; real graphs have uneven degrees, cycles, uniqueness rules, and filtering predicates.

For example, if each node averages 8 matching edges, expanding 4 hops can examine thousands of candidate paths from a single starting node. A few supernodes with unusually high degree can also account for most of the cost.

Measure:

- Number of starting nodes before traversal.
- Number of relationships expanded.
- Rows after each Expand or VarLengthExpand.
- Final target count.
- Intermediate paths if the query returns paths.
- DB Hits and time of expansion operators.

Do not look at depth alone. A three-hop traversal through a node with tens of thousands of edges can be far costlier than a six-hop traversal in a sparse graph.

## 6. Recognizing Cartesian Products

A Cartesian product arises when two independent pattern sets are combined without a relationship or join condition between them. If set A has m rows and set B has n rows, the combination can yield m × n rows.

Example:

~~~cypher
MATCH (person:Person)
MATCH (team:Team)
WHERE person.status = "ACTIVE"
  AND team.region = $region
RETURN person, team
~~~

With 20,000 active Person nodes and 500 Team nodes in the chosen region, the query can generate 10 million Person-Team pairs before returning results. If the business goal is to find teams each person actually belongs to, the query is missing a relationship pattern.

The plan may display a CartesianProduct operator. Inspect the Rows from both input branches and the Rows emitted after this operator. This is typically a clear sign of two disconnected patterns.

### 6.1. Connecting Patterns with Domain-Accurate Relationships

If the goal is to retrieve each Team a Person belongs to, the query should express the graph relationship:

~~~cypher
MATCH (person:Person)
      -[:MEMBER_OF]->
      (team:Team)
WHERE person.status = "ACTIVE"
  AND team.region = $region
RETURN person, team
~~~

Now each returned pair must share an actual MEMBER_OF relationship. The query no longer builds every independent Person-Team pair.

If there is a tenant boundary, add the tenant predicate to nodes and relationships per your data model:

~~~cypher
MATCH (person:Person {
    tenantId: $tenantId,
    status: "ACTIVE"
})-[membership:MEMBER_OF {
    tenantId: $tenantId
}]->(team:Team {
    tenantId: $tenantId,
    region: $region
})
RETURN person, team
~~~

Do not invent a relationship just to eliminate a Cartesian product if the business requirement genuinely needs all combinations of two independent sets. In that case, express the combination explicitly and bound the input data.

### 6.2. When You Need Independent Statistics on Two Sets

If the goal is to count active Person nodes and Team nodes by region, you do not need to build individual Person-Team pairs. You can aggregate each set inside a subquery:

~~~cypher
CALL {
    MATCH (person:Person)
    WHERE person.status = "ACTIVE"
    RETURN count(person) AS activePeople
}
CALL {
    MATCH (team:Team)
    WHERE team.region = $region
    RETURN count(team) AS regionalTeams
}
RETURN activePeople, regionalTeams
~~~

Each subquery returns a single aggregated row, so the query avoids computing the full product of all Person and Team nodes.

### 6.3. Cartesian Products Can Be Intentional

There are cases where business requirements genuinely need every combination, such as building a comparison matrix between scenarios and regions. Here a Cartesian product is part of the requirement, not a planner flaw.

However, estimate the result size before running it. If all pairs are needed, bound input sizes, paginate, or process in batches. Putting LIMIT at the end does not necessarily prevent the database from generating and processing most intermediate combinations before applying the limit.

## 7. Filtering Early and Reducing Intermediate Rows

WITH can help separate stages of a query, though WITH by itself does not automatically make a query faster. The benefit comes when it is paired with predicates, aggregation, DISTINCT, or an appropriate LIMIT to shrink the rows passed to the next stage.

Example: filtering Person by tenant and status before expanding:

~~~cypher
MATCH (person:Person {tenantId: $tenantId})
WHERE person.status = "ACTIVE"
WITH person
MATCH (person)-[:MEMBER_OF]->(team:Team)
WHERE team.status = "ACTIVE"
RETURN person, team
~~~

With a suitable index on tenantId/status, the planner can shrink the input node set before traversal. Check the plan to confirm, as the planner can also move predicates automatically when safe and beneficial.

Do not place LIMIT early if it changes semantics—for instance, taking only the first 100 Person nodes when the business requirement asks for all active Person nodes. Optimizations must preserve exact result sets.

## 8. Fixing Queries in Spring Data Neo4j

Execution plan issues can originate from anywhere Cypher is produced. Check both repositories and client-calling code.

Repository with @Query:

~~~java
import java.util.Collection;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface PersonRepository extends Neo4jRepository<Person, String> {

    @Query("""
        MATCH (person:Person {
            tenantId: $tenantId,
            email: $email
        })
        RETURN person
        """)
    Collection<Person> findByTenantAndEmail(
        @Param("tenantId") String tenantId,
        @Param("email") String email
    );
}
~~~

Neo4jClient should also use parameter binding:

~~~java
var people = neo4jClient.query("""
        MATCH (person:Person {
            tenantId: $tenantId,
            email: $email
        })
        RETURN person
        """)
    .bind(tenantId).to("tenantId")
    .bind(email).to("email")
    .fetch()
    .all();
~~~

In the Neo4jClient example, fetch().all() returns records as maps; if you need mapping to an entity/DTO, add fetchAs(...).mappedBy(...) matching the desired result type.

Parameter binding enables query plan reuse and separates data from Cypher structure. It does not by itself eliminate full scans, overly broad traversals, or Cartesian products. Query shapes and schemas must be tuned accordingly.

With Cypher-DSL, inspect the final rendered Cypher. Do not review only the DSL expression, as disconnected patterns or missing predicates can still appear in the rendered query.

## 9. Comparing Before and After Optimization

Suppose a query finding a Person by email initially produces this plan:

~~~text
ProduceResults
  Filter
    NodeByLabelScan
~~~

After creating an index and keeping a matching predicate, the plan may become:

~~~text
ProduceResults
  NodeIndexSeek
~~~

This is an access path change that can reduce the number of nodes inspected. However, only PROFILE metrics reveal the actual improvement.

For traversals, compare Rows and DB Hits at Expand/VarLengthExpand operators before and after properly bounding depth, specifying relationship types, or narrowing starting nodes.

For Cartesian products, compare Rows before and after the CartesianProduct operator. After linking patterns via a relationship or aggregating two independent branches, intermediate row counts can drop sharply.

Record the same set of details for every measurement:

| Detail | Before Optimization | After Optimization |
| --- | --- | --- |
| Query and representative parameters | Record | Keep identical |
| Main operator | Scan/Expand/CartesianProduct | Seek/narrower traversal or appropriate plan |
| Intermediate Rows | PROFILE metric | PROFILE metric |
| DB Hits | PROFILE metric | PROFILE metric |
| Page cache hits/misses | If available | If available |
| Execution time | Measure multiple runs | Measure multiple runs |
| Result size | Row count and payload | Must preserve semantics |

Measure multiple times to reduce cache warm-up and system jitter effects. Use data whose scale, degree distribution, and cardinality resemble production. Do not compare a cold run with a warm run and conclude that an index improved the query.

## 10. Workflow for Diagnosing a Slow Query

1. Capture the exact executed Cypher and representative parameters from the repository, Neo4jClient, or Cypher-DSL.
2. Confirm the expected output and reasonable output row count.
3. Run EXPLAIN to see which operators the planner intends to use.
4. Run PROFILE on read queries or in a safe environment.
5. Check for AllNodesScan, NodeByLabelScan, NodeIndexScan, and opportunities for NodeIndexSeek.
6. Check Expand and VarLengthExpand, Rows after each hop, and starting node degrees.
7. Check for CartesianProduct and patterns lacking relationships or join predicates.
8. Identify predicates that can filter earlier without changing semantics.
9. Change one factor: index, starting point, depth, relationship type/direction, or how patterns are connected.
10. Re-run PROFILE with the same parameters and equivalent data.
11. Measure read latency, write cost, and index storage size if the schema changed.
12. Save the query plan and metrics to track performance regressions.

If a query runs fast locally but slowly in production, check differences in node counts, property distributions, node degrees, index states, cache sizing, and concurrency. Execution plans depend on data and statistics; the same query can have different costs across two environments.

## 11. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| Every NodeByLabelScan must be replaced with an index | A scan can suit small sets or queries needing most of the data |
| Having NodeIndexSeek means the query is already optimal | Subsequent operators can still expand the graph broadly or emit many rows |
| A query returning few results is guaranteed to be cheap | It may have processed massive intermediate data |
| Adding DISTINCT always fixes a Cartesian product | DISTINCT only deduplicates after rows are generated and can consume memory |
| Adding LIMIT at the end always reduces work | Preceding operators may still process most of the input |
| Using WITH automatically makes a query faster | WITH helps only when it reduces or controls intermediate rows |
| Parameter binding eliminates full scans | Binding protects and reuses queries; indexes and query shape govern access paths |
| Fewer traversal hops is always better in every case | Depth must reflect business rules; degree and starting nodes must also be tuned |

## 12. Self-Check Exercises

1. How does AllNodesScan differ from NodeByLabelScan and NodeIndexSeek?
2. Why can NodeIndexScan still read many entries?
3. When is a full scan a reasonable choice by the planner?
4. What factors cause variable-length traversal cost to grow rapidly?
5. Why can specifying relationship type and direction reduce traversed branches?
6. When should you return target nodes instead of full paths?
7. How many rows does a Cartesian product generate if two inputs have m and n rows?
8. How can you replace a Cartesian product with a domain-accurate relationship pattern?
9. When two datasets need independent statistics, why is aggregating in subqueries more efficient than forming all pairs?
10. How do EXPLAIN and PROFILE differ?
11. Are DB Hits synonymous with disk reads?
12. Why should you re-measure a query with identical parameters and representative data after every change?

By completing this lesson, you should be able to read plans to spot large scans, overly broad traversals, and Cartesian products; choose appropriate starting points, relationship patterns, and filters; and validate changes with PROFILE metrics. This forms the foundation for tuning Cypher queries executed from repositories, Neo4jClient, and other Spring Data Neo4j components.

## References

- [Neo4j Cypher Manual – Query tuning](https://neo4j.com/docs/cypher-manual/current/planning-and-tuning/)
- [Neo4j Cypher Manual – Execution plans](https://neo4j.com/docs/cypher-manual/current/planning-and-tuning/execution-plans/)
- [Neo4j Cypher Manual – Indexes](https://neo4j.com/docs/cypher-manual/current/indexes/)
- [Neo4j Cypher Manual – Variable-length patterns](https://neo4j.com/docs/cypher-manual/current/patterns/variable-length-patterns/)
- [Spring Data Neo4j – Custom queries and repositories](https://docs.spring.io/spring-data/neo4j/reference/repositories/query-methods-details.html)
