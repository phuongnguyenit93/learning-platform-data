# Distinguishing Build-Time Configuration from Runtime Configuration

## 1. Why Must We Distinguish When Configuration Takes Effect?

When deploying Keycloak, passing a value via an environment variable does not guarantee that value is evaluated when the container starts. Some choices are used to prepare an optimized distribution during the build step; others are read when the process runs; realm, client, and user configurations reside primarily in the database.

Failing to distinguish these layers easily leads to confusing bugs:

- An environment variable was changed, yet the expected behavior did not change.
- Every startup re-prepares the distribution, making recovery times unpredictable.
- Production secrets get baked into images or build logs.
- A deployment team rebuilds an image merely to fix a client's redirect URI.
- One image is promoted across multiple environments while baking in the hostname or database account of one specific environment.

The goal of this lesson is to identify **which values are decided at which stage, where they live, and what action is required for changes to take effect**. This perspective applies to Keycloak operations generally, independent of the language of integrating applications.

## 2. Four Layers to Separate

Configuration can be organized into four practical layers:

| Layer | Decision time | Examples | Change typically requires |
|---|---|---|---|
| Artifact/image | When packaging software | Keycloak version, components included in the image | Building and deploying a new artifact |
| Keycloak build config | When preparing the optimized distribution | Database vendor, certain capabilities enabled at build | Rebuilding with the right option set |
| Server runtime config | At process startup, except where reload mechanisms exist | DB address, connection details, hostname, TLS certs | Updating config and usually restarting |
| Identity business config | Via admin/API/import workflows | Realms, clients, redirect URIs, roles, groups, auth flows | Modifying admin state in the database |

The first two layers can occur within the same Docker build, yet they are distinct concepts. Docker builds the container image; Keycloak's build command prepares Keycloak's contents inside that image. You can run Keycloak's build outside a container, and you can also build a container image without running Keycloak's optimized build step.

The last two layers also differ. Changing a database host is process configuration; adding an OIDC client is an administrative data change. They follow different deployment paths, permission models, and rollback strategies.

```mermaid
flowchart LR
    V[Version and packaged contents] --> B[Keycloak build step]
    BC[Build configuration] --> B
    B --> I[Prepared artifact or image]
    I --> S[Process startup]
    RC[Runtime config and secrets] --> S
    S --> K[Running Keycloak]
    DB[(Database: realms, clients, users)] <--> K
    AD[Admin or API] --> K
```

## 3. What Is Build-Time Configuration?

### 3.1. Build Prepares a Distribution to Run

In modern Keycloak distributions using `kc.sh` or `kc.bat`, the `build` step prepares the server based on options needed before optimized startup. The output is not merely a plain text config file; the distribution itself holds prepared state reflecting those choices.

Illustrative example in a compatible shell environment:

```sh
bin/kc.sh build --db=postgres --health-enabled=true --metrics-enabled=true
```

Meaning of this example:

- Prepares Keycloak for the PostgreSQL database type.
- Enables health and metrics capabilities belonging to the build-option group in distributions supporting these options.
- Supplies no database host, database password, or environment-specific hostname.

Option names, supported values, and classifications can change across versions. In real deployments, check the documentation and configuration help for your exact running version. Examples in this lesson illustrate the workflow rather than providing an exhaustive reference for every Keycloak release.

### 3.2. Database Vendor Differs from Database Location

These two pieces of information play different roles:

```text
Database type: PostgreSQL
Production environment database: db-prod.internal.example.vn
```

The database type affects how Keycloak is prepared to work with the corresponding database engine. Hostname, database name, and credentials are environment connection details at runtime.

By separating them, the same image built for PostgreSQL can be deployed across test and production environments pointing to different PostgreSQL servers, provided versions and remaining settings are compatible. This does not mean an image prepared for one database vendor can be switched arbitrarily to another via a runtime variable.

### 3.3. Build Values Are Persisted

After the build step, relevant build choices are recorded in the prepared distribution's state. When starting in optimized mode, Keycloak relies on that recorded state rather than re-preparing everything from scratch by default.

Consequently, setting an environment variable named after a build option at runtime is not a reliable way to alter the artifact. Whether mismatched values warn or fail depends on the version and option; the rule to uphold is never treating a runtime override as a replacement for a build.

Build options are not places for secrets. Never pass passwords or sensitive tokens into a step that can record values into artifacts, build caches, or logs. Just because a parameter looks like configuration does not make it safe to bake into a package.

## 4. What Is Runtime Configuration?

Runtime configuration supplies the values an instance needs to serve in a specific environment. Common examples include:

- Host, port, and database name to connect to.
- Database connection username and secret.
- Public hostname of the identity platform.
- TLS certificate and private key paths if Keycloak terminates TLS directly.
- Reverse proxy coordination settings per deployment model.
- Certain logging settings and operational parameters configurable at runtime in that version.

A conceptual configuration set might look like:

```text
KC_DB_URL_HOST=db-prod.internal.example.vn
KC_DB_URL_DATABASE=keycloak
KC_DB_USERNAME=keycloak_app
KC_DB_PASSWORD=<value supplied by secrets manager>
KC_HOSTNAME=https://sso.example.vn
KC_HTTPS_CERTIFICATE_FILE=/run/tls/tls.crt
KC_HTTPS_CERTIFICATE_KEY_FILE=/run/tls/tls.key
```

This is a configuration description, not a secrets file to check into source control. TLS paths must exist in the live environment with proper read permissions and match the chosen TLS termination model. If TLS terminates at a proxy, runtime config must reflect that proxy model rather than copying these lines verbatim.

### Runtime Does Not Mean Hot-Reloading Inside the Process

A setting is runtime because it is supplied for the run, yet it is still normally read at startup. Updating a value in a secret store or swapping a file does not guarantee a running process reloads it automatically.

Ask separately:

1. Can the value be supplied at startup?
2. Does the component support reloading this value while running?
3. If so, what are the conditions and reload mechanism?

Without confirmed reload support for that exact option and version, plan changes through controlled redeployment or restarts. Do not assume all environment variables or certificates refresh automatically.

### Startup Still Performs Substantial Work

Starting via the optimized path does not eliminate connecting to the database, validating configuration, opening network listeners, or running initialization tasks required by that version. During upgrades, schema changes and data compatibility must still be evaluated.

The word "optimized" describes leveraging the pre-built distribution; it is not a promise that the process skips all startup work or cannot fail.

## 5. Configuration Source Does Not Determine Configuration Lifecycle

A value may be supplied via CLI flags, environment variables, or configuration files. That is the **input source**, distinct from whether the option belongs to build time or runtime.

For example:

```text
KC_DB=postgres
```

If provided before running `build`, the value participates in the preparation step. If set only when launching an already optimized artifact, it does not automatically re-prepare that artifact for a different choice.

Likewise:

```text
KC_HOSTNAME=https://sso.example.vn
```

This value typically belongs to server runtime configuration, even if declared inside a deployment manifest rather than passed directly on the command line.

A useful breakdown table:

| Question | Example answer |
|---|---|
| Which stage does the option belong to? | Build or runtime per Keycloak version |
| Where does the value come from? | CLI flag, environment variable, config file, or supported source |
| Which value wins on overlapping sources? | Per the configuration system's precedence order |
| Is there persisted build state to match? | Yes, for build options of an optimized distribution |
| Does changing it need a restart or rebuild? | Determined by option lifecycle, not file format |

For standard server options, CLI arguments, environment variables, and files follow Keycloak's precedence order; consult the exact version when multiple sources declare the same key. Saved build state is an additional dimension that cannot be brushed aside simply by claiming "environment variables have higher priority."

An easily controlled practice is avoiding declaring the same value in multiple places. If a hostname appears in the image, a mounted file, a manifest, and CLI flags, tracing the effective source becomes significantly harder.

## 6. `build`, `start`, and `start --optimized`

### 6.1. Explicit Build

Pre-build workflow:

```sh
bin/kc.sh build --db=postgres --health-enabled=true --metrics-enabled=true
```

Then provide runtime configuration and launch:

```sh
bin/kc.sh start --optimized
```

These illustrative commands assume the operator has supplied all required production settings, including database and appropriate TLS or proxy configuration. They are not a complete production deployment recipe consisting of just two lines.

The benefit of this workflow is locking down the build-option set early and producing a testable artifact before promotion to runtime environments.

### 6.2. Startup with Automatic Preparation

With standard startup, Keycloak can run preparation when needed based on current configuration and state. This is convenient in some environments, but carries consequences:

- Time from process start to readiness can be longer.
- Runtime results can depend on build options present in the launch environment.
- Distribution contents may require writable storage for preparation.
- Instances sharing an image but receiving different environment variables may no longer behave identically as expected.

Do not describe this as "Keycloak always rebuilds everything on every start." Behavior depends on state and configuration changes. What matters is that this startup path can inject preparation work right during service recovery.

### 6.3. Optimized Startup Requires a Matching Artifact

`start --optimized` fits when required build steps have already run and packaged contents have not been altered inconsistently.

It does not mean:

- Any arbitrary image is automatically a properly prepared image.
- Build options can be swapped freely at runtime.
- Database or public URL configuration is unnecessary.
- Development settings can be used in production.
- Compatibility checks are unnecessary during Keycloak upgrades.

If contents or build options change, produce a new artifact through the same controlled pipeline rather than patching a live serving container in place.

## 7. Example Organization of Images and Environment Configurations

### 7.1. Images Hold Stable Decisions

Conceptual Dockerfile example:

```dockerfile
ARG KEYCLOAK_IMAGE

FROM ${KEYCLOAK_IMAGE} AS builder

ENV KC_DB=postgres \
    KC_HEALTH_ENABLED=true \
    KC_METRICS_ENABLED=true

WORKDIR /opt/keycloak
RUN /opt/keycloak/bin/kc.sh build

FROM ${KEYCLOAK_IMAGE}
COPY --from=builder /opt/keycloak/ /opt/keycloak/

ENTRYPOINT ["/opt/keycloak/bin/kc.sh"]
CMD ["start", "--optimized"]
```

`KEYCLOAK_IMAGE` should be supplied by the build system using a chosen version or pinned digest. Both stages must use compatible sources; using the same digest avoids floating tag drift between pulls.

What is intentionally excluded from the image:

- Production environment hostname.
- Database password.
- TLS private keys.
- SMTP credentials or client secrets.
- Real user realm data.

Leaving no default value on the base image argument forces the build pipeline to make an explicit choice. In real deployments, add organizational controls such as trusted registries, artifact scanning, and version provenance tracking.

### 7.2. Runtime Supplies Environment Differences

The same artifact can be deployed with two configuration sets:

| Value | Staging / Test | Production |
|---|---|---|
| Hostname | `https://sso-test.example.vn` | `https://sso.example.vn` |
| DB host | `db-test.internal.example.vn` | `db-prod.internal.example.vn` |
| DB account | Dedicated test account | Dedicated production account |
| DB secret | Test secret | Production secret |
| TLS material | Appropriate test certificate | Production public certificate |
| Build profile | PostgreSQL, health, and metrics prepared | Same profile if needs match |

Sharing an image does not mean sharing data, accounts, or keys across environments. Each environment still needs separate access controls and protection policies.

If one environment needs a different set of build capabilities, it may require a distinct artifact variant. Do not chase "one image for every case" by letting instances alter build options on startup.

### 7.3. Realm Configuration Follows a Different Flow

Once Keycloak connects to the database, environment realms and clients are read from corresponding administrative data. The following changes do not require rebuilding the server binary merely because their values changed:

```text
Add client learning-web
Edit client redirect URI
Add role course-editor
Change user groups
Adjust realm authentication flow
Update realm SMTP settings
```

These changes can still be highly sensitive. They require administrative permissions, change tracking, and impact testing. Not needing a rebuild does not make them low-risk changes.

Nor should you promise that every admin change instantly updates all existing sessions or issued tokens. For example, changing a role in the database does not rewrite the payload of a JWT already held by an API. Evaluate behavior against session policies, token policies, and how applications consume identity data.

## 8. Secrets Must Follow Their Own Lifecycle

A helpful rule is separating three groups:

| Group | Examples | Management approach |
|---|---|---|
| Non-sensitive build choices | Database type, health/metrics capabilities | Defined in deployment code and build records |
| Non-secret runtime config | Hostname, DB host, approved log levels | Environment-specific config under change control |
| Secrets | DB password, TLS keys, mail credentials | Dedicated secret store with least-privilege access |

### Why Keep Secrets Out of Images?

Images are copied to registries, build caches, scanners, and multiple runtime nodes. Deleting a file in a later layer does not prevent extracting sensitive content from earlier layers. Build commands and diagnostic outputs can also expose values.

Therefore, never place secrets in `ARG`, `ENV`, `COPY`ed files, or build command lines expecting later deletion to suffice. If a build step genuinely needs a transient secret, use the build system's secret mounting mechanism and verify the output artifact does not retain it. However, Keycloak's database connection details are not needed to prepare the artifact.

Runtime injection does not automatically prevent every leak either. Access to view manifests, inspect process descriptions, read mounted files, or read configuration logs must all be controlled. Never dump the full environment or full resolved config when they can contain secrets.

### Secret Rotation Differs from Rebuilding

When rotating a database password, the goal is updating what the process uses to connect and verifying new connections. There is usually no reason to build a new Keycloak image just because a password changed.

A rotation plan must account for:

1. How the database allows transitioning from old credentials to new ones.
2. Where secrets are issued and instance read permissions.
3. Whether the process requires a restart or has supported reload behavior.
4. Existing open connections and behavior when opening new connections.
5. Revoking old credentials after verification.

If you only update the secret in the vault without ensuring the process picks up the new value, outages may surface only later when the connection pool opens new connections or a node restarts.

## 9. Embedding This Distinction in the Release Process

### 9.1. Inputs to a Build

A build record should identify:

```text
Base Keycloak version or digest
Versions of any additionally packaged assets
Build option set and values
Build configuration source
Output artifact identifier
Artifact verification results
```

This list contains no runtime secrets. It answers whether two instances truly run the same artifact and the same build choices.

### 9.2. Inputs to a Deployment

A deployment record adds:

```text
Selected artifact
Target environment and cluster
Controlled runtime configuration set
References to secrets, not copies of values
Certificate delivery and mounted file details
Realm configuration change version if applicable
Database compatibility plan for upgrades
```

Separating the two records distinguishes "same software, different environment" from "different software." This is invaluable when investigating discrepancies between staging and production.

### 9.3. Checking at the Right Stage

| Stage | What to verify |
|---|---|
| Post-build | Artifact has expected version, build options, and packaged contents |
| Pre-deploy | Runtime config complete, secrets authorized, TLS/proxy paths aligned |
| At startup | No unexpected preparation triggered, DB connection and readiness valid |
| Post-deploy | Metadata/issuer, login, callback, and token exchange work |
| Post-realm change | Target clients, flows, permissions, and impacted journeys |

Do not treat a successful `build` as proof that the production database is reachable. Build and runtime have different responsibilities. Conversely, an instance starting up does not prove every client has valid redirect URIs or permissions.

## 10. Commonly Confused Scenarios

### Scenario 1: Setting `KC_METRICS_ENABLED=true` Produces No Expected Output

If the artifact was built with a different choice and launched in optimized mode, merely adding a runtime variable is not proof that metrics capability was prepared properly.

Check:

1. Is this a build option in the running version?
2. What value was actually used during the build step?
3. Is the running artifact the exact one just produced?
4. Is the server exposing the endpoint on the right interface/port?
5. Are proxies, firewalls, and scrapers connecting to the right target?

Correct build config only prepares the capability. It does not guarantee the endpoint is routed or restricted to authorized callers.

### Scenario 2: Changing PostgreSQL Host, Rebuilding Image Does Not Fix the Error

The host address is runtime information. Locate where the effective value is supplied: manifest, mounted file, environment variable, or CLI flag. A higher-precedence source may still hold the old address.

Also verify DNS, network access rules, credentials, and database TLS if applicable. Rebuilding the same artifact with the same build options does not fix environment connection parameters.

### Scenario 3: Editing a Redirect URI and Waiting for a Rolling Restart

A redirect URI is client configuration inside a realm, not a server build option. If updated through proper administrative workflows, rebuilding the image is generally unnecessary just to persist that value.

However, verify the application sends the right redirect URI and targets the right realm/client. Editing a client in staging does not automatically update the corresponding client in production.

### Scenario 4: Container Starts Very Slowly After a Manifest Change

The environment may be running automatic preparation on startup due to a build-option change. Or the cause could be DNS, database, migration, resources, or storage.

Do not blame all startup latency on builds. Separate timestamps in logs: distribution preparation, server startup, dependency connections, and reaching readiness. Only then decide whether to move preparation back into the build pipeline or fix runtime dependencies.

### Scenario 5: Same Image, Yet Nodes Behave Differently

Check both image digest and effective configuration. The same tag does not prove identical contents if tags are mutable. Even the same digest is not enough if nodes receive different runtime configs, secrets, mounted files, or startup arguments.

If re-preparation at start is allowed, different build options can also produce different prepared states. Deployment records must track these layers separately to avoid equating "same image name" with "identical system."

## 11. Changes, Rollbacks, and Persistent Data

A single change may span multiple layers simultaneously. For instance, upgrading Keycloak to a new version may involve rebuilding the artifact, changing a runtime option, and updating database data.

Rollback paths therefore require more than reverting to an old image:

- If only a runtime hostname or log level changed, roll back configuration per deployment procedure.
- If a build option changed, use the corresponding previously prepared and tested artifact.
- If realm/client data changed, have a way to restore or revert that administrative data.
- If an upgrade altered schemas or data formats, the old image may no longer be compatible with the current database.

Evaluate rollbacks against the upgrade guide for your exact version and maintain suitable data recovery plans. An immutable artifact gives software traceability, not automatic database undo.

Similarly, packaging a realm import file inside an image does not turn realm config into "build configuration." That file is input data to an initialization/import operation. Know when it runs, its applicability conditions, and whether it affects existing realms. Never assume replacing the file and restarting always updates existing admin state as desired.

With multiple tenants or realms, business configuration changes should be kept cleanly separated from server releases. A single tenant's redirect URI typo should never prompt rebuilding the entire server artifact or overwriting other tenants' settings.

## 12. How to Classify Any New Option

Instead of memorizing a fixed option list, walk through these questions:

1. **Is this server config or realm/client data?** If admin data, identify the responsible API or admin workflow.
2. **If server config, how does docs for this exact version classify it?** Look for build-time markers and supported values.
3. **Where does the value come from?** Avoid duplicate declarations or stale higher-priority overrides.
4. **With what value was the artifact prepared?** Cross-check build records and the running artifact.
5. **Does it contain secrets or vary by environment?** Pick the proper runtime mechanism when it is runtime config.
6. **Does it need a rebuild, restart, reload, or data edit?** Follow the verified lifecycle rather than habit.
7. **Which observable behavior verifies the change?** Pick a concrete check such as endpoint, DB connection, issuer, or login flow.

Example application:

| Desired change | Initial classification | Execution path |
|---|---|---|
| Switching database engine | Build and data plan | Prepare matching artifact, plan data migration |
| Changing DB host within same supported engine | Runtime | Update connection config and deploy controllably |
| Rotating DB password | Runtime secret | Rotate and ensure process picks up new value |
| Changing public hostname | Runtime and related integration settings | Check issuer, redirects, TLS, email, and clients |
| Adding an OIDC client | Administrative data | Update realm per permissions and workflow |
| Enabling an option marked build-time | Build | Produce new artifact and verify exposed capability |
| Replacing TLS keys | Runtime with deployment-specific apply | Issue cert/key, reload or restart as supported |

The invariant to preserve is giving every decision its right owner: the artifact describes the software and build choices, runtime describes the execution environment, and the administrative database describes the identity domain. When these three parts are clearly separated and traceable, deploying, recovering, and scaling Keycloak becomes far easier to control.
