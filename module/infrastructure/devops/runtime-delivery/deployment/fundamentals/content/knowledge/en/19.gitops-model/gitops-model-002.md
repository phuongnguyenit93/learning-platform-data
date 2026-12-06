# Distinguishing Pushing Deployment Commands from Pull-Based Configuration Controllers

In a deployment workflow, there are two common ways to deliver changes to a target environment. With the **push-based deployment** model, a pipeline or deployment runner actively connects to the environment and sends update commands. With the **pull-based GitOps** model, a controller running inside or near the target environment watches a declarative configuration source, pulls the desired state, and reconciles the system to match that state.

The critical difference lies in where the deployment action is initiated and where access permissions reside. Push typically places deployment credentials on an external runner; pull typically keeps a controller inside the target environment to fetch and apply configuration proactively. Both can be automated, controlled, and audited effectively when designed properly. In **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, understanding both models helps you choose an architecture suited to network boundaries, access permissions, release frequency, and operational requirements.

## 1. The Push-Based Deployment Model

In the push model, a CI/CD pipeline or deployment service holds access permissions to the target environment. After building and validating the artifact, the pipeline calls the platform API, runs deployment commands, or updates resources from the outside.

General flow:

1. CI fetches source code, builds the artifact, and runs checks.
2. The pipeline identifies the target environment and artifact to deploy.
3. The runner acquires credentials or a token with permissions on the target environment.
4. The runner connects to the API server, deployment endpoint, or management host.
5. The runner sends manifests, commands, or configuration changes.
6. The platform applies the changes and returns the result to the pipeline.
7. The pipeline waits for rollout, checks health, and records the release.

```mermaid
flowchart LR
    A[Source repository] --> B[CI build and test]
    B --> C[Artifact registry]
    B --> D[CD runner]
    C --> D
    D -->|Push deploy command| E[Target environment]
    E --> F[Runtime workloads]
    E -->|Deployment status| D
```

The runner is the component that initiates the connection to the environment. Therefore, the runner needs network reachability to the target and credentials with sufficient permissions to perform the assigned operations. In many systems, credentials are issued short-lived via workload identity or federation rather than storing long-lived keys.

The push model is often easy to integrate with existing pipelines because building, testing, approval, and deployment can live in the same workflow. It also fits well when coordinating multiple target systems from a central release pipeline.

## 2. The Pull-Based GitOps Model

In GitOps, the desired state of an environment is described using declarative configuration and stored in a versioned source, typically a Git repository or an immutable configuration artifact. A controller inside the target environment monitors this source, pulls approved changes, and applies them.

The controller does not merely execute a single deploy command. It continuously compares the desired state with the actual state, then performs the actions needed to bring the system to the declared state. This process is called **reconciliation**.

General flow:

1. CI builds the artifact, tests it, and publishes an immutable package.
2. A pipeline or release operator updates the artifact reference in the desired-state configuration.
3. The configuration change is reviewed and merged into a governed branch or release source.
4. The GitOps controller in the target environment detects the new revision.
5. The controller fetches the configuration, validates it, and applies the resources.
6. The controller continues observing actual state and reconciles when drift occurs.
7. Sync status and health are reported to the observability system or release workflow.

```mermaid
flowchart TD
    A[Source code] --> B[CI build and test]
    B --> C[Immutable artifact registry]
    B --> D[Update desired-state repository]
    D --> E[Review and merge]
    E --> F[GitOps controller]
    C --> F
    F --> G[Reconcile target environment]
    G --> H[Runtime workloads]
    H --> I[Observe actual state]
    I --> F
```

In this model, the controller usually initiates outbound connections to fetch configuration from Git or a registry. The pipeline does not need to open direct administrative connections into the cluster for every deployment. However, the controller still needs permissions within the scope of resources it manages and read access to the configuration source.

## 3. Differences in Initiation Point and Access Permissions

| Aspect | Push-based deployment | Pull-based GitOps |
|---|---|---|
| Component initiating changes | External pipeline or deployment runner | Controller inside or near the target environment |
| Common connection direction | Runner connects into the target | Controller pulls configuration from the declared source |
| Primary credentials | Runner needs deployment permissions on the target | Controller needs read access to the source and apply permissions within scope |
| Source of desired state | May reside in pipelines, scripts, manifests, or release requests | Typically a versioned declarative repository/configuration source |
| Drift detection | Usually via checks or the next pipeline run | Periodic or event-driven reconciliation |
| Change lifecycle | Usually tied to a single pipeline run | Controller keeps operating after every apply |
| Auditability | Pipeline logs, approvals, and deployment records | Git history, reviews/approvals, controller events, and sync status |
| Best suited when | A central release hub must orchestrate multiple targets or workflow steps | An environment needs declarative state and continuous drift self-correction |

These differences do not mean push is always less secure or pull is always secure. A runner can use short-lived credentials, narrow scopes, and strong network isolation. A controller can become a major risk point if it holds overly broad admin privileges, watches an untrusted repository, or applies unreviewed changes.

## 4. The Reconciliation Loop Is Central to GitOps

In GitOps, the controller continuously compares:

- **Desired state:** the state described in the selected configuration source, such as replica counts, image digests, services, policies, and runtime configuration.
- **Actual state:** the state currently existing in the cluster or target environment.

If the two states differ, the controller determines the required actions and applies them to reduce the discrepancy. Afterward, it re-observes the actual state and continues until the desired state is reached or an error requiring intervention is detected.

```mermaid
flowchart TD
    A[Read desired state] --> B[Observe actual state]
    B --> C{States match?}
    C -->|Yes| D[Report Synced and wait]
    D --> A
    C -->|No| E[Calculate reconciliation actions]
    E --> F[Apply permitted changes]
    F --> G[Observe result and health]
    G --> H{Converged?}
    H -->|Yes| D
    H -->|No| I[Retry, report error or require intervention]
    I --> A
```

Reconciliation enables the system to self-recover when an out-of-process change causes actual state to diverge from the declaration. For example, if a replica is deleted manually while the desired state requires three replicas, the controller can recreate the missing replica.

However, not all drift should be overwritten automatically. Some unintended changes should be fixed automatically; others may be emergency operations or system-generated runtime data. You must define which resources the controller manages, which fields it owns, and how out-of-band changes are handled.

## 5. Git or the Configuration Source Becomes the Store for Desired State

GitOps typically uses Git as a versioned source for desired state. Configuration changes go through commits, pull requests, reviews, and merges. As a result, the team can trace who changed what, why, and which revision the controller applied.

A configuration repository can be organized by environment:

```text
deployment-config/
  applications/
    orders-api/
      base/
      overlays/
        development/
        staging/
        production/
```

This is just one organizational pattern. You can use separate repositories per environment, multiple applications in one repository, or team-based structures. The decision should balance ownership, blast radius, reusability, and approval requirements.

A desired-state change might simply update an image digest, replica count, resource limits, or routing policy. Commits should reference verified immutable artifacts; mutable tags that can be overwritten should not be used alone.

Git stores configuration history, but it does not automatically prove every configuration is safe. Schema validation, policy-as-code, mandatory reviews, and appropriate merge permissions are still required, especially for production.

## 6. Integrating CI with GitOps CD

In a combined model, CI and the GitOps controller have separated responsibilities:

**CI** fetches source code, builds artifacts, runs unit/integration tests, scans, generates SBOMs and provenance, and publishes immutable artifacts.

**Release automation** updates the artifact reference in the desired-state repository. This change can be created as an automated pull request so reviewers can inspect the digest, environment, scope, and resource modifications.

**The GitOps controller** watches the approved configuration source, fetches the new revision, and reconciles the target environment.

**Verification** monitors sync status, rollout health, and business checks after the controller applies the changes.

The CI pipeline does not necessarily need direct access to the production cluster. It may only need permissions to publish artifacts and create pull requests updating desired state. The controller holds permissions to apply changes within its assigned namespace or scope.

For example, after building `orders-api:4.2.0`, CI publishes the image and obtains the digest. Automation updates the digest in the staging configuration, creates a pull request, and runs validation. Once merged, the staging controller reconciles. After staging verification passes, a separate pull request updates the digest in the production configuration; production approval is attached directly to that change.

## 7. Environment Management and Promotion

GitOps can support promotion by changing revisions or artifact references across environment overlays. There are two common approaches:

- **Promoting the same configuration commit:** a change tested in one environment is carried forward through a chain of commits or pull requests, retaining the same artifact digest.
- **Promoting the same artifact digest across overlays:** each environment has its own configuration, but references the exact same artifact content built and verified by CI.

Do not rebuild the application solely because it is moving from staging to production. Configuration can differ, but the application artifact should keep the same digest if the goal is to promote the exact tested package.

Access permissions should be separated per environment. The staging controller should not have permission to reconcile production. A shared repository can still enforce branch protection rules, `CODEOWNERS`, or separate approvals for production directories; however, ensure each controller only watches its designated path and scope.

Promotion is more than merging a commit. Target IDs, secrets, quotas, schema compatibility, capacity, and rollout policies must be checked before the controller applies production configuration.

## 8. Authorization and Security Boundaries

Push and pull place credentials in different locations, so their threat models also differ.

### For push-based deployment

- The runner needs credentials or tokens with deployment permissions.
- The runner needs a network path to the target's API or management endpoint.
- Credentials can leak through logs, process environments, or a compromised runner if poorly managed.
- A runner shared across multiple environments can become an overly broad concentration of privileges.

Risks can be reduced using short-lived credentials, workload identity, environment-isolated runners, network allowlists, least privilege, and audit logs.

### For pull-based GitOps

- The controller needs read access to the repository or artifact source.
- The controller needs write access to resources within its managed scope.
- The configuration repository or branch becomes an environment control plane surface.
- Malicious changes that get merged may be applied automatically by the controller.
- A controller with cluster-wide permissions increases the blast radius if compromised or misconfigured.

Risks can be reduced through strict merge permissions, signed commits or equivalent policies, branch protection, separate controllers per environment/namespace, narrow RBAC, admission policies, and audit logs. Never grant `cluster-admin` to every controller just to avoid permission errors.

## 9. Secrets in the GitOps Model

Git history retains configuration versions long-term, so plaintext secrets must not be committed to the repository. Removing a secret in a later commit does not remove the value from stored history.

Common management approaches:

- Store secrets outside Git in a secret manager and let workloads/controllers reference them.
- Use a tool to encrypt secrets before committing, with decryption keys managed separately and with restricted access.
- Use an external secrets controller to sync secrets from a secret management system into the target environment.
- Use workload identity so controllers or applications obtain short-lived credentials.

Secret references should be bound to the right environment and workload. A controller should only read the secrets it needs; an application should not have access to the entire secret store. Processes for rotation, auditing, and revocation when credentials leak are essential.

The push model also needs to protect secrets in pipelines and runners. The difference is where secrets are fetched and where deployment-privileged credentials live, rather than one model automatically solving the secrets problem.

## 10. Drift, Emergency Changes, and Exceptions

Drift appears when actual state differs from desired state. Causes may include manual operations, autoscalers, another controller, runtime incidents, or changes not recorded in the repository.

Before enabling auto-reconcile, determine:

- Which resources are completely owned by the GitOps controller?
- Which fields are managed by the controller and which are adjusted by the platform/runtime?
- Will out-of-band changes be overwritten, alerted on, or routed into a review process?
- Are there resources that must remain untouched because they hold runtime data or irreproducible state?
- Who is allowed to perform emergency changes and how are those changes recorded afterward?

In an emergency, an operator may need to make direct edits to restore service. Afterward, the desired state must be updated to reflect the accepted state; otherwise, the controller may revert the emergency action on the next reconcile cycle.

Not every drift is an error. For instance, the actual replica count may change due to a horizontal autoscaler while the desired state only declares min/max or an autoscaling policy. Field ownership must be defined so one controller does not continuously fight another.

## 11. Git Revert Does Not Equal Data Rollback

One advantage of GitOps is the ability to create a new commit restoring configuration to an earlier revision. The controller will reconcile the restored desired state. However, reverting a manifest only changes configuration; it does not automatically undo written data, database migrations, or application side effects.

Before reverting, verify:

- The old artifact still exists and can be pulled.
- The old configuration remains compatible with the current schema and data.
- Old secrets, endpoints, and API dependencies still work.
- Shifting traffic or replicas back will not drop active sessions or running jobs.
- Whether migrations are reversible or require a separate roll-forward/restore.

If data has already been converted to a new format incompatible with the older version, rolling back the manifest can break the old application. In that case, decide between rolling forward or restoring data according to a prepared plan.

## 12. Bootstrapping and Operating the Controller

Pull-based GitOps has an initial dependency: the controller must be installed and granted permission to read the configuration source before it can manage other applications. Installing the initial controller is commonly called bootstrapping.

Bootstrapping can be done via a limited-privilege push pipeline, cluster administration tools, or a controlled installation procedure. Once the controller is running, it can manage application configuration and certain platform components within its designed scope.

The controller must be operated like a production component:

- Appropriate resource requests/limits and replicas.
- Readiness/liveness probes and metrics for sync duration, reconcile errors, queue depth, and source fetch failures.
- Least-privilege RBAC and network access restricted to required sources.
- Version pinning, an upgrade plan, and backups of critical configuration.
- Mechanisms to handle an unavailable repository, expired credentials, or invalid manifests.
- A recovery procedure if the controller or configuration source goes down.

If the controller temporarily loses connectivity to Git, running workloads generally continue serving in their current state; however, new changes and drift self-correction are delayed. Understand the exact behavior of your specific tool, especially around resource deletion, pruning, and retries.

## 13. When to Choose Push, Pull, or a Hybrid Model?

| Scenario | Typically Suitable Model | Reason |
|---|---|---|
| Central pipeline deploying to diverse platform types | Push | One workflow orchestrates multiple targets and release steps |
| Cluster disallows inbound management connections | Pull/GitOps | In-cluster controller fetches configuration over outbound connections |
| Want versioned desired state and drift reconciliation | Pull/GitOps | Repository is a versioned config source and controller continuously reconciles |
| Deployment workflow includes many external actions | Push or hybrid | Pipeline coordinates approvals, DNS, databases, and external services |
| Need to manage many independent clusters from the same config pattern | Pull/GitOps | Each cluster has its own controller and scope |
| Need controller bootstrap or one-off operations | Push/bootstrap | Initial installation mechanism needed before pull controller operates |

A hybrid model is often practical: CI uses push to build/publish artifacts and update the configuration repository; the GitOps controller pulls desired state and reconciles the cluster. Actions outside the controller's scope—such as provisioning cloud infrastructure, approving database changes, or updating DNS—can still be orchestrated by pipelines or dedicated systems.

## 14. Example: Releasing Orders API with GitOps

Suppose CI builds `orders-api` from a commit, runs tests and security scans, and publishes an image with an immutable digest. CI opens a pull request updating the digest in the staging configuration. The pull request undergoes schema, policy, resource-limit, and API compatibility checks before merging.

The staging GitOps controller watches the staging config path, detects the new revision, and reconciles the Deployment. The controller updates the workload, monitors the rollout, and reports sync status. The team runs smoke tests and verifies order creation, status queries, and message broker connectivity.

Once staging meets the criteria, release automation creates a separate pull request updating the same digest in the production overlay. Reviewers check the target, scope, rollout strategy, and approvals. The production controller only watches production configuration and holds permissions within its assigned namespace. After merging, the controller reconciles production; observability systems track readiness, error rate, latency, and business metrics.

If the production configuration causes errors while the artifact remains valid, the team can fix the configuration via a new pull request. If the code inside the artifact has a bug, a new artifact must be built and its digest updated. If configuration recovery is needed, create a revert commit or update desired state while separately evaluating impacts on data and migrations.

## 15. Common Pitfalls When Adopting GitOps

**Unprotected repository:** unauthorized users can merge production config and the controller applies it automatically. Use branch protection, reviews, and policies.

**Overly privileged controller:** a bug or compromise in the controller affects the entire cluster. Separate controllers and limit RBAC by scope.

**Multiple controllers managing the same field:** controllers continuously overwrite each other. Define clear ownership.

**Committing plaintext secrets:** secrets persist in Git history. Use a secret manager or managed encryption.

**Using mutable artifact tags:** the same config can pull different image content over time. Pin immutable digests.

**Uncontrolled automatic resource pruning:** resources get deleted when absent from manifests, risking data loss. Design deletion policies and protect stateful resources.

**Not handling emergency drift:** the controller reverts emergency fixes because desired state was not updated. Record emergency changes in the repository once stabilized.

**Treating Git revert as a complete rollback:** data and side effects remain. Evaluate migrations and compatibility separately.

**Not monitoring the controller:** source fetch errors or stuck reconciles go unnoticed. Track sync status, errors, and convergence time.

## 16. Checklist for Selecting and Implementing a Model

Before adopting push or pull, verify:

- The component initiating deployments and where credentials live are clearly defined.
- Network paths and inbound/outbound policies fit the environment.
- Artifacts are identified by immutable digests/checksums.
- Desired state has a managed source, version history, and proper reviews.
- Target, namespace, and resource scopes are clearly bounded.
- Runners or controllers hold only least-privilege permissions.
- Secrets are never stored in plaintext in repositories or logs.
- Configuration changes have validation, policy gates, and an audit trail.
- Drift and emergency changes have clear handling procedures.
- Controllers have bootstrap, health, capacity, upgrade, and recovery plans if using GitOps.
- Pruning and deletion policies protect resources holding data.
- Configuration rollback is evaluated alongside schemas, data, and dependencies.
- Release records link configuration commits, artifact digests, targets, and deployment results.

Push-based deployment has a pipeline actively send changes to an environment; pull-based GitOps has an in-environment controller fetch desired state and continuously reconcile. Choosing the right model depends on network boundaries, credential placement, audit requirements, and operational practices. Regardless of the choice, immutable artifacts, controlled configuration, least privilege, and state verification remain core conditions for a safe deployment process.
