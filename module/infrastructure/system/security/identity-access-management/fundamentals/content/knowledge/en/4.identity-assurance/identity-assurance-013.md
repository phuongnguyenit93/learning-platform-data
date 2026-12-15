# Selecting Assurance Based on Impact

## 1. Starting from the Consequences of Trusting the Wrong Identity

A supplier portal lets users view support requests, download invoices, change payout bank accounts, and configure SSO login for the organization. Everything begins with signing in, yet the consequences of misidentifying the actor differ drastically:

- An attacker hijacking an account who can only view a support request containing public info may cause minor harm.
- An attacker viewing supplier contracts and invoices can leak business data.
- An attacker changing the payout bank account can redirect future payments.
- An attacker altering SSO configuration can create unauthorized login paths for multiple accounts simultaneously.

**Selecting assurance based on impact** means determining required identity assurance levels based on the consequences if an identity function fails. Impact here is the degree of potential harm; assurance is grounded confidence in identity-related processes and evidence. Higher assurance demands stronger controls, yet does not guarantee every transaction is safe.

In IAM, this decision connects tasks often designed separately: identity verification, account provisioning, MFA, login sessions, SSO, authorization, account recovery, and auditing. Strengthening only the login screen while ignoring remaining paths lets assurance requirements be bypassed through a weaker flow.

After this lesson, learners will be able to:

1. Describe the consequences of flawed identity proofing, authentication, or federation.
2. Separate impact from attack likelihood and from permissions an account currently holds.
3. Select distinct assurance requirements per user group and action.
4. Translate requirements into server-enforced policies, including step-up, sessions, recovery, and exception paths.
5. Document selection rationale, residual risks, and triggers requiring re-evaluation.

## 2. Distinguishing Concepts Before Selecting Assurance Levels

### 2.1. Impact Is Not Likelihood

**Impact** answers: if the system trusts the wrong identity or accepts an unauthorized session, who suffers harm and how severe is it?

**Likelihood** answers: in the current context, how probable is that incident?

**Risk** considers both factors, alongside conditions and evaluation uncertainty. The idea of "likelihood combined with consequence" can guide initial discussion, yet multiplying two ordinal scores must not be treated as an exact measurement.

For example, changing IdP configuration happens only a few times a year. Low usage frequency does not make the consequence of a malicious change low. Conversely, an action used millions of times does not automatically carry high impact if it exposes no data, alters no permissions, and causes no meaningful harm.

Signals like a new IP or unfamiliar device help adjust decisions contextually. They do not erase the inherent consequence of exporting all customer data. A data-export request still needs baseline assurance even when coming from a familiar location.

### 2.2. Assurance Is Not Authorization

Two questions must be handled separately:

- **Authorization:** does the subject have permission to perform the action on this resource?
- **Assurance:** are current identity and authentication evidence sufficient for that action?

Support staff may log in using a very strong method and still lack permission to change payout accounts. A finance employee who holds permission to change payout accounts may still be prompted to reauthenticate because the current session is too old.

RBAC and ABAC express permissions or access conditions. Assurance requirements are an additional condition within access decisions, not grounds to grant extra permissions. The principle of least privilege limits blast radius if an account is compromised; assurance increases confidence when identifying the subject exercising those permissions.

### 2.3. Do Not Lump Everything into One "Verified" Label

A confirmed email address only proves mailbox control in that confirmation context. It does not prove legal name, corporate representative status, or payment approval authority.

Similarly, MFA indicates a multi-factor authentication mechanism was used under specific conditions; that info is insufficient to conclude account provisioning chose the right person, the current session remains valid, or the transaction was properly approved.

When an application stores a `verified = true` field, explicitly ask what it means, who set it, what evidence backs it, how long it remains valid, and which actions may rely on it.

## 3. Three Assurance Axes Requiring Separate Selection

NIST SP 800-63-4 distinguishes IAL for identity proofing, AAL for authentication, and FAL for federation. Axes can be selected differently; a service may also need no identity proofing. When applying standard tiers, full requirements of the corresponding version must be checked. [NIST: Digital Identity Risk Management](https://pages.nist.gov/800-63-4/sp800-63/dirm/).

| Axis | Design Questions | Example Evidence or Controls to Examine |
| --- | --- | --- |
| Identity proofing, related to IAL | Which person or real-world identity is the account bound to? What harm does mis-binding cause? | Attribute verification sources, applicant matching workflows, account provisioning records |
| Authentication, related to AAL | Does the accessing party control the authenticator bound to the account? | Authentication methods, binding/replacing authenticators, phishing resistance, session state |
| Federation, related to FAL | To what extent can the application trust results and attributes conveyed by the IdP? | Trust relationship with IdP, assertion/token checks, preventing out-of-context reuse, federation config protection |

A pseudonymous forum may need strong protection for returning to the same account without knowing legal names. A portal for supplier representatives may need to verify representative capacity before granting financial permissions. An application with direct login and no federation does not face the same problem of conveying identity results from an IdP to an application.

Do not infer `IAL = AAL = FAL` from a single impact score. Also do not infer "SSO means high assurance": SSO concentrates trust into the IdP, its configuration, and how each application verifies results.

In following sections, control profiles are **design proposals for the example**, not conversion tables into NIST tiers and not compliance declarations.

## 4. Evaluating Impact by Concrete Action and Failure Path

### 4.1. Scope Small Enough to Analyze

Instead of writing "the supplier portal has high impact," describe:

> A finance representative changes the payout bank account for supplier A; if an impersonator is accepted by the system, subsequent payments may go into an account controlled by that impersonator.

This description identifies subject, action, resource, and consequence. Only then expand to whether one person can represent multiple suppliers or one operation can affect multiple payments.

A useful unit of analysis is:

```text
User group + action + resource + identity failure mode
→ consequences to each affected party
→ assurance requirements and additional controls
```

### 4.2. Consider Multiple Failure Paths

One action can be abused via different paths:

| Failure Mode | Scenario at Supplier Portal | Question to Resolve |
| --- | --- | --- |
| Account provisioned to wrong person | Impersonator is recorded as supplier representative | Which source confirms representative capacity and who holds approval authority? |
| Wrong subject authenticated | Attacker steals password or authenticator | Which account-control evidence suffices for this operation? |
| Session hijacked | Session cookie stolen after a valid MFA login | How are sessions protected, bounded, and revoked? |
| Federation abused | Application accepts tokens from wrong IdP or wrong audience | Are trust boundaries and login validation checks right? |
| Wrong person recovered | Support gives control back to an impersonator | Can recovery flows bypass earlier controls? |
| Permissions not revoked | Former employee still holds finance representative role | Who updates representation relationships and when do permissions expire? |

Not every row is fixed merely by raising authentication levels. Stale permissions need permission lifecycle processes; wrong-audience tokens need federation validation fixes; wrong-person provisioning needs verification and approval fixes.

### 4.3. Describe Harm Before Scoring Levels

For each failure path, record these dimensions:

| Dimension Examined | Questions Clarifying Consequences |
| --- | --- |
| Exposed information | Which data is read, downloaded, or inferred? Can it affect other people? |
| Integrity | Which content, payment recipient, access rights, or configs are altered? |
| Service availability | Can users be locked out, integrations halted, or critical operations disrupted? |
| Financial and effort loss | How large could monetary loss, response, investigation, and recovery effort be? |
| People and stakeholders | What consequences might users, partners, or non-users suffer? |
| Scope and reversibility | One record or the whole tenant? Can harm be fully undone? |

Do not just write "data leak." Write "can download the bank account list of all suppliers in the tenant." Do not just write "reputational damage." State concrete events and affected groups.

For personal data, revoking access after an incident does not make already-downloaded copies disappear. That is why reversibility must be examined separately from technical bug-fix time.

## 5. Creating an Explainable Internal Impact Scale

A product team can start with the three levels below. This is an illustrative scale; organizations must define their own criteria and thresholds based on their services.

| Illustrative Tier | Consequence Characteristics | Example Within Hypothetical Scope |
| --- | --- | --- |
| Low | Small scope, no sensitive data or critical permissions; recovery relatively simple | Changing display language of one account |
| Moderate | Significant impact on a person or group; requires organized investigation or recovery | Viewing private invoices of one supplier |
| High | Can cause major harm, affect many people, alter payout paths, or lose system control | Changing payout bank account, editing IdP, granting tenant admin |

Do not take a mechanical average letting one severe consequence be diluted by many minor ones. For this example, the team adopts a conservative rule: one well-grounded high-harm scenario within the described scope suffices to put the action into the group requiring high-control review. This is a rule of the example, not a mandatory formula for every organization.

Two evaluation points must be separated:

- **Before considering planned controls:** if the identity function fails, what could the consequences be?
- **After designing controls:** what harm paths remain, is the consequence genuinely bounded, and has likelihood dropped?

Avoid circular reasoning: "we already have MFA so impact is low, and since impact is low we can drop MFA." MFA mainly makes authentication takeover harder; it does not shrink the money that could be lost. Conversely, restricting data export permissions from the whole tenant to one supplier genuinely narrows consequence scope, provided that restriction is properly enforced with no bypasses.

When information is missing, document assumptions and the owner responsible for confirming. Example: "Unknown whether invoice data contains personal info; product owner must classify before opening downloads." Do not default to low just because evaluation data is missing.

## 6. From Impact to Control Profiles

Impact helps determine minimum requirements. Next, select controls matching failure modes, usability, and deployment models. The table below is an illustrative design for the supplier portal.

| Action | Impact Assessment | Identity and Authentication Requirements | Additional Controls |
| --- | --- | --- | --- |
| Reading public guides | No private data or state-changing ops | No account needed for this content | Separate public content from APIs holding private data |
| Saving UI preferences | Low assuming impact limited to own account | Protect account control; do not collect ID docs just to save preferences | Changes reversible; restrict access to the exact account |
| Viewing supplier invoices | Moderate in example | Active membership; MFA for private data access | Enforce tenant and supplier checks at server; limit bulk downloads |
| Changing payout bank account | High | Confirmed finance representative capacity; phishing-resistant auth near operation time | Independent approval, recipient data check, policy-based waiting period, and notifications |
| Altering tenant SSO config | High, cascading impact | Separate admin account; strong auth per admin profile; device conditions if applicable | Time-bound admin rights, change confirmation, config rollback plan, and auditing |

For sensitive rows, specify which mechanism "MFA" refers to. Manually typed OTPs can be relayed via fake sites. NIST SP 800-63B-4 distinguishes that from phishing-resistant authentication; WebAuthn is an example bound to the verifier's name. Product names or code-entry counts are insufficient to conclude an AAL level. [NIST: Phishing Resistance](https://pages.nist.gov/800-63-4/sp800-63b.html#phishing-resistance).

If selecting passkeys or security keys for admin profiles, design docs must also specify user verification requirements, whether key syncing is permitted, how authenticators are added, and how lost devices are handled. Do not equate all passkeys with the same assurance level.

For payout accounts, strong authentication also does not prove the recipient is right or transfer details are valid. Proof of control over the login account and proof of approving a specific transaction answer two different questions.

## 7. Step-Up: Elevating Assurance at Action Boundaries

### 7.1. Choosing When to Prompt

Step-up means requiring additional or refreshed authentication evidence when the current context does not satisfy the action. The supplier portal can let users browse the dashboard with a regular session, then require phishing-resistant authentication when they start changing a payout bank account.

Users need not repeat the same ceremony on every page load. However, the server must protect every sensitive API; hiding a button in the UI creates no access boundary.

```mermaid
flowchart TD
    A["Request sensitive action"] --> B{"Authorized on resource?"}
    B -->|"No"| X["Deny and log reason"]
    B -->|"Yes"| C{"Auth context satisfies policy?"}
    C -->|"Insufficient"| D["Prompt step-up at trusted verifier"]
    D --> E{"Outcome verified and compliant?"}
    E -->|"No"| X
    E -->|"Yes"| F["Re-check permissions and operation payload"]
    C -->|"Sufficient"| F
    F --> G{"Sufficient approvals and business conditions?"}
    G -->|"No"| X
    G -->|"Yes"| H["Execute atomically and write audit"]
```

Permissions may be revoked while the user completes step-up. Operation payload may also change. Therefore, upon return, the server must re-verify relevant conditions before committing changes.

### 7.2. Distinguishing Three Timestamps

- **Token issuance time:** when the token was created.
- **User authentication time:** when the user actually authenticated.
- **Action-specific proof issuance time:** when a specific change request was confirmed.

A freshly refreshed token does not prove the user just reauthenticated. For sensitive operations, a policy-defined authentication freshness window is needed alongside active session checks.

For example, the product team sets a 5-minute recent-authentication window for changing payout accounts. This is an illustrative service parameter, not a default standard threshold. If requiring proof that the user authenticated after initiating the change, also check authentication timestamp against request creation time rather than only checking "within 5 minutes."

### 7.3. Binding Outcomes to the Exact Operation

A step-up outcome for changing a payout account must not become permission to bypass authentication for all other admin actions.

An example design can generate server-side proof containing or referencing:

- Identified subject and tenant.
- Action type and target resource.
- Version or hash of the change payload, canonicalized server-side.
- Expiration timestamp and single-use state.
- Authentication context verified under the applicable profile.

When the destination bank account number changes, old proof becomes unusable. When two requests attempt to use the same proof, only one may complete; checking and consuming proof must occur atomically alongside appropriate business state updates.

That is an application-layer operation-binding control. Having an ID Token or executing a WebAuthn login does not by itself bind to the entire funds-transfer payload.

## 8. Conveying and Verifying Assurance in SSO/OIDC

When using OIDC, the application needs a clear trust agreement with the IdP. Three commonly relevant claims are `acr` for authentication context class, `amr` for methods, and `auth_time` for authentication timestamp. Meanings of `acr` values must be agreed upon by both sides; `acr_values` in a request are only hints, so the application must still verify returned outcomes. [OpenID Connect Core: ID Token](https://openid.net/specs/openid-connect-core-1_0.html#IDToken), [Authentication Request](https://openid.net/specs/openid-connect-core-1_0.html#AuthRequest).

One way to organize internal data for the example is:

```text
Server-verified context:
  subject                 = stable identifier per issuer and subject
  tenant                  = tenant verified from membership relation
  issuer                  = IdP within trusted configuration
  authentication_profile  = internal profile mapped from IdP outcome
  authenticated_at        = verified authentication timestamp
  session_state           = current session state
  recovery_state          = recovery state per service policy
```

The application constructs this context after validating login outcomes, rather than accepting an untouched JSON object sent up by the browser. Token verification must cover signature via trusted keys, issuer, audience, time validity, and flow bindings like nonces when applicable. Use appropriate protocol libraries with proper configs and integration tests, instead of merely decoding payloads and trusting claims. [OpenID Connect Core: ID Token Validation](https://openid.net/specs/openid-connect-core-1_0.html#IDTokenValidation).

Three mistakes to avoid:

1. Accepting the same `acr` string from any IdP despite differing processes.
2. Seeing an MFA-related value in `amr` and assuming all phishing-resistance or service assurance requirements are met.
3. Using `iat` instead of authentication time to decide whether a request is fresh enough.

Do not use ID Tokens as generic API access tokens. If a gateway forwards authentication context in internal headers, protect transport, authenticate the gateway, and strip matching headers sent by external clients. Otherwise, clients can self-assert high assurance.

## 9. Writing Policies That Can Be Enforced and Tested

A policy stating "important transactions require strong auth" lacks enough detail for coding or operations. Action names, permission scopes, accepted profiles, freshness, recovery conditions, approvals, and missing-evidence handling must be specified.

The example below is policy-decision-layer pseudocode, not an authentication library ready for direct use:

```text
decideChangePayoutAccount(context, request, currentState):
    if not context.sessionIsActive:
        return DENY("inactive_session")

    if not authorizedNow(context.subject, request.tenant,
                         request.supplier, "payout-account:change"):
        return DENY("permission_missing")

    if not verifiedRepresentativeIsActive(context.subject,
                                          request.supplier):
        return DENY("representative_not_active")

    if recoveryRestrictionApplies(context.subject, currentState):
        return RESTRICT("recovery_review_required")

    if not trustedProfileAccepted(context.authentication,
                                 "payout-change-policy"):
        return STEP_UP("required_profile_missing")

    if not authenticationIsRecent(context.authentication,
                                  policy.maxAuthenticationAge):
        return STEP_UP("recent_authentication_required")

    if not independentApprovalMatches(request, currentState):
        return PENDING("independent_approval_required")

    if not validUnusedActionProofMatches(context, request):
        return STEP_UP("action_proof_required")

    return ELIGIBLE_FOR_ATOMIC_COMMIT
```

The final result only authorizes proceeding to the commit step. When executing changes, the service must confirm states remain active, verify data versions, consume single-use proof, and write audit events. How consistency is maintained depends on architecture, yet an old decision must not permit altering a resource that changed owners or had permissions revoked.

Internal profiles like `payout-change-policy` must have concrete definitions and versions. Do not compare strings like `profile >= "strong"`; arbitrary labels have no natural security ordering.

If the IdP returns insufficient evidence, the system must deny sensitive actions or route to a pre-designed flow. Do not silently treat missing claims as "sufficient," and do not open a simple password path merely because the step-up service is experiencing an outage.

## 10. Recovery, Fallbacks, and Exceptions Are Part of the Decision

### 10.1. Tracking All Paths to Regain Control

An account with a security key can still be hijacked if support allows removing the key based solely on a name and a new email provided by the requester. An assurance policy must cover adding authenticators, changing phone numbers, changing recovery emails, inviting new representatives, and changing IdPs.

NIST SP 800-63B-4 separates account recovery from normal authentication and sets requirements based on account status and applicable IAL/AAL. Thus, recovery must be designed separately; its safety cannot be inferred from the primary login method. [NIST: Account Recovery](https://pages.nist.gov/800-63-4/sp800-63b.html#account-recovery).

For the supplier portal, the design team can enforce a restricted post-recovery state:

| Action After Recovery | Illustrative Handling |
| --- | --- |
| View own support request status | Allowed per active permission scope and data policy |
| Change payout bank account | Held until extra checks and reauthentication per required profile complete |
| Add financial approver | Requires independent confirmation from an already-established contact |
| Modify IdP config | Routed to authorized governance process and recovery plan |

This is an example of restricting permissions after a risk event, not a way to automatically restore a standard AAL. Simply waiting out a timer also does not prove identity; waiting periods are only useful when tied to concrete purposes like detecting and responding to fraudulent requests.

### 10.2. Preparing Adequate Alternatives

High assurance where legitimate users repeatedly get locked out can drive organizations to spawn uncontrolled manual workarounds. When selecting profiles, consider supported devices, accessibility, users who frequently change phones, and off-site working scenarios.

Design choices include pre-registering backup authenticators, offering alternative methods meeting equivalent protection goals, or in-person support with documented procedures. Do not collect extra identity documents or biometrics if they are unnecessary to solve the service's identity problem.

### 10.3. Scoped Exception Management

If emergency access is required, exception records must specify who may use it, resources, duration, approver, monitoring, and post-use review. Emergency permissions should suffice for the needed task and be revoked once conditions end.

A shared emergency account with no identifiable operator and no post-use review destroys auditability. Calling something "break-glass" does not make an access path safe.

## 11. Applying to Administrative Permissions and Workload Identities

IdP or tenant administrators can alter how many others authenticate. Therefore, their impact encompasses accounts and applications affected indirectly. Admin profiles should consider separating daily work accounts, time-bound permission grants, configuration change reviews, and incident session revocation.

For workloads, the parallel question is: if a service or pipeline is impersonated, what can an attacker do? A job reading sample data and a pipeline able to deploy to production carry different harm scopes.

Do not force interactive human MFA verbatim onto headless workloads. Options to evaluate include:

- Workload identity with a trusted issuer bound to the execution environment.
- Short-lived credentials or tokens restricted to exact recipients and purposes.
- Minimal permissions for repositories, environments, and needed tasks.
- Mechanisms for revocation, key rotation, blocking compromised environments, and tracing who altered identity-issuance configs.

This applies impact-based reasoning to machine subjects. Do not slap human IAL/AAL labels onto a service account simply because it uses certificates or JWTs.

## 12. Decision Record: Payout Bank Account Change Example

A useful decision lets implementers and auditors understand why a policy exists. The template below illustrates a complete record at design level:

| Item | Illustrative Content |
| --- | --- |
| Scope | Finance representative changes payout bank account for one supplier in one tenant |
| Failure paths | Impersonating representative; account or session takeover; fraudulent recovery; abusing SSO outcomes |
| Consequences | Payments routed to wrong account; bank data exposed; reconciliation disrupted; partner relationship damaged |
| Impact assessment | High on internal scale as changes can affect multiple subsequent payments |
| Identity conditions | Financial representative capacity confirmed from authoritative business source and active |
| Authentication conditions | Phishing-resistant profile accepted by service; recent authentication per illustrative 5-minute threshold; no unresolved recovery restrictions |
| Federation conditions | Only configured IdP accepted; outcomes verified; assurance mappings version-managed |
| Business conditions | Independent approver; destination data confirmation; approval proof bound to exact change version |
| Enforcement | Server-side checks; re-checking before commit; single-use proof handling and consistent data versioning |
| Monitoring | Log subject, resource, policy version, decision, and reason code; notify per designed workflow |
| Residual risks | Collusion by authorized insiders; compromised valid device; flawed authoritative source for representatives |
| Owners | Business owner accountable for consequences; IAM and app teams accountable for controls within deployment scope |
| Re-evaluation triggers | Adding automated payouts, expanding supplier scope, changing IdP, altering recovery, or relevant incidents |

The record need not store passwords, OTP codes, full tokens, or document copies. Required retained evidence must have defined purpose, access controls, and retention limits. Good logs explain decisions without creating another tempting secret store.

## 13. Re-Evaluating with Both Security and Experience Data

A policy may fit when a system is small yet lack controls after adding features or expanding permissions. Re-evaluate when an action begins affecting multiple tenants, when new data arrives, when an IdP changes authentication methods, or when a new fallback path enters production.

Useful indicators include:

- Account compromise incidents per action and actual damage incurred.
- Sensitive requests blocked for missing evidence, split by cause.
- Step-up completion rates, completion times, and user groups facing friction.
- Recoveries leading to permission, payout account, or trust configuration changes.
- Active exceptions, lifetimes, and owners responsible for closing exceptions.
- Time lag from representative relationship termination until related permissions, sessions, and credentials are processed.

High MFA success rates do not prove a policy is sound. They can coexist with weak recovery flows, APIs skipping assurance checks, or roles holding overly broad permissions.

When step-up abandonment rises, find root causes before lowering requirements: unsupported devices, confusing prompts, broken redirects, or mis-forwarded evidence. Improving user flows and adding options meeting the same protection goal usually belong before accepting added risk.

## 14. Self-Reviewing Decisions Before Deployment

These questions help finalize service design:

1. Are users, actions, resources, and harmed parties explicitly identified?
2. Have wrong account provisioning, wrong auth, session hijacking, flawed federation, and flawed recovery been examined?
3. Is low frequency or absence of past incidents being used to conclude low impact?
4. Is knowing real-world identity needed, or only protecting continuity of the same account?
5. Are permissions verified separately from assurance and revoked when business relationships end?
6. Do authentication profiles, freshness, and IdP mappings have verifiable definitions?
7. Do sensitive APIs self-enforce policy even if clients bypass the UI?
8. Are step-up and approval outcomes bound to the exact action, resource, and change payload?
9. Do recovery, adding authenticators, and emergency access open bypasses around assurance targets?
10. Is an owner accountable for accepting residual risks and are re-evaluation triggers defined?

Selecting assurance based on impact is a justified, traceable design decision. The starting point is the consequence of the system trusting the wrong identity; the target outcome is a set of conditions enforced across the account lifecycle and every business-meaningful action.
