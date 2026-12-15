# What Is an Attack Surface?

Every application has places where users, other systems, or administrators can interact with it. These might be a login page, an API, an admin portal, a cloud server, a service account, a webhook, or a pipeline that deploys source code to a runtime environment. Each such place creates an opportunity for an external or internal actor to send requests, supply data, exercise permissions, or modify state.

An **attack surface** is the collection of assets, exposure points, interfaces, identities, data flows, and trust relationships through which an actor can interact with a system and attempt to compromise its confidentiality, integrity, or availability. This surface includes both what is publicly exposed on the Internet and what is only reachable from an internal network, authenticated accounts, cloud environments, or the software supply chain.

Understanding the attack surface helps security teams answer three foundational questions: what does the system have, who or what can reach each component, and from a given exposure point, which assets or data can be reached. This forms the basis for prioritizing hardening, designing scoped testing, and recognizing when the system changes.

## 1. Distinguishing Attack Surface from Related Concepts

The following security terms often appear together but describe different aspects:

| Concept | Meaning | Example |
|---|---|---|
| **Attack surface** | The entire scope of assets and interaction points that an actor can use to impact the system | Websites, APIs, cloud accounts, admin portals, deployment pipelines, and integrations |
| **Entry point** | A specific location where an actor can send requests, data, or commands into the system | Login endpoint, order submission API, SSH, webhook |
| **Attack vector** | The method or means used to exploit an exposure point or weakness | Abusing a login session, uploading a malicious file, exploiting an API missing authorization checks |
| **Vulnerability** | A weakness in design, source code, configuration, or operations that can be exploited | Broken access control, outdated library, public storage bucket |
| **Attack path** | A sequence of steps linking multiple weaknesses, permissions, or components to achieve an objective | Compromised employee account → access code repository → modify artifact → deploy malicious code |
| **Exposure** | The degree to which an asset or interface can be reached in a specific context | An admin service exposed to the Internet or restricted to VPN access only |

An entry point does not necessarily contain a vulnerability. A well-designed API is still part of the attack surface because it accepts external requests and must process data, identities, and access permissions. Conversely, a vulnerability in a component that cannot be reached from any path may have a lower likelihood of exploitation, though it still needs to be managed.

Therefore, **an attack surface is not a list of vulnerabilities**, nor is it simply the count of open network ports. It describes the scope of interaction and the paths that can lead to impact. Risk assessment must combine this surface with weaknesses, reachability, actor privileges, and the criticality of target assets.

## 2. Components That Make Up an Attack Surface

In a modern system, the attack surface spans applications, APIs, infrastructure, identities, networks, and the supply chain. An inventory containing only servers and IP addresses will miss many critical access paths.

### 2.1. Assets and Services

Assets are components that need protection or can affect system operations. Examples include:

- Web applications, mobile applications, backend services, and microservices.
- API gateways, REST or GraphQL endpoints, gRPC services, and webhooks.
- Servers, virtual machines, containers, Kubernetes clusters, serverless functions, and cloud resources.
- Databases, object stores, message queues, caches, backups, and logging systems.
- Domain names, DNS records, digital certificates, IP addresses, and network connection points.
- Source code repositories, build systems, CI/CD runners, package repositories, and artifact registries.
- User accounts, administrative accounts, service accounts, access keys, and tokens.

Assets can exist across multiple environments such as development, testing, staging, and production. A forgotten test resource can still create an entry path into the production system if it shares identities, networks, secrets, or data.

### 2.2. Entry Points and Interfaces

Entry points are where data, requests, or commands enter a component. Common examples include:

- Login, registration, password reset, file upload, and search forms.
- API endpoints, URL parameters, headers, cookies, request bodies, and communication protocols.
- Admin portals, operational interfaces, SSH, RDP, cloud consoles, and Kubernetes interfaces.
- Webhooks, queues, event receivers, partner connections, and bulk data import interfaces.
- Token issuance flows, single sign-on (SSO), OAuth, account linking, and customer support functions.
- Pipeline triggers, code review workflows, deployment scripts, and software update mechanisms.

An interface can have multiple entry points. For example, an order creation API might receive data from a web app, a mobile app, a payment partner, and a background job. Each source has different identities, permissions, data formats, and trust levels; therefore, each flow should be recorded individually rather than treated as a single connection.

### 2.3. Identities and Permissions

Identities determine who or which component is allowed to perform an action. The attack surface involves:

- User, employee, vendor, and administrator accounts.
- Service accounts, workload identities, roles, and cross-account delegation mechanisms in the cloud.
- Passwords, API keys, access tokens, refresh tokens, session cookies, and machine certificates.
- Login, account recovery, provisioning, privilege escalation, and revocation workflows.
- Permissions of pipelines, bots, third-party applications, and automated integrations.

A service that does not open ports directly to the Internet can still be impacted if an attacker compromises an account with access to it. Thus, identities and permissions must be treated as real access paths, not merely auxiliary configuration.

### 2.4. Data Flows and Trust Boundaries

Data flows show where data originates, which components it passes through, where it is processed, and where it is ultimately stored or sent. A trust boundary is where data, identities, or permissions cross from a zone with one level of trust to another.

Examples of trust boundaries:

- From the Internet into the application network.
- From the frontend into the backend API.
- From an organization's service to a partner's API.
- From a development team's cloud account to a production account.
- From a CI/CD runner to an artifact repository and deployment environment.
- From a workload to a secrets management service or cloud metadata service.

At each boundary, you must identify what data is accepted, which identities are trusted, which permissions are forwarded, and which controls verify the request. If a component receives data from a less-trusted zone but treats it as trusted internal data, that boundary can become a point of risk.

### 2.5. Configuration, Operations, and Supply Chain

The attack surface is also shaped by how the system is configured and maintained. Examples include unnecessary admin ports, debug services, public storage repositories, overly permissive network rules, secrets embedded in configuration, outdated container images, unvetted packages, or shared CI runners with excessive privileges.

The software supply chain is also part of the attack surface. Source code, libraries, build tools, package registries, artifacts, and release processes can directly affect running software. If one link is compromised, the impact can spread across multiple environments without exploiting any public-facing application interface.

## 3. Viewing the Attack Surface Through an Example

Suppose an online store has a website, mobile app, API, payment service, database, invoice storage, and CI/CD pipeline. These components form multiple exposure points:

| Component | Exposure point or permission to examine | Security question |
|---|---|---|
| Website | Login, search, shopping cart, invoice download | Is input data validated and handled safely? |
| API | Endpoints to view, create, and cancel orders | Does each request check identity and authorization on the specific object? |
| Payment service | Webhooks and integration keys | Are webhook signatures verified and secrets protected? |
| Storage | Invoice download URLs and object read permissions | Can a user access another user's invoices? |
| Cloud | Roles, security groups, control plane | Are administrative permissions overly broad or exposed externally? |
| CI/CD | Code repo, runners, artifacts, and deployment permissions | Who can alter code or artifacts deployed to production? |

The diagram below illustrates the primary flows. It is not a complete deployment diagram; its purpose is to show that an application has many interaction paths and multiple trust boundaries.

~~~mermaid
flowchart LR
  internet["Internet / users"] --> edge["CDN / WAF"]
  edge --> web["Web frontend"]
  edge --> api["API gateway"]
  web --> api
  partner["Partner"] --> hook["Webhook"] --> api
  api --> identity["Identity service"]
  api --> service["Business service"]
  service --> data["DB / object storage"]
  developer["Developers / CI/CD"] --> registry["Artifact repository"]
  registry --> runtime["Cloud runtime environment"]
  runtime --> service
  admin["Administrator"] --> control["Cloud control plane"]
  control --> runtime
~~~

Consider two hypothetical attack paths:

1. An attacker sends a request to the order lookup API. The API authenticates the user, but only checks that the user is logged in without verifying whether the order belongs to that user. The entry point is the API; the weakness lies in object-level authorization; the affected asset is order data.
2. An attacker compromises a developer account with permission to modify the pipeline. From the pipeline, the attacker alters an artifact and uses deployment permissions to push the modified version to production. The attack path traverses identity, code repository, build system, artifact repository, and runtime environment.

These two examples show that testing only the public website will not uncover the full risk. The attack surface must encompass both application interfaces and the permissions, services, and processes capable of affecting the application.

## 4. The Attack Surface Varies by Actor and Context

There is no single attack surface list that holds true for every scenario. The observable scope depends on the actor, privileges, and access location:

- **Unauthenticated external actor:** typically only reaches public resources, Internet endpoints, DNS, websites, and APIs allowing anonymous access.
- **Authenticated user:** can additionally reach personal data, role-based features, user-facing internal APIs, and session management flows.
- **Employee or vendor:** can access VPNs, operational tools, code repositories, support systems, or data according to assigned permissions.
- **Compromised service account:** can call internal APIs, read secrets, or access cloud resources depending on the workload's permissions.
- **Administrator or privileged cloud account:** can affect network configuration, identities, storage, logs, and deployment environments.

When defining scope, clearly state the system, environment, actor types, and access assumptions. A service classified as "internal" may still be in scope if an actor has compromised an internal machine, a VPN account, or a workload permitted to call that service.

## 5. Why Identify the Attack Surface?

Inventorying and understanding the attack surface provides several direct benefits:

1. **Find forgotten assets:** discover subdomains, APIs, test environments, service accounts, buckets, or integrations no longer tracked by operations teams.
2. **Understand reachability paths:** know from which entry points an actor can reach which critical data, systems, or privileges.
3. **Prioritize effectively:** focus on exposure points that can lead to high impact rather than treating every finding with equal priority.
4. **Define testing scope:** keep security testing targeted, owned, and clearly bounded.
5. **Reduce risk during changes:** recognize when new APIs, ports, permissions, services, or integrations expand exposure.
6. **Support incident response:** when an account, component, or vendor is compromised, asset maps and trust flows help identify the potentially affected area.

Without a reliable inventory, an organization struggles to know what it needs to protect and struggles to prove that a change has actually reduced risk.

## 6. Approach to Identifying the Attack Surface

At a high level, the process of identifying the attack surface can follow these steps:

### Step 1: Define Scope and Objectives

Specify the applications, services, cloud accounts, networks, environments, and owning organization. Identify the actor types to consider, such as Internet users, internal users, vendors, or service accounts. Clarify protection objectives such as customer data, payment functionality, administrative privileges, or service availability.

### Step 2: Build an Asset Catalog

Combine appropriate inventory sources such as asset catalogs, cloud platforms, DNS, API gateways, identity management systems, network configurations, code repositories, container registries, and integration lists. Record both production environments and related environments that have permissions or data connections to production.

Each record should minimally include: asset name or identifier, asset type, environment, owner, deployment location, criticality level, operational status, and last verification timestamp.

### Step 3: Document Entry Points and Access Conditions

For each asset, record interfaces, protocols, connection sources, authentication requirements, authorization mechanisms, and permitted user or system groups. Distinguish between public exposure points, internal-network-only exposure points, and exposure points requiring specific identities or privileges.

### Step 4: Map Data Flows and Trust Boundaries

Trace critical data from its origin to where it is processed, stored, and shared. Mark trust-zone transitions, account switches, token exchanges, and third-party service calls. At each step, identify authentication, authorization, data validation, and logging controls.

### Step 5: Link Assets to Owners and Risks

Associate each asset and entry point with its responsible team, accessible data, usable permissions, technical dependencies, and existing controls. An inventory without owners or verification dates quickly loses reliability.

### Step 6: Verify Within Authorized Scope

Reconcile the catalog against actual configurations and runtime state using methods authorized by the organization. Verify whether endpoints are still active, whether permissions match documentation, whether resources are unintentionally public, and whether data flows match the design. All active testing must have clear scope, timing, and authorization.

## 7. Risk Assessment and Prioritization

Not all exposure points carry the same level of risk. When prioritizing, consider concurrently:

- **Reachability:** is the asset public on the Internet, open only on an internal network, or restricted by special privileges?
- **Exploitation prerequisites:** what account, token, network position, or user interaction does an actor need?
- **Privilege level:** can the entry point execute actions with user privileges, service privileges, or administrative privileges?
- **Asset value:** is the underlying data or functionality sensitive or business-critical?
- **Known weaknesses:** are there software bugs, misconfigurations, overly broad permissions, or missing controls?
- **Lateral movement potential:** can an actor pivot from this component to other systems, accounts, or environments?
- **Mitigating controls:** do strong authentication, network segmentation, permission boundaries, monitoring, and detection mechanisms reduce likelihood or impact?

For example, a public API allowing modification of payment details without authorization checks typically needs remediation before an isolated test interface holding minimal data. However, an internal admin portal with high privileges can still carry high priority if many accounts or workloads can reach it.

Do not collapse all factors into a single score and treat it as an absolute conclusion. Scores only assist with ordering; final decisions must consider context, business impact, exploitability, and the reliability of inventory data.

## 8. Common Ways to Reduce the Attack Surface

After identifying and prioritizing, organizations can reduce the number of exposure points or reduce the likelihood that an exposure point is abused:

- Remove services, endpoints, accounts, network ports, and environments that are no longer needed.
- Restrict access sources using firewalls, security groups, private endpoints, VPNs, or appropriate network segmentation.
- Require strong authentication and enforce authorization checks per resource, object, and action.
- Apply the principle of least privilege to users, service accounts, workloads, and pipelines.
- Protect tokens, API keys, certificates, and secrets; restrict their scope, lifetime, and usability.
- Validate input data, control file uploads, enforce size and content-type limits, and handle errors safely.
- Patch operating systems, frameworks, libraries, container images, and build tools according to vulnerability management processes.
- Protect code repositories, review workflows, CI/CD runners, artifacts, and deployment permissions; verify the provenance of released components.
- Disable debugging and unnecessary admin interfaces; remove default configurations, sample data, and sensitive information from runtime environments.
- Log activity, monitor for anomalous access, and alert when assets, permissions, or configurations change unexpectedly.

Reducing the attack surface does not mean eliminating all interfaces. An application still needs APIs to serve customers. The goal is to retain only exposure points with a clear business justification, limit who can access them, minimize their permissions, and control the data passing through.

## 9. Tracking the Attack Surface Over Time

The attack surface changes when development teams add APIs, spin up new environments, modify network rules, grant partner access, update pipelines, or deploy cloud services. Therefore, a one-time inventory is not sufficient.

Tie attack surface updates to change activities such as:

- Creating or deleting cloud resources, servers, containers, and endpoints.
- Adding subdomains, certificates, APIs, webhooks, or third-party integrations.
- Modifying roles, policies, permission groups, secrets, and authentication mechanisms.
- Changing repositories, dependencies, runners, artifacts, or deployment permissions.
- Opening ports, changing routing, security groups, firewalls, or public access configurations.
- Migrating data to new systems or changing where data is stored and shared.

Metrics that help track management quality include the percentage of assets with owners, the percentage of recently verified assets, the number of unapproved public endpoints, the number of unnecessary privileged permissions, the number of resources of unknown origin, and the time to remediate a high-risk exposure. Metrics must be interpreted in context: a decrease in endpoint count does not automatically prove risk has decreased if the remaining endpoints hold broader permissions or access more sensitive data.

When a change is detected, the responsible team must determine whether the change is valid, who the owner is, which trust boundaries are affected, and whether tests or controls need updating. The attack surface map should reflect the current verifiable state while recording timestamps and data sources.

## 10. Common Mistakes

- **Inventorying only public assets:** overlooking internal accounts, cloud permissions, pipelines, workload identities, and partner integrations.
- **Merely counting ports or vulnerabilities:** failing to show who can access them, which data is affected, and the paths to critical assets.
- **Assuming "internal" means safe:** internal networks or authenticated accounts can still be compromised; permissions must be bounded and verified.
- **Failing to assign owners:** findings linger because no team is accountable for remediation.
- **Ignoring temporary resources:** test environments, clones, legacy endpoints, and auto-provisioned resources can be forgotten after work concludes.
- **Failing to track changes:** catalogs quickly become stale when architecture, configuration, or integrations change.
- **Testing out of scope:** unapproved or unbounded verification activities can cause outages and introduce new risks.

## 11. Self-Check Questions

Before moving on to more detailed topics, try answering:

1. Why is an API with no known vulnerabilities still part of the attack surface?
2. What access path does a service account with read permissions on production data create, even if that service is not exposed on the Internet?
3. When a new webhook is added, what information needs to be updated in the attack surface map?
4. Why does an asset list need an owner and a last verification timestamp?

If you can answer these, you have grasped the core idea: the attack surface is the actual scope of interaction of a system, formed by assets, interfaces, identities, data flows, and trust boundaries. Effective management begins with a verifiable inventory, continues with assessing access paths and prioritizing by impact, and is sustained through continuous hardening and change tracking.
