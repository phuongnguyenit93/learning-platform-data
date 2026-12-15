# Testing UI across MFA, recovery, and identity brokering

A login theme may look clean on the password screen yet break when users enter an OTP, open a recovery link, or confirm linking an external account. The screens rarely shown in demos often sit on the most critical journeys: users must prove their identity, regain access, or decide which account is being linked.

Keycloak UI testing must therefore follow flows and states. Success is not just a pixel-accurate screenshot, but users completing the right actions while the system maintains accurate identity, session, and authentication policies. This lesson guides building a test suite; the cases below are practice designs, not test outcomes from a live system.

## 1. Separate three distinct types of outcomes to observe

Each test case should evaluate three independent layers:

| Layer | Question | Example failure |
| --- | --- | --- |
| Presentation and usability | Can users read, understand, and operate controls? | Method-switcher button sits off-screen on mobile |
| Functional state transition | Does the action advance to the right next step? | Continue button drops transaction data and restarts the flow |
| Security outcome | Right identity, auth requirement, and session enforced? | Page claims success, yet app receives the wrong account |

A screenshot cannot prove the latter two layers. Conversely, a successful login does not prove keyboard users can locate and select an alternative method.

When changing only the theme, maintain a baseline configuration using an appropriate built-in Keycloak UI. Running the same cases, data, and policies against both the baseline theme and the custom theme helps isolate faults. If both authentication flow and theme changed in the same run, track both variables instead of attributing every difference to CSS.

Keycloak documentation notes that custom templates may need updates for new releases. Re-run the test suite whenever editing themes, upgrading the server, or changing inherited parts. [Keycloak: Working with themes](https://www.keycloak.org/ui-customization/themes#_creating_a_custom_html_template)

## 2. Lock down configuration and fixtures before writing expectations

Do not start with “every login must prompt for OTP” if the realm uses conditional MFA. Expectations must stem from the configuration approved for the test environment.

Background facts to document:

- Keycloak version, theme version, parent theme, and active theme types.
- Browser flow, required actions, and MFA conditions.
- OTP type, length, acceptance window, and code-reuse policy if supported in your deployment.
- Reset Credentials flow, relevant lifetimes, OTP handling, and post-recovery re-authentication requirements.
- Identity providers, OIDC or SAML protocol, First Login Flow, and post-broker steps if configured.
- Account creation, linking policy, and required profile attributes.
- Supported languages, browsers, devices, and public entry URLs.

A hypothetical fixture set could include:

| Fixture ID | Prepared state | Scenario group |
| --- | --- | --- |
| U-OTP | User with valid OTP enrolled | Valid code, wrong code, switch method |
| U-ENROLL | User required by policy to enroll a method | Enrollment screen and required action |
| U-RECOVER | Local account with a test mailbox | Forgot password, expired link, new password |
| U-BACKUP | Has recovery codes if supported and enabled | Using backup code, already-used code |
| U-LINKED | Already linked to a test IdP identity | Returning broker login |
| U-NEW | IdP identity without existing link or account | First Broker Login |
| U-COLLISION | Local account and external identity with overlapping scenario data | Link verification, link rejection |
| U-DENIED | Not permitted to complete per test policy | Denial branch and messaging |

Use mailboxes, IdPs, and test data controlled by your team. Isolate fixtures between tests that rotate passwords, consume single-use codes, or establish new links. Never let an earlier case mutate credentials and cause unexplained failures in subsequent cases.

Also define initial session state. A “mandatory MFA” case may skip the expected screen if a matching SSO session already exists. Separate cases starting from a clean browser context from cases intentionally testing session reuse; never mix the two preconditions.

## 3. Build matrices by state, not by page name

Each flow group needs success, invalid input, cancellation, and expiration paths. The diagram below is a testing mind map, not every realm's default flow configuration:

```mermaid
flowchart TD
    A[Start from test application] --> B{Configured branch}
    B --> C[Password and MFA]
    B --> D[Recovery]
    B --> E[Identity broker]
    C --> F[Success, wrong code, switch method, timeout]
    D --> G[Email, link, update credential, re-authenticate]
    E --> H[IdP success, cancel, error, first-time link]
    F --> I[Verify identity and session outcome]
    G --> I
    H --> I
```

For each case, specify at least preconditions, actions, and expected outcomes. On failure branches, explicitly state what must *not* happen: for instance, no unintended link created, no new authentication granted without meeting conditions, and no other account's credentials modified.

Avoid anchoring every expectation to a rigid error string or HTTP status if UI copy and versions can vary. What must stay invariant are semantics, valid continuation paths, and security outcomes. Then select specific selectors for automating against that deployment.

## 4. Test configured MFA flows

### Entering and verifying OTP

For U-OTP, test at least these cases:

| Case | Action | Expectation to verify |
| --- | --- | --- |
| MFA-01 | Enter valid password and valid code | Advances cleanly; application receives expected identity upon completion |
| MFA-02 | Enter controlled invalid code | Error shown, user can retry or continue per policy; no new unauthorized auth |
| MFA-03 | Leave blank or enter invalid format | Clear error without losing account or transaction context |
| MFA-04 | Use a code starting with 0 | Input field preserves leading zero rather than altering the code |
| MFA-05 | Use a code outside the acceptance window | Handled per policy; message helps user retry legitimately |
| MFA-06 | Retry code under controlled conditions | Behavior matches the environment's code-reuse policy |

Treat OTP codes as strings in test data because leading zeros are significant. Avoid numeric casts that strip zeros and lead to false conclusions about the UI or server.

For TOTP, generator clock, server clock, and acceptance window determine outcomes. Waiting past one display interval may not push a code outside the full acceptance window. Keycloak's OTP policy also includes settings around code reuse in supported releases; derive expectations from active policy. [OTP policies documentation in Keycloak source](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/authentication/otp-policies.adoc)

Do not submit unlimited bad attempts just to inspect UI behavior. One test may trip brute-force protections and alter preconditions for the next test. Maintain isolated fixtures or reset state in the test environment.

### Enrolling and choosing methods

For U-ENROLL, check instructions, QR code or setup data, first-code verification, completion confirmation, and subsequent sign-in. Closing the page mid-setup should leave state consistent; opening the enrollment screen alone is not proof a credential was registered.

Where multiple methods exist, test switching alternatives via both mouse and keyboard. Disallowed methods must not become shortcuts via stale theme links. Conversely, valid methods must not be obscured by CSS or lose accessible names after icon updates.

For WebAuthn or passkeys, separate browser/device prompts from theme-controlled UI. Test pre-prompt instructions, cancelling the prompt, unavailable devices, and valid recovery paths. Screenshots of the theme cannot replace running on representative browsers and devices.

If Recovery Codes are enabled, test according to active features and version. Keycloak describes them as backup authentication methods whose codes are consumed upon use. Test used codes, related warnings, and instructional text; do not assume every realm shares the same backup configuration. [Keycloak Server Administration Guide: Recovery Codes](https://www.keycloak.org/docs/latest/server_admin/#_recovery-codes)

Never place QR codes, setup secrets, or recovery code lists into public reports. They are credential material even when generated during testing.

## 5. Test recovery across both emails and credential outcomes

Recovery does not end at an “email sent” banner. Follow from the request screen to the mailbox, open the link, complete configured steps, and verify subsequent access.

Keycloak's Reset Credentials flow can configure OTP handling and forced re-authentication after reset. Expectations may differ for local accounts versus externally backed accounts. Avoid one blanket assumption for all users. [Forgot Password documentation in Keycloak source](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/login-settings/forgot-password.adoc?plain=1)

Priority cases:

| Case | Preconditions and action | Key verification points |
| --- | --- | --- |
| REC-01 | U-RECOVER requests and completes valid recovery | Email reaches right recipient and service; credential updates on right account |
| REC-02 | Enter an address without a test account | Copy complies with disclosure policy; no unexpected leakage |
| REC-03 | Open link expired past actual lifetime | State is clear, restart path exists; no unauthorized modification |
| REC-04 | Reopen link after completion | Single-use action cannot repeat outside allowed conditions |
| REC-05 | New password fails password policy | Readable error, preserving non-sensitive state needed to correct it |
| REC-06 | Open email in another browser or device | Matches configured policy; does not assume original session |
| REC-07 | Request multiple emails and open out of order | Verify each action's validity per actual design, without guessing |
| REC-08 | Complete reset for a user with OTP | Reconfiguration step present or absent per active flow |

Do not assume requesting a new email always invalidates all previous links. Check your deployment's actual mechanism and policy. Likewise, never treat a hardcoded duration in translation copy as proof of actual link validity.

For local password accounts, test post-reset that the new password works and the old password no longer authenticates. Start without an existing SSO session masking the password check. If MFA or required actions follow reset, the happy path must continue to the final destination.

For accounts backed by an external IdP, do not write cases expecting Keycloak to change the IdP's password unless the architecture supports that. Tests must reflect where credentials live and corresponding support paths.

Inspect email content in HTML and plain text, with images blocked, and on narrow screens. Service name, guidance, and primary actions must remain understandable. When archiving evidence, redact URLs carrying action tokens and unnecessary identifiers.

## 6. Test identity brokering across the link lifecycle

Identity brokering adds another system and session state to the journey. Distinguish already-linked identities from first-time IdP sign-ins. Keycloak uses First Login Flow for initial logins; automatic account creation or linking depends on configuration. Official docs warn against automatic linking when external claims lack sufficient trust. [Keycloak Server Administration Guide: First Login Flow](https://www.keycloak.org/docs/latest/server_admin/#_identity_broker_first_login)

For the hypothetical environment, define these cases:

| Case | Scenario | Result to check |
| --- | --- | --- |
| BRO-01 | U-LINKED signs in via valid IdP | Returns to right application as the exact linked Keycloak account |
| BRO-02 | U-NEW signs in for the first time | Profile review or account creation steps follow policy |
| BRO-03 | Overlapping email or name per scenario | Verification or rejection enforced per config; never link merely because UI suggests match |
| BRO-04 | User cancels at the IdP | Clear cancellation state; retry path available; no unwanted link created |
| BRO-05 | IdP returns an error in controlled environment | Appropriate notice, no technical secrets leaked, no infinite redirect loop |
| BRO-06 | Missing required profile attributes | Form renders needed fields, inline errors align, valid submission succeeds |
| BRO-07 | Replay callback step or use expired transaction | No new auth or unauthorized link created; clear restart path |
| BRO-08 | IdP disallowed or disabled in scenario | Old button or stale link cannot become a valid entry path |

In BRO-03, verify observable identity records or identifiers, not merely display names. Two accounts can share names or look similar while representing distinct identities. Expectations must state which account is linked, which IdP, and what must remain unchanged if verification fails.

Buttons like “continue,” “confirm,” or “link” must reflect true effects. Do not let a generic branded label blur the distinction between creating a new account and attaching an external identity to an existing account.

For third-party managed IdPs, separate what can be automated from what requires partner sandboxes. Do not blame Keycloak CSS for dialogs or pages hosted on the IdP's domain. Still verify whether handoffs between the two systems remain intelligible and return to the right context.

## 7. Test combined flows

Isolated tests do not cover interactions where brokering and additional authentication appear together. Systems may require post-IdP steps, profile reviews, or extra credentials. Base expectations on finalized policy rather than assuming “IdP login finished everything.”

Example combined case:

```text
Preconditions:
  U-LINKED is linked to the test IdP.
  Test policy requires an extra step inside Keycloak.
  Browser starts without a session satisfying that requirement.

Actions:
  Start from the application.
  Select the IdP and authenticate at the IdP.
  Return to Keycloak.
  Submit invalid input at the extra step, then valid input.

Expectations:
  Extra step is not bypassed by the theme.
  Invalid input does not complete a new authentication.
  Valid input delivers the right account to the right application.
  Errors and valid choices remain operable.
```

Another case might be first-time broker login requiring a profile update followed by a required action. Testing only whether the IdP button redirects back to Keycloak misses templates rendered downstream.

Similarly, test recovery followed by method reconfiguration if required by the flow. Such sequences are especially valuable when themes override templates, because bugs often emerge only in rare step combinations.

## 8. Test session context, tabs, and timing

Authentication UIs operate on stateful transactions with lifecycles. Include scenarios for:

- Opening two sign-ins in separate tabs and completing them in different orders.
- Using browser Back or reload after submitting a step.
- Letting a transaction expire, then continuing from the open page.
- Closing mid-flow and restarting from the application.
- Retaining an IdP session while restarting the Keycloak session, if supported.

Do not expect every scenario to show the exact same error screen. Ensure accounts are never mixed up, results never attach to mismatched transactions, and users always have a clear way to restart.

For failure tests, use “no session” precisely. A browser might hold an earlier session. If proving an invalid code does not create a new authentication, use a clean context or observe before/after state; never conclude success/failure merely because the app still works via an old session.

Control time in test environments using prepared methods. Shifting clocks in production to test expiration is an unrelated operational scope unnecessary for UI testing. Document how expired fixtures are produced so tests stay reproducible.

## 9. Include accessibility, localization, and devices alongside flows

Every priority flow must be exercised via keyboard and representative display settings. Check focus after errors, field labels, icon-only button names, tab order, and readability under zoom.

For password managers and verification codes, test autofill and paste within supported capabilities. A theme script blocking paste to enforce manual entry can strip users of essential assistance. WCAG's Accessible Authentication guidance explains the role of password managers and copy/paste in reducing cognitive burden. [W3C: Accessible Authentication Minimum](https://www.w3.org/WAI/WCAG22/Understanding/accessible-authentication-minimum.html)

Localization must also be tested on error branches. A translation covering the login button but missing broker errors can still trap users. Test long error strings, long usernames, and diacritics; never accept clipped critical errors simply because sample screenshots used short strings.

If light/dark modes or mobile layouts are supported, pick tough states: errors below the OTP field, method selection lists, profile review pages, and expired-link notices. Do not merely screenshot the initial login screen at every viewport size.

Also test CSS and image assets with normal caching enabled. A new theme build can look complete locally yet lack assets on a cluster node or on an unvisited state. This covers deployment compatibility within UI testing.

## 10. Automate what produces observable outcomes

Automate deterministic steps such as input entry, step confirmation, reading mail from test mailboxes, and checking the identity received by the application. Prefer role- and accessible-name-based locators where suitable; minimize reliance on absolute coordinates or long decorative CSS class chains.

The pseudocode below illustrates the approach, not a specific library's API:

```text
fixture = create_test_account_with_otp()
browser = create_clean_browser_context()

start_login_from_app(browser)
submit_first_step_credentials(fixture)
wait_for_mfa_step_by_state()

enter_controlled_wrong_code()
assert_error_readable_and_correctable()
assert_no_new_auth_completed()

enter_valid_code_per_policy(fixture)
wait_for_redirect_to_app()
assert_received_identity_is(fixture.expected_id)
```

Never start tests by pasting stale `login-actions` or callback URLs from a prior run. Initiate valid sign-in requests from the application and follow current transaction links and forms. This keeps tests grounded in real journeys and avoids brittle short-lived tokens.

Wait on meaningful state—such as the MFA step appearing or the specific task's email arriving—rather than hardcoded multi-second sleeps across environments. Match emails to recipients and test cases; never grab “the latest email” in a shared inbox and click blindly.

Never blindly retry actions that consume codes, rotate passwords, or create links. Retries may execute against mutated state and mask the original failure. Know whether the prior attempt completed, or reset test fixtures cleanly.

Some checks still require manual verification or representative hardware: screen reader experience, live WebAuthn dialogs, and human comprehension of link confirmations. Automation should trim repetitive work while keeping uncovered areas explicit.

## 11. Write reproducible reports and release decisions

UI bugs should be filed with enough details for others to reach the exact state:

```yaml
caseId: BRO-03
keycloakVersion: target-release
customThemeRevision: theme-r17
flowRevision: broker-flow-r3
identityFixture: U-COLLISION
browserContext: clean-no-sso
locale: vi
steps:
  - Start from test application
  - Select test IdP
  - Complete identity auth with overlapping data
expected: Display and enforce verification step per approved policy
observed: Describe actual output observed after execution
```

The sample above is an illustrative report template, not a Keycloak configuration file, and records no real bug. When using it, add observable identity outcomes, credential or link states, and secret-redacted evidence.

For blocked tests, note the exact reason such as unavailable hardware or unready test IdP. Never mark a case passed just because the first screen rendered. For failures, classify impact accurately: blocking task completion, misrepresenting action consequences, misassigning identity, or producing policy-violating outcomes must be prioritized by real severity.

During upgrades, Keycloak documentation advises reviewing customized templates, messages, and stylesheets against upstream changes. Prioritize test cases covering overridden areas and active flows. [Keycloak Upgrading Guide: Migrating themes](https://www.keycloak.org/docs/latest/upgrading/#_migrating_themes)

## 12. Synthesis exercise

A new theme passes the password login test. During staging rollout, the MFA method-switch button is clipped on mobile, the page opened from an expired email shows only an English notice, and the broker confirmation label fails to clarify which account is being linked.

Design a minimal test suite that would catch all three issues prior to release. Include fixtures, session states, actions, usability criteria, and security outcomes for each case. Add one baseline comparison case using the built-in server theme, one combined broker-plus-extra-step case, and a method for storing evidence without secrets or tokens.

Learners complete this lesson when they can turn “login UI testing” into a structured journey suite with clear expectations across MFA, recovery, and brokering. The suite must verify users can operate controls, flows finish properly, and identities never get confused, while explicitly documenting any untested gaps rather than extrapolating from one successful screen.