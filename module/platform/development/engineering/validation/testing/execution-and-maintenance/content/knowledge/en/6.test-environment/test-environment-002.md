# Creating Environments Using Version-Controlled Configuration

Reliable test environments need to be created in a repeatable, inspectable, and traceable way. If every environment preparation depends on manual steps, personal notes, or scattered configuration files, test results can easily diverge across developer machines, CI runners, and staging environments. Version-controlled configuration enables teams to describe infrastructure, services, applications, and execution conditions using files stored in a repository, and then use pipelines or automation tools to create and update environments.

In testing operations, this approach typically combines Infrastructure as Code (IaC), configuration management, identified containers or images, per-environment application configuration, secret management, data preparation, and readiness checks. The goal is not merely to spin up servers or containers; the environment must have the right versions, dependencies, permissions, appropriate data, and evidence demonstrating it is ready to run tests.

## 1. Why Version-Control Environment Configuration?

A test environment consists of many independently changing components: compute infrastructure, networking, databases, dependent services, runtimes, applications, feature flags, data, and test tools. When one component changes unrecorded, two runs can yield different outcomes even with the same test suite.

Version-controlling configuration delivers key benefits:

- **Reproducibility:** environments can be recreated from a specific configuration revision and dependency version set.
- **Traceability:** visibility into who changed the configuration, what changed, why, and when it was applied.
- **Review:** changes are reviewed like code, with diffs, approvers, and automated checks.
- **Consistency:** local, CI, integration, and staging can share a common configuration structure with explicitly declared differing values.
- **Recovery:** ability to roll back to a known revision when a configuration change introduces errors.
- **Automation:** pipelines can create, validate, update, and destroy environments systematically.
- **Drift reduction:** detecting when actual configuration diverges from declared configuration.

Version-controlled configuration does not mean all runtime data belongs in Git. The repository should hold definitions, non-sensitive parameters, versions, and references to secrets. Infrastructure state, credentials, personal data, and runtime-generated data must be managed by appropriate systems.

## 2. Modeling a Test Environment

A test environment typically comprises the following configuration layers and components:

| Layer | Contents | Examples |
|---|---|---|
| Infrastructure | Compute, network, storage, DNS, firewall, load balancer | VM, subnet, security group, volume |
| Platform | Operating system, runtime, container platform, database engine, message broker | Linux image, Java runtime, PostgreSQL, queue |
| Application | Artifact version, service configuration, endpoints, feature flags | API image, service settings |
| Testing | Test runner, framework, browser, workers, timeouts, tags | JUnit, pytest, browser driver |
| Data | Schema, fixtures, seeds, dataset version, record states | Synthetic order dataset |
| Identity and security | Service accounts, roles, policies, secret references, certificates | CI identity, database role |
| Observability | Logs, metrics, traces, dashboards, health checks | Run ID, correlation ID, readiness probe |

Layers have dependency relationships. The test runner needs access to the application; the application needs the database and background services; data must be loaded into the right schema; accounts need appropriate permissions. When provisioning an environment, initialization order must reflect these dependencies.

An environment does not necessarily need to be a full replica of production. It needs to sufficiently represent the characteristics relevant to the test objective while maintaining appropriate safety boundaries and costs. For instance, business API tests may use a dedicated database and simulated services; payment integration testing requires an approved sandbox; performance testing requires resource sizing close to evaluation targets.

## 3. Classifying Configuration to Manage

Before setting up a configuration repository, classify information types to understand what should be versioned, what is provisioned at runtime, and what must stay outside source control.

| Type | How to Manage | Notes |
|---|---|---|
| Desired infrastructure | IaC files in repository | Review changes and manage state securely |
| Platform configuration | Manifests, playbooks, or image definitions | Pin versions and verify compatibility |
| Application configuration | Non-sensitive config files, templates, or environment variables | Separate overlays by environment |
| Artifact versions | Image digests, package versions, or release IDs | Avoid referencing mutable tags |
| Secrets and private keys | Secret manager or secure provisioning mechanism | Store references only, never values |
| Test data | Fixtures, schemas, seed scripts, and dataset versions | Use synthetic or appropriately sanitized data |
| Runtime state | State systems, inventories, or deployment platforms | Do not treat runtime state as the canonical config source |
| Verification results | Pipeline artifacts or evidence stores | Link to commit and Run ID |

Do not dump everything into one massive configuration file. Infrastructure, application configuration, data, and secrets have different lifecycles. Separating them into components with clear boundaries makes reviews, access control, and rollbacks safer.

## 4. Organizing the Configuration Repository

A well-structured repository helps teams locate environment definitions and identify reusable parts. Example:

~~~text
test-environments/
  README.md
  modules/
    network/
    database/
    application-runtime/
    observability/
  environments/
    local/
      environment.yaml
      app-config.yaml
    ci/
      environment.yaml
      app-config.yaml
    integration/
      environment.yaml
      app-config.yaml
    staging/
      environment.yaml
      app-config.yaml
  images/
    application/
    test-runner/
  scripts/
    validate-config.sh
    provision-data.sh
    smoke-check.sh
  policies/
    required-tags.yaml
    allowed-regions.yaml
  schemas/
    environment.schema.json
~~~

This structure is illustrative. Small projects can use fewer directories; multi-service systems can split repositories by platform or owning team. What matters is:

- Consistent environment and module naming.
- Documentation on how to create, update, and destroy environments.
- Base defaults and per-environment overrides.
- Schema or validation checks for configuration files.
- Pinned tool and provider versions.
- Defined owners and reviewers for sensitive changes.
- No secrets, sensitive state files, or real production data stored in the repository.

The README should specify standard commands or pipelines, required permissions, input prerequisites, expected outputs, how to view logs, and how to clean up resources. Critical operations must never reside solely in one team member's memory.

## 5. Separating Shared Configuration from Environment-Specific Configuration

Environments often share most of their structure while differing in scale, endpoints, quotas, simulated services, and protection levels. Use a base configuration alongside purposeful overlays.

Example base configuration file:

~~~yaml
environment:
  name: test
  region: ap-southeast
  labels:
    owner: validation-team
    managed-by: environment-pipeline

application:
  artifact: registry.example.invalid/commerce-api@sha256:REPLACE_WITH_DIGEST
  replicas: 1
  health_path: /health/ready

database:
  engine: postgres
  version: "16"
  storage_class: test-standard

test_runner:
  image: registry.example.invalid/test-runner@sha256:REPLACE_WITH_DIGEST
  workers: 2
  timeout_seconds: 900
~~~

A CI overlay can override required values:

~~~yaml
environment:
  name: ci
  labels:
    lifecycle: ephemeral

application:
  replicas: 1

database:
  storage_class: ci-temporary

test_runner:
  workers: 4
  timeout_seconds: 600
~~~

This example only illustrates layering. Field names and syntax must match the project's actual schema and tooling.

Configuration merge order must be explicitly defined, for example:

1. Versioned default values.
2. Environment-type overlay.
3. Permitted per-run parameters.
4. Secrets injected via secret manager at runtime.

Never allow a value to be silently overridden from multiple sources. The pipeline should publish the resolved merged configuration—with secrets stripped—for review and traceability. If the same parameter is declared in multiple places, clearly specify which source takes precedence.

## 6. Using Infrastructure as Code to Provision Infrastructure

IaC describes desired infrastructure via declarative files or code. The IaC tool compares the configuration against actual state and generates a change plan before applying.

A typical workflow:

1. Declare required resources and dependency relationships.
2. Validate syntax, schemas, and policy rules.
3. Generate a plan to inspect resources to be added, modified, or deleted.
4. Review the plan and blast radius.
5. Apply using an identity with appropriate permissions.
6. Verify resources after creation.
7. Store state, non-sensitive outputs, and deployment evidence.

Example infrastructure declaration with Terraform:

~~~hcl
variable "environment_name" {
  type = string
}

variable "instance_count" {
  type    = number
  default = 1
}

resource "example_compute_instance" "test_runner" {
  count = var.instance_count

  name = format("%s-runner-%d", var.environment_name, count.index + 1)

  labels = {
    environment = var.environment_name
    managed_by  = "terraform"
  }
}
~~~

Provider and resource names in the example are illustrative, not tied to a specific cloud vendor. In real usage, use official providers, pin provider versions, and validate schemas against those versions.

### 6.1. Managing IaC State

State links declared configuration to real resources. For shared environments or concurrent pipelines, store state in a controlled backend with restricted access, encryption, and locking mechanisms where supported by the tool.

Never commit state containing sensitive data to the repository. Never let multiple pipelines concurrently modify the same state without locking. Before altering state or importing existing resources, identify the owner and a recovery plan.

### 6.2. Reviewing the Plan Before Applying

A plan is critical evidence showing how a change will impact the environment. Review:

- Whether newly created resources have the right environment and owner.
- Which resources will be replaced or destroyed.
- Whether network, permission, or firewall changes widen access scope.
- Whether costs and quotas stay within limits.
- Whether changes affect other environments or shared state.
- Whether any data must be preserved before making changes.

Never apply a stale plan if configuration, state, or commits have changed since the plan was generated. Regenerate the plan and review the updated version.

## 7. Managing Machine and Platform Configuration

IaC typically creates base resources; configuration management tools or image builders can install and configure software inside them. For example, a VM needs the right OS, runtime, CA certificates, observability agents, and test support tools.

Common management practices:

- Build verified base images identified by version or digest.
- Use playbooks or manifests to configure packages, services, and policies.
- Declare compatible runtime, browser, and driver versions.
- Verify configuration after installation.
- Avoid installing the latest packages uncontrollably during every run.
- Store installation logs and verification results in pipeline artifacts.

If using containers, images should be built from version-controlled Dockerfiles or build definitions. Pin base images and dependencies, scan for vulnerabilities per policy, and reference images by digest when deploying environments requiring reproducibility.

Example Dockerfile for a test runner:

~~~dockerfile
FROM eclipse-temurin:21-jre

WORKDIR /workspace
COPY build/libs/test-runner.jar /workspace/test-runner.jar

ENTRYPOINT ["java", "-jar", "/workspace/test-runner.jar"]
~~~

This is a structural example. Base image versions, registry sources, and packaging approaches must be selected and controlled by the project. Do not use floating tags like `latest` for environments requiring reproducibility; pin immutable tags or digests instead.

## 8. Managing Application Configuration

Application configuration typically includes dependent service endpoints, ports, timeouts, feature flags, retry limits, log levels, and connection parameters. These values should be declared separately from the application binary or image.

Principles:

- One application artifact can be deployed across multiple environments with corresponding configuration.
- Environment configurations are versioned and reviewed alongside changes.
- Defaults are safe; do not automatically enable debug modes or public admin endpoints.
- Timeouts and retries are tuned to service characteristics, avoiding arbitrary values.
- Feature flags used for tests must be recorded alongside the Run ID.
- The final configuration is assembled and saved with secrets stripped.
- Configuration changes can be deployed and rolled back independently when architecture permits.

Never hardcode staging URLs or credentials into application code. For configuration that varies per run, pass it through validated parameters and record non-sensitive values in the report.

## 9. Managing Secrets and Identities

Test environments still require credential protection. Test databases, API sandboxes, registries, and service accounts may all use secrets. Version control does not mean storing secrets in Git.

Recommended practices:

- Store secrets in a secret manager or CI security mechanism.
- Store only secret names, reference paths, or version identifiers in configuration.
- Use separate identities per environment and per pipeline where needed.
- Grant least-privilege permissions per task.
- Prefer short-lived credentials or automated token issuance.
- Rotate secrets and revoke unused credentials.
- Mask secrets in logs, traces, command outputs, and artifacts.
- Never pass secrets via command-line arguments or commit them into config files.

Example secret reference:

~~~yaml
database:
  username: test_runner
  password_secret_ref: secret-manager://testing/ci/database-password
~~~

The URI string above is a hypothetical example. Deployment tools must resolve references using an authorized identity. Pipelines should never print secret values after resolution.

Also distinguish the identity used to provision infrastructure from the identity used by the application or test runner. Provisioning accounts typically have broader permissions; only infrastructure-creation jobs should receive those permissions. Test-execution jobs only need access to the application, data, and required artifacts.

## 10. Preparing Data and Dependent Services

A successfully provisioned environment is still not ready if data or dependent services are missing. Data provisioning should be a separate, reproducible pipeline step.

A data preparation workflow may include:

1. Identifying the schema and migration version.
2. Creating a dedicated database or namespace for the environment.
3. Loading fixtures or synthetic data according to dataset version.
4. Verifying record counts, relationships, and states.
5. Creating required accounts, roles, and reference data.
6. Verifying the test runner can read or operate within its permitted scope.
7. Saving seed results and the dataset identifier.

Prefer synthetic data. If production-derived data is needed, require approval and appropriate sanitization or pseudonymization procedures. Never copy sensitive data into test environments without controls.

Dependent services may include databases, caches, queues, identity providers, object storage, or API sandboxes. Service containers, mocks, or stubs can be used for tests that do not require real integration. However, distinguish tests using simulated services from tests verifying real interactions; reports must accurately reflect the environment type used.

## 11. Creating Ephemeral Environments Per Run

An ephemeral environment is created for a pull request, build, or Run ID and destroyed after completion. This improves isolation, reduces data contention, and prevents accumulation of unused environments.

An ephemeral environment should have:

- A unique identifier, e.g., by pull request or Run ID.
- Resources labeled with owner, purpose, created-at, and expiry.
- A dedicated namespace or database.
- Endpoints that the pipeline can pass to the test runner.
- Scoped secrets and identities.
- Timeout and automated cleanup policies.
- Evidence of environment creation, verification, and destruction.

Execution flow:

~~~text
Commit / Pull Request
        |
        v
Resolve versioned configuration
        |
        v
Validate and plan
        |
        v
Provision infrastructure
        |
        v
Deploy pinned application image
        |
        v
Apply app config and secrets
        |
        v
Provision test data and dependencies
        |
        v
Readiness and smoke checks
        |
        v
Run selected test suite
        |
        v
Collect reports and evidence
        |
        v
Cleanup temporary environment
~~~

Not every environment should be destroyed immediately after testing. Environments kept for failure investigation may be retained for a limited period, but require an explicit owner, reason, expiry, and access controls. If cleanup fails, raise an alert or remediation task rather than ignoring it.

## 12. Validation and Readiness Checks

After provisioning an environment, verify that it actually meets testing conditions. Do not rely solely on the exit code of the provisioning tool.

Verification layers:

| Check | What Is Verified |
|---|---|
| Configuration | Files validate against schema; required values exist |
| Infrastructure | Resources are in desired state; network and storage are ready |
| Platform | Runtime, database, and background services match expected versions |
| Application | Correct artifact, endpoints, and configuration are deployed |
| Readiness | Health endpoints and required dependencies are operational |
| Identity | Runner and application access using the correct principal |
| Permissions | Permitted actions succeed; unauthorized actions are denied |
| Data | Schema, fixtures, record counts, and states meet expectations |
| Observability | Logs, metrics, traces, and correlation IDs are accessible |
| Cleanup | Resources are tagged and have cleanup mechanisms configured |

Distinguish liveness from readiness. Liveness only tells you the process is alive; readiness confirms the component is eligible to receive work. An API may return health OK while the database is not ready or data seeding is incomplete.

Readiness checks should have timeouts, bounded retries, and error messages pinpointing the failing component. If the application is unready due to a dependency, keep the environment status as NOT READY or BLOCKED instead of running the suite and generating cascades of false FAILs.

## 13. Detecting and Handling Configuration Drift

Configuration drift is the divergence between declared configuration in the repository and the actual state of an environment. Drift can arise from manual edits, out-of-band changes, automated updates, secret rotations, or another tool modifying resources.

Common consequences:

- Two environments assumed to be identical behave differently.
- Tests pass in staging but fail in CI or vice versa.
- Manual changes are lost when the pipeline re-applies configuration.
- Difficult to determine which version produced the test results.
- Access permissions or network configurations exceed policy.

Control measures:

1. Run plans or drift detection on a schedule and before critical runs.
2. Compare actual state against the deployed configuration revision.
3. Record differing resources and parameters.
4. Determine whether the change was valid or out-of-process.
5. Restore from canonical configuration or update the repository via review if the change is accepted.
6. Re-run readiness checks and affected tests.
7. Store drift check results alongside the Run ID or deployment ID.

Do not automatically overwrite all drift if doing so risks deleting data or disrupting an environment in use. For impactful changes, require planning, review, and recovery mechanisms. The goal is to return state to a managed configuration without introducing further uncontrolled changes.

## 14. Change Management, Versioning, and Rollback

Every environment deployment should link to immutable or traceable identifiers:

- Git commit of the configuration repository.
- IaC module and provider versions.
- Image versions or digests of the application and runner.
- Runtime and database engine versions.
- Dataset version and schema migrations.
- Merged application configuration version.
- Pipeline or provisioning script version.

A configuration change should follow a workflow similar to a code change:

1. Create a branch and modify configuration files.
2. Run formatters, schema validation, linting, and policy checks.
3. Generate a plan or diff.
4. Review impact, permissions, cost, and data risks.
5. Merge according to repository workflow.
6. Deploy via pipeline from the specified commit.
7. Run readiness and smoke checks.
8. Record deployment record and test results.

Configuration rollback must be designed in advance. You can revert to a previous revision, deploy a known-good image, or restore application parameters. However, infrastructure rollback cannot always reverse migrations or data changes. For schemas, require backward compatibility plans, backups, and tested forward/backward migrations. Never run automated rollbacks if the operation could lose data without a recovery plan.

## 15. Environment Permissions and Safety Policies

Test environments typically hold synthetic data, yet they may connect to internal services and hold valuable credentials. Apply commensurate controls:

- Separate test and production networks.
- Open only required ports and endpoints.
- Never share production credentials with test environments.
- Restrict provisioning permissions and test execution permissions.
- Use dedicated namespaces, tenants, and databases.
- Label resources with owner and expiry.
- Encrypt data at rest and in transit as required.
- Restrict read access to logs and artifacts.
- Revoke permissions and delete secrets when the environment ends its lifecycle.
- Record audit events for infrastructure and permission changes.

For security or authorization tests, environments must be isolated and use simulated data. Do not run tests capable of altering or deleting data on shared environments without clearly defining scope and recovery measures.

## 16. Example Workflow: Provisioning an Environment for a Pull Request

Suppose the team needs an order API test environment per pull request. Configuration is stored in a repository; the application and runner are built as images; the database is provisioned exclusively; fixtures use synthetic data.

| Stage | Inputs | Outputs to Store |
|---|---|---|
| Resolve config | Config commit, CI overlay | Revision and merged configuration |
| Validate | Schema, lint, policy | Config validation results |
| Plan | IaC and state | Plan, list of changed resources |
| Provision | Approved plan | Environment ID, endpoints, and resource labels |
| Deploy | Artifact digest | Deployment ID and image digest |
| Configure | App config and secret references | Secret-redacted config revision |
| Seed | Schema and dataset version | Seed log and dataset ID |
| Readiness | Endpoint, dependencies, and identity | Health results and preflight report |
| Test | Selector, test list, and Run ID | Test report, logs, and evidence |
| Cleanup | Environment ID and expiry | Cleanup result and remaining resources if any |

If a step fails, the pipeline must stop in an appropriate state, preserve logs, and clean up only resources that can be safely reclaimed. For instance, if provisioning succeeds but data seeding fails, tests dependent on that dataset must be marked BLOCKED. Reports should not mark all tests as FAIL because the application was never tested.

If a test uncovers a defect, the team may preserve the ephemeral environment for investigation. Preservation must record the reason, owner, expiration time, and cleanup status once investigation concludes.

## 17. Environment Manifest Template

The manifest below can serve as a starting point for a test environment. Fields are conceptual examples; adapt them to the project's actual schema and deployment tooling.

~~~yaml
apiVersion: testing.example.invalid/v1
kind: TestEnvironment

metadata:
  name: order-api-ci
  owner: validation-team
  purpose: pull-request
  ttl: 8h

spec:
  source:
    config_revision: REPLACE_WITH_GIT_COMMIT
    application_image: registry.example.invalid/orders-api@sha256:REPLACE_WITH_DIGEST
    runner_image: registry.example.invalid/test-runner@sha256:REPLACE_WITH_DIGEST

  infrastructure:
    profile: ci-small
    network_profile: isolated-test
    database:
      engine: postgres
      version: "16"
      storage_profile: temporary

  application:
    replicas: 1
    readiness_path: /health/ready
    config_ref: config://test-environments/ci/order-api

  secrets:
    - name: database-password
      ref: secret-manager://testing/ci/order-db-password

  test:
    suite: order-api-smoke
    dataset: orders-fixture-v4
    workers: 2

  cleanup:
    enabled: true
    preserve_on_failure: false
~~~

This manifest is not a universal standard. Resource names, API versions, configuration references, and secret URIs must be defined by the project's platform. Never put real secret values into the manifest. If there is a policy to preserve environments when tests fail, add an expiration time and owner rather than retaining indefinitely.

## 18. Test Environment Provisioning Checklist

~~~markdown
# Test environment provisioning checklist

## Configuration and versioning
- [ ] Configuration repository and commit are identified
- [ ] Correct environment overlay is selected
- [ ] Schema, lint, and policy validations pass
- [ ] Providers, modules, images, and dependencies are version-pinned
- [ ] Merged configuration is stored with secrets removed

## Infrastructure and platform
- [ ] Plan has been reviewed
- [ ] Resources are created in the correct region and network
- [ ] Runtime, database, and dependent services match target versions
- [ ] Resources carry owner, purpose, and expiry metadata
- [ ] State is stored in a secure backend

## Application and security
- [ ] Correct artifact digest is deployed
- [ ] Application configuration matches target revision
- [ ] Secrets are injected via secret manager
- [ ] Identities and permissions follow least privilege
- [ ] Logs and artifacts contain no secrets

## Data and readiness
- [ ] Schema/migrations are compatible
- [ ] Dataset version and seed results are recorded
- [ ] Test data is safe and isolated
- [ ] Health/readiness and dependencies are verified
- [ ] Test runner can reach endpoints and artifacts

## Operations and lifecycle
- [ ] Environment ID is linked to Run ID
- [ ] Drift check has been executed when needed
- [ ] Provisioning and deployment evidence is stored
- [ ] Appropriate rollback or recovery plan exists
- [ ] Cleanup and handling of leftover resources are defined
~~~

This checklist can be converted into automated verification steps. Unmet mandatory conditions should halt the pipeline or mark execution BLOCKED per policy, accompanied by details of the unready component.

## 19. Long-Term Operational Principles

Environment configuration is part of the test product and must be maintained like code. When changing the application, schema, runtime, or dependent services, the team must evaluate the impact on manifests, IaC, images, data, and pipelines.

Maintain:

- A single version-controlled canonical configuration source per environment type.
- Review and approval workflows for infrastructure, network, and permission changes.
- Immutable versions for artifacts, images, modules, and datasets.
- Automated schema validation, linting, policy checks, and drift detection.
- Separation of base configuration, overlays, and secrets.
- Ephemeral environment creation with TTL and cleanup.
- Evidence of configuration revisions, plans, deployments, readiness, and test runs.
- Tested rollback, backup, and data recovery procedures.
- Scheduled audits of leftover resources, credentials, and permissions.

A test environment is reproducible when the team knows which configuration created it, which versions were deployed, which data was loaded, and which readiness checks passed. Maintain an unbroken chain of traceability from **configuration repository → plan → provisioning → deployment → configuration and data → readiness → test run → evidence → cleanup**. When this chain is automated and version-controlled, test results become more stable, easier to investigate, and reproducible on demand.
