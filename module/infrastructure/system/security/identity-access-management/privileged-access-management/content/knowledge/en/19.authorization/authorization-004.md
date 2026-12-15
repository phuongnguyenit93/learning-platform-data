# Resource-Based Entitlements in PAM

## Lesson Objectives

In Privileged Access Management (PAM), a role like "operator" or "administrator" does not sufficiently describe access privileges. It is necessary to know what actions that role allows, on which assets, in which environment, and under which conditions.

A **resource-based entitlement** is a privilege or eligibility for privilege bound to an identified resource or governed resource scope. This design helps prevent a situation where someone maintaining one service gains access to every server, credential, or dataset in the same PAM system.

After this lesson, you can:

- Model access using subject, resource, action, scope, and conditions.
- Distinguish eligibility, declared entitlements, active grants, and effective privileges on targets.
- Design resource identifiers, inheritance relationships, and resource groups.
- Separate viewing, opening sessions, disclosing credentials, rotating, and managing policies.
- Control composite privileges, label changes, JIT granting, and revocation.
- Verify privileges at APIs, vaults, session brokers, and target systems.

Asset names, actions, profiles, and data models in this lesson are illustrative. They must be mapped to the enforcement mechanisms of a concrete system before deployment.

## 1. From "Who Has What Role" to "Who Can Do What Where"

Suppose Huy belongs to the payment application operations team. Huy needs to read logs and restart a service on host `payments-app-02`.

An overly broad privilege might be:

> Members of the operations team can use all production administrative accounts in the vault.

A resource-based entitlement might describe:

> Huy is eligible to request the payment service maintenance profile on the asset with ID `asset-2041`. Each use requires approval and a time-bounded grant. The profile allows only reading relevant logs and restarting that exact service.

Both descriptions may serve the initial need, but their blast radii differ greatly.

A conceptual model:

```text
Subject
  + action
  + resource/resource scope
  + conditions
  + authoritative source and lifecycle
  = an access relationship requiring governance
```

A resource can be a server, database, service, privileged account, vault secret, network device, or an administrative object of PAM itself.

Resources must be identified at a granularity appropriate to the work. Permission on a host should not accidentally include every service running on it if policy intends to separate them.

## 2. Terminology and Privilege Lifecycle

Usage of the term "entitlement" varies across products. In this lesson, distinguish the following states clearly:

| Concept | Meaning in Design |
|---|---|
| Eligibility | Subject is eligible to request or activate a category of privilege |
| Declared entitlement | A privilege relationship recorded by policy or configuration for subject and resource |
| Active grant | A specific issuance currently valid for a defined duration and scope |
| Effective privilege | Ability to perform operations at enforcement points and target systems |
| Residual privilege | Capability remaining after privilege should have ended |

Eligibility does not mean immediate access. An operations team member may be allowed to request maintenance but must still await approval and meet authentication conditions.

Conversely, a person may no longer hold eligibility in PAM yet still retain direct privileges on a target system due to an unremoved manual change. Therefore, PAM configuration and effective privileges must be reconciled.

### Example

```text
Belongs to payment operations group
    -> Eligible to request maintenance on payments-app-02
    -> Has an approved, properly scoped request
    -> Activates a 30-minute grant
    -> Opens session with restricted profile
    -> Expires or completes
    -> Removes temporary privileges and verifies
```

Configuring only the first step and pre-provisioning a non-expiring administrative account is not the same level of control as the sequence above.

## 3. Modeling Resources and Identifiers

### 3.1. Stable, Domain-Scoped Identifiers

A display name like `db-01` can appear across multiple environments or be reused. An IP address can also change or be reassigned to another asset.

A resource should have a stable identifier within its management domain, along with attributes used for decisions:

- Organization or tenant.
- Asset type.
- Environment such as production or testing.
- Service, unit, and owner.
- Infrastructure zone or scope to be distinguished.
- Sensitivity level and lifecycle status.
- Corresponding enforcement target, with governed mapping.

For example:

```yaml
resource:
  id: asset-2041
  tenant_id: organization-01
  type: application_host
  display_name: payments-app-02
  environment: production
  service_id: service-payments
  owner_group_id: group-payments-owners
  lifecycle_status: active
  target_binding_reference: target-binding-773
```

An identifier is only a reference basis. The system must still verify that the resource belongs to the right tenant and that the user holds permission on that resource.

If a host is decommissioned and a new host is created with the same name, clear rules are needed for identifiers and reapplying entitlements. Do not transfer privileges to a new asset simply because the name string matches.

### 3.2. Target Assets, Accounts, and Secrets Are Distinct Objects

One server can relate to multiple accounts; one account can be used across multiple servers; one secret can grant access to multiple services.

```text
Server A ---- admin account A ---- secret A
Server B ---- admin account B ---- secret B

Or a broader-risk design:

Server A ---+
            +---- shared account ---- one secret
Server B ---+
```

If a user is permitted to view a shared secret, they may be able to access both A and B, even though the PAM interface displays only A.

Therefore, entitlements on secrets must be evaluated according to the actual effective scope of the credential. Separate accounts or restrict usage paths when the goal is per-resource isolation.

Keeping secrets in a vault and brokering sessions instead of disclosing them can reduce credential-copying risks, but target account permissions and alternative access paths still need checking.

## 4. Separating Actions Instead of Granting One Generic "Access" Privilege

A single resource can have multiple actions with different impacts.

| Illustrative Action | Granted Capability |
|---|---|
| `view_metadata` | View permitted asset information |
| `request_access` | Submit a request to use a profile |
| `open_session` | Open a session via a controlled mechanism |
| `reveal_secret` | Display or retrieve credential value |
| `rotate_secret` | Request credential rotation |
| `restart_service` | Perform a restricted operation on a service |
| `edit_access_policy` | Modify access rules on the resource |
| `grant_access` | Grant or change privileges for others |
| `view_session_evidence` | View related logs or session recordings |

Do not infer that someone permitted to open a session can also view the password, or that someone permitted to use a secret can also rotate it.

Credential rotation can affect dependent applications. It is an impactful operational privilege requiring appropriate scope and workflow.

Permission to edit policies or grant access to others can be stronger than permission to use the asset, because it enables changing who gets access and under what conditions. Protect these administrative permissions separately.

### 4.1. Technical Profiles Must Match Actions

A profile named `service-restart-limited` only has value if the enforcement mechanism genuinely restricts to that exact service.

If PAM opens a host-wide administrative shell and the UI merely states "service restart only," actual scope remains overly broad.

Certain permitted tools or commands can spawn other programs, replace executables, or create privilege escalation paths. Verifying executable capabilities—not just role names—is required.

### 4.2. Do Not Grant Evidence-Viewing Permissions by Default

Session recordings may contain secrets or sensitive data. Someone permitted to administer a server does not automatically need permission to view everyone else's recordings on that server.

Separate asset usage, monitoring, and evidence administration per organizational responsibilities.

## 5. Choosing Resource Scope: Direct, Group, or Inheritance

### 5.1. Direct Assignment per Resource

This approach is easy to explain: a principal or group is bound to a specific asset.

The advantage is clear scope. The limitation is that configuration volume can grow large if infrastructure changes frequently.

Processes are needed for new assets, ownership transfers, and decommissioning. Otherwise, direct privileges can accumulate into hard-to-manage exceptions.

### 5.2. Resource Groups

Assets can be grouped by service or another governed criterion—for example, application hosts for the payment service.

Distinguish two models:

- **Static set:** entitlement applies to a fixed list of resources.
- **Dynamic set:** entitlement applies to resources matching criteria at evaluation time.

With dynamic sets, adding an asset or changing a label can grant additional privileges without editing the entitlement. Thus, whoever can edit membership or labels also controls part of the privilege scope.

Do not let a subject tag an asset as "owned by my team" and thereby gain privileged access to that asset.

### 5.3. Inheritance Along a Resource Tree

For example:

```text
Organization
└── Production
    ├── Payment Service
    │   ├── payments-app-01
    │   └── payments-app-02
    └── Reporting Service
        └── reports-app-01
```

An entitlement at the "Production" node can have a far broader impact than at the "Payment Service" node if the model uses inheritance.

It must be stated clearly:

- Which actions are inherited.
- Which child resources are in scope.
- How direct and inherited permissions combine.
- How deny rules or exceptions take effect.
- Whether adding a new resource to the tree automatically cascades privileges down.

Not every product has the same precedence rules. Verify actual behavior rather than assuming a "deny" always overrides every privilege source.

### 5.4. Approve a Static Set or Allow Dynamic Scope?

An owner may approve exactly three hosts for maintenance. If by activation time the dynamic group has grown to five hosts, the two new hosts should not be assumed covered by the old decision.

One can choose a design matching the objective:

- Snapshot the asset list at approval time for the specific task.
- Allow clearly defined dynamic scope, with change-controlled membership processes.
- Require re-evaluation or additional approval when scope changes.

What matters is that approvers and enforcement mechanisms share the same understanding of scope.

## 6. Entitlement Templates and Time-Bounded Grants

### 6.1. Request-Condition Entitlement

```yaml
entitlement:
  id: ENT-304
  subject:
    type: governed_group
    id: group-payments-operators
  tenant_id: organization-01
  resource_scope:
    type: explicit_resources
    resource_ids:
      - asset-2041
  eligibility:
    actions:
      - request_access
    requested_profile: service-restart-limited
  activation_requirements:
    approval_policy: production-maintenance
    authentication_profile: privileged-human-strong
    managed_device_required: true
    maximum_duration_minutes: 30
  owner_reference: group-payments-owners
  status: active
```

This template does not immediately grant restart privileges. It describes who can request that privilege category and the conditions for activation.

### 6.2. Grant for a Single Use

```yaml
grant:
  id: GRANT-615
  entitlement_reference: ENT-304
  beneficiary_id: person-041
  tenant_id: organization-01
  resource_id: asset-2041
  effective_profile: service-restart-limited
  approval_reference: APPROVAL-442
  request_reference: REQ-510
  request_version: 2
  starts_at: "2026-12-06T20:00:00+07:00"
  ends_at: "2026-12-06T20:30:00+07:00"
  access_path: controlled_session
  credential_disclosure: false
  status: active
```

This is illustrative data, not a product schema. The 30-minute duration is an assumption of the scenario.

Grants must be bound to subject, resource, profile, and request revision. When changing resources or expanding privileges, re-evaluate against policy; do not reuse an old decision out of scope.

Withdrawal of the source entitlement while a grant is active must also be handled. Policy must specify the effect on existing grants and corresponding revocation mechanisms.

## 7. Computing Effective Privileges from Multiple Sources

A person can receive privileges directly, through groups, through inherited roles, JIT grants, and pre-existing permissions on target systems.

If you examine only a single entitlement in isolation, you may miss composite privileges:

- One group permits reading secrets.
- Another group permits opening direct connection paths.
- Combined, the user can access assets outside controlled sessions.

Total execution capability must be inspected, not only individual configuration lines.

An illustrative decision model for a JIT flow:

```text
Allow the action when:
  identity and session are valid
  AND subject is within governed eligibility scope
  AND resource/action is within an appropriate entitlement
  AND grant, approval, and time meet requirements
  AND authentication, device, and risk conditions are satisfied
  AND no prohibitive policy condition exists
  AND the enforcement point can apply mandatory restrictions.
```

This is this lesson's model, not a universal permission-combining algorithm across all platforms. One must know how the real product handles allows, denies, inheritance, and evaluation errors.

### 7.1. Target Privileges Can Exceed the PAM Profile

If the account used for execution holds host-wide administrative privileges, restrictions in the PAM interface may not suffice. Users can create accounts, tokens, or tasks persisting after the session if permitted to run those operations.

Combine gateway restrictions with least-privilege target execution where the platform supports it. Where technical limitations exist, document risks and verifiable compensating controls explicitly.

### 7.2. Privileges That Create Privileges

An entitlement allowing policy modification, adding group members, changing owners, or creating credentials can indirectly open other privileges.

Effective privilege evaluation must inspect these administrative actions, not only asset login permissions. Anyone able to alter conditions to grant themselves access must be controlled through segregation of duties or appropriate mechanisms.

## 8. Where to Enforce to Prevent Bypass

A functional model may consist of:

- **Policy Decision Point:** evaluates subject, resource, action, and conditions.
- **Attribute Sources:** supply asset, group, device, approval, and privilege state information.
- **Enforcement Points:** API, vault, session broker, agent, or target system that actually allows or blocks the operation.

A permit decision may include conditions like session recording, using a restricted account, or withholding credentials. If the enforcement point cannot satisfy mandatory conditions, it should not execute as a fully compliant access.

### 8.1. Per-Object Checks at the API

Do not trust a resource ID from the browser simply because it appeared in a previously displayed list.

Every request must identify the subject and check the exact resource, tenant, action, and conditions. Users must not be able to swap an ID in the URL or request body to touch another asset.

Paths, parameters, and request payloads must be normalized to the same object. If different sources point to different resources, do not let validation check A while execution uses B.

Merely hiding UI buttons does not constitute server-side authorization control.

### 8.2. Lists, Searches, and Bulk Operations

Asset lists, search results, and exported data must be filtered by appropriate permissions. Total counts or error details can also leak out-of-scope assets, so responses must be designed carefully.

For bulk operations, check every resource and define how partial unauthorized items are handled: reject the whole batch or execute only the explicitly documented valid subset.

Do not check permission on one resource and apply it to the entire submitted list.

### 8.3. Access Paths Outside PAM

If users can retrieve the same credential and log in directly, PAM entitlements do not control the whole path.

Review network segmentation, direct accounts, other support tools, and target permissions. An emergency exception may exist by design, but it must have its own scope and accountability.

## 9. Entitlement Lifecycle and Revocation

### 9.1. Creation and Modification

Entitlements need owners, purpose, scope, authoritative source, and review conditions. Sensitive production privileges should be handled according to organizational risk level and policy.

Changes affecting scope include:

- Adding subjects or groups granted eligibility.
- Adding actions or changing profiles.
- Expanding direct resources, inheritance trees, or dynamic selection rules.
- Changing environment or asset sensitivity level.
- Relaxing authentication, approval, or duration conditions.
- Changing mappings from logical resources to accounts or execution targets.

Examine changes in both entitlements and indirect data that determines scope. An asset tag may be business data while simultaneously serving as an authorization input.

### 9.2. Effective Privilege Reviews

Owners must assess who still needs access and what privileges actually exist.

Do not merely send a list of role names to click confirm. Review records should display resources, actions, privilege sources, grant status, inherited privileges, and noteworthy exceptions.

Reviews can prioritize broad privileges, unused privileges, unowned privileges, HR team transfers, or discrepancies between PAM and targets. Unused privileges do not automatically prove immediate deletion is warranted, but their rationale must be verified.

### 9.3. Multi-Layer Revocation

| Layer | What Must Be Handled |
|---|---|
| Eligibility and source entitlement | Block new requests or activations outside scope |
| Existing grants | Cancel or allow to conclude per defined policy |
| PAM sessions | Block new opens, reconnects, or terminate sessions when needed |
| Target privileges | Remove temporary groups, roles, or accounts created by issuance |
| Credentials | Invalidate or rotate per secret type and dependencies |
| Residual state | Check tokens, target sessions, jobs, and newly created access mechanisms |

Changing a password does not guarantee terminating already-authenticated sessions. Disconnecting the broker also does not automatically undo changes or stop all processes on the target.

Do not strip all privileges of an account simply because one grant expired. One must know which privileges that grant created versus which legitimately existed from other sources.

When multiple grants share a group or role relationship, ownership and timing management are required so revoking one grant does not break another valid grant. A delayed revocation task also must not accidentally remove privileges of a newer grant.

### 9.4. Reconciling Manual Changes and Residual Privileges

PAM may record a grant as expired while the target system still retains the role. Mechanisms to read state or execution evidence are needed to detect this.

Cases to classify:

- Valid and active privilege.
- Expected privilege not yet provisioned successfully.
- Expired privilege still present on the target.
- Direct privilege lacking a corresponding record.
- Target privilege broader than approved mapping.

Do not treat a "revoked" workflow status as sole proof that revocation is complete.

## 10. Practical Scenario: Payment Service Maintenance

### 10.1. Context

Huy belongs to `group-payments-operators`. The task is reading logs and restarting a service on `asset-2041` in the production environment.

Asset `asset-3082` of the reporting service is out of scope. A test host sharing the same display name as a production host is also not treated as the same resource.

Desired design:

- Huy can request the maintenance profile for `asset-2041`.
- Approval is required per production policy.
- Grant lasts at most 30 minutes within the work window.
- Session uses a restricted account without credential disclosure.
- Access to other services or editing PAM policies is disallowed.
- Completion must check temporary privileges and related sessions.

### 10.2. Decisions per Request

| Request | Expected Outcome |
|---|---|
| View permitted metadata of asset-2041 | Per granted visibility permission |
| Submit maintenance profile request for asset-2041 | Allow request if eligibility is valid |
| Open session before approval | Not yet permitted |
| Open session with valid grant and time | Permitted with mandatory restrictions |
| Reveal target account password | Denied due to lacking disclosure entitlement |
| Change ID to asset-3082 in API | Denied per resource and action |
| Edit policy to self-add privileges | Denied as a separate administrative privilege |
| Continue or reopen after grant expires | Handle per revocation policy, do not auto-extend |

### 10.3. Variant: Adding a Host to a Dynamic Group

The owner adds `asset-2042` to the payment service asset group.

If eligibility is designed via dynamic groups, Huy may become eligible to request on the new asset. However, the existing grant strictly for `asset-2041` does not automatically expand to `asset-2042`.

If one approval authorizes the entire dynamic group, that condition and membership change control must be stated explicitly. Do not infer it merely because both hosts carry the same tag.

### 10.4. Variant: Credential Usable on Out-of-Scope Assets

Inspection reveals the target account on `asset-2041` shares the same credential as another host. If Huy obtains that credential or can open connections from the approved host to another host, actual scope may exceed design.

Evaluate practical usability, separate credentials or accounts where appropriate, restrict pathways, and re-verify session mechanisms. Showing only one asset in the UI does not resolve the underlying credential relationship.

### 10.5. Variant: Revocation Failure

The grant expires at 20:30; the broker disconnects, but the task removing the temporary role on the target host fails.

Status must reflect that part of revocation remains incomplete. Alerts, a handler, and subsequent verification are needed. Do not simply mark "closed" because the time window ended.

If background jobs exist, assess their impact separately. Revoking login privileges does not automatically stop tasks already spawned.

## 11. Evidence to Retain

A reconcilable chain:

```text
Identity and groups at the relevant time
    -> Entitlement and scope version
    -> Request + approval
    -> Grant for specific person/resource/profile
    -> Decision at enforcement point
    -> Actual privileges or session on target
    -> Revocation and verification results
```

Useful data includes:

- Subject, tenant, resource, and action identifiers.
- Direct, group, or inherited privilege sources.
- Policy version, profile, and target account mapping.
- Approved resource list or applied dynamic set criteria.
- Timestamps, approvals, and grant states.
- Session IDs, execution accounts, and related target events.
- Changes to groups, tags, owners, or scope configurations.
- Revocation outcomes, errors, and follow-up handling.

Do not store credential values in permission records. Evidence may contain infrastructure details or sensitive data, so apply appropriate access control and retention periods.

When auditing the past, do not use the current resource tree or current membership to assume the scope of an old grant. Retain sufficient historical data to explain scope at decision and usage times.

## 12. Verifying Resource-Based Entitlements

Execute within authorized environments and scopes.

| Test | Expected Outcome |
|---|---|
| Same asset name in two environments | Decision based on exact resource identifier and domain |
| Swap resource ID in URL or body | Cannot access out-of-scope object |
| Submit ID belonging to another tenant | Denied by server-side check |
| Path and body reference two different assets | Do not validate A and execute on B |
| Have eligibility without required grant | Cannot use special privileges yet |
| Permitted to open session without reveal permission | Credential is not received |
| Restricted profile attempts broader action | Constrained by actual enforcement mechanism |
| Add resource to dynamic group | Takes effect per design, does not widen static grant |
| Edit tag to bring asset into scope | Change is controlled and evidenced |
| Broad privilege coming from another group | Detected in composite privilege assessment |
| Bulk operation with one out-of-scope resource | Handled per defined all-or-nothing or partial rule |
| Direct API call bypassing UI | Entitlement and conditions still checked |
| Grant expires while session is open | Defined termination policy enforced |
| Two overlapping grants share a target role | Revoking one grant does not break valid privileges of the other |
| Delayed grant or revocation task | Does not recreate old privileges or wrongly delete new ones |
| PAM reports revoked but target retains role | Discrepancy detected and handled |
| Asset recreated with old name | Does not auto-inherit privileges outside lifecycle rules |

A failing test must lead to fixing configuration, enforcement mechanisms, or verifiable scope limits. Do not merely rename a profile to give the impression that privileges are narrower.

## 13. Common Mistakes

**Binding privileges to display names.** Names can collide or be reused; stable, properly scoped identifiers are required.

**Using a single "access" permission for all actions.** Opening sessions, disclosing secrets, rotating, and editing policies have different impacts.

**Treating group membership as an active grant.** Eligibility to request does not mean immediate use.

**Forgetting inherited privileges or overlapping groups.** Effective privileges can be broader than individual entitlements.

**Treating asset tags as security-irrelevant data.** If tags select privilege scope, modifying tags can grant access.

**Restricting in UI without API checks.** Resources must be checked at enforcement points.

**Limiting resources in PAM while disclosing shared credentials.** A secret's access reach can exceed what is displayed.

**Revoking only the grant record.** Related privileges, sessions, and target state must be reconciled.

## 14. Self-Check

1. Why is an "operations" role insufficient to describe an entitlement?
2. How does eligibility differ from an active grant?
3. Can someone permitted to open a session automatically view the password?
4. Why can changing tags or resource group membership be a security change?
5. Does a grant for asset A automatically apply to asset B newly added to a group?
6. What must be checked when a secret works across multiple hosts?
7. Why must composite privileges across multiple groups and sources be evaluated?
8. Is PAM reporting successful revocation enough to prove the target host holds no remaining privileges?

### Suggested Answers

1. Resource, action, scope, and usage conditions are also needed.
2. Eligibility permits requesting or activating under conditions; a grant is a specific active issuance.
3. No. Those are two actions requiring separate permissions.
4. Because they can determine which assets fall within entitled scope.
5. Not automatically. It depends on the grant scope and designed approval model.
6. Actual authentication scope, copyability, access paths, and related account permissions.
7. Individual privileges can combine into broader capabilities or create bypass paths.
8. Not enough. Execution evidence and checks of remaining privileges, sessions, or state on the target are needed.

## Conclusion

Resource-based entitlements clarify which subject may request or perform which action on which asset, under what conditions and duration. The model's value lies in accurate resource identification, bounded actions, and control over composite privilege sources.

In PAM, that model must connect to approvals, JIT/JEA, vaults, sessions, and effective privileges on targets. When both granting and revocation have reconcilable evidence, described privilege scope can match actual execution capabilities in the system.
