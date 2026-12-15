# Handling Multiple Tabs and Authentication Session State

A user opens two applications sharing Keycloak in two tabs. Both redirect to the login page. After the user logs in on the first tab, the second tab may continue automatically without asking for a password again. In another scenario, the second tab reports an expired authentication session or the application rejects the callback because state cannot be found.

These outcomes involve several distinct state layers. Handling them properly requires distinguishing **an in-progress authentication attempt at Keycloak**, **a logged-in SSO session**, **an OIDC transaction at the application**, and **the post-login application session**.

Multiple tabs must be treated as a normal scenario for a centralized identity platform. The solution is managing transaction scope and state lifecycle properly, not disabling callback checks to make error messages disappear.

## 1. Authentication Session Differs from SSO Session

An authentication session stores state needed while authentication is still in progress. It can hold request context, associated client, step awaiting interaction, or progress of the authentication attempt.

An SSO session is the state allowing Keycloak to recognize an already logged-in user and continue authenticating eligible requests without repeating all credentials.

| State Type | Question It Answers |
|---|---|
| Authentication session | Which step is this login attempt at and which request does it belong to? |
| Authentication sub-session | What is the state branch of the login attempt in the corresponding tab/context? |
| User SSO session | Does the user already have a valid central login session? |
| Client OIDC transaction | Does this callback belong to the exact request initiated by the application? |
| Application session | Under which identity does the application accept current requests? |
| Access token | Can the API accept this issued credential per policy? |

A user can have a valid SSO session while an old login page has lost its authentication session. Conversely, someone who has not logged in successfully yet can hold an authentication session while entering a password or OTP.

Therefore, an "authentication session expired" error does not prove the user was logged out of every application. Nor should you conclude an account is logged in just because the browser holds state for an unfinished login form.

## 2. Root Session and Per-Tab Sub-Sessions

Keycloak describes creating an authentication session when the login page opens, then creating an authentication sub-session for login attempts in another tab within the same browser. This model keeps separate progress for concurrent authentication attempts. [Keycloak authentication sessions](https://www.keycloak.org/docs/latest/server_admin/).

You can picture:

```text
Browser context sharing cookies
└── Root authentication session
    ├── Sub-session A
    │   ├── Client: learning-portal
    │   └── Pending: password form
    └── Sub-session B
        ├── Client: exam-console
        └── Pending: authentication step for request B
```

This is a conceptual diagram, not an export format or data structure for applications to modify directly.

Separate sub-sessions do not turn each tab into an independent browser. Tabs in the same profile can still share Keycloak cookies and are jointly affected by creating, altering, or terminating SSO sessions.

### Starting a New Login vs. Duplicating a Mid-Flow Page

Two actions must be tested separately:

- Tab A and Tab B start from two fresh login requests created by applications.
- A user copies a mid-flow URL or duplicates an in-progress login tab.

An interactive mid-flow URL can reference the same state and pending step. Copying that URL does not guarantee a new independent transaction was created.

Do not instruct users to bookmark OTP entry forms or intermediate action URLs for later reuse. Sustainable entry points should be application URLs or login initiation features, from which the library generates a valid new request.

## 3. When the First Tab Finishes Logging In, Another Tab May Continue Automatically

Keycloak documentation describes login pages in other tabs automatically restarting authentication after one tab logs in successfully. The newly established SSO often lets remaining requests finish and return to their clients. Cases like `prompt=login`, stronger step-up requirements, or expired authentication sessions can produce different behavior. [Multi-tab login in Keycloak](https://www.keycloak.org/docs/26.7.0/server_admin/).

```mermaid
sequenceDiagram
    actor U as User
    participant T1 as Tab A
    participant T2 as Tab B
    participant K as Keycloak
    T1->>K: Login request A
    K-->>T1: Login page for attempt A
    T2->>K: Login request B
    K-->>T2: Login page for attempt B
    U->>T1: Complete authentication
    T1->>K: Submit final step data
    K->>K: Create or finalize appropriate SSO session
    K-->>T1: Result for client A
    T2->>K: Continue or restart via login page mechanism
    K->>K: Evaluate SSO and B's specific requirements
    K-->>T2: Result or remaining challenge B still needs
```

Do not interpret this mechanism as "all tabs share one callback" or "Tab B is exempt from its own requirements." Each client must still properly process the outcome of the request it initiated. If B requires fresher authentication or higher assurance, existing SSO may not suffice.

If the login theme or integration layer has been customized, multi-tab behavior must also be tested. Do not assume a custom-built page that merely mimics Keycloak's look retains all interaction mechanics of the supported page.

## 4. Applications Still Need a Separate Transaction per Request

Keycloak manages state on the identity provider side. The application must also manage the state it uses to validate the return trip.

In OIDC Authorization Code Flow, transaction data typically requiring attention includes:

| Data | Role |
|---|---|
| `state` | Binds request and callback per the client's security design |
| `nonce`, if used | Binds ID token outcome to the corresponding transaction |
| PKCE `code_verifier` | Proves the client exchanging the code matches the transaction's challenge |
| Expected issuer and client | Prevents applying outcomes to the wrong provider or client |
| Redirect URI | Callback context configured for the request |
| Timestamp and transaction status | Limits lifetime and prevents replay |
| Internal destination page | Returns user to the right feature after success |

Protection values must be generated, stored, and validated per the library and protocol profile in use. RFC 9700 requires PKCE challenges or nonces used for transaction binding to be unique per transaction and securely bound to the client and user context that started it. [OAuth Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700.html).

Do not treat a tab identifier inside Keycloak's internal URL, if present, as a substitute for the application's `state`, `nonce`, or PKCE. Those identifiers serve different scopes and mechanisms.

## 5. Bug of Overwriting a Single Shared State Slot

Consider an application storing single values `currentState` and `currentVerifier` across the whole browser:

```text
T0  Tab A starts login A
    currentState = state-A
    currentVerifier = verifier-A

T1  Tab B starts login B
    currentState = state-B
    currentVerifier = verifier-B

T2  Callback A returns first
    App compares state-A against currentState which is state-B
    → mismatch
```

Keycloak may handle both attempts accurately. The bug lies in the client losing A's state.

A global variable in a backend session, a fixed localStorage key, or a cookie holding only "latest transaction" can all cause this collision. It can happen even with a single application and one client ID.

### Per-Transaction Storage Model

Instead of one shared slot, use a mechanism capable of distinguishing each pending transaction, for example:

```text
Transactions bound to browser context
├── state-A → transaction A
│   ├── expected issuer/client
│   ├── matching nonce and PKCE context
│   └── status PENDING, individual expiration
└── state-B → transaction B
    ├── expected issuer/client
    ├── matching nonce and PKCE context
    └── status PENDING, individual expiration
```

This is a design model, not a recommendation to implement OIDC from scratch. Use transaction management from a vetted library and verify it supports the concurrency count your product allows.

If architecture intentionally permits only one active login transaction at a time, the application must coordinate or explicitly cancel old transactions. Do not let a "latest transaction wins" policy emerge as an accidental side effect of overwriting data.

### Be Careful Choosing Storage Locations

- JavaScript memory is usually per-tab and is lost when the context reloads.
- sessionStorage is usually scoped per browsing context, though duplicating or opening tabs from another tab can involve initial copy details that require testing.
- localStorage is shared across an origin, easily creating collisions if fixed keys are used.
- Cookies and backend sessions can be shared across tabs, so inside them you still need a model distinguishing individual transactions.

No storage location automatically makes data safe just because its name contains "session." Examine lifetime, accessibility, sharing scope, and how the library binds it to the user.

## 6. Callbacks Must Execute Exactly Once and in the Right Context

A callback may be reloaded, resubmitted, opened in another tab, or return after the user started a fresh login attempt. The client needs rules for all these scenarios.

Responsibility pseudocode (not replacing library OIDC handling):

```text
handleCallback(response):
    find transaction by received correlation value
    verify transaction belongs to right browser/client/issuer context
    verify transaction is unexpired and uncancelled
    claim transaction processing atomically

    process protocol response via OIDC library
    use that transaction's exact nonce and PKCE context
    do not use tokens before mandatory checks succeed

    verify outcome still fits current application session lifecycle
    establish session per concurrency policy
    mark completed and clean up temporary data as needed
```

If two requests receive the callback for one transaction simultaneously, only one request may perform outcome establishment. "Read unprocessed status then write later" may fail under concurrent instances; use an atomic claim or database transaction mechanism.

### Do Not Try Near-Match Data to Patch State Mismatch

When a transaction cannot be found, do not loop through every tab's verifier until one works. Do not accept a callback based on user email or a client name that looks right. Also do not skip `state` checks just because SSO exists.

The application must reject uncorrelated results, clean up related data if identifiable, and offer a safe way to start a new request.

If a network error occurs during code exchange, it may be unknown whether the issuer already consumed the code. Do not infinitely replay the old callback to mask the error. When restarting, create a new transaction with fresh protection context per library mechanics.

### Only Clean Up Finished Transactions

Completing A does not mean deleting all PENDING transactions for B and C. Wiping the entire OIDC store after every callback can reintroduce multi-tab collisions even when initial storage was right.

Abandoned transactions should be cleaned up by expiration or cancellation status, with reasonable count limits to avoid unbounded accumulation.

## 7. Distinguish Timeout Types

Many time-related messages may be lumped together as "session expired," yet their causes differ:

| Timeout | Scope to Examine |
|---|---|
| Login timeout | Total time allotted for the login process |
| Login action timeout | Time allotted for a single page or action during authentication per config |
| Application transaction TTL | How long the client still accepts correlation data for a login attempt |
| Authorization code lifetime | Time window to exchange the code per protocol |
| SSO Session Idle/Max | Lifecycle of the logged-in user session |
| Access token lifetime | Time an issued token may still be accepted |

Keycloak separates Login timeout and Login action timeout from other session and token limits. Thus, increasing access token lifetime is not a direct fix for an OTP page that lost its pending authentication attempt. [Keycloak timeouts](https://www.keycloak.org/docs/latest/server_admin/index.html).

Example:

```text
Tab B opens the login page and sits idle too long.
Tab A finishes logging in and gets SSO.
Tab B tries to continue the old authentication state.
B's authentication session may no longer be usable.
```

At that point, create or restart an appropriate authentication request rather than treating the stale form as proof of a valid transaction.

The client can also expire transaction data before Keycloak returns a result. If timeouts on both sides do not suit the supported user experience, users will hit errors after valid yet lengthy steps. Check both sides and avoid raising timeouts indefinitely.

## 8. Safe Restart Instead of Infinite Redirect Loops

Keycloak describes the client receiving an expired authentication session error and resending the OIDC/SAML request. SSO established in another tab can let the new request finish without re-entering credentials. Some supported integrations handle this scenario out of the box. [Handling expired authentication sessions with multiple tabs](https://www.keycloak.org/docs/latest/server_admin/).

Applications with custom orchestration layers should maintain these principles:

1. Only trigger restart for recognized and supported scenarios.
2. Create a new transaction; do not arbitrarily reuse invalidated state or PKCE context.
3. Limit automatic retry counts within a single interaction.
4. Keep the post-login destination in controlled internal data.
5. If failures persist, stop the loop and show a clear manual re-login action.

Do not translate every error into "immediately resend login." Client errors, redirect URI issues, issuer misconfigs, user cancellation, or policy rejections will not be solved by retrying.

A common loop:

```text
Callback cannot find state
        ↓
App auto-initiates login
        ↓
Other tab overwrites state
        ↓
Callback fails to find state again
```

Increasing retry counts does not fix an overwrite bug. Fix the transaction model and state update rules.

## 9. Concurrent Logins and Identity Switching

Tabs in the same profile can share the realm's SSO state. Therefore, do not use multiple tabs in one profile as a way to guarantee two completely isolated accounts.

Suppose:

- Tab A holds an app session under user U1.
- Tab B starts switching accounts and authenticates under U2.
- An old callback from A returns late.

The application needs a policy on whether a late result may alter the current session. Specifically, a shared backend session cookie across tabs can spread one callback's effect to other tabs even if OIDC transactions were separated accurately.

Design options can include:

| Policy | What Must Be Clear |
|---|---|
| First completion wins | Late results cannot arbitrarily overwrite the established identity |
| Allow intentional account switch | Account-switching transaction has proper context and confirmation |
| Allow only one active interaction | Other tabs coordinate or show status rather than silently overwriting |

No single default fits all applications. What must not happen is "last callback wins" merely because all requests write to one `currentUser` field.

If two independent active accounts are needed for testing or operations, use separate browser profiles, isolated contexts, or devices. After switching identity, UI caches and data tied to the old account must also be handled.

## 10. Logging Out While Another Tab Is Still Logging In

This is another race condition distinct from two concurrent logins:

```text
T0  Tab A starts login, still awaiting response.
T1  Tab B performs logout and clears the application session.
T2  Stale login callback from A returns.
T3  If the app accepts unconditionally, the session can reappear.
```

An application-level lifecycle boundary is required. A transaction created before the user actively logged out may need to be invalidated or barred from establishing a session, depending on product policy.

One way to represent this is an authentication generation:

```text
Transaction A was created at generation 7.
Logout increments current generation to 8.
A's result returns with generation 7.
App refuses to use it to restore a session in generation 8.
```

This is a client/application control, not a replacement for protocol checks. If multiple backend instances handle traffic, generation or cancellation state must be shared consistently.

Cross-tab notifications like BroadcastChannel can synchronize UI, but are insufficient proof for a backend to trust a session was cancelled. Transmit minimal signals; avoid broadcasting tokens, codes, or verifiers between tabs just to keep states looking identical.

## 11. Observing and Diagnosing the Right Error Layer

| Symptom | State Layer to Inspect |
|---|---|
| Callback reports state mismatch with two tabs | Is the OIDC transaction store overwritten or wiped entirely? |
| Code fails to exchange in second tab | Wrong verifier, code already used, or expired transaction? |
| Old tab reports authentication session expired | Authentication session and page/flow timeouts |
| Other tab finishes login automatically after first tab | Are restart and SSO mechanisms operating properly? |
| Other tab still demands additional factor | Is there a prompt or separate step-up requirement? |
| Unintended re-login after logout | Can stale callbacks still set sessions or do routes auto-login? |
| Identity flips between tabs | Shared session cookies and account-switching policy |
| Only some instances fail callbacks | Transaction store, config, and cross-instance state sharing |
| Duplicating tab fails while opening from app works | Are two tabs reusing the same mid-flow action URL? |

Logs should include protected correlation IDs, client, expected issuer, transaction status, creation/expiration timestamps, handling instance, and failure classification. Never log raw codes, verifiers, tokens, or action URLs containing sensitive data.

Values like `state` protect transactions; if log correlation is needed, use a hash or suitable internal identifier. Do not turn correlation logs into a full archive of raw authentication requests.

Do not use IP or User-Agent as a unique tab identifier. Many tabs on the same device share identical values for these properties; many users can also share a network address.

## 12. Multi-Tab Test Matrix

Run these cases in an environment where state can be observed and cleanly reset:

| Scenario | Criteria to Verify |
|---|---|
| Two tabs on same client start new logins | Each callback uses its own transaction without overwriting state/verifier |
| Two tabs on two clients | Outcomes are not applied to the wrong client or redirect context |
| Tab A finishes before B | B continues via SSO and its own requirements, not using A's callback |
| Tab B includes `prompt=login` | Does not assume A's SSO always lets B skip interaction |
| Tab B requires higher auth level | B's extra obligations remain enforced |
| Tab B left idle past timeout | Safe restart path or clear error message exists |
| Callback A returns after B creates new transaction | Does not pull latest transaction to validate A |
| Reload an already-used callback | Does not exchange code or create duplicate sessions unintentionally |
| Two instances receive same callback | Only one execution is permitted to finalize the transaction |
| Duplicate an in-progress login tab | Handles reused state safely without assuming it is a new request |
| Logout while another tab still logging in | Stale outcome does not restore session against policy |
| Two tabs try two accounts | Identity and shared cookie behavior match product policy |
| Close tab then return via browser history | Does not trust old URL as an active transaction |
| Network drop during code exchange | Does not loop callbacks infinitely or skip binding checks |
| Finish A while B stays PENDING | Cleaning up A does not delete B's transaction data |

A sound multi-tab integration keeps **pending transactions** independent while acknowledging **browser cookie and SSO sharing**. Separating those two scopes lets developers explain why another tab logs in automatically, recover from expirations with fresh requests, and prevent late callbacks from unexpectedly altering sessions.