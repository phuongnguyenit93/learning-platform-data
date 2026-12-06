# Distinguishing Standard Configuration Properties and Provider-Specific Properties in a Persistence Unit

When configuring JPA, we often see names like `jakarta.persistence.jdbc.url`, `jakarta.persistence.schema-generation.database.action`, `hibernate.jdbc.batch_size`, or `eclipselink.logging.level` sitting side by side in `persistence.xml`. All of them can be passed to the JPA implementation, yet they **do not belong to the same standard**.

- **Standard configuration properties** are specified by Jakarta Persistence/JPA: their names, value types, and meanings are standardized within the specification. The goal is writing configuration that is portable across compliant providers.
- **Provider-specific properties** are defined by a particular implementation, such as Hibernate or EclipseLink. They control specialized capabilities, optimizations, and behaviors; other providers are not obligated to understand them.

Distinguishing between these two categories is an essential skill when designing a **Persistence Unit**, reading `persistence.xml`, migrating from Hibernate to EclipseLink, upgrading Jakarta Persistence, or diagnosing why a setting has no effect.

## 1. Persistence Unit and Configuration Layers

### What Is a Persistence Unit?

A *Persistence Unit* (PU) is a named JPA configuration unit specifying the set of entities, data resources, transaction management type, and persistence settings. In Java SE, a PU is normally declared in:

~~~text
src/main/resources/
└── META-INF/
    └── persistence.xml
~~~

For example, an application declares a PU named `shopPU`, then bootstraps it:

~~~java
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.Persistence;

EntityManagerFactory emf =
        Persistence.createEntityManagerFactory("shopPU");
~~~

`EntityManagerFactory` is created according to the PU configuration. From it, the application creates/obtains `EntityManager` instances to manage entities. A PU is neither an entity nor a JDBC connection.

### Three Layers Often Appearing in the Same Project

~~~text
Application / framework configuration
   e.g., spring.datasource.*, spring.jpa.*
                    |
                    v
Jakarta Persistence / JPA
   persistence.xml, <persistence-unit>, jakarta.persistence.*
                    |
                    v
JPA provider
   Hibernate: hibernate.*
   EclipseLink: eclipselink.*
                    |
                    v
JDBC driver, connection pool, database
~~~

Upper layers can translate settings into properties or objects that lower layers understand. Therefore, do not classify a key purely by which file it sits in. **The property name and who defines its meaning** are the distinguishing criteria.

For example, `spring.jpa.properties.hibernate.jdbc.batch_size` is a Spring Boot configuration key; the `hibernate.jdbc.batch_size` portion is the property forwarded to Hibernate. It does not become a standard JPA property simply because it is written in Spring Boot application configuration.

## 2. Standard Configuration Properties: The Shared Jakarta Persistence Contract

A property belongs to the standard set when the Jakarta Persistence specification defines it and compliant providers are expected to process it per specification rules. In Jakarta Persistence 3.x, many standard properties use the `jakarta.persistence.` prefix.

Representative groups:

| Group | Standard Name | Role |
|---|---|---|
| JDBC connection | `jakarta.persistence.jdbc.driver` | JDBC driver class name when connecting with JDBC details |
| JDBC connection | `jakarta.persistence.jdbc.url` | JDBC URL |
| JDBC connection | `jakarta.persistence.jdbc.user` | Database username |
| JDBC connection | `jakarta.persistence.jdbc.password` | Database password |
| Schema generation | `jakarta.persistence.schema-generation.database.action` | Selects schema creation/drop action in the database |
| DDL script generation | `jakarta.persistence.schema-generation.scripts.action` | Selects DDL script generation action |
| Schema source | `jakarta.persistence.schema-generation.create-source` | Selects source used when creating schema, e.g., metadata or scripts |
| Schema source | `jakarta.persistence.schema-generation.drop-source` | Selects source used when dropping schema |
| Validation | `jakarta.persistence.validation.mode` | Controls Bean Validation mode during validation integration |
| Timeout (hint) | `jakarta.persistence.query.timeout` | Query execution timeout hint, usually in milliseconds |
| Timeout (hint) | `jakarta.persistence.lock.timeout` | Lock wait timeout hint, in milliseconds |

**Note on scope:** `jakarta.persistence.query.timeout` and `jakarta.persistence.lock.timeout` are also used as *query hints* at runtime. Standardization of a hint name does not guarantee every database/driver supports and enforces timeouts identically. Depending on specification and provider, unsupported hints may be ignored.

Other standard mechanisms are declared as **XML elements**, not necessarily properties named `jakarta.persistence.*`. For example:

| Element in `persistence.xml` | Meaning |
|---|---|
| `<persistence-unit name="...">` | Names the PU |
| `<provider>` | Selects the `PersistenceProvider` implementation class |
| `<jta-data-source>` / `<non-jta-data-source>` | Specifies the appropriate managed connection source |
| `<class>` | Registers an entity class |
| `<mapping-file>` | Declares an XML ORM mapping document |
| `<shared-cache-mode>` | Standard shared cache policy |
| `<validation-mode>` | Bean Validation mode |
| `<properties>` / `<property>` | Where name–value pairs are declared |

In other words, **the structure of `persistence.xml` itself is defined by the JPA specification**, even though some `<property>` entries inside may be provider extensions.

### 2.1. Standard Configuration Example in `persistence.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             version="3.1">

    <persistence-unit name="shopPU"
                      transaction-type="RESOURCE_LOCAL">

        <class>com.example.domain.Customer</class>
        <exclude-unlisted-classes>true</exclude-unlisted-classes>

        <shared-cache-mode>NONE</shared-cache-mode>
        <validation-mode>AUTO</validation-mode>

        <properties>
            <property name="jakarta.persistence.jdbc.driver"
                      value="org.postgresql.Driver"/>
            <property name="jakarta.persistence.jdbc.url"
                      value="jdbc:postgresql://localhost:5432/shop"/>

            <property name="jakarta.persistence.schema-generation.database.action"
                      value="none"/>
        </properties>
    </persistence-unit>
</persistence>
~~~

Points to note:

1. `<persistence>`, `<persistence-unit>`, `<class>`, `<shared-cache-mode>`, and `<properties>` are elements of the standard format.
2. `jakarta.persistence.jdbc.*` and `jakarta.persistence.schema-generation.database.action` are standard property names.
3. `org.postgresql.Driver` and the JDBC URL string describe **a specific driver/database**; having a standard property name does not mean the connection value works on every DB.
4. The config uses `RESOURCE_LOCAL` to illustrate Java SE bootstrap. In a JTA/container environment, datasource declarations and transaction management may differ.
5. Username and password are intentionally omitted from the example XML. In real applications, supply sensitive credentials via the deployment environment's secure configuration mechanism.

`version="3.1"` here is an example for Jakarta Persistence 3.1. In real deployments, choose compatible XML schema, API, and provider versions; do not bump the XML version by guessing property names.

### 2.2. Standard Schema Generation Configuration Example

~~~xml
<properties>
    <property name="jakarta.persistence.schema-generation.database.action"
              value="none"/>

    <property name="jakarta.persistence.schema-generation.scripts.action"
              value="create"/>

    <property name="jakarta.persistence.schema-generation.scripts.create-target"
              value="schema-create.sql"/>
</properties>
~~~

The intent here is **not executing DDL against the database** (`database.action=none`) while asking the provider to generate a schema creation script. Common standard action values are `none`, `create`, `drop`, and `drop-and-create`; not every vendor option belongs to the standard value set.

With `create-source` or `drop-source`, you can also control DDL generation sources from metadata and/or scripts per the specification. Script paths, formatting, and DDL handling depend on deployment context, provider, and database.

Automatic schema generation is usually suitable only for learning, testing, or controlled environment provisioning. For production schemas, many projects use migration tools like Flyway or Liquibase to version changes.

## 3. Provider-Specific Properties: Extensions Not Portable by Default

A *provider* is a JPA implementation such as Hibernate ORM or EclipseLink. Alongside standard APIs, providers supply vendor-specific properties to enable features or tune performance.

### 3.1. Hibernate Examples

| Hibernate Property | Common Purpose |
|---|---|
| `hibernate.dialect` | Tunes SQL generation to the database dialect; modern Hibernate versions can often auto-detect it |
| `hibernate.show_sql` | Prints SQL to standard output, primarily for development |
| `hibernate.format_sql` | Formats printed/logged SQL for readability |
| `hibernate.jdbc.batch_size` | Configures batching for eligible JDBC operations |
| `hibernate.order_inserts` | Orders INSERTs to increase batching opportunities |
| `hibernate.order_updates` | Orders UPDATEs in a way beneficial for batching |
| `hibernate.default_batch_fetch_size` | Sets default size for certain batch-fetching operations |
| `hibernate.generate_statistics` | Collects Hibernate operational statistics |
| `hibernate.hbm2ddl.auto` | Controls Hibernate schema actions such as `validate`, `update`, `create` |
| `hibernate.cache.use_second_level_cache` | Controls second-level cache behavior per Hibernate configuration |

Example in the same PU:

~~~xml
<properties>
    <property name="jakarta.persistence.jdbc.url"
              value="jdbc:postgresql://localhost:5432/shop"/>

    <property name="hibernate.jdbc.batch_size"
              value="30"/>
    <property name="hibernate.order_inserts"
              value="true"/>
    <property name="hibernate.show_sql"
              value="false"/>
</properties>
~~~

The JDBC URL line is a **standard JPA property**; the three `hibernate.*` lines are **Hibernate-specific properties**. They can coexist inside `<properties>` because the XML structure simply specifies where name/value pairs are passed to the provider. **Placement inside XML does not turn Hibernate extensions into JPA standards.**

Vendor keys can change or carry different meanings across versions. For example, batch size is an optimization preference, not a guarantee every `INSERT` will be batched: ID generation strategy, statement type, driver, and mapping can all affect the actual outcome.

### 3.2. EclipseLink Examples

| EclipseLink Property | Common Purpose |
|---|---|
| `eclipselink.target-database` | Configures the database platform EclipseLink targets |
| `eclipselink.logging.level` | Sets EclipseLink's logging level |
| `eclipselink.ddl-generation` | Configures DDL create/drop via EclipseLink's mechanism |
| `eclipselink.weaving` | Tunes weaving/enhancement supporting ORM features |
| `eclipselink.jdbc.batch-writing` | Tunes JDBC write batching via EclipseLink's mechanism |

Example:

~~~xml
<properties>
    <property name="jakarta.persistence.jdbc.url"
              value="jdbc:postgresql://localhost:5432/shop"/>

    <property name="eclipselink.logging.level"
              value="FINE"/>
    <property name="eclipselink.ddl-generation"
              value="none"/>
</properties>
~~~

`eclipselink.*` names do not map one-to-one to `hibernate.*` names. Two providers may offer features serving similar goals, yet values, algorithms, limits, and conditions differ. When switching providers, select matching settings based on the target version's documentation.

### 3.3. General Comparison Table

| Criterion | Standard JPA Properties | Provider-Specific Properties |
|---|---|---|
| Defined by | JPA/Jakarta Persistence specification | Maintainers of Hibernate, EclipseLink, etc. |
| Common prefix | `jakarta.persistence.*` in Jakarta Persistence 3.x | `hibernate.*`, `eclipselink.*`, etc. |
| Portability | Standardized within specification scope | Must be addressed when switching providers |
| Feature scope | Connections, validation, schema generation, hints, and spec-defined capabilities | Batching tuning, logging, dialect, cache, schema tools, and proprietary capabilities |
| Behavior guarantee | Per specification semantics, subject to spec-allowed support conditions | Per vendor version and documentation |
| When upgrading | Check JPA API/specification version | Also check provider upgrade guides |
| When switching providers | Likely able to keep many standard names and values | Must review, replace, or remove |

Do not infer that **"standard" means "identical effects on every database"**. For instance, DDL syntax, locking, and timeouts are still influenced by the database, driver, and areas of flexibility in the specification.

## 4. Distinguishing Standard Names, Legacy Names, and Framework Names

### 4.1. `javax.persistence.*` vs. `jakarta.persistence.*`

A major source of confusion is the namespace transition from Java Persistence API / JPA 2.x to Jakarta Persistence 3.x:

~~~text
JPA 2.x (Java EE / javax)
    javax.persistence.jdbc.url
    javax.persistence.schema-generation.database.action
    javax.persistence.query.timeout

Jakarta Persistence 3.x (Jakarta EE / jakarta)
    jakarta.persistence.jdbc.url
    jakarta.persistence.schema-generation.database.action
    jakarta.persistence.query.timeout
~~~

Similarly, entity and `EntityManager` code in the new generation uses `jakarta.persistence.Entity` and `jakarta.persistence.EntityManager` instead of `javax.persistence.*`.

What you must do is **align APIs, provider libraries, and configuration to the same generation**. Do not mix namespaces because legacy keys may no longer be recognized, or may only work via specific compatibility mechanisms. Properties like `hibernate.*` or `eclipselink.*` do not change prefixes to `jakarta.persistence.*` during upgrades.

### 4.2. Spring Boot Properties Are Not Standard JPA Properties

Example Spring Boot `application.properties`:

~~~properties
spring.datasource.url=jdbc:postgresql://localhost:5432/shop
spring.datasource.username=shop_app
spring.datasource.hikari.maximum-pool-size=20

spring.jpa.properties.hibernate.jdbc.batch_size=30
spring.jpa.properties.hibernate.order_inserts=true
spring.jpa.hibernate.ddl-auto=validate
~~~

Classification:

- `spring.datasource.*`: **Spring Boot** application configuration for setting up the `DataSource`.
- `spring.datasource.hikari.maximum-pool-size`: HikariCP pool configuration through Spring Boot.
- `spring.jpa.properties.hibernate.jdbc.batch_size`: **Spring Boot** key with a mechanism forwarding `hibernate.jdbc.batch_size` to Hibernate.
- `spring.jpa.hibernate.ddl-auto`: **Spring Boot convenience configuration for Hibernate**; not `jakarta.persistence.schema-generation.database.action`.

Therefore, read documentation for the right layer. A valid key in `application.properties` is not necessarily a key you can copy verbatim into `persistence.xml`, and vice versa.

### 4.3. `DataSource`/Connection Pool Is a Separate Layer

For instance:

~~~xml
<persistence-unit name="shopJtaPU" transaction-type="JTA">
    <jta-data-source>java:comp/env/jdbc/ShopDS</jta-data-source>
    <!-- Entities, mapping, and other properties -->
</persistence-unit>
~~~

`<jta-data-source>` is a standard element pointing to an environment-supplied connection source, yet configuring pool size, borrow timeouts, and connection limits belongs to the container/pool/framework. There is no rule saying "every pool option has a `jakarta.persistence.*` counterpart".

Once connection management is handed over to the container, evaluate whether `jakarta.persistence.jdbc.url`, `user`, or `password` should be included at all; avoid configuring two conflicting sources. Connection precedence follows the deployment environment and provider in use.

## 5. How the Provider Reads Persistence Unit Configuration

A JPA program can pass properties to the provider through multiple channels:

1. `persistence.xml`: static declaration and selecting a PU by name.
2. Property map passed when creating `EntityManagerFactory` via `Persistence.createEntityManagerFactory(...)` in Java SE bootstrap.
3. Container/framework configuration: translating settings into PU, datasource, transaction manager, or provider properties.
4. Certain settings/hints can be applied at the `EntityManager` or `Query` level when permitted by the API.

Example passing settings at bootstrap:

~~~java
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.Persistence;

import java.util.HashMap;
import java.util.Map;

public class JpaBootstrap {
    public static EntityManagerFactory createFactory() {
        String password = System.getenv("SHOP_DB_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException(
                    "Missing SHOP_DB_PASSWORD environment variable");
        }

        Map<String, Object> overrides = new HashMap<>();

        // Standard Jakarta Persistence properties
        overrides.put("jakarta.persistence.jdbc.user", "shop_app");
        overrides.put("jakarta.persistence.jdbc.password", password);

        // Hibernate-specific property (only use when Hibernate is selected)
        overrides.put("hibernate.jdbc.batch_size", "30");

        return Persistence.createEntityManagerFactory(
                "shopPU", overrides);
    }
}
~~~

The snippet assumes `shopPU` already has a compatible URL/driver configured and uses `RESOURCE_LOCAL` bootstrap. When the application shuts down, call `EntityManagerFactory.close()` at the appropriate lifecycle point.

Normally, properties passed at bootstrap can override corresponding values in XML per JPA rules; however, how settings from frameworks, external config sources, and vendor utilities merge depends on the environment. Do not assume one universal precedence order across every configuration layer of every product.

### Distinguishing PU-Level Settings from Query Hints

Some standard keys also appear as hints adjusting query behavior:

~~~java
var customers = entityManager
        .createQuery("SELECT c FROM Customer c", Customer.class)
        .setHint("jakarta.persistence.query.timeout", 2_000)
        .getResultList();
~~~

Here `jakarta.persistence.query.timeout` is a standard hint name attached to a specific query, with duration in milliseconds. The provider or database may not support it fully, so verify behavior and observe actual timeouts. This is a query-scoped setting; it is not automatically a default PU configuration affecting every query.

## 6. Decision Scenarios: Same Need, Two Ways to Configure

### 6.1. Need: Controlling DDL

**Standard JPA way:**

~~~xml
<property name="jakarta.persistence.schema-generation.database.action"
          value="create"/>
~~~

**Hibernate-specific way:**

~~~xml
<property name="hibernate.hbm2ddl.auto"
          value="create"/>
~~~

Both aim at schema generation, yet **they follow different configuration contracts**. Hibernate also has vendor choices like `validate` and `update`; do not pass those values verbatim into the standard action property expecting them to be understood.

**Avoid declaring both schema generation mechanisms with conflicting actions**, such as standard requesting `none` while vendor requests `update`. How providers resolve conflicts between settings is not a portable policy; pick one primary approach, verify the version, and test in a suitable environment.

### 6.2. Need: Viewing Generated SQL

~~~xml
<property name="hibernate.show_sql" value="true"/>
<property name="hibernate.format_sql" value="true"/>
~~~

This is a Hibernate observability feature—**there is no corresponding standard pair `jakarta.persistence.show_sql` and `jakarta.persistence.format_sql` in JPA**. If using EclipseLink, choose its own logging tools/configuration. When debugging real applications, logging SQL and parameters must comply with sensitive-data policies.

### 6.3. Need: Optimizing Batch Inserts

~~~xml
<property name="hibernate.jdbc.batch_size" value="50"/>
<property name="hibernate.order_inserts" value="true"/>
~~~

These two properties can help Hibernate reduce JDBC round-trips when eligible. They do not dictate how many times `persist()` is called and do not turn one transaction into 50 transactions. If switching providers, find the new provider's batching options, then measure SQL counts/round-trips and performance with real data.

### 6.4. Need: Enabling Bean Validation

~~~xml
<validation-mode>AUTO</validation-mode>
~~~

This is a standard element in `persistence.xml`. Where applicable, `AUTO` enables Bean Validation integration per the specification if a validation provider is present; `CALLBACK` and `NONE` are the other standard modes. Validation mode is not the same as SQL `NOT NULL` rules or database schema generation.

## 7. How to Identify an Unfamiliar Property in a Project

When reading an unfamiliar configuration line, check in order:

1. **Where is it declared?** `persistence.xml`, `application.properties`, container config, or `setHint` code?
2. **Who defines the key name?** The Jakarta Persistence specification, Hibernate docs, EclipseLink, Spring Boot, HikariCP, or another library?
3. **Does the name match the version in use?** Especially `javax.persistence.*` vs. `jakarta.persistence.*` or changes across Hibernate versions.
4. **What is its effective scope?** Entire PU/`EntityManagerFactory`, datasource, transaction, `EntityManager`, or a single query?
5. **What are the accepted values and defaults?** Do not guess because it resembles another vendor's key.
6. **Is it portable or does it require special support?** A standard name can still face database/driver limits; a vendor key only works in the matching provider.

If documentation loosely refers to a "JPA property", verify whether it truly belongs to the specification or is simply a vendor setting passed through JPA.

### Some Common Configuration Mistakes

| Symptom | Causes to Consider | How to Check |
|---|---|---|
| Batching option stops working after switching providers | Still keeping `hibernate.jdbc.batch_size` when no longer using Hibernate | Consult current provider docs; remove or replace property |
| Schema unexpectedly modified at runtime | JPA and vendor schema-generation settings overlap or dangerous action selected | Check both `jakarta.persistence.schema-generation.*` and `hibernate.hbm2ddl.auto`/equivalent |
| Key set but seemingly ignored by provider | Typo, wrong namespace, wrong scope, or unsupported key | Check version-specific docs, enable configuration logging, and inspect results |
| Upgraded to Jakarta Persistence 3.x and old config is ignored | Still using `javax.persistence.*` prefix in an environment without compatibility mapping | Align API namespaces, XML, and standard property names |
| Pool size does not increase despite editing JPA property | Adjusting the wrong layer (ORM instead of DataSource/pool) | Inspect the actual pool configuration in use, e.g., HikariCP |
| Query timeout does not behave as expected | Provider, driver, or database does not enforce timeout as anticipated | Check hint support and test real timeout behavior |
| Using `create` or `update` on a database with existing data | Assuming all schema/migration mechanisms behave the same | Use controlled schema migration workflows in real environments |

### If Switching from Hibernate to EclipseLink

Suppose a PU currently has:

~~~xml
<properties>
    <property name="jakarta.persistence.jdbc.url"
              value="jdbc:postgresql://localhost:5432/shop"/>
    <property name="jakarta.persistence.jdbc.user"
              value="shop_app"/>
    <property name="jakarta.persistence.schema-generation.database.action"
              value="none"/>

    <property name="hibernate.show_sql" value="true"/>
    <property name="hibernate.jdbc.batch_size" value="30"/>
    <property name="hibernate.hbm2ddl.auto" value="validate"/>
</properties>
~~~

How to analyze it:

- The three `jakarta.persistence.*` keys are spec-defined settings; they can be kept in a compliant new provider environment after verifying connectivity and actual support.
- The three `hibernate.*` keys are Hibernate-dependent; evaluate matching requirements in EclipseLink rather than mechanically swapping prefixes.
- Beyond properties, also review `<provider>`, libraries on the classpath/module path, bootstrap method, vendor annotations/extensions, and SQL differences. Changing keys alone does not prove the application is fully portable.

You can group settings by purpose directly inside the file:

~~~xml
<properties>
    <!-- Jakarta Persistence standard -->
    <property name="jakarta.persistence.schema-generation.database.action"
              value="none"/>

    <!-- Hibernate-only; review when changing providers -->
    <property name="hibernate.jdbc.batch_size" value="30"/>
    <property name="hibernate.generate_statistics" value="false"/>
</properties>
~~~

Comments placed next to vendor sections help maintainers spot dependencies without guessing from the filename.

## 8. Self-Check Exercises

### Exercise 1: Classify Each Line

Given these keys:

~~~properties
jakarta.persistence.jdbc.url=jdbc:postgresql://localhost:5432/shop
hibernate.show_sql=true
eclipselink.weaving=false
spring.datasource.hikari.maximum-pool-size=10
jakarta.persistence.schema-generation.database.action=none
spring.jpa.properties.hibernate.jdbc.batch_size=25
~~~

Classification:

| Line | Conclusion |
|---|---|
| `jakarta.persistence.jdbc.url` | Standard Jakarta Persistence property |
| `hibernate.show_sql` | Hibernate-specific property |
| `eclipselink.weaving` | EclipseLink-specific property |
| `spring.datasource.hikari.maximum-pool-size` | Spring Boot property configuring HikariCP |
| `jakarta.persistence.schema-generation.database.action` | Standard Jakarta Persistence property |
| `spring.jpa.properties.hibernate.jdbc.batch_size` | Spring Boot key forwarding a Hibernate-specific property to the provider |

### Exercise 2: Predict Portability

A PU uses Hibernate and has only these keys:

~~~xml
<property name="jakarta.persistence.jdbc.url" value="jdbc:h2:mem:demo"/>
<property name="hibernate.format_sql" value="true"/>
~~~

Question: when replacing Hibernate with another Jakarta Persistence-compliant provider, can both be kept unchanged?

**Suggested answer:** `jakarta.persistence.jdbc.url` is a standard property name, though the JDBC URL and driver must still be valid for the environment; `hibernate.format_sql` is an extension that the new provider is not obligated to process. Look up the new provider's logging configuration if formatted SQL is still desired.

### Exercise 3: Identify Scope

A developer sets `spring.datasource.hikari.maximum-pool-size=20` and claims this means "JPA limits concurrent entities to at most 20".

**Explanation:** This property configures HikariCP's maximum pool size via Spring Boot. It governs connection pooling, not how many entities a persistence context is allowed to manage.

## 9. Principles to Remember

- **The JPA specification defines the contract; providers implement the contract and may add extensions.**
- **`persistence.xml` is a standard format**, yet `name=value` pairs inside `<properties>` can be either standard or vendor-specific.
- **Namespaces must match the API generation:** `javax.persistence.*` normally belongs to JPA 2.x; `jakarta.persistence.*` belongs to Jakarta Persistence 3.x.
- **Do not mix scopes:** Spring Boot properties, DataSource/pool settings, JPA, providers, and query hints serve different roles.
- **Portability requires checking names, values, versions, and execution platforms.** Standard keys reduce lock-in, but do not eliminate all differences across providers and databases.
- **When changing providers, keep standard settings where valid and audit every extension**, especially schema generation, batching, caching, and logging.

Classifying properties from the start makes a Persistence Unit far easier to maintain: you know which settings are the shared Jakarta Persistence contract, which optimize the current provider, and what must change when upgrading or migrating systems.
