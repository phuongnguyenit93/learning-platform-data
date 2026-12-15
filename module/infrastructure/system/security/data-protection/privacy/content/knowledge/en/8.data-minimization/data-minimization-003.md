# Required and Optional Fields in Forms

> **Chapter:** Data Minimization  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY  
> **Focus:** Deciding which fields genuinely need to be collected, which should be optional or removed; presenting choices transparently and enforcing them consistently across UI, APIs, storage, and the personal data lifecycle.

An account registration form asks for full name, date of birth, gender, home address, phone number, and email. Yet the user only needs an account to read learning materials. Why are all those fields needed before they are granted access? If the interface marks every field with a red asterisk, users may be forced to provide data unneeded for the feature they are using.

**Data minimization** begins with the question: *To carry out the specified purpose, what information do we genuinely need, at what granularity, and at what moment?* Properly distinguishing **required** and **optional** fields is how this principle is enforced right at the point of collection. However, an asterisk on the UI does not prove a field is necessary; likewise, labeling something "optional" does not automatically make its collection privacy-compliant.

This lesson in the **SECURITY_DATA_PROTECTION_PRIVACY** module connects form design with clear purposes, reduced collection, transparent notice, Privacy by Design, sharing controls, retention, deletion, data subject rights, and privacy impact assessments.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **required**, **optional**, **conditionally required**, and **not collected** fields.
2. Explain why necessity must be evaluated by **purpose and user journey**, not by business habit or storage capacity.
3. Design UIs that clearly indicate required fields, do not coerce users into filling optional fields, and avoid misleading choices.
4. Implement consistent validation across both UI and server; control which fields are recorded, sent to vendors, stored in logs, and replicated.
5. Evaluate optional fields in relation to secondary purposes, consent, and individual rights without conflating these concepts.
6. Build a field–purpose–condition–retention matrix and use it in Privacy by Design reviews, product changes, and privacy impact assessments.

## 2. Four States of a Form Field

### 2.1. Required

A **required** field is one the user must provide to complete **a specific operation or service**, after clearly establishing the purpose and necessity justification, or to satisfy an applicable obligation within an appropriate workflow.

For example, when delivering physical goods to a customer-selected address, shipping address details are usually necessary to perform delivery. However, that does not mean **home address must be required at account creation**: a user may never place an order or may choose store pickup.

The fact that a business team **wants data for convenient analytics, marketing, or an unselected feature** is insufficient to turn that field into a required one.

### 2.2. Optional

An **optional** field is one the user can leave blank while still completing the primary purpose or current step. The data may improve the experience or serve an added need, but the organization must explain the purpose, control processing, and collect only when appropriate.

Example: "Delivery notes" may make delivery more convenient, yet customers can usually still place an order when leaving it blank. Without data in that field, the system must succeed using the default workflow rather than silently blocking at a later step.

**Optional does not mean unprotected.** If a user enters health info or private instructions into notes, that content still needs to be handled with appropriate purpose, security, retention limits, and rights.

### 2.3. Conditionally Required

A field may be required **only when the user chooses a specific branch** or when a clearly defined business condition occurs:

- Choosing **home delivery** requires a delivery address; choosing **store pickup** does not require a delivery address.
- Choosing **corporate invoicing** may require invoicing fields aligned with workflows and applicable regulations; do not force individual buyers to enter business data.
- Choosing **contact via phone** requires a phone number; choosing email may use email instead, depending on the case.

Do not display a field as "required" and only reveal after the user enters data that the feature did not need it. Conditions must be clearly described and checked identically on both UI and server.

### 2.4. Not Collected

An often overlooked state is **having no data field at all**. If there is no clear purpose, necessity cannot be proven, or a less intrusive alternative still achieves the goal, remove the field from the form and do not accept/store it via the API.

For example, an engineering newsletter sent only via email generally does not need a home address, ID number, or precise location. Leaving such a field as "optional" can still encourage collecting data with no real need.

### 2.5. Quick Comparison Table

| State | When to Use? | Can User Skip It? | How to Control |
|---|---|---|---|
| **Required** | Needed for a defined purpose/step or verified applicable obligation | No, when executing that corresponding step | Explain rationale, validate within proper scope, minimize data |
| **Optional** | Supplementary info with a valid purpose, unneeded to complete the primary step | Yes, without penalty or blocking the flow for leaving blank | Label "optional", govern data if user enters it |
| **Conditionally required** | Needed only when selecting a specific action/processing path | Yes, if condition is not triggered | Dynamic display; verify condition on server |
| **Not collected** | No proven suitable purpose/need | Field not displayed | Do not accept in API, do not store in events/logs |

## 3. "Required" Is a Purpose Decision, Not Just a UI Attribute

The HTML `required` attribute merely tells the browser that a control needs a value before submitting a form in one context. It **does not establish privacy appropriateness** and **does not guarantee the server rejects unnecessary data**.

To designate a field as required, answer:

1. **Exact purpose:** Which user-requested outcome does this data field serve?
2. **Necessity:** Without this field, is it genuinely impossible to fulfill the corresponding purpose?
3. **Alternatives:** Can we use lower granularity, omit it, collect later, use aggregated data, or use a different verification method?
4. **Timing:** Is the data needed right at the current step, or only when the user later uses a specific feature?
5. **Scope:** Is the field needed for all users, or only one group or scenario?
6. **Roles and obligations:** If citing a legal obligation or identification workflow, have the exact scope and applicable rules been verified?
7. **Lifecycle:** Who receives the data, how long is it kept, and by what mechanism will it be deleted?

### 3.1. "Needed for the Service" Differs from "Useful to the Business"

A business team might want to collect date of birth to send birthday gifts or for marketing segmentation. That may be a secondary purpose to evaluate, yet **do not turn date of birth into a condition for creating an account** when account functionality does not depend on date of birth.

A required field should not be justified by vague reasons like "just in case," "for complete data," "so the CRM isn't empty," or "a partner asked for it upfront." If a partner requires extra fields, identify the actual sharing purpose and obligation; a lower-data design may be negotiable.

### 3.2. Necessary by Step, Not Across the Whole App

A retail application has multiple steps:

- **Browsing products:** May require neither login nor user address.
- **Creating an account:** May require an appropriate login method, not necessarily a shipping address.
- **Placing a delivery order:** Requires appropriate delivery fields.
- **Placing a store pickup order:** May not require a delivery address.
- **Requesting a specialized invoice:** May trigger fields corresponding to the requested invoice type.

Evaluate necessity **at the step where the need arises**, rather than collecting everything in one "complete profile" right at registration.

### 3.3. Legal Obligations Do Not Mean Collecting Everything

Certain activities may genuinely require specific verification or information under valid regulations. When so, verify **the exact subject scope, triggering conditions, minimal data, notice method, retention period, and exceptions**.

Do not apply an industry-specific or single-country requirement across all services. Depending on the legal framework and processing type, data collection must still have an appropriate basis, purpose, and controls.

## 4. Data Field – Purpose – State Matrix

Illustrative example for a purchase workflow offering home delivery or store pickup:

| Field | Specific Purpose | Reference State | When to Ask | How to Reduce Collection |
|---|---|---|---|---|
| Order ID | Distinguish and manage transaction | System-generated | On order creation | Do not ask customer to enter |
| Recipient name | Deliver to the designated person | Required for home delivery if workflow needs it | When choosing home delivery | Do not require full legal name by default if unneeded |
| Delivery address | Deliver goods to chosen location | Conditionally required | After choosing home delivery | Do not collect at browsing or store pickup steps |
| Contact phone number | Contact to resolve delivery if genuinely needed | Depends on delivery model and alternative channels | When ordering delivery | Allow choosing appropriate contact channel if business permits |
| Receipt email | Send receipts / handle support per workflow | Depends on transaction conditions and rules | On order completion | Reuse existing channel if suitable; avoid duplicate collection |
| Delivery note | Add delivery instructions | Optional | During delivery step | Limit length; discourage entering sensitive data |
| Date of birth | Birthday promotions | Not collected at checkout for delivery purpose | Consider only in a separate flow with suitable purpose | Birth month may suffice instead of full date if adequate |
| Receive email offers | Choice to join marketing communications | Optional, separated from ordering if applicable | When user can actively choose | Do not pre-enable choice where valid opt-in is required |
| National ID number | Only with specific need and obligation | Not collected by default | Only in branches with genuine basis | Avoid storing ID copies when unneeded |

**Note:** This matrix illustrates **purpose-driven thinking**, not a universal list of mandatory fields for every store. Business needs, fulfillment models, payment channels, and local laws may produce different decisions.

### 4.1. Every Field Needs a Decision Owner

An operational matrix should also include columns for: business owner, controller/processor role, data subject group, storage location, recipients, retention period, deletion action, review date, and evidence proving necessity.

If no one knows why a field is collected, do not keep it merely because "the current form has had that field for a long time."

## 5. How to Design a Transparent Form Experience

### 5.1. Clearly State Which Fields Are Required

A clear interface should include:

- A legend at the top of the form, e.g., "Fields marked with * are required."
- Direct labels on every input, e.g., "Email *" and "Delivery note (optional)."
- Brief explanations where data is sensitive or non-obvious: "We use your phone number to contact you if there is a delivery issue."
- Specific error messages placed near the field and not relying solely on color.
- Form usability via keyboard and assistive technologies; labels, descriptions, and error states must have clear programmatic relationships.

Do not use placeholders as the **sole label**, as placeholder text disappears once the user begins typing and creates barriers for assistive technology users.

### 5.2. Optional Fields Must Truly Be Skippable

A field called optional must pass these scenarios:

1. User leaves the field blank and submits: the primary flow still succeeds if other necessary fields are valid.
2. API receives a request omitting the optional field's key: does not return a missing-field error.
3. Downstream services do not demand the optional data to complete the main operation.
4. User enters a value then clears it: the system does not silently restore or repopulate it unexpectedly from elsewhere.
5. User declines a secondary purpose: does not degrade the ability to complete the primary service if that purpose is genuinely independent and optional.

Bad example: UI labels "phone number (optional)," yet upon submission the API returns "phone is required." This is both a UX bug and obscures the data collection decision.

### 5.3. Display Only When Needed

**Progressive disclosure** means presenting only fields relevant to the current choice or step. For example, if the user picks "Store pickup," do not show the delivery address block; if they switch to "Home delivery," that block appears with an appropriate explanation.

**Progressive profiling** can help reduce premature data collection, yet it is not a trick to legitimize asking for every field later. Each incremental request must still tie to a purpose and necessity at that moment.

### 5.4. Default Toward Less Data

Decisions worth considering:

- Do not pre-check opt-in choices for optional processing purposes where applicable conditions require active user consent.
- Do not auto-populate data from profiles or third parties without a suitable purpose and mechanism.
- Do not force exact addresses when only a region is needed.
- Do not demand ID photo uploads when a less intrusive verification method still meets actual requirements.
- Do not display sensitive fields solely to serve a feature the user has not chosen.

**Minimal defaults** must be verified in code and automated collection systems, not solely on the UI.

## 6. "Optional" Does Not Equal "Consent"

An optional field and a mechanism for obtaining **consent** are two different concepts:

- **Optional field:** The user can skip providing an item without being blocked from the main step.
- **Consent:** A legal basis or processing condition in specific legal contexts, requiring elements such as full information, affirmative action, scope, demonstrability, and right to withdraw where applicable.
- **Secondary purpose:** An activity independent of the primary purpose, such as receiving promotional emails or personalized ads.

A "Delivery note (optional)" box is not a consent button allowing the note's content to be used for advertising. Conversely, a newsletter signup checkbox may relate to opting into a communications purpose, yet **checking the box** is insufficient to conclude all legal requirements are met if the notice, scope, and proof-recording workflow are inadequate.

### 6.1. Do Not Bundle Unrelated Purposes

Example to avoid: "To create an account, check to agree to receive offers, allow sharing behavior with partners, and receive service notices."

A better design separates:

1. Required information to create and protect the account.
2. Notice regarding processing necessary for the account.
3. Separate choices for secondary activities such as newsletter signups, if legal requirements or processing mechanisms call for it.

Whether an activity may rely on consent, another legal basis, or specific rules must be determined **by applicable law and the specific processing activity**. There is no universal rule that all optional data needs consent, or that required data never needs consent.

### 6.2. Right to Withdraw or Change Choices

Where processing relies on consent, withdrawal under applicable rules must take effect across all relevant systems. A newsletter preference should not be a UI-only flag while the email service and vendor continue acting on stale data.

The design must clarify where choices are stored, which purposes they govern, how synchronization works, recipient responsibilities, appropriate evidence, retention limits, and how exceptions are handled under regulations.

## 7. Transparency at the Point of Collection

Users need to understand **why a field is requested** and **what happens if an optional field is left blank**. For sensitive personal data or non-obvious purposes, contextual notice right beside the field helps prevent misunderstanding.

Examples:

| Vague Label | Clearer Context-Aware Phrasing |
|---|---|
| "Phone number *" | "Delivery contact phone * – used when the courier needs to reach you about this order" |
| "Location *" | "Area to find pickup points – you can enter manually instead of granting location permission" |
| "Date of birth" | "Birth month (optional) – used only to send birthday offers if you choose to join" |
| "Additional info" | "Note for courier (optional) – do not enter passwords or sensitive info" |

These are phrasing examples, not default legally sufficient copy. You must verify against actual processing, recipients, retention, collection sources, and notice contents required by applicable law. Specifically, "used only to..." must match actual system behavior; if data is used for other purposes, explain and assess separately.

## 8. HTML Example: Home Delivery and Optional Note

The example below illustrates labeling principles, branch-based required field constraints, and separating newsletter choice from placing an order. This code is a UI guidance snippet and does not include the full application, preference management, or assistive technology support.

~~~html
<form method="post" action="/checkout">
  <p>Fields marked with * are required.</p>

  <fieldset>
    <legend>Fulfillment method *</legend>
    <label>
      <input type="radio" name="fulfillment" value="pickup" checked>
      Store pickup
    </label>
    <label>
      <input type="radio" name="fulfillment" value="delivery">
      Home delivery
    </label>
  </fieldset>

  <!-- Only reveal and set required when "Home delivery" is selected.
       Also clear the input requirement and do not send address data
       when the home delivery branch is not selected. -->
  <div id="delivery-fields" hidden>
    <label for="recipient-name">Recipient name *</label>
    <input id="recipient-name" name="recipientName" autocomplete="name">

    <label for="delivery-address">Delivery address *</label>
    <textarea id="delivery-address" name="deliveryAddress"></textarea>

    <label for="delivery-note">Delivery note (optional)</label>
    <textarea id="delivery-note" name="deliveryNote"
              maxlength="300"></textarea>
  </div>

  <label>
    <input type="checkbox" name="newsletterOptIn" value="yes">
    I want to receive promotional newsletters via email.
  </label>
  <button type="submit">Confirm order</button>
</form>
~~~

Additional implementation points:

- UI logic must show/hide the right branch; update `required`, focus state, and descriptions; and ensure keyboard and assistive technology users can still operate it.
- When a user switches from home delivery to store pickup, the UI **must not automatically resend the previously entered address**. Clearly decide how temporary form state is handled.
- The API must **independently evaluate conditions** without blindly trusting browser-side `required` or `hidden` attributes.
- The newsletter checkbox is only an example of a separate choice; proper notice, legal basis, evidence mechanism, and enforcement are needed if this processing is used.

## 9. TypeScript Example: Server-Side Validation and Stripping Excess Data

Browsers can be modified; mobile apps or other clients can call APIs directly. Therefore, the server must ensure:

1. Required fields are present **only when the condition is triggered**.
2. Optional fields **may be omitted** without breaking business logic.
3. Unsupported or unnecessary fields **are not silently written** to the database.
4. Values have appropriate length/format; rejected inputs are not logged in full.
5. Appropriate authentication, authorization, size limits, anti-abuse, and error handling exist across other application layers.

### 9.1. Illustrative Parser

~~~ts
type Fulfillment = "pickup" | "delivery";

type CheckoutInput = {
  fulfillment: Fulfillment;
  recipientName?: string;
  deliveryAddress?: string;
  deliveryNote?: string;
  newsletterOptIn: boolean;
};

const allowedFields = new Set([
  "fulfillment",
  "recipientName",
  "deliveryAddress",
  "deliveryNote",
  "newsletterOptIn"
]);

function optionalText(value: unknown, maxLength: number):
  string | undefined | null {
  if (value === undefined || value === null || value === "") {
    return undefined; // Optional field does not need to be present.
  }
  if (typeof value !== "string") return null; // Wrong type.
  const normalized = value.trim();
  if (normalized.length > maxLength) return null;
  return normalized || undefined;
}

function parseCheckout(input: unknown): CheckoutInput | null {
  if (!input || typeof input !== "object" || Array.isArray(input)) {
    return null;
  }
  const raw = input as Record<string, unknown>;
  if (Object.keys(raw).some(key => !allowedFields.has(key))) {
    return null; // Do not accept fields outside the contract.
  }
  if (raw.fulfillment !== "pickup" &&
      raw.fulfillment !== "delivery") return null;

  const newsletterOptIn = raw.newsletterOptIn === true;
  if (raw.newsletterOptIn !== undefined &&
      typeof raw.newsletterOptIn !== "boolean") return null;

  if (raw.fulfillment === "pickup") {
    // Disallow delivery fields in the store pickup branch.
    if (raw.recipientName !== undefined ||
        raw.deliveryAddress !== undefined ||
        raw.deliveryNote !== undefined) return null;
    return { fulfillment: "pickup", newsletterOptIn };
  }

  const recipientName = optionalText(raw.recipientName, 120);
  const deliveryAddress = optionalText(raw.deliveryAddress, 500);
  const deliveryNote = optionalText(raw.deliveryNote, 300);

  if (!recipientName || !deliveryAddress || deliveryNote === null) {
    return null; // The first two fields are required only for home delivery.
  }
  return {
    fulfillment: "delivery",
    recipientName,
    deliveryAddress,
    ...(deliveryNote === undefined ? {} : { deliveryNote }),
    newsletterOptIn
  };
}
~~~

This is **illustrative logic**, not a complete endpoint. Production applications must limit total request size, validate real address formats and context, protect against forged requests, authenticate transactions, manage order states, and handle marketing choice info under appropriate legal bases. If a field may contain sensitive data or third-party info, clear rules for purpose, access, and retention are needed.

### 9.2. Do Not Let "Optional" Become Indefinite Data

Suppose a customer enters a note: "Leave at front door, I'm undergoing medical treatment and can't come downstairs." The note may contain health info provided unexpectedly. Being optional **does not grant free license to use that info for analytics, ads, or indefinite storage**.

Apply length limits, notices against entering unnecessary sensitive info, access restricted to relevant delivery personnel, deletion timelines aligned with delivery purpose, and restrictions on feeding raw contents into logs, dashboards, or analytics datasets.

### 9.3. Minimum Test Matrix

| Scenario | Expected Result |
|---|---|
| Store pickup, no delivery fields sent | Succeeds if other conditions are valid |
| Store pickup, address sneaked into request | Rejected or stripped per approved contract; not silently stored |
| Home delivery, missing address | Field-specific error; order not accepted |
| Home delivery, no note | Succeeds |
| Home delivery, note exceeds limit | Clear error and raw payload not logged |
| Newsletter not selected | Order still completes; newsletter purpose flow not triggered |
| Unknown field like birthDate sent | API does not automatically save fields outside allowlist |
| User switches delivery branch | UI and server agree on needed/unneeded data |

When testing, use synthetic data and inspect **actual requests**, stored data, analytics events, and partner outbound flows—not just the screen.

## 10. When an Optional Field Serves Another Purpose

A form can contain information for multiple purposes:

- **Booking a consultation:** Name and contact channel needed to confirm the appointment.
- **Request description:** User-provided details that can help the consultation, yet need not be filled exhaustively upfront.
- **Newsletter signup:** Communications activity with a separate purpose.
- **Preference survey:** May serve analytics/personalization, not a condition to book an appointment.

Before adding an optional field for a secondary purpose, define the purpose, processing basis, transparency info, applicable opt-in choice, recipients, retention period, and intrusiveness. **Allowing a field to be left blank solves only part of user control at entry time.**

### 10.1. Do Not Tie Secondary Purposes to Primary Service Conditions Without Basis

Bad example: "You must provide date of birth for promotions in order to register a learning account," when learning does not need date of birth and no other suitable reason exists.

A design worth considering is letting users create accounts with needed info, then having a clear section letting them **actively choose** to provide their birth month for a birthday program, if that processing has a basis and is appropriate. You can also omit asking if the program does not genuinely need it.

### 10.2. Optional Data Does Not Remove Recipient Control Obligations

If a note field is sent to a shipping carrier, the form must accurately reflect the purpose, and the organization must determine whether the partner **needs and is permitted to receive** that content. You may need to restrict notes to delivery-related instructions, exclude them from analytics, and set appropriate retention periods.

Do not equate "user entered it voluntarily" with "permitted to forward to all partners."

## 11. Data Lifecycle from Form to Deletion

Required/optional decisions only work in practice when the entire data flow enforces the same purpose and scope.

| Stage | Questions to Answer | Recommended Controls |
|---|---|---|
| **Design** | Why collect each field and when is it needed? | Field–purpose–condition table; necessity review |
| **Display** | Do users understand which fields are required and what can be skipped? | Clear labels, contextual explanations, sensible defaults |
| **Input** | Is automatic collection happening outside displayed fields? | Audit autocomplete, SDKs, telemetry, events, and browser behavior |
| **Transmission** | Which fields are in the request? | Allowlists, payload limits, TLS, authentication and authorization |
| **Ingestion** | Could the API accept excess fields or wrong-branch data? | Server-side validation by purpose/condition |
| **Usage** | Which teams use the field for what work? | Function-based access control, scoped queries |
| **Sharing** | Is optional data sent to parties needing only primary data? | Per-recipient contracts, field limits, sharing conditions |
| **Retention** | Does optional data need to be kept as long as the primary record? | Retention by data type/purpose with expiration dates |
| **Deletion** | Do copies exist in logs, caches, queues, backups, and partners? | Deletion mechanisms and coordination per rules, execution verification |
| **Change** | Is an old field still needed after the feature changes? | Periodic reviews, halt collection and process leftover data |

### 11.1. Collecting Less Reduces Risk at Every Subsequent Step

A field never collected in the first place needs no protection across data stores, partner sharing, backups, searches upon individual requests, or breach investigations. This is a major operational benefit of data minimization.

However, if the system previously collected that field, removing it from the UI **does not mean old copies vanished**. Analyze legacy data, retention limits, mandatory hold obligations, and sync sources that might reintroduce the field.

### 11.2. Data Subject Requests

Depending on applicable law, individuals may have rights to be informed, access, rectify, erase, restrict or object to processing, withdraw consent where applicable, and other rights. For form-collected data, operations teams must know:

- Where is the field stored and to which purpose is it tied?
- Who can update, delete, restrict use, or export data upon a valid request?
- Which recipients hold data sent from that field?
- Is there an obligation to retain part of the record while no longer needing the optional field for other purposes?
- Can logs, backups, and old events recreate the field after deletion?

Do not promise immediate deletion across all copies when unhandled exceptions or technical limits exist; describe scope and timelines realistically per legal obligations.

## 12. Privacy by Design and Impact Assessment for Form Changes

**Privacy by Design** requires considering privacy prior to design and when changing products. For forms, this means having a gate requiring every new field to answer: **what purpose, is it truly needed, can it be optional or collected later, who receives it, and how long is it kept?**

### 12.1. Approval Flow for a New Field

~~~mermaid
flowchart TD
    A[Propose adding form field] --> B[Define purpose and owner]
    B --> C{Specific and suitable purpose?}
    C -- No --> X[Do not collect]
    C -- Yes --> D{Can achieve purpose with less data?}
    D -- Yes --> E[Choose minimal data level or alternative]
    D -- No --> F[Verify necessity by step and subjects]
    E --> G[Decide required, optional, or conditional]
    F --> G
    G --> H[Assess transparency, legal basis, and rights]
    H --> I[Control UI, API, recipients, retention, and deletion]
    I --> J[Test live flow, review, and approve]
~~~

This illustrative flow does not replace legal procedures, specialist reviews, or mandatory criteria under applicable law.

### 12.2. Cases Warranting Deeper Assessment

A **Privacy Impact Assessment (PIA)** or **Data Protection Impact Assessment (DPIA)** in relevant legal contexts may need consideration when a new form collects:

- Health, detailed financial, biometric, or sensitive data categories.
- Information of children or vulnerable persons in high-risk workflows.
- Precise location, behavioral history, or fields leading to continuous tracking.
- Data to infer personal traits or support automated decisions with significant impact.
- New data linked across multiple sources or sent to multiple partners.

Assessments should examine purpose, necessity, less intrusive alternatives, data types, affected individuals, recipients, harm risks, controls, and residual risk. Legal triggers requiring a PIA/DPIA depend on the legal regime and specific activity; do not apply one automatic list to every scenario.

### 12.3. Sample YAML Structure for a Field Decision

~~~yaml
form_id: "checkout-fulfillment"
field_name: "deliveryAddress"
purpose: "Deliver order to customer's chosen location"
status: "conditionally_required"
condition: "fulfillment == delivery"
data_category: "Contact address information"
requested_at: "Fulfillment method selection step"
less_intrusive_alternative: "Do not ask if store pickup selected"
notice: "Explain purpose at delivery step"
recipients:
  - "Delivery carrier assigned per order"
retention: "Per approved retention schedule"
deletion: "Per order processing workflow and valid requests"
owner: "Order operations team"
review_when:
  - "Add fulfillment method"
  - "Change shipping provider"
  - "Add processing purpose"
~~~

This is an **educational template**, not a mandatory technical config or legal form. Every value must be checked against actual operations, recipient roles, and active policies.

## 13. Four Practical Scenarios

### Scenario A — Online Learning Account Registration

A training system requires email, password, full name, date of birth, address, and phone number at account creation. Basic functions are learning and progress tracking. The product team wants to keep all fields because "later we might sell in-person courses and send gifts."

**Analysis:**

1. Determine the login method and data necessary for account creation/authentication support.
2. Display name may have lower-data options such as an optional display name, depending on design.
3. Date of birth, address, and phone need separate purposes—do not make them mandatory solely for future plans.
4. If a course requires physical material delivery, ask for address only at the shipping step.
5. Inspect whether APIs, SDKs, logs, and CRM systems continue collecting fields removed from the form.

**Lesson:** Organizational convenience does not justify making all information mandatory at registration.

### Scenario B — Selecting Store Pickup

A customer chooses "Store pickup," yet the form still requires a home address because a single endpoint handles both methods. The engineering team suggests keeping the requirement for a "unified schema."

**Analysis:** Delivery address is needed only for home delivery; schemas can support conditional fields, and the server must branch business logic. If a contact channel is needed for pickup notifications, determine the minimal suitable contact method.

**Solution:** Design the address field to activate only for home delivery, validate server-side per choice, drop delivery fields from payloads on store pickup, update the schema, and test both branches.

**Lesson:** Coding convenience must not dictate mandatory personal data scope.

### Scenario C — Health Survey After Booking

A healthcare appointment app puts the question "What pre-existing conditions do you have?" into the booking form and marks it required. Operations explains that certain specialized services need this info, yet everyone must answer.

**Analysis:** This may be sensitive info with significant impact. Distinguish general booking steps from service-specific clinical intake; determine suitable bases and obligations, authorized accessors, and retention periods.

**Solution:** Remove the general requirement if unneeded; ask only in workflows genuinely requiring it per applicable purpose and conditions, with clear notice and suitable protections. Consider PIA/DPIA or specialist review if risk warrants.

**Lesson:** Sensitive data requires checking necessity for the right person, right time, and right purpose.

### Scenario D — Optional Field Still Sent to Advertising

A form has "Date of birth (optional)" to send greetings, yet when a customer enters it, an advertising SDK automatically receives date of birth along with email and device ID. The notice next to the field mentions only greetings.

**Analysis:** The field can be skipped, yet the sharing purpose and data sent to the SDK differ from what the user was told. The system may build ad profiles without full assessment.

**Solution:** Pause the improper flow, audit transmitted data and recipient processing purposes, reduce data, review notices/legal bases/sharing conditions, establish data contracts, and restrict SDKs. Review accumulated data per relevant obligations.

**Lesson:** UI optionality must be paired with **system-side purpose and recipient controls**.

## 14. Checklist for Design, Engineering, and Business

| Pre-Release Question | Required Evidence |
|---|---|
| Has a specific purpose been defined for each field? | Field–purpose–owner matrix |
| Is each required field truly needed for that step/user group? | Necessity rationale and alternatives |
| Should any fields be dropped completely or asked later? | Minimization decision and collection timing |
| Can optional fields genuinely be left blank? | UI, API, and downstream process tests |
| Do conditionally required branches share identical UI/server logic? | Test suite per method and branch-switching states |
| Are labels, errors, and instructions clear and accessible? | UX review, keyboard/assistive tech testing |
| Is collection transparent regarding purpose and legal basis? | Notice copy and appropriate assessment records |
| Are secondary purposes or marketing choices separated from the primary step? | Choice flows and opt-out/decline tests |
| Does the API strip/reject out-of-contract fields? | Tests for extra, missing, wrong-type, or wrong-condition requests |
| Do logs, SDKs, and analytics collect extra undisplayed info? | Live payload and config inspection |
| Is optional data sent to parties needing only primary data? | Per-recipient data contracts and access controls |
| Are appropriate retention limits and deletion flows in place per field type? | Retention schedule, copy/backup/vendor handling |
| Can individual rights be supported for collected fields? | Lookup, rectification, erasure, and verification workflows |
| Does the new field introduce risks requiring a PIA/DPIA? | Risk screening record and review decision |
| Are there an owner and review trigger when forms change? | Change management process and approver |

## 15. Common Misconceptions to Avoid

**"Marking an asterisk * is enough to make a field required."** Incorrect. The asterisk is just a UI cue; necessity must be grounded in actual purpose and conditions.

**"If it's optional, we can collect any data."** No. An optional field still requires a purpose, appropriate processing basis, and limits on use, sharing, and retention.

**"More data always means better UX."** Not necessarily. More fields can increase completion time, input errors, and privacy risk; weigh benefits against intrusiveness.

**"Just remove `required` from the UI."** Insufficient if the API still demands the field or the system keeps collecting data via SDKs, logs, and integrations.

**"A field required for one feature is required across the whole app."** Wrong. The condition may appear only in a specific branch or moment.

**"Every optional field means the user consented to all processing."** Wrong. Entering data and valid consent for processing purposes can be distinct legal matters.

**"Optional fields don't need deletion because the user entered them voluntarily."** Wrong. Lifecycle management and applicable rights must be handled for collected data.

**"Data not shown on the form is not collected."** Wrong. SDKs, cookies, telemetry, access logs, or metadata may collect info in the background; inspect live flows.

**"We'll use it for research later, so we need to collect it upfront."** Insufficient. Define a specific purpose, processing conditions, and scope; in many cases aggregated data suffices or you can wait until a real need arises.

## 16. Self-Check Questions

1. An e-book purchase form asks for a shipping address. Is that field necessary for a download-only product? Which branch should change?
2. A notes field is called optional, yet the API rejects requests omitting it. Which layers need fixing?
3. A user selects store pickup, yet the request still sends a previously entered address. Is this a UI issue, a minimization issue, or both?
4. Marketing wants to ask for date of birth during learning registration to send greetings. Distinguish primary purpose, secondary purpose, and design choices.
5. A "Gender (optional)" field was added to a form "to make reports look nicer." What must be asked before deciding to keep it?
6. When a user withdraws newsletter opt-in, yet data still flows to a marketing partner, which components must the team inspect?

**Analysis guidance:** For each field, follow the chain **purpose → necessity → subjects/conditions → timing → minimal fields → notice & choices → API & recipients → retention/deletion → evidence-backed testing**.

## Conclusion

Distinguishing **required** and **optional** fields in forms is a decision about personal data processing purposes, not merely a UI design detail. Required fields must have a necessity justification at the exact step and for the exact subjects; optional fields must genuinely be skippable; fields needed only for one branch must be conditionally constrained; and fields without an appropriate purpose should not be collected.

When the field–purpose matrix is enforced consistently across UI, APIs, logs, SDKs, recipients, retention, and deletion, the organization both lowers security and privacy risk and enables users to understand and control their data. This is how **Privacy by Design** is applied directly from the point of collection across the entire personal data lifecycle.
