# Limiting Data Binding to Prevent Unintended Field Assignment

In the **MODEL_VIEW_CONTROLLER** module, the Controller receives data from HTML forms or APIs and converts it into objects for the application layer to process. This mechanism reduces manual conversion code, yet it introduces a risk: if the application automatically binds every field sent by the client onto an entity or domain object, users can assign properties that the UI never allowed them to edit.

This risk is commonly called **Mass Assignment** or **Over-posting**. For example, a form contains only display name and email, yet the client appends `role`, `enabled`, or `ownerId` to the request. If the Controller binds the request directly onto the `User` entity, sensitive properties can be modified unexpectedly.

The primary defense is restricting bindable data using an allowlist, using a request DTO/form object containing only fields the client is allowed to send, and mapping explicitly to a business command. Authorization must still be verified on the server for each operation; hiding fields in the UI does not create a security boundary.

## 1. Data Binding and the Mass Assignment Risk

Data binding is the process of converting request data into properties of an object. In Spring MVC, a Controller can receive a form object via **@ModelAttribute**; the framework reads request parameters and assigns them to accessible properties of the object.

Example of a form displaying only two fields:

~~~html
<form method="post" action="/profile">
  <label>Display name</label>
  <input name="displayName">
  <label>Email</label>
  <input name="email">
  <button type="submit">Save</button>
</form>
~~~

A user can open Developer Tools, use a proxy, or craft a request to send additional fields:

~~~http
POST /profile
Content-Type: application/x-www-form-urlencoded

displayName=Lan&email=lan@example.test&role=ADMIN&enabled=true
~~~

The browser is not where security policies are enforced. Hidden, disabled, or absent fields in HTML can still be injected into requests using other tools.

If the Controller binds directly to the entity:

~~~java
@PostMapping("/users/{id}")
public String update(@PathVariable Long id,
                     @ModelAttribute User user) {
    userService.save(user);
    return "redirect:/users/" + id;
}
~~~

and the entity has `role`, `enabled`, `ownerId`, or `balance` properties, the framework may bind those properties if they are writable. The request can then modify data beyond the form's intent. Even if the form currently lacks sensitive fields, a new property added to the entity in the future could unintentionally expand the binding surface.

## 2. Separating Entities from Input-Receiving Objects

Do not use JPA entities as form objects or request objects for all endpoints. Entities typically hold many properties for persistence, relationships, and internal rules; the client should only be permitted to submit a small dataset tailored to a specific feature.

For example, a user entity might have:

~~~java
public class User {
    private Long id;
    private String displayName;
    private String email;
    private String passwordHash;
    private String role;
    private boolean enabled;
    private Long ownerId;
    private Instant createdAt;
}
~~~

A profile update form only needs:

~~~java
public class ProfileForm {
    @NotBlank
    @Size(max = 80)
    private String displayName;

    @NotBlank
    @Email
    private String email;

    // getters and setters
}
~~~

The `ProfileForm` object is a **structural allowlist**: it contains only the properties accepted by the profile update feature. The request has nowhere to bind `role`, `passwordHash`, `enabled`, or `ownerId` on this object.

During handling, the use case obtains the logged-in user's identity from the security context and updates only permitted fields:

~~~java
public record UpdateProfileCommand(
        String displayName,
        String email
) {}
~~~

~~~java
@PostMapping("/profile")
public String updateProfile(
        @Valid @ModelAttribute("profileForm") ProfileForm form,
        BindingResult result,
        Authentication authentication) {

    if (result.hasErrors()) {
        return "profile/edit";
    }

    UpdateProfileCommand command = new UpdateProfileCommand(
            form.getDisplayName(),
            form.getEmail()
    );
    profileService.update(authentication.getName(), command);
    return "redirect:/profile";
}
~~~

Here, the account identity comes from the server-verified `Authentication`. The client cannot choose the target account by submitting `ownerId` in the form. The service locates the profile belonging to the logged-in user and applies the command to that specific object.

## 3. Using Allowlists with Spring WebDataBinder

For form binding via **@ModelAttribute**, Spring MVC provides **WebDataBinder** to restrict bindable properties. An allowlist can be declared in **@InitBinder**:

~~~java
@Controller
public class ProfileController {

    @InitBinder("profileForm")
    void configureProfileBinder(WebDataBinder binder) {
        binder.setAllowedFields("displayName", "email");
    }

    // Profile page handlers
}
~~~

The name in **@InitBinder("profileForm")** must match the model attribute name used by the handler:

~~~java
@PostMapping("/profile")
public String update(
        @Valid @ModelAttribute("profileForm") ProfileForm form,
        BindingResult result) {
    // Handle form
}
~~~

When an allowlist is set, Spring binds only the specified properties. Other fields are excluded from binding and can be inspected via **BindingResult.getSuppressedFields()**.

Suppressed fields can be handled explicitly:

~~~java
if (result.getSuppressedFields().length > 0) {
    result.reject(
            "binding.disallowedFields",
            "The form contains disallowed fields."
    );
}

if (result.hasErrors()) {
    return "profile/edit";
}
~~~

Depending on application policy, suppressed fields can cause the entire request to be rejected or be ignored while logging a security event. For sensitive operations, rejecting requests with out-of-contract fields helps detect outdated clients, integration bugs, or deliberate over-posting attempts. Do not log sensitive request values.

Allowlists should be narrow and scoped to each form object. Avoid a Controller-wide configuration if endpoints have different edit permissions.

## 4. Why Are Allowlists Better Than Denylists?

There are two ways to restrict binding:

- **Allowlist:** explicitly specifies permitted fields.
- **Denylist:** explicitly specifies forbidden fields.

Denylist example:

~~~java
binder.setDisallowedFields("role", "enabled", "ownerId");
~~~

This can serve as an extra layer, but it easily misses new properties. If **isAdmin**, **creditLimit**, or **approvedAt** is added to the entity, the old denylist will not automatically know those fields are sensitive too.

An allowlist directly expresses the form's contract:

~~~java
binder.setAllowedFields("displayName", "email");
~~~

When new properties are added to the entity, the form still binds only the two declared fields. This is a safer principle for endpoints receiving external data.

## 5. Controlling Nested Properties and Collections

Binding does not apply only to top-level properties. A form object may contain nested objects or lists:

~~~java
public class OrderForm {
    private String note;
    private AddressForm shippingAddress;
    private List<OrderLineForm> lines;
}
~~~

If binding is overly permissive, clients can try sending paths like the address owner's info, approved prices, order status, or huge collection indices. Nested properties must also be treated as part of the input contract.

Key principles:

- Allow only nested paths that the form genuinely needs, such as `shippingAddress.city` and `shippingAddress.postalCode`.
- Never bind entity relationships or large object graphs directly.
- Never use broad wildcards for all nested properties without evaluating every path.
- Limit collection element counts and request sizes.
- Validate every item in the use case; never trust client-supplied prices, owners, or statuses.

You can set a collection growth limit on `WebDataBinder`:

~~~java
@InitBinder("orderForm")
void configureOrderBinder(WebDataBinder binder) {
    binder.setAllowedFields(
            "note",
            "shippingAddress.city",
            "shippingAddress.postalCode",
            "lines[*].productId",
            "lines[*].quantity"
    );
    binder.setAutoGrowCollectionLimit(20);
}
~~~

The example illustrates limiting paths and auto-growing element counts; pattern syntax and behavior should be confirmed against the Spring version in use. Never allow clients to send unit prices or totals if the server must compute them.

## 6. Constructor Binding and Immutable DTOs

Another option is using DTOs containing only required fields and initializing via constructors. Java records suit simple request DTOs:

~~~java
public record UpdateContactRequest(
        @NotBlank @Size(max = 80) String displayName,
        @NotBlank @Email String email
) {}
~~~

For JSON APIs:

~~~java
@PutMapping("/api/me/contact")
public ResponseEntity<Void> updateContact(
        @Valid @RequestBody UpdateContactRequest request,
        @AuthenticationPrincipal AppPrincipal principal) {

    profileService.update(
            principal.userId(),
            new UpdateProfileCommand(
                    request.displayName(),
                    request.email()
            )
    );
    return ResponseEntity.noContent().build();
}
~~~

The record declares only `displayName` and `email`, so fields like `role` or `ownerId` are not part of the request contract and are not assigned to the entity via this DTO. Jackson settings decide whether unknown JSON properties are rejected or ignored; choose a consistent behavior and test it. Even if configured to ignore unknown fields, the DTO itself must contain only permitted properties.

**Important note:** `WebDataBinder` and **@InitBinder** apply to Spring MVC binding such as **@ModelAttribute**. JSON received via **@RequestBody** is typically deserialized via `HttpMessageConverter`/Jackson; `WebDataBinder` allowlists do not automatically restrict JSON properties. For JSON, use dedicated request DTOs and appropriate deserialization settings/tests.

## 7. Explicit Mapping Instead of Copying All Properties

After binding, the application must translate input data into intentional business changes. Avoid bulk-copying properties from the request object onto the entity without controlling exactly which fields may be updated.

For example, avoid generic copying:

~~~java
BeanUtils.copyProperties(request, user);
~~~

If the request object or entity evolves over time, copying can introduce unexpected properties into the update flow. Assign explicitly:

~~~java
public void updateProfile(User user, UpdateProfileCommand command) {
    user.changeDisplayName(command.displayName());
    user.changeEmail(command.email());
}
~~~

Sensitive changes such as switching roles, activating accounts, changing owners, or adjusting limits should go through dedicated use cases with their own permissions and business rules. Updating a profile should never accidentally become a privilege-escalation API.

## 8. Distinguishing Binding, Validation, and Authorization

These three steps have distinct goals:

| Mechanism | Question to Answer | Example |
| --- | --- | --- |
| **Binding** | Which fields are allowed to be accepted from the request? | Bind only `displayName` and `email` |
| **Validation** | Do received values match required formats and constraints? | Valid email format, non-empty name |
| **Authorization** | Does the user have permission to perform the action on this resource? | User edits only their own profile |

Validation does not prevent mass assignment if the entity still accepts a type-valid `role` field. Authorization does not automatically prevent a sensitive property from being bound onto an object before the use case runs. Restrict binding, validate data, and enforce permissions at their respective boundaries.

For example, a request with a valid email and `role` set to `ADMIN` must still be stripped or rejected if the feature only edits contact details. Being logged in does not mean a sender may assign arbitrary properties.

## 9. Do Not Trust Hidden Fields, Read-Only Fields, or Client-Supplied IDs

The following properties remain client-controlled whenever they appear in a request:

- Hidden inputs holding `userId`, `ownerId`, or `tenantId`.
- Inputs marked `readonly` or `disabled`.
- Values placed in query strings or URL paths.
- `version`, `status`, or `role` fields in JSON.
- IDs of nested objects or collection items.

`disabled` fields are normally omitted by browsers in standard form submissions, yet clients can craft requests containing them. `hidden` and `readonly` affect only the UI, not security.

If an endpoint requires a resource ID in the URL, the server may use that ID to locate the resource, but must still query within the caller's permitted scope:

~~~java
Order order = orderRepository
        .findByIdAndOwnerId(orderId, principal.userId())
        .orElseThrow(OrderNotFoundException::new);
~~~

Never treat a client-supplied `ownerId` as proof of ownership. In multi-tenant apps, the active tenant must also be determined and verified from the security context or an audited tenant selection mechanism.

## 10. Designing PATCH and Partial Updates

PATCH endpoints typically update only a subset of fields. Clearly distinguish three states:

1. Field omitted from request: the user did not request changing that field.
2. Field present with a valid value: update the field to the new value.
3. Field present with `null` or empty string: may request clearing the value or indicate invalid data, depending on the contract.

If you use a DTO where every field is nullable and copy non-null values, the application cannot tell an omitted field apart from a field the user wants to clear. Clearly define PATCH semantics, use presence-aware representations when needed, and allow only fields in the allowlist.

For example, an address update feature might allow `street`, `city`, and `postalCode`. Do not accept `status`, `ownerId`, or `verifiedAt` merely because the address entity has those fields.

## 11. Additional Protection Layers

Binding restrictions are one part of input design. Combine them with:

- **Authentication:** establish sender identity from a verified session or token.
- **Authorization:** check permissions on each use case and resource.
- **CSRF protection:** protect cookie/session-based forms from forged cross-site requests.
- **Validation:** constrain types, lengths, value ranges, and cross-field rules.
- **Rate limiting:** cap frequency of sensitive or resource-heavy operations.
- **Audit logging:** record changes to permissions, state, and critical data along with the actor's identity.

A CSRF token does not prevent mass assignment. A request carrying a valid CSRF token can still contain an unwanted `role` field if the server binds too broadly. Likewise, HTTPS protects data in transit without dictating which fields may be updated.

## 12. Testing Against Mass Assignment

Tests should simulate clients sending extra fields absent from the form or request DTO. Confirm permitted fields continue working, sensitive fields are blocked, and database state does not change unexpectedly.

Example with Spring MockMvc, assuming the Controller uses an allowlist for `profileForm` and rejects requests with suppressed fields:

~~~java
@WebMvcTest(ProfileController.class)
class ProfileControllerTest {
    @Autowired
    MockMvc mvc;

    @MockBean
    ProfileService profileService;

    @Test
    @WithMockUser(username = "lan")
    void rejectsUnexpectedRoleField() throws Exception {
        mvc.perform(post("/profile").with(csrf())
                        .param("displayName", "Lan")
                        .param("email", "lan@example.test")
                        .param("role", "ADMIN")
                        .param("enabled", "true"))
                .andExpect(status().isOk())
                .andExpect(view().name("profile/edit"))
                .andExpect(model().attributeHasErrors("profileForm"));

        verifyNoInteractions(profileService);
    }
}
~~~

This example tests a policy that rejects out-of-contract fields. Security configuration, view names, and form creation must match the actual application. If the policy is to ignore suppressed fields, the test should confirm the service receives only valid values and `role`/`enabled` remain unchanged.

Cases to include:

- Sending `role`, `enabled`, `ownerId`, `passwordHash`, or internal properties alongside a valid form.
- Sending disallowed nested property paths.
- Sending huge collection indices or item counts exceeding limits.
- Sending another user's ID and verifying queries remain scoped to the owner.
- Sending JSON with extra sensitive fields to `@RequestBody` endpoints.
- Testing partial updates when fields are omitted, `null`, or empty.
- Verifying valid administrative features still work via separately authorized use cases.
- Inspecting the entity afterward to verify `role`, `owner`, `enabled`, and internal fields remained untouched.

Integration tests against a database are often more valuable than inspecting HTML responses alone, since the ultimate goal is ensuring persisted state is not altered without authorization.

## 13. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Binding requests directly to JPA entities | Clients can assign internal properties | Use dedicated form objects / request DTOs |
| Only hiding fields in the UI | Clients can still submit fields directly | Control binding on the server |
| Using only denylists | New properties may be missed | Use per-feature allowlists |
| Allowing broad object-graph binding | Relationships or nested properties can be modified | Allow only necessary paths |
| Using `@InitBinder` for JSON `@RequestBody` | False assumption that JSON is restricted | Use JSON DTOs and configure Jackson |
| Copying the whole request onto the entity | New fields can be updated unintentionally | Map fields explicitly |
| Trusting `userId`/`ownerId` from forms | Risk of cross-account access | Obtain identity from principal and scope queries |
| Treating validation as authorization | Type-valid values can still exceed privileges | Enforce permissions separately in use cases |
| Sharing one DTO for both request and response | Input contract may expose server-only fields | Separate request DTOs and response DTOs |

## 14. Safe Binding Design Process

When building an MVC endpoint that receives data, follow this sequence:

1. Identify which fields the feature allows users to modify.
2. Create a dedicated form object or request DTO containing only those fields.
3. For `@ModelAttribute`, configure `WebDataBinder` with a per-form allowlist.
4. Control nested properties, collections, and request size limits.
5. For JSON `@RequestBody`, use a dedicated DTO and test deserialization behavior; do not rely on `@InitBinder`.
6. Obtain user ID and tenant ID from server-authenticated identity/context.
7. Validate data and enforce resource permissions inside the use case.
8. Explicitly map the DTO into a command and update only allowed properties.
9. Handle suppressed fields per explicit policy without logging sensitive data.
10. Test over-posting, nested properties, IDOR, and post-update database state.

For example, a profile update feature accepts only `displayName` and `email`. The Controller binds those two fields, reads the current account from the security context, and calls the use case to update that exact profile. If `User` later gains `isAdmin` or `accountLocked`, the form contract stays unchanged and those two fields do not silently become bindable.

## Conclusion

Limiting data binding ensures clients can only propose changes to properties exposed by the feature. In Spring MVC, separate entities from form objects, apply `WebDataBinder` allowlists for `@ModelAttribute`, use dedicated request DTOs for JSON `@RequestBody`, and map explicitly into commands. Combined with authentication, authorization, validation, and thorough over-posting tests, the application reduces the risk of users assigning roles, owners, states, or internal data unintentionally.
