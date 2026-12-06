# Validating Generated Content Through Builds, Tests, and Policy Checks

## 1. Why Must Project Templates Be Tested Like a Product?

In an **Internal Developer Platform (IDP)**, developers create services from an organization-supported project template. Outputs may include a repository, application code, dependency lockfiles, CI/CD pipelines, deployment manifests, service catalog metadata, and observability setup. If any piece breaks, the **self-service** experience stalls immediately after clicking "Create service."

For example, `node-http-service` might generate `orders-api` with a valid-looking layout, yet `npm run build` fails due to a missing `tsconfig.json`; or the pipeline passes while the Kubernetes Deployment requests a privileged container, violating platform policy. Both cases show that **successful rendering does not mean the project is usable or compliant for operation**.

Project templates must be verified at three distinct points:

1. **Before template release:** the platform team renders representative input combinations, runs builds/tests, and executes policy checks on test repositories.
2. **During each project creation:** the scaffolder validates inputs, renders files, verifies required attributes, and enforces policies before provisioning resources.
3. **After repository creation:** the repository's own CI continuously verifies the application whenever code or dependencies change; the control plane re-enforces policies affecting resources.

The goal is not to run every check at every step, but to **place each check where failures are caught earliest, reliably, and with enforcement power to block unsafe actions**.

### Learning Outcomes

After this lesson, you will be able to:

- Design a verification chain spanning schema, rendering, file structure, builds, tests, policies, and integration.
- Build test fixtures covering valid and invalid input combinations for project templates.
- Verify generated repositories using real stack build and test tools.
- Distinguish static CI policy checks from runtime authorization and policy enforcement during provisioning/deployment.
- Design failure states, structured check results, retry flows, and remediation ownership.
- Measure template quality via green build rates, policy denials, and time to first run.

## 2. Quality Gates and Enforcement Points

A complete validation loop passes through sequential gates. Each gate proves a different dimension of "project readiness."

| Layer | Question to Answer | Tooling / Verification Method | When It Runs |
| --- | --- | --- | --- |
| Input contract | Are name, owner, workload, environment valid? | JSON Schema + semantic validation | Form/API and project creation |
| Rendering | Were variables substituted and required files produced? | Render smoke tests, tree inspection | Template PRs and creation |
| Syntax/structure | Are YAML, JSON, IaC, workflows, metadata parseable? | Parsers, schema validators, linters | Template PRs, CI |
| Build | Does code compile/package from a clean checkout? | `npm ci`, `npm run build`, or equivalent | Template PRs, repo CI |
| Tests | Is starter behavior correct? | Unit, contract, integration, smoke tests | Template PRs, CI, sandbox |
| Security/supply chain | Are artifacts free of secrets, CVEs, untrusted deps? | Secret scan, SCA, SBOM, signature/provenance | Template PRs, release CI |
| Policy | Do repo, CI, and workload satisfy guardrails? | Policy-as-code + provider/admission checks | Pre-provisioning, CI, deploy |
| Integration | Do repo, catalog, pipeline, and resources align? | End-to-end sandbox and API readback | Release tests, post-provisioning |
| Operability | Do startup, health, and telemetry work? | Runtime smoke, metrics/log/trace checks | Sandbox and dev environments |

The verification chain can be visualized as follows:

~~~mermaid
flowchart TD
    A[Template PR or Create Project] --> B[Validate input & identity]
    B --> C[Render skeleton]
    C --> D{Files + schemas valid?}
    D -->|No| X[FAIL: report error and stop]
    D -->|Yes| E[Build + unit / integration tests]
    E --> F{Tests pass?}
    F -->|No| X
    F -->|Yes| G[Static security + policy checks]
    G --> H{Policies pass?}
    H -->|No| X
    H -->|Yes| I[Provision with authorization / quota]
    I --> J[Provider readback + runtime smoke]
    J --> K{Meets output contract?}
    K -->|Yes| L[READY]
    K -->|No| M[PARTIAL_FAILURE / recovery path]
~~~

This diagram shows the **logical flow**, without requiring synchronous builds before every repo creation request. For instance, a scaffolder can rely on a template version already verified at release time, run rendering/validation during creation, and let the new repo's CI run the real build. The contract must clearly state whether `READY` includes **first green build** or simply confirms the repo and mandatory integrations are configured.

## 3. Defining Mandatory Outputs and Acceptance Criteria

Before writing tests, define what the project template commits to producing. The platform team should maintain an **output contract** per workload kind and template version.

Example for HTTP service `orders-api`:

| Item | Expected Artifact or State | Passing Condition |
| --- | --- | --- |
| Application code | `src/`, entry point, health handler | Compiles; starts and answers health requests |
| Tests | `test/`, test script | Runs from clean checkout, exit code 0 |
| Dependencies | `package.json`, `package-lock.json` | `npm ci` completes cleanly, lockfile matches |
| Container | `Dockerfile`, `.dockerignore` | Image builds; non-root default if required by policy |
| CI | `.github/workflows/ci.yml` | Valid YAML/workflow, calls only existing scripts |
| Deployment | `deploy/` or versioned module | Valid manifests/IaC, passes relevant policies |
| Catalog | `catalog-info.yaml` | Schema-valid, owner exists, entity registers |
| Observability | Instrumentation and valid config | Consistent `service.name`; smoke test emits signals on request |
| Documentation | `README.md`, operations guide | Documented commands match generated repo |
| Template source | `template.lock.yaml` or equivalent metadata | Records non-sensitive template version |

Acceptance criteria must be **measurable or verifiable**. "Has a pipeline file" is weaker than "pipeline parses cleanly, invokes real scripts, and completes a green verification run." "Has catalog YAML" differs from "entity is queryable in the catalog with the right owner."

Do not demand irrelevant artifacts for every workload. Libraries may lack Deployments; background workers do not necessarily expose HTTP health endpoints, needing queue metrics and retry/idempotency tests instead. Output contracts should distinguish **required**, **conditional**, and **not applicable** files.

### Three Separate Acceptance Scopes

- **Template release acceptance:** skeleton quality across all supported input combinations.
- **Service creation operation acceptance:** provisioned resources, owner, links, and status per contract.
- **Service runtime acceptance:** current builds, health, admission policies, and live telemetry.

Collapsing all three into one "success" flag makes it hard to tell whether an error came from the generator, pipeline, catalog, or later developer edits.

## 4. Building a Template Test Fixture Suite

A template accepts parameters such as `serviceName`, `ownerTeam`, `workloadKind`, `visibility`, `dataClassification`, and `deploymentTarget`. Testing only a single "happy path" input misses conditional branches.

### Example Valid Input Fixture

~~~json
{
  "templateId": "node-http-service",
  "templateVersion": "2.1.0",
  "parameters": {
    "serviceName": "orders-api",
    "displayName": "Orders API",
    "ownerTeam": "group:default/team-checkout",
    "dataClassification": "internal",
    "visibility": "private",
    "deploymentTarget": "kubernetes",
    "region": "ap-southeast-1"
  }
}
~~~

This data is **illustrative** and does not assert that an organization supports this region or template version. Real fixtures must use values permitted in the test environment.

Include the following fixture categories:

| Category | Example Input | Expected Outcome |
| --- | --- | --- |
| Baseline | `orders-api`, valid owner, dev deploy | Passes render, build, test, and policy |
| Minimal | Deploy target `none`, optional fields omitted | Does not generate unused manifests |
| Boundary | Max-length name, Unicode in display name | Canonical slug obeys rules, text escaped safely |
| Invalid syntax | `Orders_API`, path `../x`, unknown field | Rejected pre-render with field-level errors |
| Invalid reference | Non-existent owner group | Rejected by semantic validation |
| Unauthorized | Caller creating project for another team | Rejected by authorization |
| Over quota | Infra request exceeds team quota | Rejected by policy/quota |
| Name collision | Two requests with same slug/scope | Only one reservation succeeds |
| Retry | Same idempotency key and payload | Same operation, no duplicate resources |
| Partial failure | Repo created, catalog registration fails | Preserves repo; reports status and retry step |

**You do not need the full Cartesian product** of all parameters. Use pairwise or risk-based testing: ensure pairs affecting configuration/security (data classification × visibility, workload × deployment target, runtime × CI workflow) are represented, expanding coverage whenever real bugs expose untested combinations.

### Ensuring Reproducible Render Output

To keep tests deterministic, pin the template version, inputs, tool versions, clock/timestamps if embedded in artifacts, locked dependencies, and seeds for synthetic data. Avoid snapshots containing random URLs or IDs from live providers.

If files must contain timestamps or random IDs, assert **shape and invariants** instead of byte-for-byte snapshot equality—for example, checking URL format, owner ref accuracy, valid revision format, and uniqueness where required.

## 5. Post-Render File Verification: Fast, Specific, and Side-Effect Free

This is the easiest test layer to run and should catch generator bugs early. Checks must verify **presence**, **formatting**, **cross-file consistency**, **path safety**, and **placeholder substitution**.

### Essential Checks

1. All files required by the output contract exist and mandatory sections are non-empty.
2. Zero leftover placeholder tokens like `{{ serviceName }}`, `__OWNER__`, or unrendered template variables.
3. All files reside under the allowed output root; no path traversal, escaping symlinks, or banned filenames.
4. JSON/YAML/TOML/HCL parse cleanly with respective parsers/schemas; configuration files do not conflict.
5. `package.json`, lockfile, and commands referenced in pipelines/README are consistent.
6. Catalog component, container image, metric `service.name`, and repository name all derive from the same canonical slug.
7. Zero secrets, tokens, private keys, or sensitive data appear in generated content.
8. Files do not inadvertently contain executable shell expressions caused by improperly escaped user input.

Note: expressions like `${{ github.sha }}` in GitHub Actions are **valid pipeline syntax**. Unresolved-placeholder checks must understand the template engine's syntax scope to avoid falsely flagging valid runtime expressions.

### Illustrative Structural Check

~~~typescript
// Pseudocode verifying rendered file tree; framework-agnostic.
async function verifyGeneratedProject(root: string, contract: OutputContract) {
  assertAllFilesInsideRoot(root);
  assertRequiredPaths(root, contract.requiredFiles);
  assertNoUnresolvedScaffolderTokens(root, contract.templateSyntax);
  assertNoSensitiveValues(root);

  const packageJson = readJson(root, "package.json");
  assertHasScripts(packageJson, ["lint", "test", "build"]);
  assertLockfileMatchesManifest(root);

  const ci = readYaml(root, ".github/workflows/ci.yml");
  assertCiCallsExistingScripts(ci, packageJson.scripts);
  assertCiPermissions(ci, { contents: "read" });

  const catalog = readYaml(root, "catalog-info.yaml");
  assertEqual(catalog.metadata.name, contract.serviceName);
  assertEqual(catalog.spec.owner, contract.ownerRef);
}
~~~

This is **pseudocode** illustrating invariants; helpers like `assertAllFilesInsideRoot` must resolve real canonical paths and symlinks. Never rely on regex string matching alone to validate YAML, GitHub Actions, or Kubernetes manifests.

### Limitations of Snapshot/Golden Tests

Snapshots catch unexpected file diffs, but pure full-file text comparison is noisy across whitespace, formatter, and generator version changes. Pair snapshots with semantic assertions: catalog owner matches, CI permissions are read-only, health endpoint exists, and policies remain intact. When updating snapshots, reviewers must understand **why behavior changed** rather than bulk-approving snapshot updates blindly.

## 6. Verifying Builds on the Generated Repository

Build testing proves a developer can check out the fresh repo, install dependencies through the standard workflow, and produce an artifact without manual edits.

For Node.js/TypeScript projects, a typical verification sequence is:

~~~bash
# Run inside the RENDERED repo directory with pinned tools/runtime.
npm ci
npm run lint
npm test
npm run build
~~~

The template must generate `package.json`, `package-lock.json`, `tsconfig.json`, matching scripts, source files, and tests. `npm ci` succeeds only when the manifest and lockfile align; testing from a clean checkout exposes lockfile bugs that `npm install` would silently rewrite and mask.

### Stack-Matched Build and Test Checks

| Project Type | Reference Checks | Key Considerations |
| --- | --- | --- |
| Node.js/TypeScript | `npm ci`, lint, unit tests, `tsc` or bundler | Pin Node and package manager versions |
| Java/Gradle | Build + test via approved wrapper | Do not assume global Gradle on runners |
| Java/Maven | Maven wrapper, test, and package | JDK/toolchain and artifact repository |
| Python | Create venv, install from lockfile, test, build wheel | Pin interpreter, inspect sdist/wheel |
| Go | `go test ./...` and `go build ./...` | Module dependencies and toolchain version |
| Container | Build image in isolated environment, inspect metadata | Base image, non-root user, architecture, provenance |
| Terraform/IaC | Format, init/validate, plan in authorized sandbox | Never apply to real production resources in unit tests |

These are **illustrative paths**; adapt them to the runtimes supported by your platform team. Never run checks against whatever toolchain happens to be installed on a developer's laptop without declaring versions, or templates will emit irreproducible projects.

### Building in Clean Environments

Tests that only pass on the template author's laptop may rely on global packages, `.env` files, caches, or stale credentials. Test runners should use managed images/toolchains, pull dependencies from approved registries, exclude external workspace files, and hold zero production permissions.

When real dependencies (databases, message queues) are needed, spin up ephemeral test containers/service containers or isolated sandboxes. Unit tests must execute independently of production resources.

## 7. Testing Generated Application Behavior

A green build proves only that code compiles or packages. Templates must deliver **immediately usable baseline behavior**: entry point, proper health/readiness endpoints, config validation, graceful shutdown, and wired telemetry when requested.

### Testing Levels

- **Unit tests:** config parses cleanly, handlers return expected responses, invalid inputs are handled.
- **Contract tests:** template-promised APIs/SDKs or interfaces conform to schemas/formats.
- **Integration tests:** app connects to sandboxed dependencies; verifies endpoints, short-lived credentials, and retries.
- **Runtime smoke tests:** launch the built binary/container and verify health and shutdown.
- **Observability smoke tests:** send a request and confirm metrics/spans/logs carry the right identity without secrets.

Example test matrix for an HTTP template:

| Scenario | Passing Condition |
| --- | --- |
| Start with minimal valid config | App starts and reports healthy status |
| Missing required config variable | App emits clear error without printing secrets |
| Request to `GET /healthz` | Returns HTTP 200 when ready per contract |
| Termination signal | Stops accepting new requests and completes graceful shutdown |
| Downstream unreachable | Returns proper error with correlated log entry |
| Sample test request | `service.name=orders-api` appears in telemetry signals |

Do not conflate **liveness** with **readiness**. A service can be alive while not ready to serve traffic due to a missing critical dependency; probes must reflect actual workload semantics. For background workers, smoke tests should check message processing, idempotency, retries, and shutdown behavior rather than forcing an HTTP endpoint.

### Example BDD Spec for a Template

~~~text
Given: node-http-service@2.1.0 rendered with serviceName=orders-api
When:  dependencies are installed from lockfile and build/tests run
Then:  every command referenced in README/CI has a matching script
And:   baseline tests and build complete
When:  artifact runs in sandbox with minimal valid config
Then:  health endpoint responds per contract
And:   application tags telemetry with orders-api
~~~

Never write `assert(true)` tests or tests checking only that `app.ts` exists to claim a project works. Valuable tests verify real behaviors developers encounter after clicking Create service.

## 8. Policy Checks: What Must Be Blocked?

**Policy checks** evaluate artifacts or provisioning requests against published organizational guardrails. They complement builds/tests: code that compiles cleanly can still violate access controls, data classification, security configs, or budgets.

Common IDP policy layers:

| Scope | Example Rule | Authoritative Enforcement Point |
| --- | --- | --- |
| Service creation rights | Caller permitted to create for `ownerTeam` | Backend/API authorization |
| Repository | `confidential` data cannot use a public repo | Self-service API + Git host policy |
| Branch/CI | Main branch requires checks and reviews | Git host branch rulesets |
| CI tokens | Verify job holds read-only permissions | Workflow lint + CI provider enforcement |
| Container | Non-privileged, non-root per policy | Image scan + admission policy |
| Infrastructure | Allowed regions/instance classes, within quota | Policy engine + provisioning backend |
| Network | Restrict ingress/egress; no unintended public exposure | IaC checks + network/admission controls |
| Data/logging | No secrets or PII in telemetry | Code review, tests, collector/policy |
| Catalog | Entity has existing owner and valid lifecycle | Catalog validation + API readback |
| Cost | Appropriate resource requests/limits and team budget | Quotas, policies, cost controls |

**Critical distinction:** a CI policy warning helps developers fix issues early, **but does not replace** rejection at resource creation/mutation boundaries. Even if someone disables a check in the repo file, the backend must still verify permissions, and admission controllers or providers must block non-compliant configs at apply time.

### Example Kubernetes Deployment Policy-as-Code Check

Below is an **illustrative Rego v1** policy for a parsed JSON Deployment manifest. It rejects containers requesting `privileged: true`:

~~~rego
package idp.kubernetes

import rego.v1

deny contains msg if {
  input.kind == "Deployment"
  some c in input.spec.template.spec.containers
  c.securityContext.privileged == true
  msg := sprintf("Container %s requests privileged=true", [c.name])
}
~~~

If a container omits `securityContext.privileged`, the rule above **does not enforce that the field is present**. Organizations may need additional policies requiring `allowPrivilegeEscalation: false`, `runAsNonRoot`, seccomp profiles, dropped capabilities, or other controls depending on the environment. Rego is used in OPA-based engines; organizations must verify engine version, input shape, and policy loading before testing.

CI verification can use appropriate tools such as Conftest, Gatekeeper/Kyverno policies, Terraform plan checks, or cloud provider validators. Match tooling to the **target artifact** and enforcement point rather than forcing one parser across every format.

### Three Policy Enforcement Moments

1. **Before render/provision:** validate caller, owner, template version, region/quota, and data classification; reject invalid requests.
2. **On rendered artifacts:** scan CI/IaC/manifests/containers and report rule ID, file, line, and remediation before provisioning.
3. **When applying to target systems:** Git host, Kubernetes admission, or cloud IAM re-validates actual state even if files previously passed CI.

Step three must address **TOCTOU** (time-of-check to time-of-use): names, quotas, or permissions can change between preview and creation. The backend uses atomic reservations and point-in-time authorization; yesterday's green CI run is not a permanent license to allocate resources today.

## 9. Protecting the Supply Chain and Data During Verification

When testing generated repositories, runners may download packages, run install scripts, and execute untrusted code. This requires its own security model, particularly if external or cross-team contributions are allowed.

### Checks to Combine

- **Secret scanning:** block real tokens, private keys, or passwords in generated files, commit history, or test artifacts.
- **SCA/dependency scanning:** track vulnerabilities and license rules in dependency lockfiles; block based on published risk thresholds.
- **SAST:** detect source code vulnerability patterns; use as a signal alongside code review and runtime policies.
- **IaC/container scanning:** analyze manifests, Dockerfiles, base images, resources, and permissions.
- **SBOM/provenance:** record software bills of materials and build provenance at release when required by the organization.
- **Artifact integrity:** controlled tags, immutable hashes/digests; deploy the exact verified artifact.

Pipelines can produce **false positives**. Exception workflows should require a rule ID, justification, owner, approver, scope, and expiration date—never let an unmonitored environment variable disable the entire scan suite.

### Safe Verification Execution Principles

- Run pull-request build/test jobs in isolated, least-privilege runners with zero production secrets or write tokens.
- Pin runtimes, actions, base images, and dependencies appropriately; use approved commit SHAs for GitHub Actions in production.
- Isolate verification pipelines from publish/deploy pipelines, granting OIDC/registry access only to protected jobs and environments.
- Control network egress and registry access to mitigate dependency confusion and untrusted downloads.
- Scrub sensitive data from logs, test reports, and artifacts; sanitize user inputs before rendering into shell/YAML.
- Use standardized runner images and clean temporary workspaces per retention policy after tests finish.

Never allow callers to supply arbitrary commands, template source URLs, or scripts for CI to run with platform credentials. If extension plugins are permitted, enforce strict trust policies, sandboxing, and permission boundaries.

## 10. Structuring Template CI and Consuming Repo CI

Maintain **two distinct yet complementary pipelines**:

- **Template CI:** runs when the platform team updates skeletons, generators, or shared components. It renders fixtures, validates all files, and builds/tests sample outputs.
- **Service CI:** generated/configured for each application repository. It validates application code changes using versioned platform workflows or tools.

A common mistake is having Template CI test only generator unit logic (like placeholder substitution) while **never building the rendered repository**; that misses broken scripts, stale lockfiles, invalid configs, and dependency errors.

### Example Jobs in Template CI

~~~text
template-ci
  |
  +-- schema-and-parameter-tests
  |     +-- valid/invalid fixtures
  |     +-- reserved names / authorization mocks
  |
  +-- render-matrix
  |     +-- render HTTP service, deploy=none
  |     +-- render HTTP service, deploy=kubernetes
  |     +-- render worker, queue target (if supported)
  |
  +-- generated-output-lint
  |     +-- parse YAML/JSON/catalog/CI
  |     +-- unresolved placeholders / path-safety / secrets
  |
  +-- generated-project-build
  |     +-- clean install + lint + unit test + build
  |     +-- runtime smoke (sandbox)
  |
  +-- generated-policy-check
  |     +-- CI permissions + IaC/container policy
  |     +-- required metadata / ownership
  |
  +-- publish-template-version
        +-- only when mandatory gates pass and approved
~~~

Independent jobs above can run in parallel, but **publishing the template** must depend on all mandatory gates passing. Test credentials capable of creating real resources must be isolated from untrusted PRs and restricted to trusted revisions per policy.

### Example Generated Repository Verification Workflow

Example GitHub Actions workflow for a Node.js repo where the skeleton guarantees `package-lock.json`, `.nvmrc`, and matching scripts:

~~~yaml
name: Verify generated service
on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version-file: .nvmrc
          cache: npm
      - name: Install from lockfile
        run: npm ci
      - name: Lint
        run: npm run lint
      - name: Unit tests
        run: npm test
      - name: Build
        run: npm run build
~~~

`actions/checkout@v4` and `actions/setup-node@v4` are illustrative; production workflows should pin **platform-approved commit SHAs** and upgrade via tested changes. If using reusable workflows, the template can generate a thin file invoking a shared workflow at an immutable revision, backed by contract tests between caller and called workflows.

**Never grant deployment tokens or registry credentials to the verify job** because pull request code may be untrusted. Publish steps should execute only after merge/approval conditions protected by the provider and separate policy checks.

## 11. Negative Policy Testing and Commonly Missed Bugs

A thorough test suite proves not only that valid inputs pass, but that dangerous configurations are **rejected for the right reasons**.

| Scenario | Expected Behavior |
| --- | --- |
| Deployment sets `privileged: true` | Policy rejects and names the container and rule |
| Container runs as root where prohibited | Policy rejects per standard |
| Real secret appears in YAML/README | Secret scan blocks template release |
| CI verify job requests unnecessary `contents: write` | Policy/workflow lint rejects |
| Image comes from unapproved registry | Policy blocks prior to deployment |
| `public` repo with `dataClassification=confidential` | Backend rejects before creation |
| `catalog-info.yaml` missing owner | Catalog schema/semantic validation errors |
| Spoofed `ownerTeam` | Authorization rejects despite valid schema |
| Flag toggled to skip security scan | Mandatory rule cannot be disabled from app repo |
| Name contains `../` or control characters | Validation/path safety rejects pre-render |
| Fixture puts shell metacharacters in description | Renderer escapes as data, never executes |
| Registry/module references non-existent ref | Build/init fails with version-specific error |

**Note on rule completeness:** blocking `privileged: true` alone does not prove a container is secure. Additional rules may be required for non-root users, capabilities, seccomp, network policies, provenance, and deploy permissions. Likewise, passing secret scanning does not guarantee zero sensitive data exposure. Each gate has a clear scope and must be combined per service type.

### Testing Idempotency and Concurrency

Two requests may both observe `orders-api` as available during preview. The backend needs atomic reservation or scoped unique constraints; CI tests should simulate concurrent requests and verify **only one** operation acquires the identifier.

Retries with the same idempotency key and payload must return the same operation ID or outcome without creating a second repo. Retrying an old key with a different payload must return a conflict error. Failures occurring after repo creation must preserve real state rather than returning a generic "template invalid" error.

## 12. End-to-End Verification in a Sandbox

To prove a template yields a genuinely usable service, run integration tests against the Git host, service catalog, CI provider, and provisioning API. Because these actions have side effects, use only **dedicated test tenants/sandboxes** with quotas, isolated identities, and defined cleanup policies.

### Reference Integration Test Flow

1. Select a valid fixture with a unique name in the sandbox namespace.
2. Invoke the self-service API using a least-privilege test identity.
3. Capture `operationId`, observe state transitions, and wait for terminal status within a bounded timeout.
4. Access the repo via the real provider URL; clone using scoped test credentials.
5. Verify repository policies, pipeline, and artifacts do not require privileges exceeding scope.
6. Read back the catalog entity and confirm accurate owner and links.
7. If a dev workload was provisioned, verify deployment status, health, and baseline telemetry.
8. Archive a scrubbed pass/fail report recording error codes, component/version, and test artifacts.
9. Clean up resources per sandbox policy only after confirming ownership and cleanup scope.

Use bounded timeouts/retries for provider eventual consistency: a catalog index lag is not immediately a permanent failure. However, unbounded waits are also quality bugs; enforce deadlines and return explicit statuses.

### Do Not Confuse "Created" with "Ready for Handoff"

| Milestone | Condition to Verify |
| --- | --- |
| `RENDERED` | Files complete; initial parse/build/policy pass |
| `REPOSITORY_CREATED` | Repo exists with expected permissions and revision |
| `PIPELINE_CONFIGURED` | Workflow recognized and authorized per contract |
| `CATALOG_REGISTERED` | Entity is actually queryable |
| `DEPLOYED_DEV` | Workload created in target when requested |
| `RUNTIME_VERIFIED` | Health and operational signals observed |
| `READY` | Promised handoff conditions fully satisfied |

If a template does not provision dev environments, it does not require `DEPLOYED_DEV` to mark `READY`. Publish **per-template status definitions** and avoid reporting completion for unverified steps.

## 13. Handling Check Results and Partial Failures

For developers, `Something went wrong` does not enable self-remediation. Every check should report **gate name**, **affected object**, **rule or error code**, **remediation step**, and **a link to scrubbed logs**.

Example structured error:

~~~json
{
  "operationId": "op-8127",
  "status": "VALIDATION_FAILED",
  "check": "generated-policy-check",
  "ruleId": "K8S_DENY_PRIVILEGED",
  "file": "deploy/base/deployment.yaml",
  "message": "Container api sets privileged=true",
  "remediation": "Remove privileged and apply the standard security context",
  "retryable": false
}
~~~

This is an **illustrative API format**, not a mandatory schema for any specific IDP. Error codes, file paths, and remediation tips should stay consistent across CLI, portal, and API without exposing secrets or sensitive payloads.

### Classifying Failures to Drive Action

| Failure Class | Example | Proper Action |
| --- | --- | --- |
| `INVALID_INPUT` | Slug fails regex or invalid owner | User fixes form; no provisioning |
| `RENDER_FAILED` | Missing placeholder value | Platform team fixes template/generator |
| `BUILD_FAILED` | Script or lockfile mismatch | Block template release; surface scrubbed logs |
| `POLICY_DENIED` | Public repo violates data classification | Reject; explain rule and actionable fix |
| `PROVIDER_TRANSIENT` | Git/catalog API timeout | Bounded retry with idempotency |
| `PARTIAL_FAILURE` | Repo created, catalog failed | Preserve successful output, retry missing step |
| `RUNTIME_FAILED` | Container crash or failed readiness | Report accurate status with log/dashboard links |

**Never roll back blindly** after creating repositories or resources. A developer might push commits immediately after a repo is provisioned; automatic deletion would cause data loss. Compensating cleanup applies only when proving the operation created the resource, no user adoption occurred, and cleanup is authorized.

A reliable system persists per-step outcomes alongside `operationId`, template version, and resource identifiers, retrying only missing steps. These records also power auditing, support, and post-release quality tracking.

## 14. Gated Template Release Process

The platform team should operate templates as products with owners, versions, changelogs, and release pipelines. Every change to project layout, dependencies, workflows, or policies affects future generated repositories.

### Typical Approval Flow

~~~mermaid
flowchart LR
    A[Template PR] --> B[Owner / security review as needed]
    B --> C[Render fixture matrix]
    C --> D[Build + unit/integration tests]
    D --> E[Security + policy gates]
    E --> F[Canary sandbox repo creation]
    F --> G{Meets acceptance?}
    G -->|No| H[Fix and re-run]
    H --> C
    G -->|Yes| I[Release template version]
    I --> J[Portal exposes supported version]
~~~

Record versions of both the template and **referenced components** like reusable workflows, packages, Terraform modules, or charts. If a new template pins stale dependency versions, tests may pass today while missing security patches. Balance immutable pinning for reproducibility with scheduled upgrade proposals.

**Compatible changes:** updating docs, fixing log messages, or improving tests may leave the input contract intact while still requiring build/render tests. **Breaking changes:** renaming scripts, removing inputs, altering CI/SDK interfaces, or changing catalog/naming rules require explicit versioning, migration guides, and user notices.

### When Must Existing Generated Repositories Be Re-Tested?

New templates **do not automatically update** older repositories. However, updates to reusable workflows, SDKs, base images, or IaC modules can affect repos consuming those versions. Maintain an inventory mapping repos to component versions, test a representative cohort, and open reviewed upgrade PRs.

Do not attempt "policy compliance fixes" by forcibly overwriting older repositories. Product teams must review impacts on business logic and deployments; the platform team supplies automation, guides, and rollback options.

## 15. Measuring Verification Effectiveness and Developer Experience

A good IDP is measured not by having the longest checklist of gates, but by helping developers **catch issues early, fix them easily, and reach a fast first green build**.

| Metric | How to Measure | Meaning |
| --- | --- | --- |
| Template release pass rate | Versions passing gates / release candidates | Pre-release verification quality |
| Valid render rate | Successful renders / valid requests | Generator and fixture quality |
| First green build rate | New repos achieving first green CI / created repos | Out-of-the-box usability of skeleton |
| Time to first green build | Repo creation to first passing CI run | Real developer friction |
| Policy denial rate | Blocked requests / valid requests, by rule | Need better form defaults or rising risk? |
| False-positive rate | Valid exceptions / alerts per rule group | Trustworthiness of policy gates |
| Partial failure rate | Operations with incomplete resources / total operations | Provisioning workflow reliability |
| Recovery time | Failure to completed retry/remediation | Self-recovery and support efficiency |
| Post-creation tickets | Support tickets / 100 new repos | Quality of docs, pipelines, and error messages |

Break metrics down by template ID/version, workload, gate, and failure class with bounded label cardinality. Never use emails, tokens, or request bodies as metric labels; enforce security and retention policies on logs and audits.

For example, if **render success is 99%** but first green build rate is low, investigate lockfiles, scripts, toolchains, and CI runners rather than optimizing scaffolder speed. If policy denials cluster around a template-generated default, that is a **platform product bug** to fix at the source rather than forcing every developer to request exceptions.

## 16. Practical Scenario: Validating a Template Generating `orders-api`

**Context:** the organization offers `node-http-service@2.1.0`. A Checkout developer wants to generate an HTTP service named `orders-api` as a private repo with CI, catalog registration, and policy-compliant dev deployment.

**Step 1 — Contract validation.** Input fixture includes valid owner, name, data classification, and deployment target. Backend verifies caller permissions for the team, quota, and name availability. Negative tests reject spoofed owners and invalid slugs.

**Step 2 — Render and structural checks.** Generator produces expected files; checks verify placeholders, JSON/YAML parsing, path safety, scripts, workflows, `catalog-info.yaml`, telemetry config, and secret scanning. `serviceName` must equal `orders-api` across repo, catalog, and `service.name`.

**Step 3 — Build and tests.** In a clean runner, execute `npm ci`, lint, unit tests, and build. Launch the artifact in a sandbox, verify the health endpoint, and ensure invalid configs fail clearly. Telemetry checks can use a mock or sandbox collector.

**Step 4 — Policy enforcement.** Lint CI permissions; validate container/IaC configs for non-privileged execution and compliant registry/network/resource rules. Backend re-verifies visibility, owner, and quota at provisioning time; Kubernetes admission/cloud providers enforce policies on apply.

**Step 5 — Integration test.** Create a sandbox repo and read back repository policies, pipeline, and catalog entity; if provisioning a dev workload, verify health and baseline telemetry signals. Use the operation ID to track active or failed steps.

**Step 6 — Handoff.** Report `READY` only when published contract criteria are satisfied, returning real links to repo, CI, catalog, and docs. If catalog registration fails, return `PARTIAL_FAILURE` with the created repo rather than forcing a new project under another name.

### Pre-Release Template Acceptance Checklist

- [ ] Explicit output contract defined per workload kind and template version.
- [ ] Fixtures cover happy path, invalid inputs, boundaries, and risky policy combinations.
- [ ] Rendering leaves zero placeholders, never writes outside workspace, and emits no secrets.
- [ ] JSON/YAML/workflows/catalog/IaC parse cleanly and validate against real schemas.
- [ ] Every command referenced by README/CI exists; lockfiles and toolchains match.
- [ ] Freshly generated repos pass clean checkout install, lint, unit tests, build, and runtime smoke checks.
- [ ] Security, supply chain, and policy checks return rule IDs, severity, and remediation steps.
- [ ] Backend/provisioner and providers/admission enforce permissions, quotas, and policies independently of CI.
- [ ] Sandbox integration verifies real repos, pipelines, catalogs, and provisioned resources.
- [ ] Tests cover duplicate names, idempotency, retries, timeouts, and partial failures.
- [ ] Error reports include actionable context without exposing sensitive data.
- [ ] Version, changelog, compatibility tests, canary verification, and first-green-build metrics are in place.

A compliant project template must prove that **generated outputs build cleanly, pass behavioral tests, and obey policies at every real enforcement point**. When embedded into template release pipelines and service CI, this verification enables an Internal Developer Platform to deliver self-service that is fast, safe, and trustworthy at scale.
