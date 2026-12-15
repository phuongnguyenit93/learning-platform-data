# Separating Build and Release Permissions

## 1. Why Shouldn't Build Privileges Imply Release Privileges?

A typical Java pipeline checks out source code, runs tests, packages a JAR, builds a container image, and deploys the application. When all steps share a single service account with production privileges, any code running during build can become a path to administrative privileges in the live environment.

For example, a change that appears to touch only `pom.xml`, test scripts, or build plugin configs can still execute commands on the runner. If the runner holds production credentials, anyone editing build code can use those credentials without touching the deploy step. Adding an "Approve deployment" button at the end of the pipeline does not undo credentials leaked at the start.

In Privileged Access Management (PAM), separating build and release permissions means ensuring the identity that creates artifacts neither decides on its own to put them into production nor holds pre-existing privileges to carry out that decision. Privileges are partitioned by task, environment, resource, and time; evidence must trace from requester to actual deployment.

After this lesson, you should be able to:

- Distinguish build, promote, release approval, and deploy execution privileges.
- Construct a permission matrix for human users and pipeline workloads.
- Bind a release privilege grant to the exact artifact, environment, and change request.
- Identify escalation paths from pull requests, runners, or artifact registries into production.
- Design JIT, privilege revocation, and audit evidence for normal releases, rollbacks, and emergencies.

## 2. Name Each Action Explicitly

Organizations use the word "release" differently. In some places, release means publishing a version; elsewhere it equals deploy; some systems deploy first and enable feature flags later. Therefore, privilege policies should describe concrete actions rather than relying on stage names.

| Action | Primary Output | Typical Needed Privileges | Boundary to Maintain |
|---|---|---|---|
| Build | Produce JAR, image, or package from source | Read source, read dependencies, write artifacts to build area | Cannot modify production workloads or release policies |
| Verify artifact | Evaluate tests, scans, provenance, and integrity | Read artifact and evidence; write verification outcomes | Cannot swap the artifact under evaluation |
| Promote | Mark or copy exact artifact into releasable area | Write metadata or digest-based copy into release area | Cannot rebuild into a different artifact under the same approval |
| Approve release | Authorize a defined change to a defined environment | Record approval decision on release request | Cannot alter the conditions being approved |
| Deploy | Modify workload state in target environment | Update a bounded set of deployment resources | Should not automatically hold cluster-wide or cloud-account admin rights |
| Open traffic / enable feature | Expose version to users | Change routing or feature flags within granted scope | Must not be overlooked as an ungoverned release path |

An implementation may combine certain actions within a single trusted service. What matters is keeping privileges independently controlled so untrusted inputs cannot command that service to act outside allowed scope.

### 2.1. Separating Permissions Differs from Separating Jobs

Two jobs named `build` and `release` that share the same production credential still form a single privilege domain. Two differently named accounts where the build account can read the release account's secrets also fail to establish an effective boundary.

Conversely, a single CI/CD system can achieve privilege separation if jobs have distinct identities, runners are isolated, credentials are unshared, privileged workflows are protected, and target systems verify permissions independently. Do not judge by pipeline diagrams alone; inspect actual capabilities of each identity.

### 2.2. Approval and Execution Capability Are Two Distinct Privileges

Approvers can authorize a release without ever receiving deployment credentials. A deployment controller can execute a valid decision without being allowed to fabricate that decision. This split limits both human privilege abuse and pipelines self-approving.

For high-risk systems, requester and approver must be independent under separation-of-duties policy. For smaller systems, one person might wear multiple hats in accepted scenarios, yet that concentration of privilege must be explicitly documented with compensating controls—never disguised behind differently named accounts.

## 3. Threat Model: Build Executes Code That Is Not Necessarily Trusted

Build does not merely read source code. It routinely executes tests, plugins, hooks, code-generation scripts, and tools pulled from dependencies. Thus, running code during build is a potent capability, even when the submitter lacks merge rights.

Paths to evaluate include:

1. Pull requests run malicious scripts and hunt for credentials in environment variables, working directories, or credential helpers.
2. Runners reuse workspaces or caches from earlier jobs, leaking tokens or injecting code into later release jobs.
3. Build accounts overwrite a mutable tag like `stable`, causing deployment to pull contents different from what was approved.
4. Workflow editors add a job holding release privileges, or pass arbitrary scripts into a privileged workflow.
5. Artifacts contain deployment scripts produced by the build; release runners execute those scripts with production privileges.
6. Builds modify policies, approver lists, or workload identity configurations to self-open a path to release.

Every path illustrates that separating credentials is only part of the solution. Pipeline controls, artifact data, and privilege issuance paths must all be protected simultaneously.

### 3.1. Do Not Treat Trusted Branches as Absolute Guarantees

A merged commit may pass code review yet still contain bugs or undiscovered malicious code. "Built from main branch" is a provenance condition, not a reason to grant production rights to every command in the build.

A sounder boundary is: build produces outputs and evidence; another component evaluates those outputs and then grants privilege for a bounded deployment operation. Application code may become trusted enough to run inside the application workload, yet that does not mean it gets to run under the release controller's administrative identity.

## 4. Designing Identities and a Least-Privilege Matrix

Consider Java service `payment-api`. It has three environments—`dev`, `staging`, `prod`—and artifacts are stored by digest. Identity names below are design examples, not configurations tailored to a specific PAM product.

| Identity / Role | Permitted | Not Granted by Default |
|---|---|---|
| Developer | Modify source per workflow, view filtered logs, request release | Production deploy credentials, edit release policy, self-approve own requests |
| `payment-build` | Check out needed source, fetch dependencies, write to build artifact area | Read production secrets, write release artifact area, invoke production deploy |
| `payment-verifier` | Read artifacts by digest, inspect evidence, record evaluation results | Alter artifact bytes, change acceptance policy, or execute deploy |
| `payment-promoter` | Promote eligible digests, write promotion records | Rebuild code, arbitrarily pick other digests, alter registry permissions |
| Release approver | Approve requests specifying artifact and environment | Retrieve controller credentials or arbitrarily edit release workflows |
| `payment-release-prod` | Deploy permitted version into `payment-api/prod` scope | Read all secrets, create admin roles, edit trust policies, deploy other apps |
| PAM / policy administrator | Manage privilege issuance mechanisms under separate governance | Execute routine releases as an implicit bundled privilege |

This matrix must be checked across every enforcing system: CI/CD, registry, vault or broker, deployment platform, and change management system. A build account restricted in CI yet holding registry admin privileges can still tamper with release outputs.

### 4.1. Partition by Application and Environment

Avoid using one org-wide `release-bot` for all applications. If one grant path is exploited, blast radius spans every system that bot can administer.

A practical design bounds across dimensions:

- **Application:** only workloads, configs, and artifacts belonging to `payment-api`.
- **Environment:** staging identities cannot derive or swap into production identities.
- **Action:** structured version updates rather than running arbitrary admin commands.
- **Time:** exists only during the granted release window.
- **Caller origin:** only eligible workflows and workload identities.
- **Inputs:** only permitted digests, configurations, and deployment strategies.

Creating a static account for every combination is unnecessary. Short-lived roles or sessions work well, provided effective privileges and evidence still distinguish each scope.

### 4.2. Deploy Limits Can Be Widened via Workload Configuration

Permission to "only edit deployment" is not automatically minor. If a deployment can change service accounts, mount sensitive volumes, run privileged mode, or swap images to arbitrary contents, the holder can gain extra privileges via the new workload.

Thus, release privileges must pair with target-environment configuration checks: permitted runtime identities, image sources, approved digests, container capabilities, and sensitive configuration fields. The controller must also be prevented from editing the very checks constraining it.

## 5. Immutable Artifacts Are the Link Between Build and Release

Separating build from release is meaningful only when both sides refer to the same output. If version `1.8.0` is approved while tag `1.8.0` can be overwritten, the approval decision has not pinned which bytes will execute.

### 5.1. Build Once, Identify by Digest

Basic flow:

1. Build creates an artifact from a defined source revision.
2. Writes artifact to the build area and records its content digest.
3. Records test, scan, and provenance evidence bound to that digest.
4. Release request references the digest and deployment configuration set.
5. Once eligible, promotes that exact digest or marks it eligible for release.
6. Deploy pulls the artifact by digest and re-verifies at point of use.

Tags such as `candidate`, `release-2026-11`, or version labels remain helpful for humans. They should be lookup labels; security decisions must bind to immutable content identifiers.

Copying artifacts across registries can involve format specifics. The system must prove the deployed output corresponds to the exact evaluated object; never compare tag names on two sides and declare equivalence.

### 5.2. Digest Does Not Prove an Artifact Is Safe

Digests detect content differences and bind decisions to a specific object. They do not prove code is non-malicious, build origin is valid, or dependencies are safe.

Provenance evidence should tie the artifact to source revision, builder identity, workflow configuration or revision, and build run. Scan or test outcomes must indicate scope and findings, not merely a `passed` flag self-reported by the build.

If a builder is authorized to sign attestations, that signature confirms claims from the builder under the chosen trust model. Never interpret it as the builder holding release approval authority. Acceptance policy and release-authorized identities are separate boundaries.

### 5.3. Deployment Configuration Also Belongs to the Release Decision

The same image can run safely or dangerously depending on configuration. For instance, an approved image whose manifest switches to a runtime identity with read access to all customer data remains a major privilege change.

Release requests must therefore specify both artifact and relevant configuration: config revision, config bundle digest, or canonicalized representation of security-relevant fields. If configuration data holds secrets, store only suitable references or fingerprints; never place secret values inside approval records.

## 6. Release Flow with PAM and JIT Privileges

PAM may be a vault, broker, short-lived session issuer, or part of a workload identity platform. Regardless of product, it must answer: who requests privilege, for what task, who authorizes, what privilege is actually granted, and when it terminates.

```mermaid
sequenceDiagram
    participant B as Build identity
    participant A as Artifact store
    participant V as Verifier
    participant R as Release request
    participant H as Approver
    participant P as PAM / Policy broker
    participant D as Deployment controller
    participant T as Production target
    B->>A: Write artifact and evidence by digest
    V->>A: Read and verify object
    V->>R: Record verification outcome for digest
    H->>R: Approve digest, config, and environment
    D->>P: Request privilege for specific release_id
    P->>R: Check decision and current status
    P-->>D: Issue short-lived session within allowed scope
    D->>T: Deploy permitted artifact/config
    T-->>D: Deployment status and ID
    D->>P: Close session, record outcome
```

Build identity has no direct arrow to production. More importantly, it also lacks permission to fabricate approved-looking requests, act as approver, or alter policy so the broker skips checks.

### 6.1. Grant Records Must Be Specific

Logical data example of a release privilege; this is an illustrative schema, not an existing system's API format:

```json
{
  "release_id": "rel-payment-0187",
  "application": "payment-api",
  "environment": "prod",
  "artifact_digest": "sha256:<verified-artifact-digest>",
  "config_revision": "cfg-4c7e9b",
  "source_revision": "src-83a2d6",
  "trusted_release_workflow_revision": "release-flow-2f18c0",
  "deployment_principal": "payment-release-prod",
  "target_scope": "payment-api/prod",
  "allowed_action": "deploy-approved-release",
  "change_request": "CHG-0187",
  "approval_record": "APR-0187",
  "expires_at": "2026-11-27T14:15:00+07:00",
  "execution_id": "exec-0187-1"
}
```

Expiration in the example represents the window for a single execution. The system must independently verify expiration, identity, integrity, and decision status; caller-supplied JSON is not self-authenticating evidence.

A request with the right `release_id` but swapped `artifact_digest` must be rejected. Likewise, privileges for `staging` cannot be used in `prod`; privileges for a single execution cannot be replayed indefinitely.

### 6.2. Workload Identity Over Shared Credentials

Prefer mechanisms allowing the controller to prove the run's identity and obtain short-lived privileges. When using CI/CD assertions, the broker must check signature, issuer, audience, expiration, and required claims. Repository, workflow, environment, or run-context claims must be matched against trust policies, not merely checking a repository name.

Specifically, an invoked workflow must not become a "production command execution service" accepting arbitrary scripts, images, or paths from build jobs. Inputs must be narrowly structured and checked against release records. If a privileged workflow runs code straight from a pull request to decide or execute a release, privilege boundaries can be pierced.

When static secrets must be used because the target system lacks federation support, secrets belong solely to the trusted release component, managed and rotated by a vault; build has no direct read access or ability to proxy retrieval through another job. Long-lived secrets still carry higher residual risk than short-lived sessions.

### 6.3. Grants and Approvals Must Resist Post-Check Mutation

Between approval and deployment, much can change: approval revoked, digest blocked, policies updated, or environment frozen.

Controllers and brokers must check active conditions at grant time and prior to starting sensitive operations. Once verified, execution must use the exact bound values; never re-resolve a mutable tag and deploy new content. That is the classic problem of checking one object while using another later.

If retries are permitted, clarify whether retrying the same `execution_id` is idempotent or requires issuing a new execution. A network timeout does not prove deployment did not happen; check actual state before re-executing.

## 7. Decision Policy: Default Deny, Scoped Allow

An illustrative condition set for production expressed in pseudocode:

```text
authorize_release(request, caller, current_state):
    require caller is an authenticated deployment workload
    require caller matches request.deployment_principal
    require caller workflow revision is trusted by release policy
    require request identifies one application and one environment
    require request artifact and config equal the approved release record
    require verification evidence is valid for this artifact
    require required approvals are present and still effective
    require requester/approver separation satisfies policy
    require release is not canceled, expired, blocked or superseded
    require target is inside the principal's allowed scope
    require execution is not an unauthorized replay
    return short_lived_session_for_exact_scope

on missing, unknown, invalid or unavailable required evidence:
    deny and record reason
```

Pseudocode describes required behavior and does not replace real authorization configurations. The target service must also constrain session actions: a token named `deploy-approved-release` that actually permits running arbitrary administrative shells fails this model.

### 7.1. Deny at the Proper Enforcement Point

A check inside a CI script can be bypassed if someone editing the pipeline can also edit that script. Critical decisions must be enforced by components build cannot control: granting broker, registry promotion service, or admission/deployment policies in the target environment.

Checks need not be duplicated blindly at every layer. Each layer should hold clear responsibility, authenticated input evidence, and a boundary the caller cannot unilaterally cross. For example, the broker validates session eligibility; target policy restricts runtime identity and runnable artifacts.

### 7.2. Approval Must Bind to Objects, Not Just Pipeline Names

"Let the pipeline run" is overly broad if the pipeline can continue ingesting new inputs. Approvers need visibility into the application, environment, artifact, configuration, and major changes they are accepting.

If factors inside approval scope change, requests must be re-evaluated or receive new decisions. Never treat an old approval as a blanket permit for future releases.

## 8. Isolating Runners and Protecting Privileged Workflows

### 8.1. Build Runners and Release Runners Have Separate Lifecycles

Build runners often need internet access to fetch dependencies and execute frequently changing code. Release runners often need access to internal administrative APIs. These two needs should be controlled separately.

A design may use ephemeral runners per job and a dedicated release pool. Ensure no shared sessions, credential helpers, workspaces, privileged sockets, or writable caches exist between untrusted build code and privileged release jobs.

Even with ephemeral runners, compromised base images or runner controllers can still affect pipelines. Short lifespans reduce cross-job persistence, yet do not replace image governance, patching, and control-plane protection.

### 8.2. Release Workflows Are Privileged Assets

Anyone able to edit release workflows can alter artifact selection logic, credential retrieval, or target calls. Therefore, permissions to edit workflows, change trust policies, and manage environment protections must be inventoried as PAM privileges—not merely treated as editing a YAML file.

Such changes require proper review, revision tracking, and audit events. Build identities must never create new credentials, change trusted audiences, or add themselves to approver lists.

CI/CD administrative accounts can bypass many repository-level protections. Separate day-to-day pipeline operations from platform administration, using JIT or dedicated admin procedures for actions capable of altering trust boundaries.

### 8.3. Do Not Execute Artifacts as Administrative Tools

A common design flaw has the release runner download a build package, extract `deploy.sh` from inside it, and run it with production credentials. Source editors can then dictate commands running in the release privilege domain without ever reading the secret.

The fix is keeping privileged deployment logic inside separately governed workflows/controllers that accept structured deployment data. If an artifact genuinely needs migrations or hooks, define separate identities, privileges, approvals, and sandboxes for that action. Never automatically run arbitrary contents of an artifact under the controller's administrative identity.

## 9. Example: Releasing a Java Service Across Two Privilege Domains

### 9.1. Context

The development team packages `payment-api` as an image. Build runs tests via Maven or Gradle in CI; choice of build tool does not alter the authorization model. Production credentials do not exist in build jobs.

Suppose the output is identified as `D1`, deployment config as `C1`, and release request as `R1`. These labels clarify relationships rather than representing real hash values.

| Stage | How Far Inputs Are Trusted | Effective Privileges | Output |
|---|---|---|---|
| Build | Source passed dev workflow, still executable code needing isolation | Read dependencies, write build area | Artifact `D1`, build outcome |
| Verify | Artifact and evidence to inspect | Read `D1`, write verdict | Verdict bound to `D1` |
| Request | Explicit references `D1` and `C1` | Create proposal, cannot deploy yet | `R1` in pending state |
| Approve | Evidence and changes reviewed by accountable party | Record decision for `R1` | Approval for `D1/C1/prod` |
| Execute | Decision valid, caller eligible | Session scoped to `payment-api/prod` | Deployment `DEP1` |

### 9.2. Controller Does Not Accept Arbitrary Commands

The logical API for the controller accepts only a structured request:

```text
executeRelease(
    releaseId = R1,
    executionId = E1
)
```

The controller independently reads approved values from the trusted decision store. It forbids build jobs from injecting `shell_command`, swapping environments, choosing runtime roles, or picking a fresh tag. Executing components must still verify integrity and access controls on the decision record.

Narrowing parameters alone is insufficient if the controller itself holds excessive privileges and logic bugs. Target permissions must be scoped per application; controller modifications must be protected; audits must record performed operations.

### 9.3. Testing Invalid Paths

| Test | Expected Result | What It Proves |
|---|---|---|
| Build identity requests production session | Denied | Build source is outside release role trust |
| Controller uses `R1` but tries to deploy `D2` | Denied | Approval binds to specific artifact |
| `R1` for staging used in production | Denied | Environment scope is enforced |
| Approval revoked before session issuance | Denied | Active decision standing is checked |
| Same `E1` resubmitted after deployment completed | Returns prior status or denies per design, creates no arbitrary new deploy | Retry and replay control |
| Manifest switches to administrative runtime identity | Denied | Deploy privilege cannot escalate runtime privilege |
| Verifier cannot read mandatory evidence | Blocks release and reports cause | Missing information is not treated as passing |

A "deploy succeeded" test proves only that the allow path functions. Negative denial tests verify whether the boundary between build and release is truly enforced.

## 10. Managing Secrets, Expiration, and Privilege Revocation

### 10.1. Secrets Must Not Traverse Artifacts and Logs

Release credentials must never appear in images, JARs, packaged config files, job outputs, or test artifacts. Log masking is a supporting measure; build code can encode or transform secrets before printing, making masking an unreliable security boundary.

If release jobs must read secrets from a vault, read permissions must be limited to exact paths and credential types. Permission to read all production secrets usually exceeds deploy needs. Application runtime secrets should be delivered to the runtime identity via a separate mechanism rather than passing through the release controller.

### 10.2. Short TTL Requires Termination Mechanisms

A 10-minute session TTL reduces abuse windows, yet does not guarantee all created changes vanish after 10 minutes. An asynchronous job accepted by the target can keep running; an unauthorized secondary credential created inside the session can outlive the initial session.

Therefore:

- Never grant permissions to create identities or credentials beyond release needs.
- Bound session duration and total release time.
- Identify which actions can be canceled and which require separate rollback.
- Close sessions and remove temporary credentials when jobs finish, cancel, or fail.
- Record actual deployments so token revocation is never mistaken for reverting the system.

Revocation capability depends on token type and target system. For tokens lacking instant revocation, acknowledge the remaining validity window and rely on TTL, scope limits, and target-side blocking if available. Never claim "immediately revoked" merely because a secret was deleted from a vault.

### 10.3. Personnel Changing Teams or Leaving

Release request and approval rights must follow human identity lifecycles. When an approver leaves their role, the system must prevent new decisions and handle pending approvals per policy. Never let shared accounts destroy attribution to accountable individuals.

Executed releases retain historical evidence. Revoking a role must not erase traces of who acted or alter past audit records.

## 11. Rollbacks and Emergency Releases Remain Privileged Operations

### 11.1. Rollback Is Not Automatically Safe

An older version may contain known vulnerabilities, be incompatible with new schemas, or rely on rotated credentials. Thus, rollback should pick a defined artifact from an eligible list, check relevant conditions, and record a new decision or a clearly scoped pre-approved rollback decision.

Never grant the build identity permanent production rollback rights merely because "rollback fixes errors." It remains a privilege to alter the version serving users.

If the organization allows automated rollbacks on degraded health checks, that automated policy must specify target version, time window, trigger conditions, and changes that must not be auto-reverted. The controller receives pre-bounded capabilities, not permission to pick arbitrary historical artifacts.

### 11.2. Break-Glass Needs a Dedicated Path and Evidence

When normal approval mechanisms fail, emergency workflows may grant privileges under special conditions. Define who may activate, strong authentication, expiration, scope, rationale, and notifications to accountable parties.

Emergency privileges should never sit pre-loaded on build runners. If backup credentials must be used, store them outside routine build paths and manage post-use lifecycles. Recording events and post-incident reviews explain why normal boundaries were crossed under a managed exception.

## 12. Audit Evidence and Monitoring Signals

A "pipeline succeeded" record cannot prove who was authorized to change production. Records must connect the chain:

```text
requester
  -> change_request / release_id
  -> artifact_digest + config_revision
  -> verification_evidence
  -> approval_record
  -> deployment_workload_identity + trusted_workflow_revision
  -> PAM session / execution_id
  -> deployment_id + target_scope + result
```

Never log raw access tokens, private keys, or secrets in the evidence chain. Log session IDs or correlation identifiers for controlled lookups.

Events worth monitoring include:

- Build identity requesting release secrets or calling production APIs.
- Changes to privileged workflows, trust policies, approver lists, or runner permissions.
- Approved artifact references swapped or deployed via unpinned tags.
- One person both modifying release conditions and self-approving the related change.
- Release sessions accessing out-of-scope apps, environments, or resources.
- Repeated denied session requests, execution replays, or attempts to use revoked approvals.
- Releases running outside windows, abnormally long sessions, or missing closure events.

Track the proportion of releases using standard identities and grant paths, count of lingering long-lived credentials, count of overly broad release roles, and post-job privilege closure times. Never optimize a metric like "reduce approval clicks" by turning one approval into an unlimited reusable grant.

## 13. Designs That Appear Separated Yet Remain Vulnerable

| Design | Gap | Fix |
|---|---|---|
| Build and deploy are two jobs sharing one service account | All build code holds production capability | Separate workload identities and target permissions |
| Production secrets are masked in logs | Secrets can still be read or exfiltrated externally | Do not supply secrets to the build domain |
| Approve then deploy tag `latest` | Content can change post-approval | Bind digests and verify at time of use |
| Build can edit protected environments | Build can bypass approval mechanisms | Separate administration of release conditions |
| Release runner runs scripts extracted from artifact | Artifact becomes arbitrary admin commands | Separately governed privileged logic; structured inputs |
| Release token lives 5 minutes yet can mint admin tokens | Privilege can create long-lived effects | Remove privilege-escalation rights from deploy roles |
| Staging role can self-pivot to prod role | Environment boundary is just a label | Independent production trust and grants |
| One approval covers all runs on same branch | Fails to pin accepted artifact or change | Scope approvals to exact objects and executions |
| Permission checks live only inside developer-editable pipeline file | Constrained party can edit the constraint mechanism | Enforce policies in an independent administrative domain |

No single product name or approval mechanism replaces inspecting the entire effective privilege path. In particular, inspect permissions to edit privilege configurations, not merely final deploy permissions.

## 14. Design Exercise and Suggested Approach

### 14.1. Scenario

A team runs a Java service pipeline with these traits:

- Pull requests and the main branch share a long-lived runner pool.
- Builds push images tagged `candidate` to a shared registry.
- A pipeline file in the repository defines both build and release steps.
- After an operator clicks approve, the release job pulls `candidate` and executes a script bundled inside the image.
- Secret `PROD_ADMIN` sits in the pipeline's shared variable group.
- Audits record only who clicked approve and the final job status.

Identify three privilege escalation paths, propose identity separation, and describe the minimum release record.

### 14.2. Analysis

First path: pull request code reads `PROD_ADMIN`, directly gaining production rights before approval even occurs. Second path: someone with tag-write access swaps `candidate` after approval is granted. Third path: the bundled script inside the image executes on the release runner with admin privileges, allowing build-domain code to run inside the release domain.

Reused runners add another path: code from an earlier job plants persistence or poisons caches to affect later jobs. A pipeline file editable by the same group also needs scrutiny: if editors can drop gates or alter trust to acquire the release role, naming two jobs differently is insufficient.

### 14.3. Redesign

`app-build` writes only to the build area and cannot access production secrets. `app-verifier` evaluates artifacts by digest. Release decisions specify digest, configuration, environment, and evidence. Release workflows are protected in an administrative domain that routine source changes cannot edit unilaterally.

`app-release-prod` obtains short-lived sessions after the broker verifies decisions and workload identity. The controller deploys approved data using fixed logic; it never runs arbitrary scripts from artifacts under controller privileges. Target constrains application, runtime identity, and fields capable of creating new privileges.

Runner pools must be isolated appropriately; runner, workflow, and broker management permissions are inventoried separately. Migrating off shared secrets must ensure old credentials no longer work once the new path is verified.

The minimum record links source revision, artifact digest, configuration, verification outcome, requester, approver, release workflow revision, PAM session, execution, and actual deployment. Denial tests must verify build cannot obtain prod privileges, cannot swap approved digests, and cannot use staging approvals in production.

## 15. Key Takeaways

Separating build and release permissions separates the ability to create outputs from the ability to authorize and execute changes in sensitive environments. Boundaries must be enforced via identities, target permissions, grant conditions, and workflow protection; stage names alone create no boundaries.

Digest-identified artifacts and explicit configurations ensure approvals refer to the exact change that will run. JIT shortens privilege lifespan, yet still requires scope limits, replay handling, session closure, and tracking operations already accepted by targets.

In PAM for CI/CD, the ultimate question is not merely "who clicked release," but "which identity held capability to alter production, under which decision, with which inputs, for how long, and leaving what evidence?"
