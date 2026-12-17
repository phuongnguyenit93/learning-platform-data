# Multiple Tabs and Concurrent Login Requests

## 1. Objectives and Scope

This lesson belongs to the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module. The module distinguishes OAuth 2.0 for authorization from OpenID Connect (OIDC) for authentication, then explores authorization codes, PKCE, scopes, access tokens, ID tokens, token validation, session management, consent, refresh, and revocation in web, mobile, and service applications.

This lesson addresses a common scenario: a user opens multiple tabs or windows, starts multiple sign-in attempts before the first completes, or logs in concurrently across multiple identity providers. Each sign-in attempt is an independent transaction. If an application stores only one shared `state`, one `nonce`, or one `code_verifier`, transactions can overwrite each other's data, accept the wrong callback, or exchange an authorization code with the wrong verifier.

The objective is to design how each transaction is created, stored, looked up, consumed, and cleaned up so callbacks complete only the exact sign-in attempt that initiated them. The content applies to web apps, SPAs, mobile/native apps, and backend architectures, independent of Java or Spring Security.

After this lesson, learners can:

- Explain why every authorization request must have its own `state`, PKCE verifier/challenge, and `nonce`.
- Design a transaction store supporting multiple pending requests without overwriting one another.
- Bind callbacks to the exact tab, browser session, client, and issuer.
- Handle duplicate callbacks, concurrent callbacks, expired transactions, login cancellations, and token exchange errors.
- Manage session rotation and prevent two tabs from silently logging two different accounts into the same session.
- Choose suitable transaction storage for BFF, SPA, and native applications.

## 2. Why Do Multiple Tabs Expose Design Flaws?

A naive implementation might hold pending values in a single shared set of variables:

    pending_state
    pending_nonce
    pending_code_verifier

A user opens Tab A and starts signing in. The application generates state A, nonce A, and verifier A and saves them in those variables. Before Tab A returns, the user opens Tab B and starts signing in again. The application overwrites them with state B, nonce B, and verifier B.

When Callback A returns, only B's data remains. Several failures can happen:

- State A mismatches, causing a legitimate login to be rejected.
- The application looks up verifier B by mistake and sends it with code A; the token endpoint rejects PKCE.
- If `state` or PKCE checks are skipped to "fix the bug," the application may accept the wrong response or create a session hijacking vulnerability.
- Callback B arriving before A can cause state to be consumed out of the expected order.
- An old or replayed callback can affect the new session if the application fails to mark the transaction as used.

The root cause is treating pending login state as a single set of values. The right approach is to treat every authorization request initiation as an independent **authentication transaction** with its own identifier, data, and lifecycle.

## 3. What Must a Login Transaction Store?

Each sign-in attempt creates a separate record. At minimum, the record should contain:

| Field | Purpose |
|---|---|
| Transaction ID or state | Locates the right transaction when the callback returns |
| Browser/session binding | Proves the callback belongs to the browser session that initiated the transaction |
| Client ID | Records which client created the authorization request |
| Issuer/provider ID | Records the selected authorization server |
| Authorization endpoint | Endpoint selected from trusted configuration/discovery |
| Token endpoint or issuer reference | Exchanges the code at the exact authorization server for the transaction |
| Redirect URI | URI sent in the authorization request that must be matched during code exchange |
| Code verifier | Temporary secret used for PKCE verification at the token endpoint |
| Nonce | Value that must match the `nonce` claim in the OIDC transaction's ID token |
| Requested scope/resource | Requested permissions and target APIs |
| Created time / expiry | Bounds the lifetime of the transaction |
| Return destination | Validated internal page the user intends to reach after sign-in |
| Status | `pending`, `processing`, `completed`, `failed`, or `cancelled` status |

Not every system needs to duplicate every field verbatim. An issuer reference may be stored to look up trusted configuration, provided that configuration cannot shift transaction semantics while a callback is pending.

`state`, `nonce`, and `code_verifier` serve distinct roles:

- **State** correlates the authorization response with the client-initiated transaction and helps defend against CSRF/login CSRF.
- **Code verifier** proves the party exchanging the authorization code holds the temporary secret of the PKCE transaction.
- **Nonce** binds the ID token to a specific OIDC authentication request.

Every transaction needs separate values for all three. Never reuse `state`, `nonce`, or verifier across tabs or attempts.

## 4. Creating and Storing Independent Transactions

### 4.1. Generating Values for Each Sign-In Attempt

When a user initiates login in a tab:

1. The client generates a fresh `state` via a CSPRNG, unpredictable and distinct from active transactions.
2. The client generates a fresh `code_verifier` per RFC 7636, satisfying length and character set rules.
3. The client computes `code_challenge` from the verifier using `S256`.
4. If OIDC, the client generates a fresh `nonce` for the transaction.
5. The client stores these values alongside issuer, redirect URI, scope/resource, and browser/session binding in a transaction record.
6. The client sends the authorization request carrying the corresponding `state`, `code_challenge`, and `nonce`.

Do not use timestamps, incrementing numbers, emails, user IDs, or tab IDs as `state`. Those values are predictable or not guaranteed unique. A tab ID also cannot substitute for `state` because it does not prove the callback belongs to the initiated transaction.

### 4.2. Using State as a Lookup Key, Not Arbitrary Payload Storage

`state` should be an opaque, random string carrying no sensitive information. Do not stuff JSON containing redirect URLs, verifiers, issuers, user IDs, or tokens into `state` and trust its contents at callback. If data needs to be carried, store it server-side and use `state` solely to look up the record.

Example transaction store structure:

    transaction_store[state_hash] = {
      browser_binding: browser_session_id,
      issuer_id: "corporate-idp",
      client_id: "web-client",
      redirect_uri: "https://app.example.com/oidc/callback",
      code_verifier: "...",
      nonce: "...",
      scopes: ["openid", "profile"],
      return_path: "/account",
      created_at: "...",
      expires_at: "...",
      status: "pending"
    }

This is a conceptual structure, not a mandatory schema. `state` may be hashed before storage as a lookup key to reduce impact if the transaction store is read unauthorized. `code_verifier` and sensitive data must be protected according to the storage environment.

### 4.3. Never Use a Single Shared Storage Key Across Tabs

Never store `state`/verifier/`nonce` under fixed keys like `pending_state` or `current_verifier` and overwrite them on each login. Use one record per transaction, looked up by `state` or a random transaction ID.

If one tab starts two consecutive login attempts, each attempt must also receive its own record. When a user cancels one attempt, cancel only that record; do not wipe out pending transactions from other tabs unless logout or security policy requires it.

## 5. Binding Transactions to Browser Session and Tab

### 5.1. Browser/Session Binding

In web apps with a backend, `state` must be linked to the browser session that initiated login. A common approach stores a browser/session identifier in a secure cookie and records the matching binding value in the transaction record. When the callback returns, the backend finds the record by `state` and verifies that the current cookie/session matches the stored binding.

Session cookies should use HTTPS and appropriate attributes such as `Secure`, `HttpOnly`, and `SameSite`. The `SameSite` setting must align with the response mode:

- With top-level GET callbacks typically used in query response mode, `SameSite=Lax` cookies can usually be sent on safe top-level navigations.
- With cross-site POST callbacks such as `form_post`, `Lax` cookies may not be sent; `SameSite=None; Secure` along with appropriate CSRF protections may be required.

Do not choose `SameSite` using a one-size-fits-all configuration without testing response modes and actual browser behavior. Cookies do not replace `state` or PKCE.

### 5.2. One Browser Session Can Hold Multiple Transactions

Multiple tabs usually share cookies within the same browser profile. That does not mean tabs must share `state` or verifiers. The backend can store multiple transactions bound to the same browser session:

    browser_session_42
       |
       +-- transaction A: state A, verifier A, nonce A, issuer A
       |
       +-- transaction B: state B, verifier B, nonce B, issuer B
       |
       +-- transaction C: state C, verifier C, nonce C, issuer C

A callback carrying `state` B must look up only transaction B. Never pick "the newest transaction" or "the most recent transaction" by time, because callback arrival order is not guaranteed to match initiation order.

### 5.3. Is Binding to the Exact Tab Necessary?

`state` and browser/session binding are the primary correlation mechanisms. If an app needs to remember which tab started a transaction to restore the right screen, it can store a tab-local transaction handle or return destination in the record. Do not use a tab ID as sole security proof; callbacks can open in the same tab, another window, or change due to browser behavior.

For SPAs, `sessionStorage` is partitioned per tab and can be useful for storing that tab's transaction. However, certain ways of opening or duplicating tabs can copy initial state; therefore, `state` must still be random, each transaction must have its own key, and callbacks must consume transactions once. Never use a single fixed `sessionStorage` key for every login.

`localStorage` is shared across same-origin tabs. If used as a transaction store, key records by transaction and handle concurrency; never overwrite a single pending variable. XSS can read web storage data, so neither `sessionStorage` nor `localStorage` should be considered secret storage safe from malicious scripts. When tokens and verifiers should stay out of the browser, consider a BFF holding transactions and tokens on the server.

## 6. Handling Concurrent and Duplicate Callbacks

### 6.1. Looking Up the Transaction by State

When a callback arrives:

1. Read `state` from the authorization response.
2. Look up the exact transaction record using `state` or its hash.
3. Verify the record exists, is unexpired, and is in `pending` status.
4. Validate browser/session binding, client, issuer, and matching callback route.
5. Validate the response issuer if the system supports multiple authorization servers, such as the `iss` parameter under RFC 9207.
6. Only after all correlation checks pass should the transaction advance to token exchange.

Never take the issuer, token endpoint, or verifier from externally supplied callback parameters. Those values must come from the transaction record and trusted configuration.

### 6.2. Consuming Transactions Atomically

Two identical callbacks can arrive almost simultaneously due to page reloads, proxy retries, or the browser reopening a URL. The backend needs an atomic operation so only one request can transition a record from `pending` to `processing`:

    pending --atomic claim--> processing
        |                         |
        |                         +-- token exchange succeeds --> completed
        |                         |
        |                         +-- error/uncertain outcome --> failed
        |
        +-- expired or user cancelled --> expired / cancelled

Another request seeing `processing` or `completed` must be rejected as a duplicate callback. Never allow two concurrent requests to grab the verifier and exchange the same authorization code.

After token exchange succeeds, mark the transaction `completed`/`consumed` and disallow reuse. If the token endpoint returns an error or the connection drops leaving the client unsure whether the code was consumed, do not replay the code endlessly. Typically a fresh authorization request is needed to obtain a new code.

### 6.3. Do Not Let Old Callbacks Alter a New Session

Expired, cancelled, or completed transactions must be rejected. Never resurrect a record simply because a callback contains a valid-looking `state`. Never accept a callback when no matching transaction exists, even if the code looks valid.

If a callback is reopened from browser history, the client should display a message that the transaction already completed or expired and direct the user to start a new sign-in. Never resend the code to the token endpoint.

## 7. Handling Multiple Issuers and Multiple Accounts

A user can initiate login across two different providers in two tabs. Each transaction must retain its chosen issuer, authorization endpoint, token endpoint or issuer reference, and its own token verification rules.

Example:

| Tab | Issuer | State | PKCE verifier | Nonce |
|---|---|---|---|---|
| A | Corporate provider | state A | verifier A | nonce A |
| B | Partner provider | state B | verifier B | nonce B |

When Callback B returns first, the backend uses only transaction B's data. Never use A's token endpoint simply because A was the most recently used issuer. After exchanging the code, the OIDC client must verify the ID token against transaction B's issuer and `nonce`.

If an application supports multiple issuers, check the issuer in the authorization response under RFC 9207 when supported, or use separate redirect URIs per issuer as an appropriate mix-up mitigation. Having `state` alone is insufficient if the application fails to keep the issuer bound to each transaction.

### 7.1. Two Tabs Signing Into Different Accounts

A trickier case is Tab A signing into Alice's account and Tab B signing into Bob's account. If both callbacks complete within one browser session, the application should not silently apply the later result to replace the identity of an already signed-in session.

Define a clear policy:

- If the session is unauthenticated, the first completing transaction can establish the session; the next transaction must check whether the new identity matches the current principal.
- If the principal is identical, the application can handle the second completion idempotently or ask the user to continue in the current session.
- If the principal differs, do not automatically swap accounts. Reject the second transaction or require an explicit, confirmed, CSRF-protected account-switch action.
- If the product supports multiple concurrent accounts, each account needs an isolated profile/session context rather than overwriting the principal inside a single session cookie.

This policy prevents a login race where one tab displays one account while other tabs or the backend operate under a different account.

## 8. Session Rotation When Multiple Transactions Are Pending

After successful authentication, applications typically rotate the session identifier to mitigate session fixation. However, if transactions A and B were both bound to the pre-login session ID, rotating the session after Callback A can prevent Callback B from matching the old browser/session binding.

There are three design options:

1. **Keep transaction binding independent of the authenticated session ID.** Use a separate, random, secure browser transaction context to bind pending transactions; the login session still rotates upon authentication.
2. **Migrate remaining pending transactions to the new session in a controlled manner.** After rotating the session, update the binding for `pending` transactions belonging to the old browser context in an atomic operation; never migrate `expired`, `cancelled`, or `completed` transactions.
3. **Cancel remaining transactions after the first login.** This is simple and safe if the product accepts asking other tabs to sign in again. Show a clear message instead of letting later callbacks fail confusingly.

Do not keep the old session ID unchanged just so remaining tabs keep working. That can negate the benefits of session rotation. Also never blindly migrate every transaction from an old browser context to any new session; verify the relationship to the initiating browser.

If two callbacks complete concurrently, setting the principal and rotating the session must be synchronized. Use compare-and-set or an appropriate lock so only one result establishes the initial session. The other callback must read the new state and apply the same-principal/account-switch policy.

## 9. Cancellation, Expiration, and Transaction Errors

Every transaction needs clear expiration and terminal states:

| Scenario | Handling |
|---|---|
| User cancels login | Mark that exact transaction `cancelled`; leave other transactions untouched |
| Authorization server returns error | Match `state`, record the error for the corresponding transaction, and close the transaction |
| Transaction expired | Reject callback and ask user to start a new flow |
| Callback missing `state` | Reject; do not guess transaction by tab or time |
| `state` not found | Reject and write audit log free of credentials |
| `state`/session binding mismatch | Reject callback, do not exchange code |
| Code already used or duplicate callback | Reject; do not attempt code exchange again |
| PKCE verifier mismatch | Abort token exchange; do not downgrade checks |
| Response issuer mismatch | Reject transaction and do not send code to token endpoint |
| Token endpoint error with unknown outcome | Do not blindly replay code; start a new transaction when needed |
| Logout | Cancel pending transactions per session policy and delete related transaction data |

Transaction lifetimes must align with authorization code lifetimes and authorization server policies. Do not keep verifiers and nonces longer than necessary. Purge completed, cancelled, or expired transactions on a bounded schedule; cleanup must never delete an active `processing` transaction by mistake.

## 10. Design by Application Type

### 10.1. Web App with Backend or BFF

This is the easiest environment for managing multiple transactions because the backend can maintain a centralized transaction store. Each authorization request generates its own `state` and its own record, bound to the browser session context. Session cookies use `Secure`, `HttpOnly`, and `SameSite` matched to the response mode.

Callbacks look up by `state`, verify binding, and atomically claim the record before exchanging the code. The backend holds the verifier and tokens; the browser never needs to read them. After login, the backend rotates the session ID and applies its policy to any remaining pending transactions.

Do not use a single session field such as `currentState` or `currentCodeVerifier` if that field gets overwritten when another tab starts signing in. Use a per-key transaction table/store with TTLs.

### 10.2. Single-Page Application

An SPA is a public client and cannot retain a client secret. Each tab needs an independent transaction, usually stored keyed by `state` in `sessionStorage` or managed by a BFF. Never use a single global key like `oauth_state` or `pkce_verifier` across the whole origin.

If using `sessionStorage`, save a separate record per `state` and delete that exact record after callback/cancellation/expiration. Never treat `sessionStorage` as XSS-proof; scripts running on the same origin can read the data. Do not place access tokens or verifiers in URLs.

If multiple tabs need to share a session, consider a BFF so transactions and tokens remain server-side. A BFF must handle atomic callbacks, cookies, CSRF, and session rotation; a BFF architecture does not automatically resolve two-account conflicts.

### 10.3. Mobile/Native

Native apps can have multiple pending login requests, such as signing into a corporate account and connecting a partner account. Each request needs its own `state`, verifier, `nonce`, and issuer. Store transactions in memory or appropriate secure storage, look up callbacks by `state`, and consume once.

Use the system browser and an app-bound redirect URI. When the app receives a deep link or claimed HTTPS link, never grab the verifier from the most recent sign-in; locate the exact transaction by `state`. If the app was terminated and reopened, restore only transactions that remain unexpired with valid binding.

### 10.4. Services and Workloads

Background services generally have no multiple tabs or user agents; authorization code flows should not be used merely to simulate user interaction. For workloads, use Client Credentials or an appropriate workload identity.

If a frontend starts an authorization code flow on behalf of a user and the backend continues processing, the backend must preserve the transaction context and bind tokens to the right user/session. Subsequent service-to-service calls need separate audiences and appropriate permissions rather than reusing a browser login transaction.

## 11. Callback Processing Algorithm Example

The pseudocode below illustrates transaction correlation and consumption principles. It does not replace a vetted OAuth/OIDC library.

    function handleCallback(request):
        state = request.query["state"]
        if state is missing:
            reject()

        tx = transactionStore.find(hash(state))
        if tx is missing:
            reject()

        if tx.expiresAt <= now():
            transactionStore.markExpired(tx.id)
            reject()

        if tx.status != "pending":
            rejectDuplicateOrInProgress()

        if not matchesBrowserBinding(request, tx):
            reject()

        if not matchesExpectedIssuer(request, tx):
            reject()

        if not transactionStore.compareAndSet(
            tx.id, "pending", "processing"
        ):
            rejectDuplicateOrInProgress()

        try:
            tokens = exchangeCode(
                issuer = tx.issuer,
                tokenEndpoint = tx.tokenEndpoint,
                clientId = tx.clientId,
                redirectUri = tx.redirectUri,
                code = request.query["code"],
                codeVerifier = tx.codeVerifier
            )

            validateTokens(tokens, tx.issuer, tx.clientId, tx.nonce)
            establishSessionWithAccountPolicy(tokens, tx)
            transactionStore.markCompleted(tx.id)
        catch error:
            transactionStore.markFailed(tx.id)
            showSafeError()

In real deployments, handle authorization error responses separately, support `query`/`form_post` response modes, callback parsing, the `iss` parameter, token endpoint authentication, and ambiguous network failures. Never log codes, verifiers, tokens, or secrets.

## 12. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| One shared `state` across all tabs | Callbacks overwrite or match the wrong transaction | Separate random `state` per transaction |
| One shared PKCE verifier | A tab's code may be exchanged with the wrong verifier or weaken binding | Separate verifier per transaction |
| One shared `nonce` | An ID token from another transaction may be cross-matched | Separate `nonce` verified per transaction |
| Storing issuer globally | One provider's callback may hit another provider's endpoint | Store issuer/token endpoint inside each transaction |
| Selecting the newest transaction | Out-of-order callbacks fetch the wrong verifier | Look up strictly by `state` |
| Not binding `state` to browser session | Callbacks from another browser can enter the current session | Check browser/session binding |
| Non-atomic transaction consumption | Concurrent callbacks can exchange the code multiple times | Atomic claim `pending` → `processing` |
| Clearing all transactions when one tab cancels | Breaks valid logins in other tabs | Cancel only the matching transaction |
| Ignoring session rotation | Pending callbacks fail or pass stale binding checks | Separate browser transaction context, migrate controlledly, or cancel pending |
| Later tab overwrites earlier tab's account | Session silently switches identity | Clear principal/account-switch policy |
| Single shared key in `localStorage` | Tabs overwrite each other's data | Per-transaction key or server-side BFF |
| Trusting callback solely because `code` exists | Code injection / login CSRF | `state`, PKCE, `nonce`, and issuer binding |

## 13. Multi-Tab and Multi-Transaction Test Checklist

- [ ] Two tabs starting sign-in nearly simultaneously generate two distinct `state` values.
- [ ] Each transaction has its own `code_verifier` and `nonce`.
- [ ] Callback B arriving before Callback A still retrieves transaction B.
- [ ] Callback A cannot obtain transaction B's verifier, `nonce`, or issuer.
- [ ] Callbacks missing `state`, with wrong `state`, or with expired `state` are rejected.
- [ ] Callbacks submitted from a different browser/session are rejected.
- [ ] Out of two concurrent callback requests carrying the same `state`, only one claims the transaction.
- [ ] Replayed callbacks after `completed` do not exchange the code again.
- [ ] Cancelling Tab A leaves transaction B intact.
- [ ] Expired transactions are purged without deleting `processing` transactions.
- [ ] Multiple issuers are stored separately per transaction; codes go only to the matching issuer's token endpoint.
- [ ] OIDC ID tokens are matched against the exact transaction's `nonce`.
- [ ] Session rotation does not inadvertently let pending callbacks bypass old bindings or fail unexpectedly.
- [ ] Two tabs logging into two different principals do not silently overwrite the same session.
- [ ] No `state`, verifier, `nonce`, code, or token appears in logs or URLs after processing.
- [ ] SPAs do not share one web storage key; BFF/native transaction stores have TTLs and atomic consumption.

## 14. Practice Exercises

1. A user opens Tab A and Tab B, starting OIDC login in each. Draw two transaction records and identify each tab's `state`, verifier, `nonce`, issuer, and redirect URI.
2. Callback B arrives before A. Explain why you must not pull the verifier from the most recently created transaction and describe the right lookup method.
3. Two callbacks with the same `state` arrive concurrently. Propose transaction statuses and an atomic operation so only one callback exchanges the code.
4. Tab A is cancelled while Tab B is still waiting. Identify which data must be deleted and which must be kept.
5. A user logs into Alice in Tab A and Bob in Tab B. Propose a policy so the session never silently switches from Alice to Bob.
6. Callback A completes and the session ID rotates. Tab B returns with the old transaction binding. Compare using a separate browser transaction context, migrating pending transactions, and cancelling remaining transactions.
7. An SPA stores `state` and verifier in `localStorage` under two fixed keys. Analyze the race condition and propose a per-transaction storage layout or BFF design.

## 15. Key Terms

| Term | Meaning |
|---|---|
| Authentication transaction | A single authorization/authentication attempt awaiting callback and token exchange |
| State | Random value used to locate and verify a callback transaction |
| Code verifier | Temporary secret unique to a single PKCE transaction |
| Code challenge | Value derived from the verifier and sent in the authorization request |
| Nonce | OIDC value verified inside the ID token of the corresponding transaction |
| Browser/session binding | Link tying a transaction to the initiating browser context |
| Transaction store | Storage holding pending transactions and lifecycle statuses |
| Atomic claim | Atomic operation ensuring only one callback transitions `pending` to `processing` |
| Session rotation | Replacing the session identifier after sign-in or privilege change |
| Login CSRF | Tricking a victim's browser into completing sign-in into an unintended account |
| Account switch | Switching the active session to another principal through a controlled action |

When supporting multiple tabs, treat every sign-in attempt as an independent transaction from `state` creation until the callback completes or expires. Look up by `state`, keep verifiers and nonces separate, bind transactions to browser context, consume callbacks atomically, and enforce a clear account policy. That way, callback order never misbinds data or session identity.
