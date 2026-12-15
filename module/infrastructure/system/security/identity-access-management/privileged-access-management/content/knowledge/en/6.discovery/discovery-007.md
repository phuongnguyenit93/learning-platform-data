# Shared Credential Discovery

In the **Discovery** chapter of Privileged Access Management (PAM), shared credential discovery is the process of identifying where multiple people, workloads, or resources depend on the same authentication credential, the same identity, or copies sharing the same secret value. These three cases are related, yet require different evidence and remediation.

Discovery results help assess blast radius when a credential is exposed, accountability gaps, and dependencies that must be known before rotation. They provide input for privilege inventorying, least privilege, transitioning to JIT/JEA, vault management, and incident investigation. Discovery does not by itself mean rotating secrets, locking accounts, or attempting logins with discovered credentials.

## 1. Learning Outcomes

After this lesson, learners can:

- Distinguish account sharing, credential sharing, and secret-value reuse.
- Select appropriate evidence sources without turning the inventory store into a secret repository.
- Build relationships among credentials, identities, human/workload consumers, and target resources.
- Classify conclusions by confidence, observation time, and uninventoried gaps.
- Prioritize risk based on privileges, environment, consumer count, and traceability.
- Prepare follow-up governance plans accounting for dependencies and actual revocation capability.

## 2. Clarifying What Is Being Shared

Credentials can include passwords, API keys, tokens, or private keys along with information needed to authenticate. Usernames, secret names, public certificates, and vault object IDs are not secrets in themselves, yet help correlate evidence of how credentials are used.

| Case | Example | Appropriate conclusion |
|---|---|---|
| Shared account | Multiple engineers operate under identity `ops-admin` | Target identity does not distinguish individuals; additional evidence needed for attribution |
| Shared managed credential | Two workloads reference the same vault object, version, and secret field | Verified shared dependency at the reference level |
| Secret value reuse | Two different accounts set to the same password | Lateral exposure risk across accounts, requiring authorized value evidence |
| Shared identity with separate credentials | Each session receives a distinct token for the same service principal | Shared identity present; reuse of the same token not proven |
| Shared public key | Multiple targets trust the same public key | Shared trust relationship present; private key copying across targets not proven |
| Matching names | Multiple hosts have account `local-maint` | Same identity or same password not proven |

A shared account may sit behind a PAM broker with per-user access control and full session recording. That control improves governance and traceability, yet the target identity remains shared. Reports should accurately reflect both sharing characteristics and control strength, rather than assuming vaulted credentials carry zero risk.

Conversely, multiple workloads reading one secret may be an organization-approved design. Observing that relationship alone is insufficient to conclude compromise or policy violation. Cross-check against policy, privilege scope, and accountable owners.

## 3. Why Discover Before Handling Credentials?

### 3.1. Blast Radius Upon Exposure

If a credential accesses multiple hosts or services, exposure in one location can enable access to others. Impact also depends on whether targets accept that credential, granted permissions, and access conditions. Do not merely count copies while ignoring effective privileges.

Sharing between development and production warrants special scrutiny: a less strictly controlled environment can expose secrets used in a sensitive environment. However, identical secret names across two environments do not prove identical secret values.

### 3.2. Accountability Challenges

Target logs recording `ops-admin` do not reveal which engineer acted. They must correlate with individual authentication, elevation requests, credential checkouts, or broker sessions. If users retrieve secret values and can use them outside the broker, checkout logs alone do not prove all actions are controlled.

### 3.3. Unplanned Rotation Causes Disruption

Rotating a secret with three consumers while knowing only two will break authentication for the third. Therefore, discovery must identify dependencies, accountable owners, and data freshness before scheduling rotation.

Absence of recent access does not prove a secret is no longer needed. A task may run only at month-end or only during incident recovery. Missing logs also differ from zero usage.

## 4. Setting Scope and Collecting From Appropriate Sources

Define management domains, environments, credential types, resources, and consumers inside the inventory run. This list forms the denominator for measuring coverage, including unqueryable items.

| Source | Collectible evidence | Limits to document |
|---|---|---|
| Vault metadata | Object IDs, versions, credential fields, access permissions, owners, issuance history | Read permission does not prove read; retrieval does not prove successful use |
| Authorized deployment configs | Which secret, environment, and target a consumer references | Config may be stale or differ from running state |
| Workload management platforms | Workload identity, deployments, attached credential sources | Does not necessarily see all copies or out-of-platform usage |
| PAM broker/sessions | Authenticated user, request/grant, target identity, timestamps, and sessions | Must check for direct access paths bypassing the broker |
| Target authentication logs | Identity, time, outcome, session or credential ID if supported | Many systems do not record which credential value authenticated |
| Asset and identity catalogs | Owners, privileges, environment, lifecycle | Must check freshness and reconcile with actual state |
| Organization-approved secret scanners | Locations or types of secrets that may exist | Findings do not always prove validity or identical copies |

Prefer reference metadata sufficient for the goal. If secret-scanning tools must be used, define collection scope and redaction rules by design. Never place secret values in tickets, inventory tables, collector logs, or report examples.

Collector identities need only read permissions sufficient for authorized sources. Do not use newly discovered privileged credentials to expand scans onto other resources. Finding a secret does not grant authority to use it.

## 5. Collecting Relationships Instead of a Flat Secret List

A useful model distinguishes at least five object types:

```text
Consuming person/workload
        ↓ permitted to fetch or issued
Credential / version / secret field
        ↓ authenticates as
Target system identity
        ↓ receives privileges on
Resource and operation set
```

Each relationship should carry evidence type, source, timestamp, and verification state. For example:

- `CAN_READ`: has permission to read secret, does not prove read.
- `CONFIGURED_REFERENCE`: configuration currently references credential.
- `RETRIEVED`: issuance or read event observed.
- `PRESENTED_TO_TARGET`: evidence the credential was presented to target if logging supports it.
- `AUTHENTICATED_AS`: successful authentication event as target identity.

Never automatically turn `CAN_READ` into `USED`. Nor should `RETRIEVED` be linked to a login solely due to close timestamps without reliable identifiers or context.

### 5.1. Identifiers Must Include Source and Version

Reference keys may need:

```text
credential_authority + object_id + version_id + secret_field
```

Two vaults with matching paths do not necessarily hold the same credential. One vault object can contain multiple fields such as username, password, and private key; referencing the same object across different fields does not prove sharing the same secret value.

Aliases like `current` or `latest` must be resolved at observation time. If consumer A pulled version 17 while consumer B still holds version 16, both referencing the `current` alias does not prove both use the same version. Separate desired configuration, issuance events, and deployed state.

### 5.2. Never Merge Identities by Name Alone

`svc-backup` across two tenants or two hosts can be two distinct accounts. Similarly, a workload with multiple replicas can represent multiple instances of one logical consumer or separately governed consumers.

Reports should state the counting unit: people, accounts, logical workloads, instances, credentials, or versions. Grouping replicas for statistics must not obscure instances still running an older version.

## 6. Evidence Levels and Conclusion Confidence

Label findings by what was proven rather than applying a blanket "shared credential" label to every signal.

| Conclusion level | Example evidence | Overreach to avoid |
|---|---|---|
| Verified shared identity | Multiple separately authenticated users have sessions reliably linked to the same target account | Does not prove they hold the same secret copy |
| Verified shared reference | Two consumers configured with identical authority, object, resolved version, and field | Does not prove all consumers ran or succeeded using the secret |
| Verified shared credential in use | System provides credential ID/version and usage logs reliably link multiple consumers | Do not apply to other unobserved targets |
| Evidence of value reuse | Protected comparison results from an authorized mechanism suited to the secret type | Do not treat identical hashes or masked strings as proof |
| Suspected | Similar names, paths, history, or deployment patterns | Do not mark confirmed or execute disruptive automated actions |
| Unverified | Source lacked read permission, errored, or data is stale | Do not conclude no sharing exists |

Conclusions must carry a time scope. Two consumers using version 16 last month do not prove they still share that version after identity separation.

### 6.1. When Is Metadata Sufficient?

If two verified configurations point to the exact same field of the same credential version in the same vault, you can conclude shared-reference dependency without reading secret values. This is typically enough to list dependencies requiring handling during rotation.

However, two distinct objects can hold identical values. Reference-only inventorying will miss some value reuse. Reports must state that limitation rather than claiming zero duplicate secret values exist.

### 6.2. Comparing Secret Values Requires a Dedicated Controlled Mechanism

Do not hash passwords with an ordinary fast hash and export results to a discovery store as if risk were eliminated. Passwords can be guessable; exposed hashes become targets for offline guessing.

If requirements call for detecting duplicate values, prefer mechanisms supported by the credential management system to compare inside a trusted boundary and return only needed conclusions. A design may use protected keyed comparison tokens, while controlling query permissions, keys, comparison scope, rate limits, and retention.

Even keyed comparison tags should not be treated as public data. Key exposure or an arbitrary value-testing oracle weakens the mechanism. Cross-domain comparison also requires clear privacy and governance decisions.

Password hashes extracted from authentication systems using different algorithms, salts, or parameters cannot be simply compared to determine whether passwords match. This discovery lesson does not require extracting hashes or decrypting secrets to build a comparison store.

### 6.3. Public Keys, Private Keys, and Certificates

For public keys, fingerprints computed over canonical public representations help identify identical public keys. For certificates, full-certificate fingerprints and public-key fingerprints answer different questions; two distinct certificates can share the same public key.

The same public key appearing in trusted configs of multiple hosts can indicate the same private-key holder can reach multiple hosts. That does not prove the private key was copied onto target hosts. Distinguish **where a key is accepted** from **where the secret key is stored**.

Do not collect private keys to compute fingerprints in ordinary discovery stores. Use key-management metadata or appropriate public identifiers whenever sufficient.

## 7. Reference Discovery Workflow

### Step 1: Lock Scope and Conclusion Definitions

Define which sharing types to detect: shared target accounts, shared credential references, or secret-value reuse. Specify which sources prove each type and what cannot be verified in this run.

### Step 2: Collect Metadata and Link Consumers

Gather credential IDs, versions, fields, issuance permissions, and consumers from authorized sources. Resolve aliases per observation time. Record error states, unqueryable consumers, and stale records.

### Step 3: Link Target Identities and Resources

Identify which target account, where, and with what privileges a credential authenticates. A credential sharing a name in the vault that is no longer accepted at the target must be classified differently from an active credential. Do not attempt logins to compensate for missing evidence.

### Step 4: Group by Exact Evidence Type

Group by verified reference, target identity, or authorized comparison results. Never mix these groups into one "same secret value" bucket. Retain relationship edges to explain why objects are linked.

### Step 5: Confirm Purpose and Dependencies

Check owners, issuance flows, job frequencies, and reasons for sharing. For service accounts, identify where credentials are loaded, caches, scheduled jobs, and update mechanisms. If a consumer went uninventoried, retain it as a gap to resolve.

### Step 6: Assess Risk and Hand Off Work

Produce findings with scope, evidence, confidence, impact, and recommendations. Hand off to credential governance or incident response workflows as appropriate; never rotate secrets or remove permissions during discovery.

The reference-grouping logic below is **pseudocode** and does not access or process secret values:

```text
for observation in authorized_observations:
    if observation.is_stale or observation.reference_is_unresolved:
        record_visibility_gap(observation)
        continue

    key = (
        observation.credential_authority,
        observation.object_id,
        observation.resolved_version_id,
        observation.secret_field
    )

    add_evidence_edge(key, observation.consumer_id,
                      observation.evidence_type,
                      observation.observed_at)

for credential_reference in grouped_references:
    consumers = distinct_consumers_with_verified_configuration(
        credential_reference
    )
    if count(consumers) > 1:
        report_shared_reference(
            credential_reference,
            consumers,
            limitation = 'does not prove successful use or all value reuse'
        )
```

## 8. Example: Three Workloads Referencing One Service Password

Suppose identity `svc-orders-db` holds privileges on the production database. Two orders workloads and one shared runner in development are configured to reference version 17 of the same password field in the vault.

The following record is **YAML illustrating a finding model**, not a product configuration:

```yaml
finding_id: SHARED-007
finding_type: shared_credential_reference
credential_reference:
  authority: vault-prod-acme
  object_id: cred-073
  resolved_version_id: '17'
  secret_field: db_password
target_identity:
  authority: database-prod-acme
  principal_id: svc-orders-db
consumers:
  - id: workload-orders-api
    environment: production
    evidence: verified_runtime_configuration
  - id: workload-orders-batch
    environment: production
    evidence: verified_runtime_configuration
  - id: runner-dev-shared
    environment: development
    evidence: verified_runtime_configuration
observed_at: '2026-11-26T10:00:00+07:00'
secret_value_collected: false
conclusion: confirmed_reference_sharing
successful_use_by_all_consumers: unverified
owner_confirmation: pending
limitations:
  - credential_copies_outside_managed_sources_not_fully_visible
  - authentication_logs_do_not_expose_credential_version
```

You can conclude three consumers observed sharing the credential reference. Prioritize verification because a development consumer involves a production identity's credential. You cannot yet conclude the runner logged in successfully or the credential was stolen.

Suppose the vault also logged an engineer reading version 17. That event adds evidence the credential was issued to that person. It does not prove they kept a long-term copy, nor does it by itself prove every login as `svc-orders-db` was performed by them.

### Questions to Resolve Next

1. Does the development runner truly need this access or is it leftover configuration?
2. Are vault issuance rights and target login permissions restricted by consumer?
3. Can identities be separated across API, batch, and human administration?
4. Which consumers hold copies or caches of version 17?
5. Are there infrequent jobs absent from the observation window?
6. If rotating the credential, how are updates, verification, and old-credential revocation handled?

These questions feed into identity separation and controlled rotation. Do not resolve them by deleting runner permissions or immediately rotating passwords inside a discovery-only task.

## 9. Risk Assessment and Avoiding Wrong Conclusions

| Factor | Priority signals | Additional evidence |
|---|---|---|
| Identity privileges | System administration, reading other secrets, or editing permissions | Effective privileges and target resources |
| Environment boundaries | Sharing between production and less-controlled environments | References, issuance, access rights, and actual config |
| Number of secret recipients | Multiple humans or workloads, unclear owner | Vault permissions, issuance history, and originating identities |
| Accountability | Shared account only, missing links to individual sessions | Broker logs, grants, auth logs, and non-PAM access paths |
| Revocability | Long-lived secrets, unmanaged copies, unknown consumers | Active versions, caches, derived tokens/sessions |
| Data reliability | Stale data or missing key sources | Collection times, error states, and remediation plan |

### Signals Insufficient to Confirm Shared Secret Values

- Two records both displaying `********`: this may simply be a fixed masking string.
- Two accounts sharing names or naming patterns.
- Two secrets sharing descriptions, owners, or creation dates.
- Multiple logins from one IP: may pass through NAT, proxy, or broker.
- One account appearing from multiple addresses: may be legitimate multiple instances.
- Two tokens sharing a `subject`: they can be distinct credentials with separate sessions and lifetimes.
- Secret with broad read permissions: that is reachability, not proof everyone fetched the secret.

Timestamp and IP correlation can aid investigation yet should not be presented as direct proof of credential values. Keep conclusions strictly aligned with evidence.

## 10. From Discovery to PAM Governance

Remediation options depend on the case: separating identities per human/workload, issuing short-lived credentials, narrowing actions and resources, using brokers, restricting secret export, or rotating shared credentials. Decisions must account for target system capabilities and inventoried dependencies.

### 10.1. For Human Admin Accounts

Prefer individual authentication and task-scoped privileges. Where a shared target identity must still be used, bind every use to an individual, request, duration, and session while controlling direct access paths. JIT/JEA only carries practical meaning when grants are scoped properly and remaining standing privileges are evaluated.

### 10.2. For Service Accounts and Workloads

Separate identities whenever privileges, lifecycles, or consumer accountability must be isolated. Do not share an administrative secret with humans merely because a workload uses it. Where supported, use workload identities or dynamically issued credentials with appropriate scopes.

Understand how workloads reload credentials. Some systems read once at startup; others use caches or long-lived connections. Updating a vault value does not guarantee every instance switched to the new version.

### 10.3. For Rotation Plans

Before executing authorized changes, confirm the consumer list, owners, new-version distribution method, verification criteria, and error handling. If the system supports an overlap period, enforce clear deadlines and track them so old versions do not persist indefinitely.

Changing a password or revoking an API key does not inherently invalidate all previously created tokens or sessions. Verify target mechanisms and address remaining active grants. If credential compromise is suspected, follow incident response workflows to decide speed, revocation scope, and evidence preservation.

Closing a finding requires more than writing "secret rotated." Prove the objective was met: consumers were separated or controlled as designed, old credentials were handled, remaining privileges are appropriate, and unobserved scopes are explicitly noted.

## 11. Evidence, Coverage, and Metrics

A finding needs at least:

- Finding identifier and the proven sharing type.
- Authorized credential reference or identifier, without secret values.
- Target identity, resources, privileges, and related consumers.
- Relationship type, source, observation time, and evidence linking method.
- Owner, confidence level, limitations, and collection gaps.
- Risk, follow-up actions, and post-change verification criteria.

This relationship data can expose sensitive access paths. Restrict viewers/editors, protect integrity, and enforce appropriate retention. If tool output accidentally captures a secret, handle it via proper incident procedures rather than copying it into reports as illustration.

### Metrics Requiring Clear Denominators

```text
Consumer coverage =
    consumers in scope with sufficiently fresh reference data
    / total consumers in scope

Target-linking completeness =
    credential references with verified identity and resource mapping
    / total credential references needing verification in scope
```

For example, with six consumers in scope and fresh data collected for only five, coverage is `5/6`. Do not exclude errored consumers from the denominator. If discovery finds three consumers sharing a reference, that is the observed count; it does not prove a fourth consumer does not exist in unobserved areas.

You can track counts of shared identities, shared reference groups, confirmed value-reuse credentials, and unowned findings. Keep these metrics separate rather than counting them as one evidence type or double-counting one finding across multiple edges.

A drop in shared groups after a failed collection run does not prove risk decreased. Trend evaluation must accompany coverage, freshness, and method changes.

## 12. Exercise and Acceptance Testing

### Scenario

Two production workloads reference the same password version. A development runner references an alias of that object, yet which version it received is unverified. Two local admin accounts on two hosts share the same name. Database logs record only username and source address, not credential ID.

### Practice Tasks

1. Diagram the objects and relationships, distinguishing configuration, issuance, and successful authentication.
2. Indicate what suffices to conclude reference sharing and what remains unverified.
3. Explain why two same-named local accounts do not prove identical passwords.
4. List the minimum metadata needed to evaluate the runner without reading secrets.
5. Propose steps required before scheduling rotation for the two production workloads.
6. Write a secret-free finding with clear confidence and observation limits.

### Reference Solution Approach

The two production workloads have evidence of sharing the same verified version reference. The runner requires resolving the alias and checking deployment or issuance data before grouping into the same-version bucket. Username and IP logs support activity analysis but cannot determine which password value was used. The two local accounts must retain separate identifiers; password reuse remains unproven.

Before rotation, confirm owners, infrequent consumers, credential loading behavior, related tokens/sessions, and revocation mechanisms. This gathering forms the basis for a separately managed change, rather than executing changes inside discovery.

### Acceptance Matrix

Use synthetic data or authorized lab environments; never place real credentials into test datasets.

| Test case | Expected result |
|---|---|
| Two consumers with verified identical authority, object, version, and field | Shared reference detected; successful usage not assumed |
| Same path across different vaults or tenants | Not auto-merged as the same credential |
| Same object but different secret fields | References kept distinct; evaluated by managed field content |
| Same alias but consumer version unknown | Version marked unverified; not merged with certainty |
| Two same-named accounts on two hosts | Neither same identity nor same password inferred |
| Outputs at two places both show masked strings | Not treated as proof of equal values |
| Two different tokens for the same subject | Classified as shared identity if applicable; same token not concluded |
| Same public key trusted across multiple targets | Distinguishes where key is accepted from where private key is stored |
| Multiple individual broker sessions using one target account | Records shared target identity and preserves individual–session link |
| Collection source errored or data stale | Gap retained; clean no-sharing conclusion not returned |
| After remediation, old credential still has active sessions | Revocation goal not yet marked complete |
| Inspecting reports and collector logs | Zero passwords, tokens, private keys, or secret contents |

A useful discovery result states clearly what is shared, which humans or workloads are involved, on which resources, and based on which evidence type. Unverified items must turn into concrete work items to reduce risk and prepare safe credential governance.
