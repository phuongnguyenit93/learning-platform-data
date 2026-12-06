# Schema Versioning and Preserving Compatibility as the Model Evolves

An **Internal Developer Platform (IDP)** is an internal product used across development teams via a portal, project templates, CLI, GitOps, and CI/CD. A database request form shipped today may end up embedded in hundreds of repositories; a service scaffolded from last year's template must still deploy smoothly even after the platform team swaps cloud providers, tightens security, and adds new service classes.

Trouble arises as the **resource model evolves**: early on, <code>DatabaseClaim</code> had a <code>size</code> field; later, the platform wants to distinguish <code>minimumStorageGiB</code>, <code>storageClass</code>, and <code>costLimit</code>. Arbitrarily deleting <code>size</code> or altering its meaning can break legacy manifests, crash automation, or—far worse—silently reinterpret an “exact 20 GiB” request as “minimum 20 GiB”. Syntactically parsing an updated payload **does not guarantee** preserved behavior.

Within the **Resource Model** chapter of **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, this lesson covers **schema versioning, compatibility policies, conversion, migration, and rollouts** so an IDP can continuously improve its service catalog, templates, self-service APIs, guardrails, and provider adapters without breaking contracts developers depend on. Endpoints, schemas, and examples below are **hypothetical designs**, not mandatory standards of any specific product.

> **Principle:** A change is compatible only when supported clients and resources continue reading, writing, executing, and interpreting the **exact committed semantics**. “JSON still parses” is necessary in some cases, never sufficient.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish versions of **schemas**, **APIs**, **platform product contracts**, **templates**, **resource generations**, **effective policies**, and **provider implementations**.
2. Explain backward, forward, wire, and semantic compatibility from client/producer/consumer viewpoints.
3. Classify field changes into safe additions, conditional additions, breaking contract changes, and migration-requiring changes.
4. Design **expand → migrate → contract** rollouts paired with cross-version conversions.
5. Handle defaults, enums, required fields, nullable fields, unknown fields, IDs/references, and statuses/conditions properly.
6. Build **contract tests**, round-trip tests, and legacy manifest fixture suites.
7. Plan multi-component rollouts spanning registry, API, controllers, adapters, portal, CLI, templates, and CI/CD.
8. Establish deprecation policies, version usage telemetry, rollbacks, communications, and developer experience targets.

## 2. Why Schema Evolution Is a Product Problem, Not Just a JSON Problem

Suppose a developer uses a v1 manifest to request staging PostgreSQL:

~~~yaml
apiVersion: idp.example/v1
kind: DatabaseClaim
metadata:
  name: booking-data
spec:
  serviceRef: service:org-rental/booking
  environmentRef: environment:org-rental/staging
  engine: postgresql
  engineVersion: "16"
  sizeGiB: 20
  tier: standard
~~~

Later, the platform needs to express **minimum storage**, **actual allocation**, **data classification**, **consumer bindings**, and **policies**. A newer schema might look like:

~~~yaml
apiVersion: idp.example/v2
kind: DatabaseClaim
metadata:
  name: booking-data
spec:
  serviceRef: service:org-rental/booking
  environmentRef: environment:org-rental/staging
  engine:
    family: postgresql
    majorVersion: "16"
  class: standard
  capacity:
    minimumStorageGiB: 20
  data:
    classification: internal
  consumers:
    - component:org-rental/booking-api
~~~

The two snippets look similar, yet critical questions emerge:

- Did v1 <code>sizeGiB</code> mean *exact allocated size*, *requested size*, or *minimum floor*?
- If v1 <code>engineVersion</code> accepted <code>16.2</code>, does v2 keeping only major version lose information?
- Does <code>tier=standard</code> carry the exact same **backup, network, and support guarantees** as <code>class=standard</code>?
- Was <code>classification=internal</code> explicitly declared by users or defaulted by the platform? Can it safely default that way for all legacy data?
- V1 omitted <code>consumers</code>. Can the platform infer connection permissions without granting overly broad access?
- Will an older client sending v1 keep working after the server upgrades?
- Can a v1 client read or update an entity created under v2?

Only after answering these can you determine whether **conversion is safe or requires migration/approval**.

### 2.1. Compatibility Surface of an IDP

| Surface | Example consumers | Risk of uncontrolled changes |
| --- | --- | --- |
| API requests | Portal, CLI, CI scripts | Requests rejected or misinterpreted |
| API responses | SDKs, pipelines, dashboards | Client parse errors or misreading Ready |
| Resource manifests | GitOps repos, template outputs | Hundreds of existing manifests fail to reconcile |
| Catalog model | Owner queries, dependency graphs | Broken references or misattributed owners |
| Policy contract | Admission, quotas, data residency | Data provisioned in wrong region or permissions |
| Controllers/adapters | Conversion, reconciliation | Duplicate provider resources or misapplied edits |
| Status & error taxonomy | CLI <code>--wait</code>, alerts, runbooks | Wrong retries, broken alerts or automation |
| Event/data contracts | Cross-team producers/consumers | Data loss, duplicate processing, business errors |
| Self-service templates | Scaffolding new code/configs | Outdated templates generate invalid schemas |

A contract-breaking change can trigger **operational or data incidents**, not merely UI glitches. Schema governance therefore demands clear owners, compatibility commitments, testing, and support plans.

## 3. Separating Different Kinds of “Versions”

The word <code>version</code> appears in many places with distinct meanings.

| Concept | Question it answers | Example | When does it increment? |
| --- | --- | --- | --- |
| **Schema/API version** | Which structure and semantics represent the data? | <code>idp.example/v1</code> | When public contract requires a new version |
| **Platform product version** | What do a service class or catalog product promise? | <code>database-standard@2026-11</code> | When product terms change |
| **Template version** | Which scaffold generated the repo/manifests? | <code>http-service-template@4</code> | When a template releases |
| **Resource generation** | How many times has desired spec changed? | <code>generation=7</code> | When the resource's spec changes |
| **Resource ETag/version** | Which storage revision prevents lost updates? | <code>ETag="rv-23"</code> | When stored record updates |
| **Effective/policy revision** | Which resolved policy/default/placement target applies? | <code>policy=db-policy-v3</code> | When effective target changes |
| **Provider resource version** | Which version runs in live infrastructure? | PostgreSQL 16 | When runtime engine/backend upgrades |
| **Operation ID** | Which asynchronous change is executing? | <code>op-91f</code> | Each new operation |

**Never use <code>generation</code> in place of <code>apiVersion</code>.** Generation 9 can still use schema v1; schema v2 does not mean a resource was updated twice.

Likewise, upgrading a cloud adapter version should not force developers to change API versions as long as **the contract holds**. That is a primary benefit of separating intent from provider implementation.

### 3.1. Which Version Belongs on a Manifest?

A common pattern uses <code>apiVersion</code> together with <code>kind</code> to identify read/write schemas. Other systems place versions in URLs, media types, or headers. Do not mix all of them simultaneously; pick one convention, publish it, and apply it consistently.

### 3.2. Do Not Confuse Business Data Versions with IDP Schemas

<code>engine.majorVersion: "16"</code> is the PostgreSQL version needed by the application, **not** the DatabaseClaim schema version. Similarly, event contract <code>BookingConfirmed.v2</code> differs from the IDP API schema declaring the topic. Both evolve on independent schedules yet must link whenever a change impacts consumers.

## 4. Backward, Forward, Wire, and Semantic Compatibility

The terms “backward” and “forward” often cause confusion. Always state **which side is newer, which is older, and whether it is reading or writing**.

### 4.1. Producer/Consumer Definitions

- **Backward compatibility:** a **newer** consumer/reader understands valid data from an **older** producer/writer. Example: API v2 still accepts v1 manifests or offers documented conversion.
- **Forward compatibility:** an **older** consumer/reader handles data from a **newer** producer/writer within supported bounds. Example: an older CLI ignores extra metadata fields without crashing.
- **Full compatibility:** both directions are guaranteed within defined boundaries.
- **Wire compatibility:** data transmits and parses in the transport format, without proving semantic correctness.
- **Semantic compatibility:** actual behavior preserves client assumptions regarding capacity, ordering, lifecycle, defaults, quotas, authorization, and readiness.

Different ecosystems use these labels differently; in ADRs and docs, write **explicitly “old-writer / new-reader”** rather than relying solely on “backward compatible”.

### 4.2. Version Compatibility Matrix

Suppose you have API v1/v2 and clients v1/v2:

| Client | Submits v1 | Submits v2 | Reads v1-created resource | Reads v2-created resource |
| --- | --- | --- | --- | --- |
| **Client v1** | Must work during v1 support window | Not required | Yes | Only if response/conversion to v1 is lossless |
| **Client v2** | Can remain supported if published | Must work | Yes when conversion is supported | Yes |

Legacy clients do not have to read every resource using v2-exclusive features. If v1 cannot represent a new capability, the system must **return a clear error code and avoid lossy conversion** instead of fabricating a misleadingly valid representation.

### 4.3. “Schema-Compatible” Does Not Guarantee Operational Compatibility

For instance, reducing default retention from 72 hours to 24 hours leaves the JSON Schema intact if retention is optional. Yet consumers relying on 48-hour replay lose data. This is a **breaking semantic change**, requiring notices, product contract versioning, and potentially migrations despite an unchanged byte-for-byte schema.

## 5. Classifying Schema Changes by Risk Level

Do not rely on a naive rule like “adding fields is always safe.” Outcomes depend on **required flags, defaults, unknown field policies, and client behavior**.

| Change | Usually compatible? | Risks / conditions |
| --- | --- | --- |
| Adding an optional response field | Conditional | Do older clients reject unknown fields? |
| Adding an optional request field | Yes for old clients | Server must preserve semantics when omitted |
| Adding a required request field | Usually breaking | Old clients cannot send it |
| Removing an active field | Breaking | Old clients/manifests fail parsing or lose data |
| Renaming a field | Breaking without aliases/conversion | Requires conversion and overlap window |
| Changing string type to object | Breaking | Old payloads and parsers fail |
| Expanding returned value domain | Conditional | Do client enum switches handle unknown values? |
| Narrowing enums / tightening limits | Potentially breaking | Previously valid requests get rejected |
| Changing default when omitted | Can break semantics | Impacts quotas, data, and cost |
| Changing field meaning while keeping name/type | Very dangerous | Causes silent failures |
| Adding a new status condition | Conditional | Are clients tolerant readers with fallbacks? |
| Adding a new terminal phase | Potentially breaking | Old clients may poll forever if unrecognized |
| Changing error codes or retryable flags | Potentially breaking | Automated CLIs/CI retry incorrectly |
| Changing ID/ref formats | Potentially breaking | Breaks relationship resolution |
| Swapping backend provider underneath | Can avoid schema changes | Must preserve capabilities and semantics |

### 5.1. Adding Fields Is Not Automatically Safe

Suppose a v2 response adds:

~~~json
{
  "status": "Ready",
  "conditions": [
    { "type": "BackupVerified", "status": "True" }
  ]
}
~~~

A JSON client using a strict deserializer with <code>additionalProperties: false</code> or exhaustive switches may crash. Clients should act as **tolerant readers on extensible sections**, while servers must document which areas are extensible and preserve existing field semantics.

### 5.2. Handling Open and Closed Enums

Suppose clients inspect <code>phase</code> to gate deployments. If the server adds <code>WaitingForCapacity</code>, legacy clients need fallback rules (treating unknown phases as **non-terminal/Unknown** and keeping polling) or the API must serve older response versions. Never treat unknown phases as <code>Succeeded</code> or <code>Failed</code> merely to avoid parse errors.

For request <code>class</code>, a **closed** enum works well because the platform bounds valid tiers. For response conditions/reason codes, **controlled extensibility** works better. Document both explicitly.

### 5.3. Changing Defaults Is a Contract Change

A legacy manifest omitting <code>retentionHours</code> may have meant 72 hours. If a newer server interprets omission as 24 hours, the manifest stays identical while **behavior changes**. Pin defaults to schema/product versions, or run explicit approval-backed migrations whenever data is affected.

## 6. Designing v1/v2 Schemas: DatabaseClaim Example

To practice, assume API v1 had <code>sizeGiB</code>, and v1 docs explicitly stated **“minimum requested storage”** (this assumption is mandatory for the conversion below to preserve meaning).

~~~yaml
apiVersion: idp.example/v1
kind: DatabaseClaim
metadata:
  name: booking-data
spec:
  serviceRef: service:org-rental/booking
  environmentRef: environment:org-rental/staging
  engine: postgresql
  engineVersion: "16"
  tier: standard
  sizeGiB: 20
~~~

Schema v2 introduces a more extensible structure:

~~~yaml
apiVersion: idp.example/v2
kind: DatabaseClaim
metadata:
  name: booking-data
spec:
  serviceRef: service:org-rental/booking
  environmentRef: environment:org-rental/staging
  engine:
    family: postgresql
    majorVersion: "16"
  class: standard
  capacity:
    minimumStorageGiB: 20
  data:
    classification: internal
  access:
    consumerRefs:
      - component:org-rental/booking-api
~~~

**Warning:** <code>data.classification</code> and <code>consumerRefs</code> do not exist in v1. You cannot fabricate them blindly for every legacy resource. This v2 snippet represents **a new request carrying additional fields**. When converting legacy v1 records to v2, converters may only populate missing fields from **verified sources** (registry owner/data classification, binding inventory) under published rules; otherwise flag as needing review or reject conversion.

### 6.1. Semantic Mapping Table

| V1 | V2 | Conversion condition |
| --- | --- | --- |
| <code>engine: postgresql</code> | <code>engine.family: postgresql</code> | Supported engine family |
| <code>engineVersion: "16"</code> | <code>engine.majorVersion: "16"</code> | V1 used major-only; do not apply to <code>16.2</code> without rules |
| <code>tier: standard</code> | <code>class: standard</code> | Equivalent class commitments or versioned mapping |
| <code>sizeGiB: 20</code> | <code>capacity.minimumStorageGiB: 20</code> | V1 also carried minimum semantics |
| Missing classification | V2 field or unresolved | Populate only from trusted source or workflow |
| Missing consumers | V2 binding refs or unresolved | Reconcile inventory/ACLs; never auto-grant permissions |
| <code>metadata.name</code> | <code>metadata.name</code> | Canonical ID unchanged; validate scope |

A proper converter frequently needs **context beyond the raw payload** within authorized limits—such as existing owners and environments. Never assume every schema conversion is pure field renaming.

### 6.2. Cases That Cannot Convert Safely

Suppose v1 <code>sizeGiB</code> previously meant **allocate exactly 20 GiB**. V2 defines <code>minimumStorageGiB</code> as a floor and the planner may allocate 25 GiB. No conversion rule guarantees v2 preserves the “exactly 20 GiB” constraint.

Safe alternatives:

1. Maintain separate v1 adapter/semantics throughout the support window.
2. Add an exact-sizing field to v2 if the product requires supporting it.
3. Run a migration workflow for owners to confirm the semantic shift.
4. Reject conversion with <code>LOSSY_CONVERSION_UNSUPPORTED</code> when no equivalent exists.

**Never use a converter to silently alter data or cost commitments**.

## 7. Storage Version, Served Version, and Canonical Model

An architecture can **serve multiple external API versions** while **storing a single canonical internal model**.

~~~mermaid
flowchart TD
    OLD["Client / manifest v1"] --> API1["API boundary v1"]
    NEW["Client / manifest v2"] --> API2["API boundary v2"]
    API1 --> CONV["Validation + Conversion"]
    API2 --> CONV
    CONV --> CAN["Canonical internal model"]
    CAN --> STORE["Registry / Desired Store"]
    STORE --> CTRL["Policy + Planner + Controller"]
    CTRL --> PROVIDER["Provider adapters"]
    STORE --> READ["Version-aware projection"]
    READ --> API1
    READ --> API2
~~~

Key terms:

- **Served version:** API/client versions currently accepted for reads or writes.
- **Storage version:** durable representation persisted by the registry.
- **Canonical/internal version:** unified representation consumed by controllers and domain services.
- **Conversion:** transforming representations across forms while preserving supported semantics.
- **Projection:** rendering a client-versioned response from internal state.

Served and storage versions do not have to match. This enables **upgrading backends before retiring legacy clients**.

### 7.1. Do Not Force Controllers to Understand Every Legacy Variant Forever

If every controller and adapter must parse v1, v2, and v3 with bespoke rules, maintenance costs explode. A conversion boundary with a canonical model centralizes version handling. Even then, the canonical model itself needs internal versioning and migrations as the data model grows.

### 7.2. Conversion on Write and on Read

- **Write v1:** validate against v1, resolve v1 aliases/defaults, convert to canonical, and store.
- **Write v2:** validate against v2, resolve v2 semantics, convert to canonical, and store.
- **Read as v1:** project only if canonical state can be represented faithfully in v1; otherwise return a clear error/capability mismatch.
- **Read as v2:** project per v2, preserving IDs, owners, generations, conditions, and read permissions.

Never return <code>200 OK</code> with a v1 representation **missing critical fields** without alerting the client that the resource cannot be fully expressed.

### 7.3. Resource IDs Do Not Depend on apiVersion

A <code>DatabaseClaim</code> keeps the same canonical ID whether accessed via v1 or v2. Never duplicate a resource with a new ID just because its schema version changed, unless an explicit migration creates a genuinely new logical resource.

## 8. Designing Converters That Preserve Semantics

Converters have two duties: **check conversion eligibility** and **transform data**. Never accept arbitrary payloads and plug in fake “safe defaults”.

### 8.1. Pseudocode from v1 to Internal

~~~typescript
type V1Claim = {
  apiVersion: "idp.example/v1";
  kind: "DatabaseClaim";
  metadata: { name: string };
  spec: {
    serviceRef: string;
    environmentRef: string;
    engine: string;
    engineVersion: string;
    tier: string;
    sizeGiB: number;
  };
};

type ConversionResult =
  | { ok: true; canonical: CanonicalClaim; warnings: string[] }
  | { ok: false; code: string; fieldPaths: string[]; message: string };

function convertV1ToCanonical(
  input: V1Claim,
  context: VerifiedResourceContext
): ConversionResult {
  if (input.spec.engine !== "postgresql") {
    return {
      ok: false, code: "UNSUPPORTED_ENGINE",
      fieldPaths: ["spec.engine"], message: "Engine has no mapping yet."
    };
  }
  if (!/^[0-9]+$/.test(input.spec.engineVersion)) {
    return {
      ok: false, code: "AMBIGUOUS_VERSION_FORMAT",
      fieldPaths: ["spec.engineVersion"],
      message: "Cannot infer major version from current format."
    };
  }
  if (!context.sizeGiBMeansMinimum) {
    return {
      ok: false, code: "LOSSY_CONVERSION_UNSUPPORTED",
      fieldPaths: ["spec.sizeGiB"],
      message: "v1 capacity semantics do not match v2."
    };
  }
  if (!context.classificationVerified) {
    return {
      ok: false, code: "MIGRATION_INPUT_REQUIRED",
      fieldPaths: ["spec.data.classification"],
      message: "Data classification must be verified before migration."
    };
  }

  return {
    ok: true,
    canonical: {
      id: context.canonicalId,
      serviceRef: input.spec.serviceRef,
      environmentRef: input.spec.environmentRef,
      engine: {
        family: "postgresql",
        majorVersion: input.spec.engineVersion
      },
      serviceClass: mapTierWithPolicy(input.spec.tier, context.policyVersion),
      minimumStorageGiB: input.spec.sizeGiB,
      dataClassification: context.verifiedClassification,
      consumerRefs: context.authorizedConsumerRefs
    },
    warnings: []
  };
}
~~~

Types like <code>CanonicalClaim</code>, <code>VerifiedResourceContext</code>, and <code>mapTierWithPolicy</code> are **illustrative pseudocode**, not an off-the-shelf library. Production converters require full validation, transactions, authorization, and race protection.

### 8.2. Invariants Never to Break

1. Never grant new permissions just because a newer version expects <code>consumerRefs</code>.
2. Never downgrade data classification just to make conversion succeed.
3. Never alter engine version without confirmed application compatibility.
4. Never alter resource identity or ownership just because representation changed.
5. Never discard v1 data if down-conversion or recovery may still be needed.
6. Never write Ready status from caller-submitted payloads; status belongs to controllers.
7. Never run destructive migrations without backups, owners, or rollback/compensation plans.

### 8.3. Round-Trip Properties

For resources expressible in both versions:

~~~text
v1_input
  -> convert_to_canonical
  -> project_to_v1
  -> v1_output

Expected: normalize(v1_output) is semantically equivalent
          to normalize(v1_input), not necessarily byte-identical.
~~~

Also verify:

~~~text
v2_input -> canonical -> v2_output:
  preserves all meaningful constraints;

v2_input -> canonical -> v1_output:
  if v1 lacks expressiveness:
  return an informative error, never silently drop features.
~~~

Never compare raw YAML strings, as key ordering, aliases, and normalized defaults can differ while preserving meaning.

## 9. Unknown Fields, Nullable Fields, and Defaulting

These are the top culprits breaking older APIs during upgrades.

### 9.1. Unknown Fields

Two strategies:

- **Strict input:** reject unknown fields to catch typos and block mass assignment. For instance, a client typing <code>backpPolicy</code> must not be silently ignored.
- **Tolerant output:** clients accept new response fields inside declared extensible objects while still parsing and checking required fields.

Requests and responses need not share identical unknown-field rules. Use separate DTOs for create/update vs. reads.

### 9.2. Nullable Differs from Omitted

| Payload | Possible meaning | Risk on schema change |
| --- | --- | --- |
| Field omitted | Use default or not requested | Updated defaults can shift behavior |
| <code>field: null</code> | Clear override, unspecified, or forbidden | Undefined behavior makes converters guess wrong |
| <code>field: ""</code> | Valid empty string or error | Some clients use empty instead of missing |
| <code>field: 0</code> | Meaningful zero or invalid value | Never treat 0 as omitted |

For retention/backup fields, <code>null</code> must never be implicitly read as “disable backups” without an explicit contract.

### 9.3. Preserving Defaults per Version

Suppose v1 omitted <code>backup.retentionDays</code> while v1 product class defaulted to 7 days, and v2 defaults to 14 days. When reading v1 manifests, converters must preserve v1 semantics or demand explicit migration—never silently apply v2 defaults and claim “compatible”.

Store **effective values** or **default source/version** on the resource for verification:

~~~yaml
effective:
  backup:
    retentionDays: 7
  provenance:
    - field: backup.retentionDays
      source: platform-default
      productContractVersion: database-standard-v1
~~~

### 9.4. Enum Evolution

If v2 adds class <code>high-throughput</code>, v1 clients may not recognize it. API v1 can continue serving older valid classes while refusing to downgrade a v2 class to <code>standard</code> if throughput guarantees would be lost. Return <code>UNREPRESENTABLE_IN_VERSION</code> when users try reading/editing v2-only resources via v1.

## 10. Status, Conditions, and Error Codes Also Need Versioning

An IDP API is more than <code>spec</code>. Automated clients depend heavily on status and error semantics to wait on deployments or trigger retries.

### 10.1. Separating Status and Operations

- <code>operation.phase=Succeeded</code>: a single change finished.
- <code>resource.status.phase=Ready</code>: the resource currently meets usage requirements.
- <code>service.lifecycle=active</code>: the logical service is not retired.
- <code>deployment.health=Degraded</code>: the live workload is experiencing operational issues.

During schema evolution, never merge these while keeping the same <code>status</code> field name. Clients polling for Ready might proceed prematurely if a renamed field only indicates the instance exists.

### 10.2. Changing the Definition of Ready Can Be a Breaking Change

For example, v1 reported <code>Ready</code> once the provider created the database, whereas v2 reports Ready only after networking and bindings verify. Although this is a **safety improvement**, it shifts when Ready arrives and can time out older clients. Plan a compatibility strategy:

1. Keep v1 responses on old semantics during the support window with deprecation warnings (only if safe).
2. Expose new conditions like <code>ConsumerAccessReady</code> and guide clients to upgrade.
3. If old semantics are unsafe, announce a breaking change with migration plans and reasonable transition overrides.
4. Measure which clients still rely on the legacy <code>Ready</code> behavior to assist migration.

Never preserve unsafe behavior forever just for compatibility; equally, never alter it silently and break automation.

### 10.3. Error Codes Must Stay Stable Within a Version

Suppose a CLI handles <code>QUOTA_EXCEEDED</code> by prompting for quota, and <code>PROVIDER_UNAVAILABLE</code> by retrying with backoff. If v2 collapses both into <code>RESOURCE_CONSTRAINT</code>, clients take the wrong action.

An error catalog should define:

| Attribute | Meaning |
| --- | --- |
| <code>code</code> | Machine-readable, stable |
| <code>category</code> | Validation, policy, capacity, dependency, transient, internal |
| <code>retryable</code> | Whether and under what conditions retries apply |
| <code>fieldErrors</code> | Input fields causing failure |
| <code>requestId/operationId</code> | Support traceability |
| <code>nextActions</code> | Paths to fix or request approval |
| <code>introducedIn</code> | Version introducing the code |
| <code>deprecatedIn</code> | Version replacing the code, if any |

Human messages may be translated or reworded; clients must never parse text messages to branch logic.

### 10.4. New Phases Must Have Fallbacks

If <code>WaitingForApproval</code> is added, older clients should treat it as **non-terminal** and keep polling, or use version-aware mapping. Never let clients treat unfamiliar phases as success. Contracts must define the terminal state set and unknown-value handling.

## 11. Preserving Stable IDs, Owners, and Dependency Graphs Across Schema Changes

Data model versioning affects more than isolated fields—it impacts references:

- System → Service → Component.
- Service → LogicalResource → ResourceInstance.
- Component/Deployment → ResourceBinding.
- Resource → Team owner and support routes.
- Environment → policies, placement, and access scope.

### 11.1. Preserve Canonical Identity

A resource readable as both v1 and v2 must retain the same <code>resourceId</code>. Never mint a duplicate “v2 resource” merely because representation changed. When underlying backends are replaced, <code>ResourceInstance</code> receives a new ID while the logical resource ID stays intact if the requirement contract stays unchanged.

### 11.2. Changing Reference Formats Can Break Compatibility

Suppose v1 used <code>team-rentals</code> and v2 uses <code>team:org-rental/team-rentals</code>. Converters must resolve aliases within tenant boundaries uniquely; if team names collide, never guess. Registries can maintain time-bound alias/deprecation mappings, source audits, and canonical IDs.

### 11.3. Never Arbitrarily Assign Owners When New Schemas Require Them

If v2 requires <code>ownerTeamRef</code> while v1 only held a personal email or lacked an owner, converters must not default every resource's owner to the platform team. Query directories and trusted records; when uncertain, flag <code>OwnershipReviewRequired</code> and block risky changes per policy.

### 11.4. Migrations Must Preserve the Binding Graph

If v2 converts a single <code>consumer</code> field into a list <code>consumerRefs</code>, migration must preserve **every** existing consumer and granted action. Never escalate <code>read</code> permissions to <code>write</code>. Verify live provider ACLs and policies; the new schema is only a representation.

## 12. The Expand → Migrate → Contract Strategy

This strategy rolls out schema changes safely across multiple clients and controllers.

~~~mermaid
flowchart LR
    EXP["Expand: add schema and conversion, keep v1"] --> OBS["Observe: track usage + tests"]
    OBS --> MIG["Migrate: clients, manifests, storage"]
    MIG --> VERIFY["Verify: contract + runtime checks"]
    VERIFY --> DEP["Deprecate v1 with notice"]
    DEP --> CONTRACT["Contract: sunset v1 controllably"]
~~~

### 12.1. Expand: Add Capabilities Before Requiring Client Changes

- Registry/API accepts both v1 and v2 within committed windows.
- Add validation, conversion, and canonical model support.
- Controllers/adapters consume canonical representations, decoupled from client versions.
- Newer portal/CLI releases can emit v2 while older clients continue working.
- Telemetry logs requested versions and conversion warnings.

**Never** disable v1 the moment v2 ships.

### 12.2. Migrate: Transition Data and Consumers

- Upgrade templates and new SDKs to v2.
- Scan platform-managed manifests or assist consumers opting into upgrades.
- Where automated migration is safe, run dry-runs, diffs, and retain originals per retention rules.
- Where semantics differ, trigger workflows requiring owner confirmation.
- Verify identities, refs, classifications, bindings, and policies post-migration.
- Categorize unconvertible manifests for targeted team support.

### 12.3. Verify: Compare Contracts and Behavior

Do not merely check that every file parses. Verify:

- V1 and v2 resolutions yield equivalent classes/capabilities for identical intent.
- No duplicate databases or brokers are provisioned.
- Owners, tenants, environments, and bindings remain intact outside approved edits.
- Effective policies, data residency, backups, and readiness remain accurate.
- Rollbacks/compensations function properly for reversible steps.

### 12.4. Contract: Sunset v1 per Commitments

Retire v1 only after remaining v1 clients are handled, deprecation deadlines have passed with clear notices, and recovery readiness is verified. If critical consumers have not migrated yet, **extend support with a clear deadline** or provide a scoped compatibility gateway rather than abruptly shutting off the API.

### 12.5. Multi-Phase Rollout Example

| Phase | API v1 | API v2 | Storage | Clients and templates |
| --- | --- | --- | --- | --- |
| A — baseline | Served | Unavailable | Canonical v1 | v1 only |
| B — expand | Served | Served | Canonical with converters | v1 and v2 |
| C — migrate | Served with deprecation warnings | Served | Gradually migrating to new canonical | New templates v2, legacy CI still v1 |
| D — verify | Supported clients only | Served | Migration verified | Track version usage, resolve edge cases |
| E — contract | Sunset per notice | Served | New data | v2 only or published gateway |

These stages serve as a reference plan. Production architectures must define storage rollback boundaries and downgrade constraints.

## 13. Planning Durable Data Migrations

When an IDP registry stores thousands of resource declarations, migrations must withstand crashes, retries, and concurrent edits.

### 13.1. Operational Principles

1. **Inventory:** count objects by kind/version, owner, environment, and criticality.
2. **Classify:** separate lossless conversions, context-dependent cases, and approval-required cases.
3. **Dry-run:** read-only pass outputting field diffs and blockers.
4. **Backup/snapshot:** per recovery requirements; verify restore before writing.
5. **Batching:** bound batch sizes and group by tenant/service to contain blast radius.
6. **Optimistic concurrency:** never overwrite records modified by developers mid-migration.
7. **Idempotency:** re-running on the same object/version never creates duplicates or double-applies changes.
8. **Audit:** record ID, sourceVersion, targetVersion, conversion policy, and outcome.
9. **Post-migration validation:** read back canonical/projections and verify effective/observed state.
10. **Rollback or forward-fix:** match recovery plans to change nature; never assume every migration is reversible.

### 13.2. Example Migration Job Record

~~~yaml
apiVersion: idp.example/v1
kind: SchemaMigrationJob
metadata:
  id: schema-migration-databaseclaim-001
spec:
  kind: DatabaseClaim
  sourceVersion: idp.example/v1
  targetVersion: idp.example/v2
  mode: dry-run
  scope:
    environmentClasses:
      - non-production
  validation:
    requireLosslessConversion: true
    verifyReferences: true
    compareEffectiveContracts: true
status:
  phase: Completed
  scanned: 120
  convertible: 105
  needsOwnerReview: 12
  rejected: 3
  reportRef: report:schema-migration-001
~~~

These counts are **purely hypothetical**. Job status is observed-only; clients cannot set <code>Completed</code> in create requests. Before live runs, distinguish metadata-only migrations from provider-mutating changes—never mix both without dedicated safeguards.

### 13.3. Metadata Migrations Differ from Infrastructure Migrations

A schema migration may reshape metadata without touching database instances. Conversely, altering class or engine semantics may require **migrating actual resources**: backups, restores, replication, cutover, validation, and cleanup. Keep these clear so developers never assume “schema migration” automatically upgrades engines or switches clouds.

## 14. Rollbacks and Reversibility

When a schema rollout hits trouble, rolling back API servers can be far easier than rolling back migrated storage data.

### 14.1. Mandatory Pre-Rollout Questions

- Can API v1 still serve once storage is canonical v2?
- Can v1 converters read objects using v2-only features?
- Are registry snapshots/backups available and restore-tested?
- If v2 controllers pushed new policies to providers, will rolling back the API cause unintended runtime reversions?
- Can new v2 features be toggled off without deleting user data?
- How will in-flight operations continue or pause during a rollback?

### 14.2. “Rollback” Does Not Always Mean Automatic Downgrade

If v2 introduces a resource capability unrepresentable in v1, forcing a downgrade loses data. You may need to **roll forward** with a fix, or temporarily freeze new v2 writes while keeping canonical storage intact. Before deploying, define the **rollback envelope**: which components can revert and under what conditions.

### 14.3. Prefer Feature Gates for New Capabilities

A v2 feature like shared database access can be enabled per tenant or environment with telemetry and admission kill switches. On failure, the platform stops admitting new requests of that type without deleting schemas or breaking existing resources.

## 15. Testing Compatibility: From JSON Schema to Behavior

A thorough test suite spans multiple layers.

| Test layer | Goal | Example |
| --- | --- | --- |
| **Schema validation** | Valid types/required/enums | Legacy v1 manifests pass during support window |
| **Golden fixtures** | Parse representative real manifests | Standardized staging/prod DatabaseClaims |
| **Conversion tests** | Accurate, lossless mapping | minimum sizeGiB ↔ capacity.minimumStorageGiB |
| **Round-trip tests** | V1 → canonical → V1 preserves semantics | Retains ID, owner, constraints |
| **Negative tests** | Rejects unsafe conversions | Exact v1 size cannot become v2 minimum |
| **Contract tests** | Stable API responses/HTTP/errors/status | Versioned 202/operation/Ready behavior |
| **Consumer-driven tests** | Legacy SDK/CLI/templates keep working | v1 CLI polling supported operations |
| **Policy tests** | Permissions and residency stay intact | Cross-tenant bindings remain denied |
| **Controller integration** | Desired/effective/observed converge cleanly | No duplicates during schema upgrades |
| **Provider conformance** | Backends fulfill published classes | Backups, engines, access match class |
| **Canary/shadow reads** | Catch live issues in small scope | Compare v1/v2 projections on test resources |

### 15.1. Properties Worth Testing

- **ID preservation:** representation conversion never alters canonical resource IDs.
- **Owner preservation:** preserves accountable owners/teams.
- **Scope preservation:** tenant, environment, and region/residency never widen.
- **Permission preservation:** converting bindings never escalates privileges.
- **Semantic equality:** guaranteed equivalent behavior for convertible fields.
- **Idempotency:** re-migrating an entity creates no extra instances or duplicate bindings.
- **No silent truncation:** never silently drop meaningful fields unrepresentable in v1.
- **Error stability:** error codes, retryability, and terminal conditions stay within contract.
- **Round-trip stability:** v1 → canonical → v1 retains meaning across convertible subsets.
- **Revision isolation:** observations from old generations never attach to newer generations.

### 15.2. Example Conversion Table Tests

~~~typescript
// Test pseudocode, not tied to a specific framework
const cases = [
  {
    name: "minimum capacity preserved",
    v1: { engineVersion: "16", sizeGiB: 20, tier: "standard" },
    expectedV2: {
      engine: { majorVersion: "16" },
      capacity: { minimumStorageGiB: 20 },
      class: "standard"
    }
  },
  {
    name: "unsupported patch version rejected",
    v1: { engineVersion: "16.2", sizeGiB: 20, tier: "standard" },
    expectedError: "AMBIGUOUS_VERSION_FORMAT"
  }
];

for (const item of cases) {
  const result = convertFixture(item.v1, verifiedContext);
  assertMeaningfulFieldsOrError(result, item);
}
~~~

This illustrates test structure; real suites need complete fixtures and helpers. Test **semantic outputs**, not brittle JSON snapshots ignorant of class rules.

### 15.3. Dry-Run Against Existing Manifests Safely

Before announcing v2, inventory manifest versions in use and execute **read-only/dry-run conversions**. Cross-check critical manifests with owners and live infrastructure. Never force-rewrite consumer repositories without permission or notice when conversions carry risk.

## 16. Integrating Versioning with the Service Catalog and Templates

### 16.1. Service Catalog

The catalog should track:

- Canonical ID, kind, owner, lifecycle, and refs.
- Requested schema version and canonical storage version.
- Compatibility/migration conditions.
- Resources awaiting owner review when v2 requires new metadata.
- Pre- and post-migration dependency graphs.

If v2 shifts from a string <code>owner</code> to <code>ownerTeamRef</code>, preserve ownership queryability for v1 clients. Never let dashboards suddenly lose owners simply because a field was renamed.

### 16.2. Templates

Templates generating manifests should **pin specific schema versions** or declare proven compatibility ranges. For example, template v4 generates <code>idp.example/v2</code>, while repos generated from template v2 still hold v1 manifests. Updating a template **does not automatically convert** existing repos.

Provide:

- Migration guides or codemods for manifests.
- Changelogs documenting breaking changes.
- Schema-aware CI validation.
- Published support windows for legacy templates/schemas.
- Dedicated upgrade paths where data owners must confirm changes.

### 16.3. Portal / CLI / SDK

Portals can support both v1 and v2 during transitions, while warning against creating v2-exclusive resources that legacy v1 UIs cannot edit. CLIs should fail clearly on v2-only resources instead of dropping important fields on updates.

SDKs need explicit versioned models or adapters. Clients must never depend on localized error messages or JSON key ordering.

## 17. Versioning Policies and Service Classes

Even when schemas stay unchanged, **policies** or class guarantees evolve—creating a parallel versioning dimension.

For example, <code>DatabaseClaim class=standard</code> may evolve across:

| Product contract version | Backup expectation | Network baseline | Impact |
| --- | --- | --- | --- |
| Standard v1 | Backup per policy v1 | Private profile v1 | Previously provisioned resources |
| Standard v2 | Upgraded backup profile | Private profile v2 | May require migration/reconciliation |
| Standard v3 | Additional recovery criteria | Tighter least privilege | Must verify backend capabilities |

These versions are **illustrative** and do not assign concrete SLAs or retention numbers absent product decisions.

### 17.1. Pinned vs. Continuously Managed?

Options:

- **Pinned class revision:** resources retain creation-time contract versions.
- **Continuously managed:** controllers converge resources onto newer policies via defined rollouts.
- **Approval-gated:** changes impacting data, cost, or downtime await owner approval.

In all three, record **effective/policy revision** and track whether backends confirmed the new revision. When policies shift without desired spec changes, checking only <code>observedGeneration</code> is insufficient.

### 17.2. Never Equate Provider Capabilities with Service Contracts

Both Provider A and B offering “automated backups” does not guarantee identical restore behavior. Whenever swapping adapters or backends, run conformance tests against the **published product contract**, not merely matching schema fields.

## 18. Managing Version Lifecycles

Never treat versioning as simply naming something <code>v2</code>. It is a **product lifecycle** with release dates, support windows, and clear owners.

### 18.1. Version States

Use clear stages:

- **Preview:** experimental, scoped by tenant/class, no full stability guarantee.
- **Supported:** documented, tested, and backed by support routes.
- **Deprecated:** remains functional during transition window, discouraged for new adoption.
- **Retired:** no longer served; paired with archiving/migration paths.

“Deprecated” does not mean “already broken”. While v1 remains served, keep testing committed behaviors or publish exact remaining limits.

### 18.2. Publication Policy

Every breaking change should include:

1. **Rationale** and product benefits.
2. **Impacted scope:** which kinds, fields, clients, templates, SDKs, and tenants.
3. **v1/v2 comparison:** structure, defaults, enums, statuses, errors, semantics.
4. **Migration guide/codemod** with before/after examples.
5. **Support schedule:** timelines, warning milestones, contacts.
6. **Detection of un-migrated clients** and support channels.
7. **Rollback/forward-fix plan** and downgrade risks.
8. **Runbooks** for converter errors or non-converging resources.

Never pick arbitrary universal EOL dates for every product. Base support policies on usage telemetry, criticality, operational capacity, and organizational decisions.

### 18.3. Notifying the Right Stakeholders

For shared logical resources, schema changes can impact producers, consumers, and operators. Use the catalog graph to find teams using topics/queues, event contract owners, and support routes. Notifying only the broker owner misses business consumers.

## 19. Telemetry: Knowing When a Version Can Safely Retire

To avoid guessing that “nobody uses v1 anymore,” measure reality:

| Metric | Meaning |
| --- | --- |
| Requests by apiVersion, client identity, endpoint | Which clients still send v1 |
| Resource counts by stored/served version | How much data remains to migrate |
| Conversion success/failure by reason | Which fields block upgrades |
| Unknown/unsupported field errors | Which clients need guidance |
| Version-specific operation failures | Version bugs vs. provider issues |
| Contract test coverage | Which resource/consumer types are tested |
| Status/Ready semantic errors | Whether clients misread readiness |
| Migration dry-run blockers | Records needing owner decisions |
| Deprecated version usage trend | Migration burn-down progress |
| Migration-related support tickets | Developer friction |

Tie telemetry to **team/service identity** where appropriate without collecting secrets or sensitive data. Raw migration request logs can expose credentials/payloads; apply retention, sampling, and access controls.

### 19.1. Never Rely Solely on Total Request Counts

A v1 client deploying to production once a quarter might show zero requests during a one-week sample yet remain business-critical. Pair request telemetry with **repo/manifest inventories**, owner reviews, and critical service release calendars before retiring v1.

### 19.2. Measure Experience, Not Just Conversion Percentage

If 99% of manifests auto-convert while the remaining 1% are critical production databases, the rollout is not done. Track time to migrate, manual-intervention rates, false policy rejections, blocked deployments, debugging time, and developer satisfaction.

## 20. Architecture Decision: When Do You Need v2 Instead of Adding a Field?

Not every change warrants bumping the major version. Decision flow:

~~~mermaid
flowchart TD
    CHANGE["Proposed data model change"] --> SEM{"Changes semantics or removes old fields?"}
    SEM -->|"Yes"| VERSION["New version or explicit migration"]
    SEM -->|"No"| STRICT{"Can existing clients tolerate the change?"}
    STRICT -->|"No / Unclear"| TEST["Test clients and extend controllably"]
    TEST --> DECIDE{"Can compatibility be preserved?"}
    DECIDE -->|"No"| VERSION
    DECIDE -->|"Yes"| ADD["Additive change in current version"]
    STRICT -->|"Yes"| ADD
    ADD --> CONFORM["Schema + contract + policy tests"]
    VERSION --> CONFORM
    CONFORM --> ROLL["Expand → Migrate → Verify → Contract"]
~~~

Adding an optional response field permitted by the client contract can stay on v1. Changing <code>sizeGiB</code> from “exact” to “minimum” or redefining <code>Ready</code> must be treated as a breaking change even if the JSON shape stays untouched.

### 20.1. Schema Pull Request Review Checklist

- Are affected consumers/producers and support tiers identified?
- Does the new field belong to user spec, platform effective, or controller status?
- Are required/optional/null/default behaviors documented?
- Does it affect engine, region, IAM, retention, quotas, or cost?
- Do existing v1 manifests still parse and converge properly?
- Can v2 resources down-convert? If not, what error returns?
- Are canonical IDs, owners, refs, and bindings preserved?
- Do phases, Ready, errors, or retryability semantics shift?
- Are conversion/round-trip tests and golden fixtures included?
- Are rollout, rollback, telemetry, communication, and support plans ready?
- Do any backends fail to satisfy the new service contract?
- Are security, data governance, or data owner approvals required?

## 21. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating field changes as internal refactors | Breaks legacy CI and manifests | Govern public schemas as product contracts |
| Keeping field name while changing meaning | Silent wrong behavior, data loss | Semantic versioning or explicit migrations |
| Adding required field with no default/migration | Old clients rejected | Expand first and preserve compatibility |
| Silently changing defaults | Same manifest behaves differently | Pin defaults/versions and publish notices |
| Always ignoring unknown fields | Hides typos, drops constraints | Strict request parsing with field-aware errors |
| Rejecting all unknown response fields in clients | Old clients crash on new metadata | Bounded tolerant readers |
| Auto-down-converting every v2 resource to v1 | Loses critical features/data | Reject lossy projections |
| Using provider ID as resource ID | Backend moves sever references | Stable canonical identities |
| Guessing default owners on schema changes | Broken governance, privilege escalation | Verify refs or require owner review |
| Conflating schema version and generation | Misinterprets status for stale revisions | Separate fields, explicit semantics |
| Not versioning policies/classes | Behavior shifts untraceably | Effective revisions and policyVersion |
| Testing JSON Schema only | Breaks semantic compatibility | Contract/behavior/conformance tests |
| Migrating registry and live resources simultaneously | Unbounded blast radius | Separate metadata migrations from infra changes |
| Skipping dry-runs or checkpoints | Hard recovery on failure | Batches, idempotency, audits, rollback envelopes |
| Dropping v1 the day v2 launches | Breaks older templates/CLIs | Expand/migrate/contract backed by telemetry |
| Judging EOL by one quiet week of v1 traffic | Breaks monthly/quarterly jobs | Combine inventories with owner reviews |
| Parsing error messages in clients | Localization breaks automation | Stable, versioned error codes |
| Ignoring shared consumer graphs | Event/topic edits break other services | Traverse dependencies and notify consumers |

## 22. Practice: Upgrading DatabaseClaim from v1 to v2

**Context:** an organization holds 150 v1 DatabaseClaim manifests across repositories. V1 used <code>sizeGiB</code>, <code>tier</code>, and <code>engineVersion</code>; the platform team wants to migrate to v2 with <code>capacity.minimumStorageGiB</code>, <code>class</code>, <code>engine.majorVersion</code>, plus classification and consumerRefs. Several production databases store confidential data. New templates emit v2, while a legacy CLI still sends v1.

### 22.1. Task A — Classifying Changes

1. For each v1/v2 field pair, classify whether it is a rename, type change, semantic shift, or field addition.
2. Assume v1 <code>sizeGiB</code> meant minimum. Write the v2 mapping and a property test.
3. Suppose some older clients sent <code>engineVersion: "16.2"</code>. Why must you not silently truncate to <code>16</code>?
4. Why must you not default all unlabelled resources to <code>classification=internal</code>?
5. Propose how to populate consumer lists when v1 only has provider endpoints/ACLs.
6. Identify when converters must return <code>MIGRATION_INPUT_REQUIRED</code> vs. <code>LOSSY_CONVERSION_UNSUPPORTED</code>.

### 22.2. Task B — Designing APIs and Conversion

1. Diagram **v1/v2 API → converter → canonical store → controller/adapter**.
2. Write the error response for a v1 manifest unconvertible because classification is unverified.
3. Explain how to preserve canonical IDs and owners across v1 and v2 reads.
4. Design handling when a v1 client attempts to edit a resource using v2-exclusive features.
5. Define how v1 backup defaults are preserved while v2 policies govern new resources.
6. Explain how to keep <code>Ready</code> accurate when effective policies change independently of desired generation.

### 22.3. Task C — Rollout and Testing

1. Draft an expand/migrate/verify/contract plan covering clients, templates, and the registry.
2. Design a dry-run report counting lossless, owner-review-needed, and unconvertible resources.
3. Write at least 8 tests covering round-trips, negative conversion, security, bindings, lifecycle, and status.
4. Define checkpoints/backups and batch limits for production.
5. Propose a rollback path if canonical v2 already holds data unrepresentable in v1.
6. Pick 4 metrics to decide when v1 can retire safely.

### 22.4. Reference Approach

**Mapping:** <code>sizeGiB</code> → <code>capacity.minimumStorageGiB</code> once minimum semantics are verified; <code>tier</code> → <code>class</code> where product contracts match; <code>engineVersion</code> → <code>engine.majorVersion</code> for major-only strings. Full strings like <code>16.2</code> require explicit policy rather than arbitrary truncation.

**Classification and consumers:** read from verified records; if missing, request confirmation or keep status incomplete rather than guessing bindings. Where pre-migration approval is required, never mark Ready/migrated without evidence.

**Architecture:** both v1 and v2 APIs target a canonical model; responses are version-aware and return explicit errors if v1 cannot represent v2. Logical IDs, owners, environments, and policy boundaries stay preserved.

**Rollout:** deploy converters/registry first, enable v2 behind feature gates, run non-production dry-runs/canaries, upgrade templates/CLI, migrate in checkpointed batches, verify production, track v1 usage, and announce deprecation. Sunset v1 only after confirming critical clients have moved.

**Tests:** round-trip, legacy fixtures, default preservation, rejection of lossy conversions, permission/tenant isolation, canonical ID stability, binding access parity, provider no-duplicate guarantees, Ready conditions, and stale generation checks.

**Metrics:** v1 requests by client, remaining v1 manifests by owner, conversion blockers by reason, and migration-related tickets or deployment failures.

## 23. Self-Check Questions

**Question 1.** Does <code>apiVersion=v2</code> mean a resource is at <code>generation=2</code>?  
**Answer:** No. Schema version and desired generation are independent.

**Question 2.** Is adding an optional field always backward compatible?  
**Answer:** Not guaranteed. Clients may be strict, defaults can alter semantics, and older tooling might reject unfamiliar fields.

**Question 3.** Is changing <code>sizeGiB</code> to <code>minimumStorageGiB</code> just a rename?  
**Answer:** Only if v1 already meant minimum; if v1 meant exact size, it is a semantic change.

**Question 4.** Can converters downgrade classification to make migrations pass?  
**Answer:** No. Rely on verified sources and data governance policies.

**Question 5.** Must a v1 client be able to edit a v2 resource using v2-only features?  
**Answer:** No. Return clear errors or an upgrade workflow; never silently drop features.

**Question 6.** Does switching cloud backends always require bumping the major API version?  
**Answer:** No, provided the developer-facing contract holds and adapters fulfill it completely.

**Question 7.** Why run round-trip tests?  
**Answer:** To verify conversions back and forth preserve semantics and data within the supported subset.

**Question 8.** Can changing default retention while keeping JSON Schema identical break compatibility?  
**Answer:** Yes. Retention behavior directly impacts consumers and stored data.

**Question 9.** The API returns HTTP 202 for a migration request; can v1 storage be deleted yet?  
**Answer:** No. Wait for operation completion and post-migration validation.

**Question 10.** Is 7 days of zero v1 requests enough to declare EOL?  
**Answer:** No. Check inventories, periodic jobs, and owner reviews.

**Question 11.** When a resource shifts representation from v1 to v2, should its canonical ID change?  
**Answer:** No, if it remains the same logical resource; physical instance migrations are separate.

**Question 12.** Should SDKs branch retry logic on error message text?  
**Answer:** No. Use published error codes and retry semantics.

**Question 13.** What if the meaning of status <code>Ready</code> changes?  
**Answer:** It can be a breaking semantic change requiring versioning, migration, and tests.

**Question 14.** Does schema migration always upgrade the database engine?  
**Answer:** No. Migrating metadata representation is distinct from modifying live infrastructure.

**Question 15.** Why shouldn't an API immediately delete v1 once v2 ships?  
**Answer:** Existing clients, templates, and CI pipelines still depend on v1; follow expand–migrate–verify–contract.

## 24. Schema Change Completion Checklist

A schema change is ready to roll out when:

- [ ] Product/API owners confirm scope, consumers, and change classification.
- [ ] v1/v2 schemas and field semantics are documented.
- [ ] Defaults, enums, unknown/null/required behaviors are defined.
- [ ] Converters preserve canonical IDs, scopes, owners, and permissions.
- [ ] Lossless, needs-review, and unrepresentable cases are classified.
- [ ] API responses, statuses, phases, and error codes remain contract-compliant.
- [ ] Policy/default/service-class revisions are tracked.
- [ ] Golden fixtures, conversion tests, round-trip, negative, and conformance tests pass.
- [ ] Dry-runs, backups/checkpoints, concurrency/idempotency, and audits are in place.
- [ ] Canary, feature gates, and rollback/forward-fix plans are ready.
- [ ] Upgrade guidance exists for portal, CLI, SDK, templates, and CI validation.
- [ ] Usage telemetry, owner action lists, and deprecation schedules are established.
- [ ] Support routes/runbooks cover migration failures.
- [ ] Completion is not claimed until readback/observations and tests pass.

## 25. Key Takeaways

**Schema versioning is contract governance for your platform product.** The goal is neither freezing every old field forever nor minting <code>v2</code> for every minor addition. The goal is letting developers, templates, automation, and controllers **keep interpreting the same resource accurately** while the platform expands capabilities, policies, and provider implementations.

A durable strategy separates **apiVersion**, **product policy revision**, **resource generation**, **canonical identity**, and **observed state**; applies semantic-checking conversions; rolls out via **expand → migrate → verify → contract**; and tests syntax alongside behavior, permissions, bindings, and readiness.

When the service catalog preserves IDs and relationships, templates offer clear upgrade paths, self-service APIs uphold contracts, and guardrails are never quietly weakened, an IDP can evolve without dumping migration costs onto every development team. Controlled evolution is essential to operating an **Internal Developer Platform as a trustworthy internal product**.
