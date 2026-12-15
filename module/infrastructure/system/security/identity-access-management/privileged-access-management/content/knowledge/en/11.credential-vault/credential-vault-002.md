# Environment Separation in the Vault

## 1. Objective of Environment Separation

In a Privileged Access Management (PAM) system, the vault stores or manages credentials for administrative accounts, service accounts, and sensitive infrastructure. These credentials can unlock access to servers, databases, cloud platforms, or automation systems.

Environment separation in the vault means building boundaries so that identities, applications, administrators, and automation tasks of one environment can only use credentials within their authorized scope. A compromised development workload should not be able to retrieve production administrative passwords or trigger rotation of production credentials.

The goal is not merely to make a directory tree readable. You must control simultaneously:

- Where secrets are organized and identified.
- Which identities are authenticated, which attributes are trusted, and which policies are applied.
- Permissions to read, use, create, modify, rotate, grant access to, and delete secrets.
- Which resources the credential actually accesses, and at what privilege level.
- Platform administration privileges, encryption keys, backups, restores, and evidence streams.

Environment separation supports least privilege and reduces incident blast radius. It also enables applying different processes for JIT/JEA, approvals, rotation, monitoring, and auditing according to sensitivity.

### Defining Environments by Real Boundaries

| Environment or Zone | Questions to Clarify |
|---|---|
| Development | Who can deploy code, modify configurations, or inspect process memory? |
| Test / staging | Is there real production data or connectivity? Are administrative processes independent? |
| Production | Which credentials can alter live services or sensitive data? |
| Standby / disaster recovery | Is this part of production or a separate testing environment? |
| Sandbox or temporary environment | Who creates it, who deletes it, and how are credentials revoked at end of lifecycle? |

A standby cluster holding production data and credentials still belongs to the production protection boundary even if it does not serve regular traffic. A staging environment holding credentials that access production cannot be treated as low-risk based solely on its name.

## 2. Folder Names and Protection Boundaries Are Different Layers

A path like `prod/payments/database` expresses intent, but it only prevents access when the platform enforces authorization on that path or object. If a token is granted access to the entire store, the `dev`, `staging`, and `prod` folders all fall within that token's scope.

Multiple separation levels can be chosen depending on platform capabilities and isolation requirements:

| Separation Level | Effect | Limitations to Understand |
|---|---|---|
| Labels or naming conventions | Facilitates search, classification, and review | Does not create access control on its own |
| Objects, paths, collections, or namespaces with ACLs/policies | Restricts logical access within the same platform | May still share high-level administrators, keys, operational resources, or recovery mechanisms |
| Separate administrative domains or tenants per product capability | Separates identity configurations and administrative rights at a higher level | Must verify platform administrator rights and shared services |
| Separate instances/clusters and infrastructure accounts | Can narrow the impact of failures, admin privileges, and load between environments | More components to operate; may still share identity systems, pipelines, or root keys |
| Appropriate independent keys and infrastructure boundaries | Increases control over data, backups, and infrastructure admin rights | Effective only when key-using identities and restore paths are also properly authorized |

Terms such as `namespace`, `project`, `safe`, `folder`, or `tenant` do not share identical semantics across all products. You need to determine whether the unit actually enforces authorization, separates administration, and how parent grants affect child scopes.

A logical separation design may meet needs within a specific scope. For sensitive production workloads, stronger isolation at the cluster, administration, or key level may be warranted. Decisions must be grounded in actual privileges and acceptable impact, rather than assuming every environment needs a separate cluster or every separate folder is secure enough.

## 3. Drawing Boundaries from Workload to Target Resource

```mermaid
flowchart LR
    D[Development workload] -->|Dev identity| AD[Dev authentication and policy]
    AD --> VD[Dev secret scope]
    VD --> TD[Dev resources]
    P[Production workload] -->|Prod identity| AP[Prod authentication and policy]
    AP --> VP[Prod secret scope]
    VP --> TP[Prod resources]
    O[Authorized PAM administration] --> AD
    O --> AP
    AD --> L[Access evidence]
    AP --> L
```

The diagram depicts two permitted paths; omitting a connecting line does not prove the system blocks that path. Cross-paths must be tested: a dev workload using a prod secret, a dev token calling a prod admin API, a dev connector resetting a prod password, or a dev credential authenticating to a prod target.

In a broker model, a workload may receive only a connection rather than the secret itself. Even then, the broker must resolve the correct environment and resource. Concealing plaintext credentials does not compensate for a broker allowing arbitrary selection of a production address.

Boundaries must cover both the control plane and the data plane: modifying policies, issuing tokens, and configuring connectors belong to the control path; reading secrets, opening sessions, or rotating credentials belong to the usage/execution path. Blocking a secret-read API is insufficient if a user can still modify a policy to grant themselves read access.

## 4. Inventory and Naming Model

Before partitioning the vault, inventory existing secrets and the resources they actually unlock. Required fields include:

- Stable IDs of secrets and managed privileged accounts.
- Environment, application/service, owner, and sensitivity level.
- Target resource, credential type, and actual privileges on the target.
- Workloads, users, or brokers authorized to use the credential.
- Rotation identity, credential lifecycle, and revocation mechanism.
- Policies, storage scope, and encryption key reference if managed at that level.
- Copies, old versions, backups, and related exceptions.

Illustrative paths might be:

```text
dev/payments/database/reconcile-service
staging/payments/database/reconcile-service
prod/payments/database/reconcile-service
prod/payments/host/operations-account
```

This is a conceptual convention, not the policy or API syntax of a specific product. If the platform provides immutable IDs, bind policies, grants, and evidence to the appropriate IDs to avoid confusion when objects are renamed or moved.

A metadata record might be represented as follows, containing no secret values:

```json
{
  "secret_id": "secret:payments-prod-reconcile",
  "environment": "prod",
  "service": "payments",
  "owner": "team:payments-platform",
  "target_resource_id": "database:payments-prod",
  "target_account_id": "account:reconcile-prod",
  "allowed_workload_id": "workload:reconcile-prod",
  "rotation_identity_id": "connector:db-prod-rotation"
}
```

Environment labels must be managed by an authoritative source. If a requester can change a `prod` label to `dev` to receive a looser policy, that label is no longer a trustworthy basis for authorization. Label changes, secret moves, and target mapping updates require dedicated permissions and evidence.

### Do Not Place Secrets in Metadata

Names, descriptions, and labels may be visible to a wider audience than secret values. Do not place passwords, tokens, private keys, or information sufficient to reconstruct a credential in those fields. List permissions must also be reviewed because account names, hostnames, or application names can be sensitive.

## 5. Separating Identities and Trust Chains

Dev workloads and prod workloads require distinct identities and authorized scopes, even when running the same codebase. Issuing both a shared vault token with access across all environments eliminates the boundary at the identity layer.

For humans, separate day-to-day work identities from production administrative privileges. An engineer authorized to edit development configuration should not implicitly be allowed to view production secrets. When special privileges are needed, use a scoped, time-bound grant process, such as JIT with MFA and policy-driven approval.

For workloads, do not rely on self-asserted strings like `environment=prod` in a request. The environment must be derived from a verified identity or attributes: the workload runtime platform's attestation mechanism, a trusted identity issuer, subject, audience, and related constraints.

When using tokens or federation, verify the issuer, audience, subject, validity window, and issuance conditions. Checking `audience` alone does not prove a workload belongs to production. An identity issuer capable of arbitrarily minting production subjects also lies inside the production trust boundary.

### CI/CD Is a Cross-Environment Path Requiring Explicit Design

A pipeline may build an artifact in one zone and deploy it to production. That does not require every build job to have access to production credentials.

Separate build, test, approval, and deployment permissions according to the chosen workflow. Production deployment credentials or identities must only be granted to eligible steps, with defined scope, duration, and evidence. Examine who can modify the pipeline, alter code executed in privileged steps, or control runners; those rights can indirectly yield secret access.

Putting a production secret into a pipeline configuration variable and masking characters in logs does not create isolation if untrusted code in the job can still read and exfiltrate the secret.

## 6. Designing Policies by Environment and Action

Policies should state clearly **which subject, may perform which action, on which object, under which conditions**. Do not conflate "use secret" with full store administration.

| Illustrative Role | Necessary Permissions | Permissions That Should Not Be Implied |
|---|---|---|
| Dev workload | Use the exact dev secret for registered dev resources | Read prod secrets, modify policies, rotate prod accounts |
| Prod workload | Use the exact credential for production functionality | List all prod secrets or administer the vault |
| Dev operator | Manage the assigned dev scope | Grant production permissions to themselves or dev workloads |
| Prod rotation connector | Change credentials for assigned prod accounts | View arbitrary secrets, modify policies, or change arbitrary credentials |
| Prod access approver | Approve requests within responsibility scope | Self-use every approved secret |
| Auditor | Read metadata and evidence within scope | Read credential values or modify configurations |
| Vault platform admin | Perform infrastructure/admin tasks per defined scope | Must review indirect privileges instead of assuming inability to read secrets |

Reading a secret value, using a secret via a broker, listing, writing a new version, deleting, rotating, moving, and changing ACLs may be distinct permissions. Verify the granularity actually supported by the product.

Conceptual policy model:

```text
allow use(secret) when:
    subject is an authenticated workload
    AND subject's environment from a trusted source is prod
    AND subject.id is an authorized workload for secret.id
    AND secret.environment is prod
    AND target_resource_id matches the registered resource
    AND request is within validity and meets operational conditions

requests outside scope: deny
```

This pseudocode does not express the syntax or precedence rules of a specific engine. Explicitly define behavior when attributes are missing, multiple rules match, or a broad rule exists at a parent level. Do not assume that omitting an allow rule on a subfolder negates a permission granted elsewhere.

Be especially cautious with wildcards, broad administrative groups, default policies, and pre-issued tokens. A rule covering all paths of an application might encompass production if path structure does not match assumptions.

## 7. Separating Target Credentials and Managing Encryption Keys

Three vault records across three environments that all hold the same credential with production access do not create three boundaries. Separate accounts, keys, roles, or authentication mechanisms on the target resources by design.

Items to verify include:

- Can a dev credential log into a prod system?
- Does the account have cross-environment permissions via groups, roles, trusts, or management APIs?
- Can a broker/connector receive a dev secret yet connect to a prod target?
- Are prod credentials copied to staging for testing or data restoration?
- Do backup, deployment, or recovery scripts place credentials into the same location?

### Which Scope Do Encryption Keys Protect?

Separating keys by environment can help restrict decryption of data or backups, but you must check which objects the key actually protects and which identities may use it. A separate key is meaningful only when key policies, admin permissions, and usage paths are also controlled.

Encryption at rest does not stop a running vault from returning plaintext to an improperly authorized caller. Conversely, blocking a caller from reading secrets via the API is insufficient if they can obtain a backup and use a decryption key or restore it into a system they control.

Do not claim a namespace or folder automatically has an independent encryption key unless the product guarantees it. Distinguish between data-at-rest encryption keys, key-wrapping keys, token-signing keys, and credential authentication keys; they have different purposes and lifecycles.

Permissions to edit policies, control vault runtime infrastructure, alter authentication configuration, manage keys, or restore data can create indirect access. Separation of duties and change control must cover these paths, not merely the UI's secret-read permission.

## 8. Separating Connectors, Rotation, and Execution Privileges

Credential rotation typically requires a connector authorized to change the account on the target. If a dev connector holds credentials or network access to change a prod account's password, the boundary is breached even if secret-read permissions remain separate.

Each rotation task should be bound to the account ID, resource ID, environment, credential version, and appropriate execution identity. The connector must resolve the target using trusted configuration; never accept a production hostname supplied by a dev requester and use administrative credentials to act on it.

Controls to consider:

- Separate connector identities or separate execution policies per trust domain.
- Restrictions on which resources/accounts can be modified and required network connectivity.
- Target-side privileges strictly limited to the assigned operation, within platform capabilities.
- Do not grant rotation privileges to a consumer solely because it uses the credential.
- Task references and states sufficient to detect cross-environment mistakes.
- Reconciliation procedures when the target changed the credential but the vault or consumer has not updated.

Rotation schedules may differ between environments, but production should not be neglected merely out of fear of disruption. Test consumer update mechanisms, plan change windows, or select appropriate short-lived credentials. Specific intervals must be based on requirements and operational feasibility, rather than copying development schedules as the production baseline.

Rotation is a distributed process. A timeout response does not prove the target operation did not occur; uncontrolled retries can desynchronize vault and application versions. Runbooks must specify how to inspect the current credential via a protected channel, repair state, and verify that consumers establish new connections.

Changing a credential also does not guarantee all authenticated sessions or tokens are revoked. When emergency revocation of production access is required, address new grants, active sessions, tokens, and target-side permissions via their respective mechanisms.

## 9. Backup, Restore, and Cross-Environment Copying

Backups often contain secret values, metadata, policies, or sensitive configurations depending on backup type. Therefore, environment separation must apply to storage locations, download rights, protection keys, and allowed restore targets.

### Do Not Use Restore as a Boundary Bypass

Restoring a production backup into a development cluster can expose secrets to development administrators or establish unintended connections to production. Changing environment labels after restore does not strip the credentials inside of their privileges on real systems.

Production recovery testing requires a commensurately protected scope, restricted outbound connectivity, controlled administrative identities, and a plan for handling credentials post-test. When creating test datasets, generate separate test secrets or credentials; do not clone production secrets by default and rely on folder names for protection.

Questions to answer:

| Topic | Question |
|---|---|
| Backup permissions | Who can create, download, copy, or delete production backups? |
| Keys | Who can use keys to decrypt or restore? Are there shared dependencies with development? |
| Restore destination | Can backups be restored into a weaker administrative domain? Who approves and verifies? |
| Post-restore policy | Which tokens, policies, and auth configs are restored, and which must be reissued? |
| Connectivity | Will restored connectors or jobs automatically call production resources? |
| Consistency | Do secrets in the backup still match target credentials after subsequent rotations? |
| Cleanup | How are restored instances, test credentials, and temporary privileges revoked? |

Restoring a vault to an earlier point in time does not automatically revert passwords on target resources to that same point. Credentials may have rotated since the backup, rendering the restored copy unusable or creating an indeterminate state. Reconcile at the target before reopening usage rights and rotation schedules.

### Promoting Configuration Differs from Copying Secrets

You may want to promote verified policy structures or integration definitions from staging to production. This does not require copying secret values. Configurations must have environment references replaced properly, permissions checked, approved, and released with versioning.

A safe promotion process verifies references: identity issuer, audience, resource IDs, user groups, keys, and connectors. Simply replacing the string `staging` with `prod` is insufficient to guarantee a valid configuration.

## 10. Shared Operations, Availability, and Sharing Limits

Sharing a single vault cluster can reduce operational overhead but introduces shared dependencies on load, storage, administrative rights, upgrades, and incidents. Separating policies does not automatically make these factors independent.

For instance, a test pipeline making rapid API calls can consume shared resources, impacting production credential retrieval. If the platform supports it, apply quotas, rate limits, priorities, or appropriate isolation; if availability and blast-radius requirements are higher, deployment components may need to be separated.

Conversely, multiple separate clusters increase the number of configurations, keys, connectors, backups, and recovery plans to manage. A dedicated production cluster lacking an owner or untested in recovery still carries significant operational risk.

| Type of Sharing | What to Evaluate |
|---|---|
| Identity system | Who can issue or modify identities eligible for production access? |
| Cluster and storage | Can dev load/failures degrade production? |
| Infrastructure administration | Who can read memory, replace binaries, access snapshots, or modify runtime configs? |
| Encryption keys and cloud accounts | Do admin privileges allow crossing logical boundaries? |
| Configuration pipeline | Can unapproved dev changes be deployed to prod? |
| Evidence store | Who reads metadata and session content; who can delete traces? |
| Emergency path | Does it share credentials or permit unplanned cross-environment access? |

If the production vault is lost, applications should not automatically fall back to development secrets or switch to a shared all-powerful account. Failure behavior must be designed per consumer: within what limits cached credentials are permitted, when to deny new issuances, and who handles emergencies.

A production break-glass path needs its own scope, identity, evidence, and reconciliation process. If it is used when the central vault fails, ensure the emergency path's dependencies match that failure scenario.

## 11. Migration Process for Separating Environments in an Existing Vault

When an existing vault contains mixed data, do not simply bulk-move secrets to new paths. Changing IDs or paths can break consumers, inadvertently widen policies, or leave old permissions intact.

An implementation process may include:

1. **Inventory current state:** secrets, target accounts, consumers, identities, policies, connectors, backups, and admin rights.
2. **Define boundaries:** which environments need logical separation, admin separation, or cluster separation; which shared components remain acceptable.
3. **Design target model:** IDs, naming conventions, metadata, identity sources, action-level permissions, keys, rotation, and evidence.
4. **Provision controlled configuration:** required policies and identities, target permissions, connectors, and network links; avoid broad grants to work around integration errors.
5. **Pilot on a representative scope:** verify legitimate access, cross-access denial, admin paths, and consumer update mechanics.
6. **Migrate consumers:** execute planned rollout, verify new connections, low-frequency jobs, and standby systems; handle legacy references per product behavior.
7. **Revoke legacy artifacts:** retire unnecessary tokens, policies, aliases, admin rights, and shared credentials; rotate if there is risk a credential was used outside the new scope.
8. **Reconcile and hand over:** verify state in the vault, identity system, and target resources; record evidence, exceptions, and review schedules.

### Transition Considerations

During transition, both old and new paths may need to operate temporarily. Overlap periods must have a defined scope, end date, and accountable owner. Do not leave legacy aliases or overly broad tokens active indefinitely to avoid updating consumers.

Moving or deleting a record does not guarantee previously issued credentials are invalidated. If a dev token once read a production secret, assess exposure and handle it at the target via incident procedures rather than merely editing a policy and assuming risk is eliminated.

Recovery plans must be grounded in actual state. If the target credential has already changed, reverting to the old path will not restore the old value. If an incident stemmed from misconfigured access, rollback must not automatically reopen the overly broad policy that caused it.

## 12. Verifying Legitimate Access and Cross-Access Controls

Testing must verify both what must work and what must be blocked. The scenarios below are verification guidelines for implementation in authorized environments, not instructions to execute against arbitrary production systems.

| Scenario | Expected Outcome per Illustrative Design |
|---|---|
| Dev workload uses its dev secret for a dev target | Succeeds within granted scope |
| Prod workload uses its prod credential | Succeeds, with evidence and correct target privileges |
| Dev token requests reading or using a prod secret | Denied; no secret value returned |
| Workload self-asserts a prod label in request | Not treated as a production identity from self-asserted attributes alone |
| Dev administrator modifies prod policies or roles | Denied without separate production authorization |
| Dev connector requests rotation of a prod account | Denied before modifying the target |
| Workload authorized for one secret tries to list entire prod store | Restricted by separate list policy; not implicitly allowed to view entire store |
| Dev credential is used to authenticate to a prod resource | Blocked by designed identity/privilege/network boundaries |
| Production token or grant expires | Cannot be used for new requests beyond validity |
| Wildcard rule or parent permission is introduced | Testing confirms no unintended cross-access is granted |
| Prod backup is requested for restore into dev area | Prevented or routed through an appropriately controlled process; no free restore |
| Access is revoked during active sessions/tokens | Blocks new grants and handles existing rights per enforcement mechanism |

For denial cases, do not look solely at UI messages. Verify that the sensitive operation did not actually execute on the target and that no secret values leak into error logs or side-channel responses.

For allow cases, verify the actual identity and privileges on the target. Successful access does not mean least privilege is achieved if the application uses an account more privileged than required.

### Acceptance Gates

An environment-separation scope should have evidence for these conditions:

- Secret and resource inventories match their environments, with clear owners and consumers.
- Direct access, indirect administrative rights, and wildcards have been reviewed.
- Workload identities cannot self-alter their environment to gain broader privileges.
- Target credentials and privileges do not undermine the boundaries just built in the vault.
- Rotation, backup/restore, and emergency paths create no unintended cross-environment bridges.
- Consumers function after cutover; legacy permissions and references have been addressed.
- Evidence, alerts, and accountable owners exist for any remaining exceptions.

## 13. Audit Evidence and Responding to Boundary Crossings

Evidence must answer specific questions, such as: "Why was this workload allowed to use a production credential, which policy permitted it, and which resource did it access?"

| Evidence Group | Fields or Information to Consider |
|---|---|
| Access | Subject, auth source, trusted environment, secret ID, action, outcome, and timestamp |
| Decision | Policy/version, matching rule or reason code, grant scope, and duration |
| Execution | Broker/connector, target resource, account used, and confirmation result |
| Admin changes | Who modified policies, identity mappings, environment labels, keys, or connector configs |
| Lifecycle | Rotation, credential version, revocation, indeterminate states, and reconciliation |
| Recovery | Who created/downloaded/restored backups, restore destination, and post-restore check results |

Do not log secrets, full auth tokens, or private keys. Metadata, account names, and session records can also be sensitive; audit access must be restricted and integrity-protected as needed.

Signals warranting investigation include prod access requests from dev identities, broad policy expansions, modifications to production identity sources, cross-environment rotation attempts, anomalous backup downloads, and production secrets appearing in pipelines or test areas.

### Responding When Cross-Access Is Detected

A response workflow may be:

1. Identify affected identities, policies, secrets, resources, and timeframe.
2. Block new requests via appropriate policy or identity actions; preserve necessary evidence.
3. Identify credentials that may have been read or used, along with resulting sessions/tokens.
4. Rotate or invalidate credentials on targets under an impact-controlled plan; address residual sessions, tokens, and rights.
5. Remediate root causes such as wildcards, trust mappings, admin rights, backup configs, or shared credentials.
6. Re-verify boundaries after remediation, reconcile state, and update periodic review scope.

Removing secret-read permission alone does not revoke a password already exfiltrated. Rotating a password alone may not terminate all already-authenticated sessions. Response must follow all relevant usage paths.

## 14. Practice Scenario and Common Mistakes

A team stores payment application secrets in three folders: `dev`, `staging`, `prod`. Dev and prod workloads share the same token. The rotation connector has privileges to change passwords on all databases. Production backups are downloaded by the development team to test recovery.

### Scenario Assessment

The folder tree describes environments, but protection boundaries are missing across multiple layers:

- A shared token allows a compromised workload to exercise rights outside its environment.
- The connector has a broad execution scope, capable of impacting production from an inappropriate operational path.
- Backups carry production secrets into another administrative domain.
- It is unknown whether target credentials are shared across environments.

An improvement plan must align with platform capabilities: issue separate workload identities and object-scoped policies; restrict connectors by resource/environment; separate production admin rights; protect backups and restore paths; verify independent credentials on targets. If the shared cluster still creates an unacceptable blast radius, consider separating clusters or infrastructure domains accordingly.

The team must verify legitimate access post-cutover, verify blocked cross-paths, and revoke legacy tokens/permissions. If the dev token previously read prod secrets, put affected credentials through an appropriate exposure-handling process.

| Common Mistake | Consequence | Remediation Approach |
|---|---|---|
| Only adding environment prefixes to names | Broadly privileged users still access all secrets | Scoped policies and identities; verify effective permissions |
| Using one token for all environments | Hard to trace and large compromise blast radius | Separate identities, scoped by workload and environment |
| Three secrets holding the same powerful credential | Boundaries exist in UI but not on the target | Separate accounts/credentials/privileges appropriately on resources |
| Trusting requester-asserted labels | Requests can self-elevate trust level | Attributes from authoritative sources and protect label modification rights |
| Granting wildcard rights as a quick integration fix | Over-privileging beyond intended purpose | Fix specific mappings or rules; test denial cases too |
| Restoring prod backups freely in dev | Secret exposure and potential live connections to prod | Backup/restore boundaries and protected recovery environments |
| Separating keys while sharing full admin rights | Indirect privileges still cross environments | Control key-using identities, infrastructure admin, and separation of duties |
| Fixing policy while ignoring previously read credentials | Exposed secrets remain usable outside the vault | Assess exposure, rotate/revoke at targets, and handle sessions |

To self-check a design, answer:

1. Can a development administrator indirectly affect production policies, identities, keys, or backups?
2. Can a dev workload obtain a production token by altering claims or pipelines?
3. Which connectors can change production credentials, and where is scope enforced?
4. When restoring an old backup, how do you know whether secrets still match rotated credentials on targets?
5. What evidence shows cross-access is blocked at both the vault and resources, not just in the UI?
6. When a production secret is found to have been retrieved, how do you confirm related credentials, tokens, and sessions have been handled?

Environment separation in the vault must connect secret organization, identities, policies, target privileges, and operational lifecycles. Boundaries are verified through the actual actions allowed or blocked, together with evidence of changes, rotations, recoveries, and revocations.
