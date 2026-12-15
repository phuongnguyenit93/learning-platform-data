# Partial Data Display: Designing Secure UI Masking

> **Chapter:** Encryption and Data Masking  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy across the entire personal data lifecycle, from purpose specification, collection minimization, transparent notice, and exercising data subject rights to Privacy by Design, sharing, retention, data deletion, and privacy impact assessment.

## 1. Learning Objectives

After studying this lesson, you will be able to:

1. Explain why only the **necessary portion of data** should be displayed for each task, user, and context.
2. Distinguish **display masking** from encryption, tokenization, pseudonymization, anonymization, and data deletion.
3. Choose suitable partial display patterns for phone numbers, emails, accounts, payment cards, and other sensitive fields, and understand when to hide completely.
4. Design controlled **reveal-more** flows and ensure information does not leak via APIs, DOM, notifications, exports, or logs.
5. Assess disclosure risks across data fragments, write testing criteria, and apply Privacy by Design to products.

## 2. What Is Partial Data Display?

**Partial data display** is the practice of presenting only a selected portion of an original value while hiding the remaining characters or segments. For example, a contact management screen displays **"Phone number ending in 4821"** instead of showing the entire phone number. Users can still distinguish stored contact methods without viewing full details.

This mechanism solves a common situation: a system needs personal data to operate, yet **the person looking at the screen does not always need to know the entire value**. Typical places to apply it:

- Customer, account, and transaction lists.
- Pages confirming channels for security codes or notifications.
- Support agent interfaces verifying a contact method.
- Invoices, receipts, on-screen notifications, and history pages.
- Activity reports and screenshots used in internal discussions.

Hypothetical data examples:

| Original data (illustrative only) | Suggested display | Reason |
|---|---|---|
| Phone number `+84 912 345 678` | `Phone number ending in 5678` | Helps recognize the registered number while reducing exposure of the rest. |
| Email `minh.anh@example.org` | `Registered email: m•••@e••••••.org` | Aids rough recognition; may still leak clues. |
| Hypothetical payment card `4111 1111 1111 4821` | `Card •••• 4821` | Distinguishes payment methods. |
| Hypothetical bank account `012345678901` | `Account ending in 8901` | Supports selecting an account during operations. |
| Personal identifier | `Verified` | If the purpose is solely status checking, no characters need to be shown. |
| Home address | `Saved shipping address` or needed region only | Avoids exposing detailed addresses in lists. |

**These are design examples, not default rules for every data field.** Even the last 3–4 characters can sometimes be too much alongside a name, location, or sensitive context. The number of retained characters must stem from processing purpose and risk assessment.

## 3. Distinguishing Easily Confused Measures

| Measure | Primary goal | Can original data still exist? | Sufficient to conclude anonymity? |
|---|---|---|---|
| **Partial display / masking** | Reduce what a viewer sees in a given context. | Yes, original data is usually still processed in the system. | **No.** |
| **Encryption** | Protect data confidentiality against parties without valid keys, at rest or in transit. | Yes; authorized parties/keys can decrypt. | **No.** |
| **Tokenization** | Replace values with tokens; mapping tables or token vaults are managed separately. | May remain in the vault or source system. | **Not by default.** |
| **Pseudonymization** | Reduce direct link to identity when additional info is managed separately. | Yes, or remains linkable back. | **Not by default.** |
| **Anonymization** | Make data no longer linkable to an individual by means reasonably likely to be used in the applicable context. | Depends on method and retained data. | Requires **assessing outcomes and context**. |
| **Complete hiding / field omission** | Disclose no value to a recipient or function. | May remain where storage is permitted. | Does not automatically make source data anonymous. |
| **Policy-based data deletion** | End retention of data no longer needed. | Must consider copies, exports, and backups. | Fundamentally different from partial display. |

**Masking controls what is disclosed, not protection along the entire data path.** For example, if a web server returns the full phone number and the browser uses CSS to mask the middle of the string, anyone with browser developer tools can still read the original value from network responses, HTML, or JavaScript.

This lesson focuses on the **data presentation layer**. When building solutions, combine it with authorization, transport security, encryption at rest, and data lifecycle governance.

## 4. Design Principle: Disclose Only What Is Needed to Complete the Task

Ask four questions before choosing a masking pattern:

1. **Who is looking?** Account owner, authorized delegate, support agent, administrator, email recipient, or unauthenticated visitor?
2. **What do they want to do?** Pick a phone number to receive a code, distinguish two cards, check verification status, or edit contact info?
3. **What is the minimum data level?** Are the last 4 digits, part of a domain, a user-chosen label ("Corporate Card"), or simply "Verified" needed?
4. **If the screen is shoulder-surfed, photographed, saved in history, or shared, what is the risk?** Could the data help identify someone, confirm they hold an account, or aid phishing attacks?

A practical rule: **display as little as possible on initial rendering**. Increase detail only with a specific purpose and commensurate controls.

### 4.1. Sensitivity Depends on Context

For instance, the last four digits of a card may be helpful on a payment selection page. Conversely, on a public list containing full names, addresses, and workplaces, the last four digits can serve as an extra clue linking users to external sources.

A partially masked email can still reveal a company name, service provider, or username length. An address shortened to a postal code or ward/commune can still pinpoint someone in a small group. Therefore, **never evaluate an individual data cell in isolation from the whole screen and other data sources**.

### 4.2. Watch Out for Data Derived from Original Data

Not only the primary field needs protection. The following can also cause disclosure:

- Display names automatically inferred from email addresses.
- Search suggestions, autocomplete, and history lists.
- Avatars or recipient labels next to masked info.
- QR codes, URLs, PDF metadata, and HTML attributes.
- Lock-screen push notifications or email subject lines.

If one field is masked while another component displays the same info in full, the masking control fails its goal.

## 5. Selecting Partial Display Patterns by Data Type

There is no single `mask()` function safe for every field. Policies must specify data type, viewer, purpose, format, and residual risks.

| Data type | Patterns to consider | Situations not to expose more |
|---|---|---|
| **Phone number** | `Ending in 5678`; user-defined label like `Personal Phone` can be used. | Unverified visitor or screens where someone else's number could be inferred. |
| **Email** | `m•••@e••••.org` or `Email added`. | Domain or initial characters reveal organization, identity, or participation in sensitive services. |
| **Payment card** | `Visa •••• 4821` if business genuinely needs to distinguish cards. | Never use displayed portion as sole proof of cardholder verification; follow applicable payment security standards. |
| **Account number** | `Account •••• 8901` when picking an account. | Parties lacking permission to view others' account lists. |
| **Identity document** | `Verified`, `Document ending in …` when clearly needed. | Lists, notifications, and support records needing only status. |
| **Address** | City or broad region; `Saved delivery address`. | Addresses of individuals at personal safety risk; street/apartment numbers unnecessary. |
| **Date of birth** | Age band or `Age eligible` status. | Full day/month/year unnecessary for current activity. |
| **Health / HR data** | Status or aggregated figures per appropriate permission. | Partial values can still expose a private event. |

If users need to distinguish multiple items sharing the same last four digits, **do not automatically reveal more digits**. Add user-defined labels, method types, dates added, or other less sensitive differentiators after holistic evaluation.

## 6. Controlling Data Flow from Server to UI

### 6.1. Mask Before Sending Data to Recipients

The goal is that people or devices without full-view permission **never receive full values** in that feature's response.

~~~mermaid
flowchart TD
    A["User requests list page"] --> B["Server verifies identity and purpose-based permission"]
    B --> C["Reads data per access permission"]
    C --> D["Applies minimal display policy on server"]
    D --> E["Builds DTO with permitted display values only"]
    E --> F["Returns API response and renders UI"]
    F --> G["Checks DOM, cache, logs, events, exports, and notifications"]
    F --> H{"User needs full view?"}
    H -->|No| I["Keep shortened form"]
    H -->|Yes| J["Require purpose, permission, and extra verification if appropriate"]
    J --> K["Return only needed data within allowed scope and duration"]
    K --> L["Log access and limit retention"]
~~~

**Note:** Server-side masking does not replace access control on the data source. The server must still protect data stores, raw fields, and internal endpoints. Where users themselves are permitted full view, provide a dedicated request flow rather than pre-sending data and hiding it via CSS attributes.

### 6.2. TypeScript Implementation Example

This is **server-side illustrative code** demonstrating the "return masked DTOs only" principle. In real applications, this runs after authentication and authorization; phone data must be normalized and validated on input/storage.

~~~ts
type CustomerRecord = {
  id: string;
  phoneE164: string | null; // Data normalized at input/storage step
  phoneVerified: boolean;
};

type CustomerListItem = {
  id: string;
  phoneDisplay: string;
  phoneVerified: boolean;
};

// Apply only to normalized, valid phone numbers.
// If too short or invalid, hide completely.
function phoneDisplay(phone: string | null): string {
  if (!phone) return "No phone number";

  const digits = phone.replace(/\D/g, "");
  if (digits.length <= 4) return "Phone number saved";

  return "Phone number ending in " + digits.slice(-4);
}

// Call only after authenticating requester,
// checking record view permission and list retrieval purpose.
function toAuthorizedListItem(record: CustomerRecord): CustomerListItem {
  return {
    id: record.id,
    phoneDisplay: phoneDisplay(record.phoneE164),
    phoneVerified: record.phoneVerified,
  };
}

// DTO returned to client does NOT include phoneE164.
// Full-view endpoint (if any) must check permissions separately.
~~~

**Checkpoints:**

- Do not include `phoneE164` in list-page DTOs, GraphQL selections, JSON embedded in HTML, or client-side hydration state.
- Do not send full numbers and mask them via `password` inputs, CSS `filter`, `text-overflow`, post-render JavaScript character replacement, or overlays on real text.
- Never allow clients to alter view permissions via client parameters like `?showFull=true` without server-side permission checks.
- If a full-view API exists, it must return fields for the **exact record, exact subject, and exact purpose**, with time controls and appropriate access logging.

### 6.3. Handling Missing, Short, and Malformed Values

A naive masking function easily fails on short or non-standard strings:

~~~ts
// Unsafe approach:
function unsafeMask(value: string) {
  return "••••" + value.slice(-4);
}

// For "1234", the result still exposes all 4 original characters.
// For emails, naive slicing can reveal unintended sensitive parts.
~~~

Policies should clearly state: how empty values display; hiding completely when shorter than a threshold; keeping malformed values off the UI; whether country codes/prefixes are retained. Specifically for Unicode, internationalized emails, or strings with combining characters, slicing by character index can garble output; normalize and test by data type.

## 7. When Users Need to View the Full Value

Certain legitimate functions require viewing or editing full details: account owners checking shipping addresses, payees verifying account numbers, or specialized teams handling data subject requests.

Instead of showing everything by default, design a controlled **"Show full"** action:

1. Verify the requester is logged in and authorized for the **exact record**.
2. Verify a **valid purpose** for viewing; consider re-authentication or MFA if risk is high.
3. Require an explicit user action; never auto-expand all values in a list.
4. Return only needed fields for an appropriate display window; close on navigation, session end, or timeout.
5. Log the access event with **minimal metadata**, avoiding logging the original value.
6. Set rate limits and detect anomalous bulk viewing.

UI example:

~~~text
Contact Method
Phone: Ending in 5678          [Show full]
Status: Verified

After authorized action:
Phone: +84 912 345 678         [Hide]
~~~

The **"Show full" button does not substitute for authentication**. Every authorization decision must be enforced on the server and be able to deny access. If a value is returned during a full-view session, still avoid storing it unnecessarily on the client, in logs, or in behavior-tracking tools.

## 8. Common Leak Paths Beyond the Visible Area

Properly masking the visible string solves only part of the problem. Inspect the entire data path.

| Location | Common mistake | Control measure |
|---|---|---|
| **API / network** | JSON response returns full number even though UI shows masked text. | Return minimal DTOs; separate endpoints with full-view permission. |
| **DOM / HTML attributes** | Original value resides in `data-*`, `title`, hidden fields, or tooltip structures. | Never put original data into the DOM of pages with partial-view permission only. |
| **Client state / cache** | Stores, hydrated data, or offline caches retain full values. | Supply permission-scoped data; restrict caching and clear when context ends. |
| **Logs / event analytics** | URL logs, queries, render errors, forms, or click events contain original data. | Avoid logging unnecessary PII; filter, mask, and control analytics tools. |
| **Search / autocomplete** | Suggestions display full numbers or emails of other people. | Check permissions per result and return masked labels only. |
| **Notifications / email** | Lock screens or email subjects display full values. | Use messages with enough context but minimal data; consider public-device environments. |
| **CSV/PDF exports / printing** | Exports pull straight from source data, bypassing screen policies. | Apply dedicated export policies by role and purpose; check metadata. |
| **Copy / screen sharing** | Copy button grabs raw value while user only has partial-view rights. | Copy only permitted value or require a separate authorization flow. |
| **Accessibility** | Screen-reader text holds raw value even though visual text is masked. | Align data level across visual content, accessibility labels, and spoken text. |
| **Support tools** | Agents take screenshots, send transcripts, or export tickets containing raw values. | Enforce minimal-sharing guidelines and control data entering tickets. |

An easily missed bug is **masking visually before the user's eyes while exposing everything via a "Copy" button**. If the user is not allowed to see the raw field in that function, copying must not bypass the control layer.

## 9. Risk When Multiple Fragments Are Combined

Masking reduces information exposed in a single view, yet **does not guarantee preventing re-identification**.

### 9.1. Piecing Information Across Screens

Suppose a list page displays:

~~~text
Person A — phone *** 5678
Person A — email m***@e******.org
Person A — region Z, joined week 42
~~~

Each piece alone might not identify someone. However, combining name, region, timeframe, or other public sources lets viewers narrow identity substantially. If two screens mask **different segments of the same value**, piecing them together can even reconstruct many original characters.

**Countermeasure:** Apply consistent policies for the same data across channels; review the complete set of information a role can collect and combine, including across repeated uses.

### 9.2. Seeing Last Digits Can Still Enable Fraud

Some support or transaction systems use the last 4 digits to distinguish methods. If agents or attackers treat those four digits as **proof of identity verification**, they can be fooled. Partially displayed info only identifies an item; it is not a sufficiently strong authentication factor.

**Countermeasure:** Authenticate via independent, risk-appropriate mechanisms; never ask customers to read back already displayed info as proof of ownership.

### 9.3. Low-Entropy Data

Dates of birth, postal codes, department codes, or phone numbers in a small set have few combinations. Keeping even a few characters can still make a value nearly unique in a given context. The "keep last 4 characters" rule must be tuned to length, distribution, and links to other fields.

## 10. Balancing Privacy, User Experience, and Usability

**Good design lets users complete tasks even when data is masked.** If too little info causes account mix-ups, users may resort to sharing full details over less secure channels.

Supporting techniques:

- Use **descriptive labels** such as "Notification Phone," "Primary Card," or "Payroll Account" if legitimately set by users or the business.
- Use statuses like **"Verified," "Unverified,"** update dates at needed granularity, or organizational labels instead of exposing more sensitive characters.
- Use phrasing like **"Ending in 5678"** instead of asterisk strings that assistive devices struggle to read.
- Keep masking consistent across screens and similar use cases.
- Consider hiding partial data on lock screens, public dashboards, kiosks, or screens visible from a distance.
- Provide clear self-service editing flows for account owners, reducing the need for users to share secrets with support agents.

### 10.1. Accessibility

Screen readers must grasp both content and meaning. For instance, `Phone number ending in 5678` is usually easier to understand than a row of dots or `****5678`. However, never put the full version in `aria-label` when the user only has partial-view permission.

Check grouped-digit pronunciation, contrast, keyboard behavior, "Hide" button state, and zoom behavior. Users must recognize it as a **masked value**, not missing information.

## 11. Integrating into Privacy by Design and the Data Lifecycle

Partial display should be specified during requirements analysis rather than patched onto the UI after a leak is found.

| Stage | Practical question |
|---|---|
| **Purpose specification** | Why does this feature need to show viewers partial info? Could a status alone suffice? |
| **Collection** | Is storing raw data needed, or only verification results, value bands, or tokens? |
| **Storage** | What suitable mechanism protects raw values? Who has read or decryption permission? |
| **API and UI design** | Where is masked data produced? Does the client ever receive full values without permission? |
| **Sharing** | Which fields do partners, support teams, and analytics vendors receive, and under what limits? |
| **Transparent notice** | Do policies and UI reasonably explain personal info usage and sharing purposes? |
| **Data subject rights** | Can authorized individuals view, update, or request handling of data per regulations without masking blocking valid workflows? |
| **Retention and deletion** | Do raw data, tokens, copies, logs, screenshots, and exports share aligned retention policies? |
| **Privacy impact assessment** | Are there high-risk scenarios like bulk support, name lookups, public platform display, or vulnerable groups? |

Display masking **does not remove personal data protection obligations**. The system still needs clear processing purposes, retention policies, authorization, and the ability to handle valid data subject requests.

## 12. Real-World Scenario: Customer List for Support

**Fictional context:** Call-center agents need to look up profiles to confirm which contact method a customer registered. The legacy page shows full names, emails, and full phone numbers for all search results.

### 12.1. Problems

- One query returns dozens of profiles, exposing data of people **unrelated to the current request**.
- Ticket screenshots can copy emails and phone numbers across multiple systems.
- Agents may mistake displayed data for verification credentials.
- If only CSS masks strings, the list API still carries raw information.

### 12.2. Recommended Design

1. Bounded search with role-appropriate access controls.
2. Results include only permitted case/profile IDs, policy-compliant display names, shortened contact methods, and statuses.
3. Example: `Customer H. — Phone ending in 5678 — Email verified`.
4. After selecting the right profile and verifying per support procedure, only the needed function may call the detail API, still returning only needed fields.
5. Never use the last 4 digits as standalone verification; log detail views without logging full values.
6. Support dashboards and export files follow separate policies on visible fields and authorized users.

**Expected outcome:** Agents perform identification and support tasks while substantially reducing the number of profiles and amount of personal data exposed per work session.

### 12.3. Sample Acceptance Criteria

| Case | Expected outcome |
|---|---|
| Agent views list | Receives only masked data over network/API/DOM; no raw values in payload. |
| Search results without permission | Returns no records or fields exceeding permission scope. |
| Short or malformed data | Never exposed in full by a naive last-4-character masking function. |
| Agent clicks "Show full" lacking permission | Server rejects; returns no raw data. |
| Authorized agent opens details | Returns only needed fields, time-bounded, and access-logged. |
| Clicking copy, exporting CSV/PDF, or opening tooltip | Never exposes fields outside that feature's view permissions. |
| Error logs, analytics, and automated tickets | Never inadvertently store full emails or phone numbers. |
| Screen reader | Reads the masked message, never the raw string. |
| User switches session/account | Never reuses detailed data from a prior session. |

## 13. Practical Exercises

### Exercise 1: Choosing Display Levels

A delivery app has three screens:

- **A.** Logged-in customer's order history page.
- **B.** Order list for warehouse staff who only pack boxes.
- **C.** Delivery status push notification displayed on a lock screen.

For **recipient phone number, shipping address, and verification status**, determine which screen needs which field and propose minimal displays. Consider permissions, purpose, and shoulder-surfing risk.

**Self-check hint:** A may need to view/edit address per permissions; B needs only fields required for fulfillment; C typically needs only an order status label. Final granularity depends on actual workflows and impact assessment.

### Exercise 2: Finding Masking Flaws

Review the illustrative code:

~~~tsx
function CustomerRow({ customer }: { customer: { phone: string } }) {
  return (
    <span data-phone={customer.phone}>
      {"••••" + customer.phone.slice(-4)}
    </span>
  );
}
~~~

**Question:** Identify at least three risks.

**Reference answer:**

1. Full `customer.phone` was likely sent to the client.
2. The `data-phone` attribute places the original value into the DOM even though only masked characters appear visually.
3. If data is too short, `slice(-4)` can expose the entire value.
4. No authentication/authorization check or viewer policy appears in the snippet.
5. Original data could also enter client state, analytics tools, or debug captures if uncontrolled.

**Fix direction:** Check permissions server-side, return a DTO containing masked `phoneDisplay`; render only the permitted string and separate full-view APIs by permission.

### Exercise 3: Assessing Risk from Data Fragments

A public dashboard shows the last 4 phone digits, age group, residential area, and registration date. Explain why masking the phone number does not necessarily prevent re-identification; propose at least three risk-reducing changes (e.g., drop last digits, bucket dates into months, broaden geographic areas, show controlled statistics only).

## 14. Pre-Production Checklist

- [ ] Specify display purpose and authorized viewers for each data category.
- [ ] Maintain a minimal display policy by role, task, and context.
- [ ] Full values are absent from list responses when viewers hold only partial-view permissions.
- [ ] Missing, short, malformed, Unicode, and varied international formats are handled.
- [ ] Full view requires server-side permissions; additional verification when risk warrants.
- [ ] Remaining visible characters are never used as sole proof of authentication.
- [ ] No raw data leaks via DOM, accessibility labels, tooltips, clipboard, logs, analytics, caches, or notifications.
- [ ] Reviewed PDF/CSV exports, prints, screenshots, search queries, and data exports.
- [ ] Tested whether combining multiple data fragments can deduce identity or sensitive attributes.
- [ ] Appropriate access logs, retention limits, deletion mechanisms, and re-evaluation plans upon feature changes exist.

## 15. Summary

Partial data display reduces UI exposure **when the retained data truly matches the viewer's purpose and permissions**. Masking policies must be enforced **before data reaches recipients lacking full-view rights**, not solely through presentation effects. Secure design must also account for accompanying fields, fragment-combining risks, APIs, and detail-view flows; combining them with encryption, authorization, data minimization, processing transparency, retention limits, and fulfilling data subject rights across the entire lifecycle.

### Reference Materials

- **GDPR (EU) 2016/679**, Article 5 (principles relating to processing), Article 25 (data protection by design and by default), Article 32 (security of processing). https://eur-lex.europa.eu/eli/reg/2016/679/oj
- **NIST SP 800-122 — Guide to Protecting the Confidentiality of Personally Identifiable Information (PII):** managing risks when processing and disclosing PII. https://doi.org/10.6028/NIST.SP.800-122
- **OWASP Cheat Sheet Series — Logging Cheat Sheet:** guidance on limiting sensitive data in logs and managing logged data. https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html

This is educational material on technical design. Mandatory display restrictions for payment, insurance, healthcare sectors, and specific personal data obligations must be checked against regulations applicable at implementation time.
