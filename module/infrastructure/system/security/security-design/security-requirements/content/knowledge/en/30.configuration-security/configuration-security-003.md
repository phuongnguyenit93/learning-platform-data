# Environment-specific secret

## 1. Environment-specific secrets are a permission boundary

An **environment-specific secret** is a secret issued, stored, used, and lifecycle-managed within the scope of a defined environment or security domain. Production database passwords, staging webhook signing keys, and test-runner credentials must have separate usage scopes. Splitting variable names or creating two copies of the same credential does not create this isolation.

A secret can be a password, private key, symmetric signing key, client secret, API token, or material used to decrypt data. That value grants a specific capability: connecting to a database, calling a service, signing a message trusted by another party, or decrypting data. The problem to solve is who may use which capability, in which environment, and for how long.

In the **Configuration security** chapter of the security requirements module, the goal does not stop at the rule "each environment has its own configuration file." Risks must be translated into verifiable requirements for workload identity, secret access permissions, usage targets, provisioning, rotation, audit, and recovery.

For example: a report-processing worker in staging is exploited. If it can read or use production database credentials, a test incident can turn into a real data incident. If the secrets differ but the staging account is still granted access to production data, the boundary still fails the requirement.

### Learning objectives

After this lesson, learners can:

1. Identify the environment and security domain to which each secret belongs.
2. Distinguish separating values, separating identities, separating permissions, and separating target resources.
3. Specify runtime secret provisioning without trusting caller-declared environment fields.
4. Handle rotation, revocation, secret store outages, and recovery without cross-environment misuse.
5. Link risks to requirements, enforcement points, and acceptance evidence.

## 2. Defining environment scope and secret types

### 2.1. An environment is not just an `ENV` string

Development, test, staging, production, and preview environments typically have different trust levels, operators, and data. However, naming alone does not create a boundary. It must be explicitly documented which workloads belong to an environment, who may deploy there, which identities are issued, which secret store serves it, and which resources are permitted for use.

An `ENV=production` variable, namespace name, or label on a secret can help organize configuration. If a staging workload can alter those values itself and thereby receive production permissions, the mechanism is trusting configuration data instead of an authoritative identity.

A minimal scope description includes:

| Component | Questions to lock down |
|---|---|
| Security domain | Are production and staging treated as two independent boundaries? |
| Workload identity | Who issues, verifies, and binds identity to the environment? |
| Administrative principals | Who creates, reads, updates, revokes, and grants access to secrets? |
| Target resources | Which databases, APIs, data stores, issuers, or verifiers accept the secret? |
| Provisioning path | Does runtime fetch secrets directly, via an agent, or via a broker? |
| Exceptions | Which DR sites, operational tools, or integrations require a separate permission domain? |

A DR site may belong to the same production domain and receive production permissions per recovery design. That differs from granting production credentials to staging for testing convenience. Decisions must rest on actual approved boundaries and permissions, not be inferred from site names.

### 2.2. Classifying secrets by granted capability

| Secret group | Examples | What must be isolated per environment |
|---|---|---|
| Data access credentials | Database password, object storage token | Accounts, data permissions, endpoints, and network paths |
| API calling credentials | API token, OAuth client secret | Clients, permission scopes, resources, and partner accounts |
| Signing keys | Token, webhook, or message signing keys | Permitted signers and the set of accepting verifiers |
| Session protection keys | Session cookie MAC or encryption keys | Sessions and application hosts of each environment domain |
| TLS/mTLS private keys | Private key bound to a client certificate | Identities trusted by recipients and service permissions |
| Data encryption keys | DEK, KEK, or permission to call decryption services | Data, encryption context, key history, and recovery procedures |
| Deployment credentials | CI/CD tokens, workload identity impersonation rights | Target deployment environments and runtime secret-granting rights |

Public certificates, secret names, client IDs, or endpoints are typically not secrets themselves. Nevertheless, their integrity is critical: altering an endpoint or secret reference can cause the application to send credentials to the wrong place. A secret reference can also reveal system structure, so its disclosure remains governed by organizational information policy.

### 2.3. Lower environments still need substantive protection

Do not use weak or shared credentials just because data is labeled "test." Staging can hold sensitive data, billable integrations, or permission to send external notifications. Credentials used there must still have appropriate quality, least privilege, and lifecycle controls.

Per-branch preview environments need scoped identities and resources; they must not inherit production secrets or all staging secrets merely because they run the same image. On personal developer machines, prefer time-bounded personal identities and development resources; do not distribute production runtime credentials as sample configuration.

## 3. Threat model: how can a secret end up in the wrong environment?

### 3.1. Assets, adversaries, and assumptions

Assets to protect include secret values, capability to use secrets, target data, trusted identities, and availability during secret changes. Permission to call a signing or decryption service is also a sensitive capability, even if the caller never reads the private key.

Adversaries can be users controlling application input, people with permission to run code in test environments, contributors controlling untrusted pipelines, or a compromised workload. The model also accounts for operational mistakes: configuration copying, overly broad role grants, and restoring the wrong backup.

We do not assume an administrator with full system control is compromised and yet all secrets can still be protected merely by renaming. Cross-environment administrative privileges must be identified separately, minimized, and audited; do not mix them with ordinary runtime identities.

### 3.2. Key scenarios

| Risk ID | Scenario | Consequence |
|---|---|---|
| R1 | Staging workload reads or uses a production secret | A lower-environment incident expands to real data |
| R2 | Configuration points to wrong secret or endpoint; fallback to another environment exists | Application runs with wrong permissions while still reporting healthy |
| R3 | CI, images, logs, dumps, or backups carry secrets across environments | Secrets escape the managed provisioning path and permissions |
| R4 | Signing keys or credentials are shared across environments | Test-environment messages, tokens, or sessions are accepted in production |
| R5 | Rotation/revocation only changes the value in the store; old consumers or sessions still work | Exposed credentials remain valid or service is disrupted |
| R6 | Secret store outage, restore, or break-glass opens out-of-scope permissions | Recovery breaks boundaries or leaves no forensic evidence |

An illustrative attack chain: a contributor controls a test job → the job changes the `environment` parameter to production → the broker trusts this parameter to choose a role → the job obtains production credentials → connects to real data. The point to fix is making authorization depend on authoritative identity and deployment context; validating an `environment` string in the UI is insufficient.

### 3.3. Security invariant

> A workload must only receive or use secrets belonging to the environment, service, and purpose granted to its authoritative identity; changing configuration, version, pipeline, or recovery paths must not silently expand that scope.

The invariant has two halves: permission to fetch the secret and permission to use the capability the secret grants. Being unable to read a production secret while still being allowed to call an unrestricted production signing service can still cross the boundary. Conversely, having two different passwords where the same account is granted read access across all environments still does not create isolation.

## 4. Architecture for environment-scoped secret separation

### 4.1. Separating across multiple layers with clear responsibilities

| Layer | Design requirement | Limitation if relying on this layer alone |
|---|---|---|
| Values and key material | Credentials/keys provisioned separately per environment domain | Different values can still hold cross-environment permissions |
| Identity | Staging and production runtimes are distinct principals | Overly broad roles or trust policies can bridge the two domains |
| Secret store | Resources, namespaces, or stores have explicit access control | Path names or labels do not enforce permissions by themselves |
| Management infrastructure | Accounts/projects/clusters may be separated per risk model | Infrastructure separation still requires admin and pipeline controls |
| Target resources | Target accounts and data accept only the right environment permissions | Firewalls do not replace database/API authorization |
| Network | Allow only necessary routes to stores and resources | Being on the same network does not mean the same trust level |
| Lifecycle and audit | Rotation, revocation, recovery, and alerts have owners | Storing secrets properly does not ensure consumers use them properly |

A shared secret manager can serve multiple environments if it has an appropriate permission model, trust boundary, and isolation evidence. Separating stores or accounts is an option to reduce the blast radius of administrative mistakes, not a sufficient condition to skip real permission checks.

### 4.2. Provisioning based on workload identity

```mermaid
flowchart LR
    D["Controlled deployment configuration"] --> W["Workload with environment/service-bound identity"]
    I["Authoritative identity verification source"] --> W
    W --> B["Secret manager or authorization-checking broker"]
    B --> S["Secret for right environment, service, and purpose"]
    S --> W
    W --> T["Target resource in right environment"]
    B --> A["Audit: principal, resource, version, decision"]
    W -. "Denied" .-> X["Secret or resource of another environment"]
```

The identity source can be workload identity or a managed bootstrap mechanism. The authorizing party must verify the issuer, audience, and required identity attributes per the chosen system; do not trust self-asserted headers, pod names, or an `ENV` string sent by the application.

Runtime identities must only read or use the exact resources needed. Permissions to create versions, modify policies, list broadly, export keys, or impersonate other principals must be separated by duty. If a broker exists, the broker must preserve this boundary rather than turning into a gateway that takes an arbitrary `secret_path` and reads it using administrative privileges.

### 4.3. The bootstrap problem

If an application needs a long-lived token to fetch secrets and that token is embedded in a shared image, the boundary may already be broken before the first secret store access. The source of bootstrap credentials, storage location, scope, lifetime, and revocation method must be specified.

Prefer time-bounded identity issuance bound to the workload and deployment environment. When static credentials are unavoidable, provide environment-specific distribution channels, least privilege, storage protection, and rotation; do not let one bootstrap credential open the entire vault and leave distinguishing environments to application code.

## 5. Configuration contract: binding secrets to the right target

### 5.1. Authoritative binding record

Each binding must answer: which secret, which consumer, which purpose, which environment, and for use with which resource. A reference structure can include:

| Field | Meaning |
|---|---|
| Environment/domain | Security domain cross-checked against deployment identity |
| Service and purpose | Service and granted operation, e.g., reading reports |
| Principal | Runtime identity permitted to receive or use the secret |
| Secret resource ID | Authoritative identifier at the provider; not just an arbitrary name |
| Version policy | How the currently permitted version is selected and revocation status |
| Target identity | Database/API/issuer and permitted target permissions |
| Owner | Secret manager owner, consumer owner, and change workflow |
| Lifetime | Expiration, cache, rotation, revocation, and recovery |

An `environment=prod` label in metadata is useful for cross-checking but does not replace provider permissions. If a caller can edit labels or choose an arbitrary resource ID and attach a production label, that check does not prove secret provenance. Both binding edit permissions and actual resource access permissions must be controlled.

### 5.2. Two-environment configuration example

The example below is an **illustrative schema**, not syntax for a specific secret manager. `secret://` URIs represent references only and contain no secret values.

```yaml
# Managed binding for staging
service: report-api
environment: staging
workload_principal: report-api-staging
purpose: database-report-read
secret_ref: secret://staging/report-api/database-reader
version_selector: active
target_ref: database://staging/reports
fallback_secret_refs: []
---
# Managed binding for production
service: report-api
environment: production
workload_principal: report-api-production
purpose: database-report-read
secret_ref: secret://production/report-api/database-reader
version_selector: active
target_ref: database://production/reports
fallback_secret_refs: []
```

In staging runtime, replacing `secret_ref` with the production reference must be denied at the secret manager/broker, even if the application has a binding-check bug. If `target_ref` is changed to the production database, configuration checks, target account permissions, and network layers must prevent out-of-scope operations. A reference does not itself grant access permissions.

Do not configure ordered fallbacks like "if production is unavailable, try staging" or vice versa. Do not use a shared default credential when environment variables are missing. A required configuration that has not determined its environment or binding is an error that must be detected before opening business connections depending on that secret.

### 5.3. Verifying the target and meaning of a secret

Having the right secret resource can still send it to the wrong place if the endpoint is altered. Bindings must tie credentials to the target identity; connections must verify peer identity and use an appropriate protected channel, while using an account with the right environment's data permissions.

For signing tokens, separate keys and verify issuer, audience, purpose, and the system's token conditions. Merely having a different `kid` does not stop production from accepting a staging token if trust configuration still trusts all staging keys. For mTLS, control which client identities the recipient accepts; sharing a CA does not itself prove the same environment or permission.

For session cookies, session protection material, host/domain scope, and session acceptance policy must prevent cross-environment confusion. Renaming a cookie is an organizational measure, not a substitute for key separation or server-side authorization checks.

## 6. Runtime provisioning and usage

### 6.1. Reference runtime flow

```text
initialize_secret_binding(deployment_context):
    identity = obtain_and_verify_workload_identity()
    scope = authoritative_scope(identity, deployment_context)
    binding = load_approved_binding(scope.environment, scope.service, purpose)
    require binding.principal matches identity.authorized_principal
    require binding.target belongs to scope.allowed_resources

    resource = provider.describe_authorized(binding.secret_resource_id)
    require resource.id matches binding.secret_resource_id
    require resource is permitted for scope.environment and purpose

    # Provider/broker must enforce permissions, not just the app comparing labels.
    secret_version = provider.read_active_version_as(identity, resource.id)
    require secret_version is allowed, current_enough, and not expired
    require target_identity_matches(binding.target)

    install_for_authorized_consumer(secret_version, binding.target)
    emit_audit(resource.id, secret_version.id, decision=ALLOW)
    enable_only_operations_whose_binding_is_ready()
```

The functions describe responsibilities to be implemented; this is not an SDK that already provides these guarantees. `deployment_context` must come from an authoritative deployment source and be cross-checked against identity, not from an HTTP request field, job parameter, or caller-editable file.

Reading a secret is a network operation to an authorized control system; it does not grant the application permission to use that credential with any target. Successfully receiving a secret is also insufficient to mark the application ready for a misconfigured binding.

### 6.2. Delivering secrets into the process

Secrets can be delivered via API, agent, controlled mounted files, or another platform-appropriate mechanism. The specification must lock down which consumers can read them, how versions are updated, file/memory permissions, and which paths could copy values outward.

Environment variables are not an inherent secrecy guarantee: depending on platform and operational privileges, values can appear in process info, dumps, diagnostic tools, or configuration logs. Mounted files also require clear access permissions, paths, and update behavior. Do not choose a channel simply because it is called "secret injection."

Applications must not log values at startup, serialize full configuration into errors, or return secrets via diagnostic endpoints. Limit retention duration and copies in memory where possible; do not promise absolute erasure across every runtime if the platform lacks that verifiable capability.

### 6.3. Time-bounded caching and failure handling

For authentication credentials in the example profile, runtime cache is at most 60 seconds from the last successful fetch. Cache hits must not extend this deadline. Failed refreshes do not make an expired value valid and do not trigger searching for secrets in another environment.

- Fresh startup missing a required secret: do not enable operations depending on that secret; readiness and error status must reflect the unmet condition.
- Running process while provider fails: use a cached version only while within expiration and unrevoked per the designed mechanism; upon expiration, halt new operations requiring that credential.
- Revocation notice or invalid binding received: do not continue using cache merely because TTL has not expired; revoke usage rights and handle pools/sessions per revocation requirements.
- Provider recovers: reload binding and version in the right scope, verify, and only then re-enable operations; do not use "last known value" indefinitely.

Without connectivity to the revocation source, a system cannot immediately know every new decision. Therefore, the specification must lock down the maximum staleness window allowed and coordinate rejection capability at target resources. Cache TTL alone does not ensure already-open sessions are invalidated.

## 7. CI/CD, images, and promoted configurations

### 7.1. Promote code and artifacts; provision secrets per deployment target

One design approach is building an image containing no environment secrets, then deploying the same artifact with separate bindings and identities in staging or production. The build step does not need to read production runtime credentials merely to produce an artifact.

Secret references are managed per environment; values are provisioned at runtime or in an explicitly controlled step. Do not substitute placeholders with production secrets and package the result into images, archives, publicly downloadable manifests, or artifacts reused across environments.

Account for old image layers, build caches, temporary files, test reports, logs, and diagnostic data. Deleting a value from the final config file does not prove it is absent from an intermediate output. This lesson focuses on environment boundaries; repository and artifact requirements must support that same boundary.

### 7.2. Separating test, deployment, and runtime job permissions

Jobs running code from untrusted sources must not be granted production secrets or permission to impersonate production principals. The release path must verify CI identity trust conditions per platform: issuer, audience, repository/workflow, and required deployment target.

Deployment permissions must also be evaluated for indirect privileges. A job that does not read secrets directly yet can modify a production workload to print secrets to logs still holds sensitive power. Separate steps and roles, restrict deployment scope, protect identity configurations, and audit such changes.

Do not select a production role solely from branch names or a caller-supplied `environment` parameter. That context must be verified at the authorization point. Measures such as branch protection or approval gates support the trust chain but do not replace permission checks at the secret provider and target resources.

### 7.3. Test secrets and sample data

Tests use fixtures or credentials issued specifically for test resources. Do not take production secrets to "test like production," even if the test runs only a read query. Production integration testing, if truly needed, must be a production-domain activity with its own identity, scope, and monitoring.

When data is copied down to lower environments, remove credentials, session tokens, embedded keys, or references that could open production permissions. Masking business data does not automatically handle every secret in backups or accompanying configurations.

## 8. Rotation, revocation, and secret destruction

### 8.1. Distinguishing rotation from revocation

**Rotation** creates or transitions to a new version/credential on a planned schedule. **Revocation** stops an issued credential or capability from continuing to be accepted. Switching an `active` alias in the secret store only changes how consumers fetch the value; it does not automatically stop the old password from working at the database or invalidate old tokens at partners.

For authentication credentials, a rotation flow can include:

1. Create a new credential/version with the right environment and permissions; register it at the target resource via an authoritative admin channel.
2. Verify the new credential using a minimal in-contract operation, without logging the value as evidence.
3. Switch binding or alias in a controlled manner; consumers load the new version and update connections/pools.
4. Observe consumers and errors, bounding the planned dual-acceptance window.
5. Revoke the old credential at the authentication point; invalidate old sessions/pools if required by the revocation objective.
6. Retain audit metadata, complete cleanup of old material per policy, and re-test access paths.

A consumer must prove which version it is using via provider-issued IDs and runtime status, not by printing secret values or hashes into logs. Hashes of low-entropy secrets can become data aiding secret guessing; version IDs avoid the need to expose such traces.

### 8.2. Illustrative timing profile

The following values are targets for the `report-api` example, not mandatory standards for every system:

| Condition | Measurable target |
|---|---|
| Authentication credential cache | At most 60 seconds from successful read, not extended on cache hit |
| Switch to new credential | All active consumers switch within 5 minutes from when the new version is activated |
| Planned rotation dual-acceptance | At most 10 minutes per approved window |
| Emergency revocation | Within 5 minutes from when the authoritative control source accepts the command, in-scope credentials/sessions must no longer be usable |
| Cross-environment production access | One denied attempt generates an alert within 60 seconds |
| Example break-glass privilege | Maximum lifetime of 30 minutes, no auto-renewal |

5-minute revocation is an end-to-end requirement spanning secret provider, caches, target resources, and related sessions, not just the time to send the command. If a database keeps old authenticated sessions open indefinitely, close sessions or add enforcement. If self-contained tokens lack instant revocation, evaluate token lifetime, verification caches, and appropriate rejection mechanisms; do not claim 5 minutes was achieved merely because a key was deleted from one store.

For planned rotation, the dual-acceptance window must end at the locked-in limit. For a credential-exposure incident, do not extend the window merely to reduce errors. If an external dependency cannot support the target, change the design, limit scope, or record an unmet requirement with a managed exception.

### 8.3. Data encryption keys have a different lifecycle than login credentials

Do not mechanically apply a "delete old version after 10 minutes" rule to data decryption keys. Old data or backups may still need old keys. Encryption key rotation must define which data uses which key, how rewrap/re-encryption works, historical decryption permissions, and conditions allowing key destruction.

Production keys must not be granted to staging merely to read a copy of production data. Data transfers must go through an authoritative process to reduce sensitivity and re-encrypt using the target environment's key, with evidence that production privileges were not carried downward.

Destroying keys too early can cause loss of recoverability. Keeping old keys indefinitely with broad decryption permissions also creates risk. Tie retention periods to concrete data, backup, and recovery plans; the credential SLOs in section 8.2 apply only to the specified types.

## 9. Audit, incidents, and recovery

### 9.1. Recording evidence without recording secrets

Events for issuance, reading, brokered usage, denial, binding changes, rotation, revocation, and break-glass must record principal, environment, service, purpose, resource ID, version ID, decision, reason code, and timestamp. Log granularity must suffice to correlate consumers with changes at the provider and target resources.

Do not log secret values, private keys, connection strings containing passwords, tokens in headers, or full payloads. Do not attach arbitrary caller-supplied values as metric labels. Error and diagnostic endpoints must follow the same redaction rules, not just primary application logs.

Log read permissions, audit config edit permissions, and retention periods must have owners. In the example profile, access and binding-change audits are retained for 90 days; this is an illustrative operational parameter to adjust to real needs. Do not treat this mark as a general legal requirement.

### 9.2. When cross-environment secret misuse is suspected

The procedure should include:

1. Block the provisioning path or role causing the boundary crossing; identify actual consumers and resources via IDs without propagating secret values into investigation channels.
2. Revoke exposed credentials/capabilities at the accepting parties; handle related sessions, tokens, or pools per incident scope.
3. Identify data and operations that may have occurred, along with copies in logs, artifacts, dumps, or backups.
4. Provision new appropriately scoped credentials and fix the root binding/permissions; do not merely rename a secret or delete one config file.
5. Test cross-environment permissions, revocation, and recovery before re-enabling affected consumers.

If the same credential was used across multiple environments, investigate every place capable of accepting it. Rotating only the copy in a store while skipping the original authentication point does not resolve the risk.

### 9.3. Recovery must not alter boundaries

Restoring a secret store, agent, or deployment must preserve principal and resource scopes. Encrypted backups remain sensitive data requiring separate restore and decryption permissions; do not automatically dump all production secrets into a test environment to verify a backup works.

A secret store outage is no reason to enable shared credentials, skip environment checks, or export secrets into unmanaged temporary files. Recovery may proceed via a same-production-domain site or designed mechanism, but must re-verify identity, valid versions, and revocation status.

Application rollbacks must also read current bindings. Do not restore revoked credentials merely to make an old code version run. Compatibility with new versions must be evaluated before rotation; if no safe consumer remains to run, follow the defined recovery plan rather than breaking boundaries.

### 9.4. Break-glass and decommissioned environments

Emergency privileges require a dedicated principal, concrete scope, accountable person, expiration, and audit. In the example profile, access expires in at most 30 minutes, triggers alerts, and requires a new decision to re-grant; no auto-renewal in background scripts.

When a preview/test environment is destroyed, revoke its identities, credentials, and provisioning paths, clean up target resources, and verify no valid consumers remain. Destroying a pod does not automatically revoke copied tokens. For encryption keys, material destruction must still obey the data/backup conditions in section 8.3.

## 10. Matrix of verifiable security requirements

The word "must" in the table below describes obligations of the reference profile. When applying to a real product, the team must finalize environments, owners, and timing values per risk. IDs link requirements to architecture and acceptance cases.

| ID / risk | Requirement | Enforcement point and owner | Acceptance evidence |
|---|---|---|---|
| ENVSEC-01 / R1, R2 | Consumer environment and service must be determined from authoritative identity/context; callers must not choose permissions via `ENV` variables or job parameters. | Identity platform and secret broker | AC-01: changing parameters does not open production resources; decisions bind to the right principal. |
| ENVSEC-02 / R1 | Runtime principals may read/use only the exact resource and purpose in the granted environment; no cross-domain wildcards. | Provider/broker policy; secret owner | AC-02: cross staging–production read and use are denied at the authorization point, not just in UI. |
| ENVSEC-03 / R1, R4 | Credentials/keys and target resource permissions must be separated; production must not accept staging credentials or signing capabilities outside defined policy. | IAM/database/API and verifiers; resource owner | AC-03: test credentials/tokens in right environment are accepted, cross-environment use is denied with no business impact. |
| ENVSEC-04 / R2 | Bindings must bind principal, secret resource, purpose, and target; missing/invalid bindings must block secret-dependent operations with no fallback to another environment. | Config loader and runtime; feature team | AC-04: wrong reference/target or missing secret creates no out-of-scope business connections; readiness reflects accurately. |
| ENVSEC-05 / R3 | Artifacts promoted across environments must contain no runtime secrets; untrusted jobs must not fetch or indirectly use production privileges. | CI/CD, registry, and deploy config; release team | AC-05: inspect outputs and test CI principals; cannot fetch production secrets or alter production workloads via ungranted paths. |
| ENVSEC-06 / R5 | Auth credentials cache at most 60 seconds; refresh errors neither extend nor switch environments; revoked values cannot keep being used per revocation mechanism. | SDK/agent and pools; runtime team | AC-06: controlled clock proves cache hits do not extend expiry, outages do not trigger fallback. |
| ENVSEC-07 / R5 | Consumers switch to new versions within 5 minutes, planned dual-acceptance window at most 10 minutes; end-to-end revocation at most 5 minutes. | Secret owner, resource owner, and runtime | AC-07: measure runtime versions and target acceptance, including existing connections/sessions. |
| ENVSEC-08 / R3, R6 | Audits must record principal, resource/version, environment, and decision, retained 90 days per profile; no secrets in logs/traces/errors. | Provider, runtime, and audit system; ops team | AC-08: reconcile events and verify data redaction across all outputs in scope. |
| ENVSEC-09 / R1, R6 | One denied cross-environment production access attempt must raise an alert within 60 seconds. | Monitoring and enforcement point; security team | AC-08: generate fixture event and measure from denial timestamp to alert. |
| ENVSEC-10 / R5, R6 | Restore/rollback must preserve environment permissions and revocation state; historical decryption keys are destroyed only when data/backup conditions are met. | Recovery procedure and key management; data owner | AC-09: isolated restore with sample data neither brings production privileges down to staging nor loses required decryption capability. |
| ENVSEC-11 / R6 | Break-glass must have bounded scope, audit, and maximum 30-minute expiration, without auto-renewal. | Emergency privilege issuer; authorized ops team | AC-10: privilege works in scope then loses effect on schedule at both provider and related targets. |
| ENVSEC-12 / R1, R6 | Environment teardown must revoke its principals/credentials; credentials must not be reused for a new environment. | Environment lifecycle management; platform owner | AC-11: identities or credentials retained from torn-down environments can no longer read secrets or access resources. |

Example weak requirement: "staging and production use different `.env` files." Better verification is ENVSEC-02 combined with ENVSEC-03: the staging principal is denied fetching production secrets, while production resources deny staging credentials. These two conditions guard two distinct abuse paths.

## 11. Test design and acceptance criteria

### 11.1. Environment and measurement method

Use test secret providers/brokers, isolated target resources, test principals, and short-lived credentials without access to real data. For signing keys, use fixture issuers and verifiers. Do not attempt cross-environment login using real production credentials from staging merely to prove a requirement.

Measure at least three points: authorization decisions at the provider, version/binding at the consumer, and operation acceptance at the target. HTTP 403 from an API or a "wrong environment" line in application logs does not prove the provider and target resources have independent boundaries.

Timing bounds require agreed start/end timestamps and measurement tolerance. Use a monotonic clock when measuring within a single process; when correlating multiple systems, account for clock skew and collection latency. Do not log secret values to create evidence.

### 11.2. Acceptance test cases

**AC-01 — Cannot self-declare environment to escalate privilege, traces to ENVSEC-01.**

- Given: a test principal granted permissions for `report-api-staging` and having no production permissions.
- When: `ENV`, secret reference, environment parameter, or job payload is changed to production.
- Then: effective permissions do not switch to production; production resources are not returned; audit records the true principal and denial decision at the authorization point.
- Control check: valid staging binding still works, avoiding false conclusions from a full provider outage.

**AC-02 — Testing read and usage permissions, traces to ENVSEC-02.**

Test the staging principal attempting to read production resources, list production namespaces, and call the broker to sign/decrypt for production purposes. Every out-of-privilege capability must be denied. Test the reverse direction for the production runtime principal if the design does not grant staging permissions; broad human administrative privileges must be a separate principal and recorded separately. Do not check merely that two secrets have different names.

**AC-03 — Recipient rejects wrong-environment capabilities, traces to ENVSEC-03.**

Staging credentials must work with staging resources within granted scope and be rejected by production fixtures. Tokens or messages produced by staging keys must be rejected by the production verifier, even when structurally valid and properly signed with the staging key. Check issuer/audience/trust configuration per contract. Evidence must show no data modification or business action occurred at the production fixture target.

**AC-04 — Missing, invalid, or swapped configuration, traces to ENVSEC-04.**

In turn configure a missing binding, point to a production secret from staging, change metadata without authority, and point staging credentials to a production fixture target. The consumer does not enable the secret-dependent operation, does not send credentials to out-of-contract targets, and does not search for default credentials. Observe provider calls, readiness, and business connections; an authorized connection to the secret store is not a prohibited business connection in this case.

**AC-05 — Artifacts and pipelines, traces to ENVSEC-05.**

Build using a fixture credential with a recognizable marker, inspect outputs in scope including images/layers, saved caches, artifacts, reports, and logs. Promoted artifacts contain no environment runtime secrets. Jobs running untrusted sources are denied fetching production roles/secrets and denied modifying production workloads or bindings. Validly granted release jobs operate only within defined scope. A scanner finding no markers is only partial evidence and does not prove every indirect privilege path is controlled.

**AC-06 — Cache expiration and provider outage, traces to ENVSEC-06.**

Fetch a fixture version at `t0`, make the provider stop serving, and repeatedly hit the cache. No cache hit may push expiration past `t0 + 60 seconds`; past expiration, new credential-dependent operations must stop per contract. Newly started processes during the outage also do not use default credentials. Restore the provider and verify consumers load the right version and environment before re-enabling. Send a revocation notice while cache is still valid to confirm TTL does not override revocation decisions.

**AC-07 — End-to-end rotation and revocation, traces to ENVSEC-07.**

Create a new version dedicated to staging and activate it at a recorded timestamp. Within 5 minutes, all active staging consumers switch to the new version; production versions/bindings do not change from this operation. Close the planned dual-acceptance window in at most 10 minutes and attempt authentication using the old credential at the fixture.

Next, perform emergency revocation of the new credential at the authoritative source while new connections, existing pools, and open sessions exist. Within 5 minutes from when the command is accepted, no path in scope may continue using the revoked credential/session. If deleting the version from the store still leaves old sessions able to operate, the case fails. Do not use secret contents as identifying labels in evidence; use resource/version IDs and fixture session IDs.

**AC-08 — Audit, redaction, and alerting, traces to ENVSEC-08/09.**

Generate allowed, denied, binding-change, and rotation operations. Reconcile principal, resource/version ID, environment, decision, and timestamp across provider, consumer, and target. Use test secret markers to inspect logs, traces, API errors, and diagnostics; values must not appear. One staging principal denied access to a production fixture must raise an alert within 60 seconds. Verify permission settings and 90-day retention; there is no need to wait 90 real days to verify retention/deletion policies and policy edit permissions.

**AC-09 — Restore, rollback, and historical keys, traces to ENVSEC-10.**

Restore a test backup inside an authorized domain using the corresponding fixture key. Revoked credentials must not reactivate, consumer rollback must not fetch prohibited versions, and staging must not receive production keys. For sample encrypted data still within retention, required historical keys still decrypt per permissions; destroy keys only when migration/backup evidence shows conditions are met. The case must confirm both boundary preservation and data recoverability.

**AC-10 — Break-glass expiration, traces to ENVSEC-11.**

Grant a properly scoped emergency fixture principal with a 30-minute or shorter lifetime. Verify audit and alerts, attempt an out-of-scope action, then advance test time past expiration. Permissions must expire at both the secret issuer and related resources; surviving tokens/sessions must be evaluated against the agreed revocation target. Do not treat the UI showing "expired" as proof target permissions are gone.

**AC-11 — Environment teardown, traces to ENVSEC-12.**

Create a fixture preview environment, issue principals/credentials, and retain a test copy for verification. Destroy the environment using the operational procedure; verify old principals cannot read secrets and old credentials no longer work at target resources. A new preview environment must receive its own permission lifecycle rather than inheriting old credentials merely for sharing a branch name.

### 11.3. Criteria for completing acceptance

A feature meets the profile when there is an inventory of bindings and owners, permission evidence at provider and target, cases AC-01–AC-11 pass on the deployment architecture, and rotation/recovery procedures are measurable. CI paths, caches, pools, signing/decryption brokers, and indirect privileges must be within the evaluated scope.

Each conclusion must bind to policy version, consumer, identity config, and target resource. Missing evidence or dependencies failing SLOs must be recorded as unmet or a scoped, time-bound exception with an accountable owner; do not mark passing merely because the application stays running.

These cases are acceptance specifications for implementers, not a claim that a specific system has been tested. When changing secret managers, trust policies, SDK caches, CI identities, topologies, or how resources authenticate sessions, re-run affected cases before retaining prior conclusions.

## 12. Situations requiring separate decisions

### 12.1. Partner issues only one credential for multiple environments

Do not copy that credential into two namespaces and claim separation. Request sandbox credentials or real scoped permissions if the partner supports them. Another option is keeping sensitive permissions in an integration gateway within the granted domain, allowing lower environments to perform only a safe set of test operations through verifiable policy.

The gateway must still authenticate callers, restrict purpose, and prevent staging from arbitrarily controlling requests that use production credentials. If there is no way to prevent production impact, the lower-environment integration does not meet isolation requirements; change the design or manage an exception rather than masking it with secret names.

### 12.2. Multiple environments sharing infrastructure

A cluster or provider may be shared, provided separate principals, policies, accounts, and logical resources exist with appropriate evidence. At the same time, examine who holds admin privileges over the shared infrastructure and the impact if that boundary is crossed. Separating secrets does not replace workload isolation or data authorization.

### 12.3. Testing needs near-production data

Use synthetic data or datasets processed via an authoritative workflow, together with test-environment credentials and keys. Realistic data does not require using the same credentials. If testing on real production data is unavoidable, that activity must belong to the production domain and be authorized commensurate with the data's risk.

A good specification for environment-specific secrets connects four elements: authoritative identity, issued secret/capability, accepting resource, and permission lifecycle. When one element changes, the system must re-verify the binding and retain evidence; having multiple config files or secret names is merely input organization.
