# State Encryption, Access Control, Versioning, and Backup

State is critical operational data in an Infrastructure as Code (IaC) system. In Terraform, state links resource addresses in configuration to real objects on the platform while storing attributes the tool needs to plan subsequent runs. If state is exposed, modified erroneously, lost, or overwritten by a concurrent run, a team can lose resource management tracking, cause unintended changes, or disrupt operations.

State can contain identifiers, configurations, and sensitive data returned by providers. Therefore, state must be protected like a sensitive datastore: encrypted in transit and at rest, access-controlled, versioned, backed up recoverably, and guarded against uncoordinated writes. These controls address distinct risks and must work together.

## 1. What does state store and why must it be protected?

In Terraform, state maps a resource in configuration, such as `aws_instance.app`, to the identifier of the real virtual machine on the platform. State may also contain:

- IDs and attributes returned by providers.
- Input values and attributes computed during resource creation.
- Relationships between resources and information needed to track lifecycles.
- Root module outputs, including outputs marked sensitive.
- Certain secret values or connection details that providers persist in state.

Marking a variable or output with `sensitive = true` mainly controls how Terraform displays the value in certain messages and UIs. It does not guarantee the value is excluded from state or plan files. Accordingly, never treat state as harmless data simply because the configuration hides a password in the terminal.

If unauthorized users can read state, they can gather details on networks, resources, identifiers, and sometimes secrets. If unauthorized users can write state, they can corrupt resource mappings, causing the next run to produce wrong plans or miss managed objects. Deleting state can also destroy resource tracking even while cloud resources continue running.

## 2. Storing state in an appropriate backend

During individual work, Terraform can store state locally in a `terraform.tfstate` file. This is convenient for experimentation, yet struggles to satisfy team requirements for collaboration, access control, concurrency locking, and recovery. Local files can also be copied, synced to personal cloud drives, or committed accidentally to Git.

For shared environments, use a managed and protected remote backend. Depending on the tool and platform, the backend can be object storage or a dedicated state service. When choosing a backend, evaluate:

- Encryption in transit and at rest.
- Authentication, fine-grained authorization, and access logs.
- State locking or mechanisms preventing concurrent writes.
- Versioning or version history of state objects.
- Backup, recovery, and retention periods for old versions.
- Ability to isolate state by environment, team, or ownership boundary.
- Availability and recoverability of the backend service itself.

The backend should sit within a separately governed administrative scope. Do not place production state in a bucket or container where every runner, user, or project has read and write access.

## 3. Encrypting state in transit and at rest

Encryption reduces the risk of state exposure if data is intercepted on the wire or accessed improperly at rest. Two primary layers must be considered.

### Encryption in transit

Connections between the Terraform runner, providers, and the backend should use TLS/HTTPS as required by the service. Never disable certificate verification to bypass connection errors. When using proxies or internal certificates, configure an appropriate trust chain.

Encryption in transit protects data on the network, but does not replace access control. An identity granted read access to state can still retrieve the data once the TLS connection is established.

### Encryption at rest

The backend must encrypt stored data at rest. Depending on the platform, you can use provider-managed keys or customer-managed keys. Organization-managed keys allow control over usage policies, decryption permissions, and rotation schedules, though they also add operational responsibility.

Example Terraform S3 backend configuration:

```hcl
terraform {
  backend "s3" {
    bucket       = "org-iac-state"
    key          = "production/application/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    kms_key_id   = "arn:aws:kms:ap-southeast-1:111122223333:key/example-key-id"
    use_lockfile = true
  }
}
```

This is an illustrative example; the bucket, KMS key, access permissions, and backend settings must be created and verified separately. `kms_key_id` should point only to a properly governed key. `use_lockfile` requires a Terraform version supporting this S3 locking mechanism. Other backends use different syntax and encryption/locking mechanisms.

When using organization-managed keys, ensure:

- Only the backend and authorized identities have permission to use the key.
- Key policies do not permit unnecessary users to decrypt state.
- Rotation procedures exist and preserve the ability to decrypt older backups.
- Disabling or deleting keys is tightly controlled, as it can render state and backups unrecoverable.
- Key usage is logged and monitored.

Local disk encryption on workstations or runners provides an extra layer of protection. However, do not assume Terraform automatically encrypts local state files using the same mechanism as a remote backend. Local files require proper filesystem permissions and must not reside in uncontrolled shared directories.

## 4. State access control

A key principle is granting access only to people and processes that genuinely need to interact with state. Read access is sensitive because state can contain secrets; write access has even greater impact because it can alter how Terraform tracks and manages resources.

Permissions can be divided by role:

| Role | Appropriate permissions | Notes |
|---|---|---|
| Developer | Read code and generate plans within permitted scope | Do not grant production state write access by default |
| CI plan job | Read state and query APIs needed for planning | Use a dedicated identity scoped by environment |
| CI apply job | Read/write state and modify approved resources | Run only after review and approval conditions |
| State administrator | Administer backend, policies, versioning, and recovery | Administrative duties separated from routine deployments |
| Auditor | Read logs and permitted evidence | No permission to modify state or resources |

Not every organization completely separates plan and apply into two identities, yet it is essential to recognize that plan needs state read and resource query permissions, while apply needs state write and resource modification permissions. Separating permissions limits blast radius if a job or credential is abused.

Recommended controls:

- Use separate roles or workload identities per pipeline and environment.
- Prefer short-lived credentials; avoid storing long-lived access keys in repositories.
- Scope permissions by bucket/container, object key, workspace, or state boundary.
- Separate encryption key administration from data read permissions where appropriate.
- Enable audit logging for read, write, delete, permission-change, and key-usage events.
- Review permissions periodically and revoke access when users or jobs no longer need it.

Never use one all-powerful admin account across every environment simply to simplify pipeline setup. If a dev runner is compromised, its credentials must not grant read or write access to production state.

## 5. State locking and concurrent write control

State locking prevents multiple processes from simultaneously running operations that could overwrite each other's state. When a Terraform command requires a backend lock, the process holds the lock for the duration of the operation and releases it upon completion.

Locking solves concurrency; it does not encrypt state, back up state, or prevent an authorized user from modifying data out-of-band. Those are separate controls.

When encountering a state-locked error:

1. Identify which job or user holds the lock.
2. Check whether that process is still running or terminated abnormally.
3. Release the lock only after confirming no operation is still active.
4. If `terraform force-unlock` is needed, verify the exact lock ID and understand the risks first.

Never automatically run `force-unlock` whenever a pipeline fails. If another process is still applying, breaking the lock can let two processes write state concurrently and produce inconsistent results.

## 6. State versioning

Versioning preserves prior versions of a state object when supported by the backend. If the latest state is written erroneously or deleted accidentally, operators can locate an earlier version for investigation or recovery.

With object storage, versioning typically retains previous versions of the same object key. Each new write creates a new version; a deletion may create a delete marker or deletion state depending on the service. Understand the specific backend behavior and enable versioning before relying on it.

Versioning policies should specify:

- How long old versions are retained.
- Whether more versions should be retained for production.
- Who is allowed to list, download, delete, or restore versions.
- How versions are protected against bulk deletion.
- How storage costs and retention periods are managed.
- How old encryption keys remain capable of decrypting retained versions.

Versioning does not replace independent backups. If an admin account is compromised and an attacker deletes both objects and version history, versioning within the same permission scope may not provide sufficient protection. For stricter requirements, use cross-account or cross-region replication, retention locks, or appropriate immutability controls.

## 7. State backup

Backups create a usable copy when the backend fails, data is corrupted, or needed versions become unavailable. A backup strategy should clearly define:

- **Frequency:** on every change, on a schedule, or both.
- **Scope:** production state, critical states, backend configuration, and required metadata.
- **Location:** stored separately from the primary source with distinct access controls.
- **Encryption:** protecting backup copies and decryption keys.
- **Retention:** how long copies are kept per operational and audit requirements.
- **Integrity:** how copies are verified to be complete and readable.
- **Recoverability:** responsible owners, procedures, and target recovery times.

State backups and application data backups are two different things. State stores only resource management metadata; it does not replace database snapshots, object storage backups, volume replicas, or application data recovery plans. An infrastructure protection strategy needs both types of backups as required.

If the backend supports versioning and independent backups, consider both layers. Versioning supports rapid recovery of an object version; independent backups reduce risk if the primary account or backend is compromised or becomes unreachable.

## 8. Restoring state during an incident

Restoring state requires caution because state describes the relationship between configuration and real infrastructure. Restoring an older version does not turn back time on cloud infrastructure. It restores only management data. If infrastructure changed after the backup timestamp, the old state may no longer accurately reflect real resources.

A controlled recovery workflow includes:

1. **Halt write processes.** Pause pipelines and change requests so no new apply runs during recovery.
2. **Scope the incident.** Identify the state key, environment, start time, and action that may have corrupted or lost state.
3. **Inspect history.** Review audit logs, object versions, backups, and run history to select the right candidate.
4. **Create a separate recovery copy.** Download or copy the selected version into a restricted area; verify the file is readable and decryptable.
5. **Reconcile with real infrastructure.** Identify which resources were created, updated, or deleted since the chosen state's timestamp.
6. **Approve restoration.** Responsible owners confirm the version, scope, and state update plan.
7. **Restore using supported backend mechanisms.** Maintain exclusive write access while replacing state and keep the current copy for investigation.
8. **Plan reconciliation.** Run an appropriate plan and inspect proposed creates, updates, replaces, or destroys; use a refresh-only plan when evaluating state against infrastructure.
9. **Resolve discrepancies.** If resources are untracked or IDs mismatch, evaluate import, state move, or configuration updates using supported workflows.
10. **Reopen deployments.** Resume pipelines only after state, infrastructure, and the plan have been verified and approved.

Never overwrite production state with an old backup file merely because the file is readable. An old state can make Terraform think new resources do not exist yet or keep tracking deleted resources. A post-restore plan could propose duplicate creations, accidental deletions, or replacements of live user-facing resources.

Commands like `terraform state push` can replace state and must be used with extreme care. Do not manually edit state JSON as a routine fix. Use tool-supported workflows and commands, save a copy beforehand, and review the plan afterward.

## 9. Testing recoverability

A backup that has never been test-restored does not prove an organization can recover during an incident. Conduct scheduled drills and record results.

A test exercise can be performed in an isolated recovery environment:

- Select a backed-up state version.
- Verify access permissions and encryption keys still work.
- Restore into a separate test backend or sandbox area.
- Inspect state structure and required metadata.
- Reconcile against test infrastructure or an appropriate simulation.
- Generate a plan to confirm the tool can read and evaluate the state.
- Measure recovery time, log any issues, and update runbooks.

Never test-restore over active production state during a routine drill. Use an isolated environment to validate the procedure first, then rehearse production recovery under an approved plan.

Metrics to track may include Recovery Time Objective (RTO) for recovery duration, Recovery Point Objective (RPO) for maximum acceptable change loss, backup success rate, and restore drill success rate. Specific targets should match infrastructure criticality.

## 10. Isolating state by environment and ownership

Separating state limits blast radius and isolates permissions. For instance, dev, staging, and production can use distinct state keys or workspaces. Platform teams can also own separate states for networking, databases, and applications when resource lifecycles are independent.

Separation should follow real management boundaries:

- Who is responsible for the resources?
- Which resources must be created or changed together?
- Which pipelines have permission to read and write state?
- Are there shared resources outside the state's scope?
- Do backup and recovery requirements differ by environment?

Avoid splitting too finely to the point where cross-state dependencies become hard to orchestrate. Conversely, one single state for the entire organization can create overly wide permission scopes, prolonged lock contention, and large blast radius on mistakes.

When a resource moves from one state to another, follow a clear handoff workflow so neither two states nor zero states manage the object. Coordinate write freezes, backups, mapping transfers, and post-handoff plan checks.

## 11. Observing and auditing state activity

To investigate incidents, teams need to know who accessed or modified state, when, from which pipeline, and in what environment context. Enable audit logs on the backend and key management platform, then correlate them with CI/CD logs.

Events worth monitoring:

- Reading, writing, deleting, or restoring state objects.
- Acquiring, releasing, or force-unlocking state locks.
- Modifying backend access policies or encryption keys.
- Downloading state or plan artifacts.
- Changing versioning, retention, or backup policies.
- Changing pipeline identities, roles, or credentials.

Logs must be protected from tampering and restricted to authorized readers. Do not dump full state contents into logs for debugging. Record object identifiers, timestamps, actors, request IDs, and operation outcomes without exposing sensitive values.

## 12. Example production state protection design

A team uses Terraform to manage production infrastructure on AWS. The team stores state in a dedicated S3 bucket with versioning enabled and encryption via an organization-managed KMS key. The backend uses lockfile if supported by the deployed Terraform version. The bucket policy restricts access strictly to the production pipeline role and the state administrator group within required scopes.

Pipelines receive short-lived credentials via roles. The plan job has state read and resource query permissions; the apply job has state write and resource modification permissions after pull request approval. Audit logs from object storage and KMS are forwarded to a centralized logging system.

A scheduled backup process replicates critical state versions to a separate storage area with its own encryption and retention. The team practices restoration in a test environment, verifying decryption, state reading, and plan generation. Database and application data backups are governed by separate policies, since state does not contain application data copies.

When an apply fails while writing state, the team pauses the pipeline, inspects audit logs and version history, selects the proper state version, and restores per procedure. The team then reconciles state against real infrastructure and reviews the plan before permitting further applies. This approach reduces the risk of restoring an old state that causes Terraform to act erroneously on running resources.

## 13. Key points to remember

- State can contain sensitive data; protect state like a secret store and critical operational data.
- Use a remote backend for teams, encrypt in transit and at rest, and restrict read/write permissions by role.
- Separate plan, apply, and backend administration permissions when risk warrants it.
- State locking prevents concurrent writes; it does not replace encryption, authorization, versioning, or backups.
- Enable versioning and retention to preserve state history; protect version deletion permissions and decryption keys as well.
- Back up state to a separate location and test restores periodically.
- State backups do not replace backups of database data, volumes, or object storage.
- Restoring state does not restore cloud infrastructure; always reconcile the chosen state with real resources.
- Never overwrite production state with an old copy without halting write processes and assessing impact.
- Monitor audit logs across the backend, encryption keys, and pipelines to trace all critical operations.

State is a core part of the IaC lifecycle. When encryption, authorization, concurrency locking, versioning, and backups are designed together, teams can protect infrastructure management data and recover in a controlled manner when incidents happen. A backup's value is proven only when the organization can restore it, reconcile it against real infrastructure, and resume management without causing unintended changes.
