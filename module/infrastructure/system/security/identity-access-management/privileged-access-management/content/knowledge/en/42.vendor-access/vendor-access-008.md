# Vendor offboarding: Revoking vendor access in PAM systems

## 1. Offboarding must terminate access capability

Vendor offboarding is the process of ending access for a vendor and the technical identities they used, while handing over operational responsibilities, processing remaining credentials, and retaining necessary evidence. In Privileged Access Management (PAM), the required outcome is not merely a disabled account, but ensuring the vendor can no longer perform privileged actions outside any remaining approved scope.

A contract ending does not automatically expire every associated privilege. Vendors may hold open SSH sessions, cloud access tokens, SSH keys inside shared accounts, API keys in support tools, or checked-out password copies from a vault. Deleting only the PAM portal login account may leave several of those paths working.

Offboarding outcomes can be framed by four questions:

1. Which identities and access paths must end?
2. Which sessions, tokens, and credentials remain usable?
3. Which operational tasks must be handed over to avoid service disruption?
4. What evidence proves privileges were revoked, rather than merely recording that a request was sent?

For example, a company hires Vendor Atlas to maintain a database cluster. Two engineers log in via identity federation, request JIT privileges, and open sessions through PAM. They also use a service account to push nightly audit reports. When the contract ends, locking the two human identities fails to address running sessions, credentials for the reporting job, or administrative privileges on the database.

The goal of this lesson is to construct an enforceable and verifiable workflow for such situations, from scoping through case closure.

## 2. Distinguishing contract termination, personnel replacement, and incident handling

Not every offboarding event shares the same scope or sequence.

| Scenario | Scope to process | Points requiring attention |
|---|---|---|
| One engineer leaves the support team | That individual's identity, sessions, and privileges; shared credentials they knew | Other engineers may remain authorized to work |
| Vendor ends contract | Entire access relationship under the contract, including humans, technical accounts, and support channels | Hand over owners and operational dependencies before cutoff |
| Switching support partners | Revoke outgoing party, provision separate scope for incoming party | Never hand existing accounts or passwords straight from one vendor to another |
| Suspended due to risk | Block access immediately within decided scope | Identity may be retained temporarily for investigation and controlled recovery |
| Suspected credential exposure | Scope identities, credentials, target systems, and residual access | Follow incident response; do not wait for contract end date |

For planned offboarding, organizations usually have time to migrate jobs, verify dependencies, and select change windows. For suspected compromise, containment may need to precede routine handover. The incident commander or authorized role determines sequence based on risk while documenting impact and exceptions.

Avoid rigid mechanical rules like "always rotate passwords before locking accounts". Rotating a credential prematurely can break critical jobs, while delaying revocation to finish handover can leave access open to a suspected actor.

## 3. Mapping privileges by vendor relationship

### 3.1. Locking in the identifier for an offboarding run

An offboarding run should tie to a vendor ID, contract ID, or defined support scope. Email domain alone is insufficient to capture all subjects: subcontractors may use different domains, service accounts lack emails, and one partner may hold multiple contracts.

Minimum record details required:

- Vendor ID, contract reference, and reason for terminating or narrowing access.
- List of individuals with immutable identifiers in the identity system.
- Internal sponsor, service owners, and target system owners.
- Exact cutoff timestamp, time zone, and approved handover window.
- Associated environments, systems, privileged accounts, and credentials.
- Implementer, verifier, and authorized exception approver.

Deadlines must be operationally unambiguous. "End of Friday" is less clear than a timestamp with a time-zone offset. If access ends at 18:00 Vietnam time, change schedules, temporary privilege TTLs, and verification evidence must align to that exact cutoff.

### 3.2. Tracking every access layer

| Layer | Items to inventory | Question at revocation |
|---|---|---|
| Identity | Personal accounts, guests, local accounts, federated groups | Can secondary identities or nested groups re-grant access? |
| Entry path | VPN, ZTNA, bastions, support portals, network allowlists | By what routes can the vendor still reach management services? |
| PAM | Roles, safes/vaults, checkout rights, JIT requests, JEA scope | Can they request new privileges or retrieve secrets again? |
| Active sessions | SSH, RDP, shells, web consoles, proxy sessions | Which sessions need termination and who confirms closure? |
| Credentials | Passwords, SSH keys, API keys, certificates, tokens, recovery codes | Can previously obtained credentials still be used? |
| Target systems | Admin groups, sudo, database roles, IAM roles, trusts | Do privileges exist independently of PAM? |
| Automation | Service accounts, service principals, pipelines, agents, scheduled jobs | Who owns them, where are credentials stored, and will changes break jobs? |
| Data & support channels | Shared repositories, log exports, ticket portals, config copies | Who handles handover, return, or deletion confirmation per agreement? |

Do not infer that PAM inventory covers every system. A local account created during emergency support might never have been onboarded into the vault. A trust relationship or role assignment on a target system might grant access without opening the PAM portal.

### 3.3. Personal accounts and shared credentials

For personal accounts, revoking the exact identity preserves traceability. For shared credentials known to an engineer, disabling that engineer's identity does not make them forget the credential.

Determine exposure scope:

- Were credentials ever displayed or downloaded?
- Did brokered sessions fully mask credentials, and what evidence proves that control?
- Did the vendor hold privileges to create new credentials or alter authentication mechanisms?
- Did they have permissions to view secrets inside pipelines, config files, or deployment tools?
- Are other legitimate people or jobs using the same credential?

Where the vendor may still hold valid credentials, the plan must include replacing or disabling them and updating valid consumers. Never blindly rotate every credential across the organization; scope rotation based on exposure, creation capabilities, and inventory confidence.

## 4. Defining responsibilities and closure criteria

Offboarding typically spans multiple teams. If each team only confirms "did my part" without overall coordination, lingering access paths are easily missed.

| Role | Typical responsibility | Handover evidence |
|---|---|---|
| Sponsor or contract owner | Confirms scope and cutoff time; designates recipients | Approved offboarding request |
| System or service owner | Identifies dependencies, accepts changes, confirms operations | List of systems, consumers, and service health checks |
| IAM team | Revokes identities, groups, federation, and managed sessions | Change logs, state readback results |
| PAM team | Revokes entitlements, requests, checkouts, and PAM sessions | Audit events, session states, and rotation event refs |
| Target system admin team | Handles accounts, keys, tokens, and out-of-PAM rights | Permission config readbacks, denial tests |
| SOC or security team | Monitors post-cutoff access, investigates anomalies | Query results, alerts, and triage outcomes |
| Verifier | Reconciles entire record against completion criteria | Verification report, remaining items, and conclusion |

For sensitive systems, the verifier should differ from the implementer per organizational policy. Small organizations may use designated reviewers or logged automated reconciliation, while still clarifying who accepts any residual risk.

A "change submitted successfully" response is not proof that the change took effect. For example, an API may accept a disable call while synchronization is still pending. Records must distinguish requested actions, readback states, and observed access behavior.

## 5. Planned offboarding workflow

### 5.1. Preparation prior to cutoff

Create the record and reconcile privilege maps against lists from the vendor, sponsor, IAM, PAM, and system owners. When sources conflict, log unresolved items rather than dropping them because they were "not seen in PAM".

Preparation should complete the following:

1. Assign internal owners for service accounts, scheduled jobs, agents, and vendor-managed tools.
2. Hand over operational configs, recovery docs, and dependency details via approved channels.
3. Identify credentials requiring rotation, consumers needing updates, and how to confirm updates worked.
4. Prepare organization-managed replacement accounts or identities if services must continue running.
5. Verify internal team access capabilities, including controlled recovery paths.
6. Finalize execution window, on-call error handlers, and stop or contingency criteria.
7. Block creation of unplanned long-lived privileges; review pending or future-approved requests.

Do not ask the vendor to email current passwords or paste secrets into tickets for "handover". Manage credentials through vaults and proper issuance mechanisms. Handover documentation references secret objects or versions, never secret values.

### 5.2. Controlling the transition phase

If the vendor retains one handover task past regular support end, define a separate temporary scope: which person, which system, which actions, justification, and auto-expiration timestamp.

JIT and JEA help during transitions: privileges open briefly and allow only necessary tasks. However, JIT does not replace offboarding. An identity remaining eligible to request privileges can re-acquire access once the current grant TTL expires.

Inspect both active privileges and future activation capabilities, including schedules, still-valid approvals, and eligibility-granting memberships.

### 5.3. Execution at cutoff

A typical sequence for a planned run:

1. Block requests or new privilege issuances from terminating identities.
2. Disable or suspend identities, memberships, and entry paths per plan.
3. Terminate existing sessions and handle sessions/tokens per each system's capabilities.
4. Revoke credentials and target-side privileges; replace exposed shared credentials.
5. Update valid consumers and verify services continue running.
6. Read back state and run approved denial tests.
7. Monitor post-change, handle exceptions, and close the record once criteria are met.

Steps may need parallel execution or reordering to balance containment and availability. Never let sequential execution leave an unmanaged gap—such as shutting off VPN while leaving public APIs accepting old tokens for hours.

## 6. Revocation across session and credential lifecycles

### 6.1. Revoking privileges inside PAM

Inspect and revoke:

- Administrative or operational PAM roles granted to the vendor.
- Safe/vault permissions to view, check out, modify, or approve access.
- Session launch rights to target accounts and systems.
- Ability to request JIT, eligibility, grant schedules, and pending requests.
- Federated group mappings or provisioning rules capable of re-granting access.
- Integration accounts and API credentials used to automate PAM calls.

Deleting only the current grant while keeping source groups allows the next sync cycle to re-provision the entitlement. Address the provisioning source and verify across at least one relevant sync cycle, or apply equivalent system-appropriate verification.

Do not delete access history, approvals, and recordings simultaneously with the identity merely to "clean up". Data retention must follow archival policies, evidence access controls, and investigative preservation holds if applicable.

### 6.2. Terminating open sessions

Disabling new logins does not end old sessions. An SSH session or spawned process started prior to cutoff may require separate handling at bastions, proxies, or target hosts.

For each session type, determine:

- Was the session brokered by PAM or directly connected?
- Which point holds termination authority and full session visibility?
- Does closing the connection also halt background tasks?
- Are there secondary file transfer channels or management sessions missing from the list?
- What evidence confirms target-side session termination?

Do not assume closing a UI window revoked the session. When stopping processes, service owners must distinguish support processes needing termination from legitimate handed-over operational jobs. Any decision to let a task keep running needs an internal owner and internal control rights.

### 6.3. Passwords, SSH keys, and certificates

For passwords previously checked out, removing vault access stops only future retrievals. If target passwords remain unchanged, old copies may still work.

A complete credential rotation cycle verifies:

1. The new credential is set on the target system.
2. The vault holds the exact active version without sync errors.
3. Valid consumers receive the new version per designed mechanisms.
4. The old version is rejected within approved test scope.
5. Dependent services and jobs operate normally.

For SSH, inventory keys on target accounts, configuration management sources, and certificate issuance capabilities. Removing a key from one host fails if configuration management re-deploys it. For short-lived certificates, address re-issuance capability, trust scope, principals, and available revocation mechanisms; short lifetimes still leave a validity window that must be evaluated.

Never copy the vendor's private keys over to an incoming team. Issue fresh identities and credentials to maintain separate accountability per party.

### 6.4. API keys and tokens

Long-lived API keys must be disabled or replaced where authentication actually occurs. Deleting a key from config files or vaults does not invalidate the old key at the issuing service.

For tokens, distinguish access tokens, refresh tokens, login sessions, and token-minting rights. Revocation mechanisms vary by platform: some tokens remain accepted until expiration or until targets receive policy updates.

Therefore, never mark "token revocation succeeded" based solely on one API response. Verify behavior at the resource, or document revocation limits, expected expiration times, and approved compensating controls—such as blocking the identity at the resource, restricting network paths, or applying platform-appropriate session denial mechanisms.

If cessation of access cannot be proven within required timeframes, treat it as an exception or incident needing handling, not a completed checklist item.

## 7. Handing over service accounts and automation

A service account does not resign the way a person does. If it persists without an internal owner, the organization retains unowned vendor privileges.

For each technical identity, decide one of three paths:

- **Decommission:** stop schedules or agents, revoke credentials and privileges, verify no needed consumers remain.
- **Transfer to internal management:** assign owner, review least privilege, replace credentials known to the vendor, and enroll in governance cycles.
- **Replace with a new identity:** migrate consumers to an organization-controlled identity, verify operations, then revoke the old identity.

Base decisions on accountability, privilege scope, and traceability. If the old account was shared across parties or carries messy privilege history, creating a new identity clarifies scope; still verify dependencies before terminating the old account.

### Example: vendor-operated reporting job

A nightly reporting job uses a data-reading account that also carries unnecessary configuration rights. Credentials sit in the vault and an old config file on the agent host.

The handover plan includes:

1. Internal service owner takes over the job and output list.
2. Create or tune an identity with strictly needed read rights.
3. Update the agent to fetch managed credentials.
4. Verify one representative run and resolve any access errors.
5. Revoke old credentials, handle the config file per policy, and confirm the job no longer depends on it.
6. Monitor post-cutoff runs, especially infrequent schedules like weekends or month-end.

One successful test run does not prove every consumer migrated. Reconcile inventories, configs, and schedules to set an adequate monitoring window. If a month-end job cannot yet be observed, records must reflect monitoring responsibility or substitute verification evidence rather than ignoring the dependency.

## 8. Verification via state and behavior

### 8.1. Post-revocation verification matrix

| Item | State check | Authorized behavior check | Expected outcome |
|---|---|---|---|
| Personal identities | Account suspended or disabled; groups stripped | Test login via approved test identity or approved verification check | Cannot establish new sessions |
| JIT/JEA and PAM | Eligibility, mappings, and entitlements revoked | Verify inability to request, approve, or launch new rights | Requests denied |
| Existing sessions | No sessions remaining in termination scope | Cross-check proxy and target systems | No privileged control channels remain |
| Old credentials | Disabled, replaced, or verified expired | Controlled check via credential verification mechanism | Old credentials rejected |
| Out-of-PAM rights | Target groups, roles, keys, and trusts handled | Check representative access paths | No out-of-scope access paths remain |
| Internal consumers | Configs and owners updated | Verify critical functions and jobs | Services run under valid identities |
| Re-provisioning | Provisioning sources and policies updated | Post-sync check or equivalent rule evaluation | Privileges do not reappear |

Never collect vendor engineers' personal passwords to run tests. Tests must use organization-approved mechanisms, without creating a broad temporary account solely to test offboarding.

Verifying old credentials also does not mean pasting them into tickets. Use vault verification features, suitable test environments, or a verification step designed so secret values stay unlogged. If testing risks account lockouts or disruption, pick alternative verification methods and document limitations.

### 8.2. Limits of negative test results

One failed access attempt proves only the specific path, identity, and timestamp tested. It does not prove every privilege has vanished.

For example, VPN denying connection does not prove an API key on a public endpoint was revoked. Personal-account SSH failure does not prove keys on a shared account were removed.

Combine privilege maps, config readbacks, test results, and log observations. Where inventory is incomplete, conclusions must note unverified gaps and responsible handlers.

## 9. Evidence, handover data, and privacy

Offboarding records should let someone else answer "who revoked what, when, how, and on what basis".

An evidence package may include:

- Approved request with scope and cutoff timestamp.
- Inventory of identities, entitlements, credentials, and consumers at execution time.
- Audit event references across IAM, PAM, and target systems.
- Session termination results and recording handling status.
- Credential rotation or revocation event references, excluding secret values.
- Readback and denial test results, including timestamps and tested systems.
- Post-handover operational checks.
- Exceptions, compensating controls, acceptors, and expiration timestamps.
- Verification conclusion and case closure approver.

Vendor-held enterprise data must follow contracts and policies: return, transfer, or deletion confirmation via authorized workflows. Removing access to a shared repository does not prove external downloads or backups were deleted.

Do not record a deletion attestation certificate as technical proof that no copies exist anywhere. Records must accurately state available evidence and verification limits. Where investigative preservation holds apply, coordinate with responsible teams before deleting covered data.

Recordings, logs, and personal data inside case files also require access restriction and policy-based retention. Collect only what is needed; avoid dumping full session contents or sensitive data into broadly visible tickets.

## 10. Exceptions require limits and accountable owners

For instance, a legacy tool cannot rotate credentials without stopping a service. That is a risk to manage, not an excuse to leave vendor access intact indefinitely.

Exceptions must record:

- Specific unrevoked privileges or credentials.
- Justification and impact of immediate action.
- Internal owner and authorized risk acceptor.
- Concrete compensating controls, effectiveness checks, and monitors.
- Remediation deadline, triggers to escalate to incident response, and re-check schedule.
- Exception exit plan.

If re-access is needed to fix a post-offboarding fault, issue a new grant through current workflows with approval, minimal scope, and TTL. Never treat rolling back offboarding by restoring all old privileges as the default recovery plan.

Rotated credentials should never be rolled back merely for convenience. Operational options should prioritize internal identities, fresh credentials, or controlled emergency paths. Any re-provisioning for a vendor must be traceable as a new decision.

## 11. End-to-end scenario: terminating Vendor Atlas access

### 11.1. Inputs

Vendor Atlas supports two application servers and one database. Approved cutoff is 18:00 with explicit time zone in the record. Initial inventory includes:

- Two personal identities via IdP and VPN.
- One group granting JIT eligibility in PAM.
- Two SSH sessions via bastion.
- One SSH key on a local admin account added during an earlier support session.
- One API key for a diagnostic collection tool.
- One service account running a nightly reporting job.
- One shared repository used for exchanging logs.

The service owner confirms the reporting job must keep running; the vendor's diagnostic tool is no longer required.

### 11.2. Execution

Prior to cutoff, the internal team takes over the job, reviews required privileges, and switches to organization-managed credentials. Operations verifies one representative run and reconciles related consumers.

At cutoff, the eligibility source group is addressed, active grants and future requests are revoked, and identities plus VPN access are suspended per plan. Both SSH sessions are terminated and verified on target hosts.

Target administrators remove the SSH key from configuration management sources and target hosts, disable the API key at its issuer, stop the diagnostic agent per change plan, and revoke its rights. Credentials the vendor was authorized to know are rotated per determined exposure scope.

Shared repository rights are revoked. The sponsor manages data handover and tracks return or deletion obligations through contract channels; technical teams do not claim every external copy was deleted.

### 11.3. Detecting a gap

Post-change checks show the JIT group was removed, yet an old provisioning rule will re-add membership that night. Closing the record immediately would let privileges reappear.

The IAM team fixes the provisioning source under an approved request and verifies after sync. Meanwhile, SOC sees a rejected attempt using the old API key from a known address. The event is correlated to the retired agent and handled per procedure, without blindly treating every denied attempt as an attack.

The record closes only after confirming zero out-of-scope privileges remain, old credentials fail appropriate tests, the internal job operates properly, and data handover items reach closure or managed exception status.

## 12. Secret-free execution plan template

The YAML sample below illustrates record structure. It is not configuration importable directly into a PAM product; fields and states must map to the organization's live workflow.

```yaml
offboarding:
  id: OFFBOARD-VENDOR-ATLAS-01
  vendorId: VENDOR-ATLAS
  contractRef: CONTRACT-SUPPORT-01
  reason: planned_contract_end
  cutoffAt: "2026-12-01T18:00:00+07:00"
  accountableOwner: internal-service-owner
  verifier: security-reviewer

  identities:
    - identityRef: vendor-engineer-01
      requiredActions:
        - disable_new_authentication
        - remove_future_privilege_eligibility
        - terminate_existing_sessions
    - identityRef: vendor-engineer-02
      requiredActions:
        - disable_new_authentication
        - remove_future_privilege_eligibility
        - terminate_existing_sessions

  credentials:
    - credentialRef: vault/support/admin-local
      exposure: potentially_known_to_vendor
      requiredAction: rotate_and_verify_consumers
    - credentialRef: issuer/diagnostics/api-key
      requiredAction: revoke_at_issuer

  automation:
    - identityRef: service/reporting
      decision: transfer_to_internal_owner
      owner: reporting-service-owner
      verification:
        - representative_job_passed
        - consumer_inventory_reconciled
        - old_credential_rejected

  closureRequirements:
    - identity_and_resource_state_readback
    - no_unapproved_active_privileged_sessions
    - no_future_privilege_regrant
    - old_credentials_no_longer_accepted_or_exception_approved
    - internal_service_health_confirmed
    - evidence_references_recorded
    - independent_verification_recorded

  exceptions: []
```

Values in the sample are synthetic. The action list inside a plan does not prove those actions completed. During execution, log outcomes, timestamps, actors, and audit references separately per item.

## 13. Common mistakes that derail offboarding

| Mistake | Consequence | Remediation |
|---|---|---|
| Deleting accounts only inside PAM | Target privileges or old credentials remain usable | Reconcile all access paths and authentication points |
| Waiting for JIT TTLs to expire | Identities can still request new grants | Revoke eligibility, provisioning sources, and future requests |
| Locking IdP and assuming sessions ended | Old sessions or tokens keep working | Check revocation capabilities per session type and resource |
| Rotating shared passwords before knowing consumers | Internal jobs break or operators revert to old passwords | Map dependencies, update consumers, verify both sides |
| Removing keys on hosts while ignoring config sources | Keys get re-deployed | Fix configuration management sources alongside target state |
| Deleting identities together with all audit data | Loss of traceability | Separate privilege revocation from evidence retention |
| Keeping "backup support accounts" without expiration | Creates standing access paths | Re-provision via approval, time limits, and scope |
| Transferring old accounts to a new vendor | Blurs accountability between parties | Issue fresh identities and offboard the outgoing party |
| Closing tickets with unowned exceptions | Risks linger unaddressed | Accept exceptions only with clear owners and deadlines |

## 14. Metrics for tracking effectiveness

Metrics should reflect revocation results and inventory quality, rather than merely counting closed tickets:

- Time from approved cutoff to completion of revocation across each access layer.
- Percentage of offboarding runs with full inventory reconciliation.
- Number of sessions, credentials, or privileges found outside initial inventory.
- Frequency of privileges reappearing due to sync or provisioning.
- Percentage of runs with independent verification and readback evidence.
- Number of open, overdue exceptions and their age.
- Number of service disruptions caused by incomplete credential or consumer handover.

For example, measure revocation latency as completion timestamp minus cutoff timestamp. If access was revoked earlier than planned, log operational impact separately; never hide it inside an average.

Do not collapse all layers into "disabled account in minutes" if target tokens or credentials stayed valid much longer. Reports should show when effective access actually ceased alongside any unverified gaps.

## 15. Self-practice exercise

A vendor is leaving a project. Their IdP account has been locked, yet an RDP session, a long-lived API token, and a service account running a month-end batch remain. The service owner proposes leaving all privileges intact for another month to avoid disruption.

Design a plan answering:

1. Which items must be revoked immediately and which need controlled handover?
2. How do you confirm the RDP session terminated on the target system?
3. Where must the API token be disabled so old copies stop working?
4. Under which owner and credentials will the service account continue?
5. If the month-end batch cannot be observed yet, what substitute evidence or exception is required?
6. Which criteria must be satisfied before closing the record?

A sound approach separates human privileges from automation dependencies: terminate human sessions and personal rights at the approved cutoff, revoke unneeded tokens, transfer the batch job to an internal owner with managed credentials. Only dependencies genuinely unresolvable beforehand proceed through time-bound exceptions with compensating controls and accountable owners.

Offboarding is complete when vendor access capability has ended within required scope, valid tasks have internal owners, and evidence suffices to verify that conclusion.
