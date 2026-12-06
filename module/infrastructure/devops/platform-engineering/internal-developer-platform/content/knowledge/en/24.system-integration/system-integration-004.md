# Versioning Integration Contracts and Checking Compatibility

An **Internal Developer Platform (IDP)** helps developers create services, provision resources, and deploy via standard *golden paths*. The portal sends requests to the self-service API; workflows call Git, CI, Kubernetes, cloud, and service catalog adapters; webhooks or events report progress; verifiers read actual resources to confirm completion. Those components **are never deployed and upgraded in absolute lockstep**: a job might wait days for approval, event consumers might lag by hours, a provider SDK might change error types, and another team might still be running an older CLI version.

Without an **integration contract versioning** strategy, seemingly minor changes can cause systems to report wrong outcomes. For example, previously `status=SUCCEEDED` meant only that the provider accepted the request; a new version uses it to mean the database is `READY`. Even though the JSON payload stays unchanged, older consumers might stop polling prematurely or delete data based on an inaccurate state. Conversely, a new consumer requiring an added `resourceUid` field cannot read older events sitting in the broker without a compatibility path.

This lesson belongs to the **System Integration** chapter, module `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`. The goal is to design an IDP **as an internal product**: its service catalog, templates, self-service API, policy guardrails, operational mechanisms, and developer experience metrics can evolve without breaking contracts between producers, consumers, adapters, and durably persisted asynchronous jobs.

**Core message:** compatibility is not merely "JSON still parses." You must verify **schemas, semantics, behavior, permissions, side effects, history, and user experience**, while knowing exactly *which version each consumer is running*.

## 1. What Is an Integration Contract and Who Depends on It?

An *integration contract* describes **what both sides can rely on** when exchanging data or performing an action. It typically includes:

| Contract Component | Example in an IDP | What Consumers Rely On |
| --- | --- | --- |
| Request schema | `POST /v1/services`, `serviceId`, `templateRef` | Which fields are required, how they are validated |
| Response schema | `operationId`, `status`, `links` | What the client uses to track an operation |
| State semantics | `ACCEPTED`, `APPLIED`, `READY` | Which milestones are reached and which are not |
| Error taxonomy | `INVALID_INPUT`, `POLICY_DENIED`, `TRANSIENT` | Whether to retry or ask the user to fix input |
| Identity and scope | `tenantId`, `serviceId`, `environment` | Avoiding cross-tenant resource/owner confusion |
| Idempotency | `Idempotency-Key` / `operationKey` | Whether resending creates duplicate resources |
| Authorization | Policy/approval, workload identity | Which resources calls are permitted against |
| Ordering/version | `desiredRevision`, `aggregateRevision` | Within what scope events can be compared |
| Temporal behavior | Timeouts, retry windows, deadlines | When results may arrive and when to intervene |
| Side effects | Create, patch, delete, compensation | Which actions actually occur |
| Event delivery | Dedup keys, ACKs, replay, retention | Whether messages can repeat or be missed |
| Evidence and completion | UID, revision, `observedAt`, readiness | What conditions prove a job succeeded |

Common consumers include:

- Developer portal and CLI.
- Workflows/orchestrators and jobs saved in durable stores.
- Git/CI/Kubernetes/cloud adapters.
- Service catalog, resource inventory, search index, analytics, and policy engine.
- Webhook handlers and event broker consumers.
- Runbooks, dashboards, cleanup automation, and audit systems.

**A contract is more than an OpenAPI file.** OpenAPI describes HTTP interfaces well, yet does not automatically express retry side effects, provider consistency levels, per-attribute authority, or whether `202 Accepted` means a resource is already Ready.

## 2. Four Layers of Compatibility to Check Independently

A change is safe only when all relevant layers are examined:

| Layer | Question | Potentially Breaking Example |
| --- | --- | --- |
| **Syntactic/schema compatibility** | Can payloads still be read/written? | Changing `resourceId` from string to object without conversion |
| **Semantic compatibility** | Do the same fields still mean the same thing? | Changing `READY` from "provider available" to "endpoint healthy" |
| **Behavioral/temporal compatibility** | Do timing, errors, retries, ordering hold as promised? | API previously returned 201 post-commit, later returns 202 pre-durable-commit |
| **Security/policy compatibility** | Are permissions and bounds preserved or tightened properly? | Adapter v2 accepts `cloudAccountId` from client and runs with admin credentials |

Some changes also affect **operational compatibility**: logs, metric labels, quota keys, trace IDs, runbooks, backpressure models, and rollback procedures. For instance, adding a `VERIFYING` enum is a schema change expressible in both v1 and v2, yet an older consumer using `default: SUCCEEDED` for unknown values will trigger false successes.

### Example of a Seemingly "Additive" Yet Unsafe Change

In v1:
~~~json
{
  "operationId": "op-71",
  "status": "SUCCEEDED"
}
~~~

In v2:
~~~json
{
  "operationId": "op-71",
  "status": "SUCCEEDED",
  "readiness": "PROVISIONING"
}
~~~

If v1 defined `SUCCEEDED` as "resource is usable," then v2 returning `SUCCEEDED` when the provider merely accepted the command **broke semantic compatibility** despite only adding a field. A better approach is preserving v1's meaning or introducing a new versioned state/completion contract while clearly teaching consumers `SUBMITTED` vs. `READY`.

## 3. Backward, Forward, and Full Compatibility: Always State the Perspective

Compatibility terms cause confusion unless **who reads and who writes** is stated. In this lesson:

- **Backward compatibility (new reader reads old data):** a v-new consumer still reads payloads/events created by a v-old producer.
- **Forward compatibility (old reader reads new data):** a v-old consumer still safely handles payloads/events created by a v-new producer.
- **Full compatibility:** satisfies both directions across specific committed versions.

These are **definitional conventions for this lesson**; some schema registries or products label "backward" relative to writer/reader schema versions differently. Therefore, in design and testing, always **specify producer version → consumer version** rather than writing just "BACKWARD=PASS."

| Sent Data | Old Consumer | New Consumer | Meaning |
| --- | --- | --- | --- |
| v1 event | Natural old phase | **Must be readable** for backward | Rolling upgrade consumers before producers |
| v2 event | **Must be safe** for forward | Natural new phase | New producer coexists with old consumers |
| Historical/replay event | Must handle per that event's contract | **Must be readable** if replay supported | Rebuilding projections after outage |

**Parse compatibility does not equal safe compatibility.** An older consumer might parse a v2 event by ignoring unknown fields, yet if v2 changed authority, retention, or `DELETE` semantics, "parsed successfully" does not prove safety.

### Three Practical Questions

1. If we deploy the **new consumer first**, can it read records/events saved yesterday?
2. If we deploy the **new producer first**, do older consumers handle both **new fields and new semantics** safely?
3. If we roll back a component after v2 data has been written, does the v1 component still operate or degrade in a controlled way?

If any answer is unclear, use phased rollouts or separate versions/coexistence rather than releasing simultaneously.

## 4. Classifying Changes: Additive, Behavioral, Breaking, and Security-Critical

| Change | Potentially Compatible? | Risks to Verify |
| --- | --- | --- |
| Add **optional** response field; consumers ignore unknown fields | Usually yes | Do not use new field to alter meaning of old fields |
| Add optional request field with behavior-preserving default | Usually yes | Default is approved; does not open public network |
| Add required field to request | Usually breaking for old clients | Old clients omit it and get rejected |
| Add required field to response | New readers may fail reading old payloads | Backfill/default/migration for event replay |
| Change field type, remove, or rename | Usually breaking | Needs dual-read/aliases/new version |
| Change currency or time unit semantics | Semantically breaking | Is 1000 still milliseconds or seconds? |
| Add status enum value | Can break exhaustive consumers | Unknown enum handling and safe fallbacks |
| Change error code/retryability | Can break behavior | Retry storms or premature job halts |
| Change endpoint/path/header version | Usually breaking without old route | SDKs/CLIs still pinned to old version |
| Add new permission check | Can leave old workflows `BLOCKED` | Reapproval and scope-upgrade paths |
| Expand default permissions | **Security risk** | Never treat "backward-compatible" as sufficient justification |
| Change idempotency scope/TTL | Breaking for long retries | Duplicate resources after timeout/re-drive |
| Change event partition key | Breaks ordering and replay assumptions | Consumers may see out-of-order events |
| Change `READY` completion contract | Semantically breaking | False success and wrong SLOs |
| Swap provider/adapter behind port | Maybe or maybe not | Capabilities, rates, consistency, owner mapping |

**SemVer alone does not prove safety.** It is useful only when an organization clearly defines its public API surface and what counts as breaking. A `2.0.0` release still needs contract tests; a `1.2.4` patch can still break consumers if enum semantics shift.

## 5. Which IDP Boundaries Need Versioning?

Versions should be managed per independent boundary:

| Boundary | What Should Be Versioned | Example |
| --- | --- | --- |
| Self-service REST API | API major/version scheme | `/v1/services`, `/v2/services` |
| OpenAPI/JSON schema | Spec revision, schema ID/hash | Release contract artifact |
| Events/webhooks | Event type/version, source contract | `platform.service.registered.v2` or `eventVersion: 2` |
| Platform adapter port | Interface/DTO contract version | `DatabaseProvisioningPort v2` |
| Provider API/SDK | Supported vendor API/SDK version | Versioned adapter mapping |
| Golden-path template | Template revision/commit | `http-service@3.1.0` |
| Workflow definition | Workflow implementation/version | `create-service-v4` |
| Completion policy | Semantic policy version | `DATABASE_READY_V2` |
| Resource profile | Mapping/capability version | `postgres-small-v3` |
| Policy/approval | Policy decision/version | `deploy-prod-policy-r12` |
| Desired deployment | Per service/environment generation | `release-143` |

Do not lump everything into a single `platformVersion=9` assuming everything changes together. Portal v2 can call API v1; workflow v4 can require database adapter port v2; a newer provider SDK can still implement the same platform contract if **semantics** are preserved.

### Choosing Where to Represent Versions

- **Path:** `/v1/services` and `/v2/services` are easy to route; old routes must be maintained for the committed support window.
- **Header/media type:** flexible for content negotiation, though caches/SDKs/debugging need clear governance.
- **Schema ID in events:** lets consumers and DLQs decode stored payloads.
- **Version in workflow state:** allows resuming jobs using original semantics.
- **Adapter registry/capability declaration:** selects implementations supporting the contract requested by the workflow.

Avoid letting clients specify conflicting versions in multiple places without precedence; each boundary needs **one clear negotiation and error strategy**.

## 6. REST API Versioning: Preserving Behavior Developers Rely On

A self-service API can publish:

~~~http
POST /v1/services HTTP/1.1
Authorization: Bearer <user-token>
Idempotency-Key: create-orders-71
Content-Type: application/json

{
  "serviceId": "orders-api",
  "templateRef": "http-service@3.1",
  "environment": "dev"
}
~~~

Under this contract:
1. `tenant/owner/account` must be resolved from identity/catalog/policy; never trust self-declared client values.
2. API validates request, authz, quota, and idempotency.
3. If work is long-running, commit a durable operation and return `202 Accepted` with `Location`.
4. Error codes and retryability must be documented; `429`/`503` include proper backoff guidance.
5. `GET /v1/operations/{id}` exposes sufficient status/correlation for developers to track.
6. Never shift `202` from "accepted" to "worker completed everything" or vice versa.

Suppose v2 wants to add deployment region/profile:

~~~json
{
  "serviceId": "orders-api",
  "templateRef": "http-service@3.1",
  "environment": "dev",
  "deploymentProfile": "regional-dev"
}
~~~

If `deploymentProfile` is optional and omitting it provisions the **exact same approved configuration as v1**, v1 can stay intact. However, if v2 mandates selecting a profile to avoid risky regions, that is a validation/behavior change needing a new version or explicit migration.

### A New Version Never Automatically Grants New Privileges

A v2 API must not let callers specify `cloudAccountId=production-admin` merely to support multiple providers. Platform contracts accept **valid intents** (`environment=production`, `profile=ha`), while account mapping stays governed by catalog/policy.

## 7. OpenAPI / JSON Schema: Illustrating Requests and Evolution

An abbreviated OpenAPI v1 contract:

~~~yaml
openapi: 3.1.0
info:
  title: IDP Self-service API
  version: 1.0.0
paths:
  /v1/services:
    post:
      operationId: createService
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [serviceId, templateRef, environment]
              properties:
                serviceId:
                  type: string
                  minLength: 1
                templateRef:
                  type: string
                environment:
                  type: string
                  enum: [dev, staging, production]
      responses:
        '202':
          description: Durable operation accepted; resource is not necessarily ready
          headers:
            Location:
              schema:
                type: string
          content:
            application/json:
              schema:
                type: object
                required: [operationId, status]
                properties:
                  operationId: {type: string}
                  status:
                    type: string
                    enum: [ACCEPTED, RUNNING, VERIFYING, SUCCEEDED, FAILED]
~~~

This schema **illustrates** only part of a contract; real implementations need security schemes, responses for 400/403/409/422/429/503, operation status endpoints, idempotency semantics, pagination where needed, and policies. In OpenAPI 3.1, schemas align closely with JSON Schema 2020-12, though code-generation tools vary—verify against your actual toolchain.

### Do Not Assume `additionalProperties: false` Is Always Good

For request payloads, rejecting unknown fields stops clients from smuggling raw provider commands into the IDP. For **responses/events** where consumers expect forward-compatible extensions, a strictly closed parser turns adding optional fields into a breaking change.

Balanced approach:
- Requests: strictly validate fields affecting policy and permissions.
- Responses: clients tolerate and ignore fields **unrelated to safety decisions**, while strictly validating required fields.
- Events: enforce schemas/versions and field-addition rules; when unknown fields change security behavior, never silently ignore them.
- Provider extension payloads: isolated namespace/schema, with policy always overriding extensions.

**Open vs. closed schemas are a threat-model and compatibility decision**, not a blanket flag.

## 8. Enums and States: Small Changes That Can Be Very Dangerous

Suppose v1 defines:
~~~typescript
type OperationStatus = "ACCEPTED" | "RUNNING" | "SUCCEEDED" | "FAILED";
~~~

V2 adds:
~~~typescript
type OperationStatusV2 =
  | "ACCEPTED"
  | "RUNNING"
  | "VERIFYING"
  | "WAITING_APPROVAL"
  | "SUCCEEDED"
  | "FAILED";
~~~

A v1 client using an exhaustive switch that throws on `VERIFYING` may crash page rendering. Worse, a client using `default: return true` will **falsely report completion**. Consumer designs must document unknown-enum policies:

~~~typescript
function renderSafeStatus(status: string): string {
  switch (status) {
    case "SUCCEEDED":
      return "Completed per completion contract";
    case "FAILED":
      return "Failed";
    case "ACCEPTED":
    case "RUNNING":
      return "In progress";
    default:
      // Never infer success or authorization.
      return "Unknown - recheck status";
  }
}
~~~

If a consumer decides privileged actions like cleanup, unknown statuses must **fail closed**; never auto-delete resources because an enum value is unrecognized. Never promise forward compatibility via "ignore unknown values" when those values can affect permissions.

### Readiness Contracts Need Their Own Version

Database `READY` in v1 might mean only provider state `AVAILABLE`; golden path v2 requires secret bindings/networking/connectivity. Set `completionPolicy=DATABASE_READY_V2` and mark success only once full evidence passes. Jobs completed under v1 retain their history; never rewrite "v1 never succeeded" when v2 policy rolls out.

## 9. Errors, Retries, Timeouts, and Idempotency Are Part of the Contract

Changing a mapper from `429 → INVALID_INPUT` stops clients from retrying even though the provider is rate-limiting. Conversely, turning `403 POLICY_DENIED` into `TRANSIENT` triggers retry storms, burns quota, and masks authorization issues.

| Change | Risk | Required Verification |
| --- | --- | --- |
| Changing `RESOURCE_CONFLICT` to `TRANSIENT` | Blind write retries into another team's resource | Error classification/owner tests |
| Changing `Retry-After` semantics | Clients retry too early or too late | Parse seconds/dates, upper bounds |
| Quietly raising SDK retries from 0 to 3 | Multiplies requests outside workflow budget | Attempt accounting and rate tests |
| Changing idempotency key scope | Duplicate databases after re-drive | Same-key/same-payload tests |
| Shortening idempotency token TTL | Jobs awaiting long approvals risk duplicates | Cross-version historical retry tests |
| Changing `CreateDatabase` timeout | Unknown outcomes increase | Durable verification path |
| Changing `202` to `201` while job still waits | Consumers assume resource is ready | Completion semantic contract |
| Changing `403` cause for workload RBAC | Clients ask wrong person for access | Distinguish policy denial from platform defect |

**Idempotency works at two levels:** at the self-service API, same key+payload returns the existing operation while differing payloads conflict; at provider side effects, the same business intent must never create two resources or must transition `UNKNOWN_OUTCOME → VERIFYING`. New versions must preserve these guarantees across retries and crashes.

## 10. Versioning Event and Webhook Contracts

Webhooks from Git/CI/cloud come from external parties; internal IDP events may be emitted by the catalog, workflows, or resource inventory. Both require version management, though **schema change authority differs**:

| Source | Who Controls Schema | How to Handle Changes |
| --- | --- | --- |
| Git/CI/provider webhooks | External vendor | Version-aware adapter decoders, feature detection, provider sandboxes, and API read fallbacks |
| IDP domain events | Domain/contract owning team | Schema review, compatibility CI, outbox, and consumer tests |
| Kubernetes watch/status | Kubernetes API and controllers | API version mapping, list/watch/relist, verify conditions |
| Identity/SCIM events | Identity provider/directory | Verify authoritative source, account mapping, and revocation |
| Portal subscriptions/notifications | IDP backend | Client tolerance, unknown states, and version negotiation |

Example event envelope:

~~~json
{
  "eventId": "evt-101",
  "eventType": "platform.database.ready",
  "eventVersion": 2,
  "schemaId": "platform.database.ready.v2",
  "producer": "idp-provisioning",
  "tenantId": "tenant-a",
  "aggregateId": "tenant-a/orders-api/dev/db",
  "aggregateRevision": 17,
  "occurredAt": "2026-12-01T09:30:00Z",
  "correlationId": "corr-op-71",
  "data": {
    "resourceId": "db-uid-17",
    "accountRef": "cloud-dev-a",
    "completionPolicy": "DATABASE_READY_V2",
    "evidenceRef": "evidence-71"
  }
}
~~~

Illustrative data; never include raw tokens, secrets, database passwords, or full provider responses in events. Version and schema IDs enable consumers to replay history without guessing schemas by timestamp.

## 11. Rules for Evolving Event Schemas

Suppose `ServiceRegistered` v1 is:

~~~json
{
  "eventType": "platform.service.registered",
  "eventVersion": 1,
  "serviceId": "orders-api",
  "ownerTeamId": "team-payments"
}
~~~

V2 adds `catalogRevision`:

~~~json
{
  "eventType": "platform.service.registered",
  "eventVersion": 2,
  "serviceId": "orders-api",
  "ownerTeamId": "team-payments",
  "catalogRevision": "cat-r41"
}
~~~

Adding a field can be:
- **Forward-safe** if v1 consumers ignore unknown fields and do not need revision to make safe decisions.
- **Backward-safe** if v2 consumers handle v1 events lacking revision via read-authority/resync rather than assuming revision 0.
- **Unsafe** if v2 consumers require `catalogRevision` to block stale owners yet treat missing fields in v1 as the newest revision.

For events carrying security or lifecycle semantics, introduce a **new event type/major version**, run v1 and v2 consumer adapters concurrently, or migrate projections rather than forcing v1 consumers to interpret new truths by dropping fields.

### Never Change Event IDs on Redelivery

An outbox relay may republish the same event after restarting. Keep a **stable event ID for the same committed event** for consumer deduplication; never generate a new event ID per publish attempt, or inbox dedup breaks.

## 12. Ordering, Replay, and Event Retention Across Versions

An event may be replayed months later to rebuild catalog projections after schemas and consumers have upgraded. Assumptions to verify:

- Brokers may guarantee ordering per partition/message group, **never globally**.
- Changing partition keys from `serviceId` to `tenantId/serviceId` shifts entity events across partitions; plan transitions and offsets.
- Event IDs used for dedup must stay stable across relays/replays.
- `aggregateRevision` compares only within its authority/aggregate; Git commit SHAs have no string ordering.
- New consumers must read all event versions still in retention or rebuild from authoritative state.
- Replays must block duplicate side effects; projection consumers can rebuild, whereas email/cloud creation must never re-fire as if first time.

~~~mermaid
sequenceDiagram
    participant P as Producer v2
    participant B as Event broker
    participant C1 as Consumer v1
    participant C2 as Consumer v2
    participant A as Authoritative source

    P->>B: Event v2 with fixed eventId
    B-->>C1: v2 event
    C1->>C1: If understood: apply safely; else: quarantine/defer
    B-->>C2: v2 event
    C2->>A: Re-read authority if revision unclear
    A-->>C2: Current state
    C2->>C2: Conditional projection update
~~~

**Quarantining** beats "default success" for events a consumer does not understand, provided alerts, DLQs, runbooks, and SLOs exist so unknown events never pile up indefinitely.

## 13. Schema Registries and AsyncAPI Are Tools, Not Guarantees

For large event systems, **schema registries** and **AsyncAPI** help manage contracts:

- Event/topic/channel names, payload schemas, versions, and owners.
- Per-subject/type compatibility policies.
- Producer publish-time validation rules.
- Consumer schemas/test fixtures, sample payloads, and retention.
- Topic authorization, sensitive data rules, and partition keys.
- Changelogs/deprecations and contract-to-implementation mappings.

However, schema tools cannot know:
- Whether a new status will cause cleanup to delete the wrong resource.
- Whether a new `region` field violates data residency.
- Whether 3 retries in a new adapter will breach provider rate limits.
- Whether `READY` in v2 still meets v1's completion policy.
- Whether service catalog ownership authority changed.

Thus **schema compatibility checkers are only one layer**. Pair them with semantic/behavioral tests and security reviews.

## 14. Adapter Ports and Provider SDKs: Stabilize the Platform, Swap Vendors

An IDP's standard integration path usually looks like:
~~~mermaid
flowchart LR
    WF["Workflow v4"] --> PORT["Platform port: DatabaseProvisioning v2"]
    PORT --> A["Provider A adapter"]
    PORT --> B["Provider B adapter"]
    A --> SDK1["Provider A SDK/API version X"]
    B --> SDK2["Provider B SDK/API version Y"]
    SDK1 --> CLOUD1["Cloud A"]
    SDK2 --> CLOUD2["Cloud B"]
~~~

**A port is an IDP promise**, not just a function signature. Two adapters implementing the same port must uphold:
- Governed scope/owner/account mapping.
- Stable operation keys/idempotency semantics.
- Consistent meanings for `ACCEPTED/APPLIED/UNKNOWN_OUTCOME`.
- Resource observation and readiness checks per completion policy.
- Error categories/retryability that respect policy.
- Explicit capability flags for unsupported provider features.
- Bounded deadlines/concurrency/rates.

Therefore, **upgrading a provider SDK does not force a major port bump** if the adapter preserves the contract and passes conformance tests. Conversely, a "signature-unchanged" adapter edit returning `APPLIED` before the resource exists is a semantic breaking change.

### Capability Version Matrix

| Capability | Adapter A | Adapter B | Workflow Requirement |
| --- | --- | --- | --- |
| Idempotent create token | Yes per provider contract | No; uses stable name + observe | No duplicate side effects or stays VERIFYING |
| Observable readiness | Status API | Resource state | Mandatory for `DATABASE_READY_V2` |
| Snapshot before delete | Yes | No | Mandatory for retention-enforced environments |
| Optimistic update precondition | ETag | Serial writer only | Workflow must respect guarantee limits |
| Private network profile | Yes | Yes, different mapping | Satisfy policy; never fall back to public |

Illustrative table; makes no claims about specific vendors. If an adapter lacks a required capability, return `UNSUPPORTED_CAPABILITY` or pick an alternate provider/path—never silently ignore.

## 15. Asynchronous Jobs Outlive Running Code Versions

This is a major IDP risk. A `CreateService` workflow might unfold as:

~~~text
Day 1: API v1 accepts job, workflow v2 starts, adapter port v1
Day 1: Repo created and pipeline configured
Day 2: Job awaits production approval
Day 3: Workflow v3 and adapter port v2 are deployed
Day 4: Approval arrives; worker resumes job from v2 state
~~~

If workflow v3 applies new semantics onto v2 history, it could:
- Re-run a step that already produced a side effect.
- Pick a different template revision/provider tier than approved.
- Apply new compensation rules and delete a data-bearing resource.
- Read v2 serialized state with a v3-only decoder.
- Treat v2 `SUCCEEDED` as v3 `READY` and skip verification.
- Reuse old permissions/approvals without rechecking current policy.

### What to Pin for Resumption

~~~json
{
  "operationId": "op-create-71",
  "workflowType": "CreateService",
  "workflowVersion": "2",
  "apiContractVersion": "v1",
  "templateRef": "http-service@3.1.0",
  "normalizedIntentHash": "hash-of-approved-intent",
  "resourceProfileVersion": "postgres-small-v2",
  "completionPolicy": "DATABASE_READY_V1",
  "adapterPortContractVersion": "database-provisioning-v1",
  "policyDecisionRef": "decision-817",
  "desiredRevision": "release-41",
  "stepState": "WAITING_APPROVAL"
}
~~~

Example data; persist the full **normalized intent** or a durable readable reference, not merely a hash. Start-time approvals/policies serve as historical evidence; prior to privileged side effects, **recheck current permissions/approvals** per policy. Pinning versions never means bypassing newer security guardrails.

### Three Workflow Evolution Strategies

1. **Versioned workers:** v2 jobs route to v2 implementations until drained.
2. **Deterministic version gates / patches:** engines branch replay logic safely by version marker using proper engine APIs.
3. **Explicit migration:** transform v2 → v3 serialized state/steps with mappings, preconditions, backups, and replay tests.

Never conclude compatibility simply because an old method name still compiles. Executed side effects, retry keys, compensation, and deadlines must all be verified.

## 16. Catalog Migrations: Version Both Identity and Ownership

Service catalogs typically link `serviceId`, `ownerTeamId`, `repositoryRef`, `runtimeRefs`, and lifecycle. Migrating schemas from emails and URLs to canonical IDs requires tracking **authoritative sources** for each attribute.

V1:
~~~json
{"serviceId":"orders-api","owner":"payments@example.internal","repositoryUrl":"https://git.example.internal/payments/orders-api"}
~~~

V2:
~~~json
{
  "serviceId": "svc-uid-41",
  "displayName": "orders-api",
  "ownerTeamId": "team-payments",
  "repositoryRef": {"provider":"git-main","repositoryId":"repo-uid-231"},
  "catalogRevision": "cat-r18"
}
~~~

This change is **breaking** if old consumers use email/URL as ownership or authorization keys. Safe migration steps:

1. Fetch email/URL → principal/team/repository ID mappings from **authoritative** identity/catalog/Git sources.
2. Backfill into v2 with provenance, versions, and audits; never guess ownership by name.
3. Provide read-only v1 projections or compatibility shims during transition.
4. Migrate consumers, enforcing permissions by canonical IDs and provider resource UIDs.
5. Block v1 writes from reverting v2 data, with conflict handling.
6. Track remaining v1 consumers and ambiguous resource mappings.
7. Retire v1 only after workflows, replays, and committed read paths are cleared.

**Schema versions do not grant extra authority.** A Git webhook carrying a new `ownerTeamId` still lacks authority to change service owners if catalog governance is the primary source.

## 17. Contract Registry: Every Version Needs an Owner and Support Envelope

Contracts need ownership and governance, not just JSON files in Git. A registry can record owners, supported versions, capabilities, semantic guarantees, consumer dependencies, and deprecations.

~~~yaml
# Example metadata, not a mandatory registry schema.
contract:
  id: idp.database.provisioning
  version: 2.1.0
  ownerTeam: platform-foundations
  type: adapter-port
  lifecycle: active
  guarantees:
    completion: DATABASE_READY_V2
    ambiguousWrite: VERIFY_BEFORE_RETRY
    idempotencyScope: tenant-operation-step
  providers:
    - cloud-db-adapter-a@4
    - cloud-db-adapter-b@3
  consumers:
    - create-service-workflow@4
    - preview-workflow@3
  breakingChangeReviewRequired: true
~~~

These lists must be **verified against reality** using deployment inventories, consumer tests, and version telemetry. Writing them in YAML alone does not prove providers A and B share identical semantics.

| Role | Decisions / Evidence |
| --- | --- |
| Contract owner | Fields/enums/semantics, changelogs, version policy |
| Producer owner | Payloads and behavior matching contract, compatibility fixtures |
| Consumer owner | Running versions, unknown field/state fallbacks, CDC tests |
| Adapter owner | Provider capabilities, error mapping, rate/timeout/idempotency |
| Security/policy owner | Identity, permissions, data residency, blast radius |
| Platform SRE | Rollouts, canaries, rollbacks, DLQs, latency, incident runbooks |

### Version Metadata Rules

- `contractVersion`: version of port/API/schema.
- `producerImplementationVersion`: release producing the payload.
- `providerApiVersion`: underlying SDK/API used by the adapter.
- `completionPolicy`: business criteria to mark Ready.
- `workflowVersion`: orchestration logic and serialized history.
- `templateRevision`: commit/generation of golden-path template.

Never merge independent versions into a single `platformVersion` and guess compatibility.

## 18. Consumer-Driven Contract Tests (CDC): Testing Real Client Needs

**Consumer-driven contracts** express what consumers actually rely on from providers. The portal might require:
- `GET /v1/operations/{id}` returns `operationId`, `status`, and update timestamp.
- Unknown statuses display "unknown," **never** treated as `SUCCEEDED`.
- `POLICY_DENIED` does not retry; `TRANSIENT` may reschedule within budget.
- `SUCCEEDED` carries the published completion contract semantics.

Descriptive expectation:

~~~yaml
# Contract test pseudocode; not bound to a specific framework.
consumer: developer-portal-v2
provider: idp-operations-api
interaction:
  request:
    method: GET
    path: /v1/operations/op-71
  response:
    status: 200
    requiredFields: [operationId, status]
  semantics:
    unknownStatus: uncertain_not_success
    successRequiresEvidence: true
    policyDenied: never_retry_automatically
~~~

You can use Pact or a custom harness as long as CI verifies **producer implementations against consumer expectations**, persisting version pairs and verification results.

**Limits of CDC:** it does not automatically ensure cloud resources have the right owner, Kubernetes is truly Ready, workflows resume after crashes, provider retries are safe, or tenant boundaries hold. Those require integration, conformance, security, and fault tests.

## 19. Shared Conformance Tests for Git, Kubernetes, and Cloud Adapters

When `DatabaseProvisioningV2` has two adapters, both must uphold the same platform invariants despite differing underlying APIs.

~~~typescript
// Pseudocode; adapterFactory and fixtures are platform-built test harnesses.
function databasePortConformance(factory: AdapterTestFactory) {
  test("same operation key does not duplicate database", async () => {
    const port = await factory.adapter();
    const intent = factory.validIntent();
    const context = factory.context("op-71:db");
    await port.ensureDatabase(intent, context);
    await port.ensureDatabase(intent, context);
    expect(await factory.resourcesFor(intent)).toHaveLength(1);
  });

  test("timeout after write is not interpreted as not-created", async () => {
    const port = await factory.adapter();
    await factory.simulateResponseLostAfterProviderCommit();
    const result = await port.ensureDatabase(
      factory.validIntent(), factory.context("op-72:db")
    );
    expect(result.kind).toBe("UNKNOWN_OUTCOME");
  });

  test("foreign-owned resource cannot be adopted", async () => {
    const port = await factory.adapter();
    await factory.seedForeignOwnedResource();
    const result = await port.ensureDatabase(
      factory.conflictingIntent(), factory.context("op-73:db")
    );
    expect(result.error.code).toBe("RESOURCE_CONFLICT");
  });
}
~~~

This code illustrates the concept; implementations require provider sandboxes, cleanup, and capability-specific assertions. If a provider lacks idempotency tokens, the adapter must use stable resource identity/lookup/reconciliation or stay `UNKNOWN_OUTCOME` instead of claiming guarantees it cannot enforce.

| Provider Check | Expected Evidence |
| --- | --- |
| Create → 202 → delayed Ready | Never report success before observed readiness |
| Create times out yet resource exists | Never create a second database |
| `429`/`Retry-After` | Consistent error class and rate budget |
| `403` policy vs. worker RBAC | Distinguish business denial from platform defect |
| Same resource name, different UID | Never adopt/delete the wrong resource |
| Stale Kubernetes `observedGeneration` | Never complete newer desired revision |
| Provider read-after-write returns `404` | Never conclude write did not happen |
| New SDK alters error body | Contract mapping remains accurate |
| Delete accepted while finalizer remains | Never report `REMOVED` prematurely |

Never use live production resources to "test delete"; sandboxes need isolated scopes/identities, quotas, and cleanup workflows.

## 20. Semantic Invariants: What Schema Checkers Cannot Know

A critical compatibility gate must automatically enforce:

1. **`ACCEPTED` is not `READY`:** `202` never signals a usable resource.
2. **Idempotency:** identical business intent/scope/operation key never duplicates resources or triggers verification.
3. **Unknown write outcomes:** timeouts after writes never trigger blind Create retries.
4. **Success has evidence:** provider ID, owner, desired generation, and observed state meet the completion policy.
5. **Ownership:** same-named resources with differing owner/UID are blocked.
6. **Authorization freshness:** long-waiting jobs recheck policy/approval prior to side effects.
7. **Ordering:** old callbacks never revive canceled jobs or regress terminal steps.
8. **Tenant isolation:** consumers cannot read or mutate another tenant's resources.
9. **Secret safety:** v2 events never add tokens/passwords/raw secrets to payloads.
10. **Retry budgets:** SDK upgrades do not silently multiply total attempts.
11. **Destructive action safety:** deletes verify owner, UID/version, retention, and approval.
12. **Historical vs. current:** jobs succeeded under old policies remain valid history even if runtime later turns `DEGRADED`.

~~~text
GIVEN  workflow v1 is WAITING_APPROVAL
AND    catalog owner transferred to a new team
WHEN   worker v2 receives approval via a v1 event
THEN   must recheck current owner, approval, and policy
AND    must not send cloud commands if rights were revoked
AND    must retain history/evidence for investigation
~~~

This is **safe compatibility testing**, not merely verifying whether v1 events parse in v2 consumers.

## 21. Building a Producer × Consumer Matrix Instead of a Generic PASS

Suppose P1/P2 are event v1/v2 producers and C1/C2 are corresponding consumers:

| Producer → Consumer | Consumer v1 | Consumer v2 |
| --- | --- | --- |
| **Producer v1** | Baseline | Mandatory if new consumers deploy first |
| **Producer v2** | Mandatory while old consumers and new producers coexist | Post-migration target |

Specific pairs to test in an IDP:

| Boundary | Old Producer → New Consumer | New Producer → Old Consumer | Test Suite |
| --- | --- | --- | --- |
| REST API | Portal v2 understands v1 responses | Portal v1 keeps v1 route or safely parses new responses | CDC/API integration |
| Event v1/v2 | New consumer replays old events | Old consumer handles new events or routes separately | Schema + semantic fixtures |
| Provider webhooks | New decoder supports old payloads | Old decoder excluded from new payloads via routing | Provider sandbox |
| Adapter port | New workflow uses shim/old adapter port | Old workflow routes to adapter keeping old semantics | Conformance |
| Durable workflows | Engine v3 reads v2 history | Can rolled-back engine v2 read v3 data? | Replay/migration |
| Catalog schema | Policy v2 reads v1 owner mapping | Portal v1 reads v1 projection from canonical IDs | Authority/security |
| Completion policy | New verifier understands old evidence | v1 jobs do not have `READY` meaning altered | Historical lifecycle |

If a cell is **unsupported**, document version routing, block incompatible combinations, and track retirement dates. Never treat v2/v2 parse tests as proof that every rolling upgrade is safe.

### Collect the Support Envelope from Runtime

Support commitments must inventory active CLI/SDK versions, API clients, adapter worker deployments, waiting workflow histories, broker retention/DLQs, monthly cron integrations, and running provider APIs. Base this on **what is genuinely running in production**, not just a list of versions written in documentation.

## 22. CI Pipelines Checking Contracts Before Canary

~~~mermaid
flowchart TD
    PR["PR changing API/event/adapter"] --> DIFF["Detect schema/semantic diff"]
    DIFF --> LINT["OpenAPI/JSON Schema lint"]
    LINT --> CDC["Consumer contract tests"]
    CDC --> SEM["Behavior/error/security invariants"]
    SEM --> CONF["Provider adapter conformance"]
    CONF --> REPLAY["Old job/event replay fixtures"]
    REPLAY --> SANDBOX["Integration sandbox"]
    SANDBOX --> GATE{"Compatibility gate?"}
    GATE -->|Pass| CAN["Canary / limited rollout"]
    GATE -->|Fail| FIX["Migrate / revise / bump version"]
~~~

An illustrative CI policy:

~~~yaml
# Not tied to a specific CI vendor format.
contractValidation:
  artifacts:
    - openapi/idp-services-v1.yaml
    - events/service-registered-v2.schema.json
    - ports/database-provisioning-v2.yaml
  requiredGates:
    schemaValidation: true
    backwardFixtures: true
    forwardFixturesWhenVersionsCoexist: true
    semanticInvariants: true
    consumerVerification: true
    providerConformance: true
    oldWorkflowReplayOnWorkflowChanges: true
    securityReviewOnPrivilegeChanges: true
  deployment:
    strategy: canary
    rollbackMustCheckPersistedDataCompatibility: true
~~~

Test fixtures must cover successes, partial successes, ambiguous timeouts, 403/429s, stale callbacks, duplicate events, owner mismatches, unknown enums, and provider errors. If sampling real data, **strip PII and secrets** before committing.

## 23. Rolling Out via Expand–Migrate–Observe–Contract

~~~mermaid
flowchart LR
    E["EXPAND: readers understand v1/v2"] --> M["MIGRATE: backfill/route writers"]
    M --> O["OBSERVE: shadow read/metrics"]
    O --> C["CONTRACT: stop writing v1"]
    C --> R["RETIRE: remove v1 once dependencies are zero"]
~~~

### Expand

- Deploy new decoders/consumers able to process both v1 and v2.
- Keep v1 endpoints/events per support commitment.
- Add optional response fields without altering old semantics.
- Add usage telemetry and contract-version observability.

### Migrate

- Backfill canonical owner/resource IDs from authorities with auditing.
- Shift writers/producers to v2 in phases.
- For older workflows, use versioned workers, compatibility shims, or verified migrations.
- If dual-publishing events, ensure business side effects are never multiplied.

### Observe

- Run read-only comparisons of v1/v2 mappings on the same resources.
- Monitor false successes, unknown outcomes, event decode errors, orphan resources, latency, and policy denials.
- Verify every coexisting version pair.

### Contract/Retire

- Stop producing v1 data while keeping readers for replay/history.
- Remove endpoints/adapters only once no consumers, crons, jobs, DLQs, or backups depend on them.
- Provide migration guides, deprecation schedules, and rollback plans.

**Never dual-write to two authorities for the same field** such as catalog owner and call it a "safe migration." One authoritative commit, an outbox, and projections/reconciliation are far safer.

## 24. Canaries, Shadow Reads, and Rollbacks After Side Effects

| Stage | Activity | Key Checks |
| --- | --- | --- |
| Contract tests | No live provider calls | Schema and semantic compatibility |
| Sandbox | Test resources, restricted privileges | Rate/idempotency/status mapping |
| **Shadow read** | Adapter v2 observes v1 resources without mutating | Owner/UID/version and Ready match |
| Canary write | Small cohort of opt-in dev tenants | Zero duplicates/orphans, no privilege expansion |
| Limited rollout | Expand providers/tenants with caps | SLOs, cost, provider errors |
| Broad rollout | After gates pass | Runbooks and deprecations clear |

**Never shadow-write** two Create/Deploy commands to a real provider to compare versions; side effects cause races and costs. Shadow reads also require scoped permissions and rate budgets.

Rolling back v2 code **does not roll back already-created cloud resources**. Before rolling back, verify:
- Can v1 read persisted v2 events/DB state/operation history?
- Is the provider still processing commands issued by v2?
- Are idempotency keys and resource UIDs still compatible?
- Does v1's completion policy remain safe for v2 resources?
- Do we need a forward fix, compatibility shim, or drain instead of direct rollback?

## 25. Dual-Publishing v1/v2 Events: Do Not Turn One Business Fact into Two Actions

During a transition from `ServiceRegistered v1` to v2, a producer might emit two formats for **the exact same business occurrence**:

~~~text
Catalog authoritative commit: ServiceRegistered(serviceId=svc-41, revision=18)
   -> outbox v1 representation for legacy consumers
   -> outbox v2 representation for new consumers
~~~

This is safe only when sharing the **same business occurrence identity**, consumers route to their single version, and none accidentally process both as distinct events. Example:

~~~json
{
  "eventId": "evt-v2-201",
  "businessOccurrenceId": "service-registered-tenant-a-svc-41-r18",
  "eventType": "platform.service.registered",
  "eventVersion": 2,
  "aggregateId": "svc-41",
  "aggregateRevision": 18,
  "data": {"ownerTeamId":"team-payments","catalogRevision":"cat-r18"}
}
~~~

If v1 and v2 carry two distinct `eventId`s, inbox deduplication by event ID **will not** stop a notification consumer from sending two emails or a worker from provisioning two resources. Side-effecting consumers require idempotency keyed by `businessOccurrenceId` or a reliable occurrence mapping—not merely delivery message IDs.

Rules:
- Only **one place** authoritatively commits the business fact.
- Both representations emit via a versioned outbox/serializer.
- Retention and replay distinguish v1 vs. v2.
- Migrations set a concrete end date for publishing v1.
- Before dual-publishing, test consumers subscribed to both topics or wildcard patterns.
- Never use dual events to grant new rights without checking policy/owner.

## 26. Deprecation and Sunset Are Product Commitments

An API or event contract does not vanish just because the platform team upgraded its code. Sunset plans need:
- Contract ID/version and deprecation reason: security, provider API EOL, flawed semantics, cost reduction.
- Replacement version and migration guide with request/response/event examples.
- Distinct dates for stopping **new requests**, **new events**, and **old history reads** if different.
- List of active consumers/CLIs/SDKs and owner contacts.
- Non-terminal workflow histories, monthly jobs, DLQs, event retention, and backup restores.
- Communication channels, time-bound exception process, rollback/forward-fix plans.
- Usage telemetry, error budgets, and migration completion checkpoints.

HTTP APIs can expose `Deprecation` and `Sunset` headers alongside migration doc links where ecosystems support them. Still, never assume clients auto-upgrade upon seeing headers; provide active outreach and migration tooling.

### "Three Days Without v1 Traffic" Is Not Enough to Retire

A v1 integration might run only monthly. A `DeployProduction v1` workflow might wait two weeks for approval; a DLQ might hold v1 events awaiting post-incident replay. Check the **runtime version inventory and contract registry**, not just short-term traffic graphs.

If v1 jobs can still resume, retain versioned workers/decoders or migrate histories via verified migrations. Never delete an old interpreter while durable state still depends on it.

## 27. Migration and Backfill: Handling Historical Data Safely

Some changes require transforming stored data, such as `ownerEmail → ownerTeamId` or `databaseName → providerResourceId`. Updating TypeScript types alone is insufficient.

### Controlled Procedure

1. Identify source and destination schemas, authority, and tenant scope.
2. Snapshot/checkpoint, prepare recovery, and restrict mutation privileges.
3. Read v1 records via cursor/batch; verify schemas and provenance.
4. Query authorities to resolve canonical IDs; never guess ownership from names.
5. Save mapping + version + audit; send ambiguous records to `NEEDS_GOVERNANCE_ACTION`.
6. Reconcile against catalog, Git/provider inventories, or workflow histories.
7. Compare v1/v2 outcomes, checking authorization decisions and sensitive fields.
8. Cut consumers over to reading v2 in batches; keep compatibility readers while old events survive.
9. Enforce gates and kill switches if mismatch/duplicate/orphan rates spike.
10. Retire v1 only after the full support envelope is verified clear.

~~~mermaid
flowchart TD
    OLD["v1 records/events"] --> DEC["Decode per v1 schema"]
    DEC --> AUTH["Resolve canonical IDs at authority"]
    AUTH --> VALID{"Ownership/version clear?"}
    VALID -->|Yes| MAP["Transform + provenance"]
    VALID -->|No| QUAR["Quarantine/manual governance"]
    MAP --> SAVE["Conditional write v2 + audit"]
    SAVE --> REC["Reconcile projection/resource"]
    REC --> CHECK{"Data + policy checks PASS?"}
    CHECK -->|Yes| CUT["Cutover per tenant/canary"]
    CHECK -->|No| QUAR
~~~

**Backfilling is not replaying every command.** You can replay events to rebuild a search index, yet replaying `CreateDatabaseRequested` as a new command can spawn duplicate DBs. For histories involving side effects, observe resource/request IDs, check idempotency, and verify current policy prior to any mutation.

### Event Replay Differs from Workflow Replay

- **Event replay:** consumers re-read stored events to rebuild projections; any side-effecting logic requires dedup/guards.
- **Workflow history replay:** engines reconstruct decisions/steps from history; new code must stay compatible via version markers, deterministic replay, or deliberate migrations.
- **Provider reconciliation:** reads real resources to verify prior commands executed; never assume history replay automatically undoes or aligns external side effects.

## 28. Security Compatibility: Never Keep Vulnerabilities Just to Avoid Breaking Changes

A change can break behavioral expectations while being **mandatory for security**. For example, v1 let clients send arbitrary `cloudAccountId`s, whereas v2 enforces catalog/policy account mapping.

| Change | Risk | Mandatory Gate |
| --- | --- | --- |
| Widening cloud/Kubernetes roles | Privilege escalation | Least privilege and security approval |
| Changing identity claim mapping | Confusing `sub`/issuer or reused emails | Principal canonicalization tests |
| Adding provider endpoint field | SSRF, invoking arbitrary URLs with high privileges | Server-side endpoint allowlist |
| Changing network defaults | Exposing databases publicly | Policy/profile enforcement; no unsafe fallback |
| Adding secret field to events | Leaking passwords/tokens to new consumers | Schema data classification/redaction |
| Switching fail-closed policy to default allow | Unauthorized access during provider outages | Negative authorization tests |
| Changing idempotency key derivation | Cross-tenant collisions/duplicate side effects | Tenant-scoped key tests |
| Changing delete contracts | Deleting data-bearing resources by mistake | UID/owner/version/retention/approval tests |
| Changing webhook verification | Forged/replayed events | Signatures, timestamps/nonces, and correlation |
| Changing retry budgets | Retry storms overloading providers | Rate/concurrency/attempt tests |

**Authenticity, authorization, and authority are three separate layers:** a validly signed webhook cannot edit owners if the catalog denies authority; a high-privilege worker does not mean the caller is authorized; a valid JSON parse does not prove a policy still holds.

When tightening privileges is necessary, document it explicitly as a **security-driven breaking change**, return actionable errors to legacy clients, and support migration—never preserve dangerous behavior merely for compatibility.

## 29. Observability: Knowing Exactly Which Version Pair Is Failing

| Metric | Question |
| --- | --- |
| `idp_api_requests_total{api_major,operation,result}` | Is v1 API still receiving calls? |
| `contract_decode_failures_total{contract,major}` | Which events/payloads fail to parse? |
| `contract_semantic_mismatches_total{type}` | Is behavior diverging despite valid schemas? |
| `event_consumed_total{event_type,major}` | Which versions are consumers reading? |
| `outbox_publish_lag_seconds{contract_major}` | Did migration slow down publishing? |
| `consumer_replay_failures_total{workflow_major}` | Can old histories still resume/replay? |
| `adapter_errors_total{adapter_major,category}` | Did SDK upgrades break mappings? |
| `unknown_side_effects_total{provider}` | Are ambiguous timeouts rising? |
| `duplicate_resource_detected_total{kind}` | Did idempotency fail? |
| `stale_callback_rejected_total{event_type}` | Are stale events properly blocked? |
| `catalog_owner_conflicts_total` | Did canonical ID mappings break? |
| `idp_time_to_verified_ready_seconds{template_major}` | Are developers getting usable services faster? |
| `contract_deprecation_usage{api_major,client_class}` | Which legacy clients still use deprecated versions? |
| `policy_denials_total{policy_major,reason}` | Did version upgrades alter permissions unexpectedly? |

Keep label cardinality low; never attach operation IDs, resource UIDs, emails, or arbitrary client version strings to every metric. Detailed identifiers belong in access-controlled logs/traces/audits. Never log secrets.

A v2 rollout counts as successful only when **time-to-verified-ready, resource ownership, cost, zero-duplicates, policy, and SLOs** all hold steady; rising HTTP 200s paired with rising false successes or orphaned resources is a signal to halt.

## 30. Runbook When Contract Upgrades Break Consumers and Async Jobs

Suppose event v2 adds `VERIFYING`; an older portal treats it as `SUCCEEDED` while the workflow is still waiting.

1. **Isolate the version pair:** contract ID, producer release, consumer/CLI versions, adapter/provider SDK, affected tenants/operations.
2. **Limit blast radius:** halt new side effects for affected operation types; keep safe read-only observations/audits running.
3. **Collect evidence:** operation ID, normalized intent, provider request ID, resource UID, desired revision, completion policy, event IDs, and status.
4. **Pinpoint the failure mode:** schema parsing, unknown enum, status semantics, idempotency, retry/authorization, or provider capability?
5. **Read real sources:** Git desired state, catalog owner, provider/Kubernetes observed resources; never treat stale cache as authoritative.
6. **Evaluate rollback:** can v1 consumers read persisted v2 events/state? Has the provider already accepted writes? If unsafe, apply a forward fix/compatibility shim.
7. **Apply targeted fix and test:** add decoder support, fix unknown-state handling, preserve error mapping, route workflow histories by version.
8. **Reconcile impacted operations:** verify before re-driving; never blindly resend every `Create` or `Delete` just because a DLQ has items.
9. **Canary and monitor:** consumer lag, false successes, orphans, policy denials, quotas, time-to-ready.
10. **Add regression tests:** v1/v2 fixtures and fault injection covering the exact failure condition.

Never close the incident simply because parsers stopped crashing. Verify real resources, owners, desired revisions, and portal accuracy.

## 31. Cross-Version Fault Test Matrix

| Scenario | Expected Outcome |
| --- | --- |
| v2 response adds optional field | v1 consumer stays safe with unchanged behavior |
| v2 request adds required field | v1 client has legacy route or clear migration error |
| `VERIFYING` enum reaches v1 portal | Never auto-reports success or triggers cleanup |
| v1 event lacks `aggregateRevision` | v2 reader queries authoritative state/migrates safely |
| v2 event reaches v1 consumer | Passes compatibility or routes/quarantines cleanly |
| Outbox relay publishes duplicate event | Idempotent consumer creates no duplicate side effects |
| Dual-publish v1/v2 for same occurrence | Does not send two notifications or create two resources |
| v1 callback arrives after v2 desired state | Does not complete current generation |
| SDK upgrade changes 429 error body | Adapter preserves retry/Retry-After semantics |
| Create times out after provider side effect | `UNKNOWN_OUTCOME`; does not create another database |
| v2 API changes default region/profile | Never breaches policy, residency, or budget |
| v1 job awaits approval while v3 worker runs | Resumes with historical intent and rechecks policy |
| Code rolled back after writing v2 state | Reader stays compatible or rollback is blocked |
| GitOps desired B, stale worker patches A | CAS/single-writer blocks stale write |
| v1 owner email migrates to v2 team ID | Never misassigns tenant/team |
| Same-named resource gets new UID | Never adopts or deletes newer resource |
| Policy engine upgrade flips deny→allow erroneously | Security tests catch privilege escalation |
| Webhook signature scheme changes | Never disables signature verification during cutover |
| v2 event contains raw secret | Schema/data policy blocks publication |
| DLQ replays v1 event post-migration | Parses/dedups without unauthorized side effects |
| Provider lacks mandatory snapshot support | `UNSUPPORTED_CAPABILITY`; never silently degrades |
| Timeout units shift seconds→milliseconds | Tests catch semantic unit change |
| Stale Kubernetes `observedGeneration` | Does not report Ready for newer revision |
| API v1 monthly cron sent no recent traffic | Deprecation inventory still detects dependency |
| Ownership transfers while old job waits | Rechecks before privileged mutation |
| Quota schema changes across workers | Constraints/reservations stay within limits |
| Canary creates orphaned cloud DB | Pause, observe, reconcile, and audit |

**PASS criteria** must explicitly name version pairs, test environments, fixtures, resource side effects, privileges, and evidence. Never treat passing unit tests or HTTP 200 as proof of complete contract safety.

## 32. Scenario Exercises

### Exercise 1 — New Enums Are Not Always Additive

V2 adds `VERIFYING`; v1 portal treats unknown values as `DONE` by default. Where must fixes go?

**Hint:** consumer unknown-state fallbacks must never assume success; until the portal upgrades, maintain appropriate v1 representations/version routing and test producer v2 → consumer v1.

### Exercise 2 — Long-Waiting Workflow Approved Late

A v2 job provisioned a small-tier DB and waited for approval. Worker v3 changed the `small` mapping to a different tier. May v3's mapping be applied to this job?

**Hint:** preserve normalized intent/effective profile/step history and avoid duplicate provisioning; recheck current policy before new mutations, and either version-route or run a controlled migration.

### Exercise 3 — v1 Event Schema Lacks Revision

Consumer v2 relies on `catalogRevision` to reject stale callbacks, yet the DLQ contains `ServiceOwnerChanged v1`. Pick a handling strategy.

**Hint:** v2 readers query the authority or safely migrate/backfill v1; never treat a missing revision as the newest; test historical replay.

### Exercise 4 — Dual-Publish Causes Duplicate Emails

A producer emits both v1 and v2 for the same `ServiceRegistered`; the consumer sends two emails due to differing event IDs.

**Hint:** route consumers cleanly or key side-effect idempotency on business occurrence identity; outbox event IDs only deduplicate within the same representation.

### Exercise 5 — SDK Changes Retries While DTO Stays Unchanged

The workflow retries 3 times; the new SDK retries 4 times per worker attempt. What is the maximum number of provider requests assuming every attempt fires fully?

**Hint:** up to 12. Account for SDK retries in the unified budget, enforce rate/concurrency limits, and handle unknown outcomes.

### Exercise 6 — Rollback Does Not Undo Resources

V2 wrote v2 events and provisioned a DB under a v2 profile; the team rolls the server back to v1 due to an error spike.

**Hint:** before rolling back, check whether v1 readers handle persisted v2 state/events, resource profiles, and in-flight side effects; if not, use a forward fix/compatibility shim.

### Exercise 7 — Security-Driven Breaking Change

V1 allowed clients to supply any cloud account ID; v2 enforces catalog mapping and rejects old requests.

**Hint:** breaking indeed, yet mandatory. Keep the guardrail, publish a migration path, return safe errors, and verify tenant isolation; never leave vulnerabilities open for compatibility.

### Exercise 8 — Schema Version Does Not Equal Semantic Version

`ResourceReady` keeps identical JSON, yet starting in v2 it requires a connectivity probe whereas v1 only required cloud state `AVAILABLE`. The schema checker reports compatible. Is that enough?

**Hint:** no. Version the completion policy, add semantic conformance and evidence checks, or separate `ResourceAvailable` from `ResourceUsableVerified`.

### Exercise 9 — Deprecation After a Few Traffic-Free Days

API v1 sees zero requests for three days, yet has a monthly cron and a job awaiting approval.

**Hint:** not ready to retire. Check the full support envelope: workflow histories, API consumers, event retention, DLQs, backups, and sunset policy.

## 33. Controlled Integration Contract Release Checklist

1. Name contract ID/version, owner, supported consumers, and artifact sources.
2. Separate schema, semantic, behavioral, security, and operational compatibility.
3. Explicitly specify supported producer version → consumer version pairs.
4. Review required/optional fields, types, enums, units, defaults, errors, and state meanings.
5. Version completion policies; never redefine past historical successes.
6. Manage API, webhook/event, adapter port, provider SDK, template, and workflow versions independently.
7. Use canonical tenant/service/resource IDs, desired generations, and authoritative owner mappings.
8. Pin normalized intents, workflow histories, templates/profiles, operation keys, and provider request IDs.
9. Recheck current policy/approvals prior to privileged side effects.
10. Unknown enums/errors must fail safe; never default to success or blindly retry.
11. Maintain v1/v2 event/API fixtures for duplicates, out-of-order delivery, and stale callbacks.
12. Run consumer-driven contract tests and provider conformance tests.
13. Run historical workflow replay and event retention/DLQ tests.
14. Verify security: cross-tenant isolation, workload identity, secrets, destructive preconditions.
15. Version and CI-gate the producer–consumer matrix.
16. Expand readers first, migrate producers next, and contract by observed metrics.
17. Avoid dual-write authorities; use transactional outboxes and governed projections.
18. Canary/shadow read; never shadow-write side effects to real resources.
19. Roll back only when persisted data and provider effects remain compatible.
20. Deprecations include migration guides, usage telemetry, and support commitments.
21. Monitor false successes, time-to-ready, duplicate/orphan resources, and policy errors.
22. Maintain runbooks: isolate version pairs, read real providers, never blindly re-drive writes.
23. Retire only once zero dependencies remain across histories, crons, consumers, and backups.
24. Audit version upgrade decisions, exceptions, and end-of-support milestones.

## Key Takeaways

**Versioning integration contracts means governing promises between systems**, not merely putting `v2` in a URL or bumping a JSON schema number. A change can parse cleanly while still breaking the meaning of `READY`, retries, permissions, idempotency, or async job recovery. Conversely, major schema changes can roll out safely when readers and writers transition in the right order with proper verification.

In an Internal Developer Platform, the sustainable path is **owned contracts with clear semantics → per-boundary versioning → compatibility matrices → schema + semantic + security + provider conformance tests → expand–migrate–observe–contract → data-driven deprecation with recovery paths**. That enables the platform to evolve Git, CI, Kubernetes, cloud adapters, the catalog, and golden-path workflows without turning upgrades into authorization incidents, lost resources, or unreliable self-service experiences.
