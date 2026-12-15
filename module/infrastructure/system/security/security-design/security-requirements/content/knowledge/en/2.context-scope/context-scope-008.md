# Defining the Deployment Environment

## Lesson Objectives

The same application may require different security requirements when running on a personal machine, inside an enterprise network, on cloud infrastructure, or on a vendor-operated platform. Where it runs is only part of the difference. Who may deploy, which data is used, where administrative paths pass, and how the system recovers all affect the required level of protection.

In the Context and Scope chapter, defining the deployment environment is the step of describing sufficient context to answer: **which system do security requirements apply to, under what conditions, operated by whom, and verifiable with what evidence?**

After this lesson, you can:

- Distinguish environment purpose, hosting model, and operational model.
- Build an environment profile covering application, infrastructure, identities, data, and administrative paths.
- Identify trust boundaries, external dependencies, and remaining responsibilities when using managed services.
- Translate deployment characteristics into requirements for authentication, authorization, data, logging, and recovery.
- Link requirements to risks, architectural decisions, and verification criteria across the development lifecycle.

Examples in the lesson use hypothetical names and thresholds to illustrate specification methods. Figures must be confirmed by business and operational owners before real-world application.

## 1. What Does a Deployment Environment Include?

### 1.1. A Description Broader Than Server Names

A **deployment environment** is the set of technical and organizational conditions where a version of a system is built and configured to run, access data, and deliver functionality. In security requirements analysis, consider both components running the application and components able to modify or restore it.

An environment profile typically includes:

| Information Group | Content to Determine |
|---|---|
| Purpose and scope | Development, testing, acceptance, production, recovery; which features are present |
| Execution platform | Physical machines, virtual machines, containers, application platforms, or managed functions |
| Infrastructure and network | Infrastructure admin domain, deployment region, ingress/egress paths, DNS, access ports |
| Identities and permissions | Users, administrators, pipelines, service accounts, emergency access |
| Data and secrets | Data types, storage locations, copies, keys, integration credentials |
| System change paths | Source code, build process, release registry, CI/CD, direct config edits |
| Observability and recovery | Logs, audit, alerts, backups, recovery environment, data reconciliation |
| Dependencies and responsibilities | Providers, operations teams, data owners, control limits of each party |

CI/CD is the automation chain integrating, testing, packaging, and delivering releases to environments. A pipeline with deployment privileges can change code processing production data; it is therefore part of the security context even though it does not serve end users directly.

### 1.2. Separating Serving Paths and Administrative Paths

- **Business serving path:** users call APIs, application reads database, worker processes jobs, system sends notifications.
- **Administrative path:** operators change permissions, pipeline pushes new releases, tools alter network config, authorized personnel restore data.

The serving path can be well protected while the system remains exposed if a deployment identity has unrestricted permissions or an administrative interface is unintentionally public. When profiling, both paths must be described and verified separately.

## 2. Separating Descriptive Dimensions to Avoid Misunderstandings

### 2.1. Environment Purpose Differs from Hosting Location

The following labels answer different questions:

| Dimension | Examples | What Cannot Be Inferred from the Label Alone |
|---|---|---|
| Purpose | DEV, TEST, UAT, PROD, DR | Whether data and permissions are actually isolated |
| Hosting location | On-premises, cloud, hybrid multi-location | Which components are public or which party owns configuration |
| Execution form | Virtual machine, container, managed platform | Whether app privileges are restricted and secrets protected |
| Serving model | Single dedicated customer, shared multi-tenant | Whether data is properly isolated across every access path |
| Operational model | Self-operated, vendor-operated, shared | Who must detect, respond to, and prove remediation of incidents |

DEV is the development environment; TEST is for testing; UAT serves business user acceptance; PROD serves live operations; DR serves disaster recovery. Names may vary across organizations, so profiles must define the project's usage.

“Runs on the cloud” does not answer whether the app faces the Internet. “Uses containers” does not prove containers lack elevated host privileges. “Test environment” also does not prove data inside is less sensitive than production.

### 2.2. One Product Can Have Multiple Deployment Profiles

If a product supports both a vendor-operated version and a version installed at customer enterprises, split profiles when protection conditions differ. For instance, who manages keys, update methods, admin access paths, and log collection destinations may differ completely.

Shared core requirements—such as object-level permission checks—can be kept, then supplemented with per-profile requirements and evidence. Do not label a product “supports all environments” without identifying the assumptions it relies on to stay secure.

## 3. Start with Business and Operational Questions

Before picking specific controls, clarify the following question groups.

### Who Accesses and Through Where?

Identify internal users, customers, partners, support staff, and administrators. For each group, record access points: Internet, corporate network, partner portal, admin tools, or integration APIs.

A partner connecting over a private network still requires an identity and appropriate permission scope. Network location does not replace verifying who is calling and which data they may act on.

### What Data Does the Environment Process?

Record data types, sensitivity levels per organizational policy, who decides usage, and where copies are created. Examine logs, dumps, temporary files, export stores, backups, and data sent to operational tools.

If storage or processing location constraints exist, state approved locations and apply them to primary data, copies, logs, backups, and recovery. Do not record only the database location while overlooking other copies. Specific obligations must be confirmed by authorized focal points according to organizational context.

### Who May Modify the System?

List identities able to release code, modify configurations, grant permissions, read secrets, or restore backups. Record both automated tools and direct modification privileges in emergencies.

Source-code read access should not automatically equate to production deployment permission. Conversely, a pipeline that never reads business data directly can still impact data by pushing new code into the system.

### Which Incidents Must the System Withstand?

Distinguish failure of a single process, loss of one machine, loss of an infrastructure domain, loss of an entire deployment region, and compromise of an admin account. Each scenario needs different assumptions and measures.

Two application instances running on two machines yet sharing one database, one key, or one admin account can still be affected together by a common failure. Instance count alone does not prove independent recovery capability.

## 4. Example: Environment Profile for a Maintenance Intake Portal

Suppose a maintenance intake portal serves multiple enterprises. Each enterprise is a tenant—a separate data and permission scope. Users create requests, submit contact info and attachments; assigned staff process them; workers send emails and generate reports.

The service owner confirms the business objectives:

1. Data of one tenant shall not be disclosed to another tenant.
2. Only approved identities can push code or configuration into production.
3. Non-production environments must not become access paths to production data.
4. Sufficient trails exist to determine who modified the system and when.
5. The service can recover to the agreed operating level after selected incident scenarios.

### 4.1. Environment Matrix

| Environment | Purpose | Data per Example Policy | Identities and Change Paths | Limits to Maintain |
|---|---|---|---|---|
| DEV | Development on personal machines or dedicated resources | Synthetic dummy data | Developers using dev permissions | No production secrets or production data connections |
| TEST | Running automated tests | Reproducible test datasets | Test pipeline with dedicated permissions | Cannot use these permissions to deploy to PROD |
| UAT | Workflow acceptance | Representative synthetic data for business | Acceptance testers with separate accounts and roles | No raw copies of production data |
| PROD | Serving live transactions | Real data within approved scope | Release pipeline and authorized operators | Changes must be controlled, observed, and traceable |
| DR | Drills or incident recovery | Restored copies controlled like production data | Recovery roles granted per task | No opening access before verifying data, permissions, and integrations |

Separating resource names or adding a `prod-` prefix does not prove the above limits are met. Determine actual infrastructure account, identity, permission, secret, network, and data boundaries. When sharing infrastructure, the team must specify isolation mechanisms and evidence for the shared portion.

### 4.2. Production Deployment Shape

Under the example's assumptions:

- The application portal has one approved public entry point; internal APIs, database, and admin paths are not exposed directly to the Internet.
- API and worker run under separate identities, allowed to call only services needed for their functions.
- Data is stored in the database and file store; backups reside in an administrative domain with permissions separate from application accounts.
- Identity provider and email provider are external dependencies outside the system.
- Pipeline pulls releases from a defined registry and uses a deployment identity scoped to PROD.
- Operations personnel go through centralized login and time-bound elevated privilege grants.

```mermaid
flowchart LR
    U["Users"] --> EDGE["Public entry point"]
    IDP["Identity provider"] --> API
    subgraph PROD["Production domain"]
        EDGE --> API["API"]
        API --> DB["Database"]
        API --> OBJ["File store"]
        API --> Q["Queue"]
        Q --> W["Worker"]
        W --> DB
        W --> OBJ
        API --> AUD["Audit and monitoring"]
        W --> AUD
    end
    W --> MAIL["Email provider"]
    PIPE["Release pipeline"] --> CTRL["Deployment control point"]
    OPS["Operators"] --> CTRL
    CTRL --> API
    CTRL --> W
    DB --> BAK["Backup store with separate permissions"]
    OBJ --> BAK
    BAK --> DR["Recovery environment"]
```

The diagram shows primary paths, not detailed configurations. Add DNS, secret store, time source, release registry, and administrative paths for databases, networking, and backups. Arrows indicate only interactions requiring analysis, not assertions that those interactions are already properly authorized.

## 5. Required Elements of an Environment Profile

### 5.1. Infrastructure Scope and Trust Boundaries

Record infrastructure administrative domains or accounts, deployment locations, shared portions, and external exposure points. For each significant ingress/egress path, describe source, destination, purpose, expected protocol, and allow conditions.

Do not list only user traffic into the application. Consider the application calling external services, workers picking up jobs, operators accessing admin interfaces, and pipelines delivering releases. Unrestricted egress can create additional data exfiltration paths if a component is compromised.

If using infrastructure services with public interfaces, distinguish the provider's management plane from application data endpoints. Each type has its own identity, permission, and network conditions; one cannot conclude with a sentence “this service uses HTTPS.”

### 5.2. Human Identities, Machine Identities, and Secrets

Human identities include users, support staff, and administrators. Machine identities include API, worker, pipeline, backup jobs, and recovery tools. Each group needs task-scoped and environment-scoped permissions.

Specify where credentials are issued, how permissions are granted, expiration, revocation mechanisms, and where secrets are stored. Do not share one common admin account across all tasks and rely on application logs to guess who acted.

Environments must have separate secrets and permissions per chosen policy. A test suite may be safe using dummy data yet create a dangerous path if granted the same keys or credentials that access production.

### 5.3. Data, Logs, and Copies

List primary data storage, attachments, caches, indexes, exports, logs, and backups. For each location, determine who may read/edit/delete, retention period, location, and handling during recovery.

Do not copy production data to UAT merely by renaming a database. In this lesson's illustrative policy, non-production environments use only synthetic data. If an organization wishes to permit a transformed dataset, separate requirements are needed for how it is generated, residual identifiability, approvers, and evidence prior to transfer.

Logs can also contain sensitive data. Shipping logs to an external observability service is a data-sharing flow requiring evaluation of data fields, access permissions, retention, and incident response responsibilities.

### 5.4. Release Chain and Configuration Changes

Describe source code origin, build process, human or system approvers, release registry, and deployment execution point. An **artifact** is a packaged output of the build process, such as an application package or container image.

Identify releases using verifiable content identifiers rather than relying solely on mutable tags. For example, a content hash digest helps reconcile approved artifacts with deployed artifacts; a digest alone does not prove a trustworthy build origin. The team must still define artifact origin, build identity, and pre-release checks.

Changes to network configuration, permissions, debug modes, or logging levels can alter security posture without changing code. Profiles must cover these change paths as well, including emergency hotfixes.

### 5.5. Observability and Recovery

Record events needing auditing, alert destinations, responders, and dependencies like time synchronization. Correlating events across pipeline, infrastructure, and application requires timestamps and sufficient correlation IDs.

For recovery, determine not only data copies but also keys, configurations, identities, traffic cutover methods, and reconciliation with external systems. An unreadable backup due to missing keys fails recovery goals. A restore using old permissions can reintroduce revoked access.

## 6. Allocating Responsibilities When Using Managed Services

Managed services can reduce operational effort yet do not eliminate product security decisions. Specific division depends on contracts, service types, and actual configurations.

| Item | Questions to Confirm | Responsibilities Typically Remaining with Product Team |
|---|---|---|
| Execution platform | Who patches the OS or platform? What is the patch scope? | Updating in-scope code and dependencies, runtime config, compatibility testing |
| Managed database | Who manages infrastructure? To what extent are backups built-in? | Data access permissions, network exposure config, retention, recovery verification |
| File store | Which access and sharing mechanisms are supported? | Public-access policies, read/write identities, file and link lifecycles |
| Identity service | Which authentication assertions are provided? | Verifying assertions, account mapping, business authorization, and access revocation |
| Logging tool | Where is data stored and who administers it? | Selecting logged fields, redacting necessary data, read permissions, and investigation |
| Externally provided CI/CD | Who runs build jobs, holds credentials, and connects to PROD? | Restricting permissions, managing secrets, controlling release sources and deploy conditions |

This is a checklist of questions to determine responsibility, not a uniform matrix across all providers. Each critical control needs an implementer, a verifier, and an evidence source. An unowned responsibility gap must be addressed or accepted by an authorized decision-maker as residual risk.

## 7. From Environment Characteristics to Security Requirements

The derivation chain should maintain traceability:

> Deployment condition → risk scenario → outcome to protect → mandatory behavior → enforcement point → evidence.

For example: “CI/CD runner lies outside production domain” is a condition; “deployment credentials leak from an untrusted job” is a scenario; “only approved releases can modify PROD” is the goal. Requirements must specify how to restrict identities, release sources, and permissions at the deployment point.

The illustrative requirements below use the maintenance portal's policy, not default settings for every system.

### ENV-REQ-01 — Separate Permissions and Data Across Environments

Identities in DEV, TEST, and UAT shall not hold permission to read data, read secrets, or modify PROD resources. These environments shall use only synthetic data per the agreed matrix. Every permitted connection path shall have documented purpose and scope; credentials shall not be shared by default.

**Related Risk:** A compromised test component becomes an entry path into production.

**Verification:** Use each non-production identity to attempt reading secret stores, accessing data, and invoking PROD deployment actions; all out-of-scope actions must be denied. Reconcile actual permissions and connection configs against the environment catalog. Seeing two differently named databases is insufficient.

### ENV-REQ-02 — Expose Only Approved Entry Points

In the example, business traffic from the Internet shall enter only registered public entry points over HTTPS on TCP 443. Databases, administrative APIs, and deployment control points shall not face the Internet directly. Internal and outbound flows shall match the approved list of sources, destinations, identities, and purposes.

**Related Risk:** Unintended attack surface or uncontrolled data exfiltration paths.

**Verification:** Inspect configurations and test actual connectivity from outside, from the application domain, and from the administrative domain. Confirm both flows that must succeed and flows that must be blocked. Port 443 is merely a detail of the example policy; protection still requires authentication, authorization, and secure request handling.

### ENV-REQ-03 — Control Elevated Administrative Privileges

Personnel performing PROD administrative actions shall use personal identities, multi-factor authentication, and task-scoped grants. In the example, an elevated grant is valid for at most **60 minutes** from issuance. After expiration, new administrative requests shall not continue using that grant, even if the login session remains open.

**Related Risk:** Long-lived administrative privileges or inability to identify who acted.

**Verification:** Attempt operations before grant, within validity, and after expiration; reconcile identity, reason, grantor, timestamp, and action with audit logs. If an emergency mechanism exists, specify allowed users, scope, duration, and post-incident review separately.

### ENV-REQ-04 — Restrict Deployment Identities and Release Sources

Pipelines shall deploy to PROD only through registered identities and control points. That point shall verify the artifact originates from an allowed release source and matches an approved content identifier; if verification fails, deny deployment. TEST job permissions shall not modify PROD artifacts or configurations.

**Related Risk:** Unauthorized builds or tampered artifacts entering production.

**Verification:** Test wrong-digest artifacts, artifacts from unpermitted sources, and test identities requesting deployment. Reconcile approved builds, actually running builds, and deployment events. Where rollbacks are supported, rollback builds must also satisfy defined release-source policies.

### ENV-REQ-05 — Audit Changes and Detect Configuration Drift

The system shall log audit events for deployments, elevated privilege changes, public entry-point changes, data access policy changes, and recovery actions. Events shall include identity, environment, resource, action, outcome, timestamp, and correlation ID; do not log secret values or tokens.

The team shall maintain a baseline list of security configurations to monitor. In the example, unauthorized drift on public entry points and data-store read permissions shall be detected and routed to the operations queue within **15 minutes** of taking effect. **Configuration drift** here means a difference between live configuration and the approved baseline.

**Related Risk:** Configuration expanded out of control without detection.

**Verification:** In a representative verification environment, make a controlled change and measure time to alert; verify audit fields, log read/modify permissions, and loss of observability stream. Comparing only configuration files in a code repository misses direct edits on live resources.

### ENV-REQ-06 — Recover Complete Procedures, Data, and Permissions

Suppose the service owner selects **RPO no more than 15 minutes** and **RTO no more than 60 minutes** for loss of the primary serving domain, while the backup store, keys, and recovery domain remain usable.

- **RPO — Recovery Point Objective:** acceptable data loss expressed as time. In this scenario, the restored data point must fall within 15 minutes prior to the incident for agreed in-scope data.
- **RTO — Recovery Time Objective:** target time to restore service. In the example, measured from disruption until users can log in, create/read tenant-rightful requests, and download valid files on the recovery environment, following mandatory verification steps.

Recovery procedures must bring in-scope databases, attachments, required keys, application configs, and access policies. Before opening traffic, verify permissions, reconcile data state, and control outbound-sending jobs. During drills, prevent sending real emails or causing effects outside test scope.

**Related Risk:** Having backups yet being unable to serve business or reopening service with an incorrect security state.

**Verification:** Run drills under defined conditions, record measurement milestones, and run business/authorization checks. A 15-minute backup schedule does not by itself prove RPO is met; booting one machine does not prove RTO is met. If survivability against backup-domain or key compromise/loss is also required, add corresponding scenarios and requirements.

## 8. Sufficient Deployment Profile Template for Specifications

There is no need to cram every infrastructure detail into a single write-up. Provide enough detail so each assumption and requirement has an enforcement place and an owner.

```text
Environment ID: ENV-PROD-01
Profile version: 1.0, intended design status
Purpose: Serve multi-tenant maintenance intake portal
Service owner: Maintenance portal operations focal point
Hosting model: Cloud, dedicated production administrative domain
Components: Entry point, API, worker, queue, database, file store
Data: Maintenance requests, contact info, attachments
Public exposure: Registered HTTPS portal
Admin path: Personal identity, MFA, time-bound task-scoped permissions
Machine identities: API, worker, deployment, backup, and recovery separated by task
Release path: Permitted artifact registry -> control point -> PROD resources
External dependencies: Identity, email, observability via defined interfaces
Backup/DR: Separate permission domain; restore data, keys, and config
Linked requirements: ENV-REQ-01 through ENV-REQ-06
Assumptions needing confirmation: Recovery domain and keys remain usable in DR scenario
Undecided: Detailed outbound destination list and confirmer per destination
Evidence to collect: Permission matrix, connectivity checks, audit, recovery drills
Re-evaluation conditions: Changing providers, locations, permissions, data, or release path
```

Distinguish **intended design**, **deployed configuration**, and **verified results**. A design profile stating “database is not public” is a requirement or intent; concluding about actual configuration requires evidence at the proper stage.

Undecided information needs an owner and a closing date. Never turn a blank space in a profile into a default assumption that the system is already secure. Environment IDs and requirement IDs must remain stable to support traceability as architecture evolves.

## 9. Maintaining Traceability Across the Development Lifecycle

| Stage | How Is the Environment Profile Used? | Evidence or Decisions to Retain |
|---|---|---|
| Scoping | Lock environment types, data, users, and responsibilities | Environment matrix, assumptions, and undecided items |
| Design | Pick enforcement points for identity, authorization, network, logs, recovery | Diagrams, architectural decisions, requirement-risk links |
| Development | Configure deployment paths and permissions per profile | Managed configs, release references, change ownership |
| Verification | Test behavior and configurations in representative environments | Permission, connectivity, alerting, and recovery test results |
| Release | Confirm build, configuration, and service-opening conditions | Artifact identifiers, check results, release audit |
| Operations | Monitor changes, incidents, and configuration drift | Alerts, incident handling, approved changes |

Representative environments must match attributes affecting the requirements under verification. Not all resources need identical scale, yet a local instance lacking tenants, pipelines, or admin portals cannot be used to conclude corresponding requirements pass in PROD.

When differences exist between test and deployment sites, record what was testable, what needs additional verification at target, and limits of conclusions. This grounds residual risk assessment in real evidence.

Changes mandating review typically include: adding public endpoints, changing providers, bringing real data to other environments, increasing pipeline privileges, adding deployment regions, changing key management, or changing DR procedures. Reviews must trace affected requirements rather than merely editing a box on a diagram.

## 10. Common Errors and Fixes

| Practice | Gap Created | Improvement |
|---|---|---|
| Writing only “cloud” or “on-premises” | Unclear who manages, who accesses, and where data goes | Describe each dimension: purpose, hosting, execution, operations, and accountability |
| Using environment names to infer isolation | May still share permissions and secrets | Verify actual accounts, permissions, networks, keys, and data |
| Protecting only user-facing APIs | Misses pipelines and admin interfaces | Describe both serving paths and system-change paths |
| Assuming managed services protect everything | Customer-side permissions and configs left uncovered | Lock responsibilities and evidence for each control |
| Using real data for UAT because “internal only” | Copies accessible to other teams under weaker monitoring | Define per-environment data policies and control copy transfers |
| Checking only config files in code repos | Direct live edits go undetected | Compare live state and monitor configuration drift |
| Having multiple instances so concluding DR exists | Instances may share data, keys, or privilege domains | Analyze common failures and drill the full procedure |
| Changing config without updating profile | Requirements, architecture, and evidence drift out of sync | Tie profile updates and requirement reviews into change workflows |

## 11. Applied Exercise

A team wants to add an externally operated CI/CD runner to build faster. The runner needs to read code, produce artifacts, and request deployment to UAT. The team proposes reusing existing PROD deployment credentials to reduce configuration.

Perform the following:

1. Place the runner into the deployment profile and diagram, marking the new administrative path.
2. List source code, artifacts, secrets, and resources the runner can impact.
3. Write a risk scenario where an untrusted build job reads shared credentials.
4. Write requirements restricting runner permissions and conditions for accepting artifacts.
5. State checks proving UAT permissions cannot deploy to, read secrets from, or access data in PROD.
6. Identify who must confirm log retention, secret management, and incident handling responsibilities with the provider.

**Self-Check Hints:** The runner creates a new execution domain and identity in the system-change chain. It does not need PROD permissions merely because artifacts might later be promoted to PROD. UAT permissions, build approval permissions, and PROD deployment permissions must be scoped by task. Verification must check artifact origin, content identifiers, and deployment-requesting identities, rather than merely checking that the build job reported success.

## 12. Environment Profile Handover Checklist

- [ ] Each environment has clear purpose, scope, owner, and design milestone.
- [ ] Hosting model, execution form, and operational model are described separately.
- [ ] Public exposure, internal paths, outbound paths, and admin paths are identified.
- [ ] Human, application, pipeline, backup, and recovery identities have defined permission scopes.
- [ ] Data, secret, and key policies across environments are clearly stated.
- [ ] Copies, logs, temp files, and recovery sites are brought into scope.
- [ ] Release chain covers artifact origin, approvals, deployment, and config changes.
- [ ] Provider and product-team responsibilities have no unaddressed gaps.
- [ ] Incident scenarios, recovery targets, and remaining assumptions are agreed.
- [ ] Requirements link to risks, enforcement points, and acceptance evidence.
- [ ] Differences between verification and production environments are recorded.
- [ ] Undecided items have owners and re-evaluation conditions on environment change exist.

A sufficiently clear deployment profile helps the team turn information security objectives into behaviors implementable and verifiable in the exact operational context. The value of the profile lies in pinpointing the concrete permissions, data, responsibilities, and evidence on which each security requirement depends.
