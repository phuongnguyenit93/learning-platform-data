# UI Masking

## 1. Why Does the UI Need Data Masking?

A customer support screen might only need to display a name and the last four digits of a phone number so an agent can identify the right profile. If the API returns the full phone number and the UI merely replaces characters with asterisks, the original data can still appear in network responses, application state, debugging tools, or error logs. That is why **UI masking must be designed from the data path, not merely from how text is drawn on screen**.

**Masking (data masking on display)** is a technique that replaces or hides part of a real value depending on the usage context. For example, phone number `0912 345 678` is presented as `•••• 5678`. The goal is to reduce the chance that people without a need to know see, capture, or accidentally disclose personal data.

In the **SECURITY_DATA_PROTECTION_PRIVACY** module, masking supports privacy protection across the entire data lifecycle: purpose specification, collection and sharing minimization, access control, transparent notice, retention limits, and handling data subject requests. It is a measure under **Privacy by Design** that must be coordinated with authentication, authorization, encryption, log controls, and retention policies.

### Learning Outcomes

After this lesson, learners will be able to:

- Distinguish masking from encryption, hiding UI elements, and deleting data.
- Select appropriate masking levels for each data field, role, and usage purpose.
- Design APIs that return only display-necessary data; grant full viewing rights via a separate request when genuinely needed.
- Address common leak points such as DOM, APIs, notifications, clipboard, logs, screenshots, and accessibility.
- Establish testing criteria for both privacy and user experience.

## 2. Understanding the Protection Scope Correctly

| Measure | Primary effect | Limitations to remember |
| --- | --- | --- |
| **Display masking** | Reduces the amount of information the viewer sees, e.g., •••• 5678 | The original value still exists wherever storage and processing are permitted; masking alone does not ensure server-side data security |
| **Encryption** | Protects data confidentiality at rest or in transit with appropriate keys | After decryption, the application can still display or log sensitive data |
| **Authorization** | Decides who can view which field, under what conditions | Authorized users can still accidentally expose data if the UI displays everything in full by default |
| **Redaction** | Removes information from a published document or dataset | Must ensure the export contains no text layers, metadata, or recoverable underlying content |
| **Hiding with CSS, dots in password fields** | Reduces direct over-the-shoulder observation | Data may still reside in the DOM, browser memory, or API responses |
| **True anonymization** | Makes data no longer linkable to an individual per appropriate context and methods | A string with a few masked characters can still identify a person, so it is not anonymous by default |

**Core rule:** masking is only a layer to reduce exposure. Never use masked UI state to replace server-side authorization checks. Also never equate a masked value with harmless data: the last four digits, email domain, location, or a combination of fields can still identify someone.

## 3. Deciding Which Fields to Mask and How Much

Before choosing a display pattern, answer four questions: **Who** is using it? **To perform what task**? What **minimum level of information** suffices for the operation? **When** may the full value be displayed and how should that be logged?

| Field / context | Suggested display | When is full view needed? | Considerations |
| --- | --- | --- | --- |
| Phone number in customer list | •••• 5678 | Assigned agent verifying contact in a valid request | Avoid returning full numbers for the entire list |
| Email in list | n•••@example.com, or hide domain too if unnecessary | Sending mail, verifying address per procedure | Domain and initial characters can still reveal identity; do not use one pattern for every case |
| Account number, payment card | Last four digits only if business requires | Specialized workflow, very restricted permission | Never display card security codes; comply with applicable payment system requirements |
| Personal identifier / ID document | Masked code or "Verified" status | Authorized task with valid basis | If only verification status is needed, do not show partial numbers |
| Date of birth | Birth year or age group if sufficient for purpose | Controlled identity verification | Combining date of birth with other data can lead to identification |
| Address | District/city or shortened delivery info | Delivery, assisting with specific address handling | Prevent detailed addresses from appearing in shared screens or notifications |
| Health records, particularly sensitive data | High-level status or hidden | Only in specialized workflows with explicit permission | Never expose a few characters by default and assume it is safe |

Strings in the table are **design examples**, not mandatory standards for every data type. Masking levels must be decided from purpose assessment, re-identification risk, and applicable regulations. Never retain a fixed number of characters merely so the UI "looks nice"; if the business does not need the last four digits, hide all of them.

A display policy can be described by conditions:

1. Does the user have permission to view the **record**?
2. Does the user need to know the **existence or status** of this field?
3. If recognition is needed, is displaying only a **masked value** sufficient?
4. If full viewing is required, are there a **valid purpose, field-level permission, time limit, and audit trail**?

For instance, a call-center agent might see the last digits of a phone number to distinguish two profiles with the same name. An agent assigned to a specific support ticket might be granted full-view capability during that work session. A system administrator does not inherently need permission to view customer data simply because they manage infrastructure.

## 4. Designing UI Interactions

### 4.1. Default to Minimal Display

In list views, search tables, quick exports, admin panels, and notification boxes, prefer masked values or high-level statuses. For highly sensitive data, prefer "On file," "Verified," or displaying nothing if that suffices for the task.

Never place real values in hidden HTML attributes, off-screen elements, tooltips, accessibility labels, `data-*` attributes, or CSS-obscured content. An element displaying `•••• 5678` whose attribute holds the real number is still a data leak.

### 4.2. "Reveal" Must Be a Controlled Action

If viewing full data is genuinely required:

- The **Show full number** button appears or is enabled only when the server confirms the role has permission to request it. Showing the button does not replace API permission checks.
- When clicked, the application sends a separate request to the server; the server checks permissions, record scope, usage purpose, and business conditions at that moment.
- Once approved, the value can be shown briefly, e.g., 15 seconds per policy; provide a **Hide now** button and auto-hide when navigating away or when the session ends.
- Log the access event with the minimum needed: who, when, which subject, action, and purpose code. **Never log the original value** in the audit log.
- Denial handling must be clear and never inadvertently return real data in error messages.

Auto-hiding after a few seconds only reduces the risk of someone else seeing it later. It cannot retract screenshots, copied data, browser extensions, or previously accessed data. Therefore, full-reveal features should exist only when there is a real business need.

### 4.3. Consistency, Transparency, and Accessibility

Users need to distinguish "no data," "no permission," and "data is masked," without receiving information beyond their privileges. Use clear labels like **Phone number (masked)** rather than a confusing string of asterisks alone.

For screen reader users, labels should announce "Phone number masked, ending in five six seven eight" if reading the last four digits is necessary. Never put the full real number into `aria-label` to "make reading easier." Show/Hide buttons must use keyboard-operable `button` elements with appropriate status announcements, avoiding abrupt changes that disorient users.

Notices explaining data processing should help data subjects understand what data is used, for what purpose, with whom it is shared, retention periods, and how to exercise their rights under applicable policies. UI masking is a safeguard supporting those principles, not a substitute for a privacy notice.

## 5. Recommended Architecture: Mask at the API, Reveal on Demand

~~~mermaid
flowchart TD
    A[User opens list] --> B[API checks record view permission]
    B --> C[Returns masked field or minimal status]
    C --> D[UI displays masked form by default]
    D --> E{Full view requested?}
    E -->|No| F[Keep masked data]
    E -->|Yes| G[Separate endpoint re-checks permission and purpose]
    G -->|Denied| H[Display unauthorized message]
    G -->|Allowed| I[Write audit event without original value]
    I --> J[Return needed data with no-store]
    J --> K[UI displays temporarily then auto-hides]
~~~

**List API data contract** could look like:

~~~json
{
  "id": "customer-42",
  "displayName": "Nguyen A",
  "maskedPhone": "•••• 5678",
  "canRequestPhoneReveal": true
}
~~~

Do not include `phone`, `rawPhone`, or `profileFull` fields in the response just for the UI to mask locally. The `canRequestPhoneReveal` flag is a UI hint, not proof of authorization: the reveal endpoint **always** re-checks permissions.

The full-view endpoint should be separated from the list endpoint. For example, a `POST` request to `/api/customers/:id/reveal-phone` carrying the business purpose code in the body. The server must enforce authentication, record- and field-level authorization, rate limiting, CSRF protection when using session cookies, `Cache-Control: no-store`, and safe logging. Do not pass purpose codes or sensitive data in URLs if they might be captured by access logs and monitoring systems.

### 5.1. Server-Side TypeScript Example

The snippet illustrates responsibility boundaries; `customerRepository`, `policy`, and `auditLog` are services to be implemented correspondingly in a real system.

~~~ts
type Customer = { id: string; phone: string; displayName: string };
type Actor = { id: string };

function maskPhone(rawPhone: string): string {
  const digits = rawPhone.replace(/\D/g, "");
  if (digits.length <= 4) return "••••";
  return "•••• " + digits.slice(-4);
}

async function getCustomerPreview(actor: Actor, id: string) {
  const customer: Customer | null = await customerRepository.findById(id);
  if (!customer || !(await policy.canReadCustomer(actor, customer))) {
    throw new NotFoundError();
  }

  return {
    id: customer.id,
    displayName: customer.displayName,
    maskedPhone: maskPhone(customer.phone),
    canRequestPhoneReveal: await policy.canRequestPhoneReveal(actor, customer)
  };
}

async function revealCustomerPhone(
  actor: Actor,
  id: string,
  purposeCode: string
) {
  const customer: Customer | null = await customerRepository.findById(id);
  if (!customer) throw new NotFoundError();
  if (
    !purposeCode ||
    !(await policy.canRevealPhone(actor, customer, purposeCode))
  ) {
    throw new ForbiddenError();
  }

  await auditLog.write({
    action: "customer.phone.reveal",
    actorId: actor.id,
    subjectId: customer.id,
    purposeCode
    // Do not log the real phone number.
  });

  // Controller returns response with Cache-Control: no-store,
  // returning real data only after all checks succeed.
  return { phone: customer.phone };
}
~~~

A few important design details:

- The `maskPhone` function uses a fixed format and last four digits for illustration. For overly short numbers, it masks everything; real rules must account for international data, extension numbers, invalid cases, and collision risks.
- Permission to view a record and permission to reveal a **field** are two distinct decisions. Server-side API checks are the final source of truth.
- Every other data output path such as GraphQL, CSV exports, PDF printing, push notifications, reports, and caches must comply with the same minimization policy.
- For recently revoked permissions or expired sessions, new reveal requests must be blocked; already open screens should also handle re-hiding upon appropriate signals.

### 5.2. React Example: Temporary Reveal

On the UI side, the component below starts from `maskedPhone` returned by the server; it fetches the full number only when the user explicitly clicks Show. The example uses a 15-second display timeout and stores nothing in `localStorage` or `sessionStorage`.

~~~tsx
import { useEffect, useRef, useState } from "react";

type Props = {
  customerId: string;
  maskedPhone: string;
  canRequestPhoneReveal: boolean;
  purposeCode: string;
};

export function PhoneDisplay(props: Props) {
  const [revealed, setRevealed] = useState<{
    customerId: string;
    phone: string;
  } | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const request = useRef<AbortController | null>(null);
  const visiblePhone =
    props.canRequestPhoneReveal && revealed?.customerId === props.customerId
      ? revealed.phone
      : null;

  function hide() {
    request.current?.abort();
    if (timer.current) clearTimeout(timer.current);
    timer.current = null;
    setRevealed(null);
    setLoading(false);
  }

  useEffect(() => {
    setRevealed(null);
    setError("");
    return () => {
      request.current?.abort();
      if (timer.current) clearTimeout(timer.current);
    };
  }, [props.customerId]);

  async function show() {
    request.current?.abort();
    const controller = new AbortController();
    request.current = controller;
    setError("");
    setLoading(true);

    try {
      const response = await fetch(
        "/api/customers/" + encodeURIComponent(props.customerId) + "/reveal-phone",
        {
          method: "POST",
          credentials: "include",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ purposeCode: props.purposeCode }),
          cache: "no-store",
          signal: controller.signal
        }
      );
      if (!response.ok) throw new Error("Unable to view data");
      const body: { phone: string } = await response.json();
      if (controller.signal.aborted) return;
      setRevealed({ customerId: props.customerId, phone: body.phone });
      if (timer.current) clearTimeout(timer.current);
      timer.current = setTimeout(() => setRevealed(null), 15000);
    } catch {
      if (!controller.signal.aborted) setError("Unable to view phone number.");
    } finally {
      if (!controller.signal.aborted) setLoading(false);
    }
  }

  return (
    <div>
      <span aria-live="polite">
        Phone number: {visiblePhone ?? props.maskedPhone}
      </span>
      {visiblePhone !== null ? (
        <button type="button" onClick={hide}>Hide now</button>
      ) : (
        <button
          type="button"
          onClick={show}
          disabled={!props.canRequestPhoneReveal || loading}
        >
          {loading ? "Checking…" : "Show full number"}
        </button>
      )}
      {error && <p role="alert">{error}</p>}
    </div>
  );
}
~~~

**Implementation notes:** real applications must integrate CSRF protection compatible with the system's authentication, test switching records/changing users/session expiration while a request is in flight, and prevent the component from retaining full data longer than policy allows. When Show is denied, the UI should not leak account or role details beyond permitted levels.

## 6. Commonly Overlooked Leak Surfaces

| Surface | Failure scenario | Design control |
| --- | --- | --- |
| API / Network | List returns full number then React masks with asterisks | Server returns masked values only; separate request for full data |
| DOM, HTML attributes, state | Real data sits in hidden inputs, data attributes, global stores | Never send real data to browser before needed; limit lifetime in state |
| Logs, analytics, error trackers | Recording request/response, state variables, form values, or reveal events | Filter sensitive fields; log field codes and purpose codes instead of values |
| Notifications, email, push | Sending full phone number/address to lock-screen devices | Minimal notifications, never copy sensitive data verbatim |
| Clipboard, exports, printing | Copy/Export buttons grab raw values despite screen masking | Export masked values by default; require separate permission for full exports |
| Cache, history, local storage | Full responses stored in browser cache, service worker, or storage | Set `no-store`, control intermediate caches, never store long-lived secrets in the browser |
| Screenshots and screen sharing | Real info appears during meetings or presentations | Mask by default, auto-hide, screen-sharing modes when suitable, safe handling guidance |
| Search and filters | Results or autocomplete expose fields the user lacks permission to see | Enforce permissions before lookup and returning results; avoid character-by-character hints |
| Mobile / responsive UI | Column hidden on desktop but exposed in mobile modal/tooltip | Test the same policy across all breakpoints, states, and devices |

**Never treat masking as a defense against someone who controls the endpoint device.** If a viewer has permission to access the full value, they can write it down or photograph it. A realistic goal is reducing unnecessary access opportunities, reducing accidental exposure, and supporting traceability for controlled data views.

## 7. Designing Privacy by Design Across the Entire Lifecycle

Masking is a decision at the **use and presentation** step, yet its effectiveness depends on decisions made before and after that step.

1. **Define purpose before collection.** Do not collect full date of birth if only age verification is needed; do not collect ID numbers merely to display a "verified" status.
2. **Minimize queries and APIs.** Return masked fields or necessary statuses. Avoid pre-fetching entire profiles just because the UI might have a Reveal button.
3. **Protect storage and transmission.** Apply encryption, access controls, key management, and appropriate data policies. On-screen masking does not protect data in the database.
4. **Control sharing.** Clearly specify which roles, service providers, integrations, and exports may receive which data level. Copies for testing/reporting require appropriate masking, synthetic generation, or redaction rules.
5. **Limit retention and handle requests.** When retention ends or a valid rights request arrives, handle source systems, copies, exports, and related workflows per policy; replacing digits with asterisks in the UI does not mean data has been deleted.
6. **Conduct privacy impact assessments for high risk.** Examine re-identification potential from unmasked fields, how many users can use Reveal, data paths through third-party services, and consequences if screenshots or exports leak.

A solid design should document display decisions: field name, purpose, authorized viewers, masking pattern, full-reveal conditions, display duration, export channels, logging policy, retention limits, and the owner approving changes.

## 8. Practical Scenario

**Context:** a customer support page displays 50 search results. Each row includes name, email, phone, and ticket status. Agents only need to identify the right customer before opening a support ticket.

**Initial design:**

- Search endpoint returns both full email and full phone number for all 50 profiles.
- React partially masks strings, but full data remains in the Network tab and store.
- When exporting CSV, the system exports every raw field.
- Every page open writes a log containing the full response for easy debugging.

**Improved design:**

1. List endpoint returns only necessary business identifiers, masked email/phone, and ticket status; queries must respect record-view permissions.
2. Show full number button is available only to the agent assigned to the relevant ticket; a dedicated API verifies permissions and purpose at request time.
3. Full displayed data auto-hides and never enters analytics, storage, or logs. Error messages never print raw data.
4. CSV exports use masked values by default; full export jobs require separate permissions, clear scope, and auditing.
5. Re-check masking patterns: if an email at a small company could pinpoint an individual, reduce exposed characters or mask completely.

**Self-reflection question:** if two customers share the same last four phone digits `5678`, does the UI still provide enough information to distinguish them without revealing both full numbers? Non-sensitive case IDs, request creation timestamps, or processing statuses can be added instead of exposing more personal data.

## 9. Pre-Release Testing Checklist

| Test category | Pass condition |
| --- | --- |
| Default | Users with list-only permissions never receive full values in JSON, HTML, DOM, initial state, or exports |
| Authorization | Calling the full-reveal endpoint directly without permission or for the wrong object is rejected by the server, even when modifying `id` and `purposeCode` |
| Purpose | Reveal requests without a valid purpose are denied; required business conditions are verified server-side |
| Timing | After hiding, switching profiles, session expiration, or timeout, the UI no longer displays revealed values |
| Logs | HTTP logs, analytics, error trackers, audit logs, console, and monitoring systems do not log raw data |
| Side channels | CSV, PDF, printing, notifications, tooltips, mobile, and accessibility follow the same display policy |
| Formatting | Empty strings, overly short values, separators, international numbers, Unicode characters, and malformed data do not leak extra info |
| Re-identification | Test whether combining exposed parts with other columns can deduce identity |
| Transparency | Labels and guidance help users understand a field is masked and why a full-reveal action is needed |

An essential test is using a list-only account, opening Developer Tools, inspecting Network responses, and trying to invoke the full-reveal endpoint directly. If real data already sits in the list response, characters looking masked on screen are insufficient to conclude the design is secure.

## 10. Takeaways

- **Mask at the data source:** prefer APIs delivering masked values based on purpose and permissions; do not rely solely on CSS or string manipulation after real data reaches the browser.
- **Reveal deliberately:** separate request, server-side permission checks, short-lived display, and auditing free of sensitive values.
- **Masking does not equal encryption, anonymization, or deletion:** each measure addresses a different risk and must work together.
- **Account for the full lifecycle:** minimal collection, transparent use, controlled sharing, bounded retention, and handling data subject rights.
- **Evaluate both usability and risk:** masking too little leaks data, while masking too much pushes users to find workarounds; proper design lets users finish work with the least personal data possible.
