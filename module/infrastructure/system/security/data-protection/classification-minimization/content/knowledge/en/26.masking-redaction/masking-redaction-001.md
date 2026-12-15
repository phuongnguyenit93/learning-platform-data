# UI masking

In the **Masking and redaction** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, **UI masking** is the practice of **reducing the granularity of sensitive data displayed in the user interface** based on **purpose, role, record, action, and access context**. Instead of always displaying full phone numbers, addresses, document numbers, or payment information, the interface can show only what is necessary: for example, `******4567`, "District A", "verified", or omit the field entirely.

A delivery support system might require an agent to verify the last four digits of a phone number without reading the entire number; a delivery operator assigned to an active shipment might need the full number to contact the recipient; and an analytics team only needs order counts by region. **UI masking has no single universal rule that fits every task**: the level of detail must correspond to the actual need and approved permissions.

The most important thing is to distinguish two objectives:

1. **Presentation masking (visual hiding):** reduces the likelihood of others seeing information when looking over a shoulder, screen sharing, or taking screenshots. It is an experience-support and exposure-reduction measure.
2. **Data access minimization (reducing actual data sent to the client):** the backend provides only the permitted fields and representation. This is the critical control to **prevent unauthorized users from receiving plaintext** via the Network tab, JavaScript state, browser cache, or API.

If the API already returns the real phone number to the browser and CSS merely places asterisks over the screen, a user can still find the real number in the response, DOM, component data, or debugging tools. **Hiding in the UI does not turn already-sent data into a secret**.

This lesson combines UI masking with **data classification, ABAC/field-level access, collection/processing/sharing minimization, retention, data deletion, and controls over logs, copies, and test data** throughout the lifecycle. The values, labels, and roles below are simulated for learning purposes; organizations must approve their own policies and verify actual obligations.

> **Principle:** **Do not send plaintext data where it is not authorized to be received; display only the minimum level of detail needed to complete the task; viewing plaintext must have separate permission, scope, duration, and appropriate evidence.** Blur, asterisks, `aria-hidden`, or a "show/hide" toggle do not replace authorization.

## 1. Learning objectives

After this lesson, learners can:

1. Explain UI masking and distinguish it from **redaction, omission, encryption, tokenization, pseudonymization, and anonymization**.
2. Distinguish **hiding elements on screen** from **masking/minimizing data before the response leaves the server**.
3. Identify fields to mask, omit, aggregate, or reveal by purpose, label, action, and recipient.
4. Design different field-level policies and output profiles for support, delivery, finance, analytics, and security investigation.
5. Choose masking strategies by data type: phone, email, address, identifier, account, payment, and free text.
6. Design a secure **temporary reveal/unmask** action with separate permission, TTL, audit, revocation, and clear UI states.
7. Prevent leaks via DOM, DevTools, client state, clipboard, autocomplete, URL, browser cache, localStorage, sessionStorage, analytics, and logs.
8. Design a React/TypeScript UI using a **masked DTO** instead of a raw entity, alongside a Java/Spring Boot backend example.
9. Handle accessibility: screen reader, keyboard, focus, status, announcements, locale, Unicode, and mobile.
10. Control export, print, PDF, screenshot, search/filter, GraphQL, and indirectly displayed content.
11. Connect masking with data classification, lineage, retention, deletion, and related obligations.
12. Design automated and security test suites across **payload, UI, cache, logs, and downstream copies**.

## 2. What is UI masking and what is its practical purpose?

UI masking is **reducing the amount of readable information in an interface**. For example:

| Simulated source data | What a support UI might display | Notes |
|---|---|---|
| 0901234567 | ******4567 | Still discloses the last four digits |
| an.nguyen@example.test | a***@example.test | Domain may still identify the organization |
| No. 12, Sample Street, District A | District A | Sufficient for regional statistics, insufficient for delivery |
| Long identifier | ID••••••2048 | Not automatically anonymous |
| Bank account number | •••• 1234 | Only when policy permits showing the last four digits |
| "Profile status: verified" | Verified | Status can be used instead of the original value |
| Payment credential | Not displayed | Many fields require **omit/deny**, not masking |

### 2.1. What risks can UI masking reduce?

- Staff do not need to read full values during routine tasks.
- Bystanders or screen-sharing viewers see less plaintext.
- Operational screenshots and training materials contain less direct data.
- The interface avoids accidentally reading sensitive information aloud during phone support.
- Some verification tasks only require a recognition signal instead of the full value.
- Reduces data exposure when a user inadvertently shares their screen.

### 2.2. What does UI masking NOT protect against on its own?

- The API already sent the raw value in the Network response.
- Plaintext data is stored in state/DOM and only hidden via CSS.
- The payload is written to logs/APM/analytics/session replay.
- Raw values reside in browser cache, IndexedDB, or localStorage.
- A user with unmask permission takes a screenshot or records the information.
- Downloaded files, PDFs, emails, clipboard, or reports contain plaintext.
- A compromised account that was already permitted to receive raw data.
- Search/filter/count queries allowing inference of hidden information.

**A visual mask is only a supporting layer; access control must be enforced before plaintext leaves the trusted system.**

## 3. Boundary diagram: UI-only masking vs. server-side masking

### 3.1. Anti-pattern: masking too late

~~~mermaid
flowchart TD
    A["Protected database: raw phone"] --> B["Backend: SELECT raw object"]
    B --> C["HTTP response contains raw phone"]
    C --> D["Browser JS state contains raw phone"]
    D --> E["CSS / React replaces visible text with ******4567"]
    D --> F["DevTools / cache / analytics may see raw value"]
    E --> G["UI looks masked, but exposure already occurred"]
~~~

For example, the response already contains:

~~~json
{
  "orderRef": "ORD-DEMO-2048",
  "recipientPhone": "0901234567"
}
~~~

Then the frontend does:

~~~typescript
const displayPhone = rawPhone.slice(0, -4).replace(/./g, "*")
  + rawPhone.slice(-4);
~~~

Even though the UI looks right, **`rawPhone` is still present on the client**. For users who are not authorized to view plaintext, this is a flawed design.

### 3.2. Better protection model

~~~mermaid
flowchart TD
    A["Protected DB: raw phone"] --> B["Server: verify actor, tenant, record and purpose"]
    B --> C["Field authorization from label and need-to-know"]
    C --> D{"Allowed representation?"}
    D -->|No access| E["Deny / omit entire field or record"]
    D -->|Masked only| F["Trusted server masking"]
    D -->|Raw necessary| G["Separate raw-access workflow"]
    F --> H["Minimal masked response"]
    G --> I["Scoped, time-limited raw response"]
    H --> J["Browser renders masked text only"]
    I --> K["Authorized transient reveal UI"]
    K --> L["Clear transient client state on hide/expiry"]
~~~

A read request for support might return only:

~~~json
{
  "orderRef": "ORD-DEMO-2048",
  "status": "IN_DELIVERY",
  "contactDisplay": "******4567",
  "contactRepresentation": "MASKED"
}
~~~

The frontend does not receive `rawPhone`, so there is nothing to "hide" in JavaScript.

### 3.3. Trusted boundary

The backend may need to read the plaintext phone from the database to mask it. That is not inherently a violation if the backend is authorized, the data is processed within the permitted scope, and raw values are not written to unmanaged logs or caches. The goal is to **reduce the number of points that can access plaintext**, not to pretend the source data does not exist.

## 4. Distinguishing masking, redaction, omission, encryption, and tokenization

| Concept | Purpose | Example | What must NOT be inferred |
|---|---|---|---|
| **UI masking** | Reduce visible value in the interface | ******4567 | Does not prove raw never reached the browser |
| **Server-side masking** | Return a data-reduced representation | API returns maskedPhone | Does not automatically grant record-viewing permission |
| **Redaction** | Remove/obscure sensitive content from a released artifact | Removing sensitive paragraphs in a document | A black rectangle over a PDF does not guarantee the text layer is removed |
| **Omission** | Do not emit a field/record | No `payment_secret` in JSON | Does not delete the field from the source |
| **Truncation** | Shorten a string | Show only the last 4 characters | The remaining portion may still be identifying |
| **Tokenization** | Replace a value with a token that has a mapping/lookup capability | token_recipient_123 | Not automatically anonymous |
| **Pseudonymization** | Reduce direct linkage to an individual | Encrypting ID with a reference key | Can still be re-linked |
| **Anonymization** | Process so individuals are no longer identifiable under applicable criteria/context | Dataset evaluated for re-identification risk | Not automatically achieved by hashing or masking alone |
| **Encryption** | Protect content from those without the key | TLS, encrypted DB field | Users or applications authorized to decrypt still see raw data |
| **Access denial** | Disallow reading or action | 403 or response excluding the record | Does not mean the source data is deleted |
| **Aggregation** | Return statistics instead of records | Order count by day/region | Small groups can still reveal individuals |

### 4.1. UI masking differs from irreversible redaction

A black CSS overlay over text is a **presentation measure** that can be bypassed. A PDF file using a rectangle to cover text while the text remains in the layer/copy-paste is not safe redaction. If a document is released, a true redaction tool must be used, and the output, metadata, version history, and attachments must be inspected.

### 4.2. Masking does not guarantee anonymity

Even `******4567`, an order code, or a district-level address can be linked with other data. Do not automatically downgrade classification just because the UI displays fewer characters.

### 4.3. Omission can be better than masking

If an analyst does not need a phone number at all, returning `maskedPhone` still introduces an extra personal signal. **Omitting the field** is usually more aligned with minimization when the task does not require any part of the value.

## 5. Choosing display levels by task and label

UI masking should be based on **task**, not solely on field type or job title.

An illustrative decision table:

| Field | Support handling a ticket | Assigned delivery | Finance reconciliation | Operations analyst |
|---|---|---|---|---|
| Order reference | Show for the specific ticket | Show for the specific order | Show within scope | Aggregated code if needed |
| Recipient name | Mask or show when needed | Show if needed for delivery | Usually omit | Omit |
| Recipient phone | Mostly hidden by default | Show when needed to contact | Omit | Omit |
| Shipping address | Only info needed for support | Show for active assigned shipment | Omit | Aggregated region only |
| Payment credential | Omit/deny | Omit/deny | Do not provide raw via normal UI | Omit/deny |
| Order total | Per specific task | Usually omit | Show within scope | Aggregated |
| Free-text customer note | Omit/review | Only checked delivery notes | Omit | Omit |

### 5.1. Classification is a signal, not a permission

A `Confidential` field may be viewed masked by support, viewed raw by delivery for a specific task, and hidden from analysts. **Labels describe the protection level; ABAC/RBAC/ReBAC and purpose determine the action.**

### 5.2. C/I/A and UI

- **C (Confidentiality):** requires reducing display granularity or blocking raw access.
- **I (Integrity):** someone permitted to view masked data must not automatically be able to edit the plaintext; edit forms require separate permission.
- **A (Availability):** the system may need to display status accurately enough for operations, rather than blindly hiding all data and disrupting business workflows.

### 5.3. Obligation tags and data sources

Tags such as `personal_contact`, `financial_reference`, `credential`, and `regulated_candidate` must be checked against actual policies and obligations. UI masking does not replace assessing legal basis/processing purpose, notices, or sharing/deletion obligations.

## 6. Representation policy model

A simple model:

~~~text
DENY_RECORD
    Not permitted to know the record exists.

OMIT_FIELD
    Permitted to view the record, but does not receive this field.

MASKED
    Receives only the data-reduced representation.

DERIVED
    Receives only a computed value sufficient for the purpose.

RAW
    Receives the plaintext value, potentially requiring JIT approval.

REDACTED_DOCUMENT
    Receives a document with content properly removed.
~~~

### 6.1. Each action requires separate permission

| Action | Example | Rule |
|---|---|---|
| VIEW_MASKED | View last four digits of phone | Does not automatically grant raw |
| REVEAL_RAW | Click to reveal full number | Separate permission/purpose/case/TTL |
| COPY_MASKED | Copy the masked value | Must not pull raw from state |
| COPY_RAW | Copy plaintext when needed | Separate permission or prohibited by policy |
| EXPORT | Download CSV/Excel | Separate bulk, recipient, and retention permissions |
| PRINT | Print page/document | Do not use VIEW permission to implicitly grant raw |
| SEARCH/FILTER | Search by phone number | Consider reverse-inference risk; not granted automatically |
| UPDATE | Edit contact | Separate verification and business audit |
| SCREEN_SHARE | Share interface on screen | Must not be treated as a form of sharing that needs no review |

### 6.2. Wrong record scope must not return masked data

A tenant A agent must not receive a masked phone number for a tenant B order. Knowing "the order exists and its last four digits are 4567" is still information. **Record authorization must occur before field masking.**

### 6.3. Same field, multiple representations

It is not necessary to store separate raw and masked copies for each role. The source can be kept in a protected store with projections generated on the server per use case; for performance, consider cache, purpose, and policy version.

## 7. Phone masking: rules and risks

Phone numbers seem simple to learn with, but are non-trivial when country codes, extensions, Unicode, spaces, or short strings are involved.

### 7.1. Representation examples

~~~text
Input (simulated): +84 90 123 4567
Output A:          ********4567
Output B:          +84 *** *** 4567
Output C:          Contact number verified
Output D:          [Not displayed]
~~~

Different strategies serve different purposes: A/B for trailing-digit confirmation, C when only status is needed, and D when the user has no related task.

### 7.2. Deciding display length

There is no universal rule that "the last four digits are always safe." If a group has only a few people and the viewer knows the last four digits, the data can still be linked to an individual. Purpose, risk, and recipient must be evaluated.

### 7.3. Normalize before masking

If policy requires digit-based masking, define the canonical phone representation, `+` sign, spaces, parentheses, extensions, and Unicode digits. Do not use a blind string slice across all countries.

### 7.4. Masking output must not become the source of truth

Do not overwrite `rawPhone` with `******4567` in the primary database. Keep raw in a protected zone according to purpose/retention; the masked value is a **representation**, not a replacement for reconciliation or delivery when full contact is needed.

### 7.5. Short/invalid phone

If a value has only three characters or cannot be parsed, **do not fall back to raw** to "help debugging." Return an unavailable/invalid status and use a separate authorized inspection workflow.

## 8. Email, address, and identifier masking

### 8.1. Email

For example, `an.nguyen@example.test` may be shown as `a***@example.test`, `a***@e***.test`, or "email registered" depending on the use case. The domain can reveal the organization; a short local part may be fully exposed if both first and last characters are kept; IDN/Unicode and plus aliases require clear rules.

### 8.2. Address

Addresses are structured data often entered as free text. If the viewer only needs the region, **select approved regional fields** on the server rather than slicing a few characters from the address string.

Example:

~~~text
Full address:
  No. 12, Sample Street, District A, City B

Support view:
  District A, City B

Analytics view:
  Region aggregated per policy

Unassigned user:
  Not authorized to view record
~~~

### 8.3. Identifiers and references

A short customer code can be a direct identifier within an enterprise. Masking it to `****2048` does not make it anonymous. If the UI only needs navigation capability, consider an opaque reference with server-side authorization; references can still link to an individual.

### 8.4. Financial information

An account number may show the last four digits when verification is needed. **Payment credentials, CVV/CVC codes, private keys, passwords, and access tokens** should generally not be returned to the UI just to be masked. Evaluate applicable laws/industry standards for actual operations; "mostly masking" is not a license to store or emit prohibited secrets.

### 8.5. Free text

A note field can contain addresses, phone numbers, names, and secrets. Masking via regex in the browser has false negatives/positives; when a redacted version must be released, use a reliable pipeline and review coverage. For overly risky or unclassifiable data, **omit/review** is usually safer than guessing.

## 9. Designing a controlled Reveal/Unmask button

A legitimate need: an operator assigned to an active order must call the customer. The interface can display the masked value first and allow **reveal** after the backend verifies specific permissions.

Illustrative flow:

~~~mermaid
flowchart TD
    A["UI receives masked DTO only"] --> B["User requests Reveal"]
    B --> C["Backend authenticate user and session"]
    C --> D["Verify tenant, active assignment, purpose, label"]
    D --> E{"Raw access permitted now?"}
    E -->|No / Unknown| F["Deny, keep masked"]
    E -->|Needs approval| G["JIT approval / verification"]
    G --> D
    E -->|Yes| H["Return scoped raw value over protected channel"]
    H --> I["UI transiently displays raw"]
    I --> J["Hide on action, expiry, role or view change"]
    J --> K["Discard transient reference and invalidate relevant cache"]
    D --> L["Metadata-only decision audit"]
    H --> L
~~~

### 9.1. Initial view permission differs from reveal permission

An endpoint for `VIEW_MASKED` does not automatically grant `REVEAL_RAW`. When revealing, verify:

- Actor, session, tenant, role, and status.
- Record matches active assignment/case.
- Field-level label and specific purpose.
- Is raw permission granted for this action?
- Is approval/JIT or a mandatory time limit required?
- Are there device/channel or contextual risks to consider?
- Who is the actual client recipient; are there providers/iframes/integrations?
- What audit is required and what is the display TTL?

### 9.2. Do not rely on client-asserted "UI passwords"

A checkbox saying "I am authorized to view" or a `localStorage` state `isSupervisor=true` does not create authorization. The server must verify identity and authority from a trusted source.

### 9.3. Separate request for raw data

A dedicated API can be designed, such as `POST /orders/{ref}/contact:reveal` (illustrative name) with action `REVEAL_RAW`, without returning raw in list responses. Use appropriate methods and controls to limit caching and prevent request exposure in links/history.

### 9.4. Plaintext on the client can still be copied

Once revealed, the raw value has entered an authorized user's browser. Even if the UI auto-hides after 30 seconds, the data may remain in memory, screenshots, extensions, clipboard, or open DevTools. **A UI TTL does not guarantee absolute revocation of already-granted plaintext**. Therefore, granting raw access must be justified and recipients must be restricted.

## 10. UI states for masked, revealed, denied, and error

A UI component should have clear states:

~~~text
HIDDEN / OMITTED
  No permission or field not needed.

MASKED
  Permitted to view data-reduced representation.

REVEAL_AVAILABLE
  Permitted to request plaintext per policy, raw not yet granted.

REVEAL_PENDING
  Verifying permission / JIT / loading.

REVEALED
  Valid scoped raw value received, currently displayed.

REVEAL_EXPIRED
  Expired or permission revoked, reverted to masked.

REVEAL_DENIED
  Insufficient permission or policy disallows.

REVEAL_ERROR
  Technical error; do not fall back to raw.
~~~

### 10.1. Loading must not leak information

Do not render the raw value first and overlay a skeleton/mask afterward. Render only granted data; while loading, keep the masked text.

### 10.2. Denial must not disclose extra information

A message like "You do not have permission to view number 0901234567" leaks the raw value itself. Use "You are not authorized to view this information" or an appropriate error code, without including sensitive values in errors.

### 10.3. Do not retain raw state after switching screens

When switching records, tenants, roles, tabs, or logging out, the component must clear raw state and not reuse stale results. Check unmount/remount and back/forward navigation.

### 10.4. Do not place revealed state in the URL

URL query strings, fragments, and navigation history can be logged, stored in analytics, and captured in screenshots. Do not put raw phone/email/tokens or reveal grants in URLs.

## 11. Accessibility: masking must work with screen readers and keyboards

A UI may mask correctly yet be unusable for assistive technology users if:

- The reveal button lacks an accessible name.
- Color is the sole indicator for masked/revealed.
- Asterisks are read aloud by screen readers in a confusing way.
- An auto-hide button causes sudden focus loss.
- Tooltips appear only on hover and are keyboard-inaccessible.
- Long text is truncated without a status announcement.

### 11.1. Clear labels and states

Example labels:

~~~text
Phone number: partially hidden, ending in 4567.
Button: Request to show full phone number.
When active: Showing full phone number.
When expired: Phone number hidden again.
~~~

It is not always necessary to read the entire raw phone aloud via screen reader. If an authorized user needs to use assistive technology, balance accessibility with the risk of **others overhearing**; controlled modes can be provided via UX design.

### 11.2. Do not use `aria-hidden` as a security barrier

Hiding a node from the accessibility tree does not remove text from the DOM. Screen readers might not read it, but DevTools/JS still see it. **ARIA controls accessibility, not data access permissions.**

### 11.3. Keyboard interactions

- The reveal button must be keyboard-operable.
- Focus must not jump unexpectedly after reveal/hide.
- Disabled/loading states must be clear.
- Hiding again must be possible via a dedicated button.
- Revoked/expired states should be announced at an appropriate level.

### 11.4. Copy for assistive technology users

If the UI has a "Copy masked" button, the clipboard content must match the masked value; the accessible label should clearly say "Copy masked number" rather than misleading the user into thinking plaintext was copied.

## 12. HTML/CSS blur, fonts, overlays, and wrong-boundary hiding techniques

The following techniques may be useful for **presentation effects**, but are not access-control mechanisms:

| Technique | Why it does not protect raw data |
|---|---|
| `CSS filter: blur()` | Text may still sit in DOM/state/response |
| Dot overlays via pseudo-elements | Raw text may sit in the underlying element |
| `text-security` / password font | Does not remove content from network/state |
| `display:none` / `visibility:hidden` | Only hides rendering; data may still exist |
| `aria-hidden=true` | Only affects the accessibility tree |
| React conditional rendering with raw state | Raw value is already in JS memory |
| `input type=password` | Masks UI, value may still be accessed by scripts/extensions or related input actions |
| Matching text color to background | Value can still be selected/copied or read in DOM |
| Truncating with CSS ellipsis | Full string may be in DOM and `title` attribute |
| Tooltip containing raw | Hover/focus or DOM inspection can expose it |
| Client regex redaction | Raw was already sent; regex may miss cases |

### 12.1. Bad example

~~~jsx
function PhoneCell({ phone }) {
  return (
    <span className="blurred">
      {phone}
    </span>
  );
}
~~~

If `phone` comes from the API, users without plaintext permission can still inspect the content via DevTools. CSS only reduces shoulder-surfing visibility.

### 12.2. Fix via data contract

~~~jsx
function PhoneCell({ maskedPhone }) {
  return <span>{maskedPhone}</span>;
}
~~~

Although better on the client, **the server must still verify record/field permissions and return only `maskedPhone`**, without simultaneously returning `rawPhone` in a hidden property.

### 12.3. Placeholders are not valid fake input data

An interface may display `"••••"` to indicate data is hidden. Do not submit these asterisks in an `UPDATE` operation, as it can overwrite the original value. Separate **display representation** from **edit command**, and avoid sending masked text back to the backend as a raw value.

## 13. API architecture: masked DTO, field policy, and audit

An architecture can include:

~~~mermaid
flowchart LR
    A["Verified user / session"] --> B["API PEP: record + action check"]
    C["Data labels, purpose, assignment"] --> D["PDP / policy evaluation"]
    B --> D
    D --> E["Approved field actions"]
    E --> F["Trusted query with row scope"]
    F --> G["Mask, omit or derive on server"]
    G --> H["Strict response DTO + schema validation"]
    H --> I["Browser receives only allowed values"]
    B --> J["Minimal decision audit"]
    D --> J
~~~

### 13.1. Return a type reflecting the representation

Example:

~~~json
{
  "orderRef": "ORD-DEMO-2048",
  "contact": {
    "representation": "MASKED",
    "display": "******4567",
    "revealAvailable": true
  }
}
~~~

Do not allow a response in `MASKED` mode to contain extra fields like `raw`, `reversibleToken`, `fullValue`, or `debugValue`. `revealAvailable` is a server-determined UI hint, **not a promise that reveal permission will remain valid forever**.

### 13.2. Do not serialize domain entities directly

Domain entities often contain many fields for other business functions. Returning entities as JSON can leak new fields when schemas evolve. Use a use-case DTO allowlist and field policy to enforce checks.

### 13.3. Caching must follow the view profile

An operator's raw response must not be served to support's masked view just because both share the same `orderRef`. Response caching must be scoped by tenant, scope, purpose, field profile, policy version, and appropriate TTL; or avoid caching raw responses altogether.

### 13.4. Error handling is also part of the data contract

Do not return stack traces, raw SQL bind values, or full customer entities when a serializer/policy fails. A masking error should return a safe status without falling back to the raw value.

## 14. Labels, purpose, role, and record relationships

A conceptual formula:

~~~text
Allowed display representation =
    verified subject
  AND approved task purpose
  AND authorized record relationship / tenant
  AND field label and obligations
  AND allowed action and recipient
  AND current session / workflow conditions

If no authorized record:
    DENY_RECORD

If record allowed but field not needed:
    OMIT_FIELD

If partial recognition is enough:
    MASKED or DERIVED

If full value is needed and separately authorized:
    RAW with controls
~~~

### 14.1. Labels do not dictate showing the last four digits by themselves

`CONFIDENTIAL` indicates the protection level; use-case policy decides `MASK_LAST_4`, `OMIT`, or `RAW`. An `Internal` label still must not be released to another tenant.

### 14.2. Role alone does not determine the record

A `SUPPORT` role can read data for assigned tickets, not every order in the system. An `ADMIN` role is likewise not automatically permitted to view plaintext merely because of cluster-administration privileges.

### 14.3. Purpose must come from a trusted workflow

A client appending `purpose=SECURITY_INVESTIGATION` to a query string does not grant permission. The backend must derive purpose from the task/case/assignment and verify authority.

### 14.4. Expiration and revocation

Ticket closure, delivery completion, account deactivation, or label escalation can change permissions; responses and reveal endpoints must revalidate rather than relying on previously cached state.

## 15. Illustrative policy-as-code for UI masking

The following YAML sample illustrates a **defined but unapproved** policy; it is not a required schema of Spring Security or any specific tool.

~~~yaml
policy_id: UI-MASKING-EXAMPLE
version: 1
state: illustrative_not_approved
owner_role: contact_data_owner

defaults:
  unknown_field: omit_and_review
  unknown_label: deny_or_hold
  unauthenticated: deny
  unverified_record_scope: deny
  raw_on_mask_failure: prohibit
  log_raw_values: prohibit
  ui_hidden_property_as_security: prohibit
  browser_persistent_raw_storage: prohibit
  bulk_export_requires_separate_permission: true

trusted_context:
  - verified_principal
  - active_tenant_membership
  - current_record_assignment
  - approved_workflow_purpose
  - data_asset_and_field_labels
  - policy_version
  - action_and_recipient

profiles:
  support_assigned_ticket:
    purpose: RESOLVE_ASSIGNED_TICKET
    actor_role: CUSTOMER_SUPPORT
    record_relation: assigned_active_ticket_order
    channel: MANAGED_SUPPORT_PORTAL
    fields:
      order_ref: emit
      status: emit
      recipient_name: mask_when_needed
      recipient_phone: mask_last_four
      shipping_address: omit_by_default
      payment_secret: deny
      free_text_notes: omit_or_review
    reveal:
      recipient_phone:
        requires_separate_permission: true
        allowed_only_when: active_ticket_business_need
        max_display_duration: approved_short_duration
        audit_metadata: required
    export_raw: deny

  assigned_delivery:
    purpose: FULFILL_ASSIGNED_DELIVERY
    actor_role: DELIVERY_OPERATOR
    record_relation: assigned_active_delivery
    channel: APPROVED_DELIVERY_APP
    fields:
      order_ref: emit
      status: emit
      recipient_phone: raw_when_necessary
      shipping_address: raw_when_necessary
      payment_secret: deny
    raw_display:
      expires_with_assignment: true
      audit: required
    bulk_export: deny

  operations_reporting:
    purpose: DELIVERY_PERFORMANCE_REPORTING
    actor_role: APPROVED_ANALYST
    fields:
      report_day: emit
      aggregated_region: emit_after_inference_review
      delivery_count: emit_after_inference_review
      recipient_phone: omit
      shipping_address: omit
    raw_reveal: deny
    raw_export: deny

ui_obligations:
  - no_raw_value_in_initial_masked_response
  - no_raw_value_in_dom_or_tooltip_before_reveal
  - no_raw_value_in_analytics_or_apm
  - do_not_place_raw_in_url
  - typed_display_representation
  - accessible_state_labels
  - clear_transient_raw_on_hide_or_expiry
  - check_clipboard_and_print_paths
  - enforce_server_side_reveal_and_record_scope

lifecycle:
  retention_policy_reference: approved_by_purpose
  track_raw_downloads_and_copies: true
  deletion_state_check_on_restore: true

review_triggers:
  - new_sensitive_field
  - new_frontend_or_mobile_client
  - new_output_channel
  - assignment_or_role_changes
  - field_classification_changed
  - policy_or_privacy_requirement_changed
  - new_analytics_or_session_replay_sdk
  - new_vendor_or_ai_provider
~~~

### 15.1. A policy file does not mask data on its own

A YAML file protects nothing if the API still returns full JSON. The PEP must invoke the policy, query within the proper scope, transform on the server, verify output keys, and prevent bypasses via export/GraphQL/BI.

### 15.2. Do not downgrade labels to avoid masking

If a `Confidential` field genuinely needs plaintext for a task, address it with **controlled raw access** rather than downgrading the entire source label to `Internal`.

## 16. React/TypeScript: data models containing only masked values

An architecturally safer frontend uses a discriminated union type by representation.

~~~typescript
type MaskedContact = {
  representation: "MASKED";
  display: string;
  revealAvailable: boolean;
};

type OmittedContact = {
  representation: "OMITTED";
};

type ContactView = MaskedContact | OmittedContact;

type SupportOrderDto = {
  orderRef: string;
  status: string;
  contact: ContactView;
};

function ContactDisplay(props: { contact: ContactView }) {
  if (props.contact.representation === "OMITTED") {
    return <span>Contact information not displayed</span>;
  }

  return (
    <span aria-label="Partially hidden contact number">
      {props.contact.display}
    </span>
  );
}
~~~

This is a TSX example inside a code fence. React requires a compatible compilation pipeline. The key point is that **the client type lacks `rawPhone` in the masked DTO**, though the actual server payload must still be verified—do not rely on the type system to strip extra fields from runtime JSON.

### 16.1. Catching bugs when an API adds a raw property

TypeScript structural typing does not strip extra properties from objects parsed from JSON. If the response is:

~~~json
{
  "contact": {
    "representation": "MASKED",
    "display": "******4567",
    "rawPhone": "0901234567"
  }
}
~~~

then `rawPhone` has still reached the client even if the TS interface does not declare it. **Server response allowlists**, runtime contract checks/tests, and schema drift monitoring are required.

### 16.2. Distinguish display from edit

Do not use a masked string as an initial value and send it back verbatim via PUT/PATCH:

~~~text
GET response: "******4567"
User edits another field.
PUT body: recipient_phone = "******4567"  <-- risk of data corruption
~~~

Forms should have a dedicated field update command: **do not send `recipient_phone` if unchanged**; when changed, require `UPDATE` permission and appropriate validation/correction.

### 16.3. Do not use frontend regex as the primary policy

If the frontend sees raw and slices/masks it itself, display restriction does not protect against DevTools. Frontend helpers should only format **values already authorized to reach the client**, not replace field-level authorization.

## 17. Server pseudocode: selecting a safe representation

~~~text
function readSupportOrder(actor, requestedOrderRef):
    principal = verifyAuthenticatedPrincipal(actor)
    purpose = resolveApprovedWorkflow(principal, "SUPPORT_TICKET")

    if purpose is unavailable:
        return DENY

    recordScope = resolveActiveTicketAndTenantScope(
        principal,
        requestedOrderRef
    )

    if recordScope is not verified:
        return DENY_RECORD

    labels = loadCurrentLabelsAndFieldTags(requestedOrderRef)
    decision = evaluateFieldPolicy(
        principal,
        recordScope,
        labels,
        action=VIEW_MASKED,
        purpose=purpose
    )

    if decision is Indeterminate or Deny:
        return DENY_OR_HOLD

    sourceFields = decision.minimumFieldsNeededForOutput()
    row = repository.findWithinVerifiedScope(
        recordScope,
        sourceFields
    )

    masked = trustedTransformToApprovedDto(row, decision)
    assert masked.hasOnlyAllowedOutputKeys()
    assert masked.containsNoRawRestrictedField()

    auditDecisionMetadataOnly(
        principal.role,
        requestedOrderRef,
        decision.policyVersion,
        action=VIEW_MASKED
    )

    return masked
~~~

### 17.1. "Has no raw field" must be verified by schema, not regex alone

A random string might look like a phone number. The primary mechanism must rely on **field allowlists and path-level transformations**, plus DLP/content checks as a supplemental layer. Do not depend solely on a text-scanning function.

### 17.2. Do not query the entire row when only a few fields are needed

Repository projection reduces raw data in memory, traces, and serializers. If `MASK_LAST_4` display is needed, some platforms allow transformation inside a protected DB/view, though semantics and permissions at the source must be verified.

### 17.3. Policy must evaluate record ownership/source

The `recordScope` selector must query an authoritative assignment source. Do not take `tenantId`/`orderOwner` passed by the client and assume it is valid.

## 18. Java/Spring Boot: masked DTO for support agents

The types and service below illustrate separating **record authorization** from **masking/output contract**. They do not constitute a standalone runnable application; full Spring Security, repository, validation, and tests are required.

### 18.1. Response DTO

~~~java
public record SupportOrderView(
    String orderRef,
    String deliveryStatus,
    String maskedRecipientPhone
) {}
~~~

There is no `paymentSecret` or `rawPhone`. Naming it `maskedRecipientPhone` helps avoid mistaking it for the full number.

### 18.2. Record authorization and repository contracts

~~~java
public record VerifiedActor(
    String principalId,
    String tenantId,
    String role
) {}

public interface SupportTicketAuthorizer {
    boolean mayViewMaskedContact(
        VerifiedActor actor,
        String ticketRef,
        String orderRef
    );
}

public record MinimalContactRow(
    String orderRef,
    String deliveryStatus,
    String recipientPhone
) {}

public interface SupportOrderRepository {
    MinimalContactRow findTicketOrderWithinTenant(
        String tenantId,
        String ticketRef,
        String orderRef
    );
}

public interface PhoneMaskingPolicy {
    String maskForSupport(String rawPhone);
}
~~~

The repository must verify **tenant, ticket/order relationship, and assignment state** within a trusted scope; calling `mayViewMaskedContact` before the query does not replace safe `WHERE` predicates if the assignment changes concurrently.

### 18.3. Service and denying when masking fails

~~~java
import org.springframework.stereotype.Service;

@Service
public final class SupportMaskedContactService {
    private final SupportTicketAuthorizer authorizer;
    private final SupportOrderRepository repository;
    private final PhoneMaskingPolicy masking;

    public SupportMaskedContactService(
        SupportTicketAuthorizer authorizer,
        SupportOrderRepository repository,
        PhoneMaskingPolicy masking
    ) {
        this.authorizer = authorizer;
        this.repository = repository;
        this.masking = masking;
    }

    public SupportOrderView readForTicket(
        VerifiedActor actor,
        String ticketRef,
        String orderRef
    ) {
        if (!authorizer.mayViewMaskedContact(
            actor, ticketRef, orderRef
        )) {
            throw new SecurityException("ACCESS_DENIED");
        }

        MinimalContactRow row =
            repository.findTicketOrderWithinTenant(
                actor.tenantId(), ticketRef, orderRef
            );

        if (row == null) {
            throw new SecurityException("NOT_FOUND_OR_DENIED");
        }

        String masked = masking.maskForSupport(
            row.recipientPhone()
        );

        if (masked == null || masked.isBlank()) {
            throw new SecurityException("MASKING_UNAVAILABLE");
        }

        return new SupportOrderView(
            row.orderRef(),
            row.deliveryStatus(),
            masked
        );
    }
}
~~~

**Do not log `row`, `phone`, or raw exceptions containing raw values**. `PhoneMaskingPolicy` must be implemented according to the approved format, type, and purpose, with tests for null/short/Unicode values; this snippet only shows where the control is applied.

### 18.4. Requirements to add for production

- Authenticate the actor from the security context instead of the request body.
- Tenant isolation/record relationship in queries/transactions.
- Field labels, purpose, and recipients from trusted policy sources.
- Separate `VIEW_MASKED` and `REVEAL_RAW`.
- Ticket state changes, concurrency/TOCTOU.
- Strict DTO serializer and non-leaking exception mapping.
- Rate limiting, pagination, and separate multi-record/bulk APIs.
- Caching by profile/policy or avoiding raw caching.
- Logging/APM across success, failure, and retry.
- Data retention, deletion, and downstream lineage.

## 19. SQL: querying only fields needed to build a masked view

If a service handles contacts within scope, it does not need to query the entire table.

~~~sql
SELECT
    o.order_ref,
    o.delivery_status,
    o.recipient_phone
FROM orders o
WHERE o.tenant_id = :verified_tenant_id
  AND o.order_ref = :requested_order_ref
  AND EXISTS (
      SELECT 1
      FROM support_ticket_assignments t
      WHERE t.order_id = o.id
        AND t.ticket_ref = :verified_ticket_ref
        AND t.assignee_id = :verified_actor_id
        AND t.state = 'ACTIVE'
  );
~~~

Tenant and assignment filters must be bound from verified identity/workflow, never trusting client-selected values. If the database provides masking in an appropriate view/function, it can reduce raw values moving to the application, though function permissions, collations, Unicode, query plans, and consistency must be checked.

### 19.1. `LIMIT` does not replace security

`SELECT ... LIMIT 1` across all tenants can still return an unauthorized record. Proper `WHERE` scoping and projection are required.

### 19.2. Database data masking does not grant permission by itself

A DB view returning only masked phones but spanning all tenants is still inappropriate. Row authorization and action policy are required at the boundary.

### 19.3. Avoid SQL logs containing bind values

Do not record raw phones, tokens, or entire rows in debug/tracing. Row/latency counts and query templates are usually sufficient for routine observability.

## 20. Reveal API: the server must issue raw data under a new action

A reveal action must not merely toggle a CSS variable `isMasked=false` when the raw value is already on the client.

### 20.1. Illustrative request format

~~~http
POST /api/orders/ORD-DEMO-2048/contact:reveal HTTP/1.1
Content-Type: application/json

{
  "ticketRef": "TICKET-DEMO-12",
  "reasonCode": "CUSTOMER_CALLBACK"
}
~~~

In practice, client-provided `ticketRef` and `reasonCode` must be verified against the active workflow; do not treat a self-asserted `reasonCode` as authorization grounds.

### 20.2. Scoped response with TTL

~~~json
{
  "representation": "RAW",
  "value": "0901234567",
  "expiresAt": "2026-11-30T08:30:30Z",
  "decisionRef": "REVEAL-DEMO-2048"
}
~~~

The system must enforce authentication, session-appropriate CSRF controls, record/field authorization, approval/JIT when required, rate/abuse detection, and audit metadata.

### 20.3. TTL is a UI control, not cryptographic revocation

The client can hide the value at `expiresAt`, but cannot guarantee all raw copies are erased from the viewer's memory, screenshots, DevTools, or extensions. That is why **granting raw access must be very narrow**.

### 20.4. HTTP caching

For raw reveals, evaluate `Cache-Control: no-store` and stack-appropriate controls; however, **`no-store` does not automatically disable every proxy or monitoring tool**. Test actual caches, service workers, CDNs, error reporters, and navigation history.

## 21. Browser storage, DOM, DevTools, and service workers

A UI can hide the display while leaving raw values in many places:

| Location | Risk mechanism | Control |
|---|---|---|
| **HTTP response** | Raw reaches any client calling the endpoint | Server-side DTO/masking |
| **React state/context** | Raw persists after UI hides it | Fetch raw only on approved reveal, clear early |
| **DOM/hidden input** | Text exists despite `display:none` | Do not render raw before authorization |
| **`data-*` attributes** | Raw in HTML attributes | Use only safe references |
| **Tooltip/`title`/`aria-label`** | Raw exposed on hover/assistive tech | Must not contain unauthorized raw |
| **`localStorage`** | Persists across tabs/reloads, readable by scripts | Do not store raw contacts |
| **`sessionStorage`** | Persists within session/tab per spec | Do not store raw by default |
| **IndexedDB** | Offline cache can retain raw long-term | Offline policy and encrypted design if permitted |
| **Service worker/cache API** | Caches responses or assets | Bypass/`no-store` rules and testing |
| **Browser history/URL** | URLs are logged and shared | Do not place raw in URLs |
| **Error boundary/reporting** | Auto-serializes component state | Sanitize telemetry at source |
| **React DevTools** | Can inspect props/state | Do not hold raw for masked-only users |
| **Browser extension** | Can read page per granted permissions | Do not treat client as an absolute security boundary |

### 21.1. DOM masking differs from data minimization

Changing `innerText` to `******4567` after rendering does not remove raw from runtime. If raw is not needed for the feature, **do not send raw**.

### 21.2. Do not place values in custom HTML attributes

~~~jsx
// Wrong: raw remains in HTML/DOM even though text is masked.
<span data-raw-phone={phone}>******4567</span>
~~~

Replace with permitted metadata, such as a scoped `recordRef`. Even `recordRef` can link to a person, so do not pass it arbitrarily to every tracker.

### 21.3. Client-side state cannot be considered secure deletion

Clearing state on hide reduces app residency time, but JavaScript runtime/heap snapshots may retain copies. Do not market a "hide" button as a guarantee against reading already-granted data.

## 22. Clipboard, context menu, copy/paste, and autofill

UIs often provide a Copy button or allow text selection. If the label shows masked text while Copy grabs raw from the data store, users can leak data unexpectedly.

### 22.1. Two copy modes must be separated

~~~text
Copy displayed value:
  Copies "******4567"

Copy full value:
  Requires separate permitted action and context,
  may be disabled entirely.
~~~

An ambiguous "Copy" label causes wrong expectations. Use "Copy masked portion" and "Copy full number" when authorized/needed.

### 22.2. Clipboard is a copy outside the UI boundary

Once raw is copied, other apps or device clipboard history can read it. Clearing every clipboard copy via a JavaScript timeout cannot be guaranteed; consider disabling raw copy if unnecessary.

### 22.3. Autofill and password managers

Fields with sensitive values should be designed not to autofill/remember against purpose, though `autocomplete` attributes do not block users or extensions from reading data. When re-entering a contact number, use a separate edit workflow with authorization and validation.

### 22.4. Pasting masked values back to the backend

A common bug: a user opens a form from a masked response, edits status, and submits the whole object containing `******4567`. The backend overwrites the real phone with asterisks. Use **field-level PATCH for modified fields only**, never treating a masked string as valid source data.

## 23. Responsive web, mobile apps, and desktop UI

Masking policy must be consistent across client types, though **specific display controls may differ**.

### 23.1. Mobile apps

On mobile devices, easily overlooked surfaces include:

- Lock-screen notification previews.
- Recent-app snapshots/app switcher.
- Widgets, wearable notifications, or push payloads.
- Accessibility services and screen readers.
- Debug/crash reporting SDKs and performance monitoring.
- Offline/local databases, secure storage, and caches.
- Screen recording, screen casting, and screenshots.
- Deep links, share sheets, clipboard, and download folders.

If a push notification only needs to say "Order status updated," do not include full phone/address/secrets in the push payload just to mask it in the notification renderer. **Payloads sent through push services** must be minimized on the backend.

### 23.2. App switcher snapshots

Some operating systems provide flags or APIs to obscure app previews in certain states. Consult platform documentation and test real builds. Blocking previews reduces casual observation, but **does not replace access control or prevent all screenshot methods**.

### 23.3. Responsive layout

On small screens, CSS may hide a phone column while the API still fetches it. If mobile view does not need phone, use a **minimal output profile** in the request/response rather than treating `display:none` as data minimization.

### 23.4. Desktop apps and native integrations

Clipboard managers, notification centers, file dialogs, debug consoles, and crash dumps can retain copies. A desktop app's raw access needs scoping, channel controls, logging, and separate endpoints like any other client.

## 24. SSR, hydration, HTML source, and prefetch

In server-side rendering (SSR) applications, data can appear in:

- Initially rendered HTML.
- Bootstrap scripts or serialized initial state.
- Data-fetching payloads for hydration.
- Streaming HTML chunks.
- Prefetch caches, router data, and preview metadata.
- Edge caches or CDNs.
- Error/diagnostic pages.

### 24.1. Raw in initial HTML is a leak

A UI might replace the real number with `******` after hydration, yet raw already sat in the initial HTML and can be captured by "View Source" or edge caches. The server must render the **masked representation from the start**, not render raw and replace it on the client.

### 24.2. Data in hydration scripts

Example to avoid:

~~~html
<script>
  window.__INITIAL_ORDER__ = {
    recipientPhone: "0901234567"
  };
</script>
~~~

Even if the component renders `******4567`, `rawPhone` is in the source. Serialize only the DTO matching recipient permissions, or omit unnecessary fields completely.

### 24.3. Prefetch and router cache

A list page might prefetch a detail page containing raw data before the user clicks reveal. If raw is permitted only in a conditional workflow, prefetching exceeds scope. Do not auto-prefetch raw endpoints or share permission-scoped caches across sessions.

### 24.4. Caching at CDNs

A response masked for support must not be mistakenly served to an operator and vice versa. For sensitive personal data, verify headers, cache keys/`Vary`, authentication boundaries, and avoid public-caching user-scoped responses. `no-store` may be appropriate, but its real effect must be tested across the topology.

### 24.5. Bot/link previews

An internal URL pasted into chat can generate a preview title, snippet, or OG image. Previews may be fetched by bots/third-party services with different permissions. Do not include phones/addresses/raw notes in rendered metadata, even when main body text is masked.

## 25. Search, filter, sort, and autocomplete can expose hidden values

A field masked in the UI but allowed in `SEARCH`/`FILTER` can reveal information.

### 25.1. Reverse inference via filters

If not permitted to read `risk_score`, trying:

~~~text
GET /customers?risk_score_gt=50
GET /customers?risk_score_gt=70
GET /customers?risk_score_gt=80
GET /customers?risk_score_gt=90
~~~

allows a caller to infer which range a record falls into from `COUNT` or the ID list. Masking the `risk_score` cell does not close this inference channel.

### 25.2. Autocomplete

A phone search box might return suggestions like `"0901...4567"` or full contacts even though the result table shows masked values. Suggestion endpoints require the same authorization, purpose, field allowlist, and query limits.

### 25.3. Sort and ordering

Sorting by an unauthorized value can reveal relative ordering or grouping. If a field is hidden, `SORT`/`FILTER`/`AGGREGATE` permissions must not be implicitly granted via `VIEW` record permission.

### 25.4. Search result snippets and highlights

Search engines can include free-text excerpts in highlights. Enforce ACLs/labels at index/query/output time, not merely by masking one column in an HTML table.

### 25.5. Copying/exporting search results

An "Export all search results" button must reapply scope and output profiles on the server rather than using internal raw search job data. Bulk export is a separate action.

## 26. Tables, pagination, virtualization, and cell renderers

Large data tables often use virtualization and grid libraries; these components may hold entire records in client state while rendering only a subset of columns.

### 26.1. Virtualization is not minimization

A grid rendering 30 rows while its JS data source holds 10,000 raw records has still transferred that data to the client. Server-side pagination/filtering/projection per permission actually reduces received datasets.

### 26.2. Hidden columns and column choosers

Tables with "Hide column" or "Columns settings" usually still hold raw data for hidden columns. If a field is unauthorized, **do not include the field in the client dataset**; hiding display in the UI is insufficient.

### 26.3. Sorting and CSV from grids

Many libraries have auto-export features reading the **internal row model** rather than rendered text. A cell showing `******4567` while CSV exports `0901234567` is a common leak path. Exports must call a server-side endpoint enforcing separate permissions and schemas.

### 26.4. Empty states and counts

"1 customer matched this phone number" can disclose the existence of an unauthorized record. Record-level authorization must apply to counts, empty states, pagination totals, and tooltips.

### 26.5. Component reuse

A `PhoneCell` reused across support, delivery, and BI should not choose permissions based on page names. It only renders the representation approved by the API; policy belongs to the trusted decision source.

## 27. Printing, PDF, CSV, XLSX, reports, and screenshots

UI masking is frequently bypassed when users export or print data.

### 27.1. Print CSS is insufficient

If a page holds raw data in the DOM and `@media print` CSS hides it, raw may still sit in HTML, other exports, or PDF generators. For official printouts, the server should generate an **authorized data-reduced version**.

### 27.2. PDFs require true redaction upon release

A PDF with a black rectangle over text may still contain the text layer, annotations, metadata, attachments, or earlier versions in version history. Verify output after redaction via text extraction and visual inspection using appropriate tools. **UI overlays do not sanitize files.**

### 27.3. CSV and Excel

An export button might produce:

~~~csv
order_ref,status,masked_phone
ORD-DEMO-2048,IN_DELIVERY,******4567
~~~

If the recipient is only allowed masked views, the export must also exclude hidden `raw_phone` columns or internal worksheets. Inspect file bytes, hidden sheets, formulas, metadata, and export libraries.

### 27.4. `VIEW` and `EXPORT` permissions are not equivalent

Even if a delivery operator may view raw phone in the app to call a customer, they are not necessarily allowed to download the entire phone list. Exports create copies with different retention and recipients; ABAC must evaluate the separate action.

### 27.5. Screenshots and screen recording

Once raw is revealed to an authorized user, the app cannot absolutely prevent capturing or recording it. Managed device environments may offer additional controls, but they do not replace authorization and minimization. Avoid promising "screenshots are impossible" unless verified across all platforms.

## 28. Screen sharing, call centers, kiosks, and shared spaces

UI masking is especially helpful when multiple people can view a screen: in-person support, call centers, service counters, internal presentations, or shared devices.

### 28.1. Shoulder surfing

A bystander can read sensitive data off a screen. Default masking and time-limited reveals reduce exposure time, though physical/workspace measures are also needed.

### 28.2. Screen-share mode

Some applications offer a "screen-share mode": hiding sensitive fields by default or disabling reveals during sharing. However, apps cannot always detect every type of screen sharing; do not treat share-state detection as a security boundary.

### 28.3. Kiosks/shared terminals

Consider inactivity timeouts, logout, auto-hide, state clearing, browser cache, clipboard, local downloads, session locks, and administrative privileges. UI masking does not fix a previous user's active session left open for the next user.

### 28.4. Call centers and reading values aloud

Agents sometimes need to read part of an identifier for verification. Define **which portions may be spoken aloud** and use safer verification methods when possible. Just because the UI allows raw reveal does not mean an agent may read every field aloud to any caller.

## 29. Masking design must preserve semantics and data quality

Improperly masking values can cause users to make wrong decisions.

### 29.1. Colliding suffixes

Two people with the same last four digits will both appear as `******4567`. Never use a masked phone as a unique key for merging, selecting recipients, or identity verification.

### 29.2. Confusing masked with real values

A form showing `a***@example.test` without a "masked" label can mislead users into thinking the email is corrupted and overwriting it. Provide clear labels, states, and guidance.

### 29.3. Do not mask critical operational figures

A financial alert must display exact amounts to authorized users; masking them as `******` can break reconciliation. Detail/access must align with the task. Separate high-privilege financial views instead of unconditional masking.

### 29.4. Unicode and multi-byte characters

Emails/names may contain combining characters or emojis; slicing JavaScript strings by code unit can corrupt graphemes. If masking by visible characters, use Unicode-aware segmentation appropriate for the library/stack. Test accented Vietnamese text, compound names, RTL characters, and normalization forms.

### 29.5. Locale and separators

Account numbers, addresses, and phones may be formatted differently by country. Proper masking must define the canonical source and display locale rather than assuming spaces or hyphens indicate fixed structure.

### 29.6. Do not use masked text to reconcile sources

To verify accuracy or process corrections, authorized personnel may need the original in a trusted workflow. Do not use `"******4567"` as a canonical comparison value against the source.

## 30. Security/privacy review for a Reveal button

Before adding a button to display raw values, a privacy review should answer:

1. Why must the user see plaintext instead of masked/status?
2. Can actor and record scope be verified on the server?
3. Is a ticket, case, JIT approval, or additional verification step required?
4. Does the field carry special processing/display obligations?
5. Can an alternative action avoid disclosing raw, such as **click-to-call** through a controlled service within permitted scope?
6. Who is the recipient of the raw data, and do any SDKs/analytics/extensions receive copies?
7. How long may raw be displayed, and in which UI states?
8. Are `COPY`/`PRINT`/`EXPORT` of raw allowed?
9. If permission is revoked during reveal, how do UI and backend behave?
10. What should auditing record without duplicating secrets?
11. Have risks of exposure in screenshots, screen shares, history, and clipboard been considered?
12. Are there tests across mobile, web, SSR, offline, and error paths?

### 30.1. Click-to-call is an option to evaluate

If the task is only to call a customer, the application can trigger a calling service inside a trusted zone instead of sending the plaintext phone to the UI. However, the calling service still processes personal data and requires authorization, purpose, logging, provider review, and retention; do not treat it as "not processing data."

### 30.2. A "confirm" step does not create permission

Showing an "Are you sure you want to view?" modal may reduce accidental clicks, but without backend permission checks it is merely UX friction. A server-side decision is required.

### 30.3. Break-glass differs from standard Reveal

Emergency investigation access should not be granted via a generic show-password button. It requires scope, case ID, authority, expiration, enhanced audit, and post-review; do not downgrade classification across the entire source.

## 31. React: temporary reveal model and failure handling

The following TSX sample uses the server-returned masked value and only calls the raw endpoint when the user clicks Reveal. This is an **illustrative UI pattern**; adjust security controls, error mapping, HTTP headers, and business policies before production.

~~~tsx
import { useEffect, useRef, useState } from "react";

type MaskedPhone = {
  representation: "MASKED";
  display: string;
  revealAvailable: boolean;
};

type RawRevealResponse = {
  representation: "RAW";
  value: string;
  expiresAt: string;
};

type Props = {
  orderRef: string;
  ticketRef: string;
  contact: MaskedPhone;
};

export function SensitivePhoneDisplay(props: Props) {
  const [raw, setRaw] = useState<string | null>(null);
  const [expiresAt, setExpiresAt] = useState<number | null>(null);
  const [loading, setLoading] = useState(false);
  const [errorCode, setErrorCode] = useState<string | null>(null);
  const timeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const hide = () => {
    if (timeoutRef.current !== null) {
      clearTimeout(timeoutRef.current);
      timeoutRef.current = null;
    }
    setRaw(null);
    setExpiresAt(null);
  };

  useEffect(() => {
    hide();
    return () => {
      if (timeoutRef.current !== null) {
        clearTimeout(timeoutRef.current);
      }
    };
  }, [props.orderRef, props.ticketRef]);

  const reveal = async () => {
    if (!props.contact.revealAvailable || loading) return;

    hide();
    setLoading(true);
    setErrorCode(null);

    try {
      const response = await fetch(
        "/api/orders/" + encodeURIComponent(props.orderRef)
          + "/contact:reveal",
        {
          method: "POST",
          credentials: "same-origin",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            ticketRef: props.ticketRef,
            reasonCode: "CUSTOMER_CALLBACK"
          })
        }
      );

      if (!response.ok) {
        throw new Error("REVEAL_NOT_AVAILABLE");
      }

      const data: RawRevealResponse = await response.json();

      if (data.representation !== "RAW"
          || typeof data.value !== "string") {
        throw new Error("INVALID_RESPONSE");
      }

      const expiryMs = Date.parse(data.expiresAt);
      const remaining = expiryMs - Date.now();

      if (!Number.isFinite(remaining) || remaining <= 0
          || remaining > 30000) {
        throw new Error("INVALID_EXPIRY");
      }

      setRaw(data.value);
      setExpiresAt(expiryMs);
      timeoutRef.current = setTimeout(hide, remaining);
    } catch (_error) {
      hide();
      setErrorCode("REVEAL_UNAVAILABLE");
    } finally {
      setLoading(false);
    }
  };

  const visibleValue = raw === null
    ? props.contact.display
    : raw;

  return (
    <section aria-label="Contact number">
      <span aria-label={raw === null
        ? "Partially masked phone number"
        : "Full phone number currently displayed"}>
        {visibleValue}
      </span>

      {raw === null && props.contact.revealAvailable && (
        <button type="button" onClick={reveal} disabled={loading}>
          {loading ? "Verifying…" : "Show full number"}
        </button>
      )}

      {raw !== null && (
        <button type="button" onClick={hide}>
          Hide phone number
        </button>
      )}

      {expiresAt !== null && (
        <small>Full details are displayed temporarily.</small>
      )}

      {errorCode !== null && (
        <p role="status">Unable to display right now.</p>
      )}
    </section>
  );
}
~~~

### 31.1. Limitations of the example

- Session-appropriate CSRF protection and real request authentication must be added.
- Props `orderRef`/`ticketRef` must be checked on the server; `reasonCode` does not grant permission.
- Prevent raw responses from being captured by APM/logging/caching.
- Client code cannot guarantee clearing raw bytes from the heap.
- If the component unmounts while a request is pending, use `AbortController` or a mechanism to cancel/ignore stale responses.
- If the user switches tenant, role, tab, session, or page, cancel/hide and revalidate on the backend.
- This snippet does not handle `visibilitychange`, so sensitive products should add a policy to hide when backgrounded.
- The 30,000 ms duration is a UX example, not a mandatory organizational threshold.
- The server must still enforce expiry, permissions, and scope; do not rely on client `Date.now` to grant or revoke permissions.

### 31.2. Race-condition protections needed

Suppose a user clicks Reveal on Order A and switches to Order B before the response arrives. If Response A is written into Order B's state, the UI could expose the wrong record's phone. Solution: abort requests, use a request token/generation, and verify the current `orderRef` before `setRaw`. This is a UI bug with privacy consequences and must be tested.

### 31.3. Avoid raw in error objects

Do not log `response.json()`, request URLs with secrets, or raw values to `console.error`. Telemetry SDKs may automatically capture error context; test configurations and error boundaries.

### 31.4. Handling accessibility on expiration

Auto-hiding should not abruptly move focus or read raw aloud. Announce the status appropriately so users know why the number was hidden again, without accidentally speaking the full number via `aria-live`.

## 32. API contract tests and limits of TypeScript types

TypeScript provides a static contract on the client; it does not magically strip prohibited fields from network JSON.

### 32.1. Checking actual response shape

For a masked endpoint, expect:

~~~json
{
  "orderRef": "ORD-DEMO-2048",
  "status": "IN_DELIVERY",
  "maskedPhone": "******4567"
}
~~~

Do not assert only that `maskedPhone` exists; also assert that these paths are **absent**: `recipientPhone`, `rawPhone`, `paymentSecret`, `shippingAddress`, hidden nested fields, debug fields, and raw data in headers.

### 32.2. Prevent debug serializer leaks

A backend might add `_internal`, `data`, `debugPayload`, or `rawEntity` fields on errors. These paths must stay outside the schema allowlist. API tests should cover 4xx/5xx responses and traces.

### 32.3. Checking GraphQL per field resolver

A GraphQL API that masks `recipientPhone` on the main order query might expose it through `customer`, nested `delivery`, `exports`, or fragments. Field authorization and response tests are needed across all common paths.

### 32.4. Do not use CSS tests as the sole security test

Snapshot tests confirming `******4567` appears in the UI are insufficient. Inspect **network payloads and every sink**. If the response contains raw even when the component hides it properly, the security test must fail.

## 33. Test matrix: from field to workflow

| Scenario | Expected result |
|---|---|
| Support with matching ticket views order | Masked phone, only approved fields |
| Support with wrong ticket or tenant | Deny record, do not expose trailing digits |
| Operator with active assigned shipment | Raw only for fields required by policy |
| Operator after assignment ends | Reveal denied or expired |
| Analyst opens BI table | No phone, not even masked if unnecessary |
| Low-privilege user invokes Reveal via API | Server denies |
| Client tampers `revealAvailable=true` | Does not grant raw permission |
| Client tampers `reasonCode` to `SECURITY_AUDIT` | Does not grant permission |
| Masking function fails / short phone | Does not fall back to raw |
| Server adds `rawPhone` to JSON | Schema/test detects |
| UI applies CSS blur on raw phone | Network/state test detects raw |
| React state holds raw before reveal | Fails masked-only objective |
| SSR response has raw in HTML | Source/hydration test fails |
| Service worker caches raw reveal | Cache handling and expiry test detects |
| User switches record while request in flight | Does not display old record's raw |
| User logs out during reveal | Raw hidden, API permission revoked |
| Client backgrounded / opens app switcher | Hidden per platform policy |
| "Copy masked" button | Clipboard holds masked, not raw |
| "Copy raw" button without permission | Blocked |
| Export CSV/XLSX from masked table | No raw in columns or hidden sheets |
| Print/PDF with covering overlay | Inspect text layer, metadata, and export |
| Filter by full phone without permission | Cannot infer unauthorized values |
| Autocomplete returns raw values | Test detects and blocks |
| Logs/API errors contain raw phone | Sentinel test fails |
| APM/session replay records raw DOM | Detected and disabled/transformed appropriately |
| Guest opens recipient-specific link | Unreadable if out of scope |
| Cached raw response served to support | Disallowed |
| Field label changes Internal → Confidential | Output profiles and caches reviewed |
| User switches role/tenant during reveal | Permission revalidated |
| Source data deleted | Absent from caches/indexes/exports outside valid scope |
| Old backup restored | Labels, retention, and deletion state reapplied |
| Screen reader reads masked field | Reflects status without exposing raw before reveal |
| Mobile notification includes raw phone | Payload exceeding purpose detected |
| Client sends masked placeholder on update | Does not overwrite raw field |
| User lacks raw access but UI has `title` attribute | DOM test detects |

### 33.1. Both positive and negative tests are required

Simply returning `DENY` for every request makes the system unusable. Prove that authorized task owners receive the **exact level of data needed**, while others see nothing. For UI masking, usability and accessibility tests are as critical as security tests.

### 33.2. Synthetic sentinels

Create fake records with phone `0900004567`, fake secret `FAKE_ONLY_MASKING_SENTINEL_K2X4`, fake addresses, and tenants A/B. Search for these values in HTTP responses, HTML source, logs, caches, CSVs, PDFs, notifications, and telemetry. Never use real data as sentinels.

### 33.3. Test by inspecting network/copies, not OCR

To verify raw leaks, inspect API payloads, DOM text/attributes, file bytes, browser storage, and structured logs rather than merely eyeballing screenshots. Visual review helps UI quality, but **does not prove data minimization**.

## 34. Testing UI states and accessibility

A state-machine test should cover:

~~~text
MASKED
   | click Reveal (authorized)
   v
PENDING
   | success and TTL valid
   v
REVEALED
   | click Hide / expire / revoke / navigation
   v
MASKED

PENDING
   | deny/error/timeout
   v
MASKED + safe error

MASKED
   | no reveal permission
   v
MASKED, Reveal disabled or absent
~~~

### 34.1. Focus and keyboard

Test `Tab`, `Enter`, `Space`, and `Escape` if design uses `Escape` to hide; test focus after a button disappears, screen-reader accessible names, keyboard-only workflows, and `reduced-motion` preferences if animations exist.

### 34.2. Text truncation and locale

Test phones with country codes, accented Vietnamese names, IDN emails, null values, short strings, combining characters, RTL text, and multi-word names. Ensure masking algorithms do not corrupt Unicode or accidentally emit full local parts.

### 34.3. Reveal/loading states must not flicker raw

While a request is pending, the UI must remain masked. On API timeout, do not reveal an old value. When switching pages/records, do not retain raw from another component instance in shared state.

### 34.4. Visual regression vs. security regression

Snapshot tests verify stable layout/labels, but API/schema/policy tests must accompany them to confirm unauthorized data is never transmitted.

## 35. DLP, telemetry, session replay, and leaks outside the UI

A team can implement server-side masking properly yet leak raw data through observability tools.

### 35.1. Automatic instrumentation

APM SDKs, loggers, browser error trackers, and session replay can automatically capture:

- Network request/response bodies.
- Console logs.
- DOM/text/input values.
- URLs, navigation context, and query parameters.
- Screen snapshots or replay events.
- Global application state on exceptions.
- Exception breadcrumbs and debug tags.

### 35.2. Default masking in replay tools may not be enough

Verify the SDK on the **actual version and configuration**. A selector targeting sensitive inputs can miss `contenteditable`, custom components, tooltips, `<canvas>`, or dynamically generated DOM. A better policy is **not sending unnecessary raw to the client**, while configuring telemetry to minimize data by purpose.

### 35.3. Do not record data in validation errors

Instead of:

~~~text
ERROR: Cannot parse recipientPhone=0901234567
~~~

Record:

~~~json
{
  "operation": "support_contact_lookup",
  "error_code": "INVALID_CONTACT_FORMAT",
  "field_ref": "recipient_phone",
  "policy_version": "ui-mask-v1",
  "result": "DENIED_OR_UNAVAILABLE"
}
~~~

Do not log raw values in logs/alerts. Even field references and actor/record IDs require appropriate access controls and retention.

### 35.4. DLP is only a supplemental layer

Regex or classifiers scanning payloads can have false negatives, especially with images, compressed files, obfuscation, Unicode, and custom formats. Do not treat "no DLP alert" as proof that the server restricted fields properly.

## 36. Masking and data lifecycle: retention, deletion, lineage

Masking limits **visibility**, whereas retention/deletion govern **data existence and processing**. They do not replace each other.

### 36.1. Table of assets that may contain raw and masked data

| Asset | Where raw/masked may exist | Governance required |
|---|---|---|
| Production DB | Raw per purpose | Access control, classification, retention, and correction |
| Masked API response | Masked/omitted | Scope, serializer, cache |
| Reveal response | Temporarily granted raw | JIT authorization, `no-store`, audit, TTL |
| Browser memory | Raw after reveal | Hide, lifecycle, limitations |
| Download/export | Raw or masked copies | Action/recipient/retention |
| Logs/APM | Raw if instrumentation misconfigured | Safe telemetry, cleanup |
| Search index | May contain raw fields | Index allowlist, ACL, and deletion |
| BI data mart | Raw/aggregate depending on design | Output label, small-group review |
| Email/chat | Previews/attachments may hold raw | Recipients, permissions, copies |
| Dev/test | Synthetic or exceptional raw copies | Transformation, access, TTL |
| Backup/archive | Source snapshots and historical data | Rotation, restore revalidation |
| Partners/AI providers | Possible copies/representations | Purpose, contract, deletion/retention |

### 36.2. Masked UI does not automatically delete the source

A valid deletion request or retention expiry must apply to the real data and manageable copies, not merely switch the UI from raw to `******`.

### 36.3. Restore and replay

After restoring, reapply classification, permissions, and deletion states before opening the dataset; an old backup may contain raw data previously deleted from the source. Replaying old events must also check current purpose/retention.

### 36.4. Masked copies still have a lifecycle

A masked phone can retain identifying fragments; derived data is not automatically `Public`. CSVs or screenshots created from a masked UI may also carry separate labels/retention depending on risk and recipients.

### 36.5. Legal hold differs from display permission

A record required to be held under an obligation can be preserved in a restricted store without being displayed raw to all staff. A hold is not grounds to bypass ABAC or skip review.

## 37. Label inheritance and review when output changes

A data flow:

~~~mermaid
flowchart LR
    A["Raw contact DB / Confidential"] --> B["Support masked view"]
    A --> C["Assigned delivery raw view"]
    A --> D["Approved aggregate report"]
    B --> E["UI screenshot / support evidence"]
    C --> F["Device transient cache"]
    D --> G["BI / published report"]
    A --> H["Backup"]
    I["Catalog and classification"] --> A
    I --> B
    I --> C
    I --> D
~~~

### 37.1. Do not downgrade source labels because the UI masks numbers

The raw asset still contains plaintext phones; the masked UI is a presentation form. Source labels must not be changed via `className` or UI settings.

### 37.2. Outputs can be evaluated separately

An aggregated report without direct identifiers may be assigned a different label level, but re-identification risk via small groups, time, region, and auxiliary data must be assessed.

### 37.3. When field labels change

If a field previously `Internal` is upgraded to `Confidential`, masked/raw APIs, caches, reports, search, exports, and group sharing may require updates. **UI policy cannot automatically fix old copies.**

### 37.4. New fields must default to omitted

When an entity adds `emergency_contact` or `identity_document`, response DTOs/profiles must use an allowlist; do not automatically return new fields merely because a serializer includes them by default.

## 38. Monitoring and effectiveness metrics for UI masking

| Metric | What we want to know |
|---|---|
| % of masked endpoints returning only approved fields | Server-side minimization coverage |
| Number of raw values leaked via masked APIs | Leak defects |
| Number of raw reveals by role/purpose | Plaintext access frequency |
| Number of reveals denied due to wrong assignment | Record-level enforcement activity |
| Number of reveals without approved purpose/case | Policy gaps |
| Rate of mask failures not falling back to raw | Fail-safe correctness |
| % of sensitive fields with an output profile | Field governance coverage |
| Number of schema changes pending masking review | Field drift risk |
| Number of telemetry/session replay incidents | Out-of-UI copies |
| Number of export defects containing unauthorized raw | Operation-level enforcement |
| Number of stale raw cache/role-change incidents | Revocation quality |
| Pass rate of DOM/network/storage tests | Technical verification |
| Valid task completion rate | UI retains enough usable data |
| Rate of reveal actions during screen sharing/kiosk | UX/workflow improvement opportunities |
| Number of data copies and TTLs lacking owners | Lifecycle coverage |

### 38.1. Do not discourage reveals solely to improve KPIs

Some systems measure "fewer reveals is better." This metric can be useful but insufficient; reducing reveals by breaking business operations or showing raw by default is wrong. Measure **data minimization and task success** together.

### 38.2. Track without collecting more raw data

Counting decisions/actions/field profiles and error categories within a safe scope is enough; do not log raw phones, screenshots, or full JSON just to prove masking works.

## 39. Incident: UI looks masked but API returns raw

Suppose a release replaces a DTO with an entity. Support still sees `******4567` because the component blurs via CSS, yet DevTools/API responses receive both phone and `shipping_address`, plus newly added sensitive fields.

Response procedure:

1. **Contain:** disable the endpoint/feature, block exports, or deploy a safe projection fix.
2. **Verify scope:** API versions, roles, tenants, field names, timeframe, and request counts.
3. **Locate copies:** browser/CDN caches, logs/APM, analytics/session replay, exports, emails/tickets, and screenshots if any.
4. **Assess classification/C/I/A and obligations:** content types, recipients, linkability, and scale.
5. **Coordinate authorized leads:** Data owner, Security, Privacy/Legal, and custodians.
6. **Remediate:** DTO allowlists, row/field authorization, justified purges, cache-key rotation, and disabling raw telemetry.
7. **If real secrets were exposed:** evaluate revocation/rotation per incident response.
8. **Regression test:** real API responses, error paths, grid exports, GraphQL, APM, and caches.
9. **Address distributed copies:** revoke/restrict/delete where possible, without claiming they disappear automatically.
10. **Close incident with evidence:** document what was verified, remaining limitations, and improvement plans.

**Merely changing CSS to asterisks does not resolve an API leak.** Fix the data flow at the issuing source.

## 40. End-to-end case study: delivery support interface

### 40.1. Context

An enterprise runs an order system, support portal, delivery app, and operations BI. The source contains:

~~~text
order_ref         INTERNAL
delivery_status   INTERNAL
recipient_name    CONFIDENTIAL
recipient_phone   CONFIDENTIAL
shipping_address  CONFIDENTIAL
payment_secret    RESTRICTED
customer_note     UNKNOWN_PENDING_REVIEW
~~~

Labels are illustrative under an assumed rubric.

### 40.2. Initial design

Backend `GET /orders/{ref}` returns the full entity. The React grid receives all fields and hides phone via CSS blur, and other fields via conditional rendering. The CSV export button downloads the raw entity, and APM auto-logs JSON responses.

Issues:

- Support receives plaintext beyond need.
- Other tenants' records can be viewed if queries lack predicates.
- UI masking occurs only after data reaches the browser.
- Exports/telemetry create unnecessary copies.
- Schema additions can leak automatically.
- Retention of client caches and export files is unclear.

### 40.3. Purpose-based design

| Group | Backend output | Additional permissions | Channel |
|---|---|---|---|
| Support with ticket | ref, status, masked phone | Reveal when genuinely needed and approved | Managed support portal |
| Assigned operator | ref, status, delivery contact/address | No bulk export | Assigned delivery app |
| Finance | Approved transaction fields | Contact unmask usually unnecessary | Finance portal |
| Analyst | Daily/regional aggregates | No raw drill-down | Approved BI |
| Unauthorized user | Do not return record | No reveal | Deny |

### 40.4. API contract

The support endpoint returns `contactDisplay`, never `rawPhone`. The reveal endpoint is a separate action that revalidates the ticket and actor; audit stores metadata only. Queries constrain tenant/assignment, and serializers enforce allowlists. Analytics receives no phone number—even masked—when unnecessary.

### 40.5. Verification steps

- Support network responses exclude `rawPhone`/`payment_secret`.
- DOM and hydration payloads contain no raw prior to reveal.
- Clipboard from "Copy masked" contains only the masked value.
- CSV/print/PDF contain no hidden raw columns or text layers.
- APM captures no raw data, including on errors/retries.
- Operators after assignment ends cannot re-reveal.
- Data in backups/warehouses/AI providers has separate purpose, labels, and lifecycles.
- Cross-tenant requests deny the entire record.
- UI accessibility still allows agents to complete legitimate tasks.

### 40.6. Expected outcome

Support resolves tickets with less exposure, operators still get the exact contact needed for delivery, and granting raw access becomes an **authorized and audited action** rather than a CSS effect. This is how UI masking contributes to privacy-by-design without sacrificing business correctness.

## 41. Anti-patterns and fixes

| Anti-pattern | Risk | Better approach |
|---|---|---|
| API returns raw then CSS blurs | Raw already reached client | Server-side masked DTO |
| Putting raw in hidden `span` | DOM still contains it | Do not render/send raw before authorization |
| Using `aria-hidden` to protect data | ARIA is not access control | Server-side field policy |
| Tooltip/`title` contains raw | Hover/DOM leak | Use masked text |
| Raw string in React props | DevTools/state has raw | Mask on backend before response |
| Masking via client regex | Raw reached client; regex misses | Trusted transform/allowlist |
| Treating `******4567` as anonymous | Linkability remains | Evaluate output and recipient |
| Masking `payment_secret` and sending | Secret still handled where unneeded | Deny/omit |
| Using masked phone as unique ID | Multiple records share suffixes | Opaque record key + authorization |
| Submitting masked string in `UPDATE` | Overwrites source data | Patch only modified fields |
| Reveal button only sets `show=true` | No permission gate | Server-side reveal endpoint |
| Showing only a confirm modal | UX instead of authorization | Verify actor/purpose/record |
| Raw reveal using cacheable `GET` | Raw can be cached | Appropriate endpoint/headers/scope |
| Storing raw in `localStorage` | Uncontrolled persistence | Avoid storing raw on client |
| Raw in SSR initial state | View Source/edge leak | Render masked from server |
| Virtualized grid with full rows | Client receives all data | Server filter/projection |
| Hiding column yet exporting raw | CSV/Excel leak | Permission-based export profile |
| Print CSS overlay | PDF retains original text | Server-side redaction/export |
| Screen reader speaks raw via `aria-label` | Transmits data against purpose | Accessible masked state |
| Treating auto-hide as absolute deletion | Clipboard/heap/screenshots remain | Narrow raw permissions upfront |
| Logging raw to APM | Creates copies at provider | Safe telemetry from source |
| Masking failure falls back to raw | Severe fail-open | Deny/hold |
| `SUPPORT` role views all tenants | BOLA/IDOR | Record/tenant authorization |
| Adding entity field auto-serializes | Schema drift leak | Output allowlist and contract tests |
| Searching/filtering hidden field | Inference | Field operation permissions |
| RAG/AI masks only the answer | Raw entered model context | ACL and minimization before model |
| Changing source label after UI mask | Wrong down-classification | Keep source label, review output |
| Treating view revocation as deletion | Copies remain | Lineage + deletion workflow |
| Restoring backup without review | Old raw/permissions return | Reapply policy/deletion state |

## 42. Scenario exercises

### Scenario A — CSS blur on customer profile

The support portal fetches raw phone from the API and applies `filter: blur(6px)`. Onlookers have trouble reading the screen.

**Question:** Has the system protected users permitted only to see masked views?

**Hint:** No; the browser already received raw. Fix the API response/DTO and field authorization; use CSS blur only as supplemental UX for authorized users.

### Scenario B — Copy button grabs a different value than displayed

The UI shows `******4567`, but the Copy button puts `0901234567` into the clipboard.

**Question:** Where is the issue?

**Hint:** Copy is an action beyond `VIEW_MASKED`; users assume they copied the masked version. Copy the displayed representation or gate `COPY_RAW` under separate permission and purpose.

### Scenario C — Operator just ended their shift

A delivery operator clicked Reveal, and later the assignment was revoked. The browser still holds raw in state and the user can still click "Copy full number."

**Question:** What controls are needed?

**Hint:** Raw actions must revalidate on the server, hide/clear state per lifecycle, limit caching, and revoke; recognize that already-seen info cannot be absolutely recalled.

### Scenario D — Form writes asterisks into the DB

An account management page returns a masked phone to a staff member; they edit the address, click Save, and the backend overwrites the phone with `******4567`.

**Question:** Why did this happen?

**Hint:** Mixing the display DTO with the edit command. Send only modified fields, use a dedicated PATCH/command, and verify `WRITE` authorization.

### Scenario E — SSR masks only after hydration

HTML source contains the real number in `__INITIAL_STATE__`, and after hydration it becomes `maskedPhone`.

**Question:** Why is it still a leak?

**Hint:** Raw was already in the source/script and visible to CDNs/caches/DevTools. The server must render masked responses and minimal hydration payloads from the start.

### Scenario F — PDF with black rectangles

A document containing ID numbers has black rectangles pasted over them on export, yet the text underneath can be copied.

**Question:** Is this true redaction?

**Hint:** No. Remove content from the document representation, metadata, and text layer, then inspect the released file.

### Scenario G — Analyst wants to keep masked phones

A statistics report needs only order counts by day/region. The BI API still returns `******4567` per row thinking it is safe.

**Question:** Is this minimized?

**Hint:** No; the phone field is unnecessary and should be omitted at the source. Masks can still link personal data; consider aggregation and inference review.

### Scenario H — Search by full phone

The UI masks phone, but a "Phone equals" filter allows entering a value and checking whether an order exists.

**Question:** Is there a bypass?

**Hint:** Information can be inferred via `FILTER`/`COUNT`. Search/filter permissions, tenant scope, rate, and purpose must be evaluated separately.

### Scenario I — Session replay auto-capture

API masking works properly, but a group of valid operators reveals full numbers. A session replay SDK records screen contents and sends them to a provider.

**Question:** Where does the risk remain?

**Hint:** The provider is a new recipient of raw data. Review session replay controls, disable raw capture, constrain purpose/retention, and verify on dynamic UIs.

### Scenario J — Masking algorithm breaks Unicode

A Vietnamese name with combining diacritics is sliced mid-character, causing the UI to render broken glyphs and making profiles hard to distinguish.

**Question:** What should be tested?

**Hint:** Unicode graphemes/normalization, locale, length, data quality, accessibility, and use-case compatibility; avoid naive slicing across languages.

### Scenario K — Exposing phone to all support staff

Product assumes the entire support team has `Confidential` clearance and adds a Reveal button to all orders.

**Question:** What conditions are missing?

**Hint:** Ticket/record assignment, tenant, purpose, raw action, duration, approval, and audit; clearance is only one attribute.

### Scenario L — Deleting data in the UI

A deletion request is handled by switching the UI to "Information hidden." Raw remains in the database, warehouse, indexes, and logs.

**Question:** Is deletion complete?

**Hint:** No. UI masking does not replace end-to-end retention/deletion; inventory/lineage, copy handling, and justified exceptions are required.

## 43. UI masking implementation checklist

### 43.1. Requirements and permissions

- [ ] Asset/field inventory, owner, label, C/I/A, and obligation tags exist.
- [ ] Purpose, actor, tenant, record relationship, and recipient are known.
- [ ] Distinguish `DENY_RECORD`, `OMIT`, `MASK`, `DERIVE`, and `RAW`.
- [ ] Use masked only when the recipient genuinely needs the visible fragment.
- [ ] Do not assume masked values are anonymous by default.
- [ ] Do not use UI hiding to replace server authorization.
- [ ] `VIEW_MASKED`, `REVEAL_RAW`, `COPY_RAW`, `EXPORT`, and `UPDATE` have separate policies.
- [ ] Raw reveal has scope, TTL, case/approval, and audit when required.
- [ ] Users outside scope do not even receive masked values of the record.

### 43.2. Backend and data contracts

- [ ] Masked APIs return only approved fields under strict DTOs.
- [ ] Queries use trusted tenant/assignment/record predicates.
- [ ] Labels/roles/purposes are not accepted verbatim from client assertions.
- [ ] Masking fails safe, never falling back to raw on transform error.
- [ ] Do not serialize raw entities or debug fields.
- [ ] Raw endpoints are separate actions with revalidation.
- [ ] Caching/CDN/proxy/service workers are checked per profile/permission.
- [ ] Tests cover hidden fields, GraphQL, nested objects, and error paths.
- [ ] Do not use `LIMIT` or CSS in place of authorization.
- [ ] Reviews trigger when schemas, labels, purposes, or SDKs change.

### 43.3. UI/UX and accessibility

- [ ] Masked representation renders directly, not raw hidden via CSS.
- [ ] No raw values in DOM, props, hidden inputs, data attributes, or initial state before reveal.
- [ ] Reveal button has clear state, loading, denied, expiry, hide, and UX.
- [ ] On switching record/tab/logout, old raw is not shown.
- [ ] Stale async responses and race conditions are handled.
- [ ] "Copy masked" button does not copy raw.
- [ ] No raw stored in `localStorage`/`sessionStorage`/`IndexedDB` outside policy.
- [ ] Raw never appears in URL, autocomplete, tooltip, `title`, or `aria-label` outside permission.
- [ ] Screen reader/keyboard/locale/Unicode are tested.
- [ ] Print/export/PDF are handled via data contracts, not merely print CSS.
- [ ] Mobile notifications, app previews, and screen-sharing are reviewed.
- [ ] When permissions change, UI/backend revalidate appropriately.

### 43.4. Monitoring and lifecycle

- [ ] Logs, APM, session replay, and analytics do not capture unnecessary raw.
- [ ] Telemetry records metadata, not raw payloads or secrets.
- [ ] Search/filter/sort/count do not disclose hidden fields outside permission.
- [ ] CSV/XLSX/PDF contain no hidden raw data or unredacted text layers.
- [ ] Tested with synthetic sentinels across API, DOM, cache, logs, and exports.
- [ ] Positive/negative, UX, accessibility, and e2e tests exist.
- [ ] Raw copies at partners, AI providers, email, chat, and test environments are governed.
- [ ] Masking does not replace retention/deletion and legal hold reviews.
- [ ] Restore/replay reapplies labels, permissions, and deletion state.
- [ ] Incident workflow exists when an API returns raw while the UI looks masked.
- [ ] Evidence and owners verify controls are enforced.

---

**Key takeaway:** **UI masking** helps users see only the **level of information needed**, but **a visual mask is not a security boundary**. Once plaintext enters an HTTP response, DOM, React state, SSR payload, analytics, clipboard, or cache, CSS blur and asterisks cannot recall it. **Verify record/action/purpose/label on the server, return a masked DTO or omit fields before data leaves the source**, gate plaintext reveals with separate permissions and time limits, and test every display, copy, export, print, search, and logging path. Any source data or created copies must still be governed through **classification, minimization, retention, deletion, sharing controls, and lineage**.
