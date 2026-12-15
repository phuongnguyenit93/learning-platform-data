# Credential Abuse in Identity Monitoring: Detecting, Investigating, and Preventing Credential Misuse

**Credential abuse** is the **use, attempted use, or exploitation of credentials/authentication states outside their permitted purpose, authority, or context**. Credentials here encompass more than **passwords**: they include API keys, access tokens, refresh tokens, session cookies, SSH keys, client secrets, certificates/private keys, recovery codes, service account credentials, and other authentication proofs.

An IAM system can log a successful login with password and MFA yet **still witness credential abuse**: an attacker may use a session token stolen after the user authenticated, or an unapproved CI job may use a production API key. Conversely, a credential appearing in a repository is **credential exposure**; it must be treated as a serious risk yet **is insufficient by itself to prove someone else used it**.

In **Identity monitoring**, the objective is observing **which person or workload is using which credential, where, when, to do what, over which authentication path, and what actions the target application actually permits**. Observations must link to identity state, roles, grant sources, and active policies—not stop at "login success/failure" labels.

This lesson belongs to the **Identity monitoring** chapter of module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`. The module examines **Joiner–Mover–Leaver (JML) identity lifecycle management**: from proofing, account creation, and permission provisioning to review and revocation when roles/relationships change; linking **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and residual access reduction**. Credential abuse is a critical link: an account disabled at the IdP may still leave behind **tokens, keys, sessions, or local target accounts** that are improperly controlled.

**Learning outcomes:** After this lesson, you will be able to distinguish credential exposure, theft, replay, misuse, and takeover; recognize patterns of password, MFA, session, OAuth, and non-human credential abuse; design provenance-aware log/signal sources; write detectors with coverage and confidence checks; triage, contain, rotate/revoke, and verify at targets; link incidents to JML, IdP/SSO/SCIM, and access rights; and operate audits, KPIs, and safe test suites.

> **Foundational principle:** **A valid credential does not prove the caller is an authorized business subject, and a credential revoked in one system does not prove all derived access paths have lost effect.** Authentication, authorization, sessions, credential lifecycles, and enforcement evidence must be separated.

## 1. Credential, Identity, and Authorization: Three Distinct Concepts

A credential is a **proof artifact** for an authentication or delegation mechanism. It is neither the identity itself nor a self-contained description of all permitted rights.

| Concept | Core Question | Example |
|---|---|---|
| **Identity** | Which human or workload? | `iam-user-1042`; `report-sync-prod` |
| **Account/principal** | Which entity does the target recognize? | Cloud service principal, SaaS user |
| **Credential** | Which artifact proves authentication? | Password, API key, certificate |
| **Authenticator** | Which mechanism verifies the proof? | Password verifier, FIDO2, mTLS |
| **Session** | Which continuous auth context is active? | IdP session, web session |
| **Access token** | Which token does the API accept? | OAuth bearer access token |
| **Authorization** | Which action on which resource is permitted? | `reports.read` for `org-17` |
| **Grant/entitlement** | Where does permission originate? | RBAC role, direct policy, JIT |
| **Audit event** | What was observed and by which source? | `TOKEN_EXCHANGE_SUCCEEDED` |

One user can hold multiple credentials. One workload can hold multiple keys/certificates. One credential can mint **derived sessions or tokens**. Thus the relationship is never just "one account – one password."

### 1.1. Authentication Success Does Not Mean an Action Is Valid

Suppose a user holds a valid token with `reports.read`. If a request targets another tenant, the API must still **Deny** per resource authorization. If a service principal holds `payments.execute`, the business API must still enforce **maker-checker/SoD** if the transaction requires an independent approver.

**Credential abuse monitoring** must sit alongside **PDP/PEP, RBAC/ABAC/PBAC, and business authorization**. Investigations relying solely on login logs easily miss API requests Permitted post-login.

### 1.2. Three Timestamps to Distinguish

- **Credential issued:** credential was created/issued.
- **Credential used:** the system received proof of credential or derived token usage.
- **Action committed:** the sensitive operation actually completed.

An issued access token not yet used differs from one used to read data, and an API Permit does not automatically mean the transaction committed.

## 2. Exposure, Compromise, Abuse, and Incident Are Not Synonymous

| Term | Meaning | What Can Be Concluded? |
|---|---|---|
| **Credential exposure** | Secret appears outside protected boundaries | At risk of use; requires risk-based containment |
| **Credential theft suspected** | Signals suggest secret/token was taken | Suspicion; investigate and block risky paths |
| **Credential compromise confirmed** | Strong evidence secret is no longer confidential/trusted | Handle per incident/policy |
| **Credential misuse** | Credential used outside permitted purpose/conditions | Intentional abuse, misconfiguration, or off-standard job |
| **Credential replay** | Access proof replayed in an unauthorized context | Distinguish replay from valid retries |
| **Account takeover (ATO)** | Unauthorized party gains control over an account | Conclusion requires multi-dimensional evidence |
| **Unauthorized access** | Action executed/Permitted violating policy | Must prove policy, actor, and resource context |
| **Benign anomaly** | Pattern deviation that is legitimate | Do not retain ungrounded compromise labels |

### 2.1. Example: Same Key, Four Conclusions

1. Key appears in CI logs → **exposure confirmed**.
2. Request arrives from unfamiliar IP → **suspicious use**, does not prove actor.
3. Provider log shows key exported out-of-scope data → **misuse/authorization failure** needing verification.
4. Target revoked key yet prior token still returns Permit → **residual effective access**.

Do not escalate conclusions from a single signal. Yet **do not wait to prove an attacker before containing**: exposed secrets, especially high-privilege ones, may require immediate rotation/revocation per policy.

## 3. Credential Types Requiring Monitoring

| Type | Typical Usage | Abuse Risk |
|---|---|---|
| **Password/passphrase** | User logins, legacy system accounts | Guessing, reuse, phishing |
| **Recovery code/recovery channel** | MFA/account recovery | Bypasses standard auth flows if hijacked |
| **Session cookie** | Web/SSO applications | Session hijack/replay |
| **OAuth access token** | Resource APIs | Bearer token used outside valid client |
| **OAuth refresh token** | Token endpoint | Extends access indefinitely if unrevoked |
| **OAuth client secret** | Authenticates confidential client to auth server | App-only token issuance outside purpose |
| **API key** | SaaS/integration APIs | Reuse, leakage, over-scoping, no expiry |
| **SSH private key/certificate** | Hosts/automation | Unauthorized OS/server access |
| **Certificate/private key for mTLS** | Workload-to-workload | Workload impersonation/trust boundary breach |
| **Cloud access key / signed request key** | Cloud APIs | Abuse of cloud principal privileges |
| **Kubernetes ServiceAccount token** | Cluster APIs/workloads | Namespace/cluster privilege misuse |
| **CI/CD secret/service connection** | Build/deploy pipelines | Prod credential leaks via untrusted jobs |
| **Database credential** | Services/jobs/DB clients | Out-of-purpose schema reads/writes |
| **PAM credential/checkout** | Privileged access | Used outside approved session/approval |
| **Workload federation trust** | OIDC/JWT exchange | Overly broad subject/issuer trust yielding unauthorized tokens |

### 3.1. Not Every Credential Is a Bearer Secret

- **Bearer API key/token:** anyone holding the valid value can try presenting it.
- **Certificate/private key:** requires possessing the private key for cryptographic proof; the public certificate alone is insufficient.
- **Phishing-resistant authentication (e.g., WebAuthn/FIDO2):** binds origin and proof-of-possession per protocol, mitigating common phishing vectors.
- **Sender-constrained tokens:** may require additional proof of holding a key/device.

Even so, **strongly authenticated sessions can still be abused** if session handling or authorization is weak. Never equate "hard to steal password" with "every transaction is safe."

## 4. Common Forms of Abuse

| Category | General Indicators | Sources to Cross-Check |
|---|---|---|
| Password spraying | Few passwords tried across many accounts | IdP sign-in failures, identity breadth |
| Credential stuffing | Many username/password pairs tried | Login patterns, bot/rate indicators |
| Password guessing/brute force | Many wrong tries on one target/account | Auth logs, lockouts/rates |
| Phishing/credential capture | Credentials submitted to untrusted flows | Email/security telemetry, incident evidence |
| MFA fatigue/push abuse | Many prompts/rejects prior to approval | MFA challenge events and device bindings |
| MFA reset/recovery abuse | Factor reset then used for odd login | Recovery approvals and authenticator enrollment |
| Session hijack/replay | Session appears in mismatched context | Session IDs/fingerprints, API/IdP logs |
| OAuth token misuse | Access/refresh tokens used outside client/policy | AS token events and resource servers |
| OAuth consent abuse | App granted unusual permissions | Consent, app permissions, principal, data use |
| API key leakage/misuse | Key in repo/log, used off-purpose | Secret scanning, vault, API gateway |
| Service identity compromise | CI/workload gets token or key outside trust | Cloud IAM, CI issuer, deployments |
| SSH/DB credential misuse | Privileged login from odd source or post-revoke | OS/DB audits, PAM |
| Credential sharing | One secret shared by many actors/workloads | Vault access, runtime, key usage |
| Stale credential | Leaver owner/old key still works | JML, registry, target verification |
| Permission escalation using credential | Actor uses credential to self-open roles | IAM changes, resource policies, audits |

**Never build detectors for passwords alone.** In SSO/OAuth environments, abuse frequently happens **after a user has logged in validly**.

## 5. Password Spraying and Credential Stuffing

### 5.1. Password Spraying

Defensive signature: multiple distinct accounts exhibit failed authentications linked to one campaign, typically dispersed more widely than single-account brute force. Evaluate:
- Unique identities failing within the window.
- Associated network sources/ASNs/client apps.
- Password authentication vs token refreshes.
- Error distributions and successes following bursts.
- Lockout events and rate-limit outcomes.
- Enterprise proxies/NAT and legitimate corporate logins.

**Does not require seeing attempted passwords**; never log raw passwords to identify campaigns.

### 5.2. Credential Stuffing

Uses leaked or reused credential pairs against services. Monitoring observes:
- Abnormal failure and success rates.
- Many involved accounts/client sessions.
- IP/ASN/user-agent variations showing campaign markers.
- Rare successful logins following many attempts.
- Subsequent MFA challenges or resets.

Relying solely on **failed logins from one IP** misses distributed attempts and false-positives on legitimate NAT/VPNs.

### 5.3. Single-Account Brute Force

Unlike spraying, one account may receive repeated guesses. Detectors should not trigger solely on failure counts because:
- Users forget passwords.
- Outdated mobile clients auto-retry wrong passwords.
- Attackers distribute attempts.
- Log sources may rate-limit or omit records.

**Context and trends** outweigh any single threshold.

### 5.4. Blocking Without Creating DoS for Legitimate Users

- Rate limit by account, principal, network, and global policy.
- Enforce appropriate MFA, preferring phishing-resistant factors where feasible.
- Leverage IdP anomaly detection.
- Never reveal "username exists" in error messages.
- Mitigate credential enumeration.
- Provide secure recovery for users locked out by attacks.
- Never auto-disable thousands of employees merely because attackers generated failed attempts.

## 6. MFA Abuse: Beyond Typing Wrong OTPs

MFA raises assurance yet can be exploited via:
- **Push fatigue:** flooding prompts hoping the user approves once.
- **Social engineering:** tricking users into sharing OTPs or codes.
- **Recovery misuse:** hijacking factor resets to swap authenticators.
- **Enrollment abuse:** adding new authenticators without subject consent.
- **Session-based abuse:** using pre- or post-MFA sessions unchecked by backends.
- **Downgrade:** forcing weaker factors if policies/configs allow.

### 6.1. Events to Observe

| Event | Questions to Ask |
|---|---|
| MFA challenge burst | How many prompts, and from which session? |
| MFA denied/rejected | Did the user reject or did it error? |
| MFA approved after many denials | Signs of fatigue? |
| Factor reset | Was recovery verified and approved? |
| New authenticator enrolled | Do device/user/approvals match? |
| Authenticator removed | Did it lower protection level? |
| MFA method changed | Was it downgraded outside policy? |
| Session assurance changed | Does the API receive context-accurate assurance? |

### 6.2. An Approved Challenge Does Not Prove Voluntary User Action

MFA approval can stem from confusion or social engineering. Correlate with:
- Login-initiating device/session.
- Authentication origin.
- Registered MFA factors.
- User reports or SOC cases.
- Timing and type of subsequent actions.
- Independent endpoint risk signals.

**Do not treat every MFA success as overriding other compromise signals.**

### 6.3. Risk Mitigation Measures

Prefer phishing-resistant authentication and origin/session-bound verification per platform capabilities. For push MFA, apply prompt limits, number matching, or equivalent protections where supported, without assuming they stop every abuse vector.

## 7. Session Hijacking and Session Replay

A web session can stay alive after login/MFA succeeds. If the session cookie or linked token is stolen, attackers can attempt reuse **without re-entering passwords**.

### 7.1. Suspicious Signals

- Same session reference used across mismatched contexts.
- Device/user-agent shifts abruptly while session binding stays static.
- Post-login resource actions deviating from baseline.
- API calls after logout, account disablement, or token revocation.
- High-risk actions immediately following anomalous cookie/session mutations.
- Session lacking required assurance calling sensitive endpoints.

**IP changes alone do not prove session hijack**: users switch Wi-Fi, mobile networks, and VPNs. IP is one signal, not a sole session identity key.

### 7.2. Separate State Across IdP, Application, and API

| Layer | Situation |
|---|---|
| IdP SSO session | Logged out or disabled |
| Application session | App-side cookie still valid or invalidated |
| Access token | JWT or opaque token with its own expiry |
| Refresh token | Can continue minting tokens unless revoked |
| Gateway authorization cache | May hold stale decisions |
| Target resource | Permits/Denies per policy at request time |

**SSO logout does not always revoke every app session or access token.** Conclusions must reflect platform capabilities and target evidence.

### 7.3. Protecting Sessions

- Secure, HttpOnly, SameSite cookies where appropriate for apps.
- TLS and mixed-content prevention.
- Token/session rotation following sensitive assurance changes.
- Session timeouts, idle timeouts, and cross-system logout propagation.
- Minimizing client-side token storage.
- Binding sessions to device signals where suitable without excess false positives.
- Protecting resource endpoints against session fixation, CSRF, and token replay per threat model.
- Monitoring post-revoke requests, not just IdP session states.

## 8. OAuth/OIDC Token Abuse

OAuth access tokens, refresh tokens, and OIDC ID tokens serve **different purposes**.

| Credential | Primary Purpose | Abuse to Monitor |
|---|---|---|
| OAuth access token | Call protected resources | Token leak, wrong audience/resource, post-revoke use |
| OAuth refresh token | Obtain new access tokens | Stolen refresh token, reuse under rotation |
| OAuth client secret | Authenticate confidential clients | Off-purpose app-only token issuance |
| OIDC ID token | Prove authentication event info to RP | Misused in place of access tokens |
| Authorization code | Exchanged at token endpoint per flow | Replay/mis-binding if flow protections fail |
| Session cookie | Maintain app/IdP sessions | Stolen cookie/session reuse |

### 8.1. Valid Access Tokens Alone Are Insufficient

Resource servers must enforce by design:
- Issuer.
- Audience.
- Expiry/not-before.
- Signature/introspection.
- Scopes/roles and principal.
- Token type/binding if present.
- Resource/tenant authorization.
- Policy/deny/SoD at action time.

If an API checks only token signatures before allowing admin actions without resource scoping, credential misuse leads to **authorization bypass**.

### 8.2. Refresh Token Rotation and Reuse Detection

Some systems support **refresh token rotation**. Reuse of an old token can signal compromise, though detection semantics and responses depend on the provider, session design, and legitimate race conditions.

On reuse signals:
- Verify client/session/token family.
- Check concurrent legitimate requests.
- Assess event reliability.
- Contain/revoke the token family if policy dictates.
- Investigate API accesses and downstream tokens.

**Do not automatically conclude every refresh token reuse event is an attacker**, yet never ignore it when security-significant under the provider's model.

### 8.3. OAuth App Consent and Application Permission Abuse

Users or admins may consent permissions to apps they do not fully understand. Signals:
- New app consented rights to read sensitive mailboxes/files.
- Application permissions exceeding purpose.
- Service principal granted org-wide roles.
- Consent granted by an actor lacking authority.
- New app credentials created outside process.
- Bulk data reads following consent.

**IdP authorization and consent do not guarantee apps use permissions properly.** Maintain app governance, permission reviews, resource auditing, and grant/client-secret revocation when needed.

### 8.4. Workload Client Credentials

In OAuth client credentials, tokens represent client/workload rights, not an interactive human user. If a backend serves human user requests via an app-only token, enforce **business object-level authorization/SoD** for the user; never let broad machine rights become a *confused deputy*.

## 9. API Key Abuse and Machine Credentials

API keys are typically provider-defined static bearer credentials. Abuse signs:
- Key found in repositories, CI logs, chats, or build artifacts.
- Key used from undeclared sources/regions/workloads.
- Staging key calling production APIs.
- Read-only key attached to out-of-catalog admin roles.
- Key still used after rotation/revocation.
- Same key shared across uncontrolled consumers.
- Key newly created outside approvals.
- Key owned by a Leaver's personal account.
- One API key calling multiple out-of-purpose resources.

### 9.1. Never Log Secrets When Detecting Misuse

Logs should hold:
- `keyId` or safe fingerprint.
- Principal/workload ID.
- Action/resource/tenant.
- Result and correlation ID.
- Appropriate source IP/network metadata.
- Policy version and credential state.

**Never put raw API keys into SIEM**, even "to match requests"—doing so expands credential exposure surface.

### 9.2. Separate Keys by Purpose and Environment

Keys shared across dev/staging/prod complicate blast-radius control and rotation. Stronger designs generally use:
- Per-workload/purpose principals and credentials.
- Scoped API permissions.
- Owners/teams and backups.
- Vaults/secret managers.
- Bounded-overlap rotations with deadlines if supported.
- Target revocation and readback.
- Telemetry sufficient to identify consumers.

### 9.3. Exposed Keys Do Not Wait for Anomalous Usage

If a high-privilege production secret appears in a public repository, **exposure alone triggers containment per policy**, even before telemetry shows strange actors. Deleting the latest commit does not invalidate the old key.

## 10. SSH, Certificate, and Database Credential Abuse

### 10.1. SSH

Signals:
- Automation SSH keys used on out-of-inventory hosts.
- Authorized keys lingering after Leaver.
- Privileged logins outside PAM/JIT.
- One ownerless key shared across many systems.
- Expired SSH certificates alongside alternate access paths.
- Host keys or trust relationships altered outside change control.

Inspection requires **principal, key fingerprint/reference, host, session, command audit, source, approval**. Never log private keys.

### 10.2. mTLS/Certificates

Public certificates can be logged as metadata, while **private keys** must stay protected. Valid certificates prove cryptographic possession under configured trust, not blanket permission to call every API.

Anomalies:
- Certificates issued by unexpected CAs/trust domains.
- Mismatched identity SAN/workload bindings.
- Exposed private keys or certificates used outside approved runtimes.
- Rotations leaving two keys active past overlap limits.
- Broadened issuer/trust policies.

### 10.3. Database Credentials

Signals:
- Service DB users holding DDL/GRANT OPTION outside purpose.
- Credentials used from interactive workstations.
- App accounts accessing other schemas/tenants.
- DB users staying enabled post-decommission.
- Privileged sessions lacking change tickets.

**Credential abuse differs from permission drift** yet often pairs with it: an account with valid secrets and over-broad rights amplifies blast radius when secrets leak.

## 11. JML: Credential Abuse Shifts Across the Identity Lifecycle

IAM lifecycles produce **authoritative events** regarding employment, roles, workload ownership, and account status.

### 11.1. Joiner

Risks:
- Initial credentials sent over insecure channels.
- Temporary passwords not forced to rotate when required.
- Enrollment/recovery lacking subject proofing.
- MFA factors added by out-of-process actors.
- API keys issued before owners/purposes are approved.
- Roles granted prior to HR effective dates.

Monitoring must link:
- HR start/effective times.
- Identity proofing/enrollment evidence.
- Credential issuance.
- MFA registration.
- Privilege grants and target activations.
- Authentication outcomes.

**New hires lacking behavioral baselines are not automatically compromised.** Rely on onboarding rules and trusted lifecycle sources.

### 11.2. Mover

Risks:
- Old credentials/sessions retain prior roles.
- PATs created in previous roles go unreviewed.
- Direct target grants remain unrevoked.
- Keys/secrets previously managed by the user do not change owners.
- Token permission snapshots fail to refresh promptly.

Monitoring requires **desired vs observed vs effective access**, not IdP group memberships alone.

### 11.3. Leaver

Risks:
- Human logins remain accepted.
- Refresh tokens/PATs/sessions stay valid.
- Local SaaS/DB accounts stay enabled.
- Shared keys remain known to departed staff.
- Service identities created by Leavers lack owner transfer.
- Stale provisioning callbacks reactivate credentials/roles.

**Effective Leavers per policy are access-blocking conditions**, not "slight risk score bumps." Concurrently, avoid blindly deleting service identities still powering valid workloads; transfer ownership, rotate/revoke risky credentials, and verify.

### 11.4. JML Events Are Triggers, Not Replacements for Target Verification

HR recording Leaver and IdP disablement do not prove:
- SaaS sessions ended.
- Target PATs were revoked.
- Cloud STS tokens expired.
- DB/OS accounts locked.
- Workload secrets are out of former hands.

Reconcile access paths against **effective timestamps and target semantics**.

## 12. Credential Dependency Trees and Derived Access Paths

One secret can spawn multiple downstream credentials/sessions:

```mermaid
flowchart TD
    H[Human / Workload principal] --> A[Primary authenticator]
    A --> S[IdP / App session]
    S --> T[Access token]
    S --> R[Refresh token]
    H --> K[API key / client secret]
    K --> STS[STS / Token exchange]
    STS --> T2[Short-lived token]
    T --> API[Resource API]
    T2 --> API
    API --> D[Authorized data/action]
    POL[Current authorization + JML] --> API
    AUD[Identity + token + API audit] --> S
    AUD --> API
```

**A revoke command at the root node does not by default destroy every issued child node.** You must know:
- Token type and expiration.
- Whether resource servers check revocation state or verify signatures offline only.
- Whether sessions maintain server-side state.
- Cache policies and invalidation mechanics.
- Whether alternate credentials/direct grants exist.
- Whether API sensitive actions are verified Denied.

### 12.1. Never Guess by Credential Name

`client_secret` is not an access token. `ID token` must not authorize resource APIs. Provider-defined API keys may work directly or exchange for other tokens; check the actual architecture.

## 13. Detecting Credential Abuse Across Multiple Sources

| Source | Useful Observation | Limitation |
|---|---|---|
| **HRIS/JML registry** | Employment/role/owner effectiveAt | Does not know which tokens remain at targets |
| **IdP/SSO** | Logins, MFA, sessions, token issuance | Misses app-local sessions |
| **SCIM/provisioner** | Disable/revoke requests, retries, readbacks | 202 Accepted is not APPLIED |
| **IGA/access requests** | Valid rights/purposes/approvals | Desired does not prove effective |
| **API gateway/PEP** | Key/token IDs, actions/resources, Permit/Deny | May miss API bypasses |
| **Application/business audit** | Transaction outcomes, initiators/approvers | Not a credential auth source |
| **Vault/secret manager** | Secret reads/rotations/revokes, principals | Secret read does not prove use |
| **CI/CD** | Jobs/repos/environments, secrets exposure | Does not prove all downstream APIs |
| **Cloud IAM/STS** | Role assumptions, keys, token exchanges | Complex cross-account trusts |
| **MDM/EDR** | Device posture/compromise signals | Device context can go stale |
| **OS/DB/PAM** | Logins, privileged sessions, commands | Not every endpoint logs |
| **SIEM/threat intel** | Correlation/campaign indicators | Data gaps, false positives, stale IOCs |
| **Credential scanner** | Secrets appearing in code/logs | Exposure; does not prove misuse |

### 13.1. One Source Cannot Establish Attribution

Suppose an API logs `keyId=key-11`, and inventory shows `createdBy=An`. That **does not prove An made the request**; automation, colleagues, or attackers could use the key. Establishing actors requires **runtime consumers, CI runs, device/session bindings, vault accesses, network, and corroborating evidence**.

### 13.2. Proactively Measure Coverage

Seeing zero suspicious logins may happen because:
- IdP log APIs return only 30 days.
- A SaaS app sends no audit logs.
- Resource APIs bypass the gateway.
- Connectors lack tenant permissions.
- SIEM ingestion lags.
- Sessions never returned to the IdP.

Explicitly record `COMPLETE_FOR_SCOPE`, `PARTIAL`, or `UNKNOWN`. **Never turn UNKNOWN into "zero abuse."**

## 14. Data Model for Correlating Abuse

A credential event should connect **credential–principal–session–request–resource**.

| Field | Meaning |
|---|---|
| `eventId` | Deduplication/audit ID |
| `eventType` | AUTH_FAILURE, TOKEN_REUSE, KEY_EXPOSURE… |
| `principalId` | Stable human or service principal |
| `credentialRef` | Safe key ID/fingerprint, no raw value |
| `credentialType` | Password, API_KEY, REFRESH_TOKEN… |
| `sessionRef` | Related session if applicable |
| `workloadId` | Executing job/service |
| `humanInitiatorId` | Verified human initiator if present |
| `resourceRef` | Related tenant/API/object |
| `action` | Requested action |
| `sourceSystem` | Trusted observation source |
| `observedAt/ingestedAt` | Timestamps and lag |
| `outcome` | DENIED/PERMITTED/COMMITTED… |
| `signalConfidence` | Certainty level |
| `policyVersion` | Policy active at event time |
| `correlationId` | Flow linkage |
| `coverage` | Source completeness |
| `evidenceRef` | Pointer to protected evidence |

### 14.1. Illustrative JSON

```json
{
  "eventId": "identity-auth-20261123-701",
  "eventType": "POST_LEAVER_TOKEN_USE",
  "principalId": "iam-user-1042",
  "credentialType": "ACCESS_TOKEN",
  "credentialRef": "token-ref-778",
  "sessionRef": "session-ref-501",
  "resourceRef": "finance-api/org-17",
  "action": "reports.export",
  "sourceSystem": "finance-api-pep-audit",
  "observedAt": "2026-11-23T03:12:00Z",
  "ingestedAt": "2026-11-23T03:12:07Z",
  "outcome": "DENIED",
  "lifecycleContext": {
    "status": "LEAVER_EFFECTIVE",
    "effectiveAt": "2026-11-23T02:00:00Z"
  },
  "policyVersion": "finance-authz-v9",
  "correlationId": "request-991",
  "signalConfidence": "HIGH",
  "coverage": "COMPLETE_FOR_TARGET"
}
```

Example **contains no raw tokens, passwords, OTPs, or session cookies**. `credentialRef` is a safe system-generated identifier; never use intact token strings as IDs.

### 14.2. Audit Events Must State Exact Semantics

- `TOKEN_ISSUED`: token was minted.
- `TOKEN_PRESENTED`: token was sent to target.
- `TOKEN_VALIDATED`: target validated the token.
- `AUTHORIZATION_PERMITTED`: action allowed by policy.
- `BUSINESS_COMMITTED`: transaction actually completed.
- `REVOKE_REQUESTED`: block was requested.
- `REVOKE_APPLIED`: target reported applying it.
- `VERIFIED_DENIED`: verified required access paths deny.

Never use a generic word `SUCCESS` as proof for the entire chain.

## 15. Timestamps and Causality

Investigations must distinguish:
- `eventOccurredAt`: when the event happened at the source.
- `ingestedAt`: when received by SIEM.
- `credentialIssuedAt`.
- `credentialExpiresAt`.
- `revokedAt` or `revokeAppliedAt`.
- `identityEffectiveAt` of JML.
- `apiRequestAt` and `businessCommittedAt`.
- `verifiedAt`.

### 15.1. Late-Arriving Events

SCIM callbacks may arrive after HR Leaver; API logs may enter SIEM minutes late. Never rely on log arrival order alone. Require **source timestamps, clock skew, generation/version, correlation IDs, and confidence**.

### 15.2. "Last Seen" Is Not Creation Time

Seeing an API key used for the first time today does not mean it was created today. Fetch `issuedAt` from the registry or record `UNKNOWN`.

### 15.3. Revocation Timestamp Differs from Effective Access Expiry

A permission may be deleted in IAM before a token expires. Alerts must examine token policies and PEPs to classify post-revoke access rather than assuming every living token is an error across every architecture.

## 16. Designing Detection Signals: Severity, Confidence, Freshness, and Coverage

Detectors must separate:

| Attribute | Question | Example |
|---|---|---|
| **Severity** | If true, how big is the impact? | Production key with admin rights |
| **Confidence** | How exact is the evidence? | Provider-confirmed token reuse vs IP anomaly |
| **Freshness** | Is the signal still current? | 2-day-old IOC feed |
| **Coverage** | Were enough sources observed? | API A logs, API B does not |
| **Scope** | Which subjects/resources are affected? | `org-17` production |
| **Actionability** | How can it be blocked/recovered? | Revoke key at registry |
| **Provenance** | Who supplied the signal and via which channel? | Signed IdP event, native API audit |

**Low confidence does not imply low impact.** A suspected global-admin API key leak carries high severity even before usage is verified.

### 16.1. Missing Is Not LOW

When EDR telemetry is absent, never default `deviceSafe=true`. When a SaaS audit API errors, never conclude `noCredentialAbuse=true`. Record `SOURCE_UNAVAILABLE` or `UNKNOWN`, applying fallbacks based on resource sensitivity.

### 16.2. Freshness Semantics Depend on Signal Type

A confirmed-revoked credential is a **current state** requiring target verification, not a risk score decaying after minutes. Conversely, a months-old IP reputation hit may have gone stale; do not maintain permanent high risk without fresh evidence.

## 17. Preventing False Positives in Abuse Detection

Legitimate scenarios that resemble attacks:

- Employees switching between Wi-Fi and mobile networks.
- Logins via enterprise VPNs showing foreign geo.
- CI jobs running concurrently across multiple regions.
- Automated retries from dropped client connections.
- Password changes causing old mobile apps to fail repeatedly.
- Repeated MFA pushes from buggy apps.
- Legitimate recoveries/resets backed by tickets.
- DR drills utilizing break-glass accounts.
- New and old keys both active during approved rotation overlaps.
- Integrations running off-hours per batch schedules.

### 17.1. Never Use Geography as Absolute Verdict

GeoIP-based `Impossible travel` may reflect proxies/VPNs/NAT. Check device/session, known egress, source trust, and business context.

### 17.2. Separate Automation from Humans

A key used simultaneously from three cloud regions may be normal for distributed workloads; a personal PAT used inside CI is a distinct design risk. Baselines must match **subject type, workload topology, purpose, and expected execution paths**.

### 17.3. Unknown Is Not Benign

Inconclusive audits after triage should not auto-close as `BENIGN`. Record `INCONCLUSIVE` with evidence gaps, owner, and review deadline.

## 18. Identity Monitoring Architecture for Credential Abuse

```mermaid
flowchart TD
    I[IdP / SSO / MFA / token logs] --> ING[Trusted ingestion]
    H[HR / JML / IGA] --> ING
    V[Vault / secret scanning] --> ING
    A[API gateway / app PEP] --> ING
    W[Cloud / CI-CD / workload] --> ING
    D[Device / EDR / PAM] --> ING
    ING --> N[Validate schema + source + freshness]
    N --> C[Correlate principal / credential / session / target]
    C --> R[Rules + behavior + risk evaluation]
    R --> F{Finding or missing coverage?}
    F -- No --> M[Metrics / monitoring health]
    F -- Yes --> T[Case triage + owner + evidence]
    T --> K[Contain / revoke / rotate]
    K --> P[Target readback + effective authorization]
    P --> Q{All mandatory paths blocked?}
    Q -- Yes --> Z[Verified resolution + audit]
    Q -- No --> X[Partial / unknown + escalation]
    X --> K
```

### 18.1. Event-Driven and Scheduled Reviews

- **Event-driven:** process logins, key exposures, token reuse, unusual grants, post-Leaver access in near-real time.
- **Scheduled:** scan vaults/keys, compare workload inventories, check expired/revoked credentials, recertify owners, inspect orphan secrets.

Event-driven misses offline sources; scheduled scans lag. **Combine both** with a coverage dashboard.

### 18.2. Separate Detector from Remediation Executor

Detectors should favor read permissions; executors needing revoke/disable rights must be constrained by:
- Action policies.
- Scope and target.
- Approvals/manual reviews for high impact.
- SoD between analyst and approver where required.
- Audits, idempotency, and rollback plans.

Never grant a detector global admin solely to monitor credentials.

## 19. Detection Rule 1 — Password Attack Campaigns

Do not apply one threshold across every tenant. Correlate:
- Unique accounts failing.
- Total failures and success ratios.
- Accounts succeeding right after a failure burst.
- Network/ASN/client/app patterns.
- MFA challenges and lockouts.
- Known enterprise proxies.
- Rate-limit outcomes.
- Log coverage and source lag.

### 19.1. Conceptual Pseudocode

```text
detectPasswordAttack(window):
    events = trustedAuthEvents(window)

    coverage = assessAuthSourceCoverage(window)
    if coverage.incomplete:
        recordCoverageGap(coverage)

    grouped = groupByTenantAndCampaignIndicators(events)
    for group in grouped:
        accounts = countDistinctPrincipals(group)
        failures = countFailedPasswordAuth(group)
        successes = countSuccessfulAuth(group)

        if campaignPatternDetected(
            accounts, failures, successes,
            group.networkContext, group.sourceConfidence
        ):
            emitFinding(
                "POSSIBLE_PASSWORD_ATTACK_CAMPAIGN",
                evidenceRefs=group.eventRefs,
                confidence=assessConfidence(group, coverage)
            )
```

**This is defensive pseudocode**, stating no attack parameters. Production thresholds must calibrate to tenant scale and test data to avoid mass lockouts.

## 20. Detection Rule 2 — MFA Fatigue or Suspicious Factor Resets

Correlate:
- Multiple challenges on one subject/session.
- Rejections/timeouts followed by approval.
- Newly registered authenticators.
- Factor resets near privileged actions.
- Device/session/network shifts.
- Real recovery tickets/approvals.
- User reports or incidents.

### 20.1. Tiered Response

| Scenario | Response |
|---|---|
| User declines one challenge | Log, do not assume attacker |
| Many challenges without a valid session | Throttle/triage per policy |
| Factor reset lacking approval | Suspicious change, verify and contain |
| MFA approved from anomalous context | Risk-based step-up or session revocation |
| User reports not initiating login | Priority investigation, handle credentials/sessions |
| Privileged transaction after reset | Independently verify authorization and SoD |

**Do not keep pushing MFA prompts** to "test" suspected fatigue. Use appropriate verification and recovery channels.

## 21. Detection Rule 3 — Anomalous Session/Token Reuse

Reuse events may originate from provider token endpoints or runtime correlation.

Cross-check:
1. Safe token/session references.
2. Issuer and token type.
3. Client/workload/session binding.
4. Rotation semantics.
5. Concurrent legitimate client requests.
6. Post-event resource accesses.
7. Revocation status and active sessions.
8. Provider/API log coverage.

### 21.1. Never Use Raw Tokens as SIEM Correlation Keys

Use token IDs, opaque references, or safely generated hashes/fingerprints that do not leak bearer secrets. Never put raw tokens into traces or metric labels.

### 21.2. From Suspicion to Containment

For strong signals:
- Revoke token/refresh families or sessions per policy.
- Evaluate password resets/reauth where appropriate.
- Inspect user factors and device compromise.
- Verify API sensitive actions return Deny.
- Never close cases merely because IdP reported logout success.

## 22. Detection Rule 4 — Credential Exposure in Code and Pipelines

Signals:
- Secret scanner detects matching key patterns.
- Key ID exists in inventory and remains ACTIVE.
- CI build logs or artifacts contain credentials.
- Untrusted pull requests access environment secrets.
- Private key/certificate material committed.
- Old API keys still work despite rotation.

### 22.1. Prevent "Scanning to Detect" from Leaking Secrets Further

Scanners must process secrets in restricted environments, logging **finding ID, file reference, safe key ID/fingerprint** without forwarding raw secrets to dashboards, chats, or unauthorized third parties.

### 22.2. Never Let One Scanner Alone Verdict Compromise

A key-like string could be a test fixture; verify:
- Key format and source.
- Provider/key registry status if available.
- Exposure scope.
- Resource permissions/owner.
- Sensitivity and exploitability.
- Containment policy.

For real, high-risk ACTIVE secrets, **do not wait for usage signals** before revoking/rotating.

## 23. Detection Rule 5 — Credentials Used After Leaver or Revocation

A well-grounded rule:

```text
if identity.lifecycle == LEAVER_EFFECTIVE
   and targetObservedCredentialUseAfterEffectiveAt:
       emit("POST_LEAVER_CREDENTIAL_USE")

if credential.registryStatus == REVOKED
   and resourceServerPermittedRequestAfterRevocation:
       emit("POST_REVOKE_EFFECTIVE_ACCESS")

if workload.status == RETIRED_VERIFIED
   and issuedCredentialStillActiveAtTarget:
       emit("RETIRED_WORKLOAD_CREDENTIAL_PRESENT")
```

### 23.1. Do Not Confuse Human Tokens with Workload Secrets

A key with `createdBy=An` belonging to `inventory-sync-prod` still running after An's Leaver does not prove An accessed anything. Bind **credential principal** and **actual consumer**.

### 23.2. Old Callbacks Must Not Re-Grant Access

When a provisioning callback arrives post-revoke/Leaver, enforce version/generation checks against current lifecycle state. Prevent retries of stale grants from resurrecting access.

## 24. Detection Rule 6 — Service Identities Using Credentials Outside Purpose

Examples:
- Service `report-sync` is limited to `reports.write` on `org-17`.
- Its key calls `users.manage` or tenant `org-99`.
- Token issued from an untrusted CI branch.
- Credential appears on an unregistered runtime.
- Cloud principal creates new keys outside vault workflows.

Separate:
- **Purpose/desired:** what the workload is meant to do.
- **Assigned:** what permissions the key/principal holds.
- **Effective:** what actions the API actually Permits.
- **Used:** what actions were invoked/committed.

Even if the API correctly Denies, open an abuse finding for attempted misuse. If the API Permits out of scope, there is also an **authorization policy failure** to fix.

## 25. Detection Rule 7 — Anomalous Consent and Application Permission Expansion

Events:
- New app receives sensitive application permissions.
- Admin consent granted outside approvals.
- Unverified service principal owner.
- New client secret created on an over-privileged app.
- Resource owner did not approve tenant/resource scope.
- App-only token reads documents or mailboxes off-purpose.

Monitoring requires:
- Trusted consent/grant events.
- App registration and publisher/owner metadata.
- Actor/approver.
- Permissions/scopes and effective dates.
- Token issuance and actual API usage.
- App lifecycle/tenant policies.

**A technically valid consent event does not guarantee proper business use.** Responses must consider revoking grants, client secrets, and sessions/tokens per provider mechanics, not merely deleting app registrations.

## 26. Detecting Misuse via Authorization and SoD

Valid authentication credentials can still enable **business privilege abuse** when backends fail to verify the initiator.

Example:
- Binh is allowed to create payments.
- Service bot holds an app-only token to execute.
- Binh triggers the bot to self-approve transactions.
- The bot executes within a tenant.

This can violate **transaction SoD** even with a valid bot token and Binh's successful MFA.

Require:
- Trusted human initiator.
- Business transaction ID.
- Maker and checker IDs.
- Automation executor.
- Authoritative approval record.
- PDP/PEP outcome and business commit.
- Bot credential/trust mappings.

**Identity monitoring must never treat a service account as an independent approver** if the same actor controls both steps.

## 27. Correlation via Credential–Session–Principal–Resource Graph

Visualized as:

```mermaid
flowchart LR
    HUMAN[Human / workload identity] -->|owns| PRINC[Native principal]
    PRINC -->|has| CRED[Credential ID / secret ref]
    CRED -->|creates| SESSION[Session / token family]
    SESSION -->|presents at| API[API / target PEP]
    API -->|acts on| RES[Resource / business object]
    OWNER[Owner / purpose / JML] -->|governs| PRINC
    GRANT[RBAC / ABAC / scope] -->|authorizes| API
    AUD[Trusted logs + readback] -->|observes| SESSION
    AUD -->|observes| API
```

### 27.1. Linkages to Preserve

- Account ↔ canonical human/workload identity.
- API key ↔ principal, owner, purpose.
- Refresh token family ↔ application/session.
- PAM credential checkout ↔ approved actor/session.
- Cloud role assumption ↔ original principal and workload.
- CI token ↔ trusted issuer, repository/job/environment.
- Resource request ↔ effective policy/authorization decision.

**Display names/IPs alone cannot join these graphs.** Native IDs, tenant boundaries, timestamps, and safe token/key refs are essential.

## 28. Risk Assessment by Action and Resource

The same suspicious credential use carries different impacts:

| Action | Risk Impact | Response to Consider |
|---|---|---|
| Read non-sensitive dashboard | Limited | Triage/step-up if needed |
| Export personal documents | Higher | Block/restrict, investigate data access |
| Edit payment beneficiary | Very sensitive | Independent transaction approval |
| Create new API key/cloud role | Can permanently escalate privileges | IAM containment + scan grants |
| Disable audit logging | Destroys evidence | Restore protections and independent sources |
| Delete backups | Impacts recovery | Block via resource policy, incident |
| JIT admin activation | High privilege | Strong MFA, approval, time bounds |
| CI deploy to production | Operational impact | Protected environments, audit provenance |

**Low risk never creates new permissions.** If a principal lacks `reports.export`, Deny even on a familiar device. **High risk does not automatically prove fraud**, yet justifies step-up, containment, or review.

## 29. Triaging an Alert: Verifiable Methodology

Recommended workflow:

1. **Identify finding:** event type, source, timestamp, severity.
2. **Protect evidence:** extract only needed refs/metadata; never copy secrets.
3. **Verify credential/principal:** who owns the key/token/session?
4. **Check lifecycle:** Joiner/Mover/Leaver, owner, and workload state?
5. **Inspect permissions:** scopes, roles, resources, SoD.
6. **Verify actual actions:** attempted, Permit/Deny, or committed?
7. **Correlate independent sources:** IdP, API, CI, vault, device, PAM.
8. **Evaluate confidence, coverage, and blast radius**.
9. **Select risk-based containment**, avoiding unfounded production disruption.
10. **Verify targets post-handling** and document conclusions.

### 29.1. Critical Questions

- Was the credential merely exposed, or is there proof of use?
- Is it a password, PAT, refresh token, or service secret?
- Are there derived sessions/access tokens?
- Who can legitimately read/control the secret?
- Do alternate keys/grants/roles share the same principal?
- Was sensitive data/transactions accessed?
- Is there a matching incident/change ticket?
- Are log sources complete and time-synced?
- Is the account a Leaver or retired workload?
- Across how many regions/consumers does the credential exist?

### 29.2. Conclusions to Avoid

- "New IP = hacker."
- "MFA success = no compromise."
- "Password reset = all sessions revoked."
- "Key created by An = An used the key."
- "No misuse observed = no misuse occurred."
- "SCIM 202 Accepted = revocation complete."
- "Session ended = all roles ended."
- "Rotation finished = old key Denied."
- "Valid token signature = allowed on every resource."

## 30. Containment, Eradication, and Recovery Differ

| Step | Purpose | Example |
|---|---|---|
| **Containment** | Stop ongoing impact | Disable key, revoke session, block action |
| **Credential remediation** | Replace suspect proofs | Reset/rotate, re-enroll factors |
| **Authorization remediation** | Remove improper rights | Strip direct grants, narrow scopes |
| **Root-cause remediation** | Close leak/policy flaw | Fix CI logging, trust conditions |
| **Recovery** | Restore valid workloads/users | New vault key, verified login |
| **Verification** | Prove old paths are blocked | Readback and safe negative tests |
| **Post-incident review** | Prevent recurrence | Update detectors, runbooks, ownership |

### 30.1. Revoking a Credential Is Not Deleting the Identity

A service principal may still be needed for production batches; you can revoke/rotate **one exposed key** without deleting the whole workload. Conversely, if a principal is compromised and can mint keys, inspect all linked credentials and grants.

### 30.2. Password Reset Is Not a "Fix-All"

Resetting a password blocks the old password credential, yet:
- App cookies may persist.
- OAuth refresh tokens follow separate policies.
- API keys/PATs remain active.
- SSH keys and cloud secrets are independent.
- Attacker-enrolled MFA factors may remain.

Recovery must follow **credential inventories and session lineage**, never resetting a password and closing the incident.

## 31. Revocation and Effective Access Verification

Blocking steps:

1. Identify principal, credential, token family/session, grants, and resources.
2. Block/revoke at the right **authority**.
3. Rotate/re-enroll if trust in the credential is lost.
4. Update/invalidate gateway caches or policies where capable.
5. Revoke target-specific sessions/tokens per provider semantics.
6. Check alternate credentials and role paths.
7. Read back status on mandatory targets.
8. Run safe negative authorization tests on critical actions.
9. Retain `PARTIAL/UNKNOWN` if any target cannot be checked.
10. Audit timestamps, owner, and evidence.

### 31.1. Four States Not to Conflate

| Status | What Can Be Stated |
|---|---|
| `REVOKE_REQUESTED` | Request was sent |
| `REVOKE_ACCEPTED` | Target received the request |
| `REVOKE_APPLIED` | Target reported state changed |
| `VERIFIED_EFFECTIVE_DENIAL` | Mandatory access paths verified Denied |
| `PARTIAL_OR_UNKNOWN` | Missing data or alternate paths remain |

### 31.2. Never Test Destructively

Never use suspected keys to delete production accounts or data. Use policy simulators/dry-runs, readback, or approved test resources. If live negative tests are needed, use safe, tightly scoped actions with clear logs.

### 31.3. Multi-Region and Eventual Consistency

A provider may report revocation in its control plane while a regional gateway holds cached validity for minutes. Define **revocation propagation SLAs** and verification scopes rather than closing when only one region returns Deny.

## 32. Rotation: Avoid Opening New Leaks While Replacing Credentials

Rotation may allow an **overlap window** between old and new keys to migrate consumers, yet exposed credentials prioritize containment.

A controlled rotation:
1. Inventory all consumers/dependencies.
2. Approve replacement scope.
3. Generate new independent credential and store in vault.
4. Migrate consumers over trusted channels.
5. Test valid actions and out-of-scope Denies.
6. Revoke old credential per deadline/risk.
7. Verify old credential is no longer used.
8. Record evidence and next rotation schedule.

### 32.1. Never Reuse Exposed Secrets

Never change a key ID while keeping the raw secret, nor send new keys over compromised tickets/chats. Distribution channels must be secure with restricted secret-read permissions.

### 32.2. Never Leave Overlap Open Indefinitely

If a new key is active yet the old key remains ACTIVE weeks later, credential inventory must emit a finding. Rare jobs need owner verification rather than using missing telemetry to keep old keys forever.

## 33. SoD and Initiators in Credential Abuse

Valid machine credential logins can obscure human actors:

```text
Human Binh
  -> Web UI requests payment creation
  -> Payment API uses service principal
  -> Bot executes payment.approve/execute
```

If business policy forbids Binh from self-approving his own transactions, the backend must enforce based on **human initiator and object state**, not just the service token.

| Check | Source |
|---|---|
| Transaction creator | Business transaction log |
| Verified approver | Approval workflow |
| Executing service principal | App/service audit |
| Permission combination | RBAC/ABAC/PBAC + SoD |
| Credential used | Token/session/key ref |
| Outcome | PEP decision + business commit |

**Using two differently named accounts does not create separation of duties.**

## 34. Scenario 1 — Credential Stuffing and Anomalous Login Success

A SaaS app sees thousands of login failures across many accounts in 20 minutes; one account later logs in successfully from an unseen device.

### Analysis

- Could be credential stuffing or an integration bug.
- Cross-check login success with MFA, device, and user activity.
- Source IP alone cannot assign attribution.
- Inspect sensitive post-login API access.
- Look for related failures across managed tenants.

### Response

1. Assess confidence/coverage of login events.
2. Apply rate controls and challenges per policy.
3. Verify account owner via trusted channel if takeover is suspected.
4. Block sessions and reset/rotate credentials if needed.
5. Check API actions, token families, and damage.
6. Verify unauthorized access stopped.
7. Tune detectors without causing mass lockouts.

**Lesson:** Campaigns can be distributed; correlate by account breadth, behavior, and sessions.

## 35. Scenario 2 — MFA Fatigue Followed by Data Access

An account sees multiple rejected push prompts, followed by an approval and a new session calling an export endpoint.

### Signals to Join

| Source | Evidence |
|---|---|
| MFA | Challenge attempts and outcomes |
| IdP | Session created, method/assurance |
| Device | Managed/EDR context, freshness |
| API | Export action, tenant, result |
| HR/IGA | User role, scope |
| User report | Did user initiate authentication? |

### Handling

If verified the session was unapproved by the user:
- Contain session and derived tokens.
- Inspect/re-enroll authenticators if compromised.
- Reset credentials appropriately.
- Investigate Permitted/committed actions.
- Restore valid access via strong methods.
- Harden policies against push fatigue and recovery abuse.

**Lesson:** An MFA approval is an event, not proof an identity cannot be impersonated.

## 36. Scenario 3 — API Key Appears in CI Logs

Workload `invoice-export-prod` uses an API key to write reports; the key accidentally prints in a widely readable build log.

| Evidence | Status |
|---|---|
| Secret scanner | Exposure confirmed |
| Key registry | Key ACTIVE |
| Owner/purpose | Finance Data Platform, `reports.write` |
| CI access | Log shared broadly |
| API usage | Insufficient logs to confirm who used it |
| Credential scope | org-17 only, non-admin |

**Proper response:** risk-based revocation/rotation, migrate consumer to vault, verify old key returns Deny, investigate API activity, fix CI logger and access policies. Never merely delete log lines or wait for confirmed misuse.

**Lesson:** Distinguish **exposure** from **confirmed abuse**, without delaying credential protection.

## 37. Scenario 4 — Leaver Yet Refresh Token Still Works

An's Leaver takes effect at 18:00; IdP disabled the account. At 18:10, a SaaS API logs a successful action bound to a previously issued token.

Evidence chain:
1. HR effectiveAt.
2. IdP disable appliedAt.
3. Token/session issuance time.
4. SaaS/resource server validation mode.
5. Action and resource scope.
6. Token revocation/expiry policy.
7. Business result.
8. Source completeness.

Do not conclude from this alone that An personally ran the action: the session could be hijacked or a script could be using a living token. Investigate actor/consumer and contain appropriately.

**Lesson:** JML completeness must measure **effective access at targets**, not just IdP status.

## 38. Scenario 5 — Mover and Old PAT Continues Exercising Privileges

Binh Moves from DevOps to Audit; cloud admin roles are removed in IdP yet a PAT Binh created remains active in a SaaS tool with pipeline-config rights.

Analysis:
- PATs can bind SaaS-specific permissions.
- Mover workflows do not automatically revoke all PATs.
- Automation may rely on personal PATs.
- SaaS accounts may retain direct grants outside IdP roles.

Handling:
- Identify PAT owner, consumers, and scope.
- Migrate automation to a service identity.
- Revoke unneeded PATs/rights.
- Assign proper ownership.
- Check API usage post-revocation.
- Run SoD and access reviews on remaining rights.

**Lesson:** Post-Mover residual access can travel via **credentials outside the SSO system**.

## 39. Scenario 6 — OAuth App Consent Grants Unusual Broad Access

A new app holds application permissions to bulk-read production tenant data. Admin consent occurred outside a change window.

Verify:
- App publisher/owner.
- Client/service principal ID.
- Consent actor and approval source.
- Exact scopes/roles.
- Newly created client credentials.
- Token issuance and resource API usage.
- Business purpose and owner.
- Whether data reads/exports happened or only the grant.

If out of policy, revoke consent/grants, credentials/tokens per capability, protect data, and open an incident if misuse indicators exist.

**Lesson:** Credential abuse can start from **improper grants/trusts**, not only passwords.

## 40. Scenario 7 — CI/CD Workload Federation Used in Wrong Context

A production service principal obtains short-lived tokens via OIDC from CI. A token exchange is logged for a repository/branch outside the protected production environment.

Analysis:
- Valid issuer alone is insufficient.
- Subject/repository/branch/environment claims must satisfy trust policy.
- Audience matches resource.
- Job approval and artifact provenance.
- Actual cloud role permissions.
- Whether the token was used to deploy/edit IAM.

Response: tighten trust boundaries, revoke sessions where applicable, protect CI environments, review grant scopes, and inspect target logs.

**Lesson:** Non-human identities lack interactive MFA; abuse signals must rely on **workload provenance, trust, and API actions**.

## 41. Scenario 8 — Session Differs Across Devices Yet via Corporate VPN

One session appears simultaneously from two IP addresses. The detector flags "session stolen."

Investigation reveals:
- User switched between Wi-Fi and mobile VPN.
- Device/session binding did not change.
- No out-of-purpose activity occurred.
- IdP/SaaS logs show no independent misuse events.
- A new corporate egress policy was just deployed.

Do not hold a confirmed compromise label. Mark `BENIGN_WITH_EVIDENCE` and update network baselines/thresholds, while keeping stronger signals like confirmed token reuse active.

**Lesson:** Geo/IP is **context**, never an absolute witness.

## 42. Scenario 9 — API Key Revoked Yet Another Region Still Permits

Provider runs a multi-region API gateway. IAM reports the key REVOKED yet region B keeps accepting the key for several minutes.

Steps:
1. Record `REVOKE_APPLIED_AT_CONTROL_PLANE`.
2. Inspect gateway invalidation/caching semantics.
3. Identify critical resources/regions.
4. Run safe negative tests.
5. Watch for `POST_REVOKE_KEY_USE` events.
6. Mark `VERIFIED_EFFECTIVE_DENIAL` only when criteria are met.
7. If still Permitted, keep `PARTIAL` and escalate.

**Lesson:** "Key revoked" does not guarantee every **authentication and authorization path** blocks immediately.

## 43. Scenario 10 — Bot Approves on Behalf of a Human

Binh has permission to create payment requests. A bot holds an app-only token `payments.approve`. The app lets Binh trigger the bot to approve transactions he created himself.

This is not a login bug. The bot's credential is valid, yet **the workflow lacks maker-checker**.

Controls:
- Business objects must record real creator and approver.
- Approvals cannot derive from caller-controlled headers.
- Service principals execute only when approvals are verified.
- Separate service permissions and policies.
- Audit human initiator → bot executor → transaction.
- Block self-approval at the PEP.

**Lesson:** Credential monitoring must tie into **business authorization**, not token validation alone.

## 44. Scenario 11 — Recovery Channel Hijacked, New Factor Enrolled

An account shows a password reset, new MFA factor enrollment, and privileged access request in quick succession.

The system should:
- Inspect reset origin and verification method.
- Cross-check approver and identity proofing.
- Check device/session associations.
- Temporarily restrict privileged rights per policy.
- Require out-of-band verification if needed.
- Revoke suspicious sessions and factors once confirmed.
- Inspect fallout like role grants/API usage.
- Restore valid factors and audit.

**Lesson:** Recovery/factor management is as sensitive as primary login; do not monitor only wrong password counts.

## 45. Scenario 12 — Shared Production Secret Without Owner

One database secret is used by three jobs across two teams. One job retired, one owning team Leaver'd, the secret stays ACTIVE, and the DB user has schema-wide write rights.

Steps:
- Inventory all consumers and dependencies.
- Verify active owners.
- Split workload identities/credentials where appropriate.
- Narrow DB permissions.
- Rotate the secret via vault with testing.
- Revoke the old credential and read back.
- Do not delete the DB user immediately if production jobs still need it.
- Record remediation and review cadence.

**Lesson:** Credential abuse includes **using credentials outside purpose and ownership** even without external attackers.

## 46. Pseudocode: Multi-Source Credential Abuse Detection

```text
detectCredentialAbuse(identityOrWorkload, evaluationWindow):
    lifecycle = readTrustedLifecycleState(identityOrWorkload)
    credentials = readCredentialInventory(identityOrWorkload)
    authEvents = readIdpAndAuthEvents(evaluationWindow)
    resourceEvents = readTargetPepAndBusinessEvents(evaluationWindow)
    coverage = assessMandatorySourceCoverage(evaluationWindow)

    if coverage.incomplete:
        createFinding("CREDENTIAL_VISIBILITY_GAP", coverage)

    for credential in credentials:
        purpose = approvedPurposeFor(credential.principal)
        usage = correlateUsageByTrustedCredentialRef(
            credential, authEvents, resourceEvents
        )

        if credential.confirmedExposed:
            createFinding("CREDENTIAL_EXPOSURE",
                          credential.metadataOnly, purpose)
            triggerRiskBasedContainment(credential)

        if lifecycle.isLeaverEffective
           and credential.isPersonal
           and usage.after(lifecycle.effectiveAt):
            createFinding("POST_LEAVER_CREDENTIAL_USE",
                          usage.evidenceRefs)

        if credential.status == REVOKED
           and usage.hasConfirmedPermitAfter(credential.revokedAt):
            createFinding("POST_REVOKE_EFFECTIVE_ACCESS",
                          usage.evidenceRefs)

        if usage.outsideApprovedWorkloadOrResource(purpose):
            createFinding("CREDENTIAL_USE_OUTSIDE_PURPOSE",
                          usage.evidenceRefs)

        if usage.hasTrustedReplayOrRotationMisuseSignal():
            createFinding("POSSIBLE_TOKEN_OR_SESSION_REPLAY",
                          usage.evidenceRefs)

    for event in resourceEvents:
        if violatesCurrentAuthorizationOrSoD(event):
            enforceDenyOrIncidentPolicy(event)

    attachCoverageConfidenceSeverityAndOwner()
```

**Illustrative pseudocode**, not production code. Handle concurrency, late events, duplicate logs, expired tokens, source trust, and separate `REVOKE_REQUESTED` from effective denial. Auto-containment needs guardrails against DoS or halting core workloads without recovery plans.

## 47. Pseudocode: Response and Verification

```text
respondToCredentialFinding(finding):
    validateFindingSourceAndEvidence(finding)
    context = resolveCurrentPrincipalCredentialAndGrantGraph(finding)

    if finding.requiresEmergencyContainment:
        executeApprovedBoundedContainment(context)
    else:
        routeForTriageAndOwnerApproval(context)

    affectedPaths = enumerateCredentialSessionAndTokenPaths(context)

    for path in affectedPaths:
        applyProviderSupportedRevocationOrRestriction(path)
        recordRequestAndTargetOutcome(path)

    verify = verifyEffectiveDenialOnMandatorySafePaths(affectedPaths)

    if verify.completeAndDenied:
        markFinding("VERIFIED_RESOLVED", verify.evidenceRefs)
    else:
        markFinding("PARTIAL_OR_UNKNOWN", verify.failures)
        assignOwnerAndEscalation()

    restoreAuthorizedWorkloadOrUserViaSecureRecovery()
    preserveIncidentAuditWithoutRawSecrets()
```

### 47.1. Immediate Revocation of "Everything" May Be Impossible

An API issuing offline JWTs cannot revoke immediately; rely on resource-level denies, short expiries, or available controls. Clearly describe **what is blocked, when, and verification limits**.

### 47.2. Prevent Old Callbacks from Reactivating Access

If SCIM/provisioning retries an old grant event after Leaver or an incident, check generations/versions and authoritative status. **Never let stale events override newer policy.**

## 48. Auditing and Chain of Custody

A credible finding requires:
- Event IDs and source refs.
- Trusted principal/native account IDs.
- Credential type, safe reference.
- Observed/ingested timestamps.
- Identity lifecycle effectiveAt.
- Permissions/scopes/purpose.
- Session/token linkage where feasible.
- Policy version and approval refs.
- Actions/outcomes, business results if any.
- Confidence, completeness, and source trust.
- Triage decisions, containment actions.
- Revocations/readbacks/effective tests.
- Incident owner and closure evidence.

### 48.1. Never Copy Secrets into Evidence Packages

Keep hashes/references/key IDs sufficient for reconciliation; if secret exposure needs verification, scanners/providers should emit protected evidence without spreading raw values through SIEM/case management.

### 48.2. Event Time and Chain of Custody

If logs are backfilled, preserve both `occurredAt` and `ingestedAt` along with actual sources. If clocks skew, note uncertainty; do not assign blame based on unverified time ordering.

## 49. Retention and Data Protection

Identity monitoring may store:
- Login history, IP/device metadata.
- Token IDs/fingerprints.
- HR lifecycles.
- Resource/action logs.
- Business object IDs.
- CI workload metadata.

Classify and retain per **investigation purpose, applicable requirements, sensitivity, and justified durations**. There is no universal mandatory TTL for all IAM logs. Legal/Privacy/GRC establish obligations per actual legal/contractual scope.

### 49.1. Raw Credentials Do Not Belong in Log Retention

Raw tokens or private keys must never be logged to "keep evidence longer." Finding secrets in logs is itself an **exposure incident** requiring redaction, rotation/revocation, and cleanup of copies.

### 49.2. SIEM and Archives Require Restricted Permissions

Investigators may view audits per case/scope; they should not by default hold rights to export every record or delete logs. Audit queries/exports and control evidence holds/deletions.

## 50. KPIs Evaluating Credential Abuse Monitoring Capability

| Metric | Meaning |
|---|---|
| **Authentication source coverage** | IdP/SSO/apps with telemetry |
| **Credential inventory coverage** | Share of API keys, PATs, service secrets with owners |
| **Time to detect suspected abuse** | Event to finding |
| **Time to contain exposed credential** | Exposure confirmed to blocking risky paths |
| **Time to verified effective denial** | Revoke to target evidence |
| **Post-Leaver credential usage** | Attempts and Permits post-effectiveAt |
| **Post-Mover stale credential findings** | Old PATs/sessions/rights after role change |
| **Unowned service credentials** | Keys lacking owners/purpose |
| **Shared credential reuse** | One secret used outside declared consumers |
| **MFA recovery anomaly cases** | Abnormal resets/enrollments |
| **Token replay/reuse investigation outcomes** | Outcomes of token signal triage |
| **Secrets-in-code/log findings** | Exposure detections |
| **High-risk application consent changes** | App permissions exceeding baseline |
| **Effective access after revoke** | Targets still returning Permit |
| **False positive / inconclusive rate** | Detector quality |
| **Source ingestion lag** | Delay entering the system |
| **Authorization enforcement coverage** | Critical APIs with PEPs/audits |
| **Remediation recurrence** | Past issues recurring |
| **Audit completeness** | Findings having policy, actor, action, outcome |
| **Incident recovery success** | Safe restoration of valid users/workloads |

### 50.1. Do Not Optimize by Increasing Locked Accounts

A detector locking every user after two login failures may "cut suspicious logins" while creating mass DoS. Balance **security impact, false positives, business continuity, and incident response**.

### 50.2. Separate Confirmed Metrics from Suspected Metrics

Never collapse 10,000 IP anomalies into 10,000 compromised accounts. Disclose **confirmed/suspected/inconclusive, source coverage, and methodology** without fabricating precision.

## 51. Credential Abuse Test Matrix

| Scenario | Expected Outcome |
|---|---|
| Multiple login failures on one account | Context-aware brute force/retry triage |
| Multiple accounts failing in campaign | Spraying/stuffing signal |
| Distributed attempts across many IPs | Correlation beyond per-IP rules |
| Corporate NAT sharing many users on one IP | Do not infer same actor automatically |
| User forgets password | Curb false positives, proper recovery |
| Repeated MFA push bursts | MFA fatigue signal |
| MFA approved after multiple denials | Investigate; do not auto-confirm compromise |
| Valid factor reset with ticket | Classify per approval and context |
| Unapproved new factor enrolled | Risk-based finding/containment |
| User logs in via valid passkey | Does not exempt resource authorization |
| Session appears via VPN | Evaluate device/session; do not assume hijack |
| Cookie/session remains after IdP logout | Inspect app state |
| Access token remains after account disable | Inspect target/PEP per policy |
| Refresh token reuse per provider signal | Investigate token family and concurrency |
| Access token wrong audience | Resource server Denies |
| ID token sent in place of access token | API rejects |
| OAuth client secret exposed | Revoke/rotate and check derived tokens |
| App consented unapproved permissions | Consent/app governance finding |
| Service principal gets out-of-purpose admin rights | Role/scope review |
| API key in source repository | Exposure confirmed, handle risk |
| API key in build log | Do not log raw secret, incident |
| Valid Key ID, wrong raw secret | Authentication Deny |
| Revoked key yet gateway B Permits | PARTIAL, unverified |
| New/old key overlap past deadline | Rotation finding |
| Dev key calls prod API | Deny/finding |
| Personal PAT used by CI | Ownership/credential design finding |
| Leaver uses PAT or unexpired token | Post-Leaver finding, verify |
| Service key createdBy Leaver yet valid job | Do not blame Leaver automatically |
| Mover keeps old-role session | Effective access review |
| SCIM disable sends 202 Accepted | Pending verification |
| HR Leaver event arrives after login log due to lag | Use event time/effectiveAt |
| Old callback attempts to regrant credential | Block stale regrant |
| Vault secret has multiple consumers | Dependency review |
| Secret manager read event | Insufficient alone to conclude use |
| Untrusted CI branch requests prod token | Federation policy Denies |
| Multi-region workload | Do not mechanically apply human impossible travel |
| SSH key stays on host post-Leaver | Deprovision finding |
| Certificate private key exposed | Rotation/trust revocation review |
| DB credential used from interactive host | Monitor against purpose |
| API key used from new IP | Investigation signal, does not prove actor |
| Bot creates and approves one transaction for same user | Business SoD Denies |
| Risk LOW yet lacks entitlement | Deny |
| SIEM misses one app | Coverage UNKNOWN |
| Scanner key match is dummy fixture | Validated false positive |
| Revoke request times out | Readback; do not retry blindly |
| Derived token still Permits | Do not mark revocation complete |
| Negative test requires deleting production | Never perform destructive actions |
| Ownerless alert | Escalate ownership finding |
| Auto-disable thousands of accounts during spray | Guardrail against DoS |
| Log contains raw access token | Redaction and exposure handling |
| Target audit shows Permit without business outcome | Do not claim commit |
| Incident closed despite missing source coverage | Record INCONCLUSIVE/UNKNOWN |
| Repo secret rotated yet old key stays active | Do not mark verified |
| Break-glass used in valid DR | Audit/review, not malicious by default |
| Hard Leaver DENY policy despite trusted device | Deny |
| Credential reuse event is valid retry | Correlation/context reduces false positive |
| Account holds two authenticators | Evaluate each credential independently |
| Service principal holds multiple access keys | Inventory and revoke individually |
| Credential revoked yet direct grant remains | Check alternate paths |
| Consent grant deleted yet access token persists | Inspect token/resource server |
| Identical display-name IDs across two tenants | Never merge users/principals |

**Testing must cover true/false signals, missing sources, derived credentials, JML, business impact, false-alarm suppression, and PEP enforcement of Deny.** Testing log parsers or a single login threshold alone cannot prove complete monitoring.

## 52. Implementation Checklist for IAM/SOC Teams

1. Inventoried **human, service/workload, PAT, API key, OAuth client, and SSH/DB/CI secrets**?
2. Distinguished credentials, principals, sessions, tokens, and entitlements?
3. Does every sensitive credential have an owner, purpose, scope, and lifetime?
4. Is there an authoritative HR JML source with effectiveAt?
5. Do IdP/SSO/MFA logs capture all critical event types?
6. Do API/PEP audits record actions/resources/outcomes?
7. Are **password spraying, credential stuffing, MFA fatigue, token replay, and key exposure** correlated across sources?
8. Are post-Leaver logins/sessions/tokens detected?
9. Are post-Mover tokens/PATs and direct SaaS rights checked?
10. Are service credentials used outside declared workloads/environments identified?
11. Are Leaver human owners separated from still-valid service identities?
12. Is confirmed exposure separated from confirmed misuse/ATO?
13. Does every finding have confidence, severity, evidence, owner, and coverage?
14. Are policies in place against spoofed events, headers, and source labels?
15. Are duplicate events prevented and ingest lag/clock skew handled?
16. Is API authentication distinguished from authorization and business outcomes?
17. Are SoD rules enforced for automation acting on behalf of humans?
18. Are phishing-resistant MFA/recovery controls prioritized where appropriate?
19. Are rate limits and guardrails present to stop attackers from forcing mass lockouts?
20. Are safe scripts/runbooks maintained for containment, revocation, and rotation?
21. Are consumers/dependencies inventoried before rotating service secrets?
22. Are sessions/refresh tokens and derived tokens handled per provider capabilities?
23. Is readback performed on all critical targets post-revoke?
24. Is PARTIAL/UNKNOWN marked whenever evidence is missing?
25. Are non-destructive safe negative tests implemented?
26. Are stale callbacks blocked from regranting rights post-Leaver/incident?
27. Is vault/secret manager access monitored without logging raw secrets?
28. Are app consents and cloud role/token exchanges monitored?
29. Are CI federation trust issuers/subjects/audiences/environments verified?
30. Are actions of detectors/remediation executors audited?
31. Do retention/log access controls comply with Legal/Privacy?
32. Do KPIs track coverage, false positives, time to containment, and verified denial?
33. Do post-incident reviews update sources, trusts, and permission scopes?
34. Can you answer: **"Which credential was suspected exposed/misused, who used it, what rights it held, what it did, and how thoroughly it was blocked?"**

## 53. Self-Check Questions

**Question 1.** Is credential abuse strictly password guessing?

**Answer:** No. It encompasses session/token abuse, API keys, OAuth consents/client secrets, SSH/DB credentials, MFA recovery, and service/workload identities.

**Question 2.** An API key is spotted in CI logs with no odd API requests yet. Has attacker usage been proved?

**Answer:** No. **Exposure** is confirmed, whereas misuse lacks sufficient evidence. Still, the key requires risk-based containment/rotation.

**Question 3.** Why does successful MFA not prove a user voluntarily authorized a transaction?

**Answer:** MFA may be socially engineered, sessions hijacked, or the transaction unapproved by the user. Business authorization and SoD are needed.

**Question 4.** How does password spraying differ from single-account brute force?

**Answer:** Spraying spreads across many accounts, while single-account brute force concentrates attempts on one target. Detection must analyze behavior and context, not merely failures on one IP.

**Question 5.** Does revoking an access token at the IdP guarantee the API Denies immediately?

**Answer:** Not by default. It depends on opaque/JWT format, introspection, caches, and resource-server policy. Inspect target semantics and effective authorization.

**Question 6.** A Leaver is disabled at the IdP yet a SaaS PAT still works. What is the right conclusion?

**Answer:** Offboarding has not blocked all access paths; revoke the PAT, check linked sessions/tokens, read back target state, and verify Deny.

**Question 7.** A key created by An keeps running after An's Leaver. Can we conclude An accessed systems illegally?

**Answer:** No. The key may belong to a valid workload. Distinguish creator, owner, principal, and actual consumer.

**Question 8.** Is an OAuth client secret sent to resource APIs like an access token?

**Answer:** Not in standard flows. Client secrets authenticate OAuth clients to authorization servers; access tokens call protected resources per supported flows.

**Question 9.** Why must raw tokens never be logged to SIEM?

**Answer:** Because tokens can act as bearer credentials. Logging them widens secret exposure; use safe token IDs/fingerprints/references instead.

**Question 10.** Does an unfamiliar IP prove session hijack?

**Answer:** No. VPNs/NAT/mobile networks shift IPs. Device/session lineage and independent activity are required.

**Question 11.** Does a valid access token with `reports.read` allow reading every tenant?

**Answer:** No. APIs must check resource/tenant authorization, deny policies, and scopes; valid authentication creates zero permissions beyond entitlements.

**Question 12.** When can a credential be concluded effectively revoked?

**Answer:** When evidence shows targets reject the credential on mandatory paths and derived sessions/tokens have been addressed architecturally. `REVOKE_REQUESTED` is insufficient.

**Question 13.** Why does a scanner reporting "secret found" not automatically prove compromise?

**Answer:** It could match fixtures or dummy data. Verify key/provider/owner and exposure scope, without delaying containment for high-risk real secrets.

**Question 14.** Why should service identities not use the same impossible-travel logic as humans?

**Answer:** Workloads legitimately run multi-region. Baselines should focus on CI issuers, deployments, key bindings, trusts, and resource actions.

**Question 15.** Should missing logs be marked LOW risk?

**Answer:** No. Missing telemetry is UNKNOWN/SOURCE_UNAVAILABLE; fallback policies depend on resource sensitivity and security obligations.

**Question 16.** If a payment bot has a valid token, can it self-approve transactions created by the caller?

**Answer:** Not if SoD mandates an independent approver. The bot token authenticates the workload; business policy must verify human initiator, maker, checker, and transaction.

**Question 17.** Does a password reset necessarily revoke API keys, OAuth refresh tokens, and SSH keys?

**Answer:** No. Each credential type has its own registry and semantics. Inventory paths, revoke/rotate each type, and verify.

**Question 18.** Why should a finding retain both `observedAt` and `ingestedAt`?

**Answer:** To distinguish when the event happened from when SIEM learned of it, preventing false conclusions about pre/post JML or revocation order on delayed logs.

**Question 19.** A target returns 202 Accepted for a revoke. Can the incident be closed?

**Answer:** Not yet. It may only have queued the request. Read back and verify across mandatory access paths.

**Question 20.** Credential misuse was detected without any committed action. Can it be ignored?

**Answer:** Not automatically. A Denied attempt still carries detection value, especially if the credential leaked or attackers hold other paths. Triage severity/confidence and contain appropriately.

## Conclusion

**Credential abuse in Identity monitoring is the challenge of tracking how credentials are issued, protected, used, exchanged into sessions/tokens, and ultimately revoked effectively — not merely counting failed logins.** A complete strategy unifies **IdP/SSO/MFA, OAuth/OIDC, SCIM, API gateways/PEPs, vaults, PAM, CI/CD, cloud, and application audits**, connecting **human/workload principal–credential–session–resource–action** via trustworthy IDs and evidence. Distinguish **exposure, suspected misuse, confirmed compromise, and unauthorized business outcomes**, while watching password spraying/stuffing, MFA fatigue/recovery misuse, session/token replay, API key leaks, application consents, and service identity anomalies. Across **Joiner–Mover–Leaver**, authoritative events must drive reviews of permissions, credentials, sessions, ownership, and residual access at targets; **RBAC/ABAC/SoD** remains an independent authorization boundary regardless of authentication success. Effective response requires **triage, containment, revocation/rotation, derived-token handling, target readback, and verified denial**, paired with audit protection, log secret redaction, false-positive control, and non-disruptive operations. Success is not "password reset" or "revoke sent," but **evidence that invalid access paths are blocked and root causes of abuse are controlled**.
