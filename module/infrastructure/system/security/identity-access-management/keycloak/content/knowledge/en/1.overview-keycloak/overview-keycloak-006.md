# When You Should and Should Not Self-Host Keycloak

## 1. Separating Two Decisions Before Choosing an Architecture

An organization may need Keycloak to unify login, connect identity sources, and issue access credentials across many applications. However, **choosing Keycloak** and **taking responsibility for self-hosting Keycloak** are two separate decisions.

Self-hosting means the organization is responsible for keeping the identity service running and secure: deployment, configuration, data management, upgrades, monitoring, recovery, and incident response. You can rent cloud infrastructure or a managed database and still be self-hosting Keycloak; renting servers does not transfer IAM responsibility to another party.

Conversely, a vendor may operate the platform for the organization under a service contract. The organization must still administer clients, users, policies, and how applications check permissions within its share of responsibility. Always read the actual service scope rather than inferring from the "managed" label.

This lesson uses technical and organizational criteria to make the decision. The scenarios are hypothetical examples; there is no single user-count threshold that applies to every system.

## 2. What Does Self-Hosting Entail?

Logging in successfully on a test machine only proves a happy path works. A real production system must handle load, configuration changes, infrastructure failures, and recovery scenarios.

[Keycloak's production configuration guide](https://www.keycloak.org/server/configuration-production) covers components such as hostname, TLS, reverse proxy, database, production settings, and health checks. This demonstrates that production deployment involves many responsibilities beyond starting the process.

| Responsibility area | Question to answer | Useful operational evidence |
|---|---|---|
| Infrastructure and connectivity | Who manages DNS, TLS, proxy, traffic, and database? | Architecture, controlled configuration, and assigned owner |
| Identity configuration | Who controls redirect URIs, client permissions, MFA, and admin accounts? | Change workflow and approval history |
| Updates | When a security fix needs to be applied, who evaluates and deploys it? | Maintenance schedule, staging environment, and rollback plan |
| Monitoring | How do you know users cannot log in before they report errors? | Login flow checks, alerts, and on-call rotation |
| Data | If data or configuration is lost, where do you restore from? | Protected backups and recovery drill results |
| User support | Who handles lost authentication factors, locked accounts, or broken identity links? | Auditable verification and support workflow |
| Application integration | Who ensures clients and APIs perform protocol checks properly? | Application catalog and integration test cases |

Choosing multiple replicas does not solve this entire table. [Keycloak's high availability overview](https://www.keycloak.org/high-availability/introduction) makes clear that availability also depends on the database, network, load balancing, infrastructure, and failover procedures.

## 3. Cases Where Self-Hosting Has a Sound Basis

### 3.1. Specific Infrastructure and Data Control Constraints

An organization may need to deploy inside an internal network, restrict outbound connections, or control where identity data is stored. In such cases, self-hosting can satisfy the required architecture.

Translate broad requirements into verifiable constraints:

- Which components are permitted to connect to the Internet?
- Where are identity data, backups, logs, and keys stored?
- Who may access the data and under what procedure?
- Does it need to operate when connectivity to an external service is lost?

Simply placing servers inside a private network is not enough to prove those constraints are met. For instance, the login flow might still depend on an external identity provider or an external email service. Conclusions must be based on the entire path of data and authentication.

### 3.2. Multiple Systems Sharing a Common Identity Platform

An organization with many applications may want consistent administration of realms, clients, roles, groups, authentication policies, and sessions. If a platform team with clear ownership already exists, self-hosted Keycloak can become a shared internal service.

The benefit increases with standardized integration practices: client registration templates, scope naming conventions, token verification guidelines, staging environments, and an onboarding workflow for new apps. If each team integrates differently without an owner, centralizing the server still does not yield unified operations.

### 3.3. Need to Control Change Schedules and Integration Capabilities

Some systems require coordinating change timing across many applications or partners. Self-hosting allows the organization to control testing and rollout within its managed scope.

In return, control comes with the obligation to update proactively. Indefinitely postponing an upgrade out of fear of breaking applications builds operational debt. Every customization or extension needs an owner, compatibility checks, and a maintenance plan.

### 3.4. Existing Capability to Operate Critical Services

A team experienced with databases, secrets, monitoring, incident response, and automation can leverage existing platforms. Still, general web operations experience does not replace knowledge of session lifecycles, signing keys, protocols, and identity linking.

A positive sign is being able to answer clearly: who receives off-hours alerts, who is the backup, and which environments they have practiced recovering. Having only one engineer who knows the entire configuration is a maintainability risk.

## 4. Cases Where You Should Not Self-Host Yet

### 4.1. No Owner and No Incident Response Capability

A product requiring continuous availability that only has a small development team, no on-call rotation, and no recovery procedure usually lacks the foundation to self-host critical IAM.

Example: the sales application cannot log users in during a peak business day, yet the only person who understands the identity system is on leave. The problem to solve is support and recovery capability, not adding another identical container.

In this situation, you can evaluate a service operated by another party or use the organization's existing identity platform. You must still verify actual responsibilities, integration capabilities, and limits of that option.

### 4.2. The Main Reason Is Only "Free Software"

License cost and total cost of ownership are two different quantities. A formula usable for both self-hosting and managed services is:

```text
Periodic cost of ownership
= infrastructure + operational effort + updates and testing
+ backups and recovery + user support
+ switching cost + expected incident loss
```

There is no need to assign an artificially precise number to incident loss. You can describe it using ranges and scenarios: a one-hour login outage during off-peak hours has a different impact from one hour right before a customer submission deadline.

A large number of accounts also does not automatically prove self-hosting is cheaper. You must consider login volume, concurrency levels, availability requirements, available staff, and contract terms of alternatives.

### 4.3. Simple Needs Already Met by an Existing Identity Source

If an internal application can directly use an identity system the organization already operates well, putting Keycloak in the middle needs a clear purpose. A broker layer can be useful when consolidating multiple sources or stabilizing protocols across many apps, but it also introduces extra configuration and another component that can fail.

The question should be: "What unmet requirement does Keycloak solve?" Simply wanting to deploy a new tool is not enough justification to add a component to the login path.

### 4.4. High Commitments Without Matching Architectural Investment

Requirements to survive loss of an infrastructure zone, recover rapidly, or avoid losing important changes must be paired with data, networking, load balancing, and operational design. Commitments should not be made based on node count alone.

According to [Keycloak's HA guide](https://www.keycloak.org/high-availability/introduction), there are single-cluster and multi-cluster models with distinct deployment conditions. A more complex model should be evaluated against availability needs and operational capability rather than treated as the default choice.

### 4.5. Deep Customizations Needed Without Maintainers

A specialized requirement can lead to adding extensions, modifying login themes, or altering workflows. The more you rely on customization, the more the organization must track platform changes and re-verify on upgrades.

If the project plan only budgets enough to "make it work" without maintenance capacity, self-hosting with heavy customization easily produces a hard-to-upgrade system. Try meeting needs with standard configuration and protocols first, then evaluate which extensions are genuinely necessary.

## 5. Comparing Responsibility Models

| Criterion | Self-hosted Keycloak | Managed Keycloak service | Other IAM service or existing IdP |
|---|---|---|---|
| Infrastructure responsibility | Primarily handled by the organization | Per contract; verify actual scope | Per existing service model |
| Platform updates | Planned and executed by the organization | May be performed by the provider | Per provider policy or internal team |
| Customization | Full control, but must self-maintain | Depends on supported scope | Depends on integration capabilities and interfaces |
| Integration capability | Must be verified on chosen version | Must also verify service limits | Must verify protocols, claims, and account lifecycle |
| Cost | Infrastructure, staffing, and operations | Service fee plus organization-owned share | Fee or internal cost per option |
| Exit plan | Designed and rehearsed by the organization | Requires data export and handover terms | Requires assessing data, passwords, MFA, and app dependencies |

This table is a responsibility analysis framework and does not assert that all providers offer identical features. A "managed" contract might cover only server operations, while realm changes or recovering from misconfiguration remain the customer's job.

Configuration export capability is also not equivalent to migrating all identities to another product. You must check portability of passwords, account-linking metadata, authentication factors, and permission semantics. Having applications use OIDC or SAML standardizes integration but does not automatically eliminate all switching costs.

## 6. A Verifiable Decision Process

```mermaid
flowchart TD
    A[Identify IAM requirements and identity sources] --> B[Check how far existing platforms meet needs]
    B --> C[Identify infrastructure and data constraints]
    C --> D[Compare responsibility models and costs]
    D --> E[Test integration and recovery]
    E --> F{Clear owner and requirements met?}
    F -->|Yes| G[Approve deployment with evidence]
    F -->|No| H[Adjust scope or operating model]
    H --> D
```

A useful pilot needs to go further than opening the login screen:

1. Integrate at least one representative application and one API.
2. Verify login, logout, permission changes, and account locking per requirements.
3. Test the identity sources or authentication factors critical to the system.
4. Measure behavior when a component fails and when resources are constrained.
5. Restore data, configuration, and required secrets in a separate environment.
6. Practice a version change following the guide for the chosen version.
7. Document remaining manual tasks and the owner responsible for each part.

Do not use a pilot to make commitments beyond what was verified. Having tested only a single process crash does not prove resilience against a full-zone outage or data corruption.

## 7. Three Selection Scenarios

### Scenario A: Internal Platform with a Dedicated Operations Team

The organization has many applications, a central user store, private infrastructure, and an active on-call incident process. A platform team takes ownership of the identity service, maintains a staging environment, and has rehearsed recovery.

**Conditional conclusion:** self-hosting Keycloak is a well-founded option for deep evaluation. The next step is verifying integration, load, recovery, and change processes against real requirements.

### Scenario B: New Product with a Very Small Team

The team needs to launch quickly, has no off-hours on-call rotation, and has never restored a database. Login is a prerequisite for customers to use the product.

**Conditional conclusion:** do not place a critical identity service on a self-hosted model at this stage. Evaluate a managed platform or narrow the initial scope, while clearly identifying the responsibilities the team must still handle.

### Scenario C: System with Restricted Outbound Connectivity

Applications must run inside a private network and maintain login when outbound connectivity is unavailable. The organization can allocate staff and infrastructure, yet has not verified all dependencies of the authentication flow.

**Conditional conclusion:** self-hosting can fit, provided email, user directories, identity providers, system time, and support workflows are all verified. Network conditions of one component do not represent the entire flow.

## 8. Decision Records Worth Keeping

A decision record useful for future reviews should capture:

- Specific IAM requirements and the options considered.
- Rationale for selecting the operating model based on real constraints.
- Primary owner, backup owner, and responsibilities remaining with applications.
- Availability targets, recovery time, and acceptable data loss.
- Pilot results, unverified limits, and remediation plan.
- Projected periodic costs and scheduled review date.
- Transition plan if initial assumptions no longer hold.

The decision can change as the number of applications, data requirements, or team capability evolves. The hallmark of a good choice is alignment between requirements, desired control, and the ability to carry out operational responsibilities.