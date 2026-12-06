# Defining Use Cases and Initial Value Scope for Backstage

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **problem to solve**, **use case**, **Backstage capability**, and **measurable value**.
2. Survey the needs of developers, the platform team, and stakeholders to select the most impactful workflows.
3. Propose an MVP (Minimum Viable Product) scope for a developer portal built on **Software Catalog**, ownership metadata, **Software Templates**, and **TechDocs**.
4. Define boundaries for data, DevOps integrations, identity, authorization, operations, and self-service depth.
5. Build acceptance criteria, value metrics, and a pilot plan to decide whether to scale the portal further.

## 1. Why Define Use Cases Before Building the Portal?

Backstage is an open platform for building a **developer portal**. A portal can offer a software catalog, technical docs, project templates, plugins, and links to DevOps tools. However, assembling many links into one interface does not automatically help developers finish work faster.

Within **DEVOPS_BACKSTAGE**, the goal is to combine the Software Catalog, ownership metadata, Software Templates, TechDocs, plugin development, DevOps integrations, identity management, and secure deployment into a long-term operable self-service experience. To achieve this, the platform team must first answer four questions:

- **Who** is facing friction, and in what situation?
- **Which tasks** currently take too long, require manual handoffs, or carry error risks?
- **Which Backstage capability** directly changes the outcome of that task?
- **How will we measure** whether the portal created real value, rather than just attracting page views?

For example, "install a CI/CD plugin" is a solution idea. A sharper problem statement is: "When a release fails, developers must open three different systems just to find the pipeline, logs, and service owner." An appropriate use case is: "From a service's Catalog page, immediately reach the pipeline and accountable team." The expected value is **reducing time to find the right information during incident response**.

| Concept | Question to Answer | Backstage Example |
| --- | --- | --- |
| **Problem** | What obstacle are users facing? | Unclear which team owns `payment-api`. |
| **Use case** | What does the user want to accomplish? | Find the owner and support channel for `payment-api`. |
| **Capability** | Which component solves it? | Software Catalog, `Component`, `Group`, ownership relations. |
| **Outcome** | What improves after adoption? | Faster owner lookup; fewer requests sent to the wrong team. |
| **Metric** | What evidence should be collected? | Time to find owner in a task test; % of services with a valid owner. |

A **good use case** describes the actor, trigger, sequence of steps, desired outcome, and success condition. It should never be just the name of a page, plugin, or feature.

## 2. Surveying Users and Current Workflows

### 2.1. Identifying User Groups

Backstage users have different motivations. Select real target groups instead of assuming every developer needs the same interface.

| User Group | Common Tasks | Questions to Investigate | How the Portal Can Help |
| --- | --- | --- | --- |
| Application developers | Find services, repos, APIs, docs, create projects | Don't know where services live; setup steps are hard to repeat | Search services, read docs, and use standardized templates |
| Operations / on-call responders | Find owners, dashboards, pipelines, runbooks during incidents | Time wasted switching across tools | Navigate from service page to verified links and accountable contacts |
| Platform engineers | Provision environments and service creation workflows | Many repetitive tickets; incomplete requests | Controlled self-service via Software Templates |
| Tech leads / engineering managers | Track systems, lifecycles, and service accountability | No consistent picture of the software portfolio | Catalog with clear metadata, relations, and status definitions |
| Security / governance teams | Audit accountability and access controls | Missing owners, over-privileged automation, data leaks | Verifiable metadata, permission policies, and audit trails |

Interview a few representatives from each group, observe them completing real tasks, and gather concrete examples. Instead of asking "Do you want a portal?", ask: "The last time you needed to find a service's owner, what did you do, how long did it take, and whom did you have to ask?"

### 2.2. Mapping Current Workflows

For each task, record the steps, systems involved, handoff wait points, and exception handling. Example:

1. Developer receives a task to fix `payment-api`.
2. Searches Git for the repository, unsure of the exact repository name.
3. Asks a chat channel to find who owns it.
4. Opens a separate wiki to read local setup instructions.
5. Hunts down dashboards and pipelines across separate DevOps tools.

At each step, collect **baseline evidence**: duration, number of tool switches, support tickets filed, completion rate without help, and common error types. Unmeasured indicators should be marked **no baseline yet**—never invent estimates as actual measurements.

### 2.3. Inventorying Data Sources and Responsibilities

Before choosing integration technologies, identify where data comes from and who is authorized to verify it:

| Information Type | Common Sources | Data Quality Questions |
| --- | --- | --- |
| Name, repository, service type | Git repositories, deployment manifests, service registries | Are naming conventions and stable identifiers enforced? |
| Owner, team, parent system | Groups in IdP, repo configs, engineering directories | Who approves and updates ownership during org changes? |
| Docs, runbooks | Markdown in repositories, wikis, doc platforms | Which content is permitted to be visible inside the portal? |
| Pipelines, build and deploy status | CI/CD tools, GitOps, CD dashboards | Are APIs, read permissions, and accurate service mappings available? |
| Access permissions | SSO/IdP, user groups, target system policies | How far can the portal authenticate identities and restrict actions? |

A Catalog record is only useful when metadata has a **clear source of truth**, verified owners, and an update mechanism when services change. The Catalog cannot turn inaccurate data into trustworthy information on its own.

## 3. Turning Problems into Verifiable Use Cases

### 3.1. Template for Describing a Use Case

Each proposal should include these fields:

| Field | Content to Provide |
| --- | --- |
| Name | Verb + outcome: "Find a service's owner" |
| Actor | Who initiates it? e.g., developer, on-call engineer, platform engineer |
| Trigger | When does the task arise? |
| Current state | Current steps, tools, and pain points |
| Desired outcome | What information or resource does the user receive? |
| Data scope | Which services, teams, or repositories qualify? |
| Backstage capability | Catalog, Templates, TechDocs, or specific plugins |
| Dependencies | Metadata, IdP, Git, CI/CD, permissions, maintainers |
| Acceptance criteria | A repeatable test scenario |
| Value measurement | Baseline, post-rollout metric, and measurement owner |

First use case example:

> **Find a service's owner:** Upon receiving an alert for `payment-api`, the on-call engineer types the service name in the portal, opens its Component page, and sees the owning team, repository link, runbook, and pipeline within their permitted access scope. Complete when they locate the right technical contact without asking an intermediary chat channel.

This specification defines both the user experience and forces the portal team to verify the presence of owner metadata, docs, and proper links.

### 3.2. Typical Use Cases for DEVOPS_BACKSTAGE

| Use Case | Primary Backstage Component | Initial Value | Key Dependencies |
| --- | --- | --- | --- |
| Discover service and owner | Software Catalog, `Component`, `Group`, `System` | Fast lookup and clear accountability | Metadata sources, consistent service/group naming |
| Read setup and operational guides | TechDocs, docs in repository | Fewer repeated questions and faster onboarding | Useful content, TechDocs publishing pipeline |
| Create service from approved template | Software Templates / Scaffolder | Less manual setup, standardized outputs | Repo creation permissions, maintained templates, Git/CI integration |
| View build and deployment status | CI/CD plugins/integrations | Reduced tool switching | Service–pipeline links, APIs, and read permissions |
| Look up system relationships | Catalog entity relations | Context awareness before changing a service | Quality `System`, API, and dependency data |
| Request environment or resources | Controlled templates and automated tasks | Standardized requests, shorter provisioning lead time | Resource policies, approvals, quotas, auditing |

You do not need to ship every use case in the first release. A portal used daily to **find the right service, right owner, and right docs** creates value sooner than a portal loaded with plugins but empty metadata.

## 4. Prioritizing by Value, Feasibility, and Risk

### 4.1. Defining Prioritization Criteria

Score each use case on a 1–5 scale, where higher scores mean:

- **Impact:** Significantly reduces time, errors, or manual support dependence.
- **Frequency:** Occurs often or affects many users.
- **Data readiness:** Trustworthy sources and clear maintainers exist.
- **Ease of implementation:** Can enter a pilot quickly with few dependencies.

Use scores as a discussion aid, not a rigid quantitative truth. Constraints around security, permissions, and data accuracy are **mandatory prerequisites** that cannot be offset by a high impact score.

Illustrative scoring example *(for illustration, not actual survey data)*:

| Use Case | Impact | Frequency | Data Readiness | Ease of Implementation | Suggested Decision |
| --- | ---: | ---: | ---: | ---: | --- |
| Find service and owner | 5 | 5 | 4 | 4 | Prioritize for pilot |
| Read runbook via TechDocs | 4 | 4 | 3 | 4 | Prioritize for critical services |
| Create service via one standard template | 5 | 3 | 3 | 3 | Scoped pilot after aligning metadata |
| Display CI/CD status | 3 | 4 | 4 | 3 | Selective integration if capacity allows |
| Auto-provision production infrastructure | 5 | 2 | 2 | 1 | Defer to later phase; needs control design |

When two use cases have similar value, prioritize the one that builds reusable foundations: consistent service identifiers, verified owners, accurately mapped IdP groups, and maintained docs.

### 4.2. Identifying Dependencies Between Use Cases

Capabilities are not completely independent. For instance, to create a service via Software Templates and find it immediately in the Catalog, the creation flow must emit valid metadata and ensure entity registration works. To render TechDocs guides, repositories must contain docs and have a matching build/serve setup.

```mermaid
flowchart TD
    A[Survey users and data sources] --> B[Align service IDs, owners, and lifecycles]
    B --> C[Register Software Catalog]
    C --> D[Find services and owners]
    B --> E[Standardize docs in repositories]
    E --> F[TechDocs and runbooks]
    C --> G[Service template with metadata]
    G --> H[Permissioned Git and CI integration]
    C --> I[Link DevOps plugins]
    J[SSO, permissions, and action controls] --> C
    J --> G
    J --> I
```

The diagram highlights that **data agreements** and **access controls** form the foundation of self-service. This is also why initial value scope should be locked before building many custom plugins.

## 5. Locking the MVP Scope: Small but End-to-End Complete

An MVP should be a genuinely usable workflow with accurate data, maintainers, and value measurements. "Having a Catalog page" is a technical milestone; "an on-call engineer finds the right owner within two minutes" is a product outcome.

### 5.1. Hypothetical Pilot Scenario

Suppose an organization has many repositories and DevOps tools and wants to pilot Backstage across **two engineering teams with 20 services**. The numbers below illustrate scoping only, not standard Backstage benchmarks.

**Pilot goal:** From one portal URL, developers can find a service, identify the right owner, open operational docs, and scaffold a test service via an approved template.

| Component | In MVP Scope | Out of MVP Scope |
| --- | --- | --- |
| Software Catalog | 20 pilot services; required `Component`, `Group`, and `System` entities; owner, type, lifecycle, repository | Syncing the entire organization's tech inventory immediately |
| Ownership metadata | Owners with accountable teams and an update process | Guessing owners from the latest commit author |
| TechDocs | Getting-started guides and runbooks for 5 critical services | Migrating all legacy wikis or building a new doc governance tool |
| Software Templates | One template for creating a test service, generating repo, doc skeleton, and metadata | Auto-provisioning production databases, Kubernetes clusters, or broad admin access |
| DevOps integrations | Links to existing repos and pipelines; one read-only status plugin if useful | Replacing existing Git, CI/CD, or observability systems |
| Identity and authorization | SSO sign-in, pilot groups, appropriate view and template execution rights | Granting blanket access to all staff or bypassing target-tool permissions |
| Portal operations | Pilot environment, logs, error monitoring, support and rollback procedures | Org-wide production SLA before pilot data exists |

This scope is **journey-driven**: find → understand → act, paired with an ownership model and minimal safeguards. If a template creates a repository successfully yet fails to register or link metadata for the new service, the journey remains incomplete.

### 5.2. Acceptance Criteria for Three Priority Journeys

**Journey A — Service Discovery:**

1. Pilot users sign in with valid identities.
2. Search for `payment-api` by agreed name or keywords.
3. The Component page shows a real owning group, service type, lifecycle, repository, and permitted links.
4. Opening the owning team's page works; owner changes in source metadata appear after the published sync cycle.
5. If an owner is missing or references are broken, warnings and remediation paths appear instead of faked info.

**Journey B — Reading Operational Documentation:**

1. From the Component page, open TechDocs for a pilot service.
2. Docs cover service purpose, local run steps, runbook link, and support contact.
3. Documentation updates from repository to rendered output are tested.
4. No tokens, keys, passwords, sensitive data, or restricted docs are exposed to unauthorized users.

**Journey C — Creating a Service via Template:**

1. Authorized users pick a test template and enter service name, owning team, and required fields.
2. Portal validates inputs; repository creation runs in permitted org/project scopes.
3. Repository includes standard structure, starter docs, required CI config, and valid `catalog-info.yaml`.
4. The entity appears in the Catalog after configured registration or sync.
5. If a step fails, the user sees clear error status; platform team has sufficient logs to troubleshoot and identify already-created resources.

These criteria translate directly into demo scripts, acceptance tests, or pilot sign-off checklists.

## 6. Designing a Minimal Metadata Contract

The Software Catalog connects journeys together. For every service in the MVP, agree on at least:

| Attribute | Governance Meaning | Pilot Rule |
| --- | --- | --- |
| `kind` and `metadata.name` | Entity type and identifier | Unique within chosen namespace/kind |
| `spec.type` | Classification: service, library, website... | Selected from an agreed type list |
| `spec.lifecycle` | Development/operational stage | Clearly define `experimental`, `production`, `deprecated` if used |
| `spec.owner` | Accountable team | Points to a valid `Group` entity; define who may edit |
| `spec.system` | Parent business/technical system | Corresponding `System` entity must exist if declared |
| Repository and docs | Starting points for work | Live links, proper permissions, update workflow |

Example `catalog-info.yaml` stored alongside service source code:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-api
  description: Payment processing business API
  annotations:
    backstage.io/source-location: url:https://git.example.org/example/payment-api
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  system: checkout
```

This example assumes the organization has registered group `payments` and system `checkout`; repository and doc addresses are illustrative. Catalog entity ingestion config, documentation structure, and TechDocs build/serve setup are still required. **Adding an annotation alone does not create docs, owners, or integrations.**

More important than YAML syntax is **who maintains the record**. For example, require the owning team to update `catalog-info.yaml` in the same pull request when renaming, transferring ownership, or retiring a service; the platform team validates schemas and references in CI.

## 7. Defining Integration and Safe Self-Service Boundaries

Backstage connects multiple systems; actual actions depend on APIs, permissions, and workflows of Git, CI/CD, cloud, identity systems, or internal tools. Clearly document **what data the portal reads** and **which actions it is allowed to execute**.

```mermaid
flowchart LR
    U[Developer / Platform Engineer] --> P[Backstage Portal]
    IDP[SSO / Identity Provider] --> P
    P --> C[Software Catalog]
    P --> D[TechDocs]
    P --> T[Software Templates / Scaffolder]
    P --> PL[DevOps Plugins]
    C <-->|Metadata and registration| G[Git repositories]
    D <-->|Docs from source| G
    T -->|Controlled resource creation| G
    T -->|Permissioned pipeline setup| CI[CI/CD]
    PL -->|Status read APIs| CI
```

At minimum, decide:

- **Authentication:** Which identity provider is used; how users and groups map to Backstage entities; how identity mismatches are handled.
- **Authorization:** Who can view entities, run templates, edit metadata; enforce checks at portal, backend/plugin, and target systems as designed per integration.
- **Machine credentials:** Where tokens, credentials, and service accounts are stored/managed; favor least privilege and safe rotation; never leak secrets in repos or logs.
- **Sensitive data:** Which metadata types plugins may display; which TechDocs must be restricted; how API permission errors are surfaced.
- **Resource creation tasks:** Whether approvals, quotas, naming conventions, or sandboxes apply; who cleans up partially created resources.
- **Operations:** Who handles failed Catalog syncs, broken TechDocs builds, failed templates, or portal outages; pilot rollback points.

The rule is **expand self-service step by step alongside verified controls**. Early phases often open read access to shareable info plus one test template; flows that incur cost, alter production, or grant privileges need separate review.

## 8. Proving Initial Value with Verifiable Metrics

Sign-in counts and installed plugin counts help observe adoption, yet are **insufficient** to prove value. Combine task outcomes, data reliability, and operational safety.

| Metric | Measurement / Denominator | Value to Verify |
| --- | --- | --- |
| Catalog coverage | Eligible services with valid entity / total eligible services in pilot | How many services are actually discoverable? |
| Owner completeness | Components with valid owner ref / in-scope Components | Can accountable teams be found? |
| Time to find owner | Time to complete "find right owning team" test, measured before/after on comparable services | Is the task faster? |
| Self-service completion rate | Service creation requests passing acceptance criteria / total valid runs | Does the template genuinely replace manual work? |
| TechDocs quality | % of critical services with accessible docs passing periodic content reviews | Is documentation usable? |
| Repeated support requests | Tickets asking for owner, service setup, or doc links per period in the same pilot scope | Is support load shrinking? |
| Errors and safety | Sync, build, template failures; data leaks or unauthorized action incidents | Is the experience reliable and safe? |

Hypothetical *illustrative* targets after one pilot cycle: at least **18/20 services** have valid owners; median time to find the right owner drops from **8 minutes to at most 2 minutes**; **5/5 critical services** have verified runbooks; at least **80% of valid template runs** complete end-to-end. These numbers become official targets only after the team confirms baselines, user sample, and feasibility.

When designing measurements:

1. Define the denominator first: "20 pilot services" differs from "all company services."
2. Compare equivalent tasks and record participant counts; avoid strong causal claims from tiny trials.
3. Measure both **success rate and duration**, because finishing quickly with the wrong owner delivers no value.
4. Track stale metadata, unmaintained docs, and failed templates instead of counting entities or page views alone.
5. Collect usage data only as needed, with clear purpose and in compliance with organizational privacy policies.

## 9. Feedback-Driven Pilot Rollout Plan

An illustrative six-week roadmap helps teams reduce scope ambiguity. Actual timelines depend on identity systems, metadata quality, and integration capacity; do not treat this as a fixed commitment.

| Phase | Key Activities | Evidence of Completion |
| --- | --- | --- |
| Week 1: Discovery | Interview pilot teams, lock three use cases, record baselines, list eligible services | Use case docs, service list, and measurement goals |
| Week 2: Data contract | Align on `Component`, `Group`, owner, lifecycle, repo sources; check access permissions | Approved schema and metadata update workflow |
| Week 3: Discovery flow | Integrate Catalog, SSO auth, register pilot services and teams | Demo finding services, owners, repos, and reference errors |
| Week 4: TechDocs | Select critical services, standardize docs, wire publishing pipeline | Demo reading docs and verifying updates |
| Week 5: Self-service | Build one Software Template with input validation and resource creation permissions | Demo creating test repo, metadata, docs, pipeline |
| Week 6: Measure and decide | Run task tests, compare metrics, fix critical bugs, re-interview users | Outcome report and scale / adjust / stop decision |

Establish short feedback cadences between the platform and pilot teams to catch issues like hard-to-find service names, broken links, missing owners, or half-finished template runs. Tie every scope change to a user task and acceptance criterion rather than adding features just because a plugin looks appealing.

### 9.1. Criteria to Scale Beyond Pilot

Scale out only with evidence that:

- Priority flows run end-to-end at an acceptable success rate.
- Metadata and doc owners can maintain content without the platform team hand-editing every change.
- Identity, view permissions, and template execution permissions satisfy organizational policies.
- Portal operators have logs, monitoring, incident guides, and backup/restore or rollback procedures suited to the deployment architecture.
- Task metrics improve, pilot users want to keep using it, and maintenance costs stay within team capacity.

If source data is not yet trustworthy, improve metadata and ownership contracts before adding more services or tools.

## 10. Common Mistakes When Scoping Initial Value

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Starting from a wishlist of plugins to install | Portal has many widgets yet solves no concrete task | Require every plugin to map to a use case, user, and value metric |
| Onboarding every system into Catalog at once | Missing owners, hard to verify, quickly goes stale | Onboard pilot groups; set quality rules and expand in waves |
| Counting entities as the sole success metric | Huge directory that is still hard to use | Measure accurate info lookup and task completion |
| Building templates before aligning owners and IDs | Created services have no clear owner, breaking Catalog consistency | Standardize metadata and template outputs first |
| Importing docs once and forgetting them | TechDocs becomes another archive of stale info | Tie docs to repos, maintainers, and periodic reviews |
| Confusing portal login with target-system permissions | Users see or trigger actions beyond their scope | Design policies at every integration layer and test backend flows |
| Ignoring portal operational accountability | Nobody fixes broken syncs, outages, or template failures | Assign portal owners, alerts, runbooks, and rollback plans |

## 11. Practice Exercise: Drafting an MVP Proposal for Your Organization

**Context:** An engineering group manages 30 services across multiple repositories. New hires spend days finding documentation, on-call responders regularly ask for owners in chat, and the platform team receives many tickets to create new projects. The company already has Git, CI/CD, and SSO, but no developer portal.

**Tasks:**

1. Select **two priority user groups** and describe one observed pain point for each.
2. Write **three use cases** using the template in Section 3.1; include triggers, outcomes, dependencies, and acceptance criteria.
3. Scope the pilot to **10–15 services** only; list Catalog entities, required metadata fields, maintainers, and update workflow.
4. Define **one** TechDocs or Software Templates journey sufficient to demonstrate self-service; sketch the integration flow and permission check points.
5. Specify **three value metrics** with measurement methods, denominators, and baseline collection; add at least two safety/operational conditions.
6. Create an **in-scope / out-of-scope** table and propose post-pilot scaling criteria.

You may structure it with this short template:

```text
Proposal Name: Backstage Developer Portal MVP
Pilot Users: ...
Priority Problems: ...
Use Case 1 / 2 / 3: ...
Eligible Services: ...
Metadata Source + Maintainers: ...
Backstage Capabilities Used: ...
Required Integrations, Identity, and Permissions: ...
In Scope: ...
Out of Scope: ...
Baselines and Target Metrics: ...
Acceptance Criteria: ...
Scaling Criteria: ...
```

**Self-review:** Can someone else read your proposal to tell who uses the portal, which journeys will be demoed, where data originates, who is authorized to act, when it is done, and what evidence proves value? If not, clarify the use cases before implementing.

## 12. Connecting to Upcoming Backstage Topics

The initial value scope drives deeper technical decisions in **DEVOPS_BACKSTAGE**: Software Catalog data modeling, ownership governance, TechDocs authoring and publishing pipelines, Software Template actions, plugin design, DevOps API integrations, identity mapping, and secure portal deployment.

When every technical decision traces back to **a user task and a measurable outcome**, teams can evolve the portal around real needs: start by making software and accountable owners easy to find, expand to trustworthy documentation and controlled self-service, and only then increase integration and automation complexity.
