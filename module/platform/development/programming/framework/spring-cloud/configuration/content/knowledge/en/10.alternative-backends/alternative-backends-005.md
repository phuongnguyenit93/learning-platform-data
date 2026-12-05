# JDBC Backend: Key Model by Application, Profile, and Label

Spring Cloud Config Server usually fetches configuration from Git, but in some systems organizations prefer to store configuration in a relational database. The JDBC backend allows Config Server to query properties based on the application, profile, and label requested by the client. Each property is represented as a row of data, making it possible to manage configuration using database schemas, SQL, access permissions, and database operational workflows.

A critical design point is identifying the key of a property properly. A key such as `orders.timeout` can have different values between `order-service` and `payment-service`, between `dev` and `prod`, or between two configuration versions. Therefore, using only the property name as the key is insufficient. The model must distinguish application, profile, label, and key, while also defining how data is updated, traced, and rolled back.

## 1. When Is the JDBC Backend Suitable?

The JDBC backend is suitable when an organization already operates a database platform and needs to store configuration in a relational data model, for example:

- An operations team wants to manage configuration through database migration workflows and SQL permissions.
- Configuration is generated or updated by an internal administration system that already works with a database.
- Configuration changes need to be queried, reported on, or audited using existing database tooling.
- Infrastructure requires configuration to reside in a database with its own backups, replication, and recovery procedures.

Git is generally more convenient when diff-based reviews, branches, tags, and commit history are needed. JDBC fits when a database is the officially governed data source and the organization already has corresponding change-control workflows. Switching from Git to JDBC does not automatically carry over commit history, pull request workflows, or merge rules; equivalent mechanisms must be designed if they are still required.

## 2. The One-Row-Per-Property Model

The standard JDBC backend uses a query that returns two columns: `KEY` and `VALUE`. Query parameters sequentially specify `APPLICATION`, `PROFILE`, and `LABEL`.

Basic data model:

| Column | Meaning | Example |
|---|---|---|
| `APPLICATION` | Name of the application requesting configuration | `order-service` |
| `PROFILE` | Profile being resolved | `prod` |
| `LABEL` | Configuration version label | `release-2026.11` |
| `KEY` | Property name in Spring | `orders.timeout` |
| `VALUE` | Property value | `5s` |

A complete row of data can be read as follows:

```text
APPLICATION    = order-service
PROFILE        = prod
LABEL          = release-2026.11
KEY            = orders.timeout
VALUE          = 5s
```

Thus, the same `KEY` can appear multiple times if the application, profile, or label differs. The unique key should include all four components: `APPLICATION`, `PROFILE`, `LABEL`, and `KEY`.

Example data for the same property across two environments and two labels:

| APPLICATION | PROFILE | LABEL | KEY | VALUE |
|---|---|---|---|---|
| `order-service` | `dev` | `main` | `orders.timeout` | `2s` |
| `order-service` | `prod` | `main` | `orders.timeout` | `5s` |
| `order-service` | `prod` | `release-2026.11` | `orders.timeout` | `5s` |
| `payment-service` | `prod` | `release-2026.11` | `orders.timeout` | `8s` |

Each application/profile/label tuple forms a distinct namespace. Consequently, `orders.timeout` for `payment-service` does not override the property of the same name for `order-service`.

## 3. Table and Primary Key Design

An illustrative schema for PostgreSQL:

```sql
CREATE TABLE config_properties (
    application   VARCHAR(200) NOT NULL,
    profile       VARCHAR(100) NOT NULL,
    label         VARCHAR(200) NOT NULL,
    property_key  VARCHAR(300) NOT NULL,
    property_value TEXT NOT NULL,
    PRIMARY KEY (application, profile, label, property_key)
);

CREATE INDEX idx_config_properties_lookup
    ON config_properties (application, profile, label);
```

Naming the columns `property_key` and `property_value` avoids depending on whether a database treats `KEY` or `VALUE` as reserved keywords. The JDBC query can use aliases to return the exact column names expected by Config Server:

```sql
SELECT
    property_key AS "KEY",
    property_value AS "VALUE"
FROM config_properties
WHERE application = ?
  AND profile = ?
  AND label = ?
```

This example uses double-quoted aliases following PostgreSQL syntax. For MySQL, SQL Server, Oracle, or other databases, adjust identifier quoting and aliasing according to the dialect. The essential requirement is that the query result provides two columns labeled `KEY` and `VALUE` as returned by the JDBC driver.

If using the default schema with table name `PROPERTIES` and columns `APPLICATION`, `PROFILE`, `LABEL`, `KEY`, `VALUE`, the query typically takes the form:

```sql
SELECT KEY, VALUE
FROM PROPERTIES
WHERE APPLICATION = ?
  AND PROFILE = ?
  AND LABEL = ?
```

`KEY` may be a reserved keyword or require quoting in some databases. When encountering syntax errors, use separate column names such as `PROPERTY_KEY` and `PROPERTY_VALUE`, then configure custom SQL with aliases appropriate for the database.

The composite primary key prevents two rows with the same application/profile/label/key from existing simultaneously. The index on the first three columns supports lookups by the configuration routing key. For large tables, inspect execution plans and returned row counts; avoid full table scans followed by filtering in Java.

## 4. Configuring Config Server for a JDBC Connection

Config Server requires the JDBC dependency and the database driver. With Maven, the core dependencies may include:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-config-server</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-jdbc</artifactId>
    </dependency>

    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

Manage Spring Boot and Spring Cloud versions using mutually compatible BOMs. If using MySQL, Oracle, or SQL Server, replace the PostgreSQL driver with the appropriate driver.

Example Config Server `application.yml`:

```yaml
spring:
  profiles:
    active: jdbc

  datasource:
    url: jdbc:postgresql://config-db.internal:5432/configuration
    username: ${CONFIG_DB_USERNAME}
    password: ${CONFIG_DB_PASSWORD}
    driver-class-name: org.postgresql.Driver
    hikari:
      maximum-pool-size: 10
      connection-timeout: 3000

  cloud:
    config:
      server:
        jdbc:
          sql: >
            SELECT property_key AS "KEY", property_value AS "VALUE"
            FROM config_properties
            WHERE application = ?
              AND profile = ?
              AND label = ?
```

The `jdbc` profile activates the JDBC environment repository. If Config Server needs to run additional profiles, declare the active profiles using the corresponding Spring Boot syntax and verify that the JDBC repository remains enabled. `spring.datasource` supplies the database connection for the repository.

Placeholders `${CONFIG_DB_USERNAME}` and `${CONFIG_DB_PASSWORD}` must be supplied by a secret manager or deployment environment. Do not write real usernames/passwords into configuration repositories or commit them in source code.

The `spring.cloud.config.server.jdbc.sql` property allows customizing the query. The query takes three parameters in the order application, profile, and label; keep the `?` placeholders so JDBC binds parameters safely. Do not concatenate values from request URLs directly into SQL strings.

## 5. Client Selection of Application, Profile, and Label

Config Clients still request configuration via the familiar Environment endpoint:

```text
/{application}/{profile}/{label}
```

Example client declaration:

```yaml
spring:
  application:
    name: order-service
  profiles:
    active: prod
  config:
    import: "configserver:http://config-server:8888"
  cloud:
    config:
      label: release-2026.11
```

At startup, the client requests configuration with:

```text
application = order-service
profile     = prod
label       = release-2026.11
```

The JDBC backend uses these three values in the query to fetch matching property rows. If the client changes the profile to `dev`, the server queries the row set `order-service/dev/release-2026.11`. If the label changes, the server queries a different label partition within the same database.

In the JDBC backend, a label is a version identifier defined by system convention. It is not automatically a Git branch or Git tag because no Git repository is involved in this backend. Names such as `main`, `release-2026.11`, or `config-v42` can be used as long as clients and database data follow the same convention.

## 6. Example Data Insertion and Queries

Insert properties for `order-service`:

```sql
INSERT INTO config_properties
    (application, profile, label, property_key, property_value)
VALUES
    ('order-service', 'prod', 'release-2026.11', 'orders.timeout', '5s'),
    ('order-service', 'prod', 'release-2026.11', 'orders.max-items', '20'),
    ('order-service', 'prod', 'release-2026.11', 'feature.bulk-import-enabled', 'false');
```

Query directly to verify the data:

```sql
SELECT property_key, property_value
FROM config_properties
WHERE application = 'order-service'
  AND profile = 'prod'
  AND label = 'release-2026.11'
ORDER BY property_key;
```

Config Server executes the configured SQL with the request parameters and transforms the result into a property source. The Environment response can contain keys such as:

```json
{
  "name": "order-service",
  "profiles": ["prod"],
  "label": "release-2026.11",
  "propertySources": [
    {
      "name": "jdbc",
      "source": {
        "orders.timeout": "5s",
        "orders.max-items": "20",
        "feature.bulk-import-enabled": "false"
      }
    }
  ]
}
```

The actual response may differ in property source name and formatting; `jdbc` here is an illustrative name. Verify the keys inside the property source's `source` rather than relying on the example source name.

## 7. Shared Configuration and Inheritance Conventions

The Git backend has file conventions such as `application.yml`, `application-prod.yml`, `order-service.yml`, and `order-service-prod.yml`. The JDBC backend stores rows keyed by application/profile/label/key, so do not assume that a row with `APPLICATION='application'` will automatically be merged into every service's specific configuration identically to Git's `application.yml`.

If shared configuration is needed, choose and document an explicit mechanism:

- Store copies of small baselines per application when the number of services is small and simplicity is preferred.
- Use a database view or custom query to combine shared and specific scopes, while clearly specifying how duplicate keys take precedence.
- Implement a custom `EnvironmentRepository` if multiple configuration layers, multiple sources, or complex merging rules are required.
- Use a composite repository if you want to combine multiple backends through the mechanism supported by Spring Cloud Config.

For queries returning duplicate keys from multiple scopes, define ordering and property source creation explicitly. Do not rely on arbitrary database row ordering. Inspect the Environment response to verify which source wins and test duplicate keys between baseline and application-specific config.

## 8. Data Types and Conversion on the Config Client

In the JDBC table, `VALUE` is typically stored as a string. Config Server returns property sources to the client; Spring Boot converts values when binding them to the corresponding Java types.

Example data:

| KEY | VALUE | Client-Side Java Type |
|---|---|---|
| `orders.timeout` | `5s` | `java.time.Duration` |
| `orders.max-items` | `20` | `int` |
| `feature.bulk-import-enabled` | `false` | `boolean` |
| `upload.max-size` | `10MB` | `org.springframework.util.unit.DataSize` |

Configuration beans can use `@ConfigurationProperties`:

```java
import java.time.Duration;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "orders")
public record OrderProperties(
        Duration timeout,
        int maxItems) {
}
```

If `VALUE` contains an unconvertible string, such as `five seconds` for a `Duration`, the client may fail binding or apply unexpected processing logic. Validate types and value ranges before updating the database; do not wait until multiple clients start up to discover errors.

## 9. Managing Labels and Configuration Versions in the Database

Because the JDBC backend does not have branches/tags like Git, the organization needs its own label convention and release workflow. One approach is creating immutable labels for each release:

```text
dev                 -> test data under development
release-2026.11     -> approved configuration set for a release
release-2026.12     -> configuration set for the next release
```

Do not edit data of an already released production label in place if reproducibility is required. Instead, create a new label, verify it with an HTTP request, and then update clients or deployments to use the new label.

You can add an audit table to record who changed what, when, which key, old/new values, and the reason:

```sql
CREATE TABLE config_property_audit (
    audit_id BIGSERIAL PRIMARY KEY,
    application VARCHAR(200) NOT NULL,
    profile VARCHAR(100) NOT NULL,
    label VARCHAR(200) NOT NULL,
    property_key VARCHAR(300) NOT NULL,
    old_value TEXT,
    new_value TEXT,
    changed_by VARCHAR(200) NOT NULL,
    changed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    change_reason TEXT
);
```

This audit table is a custom design example and is not created automatically by Spring Cloud Config. The system writing configuration should record audit entries within the same transaction as data changes or use an appropriate outbox mechanism to prevent data changing without an audit trail.

## 10. Database Security and Operations

Config Server becomes a client with permission to read configuration data. The database account should have only `SELECT` privileges on the required tables. A separate administrative service can be granted write privileges through a controlled workflow; do not grant broad `UPDATE` or `DELETE` permissions to every application.

Areas to protect:

- Use TLS when connecting to the database over the network and verify certificates per platform policy.
- Store database credentials in a secret manager; rotate them periodically and restrict privileges.
- Enforce permissions by schema or view if application teams must not read each other's configuration.
- Do not store plaintext secrets if the database or operators are not permitted to view them; prefer a dedicated secret manager.
- Limit logging of SQL bind values because they may contain sensitive configuration.
- Back up the database, test restore capabilities, and monitor connection pools, latency, and query errors.
- Use versioned migrations to create tables, indexes, and schema changes; avoid direct production edits without history.

If all clients access the same Config Server, read permissions at the database typically apply to Config Server's account. To restrict each client to seeing only its own configuration, add authentication/authorization at Config Server or design an appropriate distribution layer; Config Server's database read permission does not automatically translate into per-application request authorization.

## 11. Configuration Updates and Impact on Running Clients

When a row in the database is updated, the JDBC backend can read the new value in subsequent requests according to the implementation and database transaction visibility. That does not mean running applications automatically receive the new value.

Generally, distinguish between:

1. **Database update:** the transaction writing the new property commits.
2. **Re-reading from Config Server:** the client calls Config Server again or receives a refresh trigger requesting a configuration reload.
3. **Applying on the client:** the `Environment` updates; beans must support rebinding or refresh if values are to change in the running process.

If an application only reads properties at startup, it must be restarted to load new values. With multiple instances, you can coordinate with Spring Cloud Bus to broadcast refresh events; the Bus only distributes the signal, while clients still need to re-fetch configuration and beans must support updates.

## 12. Testing the JDBC Backend over HTTP

After configuring the datasource and inserting data, call the Environment endpoint:

```bash
curl -i "http://localhost:8888/order-service/prod/release-2026.11"
```

Verify:

1. Does the HTTP status indicate the request was processed successfully?
2. Do `name`, `profiles`, and `label` match the key tuple in the database?
3. Do `propertySources` contain the inserted keys?
4. Are values bound to the expected types on the client?
5. When changing application, profile, or label, does the server return the corresponding different dataset?

Automated tests should cover these cases:

- Same key across different applications.
- Same application across different profiles.
- Same application/profile across different labels.
- Non-existent key.
- Wrong value type or out-of-range business value.
- Temporarily unreachable database.
- Query not returning unexpected duplicate rows.

## 13. Common Errors

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Config Server fails to start with the JDBC profile | Missing JDBC starter/driver or unconfigured datasource | Check dependencies, active profiles, and DataSource logs |
| SQL syntax error | `KEY`/`VALUE` treated as keywords or dialect mismatch in aliases | Run the query directly on the database and check returned column names |
| Response has no properties | No rows match all three of application/profile/label | Query directly with the exact three values from the request |
| Wrong configuration version received | Client sent a different label or data was written under the wrong label | Check the request URL and rows by label |
| Two writes create duplicate data | Missing primary key/unique constraint | Use composite primary key `(application, profile, label, key)` |
| Client value differs from database | Different remote source, local override, or bean holding old value | Check client `Environment` and refresh timing |
| Config Server queries are slow | Missing index or query returning too many rows | Inspect execution plan, indexes, and connection pool |
| Sensitive information exposed | Credentials or secrets stored/logged in plaintext | Audit grants, logs, secret manager, and endpoint access controls |

## 14. Design Checklist

Before using the JDBC backend in a shared environment, confirm:

- Schema has a unique key on application, profile, label, and key.
- Query uses placeholders and returns exactly two columns: `KEY` and `VALUE`.
- Column names and quoting are compatible with the specific database.
- Appropriate indexes exist for lookup conditions.
- Conventions for labels, profiles, and configuration sharing are documented.
- Mechanisms for auditing, migrations, backups, and rollback are defined.
- Config Server has minimal read permissions; credentials and secrets are protected.
- HTTP responses and actual client-side bound values have been tested.
- Client refresh or restart procedures after database updates are defined.

The JDBC backend turns configuration into data keyed by application, profile, label, and property key. When the schema, queries, and label conventions are clearly designed, Config Server can retrieve the right property set for each client. The database provides data governance and access control, while migrations, auditing, security, and refresh workflows must be actively structured so configuration remains traceable and safe to operate.
