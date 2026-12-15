# Vault Access Policy

A **vault access policy** is the set of rules defining which operations an identity may perform on which objects in the vault, under which conditions. In Privileged Access Management (PAM), policies protect credentials for administrative accounts, service accounts, and sensitive infrastructure, while controlling the capabilities to issue, use, modify, and manage those credentials.

This lesson belongs to the **Vault** chapter and combines entitlement inventory, least privilege, just-in-time (JIT) access, operation restriction, credential rotation, session monitoring, and evidence retention for auditing and incident response. The focus is on designing explainable, verifiable permissions suited to both human administrators and workloads.

A policy allowing only reading a single secret can still lead to massive administrative privileges if that secret logs in as an all-powerful account. Therefore, design must account for both vault permissions and the effective privileges the credential unlocks on target systems.

After this lesson, you will be able to:

- Distinguish authentication, vault authorization, and authorization on target resources.
- Model policies by subject, resource, operation, and conditions.
- Separate permissions to read, use, issue, rotate, and administer policies.
- Identify effective permissions, indirect privileges, and limits of revocation.
- Build example policies along with verification scenarios and required evidence.

## 1. Where Does Policy Sit in the Access Flow?

A credential access flow can be described as follows:

```text
Identity → Authentication → Request Context → Policy Evaluation
                                                 ↓
                                          Allow or Deny
                                                 ↓
                                   Read, Use, or Issue Credential
                                                 ↓
                               Authentication and Authorization on Target
```

Three decisions to keep distinct:

| Decision | Question to Answer | Example |
|---|---|---|
| Authentication | Who or which workload is sending the request? | Human via IdP; workload with valid identity proof |
| Vault authorization | What is that identity permitted to do with vault objects? | Only obtain credentials for one production application |
| Target authorization | What can the issued credential or identity actually do? | Read only one dataset, not administer the entire database |

MFA increases assurance during user authentication, but it does not narrow the scope of secrets that user can read. Conversely, a very narrow vault policy cannot fix an overly privileged target account.

A session proxy can enable using credentials without users receiving values directly, if supported by the solution. That capability still requires policies for session initiation, target-side permissions, and activity logging; simply storing a secret in a vault does not mean every session using that secret is monitored.

## 2. Four Components of an Access Rule

A useful mental model is:

```text
Subject + Resource + Operation + Conditions → Decision
```

### 2.1 Subject: Which Identity Is Evaluated?

A subject may be a user, group, workload, session broker, or rotation worker. Use an authenticated, reliably mapped identity rather than a username self-supplied by the client.

Attributes commonly evaluated include stable identifier, groups, identity type, workload environment, and authentication source. A claim or label is valid for authorization only when the system knows who can issue or modify it.

For example, a policy allowing any workload labeled `environment=production` is dangerous if the workload itself can set that label. Attribute provenance and attribute-modification rights must lie inside the trust model.

### 2.2 Resource: Which Object Is Protected?

A resource may be a secret, version, metadata, dynamic credential role, folder, namespace, authentication config, or policy document.

A reference needs sufficient context to avoid environment confusion:

```text
Vault: primary-pam
Namespace: prod-payments
Object: databases/orders/application-runtime
```

These names illustrate structure only, not mandatory syntax. If the product provides stable IDs, understand how IDs and paths behave when objects are renamed or moved.

### 2.3 Operation: What Permission Is Granted?

Do not collapse everything into a single "access" permission. Reading metadata, retrieving secret values, issuing dynamic credentials, using via a broker, and modifying policies carry different consequences.

### 2.4 Conditions: When Is Permission Valid?

Conditions may involve time, approval, MFA, target resource, or workload context. Only rely on conditions the system can collect, verify, and enforce.

Source address or network zone can help restrict access, but cannot replace identity. Multiple subjects may share a single NAT address; an IP address does not prove a request came from the right application.

## 3. Separating Operation Groups with Different Risks

| Operation Group | Meaning | Points to Control |
|---|---|---|
| List, search, read metadata | Discover objects and descriptive info | Can expose account names, endpoints, and infrastructure structure |
| Read current value | Retrieve credential or secret | Value can be copied and used outside the vault |
| Read old versions | Retrieve historical data | Old credentials or sensitive info may still hold value |
| Use via broker | Let a service use a credential on the requester's behalf | Meaningful separation from reads only if all value-retrieval paths are controlled |
| Issue dynamic credential | Create an identity, token, or credential from a role | Issuance role must bound privileges, resources, and lifetime |
| Create or update object | Add or change data, metadata | Can alter resource references or mislead consumers if unrestricted |
| Rotate | Change credential on target and update management state | Requires proper permissions across vault, workflow, and target resource |
| Delete, restore, destroy versions | Impact data and recoverability | Can cause loss of access or resurrect old credentials |
| Manage policies and identities | Change who has access | Can lead to self-granting rights and indirect secret access |
| Export, backup, restore | Take data out or restore data | Must evaluate scope across all data and related decryption material |

Permission names and operation granularity depend on the product. This table is an analytical model; you cannot drop these group names straight into an arbitrary engine and treat a policy as enforced.

A workload that knows the exact secret it needs usually does not need permission to search the entire namespace. However, if the UI or API requires an extra metadata operation, grant that exact operation rather than expanding to whole-tree read permissions.

## 4. Least Privilege and Effective Permissions

### 4.1 Start from the Job to Be Done

For each subject, define the job, object, operation, duration, and accountable party. For example:

```text
Subject: production order-processing workload
Job: connect to the orders database
Object: the application's own runtime credential role
Operation: obtain credential per the defined role
Duration: bounded per platform- and application-supported lifecycle
Not needed: policy management, listing other secrets, selecting admin roles
```

"Not needed" here is a design requirement to translate into policy and verify; it does not automatically create a deny rule in a product.

### 4.2 Account for Every Permission Source

An identity may receive permissions through multiple groups, roles, direct policies, folder inheritance, parent namespaces, or system-wide admin privileges. Effective permissions must be evaluated across the union of all those sources.

Verify the engine's combination model:

- Are allow permissions additive or bounded by another layer?
- How are explicit deny rules evaluated, if supported by the product?
- Are parent permissions inherited down to children?
- Do any special privileges bypass parts of regular evaluation?
- If context is missing or policies fail to load, how are requests handled?

Do not assume "deny always wins" or "most specific policy always wins" across all solutions. The goal is default-deny when no valid basis to allow exists, then expressing that goal using the system's real mechanics.

### 4.3 Wildcards and Rights to Future Resources

A policy allowing an entire tree can cover secrets created in the future. Risk is not limited to what happens to sit in the folder today.

Understand whether matching is based on path segments, prefixes, or other rules. Permissions for `payments` must not accidentally cover `payments-archive` due to overly simplistic matching. Data paths, metadata, versions, and admin operations may also use different API scopes.

With ABAC, inspect who can edit labels or resource owners. If they can alter attributes so an object matches a broad policy, labels no longer provide the intended boundary.

## 5. Indirect Privileges and Separation of Duties

Someone without direct secret-read rights may still reach secrets or privileges through other capabilities:

- Modifying policies or memberships themselves to grant additional permissions.
- Creating tokens, roles, or authentication methods with higher privileges.
- Altering broker, plugin, or connector configurations to process data outside design.
- Modifying target metadata so a service sends credentials to the wrong resource.
- Exporting or restoring data via platform administration privileges.
- Obtaining keys or interfering with components authorized to decrypt data.
- Disabling audit to reduce detectability.

For example, if a rotation worker blindly trusts a user-editable endpoint field, it could connect to the wrong target while using sensitive credentials. Therefore, rights to edit resource metadata, target host identities, and target-verification mechanisms also require protection.

### Reference Separation of Responsibilities

| Role | Responsibility | Separation Points to Verify |
|---|---|---|
| Resource owner | Define needs and legitimate users | Cannot turn business requests into vault-wide admin rights |
| Policy designer | Author rules and scopes | Sensitive permission changes follow controlled review |
| Approver or publisher | Review and put policies into effect | Prevent one person from requesting, enabling, and erasing traces |
| Session operator | Perform approved tasks | Not inherently allowed to read credentials or edit policies |
| Rotation worker | Rotate credentials per workflow | Does not manage every object or every identity |
| Auditor | Read evidence per responsibility | Does not need to read secret values just to confirm access occurred |

Separating by role name alone is insufficient. If a role can still self-elevate through another mechanism, treat it as a high-impact administrative privilege. Any remaining platform or emergency privileges must be documented, protected, and clearly audited.

## 6. Policies for Humans, Brokers, and Workloads

### 6.1 Administrators

Humans should be identified by individual identities, mapped via appropriate groups or roles. High-risk requests may require MFA, justification, change ticket IDs, and approval before receiving time-bound access.

If work can go through a session broker, prefer granting usage of the right target account rather than always revealing the password. However, with very high target privileges, a user can still access other data or components within the session; never promise a broker eliminates all credential exposure possibilities.

### 6.2 Session Brokers or Proxies

A broker's service identity only needs access to the set of credentials it serves. Requests to fetch or use credentials must be bound to the user, resource, approved grant, and session ID.

Policies must restrict users from passing an arbitrary different secret reference into the broker. A service holding broad read rights that trusts any parameter from clients can become an access proxy for unauthorized parties.

### 6.3 Workloads

Workloads require verifiable machine identities, separated by service and environment. Never share a single all-powerful vault token across all applications simply because they run in the same cluster.

When using federation or platform identity attestation, bind issuer, subject, audience, and conditions supported by the actual mechanism. Identify who can change workload configuration or executable code, because that person can exercise the workload identity's capabilities.

Bootstrap credentials used to authenticate to the vault also have their own lifecycle. If a static token or secret must be used, protect it, scope its permissions, and handle rotation; never embed it in source code or machine images for deployment convenience.

### 6.4 Rotation Workers

Workers need permission to execute defined workflows on specific accounts. Permission to update a secret value in the vault does not grant the worker permission to change the password on the target; conversely, a worker may succeed on the target yet fail to record the new state in the vault.

Protect worker identities, restrict managed accounts, and track indeterminate jobs. Never grant permissions to edit all policies or access all namespaces merely to avoid scoping configuration.

## 7. JIT, Durations, and Revocation

### 7.1 Different Lifetimes

| Lifetime | What Is Bounded |
|---|---|
| Request or approval window | When the user is permitted to perform the work |
| Vault access token TTL | When the token can submit accepted requests |
| Grant or membership duration | When an identity holds the access capability |
| Issued credential TTL or lease | Lifetime of the credential or privilege on the target system per real mechanism |
| Administrative session duration | How long an established session may continue |

These lifetimes must be coordinated. If a request expires after 30 minutes, yet the user can fetch a new credential with a longer validity in the final minute, effective access can exceed the approved window.

Renewing a token or lease is also an operation requiring policy. Never permit indefinite renewal solely because the identity authenticated earlier.

### 7.2 Revocation at the Vault Does Not Complete Every Layer

Distinguish:

1. Blocking new requests to the vault.
2. Blocking issuance or renewal of new credentials.
3. Invalidating already-issued credentials on the target.
4. Terminating active sessions or handling in-flight tasks.

Revoking a vault token does not invalidate a copied password. For dynamic credentials, revoking a lease only invalidates the credential on the target if the integration mechanism succeeds; verify the outcome.

Changing a password or expiring a credential also does not automatically close already-authenticated connections. Processes, database sessions, or background tasks may require dedicated actions per target-resource capabilities.

### 7.3 Identity and Policy Latency

Removing someone from a group at the identity source may not take effect immediately on existing tokens, sessions, or caches. Understand whether the system evaluates membership at login or on every request, how caches refresh, and emergency revocation options.

Never quote a guaranteed revocation time based solely on a single layer's TTL config. Verify the actual path from permission change to new requests and running sessions.

## 8. Policy Example for a Payments Service

Suppose there are three parties:

- Workload `orders-runtime-prod` needs a scoped credential for the orders database.
- Group `payments-operators` needs to open maintenance sessions to an application host during an approved window.
- Worker `payments-rotator` manages credentials for a designated account.

### 8.1 Authorization Intent

| Subject | Resource | Granted Capability |
|---|---|---|
| Runtime workload | Application's runtime credential role | Obtain credentials matching a constrained profile; cannot pick admin profiles |
| Operations team | Application host maintenance account | Use via broker when conditions and window are valid |
| Rotation worker | Managed credential object | Execute credential-change and reconciliation workflow |
| Audit team | Audit records for payments scope | Read necessary evidence; cannot read secret values |

### 8.2 Illustrative Configuration Model

This expresses intent, not the policy language of a specific vault product:

```yaml
access_policy_model:
  namespace: prod-payments
  default_decision: deny
  grants:
    - subject_reference: orders-runtime-prod
      resource_reference: dynamic-credentials/orders/runtime-profile
      operations:
        - request_dynamic_credential
      constraints:
        credential_profile_fixed: true
        lifetime_bounded_by_profile: true
    - subject_reference: payments-operators
      resource_reference: servers/payment-api-01/maintenance-account
      operations:
        - use_via_session_broker
      conditions:
        approval_required: true
        mfa_required: true
        justification_required: true
        maximum_access_minutes: 30
    - subject_reference: payments-rotator
      resource_reference: databases/orders/managed-service-account
      operations:
        - execute_managed_rotation
    - subject_reference: payments-auditors
      resource_reference: audit/payments-access
      operations:
        - read_audit_evidence
```

These fields and operations must be translated into real mechanisms. A product may not support the same condition bindings or permission splits. Identify clearly which component checks approvals, which enforces duration, and which issues or revokes credentials.

### 8.3 Limits on Target Resources

The runtime profile should grant only the database privileges the application needs. A profile granting a full database admin account still poses major risk even if the workload cannot read any other secret.

Maintenance accounts also require minimal privileges and action-restriction mechanisms where appropriate. JEA or a constrained management endpoint on the target does not materialize automatically from `use_via_session_broker` in the example.

The worker needs target privileges to rotate credentials, but should not administer accounts outside its assigned set. If technical constraints force using a broader underlying identity, document the risk and harden that usage path.

## 9. Policy Lifecycle

### Step 1: Gather Requirements and Inventory Current Rights

Identify subjects, jobs, resources, existing effective permissions, and accountable owners. Also document credentials used outside the vault or exceptions that could undermine intended controls.

### Step 2: Author the Narrowest Rule Meeting the Job

Choose specific operations and scopes; define durations, conditions, and missing-context behavior. Protect attributes trusted by policy, including owners, labels, and resource references.

### Step 3: Review Impact and Indirect Privileges

Check wildcards, inherited rights, token-minting abilities, policy edits, exports, and identity administration. Determine which additional objects the policy will cover as the resource tree grows.

### Step 4: Verify Before Broad Rollout

Use representative identities and test objects to verify permitted actions, actions that must be denied, and missing or invalid condition cases. Test APIs and related functional paths, not just the primary UI.

### Step 5: Publish Under Change Control

Attach version, actor, justification, and approval references per process. Roll out per appropriate scope, monitoring access errors and continuity of necessary operations.

### Step 6: Review and Revoke

Reconcile with resource owners, personnel changes, workload lifecycles, and usage events. Unused permissions may be redundant or meant for periodic jobs; verify before removing.

Policy rollback also requires security review. Restoring an older version can reinstate overly broad permissions or rights revoked due to an incident; never automatically revert old configs simply to stop request errors.

## 10. Verifying Allowed and Denied Permissions

In an authorized test environment, construct a matrix of identity, context, resource, operation, and expected outcome. The scenarios below are practical guidelines, not test results from a specific system.

| Scenario | What to Confirm |
|---|---|
| Workload obtains credential with valid profile | Succeeds with designed privileges and lifetime |
| Workload selects a different admin profile | Cannot escalate privileges via request parameters |
| Non-production identity accesses production resource | Denied by authorization mechanism |
| Operator lacks required approval or MFA | Cannot use credential or open corresponding session |
| Broker user invokes read/export functions | Cannot extract values via paths outside design |
| Read metadata, history, or old versions | Rights match separately decided scope |
| Similar resource name or switched namespace | Does not inadvertently match granted resource's policy |
| Add a new child object | Inheritance and wildcards do not expand unexpectedly |
| Edit labels or metadata affecting policy | Only authorized subjects can alter trusted attributes |
| User removed from group uses an old token | Revocation behavior matches published mechanism and bounds |
| Token or lease expires | New requests, renewals, and target activity handled properly at each layer |
| Worker requests rotation of out-of-scope account | Denied with an event sufficient for investigation |
| Policy admin self-grants extra rights | Blocked or routed through designed sensitive controls and audit |

Deny checks must confirm no unintended side effect occurred on the target. A client error message is insufficient if a background job already created an account or changed privileges before returning the error.

Tests should use dummy data and minimal impact. There is no need to destroy real objects to prove a destructive privilege is restricted.

## 11. Auditing and Monitoring Policies

### 11.1 Data Needed to Explain a Decision

A useful access event may include:

- User or workload identity and authentication source.
- Namespace, object ID or reference, and operation type.
- Timestamp, request ID, and session or lease ID if applicable.
- Allow/deny decision, execution outcome, and reason within allowed logging scope.
- Policy reference or policy version when provided by the system.
- Related approval request, broker session, or rotation workflow.

Not all engines return the same level of explanation. Know which parts evidence can prove, supplementing correlation at the control layer or target resources when needed.

Never log secret values, tokens, private keys, or sensitive response bodies. Metadata and paths must also be protected according to sensitivity.

### 11.2 Changes Requiring Attention

Useful alerts include wildcard expansions, adding highly privileged groups, creating new auth methods, minting broad tokens, extending lifetimes, modifying workload trust, disabling audit, and unusual spikes in denied requests.

Also track granted rights lacking an owner, overdue JIT revocations, and incomplete rotation jobs. A dashboard counting only allowed requests does not reflect policy correctness.

### 11.3 Protecting Evidence from Monitored Subjects

Permissions to view logs, alter audit configuration, and delete evidence must be reviewed separately. If the same subject can open access for themselves and delete all events, accountability is undermined.

Use appropriate storage and integrity-protection mechanisms, and verify evidence readability. Policy backups and restores must also be tracked because they can bring old permissions back into force.

## 12. Incident Handling and Unavailable Dependencies

### 12.1 When an Identity Is Suspected Compromised

A reference response flow includes:

1. Identify affected identities, tokens, objects, and timeframe from available events.
2. Block further grants or credentials; revoke related tokens and grants per system capabilities.
3. Determine which credentials were issued or potentially read; rotate or revoke on targets as needed.
4. Inspect active sessions, leases, processes, and jobs, not merely new requests at the vault.
5. Preserve evidence and investigate changes to policies, identities, metadata, or audit configuration.
6. Recover using verified identities and permissions, then re-verify access scope.

Response scope depends on real capabilities and evidence. Disabling an account in the IdP is insufficient if vault tokens, target credentials, or sessions remain usable.

### 12.2 When IdP, Policy Engine, or Vault Fails

Without a valid basis to allow a new request, never drop mandatory conditions just to keep responses flowing. Define separate behavior for new requests, already-open sessions, currently valid credentials, and revocation jobs.

If the system permits using cached decisions or credentials, bound scope and duration, protect cached data, state potential revocation latency, and define stop conditions. Never auto-renew permissions when contact with the authoritative source is lost.

### 12.3 Emergency Access

Break-glass requires explicit identity, purpose, scope, activation conditions, and usage evidence. When used to recover the vault, that path must function during the designed failure scenarios, avoiding circular dependencies on the failing component itself.

Post-use, reconcile actions, revoke privileges, and rotate credentials per procedure. High-impact emergency rights remain part of entitlement inventory, not permanent unmonitored exceptions.

## 13. Handover and Maintenance Criteria

A policy set is ready for operations when it can be explained and verified:

- Which job each grant serves, who owns it, and what its scope is.
- How identities, attributes, and context trusted by the engine are protected.
- That read, use, issuance, rotation, and admin operations are separated per product capabilities.
- Effective permissions across all groups, inheritance, and indirect admin paths have been evaluated.
- Lifetimes, renewals, and revocations are handled across vault, target credentials, and sessions.
- Valid rights and denied rights have appropriate verification evidence.
- Audit, failure handling, rollback, and break-glass have clear operational owners.

Policies must be reviewed whenever resources, workloads, user groups, or trust models change. The operational objective is preserving accurate least-privilege delivery, limiting blast radius upon identity compromise, and tracing privilege usage from the vault through to target systems.
