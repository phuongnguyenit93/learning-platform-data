# Remember Me and Its Impact on Session Duration

Remember Me in Keycloak enables designing an experience that persists login across browser restarts by combining cookies with appropriate SSO lifetime policies. It is not a mechanism for storing passwords for applications to read back, does not automatically grant offline access, and does not make access tokens infinite.

When enabling this feature, both layers must be understood: **what state the browser still holds** and **whether Keycloak still accepts that session**. A long-lived cookie cannot substitute for a user session that has expired or been terminated on the server.

This lesson belongs to the **Tokens and Sessions** chapter, focusing on Remember Me, SSO timeouts, and returning-login experience. The content applies to centralized identity platforms and diverse applications, independent of language or security framework.

## 1. What Does Remember Me Change?

In a login flow supporting the feature, the user can choose to stay signed in. Keycloak may use a more persistent cookie across browser close/reopen cycles and apply the Remember Me session policy if configured.

Conceptual comparison:

| Context | Typical expectation | What still must be checked |
|---|---|---|
| Remember Me not selected | Uses normal session policy, cookies per configured behavior | Server-side session, cookies, and browser session restoration behavior |
| Remember Me selected | Can preserve SSO context across browser restarts within permitted limits | Cookie still valid, user session not expired, policies still met |
| User session terminated | Cannot continue using that SSO session | Applications or other IdPs may still retain separate state |

Do not promise that closing the browser will always log out completely when Remember Me is unchecked. Browsers can restore sessions, and applications hold their own cookies. Closing a window is not a reliable logout protocol.

## 2. Both Conditions Must Be Valid Together

For a session to be reused as designed, both are required:

```text
Browser sends appropriate state/cookie
                     +
Keycloak still accepts the user session and related conditions
```

If the cookie is cleared, Keycloak may not recognize the same context via the browser. If the user session has expired or been terminated, keeping an old cookie does not bring the session back to life.

```mermaid
flowchart TD
    O[Reopen application] --> R[Application requests authentication per design]
    R --> C{Appropriate browser state present?}
    C -->|No| I[Enter required authentication flow]
    C -->|Yes| S{Keycloak session still valid?}
    S -->|No| I
    S -->|Yes| P{Meets client and policy requirements?}
    P -->|No| I
    P -->|Yes| A[Continue SSO per protocol]
```

This is a conceptual model. Clients also maintain their own sessions and decide when to contact Keycloak again.

## 3. SSO Idle and SSO Max Have Distinct Roles

### 3.1. SSO Session Idle

Idle is the inactivity limit based on how Keycloak records session activity. If the session is not updated within the allowed interval, it can no longer be continued per policy.

Do not equate UI activity with IAM activity. A user may read documents inside an application for a long time without the application calling Keycloak in a way that updates the session.

### 3.2. SSO Session Max

Max is the total lifetime limit of the user session per policy. Even with steady activity, a session should not be understood as continuing past all maximum limits.

### 3.3. Two settings dedicated to Remember Me

A realm may provide:

- SSO Session Idle Remember Me.
- SSO Session Max Remember Me.

They allow separate policies for sessions established with Remember Me selected. Check your version's documentation for unset or zero values; never assume `0` means unlimited. A configuration may fall back to standard values when no specific override is set.

Persistent cookies and longer timeouts are related components, not a single unified number. Session continuation behavior must be verified on both browser and server.

## 4. Lifetime Policy Example

Suppose an organization chooses illustrative values:

```text
Standard session:
  SSO idle: 30 minutes
  SSO max: 8 hours

Remember Me session:
  SSO idle: 7 days
  SSO max: 30 days
```

These numbers are examples to illustrate mechanics, not recommendations for every system.

### 4.1. No activity beyond the idle limit

A user selects Remember Me, then produces no counted activity for longer than the idle interval. The cookie may remain on the device, yet the session will not continue to be accepted beyond server limits.

### 4.2. Steady activity

If valid activity continuously updates the session, idle may not expire. However, max still caps total lifecycle per policy.

Do not interpret `7-day idle` as guaranteeing logout on the exact seventh day from login. Idle tracks counted activity, whereas max tracks the session's maximum lifecycle.

### 4.3. Do not promise second-exact timing from a diagram

Observed timing also depends on check mechanisms, caches, flows, and version behavior. Use practical thresholds and test criteria instead of inferring exact second-level guarantees from a configuration table.

## 5. Configuring in Keycloak

### 5.1. Enabling the option on the login screen

In realm configuration, enable Remember Me if policy allows. Flows and themes must display and process the corresponding selection.

Do not assume every authentication method, custom theme, or external IdP flow delivers the same experience as a local login form. Verify how the selection carries into actual session outcomes.

### 5.2. Setting timeouts according to purpose

Define standard lifetimes and Remember Me lifetimes, while cross-checking client session timeouts and application-specific sessions.

Example partial realm representation in a structure supported by a given version:

```json
{
  "rememberMe": true,
  "ssoSessionIdleTimeout": 1800,
  "ssoSessionMaxLifespan": 28800,
  "ssoSessionIdleTimeoutRememberMe": 604800,
  "ssoSessionMaxLifespanRememberMe": 2592000
}
```

Duration values in the example are in seconds. This snippet illustrates the relevant fields, not a full realm configuration to overwrite onto a live system.

Automation tooling must understand API/tool update semantics and read back configuration after changes. Do not assume a condensed payload always has field-by-field patch semantics.

### 5.3. Checking impact on existing sessions

Changing policy or disabling the checkbox is not an operation that logs out all users. Impact on existing sessions must be confirmed for your version and operational design.

If the requirement is to terminate current sessions, run a dedicated session-termination task with a defined scope rather than merely flipping a UI setting.

## 6. Remember Me Does Not Directly Extend Every Token Lifetime

### 6.1. Access tokens

Access tokens have lifetimes issued per token policy and related bounds. Remember Me must not be treated as a switch that turns short-lived access tokens into week-long credentials.

A long SSO session can allow the client to keep receiving new tokens when conditions are met, while each individual access token keeps its own lifecycle.

```text
SSO session can persist per policy
├── access token 1
├── access token 2
└── access token 3
```

A single access token does not have its lifetime extended just because the user checked Remember Me.

### 6.2. Refresh tokens

Refresh capability depends on flow, session, client, lifetimes, and refresh policy. Remember Me may relate to the underlying session lifecycle, yet it does not remove refresh token constraints.

Clients must still update tokens per rotation/reuse policy if configured, protect tokens, and handle inability to refresh.

### 6.3. Offline access

Remember Me does not automatically grant `offline_access` or create offline tokens. Offline access is a distinct capability with its own policies, lifetimes, and revocation.

If a system uses both, verify both Remember Me online sessions and offline sessions instead of assuming ending one terminates all background access.

## 7. Remember Me Does Not Control the Application's Own Session

A backend may issue a session cookie that lasts only for the browser session, even if the user selected Remember Me in Keycloak. Upon reopening the application:

1. The application cookie is gone or invalid.
2. The application initiates a new authorization request.
3. Keycloak can reuse the still-valid Remember Me session.
4. The application re-establishes its session per protocol.

Users may observe quick re-entry without typing a password, yet that does not mean the old application cookie lived the whole time.

Conversely, an application maintaining its own long-lived cookie can appear logged in even after Keycloak's session has expired. Verify when the application contacts IAM and how it handles outcomes.

| State | Decided automatically by Keycloak Remember Me? |
|---|---|
| Persistent vs. short-lived app cookie | No |
| App session idle/max | No |
| Token stored on frontend or backend | No |
| SSO session per Remember Me choice and policy | Directly related |
| Permissions on a resource | No |

## 8. A Restored Session Does Not Mean Authentication Just Happened

A still-valid user session can allow logging into a client without re-entering credentials. That does not prove the active user authenticated within the past few minutes.

For sensitive actions—such as changing authentication methods, exporting data, or approving transactions—the system may need:

- Recent authentication requirements per policy.
- Appropriate authentication level or configured step-up.
- Verification of corresponding OIDC results at the client.

Mechanisms such as requesting authentication age via `max_age` or requiring an authentication level must be implemented and tested against real Keycloak/IdP behavior. Simply seeing a consent screen or reopening the app does not substitute for fresh authentication.

With external IdPs, also inspect how upstream handles authentication requests. Never guarantee that users will definitely re-enter passwords across every source based solely on one client parameter.

Remember Me can improve convenience for routine access while sensitive operations remain protected by dedicated conditions.

## 9. Shared Devices and What Can Users Choose?

Long-lived session options are more suitable when users understand what device they are using. On public kiosks or shared machines, persistent sessions can allow the next user to benefit from leftover state if proper safeguards are lacking.

The UI can state this clearly:

```text
Stay signed in on this browser per organization policy.
Only use on devices you control.
```

Copy must match actual behavior. Never call Remember Me `Save password` if the system does not do that. Never promise `Stay signed in forever` when idle/max limits exist.

The organization must decide whether to offer this option in each context, what its default value should be, and what logout actions are provided. Custom themes must preserve accurate semantics and never pre-check the option contrary to policy intent.

## 10. Logout Remains a Separate Action

Selecting Remember Me must not be understood as bypassing explicit logout. When a user signs out, the product must clarify whether it is:

- Clearing the application's local session.
- Ending the associated SSO context.
- Logging out all sessions of the account within required scope.
- Revoking other access capabilities if policy demands.

If only the application cookie is cleared, a Remember Me session in Keycloak can still support quick re-login. This is not necessarily a persistent-cookie bug; the product may simply perform local logout while describing it inaccurately.

Ending SSO also does not rewrite already issued JWTs. Local-verifying APIs need appropriate expiration/revocation mechanisms to meet access-termination requirements.

When a device is lost or an account shows signs of unauthorized use, handle affected sessions per procedure. Disabling Remember Me for future logins does not perform that cleanup retroactively.

## 11. Multiple Devices and External IdPs

### 11.1. A choice in one context does not represent all devices

An account can have multiple user sessions. A user checking Remember Me on a laptop must not be assumed to place every phone and browser in the same state.

During review, examine individual sessions, timestamps, and contexts. Device labels or IP addresses are supporting clues only, not definitive hardware identifiers.

### 11.2. IdPs maintain their own cookies

In identity brokering, Keycloak and an external IdP may both hold sessions. Even if one layer no longer remembers the user, the other may make subsequent authentication quick per policy.

Distinguish:

```text
Application session
Keycloak session
External IdP session
```

Keycloak Remember Me does not alter the IdP's cookie policy or guarantee upstream logout. Test the full chain before writing user guidance.

### 11.3. Native apps and system browsers

Native apps may use the system browser to sign in, so browser state affects subsequent authentication experiences. Tokens stored inside the native app follow their own lifecycle.

Do not infer from a mobile app still refreshing tokens that the browser's Remember Me cookie definitely still exists, or vice versa.

## 12. Risks and Operational Decisions

Longer policies increase convenience duration while also increasing the window during which a browser context can be reused if the device is unprotected.

Evaluate per application:

| Factor | Policy implication |
|---|---|
| Sensitive data and actions | May need recent authentication/step-up per action |
| Shared devices | Needs appropriate UX and options to prevent unintended persistence |
| User ability to manage sessions | Support viewing/ending sessions per provided functionality |
| Device and browser controls | Affects trustworthiness of persistent sessions |
| Offline access or background jobs | Govern separately; do not conflate with Remember Me |
| IdP integration | Inspect upstream session policies as well |

There is no universal number of days suitable for every realm. Decisions must align with product goals, protection levels, and practical revocation capabilities.

## 13. Observability and Diagnostics

When a user reports `checked remember me but still had to log in`, verify:

1. Was the option actually applied by the flow/theme?
2. Were cookies cleared or restricted by the browser?
3. Did the browser profile, private window, or device change?
4. Did the user session hit idle/max or get terminated?
5. Did the client request fresh authentication or a different authentication level?
6. Is the application referring to a local session rather than SSO?
7. Does an external IdP have its own policies or interaction requirements?

When a user reports `turned off remember me but still got right back in upon reopening`, check application cookies/sessions, browser session restoration, active SSO, and IdP sessions. Do not jump to concluding Keycloak saved the password.

Logs should record sufficient metadata for correlation without logging cookies, tokens, or credentials. Timestamps and session types must be interpreted accurately per the version's representation.

## 14. Policy Test Matrix

| Scenario | What to confirm |
|---|---|
| Login without Remember Me | Uses standard policy per configuration |
| Login with Remember Me | Session state and cookies match choice/policy |
| Close/reopen browser | Real behavior, accounting for browser session restore |
| Exceed idle without counted activity | Session does not continue beyond policy |
| Periodic activity before idle | Updates only on interactions Keycloak actually records |
| Reach SSO max | Activity does not extend lifetime infinitely |
| Client session expires before SSO | Distinguish refreshing old state from new auth using SSO |
| App cookie expires while SSO remains | Can re-establish app session via proper flow |
| Require recent authentication | Do not treat old Remember Me session as just-authenticated |
| Local logout vs. SSO logout | Each operation has clear scope |
| Account across multiple devices | Do not confuse one session with the entire account |
| Offline access / external IdP present | Test each layer independently |

Timeout tests should use a test realm with short intervals, recording actual activity that occurs. Do not merely leave an idle screen open to deduce the entire session update mechanism.

## 15. Hands-On Lab

In a test environment:

1. Enable Remember Me and set standard idle/max distinct from Remember Me idle/max.
2. Log in across two browser contexts, one selecting the option and one not.
3. Inspect session state with supported tools, never copying real cookies into documentation.
4. Close/reopen browsers and retest, explicitly noting browser session-restore settings.
5. Leave one session without IAM activity and keep another active with valid periodic interactions.
6. Test past the lab environment's idle limit and past its max limit.
7. Perform local application logout and reopen; then test SSO logout per configuration.
8. Inspect an access token issued before logout to distinguish token lifecycle from session lifecycle.

The target outcome is explaining which convenience comes from which cookie, which limits each server enforces, and when re-authentication is required. Remember Me provides value when users understand their choice and the system still upholds session, permission, and revocation boundaries as designed.