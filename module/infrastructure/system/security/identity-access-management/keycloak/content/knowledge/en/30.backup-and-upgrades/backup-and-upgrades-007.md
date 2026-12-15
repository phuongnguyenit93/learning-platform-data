# Testing Clients, Flows, Mappers, Federation, and Themes

After restoring or upgrading Keycloak, a single successful login does not prove the identity platform works properly. A client might receive a token lacking permissions; a flow might silently bypass MFA; a mapper might leak sensitive attributes into the wrong token type; an external user store might work for cached accounts while failing for new users; a theme might hide account recovery actions.

Regression testing must verify five components and the relationships between them:

```text
Client sends user into a flow
→ flow authenticates or brokers identity
→ federation supplies user data if configured
→ mapper shapes data for the application
→ theme renders the steps the user must complete
```

This is a conceptual model; exact interaction order depends on the active flow. The goal is confirming both **usability** and **correct security decisions** for all connected applications regardless of language or framework.

## 1. Define What Must Stay Unchanged

Before writing test cases, describe the current contract via observable behavior. Example:

> Client `customer-web` lets email-verified users log in via authorization code with PKCE. Operations users must complete MFA. APIs accept only access tokens intended for them and permit admin actions only with appropriate permissions.

This contract spans multiple components. A config export shows components exist, yet does not prove they cooperate properly.

Distinguish three change categories:

- **Behavior must stay intact:** e.g., users lacking a role are still denied admin operations.
- **Behavior intentionally changed:** e.g., enforcing MFA for a user group; test expectations must update per approved decision.
- **Undetermined:** must be investigated before concluding the new result is right.

Never edit test expectations merely because a new version returns a different result. First verify whether it is a supported change, an intentional security enhancement, or a misconfiguration.

## 2. Prepare Environment and Test Data

### 2.1. Use a Traceable Deployment Bundle

Record Keycloak version, database version, enabled features, deployment config, realms/clients, themes, and relevant extensions. When testing post-restore, add the backup reference and recovered data point.

Every report must answer: "Which exact deployment bundle produced this result?" Environment labels like `staging` are insufficient because contents can drift between runs.

Different Keycloak versions may alter the admin console, flow config, mappers, session handling, or federation capabilities. Exact field names and steps must be confirmed for the running version; test plans should anchor on behavior and evidence.

### 2.2. Isolate External Side Effects

When restoring real data into a drill environment, lock down outbound paths before startup:

- Do not send emails, SMS, or webhooks to real users.
- Prevent sync jobs from writing changes back to production user directories unexpectedly.
- Keep test clients out of live application traffic paths.
- Restrict who can access restored data, tokens, and personal info.
- Configure test IdPs, LDAPs, and notification sinks where needed.

An isolated environment must still represent hostnames, TLS, proxies, cookies, and tested dependencies adequately. If altering them for testing, note those result limitations clearly.

### 2.3. Build a Representative User Set

| Fixture | Characteristics | Risks to Test |
|---|---|---|
| Regular user | Enabled, minimal profile data | Baseline login and least privilege |
| Disabled user | Valid credentials, account locked | Must not log in solely on correct password |
| Unverified-email user | Has email, verification incomplete | Required actions and related flows |
| MFA-enrolled user | Has policy-compliant MFA factor | Second-factor prompt and error handling |
| Unenrolled MFA user | In a group requiring MFA | Proper forced enrollment with no bypass |
| Multi-group/role user | Direct and inherited representative permissions | Mappers and effective permissions |
| Unprivileged user | Can log in, lacks target role | Rejection at application/API |
| Federated user | From active LDAP or external user store | Lookup, sync, and account status |
| External IdP user | Linked or first-time login | Broker flow and account linking |
| Cross-tenant pair | Similar names/emails if policy allows | No identity or permission bleed across tenants |

Do not use an admin account for every test. Do not share one account across parallel cases that alter passwords, MFA, or session states; tests will interfere with one another.

Test credentials must come from a secret store or proper provisioning mechanism. Reports should record only fixture IDs and outcomes—never passwords, MFA codes, tokens, or active recovery links.

## 3. Testing Clients: The Contract Between Apps and Keycloak

Clients define how applications interact with the identity platform. Check both configuration and actual behavior from the application side.

### 3.1. Group by Usage Pattern

Categorize clients by traits rather than picking randomly:

- Browser or native apps using authorization code and PKCE.
- Applications authenticating via registered client authentication methods.
- Automated services using organization-approved token grant flows.
- SAML service providers.
- Clients with special scope, audience, logout, or long-lived session requirements.

Do not test flows the system does not use. Legacy or high-risk flows still active must be tested per transition plan; never enable them merely to simplify test automation.

### 3.2. Minimum Client Matrix

| Case | Action | Expected Outcome |
|---|---|---|
| C01 | Log in with valid client and redirect URI | Returns result to right app; no code/token leakage elsewhere |
| C02 | Supply disallowed redirect URI | Request safely rejected |
| C03 | Exchange code with valid PKCE verifier | Succeeds per client policy |
| C04 | Exchange code with wrong verifier, expired, or reused code | Rejected |
| C05 | Authenticate client with valid secret/key/method | Only legitimate client receives allowed result |
| C06 | Supply wrong client credentials or unregistered auth method | Rejected; no silent downgrade of auth requirements |
| C07 | Request allowed scopes and out-of-policy scopes | Granted scopes and permissions obey configuration |
| C08 | Refresh and logout per app's active flow | Session/token states match contract |
| C09 | App/API receives wrong issuer, audience, or signature | Consumer rejects per policy |
| C10 | Run over live hostname, proxy, and TLS | Discovery, callbacks, and cookies work properly |

Application-side tests are mandatory whenever access decisions happen inside the application. Keycloak issuing a valid token does not prove the API validates it properly.

### 3.3. For SAML Clients

Check both Keycloak and service provider sides:

- Login across supported and used initiation directions.
- Entity ID, ACS URL, bindings, and audience match contract.
- NameID and attributes map to the right user.
- Signatures, certificates, encryption if used, and time bounds validate.
- Assertions or responses with invalid constraints are rejected by design.
- Federated logout if committed.

If metadata or certificates change, confirm the service provider ingested the update. Never conclude solely from Keycloak's metadata endpoint looking right.

## 4. Testing Flows: Are Auth Decisions Still Sound?

Authentication flows define steps and conditions of authentication. In environments with custom flows, "every execution exists" is insufficient: order, requirement levels, and conditional branches govern what paths can execute.

### 4.1. Inspect Structure Before Running

Document flows bound to each function and representative client:

- Browser login and any per-client overrides.
- Registration, credential reset, and required actions.
- First broker login and post-link flows if any.
- Conditional branches, such as MFA status or step-up auth triggers.

Compare structure semantically. Pay close attention to required, alternative, conditional, or disabled executions per version capabilities. A small change in a parent subflow can silently skip an entire MFA branch.

### 4.2. Use Decision Tables for MFA

Example organization-defined expectation table:

| User | Scenario | Expected Result |
|---|---|---|
| Has MFA | Normal login | Prompts for and verifies factor per policy |
| Mandatory group, lacks MFA | First login | Enters MFA enrollment before completing MFA-protected access |
| Has MFA | Wrong code or canceled prompt | Denied access requiring MFA completion |
| Has MFA | Accessing step-up protected action | Re-evaluates condition and executes required step |
| No MFA, non-mandatory group | Standard flow | Behaves per agreed policy |

If apps enforce authentication levels, test both Keycloak and app-side enforcement. Displaying an MFA screen does not prove tokens or sessions carry the required auth context.

For browser-, device-, or security-key-dependent methods, run across representative browsers and devices. Automation cannot fully substitute for human checks on hardware-bound interactions.

### 4.3. Test Error and Recovery Branches

Key scenarios include:

- Wrong password, wrong MFA, and disabled account.
- Page timeout, session expiry, or reused action links.
- Browser back button, page reload, multi-tab login, or cancel-and-retry.
- Password reset and completing required actions.
- User with an existing session accessing a client with stricter requirements.
- Federated user when external IdP fails or returns non-compliant data.

Test brute-force protections in a controlled environment with dedicated fixtures and clear bounds. Never hammer real accounts and cause lockouts or pollute production alerts.

A flow error should never trap users in infinite loops or silently fall back to weaker paths. Messages should guide safe recovery without over-disclosing account existence or status.

## 5. Testing Mappers: Right Data, Right Place, Right Permissions

Mappers turn identity data into claims, attributes, or protocol payloads. Mappers exist across multiple layers; before testing, identify whether a mapper targets tokens, SAML assertions, external IdP broker data, or federation stores.

### 5.1. Define an Output Contract

For each critical mapper, document:

- Source data: user attribute, role, group, or external source.
- Applicability: client, scope, user group, or related config.
- Target output: access token, ID token, UserInfo, SAML attribute, or user record.
- Name, type, and shape: string, number, boolean, array, or designed structure.
- Behavior when source is empty, missing, multi-valued, or invalid.
- Sensitivity level and justification for issuing that field.

Never assume a claim must appear in every output. Data needed by an API may not belong in an ID token; profile fields needed by one app should not automatically be issued to another.

### 5.2. Mapper Test Matrix

| Case | Input Data | What to Confirm |
|---|---|---|
| M01 | Valid single value | Field name and data type match |
| M02 | Multi-valued | No dropped values or unexpected type coercion |
| M03 | Missing or empty | Omitted, emitted empty, or rejected per contract |
| M04 | Unicode and special characters | Properly encoded; never interpreted as executable content |
| M05 | Direct and inherited roles/groups | Effective permissions match design |
| M06 | Client lacks corresponding scope | Does not receive out-of-policy data or permissions |
| M07 | Two tenants sharing attribute names | No cross-tenant data leakage |
| M08 | Long values or many groups | Stays within real token, proxy, and app size limits |

Test both **what must be present** and **what must be absent**. A token carrying accurate roles while leaking sensitive internal attributes is still a failure.

### 5.3. Compare Tokens and Assertions Semantically

Do not compare raw before/after token strings. Timestamps, IDs, signatures, and field ordering validly differ.

Recommended procedure:

1. Verify signature and trust source using controlled test tooling.
2. Read payload or assertion in a secure environment.
3. Normalize dynamic fields per defined rules.
4. Compare field names, types, critical values, and required omissions.
5. Execute an operation at the app/API that actually relies on those fields for access decisions.

Do not skip an entire permission block simply because order may vary. Compare role sets semantically while still checking for extra or missing roles.

### 5.4. Verify Where Claims Are Consumed

Suppose a mapper emits `department` cleanly as a string, yet the app treats any non-empty value as admin privilege. Mapper unit checks pass while the system remains broken.

For permission-bearing claims, run end-to-end cases:

```text
Unprivileged user
→ logs in successfully
→ token contains no unintended admin permissions
→ admin API denies request
```

The matching privileged case must succeed. That pair detects both under-provisioning and over-privileging.

## 6. Testing Federation: Is External Data Still Interpreted Correctly?

### 6.1. Distinguish Two Integration Patterns

**User federation** typically refers to Keycloak connecting to an external user directory like LDAP, with lookup, import, or sync per config. **Identity brokering** delegates authentication to an external IdP over OIDC or SAML and processes the returned identity.

Both can coexist yet require distinct tests. Successful external IdP login does not prove LDAP sync works, and vice versa.

### 6.2. For User Stores Like LDAP

Test matching your actual deployment model:

| Group | Representative Test Cases |
|---|---|
| Connectivity | TLS, certificates, bind account, timeouts, connection failures |
| User lookup | Username, policy case-sensitivity, search attributes |
| New users | Users never logged in or not yet imported to Keycloak |
| Existing users | Imported accounts or cached data per config |
| Status | Locked, disabled, or deleted accounts at the source |
| Attributes | Email, full name, immutable ID, and custom attributes |
| Groups/roles | Membership mapping, nested groups if used, handling updates |
| Sync | Initial sync, incremental updates, error reporting |
| Write-back | Test only if enabled and strictly against test directories |
| Source outage | Login and admin behavior when external store is unreachable |

Caches or imported records can mask connectivity failures: existing users log in while new users cannot be found. Always include both old and new user fixtures.

Behavior during source unavailability must match active config and policy. Never assume every account keeps working or every account gets blocked identically.

### 6.3. For External OIDC/SAML IdPs

Test at minimum:

- Previously linked user logs back into the right account.
- New user completes the expected first broker login flow.
- Canceled login or IdP error response is handled safely.
- Missing or altered attributes map per contract.
- Matching email or username with an existing account does not trigger unauthorized auto-linking.
- MFA or auth-level claims from the IdP are handled properly if relied upon.
- Logout and session state across both sides match committed features.

Identical emails alone do not prove two identities belong to the same person. Account-linking tests must enforce ownership verification and defined trust policies.

### 6.4. Do Not Test Only Immediately After Sync

Some bugs surface only on the next sync, on token refresh, when cached entries expire, or when attributes change upstream. Run state-transition sequences, e.g.:

```text
User logs in initially
→ external store changes group membership
→ scheduled/triggered update runs per config
→ user logs in or fetches fresh token per plan
→ verify permissions are granted/revoked accurately
```

If an old access token remains valid, applications may still see old permissions by design. Distinguish user-record update time, fresh token issuance time, and when APIs stop accepting old tokens.

## 7. Testing Themes: UI Is Part of the Security Flow

Themes are more than colors and logos. A theme can look clean yet drop a required form field, submit to an outdated endpoint, or prevent users from completing MFA and account recovery.

### 7.1. Check Every Critical Page

Pages to check depend on active features and typically include:

- Login and identity provider selection.
- Registration and email verification if enabled.
- MFA challenge and enrollment.
- Password change and reset.
- User required actions.
- Consent prompts if used.
- Error, session-expired, cancel, and logout pages.
- Transactional emails and action links.

Error-branch pages are often overlooked before upgrades. Yet they determine whether users self-recover or flood support.

### 7.2. Functional, Accessibility, and Device Checks

| Angle | What to Confirm |
|---|---|
| Forms | Required fields, field names, hidden inputs, and form action match target release |
| Navigation | Continue, back, cancel, try-another-method, and support links work |
| Keyboard | Focus order, form submission, and mouse-free operation |
| Labels and errors | Labels bound to fields; clear errors not relying solely on color |
| Screen readers | Meaningful content and dynamic states are announced |
| Mobile | No obscured buttons, horizontal overflow, or clipped inputs |
| Localization | Vietnamese text, diacritics, long strings, and fallback locales render cleanly |
| Password managers | Credential fields work per policy |
| Browsers/devices | Cookies, redirects, and device authenticators function |

Screenshot diffs catch layout shifts yet miss broken form submissions or unfocusable buttons. Combine visual checks, browser interactions, and functional tests.

### 7.3. Theme Security Checks

Watch for:

- Displayed data from users or IdPs is properly escaped and never executes as code.
- Themes do not leak passwords, tokens, MFA codes, or secret links to logs, external URLs, or unauthorized analytics.
- Scripts, stylesheets, and external resources comply with content security policy and trust rules.
- Forms preserve platform-provided protections matching the target version.
- Error messages do not leak sensitive info beyond policy.

Never relax content security policies or strip form protections just to keep an old theme working. Update the theme per supported contracts and retest affected pages.

When testing emails, use test sinks. Confirm action links carry the right hostname, obey policy expiration, and work only under intended conditions; never paste live action links into broadly shared reports.

## 8. Combining All Five Components in End-to-End Scenarios

Testing components individually isolates causes, but cannot replace end-to-end tests. Typical end-to-end suite:

### Scenario A: Workforce User with MFA

```text
OIDC app initiates login
→ theme renders proper screens
→ federation resolves the right user
→ flow enforces MFA per policy
→ mapper issues permitted roles and attributes
→ app/API accepts permitted operation
→ out-of-scope operation is denied
```

### Scenario B: New User via External IdP

```text
Client redirects user to IdP
→ IdP returns identity
→ first broker login creates/links account per policy
→ mapper applies required attributes
→ theme renders any additional required actions
→ user lands in the right tenant with right permissions
```

Include a variant with a duplicate email or missing attribute to prove no unauthorized linking or privilege grant occurs.

### Scenario C: Recently Revoked Permission

```text
User initially holds permission
→ authoritative source revokes permission
→ data update propagates per configuration
→ new token or session reflects change per policy
→ protected resource denies operation
```

Document separately how still-valid old tokens behave. If near-instant revocation is required, test that enforcement across both Keycloak and applications.

### Scenario D: Data Recovery or Upgrade

Seed fixtures in pre-transition state, execute the exact planned procedure, then rerun the scenarios above. Add users created post-transition to catch cases where legacy records read fine yet new writes fail.

## 9. Structure of a Repeatable Test Case

A good test case defines preconditions, actions, and expected outcomes clearly enough for anyone to rerun. The template below is custom test-management metadata, not a Keycloak config:

```yaml
test_case:
  id: IAM-FLOW-MFA-001
  purpose: required-mfa-is-enforced
  components: [client, flow, theme, mapper]
  preconditions:
    realm_fixture: workforce-test
    client_fixture: portal-code-pkce
    user_fixture: employee-mfa-enrolled
    browser_state: no-existing-session
  actions:
    - start-login-from-portal
    - submit-valid-primary-credential
    - submit-invalid-second-factor
    - verify-no-successful-login
    - retry-with-valid-second-factor
    - call-protected-resource
  expected:
    invalid_second_factor_rejected: true
    valid_login_completes: true
    required_resource_access_matches_policy: true
    unrelated_admin_action_denied: true
  evidence:
    include: [timestamp, deployment-reference, case-result, redacted-error]
    exclude: [password, otp, token, recovery-link]
  cleanup:
    - end-test-session
    - reset-fixture-state-if-needed
```

Real cases should specify exact actions, error codes, or observable assertions suited to the system. Never use a vague outcome like "MFA works" as the sole expectation.

## 10. Balancing Automation and Manual Checks

### 10.1. Automate Stable, High-Value Checks

Good candidates for automation:

- Discovery and active endpoint checks.
- Token flows using dedicated test fixtures.
- Claim contracts and API allow/deny decisions.
- Browser navigation across stable pages, fields, and error branches.
- Secret-redacted config diffs and sensible visual checks.
- Fixture teardown so subsequent runs start from clean preconditions.

Never enable an MFA bypass in test environments as proof MFA works. If specialized accounts are needed to test unrelated features, explicitly note MFA was excluded from those cases and maintain separate cases verifying real MFA.

### 10.2. Keep Human Observation Where Needed

Manual testing remains essential for hardware interactions, accessibility, localization, and flows hard to simulate faithfully. Scope manual checks by risk and log traceable evidence.

Load testing differs from functional regression testing. They can complement each other, yet thousands of successful HTTP requests do not verify authorization or user flow accuracy.

### 10.3. Avoid Flaky, Interfering Tests

Common causes of test interference:

- Reusing cookies or sessions from prior runs.
- Multiple cases mutating the same user or client concurrently.
- Fixed sleep durations when async sync tasks have variable latency.
- Relying on mutable data outside the test suite's control.
- Ignoring intermittent failures.

Wait on observable conditions with explicit timeouts, isolate fixtures per test, and log initial state. When testing caches or pre-existing sessions, seed that state intentionally rather than inheriting it accidentally.

## 11. Go-Live Criteria and Handling Failures

Select mandatory gating cases beforehand based on client, tenant, and flow criticality. Examples of go-live blockers:

- An MFA bypass or out-of-policy account-linking path exists.
- Over-privileging, sensitive data exposure, or tenant boundary leakage occurs.
- A critical client cannot log in, refresh, or verify tokens.
- External-store users lack access within committed scope.
- A theme prevents completing a mandatory flow.
- Root cause of a security discrepancy remains unexplained.

A minor cosmetic flaw may be accepted per organizational process if it does not impair function, accessibility, or security. Any waiver needs an owner and fix deadline. Never lower pass criteria after running tests just to report success.

For each failed case, classify root cause:

| Cause Category | Example | Action |
|---|---|---|
| Configuration | Wrong client scope or flow binding | Apply approved config fix and rerun impacted scope |
| Supported behavioral change | Stricter check rejects legacy client | Update client or plan a safe transition |
| Data | Missing attributes or links post-restore | Investigate completeness and migration/restore process |
| External dependency | LDAP, IdP, SMTP, or DNS error | Verify connectivity and dependency contracts |
| Theme/extension | Incompatible form or UI | Fix artifact; retest functional and security flows |
| Test suite | Fixture interference or wrong expectation | Fix based on evidence; preserve business requirements |

After a fix, rerun the failed case and anything else sharing that change. Changing a permission mapper or flow structure usually impacts a much wider area than one failing screen.

## 12. Actionable Reporting for Operational Decisions

Reports should state clearly:

- Tested versions, configuration, and dataset.
- Clients, flows, mappers, federation sources, themes, and tenants in scope.
- Mandatory cases passed, failed, or skipped with reasons.
- Intentional behavior changes with approval evidence.
- Mocked elements or non-production-representative gaps.
- Remaining discrepancies, impact, owners, and due dates.
- Clear determination on whether go-live criteria are satisfied.

Evidence can include timestamps, redacted log references, claim summaries, PII-redacted screenshots, and API responses. Store only needed data, enforce access controls, and avoid leaking secrets into issue trackers.

A trustworthy test suite catches failures in both directions: legitimate users blocked from service and unauthorized users slipping past controls. When clients, flows, mappers, federation, and themes are verified individually and then linked in end-to-end scenarios, operations gains solid grounds to declare a restored or upgraded system ready for traffic.
