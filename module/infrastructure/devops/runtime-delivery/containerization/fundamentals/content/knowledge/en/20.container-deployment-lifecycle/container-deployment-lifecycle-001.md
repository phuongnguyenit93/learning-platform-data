# From Verified Images to Repeatable Deployment Configurations

In the chapter **Safe Application Deployment and Update Lifecycle**, the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, as well as managing networking, storage, resources, security, and the deployment lifecycle. After an image has been built, scanned, and verified, the next step is to deploy it using a configuration that can be reviewed, versioned, reused across environments, and restored when a release fails.

A repeatable deployment must clearly define **which artifact is run**, **which configuration is applied**, **where secrets come from**, **what runtime resources and permissions are granted**, and **how to verify and roll back**. A verified image is an important input, but it is not enough on its own to guarantee identical behavior across two deployments. Configuration, platform, secret version, volumes, networks, runtime, and external data state also affect the outcome.

The goal is to produce a release record that can answer: which version is running, which source it was built from, what checks it passed, which configuration it uses, which environment it was deployed to, and how to revert to the previous version.

## 1. Distinguishing image, deployment configuration, and runtime state

A container deployment involves three distinct layers of information:

| Layer | Contents | Examples |
| --- | --- | --- |
| Image artifact | Immutable packaged content | OCI manifest/index digest, filesystem layers, image config |
| Deployment configuration | How the artifact runs in an environment | Compose file, Kubernetes manifest, ports, env, volumes, limits, probes |
| Runtime/external state | State outside the image and configuration | Secret value/version, database data, network, host kernel, runtime version |

The image contains the application and packaged dependencies. The deployment configuration specifies how the runtime creates containers from the image. Runtime/external state includes items that can change independently, such as volume data, rotated secrets, DNS, database schema, and kernel version.

~~~mermaid
flowchart TD
    S[Source revision + locked dependencies] --> B[Build pipeline]
    B --> I[Image artifact]
    I --> V[Verify digest, signature, SBOM, scan]
    V --> R[Approved release artifact]
    C[Versioned deployment configuration] --> D[Deployment]
    R --> D
    X[Secrets, volumes, networks, runtime] --> D
    D --> O[Running workload]
    O --> M[Health, logs, metrics, deployment record]
~~~

Do not collapse these three layers into a single "image version" concept. The same image digest can run in staging and production with different configurations, secrets, and resources. Conversely, the same Compose file can deploy a different image digest if the file is updated.

## 2. Starting from a verified image

Before deploying, identify the exact image to be released. The build process should produce an artifact that can be independently identified and verified.

A release image typically requires:

- Repository and image name.
- Digest of the OCI manifest or image index.
- Supported platforms such as linux/amd64 and linux/arm64.
- Source revision or commit.
- Build pipeline/run ID and builder identity.
- SBOM bound to the exact digest.
- Vulnerability scan and policy evaluation results.
- Signature and provenance/attestation if used by the pipeline.
- Build timestamp and verification timestamp.

### Tags and digests serve different roles

A tag like orders-api:2.4.0 helps humans read and find an image, but it can be updated to point to different content. A digest like orders-api@sha256:... identifies the content of a manifest or index.

Production deployments should reference an approved digest:

~~~text
registry.example.com/team/orders-api@sha256:0123456789abcdef...
~~~

You can keep the tag as metadata for readability, but the runtime should pull the exact digest. Even if the tag is re-pushed, a digest-based deployment still points to the verified artifact.

For multi-platform images, an image index digest may contain child manifests for multiple platforms. The runtime selects the manifest matching the node. Release records should record both the index digest and the actual platform tested/deployed when detailed traceability is needed.

### Inspecting an image in the registry

~~~bash
docker buildx imagetools inspect registry.example.com/team/orders-api:2.4.0
~~~

This command shows the image index/manifest and published platforms. After identifying the digest, inspect again by digest:

~~~bash
docker buildx imagetools inspect registry.example.com/team/orders-api@sha256:IMAGE_DIGEST
~~~

Replace IMAGE_DIGEST with the actual value. Do not use placeholder strings in deployment configurations.

### Verifying signatures and provenance

If the pipeline signs images using a cosign key pair, a verifier can check the signature using the trusted public key:

~~~bash
cosign verify \
  --key cosign.pub \
  registry.example.com/team/orders-api@sha256:IMAGE_DIGEST
~~~

If using keyless signing, the policy must verify the signer's identity, issuer, and workflow conditions rather than merely accepting any valid signature.

Provenance attestation can be verified according to organizational policy:

~~~bash
cosign verify-attestation \
  --key cosign.pub \
  --type slsaprovenance \
  registry.example.com/team/orders-api@sha256:IMAGE_DIGEST
~~~

The syntax and predicate type depend on the tool version, attestation type, and how the pipeline issues it. Use the established verifier policy. A valid signature proves that the signed object has not been altered and that the signer matches; it does not by itself prove that the source code has no vulnerabilities.

### Checking SBOM and vulnerabilities

The SBOM must point to the exact image digest. Scanners can be used to generate or inspect inventory:

~~~bash
syft registry.example.com/team/orders-api@sha256:IMAGE_DIGEST \
  -o cyclonedx-json \
  > orders-api.sbom.cdx.json

grype registry.example.com/team/orders-api@sha256:IMAGE_DIGEST
~~~

The pipeline should store the SBOM, checksum, scanner version, and policy results alongside the release record. If the image is rebuilt, even with an unchanged source revision, the digest may change due to the base image or dependencies; a new SBOM must be generated and checked.

## 3. Promoting the same artifact across environments

A key release principle is to build an artifact once and promote that artifact through dev, staging, and production. Do not rebuild separate images per environment if the goal is to prove that the tested artifact is the one released.

~~~mermaid
flowchart LR
    A[Build once] --> B[Verify image digest]
    B --> C[Deploy to development]
    C --> D[Integration tests]
    D --> E[Promote same digest to staging]
    E --> F[Acceptance / load / security checks]
    F --> G[Approval]
    G --> H[Promote same digest to production]
~~~

Configuration may vary by environment, but the image digest should remain unchanged within the same release. For example:

| Environment | Image digest | Configuration differences |
| --- | --- | --- |
| Development | Digest A | Debug logging, test data, fewer resources |
| Staging | Digest A | Near-production, test endpoints, anonymized data |
| Production | Digest A | Production secrets, resource limits, production logging and policies |

If a rebuild is needed because a bug is found or a dependency changes, that produces a new artifact. A new digest must be created, scanned/verified again, and re-run through the required tests before promotion.

### Do not promote using mutable tags

A pipeline using the latest or stable tag across all environments may unintentionally deploy different content if the tag is updated between pulls. Instead, the pipeline must capture the digest after pushing and pass that digest through the stages.

Example metadata in a pipeline:

~~~text
IMAGE_REPOSITORY=registry.example.com/team/orders-api
IMAGE_TAG=2.4.0
IMAGE_DIGEST=sha256:<actual-digest>
SOURCE_REVISION=<commit-sha>
PLATFORM=linux/amd64
~~~

Values in angle brackets are placeholders. Release automation must obtain them from build/push outputs and the registry, not infer them from tags.

## 4. Managing deployment configuration as code

Deployment configurations should be stored in version control, reviewed, and tied to a release. Configurations may include:

- Image digest and platform.
- Non-sensitive environment variables.
- References to secrets.
- Ports, networks, and service discovery.
- Volumes and mount options.
- CPU, memory, and PID limits.
- User, capabilities, read-only root filesystem, and security options.
- Healthchecks, dependencies, and restart behavior.
- Logging, labels, and metadata.
- Migration/initialization jobs, if any.

Configuration as code helps track who changed what, when, why, and how to revert to a previous version. Do not edit production configurations directly without recording them in the official source of truth; manual changes create configuration drift and make subsequent deployments hard to reproduce.

### Separating shared and environment-specific configuration

You can maintain a base configuration alongside environment-specific values. For example:

~~~text
deploy/
├── compose.yaml
├── config/
│   ├── app-defaults.yaml
│   ├── app-staging.yaml
│   └── app-production.yaml
└── environments/
    ├── staging.env.example
    └── production.env.example
~~~

Non-sensitive configuration can be stored in the repository. Example files contain only variable names and dummy values; never commit real secrets. Clearly define which file is the authoritative source and how merging/overriding works to prevent environments from accidentally receiving unintended configuration differences.

## 5. Distinguishing .env, env_file, and secrets

Docker Compose offers several mechanisms for passing configuration, each with a different purpose:

| Mechanism | Purpose | Notes |
| --- | --- | --- |
| .env next to Compose file | Variable interpolation in the Compose model | Does not automatically mean every variable is passed into the container |
| environment | Sets environment variables for processes in the container | Values may appear in metadata/process inspection |
| env_file | Loads a set of environment variables into a service | Not a secret store; protect the file and access permissions |
| Compose secrets | Provides secrets as files to declared services | Check the backend/implementation and secret source |
| External secret manager | Manages, rotates, and audits secrets | Requires appropriate identity and access permissions |

Do not place passwords, private keys, tokens, or production credentials in a Dockerfile, build argument, image layer, or committed .env file. Build arguments are not a secret protection mechanism: data can remain in build metadata/cache depending on usage.

Example of a service reading a secret from a mounted file:

~~~yaml
services:
  api:
    image: registry.example.com/team/orders-api@sha256:IMAGE_DIGEST
    environment:
      APP_ENV: production
      DB_HOST: db
      DB_NAME: orders
      DB_USER: orders_app
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

This is a Compose example for an environment with a secret file managed outside the repository. Do not commit ./secrets/db_password.txt; in production, integrate a secret manager or secret delivery mechanism appropriate for the platform. The application must support reading variables like DB_PASSWORD_FILE or have logic to read secret files.

### Secret rotation and repeatability

Secret values can change without rebuilding the image. Therefore, the release record should store the secret reference/version or secret manager version ID if permitted, not the secret value itself.

When rotating a secret:

1. Create a new secret version in the management system.
2. Grant read permission to the workload identity.
3. Deploy configuration referencing the new version.
4. Verify connectivity to dependencies.
5. Revoke the old version after confirming no workloads are still using it.
6. Record the rotation timestamp and outcome.

Do not write secrets into logs or release records. Reproducing an environment requires knowing the secret version/reference and the permission-granting process, not copying secret values into the repository.

## 6. Compose example for a repeatable deployment configuration

The following example illustrates an API and PostgreSQL. The API image is pinned by digest; database data is kept in a named volume; the password is supplied via a secret file; the API root filesystem is read-only; and runtime limits are explicitly declared.

~~~yaml
services:
  db:
    image: postgres:16@sha256:POSTGRES_DIGEST
    environment:
      POSTGRES_DB: orders
      POSTGRES_USER: orders_app
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U orders_app -d orders"]
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 20s
    stop_grace_period: 1m
    restart: unless-stopped

  api:
    image: registry.example.com/team/orders-api@sha256:IMAGE_DIGEST
    platform: linux/amd64
    user: "10001:10001"
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    environment:
      APP_ENV: production
      DB_HOST: db
      DB_PORT: "5432"
      DB_NAME: orders
      DB_USER: orders_app
      DB_PASSWORD_FILE: /run/secrets/db_password
      LOG_LEVEL: info
    secrets:
      - db_password
    depends_on:
      db:
        condition: service_healthy
    tmpfs:
      - /tmp:rw,noexec,nosuid,size=64m,mode=1777
      - /run/app:rw,noexec,nosuid,size=16m,uid=10001,gid=10001,mode=0750
    volumes:
      - type: bind
        source: ./config/app-production.yaml
        target: /etc/orders/app.yaml
        read_only: true
    ports:
      - "127.0.0.1:8080:8080"
    cpus: 1.5
    mem_limit: 768m
    pids_limit: 256
    healthcheck:
      test: ["CMD", "/app/healthcheck"]
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 15s
    restart: unless-stopped
    stop_grace_period: 30s

volumes:
  pgdata:

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

POSTGRES_DIGEST and IMAGE_DIGEST are placeholders that must be replaced with real verified digests. If you want to use a multi-platform image index, pin the index digest and omit the fixed platform or select the platform per environment. In the example, the platform is explicitly set to linux/amd64 to illustrate a deployment with a specific target.

The configuration above also carries assumptions that need verification:

- The PostgreSQL image supports POSTGRES_PASSWORD_FILE.
- The API supports DB_PASSWORD_FILE and the healthcheck command.
- The API can run with UID/GID 10001 and a read-only root filesystem.
- The config file exists and contains only non-sensitive information.
- The Compose implementation supports the attributes used.
- The secret file is created outside the repository with appropriate permissions.
- The PostgreSQL volume has an independent backup/restore procedure.

Do not copy the example straight into production without replacing digests, checking the Compose version, and testing the healthcheck, volume permissions, and secret workflow.

## 7. Locking parameters that can alter deployment outcomes

To make deployments repeatable, control sources of variation:

### Image and dependencies

- Pin images by digest.
- Pin base images in Dockerfiles by digest under an update policy.
- Use lockfiles for application dependencies.
- Pin build tool and scanner versions.
- Record source revision and build provenance.
- Specify platform/architecture.
- Avoid downloading unpinned packages during startup.

### Deployment configuration

- Store Compose/Kubernetes manifests in Git.
- Review changes via pull requests or an approval process.
- Use schema validation and config rendering before deploying.
- Avoid hidden differing defaults across environments.
- Record the config revision/hash in the release record.

### Runtime and host

- Record Docker Engine/containerd/runtime versions.
- Record OS, kernel, and cgroup mode when they affect behavior.
- Control node platforms.
- Record security, network, and storage class policies.
- Maintain a supported and patched host baseline.

### External state

- Reference secret versions.
- Record database schema/migration versions.
- Manage volume lifecycles and backups.
- Record external endpoints/dependencies per environment.
- Do not treat persistent data as part of the image.

A single Compose file cannot guarantee identical runtime state across two environments. The practical goal is that every intentional difference is declared, versioned, and auditable.

## 8. Validating configuration before deployment

Before running the workload, validate the Compose model:

~~~bash
docker compose config --quiet
docker compose config --images
~~~

config --quiet validates the configuration against the supported Compose version; config --images lists image references. If you need to inspect the interpolated configuration, review the output in a secure environment because values from environment variables may contain sensitive data. Do not push output containing secrets into CI logs.

Verify the image is pulled by digest:

~~~bash
docker pull registry.example.com/team/orders-api@sha256:IMAGE_DIGEST
docker image inspect registry.example.com/team/orders-api@sha256:IMAGE_DIGEST \
  --format '{{.Id}} {{.Os}}/{{.Architecture}}'
~~~

Confirm the image reference is correct, the platform matches, and the digest matches the release record. Only then deploy:

~~~bash
docker compose pull
docker compose up -d --wait --wait-timeout 120
docker compose ps
~~~

--wait requires a supported Compose version and appropriate healthchecks if you want to wait for healthy status. If the environment does not support it, use separate status and health verification steps in the pipeline.

### Post-deploy runtime inspection

~~~bash
docker compose ps
docker compose logs --tail=200 api
docker inspect orders-api --format '{{.Config.Image}}'
docker inspect orders-api --format '{{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{end}}'
docker inspect orders-api --format '{{.HostConfig.ReadonlyRootfs}}'
~~~

Actual container names depend on project/service/container index. You can use docker compose ps -q api to get the container ID and inspect that exact ID. Verify image digest, user, mounts, ports, limits, and security options against the release config.

## 9. Healthcheck, readiness, and resilience

A repeatable deployment must define conditions for service readiness. A container in the running state is not necessarily ready to accept requests.

- **Startup order:** which service is started first.
- **Health:** whether the runtime-executed probe succeeds.
- **Readiness:** whether the application can accept the required types of requests.
- **Liveness:** whether the process is still alive or requires platform recovery.

Short-syntax Compose depends_on only expresses startup order. Long syntax can wait for service_healthy or service_completed_successfully. Healthchecks must verify conditions meaningful to clients. Applications still need retry/reconnect logic because dependencies can lose connectivity after startup.

Example API healthcheck:

~~~yaml
healthcheck:
  test: ["CMD", "/app/healthcheck"]
  interval: 10s
  timeout: 3s
  retries: 3
  start_period: 15s
~~~

The probe must exist in the image and run under the container's user, filesystem, and network namespace. Do not assume curl or wget is present in minimal images.

For migrations, use a separate job and only start the API after the job completes successfully. Migrations must remain compatible during rollout/rollback; avoid migrations that break schemas still needed by the previous application version.

## 10. Managing volumes and data across deployments

Images and containers can be replaced, while data that must be preserved needs an independent lifecycle.

| Data | Appropriate storage | Required controls |
| --- | --- | --- |
| Database | Named volume or dedicated storage | Backup, restore, snapshot consistency, retention |
| Uploads | Volume or object storage | Access control, lifecycle, and backup |
| Cache | tmpfs or cache volume | Reconstructible, capacity limits |
| Runtime sockets/PIDs | tmpfs | Cleared along with process lifecycle |
| Logs | stdout/stderr and logging backend | Retention, rotation, access control |
| Config | Version-controlled files/config objects | Review, checksum/revision, read-only |
| Secrets | Secret manager or secret mount | Rotation, access policy, audit |

Do not use docker compose down -v in routine deployment workflows if you want to keep named volumes; the -v flag removes Compose-managed volumes and can cause data loss. Deleting volumes requires a separate procedure, backup, and proper approval.

Before upgrading a database image or schema, confirm data compatibility and that backups can be restored. Rolling back an image does not automatically roll back database schemas or modified data.

## 11. Release workflow from build to production

A release pipeline can be divided into gates:

~~~mermaid
flowchart TD
    A[Commit source] --> B[Build image]
    B --> C[Push and capture digest]
    C --> D[Generate SBOM + provenance]
    D --> E[Scan and verify signature]
    E --> F{Policy pass?}
    F -->|No| X[Block release and address findings]
    F -->|Yes| G[Render/validate deployment config]
    G --> H[Deploy development]
    H --> I[Smoke and integration tests]
    I --> J[Promote same digest to staging]
    J --> K[Acceptance / load / security checks]
    K --> L{Approval}
    L -->|No| X
    L -->|Yes| M[Deploy production]
    M --> N[Health, metrics, logs and release record]
    N --> O[Close release or rollback]
~~~

Gates should have clear inputs and outputs:

| Gate | Checks | Recorded evidence |
| --- | --- | --- |
| Build | Build succeeds from locked source revision | Build ID, commit, builder, artifact digest |
| Inventory | SBOM matches final image and platform | SBOM, checksum, scanner version |
| Security | Signature/provenance and vulnerability policy | Verification result, findings, exceptions |
| Config | Valid manifest, correct image digest, available secret references | Config revision, validation output |
| Development | Container starts, health, and basic functionality | Test report, logs |
| Staging | Integration, load, migration, and acceptance | Test report, migration version |
| Production | Deployment, health, metrics, and smoke test | Deployment ID, digest, config revision |
| Close | Confirm release stability or completed rollback | Release status and incident/change reference |

Do not bypass gates just because a tag "used to work." Each release must verify the specific artifact and configuration being deployed.

## 12. Controlled deployment with Docker Compose

Compose fits single-host environments or workflows coordinating a group of containers on a single Docker Engine. A basic deployment procedure:

1. Check out the exact commit containing the deployment configuration.
2. Load non-sensitive variables and supply secrets via the chosen mechanism.
3. Verify the digest and validate the image.
4. Validate the Compose model.
5. Pull the image by digest.
6. Run migration/initialization if required by the release.
7. Update the services.
8. Wait for health and run smoke tests.
9. Store the release record.
10. Monitor logs, metrics, and resource usage.

Deployment commands:

~~~bash
docker compose config --quiet
docker compose pull
docker compose up -d --wait --wait-timeout 120
docker compose ps
~~~

Compose does not provide multi-node rolling updates like a cluster orchestrator. When up changes a service, containers may be recreated and cause downtime depending on the topology. For zero-downtime requirements or multi-node multi-replica rollouts, you need an orchestration platform with appropriate rollout mechanisms or a specifically designed reverse-proxy/blue-green architecture.

## 13. Rolling update, blue-green, and canary

For systems requiring minimal disruption, choose a rollout strategy based on platform capabilities:

- **Rolling update:** replaces replicas in batches, maintaining serving instances during the update.
- **Blue-green:** deploys the new version in a parallel environment, verifies it, and then switches traffic.
- **Canary:** shifts a portion of traffic to the new version and monitors metrics before increasing the percentage.
- **Recreate:** stops the old version and creates the new version; simple but may cause downtime.

When deploying containers, preserve the image digest and config revision for each replica/release. Health/readiness checks must be reliable enough not to route traffic to unready instances.

Not every platform supports every strategy. Single-host Docker Compose usually requires an added proxy or blue-green workflow; Kubernetes Deployments support rolling updates via strategy, maxSurge, and maxUnavailable.

Example Kubernetes Deployment using an image digest:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: registry.example.com/team/orders-api@sha256:IMAGE_DIGEST
          imagePullPolicy: IfNotPresent
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
          livenessProbe:
            httpGet:
              path: /live
              port: 8080
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 768Mi
~~~

This example illustrates the rollout structure. Production requires additional securityContext, secret/config references, startupProbe if the app starts slowly, topology constraints, and appropriate policies. Readiness probes control traffic reception; liveness probes check whether a process needs recovery.

## 14. Rollback must restore both image and configuration

Rollback is not merely reverting a tag to the previous version. A release may have changed the image, config, secret references, database schema, networks, or volumes. Sufficient data must be retained to return to the previous operational state.

A release record should keep:

- Old and new image digests.
- Old and new deployment config revisions.
- Secret references/versions, without storing secret values.
- Database migration/schema version.
- Volume/snapshot/backup references when data changes.
- Platform and runtime versions.
- Deployment timestamp and health/smoke test results.
- Approving person or workflow.
- Rollback reason and restored release.

### Rollback procedure

1. Identify the failing version and impact scope.
2. Select the previously verified release record.
3. Restore the corresponding image digest and config revision.
4. Verify secret references are still valid.
5. Verify database schema compatibility with the old application.
6. Redeploy and wait for readiness/health.
7. Run smoke tests and inspect metrics.
8. Document results, root cause, and follow-up actions.

If a migration altered the schema in a backward-incompatible way, rolling back the image can cause the old application to fail. Therefore, migrations should favor the expand-and-contract pattern: add compatible structures, deploy new code, migrate data, and only remove old structures once no old version still needs them.

Do not automatically restore volumes or database snapshots just because a new deployment failed. Restoring data can lose transactions generated after the snapshot; decisions must follow RPO/RTO and data recovery procedures.

## 15. Managing configuration drift

Configuration drift occurs when runtime configuration diverges from the configuration managed in the repository/release record. For example, an operator edits environment variables directly, changes ports, alters resource limits, or pulls a new tag without updating the deployment source.

Consequences:

- Deployments cannot be reproduced from Git.
- Staging and production have undocumented differences.
- Rollbacks fail to restore the real state.
- Incident investigations lack configuration evidence.
- The next deployment may overwrite manual changes.

Countermeasures:

- Designate a single authoritative configuration source.
- Review every change via version control.
- Record config commit/hash in the release record.
- Periodically compare desired state against runtime state.
- Restrict direct modification permissions on hosts/clusters.
- If an emergency change occurs, reconcile it back into the authoritative source immediately afterward.
- Do not store output containing secrets in public audit logs.

With Docker Compose, you can record the Compose file commit and use docker inspect to compare images, environment, mounts, ports, and resource settings. With Kubernetes, track manifest/GitOps state and actual resource state.

## 16. Release record: evidence to reproduce a deployment

A release record can be stored as secret-free metadata:

~~~yaml
release:
  application: orders-api
  release_version: "2.4.0"
  source_revision: "abc123def456"
  image:
    reference: registry.example.com/team/orders-api
    digest: "sha256:IMAGE_DIGEST"
    platform: linux/amd64
  verification:
    signature: verified
    provenance: verified
    sbom: "orders-api-2.4.0.cdx.json"
    vulnerability_policy: passed
  deployment:
    environment: production
    config_revision: "deploy-config-789"
    runtime: docker-engine
    deployed_at: "2026-12-01T10:30:00Z"
    secret_references:
      - "orders-db-password:version-12"
    migration_version: "20261201_03"
  rollback:
    previous_image_digest: "sha256:PREVIOUS_DIGEST"
    previous_config_revision: "deploy-config-742"
~~~

The digests, revisions, and timestamps above are examples. Pipelines must populate real values. Release records must not contain passwords, tokens, or private keys; they only reference secret versions in the management system.

This record answers:

- Which source commit produced the image?
- Which image digest was scanned and signed?
- Which SBOM describes the artifact?
- Which config revision was used?
- Which secret version was referenced?
- Which migration ran?
- When and by which workflow was the deployment executed?
- Which image/config can be restored?

## 17. Automating deployments while maintaining control

A pipeline can automate repetitive steps, but each step needs clear success criteria:

~~~text
1. Resolve source revision
2. Build image with locked inputs
3. Push image and capture digest
4. Generate SBOM and provenance
5. Scan and evaluate policy
6. Verify signature/attestation
7. Render and validate deployment config
8. Deploy to development
9. Run smoke/integration tests
10. Promote the same digest
11. Deploy to staging and collect approval
12. Deploy to production
13. Verify health and business smoke tests
14. Store release record
15. Monitor and close or rollback
~~~

Do not let a pipeline continue when the digest is unresolved, signature verification fails, the image lacks the required platform, or configuration is invalid. Exceptions must have an accountable owner, rationale, scope, and expiration.

Pipelines must handle retries safely. For example, a timed-out deploy command does not mean the deployment did not happen; before retrying, check runtime state to avoid duplicate changes or repeated migrations.

## 18. Post-deployment verification

After deploying, confirm both artifact and behavior:

### Artifact identity

- Running containers use the approved image digest.
- Actual platform matches the tested platform.
- Image signature/provenance verification passed.
- SBOM and scan results belong to the exact digest.

### Runtime configuration

- User, capabilities, and security options are correct.
- Root filesystem and mounts have the right modes.
- Ports, networks, and service discovery are correct.
- Resource limits and restart policies are correct.
- Secret references are mounted and readable by the process.
- Volumes are attached properly and data is intact.

### Application behavior

- Health/readiness pass.
- Business smoke tests succeed.
- Logs show no startup/migration errors.
- Latency, error rate, and resource usage are within thresholds.
- External dependencies are reachable.
- No stale replicas or unintended digests are still serving traffic.

You can use a post-deploy observation window as a release gate. If error rate, latency, or crash loops exceed thresholds, halt the rollout and trigger the rollback/incident process.

## 19. Common errors when attempting repeatable deployments

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Two environments run different code | Mutable tags used or rebuilt separately per environment | Promote the same digest |
| Deployment is not repeatable | Config modified outside Git | Restore authoritative source and record config revision |
| Container missing secrets | Secret reference/version not provisioned | Check identity, permissions, and secret mounts |
| API starts before database | Relied solely on start order | Healthchecks, dependency conditions, and retries |
| App fails to write after enabling read-only | Required writable paths not provided | Identify paths and provide minimal tmpfs/volumes |
| Data lost after recreate | Written to writable layer or tmpfs | Move persistent data to volumes/storage |
| Image rollback still fails | Incompatible schema/config changes | Design backward-compatible migrations and rollback plans |
| Digest mismatches release record | Registry copy/rebuild or wrong artifact pulled | Verify manifest digest and platform |
| Signature verification fails | Wrong key/identity, subject digest, or attestation | Halt release and check signer/subject policy |
| Scan results do not match image | SBOM/scan bound to a tag or different digest | Re-scan and bind to exact digest |
| Compose config leaks secrets in CI logs | Dumped interpolated output to logs | Never dump config with secrets; use a secret manager |
| Deploy command timeout | Client disconnected while runtime already changed | Inspect actual state before retrying |

## 20. Pre-, during-, and post-release checklist

| Stage | Verification question |
| --- | --- |
| Pre-release | Have source revision, build inputs, and image digest been recorded? |
| Pre-release | Have signature, provenance, SBOM, and vulnerability policy been verified? |
| Pre-release | Does the digest support the target environment's platform? |
| Pre-release | Has the deployment config been reviewed, versioned, and validated? |
| Pre-release | Are secret references and access permissions ready? |
| Pre-release | Are volume, backup, and migration plans clear? |
| During release | Is the exact same digest promoted across environments? |
| During release | Do health/readiness and smoke tests pass? |
| During release | Are migrations compatible with rollout/rollback? |
| During release | Is the runtime using the exact config revision? |
| Post-release | Is the release record stored completely? |
| Post-release | Are metrics/logs within thresholds? |
| Post-release | Have any config drift or unexpected image digests been detected? |
| Rollback | Can image, config, secret references, and schema be compatibly reverted? |

## Common misconceptions

**"A scanned image can be deployed anywhere."** The image must also match the OS/architecture, have verified provenance, and run with appropriate configuration, secrets, volumes, and runtime.

**"Using the same tag means using the same image."** Tags can change. Use digests to identify immutable artifacts.

**"Same image digest means identical deployments."** Configuration, secret versions, volumes, networks, host kernel, and runtime can still differ.

**"Each environment should build its own image."** Rebuilding eliminates proof that the tested artifact is the production artifact. Build once and promote the same digest; only create a new artifact when necessary changes are made.

**"Having a release record eliminates the need for rollback testing."** The record only describes state and the revert path. You must verify that old images, configs, secret access, and schemas are actually compatible.

**"Container rollback restores data."** Container rollback does not automatically restore volumes or databases. Data requires separate backup/restore plans.

**"Compose up succeeding means the release is safe."** You must check health, smoke tests, logs, metrics, digests, and runtime configuration after deployment.

**"Secret versions should be recorded alongside their values in the release record."** Store only references/versions and required metadata; never put secret values into records or Git.

## Conclusion

Repeatable deployments start with an image identified by digest, verified for signature/provenance, bound to an SBOM, and passing security policies. That artifact is promoted across environments with the same digest, while deployment configuration is separately versioned and reviewed. Secrets, volumes, resource limits, healthchecks, users, and security options must be explicitly declared so the runtime creates workloads in an auditable manner.

Each release must record the image digest, source revision, config revision, secret references, migration version, verification results, and deployment details. After deploying, verify the actual artifact, readiness, smoke tests, and metrics. When errors occur, rollback must restore both the image and compatible configuration while evaluating schema and persistent data. Combining immutable artifacts, configuration-as-code, secret management, release gates, and release records helps operations teams reproduce deployments, investigate changes, and update applications more safely.
