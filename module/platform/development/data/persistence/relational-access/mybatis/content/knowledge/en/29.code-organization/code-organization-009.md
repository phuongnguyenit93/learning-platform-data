# Choosing a Target Runtime and Generated Code Dependencies

MyBatis Generator helps create models and data-access code from database metadata. However, "the Java files generated" does not mean the application already has a working data-access layer. The output code still depends on the target runtime, imported libraries, XML resources, build setup, and mapper registration mechanism.

In code organization, this choice must be made before generating code at scale: do you want traditional XML-style mappers, a leaner CRUD set, or mappers using MyBatis Dynamic SQL? At the same time, you must separate dependencies for **running the generator tool** from dependencies for **compiling and running the generated code**.

This guide uses MyBatis Generator, commonly abbreviated MBG, as context. Specific capabilities and version requirements must be verified against the exact version set chosen by your project; never assume defaults from another example configuration.

## 1. Target runtime defines the contract of the generated code

In MBG configuration, the `targetRuntime` attribute on `context` chooses the code family the generator produces.

```xml
<context id="orderPersistence" targetRuntime="MyBatis3">
  <!-- connection configuration and component generators -->
</context>
```

It governs:

- Which kinds of models and mappers are created.
- Whether XML, annotations, or a DSL are used.
- How query predicates are expressed.
- Names and signatures of generated methods.
- Which libraries are required to compile and run the generated output.
- Which configuration options or generator plugins make sense for that output.

The target runtime is not a Java runtime selected by a name like `Java17`, nor is it a Spring Boot version. Setting `targetRuntime="MyBatis3"` does not mean MBG configures datasources, transaction managers, or mapper scanning for the application.

## 2. Distinguish four easily confused concepts

| Concept | Question answered |
|---|---|
| MyBatis Generator version | Which tool is reading the schema and generating files? |
| Target runtime | Which family of models/mappers/APIs is generated? |
| Application library versions | Which MyBatis/Dynamic SQL/integration versions compile and run the output? |
| Java/Kotlin toolchain | Which compiler and runtime support the syntax, APIs, and annotations in the generated code? |

For instance, the generator may run in a separate build environment while the application targets a different toolchain. That works only if the output truly matches the application toolchain and selected library set.

Do not treat the generator tool version as the MyBatis version under a rule that "both numbers must match." These are separate artifacts with independent release cycles and compatibility matrices.

## 3. Common runtime choices

| Target runtime | Output characteristics | When worth considering |
|---|---|---|
| `MyBatis3` | Code following traditional MyBatis style; supports CRUD and Example-style criteria per config | Project already uses XML mappers or wants traditional, easily traceable SQL/mapping |
| `MyBatis3Simple` | Leaner code family without the full Example-based API of `MyBatis3` | Simple table operations while limiting generated code surface |
| `MyBatis3DynamicSql` | Models, mappers, and support classes using the MyBatis Dynamic SQL library | Want to build predicates in Java using a DSL and accept that dependency |
| `MyBatis3Kotlin` | Code family tailored for Kotlin and corresponding Dynamic SQL usage | Application has a Kotlin toolchain and intentionally uses Kotlin APIs |

This table describes selection guidance and does not replace inspecting the output of your specific MBG version. Supported options and exact signatures can vary across versions and configurations.

Declare `targetRuntime` explicitly. When omitted, the default depends on the tool version; relying on defaults makes configurations hard to evaluate during upgrades.

## 4. MyBatis3: traditional mappers and Example types

With `MyBatis3`, you can configure Java clients for XML mappers or other formats supported by the runtime/version.

A typical XML configuration:

```xml
<generatorConfiguration>
  <properties resource="generator.properties"/>

  <context id="orderXml"
           targetRuntime="MyBatis3"
           defaultModelType="flat">
    <jdbcConnection
        driverClass="org.postgresql.Driver"
        connectionURL="${jdbc.url}"
        userId="${jdbc.user}"
        password="${jdbc.password}"/>

    <javaModelGenerator
        targetPackage="example.order.generated.model"
        targetProject="target/generated-sources/mybatis"/>

    <sqlMapGenerator
        targetPackage="mapper.generated.order"
        targetProject="target/generated-resources/mybatis"/>

    <javaClientGenerator
        type="XMLMAPPER"
        targetPackage="example.order.generated.mapper"
        targetProject="target/generated-sources/mybatis"/>

    <table tableName="purchase_order"
           domainObjectName="PurchaseOrder"/>
  </context>
</generatorConfiguration>
```

This is an illustrative configuration: `generator.properties`, output directories, schemas, and drivers must be supplied appropriately in the actual build environment. Never commit real passwords in version-controlled configuration files.

Points to distinguish:

- `targetRuntime` selects the overall code family.
- `type="XMLMAPPER"` chooses the Java client format within a runtime that supports it.
- `defaultModelType="flat"` controls model organization; it does not substitute for runtime choice.
- `sqlMapGenerator` produces XML resources, whereas `javaClientGenerator` produces Java client/mapper code.

With Example-based setups, generated code can include classes like `PurchaseOrderExample` for building predicates. Never treat `Example` as a required public API request DTO. It is part of the generated data-access contract and can stay confined within the persistence layer.

## 5. MyBatis3Simple: intentionally choosing a smaller API

`MyBatis3Simple` fits when you want a more compact operation set without generating the full Example capabilities of the complete traditional runtime.

The benefit can be fewer classes and methods to manage. The trade-off is that ungenerated operations must be provided by handwritten code or another mechanism.

Before choosing it, inspect the output on a representative table:

- Does it include all needed read/write operations?
- How are composite keys or large columns represented?
- Does the mapper use XML or annotations under that config?
- Are the options you plan to enable supported by that runtime?

Do not pick a runtime merely because its name is shorter and assume Example-based methods still exist. Conversely, there is no need for the full runtime if the application only uses basic CRUD and writes all business queries separately.

## 6. MyBatis3DynamicSql: generated code built on a DSL

With `MyBatis3DynamicSql`, output typically consists of models, mappers, and support classes describing tables and columns for MyBatis Dynamic SQL. It does not rely on the same Example class model and auto-generated XML mappers as traditional configurations.

Configuration for this approach can look like:

```xml
<context id="orderDynamicSql" targetRuntime="MyBatis3DynamicSql">
  <jdbcConnection
      driverClass="org.postgresql.Driver"
      connectionURL="${jdbc.url}"
      userId="${jdbc.user}"
      password="${jdbc.password}"/>

  <javaModelGenerator
      targetPackage="example.order.generated.model"
      targetProject="target/generated-sources/mybatis"/>

  <javaClientGenerator
      targetPackage="example.order.generated.mapper"
      targetProject="target/generated-sources/mybatis"/>

  <table tableName="purchase_order"
         domainObjectName="PurchaseOrder"/>
</context>
```

This is a `context` block inside a complete MBG configuration. With this runtime, do not add `sqlMapGenerator` expecting the same set of XML files as `MyBatis3`. The Java client shape is governed by the runtime; do not copy all XML-mapper config attributes assuming they retain the same effect.

A call might look like this once models and column metadata are generated:

```java
import static example.order.generated.mapper
    .PurchaseOrderDynamicSqlSupport.status;
import static example.order.generated.mapper
    .PurchaseOrderDynamicSqlSupport.tenantId;
import static org.mybatis.dynamic.sql.SqlBuilder.isEqualTo;

List<PurchaseOrder> orders = mapper.select(c ->
    c.where(tenantId, isEqualTo(currentTenantId))
     .and(status, isEqualTo("PAID"))
);
```

Always read the actual signatures of the mappers generated for your project's version set. Never assume from this example that column names, package names, or every method will always look identical.

The DSL still requires MyBatis, parameter binding, and the database to execute SQL. It is not a standalone database engine, does not automatically inject tenant predicates, and does not replace execution-plan inspection.

## 7. Kotlin is a toolchain choice, not just a file extension change

If selecting `MyBatis3Kotlin`, the project must intentionally support the corresponding Kotlin output and APIs. Relevant factors include:

- Kotlin compiler and build configuration.
- Compatible Kotlin standard library.
- MyBatis Dynamic SQL and Kotlin APIs used by the output.
- Interoperability between Java and Kotlin code if the application uses both.
- Compilation ordering between generated sources and handwritten code.

Do not pick the Kotlin runtime in a Java-only project and try to patch import errors individually. It represents a change in generated API surface and build toolchain.

Conversely, a Kotlin application is not forced to generate every mapper with the Kotlin runtime. Java-generated code can still be used if suitable, though you should evaluate API ergonomics and maintenance cost rather than choosing solely by application language.

## 8. Choose a runtime based on how the team works

You can use these questions:

| Question | Impact on selection |
|---|---|
| Is most business SQL already in XML? | Keeping a familiar runtime/style reduces transition costs |
| Does the team want to compose predicates via Java DSL? | Dynamic SQL is worth trialing on a small scope |
| Only basic CRUD needed, with custom business queries written separately? | A leaner runtime may suffice |
| Does the project have a stable Kotlin toolchain? | Provides grounds to evaluate the Kotlin runtime |
| Are many custom generator plugins used? | Verify which outputs each plugin supports |
| Does handwritten code heavily depend on Example classes? | Switching runtimes may require refactoring caller layers |
| Are audit, tenant, or optimistic-locking rules required? | Must be designed and tested explicitly; never assume a runtime supplies them |

There is no single optimal runtime for every project. Choose based on the output you want to consume, maintainability, and verified library sets.

Generating CRUD also never produces a domain model by itself. State transitions, tenant filters, version checks, and join/aggregation queries must still be designed intentionally.

## 9. Separate generator-tool dependencies from application dependencies

A helpful mental model:

```text
Generator execution environment
  MyBatis Generator
  JDBC driver for introspection
  Custom generator plugins if any
  Configuration and privileges to read metadata/schema
       |
       v
Generated Java/Kotlin/XML files
       |
       v
Application build and runtime environment
  Compiler/toolchain
  MyBatis
  Dynamic SQL if output uses it
  Spring integration if the app uses it
  Runtime JDBC driver and datasource
```

You do not need `mybatis-generator-core` on the application runtime classpath merely because outputs were generated by MBG. Typically, the generator is a build plugin or separate task.

The JDBC driver may appear in both environments for two distinct purposes: the generator needs it to read metadata, and the application needs it to connect at runtime. Declaring the driver on one classpath does not ensure the other classpath sees it.

Build plugins can use isolated classloaders and dependency blocks. When hitting a `ClassNotFoundException` for a driver during generation, inspect the classpath of the generator task itself, not just the application's dependency tree.

## 10. Build a dependency matrix from output imports and resources

| Dependency/component | When required |
|---|---|
| `org.mybatis:mybatis` | Mapper code, annotations, binding, and MyBatis runtime |
| `org.mybatis.dynamic-sql:mybatis-dynamic-sql` | Output imports and calls MyBatis Dynamic SQL APIs |
| MyBatis-Spring or matching MyBatis Spring Boot starter | Application needs Spring mapper/session/transaction integration |
| Vendor JDBC driver | Database connectivity and JDBC/vendor types in use |
| Kotlin compiler/stdlib | Kotlin output or related Kotlin APIs |
| Imported annotation libraries | Output contains annotations absent from the target toolchain |
| Annotation processor such as Lombok | Generator plugin emits code relying on that processor |
| Custom generator plugins | Needed during generation; becomes an app dependency only if output also calls plugin APIs |

These coordinates identify artifact roles rather than prescribing a "latest" version. The project must pick concrete versions from a verified compatibility matrix and its dependency management setup.

For example, Dynamic SQL output requires a matching dependency such as:

```xml
<dependency>
  <groupId>org.mybatis.dynamic-sql</groupId>
  <artifactId>mybatis-dynamic-sql</artifactId>
  <version>${mybatis-dynamic-sql.version}</version>
</dependency>
```

The version property must be defined in the project. Never treat an example with an undefined placeholder as a complete configuration.

If a starter or BOM already provides MyBatis, verify the resolved version rather than adding duplicate declarations hoping the build picks the right one.

## 11. Annotations can shift toolchain requirements

Generated code may contain annotations added by configuration or plugins, such as a `Generated` annotation, nullability annotations, or Lombok.

Verify the exact imports:

```text
javax.annotation....
javax.annotation.processing....
jakarta.annotation....
lombok....
```

These packages are not interchangeable automatically just because the annotation names match. The Java compiler, module setup, and dependencies must provide the exact imported types.

When compiling with a specific `release` level, the code may only use APIs present in that target or explicitly supplied libraries. A generator running successfully on a newer JDK does not prove its output compiles under the application's `release` target.

If a plugin generates Lombok annotations, configure annotation processing in both the build and IDEs. Never edit every generated class to add getters manually just because the build pipeline is not running the processor properly.

## 12. Generated sources must integrate properly into the build

Given illustrative paths:

```text
 target/generated-sources/mybatis
 target/generated-resources/mybatis
```

The build must recognize:

- Generated Java/Kotlin sources in the appropriate source set.
- Mapper XML inside packaged resources.
- Execution order placing generation before compilation if the pipeline regenerates code during builds.
- Clean checkout builds and CI environment execution.

Some plugins register source directories automatically; others require extra configuration steps. Verify actual tool behavior instead of relying solely on files showing up in an IDE.

A common bug is an IDE recognizing generated source directories via local settings while CI fails to compile them. Conversely, Java may compile while XML mappers never reach the JAR, causing runtime errors when statements cannot be found.

If XML mapper configuration creates resources under `mapper/generated/order`, Spring-integrated apps may need path patterns matching actual packaging. Inspect resources inside the final packaged artifact, not just the source tree.

## 13. Generated mappers still need to be registered

For XML mapper code:

```text
Mapper interface
  + namespace/statement ID in XML
  + loaded XML resource
  + right SqlSessionFactory
  -> mapper call executes
```

For annotation/provider-based mappers, having no generated XML does not mean registration is unnecessary. The interface must still be discovered and registered with the right MyBatis factory or integration.

In Spring, `@MapperScan` or an equivalent mechanism must cover the right packages. With multiple datasources, mappers must bind to the proper session factory/template.

Do not assume every mapper produced by MBG carries a specific Spring stereotype annotation. Check the generated output and your application's scanning setup.

`Invalid bound statement` can point to missing resources, mismatched namespaces, method names, or registration issues—not necessarily the wrong target runtime.

## 14. Separate generated scope from handwritten scope

One layout can be:

```text
order/
  generated/
    model/
    mapper/
  persistence/
    OrderRepositoryAdapter
    OrderCustomQueryMapper
  query/
    OrderSearchCriteria
    OrderListRow
```

Or use a separate module or source set for generated code. The goal is knowing which files may be regenerated and which files the team owns directly.

Never assume tools will safely merge every manual Java or XML modification. Merge behavior depends on runtime, plugins, overwrite settings, and configured merge strategies.

A lower-risk approach is:

- Separate handwritten mappers and adapters from the regeneration area.
- Never insert business logic directly into generator-managed methods.
- Review diffs after regenerating.
- Audit and remove obsolete generated files through an intentional process.

Removing a table from config does not necessarily delete files generated in previous runs. Stale files can still compile and mislead developers into thinking an API belongs to the current schema.

## 15. Keep runtime choices from leaking too far beyond persistence

If a service exposes `PurchaseOrderExample` or a generated DSL completer directly, the service becomes coupled to the chosen generator runtime.

That can be acceptable in small apps, provided you understand the cost of switching runtimes later. An alternative is having the service accept use-case criteria:

```java
public record OrderSearchCriteria(
    Long tenantId,
    String status,
    int limit
) {
}
```

An adapter or query service translates criteria into Example objects, DSL calls, or XML mapper parameters. Results can be mapped into stable use-case projections.

You do not have to wrap every CRUD method in a pass-through class if there is no clear benefit. Boundaries should reduce meaningful coupling, such as enforcing tenant isolation and keeping read API shapes stable.

Generated methods are typically table-oriented. Join queries, reports, and business commands can still be written normally in MyBatis alongside generated code.

## 16. Switching runtimes is an API change, not just flipping one property

When migrating from `MyBatis3` to `MyBatis3DynamicSql`, examine:

| Changed area | Question |
|---|---|
| Predicates | Which API will replace Example-based code? |
| Mapper methods | How do actual method names, parameters, and return types change? |
| Null/not-found | How do signatures and callers express absent results? |
| Models | Do legacy key/BLOB classes or structures still exist? |
| Resources | Which old XML files must stay loaded, and which become obsolete? |
| Dependencies | Which libraries does the new output import? |
| Generator plugins | Do plugins support the new runtime and expected output? |
| Tests | Do queries, mappings, transactions, and writes remain accurate? |

Do not generate the new runtime into the same packages/output directory as the old runtime, letting similarly named classes overwrite each other in an uncontrolled trial.

Test in a separate package or working branch, migrate one representative table/use case, and review the API diff first. When finished, maintain a single clear source state so old and new mappers are not scanned unintentionally together.

## 17. Process for choosing and validating with a representative table

Before generating hundreds of tables:

1. Pick a few tables with realistic traits: single/composite keys, nullable columns, decimals, timestamps, and large columns if present.
2. Choose a target runtime and declare it explicitly.
3. Generate into a dedicated generated area.
4. Inspect imports, mapper signatures, model structures, and resources.
5. Compile using the application's toolchain from a clean build state.
6. Package and run mappers against a suitable test database.
7. Verify reads/writes, nulls, keys, and transactions used by the application.
8. Re-run generation to evaluate diffs and process repeatability.

For Dynamic SQL, test an actual DSL query rather than merely instantiating the mapper. For XML, verify the mapper invokes statements from the packaged artifact.

This checklist validates a code-organization and dependency choice. It does not prove every generated query is optimal or enforces data policies; you must still constrain APIs and test real use cases.

## 18. Keep generation repeatable

For two environments to produce equivalent output, control:

- Version of MBG and generator plugins.
- Driver version and schema introspection behavior.
- Runtime configuration, packages, table/column names, and model types.
- Managed input schema, never pointing casually at an ad-hoc changing database.
- Rules for comments, annotations, formatting, and variable metadata if any.
- Toolchain and build task ordering.

Generating from a different schema can cause major diffs even with unchanged generator config. That is not automatically a target runtime bug.

If committing generated code to the repository, review diffs like any source code: nullability type changes, method names, and SQL conditions can affect callers. If not committing generated code, CI must have all controlled inputs needed to reproduce the output.

Never treat successful regeneration as proof that database migrations are correct. Schema migration and code generation are related steps with separate responsibilities.

## 19. Do not infer performance from runtime names

Dynamic SQL does not guarantee faster SQL than XML, nor is XML inherently faster than a DSL. The database executes the final SQL against parameters, indexes, and real data.

When comparing options, check:

- Do both approaches have identical semantics and query counts?
- Are the final SQL and bind types equivalent?
- Do both fetch the same columns and row counts?
- Are caching, transactions, and page sizes tested under identical conditions?
- Is Java predicate construction cost significant under application load?

If a runtime makes queries easier for your team to inspect, that is a maintainability benefit. Still check execution plans for critical queries rather than turning maintainability into an unmeasured speed promise.

## 20. Diagnosing common errors

| Symptom | Investigation direction |
|---|---|
| Generator cannot find JDBC driver | Classpath of the generator task/plugin |
| Output imports Dynamic SQL but fails to compile | Dynamic SQL dependency and actual API version |
| Output contains missing annotations | Exact imports, toolchain, and annotation dependencies |
| Builds in IDE but fails to compile in CI | Generated source sets, annotation processing, and generate/compile order |
| Compiles yet XML mapper fails at runtime | Are resources inside the artifact and loaded by the factory? |
| Example classes missing after switching runtime | Does the new runtime generate Example types? |
| Added `sqlMapGenerator` but no expected XML appeared | Does the runtime use that component generator? |
| Duplicate classes or mappers | Two contexts/runtimes writing to the same package or scanning stale outputs |
| Generator plugin has no effect | Does the plugin support the runtime and generation hook? |
| Regeneration wipes manual edits | Missing ownership split or misunderstood merge behavior |
| CRUD runs with wrong tenant scope | Generated code lacks required business policies |

To isolate issues, verify step by step: configured runtime, actual output, imports/dependencies, packaged artifact, and factory mapper registration. Fix the right layer instead of randomly adding dependencies or annotations until the immediate error disappears.

## 21. Guiding principles

Choose a target runtime based on the mapper style and API your project intends to maintain, then inspect the output on a small scope to confirm. Declare the runtime explicitly and separate generator tooling from actual application dependencies.

Keep generated code behind clear boundaries, wire sources/resources cleanly into the build, and verify mappers from packaged artifacts. Treat runtime switches or tool upgrades as data-access contract changes requiring review and testing, rather than just another generator run.