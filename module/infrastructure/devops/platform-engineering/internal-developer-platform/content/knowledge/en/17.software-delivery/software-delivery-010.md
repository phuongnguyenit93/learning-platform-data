# Separating Production Environment Mutation Permissions from Platform UI Administration

A Developer Experience team wants to update the logo, navigation menu, home page, and help docs of the Internal Developer Platform (IDP). At the same time, the operations team needs permissions to update images, configurations, and traffic for <code>booking-api</code> in production. If the portal defines only one blanket role named <code>Platform Admin</code>, UI editors could accidentally or maliciously gain permission to deploy to production—while production operators might receive permissions to alter portal extensions, help guides, or control menus they have no reason to manage.

These are two distinct permission domains:

- **Platform UI administration (portal UX administration):** modifying how the IDP renders, navigation, help content, branding, catalog presentation, or configurable UI elements.
- **Production environment mutation:** modifying workloads, artifacts, runtime configs, traffic, identities, networking, secrets, data resources, or policies active in production.

Both permission sets may exist inside the same organization—and certain individuals may hold both roles under governance—yet **neither should implicitly grant the other**. Someone authorized to style the UI should not thereby deploy services; someone authorized to deploy services should not automatically edit portal extensions, help content, or navigation menus.

In an **Internal Developer Platform**, separating these domains is foundational to least privilege and separation of duties. The portal provides a convenient entry point, yet real authorization must be verified and enforced at authoritative backends. Hiding buttons, rearranging menus, or customizing screens is never a security boundary.

This lesson belongs to the **Software Delivery** chapter of the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module. The module designs an IDP as **an internal product** helping developers self-create services, provision resources, and deploy along standard paths—integrating service catalogs, templates, self-service APIs, guardrails, platform operations, and developer experience measurement. This lesson focuses on **separating production mutation permissions from platform UI administration**, spanning role models, identities, API authorization, change workflows, audits, and testing.

The <code>idp.example/v1</code> roles, resources, APIs, and policies below are illustrative architectural examples, not default configs of any specific product.

> **Principle:** Portal UX administration and production mutation must maintain **separate permissions, identities, approval paths, audits, and enforcement boundaries**. Deployment backends must verify callers and targets independently—never trusting that the frontend hid a button or displayed a warning.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish portal UX configuration permissions from production workload/environment mutation permissions.
2. Identify assets, threat boundaries, and security impacts across both domains.
3. Design roles/permissions scoped by action, resource, tenant, environment, and context.
4. Separate human identities, portal integration identities, CI identities, and production execution identities.
5. Explain why frontend visibility and menu gating never replace backend authorization.
6. Design API audiences/scopes and server-side authorization for portal configuration versus production mutation.
7. Govern portal templates, forms, plugins, scripts, themes, and content to prevent privilege escalation.
8. Apply separation of duties across UX publishing, production approvals, and production execution.
9. Integrate GitOps/Deployment APIs without sharing one broad credential across all actions.
10. Protect secrets, environment references, audit logs, and multi-tenant boundaries.
11. Design delegated administration, emergency access, revocation, and periodic access reviews.
12. Test bypass paths including direct API calls, stale sessions, service accounts, and UI extensions.
13. Measure authorization quality, access friction, and self-service experience.

## 2. Two Permission Domains: UI Administration and Production Mutation

### 2.1. What Is Portal UX Administration?

Portal UX covers elements shaping how users interact with the IDP:

- Logos, colors, typography, and design-system themes within permitted bounds.
- Menus, navigation, landing pages, and content groupings.
- Ordering and presentation of service catalogs and templates.
- Descriptions, help text, doc links, and onboarding guidance.
- Form layouts, labels, hints, and validation copy.
- Dashboard layouts, widget arrangements, and saved views.
- Presentation-only feature flags.
- Platform-approved and reviewed plugins/extensions.
- Portal content versions and UI releases.

Some UX edits indirectly influence user decisions—for instance, hiding warnings or renaming buttons. UX changes therefore still warrant appropriate review, yet **editing UX never grants permission to execute the actions UX describes**.

### 2.2. What Is Production Environment Mutation?

Production mutation alters live workloads or infrastructure in production, such as:

- Deploying, rolling back, restarting, scaling, or swapping image digests.
- Updating runtime configurations, environment variables, or production-impacting feature flags.
- Changing workload identities, IAM permissions, or service accounts.
- Changing network policies, ingress, firewalls, DNS, or routing.
- Changing secret bindings, certificates, or credential references.
- Changing database schemas, storage, queues, caches, or resource bindings.
- Changing autoscaling, quotas, placement, or runtime policies.
- Modifying production deployment desired state.
- Altering release policies or admission controls governing deploys.

Some actions appear UI-like yet alter live runtime behavior. A feature flag toggle in an internal portal that alters production application behavior is a production mutation requiring corresponding authorization.

### 2.3. Actions That Must Never Be Conflated

| Action | Primary permission domain | Can affect production? |
| --- | --- | --- |
| Change logo/brand colors | Portal UX | Not directly |
| Arrange navigation menus | Portal UX | Not directly |
| Edit guidance text | Portal content | Can influence user behavior; needs review |
| Order service catalog cards | Portal presentation | Not directly |
| Update form labels/hints | Portal UX | Can mislead operators; needs checks |
| Add plugins/scripts | Portal extension governance | Can compromise portal security |
| Publish portal theme | Portal release | Must never implicitly deploy services |
| Deploy new image | Production delivery | Yes |
| Change production secret binding | Production configuration | Yes |
| Change IAM/network policy | Production security/config | Yes |
| Approve production release | Release governance | Decision right, not necessarily execution right |
| Update GitOps desired state | Production desired state | Yes |
| Edit portal help links | Portal content | Grants zero production write access |

### 2.4. Clarifying Scope

Here, "production" refers to **environments running service workloads and infrastructure**. The portal itself has dev/staging/production instances and its own release process. Holding permission to publish the portal to production does not automatically grant permission to modify other services' production workloads.

## 3. Threat Model: One Portal, Multiple Paths to Power

The IDP displays both portal settings and deploy buttons. Without strict domain separation, escalation paths emerge:

~~~mermaid
flowchart TD
    UX["Portal UX editor"] --> UI["Portal frontend"]
    DEV["Developer"] --> UI
    OPS["Production operator"] --> UI
    UI --> API["IDP backend API"]
    API --> CATALOG["Catalog / policy / authorization"]
    API --> GIT["GitOps or Deployment API"]
    GIT --> PROD["Production environment"]
    UX -->|"Improper shared credential"| GIT
    UI -->|"Frontend-only access check"| PROD
    EXT["Unreviewed plugin/script"] --> UI
    EXT -->|"Token or session abuse"| API
~~~

### 3.1. Typical Threats

- **Role coupling:** theme editor role inadvertently carries production deploy scopes.
- **Frontend-only authorization:** UI hides a button while backend APIs still accept the request.
- **Confused deputy:** portal uses an admin credential to perform actions driven by untrusted user inputs.
- **Shared service account:** one token publishes UX bundles and deploys production workloads.
- **Plugin escalation:** an extension reads user sessions/tokens or invokes out-of-scope APIs.
- **Template escalation:** a template author swaps targets/environments or injects privileged fields.
- **Misleading UX:** UI changes hide risk warnings or disguise destructive actions as routine.
- **Stale authorization:** revoked permissions remain honored by long-lived sessions/tokens/caches.
- **Cross-tenant access:** tenant A's editor reads or modifies tenant B's portal config or production targets.
- **Audit gaps:** inability to distinguish who edited UX, who requested a deploy, who approved, and which identity executed.

### 3.2. Assets to Protect

| Asset | Impact if abused |
| --- | --- |
| Portal configuration | Users misled, docs/links hijacked |
| Portal sessions/tokens | Unauthorized API calls as logged-in users |
| Plugin/extension code | Arbitrary code execution in browsers or backends |
| Catalog bindings | Routing deployment requests to wrong targets |
| Production workloads | Availability, integrity, data exposure |
| Secrets/identities | Credential theft and privilege escalation |
| GitOps repositories | Unauthorized desired production state edits |
| Deployment APIs | Unauthorized production mutations |
| Policy/approval records | Guardrail bypasses or forged approvals |
| Audit logs | Loss of forensics and accountability |

### 3.3. Trust Boundaries

At minimum, separate:

1. Browser/frontend vs IDP backend.
2. Portal UX configuration service vs production deployment service.
3. Human principals vs machine/workload principals.
4. Tenant/team boundaries vs target environments.
5. IDP integration vs GitOps/Deployment APIs.
6. Production control planes vs runtime data planes.
7. Authoring content/templates/extensions vs executing code.

A request originating inside the internal portal is never automatically trusted.

## 4. Least Privilege: Scoping Permissions by Action and Resource

Never assign a sweeping role like <code>PlatformAdmin</code> to everyone. Start with concrete actions, then constrain resources and scopes.

### 4.1. Illustrative Permission Namespaces

~~~text
portal.ux.read
portal.ux.edit
portal.ux.publish
portal.content.edit
portal.catalog.presentation.edit
portal.extension.request
portal.extension.approve
portal.extension.publish

production.deployment.view
production.deployment.request
production.deployment.approve
production.deployment.execute
production.deployment.rollback
production.configuration.edit
production.iam.change
production.network.change
production.secret.bind
production.policy.change
production.audit.read
~~~

Keep permission names stable and decoupled from UI labels. Renaming a button from "Publish" to "Apply" must never alter permission semantics.

### 4.2. Action and Scope Must Travel Together

Permission <code>production.deployment.execute</code> must not implicitly cover every service, tenant, and region. Restrict by:

- Component/service.
- Team/tenant.
- Environment class.
- Region/cluster/project.
- Action type.
- Change type.
- Resource criticality.
- Time windows or incident scope.

### 4.3. Combining RBAC and ABAC

- **RBAC:** which role does the user hold?
- **ABAC:** which resource, tenant, environment, criticality, and change type does the request target?
- **Relationship/ownership checks:** is the user an owner/member/approver of that component?
- **Policy constraints:** does the action meet release policies, approvals, and change windows?

RBAC alone tends to grow overly broad; ABAC alone becomes hard to administer without clear role/permission catalogs.

## 5. Role Model: Independent UX Administration and Production Operations

Reference matrix:

| Role | Edit portal UX | Publish portal | Request prod change | Approve prod | Execute prod |
| --- | --- | --- | --- | --- | --- |
| Portal viewer | No | No | Per separate service role | No | No |
| UX editor | Yes | Not by default | Not by default | No | No |
| UX publisher | Review/publish UX | Yes | Not by default | No | No |
| Catalog curator | Scoped catalog metadata/presentation | May publish catalog | Not by default | No | No |
| Service developer | Not by default | No | Per ownership and policy | Not by default | Via approved workflow |
| Production approver | Not by default | No | May review requests | Yes | Not by default |
| Production operator | Not by default | No | May request | Per policy | Yes within scope |
| Security policy owner | Domain-specific policy | Not by default | May review | Security scope | Not by default |
| Platform IAM admin | Manage identity/role bindings | Not by default | No | Not by default | Not by default |
| Break-glass responder | Not by default | No | Emergency scope | Per emergency policy | Temporary, bounded |

Under governance, an individual can hold multiple roles—provided grants are **explicit**, justified, scoped, time-bound, and audited. Never inherit production permissions merely from membership in a "portal maintainers" group.

### 5.1. Separate Roles from Organizational Groups

Belonging to the Platform team does not grant all platform permissions. Organizational membership is an attribute; permissions are explicitly scoped grants. Similarly, Developer Experience members are not limited to UX roles if legitimately assigned other duties, nor granted production access implicitly.

### 5.2. Avoid Default Wildcard Roles

Avoid granting <code>*</code> or global <code>admin</code> across all tenants/resources merely to reduce IAM chores. When emergency super-admin break-glass is needed, isolate it into temporary, tightly audited issuance.

### 5.3. Transparent Permission Inheritance

If <code>UXPublisher</code> inherits <code>UXEditor</code>, verify it never inherits <code>ProductionOperator</code>. Audit and test role graphs regularly to catch group nesting accidentally expanding production privileges.

## 6. Identity Separation: Users, Portal, and Executors

A single deployment crosses multiple principals:

~~~mermaid
sequenceDiagram
    actor User as Human user
    participant UI as Portal UI
    participant API as IDP backend
    participant AUTH as Authorization service
    participant CD as Deployment authority
    participant RUN as Production runtime
    User->>UI: Request production change
    UI->>API: Typed intent + user session
    API->>AUTH: Check user, action, component, target
    AUTH-->>API: Allowed / denied + scope
    API->>CD: Delegated request with correlation
    CD->>CD: Native authorization and admission
    CD->>RUN: Apply approved revision
    RUN-->>CD: Observed status
    CD-->>API: Operation and result
    API-->>UI: Status, audit refs, next actions
~~~

### 6.1. Human Identity

Human principals identify logged-in users, teams, and roles via organization-managed SSO/IdP, enforcing MFA or step-up authentication for sensitive actions per policy.

### 6.2. Portal Service Identity

The portal backend needs access to read catalogs or write UX configuration revisions. Keep those credentials strictly separate from credentials calling production deployment APIs. Never embed admin tokens in browser bundles or client-side configs.

### 6.3. Production Execution Identity

GitOps controllers, CD agents, or deployment services use dedicated workload identities to apply production changes. Those identities hold rights solely for designated targets—never needing access to edit portal themes or menus.

### 6.4. CI Identity

CI build/publish jobs hold scoped registry push rights rather than default production deploy rights. If pipelines include deploy stages, isolate them under distinct identities and policies.

### 6.5. Never Use an "All-in-One" Token

A single token authorized to:
- Edit portal themes.
- Read all tenant catalogs.
- Push artifacts.
- Deploy to production.
- Modify IAM/secrets.
- Alter policies.

creates a catastrophic blast radius upon compromise. Split identities by role and resource with independent rotation and revocation.

## 7. Frontend Authorization Is Not a Security Boundary

The frontend should hide or disable unauthorized actions to keep UX clean—yet the backend must authorize every request independently.

### 7.1. Broken Example: Hiding the Button Only

~~~typescript
// Unsafe pseudocode
if (user.roles.includes("production-operator")) {
  showButton("Deploy production");
}

// Backend endpoint lacks permission enforcement
POST("/api/deploy", request);
~~~

Callers can hit the API directly, tamper with client JavaScript, or replay requests. Visibility rules improve UX; they neither grant nor revoke security rights.

### 7.2. Proper Backend Authorization

~~~typescript
// Illustrative pseudocode
async function requestProductionDeployment(user, request) {
  const component = await catalog.resolveComponent(request.componentRef);
  const target = await catalog.resolveEnvironment(request.environmentRef);

  await authorization.require({
    principal: user.subject,
    action: "production.deployment.request",
    resource: component.id,
    tenant: component.tenant,
    environment: target.id
  });

  await policy.requireReleaseEligibility({
    artifactRef: request.artifactRef,
    targetEnvironment: target.id,
    configurationRevisionRef: request.configurationRevisionRef
  });

  return deploymentService.createOperation(request, user.subject);
}
~~~

The backend resolves canonical resources from the catalog and validates scopes—never trusting <code>tenantId</code>, <code>owner</code>, or <code>isProduction</code> supplied by clients.

### 7.3. Enforce Checks on Every API

- Read APIs: can the user view this component/environment/log?
- UX write APIs: can the user edit this portal configuration scope?
- UX publish APIs: can the user publish this version?
- Deployment request APIs: can the user request this action on this target?
- Approval APIs: does the actor satisfy role, SoD, and subject scope?
- Execution APIs: is the backend identity allowed to apply to this target?
- Audit APIs: is the user permitted to read sensitive records?

### 7.4. UI Permission Caching

Frontends can cache permissions to build menus, yet backends recheck every request. When roles are revoked, expire sessions/tokens or propagate revocations within published SLAs.

## 8. API Audiences and Scopes: Never Share Access Tokens Arbitrarily

Access tokens should be minted for explicit audiences and tightly bounded scopes:

~~~text
Audience: idp-portal-config-api
Scopes:
  portal.ux.read
  portal.ux.edit
  portal.ux.publish

Audience: idp-deployment-api
Scopes:
  production.deployment.view
  production.deployment.request

Audience: release-approval-api
Scopes:
  production.deployment.approve

Audience: production-executor
Scopes:
  runtime.resource.apply:booking-api:production
~~~

Illustrative model; concrete audience/scope names depend on identity providers and API gateways.

### 8.1. Token Audience Validation

Tokens issued for the portal config API must be rejected by the deployment API. Every API validates issuer, audience, expiry, subject, scopes, and claims per contract.

### 8.2. Token Exchange and Delegation

When the portal backend calls the deployment API on a user's behalf, use scoped delegation that:
- Preserves the original human actor for audits.
- Constrains target and action scope.
- Carries a short lifetime.
- Prevents the portal backend from escalating user permissions.
- Keeps native backends verifying machine principals and user/delegation context per design.

### 8.3. Never Embed Tokens in Portal Configuration

Themes, JSON configs, HTML snippets, and plugin manifests must never store bearer tokens or client secrets—browsers and UX editors can read them.

### 8.4. CSRF, XSS, and Session Security

Both portal config and deployment APIs require cookie/session hardening, CSRF protection (for cookie auth), XSS prevention, content sanitization, and strict origin policies. Because XSS can hijack active sessions, scripts and extensions must undergo strict publication governance.

## 9. Governing UX: Who Edits vs Who Publishes?

Not all UX edits carry equal risk.

| UX change type | Risk | Recommended controls |
| --- | --- | --- |
| Logo/colors/theme tokens | Lower | Preview, design review |
| Menus/navigation | Medium | Link checks, access labels, rollback |
| Help text/onboarding | Medium | Content owner review, version history |
| Form labels/defaults | Potentially high | Semantic validation, preview, usability/security review |
| Catalog presentation | Medium | Disallow altering ownership/target bindings |
| Widget layouts | Medium | Permission-aware data queries |
| HTML/Markdown content | Depends on renderer | Sanitization, CSP, restricted components |
| Custom JavaScript | High | Avoid, or enforce extension sandboxing/approvals |
| Backend plugins/integrations | High | Code review, signing, scopes, CI/CD pipeline |
| Permission labels/role mappings | Very high | IAM governance, independent approval |
| Action routing/API targets | Very high | Platform/security review; backend binding validation |

### 9.1. UX Editor vs UX Publisher

You can separate:
- UX editors creating drafts.
- UX reviewers checking semantics, accessibility, and security.
- UX publishers releasing approved versions.
- Portal runtimes loading only signed/approved UX bundles.

Publishing UX never grants permission to publish production application workloads.

### 9.2. Content Can Alter User Behavior

A misleading label saying "Skip checks" or linking to the wrong environment can trick operators into dangerous actions. Content reviews must inspect labels, warnings, destructive confirmation copy, and environment indicators.

### 9.3. UX Preview and Release Lifecycle

Maintain preview environments, versioned drafts, approvals, staged rollouts, and rollbacks for portal UX. Portal production has its own release pipeline—completely separate from application workload deployment permissions.

## 10. Templates and Forms: Prevent UI Editors from Changing Backend Permissions

IDP templates scaffold repositories, service metadata, and deployment configs. Without schema governance, a template editor might alter fields/options to hijack targets or resources.

### 10.1. Separate Presentation Schemas from Privileged Fields

~~~yaml
apiVersion: idp.example/v1
kind: PortalFormDefinition
metadata:
  id: deploy-service-form-v3
spec:
  presentation:
    title: "Deploy service"
    description: "Select a verified artifact and authorized environment."
    fields:
      - name: artifactRef
        label: "Artifact"
        widget: artifact-picker
      - name: environmentRef
        label: "Environment"
        widget: authorized-environment-picker
      - name: reason
        label: "Change reason"
        widget: text-area
  allowedActions:
    - production.deployment.request
  serverSchemaRef: schema:org-rental/deployment-intent-v4
status:
  phase: Published
~~~

Forms define UI layout and permitted schemas; backends still resolve and authorize every ref. Never let form authors add <code>clusterAdminToken</code>, <code>rawKubeconfig</code>, or <code>skipPolicy=true</code>.

### 10.2. Defaults Are Not Authorization

Forms may default environment=staging for convenience. Never use hidden defaults like <code>production</code> or tenant IDs to imply access; backends authorize targets on every request.

### 10.3. Template Versioning

New templates can emit altered production configs. Require:
- Template versioning.
- Schema validation.
- Security/policy checks.
- Preview diffs.
- Owners/reviewers.
- Migration notes.
- Rollbacks/version pinning.
- Automated tests on generated outputs.

### 10.4. Catalog Curators Cannot Arbitrarily Alter Deployment Bindings

Ordering service cards is UX presentation; editing component owners, GitOps repos, production targets, or deployment backends is a platform control-plane change requiring separate governance rights.

## 11. Plugins and Extensions: Bounding Execution Privileges

Extensions extend portal capabilities, yet can execute code, read data, and invoke APIs.

### 11.1. Extension Classification

| Extension type | Capability | Required controls |
| --- | --- | --- |
| Static content/widget schema | Displays authorized data | Schema validation, data permissions |
| Sandboxed frontend widget | Browser-sandboxed code | CSP, isolated origins, restricted messaging |
| Trusted frontend module | Runs inside portal origin | Code review, signing, scopes, release controls |
| Backend integration | Calls internal systems | Workload identity, API scopes, secret vault |
| Deployment action plugin | Triggers production changes | Native authz, approvals, audits, capability contract |

### 11.2. Never Run Arbitrary Scripts from UX Editors

If UX editors can paste arbitrary JavaScript into production portals, a UI-only editor can steal user sessions or call APIs as logged-in operators. Favor declarative widgets; when code extensions are needed, route them through dedicated review, signing, and sandboxing pipelines.

### 11.3. Extensions Never Grant Users New Permissions

A plugin holding API integration capabilities does not authorize every viewer of its widget to execute all supported actions. Backends must verify the human actor and target; extension manifests declare minimum scopes and owners.

### 11.4. Extension Releases Differ from Workload Releases

Publishing a portal extension updates portal runtime. Deploying <code>booking-api</code> updates production workloads. Keep pipelines, identities, approvals, and rollback scopes separate.

## 12. Production Changes: Separate Workflows, Separate Permissions

Production mutations follow a dedicated contract:

~~~mermaid
flowchart TD
    USER["Authorized service owner / operator"] --> REQUEST["Typed production change request"]
    REQUEST --> AUTH["Backend authorization: actor + target + action"]
    AUTH --> POLICY["Artifact/config/environment policy"]
    POLICY --> APPROVAL{"Approval required?"}
    APPROVAL -->|"Yes"| APPROVER["Independent authorized approver"]
    APPROVAL -->|"No"| ADMIT["Native deployment admission"]
    APPROVER --> RECHECK["Revalidate scope and policy"]
    RECHECK --> ADMIT
    ADMIT --> EXEC["GitOps / Deployment API execution identity"]
    EXEC --> PROD["Production environment"]
    PROD --> OBS["Observed revision + health"]
    OBS --> AUDIT["Audit and operation record"]
~~~

### 12.1. Granular Production Permissions

Avoid granting blanket <code>production.admin</code> when actions can be split:
- Deploy artifact.
- Roll back deployment.
- Edit runtime config.
- Scale workload.
- Edit network/ingress.
- Bind secrets.
- Edit IAM.
- Restore data.
- Edit release policies.

A service owner may request deployments without gaining rights to alter IAM or secret policies.

### 12.2. Separate Requester, Approver, and Executor

- **Requester:** submits intent and justification.
- **Approver:** accepts risk/change per policy.
- **Executor:** machine identity applying via CD/GitOps.
- **Observer:** authoritative status source.
- **Auditor:** scoped history reader.

No single person needs all permissions at once.

### 12.3. Production Mutations Must Never Travel Through UX Publish Paths

UX publishing ships portal configs/bundles only. Production deploys travel exclusively through release/deployment APIs or GitOps authorities. Even when UI allows configuring button actions, backend action bindings must reference registered platform capabilities enforced by the authorization server.

## 13. Authorization Decisions: Actor + Action + Resource + Context

Authorization checks must go beyond asking "does the user have role <code>Operator</code>?"

~~~text
ALLOW only if:
  principal is authenticated
  AND action is explicitly granted
  AND component belongs to an allowed tenant/scope
  AND target environment is authorized
  AND requested operation is permitted for this service class
  AND required policy/approval conditions are satisfied
  AND delegation/service identity is valid
  AND request context is current
~~~

### 13.1. Context Attributes

- Tenant/team/component ownership.
- Environment class and region.
- Service criticality/data classification.
- Action/change type.
- Artifact/config revisions.
- Change window/incident context.
- Authentication strength/MFA.
- Device/session risk per policy.
- Approval state and SoD.
- Backend binding/capabilities.

### 13.2. Reject Self-Asserted Claims

Clients must never influence decisions by sending <code>isOwner=true</code>, <code>environmentClass=staging</code>, or <code>approvalGranted=true</code>. Backends resolve metadata directly from catalog/identity/policy authorities.

### 13.3. Deny by Default

If targets fail to resolve, tenant mappings look ambiguous, roles expired, or hard-gate policies are unreachable, deny without fallback access. Return actionable reasons without leaking other tenants' sensitive metadata.

## 14. Example Policy Separating UX and Production

~~~yaml
apiVersion: idp.example/v1
kind: AuthorizationPolicy
metadata:
  name: portal-and-production-separation
spec:
  roles:
    PortalUXEditor:
      permissions:
        - portal.ux.read
        - portal.ux.edit
        - portal.content.edit
      denyByDefault:
        - production.deployment.execute
        - production.configuration.edit
        - production.iam.change
        - production.secret.bind
    PortalUXPublisher:
      permissions:
        - portal.ux.read
        - portal.ux.publish
      constraints:
        requireReviewedVersion: true
    ServiceDeveloper:
      permissions:
        - production.deployment.view
        - production.deployment.request
      constraints:
        requireComponentOwnership: true
        requireReleaseEligibility: true
    ProductionApprover:
      permissions:
        - production.deployment.approve
      constraints:
        requesterMustDiffer: true
        requireExactSubject: true
    ProductionOperator:
      permissions:
        - production.deployment.execute
        - production.deployment.rollback
      constraints:
        requireApprovedOperation: true
        environmentScope: assigned
  separationOfDuties:
    uxPublishDoesNotGrantProductionWrite: true
    productionExecuteDoesNotGrantUxPublish: true
~~~

Illustrative policy sketch, not an engine-ready schema. Validate role inheritance, group mappings, API gateways, and backend resource authorization alike.

### 14.1. Explicit Deny vs Permission Absence

Explicit denies can block UX roles from receiving production mutations even if another group accidentally assigns broad access. Policy engines must define clear allow/deny precedence and composition rules.

### 14.2. Role Separation Fails If Machine Identities Are Shared

If both the UX publishing backend and production deployment adapter share one service account, user-level separation collapses at the machine layer. Separate credentials and API audiences as outlined below.

## 15. GitOps and Deployment APIs: Keeping Production Authority Independent

### 15.1. GitOps

When GitOps manages production desired state:
- UX editors hold zero write access to protected deployment repositories.
- UX publishers write only to portal config stores/bundle registries.
- Deployment request services open changes using identities scoped to exact repos/paths.
- Branch protections, CODEOWNERS, and required checks enforce production governance.
- GitOps controllers run with dedicated runtime execution identities.
- Direct cluster patching is disallowed as a substitute path.

### 15.2. Deployment APIs

When a deployment service manages production:
- UX configuration APIs and deployment APIs declare separate token audiences.
- Portal backends never use UX tokens to invoke deployment APIs.
- User delegations preserve original actors and narrow scopes.
- Deployment services enforce authorization, policies, and approvals independently.
- Executors/agents apply strictly to authorized targets.
- Status APIs filter outputs by visibility policy.

### 15.3. Hybrid Models

The IDP can front multiple backends with one self-service UI while preserving **one deployment authority per component–environment**. UX editors adjust presentation only—never rebinding staging to production or swapping backend authorities.

## 16. Multi-Tenancy and Delegated Administration

In multi-team IDPs, portal UX and production resources may have different tenant scopes.

| Scope | Administration example | Boundaries |
| --- | --- | --- |
| Global portal UX | Branding, navigation, shared docs | Never implies global production admin |
| Tenant portal UX | Tenant landing pages/catalog presentation | Cannot read/edit other tenants |
| Team content | Team help text/catalog descriptions | Cannot change owners/bindings without permission |
| Component operations | Deploy owned components | Cannot impact out-of-scope services |
| Environment operations | Staging/prod in assigned regions | Not automatically all regions |
| Global production policy | Baseline guardrails | Separate governance, strict review |
| Tenant IAM | Team membership/role bindings in tenant | Cannot self-grant global roles |

### 16.1. Delegated UX Administration

Tenant admins can customize their tenant's landing page or catalog views, yet must never:
- Read secrets/configs of other tenants.
- Alter deployment targets/backend bindings.
- Grant themselves production permissions.
- Publish unreviewed executable extensions into the global portal.
- Hide warnings or disable global governance controls.

### 16.2. Delegated Production Administration

Service owners can request deployments or manage rollouts for their team's components, without gaining rights to alter global portal themes, global navigation, or the extension registry.

### 16.3. Never Use Browser-Supplied Tenant IDs as Security Boundaries

Backends must derive tenants from verified principal/resource bindings and enforce access. A URL segment like <code>/tenant-a/</code> or dropdown selection never proves authorization.

## 17. Secrets and Sensitive Data in the Portal

Portal UX editors may see config metadata; production operators manage secret references; **nobody should receive plaintext secrets unless strictly required**.

### 17.1. Secret References

UIs may display:
- Secret logical names/refs.
- Owning teams.
- Environment/namespace scopes.
- Version/status/rotation metadata within permissions.
- Links to the secret manager.

Never expose secret values in forms, theme configs, plugin props, audits, or browser storage.

### 17.2. Never Treat UX Settings as a Secret Store

Fields like "API key" or "integration token" in portal settings must reside in a secret manager or backend credential vault—never inside JSON themes, CMS entries, frontend localStorage, or repositories writable by UX editors.

### 17.3. Masking Is Not Authorization

Masking secrets with <code>••••</code> in the UI fails if the API still ships plaintext to the browser. Backends must never return secret bytes to unauthorized principals.

### 17.4. Audits and Privacy

Logs should record secret references and action metadata, never raw values. Minimize user/tenant data inside portal analytics and enforce retention/access policies across audits and diagnostics.

## 18. Portal Configuration Releases vs Production Workload Releases

Portal UX follows its own release lifecycle, for example:

~~~mermaid
flowchart LR
    EDIT["UX draft"] --> REVIEW["Content / design / security review"]
    REVIEW --> BUILD["Build or package UX bundle"]
    BUILD --> PREVIEW["Portal preview/staging"]
    PREVIEW --> APPROVE["UX release approval"]
    APPROVE --> PUBLISH["Publish portal UX version"]
    PUBLISH --> OBS["Portal health/rollback"]
~~~

### 18.1. UX Releases Must Not Use Production Service Deployment Identities

A UX publisher releases themes, menus, and content into the portal using an identity restricted to the portal configuration store/bundle registry—holding zero access to mutate <code>booking-api</code> production deployments.

### 18.2. Portal Production Still Needs Guardrails

Publishing UX to a production portal impacts all developers, so enforce:
- Reviews and previews.
- Accessibility and security checks.
- Versioned releases.
- Canary/tenant rollouts where helpful.
- Health monitoring and rollbacks.
- Clear audits and owners.

None of this grants UX publishers authority over application production workloads.

### 18.3. UX Rollback Is Independent of Application Rollback

Rolling portal UX back to theme v12 does not revert service artifact D1. Revision stores, operations, and approval scopes stay completely separate.

### 18.4. Never Hide Critical Controls

UX designs must preserve visibility of environment badges, risk warnings, approval states, and destructive action confirmations. Content edits that obscure guardrails require security review due to social-engineering risks.

## 19. Approvals and Separation of Duties

Depending on risk, enforce:

- UX editor differs from UX publisher for changes touching scripts or action labels.
- UX publisher differs from security reviewer for code extensions.
- Production requester differs from production approver.
- Production approvers cannot alter policies to self-justify requests.
- IAM administrators cannot grant themselves production roles without review.
- Break-glass operators undergo mandatory post-incident review.

### 19.1. Do Not Demand Two-Person Review for Everything

Updating a logo in a draft may need only design review; modifying scripts with session access or permission mappings needs high scrutiny. Staging deploys can be self-service; production IAM/network edits need explicit approvals. Calibrate SoD by risk and blast radius.

### 19.2. Approvals Bind to Versions/Subjects

UX approvals bind to portal config versions or extension digests. Production approvals bind to application artifacts, configs, targets, and changes. Never reuse a "portal release approved" sign-off to authorize workload deployments.

### 19.3. Revalidation

If a UX bundle changes after review, re-review the delta. If deployment digest/config/target changes post-approval, re-evaluate—never apply stale approvals to mutated payloads.

## 20. Auditing: Separating Who Edited UX from Who Mutated Production

Audit events should record:
- Actor principal and active role/scope at action time.
- Action and target resource ID.
- Tenant/component/environment.
- Before/after revision refs or diff hashes.
- Approval/policy decision refs.
- Integration/execution identity.
- Native operation ID.
- Timestamps and request/correlation IDs.
- Outcome and reason.
- Source IP/session/device context per policy/privacy rules.

### 20.1. UX Change Audit

~~~json
{
  "eventType": "PortalUXPublished",
  "actor": "user:org-rental/ux-editor-4",
  "action": "portal.ux.publish",
  "resource": "portal-config:global/navigation-v18",
  "revision": "portal-ux-revision-18",
  "reviewRef": "ux-review:org-rental/review-18",
  "publishedAt": "2026-12-01T10:00:00Z",
  "requestId": "req-ux-18"
}
~~~

### 20.2. Production Change Audit

~~~json
{
  "eventType": "ProductionDeploymentDispatched",
  "actor": "user:org-rental/service-owner-2",
  "action": "production.deployment.request",
  "componentRef": "component:org-rental/booking-api",
  "environmentRef": "environment:org-rental/production",
  "artifactDigest": "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "configurationRevisionRef": "config-revision:org-rental/booking-prod-19",
  "approvalRef": "approval:org-rental/change-42",
  "executionPrincipal": "workload:org-rental/prod-deployment-adapter",
  "nativeOperationRef": "deployment-operation:org-rental/op-42",
  "requestId": "req-deploy-42"
}
~~~

### 20.3. Audit Tamper Resistance

UX editors cannot delete production audits; production operators cannot alter UX history to mask changes. Audit stores require separate write principals, retention/integrity protections, and role-scoped read permissions.

### 20.4. Audit Read Access Is Also Sensitive

Audits can expose repo names, vulnerability findings, topologies, and user IDs. Enforce read/export permissions and redaction rather than letting every portal admin browse all production audits.

## 21. Revocation, Access Reviews, and Temporary Grants

Permissions need a complete lifecycle:

1. Provision per verified role/team/tenant.
2. Bind explicit scope and expiration if temporary.
3. Re-evaluate when teams, owners, or roles change.
4. Revoke when users depart teams or complete tasks.
5. Invalidate sessions/tokens/caches per policy.
6. Run periodic access reviews.
7. Audit active usage and prune unused grants.

### 21.1. Domain-Scoped Access Reviews

UX owners review portal editors/publishers/extensions. Production owners review deploy/approve/execute/rollback grants. IAM governance reviews global roles and delegated admins. Never let one group exclusively self-certify all its own permissions.

### 21.2. Just-in-Time Access

Production operators can receive temporary incident/change elevation:
- Request cites reason/incident.
- Approved by designated authority.
- Narrow scope and short TTL.
- Step-up authentication if required.
- Auto-expiry/revocation.
- Full action auditing.

Temporary UX publishing grants similarly bind scope/versions without bundling production writes.

### 21.3. Stale Sessions

If a user loses production roles while keeping a browser tab open, backends must reject requests via token/session revocation or short-lived credentials. Previously loaded frontend menus must never retain execution rights.

## 22. Emergency Access and Break-Glass

Break-glass must never be a standing role handed to every portal admin.

### 22.1. Break-Glass Requirements

- Mandatory incident/change reference.
- Strong actor authentication.
- Explicit target/action scope.
- Short duration.
- Approver/incident commander sign-off per policy.
- Temporary credentials/permissions.
- Immutable auditing.
- Immediate notifications and mandatory post-review.
- Automatic revocation on expiry.

### 22.2. Never Grant Cross-Domain Emergency Access

A portal UX outage never justifies granting production workload admin. A production outage never justifies letting operators push unreviewed global portal scripts. If an incident affects both domains, issue two separate grants with separate authorities and audits.

### 22.3. When the Identity Provider Has an Outage

Maintain an authn/authz recovery plan without falling back to a shared static admin token embedded in portal config. Emergency identities belong outside browsers with tight custody, rotation, and auditing.

## 23. API Design: Separating Endpoints, Schemas, and Permission Domains

Illustrative API surface:

~~~http
GET  /api/v1/portal/config
POST /api/v1/portal/config/drafts
POST /api/v1/portal/config/{revision}:publish
GET  /api/v1/portal/extensions
POST /api/v1/portal/extensions/{extensionId}:request-review

GET  /api/v1/components/{componentId}/deployments
POST /api/v1/deployment-requests
POST /api/v1/deployment-requests/{requestId}:approve
POST /api/v1/deployment-requests/{requestId}:dispatch

GET  /api/v1/audit/portal
GET  /api/v1/audit/production
~~~

### 23.1. API Domains

- Portal config service writes only portal UX/content resources.
- Extension registry manages manifests, reviews, and signatures.
- Catalog service manages ownership and bindings.
- Deployment API accepts typed production intents.
- Approval service manages authorized decisions.
- Audit service ingests trusted events.
- Identity/authorization service evaluates principal/action/resource.

Even when deployed inside one backend binary, **permission boundaries and data contracts remain strictly separated**.

### 23.2. Schema Validation

Portal config endpoints must reject arbitrary deployment fields; deployment endpoints must reject arbitrary HTML/JS. If any object holds both UX and deployment metadata, enforce field-level ownership and distinct update APIs.

### 23.3. Idempotency and Concurrency

Both UX publishing and production deploys need versions/ETags/idempotency with separate keys and operations. Retrying a UX publish never triggers a deployment; retrying a deployment never publishes portal config.

## 24. Portal Button/Action Bindings Are Not Capability Grants

A UX editor can place a "Deploy production" button on a dashboard—yet that creates only a visual control. The backend must:
- Verify the action ID belongs to the capability allowlist.
- Check caller permissions.
- Resolve component/environment from the catalog.
- Verify release eligibility/approvals.
- Dispatch via the production authority.
- Audit actor, operation, and outcome.

Never let editors supply arbitrary URLs or JavaScript fetch calls targeting admin endpoints. Buttons are neither tokens, roles, nor capability grants.

### 24.1. Typed Action Registry

~~~yaml
apiVersion: idp.example/v1
kind: PortalActionDefinition
metadata:
  id: request-production-deployment
spec:
  display:
    label: "Request production deployment"
    confirmation: "Request deployment of the verified artifact to production?"
  capabilityRef: capability:org-rental/production-deployment-request
  inputSchemaRef: schema:org-rental/deployment-intent-v4
  authorizationPolicyRef: policy:org-rental/deployment-request-v5
  executionBackendRef: deployment-backend:org-rental/production
status:
  phase: Approved
~~~

Editors can select registered actions and adjust presentation within limits—never minting new backend capabilities or expanding scopes.

### 24.2. Confirmation Modals Are Not Authorization

An "Are you sure?" modal does not substitute for approval; approvals come from authorities and policies. Confirmations reduce accidental clicks while backends still enforce permissions.

### 24.3. Keep UI Copy Honest

If clicking "Deploy now" actually only opens a pending approval request, label it "Request deployment" and show pending status. UX must never imply an action the user or backend cannot complete.

## 25. Governing Permission and Policy Changes

Modifying role mappings or authorization policies can grant production access without deploying code—making it a high-risk control-plane mutation.

### 25.1. Dedicated Policy Administration

- Policy author proposes change.
- Independent reviewer assesses impact.
- Test suite runs positive/negative fixtures.
- Security/IAM owner approves.
- Policy version publishes through controlled release.
- Monitor allow/deny metrics.
- Maintain a governed policy rollback path.
- Audit every grant, revocation, and decision.

### 25.2. Never Let UX Publishers Edit Role Mappings

A "Manage portal users" screen may display team memberships, yet altering <code>ProductionOperator</code> roles must flow through dedicated IAM governance workflows. UX editors cannot assign roles to themselves.

### 25.3. Handle Policy Rollbacks Carefully

Reverting an authorization policy to an older version can accidentally restore revoked permissions. Never reuse portal theme rollback flows for IAM policies; require diffs, impact analysis, security approval, and live identity checks.

## 26. Onboarding a UX Editor vs a Production Operator

### 26.1. UX Editor

1. Verify identity and Developer Experience/tenant team membership.
2. Grant <code>portal.ux.read/edit</code> within portal scope.
3. Allow editing drafts without default publish rights.
4. Use preview environments.
5. Require review on content/action labels/extensions per risk.
6. Publish via UX publisher identity.
7. Monitor portal version/health and roll back if needed.
8. Run periodic access reviews.

### 26.2. Production Operator

1. Verify service ownership and operational accountability.
2. Grant scoped read access to production status/logs.
3. Grant component/environment-scoped deploy/rollback request rights.
4. Keep production approvals under separate roles/authorities.
5. Execute via GitOps/CD machine identities.
6. Require dedicated permissions for IAM/network/secret/data mutations.
7. Audit native operations and runtime outcomes.
8. Expire/revoke grants when duties end.

### 26.3. Never Grant Permissions "Just in Case"

Do not give UX editors production access "in case they need it"; do not give production operators UX publish rights "so they can tweak menus quickly." If someone genuinely needs both, issue two explicit independent grants and evaluate SoD.

## 27. Runbooks: When Permission Domains Leak Into Each Other

### 27.1. UX Editor Sees a Production Deploy Button

1. Determine whether UI rendered it via feature flags, role mappings, or the action registry.
2. Test whether the backend actually authorizes the request.
3. Fix UI presentation if misdisplayed; revoke/fix IAM immediately if the backend permitted it.
4. Audit whether the action was ever invoked.
5. Add regression tests for UX editor roles against production endpoints.

### 27.2. UX Editor Successfully Calls a Production Deployment API Directly

1. Inspect token issuer, audience, scopes, and principal.
2. Identify shared credentials, confused deputy flaws, or authorization bugs.
3. Revoke affected tokens/credentials immediately.
4. Enforce API blocks at the backend—not just hiding UI controls.
5. Inspect native deployments/audits to gauge blast radius.
6. Rotate credentials and review role inheritance.
7. Add direct-API negative tests.

### 27.3. Production Operator Can Publish Arbitrary Portal Scripts

1. Scope affected portal extensions and script execution contexts.
2. Temporarily pause code-extension publishing if needed.
3. Inspect CSP, sandboxes, token exposure, and audits.
4. Separate UX publisher roles from production operations.
5. Route extensions through review/signing pipelines.
6. Inspect active browser sessions and revoke compromised tokens.

### 27.4. Portal UX Release Hides Risk Warnings

1. Identify the UX revision and diff.
2. Assess recent user actions potentially influenced.
3. Roll back the portal UX version or ship a fix.
4. Confirm backend policies still held enforcement.
5. Review content/approval workflows and add warning visibility tests.
6. File an incident if production actions were impacted.

### 27.5. User Lost Role Yet Still Calls APIs Successfully

1. Verify group/role removal and token/session lifetimes.
2. Query live backend authorization decisions.
3. Revoke sessions/tokens or force re-authentication per policy.
4. Check role sync/cache invalidation lag.
5. Audit actions executed after revocation timestamp.
6. Add revocation latency tests and audits.

## 28. Authorization and Separation-of-Duties Test Suite

| Test case | Expected outcome |
| --- | --- |
| UX editor edits theme draft | Allowed within portal scope |
| UX editor publishes without publish role | Denied |
| UX editor calls deployment API directly | Denied |
| UX editor edits menu and target env in one payload | Only UX fields accepted; target edit rejected |
| UX publisher publishes portal bundle | Allowed per review/version |
| UX publisher deploys production workload | Denied without separate grant |
| Production operator deploys assigned service | Requested/executed per policy |
| Production operator publishes arbitrary portal script | Denied without UX extension grant |
| Production approver self-approves when SoD forbids | Denied |
| UX role added to group holding wildcard permissions | Explicit deny/role conflict caught |
| Portal config token presented to deployment API | Rejected |
| Expired/revoked token | Rejected |
| Shared UX token calls production endpoint | Rejected |
| Browser client sends <code>isProductionOperator=true</code> | Ignored/rejected |
| Tenant A UX editor reads tenant B config | Denied |
| Tenant A editor alters tenant B deployment binding | Denied |
| Portal action points to arbitrary URL | Rejected |
| Portal action points to registered capability | Backend still authorizes actor/target |
| UX config contains secrets/tokens | Rejected or blocked by secret scanner |
| Plugin attempts reading tokens/sessions | Sandbox/CSP/permission test fails |
| Template editor injects privileged field | Schema validation rejects |
| Catalog curator alters owner/deployment backend | Requires governance permission |
| Custom theme hides UX warnings | Content/security regression test fails |
| Direct production API call bypassing portal | Native backend authz denies |
| GitOps bot credential used for UX publish | Audience/scope rejected |
| UX publisher credential used for production executor | Audience/scope rejected |
| Role revoked mid-active session | Backend denies within revocation SLA |
| UX break-glass grant used for production | Denied; separate domain grants enforced |
| Production break-glass expires | Permissions revoked |
| Audit of UX publish vs production deploy | Actor/action/domain/native identity kept distinct |
| UI hides deploy button | Backend authorization unaffected |
| Policy admin modifies production role mapping | Requires independent approval/audit |

### 28.1. Properties to Preserve

- **Permission separation:** UX permissions never imply production mutation.
- **Backend enforcement:** direct API calls undergo identical checks to UI calls.
- **Identity isolation:** UX, CI, release, CD, and runtime identities stay separate.
- **Audience isolation:** tokens for one API domain fail at another.
- **Scope correctness:** tenant/component/environment/action resolve server-side.
- **No confused deputy:** the portal never wields broad privileges on unauthorized inputs.
- **Extension containment:** UX code lacks arbitrary access.
- **SoD:** requester/approver/policy owner follow governance.
- **Revocation:** revoked roles/tokens take effect within SLA.
- **Audit fidelity:** actor, integration principal, and executor are all recorded.
- **No UI-only security:** hiding controls never substitutes for policy.

### 28.2. End-to-End Test

Create two isolated test principals:
- <code>ux-editor-test</code> holding only portal UX edit/publish rights in test scope.
- <code>prod-operator-test</code> holding only production deploy request/execute rights for the test component/environment.

Verify:
1. UX editor edits/publishes portal preview cleanly.
2. UX editor calling the deployment API directly is denied.
3. Production operator deploys through the approved workflow cleanly.
4. Production operator cannot alter portal extensions without a separate grant.
5. Tokens carry distinct audiences.
6. Audits record both human actors and machine executors accurately.
7. Role revocation takes effect within SLA.
8. Extensions cannot read out-of-contract secrets or sessions.

## 29. Metrics and Access Governance

| Metric | Meaning | How to use |
| --- | --- | --- |
| **Cross-domain permission incidents** | UX roles touching prod or vice versa | Catch role coupling |
| **Direct API authorization denials** | Unauthorized calls blocked outside UI | Validate backend enforcement |
| **Privilege escalation findings** | Roles/groups/plugins/templates leaking scope | Prioritize IAM fixes |
| **Stale access duration** | Time revoked grants remain usable | Measure revocation speed |
| **Shared credential count** | Credentials spanning multiple domains | Shrink blast radius |
| **Overprivileged account rate** | Accounts holding excess permissions | Guide access reviews |
| **Temporary grant expiry compliance** | JIT/break-glass grants revoked on time | Audit emergency governance |
| **UX publish lead time** | Draft to portal release | Improve DX workflows |
| **Production change approval time** | Request to approved/denied | Governance throughput |
| **Authorization denial clarity** | Denials carrying reason/owner/next action | Self-service UX |
| **Extension review coverage** | % of extensions reviewed and signed | Portal security |
| **Audit completeness** | % of actions with actor/target/approval/native op | Forensics readiness |
| **Access review completion** | Grants reviewed on schedule by owners | IAM hygiene |
| **Developer task completion time** | Portal entry to completing valid tasks | UX quality |
| **Permission-related support tickets** | Tickets caused by role/UX confusion | Refine access model |

### 29.1. Do Not Optimize by Handing Out Broad Permissions

Eliminating permission-denied errors by giving everyone <code>PlatformAdmin</code> smooths short-term UX at the cost of massive blast radius. Monitor legitimate denials, mapping-bug denials, and privilege incidents together.

### 29.2. UX Quality and Production Safety Must Coexist

A portal can feel effortless while backend authz is porous—or stay secure while leaving users mystified why actions fail. Track usability/clarity alongside authorization correctness.

### 29.3. Periodic Access Reviews

Review separately by domain:
- UX editors/publishers/extensions.
- Production requesters/approvers/operators.
- IAM/policy administrators.
- Machine identities/service accounts.
- Emergency/JIT grants.

Every grant needs an owner, purpose, scope, last-used/expiry metadata, and review outcome.

## 30. Common Anti-Patterns

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| One Platform Admin role for everything | Mixes UX and production privileges | Scope roles by domain/action |
| Hiding buttons as security | Direct API bypasses | Enforce backend authorization |
| UX publisher holds deployment tokens | Large credential blast radius | Separate audiences/identities |
| Production operator gets UX admin | Can inject scripts/UI outside role | Independent permissions |
| Portal backend holds cluster-admin | Confused deputy and wide blast radius | Typed intents + scoped CD |
| Clients pass tenant/environment unverified | Cross-tenant/target spoofing | Resolve server-side |
| One shared token for all integrations | Hard to revoke and audit | Per-purpose workload identities |
| Tokens stored in themes/configs | Credential leakage | Secret managers/server-side |
| Arbitrary JS inside UX editors | XSS/session hijacking | Declarative UI/sandboxing/signing |
| Template editors add privileged fields | Privilege escalation | Schema allowlists/governance |
| Catalog curators swap deploy bindings | Misroutes production deployments | Separate control-plane permissions |
| One approval covers UX and workloads | Mismatched decision scopes | Separate approval domains |
| Portal UI acts as sole policy engine | API/native bypasses | Backend and native enforcement |
| Group nesting leaks wildcard roles | Unexpected privilege creep | Role graph tests/reviews |
| No revocation SLA | Revoked users keep calling APIs | Short-lived tokens/revocation |
| UX warnings hidden arbitrarily | Operators make dangerous mistakes | Content/security reviews |
| Shared break-glass credentials | Uncontrolled standing privileges | Scoped JIT grants |
| Audits log user without machine executor | Untraceable backend actions | Record actor + execution principal |
| Global portal admin reads all tenants | Cross-tenant data exposure | Scoped visibility |
| UX rollbacks share app rollback paths | Alters wrong domain | Separate release histories |
| Unchecked API token audiences | Cross-service token replay | Strict issuer/audience/scopes |
| Production policy admin defaults to UX editor | Hard-to-audit SoD | Explicit dual grants/reviews |
| Tracking only denial counts | Pressures teams to widen roles | Measure denial clarity + safety |

## 31. Practice Exercise: Designing Permissions for Rental App's IDP

**Context:** Rental App operates a multi-team IDP. Team Developer Experience manages portal themes, navigation, catalog presentation, and help docs. Team Platform Delivery manages GitOps/CD integrations. Team Rentals owns production <code>booking-api</code>. Security owns policies/identities. Incident commanders can activate break-glass during production outages.

### 31.1. Task A — Defining Domains and Roles

1. List portal UX resources versus production resources needing protection.
2. Design roles/permissions for UX editor, UX publisher, service developer, production approver, production operator, and IAM admin.
3. Identify which permissions require tenant/team/component/environment scoping.
4. Explain why UX publishers do not implicitly receive production deploy rights.
5. Address cases where one person holds two roles and how to audit them.

### 31.2. Task B — Identity and APIs

1. Design audiences/scopes for the portal config API and deployment API.
2. Separate human identity, IDP integration principal, and CD execution identity.
3. Write the backend authorization check for a production deploy.
4. Describe how the portal backend delegates user requests without escalating privileges.
5. Test calling the API directly when the UI hides the button.
6. Define revocation/session behavior.

### 31.3. Task C — UX, Templates, and Extensions

1. Classify themes, menus, help text, forms, and plugins by risk.
2. Design a draft/review/publish workflow for portal UX.
3. Prevent template editors from adding privileged fields.
4. Define extension sandboxing, signing, and scopes.
5. Assess the risk of custom themes hiding production warnings.
6. Separate portal UX releases from application workload releases.

### 31.4. Task D — Production Governance and Incidents

1. Diagram request → authz → policy → approval → CD execution.
2. Define separation of duties for requesters/approvers/operators.
3. Design break-glass strictly scoped to production emergencies.
4. Write an audit event separating human actor and machine executor.
5. Pick 10 authorization tests and 5 metrics.
6. Write a runbook for when a UX editor successfully calls a production API.

### 31.5. Reference Approach

**Roles:** UX editors hold <code>portal.ux.edit</code>; UX publishers hold <code>portal.ux.publish</code> post-review. Service developers request deploys for owned components. Production approvers sign off on exact artifact/config/target; production executors are machine identities. IAM admins manage grants through governed workflows.

**Identities:** portal config API and deployment API enforce distinct token audiences. Portal backends hold no shared admin tokens. When delegating on behalf of users, retain original actors, constrain scopes, and let backends enforce both delegation and native policies.

**Extensions:** prefer declarative widgets; code extensions require sandboxing, reviews, signing, and scoped manifests. Prohibit UX editors from pasting arbitrary JS or raw deployment URLs.

**Enforcement:** backends resolve components/tenants/environments from the catalog and verify actions/policies. GitOps/CD/admission retain native guardrails. Hiding buttons never substitutes for authorization.

**Recovery:** if a UX editor can call a production API, revoke credentials/roles, identify native operations, inspect audits/blast radius, fix backend authorization, and add direct-call regression tests.

## 32. Self-Check Questions

**Question 1.** Does someone authorized to edit portal themes automatically gain production deploy permissions?  
**Answer:** No. The two permission domains are independent.

**Question 2.** Does someone authorized to deploy to production automatically gain permission to publish portal plugins?  
**Answer:** No. UX extensions have their own lifecycle and risks.

**Question 3.** Does hiding the Deploy production button prevent direct API calls?  
**Answer:** No. Backends must enforce permissions.

**Question 4.** Can the portal backend use one admin token to act on behalf of every user?  
**Answer:** It shouldn't. Use scoped delegation and backend authorization.

**Question 5.** Can UX editors paste arbitrary JavaScript into the production portal?  
**Answer:** Not by default. Code extensions need sandboxing/review/signing and scopes.

**Question 6.** Should a token scoped for the portal config API be accepted by the deployment API?  
**Answer:** No. Audiences and scopes must be separate.

**Question 7.** Does setting a form default <code>environment=production</code> grant production access?  
**Answer:** No. Backends authorize targets independently.

**Question 8.** Can a catalog curator swap a component's deployment backend simply because they edit catalog presentation?  
**Answer:** No. Bindings are control-plane metadata with dedicated permissions.

**Question 9.** Can the same person serve as both UX publisher and production operator?  
**Answer:** Yes, if governance issues two explicit grants with clear scopes and SoD rules remain satisfied.

**Question 10.** Can someone self-approve their own production release request?  
**Answer:** Depends on policy, yet when SoD requires independence it must be denied.

**Question 11.** Can a portal theme store an API token for convenient integration?  
**Answer:** No. Secrets belong in backend vaults/secret managers.

**Question 12.** Does a production execution identity need permission to edit portal navigation?  
**Answer:** No. It needs only rights to apply to its assigned targets.

**Question 13.** Does a CI publish identity automatically hold production deploy rights?  
**Answer:** No. Publishing and deploying are distinct actions.

**Question 14.** Can a button action invent a new backend capability?  
**Answer:** No. It only triggers registered capabilities verified by the backend.

**Question 15.** Does a confirmation modal replace approval authority?  
**Answer:** No. Confirmations only reduce accidental clicks.

**Question 16.** Is a tenant ID sent from the browser proof that the caller belongs to that tenant?  
**Answer:** No. Backends resolve identity/resource relationships.

**Question 17.** Can a portal UX outage trigger production break-glass access?  
**Answer:** No. Emergency grants stay strictly within their respective domains.

**Question 18.** Must revoking a role address active sessions and tokens?  
**Answer:** Yes. Define clear revocation semantics and SLAs.

**Question 19.** Does an audit log only need the human user without recording the machine executor?  
**Answer:** No. Capture both human actor and execution principal.

**Question 20.** Does rolling back a portal UX release roll back production services?  
**Answer:** No. Both release histories and authorities remain independent.

## 33. Permission Separation Implementation Checklist

- [ ] Portal UX configuration and production workloads/environments are modeled as two distinct permission domains.
- [ ] Roles/permissions scope by action, resource, tenant, component, and environment.
- [ ] No default wildcard Platform Admin role exists.
- [ ] UX editors never implicitly hold production write access.
- [ ] Production operators never implicitly hold UX extension/publish rights.
- [ ] Human, portal, CI, release, CD, and runtime identities are separated.
- [ ] API audiences and scopes are separate for portal config, deployment, approval, and execution.
- [ ] Backends authorize every read/write/action; UI visibility is strictly UX.
- [ ] Portal backends never impersonate users with a shared admin credential.
- [ ] Components/tenants/environments resolve server-side.
- [ ] Portal themes/forms/templates contain no privileged deployment fields or secrets.
- [ ] Extensions are classified, sandboxed/reviewed/signed, and scope-limited.
- [ ] UX publishing follows draft/preview/review/version/rollback lifecycles.
- [ ] Production changes require typed intents, policies, approvals, and native admission.
- [ ] Requester/approver/executor separate under SoD.
- [ ] GitOps/Deployment APIs preserve single writers and dedicated machine identities.
- [ ] Secrets never appear in browser bundles, themes, plugin props, or logs.
- [ ] Cross-tenant isolation is verified.
- [ ] Revocations, expirations, JIT, and break-glass follow strict lifecycles.
- [ ] Audits distinguish actors, roles, targets, approvals, and executors.
- [ ] Policy/IAM changes undergo dedicated review and testing.
- [ ] Contract tests cover direct APIs, token audiences, plugin/template escalation, and stale sessions.
- [ ] Metrics measure privilege incidents, overprivilege, revocation latency, and permission UX.
- [ ] STEP 4/readback completion does not equal live production IAM deployment or expert QA.

## 34. Summary

**Separating production environment mutation permissions from platform UI administration** establishes two independent domains of power inside a single internal product. Portal UX editors hold the access needed to refine branding, navigation, forms, catalog presentation, and guidance; production operators hold scoped access to request or execute workload, config, or infrastructure changes under policy. Neither role implicitly inherits the other.

Separation holds only when enforced consistently across **human identities, portal backends, API audiences/scopes, authorization services, GitOps/Deployment APIs, machine execution identities, and audits**. Hiding frontend buttons never protects backends; templates must never grant privileges; plugins must never freely read tokens; portal backends must never use blanket admin credentials; and production mutations must always verify at the authoritative execution boundary.

When the service catalog clarifies ownership and bindings, UX releases maintain their own lifecycle, production changes honor dedicated policies/approvals, secrets and identities stay isolated, temporary access expires on schedule, and bypass paths are continuously tested, an **Internal Developer Platform stays both easy to customize and rigorously secure**. Developer Experience teams iterate on the portal continuously without holding production keys; operations teams deploy and recover services without needing portal customization privileges.
