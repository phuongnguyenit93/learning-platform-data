# Testing Success Paths, Failure Paths, and Recovery

An authentication flow is not verified merely because one account enters the right password and reaches the application. The flow must also reject properly when proof is missing, handle user abandonment safely, and allow recovery along an explicitly designed path.

In Keycloak, outcomes depend on the flow tree, requirements, credential state, SSO sessions, required actions, protocols, and how applications handle callbacks. Hence, a useful test suite must check **paths and security conditions**, not just capture a screenshot of the final page.

This lesson presents a methodology for building test scenarios covering success paths, failure paths, and recovery paths in a centralized identity platform. Examples are independent of programming language or application framework.

## 1. Write Expected Outcomes Before Running Tests

Expected outcomes are the criteria distinguishing correct configuration from accidental behavior. For each scenario, answer:

- Which user is authenticated, in which realm, and for which client?
- Which proofs are mandatory to provide?
- Is existing SSO or an alternative method allowed?
- Are users lacking credentials enrolled, recovered, or denied?
- Which required actions must finish before continuing?
- When errors occur, which states are kept, cancelled, or recreated?

Sample policy for the test environment:

```text
Sensitive client accepts sessions meeting defined requirements.
If interactive authentication is needed, user needs password and second factor.
OTP and recovery codes are permitted second-factor methods.
Password-only users must not enter the sensitive client directly.
Recovery must use an issued and controlled path.
```

This is a sample policy, not Keycloak's default behavior. Implementation teams must establish the mechanism enforcing each item before using it as test criteria.

### Three Outcome Categories to Record Separately

| Outcome | Meaning |
|---|---|
| Valid success | Right identity, right client, conditions satisfied, and protocol outcome verified |
| Valid denial or incomplete | No unintended new login result created while conditions remain missing |
| Valid recovery | Safe path to resume or restart while still satisfying policy |

An error screen is not inherently a system failure: if a user enters a wrong OTP and is not logged in, that can be the right outcome. Conversely, a success screen is not automatically a PASS if the user entered via a path missing mandatory factors.

## 2. Reconstruct the Flow Tree Under Test

Before writing test cases, record the actually selected flow and parent/child scopes. Conceptual example:

```text
Browser Test
├── SSO path                         ALTERNATIVE
└── Interactive path                 ALTERNATIVE
    ├── Password                     REQUIRED
    └── Second factor                REQUIRED
        ├── OTP                      ALTERNATIVE
        └── Recovery code            ALTERNATIVE
```

Labels in the tree describe branch responsibilities; during implementation, map them to actual authenticators, credentials, and settings. The tree must also pair with SSO assurance requirements and handling of users lacking factors.

From the tree, derive initial test groups:

- SSO path meeting and not meeting requirements.
- Password then OTP succeeding.
- Password then recovery code succeeding.
- Failure at password, before qualifying to reach the second factor.
- Failure, missing credential, or cancellation at the second factor.
- Abandoning and returning at each stage.

Do not substitute an intent diagram for configuration inspection. For instance, setting OTP Form Required does not prove users lacking OTP are always denied; Keycloak may lead users into credential setup in corresponding configurations. Documentation recommends testing cases where credentials are removed from accounts. [Keycloak authentication flow testing notes](https://www.keycloak.org/docs/latest/server_admin/index.html).

## 3. Prepare Test Data by Account State

If every test case uses one fully credentialed account, many flaws in conditional branches will stay hidden. Maintain distinct accounts or fixtures:

| Fixture | Typical State | Purpose |
|---|---|---|
| U1 | Has valid password and OTP | Standard MFA path |
| U2 | Has password and issued recovery codes | Permitted fallback path |
| U3 | Has password, lacks second factor | Check missing credential and enrollment policy |
| U4 | Account disabled or locked per case | Verify proper denial |
| U5 | Has pending required action | Check post-initial-auth state |
| U6 | Logs in via external IdP | Test broker path if system uses one |
| Non-existent | Account name does not exist | Test error handling and limit account disclosure |

Each fixture must have a known initial state. After a case uses a recovery code, changes a password, or adds OTP, the account has changed. Do not reuse it for the next case assuming its starting state remained intact.

### Control Session State Before Runs

Distinguish at least:

- **No SSO**: tests genuine interactive authentication.
- **SSO satisfying requirements**: tests policy-compliant session reuse.
- **SSO with insufficient conditions**: tests additional prompts or re-authentication.

Two tabs in the same browser profile can share SSO cookies. To isolate fixtures, use cleanly isolated contexts and confirm actual session state. Do not assume a new tab is automatically logged out.

With external IdPs, clearing the application session does not eliminate the IdP session. Record both sides' states when scenarios depend on whether credentials must be re-entered.

## 4. Define Evidence for a Successful Login

A success case should verify the chain of outcomes:

```mermaid
flowchart LR
    P[Preconditions met] --> F[Mandatory steps traversed]
    F --> R[Applicable required actions finished]
    R --> O[Valid protocol response]
    O --> S[App session with right identity]
    S --> A[Appropriate resource accessible]
```

Things to observe:

| Layer | Evidence to Check |
|---|---|
| Keycloak flow | Did branches and steps run as required? |
| Credentials | Was the right proof type used, and was it pre-issued? |
| Account | Were required actions and related data handled properly? |
| OIDC or SAML | Did the client validate results per protocol? |
| App session | Does the new session match expected issuer and subject? |
| Access | Does target resource work and is out-of-scope access still denied? |

Do not treat a standalone claim as an inferred MFA label if the system has not configured and verified its meaning. If the product relies on authentication levels, verify the emitted value genuinely matches the agreed path and requirements.

For OIDC, do not check only that the callback page opened. The client must complete protocol handling via an appropriate library before using outcomes or establishing a session.

## 5. Testing Success Paths

### Success Without SSO

With U1, start from an unauthenticated context. Verify password and OTP are requested in order, with no branch ending early due to a misplaced Alternative step.

After completion, check application identity and a protected resource. Record test session IDs or sanitized correlation data to distinguish the new session from leftovers of previous runs.

### Success via SSO

Establish a known session and send a new request. Confirm not re-asking for a password is permitted by policy, not proof that every newly added step in the flow executed.

If a test case aims to verify a new form or OTP branch, a run reusing SSO might skip that branch. Re-run with the proper context rather than drawing conclusions from a screen not appearing.

### Success via Alternative Method

With U2, choose recovery code through the supported path. Verify the first factor still runs if the sample policy requires it, then verify the fallback method fulfills the second-factor obligation.

Keycloak documents Recovery Authentication Code Form as a second-factor fallback using single-use codes issued per the feature's mechanics. Test code consumption and reuse attempts against the deployed version. [Recovery codes in Keycloak](https://www.keycloak.org/docs/26.5.7/server_admin/index.html).

### Success After Required Action

With U5, verify the user does not return to the client as a completed login while a mandatory action remains pending. After completing the action, check account state and proper return result.

Do not equate "opened OTP setup page" with "completed OTP setup," or "entered right password" with "all login conditions finished."

## 6. Testing Failure Paths at Each Gate

For each step playing a security role, create at least one case making that step fail and observe what happens next.

| Test Point | Data or Condition | What Must Be Proven |
|---|---|---|
| Username | Non-existent | No successful session created and no out-of-policy info leaked |
| Password | Wrong or empty | Does not pass first factor |
| OTP | Wrong or past acceptance window | Does not complete MFA branch |
| Recovery code | Wrong, already used, or wrong account | Does not complete fallback method |
| Credential | Lacks needed type | Handles enrollment, denial, or recovery per written policy |
| Account | Disabled or locked | Cannot use another branch to bypass blocked state |
| Condition | True and false values | Activates or skips group as intended; do not equate skip with deny |
| Required action | Abandoned or invalid input | Action not treated as completed |
| External IdP | Denied, errored, or cancelled | Redirect back not treated as successful login proof |
| Callback | Cannot correlate transaction | Client does not create new session from unverified outcome |

### Prove "Not Logged In" Behaviorally

A form error may return HTTP 200 to re-render the page. Therefore, using "non-200 HTTP" as the sole pass criterion is wrong.

In a case starting without an app session, check:

- No new app session recognized as logged in appears.
- No valid protocol outcome is used unintentionally.
- New requests to protected resources still require authentication.
- No permissions or authentication levels are assigned from intermediate state.

If a test starts with an existing session, separate whether the old session stays usable from the failure of the new authentication request. A re-authentication failure does not automatically wipe all prior sessions unless policy specifies it.

### Test Brute-Force Protection Against Actual Policy

Keycloak includes brute-force detection that can temporarily lock accounts or enforce configured thresholds. External messages may avoid directly revealing lock state, so combine behavioral observation with appropriate admin evidence. [Brute-force detection in Keycloak](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/threat/brute-force.adoc).

Use dedicated lab accounts and known thresholds to test this condition. Do not let repeated wrong attempts lock shared accounts and break subsequent tests unrelated to the evaluated flow.

## 7. Test Mid-Flow Interruptions

Not every failure is wrong credentials. Users may close tabs, networks may drop, and applications may miss responses after Keycloak finishes processing.

| Interruption Point | Test Question |
|---|---|
| Before submitting password | Can user restart without using stale transaction data out of scope? |
| After password, before OTP | Within what scope and lifetime is first-factor state retained? |
| While submitting OTP | Do retries cause duplicate side effects or conflicting outcomes? |
| Between required actions | Are already-completed actions still recorded properly? |
| After Keycloak succeeds, before callback | Does client handle late or lost outcomes safely? |
| During authorization code exchange | Is unknown code-consumption state handled properly? |
| When app creates session | Are partial sessions or misbound identities prevented? |

An authentication run is not necessarily an atomic transaction spanning all account mutations. For example, a credential might be enrolled successfully before the user abandons another obligation. Upon returning, tests should inspect actual state rather than assuming prior effects rolled back automatically.

Also avoid keeping form codes, intermediate action URLs, or old authorization codes for infinite retries. Once state expires or loses correlation, initiate a fresh request via supported mechanics.

## 8. Process Recovery and Account Recovery Are Two Different Problems

### Authentication Process Recovery

The goal is letting users resume or restart after technical errors, timeouts, abandonment, or lost transaction data. Crucially, stale results must not be used outside protection boundaries.

Example:

```text
OTP page lost its authentication session
        ↓
Clear status message
        ↓
Create fresh login request per supported mechanism
        ↓
Reapply needed conditions
        ↓
Only create session when new outcome is valid
```

Limit automatic retries. A client that immediately redirects to login on every error can create a loop instead of recovering.

### Account Access Recovery

The goal is handling users who forgot passwords, lost OTP devices, lost passkeys, or can no longer use primary methods. This is a security-critical access path, not merely support UX.

Examples of cases to test:

- Valid recovery codes work per policy and cannot be reused unintentionally.
- Invalid, expired, or used password-reset links do not complete unauthorized changes.
- Users cancelling recovery gain no unintended new sessions.
- Organization support procedures demand suitable proof before replacing factors.
- After recovery, old credentials, sessions, and related auth state are handled per policy scope.

Do not conclude recovery is safe merely because the user eventually enters the app. Verify others cannot abuse the same path to bypass normal login requirements.

## 9. Testing Fallback Branches Without Creating Bypass Paths

A fallback branch can improve usability, provided it preserves authentication obligations.

Consider the intent:

```text
Password AND (OTP OR recovery code)
```

Test both permitted paths:

```text
Right password → right OTP → success
Right password → right recovery code → success
```

Also test unpermitted paths:

```text
Wrong password → pick recovery code → must not bypass first factor
Right password → skip all second factors → must not succeed
Missing credential → conditional group skipped → must not violate policy
Recovery cancelled → callback to app → must not count as completed
```

These lines represent expectations of the sample policy. Concrete configurations must be evaluated to see if they enforce them properly.

A common structural bug is placing password and OTP as two sibling Alternatives, breaking the AND relationship. Another bug is using Condition - User Configured to trigger MFA while expecting users lacking credentials to be denied; false conditions may simply skip the group.

Thus, critical test cases are not just "right OTP," but also "no OTP," "OTP deleted," "recovery code only," "no factors at all," and "switching methods after a challenge."

## 10. Covering Multiple Tabs, Old Sessions, and Concurrency

State bugs often surface only when ordering shifts:

| Scenario | Invariant to Preserve |
|---|---|
| Two tabs initiate login | Each callback uses its own transaction |
| One tab finishes, other waits | SSO or step-up handled per individual requirements |
| Callback reloaded | Does not create unintended duplicate outcomes |
| Tab logs out while other still logging in | Stale outcome does not restore session against policy |
| User begins switching accounts | Late callback does not silently revert identity |
| Two instances handle callback simultaneously | No competing completions corrupting state |
| Credential changes mid-steps | Subsequent steps do not rely on stale assumptions |

You do not need to run every combination on every minor change. Prioritize cases touching the modified path while keeping a meaningful regression suite for core invariants.

For example, editing client state storage requires testing multiple tabs and repeated callbacks. Editing MFA conditions requires testing across credential groups. Editing recovery flows requires testing expired links, link reuse, and policy-driven session effects.

## 11. Writing Reproducible Test Scripts

A good test case specifies preconditions, actions, outcomes, and data cleanup. It can be expressed in Given/When/Then form:

```gherkin
Scenario: Do not complete login when mandatory OTP is wrong
  Given user U1 has password and issued OTP
  And browser context has no SSO session meeting requirements
  And sensitive client uses the flow and policy under test
  When user submits correct password
  And submits an unaccepted OTP code
  Then authentication attempt is not considered complete
  And application creates no new login session from invalid result
  And protected resource remains inaccessible via this attempt
```

A recovery case:

```gherkin
Scenario: Recover using an issued fallback method
  Given user U2 has password and valid recovery code
  And policy permits recovery code as second factor
  When user completes password
  And selects fallback method and submits valid code
  Then login completes per valid protocol outcome
  And account is identified with right issuer and subject
  And code is consumed per feature policy
  And retrying the same code grants no unintended extra access
```

These are behavioral specifications, not executed test runs. When automating, pick tools suited to the layer being proven:

- Configuration checks to catch unintended changes to requirements, bindings, or branches.
- Browser tests for forms, navigation, SSO, and required actions.
- Protocol and backend checks to prove clients reject invalid outcomes.
- Access checks to verify sessions and permissions at real resources.

Do not write tests merely asserting that an execution name exists in a JSON export. That does not prove the execution sits at the right level, in the right order, or actually runs during login.

## 12. Gathering Evidence and Classifying Failures

Each run should record:

| Data | Purpose |
|---|---|
| Keycloak, application, and flow versions | Reproduce configuration |
| Realm/client and request type | Identify authentication path |
| Credential fixtures, required actions, and initial SSO | Explain selected branch |
| Protected correlation ID | Link logs across components |
| Last passing step and failing step | Narrow investigation scope |
| Protocol outcome, app session, and resource request | Prove end-to-end conclusion |
| Post-test account side effects | Reset fixtures and spot partial effects |

Never log passwords, OTP secrets, recovery codes, cookies, authorization codes, or raw tokens in reports. Use synthetic data or sanitized test identifiers.

When failures occur, classify by layer:

```text
Flow configuration
  → requirements, order, parent/child, bindings

Identity state
  → credentials, roles/attributes, locks, required actions

Authentication transaction
  → timeouts, callbacks, state/nonce/PKCE, multiple tabs

Infrastructure and integration
  → IdP, email, proxies, network, state synchronization

Application session and resources
  → session creation, caches, token verification, access decisions
```

Do not fix errors by turning off a security step simply because the error surfaced on that screen. Determine whether the failure is policy properly denying access, misconfiguration, or integration losing state.

## 13. Exit Criteria for a Flow Testing Cycle

A flow change can be considered verified within chosen scope when:

- Permitted paths complete with right identity and sufficient conditions.
- Paths lacking proof produce no unintended new login outcomes.
- Conditional and alternative branches have control tests both when chosen and when skipped.
- Accounts lacking credentials or holding required actions behave per policy.
- Recovery paths uphold established security requirements.
- Technical errors, timeouts, and repeated callbacks yield safe, explainable outcomes.
- Fixtures and account side effects are documented enough for reproduction.

Results should explicitly state untested areas, such as lacking an IdP environment, not testing multiple instances, or not running under a specific browser policy. A clearly scoped report is more useful than a bare "login tested" claim lacking evidence.

Testing authentication flows verifies that every path reaching a login outcome upholds security obligations, while failure and recovery paths do not accidentally open an easier route. Success paths show the system works; failure and recovery paths show protective boundaries hold when conditions are no longer ideal.