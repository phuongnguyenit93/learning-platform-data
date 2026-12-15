# Managed identity

## 1. Objectives and scope

In a multi-service system, applications often need to call databases, read configurations, retrieve secrets from a vault, or perform infrastructure administrative tasks. If each application holds a long-lived administrative password, the organization must simultaneously solve many problems: secret distribution, storage, rotation, revocation, inventory, and tracing which human or process used it.

Managed identity is one way to reduce an application's direct credential management workload. The platform provides an identity for the workload and a mechanism to obtain corresponding tokens. Operations teams still must decide **what that identity can do, on which resources, who can use it, and when permissions must end**.

This lesson places managed identity within service account management and Privileged Access Management (PAM). After this lesson, you can:

- Distinguish identity, credential, token, permission, and application compute resource.
- Choose identity boundaries suited to workloads and environments.
- Analyze risks from permissions to attach identities and permissions to modify application code.
- Design least privilege, inventory, monitoring, and revocation procedures.
- Plan a migration from long-lived credentials to managed identities.
- Verify both permitted access succeeding and unauthorized access being denied.

Examples use Azure to illustrate system-assigned and user-assigned terminology. Control templates, records, and pseudocode in this lesson are design proposals for learning scenarios; map them to real services and authorization mechanisms before implementation.

## 2. Understanding the identity model accurately

### 2.1. Identity is not a password

Distinguish five components:

| Component | Question it answers | Example in a design |
|---|---|---|
| Workload | Which software is performing the work? | Invoice processing service |
| Identity | Who does the system recognize the caller as? | Production invoice processing service identity |
| Underlying credential | By what mechanism does the principal prove identity? | Platform-managed authentication material |
| Access token | What access proof is sent in a single call? | Time-bound token for the target service |
| Permission | What is the principal allowed to do? | Read a defined dataset |

In Azure, managed identity lets an application obtain Microsoft Entra tokens without manually managing underlying credentials. Target services validate the token and evaluate access permissions; enabling an identity does not automatically grant permissions to data. [Microsoft Learn: Securing managed identities](https://learn.microsoft.com/en-us/entra/architecture/service-accounts-managed-identities).

For example, the invoice service might obtain a valid token yet still be denied reading the report store because it lacks permissions. Conversely, a token with the right identity and overly broad permissions can allow far more operations than business needs require.

**Not having to store passwords manually** and **having zero credential risk** are two different conclusions. Access tokens still need protection in memory, logs, traces, and transport channels.

### 2.2. How does managed identity relate to service accounts?

Service account is a usage-purpose term: an identity serving software or automated tasks. Managed identity is one way to implement a workload identity with platform support.

A service account may use passwords, certificates, identity federation mechanisms, or platform-managed mechanisms. Therefore, do not build inventories as if every service account were a user account with a password.

In PAM records, document the purpose and actual privileges. A managed identity that only reads non-sensitive configs differs significantly from a managed identity that can alter access policies across an entire environment.

## 3. Basic access flow

Consider a report-generation service running on a compute resource that needs to read data from a storage service.

~~~mermaid
sequenceDiagram
    participant W as Reporting workload
    participant P as Platform identity mechanism
    participant I as Token issuer
    participant D as Data service
    W->>P: Request token for configured target
    P->>I: Authenticate identity per platform mechanism
    I-->>P: Time-bound access token
    P-->>W: Token or credential abstraction
    W->>D: Call read operation with token
    D->>D: Validate token and evaluate permissions
    D-->>W: Result or denial
~~~

This is a conceptual diagram. Endpoints, SDKs, how target resources are identified, and caching mechanisms depend on the runtime environment.

This flow has two relationships requiring separate configuration:

1. **Identity usage relationship:** which workloads are allowed to request tokens under which identity.
2. **Permission grant relationship:** which operations that identity is allowed to perform on target resources.

If you only check the second relationship, the organization may miss another workload that was just attached to the same identity. If you only check the first, the organization may fail to detect that the identity's permissions were expanded.

### Audience and permission scope

Tokens must target the right destination service. Do not design applications that accept arbitrary URLs from users and attach privileged tokens to requests sent to those URLs.

In the learning example, the reporting service has a preconfigured target list. Users can select reporting periods, yet cannot alter endpoints to turn the application into an instrument leaking tokens externally.

Target config, identity config, and user request data need clear boundaries.

## 4. Two managed identity types in Azure

Azure distinguishes two types:

| Attribute | System-assigned | User-assigned |
|---|---|---|
| Lifecycle | Tied to source resource; deleted with that resource | Independent of consuming resources |
| Resource attachment | Dedicated to one resource | Can be attached to multiple supported resources |
| Creation | Created when enabled on source resource | Created separately as an identity then attached |
| What must be governed | Relationship between source resource and target permissions | Both identity lifecycle and the list of resources using it |

The lifecycle characteristics and sharing capabilities above are Azure behaviors, not universal rules across all workload identity systems. [Microsoft Learn: Managed identity types](https://learn.microsoft.com/en-us/entra/identity/managed-identities-azure-resources/overview#managed-identity-types).

### 4.1. Choosing based on trust boundaries

Suppose there are three components:

- A public API receiving requests.
- A background worker aggregating data.
- An administrative job modifying storage schemas.

Do not attach a single shared privileged identity simply because they belong to the same project. The public API needs different permissions from the administrative job. A flaw in the API can become a path to abuse the job's privileges if both share an identity.

An illustrative option:

| Component | Proposed identity | Business permissions |
|---|---|---|
| Production API | `mi-orders-api-prod` | Read config and write requests to its queue |
| Production worker | `mi-orders-worker-prod` | Read queue, update processing data |
| Administrative job | `mi-orders-maintenance-prod` | Only approved administrative operations |
| Staging API | `mi-orders-api-stg` | Staging resources only |

Names in the example are human-readable labels, not identification proof. Inventory records need stable principal and resource identifiers to distinguish same-named objects.

### 4.2. When is sharing an identity acceptable?

Multiple replicas of the same workload may share identical permission needs. Sharing an identity can fit if they share the same owner, same environment, same trust level, and same permission lifecycle.

In return, answer:

- Can you tell which replica caused an operation?
- Can you isolate one replica without disrupting access for the entire service?
- Are new permissions added to the identity justified for all replicas?
- Is another workload silently joining the consumer group?

When answers are unclear, reducing the number of identities can turn into difficulty during investigation and revocation.

## 5. Where does the security boundary lie?

A dangerous misconception is treating a managed identity as an isolated per-process identity on the same host.

For Azure VMs, Microsoft defines the boundary of a managed identity as the VM resource; code running on the VM can call the identity endpoint to request tokens. Processes on the same VM should not be treated as identity-isolated merely because they are different applications. [Microsoft Learn: Security boundary of managed identities](https://learn.microsoft.com/en-us/entra/identity/managed-identities-azure-resources/managed-identities-faq#what-is-the-security-boundary-of-managed-identities-for-azure-resources).

From this characteristic follows a design decision: do not place a lower-trust application alongside a task holding a strong administrative identity and expect only the administrative task to use the identity. Choose execution boundaries and identity mechanisms that actually support the desired isolation level.

### 5.1. Three paths that can lead to privilege use

Consider an identity able to modify sensitive configurations:

~~~text
Permission to grant permissions to the identity
    -> Makes the identity stronger

Permission to attach the identity to a resource
    + Permission to run code on that resource
    -> Can exercise the identity's existing permissions

Permission to modify code or control the workload carrying the identity
    -> Can act under the workload's identity
~~~

This is a risk analysis model, not a conclusion that every config-edit permission suffices to hijack an identity. Inspect the actual operations that permission allows: changing images, changing startup commands, remote execution, editing pipelines, swapping plugins, or injecting code.

**Permission to deploy code into a privileged workload must be treated as a privileged access path.** Deployers not seeing underlying credentials does not remove the path to use the identity.

### 5.2. Protecting token retrieval mechanisms

Development teams should control features capable of sending network requests or executing code on users' behalf. An SSRF vulnerability, untrusted plugin, or arbitrary-command diagnostic tool can expose the identity access path depending on the platform.

Design measures include:

- Not allowing user data to freely determine internal request destinations.
- Restricting and monitoring code or administrative command execution features.
- Reducing the number of applications with differing trust levels on the same runtime boundary.
- Limiting the identity's permissions even if the workload is compromised.
- Verifying platform-specific network and endpoint protections; do not treat a single header as a complete application isolation layer.

## 6. Designing least privilege for managed identity

### 6.1. Start from tasks, not administrative roles

Before granting permissions, write requirements using business verbs:

> The worker needs to read messages from queue A and write results to data area B. The worker does not need to delete the data area, grant permissions to other identities, or administer infrastructure.

Then map each task to real authorization mechanisms.

| Need | Desired scope | Out-of-scope check |
|---|---|---|
| Read app configuration | Only the app's config set | Cannot edit or read other services' configs |
| Write processing output | Only output data area | Cannot alter access policies |
| Fetch a still-needed secret | Only appropriate secret or vault boundary | Cannot list or read secrets outside need |
| Perform maintenance | Only approved administrative operations | Cannot self-grant additional permissions or expand resources |

If a product does not support the desired granular authorization, alter resource boundaries or record an exception. Do not describe a broad permission as “least” merely because the application currently calls only one operation.

### 6.2. Check both direct and indirect permissions

Effective permissions can come from many paths:

~~~text
Direct permission on resource
+ Inherited permission from parent scope
+ Permission via groups or other authorization relationships
+ Ability to retrieve another credential
+ Ability to modify a principal with higher permissions
= Access paths needing evaluation
~~~

The last line is the set of paths to analyze, not an arithmetic sum of roles.

For example, an identity without direct data read permissions that can retrieve a key allowing full data reads still possesses a significant access path. Similarly, a vault-read-only identity can be very powerful if the vault holds administrative credentials for many systems.

Evaluate the final outcome of the access chain, not just initial role names.

### 6.3. Distinguish infrastructure administration from data access

In design, separate these questions:

- Can it create, modify, or delete resources?
- Can it read or write data inside?
- Can it change who gets access?
- Can it retrieve a secret or key that alters access paths?

Do not infer data permissions merely from being able to view a resource in a management portal. Nor infer that configuration administration permissions are harmless to data. Bridging paths must be verified on the actual service.

## 7. Managed identity does not automatically create JIT or JEA

Time-bound tokens do not mean permissions are granted Just-in-Time.

If a continuously running workload holds an identity with standing administrative permissions and can obtain new tokens at any time, token expiration does not turn standing permissions into temporary permissions.

Separate three types of time:

| Time type | Meaning |
|---|---|
| Token lifetime | How long a specific token can be used per target mechanism |
| Duration workload can use identity | How long attachment or trust mechanisms allow |
| Duration permissions are effective | How long the principal is permitted to perform operations |

To achieve JIT control for maintenance tasks, you can design a separate job, approved change requests, a dedicated identity, and permissions with explicit grant/revoke cycles. Enforcement mechanisms and latency must be tested; do not assume all platforms support the same activation model.

JEA focuses on limiting operations. In this context, instead of granting full administrative permissions to a standing worker, you can provide a specific maintenance function with controlled inputs, a dedicated identity, and task logs. Limitations must be enforced in permission mechanisms or trusted interfaces, not only in documentation.

For services needing continuous uptime, some minimal business permissions may need to be standing. The goal is removing unnecessary administrative permissions and having justification for the permissions that must remain.

## 8. Application implementation patterns

The example below is **pseudocode**, not an API of a specific SDK:

~~~text
initialize_application:
    config = read_controlled_configuration()
    verify_target_in_allowlist(config.target)

    credential = create_managed_identity_mechanism(
        expected_identity = config.identity
    )

    client = create_service_client(
        target = config.target,
        credential = credential
    )

process_job(job):
    validate_business_request(job)

    try:
        result = client.permitted_operation(job.data)
        log_event(job_id, operation, resource, sanitized_result)
    on_auth_error:
        log_security_event(job_id, error_category, correlation_id)
        fail_controlled()
    on_authorization_error:
        log_security_event(job_id, operation_denied)
        fail_controlled()
~~~

Decisions to clarify during implementation:

- Use appropriate identity libraries rather than hand-rolling token storage and refresh logic when unnecessary.
- Specify the exact expected identity, especially when a resource has multiple identities.
- Distinguish token acquisition failures, connectivity errors, and authorization errors.
- Apply timeouts and bounded retries by error type; do not retry infinitely on missing permissions.
- Never log tokens, authorization headers, or credentials.
- Never fall back to a standby admin password when managed identity fails.

In Azure, explicitly specifying an identity when multiple user-assigned identities exist avoids relying on default selection or breaking when identity configuration changes. [Microsoft Learn: Identity selection in token requests](https://learn.microsoft.com/en-us/entra/identity/managed-identities-azure-resources/managed-identities-faq#what-identity-will-imds-default-to-if-i-dont-specify-the-identity-in-the-request).

### Development environments and production

Developer machines may not have the same managed identity mechanism as production runtime. If using a different authentication mechanism in development, clearly separate configurations and identities.

Tests running only under a high-privilege developer account do not prove production works. Integration tests should run under a workload-representative identity with permissions matching the design.

In production, if using a credential chain with multiple options, verify which option is actually selected. A leftover environment secret can mask that managed identity is not being used.

## 9. Plan for migrating from long-lived credentials

### Step 1 — Inventory current access paths

Record workloads, owners, target resources, operations, current credentials, distribution locations, and dependencies.

Do not search solely for password strings in source code. Check deployment configs, pipelines, scheduled tasks, operational scripts, and organizationally approved fallback mechanisms.

### Step 2 — Confirm compatibility

Confirm the source environment has a suitable identity mechanism and the target service accepts the corresponding authentication mechanism. If incompatible yet, you cannot simply swap a password for an identity and expect the app to work.

An intermediate option may be having the workload use managed identity to fetch a still-needed credential from the vault. That removes the bootstrap secret from the application; the target system credential still requires lifecycle management.

### Step 3 — Design identities and permissions

Select boundaries by application, environment, and privilege. Assign owners, record principal IDs, source resources, target permissions, and rationale.

Separate infrastructure deployment permissions, identity attachment permissions, and target permission granting within organizational enforcement capability.

### Step 4 — Test in an appropriate environment

Verify:

- Permitted business flows succeed.
- Out-of-scope tasks are denied.
- The application is using the exact expected principal.
- No fallback to old credentials occurs.
- Restarts, replica replacements, or resource changes behave as expected.
- Logs suffice for reconciliation and contain no secrets.
- Revocation takes effect per recorded measured conditions.

### Step 5 — Controlled traffic shift

Shift a subset of workloads first, reconciling errors and access behavior. If an overlap phase with both mechanisms exists, set a deadline and accountable owner to end it.

Rollback must be a controlled, bounded, evidence-backed process. Do not leave a silent fallback branch maintaining administrative passwords forever.

### Step 6 — Revoke old credentials

After confirming the new path meets requirements, revoke old credentials per plan and verify they are no longer usable.

Removing a secret from one config does not automatically invalidate copies saved elsewhere. The focus is invalidating effectiveness and cleaning up copies per organizational process.

### Step 7 — Update operations

Update dependency diagrams, runbooks, alerting, inventories, and owners. Hand over troubleshooting procedures for authentication errors, authorization errors, and suspected workload compromise.

## 10. Inventory and lifecycle governance

A managed identity rarely seen by humans can still become orphaned or retain unneeded permissions. Records should link identities to owners and consuming resources.

The template below is illustrative inventory data, not a product schema:

~~~yaml
identity_record:
  inventory_id: WI-INV-042
  display_name: mi-invoice-worker-prod
  identity_kind: managed-workload-identity
  assignment_model: user-assigned
  principal_reference: "<actual principal identifier>"
  service_owner: team-invoice
  environment: production
  purpose: process-approved-invoice-jobs
  source_resources:
    - resource_reference: "<worker compute resource>"
      expected_workload: invoice-worker
  permissions:
    - target_reference: "<invoice queue>"
      permitted_actions: receive-and-complete
      business_reason: consume-processing-jobs
    - target_reference: "<results store>"
      permitted_actions: create-processing-results
      business_reason: store-job-output
  privileged_operations: false
  approval_reference: CHANGE-EXAMPLE-042
  evidence_reference: EVID-EXAMPLE-042
  review_owner: team-identity-governance
~~~

Values like `receive-and-complete` describe business intent; map them to real permissions before configuring.

### 10.1. When creating or attaching an identity

Verify request source, owner, scope, environment, and authorized approver. After deployment, reconcile actual state against the record.

Do not merely record “has managed identity”; know exactly which resource is using which identity.

### 10.2. When workloads change

An image update, schedule change, plugin change, or deployment permission change can alter trust levels even if role assignments stay the same. Review identities in changes affecting code execution paths.

When moving an application to another environment, do not carry over old identities and permissions by default. The new environment may have different data, owners, or trust boundaries.

### 10.3. When retiring a service

Procedures must determine whether source resources have stopped using it, whether other workloads share the identity, which target permissions must be removed, and what evidence confirms no remaining access.

Before deleting a shared identity, reconcile all consumers. Conversely, keeping an identity around just because “someone might still use it” indicates incomplete records.

When replacing a principal, do not use display names to conclude old permissions transferred to the new principal. Reconcile actual identifiers and permissions, and clean up invalid references per platform mechanics.

## 11. Tokens, caching, and revocation

There are three distinct operations:

1. Prevent the workload from obtaining new tokens under the identity.
2. Revoke the principal's permissions at the target service.
3. Handle existing tokens or sessions according to service capabilities.

Do not treat one operation as proof all three are complete.

Microsoft notes that managed identities involve caching and group or role membership changes can take many hours to reflect fully. Therefore, do not rely on editing membership as a guarantee of immediate revocation; measure and verify on the relevant service. [Microsoft Learn: Managed identity authorization limitations](https://learn.microsoft.com/en-us/entra/identity/managed-identities-azure-resources/managed-identity-best-practice-recommendations#limitation-of-using-managed-identities-for-authorization).

Do not apply a single fixed wait time to all scenarios. Distinguish existing tokens, newly requested tokens, platform caches, and how target services evaluate permissions.

### Revocation testing

A meaningful test should record:

| Check | What you want to know |
|---|---|
| New business request after revocation | Does the target service still permit the operation? |
| Token obtained before the change | Does the old path still work under test conditions? |
| Request to obtain a new token | Can the workload still use the identity relationship? |
| Open connection sessions, if any | What operations do sessions still allow? |
| Other resources sharing the identity | Does revocation cause unintended side effects? |

Evidence needs timestamps, principal, resource, operation, and outcome. Do not store token values in records just to prove you tested with a token.

## 12. Monitoring and PAM evidence

Managed identities used by software do not create human interactive administrative sessions in all cases. Therefore, deploying only screen recording or bastion session recording can miss this access path.

An evidence chain should link:

~~~text
Change request
-> Person or pipeline executing deployment
-> Workload version and source resource
-> Principal used
-> Operation at target resource
-> Business outcome
~~~

Do not assume one token-acquisition event corresponds to exactly one data call. Applications can reuse tokens; cross-reference target resource logs and application correlation IDs.

### Events of interest

Depending on log source capability, monitor:

- Identity creation, deletion, or modification.
- Attaching or detaching identities from resources.
- New permission grants, scope changes, or added role assignments.
- Deploying new workloads onto resources carrying strong identities.
- Identity usage on targets or operations inconsistent with records.
- Unusual spikes in authorization errors.
- Identities without clear owners or consuming resources.

Do not treat every change as an incident. Alerts should cross-reference change requests, timing, actors, and sensitivity.

For example, a worker identity that only writes processing results suddenly being granted permission to alter access policies warrants investigation, even without signs of credential compromise.

### Protecting logs

Never write tokens into header dumps, HTTP traces, error logs, or configuration snapshots. When logging identifiers, use non-secret fields and restrict viewing permissions per need.

Logs should also be protected from alteration or deletion by the workload itself as far as practicable. If a privileged application can delete its own evidence, investigative capability is weak.

## 13. Responding when a workload carrying an identity is suspected compromised

The primary objective is restricting permission usage paths while maintaining appropriate service recoverability.

An illustrative runbook:

1. Identify source resource, principal, workload version, and suspected compromise timeframe.
2. Assess direct permissions, indirect permissions, and other resources sharing the identity.
3. Isolate or stop the suspected source per incident response decision.
4. Adjust identity attachment and target permissions using platform-appropriate controls.
5. Assess active tokens, sessions, and running jobs; verify containment effectiveness.
6. Collect evidence from deployment, runtime, and target services.
7. Check credentials or other data the identity may have read.
8. Restore the workload from a trusted state and re-grant needed permissions per process.
9. Test business logic, permission boundaries, monitoring, and close backlog actions.

Do not look for a managed identity password in source code to “rotate” like a self-managed service account. The issue may lie in code execution rights, identity attachment relationships, or target permissions.

If the identity read an administrative secret from a vault, disabling the identity does not revoke copies of the secret already retrieved. Evaluate and handle downstream credentials per impact level.

Similarly, if the identity had policy-modification permissions, check for additional permissions or trust relationships that may have been created. Restoring one workload does not prove the entire environment has returned to a trusted state.

## 14. Conclusions easily mistaken

| Conclusion | Why it is insufficient | Appropriate verification |
|---|---|---|
| No password in app means no PAM needed | Administrative permissions and identity usage paths remain | Inventory privileges and workload control rights |
| Short-lived tokens mean JIT is in place | Workload can keep obtaining new tokens | Check effective lifetime of permissions and identity attachment |
| Deployers cannot view secrets so they lack privilege | They can modify code running under a strong identity | Analyze code execution capability and deployment controls |
| Sharing identity makes auditing easier | Can obscure which workload originated actions | Reconcile principal against resources, versions, and job IDs |
| Detaching identity revokes all tokens immediately | Existing tokens or sessions may follow different mechanics | Test multiple access paths and record timestamps |
| Reading vault is low-risk permission | Vault may hold downstream privileged credentials | Analyze readable secrets and subsequent access paths |
| App runs on developer machine so production will run | Test identities and permissions may differ | Run tests under the designed workload identity |
| Deleting resource completes permission lifecycle | Shared identities or permission references may remain | Reconcile identities, consumers, and target permissions post-change |

## 15. Design practice exercise

### Context

A test application has a request-receiving API, a report-generating worker, and a maintenance job. Currently all three share one broadly privileged credential. The team wants to migrate to managed identity.

Assume the runtime environment and target services support the necessary mechanisms. Do not use production accounts, tokens, or data in the exercise.

### Tasks

1. Build an operation table for each component and each target resource.
2. Propose identity boundaries, specifying any sharing cases and rationale.
3. Select an appropriate lifecycle model; note impact when replacing compute resources.
4. Build a matrix of who can create identities, attach identities, deploy code, and grant target permissions.
5. Write at least three allow tests and three deny tests.
6. Design logs linking a job ID to principal and target operations.
7. Plan revocation of old credentials and verification of no fallback.
8. Write a response scenario for when the worker is suspected of running untrusted code.

### Expected outcomes

A sound plan separates API, worker, and maintenance job by permission needs. The API lacks data administration rights simply because the maintenance job needs them. Staging does not use production identities.

Negative tests might include the API failing to read sensitive report stores, the worker failing to alter access policies, and the maintenance job failing to run without designed approval conditions.

Reports must distinguish tested facts from assumptions. If revocation latency has not been measured, record that as a gap needing verification rather than claiming instant revocation.

## 16. Self-check questions

**Does managed identity replace all PAM functions?**

No. It reduces application-level underlying credential management within supported scope. The organization still needs privilege governance, deployment permissions, approvals, inventory, monitoring, and response.

**Is there a contradiction when a managed identity has a valid token yet is denied access?**

No. Identity authentication and authorization are two separate decisions. Check token audience, actual principal, effective permissions, and access conditions.

**When does sharing an identity become a clear risk?**

When workloads differ in environment, trust level, or permission needs, or require independent revocation, yet carry the same strong identity.

**Why must pipeline editing permissions be included in PAM assessments?**

Pipelines can deploy code into privileged workloads. If editing a pipeline leads to running code under that identity, it creates a privileged usage path.

**If an application uses managed identity to fetch a database password from a vault, have all credentials been eliminated?**

No. You changed how the application bootstraps vault access, yet the database password still needs authorization, rotation, revocation, and usage controls.

**What evidence is needed when claiming permissions have been revoked?**

Record applied measures, principal, resource, timestamp, and test results across relevant paths like new requests, existing tokens, or open sessions. Do not infer full outcomes from a single configuration change.

Managed identity delivers major benefits when placed inside a permission design with clear owners and verifiable controls. Evaluation must trace from workload to identity, from identity to target permissions, and back to the people and systems capable of controlling that workload.
