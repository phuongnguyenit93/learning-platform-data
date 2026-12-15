# state, nonce, and Binding to the Application Session

A valid login response must belong to the exact transaction the application initiated for the right browser. Having only an authorization code, or only a Keycloak-signed ID token, is not enough for the application to know that the response is the result currently awaited in the active session.

`state` and `nonce` help establish distinct bindings in OIDC. They must be managed alongside the application session, PKCE, and transaction state, rather than merely appended to a URL to fill parameters.

## 1. Lesson Objectives

After this lesson, you will be able to:

- Distinguish between a login transaction, an application session, and an SSO session at Keycloak.
- Explain the roles of `state`, `nonce`, and PKCE in the Authorization Code Flow.
- Design transaction data bound to the browser, time-limited, and processed only once.
- Identify callback checks required before creating an authenticated session.
- Handle multiple tabs, blocked cookies, timeouts, and multi-instance deployments.
- Spot bugs involving signed state without session binding, reused nonces, or incomplete callback validation.

This lesson focuses on OIDC clients integrating with Keycloak, independent of language or framework. You should use a trusted OIDC library to perform the protocol and checks; examples in this lesson illustrate principles, not a complete hand-written authentication library.

## 2. Three Types of State to Keep Separate

```text
Keycloak SSO session
  -> indicates authentication context at the identity provider

Application login transaction
  -> one instance where the app requests authentication and awaits a response

Authenticated application session
  -> application state maintained after successful verification
```

Someone who already has an SSO session at Keycloak may still not have a session in the application. The application initiates a new OIDC transaction; Keycloak may handle it without prompting for credentials again per policy.

Each new transaction still needs its own binding data. Do not reuse an old state or nonce just because the user already has SSO.

Within one application session, a user might also open multiple transactions: logging in across two tabs, re-authenticating for a sensitive action, or switching to a permitted provider. The system must know which transaction a response belongs to.

## 3. What Question Does State Answer?

`state` is included by the client in the authorization request and returned in the response per the protocol. The client uses it to correlate the response with the initiated transaction.

A proper design must confirm:

```text
Returned state
  -> matches an active valid transaction
  -> transaction was created by the application
  -> transaction is bound to the browser/session receiving the callback
  -> has not been processed previously
```

State should never be just a fixed string, current time, or predictable user ID.

### Protecting against login session mix-up

A scenario to avoid is another party initiating a login transaction with their own account and then causing the victim to process that result in the victim's browser. If the application accepts a response that does not belong to the current browser's transaction, the victim could be bound to the wrong account.

The consequence can be that the victim enters sensitive data into an account controlled by the attacker. This is one reason transaction-to-session binding matters even when the callback page uses HTTPS.

State must be checked together with browser binding, not merely by checking whether it exists in a shared store.

## 4. What Question Does Nonce Answer?

`nonce` is sent by the client in an OIDC request to bind the ID token result to the expected authentication transaction. When a nonce was sent and applies to the flow, the client must check the corresponding value in the ID token per protocol rules.

Model:

```text
Transaction generates nonce N
  -> authorization request sends N
  -> ID token contains nonce per protocol
  -> client verifies ID token then compares with stored N
```

Do not take the nonce from the newly received ID token and store it as the expected value. The expected value must originate from the transaction initiated by the client.

### Nonce is not a user attribute

Nonce does not need to be stored as a long-lived profile attribute in Keycloak. Do not create a protocol mapper that emits a fixed nonce for every token, and do not reuse it across multiple logins.

In the Authorization Code Flow, requiring and checking a nonce depends on the protocol profile and library in use; a design using a nonce must handle it completely rather than merely appending a parameter. This lesson uses nonce as part of illustrating transaction protection.

Nonce is primarily checked in the ID token under OIDC. Do not infer that an API access token must carry the same nonce for the API to verify it.

## 5. How Do State, Nonce, and PKCE Differ?

| Component | Primary binding | Where is the expected value kept? |
|---|---|---|
| `state` | Authorization response to the transaction and initiating browser | Client-managed transaction state |
| `nonce` | ID token to the expected authentication transaction | Client-managed transaction state |
| PKCE | Authorization code exchange to the party holding the matching verifier | Component performing code exchange per architecture |
| Redirect URI | Where results are permitted to be received | Client registration and transaction config |
| Confidential client authentication | Client identity at the protocol step requiring it | Backend and credential management system |

These mechanisms can work together against various attack classes, but you should never arbitrarily drop transaction binding checks just because PKCE is enabled or a client secret exists.

PKCE does not confirm that a callback belongs to the right browser session if the application botches transaction management entirely. Nor does a client secret replace state. Nonce is not a session cookie and does not handle return URLs on its own.

In a code flow design using these values, use independent random values for each purpose rather than sharing one string to reduce field count.

## 6. Data of a Login Transaction

A conceptual client-side record may look like:

```json
{
  "transactionId": "<internal-id>",
  "stateReference": "<secure-value-or-reference>",
  "browserBinding": "<pre-auth-session-binding>",
  "expectedIssuer": "https://sso.example.internal/realms/company",
  "clientId": "employee-portal",
  "redirectUri": "https://portal.example.internal/oidc/callback",
  "expectedNonce": "<random-nonce>",
  "pkceVerifierReference": "<protected-verifier-reference>",
  "returnPath": "/orders/123",
  "createdAt": "<created-timestamp>",
  "expiresAt": "<transaction-expiry>",
  "status": "PENDING"
}
```

This is not a Keycloak representation. It illustrates the client's responsibility in managing transactions.

A library may store part of this data in a server-side store, a protected cookie, or an appropriate browser storage mechanism. You do not need to copy these exact field names; you need to preserve equivalent constraints.

### Generating random values

Use the platform or library's cryptographic random number generator. For instance, a design might use 32 random bytes represented in base64url for a transaction value, though length and encoding must match the library and protocol in use.

Do not use counters, usernames, employee IDs, or hashes of predictable data as sources of randomness.

## 7. Binding the Transaction to the Initiating Browser

Storing a transaction keyed solely by state is insufficient if any browser holding the callback URL can consume that record.

A backend model may use:

```text
Browser pre-authentication session cookie
    -> binds the transaction record

State in the response
    -> looks up the transaction record

Callback must satisfy both
```

The cookie must not be a caller-chosen session ID accepted verbatim by the application. Session creation and management mechanisms must prevent session fixation.

### A signed state does not automatically bind a session

A signed state can help detect content tampering. However, if a valid state created in browser A is still accepted in browser B, the signature does not solve session mix-up.

Nor is single-use guaranteed just because state is signed or encrypted. Replay prevention, expiration, and browser binding are still required by design.

Do not build a complex custom state format to replace library functionality without satisfying all of these conditions.

## 8. Authorization Code Flow Processing Sequence

```text
Application creates transaction:
  state S, nonce N, PKCE verifier V
        |
        v
Authorization request:
  state=S, nonce=N, code_challenge=derived-from-V
        |
        v
Keycloak authenticates and returns response
        |
        v
Callback:
  check S + browser session + expiration + transaction status
        |
        v
Exchange code:
  use exact stored V, client, and redirect URI
        |
        v
Verify result:
  issuer, signature, audience, timestamps, nonce N, and OIDC rules
        |
        v
Complete transaction and create authenticated application session
```

The application must not read an arbitrary `redirect_uri`, token endpoint, or issuer from the callback and trust it. Expected values must come from configuration and the stored transaction.

When multiple issuers are supported, the transaction must record which source is awaited. Mechanisms for identifying the issuer in the response, when supported, must be verified per library and protocol profile to avoid mixing a result from one provider into another provider's transaction.

## 9. Callback Checks Before Creating a Login Session

A general procedure:

1. Read the response according to the designed response mode.
2. Check that state is present and matches an acceptable contract format.
3. Look up an active transaction created by the application.
4. Check binding to the current session or browser.
5. Check that the transaction is not already completed or claimed by another handler.
6. Confirm required source and context constraints.
7. If it is an error response, handle it within that transaction without creating an authenticated session.
8. If it is a code, execute the exchange using stored configuration.
9. Verify the token result per the library, including the sent nonce where applicable.
10. Only after success, establish the application session and redirect to a validated internal target.

Do not use an unverified ID token to pick a user, grant permissions, or create a session first and check the signature later.

### Do not skip state when handling errors

An `error` response still needs to be correlated to the right transaction if the protocol and flow include state. Otherwise, someone else can inject an error unrelated to the current transaction to disrupt session state or UX.

For invalid responses, show a generic error and allow starting a new transaction per design. Do not try to recover by accepting callbacks missing required bindings.

## 10. Nonce Is Checked Together with the Entire ID Token

Checking nonce is one part—not the entirety—of ID token verification.

Conditions the library should handle under the OIDC profile include:

- Issuing source matches the trusted issuer.
- Signature and algorithm are accepted.
- ID token audience matches the client.
- Conditions related to authorized party where applicable.
- Timestamps and other validity conditions.
- Nonce matches the transaction's value if nonce was requested.

A valid nonce in a token created by an untrusted source is still not valid login proof. Similarly, a properly signed ID token whose nonce does not belong to the pending transaction must be rejected under that contract.

Do not overwrite the expected nonce with the newly received value to force the comparison to succeed. Do not skip the check when the token lacks a nonce if the transaction requires one.

## 11. Single-Use Processing and Preventing Concurrent Callbacks

Authorization codes and login transactions should not be treated as data that can be reprocessed arbitrarily.

Two callback requests may arrive nearly simultaneously due to a page reload, browser resend, or a replay attempt. If both see the transaction as `PENDING`, the application could execute two code exchanges or create inconsistent sessions.

A state model may look like:

```text
PENDING
  -> PROCESSING
  -> COMPLETED

or

PENDING/PROCESSING
  -> FAILED or EXPIRED
```

Transitioning from `PENDING` to `PROCESSING` must be atomic according to the storage mechanism used. Another callback must not run concurrently against the same transaction.

### A timeout does not mean the code is unused

If the token endpoint call times out, Keycloak may have already processed the code even though the response did not reach the client. Do not reopen the transaction unconditionally and loop indefinitely.

Follow library behavior and recovery design. A safe approach is typically to close out the indeterminate transaction and start a new one, rather than arbitrarily reusing old state, nonce, and code.

Do not create an authenticated session from an unverified response just to avoid asking the user to log in again.

## 12. Multiple Tabs and Multiple Transactions

A common bug is having only a single storage slot:

```text
session.currentState = latest_state
session.currentNonce = latest_nonce
```

If tab A starts first and tab B overwrites it, A's callback may be checked against B's data. The system will fail, or developers may be tempted to drop checks to make multiple tabs work.

### Per-transaction design

Use per-transaction records or an equivalent library mechanism:

```text
Browser session
  +-- transaction A: state-A, nonce-A, verifier-A
  +-- transaction B: state-B, nonce-B, verifier-B
```

Each callback may only match and process its own record. Limit the number of pending transactions and their lifetime to avoid accumulating unnecessary data.

For SPAs, a library may use per-tab storage or another mechanism. Do not switch to a shared store and roll custom handling without evaluating transaction collisions, XSS, and data lifecycle.

After establishing an authenticated session or rotating the session ID, define clear behavior for pending transactions. Do not sacrifice session binding just to keep every tab succeeding.

## 13. Cookies and Response Modes

Applications may manage browser binding using cookies. Configure protective attributes such as Secure, HttpOnly where appropriate, and SameSite according to the actual flow.

There is no single SameSite value that fits every response mode. A GET redirect callback and a cross-origin POST callback can behave differently regarding cookie transmission depending on the browser and cookie policies.

### When cookies do not come back

Causes to check include:

- SameSite does not fit the flow.
- Wrong cookie domain or path.
- Secure is set while the callback URL is generated as HTTP.
- Hostname differs between initiation and return.
- Browser policies or embedded environments block cookies.
- A reverse proxy causes the app to misread the public URL.

Do not solve this by dropping state checks or accepting any browser's transaction. Fix the configuration and use a flow the environment supports.

### Callbacks do not have to depend on iframes at all costs

Flows inside iframes or third-party contexts can be affected by browser policies. Use appropriate interaction patterns and SDKs; do not weaken session bindings just to preserve a silent experience no longer supported by the environment.

## 14. State and Post-Login Navigation Targets

Applications often need to remember the page the user wanted to open before logging in:

```text
/orders/123
```

That path can be stored in the transaction record while state remains a random correlation value. This avoids stuffing extra data into the URL and makes it easier to control the post-login target.

Do not use:

```text
state=https://outside.example/receive
```

and then redirect to that value without thorough validation.

### Integrity-protected state does not replace return URL policy

Even a signed return URL needs a clear creation source and acceptance rules. If the system is willing to sign any URL supplied by the caller, the signature does not turn an external URL into a safe target.

Prefer normalized internal targets allowed by policy. Do not forward the code, tokens, or full callback query string to the next destination.

After navigating, the application still checks page and API permissions. Storing the `/admin` path does not grant admin privileges on its own.

## 15. Creating an Application Session After Verification

Create or elevate a session to authenticated only after completing required protocol and policy checks.

Session information may include:

```text
User identifier by issuer and subject
Authentication time and context needed for policy
Token references in appropriate storage
Application data actually required
```

Do not use display name or email as an immutable key just because they appear in the ID token. Account linking rules must account for email changes, reuse, or differing verification sources.

### Preventing session fixation

After successful login, rotate or upgrade the session identifier per platform practice to avoid keeping a session ID already known or fixed by another party.

Session rotation must be designed alongside pending transaction management and multiple tabs. Use mechanisms supported by the library or framework; do not drop `browserBinding` checks when errors occur.

### Business CSRF is a separate problem

Login state does not automatically protect requests to change an email, transfer funds, or update data after the application session exists.

Cookie-based business endpoints still need CSRF protection and proper authorization checks. Do not reuse login state as a general CSRF token for the entire account lifetime.

## 16. Multi-Instance Deployments and High Availability

If transactions are held in one instance's memory, a callback hitting another instance may not find the state. The same happens if an instance restarts between steps.

Options to evaluate include:

- A shared transaction or session store suited to the architecture.
- Protected state storage provided by the library.
- Sticky session routing when part of the design.
- Failover, expiration, and transaction cleanup handling.

Sticky routing can reduce one class of failures, but it does not solve instance loss or single-use processing. Shared stores still need atomic operations so two callbacks cannot claim the same record.

### Clocks and lifetimes

Transaction lifetimes, token lifetimes, and session durations serve different purposes. Do not stretch transaction lifetimes to be very long just because users have long application sessions.

Synchronize infrastructure clocks and bound skew per appropriate verification mechanisms. When a transaction expires, start a new transaction rather than accepting stale values.

## 17. Observability Without Leaking Protocol Data

Useful operational information:

- Internal correlation ID containing no secrets.
- Expected client, realm, or issuer within appropriate scope.
- Failure stage: transaction not found, invalid browser binding, expired, nonce mismatch, or code exchange error.
- Handling instance and elapsed time between start and callback.
- Transaction status and final outcome.

Do not log full callback URLs, authorization codes, tokens, PKCE verifiers, or sensitive transaction data. State and nonce should also be avoided verbatim in logs since they could aid correlation or abuse of live transactions.

If correlation is needed, use references or values handled per operational policy, without turning log storage into a repository of protocol credentials.

User-facing messages should make clear that the transaction is no longer valid and can be restarted, without exposing session structure details or internal data.

## 18. Verification Matrix

| Case | Outcome to verify |
|---|---|
| Valid transaction, right browser | Full verification before creating session |
| Missing state | Login does not complete under stateful contract |
| Wrong or nonexistent state | Rejected, does not fall back to latest transaction |
| Valid state but from a different browser | Rejected due to session binding mismatch |
| Expired state | Not reused; allows starting a new transaction |
| Replayed callback | Same transaction is not processed again |
| Two concurrent callbacks | Only one handler claims the transaction |
| Wrong nonce | Session not created even if token signature is valid |
| ID token missing nonce when transaction requires it | Rejected per verification rules |
| Valid nonce but wrong issuer/audience | Rejected |
| Two login tabs | Each response matches only its corresponding transaction |
| Cookie blocked or wrong path | Controlled failure without dropping browser binding |
| Callback lands on another instance | Works per shared-state or recovery design |
| Token endpoint timeout | Does not reopen transaction and retry blindly |
| Disallowed external return URL | Does not redirect there |
| Error response from Keycloak | Correlated only to right transaction, no session created |

Use test accounts and test environments. You do not need to distribute real tokens to verify nonce handling; protocol test suites and data generated in controlled test environments can be used.

## 19. Diagnosing State or Nonce Mismatches

### State mismatch

Check:

1. Whether the pre-redirect cookie was created properly.
2. Whether the cookie came back on the callback.
3. Whether the transaction was overwritten by another tab.
4. Whether the transaction store is shared across required instances.
5. Whether hostname, scheme, and path before/after proxies are consistent.
6. Whether the transaction expired or was already used.
7. Whether the library is inadvertently starting two overlapping flows.

Do not recover by grabbing the latest state in the session and accepting any callback.

### Nonce mismatch

Check the exact ID token of the transaction, the sent nonce, and the stored expected value. Look for nonce reuse, multi-tab transaction collisions, stale token processing, or wrong issuer/client selection.

Do not fix this by accepting the nonce of any pending transaction. The response must match the specific transaction, not merely some value previously generated by the application.

## 20. Common Mistakes

| Mistake | Correction |
|---|---|
| State is a fixed string | Generate unpredictable per-transaction values |
| State is signed so session binding is unnecessary | Check integrity, browser binding, expiry, and single-use |
| Using the token's nonce as the expected nonce | Store value at initiation and compare after verification |
| Client secret replaces state and nonce | Keep each check for its intended purpose |
| One state slot for all tabs | Manage per transaction or use equivalent library mechanism |
| Missing cookie leads to dropping checks | Fix cookies, proxies, and flow properly |
| Having a code means logged in | Complete exchange and verification before session creation |
| Validly signed token skips nonce check | Enforce the full OIDC profile for the transaction |
| Accepting repeated callbacks so users can reload | Ensure single-use handling and design post-completion UX |
| Using state as an arbitrary redirect URL | Store and validate internal targets separately |
| Login state protects all subsequent requests | Design CSRF and authorization separately for business actions |

## 21. Self-Assessment Questions

1. Beyond having a value in the URL, what elements does state bind a response to?
2. How does nonce differ from PKCE verifier in where and when it is verified?
3. Why might a signed state still be insufficient against session mix-up?
4. When is an application permitted to create an authenticated session?
5. Should an ID token with the right nonce but wrong issuer be accepted?
6. What problem does a single session-wide state slot cause when opening multiple tabs?
7. At which layers should you investigate when a cookie fails to return to the callback?
8. When the token endpoint times out, why should you not assume the code is definitely unused?
9. Why can a callback hitting another instance fail even when Keycloak is healthy?
10. Do state and nonce replace CSRF protection for business operations?

State, nonce, and PKCE are valuable when they belong to a fully managed transaction. Generate fresh values per request, bind them to the initiating browser, verify results against expected sources, and process them only once. Only an application session created after those checks has a clear basis for representing an authenticated user.