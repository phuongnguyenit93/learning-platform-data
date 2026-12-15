# Build Options, Runtime Options, and Optimized Container Images

A setting present in an environment variable is not guaranteed to take effect when a container starts. Keycloak distinguishes options participating in the server preparation/build step from options read at runtime. Confusing these two groups can cause a deployment to use stale settings, perform extra work unexpectedly at startup, or fail to start as intended.

Optimized container images move preparable work into the pipeline, producing consistent artifacts and reducing work at runtime. The goal is not just faster startup, but knowing precisely which code, providers, and capabilities every replica runs.

This lesson belongs to the **Data and Configuration** chapter and focuses on packaging/operating production Keycloak, independent of the language or framework of integrated applications.

## 1. Three Phases to Distinguish

### 1.1. Artifact Preparation and Server Build

In this phase, the pipeline selects the Keycloak version, database vendor, optional features, providers, and options marked as build-time by that release. Keycloak prepares the server according to those choices.

This is not the process of issuing tokens or creating realms. It is a phase for building a ready-to-run server artifact.

### 1.2. Runtime Startup

At runtime, the server needs environment-specific inputs: database connection details, credentials, public hostname, proxy parameters, and supported runtime options.

These values typically differ between staging and production, or change during credential rotation. They should not be hardcoded into the image merely because they can be written using `ENV` in a Dockerfile.

### 1.3. Realm/Client Data Configuration

Realms, clients, roles, groups, authentication flows, and many identity business configurations are managed in Keycloak data. This is a different layer from server build/runtime options.

```mermaid
flowchart LR
    SRC[Keycloak version and providers] --> BUILD[Build with build-time options]
    BUILD --> IMG[Digest-pinned immutable image]
    IMG --> RUN[Runtime startup]
    ENV[Environment config and secrets] --> RUN
    RUN --> DATA[(Database: realms, clients, users, permissions)]
```

Using the same image does not prove two environments share the same realm policies. Conversely, importing the same realm does not prove two servers share the same features/providers.

## 2. Classifying Build Options and Runtime Options

Exact options must be checked against the Keycloak version in use. Do not assume that any name starting with `KC_` is runtime; environment variables are just one delivery mechanism.

| Category | Typical Examples in Corresponding Model | Classification Rationale |
|---|---|---|
| Build-time | Database vendor, certain features, enabling health/metrics capabilities per version | Affects the server prepared during the build step |
| Runtime | Database address, username/password, hostname, and supported proxy options | Depends on the execution environment |
| Pre-build artifacts | Custom providers and related dependencies | Server must be prepared with the right artifact set |
| Realm data | Clients, roles, authentication flows, identity providers | Belongs to identity state/configuration in data |

Example of intent:

```text
Build:
  Database vendor = PostgreSQL
  Health capability = enabled per design
  Metrics capability = enabled per design
  Provider set = verified versions

Runtime:
  Database endpoint = corresponding environment's database
  Database credential = fetched from secret manager
  Public hostname = canonical address of the environment
  Proxy/TLS configuration = matches actual topology
```

### Changing a Build Option Requires an Appropriate Artifact

If an image was built for one database vendor or feature set, do not assume supplying a different value during `start --optimized` will fully reconfigure the server.

Depending on the version and option, mismatches can cause warnings, errors, or values failing to take effect as expected. The operational rule is: changes with build-time meaning must go through the build step and verification of a new artifact.

Do not just check an environment variable in a manifest and conclude the server used that value.

## 3. `start`, `start --optimized`, and `start-dev`

### `start`

The supported production launch command may check or perform necessary preparation work when build configurations change. Specific behavior depends on the version and server artifact state.

While convenient in some scenarios, this should not turn into unmanaged implicit rebuilding on every replica. Extra startup work can impact boot time and deployment consistency.

### `start --optimized`

Optimized mode uses the already-prepared server and skips the corresponding build/check work per version mechanisms. The pipeline must ensure the artifact was built properly beforehand.

If a provider is missing or build-time options are wrong, `--optimized` does not fix the design automatically. It assumes the deployer is supplying the right server artifact.

### `start-dev`

Development mode serves development and experimentation, with defaults/behaviors differing from production. Never use it as a shortcut to bypass configuring hostnames, TLS, databases, or production requirements.

A container booting in development mode does not prove it meets real operational requirements.

## 4. What Should and Should Not Be Inside an Optimized Image?

### Should Contain

- A selected and verified Keycloak version.
- The post-build server artifact with appropriate options.
- Necessary providers, themes, and dependencies with clear provenance and versions.
- Non-secret common configuration that genuinely belongs to the artifact.
- Build provenance, dependency inventory, or corresponding evidence per organizational process.

### Should Not Be Packaged as Static Config

- Database passwords, client secrets, tokens, or administrative credentials.
- Production private keys or sensitive backups not belonging to the artifact design.
- Database dumps or realm exports containing real credentials.
- Addresses/credentials only needed while fetching artifacts from private registries.
- Temporary development settings not meant for production.

Images may be copied, cached, or scanned in many places. A secret placed in a layer can persist even if a subsequent Dockerfile step deletes the file containing it.

Build arguments are not an inherently secret channel either. If the build step requires accessing a private repository, use a temporary secret mechanism supported by the build tool and verify it never enters layers, logs, caches, or the final artifact.

## 5. Multi-Stage Image Example

The illustrative Dockerfile below must receive `KEYCLOAK_IMAGE` as an approved image reference, preferably pinned by digest. The same reference is used for both stages to avoid mixing incompatible versions/distributions.

```dockerfile
ARG KEYCLOAK_IMAGE

FROM ${KEYCLOAK_IMAGE} AS builder

WORKDIR /opt/keycloak

ENV KC_DB=postgres \
    KC_HEALTH_ENABLED=true \
    KC_METRICS_ENABLED=true

# If custom providers exist, COPY verified artifacts into
# the providers directory before the build command, with appropriate read permissions.

RUN /opt/keycloak/bin/kc.sh build

FROM ${KEYCLOAK_IMAGE}

COPY --from=builder /opt/keycloak/ /opt/keycloak/

ENTRYPOINT ["/opt/keycloak/bin/kc.sh"]
CMD ["start", "--optimized"]
```

This is a packaging sequence template, not a complete production deployment configuration. The illustrative build options must be confirmed compatible with the chosen version.

### Why Use the Same Base Reference for Both Stages?

The server prepared in builder must run on a compatible base. Using a floating base tag or two different tags can yield an artifact whose built components and runtime environment mismatch.

Digests pin exact content. They do not replace supply-chain verification, testing, security patching, or image lifecycle management.

### Why Must Providers Be Present Before Build?

If a provider is added or swapped after the build step and then run in optimized mode, server preparation may not reflect the final artifact. Changing providers requires returning to the build step and corresponding verification.

Some copy/container filesystem operations can alter provider file metadata. If the version detects that artifacts differ from build time, ensure packaging preserves consistent state/metadata or follow handling supported by version documentation. Do not ignore provider warnings simply because file contents look identical.

### Multi-Stage Does Not Automatically Strip Secrets

If the builder copies a secret into `/opt/keycloak` and the final stage copies that entire directory, the secret still lands in the final image. Intermediate images, caches, and build logs must also be managed.

Review copy paths and artifact contents rather than just counting stages in the Dockerfile.

## 6. Runtime Configuration Supplied by the Environment

A deployment example may provide environment-specific values as follows. This is an illustrative snippet, not a complete manifest:

```yaml
args:
  - start
  - --optimized

env:
  - name: KC_HOSTNAME
    value: https://sso.example.com

  - name: KC_DB_URL
    valueFrom:
      secretKeyRef:
        name: keycloak-runtime
        key: database-url

  - name: KC_DB_USERNAME
    valueFrom:
      secretKeyRef:
        name: keycloak-runtime
        key: database-username

  - name: KC_DB_PASSWORD
    valueFrom:
      secretKeyRef:
        name: keycloak-runtime
        key: database-password
```

The example assumes the entrypoint is the Keycloak launch binary as in the Dockerfile. Real platforms need additional configuration for networking, TLS/proxies, volumes, resources, health checks, and related components.

Naming an object `Secret` does not guarantee all contents are properly encrypted and access-controlled. The orchestration platform/secret manager still requires read controls, auditing, and appropriate storage policies.

### Secret Rotation Does Not Mean Immediate Process Re-Read

If credentials are passed via environment variables, running processes generally do not automatically receive new values simply because the secret store changed. Understand reload/restart mechanisms and connection pool lifecycles.

The same applies to mounted files or secret agents: a changed file does not prove Keycloak automatically reloads every option. Use supported methods and verify specific behavior.

### No Rebuild Needed Just to Change a Runtime Secret

Separating runtime secrets properly ensures credential rotation does not force releasing a new image carrying new secrets. However, an appropriate rollout/reload may still be required for the process to pick up new values.

## 7. One Image or Multiple Images Across Environments?

One image can be promoted from test to production if environments share the same build-time options, version, and provider set. Runtime values and realm data are still supplied separately.

If environments require different database vendors or feature sets, produce matching build artifacts. Do not invoke "one image everywhere" to ignore real build-time differences.

An artifact manifest can record:

| Attribute | Meaning |
|---|---|
| Base image digest | Exact base Keycloak content used |
| Server build options | Options participating in server preparation |
| Provider/theme versions | Additional artifact set |
| Output image digest | Identifier of the deployed artifact |
| Test evidence | Verified startup, flows, and integration results |
| Runtime contract | Options/secrets required at runtime |

Never record real credential values in the manifest. The runtime contract describes prerequisites, not a place to store secrets.

## 8. Avoiding Confusion from Multiple Configuration Sources

Keycloak can accept configuration from command-line arguments, environment variables, configuration files, and version-supported mechanisms. Effective values depend on precedence and, for build options, prepared state.

Common mistakes:

- The Dockerfile has one value, the manifest has another, and a reviewer checks only one place.
- Command-line arguments override settings the operations team thought were active.
- A build-time variable is added at runtime without rebuilding the artifact.
- Mounting a volume over a large directory obscures server/config/provider contents inside the image.
- Deployment templates inject development options unintentionally.

Maintain one clear source of intent per configuration group and inspect effective values in a controlled environment. Configuration inspection tools provided by the release can be used, provided sensitive data in output is reviewed/redacted rather than assumed safe to dump into logs.

Do not print all environment variables or every configuration file just to diagnose a single startup failure.

## 9. Image Optimization and Container Hardening Are Related Tasks

Running `build` and `--optimized` does not automatically satisfy all container hardening requirements.

Evaluate separately:

- Process running as a non-privileged user compatible with the base image.
- Read/write permissions on artifacts, secret mounts, and runtime directories.
- Capabilities, privilege escalation, and unnecessary container permissions.
- Exposed ports and reachable sources.
- Volumes and writable filesystems genuinely needed for the version/configuration.
- Resources, startup timeouts, and process shutdown handling.

Do not enable a read-only filesystem and assume all write paths are eliminated. Identify necessary temporary/runtime paths and test them, avoiding granting write access to the whole image just to patch a minor error.

Declaring a port in an image does not create a firewall. Conversely, omitting a port declaration does not prove the process cannot receive connections if the platform routes traffic to it.

### Health and Metrics

Enabling health/metrics capabilities during build does not mean exposing those endpoints to the Internet. Listeners, interfaces, and routes must be protected per the version's design.

Probes must target the right serving endpoint/port and fit the startup lifecycle. An overly eager liveness probe can repeatedly kill a server validly starting up; an overly lax probe can report healthy before the server is ready for traffic.

## 10. CI/CD Workflow for Optimized Images

### Step 1: Select Traceable Inputs

Pin the version/base digest, provider set, and build options. Do not pull arbitrary floating tags or unverified providers on every build.

### Step 2: Prepare Artifacts

Verify contents, dependencies, and required file permissions. Ensure database dumps, credential-bearing exports, or environment secrets do not enter the build context unnecessarily.

A file excluded from the final image yet sent into the build context may already traverse the build system/cache. Scope the context and use proper ignore rules.

### Step 3: Build and Record Results

Run Keycloak's preparation step with the exact option set, produce the image, and record the output digest. Inspect logs purposefully without enabling debug output that could accidentally expose credentials.

### Step 4: Test the Image with Test Runtime Configuration

Use separate test secrets and a test database. Boot in optimized mode to verify the exact artifact to be deployed, rather than running a different command that silently rebuilds and falsely validates the image.

### Step 5: Verify Functionality and Dependencies

Test startup, database/TLS connectivity, hostname/issuer, providers, login, MFA, tokens, and critical flows. For changes affecting schema, include migrations in a supported upgrade plan.

### Step 6: Promote the Same Artifact

Deploy the verified digest. Ensure every replica runs the same digest and the environment's runtime contract, without rebuilding individually on each node.

### Step 7: Monitor Rollout

Observe startup, readiness, connection errors, issuer, providers, and fresh token acquisitions. Confirm old replicas stop cleanly and no group runs an unplanned artifact.

## 11. Build/Runtime Verification Matrix

| Change | Expected Handling | What to Verify |
|---|---|---|
| Database password | Update secret/runtime via supported mechanism | New connections use new credential, not just surviving old pools |
| Public hostname | Update runtime and related trust relationship plan | Discovery, issuer, redirects, and client/API sides |
| Database vendor | Build matching artifact and separate data plan | Driver/config/build match; data migrated per procedure |
| Build-time feature set | Rebuild | Features effective properly on new image |
| Add/replace provider | Stage artifact pre-build then rebuild | Startup, related flows, and artifact metadata |
| Update theme | Package/test per theme type and workflow | Rendering, CSP, assets, and flows |
| Only realm role/client changes | Appropriate data/configuration management | Permissions and token behavior, not inferred from image digest |
| Keycloak version update | New image alongside upgrade plan | Schema, providers, compatibility, and recovery |

Which options are build-time must be determined from the actual version. This table frames the right questions; it does not replace checking supported options.

## 12. Rollback Is Not Just Switching Image Tags

If a rollout only altered a runtime component without touching data/schema, rollback may be simpler. If the new version already updated the schema or data, running the old image again may be unsupported or unsafe.

A rollback plan must assess:

- Upgrade paths and inter-version compatibility.
- Which migrations executed and their data impact.
- Whether providers/themes are compatible with the old image.
- Whether runtime secrets or hostnames changed.
- Whether credential/privilege revocations are preserved.

Never let an image rollback drag back configurations containing leaked secrets. Never treat restoring an old database as harmless, because it can erase recent security changes or revive old credentials.

If a restore is needed, establish clear RPO, environment, sequence, and verification criteria. Follow a tested recovery workflow rather than improvising by mixing an old image with a newer database.

## 13. Diagnosing Common Failures

### "Changed the environment variable but the server still uses the old option"

Determine whether it is a build or runtime option, check overriding configuration sources, and check what values the artifact was built with. If build-time, produce a new image per workflow rather than piling on unclear variables.

### "Optimized mode does not pick up the new provider"

Verify the provider existed before the build step, the final image copied the right server artifact, and file metadata preserved required state. Never drop a provider straight into a running container and treat it as a complete release.

### "Every replica boots differently"

Compare image digests, build provenance, runtime contracts, and volume mounts. Identical tags do not guarantee identical contents if a registry tag was overwritten.

### "Image is smaller but fails to start"

Check whether slimming removed needed files, permissions, or runtime components. Do not swap base images or strip directories by guesswork just to save space.

### "Build succeeded but cannot connect to the database"

Building does not verify runtime endpoints, credentials, TLS, firewalls, schemas, or pools. Inspect the real connectivity layer, and never inject production secrets into build just to make a build check pass.

### "Health enabled but probe fails"

Verify exact port/interface/path, readiness timing, and network policies. Enabling the capability does not automatically configure orchestrator probe paths.

### "Regular start works but optimized start fails"

Non-optimized start may have performed preparation missing from the artifact. Inspect the build pipeline and re-test the optimized image from a clean environment rather than relying on a mutated state inside an old container.

## 14. Learning Platform Pipeline Example

A platform uses the same database vendor and providers across staging and production. The pipeline builds one image with:

- Selected Keycloak version and base digest.
- Required providers staged before the build step.
- Health/metrics capabilities per design.
- No credentials, sensitive realm exports, or hardcoded production hostnames.

The image boots in staging with `start --optimized`, using test database/secrets and the staging hostname. After testing, the exact same digest is promoted to production with separate runtime configuration.

During one provider change, the team copied the file only into the final stage. Optimized testing detected that the server artifact had not been prepared with that provider. The team fixed packaging order and rebuilt, rather than letting production run a build command at startup.

During a database password rotation, no new image was built. The secret was updated and workloads followed the planned mechanism to pick up new settings. A new-connection test confirmed the new credential worked; old pools were not accepted as sole proof.

## 15. Completion Criteria

An appropriate optimized image and operational workflow need evidence that:

- Build options and runtime options are classified per version.
- Required providers and artifacts are present before the build step.
- Images are identified by exact content and have traceable provenance.
- Environment secrets do not reside in layers, logs, caches, or unintended artifacts.
- The server is tested in the exact optimized mode intended for deployment.
- Runtime configuration, TLS/database, hostname, and health checks are verified separately.
- All replicas run the exact digest and do not alter artifacts outside the pipeline.
- Rollback/upgrades account for schemas, data, and recent security changes.

A clean build/runtime boundary ensures every image accurately describes server capabilities, while every environment provides the exact configuration and credentials needed to run. Faster startup is simply one outcome of a controlled, verifiable packaging process.