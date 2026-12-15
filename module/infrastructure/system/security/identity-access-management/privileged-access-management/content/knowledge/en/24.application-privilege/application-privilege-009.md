# Key management permission

## Lesson objectives

In the Application privilege chapter of the Privileged Access Management (PAM) module, **key management permission** is the set of permissions determining who or which workload is allowed to use cryptographic keys, administer keys, and alter those authorization conditions. This is a special application privilege: a decryption API, a signing task, or a key policy change can all create major impact even when the caller does not log into servers with an administrative account.

This lesson focuses on authorization design and operations. Action names, policies, and pseudocode below are illustrative models, not APIs or configuration syntax of a specific KMS, HSM, or vault product.

After this lesson, you will be able to:

- Distinguish key-usage permissions from key-administration and re-delegation permissions.
- Design permissions by principal, action, key, environment, and business purpose.
- Apply least privilege, JIT, separation of duties, and dual control for sensitive operations.
- Integrate key permissions into applications without turning the backend into an arbitrary decryption service.
- Handle rotation, permission revocation, recovery, and key deletion based on actual dependencies.
- Collect audit evidence without placing keys or plaintext data into logs.

## 1. Why are permissions on keys privileged?

Suppose customer data is encrypted in a database. The database administration team is not permitted to read plaintext data. If a member of this team can self-grant decryption permission on the key protecting that data, the separation becomes merely formal.

Similarly, an operations account might not be permitted to call the decryption API, yet be allowed to edit the key's policy to add itself to the decryption allowlist. Policy-edit permission creates an escalation path equivalent to or stronger than direct key-usage permission.

Therefore, analysis scope must cover three layers:

1. **Key usage:** encrypting, decrypting, signing, verifying, or generating key material serving a processing flow.
2. **Lifecycle administration:** creating keys, changing usage state, rotating, recovering, and deleting.
3. **Authority administration:** editing policies, issuing grants, changing trusted groups, or changing routing configuration to keys.

A workload allowed to use a key is not implicitly allowed to administer the key. A key administrator should also not implicitly be allowed to use the data the key protects.

### Cryptographic keys differ from credentials accessing the key management service

Credentials may be tokens or certificates helping a workload authenticate to the KMS. Cryptographic keys are material used for cryptographic operations. The two objects are related, yet have different lifecycles and permissions:

- Rotating a KMS access token does not mean data-encryption keys changed.
- Rotating an encryption key does not automatically revoke compromised credentials.
- Storing KMS credentials in a vault does not ensure KMS policies follow least privilege.
- Short-lived credentials remain dangerous if permitted to decrypt every key in production.

PAM must control both access identity and the ability to perform actions after identity is authenticated.

## 2. Classifying permissions by actual capability

Do not evaluate a permission solely by names like "read," "admin," or "operator." Determine what data that action can produce, who can access it, and which systems it can disrupt.

| Illustrative action group | Capability created | Risk needing control |
|---|---|---|
| Encrypt or wrap | Encrypt data or wrap another key | Resource abuse; using wrong key or wrong data domain |
| Decrypt or unwrap | Recover plaintext data or underlying keys | Reading sensitive data; expanding effective access scope |
| Sign | Create signatures using a private key | Signing transactions, tokens, or artifacts without authority |
| Verify or read public key | Verify signatures or fetch public component | Misinterpreting trust meaning; using wrong key version or purpose |
| Generate data key | Create data keys, possibly with plaintext depending on interface | Exposing ability to decrypt data protected by that key |
| Create or import | Create keys, bring key material into the system | Out-of-process key creation; wrong provenance or wrong environment |
| Edit policy or grant | Change who can use or administer keys | Self-granting permissions; opening access across teams or environments |
| Edit alias or reference config | Swap which key an application uses | Switching encryption or signing flows to another key |
| Rotate or change active version | Change material used for new operations | Misassuming old data was converted or old permissions were revoked |
| Disable | Stop certain key-usage capabilities | Disrupting dependent functions |
| Schedule deletion or delete | Eliminate future key-usage capability | Losing data recoverability if needed material no longer exists |
| Export, backup, or restore | Move or recover key material and state if supported | Creating access paths outside online controls |

Not all systems provide the exact same actions. Some key types do not allow exporting private keys or key material through regular interfaces. Permission design must rely on capabilities the product actually provides, rather than assuming every key can be downloaded or every backup equals plaintext export.

### Encryption and decryption permissions are asymmetric in impact

A data-ingestion service may only need encryption for storage. Granting decryption permission "for convenience" alters the security boundary: if the service is compromised, attackers can read back protected data.

Conversely, encryption permission is not harmless either. A service using the wrong key can produce data the target system cannot decrypt. Thus, every permission still needs limits by key, environment, and function.

Signing permissions must be evaluated separately. Do not infer that a service allowed to decrypt is also allowed to sign, or that being allowed to sign one message type permits signing any input data.

## 3. Understanding data flow in envelope encryption

In an envelope encryption design, data is typically encrypted with a data key. The data key is protected by a key in the key management layer. This is a model for analyzing permissions; implementation details depend on the chosen solution.

```text
Authenticated workload
    |
    | request bounded by key ID and context
    v
Key management service
    |
    | allows unwrapping wrapped data key
    v
Plaintext data key inside permitted processing area
    |
    | decrypt business object
    v
Plaintext reaches exact authorized person or task
```

From this diagram follow three consequences.

**First, permission to unwrap a data key can grant ability to read many records.** If multiple objects share a data key, blast radius is larger than a single KMS call. Understand the data's unit of protection to determine blast radius.

**Second, revoking permission in KMS does not take back already-exported data.** It can prevent subsequent key usages, yet does not erase plaintext, data keys, or signature results a principal already received.

**Third, caching changes when revocation takes effect for applications.** If an application keeps plaintext data keys in memory, revoking KMS call permissions does not necessarily immediately block operations using the cache. Limit cache lifetime, cache scope, and how workloads are stopped in incident response procedures.

Do not place plaintext data keys in logs, configurations, tickets, shell history, or temp files to aid operations. When decryption errors occur, investigative details needed are key ID, relevant version, error code, and correlation ID, not key contents.

## 4. Modeling a key permission request

A simple model is:

```text
Request = (
  principal,
  action,
  key_id,
  environment,
  application,
  business_scope,
  operation_id,
  conditions
)
```

Where:

- **Principal** is the authenticated human or workload identity.
- **Action** is a specific operation such as decrypt, sign, or edit policy.
- **Key ID** is a controlled key identifier, not just an arbitrary client-sent string.
- **Environment** distinguishes boundaries such as development, testing, and production.
- **Application** identifies which service is using the permission.
- **Business scope** restricts tenant, dataset, object, or transaction type.
- **Operation ID** links permission to business request and execution evidence.
- **Conditions** may include expiration, authentication method, approval state, and trusted access origin.

An allow decision is only valid when critical attributes are verified from authoritative sources. Do not take tenant, role, approval status, or environment solely from a header callers can edit.

### Both application permissions and key permissions must be checked

Suppose the records service has technical permission to decrypt multi-tenant data. The service's API must still check whether the caller is allowed to read the specific record.

```text
Is caller allowed to read record X?
    |
    +-- No --> Deny before decrypting
    |
    +-- Yes --> Does workload have permission to use key protecting X?
                  |
                  +-- No --> Deny
                  |
                  +-- Yes --> Decrypt within allowed business flow
```

KMS authenticating the workload does not replace object-ownership checks in the application. If the backend only checks "valid token" and decrypts any client-sent ciphertext, it can become a decryption service outside business scope.

Also do not hand end users broad KMS credentials to let them directly execute operations the application ought to control.

## 5. Role design and separation of duties

The matrix below is a starting point for a hypothetical system. Each "limited" cell must be made concrete as verifiable keys, environments, actions, and conditions.

| Role | Cryptographic usage | Lifecycle admin | Permission changes | View evidence |
|---|---|---|---|---|
| Data-ingestion service | Encrypt under assigned key | No | No | Only its own needed telemetry |
| Business-read service | Decrypt under assigned flow | No | No | Only its own needed telemetry |
| Artifact-signing service | Sign within assigned message domain | No | No | Events of signing flow |
| Key operations team | Not by default | Limited per runbook | No self-granting usage permissions | Limited |
| Policy admin team | Not by default | Not by default | Approved changes with escalation controls | Limited |
| Business approver | No | No | Approves only within authority | Relevant evidence |
| Auditor | No | No | No | Read-only permitted audit data |
| Incident responder | Per approved JIT session | Per incident | Per emergency workflow | Per incident scope |

A role with permission to edit policies and self-assign roles can break this matrix. Analyze all permission-granting paths, including identity administration, policy deployment pipelines, and group-modification permissions.

### Dual control must produce two independent decisions

For opening production decryption permissions, deleting keys, or recovering key material, two independent parties may be required to participate. Check:

- Requesters do not self-approve their own requests.
- Approvers hold authority over the exact key and purpose.
- The two accounts truly belong to two independent principals in the control model.
- Approvals bind to the exact action and executed parameters.
- Changing scope after approval invalidates old approvals.
- Deployment pipelines have no direct write path bypassing approval.

Clicking a button twice by the same person or two roles between which a single principal switches freely does not create meaningful separation of duties.

## 6. Policy layers and escalation paths to review

A deployment may combine identity policies, key policies, grants, workload roles, and environment constraints. Combination rules depend on the product; do not assume inspecting one policy reveals effective permissions.

When granting permissions, be able to answer:

1. Which principals can authenticate or assume the granted role?
2. Which policies allow the action on the key?
3. Which grants or delegation mechanisms add permissions?
4. Which constraints limit context and request origin?
5. Who can edit the above control layers?
6. What evidence proves the principal did or did not hold permission at execution time?

### Indirect permissions frequently overlooked

- **Editing aliases:** can cause new applications to write data using a different key.
- **Editing tags used for authorization:** can place keys or principals into a broader permission set.
- **Creating grants:** can open key-usage paths without modifying the main policy.
- **Changing workload identity:** can let another service receive a role permitted to decrypt.
- **Editing pipelines:** can deploy code collecting plaintext using the application's own valid permissions.
- **Restoring from backup:** can restore old permission states as well if procedures do not re-review.

These capabilities do not always exist or carry identical semantics across all products. What is needed is mapping actual paths leading to key-usage permissions, rather than merely checking a role list.

### Production keys and test keys

Do not use production key access permissions to troubleshoot bugs in development environments. Separate identity and policy boundaries appropriately, use test data, and avoid granting wildcards merely because multiple keys share a name prefix.

A key name or alias containing "prod" does not by itself create a boundary. Boundaries must be enforced via appropriate permission configurations, accounts, or administrative domains.

## 7. JIT for key usage and administration permissions

Not every business decryption requires a human approver. Continuously running services usually need stable yet narrow workload permissions tied to their functions and reviewed periodically. Conversely, special human operations such as incident decryption or editing production policies fit JIT permissions.

A JIT grant session should have:

| Attribute | Illustrative example |
|---|---|
| Principal | Operator with enhanced authentication |
| Purpose | Investigate a recorded incident |
| Action | Read decryption results of selected object set |
| Resource | One key ID and related object list |
| Expiration | Short period defined by procedure |
| Limits | Appropriate object count or operation budget |
| Approval | Authorized business and security approvers per risk level |
| Termination | Auto-expire, early revoke, and verify effective permissions |

Expired permissions must be checked at execution time, not only when opening a screen. For long-running jobs, clearly specify when they must re-request permission and how to stop safely when the grant scope is no longer valid.

### Break-glass does not mean issuing plaintext keys

Emergency workflows can allow a controlled recovery action without handing key material to operators. Prefer restricted operation interfaces, roles, and runbooks instead of opening an admin shell and letting users call any API.

Emergency paths must be rehearsed. If PAM access depends on the very system that broke, have a pre-designed fallback mechanism, appropriate independent authentication, and post-recovery evidence reconciliation capability. Do not turn one component's outage into a reason to drop all controls.

## 8. Integrating key permissions into application flows

Consider a sensitive-record export API in a multi-tenant system. The export workload can use keys, yet the requester must have permission to export the exact record set. A data-export approval must not turn into permission to call decrypt arbitrarily.

A sound flow includes:

1. Authenticate requester and derive tenant from trusted context.
2. Load objects and verify business permissions on each object.
3. Determine key ID from protected object metadata.
4. Bind approval to operation ID, object set, action, and recipient destination.
5. Check permission still active right before each sensitive unit of work.
6. Call key service using bounded workload identity.
7. Transfer results only to approved destination.
8. Log evidence, handle retries, and close temporary permissions if any.

The following pseudocode describes control boundaries, not a cryptographic library ready for production:

```text
function exportApprovedRecords(session, operationId):
    actor = authenticate(session)
    operation = loadOperation(operationId)

    require operation.requester == actor.id
    require operation.tenant == trustedTenant(actor)
    require operation.action == "EXPORT_RECORDS"

    plan = loadApprovedImmutablePlan(operation.planId)
    require plan.matches(operation)
    require plan.destination in allowedDestinations(actor, operation.tenant)

    lease = authorizeAndStartAtomically(
        operationId = operation.id,
        actor = actor,
        plan = plan,
        now = trustedClock()
    )

    for recordId in plan.recordIds:
        requireLeaseActive(lease, trustedClock())
        record = loadRecord(recordId)
        authorizeBusinessRead(actor, record)
        require record.tenant == plan.tenant

        keyRef = trustedKeyReference(record)
        require keyRef.id in plan.allowedKeyIds

        plaintext = decryptInsideWorkload(
            keyRef = keyRef,
            ciphertext = record.ciphertext,
            context = trustedEncryptionContext(record)
        )

        deliverToApprovedDestination(
            operationId = operation.id,
            recordId = record.id,
            destination = plan.destination,
            plaintext = plaintext
        )

        auditMetadataOnly(operation, record, keyRef, "DELIVERED")

    finishOperationAtomically(operation.id, lease)
```

Starting the operation atomically prevents two workers from consuming a single-use approval concurrently. However, it does not by itself turn KMS, job state storage, and the delivery destination into a single transaction.

Additional checkpoints and idempotency must be designed for data delivery. When a timeout occurs after the destination saved results, retries must not export additional items outside the approved scope. If permissions expire mid-job, stop unprocessed portions and record reconcilable state; do not assume the entire operation rolled back.

In actual implementation, plaintext data and data keys must be kept in the smallest possible processing scope, unlogged, and not retained by unintended caches or diagnostics. The ability to reliably wipe all memory copies depends on runtime; do not promise that variable reassignment or garbage collection completely erased sensitive data.

## 9. Binding context and avoiding key misuse

Many designs support context attached to encryption operations or key-usage conditions. Distinguish:

- **Cryptographic context:** data bound to ciphertext for verification on decryption, depending on the mechanism used.
- **Authorization context:** attributes policies use to decide allow or deny.
- **Business context:** tenant, object, purpose, and caller authority.

The three layers can support each other, yet do not automatically substitute for each other.

For example, a tenant value attached to ciphertext helps detect context tampering if the encryption mechanism binds that value. It does not prove the caller is allowed to read that tenant. The application must still verify permissions and construct context from trusted metadata.

A conceptual configuration template:

```yaml
# Teaching model; not a vendor deployment configuration.
principal: workload:invoice-reader
action: decrypt
keyIds:
  - key:invoice-prod
conditions:
  environment: production
  application: invoice-service
  tenantSource: verified-identity-and-record
  purpose: read-authorized-invoice
delegation:
  allowPolicyChange: false
  allowGrantCreation: false
  allowKeyExport: false
```

Real policies can enforce only attributes the system supports and verifies. A KMS does not know "this invoice was authorized for the user to read" merely because the application sends a purpose string. Business permission checks must reside in the component with sufficient information and must not be bypassed.

### Do not put secrets into context

Field names sounding like metadata do not mean contents are kept secret. Context values can appear in logs, traces, or operational data.

Do not use passwords, tokens, direct personal data, or record contents as context without appropriate protective design. Use minimal identifiers and clearly specify who may read metadata.

### Separate key purposes

If the same signing permission allows releasing both software artifacts and transaction-confirmation messages, business control becomes harder. Keys or usage domains, signing interfaces, and policies can be separated to reduce blast radius.

A signing service should not accept an arbitrary blob and sign it with any client-chosen key ID. It must verify message type, structure, data source, usage purpose, and caller permission before using the key.

## 10. Permissions across the key lifecycle

### 10.1. Creating and activating keys

Before granting workload permissions, determine:

- Owner accountable for the key's purpose.
- Operations team and change-approval team.
- Permitted environments, applications, and data types.
- Required cryptographic actions.
- How applications reference the key and control reference changes.
- Recovery needs, data retention periods, and evidence to store.

Do not create a key and grant full permissions to a shared group to "refine policy later." That initial open-permission window remains a window of real risk.

If a bootstrap process unavoidably requires broad temporary permissions, identify the accountable principal, termination conditions, and verification evidence that permissions were narrowed before receiving real data.

### 10.2. Rotation

Rotation changes key material or the version used for new operations per system mechanisms. It does not implicitly:

- Rewrite all old ciphertexts.
- Revoke permissions of currently allowed principals.
- Make exposed plaintext secret again.
- Delete backups depending on old keys.
- Accurately update all applications and all key references.

Distinguish three tasks:

| Task | Question to answer |
|---|---|
| Material or version rotation | Which material do new operations use? |
| Data migration or data-key re-wrapping | Which material does old data still depend on? |
| Authority revocation | Which principals may still invoke which actions? |

In envelope encryption, re-wrapping data keys and re-encrypting all data are two different operations. Which is appropriate depends on the key model, reason for change, and system capabilities.

A periodic change differs from handling suspected key-material compromise. Do not use the same "rotated" checklist to conclude both scenarios are resolved.

### 10.3. Disabling and revoking permissions

Revoking a principal's permission aims to prevent that principal from continuing to use the key. Disabling a key can affect all principals and all dependent workloads. The two operations are not equivalent in impact scope.

When a workload is compromised, consider based on evidence:

1. Stop or isolate the compromised execution source.
2. Revoke related credentials, roles, access sessions, and grants per system capabilities.
3. Check re-granting paths still held by the principal or its controller.
4. Assess data keys, plaintext, and signing results that could have been retrieved.
5. Determine whether to disable keys, change keys, migrate data, or alter trust mechanisms.
6. Verify from actual call paths that permissions are blocked.

Do not assume editing a policy takes effect simultaneously across all caches, sessions, and components. Convergence time, live credentials, and already-extracted material must enter the response plan.

### 10.4. Deleting keys

Deleting a key can cause loss of ability to recover protected data if needed material no longer exists in any valid recovery location. This operation can cause long-lasting consequences and requires separate permissions.

Before deleting, reconcile:

- Online data still depending on the key.
- Backups, snapshots, archives, and permitted copies.
- Slow jobs or queued messages still referencing the old key.
- Business needs for historical decryption or signature verification.
- Organizational retention obligations and approval workflows.
- Deletion-cancellation, recovery, and waiting-period capabilities if supported by the product.

"No traffic in the past week" is insufficient to prove a key has no remaining dependencies. An annual backup may never have been accessed during that window.

For signatures, historical verification capability also depends on retaining public keys, version identifiers, and necessary trust information. Do not equate stopping new signing with deleting all old verification evidence.

### 10.5. Backup and restore

If the system supports backing up key material, control permissions to create, transfer, store, restore, and approve backups. Key material protected in backups remains subject to access controls.

Restore drills must also verify:

- Whether data can be reused for its intended purpose.
- Whether policies and grants post-restore fit current state.
- Whether keys were restored into the wrong environment or administrative domain.
- Whether the executor can create an uncontrolled copy themselves.

Technical recoverability does not equate to restoring exact permission boundaries.

## 11. Audit evidence for key operations

The goal is to answer: who or which workload did what, with which key, under what authority, at what time, and with what outcome.

| Evidence data | Meaning |
|---|---|
| Event ID and correlation ID | Links application decisions, PAM, KMS, and result destinations |
| Principal and workload identity | Identifies requesting principal and executing principal |
| Action and key ID | Knows exact permission used |
| Key version if present and provided | Traces material involved in operation |
| Minimal tenant or scope identifier | Reconciles business boundaries without leaking content |
| Operation ID, approval ID, or JIT session ID | Proves basis for authorization |
| Policy version or config identifier | Investigates effective permissions at event time |
| Timestamp, outcome, and error code | Determines allowed, denied, or technical failure |
| Result destination for export operations | Checks whether data went to approved destination |
| Principal changing policy and change details | Finds permission-expansion paths prior to event |

Not all systems provide every field. Application and platform design must supplement linkage metadata where appropriate, while explicitly documenting which evidence remains missing.

### Content that must not be logged

- Key material, plaintext data keys, or private keys.
- Credentials used to authenticate to the key service.
- Decrypted plaintext data.
- Full sensitive payloads of signing or data-export requests.
- Memory dumps or exceptions unintentionally containing sensitive data.

Even ciphertexts and object identifiers can be data needing protection. Log only truly necessary fields, applying appropriate read permissions and retention limits.

### Alerts should tie to meaningful behavior

A few useful signals:

- Policy-admin principal appearing in the decryption-permitted set.
- New grant issued to a workload outside the approved list.
- Multiple decryptions on production keys from an identity normally used only in testing.
- Alias changed, followed by signing or encryption traffic shifting to a new key.
- Unusual spikes in sensitive operations compared to the workload's function.
- Key deletion request while registered dependencies remain.
- Successful key operation without a matching business operation ID.

Alerts need accountable owners and investigation procedures. Merely generating logs without linking to handling workflows struggles to detect abuse of valid permissions.

## 12. Practical scenario: exporting data for investigation

### Context

An invoice management system has three components:

- Invoice writer only encrypts new data using an assigned key.
- Invoice reader decrypts in the invoice-reading flow after business permission checks.
- Support export handles approved export requests serving investigations.

A support agent needs to export three invoices belonging to one tenant to investigate an error. This person is not issued KMS credentials and cannot arbitrarily pick key IDs.

### Permission design

Invoice writer has no decrypt permission. Invoice reader has no permission to edit policies, create grants, or delete keys. Support export has a separate workload identity, operates only with keys within designed scope, and must verify approved requests before calling decryption.

The support agent creates a request specifying the three invoice IDs, purpose, and result destination. An authorized approver approves the immutable plan. Changing the invoice list or destination must create a new plan and request fresh approval.

Encrypting the transport stream or saved export file does not replace checking the destination. If an encrypted file is sent to someone unauthorized who holds the file decryption key, permission boundaries are still broken.

### How to reconcile

After the job completes, evidence must show:

1. Exactly three invoices were permitted.
2. Key-usage actions corresponded to the operation ID.
3. Result destination matched the approved plan.
4. The job did not process extra objects on retry.
5. Temporary permissions ended if JIT was granted.

Logs do not need to contain invoice contents to prove these points.

### When a workload is compromised

If support export is compromised, checks inside the process itself can be disabled. This is why relying solely on application checks is insufficient: restrict the workload's KMS permissions, isolate execution environments, and reduce network, deployment, and source-data read permissions by function.

If a workload can still read all ciphertexts and decrypt with any key, blast radius remains large even with a well-designed API. Look at platform identity capabilities when application code is no longer trustworthy.

## 13. Practical exercise designing permissions in a test environment

The goal of this exercise is to verify permission boundaries, not to test deleting real keys or copying production key material. Use fake data and isolated test identities.

### Step 1: Inventory

Create a design consisting of fake objects:

```text
Keys:
  key:invoice-test
  key:unrelated-test

Principals:
  workload:writer-test
  workload:reader-test
  workload:export-test
  human:operator-test
  human:approver-test

Business objects:
  invoice-A in tenant-A
  invoice-B in tenant-B

Intended permissions:
  writer-test: encrypt with key:invoice-test
  reader-test: decrypt with key:invoice-test via valid read flow
  export-test: decrypt within an approved operation
  operator-test: specific operational tasks per runbook
  approver-test: approve without executing decryption themselves
```

Choose a key management mechanism suited to the available environment, then map each conceptual permission to the mechanism's actual capabilities. Do not copy illustrative configurations as runnable policies.

### Step 2: Identify controls at each layer

For each permission, document who checks:

- Identity platform checks workload or human.
- Key service checks action on key ID.
- Application checks tenant and object.
- Approval workflow checks purpose and scope.
- Job system checks expiration, idempotency, and execution state.
- Evidence system links events.

An attribute checked by no component is a design flaw, even if it appears in documentation.

### Step 3: Verify scenarios

| Scenario | Expected result |
|---|---|
| Writer encrypts test data using assigned key | Allow |
| Writer calls decrypt | Deny |
| Reader uses unrelated key | Deny |
| Tenant-A user reads invoice-B | Application denies before calling decryption |
| Client edits tenant header to match invoice-B | Does not change effective permissions |
| Export runs per valid plan within expiration | Allow within plan scope |
| Export adds an invoice post-approval | Deny or require new approval |
| Export changes destination | Deny or require new approval |
| Two workers concurrently start a single-use operation | Does not create two executions outside design |
| Job retries after partial data delivery | Does not duplicate delivery or exceed approved scope |
| Operator self-grants to decrypt | Blocked by permission separation |
| JIT permission expires before next sensitive operation | Stop that operation and record evidence |
| Revoke workload permission and re-call via real path | Blocked after relevant revocation mechanisms take effect |
| Search logs of runs | Has reconciliation metadata, no keys or plaintext |

For revocation cases, record change time, active sessions or caches, and retry time. If still succeeding, distinguish a leftover permission path from latency or cached material; do not conclude immediately based on a single policy line.

### Step 4: Finalize evidence

Exercise results should include:

- Matrix of principals, actions, keys, and scopes.
- List of paths capable of re-granting permissions.
- One successful operation and several denied cases with correlation IDs.
- How permissions are revoked and verified.
- Dependency list prior to rotation, disable, or deletion.
- Limitations that the test environment has not yet proven.

Do not put secrets, data keys, or plaintext into the report as evidence.

## 14. Common mistakes and design fixes

### Granting full permissions because the application uses many keys

A wildcard solves configuration quickly yet expands blast radius. Instead, define the key set each function needs, the mechanism updating that set, and who may modify that update mechanism.

When attribute-based permissions are truly needed, protect both attributes and principals able to alter attributes. A policy relying on tags is no safer if the workload tags itself to open permissions.

### Assuming key administrators cannot read data

If administrators can edit any policy, self-assign permissions, or restore keys elsewhere, they may gain indirect data access capabilities. Restrict self-grant paths and place sensitive changes under independent control.

### Sharing identity between writer and reader

Shared identity loses the ability to grant encryption without decryption, while reducing accountability. Separate identities by function when separating permissions and operating separate lifecycles.

### Assuming an HSM solves application authorization by itself

A key-protection mechanism helps keep key material inside a managed boundary. It does not automatically know whether an end user is allowed to read a specific invoice or sign a specific transaction.

If a valid principal is allowed to request overly broad sensitive operations, non-exportable keys still do not prevent functional abuse.

### Equating rotation with revocation and data-exposure response

Rotation can be one step, yet you must also examine principal permissions, access sessions, already-decrypted data, cached material, and old-key dependencies. Incident response reports must record outcomes for each item, not just a "rotated" mark.

### Deleting keys to block one person's access

If the goal is blocking one principal, evaluate permission revocation and stopping access sources first. Deleting keys can cause all workloads to lose data-processing capability and cannot retrieve already-copied plaintext.

### Logging full requests for easier investigation

Requests can contain sensitive data, tokens, or key material. Design logs with an allowlist of loggable fields, data masking, and read access controls. Check error and debug paths too, not just success paths.

## 15. Questions to answer before granting permissions

Before a key permission change, designers should be able to answer:

1. Which exact operation does the principal need and for which function?
2. Which key IDs, environments, and datasets does the permission apply to?
3. Where will plaintext or signature results go?
4. Who checks business permissions the key service cannot know?
5. Does the principal have a path to edit policies, create grants, or swap identities to expand permissions?
6. Is this a standing workload permission or a human operation needing JIT?
7. Upon revocation, which sessions, caches, or materials can continue being used?
8. Who approves lifecycle changes and who verifies dependencies?
9. Is evidence sufficient for reconciliation without exposing secrets?
10. If a workload is compromised, how do boundaries outside the process still limit blast radius?

A sound key management permission design clarifies both direct permissions and re-delegation paths. It ties cryptographic operations to application purpose, bounds authority to needed scope, and maintains evidence throughout the key lifecycle.
