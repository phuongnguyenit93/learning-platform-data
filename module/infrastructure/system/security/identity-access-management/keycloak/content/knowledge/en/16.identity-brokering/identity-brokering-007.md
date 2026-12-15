# Post Login Flow and Additional Authentication Steps

A user has successfully logged in at an external IdP, yet an internal application requires extra authentication evidence controlled by the organization. For instance, a partner account authenticates through its own IdP and must then use OTP or another accepted method in Keycloak before continuing.

**Post Login Flow** allows attaching extra steps after authenticating through an identity provider. It is a control point along the broker login path with a scope that must be understood clearly: it does not automatically run on every HTTP request, nor does it automatically replace session, step-up, or application authorization policies.

This lesson belongs to the Identity Brokering chapter of the centralized identity management platform Keycloak. The content applies to applications using OIDC or SAML, independent of application programming languages and frameworks.

## 1. Where Does the Post Login Flow Sit?

A brokered login can be visualized as follows:

```mermaid
flowchart TD
    A[Application starts login via Keycloak] --> B[Redirect to external IdP]
    B --> C[IdP authenticates and returns result]
    C --> D[Keycloak validates protocol response]
    D --> E{Identity link exists?}
    E -->|No| F[First Broker Login Flow]
    E -->|Yes| G[Select linked account]
    F --> H[Post Login Flow if configured]
    G --> H
    H --> I[Remaining steps and required actions per flow]
    I --> J[Complete and return result to application if eligible]
```

This diagram illustrates responsibility placement, not every internal Keycloak processing step. If the First Broker Login Flow does not finish, do not consider the user authorized to proceed just because upstream authentication succeeded.

Keycloak describes the Post Login Flow as the place to perform additional authentication actions after provider login, including an example requiring OTP in [Server Administration Guide: Post login flow](https://www.keycloak.org/docs/latest/server_admin/index.html#_post_login_flow).

### Distinguishing Related Components

| Component | Primary Question |
|---|---|
| OIDC/SAML response validation | Is the external IdP's result valid within this trust relationship? |
| First Broker Login Flow | Should an unlinked identity be created or attached to which account? |
| Post Login Flow | After authenticating via this provider, what extra steps are needed? |
| Required action | What mandatory account actions remain for the user to finish? |
| Browser flow | Through which paths are browser login requests processed? |
| Step-up policy | Does the current context meet the authentication level required by the client or action? |
| Application authorization | What may the authenticated identity do with this resource? |

Creating the right account does not prove MFA was completed. Completing an OTP step does not automatically grant admin roles or tenant access either.

## 2. When Should Additional Steps Be Used?

Suitable situations include:

- An external IdP only provides an authentication level the organization deems insufficient for internal applications.
- The organization wants to retain an extra authentication factor under its own management.
- Different providers carry different trust levels and require distinct supplementary policies.
- Provider logins must pass through a verification step not covered by the current browser flow.

Policy examples:

| Provider | Trust Level Accepted by Organization | Illustrative Additional Policy |
|---|---|---|
| Partner IdP | Sufficient to verify partner accounts | Require an additional method in Keycloak |
| Enterprise IdP | Has assurance contract and verified signals | Apply policy according to actual assurance level |
| Social provider | Suitable for ordinary accounts | Never auto-grant special privileges; require extra steps when policy demands |

This table is an illustrative design. Do not infer trust levels from provider brand names. The same IdP can permit multiple methods, multiple tenants, or differing authentication levels.

### Do Not Stuff Every Requirement Into One Flow

Terms acceptance, profile completion forms, or credential change prompts may fit required actions better. A money transfer or payout account change may require step-up right before the action, even if the user logged in long ago.

Post Login Flow is effective when the checkpoint belongs on provider login events. Choose it for matching timing and scope, not merely because its name contains "login."

## 3. Accurately Understanding the Scope of "Post Login"

### 3.1. Per Provider Login Differs from Per Application Launch

Suppose a user logs into Application A via an external IdP and completes OTP in Keycloak. Later they open Application B while their Keycloak SSO session remains valid.

Keycloak can use the SSO session to process B's login without redirecting back to the external provider. Without a fresh broker authentication, do not expect the provider's Post Login Flow to automatically re-run merely because another client is accessed.

```text
Attempt 1:
  Application A → Keycloak → External IdP → Post Login Flow → A

Attempt 2 while SSO remains valid:
  Application B → Keycloak → uses appropriate session → B
```

If Application B requires fresher proof or a higher authentication level, that requirement must appear in login/step-up policies and be verified by the application, rather than relying solely on having configured a Post Login Flow.

### 3.2. Does Not Protect Paths Bypassing the Provider

A user may still have a local login path, another provider, or another recovery mechanism. Binding a flow to provider A does not automatically apply identical checks to those paths.

Map every successful path for the same account. One strong branch alongside another branch skipping mandatory steps can make overall policy weaker than expected.

### 3.3. Changing a Flow Does Not Invalidate Outstanding Tokens

If you enable an OTP step today, users holding prior sessions or access tokens will not automatically be prompted for OTP on each API request. Evaluate session policies, token lifetimes, and rollout plans if the new assurance level must take effect early.

This is a policy transition concern, not a reason to revoke all sessions by default. Operations teams must select an approach matching requirements and user impact.

## 4. Simple Example: Requiring OTP After an IdP

To require a single OTP method, a minimal flow might look like:

```text
Flow: post-partner-otp
Type: basic flow

└── OTP Form                  REQUIRED
```

This structure is an example for a test environment requiring OTP. It is not an import config file and not a policy suitable for every organization.

When a user already has a valid OTP on their Keycloak account, the OTP verification step is required. When no matching credential exists, REQUIRED configuration can trigger OTP setup via a required action, as in Keycloak's official example. Ensure required actions, OTP policy, and actual UI support that path.

### Test Configuration Procedure

1. **Prepare test realm and provider.** Baseline OIDC/SAML login and proper account linking must work before adding extra steps.
2. **Create a dedicated flow.** Under Authentication → Flows, create a basic flow with a clear name like `post-partner-otp`.
3. **Add OTP Form.** Set requirement to REQUIRED per the example's goal; verify no other success branch bypasses it.
4. **Verify enrollment.** Check Configure OTP, OTP policy, themes, and users lacking OTP.
5. **Bind to provider.** Under Identity Providers → target provider, select the flow in Post Login Flow and save.
6. **Test with a fresh session.** Use a test account and a context not masked by an old SSO session bypassing the broker path.
7. **Test failure cases too.** Wrong codes, cancellations, session expiration, and accounts without OTP.
8. **Verify at the application.** Accept login results only after mandatory conditions are met.

Field names and UI actions vary by version. This binding belongs to the provider; do not confuse it with binding a flow as the entire realm's Browser Flow.

### Why Not Copy the Entire Browser Flow?

A browser flow can contain Cookie, Identity Provider Redirector, Username Password Form, and branches serving other purposes. Dropping that entire tree into Post Login Flow can create check-bypass paths, prompt inappropriately for local passwords, or cause redirect loops back to the provider.

Build a flow with a clear job: the user is already identified by the broker—what step is missing? Add only executions fitting that context and test every successful path.

## 5. Enrollment Differs from Verifying an Existing Method

There are at least three states:

| State | What the System Must Do |
|---|---|
| No additional method configured | Set up via an allowed workflow or reject/guide enrollment |
| Method already exists | Verify control over that method |
| Method lost | Run a recovery process with appropriate assurance |

A branch saying "require OTP only if user configured it" does not force users without OTP to meet the same policy. A CONDITIONAL branch can be skipped precisely because the user lacks a method.

Keycloak's conditions documentation includes 2FA condition examples, deny branches when unconfigured, and forced OTP setup branches. See [Authentication conditions](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/authentication/conditions.adoc).

### Risks on Initial Setup

Suppose an attacker can only log into the victim's upstream account, while the victim has no extra method configured in Keycloak yet. If policy lets anyone coming straight from upstream enroll a new OTP immediately, the attacker could register their own method.

That behavior is not necessarily an OTP Form bug: it reflects enrollment trust policy. The organization must decide what evidence is accepted to attach a first factor.

Models may include pre-enrollment inside a governed workflow, verified invitations, proper approvals, or extra verification steps. Each model must be built into an actual workflow; it cannot be solved by putting an "MFA" label on the UI.

### Recovery Must Not Become a Bypass

If users click "lost device" and a recovery path skips all checks, even a strong Post Login Flow on the normal path misses the overall goal. Design must cover removing methods, re-registration, recovery codes, and admin support.

Never issue static OTP codes or let support staff toggle off mandatory steps solely because upstream login succeeded. Any exception needs verified justification and organizationally defined authorization.

## 6. Allowing Multiple Methods While Preserving Mandatory Checks

An organization may permit OTP or WebAuthn. The problem is not merely putting two ALTERNATIVE lines side by side; you must also handle cases where neither method is configured.

Conceptual design:

```text
If an eligible additional method exists:
    Let user pick one of the policy-accepted methods
    Must successfully verify one method
If none exists:
    Enforce enrollment per allowed workflow
    or stop and guide to a separate enrollment workflow
If method exists but verification fails:
    Do not complete login via the protected branch
```

A tree may use conditional subflows and alternative executions alongside a dedicated branch to enroll or deny when verification cannot execute. Specific configuration must match version and method capabilities.

Specifically avoid two mistakes:

- **Skipping when unconfigured:** the user-configured condition returns false, the entire 2FA branch is skipped, and no enrollment/deny branch follows.
- **Overly broad alternative path:** another execution succeeds, making the additional step unnecessary.

Requirements are interpreted within the parent–child tree. A REQUIRED execution inside a branch that never runs does not enforce a mandatory condition for the entire flow.

## 7. Leveraging Upstream MFA Verifiably

Not every provider needs the same method added in Keycloak. If an external IdP already satisfies policy, the organization may wish to rely on that evidence. This requires an explicit contract:

- Which signal describes the authentication method or assurance level?
- Is the signal signed and validated in the right context?
- Which IdP and which tenant are permitted to assert that signal?
- Is that level sufficient for the account and operation in question?
- How recent is the evidence?

In OIDC, `acr` describes authentication context class and `amr` describes authentication methods when provided. SAML has corresponding authentication context fields. Specific values must be agreed upon by both sides; identical strings do not automatically share the same assurance meaning.

Never use email domains, usernames, user-editable attributes, or provider names as substitute MFA evidence. Nor mark high assurance just because a token carries a claim injected statically by a mapper.

If using a condition to skip local extra steps when upstream is strong enough, include branches handling missing claims, unknown values, stale signals, and validation failures. Never treat failing to understand a signal as passing the check.

## 8. Post Login Flow and Step-Up Address Different Moments

Example:

```text
09:00  User logs in via IdP and completes additional step.
12:00  Application session remains valid.
12:05  User wants to change billing details.
```

Post Login Flow governed the login at 09:00. Yet the action at 12:05 may require fresher or stronger evidence. That is a recency and authentication-level requirement at action time.

In OIDC, parameters like `max_age`, `prompt`, and authentication context requests serve different roles. `max_age` limits authentication age per protocol contract; `prompt=none` disallows interactive UI and can produce an interaction-required error if conditions are unmet. See [OpenID Connect Core: Authentication Request](https://openid.net/specs/openid-connect-core-1_0.html#AuthRequest).

Do not infer that sending `prompt=login` always mandates a second factor. Re-authentication and MFA are two distinct requirements. In a brokered setup, also verify how parameters are handled by Keycloak versus forwarded upstream.

### Requests and Outcomes Must Align

Keycloak supports configuring levels of authentication and ACR mapping to assist step-up. See [Authentication flows: Step-up authentication](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/authentication/flows.adoc).

An OTP screen appearing does not prove tokens will carry `acr=2`, nor does a claim valued `2` prove OTP was requested along the right path. Connect the pieces: authentication level policy, flow conditions, reuse duration for that level, mappers, and how clients inspect results.

Applications must verify results matching their requirements. APIs use access tokens intended for them with designed assurance claims; never use an ID token as an access token to call APIs. A browser having seen an OTP screen is not evidence an API can trust.

## 9. Sessions and User Experience

### Avoid Pointless Duplicate Prompts

If both upstream and Keycloak require the same kind of action on every redirect, users face multiple screens without understanding which system owns which step. Clarify what assurance the organization adds, which upstream signals are accepted, and when re-verification is needed.

Do not reduce screen count by dropping mandatory steps. Tune session policies and evidence reuse per agreed requirements, and measure the results.

### Messaging on Cancellation, Errors, or Expiration

Users need to know they are verifying at Keycloak, which methods are accepted, and what to do if they cannot proceed. Avoid generic messages claiming the IdP password is wrong when the actual failure is the local OTP step.

When an authentication session expires, guide users to restart the flow. Do not recover by reopening old forms directly or skipping state checks. Do not auto-retry endlessly after a user cancels, as that can create redirect loops.

### Logout Has Multiple Layers

Applications, Keycloak, and external IdPs can maintain separate sessions. Logging out of one layer does not guarantee ending all layers. When testing a "fresh login," determine which sessions remain alive to understand why upstream did not prompt again or why Post Login Flow did not execute as expected.

Clean browser sessions help in the lab, yet production testing also requires active SSO, multi-tab, and cross-client switching scenarios. Testing only in incognito mode misses many real session-reuse paths.

## 10. Protecting and Operating Additional Steps

Operational factors directly affect flow completion:

| Component | What to Observe |
|---|---|
| OTP policy and clocks | Algorithms, acceptance windows, and synchronized server time |
| Account credentials | Configured, removed, altered, or recovered? |
| Themes and devices | Do forms, error messages, and supported methods work? |
| Keycloak cluster | Authentication state handled consistently across nodes |
| Upstream provider | External auth errors distinguished from local step errors |
| Rate-limiting policies | Protects against code guessing without accidentally locking out masses? |
| Administrative permissions | Who can edit flows, remove credentials, or grant exceptions? |

Never log OTP secrets, user-entered codes, recovery codes, tokens, or full assertions. Operational events only need permitted data to identify realm, provider, client, flow, stage, and outcome type.

Example organization-designed observability schema:

```text
realm: partners
provider_alias: partner-oidc
client: learning-web
flow: post-partner-otp
stage: supplemental-authentication
result: challenge-failed
correlation_id: broker-login-example-001
```

These are not default Keycloak event names. When integrating monitoring, match actual events and logs of your deployed version.

### Metrics That Help Evaluate Policy

Track starts, completions, wrong entries, cancellations, and expirations of the extra step; percentage needing enrollment; completion latency; support contacts; and false lockouts.

If enrollment spikes suddenly among existing users, investigate link, credential, flow, or user-source changes. Never disable a protective step solely because it became an observable failure point.

## 11. Mandatory Behavioral Test Matrix

Use a realm, provider, and test accounts controlled by your team. Verify both UI results and conditions received by the application.

| Scenario | What Must Be Verified |
|---|---|
| Linked user with existing OTP | Extra step required when entering via provider and policy demands |
| New user without OTP | Enrollment or rejection per policy, never silently skipped |
| User with multiple methods | Only accepted methods can complete login |
| Wrong OTP entered | No successful login issued through protected branch |
| Extra step cancelled | Does not complete simply because upstream authenticated earlier |
| Session expires mid-flow | Safe restart path exists |
| Multiple code attempts | Rate limits and monitoring take effect per design |
| Keycloak SSO active, opens another client | Session reuse behaves per policy; do not assume Post Flow always runs |
| Upstream SSO only | Returning to Keycloak still enforces extra step per provider policy |
| Login via other provider or local credential | No bypass contrary to overall requirement |
| `prompt=none` requested when interaction needed | Client handles error and switches to proper flow without infinite loop |
| Upstream MFA claim missing or invalid | Does not auto-skip local step outside policy |
| Method removed from account | Enrollment/recovery path still meets requirements |
| Flow changed while old sessions valid | Clear understanding of impact on active sessions/tokens |
| Requests span multiple nodes | Consistent outcome without losing or skipping verification steps |
| Sensitive action hours later | Step-up/recency handled properly when required |

For already-linked users, do not test only new accounts. An enrollment flow placed only in First Login might pass new-user tests while existing unconfigured users bypass that step.

For multi-method setups, test accounts having no methods at all. That is a crucial way to catch skipped conditional branches.

## 12. Design Example from Real-World Requirements

A training portal receives users from a partner IdP. The initial contract only verifies external identity, insufficient for the organization to allow course administration.

The design team decides:

- Regular users access content per assigned roles.
- Logging in via the provider requires an additional factor per organizational policy.
- Users lacking a factor must undergo verified enrollment; never skipped because unconfigured.
- Actions changing admin rights require separate recency and assurance evidence.
- Admin roles are granted by an internal workflow, never inferred from completing OTP.

Post Login Flow handles the post-provider checkpoint. Enrollment policy governs attaching factors. Step-up governs the moment sensitive actions run. Application authorization decides allowed actions. These parts work together, each with its own test criteria.

Learners can evaluate their design with four questions: which login paths run the flow, where do users without credentials go, which success path might bypass the extra step, and what evidence does the application rely on to accept the authentication level? Answering with tested behavior proves the policy actually holds.
