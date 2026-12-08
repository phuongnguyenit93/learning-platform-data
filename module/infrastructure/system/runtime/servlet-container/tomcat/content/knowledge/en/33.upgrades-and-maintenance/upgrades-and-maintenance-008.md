# Regression Testing with a Clean Distribution

> When upgrading Apache Tomcat, an application starting up successfully is not enough to conclude the system still works properly. Version changes can affect connectors, class loading, Servlet APIs, sessions, JNDI, TLS, logging, or stop-and-start behavior. Regression testing against a clean distribution surfaces these changes in a reproducible environment while separating bugs caused by the new Tomcat release from bugs caused by stale configs or leftover files.

After this lesson, you will be able to prepare a standalone Tomcat instance from the new release package, deploy the exact same application artifact, rebuild required configurations, construct a regression test suite, and decide whether there is enough evidence to proceed with the upgrade or stop.

## 1. What Problem Does a Clean Distribution Solve?

Regression testing confirms that features working before an upgrade continue to meet requirements after the change. With Tomcat, test results can be skewed if the test environment carries over files from an earlier installation: old JARs in `lib`, edited `server.xml` configurations, JSP caches in `work`, temporary files, sample applications, or long-forgotten environment variables.

A clean distribution is the official binary package of the target Tomcat version extracted into a fresh directory. Libraries and scripts in `CATALINA_HOME` remain untouched as released. The test instance uses a separate `CATALINA_BASE` whose configuration is initialized from that distribution and then augmented in a controlled manner with only the settings the application actually needs.

"Clean" does not mean running the application with zero configuration. A production application typically needs connectors, TLS certificates, JNDI DataSources, Realms, thread limits, and logging settings. What matters is that every setting is introduced into the test environment deliberately and remains traceable to configuration management. Do not copy the entire old installation directory into the new directory.

The process should establish three distinct states for easy root-cause isolation:

1. **Stock Tomcat:** new release package, default configuration, no application deployed. This state verifies the package and JVM run together.
2. **Configured Tomcat:** still using the new binary, now with reviewed and migrated configuration applied. This state verifies configuration compatibility.
3. **Tomcat running the application:** deploying the target application artifact and connecting to test services. This state verifies end-to-end system integration.

If Step 1 fails, inspect the release package, JVM, and runtime environment. If Step 1 passes but Step 2 fails, focus investigation on configuration. If only Step 3 fails, inspect the application, libraries, data, and external services.

## 2. Distinguishing CATALINA_HOME and CATALINA_BASE

Tomcat supports separating the shared installation from per-instance data and configuration. This provides the foundation for creating an isolated test environment without duplicating or directly modifying the binary distribution.

| Component | Role in Testing |
|---|---|
| `CATALINA_HOME` | Directory where the target Tomcat distribution is extracted, holding `bin`, `lib`, and default release resources. |
| `CATALINA_BASE` | Instance-specific directory, typically holding `conf`, `logs`, `temp`, `webapps`, `work`, and optionally its own `bin` or `lib` only when truly needed. |
| Application WAR | The artifact under test. Use the exact same WAR file when comparing old and new versions to avoid changing both the application and container simultaneously. |
| Dependent services | Databases, LDAP, APIs, message brokers, or storage systems provided via test environments and prepared test data. |

For example, `CATALINA_HOME` can point to `/opt/apache-tomcat-new` while `CATALINA_BASE` points to `/srv/tomcat-regression-new`. Separating the two paths allows creating multiple test instances on the same host while avoiding writing logs, caches, or deployment files into the binary directory.

Key rules to maintain:

- Do not copy the old `lib` directory into the new `CATALINA_HOME`. If the application needs shared libraries, explicitly determine whether they belong in `WEB-INF/lib`, `CATALINA_BASE/lib`, or another classloading mechanism.
- Do not copy old `work` and `temp` directories. These hold regenerable data; keeping them can mask JSP compilation or caching bugs.
- Do not copy the entire old `webapps` directory. Deploy only the artifact under test; avoid inadvertently running sample apps or management apps outside scope.
- Do not place production secrets in the test environment. Use dedicated test accounts, passwords, keys, and certificates.
- Do not let the test instance share ports with a running Tomcat. Separate HTTP, HTTPS, shutdown, and AJP ports (if AJP is enabled).

## 3. Preparing Inputs and Baseline

Before installing the new version, record the current version's state. Without a baseline, operations cannot easily distinguish a new regression from a pre-existing issue.

Gather the following information:

- Current and target Tomcat versions; binary package type used.
- JDK version and vendor, JVM options, heap limits, and GC settings.
- Exact WAR artifact, version tag or checksum, build configuration, and application libraries.
- Active configuration: connectors, virtual hosts, contexts, Realms, JNDI resources, access logs, TLS, proxies, and resource limits.
- List of critical endpoints, primary business flows, test accounts, and sample data.
- Current metrics: error rate, throughput, p50/p95/p99 latency, thread count, heap, GC duration, database connections, and CPU usage.
- How the current version is started, stopped, deployed, undeployed, and restored.

Baselines should be measured under comparable conditions: same artifact, same dataset, same machine type or resource limits, same dependent service configuration, and same load profile. If you must upgrade the JDK alongside Tomcat, split them into separate test runs or build an explicit combination matrix. Changing multiple components at once makes root-cause analysis harder.

### Verifying the Release Package

Download the binary package from an official Apache Tomcat download page or mirror. Verify checksums and digital signatures against the verification files published with the release. For example, on Linux, if the publisher provides an OpenPGP signature file:

```bash
gpg --verify apache-tomcat-X.Y.Z.tar.gz.asc apache-tomcat-X.Y.Z.tar.gz
```

If a matching SHA-512 checksum file is provided:

```bash
sha512sum -c apache-tomcat-X.Y.Z.tar.gz.sha512
```

On Windows PowerShell, you can compute the hash of the downloaded file:

```powershell
Get-FileHash .\apache-tomcat-X.Y.Z.zip -Algorithm SHA512
```

Compare the value against the checksum published for that exact file and version. Do not treat a self-computed hash as authenticity proof without a trusted reference value. Record the filename, version, download source, and verification result so the process is repeatable.

Check the documentation for the exact target Tomcat branch to confirm supported Java versions, configuration changes, and notable items in the changelog or migration guide. In particular, upgrading across a major version boundary can change the APIs the application compiles against and uses.

## 4. Creating an Instance from the New Distribution

The example below uses Linux and Bash. Replace paths, Java version, and directory names for your environment. Use a fresh directory for each test run so results do not depend on prior runs.

```bash
export JAVA_HOME=/usr/lib/jvm/java-17
export CATALINA_HOME=/opt/apache-tomcat-X.Y.Z
export CATALINA_BASE=/srv/tomcat-regression-X.Y.Z

install -d "$CATALINA_BASE"/{bin,conf,logs,temp,webapps,work}
cp -a "$CATALINA_HOME/conf/." "$CATALINA_BASE/conf/"

"$CATALINA_HOME/bin/version.sh"
"$CATALINA_HOME/bin/catalina.sh" configtest
```

Here, `cp` takes default configuration directly from the newly extracted package. Afterward, the operations team applies necessary changes to `CATALINA_BASE/conf`; do not replace the clean config with the old `conf` directory verbatim. `configtest` validates Tomcat configuration prior to startup. Read all output and fix errors before deploying the application.

On Windows PowerShell, the equivalent steps are:

```powershell
$env:JAVA_HOME = 'C:\Java\jdk-17'
$env:CATALINA_HOME = 'C:\apps\apache-tomcat-X.Y.Z'
$env:CATALINA_BASE = 'C:\work\tomcat-regression-X.Y.Z'

@('bin', 'conf', 'logs', 'temp', 'webapps', 'work') | ForEach-Object {
    New-Item -ItemType Directory -Force -Path (Join-Path $env:CATALINA_BASE $_) | Out-Null
}
Copy-Item (Join-Path $env:CATALINA_HOME 'conf\*') (Join-Path $env:CATALINA_BASE 'conf') -Recurse -Force

& (Join-Path $env:CATALINA_HOME 'bin\version.bat')
& (Join-Path $env:CATALINA_HOME 'bin\catalina.bat') configtest
```

When `CATALINA_BASE` is set, verify which directories and configuration files the instance actually uses. Do not assume an edit in `CATALINA_HOME/conf` automatically affects an instance that has its own `CATALINA_BASE/conf`.

### Configuring Dedicated Ports

Open `server.xml` in `CATALINA_BASE/conf` and select unused ports on the test host. For instance, use HTTP `18080`, HTTPS `18443`, and shutdown `18005`. If AJP is not needed, keep the AJP connector disabled. The shutdown port should only be reachable from the local administrative environment; do not expose it externally.

If Tomcat runs behind a reverse proxy, test both direct access and access through the proxy. Verify scheme, `secure` flag, client address, and forwarded headers per the real architecture. Trust headers such as `X-Forwarded-For` or `X-Forwarded-Proto` only from controlled proxies; do not let arbitrary clients spoof them.

## 5. Migrating Configuration in a Controlled Manner

Once stock Tomcat starts cleanly, list the configuration needed by the application. For each item, document the source value, target value, reason for change, and the person or process responsible for verification.

Common areas to review include:

- **Connector:** ports, protocol, timeouts, request limits, thread counts, compression, TLS, and keep-alive settings.
- **Engine, Host, and Context:** host names, context paths, aliases, deployment directories, auto-deploy, and reload rules.
- **TLS:** keystore, certificate chain, alias, allowed protocols, and cipher suites. Check certificate expiration and hostnames as well.
- **JNDI:** resource names, JDBC driver, URL, pool size, connection validation, timeouts, and behavior when the database disconnects.
- **Security:** Realms, authentication, authorization, security constraints, cookies, and management app access restrictions.
- **Logging:** `logging.properties`, access logs, log format, storage location, write permissions, and log rotation policy.
- **JVM:** heap, GC, system properties, timezone, encoding, and module-opening flags if truly required by the application.

Prefer applying configuration from version control or reviewed templates. Avoid editing Tomcat startup scripts directly; place JVM options in instance-specific mechanisms like `setenv.sh` or `setenv.bat`. Add JARs to `CATALINA_BASE/lib` only after clarifying shared scope and classloader impact.

Do not blindly copy `server.xml`, `context.xml`, `web.xml`, or `logging.properties` from the previous version. Syntax, defaults, and supported attributes can change. Compare each configuration against the target version's documentation, remove obsolete attributes, and record adjusted values.

After each batch of changes, rerun `configtest`, start the instance, and inspect startup logs. A syntactically valid configuration can still be semantically wrong, such as pointing to the wrong keystore, missing a JDBC driver, or referencing a nonexistent resource.

## 6. Deploying the Exact Artifact and Preparing Data

Use the exact same WAR used when measuring the baseline. Verify its checksum before deploying to ensure two test runs do not accidentally use different builds. Deploy via the team's standard process, or place the WAR into `webapps` if that matches the environment.

Do not modify WAR contents between two comparison runs. If the application must be modified to support a new API, produce a new artifact, record the new version, and test it as a separate variable. For large applications, store both dependency manifests and build metadata to trace exact packaged libraries.

Prepare reproducible test data:

- Use a dedicated database, dedicated schema, or a snapshot scrubbed of sensitive data.
- Pre-create accounts and permissions required for authentication, authorization, and data access flows.
- Use mock or sandbox endpoints for external APIs, LDAP, brokers, and payment services.
- Record data state before and after each scenario so tests can be rerun.
- Ensure background jobs, emails, webhooks, or scheduled tasks do not send data to live systems.

Do not connect a test instance to the production database just to "match the real environment." Upgrade testing requires controlled impact and data recoverability. Replicate production structure, permissions, sample data, and load characteristics inside a sandbox.

## 7. Building a Regression Test Matrix

The matrix should derive from actual application features and Tomcat integration points. Not every project needs every row; mark applicable items, document exclusions, and specify required passing evidence.

| Test Area | Scenarios to Run | Passing Evidence |
|---|---|---|
| Startup and shutdown | Cold start, graceful stop, restart after fixed config error | Process stable, ports open and release on time, no critical errors in logs |
| HTTP and HTTPS | Endpoint calls, redirects, host header, context path, TLS handshake, and certificate check | Expected status codes, headers, response bodies, and certificate chain |
| WAR deployment | Deploy, undeploy, redeploy, first-hit JSP load, and static resource access | App ready, no classloading errors, no stale resources left after undeploy |
| Servlets and filters | Filter chain, listeners, async requests, multipart, WebSocket if used | Request/response flows preserve behavior, no API or lifecycle errors |
| Sessions and cookies | Session creation, cookie return, timeout, logout, invalidation, and persistence if enabled | Users retain expected state, cookies carry appropriate security flags |
| JNDI and database | Resource lookup, borrowing/returning connections, transaction commit/rollback, DB interruption | Lookup succeeds, pool recovers properly, no connection leaks |
| Security | Authentication, authorization, security constraints, TLS, error pages, and security headers | Users access only authorized resources, sensitive data is not exposed |
| Logging and operations | Access logs, application logs, JMX/metrics, health checks, and log rotation | Logs include expected fields, metrics are scraped, alerts reflect real state |
| Performance | Steady load, peak load, soak test, and concurrency scenarios | Latency, throughput, errors, heap, GC, and threads stay within agreed thresholds |
| Recovery | Dependent DB or API outage, instance restart, redeployment after failure | App recovers as designed without unexpected data loss |

### Checking Servlet API and Classloader Compatibility

This is critical across major version upgrades. Tomcat 10 moves from `javax.servlet` to `jakarta.servlet`; applications compiled for the legacy namespace cannot automatically run as Jakarta applications. Determine whether the application has been migrated, uses an appropriate conversion tool, or must remain on a compatible legacy Tomcat branch. Filter, listener, tag library, framework, and agent libraries must also be compatible.

Check logs for `ClassNotFoundException`, `NoClassDefFoundError`, cast errors between identically named classes from different classloaders, or listener initialization failures. Inspect both JARs packaged in `WEB-INF/lib` and JARs placed at the instance level. Two versions of the same library in multiple locations can create hard-to-reproduce conflicts.

Re-run scenarios involving annotation scanning, JSP compilation, async Servlets, multipart uploads, WebSocket, and any features the application uses. A home page returning HTTP 200 does not prove these flows work.

### Checking Sessions and Cookies

Verify session lifecycle across multiple requests, timeout duration, logout, invalidation, and restart behavior. If the system uses session persistence or clustering, test that configuration and mechanism separately. Confirm cookies carry `Secure`, `HttpOnly`, `SameSite`, path, and domain attributes as required. When a reverse proxy terminates TLS, confirm Tomcat recognizes the original request as HTTPS so it does not emit cookies missing security flags.

Do not test with just one user in one browser. Run at least concurrent logins, session expiration, two concurrent sessions, and access after an instance restart if session durability is required.

### Checking JNDI and Connection Pools

Verify the JNDI name the application looks up matches the configured resource name. Confirm the JDBC driver sits in the right classloader, URL and credentials point to the sandbox, pool limits are appropriate, validation queries work, and connections are returned on both success and exception paths.

A JNDI bug may surface only the first time a rarely used feature is invoked. Therefore, exercise read, write, rollback, and timeout flows. Observe active connections, idle connections, and pool logs during sustained load.

## 8. Running Tests in Layers

Run from cheap, easy-to-diagnose checks up to multi-dependency integration tests. Each layer must have clear pass criteria before advancing to the next.

**Layer 1 — Smoke test.** Start Tomcat, inspect logs, call health endpoints, and verify application deployment. Smoke tests catch configuration, port, classloading, and basic connectivity issues immediately after deployment.

Example calling an HTTPS endpoint on the test host:

```bash
curl --fail --silent --show-error \
  --cacert ./test-ca.pem \
  --dump-header response-headers.txt \
  --output response-body.json \
  https://localhost:18443/myapp/health
```

Use an appropriate test CA to verify TLS. Avoid using `-k` to force TLS checks to pass, as it skips certificate verification and can mask configuration errors.

**Layer 2 — Functional tests.** Execute critical business flows with prepared data. Verify both returned responses and data side effects. For create or update endpoints, confirm record counts and state after the operation.

**Layer 3 — Integration tests.** Verify connections to databases, LDAP, APIs, brokers, file storage, and reverse proxies. Test cases where dependent services are slow or temporarily unavailable. Confirm timeouts and error handling do not hang requests indefinitely.

**Layer 4 — Security and compatibility tests.** Re-run authentication, authorization, TLS, cookie, file upload, request limit, and existing security checks. Cross-check against target Java and Tomcat requirements.

**Layer 5 — Performance and soak tests.** Warm up the application before measuring, then run steady load, peak load, and a soak run long enough to detect gradual heap, thread, or connection growth. Use the same script and data when comparing against the baseline.

**Layer 6 — Failure and recovery tests.** Simulate disconnecting a dependent service, restarting Tomcat, redeploying the application, and restoring the service. Confirm the application recovers by design or whether manual intervention is needed.

Do not run load tests in environments where real users could be impacted. Cap request rates and worker counts to avoid unintended strain on sandboxes or shared services.

## 9. Comparing Results and Identifying Regressions

Compare the current version and target version using the same test suite, same artifact, and same conditions. Do not compare pass/fail alone; inspect response contents, logs, and operational metrics.

Useful metrics typically include:

- **Correctness:** status codes, response bodies, headers, persisted data, and event ordering.
- **Stability:** error rate, restarts, exceptions, stuck threads, and leaked connections.
- **Performance:** throughput, p50/p95/p99 latency, CPU, heap, GC frequency, and GC duration.
- **Resources:** thread count, database connections, file descriptors, log volume, and temp directory usage.
- **Operability:** startup duration, graceful stop time, metric collection, and log quality.

For instance, if the new version still returns HTTP 200 but p95 latency doubles, thread counts rise steadily, and the connection pool fails to shrink after load ends, that warrants investigation. Conversely, a slight increase in startup time may be acceptable if it remains within agreed SLOs and does not break readiness probes.

Set thresholds before running tests. Thresholds can be grounded in SLOs, acceptable variance, or operational criteria. Avoid picking thresholds after seeing results, which tempts turning a regression into a "pass" by relaxing standards.

When a test fails, capture:

1. Tomcat version, JDK, WAR checksum, and instance configuration.
2. Scenario, input data, execution timestamp, and shortest reproduction steps.
3. Response, exception, Catalina logs, application logs, and relevant access logs.
4. Resource metrics before, during, and after the failure.
5. Outcome when re-run on the old version with the exact same artifact and data.

If the error occurs only on the new version, create a minimal experiment to isolate the offending setting or component. Do not change multiple parameters at once. When editing configuration, record the change and rerun the entire affected test group along with related smoke tests.

## 10. Common Failure Symptoms

| Symptom | Investigation Direction |
|---|---|
| `Address already in use` | Identify the process holding the HTTP, HTTPS, shutdown, or AJP port; check other instances and test port settings. |
| `ClassNotFoundException` or `NoClassDefFoundError` | Check Servlet/Jakarta namespaces, WAR dependencies, shared libraries, and classloading locations. |
| Listener or filter initialization failure | Read the full stack trace, check initialization order, dependencies, context configuration, and required APIs. |
| JNDI lookup failure | Compare resource name, declaration scope, JDBC driver, access permissions, and Tomcat resource initialization logs. |
| TLS handshake failure | Check certificate chain, hostname/SNI, truststore, protocols, and cipher suites on both client and server. |
| HTTP 404 after deploy | Check context path, WAR name, Host/Context config, file read permissions, and deployment logs. |
| HTTP 503 or hanging requests | Check readiness, thread pool, connection pool, timeouts, and dependent service health. |
| JSP error after upgrade | Clear the test instance's `work` cache, check JSP compiler, JDK, and compilation errors in logs. |
| Heap or thread count growing steadily | Compare load, thread dumps, heap usage, GC, and resource lifecycles; check for session, connection, or executor leaks. |

Only delete `work` or `temp` on a test instance while Tomcat is stopped and after saving needed logs. Do not delete production data to test a hypothesis. If an error involves configuration, reproduce it with a minimal configuration and add settings back group by group.

## 11. Testing the Rollback Procedure

An upgrade is ready only when operations knows how to revert to the previous version within the defined recovery time objective. Rehearse rollback in the test environment, including both application and data.

Reference procedure:

1. Record the current Tomcat version, JDK, WAR, configuration, and environment variables.
2. Create backups or snapshots of necessary data and configuration; verify backups are readable.
3. Stop the test instance gracefully and verify no in-flight requests remain.
4. Route test traffic back to the old instance or restart the old instance with the saved artifact and configuration.
5. Run smoke tests, critical functional tests, and data integrity checks.
6. Record recovery duration, manual steps, errors encountered, and conditions under which rollback cannot be performed.

Pay special attention to database migrations. Restoring the Tomcat binary does not automatically reverse schema or data changes made by the application. If an application release includes non-backward-compatible migrations, the rollback plan must include a separate, pre-verified data strategy.

## 12. Test Exit Criteria

Before recommending rollout of the new version, summarize results in a decision table. Example:

| Criterion | Passing Condition |
|---|---|
| Package and environment | Checksum/signature verified; Java version within supported range; clean instance starts |
| Configuration | `configtest` passes; migrated settings reviewed; no unresolved impactful warnings |
| Functionality | All critical tests pass; deviations are explained and approved |
| Integration | JNDI, database, proxy, and dependent services work in sandbox |
| Security | TLS, authentication, authorization, cookies, and access permissions meet requirements |
| Performance | Metrics stay within agreed thresholds; no leak trends or sustained degradation |
| Operations | Logging, monitoring, startup, graceful shutdown, and recovery work |
| Rollback | Recovery procedure rehearsed and meets recovery time objectives |

If a critical criterion fails, the verdict is **not ready to upgrade**. If any test is not applicable, document the scope and rationale. For accepted deviations, record the approver, impact, and post-deployment monitoring conditions.

A good test report attaches Tomcat/JDK versions, package and WAR checksums, applied configuration, test list, pass/fail results, relevant logs, metric charts, known issues, and rollback rehearsal results. This lets others reproduce the test and make evidence-based decisions.

## 13. Hands-On Exercise

Suppose a Java application is running on an existing Tomcat and the operations team wants to evaluate a new Tomcat version. Perform the following exercise in an isolated test host or container:

1. Record the Tomcat version, JDK, WAR checksum, and the application's three most critical business flows.
2. Download and verify the target Tomcat binary package; extract it into a new directory.
3. Create a new `CATALINA_BASE`, copy default configuration from the new package, and choose dedicated ports.
4. Start stock Tomcat, run `configtest`, inspect logs, and call a simple endpoint.
5. Migrate required configuration items to the new instance; document reasons and re-verify after each group of changes.
6. Deploy the same WAR, connect to a sandbox database, and run tests for login, data read/write, sessions, and TLS.
7. Run the same scenarios on the old version; compare functional results, p95 latency, error rate, heap, and connection counts.
8. Simulate a restart and rehearse rolling back to the old version.
9. Write a verdict per criterion—pass, fail, or untested—attaching evidence and next steps.

Upon completion, you should be able to pinpoint which layer any failure occurred in: package/JVM, Tomcat configuration, application, or dependent services. You should also be able to prove results were not tainted by leftover JARs, configs, or caches from prior installations.

## References

- Apache Tomcat official documentation: https://tomcat.apache.org/
- Configuration Reference for the exact Tomcat branch under test, especially Server, Connector, Context, Realm, and Valve sections.
- Migration Guide and changelog of the target version to review API changes, configuration attributes, and default behaviors.
- Operational documentation of the JDK in use to verify JVM compatibility, GC, and startup flags.
