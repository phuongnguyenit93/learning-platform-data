# Creating On-Demand Preview Environments for Change Proposals

A development team is reviewing a pull request (PR) that changes the checkout flow. Reviewers do not just want to read source code or look at screenshots: they want to open a dedicated URL, walk through a test checkout flow, leave comments directly on the PR, and know exactly which build is deployed. If they have to submit a ticket to the infrastructure team to create a namespace, provision a database, configure DNS, and grant permissions for every PR, most review time is lost in manual coordination.

The solution is commonly called a **preview environment**, **review app**, or **ephemeral environment**: a temporary deployment environment tied to a change proposal, allowing behavior verification before merging and providing a reclamation mechanism when no longer needed. However, if every PR automatically spins up a full environment without considering demand, the organization can create hundreds of expensive resources, run untrusted code with overly broad permissions, and leave behind data, DNS records, volumes, or service accounts after the PR closes.

The topic **“Creating on-demand preview environments for change proposals”** centers on three elements:

1. **On demand:** previews are created upon valid events or requests with clear conditions; not every PR necessarily gets one.
2. **Usable and trustworthy:** reviewers get the exact artifact, endpoint, test dataset, status, and evidence matching the PR revision.
3. **Safe and lifecycle-managed:** isolation profiles, permissions, quotas, data, untrusted-code protection, TTLs, cleanup, and reconciliation are enforced by the platform.

This is a capability of **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**: an Internal Developer Platform (IDP) is an internal product helping developers self-create services, provision resources, and deploy via **golden paths**. **The service catalog, software templates, self-service APIs, CI/CD, guardrails, operational observability, and developer experience measurement** together form a preview journey, rather than just a “Deploy PR” button.

## 1. What Is a Preview Environment and What Is It Not?

A **Preview environment** is an environment with a purpose, owner, access permissions, resources, data, and lifecycle tied to a specific version of a change proposal. It typically exists while the PR is under review, can be reused when the PR updates, and is deleted on request, when the PR closes, or upon expiration.

A complete preview may include:

- **Stable identity:** repository ID, PR ID, environment ID, owner team, and deployed revision.
- **Workload:** image or artifact identified by digest, profile-based config, and runtime status.
- **Dependencies:** databases, queues, mock APIs, sandbox services, and appropriate fixture data.
- **Access address:** preview URL/DNS/TLS, authentication, and viewer authorization.
- **Evidence:** build/test results, rollout status, logs, traces, smoke tests, and catalog links.
- **Lifecycle:** TTL, extension limits, deletion when no longer needed, auditing, and permission revocation.

A PR does not necessarily need **a dedicated cluster**, a dedicated database instance, or duplicates of every dependent service. Isolation level and fidelity must be chosen based on risk, testing goals, and cost.

### Distinct concepts

| Concept | Meaning | Why separate them |
| --- | --- | --- |
| **Pull request / merge request** | Proposed change to a target branch. | One PR can have many commits/revisions, and not every PR needs a preview. |
| **Preview environment instance** | Temporary runtime context for a PR or review session. | Has an environment ID and lifecycle independent of individual builds. |
| **Artifact** | Specific build output, ideally with an immutable digest. | Must identify the exact code under review, not rely on mutable tags. |
| **Deployment/revision** | A specific rollout of an artifact into the instance. | PR updates can trigger new rollouts without creating a new environment. |
| **Preview URL** | Access endpoint provisioned or mapped to the environment. | Routing can change without changing environment identity. |
| **Review evidence** | Test results, health, logs, and verified versions. | Reviewers need to know which version the URL currently serves, not just “it runs.” |

**A preview is not equivalent to production.** It supports functional, UI, integration, and partial operational verification; it does not guarantee production-like performance, security, scalability, or behavior on real data.

## 2. “On Demand” Is a Product Decision, Not Just Infrastructure Optimization

There are three common triggering approaches:

| Strategy | How it works | Strengths | Trade-offs |
| --- | --- | --- | --- |
| **Always-on per PR** | Every eligible PR automatically gets a preview. | Fast feedback, simple UX. | Many idle resources; costs and risks scale with PR count. |
| **On-demand explicit** | Authorized users apply a label, issue a chat/CLI command, or click a request button. | Provisioned only when review/testing is needed; easier quota management. | Extra manual step and requires clear request status. |
| **Conditional automation** | Created based on change type, label, branch, team, or policy rules. | Automatic for high-value cases, avoids unnecessary resources. | Complex rules; requires transparency on why a preview exists or not. |

A practical IDP can **combine approaches**: PRs changing UI get automatic previews; backend PRs changing docs do not; PRs needing special integration tests get created when a reviewer requests one. The key is basing the decision on **review value, workload type, permissions, and resource limits**, rather than whether the portal happens to have a button.

### User discovery questions

1. What do reviewers regularly need to see that current unit/integration tests do not reveal?
2. Do previews help catch bugs before merge, reduce QA/UAT time, or improve communication with product/design?
3. What percentage of PRs actually have someone open the preview, for how long, and what do they do there?
4. Which dependencies must run for real, and which can be mocked or use a shared sandbox?
5. What are the risks of running unreviewed PR code?
6. What is a reasonable maximum cost per usable preview-hour?

If the main need is lint/unit testing, spinning up full environments for every change may be overkill. **Pick journeys with real users and measurable outcomes** before making heavy investments.

## 3. Who Can Request and Who Owns a Preview?

A PR contains information about its author and reviewers, but **the PR creator does not necessarily have permission to provision cloud resources**. The author might also be an external contributor. The system must distinguish:

| Role / identity | Responsibility |
| --- | --- |
| **PR author** | Proposes code; can request a preview within granted permissions. |
| **Preview requester** | Person or automation expressing intent to create/update the environment. |
| **Authorizer/approver** | Entity granted authority to decide whether to permit the request. |
| **Service owner team** | Responsible for the service's code and business purpose. |
| **Environment owner** | Responsible for lifecycle, budget, data, and decommissioning the instance. |
| **Platform capability owner** | Maintains APIs, workflows, templates, quotas, isolation, and support. |
| **Machine identity** | Identity with specific permissions to build/provision/deploy; not identical to the PR author. |
| **Reviewer/user** | Accesses the preview per appropriate permissions, leaves comments, and tests. |

An environment should record the **requesting actor**, **approval reason**, **cost-bearing owner**, **PR and revision**, **isolation tier**, **expiration time**, and **deployment history**.

When a developer leaves a team or a PR changes ownership, rules for updating the owner must be clear. Resources must not stay alive indefinitely just because the original creator's account lost access.

## 4. Separating PR Identity, Environment, and Revision

This design point determines how additional commits, force-pushes, branch renames, and webhook retries are handled.

~~~mermaid
erDiagram
    REPOSITORY ||--o{ PROPOSAL : contains
    PROPOSAL ||--o{ REVISION : has
    PROPOSAL ||--o{ PREVIEW_ENVIRONMENT : requests
    PREVIEW_ENVIRONMENT ||--o{ DEPLOYMENT : receives
    REVISION ||--o{ ARTIFACT : produces
    ARTIFACT ||--o{ DEPLOYMENT : used_by
    PREVIEW_ENVIRONMENT ||--o{ RESOURCE_BINDING : uses
    TEAM ||--o{ PREVIEW_ENVIRONMENT : owns
    PREVIEW_ENVIRONMENT ||--o{ LIFECYCLE_EVENT : tracks
~~~

Example:

| Field | Meaning | Hypothetical value |
| --- | --- | --- |
| **repositoryId** | Persistent ID issued by the Git system. | `repo-9821` |
| **proposalId** | Persistent PR ID within the repository, not just branch name. | `217` |
| **environmentId** | Logical instance used for the corresponding PR and scope. | `orders-pr-217` |
| **sourceRevision** | Verified commit SHA or immutable ref. | `commit-sha-abc123` |
| **artifactDigest** | Digest of the image/artifact actually deployed. | `sha256:...` |
| **deploymentRunId** | Specific rollout run of the revision. | `deploy-run-134` |
| **environmentClass** | Environment type. | `testing-preview` |
| **ownerTeamId** | Team responsible for the resources. | `team-checkout` |
| **expiresAt** | Policy-based expiration timestamp. | UTC timestamp with timezone. |

**Do not use branch names as the sole identifier key.** Branches can be renamed, collide across forks, or contain characters unsuitable for DNS/resource names. If two repositories both have PR #217, they must not share resource identities or access permissions just because of the same PR number.

### Can one PR have multiple previews?

Yes. A single PR might need:

- A normal frontend preview.
- A preview running a migration scenario.
- A separate preview for mobile/backend integration.
- A session with specialized test data.

Thus, the identity key can include **repository ID + proposal ID + preview purpose/profile/scope**. Do not assume the entire organization only ever has one environment per PR number.

## 5. Trigger Contract: Create, Update, Sleep, Wake, and Delete

If the goal is **on-demand**, the API must support an on-demand lifecycle rather than only Create and Delete:

| Action | Meaning | Conditions |
| --- | --- | --- |
| **Request preview** | Propose creating a new instance. | PR is still valid, actor authorized, profile within policy. |
| **Refresh/update** | Push a new revision/artifact into an existing instance. | Request not stale, policy and quota still valid. |
| **Pause/scale-to-zero** | Reduce compute consumption when no users are active. | Does not lose data required to be kept per policy. |
| **Resume/wake** | Restart a paused instance. | TTL remains, quota/capacity available; health verified. |
| **Extend TTL** | Keep the preview alive longer. | Valid owner, reason, budget, and extension limit. |
| **Recreate** | Rebuild a clean instance if data/config is corrupted. | Safe reclamation possible without losing required evidence. |
| **Delete** | Reclaim all resources owned by the instance. | Delete permission, dependency/data retention, and cleanup checks. |

Not every resource type can be **paused** safely; managed databases may continue charging for storage or not support scale-to-zero. Publish clearly which operations each profile supports, wake-up times, and state impact.

### A simple UX that does not mislead

Developers can see **Create Preview**, **Update to latest PR revision**, **Extend**, **Delete** along with quota and TTL; reviewers see **Open Preview** when Ready. Actions must lead to **real backend operations** with request IDs and statuses, not merely editing catalog metadata.

## 6. What Conditions Permit Preview Creation?

A request should pass through an **admission policy**:

1. Is the repository/service permitted to use this golden path?
2. Is the PR open? Does the revision exist in the repository with the exact ID?
3. Does the actor have permission to request or approve environments in this team/tenant?
4. Is the code from a **trusted branch** or an untrusted fork/contribution?
5. Does the profile match the workload type and data classification?
6. Does the team have remaining quota for preview count, CPU/memory/storage, managed services, and budget?
7. Does the target have actual capacity; are region, network, and identity policies met?
8. Are there conflicts with other requests for the same PR/profile?
9. Are TTL, retention, and cleanup rules valid?
10. Is any approval step genuinely needed based on risk?

A **denied** status needs to state the reason without leaking sensitive security data; for quota/capacity, it can offer a smaller profile option, cleaning up old environments, or a permissioned extension process.

### Rejected requests still have self-service value

A system letting a developer see **“Cannot create preview because team already has 5/5 instances; environment X is expiring soon; view quota policy here”** reduces support inquiries. Self-service does not mean every request is automatically accepted.

## 7. Reference Architecture: Control Plane Separated from Untrusted Workloads

A safe architecture should separate **privileged control components** from **code under review**.

~~~mermaid
flowchart TB
    USER["Developer / Reviewer"]
    SCM["SCM: PR events, commit IDs"]
    CTRL["IDP Preview API / Controller"]
    POL["Identity, admission, quota, policy"]
    BUILD["Controlled build / artifact provenance"]
    WF["Provision / deploy workflow"]
    INV["Environment inventory + TTL"]
    BOX["Sandbox runtime: preview workload"]
    DATA["Synthetic DB / mock dependencies"]
    OBS["Monitoring, logs, catalog links"]

    USER -->|"request / open"| CTRL
    SCM -->|"verified event"| CTRL
    CTRL <--> POL
    CTRL --> WF
    SCM --> BUILD
    BUILD -->|"artifact ref + digest"| WF
    WF -->|"scoped identity"| BOX
    WF --> DATA
    WF --> INV
    WF --> OBS
    BOX --> DATA
    BOX --> OBS
    INV -. "expiry / reconcile" .-> WF
~~~

**Controllers and runners with provisioning privileges must not execute untrusted PR code within the same privileged context/credentials.** Building code can run scripts from dependencies or the repository; therefore, the build worker must also be treated as an execution environment for potentially untrusted code, with restricted permissions and networking.

Components can be implemented via portals, APIs, CI jobs, GitOps controllers, or workflow engines; no specific technology is mandatory. What matters are **trust boundaries, request protocols, permissions, and recovery capabilities**.

## 8. A Self-Service Contract for PR Previews

Instead of having developers manually enter namespaces, IAM policies, and DNS, a verified profile should abstract most infrastructure decisions.

~~~yaml
# Hypothetical example, not an existing standard CRD/API.
apiVersion: platform.example.org/v1alpha1
kind: PreviewRequest
metadata:
  name: orders-pr-217
spec:
  serviceId: orders-api
  ownerTeamId: team-checkout
  source:
    repositoryId: repo-9821
    proposalId: 217
    revision: abc123def456
  trigger:
    mode: manual-approved
    requestedBy: developer-42
  profile:
    name: preview-web-small
  environment:
    class: testing
    region: sandbox-region-a
    dataProfile: synthetic-orders-v3
  access:
    audience: project-reviewers
  lifecycle:
    ttlHours: 24
    deleteOnProposalClosed: true
  deployment:
    artifactDigestRef: "registry.example.org/orders-api@sha256:example"
~~~

Names, digests, IDs, and fields in the manifest only illustrate contract design; the dummy digest in the example **is not a valid executable image digest**. A real API must verify repository/PR/revision, artifact provenance, and actor permissions **via authoritative sources**, never trusting client-asserted data.

### Minimum inputs and outputs

| Item | Recommended contract |
| --- | --- |
| **Input** | Stable repo/proposal ID, desired revision, profile, purpose, owner, TTL within allowed range. |
| **Checks** | Actor, PR status, source trust, image policy, quota, isolation, region, data, resource ownership. |
| **Output upon acceptance** | Request ID, environment ID, `accepted`/`queued`/`rejected` status, and status link. |
| **Output when Ready** | Access-controlled preview URL, deployed revision/digest, test links, logs, resources, expiry. |
| **Output on failure** | Failed step, reason code, retryability, support contact, and created resources. |
| **Lifecycle** | Update, suspend/resume if supported, extend, delete, cleanup verification, and audit. |

**Do not allow a user-set `allowProductionSecrets: true` field** to bypass protection policies. Profiles and policies must be the authoritative source deciding actual privilege levels.

### Example response when preview is ready

~~~json
{
  "requestId": "preview-req-217",
  "environmentId": "orders-pr-217",
  "status": "ready",
  "source": {
    "repositoryId": "repo-9821",
    "proposalId": 217,
    "requestedRevision": "abc123def456",
    "observedRevision": "abc123def456"
  },
  "deploymentRunId": "deploy-run-134",
  "profile": "preview-web-small",
  "previewUrl": "https://pr-217.orders.preview.example.org",
  "expiresAt": "2026-12-02T18:00:00Z",
  "ownerTeamId": "team-checkout",
  "verification": {
    "runtimeReady": true,
    "smokeTestsPassed": true
  },
  "statusUrl": "https://platform.example.org/previews/orders-pr-217"
}
~~~

IDs, URLs, timestamps, and results in the example are **hypothetical data**. Ready status is only valid per the conditions defined in the contract; to use this response for review, clients must still verify **`requestedRevision` matches `observedRevision`** and appropriate preview viewing permissions.

## 9. Integrating Git/SCM Events and Manual Requests

Depending on the workflow, these events can affect the environment:

| Event | Potential intent generated | Notes |
| --- | --- | --- |
| PR opened | Record demand; may auto-request if conditions are met. | Should not provision full resources before actual need. |
| PR label/comment/command | Request preview per requester permissions. | Authenticate actor and event; do not treat comments as admin commands. |
| New commit / synchronize | Update revision to deploy. | Cancel/supersede old rollouts to prevent out-of-order deploys. |
| Review requested | Can notify link or trigger per policy. | Do not auto-grant reviewer permissions beyond repository scope. |
| PR converted to draft | Can pause/cancel per rules. | Must preserve state and notify before deleting data. |
| PR reopened | Can recreate or resume if valid. | Do not blindly restore expired old permissions. |
| PR merged/closed | Request cleanup. | Must handle lost, duplicate, and out-of-order webhooks. |
| Timer/expiry | Reclaim or warn of expiration. | Periodic reconciler must operate when SCM webhooks fail to arrive. |

### Webhooks are input data, not authority

- Verify webhook origin (signature, secret/verification per provider).
- Fetch **repository/PR ID and latest state** from the authoritative API when deciding sensitive operations.
- Check the actual actor, current permissions, and policy.
- Deduplicate events by event ID, repository/PR/revision; prevent replays within allowed scope.
- Do not arbitrarily trust branch names, URLs, commands, or parameters from external contributions.
- Record audits: which event, which actor, which rule, and which decision changed the environment.

If a user clicks Create Preview from the portal, the backend must still run **the same checks and quotas** as when the request comes from CI/webhooks.

## 10. Security with Untrusted PRs and Fork Contributions

This is a critical boundary: **code in a PR can execute arbitrary commands during build or service startup**. An external contributor can modify the Dockerfile, build scripts, test scripts, package lifecycle hooks, startup command, or HTTP endpoints.

### Minimum threat model

| Threat | Failure mode | Design mitigation |
| --- | --- | --- |
| **Exfiltrate secrets** | PR code reads CI/cloud tokens and sends them outbound. | Do not inject production secrets into build/preview; scoped identities and egress controls. |
| **Privilege escalation** | PR code runs on a runner with account provisioning permissions. | Separate trusted controller from untrusted build/runtime; do not share admin tokens. |
| **Cross-environment access** | Preview calls production database or another team's secrets. | IAM, network isolation, data boundaries, and negative tests. |
| **Supply-chain attack** | Dependency/build scripts execute malicious code. | Build isolation, provenance, dependency/image scanning; do not trust the build stage. |
| **Abuse compute** | PR spawns crypto-mining, loops, or heavy workloads. | Quotas, rate limits, timeouts, policies, and anomaly monitoring. |
| **Malicious preview URL** | PR deploys phishing or harvests reviewer credentials. | Appropriate domains and auth, untrusted-environment warnings, limit data. |
| **Persistence after deletion** | Tokens, volumes, or cloud resources persist after PR close. | Verified cleanup and identity revocation, periodic reconciliation. |

### Mandatory conditions when running untrusted code

1. Do not let PR code run directly in a workflow holding **repository write tokens or cloud administrator privileges**.
2. Do not pass sensitive secrets or access tokens into processes/containers running PR code.
3. Restrict permissions, egress, storage, and runtime; use an isolation level suited to the threat model.
4. Enforce policies on registries, artifacts, image execution, container privileges, and resource limits.
5. For fork PRs or untrusted sources, require **maintainer approval** or run build/test only in a highly restricted sandbox; do not auto-create environments with internal system access.
6. Do not treat a command in a PR author's comment as sufficient to grant elevated permissions.

CI workflows running in privileged contexts while checking out untrusted PR code are a risky pattern. **Do not run PR contents with high-privilege credentials just to build previews faster.** Separate privileged request/provision validation from building and running unreviewed code.

## 11. Artifact and Revision Fidelity: Which Version Is the Reviewer Viewing?

A preview only aids review when users know **exactly which change it is running**.

| Signal | Purpose |
| --- | --- |
| **Repository ID + PR ID** | Traces back to the change proposal. |
| **Commit SHA** | Identifies the exact PR revision. |
| **Build run ID** | Links to build/test logs and results. |
| **Artifact digest** | Identifies the exact artifact deployed. |
| **Deployment ID** | Shows which rollout applied the artifact. |
| **Observed revision/digest** | Verifies real runtime converged to the desired version. |
| **Readiness + smoke test result** | Determines whether the deployment is usable for review. |
| **Last updated / source** | Avoids mistaking stale data or pending builds. |

A tag like `pr-217` can be reassigned when a PR pushes new commits. If only the tag is displayed, reviewers struggle to know which version is running. Pin digests and display **desired revision** alongside **observed deployment revision**.

### When a PR receives a new commit

If rollout A is in progress and commit B arrives:

1. Record B as the new desired revision.
2. Mark deployment A as stale or cancel/supersede it if safe.
3. Build B in the appropriate context and verify the artifact.
4. Run rollout B via the workflow, preventing old events from deploying A after B.
5. Only announce **Ready for revision B** once runtime and checks confirm B.
6. If B fails, clearly display **“last healthy revision A; latest requested B failed”**—never call A a preview of B.

This prevents reviewers from accidentally approving an unviewed revision.

## 12. Preview URLs and Reviewer Access Control

Preview URLs are a very useful output, but they can also expand the attack surface.

### Access patterns

| Access method | Benefit | Risks / conditions |
| --- | --- | --- |
| **Private VPN/internal network** | Easy to restrict to internal members. | Not every external reviewer can access it. |
| **SSO-gated URL** | Permissions by identity, review group, and lifespan. | Must authenticate at the gateway, not just inside the app UI. |
| **Signed expiring link** | Shareable for time-bounded reviews. | Links can leak if forwarded; TTL, audience, and auditing must be appropriate. |
| **Public random URL** | Simple access, convenient for non-sensitive demos. | Hard-to-guess URLs are not a security mechanism; unsuitable for sensitive data. |

**Random DNS and HTTPS do not automatically ensure authorization.** If a preview contains internal data or unreleased logic, appropriate access controls are required. Do not use production cookies, sessions, or tokens in previews by default.

### URL and TLS design

- Use a dedicated preview subdomain, e.g., `https://pr-217.orders.preview.example.org`.
- Maintain a stable mapping from environment ID to ingress/runtime target.
- Provision TLS via a trusted mechanism; do not skip certificate validation for speed.
- Delete ingress and certificate/DNS mappings with the lifecycle; verify no leftover resources remain.
- Use proper host isolation/cookie scoping to prevent session bleed between previews and the main product.
- Consider `robots/noindex`, CSP, and access limits when appropriate; **`noindex` does not replace authentication**.
- Do not let one preview hijack the hostname of another preview or production.

A UI can display “Protected preview · PR #217 · revision abc123 · expires 18:00 UTC” so reviewers understand the context and temporary nature.

## 13. Preview Data: Reproducible and Free of Real Side Effects

An ordering system preview may need a database, queue, mock payment gateway, email/SMS sandbox, and fake orders. Data must support review without triggering real transactions or violating policies.

| Need | Usually appropriate safe approach |
| --- | --- |
| Screen and basic flow review | Versioned synthetic fixtures, deterministic seeded data. |
| Schema migration testing | Temporary database with representative schema/structure, verified migration script. |
| Partner API testing | Sandbox endpoints or contract mocks; dedicated test keys. |
| Edge case testing | Generators producing missing data, large orders, simulated payment failures. |
| Performance testing | Targeted datasets and capacity; do not extrapolate from `preview-small`. |
| Reproducing bugs occurring only on real data | Controlled data workflow with classification, processing/anonymization, and required approvals. |

### Fixture and test versioning

Fixture sets should tie their **version/seed** to the build or test suite. If a reviewer opens a URL today and sees a different order than yesterday, it is hard to tell whether the change came from new code or modified test data.

Publish clearly:

- How to reset preview data.
- Whether data is wiped on revision updates.
- Which dependencies use a shared sandbox and which data is per-PR.
- Retention of logs and evidence after preview deletion.
- How failed or irreversible schema migrations are handled.

**Never assume a production database can be copied verbatim to previews.** When an organization permits using processed data from production, permissions, re-identification risk, retention, and actual deletion must be assessed.

## 14. Dependency Sets: Clone Every Service or Use a Shared Sandbox?

A frontend PR may need a backend; a backend PR may need a database, queue, search, and payments. Cloning an entire microservices ecosystem per PR multiplies cost and slows provisioning.

### Three dependency models

| Model | When to use | Trade-offs |
| --- | --- | --- |
| **Full isolated stack** | Changes spanning multiple interacting services. | Complex, heavy compute/storage, requires consistent data. |
| **Changed service + shared sandbox dependencies** | Most PRs for a relatively independent service. | Requires test data isolation and protection of the shared environment. |
| **Changed service + mocks/stubs/contracts** | UI review, local behavior, fast tests. | Cannot verify all real runtime interactions. |

A golden path should pick **sufficient fidelity for the goal**, rather than defaulting to a single model. If shared dependencies hold data or side effects altered by multiple PRs, partition data namespaces, test tenants, schemas, or use isolated fixtures.

### Cross-repository previews

For changes spanning both frontend and backend, define a clear **composition manifest**:

- Which PR/revision of each service is composed into the preview?
- Which baseline version do the remaining services use?
- Who owns version selection and rollback?
- When one PR closes, does it break a preview still used by another team?

Do not globally mutate a shared sandbox deployment just to review one PR if doing so affects other teams.

## 15. Quotas, Lifespan, and Cost Decisions

On-demand environments are only sustainable if quotas and lifecycles are built right into the contract.

| Control | Illustrative example | Purpose |
| --- | --- | --- |
| **Concurrent preview count** | Max 4 active previews/team. | Prevents one team from exhausting the sandbox. |
| **Per-preview CPU/memory/storage** | 1 vCPU request, 2 GiB memory request, 10 GiB PVC. | Optimizes for typical review needs. |
| **Aggregate quota** | Total 6 vCPU requests/team for previews. | Controls many concurrent PRs. |
| **Managed resources quota** | Databases, load balancers, IPs per team. | Prevents cost overruns outside the cluster. |
| **Rate limit** | Max creation requests per hour. | Prevents abuse and request storms. |
| **TTL** | 24 hours, max extensions per policy. | Avoids holding resources after demand ends. |
| **Idle suspension** | Can sleep after defined inactivity. | Reduces compute cost when appropriate for resource type. |
| **Budget notification** | Alerts owner when forecast thresholds are crossed. | Provides cost transparency and early action. |

**Quota differs from capacity.** A team may have 2 vCPU left in quota, yet the cluster has no suitable node; that is a **capacity** error, not a quota error. **Budget** is a financial constraint that may rely on lagging billing data; it does not replace admission quotas.

### Demand calculation example

Suppose 8 teams each have at most 4 concurrent previews, and each preview requests 1 vCPU and 2 GiB RAM. Maximum requested demand if all are fully used is **32 vCPU requests and 64 GiB RAM requests**, excluding system overhead, headroom, databases, networking, and logs. This is an **allocation estimate**, not actual utilization or real cost.

A pilot can collect actual utilization and active review duration to decide whether to lower quotas, use scale-to-zero, or create previews only upon label/command.

## 16. Quota Admission Must Be Safe Under Concurrent Requests

If one slot remains and two PRs create previews simultaneously, checking quota in the UI and provisioning afterward can let both exceed the limit.

The admission journey needs to:

1. Check identity/authorization and policy.
2. Check class/profile, data classification, and target.
3. Check per-instance, team, managed service, and concurrency quotas.
4. **Reserve** resources/quotas safely under concurrent requests.
5. Start the workflow; track reserved/allocated/used and resource IDs.
6. Convert reservation to allocation once resources exist and are verified.
7. On failure, clean up and release the reservation in a controlled manner.

Building a custom quota ledger is unnecessary if suitable native quotas/admission exist. However, **checks must occur in an authoritative backend**, not just in the portal or a comment bot.

### When quota is exhausted

The system should return a clear message:

> `team-checkout` currently has 4/4 active previews. You can delete a no-longer-needed preview, wait until TTL expiration, or request a time-bound quota increase per policy.

This information is far more useful than opening a generic “platform broken” ticket and forcing support to hunt for the reason.

## 17. Preview Creation Flow from Reviewer Request

~~~mermaid
sequenceDiagram
    actor Review as Developer / Reviewer
    participant SCM as Git/SCM
    participant API as IDP Preview API
    participant POL as AuthZ + Policy + Quota
    participant CI as Isolated build + artifact registry
    participant WF as Provision / Deploy workflow
    participant ENV as Preview runtime
    participant CAT as Catalog / status

    Review->>SCM: Request preview on PR 217
    SCM->>API: Verified event (repo, PR, actor)
    API->>SCM: Verify PR state, revision, and actor context
    API->>POL: Authorize + admit + quota reservation
    alt Invalid
      POL-->>API: Denied + reason
      API-->>Review: Reason and valid options
    else Valid
      POL-->>API: Allowed, reserved
      API->>CI: Build revision in sandbox
      CI-->>API: Build result + digest
      API->>WF: Provision/refresh preview per profile
      API-->>Review: Request ID + status link
      WF->>ENV: Provision identity, network, DB, deploy digest
      ENV-->>WF: Readiness + resource IDs
      WF->>ENV: Seed synthetic fixtures + smoke checks
      ENV-->>WF: Verification result
      WF->>CAT: Publish owner, revision, URL, TTL
      WF-->>API: Ready for revision
      API-->>Review: Preview link + evidence
      Review->>ENV: Open preview per permissions
    end
~~~

The diagram is a conceptual model. In practice, CI might build before the preview request is approved if the build is isolated and properly permissioned; or build while quota is reserved. Decide **when to reserve quota** to avoid holding it too long for failed builds while still preventing unauthorized resource creation.

### “Ready for review” conditions

A container merely being `Running` is insufficient. Depending on the profile, verify:

- Artifact digest matches the requested revision.
- Rollout reaches readiness and endpoint/TLS/routing work.
- Reviewer auth/RBAC matches policy.
- Database/dependencies and fixtures are in the proper state.
- Critical smoke tests complete successfully.
- Catalog/status includes owner, TTL, source/timestamp, and relevant runbooks.
- If a condition cannot be checked, record **Unknown or Partial**—never falsely report Ready.

A preview can be **Ready yet not acceptance-tested**; status semantics must be defined upfront so reviewers do not over-interpret them.

## 18. Managing State as the PR Continues Changing

A preview is a live environment during review, not a one-off immutable snapshot.

~~~mermaid
stateDiagram-v2
    [*] --> NotRequested
    NotRequested --> Validating: request
    Validating --> Rejected: policy/authorization
    Validating --> Queued: admitted
    Queued --> Building
    Building --> Provisioning: artifact accepted
    Provisioning --> Verifying
    Verifying --> Ready: checks passed
    Building --> Failed: build error
    Provisioning --> Failed: resource error
    Verifying --> Failed: health/test error
    Failed --> Building: corrected revision or safe retry
    Ready --> Updating: new PR revision
    Updating --> Verifying: deployed
    Updating --> Failed: rollout error
    Ready --> Paused: idle/owner request
    Paused --> Updating: resume
    Ready --> Expiring: TTL/PR closed
    Paused --> Expiring: TTL/PR closed
    Failed --> Expiring: cleanup authorized
    Expiring --> Deleting
    Deleting --> Deleted: cleanup verified
    Deleting --> CleanupFailed: partial cleanup
    CleanupFailed --> Deleting: reconcile/retry
    Deleted --> [*]
    Rejected --> [*]
~~~

These states are suggestive; a real system must **distinguish request status, environment status, and deployment status**. When a new build fails, the environment may still be running the old revision. The UI must state clearly: **a healthy environment runtime for an old revision** does not mean **the new PR revision was successfully reviewed**.

### Step-by-step display

| Stage | What the developer should see |
| --- | --- |
| Validation | Are PR/revision valid, is actor authorized, which profile will be used? |
| Queued | Waiting for which capacity, quota reservation, or approval? |
| Building | Build run ID, test/scan results, and artifact digest. |
| Provisioning | How far have namespace/resources/database/identity progressed? |
| Verifying | Are health, routing, smoke tests, and fixtures passing? |
| Ready | URL, observed revision, expiry, owner, logs, and links. |
| Updating | New revision deploying; which revision is currently serving? |
| Deleting | Which resources are deleted, which are pending? |
| Failed/CleanupFailed | Reason code, failed step, retry guidance, and support owner. |

## 19. Idempotency, Duplicate Webhooks, and Late Old Versions

Retried or out-of-order webhooks are situations you must prepare for. PRs can also be force-pushed, closed then reopened, or triggered simultaneously by multiple reviewers.

### Common race scenario

A PR moves through three revisions: **A → B → C**. Build C finishes quickly while build B lags and returns late. If the controller takes the “most recently finished” artifact rather than checking **desired revision**, B can overwrite an environment already running C.

Safe design:

1. Use a stable environment ID for **PR + profile + scope**.
2. Give each request a clear idempotency key and run ID.
3. Record desired revision alongside a request generation.
4. Completing events/workers must verify the generation is still valid before applying.
5. When an old generation is superseded, discard stale results or handle cleanup safely.
6. Update the catalog to “ready for revision X” only from a verified observed deployment.
7. When retrying a request, reconcile already-created resources before recreating.

### API timeout after resource creation

If the cloud API accepted a database create command and the connection timed out, a retry must not unconditionally invoke create again. The workflow should query the resource by **request/resource identity**, verify its state, and resume from the right step. If indeterminate, report **Unknown/Reconciling** rather than creating a second resource.

**Idempotency does not mean every execution step can auto-rollback.** Schema migrations, sent emails, or external transactions can have irreversible effects; previews should use sandboxes and synthetic data to lower risk.

## 20. Reclaiming Environments: Closing the PR Is Only One Trigger

A common mistake is deleting the namespace when a PR closes and assuming all resources vanished. Previews can still leave **databases, backups, storage volumes, DNS, load balancers, public IPs, IAM, secret references, logs, and external sandbox accounts**.

### Lifecycle triggers

- PR merged/closed.
- TTL expired; no valid extension.
- Authorized user clicks Delete.
- PR transitions state per rules; e.g., long-idle draft paused.
- Resources lack an owner or violate published policy.
- System detects an orphaned preview after a lost webhook.

### Verified cleanup flow

~~~mermaid
flowchart TD
    EVENT["PR close / TTL / authorized delete"]
    VALIDATE["Verify actor, source, scope, and dependencies"]
    DRAIN["Notify / stop routing and workloads"]
    REVOKE["Revoke identity, tokens, and secret access"]
    RET["Check retention and resource ownership"]
    DEL["Delete compute, DB, storage, DNS, LB..."]
    CHECK{"Provider inventory confirms cleanup?"}
    DONE["Mark Deleted + release quota + audit"]
    RETRY["CleanupFailed, retry / escalate"]
    EVENT --> VALIDATE --> DRAIN --> REVOKE --> RET --> DEL --> CHECK
    CHECK -->|"Yes"| DONE
    CHECK -->|"No"| RETRY
    RETRY -. "reconcile" .-> DEL
~~~

If a data backup must be kept per policy, the record must note the **validly retained resource, owner, and lifespan**. Do not delete a shared database just because one preview's TTL expired, nor release quota before knowing the resources covered by that quota are actually cleaned up.

### What if a webhook is lost?

A **periodic reconciler** needs to compare:

- Environment registry and TTLs.
- PR status from the authoritative SCM.
- Actual resource inventory in runtime/cloud.
- Reservations, allocations, and owner mappings.

When orphaned resources are found, the controller handles them per policy or escalates to the authorized owner. Cleanup must be **idempotent** so retries do not accidentally destroy another resource.

## 21. Reuse, Suspend, and Wake to Reduce Cost

Not every preview is viewed immediately after creation. An on-demand model can optimize via:

### Reusing the same environment when the PR pushes new commits

Keep the environment ID, DNS, and resource bindings if the profile allows, then deploy the new artifact revision. This reduces resource creation time and address churn, though data migrations must be controlled.

### Pause/scale-to-zero when idle

Reduce compute when there are no requests or reviewers; when a user opens the URL, the system wakes it or lets them click Resume. Clarify:

- Cold-start latency.
- Is data preserved?
- Do databases, storage, and load balancers continue incurring charges?
- How to detect idle without wrongly killing long-running tests.
- Whether TTL continues ticking while paused.

### Pools or shared dependencies

Expensive resources can be shared if data and permissions are isolated: mock servers, registries, test identity providers, some caches, or sandbox endpoints. However, shared dependencies must have owners and blast-radius limits; one preview must not cause another preview's tests to fail.

## 22. What Roles Do Golden Paths, Templates, and the Service Catalog Play?

Previews should integrate into the IDP developer journey rather than becoming a separate silo:

| IDP capability | Role in previews |
| --- | --- |
| **Software template** | Configures default health checks, pipelines, test harnesses, telemetry, and resource metadata. |
| **Service catalog** | Records service owner, PR/environment links, preview status, expiry, deployments, and support contacts. |
| **Self-service API/CLI/portal** | Accepts Create/Update/Extend/Delete per validated, authorized contract. |
| **Golden path** | Connects code → build → isolated runtime → test data → endpoint → review evidence → cleanup. |
| **Policy/guardrails** | Verifies actor permissions, code trust, resource profiles, quotas, data/network policies, and auditing. |
| **CI/CD and artifact registry** | Builds revisions, verifies provenance, scans/tests, manages digests and rollouts. |
| **Observability** | Logs, metrics, traces, provisioning status, capability SLIs, and incident support. |
| **Environment controller** | Manages logical identities, resources, TTLs, retries, cleanup, and reconciliation. |

The catalog **should not become the authoritative source** of health/deployment if runtime/CI is authoritative. The catalog can display summarized state with **`source`, `observedAt`, `freshness`** and links back to the source systems.

### What should templates generate?

A preview-capable service template can provide:

- Health/readiness endpoints and sample smoke tests.
- `serviceId`, owner, and artifact provenance metadata.
- CI job building in the properly permissioned context.
- Reference to a standard preview profile.
- Config manifests for tests, fixtures, and dependency contracts.
- Observability labels tagging `serviceId`, `environmentId`, and revision.
- README explaining how to request previews, check status, and clean up.

**Templates provide a starting point**, but do not automatically upgrade services created from older templates. Versioning, deprecation, and migration paths are needed for security/contract changes.

## 23. Preview Interface on the PR and in the Portal

Reviewers need **minimal clicks, clear information, and minimal version confusion**.

A useful PR status block can say:

~~~text
Preview: READY FOR REVIEW
Service: orders-api
PR: #217
Environment: orders-pr-217
Profile: preview-web-small
Deployed revision: abc123def456
Artifact: sha256:<verified-digest>
Access: project reviewers (SSO)
URL: https://pr-217.orders.preview.example.org
Smoke tests: 12 passed / 0 failed
Expires: 2026-12-02 18:00 UTC
Owner: team-checkout
Links: build | deployment | logs | request status | delete
~~~

This is an **illustrative display**, not real state. The UI must read state from sources and verify revisions. If a new build fails while the old version still runs, display:

> **Update failed for revision B. Preview is still serving revision A.**

Such a message is far more helpful than a green “Open preview” button without context.

### When no preview exists yet

Display:

- **Not requested:** Create Preview (with profile, quota, and expected limits).
- **Not eligible:** reason/remediation path, no misleading button.
- **Quota exhausted:** team quota and active previews eligible for reclamation.
- **Awaiting approval:** decision-maker, status, and tracking path.
- **Expired:** can Recreate if PR is still valid and policy permits.

Depending on the source system, PR comments/status checks/commit deployment links may be sufficient for a pilot; **no need to build a full portal before proving value**.

## 24. Measuring Impact: Review Speed, Quality, and Cost

Many preview opens do not by themselves prove improved developer experience. Measure **actual review tasks**, reliability, and operational cost.

| Category | Metric | What to clarify |
| --- | --- | --- |
| **Useful adoption** | Rate of eligible PRs with previews requested and actually used. | Do not treat every PR without a preview as a failure. |
| **Time to usable preview** | From valid request to Ready for specified revision. | Separate queue, build, provisioning, deployment, and verification. |
| **Reviewer task success** | Rate of reviewers completing scenarios on previews. | Record reasons: auth, data, stale revision, app bug. |
| **Update fidelity** | Rate of previews matching desired PR revision when marked Ready. | Must compare observed digest, not just tags. |
| **Review lead time** | Time from review request until changes can be verified. | Segment PRs needing previews from those that do not. |
| **Provisioning reliability** | Rate of requests succeeding, failing, and getting stuck per step. | Valid policy rejections are not system errors. |
| **Isolation incidents** | Verified IAM/network/data violations. | Do not trade safety to shave a few minutes. |
| **Cleanup timeliness** | Rate of expired instances reclaimed within target. | Check out-of-namespace resources, quotas, and secrets. |
| **Orphan resource rate** | Resources lacking a valid owner/instance. | Distinguish policy-retained resources from leaks. |
| **Cost efficiency** | Total cost, cost per used preview-hour or per successful review. | Explicit billing lag, shared costs, and definition of “used.” |
| **DX** | Ease of opening, debugging, fewer support questions, and satisfaction. | Survey both reviewers and PR-authoring developers. |

### Creation time and review wait time are two metrics

If previews are created only when reviewers demand them, **time to Ready** starts at the **valid request**, not when the PR opened. Yet to know if reviewers wait too long, also examine when review was requested versus when the preview became usable. Separating timestamps distinguishes waiting because nobody clicked Create from backend wait.

### Hypothetical numbers example

Suppose a week has **120 PRs**, of which **45 PRs need preview review**, **40 PRs requested previews**, and **36 previews were actually opened**. Then:

- **Request adoption among eligible PRs:** 40/45 ≈ 88.9%.
- **Actual preview use among requested PRs:** 36/40 = 90%.

These rates do not prove the environment is safe, reviews are effective, or costs are justified. Compare them alongside lead time, failures, bugs caught pre-merge, cleanup, and feedback. The figures above are purely **hypothetical data illustrating measurement**.

## 25. Operating the Preview Capability as an Internal Product

Previews create ongoing support responsibilities. A group must be assigned to manage:

1. **Product ownership:** understand review demand, curate profiles, and prioritize improvements by outcome.
2. **Platform/API ownership:** contracts, CI integration, provisioning, quotas, policies, versioning.
3. **Runtime/infra ownership:** capacity, network/identity, execution environments, and provider errors.
4. **Security ownership:** code/data classification, permissions, audits, exception policies.
5. **Application ownership:** business logic, test scenarios, fixture schemas, and service correctness.
6. **On-call/support contract:** contact channels, runbooks, response times suited to class and impact.

A preview sandbox with a limited internal SLA does not necessarily need 24/7 support, but users must know that. If a preview breaks during an important demo, there must be a defined **support owner and recovery path** rather than bouncing across chat rooms.

### Runbook for common failures

| Symptom | First check | Teams typically involved |
| --- | --- | --- |
| Request denied | Actor, repo/PR state, profile, policy decision. | Platform API + owner if exception needed. |
| Build failure | Revision, build log, dependencies, tests, and artifact provenance. | Application developer; platform if shared runner failed. |
| Preview 404 | DNS/ingress mapping, deployment readiness, auth gateway, TTL. | Platform/runtime and application. |
| Stale preview | Desired vs. observed revision/generation, stale events. | Platform controller and CI owner. |
| Database migration error | DB readiness, schema version, migration log, fixtures. | Application/database owner with platform support. |
| One PR sees another PR's data | Isolation/data tenant binding, identity, shared dependency. | Security + platform + application; prioritize risk response. |
| Cleanup stuck | Resource inventory, owner/consumers, provider errors, quota ledger. | Platform/infra owner; security if credentials remain active. |

A well-operated preview feature **reduces repetitive tickets** and boosts developer self-diagnosis. If every failure requires a platform engineer running secret commands, self-service is only skin-deep.

## 26. Common Anti-Patterns

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| **Every PR auto-creates a full stack.** | Huge cost, capacity, and cleanup pressure; many unused instances. | On-demand/conditional triggers, goal-based profiles. |
| **Fork PR code runs with admin cloud tokens.** | Risk of secret theft or privilege takeover. | Separate trusted controller from untrusted build/runtime, least privilege. |
| **Using only branch names as identifiers.** | Collisions, rename/force-push issues, and bad mappings. | Stable repository/PR IDs and revision generations. |
| **Using mutable tags without recording digests.** | Reviewers do not know which commit is running. | Artifact provenance, desired/observed digests, and timestamps. |
| **Public previews relying on hard-to-guess URLs.** | Leaks features, data, or login sessions. | Auth gateways, audience checks, isolation, and policy-compliant TLS. |
| **Using production secrets or databases in previews.** | Leak risk and business side effects. | Synthetic data, sandbox integrations, and scoped identities. |
| **One preview overwrites a shared service.** | Breaks another PR's tests or affects staging. | Isolated instances or sandbox dependencies with separated data. |
| **Returning Accepted but displaying Ready.** | Reviewers hit broken endpoints and ask support. | Verify real conditions and publish step-level status. |
| **Last-arriving webhook wins.** | Old revision overwrites new revision. | Generations, idempotency, order-aware reconciliation. |
| **Not handling lost PR close events.** | Environments live forever. | TTLs and periodic registry/SCM/cloud reconciliation. |
| **Deleting only the namespace.** | DBs, IPs, LBs, storage, tokens remain. | Inventory-based cleanup and verification before releasing quota. |
| **Quotas only in UI.** | Other workflows/CI exceed limits. | Authoritative backend admission and enforcement. |
| **One profile for both load tests and UI previews.** | Too expensive or fails test requirements. | Profiles by risk, workload, and resource plan. |
| **No owner, support, or budget.** | Orphaned resources, platform becomes a new bottleneck. | Product/capability owners, resource attribution, and runbooks. |
| **Reporting “preview success” purely by URLs created.** | Ignores review usability, stale builds, security, and cleanup. | Measure task completion, fidelity, reliability, cost, and DX. |

## 27. Case Study: Previews for Checkout Flow Changes

A company has **eight backend/frontend teams**, averaging 120 PRs per week. Product/design wants live test versions for UI and checkout flow changes, yet staging is currently shared and all PRs queue up. One team proposes creating a Kubernetes namespace per PR, copying the staging database, and automatically configuring a public URL.

Current issues:

- Not every PR needs a preview; many only touch docs or unit tests.
- Some PRs come from external forks.
- CI runners hold repository write tokens and overly broad cloud permissions.
- Staging contains data potentially linked to real users.
- PRs can receive rapid consecutive commits; sometimes old builds finish after new builds.
- Managed DBs and load balancers persist even after namespaces are deleted.
- Teams need cost limits while making it easy for reviewers to spin up previews.

### Analysis tasks

1. **Demand:** identify which PRs need previews and conditions for automatic, manual, or label-based creation.
2. **Identity design:** propose stable repo/PR/environment IDs, revision generations, artifact digests, and deployment IDs.
3. **Security:** show how to separate the trusted control plane from untrusted PR code, especially for fork PRs and CI tokens.
4. **Data:** replace copying the staging database with fixture/synthetic data and sandbox dependencies; specify controlled exceptions.
5. **Reviewer access:** choose among SSO-gated URLs, private networks, and public access; explain trade-offs.
6. **Contract:** define inputs/outputs, profiles, quotas, TTLs, Ready status, and how API/CLI/SCM events are used.
7. **Concurrency:** when a team has one preview slot left, how should two simultaneous requests handle quota reservation?
8. **Revision fidelity:** build B finishes after C; what must the controller do so reviewers do not accidentally inspect B?
9. **Failure:** database is created but workflow times out; how should reconciliation work before retrying?
10. **Cleanup:** describe steps for PR close, lost webhooks, backups, IPs, DNS, secrets, and quotas.
11. **Measurement:** select metrics for time to Ready, actual preview usage rate, review task success, isolation incidents, orphaned resource rate, and cost.
12. **Ownership:** who handles checkout code bugs, runner/provisioning failures, misconfigured permissions, fixture data, and cleanup?

### Reference approach

A sound option is **on-demand previews for PRs changing UI or business flows**, triggered by authenticated maintainers/reviewers or trusted rules. The API checks PR source and actor, selects **`preview-web-small`** with isolated namespace/network/IAM in a sandbox, uses synthetic checkout fixtures and a payment sandbox; PR code has no access to privileged tokens. Artifacts are digest-pinned with revision/generation, announcing Ready only when rollout and smoke tests pass. URLs are access-controlled with expiry and catalog links; TTL combines cleanup-on-close with reconciliation deleting out-of-cluster resources.

A full dedicated stack is not always needed for every PR. For complex apps, combine an isolated changed service with shared sandbox dependencies; if data/threat models prohibit shared runtimes, increase isolation. **The primary value is enabling fast, safe reviews on demand**, not creating lots of namespaces.

## 28. Checklist Before Opening Previews to Other Teams

### Demand and experience

- [ ] Clear pilot team, PR types needing previews, and review scenarios.
- [ ] Known create/update/delete triggers and authorized requesters.
- [ ] Reviewers see PR, revision, environment, URL, owner, status, and expiry.
- [ ] Clear notification when a new build fails while the preview still serves an older revision.

### Safety and guardrails

- [ ] Distinguish PR author, requesting actor, and privileged machine identity.
- [ ] Do not run untrusted code with privileged CI/cloud credentials.
- [ ] Enforce isolation for network, IAM, data, compute, storage, and quotas.
- [ ] Do not use production secrets or real data outside policy.
- [ ] Protect URLs and logs for the appropriate review audience.
- [ ] Enforce policies at API/backend/IAM/runtime, not just UI.

### Revision and lifecycle management

- [ ] Stable IDs for repo/PR/environment; clear artifact digest and observed revision.
- [ ] Handle duplicate/out-of-order webhooks, retries, and request concurrency.
- [ ] Implement idempotency, resource inventory, and partial-failure recovery.
- [ ] Implement TTL, cleanup-on-close, lost-event reconciliation, and resource deletion verification.
- [ ] Release quotas based on actual cleanup results, not just after deleting a namespace.

### Operations and outcome measurement

- [ ] Defined platform capability owner, runbooks, support channels, and support boundaries.
- [ ] Metrics for provisioning, update fidelity, review usage, failures, cleanup, and cost.
- [ ] Feedback from reviewers and developers on usability, bad data, and wait times.
- [ ] Criteria to expand or halt the pilot based on real outcomes and risks.

## 29. Takeaways

- **On-demand PR previews** provision environments for review/testing when genuine demand exists; creating full stacks for every pull request is unnecessary.
- **A preview is a temporary logical context** with an environment ID, owner, artifact/revision, access permissions, resources, status, and lifecycle.
- **Separate untrusted code from the privileged control plane**: PR code, especially from forks, must never receive cloud tokens, secrets, or production permissions by default.
- **Reviewers must know the exact running revision.** Link commit, build run, artifact digest, and observed deployment; never mark an old version as Ready for a new revision.
- **Self-service requires contracts and guardrails**: actors, policies, quotas, isolation, data, URL authorization, idempotency, retries, and error statuses.
- **Synthetic fixtures and sandbox integrations** are useful defaults to prevent side effects and real data leaks.
- **TTLs and cleanup are part of creation.** Close webhooks are insufficient; reconcile resources, clean up secrets/DNS/DBs properly, and verify before releasing quotas.
- **Measure value via review tasks**, not just environments created: time to Ready, usage rate, fidelity, test success, DX, reliability, isolation incidents, and cost.
- **Golden paths, APIs, CI, catalog, and observability** should connect into a discoverable journey operated as an internal product.

**Self-review question:** If a fork contributor submits PR #217 and a reviewer wants a live preview, yet the build needs secrets, the PR was just force-pushed, and preview quota is nearly exhausted, how would you design **authorization decisions, isolated builds, revision tracking, resource profiles, Ready status, access-controlled URLs, and cleanup** so reviewers can use the preview without creating unauthorized access paths or orphaned resources?
