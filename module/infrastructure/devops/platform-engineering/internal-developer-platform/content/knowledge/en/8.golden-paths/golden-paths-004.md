# Providing Secure Defaults and Verifiable Hands-On Documentation

## Learning Objectives

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, an Internal Developer Platform (IDP) is built as **an internal product**: developers can self-serve service creation, resource requests, deployment, and operations through **golden paths**. Two factors determine whether a path is trustworthy:

- **Secure defaults:** When users follow the standard workflow, the system automatically selects organizationally validated configurations, reducing security, operational, and cost errors caused by manual steps.
- **Verifiable hands-on documentation:** Documentation guides users from an initial state to an observable outcome with concrete commands or actions, explicit pass/fail criteria, and troubleshooting steps when the live environment differs from examples.

By the end of this lesson, you will be able to:

1. Distinguish default values, guardrails, mandatory policies, and controlled exceptions.
2. Select appropriate secure defaults for service templates, self-service APIs, CI/CD, infrastructure, secrets, and observability.
3. Express defaults as **declarative contracts** and automated checks rather than prose-only guidelines.
4. Design quickstarts with prerequisites, hands-on steps, expected outputs, and independent verification checks.
5. Build a process to test documentation whenever templates, tooling, or policies change.
6. Measure journey completion, security conformance, and documentation quality with concrete evidence.

**Running scenario:** Team **team-inventory** creates an internal HTTP service named **inventory-api** using a Java template. The golden path generates the repository, pipeline, deployment configuration, and catalog entry. Application authors need to know which defaults are enforced and how to verify their service actually complies with them.

## 1. Secure Defaults Are Part of the Product Experience

A newly onboarded developer should not have to answer dozens of specialized questions such as "Which service account has the right permissions?", "Should I set CPU limits?", "What interval should the liveness probe use?", or "Which registry hosts approved images?" when the platform already has proven, widely applicable choices.

**Secure defaults** are values or behaviors selected automatically when users do not specify custom overrides, such as:

- Exposing HTTP APIs only on the internal network unless a valid requirement justifies public access.
- Granting least-privilege permissions tied to an authenticated owning team.
- Keeping secrets out of source code and service creation API responses.
- Running workloads without elevated privileges, with resource limits and health checks configured.
- Running pipelines that test and scan artifacts per policy before release.
- Pre-wiring metadata, logs, metrics, and runbook links for operations.

These defaults help users **get onto the golden path immediately** while shrinking the surface for misconfiguration. They do not replace threat modeling, data classification, or the owning team's ongoing responsibility.

### 1.1. Distinguishing Four Types of Decisions

| Type | Nature | Example | Can Users Override? |
|---|---|---|---|
| **Default value** | Pre-filled choice when no custom input is given | Small resource profile, internal network exposure | Yes, within supported bounds |
| **Recommendation** | Beneficial practice depending on use case | Recommending rolling rollouts for stateless APIs | Usually yes, after understanding trade-offs |
| **Guardrail / policy** | Rule checking and restricting risky behavior | Blocking privileged workloads in production | Only per policy and authorized roles |
| **Exception** | Approved departure from standard with justification, scope, and expiration | Workload requiring special kernel settings during legacy migration | Requires approval, audit, and named owner |

If every option is locked down, the platform fails to support valid edge-case workloads. If every policy is merely a suggestion, the organization cannot maintain a safe baseline. Design clear **customization boundaries** and surface explicit reasons whenever an option is blocked.

### 1.2. "Safe" Has Multiple Dimensions

Security is not the only dimension. A well-designed golden path balances defaults across:

- **Security:** identity, authorization, secrets, networking, runtime, artifacts.
- **Reliability:** readiness, timeouts, sensible retries, rollback, resource-appropriate backup/recovery.
- **Operability:** logs, metrics, alerts, service catalog, runbooks, and team owner.
- **Cost:** quotas, resource profiles, bounded autoscaling, TTL cleanup for test environments per policy.
- **Developer experience:** minimal unnecessary choices, actionable errors, verifiable execution.

For example, setting memory limits too low to save money can cause constant OOM restarts; setting an overly aggressive liveness probe can restart instances while they are still recovering. **Defaults need workload-appropriate evidence** and should be tuned using real-world usage telemetry.

## 2. Choosing Defaults by Use Case and Risk Classification

Avoid forcing one configuration onto every service type. User-facing APIs, queue workers, cron jobs, and internal tools have different operational profiles.

### 2.1. Defining Golden Path Profiles

Several input variables directly shape defaults:

| Variable | Examples | Impact |
|---|---|---|
| **Workload type** | HTTP API, worker, batch job | Health checks, telemetry, rollout, scaling |
| **Environment** | `dev`, `staging`, `production` | Access permissions, approvals, quotas, reliability |
| **Data classification** | `public`, `internal`, `confidential` | Networking, encryption, permissions, log retention |
| **Criticality tier** | Internal experiment vs. core business service | SLOs, on-call, availability, recovery |
| **Network exposure** | Internal vs. public | Authentication, ingress, WAF/rate limiting depending on architecture |
| **Dependent resources** | Database, queue, object storage | Secrets, backups, network policies, observability wiring |
| **Owning team** | `team-inventory` | Authorization, quotas, alert routing, audit |

In our scenario, **inventory-api** is an internal HTTP API handling internal-tier business data on a managed container platform. Defaults reflect those assumptions; they are not automatically suitable for highly regulated sensitive data or public internet services.

### 2.2. Starter Defaults Baseline

| Area | Proposed Default for `inventory-api` | Required Evidence |
|---|---|---|
| Ownership | Mandatory team owner from valid team directory | Catalog descriptor and requester permissions |
| Repository | Internal access, standard branch/review protections | Repo settings and permission checks |
| Template | Supported version with runnable sample tests | Template version, build, and test report |
| Network | Internal-only exposure matching declared needs | Service/ingress and live network policy |
| Identity | Dedicated workload identity, no default admin rights | Inspected service account and role bindings |
| Secrets | Referenced from secret store; no plaintext in repo/API | Secret references and repository scan |
| Container runtime | Non-privileged, non-root where runtime allows; drop Linux capabilities | Admission/policy result, manifest, workload status |
| Resources | CPU/memory requests/limits and quota matched to profile | Manifest and resource quota |
| Health | Semantic readiness; appropriate liveness/startup probes | Configured probes and smoke/health checks |
| CI/CD | Tests, scans, immutable artifacts, policy gates | Pipeline report, digest, deployment event |
| Observability | Structured logs, baseline metrics, optional traces | Dashboard and catalog link |
| Data/retention | No sensitive data in logs; policy-compliant retention | Telemetry pipeline config and read permissions |
| Production | Controlled rollouts, stricter guardrails than `dev` as needed | Release record, approval, rollout outcome |

This is **a design starting point**, not a blanket security guarantee for every system. The platform team must validate each default against actual runtimes, infrastructure, and threat models.

## 3. Designing Self-Service Contracts with Clear Defaults and Guardrails

Putting defaults only in the portal UI is insufficient. If users invoke the API or CLI directly, **the exact same policies** must apply.

### 3.1. Intent-Level Service Requests

Example manifest describing developer intent (this is an **illustrative IDP schema**, not a built-in Kubernetes resource):

~~~yaml
apiVersion: idp.example/v1
kind: ServiceRequest
metadata:
  name: inventory-api
spec:
  template: java-http-api
  templateVersion: "1.4"
  owner: team-inventory
  environment: dev
  workload:
    type: http-api
    profile: small
  exposure: internal
  dataClassification: internal
  capabilities:
    observability: standard
    deployment: rolling
~~~

Users supply only meaningful fields. The platform applies defaults and enforces policies, for instance:

- If network exposure is omitted, the internal profile is selected.
- If owner is missing, the request is rejected or the portal requires choosing a valid team.
- If resource profile is omitted, `small` is chosen within team quota.
- Requests for public exposure or elevated privileges pass through risk-appropriate review.
- Data classification and environment determine security, retention, and logging policies.

**Do not confuse silence with risk acceptance:** fields requiring explicit human confirmation—such as ownership, data classification, or public exposure—should never be guessed from a repository name.

### 3.2. Showing Effective Configuration After Applying Defaults

The portal/API should display the **effective configuration** intended to be applied, not just the raw fields entered by the user:

~~~json
{
  "service": "inventory-api",
  "owner": "team-inventory",
  "environment": "dev",
  "resolvedConfiguration": {
    "networkExposure": "internal",
    "resourceProfile": "small",
    "serviceAccountMode": "dedicated",
    "secretDelivery": "reference",
    "containerPrivilege": "restricted",
    "telemetryProfile": "standard"
  },
  "policyResults": [
    { "id": "owner-required", "result": "PASS" },
    { "id": "nonprivileged-workload", "result": "PASS" }
  ]
}
~~~

This JSON structure is also illustrative. Previews help users see what the platform decided on their behalf; for risky changes, show the **diff between desired and effective configuration**, the rationale, and required actions.

### 3.3. Enforcing Checks at Multiple Points with Consistent Meaning

~~~mermaid
flowchart TD
    Request["Developer declares request"] --> Schema["Schema + permission check"]
    Schema --> Defaults["Apply profile defaults"]
    Defaults --> Preflight["Pre-provisioning policy check"]
    Preflight --> Scaffold["Generate repo + template"]
    Preflight --> Provision["Provision via IaC / API"]
    Scaffold --> CI["CI: test + scan + policy"]
    Provision --> Runtime["Runtime / admission controls"]
    CI --> Deploy["CD / GitOps"]
    Runtime --> Deploy
    Deploy --> Observe["Observe and drift detection"]
    Observe --> Feedback["Feedback + update default versions"]
    Feedback --> Defaults
~~~

Policies must be enforced at **authoritative control points**. The portal warns early to improve UX; CI checks manifests and artifacts; admission or infrastructure controllers block invalid configs before application; monitoring catches operational drift. Never treat merely hiding an option in the UI as a security control.

### 3.4. Actionable Error Messages

A message saying "Policy denied" does not help developers fix the issue. Errors should include:

1. The violated rule and affected resource.
2. Current value vs. allowed values.
3. Remediation steps aligned with the golden path.
4. Link to concise documentation with examples and rationale.
5. Exception request instructions if permitted by policy, plus the decision owner.

**Example:**

~~~text
Cannot deploy inventory-api to production.
Rule: container-requires-nonroot
Current state: runAsNonRoot=false
How to fix: use an image supporting a non-root user;
            set securityContext.runAsNonRoot=true.
Documentation: /docs/golden-path/java-api/runtime-security
Exception: contact the security team via the published exception process.
~~~

The doc path here is a relative IDP example. Errors across the CLI, portal, and API must share consistent codes and meanings so developers do not have to learn three different rule sets.

## 4. Defaults in Templates: Generating Something Runnable and Safe

A solid template creates a supported layout, such as:

~~~text
inventory-api/
├── src/
│   ├── main/
│   └── test/
├── deploy/
│   ├── base/
│   │   └── deployment.yaml
│   └── overlays/
│       ├── dev/
│       ├── staging/
│       └── production/
├── .ci/
│   └── pipeline.yml
├── catalog-info.yaml
├── Dockerfile
├── README.md
└── docs/
    ├── quickstart.md
    ├── troubleshooting.md
    └── runbook.md
~~~

Exact filenames vary by organization. What matters is that responsibilities are easy to find: source code, tests, deployment, ownership, quickstart docs, and troubleshooting guides.

### 4.1. Decisions Best Embedded at Scaffolding Time

- **Repository:** generated from a tested template with required branch/review rules and explicit owner.
- **Build:** uses dependency locking or equivalent version pinning; avoids pulling arbitrary unpinned dependencies.
- **Code quality:** sample unit tests, formatting/linting, and local execution commands.
- **Container:** base images from trusted sources, minimizing privileges, filesystem access, and unnecessary packages.
- **Deployment:** runtime profile, resource requests/limits, health checks, identity, networking, and log wiring.
- **CI/CD:** secret/dependency/image scans, tests, artifact builds, and release linkage.
- **Observability:** metadata such as service name, environment, version; easily accessible dashboards and logs.
- **Documentation:** README linking to quickstart, verification steps, troubleshooting, and owner.

**Critical test:** every template version should be verified by **scaffolding a sample service from scratch**, running tests, building, provisioning a test environment, and confirming the first healthy deployment. Inspecting individual YAML or workflow files in isolation does not prove the path works end-to-end.

### 4.2. Illustrative Kubernetes Manifest Showing Runtime Defaults

Below is a partial **Deployment** for a Java HTTP API. It follows standard YAML/Kubernetes structure, **but is not a complete deployable manifest**: the image/digest is a placeholder, the application must implement the health endpoints, and teams must add Services, network policies, permissions/secrets, and environment-specific configuration.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: inventory-api
  namespace: team-inventory-dev
  labels:
    app.kubernetes.io/name: inventory-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: inventory-api
  template:
    metadata:
      labels:
        app.kubernetes.io/name: inventory-api
    spec:
      serviceAccountName: inventory-api
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.org/team-inventory/inventory-api@sha256:REPLACE_WITH_REAL_DIGEST
          imagePullPolicy: IfNotPresent
          ports:
            - containerPort: 8080
              name: http
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: "100m"
              memory: "256Mi"
            limits:
              cpu: "500m"
              memory: "512Mi"
          startupProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 10
            failureThreshold: 3
~~~

**Understanding the example's boundaries:**

- Image and digest must be replaced with an actual built and scanned artifact. Placeholder values cannot run.
- UID `10001` and filesystem settings work only if the image and application run cleanly under that UID. Apps needing temporary file writes require a **least-privilege writable volume** rather than arbitrarily disabling read-only root filesystems.
- Mounting a Kubernetes API token is often unnecessary; when a workload genuinely queries the Kubernetes API, grant a dedicated service account and minimal RBAC.
- **Readiness** signals ability to serve traffic; **liveness** should detect only states requiring a container restart; **startup** prevents premature restarts during boot. Avoid tying liveness tightly to a downstream dependency so every instance does not restart when a dependency blips.
- Initial requests/limits are starting baselines; tune them against observed load. Shared profiles do not prove capacity under production traffic.
- Security contexts reduce risk, but do not replace network policies, secret management, cluster/node hardening, artifact scanning, or data controls.
- Complete Services/NetworkPolicies, authorized deployer accounts, and live admission checks are required. Network policies take effect only if the cluster networking layer enforces `NetworkPolicy`.

### 4.3. Software Supply-Chain Security Defaults

A starter pipeline should cover these layers:

| Stage | Default | Evidence |
|---|---|---|
| Pull request | Lint, unit tests, and secret scan | Report tied to commit |
| Dependencies | Version pinning, policy-based risk checks | Dependency report and gate outcome |
| Build | Artifact built on a trusted pipeline | Build ID, commit, artifact digest |
| Publish | Authorized registry, restricted write permissions | Artifact metadata and publish event |
| Deploy | Reference artifact by digest; manifest passes policy gates | Deployment history and admission result |
| Post-deploy | Readiness/smoke tests and telemetry | Health outcome, logs/dashboard |
| Upgrades | Changelogs, migrations, version support | Current version and upgrade state |

**SBOMs (software bills of materials)** and artifact provenance metadata aid component and build tracing. Generation, signing, and verification must match the organization's actual supply-chain capabilities; having an SBOM file alone does not make an artifact secure.

### 4.4. Secrets and Access Permissions

A golden path should:

- Accept **secret references**, avoiding plaintext secrets in service creation payloads wherever unnecessary.
- Use scoped identities or short-lived credentials; prefer workload identity where supported by the platform.
- Separate permissions for service creators, log readers, production deployers, and CI automation identities.
- Scope secret access strictly by service and environment.
- Never log sensitive values in pipeline logs, API outputs, catalogs, or example docs.
- Provide workflows to rotate/revoke credentials and respond to suspected secret exposure.

In some environments, secrets are synced or mounted at runtime. No single mechanism fits every organization; verify secrets remain protected in transit, at rest, in use, and in backups and telemetry.

## 5. Networking, Resource, Reliability, and Cost Defaults

### 5.1. Internal Networking as a Sensible Default for Most Services

For an internal `inventory-api`, start with:

- Endpoints reachable only on appropriate internal networks, never auto-exposed to the public internet.
- Ingress restricted to authorized callers; egress limited to approved dependencies.
- Authentication/authorization at the appropriate layer, even for internal-network services.
- Policy-driven review and risk checks for any exposure change.

**Note:** "running internally" does not mean "every call is trusted." Under deny-by-default policies, explicitly allow DNS and required connections; otherwise the app may fail to reach its database or service discovery. Good hands-on docs must explain how to diagnose these network blocks.

### 5.2. Resource Profiles Instead of Dozens of Low-Level Knobs

Developers choose profiles such as **small**, **medium**, or **high-memory**. The platform maps them to requests/limits and quotas. Additionally:

1. Explain what workload scale each profile targets as a starting point.
2. Display effective CPU/memory and remaining quota.
3. Allow adjustments within policy boundaries.
4. Monitor CPU throttling, OOM events, latency, queue lag, and post-deploy cost.
5. Recommend resizing based on observed load evidence.

Experimental tasks can use TTLs/quotas to avoid orphaned resources, whereas deleting resources holding data or critical dependencies must remain guarded.

### 5.3. Workload-Appropriate Health and Retry Policies

- APIs typically need **readiness** before taking traffic and conservative **liveness** checks to avoid restart loops.
- Workers need checks verifying message consumption/processing and queue health rather than relying purely on HTTP probes.
- Retries toward dependencies require timeouts, backoff, jitter where appropriate, retry caps, and clear understanding of business idempotency.
- For breaking changes or database migrations, rolling back app code does not revert data; maintain explicit migration and recovery plans.

**Trustworthy defaults** are values backed by clear rationale and real validation, never arbitrary settings copied from old projects.

## 6. What Does Verifiable Hands-On Documentation Mean?

Instructions saying "create a repo, run the pipeline, and check logs" sound helpful, yet newcomers still end up guessing: where to create it, which permissions are required, what success looks like, and where to look when things fail.

**Verifiable documentation** turns prose instructions into an **experience contract**:

- **Prerequisites:** tools, versions, permissions, test data, resources, and safety limits.
- **Concrete actions:** UI, API, or CLI steps with real parameters or clearly explained placeholders.
- **Expected outcomes:** observable files, states, HTTP responses, pipeline events, endpoints, or dashboards.
- **Independent checks:** commands, APIs, dashboards, or statuses sufficient to verify the step just performed.
- **Pass/fail criteria:** readers know definitively whether to proceed or remediate.
- **Troubleshooting paths:** common errors, root causes, re-verification steps, and support channels.
- **Version context:** exact template, runtime, CLI, API, and platform versions against which the guide was tested.

The core principle is that readers can **follow along, compare reality against expected outcomes, and resolve failures**, rather than looking at a static screenshot that worked once in the past.

### 6.1. Documentation Types Serving Different Questions

| Documentation Type | User's Question | Appropriate Format |
|---|---|---|
| **Tutorial / quickstart** | "I'm new to this platform—how do I create my first service?" | A short end-to-end flow to a working result |
| **How-to** | "How do I add a database or change resource profiles?" | Focused steps solving a specific task |
| **Reference** | "What values does this API field accept and what are its defaults?" | Schemas, constraints, request/response examples, error codes |
| **Explanation / architecture** | "Why must we use secret references or image digests?" | Purpose, principles, trade-offs, and limits |
| **Runbook / troubleshooting** | "What do I do if the service isn't ready or CI fails?" | Symptoms, diagnostics, safe actions, escalation |

Small features do not always need five separate pages, yet you should still separate needs for **learning**, **doing**, **looking up**, and **recovering**. Within a golden path, quickstarts should link straight to relevant reference and troubleshooting sections rather than forcing readers to hunt through general docs.

### 6.2. "Docs as Code" and Sources of Truth

Documentation should have **owners, versions, change history, and reviews** just like code. For example:

- READMEs and quickstarts live alongside templates or in version-controlled doc repositories.
- API schemas are generated or synced directly from live contracts where possible.
- Configuration examples are exercised in template tests to prevent drift.
- Links to catalog, pipelines, and dashboards are generated from metadata instead of fragile hard-coded URLs.
- Policy error messages link directly to sections explaining the exact error code.
- Changelogs specify which versions alter defaults or require migrations.

If a template changes, a health endpoint is renamed, or CLI syntax shifts, the release process must flag affected doc pages and require re-verification. **Documentation cannot follow a lifecycle completely detached from golden path versions.**

## 7. Designing a Self-Service Verifiable Quickstart

Below is a **verifiable quickstart template** for `inventory-api`. It demonstrates the required tutorial structure; real portal names, URLs, and CLI contracts vary by organization. `.example` domains are placeholders unreachable in live environments.

### 7.1. Define Goal and Prerequisites

**Goal:** Using a developer account authorized for `team-inventory`, create a Java HTTP API with a `dev` environment and verify the first deployment is **healthy**. The lab finishes when the repo exists, CI passes, an artifact is published, deployment is ready, the health endpoint responds, and observability links work.

**Prerequisites:**

1. Organization SSO account with permission to create services under `team-inventory`.
2. Access to the developer portal, Git, pipelines, and the supported `dev` environment.
3. Git, a terminal capable of running the example commands, and the JDK version required by the template; local builds use the Maven Wrapper included in the repository.
4. Sufficient quota for a `small` profile.
5. Prepared inputs: service name, owner, `internal` data classification, `internal` exposure.
6. Never use real credentials or customer data in this walkthrough.

**Scope boundaries:** this guide targets `dev`; production requires separate promotion/approval and checks. Readers are not expected to manually edit namespaces/RBAC or handle sensitive credentials.

### 7.2. Step 1 — Bootstrap from the Portal

1. Open the organization's developer portal.
2. Select the **Java HTTP API** golden path; check the description and confirm the template version is supported.
3. Enter **inventory-api**, owner **team-inventory**, profile **small**, exposure **internal**, and data classification **internal**.
4. Open the resolved configuration preview. Confirm owner, no public ingress, dedicated identity, resource profile, and default telemetry.
5. Click Create and save the **operation ID** or progress URL.

**Expected result:** the operation page shows steps transitioning **VALIDATING → PROVISIONING → BOOTSTRAPPING → READY**, or equivalent platform states. On failure, it displays the step name, error code, and remediation link. Do not re-submit creation before checking the current operation.

**Verification:** locate **inventory-api** in the service catalog and verify owner `team-inventory`, repository link, and `dev` environment. Docs should show exactly where these links appear in the real product UI.

### 7.3. Step 2 — Verify Source Code Locally

From the newly created repository, run the illustrative commands below. Replace **REPO_URL** with the real URL from the catalog; assume the template uses Maven Wrapper and Spring Boot:

~~~bash
git clone REPO_URL inventory-api
cd inventory-api
./mvnw test
~~~

**Expected result:** Maven runs unit tests and exits with code **0**, zero test failures. If the template uses a different runtime or build tool, the golden path must supply the exact commands for that template rather than leaving readers to guess.

Start the sample application when template docs confirm it runs without external environment dependencies:

~~~bash
./mvnw spring-boot:run
~~~

In another terminal, check the health endpoint promised by the template:

~~~bash
curl --fail-with-body --show-error http://localhost:8080/readyz
~~~

**Expected result:** HTTP **200** from the readiness endpoint with body matching the template contract. Depending on `curl` version, `curl -f -sS` can check HTTP status; on Windows PowerShell where `curl` aliases differ, organization docs should specify the exact executable or equivalent HTTP client command.

**Verification:** `curl` exits **0**, the app stays running, and tests pass. If the sample app requires a database the developer does not have locally, the quickstart must provide a local test dependency or local profile rather than promising a runnable command that fails to start.

### 7.4. Step 3 — Push a Change Through CI

Make a small change to the sample endpoint and its unit test, then open a pull request.

**Expected result:**

- The PR displays test and policy check jobs with clear statuses.
- Failed jobs point to the failing test, file, or violated condition rather than simply saying "pipeline failed."
- Once mandatory gates pass and the PR is merged per permissions, the pipeline builds an artifact.
- The artifact has a **digest** linked to the commit SHA and build ID.

**Verification:** open the pipeline from the service catalog and verify the commit matches the PR and artifact record. If a gate blocks, inspect the report before trying to deploy; never bypass checks just to finish a tutorial.

### 7.5. Step 4 — Verify the `dev` Deployment

Once CI/CD finishes, check the deployment view for `inventory-api`.

**Expected result:** rollout completes, image digest matches the built artifact, workload is ready, smoke tests pass, and the deployment has an ID. The catalog page shows links to the endpoint and logs.

If the organization grants read-only Kubernetes access, illustrative commands like the following can be used. **Requiring `kubectl` access is not mandatory**; the portal should provide equivalent verification.

~~~bash
kubectl -n team-inventory-dev get deployment inventory-api
kubectl -n team-inventory-dev rollout status deployment/inventory-api --timeout=180s
kubectl -n team-inventory-dev get pods -l app.kubernetes.io/name=inventory-api
~~~

**Passing criteria:** `rollout status` completes cleanly; ready replicas match configured count; pods are not crash-looping. If not, check deployment events/logs or open the linked progress view. Note: namespace and access assumptions are illustrative; real deployment docs should reflect exact values produced by the self-service API.

### 7.6. Step 5 — Verify Secure Defaults

Do not rely solely on a green "Compliant" badge. Inspect both **desired configuration evidence** and **live runtime state**.

For example, users with Kubernetes read access might inspect:

~~~bash
kubectl -n team-inventory-dev get deployment inventory-api -o yaml
kubectl -n team-inventory-dev describe deployment inventory-api
~~~

Compare against the organization's published baseline: dedicated service account; proper permission policies; security context; requests/limits; probes; image digest; service/owner/environment labels; no plaintext secrets in generated manifests.

**Caution:** reading the `Deployment` manifest alone does not prove complete safety. Cross-check admission/policy results, RBAC, network policies, secret permissions, provenance, and live runtime state. Users without cluster access should be able to view an aggregated traceable verification report instead of needing admin rights just to finish the quickstart.

### 7.7. Step 6 — View Telemetry and Prove Observability

From the catalog entry, open the `dev` dashboard for `inventory-api`. Send a test request to the service endpoint.

**Expected result:**

- Dashboard identifies the right service and environment.
- Request/latency/error or relevant workload signals appear.
- Logs can be filtered for the time window just exercised.
- Trace links appear when tracing is enabled and the request is sampled.
- A deployment event marks the artifact/version.
- Owner and runbook are visible.

**Passing criteria:** readers not only confirm a dashboard exists, they locate signals generated by their own action. If tracing uses sampling and a single request trace is missing, docs should explain how to generate suitable test traffic or verify instrumentation via other signals.

### 7.8. Step 7 — Finish and Clean Up Test Resources

Quickstarts should clearly identify created resources, cost owners, TTLs (if any), how to retire, and how to delete **within the experimental `dev` scope**. Never carelessly instruct users to delete namespaces or databases that could hold other teams' resources.

**Expected result:** readers know how to verify decommission status or automatic expiration dates, and where to inspect remaining quota/cost. If the quickstart generated test data, docs must specify safe scoped cleanup.

## 8. Writing Verifiable Acceptance Criteria

A requirement like "the service has strong security" is too vague. Convert it into criteria specifying **check method, evidence, owner, and remediation on failure**.

| Goal | Pass Criterion | Verification Method | On Failure |
|---|---|---|---|
| Ownership | Valid owner linked to team | Catalog descriptor and permission check | Require selecting/fixing owner |
| Network | No unintended or policy-violating public endpoint | Ingress + network policy / effective exposure config | Block provisioning, guide exposure choice |
| Secrets | Zero plaintext secrets in Git/templates/API outputs | Repo scan and response inspection | Block and run leak response if found |
| Runtime | Complies with privilege and security context policies | Admission report and live state check | Explain rule and exact fix |
| Quota | Resources within team limits | Quota/policy check and runtime check | Pick smaller profile or request increase |
| Tests | Mandatory test suite passes | CI report linked to commit | Block release publishing |
| Artifact | Immutably identified artifact traced to commit | Registry metadata and pipeline record | Block promotion to next environment |
| First deployment | Ready and smoke test passes | CD record and health/smoke output | Surface logs/events, safe retry |
| Observability | Signals carry correct service/env/version | Dashboard/log/trace query | Check export/instrumentation config |
| Documentation | Quickstart steps pass against current template | Automated hands-on CI and periodic review | Block docs/template release on critical breakage |

**Prefer independent evidence where possible.** For instance, template tests verify `runAsNonRoot` is set to `true`; admission verifies the manifest is permitted; runtime and telemetry confirm the workload actually runs. A screenshot of desired config alone does not prove live state.

## 9. Making Documentation Machine-Testable

Not every UI click is easy to automate, yet the core mechanics of a quickstart can be wired directly into the golden path's own CI.

### 9.1. Automated Checks to Include

1. **Syntax checks:** Markdown linting, internal link checks, heading hierarchy, and code fences.
2. **Snippet checks:** runnable commands or snippets executed in suitable environments; never treat pseudocode as executable.
3. **Configuration checks:** schema validation for manifests and policy tests covering both allowed and blocked inputs.
4. **Scaffold integration test:** generate a new sample repo using the template and run the quickstart's build/test commands.
5. **Deployment smoke test:** spin up an isolated test environment, deploy, wait for readiness, and verify the endpoint.
6. **Observability verification:** confirm service/env metadata and at least one expected signal arrive in telemetry.
7. **Link checks:** validate reachable system links and internal links without breakage; use authorized checks for SSO-protected pages.
8. **Version compatibility:** ensure quickstart matches published CLI/API/template versions; breaking changes must update docs in the same release.

Separate **fast per-PR checks** from **resource-intensive integration checks** run in test environments before release. Commands that create or delete resources must run in isolated sandboxes using least-privilege accounts and strict time/cost limits.

### 9.2. Positive and Negative Tests

Testing only "the happy path works" is not enough for a golden path. Verify that unsafe requests are rejected at the right checkpoints.

Example intent-based test matrix:

| Test Case | Input Data | Expected Outcome |
|---|---|---|
| Standard service creation | Valid owner, internal exposure, `small` profile | Repo, catalog, environment, healthy first deploy |
| Missing owner | Required owner omitted | Coded error naming the missing field |
| Unauthorized team | User lacks permissions for chosen owner | Blocked prior to provisioning |
| Quota exceeded | Profile exceeds remaining limit | Reports quota details and adjustment path |
| Policy-violating public request | Exposure disallowed by data classification | Rejected with policy explanation |
| Privileged workload | Manifest attempts privileged run in restricted env | Admission/policy rejects, no deployment |
| CI test failure | Change breaks unit test | Artifact not published for release |
| Readiness failure | App violates health contract | Not marked healthy; provides diagnostic links |
| Missing telemetry metadata | Lacks `service.name`/`environment` | Observability check warns and pinpoints gap |

**Negative tests must run in sandboxes/test environments**—never intentionally deploy hazardous workloads to production just to prove a policy blocks them.

### 9.3. Vendor-Neutral Contract Pseudo-Tests

An automated test can be described in pseudocode:

~~~text
given:
  user = team-inventory-member
  request = java-http-api, exposure=internal, profile=small

when:
  create_service(request)

then:
  operation reaches READY within agreed test timeout
  catalog entry exists with owner=team-inventory
  repository builds and unit tests pass
  effective_policy_results contain no blocking violations
  first_deployment reaches HEALTHY
  deployed_artifact_digest matches CI artifact
  health endpoint returns successful response
  dashboard resolves to the same service/environment

and_when:
  request exposure=public under a forbidden policy

then:
  API rejects request with a specific policy code
  no public ingress is created
  response links to actionable documentation
~~~

These calls describe **testable behaviors**, not a specific vendor API. In real systems, implement them using appropriate test frameworks, CLIs, and APIs. The key is measuring the user's expected outcome, not just unit-testing a template renderer.

## 10. Resolving Common Failures Through Better Documentation

A troubleshooting page should be organized by **observable symptoms** and give users safe stopping points.

| Symptom | Check First | Remediation |
|---|---|---|
| Cannot create service | Owner, permissions, name collision, quota, policy results | Fix inputs or follow permission request guide |
| Creation task hangs | Operation ID, current step, timeout, provider status | Track progress and contact owner if overdue; avoid duplicate submissions |
| Repo created, CI fails | Build logs, test reports, JDK/dependency versions | Run matching tests locally; fix code or template |
| Build passes, image not published | Registry permissions, scan gates, artifact metadata | Inspect gate failure; never bypass without approval |
| Pod not ready | Events, image pull, startup logs, readiness probe, dependencies | Fix config or app; adjust probes only with evidence |
| Service cannot reach database | Network policies, identity, DNS, secret references, endpoints | Check provisioned path permissions/network; avoid overly broad rules |
| Logs missing | Service/env labels, collector agent, read permissions, time range | Verify telemetry export and permissions; use catalog log link |
| Traces missing | Instrumentation, sampling, collector, correct time window | Send test traffic or check metrics/logs |
| Rollout fails post-deploy | Deployment events, error rate, startup, migrations | Halt rollout / roll back per runbook and ownership |
| Docs do not match new CLI | Template/version and doc verification timestamp | Match doc version, file issue, block doc-less releases |

To avoid diagnostic loops, order steps logically. For an unready pod: check image and events → startup logs → probe endpoint → required dependencies → network/permissions. Never tell developers to delete and recreate the entire service unless there is clear evidence provisioning itself is broken.

### Troubleshooting Entry Template

~~~text
Symptom:
  inventory-api deployment does not reach READY state.

Scope:
  Java HTTP API template, dev environment.

Checks:
  1. Inspect deployment status and events.
  2. Inspect startup container logs.
  3. Verify readiness/startup probe port, path, and timing.
  4. Verify image digest and essential dependencies.

Common causes:
  /readyz endpoint not yet implemented, app startup too slow,
  image pull failure, or misconfigured dependency.

Fix:
  Resolve confirmed cause; retry/redeploy via supported workflow.
  Do not disable probes or widen permissions just to turn status green.

Passes when:
  Deployment is ready, smoke tests pass, and dashboard shows signals.

Escalation:
  Owning service team for application bugs;
  platform team for provisioning/runtime/telemetry failures.
~~~

Each troubleshooting section should link to **concrete evidence** and recovery mechanisms rather than merely saying "contact an administrator."

## 11. Versioning, Exceptions, and Keeping User Promises

### 11.1. Versioning Defaults and Change Processes

Defaults must be version-controlled; if changed silently, identical creation actions can yield vastly different configurations.

For each golden path version, publish:

- Compatible template version, runtime/base image policy, CI pipeline contract, and API schema.
- Applied policy baseline and resource profiles.
- Changes affecting permissions, networking, secrets, deployment, and observability.
- Support window, end-of-support date if known, and upgrade path.
- Quickstart documentation and last-verified date/version.

**Previously generated repositories do not auto-update to match new templates.** Platform teams need migration tooling such as upgrade PRs, configuration diff checkers, or versioned guides. When a security fix must reach older services, track rollout and notify owners explicitly rather than assuming updating the template is sufficient.

### 11.2. Exception Request Workflow

When requirements genuinely diverge from standards, an exception record should capture:

| Item | Question |
|---|---|
| Target | Which service, team, environment, and resources? |
| Rule | Which policy must differ and why? |
| Risk | What is the impact and what mitigations apply? |
| Ownership | Who is accountable and who approves? |
| Expiration | Does the exception have a review/expiry date? |
| Evidence | How are auditing, monitoring, and extra tests handled? |
| Return to standard | When and how can it rejoin the normal golden path? |

The portal can link users straight to the exception flow from policy error messages. Track recurring exceptions: when multiple teams share the same need, it signals a gap in the golden path or the need for a new supported profile.

### 11.3. Documentation Maintenance Ownership

The **platform team** owns the accuracy of quickstarts, templates, policy explanations, and portal/API integrations. **Development teams** own business documentation and service-specific runbooks. **Security/operations teams** assist with policy and incident-response reviews.

Any default change affecting the user journey must trigger a review of corresponding docs. Critical pages need an owner, version, verification history, and feedback channel. Avoid vague "recently updated" timestamps in place of proof that docs were tested against the current template.

## 12. Measuring Effectiveness of Defaults and Hands-On Docs

Page-view counts do not prove documentation works. Measure **whether users finish the job** and **whether created services meet the baseline**.

| Metric | Suggested Measurement | Meaning |
|---|---|---|
| **Time to first healthy deployment** | Valid request to first deployment passing health/smoke checks | Measures time to real developer value |
| **Self-service completion rate** | Valid requests finished without tickets / total valid requests | Measures self-service maturity |
| **Quickstart completion rate** | Walkthroughs reaching final criteria / tracked valid starts | Checks whether instructions actually lead to success |
| **Documentation failure points** | Steps with highest failures, support tickets, or drop-offs | Pinpoints sections needing repair |
| **Policy violation rate** | Share of requests/manifests blocked by policy and causes | Separates confusing UX from real exception needs |
| **Template conformance** | Share of new services meeting baseline with valid owner/metadata | Checks defaults are enforced |
| **Drift / remediation time** | Time to detect and fix significant baseline drift | Measures sustained post-creation safety |
| **Docs freshness** | Share of critical docs still passing against supported versions | Reduces stale guidance |
| **Developer satisfaction** | Post-walkthrough surveys and interviews plus support data | Captures clarity, usability, and trust |

Segment by runtime, template version, environment, experience level, and workload type. Do not mix internal dev API creations with strictly gated production setups when averaging completion times.

**Do not optimize purely for "compliant on paper":** if every team needs exceptions or manually edits dozens of files post-scaffold, the defaults likely misalign with real needs. Combine policy telemetry, tickets, completion times, and direct interviews.

## 13. Common Design Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Defaults enforced only in portal UI | CLI/API callers bypass them | Enforce at API and authoritative control planes |
| One resource profile for all workloads | Under-provisioned crashes or wasted capacity | Classify use cases and provide explained profiles |
| Copying `securityContext` without app testing | Pods fail on permissions or temp-file writes | Run end-to-end template tests with real images |
| Assuming "internal" needs no auth | Lateral access risk across systems/teams | Apply auth and data protection per threat model |
| Screenshot-only documentation | Impossible to copy/test; stales quickly | Provide runnable commands, outputs, checks, and versions |
| Unexplained placeholders | Learners copy commands and hit avoidable errors | Document every placeholder, sample output, and condition |
| Docs promising `READY` at repo creation | Users misinterpret readiness | Define DoD per lifecycle stage |
| Lacking negative tests | Policies are claimed rather than proven | Test invalid inputs in isolated sandboxes |
| Disabling policies on failure | Risks leak from `dev` to `production` | Fix root causes; require approved/audited exceptions |
| Updating templates without testing docs | Quickstarts diverge from live behavior | Gate doc verification inside release pipelines |
| Counting repo creations only | Hides downstream blockers | Measure from request to first healthy deployment |
| No owner for docs or golden path | Broken guides stay unfixed | Assign owners, review schedules, backlogs, support channels |

## 14. Checklist for Publishing a Golden Path with Secure Defaults

### Checking Defaults

- [ ] Use case, workload type, environments, and risk tier are clearly defined.
- [ ] Effective defaults table is published; users know what can be customized vs. what policies block.
- [ ] Owner, requester permissions, quota, and data classification are validated pre-provisioning.
- [ ] Template generates a repo with tests, CI/CD, deployment descriptors, catalog metadata, and runbook.
- [ ] Security/runtime defaults have been tested against real images and apps, not just reviewed as YAML.
- [ ] Secrets are delivered via supported mechanisms; zero plaintext secrets in Git, API outputs, or logs.
- [ ] Permissions, networking, resources, health checks, and rollouts are enforced at authoritative layers.
- [ ] CI produces test reports, scans, and artifact digests; CD deploys verified artifacts only.
- [ ] Catalog links directly to dashboards, logs, deployments, and owners.
- [ ] An exception mechanism exists with approvers, audits, scope, and expiration when needed.

### Checking Hands-On Documentation

- [ ] Quickstart states goal, prerequisites, and supported versions.
- [ ] All placeholders are explained; zero real credentials appear.
- [ ] Every step includes concrete actions, expected outcomes, and self-verification checks.
- [ ] Common errors, diagnostics, and escalation paths are documented.
- [ ] Guides show how to verify secure configurations and live deployment state.
- [ ] Positive and negative tests exist in isolated test environments.
- [ ] Runnable snippets/commands are tested automatically where feasible.
- [ ] Docs, templates, APIs/policies, and versions release together.
- [ ] Safe scoped cleanup and cost-control procedures are included for test resources.
- [ ] Completion metrics and user feedback loops drive continuous improvement.

## 15. Self-Check Practical Exercises

### Scenario A — Secure Defaults

A team wants to build a worker consuming queue events to update inventory. They use the HTTP API golden path, delete the readiness probe, and request read access to the entire secret store "to move faster."

Redesign this request using a **worker golden path**:

1. Propose required inputs, defaults, and policies for queue, owner, identity, resource profile, secret references, and environment.
2. Specify worker-appropriate health signals (queue lag, processing duration, retries/dead-letter, connectivity) and explain why HTTP readiness should not be forced mechanically.
3. Write three negative tests: missing owner, exceeded quota, overly broad secret access request.
4. Show how error messages can help developers fix the configuration without requesting admin access.
5. Identify evidence proving the worker safely consumes and processes a test message.

### Scenario B — Turning Documentation into Verifiable Evidence

A README currently reads: "Run build, deploy to dev, check dashboard." Rewrite it into a quickstart including:

- Prerequisites and template version.
- Concrete commands or actions for build, test, and deployment.
- Expected results and pass/fail criteria per step.
- Two common errors with root-cause checks.
- One runtime policy check and one telemetry verification step.
- Test environment cleanup and a way to report stale documentation.

**Passing criteria:** a newcomer has enough detail to go from start to a healthy running service, can explain why the configuration is safe, and knows what to do if live results differ from docs.

## Conclusion

In an **Internal Developer Platform** run as an internal product, a golden path must deliver **enforced, verified secure defaults** alongside **documentation guiding users to self-verifiable outcomes**. The service catalog, templates, self-service APIs, provisioning, CI/CD, guardrails, and telemetry must all share consistent contracts and metadata. Sound defaults spare developers repetitive decisions; sound documentation empowers independence and recovery. Both require owners, versioning, automated testing, and user feedback to remain reliable as needs, tools, and systems evolve.
