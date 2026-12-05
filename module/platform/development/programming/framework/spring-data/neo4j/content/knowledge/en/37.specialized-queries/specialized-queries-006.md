# Calling APOC: Installation, Execution Permissions, and Returned Data

APOC (Awesome Procedures on Cypher) is a Neo4j extension library providing procedures and functions for graph processing, metadata, paths, data transformation, and integration. Spring Data Neo4j (SDN) invokes APOC through Cypher just like any other procedure: using `CALL`, selecting columns with `YIELD`, and `RETURN`ing the required data. The application does not need a separate APOC library on the Java classpath; APOC must be installed and enabled on the Neo4j DBMS that SDN connects to.

In the `SPRING_DATA_NEO4J` module, APOC extends the capabilities of repositories and `Neo4jClient` when basic Cypher is not convenient enough. To call it successfully, verify the plugin version, check that procedures are loaded and unrestricted when required, ensure database user privileges are granted, and understand the data types returned by the procedure. Enable only the procedures you need and map results to appropriate projections or DTOs.

## 1. APOC Core and APOC Extended

Since Neo4j 5, APOC has been split into two parts:

| Component | Contents | Support Level and Installation |
|---|---|---|
| APOC Core | Commonly used procedures/functions maintained and officially supported by Neo4j | Available on Neo4j Aura; installable via Neo4j Desktop or as a plugin on server/Docker |
| APOC Extended | Procedures/functions with external dependencies or experimental status, maintained by the community | Installed separately via a compatible JAR; not officially supported by the Neo4j product team |

APOC Extended does not include APOC Core. If an application needs procedures from both parts, both plugins matching the running Neo4j version must be installed. Do not use the name "APOC Full" from older documentation to infer current installation steps; packaging prior to Neo4j 5 differs from the current Core/Extended model.

Before installing, check whether the procedure you need belongs to Core or Extended. Many older APOC features now have native Cypher equivalents; when Cypher provides full functionality, prefer Cypher because some corresponding APOC procedures/functions have been deprecated and may be removed in future releases.

## 2. Installing APOC by Neo4j Environment

APOC runs inside the Neo4j DBMS, not inside the Spring application. Therefore, installation must happen on the server, container, or database service targeted by `spring.neo4j.uri`.

### Neo4j Desktop

For a local database in Neo4j Desktop:

1. Create or select the database to use.
2. Open the database's **Manage** screen.
3. Select the **Plugins** tab.
4. Find APOC and click **Install**.
5. Wait for Desktop to report successful installation; restart the database if prompted by Desktop.

The APOC plugin in Desktop's Plugins tab is APOC Core. Do not assume this action installs APOC Extended.

### Direct Neo4j Server Installation

For Neo4j Server:

1. Identify the running Neo4j version.
2. Download the APOC Core JAR compatible with that Neo4j release series from the official releases page.
3. Place the JAR into `$NEO4J_HOME/plugins`.
4. Check load/unrestricted configuration if required by the procedure.
5. Restart Neo4j so the plugin is loaded.

Example file layout:

```text
$NEO4J_HOME/
  labs/
  plugins/
    apoc-<compatible-version>-core.jar
  conf/
    neo4j.conf
```

Some Neo4j distributions place the APOC Core JAR inside `$NEO4J_HOME/labs`; you can move the compatible JAR from `labs` to `plugins` and restart. For production servers, manage the JAR as an explicitly versioned deployment artifact rather than downloading dynamically on every startup.

APOC relies on internal Neo4j APIs, so a compatible release must be used. Check the compatibility matrix or release notes; do not grab the latest JAR at random and drop it onto an older server. Under current release conventions, APOC's Neo4j version segment must match the corresponding Neo4j release series; patch numbers may vary per the compatibility matrix.

### Docker for Development Environments

The Neo4j Docker image supports the `NEO4J_PLUGINS` environment variable to download plugins at container startup. The following example installs APOC Core:

```bash
docker run --name neo4j-apoc \
  --publish=7474:7474 --publish=7687:7687 \
  --env NEO4J_AUTH=neo4j/change-this-password \
  --env 'NEO4J_PLUGINS=["apoc"]' \
  neo4j:<neo4j-version>
```

Replace `<neo4j-version>` with a specific image tag and use a password appropriate for your environment. Runtime plugin downloading via `NEO4J_PLUGINS` is suitable for quickly spinning up development or testing environments. For production, pre-download the compatible JAR, verify checksums/artifacts, and mount the prepared plugins directory into the container:

```bash
docker run --name neo4j-apoc \
  --publish=7474:7474 --publish=7687:7687 \
  --volume="$PWD/plugins:/plugins" \
  --volume="$PWD/data:/data" \
  --env NEO4J_AUTH=neo4j/change-this-password \
  neo4j:<neo4j-version>
```

This example assumes the `plugins` directory on the host already contains the appropriate APOC JAR. `neo4j.conf` settings can be mounted or passed as environment variables following the Neo4j Docker image naming rules.

### Neo4j Aura

APOC Core is pre-installed on Neo4j AuraDB/AuraDS, so manually installing JARs is usually unnecessary. However, not every procedure is permitted in every managed environment. Some procedures are restricted because they require system, filesystem, or internal API access. APOC Extended is not available by default on Aura; check the service's supported-features list before designing around a specific procedure.

## 3. Verifying APOC Is Installed and Loaded

After installing the plugin and restarting Neo4j, check from Neo4j Browser or Cypher Shell:

```cypher
SHOW PROCEDURES
YIELD name, signature
WHERE name STARTS WITH 'apoc.'
RETURN name, signature
ORDER BY name;
```

This query lists APOC procedures loaded into the DBMS along with their signatures. To check a specific procedure:

```cypher
SHOW PROCEDURES
YIELD name, signature
WHERE name = 'apoc.meta.stats'
RETURN name, signature;
```

If no rows are returned, the procedure has not been loaded, does not exist in the installed plugin/version, or is excluded by the allowlist. If the row appears but calling it is rejected, check `unrestricted`, database user privileges, and managed-environment restrictions.

You can verify by calling a simple procedure in a test environment:

```cypher
CALL apoc.meta.stats()
YIELD nodeCount, relCount
RETURN nodeCount, relCount;
```

`apoc.meta.stats()` returns metadata from transactional database statistics. It is useful for high-level graph inspection, but should not be used in place of exact business counts or financial reporting. This procedure is also unsupported in parallel runtime and is restricted on on-premise Neo4j unless configured as unrestricted.

## 4. Allowlist and Unrestricted Are Two Different Settings

Neo4j has two settings governing loading and executing extension procedures/functions:

| Setting | Effect | Default |
|---|---|---|
| `dbms.security.procedures.allowlist` | Selects which procedures/functions are loaded into the DBMS | `*` (loads all matching procedures/functions in plugins) |
| `dbms.security.procedures.unrestricted` | Grants procedures/functions access to restricted internal APIs | Empty |

`allowlist` determines whether a procedure is loaded at all. `unrestricted` determines whether an already-loaded procedure may use internal APIs that Neo4j restricts by default. Enabling one setting does not substitute for the other.

Example loading and unrestricting only the exact procedure used in this lesson:

```properties
dbms.security.procedures.allowlist=apoc.meta.stats
dbms.security.procedures.unrestricted=apoc.meta.stats
```

`apoc.meta.stats` requires `unrestricted` on on-premise Neo4j. If the application needs additional APOC procedures/functions, add their exact names or required packages to the allowlist. Avoid broad settings like `apoc.*` or `*` in production just to make a single query run.

For Docker, the corresponding environment variables can be written as:

```bash
--env NEO4J_dbms_security_procedures_allowlist='apoc.meta.stats' \
--env NEO4J_dbms_security_procedures_unrestricted='apoc.meta.stats'
```

If the allowlist is already configured for another plugin, merge the lists instead of overwriting and accidentally dropping valid procedures used by other workloads.

## 5. Procedure Execution Privileges and Graph Privileges

Procedures may read or write the graph, call external services, read files, or use internal APIs. Successfully installing a plugin does not mean every database user can execute every operation provided by a procedure.

Distinguish these control layers:

1. **Plugin availability:** the JAR is installed and Neo4j has loaded the procedure.
2. **Procedure configuration:** `allowlist` permits loading; `unrestricted` permits internal API usage if the procedure requires it.
3. **Procedure execution privilege:** the database user/role is allowed to invoke the procedure.
4. **Graph privileges:** read/write operations inside the procedure remain subject to corresponding graph privilege rules, unless the procedure runs under an explicitly granted elevated privilege mechanism.
5. **Operating-system/network access:** file, URL, and external system access still depend on Neo4j configuration and deployment environment.

In Neo4j Enterprise, procedure execution privileges can be managed per role. For example, granting execution permission for a specific procedure to the `reporting` role:

```cypher
GRANT EXECUTE PROCEDURE apoc.meta.stats
ON DBMS TO reporting;
```

This command only grants procedure execution privilege. It does not automatically grant graph read/write privileges and does not enable `unrestricted`. If the procedure performs graph operations, the role still needs the corresponding graph privileges. `EXECUTE BOOSTED PROCEDURE` is a separate privilege for running a procedure with elevated privileges; do not grant it broadly and do not treat it as a fix for all permission errors.

Fine-grained role-based execute privilege management is a Neo4j Enterprise RBAC feature. Community Edition does not have the same role-based execute privilege system; procedures still operate under the database user permissions supported by that version/edition. Regardless of edition, run applications with least-privilege database accounts and avoid using administrative accounts.

## 6. How Do APOC Procedures and Functions Differ?

APOC provides both procedures and functions. Their call syntax differs:

| Kind | Cypher Syntax | Usage |
|---|---|---|
| Procedure | `CALL apoc.package.name(...) YIELD ...` | Performs a task and can return one or more records |
| Function | `RETURN apoc.package.name(...)` or inside expressions | Returns a single value to compose within Cypher expressions |

Procedure example:

```cypher
CALL apoc.meta.stats()
YIELD nodeCount, relCount
RETURN nodeCount, relCount;
```

Function example:

```cypher
RETURN apoc.coll.toSet([1, 2, 2, 3]) AS uniqueValues;
```

Do not use `CALL` to invoke a function, and do not place a procedure call directly inside a `RETURN` expression. Check signatures in `SHOW PROCEDURES` or APOC documentation for exact names, input parameters, and output columns.

## 7. CALL, YIELD, and RETURN: Controlling Returned Data

A procedure can return many columns. `YIELD` selects the columns the query needs; `RETURN` determines the final data sent to the client.

```cypher
CALL apoc.meta.stats()
YIELD nodeCount, relCount, labels
RETURN nodeCount, relCount, labels;
```

Parts of the statement:

- `CALL apoc.meta.stats()` invokes the procedure with no arguments.
- `YIELD nodeCount, relCount, labels` accepts only those three output fields.
- `RETURN ...` defines the records the application will read.

Columns can be aliased when returning:

```cypher
CALL apoc.meta.stats()
YIELD nodeCount, relCount
RETURN nodeCount AS totalNodes,
       relCount AS totalRelationships;
```

Rows yielded by a procedure can be filtered or processed with `WHERE`, `WITH`, `ORDER BY`, and `LIMIT` just like other Cypher records:

```cypher
CALL apoc.meta.stats()
YIELD labels
UNWIND keys(labels) AS label
RETURN label, labels[label] AS nodeCount
ORDER BY nodeCount DESC;
```

Here `labels` is a map from label to node count; `keys(labels)` produces a list of keys, and `UNWIND` turns each key into a row. The application receives rows with two columns: `label` and `nodeCount`.

Avoid defaulting to `YIELD *` in long-lived application code. Procedures may add new output columns in future releases; explicitly selecting needed columns keeps the result contract stable and avoids fetching unnecessary data.

## 8. Passing Parameters Safely to APOC

Procedures accept parameters according to their signatures. When calling through SDN, bind parameters just like standard Cypher:

```cypher
CALL apoc.path.expandConfig($startNode, $config)
YIELD path
RETURN path;
```

`$startNode` and `$config` are query parameters. Never concatenate strings from user requests to build procedure names, label names, or dynamic Cypher fragments. Parameters only substitute values; they cannot substitute procedure names or statement structure. If you need to choose one procedure from a set of supported options, use an application-layer allowlist mapping the choice to a fixed Cypher query.

For procedures capable of loading URLs or reading files, validate data sources and configure access permissions accordingly. Never allow end users to pass arbitrary URLs or file paths straight into a procedure; that can introduce SSRF risks, sensitive file reads, or data exposure.

## 9. Calling APOC from a Repository with @Query

If procedure results map cleanly to a projection/DTO, you can declare a custom query in a repository. Example projection receiving two metrics:

Entity:

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {
    @Id
    private String id;
}
```

Projection:

```java
public interface GraphCounts {
    long getNodeCount();
    long getRelCount();
}
```

Repository:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;

public interface GraphInspectionRepository
        extends Neo4jRepository<Person, String> {

    @Query("""
        CALL apoc.meta.stats()
        YIELD nodeCount, relCount
        RETURN nodeCount, relCount
        """)
    GraphCounts readGraphCounts();
}
```

The query returns columns matching the projection's getters. This result is statistical metadata, not a `@Node` entity; do not declare it as a graph entity merely to receive scalar values.

If a procedure returns nested maps, complex types, or a structure that does not fit the domain model, use `Neo4jClient` to map records to a DTO manually. This is a more flexible choice when explicit control over reading each column is needed.

## 10. Calling APOC with Neo4jClient and Mapping DTOs

`Neo4jClient` integrates with Spring transaction management, provides parameter binding APIs, and gives access to each record along with the Neo4j type system. The example below reads node count, relationship count, and node counts by label from `apoc.meta.stats()`.

DTO:

```java
import java.util.Map;

public record GraphStats(
    long nodeCount,
    long relationshipCount,
    Map<String, Long> nodesByLabel
) {
}
```

Service:

```java
import java.util.Optional;

import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class GraphInspectionService {

    private final Neo4jClient neo4jClient;

    public GraphInspectionService(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    @Transactional(readOnly = true)
    public Optional<GraphStats> readStats() {
        return neo4jClient.query("""
                CALL apoc.meta.stats()
                YIELD nodeCount, relCount, labels
                RETURN nodeCount, relCount, labels
                """)
            .fetchAs(GraphStats.class)
            .mappedBy((typeSystem, record) -> new GraphStats(
                record.get("nodeCount").asLong(),
                record.get("relCount").asLong(),
                record.get("labels").asMap(value -> value.asLong())
            ))
            .one();
    }
}
```

`fetchAs(GraphStats.class)` declares the desired result type; `mappedBy` converts each record into a DTO. `labels` is returned as a map, so the mapper converts each Neo4j `Value` into a `long`. This procedure typically returns one record; `.one()` represents the result as an `Optional` so the code explicitly handles the case where no record is returned.

There is no need to map `GraphStats` as a node or save it via a repository. It is a read model solely serving procedure output. If a procedure returns multiple records, use `.all()`; if only a single scalar is needed, map to `Long`, `String`, or the appropriate type.

`Neo4jClient` participates in the active Spring transaction. If calling a write procedure in a service, use an appropriate transaction boundary and ensure the database user has write privileges. `readOnly = true` in the example is appropriate only because `apoc.meta.stats()` is a metadata read operation.

## 11. Understanding Procedure Return Data Structures

A procedure can return scalars, maps, lists, nodes, relationships, or paths. Read the signature and documentation to know the exact type of each column.

Example output columns of `apoc.meta.stats()`:

| Column | Data Type | Meaning |
|---|---|---|
| `labelCount` | Integer | Number of distinct labels in statistics |
| `relTypeCount` | Integer | Number of distinct relationship types |
| `propertyKeyCount` | Integer | Number of property keys |
| `nodeCount` | Integer | Total node count per transactional statistics |
| `relCount` | Integer | Total relationship count per transactional statistics |
| `labels` | Map | Map from label to node count |
| `relTypes` | Map | Relationship type pattern metadata by start/end label |
| `relTypesCount` | Map | Map from relationship type to count |
| `stats` | Map | Combined map of the statistics fields above |

Do not assume every procedure returns a single record or simple data types. Some procedures return many rows, each with its own structure. If a query returns nodes/relationships, decide whether the application needs an entity graph or just display values. If only names, types, or counts are needed, return scalars/maps instead of returning an entire graph unnecessarily.

For queries mapped into entities via SDN, remember that the framework operates record-by-record. If a root node appears across multiple records due to matching relationships, `collect()` the related nodes/relationships to produce one record per root entity when full graph hydration is needed. For APOC analytical or statistical outputs, DTOs are generally a better fit than entity mapping.

## 12. Controlling APOC Cost and Impact

APOC provides many utilities, but not every procedure has the same cost or scope of impact.

- Check whether the procedure scans the graph, reads database-wide metadata, or performs external I/O.
- Limit output using `YIELD` and `RETURN` only the required fields.
- Avoid calling expensive procedures on every request if results can be cached or scheduled.
- Do not execute procedures marked unsafe for parallel runtime inside parallel runtime.
- For write procedures, verify transaction boundaries, retryability, and idempotency.
- For procedures reading/writing files or URLs, explicitly configure allowed sources and OS permissions.
- Prefer native Cypher whenever equivalent functionality exists and meets requirements.

`apoc.meta.stats()` reads transactional database statistics and is marked unsafe for concurrent execution under parallel runtime. Use it for metadata/overview checks, not as the sole source of truth for business metrics requiring strict custom accuracy and consistency rules.

## 13. Common Errors

| Symptom | Cause | Resolution |
|---|---|---|
| `There is no procedure with the name ...` | APOC not installed, not loaded, or procedure absent from the Core/Extended edition in use | Check JAR, version, restart, and `SHOW PROCEDURES` |
| Procedure appears in `SHOW PROCEDURES` but calling is denied | Procedure is restricted or missing execute privilege | Check `dbms.security.procedures.unrestricted` and appropriate execute privileges |
| Procedure missing after configuring allowlist | Procedure/package name not included in allowlist | Add the exact required procedure and restart Neo4j |
| Docker works in dev but is unstable in production | Using runtime plugin download instead of a managed artifact | Pin a compatible JAR, mount plugins, and manage versions |
| APOC JAR incompatible with Neo4j | Wrong release series | Pick the version matching the compatibility matrix and check startup logs |
| `YIELD` reports missing column | Wrong column name or different procedure version | Check signature via `SHOW PROCEDURES` and version-matched docs |
| SDN fails to map result into an entity | Procedure returns scalars/maps or multiple records unsuitable for entity mapping | Use a projection or `Neo4jClient` with a DTO mapper |
| `Neo4jClient.one()` returns empty | Procedure/query emits no records or filter removes all rows | Test query in Browser and handle `Optional.empty()` |
| Write procedure fails despite execute permission | User lacks graph write privilege or improper transaction | Grant proper graph privileges and inspect transaction boundaries |
| Procedure reads unintended URL/file | Data-loading permissions or sources are unrestricted | Restrict URLs/files, disable unused procedures, and apply least privilege |
| Procedure runs slowly or causes high load | Graph scan, large data processing, or overly frequent calls | Narrow scope, batch/cache sensibly, and profile query plan/runtime |

When debugging, check in order: whether the procedure appears in `SHOW PROCEDURES`; whether the signature matches the query; whether the allowlist loads it; whether it requires `unrestricted`; whether the user has execute and graph privileges; and finally how SDN maps the results.

## 14. Self-Check

1. How do APOC Core and APOC Extended differ in content and support level?
2. Why is APOC installed on the Neo4j server rather than added as a dependency in the Spring application?
3. How does installing APOC Core differ across Neo4j Desktop, server, and Docker?
4. How does `dbms.security.procedures.allowlist` differ from `dbms.security.procedures.unrestricted`?
5. Why does `apoc.meta.stats()` require `unrestricted` on on-premise Neo4j?
6. What does `GRANT EXECUTE PROCEDURE` grant in Neo4j Enterprise, and does it replace graph privileges?
7. How do `CALL`, `YIELD`, and `RETURN` work together when calling an APOC procedure?
8. Why should `YIELD *` be avoided in long-lived application queries?
9. When should you use a repository projection vs. `Neo4jClient` to map a DTO?
10. Why can a procedure return statistical results that should still not replace exact business metrics?

APOC is installed and configured on the Neo4j DBMS; SDN calls it via Cypher `CALL` like other procedures. Choose the right Core/Extended package and compatible version, load/unrestrict only the procedures genuinely needed, grant minimal execute and graph privileges, and use `YIELD`/`RETURN` to shape the output. When the output is metadata or a DTO, `Neo4jClient` lets you bind parameters and map each record cleanly within Spring transactions.

## References

- [APOC Core — Installation](https://neo4j.com/docs/apoc/current/installation/)
- [APOC Core — Security Guidelines](https://neo4j.com/docs/apoc/current/security-guidelines/)
- [APOC Core — `apoc.meta.stats`](https://neo4j.com/docs/apoc/current/overview/apoc.meta/apoc.meta.stats/)
- [APOC — Core and Extended overview](https://neo4j.com/labs/apoc/)
- [Neo4j Operations Manual — Configure plugins](https://neo4j.com/docs/operations-manual/current/configuration/plugins/)
- [Neo4j Operations Manual — Procedure and function privileges](https://neo4j.com/docs/operations-manual/current/authentication-authorization/manage-execute-permissions/)
- [Spring Data Neo4j 8.2 — FAQ: custom queries and custom mappings](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Data Neo4j 8.2 — Custom queries](https://docs.spring.io/spring-data/neo4j/reference/appendix/custom-queries.html)
