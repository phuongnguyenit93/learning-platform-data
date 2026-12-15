# Configuration Assets

## 1. What Is a Configuration Asset?

**Configuration assets** are the values, rules, references, and setting bundles that control how a system is deployed, connected, operated, or how policies are applied. They must be identified and protected because configuration changes can alter security behavior without modifying source code.

For example, the same application version can protect or expose documents depending on whether the file store configuration is private or public. The same authentication service can trust the right or wrong identity source depending on configured accepted issuers and audiences. Turning off a group of audit events can eliminate the ability to explain privileged operations.

Configuration assets can reside in files, databases, configuration management services, environment variables, startup arguments, admin interfaces, or deployment platforms. Not seeing a `.yml` or `.properties` file does not mean the system has no configuration assets elsewhere.

In asset classification, answer three questions:

1. Which configurations affect which assets and functions?
2. Who can read, modify, approve, apply, or restore those configurations?
3. What are the consequences if a configuration is disclosed, misconfigured, lost, or inconsistently applied?

The result must help form concrete security requirements for authentication, authorization, data, logging, and recovery. A list of filenames alone is insufficient to express the role and risk of configuration assets.

## 2. Scope: Configuration Extends Beyond Application Settings

| Configuration Category | Examples | Potential Security Impact |
|---|---|---|
| Identity and trust relationships | Trusted identity providers, assertion acceptance conditions, session lifetimes. | Trusting wrong subjects or extending access beyond policy. |
| Authorization and isolation | Permission policies, role scopes, tenant conditions, decision cache settings. | Privilege escalation, cross-tenant access, or delayed revocation. |
| Data protection | File store public permissions, encryption policies, key references, export destinations. | Data exposure, unusable keys, or writing data to unauthorized locations. |
| Network and connectivity | Service call routes, admin ports, dependency endpoints, allowlisted sources. | Opening new entry paths, routing data to wrong destinations, or bypassing checkpoints. |
| Application operations | Debug mode, feature flags, timeouts, retries, queue and resource limits. | Diagnostic exposure, skipping verification branches, or resource exhaustion. |
| Logging and monitoring | Event types, logged fields, log sinks, read permissions, retention, alert thresholds. | Lost trails, data leakage via logs, or missed incidents. |
| Deployment and supply chain | Release workflows, environment parameters, manifests, runtime identity configs. | Introducing improper code or permissions into environments with sensitive data. |
| Backup and recovery | Backup schedules, data scope, storage locations, restore permissions, and key references. | Loss of recoverability, exposed copies, or restoring stale permission states. |

Some assets may belong to multiple categories. Permission policies may be stored as code; deployment workflows are also release-chain assets. Cross-classification helps surface related responsibilities without forcing each asset under a single label.

### 2.1. Configuration, Business Data, and Secrets Have Different Relationships

A customer ID in a profile is usually business data. Rules determining which customers belong to which tenant can be access-control policy or configuration. A value in a database table can become a configuration asset if the system uses it to govern behavior.

Passwords, tokens, and secret keys may appear in a configuration source yet must be managed under requirements for **secrets**. Calling them "configuration parameters" does not lower the required protection level.

Distinguish secret values from secret references. An application can receive a reference ID and retrieve the secret using an authorized workload identity. References can still reveal system structure or purpose, yet permission to read a reference must not automatically become permission to retrieve the secret value.

Do not record secrets in code repositories or configuration examples solely for deployment convenience. If a secret exposure incident occurs, deleting the value from the current configuration does not invalidate old copies; handle the credential per incident and lifecycle procedures.

## 3. Distinguishing Declared Configuration from Effective Configuration

A file in a code repository represents declared configuration, yet actual behavior may still be influenced by defaults, per-environment configs, environment variables, startup arguments, and dynamic updates.

```text
Default values
      + base configuration
      + environment/tenant configuration
      + permitted override sources
                     |
                     v
           Merge and validate
                     |
                     v
         Effective runtime configuration
                     |
                     v
           Actual system behavior
```

The order in the diagram is a conceptual model. Each system must publish its actual precedence order; no single order holds true across all frameworks or platforms.

### 3.1. Three States to Track

| State | Meaning | Example Verification Question |
|---|---|---|
| Declared | Values in the intended authoritative source. | Which configuration version was approved? |
| Distributed | Values or bundles delivered to target environments and objects. | Which bundle reached which instances? |
| Effective | Values components actually use to make decisions. | Which policy and parameters is an instance currently using? |

A deployment reporting success does not prove every instance loaded the same configuration. A correct file in the repository does not prove environment variables are not overriding it. Conversely, intentional differences across tenants or environments are not necessarily drift.

**Configuration drift** is a difference requiring evaluation between the managed state and actual state. Detecting it accurately requires knowing what is permitted to differ, which source is authoritative, and which merge rules apply.

### 3.2. Default Values Are Also Security Decisions

If a policy field is missing, will the system halt, use a previously verified configuration, or allow the action? If an older version does not understand a new key, will it reject, ignore, or alter configuration meaning?

This is a requirement needing specification, not merely a parser detail. For critical protection settings, missing or unverifiable configuration should not create a permissive mode by default. Continuing to use an older version is appropriate only when that version still satisfies accepted protection conditions and validity bounds.

## 4. Classifying by Confidentiality, Integrity, and Availability

Not all configurations require equal confidentiality, yet many have very high integrity requirements. A public endpoint list may not require secrecy, whereas permission to modify it could redirect data to another destination.

| Example Asset | Impact on Disclosure | Impact on Modification | Impact on Unavailability |
|---|---|---|---|
| Authentication trust configuration | May reveal identity architecture and admin endpoints. | May accept wrong identity sources or conditions. | Valid users cannot sign in or functions must stop serving. |
| Tenant isolation policy | May reveal permission model and data scope. | May make one tenant's data accessible from another tenant. | Unable to evaluate permissions for requests. |
| Export store public-access rule | Value may be less secret than file contents. | May open bulk data read paths. | Export/download flows may fail to operate properly. |
| Log ingestion endpoint | May reveal infrastructure structure. | May lose trails or redirect them to unauthorized sinks. | Incident investigation and detection are impaired. |
| Backup config and key references | May reveal copy locations and operational details. | May back up wrong data, wrong destination, or produce unrecoverable copies. | Unable to create backups or restore when needed. |

Specific levels must be determined by context: governed data, blast radius, exploitability, technical limits, and business impact. Do not mark every configuration public, nor automatically assign highest confidentiality to all of them.

### 4.1. Examining Blast Radius

A setting affecting only one document differs from a system-wide policy. A feature flag can affect every tenant if applied globally. A timeout can cause an availability error, yet if the fallback branch allows access on timeout, it also affects confidentiality and integrity.

Ask whether the configuration can:

- Change who is trusted, who is granted permissions, or how permissions are checked?
- Route data, logs, or backups to a new destination?
- Suppress logging, shorten retention, or disable alerts?
- Change runtime identity or key-usage permissions?
- Break recoverability or restore no-longer-valid states?

A configuration with very short text can still be a high-impact asset. File size and parameter count do not reflect importance.

### 4.2. Classifying Combinations of Settings

Individual settings may be valid yet fail to meet requirements when combined. For example, maximum permission cache age, revocation distribution delay, and download link lifetime together affect how long a revoked user retains access.

Checking only `cacheAge <= revocationDeadline` does not prove the entire access path meets the revocation deadline. Inspect delays, processing branches, request start times, and actual download paths.

Therefore, the inventory should identify configuration groups that must be changed and tested together rather than treating each key as wholly independent.

## 5. Building a Configuration Asset Inventory

### 5.1. Choosing the Right Inventory Granularity

You can inventory by configuration bundle sharing an owner, lifecycle, and scope while separating keys that directly affect security controls. There is no need to create a governance record for every minor value if doing so adds no risk-assessment value.

For example, the document service configuration bundle can be one asset; inside it, separately identify tenant isolation settings, data export paths, failure policies, and logging fields. If the same bundle contains secrets, clearly record the separation and secret-management mechanism.

### 5.2. Required Fields

| Field | Content to Record |
|---|---|
| ID and purpose | Stable identifier, which behavior is controlled. |
| Scope | Affected environments, tenants, services, instances, or resource groups. |
| Authoritative source | Where accepted declared versions are managed and approval evidence. |
| Override sources | Which environment variables, startup flags, config tables, or dynamic UIs are allowed. |
| Precedence and merge rules | Which source wins, which keys cannot be overridden, handling of missing or conflicting values. |
| Owners | Who defines business/security meaning; who deploys and operates. |
| Read/edit/apply permissions | Which identities may perform each action type and within what scope. |
| Impact classification | Confidentiality, integrity, availability with rationale and blast radius. |
| Dependencies | Policies, schemas, application versions, keys, identities, and related assets. |
| Lifecycle and versioning | Create, approve, distribute, load, change, roll back, recover, and retire. |
| Runtime evidence | How to verify effective version and values without disclosing prohibited data. |
| Verification status | Verified, proposed, or unverified; basis and open questions. |

Do not place secret values in the inventory table. Store appropriate management references and note where permissions are required for lookup. The inventory itself also needs protection because it describes critical control paths of the system.

## 6. Classification Example in a Document Management Service

Suppose a service serves multiple tenants, runs document export jobs, and uses a private result file store. A conceptual configuration model might look like:

```yaml
configVersion: CFG-17
environment: production
identity:
  trustProfileRef: IDENTITY-TRUST-3
authorization:
  policyRef: DOCUMENT-POLICY-9
  tenantIsolation: enforced
  onUnknownDecision: rejectProtectedAction
  decisionCacheMaxAgeSeconds: 30
  revocationDeadlineSeconds: 60
exports:
  storageProfileRef: PRIVATE-EXPORT-STORAGE
  allowPublicAccess: false
  retentionHours: 24
audit:
  profileRef: DOCUMENT-AUDIT-4
storage:
  credentialRef: SECRET-DOC-WRITER
recovery:
  profileRef: DOCUMENT-RECOVERY-2
```

This is a hypothetical schema for explaining assets, not the configuration of any specific product or library. Values of 30 seconds, 60 seconds, and 24 hours are illustrative only; projects must select them based on risks, business needs, and operational capabilities.

The asset groups inside can be classified as follows:

| ID | Configuration Asset | Prominent Impact | Owners and Verification Points |
|---|---|---|---|
| CFG-ID-01 | Identity trust relationships | High integrity because it controls who is accepted as a valid principal. | Identity system owner with application team; verify trusted sources and acceptance conditions. |
| CFG-AZ-01 | Permission policy and tenant isolation | Data confidentiality and integrity depend directly; availability impacted if permissions cannot be evaluated. | Business policy owner and enforcing team; test read, export, and download paths. |
| CFG-EX-01 | File store, public access, and retention | Can expose data in bulk or retain data beyond intended purpose. | Data owner with storage team; reconcile app config and actual store permissions. |
| CFG-AU-01 | Audit profile | Affects accountability; risks data disclosure via events. | Event owner and logging platform; verify fields, sinks, and query permissions. |
| CFG-SC-01 | Storage credential reference | Can open data paths if switched to an overly broad identity. | Workload owner and secret store; verify who changes references and who retrieves values. |
| CFG-RC-01 | Recovery profile | Affects ability to reuse data, keys, and permission states per policy. | Data owner and operations; verify through drills. |

Impact levels in the table are assessments for a hypothetical system. Real profiles must state rationale, data scale, and existing control limits. "Reference exists" does not prove the referenced object is safe; configuration also depends on the contents of target policies, profiles, and resources.

### 6.1. A Small Change Can Shift Risk Levels

Changing `allowPublicAccess` to `true` can create a read path bypassing the permission-checking download API. Changing `credentialRef` to a system-wide identity can expand a worker's scope. Changing the log endpoint to another sink can lose or disclose evidence.

Do not merely check that the YAML parses or that the value is a valid Boolean. Check semantics: for exports containing private documents, which policy allows public access, who may change it, and how are actual download paths affected?

In the example, the revocation target is a 60-second limit for new requests per contract. A 30-second cache is just one factor. Verify permission update latency, other caches, download links, and enforcing components; never conclude from two numbers alone that the target is guaranteed.

## 7. Lifecycle and Attack Surfaces

| Stage | Risks to Consider | Protection Obligations to Assign |
|---|---|---|
| Creating values and config templates | Overly broad defaults, copying secrets, missing owner. | Define schema, defaults, classification, and authoritative source. |
| Storing and proposing changes | Unauthorized edits, unclear who changed what or why. | Restrict permissions, version control, record intent and change scope. |
| Approval | Proposer self-approves high-impact changes via another account. | Check roles and independence per policy, record decision rationale. |
| Packaging and distribution | Bundle substitution, wrong environment, lost provenance, or mixed versions. | Verify source, integrity, target scope, and compatibility. |
| Merging and loading | Unauthorized override sources, missing keys, version fails to understand values. | Verify source, schema, semantics, and failure behavior. |
| Running and reloading | Some instances use old values, dynamic changes bypass process. | Track effective versions, load results, and drift. |
| Rollback or recovery | Reintroducing buggy policies, expired secrets, or revoked permissions. | Re-evaluate against current protection conditions before applying. |
| Retirement | Configuration copies, edit permissions, or secrets persist. | Remove permissions, handle references, copies, and retention per policy. |

Actors able to affect configuration include app administrators, platform operators, workflow editors, deployment identities, config service vendors, and recovery operators. Thus, configuration-editing privileges are typically a form of privilege belonging in the threat model.

Encrypting configuration files helps under certain conditions, yet does not replace controlling who can create, distribute, or load values. An application with decryption capability can still be misdirected if it trusts an unauthorized configuration source.

## 8. Translating Classification into Security Requirements

### CFG-01 — Identify Source and Effective Configuration Version

> For configuration groups affecting authentication, authorization, data, logging, and recovery, the system must identify the authoritative source, permitted override sources, precedence rules, approved version, and effective version on each in-scope target. Observation must not expose secret values to unauthorized UIs, logs, or diagnostic APIs.

**Acceptance criteria:** use differing values across permitted sources to test precedence order; attempt unauthorized override sources; compare approved version against runtime values with sensitive data masked. Missing evidence for an instance must appear as undetermined rather than assumed properly loaded.

Version IDs or fingerprints may be used for configuration portions designed without secrets. Do not publish hashes of secrets with predictable value spaces as a masking approach; use secret version references and appropriate observation permissions.

### CFG-02 — Configuration Changes Follow Proper Permissions and Approvals

> Only delegated identities may propose, approve, or apply configurations within assigned environments, tenants, and key sets. Listed high-impact changes must obey authentication and independent approval conditions per policy. Admin UIs, APIs, pipelines, and direct infrastructure edits must not create implicit exceptions to the same obligation.

**Acceptance criteria:** read-only users cannot edit; tenant A permissions cannot alter tenant B or global config; proposers cannot bypass independence via another linked account. Test both normal change paths and permitted operational paths.

Not every parameter needs the same workflow. High-impact change lists should derive from asset classification: e.g., auth trust sources, tenant isolation, public permissions, runtime identities, log sinks, and recovery policies.

### CFG-03 — Validate Structure, Semantics, and Combinations Before Applying

> Security configurations must be validated for source, appropriate integrity, schema, environment scope, and semantic constraints before taking effect. Missing, unrecognized, or unverifiable values must not convert into broad permissions or plaintext transit/storage. Related setting groups must be evaluated together against protection requirements.

**Acceptance criteria:** test syntactically valid files with wrong scope, enabling public access on disallowed data, nonexistent policy references, incompatible versions, and combinations failing revocation bounds. The system rejects application or retains a still-valid verified version per policy; responses and statuses must indicate the actual outcome.

Checksums alone only aid comparison against a reference. Relying on them to detect bundle substitution requires trusting both the reference and verification path. Source authentication or approval mechanisms must also consider who controls keys, pipelines, and applying accounts.

### CFG-04 — Track Application and Detect Drift

> Every application must record target version, target objects, and actual load outcome. Do not report completion for scopes lacking evidence that deployment conditions were met. For designated security keys, unauthorized divergence between managed state and effective state must be detected and alerted within at most 10 minutes under agreed operating conditions.

**Acceptance criteria:** edit a value directly out of process, prevent one instance from receiving the new bundle, and introduce an unauthorized override source. Observe affected targets, versions, and alerts within the deadline. Permitted per-environment/tenant differences are not conflated with unauthorized drift.

The 10-minute mark is only an assumption in this lesson. Measurement must specify start point, observation point, check interval, and disconnect cases. A dangerous change can still cause impact before detection; alerting does not replace blocking unauthorized modification paths.

### CFG-05 — Protect Secrets and Change Evidence

> Secret values must be managed under dedicated lifecycles and policies, separating value retrieval permissions from viewing configuration documents where possible. Configuration change logs must link actor, approver if any, source, environment, asset, before/after versions, and application outcome. Do not record secrets or full unmasked configs in these logs.

**Acceptance criteria:** verify reference-viewing permissions vs. secret-retrieval permissions; use tagged data to inspect logs, diff UIs, diagnostics, exports, and dead-letter queues in scope. Valid and rejected changes both emit evidence per defined events without confusing "approved" with "effective."

Retrieval latency and evidence retention must be finalized per investigative needs. Before/after value fields are logged only when allowed by data policy; storing masked diffs or references to protected versions may be necessary.

### CFG-06 — Rollback and Recovery Must Preserve Current Protection Conditions

> Before reapplying old configuration or restoring from backup, the system must verify compatibility, accepted sources, and currently effective security constraints. Do not reactivate revoked secrets, removed trust sources, or disallowed public permissions merely because they existed in a prior version. Sensitive functions may reopen only after required conditions are confirmed.

**Acceptance criteria:** recovery drill with configuration referencing retired secrets, stale permission policies, and another application version. Results must reflect actual applied state, open no out-of-policy paths, and meet finalized recovery targets for the incident scope.

RTO is the recovery time objective; RPO is the maximum acceptable time-based data loss objective. For configurations, separately specify which change history, approved states, and runtime states must be restored. Having a file copy does not prove safe behavior can be restored.

## 9. Testing Changes Against an End-to-End Scenario

Suppose an engineer wants to reduce document export processing time. In the same proposal, they increase permission cache lifetime and enable public access on the file store for direct downloads.

### 9.1. Analysis Before Deciding

This change impacts at least CFG-AZ-01 and CFG-EX-01. Review the revocation target, file data scope, existing download paths, and runtime overrides—not merely latency gains.

Questions to clarify include:

1. Does the new cache still meet revocation limits across all access paths?
2. Does direct download still check permissions, or has possessing the URL become download capability?
3. Does public access apply to temporary files, old files, or all tenants?
4. Which identities can alter equivalent settings in the storage service or pipeline?
5. If only a subset of instances receives the new configuration, do invariants still hold?
6. Can the system return to a protected state without reusing expired secrets or policies?

If a combination violates requirements, reject or redesign it. Changes proposed to improve performance do not create automatic exceptions to data protection goals.

### 9.2. Illustrative Acceptance Case

```text
Given:
  Export files contain per-tenant private documents.
  Policy forbids the file store from serving publicly.
  CFG-17 is the accepted version.

When:
  A change or override source sets allowPublicAccess to true.

Then:
  The managed deployment path does not put the policy-violating value into effect.
  If infrastructure drift occurs outside that path, the system detects it per contract.
  Unauthorized users cannot download files via in-scope verification paths.
  Evidence exists of change source, target, version, and handling outcome.
```

This case must be complemented by a valid change to prove the governance mechanism does not merely block every change. Check the actual storage path too, not just the application setting: a `false` key does not protect data if underlying infrastructure remains public.

## 10. Traceability from Risks to Requirements and Evidence

| Risk | Related Assets | Requirements | Appropriate Evidence |
|---|---|---|---|
| Trusting wrong identity source | CFG-ID-01 | CFG-02, CFG-03 | Config-edit permission tests, source acceptance conditions, and behavior on missing/invalid settings. |
| Cross-tenant access or slow revocation | CFG-AZ-01 | CFG-01, CFG-03, CFG-04 | Runtime config reconciliation, permission-path tests, and drift tests. |
| Public file exposure or misrouted data | CFG-EX-01 | CFG-02, CFG-03, CFG-04 | App config checks, infrastructure permissions, and actual access tests. |
| Secret exposure or lost trails | CFG-SC-01, CFG-AU-01 | CFG-05 | Secret-retrieval permission tests, prohibited data checks, and linked change events. |
| Restoring no-longer-valid protection state | CFG-RC-01 and restored config groups | CFG-06 | Drills featuring changed versions, secrets, permissions, and trust sources. |

Each row needs an owner, scope, and evidence status. Unverified running values must remain tracked as gaps to address rather than inferring from documentation that every instance is accurate.

Evidence must record application version, schema, configuration, override sources, and environment. Valid syntax, source-control management, or encryption alone does not prove behavior meets requirements. A finite test suite also does not cover every possible change path.

## 11. Common Classification and Management Mistakes

| Assumption or Practice | Problem | Remedy |
|---|---|---|
| "Configuration is just technical data." | Ignores its power to control permissions, data, and recovery. | Tie each config group to behaviors, assets, and CIA impacts. |
| "No passwords, so configuration is not sensitive." | Can expose structure or allow major impact if altered. | Assess confidentiality, integrity, and availability separately by context. |
| "It is in the repo, so we know exactly what is running." | Misses defaults, override sources, and dynamic reloads. | Track declared, distributed, and effective states along with precedence rules. |
| "Valid YAML, so it can be deployed." | Fails to check semantics, references, and setting combinations. | Verify security constraints before applying. |
| "App says false, so storage is definitely private." | Actual infrastructure settings may differ or another public path may exist. | Reconcile across layers and observe actual access paths. |
| "Rollback always restores a safe state." | Older versions may contain fixed flaws, revoked trust sources, or revoked secrets. | Re-verify against current conditions before reapplying. |
| "Print the entire config to ease support." | Can expose secrets, endpoints, policies, and customer info. | Provide authorized observation, mask data, and report needed sources/versions. |
| "Drift alerts replace change controls." | Dangerous settings can take effect before alerting fires. | Combine preventing unauthorized edits, detection, and remediation. |

## 12. Applied Exercise

A platform adds partner file ingestion and search indexing. Configurations include trusted partner sources, worker identities, file storage locations, index permission policies, logging levels, and recovery profiles. Some values change dynamically via an admin portal, while others enter through pipelines.

Perform the following steps:

1. Identify at least six configuration assets or groups and state the behaviors they control.
2. Separate normal values, secret references, and secret values; record corresponding read/edit/retrieve permissions.
3. Classify confidentiality, integrity, and availability impacts with rationale; identify groups with broad blast radius.
4. List authoritative sources, override sources, precedence order, and how to observe effective values.
5. Write requirements for trust-source changes, index permissions, config-load failures, and restoring old versions.
6. Choose a combination of individually valid values that can violate a requirement; propose verification at both application and infrastructure layers.
7. Build a matrix linking risks, assets, requirements, owners, and evidence; explicitly note unverified items.

A good inventory does not stop at where files are placed. It explains what the configuration controls, who can influence it, which values are actually effective, and how the system maintains protection conditions across changes, operations, and recovery.
