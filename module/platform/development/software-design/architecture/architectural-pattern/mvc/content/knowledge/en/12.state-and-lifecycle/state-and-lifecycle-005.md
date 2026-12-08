# Preserving Form State, Filters, and Current Selections

In a web application following the **MODEL_VIEW_CONTROLLER (MVC)** architecture, users often perform a sequence of interactions rather than simply opening a page and leaving. They may fill out a form across multiple steps, filter a list, paginate, open a content tab, select an item, or navigate back to a previous screen. To keep context from getting lost, the application must decide which state must be preserved, where to store it, for how long, and how to restore it.

**Form state, filters, and current selections** are common forms of interactive state. They typically serve a single user or a single screen context and have a shorter lifecycle than business data. For example, a search keyword and current page may live in the URL; form data being entered may live in the request or a temporary session; the active tab may be restored from a query parameter or browser storage.

No single storage location fits every piece of state. The right choice depends on whether users need to share or bookmark that state, whether the data is sensitive, whether it must survive across requests or devices, and whether the state affects business logic.

## 1. What Is Interactive State?

Interactive state describes the user's current working context when interacting with the UI. It may include:

- Values already entered in a form but not yet saved.
- Validation errors that need to be displayed for the user to fix.
- Search keywords, filters, sort order, and page number.
- The currently selected/expanded tab, accordion item, or content section.
- The currently selected item in a table or list.
- The current step of a multi-step wizard.
- Temporary notification messages after an action.
- UI states such as loading, editing, or an open confirmation dialog.

This data appears alongside business data on the page, yet it does not necessarily belong to the business object. For example, an order having status `CONFIRMED` is business data. The user having the `HISTORY` tab open, filtering by November, and viewing page 3 is interactive state.

### Distinguishing Three State Groups

| Group | Meaning | Examples | Typical Authoritative Source |
|---|---|---|---|
| Business state | Truth and lifecycle of an object in the system | Order is paid | Domain Model and server-side storage |
| Interactive state | User's working context | Filters, tabs, form steps | URL, request, session, or browser state |
| Ephemeral presentation state | State serving immediate UI feedback | Spinner, focus, open dialog | Client-side UI memory |

This boundary prevents saving UI choices into business entities. It also serves as a reminder that data residing in the browser cannot be used as proof of access permissions, prices, or the real state of an object.

## 2. State Lifecycle

Before choosing a storage location, determine how long the state needs to live and within what scope.

| Lifecycle | Examples | Questions to Answer |
|---|---|---|
| Within a single render | Spinner, hover, focus | Does it need to survive across DOM updates? |
| Within a single interaction | Open tab, dialog | When closed or navigated away from, should it be restored? |
| Within a single request | Newly received POST data | If validation fails, which data must be returned? |
| Across one redirect | Success or error message | Is a flash message needed for the next GET? |
| Within a browser tab | Partially filled wizard | Does progress need to survive a refresh? |
| Across multiple tabs in the same browser | Recent filters or selections | Do tabs need to stay independent? |
| Across multiple login sessions | UI preferences | Should it be saved in the user profile? |
| Across multiple users/devices | Shared business state | Is this business data in the backend? |

A piece of state can change lifecycle when product requirements change. For example, list filters might initially live only in component state; later, the product requires users to share a URL so colleagues open the exact same list. At that point, query parameters become the better choice.

## 3. Choosing Where to Store State

Common storage locations in a web application have distinct characteristics.

| Storage Location | Scope and Lifecycle | Best Suited For | Limitations to Note |
|---|---|---|---|
| URL path/query | Bookmarkable, shareable, works with Back/Forward | Filters, search, pagination, shareable tabs | Do not include sensitive data; URLs enter history/logs/referrer |
| Request parameters/body | Single request | Newly submitted form data, query criteria | Does not automatically persist to the next request |
| Flash attributes | Usually across one redirect | Messages after POST | Unsuitable for large data or long multi-step flows |
| Server-side session | Multiple requests within a session | Short wizards, temporary data kept between steps | Can conflict across multiple tabs, expire, and increase memory |
| Cookie | Sent with requests matching domain/path | Small preferences or session identifiers | Size limits, sent on every matching request, needs security flags |
| `sessionStorage` | Per tab and origin, until tab/window closes | Temporary drafts for one tab, wizard state | Not shared across tabs; lost when tab closes |
| `localStorage` | Per origin, persists across browser restarts | Non-sensitive preferences such as display mode | Readable by same-origin JavaScript; no automatic expiration |
| IndexedDB | Client-side store capable of larger volume | Drafts/offline data as required | More complex; still resides in untrusted client environment |
| Database/user profile | Durable on the server | Preferences or drafts needing cross-device sync | Requires access control, cleanup, and retention policy |

Do not choose a storage location simply because its API is convenient. Consider meaning, sensitivity, shareability, recovery requirements, and synchronization risks.

## 4. Keeping Filters, Search, and Pagination in the URL

Filters and pagination are usually state that users want to share or return to. URL query parameters fit well because they allow users to:

- Bookmark a list with the exact filter criteria.
- Copy the URL and send it to a colleague.
- Refresh without losing filters.
- Use Back/Forward to return to previous view criteria.
- Open a results page directly without restoring separate session state.

Example:

```text
/orders?status=PAID&from=2026-11-01&to=2026-11-30&sort=createdAt,desc&page=2&size=25
```

The Controller receives the query parameters, validates them, and converts them into a search criteria object:

```java
public record OrderSearchCriteria(
        OrderStatus status,
        LocalDate from,
        LocalDate to,
        String sort,
        int page,
        int size
) {}
```

A query service can accept the criteria, enforce bounds, and query the data. The ViewModel returns the list, total page count, and current filter values so the View renders the form back with those values.

### Validating and Normalizing Query Parameters

Do not trust query parameters merely because they sit in the URL. Users can tamper with `page=-100`, `size=1000000`, `sort=unknown`, or a start date after the end date.

The server should:

- Convert types and handle unparseable values.
- Apply clear default values.
- Clamp `page` and `size` to reasonable bounds.
- Allowlist permitted sort fields and directions.
- Validate relationships between criteria, such as `from` not being after `to`.
- Apply authorization to queried data; filters must never expand the scope of what a user is allowed to view.

For example, allow sorting only by `createdAt`, `total`, or `orderNumber`; never concatenate a raw `sort` string from the URL directly into SQL. Map it to predefined properties or query expressions.

### Preserving Filters When Paginating

When a user moves from page 2 to page 3, the new URL must retain the current filters and sort order. The View can generate links based on the normalized criteria. When filters change, `page` is usually reset to `0` or `1` to avoid landing past the remaining number of pages.

```text
/orders?status=PAID&sort=createdAt,desc&page=3&size=25
```

When the user clears filters, remove the corresponding query parameters and restore default values. Avoid generating URLs with duplicate parameters or keeping obsolete filters that no longer apply.

## 5. Preserving Tabs and Current Selections

Not all UI state needs to be saved. Choose an approach matching the meaning of the selection:

- **Shareable or bookmarkable tabs:** use a query parameter such as `?tab=history`.
- **Tabs serving only temporary component state:** keep in client-side state.
- **Tabs needing restoration after a refresh in the same tab:** `sessionStorage` can be used.
- **A user's default tab across multiple sessions:** can be saved in the user profile if it is a product preference.

Example URL:

```text
/orders/42?tab=history
```

The server needs to validate that the tab is in the allowed list, then include the selected tab in the ViewModel. If the tab is invalid, fall back to the default tab or return an appropriate navigation error.

### Selections in a List

The state of a selected row may live solely in UI memory. However, if users want to share a selection or reopen the same object, a URL like `/orders/42` is usually more meaningful.

Do not store a list of selected IDs in `localStorage` and treat it as proof the user is authorized to access them. When loading selected items, the server must check permissions for each ID. If some items were deleted or permissions changed, the UI must handle the invalid selection gracefully.

## 6. Preserving Form Data on Validation Failure

For server-rendered forms, the simplest approach is returning the same View in the POST response when binding or validation fails. The Controller retains the Form Object and `BindingResult` so the template displays the submitted values alongside the errors.

```java
@PostMapping("/profile")
String updateProfile(
        @Valid @ModelAttribute("form") UpdateProfileForm form,
        BindingResult errors,
        Model model) {

    if (errors.hasErrors()) {
        model.addAttribute("formOptions", queryService.getFormOptions());
        return "profile/edit";
    }

    profileService.update(form);
    return "redirect:/profile";
}
```

This example uses Spring MVC. When re-rendering the form, auxiliary options such as lists of countries, provinces/cities, or account types must be reloaded; otherwise, the template may fail to render completely. Valid entered input should be preserved so the user only fixes erroneous fields.

Do not retain passwords, OTP codes, secret tokens, or sensitive data in the error response. Those fields should be cleared when returning the form.

### Multi-Step Forms (Wizards)

With a multi-step form, partial data may not yet be sufficient to construct a complete Domain Object. A temporary form state or draft can be used:

```java
public record RegistrationDraft(
        String displayName,
        String email,
        String selectedPlan,
        int currentStep
) {}
```

At each step, the server checks conditions appropriate for that step. Only when the user completes the workflow and the server validates the entire dataset does the application create the final business object.

If storing the draft in the session, assign a separate key per workflow instance or per tab. Storing only a single `registrationDraft` variable in the session means opening two wizards in two tabs can cause one tab's data to overwrite the other's.

For long wizards or flows that need to resume on another device, a server-side draft with its own identifier and clear access control may be more appropriate than the session. Drafts need an expiration and rules for deleting incomplete data.

## 7. Flash State After Redirect

After a successful POST operation, applications commonly use Post/Redirect/Get to prevent a refresh from resubmitting the POST. A message such as "Changes saved" can be carried across one redirect using a flash attribute.

```java
redirectAttributes.addFlashAttribute(
        "notice", "Profile has been updated.");
return "redirect:/profile";
```

Flash attributes are suited for short messages that need to appear on the immediately following GET request. They are not a storage location for long-term drafts, large form payloads, or business state. The target GET still needs to query the latest data from the server.

Flash messages are typically consumed once. When a user opens multiple tabs or several redirects happen close together, verify that messages are bound to the proper target URL and contain no sensitive data.

## 8. Server-Side Sessions

Sessions fit when state must span multiple requests without appearing in the URL. For example, a short wizard can hold temporary data in the session until completion.

However, sessions have limitations:

- Multiple tabs share the same session and can overwrite the same key.
- Sessions can expire or be cleared when the user logs out.
- Session data increases memory usage and may require replication in multi-instance deployments.
- Storing entities or large payloads causes the session to bloat and go stale.
- If sessions are serialized for out-of-process storage, class changes can affect data compatibility.

### Distinguishing Session ID from Session Data

The browser usually holds the session identifier in a cookie; session data can reside on the server. Session cookies need appropriate security attributes such as `HttpOnly`, `Secure`, and `SameSite` matching how the application authenticates and is deployed. Do not stuff entire form payloads or secrets into custom cookies merely to avoid a session store.

The session is not the source of truth for orders, ownership, or account balances. Such data must be managed by the business layer and an authoritative store.

## 9. Browser Storage: `sessionStorage`, `localStorage`, and IndexedDB

### `sessionStorage`

`sessionStorage` is partitioned by origin and browsing context/tab. It suits temporary state that needs to survive a refresh within the same tab, such as the active tab or a non-sensitive draft.

```javascript
const key = "orders:list-state";

function saveListState(state) {
  sessionStorage.setItem(key, JSON.stringify(state));
}

function loadListState() {
  const raw = sessionStorage.getItem(key);
  return raw ? JSON.parse(raw) : null;
}
```

In practice, add `try/catch` for malformed JSON or blocked storage, and validate the schema before using it. Never assume data in storage always matches the current version or contains every field.

### `localStorage`

`localStorage` persists across browser restarts within the same origin until cleared or evicted by the browser. It can be used for non-sensitive preferences such as theme mode or default page size.

```javascript
localStorage.setItem("ui:theme", "dark");
const theme = localStorage.getItem("ui:theme") ?? "light";
```

Do not store passwords, access tokens, session secrets, or sensitive data in `localStorage`. Any same-origin JavaScript can read its contents; if the application suffers an XSS vulnerability, this data can be exfiltrated. Storage can also be modified or cleared by the user.

### IndexedDB

IndexedDB is suited for larger structured client-side data, such as offline drafts or caches. However, the data remains under client control. When syncing to the server, the backend must re-verify authorization, validity, and conflicts.

### When Storage Is Unavailable

Browsers may block storage in certain private modes or when quota is exceeded. Catch exceptions and provide sensible fallbacks. Do not let basic application functionality break just because writing to `localStorage` fails.

## 10. Sensitive Data and State Security

Interactive state can contain user-entered data, so storage locations and restoration logic must be evaluated for security.

- Never put passwords, OTPs, secret tokens, card numbers, or sensitive data into URLs.
- Never treat hidden inputs, query parameters, custom cookies, or browser storage as trusted data.
- When restoring a server-side draft, verify that the current user is authorized to read and continue that draft.
- Apply CSRF protection to state-mutating requests when using cookie/session authentication.
- Escape user data when re-rendering forms to prevent XSS.
- Limit the size and lifetime of temporary data.
- Purge sensitive data on completion, workflow cancellation, or logout per product policy.
- Do not send private data to analytics or unnecessary URL logs.

### Hidden Fields Are Not a Place for Secrets

Hidden inputs only hide fields from ordinary visual display. Users can still inspect and modify values using developer tools or craft requests directly.

Example you should not trust:

```html
<input type="hidden" name="ownerId" value="user-42">
<input type="hidden" name="total" value="100000">
```

The server must determine the owner from the authenticated identity and compute totals from authoritative data. A hidden field can hold a navigation hint or version number to aid UX, but the server must still validate it.

## 11. Multiple Tabs and State Conflicts

A user can open the same form in two tabs. If the application stores all wizard data under a single session key, the second tab can overwrite the first tab's data. Similarly, two tabs can edit the same object and save different values.

Ways to reduce conflicts:

- Put shareable state into the URL so each tab has an independent context.
- Use a distinct draft ID per workflow instance instead of a global session key.
- For client-side state, scope keys by resource/tab and include an appropriate schema version.
- For business data updates, use optimistic locking or version checks to detect overwrites.
- When data is stale, notify the user and ask them to reload or merge changes.
- Do not silently apply an old draft onto an already-modified entity without clear merge rules.

For example, an edit profile form can contain version `7`. If the user opens two tabs, tab A saves and produces version `8`; tab B submits version `7`. The server detects the conflict and returns an appropriate message instead of silently overwriting tab A's changes.

## 12. Lifecycle and Cleanup of Temporary State

Temporary state without cleanup rules can accumulate or unexpectedly show stale data to users.

Define lifecycle termination events:

- User submits successfully.
- User cancels the form or wizard.
- Draft expires after a configured duration.
- User logs out or session expires.
- Underlying resource is deleted or access is revoked.
- User starts a new workflow replacing the old one.
- Application schema changes render old stored data incompatible.

With sessions, remove keys or drafts upon completion. With `localStorage`/`sessionStorage`, use namespaces and versions so old data can be migrated or purged. With database-backed drafts, set `expiresAt`, run a cleanup job, and ensure only the authorized principal can read/delete the draft.

Do not delete state the user still needs merely because a component unmounts if the product requires restoring it upon return. Conversely, do not retain data indefinitely when it contains personal information or belongs to a finished workflow.

## 13. Spring MVC Example: Preserving Filters and Current Page

Suppose an order list page accepts query parameters `status`, `page`, and `size`. The Controller can convert them into normalized criteria:

```java
@GetMapping("/orders")
String list(
        @RequestParam(required = false) OrderStatus status,
        @RequestParam(defaultValue = "0") int page,
        @RequestParam(defaultValue = "20") int size,
        Principal principal,
        Model model) {

    int safePage = Math.max(0, page);
    int safeSize = Math.min(Math.max(size, 1), 100);

    OrderSearchCriteria criteria = new OrderSearchCriteria(
            status, safePage, safeSize);

    OrderPageViewModel result =
            orderQueryService.search(criteria, principal.getName());

    model.addAttribute("result", result);
    model.addAttribute("criteria", criteria);
    return "orders/list";
}
```

This is a simplified example; a real application must handle unparseable enum values, dates, sort allowlists, and binding errors appropriately. The query service must restrict results according to the user's permissions. Never rely on `status` in the URL to grant permission to view orders.

The View renders the filters and pagination links from the current criteria. When paginating, keep `status` and `size` in the URL. When changing filters, reset `page` to avoid pointing to a page that no longer exists.

## 14. JavaScript Example: Restoring Filter State Within One Tab

If the requirement is strictly to restore display selections within the same tab after a refresh, `sessionStorage` can be used:

```javascript
const storageKey = "orders-filter:v1";
const form = document.querySelector("#orders-filter");

function readSavedFilter() {
  try {
    const raw = sessionStorage.getItem(storageKey);
    if (!raw) return null;

    const value = JSON.parse(raw);
    if (typeof value.status !== "string") return null;
    if (!Number.isInteger(value.page) || value.page < 0) return null;

    return value;
  } catch {
    return null;
  }
}

function saveFilter() {
  const data = new FormData(form);
  const state = {
    status: String(data.get("status") ?? ""),
    page: Number(data.get("page") ?? 0)
  };

  try {
    sessionStorage.setItem(storageKey, JSON.stringify(state));
  } catch {
    // Storage may be blocked or over quota; UI continues functioning.
  }
}

form.addEventListener("change", saveFilter);
```

This example illustrates saving client-side state, excluding query string synchronization or form submission logic. If filters are shareable, the URL is usually a better source of restoration; do not let both the URL and storage control the same value without defining precedence rules.

## 15. Defining Source Precedence on Restoration

When state can exist in multiple places, the application must define which source takes precedence. For example, filters may exist in both the URL and `sessionStorage`. If the URL has `status=PAID` while storage holds `status=OPEN`, the application needs a clear rule.

A usually sensible policy:

1. **URL takes precedence** for shareable/bookmarkable state such as filters, sort, page, and tabs.
2. **Request/form submission** is the source for data the user just submitted in the current request; the server validates it before use.
3. **Temporary flash/session** restores only short-lived flow-specific data, such as errors across a redirect or a wizard draft.
4. **Browser storage** handles local preferences or state not specified in the URL.
5. **Backend** is the authoritative source for business data and access permissions.

This is a reference order, not a rigid rule for every product. What matters is that no two sources overwrite each other nondeterministically.

## 16. Testing State Preservation and Restoration

Tests should cover normal state, stale data, and storage boundaries.

| Test Level | What to Verify | Examples |
|---|---|---|
| Unit test | Criteria normalization and defaults | Negative page becomes default page; size is clamped to max limit |
| Controller test | Query parameters pass accurately to query service | Filter, sort, page preserve exact values |
| View test | Form reflects current state | Dropdown selects current status; active page is highlighted |
| Browser test | Refresh and Back/Forward preserve context | URL filters are restored after refresh |
| Session test | Wizard state has unique key and expiration | Two tabs do not overwrite each other's drafts |
| Security test | Client-side state does not grant permissions | Tampering with hidden `ownerId` does not change owner |
| Concurrency test | Stale draft or form does not overwrite newer data | Old version is rejected |
| Cleanup test | Temporary state is deleted at the right time | Expired draft is no longer accessible |

Scenarios to test:

1. Open a filtered URL, refresh, and verify the filter remains applied.
2. Paginate then click Back; previous filters and page are restored.
3. Change a filter while on the last page; the application resets the page sensibly.
4. Submit an incomplete form; non-sensitive inputs are preserved and errors attach to the right fields.
5. Open two wizards in two tabs; their data does not overwrite each other.
6. Close the tab and reopen it; `sessionStorage` matches the expected lifecycle.
7. Log out and log back in; old session data does not leak to another user.
8. Tamper with `localStorage` or hidden fields; the backend still validates data and permissions.
9. Draft expires or underlying resource is deleted; UI displays an appropriate state.
10. Two tabs edit the same object; version conflict is detected.

## 17. Common Design Mistakes

### Storing All State in the Session

The session becomes a dumping ground for every kind of data, bloating memory and causing multi-tab conflicts. Choose URLs for shareable state, browser state for temporary UI, and backend storage for business data.

### Putting Entire Forms into the URL

Query strings can be recorded in browser history, logs, and referrers. Put only non-sensitive filters or selections that need bookmarking into URLs; never put passwords, OTPs, or private content in URLs.

### Using Hidden Fields as the Source of Truth

Users can edit hidden inputs. The server must determine owner, price, status, and permissions from authoritative data.

### Using One Session Key for Multiple Tabs

One tab's wizard or draft can overwrite another's. Use a unique draft ID or key per workflow and verify authorization upon restoration.

### Storing State in Both URL and Storage Without Precedence

The UI may restore an old filter from storage and overwrite the URL a user just shared. Define precedence and clear one-way synchronization.

### No Expiration or Cleanup

Old drafts can linger longer than needed and retain personal data. Define expiration times, termination events, and deletion rules.

### Trusting Client-Side State for Business Updates

The client may submit an old version or stale selection. The server must verify the latest state, permissions, and concurrency before writing.

## 18. Process for Designing Form and Selection State

When adding a new piece of interactive state, answer these questions:

1. **What does the state describe?** Business data, navigation context, or immediate display state?
2. **Who needs it?** One component, one tab, one session, one user, or multiple people?
3. **How long must it persist?** Across render, request, redirect, refresh, tab, session, or multiple devices?
4. **Does it need to be shared/bookmarked?** If yes, consider URL path/query.
5. **Is it sensitive?** If yes, avoid URLs and unsuitable browser storage; enforce server-side access control.
6. **Which source has precedence?** URL, form submission, session, storage, or backend?
7. **How is it restored and validated?** Check type, bounds, version, and permissions before use.
8. **When is it deleted?** Successful submit, cancel, logout, expiration, or schema change?
9. **Can multi-tab or multi-user conflicts occur?** Use draft IDs, versioning, or an appropriate merge mechanism.
10. **How will it be tested?** Refresh, Back/Forward, new tab, expiration, tampered data, and concurrent updates.

## Conclusion

Preserving form state, filters, and current selections helps users continue their work without losing context. URLs suit shareable filters, sorting, pagination, and tabs; request and form objects suit freshly submitted data; flash/session support temporary flows; browser storage serves local UI state; server-side databases handle drafts or preferences requiring durability and synchronization.

In MVC, the View presents state and captures interactions; the Controller restores, validates, and coordinates requests; application services and the Domain Model enforce rules and permissions; the backend is the authoritative source for business data. When lifecycles, scopes, precedence, and cleanup timing are clearly defined, the application maintains a seamless experience while avoiding data leaks, multi-tab conflicts, and stale state usage.
