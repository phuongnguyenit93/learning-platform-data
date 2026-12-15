# Recovery Without Weakening Assurance

## 1. Recovery must restore control with grounded evidence

In IAM, recovery helps users regain control of an account when they lose passwords, authenticators, or required methods. It is also a path adversaries target: if login demands a security key yet any random email removes that key, adversaries will choose recovery.

"Recovery without weakening assurance" does not mean users must present the exact lost device. It means the workflow must use properly designed recovery evidence, bind the new authenticator to the right subject, and grant sessions/permissions strictly matching what was actually verified.

A system may allow initiating recovery with public information, without thereby allowing credential replacement or business access. Permission to request assistance differs from permission to control the account.

After this lesson, learners will be able to spot bypasses in recovery, design control gates from evidence to fresh sessions, and verify downstream applications use authentic authentication contexts.

Running example: a content reviewer uses a phishing-resistant passkey. When the device is lost, the system allows an approved recovery workflow. The recovery outcome may permit enrolling a replacement credential; it must not let the content-approval API accept a session weaker than originally required.

## 2. Distinguishing assurance types and access permissions

Assurance is confidence grounded in executed processes and controls. It is not a `verified=true` flag or the number of screens a user clicked through.

| Concept | Question answered |
| --- | --- |
| Identity proofing / IAL where applicable | To what degree has the identity been verified? |
| Authentication / AAL where applicable | With what assurance does the authentication event prove authenticator control? |
| Federation / FAL where applicable | How are assertion transmission and usage protected between parties? |
| Authorization | What is the subject permitted to do with a specific resource? |
| Recovery authorization | Which recovery steps does current evidence permit? |

An administrative role does not turn a single-password session into a phishing-resistant session. Conversely, a strong login does not automatically grant an administrative role. Access decisions require both authorization sources and authentication conditions per resource policy.

AAL should not be assigned simply by counting two inputs. Two codes sent to the same inbox do not become two independent factors. A multi-factor authenticator can also satisfy requirements through integrated factors rather than requiring two physical devices.

NIST places assurance-level selection within digital identity risk management. Properties such as phishing resistance or non-exportable keys must be examined per applicable requirements rather than inferred from an "MFA" label. See [NIST SP 800-63-4 — Digital Identity Risk Management](https://pages.nist.gov/800-63-4/sp800-63/dirm/).

In this lesson, names such as `PRIVILEGED_ACCESS` are illustrative internal profiles. They do not by themselves prove a system meets a specific NIST level or compliance obligation.

## 3. How can recovery break MFA design?

### 3.1. A very strong new authenticator bound to the wrong person

Suppose an adversary compromises a recovery email, uses it to remove MFA, and registers a new security key. Afterward, the adversary can produce logins with completely valid cryptographic signatures.

The problem lies not in the new key's algorithm, but in recovery allowing the wrong person to bind their key to the victim's account. Therefore, enforcing strong login after recovery is necessary yet cannot fix an identity-recovery decision that was wrong from the start.

### 3.2. Labeling stronger than actual evidence

A system setting `mfa=true` merely because a help desk closed a ticket, or keeping the `acr` of a session from before device loss, can mislead downstream applications about assurance level.

Do not turn "permitted to re-enroll" into "authenticated with the new authenticator." Both events must be recorded and evaluated separately.

### 3.3. Temporary exceptions becoming persistent access

For instance, an employee receives a 24-hour MFA exemption to recover, yet refresh tokens issued during that window live for weeks. Even after the MFA-bypass flag expires, weaker access persists via issued tokens.

Time limits on an admin screen are inadequate if sessions, tokens, or caches fail to enforce the same boundary.

### 3.4. Channels and approvers less independent than assumed

Email, SMS, password managers, and TOTP may all live on one phone. Two approvers might also rely on the same spoofed email. Multiple steps do not automatically produce multiple independent pieces of evidence.

A helpful question is: what additional control must an adversary compromise to pass each step? If every step relies on one already compromised source, re-evaluate protection across the entire chain.

## 4. Invariants to preserve across the entire recovery chain

A design can use the following invariants as an evaluation baseline:

1. All recovery evidence and decisions bind to the exact tenant, account, and purpose.
2. Authority to alter credentials is granted only after satisfying an approved recovery option for that account.
3. Recovery authority is scoped and time-limited, never automatically granting business access.
4. New authenticators are proven and bound per target profile requirements.
5. New sessions accurately reflect the method, timestamp, and authentication conditions executed.
6. Sensitive APIs still enforce permissions, authentication context, freshness, and revocation state.
7. Old credential/session states are handled properly; significant events are audited and notified.

These invariants reinforce one another. Single-use recovery tokens are still insufficient if sent to an adversary-chosen address. A strong new key is still insufficient without checking authority to register it.

## 5. Designing recovery evidence options

### 5.1. Choose based on account context

Know which authenticators the account has, whether reliable identity proofing data exists, what resource requirements apply, and which methods the user still controls. Do not apply a single generic email link to every account from students to system administrators.

NIST SP 800-63B-4 describes context-dependent recovery options. For accounts with maximum AAL2 authentication, choices include two recovery codes from different methods, one recovery code combined with a bound single-factor authenticator, or repeating identity verification when appropriate proofing exists. See [NIST — Recovery Requirements by IAL/AAL](https://pages.nist.gov/800-63-4/sp800-63b/events/).

This is a standard-scoped requirement, not a statement that "any two OTPs suffice." Methods, issuance, attempt limits, and related conditions must all be met in implementation.

### 5.2. Separate replacing authenticators while still able to authenticate from account recovery

Someone holding a sufficiently strong backup authenticator can authenticate per policy and add a new device. That differs from someone who has lost all required authentication capability.

If only an old session remains, verify whether it satisfies conditions to bind a new credential or requires re-authentication. A cookie's existence does not prove the current actor still controls an authenticator.

### 5.3. Do not inflate the value of weak evidence

| Evidence or signal | What must not be automatically inferred |
| --- | --- |
| Entering correct email/username | Requester is the account owner |
| Clicking an email link | All recovery and MFA requirements are satisfied |
| Answering public info | Identity has been strongly verified |
| Familiar IP or device | Authenticator remains under user control |
| Manager approval over chat | Technical evidence can be skipped entirely |
| Waiting out a delay period | Authentication evidence automatically grew stronger |

IP, devices, approvals, and waiting periods can be useful supplementary controls. They do not replace mandatory evidence selected by policy.

### 5.4. Fallbacks belong to the same problem

A strictly verified primary flow still fails if a "I no longer have email access" button removes MFA after a few profile questions. Inventory every fallback, including help desk, admin tools, internal APIs, and emergency access.

When no accepted evidence path remains, do not invent a weaker path on the spot. Guide users through official support paths and acknowledge the recovery boundaries of the existing design.

## 6. Four control gates from recovery to business access

```mermaid
flowchart LR
    A[Recovery evidence] --> B[Gate 1: approve recovery authority]
    B --> C[Narrow-scoped temporary grant]
    C --> D[Gate 2: bind new authenticator]
    D --> E[Valid new credential]
    E --> F[Gate 3: fresh authentication per profile]
    F --> G[Session with actual auth context]
    G --> H[Gate 4: check at resource]
    H --> I[Permitted business action]
```

### Gate 1: Recovery authority

Verify evidence source, expiration, single use, account, and tenant. If multiple pieces of evidence must combine, they must belong to the same transaction and satisfy combination rules; never stitch together results from two different people or accounts.

The outcome is authority to execute defined recovery operations, not a login session with full permissions.

### Gate 2: Binding the authenticator

Verify the new credential per its mechanism. For example, a WebAuthn registration requires full checks per library and policy; a new TOTP configuration must prove setup and protect the seed.

The chosen authenticator must match the target profile. If resources demand phishing resistance, attaching an OTP-only factor cannot fulfill that property.

### Gate 3: Fresh authentication event

After finishing recovery and binding, execute required authentication to create a new session. Never copy an "MFA satisfied" status from a pre-incident session or account state.

If registration and authentication are combined in a supported ceremony, the system must still prove each corresponding requirement was met. Never assume every successful registration doubles as a successful login.

### Gate 4: Decision at the resource

APIs check subject, tenant, RBAC/ABAC permissions, target resource, authentication context, freshness, and required state. Never trust that "IdP just issued a token" means every business profile is satisfied.

Resources can require step-up if the session is too weak or too old. Returning from a recovery page is no default exemption from this rule.

## 7. Recovery grants must never become all-purpose access tokens

### 7.1. State lives on the server

A temporary grant record may hold:

```json
{
  "grantId": "rg-internal-id",
  "tenantId": "tenant-7",
  "subjectId": "u-104",
  "purpose": "ACCOUNT_RECOVERY_BINDING",
  "allowedOperations": ["ENROLL_REPLACEMENT_AUTHENTICATOR"],
  "targetProfile": "PRIVILEGED_ACCESS",
  "policyVersion": "recovery-policy-v3",
  "expectedSecurityVersion": 18,
  "expectedRecoveryContactVersion": 4,
  "evidenceReferences": ["ev-internal-1", "ev-internal-2"],
  "state": "APPROVED",
  "expiresAt": "<server-assigned-expiration>",
  "consumedAt": null
}
```

These values are created and checked by the server from verified evidence. A client submitting the same JSON is not treated as authorized. Record IDs are not bearer secrets and do not replace object access checks.

If a token or cookie is used to continue recovery, it must be accepted only at purpose-matched endpoints. Business APIs must reject recovery tokens even if validly signed. Enforce this boundary in the backend, not merely by hiding UI menus.

### 7.2. Disallow shifting targets mid-recovery

A grant approved for account A must not be used to add a factor for B. Requests must not alter tenant, change evidence-receiving addresses, extend expiration, or downgrade `targetProfile` to a weaker profile.

When sensitive changes affect account, credentials, or recovery settings, re-check grant version and validity. If policy changed or the account just gained new privileges, do not apply stale decisions while ignoring active requirements.

Policy snapshots aid decision investigation, not waiving mandatory active security changes. Systems need clear rules on continuing, re-evaluating, or cancelling open recoveries when policy changes.

### 7.3. Atomic consumption

Final checks and sensitive updates need an appropriate transactional boundary:

```text
BEGIN
    Read and lock account state and recovery grant in a consistent order.
    Verify caller authority for grant, account, and tenant.
    Verify status, current expiration, and ongoing evidence validity.
    Verify security version and active policy requirements.
    Verify pending credential belongs to the exact transaction and is verified.
    Activate new credential matching approved profile.
    Revoke old credentials or enforce related handling decisions.
    Update security version and session revocation state per policy.
    Consume grant and write completion event to outbox.
COMMIT
```

If the first request consumed the grant, a second request must not reuse it to add another authenticator. If the transaction rolls back, never return success or leave the new credential active independently of grant state.

Off-database tasks such as sending notifications or propagating revocation events must run separately with retries and deduplication. A mail delivery failure must not make an already used grant reusable.

## 8. Keeping authentication context truthful in SSO/OIDC

### 8.1. Claims describe outcomes; they do not manufacture them

OpenID Connect provides claims and parameters to represent authentication context:

| Component | Meaning to understand |
| --- | --- |
| `acr` | Reference to the satisfied authentication context class |
| `amr` | Reported authentication methods |
| `auth_time` | Timestamp when the user authenticated |
| `iat` | Timestamp when the token was issued, distinct from authentication time |
| `max_age` | Requested age limit for the authentication event |
| `acr_values` | Requested context classes in preference order |

Claim definitions reside in [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html#IDToken). `acr` values require semantic agreement between issuer and receiver; never compare them as a numeric scale or treat every string containing "mfa" as equivalent.

`acr_values` is a preference request, not proof that the desired context was achieved. Relying parties must inspect actual outcomes per supported mechanisms. A newly refreshed token also does not turn `auth_time` into the current timestamp.

Incorrect example:

```text
Help desk approves recovery
→ sets session.mfa = true
→ issues token with phishing-resistant profile
→ API permits privilege changes
```

In this sequence, no authentication event proved the issued profile. A valid signature proves only that the issuer signed the data, not that false claim contents became true.

### 8.2. Relying parties and resource servers have distinct roles

The relying party verifies the ID Token per OIDC and creates or updates the application session under policy. ID Tokens must not be used in place of access tokens to call APIs merely because they contain attractive claims.

Resource servers verify access tokens per supported profile. If tokens are opaque or lack needed context, use a designed state-lookup mechanism or contract; never infer `acr` from the subject's role or email.

An old application session may also hold pre-incident context. Define when sessions must be revoked or require re-authentication post-recovery instead of continuing to use stale cached data.

### 8.3. Step-up when evidence or freshness is insufficient

Resource servers can require stronger or fresher authentication per deployed protocol. RFC 9470 describes an OAuth challenge using `insufficient_user_authentication`, with `acr_values` and/or `max_age`. Illustrative example:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="insufficient_user_authentication",
  acr_values="urn:example:authn:phishing-resistant",
  max_age="300"
```

The URI `urn:example:authn:phishing-resistant` and 300-second mark are example values in a system contract. Not every authorization server understands this same URI. See [RFC 9470 — OAuth 2.0 Step Up Authentication Challenge Protocol](https://www.rfc-editor.org/rfc/rfc9470.html).

The client returns to the appropriate authentication flow; the resource server still checks the new token against requirements. Never handle challenges by flipping a frontend field or replaying tokens carrying stronger labels.

## 9. Access policy must preserve resource requirements

An illustrative internal policy for an administrative operation may require:

```yaml
action: change-privileged-role
requiredPermission: identity.role.update
requiredAuthenticationProperties:
  - multifactor
  - phishing-resistant
maxAuthenticationAgeSeconds: 300
allowRecoveryOnlyContext: false
requireCurrentSecurityVersion: true
```

This is an example descriptive schema, not standard configuration loadable directly into a framework. Properties must be derived from trustworthy verification outcomes, never from client-declared inputs.

An evaluation sequence may be:

```text
1. Verify API credential/token and exact audience.
2. Check subject, tenant, and current security state.
3. Deny if context is recovery-only.
4. Check action and resource permissions via RBAC/ABAC.
5. Check required authentication properties.
6. Check age of authentication event, not merely token age.
7. If needed, require step-up; allow only after compliant outcome.
```

Recovery does not alter `requiredPermission` or drop phishing-resistance requirements. If an organization intentionally permits a restricted mode during recovery, that scope must be explicitly designed and enforced on corresponding APIs.

A restriction such as "recovery email not changed within review period" can be a supplementary control. Waiting out a timeout does not create a new MFA event or elevate a temporary grant into administrative authority.

If verification data or state systems are unavailable, never assume assurance conditions were met. Return a temporary unavailable status for sensitive operations while maintaining official operational paths to resolve outages.

## 10. Old sessions, old credentials, and post-recovery gaps

### Old credentials

Recovery may replace passwords, TOTP, or specific WebAuthn credentials. Revocation scope must target the exact affected items. Never delete only a device name in the UI while leaving old secrets/credential records accepted.

With exposed TOTP seeds, copies of the old seed still produce codes. With synced credentials, revoking one credential may affect all of its copies. Design must understand the credential model rather than relying solely on device labels.

### Sessions and tokens

Revoking an authenticator does not automatically invalidate issued session cookies or access tokens. Define policies for existing sessions, refresh tokens, and access tokens, alongside enforcement mechanisms and propagation latency.

If using security version/epoch, session checkers must actually compare it. Verifying only JWT signatures while ignoring state means incrementing a database version does not immediately revoke issued tokens.

### Support exceptions

If emergency authority exists, it needs explicit purpose, approver, expiration, API scope, and revocability. Never maintain an expiring-never `bypassMfa` flag or issue long-lived refresh tokens outside approved constraints.

Account owner privileges are never a reason to weaken checks. The broader an account's permissions, the greater the impact of mis-binding a new authenticator.

## 11. Auditing, notifications, and support accountability

Audits must enable tracing the chain: who requested, which evidence was verified, which policy applied, who approved, which credential was bound, and which sessions were issued afterward.

Example internal event:

```text
event_type=RECOVERY_BINDING_AUTHORIZED
tenant_id=tenant-7
subject_id=u-104
recovery_case_id=rc-internal-id
evidence_refs=ev-internal-1,ev-internal-2
policy_version=recovery-policy-v3
allowed_operation=ENROLL_REPLACEMENT_AUTHENTICATOR
result=APPROVED
```

This event does not assert a phishing-resistant login occurred. When a fresh authentication event occurs, record its actual method, context, and timestamp per logging policy.

Never put passwords, seeds, recovery codes, private keys, or bearer tokens into audits. Identity verification documents need dedicated storage and access controls, never dumped casually into logs or shared chat channels.

Staff with support intake permissions do not implicitly get to approve all recoveries or grant roles. For sensitive accounts, evidence verifiers can be separated from final approvers per chosen workflow. Two approval signatures still require quality underlying evidence.

Notifications via trusted channels help account owners detect unauthorized changes. Notification is a detective and reactive control, not a substitute for verifying before granting authority. If email delivery fails, track and handle it rather than silently assuming everything went fine.

OWASP recommends treating MFA factor changes as high-risk actions, avoiding blind trust in open sessions, and applying appropriate checks/notifications. See [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html).

## 12. Example: recovering an account with content-approval permissions

Minh holds content-approval permissions and signs in using an authenticator meeting the internal phishing-resistant profile. Minh loses the primary device, yet still holds recovery evidence satisfying the approved plan for the account.

A boundary-preserving flow can be:

1. Intake request and verify evidence, tenant, subject, and account conditions.
2. Handle suspected compromised credentials/sessions per incident decision.
3. Issue a grant permitting only enrollment of a profile-compliant replacement authenticator.
4. Verify and activate the new credential, consume the grant, write audit/notification.
5. Require fresh authentication to establish a session with real context.
6. When Minh approves content, the API checks current role and action authentication/freshness conditions.

If Minh can enroll only TOTP while the operation requires phishing resistance, the system does not alter the profile to let it pass. It can continue the compliant setup path or permit only a pre-designed restricted scope, per policy.

If Minh's content-approval permission was revoked during recovery, completing recovery does not restore that permission. Credential recovery and authorization lifecycle are related yet distinct responsibilities.

If an adversary has Minh's email yet lacks mandatory recovery evidence, they are not permitted to register their key. Blocking at the evidence gate is just as critical as verifying the new key's signature.

## 13. Spotting silent assurance downgrades

| Symptom | Issue to resolve |
| --- | --- |
| Password reset deletes all MFA | Recovery becomes a factor bypass |
| Requester-entered new email used for verification | Subject picks their own ownership-proof channel |
| Help desk sets `mfa=true` after closing ticket | Claim/context is not backed by an authentication event |
| New TOTP treated as phishing-resistant method | Credential properties mismatch profile requirements |
| Recovery grant can call admin APIs | Temporary authority exceeds purpose |
| Newly refreshed token treated as fresh auth | Confuses token issuance time with authentication time |
| Client sending `acr_values` always passes API | Confuses request preference with verified outcome |
| Bypass flag expired yet refresh token still works | Exception persists past expiration via token |
| Completed recovery restores revoked roles | Mixes credential management with business permissions |
| Only primary key protected; fallback much weaker | Adversary takes the easiest support path |

Analyze a system with passkey login where recovery uses an email link and immediately issues an access token carrying the old session's `acr`. Identify the missing control gates, how temporary authority should be scoped, when a fresh authentication event is needed, and what the API must check before permitting privilege changes.
