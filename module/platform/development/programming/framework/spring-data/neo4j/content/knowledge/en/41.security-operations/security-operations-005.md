# Separating Read, Write, Migration, and Procedure Execution Privileges

A Spring Data Neo4j application typically performs several kinds of operations: read APIs, graph-updating APIs, schema deployment pipelines, and features that invoke stored procedures. If all of them connect using a single Neo4j account with broad privileges, a bug in a read API or an improperly injected Cypher statement can alter data, delete the graph, or execute unintended administrative operations.

Neo4j provides Role-Based Access Control (RBAC) to assign privileges to roles and assign roles to users. A secure operational design should separate at least four identity groups: **reader**, **writer**, **schema migrator**, and **procedure caller**. Each user receives only the role suited to its task; migrations and privileged procedures do not run under runtime application credentials.

## 1. Distinguishing Neo4j's Three Privilege Scopes

Neo4j has different privilege scopes. Choose the right scope before writing `GRANT` statements:

| Scope | Used For | Examples |
| --- | --- | --- |
| `ON GRAPH` | Reading and modifying nodes, relationships, and properties | `MATCH`, `CREATE`, `DELETE`, `SET PROPERTY` |
| `ON DATABASE` | Connecting to a database, managing indexes, constraints, and label/type/property names | `ACCESS`, `CREATE INDEX`, `CREATE CONSTRAINT`, `NAME MANAGEMENT` |
| `ON DBMS` | DBMS-wide privileges such as calling procedures and managing users/roles/databases | `EXECUTE PROCEDURE`, `EXECUTE BOOSTED PROCEDURE` |

For example, reading `Product` is a graph privilege; creating a uniqueness constraint on `Product.sku` is a database privilege; calling `acme.reporting.summary` is a DBMS privilege. Granting one type of privilege does not automatically grant the other two.

```mermaid
flowchart TD
    A[Neo4j RBAC] --> B[GRAPH]
    A --> C[DATABASE]
    A --> D[DBMS]
    B --> B1[Read nodes/relationships]
    B --> B2[Create, update, delete graph]
    C --> C1[ACCESS database]
    C --> C2[Indexes and constraints]
    C --> C3[Labels, relationship types, property names]
    D --> D1[EXECUTE PROCEDURE]
    D --> D2[EXECUTE BOOSTED PROCEDURE]
    D --> D3[Manage users/roles/databases]
```

Commands to administer roles and privileges are typically run using an administrative account against the `system` database. Application data privileges are scoped to the target database, such as `appdb`.

## 2. The Principle of Least Privilege

Least privilege means each user is granted only the minimum privileges needed to perform its job. Do not grant `admin`, `ALL GRAPH PRIVILEGES`, `ALL DATABASE PRIVILEGES`, or `ALL DBMS PRIVILEGES` to the runtime application merely to avoid permission errors.

A practical separation:

| Identity | Responsibility | Primary Privileges | Should Not Have |
| --- | --- | --- | --- |
| `app_read_user` | Query and reporting APIs | `ACCESS`, `MATCH` on the graph to be read | `CREATE`, `DELETE`, schema management |
| `app_write_user` | Writing entities and relationships | `ACCESS`, `MATCH`/`MERGE` or scoped write privileges | Creating/dropping indexes, constraints, DBMS admin |
| `schema_migrator` | Schema migrations during deploy | `ACCESS`, index/constraint/name management | Runtime graph write rights if migrations do not backfill data |
| `procedure_runner` | Calling an approved set of procedures | `ACCESS`, specific `EXECUTE PROCEDURE` and graph privileges needed by the procedure | `EXECUTE BOOSTED` or admin procedures unless required |

A Neo4j user can be assigned multiple roles, and effective privileges are the union of those roles. If the same user is assigned reader, writer, and migrator roles together, role separation no longer limits runtime credentials. Separate users/service accounts along deployment and operational boundaries.

## 3. Creating Roles and Assigning Them to Users

The examples below assume the application database is named `appdb` and the users have already been created by a separate identity management process:

```cypher
CREATE ROLE app_reader IF NOT EXISTS;
CREATE ROLE app_writer IF NOT EXISTS;
CREATE ROLE schema_migrator IF NOT EXISTS;
CREATE ROLE procedure_runner IF NOT EXISTS;

GRANT ROLE app_reader TO app_read_user;
GRANT ROLE app_writer TO app_write_user;
GRANT ROLE schema_migrator TO app_migration_user;
GRANT ROLE procedure_runner TO app_procedure_user;
```

The administrative account must have privileges to manage and assign roles. Never place real passwords in migration scripts or source code; user provisioning and secret rotation should be managed by a security workflow.

## 4. Read-Only Role

To connect to a database, a user needs `ACCESS`. To find nodes/relationships and read properties, Neo4j has three read privileges:

- `TRAVERSE`: allows finding/seeing nodes or relationships.
- `READ`: allows reading properties on entities already permitted to be traversed.
- `MATCH`: combines `TRAVERSE` and `READ`.

A reader role only needs `ACCESS` and `MATCH` on the permitted portion of the graph:

```cypher
GRANT ACCESS ON DATABASE appdb TO app_reader;

GRANT MATCH {*} ON GRAPH appdb NODES Customer, Product
TO app_reader;

GRANT MATCH {*} ON GRAPH appdb RELATIONSHIPS PURCHASED
TO app_reader;
```

In this example, the reader can only match `Customer`, `Product`, and the `PURCHASED` relationship. If the application also needs to read `Category` or `BELONGS_TO`, add those exact labels/types. Do not grant `MATCH {*} ON GRAPH *` if the user only works with one database or a specific subset of the graph.

### Restricting Sensitive Properties

You can grant read access to specific properties instead of all properties:

```cypher
GRANT MATCH { customerId, displayName, status }
ON GRAPH appdb NODES Customer
TO app_reader;
```

Without `MATCH` permission on hidden properties, queries reading those properties behave according to RBAC visibility semantics. If fields such as `nationalId`, `salary`, or `secret` must be hidden, design property-level privileges and test actual queries.

`MATCH {*}` also includes properties added in the future. Therefore, if new sensitive fields may appear in the graph later, wildcard read privileges must be re-evaluated when the schema evolves.

## 5. Write Role

Neo4j has distinct write privileges:

- `CREATE`: creates nodes and relationships.
- `DELETE`: deletes nodes and relationships.
- `SET PROPERTY`: updates properties.
- `SET LABEL` and `REMOVE LABEL`: adds or removes labels.
- `MERGE`: compound privilege combining `TRAVERSE`, `READ`, `CREATE`, and `SET PROPERTY` to use Cypher `MERGE`.
- `WRITE`: grants all write operations on the graph.

If the application primarily upserts nodes/relationships with `MERGE`, you can grant `MATCH`/`MERGE` for the required labels and relationship types:

```cypher
GRANT ACCESS ON DATABASE appdb TO app_writer;

GRANT MERGE {*}
ON GRAPH appdb NODES Customer, Product
TO app_writer;

GRANT MERGE {*}
ON GRAPH appdb RELATIONSHIPS PURCHASED
TO app_writer;
```

`MERGE` allows matching entities, creating them if missing, and updating properties per the pattern. It does not automatically grant deletion rights. If business logic genuinely needs to delete `Product` nodes, grant it explicitly:

```cypher
GRANT DELETE ON GRAPH appdb NODES Product TO app_writer;
```

`DETACH DELETE` must also access connected relationships; restricted traverse privileges can prevent detach delete from succeeding in all cases. Test against real graph patterns and grant only the required relationship privileges.

### When to Use `WRITE`?

```cypher
GRANT MATCH {*} ON GRAPH appdb ELEMENTS * TO app_writer;
GRANT WRITE ON GRAPH appdb TO app_writer;
```

`WRITE` is convenient for a user that needs all write operations, but it is broader than `MERGE` or individual privileges. It does not automatically grant `CREATE NEW LABEL`, `CREATE NEW RELATIONSHIP TYPE`, or `CREATE NEW PROPERTY NAME`; name management privileges belong under `ON DATABASE`. Only use `WRITE` when the application truly needs create/delete/set across the entire graph.

## 6. Distinguishing Data Writes from Schema Name Creation

Neo4j separates creating graph elements from creating new schema token names:

| Operation | Privilege |
| --- | --- |
| Creating a node or relationship with an existing label/type | Graph `CREATE` or `MERGE` |
| Updating an existing property | Graph `SET PROPERTY` or `MERGE` |
| Creating a new label | Database `CREATE NEW LABEL` |
| Creating a new relationship type | Database `CREATE NEW TYPE` |
| Creating a new property key | Database `CREATE NEW NAME` |

Thus, a runtime writer can create `(:Product)` if the `Product` label is already provisioned, yet may not have permission to create a brand-new label `(:PremiumProduct)`. Likewise, adding a property key that has never appeared before may require `CREATE NEW PROPERTY NAME`.

Good design usually lets migrations create labels, relationship types, and property names upfront; runtime users only manipulate data within the approved vocabulary. This prevents runtime code from accidentally expanding the schema outside the review process.

## 7. Schema Migration Role

Schema migrations typically need to create/drop indexes, constraints, and manage label/type/property names. These privileges live at the database scope:

```cypher
GRANT ACCESS ON DATABASE appdb TO schema_migrator;

GRANT CREATE INDEX ON DATABASE appdb TO schema_migrator;
GRANT DROP INDEX ON DATABASE appdb TO schema_migrator;
GRANT SHOW INDEX ON DATABASE appdb TO schema_migrator;

GRANT CREATE CONSTRAINT ON DATABASE appdb TO schema_migrator;
GRANT DROP CONSTRAINT ON DATABASE appdb TO schema_migrator;
GRANT SHOW CONSTRAINT ON DATABASE appdb TO schema_migrator;

GRANT NAME MANAGEMENT ON DATABASE appdb TO schema_migrator;
```

`NAME MANAGEMENT` encompasses creating new labels, relationship types, and property names. If a migration only needs one token kind, you can grant it more narrowly:

```cypher
GRANT CREATE NEW LABEL ON DATABASE appdb TO schema_migrator;
GRANT CREATE NEW TYPE ON DATABASE appdb TO schema_migrator;
GRANT CREATE NEW NAME ON DATABASE appdb TO schema_migrator;
```

This role can create indexes/constraints without needing rights to update `Customer` or `Product` data. Do not grant graph `WRITE` to the migration user if the migration only alters schema.

### Schema Migration and Data Migration Are Two Different Phases

A migration may consist of:

1. Creating indexes or constraints.
2. Adding new labels, relationship types, or property names.
3. Backfilling or transforming existing data.

The first two steps use database schema privileges. The backfill step is a data operation requiring corresponding graph read/write privileges. If a migration includes a backfill, use a temporary role or separate phase credential restricted to the labels/properties being updated; once deployment finishes, revoke the temporary privileges.

Managing schema within `appdb` also differs from provisioning databases or users/roles at the DBMS level. `CREATE DATABASE`, `DROP DATABASE`, user management, and role management do not belong to a standard schema migrator role.

## 8. Procedure Caller Role

Procedure execution rights are granted at the DBMS scope, for example:

```cypher
GRANT ACCESS ON DATABASE appdb TO procedure_runner;

GRANT EXECUTE PROCEDURE acme.reporting.*
ON DBMS TO procedure_runner;
```

This role is permitted to call procedures in the `acme.reporting` namespace. Procedure names are matched by pattern; use a dedicated namespace for internal procedures rather than granting a wildcard across all procedures.

`EXECUTE PROCEDURE` only allows invoking the procedure. Operations the procedure performs inside remain subject to the calling user's privileges. If the procedure reads the graph, the caller needs matching graph read privileges; if it writes to the graph, the caller needs matching graph write privileges.

For example, if `acme.reporting.customerSummary` only reads `Customer` and `PURCHASED`:

```cypher
GRANT MATCH {*}
ON GRAPH appdb NODES Customer, Product
TO procedure_runner;

GRANT MATCH {*}
ON GRAPH appdb RELATIONSHIPS PURCHASED
TO procedure_runner;
```

Do not grant `WRITE` to a procedure runner merely because procedures are invoked with `CALL`. Determine whether the procedure reads or writes and grant graph privileges matching its actual behavior.

## 9. Distinguishing `EXECUTE PROCEDURE` and `EXECUTE BOOSTED PROCEDURE`

Neo4j supports running procedures with the caller's privileges or with elevated (boosted) privileges:

- `EXECUTE PROCEDURE`: allows calling the procedure; it runs with the user's normal privileges.
- `EXECUTE BOOSTED PROCEDURE`: allows privilege elevation while the procedure runs, but does not by itself allow calling the procedure.

To run a procedure in boosted mode, both privileges are required:

```cypher
GRANT EXECUTE PROCEDURE acme.reporting.exportSummary
ON DBMS TO procedure_runner;

GRANT EXECUTE BOOSTED PROCEDURE acme.reporting.exportSummary
ON DBMS TO procedure_runner;
```

Elevated privileges apply only while the procedure executes. They can allow a procedure to see or modify data the user normally cannot access. Therefore, grant boosted privileges only for specific procedures whose code, input validation, output, and side effects have been reviewed.

Do not use:

```cypher
GRANT EXECUTE BOOSTED PROCEDURE * ON DBMS TO procedure_runner;
```

for a standard runtime account. A boosted wildcard can elevate privileges for a vast set of procedures, including procedures installed later.

### Admin Procedures

Procedures annotated with `@Admin` require elevated privileges to run. Neo4j provides `EXECUTE ADMIN PROCEDURES`, which grants execution and boosted privileges for admin procedures. This is a very powerful privilege; do not grant it to roles calling normal business procedures. If a task genuinely requires an admin procedure, run it under a dedicated operational service account, time-bounded and monitored.

User-defined functions (UDFs) have their own privileges: `EXECUTE USER DEFINED FUNCTION` and `EXECUTE BOOSTED USER DEFINED FUNCTION`. Do not use `EXECUTE PROCEDURE` to grant rights for a UDF; verify the exact object type being invoked.

## 10. Inspecting the `PUBLIC` Role Before Creating a Procedure Allowlist

Neo4j automatically assigns the `PUBLIC` role to every user. Under default configuration, this role holds privileges to access the home database and execute procedures/functions. Therefore, merely granting `EXECUTE PROCEDURE acme.reporting.*` to a separate role may not create a true allowlist if the user still inherits broad permissions via `PUBLIC`.

Inspect current privileges:

```cypher
SHOW ROLE PUBLIC PRIVILEGES AS COMMANDS;
SHOW ROLE procedure_runner PRIVILEGES AS COMMANDS;
SHOW USER app_procedure_user PRIVILEGES AS COMMANDS;
```

If `PUBLIC` is granting broad execution rights, assess the impact before making changes. You can use `DENY EXECUTE PROCEDURE` for sensitive procedures to block effective access:

```cypher
DENY EXECUTE PROCEDURE dbms.cluster*
ON DBMS TO procedure_runner;
```

The example above is illustrative; select the namespaces that genuinely need blocking and check other applications sharing the `PUBLIC` role before enforcing policy at that level. `DENY` takes precedence over corresponding grants, so another grant cannot simply override a deny.

## 11. Properly Understanding `GRANT`, `DENY`, and `REVOKE`

| Statement | Meaning |
| --- | --- |
| `GRANT` | Grants a privilege to a role |
| `DENY` | Denies the corresponding privilege; deny takes precedence over grant |
| `REVOKE GRANT` | Removes a granted privilege |
| `REVOKE DENY` | Removes a denied privilege |
| `REVOKE` without GRANT/DENY | Removes matching privileges according to statement syntax |

`DENY` does not delete an earlier grant. For example, if a role has both `GRANT EXECUTE PROCEDURE *` and `DENY EXECUTE PROCEDURE dbms.cluster.*`, calling `dbms.cluster.*` procedures remains denied. If you want to remove the original grant, use `REVOKE GRANT ...` instead of just adding a deny.

Do not use `DENY` as a routine way to undo a grant. Keep the distinction clear: deny is an explicit blocking policy; revoke modifies existing privilege configuration.

## 12. Assigning Dedicated Users per Workload

After creating roles and granting privileges, assign each user its proper role:

```cypher
GRANT ROLE app_reader TO app_read_user;
GRANT ROLE app_writer TO app_write_user;
GRANT ROLE schema_migrator TO app_migration_user;
GRANT ROLE procedure_runner TO app_procedure_user;
```

Do not assign `schema_migrator` to the user Spring Boot uses during production requests. The deployment pipeline can fetch migration credentials from the secret store while running migrations and omit those credentials from the runtime environment.

If the same microservice exposes both read and write endpoints, there are two options:

- Run separate services/processes for reads and writes, each with a matching Driver credential and role.
- Configure multiple named Driver/`Neo4jClient`/transaction manager beans in the same application context, then inject the appropriate client/manager into each component.

By default, Spring Boot configures one primary Driver from `spring.neo4j.authentication.username/password`. If all repositories and `Neo4jClient` share that Driver, they connect under the same Neo4j identity. Adding `@Transactional(readOnly = true)` does not change server-side credentials or privileges.

### `readOnly = true` Does Not Replace RBAC

```java
@Transactional(readOnly = true)
public List<Product> findProducts() {
    return productRepository.findAll();
}
```

`readOnly = true` is a transaction hint/semantics at the Spring and transaction manager layer. It does not grant `MATCH`, nor does it turn a write-capable user into a read-only user inside Neo4j. When security enforcement is required, use Neo4j roles/privileges and the right credentials.

## 13. Calling Procedures from Spring Data Neo4j

Procedures can be invoked with `Neo4jClient` or custom repository queries. Example:

```java
import java.util.Map;

import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Repository;

@Repository
public class ReportingProcedureClient {

    private final Neo4jClient neo4jClient;

    public ReportingProcedureClient(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    public Map<String, Object> customerSummary(String customerId) {
        return neo4jClient.query("""
                CALL acme.reporting.customerSummary($customerId)
                YIELD totalOrders, totalSpent
                RETURN totalOrders, totalSpent
                """)
            .bind(customerId).to("customerId")
            .fetch()
            .one()
            .orElseThrow();
    }
}
```

The Driver credential used by `Neo4jClient` must belong to a user granted `EXECUTE PROCEDURE` for this procedure. If the procedure runs inside a Spring transaction, it shares the connection identity and transaction context of that client. Do not expect a procedure to switch automatically to the migration or admin user.

If the application needs to invoke a procedure as another user, configure a separate client/Driver for that workload or use a properly governed and authorized impersonation mechanism. Never pass an arbitrary username from a request to switch the security principal.

## 14. Separating Schema Migration from Spring Boot Runtime

The deployment pipeline should use two distinct credential sets:

```mermaid
flowchart TD
    A[CI/CD deploy] --> B[Schema migration job]
    B --> C[schema_migrator credential]
    C --> D[CREATE INDEX / CONSTRAINT / NAME MANAGEMENT]
    A --> E[Start application]
    E --> F[Runtime credential]
    F --> G[Reader / Writer privileges]
    G --> H[Neo4j graph]
```

Example runtime configuration containing only the application user:

```yaml
spring:
  neo4j:
    uri: ${NEO4J_URI}
    authentication:
      username: ${NEO4J_RUNTIME_USER}
      password: ${NEO4J_RUNTIME_PASSWORD}
```

The migration job retrieves `NEO4J_MIGRATION_USER` and `NEO4J_MIGRATION_PASSWORD` from the secret store during the deploy pipeline. Do not place migration credentials into container images or runtime pod environment variables after migration completes.

If a migration requires a data backfill, grant temporary graph privileges strictly for the migration duration and revoke them upon completion. Do not permanently combine DDL and DML privileges onto one account just because the migration tool uses a single connection.

## 15. Verifying Privileges After Configuration

Do not just read a `GRANT` script and assume the user has the right permissions. Inspect roles and effective privileges:

```cypher
SHOW ROLES;
SHOW POPULATED ROLES WITH USERS;
SHOW ROLE app_reader PRIVILEGES AS COMMANDS;
SHOW ROLE app_writer PRIVILEGES AS COMMANDS;
SHOW ROLE schema_migrator PRIVILEGES AS COMMANDS;
SHOW ROLE procedure_runner PRIVILEGES AS COMMANDS;
SHOW USER app_read_user PRIVILEGES AS COMMANDS;
```

Checking individual users is essential because effective permissions may come from multiple roles, including `PUBLIC` and built-in roles. Verify that unintended roles such as `publisher`, `architect`, or `admin` are not assigned to runtime users.

## 16. Testing the Privilege Matrix

Authorization testing should cover both allowed actions and actions that must be denied:

| User | Action | Expected Outcome |
| --- | --- | --- |
| `app_read_user` | `MATCH` Customer/Product | Succeeds |
| `app_read_user` | `CREATE` Product | Denied |
| `app_read_user` | `CREATE INDEX` | Denied |
| `app_write_user` | `MERGE` Product with existing label/property | Succeeds |
| `app_write_user` | `DROP CONSTRAINT` | Denied |
| `app_migration_user` | `CREATE INDEX` or `CREATE CONSTRAINT` | Succeeds |
| `app_migration_user` | `DELETE` Customer | Denied unless graph delete was granted |
| `app_procedure_user` | `CALL acme.reporting.customerSummary` | Succeeds |
| `app_procedure_user` | Call procedure outside allowlist | Denied per effective policy |
| `app_procedure_user` | `CALL` admin procedure | Denied unless admin/boosted privilege was granted |

Run integration tests against Neo4j Enterprise or an Aura tier that supports fine-grained RBAC. Mocking `Neo4jClient` cannot verify server-side authorization. For each role, test both valid queries and intentionally over-privileged queries.

## 17. Built-in Roles and When to Use Custom Roles

Neo4j provides built-in roles such as `reader`, `editor`, `publisher`, `architect`, and `admin`. They are convenient for general use, but are often broader than a specific workload requires:

| Built-in Role | General Scope |
| --- | --- |
| `reader` | Reads graphs across databases permitted to the role |
| `editor` | Reads and writes existing data |
| `publisher` | Reads/writes and creates new labels, relationship types, and property names |
| `architect` | Publisher plus index/constraint management |
| `admin` | Broad DBMS-level administration |

If the goal is to cleanly separate runtime writes from schema migrations, do not assign `architect` to a runtime writer because that role includes index/constraint management. When you need to restrict specific graphs, properties, or procedures, create custom roles and scoped privileges.

## 18. Edition and Deployment Limitations

Fine-grained RBAC with graph/database/DBMS privileges and custom privilege management requires Neo4j Enterprise Edition or supported AuraDB tiers such as Business Critical and Virtual Dedicated Cloud. Community Edition and standard Aura tiers do not support the same level of fine-grained privilege control; verify your actual edition/tier before designing a role matrix that depends on these privileges.

Having some built-in roles available does not mean every `GRANT`, `DENY`, `EXECUTE BOOSTED`, or property-based access control command is available on every edition. Cross-check your server version and run `SHOW SUPPORTED PRIVILEGES` in the deployment environment.

## 19. Common Mistakes

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Reader cannot query database | Has graph `MATCH` but lacks database `ACCESS` | Grant `ACCESS ON DATABASE` |
| Reader sees node but cannot read property | Has `TRAVERSE` without `READ`, or property is denied | Grant `MATCH`/`READ` on the right properties and check denies |
| Writer using `MERGE` is denied | Missing `MATCH`, `CREATE`, or `SET PROPERTY` in compound privilege | Grant `MERGE` on the right graph elements or individual privileges |
| Writer fails to create a new label | Missing `CREATE NEW LABEL` on database | Move token creation into migrations or grant scoped privilege |
| Migration fails to create index | Missing `CREATE INDEX` or database access | Grant the corresponding database privilege |
| Migration fails to create constraint | Missing `CREATE CONSTRAINT` | Grant the privilege on the target database |
| Procedure has execute privilege yet fails reading graph | Procedure runs with the caller's privileges | Grant required graph read/write privileges or carefully evaluate boosted |
| Procedure does not run boosted | Has `EXECUTE BOOSTED PROCEDURE` without `EXECUTE PROCEDURE` | Grant both for the exact procedure |
| Out-of-allowlist procedure still runs | User inherits permission from `PUBLIC` or another role | Inspect user effective privileges and apply targeted DENY |
| Runtime user has DDL permissions | Assigned `architect` or `schema_migrator` role | Separate users/roles and revoke unnecessary privileges |
| DENY does not remove an earlier grant | Confusing `DENY` with `REVOKE` | Use `REVOKE GRANT` to remove the grant |

## 20. Operational Checklist

1. Inventory workloads: reads, writes, schema migrations, procedure execution, and DBMS provisioning.
2. Create dedicated users for runtime reader, runtime writer, migration, and procedure caller.
3. Grant `ACCESS` on the right database before granting graph privileges.
4. Restrict `MATCH` to the labels, relationship types, and properties that must be read.
5. Use `MERGE` or specific write privileges; avoid `WRITE` unless all write operations are required.
6. Keep `CREATE INDEX`, `CREATE CONSTRAINT`, and `NAME MANAGEMENT` on the migration identity.
7. Grant `EXECUTE PROCEDURE` by procedure name; avoid DBMS-wide wildcards without justification.
8. Grant `EXECUTE BOOSTED PROCEDURE` only after risk review and alongside standard execute.
9. Inspect default permissions from `PUBLIC` and any assigned built-in roles.
10. Verify effective privileges using `SHOW USER ... PRIVILEGES`.
11. Test both allowed operations and operations that must be denied against real Neo4j.
12. Store secrets outside source code, rotate credentials, and revoke temporary privileges after migrations.

## Conclusion

Separating read, write, migration, and procedure privileges using distinct Neo4j users and roles limits the blast radius when applications have bugs or credentials leak. Readers need `ACCESS` and `MATCH`; writers need graph privileges tailored to `MERGE`, `CREATE`, `SET`, or `DELETE`; migrators need database privileges for indexes, constraints, and name management; procedure callers need named `EXECUTE PROCEDURE` rights and should receive boosted mode only when truly necessary. Always distinguish graph, database, and DBMS scopes, inspect privileges inherited from `PUBLIC`, verify effective privileges, and run negative tests to prove out-of-scope operations are denied.

## References

- [Neo4j Operations Manual — Role-based access control](https://neo4j.com/docs/operations-manual/current/authentication-authorization/manage-privileges/)
- [Neo4j Operations Manual — Read privileges](https://neo4j.com/docs/operations-manual/current/authentication-authorization/privileges-reads/)
- [Neo4j Operations Manual — Write privileges](https://neo4j.com/docs/operations-manual/current/authentication-authorization/privileges-writes/)
- [Neo4j Operations Manual — Database privileges](https://neo4j.com/docs/operations-manual/current/authentication-authorization/database-administration/)
- [Neo4j Operations Manual — DBMS procedure execution privileges](https://neo4j.com/docs/operations-manual/current/authentication-authorization/dbms-administration/dbms-execute-privileges/)
- [Neo4j Operations Manual — Built-in roles and privileges](https://neo4j.com/docs/operations-manual/current/authentication-authorization/built-in-roles/)
- [Neo4j Operations Manual — Manage roles](https://neo4j.com/docs/operations-manual/current/authentication-authorization/manage-roles/)
- [Spring Data Neo4j — Neo4jClient](https://docs.spring.io/spring-data/neo4j/reference/appendix/neo4j-client.html)
