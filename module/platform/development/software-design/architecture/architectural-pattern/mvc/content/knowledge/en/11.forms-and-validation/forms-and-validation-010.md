# Multi-Step Forms and Data Lifetime

## 1. When Are Multi-Step Forms Needed?

A multi-step form (or wizard) splits a long data-entry workflow into smaller sequential screens. Users complete one part, advance to the next step, may go back to edit, and finally confirm to submit all data.

For example, a service registration workflow may include:

1. Entering personal information.
2. Choosing a service plan and options.
3. Reviewing information and confirming.

In web MVC, each step usually maps to a `GET` request to display the step and a `POST` request to receive data. Because HTTP does not retain business state across requests, the application must decide where entered data lives, for how long, and who is allowed to continue the workflow.

These are two tightly coupled concerns: designing the step flow and managing data lifetime. Simply navigating from page to page without an appropriate state-storage strategy causes data to be lost when a request ends or when the user returns later.

## 2. Overall Flow of a Wizard

A three-step registration workflow can proceed as follows:

~~~mermaid
flowchart TD
    A[GET /registrations/new] --> B[Display step 1]
    B --> C[POST step 1 data]
    C --> D{Binding and validation}
    D -->|Invalid| B
    D -->|Valid| E[Save step 1 state]
    E --> F[Redirect to step 2]
    F --> G[GET /registrations/step-2]
    G --> H[Display step 2]
    H --> I[POST step 2 data]
    I --> J{Validation and business rules}
    J -->|Invalid| H
    J -->|Valid| K[Save draft]
    K --> L[GET confirmation page]
    L --> M[User confirms]
    M --> N[POST completion]
    N --> O[Final checks and persist business record]
    O --> P[Clear wizard state]
    P --> Q[Redirect to completion page]
~~~

Real workflows may have more steps, support going back, skip a step conditionally, or pause to resume later. Regardless of complexity, the server must clearly track the current step, which steps are permitted next, and which data has been validated.

## 3. Modeling the Workflow as a State Machine

Do not treat a wizard merely as a collection of URLs. It is a stateful process with permitted transitions. For example:

| State | Valid Transition | Condition |
|---|---|---|
| `STEP_1` | `STEP_2` | Personal information is valid |
| `STEP_2` | `REVIEW` | Plan selection is valid |
| `REVIEW` | `COMPLETED` | User confirms and final checks succeed |
| Any open step | `EXPIRED` | Workflow lifetime exceeded |
| Any open step | `CANCELLED` | User cancels workflow |

A state machine allows the server to reject out-of-order requests. For instance, a user cannot send a direct `POST` for step 3 without completing steps 1 and 2. Hiding the step 3 link in the UI is not a security control; the server must verify state on every incoming request.

State should be represented by an explicit enum or code, such as `currentStep` or `status`. If the workflow branches, transition conditions belong in a Service or workflow coordinator rather than scattered across templates.

~~~java
public enum RegistrationStep {
    STEP_1,
    STEP_2,
    REVIEW,
    COMPLETED,
    EXPIRED,
    CANCELLED
}
~~~

State is managed by the server. Never let clients send `currentStep=COMPLETED` or `status=APPROVED` to control progression rights.

## 4. Where Does Data Live and for How Long?

No single state storage option fits every wizard. Choose based on how long users need to finish, cross-device resumption needs, sensitivity, and operational requirements.

| Storage Location | Typical Lifetime | Best Suited For | Main Limitation |
|---|---|---|---|
| Request model | Single request only | Data used to render one page | Lost once response finishes |
| Flash attributes | Next request after redirect | Short-lived success or error messages | Unsuitable for storing full workflow progress |
| HTTP session | While the session remains active | Short, single-session wizards | Hard to resume on another device; can conflict across tabs |
| Database draft | Defined by business lifetime | Long workflows needing resume after logout or across devices | Requires access control, expiration, and cleanup |
| Client storage | Per browser or app policy | Non-sensitive UI preferences | User controls the data; untrusted for protecting business logic |

The request model cannot retain data across two requests. Flash attributes are suited for carrying notices across redirects, not acting as a wizard store. Sessions and database drafts are the two standard options for multi-step data.

Never store passwords, payment card details, or unnecessary sensitive data in sessions or long-lived drafts. Minimize retained data, enforce clear lifetimes, and apply appropriate safeguards.

## 5. Storing Short-Lived Wizards in HTTP Session

For short workflows that users normally complete in one session without cross-device resumption, the form object can live in the session. Spring MVC supports `@SessionAttributes` to retain a model attribute across requests handled by the same Controller.

The example below illustrates a two-step registration wizard. Form fields bind into `RegistrationWizardForm`; `currentStep` is changed by the server and excluded from bindable fields.

~~~java
public interface StepOne {}
public interface StepTwo {}

public class RegistrationWizardForm {
    @NotBlank(groups = StepOne.class)
    private String fullName;

    @Email(groups = StepOne.class)
    @NotBlank(groups = StepOne.class)
    private String email;

    @NotBlank(groups = StepTwo.class)
    private String plan;

    private int currentStep = 1;

    public String getFullName() { return fullName; }
    public void setFullName(String value) { fullName = value; }
    public String getEmail() { return email; }
    public void setEmail(String value) { email = value; }
    public String getPlan() { return plan; }
    public void setPlan(String value) { plan = value; }
    public int getCurrentStep() { return currentStep; }
    public void setCurrentStep(int value) { currentStep = value; }

    public RegistrationCommand toCommand() {
        return new RegistrationCommand(fullName, email, plan);
    }
}
~~~

This example uses validation groups to validate the fields belonging to each step. `RegistrationCommand` is the use case's input data, defined separately in the application layer. In real projects, separate Form DTOs per step can be used if data structures or rules differ significantly.

### Controller Managing Session State

~~~java
@Controller
@RequestMapping("/registrations")
@SessionAttributes("wizard")
public class RegistrationWizardController {
    private final RegistrationService registrationService;

    public RegistrationWizardController(
            RegistrationService registrationService) {
        this.registrationService = registrationService;
    }

    @ModelAttribute("wizard")
    public RegistrationWizardForm newWizard() {
        return new RegistrationWizardForm();
    }

    @InitBinder("wizard")
    public void configureWizardBinder(WebDataBinder binder) {
        binder.setAllowedFields("fullName", "email", "plan");
    }

    @GetMapping("/new")
    public String start(Model model) {
        model.addAttribute("wizard", new RegistrationWizardForm());
        return "registrations/step-one";
    }

    @PostMapping("/step-one")
    public String submitStepOne(
            @Validated(StepOne.class)
            @ModelAttribute("wizard") RegistrationWizardForm form,
            BindingResult errors) {
        if (errors.hasErrors()) {
            return "registrations/step-one";
        }

        form.setCurrentStep(2);
        return "redirect:/registrations/step-two";
    }

    @GetMapping("/step-two")
    public String showStepTwo(
            @ModelAttribute("wizard") RegistrationWizardForm form) {
        if (form.getCurrentStep() != 2) {
            return "redirect:/registrations/new";
        }
        return "registrations/step-two";
    }

    @PostMapping("/step-two")
    public String finish(
            @Validated(StepTwo.class)
            @ModelAttribute("wizard") RegistrationWizardForm form,
            BindingResult errors,
            SessionStatus sessionStatus) {
        if (form.getCurrentStep() != 2) {
            return "redirect:/registrations/new";
        }
        if (errors.hasErrors()) {
            return "registrations/step-two";
        }

        registrationService.register(form.toCommand());
        sessionStatus.setComplete();
        return "redirect:/registrations/complete";
    }
}
~~~

This is a conceptual example; Spring imports, Bean Validation annotations, `Model`, `WebDataBinder`, `BindingResult`, `SessionStatus`, and domain types must be declared in the project. `@SessionAttributes("wizard")` preserves the `wizard` attribute across Controller requests. `@InitBinder` limits which fields clients may update; `currentStep` is not bound from requests.

`SessionStatus.setComplete()` marks the end of the Controller-managed session attributes lifecycle. Call it after the use case completes or when the user cancels the workflow. Do not confuse this with invalidating the user's entire HTTP session.

On validation errors, the Controller returns the current step's template so `BindingResult` and entered values remain in the request. On success, redirecting issues a new request while the session keeps the data for the next step.

### Limitations of Session Wizards

`@SessionAttributes` suits a simple single flow, yet a single session attribute can conflict if the user opens multiple wizards simultaneously across tabs. Starting a new workflow can overwrite an earlier workflow's data. If parallel flows are needed, assign a distinct `flowId` per wizard and store state under that key in the session or database.

Sessions can also expire while the user is filling out the form. When a subsequent request lacks wizard state, the application must detect that the flow is uninitialized or expired and guide the user back to the start with a clear message.

## 6. Storing Drafts in the Database

When a workflow spans hours or days, requires resuming after logout, or spans multiple devices, a database draft is usually better than a session.

A draft can have a structure like:

~~~text
RegistrationDraft
  id
  ownerUserId
  status
  currentStep
  fullName
  email
  selectedPlan
  createdAt
  updatedAt
  expiresAt
  version
~~~

`ownerUserId` identifies the owner; `status` and `currentStep` are server-managed; `expiresAt` sets the expiration timestamp; `version` supports detecting concurrent updates. Avoid stuffing every field into an unstructured JSON blob when key queryable fields can be modeled explicitly.

### Draft Usage Flow

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant C as Controller
    participant S as RegistrationService
    participant R as DraftRepository
    participant DB as Database
    B->>C: POST /registrations/{draftId}/step-1
    C->>S: saveStepOne(userId, draftId, form)
    S->>R: Load draft by ID
    R->>DB: SELECT draft
    DB-->>R: Draft and version
    R-->>S: Draft
    S->>S: Verify owner, status, expiration
    S->>S: Validate step 1 data
    S->>R: Update draft and version
    R->>DB: UPDATE draft
    DB-->>R: Saved
    R-->>S: Updated draft
    S-->>C: Step 1 result
    C-->>B: Redirect to step 2
~~~

On each step submission, the Service loads the draft, verifies ownership, checks status and expiration, validates data, and saves the update in a short transaction. Never hold a database transaction open across the entire time the user fills out forms; idle delays hold connections and locks unnecessarily.

### Example Service Contract

~~~java
public interface RegistrationDraftService {
    DraftView start(UserId owner);

    DraftView saveStepOne(
            UserId owner, DraftId draftId, StepOneForm form);

    DraftView saveStepTwo(
            UserId owner, DraftId draftId, StepTwoForm form);

    RegistrationResult complete(UserId owner, DraftId draftId);

    void cancel(UserId owner, DraftId draftId);
}
~~~

The Service receives `owner` from the authenticated security context rather than trusting an owner value sent by the client. The repository should query by both `draftId` and `ownerUserId`, or the Service must check ownership before every operation. An unguessable ID does not replace authorization checks.

At the final step, the Service loads the draft, verifies all steps are complete, re-runs critical business rules, and creates the official domain object within one transaction. Only after persisting successfully does it transition the draft to `COMPLETED` or remove temporary data per retention policy.

## 7. Choosing Between Session and Database Draft

| Criterion | Session | Database Draft |
|---|---|---|
| Workflow duration | Short, within one session | Long, potentially across sessions |
| Resume after logout | Typically no | Yes, after re-authentication |
| Cross-device usage | Inconvenient | Yes |
| Parallel wizards | Requires separate flow/key management | Natural with distinct draft IDs |
| Data volume | Should remain small | Can manage larger datasets per policy |
| Multi-server operations | Requires sticky sessions or shared session store | Centralized storage with transactions |
| Expiration | Session timeout or dedicated expiry | Governed by `expiresAt` and cleanup job |
| Auditability | Limited unless logged separately | Can record intentional change history |

Choose sessions for short, lightweight wizards. Choose database drafts when users need to save progress, resume over long periods, or run multiple flows concurrently. A hybrid is also possible: the session holds the flow ID while draft data resides in the database.

Do not store an entire wizard inside cookies. Cookies travel with every request, face strict size limits, can be tampered with if unprotected, and risk leaking data. Cookies suit a session identifier or a short protected reference token instead.

## 8. Lifetimes and Expiration Handling

Every wizard needs an expiration policy defined from business requirements. For example, a service registration may expire after 24 hours of inactivity; a payment workflow may have a shorter window. Do not pick lifetimes purely from technical defaults without considering data sensitivity and risk.

Distinguish three concepts:

- **Session timeout:** inactivity period before the server invalidates the session.
- **Draft expiration:** point in time when a draft is no longer allowed to continue per business rules.
- **Retention period:** how long data is kept after completion or cancellation for auditing, support, or legal compliance.

These three lifetimes may differ. An active session does not guarantee the draft is still valid; an unexpired draft does not imply the user is still logged in.

### Server-Side Expiration Checks

Before reading or updating a draft, the Service compares the current time against `expiresAt` and `status`. If expired, prevent advancing further. For HTML, render a "Workflow Expired" page guiding the user to restart; for APIs, return an appropriate status such as `410 Gone` if the temporary resource expired per contract.

Never rely on browser clocks or JavaScript to decide whether a draft is still valid. Clients can alter system clocks or bypass checks; the server is authoritative.

### Cleaning Up Expired Drafts

Database drafts need a cleanup mechanism, such as a scheduled job finding drafts past `expiresAt` and deleting them or marking them `EXPIRED`. Soft deletion followed by physical deletion can be used if auditing is needed. Index `expiresAt` and batch cleanup to avoid massive transactions.

Cleanup must respect retention policies. Never keep personal data indefinitely merely because it began as a draft. If audit records must outlive deleted form contents, store only minimal necessary fields.

## 9. Going Back and Re-Validating Data

Wizards typically let users go back to edit earlier steps. When they do, determine whether later steps' data remains valid.

For instance, a user selects a service plan in step 2, then returns to step 1 and changes their country of residence. If available plans depend on country, the prior selection may no longer be valid. When an earlier step's input changes, the Service must re-evaluate and clear or prompt re-selection of dependent fields.

Do not merely swap URLs or step numbers while leaving all values untouched. Dependency rules across steps must be modeled explicitly.

The review page should show all data to be submitted and allow returning to the corresponding step. When the user clicks confirm, the server reloads the latest draft and verifies version, status, ownership, expiration, and all business rules before completion.

Step-by-step validation gives early feedback. Still, the final step must re-verify critical conditions because earlier data may have gone stale, related resources may have changed, or another request may have modified the draft.

## 10. Concurrency, Multiple Tabs, and Request Retries

Users can open the same wizard in two tabs, click multiple times, or resend requests on slow connections. Applications must plan for these situations.

**Multiple tabs:** assign a separate `flowId` or `draftId` to each workflow. Do not rely on a single session attribute if parallel wizards are possible.

**Concurrent updates:** use optimistic locking with `version` or `updatedAt`. When a request sends a stale version, the server detects the draft changed and asks the user to reload or handles the conflict rather than silently overwriting newer edits.

**Resubmitting the final step:** the completion operation must be idempotent. Store an idempotency key or place a unique constraint on creating the business record from a draft so repeated requests cannot create duplicate registrations, orders, or transactions.

**Out-of-order steps:** the Service must verify current state before saving a step. Disallow submitting step 3 while the draft is still at `STEP_1`, even if a client crafts the request manually.

## 11. Securing Wizard Data

Multi-step forms retain data longer than a single request, expanding the risk surface.

- **Authenticate every request:** a session or draft ID alone does not prove the user is still signed in.
- **Verify ownership:** every read, edit, resume, cancel, or completion action must check that the current user owns the draft.
- **Prevent CSRF:** state-changing requests need CSRF protection when using cookie/session authentication.
- **Allowlist bindable fields:** bind only the current step's fields; status, owner, ID, version, and expiration are server-managed.
- **Never trust hidden fields:** client-sent `draftId`, `currentStep`, `ownerId`, or price values must all be verified.
- **Minimize data:** keep only information necessary for the workflow; encrypt or protect sensitive data as required.
- **Avoid logging sensitive data:** log correlation IDs and workflow events instead of full form payloads.

For drafts resumable after logout, require re-authentication when the user returns. If using email resume links, tokens must have high entropy, short lifetimes, explicit single-purpose scoping, and secure hashed storage where appropriate.

## 12. Cancelling and Completing the Workflow

Users need a way to cancel a wizard. Upon cancellation, the server verifies ownership, transitions status to `CANCELLED` or deletes temporary data per policy, and cleans up session state if applicable.

On completion, the Service executes these steps inside a short transaction:

1. Load the draft and lock or check its version appropriately.
2. Verify owner, status, expiration, and final step readiness.
3. Re-validate all data and business rules.
4. Create the official business record.
5. Mark the draft completed or schedule deletion per retention policy.
6. Record the idempotency result so repeated requests do not create new transactions.

Never hold a transaction open while the user reads the review page and decides. Transactions should wrap only the final atomic persistence step.

## 13. Testing Multi-Step Forms

Testing should cover state transitions, preserved data, and lifetimes:

| Scenario | Expected Outcome |
|---|---|
| Starting wizard | Creates initial state at step 1 and renders corresponding form |
| Valid step 1 | Saves data and transitions to step 2 |
| Invalid step 1 | Preserves values and shows errors; does not advance step |
| Direct access to step 2 before finishing step 1 | Rejects or redirects back to valid step |
| Returning to step 1 | Displays saved data; resets dependent selections if needed |
| Final step succeeds | Creates business record once and closes/clears wizard state |
| Expired session | Refuses to proceed with partial state; guides user to restart |
| Expired draft | Rejects updates and marks/displays expiration |
| Another user accesses `draftId` | Rejects per access-control policy |
| Two tabs update the same draft | Detects stale version or handles conflict intentionally |
| Resubmitting completion request | Does not create duplicate business records |
| Cancelling wizard | Temporary data closed or deleted per policy |

Unit tests for the Service verify state transitions and business rules. Controller tests verify routing, binding, views, and redirects. Integration tests verify sessions, persistence, transactions, optimistic locking, CSRF, and expired-draft cleanup.

## 14. Common Mistakes

- **Keeping the entire wizard in the request model:** data vanishes after the response.
- **Using flash attributes as a progress store:** flash only suits short-lived data across redirects.
- **Storing wizards in sessions indefinitely:** bloats memory/storage and retains personal data too long.
- **Using one session attribute for parallel wizards:** tabs overwrite each other's data.
- **Trusting `currentStep` or `ownerId` from the client:** users can tamper with requests to skip steps or access others' drafts.
- **Creating invalid domain Entities after each step:** pollutes domain state with incomplete records; use a separate draft/form model.
- **Holding transactions across multiple screens:** holds locks and database connections while users think.
- **Validating only per step:** underlying data and related conditions can change before completion; run final checks.
- **Lacking expiration and cleanup:** abandoned drafts accumulate forever.
- **Lacking duplicate-submission protection:** the final action can create duplicate records.
- **Skipping authorization checks per request:** an unguessable draft ID does not replace authorization.

## 15. Conclusion

A multi-step form is a stateful workflow with transitions and data lifetimes. For short wizards, the session can retain the Form DTO across requests; for long processes or cross-device resumption, a database draft is usually better. Either way, the server must control current step, ownership, validation, expiration, and completion.

When designing a wizard in MVC, model the state machine first, choose storage based on how long users need, plan for back navigation and multiple tabs, and enforce expiration, cleanup, security, and idempotency. Official domain entities should only be created once all data is validated and the workflow is confirmed.
