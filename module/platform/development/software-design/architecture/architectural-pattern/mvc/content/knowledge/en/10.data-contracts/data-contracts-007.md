# Handling Missing Fields, Empty Values, and Default Values

In an MVC application, data crosses multiple boundaries: the browser sends a request, the Controller binds data into an input object, the application service executes business logic, the Model enforces rules, and the View displays the result. A data contract must clearly describe the meaning of each field when it is present, omitted, carries a null value, or contains an empty string.

These cases are not synonymous. For instance, when updating a display name, a user might omit the field because they do not want to change it; send null to clear an optional name; send an empty string to intentionally erase content; or omit the field and let the server apply a default value. If the Controller or Model collapses these cases into a single value, the application may accidentally delete data, overwrite user values, or apply wrong defaults.

This lesson belongs to the **MODEL_VIEW_CONTROLLER** module and focuses on data contracts in MVC web applications: how the Controller receives data, how the Model interprets update intent, how the View represents state, and how to test edge cases.

## 1. Four States to Distinguish

A data field typically has at least four states to consider:

| State | Common Meaning | JSON Example |
|---|---|---|
| **Absent / Omitted** | The field does not appear in the payload | `{}` |
| **Null** | The field is present, but its value is explicitly declared as absent | `{"nickname": null}` |
| **Empty** | A value is present, but contains no elements or characters | `{"nickname": ""}`, `{"tags": []}` |
| **Default** | A value applied by the system when the contract specifies no other value was received | Could be `"status": "DRAFT"` or assigned by the server |

A whitespace-only string, such as a string of three spaces, is distinct from an empty string. In many domains, whitespace-only strings are treated as invalid or normalized via trimming. However, do not automatically trim every field because whitespace can be meaningful in certain data.

Understand that a "default value" is not a special JSON representation. It is a rule of the contract or application. Default values can be applied in the client, Controller, DTO, application service, Model, or database. Where defaults are applied must be clearly defined so layers do not apply conflicting defaults.

### 1.1. Missing Is Not the Same as Null

Consider two payloads:

~~~json
{}
~~~

~~~json
{
  "nickname": null
}
~~~

The first payload says nothing about nickname. In a partial update command, this typically means keep the current value unchanged. The second payload explicitly shows nickname is present with a null value; the contract can define that as a request to clear the value if the field allows null.

If a Java DTO has only a String property and the deserializer sets both missing and null fields to null, the Controller cannot distinguish these two intents. To distinguish them, use a representation or binding mechanism that preserves field presence information.

### 1.2. Null Is Not the Same as an Empty String

~~~json
{
  "nickname": null
}
~~~

~~~json
{
  "nickname": ""
}
~~~

Null usually indicates no value. An empty string is a string value of length zero. A contract can specify that both mean clearing nickname, or treat null as clearing and an empty string as invalid. The decision must come from business semantics.

### 1.3. Default Values Are Not Necessarily Null or Empty

For example, when creating a task, if the user does not pick a status, the system may create the task in the DRAFT status. DRAFT is a default value with business meaning. Do not let each layer pick a different value—such as the View defaulting to OPEN while the Model defaults to DRAFT.

Default values should be published in the contract and applied at the authoritative location. For business rules, the Model or application service is usually the right place; purely UI defaults can be initialized in the View.

## 2. Why Does This Distinction Matter in MVC?

A request passes through layers, and each layer may interpret data differently:

~~~mermaid
flowchart TD
    A["View: form or client sends data"] --> B["HTTP request"]
    B --> C["Controller: bind and identify fields"]
    C --> D["Request DTO / Command"]
    D --> E["Application Service"]
    E --> F["Model: apply business rules and defaults"]
    F --> G["Persistence"]
    G --> H["Result"]
    H --> I["ViewModel / Response DTO"]
    I --> J["View: display result"]
~~~

If the Controller converts empty strings to null without an explicit rule, the Model will not know whether the user meant to clear or skip. If the DTO uses a primitive integer, a missing field may become 0 and mislead the Model into thinking the user sent 0. If the database defines a default yet the application sends an explicit null, the database may not apply the default as intended.

Properly distinguishing these states helps:

- Preserve existing data when the client does not request a change.
- Allow intentionally clearing an optional value.
- Avoid turning empty data into an unintended valid business value.
- Apply consistent defaults upon creation.
- Return clear validation errors for required fields.
- Maintain compatibility when adding new fields to an API.
- Prevent overwriting data when multiple clients use different contract versions.

## 3. Missing Fields in JSON and API Contracts

JSON allows a property to be omitted completely or appear with a null value. The meaning of both forms is defined by the API.

Task creation API example:

~~~json
{
  "title": "Prepare report"
}
~~~

The contract may specify:

- title is required.
- description can be omitted; when omitted, the system stores null or an empty string depending on the chosen data model.
- priority defaults to NORMAL if omitted.
- dueDate leaves no deadline if omitted.
- status is initialized to DRAFT by the system; clients may not send status on creation.

The contract should describe each field individually:

| Property | Required? | Nullable? | Empty Allowed? | When Omitted |
|---|---|---|---|---|
| title | Yes | No | No | Return error |
| description | No | Yes | Yes or normalized per convention | No description |
| priority | No | No | Not applicable | Default NORMAL |
| dueDate | No | Yes | Not applicable | No deadline set |
| status | Client forbidden | No | Not applicable | Server sets DRAFT |

This table is a design example, not a universal rule for every application. An API may choose differently, provided the behavior is clearly documented and consistent.

### 3.1. Rules for Creation Requests

In creation operations, an omitted field is usually handled in one of these ways:

- Apply a published default value.
- Store a no-value state if the field is optional.
- Return an error if the field is required.
- Auto-generate the value from the system, such as ID, creation time, or initial status.

Do not accept server-managed fields like ownerId, createdAt, role, or approval state from public payloads if clients lack permission to change them. Whether a field is missing or null must never be used to bypass permission checks.

### 3.2. Rules for Update Requests

In full resource updates such as PUT, the contract normally requires the client to send a complete representation of the resource per the endpoint convention. An omitted field may be treated as missing data or handled according to the API schema.

In partial updates such as PATCH, an omitted field typically means leave that field unchanged. However, the meanings of null and empty strings must be defined according to the chosen patch format.

Do not use one ambiguous DTO for creation, full replacement, and partial update. The three operations have distinct semantics and usually require separate input contracts.

## 4. PUT, PATCH, and the Meaning of Null

HTTP defines PUT and PATCH with different intents. PUT typically replaces the resource representation at the URI; PATCH applies a set of changes to a resource. Exact semantics still depend on the endpoint contract and payload format.

### 4.1. PUT: Full Representation per Contract

Suppose a PUT endpoint requires all editable data:

~~~http
PUT /api/tasks/42
Content-Type: application/json
~~~

~~~json
{
  "title": "Prepare quarterly report",
  "description": "Compile figures",
  "priority": "HIGH"
}
~~~

If description is omitted, the API can return an error for an incomplete representation, or treat it as having no description per the schema. Do not let this behavior depend randomly on how the DTO happens to be initialized.

PUT is defined as idempotent under HTTP semantics: sending the same request multiple times has an equivalent state effect. That does not require responses to be byte-for-byte identical.

### 4.2. PATCH: Send Only Fields to Change

Suppose a user only wants to change priority:

~~~http
PATCH /api/tasks/42
Content-Type: application/merge-patch+json
~~~

~~~json
{
  "priority": "HIGH"
}
~~~

Under JSON Merge Patch (RFC 7396), absent properties are preserved; properties present with null remove the corresponding property from the target representation. For fields that can store null, the API needs to define how deletion is represented and may need another patch format if a sharper distinction is needed.

Example:

~~~json
{
  "description": null
}
~~~

In JSON Merge Patch, this requests removing the description property from the target representation. If an API uses a custom JSON PATCH instead of Merge Patch, null may mean something else. Do not assume every PATCH endpoint follows RFC 7396.

### 4.3. JSON Patch Uses Explicit Operations

JSON Patch (RFC 6902) expresses changes as a list of operations. Example removing the description field:

~~~json
[
  {
    "op": "remove",
    "path": "/description"
  }
]
~~~

Instead of inferring intent from null, the client explicitly specifies the remove operation. This format is useful when operations such as add, remove, replace, move, copy, or test are needed. The server must still validate paths, modification permissions, and post-patch validity.

### 4.4. Choose One Semantics and Publish Clearly

Do not mix PATCH conventions without stating them clearly. A contract should publish:

- Supported Content-Types.
- What an omitted field means.
- Whether null is allowed and what it means.
- Whether empty strings are accepted, normalized, or rejected.
- Whether an empty array clears all items or is a valid value.
- Whether non-editable fields are ignored or rejected with an error.
- How stale resource versions are handled.

## 5. Data Binding in Java and Spring MVC

When Spring MVC receives JSON, Jackson normally converts the payload into a DTO. How Java types are declared affects the ability to distinguish missing values from null.

### 5.1. Primitive Types and Wrapper Types

Consider the DTO:

~~~java
public class UpdateSettingsRequest {
    private boolean notificationsEnabled;
    private Boolean weeklySummaryEnabled;

    public boolean isNotificationsEnabled() {
        return notificationsEnabled;
    }

    public Boolean getWeeklySummaryEnabled() {
        return weeklySummaryEnabled;
    }
}
~~~

If notificationsEnabled is omitted or null in JSON, the primitive boolean type cannot hold null; Java's default is false. This could mislead the Controller into thinking the client explicitly turned off notifications.

The Boolean wrapper can hold null, but by itself still cannot distinguish an omitted field from a field present as null. If a PATCH contract needs to distinguish both, use a representation that tracks field presence.

The same rule applies to numbers:

| Java Type | Default Value on Field Initialization | Binding Risk |
|---|---:|---|
| int | 0 | Missing field may be interpreted as 0 |
| Integer | null | Distinguishes null from numbers, but not absent from null |
| boolean | false | Missing field may be interpreted as false |
| Boolean | null | Holds null, but needs presence info to distinguish absent |

For required fields, do not rely on primitive defaults to detect whether the user submitted a field. Use wrappers or intentional DTO validation.

### 5.2. Separate DTOs for Creation and Update

A creation DTO can clearly declare required fields and defaults:

~~~java
public record CreateTaskRequest(
    @NotBlank
    @Size(max = 120)
    String title,

    @Size(max = 2000)
    String description,

    Priority priority
) {}
~~~

The application service can apply a default when priority is omitted:

~~~java
public Task create(CreateTaskRequest request) {
    Priority priority = request.priority() == null
        ? Priority.NORMAL
        : request.priority();

    String description = request.description() == null
        ? null
        : request.description().trim();

    return repository.save(
        Task.create(request.title().trim(), description, priority)
    );
}
~~~

This is a design choice: null or omitted priority are both treated as unspecified and default to NORMAL. If the API needs to distinguish null from absent, the DTO must be extended to preserve presence. You must also decide whether an empty description string stays as-is or normalizes to null.

### 5.3. Using Wrappers to Hold Null Is Not Enough for PATCH

A DTO like the following still has a limitation:

~~~java
public record UpdateTaskRequest(
    String title,
    String description,
    Priority priority
) {}
~~~

If JSON omits description and if JSON sends description as null, both bind to null, leaving the Controller unable to tell whether to keep the old description or clear it.

A presence-representing wrapper can be used:

~~~java
public final class PatchField<T> {
    private final boolean present;
    private final T value;

    private PatchField(boolean present, T value) {
        this.present = present;
        this.value = value;
    }

    public static <T> PatchField<T> absent() {
        return new PatchField<>(false, null);
    }

    public static <T> PatchField<T> of(T value) {
        return new PatchField<>(true, value);
    }

    public boolean isPresent() {
        return present;
    }

    public T value() {
        return value;
    }
}
~~~

Here:
- absent() represents an omitted field.
- of(null) represents a field present with null.
- of(value) represents a field with a value.

You must write a suitable deserializer or binder so that when a field is absent, the DTO receives PatchField.absent(), and when present (including null), the DTO receives PatchField.of(value). Simply creating the wrapper class without configuring binding will not make the framework track presence automatically.

Another option is accepting a controlled JsonNode or Map payload, then checking has("description") and the node value. This approach is flexible but requires explicit validation of data types and paths.

### 5.4. Do Not Mechanically Use Optional for DTOs

Java's Optional is useful for representing potentially absent results in internal APIs. However, using Optional as a field in every request DTO does not fully solve the difference between absent and explicit null. Deserialization behavior also depends on libraries and configuration. For PATCH, pick a presence-aware type with an explicit contract rather than expecting Optional to retain all information on its own.

## 6. Missing and Empty Fields in HTML Forms

HTML forms follow specific submission rules:

- Text inputs usually submit the field name with an empty string if left blank.
- Unchecked checkboxes usually do not appear in submitted form data.
- Radio groups with no selection usually do not submit the corresponding field.
- Select elements submit the selected option's value; an empty option value is an empty string, not absent.
- Disabled fields are generally excluded from form submission.
- Readonly fields are still submitted, though clients can modify requests outside the browser.

Example:

~~~html
<form method="post" action="/settings">
    <label for="display-name">Display name</label>
    <input id="display-name" name="displayName" value="An">

    <label>
        <input type="checkbox" name="emailAlerts" value="true">
        Receive email alerts
    </label>

    <button type="submit">Save</button>
</form>
~~~

If the checkbox is unchecked, the request normally lacks the emailAlerts parameter. If the Controller binds straight to a boolean, the value becomes false. This is usually the desired behavior for a full settings update form, yet unsuitable if the form only updates a few fields and an absent checkbox should mean "unchanged".

### 6.1. Distinguishing Creation Forms and Partial Update Forms

For creation forms, missing data is typically handled via validation or defaults. For full settings update forms, an omitted checkbox can be interpreted as false because browsers omit unchecked checkboxes.

For partial update forms, if a field is not rendered or outside the operation's scope, do not automatically write false. Use a form object reflecting that exact operation or send a JSON payload with explicit PATCH semantics.

### 6.2. Empty Strings and Whitespace

Text inputs can submit:
- An empty string: a string with zero characters.
- A whitespace-only string.
- A string with content plus leading/trailing whitespace.

The application must decide whether to trim and where trimming occurs. For display names, trimming leading/trailing spaces usually makes sense. For passwords or formatted text content, automatic trimming can alter user data.

In Spring MVC, @NotBlank can be used for fields that reject empty or whitespace-only strings. @NotEmpty only requires non-null and length/size greater than 0; a string of spaces can still pass @NotEmpty. Choose constraints matching exact semantics.

## 7. Where Should Default Values Be Applied?

Defaults can be applied across multiple layers, yet each kind of default should have one clear owner.

| Default Type | Example | Typically Appropriate Place |
|---|---|---|
| UI default | Initial filter set to "All" | View or client state |
| Request default | page=0, size=20 if query parameter omitted | Controller or request binding |
| Business default | New task starts in DRAFT status | Application service or Model |
| Storage default | created_at takes timestamp from database | Database, if an intentional storage rule |
| Configuration default | Dependent service timeout | Configuration/application setup |

Do not apply the same default in multiple places without alignment. If the View displays NORMAL while the server defaults to HIGH, users will see results different from their selection.

### 7.1. Defaults in the Controller

A query parameter can have a default value:

~~~java
@GetMapping("/tasks")
String list(
    @RequestParam(defaultValue = "0") int page,
    @RequestParam(defaultValue = "20") int size,
    org.springframework.ui.Model viewModel
) {
    int safeSize = Math.min(Math.max(size, 1), 100);
    viewModel.addAttribute("tasks", taskService.findPage(page, safeSize));
    return "tasks/list";
}
~~~

In Spring MVC, defaultValue applies when the request parameter is missing or empty per the annotation's binding rules. If you need to distinguish absent from empty, do not rely on defaultValue; accept a nullable type or inspect the request parameter explicitly.

The Controller fits protocol or query-UX defaults, such as initial page and page size. Business rules such as initial task status should be protected on the application side.

### 7.2. Defaults in the Model or Application Service

Business defaults should be applied where objects are created or use cases execute, so all callers receive identical behavior:

~~~java
public static Task create(String title, Priority requestedPriority) {
    Priority priority = requestedPriority == null
        ? Priority.NORMAL
        : requestedPriority;

    return new Task(title, priority, TaskStatus.DRAFT);
}
~~~

Whether a task is created from web, API, or a background job, the default rule remains identical. The Controller does not need to remember the default status.

### 7.3. Defaults in the Database

Databases can declare DEFAULT on columns. Defaults usually apply when an INSERT omits the column or uses the DEFAULT keyword. If the application explicitly sends NULL, the column may receive NULL instead of the default value, unless a schema rule or trigger specifies otherwise.

Therefore, distinguish:
- Omitting the column from INSERT.
- Including the column in INSERT with NULL.
- Including the column in INSERT with a specific value.

Do not rely solely on database defaults if the application needs to display the applied value before re-reading the record. Establish an authoritative source and synchronize mapping across entity, database, and response.

## 8. Validation for Missing Fields and Empty Values

Validation must define both presence and value rules. Key questions:

- Must the field be present?
- If present, is null allowed?
- If a string, are empty or whitespace-only strings accepted?
- If a number, is 0 valid?
- If a list, what does an empty list mean?
- If omitted, does it stay unchanged or use a default?

Example:

~~~java
public record CreateProfileRequest(
    @NotBlank
    @Size(max = 80)
    String displayName,

    @Email
    String email,

    @Size(max = 500)
    String bio
) {}
~~~

In this example, displayName must contain non-whitespace characters. email can be null if the contract allows omitting it; if a value is supplied, it must match email format. bio can be absent or empty per API policy. Constraints must be chosen according to the actual schema and deserialization settings.

Do not assume validation annotations automatically distinguish omitted fields from null fields. For instance, @NotNull rejects null after binding, yet does not reveal whether null came from an omitted field or an explicit null. If the contract needs to distinguish those two cases, check presence first or use a data type that preserves presence.

### 8.1. Validation by Creation vs. Update Context

The same field can have different rules:
- On creation, title is required.
- On updating title, if present, it must not be blank.
- On PATCH omitting title, keep unchanged.
- On PATCH sending null title, reject because title cannot be null.
- On PATCH sending empty string title, reject because title must have content.

This is why separate CreateRequest, ReplaceRequest, and PatchRequest types make sense when semantics differ. Using one shared DTO with multiple endpoint-specific conditionals is hard to follow and error-prone.

## 9. Compatibility When Adding New Fields

Data contracts evolve over time. Adding a new field to a response lets older clients ignore the unknown field. This is usually a compatible change if clients follow the rule of ignoring unrecognized properties.

When adding a new field to a request:
- If the field is optional and the server has a safe default, older clients can continue sending old payloads.
- If the new field is immediately required, older clients will break.
- If the server treats a missing field as null and overwrites data, older clients may unintentionally erase values.
- If defaults change over time, the same old payload can yield different results than before.

Changing the meaning of null or empty strings can be a breaking change even if the schema itself did not change. Treat data semantics as part of the API contract, not just field names and types.

Guidelines:
1. Add response fields so clients can safely ignore them.
2. Add request fields with clear optional/default rules if backward compatibility is needed.
3. Never silently change absent/null/empty semantics across versions.
4. Version the API or provide a transition window for breaking changes.
5. Test both old and new payloads.
6. Document server-applied defaults and the actual values returned.

## 10. Security and Data Ownership

Missing, null, or default fields must never be used to bypass security checks.

Examples:
- Omitted ownerId does not mean users can pick any owner.
- Null role does not mean skipping authorization checks.
- Empty status does not mean the server can transition an object to any state.
- Omitted price does not mean reading a client-supplied price from a hidden input.
- An empty password field in a profile update form typically means do not change the password, yet must be clearly defined and handled via a dedicated security flow.

For sensitive fields, split request DTOs by editable permissions. Do not mass-bind payloads into entities. The Controller and application service must verify identity and resource permissions; the Model enforces business invariants.

When returning data, ViewModels or Response DTOs should contain only necessary fields. Never expose internal values or sensitive information simply because those fields exist on the entity.

## 11. Example: Updating a User Profile

Suppose a profile has displayName, bio, and avatarUrl. Users may want to:
- Keep avatar unchanged: omit avatarUrl.
- Remove avatar: send null under a PATCH contract.
- Change avatar: send a new URL.
- Leave bio blank: send an empty string if the contract treats it as a valid empty content.

A PATCH contract can specify:

| Payload | Meaning |
|---|---|
| `{}` | Do not change any field |
| `{"avatarUrl": null}` | Remove avatar |
| `{"avatarUrl": "https://cdn.example/avatar.png"}` | Replace avatar |
| `{"bio": ""}` | Clear bio content or store empty string per convention |
| `{"displayName": null}` | Reject because display name cannot be null |

The Controller should not update individual fields ambiguously. It must convert the payload into a command preserving presence:

~~~java
public record UpdateProfileCommand(
    PatchField<String> displayName,
    PatchField<String> bio,
    PatchField<String> avatarUrl
) {}
~~~

The application service loads the current state and applies each field per the contract:

~~~java
public void updateProfile(UUID userId, UpdateProfileCommand command) {
    Profile profile = profileRepository.findByUserId(userId)
        .orElseThrow(ProfileNotFoundException::new);

    if (command.displayName().isPresent()) {
        String value = command.displayName().value();

        if (value == null || value.isBlank()) {
            throw new InvalidProfileException(
                "Display name must not be blank"
            );
        }

        profile.changeDisplayName(value.trim());
    }

    if (command.bio().isPresent()) {
        String value = command.bio().value();
        profile.changeBio(value == null ? null : value);
    }

    if (command.avatarUrl().isPresent()) {
        String value = command.avatarUrl().value();
        profile.changeAvatarUrl(value);
    }

    profileRepository.save(profile);
}
~~~

This example assumes PatchField was bound properly as described earlier. If avatarUrl is present with null, the Model can clear the avatar; if absent, the Model keeps the existing avatar. For bio, the application chooses to store an empty string as valid, while displayName rejects null and blank.

In practice, avatar URLs must validate schemes, hosts, or file references per application policy. Do not let users update ownerId, verified email, or access permissions through the same command if those fields have dedicated workflows.

## 12. Testing Field Contracts

A test matrix prevents overlooking differences among absent, null, empty, and default:

| Case | Input | Expected Outcome to Verify |
|---|---|---|
| Missing required field | No title | Validation fails |
| Null required field | title = null | Validation fails |
| Empty string | title = zero-character string | Validation fails if content required |
| Whitespace string | title has only spaces | Validation fails or normalized per contract |
| Valid value | title has content | Created/updated successfully |
| Missing optional field | No bio | Default rule applied or preserved unchanged |
| Null optional field | bio = null | Cleared or stored as null per contract |
| Empty array | tags = [] | All tags cleared or empty list stored per contract |
| Unmodifiable field | ownerId present | Rejected or ignored per explicit policy |
| New field ignored by old client | Old-version payload | Compatible behavior as published |

Test across multiple layers:

- **Controller test:** JSON/form binding, omitted fields, null, empty strings, and error codes.
- **DTO validation test:** constraints match field types and semantics.
- **Application service test:** defaults and absent/null update rules.
- **Domain test:** invariants, e.g. title cannot be blank.
- **Persistence integration test:** distinguish INSERT omitting column vs. INSERT sending NULL; verify database defaults.
- **API compatibility test:** old and new payloads behave as published.

For PATCH, write dedicated tests for both omitted fields and explicit null. A test sending only valid non-null values will not catch binding bugs that collapse those two states into one.

## 13. Common Design Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Using null for both absent and explicit null | Cannot tell whether to preserve or delete data | Use presence-aware types or explicit patch formats |
| Using primitives for PATCH fields | Missing fields become false or 0 | Use wrappers and presence when needed |
| Treating empty strings identically to null everywhere | Data meaning lost or inconsistent validation | Define separate rules for empty and null |
| Letting multiple layers apply defaults independently | View shows one value while server stores another | Designate one authoritative place for defaults |
| Sharing one DTO across POST, PUT, and PATCH | Field semantics get mixed up | Design DTOs per use case and method |
| Binding requests straight into entities | Clients can alter unauthorized fields | Use Request DTOs and commands |
| Relying on database defaults while sending explicit NULL | Defaults fail to apply as intended | Specify whether columns are omitted or receive NULL |
| Testing only valid values | Misses missing, null, and empty edge cases | Use a contract test matrix |

## 14. Process for Designing Field Contracts

When adding a field to a request or response, determine:

1. Must the field be present?
2. If present, is null permitted?
3. What do empty strings, whitespace, or empty arrays mean?
4. If omitted, does the application preserve existing state, apply a default, or return an error?
5. Do rules differ across create, replace, and partial update?
6. Do default values belong to UI, Controller, application service, Model, or database?
7. Is the client permitted to modify this field?
8. What normalized or applied default value should the response return?
9. Is this change compatible with older client versions?
10. Are there dedicated tests for absent, null, empty, blank, and default?

A good contract does not need to make every field complex. For simple required fields, you can specify "required, non-null, non-blank" and use standard validation. Only when business logic needs to distinguish multiple update intents do you need presence-aware types or detailed patch formats.

## 15. Key Takeaways

Missing, null, empty, and default are distinct states. Missing usually indicates the client gave no instruction; null indicates no value; an empty string or empty array is a specific value; default is a rule applied by the contract or application.

In MVC, the Controller must bind data without losing necessary semantics. The application service and Model apply update rules, business defaults, and invariants. The View displays actual values after server processing. For PUT and PATCH, explicitly publish the meanings of omitted fields and null; never assume every PATCH endpoint uses the same format.

Design DTOs around creation, replacement, or partial update intents; choose Java types that preserve required distinctions; apply defaults in one authoritative place; and test the absent/null/empty/blank/default matrix. When data contracts are explicit, MVC layers collaborate without unintentionally deleting, overwriting, or fabricating incorrect values.
