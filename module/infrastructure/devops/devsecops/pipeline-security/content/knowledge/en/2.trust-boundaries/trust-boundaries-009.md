# Transitive Permissions When a Job Calls a Higher-Privilege Component

## Objectives and Scope

In a CI/CD pipeline, a job may call a reusable workflow, action, plugin, runner service, build service, artifact signing service, or deployment API. The invoked component sometimes holds higher privileges than the calling job. In that situation, the trust boundary no longer sits solely at the direct call: privileges can be forwarded, inherited, or exercised on behalf of the caller across multiple layers.

This lesson analyzes **transitive permissions** within the **DEVSECOPS_PIPELINE_SECURITY** module. The focus is how a low-privilege job can indirectly exercise the privileges of a higher-privilege component, even when the job itself holds no direct credentials or permissions. This is a critical software supply chain risk because it can turn a check step, a third-party action, or an untrusted input into an access path to registries, signing keys, or production environments.

After completing this lesson, learners can:

- Distinguish a job's direct permissions from the effective permissions it can exercise through other components.
- Recognize delegation patterns, credential inheritance, and components acting as deputies.
- Map call graphs and trace permissions across multiple trust boundaries.
- Assess risks when low-privilege jobs invoke high-privilege workflows, actions, runners, or services.
- Design delegation mechanisms with explicit scope, lifetime, identity, and purpose.
- Verify through negative tests, logs, and audit evidence that permissions are not expanded beyond policy.

## 1. What Are Transitive Permissions?

### 1.1. Direct Permissions vs. Effective Permissions

A job may be granted only source code read permission. Yet that job might call an internal service that holds registry write permission. If the service accepts every request from the job and executes using the service's own identity, the job can cause the service to write artifacts even though the job itself lacks registry write permission.

In this scenario:

- **Caller:** the job sending the request.
- **Callee:** the workflow, action, service, or API receiving and handling the request.
- **Principal:** the identity the system uses for authorization decisions.
- **Credential:** the token, key, certificate, or authentication material representing the principal.
- **Capability:** a specific permission to perform an action on a resource.
- **Direct permissions:** permissions granted to the job itself.
- **Transitive permissions:** the job's ability to achieve an action through another component holding higher privileges.

Transitive permissions are not inherently a bug. A test job may ask a service to store results, or a build job may ask a signing service to attest provenance. The problem arises when the called component fails to restrict actions according to the caller's identity, purpose, and data.

You must evaluate the job's **effective permissions**—all actions the job can cause the system to take directly or indirectly. Checking only the job's declared permission block is insufficient.

### 1.2. The Privileged Deputy Model

A higher-privilege component can become a *confused deputy* when it uses its own privileges to fulfill a caller's request without verifying whether the caller is authorized to perform that action.

Example:

1. A test job holds only repository read permission.
2. The job calls an internal action named `publish-result`.
3. That action fetches a service account credential with package write permissions.
4. The action takes the package name and artifact content from the job.
5. The action writes the package as requested without checking build origin or release authorization.
6. The job has caused a package to be written using the service account's privileges.

The job did not need to steal a token. It only needed to control the inputs accepted by the deputy.

This pattern can occur across many layers:

- Reusable workflows invoked from another workflow.
- Actions or plugins running inside the same environment as the job.
- Runner services with internal network access or secrets.
- Build services receiving commands from jobs and using dedicated service accounts.
- Artifact signing services signing data supplied by the caller.
- Deployment controllers deploying upon pipeline request.
- API gateways or brokers exchanging caller tokens for different credentials.

### 1.3. Transitive Permissions Across Multiple Layers

Privileges can propagate across a chain of calls:

```mermaid
flowchart LR
    A["Test job<br/>Code read access"] -->|"Calls request"| B["Reusable workflow"]
    B -->|"Uses service identity"| C["Build / publish service"]
    C -->|"Has write access"| D["Artifact registry"]
    D -->|"Selected artifact"| E["Deployment service"]
    E -->|"Has deploy access"| F["Production"]
```

In this diagram, the initial job has low privileges yet can affect production if downstream components overly trust its inputs. Every arrow is a boundary requiring authentication and authorization rules.

Distinguish three aspects:

1. **Ability to call:** the caller can connect to or launch the component.
2. **Ability to request:** the caller can send a particular operation type or data payload.
3. **Authority to execute:** what the called component can do using its own identity.

Allowing a job to call a service does not equate to allowing the job to request every operation the service supports.

## 2. Mechanisms That Propagate Permissions

### 2.1. Credentials Inherited from the Execution Environment

Many components execute directly inside the job's process or environment. They can read environment variables, credential files, sockets, workspaces, or tokens issued to the job.

Examples:

- An action runs scripts on the same runner and accesses environment variables injected into the step.
- A plugin uses a token configured at the job level.
- A build container mounts the Docker socket or a credential directory.
- Child scripts inherit the entire environment of the parent process.
- A deploy tool automatically discovers default credentials present on the runner.

In such cases, invoking an external action or script can expose the job's privileges to code the caller does not fully control.

Inspect permissions readable from the environment, not just permissions explicitly declared in the step configuration. In particular, runner credentials or cloud instance metadata can create unintended effective privileges.

### 2.2. Forwarded or Exchanged Tokens

A job may send a token to an intermediary service. That service verifies the token and exchanges it for another token or credential with a different scope.

Token exchange can be safe when:

- The source token is thoroughly authenticated.
- The target token represents only the authorized identity and purpose.
- Audience and recipient are tightly bounded.
- Scope, resources, and lifetime are narrowed.
- The service logs the link between the original principal and the issued credential.

Risk arises if the service checks only that the token is valid without checking whether the issued token represents the right caller and authorized action. A validly signed token can still be misused out of context.

Do not forward broad-privilege tokens across multiple jobs or services. When a downstream component needs specific access, issue a dedicated capability for that operation and constrain its duration.

### 2.3. Service Identities and Service Privileges

A service often executes operations using its own service account. The caller may lack direct access to the resource, while the service holds access.

This is common in:

- Package publishing services.
- Image building or container build services.
- Artifact signing services.
- Secret manager proxy services.
- Deployment controllers.
- Release creation or manifest update systems.

The service must distinguish **its own identity** from the **caller's identity**. The service's credential only proves the service has technical access to the resource; it does not prove the caller is allowed to request every action that credential supports.

If the service loses caller context, audit layers may record only the service account, losing track of which user or job initiated the request.

### 2.4. Reusable Workflows and Actions

Reusable workflows standardize processes, yet they also create delegation boundaries. A called workflow may run with token permissions, secrets, or environments provided by the caller.

Points to examine:

- Which workflows is the caller permitted to invoke?
- Is the workflow pinned to an immutable version?
- Which token permissions are passed in?
- Are secrets passed explicitly by name or inherited wholesale?
- Does the workflow accept inputs controlled by pull requests or untrusted branches?
- Does the workflow itself call higher-privilege components?
- Are calling source, repository, ref, and environment verified before performing sensitive actions?

For actions, remember that action code runs inside the runner context. If a job holds a write token or secret, an untrusted action can exercise those privileges even if the action declares no separate permissions of its own.

Do not treat an internal action name or workflow name as proof of trustworthiness. Inspect source code, version, runtime permissions, dependencies, and input handling.

### 2.5. Runners, Sockets, and Shared Resources

A runner can hold broader privileges than the running job, such as internal network access, the Docker daemon, cloud credentials, or shared directories.

A job may invoke tools on the runner to request actions it was not directly granted. For instance, if a job can control a privileged Docker daemon on the host, container boundaries may fail to protect the host. If multiple jobs of differing trust levels share workspaces or writable caches, later jobs may consume data planted by earlier jobs.

Resources to inspect:

- Docker sockets and container runtimes.
- Credential helpers and cloud config files.
- Instance metadata or token-issuing endpoints.
- Workspaces, volumes, caches, and temporary directories.
- Background processes and long-running daemons.
- Internal network connectivity.
- OS accounts and sudo privileges.
- Intermediate artifacts and files used by subsequent jobs.

Ephemeral runners grouped by trust level and destroyed after each job reduce the chance of one job leaving behind privileges or data for another.

### 2.6. Privileged Signing and Build Services

A signing service can hold keys that jobs are never permitted to read. This is a sound way to protect keys, provided the service controls what is signed and who requests it.

If a signing service accepts any digest submitted by a caller, a job can request signing of an artifact not built in a trusted pipeline. The resulting signature is cryptographically valid yet fails to prove trusted build provenance.

Similarly, a build service may have permission to read private sources, access caches, or write registries. If the caller controls scripts, build arguments, or source references without service validation, the service can become a path for unauthorized code execution or data writes.

Signing services should verify input attestations, builder identity, repository, commit, workflow, and release policy. Build services should constrain sources, commands, resources, and write targets per authenticated caller.

## 3. Modeling Permissions Across the Call Chain

### 3.1. Drawing the Call Graph and Trust Boundaries

Start from the initiating job and follow every call to the final target resource. For each component, record:

| Attribute | Question to answer |
|---|---|
| Caller | Which component sends the request? |
| Callee | Which component receives and executes the request? |
| Principal | Which identity is authenticated? |
| Credential | Which token or key is used? |
| Resource | Which resource can be read or modified? |
| Action | Which specific action is performed? |
| Scope | Which repository, package, project, or environment scope? |
| Input control | Which data does the caller control? |
| Delegation | Are privileges forwarded, exchanged, or inherited? |
| Lifetime | How long do privileges persist and how are they revoked? |
| Evidence | Which logs or attestations link the request to the result? |

Do not stop at the first called component. If workflow A calls action B, action B calls API C, and API C uses service account D, continue tracing until you reach the actual affected resource.

### 3.2. Analyzing Effective Permissions

An operation can be represented as a five-tuple:

[
(\text{principal}, \text{action}, \text{resource}, \text{scope}, \text{context})
]

Example:

[
(\text{job-verify}, \text{publish}, \text{package}, \text{production}, \text{pull-request})
]

The job may lack a direct `publish` capability. Yet if it can call a publish service, and the service accepts the request without verifying build origin, that operation remains within the job's effective permissions.

To determine effective permissions, trace:

1. Direct permissions of the caller.
2. Components the caller can launch or invoke.
3. Credentials and identities used by each component.
4. Data controllable by the caller.
5. Verification checks enforced prior to execution.
6. Final target resources and actions.
7. Ability to repeat, expand scope, or chain further calls.

A high-privilege component should expose only a narrow capability. If an API supports multiple actions, authorize every action and every resource individually rather than relying on the fact that the caller authenticated once.

### 3.3. Determining Input Trust Levels

Inputs to a call may originate from:

- External users or pull requests.
- Commits on protected branches.
- Reviewed workflows.
- Artifacts with valid provenance.
- Authenticated internal services.
- Approvers or release systems.

Tag each source with its trust level and identify who can modify each input. Never let pull-request-controlled data directly determine:

- Role or service account names.
- Target registry or project.
- Deployment environment name.
- Permission configuration files.
- Executed workflow or action.
- Digest or source of artifact to sign.
- Name of secret to read.
- Commands run with elevated privileges.

Input that passes syntax validation can still be unauthorized semantically. For example, a syntactically valid package name may belong to a production release namespace where the caller has no write rights.

## 4. Typical Risk Scenarios

### 4.1. Test Job Calling a Release Workflow

**Context:** A test workflow runs for pull requests. To reuse logic, it invokes a shared workflow capable of publishing artifacts.

**Risk path:** The caller passes an artifact name or ref controlled by the pull request. The shared workflow uses a token or secret with registry write permissions and does not check build origin. A pull request can cause the workflow to write invalid packages.

**Required controls:**

- Separate test workflows and release workflows.
- Grant test workflows read-only permissions.
- Run release workflows only from authorized sources and branches.
- Never pass release secrets through test workflows.
- Verify commit, repository, ref, and provenance before publishing.
- Pin reusable workflows to reviewed immutable commits.

### 4.2. Third-Party Action Using Job Tokens

**Context:** A job needs an action to package or upload data. The action runs on the same runner with a write-capable token.

**Risk path:** The action or one of its dependencies is altered, reads the token from the environment, and uses that token to modify the repository or packages.

**Required controls:**

- Pin actions to verified commit SHAs.
- Audit action source code and dependencies.
- Issue read-only tokens in jobs that do not need write access.
- Disable credential persistence after checkout where appropriate.
- Exclude secrets from steps that do not need them.
- Separate jobs needing write rights from jobs executing external code.

### 4.3. Runner Service Acting with Host Privileges

**Context:** A job runs inside a container, yet the runner exposes a Docker socket or host credentials.

**Risk path:** The job controls the container runtime or reads host files, bypassing the boundary the container was assumed to provide. Runner credentials are used to access other resources.

**Required controls:**

- Never mount host sockets or credentials into untrusted jobs.
- Use ephemeral runners grouped by trust level.
- Restrict OS and network privileges.
- Never share hosts between untrusted jobs and release jobs.
- Audit actual runner permissions, not just container configuration.

### 4.4. Signing Service Abused as a Deputy

**Context:** A job sends a digest to a signing service to generate a signature or attestation.

**Risk path:** The signing service authenticates the API caller identity without verifying whether the digest was built by a trusted builder and workflow. An unauthorized artifact receives a valid signature.

**Required controls:**

- Have the signing service verify build provenance and artifact policies.
- Bind signers to repository, workflow, and environment.
- Never let callers freely choose keys or signer identities.
- Record caller, digest, policy decision, and signing result.
- Reject requests missing or failing attestations.

### 4.5. Deployment Controller Trusting Pipeline Requests

**Context:** Multiple pipelines call a single deployment API. The API holds a service account permitted to deploy to production.

**Risk path:** The API validates the token without binding the caller to the environment and artifact. An experimental pipeline can request a production deployment.

**Required controls:**

- Bind caller identity to repository, workflow, and environment.
- Accept only artifact digests with valid provenance and passing gates.
- Require environment approvals where mandated by policy.
- Separate staging and production permissions.
- Log audit events and correlation IDs for every request.
- Reject requests arbitrarily selecting projects, clusters, or namespaces.

### 4.6. Caches or Intermediate Artifacts Bridging Privileges

**Context:** An untrusted job writes data into a cache or artifact later consumed by a privileged job.

**Risk path:** The downstream job trusts the data because it came from inside the pipeline, then runs scripts, loads configs, or signs artifacts based on controlled contents.

**Required controls:**

- Partition cache namespaces by repository, branch, and trust level.
- Prevent untrusted jobs from writing caches used by trusted release jobs.
- Verify artifact digests and origins prior to consumption.
- Never execute scripts extracted from unreviewed intermediate artifacts.
- Use immutable artifacts and verifiable origin metadata.

## 5. Designing Secure Delegation

### 5.1. Least-Privilege Granting

Grant each component permissions strictly matching the required action. Restrict along multiple dimensions:

- **Principal:** which user or workload is authorized.
- **Action:** read, write, sign, publish, deploy, or delete.
- **Resource:** exact repository, package, artifact, project, or cluster.
- **Scope:** namespace, branch, tag, environment, or tenant.
- **Context:** trigger event, workflow, commit, review state, and gate outcomes.
- **Time:** start time, expiration, and revocation.

Avoid broad privileges such as `admin`, `write-all`, or org-wide access when only writing a single package is needed. Avoid long-lived credentials when the operation occurs only within a single job.

### 5.2. Explicit Delegation Over Implicit Inheritance

A sensitive call should carry structured authorization context, such as:

- Authenticated caller identity.
- Purpose and operation type.
- Target resource.
- Digest or identifier of input data.
- Source repository, commit, and workflow.
- Target environment.
- Request lifetime.
- Correlation ID for tracing.

The callee independently verifies this context before deciding to execute. Never trust caller-asserted fields unless bound via tokens, attestations, or trusted data sources.

Where the platform supports token exchange or per-workload tokens, use tokens with specific audiences and scopes. Avoid forwarding one broad root token across multiple services.

### 5.3. Preserving Caller Identity End-to-End

When a service uses its own service account, it must still retain caller context for authorization and auditing.

A decision may need to check four aspects simultaneously:

- **Service principal:** the service has technical permission to access the resource.
- **Caller principal:** which job or workflow requested the action.
- **Delegation policy:** whether the caller is allowed to use the service for that action.
- **Resource policy:** whether the resource allows the action in the current context.

Never log only the service account. If every action appears under one service identity, post-incident investigation cannot determine which pipeline or user initiated it.

### 5.4. Binding OIDC and Workload Identities

OIDC or workload identity allows jobs to obtain short-lived credentials without storing long-lived keys. However, using OIDC tokens does not automatically guarantee secure authorization.

Target system trust policies must restrict relevant claims, such as:

- Trusted issuer.
- Audience dedicated to the token-receiving service.
- Specific repository or project.
- Specific workflow or workload identity.
- Authorized branch, tag, or ref.
- Approved environment.
- Token lifetime and issuance conditions.

Avoid checking only broad claims like organization or repository when multiple workflows in that scope have different trust levels. When production access is required, bind both release workflow and environment, and require policy-mandated approval evidence.

### 5.5. Partitioning Workflows by Trust Level

Pipelines can be divided into zones:

| Zone | Input source | Appropriate permissions | Permitted actions |
|---|---|---|---|
| Pull request checks | Proposed code, possibly from forks | Read-only, no release secrets | Lint, test, scan |
| Protected branch build | Reviewed commits | Read source, scoped experimental artifact writes | Build and generate metadata |
| Release | Verified commits and artifacts | Scoped publish permissions | Push release artifacts |
| Artifact signing | Valid attestations | Isolated signing permissions | Sign verified digests |
| Deployment | Artifact digest and approvals | Per-environment deploy permissions | Deploy exact artifact |
| Operations | Runtime and audit events | Role-based observability or response rights | Monitor, roll back per policy |

Zone separation reduces the path from a pull request job to signing or deployment privileges. Boundaries must be enforced at tokens, runners, secrets, service accounts, and target APIs; merely naming workflows differently creates no isolation.

### 5.6. Input Validation and Confused Deputy Prevention

A privileged callee must inspect caller-supplied data before exercising its own privileges. Depending on the operation, enforce:

- Format validation and size limits.
- Mapping input values against an allowlist of permitted resources.
- Rejecting arbitrary role names, keys, or service accounts supplied by the caller.
- Never executing scripts, expressions, or templates provided by untrusted callers.
- Verifying digests instead of trusting tags or filenames.
- Verifying provenance and signers prior to signing or deploying.
- Binding operations to caller, repository, workflow, and environment.
- Rejecting requests with insufficient context or conflicting claims.

Never allow a caller to pick an arbitrary resource and have a deputy act on it using the deputy's broad permissions. If a service must support multiple resources, enforce a policy engine or allowlist keyed by identity and purpose.

## 6. Example: Reusable Workflow with Restricted Permissions

The example below illustrates a check workflow invoking a shared workflow with read-only permissions. Exact syntax depends on the CI platform; the commit SHA is a placeholder to be replaced with a verified version.

```yaml
name: verify-change

on:
  pull_request:

permissions:
  contents: read

jobs:
  verify:
    uses: acme/ci-policy/.github/workflows/verify.yml@<VERIFIED_FULL_COMMIT_SHA>
    permissions:
      contents: read
    with:
      artifact_mode: validation-only
```

Points to evaluate:

- The called workflow has a reviewed origin and version.
- The caller grants only read permissions.
- Inheriting all secrets is disabled for the check workflow.
- The called workflow has no indirect path to publish or deploy.
- The `artifact_mode` input only selects permitted behaviors and cannot escalate to release permissions.
- The check job's runner holds no host credentials or unnecessary internal network access.

If a release workflow is needed, build a separate execution path with explicit origin, approval, and permission conditions. Release permissions must be granted on the exact job and constrained by target-system policies. Never elevate a check workflow's privileges solely to reuse a generic release workflow.

### 6.1. Example API Contract for a Privileged Service

Suppose a publish service exposes an endpoint accepting requests like:

```json
{
  "operation": "publish",
  "repository": "team/service",
  "commit": "abc123...",
  "artifact_digest": "sha256:...",
  "environment": "release"
}
```

These fields are strictly request data. The service must not treat them as truth simply because the request authenticated. Before publishing, the service must verify:

1. Caller token carries the service's audience and has not expired.
2. Caller belongs to a repository and workflow authorized to release.
3. Commit corresponds to a protected branch or tag.
4. Artifact digest matches an attestation generated by a trusted builder.
5. Security gate results satisfy policy.
6. Environment and approvals are valid.
7. Caller requests only operations within its granted scope.

If any mandatory check fails, the service must deny the request and record an auditable reason. The service must never take an arbitrary repository name and write to it using its own service account.

## 7. Verifying Transitive Permissions

### 7.1. Test Matrix

| Risk | Test | Expected result | Evidence |
|---|---|---|---|
| Read job can invoke publish service | Send publish request from test job | Denied due to missing authorization or provenance | Audit decision and denial code |
| Caller spoofs repository | Alter claim or repository field in request | Token or policy mismatch; request denied | Verified claims and policy result |
| Action reads out-of-scope secrets | Run test action in secret-free job | No sensitive credentials available to read | Permission config and test logs |
| Reusable workflow inherits overly broad rights | Invoke workflow from untrusted branch | Receives no release permissions or secrets | Effective job permissions |
| Signing service accepts untrusted artifact | Submit digest without valid attestation | Service refuses to sign | Provenance verification logs |
| Runner leaves credentials for next job | Run trace-check job after untrusted job | No residual credentials or stale data found | Runner inspection results |
| Deployment API accepts wrong workflow | Send request from test workflow to production | Blocked by caller/environment policy | Audit event and policy decision |

Execute these tests in staging or sandbox environments using dummy resources and limited credentials. Never attempt live exploitation on production or use real secrets to demonstrate a leak path.

### 7.2. Testing Both Allow and Deny Paths

A policy is verified only when both sides are confirmed:

- Valid callers with the right origin, scope, and required evidence are allowed to execute.
- Invalid callers, wrong origins, or out-of-scope requests are denied.
- Changing one critical claim flips the decision as dictated by policy.
- Expired or revoked tokens can no longer be used.
- Artifacts whose digest changes after signing are rejected.
- Workflows modified away from the trusted version cannot exercise release rights.
- Callers cannot switch resources or environments by altering input fields.

Do not check only HTTP status codes. Verify whether the actual action occurred, which data was written, which credentials were used, and whether logs captured sufficient context.

### 7.3. Comparing Configured vs. Inherited Runtime Permissions

Reconcile three sources:

1. **Configuration:** permissions declared on workflows, jobs, runners, service accounts, and target policies.
2. **Runtime:** token claims, environment variables, mounts, network routes, and the identity actually held by the process.
3. **Outcome:** which operations were allowed, denied, and audited.

Discrepancies between configuration and runtime can stem from org-level inherited permissions, platform defaults, cloud role bindings, runner images, or credential helpers. Inspect these sources whenever effective permissions exceed expectations.

## 8. Auditing and Responding to Privilege Abuse

### 8.1. Audit Data to Retain

For every sensitive action, record at minimum:

- Caller principal and authentication source.
- Callee/service principal.
- Workflow, repository, commit, and CI run.
- Credential or token identifier; never log secret values.
- Requested action, resource, and scope.
- Environment and approval conditions.
- Artifact digest and associated provenance.
- Policy decision and reason for allow or deny.
- Timestamp, correlation ID, and operation outcome.

If a service calls another downstream service, propagate the correlation ID and verified caller context so events can be linked. Never rely on caller-supplied display names as proof of identity.

### 8.2. Indicators Requiring Investigation

- Test jobs calling publish or deploy endpoints.
- A service account acting on behalf of an unfamiliar workflow or repository.
- Tokens used with unusual audiences, scopes, or timestamps.
- Signing services receiving digests lacking provenance.
- Deployment APIs receiving requests unbound to approvals.
- Runners accessing networks or resources outside job scope.
- Actions or workflows bumped in version without review.
- Jobs creating artifacts in release namespaces outside release flows.

Correlate these indicators against release schedules, configuration changes, and granted permissions. A technically valid service call can still violate policy if the caller was unauthorized to request that action.

### 8.3. Incident Response Workflow

When transitive privilege abuse is suspected:

1. Stop or isolate affected workflows and runners as needed to halt ongoing actions.
2. Revoke potentially misused tokens, sessions, and credentials.
3. Temporarily disable the abused endpoint or capability per response procedures.
4. Determine which actions were executed by the deputy and which resources were affected.
5. Trace backward from the service principal to caller, workflow, commit, and artifact.
6. Verify related artifacts, signatures, and deployments; roll back per policy if needed.
7. Fix missing policies, scopes, or input validation checks.
8. Re-run negative tests to confirm the attack path is blocked.
9. Preserve evidence, root cause analysis, and recovery decisions.

Deleting or altering logs destroys evidence. Preserve audit trails prior to cleanup actions whenever response procedures allow.

## 9. Common Mistakes

**Inspecting only the caller's permissions.** A job may lack write rights yet call a service that holds write rights. Evaluate the full call graph and effective permissions.

**Believing authentication equals authorization.** A valid token proves only identity or token issuer. It does not grant permission for every action or resource.

**Allowing full secret inheritance.** Passing all secrets to reusable workflows widens blast radius if a workflow or dependency is compromised. Pass only required secrets to the right job and environment.

**Treating actions as trusted because they are called from an internal repository.** Actions run inside the runner and can access the job's runtime privileges. Audit source, version, and visible permissions.

**Trusting self-declared input fields.** Repository, commit, environment, or digest in a request are not evidence unless bound to verified identities and attestations.

**Logging only the service account in audits.** This obscures the actual caller. Preserve caller identity and delegation relationships across the call chain.

**Allowing a signing service to sign any digest.** A valid signature does not guarantee the artifact came from a trusted build. Signing services must verify provenance and policies.

**Sharing runners across trust levels.** Lower-privilege jobs can leave data or influence the environment of higher-privilege jobs. Isolate runners and shared resources.

## 10. Self-Check List

Before allowing a job to call a higher-privilege component, confirm:

- [ ] Caller, callee, principal, and service identity are identified.
- [ ] Call graph is mapped down to the final affected resource.
- [ ] Effective permissions are calculated, including inherited credentials and intermediary service rights.
- [ ] Trust levels of all caller-controlled inputs are classified.
- [ ] The callee verifies the caller and every individual action, not just token validity.
- [ ] Scopes are constrained by action, resource, repository, environment, and lifetime.
- [ ] Tokens have targeted audiences and are not broadly forwarded.
- [ ] Secrets are passed explicitly, minimally, and to the exact job.
- [ ] Actions, workflows, and dependencies are pinned to verified versions.
- [ ] Runners prevent lower-trust jobs from reaching credentials or resources of privileged jobs.
- [ ] Signing services verify provenance prior to signing.
- [ ] Deployment APIs verify caller, artifact digest, and approvals.
- [ ] Audits log both caller and service principals along with policy decisions.
- [ ] Valid requests and out-of-scope privilege-escalation cases (denied) have been tested.
- [ ] Procedures exist to revoke credentials, isolate runners, and trace actions during incidents.

## Conclusion

A job's privileges are not determined solely by the token attached directly to that job. Whenever a job invokes a workflow, action, runner, or service with higher privileges, it can exercise privileges through that intermediary. Protecting trust boundaries therefore requires tracking caller identity, service identity, input data, delegation scope, and final resource actions. Every deputy must independently verify the caller's authorization before exercising its own credentials; every privilege handoff needs explicit scope and lifetime; every sensitive decision must leave traceable evidence. Controlling these conditions maintains least privilege across the entire call chain—from check jobs through builds, artifact signing, and deployment.
