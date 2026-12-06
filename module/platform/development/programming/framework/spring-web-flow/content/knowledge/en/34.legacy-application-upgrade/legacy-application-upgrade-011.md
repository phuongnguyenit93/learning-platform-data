# Handling Active Sessions and Snapshots During an Upgrade

## 1. Objectives and Problem Statement

A Spring Web Flow application does not consist solely of requests executing at deployment time. Users may be paused at an input step, holding a tab on a review screen, or about to dispatch an event into a subflow. Sessions and snapshots for those executions may have been created by the old application version, then read by the new version on the next request.

Swapping JARs and starting up cleanly does not prove in-flight journeys continue properly. The new version may deserialize the model yet lack an old state; it may find the state yet lack newly required validation data; or it may silently restart the flow, duplicating an action already performed.

In **SPRING_WEB_FLOW**, this lesson focuses on deciding and verifying the fate of existing sessions, conversations, and snapshots when upgrading a legacy application. The goal is preserving navigation, data, and business side effects across version cutover.

After this lesson, you will be able to:

- Map live state types and identify which parts are affected by an upgrade.
- Distinguish serialization compatibility from state, validation, and business contract compatibility.
- Choose strategies for resuming executions, keeping the old version running, migrating drafts, or terminating cleanly.
- Route new requests and resume requests while two versions coexist.
- Test historical snapshots, subflows, multiple tabs, postbacks, and rollbacks.
- Establish procedures for retiring the old version and cleaning up scoped state.

API examples reference Spring Web Flow 3.0.0. The labels `v1` and `v2` in scenarios denote **application** versions, not automatically framework major versions. This lesson does not execute deployments, data migrations, or live session purges.

## 2. Distinguish Existing State Types

| State Type | Typical Contents | Upgrade Decision Needed |
|---|---|---|
| HTTP session | Identity, CSRF context, preferences, and app attributes | Can the new runtime still read it? |
| Conversation | Data group for one journey, linked to the repository | Who continues managing this conversation? |
| Current execution | Active state, flow scope, parent/child flow stack | Under which definition and services does it continue? |
| Historical snapshots | State at earlier checkpoints | How are browser Back or older tabs handled? |
| View state | Component data, view scope, Faces ViewState if any | Is a postback from a page opened pre-upgrade still valid? |
| Persistent business draft | Unfinished record in the database | Can this data seed a new flow model? |
| Committed side effects | Submitted applications, payments, emails, messages | How are replays prevented on retry or rollback? |

A single session can contain multiple independent executions. Wiping the entire session to deal with one incompatible flow can log the user out and destroy unrelated journeys. Conversely, keeping the session does not guarantee every snapshot inside it is compatible with the new version.

`SessionBindingConversationManager` stores conversations in a session attribute map. When multiple managers serve independent executors in the same app, documentation requires distinct session keys for each. See [SessionBindingConversationManager Javadoc](https://docs.spring.io/spring-webflow/docs/3.0.0/api/org/springframework/webflow/conversation/impl/SessionBindingConversationManager.html).

This shows why shared session storage must be distinguished from each executor's conversation storage space. Merely renaming a Spring bean does not isolate data between two managers.

## 3. Why Can Old Snapshots Fail Under a New Version?

### 3.1. Snapshots Need Compatible Flow Definitions

A restored execution must reconnect to a flow definition and runtime components. `FlowExecutionImplFactory.restoreFlowExecution()` expects the root flow definition, key, conversation scope, and subflow definition locator; those cannot be skipped by assuming "the snapshot carries the entire old app inside it." See [FlowExecutionImplFactory Javadoc](https://docs.spring.io/spring-webflow/docs/3.0.0/api/org/springframework/webflow/engine/impl/FlowExecutionImplFactory.html).

If v1 had state `reviewApplication` and v2 renamed it to `reviewAndConsent`, an old execution still pointing to v1's state may fail to restore under the new definition. Keeping model files intact does not resolve this.

### 3.2. Identical State Names Can Still Differ in Meaning

Suppose both versions define a `reviewApplication` state, yet:

```text
v1: user entered name and address.
v2: a verified contact email is required prior to this step.
```

Restoring a v1 snapshot directly into v2's identically named state could bypass the new requirement. That is a business-contract bug even with zero technical exceptions.

Also inspect events, transitions, validators, subflow inputs/outputs, model values, and permissions checked at related steps. Never treat keeping identical state IDs as sufficient proof of compatibility.

### 3.3. Java Serialization Compatibility Is Only One Layer

Per the Java serialization specification, added fields may receive default values when reading an older stream; changing a field's type is not arbitrarily converted automatically. See [Java 17: Versioning of Serializable Objects](https://docs.oracle.com/en/java/javase/17/docs/specs/serialization/version.html).

For example, a new email field may deserialize as `null` from old data. Adding a field initializer in source code does not guarantee deserialized v1 data holds the new business value. Keeping an unchanged `serialVersionUID` also does not fabricate an email, accept terms, or update state semantics.

| Change | Risk to Verify |
|---|---|
| Added required field | Old snapshot lacks a value |
| Renamed/repackaged class | Old class missing or data structure mismatch |
| Changed field type | Old stream mismatches new definition |
| Removed state or subflow ID | Old execution cannot find resume target |
| Changed validator | Old snapshot may violate new invariants |
| Changed action/service | Old events may trigger different side effects |
| Changed Faces/component library | Old ViewState or component tree may be unusable |
| Changed serializer/session store | Old sessions may fail to read at the session layer |

Do not preserve a `serialVersionUID` at all costs just to silence incompatibility errors. Both data shape and behavioral semantics must be proven.

## 4. Inventory Before Choosing a Strategy

For each major flow group, prepare a record:

```text
Business flow: application
App version creating executions: v1
Existing checkpoints: enterDetails, reviewApplication, verify-address
Storage location: current environment's session/repository
Model data: involved classes and schema version
Non-repeatable operation: confirmApplication
Historical snapshots: used for browser back
Journey duration: may span far longer than one request
Upgrade change: adds contactDetails step and updates model
Planned strategy: retain v1 for old executions; v2 for new journeys
```

This is an inventory template, not automatic framework configuration. Gather counts via metrics/log metadata and deployment configs; you do not need to deserialize every production session just to count flows.

Questions to answer:

- How many active executions exist by version and flow?
- Are users currently paused inside subflows?
- Did `javax`/`jakarta` packages, frameworks, or Faces implementations change?
- Do snapshots contain models, proxies, or third-party library objects?
- Will rolling back to the old runtime after the new runtime wrote to a session be required?
- Are durable drafts persisted enough to launch a fresh flow, or do they exist only in session?
- What is the v1 retention deadline and expiration policy?

Inactivity-based session timeouts do not guarantee a v1 cluster drains users within a fixed deadline: every interaction resets the timer. If a hard cutoff is needed for legacy conversations, build explicit enforcement and messaging.

## 5. Four Handling Strategies

| Strategy | Best When | What Must Be Proven |
|---|---|---|
| Resume old snapshots on v2 | Changes are controlled and compatibility is tested | Reading, resuming, subsequent writes, and scoped rollback |
| Keep v1 runtime for old executions | Cannot or choose not to guarantee direct compatibility | Routing, v1 operational capacity, and retirement criteria |
| Migrate drafts to a new flow | Normalized business data and clear migration rules exist | No skipped new steps, no duplicates, no lost data |
| Controlled termination | Journey can restart safely or has no safe migration path | Clear messaging, saving drafts if available, bounded blast radius |

Different flows can use different strategies. A short search flow and a long application-submission journey do not require the same policy.

Never pick a strategy simply because the new build starts cleanly. Base it on live state and user commitments.

## 6. Resuming Old Executions on the New Version

### 6.1. Test the Contract in Both Read and Write Directions

Minimum test sequence:

```text
1. Run v1, start the flow, and pause at a representative checkpoint.
2. Persist session/snapshot through the real storage mechanism.
3. Start v2 in an isolated process and send a resume request using the existing session.
4. Verify the same conversation, data, and valid state.
5. Trigger an event so v2 writes a new checkpoint.
6. If rollback is planned, have v1 read the state just written by v2.
```

Steps 5–6 frequently catch missed bugs: v2 can read v1, yet after one interaction v2 writes a new format that v1 can no longer read. "Backward compatibility" and "reverting to old code after writes" must be tested as two distinct requirements.

An older runtime might also read and rewrite data while silently dropping new fields it does not understand. Therefore, round-trip testing should inspect critical fields across `v1 → v2 → v1 → v2` if that sequence exists in your deployment model.

### 6.2. Cover Historical Snapshots

Do not test only the latest snapshot. Users may hit Back, use an older open tab, or submit a form from an earlier checkpoint.

`DefaultFlowExecutionRepository` manages execution snapshots and invalidates executions upon completion. See [DefaultFlowExecutionRepository Javadoc](https://docs.spring.io/spring-webflow/docs/3.0.0/api/org/springframework/webflow/execution/repository/impl/DefaultFlowExecutionRepository.html).

For an upgrade, determine:

- Should historical snapshots resume under the old or new definition?
- Could a newly mandatory step be skipped by returning to an old snapshot?
- Once an execution completes, are stale keys rejected as expired?
- Could any backup restoration accidentally resurrect a completed snapshot?

Never patch snapshot bytes or rewrite state ID strings inside opaque serialized blobs. If state migration is required, build an explicit, contracted migration mechanism and test it separately.

## 7. Running v1 and v2 Side by Side

### 7.1. Distinguish Initialization From Resumption

```mermaid
flowchart TD
    A[Incoming request] --> B{New flow or resume?}
    B -->|New flow| C[New-journey routing policy]
    C --> D[v2 runtime or definition]
    B -->|Resume| E[Look up conversation-owning version]
    E -->|v1 still served| F[v1 runtime or definition]
    E -->|v2| D
    E -->|No longer valid| G[Defined recovery path]
```

Routing metadata must be readable **before** entering a layer that deserializes incompatible data. Storing `applicationVersion` inside a session object that v2 fails to deserialize will not help a router pick the right runtime.

Routing metadata can live at the gateway tier or in a system-managed mapping store. Never trust a client-supplied `version=v1` parameter as proof of access, and never infer versions by slicing execution keys.

### 7.2. When Can Flows Be Versioned Within the Same Runtime?

If two definitions and models can coexist in a single compatible runtime, you can register two distinct flow IDs:

```xml
<webflow:flow-registry id="flowRegistry"
    flow-builder-services="flowBuilderServices">
    <webflow:flow-location id="application-v1"
        path="/WEB-INF/flows/application/v1/application-flow.xml"/>
    <webflow:flow-location id="application-v2"
        path="/WEB-INF/flows/application/v2/application-flow.xml"/>
</webflow:flow-registry>
```

This snippet assumes the `webflow` namespace and builder services are configured in the app. Registering two IDs does not automatically establish version selection, request routing, or old-execution migration.

Items to keep consistent include root flow IDs, subflow IDs, supporting beans, views/templates, and input/output contracts. If flow v1 still invokes a shared subflow already rewritten with incompatible v2 logic, keeping a separate v1 root file is insufficient.

### 7.3. When Runtime and Session Isolation Are Required

Two incompatible classes sharing the same fully qualified name cannot coexist in one classloader simply because flow IDs differ. Major framework or Faces upgrades often require two independent process pools.

Even when flow data sits in separate attributes, a session repository may deserialize incompatible attributes before the handler selects a flow. Therefore, verify session/runtime isolation, not just the registry.

When one user opens multiple tabs, both tabs typically share one cookie. If one tab holds v1 and another needs v2, define an explicit policy: route by session cohort, use a runtime understanding both, or isolate sessions/cookie scopes by design. Flipping a shared cookie back and forth between tabs can break resumption in the other tab.

Never assume every old session can stay on v1 while also starting v2 flows under the same cookie without supporting infrastructure. New-flow admission policies must account for this case.

### 7.4. Namespaces and Conversation Keys

Session namespaces, conversation manager session keys, flow IDs, and deployment cohorts are distinct concepts. Isolating one layer does not automatically isolate the others.

If using Spring Session Redis, serializers and namespaces live at the session layer; see [Spring Session 3.2: Redis Configurations](https://docs.spring.io/spring-session/reference/3.2/configuration/redis.html). Changing namespaces isolates data, yet also hides active sessions from another runtime unless routing aligns.

When intentionally running multiple `SessionBindingConversationManager` instances in one application, wire distinct `sessionKey` values into the matching repository/executor. Creating an extra manager bean unused by the executor does not alter storage locations.

## 8. Migrating Drafts Into a New Flow

### 8.1. This Is a Business Migration, Not In-Place Snapshot Editing

If you prefer not to keep v1 execution structures, extract normalized business data and start a v2 execution. The user resumes work in a fresh flow and may supply newly required fields.

The data source can be a database draft or data exported by the v1 runtime through a controlled transition endpoint. The v2 runtime should not attempt to deserialize an incompatible v1 object graph and swallow errors.

Verify draft ownership, current business state, and revision in the service layer. A syntactically valid `draftId` does not prove the user is authorized to resume that draft.

### 8.2. Explicit Data Migration Example

The Java 17 example below plans only from business data. Records are exchange DTOs defined by the example, not Web Flow's serialized snapshots.

```java
package example.upgrade;

public final class DraftUpgradePlanner {
    public record LegacyDraft(
            String draftId,
            long revision,
            String title) {
    }

    public record CurrentDraft(
            String draftId,
            long sourceRevision,
            String title,
            String contactEmail) {
    }

    public record ResumePlan(
            CurrentDraft draft,
            String requiredStep) {
    }

    public ResumePlan plan(LegacyDraft source) {
        if (source == null
                || source.draftId() == null
                || source.draftId().isBlank()) {
            throw new IllegalArgumentException("Missing source draft");
        }
        if (source.revision() < 0) {
            throw new IllegalArgumentException("Invalid source revision");
        }

        CurrentDraft target = new CurrentDraft(
            source.draftId(),
            source.revision(),
            source.title(),
            null);

        return new ResumePlan(target, "contactDetails");
    }
}
```

V1 lacked an email, so the plan directs to `contactDetails`. Never invent a fake email or mark the new step complete just to push the user straight to confirmation.

`requiredStep` is an internal value controlled by the planner. When launching the v2 flow, the flow should accept validated business input and route itself to the valid step—never let requests arbitrarily specify a target state to bypass validation.

The planner does not yet handle authorization, database persistence, duplicate-migration guards, or execution startup. Those belong to the migration orchestration service, which must be implemented and tested separately.

### 8.3. Migration Must Be Retry-Safe

A migration may span two stores: database and session/repository. Do not assume an atomic transaction covers both.

A resilient workflow may include:

```text
1. Verify user, source draft, revision, and business state.
2. Record the migration request under a stable key, e.g., source draft + target schema.
3. Normalize data and persist the target draft or migration plan.
4. Initialize the v2 execution with validated data.
5. Record that the target execution was handed back to the user.
6. Close v1 continuation per policy and clean up scoped data.
```

This is an illustrative business workflow, not a built-in Web Flow API sequence. If a failure occurs mid-way, a retry must locate the already-created result rather than spawning duplicate drafts or executions with repeated side effects.

Test failure points: target draft saved before execution created; execution created but response lost; old tab submits confirm mid-migration; cleanup job dies before completion. Across multiple stores, use transition states and compensation/continuation rules instead of assuming everything rolls back together.

Never delete the source as soon as the target object exists in memory. Nor should both executions remain free to execute the final action without ownership and idempotency guards at the business layer.

## 9. Controlled Termination and State Cleanup

If no safe retention or migration path exists, you may require a cohort of journeys to restart under an approved policy. Clearly communicate what work was saved, what must be re-entered, and how to continue.

Distinguish cleanup scopes:

| Scope | Potential Impact |
|---|---|
| Single execution | One journey can no longer resume |
| All snapshots of an execution | Loses back-button history for that journey |
| Conversation container of an executor | May affect multiple journeys in the same session |
| HTTP session | May log the user out and drop all session attributes |
| Shared namespace/store | May impact multiple users or applications |

Cleanup must operate through mechanisms aware of the repository, owner, and matching keys. Never delete arbitrary backend keys and assume all nodes immediately treat the execution as invalid.

An in-flight v1 request may rewrite state after cleanup runs. Therefore, block old writers and guard against races before or during cleanup. Running a purge job without rules rejecting old requests can resurrect stale state.

Never restore a completed snapshot from a backup to "help the user continue" if the business operation already committed. Check business status and operation IDs, then route to the completion view or proper resolution path.

## 10. Testing With Data Actually Created by v1

### 10.1. Do Not Substitute Old Snapshots With New Objects Carrying Old Names

Compatibility fixtures must be generated by the real v1 runtime with representative configuration: actual models, subflows, serializers, session/repository stores, and view technologies. Creating an object with a v2 class and setting `schemaVersion = 1` does not represent v1 serialized state.

Run v1 and v2 in separate processes so shared classloaders or bean caches do not mask issues. Test data must be controlled synthetic fixtures, not arbitrary production dumps containing user PII.

### 10.2. Matrix to Cover

| Pre-Upgrade State | Post-Upgrade Action | What Must Be Confirmed |
|---|---|---|
| Entering v1 form | Submit from old page | Binding, validation, and routing follow policy |
| Reviewing in v1 | Confirm | Does not skip new requirements or run wrong actions |
| Paused in v1 subflow | Complete child flow | Stack, outcomes, and output mappings remain accurate |
| Historical v1 snapshot | Back or submit from old tab | Resumes accurately or rejects per policy |
| New write by v2 execution | Runtime rollback | Readable/writable or cleanly routed separately |
| Draft migrated to v2 | Repeat migration request | No duplicate draft or side effects |
| Expired old execution | Resubmit old key | No accidental restoration or silent restart |
| Two flows in same session | Clean up one flow | Remaining unrelated journey stays intact |
| Faces/Ajax if used | Post-upgrade postback | ViewState and response protocol handled properly |
| Both runtimes active | Concurrent updates or confirms | No overwritten state or duplicate business writes |

If the strategy is keeping v1, tests must prove resume requests still hit v1. If the strategy is draft migration, tests must prove a new execution is created and the user lands on the required step. Never apply a blanket "restore succeeded" label to every outcome.

### 10.3. Example Specification for Adding a Required Field

```text
Given:
  V1 saved draft D, revision 7, currently at reviewApplication.
  Snapshot lacks contactEmail.
  V2 requires email before confirmation.
When:
  User continues via the draft migration strategy.
Then:
  Draft D remains bound to the rightful user.
  Title and source revision data are preserved.
  Flow v2 prompts for contactEmail.
  confirmApplication is never invoked before the required step completes.
When:
  User retries the migration request after a dropped response.
Then:
  The prior migration outcome is returned via stable idempotency key.
  No duplicate business record is created.
```

## 11. Preventing Session Overwrites While Two Versions Run Together

A shared session does not automatically resolve concurrent update conflicts. Two requests can read two snapshots of state and overwrite one another out of order.

Inspect attribute change tracking, flush timing, and serialization granularity. Spring Session docs describe delta updates to lower concurrent overwrite risks; see [Spring Session: Customizing SessionRepository](https://docs.spring.io/spring-session/reference/api.html).

If multiple executions reside inside a single session attribute holding a conversation container, outer-attribute tracking may not isolate inner mutations. Test against your actual object graph and integration.

Never switch to saving every attribute unconditionally as a blanket fix. `SaveMode.ALWAYS` can increase concurrent overwrite risks; see [SaveMode Javadoc](https://docs.spring.io/spring-session/reference/3.5/api/java/org/springframework/session/SaveMode.html). This reference clarifies enum semantics; exact configuration must match your deployed library version.

In-JVM locks also do not protect across two runtime pools. For final operations, enforce version checks or operation IDs at the data/service layer in addition to flow locks.

## 12. Rollback Is a Dedicated Operational Path

A rollback plan must answer:

- Can v1 read sessions already written by v2?
- Where do v2 flow snapshots resume after a rollback?
- Do databases or drafts with updated schemas still work with v1?
- How are in-flight v2 writers drained or blocked?
- How are users currently on new v2 steps guided?
- Which keys identify committed operations so they never replay?

Rolling back an image to v1 does not revert the session store or database. Independently restoring an old session backup can rewind a user behind an already-committed action, risking duplicate submissions.

If v2 already wrote state incompatible with v1, one rollback option is halting new v2 flows while retaining a small v2 pool to finish existing executions, routing eligible traffic back to v1. This is an architectural option requiring preparation, not something that happens automatically on image revert.

Test rollback after v2 has written snapshots/sessions at least once. Rolling back right after startup before any user requests only tests a narrow case.

## 13. Upgrade Workflow and v1 Retirement Criteria

### 13.1. Pre-Deployment

- Lock strategies per flow and list incompatible changes.
- Generate v1 fixtures at critical checkpoints, including history and subflows.
- Test all read/write and rollback paths genuinely needed.
- Prepare routing/cohorts, metadata sources, and recovery paths when resumption fails.
- Set thresholds for errors, data loss, duplicate actions, and legacy session retention windows.

### 13.2. During Transition

Stop admitting new v1 flows per policy while continuing to serve requests for valid in-flight v1 executions. Distinguish total v1 sessions from active v1 conversations; not every surviving session has unfinished flow work.

Monitor deserialization/restore failures, state/subflow errors, fallback restarts, migration outcomes, and misrouted requests. If thresholds are exceeded, pause rollout or execute the matching rollback plan—never wipe sessions just to drive error metrics down.

### 13.3. When Can v1 Be Turned Off?

Exit criteria may include:

1. No new v1 executions are admitted.
2. No active v1 executions remain to serve, or remaining ones expired per policy and were handled properly.
3. No in-flight v1 requests or writers remain that could rewrite legacy state.
4. Old tabs, old URLs, and invalid keys have verified handling paths.
5. Remaining rollback plans no longer depend on keeping v1 alive, or the rollback window has formally closed.
6. Cleanup is strictly scoped by version, owner, and data retention policy.

Waiting one idle-timeout period does not satisfy these criteria if users remain active. Nor must you retain every snapshot indefinitely just because an old tab might exist; expiration policies should be explicit and reflected in the UI.

## 14. Observability and Outcome Reporting

Deployment reports should categorize outcomes separately:

| Outcome | Meaning |
|---|---|
| Continued on v1 | Old execution continued on v1 runtime/definition |
| Restored on v2 | Old execution restored by v2 and continued accurately |
| Draft migrated | Work moved to a new execution using business data |
| Restart required | User directed to restart per policy |
| Expired/rejected | State no longer valid or intentionally declined |
| Unexpected failure | Out-of-contract failure requiring investigation |

These labels organize lesson reporting; they are not built-in Spring Web Flow enums.

Useful metrics include executions by version, restore failure rates, fallback restarts, successful/retried/conflicting migrations, and duplicate business operations. Avoid using unbounded session IDs or execution keys as metric labels.

Diagnostic logs can record build version, flow ID, state, snapshot source type, and protected correlation IDs. You do not need to log entire sessions or forms to determine upgrade compatibility.

## 15. Hands-On Exercise and Completion Criteria

Build two test application versions:

```text
v1: enterDetails → reviewApplication → done
v2: enterDetails → contactDetails → reviewApplication → done
```

V2 adds a required email and validation rules prior to confirmation. Then:

1. Create sessions and snapshots using v1 at input entry, review, and inside a subflow.
2. Attempt to read/resume them with v2; record where technical deserialization succeeds yet business rules are unmet.
3. Choose and implement a strategy for legacy executions in a test environment.
4. Test old tabs, browser Back, and retried requests after dropped responses.
5. Verify v2 has written snapshots before testing the planned rollback.
6. Clean up one test execution and prove another execution in the same session stays untouched.
7. Simulate an in-flight legacy request during cleanup to verify old state does not reappear.

Acceptance criteria:

- Sessions, conversations, snapshots, and drafts are cleanly separated in the design.
- Every flow has an explicit policy for existing executions.
- Compatibility fixtures are generated by the real v1 runtime.
- Tests cover resumption, subsequent writes, and rollback if committed to.
- Newly required data is never assumed already present in old snapshots.
- Draft migration checks authorization, revisions, retries, and duplicate prevention.
- Routing occurs prior to incompatible deserialization boundaries.
- Explicit v1 retirement criteria and scoped cleanup exist, covering in-flight requests.
- Restore, migration, and restart outcomes are reported accurately.

Upgrading a Web Flow application is complete when the fate of every in-flight journey is governed by a clear contract. The new runtime, old data, routing, and business rules must work together so users either seamlessly finish what they started or follow a safe recovery path.
