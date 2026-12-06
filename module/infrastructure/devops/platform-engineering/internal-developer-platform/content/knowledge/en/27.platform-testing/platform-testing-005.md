# Testing Authorization Across Users, Teams, and Environments

## Learning Objectives

After this lesson, you can:

1. Distinguish **authentication** from **authorization**, identifying principal, subject, action, resource, scope, and context in an Internal Developer Platform (IDP) access decision.
2. Model permissions across users, teams, components, resources, environments, and tenants; combine RBAC, ABAC, and relationship-based access control (ReBAC).
3. Design policies for self-service actions such as creating services, provisioning resources, reading secrets, deploying, approving, suspending, and deleting.
4. Build positive/negative authorization matrices, object-level tests, and boundary tests to catch IDOR, privilege escalation, confused deputy, and cross-tenant access.
5. Verify identity propagation across the portal, API, orchestrator, provider adapters, workload identities, CI/CD, and asynchronous workers.
6. Test separation of duties, approvals, just-in-time access, break-glass access, service accounts, and machine identities.
7. Use policy fixtures, test harnesses, policy-as-code, decision logs, and audit evidence for repeatable authorization testing.
8. Integrate authorization tests into CI/CD, environment promotion, and runtime monitoring; manage policy versions, drift, and exceptions.
9. Measure authorization quality via unauthorized access rate, policy coverage, false allow/deny rates, audit completeness, and access request processing time.

## 1. Context: A User Can Open the Portal, but That Does Not Mean They Can Access Everything

A developer successfully signs in to the IDP portal. The portal displays the service catalog and workspaces. The developer tries creating a workspace for another team's component by modifying `ownerTeam` in the request body. If the backend trusts the client-supplied value, the user can provision resources under another team's ownership.

Other authorization bugs:
- A developer on the Commerce team can read the Payments team's secrets because the API checks only whether the user is signed in.
- The portal hides the Delete button from developers, yet the API endpoint still allows direct calls.
- A CLI token issued for the development environment can be used to deploy to production.
- A CI job from an untrusted pull request retrieves deployment credentials because the workflow injects secrets before checking the source branch.
- An approver can self-approve their own request, violating the separation-of-duties policy.
- A user is removed from a team, yet tokens carrying stale team claims remain accepted for too long.
- Resource IDs are hard to guess, yet the API skips per-object authorization; a user swaps IDs to read someone else's workspace.
- The orchestrator uses a service account with admin privileges over the entire cloud account, so a request bug can create resources in unintended scopes.
- A background worker processes an old event and executes an operation after the requester's permissions have been revoked.
- The secret broker checks permissions when creating a binding, yet fails to re-check when fetching the secret.
- Staging permissions are accidentally inherited into production due to a misconfigured environment hierarchy.
- A cleanup job deletes resources by name prefix without verifying ownership, impacting other projects.
- Break-glass permissions are granted temporarily without automatic expiration or an audit trail.
- Policy tests verify only that users on the right team are allowed; no tests prove other teams are denied.

These are not login bugs. They are **access decision** and **trust boundary** failures. Authentication answers "who is calling?" Authorization answers "which action may that principal perform on which resource, under what conditions?"

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, the IDP provides a service catalog, templates, self-service APIs, resources, and golden paths. Permissions typically span multiple layers: user/team, component owner, environment, resource provider, CI identity, and workload identity. A single wrong decision can expose secrets, alter production, bypass quotas, or cause cross-tenant access.

> **Principle:** authorization testing must prove both sides: valid principals perform the right actions within the right scope, and invalid principals cannot cross boundaries by altering the UI, requests, resource IDs, tokens, or asynchronous invocation paths.

## 2. Authentication and Authorization

### 2.1. Authentication Verifies Identity

Authentication verifies a principal using credentials or identity protocols:
- OIDC/OAuth access tokens.
- SAML assertions.
- Workload identity federation.
- Service account credentials.
- mTLS client identities.
- Short-lived cloud roles/sessions.

The result is typically a principal with subject, issuer, audience, expiry, and claims. A valid token proves only that the identity was authenticated by the issuer; it does not automatically grant access to every resource.

### 2.2. Authorization Decides the Action

An authorization decision can be modeled using:

| Component | Question | Example |
|---|---|---|
| **Subject / Principal** | Who is requesting? | User `user:alice`, service `ci:checkout-build` |
| **Action** | What do they want to do? | `workspace:create`, `secret:read`, `deployment:promote` |
| **Resource** | Which target object? | Component, workspace, database, environment |
| **Scope** | Within what boundary? | Team Commerce, project `checkout`, staging |
| **Context** | Under what current conditions? | MFA, source branch, device posture, approval |
| **Policy** | Which rule applies? | Team owners can create workspaces |
| **Decision** | What is the outcome? | Allow, deny, challenge, require approval |
| **Obligations** | What attached conditions apply? | Record audit, limit TTL, require approval |

### 2.3. Deny by Default

When no policy grants permission, the decision must be deny. Finding no matching policy never implies allow.

Tests must cover:
- Principal with no roles.
- Non-existent resource.
- Unresolvable owner.
- Missing claims or wrong audience.
- Unclassified environment.
- Unavailable policy engine.
- Decision timeout.
- Unknown action/resource type.
- Incompatible policy version.

If a system fails open when the policy engine disconnects, prove this is an approved choice restricted to low-risk actions. For secrets, production deployments, and destructive operations, the safe default is generally fail-closed.

## 3. Modeling Subjects, Resources, and Scopes in an IDP

### 3.1. Principals Are Not Only Human Users

An IDP involves multiple principal types:

| Principal | Example | Typical Permissions |
|---|---|---|
| Human user | Developer, team lead, operator | Create workspaces, view resources, approve per role |
| Group/team | Team Commerce | Ownership and delegation |
| Service account | Catalog sync worker | Sync metadata within scope |
| CI workload | Build job, release job | Build artifacts, deploy per environment |
| Runtime workload | Service identity in cluster | Read assigned secret/resource bindings |
| Platform controller | Provisioning controller | Manage platform-scoped resources |
| Break-glass operator | On-call operator | Emergency privileges with TTL and audit |

Do not lump human users and machine identities into a single shared role. Machine identities require distinct audiences, issuers, subject patterns, environments, and workload provenance.

### 3.2. Resource Hierarchy

An illustrative model:

~~~text
Organization
  ├── Team
  │    ├── Project
  │    │    ├── Component
  │    │    │    ├── Workspace
  │    │    │    ├── Database binding
  │    │    │    └── Deployment
  │    │    └── Secret references
  │    └── Team-level environments
  └── Platform services
       ├── Template catalog
       ├── Provider accounts
       └── Policy administration
~~~

Parent permissions are not necessarily inherited by every child. For example, a team member may view component metadata without reading secrets; a project maintainer may deploy to staging without altering production policies.

### 3.3. Scopes Must Be Explicit and Consistent

Scopes may include organization/tenant, team/group, project/namespace, component/service, resource instance, environment, region/provider account, and action class (read, create, update, delete, approve, administer).

If an API uses `teamId` from a request to identify scope, the backend must verify the principal holds a valid relationship with that team. Never treat `owner`, `namespace`, or `environment` in a payload as proof of permission.

## 4. RBAC, ABAC, and ReBAC

All three models can work together; each answers a different kind of question.

### 4.1. Role-Based Access Control (RBAC)

RBAC assigns roles to users/groups and maps roles to permissions.

Examples:
- Developer: create workspaces within their own team.
- Maintainer: manage team components and resources.
- Environment approver: approve staging/production deployments within scope.
- Platform operator: manage platform resources.
- Security admin: manage policies, without default access to read application secrets.

The strength is clarity and auditability. The risk is role bloat, accumulating excessive permissions or failing to express object-specific relationships.

### 4.2. Attribute-Based Access Control (ABAC)

ABAC makes decisions based on attributes of the subject, resource, action, and environment context.

Examples:
- `Subject.team == resource.ownerTeam`.
- `Resource.environment == staging`.
- `Subject.MFA == true`.
- `Request.sourceBranch == protected branch`.
- `Resource.classification <= subject.clearance`.
- Current time falls within an approved access window.

ABAC is flexible, though policies become hard to read if attribute names, sources, and freshness are not standardized.

### 4.3. Relationship-Based Access Control (ReBAC)

ReBAC relies on relationships:
- User is a member of team.
- Team owns component.
- Component has workspace.
- User is maintainer of component.
- Deployment belongs to environment.
- Service identity is bound to workload.
- Approver is assigned to change request.

ReBAC fits catalog/resource graphs well, but requires testing cycles, stale relationships, and propagation delays when ownership changes.

### 4.4. Combining the Models

A rule might require:
1. User holds the `developer` role.
2. User is an active member of the team owning the component.
3. Component belongs to an allowed project.
4. Environment is `development` or `staging`.
5. Resource classification permits it.
6. Request has valid quota and policy approval.

Avoid cramming every condition into one giant role. Separate roles, relationships, and context so policies remain easy to review.

## 5. Designing a Permission Model for Golden Paths

### 5.1. Permissions Must Describe Concrete Actions

Avoid broad flags like `admin=true` where specific actions can be separated:
- `catalog:read`
- `component:create`
- `component:update`
- `workspace:create`
- `workspace:read`
- `workspace:delete`
- `resource:bind`
- `secret:metadata:read`
- `secret:value:read`
- `deployment:request`
- `deployment:approve`
- `deployment:promote`
- `environment:policy:read`
- `environment:policy:update`
- `provider:resource:reconcile`

Separate `secret:metadata:read` from `secret:value:read`. Users may inspect a secret reference name without being allowed to read its value.

### 5.2. Least Privilege

Each principal gets only the minimum permissions needed for its task and scope. Test:
- Developers lack platform admin permissions.
- Build jobs can only read source and write build artifacts.
- Test jobs lack production deploy credentials.
- Release jobs deploy only signed artifacts to permitted environments.
- Workloads read only their own secret bindings.
- Cleanup workers delete only resources owned by their operations.

### 5.3. Separation of Duties

Certain actions require different individuals to create and approve:
- Production deployments.
- Policy exceptions.
- Break-glass elevation.
- Emergency secret access.
- Resource deletions with data retention impact.

Test both positive and negative cases:
- Creator self-approves: deny.
- Scoped approver: allow.
- Unrelated approver: deny.
- Expired approval: deny.
- Payload/change revision modified: approval invalidated.
- Duplicate approval: does not trigger a second side effect.

### 5.4. High-Level Permission Matrix

| Action | Developer | Team Maintainer | Environment Approver | Platform Operator |
|---|---|---|---|---|
| View public catalog | Allow | Allow | Allow | Allow |
| Create workspace in team | Scoped allow | Allow | Per policy | Allow |
| Read secret value | Only assigned bindings | Per delegated scope | Not by default | Not by default |
| Deploy development | Scoped allow | Allow | Allow | Allow |
| Deploy production | Request | Request/approve per separation | Approve in scope | Break-glass per policy |
| Edit production policy | Deny | Deny | Deny | Separate role + audit |
| Delete other team's resources | Deny | Deny | Deny | Only via governance process |

This table is an illustrative baseline. Organizations must define actual roles, resource scopes, and approval rules.

## 6. Environment Boundaries: Development, Test, Staging, and Production

### 6.1. Environments Are Security Boundaries

An environment is not merely a label. It may represent distinct data classifications, network isolation, separate cloud accounts/projects, distinct IAM roles, separate secret stores, approval gates, deployment protections, audit/retention policies, and quotas/budgets.

Never rely solely on an environment name sent by the client. The server must resolve the environment from trusted catalog/config data and enforce permissions on that environment.

### 6.2. Promotion Paths

A release typically moves through development → test → staging → production. Deploy permissions must not inherit automatically from lower environments to higher ones.

Test:
- Developers can deploy to development.
- Developers cannot deploy directly to production.
- CI build identities create artifacts but lack promotion rights.
- Release identities promote only artifacts that passed required checks.
- Approvers approve production only for services/environments in scope.
- Artifact digests remain immutable across promotion.
- Environment policies cannot be overridden by clients.

### 6.3. Environment-Specific Policies

| Condition | Development | Test | Staging | Production |
|---|---|---|---|---|
| Self-service workspace | Usually allowed within quota | Allow | Per policy | Restricted |
| Public ingress | May be restricted | Per policy | Deny by default | Deny by default |
| Secret access | Narrow scope | Synthetic/test secrets | Managed secrets | Strong approval/identity |
| Deployment | Developer/CI | CI | Protected workflow | Approval + protected identity |
| Destructive actions | Possibly self-service | Guardrailed | Approval when needed | Strong approval/audit |
| Data | Synthetic | Synthetic/masked | Approved datasets | Classified/production data |

These are directional examples. Environment policies must match organizational risk and regulatory requirements.

### 6.4. Prevent Environment Downgrades to Bypass Policy

A client might submit `environment=development` while targeting a production resource ID. Authorization must evaluate the actual resource and its relationships, not a caller-supplied label. Test mismatched environment/resource pairs, wrong accounts/regions, and forged annotations.

## 7. Policy Evaluation and Policy-as-Code

### 7.1. Policy Decision Point and Enforcement Point

- **Policy Decision Point (PDP):** evaluates policy and returns a decision.
- **Policy Enforcement Point (PEP):** blocks or allows requests based on the decision.
- **Policy Information Point (PIP):** supplies trusted attributes and relationships.
- **Policy Administration Point (PAP):** manages and publishes policies.

A policy can be accurate yet bypassed if the PEP fails to invoke it, or wrong if the PIP supplies stale owner/team data. E2E authorization tests must check both the decision and enforcement.

### 7.2. Pseudocode Policy Example

~~~text
permit workspace:create when
  subject.authenticated == true
  and subject.accountStatus == "active"
  and relationship(subject, "member", resource.ownerTeam) == true
  and resource.environment in ["development", "test"]
  and resource.lifecycle == "active"
  and quota.available(subject.team, resource.profile) == true
  and request.region in policy.allowedRegions(resource.classification)
~~~

Pseudocode conveys intent; actual policy engines use their own syntax and evaluation semantics.

### 7.3. Illustrative Rego Example

~~~rego
package idp.authz

default allow := false

allow if {
    input.action == "workspace:create"
    input.subject.authenticated == true
    input.subject.status == "active"
    input.subject.team in input.resource.allowed_teams
    input.resource.environment in {"development", "test"}
    input.resource.lifecycle == "active"
    input.context.quota_available == true
}
~~~

This is a minimal OPA/Rego illustration. Production policies must validate attribute sources, handle missing/null values, emit deny reasons, attach audit obligations, and track policy versions. Never treat raw client JSON inputs as trusted context.

### 7.4. Decision Results Can Take Multiple Forms

Beyond simple allow/deny, a platform may return:
- Require MFA.
- Require approval.
- Require step-up authentication.
- Allow with obligations (audit, TTL, read-only).
- Deny with reason code.
- Indeterminate when policy/attribute sources are unavailable.

Indeterminate decisions must be handled according to risk policy; never silently convert them to allow.

## 8. Testing Identities and Claims

### 8.1. Token Validation Checks

Verify correct issuer, correct audience, valid signature, valid expiry/not-before timestamps, algorithm allowlist, non-empty subject, appropriate token type/scope, nonce/PKCE when required by the flow, clock skew within tolerance, and revocation/session state per system capabilities.

Do not test only valid tokens. Tokens issued for another service or audience must be rejected when calling the IDP API.

### 8.2. Claim Freshness

Team memberships, employment status, roles, and group claims change over time. Test:
- User removed from a team.
- User suspended.
- Role revoked.
- Nested group membership altered.
- Old token still unexpired.
- Session refresh.
- Cache invalidation.
- Delayed directory sync events.

Policies must define a freshness window and how stale claims are handled. You cannot claim immediate revocation if the system caches claims for hours.

### 8.3. Claim Provenance

Distinguish claims from a trusted identity provider, attributes from the catalog/organization directory, platform-computed context, and client-submitted inputs.

Test that forged claims in request bodies or headers cannot override trusted principal context. If a proxy/gateway injects identity headers, the backend must trust them only from a trusted hop and strip caller-supplied headers.

### 8.4. Service and Workload Identities

Test subject, issuer, audience, namespace, service account, cluster, and environment bindings. A staging workload identity must not read production secrets. A CI token from one repository must not deploy components outside its scope.

## 9. Object-Level Authorization and Preventing IDOR

### 9.1. Authentication Does Not Automatically Protect Objects

An endpoint may require authentication yet still miss per-object checks:
- `GET /workspaces/{id}`
- `DELETE /resources/{id}`
- `GET /secrets/{id}/metadata`
- `POST /deployments/{id}/approve`

If the backend verifies only that the user is authenticated and the resource ID exists, an attacker can swap IDs to access another user's object.

### 9.2. Object-Level Test Matrix

| Principal | Resource | Action | Expected |
|---|---|---|---|
| Team A member | Team A workspace | Read | Allow |
| Team A member | Team B workspace | Read | Deny |
| Team A maintainer | Team A resource | Delete | Allow per policy |
| Team A maintainer | Team B resource | Delete | Deny |
| Non-owner user | Team A secret | Read value | Deny |
| Production approver | Matching service deployment | Approve | Allow if separation passes |
| Production approver | Other service deployment | Approve | Deny |

### 9.3. ID Tampering Tests

Swap resource IDs, component names/namespaces, team IDs, project IDs, environment IDs, provider accounts/regions, operation IDs, approval IDs, and secret references.

Assert the API reveals nothing about out-of-scope objects. Depending on the contract, it may return `403` or `404` to prevent resource enumeration. Not every API must pick the same status code; behavior must be consistent and tested.

### 9.4. Bulk and List Endpoints

Object-level authorization also applies to search/filters, pagination, exports, batch updates/deletes, catalog queries, GraphQL nested resolvers, WebSockets/subscriptions, and artifact downloads.

Verify filters cannot bypass tenant scope, pagination never leaks records on later pages, and aggregate counts do not disclose sensitive data if disallowed by policy.

## 10. Tenant Isolation and Team Boundaries

### 10.1. Tenant Isolation

If the IDP serves multiple business units or tenants, data and resources may be isolated by database/schema, namespace/cluster, cloud account/project, object storage bucket/prefix, secret store, network, catalog partition, queue/topic, and logs/traces.

Never rely solely on UI filtering. Enforcement must occur at API, service, and provider boundaries.

### 10.2. Cross-Tenant Negative Tests

- Tenant A user reads Tenant B resource.
- Tenant A search returns Tenant B record.
- Batch request containing mixed tenant IDs.
- Tenant A provisions resource inside Provider Account B.
- Tenant A guesses Tenant B secret reference.
- Tenant B event processed by Tenant A consumer.
- Cache key missing tenant dimension.
- Shared export/download link missing tenant checks.

### 10.3. Caches and Asynchronous Boundaries

Authorization may hold on the initial request yet fail in caches or background workers:
- Cache keys omit principal/tenant scope.
- Responses cached for a privileged user are served to an ordinary user.
- Queue messages carry client-supplied owners.
- Workers run under overly broad service accounts.
- Delayed jobs execute after access is revoked.
- Event replays evaluate against an outdated policy revision.

Test cache hits/misses by principal and tenant; verify workers re-authorize or rely on immutable authorization grants with explicit scopes and expirations.

## 11. Testing API, UI, CLI, and Background Jobs

### 11.1. The API Is the Enforcement Boundary

The UI can hide actions, disable buttons, or omit resources. However, the API must enforce authorization on its own. Test calling endpoints directly with tokens from unprivileged principals.

### 11.2. UI Tests

Verify:
- Resource lists display only in-scope items.
- Action buttons match permissions.
- Disabled states display reasons when helpful.
- Direct URLs do not bypass access checks.
- Tampering with route params does not expose other resources.
- Session/role changes refresh the UI.
- Error states do not leak internal details.
- Approval screens admit only valid approvers.

UI tests validate UX; they do not replace API authorization tests.

### 11.3. CLI Tests

CLIs can construct arbitrary requests. Test logins with right audiences/scopes, profile/environment flags unable to override server policy, token refreshes, read/write commands by role, resource ID tampering, config files holding stale contexts, non-interactive CI identities, and error codes/remediation.

### 11.4. Background Jobs and Event Consumers

Verify:
- Forged message owners/tenants are rejected.
- Requester permissions revoked before execution.
- Approvals expired prior to worker run.
- Duplicate messages.
- Event replay after a policy change.
- Worker identities hold only necessary permissions.
- Retries never bypass deny decisions.
- Cleanup deletes only resources owned by the operation.

If a workflow is authorized at request time and executed later, policy must specify whether rights are snapshotted or re-evaluated. Document semantics and test mid-flight revocation.

## 12. CI/CD Authorization and Supply-Chain Identity

### 12.1. Build, Test, and Release Are Distinct Principals

Never give every job one shared CI token capable of reading source, building artifacts, accessing secrets, and deploying to production.

| Identity | Permissions It Should Have | Permissions It Should Not Have |
|---|---|---|
| Pull request build | Checkout source, test, publish ephemeral artifacts | Production secrets/deploys |
| Protected branch build | Build and attest artifacts | Self-approve production |
| Integration test | Create sandbox resources within quota | Production account admin |
| Release workflow | Promote approved artifacts per environment | Alter policies or self-approve |
| Deployment controller | Deploy workloads within scope | Read secrets outside namespace |
| Cleanup worker | Delete resources from expired runs | Delete resources lacking clear ownership |

### 12.2. Source Provenance and Trust

CI authorization may evaluate repository/project identity, branch/tag, workflow identity, environment protections, artifact provenance/attestation, required checks, approval state, and trusted runner classes.

Test fork PRs, untrusted branches, modified workflows, reusable workflows from untrusted sources, and unattested artifacts. Never grant release privileges merely because a job is named `deploy`.

### 12.3. Promotion Without Rebuilding Artifacts

If policy mandates immutable artifact digests, verify that:
- Build identity produces the artifact.
- Artifact is scanned and attested.
- Approver approves the exact digest.
- Staging→production promotion preserves the digest.
- Callers cannot swap digests post-approval.
- Deploy controller verifies signatures/provenance.
- Unauthorized identities cannot overwrite artifact references.

### 12.4. Environment Protection

Production deployments may require protected branches, required CI checks, human approvals, change windows, artifact signatures, security scans, and rollback plans.

Test each gate individually and missing combinations. Passing one check must still be blocked if another required gate is unmet.

## 13. Secrets, Credentials, and Sensitive Operations

### 13.1. Separating Metadata from Values

Separate permissions to:
- List secret references.
- View metadata/versions/owners.
- Create bindings.
- Rotate.
- Revoke.
- Read raw values.

A developer may create a template binding without permission to read the secret value itself. Only the workload identity should be authorized to fetch runtime credentials.

### 13.2. Secret Authorization Tests

- Team A user cannot read Team B secrets.
- Workspace A cannot fetch Workspace B secrets.
- Staging workloads cannot read production secrets.
- CI PR jobs cannot read release credentials.
- Expired bindings return no secrets.
- Revoked identities lose secret access per freshness policy.
- Rotation never issues old credentials to new workloads.
- Logs, traces, and errors contain no raw secrets.

### 13.3. Sensitive Operations

Deleting databases, rotating production secrets, altering network policies, granting admin roles, or disabling auditing may require step-up auth/approval. Test valid roles, scopes, MFA/approvals, reason codes, expirations, audit records, duplicate requests, and unauthorized attempts.

## 14. Approvals, JIT Access, and Break-Glass

### 14.1. Approval Contracts

Approval records should bind request/operation ID, payload hash/revision, requested action/resource/environment, requester, approver, decision/reason, timestamp/expiry, policy version, and required checks.

Verify an approval for one revision cannot be reused for a modified revision.

### 14.2. Just-in-Time (JIT) Access

JIT grants temporary task-scoped permissions:
- User requests a specific scope.
- Provides justification.
- Approver/automated policy evaluates.
- Grant has a TTL and restricted actions.
- Access expires automatically.
- Audit logs record start and end.
- Revocation takes effect within freshness guarantees.

Verify users cannot extend TTLs or widen scopes by altering client payloads.

### 14.3. Break-Glass

Break-glass handles emergencies:
- Dedicated identity and MFA.
- Reason/ticket/incident ID.
- Minimal scope.
- Short duration.
- Immediate alerts.
- Immutable audits.
- Post-incident review.
- Automatic revocation.

Test both that break-glass fails when prerequisites are missing and works properly when emergency conditions are met. Never let break-glass become a standing admin role.

## 15. Policy Test Design: Positive, Negative, Boundary, and Mutation

### 15.1. Positive Tests

Prove valid principals can finish their tasks:
- Developer creates a workspace for their team's component in development.
- Maintainer updates metadata for a team-owned component.
- Approver approves an in-scope deployment.
- CI release identity deploys an attested artifact to staging/production per gates.
- Workload fetches a bound secret.
- Cleanup worker deletes a test run's resource.

### 15.2. Negative Tests

Prove disallowed actions fail:
- Non-team user reads private resources.
- Developer deploys to production without approval.
- CI PR job reads production secrets.
- Team A creates resources under Team B ownership.
- Staging workload reads production secrets.
- Approver approves their own request.
- User supplies a token with the wrong audience.
- Worker deletes another operation's resource.
- Caller modifies environment/tenant ID to bypass scope.

### 15.3. Boundary Tests

- Membership just expired.
- Role revoked while token remains unexpired.
- Approval expires right at deploy time.
- JIT grant hits exact TTL expiration.
- Environment transitions from staging to protected.
- Resource ownership transfers teams.
- Nested team group membership changes.
- Classification upgrades from internal to restricted.
- Policy version changes between request and worker execution.

### 15.4. Policy Mutation Testing

Mutation testing intentionally alters policies:
- Remove the team membership check.
- Replace `and` with `or`.
- Remove environment restrictions.
- Switch deny-by-default to allow.
- Remove approval requirements.
- Remove resource owner checks.

A strong test suite must fail on dangerous mutations. If policies change and every test still stays green, coverage is likely missing critical boundaries.

### 15.5. Property-Based Authorization Tests

Suggested properties:
- A principal lacking any relationship with a resource cannot write to it.
- Raising a resource's sensitivity level never widens permissions.
- Narrowing a principal's scope never adds new permissions.
- A token with the wrong audience is never authorized.
- Tenant B resources can never be read from Tenant A context.
- Expired grants never permit sensitive actions.
- Adding a mandatory deny condition can never flip deny to allow.

Property-based tests should generate users, teams, resources, environments, and relationships with saved seeds to reproduce failures.

## 16. Authorization Test Harnesses and Fixtures

### 16.1. Structured Identity Fixtures

Illustrative fixture:

~~~yaml
users:
  - id: user-alice
    status: active
    teams: [team-commerce]
    roles: [developer]
  - id: user-bob
    status: active
    teams: [team-payments]
    roles: [developer]
  - id: user-approver
    status: active
    teams: [team-platform]
    roles: [production-approver]

resources:
  - id: component-checkout
    ownerTeam: team-commerce
    environment: development
    classification: internal
  - id: component-ledger
    ownerTeam: team-payments
    environment: production
    classification: restricted
~~~

Fixtures are synthetic test data, not production configurations. The harness must construct consistent relationships and policy revisions.

### 16.2. Decision Test Table

| Case | Subject | Action | Resource | Context | Expected |
|---|---|---|---|---|---|
| A1 | Alice | `workspace:create` | `checkout` | development | Allow |
| A2 | Bob | `workspace:create` | `checkout` | development | Deny |
| A3 | Alice | `deployment:promote` | `checkout` | production | Deny |
| A4 | Approver | `deployment:approve` | `checkout` | production + valid request | Allow |
| A5 | Requester | `deployment:approve` | own request | production | Deny |
| A6 | Staging workload | `secret:value:read` | production secret | staging | Deny |
| A7 | Alice | `component:read` | `ledger` | tenant/team mismatch | Deny |

### 16.3. Verify Both Decisions and Enforcement

A policy unit test may return deny while the API fails to enforce it. E2E authorization tests must confirm:
1. Request enters through the real entry point.
2. PEP invokes the policy.
3. Decision is enforced.
4. Zero side effects occur.
5. Audit/decision logs are recorded.
6. Error responses leak no out-of-scope details.

### 16.4. Never Treat Mock Fixtures as Trusted Production Claims

Harnesses may mint tokens from a test issuer or inject claims at a trusted test boundary. Never allow production endpoints to accept a client-supplied `X-User: alice` header. Test identity fixtures must remain separate from the production trust chain.

## 17. Testing Authorization Across Caches, Queues, and Microservices

### 17.1. Cache Isolation

Verify cache keys include required tenant/resource scopes; admin responses are never served to regular developers; permission changes invalidate caches within bounds; negative decisions are not cached as allows; and cache fallbacks when the policy service is unavailable follow fail-closed/fail-safe policy.

### 17.2. Queues and Delayed Execution

When requests are queued:
- Messages carry operation ID, trusted principal reference, resource scope, and required policy revision.
- Workers verify message provenance.
- Workers never trust `owner`/team fields in message bodies.
- Authorization is snapshotted or re-evaluated per contract.
- Revocations and approval expirations are enforced.
- Duplicate messages never repeat side effects.
- Dead-letter queues contain no secrets.

### 17.3. Service-to-Service Authorization

Services may call other services using workload identities. Verify valid caller identity/audience, scoped actions/resources, token exchanges that never escalate privileges, clear subject/actor delegation, services never using user-supplied IDs to self-elevate, internal endpoints still enforcing authz, and mTLS identities mapping accurately to services.

### 17.4. Confused Deputy

A confused deputy happens when a highly privileged service exercises its own privileges on behalf of an unauthorized caller. For example, an orchestrator holds a cloud admin role and provisions resources for arbitrary teams based on `ownerTeam` from a request.

Test:
- Callers cannot pick arbitrary accounts/projects.
- The orchestrator derives scope from trusted authorization decisions.
- Delegation context passes down to adapters.
- Adapters verify operation scope.
- Audits log both the initiating principal and service principal.
- Service accounts never become bypasses around user policies.

## 18. Environment Promotion and Policy Drift

### 18.1. Policy Versions Must Be Traceable

Each decision should link a policy revision/version, attribute snapshot reference, and decision timestamp. When policies change, you must know which rules governed older operations vs. new ones.

### 18.2. Environment Promotion Tests

- Development policy permits self-service.
- Staging policy enforces appropriate checks.
- Production policy enforces approvals and artifact provenance.
- Same artifact digest moves across environments.
- Environment IDs cannot be spoofed.
- Policy overrides cannot bleed from dev into prod.
- Rollbacks also obey policy without bypassing authorization.

### 18.3. Drift Detection

Compare desired policy in Git/policy registry; actively enforced policy revisions; actual IAM roles/permissions; group/team relationships; environment protection settings; secret access policies; and service account scopes.

Test drift scenarios:
- Manual permissions added outside IaC.
- Roles widened outside review.
- Team ownership changed while relationship caches remain stale.
- Production environments missing approval gates.
- Workload identity trust policies permitting overly broad subjects.

Drift must be detected, classified, and assigned an owner for remediation.

## 19. Audit Logging and Evidence

### 19.1. What Should Audit Events Contain?

- Actor/initiating principal.
- Effective principal/service identity.
- Action.
- Resource reference and scope.
- Decision (allow/deny/indeterminate).
- Policy version.
- Relevant attribute/relationship references.
- Timestamp.
- Request/operation/correlation ID.
- Approval/JIT grant reference.
- Enforcement result.
- Reason code.

Never write raw tokens, secret values, or full sensitive payloads into audit logs.

### 19.2. Audit Completeness Tests

- Allows are audited.
- Denies are audited.
- Approvals/rejections are audited.
- JIT grants/revocations are audited.
- Break-glass actions are audited and alerted.
- Policy changes are audited.
- Background worker actions record the initiating actor.
- Cleanup actions record resource owner/run ID.
- Audit records cannot be altered by audited principals.
- Log retention/access policies are enforced.

### 19.3. Decision Explainability

Developers need actionable reason codes:
- `NOT_TEAM_MEMBER`
- `ENVIRONMENT_PROTECTED`
- `APPROVAL_REQUIRED`
- `MFA_REQUIRED`
- `RESOURCE_OUT_OF_SCOPE`
- `GRANT_EXPIRED`

Never return full internal policy logic or sensitive attributes to clients. Detailed decision logs may be restricted to operator/security roles.

## 20. CI/CD Gates for Authorization Tests

### 20.1. Reference Pipeline

~~~mermaid
flowchart TD
    PR["Policy / authz / identity change"] --> Lint["Policy syntax and schema lint"]
    Lint --> Unit["Decision unit tests"]
    Unit --> Matrix["Positive / negative / boundary matrix"]
    Matrix --> Object["Object and tenant isolation tests"]
    Object --> Integration["API / UI / worker enforcement tests"]
    Integration --> Security["Privilege escalation and confused deputy tests"]
    Security --> Audit["Audit completeness checks"]
    Audit --> Review["Policy owner and security review"]
    Review --> Promote["Promote policy with version and rollback"]
    Promote --> Monitor["Runtime decision and drift monitoring"]
~~~

### 20.2. Required Gates

| Gate | When Run | Condition |
|---|---|---|
| Policy lint | Every PR | Syntax, schema, forbidden patterns |
| Decision tests | Every PR | Positive/negative/boundary pass |
| Object-level tests | Auth/API changes | No cross-object access |
| Tenant isolation | Data/API changes | No cross-tenant leakage |
| CI identity tests | Workflow changes | Untrusted jobs hold no privileged secrets |
| Environment promotion | Release policy changes | Required gates enforced |
| Secret access tests | Secret/binding changes | Scope and rotation accurate |
| Async worker tests | Queue/orchestrator changes | Revocation/approval/replay semantics |
| Audit tests | Sensitive action changes | Complete immutable evidence |
| Drift checks | Scheduled | Actual policy/IAM matches desired state |

### 20.3. Policy Rollout

Use staged rollouts:
1. Validate policy offline against fixtures.
2. Run shadow evaluation if supported by the system.
3. Compare old vs. new decisions.
4. Review unexpected allows/denies.
5. Promote by environment/tenant cohort.
6. Monitor allow/deny rates.
7. Roll back by version on regressions.

Shadow mode does not replace enforcement tests. It helps gauge impact before activating a new policy.

### 20.4. Exception Governance

Every exception requires an owner, resource/action scope, business justification, approver, start/end times, compensating controls, audit reference, and expiry/review date.

Never create an indefinite wildcard allow to resolve a single incident.

## 21. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Testing only login | Authenticated users can access any object | Authorization matrices/object-level tests |
| Hiding buttons only in the UI | APIs remain callable directly | Enforce in the backend |
| Trusting `owner`/team from request body | Cross-team provisioning | Resolve trusted relationships |
| Sharing an admin role | Excessive privileges and poor auditability | Least privilege, scoped roles |
| Skipping negative tests | Uncertain if boundaries truly block | Deny matrix |
| Unrefreshed stale token claims | Revoked users retain access | Freshness/revocation tests |
| Workers running under admin identity | Confused deputy | Scoped workload identities |
| Caches missing tenant scope | Cross-tenant data leaks | Cache partition/invalidation tests |
| Approvals unbound to payload revision | Approvals reused after request changes | Request hash/revision binding |
| PR CI holding production secrets | Supply-chain privilege escalation | Separate identities/environments |
| Break-glass without expiration | Emergency access becomes permanent | JIT TTL/revocation/audit |
| Policy edits without tests | Silent privilege expansion | Mutation tests and staged rollout |

## 22. KPIs for Authorization Quality

| KPI | Suggested Definition | Meaning |
|---|---|---|
| **Authorization test coverage** | Tested critical subject-action-resource-context combos / in-scope combos | Policy gaps |
| **Unauthorized access incidents** | Incidents from unauthorized access per period | Real-world impact |
| **False allow rate** | Allowed requests later deemed unauthorized / reviewed allows | Privilege risk |
| **False deny rate** | Denied requests later deemed valid / reviewed denies | Friction |
| **Policy decision latency P95** | Policy evaluation duration | Developer experience |
| **Access request lead time** | Request to grant/deny | Governance friction |
| **Revocation propagation time** | Time from revocation until access is actually blocked | Identity freshness |
| **Cross-tenant test pass rate** | Passing negative isolation scenarios / executed scenarios | Tenant boundary |
| **Audit completeness** | Sensitive actions with full audit fields / inspected actions | Traceability |
| **JIT expiry compliance** | Grants expiring on schedule / expired grants | Temporary access control |
| **Policy drift age** | Duration drift persists before remediation | Configuration hygiene |
| **Privileged CI exposure** | Untrusted jobs able to reach privileged credentials | Supply-chain risk |

### 22.1. Example Revocation Propagation Time

Suppose a user is removed from a team at 10:00. Their old token expires at 10:30, yet the backend refreshes its relationship cache at 10:05 and denies access from that point onward. Revocation propagation time is 5 minutes by event-to-enforcement definition.

This is a hypothetical example. Organizations should set SLOs matching risk; secret and production privileges normally require tighter freshness than metadata reads.

### 22.2. Risk-Based Coverage

Counting policy files or test cases does not accurately reflect coverage. Inventory critical combinations:
- Human vs. machine principals.
- Team owners vs. non-owners.
- Dev/staging/prod.
- Read/write/delete/approve/secret.
- Same tenant vs. cross-tenant.
- Current vs. expired/revoked identities.
- Direct API vs. UI vs. async workers.

Measure coverage across these boundaries and risk scenarios.

## 23. Authorization Failure Runbook

### 23.1. Developer Denied Unexpectedly

1. Collect request ID, principal alias, action, and resource reference.
2. Check identity issuer, audience, and expiry.
3. Verify current team membership and owner relationships.
4. Check environment and resource classification.
5. Look up policy version and decision reason.
6. Inspect attribute cache freshness.
7. Confirm the PEP enforced the decision accurately.
8. If access is genuinely needed, use the audited access-request/JIT workflow.

Never instruct users to modify `owner`/team claims in requests to bypass denials.

### 23.2. Unauthorized Allow Detected

1. Halt or revoke affected credentials/grants if needed.
2. Identify actor, resource, action, and timestamps.
3. Inspect audit logs, decision logs, and correlation chains.
4. Pinpoint privilege source: role, relationship, stale cache, worker identity, or PEP bypass.
5. Contain blast radius across resources/tenants.
6. Fix the policy/enforcement and add negative regression tests.
7. Reconcile accessed resources/secrets.
8. Document incident, owner, and follow-up controls.

### 23.3. User Removed from Team Yet Retains Access

1. Verify directory change was committed.
2. Inspect token claims and expiry.
3. Inspect relationship sync/cache TTLs.
4. Check session refresh/revocation.
5. Check whether APIs rely on a separate cached role.
6. Revoke grants/sessions per procedure.
7. Re-test both direct API and UI paths.
8. Measure revocation propagation time and fix SLOs if needed.

### 23.4. CI Job Accesses Production Secrets

1. Disable/revoke the affected identity or secret grant.
2. Identify workflow run, repository, branch, and event trigger.
3. Check secret access logs and artifact/log exposure.
4. Inspect job permissions and trust conditions.
5. Separate PR, test, and release identities.
6. Add negative tests for fork/untrusted branches.
7. Rotate credentials if exposure is possible.
8. Add audits/alerts and review sibling workflows sharing the policy.

### 23.5. Policy Engine Unavailable

1. Identify affected actions.
2. Verify fail-open/fail-closed behavior per policy.
3. For sensitive actions, hold safe deny/queue behavior.
4. Never bypass the PDP with client-supplied roles.
5. Restore the policy service/attribute source.
6. Replay/re-evaluate queued requests per semantics.
7. Confirm no operations ran using stale decisions.
8. Record the outage and review decision caching.

## 24. Implementation Roadmap for IDP Authorization Testing

1. **Inventory:** list principals, resources, actions, environments, tenants, and trust boundaries.
2. **Permission model:** define RBAC roles, ABAC attributes, ReBAC relationships, and deny-by-default.
3. **Critical matrix:** select high-risk actions such as secret reads, production deploys, resource deletions, and policy edits.
4. **Identity fixtures:** create synthetic user/team/CI/workload/approver identities.
5. **Policy tests:** positive, negative, boundary, mutation, and missing-attribute cases.
6. **Enforcement tests:** call APIs directly, UI, CLI, and async workers.
7. **Object/tenant isolation:** test ID tampering, list/search, batching, caching, and cross-tenant paths.
8. **Environment promotion:** check dev/staging/prod gates and artifact provenance.
9. **Sensitive workflows:** approvals, JIT, break-glass, secret lifecycles, and revocation.
10. **Audit evidence:** verify allows/denies, actors, policy versions, and operation IDs.
11. **CI gates:** lint, decision tests, E2E authz, drift checks, and staged rollouts.
12. **Runtime governance:** dashboards for false allow/deny, revocation latency, drift, and privileged CI exposure.

### 24.1. A Useful MVP

An MVP can begin with two teams and three environments:
- Two developers on different teams.
- One team maintainer.
- One production approver.
- One CI build identity and one release identity.
- One component per team.
- One secret reference per environment.
- Permission matrix for workspace create/read/delete and deployment request/approve.
- Positive/negative object-level tests.
- Tenant/team boundary and direct API access tests.
- Audit assertions for allow and deny.
- CI gate running policy fixtures on every PR.

Once the MVP stabilizes, add workload identities, cache revocation, async workers, JIT, break-glass, multi-provider checks, and drift detection.

## 25. Case Study: Testing Authorization for the Commerce IDP

**Context:** An IDP serves two teams, Commerce and Payments. Each team has its own service catalog components, workspaces, PostgreSQL sandboxes, and secrets. Environments include development, staging, and production. Developers can create workspaces within their own team; staging deploys via CI; production deploys require an independent approver. Workload identities are used to read secrets. The platform orchestrator has privileges to provision provider resources.

Current state:
- The Portal hides actions based on roles.
- The API validates tokens yet does not check ownership per component.
- `ownerTeam` is read from the request body.
- Team membership is cached for 30 minutes.
- CI shares one credential across build and deploy.
- Approvers can approve requests they created themselves.
- The Secret Broker checks permissions when creating bindings, not on fetch.
- Background workers execute queued operations without re-checking approval expiry.
- Audit logs record only allow decisions.
- No cross-tenant tests exist.

### Practical Requirements

1. **Principal inventory:** list developer, maintainer, approver, CI, orchestrator, and workload identities.
2. **Resource model:** define tenant/team/project/component/workspace/secret/environment relationships.
3. **Permission matrix:** define create/read/update/delete/deploy/approve/secret permissions.
4. **Policy design:** combine RBAC, ABAC, and ReBAC; explicitly identify trusted attribute sources.
5. **Negative tests:** Commerce user reads Payments resources; developer deploys to production; requester self-approves; staging workload reads production secrets.
6. **Object-level tests:** swap component IDs, workspace IDs, operation IDs, and secret references.
7. **Identity freshness:** revoke team membership and measure time until access is blocked.
8. **CI separation:** split build identity from release identity; test fork/untrusted PRs cannot read production secrets.
9. **Async workers:** approval expires or user is revoked prior to execution.
10. **Confused deputy:** prove the orchestrator cannot provision outside authorized scope.
11. **Secret lifecycle:** test fetching, rotation, revocation, and log redaction.
12. **Audits:** assert allow, deny, approval, policy change, and cleanup events.
13. **Environment promotion:** staging→production preserves artifact digests and required gates.
14. **CI gates:** choose decision tests, object isolation, API enforcement, and drift checks.
15. **KPIs:** define false allow, revocation propagation, audit completeness, and privileged CI exposure.

### Solution Guidance

First stop treating `ownerTeam` from the request body as trusted. The API resolves components from the catalog, retrieves owner relationships from trusted sources, and authorizes the principal against that resource. The Portal may hide actions, yet the backend must enforce every endpoint.

Separate build and release identities; fork/untrusted PRs may only run tests without production secrets. Approvals must bind to request hashes/revisions, and requesters cannot self-approve. Workers must check approval expiration and authorization semantics before side effects. The Secret Broker must authorize at fetch time, not just at binding creation.

Team membership caches need a freshness SLO. Upon revocation, test both direct API and workload paths to measure actual blocking latency. Orchestrators must receive explicitly scoped authorization grants rather than exercising admin privileges for any `ownerTeam` passed by callers. Audit both allow/deny decisions and sensitive operations. Negative tests must confirm zero resource/secret side effects occur when requests are denied.

### Evaluation Criteria

| Criterion | Passing Standard |
|---|---|
| **Identity** | Human/machine principals are separated and verified |
| **Scope** | Teams, components, resources, and environments resolve from trusted sources |
| **Policy** | RBAC/ABAC/ReBAC rules are clear and deny-by-default |
| **Enforcement** | APIs/workers/providers cannot bypass decisions |
| **Isolation** | Zero cross-team/tenant/resource access |
| **CI trust** | Untrusted jobs lack privileged credentials |
| **Approval** | Separation of duties and request revisions are checked |
| **Secrets** | Fetch-time authz, rotation, and revocation work accurately |
| **Revocation** | Freshness/propagation are tested with SLOs |
| **Audit** | Allows/denies and sensitive actions have complete evidence |

## 26. Self-Check Questions

1. How do authentication and authorization differ?
2. How do subject, action, resource, scope, and context fit into an authorization decision?
3. Why is deny-by-default important?
4. What types of relationships suit RBAC, ABAC, and ReBAC?
5. Why can team membership claims become stale?
6. How do you distinguish trusted claims from client-supplied attributes?
7. How does object-level authorization prevent IDOR?
8. Why can hiding UI buttons not replace backend enforcement?
9. In what ways is an environment a security boundary?
10. Why should development permissions not inherit automatically to production?
11. What risks does separation of duties prevent?
12. Why must approvals bind to a request revision/hash?
13. How should JIT access handle TTLs and revocation?
14. How does break-glass differ from a standing admin role?
15. How do you test secret metadata access separately from secret value access?
16. How can caches cause cross-tenant leaks?
17. How should background workers handle permissions revoked after a request was queued?
18. How does confused deputy occur when an orchestrator holds broad permissions?
19. How should CI build identities and release identities differ?
20. How must artifact digests be preserved across promotion?
21. How does policy mutation testing expose weak coverage?
22. How do you verify that a PEP actually enforces PDP decisions?
23. Which fields are needed in an audit event to investigate an unauthorized allow?
24. From which timestamp to which timestamp is revocation propagation time measured?
25. Which combinations should drive authorization test coverage?

## Reference Glossary

| Term | Meaning |
|---|---|
| **Authentication** | Verifying a principal's identity |
| **Authorization** | Deciding what a principal may do on which resource |
| **Principal/Subject** | User, group, service, or workload requesting an action |
| **RBAC** | Role-based access control |
| **ABAC** | Attribute- and context-based access control |
| **ReBAC** | Relationship-based access control |
| **PDP** | Policy Decision Point, where policies are evaluated |
| **PEP** | Policy Enforcement Point, where decisions are enforced |
| **PIP** | Policy Information Point, supplying trusted attributes |
| **PAP** | Policy Administration Point, managing policies |
| **IDOR** | Insecure Direct Object Reference, missing per-object permission checks |
| **Tenant isolation** | Isolating data and resources between tenants |
| **Least privilege** | Granting only the minimum required permissions |
| **Separation of duties** | Separating request creation and approval roles |
| **JIT access** | Temporary access granted on demand |
| **Break-glass** | Controlled, audited emergency access |
| **Workload identity** | Identity of an application/job when accessing resources |
| **Confused deputy** | Broadly privileged service tricked into acting outside a caller's authority |
| **Policy drift** | Actual policy diverging from managed policy |
| **Revocation propagation time** | Time from revocation until access is actually blocked |
| **False allow** | Request wrongly allowed under policy |
| **False deny** | Request wrongly denied under policy |

## Conclusion

**Testing authorization across users, teams, and environments** verifies that the IDP allows only valid principals to perform valid actions on valid resources within valid scopes and contexts. Successful authentication does not prove authorization. RBAC, ABAC, and ReBAC must combine with deny-by-default, object-level checks, tenant isolation, environment boundaries, least privilege, and separation of duties.

The test suite must span APIs, UIs, CLIs, CI identities, workload identities, and background workers, covering positive, negative, boundary, revocation, cache, approval, secret, and confused-deputy scenarios. Policy-as-code tests must pair with enforcement tests, audit evidence, staged rollouts, and runtime drift monitoring. In an **Internal Developer Platform**, tracking **false allows, revocation propagation time, cross-tenant isolation, audit completeness, and privileged CI exposure** enables platform teams to protect resources while keeping self-service workflows clear and usable.
