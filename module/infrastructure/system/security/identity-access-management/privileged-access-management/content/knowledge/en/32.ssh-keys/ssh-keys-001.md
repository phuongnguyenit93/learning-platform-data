# SSH key inventory

## 1. Lesson objectives

In Privileged Access Management (PAM), SSH key inventory is the process of identifying **which keys exist, which person or workload uses them, where they are permitted to access, with what privileges, and until when they are allowed to remain**. A list of `.pub` files does not answer these questions.

After this lesson, you will be able to:

- Distinguish user authentication keys, host keys, SSH certificates, and authorization configuration points.
- Use fingerprints to reconcile the same public key across multiple systems.
- Design a key inventory and a grant relationship inventory sufficient for least privilege, revocation, and auditing.
- Collect evidence within an authorized scope, limit sensitive data, and clearly record what could not be observed.
- Turn findings such as orphaned keys, root privileges, access paths outside PAM, or overdue exceptions into actionable tasks with accountable owners.

This lesson uses OpenSSH examples on Linux. File locations, identity mechanisms, supported options, and log collection methods depend on the actual system. Do not apply sample paths verbatim to every host.

## 2. Why does PAM need an SSH key inventory?

Suppose a company manages 120 servers. The operations team states that all administrative access goes through a bastion and must be approved. However, an old public key belonging to a former engineer still appears in `/root/.ssh/authorized_keys` on three servers. The current firewall blocks direct access, but a future network change could reopen that path.

Three things must be distinguished:

1. Whether the key is still configured to grant access.
2. Whether a network path is currently usable.
3. Whether there is evidence that the key was used within a specific time window.

Observing no logins does not mean a key has been revoked. Having no network path today also does not prove that the configured privileges are appropriate.

PAM needs an inventory to understand the full privileged surface before deciding to vault keys, rotate keys, move to short-lived certificates, or enforce Just-in-Time (JIT) access. Missing a single trust point can leave an alternative SSH path open even after closing access at the PAM gateway.

A useful inventory must support answering the question:

> “If a key with fingerprint X is compromised right now, which grant relationships do we need to inspect and revoke, who approves the change, and how do we verify complete remediation?”

## 3. Easily confused objects

| Object | Role | What the inventory should record |
|---|---|---|
| User or workload private key | Proves possession during authentication | Key holder, custody method, device or system holding the key; do not collect the private key value |
| Corresponding public key | Public material identifier used for authentication | Fingerprint, key type, evidence source, and grant relationships |
| `authorized_keys` | One configuration source of accepted public keys for a target account | Host, target account, path, and options attached to each entry |
| SSH host key | Helps clients verify server identity | Host or endpoint, host key fingerprint, verification source, and lifecycle |
| `known_hosts` | Client-side trust point for servers or host CAs | Client scope, endpoint, and trust management policy |
| SSH user certificate | Public key signed by a CA with attributes and validity period | CA, serial, key ID, principals, validity period, constraints, and issuance source |
| SSH agent | Provides signing capability to a client using loaded or device-backed keys | Device, session, forwarding policy; this is not a system-wide inventory |

A public key is not a secret equivalent to a private key, but a public key inventory still reveals account structures, critical systems, and access relationships. Grant read access to the inventory strictly on a need-to-know basis.

### 3.1. A public key does not carry full access privileges by itself

A single public key may be accepted under the `deploy` account on host A and the `root` account on host B. Post-login privileges also depend on `sudo`, groups, ACLs, forced commands, and service configurations.

Therefore, you cannot assign a single label like “read-only” to an entire key and apply that label everywhere. Privileges must be described per relationship between a key and a target.

### 3.2. Host keys differ from user keys

A host key answers the question “Am I connecting to the right server?”. A user or workload key answers the question “Is this subject allowed to authenticate to the target account?”.

Both groups can be part of an SSH key management program, but they must have separate object types. Do not count host keys toward the count of privileged user keys.

### 3.3. Having certificates does not eliminate inventory work

When a server trusts a user CA, there does not necessarily exist a line per user public key in `authorized_keys`. Access can come from the trusted CA, allowed principals, and certificate constraints.

The inventory must track **authorization mechanisms**, rather than only scanning public key files.

## 4. Scope and inventory units

Before collecting data, clearly define the authorized scope: environments, host groups, accounts, configuration sources, PAM control points, and log sources. Do not expand collection to out-of-scope networks or accounts.

At least four record types should be separated:

1. **Subject:** employee, contractor, machine account, service, or workload.
2. **Key:** identified public key with its own identifier and lifecycle.
3. **Grant relationship:** a key or certificate mechanism permitted to authenticate to an account on a target.
4. **Observation evidence:** which data proves the record, where it was collected from, when, and what limitations remain.

One key provisioned across 50 servers can still be a single key record with 50 grant relationships. If the same key appears twice in one file, keep trace of both occurrences to fix the configuration; do not assume they are two different keys.

~~~mermaid
flowchart LR
    S["Person or workload"] -->|uses| K["Public key / fingerprint"]
    K --> G1["Grant: bastion / ops"]
    K --> G2["Grant: app-prod-01 / deploy"]
    G1 --> R1["Approved operational privileges"]
    G2 --> R2["Forced command and post-login privileges"]
    E["Configuration, management sources, logs"] -. evidence .-> G1
    E -. evidence .-> G2
~~~

The diagram shows that one key can have multiple grants. Revoking a key must address all related grants in scope, not just edit a single entry in a vault.

## 5. Inventory data design

### 5.1. Key record

The following fields form a reference model, not a mandatory OpenSSH schema.

| Field | Meaning |
|---|---|
| `key_id` | Stable internal identifier; do not use comments as identifiers |
| `fingerprint_sha256` | Fingerprint computed by SSH tooling from the public key |
| `key_type`, `key_size` | Key algorithm and parameters appropriate for that type |
| `subject_type` | Human, workload, break-glass, or a defined convention |
| `owner_id` | Owner identifier reconciled with the identity management source |
| `accountable_team` | Team responsible for remediation when the owner is unavailable |
| `custody_type` | For example security device, agent, CI platform, or vault |
| `custody_reference` | Controlled reference ID, containing no secrets or access tokens |
| `first_observed_at` | Timestamp when the inventory first observed the key |
| `created_at` | Record only if a reliable key creation source exists |
| `review_due_at` | Deadline by which usage need must be reconfirmed |
| `lifecycle_state` | Candidate, active, retirement-pending, retired, or internal states |
| `owner_verification` | Who verified the owner, via which process, and when |
| `evidence_ids` | Related evidence records |

`first_observed_at` is not the key creation date. File modification times can change during copies or redeployments, so do not use them as definitive evidence of key age.

A populated owner field can still be wrong. A “verified” field requires a reconciliation source or accountable confirmation, not merely a name inferred from a comment.

### 5.2. Grant record

| Field | Meaning |
|---|---|
| `grant_id` | Distinct identifier for the grant relationship |
| `key_id` or `trust_policy_id` | Direct key or certificate trust policy |
| `asset_id`, `environment` | Standardized asset and environment |
| `endpoint`, `port` | Observed connection endpoint; supports hosts with multiple SSH instances |
| `target_account` | Target account on the host |
| `authorization_source` | File, lookup command, identity directory, CA configuration, or other source |
| `source_reference` | Reference to the configuration location and entry position |
| `effective_options` | Restrictive options on the authorization entry |
| `privilege_summary` | Direct privileges and verified privilege escalation paths |
| `approved_access_path` | Bastion/PAM or permitted access route |
| `approval_reference` | Ticket, decision, or policy approval |
| `valid_until` | Time when access should end according to policy |
| `last_observed_use` | Most recent evidenced use within the stated log window |
| `observed_at`, `collector_id` | Collection timestamp and collector source |
| `review_state` | Review status and assignee |

Distinguish `valid_until` in the inventory from system-enforced expiration. Filling an expiration date into a management database does not automatically stop a static public key entry from working.

If using OpenSSH expiration options, you must verify supported versions, syntax, system clocks, and evidence that the configuration is applied. Certificates with signed validity periods must likewise be checked against the actual authentication configuration.

### 5.3. Condensed record example

~~~yaml
key:
  key_id: KEY-0042
  fingerprint_sha256: "<full SHA256 fingerprint returned by ssh-keygen>"
  subject_type: workload
  owner_id: svc-release-prod
  accountable_team: platform-release
  custody_type: managed-ci-secret-store
  custody_reference: ci-secret-record-184
  owner_verification: "IAM-REVIEW-2026-014"
  lifecycle_state: active

grant:
  grant_id: SSH-GRANT-0087
  key_id: KEY-0042
  asset_id: app-prod-01
  environment: production
  endpoint: app-prod-01.internal
  port: 22
  target_account: deploy
  authorization_source: authorized_keys
  source_reference: "/home/deploy/.ssh/authorized_keys; observed-entry=3"
  effective_options:
    - 'from="10.20.30.40/32"'
    - 'command="/usr/local/sbin/release-entrypoint"'
    - no-agent-forwarding
    - no-port-forwarding
    - no-pty
    - no-user-rc
    - no-X11-forwarding
  privilege_summary: "Runs reviewed entrypoint only; sudo privileges not yet verified"
  approval_reference: CHG-1842
  valid_until: "<administrative milestone; requires separate revocation mechanism>"
  review_state: needs-privilege-verification
~~~

This is illustrative data, not a deployable configuration file. The displayed options do not prove the wrapper command is safe: you must still check script modification permissions, input handling, and elevated privileges of the target account.

## 6. Fingerprint: the foundation for key reconciliation

### 6.1. Do not use filenames or comments as primary keys

Names like `id_ed25519.pub`, `deploy-prod.pub`, or comments like `alice@laptop` can change. One key can be copied into multiple files with different comments. Conversely, the same comment can be used for multiple keys.

Use fingerprints under a consistent convention for comparison:

~~~bash
ssh-keygen -lf /path/to/approved-user-key.pub -E sha256
~~~

Example output format:

~~~text
256 SHA256:<full-fingerprint-value> alice@workstation (ED25519)
~~~

Store the full fingerprint without truncation as the system identifier. The comment is merely metadata supplied by whoever created or edited the file.

An SSH fingerprint is not the SHA-256 hash of the entire text file. Computing a hash directly over the file means changing whitespace, line endings, or comments changes the file hash even though the public key remains the exact same key. File hashes are useful for protecting evidence integrity, but must be stored separately from the public key fingerprint.

### 6.2. Reading multi-line authorization files

For OpenSSH-formatted files supported by the tool:

~~~bash
ssh-keygen -lf /home/deploy/.ssh/authorized_keys -E sha256
~~~

This command retrieves fingerprints, but does not replace parsing each entry and its options. If the tool reports an error, record the error and line location for inspection; never turn a read failure into a conclusion of “no keys”.

An `authorized_keys` line may look like:

~~~text
from="10.20.30.40/32",command="/usr/local/sbin/release-entrypoint",no-agent-forwarding,no-port-forwarding,no-pty ssh-ed25519 <PUBLIC_KEY_BASE64> release-job
~~~

Do not naively split lines by whitespace to pick fixed columns, because the options section can contain quoted strings. Do not run `eval` or execute the `command=` value while parsing data. In real collection tooling, use a format-aware parser with input validation and preserve raw evidence in a protected store.

The `<PUBLIC_KEY_BASE64>` value above is a placeholder, not a valid public key.

### 6.3. For certificates

Public certificate attributes can be inspected with:

~~~bash
ssh-keygen -Lf /path/to/user-cert.pub
~~~

Record at least the certificate type, associated public key, signing CA, serial, key ID, principals, validity period, critical options, and extensions. The key ID is a label set by the issuer; it does not by itself guarantee accurate mapping to personnel.

The identifier for a certificate issuance event should include the CA and issuance metadata, not just a standalone serial. CA processes must enforce serial conventions and traceability. An expired certificate does not prove all static public key paths for the same person have been removed.

## 7. Multi-source inventory collection

### 7.1. Start from the asset catalog and management sources

Take the host scope from an approved asset management source rather than randomly scanning the entire network. Reconcile at least:

- PAM and bastion systems: managed targets, accounts, mechanisms for injecting keys or certificates into sessions.
- Configuration tools: deployed templates and public key declarations.
- IAM systems: active subjects, departed personnel, or expired contracts.
- CI/CD platforms: workloads holding keys, deployment environments, and owning teams.
- Actual target configuration: whether accepted privileges match declarations.
- Log sources: usage evidence and observable time coverage.

Declarative sources answer “what should exist”; actual configuration answers “what exists”. These two datasets must be reconciled, not substituted for one another.

### 7.2. Inspect effective SSH configuration

Do not assume every system uses `~/.ssh/authorized_keys`. Directives such as `AuthorizedKeysFile`, `AuthorizedKeysCommand`, `TrustedUserCAKeys`, `AuthorizedPrincipalsFile`, and principal lookup mechanisms can change authorization sources.

Example configuration check using OpenSSH in an authorized test context:

~~~bash
sudo /usr/sbin/sshd -T \
  -C user=deploy,host=runner.example.internal,addr=10.20.30.40,laddr=10.50.0.12,lport=22
~~~

The values in `-C` represent connection context for evaluating configuration, not an actual login and not proof that a connection succeeded. Here, `host` is the connecting client host context for evaluation, not the target asset name in the inventory.

If the running instance uses a custom configuration file or different startup flags, inspect that exact configuration. A single default `sshd -T` result does not automatically represent every instance or every `Match` block.

Avoid missing:

- Included configuration files.
- Accounts and source addresses governed by different `Match` blocks.
- Multiple SSH services, ports, or containers on the same host.
- Authorization sources from identity directories, centralized management systems, or lookup programs.
- Differences between on-disk configuration and the configuration currently loaded by the running process.

Viewing configuration does not require reloading the service. Any configuration change belongs to a separate change workflow.

### 7.3. Identify accounts and home directories from authoritative sources

Do not only list `/home/*`. Root accounts, service accounts, and NSS/LDAP accounts may have home directories elsewhere. In a Linux environment authorized for querying, you can start with:

~~~bash
getent passwd
~~~

Results depend on the identity source and system enumeration capability. For directories that do not permit full user enumeration, coordinate with the identity management source to build the target account list. Absence from enumeration output is not sufficient to conclude an account does not exist.

Collect according to the account list and paths determined from effective configuration. Also record permission denied errors, missing files, non-standard paths, or unreachable lookup sources.

### 7.4. Keep discovery read-only

Do not test every key by attempting bulk logins to “verify the inventory”. Doing so can trigger alerts, affect connection limits, and require private key access outside the collection scope.

Do not gather private key files into a central directory. The inventory only needs public metadata and controlled references to custody locations. If a private key is found outside an approved location, record its location and route it to the appropriate remediation workflow; never put key values into tickets, shared terminals, or reports.

A good collector should return both data and status:

~~~text
asset=app-prod-01
account=deploy
source=authorized_keys
collection_state=success
observed_entries=2
observed_at=<UTC-timestamp>

asset=legacy-db-01
account=root
source=authorized_keys
collection_state=permission_denied
observed_entries=unknown
observed_at=<UTC-timestamp>
~~~

`unknown` is different from `0`. If the system could not be observed, it must not be counted as verified to have no keys.

## 8. Points to inventory beyond authorized_keys

### 8.1. AuthorizedKeysCommand and centralized sources

A lookup program can fetch public keys from an IAM system or management store. The inventory must identify the data source, user mapping logic, caching mechanism, who has permission to modify the source, and how long changes take to take effect.

Do not execute lookup programs under privileged accounts solely to inspect output. Use an approved interface or a collection method confirmed by the system owner.

Specifically check for cases where a centralized source revoked access but a local file still accepts the public key. Revocation in one source does not mean all other sources reject the key.

### 8.2. User CAs and principals

When using certificates, create a trust policy record containing:

- Trusted CA public key and its fingerprint.
- Set of hosts or accounts trusting that CA.
- Source of permitted principals and mapping logic.
- Certificate issuance approval workflow, validity periods, and constraints.
- Traceability of issuance history.
- Revocation mechanisms, such as `RevokedKeys` or KRL if used by the system.
- Distribution status of revocation data to targets.

A trusted CA public key is not enough to conclude that any certificate signed by that CA can log in: certificate type, principals, validity period, options, account policies, and other conditions still affect the decision.

### 8.3. Bastion, proxy, and agent forwarding

Record both hops if a session traverses a bastion: user to bastion, and bastion or client to target host. A fingerprint appearing in bastion logs is not necessarily the fingerprint seen by the target host.

`ProxyJump` does not inherently mean the private key must be stored on the bastion. Conversely, agent forwarding does not necessarily copy the private key onto the intermediate host, but it can allow a party with access to the agent socket to use signing capabilities during the relevant period.

The inventory must show whether forwarding is allowed, where, and under what conditions. Do not use wording like “the private key is not copied so there is no risk”.

### 8.4. CI/CD platforms and workloads

An SSH key in CI might only pull source code, deploy applications, or run privileged maintenance commands. It must be inventoried by actual privileges on the target, not by secret name or pipeline name.

For keys shared across multiple jobs, record all related workloads and the difficulty of revocation. An owner listed simply as “DevOps” is too vague and slows incident response; an accountable team and specific workload identifier are required.

## 9. Reconciling identity, privileges, and usage evidence

### 9.1. Verify owners across multiple sources

You can start from key issuance systems, configuration sources, and IAM systems. Then require the owner or accountable team to confirm current need and purpose.

Do not treat the following as sufficient evidence:

- A comment containing an email address.
- A filename containing an employee name.
- A file residing in someone's home directory.
- Assuming the last person who edited a template owns every key in that template.

If unverified, store `owner_verification=pending` and keep an “unknown owner” finding open. Do not temporarily assign someone just to make the issue disappear.

Keys shared by multiple people weaken accountability. When immediate replacement is not possible, document the sharing and compensating controls; do not record them as well-managed individual keys.

### 9.2. Determine privileges in context

A non-root target account can still administer the entire system via `sudo`, permissions to edit service units, container runtime access, or highly privileged groups. Conversely, an entry forced to run a specific command may only permit narrow operations.

The inventory should distinguish:

- Observed authentication privileges.
- Verified post-login privileges.
- Privilege escalation potential requiring further inspection.
- Whether conclusions are policy-based or backed by technical evidence.

Do not automatically label an account “least privilege” simply because it is named `deploy` or `readonly`.

### 9.3. Interpret last-used accurately within limits

Depending on configuration, logs can provide the target account, timestamp, connection source, and fingerprint. Logs must be reconciled across the right hop, time zone, retention period, and enabled verbosity level.

Every `last_observed_use` value must include an observation window. For example:

~~~text
last_observed_use: not found
observation_window: 30 days
coverage: complete logs for 27/30 days
meaning: no usage evidence observed within currently available data
~~~

Do not turn this into “key has never been used”. A quarterly recovery job can be legitimate even if absent from last month's logs. Revocation decisions must combine owner, purpose, risk level, and change workflow.

## 10. Inventory workflow and finding remediation

### Step 1 — Finalize scope and collection permissions

Define assets, environments, account types, authorization sources, allowed data fields, and contacts for handling access errors. Standardize timestamps and asset identifiers before merging data.

### Step 2 — Collect declarations and actual observations

Collect from PAM, centralized configuration, and target hosts. Record the version or revision of management sources if available, observation timestamps, and success or error states.

Do not alter configurations during the collection step just to make the data look “cleaner”.

### Step 3 — Normalize and deduplicate

Use a consistent fingerprint to recognize the same public key; keep individual occurrences and grants separate. Normalize accounts, assets, and timestamps. Route unparseable lines to an inspection queue rather than silently ignoring them.

### Step 4 — Reconcile owners and need

Compare against IAM, workload catalogs, and approvals. Each grant requires a current purpose, an accountable party, and a review milestone. Flag unapproved access or inactive/terminated subjects.

### Step 5 — Perform risk analysis per grant

Prioritize by privilege level, asset sensitivity, scope of reuse, potential to bypass PAM, and degree of missing evidence. The same key may have a high-risk grant in one place and a legitimate grant elsewhere.

### Step 6 — Assign remediation via change management

Create tasks for revocation, owner transfer, workload key separation, centralized management onboarding, or migration to certificates/JIT. Required details include scope, dependencies, assignee, timeline, success criteria, and an approved rollback plan.

### Step 7 — Verify after changes

Re-collect from the exact authorization sources, verify removed entries, and test scheduled business tasks. Do not rely solely on a “ticket closed” status.

For static public keys, removing a grant prevents new authentication through that source once the change takes effect; it does not automatically terminate already-open sessions. During incident response, checking and terminating active sessions requires a separate task.

### Step 8 — Maintain the inventory

Combine periodic discovery with lifecycle events such as provisioning, owner changes, offboarding, pipeline updates, host additions, and revocations. Set frequency based on risk and environment rate of change.

A snapshot verified yesterday does not guarantee no new grant was added today. The inventory needs data freshness tracking and drift detection capability.

## 11. Classifying typical findings

| Finding | What to verify | Remediation direction |
|---|---|---|
| Unknown owner | Accountable party and current need cannot be identified | Reconcile provisioning sources, set a verification deadline, and act according to risk level |
| Departed owner | Access belonging to an expired subject may still remain | Prioritize verification and complete revocation of related grants |
| Single key used across environments | Blast radius upon key compromise can be large | Separate identities or keys according to appropriate boundaries |
| User key used by a service | Workload lifecycle depends on a personal account | Migrate to a workload identity with dedicated owner and process |
| Grant to root | Direct high privilege, hard to enforce separation of duties | Review necessity, individual account model, and controlled privilege escalation |
| Grant absent from PAM | An unmanaged access path may exist | Reconcile sources, access routes, and approval policies |
| No recent usage observed | May be excess privilege or an infrequently executed task | Confirm business need and log limitations before deciding |
| Declaration removed but key remains on target | Drift or deployment failure exists | Identify the authoritative source and fix synchronization workflow |
| Collection source permission denied | Actual privileges on target are unknown | Grant additional read permissions or valid observation method |
| Unparseable line | Data is not fully interpreted | Inspect format and collector; preserve raw evidence |

Key type and key size are necessary data points for checking cryptographic policy compliance. Do not equate the `ssh-rsa` public key type name with every situation using RSA/SHA-1 signatures: the key algorithm and the negotiated signature algorithm are two distinct aspects. Compliance conclusions must rely on actual policy and configuration, not only the type string in the file.

## 12. Practical scenario: one key appearing on three targets

A collection run within the production scope produces the following results. The labels `FP-A` and `FP-B` are illustrative stand-ins for full fingerprints.

| Fingerprint | Target / account | Owner evidence | Notes |
|---|---|---|---|
| FP-A | bastion-01 / an.nguyen | IAM confirms active employee | Valid operational approval |
| FP-A | db-prod-01 / root | Comment lists An's name | No matching grant found in PAM |
| FP-A | app-prod-01 / deploy | Unverified | Pipeline is believed to use this key |
| FP-B | app-prod-02 / deploy | Confirmed workload release-prod | No usage logs in 30 days |

### 12.1. Count objects accurately

There are two identified public keys and four observed grants. FP-A needs one key record with three grant relationships, not three independent keys.

FP-A's ownership status is not completely clear: An owning a copy of the public key does not prove the pipeline does not hold the corresponding private key. Custody and potential sharing must be verified.

### 12.2. Prioritized remediation

The `db-prod-01 / root` grant must be prioritized due to direct root privilege and lack of reconciliation with PAM. However, there is not yet enough evidence to conclude compromise. Operations must verify the authorization source, need, usage history, and policy before making appropriate changes.

The `app-prod-01 / deploy` grant indicates the risk of using a personal key for a workload. Verify where the key is stored and pipeline dependencies, then prepare a dedicated workload identity and migration plan.

FP-B must not be automatically deleted simply because there are no logs for 30 days. It could be a long-interval scheduled pipeline or incomplete logs. The owner must confirm the need and schedule.

### 12.3. When FP-A is reported compromised

Use the inventory to retrieve all three grants along with related configuration sources. Coordinate revocation or replacement across all sources, update centralized management configuration, review active sessions, and collect post-change evidence.

Removing FP-A only from the bastion while leaving it on target hosts means configured access still exists. Fixing only the target hosts without updating templates means the next deployment may re-add the key.

## 13. Metrics and completion criteria

An inventory cycle is complete when the scope and unobservable gaps are clearly documented, not when the report has many rows.

The following metrics can be tracked with concrete denominators and time windows:

| Metric | Interpretation |
|---|---|
| Asset collection coverage | Successfully collected assets / assets in scope |
| Authorization source coverage | Observed sources / sources identified as needing observation |
| Grant ratio with verified owner | Grants with valid owner and evidence / observed grants |
| Grant ratio with approval | Grants reconciled to an authorization decision / observed grants |
| Out-of-policy grants | Count of confirmed non-compliant grants, broken down by risk level |
| Snapshot age | Elapsed time from the latest observation to reporting time |
| Finding remediation time | From finding confirmation to verified remediation evidence |

A 100% owner attribution rate across 40% of hosts does not mean the inventory is complete. Always place uncollected counts, read errors, and unparseable lines alongside summary figures.

A minimum evidence package should answer: what was the scope, who collected it, when, from which sources, how keys were identified, which grants exist, how owners were verified, which findings remain open, and which changes were confirmed.

The evidence store requires appropriate access control, integrity protection, and retention according to policy. General reports may display only IDs and fingerprints; detailed configuration data should reside in controlled sources.

## 14. Self-practice exercises

Use simulated data; do not use real private keys or production information.

1. Create a key table with two sample fingerprints: one individual owner and one workload owner.
2. Create four grants, including one grant to root, one grant with an unknown owner, and one grant with a forced command.
3. Record the evidence source, observation timestamp, and log window separately.
4. Add one asset whose configuration could not be read. Ensure the report shows “unknown”, not “no keys”.
5. Build a remediation task list specifying owner, scope of change, and required post-change evidence.
6. Simulate a compromised key and retrieve every grant requiring action.
7. Verify that the number of unique keys differs from the number of grants and the number of configuration lines.

Deliverables are satisfactory when someone else can use your table to determine revocation scope without guessing owners from comments or accounts from filenames.

## 15. Self-check questions

**Why is counting `.pub` files insufficient for inventorying SSH privileges?**

Public keys can be copied, access can come from lookup sources or CAs, and client-side files do not fully show which targets accept the key. Grant relationships must be inventoried at effective authorization sources.

**Does one fingerprint appearing on ten hosts mean there are ten keys?**

No. It can be one public key with ten or more grants, depending on accounts and authorization sources on each host.

**Can an owner be confirmed solely from a comment in a public key?**

Not sufficiently. A comment is an editable label; you must reconcile against key issuance sources, IAM, or accountable confirmation.

**If an expiration date is recorded in the inventory, is the grant automatically revoked?**

No. An enforcement mechanism and verification evidence are required, such as grant removal, certificate mechanisms, or properly configured and supported features.

**Does the absence of a fingerprint in logs prove the key is no longer used?**

No. You must consider the log window and coverage, logging configuration, connection hops, and workload execution schedules.

**Is revoking a key from a vault enough?**

Not enough to conclude access has ended. You must address trust points and authorization sources on targets, deployment sources that could re-add the key, and any remaining active sessions or signing capabilities.

**What should a good inventory snapshot show besides discovered keys?**

Scope, timestamp, evidence sources, owners, grants, collection errors, unknowns, and open remediation tasks.

## 16. Target outcomes in PAM

An SSH key inventory provides a map from **subject → key or certificate policy → grant relationship → privileges on asset**. The map's value lies in actionability: identifying accountable parties, reducing excess privileges, finding unmanaged access paths, and performing complete revocation when required.

Maintain consistent fingerprints, verified owners, separate grants, timestamped evidence, and clear observation states. This serves as the input data for implementing vaults, credential rotation, JIT/JEA, session monitoring, and evidence-backed auditing.
