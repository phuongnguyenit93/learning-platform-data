# Roles of Platform Teams, Application Teams, and Administrators in Backstage

## Lesson Objectives

After this lesson, you will be able to:

- Distinguish the responsibilities of the **platform team**, **application teams**, and **administrators** when an organization uses Backstage.
- Identify who builds and operates the portal, who owns a service's information, and who defines identity and access control policies.
- Apply responsibility assignments across the **Software Catalog**, **Software Templates**, **TechDocs**, plugins, and DevOps integrations.
- Design self-service workflows with clear control points, preventing the portal from becoming a stale service directory or a tool only the platform team can use.

## 1. Three Roles in a Developer Portal

**Backstage** is an open-source platform for building a *developer portal*. A Backstage deployment can bring together a software directory (**Software Catalog**), project creation workflows via **Software Templates**, technical documentation via **TechDocs**, and plugins connecting DevOps tools. The goal is to help development teams find information, scaffold new components, and perform routine tasks from a unified experience.

Backstage provides the technical foundation; whether the portal actually delivers value depends on how the organization divides decision-making authority and data maintenance duties. You can view the ecosystem through three questions:

| Role | Primary Question They Own | Expected Outcome |
| --- | --- | --- |
| **Platform team** | How do all development teams get a convenient, reliable self-service path? | Portal, plugins, starter templates, and integrations maintained like an internal product. |
| **Application teams** | What is our service, who owns it, and how do we develop/operate it? | Accurate source code, metadata, documentation, and service lifecycle. |
| **Administrators** | Who gets access, which actions are allowed, and which rules must be enforced? | Appropriate identity, authorization, governance configuration, and controls. |

These are **functional roles**, not necessarily three separate departments. A small organization might assign multiple roles to the same team, yet it still needs to identify the final accountable owner for each decision.

```mermaid
flowchart TB
    AD[Administrators\nIdentity, permissions, policies]
    PL[Platform team\nPortal, templates, plugins, integrations]
    AP[Application teams\nServices, metadata, TechDocs]
    BS[(Backstage developer portal)]
    TO[Source repos, CI/CD, cloud, monitoring]

    AD -->|Set rules and permissions| BS
    PL -->|Build and operate| BS
    AP -->|Register, update, use| BS
    BS <-->|Plugins and integrations| TO
    AP -->|Develop and operate services| TO
```

In the diagram, Backstage is the **entry point and information hub**. Systems like Git, CI/CD, monitoring, or deployment platforms still maintain their own authorization mechanisms and lifecycles. An action shown in Backstage is not automatically permitted in external systems.

## 2. Platform Team: Delivering Backstage as an Internal Product

The platform team designs and operates the shared environment so application teams can self-serve. They build the Backstage experience while also acting on feedback from developers.

### 2.1. Core Responsibilities

**Designing and operating the portal**

- Initialize the Backstage app, configure frontend/backend, deployment environments, backups, monitoring, logging, and upgrades.
- Set up integrations used across the organization: source code repositories, CI/CD, issue trackers, cloud infrastructure, monitoring, identity services, and docs.
- Ensure routing, plugins, availability, and performance meet internal needs.

**Building "golden paths"**

- Develop, test, and maintain **Software Templates** to generate repositories, project structure, pipelines, Catalog descriptors, and starter docs.
- Package organization-approved practices such as code checks, review processes, logging conventions, or observability instrumentation.
- Make scaffolding flows easy to use with clear error feedback; avoid forcing application teams to understand all underlying infrastructure.

**Building and managing extensions**

- Evaluate and build plugins or custom components with broad demand.
- Manage compatibility across Backstage and integration upgrades; audit data scopes and permissions required by plugins.
- Establish support channels, user guides, and feedback loops.

**Defining technical contracts for Catalog and TechDocs**

- Publish conventions such as entity naming, namespaces, `spec.type` values, lifecycles, and how to link repositories and documentation.
- Set up Catalog ingestion methods (e.g., registering YAML file locations in Git or via appropriate sync mechanisms).
- Provide infrastructure to build, store, and serve TechDocs; guide application teams on writing and publishing docs.

The platform team **must not claim business ownership of every service** simply because they operate Backstage. They own shared capabilities; each application team remains accountable for its own software components.

### 2.2. Deliverables and Evaluation

Deliverables include a stable portal, versioned templates, integration guides, supported plugins, observability, and incident support procedures. Evaluating the platform team can look at Catalog onboarding coverage, time to create new services, template adoption, user satisfaction, and portal reliability. These metrics are only meaningful alongside metadata quality and actual user experience.

## 3. Application Teams: Owning Products and Catalog Accuracy

Application teams directly build, deploy, and operate software components. They use Backstage to explore systems, kick off projects, read docs, track integration results, and perform authorized actions.

### 3.1. Core Responsibilities

**Maintaining metadata for owned components**

- Add or update service descriptions, component types, lifecycles, owning teams, related systems, and API dependencies whenever changes occur.
- Keep links to source code, APIs, dashboards, docs, or runbooks valid.
- Proactively update `spec.owner` when transferring responsibility between teams.
- Respond to Catalog quality checks, such as entities missing owners or stale decommissioned entries.

**Maintaining technical documentation**

- Write TechDocs covering architecture, local development setup, deployment procedures, incident troubleshooting, operational requirements, and key decisions.
- Review documentation alongside related code or configuration changes.
- Communicate prerequisites and risks that service consumers need to know.

**Using self-service flows responsibly**

- Choose appropriate Software Templates and provide accurate inputs, such as system name, repository, owning team, and environment parameters.
- Verify generated outputs instead of assuming everything created by a template is immediately production-ready.
- Follow agreed policies for reviews, CI/CD, deployment permissions, security, and service lifecycle.

**Contributing back to the platform**

- Report bugs in templates, plugins, or integrations with reproducible examples, and propose new requirements.
- Contribute code to plugins/templates through the platform team's review process when appropriate.

### 3.2. Example: The Orders Team Registers a Service

Suppose the organization has a team `team-orders` that owns the `orders-api` service. The snippet below illustrates two entities in the **Software Catalog**: a `Group` describing the team and a `Component` describing the service.

```yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: team-orders
  description: Team developing and operating order business logic
spec:
  type: team
  children: []
---
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
  description: Order management API
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/team-orders
  system: ordering
```

Here:

- `kind: Group` describes the development team; depending on how the organization syncs identity, `Group` may be managed via an organizational directory or another Catalog config. **Do not create duplicate declarations** if groups are already synced from an authoritative source.
- `kind: Component` represents a software component. `spec.owner` points to the accountable team; the `group:default/team-orders` syntax specifies both entity kind and namespace.
- `spec.lifecycle: production` indicates the lifecycle stage declared in the Catalog, **not** proof that the system is currently deployed or healthy.
- `spec.system: ordering` indicates the parent system; in real deployments, a corresponding `System` entity should exist if the organization wants to use this relation fully.
- `backstage.io/techdocs-ref: dir:.` specifies the documentation source path relative to the entity descriptor file. TechDocs still requires build/publish configuration and valid documentation files to render.

This example illustrates metadata structure; getting entities into the Catalog still requires a registration/sync method configured by the platform team. Application teams must update source data whenever team names, systems, or service statuses change.

**Crucial distinction:** `spec.owner` states *who is accountable for the entity*; it **does not automatically grant permission to edit repositories, run pipelines, or deploy to production**. Those permissions are governed by Backstage policies, plugins/integrations, and target systems.

## 4. Administrators: Identity, Permissions, and Operational Rules

Administrators own **access rules and organizational governance** for the portal. In some enterprises, this role sits with IAM/Security, IT Operations, or a dedicated Backstage governance team; the platform team may apply configurations directly according to policies approved by authorized stakeholders.

### 4.1. Core Responsibilities

**Identity and user groups**

- Decide the sign-in method (such as an appropriate enterprise identity provider) and onboarding/offboarding access workflows.
- Define the authoritative data source for users, groups, and group memberships; establish procedures for when employees switch teams or leave the organization.
- Coordinate with the platform team to configure sign-in integration and actual sync mechanisms.

**Authorizing actions and data**

- Determine which roles may view information, register/edit Catalog locations, execute templates, view sensitive data, or run administrative actions.
- Review permission policies using least privilege; gate high-impact actions such as creating repositories, configuring infrastructure, or triggering deployments.
- Ensure permissions granted in Backstage align with permissions in Git, cloud, CI/CD, and integrated systems.

**Governance and change control**

- Approve or delegate approval for organizational rules: Catalog classification standards, owner requirements, service handover workflows, and criteria for publishing templates/plugins.
- Monitor policy enforcement and coordinate responses to access, security, or stale-data incidents.
- Specify handling of secrets, credentials, audit logs, and data retention periods per internal requirements.

### 4.2. Three Easily Confused Concepts

| Concept | Question It Answers | Example |
| --- | --- | --- |
| **Authentication** | Who is signing in? | A user logs in via the organization's identity provider. |
| **Ownership** | Which team is accountable for the entity? | `orders-api` has `spec.owner: group:default/team-orders`. |
| **Authorization** | Which actions is this identity allowed to perform? | Whether the user is permitted to execute a template that creates a repository. |

Administrative privileges cannot be inferred merely from a `Group` name containing `admin` or from `spec.owner`. Backstage provides a permission framework so apps and plugins can enforce policies, yet **concrete permissions depend on deployment configuration, policies, and integrations**; never assume Backstage ships with a prebuilt RBAC role set fitting every organization. Hiding UI buttons also does not replace backend and target-system authorization checks.

## 5. Responsibility Breakdown Across Backstage Capabilities

A **RACI** matrix helps clarify who executes work and who holds final accountability:

- **R — Responsible:** Those who directly perform the work.
- **A — Accountable:** The single final decision-maker/approver; each task should have one clear A.
- **C — Consulted:** Stakeholders whose input is sought.
- **I — Informed:** Stakeholders kept updated.

The matrix below is a **reference template for discussion**, not a mandatory rule or default configuration enforced by Backstage. If an organization has a separate Security/IAM department, corresponding **A** roles can be assigned there.

| Task | Platform Team | Application Teams | Administrators |
| --- | :---: | :---: | :---: |
| Design and operate the Backstage application | **A/R** | I | C |
| Build and upgrade plugins and DevOps integrations | **A/R** | C | C |
| Design and maintain Software Templates | **A/R** | C | C |
| Create services from templates and develop source code | C | **A/R** | I |
| Declare and update service metadata and `spec.owner` | C | **A/R** | I |
| Write and update service TechDocs content | C | **A/R** | I |
| Operate TechDocs publishing/serving infrastructure | **A/R** | C | I |
| Establish identity, authorization, and governance policies | R | C | **A** |
| Define organizational conventions for groups and ownership | R | C | **A** |
| Audit metadata compliance across the organization | R | R | **A** |

Two points to clarify when applying the table:

1. **Having a service owner does not mean the owning team can grant itself all permissions.** Application teams get modification rights within their granted scope; administrators set boundaries, and the platform team implements enforcement mechanisms.
2. **Platform provides the capability; application teams own the content.** For example, platform keeps TechDocs working; application teams own deployment guides and runbooks for `orders-api` itself.

## 6. How the Three Roles Collaborate Across the Service Lifecycle

Consider the lifecycle of onboarding a new service to the portal and maintaining it from launch to retirement.

```mermaid
sequenceDiagram
    participant A as Administrators
    participant P as Platform team
    participant D as Application team
    participant B as Backstage
    participant E as Git / CI-CD / Target systems

    A->>P: Align on identity, owner, and permission rules
    P->>B: Provide templates, Catalog, TechDocs, plugins
    D->>B: Select Software Template and enter details
    B->>E: Invoke project creation action under configured permissions
    E-->>D: New repository and pipeline
    D->>E: Review source code, metadata, documentation
    E-->>B: Catalog/TechDocs receive updates via integration
    D->>B: Look up entity, docs, operational links
    A->>P: Review permissions and policies periodically
```

### Step 1 — Establishing Rules and Platform Foundations

Administrators define login methods, authorization mechanisms, which groups may create services, and mandatory owner rules. The platform team implements those rules in Backstage, configures plugins, and prepares reusable templates. Application teams are guided on how to provide required inputs.

### Step 2 — Initializing a Service

An application team selects a template, such as a Spring Boot application template. The template can create a repository, `catalog-info.yaml`, documentation skeleton, and CI pipeline. Actual actions depend on the template and configured integration permissions; **not every template creates all of these resources by default**. The application team is responsible for reviewing generated output, setting environment variables, and running code through tests before deployment.

### Step 3 — Catalog Registration and Documentation Publishing

The application team verifies the new entity has the right `kind`, `metadata.name`, `spec.owner`, and relationships, and fills out operational docs. The platform team ensures the registration or sync mechanism picks up the source files and maintains the TechDocs system. If the Catalog misses an entity or relationships mismatch, application and platform teams troubleshoot along the boundary between source data and ingestion.

### Step 4 — Operations and Change

When a service changes APIs, maintainers, or lifecycle stage, the application team updates metadata and docs alongside releases. The platform team maintains CI/CD, monitoring, and operational link integrations. Administrators review access permissions when staff, environments, or policies change.

### Step 5 — Handover or Decommissioning

If `orders-api` transfers to another team, simultaneously confirm the receiving team, update `spec.owner`, hand over runbooks, and adjust permissions across repositories, CI/CD, and cloud following organizational procedures. When retiring a service, the application team updates its status and handles related data; administrators coordinate revoking unneeded access. **Changing the `lifecycle` value in the Catalog alone does not shut down deployments or revoke credentials.**

## 7. Practical Scenario: Who Handles Issues When the Portal Breaks?

Suppose `orders-api` already has a Catalog page, yet docs do not appear, the owner name is outdated, and the template execution button returns a permission error. All three issues surface in the same portal, yet require different owners to resolve.

| Symptom | Primary Handler | Verification and Coordination |
| --- | --- | --- |
| `spec.owner` still points to the old team | **Application team** | Update source metadata; coordinate with administrators to confirm the receiving team and update real permissions in linked systems. |
| TechDocs for one service lacks `mkdocs.yml` or content | **Application team** | Add documentation sources; consult platform if structural standards are unclear. |
| Multiple services fail TechDocs build/publish | **Platform team** | Check docs build pipeline, TechDocs config, storage, and plugin. |
| Template errors when calling an external system API | **Platform team** | Check template, action, integration, and credential permission scopes; consult administrators if permission policies need changes. |
| Eligible user is denied running a template | **Administrators** (policy decision), **platform team** (technical investigation) | Cross-check identity, groups, permission rules, and target system rights; avoid granting overly broad permissions just to bypass an error. |
| Service repository lacks a proper pipeline | **Application team**; **platform team** if template generates broken config for all projects | Separate project-specific config from defects affecting every project created from the same template. |

Not every incident is solved by one team alone. The key is **identifying who owns the data, who owns the mechanism, and who holds authority to change policy** before making fixes.

## 8. Principles for Designing Secure Self-Service Workflows

### 8.1. Ownership Must Be Verifiable

Every critical component should have a clear accountable team, support contact, and handover procedure. The platform team can surface reports of entities missing owners or referencing nonexistent owners. Application teams fix source data; administrators define escalation rules when no owning team can be found.

The Catalog is an **organization-managed directory** that can lag behind live systems. Metadata needs periodic updates and audits; merely appearing in the portal does not prove a service is actively maintained.

### 8.2. Self-Service Requires Clear Permission Boundaries

Software Templates eliminate manual ticket requests for new projects. However, actions can modify repositories, cloud resources, or pipelines. Therefore, define who may execute each action type, what scope credentials hold, and how target systems check authorization. Backstage UI, backend permissions, and target system API permissions must align consistently.

Never put tokens, passwords, or secrets inside `catalog-info.yaml`, TechDocs, or shared examples. Sensitive values must be managed through an appropriate secret store and configured in the respective execution environments.

### 8.3. Standardize While Allowing Extensibility

Shared templates should capture recurring needs accepted across teams; avoid forcing every team into an ill-fitting architecture. The platform team publishes extension points, template versions, and change proposal workflows. Application teams provide verifiable feedback; administrators participate when changes affect policies or permissions.

### 8.4. Change Workflows Must Have a Source of Truth

Catalog and TechDocs files should usually be version-controlled alongside source code or in a centralized management repository, depending on organizational architecture. All significant changes should have history, reviews, and an accountable owner. If group data syncs from an identity provider, do not create manual copies lacking sync mechanisms. If metadata aggregates from multiple sources, define which source takes precedence on conflicts.

## 9. Common Mistakes

1. **Assigning `platform` as the owner of every component.** The Catalog looks populated with owners, yet fails to identify who actually fixes bugs or approves business changes. Route ownership back to the right application teams.
2. **Assuming creating an entity equals granting permissions.** `Group` and `spec.owner` model the organization; permissions to run actions and access target systems must be configured, enforced, and tested separately.
3. **Treating TechDocs as solely the platform team's job.** Platform runs the display tooling, while technical authors and reviewers must be the teams owning each component.
4. **Building templates without application team involvement.** Templates easily produce awkward structures or force heavy manual edits afterward. Pilot with real users and keep feedback flowing.
5. **Putting sensitive data into metadata.** Catalog and docs may be visible to many users; never use them to store secrets.
6. **Neglecting entity lifecycle management.** Services switch teams, get renamed, are replaced, or retire while Catalog records remain unchanged, eroding trust in the portal.
7. **Enforcing permissions only in the UI.** Hiding features in the frontend does not protect backend APIs or actions; enforce permissions at every layer capable of real side effects.

## 10. Organizational Onboarding Checklist for Backstage

**For the platform team**

- [ ] The portal has a clear operational owner, monitoring, and support process.
- [ ] Catalog naming conventions, owners, lifecycles, and registration/sync mechanisms are documented.
- [ ] Templates are tested, versioned, documented, and have a feedback channel.
- [ ] TechDocs and integrated plugins have defined build, authorization, and error-handling models.

**For application teams**

- [ ] Team-owned services declare valid `owner` values and link to required sources.
- [ ] Local setup, deployment, and troubleshooting docs are sufficient for teammates to use.
- [ ] Metadata and TechDocs are updated when code, architecture, or staffing changes.
- [ ] Projects scaffolded from templates go through review, testing, and required permission setups.

**For administrators**

- [ ] Identity sources, joiner/leaver processes, and group memberships are defined.
- [ ] Clear rules exist for sensitive actions in Backstage and integrated systems.
- [ ] Permissions are reviewed on role changes; overly broad permissions are not granted as quick workarounds.
- [ ] Processes exist to review unowned entities, stale data, and high-impact changes.

## 11. Self-Check Questions

**Scenario A:** An application team wants to add a monitoring dashboard to the `orders-api` page. Who is responsible? The application team provides the dashboard and ensures links/data are accurate; the platform team supplies or maintains the display plugin and connectivity; administrators step in if access permissions to monitoring data must change.

**Scenario B:** An engineer transfers from `team-orders` to another team. Is editing the service's `spec.owner` enough? No. Determine whether service ownership actually changed, update group membership data in the authoritative source, and adjust related permissions in Backstage and external systems following organizational procedures.

**Scenario C:** A new-service template generates a repository, yet every publish request fails. Who investigates first? The platform team checks the template action, integration, and credential scopes; the application team supplies input/error details; administrators step in if a required permission approval is missing.

## Conclusion

Backstage succeeds through **clear role division and continuous collaboration**: the platform team builds self-service capabilities, application teams maintain software alongside its metadata and docs, and administrators define identity, permissions, and operational rules. Software Catalog shows who is accountable; Software Templates standardize how teams get started; TechDocs shares knowledge; plugins connect the experience to existing DevOps systems. Together, all three roles keep the portal useful, secure, and trustworthy throughout the service lifecycle.
