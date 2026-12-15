# Data tokenization

## 1. What security requirements does data tokenization address?

Data tokenization is replacing a protected data value with a representative value, called a token, so authorized components can still perform their work without routinely touching the original data.

For example, an order management system can store a representative code for a phone number. A reporting system needs only that code to count returning customers. Only the delivery service needs to recover the phone number, within an authorized business operation.

The security goal is not simply “making data look different.” The goal is to reduce the number of places exposed to original data, limit recovery or inference of the data, and control how tokens are used.

Within security requirements design, it must answer:

- Which data fields must be replaced, on which inbound and outbound paths?
- Which components may see original data, and which may hold only tokens?
- Does the token allow linking records of the same person? Within what scope?
- Who is allowed to convert tokens back to original data, and for what purpose?
- If the mapping vault or key is lost, what capability loss does the system accept?
- What tests and evidence prove original data does not enter prohibited locations?

The term tokenization can apply to different mechanisms. For instance, a data protection platform might refer to both reversible cryptographic transformations and one-way HMAC as token-generation methods. Therefore, requirements must state recoverability and linkability explicitly rather than inferring them from feature names. [Google Cloud Pseudonymization documentation](https://docs.cloud.google.com/sensitive-data-protection/docs/pseudonymization).

**Data tokens in this lesson are not access tokens or refresh tokens used for authentication.** Nevertheless, if an API lets a token holder perform actions without additional permission checks, a data token can become a de facto authorization credential. The design must identify that case.

## 2. Distinguish from similar data protection approaches

| Mechanism | What it does | Limits to express in requirements |
| --- | --- | --- |
| Vault-based tokenization | Replaces data with a representative code; vault stores mapping for lookup | Vault and lookup path become highly sensitive assets |
| Reversible cryptographic transform | Produces a substitute value recoverable with appropriate key and context | Key custody and recovery-service permissions determine protection level |
| Unkeyed hashing | Computes hash value from input | With predictable input domains, candidates can be tested and compared |
| HMAC as substitute identifier | Uses a secret key to produce matchable values per design | No decryption operation; compromised key or token-compute API still aids candidate probing |
| Display masking | Hides part or all of a value in the UI | Full data may still reside in APIs, HTML, logs, or databases |
| Encryption at rest | Protects stored content with a key | Applications authorized to decrypt can still read and propagate original data |
| Anonymization | Aims to limit identifiability within a specific assessed context | Must not conclude data is anonymous just because a field was replaced by a token |

Mechanisms can be combined. A mapping vault may still require encryption at rest; UIs validly receiving original data may still require masking. Each mechanism must tie to a specific risk and verification condition.

### Tokenization does not automatically remove identifiability

A table holding only customer tokens, transaction timestamps, locations, and rare behaviors can still enable linking with other information.

If the same token appears stably across multiple systems, someone holding those datasets can join records without knowing real names. This can be a necessary feature for reporting while simultaneously being a risk to constrain.

Requirements should state what auxiliary data remains, who can combine it, and which re-identification reduction goals need evaluation. Do not use “tokenized so safe to share publicly” as an acceptance criterion.

## 3. Start from data flows and threat model

Suppose a platform has three functional groups:

1. Profile service ingests customer contact information.
2. Order system stores relationships between orders and customers.
3. Delivery service needs contact info at delivery time.

Analytics only needs returning-customer counts, not phone numbers. Support staff may view info only within assigned support cases.

### 3.1. Assets and trust boundaries

List at least these assets:

- Original data and any temporary copies.
- Tokens, token namespaces, and accompanying metadata.
- Mapping vault, search indexes, and backups.
- Cryptographic keys if the mechanism uses keys.
- Service identities, access policies, and operational permissions.
- Events, logs, traces, error queues, export files, and recovery data.

A conceptual diagram for a vault-backed model:

~~~mermaid
flowchart LR
    A["Authorized data source"] --> B["Ingestion and tokenization boundary"]
    B --> C["Protected mapping vault"]
    B --> D["Business data containing tokens only"]
    D --> E["Reporting within authorized scope"]
    F["Business service needing original data"] --> G["Verify identity, permissions, and purpose"]
    G --> C
    C --> F
~~~

Arrows depict the designed flow; they do not prove security controls exist. The path from business service to vault must be protected and verified like a sensitive API.

### 3.2. From threats to required outcomes

| Threat | Impact | Outcome requirements must target |
| --- | --- | --- |
| Reporting database copy is stolen | Original data leaked or profiles linked unexpectedly | Contains no forbidden original fields; token linkage scope is bounded |
| Order service is compromised | Attacker invokes bulk data recovery | That identity lacks detokenize permission; order read rights do not imply original-data read rights |
| User alters tenant in request | Looks up tokens from another organization | Server checks tenant from trusted context |
| Caller with tokenize permission submits many candidates | Builds lookup table of phone numbers to tokens | Restrict purpose, scope, rate, and permitted outputs |
| Original data appears in traces or error queues | Bypasses tokenization boundary | Protect error paths, retries, and operations too |
| Two distinct values receive the same code | Misattaches data between subjects | Collision detection and mapping preservation per contract |
| Old backup is restored | Deactivated tokens or deleted mappings work again | Reconcile lifecycle state before reopening service |
| Tokenization service unavailable | Fallback writes original data into forbidden table | Reject or buffer in approved zone; never silently downgrade protection |

For each risk, specify the enforcement point, owner, and evidence. A requirement stating only “use tokenization” does not show which risk is actually mitigated.

## 4. Choose token properties before choosing a product

### 4.1. Recoverability

**Recoverable tokens:** the system has a valid path to retrieve original data via a mapping vault or appropriate cryptography. Requirements must cover both permission to call that path and direct access to underlying data or keys.

**One-way tokens:** the design provides no reverse operation returning original data. However, if a source table still holds tokens alongside original values or an API allows probing inputs, linkage to identity may remain. A “one-way” transform is not a guarantee that the entire system prevents identification.

Before requiring irreversibility, confirm whether the business still needs to send notices, deliver orders, support users, or correct data. Do not call a design one-way if it still maintains a regularly queried reverse lookup table.

### 4.2. Stability and linkability

The same input can be designed to:

- Produce the same token within one dataset and purpose.
- Produce different tokens across tenants or purposes.
- Receive a new token on every occurrence.

Do not assume random tokens are always unstable. A service can generate a random code on first encounter and reuse that mapping when the same value recurs.

Conversely, a deterministic transform can yield different codes when context or keys change. “Deterministic” must be described alongside its domain of applicability.

Example contract for reporting:

~~~text
Within the same tenant and same purpose analytics_customer:
    same normalized value -> same active token

Between two purposes analytics_customer and delivery_contact:
    do not share token mappings

Between two tenants:
    no cross-tenant token-joining or mapping-lookup API for normal callers
~~~

These conditions must be enforced by appropriate mechanisms. Adding a tenant name column while still sharing a global token does not stop someone holding two datasets from joining them.

### 4.3. Token format and space

Tokens must fit the schemas, lengths, and characters handled by the system. Yet preserving original format can shrink the value space or retain linkable traits.

Requirements must distinguish:

- Needing exact length for legacy compatibility.
- Needing a routing prefix preserved.
- Needing part of the data kept for operator recognition.
- Needing only an opaque representative code that discloses no data.

Every retained portion is potentially leaked info. If keeping phone-number suffixes, specify who sees them, why, and combination risks with other data.

A token shaped like real data can also be misread by downstream systems. Define type-distinction rules and prevent sending tokens into contact channels as if they were real phone numbers.

## 5. Two architectural models and their obligations

### 5.1. Random tokens with a mapping vault

A conceptual model:

~~~text
(namespace, token)
    -> protected original data
    -> tenant, purpose, data type
    -> status and version
    -> required lifecycle metadata
~~~

The service generates codes from an appropriate random source, checks uniqueness constraints, and stores mappings. If policy requires stable tokens, it must also recognize existing values in the right namespace without exposing extra data via indexes.

Key requirements:

- Do not use predictable sequence numbers if requirements rely on token unpredictability.
- Size the token space for issuance volume, lifetime, and collision risk.
- Enforce uniqueness constraints and handle collisions before returning success.
- Return a token only after the required mapping is durably persisted.
- Never let a store write failure leave a token returned to the caller yet unresolvable under the contract.
- Protect every index that could link original values to tokens.
- Restrict access to the vault, copies, and export paths.

Unpredictability does not replace authorization. A random token leaked in an export file can still be used to request data if the API only checks token existence.

With stability requirements, two concurrent requests for the same input must produce consistent results within the defined scope. With single-use token-creation requirements, the system must not merge distinct requests just because original values match. Retry policies must distinguish retrying a failed operation from a new business operation.

### 5.2. Cryptographically generated tokens

Designs can derive representative values from data, keys, and context instead of storing per-value mappings.

Requirements must specify:

- Whether the transform is reversible or one-way.
- Domain separation across tenants, data fields, and purposes.
- Which components hold keys vs. which only invoke a controlled operation.
- Version and context metadata needed to handle tokens later.
- Behavior when keys are lost, deactivated, compromised, or rotated.
- Behavior on tampered, mis-contextualized, or malformed tokens.

Lacking a per-value mapping table does not mean the system is stateless or needs no access control. Key stores, policies, source data, and backups can still determine re-identification capability.

Do not stitch transforms together or invent custom algorithms just to match legacy schemas. When format constraints conflict with protection goals, requirements must clarify priorities and evaluate residual risk.

### 5.3. Do not pick a mechanism before locking required properties

| Business need | Property to specify | Aspects to examine |
| --- | --- | --- |
| Count returning customers | Stable token in reporting domain | Cross-domain linkage, versioning, auxiliary data |
| Deliver orders | Controlled recovery | Permissions by order, tenant, business status, purpose |
| Export to external recipient | Recipient-scoped token | Whether recipient has external sources to link identities |
| Keep legacy schema | Specific format constraints | Token space, real-vs-token distinction, integrity |
| Never recover original data | No reverse path in design | Source copies, join tables, candidate probing |
| Revoke individual tokens | Status and effective lifetime | Whether tokens can be decrypted offline or remain cached |

If every consumer holds keys to reverse tokens offline, requiring single-token revocation within 60 seconds needs extra mechanisms and enforcement boundaries. Updating status at a central API does not prove those consumers stopped recovering values.

## 6. Specify data domains and normalization rules

Accurate tokenization must preserve data semantics. Two spellings might mean the same info, or two different pieces of info.

For example, stripping separators may be valid for one code type and wrong for another. Never assume all strings can be lowercased, trimmed of spaces, or stripped of leading zeros.

Normalization requirements must state:

1. Input type and encoding.
2. Forms accepted, rejected, or converted.
3. Rules defining equivalence of two values.
4. Handling of missing data, null, empty strings, and invalid values.
5. Rule versioning and migration when rules change.

Merely adding a `policy_version` field without pinning rule selection and enforcement is insufficient. Two services using different normalization versions can create false linkages or corrupt report consistency.

### Uniqueness does not equal a person's identity

The same phone number can be shared by multiple people or reassigned over time. A token for that value does not become a permanent identifier of one human being.

If the business wants to link by customer, define the customer entity and the lifecycle of its relationship to contact data. Do not use one field's token to conclude “two profiles are the same person” without business basis.

### Search indexes are also part of the design

If lookup by original data is needed, the system may have an index or matching service. That path can reveal whether a value exists or link back to tokens.

Do not call that index “technical data” to exclude it from protection scope. Apply authorization, domain separation, and abuse limits just as for other re-identifying paths.

## 7. Authorizing tokenization, detokenization, and token use

### 7.1. Separate permissions by action

Reading records with tokens, creating tokens, and recovering original data are three distinct permissions.

| Actor | Permission needed in example | Permission not automatically inferred |
| --- | --- | --- |
| Order service | Store tokens tied to orders | Read original data for all customers |
| Reporting system | Read tokens in granted report sets | Call detokenize or access vault |
| Delivery service | Recover info for orders eligible for processing | Arbitrary token lookup or full-vault export |
| Support staff | View info per assigned cases | Bulk recovery via personal accounts |
| Operations staff | Manage service health per role | Read all original data just from log access |
| Data governance job | Migrate versions or run approved lifecycle tasks | Use admin privileges as routine data-read path |

In multi-tenant systems, the tenant used for permission checks must come from verified identity and relationships. A caller-supplied `tenant_id` is request data, not proof of ownership.

### 7.2. Purpose is a condition that must be verified

An API having a `purpose` field does not mean purpose is enforced. Callers can send a valid value without a corresponding business operation.

For delivery-info recovery requests, verify:

- Calling identity belongs to an authorized service.
- Order sits within the tenant and scope assigned to that service.
- Token is bound to the authorized business object.
- Order state permits that operation.
- Returned fields stay within the minimal set needed.

Attaching `purpose` to a token or request has value only when the server enforces a trustworthy policy on it.

### 7.3. Tokens do not replace resource-level authorization

A request knowing a customer's token must still pass authorization for that customer, order, or operation.

Test taking a token from resource A and attaching it to resource B. A token can be syntactically valid and present in the vault yet still disallowed in context B.

For bulk recovery tasks, define a dedicated contract covering actor, scope, outputs, expiration, and auditing. Do not create bulk capability merely by looping a single-item API with unrestricted permissions.

## 8. Preventing probing, linkage, and abuse

### 8.1. Never use plain hashing to hide predictable inputs

A set of phone numbers or structured codes can be far smaller than a hash function's output space. Anyone holding hashes can generate candidate inputs and match them.

Adding a fixed public value does not stop such probing. If using HMAC, keeping the key secret and controlling where HMAC may be computed are part of the protection goal.

Even when the key is not leaked, an API letting callers submit arbitrary candidates and receive stable tokens becomes a lookup-table builder. Requirements cannot stop at the algorithm.

### 8.2. Explicitly define attacker capabilities

Distinguish at least these scenarios:

- Holding only a tokenized dataset file.
- Holding multiple files sharing the same namespace.
- Knowing part of the mapping beforehand.
- Having permission to call tokenize but not detokenize.
- Having permission to call detokenize for a restricted scope.
- Having read access to the vault or use of keys.

A design preventing inversion of an exposed token does not automatically protect against full vault theft.

### 8.3. Tie controls to specific attack paths

Requirements can include rate limits by identity and tenant, recovery volume quotas, anomaly alerts, and blocking paths lacking business need.

Do not treat rate limits as proof data cannot be probed. A long-lived actor or multiple identities can accumulate results. Combine scope, purpose, and output limits.

Error messages should also not distinguish someone else's token from a nonexistent token. Public error contracts must avoid disclosing out-of-scope info; protected audits still need enough reason detail for investigation.

### 8.4. Guard against tampering and context mismatch

Recipients must detect or reject forged tokens, wrong-namespace tokens, deactivated tokens, and tokens used for the wrong data type.

Valid syntax is not enough for acceptance. With mapping vaults, verify the record and context. With cryptographic schemes, ensure integrity and context binding; do not assume every format-preserving transform provides those properties.

## 9. Where is original data allowed to exist?

### 9.1. Tokenize at defined boundaries

If the goal is that the order service holds no original contact data, data must be transformed before writing to stores or events emitted by that service.

Check easily overlooked places too:

- Access logs containing query strings or request bodies.
- Traces, performance monitors, and error messages.
- Retry queues, dead-letter queues, and temporary import files.
- Caches, search indexes, and read replicas.
- CSV exports, debug files, support tools, and test data.
- Change-data-capture streams, events, and backups.

Avoid writing “no plaintext anywhere” if the system must ingest and use original data. State which zones may process it, with what retention and access permissions.

### 9.2. Error paths must not silently downgrade protection

When the tokenization service returns no result, never fall back to storing the original value in a field restricted to tokens.

Options include rejecting the operation, holding the task, or buffering data in a separately approved zone. If using a buffer, specify encryption, accessor identities, expiration, overflow handling, and cleanup after success.

An encrypted queue that every business service can decrypt does not satisfy separation of duties.

### 9.3. Audits must aid investigation without becoming a second vault

An audit event can store:

- Request ID and internal investigation reference ID.
- Actor, tenant, and action type.
- Policy version, decision, and reason code.
- Verified business purpose.
- Timestamp, data scope, and volume.

Do not log original-data and token pairs in standard logs. Stable tokens can also aid data joining, so logs containing tokens still need access and retention policies.

If auditing is mandatory before returning original data, define behavior when durable audit logging fails. Never return data first and assume evidence can be appended later.

## 10. Lifecycle of tokens, keys, and original data

### 10.1. Creation, use, and deactivation

Conceptual lifecycle for vault-backed tokens:

~~~text
Create durable mapping
    -> permit usage per policy
    -> disable recovery or usage
    -> handle retention and deletion per policy
~~~

“Deactivation” can be an access state rather than physical data deletion. Requirements must distinguish:

- Stopping recovery of original data.
- Stopping token participation in a business flow.
- Deleting mappings in the primary vault.
- Handling copies, queues, logs, and backups.
- Stopping record linkage via tokens.

A token blocked at the detokenize API can still appear in reports or help join already-published files. If the goal is stopping linkability, design token rotation or dataset handling accordingly.

Never reassign an old token to different original data while records or consumers can still reference the old token. Otherwise an old order could point to another person's info.

### 10.2. Changing original data

When a customer updates contact info, define what the token represents:

- A specific value at creation time.
- The current attribute of a profile.
- A versioned business relationship.

If the token represents an immutable value, changing a phone number typically requires a mapping or token matching the new value. If it represents a current attribute, updating it makes old tokens return new info; that behavior must match business and historical needs.

Never silently update a mapping treated as immutable. Requirements must clarify whether historical orders use info from placement time or latest permitted info.

### 10.3. Key rotation and version migration

Rotating a wrapping key protecting a vault does not necessarily change tokens. Changing the key of a deterministic transform can change outputs. Therefore, “rotated” alone does not specify what happens to old tokens.

Version migration plans must state:

- Which tokens remain accepted.
- Which data must be migrated and completion evidence.
- Whether a dual-version read period exists.
- How cross-system references are preserved or updated.
- When old keys can be retired without breaking retained business data.
- How rollback paths still respect deactivation and deletion states.

Do not assume key rotation makes previously leaked data secret again.

### 10.4. Deletion and backup recovery

Deleting a mapping from the live vault does not remove copies in backups. If policy permits backups to persist longer, define protection rules, retention limits, and reapplication of deletions upon restore.

If using key destruction to render data unreadable, identify all key copies, decrypted data copies, and shared-key data scope. Never destroy a shared key while describing impact only for a single profile.

Deletion requirements must also address token-recreation paths. A deleted mapping can be recreated from unprocessed sources if ingestion pipelines still run.

### 10.5. Handling token exposure or vault compromise

Response depends on which asset was exposed:

| Incident | Questions to answer | Actions that may need specification |
| --- | --- | --- |
| Single token leaked | Is the token only a reference or a de facto credential? | Deactivate token, check access, rotate references per scope |
| Stable token set leaked | Which datasets can be joined? | Restrict sharing, assess linkage, rotate token domain where appropriate |
| Detokenize permission leaked | Which data was or could be recovered? | Revoke permissions, block call paths, investigate audits, rotate credentials |
| Vault compromised | Which original data and record links exist? | Treat as real data breach in full scope, not just token rotation |
| Key leaked | Which tokens can the key compute or invert? | Retire key per plan, migrate versions, assess affected data |

Rotating tokens can curb future use of old codes. It does not recall original data a party already received or copied earlier.

## 11. Availability, consistency, and recovery

### 11.1. Success commitments must match durable state

With vault models, success requirements must clarify how durably tokens are persisted and for which consumers they are ready.

If an API returns a token while a consumer reads a replica lacking the mapping, define consistency behavior: read an appropriate source, retry boundedly, or return pending status. Never handle errors by guessing original data or matching a similar record.

If a token-bearing event may emit only after the mapping exists, ensure a mechanism preserves that ordering across errors and retries. One architectural option records the event emission task in the same appropriate transaction; requirements should describe the outcome needed, not only a technical pattern name.

### 11.2. Caches are copies of data or decisions

Distinguish caches of original-data mappings from caches of authorization decisions. Both can keep stale state effective.

Requirements must specify:

- Whether original data may be cached, and in which components.
- TTLs and tenant/purpose partitioning.
- Handling when permissions are revoked or tokens deactivated.
- Whether caches write to disk, backups, or diagnostic tools.
- Whether permissions must be re-checked before returning cached data.

Do not pick a TTL longer than the deactivation window and still promise API blocking within the shorter window without extra controls.

### 11.3. Recovery must not resurrect old permissions

Old backups may contain active mappings, revoked permissions, or retired keys.

Before reopening detokenization paths, reconcile lifecycle state against an authoritative source. If mandatory state cannot be verified, apply the defined failure policy rather than default-allowing.

Recovery time and recovery point objectives must apply to both the mapping vault and business data holding tokens. Restoring only one side creates dangling references or mismatched mappings.

A system booting cleanly does not prove recovery satisfies security requirements.

## 12. Illustrative requirement set and acceptance criteria

Suppose the problem chooses a vault-backed token model for contact information. Thresholds below are illustrative examples only, not defaults for every system.

Example scope includes profile-creation API, batch import, and retries on both paths; prohibited outputs for original data are the order store, order events, and reporting store. Only the delivery service may request recovery for eligible orders.

| ID | Security requirement | Acceptance criteria |
| --- | --- | --- |
| DT-01 | Tokenize contact fields before writing to forbidden outputs across all stated ingestion paths | Test data flows via API, import, retry; no original value appears in those outputs, including error cases |
| DT-02 | Separate namespaces across tenants and between delivery and analytics purposes | No shared mappings across domains; callers cannot read, look up, or join mappings outside granted scope |
| DT-03 | Reporting service lacks detokenize permission and access to vault and related keys | Both API and direct access paths deny reporting identity |
| DT-04 | Every detokenize checks actor, tenant, token, order, and business status | Valid token with wrong order, wrong tenant, or ineligible order returns no original data |
| DT-05 | Tokens for the same normalized value are stable within the same namespace per example policy | Repeated and concurrent requests create no conflicting links; distinct values do not collide |
| DT-06 | Return success only after required mapping is durably stored; collisions never overwrite other records | Vault write failures return no token success; forced-collision tests never alter existing token data |
| DT-07 | Stop returning original data within at most 60 seconds after token deactivation is durably recorded | Requests evaluated at or after T0 + 60 seconds are denied across all in-scope nodes and caches |
| DT-08 | When mandatory recovery conditions cannot be verified, return no original data | Vault, policy, or state failures never bypass checks or fall back to plaintext |
| DT-09 | Every return of original data produces durable audit tied to actor, scope, and decision without raw values | Every successful return reconciles to audit; mandatory audit failure prevents returning original data |
| DT-10 | Recovery reapplies deactivation and deletion states before reopening recovery paths | Restoring copies predating deactivation does not re-enable old tokens; unverified lifecycle data stays blocked |
| DT-11 | Schema contracts distinguish tokens from original contact data across relevant consumers | Consumers do not treat tokens as real contact numbers and never accept raw data into token-only fields |
| DT-12 | Token, normalization, or key version migrations preserve defined business relationships | Orders and reports use right versions; deactivated tokens stay inactive across migration and rollback |

### 12.1. Clarifying measurement for DT-07

Define anchors:

~~~text
T0: token deactivation command durably persisted by authoritative governance source
Tdecision: time the API decides whether to return original data

If Tdecision >= T0 + 60 seconds:
    every in-scope node must deny recovering that token
~~~

This requirement measures API decision points, not merely when a row updates in storage.

In-flight requests, previously authorized batches, and already-returned original data need separate conditions. In the example, batches must re-check status frequently enough that every new data-emission decision after the cutoff obeys DT-07. Never grant an entire batch an unbounded exception merely because it started before T0.

If business needs require blocking before sending a response rather than at decision time, specify that checkpoint and handle the corresponding race condition.

### 12.2. Example traceable specification

~~~yaml
requirement_id: DT-04
risk_id: TH-DATA-02
risk: Compromised workload uses valid token to read data beyond assigned orders
asset: Original contact information
allowed_actor: Delivery execution service
scope:
  - Contact recovery API
  - All serving nodes and related cache paths
conditions:
  - Service identity authenticated via approved mechanism
  - Tenant established from authoritative context
  - Token belongs to the right namespace and requested order
  - Order sits within assigned scope and is eligible for processing
  - Only fields required for action are returned
required_behavior: Return original data only when all conditions pass
failure_behavior: Return no original data when conditions are missing or unverifiable
verification:
  - In-scope case returns expected test data
  - Wrong tenant or wrong order returns no original data
  - Reporting service is denied
  - Warm cache never bypasses mandatory checks
evidence:
  - Sanitized response results
  - Decision audit logs
  - Corresponding deployed policies and identities
owner: Profile team, delivery team, and security platform team
~~~

This is illustrative specification content, not a product config. Actual requirements documents need versioning, approver accountability, and links to architecture and tests.

## 13. Risk-based verification design

### 13.1. Test data and evidence

Use recognizable synthetic data accepted by input validators and never drawn from real profiles. Test sets must include duplicates, distinct values, boundary inputs, and pairs exercising normalization rules.

Do not rely on a single example to conclude tokens cannot be guessed or never collide. Combine behavioral checks with evaluation of generation mechanisms, data constraints, and deployment configs.

Test evidence must also avoid becoming a sensitive data copy. Use test case IDs and pass indicators rather than logging full original values into reports.

### 13.2. Happy paths and permission separation

A baseline verification case:

1. Submit synthetic data through the permitted profile-creation path.
2. Confirm business outputs contain tokens and proper relationships.
3. Use reporting identity to read granted datasets; verify no original data appears.
4. Attempt detokenize using reporting identity; verify denial.
5. Use delivery identity on an eligible order; verify only required fields return.
6. Swap token, order, tenant, and status one by one; invalid combinations return no original data.
7. Reconcile responses with audits and enforced policies.

Testing only with full-privilege admin identities proves nothing about architectural privilege separation.

### 13.3. Secondary data flows and error paths

Check error responses, traces, logs, queues, and exports within DT-01 scope. Know how each path is observed.

Searching synthetic strings catches simple leaks, not proof all variants disappeared. Data may be normalized, split, or re-encoded. Combine schema and flow inspection alongside canary searches.

Induce errors before token creation, after mapping persistence, before event emission, and during retries. Outcomes must never emit off-policy plaintext or bind wrong tokens.

### 13.4. Concurrency, collisions, and normalization

Use concurrent requests to test stability, idempotency, and uniqueness contracts.

Do not wait around hoping normal tests hit a random collision. Use an isolated test harness to force the generator to return an existing code, then prove the system does not overwrite mappings. That forcing mechanism must never become an uncontrolled deployment configuration.

Test input pairs differing only in normalized features and pairs that must not be treated as equivalent. Catch both wrongly splitting one value into multiple tokens and wrongly merging distinct values.

### 13.5. Deactivation, caches, and recovery

Warm caches before deactivation, continue requesting across every enforcement point, and measure per DT-07. Include new nodes, lagging replicas, and lost connections to state sources.

For recovery, use copies predating deactivation or deletion. Confirm service reopens only after reconciliation conditions complete; old tokens never resume working.

Test version-migration rollbacks too. An old deployment re-running must not restore altered authorization policies.

### 13.6. API abuse and unintended linkage

Test actors allowed to tokenize yet barred from detokenize. Check whether they can build candidate lookup tables or infer cross-tenant data from responses.

For exports, inspect two sets from two purposes to assess which joins the design allows or must prevent. Different tokens alone do not prove records cannot be linked via remaining timestamps, locations, or rare attributes.

## 14. Specification anti-patterns to fix

| Inadequate statement | What is missing | Better specification |
| --- | --- | --- |
| Sensitive data must be tokenized | Fields, boundaries, exceptions | Name forbidden fields per store, event, and error path |
| Having tokens means no personal data | Recoverability and linkability | Evaluate auxiliary data, access rights, and usage context |
| Hash phone numbers so nobody knows real ones | Small input domain and probing paths | State attack model, mechanism, and API controls |
| Random tokens need no permission checks | Token leakage or cross-resource swapping | Check actor, tenant, and business object server-side |
| Caller sending purpose is enough | Self-declared purpose | Verify business relationship and policy permissions |
| No vault means no extra protection needed | Keys, source data, token computation | Identify all re-identification paths and related assets |
| Deleting mapping deletes all data | Copies, backups, re-creation sources | Specify per-copy lifecycle and post-restore conditions |
| Key rotation immediately invalidates old tokens | Caches, versions, offline decryption | State enforcement points, deadlines, and deactivation evidence |
| When service fails, temporarily store plaintext | Temp store may violate protection goal | Choose failure behavior and bounded protected buffer |
| API returns no original data so it is safe | Direct access paths may stay open | Check stores, copies, indexes, keys, and ops permissions |

A verifiable data tokenization specification connects data types, risks, linkage scope, recovery rights, lifecycle state, and enforcement evidence. That chain determines how far exposure is reduced and which residual risks remain accepted.
