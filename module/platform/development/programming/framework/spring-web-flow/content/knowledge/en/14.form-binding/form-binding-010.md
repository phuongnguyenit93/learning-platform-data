# Choosing a Dedicated Form Model Instead of Binding All Entity Properties Directly

## 1. Why Should You Not Bind an Entity Directly to a Form?

In a Spring Web Flow application, a form is the interface between the browser and the flow. Users submit data via HTTP requests; Spring Web Flow binds that data onto the `view-state` model so transitions and actions can continue processing. If the chosen model is a database-persisted entity, submitted payloads can affect far more properties than the screen actually displays.

For example, a profile edit screen only lets users change their display name, email, and phone number. Yet the `User` entity may also hold `id`, `role`, `enabled`, `ownerId`, `createdAt`, verification flags, and business associations. Binding the request directly to the entity allows a crafted request to inject extra fields absent from the UI. This class of bugs is commonly known as *overposting* or *mass assignment*: the application accepts and assigns more properties than the use case allows.

The solution is a **dedicated form model** (also called a form DTO or command object) containing only the inputs required by that use case. The flow binds the request onto the form model; the business layer verifies permissions, validates data, and explicitly applies permitted fields onto the entity.

This lesson belongs to the **Form Binding** chapter of the `SPRING_WEB_FLOW` module. When modeling multi-step journeys with states, events, transitions, and subflows, dedicated form models make binding and validation explicit, reduce accidental data corruption, and make individual flow steps much easier to test.

## 2. Distinguishing Entities, Form Models, and View Models

Three object types serve distinct roles:

| Object type | Responsibility | Example |
| --- | --- | --- |
| Entity/domain object | Represents long-lived data and business rules | `User`, `Booking`, `Order` |
| Form model/command DTO | Carries input data for one specific operation | `EditProfileForm`, `CreateBookingForm` |
| View model | Prepares data for rendering, possibly aggregated or read-only | `ProfileSummaryView` |

Never pick an entity merely because it already has getters and setters. A form typically represents a single user action, whereas an entity carries a broader lifecycle, relationships, and attributes.

For example, an "edit contact information" use case may accept only:

- Display name.
- Email address.
- Phone number.

It should not accept role, activation status, admin privileges, owner ID, or account creation date. Those properties belong to other workflows or system logic.

A well-designed form model has three traits:

1. Contains only fields needed for the current use case.
2. Uses data types and validation constraints suited to user input.
3. Never exposes internal entity structure or unnecessary persistence relationships.

## 3. Designing a Form Model Around the Use Case

### 3.1. Declare Only Permitted Input Properties

Profile edit form example:

~~~java
public class EditProfileForm {

    @NotBlank
    @Size(max = 80)
    private String displayName;

    @NotBlank
    @Email
    @Size(max = 254)
    private String email;

    @Size(max = 30)
    private String phone;

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public String getPhone() {
        return phone;
    }

    public void setPhone(String phone) {
        this.phone = phone;
    }
}
~~~

Annotations in this example illustrate Bean Validation constraints. Depending on your Spring and Bean Validation generation, the annotation package may be `javax.validation` or `jakarta.validation`. Use the package matching your project's versions.

The form has no `id`, `role`, `enabled`, or `ownerId` properties. Thus, requests sending extra parameters for those attributes have nowhere valid to write on the form model. This is the first line of defense, though you should still restrict binding in flow configuration and check permissions in services.

### 3.2. Create Separate Forms per Operation

Do not create one giant shared DTO for every operation just because multiple forms share a few fields.

Example:

| Use case | Appropriate form model |
| --- | --- |
| User edits their own contact info | `EditProfileForm` |
| Administrator updates account status | `AdminUpdateAccountForm` |
| User registers a new account | `RegistrationForm` |
| User changes password | `ChangePasswordForm` |
| Search profiles | `ProfileSearchForm` |

An admin form may include an account-status field if the use case and authorization allow it; a regular user's form must not. Separating models keeps functional boundaries clear and prevents accidentally widening write privileges when reusing a form across screens.

### 3.3. Do Not Use Form Models to Carry All Business State

A form model should carry only the operation's inputs. Values such as logged-in user, roles, ownership, server-calculated prices, payment status, or approval outcomes must come from trusted server-side sources.

If a form needs to display a read-only value, place it in a view model or display model. There is no need to make it a property bindable back from requests.

## 4. Restricting Bindable Properties in Spring Web Flow

A form model already narrows the property set, yet the flow should also declare bindable properties explicitly. In Spring Web Flow, a `view-state` can specify its `model` and allowed bindings via `<binder>`.

Illustrative profile edit flow:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow">

    <on-start>
        <evaluate
            expression="profileService.loadCurrentUserProfileForm()"
            result="flowScope.profileForm"/>
    </on-start>

    <view-state id="editProfile"
                view="profile/edit"
                model="profileForm">
        <binder>
            <binding property="displayName"/>
            <binding property="email"/>
            <binding property="phone"/>
        </binder>

        <transition on="save" to="profileUpdated">
            <evaluate
                expression="profileValidator.validate(profileForm, messageContext)"/>
            <evaluate
                expression="profileService.updateCurrentUserProfile(profileForm)"/>
        </transition>
    </view-state>

    <end-state id="profileUpdated"/>
</flow>
~~~

This configuration is illustrative: bean names, views, validator registration, and validation-error behavior must match your application's real setup. Key points:

- `model="profileForm"` identifies the object used as the `view-state` model.
- `binder` lists the properties the form is allowed to bind.
- The flow keeps the form model in `flowScope` so data remains available for subsequent steps in the same execution.
- The validator checks the form before the service updates business data.

Declaring bindings explicitly creates an allowlist. If a new property is later added to the form class, it does not automatically become bindable until added to `<binder>`. This forces form contract changes to be reviewed intentionally.

If a form exists in only one `view-state`, a narrower scope may suit depending on flow structure. If data spans multiple `view-state`s or subflows, pick the right scope and data-passing mechanism; do not default every form to `conversationScope`.

## 5. Validation on Form Models vs. Business Rules

Validation should happen across multiple layers because each layer addresses a different class of problems.

### 5.1. Structural and Format Checks

Bean Validation fits per-field constraints:

- Mandatory fields cannot be empty.
- Emails must match valid syntax.
- Strings cannot exceed max length.
- Quantities or dates fall within valid ranges.

For instance, `@NotBlank`, `@Email`, and `@Size` express the input contract directly on the form model.

### 5.2. Cross-Field and Contextual Checks

Some rules compare multiple properties or look up existing data:

- End date must follow start date.
- New email is not already claimed by another account.
- Promo code is still valid at submission time.
- Delivery address lies within a serviceable region.

These rules can live in a dedicated validator or business service depending on their nature. Validators can add messages to `MessageContext` so the `view-state` renders feedback to the user. Keep the user on the form step when data is invalid rather than advancing to confirmation.

### 5.3. Checking Invariants and Permissions in Services/Domains

Form validation does not replace business validation. Services must still verify current state, action permissions, business limits, and conditions that could change between rendering the form and resubmission.

For instance, an email might be available when the page loads yet be registered by someone else before the user clicks Save. The service must re-check inside the update transaction. Likewise, omitting a `role` field from the form does not replace authorization: services must still ensure only authorized use cases change roles.

## 6. Mapping Form Models to Entities Explicitly

Once the form is valid, the service should load the entity from storage using a trusted identity or key, verify permissions, and apply only the fields allowed by the use case.

Example:

~~~java
@Service
public class ProfileService {

    private final UserRepository userRepository;
    private final CurrentUserProvider currentUserProvider;

    public ProfileService(
            UserRepository userRepository,
            CurrentUserProvider currentUserProvider) {
        this.userRepository = userRepository;
        this.currentUserProvider = currentUserProvider;
    }

    @Transactional
    public void updateCurrentUserProfile(EditProfileForm form) {
        String userId = currentUserProvider.requireUserId();

        User user = userRepository.findById(userId)
            .orElseThrow(UserNotFoundException::new);

        user.updateContactDetails(
            form.getDisplayName(),
            form.getEmail(),
            form.getPhone()
        );

        userRepository.save(user);
    }
}
~~~

This example shows the service taking the user ID from the server-side authentication context, loading the current entity, and invoking a business method with only the three allowed fields. It never takes `userId` or `role` from the request and copies them onto the entity.

If a use case allows someone to edit another user's resource, the service must receive the resource identifier from an appropriate flow source and run explicit authorization checks before mutating state. An ID inside a hidden input, form model, or flow scope never proves by itself that the caller has permission.

Avoid broad mapping shortcuts such as:

~~~java
BeanUtils.copyProperties(form, user);
~~~

or binding the entire request to an entity and trying to blacklist a few dangerous fields afterward. Those patterns easily turn newly added form/entity fields into writable targets by accident. Assigning allowed fields one by one makes the update contract clear and reviewable.

## 7. Sensitive Data, Hidden Fields, and Entity Relationships

### 7.1. Hidden Inputs Remain Client-Submitted Data

HTML hidden inputs are not trusted data. Users can alter requests with browser tools or craft raw requests. Never use hidden inputs to determine permissions, roles, final prices, approval status, or resource ownership.

If an ID must be passed for navigation, the server still must load the corresponding object and verify permissions before using it. For sensitive data, store minimal references in flow state and re-fetch from trusted sources when needed.

### 7.2. Never Bind Broad Collections and Persistence Associations Directly

Entities may hold collections of related objects, such as roles, addresses, invoices, or order lines. Binding these collections directly expands the update surface: requests could add, remove, or alter relationships beyond the form's intent.

If a use case needs to edit a sub-list, create a specific child form with restricted fields and bounded elements/properties. The service must verify each element belongs to an aggregate or resource the user may edit. Never accept an entire nested entity from the browser and attach it to a persistence context.

### 7.3. Keep Secrets Out of Form Models

Current passwords, access tokens, integration keys, and sensitive payment details need specialized flows. If a form needs a new password, use a dedicated password-change form instead of adding password fields to a general profile edit form. Never write secret values to logs or validation messages.

## 8. Choosing the Form Model Lifecycle in a Flow

A form model should live long enough to serve the current and related steps, and no longer than necessary.

| Scenario | Typical suitable structure |
| --- | --- |
| Single-screen form ending on submit | Model bound to the view-state or a suitably short scope |
| Form edited, reviewed, and confirmed across states | Store needed form/command in `flowScope` |
| Parent flow and subflow share a slice of data | Pass explicit input/output mappings; use `conversationScope` only when true sharing is required |
| Saved data needed after the flow finishes | Load/persist via services and repositories |
| Display-only data | View model or render attributes; no reverse binding needed |

Do not store a massive entity graph in flow state when only a few form fields are needed. A lean form DTO shrinks execution state, avoids serialization headaches, and clarifies what is actually updated.

When a flow spans multiple requests, review flow execution repository behavior and session lifetimes per app configuration. When a flow expires, never restore sensitive state solely from browser-resubmitted payloads; re-check permissions and reload required server data.

## 9. Common Bugs When Binding Entities Directly

| Symptom | Cause | Fix |
| --- | --- | --- |
| Regular users can submit an extra `role` field | Entity has setter and binder accepts out-of-scope field | Use form DTO without `role` and binder allowlist |
| `ownerId` altered via request | Trusting client-supplied ID | Pull identity from security context or check ownership in service |
| One form edits unrelated properties | Reusing entity or overly broad DTO | Create use-case-specific forms |
| Form changes mutate entity associations | Binding collections/associations directly | Use narrow child forms and explicit mapping |
| UI validation passes yet save behaves wrongly | Client-only checks or validator misses business rules | Re-validate server-side in service transaction |
| Newly added entity field unexpectedly binds | Default binding too broad or bulk property copying | Use allowlists and explicit per-field assignment |
| User edits hidden input to switch resources | Treating hidden fields as trusted | Reload resource server-side and authorize before action |

## 10. Testing Form Models and Update Boundaries

A strong test suite proves the form accepts valid input, rejects invalid input, and blocks requests from mutating out-of-scope properties.

### 10.1. Binding Tests

- Submit allowed fields and verify they bind to the form model.
- Include `role`, `enabled`, `ownerId`, or undeclared properties and verify they do not alter business data.
- Submit malformed values, overly long strings, or missing required fields and confirm errors return to the right view.
- Verify the binder lists only expected properties.

### 10.2. Validation Tests

- Test each per-field constraint.
- Test cross-field rules and rules depending on current data.
- Submit an invalid form and confirm the flow remains on the screen for correction.
- Verify business errors arising between render and submit are still caught by the service.

### 10.3. Service and Authorization Tests

- Confirm the service updates only properties allowed by the use case.
- Confirm the user ID comes from the authentication context or ownership is verified.
- Confirm User A cannot use an ID or hidden input to modify User B's resource.
- Confirm non-form fields like role, account status, and creation date stay untouched.
- Confirm transactions do not persist partial changes when a business rule fails.

### 10.4. Flow Integration Tests

Launch the flow, render views, and submit `save` events with valid and invalid payloads. Inspect target states, messages, scoped data, and persistence outcomes. With concurrent flow executions, confirm one execution's form model never leaks into another.

## 11. Workflow for Designing a Safe Form

When adding a new form to Spring Web Flow, follow this sequence:

1. **Describe the use case.** What action is the user taking, and which data actually needs updating?
2. **Create a dedicated form model.** Declare only input fields required for that operation.
3. **Define a binding allowlist.** Explicitly list allowed properties in the `view-state`'s binder.
4. **Configure validation.** Check formats, cross-field constraints, and business rules.
5. **Determine identity and resource sources.** Never take permissions or ownership from untrusted form fields.
6. **Map explicitly.** Load the entity in a service, verify authorization, and update only permitted fields.
7. **Test overposting.** Send extra out-of-form parameters to prove they cannot mutate the entity.
8. **Test flow lifecycle.** Confirm the form model lives in the right scope and behaves properly on completion or expiration.

In the user profile example, the flow accepts `EditProfileForm` with display name, email, and phone; the binder permits only those three fields; the validator checks input; the service gets the current user from the authentication context and updates exactly those three business attributes. The `User` entity keeps ownership, roles, and account status under business-layer control.

## 12. Self-Check

- Why avoid binding an entity directly to a form? Because entities typically hold many properties and relationships outside the use case; requests can inject extra fields not shown in the UI.
- What should a form model contain? Only the input fields needed for the current operation.
- What does a binder allowlist do? Restricts which model properties may receive input from the form.
- Does a form DTO replace authorization? No. Services must still verify identity, permissions, and ownership.
- Are hidden inputs trustworthy? No. Those values still come from the client.
- After validation passes, should you copy all form properties onto the entity? No. Map only fields permitted by the use case.
- How should data spanning multiple states be managed? Pick the right scope—usually `flowScope`—and avoid storing full entities when a small form model suffices.
- Should updated orders or profiles live only in flow state? No. Durable business data must be saved through repositories or data services.

Using a dedicated form model keeps the contract between browser and flow small, clear, and controllable. Combining binder allowlists, server-side validation, authorization, and explicit entity mapping reduces overposting risk while keeping Spring Web Flow journeys testable and maintainable.
