# Selecting the Right Package Version, Configuration, and Target Environment

A deployment is only reliable when three choices align: **the software package to release**, **the configuration for that release**, and **the environment that will receive the package**. Choosing the wrong image or package can introduce untested code into production. Using staging configuration in production can cause the application to connect to the wrong services. Selecting the wrong cluster, cloud account, or namespace can run changes in an unintended place.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, selecting these three components accurately is a cross-cutting control across the deployment lifecycle. The pipeline must identify an artifact that has been built and verified, fetch the right configuration revision for the environment, confirm the deployment target, and then record those identifiers to support verification and recovery.

## 1. The three components of a deployment

### Software package (artifact)

An artifact is the output produced by the build process and distributed to run in the target environment. Depending on the application type, an artifact may be:

- A container image stored in a container registry.
- An application package such as a JAR, WAR, ZIP, or ecosystem-specific package.
- A binary or archive compiled for a specific operating system and CPU architecture.
- A frontend bundle or static assets.
- A set of charts, manifests, or deployment packages accompanying the application.

An artifact must have an unambiguous identity. For container images, record the repository and full digest. For packages, you can use a checksum, package version, and storage source. Tags such as `stable` or `latest` are useful for lookup but are mutable; you should not rely on a mutable tag as the sole proof of approved content.

### Configuration

Configuration controls how the application behaves in an environment. Examples include:

- Endpoints for databases, caches, queues, and external services.
- Bucket, topic, namespace, or resource names used by the application.
- Timeouts, retries, worker limits, and log levels.
- Feature flags, routing rules, and environment-specific business policies.
- References to required secrets and credentials.

Configuration should be managed independently of the artifact when the same package needs to run across multiple environments. However, separation does not mean configuration is chosen arbitrarily. Each release must record the specific configuration revision that was tested and approved.

Secrets such as passwords, tokens, and private keys must be supplied via a secret management system or equivalent mechanism. The release record should only log safe references and version IDs, never secret values.

### Target environment

The target environment is where the artifact is installed or executed. It can be a server, VM group, Kubernetes cluster, namespace, cloud account, region, datacenter, or PaaS platform.

Names like `staging` or `production` are merely human-friendly labels. The pipeline needs to specify sufficiently clear attributes to prevent misdirected deployments:

- Provider or platform and corresponding account/project.
- Region, cluster, namespace, or host group.
- Service or workload to be updated.
- Network segment and dependent services.
- Deployment permissions and the pipeline identity allowed to operate.
- Rollout mechanism and post-deployment verification criteria.

## 2. Select a verified artifact

A sound deployment workflow should promote a tested artifact across environments instead of rebuilding it in each environment.

For example, the pipeline builds an image for the `orders-api` service from a specific commit:

~~~text
registry.example.com/orders-api@sha256:4d3f...full-digest
~~~

After the image passes testing and security scanning, that same digest is deployed to staging. If staging meets requirements and the release is approved, production uses that exact tested digest.

This prevents discrepancies caused by:

- Dependencies being updated between two builds.
- Base images or toolchains changing.
- Different build timestamps producing different packages.
- A production pipeline pulling a tag that was moved to a newer image.
- An artifact built with different parameters or inputs than the tested artifact.

A release record should store at minimum:

| Field | Meaning |
| --- | --- |
| Service | Service or application being deployed |
| Source revision | Commit or source code version |
| Artifact reference | Repository and digest or checksum |
| Build run | Identifier of the pipeline run that produced the artifact |
| Verification | Test results, scan results, and approvals |
| Artifact provenance | Builder, inputs, and packaging metadata if available |

Do not select an artifact solely based on filename or upload timestamp. Cross-check it against the release record and verification status.

## 3. Select the right configuration revision

The same artifact may require different configurations in each environment, but each environment must use a traceable revision.

For example, the `orders-api` service might use:

| Attribute | Staging | Production |
| --- | --- | --- |
| Database endpoint | orders-staging-db | orders-prod-db |
| Queue | orders-staging | orders-prod |
| Log level | debug or controlled info | info or warn |
| External payment endpoint | sandbox endpoint | production endpoint |
| Secret reference | staging/orders-api/db | production/orders-api/db |
| Resource limit | Sized for test load | Sized for production capacity and SLO |

The values in the table are illustrative. The key point is that configuration must be mapped clearly per environment, and endpoints or secrets must never be mixed across environments.

### Revision management

Configuration can be stored in Git, a config repository, or a configuration management system. When deploying, pin a specific commit SHA or version ID. A branch name like `main` is a reference that can advance to another commit and is therefore insufficient to describe the exact revision applied.

If configuration is packaged into a bundle, record the bundle version or digest. If a bundle contains secrets, do not write secret values or public hashes of secrets into release metadata. Instead, record the references and version IDs issued by the secret manager.

### Validate configuration before applying

The pipeline should check:

- Whether configuration structure and schema are valid.
- Whether required fields are present and have the right data types.
- Whether endpoints belong to the target environment.
- Whether timeout, retry, and resource limit values fall within allowed bounds.
- Whether secret references exist and the pipeline/workload has permission to fetch them.
- Whether sensitive values were accidentally placed into Git or logs.
- Whether the changes fall within the approved scope.

Schema validation catches malformed configuration, but it is not enough to prove endpoints are reachable or credentials are valid. Appropriate integration checks and runtime verification are still required.

## 4. Identify the target environment unambiguously

Deploying to the wrong environment often occurs when pipelines rely on default values, environment variables with unclear sources, or credentials reused across multiple accounts.

Each target environment should be described by a structured identifier, for example:

~~~yaml
target:
  platform: kubernetes
  cloudAccount: production-account
  region: ap-southeast-1
  cluster: prod-cluster-a
  namespace: orders
  workload: orders-api
~~~

This is deployment routing metadata, not a secret. Credentials for accessing the cluster or cloud account must be issued separately through identity federation, workload identity, or an appropriate short-lived credential mechanism.

### Environment isolation

Environments should have boundaries appropriate to their risk level:

- Development can use shared resources and test data.
- Test or integration is used to verify interactions between components.
- Staging mirrors production in key aspects such as configuration, networking, dependencies, and load scale.
- Production serves real users and requires stricter controls over permissions, changes, data, and recovery capabilities.

Not every system needs exactly four environments, but the purpose and boundaries of each environment must be defined. Staging cannot be treated as a production replica if critical dependent services are missing or if permissions, schemas, and configurations differ significantly.

### Access control by target

The pipeline should use a distinct identity per environment or conditional authorization. For example, a pipeline may deploy automatically to development and staging, whereas production requires an approved release and a pipeline identity granted scoped permissions.

Do not store a single administrative credential with access to all environments in shared CI/CD variables. If that credential is leaked, the blast radius is much larger. Using least privilege, short-lived credentials, and auditing helps limit risk.

## 5. Compatibility among artifact, configuration, and environment

The three components must be compatible with one another. Even an artifact with the right version may fail to run if the environment lacks the runtime, configuration points to the wrong service, or the data schema is incompatible.

| Aspect | Questions to check |
| --- | --- |
| Runtime | Does the environment have the right runtime version, OS, and base libraries? |
| Architecture | Is the artifact compatible with the CPU architecture of the target node or host? |
| APIs and dependencies | Do dependent services have compatible API versions and protocols? |
| Configuration | Are schemas, endpoints, timeouts, and feature flags suitable for the environment? |
| Secrets | Do secret references match the environment and version, and are permissions granted? |
| Data | Are database schemas and migrations compatible with the application version? |
| Resources | Are CPU, memory, storage, connection pools, and quotas sufficient? |
| Networking | Are DNS, routes, firewalls, service discovery, and TLS working? |
| Policy | Does the artifact meet scan, signature, provenance, and approval requirements? |

Express compatibility constraints as automated checks wherever possible. For instance, the pipeline can reject a deployment if the image requires ARM64 architecture while the node pool only has AMD64, or if the config revision references a staging secret while the target is production.

## 6. Create a release manifest for a deployment

A release manifest is a structured record describing what will be deployed. It binds together the artifact, configuration, target environment, and verification metadata.

Example:

~~~yaml
release:
  id: orders-api-prod-2026-12-02-021
  service: orders-api
  sourceRevision: a91c72e...commit
  artifact:
    image: registry.example.com/orders-api
    digest: sha256:4d3f...full-digest
  configuration:
    repository: platform-config
    path: environments/production/orders-api
    revision: 8f31a2c...commit
    schemaVersion: "3"
  target:
    platform: kubernetes
    account: production-account
    region: ap-southeast-1
    cluster: prod-cluster-a
    namespace: orders
    workload: orders-api
  verification:
    testsPassed: true
    securityScanPassed: true
    approvalId: change-5821
~~~

The digests, commits, and IDs in this example are illustrative. An actual release manifest must use full identifiers. If secrets must be referenced, store only allowed references and version IDs; never store secret values.

A release manifest gives the pipeline a single clear input instead of combining tags, environment variables, and environment names across multiple steps. Still, the manifest must be validated before use:

- Does the artifact exist and match the digest?
- Does the config revision exist, is it approved, and does it match the target?
- Does the target match the intended account, cluster, namespace, and workload?
- Does the pipeline identity have permission to deploy to that target?
- Do testing, scanning, and approval conditions pass?

## 7. Step-by-step selection and deployment workflow

A practical workflow can be organized into the following stages:

1. **Define the release request:** choose the service, change scope, environment, and deployment time.
2. **Select the artifact:** fetch the built, tested image or package identified by digest or checksum.
3. **Select the configuration:** fetch the revision matching the target environment; validate schema, endpoints, secret references, and resource limits.
4. **Select the target:** specify platform, account/project, region, cluster, namespace, or host group.
5. **Check compatibility:** verify runtime, architecture, dependencies, data, networking, and policies.
6. **Generate the release manifest:** link artifact, config revision, target, and approval metadata.
7. **Run pre-deployment checks:** execute policy checks, verify permissions, and inspect environment health and capacity.
8. **Execute rollout:** apply a strategy suited to the risk level and fallback capacity.
9. **Verify post-deployment:** check workload, health checks, business transactions, and operational metrics.
10. **Record results:** store the release record, rollout status, actual revisions, and continue or recovery decision.

~~~mermaid
flowchart TD
    A["Release request"] --> B["Select verified artifact"]
    B --> C["Select config revision"]
    C --> D["Select target environment"]
    D --> E["Check compatibility and permissions"]
    E --> F{"Do conditions pass?"}
    F -- "No" --> G["Stop and resolve discrepancies"]
    F -- "Yes" --> H["Create release manifest"]
    H --> I["Deploy via rollout"]
    I --> J["Verify health and business metrics"]
    J --> K{"Do results pass?"}
    K -- "No" --> L["Stop rollout / recover"]
    K -- "Yes" --> M["Save release record"]
~~~

## 8. Example: selecting package and configuration for orders API

A development team is preparing to release a new version of `orders-api`. The pipeline built an image from commit A, pushed it to the registry, and recorded digest D. The image passed unit tests, integration tests, and vulnerability scanning.

The operations team needs to deploy to staging first:

- Artifact: image digest D that was tested.
- Configuration: revision S containing the staging database endpoint, staging queue, and staging secret references.
- Target: staging cluster, `orders` namespace, and `orders-api` workload.

After staging passes smoke tests and load checks, the release is approved for production. The pipeline generates a new manifest for production:

- Artifact remains digest D.
- Configuration changes to reviewed revision P, containing production endpoints and production secret references.
- Target changes to the production account, production cluster, and `orders` namespace.
- Approval ID links to the approved change request.

The pipeline verifies all conditions before deploying. If config revision P accidentally contains a staging secret reference or the target is still the staging cluster, the policy check must halt the release. If all conditions pass, the workload rolls out according to the chosen strategy. Afterward, the system verifies that the new replicas are ready, order creation transactions succeed, and errors and latency remain within thresholds, while the release record saves digest D, revision P, and the actual production target.

This example shows how the same artifact can move through multiple environments while configuration and target vary by environment. Accurately recording each component helps distinguish errors caused by code, configuration, or the environment.

## 9. Common mistakes

**Using the `latest` tag as the deployment version:** tags can change between testing and deployment. Pin the digest or checksum of the approved artifact.

**Using the latest configuration without pinning a revision:** the pipeline may pull a different configuration than the one reviewed. Record a specific commit SHA or config version.

**Relying solely on `staging`/`production` names to identify the target:** labels can be misconfigured or point to another account. Verify account, region, cluster, namespace, and workload.

**Sharing credentials across environments:** overly broad credentials increase impact if compromised. Separate permissions and use short-lived, per-environment identities.

**Rebuilding the artifact during promotion:** the production artifact may differ from the tested artifact. Build once and promote the same digest across environments.

**Assuming schema-valid configuration is enough:** endpoints may be unreachable, secrets may be expired, or database schemas may be incompatible. Perform integration checks and runtime verification.

**Recording only a version name in the release record:** tags, branches, or aliases can move. Record digest, commit SHA, config revision, and target identifiers.

**Not validating the target before deploying:** a pipeline running with production permissions can accidentally update the wrong cluster or namespace. Display and validate the target in pre-rollout checks.

## 10. Checklist for selecting the three components

- [ ] Artifact comes from a trusted build source and passed required testing steps.
- [ ] Artifact is identified by a full digest or checksum.
- [ ] Tags serve only as lookup labels; never used in place of an immutable content identity.
- [ ] Config revision is pinned and matches the target environment.
- [ ] Configuration contains no secret values; secrets are referenced via a dedicated mechanism.
- [ ] Target is identified by appropriate platform, account, region, cluster, namespace, and workload.
- [ ] Pipeline identity has least-privilege permissions for the selected target.
- [ ] Runtime, architecture, dependencies, networking, data schema, and resource limits are compatible.
- [ ] Release manifest links artifact, config revision, target, and approval.
- [ ] Pre-deployment policy checks pass.
- [ ] After rollout, actual artifact and config are reconciled against the release manifest.
- [ ] Release record stores verification results and information needed for investigation or recovery.

## Conclusion

Selecting the right package version, configuration, and target environment requires all three components to be clearly identified and verified together. Artifacts must be pinned by digest or checksum; configuration needs a specific revision and safe secret references; target environments need precise platform and workload identifiers. When the pipeline binds them in a release manifest, checks compatibility, and verifies post-rollout state, deployments become traceable, reproducible, and reliably recoverable.
