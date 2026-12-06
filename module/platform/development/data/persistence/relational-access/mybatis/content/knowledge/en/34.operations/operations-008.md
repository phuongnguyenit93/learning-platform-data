# Verifying Running Configuration After Deployment

A deployment may use the right artifact yet point to the wrong datasource, miss Mapper XML files, load an unexpected profile, or run with a different executor and timeout than what was reviewed. A correct YAML file in the repository does not prove the effective configuration inside the running process is also correct.

This lesson belongs to the **Operations** chapter of the **MYBATIS** module. The goal is to verify configuration from the artifact and runtime objects through to database access behavior, per instance and per `SqlSessionFactory`. Scope includes Mappers, mappings, TypeHandlers, transactions, caching, batches, and Spring Boot integration.

## 1. Four Layers of Evidence to Cross-Check

| Layer | What to Know | Example |
| --- | --- | --- |
| Deployed version | Which code is the process running? | Build ID, commit, image/artifact digest |
| Configuration inputs | Which sources did the process receive? | Profiles, environment variables, external configs, secret versions |
| Effective configuration | Which values do initialized objects use? | Executor type, timeouts, factory, pool |
| Actual behavior | Do mapper flows connect and map properly? | Smoke tests reading verification data |

No single layer fully substitutes for another. An environment variable with the right value that fails to bind to a custom datasource has no effect. Conversely, an overly trivial smoke test can pass even while business mappers are missing.

Good practice connects evidence using the same deployment ID, instance ID, and corresponding factory/datasource.

## 2. Confirm Exact Version and Inspection Scope

Before reading configuration, confirm:

- Instance build/image/artifact matches the deployed release.
- Startup timestamp and deployment revision align.
- Which replicas are updated and which still run the older version during rollout.
- Whether workers, schedulers, or sidecar apps are deployed separately.

A successful API response through a load balancer may come from an old replica. Inspect per instance or include version tags in telemetry so you know where checks actually landed.

Do not compare only mutable tags like `latest` or JAR filenames. Immutable identifiers like artifact digests or build IDs provide firmer verification.

During rollout, differences between replicas can be normal in the transition window but must match the plan. If that divergence persists unexpectedly, catch it before declaring "deployment complete."

## 3. Distinguish Intended Configuration from Effective Configuration

In Spring Boot, configuration can come from packaged files, profiles, external configs, environment variables, startup flags, or code manually defining beans. Precedence and binding mechanics must be understood for the project and version in use.

For instance, the repository contains:

```yaml
mybatis:
  configuration:
    default-executor-type: SIMPLE
    default-statement-timeout: 3
```

Yet a separately constructed `SqlSessionTemplate` using the `BATCH` executor can cause mappers bound to that template to execute differently than inferred from `Configuration` defaults alone.

Similarly, projects creating multiple datasources/factories manually may not apply `spring.datasource` or `mybatis.configuration` across every bean. Inspect live objects rather than printing properties files and treating them as final state.

An expected inventory should describe key values and where they must appear, for example:

```text
UserMapper -> userSqlSessionFactory -> userDataSource -> primary
ReportMapper -> reportSqlSessionFactory -> reportDataSource -> reporting
```

Bean names are only labels. Verify the actual wiring among mapper, factory, datasource, and transaction manager.

## 4. Verify Mapper Resources in the Artifact

Mapper XML must exist in the runtime artifact and be collected by `mapperLocations` or the corresponding MyBatis configuration.

Issues that often appear only after packaging:

- XML not copied into output/JAR.
- Path patterns working locally but failing in the packaged layout.
- Old mapper copies lingering in another dependency or artifact.
- Two modules supplying colliding namespaces and statement IDs.
- Interface at the new version paired with XML from an old version.

Inspect the deployed artifact, not only the source directory. Then verify critical statements are registered in the right factory.

Do not merely count total statement names and compare against an expected number. MyBatis can store both fully qualified IDs and short names; listing APIs can also trigger resolution of pending declarations. An aggregate count does not prove every required mapper is ready.

A list of fully qualified IDs for critical statements is clearer evidence, for example:

```text
com.example.user.UserMapper.findById
com.example.user.UserMapper.insert
com.example.order.OrderMapper.findPage
```

## 5. Collecting a Configuration Summary from Runtime

The Java example below builds a summary of MyBatis settings without reading credentials or printing connection URLs:

```java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.apache.ibatis.session.Configuration;
import org.apache.ibatis.session.SqlSessionFactory;

public final class MyBatisRuntimeSummary {
    private MyBatisRuntimeSummary() {
    }

    public static Map<String, Object> summarize(
            SqlSessionFactory factory,
            List<String> requiredStatements) {
        Configuration config = factory.getConfiguration();
        Map<String, Object> result = new LinkedHashMap<>();

        result.put("defaultExecutorType", config.getDefaultExecutorType());
        result.put("defaultStatementTimeoutSeconds",
            config.getDefaultStatementTimeout());
        result.put("defaultFetchSize", config.getDefaultFetchSize());
        result.put("mapUnderscoreToCamelCase",
            config.isMapUnderscoreToCamelCase());
        result.put("cacheEnabled", config.isCacheEnabled());
        result.put("localCacheScope", config.getLocalCacheScope());
        result.put("databaseId", config.getDatabaseId());
        result.put("configuredLogImpl",
            config.getLogImpl() == null
                ? "auto"
                : config.getLogImpl().getName());
        result.put("interceptors", config.getInterceptors().stream()
            .map(plugin -> plugin.getClass().getName())
            .toList());

        Map<String, Boolean> statements = new LinkedHashMap<>();
        for (String statementId : requiredStatements) {
            statements.put(statementId, config.hasStatement(statementId));
        }
        result.put("requiredStatements", statements);
        return result;
    }
}
```

The example uses Java supporting `Stream.toList()`. On older Java projects, use the corresponding list-collection approach.

`hasStatement(statementId)` may cause MyBatis to finish resolving pending declarations, so configuration errors may be thrown rather than merely returning false. For post-startup verification, that is also a signal to handle. Do not swallow exceptions and report overall status as healthy.

Limitations of the summary:

- Defaults do not reflect every override on individual statements/templates/sessions.
- Unset `logImpl` can mean auto-detection; null does not mean logging is disabled.
- Statement presence does not prove SQL runs cleanly on the current schema.
- The interceptor list shows registered classes, not every internal plugin property.
- The data does not automatically prove mappers use the factory you are inspecting.

Therefore, tie the summary to the factory name and bean/behavior verification steps.

## 6. Inspect Overrides at Statement and Session Levels

Some settings exist at multiple levels:

| Setting | Additional Places to Check Beyond Defaults |
| --- | --- |
| Timeout | Attributes on mapped statements, transaction timeout, and driver |
| Fetch size | Attributes per SELECT and driver capabilities |
| Executor type | Templates or sessions opened with explicit choices |
| Cache | Namespace cache, `useCache`, `flushCache`, transactions, and providers |
| Lazy loading | `fetchType` on associations/collections and related triggers |
| TypeHandler | Handlers for specific Java/JDBC types and mappings |
| Database-specific SQL | `databaseIdProvider` and selected statements |

For example, default `SIMPLE` does not prove a batch job is not using `openSession(ExecutorType.BATCH)` or a dedicated batch template. A 3-second default timeout is likewise not a hard deadline for the entire request.

For critical statements, inspect metadata on the corresponding `MappedStatement`, then run smoke tests covering required SQL branches. For custom TypeHandlers, verifying a representative value is clearer than only knowing the handler class exists in the registry.

Do not dump the entire configuration object as a default solution. It easily includes noise, is hard to read, and can expose connection details via referenced objects.

## 7. Verify Actual Datasource and Database

A config named `primary` does not guarantee connections reach the right server/schema. Gather evidence from an actual connection or an engine-appropriate verification query.

PostgreSQL example for a permitted account:

```sql
SELECT current_database(),
       current_schema(),
       current_user,
       pg_is_in_recovery();
```

This helps identify the database, schema, role, and server recovery state. It does not replace all topology checks; proxies, failovers, and routing can alter connection destinations over time.

Do not output raw connection URLs if they may contain credentials or sensitive parameters. Publish a normalized, verified target label while keeping infrastructure details in authorized administrative channels.

If using datasource routing by tenant/thread or read/write splitting, test representative execution paths rather than only a single connection drawn directly from a root bean. Verification queries should traverse the configuration that mappers actually use.

With multiple datasources, verify the corresponding transaction manager too. A mapper reading the right database while transactions manage the wrong datasource can still cause commit/rollback failures or broken atomicity.

## 8. Read Pool and Timeout Settings from Running Objects

Key values include:

- Actual datasource/pool type.
- Connection ceiling and idle connection policy.
- Wait time to borrow a connection.
- Connection lifetime and validation limits if used by the project.
- Number of pools/replicas sharing one database budget.

Expected configuration must match runtime state. If the pool supports dynamic updates, know the value at check time and the source of that change.

Do not confuse:

```text
connection acquisition timeout
≠ statement timeout
≠ transaction timeout
≠ socket timeout
≠ entire request deadline
```

Units can also differ across settings: some pool properties use milliseconds, while MyBatis statement timeouts use seconds. Summaries should state units explicitly to avoid misreading.

After scaling up replicas or during overlapping old/new rollouts, maximum total connections can rise even when each instance's pool stays unchanged. Post-deploy verification must consider topology, not just one JVM.

## 9. Logging, Plugins, and TypeHandlers Must Actually Take Effect

After deployment, verify:

- Logs flow through the expected adapter/backend.
- Mapper loggers have the right levels and do not leave DEBUG/TRACE on beyond scope.
- Trace IDs attach properly and are not lost across thread switches.
- Pagination, tracing, or tenant-enforcement plugins attach to the right factory in the needed order.
- Custom TypeHandlers read/write representative data accurately.

A plugin present in dependencies is not guaranteed to be registered. An annotated TypeHandler is not guaranteed to be scanned by a manually created factory. Verify effective configuration and concrete behavior.

If multiple plugins rewrite SQL together, smoke tests should cover combined paths, such as pagination alongside tenant filters. Each plugin working independently does not prove the combination yields the same result.

Do not turn on full parameter logging just to verify routing or handlers when less-exposing checks exist. Use defined canary data and appropriately scoped diagnostic events.

## 10. Smoke Tests Must Be More Representative Than SELECT 1

`SELECT 1` can prove a basic connection and execution path works. It does not verify business mappers, schemas, table privileges, TypeHandlers, or result maps.

A smoke test suite can include:

| Check | Evidence Obtained |
| --- | --- |
| Critical statements registered | Mapper XML/annotations loaded into factory |
| Read canary record or small designed query | Schema, read privileges, and representative mapping |
| One parameterized dynamic SQL branch | `@Param` contract, SQL generation, and binding |
| Specialized type conversion | Related TypeHandler/resultMap |
| Representative read/write or tenant path | Routing and factory binding |
| Migration version check | Schema level compatible with application version |

Do not perform writes and roll them back on live data assuming all side effects reverse. Sequences, triggers, external systems, and database semantics can produce lasting effects. If write verification is required, follow a designed canary procedure with authorized data/scope and clear cleanup conditions.

Smoke tests must be lightweight and bounded; do not turn every deploy into full table scans or heavy reports. Nor do they replace full pre-deployment testing.

## 11. Use a Normalized Configuration Fingerprint

Across multiple replicas, you can build a safe summary and compute a fingerprint to detect configuration drift.

Example selected fields:

```json
{
  "buildId": "build-example",
  "factoryRole": "primary",
  "defaultExecutorType": "SIMPLE",
  "statementTimeoutSeconds": 3,
  "localCacheScope": "SESSION",
  "requiredMapperSetVersion": "mapper-set-example",
  "databaseTargetLabel": "orders-primary"
}
```

Before hashing, normalize field ordering and value representations so identical configurations produce identical results. Compare fingerprints only within the same summary definition/schema.

Do not place passwords/tokens into the fingerprint and treat the hash as a safe way to publish credentials. To verify secret rotation, use secret versions/references per your secret-management mechanism instead of printing or hashing values into logs.

Fingerprints catch differences in the chosen fields. They do not prove unselected settings are right and do not replace smoke tests. A value omitted from the summary will not be caught by that hash.

## 12. Post-Rollout Verification Sequence

1. Confirm immutable versions across all serving instance groups.
2. Record active profiles/external configs and required reference versions.
3. Collect runtime summaries per relevant factory, datasource, and template.
4. Check critical statements/result maps/handlers/plugins against the expected inventory.
5. Verify database/schema/role and migration version via an appropriate access path.
6. Run small-scope canary smoke tests.
7. Monitor error rates, latency, pools, queries, and transactions during the post-deploy window.
8. Compare across replicas and against acceptance criteria, then record the conclusion.

Any inconclusive step must be recorded explicitly. Do not turn "verification data not found" into PASS merely because the process stays alive.

Readiness/liveness and post-deploy verification serve different roles. Readiness checks should match traffic-serving goals and cost bounds; do not cram heavy or destructive checks into frequently polled health endpoints.

## 13. When Configuration Drift Is Detected

For example, one replica has an unexpected executor or datasource:

- Preserve evidence: instance, build ID, runtime summary, config sources, and timestamp.
- Determine blast radius: one bean, one replica, or the whole deployment.
- Inspect overrides, custom bean definitions, and the actual artifact.
- Choose config fix, artifact replacement, or rollback per the system's deployment workflow.
- After changes, re-run relevant verification steps and inspect affected data/transactions if impacted.

Do not hot-fix a value and forget to update the configuration management source. The next restart or deploy may reintroduce the drift.

If a replica wrote to the wrong target or ran against an incompatible schema, restoring configuration does not end the incident. Assess impacted data and follow appropriate reconciliation procedures.

## 14. Deployment Sign-Off Checklist

- Right artifact on the target replica set.
- Configuration sources, profiles, and reference versions confirmed.
- Mappers/factories/datasources/transaction managers wired properly.
- Key runtime settings match expectations, including overrides.
- Required mapper resources, plugins, and TypeHandlers active.
- Target database/schema/role and migrations compatible.
- Representative smoke tests passed within designed scope.
- Post-deploy metrics/logs/traces show no behavioral drift.

Verifying configuration after deployment compares what was intended against the actual objects and behavior of the running process. With MyBatis, walking from artifact to factory, mappers, and database catches errors that a clean config file or simple health check cannot uncover.