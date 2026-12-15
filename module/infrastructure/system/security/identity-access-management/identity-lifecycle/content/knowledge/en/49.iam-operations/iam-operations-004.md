# Handling Identity Provider Failures in IAM: Diagnosis, Response, and Recovery

## 1. Objectives and Scope

An **Identity Provider (IdP)** verifies identities, enforces authentication policies, and issues sign-in assertions or tokens to relying applications. In systems using **Single Sign-On (SSO)**, an IdP failure can prevent users from signing in across many services simultaneously even while those applications themselves remain healthy. This is an incident capable of severely affecting both operations and security.

**Handling Identity Provider failures** belongs to the **IAM operations** chapter of the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module. This lesson guides identifying failures across the IdP, SSO connections, MFA, directories, application configurations, or dependent services; maintaining access controls during disruptions; recovering safely; and reconciling the **Joiner–Mover–Leaver (JML) identity lifecycle**.

A failing IdP is not merely a "can't log in" issue. It can delay **Joiners** (unable to create/activate accounts), leave **Movers** operating with stale claims/permissions, and disrupt **Leavers** (unable to revoke access promptly). Therefore, the runbook must connect **IdP, SSO, SCIM, RBAC/ABAC, service accounts, sessions/tokens, audit**, and controls to reduce **residual access**.

After this lesson, readers can:

1. Distinguish IdP unavailability from SSO misconfigurations, MFA blocks, directory errors, provisioning issues, or authorization denials.
2. Gather signals, determine impact scope, and isolate failing components without weakening security.
3. Coordinate incidents, select approved emergency access options, and recover in a safe sequence.
4. Maintain JML operations—especially blocking **Leaver** access when connectors/IdPs are unavailable.
5. Verify sign-ins, sessions, tokens, and effective access post-recovery; retain audit evidence and prevent recurrence.

> **Document nature:** This is a reference runbook. Do not assume a specific IdP vendor, multi-region setup, IdP failover, or break-glass accounts. Recovery times, emergency permissions, and failover mechanisms must follow organizational architecture, policies, and tested capabilities.

## 2. How Does the IdP Participate in the Sign-In Loop?

In federated applications, users are typically redirected to the IdP to authenticate; applications then use the SSO result to establish sessions and determine access. **OIDC** typically uses authorization flows, ID tokens, access tokens, and related endpoints; **SAML 2.0** typically uses assertions, metadata, signing certificates, and assertion validity windows. Authentication components and applications have distinct responsibilities.

~~~mermaid
flowchart LR
    U[User] --> SP[Application / Service Provider]
    SP -->|OIDC / SAML| IDP[Identity Provider]
    IDP --> CRED[Directory / Credential Store]
    IDP --> MFA[MFA / Risk / Conditional Access]
    IDP --> KEYS[Signing Keys / Metadata]
    IDP -->|Token / Assertion| SP
    SP --> APPSESSION[Application Session]
    HR[HRIS / Contractor Source] --> JML[JML Lifecycle Orchestrator]
    JML --> IDP
    JML -->|SCIM / Connector| SP
    JML --> PAM[PAM / Privileged Management]
    IDP --> LOG[Audit / SIEM]
    SP --> LOG
    JML --> LOG
    MFA --> LOG
~~~

### 2.1. Five Layers to Distinguish

| Layer | Function | Failure Example |
|---|---|---|
| **Source identity and provisioning** | Verify person, HR status, create accounts and permissions | Delayed HR event, SCIM fails to create user, wrong role |
| **IdP / directory** | Check credentials, account status, issue proofs | IdP unresponsive, directory timeout, account locked |
| **MFA / risk policies** | Evaluate login context, device, location, multi-factor auth | MFA push fails, policy blocks device, MFA provider down |
| **SSO federation / cryptography** | Exchange and verify OIDC tokens or SAML assertions | Wrong redirect URI, client secret, signing key, certificate |
| **Application / authorization** | Create sessions and check RBAC/ABAC, local roles, data | IdP returns success yet app returns 403, missing claim, user unprovisioned |

**Do not conclude the IdP is down from a single "Login failed" message.** The cause may be an access policy working as designed or an application-specific bug; disabling policies to work around an authorization error is inappropriate.

### 2.2. Authentication Plane and Issued Permissions

The IdP primarily governs fresh authentications and issuing new proofs. Applications may continue accepting previously issued **session cookies or access tokens** until expiration, depending on validation methods, introspection support, revocation, key caches, and local policies. Consequently:

- An IdP outage **does not necessarily** kick out everyone currently logged in.
- An IdP outage **does not guarantee** departed personnel immediately lose access in every app.
- Not every app queries the IdP on every request; Leaver controls may require revocations at applications, PAM, VPN, and target services.
- If the IdP recovers while apps retain stale sessions, verify changed claims/roles and cache lifetimes before concluding permissions are accurate.

## 3. Classifying Incidents Before Intervening

| Incident Category | Common Symptoms | Evidence to Inspect |
|---|---|---|
| **IdP service unavailable** | Multiple apps fail SSO, IdP endpoints timeout or return 5xx | Trusted health/status sources, request IDs, latency, error rates |
| **Network / DNS / TLS** | Only one region/network/device fails, connection or cert failure | DNS, routes, proxy, firewall, TLS chain, system clocks |
| **Federation misconfiguration** | One app breaks right after OIDC/SAML config change | App registration, redirect URI, issuer, audience, metadata, signing cert |
| **Directory / credential backend** | SSO endpoint responds yet password auth fails/times out | Directory health, replication, connectors, auth logs |
| **MFA / risk provider** | User passes password step but fails MFA, many challenge errors | MFA provider, risk decision, device, factor, and policy |
| **Policy / conditional access** | App or user group conditionally denied | Rule ID, evaluation result, recent policy edits |
| **Token / signing key** | Apps reject tokens/assertions after key/cert rotation | JWKS/metadata cache, signature, `kid`, certificate validity |
| **SCIM / provisioning** | IdP login succeeds yet app says user not provisioned/inactive | Provisioning jobs, SCIM state, roles/claims, and app logs |
| **Target application** | Only one app fails while other SSO apps work normally | Service Provider logs, sessions, callback endpoint, authorization |
| **Suspected attack** | Spike in failed logins, many users, anomalous alerts, admin targeting | Security telemetry, sign-in history, SOC analysis |

**Triage rule:** diagnose across multiple independent observation points. A "green status page" does not rule out failures in a specific tenant/region/network path; an "IdP 200" does not prove endpoints/tokens work properly inside the application.

## 4. Roles, Priority Levels, and Security Conditions

| Role | Responsibility |
|---|---|
| **Incident Commander** | Coordinate response, assess impact, authorize changes and communication timing |
| **IAM Operations** | Investigate IdP/SSO/provisioning, restore accounts, and reconcile permissions |
| **Platform / Network / Directory** | Investigate DNS, proxies, TLS, directories, networking, and underlying infra |
| **Application Owner** | Inspect app-side SSO flows, sessions, local accounts, and approved recovery plans |
| **Security Operations (SOC)** | Classify attacks, direct containment, protect logs, assess risk before restoration |
| **HR / Sponsor** | Confirm JML events, effective dates, and authorized identities |
| **PAM / Break-glass Owner** | Manage emergency privileged access and post-event audits |
| **Communications / Support** | Update affected groups without collecting secrets |

### 4.1. Reference Priority Classification

| Level | Scenario | Coordination |
|---|---|---|
| **P0** | Widespread IdP inability to issue new sessions for critical systems; or urgent Leaver revocation path severely impacted | Activate incident bridge per policy, IAM + Platform + SOC |
| **P1** | Cluster of critical apps/units loses SSO, or widespread MFA/risk service failure | IdP and app owners coordinate, monitor impact |
| **P2** | Specific application fails federation after a change, with a tested recovery path | Investigate config, approved rollback/change |
| **P3** | Failure isolated to one user or non-critical service | Service Desk handles via auth/authorization runbook |

These are examples only. Organizations must pre-define impact criteria, SLA start times, RTO/RPO, alert thresholds, and emergency change authority.

### 4.2. Safety Invariants

1. **Never bypass identity verification or MFA** merely because the IdP has an incident; any exception requires approval, scope, and expiration.
2. **Never disable org-wide Conditional Access, risk policies, or auditing** to "rescue sign-ins" without evaluation and authorization.
3. **Never restore Leaver/Suspended accounts** through SSO fixes, directory resyncs, or stale job reruns.
4. **Never alter application permissions to fix login errors** if RBAC/ABAC is not the root cause.
5. **Never log raw secrets, tokens, assertions, cookies, or MFA codes**; record request IDs and redacted facts.
6. **Prioritize fail-safe/fail-closed per policy** for sensitive permissions when state cannot be verified; session retention or emergency access applies only if pre-designed and tested.

## 5. SOP-IDP-01 — Receiving Alerts, Confirming Scope, and Isolating Faults

**Trigger:** rising sign-in failure rate, unreachable IdP endpoints, SSO/MFA alerts, widespread app login errors, or support ticket spikes.

### 5.1. Execution Steps

1. **Open incident record:** record start time and timezone, reporter, IdP tenant/realm, affected apps, initial severity, correlation ID, recent changes, and lead owner.
2. **Verify symptoms:** collect error codes and request IDs; test IdP endpoints from approved locations/paths. Do not perform repeated password entries causing lockouts.
3. **Compare across apps and user groups:** are both App A and B failing, or only A? Do existing-session users differ from fresh sign-ins? Do internal vs remote paths differ? Do admins and regular users share symptoms?
4. **Separate authentication from authorization:** did the IdP issue a token/assertion? If yes and the app rejected it, pivot investigation to Service Provider, SCIM, RBAC/ABAC, or sessions.
5. **Inspect IdP and dependency health:** health/status, auth/token endpoints, directory, MFA, DNS, TLS, federation metadata, connectors. Record timestamp and source of every observation.
6. **Assess security risk:** are failed sign-ins spiking across multiple IPs or accounts? Are there anomalous successful logins, unexpected admin role changes, or certificate edits? Engage SOC if an attack is suspected.
7. **Set scope, owners, and priority:** define interim risk-blocking steps while investigating; notify relevant app, directory, and infra teams.
8. **Initial communication:** state confirmed symptoms, impacted services, and authorized interim workarounds. Never assert root cause without evidence.

### 5.2. Safe Comparative Checks

| Check | Question Answered |
|---|---|
| Test standard login flow with an authorized test account | Can the IdP be reached, MFA completed, and a new session obtained? |
| Test another application sharing the same IdP | Does the failure span multiple Service Providers? |
| Check a user with an existing valid session | Do active sessions continue per policy? |
| Trace sign-in events by correlation ID | Does failure happen before or after token/assertion issuance? |
| Check discovery/metadata endpoints as permitted | Are issuer, endpoints, and signing keys still readable? |
| Check apps with approved local logins or alternate IdPs | Are emergency paths genuinely operational? |

**Never use affected users' accounts for repeated login tests.** In production, test accounts must have owners, restricted permissions, and controls; never use another user's tokens/credentials.

## 6. SOP-IDP-02 — Diagnosing Infrastructure and Dependency Failures

### 6.1. DNS, Network, Proxy, and TLS

If IdP endpoints are unreachable, check hostname, DNS resolution, routing, proxies, firewalls, certificate chains, and system clock skew on relevant systems. Distinguish total IdP outages from single-network or single-region faults. Record necessary connectivity diagnostics without exposing sensitive data.

| Symptom | Priority Check | Direction |
|---|---|---|
| Hostname fails to resolve | DNS resolvers, records, TTL, recent changes | Restore DNS config via change control, verify from multiple vantage points |
| TLS handshake/cert failure | Certificate chain, hostname, validity dates, trust stores, proxy | Fix trust chain/certs via proper owner; never disable TLS validation |
| Fails only on corporate/VPN network | Proxy, routing, egress, firewall, split DNS | Network team fixes routing, do not open firewalls indiscriminately |
| Intermittent failures, high latency | Capacity, load balancer, backend health, throttling | Shed load / curb retry storms and shift traffic per design |
| Only one region/tenant fails | Region/tenant settings, dependencies, network paths | Isolate scope and trigger tested failover plans |

### 6.2. Directories and Credential Sources

The IdP may be up while underlying directories or identity stores fail to respond. Inspect connectivity, health, replication, password validation, lockouts, sync timing, and schema versions. In hybrid setups, identify **where authentication actually occurs** before resetting/unlocking in a different console.

Never alter HR attributes or enable accounts merely to test flows; identity state changes must still respect authoritative sources and JML. If directories drift after recovery, reconcile account enablement and roles rather than checking login success alone.

### 6.3. MFA Providers and Access Policies

If users pass password checks but fail MFA, inspect provider health, devices, challenge results, policy/risk evaluations, and enrolled factors. Causes may include MFA service faults, lost devices, phishing-resistance policies, or legitimate policy denials.

Recovery must follow **MFA recovery workflows with identity proofing**. Never send recovery codes, bypass MFA tenant-wide, or drop risk policies just to cut ticket volume. If Security flags high risk or a security hold, restore access only after containment criteria are met.

### 6.4. Distinguishing Outages From Attacks

Spikes in 401/403s, account lockouts, or failed MFA challenges may reflect buggy scripts, app retry loops, credential stuffing, or password spraying. Base conclusions on distributions across IPs, clients, devices, target accounts, success/failure ratios, and SOC alerts. Do not label every burst of failures an IdP outage; equally, do not treat an internal IP as proof of benign traffic.

## 7. SOP-IDP-03 — Investigating OIDC, OAuth 2.0, and Tokens

**OpenID Connect (OIDC)** builds authentication atop OAuth 2.0. For an OIDC app, operators must isolate whether the fault lies in the authorize request, login/MFA, redirect callback, code-to-token exchange, token validation, or application session creation.

### 7.1. Failure Point Diagram

~~~mermaid
sequenceDiagram
    participant U as User / Browser
    participant A as App / Relying Party
    participant I as IdP
    U->>A: Open resource
    A-->>U: Redirect to authorize
    U->>I: Authorize request
    I->>I: Authenticate + MFA + Policy
    I-->>U: Redirect code / error
    U->>A: Callback to redirect URI
    A->>I: Exchange code at token endpoint
    I-->>A: ID token / Access token
    A->>A: Verify issuer, audience, signature, exp, nonce
    A-->>U: Create session / return message
~~~

### 7.2. Checklist by Failure Point

| Step | Symptom | Check |
|---|---|---|
| Authorization endpoint | Timeout, 5xx, excessive redirects | IdP health, routing, endpoints, client registration |
| Login / MFA | Invalid credentials, MFA failure, policy block | Sign-in logs, directory, MFA, and Conditional Access |
| Redirect / callback | Redirect URI mismatch, state mismatch | Registered URIs, scheme/host, proxy, cookies, and session state |
| Token endpoint | 401 client auth, invalid grant, 5xx | Vault client credentials, trust config, time, and replay |
| Token validation | Invalid signature, issuer/audience/expiry/nonce | JWKS, signing key rotation, clock skew, validation rules |
| App session / authz | Valid token yet app returns 403 or missing user | Session management, SCIM, RBAC/ABAC, claim mapping |

**Never copy authorization codes, access tokens, ID tokens, client secrets, or cookies into tickets.** When correlation is needed, log event IDs and non-sensitive config details.

### 7.3. Signing Keys and JWKS

A signing key rotation can cause applications to reject tokens if apps fail to fetch new keys, expire JWKS caches improperly, miss matching `kid` values, or suffer phased IdP/app rollouts. Check rotation timing, issuer, approved algorithms, key IDs, and cache behavior.

The proper remedy is **restoring synchronized key configurations under an approved plan** and verifying valid signatures; never bypass signature, issuer, audience, expiry, or nonce checks just to "let users in."

### 7.4. Tokens Surviving During IdP Failures

Some applications validate JWTs using cached public keys and continue accepting tokens until expiration. Others call introspection or fetch fresh metadata/JWKS and fail immediately. Therefore, never make blanket assertions that an IdP outage immediately halts—or preserves—all tokens.

For Mover/Leaver cases, evaluate **resource-server revocation/denial** and app-side session termination; do not rely solely on the IdP ceasing to mint new tokens.

## 8. SOP-IDP-04 — Investigating SAML 2.0 Federation

In SAML SSO, apps rely on IdP-signed assertions and checks over issuer, audience, destination, recipient, validity windows, InResponseTo, and metadata/certificates. An error in any of these can mimic an IdP outage even while IdP endpoints remain up.

| Symptom | Focused Check | Safe Action |
|---|---|---|
| Invalid signature | Signing certificate, metadata, certificate rollover, key ID if used | Sync metadata/certs per workflow; never disable signature verification |
| Audience / recipient mismatch | Entity ID, ACS URL, SP configuration | Fix config for exact tenant/environment |
| Assertion expired / not yet valid | System clocks, NotBefore, NotOnOrAfter, valid tolerance | Sync clocks; adjust skew only per policy |
| InResponseTo / session correlation fail | SP session, replay protection, reverse proxy, or cookies | Investigate flow/session; never drop anti-replay checks |
| Name / attribute mismatch | NameID, attribute mapping, account linking | Match immutable IDs; fix mapping, avoid merging by email |
| IdP SSO works yet SP denies | SP logs, provisioning state, app permissions | Engage app owner and IAM to compare actual–desired |

**Example:** after the IdP rotates signing certificates, one SaaS using static metadata still trusts the old cert. Other applications operate normally. This is a **federation configuration issue at one Service Provider**, not evidence to declare the entire IdP down. Fix via approved trust/cert update, canary test, and post-change sign-in verification.

## 9. SOP-IDP-05 — Mitigating Impact While the IdP Is Unavailable

**Objective:** protect access paths and maintain essential operations using pre-designed continuity plans while avoiding permanent bypasses.

### 9.1. Viable Options and Limits

| Option | Applicability | Risks / Controls |
|---|---|---|
| **Valid active app sessions** | App permits per policy, session unexpired | Do not extend lifetimes arbitrarily; Leavers still need app-side revocation |
| **Backup IdP region/tenant** | Architecture and trust pre-configured, failover tested | Avoid split-brain; maintain user, key, policy, and log consistency |
| **Break-glass admin** | Pre-built emergency admin account/path, safely stored | Approval, appropriate MFA, expiry, logging, post-review, rotation |
| **Local emergency access** | Critical app has approved independent mechanism | Least privilege, expiry, monitoring, no user self-bypass |
| **Read-only / degraded mode** | Product supports and policy permits | Do not widen permissions, avoid uncontrolled sensitive data writes |
| **Manual JML at application** | App owner/PAM holds delegated authority | Ticket, subject verification, approval, audit, and post-recovery reconciliation |

Never spin up an ad-hoc "secondary" IdP mid-incident without clear trust and identity governance. An emergency login path lacking MFA, audit logging, or automatically granting admin inflates risk and may linger after IdP recovery.

### 9.2. Continuity Activation Workflow

1. Incident Commander confirms activation criteria and impact scope.
2. IAM/Security confirm **who may use the fallback path, for what purpose, on which systems, and for how long**.
3. PAM or owners execute under established change/emergency approvals; strictly forbid sharing passwords in public tickets/chat.
4. Capture minimum events/audits, separate admin rights from normal user activities, and monitor operations.
5. Maintain a registry of people/accounts using bypasses to restore normal state, revoke post-incident, and inspect activity.
6. Fail over regions/tenants only if teams have verified identity, policy, signing key, session sync, and failback paths.

### 9.3. Fail-Closed State and Existing Sessions

For new permission grants or privileged access when identity/policy cannot be verified, **deny by default** under least privilege. If design permits existing sessions to sustain business continuity, keep them strictly within defined bounds; never extend token lifetimes, strip MFA steps, or drop signature checks because the IdP is failing.

## 10. SOP-IDP-06 — Handling JML During IdP or Connector Disruptions

An IdP incident can hit both the **authentication plane** and the **provisioning plane**. These planes can behave differently: SSO fails while SCIM keeps syncing, or SSO works while provisioning APIs are down. **Verify both independently.**

### 10.1. Joiner: New Hire Unactivated or Missing Permissions

1. Confirm identity, HR/sponsor source, effective date, and approvals.
2. Isolate which step failed: IdP user creation, MFA enrollment, SSO, SCIM, or app role assignment.
3. For provisioning failures, hold the event in pending with an owner; never grant local admin or create a second account as a temporary workaround.
4. If an approved fallback onboarding path exists, apply **least privilege, expiry, and audit**, reconciling post-recovery to eliminate duplicates.
5. Close when the IdP, mandatory applications, and effective entitlements are verified.

### 10.2. Mover: Old and New Permissions May Diverge

1. Compute `desired state` from new roles and attributes, combining RBAC/ABAC, approvals, and SoD.
2. Snapshot `actual` state at the IdP and applications (groups, direct grants, nested roles, sessions/claims).
3. If the IdP fails to update groups/roles, do not grant new app permissions while neglecting **old permission revocation**.
4. For high-risk old permissions, revoke directly via the application/PAM if approved; record an exception until sync completes.
5. Post-recovery, process events at the latest version and verify effective access; for cached claims, revoke/refresh sessions appropriately.

### 10.3. Leaver: Prioritize Access Blocking

**Urgent Leavers** may not be able to wait for IdP recovery. If an account is Terminated while IdP APIs are unresponsive:

1. Verify the Leaver event from an authoritative source and effective time; open a ticket/incident.
2. Block **controllable** entry points: target apps, VPN, PAM, local accounts, cloud resources, and other central access points within delegated authority.
3. Revoke sessions/refresh tokens/API tokens/SSH keys or deny at resource servers where supported; note that sessions issued prior to the outage may persist.
4. Record unverified targets as `PENDING_REVOKE` or `EXCEPTION_OPEN`, with owner, risk level, deadline, and mitigations.
5. Never automatically replay old Joiner/Mover events that set `active=true` after a Leaver. Enforce source versions and lifecycle guards.
6. After IdP recovery, execute deprovisioning, reconcile every target, and verify permissions are revoked. Never report "fully offboarded" while unaddressed grants remain.

### 10.4. Leaver Priority Flow During IdP Outage

~~~mermaid
flowchart TD
    A[Leaver effective] --> B{IdP / SCIM working?}
    B -->|Yes| C[Disable IdP and deprovision targets]
    B -->|No| D[Mark failed target / open incident]
    D --> E[Block available app/VPN/PAM/local access]
    E --> F[Revoke sessions, tokens, keys where possible]
    F --> G[Monitor and keep owned exceptions]
    G --> H[IdP recovers]
    H --> C
    C --> I[Reconcile actual vs desired]
    I --> J{Access paths remain?}
    J -->|Yes| K[Continue revoking, keep incident open]
    K --> I
    J -->|No| L[Close with evidence]
~~~

## 11. Incidents Involving Service Accounts and Non-Human Identities

Not all workloads rely on the IdP the way human users log in. Services use client credentials, service principals, managed identities, workload federation, certificates, or long-lived secrets. Diagnosis must pinpoint the exact trust chain.

| Workload Pattern | Failure When IdP/Token Service Breaks | Direction |
|---|---|---|
| **Client credentials** | Unable to obtain new access tokens | Check token endpoint, scopes, client auth, and bounded retries |
| **OIDC workload federation** | Workload IdP or trust exchange unresponsive | Check issuer/JWKS/trust, retries, cache and expiry effects |
| **Managed identity** | Metadata/token endpoint or platform identity subsystem fails | Engage cloud/platform owner; use pre-designed fallback mode |
| **Certificate / secret-based** | Expired secret/cert, skewed rotation, vault permission error | Fix rotation and trust via change workflow; never print secrets |
| **Apps using cached tokens** | Tokens may remain valid until expiry | Assess scope, lifetime, revocation, and local permissions |

Principles:

- Identify **technical and business owners**, workload roles, environments, criticality, and credential dependencies.
- Never temporarily swap to personal/admin tokens to run production without an authorized emergency procedure; doing so breaks accountability and creates over-privilege.
- Apply bounded retries/backoff to avoid further overloading token endpoints; do not continuously retry bad secrets causing lockouts.
- Post-recovery, check rotation/expiry, trust policies, least privilege, secret versions, and actual app behavior.
- For service accounts created by departed staff, transfer ownership and re-evaluate permissions; neither blindly delete unowned production workloads nor retain a Leaver's personal secrets.

## 12. SOP-IDP-07 — IdP Recovery and Service Restoration

**Trigger:** root cause resolved or provider/infrastructure confirms recovery. **Objective:** restore normal sign-ins and provisioning while upholding policies, leaving no residual access or emergency bypasses.

### 12.1. Recovery Sequence

1. **Verify approved change:** rollback misconfiguration, restore dependency, failover region/tenant, or apply patch via active incident/change workflows.
2. **Inspect IdP health:** critical endpoints, directories, MFA, policy engine, keys/metadata, certificates, DNS/TLS, latency, and error rates.
3. **Run limited canary tests:** use policy-compliant test accounts to verify fresh login flows across key app types (OIDC and SAML if present), plus MFA/Conditional Access.
4. **Verify tokens and claims:** validate issuer, audience, signature, expiry, key rotation, and session creation; never mint fake tokens or bypass verification.
5. **Reopen user traffic in controlled stages:** canary → subset of apps → broader scope. Watch 4xx/5xx, success rates, latency, account lockouts, and feedback.
6. **Resume provisioning:** drain backlogged JML queues respecting **order and source version**, prioritizing risky access blocks per policy; enforce idempotency and avoid duplicate users.
7. **Reconcile actual–desired:** especially Leavers, Movers, admin rights, SCIM disabled states, local grants, API keys, sessions/tokens, and accounts manually created during the outage.
8. **Revoke emergency paths:** close time-bound emergency permissions/local accounts/break-glass grants; rotate secrets if required by policy or incident assessment and complete post-review.
9. **Confirm stability:** monitor over a window covering both short-lived app sessions and scheduled batch jobs. Never treat one canary success as full service restoration.
10. **Update incident:** record start/end times, scope, evidence, open exceptions, owners, and follow-ups.

### 12.2. Service Recovery Criteria

| Condition | Verification Method |
|---|---|
| Valid fresh login flows work | OIDC/SAML canary, MFA, and sign-in logs |
| Apps create sessions properly | App owners verify session details and business flows within test scope |
| Policies not bypassed | Verify MFA, Conditional Access, risk/ABAC remain active |
| JML backlog processed safely | Count and reconcile events by version; zero out-of-policy reactivations |
| Leavers retain zero residual paths | IdP, SCIM/apps, PAM, VPN, local grants, and relevant tokens/sessions inspected |
| Break-glass/emergency paths closed | Audits, users, temp roles, secrets/keys, and expiries reviewed |
| Stable observability | Error rates, latency, sign-in success, lockouts, and provisioning lag back to baseline |

## 13. JML Event Ordering, Queues, and Post-Outage Reconciliation

IdP outages can queue, resend, reorder, or partially apply JML events. Safe recovery must track state per **subject + target**, using immutable IDs, source versions, desired state, actual state, and audits.

### 13.1. Per-Target States

| State | Meaning |
|---|---|
| `QUEUED` | Event held, conditions not yet met for execution |
| `IN_PROGRESS` | Connector actively executing |
| `UNKNOWN` | Request timed out; unclear whether change applied |
| `RETRYABLE` | Transient error, requiring backoff and bounded retry |
| `BLOCKED` | Mapping/approval/identity invalid, no new grants allowed |
| `APPLIED` | API reported success, actual state unverified |
| `VERIFIED` | Target actual state matches desired state |
| `EXCEPTION_OPEN` | State mismatch requiring owner, deadline, mitigation |

### 13.2. Queue Recovery Pseudocode

~~~text
recover_jml_backlog(events):
    verify_idp_and_connectors_health()
    for subject in subjects_with_events(events):
        lock_processing_for_subject(subject)
        latest = read_authoritative_lifecycle(subject)
        targets = compute_required_targets(latest)

        for target in targets:
            desired = evaluate_current_policy_and_approvals(latest, target)
            actual = read_target_state(target, subject)

            if identity_mapping_is_ambiguous(subject, target):
                open_exception_and_block_grants(subject, target)
                continue

            plan = diff(actual, desired)
            if plan.is_empty:
                verify_effective_access(target, desired)
                continue

            if could_reactivate_terminated_subject(plan, latest):
                block_and_escalate()
                continue

            apply_idempotently_with_bounded_retry(plan)
            verify_target_state_or_open_exception(target, desired)

        record_audit_for_subject(subject)
~~~

This is pseudocode, not production control code. Live systems require concurrency controls, idempotency keys, version guards, rate limits, timeouts, retry budgets, dead-letter queues, and reconciliation jobs. An old Joiner/Mover request must never overwrite a newer Terminated state. A timeout during create does not prove no account was created: read the target before retrying creation.

### 13.3. Actual–Desired and Residual Access

| Discrepancy | Example | Action |
|---|---|---|
| Missing account | Joiner Active yet SCIM failed to create SaaS user | Reconcile via immutable ID, provision per approvals |
| Missing permissions | Mover lacks new role | Fix mapping and grant approved role |
| Residual old permissions | Mover keeps admin role from prior unit | Revoke at app/PAM, handle active sessions |
| Leaver still active | IdP or app failed to update status | Block remaining access paths, prioritize remediation and audit |
| Stale session/token | Access token still accepted despite disablement | Revoke/deny at app or resource server where supported |
| Emergency-created account | Local identity unlinked from IdP | Link/disable per policy, remove bypasses, prove no excess grants |

## 14. Common Technical Pitfalls

### 14.1. Declaring the Entire IdP Down Over One Failing App

A single Service Provider may have misconfigured `redirect_uri`, ACS URL, client secret, certificate, claim mapping, or session store. Comparing with other apps sharing the IdP and inspecting sign-in logs isolates the component. Changing tenant-wide IdP configs for a single-app bug can trigger a larger outage.

### 14.2. Status Endpoint Green While Logins Fail

Infrastructure health checks may only test HTTP 200 on one endpoint while directory, MFA, token signing, or consent/policy engines are failing. Combine endpoint health with canary sign-ins and telemetry from real steps. Never use a lone health check as the incident closure condition.

### 14.3. Repeated Login Attempts Causing Lockouts

When the IdP is slow or users mistype credentials, unbounded retries can trigger account lockouts or rate limits. Limit controlled testing, separate password errors from outages, resolve retry sources, and maintain managed test accounts.

### 14.4. Prematurely Rolling Back Signing Keys

Rolling back signing certificates or JWKS without evaluating issued tokens/assertions can cause apps to reject new or old sessions. Maintain clear rollover/failback plans, test relying parties, and retain config-change evidence.

### 14.5. Leaving Break-Glass Open Too Long

Emergency paths opened during outages become residual access once the IdP recovers. Enforce post-review of expiries, owners, action logs, local permissions, sessions, issued tokens/secrets, and appropriate rotation.

### 14.6. Restoring SSO While Forgetting SCIM/JML

Users can log in yet Joiners remain unprovisioned, Movers retain old access, and Leavers keep active sessions; "green SSO" does not mean lifecycle management is safe. Run reconciliation and inspect dashboards per JML type post-outage.

## 15. Monitoring, SLOs, and IdP Incident Detection

An IAM dashboard should separate **IdP availability, auth performance, federation, provisioning, and access rights** so JML failures are not buried under login success totals.

| Metric | Meaning |
|---|---|
| **Authentication success rate** | Rate of valid logins succeeding, broken down by app, region, client type |
| **Endpoint availability/latency** | Availability and latency of authorize/token/SSO/metadata endpoints along real flows |
| **MFA completion/failure** | Rate of completed challenges, provider errors, and policy blocks |
| **Federation error rate** | Rates of issuer, signature, redirect, callback, audience, assertion expiry errors |
| **Token issuance/rejection** | Tokens issued, signing errors, app-side validation failures by cause |
| **Account lockout rate** | Locked subjects, repeat rates, credential error vs attack split |
| **Provisioning/reconciliation drift** | Targets where actual differs from desired, split by Joiner, Mover, Leaver |
| **Leaver revocation latency** | Time from Leaver effective time until critical paths and targets verify |
| **Backlog age / DLQ count** | Age of unprocessed JML events, retry failures, stuck cases |
| **Emergency access usage** | Break-glass/local emergency access usage, owners, and lifespans |

SLOs should describe **what legitimate users and security require**: completing policy-compliant logins, timely provisioning, verified Leaver revocations. If users keep logging in via stale sessions, session success metrics do not reflect fresh sign-in issuance. Measure the two separately.

Alert thresholds have no universal fixed numbers across environments. Operations teams should calibrate thresholds from baselines, business criticality, event wait times, and user impact, paired with clear escalation paths.

## 16. Sample Incident and Audit Record

~~~yaml
incident_id: IAM-IDP-EXAMPLE-104
severity: P1
detected_at: "2026-11-23T10:05:00+07:00"
idp_ref: corporate-idp-tenant-a
observed_symptoms:
  - oidc-token-endpoint-latency
  - mfa-challenge-failures
affected_scope:
  applications:
    - employee-portal
    - ticketing-app
  new_login: IMPACTED
  existing_sessions: PARTIALLY_AVAILABLE
correlation_refs:
  - signin-event-5091
  - app-trace-884
security_assessment_ref: soc-review-104
change_approval_ref: emergency-change-104
root_cause_category: IDP_DEPENDENCY_FAILURE
recovery:
  canary_oidc: VERIFIED
  canary_saml: VERIFIED
  mfa_policy: VERIFIED
  app_sessions: VERIFIED
jml_reconciliation:
  joiners_pending: 0
  movers_with_old_grants: 0
  leavers_pending_revoke: 0
emergency_access_review_ref: privileged-review-104
exceptions: []
restored_at: "2026-11-23T11:20:00+07:00"
incident_status: CLOSED
~~~

IDs, figures, and timestamps are **mock data**. In practice, store links to protected logs: original events, request IDs, analysis results, approvers, config changes, canary verifications, JML outcomes, and exception lists. Audits must never contain passwords, access tokens, authorization codes, ID tokens, unredacted SAML assertions, session cookies, or recovery codes.

### 16.1. Evidence Required to Close an Incident

1. **Symptoms and scope:** logs/metrics proving what disruption occurred and which apps/users were impacted.
2. **Cause and intervention:** root cause, change ID, operations or provider actions, timestamps, and accountable owners.
3. **Verified availability:** OIDC/SAML canaries, MFA, policies, and app sessions within scope.
4. **Access control integrity:** Leavers, Movers, admin rights, SCIM, local accounts, and relevant sessions/tokens reconciled.
5. **Emergency permissions closed:** break-glass/local access post-reviewed with no unapproved residuals.
6. **Open exceptions:** if any, owner and remediation deadline; clearly separate service availability restoration from ongoing security remediation.

## 17. Case Exercises With Guided Solutions

### Scenario A — All Apps Report SSO Errors

Portal, CRM, and ticketing all time out redirecting to the IdP; DNS resolves yet the authorize endpoint returns 503 from multiple networks. Users with existing app sessions can still view some data.

**Approach:** open an IdP incident, inspect status/health and dependencies, evaluate new-login impact, review approved continuity plans. Do not allow sessions to extend indefinitely; ensure an app-level Leaver handling path exists during the outage. Post-recovery, run canary sign-ins and reconcile the JML backlog.

### Scenario B — Only One SaaS Fails After Rotating Signing Certificates

OIDC apps work normally; one SAML SaaS reports invalid signature after certificate rollover.

**Approach:** compare current metadata/certs at the IdP and SaaS, check issuer/audience, coordinate with the app owner to update trust via change control. Verify SAML assertions validate properly; strictly never disable signature verification or alter tenant-wide settings for a single app.

### Scenario C — Widespread MFA Provider Failure

Users enter valid passwords yet challenges fail to send. IdP endpoints and directory are healthy, but apps cannot establish new sessions.

**Approach:** isolate the MFA dependency, inspect risk policies/providers, escalate, and use pre-designed recovery channels. Maintain MFA or approved alternate factors; never turn off second-factor auth tenant-wide. Post-recovery, verify both MFA success and policy enforcement.

### Scenario D — Urgent Leaver During IdP API Outage

HR orders immediate termination; IdP API times out, while a SaaS still holds a local login and API token for that person.

**Approach:** verify the authoritative order, block controllable local app/VPN/PAM paths, revoke tokens/sessions at targets, and log unaddressed targets and owners. Once the IdP recovers, disable the account, prevent stale `active=true` jobs from replaying, and verify all grants/tokens are revoked.

### Scenario E — IdP Recovers Yet Mover Keeps Old Access

Post-outage, the new group for a Finance employee assigns fine, yet the old Support group remains because the revoke event got stuck in a queue.

**Approach:** do not close all remediation just because SSO is green. Reconcile desired–actual, prioritize revoking Support access, check nested grants and stale tokens/sessions, verify SoD, and retain evidence. Fix queue retries and version guards to prevent recurrence.

### Scenario F — Service Workload Cannot Fetch New Tokens

A batch job using workload federation fails token exchange while browser user SSO works fine. Someone suggests swapping in a personal admin token.

**Approach:** inspect issuer/trust, token endpoint, credential method, workload policy, and secret rotation. Restore using an owned service identity with least privilege, bounded retries, and authorized-scope testing. Never use personal tokens to bypass service principals or audits.

## 18. Quick Operational Checklist

| Stage | Acceptance Questions |
|---|---|
| **Intake** | Incident ID, scope, timestamp, error/correlation IDs, and severity captured? |
| **Triage** | Separated IdP, directory, MFA, OIDC/SAML, SCIM, and app issues? |
| **Security** | Signs of attack, account compromise, or emergency hold? Engaged SOC as needed? |
| **Containment** | Sensitive rights protected, Leavers blocked at controllable targets? |
| **Continuity** | If using failover/break-glass, are approvals, scope, expiry, and audits in place? |
| **Recovery** | Restored infra, federation, signing metadata, and MFA via approved changes? |
| **Canary** | Fresh OIDC/SAML sign-ins, MFA, and app sessions verified? |
| **JML reconciliation** | Joiners, Movers, Leavers, and service identities reconciled actual–desired? |
| **Residual access** | Old sessions/tokens, local grants, break-glass, and old admin rights reviewed? |
| **Closure** | Complete evidence, stable monitoring, open exceptions have owners/deadlines? |

## 19. Practical Conclusions

An **Identity Provider** incident must be handled at the right layer: infrastructure, directory, MFA, OIDC/SAML federation, tokens, applications, or provisioning. Restoring login is only part of the objective. A **complete IAM operations runbook** also ensures Joiner–Mover–Leaver decisions still execute properly, invalid sessions and permissions are revoked, emergency paths are closed, and outcomes carry audit evidence.

The final principle is **restoring availability while preserving trust boundaries**: authenticate exact subjects, enforce RBAC/ABAC and MFA per policy, prevent stale events from reopening Leavers, and verify actual state inside applications rather than stopping at an IdP-restored alert.
