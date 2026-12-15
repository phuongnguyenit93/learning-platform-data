# Vendor MFA: Multi-factor authentication for privileged vendor access

## 1. Which decisions does Vendor MFA protect?

**Vendor MFA** is multi-factor authentication applied to vendor personnel before they obtain or use access to enterprise systems. In Privileged Access Management (PAM), the goal is not merely adding a code-entry screen. The system must bind a specific person, a sufficiently strong authentication method, a work request, and a bounded privileged session together.

For example, a vendor engineer needs to troubleshoot an error on a production database server. A successful login to the vendor's support portal does not automatically prove that the engineer:

- Belongs to the contracted organization and remains authorized to support.
- Used an MFA method meeting enterprise policy.
- Is approved to access the exact server at the exact time.
- Currently retains control over the active session.
- Is authorized to perform high-risk operations on the target system.

MFA partially answers **"who is authenticating and how strong is the authentication evidence?"**. Approvals, least privilege, JIT/JEA, device controls, and session monitoring answer the other questions. A single MFA outcome cannot substitute for all those decisions.

After this lesson, learners should be able to design an MFA gateway for external personnel, distinguish points requiring re-authentication, evaluate trust levels of federated logins, and build recovery paths that do not become control bypasses.

## 2. Why does vendor access need a separate policy?

Internal employees and vendor engineers may both use SSH or RDP, yet enterprises usually have different levels of control over their identities and devices.

| Characteristic | Risk to privileged access | Design implication |
|---|---|---|
| Identity managed by another organization | Staff who resigned or switched projects remain in support groups | Require internal sponsor, expiration date, and independent revocation |
| Device managed by the vendor | Valid sessions may originate from non-compliant devices | Enforce device checks and session constraints beyond MFA |
| Infrequent support | Dormant privileges are easily forgotten | Grant access per request with short duration |
| Multiple engineers under one contract | Shared accounts eliminate accountability | Provide individual identities at the PAM portal |
| Multi-IdP federation | Parties use different definitions of "MFA succeeded" | Agree upon and verify exact authentication semantics |
| Incident resolution pressure | Help desk may face pressure to reset MFA or open direct paths | Recovery and emergency workflows must have accountable owners |

A leaked password is harder to exploit with appropriate MFA in place. However, attackers can still steal session cookies, compromise logged-in devices, abuse reset workflows, or request excessive scope. Vendor MFA design must address the entire access lifecycle, not just password entry.

## 3. Distinguishing authentication factors and MFA methods

### 3.1. Two steps are not necessarily two factors

Authentication factors are generally distinguished by nature:

- **Something the user knows:** a password or memorized secret.
- **Something the user has:** a device or key capable of proving control over a private key.
- **Something the user is:** biometrics used within an appropriate authentication mechanism.

A password plus a security question still belong to the same knowledge category. Two passwords do not automatically become MFA. IP address, location, and device posture are useful risk signals, but they are not inherently human authentication factors.

A single authenticator can combine multiple factors. For instance, a security key requiring a PIN or biometric to authorize use of a private key can deliver multi-factor authentication if the mechanism and configuration actually enforce it. A user merely tapping a button for presence check does not mean user verification via PIN or biometric occurred.

### 3.2. Selecting methods by risk and technical properties

| Method | Protective value | Limitations to recognize |
|---|---|---|
| Password with TOTP | Reduces risk from stolen password alone | Codes can be entered into phishing sites and relayed while valid |
| Password with push notification | Convenient for users | Vulnerable to fatigue bombing or tricking users into approving |
| Push with number matching and context | Helps reduce accidental approvals | Should not be assumed to match phishing resistance of verifier-bound authentication |
| Security key / passkey via WebAuthn | Binds authentication to the relying party; suitable for phishing resistance when deployed properly | Requires control over enrollment, user verification, recovery, and key storage/sync policies |
| SMS or voice call codes | May assist limited scenarios | Depends on carrier, SIM swaps, and telecom infrastructure; unsuitable as default for highly sensitive privileges |
| Device certificate or mTLS | Proves key control by device or software | Alone does not prove the human operator completed MFA |

For production administrative access, enterprises may prioritize phishing-resistant MFA requiring user verification. Specify exact properties to achieve rather than simply writing "enable MFA".

"Passkey" also does not inherently mean hardware-bound non-exportable keys. Keys may be device-bound or synced depending on type and ecosystem. If an access scope requires managed hardware-backed keys, policy must state that requirement and identify verifiable evidence. Do not infer hardware properties solely from the method name.

### 3.3. Understanding protective limits correctly

Phishing-resistant MFA protects the authentication ceremony against fake pages or wrong relying parties. It does not stop actions once a session is created. If a device is remotely controlled or a session token is stolen, an attacker can exploit an authenticated session.

Therefore, MFA must be paired with session limits, connection path controls, revocation, monitoring, and least-privilege constraints. For particularly sensitive operations, consider re-authentication and authorization checks at action time.

## 4. Placing MFA at the right gateway in PAM architecture

A common architecture consists of the engineer's individual identity, a trusted IdP, an external access portal, an approval/JIT engine, a PAM broker, and the target system.

```mermaid
sequenceDiagram
    participant V as Vendor Engineer
    participant I as Trusted IdP
    participant G as PAM Access Portal
    participant A as Approval & Policy
    participant B as PAM Broker
    participant T as Target System
    V->>G: Request support for a resource
    G->>I: Request authentication at required level
    I->>V: Perform MFA
    I-->>G: Verified authentication result
    G->>A: Identity, auth freshness, resource, ticket
    A-->>G: Bounded allow or deny
    G->>B: Launch session bound to decision
    B->>T: Connect using issued identity/credential
    B-->>G: Session status and evidence
```

The diagram shows logical roles; a product may combine several roles within one service. What matters is not dropping policy enforcement points when consolidating components.

### 4.1. Authentication at the PAM portal

The PAM portal identifies which engineer is requesting access. Use separate identities per individual, tied to the exact vendor, internal sponsor, and contract scope. MFA only supports accountability when authentication results trace back to an approved person.

Do not allow multiple engineers to use a single "vendor-support" identity while sharing an OTP device. Even with two factors, the organization still cannot identify who is accountable for each session.

### 4.2. Launching privileged sessions

After login, PAM must check the resource, role, permitted schedule, request status, and authentication conditions. Having MFA at the portal does not mean every subsequent SSH/RDP session opens unconditionally.

If an engineer opens an additional session to a higher-sensitivity resource, the authorization decision must be re-evaluated. Authentication evidence that remains sufficiently fresh may be reused if policy permits, but do not reuse the earlier authorization decision across different resources.

### 4.3. Re-authentication before sensitive operations

Activities such as checking out passwords outside PAM, changing security settings, granting additional admin rights, or entering another environment may require step-up authentication.

Step-up must bind to the exact person, exact session, and exact action context. If the application merely sets a broad `MFA_OK` flag, the fresh authentication result could be misused for another request.

Not every PAM broker understands the semantics of every command inside a target protocol. When operations cannot be reliably intercepted, restrict target-side roles, provide a controlled operational workflow, or have internal staff execute the step. Do not claim per-command step-up if the product only checks at session start.

### 4.4. Human MFA differs from target system credentials

In a broker model, the engineer authenticates with an individual identity; PAM may use a vault-stored credential to connect to the target system. These two layers serve distinct purposes.

Portal MFA does not turn a shared administrative password on the target into an individual identity. Evidence must link the engineer, broker session, target account, and resource. If users can reach the target directly with a known credential, that path still requires control.

Prefer connection modes where the engineer neither sees nor copies the credential unless required by the task. Exposed static credentials must be handled per vault and rotation policy; ending MFA or logging out of the portal alone does not revoke a copied secret.

## 5. Trusting MFA from a vendor's IdP

### 5.1. Three common options

An enterprise can manage external identities directly in its own IdP; federate identities from the vendor's IdP; or federate and require supplementary authentication at the enterprise's portal.

The first option lets the enterprise directly enforce MFA methods, but introduces account, authenticator, and recovery overhead. Federation reduces standalone accounts, but relies on external identity governance and assertion semantics. Supplementary authentication can fill missing requirements, though it must be designed to avoid weak enrollment or bypass paths.

No option eliminates the enterprise's responsibility to manage the engineer's lifecycle and support authorizations.

### 5.2. How should "IdP says MFA succeeded" be verified?

In federated login, the enterprise must verify both message technical validity and the meaning of authentication claims. Items that must be handled by an appropriate identity federation library or component include:

1. **Issuer:** message comes from an approved IdP and tenant.
2. **Audience:** result was issued for the exact application or relying party.
3. **Integrity and signature:** uses trusted keys, accepted algorithms, and controlled key rotation.
4. **Timestamps and login transaction:** within validity, matches pending request, replay checks, and corresponding protocol constraints.
5. **Stable identifier:** maps to the right person within the approved organization.
6. **Authentication context:** method, assurance level, and freshness meet resource requirements.

Specific field names vary across OIDC, SAML, and configurations. In OIDC, claims such as `acr`, `amr`, and `auth_time` can provide useful signals, but only rely on them when integration contracts explicitly define issuance and interpretation rules. A string `mfa` does not by itself prove phishing-resistant authentication or that it occurred during the current access attempt.

Do not merely decode a JWT and trust its payload. Do not treat an arbitrary access token as valid login proof for a PAM application. Do not replace complete protocol validation with a single claim check.

### 5.3. Controlling authentication freshness

An SSO session at the IdP may outlive the authentication window permitted by PAM. When fresh MFA is required, the application must request an appropriate re-authentication mechanism and verify the returned evidence.

Freshness is typically measured from the time of an authentication event accepted by policy, not simply when a new token was issued or refreshed. An IdP minting a new token from an old session does not necessarily involve fresh MFA interaction.

If the integration cannot prove the method and freshness satisfy requirements, the system must reach a clear outcome: approved supplementary authentication or denial. Do not silently downgrade requirements due to missing claims.

### 5.4. Avoiding mis-mapping individuals

Email addresses or display names can change, be recycled, or collide across spaces. In federation, map using the pair of issuer identifier and a stable subject identifier per protocol capabilities, while explicitly binding the vendor tenant/organization.

An email domain is a supporting signal, not sufficient to auto-grant administrative access. A valid login from the right company may still lack approval for a specific project, environment, or role.

## 6. MFA enrollment is part of access control

Even a strong authentication method can be bypassed in practice if an attacker manages to register their own authenticator on the engineer's account.

### 6.1. Before granting access

Onboarding should verify the individual identity through a channel pre-agreed with the vendor, identify the internal sponsor, and record the needed access duration. Do not rely solely on an unsolicited support email as proof the sender belongs to the authorized team.

Accounts that have not completed policy-compliant MFA enrollment may only enter a restricted enrollment flow, never open privileged sessions. If short-lived bootstrap credentials are used, restrict them solely to enrollment and protect them commensurate with risk. Do not use bootstrap access to grant broad privileges while waiting for the engineer to set up MFA.

### 6.2. Adding or replacing authenticators

Adding a new key, changing a phone number, enabling backup methods, or deleting an old key can alter the account's protection level. Control these actions with sufficiently strong authentication and appropriate recovery workflows when the user no longer holds the old factor.

A pre-registered backup key can help maintain support if a primary device breaks. However, backup is only secure if individual identity is preserved, storage is appropriate, and revocation is possible. A shared key for an entire support team destroys those properties.

### 6.3. Upon personnel or contract changes

Contract termination, engineer rotation, or leaving a project must trigger access updates on the enterprise side. Do not wait for the account in the vendor's IdP to be deleted before acting.

At minimum, review group memberships, active JIT grants, PAM sessions, application tokens/sessions, and exposed credentials. Removing an MFA factor handles only one component; it does not automatically revoke remaining privileges and sessions.

## 7. Designing enforceable MFA policies

Policies must distinguish login conditions, session-opening conditions, and sensitive-action conditions. The example below illustrates a data model only; it is not configuration that can be loaded directly into a product.

```yaml
# Illustrative policy; time values are for learning scenarios only.
policy_id: vendor-prod-maintenance
identity:
  named_person_required: true
  approved_vendor_required: true
  active_internal_sponsor_required: true
  contract_must_be_active: true

authentication:
  trusted_issuer_required: true
  accepted_assurance: vendor_phishing_resistant_with_user_verification
  maximum_accepted_authentication_age_minutes: 10
  missing_or_unmapped_assurance: deny
  unsupported_authentication_method: deny

authorization:
  approved_ticket_required: true
  resource_scope: explicitly_approved_assets
  role_scope: approved_maintenance_role
  grant_duration_minutes: 45

session:
  broker_required: true
  maximum_duration_minutes: 45
  idle_timeout_minutes: 10
  monitoring_profile: production_support
  credential_disclosure: deny
  direct_connection_bypass: deny

sensitive_actions:
  reauthenticate: true
  fresh_authorization_required: true
  bind_to_current_session_and_requested_action: true

recovery:
  separate_verified_workflow_required: true
  automatic_password_only_fallback: deny
```

Values like 10 minutes or 45 minutes are not universal standards. They must be determined based on resource sensitivity, operational capability, and task duration. Do not copy numbers while ignoring how the system enforces them.

Three points must be clarified when turning policy into live configuration:

- Assurance labels must map concretely to agreed methods and evidence per IdP.
- Lifetimes for grants, portal sessions, broker sessions, and target sessions are distinct clocks. Each enforcement point must act when its corresponding clock expires.
- Denying direct connection paths must be enforced through network architecture and target-side privileges, not merely via a policy attribute.

An expired JIT grant where the target session retains administrative rights is an enforcement gap. The system must define clear behavior—such as terminating the session or dropping privileges where technically feasible—and verify actual effectiveness.

## 8. An end-to-end controlled support case

Suppose Sao Mai Company hires vendor An Phat to maintain a database cluster. Engineer Lan is confirmed by an internal sponsor for a 09:00–09:45 support window. All names and timestamps in this example are hypothetical.

### 8.1. Request and authentication

Lan logs into the PAM portal with an individual identity. The portal accepts only approved IdPs/tenants and requires the appropriate authentication level. The result is checked for validity, user mapping, method, and freshness.

If Lan already signed in via SSO earlier, PAM does not automatically treat that as fresh MFA. Depending on returned evidence and policy, the system may require re-authentication.

### 8.2. Approval and privilege issuance

The ticket only allows Lan to inspect status and perform one maintenance task on a specific resource. The grant decision binds to Lan's identity, the ticket, the resource, and the support window. Successful MFA does not grant Lan access to all servers in the cluster.

PAM opens a brokered session using credentials or short-lived identity issuance designed for the target system. Lan does not need to know the administrative password stored in the vault if the job does not require it.

### 8.3. Out-of-scope request

Mid-session, Lan requests modifying the database's authorization policy. This action falls outside the ticket scope.

A successful step-up authentication only strengthens proof of who is operating; it does not automatically expand approved privileges. The system must still deny or route the request through a new approval workflow. Only if the operation is approved are step-up requirements checked and execution allowed within the corresponding scope.

### 8.4. Closure

At the end of the window, temporary privileges expire and the session is handled per policy. Logs correlate the user, authentication outcome, ticket, broker session, and target resource.

If Lan was permitted to check out a static credential under an exception, the enterprise must manage that credential's lifecycle separately. Closing the session does not make a copy of the password on Lan's machine vanish.

## 9. Revocation and response upon suspected account compromise

Risk events can arise after MFA: an engineer reports a lost device, the vendor IdP is suspected of compromise, or a session exhibits anomalous behavior. Controls must be able to respond to this state.

Depending on the incident, apply the following actions:

1. Block new requests from the affected user, vendor, or IdP.
2. Revoke temporary privileges and terminate running PAM/broker sessions.
3. Revoke or invalidate application sessions/tokens within supported systems.
4. Check remaining target sessions and exposed credentials.
5. Rotate or disable related credentials/keys when needed.
6. Preserve evidence to identify affected resources and operations.

Do not assume disabling an account in the IdP instantly ends every SSH/RDP session or every issued token. Actual effect depends on protocols, products, and configurations. Test the revocation path from policy decision down to target sessions.

When federated identity evidence is no longer trustworthy, forcing the user to complete another MFA prompt at the same suspected IdP may not solve the problem. That situation requires addressing trust relationships and authentication sources, not merely increasing challenge frequency.

## 10. MFA recovery and emergency support

### 10.1. Losing a key must not mean dropping MFA

Recovery workflows are an alternate path to regain control of an identity. If the help desk only requires a name, email, and caller urgency to reset MFA, attackers can bypass strong authentication by targeting support staff.

A proper recovery workflow should verify the requester through a pre-established channel, involve the sponsor or authorized contact, and log the decision maker. For sensitive privileges, independent checks or additional approvals may be needed.

Phone numbers and contacts used for verification must not be taken solely from new details provided by the person currently asking for a reset. If both email and MFA appear compromised, sending a reset link to that same email is insufficient to restore trust.

### 10.2. Post-recovery actions

Depending on the root cause, revoke old authenticators, review backup methods, handle existing sessions, and enforce re-enrollment per procedure. Do not leave the lost key and a newly added weak method both active without review.

Temporary recovery privileges should only permit completing recovery. To open a privileged session afterward, the user must re-satisfy access policy and work approvals.

### 10.3. IdP or MFA service outage

When a vendor's IdP is down, automatically failing over to password-only login creates a control downgrade path. Prepare options such as an appropriate backup authenticator, separately managed fallback identities, or adequately privileged internal personnel executing the work.

Emergency access must have its own scope, expiration, accountable owner, and evidence. Break-glass accounts must not turn into everyday shared accounts for support teams. Afterward, revoke privileges/sessions, audit activities, and process related credentials per emergency design.

## 11. Evidence: proving a session satisfied policy

A standalone "MFA success" log entry is rarely sufficient to prove a privileged session met requirements. Events must be stitched into a chain from identity to action.

| Evidence category | Useful information | Question answered |
|---|---|---|
| Identity | Internal ID, external issuer/tenant and subject, vendor | Who logged in and which organization do they belong to? |
| Authentication | Accepted auth timestamp, assurance type/level, policy check result | Which MFA was accepted and was it fresh enough? |
| Authorization | Ticket, approver, role, resource, expiration | What was that person permitted to do? |
| Session | Broker session ID, start/end times, target account | In which session was the decision used? |
| Step-up | Request context, outcome, timestamp, corresponding grant decision | Did sensitive actions meet extra conditions? |
| Revocation / recovery | Reason, executor, scope, enforcement point result | After changes, which privileges and sessions remain valid? |

Synchronize clocks and use correlation IDs to link systems. For federated logins, distinguish token issuance time from authentication event time in audit data.

Do not write passwords, OTP codes, secret keys, recovery codes, or intact session tokens into logs. When referencing authenticators or tokens for correlation, use metadata or safe identifiers per system capability. Logs themselves require access controls, integrity protection, and appropriate retention policies.

Where session video or command capture is active, define usage scope, restrict viewing rights, and handle sensitive data that may appear. Session capture supplements activity evidence; it does not replace pre-access authentication and authorization.

## 12. Testing enforcement paths, not just login screens

The table below lists design test scenarios for authorized environments. Expected outcomes must be translated into concrete test criteria for the deployed products.

| Scenario | Expected outcome |
|---|---|
| Correct password but MFA incomplete | Privileged session is not opened |
| Valid MFA from unapproved tenant | Denied even if email appears to belong to the right vendor |
| Valid token but unmapped assurance level | Not treated as passing; require approved supplementary auth or deny |
| Fresh token but accepted authentication event is too old | Require re-authentication per policy |
| User passes MFA without an approved ticket | Privileges are not granted |
| User approved for host A requests host B | Evaluate separate authorization; do not inherit from host A's session |
| Valid session opened, then out-of-scope action requested | Do not use step-up to bypass approval |
| Device non-compliant despite valid MFA | Handle per device policy; do not allow through by default |
| JIT expires or is revoked mid-session | Privileges and session transition per design, with evidence |
| Direct path to target bypassing broker | Blocked by actual network/target controls |
| Adding a new authenticator using an old or weak session | Require sufficiently strong verification/auth for factor changes |
| Lost key and calling help desk | Goes through verified recovery workflow, not unlocked immediately on demand |
| IdP or MFA outage | Execute approved fallback plan, do not downgrade to password-only |
| Vendor reports an engineer resigned | Block new access, handle existing sessions/privileges, and verify outcome |

Specifically test the intervals between events: after MFA succeeds but before opening the session; after opening the session but before privilege expires; and after revocation but before the user attempts the next action.

These gaps are where discrepancies between displayed state and target-side effect commonly emerge. A portal displaying "access revoked" is insufficient if an old administrative connection can still execute actions.

## 13. Common design flaws

### 13.1. Enabling MFA only at the VPN

MFA at a VPN proves only the entry condition for a network tunnel as designed. It does not constrain resources, roles, or operations on individual systems. PAM still needs its own authorization decisions and session bindings.

If the network allows direct paths and engineers know administrative credentials, placing a strong PAM portal alongside it does not guarantee all access goes through it.

### 13.2. Trusting an "MFA enabled" flag

An account enrolled in MFA does not mean the current login used MFA. An IdP with an MFA policy may also have exclusions, stale sessions, or alternate recovery flows.

Require evidence for the exact accepted transaction and how that evidence maps to resource requirements.

### 13.3. Using fallback methods as the primary door

A policy requiring phishing-resistant keys that still lets users pick SMS for the same privileges weakens the original goal. Evaluate every method capable of satisfying policy, including recovery, enrollment, and exception accounts.

### 13.4. Re-authenticating too often in the wrong places

Constant prompts desensitize users and disrupt support. Challenges should sit at meaningful boundaries: login, high-risk privileges, stale auth evidence, context shifts, or controllable sensitive actions.

Increasing prompt frequency does not compensate for authorizing the wrong resource or lacking session revocation.

### 13.5. Equating MFA with change approval

An engineer proving their identity does not mean a proposed change has been approved by the system owner. Both decisions require separate evidence and must both be checked before execution.

## 14. Self-assessment scenario

A vendor has six engineers sharing a common support account. The VPN portal requires TOTP. Beyond the VPN, everyone uses one administrative password posted in a group chat to SSH into production machines. Operations believes the system satisfies Vendor MFA because VPN login uses two factors.

Analyze along four questions:

1. Can the operator of each session be identified?
2. Can it be proven that MFA was accepted for the exact privileged access?
3. Can privileges be scoped and revoked when one engineer leaves the team?
4. Do control bypass paths or credentials exist outside PAM?

An improved design starts with individual identities for each engineer and an internal sponsor. Next come a controlled access portal, policy-compliant MFA, per-resource approvals/JIT, a broker, and evidence linked to target sessions.

The shared administrative password must be handled under secret management procedures; do not merely place it in a vault while leaving old copies intact. If direct SSH paths remain and old credentials still work, adding a broker has not closed the gap.

When an engineer leaves the team, the enterprise must revoke that specific identity and related privileges/sessions, rather than changing a shared password and redistributing it to the remaining five people. Individual MFA clarifies accountability, yet it must still pair with lifecycle management, privilege scoping, and session controls.

## 15. Application principles

Vendor MFA achieves its value when authentication evidence connects to the **right person, right organization, right request, right resource, and right time**. Strong methods must be protected by commensurate enrollment and recovery; external IdP assertions must be verified for both validity and meaning.

In PAM, the complete control chain is identity authentication, assurance and freshness verification, bounded privilege authorization, execution via controlled sessions, followed by revocation and evidence retention. Every link must hold actual force where access occurs.
