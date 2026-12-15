# Credential theft: detecting credential theft in PAM

## 1. Lesson objectives

**Credential theft** is the unauthorized acquisition of passwords, keys, tokens, or authentication material to use another entity's identity. In Privileged Access Management (PAM), the impact can extend far beyond a single unauthorized login: an attacker can operate servers, read sensitive data, modify security configurations, or use a service identity to reach multiple systems.

This lesson focuses on **detecting and investigating** credential theft targeting administrative accounts, service accounts, and sensitive infrastructure. The goal is to recognize suspicious event chains, distinguish evidence from speculation, and coordinate access revocation and evidence preservation.

After this lesson, you will be able to:

- Distinguish between a credential being stolen and a credential being used without authorization.
- Identify the log sources and data fields required to track a credential across the vault, PAM sessions, and target systems.
- Formulate detection hypotheses based on behavior, permission scope, and JIT/JEA context.
- Triage alerts, handle common false-positive scenarios, and recognize visibility gaps.
- Plan containment, credential revocation, and recovery verification tailored to the identity type.

A successful login only proves that the authentication mechanism accepted the request. It does not prove on its own that the entity using the credential is the authorized principal.

## 2. Which credentials need protection?

Credentials are not limited to passwords. In PAM, it is necessary to inventory authentication material and delegation mechanisms that can grant privileged access.

| Type | Example within PAM scope | Detection considerations |
|---|---|---|
| Password | Local administrator account password, database account password | Need to correlate password reads or checkouts with usage; a valid login does not rule out theft |
| Private key | SSH key of an administrator or automated job | Identify by key ID or fingerprint; if the public key remains trusted, a copied private key may still be usable |
| API key and application secret | Identity used to call administrative APIs | Must know the application, workload, environment, and allowed API set |
| Access token | Time-bounded token issued to a human or workload | Need to track issuance session, lifetime, scope, and revocation capability of the issuing system |
| Certificate with private key | Machine or workload identity using certificate-based authentication | Track serial, issuer, and workload binding; possessing only the public certificate does not equal possessing the private key |
| Derived authentication material | Password hash or ticket that can be abused in certain authentication mechanisms | Never assume only plaintext passwords are valuable to an attacker |
| Supporting authentication material | Recovery codes, authentication factors, or already-authenticated sessions | Need to distinguish factor compromise, session hijacking, and password theft to choose the right response |

**A secret is different from a secret identifier.** Detection systems typically need `credential_id`, secret version, key fingerprint, token ID, or session ID; there is no need to store raw secret values in the SIEM.

For tokens or authentication mechanisms without a built-in safe identifier, a correlation linkage must be designed at the issuing source. Do not log full tokens just to solve correlation difficulties.

### 2.1. Human identities and service identities

For an administrator, a legitimate workflow typically includes a requester, an approver, an access device, a time window, and a target system.

For a service account, the corresponding context may be a pipeline, deployment version, workload identity, schedule, and environment. You should not apply a "no per-use human approver" criterion to a service that is automatically authorized by policy.

A service account suddenly used in an interactive session can be suspicious, but it must be cross-checked against operational documentation. Some legacy systems still have approved exceptions; exceptions must have an owner, scope, and expiration date.

## 3. Distinguishing four commonly confused states

### 3.1. Exposed credential

A credential appears where it should not be, such as in application logs, unprotected configuration files, support tickets, or source code repositories.

This is an exposure incident even if no unauthorized use has been observed yet. Do not wait for an anomalous login before handling a secret that has become public.

### 3.2. Stolen credential

There is evidence that an unauthorized principal obtained the credential. Evidence may come from endpoint investigation, data loss controls, or incident analysis results.

A single API call reading a secret from a valid identity is not sufficient to conclude theft. You need to verify whether that principal was authorized to read that specific secret in that specific context.

### 3.3. Unauthorized credential use

There is an unauthorized authentication event or API call using that credential. A credential can be abused long after it was stolen.

If only usage behavior is observed, the investigative conclusion should be "suspected unauthorized credential use," not a claim that the exact time and method of credential theft have been established.

### 3.4. Abuse of legitimate privilege

A user holds legitimate permissions but uses them outside the approved purpose. This may be insider misuse, account takeover, or an operational mistake.

PAM must address the risk of the action, but root-cause classification must rest on evidence. Executing an out-of-scope command does not by itself prove credential theft.

| Observation | What can be concluded immediately | What cannot be concluded immediately |
|---|---|---|
| A secret is in a log readable by unrelated parties | The credential has been exposed | Someone has already extracted or used the secret |
| Administrative access from an unrecorded device | An anomaly exists relative to current data | It is definitely an attacker |
| A key is confirmed copied outside allowed scope | A loss of key control event occurred | Every previous action using the key was malicious |
| A session runs a task outside the granted scope | Signs of scope violation exist | The root cause is password theft rather than privilege abuse |

## 4. Where does credential theft occur in the privileged access chain?

A managed PAM flow may consist of:

```mermaid
flowchart LR
    A[Human or workload requests access] --> B[Policy check and approval]
    B --> C[Issue JIT privilege or credential]
    C --> D[Establish session or call API]
    D --> E[Action on target system]
    E --> F[End session and revoke privilege]
    C -. Credential may be copied .-> G[Use outside managed flow]
    G --> E
```

The diagram shows why monitoring only the vault is insufficient. A credential can be issued through the proper workflow and then used out-of-band afterward. Conversely, an administrative account existing outside PAM inventory can be used without generating any vault event.

Key observation points include:

1. **Before credential issuance:** access requests, policy changes, requesting device, and requesting identity.
2. **During credential issuance or read:** which secret, which version, who read it, from which workload, and linked to which request.
3. **During use:** authentication method, target resource, session, source address, and outcome.
4. **Post-authentication:** privilege changes, sensitive operations, data access, and chained activity.
5. **At termination:** whether JIT privileges were removed, whether tokens expired, and whether credentials were rotated according to policy.

The level of control depends on architecture. Some systems issue a reusable credential; some broker the session; some issue short-lived tokens. Never assume every PAM solution hides credentials from users or can terminate every session.

## 5. Building the data foundation before writing rules

### 5.1. Log sources to correlate

| Source | Primary question | Known limitations |
|---|---|---|
| Vault or secrets manager | Who read, created, modified, or rotated which credential? | Does not necessarily see every credential use after issuance |
| JIT/JEA orchestrator | Which privilege was granted, to whom, for what duration and scope? | A granted privilege does not prove every action within the window is authorized |
| PAM gateway or proxy | Which sessions traversed the control point, who opened them, and to where? | Cannot see direct access paths if those paths still exist |
| IdP and authentication systems | Which identity authenticated, by what method, and from which device? | Not every local account or API key goes through the IdP |
| OS, databases, management APIs | Was the credential used and what actions occurred? | Log quality depends on configuration and target logging capabilities |
| Endpoint or workload runtime | Are there signs of anomalous access to authentication material? | Absence of alerts does not mean an endpoint is uncompromised |
| CMDB, account inventory, deployment changes | Are resources, owners, and changes valid? | Stale inventory data can produce false correlations |

A "no PAM session found" event is only meaningful when you know that the resource is required to go through PAM and that session telemetry has been collected completely.

### 5.2. Minimum correlation fields

A conceptual schema may look like this:

```yaml
event_id: evt-example-1001
event_time: "2026-11-20T02:10:00Z"
ingest_time: "2026-11-20T02:10:04Z"
event_type: credential.read
actor_id: user-admin-17
actor_type: human
subject_account_id: account-db-admin-02
credential_id: credential-db-admin-02
credential_version: version-08
request_id: req-example-51
approval_id: approval-example-51
pam_session_id: null
source_device_id: managed-device-08
source_ip: 192.0.2.10
target_resource_id: database-prod-example
result: success
```

This is illustrative data, not a mandatory product schema. Addresses in the example do not represent real infrastructure. A `null` value indicates no data in that field; it is not automatically evidence of a violation.

Distinguish between:

- `actor_id`: the human or workload making the request.
- `subject_account_id`: the privileged account being accessed or used.
- `credential_id`: the credential object that was issued or used.
- `pam_session_id`: a specific managed session, if any.
- `request_id` and `approval_id`: linkage to the approved authorization.

If multiple people share an administrative account, the target account name alone is insufficient to trace the actor. You must preserve the mapping between individual identity, credential checkout, and access session.

### 5.3. Time normalization and late-arriving data handling

Use event generation time to build timelines; keep ingestion time separate to measure latency. Synchronize clocks and normalize time zones before comparing events.

If vault logs arrive a few minutes after target logs, a rule running too early may report "no credential checkout." The correlator needs a late-event window and a mechanism to update findings.

A time window is only an approximation when no linking ID exists. Lower confidence must be noted explicitly, especially when an account has multiple credential checkouts close together.

### 5.4. Data quality is part of detection

Monitor at least the following conditions:

- A log source stops sending or drops sharply in volume.
- Critical identifier fields are missing.
- Service-account-to-workload mappings become stale.
- Collector version changes alter field names.
- Ingestion latency exceeds the correlation window.
- Clock skew makes valid events appear outside the JIT window.

When data is missing, the outcome should be "insufficient evidence to correlate" or a separate data-health alert. Do not turn "not observed" into "does not exist."

## 6. Core detection hypotheses

### 6.1. Credential used from an out-of-scope source

**Hypothesis:** a credential was copied and used from a device or workload different from where it was issued.

Correlate the following factors:

- Account and credential being used.
- Approved device or workload.
- Target resource and environment.
- Valid authorization window.
- Relationship between the source address observed at the target and any gateway, NAT, or proxy.

**Example:** a production pipeline secret intended only for registered runners appears in an administrative API request from a personal workstation. The signal is stronger when workload or device identity is available rather than just an IP difference.

**Common false positives:** runner replacement, failover, NAT change, or gateway change with un-updated inventory. Do not create permanent broad-subnet exceptions just for a single valid deployment.

### 6.2. Credential used after JIT privilege expires

**Hypothesis:** a credential remains valid or a session persists after temporary privileges should have ended.

Distinguish among:

- A session opened within the valid window and permitted by policy to continue.
- A session that should have been terminated but was not.
- A new authentication after the expiration timestamp.
- JIT privileges removed in the orchestrator but not yet removed on the target.

Post-expiration usage may be a policy enforcement bug rather than credential theft. Even so, it remains a risk that must be addressed.

### 6.3. Anomalous multi-credential reads followed by multi-target access

**Hypothesis:** a compromised identity is harvesting secrets and expanding its access footprint.

Do not simply count total reads. Examine:

- Number of distinct credentials and their sensitivity.
- Whether this identity was previously authorized to manage those targets.
- Whether a deployment or recovery job explains the access sequence.
- Whether read credentials are used shortly afterward.
- Whether post-authentication actions exceed the work scope.

A legitimate secret-rotation job may also read or update many objects. Baselines must separate such automated tasks from human administrative sessions.

### 6.4. Successful login not matching a mandatory PAM workflow

**Hypothesis:** a credential was used to connect directly to a target, bypassing the PAM control point.

Apply this only after verifying that PAM traversal is mandatory for the account, resource, and access method in question. Authorized break-glass accounts may follow a different workflow, though they still require dedicated logging and review.

Increase confidence using independent signals such as an unfamiliar device, newly added privileges, recently exposed credentials, or sensitive tasks with no matching request.

The absence of `pam_session_id` in target logs is not enough to conclude a bypass, because the target may not log that field.

### 6.5. Service account shifting to interactive behavior

**Hypothesis:** a service credential is being used by a human or an unexpected process.

Signals include interactive sessions, source access outside the workload set, access to new targets, and administrative operations outside the service's function.

Interpreting logon type or client type must rely on the specific system's log field semantics. Do not infer "interactive" from a tool name alone.

### 6.6. Old credential still used after rotation

**Hypothesis:** an uncontrolled copy of the credential exists or the revocation process is incomplete.

Separate the following possibilities:

- A legitimate application has not updated its secret and is failing authentication.
- An unauthorized source is still attempting to use the old credential.
- The old credential still authenticates successfully because the target accepts multiple keys or methods simultaneously.
- A token issued before rotation remains valid under its own lifecycle.

If logs only record the account name without key ID or version, do not assert with certainty that the "old version" was used. In that case, investigate authentication configuration and usage sources.

### 6.7. Endpoint indicators paired with privileged authentication events

**Hypothesis:** suspicious activity involving authentication material occurred on an endpoint, followed by administrative access from an unusual source or context.

Value comes from the evidence chain: endpoint alert, timestamp, identity active on the host, potentially affected credentials, and subsequent usage events.

Do not include credential contents in investigation events. Store identifiers, affected scope, and technical evidence under access-controlled procedures.

## 7. Designing explainable correlation rules

### 7.1. Start with a concrete question

A useful rule should answer:

> Was there a privileged account usage outside the source, target, or time scope of its corresponding grant, while control telemetry was sufficient for correlation?

This question is clearer than "detect credential theft with AI" because it has testable inputs, conditions, and conclusion boundaries.

### 7.2. Pseudocode for a correlation flow

```text
FOR each successful privileged authentication:
    resolve canonical account, target, source device or workload

    IF required telemetry is incomplete:
        create or update telemetry-health finding
        mark authorization correlation as INDETERMINATE
        continue with other available detection signals

    grants = find grants matching:
        account identity
        authorized target
        effective time window
        source or workload constraints
        supported credential/session linkage

    IF no matching grant exists:
        create finding "privileged use without matching authorization"

    IF credential exposure evidence exists:
        attach exposure evidence to the same investigation

    IF sensitive post-authentication action exists:
        attach action evidence and raise investigation priority
```

This is illustrative logic, not a query for direct SIEM execution. When implementing, map to your actual schema and handle duplicate logs, late-arriving data, and the system's authorization model.

A rule may return "no matching grant" without yet establishing that a credential was stolen. Alert titles and explanations should reflect this exact level of conclusion.

### 7.3. Every finding needs evidence and rationale

An alert record should include:

```yaml
finding_type: privileged_use_outside_grant
account_id: account-db-admin-02
target_resource_id: database-prod-example
authentication_event_id: evt-example-1002
grant_match: none_after_late_event_window
telemetry_health: sufficient_for_this_correlation
observed_source_device_id: unmanaged-device-example
expected_source_scope: approved_admin_devices
credential_exposure_evidence: not_observed
interpretation: suspected_unauthorized_credential_use
decision: analyst_review_required
```

The field `credential_exposure_evidence: not_observed` does not mean the credential was never exposed. It only records that current data sources have not provided that evidence.

Analytics platforms must protect alert records because they contain details about privileged accounts, sensitive resources, and control structures.

### 7.4. Separate impact from confidence

**Impact** depends on the account's privileges, the target resource, and the actions that can be performed.

**Confidence** depends on evidence quality and the degree to which legitimate explanations have been ruled out.

| Scenario | Potential impact | Initial confidence | Handling direction |
|---|---|---|---|
| IP changed but same managed admin device and valid request | Depends on account privileges | Low if only IP changed | Correlate network and device records |
| Admin account logs in from unmanaged device with no matching grant | High | Medium to high if logs are complete | Priority investigation, verify with owner |
| Secret confirmed exposed, then used out of scope | High | High for suspicious use | Trigger incident response workflow |
| Service account fails authentication after rotation from known workload | Possible availability impact | Low for credential theft hypothesis | Check deployment and secret update |

Do not turn an arbitrary score sum into a "probability of compromise" without calibration. Priority scores are only a way to order operations team workload.

## 8. Example investigation of an event sequence

Suppose an administrator is granted maintenance access to a production database from 09:00 to 09:30. Policy requires going through the PAM gateway and only from a registered admin device.

The timestamps below use the same normalized time zone:

| Time | Observation | Initial meaning |
|---|---|---|
| 09:01 | Maintenance request approved | Basis exists for granting access within request scope |
| 09:03 | Vault issues credential for linked PAM session | Credential issuance flow observed |
| 09:05 | Target login through gateway per policy | No scope deviation seen yet |
| 09:12 | Another login to the same account from a device outside the allowed set | Sign of anomalous usage |
| 09:13 | Second session performs permission changes outside the maintenance request | Increases impact and investigation priority |
| 09:15 | No matching gateway session found after waiting for late logs | Reinforces out-of-band access hypothesis |

### 8.1. What is known

There are two usage contexts for the same account; the second session differs from the approved source and performed out-of-scope actions.

### 8.2. What remains unknown

It is not yet known where the credential was obtained, who actually controls the unapproved device, or whether there is a valid exception path not yet ingested into telemetry.

It is also uncertain whether both sessions used the same credential type if the target account accepts multiple authentication methods. Check key ID, method, or issuing-source telemetry if available.

### 8.3. Next checks

1. Verify timestamps, account mapping, and log source health.
2. Check the policy applicable to that exact resource and time.
3. Cross-check devices, gateways, network changes, and approved exceptions.
4. Verify the second session and all changes made on the target.
5. Check for exposure indicators or unauthorized credential access.
6. Coordinate with the owner and response team to contain based on risk level.

Contact the administrator via a pre-established out-of-band channel. If their chat or email account might also be compromised, confirmation from that same account is insufficient to close the incident.

## 9. Responding when credential theft is suspected

Detection only creates value when it leads to an appropriate decision. The goal is to stop unauthorized use, protect services, and preserve investigative evidence.

### 9.1. Scoping before and during containment

Identify:

- Potentially involved human identities, service accounts, and credentials.
- Resources accessed and privileges granted.
- Active sessions, tokens, and derived credentials still valid.
- Service dependencies that could be impacted by revocation.
- Authorization levels permitting automated or manual responder actions.

When indicators are clear and impact is high, do not wait for every analysis to finish before applying pre-approved containment measures. Evidence collection should proceed in parallel as feasible.

### 9.2. Choosing actions by credential type

| Subject | Actions available depending on system capability | What must be verified |
|---|---|---|
| Admin password | Change password and update vault | Whether already-issued sessions or tokens remain active |
| SSH key | Remove trust for affected key, issue replacement key | Whether all targets trusting the key have been updated |
| API key | Revoke key and issue appropriately scoped replacement | Whether legitimate apps switched to the new key successfully |
| Token | Revoke or block via mechanisms supported by the system | Remaining lifetime and actual revocation scope |
| Service identity | Isolate workload, rotate credentials, and update dependencies | Whether disruption occurs and whether controlled recovery exists |
| Temporary privilege | Remove JIT privilege and terminate sessions if required by policy | Whether revocation has actually taken effect on the target |

Changing a password does not guarantee all authenticated sessions are terminated. Rotating a secret in the vault does not by itself prove the old secret is invalidated across all target systems.

MFA reduces certain authentication risks, but it is not proof that credentials or sessions cannot be hijacked. Examine authentication methods, session lifetimes, and controls along the actual usage path.

### 9.3. Preserving evidence

Store relevant data according to incident scope:

- Event IDs, timestamps, log sources, and time-sync status.
- Access requests, approvals, PAM sessions, and identity mappings.
- Credential read, issuance, modification, or revocation events.
- Actions on target systems and configuration change evidence.
- Containment decisions: who executed them, when, why, and the outcome.

Preserve raw logs where possible, control access, and track collection custody. Integrity hashes help detect alterations to collected data; by themselves they do not prove the log source accurately captured all real-world events.

Do not attach active passwords, private keys, or tokens to tickets. If evidence contains secrets, store it in an appropriately controlled evidence repository and revoke the credential per procedure.

### 9.4. Post-revocation verification

An incident is not resolved simply because a "rotate" operation returned success.

Verify that:

1. Affected credentials can no longer authenticate to relevant targets, using an approved verification method.
2. Sessions or tokens requiring termination can no longer be used.
3. Legitimate workloads use the new credential and operate normally.
4. Additional privileges or backdoor access mechanisms created by the suspicious session have been investigated.
5. Log sources continue recording the recovery process.
6. Continuing alerts are evaluated rather than bulk-closed because the secret was changed.

The fact that an old credential no longer works does not undo privilege changes created prior to revocation.

## 10. Controlled testing of detection capabilities

Use test environments, accounts, and credentials dedicated to exercises. You can test rules using synthetic events before generating real authentication activity in the lab.

You do not need to perform credential-theft techniques to test a rule that detects out-of-scope usage. You can generate authorized access flows in the lab and simulate the correlation context.

### 10.1. Test matrix

| Case | Input data | Expected result |
|---|---|---|
| Legitimate access | Grant matches source, target, and time | No out-of-scope finding generated |
| Unauthorized source | Authentication occurs from device outside grant scope | Finding generated with wrong-source reason |
| Outside time window | New authentication after grant expiration | Finding generated or escalated per session policy |
| Missing vault logs | Target logs present while vault source is missing data | Marked as missing data; do not assert certainty of no grant |
| Late-arriving logs | Grant arrives after auth event within processing window | Correlation updated, avoiding persistent known false alert |
| Valid service task | Multiple secret reads from approved workload | Does not misapply human-admin baseline |
| Exposed secret | Exposure evidence exists even without observed usage | Triggers exposure handling workflow per procedure |
| Revocation complete | Old credential fails, new credential works, old sessions handled | Technical evidence exists for recovery |

For each case, record inputs, expectations, actual results, and evidence fields. Results must be reproducible by others.

### 10.2. Testing correlation edge cases

In addition to simulated attack cases, test normal failure and edge conditions:

- Same account name in two different environments.
- Multiple users sharing one target account.
- Multiple gateways or NAT paths.
- Events resent or arriving out of order.
- One credential issued for multiple targets under policy.
- Valid workload changes not yet synced to inventory.
- Systems not providing key ID or credential version.

If a case cannot be distinguished due to missing source data, document the limitation rather than adding an assumption and treating it as hard evidence.

## 11. Measuring effectiveness and improving controls

Do not evaluate quality solely by alert volume. A team receiving many alerts without knowing which identity or target is affected can still respond very slowly.

Useful metrics include:

- Percentage of privileged accounts and resources with required log sources.
- Percentage of privileged authentications linkable to a specific person or workload.
- Latency from event to finding and from finding to triage decision.
- Percentage of alerts closed due to missing data or inventory errors.
- Percentage of revoked credentials with target-side verification evidence.
- Number of active exceptions with an owner and expiration date.
- Detection coverage across the test cases defined in the matrix.

False-positive rates must be based on alerts triaged under consistent criteria. Alerts lacking sufficient data should not be automatically grouped as "benign."

If you only know the outcomes of alerts the system generated, you cannot fully compute the false-negative rate. You can use a known set of test scenarios to measure coverage against that set, while stating its limitations.

Investigation findings should also feed back into PAM improvements: removing unowned accounts, reducing standing privileges, shortening credential lifetimes, binding workloads, enforcing managed access paths, and revoking privileges on time. Every change should be tested against legitimate service operations.

## 12. Thinking traps to avoid

**"A successful login means a legitimate user."** The authentication mechanism can accept a valid credential even when the user is unauthorized.

**"Credentials in a vault cannot be stolen."** Credentials can be exposed after issuance, at the consuming workload, or on an access path not yet onboarded to PAM.

**"An unfamiliar IP proves an attack."** IP is a contextual attribute; NAT, proxies, network changes, and failover must be considered.

**"No secret-read log means no credential was used."** The secret may have been issued earlier, exist outside the vault, or the log source may be missing.

**"Once rotated, the incident is over."** Active sessions, tokens, other keys, or newly created privileges may remain valid.

**"Exceeding a secret-read threshold always means theft."** A legitimate rotation or recovery job can also have high frequency. Thresholds must incorporate role and context.

**"Having an approval means every action is permitted."** Approvals are scoped by target, time, source, and task type. Those limits must be checked against actual actions.

**"Logging secrets makes investigation easier."** This creates additional exposure points. Use identifiers and source-side linkage, and protect investigative data.

## 13. Self-check exercises

### Scenario 1: service account changes source

A service account reads a secret from a new runner after the deployment team migrates infrastructure. The management API records access from an IP not yet in the baseline.

You need to verify workload mappings, deployment changes, permission scope, and inventory update schedules. A new IP alone is insufficient to conclude credential theft. If the new runner is outside the allowed scope, the policy deviation still needs to be addressed.

### Scenario 2: missing session telemetry

The target system logs an administrative login, while the gateway collector stopped sending logs during the same period.

The accurate conclusion is insufficient data to correlate the gateway flow. Continue investigating with independent sources while opening a log-health issue; do not assert with certainty that PAM was bypassed.

### Scenario 3: old credential after rotation

After rotating a secret, a known workload repeatedly fails authentication, while an unfamiliar source has one successful authentication.

You must determine which credential types each source is using, the application update rollout status, and whether other authentication methods exist. One success under the same account name does not by itself prove the old secret remains valid if credential identifiers are absent.

### Scenario 4: secret pasted into a ticket

No anomalous login has been observed, but an administrative credential appeared in a broadly readable ticket.

Exposure alone is sufficient grounds to trigger the appropriate revocation workflow. Determine who could access the ticket, preserve evidence, handle copies per procedure, and monitor usage; do not wait for a behavioral alert before reacting.

## 14. Key takeaways

Detecting credential theft in PAM is a problem of linking **identity, credential, granted privilege, session, and target action**. The clearer the identity linkage maintained, the less operations teams must guess from an IP address or shared account name.

An effective detection system must distinguish between exposure evidence, signs of unauthorized use, policy deviations, and data gaps. Response must verify revocation effectiveness on actual target systems while checking remaining sessions and privilege changes.
