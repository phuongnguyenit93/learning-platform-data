# Dual Account Rotation

## Lesson Objectives

In the **Password rotation** chapter, dual account rotation is the model of alternating between two accounts for the same service need. While the application is using account A, the system prepares account B's credential, verifies B, migrates the application to B, and then handles A's credential and sessions. The next cycle can switch in the opposite direction.

In **Privileged Access Management (PAM)**, this model is useful for certain service accounts and access paths to sensitive infrastructure. It must be combined with permission inventory, least privilege, vaulting, ownership, dependency management, session monitoring, and audit evidence.

**Having two accounts enables phased transition; it does not by itself guarantee zero disruption.** Results depend on target system capabilities, how the application receives both username and password, and mechanisms for revoking old usage paths.

After this lesson, you will be able to:

- Distinguish dual account rotation from two passwords on a single account.
- Determine applicability conditions and limitations of the model.
- Design consistent credential bundles and selection-switching mechanisms.
- Coordinate preparation, publication, consumer migration, and revocation.
- Handle errors at each phase without causing state drift.
- Verify privileges, new connections, old sessions, and completion evidence.

## 1. What Problem Does the Two-Account Model Solve?

For an account that accepts only one active password, changing the password at the target can prevent un-updated consumers from opening new connections. If the application is updated first, the new password may not yet be accepted by the target.

Dual account rotation separates the preparation phase from the currently serving account:

~~~text
Initially:
  Consumer --> account A with current credential A
  Account B --> not yet selected for this serving flow

Preparation:
  Consumer --> A
  Management system --> create or change credential B and verify

Transition:
  Consumers gradually switch --> B
  A remains handled within a controlled transition window

Completion:
  Consumer --> B
  Old credential and sessions of A handled per policy
~~~

The benefit is being able to test candidate B before changing the consumer's selection. However, if the consumer does not support changing accounts or retains caches indefinitely, the model has not solved the problem.

### Three Easily Confused Models

| Model | Characteristics |
| --- | --- |
| Two alternating accounts | A and B are two distinct principals, each with its own credential |
| Two credentials on one account | One principal has multiple authentication materials with shared or differing validity |
| Admin account changing password for target account | One principal uses administrative rights to reset another principal |

A system may combine models, but they should not be called the same mechanism. This lesson focuses on two alternating principals for a single service purpose.

## 2. When Is the Model Suitable?

Evaluate the following conditions:

- The target system allows two principals serving the same need.
- The application can swap both username and secret as a consistent bundle.
- A method exists to grant required operational capabilities to each principal.
- The unselected account can be prepared and tested.
- Consumers have reload or transition mechanisms within acceptable timeframes.
- A method exists to stop consumers from continuing to use the old credential out of policy.
- Ownership, coordination, and evidence exist for the entire account pair.

### Cases Requiring Caution

| Case | Problem |
| --- | --- |
| Target has only a single built-in account | Equivalent principal pair may be impossible to create |
| Application hardcodes username | Changing password alone cannot switch accounts |
| Permissions or data tightly bound to principal | The two accounts may not behave equivalently |
| Many uninventoried consumers | Hard to know when the old account can stop serving |
| Clients fail to reload or hold secrets long-term | New selection is not applied in time |
| Uncontrolled access paths outside PAM | Cannot conclude all old usage has ended |

If conditions do not fit, evaluate alternatives such as improving secret reloading, using multiple credentials on one principal if supported, or migrating to an identity with an appropriate lifecycle.

Do not create a second full-privilege administrative account merely to make the model look easy to deploy.

## 3. Two Accounts Must Be Task-Equivalent, Not Just Share Role Names

A and B must be able to perform the same required tasks. However, "same role" does not guarantee identical behavior.

Examine per platform:

- Direct permissions, roles, groups, and inheritance.
- Resource scopes and access conditions.
- Object ownership.
- Namespaces, default schemas, or working environments.
- Identity-dependent data policies.
- Per-account resource limits and quotas.
- Tasks or configurations bound to the principal.
- Auditing mechanisms and workload attribution.

For example, B can log into the database yet lacks necessary permissions on objects owned by A. Simple login testing will not fully detect that difference.

### Least Privilege for Both

Each account needs only the capabilities fitting its task. If A currently holds excess permissions, copying them verbatim to B doubles the scope requiring protection.

Define the desired capability set first, deploy to both, and verify. Intentional differences must be documented rather than becoming unknown privilege drift.

Two accounts with similar privileges still represent two attack paths. Exposure must be bounded by usage policies, connection sources, credential lifecycles, and ability to disable the unselected account.

## 4. Distinguishing "Selected" from "Still Able to Authenticate"

In this model, the word "active" can be misleading. Specify which state is being referenced.

| State | Meaning |
| --- | --- |
| Selected for new requests | Current selector points consumers to this account |
| Able to authenticate at target | Target still accepts the account's credential |
| Has active sessions | Established connections or sessions exist |
| Unselected | Not the current selection, though not necessarily disabled |
| Old credential stopped | Old credential is no longer accepted within verification scope |
| Sessions handled | In-scope sessions terminated or in an accepted state |

An unselected account may still have active sessions. An account blocked from new logins may also have active sessions, depending on target mechanisms.

Therefore, do not use a generic "inactive" flag to conclude all three layers have ceased validity.

## 5. Logical Architecture

~~~mermaid
flowchart TD
    Consumer[Applications and jobs] --> Resolve[Logical credential resolver]
    Resolve --> Selection[Current selection and generation]
    Selection --> BundleA[Credential bundle A]
    Selection --> BundleB[Credential bundle B]
    Controller[Rotation controller] --> Selection
    Controller --> Vault[Vault and protected state]
    Vault --> BundleA
    Vault --> BundleB
    Controller --> Target[Target system]
    Consumer --> Target
    Controller --> Evidence[Audit and evidence]
    Resolve --> Evidence
    Target --> Evidence
~~~

These are logical responsibilities, not necessarily one-to-one with individual products.

### Logical Credential

Consumers request a stable reference for their task, such as "service A runtime credential." That reference resolves to A or B along with required metadata.

Applications should not guess the active account from filenames, timestamps, or even/odd rules.

### Physical Accounts

Both A and B must be inventoried and managed individually: principal ID, target, permissions, owner, credential, and state. At the same time, it must be known they belong to the same alternating pair.

### Controller

The controller manages transition state, prevents concurrent conflicting changes, publishes the selection, and tracks migration.

It must not treat a vault pointer update as proof that all consumers have finished switching.

## 6. Distributing Username and Password as a Consistent Bundle

A critical failure occurs when a consumer reads username A paired with password B because the two fields updated independently.

The distributed dataset must be consistent and may include:

~~~text
Principal ID
Login name or identifying details
Credential and version
Required authentication source or endpoint
Selection generation
Relevant lifecycle metadata
~~~

Exact storage depends on the solution. The idea is that consumers consume a versioned bundle rather than stitching together values read at different times.

### Immutable Bundles and Versioned Selection

A design can create a candidate credential bundle, verify it, and then update the selection to that bundle. Updating the selection requires concurrency control per platform capabilities.

However, an atomic change at the publication point does not make every consumer update simultaneously. Caches, reload schedules, and open connections still create a period where multiple states coexist.

### Do Not Log Secret Bundles

Records and audits should use bundle ID, principal, version, and generation. Do not log passwords or response payloads containing secrets.

Read permissions for bundle A, bundle B, and selection-change permissions must be designed clearly. Do not assume every consumer needs to browse or read the history of the entire pair.

## 7. Invariants to Maintain Throughout the Cycle

A design should have clear conditions:

1. Each principal and credential is mapped accurately to the target.
2. One authoritative coordination mechanism exists for the account pair.
3. Do not modify the standby account while consumers still use it outside the plan.
4. Candidate account is verified before publishing to new flows.
5. Consumers receive consistent username and credential bundles.
6. Coexistence periods have bounds and accountable owners.
7. Do not revoke the old account solely because the pointer switched.
8. Do not automatically revert to the old credential when it is no longer trusted.
9. Evidence exists for outcomes and indeterminate portions.

### Why Must the Standby Account Be Checked?

A slow consumer might still hold B from the previous cycle, even though current selection is A. If this cycle modifies B thinking it is "idle," that consumer can be disrupted.

Therefore, before preparing a slot, check its usage state within managed scope rather than looking only at the current selection label.

If evidence is insufficient, keep the unknown portion tracked, handle consumers, or decide based on risk level. Do not assume all caches have expired.

## 8. Illustrative Cycle: From A to B

### Phase 1: Confirm Initial State

Confirm:

- A is currently selected for new requests.
- Current selection generation.
- Consumers, reload methods, and observation scope.
- B can be prepared without impacting consumers still using it.
- Permissions and target mappings of both.
- No conflicting rotation operation is in progress.

If B is disabled, follow an appropriate preparation workflow so it can be verified. If B remains enabled while unselected, understand its current exposure and access permissions.

### Phase 2: Prepare B

Generate a new password using a cryptographically suitable random mechanism, meeting target constraints and differing from A's credential.

Apply the change at the authoritative source, hold protected candidate state, and verify the result. Handle indeterminate outcomes if a request was sent but the response was lost.

Do not publish B solely because a new value was stored in the vault.

### Phase 3: Verify B

Test fresh connections from the appropriate path and representative operations.

Confirm B has necessary permissions without expanding privileges beyond the goal. If errors stem from principal differences, fix the exact cause rather than granting broad admin rights.

### Phase 4: Publish the New Generation

Update selection to B with a new generation under concurrency control.

From here, newly loading consumers receive B per design. Consumers caching A or holding A sessions may not have switched yet.

Publication is a milestone in the cycle, not the end of the cycle.

### Phase 5: Migrate Consumers

Each consumer owner executes assigned work: reload, deploy, controlled restart, or equivalent mechanism.

Verify fresh connections using B and valid operations. Track each consumer or group with confirmed equivalent transition mechanisms.

### Phase 6: Handle A

When conditions are met, handle old credential A and related sessions per policy.

Execution may involve disabling login, rotating to an undistributed password, or another suitable mechanism. Each method has different impacts and must be verified.

If sessions of A remain, continue handling them or record an accepted state. Do not claim all access from A has ended solely because new connections are rejected.

### Phase 7: Stabilize and Prepare for Next Cycle

B is the selected account. A becomes the slot for the next cycle, with clear state and no old credential remaining in use out of policy.

The next cycle is not just swapping letter B for A. Re-verify permissions, consumers, slot state, and changes since the prior cycle.

## 9. Cycle States Must Represent Transitions

~~~text
Stable on A
      |
      v
Preparing B
      |
      v
B verified
      |
      v
B published, consumers migrating
      |
      v
Handling credential and sessions of A
      |
      v
Stable on B
~~~

Failure or indeterminate states can arise at every phase. There should not be merely two states, "A active" and "B active."

An operational record should track:

- Operation ID and account pair.
- Starting generation and intended published generation.
- Candidate credential version.
- Target change result.
- Selection publication result.
- Consumer progress.
- Old credential and session state.
- Items requiring reconciliation.

Do not store passwords in status fields or error messages.

## 10. Consumers, Caches, and Connection Pools

### 10.1. On-Demand Reload

If consumers can fetch the current bundle when opening new connections, inspect caches and error handling. Do not assume every connection open calls the vault.

### 10.2. Read Only at Startup

Consumers may need an appropriate deployment or restart. Know which instances switched and which have not.

Do not terminate A while mandatory instances still rely on A without a remediation plan.

### 10.3. Connection Pools

Pools may retain A connections while new B connections are created. Distinguish:

- Bundle B loaded.
- Connection B opened.
- Functionality works properly over connection B.
- No longer reliant on opening new A connections.
- Sessions of A handled per objective.

Closing or draining pools must match load and running tasks. Do not mass-close production sessions solely to check off a completion box.

### 10.4. Infrequent or Temporarily Inactive Jobs

A job that did not run during the transition window still needs assurance that its next run picks up the current bundle.

Verifying configuration, secret-loading permissions, and initialization behavior may be necessary. Do not use "no logs using A" as the sole proof the job switched.

Design-based assurances must be recorded distinctly from observed execution evidence. Where gaps remain, identify accountable owners and handling conditions.

## 11. Concurrency Control and Safe Publication

### One Account Pair Must Not Be Driven by Two Conflicting Cycles

If two controllers both observe A selected, one might prepare B while the other changes B again or publishes based on stale state.

Use pair-level coordination and selection-version checks prior to publication, such as compare-and-set against expected generation if supported by the platform.

### Time-Bounded Locks Alone Are Insufficient in All Situations

An old process may continue running after losing its lock. If still permitted to reset accounts, it can corrupt the new controller's state.

Determine how to block operations from processes that lost coordination authority—such as fencing at the execution path, an intermediary service gating operations, or equivalent exclusion mechanisms.

If the target cannot check versioned coordination authority, do not claim a simple lease prevents all stale operations. Design appropriate execution boundaries.

### Retries and Lost Responses

Resending a password change request can generate a different password. Resending a publication request can occur after the prior one already succeeded.

Operation IDs, durable state, and reconciliation rules are needed. Do not assume a timeout means no change occurred.

### Generations Must Distinguish Stale Updates

If reverting to A is necessary, assign a new generation to that decision. Do not reuse an old label in a way that prevents consumers from detecting a new transition cycle occurred.

Crucially, consumers must detect a new decision and never mix states from different generations.

## 12. Phase-Based Error Handling

| Failure Timing | Risk | Handling Approach |
|---|---|---|
| Before changing B | No candidate yet | Keep A in valid state, fix preparation preconditions |
| Change B lost response | Unknown password at target | Reconcile using protected candidate state |
| B authenticates but lacks functionality | Cutover could break service | Fix scoped permissions or config before publication |
| Publishing B failed indeterminately | Consumers may already see B | Determine actual generation before next action |
| Some consumers switched, others have not | Both principals in use | Track progress and remediate within acceptable window |
| Window expires with A consumers remaining | Conflict between security and availability | Escalation and authorized decision; do not hold open indefinitely |
| A revoked but sessions remain | Privileges may continue | Manage session lifecycle per objective |
| Controller recovers from stale state | May publish or reset wrongly | Reconcile selection, target, and ledger before continuing |

Do not let a generic "rotation failed" flag obscure the actual phase. Recovery decisions depend on whether B was published and which consumers may have received it.

### Failure Before Publication

If B has not been released and A remains trustworthy, the A flow can be kept while handling B per policy—provided it is certain publication did not occur.

### Failure After Publication

Once consumers may have received B, inspect state on both sides. Flipping the pointer back to A does not revoke B or guarantee all consumers revert.

A generationed transition plan, evidence, and handling for open connections are needed. Do not merely flip one value and assume the whole system returned to start.

## 13. Fallbacks and Rollbacks Need Boundaries

A client automatically trying A then B on every error can:

- Keep the old credential alive out of policy.
- Mask failed transitions.
- Generate numerous failed authentications and lockout risk.
- Use an account misaligned with current decisions.
- Complicate accountability and progress measurement.

If a design includes fallback, define exact conditions, time limits, read permissions, and evidence. Do not grant all consumers the entire secret history by default to hunt for one that works.

### When Reverting May Be Considered

Consider a prior path only when it remains trusted, valid, and aligned with current decisions.

Once the old credential has been revoked, do not re-enable it automatically just to reduce errors. Preparing a new bundle or a verified alternative may be necessary.

Any decision to revert must examine consumers that received the new generation and created sessions, rather than looking solely at the vault selection.

## 14. When Rotation Is Due to Suspected Compromise

Dual account rotation does not make a compromised source trustworthy.

If A is suspected compromised:

- Restrict usage of A per urgency level.
- Do not default to waiting for all consumers to migrate across a long window.
- Disruption may have to be accepted per response decision.
- Evaluate A's sessions, tokens, and derived privileges.
- Do not use old credential A as a routine fallback.

If the secret-receiving environment is suspected compromised, B may also be exposed upon distribution. Remediate execution paths, vault, policies, or affected consumers based on evidence.

Selecting B changes only the principal and credential used. It does not erase prior actions or other credentials created by a privileged principal.

## 15. Ownership, Authorization, and Audit

### Ownership for the Pair and Individual Accounts

Know who is accountable for:

- Purpose of the logical credential.
- Accounts A and B at the target.
- Permissions of both.
- Controller and reset privileges.
- Each consumer.
- Decisions when windows expire or incidents occur.

The PAM team operating rotation does not automatically become the business owner of every consumer.

### Authorization

The controller needs only assigned operations for the account pair in scope. Consumers need only to receive the appropriate bundle per design.

Permissions to change selection, edit mappings, or add accounts to pairs are sensitive capabilities. Someone editing mappings can redirect consumers to an unintended principal.

### Evidence

Correlate:

~~~text
Request and coordinator
       |
       v
Account pair, versions, and starting generation
       |
       v
Candidate preparation and verification
       |
       v
New generation publication
       |
       v
Consumer migration and valid operations
       |
       v
Credential revocation, session handling, and conclusion
~~~

At the target, A and B may appear as two distinct identities. Audits must preserve linkage to the same service and cycle while distinguishing principals, timestamps, and sessions.

Do not write passwords or secret-bearing response payloads into the timeline.

## 16. Example: API and Worker Switching from A to B

A service has an API and a background worker using a database account pair. A is currently selected. B was verified to have no in-scope consumers remaining before preparation.

### Preparation

The team confirms desired permissions, generates new credential B, and tests connectivity. B logs in yet lacks one capability needed by the worker.

The team fixes the exact required privilege per approved decision and checks representative operations. They do not copy all of A's admin rights if those were excessive.

### Publication and Migration

A new generation selecting B is published.

- API instances load the new bundle and open B connections successfully.
- The worker retains A because it loads configuration only at startup.
- Some A sessions from the API persist in pools.

The accurate state is "B published, migrating consumers and handling A," not yet complete.

### Finalization

The worker's consumer owner executes the planned switchover, testing fresh connections and valid operations.

The team drains pools and handles A sessions per policy, then revokes usability of old credential A. Verification distinguishes rejecting new logins from terminating sessions.

Once sufficient evidence exists, B is the stable selection. A enters a clear state for the next cycle.

### What to Avoid

If the controller started a new cycle preparing A before the worker migrated, it could disrupt an account still in use.

Do not rely solely on B being selected to allow the next cycle. Check the lifecycle state of the entire pair.

## 17. Illustrative Cycle Record

The following example is an **operational data description, not direct runtime configuration of a product**. The record contains no secret values.

~~~yaml
rotation_pair:
  reference: service-a-runtime-pair
  logical_credential_reference: service-a-runtime
  account_a_reference: service-a-account-a
  account_b_reference: service-a-account-b
  owner_reference: application-a-operations
  target_reference: production-database-a

operation:
  reference: rotation-operation-example
  source_generation: generation-example-31
  candidate_generation: generation-example-32
  from_account: service-a-account-a
  to_account: service-a-account-b

candidate:
  credential_version_reference: protected-version-b-new
  target_authentication: verified
  required_capabilities: verified

publication:
  selected_account: service-a-account-b
  generation: generation-example-32
  result: confirmed

consumers:
  api:
    new_connection: verified
    required_operation: verified
  background_worker:
    adoption: pending

retirement:
  old_credential: pending
  old_sessions: pending

decision:
  operation_state: migrating-consumers
  rotation_complete: false

evidence:
  secret_value_in_record: false
  operation_evidence_reference: protected-evidence-reference
~~~

Publication succeeded, yet consumers and retirement remain incomplete, so the cycle is not closed.

"Verified" fields require corresponding evidence. A client self-reported label does not substitute for verification at target and consumers.

## 18. Acceptance Criteria and Metrics

### Criteria for a Cycle

- Exact account pair, principals, and target.
- Candidate slot prepared without breaking consumers still using it.
- Candidate credential protected and verified.
- Required capabilities of the candidate account verified.
- Username and credential bundle distributed consistently.
- New selection has clear generation and publication outcome.
- In-scope consumers migrated per defined criteria.
- Old credential and old sessions handled per objective.
- Clear evidence, ownership, and exceptions.

No destructive action is needed to prove restricted privileges. Use assessment or environment methods matching impact levels.

### Metrics to Distinguish

| Metric | Meaning |
| --- | --- |
| Completed logical credential transition cycles | Outcome of the full defined workflow |
| Last password change per principal | Individual credential age of A and B |
| Coexistence duration | Period with multiple auth paths during transition |
| Unmigrated consumers | Dependencies still holding old state |
| Unhandled old sessions | Remaining active usability |
| Post-publication auth errors | Signs of bundle mismatch, cache, or config errors |
| Privilege drift between accounts | Functional and least-privilege risk |
| Indeterminate cycles | Work requiring reconciliation |

If alternating on cadence T, switching selection every T does not prove each principal rotated passwords every T. Measure actual schedules of A and B, including post-retirement slot handling.

Do not judge security solely by how many times the pointer switched.

## 19. Common Mistakes

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Confusing two accounts with two passwords on one principal | Wrong privilege and transition design | Identify actual identity model |
| Updating username and password independently | Consumers may receive mismatched bundles | Distribute consistently versioned bundles |
| Treating unselected slot as unused | Can break slow consumers | Verify lifecycle and usage scope |
| Testing only candidate login | Misses principal-bound permissions or behavior | Verify required tasks and boundaries |
| Marking complete upon pointer swap | Misses caches, consumers, and old sessions | Track distinct phases separately |
| Two controllers driving one pair | Password and generation drift | Enforce coordination, version checks, and block stale operations |
| Indefinite fallback to both | Keeps old path alive and hides migration failures | Constrain by conditions and evidence |
| Creating B with full privileges for easy migration | Doubles excess permissions | Design permissions by need |
| Disabling login and assuming sessions ended | Old capability may persist | Verify sessions via target mechanisms |
| Reverting to suspected-compromised credential | Restores exposure path | Choose trusted approach per response decision |

## 20. Self-Assessment Exercise

An application alternates between A and B. The controller rotated B's password and published B, yet the application reads username and password from two separate sources. Some instances receive a mismatched bundle. A worker still uses A. The team plans to revoke A immediately because B is now the current selection, and let clients auto-try both on errors.

Answer:

1. Why must the credential bundle be received consistently?
2. What did publishing B prove, and what did it not prove?
3. Why can you not conclude A is no longer used?
4. What risks does free fallback to both create?
5. What must the next rotation cycle check before preparing A?
6. If A is suspected compromised, how do handling decisions differ from routine rotation?

### Analysis Hints

**Credential bundle:** username and password of two principals cannot be mixed arbitrarily. Bundle IDs, versions, and proper update mechanisms are required.

**Publication:** proves the selection changed per confirmed outcome; does not prove consumers loaded it or old sessions ended.

**A still in use:** workers, caches, and pools may hold prior state. Check evidence and migration conditions.

**Fallback:** can extend old-version validity, mask failures, and generate bad auth attempts. If present, it must be strictly bounded.

**Next cycle:** confirm A no longer serves consumers outside plan, permissions and mappings remain right, and no conflicting operations exist.

**Suspected compromise:** may require stopping A earlier per response decision and accepting service impact. Do not use old A as a routine fallback path.

## 21. Key Takeaways

- Dual account rotation uses two distinct alternating principals for one purpose; it does not automatically guarantee zero disruption.
- Both accounts must fit required capabilities and adhere to least privilege.
- Username, credential, principal, and generation must be distributed as a consistent bundle.
- Being unselected does not equate to no longer authenticating or having no sessions.
- Cycles must cover preparation, publication, consumer migration, and handling old credentials and sessions.
- Concurrency control, durable state, and reconciliation prevent mutations from stale data.
- Accept completion only on verified portions; fallbacks, exceptions, and suspected compromises require separate authorized decisions.
