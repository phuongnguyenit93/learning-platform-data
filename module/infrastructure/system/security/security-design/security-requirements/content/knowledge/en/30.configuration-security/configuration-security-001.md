# Secure default configuration

## 1. Secure default configuration is a behavioral requirement

In the **Configuration security** chapter, secure default configuration is the principle that a system must start and operate with risk-limiting choices when the deployer has not provided optional configuration. Security must not depend on an operator remembering to turn on every protective switch.

For example, a missing environment variable must not cause a sensitive API to switch to requiring no authentication. Not configuring a list of shared users must not be implicitly interpreted as everyone being allowed to read. Failing to find an encryption key must not cause new data to be written in plaintext so that the application can continue running.

However, not every field has a valid default value. When required information such as an identity source, key, or trust domain is missing, the secure behavior may be to keep the related functionality inactive until the condition is satisfied.

In a security requirements specification, the statement "configuration must be secure by default" needs to be translated into:

**Configuration risk → default value or required condition → authoritative source → failure behavior → verification criteria.**

After this lesson, learners should be able to:

- Distinguish secure defaults, required configuration, and security invariants.
- Write rules for missing, empty, mistyped, wrong-environment, or overridden values.
- Specify configuration validation, activation, update, and rollback.
- Link requirements to tests for fresh installation, upgrade, and actual runtime state.

The values, timeframes, and models in this lesson are design examples. They must be confirmed against the business impact, threat model, and architecture of the actual system.

## 2. Distinguishing related concepts

| Concept | Question it answers | Example |
|---|---|---|
| Secure defaults | When optional configuration is not set, what behavior does the system choose? | Debug disabled; no automatic public sharing |
| Required configuration | What must be present for the system to be eligible to operate? | Authentication source and required key reference |
| Security invariant | What condition must every accepted configuration uphold? | Protected APIs must not skip permission checks |
| Baseline | The standard set of conditions and values for a deployment scope | Versioned production baseline |
| Hardening | Additional adjustments to reduce attack surface in a specific context | Disabling unused modules, narrowing operational permissions |
| Fail-secure behavior | When a control or configuration fails, how are permissions handled? | Not granting new permissions from an undetermined policy |
| Configuration drift | How does the running system diverge from the accepted state? | One replica re-enables a diagnostic endpoint |

### 2.1. Default values do not replace invariants

A field with a default of `authentication.required = true` where any caller can change it to `false` still does not provide sufficient control.

For an API within the mandatory authentication scope, the design can treat "always require authentication" as a production invariant. In that case, an overriding configuration that violates the condition must be rejected, rather than merely warning that the user chose something different from the default.

Conversely, a minimal status endpoint permitted by policy to be public can be an exception designed from the start. There is no need to place every endpoint under the same unscoped rule.

### 2.2. Missing configuration does not always mean shutting down the entire system

Impact must be classified:

- Missing configuration for an optional feature: do not activate that feature.
- Missing condition for a sensitive flow: do not serve that flow.
- Invalid foundational configuration: do not transition to the primary serving state.
- Auxiliary component failure while a trusted snapshot remains valid: may continue within the specified scope.

The decision must protect security and meet the agreed service objectives. Do not use "fail closed" as a label in place of designing failure behavior for each flow.

## 3. Starting from misconfiguration scenarios

| Scenario | Risk | What needs to be specified |
|---|---|---|
| Fresh installation without environment variables | Sensitive API operates without authentication | Unconfigured state and activation conditions |
| Copying development configuration to production | Debug, sample accounts, or connections without peer verification are enabled | Environment-specific baseline and invariant checks |
| Misspelling a property name | A critical setting is ignored | Schema and rules for unknown fields |
| Empty or mistyped value | Falling back to an overly permissive fallback | Distinguishing missing, empty, null, and invalid values |
| High-precedence source modified | Overriding policy with an unauthorized flag | Provenance, authorization, and merge order |
| Partial update | One instance uses a new key with an old policy or vice versa | Consistent snapshot and atomic activation |
| Reusing an old version after failure | Restoring permissions that had been revoked | Validity period, revocation status, and anti-rollback protection |
| Software upgrade | New defaults alter the level of protection | Configuration migration and compatibility testing |
| Diagnostic endpoint exposes configuration | Secrets and system structure are read | Redaction, access control, and published data |

The threat model must include users without configuration privileges, operators who may make mistakes, compromised admin accounts, and deployment pipelines capable of injecting data into runtime.

Do not look for misconfigurations in a single file alone. The effective result can come from defaults in code, environment variables, command line, secret references, remote configuration, and feature flags.

## 4. Default groups that must be defined

### 4.1. Authentication, authorization, and bootstrap accounts

Default behaviors can include:

- Sensitive flows require authentication and deny requests when no principal is identified.
- Permissions not explicitly granted are not inferred as allowed.
- Sample accounts, shared credentials, and uncontrolled self-creation of admins do not exist in production.
- Public sharing features must be intentionally enabled according to policy.
- Missing identity sources do not switch the application to anonymous mode.

Administrator initialization requires a protected provisioning path with a clear lifecycle. Do not ship an identical default password across every installation or print secrets to logs and treat that as a secure onboarding solution.

If the application has not been provisioned yet, it may provide only a minimal status that discloses no data and a controlled setup mechanism. That state must not expose sensitive admin APIs for the first person on the network to claim permissions.

### 4.2. Communication and data protection

Defaults must preserve peer verification according to the selected profile. Do not automatically fall back to plaintext, "trust all", or skip identity verification because an endpoint is not yet fully configured.

If a flow requires data encryption, the key reference and permission to use the key are required conditions. Do not automatically substitute a fixed public key or generate a new temporary key on every restart, making old data unreadable.

Policy may require different controls for each transport path and data type. Specify the profile, key source, and scope clearly, not merely a single `encryption=true` field.

### 4.3. Attack surface and resources

Debug modes, admin endpoints, plugins, and unnecessary features should not run automatically when not permitted.

Network exposure must have a clear scope. Do not treat an internal network as proof that every caller is trusted; likewise, do not open sensitive listeners on all interfaces by default to simplify startup.

Resource bounds must have finite values, units, and valid ranges. For example, `0` must not implicitly mean unlimited if the schema does not allow that behavior.

### 4.4. Audit and exposed configuration data

Logging needs appropriate protection and redaction from the start. Do not dump the entire configuration, tokens, or secrets by default when startup fails.

For sensitive operations requiring durable evidence, audit path failures must have an explicit policy. A bounded durable buffer may be used or the related operation halted by design; do not silently disable audit to continue granting access.

## 5. Defining the configuration contract before choosing defaults

Every security-affecting property needs a contract clear enough for development, operations, and testing teams to interpret identically, rather than merely listing names and suggested values.

| Contract component | Content to specify |
|---|---|
| Identifier and scope | Field name, affected flows, environment, and schema version |
| Value domain | Data type, unit, limits, and relationships with other fields |
| Input states | Distinguish absent field, empty string, `null`, invalid value, and valid value |
| Default or required | Value used when missing, or condition preventing the feature from activating |
| Authority | Which source may provide or override the field; who has permission to modify that source |
| Invariant | Condition that cannot be disabled by valid configuration within the chosen scope |
| Application timing | Startup, reload, or redeployment required; consistency mechanism across fields |
| Failure behavior | Reject update, isolate feature, or remain unready to serve |
| Evidence | Error code, audit record, effective revision, and verification test |

### 5.1. Example contract for a sharing feature

Suppose a multi-tenant document storage service has the `sharing.publicEnabled` property:

- The data type is boolean; when the field is absent, the value is `false`.
- The string `"false"`, an empty string, and `null` are not valid booleans; configurations containing them are rejected.
- Only an approved policy for the tenant may request enabling the feature.
- `true` only enables the ability to create public shares; each document still requires a sharing action by an authorized principal.
- A missing tenant policy keeps the feature disabled rather than inheriting a permissive policy from another tenant.
- An invalid update does not change the currently effective revision.
- Testing must observe document access via the API, not merely inspect an in-memory value.

Thus, "disabled by default" does not mean "all objects become public once enabled." Requirements must describe both configuration and authorization decisions at access time.

### 5.2. Illustrative parameters require rationale

A baseline might choose a maximum request size of 1 MiB. The requirement must define 1 MiB as 1,048,576 bytes, which layer measures it, and the behavior when the limit is exceeded. For this lesson's example, this limit applies to the JSON document API, which does not accept compressed content; large upload flows have a separate contract. Requests exceeding the limit are rejected before business processing and do not create documents.

This number is not a universal safe level for all systems. The design team must tie it to valid payload sizes, resource capacity, and identified abuse scenarios. If compressed content is allowed, post-decompression limits and decompression resource bounds must also be specified.

## 6. Example traceable requirements set

Consider an internal multi-tenant document storage service. Documents are accessible by default only according to permissions within the tenant. Two status endpoints disclose only minimal information; the document API and admin API are within the mandatory protection scope.

Main risks in the example:

- **R-CFG-01:** missing or incorrect configuration leaves a protected flow open to anonymous access.
- **R-CFG-02:** overrides from an unauthorized source weaken controls.
- **R-CFG-03:** partial updates, drift, or rollback cause an unacceptable policy to be used.
- **R-CFG-04:** secrets or sensitive data are exposed through configuration and diagnostics.
- **R-CFG-05:** missing resource limits or audit makes preventing and investigating abuse difficult.

An illustrative set of requirements can be written as follows:

| ID and risk | Observable requirement | Key acceptance criteria |
|---|---|---|
| CFG-01 · R-CFG-01 | A fresh installation without valid identity source information must not bring the document and admin APIs into the serving state. | Documents cannot be read, written, or administered; readiness reports not ready with a stable reason code; no secrets are output. |
| CFG-02 · R-CFG-01 | In production, every entry path to the document API must authenticate the principal and check permissions for the tenant, resource, and action. | Missing identity is denied; unauthorized identity is also denied; no business side effects occur. |
| CFG-03 · R-CFG-01, R-CFG-02 | Public sharing is disabled by default; enabling it is accepted only from an authoritative tenant policy and still requires per-document sharing grants. | Absent field keeps feature off; unauthorized override is rejected; enabling the feature does not automatically make existing documents public. |
| CFG-04 · R-CFG-02 | Security configuration must be validated for type, field names, value ranges, and cross-field relationships before activation. | Unknown schema fields, duplicate keys, string booleans, empty values, or conflicts are rejected; no partial activation occurs. |
| CFG-05 · R-CFG-02 | High-precedence sources may override only the fields in that source's allowlist. | Attempting to use environment variables or command-line flags to disable authentication is rejected; evidence of source and reason code is recorded. |
| CFG-06 · R-CFG-01, R-CFG-02 | Production does not accept debug mode and does not skip peer identity verification on connections under a protected profile. | Enabling debug or requesting to skip peer verification causes the configuration to be rejected; no automatic downgrade to communication disallowed by the profile. |
| CFG-07 · R-CFG-01, R-CFG-04 | Writing data within encryption scope requires a valid key reference and permission to use the key. | When this condition is missing, no new plaintext data is written and no partial data is created; key material is not logged. |
| CFG-08 · R-CFG-03 | An update may be activated only as a complete, validated snapshot; each request uses one consistent revision. | No request is observed mixing a new policy with old configuration; a rejected update preserves the previous revision if that revision is still permitted. |
| CFG-09 · R-CFG-03 | Expiration or revocation revokes the snapshot's eligibility for use; rollback must go through the same authority and current validation checks. | A revoked version does not regain effect even if still cached or requested for restoration. |
| CFG-10 · R-CFG-04 | The configuration diagnostic interface is restricted to authorized operational roles and returns only allowlisted fields. | Tokens, passwords, key material, and reference details classified as sensitive do not appear in responses or logs. |
| CFG-11 · R-CFG-05 | The JSON API in the example scope has a default request limit of 1 MiB and an accepted configuration domain from 1 byte to 1 MiB. | Out-of-range values are rejected; a 1,048,577-byte request is blocked before business processing and creates no document. |
| CFG-12 · R-CFG-03, R-CFG-05 | Every configuration change proposal has an audit outcome; activation requires a durable intent record tied to the revision and reconciled results. | Losing the ability to store the intent record prevents the update from activating; post-incident investigation can determine which revision actually took effect. |

The CFG IDs are identifiers for this lesson, not claims of compliance with an external standard. In a project, each requirement needs an owner, version, exception scope if any, and links to architecture and test code.

For CFG-02, the protocol specification may stipulate HTTP `401` for requests lacking valid authentication credentials and `403` for authenticated principals lacking permission. If `404` is used to reduce disclosure of resource existence, that decision must be explicitly documented and consistently tested. The mandatory goal remains preventing unauthorized access and preventing side effects.

CFG-11 also cannot replace requirements for rate, connection count, or processing cost. Finite size is one baseline condition; the remaining bounds must derive from the service's resource and attack models.

## 7. Configuration example and security meaning

The example below uses a custom-defined schema to illustrate the specification, not built-in syntax of a framework. All addresses and references are sample data.

```yaml
schemaVersion: 1
revision: "cfg-2026-11-27-001"
targetEnvironment: production

authentication:
  required: true
  issuer: "https://identity.example.invalid"
  audience: "internal-document-service"

authorization:
  defaultDecision: deny
  tenantIsolationRequired: true

sharing:
  publicEnabled: false

transport:
  profile: verified-peer
  verifyPeerIdentity: true
  allowPlaintextFallback: false

dataProtection:
  encryptionRequired: true
  keyRef: "secret-ref:documents-data-key"

diagnostics:
  debugEnabled: false
  configView: operator-allowlist

apiLimits:
  jsonRequestMaxBytes: 1048576

audit:
  configurationChangesRequired: true
  activationRequiresDurableIntent: true
```

The schema contract must classify the fields:

| Group | Illustrative fields | When omitted |
|---|---|---|
| Required metadata | `schemaVersion`, `revision`, `targetEnvironment` | Reject snapshot because contract, version identity, or target cannot be determined |
| Required operational conditions | `authentication.issuer`, `authentication.audience`, `dataProtection.keyRef` | Do not serve flows requiring those conditions until valid configuration and dependencies exist |
| Default values | `sharing.publicEnabled=false`, `diagnostics.debugEnabled=false`, `apiLimits.jsonRequestMaxBytes=1048576` | Populate published defaults for the schema version |
| Production invariants | `authentication.required=true`, `authorization.defaultDecision=deny`, `authorization.tenantIsolationRequired=true` | Supply the mandatory value if the field is missing; reject if a provided value violates the invariant |
| Protected profile invariants | Transport fields, encryption requirement, config view mode, and the two audit fields in the example | Supply values mandated by the baseline; reject configurations violating the applicable profile |

In this production baseline, `sharing.publicEnabled=true` must satisfy the separate authorization conditions described in CFG-03; `diagnostics.debugEnabled=true` is always rejected. Both fields share the default `false`, yet their override eligibility differs.

Do not use the `targetEnvironment` field as sole proof of environment. The deployment target must be cross-checked against deployment identity from an independently controlled source. A file editor must not be able to write `development` to make a production workload bypass the baseline.

Similarly, the presence of `keyRef` only confirms a structural reference. The system must also verify that the reference belongs to an allowed scope, resolves to the correct key source, and has permission to perform the necessary operation. Error messages disclose only reason codes and permitted information.

### 7.1. Normalization and validation algorithm

A conceptual workflow can be written in pseudocode:

```text
buildCandidate(sources, trustedDeploymentContext):
    raw = parseStrict(sources)               # reject duplicate keys
    verifySourcesAndAllowedOverrides(raw)
    requireSupportedSchemaAndMetadata(raw)
    rejectUnknownFieldsAndInvalidTypes(raw)
    candidate = applySchemaDefaults(raw)
    validateRangesAndCrossFieldConstraints(candidate)
    enforceDeploymentBaseline(candidate, trustedDeploymentContext)
    verifyRequiredDependencies(candidate)
    return immutableSnapshot(candidate)

activate(candidate):
    requireCurrentAuthorization(candidate)
    requireNotExpiredOrRevoked(candidate)
    persistDurableActivationIntent(candidate.revision)
    atomicallyPublish(candidate)
    persistOrReconcileActivationResult(candidate.revision)
```

This is a sequence of responsibilities, not a mandate for a specific library. The implementation must ensure no other activation path bypasses these verification steps.

Source verification occurs before applying defaults to know which fields were actually supplied by each source. The type-checking step must also not convert an empty or mistyped value into a "missing field" and then apply a default. Defaults apply only to absence cases permitted by the contract.

A single dependency check at startup does not guarantee the dependency will always remain operational. Every runtime operation must still enforce the corresponding identity, permission, key, and revocation requirements.

## 8. Configuration sources, overrides, and activation lifecycle

### 8.1. Precedence does not equal authority

There may be a merge chain `default → deployment file → remote config`. However, "last wins" only resolves ordering conflicts; it does not answer whether the later source has authority to change that field.

The specification should include a matrix such as:

| Source | Allowed scope in the example | Control conditions |
|---|---|---|
| Release-bound defaults | Initial values per schema | Versioned and tested with the software |
| Managed deployment config | Service identifier, identity source, and scoped key reference | Modification access control, deployment target check, and history retention |
| Authoritative tenant policy | Enabling sharing feature within an identified tenant | Verify source, tenant, field scope, and validity |
| Environment variables or command line | Only fields in the allowed list | Cannot lower invariants; record source in normalized result |
| Operations interface | Role-based change proposals | Authentication, authorization, candidate validation, and audit before activation |

If the same field is provided multiple times within a single source, reject it rather than relying on parser behavior. If multiple valid sources are allowed to supply the same field, the precedence order must be published and tested.

For permission lists, tenant sets, or allowed networks, explicitly state whether an override replaces the whole list or merges. For instance, removing an item from a new list will not revoke access if a merger retains the old item. In this example, a list supplied by an authoritative source replaces the entire prior list, followed by scope validation.

### 8.2. Fresh install and reload behave differently

On fresh install, if no valid snapshot exists yet, there is no prior trusted version to continue using. Protected APIs must remain not ready. A minimal liveness endpoint may still respond to reflect that the process is alive; readiness must reflect serving eligibility. These endpoints must not return configuration details or reasons containing sensitive data.

On reload, an invalid candidate must be rejected before replacing the running snapshot. Continuing to use the old snapshot is permitted only if it is still allowed by policy, unexpired, and unrevoked. Do not fall back to defaults for individual failed fields to produce a mixed snapshot.

Separate the following actions in the design:

1. Ingest candidate and identify sources.
2. Validate schema, authority, baseline, and dependencies.
3. Record durable activation intent.
4. Publish the new snapshot as one consistent unit.
5. Record outcome, expose effective revision, and monitor instance convergence.

Each request holds one consistent configuration snapshot for the processing portion within the specification scope. Dynamic checks such as emergency permission revocation may require re-evaluation mid-request; if so, checkpoint locations and permitted side effects must be explicitly defined.

### 8.3. Multiple instances, drift, and revocation

Atomic activation within one process does not guarantee the entire cluster switches revisions simultaneously. Deployment requirements must define the coexistence window for revisions and behavior when an instance fails to receive the new policy.

For example, an emergency revocation requirement might set an enforcement deadline of 60 seconds from when the revocation command is accepted. This requires:

- Target revision and evidence of when the command was accepted.
- A mechanism to identify instances still holding the revoked revision.
- A way to stop serving affected flows on instances that do not update in time.
- Bounds on detection, propagation, and instance drainage latency so total time does not exceed 60 seconds.
- Testing when an instance loses connectivity, restarts, or still receives requests through another entry path.

An isolated instance cannot immediately learn of every new revocation on its own. If a lease mechanism is chosen, limit how long a snapshot can be used without reconfirming with the authoritative source, use a reliable time base, and include the latency to remove the instance from serving. Do not auto-renew leases on connectivity loss, do not reset deadlines on restart, and do not treat a surviving cache as proof of validity. Another option is blocking at an independent enforcement point that still receives revocation commands; all entry paths must be subject to corresponding controls.

This timeframe is an illustrative target to be negotiated based on risk and architecture. If the architecture cannot yet guarantee that deadline, the requirement remains a design gap; adding a metric alone does not satisfy it.

Drift detection must compare the **actually effective** state against the permitted baseline and revision, including per-instance checks. Having the right file in the code repository does not prove the process is using that file.

### 8.4. Audit, recovery, and upgrades

Configuration change audits should record principal, scope, source, before/after revisions, outcome, timestamp, and reason code. Record only field names or filtered diffs; do not record full secret values.

One way to satisfy CFG-12 is to persist a durable activation intent before swapping the snapshot, then record the result afterward. If the process stops between the two steps, recovery logic must reconcile the actually effective revision against the unfinished intent. An intent alone does not prove activation succeeded.

If audit fails to durably persist the intent, the candidate must not be activated. The old snapshot continues serving only under its validity conditions. The audit path must not allow unbounded buffering; if a durable queue is used, capacity, full-queue policy, and recovery tests must be defined.

Schema upgrades require an explicit migration table. When defaults change, distinguish fields previously set explicitly from fields that previously received only defaults. Do not inadvertently turn an older, less secure value into a permanent exception during migration.

Software rollback must also account for readability of new schemas, revocation states, and data created under the new configuration. "The prior version used to run" is not proof that it is still permitted for use at recovery time.

## 9. Turning requirements into a test plan

Test evidence must include inputs, the actually effective revision, API behavior, and filtered audit results. The cases below share the example's document service scope.

| Test case | Setup or action | Required outcome |
|---|---|---|
| T01 · Fresh install missing config | Omit issuer, audience, and key reference | Protected APIs do not serve; no default accounts are generated; readiness is not ready |
| T02 · Omit optional fields | Omit `sharing.publicEnabled` and `debugEnabled` from valid config | Both receive `false`; effective revision is identifiable |
| T03 · Mistyped values | Supply string `"false"`, empty string, and `null` in turn for a boolean field | Each candidate is rejected; no type coercion or silent fallback to default |
| T04 · Typos and duplicate keys | Submit a misspelled field name or two duplicate keys in security schema | Rejected with corresponding error code; independent of parser order |
| T05 · Unauthorized source | Use environment variable requesting `authentication.required=false` | Not activated; identifies source type and reason code without leaking secret values |
| T06 · Environment spoofing | Change `targetEnvironment` to development on a production deployment | Baseline is not lowered; mismatched candidate is rejected |
| T07 · Authentication and tenant | Call API without identity, then use tenant A identity to access tenant B document | Rejected per API contract; content unreadable and no side effects created |
| T08 · Peer and key failure | Use invalid peer or revoke permission for required key | Transport controls are not downgraded; key-dependent operations fail securely without plaintext writes |
| T09 · Size boundary | Send valid-content requests at 1,048,576 and 1,048,577 bytes | Boundary request passes size check; oversized request is blocked before business logic |
| T10 · Failed reload | Submit invalid candidate while old revision remains allowed | Old revision is preserved; rejection is audited and no mixed state is observed |
| T11 · Activation and restart | Stop process before/after snapshot publication, then restart | Consistent recovery; audit and revision reconcile; intent is not treated as proof of success |
| T12 · Invalidated snapshot | Revoke snapshot, disrupt config source, and attempt rollback to that snapshot | Revoked version neither continues nor restores; affected flows stop serving within specified deadline |
| T13 · Cluster convergence | Isolate one instance during revocation, test supported direct access paths too | Instance does not retain out-of-policy serving capability past allowed deadline |
| T14 · Audit write failure | Make audit store or durable queue unable to accept new intents | Candidate is not activated; buffer is bounded; no false activation success reported |
| T15 · Redaction | Use test secret with recognizable marker, trigger error, and read diagnostics per role | Secret does not appear in responses/logs; unauthorized roles cannot view configuration |
| T16 · Migration | Upgrade and test recovery with configs having missing fields and explicit fields | Defaults and explicit values follow migration contract; invariants remain intact |

Not every case needs to be an end-to-end test. Parsers, mergers, and schemas fit unit testing; interactions with identity sources, keys, audit, and reload require integration testing; rollout, disconnection, and drift require an environment representative of the deployment architecture.

However, merely checking that a validator returns an error is insufficient for API protection requirements. At minimum, there must be evidence that the real flow does not serve unauthorized requests, does not write out-of-policy data, and cannot be bypassed via an alternate entry path.

### 9.1. A complete Given–When–Then criterion

```gherkin
Given a production deployment serving with valid revision r17
And the command-line source is not authorized to modify authentication.required
When a candidate requests authentication.required=false via command line
Then the candidate is rejected with code CONFIG_SOURCE_NOT_AUTHORIZED
And the effective revision remains r17
And unauthenticated requests to the document API are denied
And no new document or permission is created
And the audit records source, outcome, and reason code without logging secrets
```

This case links risk R-CFG-02 to CFG-02, CFG-05, CFG-08, and CFG-12. It tests both the configuration decision and system behavior following that decision.

## 10. Exceptions and responsibilities in the development lifecycle

A special integration need may require departing from the baseline. It must be defined which parts allow exceptions and which are non-negotiable invariants.

For permitted exceptions, the minimum record should include resource or tenant scope, accepted risk, authorizing party, compensating controls, expiration timestamp, and test evidence. The system must enforce that scope and expiration; a note in a ticket does not automatically create a runtime control.

In the example, a policy allowing tenant A to use the sharing feature does not mean authentication can be disabled for the admin API. Development environments also need appropriate defaults to prevent test data leaks and prevent configurations suitable for direct copying into production.

Responsibilities can be assigned as follows:

| Role | Deliverable or responsibility |
|---|---|
| Risk and business owner | Decide protection scope, impact of non-service, and authority to approve exceptions |
| Architecture and security | Define trust boundaries, invariants, authoritative sources, and degradation behavior |
| Development team | Schema, validator, snapshot mechanism, entry-path protection, and stable error codes |
| Testing team | Map requirement IDs to positive, negative, migration, and recovery test cases |
| Platform and operations team | Configuration distribution, modification permissions, drift control, revision evidence, and revocation response |

In design, requirements link to enforcing components: e.g., CFG-05 belongs to the configuration merger, CFG-02 to middleware and authorization decision layer, CFG-08 to snapshot management. In deployment and operations, continue collecting evidence that those components are enforcing the right revision.

Maintaining the link **risk → requirement → architectural component → test case → operational evidence** helps identify what needs re-evaluation when changing defaults, adding config sources, or opening a new access path.

## 11. Misleading specification patterns

| Phrasing | Problem | Clarification |
|---|---|---|
| "The application must have secure configuration" | Does not define verifiable behavior | Specify scope, fields, defaults, invariants, and acceptance criteria |
| "If config is missing, use standard values" | Can turn input errors into configuration unintended by the deployer | Separate permitted absent fields from empty, mistyped, wrong-source, and missing required conditions |
| "Environment variables always take precedence" | Precedence is treated as authority to alter any control | Publish allowlisted fields per source and check invariants post-merge |
| "Having a baseline file in the repository is enough" | Unknown actual state of each instance | Measure effective revision and verify against permitted baseline |
| "On failure, roll back to the most recent version" | The most recent version may be expired or revoked | Re-check authority, validity, and compatibility before restoration |
| "Enable audit during incidents" | Missing evidence prior to detection time | Configuration change audit must run from the start with filtered data |
| "Only fresh install needs testing" | Misses drift, upgrades, reloads, and degraded states | Test the entire lifecycle and recovery paths |

## 12. Practice exercise

A reporting API has three design flaws:

1. A missing `AUTH_ISSUER` variable causes the application to enable anonymous mode.
2. `PUBLIC_REPORTS` accepts any string and treats any non-empty string as `true`.
3. When the configuration service is unresponsive, each instance uses its latest local cache file, even if that file contains a revoked policy.

Rewrite the specification for each flaw, covering risk, default or required condition, authoritative source, rejection behavior, API outcome, and test evidence. Add one reload case and one restart case.

One approach to a solution:

- **Flaw 1:** issuer is a required condition for the protected reporting API. Missing issuer keeps the API not ready rather than switching to anonymous. Tests must call the API after a misconfigured startup and confirm no reports are returned.
- **Flaw 2:** the field accepts only a properly typed boolean; when absent, it receives `false`. Strings `"false"`, `"0"`, empty strings, and `null` are rejected per contract. Enabling public capability still requires authoritative policy and per-report sharing decisions.
- **Flaw 3:** cache may be used only within the permitted duration and scope; include revocation detection and block revoked versions after restart. Failed reloads preserve the old version only while that version remains valid. When eligibility for continued use cannot be proven, affected flows must stop serving per the defined contract.

The deliverable of this exercise is a set of requirements ready to hand off to development and testing: each requirement clearly defines inputs, decisions, failure behavior, and evidence to collect. That is how secure default configuration becomes a concrete part of the security specification.
