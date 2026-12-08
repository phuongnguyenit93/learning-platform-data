# Creating Reproducible Environments and Saving Configuration Evidence

When a Tomcat test fails, the result is only useful if the team can rebuild the exact environment that produced it. A log line like "application returned HTTP 500" is not enough to identify the root cause: the failure may depend on the JDK build, Tomcat patch, Connector settings, environment variables, database state, timezone, or how the application was packaged.

A reproducible environment is one where every component affecting behavior has been identified, version-pinned, and initialized through a repeatable procedure. Configuration evidence is the collection of files and records capturing what was actually used during a test run. These two practices reinforce each other: configuration establishes the test conditions; evidence enables others to verify those conditions.

This lesson guides you through building reproducible Apache Tomcat test environments, recording configuration, and saving sufficient evidence to investigate failures or compare results across runs.

## 1. Identify Factors That Must Be Pinned

Not every detail of a machine affects test outcomes. Start by listing the factors capable of changing application behavior.

| Category | Information to Record | Why It Matters |
|---|---|---|
| OS and architecture | Distribution, version, CPU architecture, OS image | Affects native libraries, file paths, permissions, and system behavior |
| Java | JDK vendor, full version, build number, JVM options | Affects bytecode, TLS, garbage collection, charset, and compatibility |
| Tomcat | Full version, distribution, loaded libraries | Affects Servlet API, Jakarta namespace, Connector, and deployment behavior |
| Application | Git commit, build command, dependency versions, WAR checksum | Identifies the exact source code and artifact under test |
| Tomcat configuration | server.xml, context.xml, web.xml, logging.properties, setenv.sh or setenv.bat | These values govern ports, thread pools, classloaders, logging, and app resources |
| Dependent services | Database, cache, message broker, mock services, versions and configs | Integration errors often depend on service versions and state |
| Test data | Schema, migrations, seed data, identifiers, initialization order | Prevents results from depending on leftover data from previous runs |
| Runtime context | Environment variables, timezone, locale, charset, DNS, proxy, and ports | Eliminates differences between dev machines, CI, and test environments |
| Test execution | Command run, test suite, parameters, random seed, start timestamp | Enables repeating the exact operation and comparing outcomes |

For Tomcat, record both the Java version and Tomcat version. For example, Tomcat 9 uses the Java EE namespace with APIs like `javax.servlet`, whereas Tomcat 10 and later move to Jakarta EE with `jakarta.servlet`. An application compiled for one API generation may not run directly on the other.

Record full versions rather than just "Java 21" or "Tomcat 10." Minor patch updates, JDK vendors, and build numbers can still change TLS behavior, trust certificates, JVM bugs, or runtime behavior.

## 2. Organize Environment and Evidence Directories

Separate version-controlled configuration from per-run generated artifacts. Reference layout:

~~~text
tomcat-test/
├── compose.yaml
├── .env.example
├── .gitignore
├── conf/
│   ├── server.xml
│   ├── context.xml
│   └── logging.properties
├── app/
│   └── sample-app.war
├── test-data/
│   ├── schema/
│   └── seed/
├── scripts/
│   ├── start-test.sh
│   └── capture-evidence.sh
└── evidence/
    └── <run-id>/
        ├── manifest.yml
        ├── runtime-version.txt
        ├── compose-config-sanitized.yml
        ├── config-check.txt
        ├── startup.log
        ├── application.log
        ├── access.log
        ├── checksums.txt
        └── test-results/
~~~

Template config files, setup scripts, and synthetic test data should be managed in Git. The `evidence` directory is created per run; it can be stored in CI or an artifact repository with an appropriate retention policy.

Never put passwords, tokens, private keys, session cookies, personal data, or credentials into Git or evidence bundles. Place secrets in a secret store or protected environment file excluded from Git. `.env.example` should contain only variable names and placeholder values. When saving resolved configurations, produce a sanitized version with secrets stripped before sharing.

Each run should have a unique identifier, such as a UTC timestamp combined with the build ID. Never write multiple runs into the same directory because old logs and checksums can be confused with new results.

## 3. Pin Runtime Versions and Create Isolated Tomcat Instances

### 3.1. Pin Versions

In container environments, select an image with specific Tomcat and JDK versions. After pulling the image, record its digest and reference that digest for reproducible runs. Tags can be updated over time; a digest uniquely identifies the exact image contents.

The Compose example below uses the `TOMCAT_IMAGE` variable. A local `.env` file must supply the version- and digest-pinned image reference before running:

~~~yaml
services:
  tomcat:
    image: ${TOMCAT_IMAGE:?Set a version-pinned image reference in .env}
    ports:
      - "127.0.0.1:18080:8080"
    environment:
      CATALINA_OPTS: "-Xms512m -Xmx512m -Duser.timezone=UTC -Dfile.encoding=UTF-8"
    volumes:
      - ./conf/server.xml:/usr/local/tomcat/conf/server.xml:ro
      - ./app/sample-app.war:/usr/local/tomcat/webapps/ROOT.war:ro
      - ./logs:/usr/local/tomcat/logs
    restart: "no"
~~~

This is a structural template. Container paths must be adjusted for your chosen Tomcat image. Pin the image using a real `registry/repository:tag@sha256:digest` reference; never use `latest` or floating tags as a reproducibility baseline. For example, mounting a WAR read-only requires compatible Host settings: if `unpackWARs` is enabled, Tomcat may need write access to unpack the application directory. Set `unpackWARs="false"` to run directly from the WAR, or copy the WAR into a writable `webapps` area during initialization and inspect deployment logs.

Example `.env.example` file:

~~~dotenv
# Replace with the chosen Tomcat/JDK image and digest from the registry.
TOMCAT_IMAGE=registry.example/tomcat-test:10.1.x-jdk21@sha256:replace-with-real-digest
~~~

Do not use this placeholder value in real runs. Replace it with an approved image, verify the digest, and record the final reference in the run manifest.

If running Tomcat directly on a host instead of in a container, pin the installation directory and create a separate `CATALINA_BASE` per environment. `CATALINA_HOME` points to the Tomcat installation; `CATALINA_BASE` holds the instance's own configuration, logs, applications, temp directory, and work data. This separation allows multiple test environments to share one installation without overwriting each other's config or logs.

Linux example:

~~~bash
export JAVA_HOME=/opt/jdk-21
export CATALINA_HOME=/opt/apache-tomcat-10.1.x
export CATALINA_BASE="$PWD/.run/tomcat-test"

mkdir -p "$CATALINA_BASE"/{conf,logs,temp,webapps,work}
cp -a "$CATALINA_HOME/conf/." "$CATALINA_BASE/conf/"
cp sample-app.war "$CATALINA_BASE/webapps/ROOT.war"

"$CATALINA_HOME/bin/catalina.sh" configtest
"$CATALINA_HOME/bin/catalina.sh" run
~~~

Substitute paths and versions pinned for your project. Never modify the shared installation directly between runs. Each run should initialize `CATALINA_BASE` from version-controlled standard configuration before loading the application and test data.

### 3.2. Pin Tomcat Configuration

Save all configuration files that influence the test, at minimum those actively used:

- `server.xml`: Connectors, ports, protocols, TLS, Engine, Host, and related settings.
- `context.xml` or application-specific Context files: sessions, resources, `reloadable`, and context attributes.
- `web.xml`: Default web application settings and Servlet-related declarations.
- `logging.properties`: Log levels, handlers, formatters, and log locations.
- `setenv.sh` or `setenv.bat`: JVM options and `CATALINA_OPTS` if used by the project.
- Files in `conf/Catalina/localhost`: Per-context-path deployment configurations.
- Application config files: Service URLs, connection pools, JNDI names, and feature flags.

Do not copy a `server.xml` from another environment and assume it fits. Check host-specific values such as keystore paths, ports, bind addresses, hostnames, and log paths. For TLS, save Connector settings, protocol versions, and public certificate fingerprints; do not save private keys in routine evidence.

For performance tests, also pin settings such as `maxThreads`, `acceptCount`, `maxConnections`, `connectionTimeout`, heap limits, and the garbage collector. For functional tests, still record settings that can affect outcomes, but avoid changing batches of performance parameters without a specific hypothesis.

### 3.3. Pin Dependent Services and Data

If the application uses a database, pin the image or server version, schema, migrations, and seed data. Each run should create a fresh database or schema, load deterministic seed data, and then run tests. Avoid sharing a development database whose data changes constantly.

For external services, prefer stubs or mocks with deterministic responses. If connecting to a real service is necessary, record the environment endpoint, API version, proxy configuration, timeouts, and dependency state at runtime. Never save tokens or authorization headers in evidence.

## 4. Initialize and Verify the Environment

Before running tests, follow a fixed sequence:

1. Check out the exact Git commit and verify working tree state. If uncommitted changes exist, save the required patch in protected storage so others can reproduce the source.
2. Start the pinned image and dependent services.
3. Create test data from version-controlled schema and seeds.
4. Start Tomcat with the selected configuration.
5. Verify configuration, runtime versions, and application status.
6. Execute the exact test command, parameters, and dataset.
7. Collect logs, test results, checksums, and manifest before tearing down the environment.

With a direct Tomcat installation, `configtest` checks configuration readability before startup:

~~~bash
"$CATALINA_HOME/bin/catalina.sh" configtest
~~~

In containers, run equivalent commands through Compose:

~~~bash
docker compose config --quiet
docker compose up -d
docker compose exec -T tomcat /usr/local/tomcat/bin/catalina.sh configtest
docker compose exec -T tomcat /usr/local/tomcat/bin/catalina.sh version
docker compose ps
~~~

The service name `tomcat` in these commands must match `compose.yaml`. If the image lacks the expected tools or scripts, use the equivalent commands provided by that image and document them in the manifest.

After Tomcat starts, check the application's health endpoint. For example, if the app exposes `/health`:

~~~bash
curl -fsS http://127.0.0.1:18080/health
~~~

Replace the endpoint with your application's real path. An HTTP 200 response only proves that endpoint is responding; it does not replace integration tests for databases, JNDI, sessions, or external services.

When testing through a reverse proxy or load balancer, test both direct access to Tomcat and access through the proxy if required by test goals. Record forwarded headers, scheme, host, and context path because proxy configuration can alter redirects, `Secure` cookies, or URLs generated by the application.

## 5. Collect Configuration Evidence

Evidence must answer three questions: which components were used in the run, how they were configured, and what results the tests produced.

A minimal evidence bundle should include:

| Evidence | Contents to Save | Notes |
|---|---|---|
| Manifest | Run ID, UTC timestamp, Git commit, JDK, Tomcat, image digest, artifact checksum, and test command | Exclude secrets |
| Tomcat configuration | Configuration files used and their checksums | Keep exact tested originals |
| Container configuration | Resolved or sanitized Compose config, image digest, and service info | Strip passwords, tokens, and sensitive env vars |
| Runtime versions | Output of `java -version` and `catalina.sh version` | Include JDK vendor |
| Logs | Startup logs, application logs, access logs, and dependency logs | Preserve timestamps and timezones |
| Test results | Command run, test reports, exit code, seed, and duration | Save failed tests as well |
| Checksums | SHA-256 of the WAR and key config files | Used to detect altered artifacts or configs |
| Data environment | Schema version, migrations, and seed set identifier | Use synthetic or anonymized data only |

Example creating an evidence directory and collecting basic artifacts on Linux:

~~~bash
set -eu

RUN_ID="$(date -u +%Y%m%dT%H%M%SZ)"
EVIDENCE_DIR="evidence/$RUN_ID"
mkdir -p "$EVIDENCE_DIR"

git rev-parse HEAD > "$EVIDENCE_DIR/git-commit.txt"
git status --short > "$EVIDENCE_DIR/git-status.txt"
java -version 2> "$EVIDENCE_DIR/host-java-version.txt"

docker compose config > "$EVIDENCE_DIR/compose-config-raw.yml"
docker compose ps > "$EVIDENCE_DIR/compose-ps.txt"
docker compose exec -T tomcat /usr/local/tomcat/bin/catalina.sh version > "$EVIDENCE_DIR/tomcat-version.txt"
docker compose exec -T tomcat java -version > "$EVIDENCE_DIR/container-java-version.txt" 2>&1
docker compose logs --no-color --timestamps > "$EVIDENCE_DIR/startup-and-runtime.log"

sha256sum app/*.war conf/server.xml conf/context.xml > "$EVIDENCE_DIR/checksums.txt"
~~~

The command above writes the raw Compose config. Before saving or sharing that file, review and strip any secret values. Better yet, design configuration so secrets are supplied via a secret store and never appear in the resolved Compose output. If the checksum command lists files that do not exist, adjust the list to match actual files used; do not silently ignore errors.

On Windows PowerShell, you can compute checksums with:

~~~powershell
Get-FileHash -Algorithm SHA256 -LiteralPath "./app/sample-app.war"
Get-FileHash -Algorithm SHA256 -LiteralPath "./conf/server.xml"
~~~

You can record Java version output with `java -version` and Tomcat version with `catalina.bat version`. When collecting logs, preserve full timestamps and process exit codes; do not copy only the last few lines and lose startup context.

### 5.1. Write a Manifest for Every Run

The manifest is a concise, structured summary stored alongside evidence. Example:

~~~yaml
run:
  id: "20261128T090000Z-build-184"
  started_at_utc: "2026-11-28T09:00:00Z"
  finished_at_utc: "2026-11-28T09:04:32Z"

source:
  repository: "sample-application"
  git_commit: "replace-with-commit-sha"
  working_tree_clean: true
  build_command: "./mvnw clean package"

application:
  artifact: "app/sample-app.war"
  sha256: "replace-with-real-sha256"

runtime:
  os_image: "replace-with-pinned-image"
  architecture: "linux/amd64"
  java_vendor: "replace-with-vendor"
  java_version: "replace-with-full-version"
  tomcat_version: "replace-with-full-version"
  tomcat_image_digest: "sha256:replace-with-real-digest"
  timezone: "UTC"
  file_encoding: "UTF-8"

configuration:
  files:
    - path: "conf/server.xml"
      sha256: "replace-with-real-sha256"
    - path: "conf/context.xml"
      sha256: "replace-with-real-sha256"
  secret_source: "test secret store; values excluded"

test:
  command: "./mvnw verify"
  dataset: "seed-v3"
  random_seed: 481516
  exit_code: 0
  report: "test-results/"
~~~

The `replace-with...` placeholders must be populated from the actual run. The manifest should not contain passwords, tokens, private keys, cookies, connection strings with credentials, or personal data. If tests use random data, record the seed and initialization method so the same dataset can be regenerated.

If the environment changes mid-run—for example, a service is upgraded or configuration is edited—record the timestamp and change. Never edit an old manifest to make results appear consistent; create new evidence for a new run.

### 5.2. Link Logs and Test Results

Logs must have clear timestamps and timezones. Use UTC for collection timestamps to compare logs across machines. If the application supports correlation IDs or request IDs, record the corresponding IDs in the test report to trace requests across access logs, application logs, and dependency logs.

When a test fails, save:

- Test name, inputs, and failing step.
- HTTP status, relevant response details, and response time.
- Full stack trace along with log lines before and after the error.
- Access log entries for the related request.
- State of Tomcat and dependent services at the time of failure.
- Exit code of the test command and completion timestamp.

Do not save logs only on failure. Logs from passing runs serve as a valuable baseline to detect configuration or behavioral drift.

## 6. Reproduce a Run

A good reproduction procedure starts from a clean state and reuses the exact inputs recorded in the manifest.

Example container workflow:

~~~bash
# 1. Check out the exact source code.
git checkout <recorded-commit>

# 2. Verify the pinned image.
docker pull "$TOMCAT_IMAGE"

# 3. Validate configuration before starting.
docker compose config --quiet

# 4. Start dependent services and Tomcat.
docker compose up -d

# 5. Verify runtime.
docker compose exec -T tomcat /usr/local/tomcat/bin/catalina.sh version

# 6. Load schema and seed according to project procedure.
# Run version-controlled migration/seed scripts.

# 7. Run the exact test command recorded in the manifest.
./mvnw verify

# 8. Collect evidence for the new run.
docker compose logs --no-color --timestamps
~~~

Replace `<recorded-commit>` with the actual commit and use the project's migration, seed, and test commands. If the manifest notes `working_tree_clean: false`, a securely stored patch is required to restore the exact uncommitted changes.

After reproducing, compare the new manifest and checksums against the original run. If the WAR checksum differs, determine whether the difference comes from source code, dependencies, JDK, or build process. If configuration checksums differ, check which config changed. If all checksums match yet results still differ, compare data, timing, dependent services, DNS, proxy, and system load.

Reproduced runs do not need identical durations or log line ordering. What matters is comparing influential inputs and observable behavior: HTTP status codes, test outcomes, errors, performance figures, and predefined conditions.

## 7. Common Causes of Non-Reproducible Environments

| Symptom | Common Cause | How to Check |
|---|---|---|
| Passes on one machine, fails on another | Different JDK or Tomcat patch; Jakarta/Javax API mismatch | Compare full versions and artifact checksums |
| Fails only after several runs | Stale data, leftover sessions, uncleaned `work`/`temp` dirs, or dirty database | Create fresh `CATALINA_BASE` and database per run |
| Application reads wrong configuration | Confusing `CATALINA_HOME` and `CATALINA_BASE` or wrong mount path | Record runtime paths and inspect actual loaded config files |
| Incorrect redirects or cookies behind proxy | Wrong scheme, host, proxy headers, or `proxyName`/`proxyPort` config | Compare direct vs. proxied access; inspect forwarded headers |
| Intermittent TLS errors across hosts | Different truststores, JDKs, certificates, or system clocks | Record JDK, truststore source, cert fingerprints, and UTC time |
| Flaky integration tests | Dependent services not ready or shared test data mutated | Wait for readiness, isolate data, and record dependency state |
| Insufficient logs for investigation | Log rotation, missing access logs, unsynchronized clocks, or tail-only capture | Check `logging.properties`, system time, and capture scope |
| Different build outputs | Unpinned dependencies, mutable repositories, or different build environments | Pin dependencies, record build tool and WAR checksum |

Tomcat-specific points to watch:

- Connector configuration can cause failures that appear only under concurrent load, timeouts, or long-lived connections. Record relevant thread and connection limits.
- Context, JNDI, and Resource configs can point the application to the wrong database or different pool settings. Save resource names and sanitized configuration.
- Classloaders and JARs placed in Tomcat's `lib` directory can override library versions used by the application. Record extra libraries installed outside the WAR.
- Session persistence can let state from a previous run affect the next run. Explicitly determine whether persistent sessions are enabled and clear state according to test procedures.
- TLS depends on the JDK, truststore, keystore, and Connector config. Record only fingerprints and necessary public metadata; protect private keys.

## 8. Managing and Sharing Evidence Safely

Test evidence often contains more sensitive information than expected. HTTP logs can contain query strings, cookies, email addresses, or user data. Config files can contain passwords; process dumps can expose environment variable values. Before sharing:

1. Review logs and configs to strip credentials, tokens, cookies, private keys, and personal data.
2. Retain variable names, config structure, versions, and checksums needed for reproduction.
3. Use dedicated synthetic accounts, certificates, and test data.
4. Restrict read permissions and retention windows on evidence per project policy.
5. Note which files were sanitized and what content was redacted so recipients understand the evidence's scope.

If sensitive evidence must be shared for investigation, use an access-controlled store and share a reference to the run ID. Never attach secrets directly to tickets or public chats.

## 9. Completion Criteria

A Tomcat test environment can be considered reproducible when the team can perform all of the following:

- [ ] Identify the exact JDK, Tomcat, OS, or container image used.
- [ ] Retrieve the exact source code and application artifact by commit and SHA-256.
- [ ] Restore the influencing Tomcat and application configuration files.
- [ ] Initialize dependent services, schemas, and seed data from a clean state.
- [ ] Rerun the exact test command with the same parameters and seed.
- [ ] Correlate logs, test reports, exit codes, and execution timestamps.
- [ ] Share evidence without exposing secrets or personal data.

In CI pipelines, automatically generate a manifest, checksums, and logs for every build/test run. On failure, attach the run ID and evidence path to the test report. This practice shifts teams from vague bug descriptions to verifiable, reproducible, and comparable runs while reducing time spent chasing environment drift.
