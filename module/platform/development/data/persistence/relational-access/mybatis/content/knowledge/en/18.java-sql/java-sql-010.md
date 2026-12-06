# Evaluating Dependencies and Compatibility Before Adopting an Additional DSL Library

A DSL library can help express queries using typed Java objects, reuse table and column metadata, or integrate with generated code. In return, the application takes on new contracts around dependencies, versions, APIs, build steps, and how SQL is passed into MyBatis.

Therefore, before adding a DSL to a MyBatis module, identify the concrete benefit and verify it on the exact combination of JDK, MyBatis, Spring, JDBC driver, and database used by your application. A sample project compiling cleanly is not enough to prove the library fits your deployment environment.

This lesson outlines an evaluation process. It does not prescribe a specific library version: versions and support requirements must be confirmed from the official documentation, release notes, and artifacts at the time of adoption.

## 1. First Define the Problem to Solve

Do not add a DSL merely because it lets you write SQL in Java. MyBatis already offers multiple ways to express SQL, and each addresses a different scope.

| Existing Approach or Option | When It Can Meet the Need |
| --- | --- |
| Fixed SQL on annotations | Short statements, few variants, simple mappings |
| Mapper XML | Structured dynamic SQL, reusable fragments, and complex result maps |
| `org.apache.ibatis.jdbc.SQL` | Built-in builder in MyBatis core to assemble clauses in Java |
| MyBatis Dynamic SQL | Table/column model and DSL with rendering and adapter for MyBatis |
| General-purpose DSL or other library | Choose only after confirming integration path and genuinely needed features |

If the need is simply eliminating a `WHERE` string concatenation snippet, the built-in builder or XML may suffice. If many queries share column metadata, conditions, and generated code, an additional DSL may deliver clearer value.

Write requirements in terms of observable behavior, such as:

- Share table and column definitions across multiple queries.
- Express optional filters while preserving bound parameters.
- Reduce errors when renaming or adding columns.
- Maintain a consistent way to generate mappers and support classes.
- Support the JOINs, pagination, and mappings the system currently requires.

A criterion like "more modern code" is hard to use for making decisions or testing.

## 2. Distinguish Packages from Actual Artifacts and Dependencies

Java package names are not always enough to deduce which artifact must be added.

| Component | Common Artifact Example |
| --- | --- |
| MyBatis core | `org.mybatis:mybatis` |
| MyBatis-Spring integration | `org.mybatis:mybatis-spring` |
| Spring Boot starter for MyBatis | `org.mybatis.spring.boot:mybatis-spring-boot-starter` |
| MyBatis Dynamic SQL | `org.mybatis.dynamic-sql:mybatis-dynamic-sql` |

`org.apache.ibatis.jdbc.SQL` belongs to MyBatis core. If an application already uses MyBatis, no extra DSL library is needed just to import that class.

Conversely, classes in the `org.mybatis.dynamic.sql` package belong to the separate MyBatis Dynamic SQL library. Having MyBatis core or a starter does not mean every additional artifact is present or version-managed.

Before adding a dependency, check whether it is currently brought in directly, transitively, or only in test scope. Do not decide based solely on an import suggested by your IDE.

## 3. Capture the Environment Matrix to Support

A verification table should record your project's actual values:

| Dimension | Information to Record |
| --- | --- |
| Build JDK | Java used for compiler, toolchain, and plugins |
| Java runtime | Java inside containers, servers, or production runtime |
| MyBatis core | Version resolved at runtime |
| MyBatis-Spring or starter | Version and framework branch in use |
| DSL | Planned version to add and required integration modules |
| JDBC driver | Driver version actually packaged |
| Database | Product, version, and dialects to support |
| Build tool | Gradle or Maven, relevant plugins, and version management |
| Generator | Code generation tool, config, and API version referenced by generated code |

Do not record only directly declared versions. Dependency resolution may select a different version due to platforms, BOMs, constraints, or conflict resolution rules.

If the application has multiple `SqlSessionFactory` instances, evaluate each configuration using the DSL. Java dependencies may be shared across the application, while mappers, `TypeHandler`s, and resources belonging to each factory still must be registered properly.

## 4. Check JDK and Bytecode Before Advanced APIs

A library may require a newer Java runtime than the application deploys on. Cases to distinguish:

- Application source code using new Java syntax.
- Compiler configured with a specific target or release version.
- Dependencies compiled to bytecode requiring a newer runtime.
- Build plugins or generators requiring a different JDK than the application runtime.

Compiling cleanly on a developer workstation does not guarantee running on a server with an older Java version. Errors such as `UnsupportedClassVersionError` belong to the bytecode/runtime layer, not Mapper XML or result maps.

Confirm Java requirements from documentation and artifacts of the exact version you plan to use. Do not infer requirements simply because an earlier version worked.

If the DSL or generated code uses APIs absent from the target JDK, changing a compiler flag will not make the dependency compatible. Select a version combination or runtime matching your project's support window.

## 5. Check APIs and MyBatis Integration

A DSL may provide an attractive builder yet integrate with MyBatis in very different ways:

| Question | What to Confirm |
| --- | --- |
| How does SQL reach the mapper? | Provider adapter, XML, custom `SqlSource`, or generated code |
| Where do bound values reside? | Parameter map and placeholder paths must align |
| What is the DSL's return type? | Plain SQL string or statement provider carrying both SQL and parameters |
| Who governs result mapping? | `@Results`, `@ResultMap`, XML, constructor, or generated code |
| How are generated keys supported? | Property paths and JDBC driver contract |
| Which APIs belong to newer versions? | Classes, constructors, or methods actually called in source code |

For example, in MyBatis Dynamic SQL, statements are rendered under the MyBatis strategy and can go through `SqlProviderAdapter`. If you extract only the SQL string and lose the accompanying parameter structure, the query no longer has the same binding contract.

Conversely, if a DSL only generates SQL with `?`, do not assume MyBatis automatically knows the order and values to bind. A well-defined integration mechanism is required.

### Compatibility Errors That Commonly Appear

- `ClassNotFoundException` or `NoClassDefFoundError`: a required class is missing at runtime or cannot be loaded as expected.
- `NoSuchMethodError`: code compiled against one API while runtime has a version lacking that method.
- Parameter resolution errors: adapter, wrapper, or placeholder path mismatch.
- Result mapping errors: SQL is generated properly, yet aliases or target Java types do not align.

Do not fix issues by placing multiple JAR versions on the classpath simultaneously. First identify which artifact supplies the class and which version the classpath actually selects.

## 6. Inspect the Dependency Graph Instead of Only Build Files

With Gradle on Windows, illustrative commands can be:

```powershell
.\gradlew.bat dependencies --configuration runtimeClasspath
```

```powershell
.\gradlew.bat dependencyInsight --dependency mybatis --configuration runtimeClasspath
```

```powershell
.\gradlew.bat dependencyInsight --dependency mybatis-dynamic-sql --configuration runtimeClasspath
```

In a multi-module project, run the task against the specific application module under evaluation, such as adding a `:catalog-service:` prefix per your actual layout. Configuration names may differ depending on plugins or module types.

With Maven, you can use:

```powershell
mvn dependency:tree "-Dincludes=org.mybatis:mybatis,org.mybatis.dynamic-sql:mybatis-dynamic-sql"
```

These commands are merely observation tools. Read the output to determine:

1. Which version is finally selected.
2. Whether the dependency comes from a direct declaration or a transitive branch.
3. Whether multiple conflicting version requests exist.
4. Whether compile, runtime, and test scopes differ.
5. Whether the artifact is packaged into the actual deployable output.

A new dependency present only in test scope can let tests pass while the packaged application fails. Conversely, a test runtime resolving a different version than production can mask ABI incompatibilities.

### Do Not Use Force or Exclusions as Automatic Fixes

Forcing a version can make the graph look clean while leaving code calling incompatible APIs. Excluding a transitive dependency may remove duplicates, or it may delete the very adapter needed at runtime.

Apply those rules only after understanding what role the replaced artifact serves and whether the retained version satisfies all call sites. Document the rationale so future maintainers do not have to guess.

## 7. Check Spring and Build Version Management

Spring Boot applications typically have dependency management mechanisms, but do not assume every additional DSL is managed by your application's BOM.

Distinguish between:

- Versions managed by a platform or BOM.
- Versions pulled in by a starter.
- Versions declared directly by the application.
- Versions altered by constraints or resolution rules.

If you must override MyBatis core just to satisfy a DSL, evaluate the impact on MyBatis-Spring or the existing starter. Do not inspect two artifacts in isolation while ignoring the rest of the framework stack.

Across different framework generations, integration APIs and Java requirements can vary. A DSL that does not directly depend on Spring may still be used through adapters and mappers in the application ecosystem, so test the actual integration path.

Once a combination is chosen, pin versions using your project's unified mechanism such as a version catalog, dependency management, or lockfile. Do not use dynamic versions for a decision requiring reproducible builds.

## 8. Evaluate Alignment Between Schema, Java Types, and TypeHandlers

A DSL modeling columns with generic types can reduce coding mistakes, yet does not verify that the running schema matches the Java model.

Points to verify:

| Data Group | Typical Compatibility Concerns |
| --- | --- |
| Numbers | Value range, wrappers, precision, and scale |
| Booleans | Physical column type and how the driver converts it |
| Temporal types | Time zones, column types, and chosen Java types |
| Enums | Enum names, database storage codes, and corresponding handlers |
| JSON or custom types | Driver types, SQL casts, or custom handlers |
| Nullables | Distinguishing skipped conditions, binding NULL, and using IS NULL |

Also distinguish metadata types with similar names, such as `java.sql.JDBCType` in the DSL model versus `org.apache.ibatis.type.JdbcType` in MyBatis configuration. Switching libraries may require adjusting declaration sites rather than just changing imports until compilation succeeds.

A Java type accepted by the DSL at compile time does not prove the JDBC driver binds and reads that type properly on the target database.

## 9. Evaluate Dynamic SQL Semantics and Edge Cases

Libraries can have their own rules for optional conditions, empty lists, and cases where all conditions are omitted. These rules may differ from existing MyBatis code or change across library versions.

Before adopting, have clear answers for these scenarios:

| Input or State | Question to Resolve |
| --- | --- |
| Null filter value | Skip condition, bind NULL, use IS NULL, or raise an error? |
| Empty IN list | Raise error, return zero rows, or apply another rule? |
| All optional filters omitted | Is SELECT allowed to read everything or must it be blocked? |
| UPDATE with no remaining fields to modify | Is it blocked before generating invalid SQL? |
| DELETE with no remaining WHERE | Is there a safeguard and how is it configured? |
| Boolean false | Is the condition preserved or mistaken for an absent filter? |
| Aliases in JOIN | Are they preserved properly during rendering and mapping? |

Do not accidentally alter legacy behavior merely because the DSL has a method named similarly to an existing helper. Test with data where differing interpretations produce different outcomes.

Raw SQL parts, dynamic column names, or custom expressions must also be reviewed. A library supporting data binding does not automatically make every SQL string passed in by the application safe or syntactically valid.

## 10. Check Dialects and Actually Used Features

"Supports SELECT" is too broad a criterion. A trial should cover features the module actually needs:

- JOINs of the actual types used.
- `GROUP BY`, `HAVING`, subqueries, or CTEs if present.
- Pagination matching the target dialect.
- Generated keys or returned DML data if business logic requires them.
- Multiple collections or aliased projections.
- Batching, bind parameter limits, and multi-row inserts under heavy loads.

A DSL does not necessarily cover every database management system feature. If you still have to inject extensive raw SQL to complete core queries, the type and maintainability benefits may be smaller than anticipated.

Do not infer performance from where SQL lives. Compare the final SQL, bound parameter types, statement count, and execution plan against the existing approach. Two different Java styles can produce identical SQL; two similar-looking DSLs can produce substantially different statements.

## 11. Evaluate Code Generation and Upgrade Workflows

If using a generator, the dependency affects not only runtime but also generated source code.

For instance, a support class may use `SqlTable` in one template and `AliasableSqlTable` in another. Constructors or helper APIs emitted by the generator must exist in the library your application compiles and runs with.

A trial should exercise the full cycle:

1. Generate code from a representative schema or config.
2. Compile against the selected dependency.
3. Run queries through a real mapper.
4. Regenerate and inspect the diff.
5. Confirm custom application code is not overwritten unintentionally.

Do not assume generator and runtime versions must share identical version numbers; follow the tool's compatibility matrix or API contract. What must be proven is that the generator output works with the chosen runtime.

Keep business queries or custom helpers in locations with a preservation strategy when regenerating. A library brings little benefit if every upgrade requires hand-editing many generated files.

## 12. Run a Small Experiment with Acceptance Criteria

Pick one representative query without migrating the whole module yet. For example, product search with category, minimum price, Boolean status, and pagination.

Compare both approaches on the same data:

| Criterion | Existing Approach | DSL Approach |
| --- | --- | --- |
| SQL and statement count | Record as baseline | Compare structure and data scope |
| Null and empty list behavior | Document contract explicitly | Confirm preserved or intentionally changed |
| Mapping and TypeHandlers | Confirm active usage | Test with real mapper |
| Generated keys if any | Record key-retrieval method | Verify right object and timing |
| Runtime dependencies | Capture graph before | Capture graph after and explain differences |
| Readability and editability | Try a typical change | Evaluate whether edit steps and bugs decrease |
| Build and packaging | Use deployment config | Run with required JDK, classpath, and resources |

Completion criteria should be concrete, for example:

- Identical inputs return the exact same dataset and required ordering.
- Query count does not increase beyond design.
- Data remains bound rather than concatenated into SQL.
- No known runtime or API conflicts within the test scope.
- Generated code and hand-written code have clear maintenance boundaries.
- Benefits repeat across similar queries, not just a showcase example.

There is no need to rewrite dozens of mappers before knowing whether the library satisfies those basic boundaries.

## 13. Consider Operational and Dependency Maintenance

Beyond features, document:

- Artifact source and how it enters internal repositories or existing pipelines.
- License compliance per project review processes.
- Maintenance status, documentation, and how breaking changes are announced.
- Dependency scan results in your organization's tooling.
- Build reproducibility without relying on snapshots or dynamic versions.
- Who owns updates and handling API changes.

A tool warning must be evaluated by artifact, version, and actual usage scope. Do not dismiss it simply because "this is just an SQL-building library", yet do not assume every additional dependency introduces equal risk either.

Evaluate footprint and transitive dependencies using the real graph. A compact DSL may add few artifacts; a broad solution may pull in components the module never uses. Measure the actual delta rather than assuming adding a library is always heavy or always negligible.

## 14. Record the Decision Along with Rollback Options

A short decision record can cover:

| Item | Information to Capture |
| --- | --- |
| Problem | Specific pain points in current queries or code |
| Choice | Verified library, artifact, and version |
| Compatibility matrix | Tested JDK, MyBatis, Spring integration, driver, and DB |
| Scope of use | Target query types; where XML or annotations remain in use |
| Evidence | Build, tests, sample SQL, and experiment outcomes |
| Limitations | Unsupported features or cases needing raw SQL |
| Upgrades | Version management, generator, and re-verification plan |
| Fallback option | How the Mapper interface can be kept while moving statements back |

You can apply a DSL to one group of queries while continuing XML for another. A clearly scoped decision is usually easier to maintain than forcing every SQL statement through the same library regardless of fit.

When practical, keep service layers depending on repository or Mapper contracts suited to the application instead of leaking DSL details across every layer. That reduces the blast radius if you later change how SQL is built, though do not add abstraction layers if they only forward calls without delivering real value.

## 15. Signals That It Is Not Ready for Broad Adoption

| Signal | What to Complete First |
| --- | --- |
| Unsure which runtime dependencies resolved | Inspect the graph and packaged artifact |
| Example only runs on a different JDK than deployment | Confirm target bytecode and runtime |
| Only string-generation tests exist | Add real binding, mapping, and dialect paths |
| Many version forces needed for unclear reasons | Verify API contracts across artifacts |
| Unclear what empty lists or omitted WHERE do | Define semantics and test cases |
| Generator emits APIs absent at runtime | Re-select combination or generator settings |
| Core queries still need hard-to-read raw strings | Re-compare against XML or existing builder |
| Benefits described only as syntax preference | Measure a concrete maintenance change |

## 16. Key Takeaways

Adopting an additional DSL is adopting an entire dependency and integration contract. Start from a real problem, inspect resolved versions, check JDK and runtime APIs, and test key query semantics on a real mapper.

A sound decision rests on evidence at a manageable scope: accurate SQL, proper binding, proper mapping, compatible dependencies, and clear maintenance gains. Once that evidence is in place, expanding group by group under the same criteria is far more reliable than adding a library and assuming everything else is compatible.