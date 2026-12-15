# Handling Exposed Credentials in IAM: Detection, Containment, Revocation, and Safe Recovery

## 1. Why Is Credential Exposure a Critical IAM Incident?

A **credential** is information or material enabling a subject to prove identity or obtain access: passwords, API keys, access/refresh tokens, private keys, client secrets, service account authentication material, private key certificates, recovery codes, or hijacked MFA factors. **Credential exposure** occurs when there is reason to believe such material appeared in an unauthorized location, was accessed by unauthorized parties, or could have been copied.

Credential exposure does not automatically prove unauthorized use occurred; however, **seeing no abuse in logs also does not prove the credential remains safe**. Some keys/tokens allow access outside the IdP, and logging may be incomplete. The operational goal is to **invalidate usability of potentially exposed credentials based on risk**, determine the blast radius, preserve evidence, restore legitimate access, and prevent recurrence.

Within the **IAM operations** chapter of the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, this runbook ties directly to the **Joiner–Mover–Leaver (JML)** model: new identities must be verified before receiving credentials, role changes require revoking old credentials/rights, and departing personnel must lose access even if stale sessions or keys persist. Steps connect **Identity Provider (IdP), Single Sign-On (SSO), SCIM, RBAC/ABAC, service accounts, PAM, auditing**, and the goal of reducing **residual access**.

**After this lesson, you will be able to:**

1. Classify suspected exposed credentials and locate the systems governing their permissions, scope, and exposure window.
2. Design incident response in the proper order: containment, revocation/rotation, anomalous activity investigation, recovery, and verification.
3. Handle differences among passwords, sessions/tokens, API keys, OAuth client secrets, SSH keys, certificates/private keys, MFA factors, and workload identities.
4. Keep Joiners, Movers, and Leavers secure during credential compromise, even when the IdP or connectors fail.
5. Compile auditable records with evidence without leaking credentials further into logs/tickets.

> **Scope and principles:** This is a reference runbook for defensive operations. Live incidents must follow SOC/IAM authority and organizational response policies. Priority tiers, target times, revocation/rotation APIs, and session termination capabilities depend on the platform. No single "change password" operation can invalidate all independent sessions, tokens, or keys.

## 2. How Do Credentials, Entitlements, and Identities Differ?

| Component | Function | Example and Risk When Exposed |
|---|---|---|
| **Identity** | Represents a human or workload subject | Employee, contractor, service identity; requires verification via persistent ID |
| **Account** | Login record in IdP, directory, or application | SaaS user still active even after HR emits Leaver |
| **Password / passphrase** | Secret factor used for authentication | Password reuse leads to multi-system access |
| **API key / personal access token (PAT)** | Credential accessing APIs or resources | May operate independently of SSO and survive logout |
| **Access token** | Typically time-bound authorization proof | Bearer tokens may work until expiry or active target blocking |
| **Refresh token** | Can be exchanged for new access tokens per issuer policy | Needs dedicated revocation or rotation handling where supported |
| **OAuth client secret** | Authenticates a client/confidential application | Exposure may allow client impersonation in applicable grant flows |
| **Private key / SSH key** | Proves key possession, signs, or authenticates | Must revoke trust/authorized keys and issue replacement keys |
| **Certificates and signing keys** | Binds identity/public key in a trust system | Private key leak impacts signing, mTLS, or federation; handle across trust scope |
| **MFA seed / recovery code** | Authentication factor or recovery path | Undermines MFA effectiveness; requires re-enrollment/rotation |
| **Entitlement** | Permitted actions post-authentication | Admin roles or access policies do not vanish merely by changing passwords |
| **Session** | Active logged-in state in a system | Cookies/sessions may stay valid after a password reset |

**One credential can bind to many permissions**, and one identity can own many credentials. For example, an employee has an SSO password, a source-control PAT, an SSH key, and a SaaS API token. When the IdP password leaks, investigate whether other credentials were impacted without assuming all keys leaked. When a PAT leaks, changing the IdP password rarely invalidates the PAT; revoke the exact token at the target platform.

### 2.1. Three States to Distinguish

- **Exposure:** credential appears in a repository, log, screenshot, chat, public document, or location lacking proper access controls.
- **Suspected compromise:** evidence indicates unauthorized parties likely accessed or copied the credential, without confirmed usage.
- **Confirmed misuse:** credible trail of unauthorized actions executed with the credential or related session/account.

These tiers are not a strict linear progression. Sometimes abuse is detected before the leak source is found; other times an exposed credential was never used. Response decisions rely on **exploitability, privilege scope, and consequences**, not status labels alone.

## 3. Where Credentials Can Reside in IAM Architecture

~~~mermaid
flowchart LR
    HR[HRIS / Contractor Source] --> JML[JML Orchestration]
    JML --> IDP[IdP / Directory]
    JML --> PROV[SCIM / Provisioning]
    IDP -->|OIDC / SAML SSO| APP[Application]
    PROV --> APP
    IDP --> MFA[MFA / Risk / Policy]
    APP --> LOCAL[Sessions / PAT / Local credentials]
    DEV[CI/CD / Workload] --> VAULT[Secret Manager]
    VAULT --> CLOUD[Cloud / Service API]
    PAM[PAM / JIT / Admin] --> CLOUD
    IDP --> LOG[Audit / SIEM]
    APP --> LOG
    VAULT --> LOG
    CLOUD --> LOG
    PAM --> LOG
~~~

Critical leak vectors in real environments:

1. **Users:** entering credentials on phishing pages, lost devices, sending screenshots showing recovery codes, storing passwords in misconfigured shares.
2. **Applications:** logging HTTP headers or tokens, config files holding client secrets, debug dumps, crash reports, overly readable backups.
3. **Repositories/CI/CD:** hardcoded secrets in source, Git commits, image/container layers, build artifacts, console-printed variables, pipeline logs.
4. **Infrastructure services:** API keys or private keys in misconfigured secret stores, snapshots/backups, server configs, automation scripts, SSH authorized keys.
5. **Federation:** improperly managed SAML signing private keys, OIDC client secrets, workload federation trusts, or mTLS certificates.
6. **Privileged admin:** PAM sessions, break-glass credentials, or shared admin accounts lacking clear ownership.

**Checkpoints:** is the credential used against the **issuer/IdP**, **target application**, **cloud resource**, or **secret exchange service**? Operators must locate where **revoke/disable/deny** authority resides. An action in the IdP does not invalidate all credentials issued by other apps.

## 4. Incident Response Model: From Detection to Case Closure

~~~mermaid
flowchart TD
    A[Suspected credential exposure detected] --> B[Log intake, preserve minimum evidence]
    B --> C[Classify credential type, owner, scope]
    C --> D{Usable and high risk?}
    D -->|Yes| E[Contain immediately per approved authority]
    D -->|Unclear| F[Verify urgently, apply appropriate limits]
    D -->|Proven inactive| G[Confirm status and investigate leak]
    F --> E
    E --> H[Revoke / Disable / Rotate at right source]
    G --> I[Assess prior unauthorized usage?]
    H --> I
    I --> J[Inspect sessions, tokens, grants, persistence]
    J --> K[Restore valid access per JML policy]
    K --> L[Reconcile actual and desired, safe test]
    L --> M{Criteria met to close?}
    M -->|No| N[Exception, owner, deadline, monitoring]
    N --> L
    M -->|Yes| O[Audit, RCA, fix leak source]
~~~

**Two tracks run in parallel:** preserving evidence and **curbing misuse**. Never delay disabling a key actively abused by unauthorized actors just to gather extra logs; equally, never destroy investigative data outside evidence preservation procedures.

### 4.1. Incident Responsibilities

| Role | Responsibility |
|---|---|
| **Reporter / Service Desk** | Report immediately via defined channel, describe leak site by reference; never copy credentials |
| **SOC / Incident Commander** | Classify severity, direct containment, investigate abuse indicators, preserve evidence |
| **IAM Operations** | Identify identity/credential, revoke sessions/tokens, lock access, update IdP and audit |
| **Application/Resource Owner** | Revoke API keys, PATs, local sessions, roles, and policies in target systems |
| **Platform/DevOps** | Rotate workload secrets, fix pipelines, vaults, app configs, and dependencies |
| **HR / Sponsor** | Verify JML status, subject/owner, contractors, and authorized timelines |
| **PAM/PKI Owner** | Handle signing keys, certificates, SSH, admin/break-glass credentials, and post-reviews |
| **Legal/Privacy/Compliance** | Assess reporting obligations and data protection when incident scope warrants |

No individual may self-confirm keeping their own exposed admin permissions. All emergency access, exceptions, or replacement credentials require an owner, scope, and expiration.

## 5. SOP-CL01 — Signal Intake and Information Protection

**Trigger:** secret spotted in repository, secret scanner alert, leaked log/token, user phishing report, anomalous login alert, unusual vault audit, or owner suspects credential leak.

1. **Create incident/ticket** attaching `incident_id`, detection timestamp, reporter, involved systems, signal source, and preliminary severity.
2. **Prevent further leakage during response:** never paste passwords, tokens, private keys, or recovery codes into tickets, chats, emails, or screenshots. Use only paths/IDs of inspected artifacts in authorized locations; limit secret previews.
3. **Identify credential type** and issuer/owner if known: IdP password, SaaS API key, PAT, OAuth client secret, private key, MFA recovery, service identity, etc.
4. **Identify exposure location:** public/private repository, logs, devices, artifacts, vault, webpages, shared documents. Assess who could read it and the potential access window.
5. **Verify active status via safe metadata:** key ID, fingerprint, secret version, active flag, bound resources. Avoid running test logins with a suspected leaked credential unless using an approved test workflow.
6. **Preserve evidence:** retain commit paths/versions, timestamps, audit event IDs, ACL configs, access logs, and leak records in controlled investigative channels; do not wipe logs/commits before investigators capture needed facts.
7. **Notify SOC/IAM and owners immediately when risk warrants**, even before confirming usage. If the credential remains active over sensitive scopes, initiate containment in parallel.

**Output:** record containing IDs, evidence references, credential type, owner or interim owner, estimated blast radius, containment decision, and accountable teams.

### 5.1. Avoiding Further Secret Propagation While Gathering Evidence

| Practice | Reason |
|---|---|
| Use secret IDs, key fingerprints, or safe variable names | Reference the exact object without exposing its value |
| Keep logs/exposure artifacts in ACL- and retention-controlled evidence stores | Supports investigation while controlling readers |
| Redact `Authorization` headers, cookies, private keys, query tokens | Avoids creating extra valid copies of credentials |
| Record clear timestamps and timezones | Computes exposure windows and correlates events |
| Restrict ticket and attachment viewers | Reduces secondary exposure surface |
| Alert Security when sensitive data was potentially accessed | Evaluates obligations and impact per procedure |

## 6. SOP-CL02 — Determining Blast Radius, Risk, and Triage Order

### 6.1. Blast Radius Questions

1. **Who/what owns** the credential? Person ID, service principal, contractor, workload, shared account, signing authority, or tenant.
2. **Where does it authenticate?** IdP, VPN, cloud, SaaS, Git hosting, database, SSH, CI/CD, or service-to-service.
3. **What permissions does it hold** via **RBAC/ABAC, scopes, resource policies**, and inherited groups? Can it read PII, edit data, deploy production, grant new rights, or access other secrets?
4. **Where was it seen**, who could access it, earliest exposure time, and detection time?
5. Is it **active** or expired/revoked? Can it mint new tokens or spawn sessions?
6. Are **other credentials derived or dependent** on it? E.g., refresh tokens, credential chains, temporary cloud credentials, or service secrets?
7. Is there **anomalous usage**, permission changes, new keys created, new MFA enrollments, data exports, or logins from unfamiliar devices/locations?
8. What operational constraints apply to immediate revocation, and what is the safe interim mitigation?

### 6.2. Reference Priority Classification

| Level | Example | Response |
|---|---|---|
| **P0** | Suspected compromise of SSO/token signing private key; active admin credential abused; Leaver production credential abused | Trigger urgent incident with SOC/IAM/PAM, restrict entry points, coordinate across entire trust chain |
| **P1** | Valid API key to sensitive data found publicly; PAT with production write rights; suspected leaked refresh token | Revoke rapidly via owner, investigate related sessions/keys and access scope |
| **P2** | Limited-scope credential placed in improper share, no abuse observed | Confirm scope, verify revoke/rotate, fix storage location |
| **P3** | Secret-like string proven to be a dummy, or credential revoked prior to exposure | Confirm via trusted source, fix hygiene, record triage result |

These levels are **examples**, not fixed SLAs. Risk also depends on data classification, network reachability, token lifetime, trust scope, revocability, affected resources, and intrusion indicators.

### 6.3. Pitfalls When Assessing Severity

- "It's a private repo so it's fine": private repos still grant access beyond strict need, or may be forked/mirrored.
- "Token expires soon so no need to revoke": even a short remaining lifetime suffices for abuse; assess scope and token-minting powers.
- "No weird logins so probably unused": APIs can be called without IdP logins, or logs may miss it.
- "Changing the password fixes it": PATs, refresh tokens, cookies, SSH keys, and app-local credentials require separate system-specific handling.
- "Service accounts aren't human so lower risk": workloads often hold broad rights and run off-hours.

## 7. SOP-CL03 — Containment: Blocking Abuse Before Returning to Normal

**Containment** curtails a suspected leaked credential's ability to remain usable or spawn new permissions. Actions must be scoped, owned, and verified; during active attacks, SOC may execute multiple steps concurrently.

### 7.1. Decision Sequence

1. Confirm the credential and the **system with revocation authority**. SaaS tokens revoke at the SaaS; mTLS private keys require trust/cert handling; IdP passwords control at the IdP/directory.
2. Check for **active abuse indicators** or privileged/sensitive data access. If present, prioritize locking usage paths, restricting sessions/tokens, and blocking newly spawned grants.
3. Identify production dependencies. For service credentials, coordinate with owners to activate safe replacements without leaving the leaked credential valid past acceptable bounds.
4. Execute **disable/revoke** or deny-policy updates per platform capabilities; if immediate revocation is blocked, apply Security-approved mitigations like blocking endpoints/sources, narrowing scopes, or isolating workloads.
5. Investigate and revoke **derived sessions/tokens/roles** if the credential could have created them.
6. Block automated **re-provisioning/re-grants** from JML jobs, scripts, or stale connectors that could re-enable out-of-policy permissions.
7. Record containment time and verification results; mark anything still reachable as an **open exception** with owner and deadline.

### 7.2. Containment Is Not Completion

| Action | Risk Reduced | Remaining Risk to Verify |
|---|---|---|
| IdP password reset | Curbs new logins using old password | Stale sessions, refresh tokens, PATs, local accounts |
| Disable user in IdP | Blocks certain new IdP login paths | Independent app sessions, API keys, local logins |
| Revoke one API key | Blocks that key per target semantics | Other keys, newly minted tokens, cache/propagation |
| Remove admin role | Reduces future policy permissions | Existing tokens/sessions holding old claims, direct grants |
| Swap signing key | Blocks old key once trust updates | Existing tokens, stale-trust systems, availability impact |
| Delete secret from current repo | Reduces visibility in new commits | Credential remains active; commit history/forks/caches persist |

For **Leaver events**, blocking access takes top priority at effective time per policy. If IdP/SCIM is down, use controllable revocation paths at applications/PAM/VPN; never wait for connector repairs to reduce risk.

## 8. SOP-CL04 — User Passwords, Phishing, and Account Takeover

When a user password is suspected leaked via phishing, devices, or logs, inspect the **entire account**, not just the password string.

### 8.1. Handling Workflow

1. **Verify exact subject:** use immutable subject ID, HR/JML state, registered devices/channels, and proper identity proofing. Never rely solely on email if the mailbox may be compromised.
2. **Block active risk:** per SOC direction, temporarily disable sign-in, force password reset, revoke sessions/refresh tokens, tighten authentication rules, or isolate devices.
3. **Execute password reset via authoritative IdP/directory**. Never ask users to send new passwords to Service Desk; never issue temporary passwords over public channels.
4. **Assess password reuse** and local-login apps; guide users to change passwords at relevant systems without reusing old ones.
5. **Inspect account tampering:** MFA methods, recovery options, email forwarding/delegations, app consents, OAuth grants, PATs, API tokens, groups/roles, and account owners.
6. **Revoke sessions and tokens per app capability**. Password resets do not always terminate active sessions; check both IdP and critical SaaS apps.
7. **Investigate suspicious logins and actions:** sign-in successes, sources/clients, password/MFA edits, data reads, key creations, or elevations across the risk window.
8. **Restore legitimately:** re-enable logins only after SOC/owner conditions, MFA verification, and desired-state RBAC/ABAC checks.
9. **Post-recovery monitoring:** watch anomalous sign-ins, repeated password resets, new MFA enrollments, API activity, and account lockouts.

### 8.2. If MFA Factors or Recovery Codes Leak

Credential compromise can involve **MFA seeds, backup/recovery codes, authenticator devices, or recovery email access**. In such cases, **disable or re-enroll the exposed factor per policy**, strongly verify the requester, inspect for unfamiliar enrolled factors, and audit sign-in history. Resetting a password while keeping a leaked recovery code leaves the threat unresolved.

Never disable MFA tenant-wide, send recovery codes via support channels, or treat "the user answered their name/department" as sufficient to reissue sensitive security factors.

### 8.3. If Account Takeover Indicators Appear

If anomalous successful sign-ins, MFA/forwarding edits, admin grants, suspicious OAuth consents, or data exports appear, escalate to **SOC incident response**, expanding investigation across devices, apps, and linked accounts. Never close once the user logs back in.

## 9. SOP-CL05 — API Keys, PATs, Access Tokens, and Refresh Tokens

These credentials typically operate **outside browser SSO sessions**. When exposed, an IdP password reset may not suffice.

### 9.1. Distinguishing Impact

| Credential | Typical Capability | Controls to Verify |
|---|---|---|
| **API key** | API access scoped to account/project | Revoke/disable key at issuer, find remaining keys, request logs |
| **Personal access token** | Acts as password substitute for APIs/repos | Revoke PAT, check scopes/repos, clone/push/permission activity |
| **Bearer access token** | Accepted by resource server until expiry or block | Check revoke/introspection/denylist support, token caches, resource policy |
| **Refresh token** | Exchanges for new access tokens per grant/policy | Revoke refresh token or token family where supported, inspect new tokens |
| **Session cookie** | Maintains active app session | Invalidate session at app, check session store and TTL |
| **OAuth consent/grant** | Lets app act on user's behalf | Audit/revoke suspicious grants, investigate app registration and scopes |

### 9.2. Token/Key Handling Runbook

1. Identify issuer, owner, client ID, token/key ID/fingerprint, and access scope; never store secret values.
2. Assess whether the token is active or refreshable, reachable scopes/resources, and exposure source.
3. Under approved authority, **revoke** the token/key or disable the client; during active incidents, prioritize immediate API blocking.
4. Revoke related refresh tokens, token families, or sessions **if platform-supported and risk-warranted**. For self-contained JWTs, issuer revocation may not stop resource servers immediately; inspect target-side deny controls or wait out expiry with mitigations.
5. Check whether the token created **other tokens/keys, app consents, admin rights, or new accounts**; revoke unauthorized artifacts per investigation.
6. If business continuity requires replacement, issue a new token with **minimum scope, appropriately short lifetime, and clear owner** via secret manager/secure channels.
7. Update clients/automation to use the new version, purge old keys from runtimes/configs, check retries, and verify effective access.
8. Verify the old credential is denied where safely testable; verify the new credential works **only** within approved scope.

**Warning:** never "test" by using a suspected leaked token to access real data out of scope. Prefer audits/metadata, test accounts, or bounded tests approved by the application owner.

### 9.3. Mock Verification Outcome Example

~~~yaml
credential_ref: api-key-id-42
issuer: billing-saas
owner_ref: billing-integration-owner
revocation_requested_at: "2026-11-23T15:05:00+07:00"
issuer_revocation_status: CONFIRMED
resource_access_after_revocation: DENIED
related_token_review: COMPLETED
new_credential_ref: api-key-id-43
new_scope: billing-invoice-read
production_health_check: PASS
~~~

This sample **contains no credential values**. In live systems, gather resource-server status, propagation delay, and API logs per platform capabilities.

## 10. SOP-CL06 — Service Accounts, Client Secrets, and Secret Rotation

Credentials for **service accounts, service principals, workload identities, or CI/CD** are often shared across instances, run continuously, and carry hidden dependencies. A leaked secret can allow data access, product deployments, or minting further credentials if over-scoped.

### 10.1. Pre-Rotation Dependency Checklist

Gather via safe references:

- **Service/workload ID** plus business and technical owners.
- **Environment:** dev, staging, production; tenant/project, region, and target systems.
- **Consuming apps:** scheduled jobs, workers, containers, VMs, CI pipelines, serverless, agents, or SaaS integrations.
- **Secret location/version** in vault and distribution method to workloads; avoid reading/printing raw secrets.
- **Scopes/permissions** of the service identity, cloud IAM privileges, data roles, and trust relationships.
- **Availability:** whether immediate revocation halts critical functions, and whether replacement/rollover credentials are designed.

### 10.2. Controlled Rotation Sequence

1. When abuse is evidenced or privileges are highly sensitive, SOC/owners may order **immediate disable/revoke** alongside an approved continuity plan.
2. For workloads needing continuity and supporting rollover, issue a new credential via secret manager with **minimum scope**, recording version/owner/expiry.
3. Update workload instances, CI/CD, and integration configs **via secure secret distribution tools**; never commit values to source or pipeline logs.
4. Verify workloads run properly with the new credential in the exact environment at least privilege; watch API auth failures.
5. **Revoke the old credential immediately once replacement criteria pass** per risk level. If an overlap window exists, Security/owners must approve its duration, monitor it, and keep it as brief as feasible.
6. Re-read issuer/vault state and verify the old credential is rejected across needed scopes; audit tokens/sessions minted prior to revocation.
7. Purge old secret copies from configs, images/artifacts, and publicly readable backups/logs under evidence preservation and retention workflows.
8. Record exposure root cause and add guardrails against hardcoding, CI log leaks, overly broad vault permissions, and inconsistent rotation.

### 10.3. Pitfalls to Avoid

| Mistake | Consequence | Fix |
|---|---|---|
| Rotate in vault yet instances fail to reload | Apps keep using old key or halt | Inventory dependencies, roll out, and verify every instance |
| Keep old secret indefinitely "just in case" | Suspected leaked credential stays usable | Bounded owned overlap, verified revocation |
| Use personal admin token instead of service secret | Loses accountability, over-privileges, ties to employee lifecycle | Use proper service identities and audits |
| Delete service account immediately when owner leaves | May take down production | Transfer owner, review rights, rotate credentials, check dependencies |
| Rotate secret while keeping broad admin scope | Excessive access persists | Combine with least privilege and RBAC/ABAC reviews |
| Miss container images/artifacts holding secret | Credential stays exposed via images/caches | Locate artifacts, restrict access, purge copies per policy |

**Long-term improvement:** consider managed identities, workload federation, or short-lived credentials over static secrets where infrastructure permits. Yet short-lived credentials **do not automatically guarantee** least privilege; roles, trusts, and resource rights still need review.

## 11. SOP-CL07 — SSH Keys, Certificates, Signing Keys, and Trust

Private keys and certificates carry distinct semantics. **The same password-reset procedure cannot be applied across SSH keys, mTLS private keys, application signing keys, and SAML signing keys.**

### 11.1. Exposed SSH Keys

1. Identify owner, fingerprint, where the public key is trusted, hosts, users, authorized keys, SSH certificate authority if used, and usage timestamps.
2. Per incident policy, strip the public key from targets or revoke corresponding SSH certificates/trusts; check local accounts, agent forwarding, and active sessions/connections.
3. Issue a new key pair via secure workflows, bound to the exact owner and resources; never paste private keys into tickets.
4. Inspect auth logs and host activity, checking for persistence/privilege escalation if unauthorized use is suspected; coordinate with SOC.
5. Verify the old key is rejected and the new key works only within permitted scope.

### 11.2. Exposed mTLS / Certificate Private Keys

Identify which certificate matches the private key, which endpoints/clients use it, CA/trust stores, validity period, and revocation mechanisms. Steps may include reissuing key pairs/certificates, revoking at the CA, updating trusts, rolling out replacements in tested order, and watching TLS errors. Some systems check CRL/OCSP while others do not; **verify actual trust mechanics and propagation** rather than assuming CA revocation blocks all connections automatically.

### 11.3. Signing Keys Used for SSO / Tokens

If a private key signing SAML assertions, OIDC/JWTs, or internal tokens is suspected compromised, blast radius can be massive because it underpins **trust across many relying parties/resource servers**.

- Activate IAM/SOC/PKI coordination at corresponding high priority.
- Identify issuer, key ID/certificate, trusting applications, token lifetimes, and potential abuse of the leaked key.
- Plan trust rotation/revocation per design: update JWKS/metadata, relying party caches, and signature validators.
- Assess issued tokens, deny/revocation mechanisms, forged-token detection, and signing-event monitoring.
- Watch availability: uncoordinated key swaps can break all SSO apps, yet trusting a suspected leaked key poses severe risk.
- **Never disable signature, issuer, audience, expiration, or nonce checks** to "restore" sign-ins.

### 11.4. Distinguish Expired Certificates From Leaked Private Keys

An **expired** certificate causes trust/availability outages, whereas a **leaked private key** creates identity forgery risk. Both can disrupt systems during rotation yet require different security investigations.

## 12. SOP-CL08 — Repositories, Pipelines, Logs, Devices, and Leak Sites

Handling a suspected exposed credential usually involves **two distinct yet linked workstreams**: **invalidating the credential** to stop usage and **remediating the leak site** to stop further reading. Deleting a line of source code does not invalidate a live token.

### 12.1. Secrets Found in Git / Repositories

1. Alert SOC/owner via commit/file/branch reference without copying the secret.
2. Assess public/private repo visibility, forks, mirrors, clones, CI artifacts, and authorized readers.
3. **Revoke/rotate the secret before or alongside code cleanup**, based on urgency; do not wait to scrub entire Git history before invalidating.
4. Fix the app to read secrets from a vault/secret manager, strip hardcoding, and test.
5. Under owner- and Security-approved procedures, clean the current leak site, artifacts, and secret-bearing history where feasible. Note that rebasing/rewriting history affects collaboration and **cannot erase existing clones/forks**.
6. Add pre-commit/CI secret scanning, policy reviews, repo/artifact access controls, and alerts to prevent repeats.

### 12.2. Tokens Written to Logs / Telemetry

Locate the logger, tracer, middleware, reverse proxy, or error reporter emitting the credential; disable/mask the sensitive field via approved change. Scope log viewers, exports, retention, backups, and third-party telemetry sinks. Revoke/rotate affected credentials; retain investigative logs in restricted stores and handle old copies per policy.

Never rely on a regex "masking secrets" as proof of safety if credentials persist in historical logs or remain readable via raw APIs even when masked in the UI.

### 12.3. Lost or Suspected Compromised Devices

When credentials sit on a lost device or malware may read keys/tokens, coordinate with Endpoint/SOC to isolate the device, revoke potentially stolen sessions and credentials, audit the account/MFA, and recover on a trusted device. Do not merely change the password from the suspected infected device without proper controls.

### 12.4. Accidental Sharing via Email / Chat / Documents

Tighten ACLs, revoke document viewing rights if possible, identify recipients and access history, then revoke/rotate credentials. Recalling/deleting messages curbs extra exposure but cannot guarantee recipients did not already copy the content.

## 13. Investigating Abuse Signals and Scope Expansion

Revoking the credential curbs immediate risk. To determine whether broader incident response is needed, investigate **how the credential was used during the exposure window**.

### 13.1. Establishing a Timeline

Typical milestones to establish:

- **T0 – Earliest possible exposure:** first commit, time file/log became public, or device loss.
- **T1 – Last known legitimate usage** before and during the risk window.
- **T2 – First anomalous access indicator**, if any.
- **T3 – Detection and incident declaration time**.
- **T4 – Confirmed containment and revocation time** at issuer/targets.
- **T5 – Time old credential verified unusable** per system mechanics.

Timelines must state timezones, log ingestion lags, and **uncertainties**. If T0 cannot be established, document the chosen investigative window and data gaps.

### 13.2. Signals to Review

| Category | Signals |
|---|---|
| **Sign-in / IdP** | Unusual sign-in successes, unseen client/IP/device, spike in MFA enroll/reset, anomalous failures |
| **API / resources** | Spike in API calls, access to new datasets, bulk exports/downloads, admin endpoint calls |
| **Permissions** | New role grants, group memberships, added users, privilege escalations, policy/SoD exception edits |
| **Credentials** | Newly created PATs/API keys, unauthorized rotations, added SSH authorized keys, vault secret reads, new token grants |
| **Persistence** | Unusual OAuth consents/app registrations, cron/jobs, webhooks, automation identities, or local accounts |
| **Data transfer** | Object storage reads, database dumps, repo clones, file downloads, and export channels |
| **Service workloads** | Unusual CI runs, unexpected deployments, vault secret reads, cloud role assumptions |

**Do not conclude abuse solely from an unfamiliar IP**; account for VPNs, NAT, travel, valid automation, and context. Conversely, a familiar IP can still be abused by an unauthorized device or actor.

### 13.3. Incident Scope Creep

The initial credential may have been used to **mint new credentials or alter permissions**. Thus, after revoking, audit newly created rights and credentials. If a compromised account added an admin to a group, resetting that account's password does not remove grants given to the other account.

SOC decides when to escalate to deep forensics on endpoints/servers, legal evidence preservation, and regulatory notifications. IAM Operations provides permission/state metadata without arbitrarily accessing personal data contents outside authorized scope.

## 14. Relationship to the Joiner–Mover–Leaver Lifecycle

### 14.1. Joiner: Issuing New Credentials to the Right Person at the Right Time

Joiner workflows must verify identity before issuing accounts and login methods. If a temporary password or activation link leaks before start date:

1. Verify HR/sponsor source, subject ID, effective time, and delivery channel.
2. Revoke the leaked credential/link and check whether unauthorized logins, MFA registrations, or recoveries occurred.
3. Reissue via a secure channel with identity proofing; never activate early or grant broad permissions.
4. Reconcile IdP, SSO, SCIM, and RBAC/ABAC entitlements on mandatory apps once the new credential works.

**Example:** a Joiner account activation link is pasted into a public chat channel by mistake. Even if the link expires quickly, IAM must verify whether it remains active, revoke if needed, inspect any created MFA/sessions, and reissue to the verified person.

### 14.2. Mover: Old Credentials and Old Permissions Can Coexist

Someone transferring from Support to Finance may retain a Support-issued PAT, SSH keys to old environments, or access tokens holding stale claims/roles even after IdP groups update. When a credential is suspected leaked during Mover:

1. Read the **latest lifecycle state** and approved roles/rights for the new position.
2. Revoke the suspected leaked credential and unneeded old rights; check API tokens, local grants, nested groups, PAM, and SSO sessions.
3. Issue new credentials scoped/roled **for the current job**; never copy over all old permissions.
4. Check SoD, ABAC effectiveness, and SCIM/group claim delays.
5. Verify both that new actions succeed and old actions are denied.

Never re-grant Support rights just to restore an old PAT; doing so creates **residual access**.

### 14.3. Leaver: Lingering Credentials Are a Priority Issue

Effective Leavers must be blocked from signing in and stripped of permissions per policy. A departed employee or contractor may still hold:

- Application-issued API keys, PATs, tokens, and sessions.
- SSH keys, VPN credentials, local accounts, shared secrets, or delegated rights.
- Cloud/PAM admin rights or app/secret ownership.
- Credentials tied to workflows previously known only to them, yet still required by production workloads.

When a Leaver's credential leaks, act immediately by risk: **revoke credential, lock account, handle independent sessions/roles, reconcile apps, and store evidence**. If SCIM/IdP fails, coordinate with owners to disable/revoke directly at controllable apps and track deadlined exceptions. Never restore a Leaver account to download data; use handover/delegation workflows.

### 14.4. Rehires, Reactivation, and Identity Corrections

Returning personnel must never automatically reuse old credentials/tokens. Verify the new JML event, current roles, MFA, and policies; issue fresh access methods. If usernames/emails are recycled, match by **immutable subject ID** to avoid binding a predecessor's credentials to a new hire.

## 15. RBAC/ABAC, SCIM, and Reducing Residual Access

### 15.1. Credential Revocation Differs From Permission Revocation

Rotating a secret stops usage of the **old secret**, but does not automatically delete an identity's roles or grants. If a compromised identity granted permissions to another principal, **credential rotation does not undo those grants**. Reconcile actual–desired across all relevant targets.

### 15.2. RBAC and ABAC After Credential Compromise

- **RBAC:** audit groups, direct/inherited roles, temporary privileges, and self-assigned roles.
- **ABAC:** audit department/project/location attributes, device/time/risk conditions, and rules on affected resources.
- **SoD:** check simultaneous create-and-approve rights, especially if unusual new grants appeared.
- **PAM/JIT:** audit elevation sessions, standing privileges, admin keys/tokens, break-glass, and session logs.
- **Applications:** inspect local users, permissions, token scopes, and resources outside the IdP catalog.

**Verification checkpoint:** **effective access** must match **desired state** from lifecycle, current roles, approvals, and policies—not merely reflect changed IdP groups.

### 15.3. SCIM and Deprovisioning

SCIM syncs users/groups and sets users inactive (e.g., `active=false`) on supporting apps. Yet **SCIM deactivation does not automatically revoke all sessions/API keys**. Targets lacking API revocation need managed manual tasks.

If disabled in the app while an old provisioning job still holds `desired = active`, the connector could reactivate the user later. Fix the authoritative state, version guard, and run reconciliation after connector recovery.

### 15.4. Revoking Across Multiple Grant Paths

| Open Path | Example | Post-Action Check |
|---|---|---|
| IdP group | Old role via nested group | Group memberships / actual authorization |
| App-local role | Direct admin assignment | App permissions and valid deny test |
| Session/token | Old token retains admin scope | Revoke/deny, expiry, and resource-side validation |
| PAT/API key | API independent of SSO | Issuer status and API access post-revocation |
| Cloud IAM | Assume-role or service principal | IAM policies/trusts and cloud resource audits |
| SSH/VPN | Key or certificate still accepted | Endpoint auth state and relevant connections |
| Service identity | Workload credential, broad role | Workload account, secret vault, and resource rights |

## 16. Credential Compromise During IdP, Vault, or Connector Failures

During incidents, credential revocation systems themselves may fail. The runbook must specify **alternate access-restriction paths within authorized capabilities**, while avoiding false claims that all credentials are blocked.

### 16.1. IdP Outage

If the IdP cannot reset passwords/revoke tokens, inspect controllable paths: resource policies, local apps, VPN, PAM, proxies/gateways, and SaaS accounts. For suspected hijacked credentials, Security may apply controlled interim blocks; **never build ad-hoc SSO bypasses lacking auditing/MFA**.

### 16.2. Vault or Secret Service Outage

If unable to read/mint new secrets, coordinate with Platform/owners per prepared emergency procedures; prioritize containment at issuers/targets where feasible. Never copy secrets to files/chats or uncontrolled backups to "work around the vault." Once restored, reconcile secret versions, owners, and all consuming instances.

### 16.3. Revoke API Timeouts or Errors

| Signal | Decision |
|---|---|
| `401/403` | Verify connector/admin permissions; do not widen scope arbitrarily |
| `404` | Match key/user ID and actual state; may already be deleted |
| `409/412` | Check conflict/version; re-read and process the right object |
| `429` | Honor `Retry-After`, jittered backoff, prioritize risky credentials |
| `5xx/timeouts` | Set `UNKNOWN` and read target state before retrying |
| `2xx` | Accepted by API per semantics; verify resource-side |

For usable high-risk credentials, never wait on infinite retries. Open `EXCEPTION_OPEN` with owner, deadline, alternate containment, and SOC escalation.

## 17. Evidence Management, Auditing, and Incident Communications

### 17.1. Sample Operational Record

~~~yaml
incident_id: IAM-CRED-EXAMPLE-061
classification: EXPOSED_CREDENTIAL
credential_type: SERVICE_API_KEY
credential_ref: key-id-42
issuer: billing-saas
subject_ref: svc-billing-sync
owner_ref: billing-platform-team
detected_at: "2026-11-23T14:35:00+07:00"
exposure_source_ref: repository-commit-ref-102
exposure_window:
  earliest_known: "2026-11-22T08:00:00+07:00"
  latest_possible: "2026-11-23T14:40:00+07:00"
  certainty: ESTIMATED
decision_refs:
  - soc-triage-061
  - change-approval-061
containment:
  action: revoke-key-and-restrict-resource
  at: "2026-11-23T14:45:00+07:00"
  evidence_ref: issuer-audit-771
rotation:
  new_credential_ref: key-id-43
  distributed_via: approved-secret-manager
  workload_verification: PASS
investigation:
  access_review_ref: billing-api-audit-090
  suspicious_usage: NOT_CONFIRMED
  visibility_limit: limited-logs-before-2026-11-22
verification:
  old_credential: DENIED
  new_credential_scope: VERIFIED_MINIMUM
  access_review: COMPLETED
exceptions: []
case_status: CLOSED
~~~

**All IDs and timestamps above are mock data.** Never put passwords, tokens, private keys, cookies, or recovery codes in audits. If raw leaked contents must be preserved for investigation, store them in a protected evidence vault per procedure; tickets link only to references.

### 17.2. Evidence Links Required

1. **Detection source:** alert, user report, audit event, repository/asset reference.
2. **Credential scope:** issuer, ID, owner, resources, permissions, and possible exposure window.
3. **Decisions:** risk classification, approvers, containment measures, and changes per incident policy.
4. **Actions:** revoke/rotate/disable, session/token/role edits, operators, timestamps, and system outcomes.
5. **Investigation:** sign-in/API activity, spawned grants, sensitive access events, visibility limits.
6. **Verification:** old credential denied; new credential least-privileged; app and JML work properly.
7. **Closure:** root cause, anti-recurrence changes, open exceptions, and follow-up schedule.

### 17.3. Communicating With Users and Application Owners

Support messages must specify **clear actions over secure channels**—such as resetting passwords via the official IdP portal, verifying MFA, retiring old tokens, and updating integrations. Never instruct users to reply with passwords/OTPs or click unverified URLs.

If personal data was potentially accessed, engage Legal/Privacy/Compliance per organizational rules to determine reporting duties and wording. IAM must not publish conclusions beyond supported evidence.

## 18. Monitoring, Metrics, and Recovery Conditions

### 18.1. Recommended Metrics

| Metric | Meaning |
|---|---|
| **Time to detect** | From earliest possible exposure to system/operator discovery; note uncertainty |
| **Time to containment** | From detection/triage until usage paths are restricted per defined criteria |
| **Time to verified revocation** | From incident until issuer/target confirms old credential is unusable |
| **Active exposed credentials** | Suspected leaked credentials still active, split by privilege tier and age |
| **Rotation coverage** | Share of workloads/instances receiving the new secret version |
| **Compromised session/token backlog** | Sessions/tokens/keys awaiting verified handling |
| **Residual privilege count** | Permissions on affected credentials/accounts still diverging from desired state |
| **Repeat exposure rate** | Secret leaks recurring from the same root cause or source |
| **Secret scanner signal quality** | True-positive rate, missed leaks discovered, triage latency |
| **Leaver credential residue** | Leaver credentials still working past effective time |
| **Exceptions overdue** | Unrevoked targets/credentials with owners/deadlines past due |

Metrics have no universal fixed SLAs. Active privileged credentials or sensitive-data access generally demand high-priority response per policy; distinguish **revocation requested**, **applied**, and **verified denied**.

### 18.2. Incident Closure Criteria

| Verification Question | Acceptance Requirement |
|---|---|
| Exposed credential accurately identified? | ID/fingerprint, issuer, owner, type, and scope confirmed |
| Old credential usability blocked? | Readback/revocation evidence, or explicitly managed risk exception |
| Derived sessions/tokens/credentials handled? | Sufficiently scoped investigation and revoked as needed |
| Permissions and identity still align with JML? | Desired–actual reconciliation across IdP, SCIM/apps, RBAC/ABAC |
| No rogue accounts/permissions spawned? | Checked sign-ins, admin grants, MFA recovery, OAuth consents, key creation |
| New credential secure and minimal? | Secret manager, owner, expiry/rotation, right scope, and business testing |
| Leak site remediated? | Source/log/artifact/ACL handled per retention and evidence policies |
| Audit and exceptions complete? | Ticket, decisions, timeline, evidence, owners, and deadlines clear |
| Post-recovery monitoring completed? | Observation window covers needed traffic/job cycles with zero re-leaks or re-grants |

If items remain unverified, never report "credentials completely safe." You may separate **credential usability blocked** from longer-running investigations, provided every exception carries an owner and deadline.

## 19. Practice Scenarios and Solutions

### Scenario A — PAT Committed to a Repository

An engineer accidentally commits a PAT with repository write rights. The secret scanner flags it after the branch was shared with many people.

**Approach:** open an incident and identify PAT ID, scope/repos, branch read permissions, and exposure duration. Revoke the PAT at the issuer, audit Git/API activity and spawned keys/roles, and issue a narrowly scoped replacement PAT if required by business. Update code to use a secret manager, handle commits/artifacts per policy, and verify the old PAT fails. Never merely delete the line containing the PAT and close the ticket.

### Scenario B — Employee Phished and Signs of MFA Tampering

A user enters their password on a fake page; subsequently the IdP logs a new MFA factor enrollment. The employee says they can still sign in.

**Approach:** SOC treats as suspected account takeover; inspects unusual sign-ins, sessions, OAuth consents, and MFA methods. Lock risky access paths, reset password/revoke sessions per policy, disable unauthorized MFA factors, re-enroll via identity proofing, and audit roles/grants. Never rely on one successful login to declare safety.

### Scenario C — Departed Contractor's API Key Still Works

HR confirms contract end and IdP is disabled, yet a SaaS app retains an API key created earlier by the contractor.

**Approach:** prioritize revoking the key in SaaS, inspect local users/sessions and roles, and sweep all other contractor credentials. Capture evidence of API denial post-revocation, fix the Leaver workflow to inventory API keys instead of only disabling the IdP, and log an exception if targets cannot be verified immediately.

### Scenario D — Service Account Secret Leaked in Production Logs

An app logs `Authorization` headers into central logs for two days. Multiple workers share the secret.

**Approach:** restrict log read permissions and mask the leaking field, preserve needed evidence, identify secret scope/owner. Rotate via vault, roll out across workers, revoke the old secret after risk-appropriate verification, audit API activity during the exposure window, and process old logs per retention. Never paste the secret value into tickets to "cross-check."

### Scenario E — SAML Signing Private Key Suspected Copied

Alerts show unauthorized access to the store holding the private key used by the IdP to sign assertions across many applications.

**Approach:** engage SOC/IAM/PKI across the full relying-party trust scope, preserve evidence, plan key/metadata rotation, assess forged assertions and issued tokens, and verify signature/issuer/audience enforcement in each app. Never disable signature verification to avoid disruptions.

### Scenario F — Credential Exposed During IdP Outage

An admin password shows signs of compromise, yet the IdP reset API times out; several cloud systems still honor existing sessions/tokens.

**Approach:** engage SOC/PAM, use functional control points to restrict resource permissions, revoke sessions/tokens where supported, and monitor admin activity. Flag pending IdP actions and execute immediately upon recovery; never claim the incident is contained merely because the user cannot load the SSO screen.

### Scenario G — Mover Holds Stale Token Exceeding New Role

An employee moves to a read-only role yet keeps a PAT scoped to write data in their old project.

**Approach:** check the Mover event and desired access, revoke the old PAT, inspect other tokens, direct/inherited roles, and activity on old resources; issue a new read-only credential if needed. Verify both that new legitimate rights work and old project writes are denied.

### Scenario H — Credential Already Expired Before Leak

Secret scanner detects an API-key-like string in an old commit. Issuer metadata confirms the key was revoked **before the commit date** and maps to no active account.

**Approach:** record evidence of disabled state and timestamps; verify whether related copies or credentials remain active. Address code hygiene and scanner rules; neither assert compromise without evidence nor skip checking the source and error pattern.

## 20. Quick Operations Checklist and Core Principles

### 20.1. Checklist for IAM Operations and SOC

| Stage | Questions to Answer |
|---|---|
| **Intake** | Are incident ID, detection source, timestamp, owner, and evidence references present? |
| **Classify** | Is the credential a password, token, PAT, service secret, SSH key, cert, MFA, or signing key? |
| **Scope** | Still active? Which issuer? What privileges and reachable resources? |
| **JML** | Is the subject a Joiner, Mover, Leaver, or owned workload? |
| **Containment** | Usage paths and derived credentials blocked per risk level? |
| **Rotation** | New secret issued securely with right scope, owner, and production dependencies? |
| **Investigation** | Sign-in/API logs, key/token creation, grant edits, data reads, and log limits reviewed? |
| **Authorization** | IdP/SCIM/RBAC/ABAC/PAM/app grants reconciled actual–desired? |
| **Verification** | Old credential denied; new credential and valid rights working? |
| **Hygiene** | Leak site, logs/CI/repos/vault ACLs, and guardrails addressed? |
| **Closure** | Audits, RCA, monitoring, owners, and deadlines for exceptions complete? |

### 20.2. Six Core Principles

1. **Do not spread secrets during investigation:** use IDs/fingerprints and controlled evidence stores.
2. **Revoke at the exact issuer/target:** password resets, SSO logouts, SCIM disablement, and API key/session revocation are distinct actions.
3. **Contain before risk spreads:** simultaneously preserve evidence and block active credential usage paths.
4. **Investigate derived credentials and spawned grants:** other tokens, MFA factors, app consents, IAM roles, and rogue accounts do not disappear upon rotation.
5. **Respect lifecycle and least privilege:** never re-grant old Mover rights or reactivate Leavers; workloads need clear owners and scopes.
6. **Close with verified outcomes:** old credentials rejected, actual access matches desired state, leak source remediated, and audits hold full evidence.

An effective **exposed credential handling** process protects both **credential confidentiality** and **post-incident access accuracy**. Recovery is trustworthy only when legitimate humans and workloads operate under least privilege while all invalid credentials, sessions, and residual access are revoked or governed as controlled exceptions.
