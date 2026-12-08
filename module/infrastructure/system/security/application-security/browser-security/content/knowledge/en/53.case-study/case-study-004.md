# Case study: Clickjacking an Admin Portal

## 1. Context

A company operates an admin portal at **https://admin.example.test**. Administrative staff log in to manage accounts, permissions, and system configuration. The portal includes a permission-change confirmation screen with a **Save changes** button. Users typically open the admin portal in the same browser profile alongside other websites.

One day, the support desk receives a report that an administrator accidentally confirmed a permission change after visiting an external promotional page at **https://promo.example.test**. Audit logs show the action was executed under the administrator's valid session. There is no evidence that passwords or cookies were stolen.

Investigation reveals that the promotional page embedded the admin screen inside an iframe. The outer page displayed an invitation to claim a report, while the nearly transparent iframe was positioned so the admin button sat directly underneath where the user was lured to click. The user saw the button on the promotional page, yet the browser registered the click on the button inside the iframe.

This is a **clickjacking** scenario, also known as UI redressing: an attacker causes a user to interact with a genuine interface that is disguised or presented out of context. This case study aims to trace how the incident occurred, assess impact, select defenses, and design tests to prevent recurrence.

> All domains, accounts, data, and actions in this lesson are simulated. Reproduction steps are performed strictly in a team-controlled lab using a sample admin page and dummy data with no real value.

After this lesson, you will be able to:

- Explain why the Same-Origin Policy does not inherently prevent clickjacking.
- Distinguish clickjacking from CSRF, XSS, and session theft.
- Read iframe indicators in browser and request logs.
- Assess the impact of a click executed under a valid administrative session.
- Select appropriate CSP `frame-ancestors` and `X-Frame-Options` settings.
- Inspect headers on live responses and test framing behavior in a browser.
- Plan containment, remediation, deployment, and post-incident monitoring.

## 2. Architecture and trust boundaries

The system in this scenario consists of three components:

| Component | Role | Trust level |
| --- | --- | --- |
| **admin.example.test** | Admin portal containing the permission-change page and staff sessions | Trusted, contains sensitive functionality |
| **promo.example.test** | External promotional page controlled by a third party in the scenario | Untrusted |
| Staff browser | Holds session; renders both the promo page and the admin iframe | User's execution environment |

Flow diagram without anti-framing protections:

~~~mermaid
flowchart TD
    U["Logged-in staff member"] --> B["Browser"]
    B --> P["promo.example.test"]
    P --> I["iframe: admin.example.test"]
    I --> A["Permission-change confirmation page"]
    U --> C["Clicks offer position on promo page"]
    C --> I
    I --> R["Same-origin request to admin"]
    R --> S["Server processes with valid session"]
~~~

Crucially, a browser can render a document inside an iframe without allowing the parent page to read that document's contents. Same-Origin Policy restricts scripts on the promo origin from reading the admin origin's DOM or data; it does not by default forbid the browser from rendering the admin page in an iframe, nor does it stop the user from clicking visible content.

## 3. Incident timeline and mechanics

### 3.1 Before the incident

The admin portal allowed certain pages to be embedded for internal dashboards. During development, frame protection settings were applied inconsistently across admin routes. The permission-change confirmation page still returned normal HTML when loaded inside an iframe from another origin.

The page held a valid session cookie. The action-handling endpoint verified the session and admin role on the server, but the UI lacked an additional confirmation layer for sensitive operations. Server-side request authentication is necessary, yet it does not solve the problem of a user being tricked into genuinely clicking a real button.

### 3.2 Sequence of events

| Time | Event | Observation |
| --- | --- | --- |
| T0 | Administrator logs into the admin portal | Browser holds a valid session |
| T1 | Administrator opens the promotional page | External page loads at top-level |
| T2 | Promotional page loads an iframe to the admin page | Browser sends request to admin in a frame context |
| T3 | Iframe is aligned beneath the displayed offer | User is unaware of the real admin button |
| T4 | User clicks the offer | Click lands on the button inside the iframe |
| T5 | Admin page sends the confirmation request | Server receives request with valid session |
| T6 | Permissions are modified | Audit log records action by admin account |
| T7 | User reports anomaly | Operations team opens investigation |

### 3.3 Why did the action succeed?

The browser loaded the admin page inside the iframe. When the user clicked that spot, the click event was dispatched to the topmost document at those coordinates. Because the button inside the iframe triggered a valid operation, the admin page sent a request using the browser's active session.

The promo page never needed to read the admin DOM, extract cookies, or bypass CORS. The scenario relies on the user seeing one interface while interacting with another.

## 4. Clickjacking model

### 4.1 Swapped UI layer

The outer page displays an enticing offer or button. An iframe is placed above or below that element, sized and positioned so its clickable area overlaps the real button on the admin page. The iframe can be made nearly transparent, making it hard for users to notice the underlying UI.

~~~text
+--------------------------------------------------+
| Promotional page                                 |
|                                                  |
|             Claim free report                    |
|             [ VIEW REPORT ]                      |
|                                                  |
|  Transparent admin iframe aligned at same spot:  |
|  [ SAVE PERMISSION CHANGES ]                     |
+--------------------------------------------------+

User sees: [ VIEW REPORT ]
Browser registers click on: [ SAVE PERMISSION CHANGES ]
~~~

Variants may use overlays, cursor alignment, drag-and-drop, or multi-step clicks. Regardless, the core principle remains distorting the relationship between user intent and the element actually receiving browser interaction.

### 4.2 Lab simulation

Use only two team-controlled mock hosts, such as **admin.example.test** and **promo.example.test**, with a sample admin page disconnected from real systems. The sample page merely logs state to the UI or console without modifying real accounts, permissions, payments, or data.

An illustrative promo page can contain an iframe:

~~~html
<main class="promo">
  <h1>Claim sample report</h1>
  <button class="visible-bait" type="button">View report</button>
  <iframe
    class="admin-preview"
    src="https://admin.example.test/lab/confirm"
    title="Sample admin page">
  </iframe>
</main>
~~~

Lab CSS can make the iframe nearly transparent and layer it over the bait button:

~~~css
.promo {
  position: relative;
  width: 720px;
  height: 420px;
}

.visible-bait {
  position: absolute;
  left: 260px;
  top: 180px;
  z-index: 1;
}

.admin-preview {
  position: absolute;
  left: 0;
  top: 0;
  width: 720px;
  height: 420px;
  opacity: 0.01;
  border: 0;
  z-index: 2;
}
~~~

Button placement in the sample admin lab page must be deliberately arranged to verify coordinate alignment. Never use this simulation to embed real admin portals or lure users outside the lab. Once testing completes, enable frame protection and verify the browser refuses to load the admin page inside the iframe.

### 4.3 Observing in DevTools

Open the Network tab and select the admin document request loaded inside the iframe. Check:

- Request URL and destination host.
- Whether the request was initiated in a frame context or top-level navigation.
- Request headers such as **Sec-Fetch-Dest** and **Sec-Fetch-Site** if sent by the browser.
- Whether response headers include CSP and `X-Frame-Options`.
- Whether Console shows browser messages blocking rendering inside a frame.

For a cross-site iframe navigation request, **Sec-Fetch-Dest** typically has the value **iframe** and **Sec-Fetch-Site** may be **cross-site**. If both hosts belong to the same site under schemeful same-site rules, the value may be **same-site**. Do not treat these headers as sole proof, since browser support, redirects, proxies, and frame nesting can alter observations.

## 5. Distinguishing clickjacking from other security flaws

| Mechanism | What the attacker needs | What is abused | Primary control |
| --- | --- | --- | --- |
| Clickjacking | Trick user into clicking or dragging an obscured UI | How browsers render and route interactions in frames | CSP `frame-ancestors`, `X-Frame-Options` |
| CSRF | Force browser to send unintended requests to the app | Cookies/sessions automatically attached to requests | CSRF tokens, `SameSite`, `Origin`/Fetch Metadata checks |
| XSS | Inject untrusted script into the app's execution context | Same-origin script execution capability | Output encoding, sanitizers, Trusted Types, CSP |
| Session theft | Steal or reuse credentials/sessions without authorization | Credentials or tokens | `HttpOnly`, `Secure`, rotation, session protection |

Mechanisms can combine. A page with XSS could construct a clickjacking-style decoy inside the app; a clickjacking page could lure a user into triggering a sensitive action. Nonetheless, clickjacking does not require the attacker to read cookies or run JavaScript in the admin origin.

### 5.1 Same-Origin Policy and CORS do not block iframe rendering

Same-Origin Policy stops scripts on the promo page from reading the admin page's DOM because their origins differ. CORS governs whether JavaScript can read responses from certain cross-origin requests. Neither mechanism decides whether an admin page is permitted to render inside another page's frame.

Embedding permissions are controlled via CSP **frame-ancestors** and, for legacy browser compatibility, `X-Frame-Options`. Never use CORS as a substitute for these headers.

### 5.2 CSRF tokens do not automatically stop clickjacking

CSRF tokens help servers verify that a request carries a valid token tied to a session or form. In clickjacking, the browser loads the genuine admin page inside an iframe; the token may already be embedded in that page's form or DOM. The user is tricked into clicking the real button and the browser submits a valid form. The parent page never needs to read the token.

CSRF defenses remain necessary because forged requests can arrive through other vectors. However, preventing an admin page from being embedded requires an anti-framing policy.

### 5.3 SameSite cookies mitigate some scenarios but do not replace frame protection

**SameSite=Lax** or **SameSite=Strict** cookies are typically omitted on cross-site iframe navigations under `SameSite` rules. This can leave some cross-site clickjacking scenarios without an authenticated session inside the frame. However:

- Another subdomain may be same-site yet still cross-origin.
- **SameSite=None; Secure** cookies can be sent in cross-site contexts if browser policies allow.
- Third-party cookie blocking varies by browser and user settings.
- A page may rely on other auth state or sensitive flows not solely dependent on cookies.

Therefore, configure frame protection directly on sensitive pages. `SameSite` is a cookie and CSRF control, not a framing allowlist/denylist.

## 6. Impact assessment in the case study

### 6.1 Technical impact

In this scenario, the administrative action ran through the genuine UI and a legitimate endpoint. The server checked the session and role, so the request passed authentication. The flaw lies in the user not knowing they were interacting with an embedded admin page.

Potential impacts depending on the functionality placed beneath the overlay:

- Modifying user permissions or access controls.
- Creating, revoking, or modifying credentials if the UI supports those actions.
- Approving transactions, requests, or business changes.
- Altering security settings or disabling a control.
- Disclosing information via exports or navigation to sensitive pages.

Clickjacking does not elevate privileges beyond the current session. An attacker can cause the victim to perform actions that the victim is already authorized to perform within the embedded UI.

### 6.2 Business impact

A permission-change action can grant unintended privileges to another account. Operations must check:

1. Who executed the action according to the audit log?
2. Was that account logged in when visiting the promo page?
3. Which permissions were changed, on which target, and at what time?
4. Were any subsequent actions performed using the new permissions?
5. Did other users visit the same promo page or embedded content?
6. Can settings be restored to their pre-incident state through an approved workflow?

Do not conclude an admin account was compromised solely from a valid request. Distinguish tricked user actions from stolen credentials, while auditing the trail to confirm whether any other unauthorized activity occurred.

### 6.3 Priority level

For admin portals capable of modifying accounts or security settings, embeddability from untrusted origins usually warrants high priority. Final severity depends on:

- Which routes are embeddable and what sensitive actions reside on them.
- Conditions required for victims to hold valid sessions.
- User reachability and required interaction complexity.
- Evidence that actions occurred and their actual consequences.
- Whether attackers control a same-site origin or an allowlisted origin.

## 7. Investigation and evidence preservation

### 7.1 Collecting evidence

| Source | Data to record | Notes |
| --- | --- | --- |
| Browser Network | URL, timestamp, request destination, response headers | Redact cookies and tokens |
| Browser Console | Blocked-frame warnings or load errors | Record browser/version |
| Access log | Route, method, status, request ID, Fetch Metadata if present | Never log raw credentials |
| Audit log | Actor, action, target, before/after, timestamp | Verify integrity |
| Deployment config | CSP, `X-Frame-Options`, middleware, and route scope | Tie to release ID |
| User report | Page opened, visible action, timestamp | Never ask users for passwords or sessions |

### 7.2 Signals to correlate

- Requests to admin pages carry **Sec-Fetch-Dest: iframe**.
- **Sec-Fetch-Site** shows `cross-site` or `same-site` context.
- **Referer** header may reveal the parent page if referrer policy allows.
- A state-changing request appears shortly after the admin document loads in a frame.
- Audit logs record a sensitive operation under the session of someone who visited the promo page.

These signals only assist investigation. Referrers can be stripped or omitted; Fetch Metadata may be absent on some clients; action requests originating inside the frame can carry **Sec-Fetch-Site: same-origin** because they originate from the admin document itself. Correlate multiple sources by request ID and timestamp.

### 7.3 Protecting investigation data

- Never store raw `Cookie`, `Set-Cookie`, `Authorization`, or tokens in tickets.
- Redact query strings and personal data from HARs, screenshots, videos, and DOM snapshots.
- Store original audit events and logs in an access-controlled repository per policy.
- Record hashes or reference IDs of evidence when integrity verification is needed.
- Restrict access to evidence and log who views it.

## 8. Root cause analysis

### 8.1 Configuration gap

The admin portal lacked CSP **frame-ancestors** or appropriate `X-Frame-Options`. Certain routes included the headers, but the permission-change confirmation route omitted them because middleware was only attached to one controller group.

### 8.2 Design gap

The application supported embedding dashboards but never classified which routes were permitted to be framed. Configuration intended for dashboard pages was inadvertently treated as the policy across the admin area. There was no reviewed partner origin list and no framing test criteria in the release checklist.

### 8.3 Testing gap

Pre-release testing only verified pages when opened directly. QA had not tested opening admin pages in an iframe from another origin, had not checked response headers across all routes, and had not tested across supported browsers.

### 8.4 Operational gap

Logs did not capture sufficient Fetch Metadata or request correlation to identify documents loaded inside frames. Audit logs recorded actor and action but lacked clear linkage to request IDs, slowing down correlation.

### 8.5 Causal chain

~~~mermaid
flowchart TD
    A["Admin route lacks frame policy"] --> B["Browser permits rendering inside iframe"]
    B --> C["Outer page overlays UI and subverts click intent"]
    C --> D["Administrator clicks real button"]
    D --> E["Valid request carries administrator session"]
    E --> F["Administrative state modification"]
    G["Missing framing tests and audit correlation"] --> H["Slower detection and investigation"]
~~~

## 9. Remediation

### 9.1 Block framing across the admin area

For admin pages with no embedding need, use CSP **frame-ancestors 'none'**:

~~~http
Content-Security-Policy: frame-ancestors 'none'
X-Frame-Options: DENY
~~~

**frame-ancestors** specifies which origins may act as ancestors of the document. The value **'none'** forbids any page from embedding the document, including same-origin pages. **X-Frame-Options: DENY** provides a compatibility layer for older browsers.

If the application already has a CSP, append the **frame-ancestors** directive to the existing policy and inspect the final response. Never overwrite an entire existing CSP solely to add one directive, as doing so can accidentally drop script, object, base URL, or other resource controls.

### 9.2 Permit embedding only with a clear business requirement

If a dashboard genuinely must be embedded inside an internal portal, declare an explicit list of origins:

~~~http
Content-Security-Policy: frame-ancestors 'self' https://portal.example.test
~~~

Add only origins with verified ownership, purpose, and change management. Avoid broad wildcards or permitting all subdomains without architectural justification. Browsers check the entire ancestor chain; every ancestor must satisfy the policy.

In modern practice, `X-Frame-Options` supports only restrictive choices like **DENY** and **SAMEORIGIN**; **ALLOW-FROM** is obsolete and not a compatible way to declare multi-origin allowlists. When an external allowlist is needed, rely on CSP `frame-ancestors` and confirm browser support. Do not add **X-Frame-Options: SAMEORIGIN** as a fallback if a cross-origin portal needs to embed the page, because older browsers honoring only `X-Frame-Options` may block that legitimate portal.

### 9.3 Understanding directives accurately

| Mechanism | Controls | Use for this case |
| --- | --- | --- |
| CSP `frame-ancestors` | Who may embed the current page | Yes, primary control |
| `X-Frame-Options` | Legacy framing restriction | Yes, compatibility layer |
| CSP `frame-src` | Where the current page may load frames from | Does not replace `frame-ancestors` |
| CSP `default-src` | Fallback for certain resource groups | Does not apply in place of `frame-ancestors` |
| CORS | Whether JavaScript can read cross-origin responses | Does not prevent iframe rendering |
| `SameSite` cookie | Cookie transmission rules by site context | Supplementary cookie control |

**frame-ancestors** must be sent in an HTTP response header. Placing this directive inside a meta tag has no effect. It also does not inherit from **default-src**, so it must be declared explicitly.

### 9.4 Apply consistently across sensitive routes

Scope to audit includes:

- Login and re-authentication pages.
- Admin dashboards.
- Account detail and permission pages.
- Configuration change confirmation forms.
- Credential creation or revocation pages.
- Approval and sensitive transaction pages.
- Error pages or HTML responses returned by reverse proxies if sensitive info could be shown.

Ensure headers are present on all relevant HTML responses, including error responses. Check middleware ordering, reverse proxies, CDNs, and frameworks that might overwrite or strip headers.

### 9.5 Strengthen protection on sensitive actions

Frame protection directly addresses clickjacking. Additional safeguards include:

- Require re-confirmation for high-impact actions.
- Clearly display the target and exact changes prior to confirmation.
- Require step-up authentication for permission or credential changes.
- Use transaction approval bound to the action details where business requirements demand it.
- Record audit events capturing actor, action, target, before/after state, request ID, and timestamp.
- Segregate admin privileges via least privilege and require dual approval for critical actions.

In-page confirmation steps can still be framed and clickjacked. They reduce impact but do not replace blocking framing. For critical operations, use confirmation bound to transaction details in a way that ensures users clearly recognize what they are approving.

### 9.6 Do not rely on JavaScript frame-busting

Scripts inspecting **window.top** or trying to navigate out of a frame can be defeated by sandboxing, browser behavior, script errors, or complex nesting. They can also cause functional bugs. Use browser-enforced headers as the primary control; any remaining JavaScript frame-busting should serve only as an evaluated secondary layer.

## 10. Deployment plan

### Phase 1: Containment

1. Identify admin routes capable of performing sensitive actions.
2. Apply **frame-ancestors 'none'** to routes not requiring embedding.
3. Add **X-Frame-Options: DENY** for compatibility.
4. Verify headers on live responses through CDNs and reverse proxies.
5. If full remediation takes time, temporarily disable sensitive functions or enforce re-authentication based on risk assessment.

### Phase 2: Remediation

1. Standardize shared middleware or security header configuration.
2. Inventory routes permitted to be embedded and assign an owner to each exception.
3. Remove unneeded exceptions.
4. Add audit correlation and data-minimized Fetch Metadata logging.
5. Add framing tests to CI pipelines and release checklists.

### Phase 3: Rollout and monitoring

1. Verify internal dashboard workflows with legitimate embedding needs.
2. Run the browser matrix across supported browsers/versions.
3. Deploy progressively across environments and watch for integration errors.
4. Monitor anomalous iframe requests and post-load admin actions.
5. Verify no newly added admin routes lack the policy.

## 11. Post-fix verification testing

### 11.1 Checking headers from the server

Request an actual route:

~~~bash
curl -sSI https://admin.example.test/admin/settings
~~~

Expected output includes:

~~~http
Content-Security-Policy: frame-ancestors 'none'
X-Frame-Options: DENY
~~~

Repeat for sensitive routes, login pages, error responses, and hostnames served behind CDNs. `curl` only checks returned headers; it does not prove the browser blocks iframes as expected.

### 11.2 Browser testing

Prepare two lab pages:

- Sample admin page at **https://admin.example.test/lab/confirm**.
- Sample embedder page at **https://promo.example.test/lab/frame-check**.

Before enabling headers, verify the iframe displays the sample admin page. After enabling **frame-ancestors 'none'**, reload the embedder page and verify the admin content no longer renders inside the frame. Inspect Console and Network to observe the browser blocking display.

### 11.3 Automated testing with Playwright

The example below assumes both lab hosts are configured in the test environment and the admin page renders a stable heading:

~~~javascript
import { test, expect } from "@playwright/test";

test("admin page cannot be embedded by another origin", async ({ page, request }) => {
  const adminUrl = "https://admin.example.test/lab/confirm";
  const promoUrl = "https://promo.example.test/lab/frame-check";

  const response = await request.get(adminUrl);
  expect(response.ok()).toBeTruthy();

  const headers = response.headers();
  expect(headers["content-security-policy"]).toContain("frame-ancestors 'none'");
  expect(headers["x-frame-options"]).toBe("DENY");

  await page.goto(promoUrl);

  const adminFrame = page.frameLocator("#admin-frame");
  await expect(
    adminFrame.getByRole("heading", { name: "Confirm Admin Changes" })
  ).toHaveCount(0);
});
~~~

This is an example test for a specific lab setup. In real projects, adapt selectors, handle response headers with multiple policies, and verify results across supported browsers. Header-only checks are insufficient; browser tests are required to prove framing behavior.

### 11.4 Test matrix

| ID | Scenario | Expected result |
| --- | --- | --- |
| CJ01 | Open admin page directly | Page functions normally |
| CJ02 | Embed admin page from external origin | Browser blocks frame |
| CJ03 | Embed from same origin when policy is `none` | Browser blocks frame |
| CJ04 | Embed through multi-level ancestors | Blocked if any ancestor is disallowed |
| CJ05 | Explicitly allowlisted dashboard page | Only allowed origins can embed |
| CJ06 | Permission-change confirmation route | Frame policy present on response |
| CJ07 | Login and error pages | Consistent policy applied |
| CJ08 | Response via CDN/reverse proxy | Headers not stripped or overwritten |
| CJ09 | Older browsers in support matrix | `X-Frame-Options` provides proper fallback |
| CJ10 | Sensitive actions | Audit log records actor, action, target, and request ID |
| CJ11 | CSRF regression | CSRF tokens and request checks remain functional |
| CJ12 | Legitimate dashboard embedding | Approved embedding flow continues working |

### 11.5 Negative and positive checks

- Negative test: disallowed origins cannot display the admin page inside an iframe.
- Positive test: staff can still access the admin page directly as normal.
- Conditional positive test: allowlisted dashboards still embed properly if architecturally required.
- Regression: legitimate admin operations still work and audit logs lose no data.
- Compatibility: verify CSP, `X-Frame-Options`, and browser behavior across the support matrix.

## 12. Common misconfiguration pitfalls

| Misconfiguration or false assumption | Consequence | Resolution |
| --- | --- | --- |
| Configuring only **frame-src** | Other sites can still embed the admin page | Use **frame-ancestors** on the admin page response |
| Assuming **default-src 'self'** blocks framing | Directive does not substitute for `frame-ancestors` | Declare `frame-ancestors` explicitly |
| Putting `frame-ancestors` in a meta tag | Browsers ignore this policy in meta tags | Send via HTTP response header |
| Adding header only on homepage | Other sensitive routes remain embeddable | Apply in shared middleware or response layer |
| Using wildcards for subdomains | Compromised or untrusted subdomains can embed | Use minimal origin allowlist |
| Relying only on JS frame-busting | Can be bypassed or break functionality | Use CSP and `X-Frame-Options` |
| Treating CORS as clickjacking protection | Pages can still render inside iframes | Distinguish response reading from framing |
| Treating `SameSite` as frame protection | Same-site cross-origin or other flows may exist | Enforce direct frame policies |
| Enabling headers without checking CDN | Headers may be stripped or overridden | Verify responses at edge and browser |
| Assuming CSRF tokens suffice | Users can still click genuine forms in iframes | Add anti-framing protections |

## 13. Incident closure criteria

Close the incident only once the following conditions are verified:

- Identified all routes and actions vulnerable to clickjacking.
- Sensitive admin routes return appropriate frame policies.
- Browsers reject framing from disallowed origins.
- No allowlist exceptions remain without clear owners or business justification.
- Direct, iframe, nested frame, and browser matrix tests pass.
- Affected admin actions have been reconciled against audit logs.
- Unintended permission or configuration changes have been evaluated and resolved.
- Affected sessions or credentials have been handled where evidence warrants.
- Monitoring and regression tests are integrated into operations.

If the investigation finds no evidence of unauthorized actions, explicitly document the scope and log limitations. Do not infer from an absence of logs that zero users were affected.

## 14. Lessons learned

Clickjacking exploits the gap between the interface users believe they are interacting with and the document actually receiving browser clicks. A page can be embedded even when parent scripts cannot read its DOM. Hence, Same-Origin Policy and CORS do not replace anti-framing controls.

For admin portals, the default policy should forbid embedding. CSP **frame-ancestors 'none'** is the modern control blocking all ancestors; `X-Frame-Options` **DENY** supports legacy browsers. When embedding is required, allowlist only reviewed origins and validate the full ancestor chain.

CSRF tokens, `SameSite` cookies, action confirmation, and audit logs each serve distinct roles. They reduce related risks but do not directly stop UI redressing inside iframes. Testing must verify both response headers and browser behavior on live routes, through CDNs, and across supported browsers.

## 15. Discussion questions

1. Why does the Same-Origin Policy not stop the promo page from displaying the admin portal in an iframe?
2. Why is CORS not an anti-clickjacking mechanism?
3. In this scenario, which element receives the user's click and under which session is the request executed?
4. How can a CSRF token remain valid during a clickjacked action?
5. Which cases do `SameSite` cookies mitigate, and why do they not replace `frame-ancestors`?
6. What is the difference between CSP `frame-ancestors` and `frame-src`?
7. Why must `frame-ancestors` be delivered via an HTTP response header?
8. When should `frame-ancestors 'self'` be used versus `'none'`?
9. If a dashboard must be embedded by a partner portal, how do you allowlist it safely?
10. Why is `X-Frame-Options ALLOW-FROM` not a modern allowlist option?
11. What evidence helps detect that an admin page was loaded inside an iframe?
12. Why might an action request originating inside an iframe carry `Sec-Fetch-Site: same-origin`?
13. How do you verify frame policies after responses pass through a CDN?
14. Why can an in-page confirmation dialog still be clickjacked?
15. What criteria must be met before closing an incident?

## 16. References

- [MDN: CSP frame-ancestors](https://developer.mozilla.org/docs/Web/HTTP/Headers/Content-Security-Policy/frame-ancestors)
- [MDN: X-Frame-Options](https://developer.mozilla.org/docs/Web/HTTP/Headers/X-Frame-Options)
- [MDN: Clickjacking](https://developer.mozilla.org/docs/Web/Security/Attacks/Clickjacking)
- [OWASP: Clickjacking Defense Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Clickjacking_Defense_Cheat_Sheet.html)
- [W3C: Content Security Policy Level 3](https://www.w3.org/TR/CSP3/)
- [MDN: Same-Origin Policy](https://developer.mozilla.org/docs/Web/Security/Same-origin_policy)
- [MDN: Fetch Metadata Request Headers](https://developer.mozilla.org/docs/Glossary/Fetch_metadata_request_header)
- [MDN: SameSite cookies](https://developer.mozilla.org/docs/Web/HTTP/Headers/Set-Cookie#samesitesamesite-value)
- [OWASP: Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)
