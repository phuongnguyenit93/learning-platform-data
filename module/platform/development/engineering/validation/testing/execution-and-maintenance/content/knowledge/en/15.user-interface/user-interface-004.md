# Isolating Sessions, Cookies, localStorage, and User Data

UI tests often run multiple tests, multiple tabs, and multiple accounts on the same machine or browser process. If tests share sessions, cookies, or localStorage, one test logging in can cause another test to appear logged in automatically; one test switching tenants can cause another test to see wrong data; one test logging out can wipe state needed by a test running in parallel. The result is tests that pass when run alone but turn flaky when run across the full suite.

Isolating user state requires addressing both data inside the browser and data on the server. Browser context, cookie jar, localStorage, sessionStorage, IndexedDB, cache, and service workers each have distinct lifecycles. Accounts, tenants, server-side sessions, and business records are stored in backend systems. Simply clearing cookies or calling `localStorage.clear()` is not enough to guarantee a user is completely isolated.

## 1. Layers of State to Distinguish

User state in a test can reside across multiple layers:

| Layer | Sharing Scope | Example | Common Isolation Approach |
|---|---|---|---|
| Browser process | Can hold multiple browser contexts/profiles. | Chrome/Firefox process. | Manage a separate context or session per test/worker. |
| Browser context/profile | Tabs within the same context typically share cookies and storage by origin. | Playwright `BrowserContext`, browser profile. | Create a fresh context/profile for each test or user. |
| Cookie jar | Shared across tabs in the same context per domain/path and cookie attributes. | Session cookie, refresh token cookie. | Dedicated cookie jar; use browser APIs to clear cookies. |
| localStorage | Scoped by origin, shared across tabs within the same context. | Access token, preferences, selected tenant. | Fresh context or clear per origin. |
| sessionStorage | Scoped by origin and top-level browsing context (typically per tab). | Wizard state or temporary tab data. | Fresh tab/context or clear inside the target tab. |
| IndexedDB and Cache Storage | Scoped by origin within a browser context. | Offline data, app cache, client-side records. | Fresh context or origin-specific cleanup. |
| Service worker | Registered per origin and can control multiple pages in a context. | Background sync, request interception, offline cache. | Fresh context or unregister when reusing profiles. |
| Server-side session | Managed by the backend; may persist even after the browser deletes cookies. | Session ID, refresh token record, server-side login state. | Logout/revoke or cleanup via approved test admin APIs. |
| Business data | Stored in databases/services. | User profile, order, cart, permissions, tenant data. | Dedicated fixtures, owner/run IDs, and scoped cleanup. |

The key point is that each layer has a different scope. Two tabs can have separate `sessionStorage` while still sharing cookies and `localStorage`. Two browser contexts can run in the same process yet keep separate cookie jars and storage. Two separate contexts can still log into the same backend account and edit the same order concurrently.

## 2. Browser Context and Profile Are the Primary Isolation Boundary

A browser context is an independent browsing session within a browser process. In Playwright, each `BrowserContext` maintains its own cookie jar and browser storage. Creating a new context is usually the simplest way to start a test with a clean browser state.

```text
                 Browser process
                        |
          +-------------+-------------+
          |                           |
     Context A                   Context B
          |                           |
     Cookie jar A                 Cookie jar B
     localStorage A               localStorage B
     IndexedDB A                  IndexedDB B
          |                           |
     Tab A1, Tab A2               Tab B1, Tab B2
```

Tabs in Context A can share cookies and localStorage by origin. Context B has separate browser state. However, if A and B both log in with the same backend user, server-side business data can still be shared.

### 2.1. Using a Fresh Context per Test

With Playwright Test, the default `page` fixture is created in a dedicated browser context for each test. If managing contexts manually, create and close the context within the test lifecycle:

```typescript
import { test, expect } from '@playwright/test';

test('starts with a clean browser session', async ({ browser }) => {
  const context = await browser.newContext({
    baseURL: process.env.BASE_URL!,
  });
  try {
    const page = await context.newPage();
    await page.goto('/account');

    await expect(page.getByRole('heading', { name: 'Sign in' }))
      .toBeVisible();
  } finally {
    await context.close();
  }
});
```

In regular test suites, prefer the `page`/`context` fixtures managed by Playwright Test to reduce lifecycle boilerplate. Create contexts manually only when multiple users or different configurations are needed in the same test.

### 2.2. Do Not Share a Page Across Multiple Tests

A page holds navigation, tab, form, dialog, and context-dependent storage state. Sharing a page across tests makes results order-dependent and can create unexpected interactions during parallel execution.

If a test needs multiple tabs for the same user, create multiple pages in the same context. If a test needs two different users, create two independent contexts instead of merely opening two tabs.

### 2.3. Close Contexts Even When Tests Fail

Close contexts in fixture teardown or `finally`. Closing a context terminates its pages and releases browser state belonging to that context. If a browser process or runner is killed, in-process teardown may not run; CI still needs process management and runner resource cleanup after jobs.

## 3. Cookies: Domain, Path, and Security Attributes

Cookies are commonly used to maintain sessions or store tokens. Cookies can be shared across multiple pages on the same domain per domain/path rules, so switching tabs does not create a new cookie jar.

Attributes to understand:

- `Domain`: Specifies the host/domain receiving the cookie. Host-only cookies apply only to the host that created them.
- `Path`: Restricts the URL path for which the browser sends the cookie.
- `Expires`/`Max-Age`: Lifetime duration.
- `Secure`: Sent only over secure connections per cookie rules.
- `HttpOnly`: Page JavaScript cannot read the cookie.
- `SameSite`: Controls cookie transmission in same-site/cross-site contexts.
- `Partitioned`: Supports partitioned cookies in browsers implementing CHIPS; scope is partitioned by top-level site.

Do not assume every cookie can be read or deleted via JavaScript. `HttpOnly` cookies do not appear in `document.cookie`; tests must use browser automation APIs or inspect corresponding HTTP behavior.

### 3.1. Clearing Cookies with Playwright

```typescript
const context = await browser.newContext({
  baseURL: process.env.BASE_URL!,
});
try {
  await context.clearCookies();
  const page = await context.newPage();
  await page.goto('/');
  // Run test with a cleared cookie jar.
} finally {
  await context.close();
}
```

In practice, a new context already starts with an empty cookie jar; `clearCookies()` is useful when intentionally reusing a context. The browser context's cookie-clearing API can remove `HttpOnly` cookies that JavaScript cannot access.

### 3.2. Verifying Session Cookies

If the test objective is to verify cookies have proper security attributes, use browser APIs to read cookie metadata or inspect redacted `Set-Cookie` response headers. Verify relevant attributes such as `HttpOnly`, `Secure`, `SameSite`, `Path`, and `Max-Age` per security requirements.

Do not log session cookie values to logs, screenshots, or test reports. To prove a cookie rotated or changed, compare presence, name, or required attributes instead of printing secret values.

### 3.3. Logout and Clearing Cookies Are Not the Same Action

Deleting cookies in the browser only stops the client from sending that cookie. Server-side sessions may remain valid until expiration or revocation. Logout tests must verify all of the following:

1. The browser no longer sends session credentials after logout per contract.
2. The server invalidated the session/refresh token if the system requires revocation.
3. Subsequent requests to protected resources after logout are rejected.
4. Back navigation does not expose sensitive cached page data.

Do not conclude logout is secure solely because the logout button navigates to the login page.

## 4. localStorage and sessionStorage

The two Web Storage APIs share a similar interface but differ in scope and lifecycle.

| Characteristic | localStorage | sessionStorage |
|---|---|---|
| Scope | By origin within a browser context. | By origin and top-level browsing context (typically a tab). |
| Sharing across tabs | Tabs on the same origin in the same context share it. | Tabs generally have separate storage; a tab opened from another tab may receive an initial copy in some cases. |
| Lifecycle | Persists across navigations and may persist across browser restarts depending on profile. | Tied to the page session/tab and usually cleared when the tab closes. |
| JavaScript access | Accessible from same-origin scripts. | Accessible from same-origin scripts in the corresponding tab. |
| Common uses | Preferences, client state, some tokens. | Wizard state, temporary per-tab data. |

Storage is bound by origin (scheme, host, and port). `https://app.example.test` and `http://app.example.test` are two different origins; `app.example.test` and `admin.example.test` are also different origins.

### 4.1. Clearing Storage by Origin

JavaScript can only manipulate storage for the current origin. Navigate to the target origin before calling it:

```typescript
const page = await context.newPage();
await page.goto('https://app.example.test/');

await page.evaluate(() => {
  localStorage.clear();
  sessionStorage.clear();
});
```

`localStorage.clear()` deletes all keys for the current origin in that context; do not run it on a shared context if another test relies on that data. `sessionStorage.clear()` clears storage only for the current tab/page session.

If an application spans multiple origins, handle each origin with an appropriate page or create a fresh context. You cannot clear storage for another origin by calling `localStorage.clear()` on the current page.

### 4.2. Do Not Confuse localStorage with Cookies

Tokens may be stored in localStorage or cookies depending on design. Clearing localStorage does not delete cookies; deleting cookies does not clear localStorage. When verifying unauthenticated behavior, check every credential mechanism the application actually uses.

### 4.3. Storage Events and Multiple Tabs

Modifying localStorage in one tab can dispatch a `storage` event to other same-origin documents in the context, excluding the document that made the change. This can trigger applications to synchronize login state across tabs.

Multi-tab tests must define expected behavior: should logging out in one tab immediately log out other tabs, or only when the next request is rejected? Use two pages in the same context to test localStorage/cookie sharing for the same user; use two contexts to test different users.

## 5. IndexedDB, Cache Storage, and Service Workers

Some applications store user data outside Web Storage:

- IndexedDB stores structured data and may contain multiple object stores.
- Cache Storage holds responses for service workers or offline applications.
- Service workers can intercept requests, serve cached content, or run background sync.
- Browser HTTP cache and application caches have their own lifecycles.

Clearing localStorage does not remove these data types. A test might still observe stale data even when `localStorage` is empty because the application reads from IndexedDB or Cache Storage.

### 5.1. Preferring Fresh Contexts/Profiles

A fresh context is the best option for isolating browser storage. When a persistent profile must be reused, implement explicit cleanup for IndexedDB, Cache Storage, and service workers per origin. These operations depend on browser APIs and page permissions; verify them in the supported browser environment.

Example cleanup in the current origin:

```typescript
await page.evaluate(async () => {
  const registrations = await navigator.serviceWorker.getRegistrations();
  await Promise.all(registrations.map(registration => registration.unregister()));

  const cacheNames = await caches.keys();
  await Promise.all(cacheNames.map(name => caches.delete(name)));

  if ('databases' in indexedDB) {
    const databases = await indexedDB.databases();
    await Promise.all(
      databases
        .filter(database => database.name)
        .map(database => new Promise<void>((resolve, reject) => {
          const request = indexedDB.deleteDatabase(database.name!);
          request.onsuccess = () => resolve();
          request.onerror = () => reject(request.error);
          request.onblocked = () => reject(new Error(
            `Deleting IndexedDB ${database.name} was blocked`
          ));
        }))
    );
  }
});
```

`indexedDB.databases()` is unavailable in some older browsers/versions; implement feature detection and an alternative strategy if target browsers lack support. Database deletion can be blocked if another tab/worker still holds an open connection. In test suites, closing the page/context after collecting evidence is usually safer than attempting to delete storage actively used by the application.

## 6. Authentication State and storageState

To save time, test suites sometimes log in once and save authentication state to initialize contexts for tests. Playwright supports saving and loading storage state.

```typescript
// Create auth state in a dedicated context.
const authContext = await browser.newContext({
  baseURL: process.env.BASE_URL!,
});
try {
  const page = await authContext.newPage();
  await page.goto('/login');
  await page.getByLabel('Email').fill('qa-user@example.test');
  await page.getByLabel('Password').fill(process.env.QA_TEST_PASSWORD!);
  await page.getByRole('button', { name: 'Sign in' }).click();
  await expect(page.getByRole('heading', { name: 'Dashboard' }))
    .toBeVisible();

  await authContext.storageState({ path: 'playwright/.auth/user.json' });
} finally {
  await authContext.close();
}

// Reuse state in an independent test context.
const userContext = await browser.newContext({
  baseURL: process.env.BASE_URL!,
  storageState: 'playwright/.auth/user.json',
});
// Close userContext in fixture teardown or finally after use.
```

This is an illustrative example; `process.env.QA_TEST_PASSWORD` must be supplied via the CI secret store. Do not write passwords into source files, YAML test fixtures, or reports.

### 6.1. Storage State Is a Sensitive Credential

Storage state files can contain cookies and localStorage tokens. Treat them as secrets:

- Place them in a gitignored directory.
- Do not commit them to the repository or attach them to public artifacts.
- Restrict read permissions and retention.
- Use test accounts with least-privilege permissions.
- Regenerate state when credentials are revoked or expire.
- Do not reuse one user's state for a test targeting a different user.

### 6.2. storageState Does Not Represent All Browser State

Storage state typically captures cookies and localStorage as supported by Playwright; an option exists to capture IndexedDB in supported versions. It is not a full browser profile snapshot. `sessionStorage`, service workers, Cache Storage, tab history, and arbitrary UI state are not automatically restored by this file alone.

If a test needs `sessionStorage`, initialize it explicitly in the new context/page using an origin-appropriate script, or perform the login/flow creating that state within the tab itself. Do not rely on `storageState` to restore `sessionStorage`.

### 6.3. Separating Auth State by User and Role

Create separate states per role or account, such as `buyer`, `support`, and `admin`. Do not switch roles in a state file by manually editing tokens or cookies. Permissions must be provisioned by the identity system/fixture and verified via actual behavior.

## 7. Isolating Multiple Users in the Same Test

Some flows require two interacting users, such as a buyer creating an order and support processing it, or an admin changing permissions while a regular user verifies access.

### 7.1. Using Dedicated Contexts per User

```typescript
import { test, expect } from '@playwright/test';

test('buyer and support see the same order with different permissions',
  async ({ browser }) => {
    const buyerContext = await browser.newContext({
      baseURL: process.env.BASE_URL!,
      storageState: 'playwright/.auth/buyer.json',
    });
    const supportContext = await browser.newContext({
      baseURL: process.env.BASE_URL!,
      storageState: 'playwright/.auth/support.json',
    });

    try {
      const buyerPage = await buyerContext.newPage();
      const supportPage = await supportContext.newPage();

      await buyerPage.goto('/orders');
      await buyerPage.getByRole('button', { name: 'Create order' }).click();
      const orderCode = await readCreatedOrderCode(buyerPage);

      await supportPage.goto(`/support/orders/${orderCode}`);
      await expect(supportPage.getByText(orderCode)).toBeVisible();
    } finally {
      await Promise.all([
        buyerContext.close(),
        supportContext.close(),
      ]);
    }
  }
);
```

Each user has an isolated cookie jar and localStorage. Order data remains shared backend data governed by permissions; the test must create its own order scoped by run ID and clean up upon completion.

### 7.2. Two Tabs Are Not Equivalent to Two Users

Opening two tabs in the same context normally shares cookies and localStorage. Logging in as User B in the second tab can cause the first tab to send User B's cookies as well. This invalidates access-control tests.

To test the same user across multiple tabs, use multiple pages in one context. To test two users, use two separate contexts or browser profiles.

### 7.3. Do Not Share Mutable Accounts Across Workers

Two separate contexts can still log into the same account. If a test modifies preferences, cart, password, tenant, or sessions for that account, other workers can be affected. Assign exclusive account leases for tests mutating state, or provision dedicated users per test run.

## 8. Server-Side User Data

Browser storage is only part of the state. The backend may store:

- User profile, roles, permissions, and memberships.
- Tenant, organization, and per-user configurations.
- Session records, refresh tokens, and logged-in devices.
- Carts, orders, saved searches, notifications, and preferences.
- Audit logs, login history, and security challenges.

Clearing localStorage does not delete this data. Logging out also does not necessarily delete profiles, carts, or orders. Distinguish product behavior from test cleanup.

### 8.1. Using Fixtures and Unique Identifiers

Create users or data per test run using traceable business keys, for example:

```text
run_id: run-1842
buyer: qa-buyer-run1842
support: qa-support-run1842
tenant: tenant-run1842
order: order-run1842-01
```

These are illustrative aliases, not credentials. If accounts are allocated from a pool, record the lease ID and return the lease after resetting to a clean state.

### 8.2. Authorization and Tenant Isolation

For multi-tenant tests, prepare at least two tenants and users belonging to each tenant. Verify User A cannot read or modify Tenant B's records even when knowing their IDs. Do not only check that menus are hidden in the UI; call the API/backend from the same user session to confirm authorization is enforced server-side.

When creating records, attach tenant ID and owner/run ID. Cleanup must filter by ownership scope; never wipe all data by user email or a shared tenant.

### 8.3. Cleaning Up Server-Side Data

After a test, clearly distinguish data to delete, data to retain as evidence, and immutable reference data. Prefer approved cleanup APIs or fixture managers. If using SQL, restrict by run ID/isolated tenant and respect foreign-key constraints.

If investigating a defect, necessary records may be kept with a retained status, owner, and expiry. Do not keep sessions/tokens alive longer than necessary; revoke temporary credentials if the test created them.

## 9. Isolation in Selenium/WebDriver

In Selenium, a new WebDriver session typically creates a separate browser session/profile managed by the driver. Create a driver per test or worker via fixture lifecycle, then call `quit()` during teardown.

```java
WebDriver driver = new ChromeDriver(options);
try {
    driver.get("https://app.example.test");
    // Test uses a dedicated browser session.
} finally {
    driver.quit();
}
```

If reusing the same session, clear cookies and Web Storage within the current origin:

```java
driver.get("https://app.example.test");
driver.manage().deleteAllCookies();

JavascriptExecutor js = (JavascriptExecutor) driver;
js.executeScript("window.localStorage.clear();");
js.executeScript("window.sessionStorage.clear();");
driver.navigate().refresh();
```

The code must navigate to the right origin before accessing Web Storage. Per WebDriver, `deleteAllCookies()` deletes cookies applicable to the current document's domain in that session; `localStorage.clear()` and `sessionStorage.clear()` handle only the current origin/tab. If the application uses multiple origins, IndexedDB, or service workers, this reset is incomplete. A fresh WebDriver session is generally more reliable than reusing a stateful profile.

Do not share a single WebDriver instance across tests running in parallel. Each worker needs its own driver/session; when using Selenium Grid, each test creates a new session and terminates it properly.

## 10. Isolation Scope by Test, Worker, and Suite

Not every resource needs recreation for every test. Choose scope based on state mutability and allocation cost.

| Scope | Use When | Risks to Manage |
|---|---|---|
| Per test method | Test mutates session, cookies, user preferences, or business data. | Higher login/initialization time. |
| Per test class | Tests share immutable fixtures or follow an explicitly reset flow. | Tests may leak state if teardown is incomplete. |
| Per worker | Worker executes tests sequentially and accounts/contexts are exclusively leased. | Leftover state between tests on the same worker. |
| Per suite | Only for immutable reference data or shared stateless services. | One global change can affect many tests. |

### 10.1. Parallel Execution

When running in parallel, each test needs its own browser context and owned backend data. Do not reuse the same `storageState` if tests mutate account state; do not reuse the same account if any test logs out or changes passwords.

If multiple tests require the same read-only user, they can share an auth snapshot while still creating dedicated contexts per test. Confirm that server-side sessions allow multiple concurrent sessions and that tests do not mutate shared state.

### 10.2. Test Retries

When a test is retried after a failure, a new browser context does not automatically delete backend data created by the previous attempt. Use run IDs and attempt IDs to identify data; cleanup must cover resources from earlier failed attempts.

Do not reuse the same non-idempotent username or order code across retries if the backend retains the old record. Fixtures should use idempotency keys or allocate attempt-specific resources, then clean up by ownership.

## 11. Testing Logout, Session Expiry, and Session Fixation

Authentication tests must distinguish client state from server state.

### 11.1. Logout

A logout flow may:

1. Send a request to revoke or invalidate the session on the backend.
2. Delete cookies or client tokens.
3. Clear browser user-specific state if required by the product.
4. Navigate to a public/login page.
5. Reject subsequent requests using the old credential.

Tests should record confirmation that the credential was revoked without logging secret values. After logout, attempt to access a protected endpoint with the old session and verify rejection.

### 11.2. Session Expiry

Do not wait for real expiration durations if test clocks or test-specific TTL configurations are available. Use tokens/sessions with controlled expiry, or backend clock injection. After expiry, verify requests are rejected and the application redirects the user to the appropriate sign-in flow.

Do not alter the runner's system clock to force session expiry; doing so can disrupt the entire test process and TLS.

### 11.3. Session Fixation and Rotation

If the application rotates session IDs after login or privilege elevation, verify that the cookie/session identifier changes as required and that the old session is no longer accepted. Do not print session IDs to reports; compare the two values in memory and record only the verdict.

### 11.4. Browser Back and Cached Pages

After logout, use browser back navigation to verify sensitive pages do not keep showing cached data if security requirements dictate so. However, UI content remaining in browser memory does not prove the server-side session is still valid; test a protected request to confirm authorization enforcement.

## 12. Diagnosing State Leakage Defects

| Symptom | Possible Cause | Investigation Steps |
|---|---|---|
| Test is already logged in without logging in | Cookies or localStorage from a previous context/profile. | Create a fresh context and inspect loaded auth state. |
| User A sees User B's data | Shared account, cookie jar, tenant, or backend fixture. | Compare contexts, account leases, tenant IDs, and owner/run IDs. |
| Logout test causes another test to fail | Two tests share a context/account/session. | Separate browser contexts and mutable accounts. |
| Data remains after clearing localStorage | Cookies, IndexedDB, Cache Storage, or backend state. | Identify the actual data source and clean up the right layer. |
| Test passes alone, fails in parallel | Shared account, browser profile, localStorage, or backend records. | Attach worker/run IDs and inspect ownership/parallel fixtures. |
| Test fails after retry | Backend data from prior attempt still exists. | Use attempt IDs and clean up prior resources by owner. |
| API calls still succeed after logout | Server session not revoked or another token remains valid. | Retry protected request with old credential and check server revocation. |
| Switching user in tab 2 switches tab 1 | Shared cookies/localStorage within the same context. | Use a separate context per user. |
| Stale data reappears after refresh | Service worker, cache, or IndexedDB. | Inspect origin storage and run in a fresh context. |

During investigation, record test run ID, worker ID, context/page label, account alias, tenant alias, and origin. Never log cookie values, tokens, passwords, or real personal data.

## 13. Evidence and Privacy

Screenshots, videos, traces, and browser logs can contain usernames, emails, addresses, account contents, or sensitive data. Evidence must be sufficient to reproduce bugs while remaining data-minimized.

Recommended practices:

- Use dummy accounts and synthetic data dedicated to testing.
- Redact tokens, cookies, passwords, and personal info before saving artifacts.
- Do not capture admin pages displaying user data outside test scope.
- Restrict artifact read permissions and retention periods.
- Tie evidence to test run/test case IDs rather than real usernames.
- Collect necessary evidence before cleaning up browser/server state.
- Revoke sessions and delete temporary credentials after tests.

Do not attach `storageState` files to ordinary reports. If required in CI, store them in a secret-protected workspace and delete them once the job finishes.

## 14. Example: Clean Login Test and Logout Verification

The example below uses a fresh Playwright context to verify login, then confirms the old session is no longer accepted after logout:

```typescript
import { test, expect } from '@playwright/test';

test('logout invalidates the current session', async ({ browser }) => {
  const context = await browser.newContext({
    baseURL: process.env.BASE_URL!,
  });
  try {
    const page = await context.newPage();
    await page.goto('/login');

    await page.getByLabel('Email').fill('qa-user@example.test');
    await page.getByLabel('Password').fill(process.env.QA_TEST_PASSWORD!);
    await page.getByRole('button', { name: 'Sign in' }).click();
    await expect(page.getByRole('heading', { name: 'Dashboard' }))
      .toBeVisible();

    const cookiesBeforeLogout = await context.cookies();
    expect(cookiesBeforeLogout.some(cookie => cookie.name === 'session'))
      .toBeTruthy();

    await page.getByRole('button', { name: 'Log out' }).click();
    await expect(page).toHaveURL(/login/);

    const protectedResponse = await page.request.get(
      new URL('/api/me', process.env.BASE_URL!).toString()
    );
    expect(protectedResponse.status()).toBe(401);

    const cookiesAfterLogout = await context.cookies();
    expect(cookiesAfterLogout.some(cookie => cookie.name === 'session'))
      .toBeFalsy();
  } finally {
    await context.close();
  }
});
```

This example assumes the application uses a cookie named `session`, `/api/me` returns `401` after logout, and logout clears the browser cookie. Adjust these details to match the actual contract. If the system uses tokens in localStorage or refresh tokens, add checks for those mechanisms. Do not print cookie values to output.

## 15. User State Isolation Review Checklist

### Browser and Storage

- [ ] Each test has its own browser context/profile according to the chosen scope.
- [ ] Pages or WebDriver sessions are not shared across parallel tests.
- [ ] Cookie jars are isolated and security attributes are verified when needed.
- [ ] `localStorage` is handled per target origin.
- [ ] `sessionStorage` is handled per target tab/page session.
- [ ] IndexedDB, Cache Storage, and service workers are accounted for if used by the application.
- [ ] `storageState` is managed as a secret and never committed to the repository.

### User and Backend Data

- [ ] Users/accounts/tenants have clear aliases and owner/run IDs.
- [ ] Tests mutating state use account leases or dedicated users.
- [ ] Two users use separate contexts, not merely two tabs.
- [ ] Business data is created separately and cleaned up by ownership.
- [ ] Logout/expiry tests verify both client state and server-side sessions.
- [ ] Authorization tests verify enforcement at the backend/API, not just hidden UI.

### Parallel Execution and Evidence

- [ ] Workers do not share browser profiles or mutable accounts.
- [ ] Retries do not allow prior attempt data to affect subsequent attempts.
- [ ] Contexts/drivers are closed whether tests pass or fail.
- [ ] Evidence is redacted and linked to run/test IDs.
- [ ] Temporary credentials are revoked and sensitive artifacts have proper retention.
- [ ] Tests are verified standalone, across the full suite, and in parallel.

## 16. Maintaining Isolation in CI/CD

In CI, create a fresh browser context or WebDriver session per test per suite policy. Use leased account pools or dedicated user fixtures for tests that mutate state. When using auth snapshots to cut login time, generate snapshots per role, protect the files, and ensure server sessions are not revoked by other tests.

Track test failures caused by login state, session conflicts, duplicate data, and cleanup failures. When a test turns flaky, inspect browser context/profile, cookies, localStorage, account leases, tenants, and backend data before raising retry counts.

When upgrading browser versions or automation frameworks, re-verify storage, service worker, cookie policy, and auth state behavior. `SameSite` cookies, third-party cookie policies, and partitioned cookies can change across browser releases; security tests should run on browsers/versions within the support matrix.

Good isolation lets every test start from a predictable user state, remain unaffected by other tests, and clean up safely. When browser contexts, storage, server sessions, and business data are managed within proper boundaries, UI tests remain stable in both sequential and parallel runs, and evidence stays traceable without leaking credentials.
