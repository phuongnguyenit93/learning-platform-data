# Testing a New Password After Rotation in PAM

## 1. Purpose of Testing

After changing a password, a Privileged Access Management (PAM) system must verify that **the new password is actually accepted by the right authentication source for the right account, via a fresh authentication**.

A successful password-change response alone is insufficient to conclude this. The vault may store the wrong version, the connector may have acted on the wrong object, or applications may continue using an old connection.

Testing must answer distinct questions separately:

1. Did it connect to the right resource and verify host identity?
2. Are the account and authentication source in the right scope?
3. Was the new password actually used, rather than another credential or cached copy?
4. Did the authentication source accept the fresh login?
5. Can the account perform required operations within its privilege boundaries?
6. Have consumers fetched and used the new version?
7. Have the old password, old sessions, and alternative access paths been handled per objective?

These outcomes are related yet cannot substitute for one another. This lesson focuses on designing tests, classifying outcomes, and storing evidence, without performing changes on a specific platform.

## 2. Distinguishing Levels of Evidence

| Observed Outcome | What Is Proven | What Is Not Proven |
|---|---|---|
| Rotation task ran | An execution or request occurred | Target changed and new password works |
| Source reported changed | Source returned apply result per mechanism | Consumers are using the new version |
| Vault holds new version | Management data was written | Authentication source accepts that value |
| Client created new connection object | Client performed a step | A fresh protocol-level auth session occurred |
| Fresh auth with right method succeeded | Password tested in defined context | App privileges suffice or old password is invalid |
| Representative operation succeeded | One function met criteria in scope | All consumers and all paths pass |
| Old password rejected with basis | One check or source status confirmed per scope | All old sessions have terminated |
| Session confirmed closed | Specific session ended | No other credentials or grants remain |

Do not have a single PASS flag without knowing which level it represents.

For example, a check may pass at the new-password authentication level while the overall rotation remains incomplete because a scheduled job has not updated. Reporting must preserve that distinction.

## 3. Defining Target Object and Testing Context

### 3.1. An Account Is Not Just a Login Name

Bind testing to:

- Account ID and identity scope.
- Authentication source: local, directory, database, issuer, or corresponding mechanism.
- Target ID, environment, and endpoint.
- Protocol and access path.
- Credential object and version under test.
- Rotation ID or change reference.
- Identity running the probe and permitted privileges.

Identical login names in two environments do not prove the right account was tested. A logical endpoint may also route to multiple nodes or multiple authentication layers.

### 3.2. Direct Paths and Application Paths Answer Different Questions

Direct checks to the source help determine whether the new password is valid. Application-path checks help determine whether consumers fetch the right password and connect through involved layers.

If the application passes through a proxy, the following may exist:

~~~text
Application -> authenticates to proxy.
Proxy -> fetches or holds upstream credential.
Proxy -> authenticates to target system.
~~~

Success at the first layer does not prove the later layer used the new password. Clearly define the question each probe is meant to answer.

### 3.3. Scope Must Have Clear Bounds

Do not test a new credential across numerous unplanned resources. Doing so can cause account lockouts, generate load, and distort verification scope.

Untested endpoints, nodes, or consumers must remain in their corresponding status rather than extrapolating from one success.

## 4. Establishing a Test Contract Before Rotation

A plan should specify inputs, preconditions, execution steps, and outcome criteria.

| Group | Content to Define |
|---|---|
| Identity | Account, source, target, environment |
| Credential | Permitted version reference |
| Method | Password or multi-factor flow involving password |
| Freshness | How to exclude inappropriate cached sessions or credentials |
| Trust | How host identity and transport channel are verified |
| Action | Authentication check and representative operation |
| Limits | Timeouts, attempt counts, rate, and scope |
| Cleanup | Closing sessions or handling created objects |
| Evidence | Metadata to record and data to mask |
| Recovery | Stop conditions, reconciliation, or escalation |

These requirements must fit the platform. Do not assume a client option carries identical meaning across all protocols.

### 4.1. Binding the Credential Version

If testing always reads an alias such as current, another task may have changed that alias before the probe runs.

Know which version the probe fetched and which rotation the result belongs to. If the system supports versioned reads or generation checks, use that mechanism per design.

Do not log passwords or simple password hashes to prove version. Use managed identifiers and metadata.

### 4.2. Defining Separate Criteria per Layer

~~~text
PASS_AUTHENTICATION:
  Right source, right account, right method,
  using version under test, with fresh authentication.

PASS_FUNCTION:
  Representative operation within authorized scope passes.

PASS_CONSUMER:
  Identified consumer used updated path and fresh authentication.

ROTATION_COMPLETE:
  Meets committed lifecycle conditions,
  including old credential, sessions, and dependencies if applicable.
~~~

These names are illustrative logical labels, not product states.

## 5. Protecting the Password During Testing

### 5.1. Fetching Secrets via Managed Mechanisms

The probe needs permission to read or use only the exact object, not read access to all secrets.

Use a secure credential reference, agent, or platform-supported mechanism. Plaintext values should exist only within the needed scope of the processing flow.

Do not pass passwords via visible command-line arguments, URLs, tickets, emails, or diagnostic log fields.

### 5.2. Controlling Tool Output

A client may print connection strings, requests, statements, or auth info on error. Inspect and configure sensitive-data handling before using it for rotation.

Do not mask passwords solely in the PAM UI while underlying connector logs, traces, or audits still retain values.

Error messages should also be classified and filtered rather than saving full raw responses uncontrollably.

### 5.3. Handling Formatting Properly

New passwords may contain characters needing proper handling for the transmission context. Encoding or string-concatenation bugs can cause a client to send a value different from the vault's.

Prefer supported credential-field passing mechanisms. Do not build connection strings or admin expressions by raw concatenation and assume every character passes intact.

Do not degrade password quality just to mask a formatting bug in an integration without assessing root cause.

### 5.4. Testing Without Creating Uncontrolled Copies

Do not write the new password into an ordinary temporary file and forget cleanup. If the platform requires temporary files or staging buffers, manage permissions, lifecycle, and diagnostics appropriately.

Clearing a variable reference in code does not prove all physical memory copies were wiped. Minimize exposure and harden the runtime environment rather than relying on unverified zeroization promises.

## 6. Guaranteeing a Genuinely Fresh Authentication

### 6.1. A New App Connection Is Not Necessarily a Fresh Target Session

A call to get a connection may simply borrow an existing one from a pool. A new client session object may reuse cookies, tokens, or an already-authenticated channel.

Use a method to create or identify a fresh authentication session at the layer under test. If unprovable, the outcome must explicitly state that limitation.

### 6.2. Excluding Alternative Mechanisms That Mask Passwords

Depending on the system, a client may automatically use:

- Integrated identity from the runtime environment.
- Valid tickets or tokens.
- Client keys or certificates.
- Cookies or logged-in sessions.
- Credential helpers or pre-stored data.
- Another fallback method.

If the goal is testing the password, do not let these methods silently produce a passing result.

However, never disable MFA or mandatory requirements just to "test the password alone." For multi-factor flows, design compliant verification and describe the context in which the password was verified.

### 6.3. Old Sessions Can Mask Failures After Rotation

~~~text
Before rotation:
  Session created using old credential.

After rotation:
  Session stays active.
  A read operation over that session succeeds.

Valid conclusion:
  Old session can still serve the tested operation.

Unfounded conclusion:
  New password has been accepted.
~~~

An independent probe can help test the new password without closing all production sessions. Execution must fit platform capabilities and granted permissions.

### 6.4. Confirming the Method Used

If the tool or source provides safe metadata on authentication method, compare it against the plan.

If only client config is available without full observability, record the basis and limitations of the conclusion. Do not record "password verified" when it is actually unknown which method produced success.

## 7. Trust, Network, and Host Identity

### 7.1. Connectivity Does Not Prove Right Target

Probes must verify host identity via protocol-appropriate mechanisms, such as certificate trust or host keys per deployment.

Connecting to the wrong endpoint that happens to accept the same account does not verify the rotation target. Keep target and authentication source in evidence.

### 7.2. Do Not Send Passwords When Trust Fails

Host verification failures must be handled as a separate layer. Do not bypass trust checks just to get a passing login result.

If a host key or certificate legitimately changed due to node replacement, have a procedure to verify and update trust.

### 7.3. Distinguishing Network Errors from Password Errors

Unreachable endpoints, DNS errors, TLS failures, or unresponsive proxies do not prove the password is wrong.

Accurate classification avoids performing another reset or rotation when the authentication source may already be working fine.

Likewise, do not treat a timeout as definitive proof authentication did not occur. The source may have processed it while the client missed the response; reconcile per platform capabilities.

## 8. Fresh Authentication Probe Workflow

### Step 1: Check Preconditions

Confirm rotation, account, source, target, and credential version under test. Check probe execution rights, attempt limits, and account status as observable.

If another task is modifying the same account, coordinate before interpreting results.

### Step 2: Fetch Exact Version via Secure Channel

Retain appropriate references and generation. Do not grab an arbitrary value from clipboard or stale config and call it the new password.

If unable to access the needed version, record an error at the secret-retrieval layer. Do not conclude the authentication source rejected the password.

### Step 3: Establish Fresh Authentication Context

Create or select a flow that does not reuse previously authenticated sessions. Constrain methods to the target while still meeting mandatory security policies.

Do not borrow from an old pool to verify a new password.

### Step 4: Verify Host and Connection

Check trust before sending credentials. Record target identity and path used within permitted scope.

### Step 5: Perform Authentication

Submit the credential via supported protocol and client mechanisms. Use only attempts within budget.

Record classified results; never record passwords or full sensitive responses.

### Step 6: Run Representative Operation if Needed

After authentication passes, perform a low-impact action matching real needs. This verifies privileges or functionality, not replacing authentication evidence.

### Step 7: Cleanup

Close probe sessions or connections. If temporary objects exist by design, manage their lifecycles and record incomplete items.

A probe authenticating successfully without closing connections can leave unintended sessions open. Cleanup must also be tracked on timeout.

### Step 8: Bind Outcome to Management State

Verify account, version, and generation still match before updating the rotation outcome.

If concurrent changes occurred, the result retains historical value for the check timestamp but must not automatically verify a newer version.

~~~mermaid
flowchart TD
    P["Identify account, target, and version"] --> C["Check permissions and preconditions"]
    C --> S["Fetch credential via secure mechanism"]
    S --> F["Set up fresh auth with exact method"]
    F --> T{"Trust and connectivity pass?"}
    T -->|No| N["Classify error; do not conclude password wrong"]
    T -->|Yes| A["Bounded authentication attempt"]
    A --> R{"Outcome clear?"}
    R -->|No| U["Record unknown and reconcile"]
    R -->|Yes| E["Record authentication outcome"]
    E --> Q["Check scoped functionality"]
    Q --> X["Cleanup and store evidence"]
    X --> V["Verify version before updating rotation"]
~~~

## 9. Platform Differences

| Object or Path | What Must Be Proven | Common Traps |
|---|---|---|
| Database | Fresh password auth session at exact source | Client borrows connection from pool |
| Directory or auth service | Fresh verification for exact identity and mechanism | Reuses pre-bound session or prior token |
| Admin server | Password used in permitted flow | Client keys or integrated identity auto-succeed |
| Network device | Exact node, account, and auth step | Login works yet elevation secret untested |
| Web interface | Fresh login flow under right conditions | Old cookies or SSO mask password step |
| Proxy or gateway | Each required auth layer tested | Tests only client-to-proxy |
| Workload exchanging password for token | New password accepted by issuer and app flow passes | Old token works even when password is wrong |
| Cluster or standby endpoint | Scope of nodes and change-reflecting sources understood | One passing node generalized to all nodes |

### 9.1. Login Passwords and Elevation Secrets May Differ

A network device or admin system account may log in at low privilege and require a separate privilege-escalation step.

Testing the login password does not prove the elevation secret rotated or works. Record targets and results separately.

### 9.2. Multi-Factor Paths

When policy requires additional factors, probes must follow the permitted flow. Do not strip factors to build a simpler test.

A multi-factor outcome must show which steps were verified. Do not blame the password alone if a subsequent factor was actually what got rejected.

### 9.3. Do Not Apply One Generic Command Across All Platforms

Account names, domains, database scopes, methods, and error states can differ.

Use appropriate clients or connectors and understand result semantics. Identical error codes on two systems do not guarantee identical causes.

## 10. Authentication, Authorization, and Functional Checks

### 10.1. Right Password Does Not Mean Permission to Do Everything

After successful authentication, an action can be rejected due to roles, grants, resource scope, or policy conditions.

If the probe attempts something beyond required permissions, that failure does not prove the password is wrong.

Conversely, do not grant extra administrative privileges just so an inappropriate test passes.

### 10.2. Representative Operations Must Match Objectives

A verifiable operation may include:

- Accessing the exact database or data scope.
- Reading an authorized status object.
- Executing a non-mutating API call.
- Opening a session under the expected role.
- Traversing the connection path consumers actually use.

Even read-only operations can return sensitive data. Select appropriate data and outputs; do not dump full configs or business data as evidence.

If actual needs include writes, verification must match scope, environment, cleanup mechanisms, and authority. Do not create unplanned production changes just to test a credential.

### 10.3. Recording Outcomes by Layer

Example:

~~~text
Fresh password authentication: PASS.
Role expected by plan: observed.
Representative read operation: PASS.
Representative write path: NOT_TESTED.
Consumer adoption: PENDING.
Old password handling: VERIFIED_SEPARATELY.
~~~

This presentation is illustrative. Do not collapse NOT_TESTED into PASS when summarizing.

## 11. Verifying Consumers Use the New Password

### 11.1. Independent Probes and Consumer Checks Have Different Goals

An independent probe can prove the source accepts the new password. It does not prove the application refreshed.

Examine each step:

~~~text
Vault has new version.
  -> agent or distribution mechanism received it.
  -> consumer reloads or is replaced.
  -> fresh auth session established.
  -> consumer representative operation passes.
~~~

An ACK from an agent proves only part of the flow.

### 11.2. Instances and Deployment Groups

One passing instance does not confirm all instances. Define test scope, rollout method, and required evidence level per group.

If sampling, state clearly it is sampling and note limits. Do not turn sample results into claims that everything was verified.

### 11.3. Infrequent Jobs and Standbys

End-of-month jobs or cold-start environments may not use the new credential during the deployment window.

An authorized representative check path, or a planned verification task with owner and deadline, may be needed. Do not run an impactful business job solely to test a password.

Unchecked statuses must remain visible when reporting rotation.

### 11.4. Desired Configuration

Runtime references updated while templates or pipelines stay old can revert the next deployment to an invalid credential.

Verification should include configuration sources within committed scope. This is state-persistence evidence, distinct from point-in-time login results.

## 12. Should the Old Password Be Tested?

### 12.1. Separate Verification Objective

The new password being accepted does not prove the old password is rejected. Some designs allow an overlap period; others stop the old password immediately for new authentications.

If rotation goals require stopping acceptance of the old password, gather corresponding evidence. Evidence may come from source state and supported checks, not necessarily always an intentional failed login.

### 12.2. Do Not Blindly Test Historical Versions

Do not take every previously stored password and test them sequentially across endpoints. That risks account lockouts, extra load, and wider exposure.

Consider attempt budgets, failures from consumers still using old values, and account status. Distributed attempts can still impact the same account.

### 12.3. If Performing Negative Checks

Verify:

1. Exact source and account.
2. Trust and connectivity pass.
3. Method is genuinely the password under test.
4. No alternative session or credential masks the outcome.
5. Attempt limits and lockout risk are managed.
6. Rejection outcome is clear enough to interpret.
7. Old password is not retained or logged outside permitted mechanisms.

If the error is account locked, unreachable source, or MFA failure, you cannot conclude the old password was disabled.

### 12.4. Do Not Use Old Sessions to Test Old Passwords

A session created before rotation can stay active even when the old password can no longer log in fresh.

Conversely, closing old sessions does not prove the old password lost validity. Both requirements must be tested separately.

## 13. Classifying Results Rather Than Lumping Into "Wrong Password"

| Result or Observation | Interpretation to Preserve |
|---|---|
| Cannot read secret version | Credential retrieval failure; no conclusion at source |
| Cannot verify host | Trust failure; stop sending credentials |
| Unreachable endpoint | Connectivity error; does not prove wrong password |
| Source confirms credential rejection | Evidence of auth failure in recorded context |
| Account locked or disabled | Account state blocks access; cannot infer password value |
| Password expired or change required | Lifecycle condition unmet for operational need |
| Authenticated via another method | Password not tested per objective |
| Auth passes yet action denied | Evaluate privileges or task scope |
| Timeout after sending request | Outcome may be indeterminate |
| Success via existing session | Insufficient evidence of fresh auth |
| Correct new password via fresh session | Passes auth condition within recorded scope |

Actual labels and error codes depend on the platform. Map from evidence sources rather than guessing root cause from generic message strings.

### 13.1. Preserving UNKNOWN or NOT_TESTED States

UNKNOWN means insufficient evidence to conclude. NOT_TESTED means that step was not executed per plan.

Both differ from password failure and from PASS. They require owners or follow-up actions when affecting rotation closure criteria.

### 13.2. Operational State Can Differ from Auth Outcome

A password may be right yet the account requires a password change on first use. That may be incompatible with a non-interactive workload.

Record authentication and usability conditions separately rather than treating an intermediate password acceptance as application readiness.

## 14. Retries, Timeouts, and Concurrent Changes

### 14.1. Attempt Budgets Must Be Tracked per Account

Multiple probe instances and consumers may simultaneously try a failing password. Per-worker local limits will not protect the account without proper coordination.

Calculate rate, count, backoff, and stop conditions over real scope. Do not retry infinitely merely because an error is labeled transient.

### 14.2. Distinguish Retrying Auth from Rotating Password Again

If a probe times out, do not generate another password and re-rotate to "fix" the outcome.

The source may have changed fine while the fault lies in trust, network, consumers, or testing tools. Classify and reconcile first.

### 14.3. Passing Results Can Become Stale

Another task may modify the account right after the probe. Thus, evidence requires timestamps, versions, and generations.

When updating management state, check that results still match the version under review. If generation changed, never use a prior version's PASS to certify the new version.

### 14.4. Halting a Task Does Not Mean Zero Side Effects

An authentication request may have created a session even if the client missed the full response. Perform cleanup or reconciliation per protocol and system capabilities.

Keep safe references to locate related sessions. Do not store raw credentials to resolve uncertainty.

## 15. Test Plan and Pseudocode

The following structures are illustrative models, not product syntax or directly runnable scripts.

### 15.1. Logical Plan

~~~yaml
verification_plan:
  rotation_id: rotation-042
  account_id: payment-service-account
  authentication_source_id: payment-db-identity
  target_id: payment-database-production
  credential_reference: managed-payment-secret
  credential_version_reference: version-13
  expected_managed_generation: 12

  authentication:
    intended_method: password
    preserve_required_factors: true
    require_fresh_authentication: true
    prohibit_unapproved_fallback: true

  probe:
    action_reference: approved-low-impact-probe
    target_scope_reference: recorded-endpoint-scope
    retry_policy_reference: account-safe-retry-policy

  evidence:
    record_secret_values: false
    record_method_and_freshness_basis: true
    record_cleanup_result: true
~~~

Fields express requirements only. Writing `require_fresh_authentication=true` does not automatically stop a library from using pools or cookies. Enforcement mechanics and evidence must exist.

### 15.2. Pseudocode

~~~text
verify_new_password(plan):
    verify_authority_and_scope(plan)
    verify_generation_and_version_reference(plan)
    check_account_retry_budget(plan.account)

    secret_handle = obtain_secret_through_approved_channel(plan)
    context = create_probe_context(plan)

    verify_target_trust(context, plan.target)
    configure_permitted_authentication_flow(context, plan)

    authentication_result = attempt_fresh_authentication(
        context, secret_handle, within_retry_budget
    )

    if authentication_result is ambiguous:
        record_safe_result(UNKNOWN)
        cleanup_or_track_pending_context(context)
        return UNKNOWN

    if not evidence_matches_expected_method_and_freshness(
        authentication_result, plan
    ):
        record_safe_result(AUTHENTICATION_NOT_VERIFIED_AS_PLANNED)
        cleanup_or_track_pending_context(context)
        return NOT_VERIFIED

    function_result = run_only_approved_probe(context, plan)
    cleanup_result = cleanup_or_track_pending_context(context)

    recheck_generation_before_publishing_result(plan)

    record_separate_results(
        authentication_result,
        function_result,
        cleanup_result,
        credential_version_reference
    )
~~~

The model does not assume every client returns identical metadata. Where basis to prove method or freshness is lacking, document limits rather than fabricating data.

Functional or cleanup outcomes must not obscure authentication outcomes. Likewise, a PASS authentication must not erase a still-pending cleanup.

### 15.3. Probe Permissions

The probe needs permission to use the exact credential and run the exact check action. JIT operational rights or task-scoped roles can be used where supported by the platform.

Do not grant read-all secrets, edit-all accounts, and disable-audit rights to an identity needing only to verify a password. JEA boundaries must exist at execution points, not just in role names.

## 16. Audit and Testing Evidence

### 16.1. Recommended Fields

A record needs sufficient info to understand results without containing secrets:

- Verification ID and rotation ID.
- Account, source, target, and endpoint scope.
- Credential object and version reference.
- Start time, end time, and reconciled management state.
- Expected method and basis confirming actual method.
- Basis confirming fresh authentication.
- Separate outcomes for authentication, function, and cleanup.
- Attempt count or reference to attempt budget.
- Evidence source and remaining limits.

Do not use password suffixes, secret screenshots, or simple hashes to "prove the right password was used."

### 16.2. Illustrative Event

~~~json
{
  "event_type": "password_verification_completed",
  "verification_id": "verification-081",
  "rotation_id": "rotation-042",
  "account_id": "payment-service-account",
  "target_id": "payment-database-production",
  "credential_version_reference": "version-13",
  "authentication_method_basis": "recorded-approved-client-and-source-evidence",
  "freshness_basis": "recorded-new-authentication-evidence",
  "authentication_outcome": "passed-for-recorded-scope",
  "function_outcome": "passed-for-approved-probe",
  "cleanup_outcome": "completed",
  "consumer_adoption": "verified-separately",
  "evidence_reference": "evidence-081"
}
~~~

This is synthetic data. Real records need timestamps and system-appropriate metadata; do not record PASS if basis fields are merely assumptions.

### 16.3. Evidence at PAM and at Target

PAM can prove it fetched version-13 and ran the probe per plan. Target logs can help confirm a fresh session or method as observable.

Link them via identifiers, timestamps, and appropriate context. Do not treat current account logs as proof of all past actions without clear linkage.

### 16.4. Scope of a Result

Evidence confirms at a point in time and context. It does not guarantee the password stays valid after another actor alters the account, policy, or endpoint.

Preserve point-in-time history. If re-testing after recovery, log a new event rather than altering old outcomes to match current state.

## 17. End-to-End Scenario: Probe Succeeds via Old Pool

### 17.1. Context

A payment application uses a database account. After rotation, the vault manages version-13. The application keeps running with a previously created pool.

A test task calls a connection-fetching function and runs a low-impact read operation. The function succeeds, so the dashboard wants to mark the new password verified.

### 17.2. What Is Missing

The borrowed connection may be an old connection. The read proves that connection still works, not that version-13 was accepted by the source.

Determine:

- Did the probe reuse a pool?
- Was the credential fetched by version or current alias?
- What was the actual authentication method?
- Are target and account in the right scope?
- Does a fresh auth session or equivalent evidence exist?

### 17.3. Redesigning Layered Verification

An authorized independent probe uses version-13, reaches the exact source over a verified channel, and establishes a fresh authentication via supported mechanisms.

The probe passing here confirms the new password at the source within recorded scope.

Next, consumers are checked per refresh or instance-replacement mechanisms. A fresh connection from the consumer path confirms the application applied the version per plan.

Both outcomes are stored separately; do not substitute independent probe results for consumer evidence.

### 17.4. A Permission Error Is Not a Password Error

Suppose the probe authenticated yet the test operation tried reading an administrative area the runtime account does not need.

If denied, the accurate outcome is authentication PASS, with test action inappropriate or privilege preconditions unmet per plan.

Do not grant administrative rights to "fix the password." Adjust the probe to a representative action for valid needs or handle permissions via a separate decision.

### 17.5. Outcome Report

| Part | Illustrative Outcome |
|---|---|
| Fresh auth with version-13 at source | Verified within scope |
| Read probe via old pool | Not used as new-password evidence |
| Consumer path post-refresh | Verified separately |
| Infrequent reconciliation job | Pending check per plan |
| Old password | Handled with separate evidence |
| Old sessions | Tracked per policy, not inferred from rotation |

Overall state must retain the pending job portion. If versions change during testing, re-evaluate the basis for updating current state.

## 18. Handling When the New Password Cannot Be Verified

### 18.1. Start at the Failure Layer

If secret retrieval fails, fix retrieval paths or permissions. If trust fails, fix trust. If the source rejects, check account, version, formatting, and source state.

Do not blindly re-rotate the password for every type of error.

### 18.2. Checking Sync After Rotation Timeout

The source may have changed while the vault failed to update or the client missed the result.

Reconcile known state using protected versions and permitted reconciliation plans. Do not try all historical passwords sequentially to find a working one.

An ambiguous source response must be recorded as unknown rather than converted into a deterministic candidate failure.

### 18.3. Do Not Publish Unqualified Credentials

If the workflow requires source verification before publishing to consumers, do not skip that gate merely to close the task.

If the system is already partially modified, plan recovery from actual state—completing vault updates, migrating consumers, or using an authorized recovery identity.

### 18.4. Do Not Default to Reverting to Old Passwords

The old password may be compromised, disallowed for reuse, or abandoned by consumers already on the new version.

Rollback, reconciliation, and roll-forward must weigh source, vault, consumers, and blast radius. One failing probe does not dictate the recovery choice.

### 18.5. Cleanup and Post-Recovery Evidence

Close lingering probe sessions where needed and feasible. Record unverified cleanup portions.

After remediation, rerun planned checks and log a new event. Do not mark all endpoints or consumers passing just because one path recovered.

## 19. Implementation Verification and Metrics

### 19.1. Scenarios to Verify

| Scenario | Outcome to Observe |
|---|---|
| Vault holds right version but target unchanged | Probe does not falsely record source accepted |
| Client holds old token or session | Does not use that success as password proof |
| Client borrows old pool | Freshness not inferred from surface API |
| Fallback method exists | Distinguished or blocked per approved plan |
| Host trust fails | Stops sending password |
| Right password yet lacks operation rights | Separates authentication and functionality |
| Account locked | Does not conclude candidate is wrong solely from lock state |
| Password requires further change | Records unmet operational condition |
| Alias or generation changes mid-flight | Does not publish PASS for wrong version |
| Timeout after sending auth | Records unknown state and cleans up as feasible |
| Multiple probes test concurrently | Account budget coordinated |
| Infrequent consumer | Unchecked portions kept visible |

Verification can use suitable environments and methods. Do not cause production account lockouts or mass session closures just to produce evidence.

### 19.2. Useful Metrics

- Rotations with fresh authentication evidence for the exact version.
- Probes lacking basis on method or freshness.
- UNKNOWN, NOT_TESTED counts and resolution times.
- Failures broken down by secret retrieval, trust, network, authentication, and authorization.
- Attempt counts per account and scope.
- Pending cleanups.
- Consumers verified for fresh authentication within managed set.
- Results invalidated by generation changes.
- Unchecked endpoints, jobs, or standby portions.

Do not use total probes returning success codes as the count of verified passwords. A probe can succeed via cache or bypass the authentication step needing verification.

### 19.3. Denominators and Limits

Pass rates across known endpoints do not prove coverage of the whole infrastructure.

Reports need scope, timestamps, and evidence basis. Do not place secrets or unnecessary sensitive data into metric labels.

## 20. Common Mistakes and Practice Exercise

### 20.1. Common Mistakes

| Mistake | Consequence | Mitigation |
|---|---|---|
| Treating source change success as tested | Candidate might not be usable | Fresh auth at exact source |
| Operating over old session as new-password PASS | False positive from surviving session | Design freshness and evidence |
| Treating new connection object as fresh connection | Pool may reuse session | Check at real authentication layer |
| Logging in with key or SSO yet recording password PASS | Fails to test required method | Bind and confirm method |
| Stripping MFA so probe runs easily | Alters security posture | Verify along permitted flow |
| Bypassing trust on certificate error | Risks sending credential to wrong target | Fix trust before sending |
| Lumping missing permissions into wrong password | Unnecessary rotation or reset | Separate authentication and authorization |
| Repeatedly testing old password | Causes account lockout | Bounded negative checks |
| Storing passwords or simple hashes in evidence | Creates exposure points | Use versions and references |
| Recording PASS by alias after alias changed | Confirms wrong version | Bind generation and timestamp |
| Independent probe passes so assuming all consumers switched | Misses caches, jobs, and standby | Verify consumers separately |
| Treating timeout as auth did not occur | May miss sessions or side effects | Record unknown and reconcile |
| Granting broad rights so probe turns green | Expands privilege beyond need | Choose properly scoped action |
| Altering history after recovery | Loses forensic traceability | Record new verification event |

### 20.2. Exercise

A team rotates the password of a network device admin account. The gateway retains an old session. The probe uses a client with a pre-stored login key, receives success, and performs a read operation. The dashboard marks the new password PASS. The team plans to test the old password several times to ensure revocation, unaware of how many failed logins other consumers are generating.

Answer:

1. Why is the current result insufficient to prove the new password?
2. Which methods and sessions must be identified?
3. Are all read errors caused by wrong passwords?
4. What is the risk of testing the old password under these conditions?
5. What evidence is needed separately for auth outcome, consumers, and revocation?
6. After fixing the probe, how should reporting preserve past history?

Analysis guidance:

- Success may stem from an old session or client key, not the new password.
- Identify source, account, actual method, freshness, and elevation steps if any.
- Operations can be denied by role or scope even after authentication passed.
- Attempt budgets must count across the account and other attempts; unknown state gives no basis for repeated testing.
- Separate evidence is needed for the new password, consumer paths, old password, and sessions.
- Prior results must remain scoped or reclassified with history; the new check is a distinct event.

## 21. Key Takeaways

Testing a new password must prove the exact credential is accepted by the exact source via a fresh authentication. Surviving connections, sessions, or operations are insufficient to draw that conclusion.

Authentication, functional privileges, consumer adoption, old password revocation, and session closure are distinct outcomes. Each requires suitable methods and evidence.

Keep passwords out of logs, limit retries per account, bind outcomes to versions, and clearly report UNKNOWN or NOT_TESTED. Assert only the scope that was actually verified.
