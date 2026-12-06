# Checking Unannotated Properties and Related View Configuration

Jackson supports JSON Views to produce different representations of the same object. For instance, a public API may return a user's name and ID, while an admin API needs the email or internal status as well. The `@JsonView` annotation marks which view a property belongs to; `ObjectWriter.withView(...)` or Spring MVC integration selects the view to use during serialization.

One detail that easily causes data leaks is that **properties without `@JsonView` can still appear when a view is active**. This behavior is controlled by `MapperFeature.DEFAULT_VIEW_INCLUSION`. This feature is enabled by default in Jackson Databind: properties without a view annotation are considered part of every view. If the feature is disabled, unannotated properties are excluded from mapping when a specific view is active.

Therefore, when using JSON Views to control output, you must understand three things: which view is active, which properties have views attached, and the policy for unannotated properties. Simply adding `@JsonView` to a few fields without checking the default configuration can still let the remaining fields be serialized.

## 1. What Are JSON Views Used For?

A Java class can be used across multiple endpoints, each requiring a different set of properties. For example, account information:

```java
public class UserResponse {
    private long id;
    private String username;
    private String email;
    private String role;
    private String passwordHash;
}
```

A public API only needs `id` and `username`. An internal API may also need `email` and `role`. If the whole object is serialized, fields that should not appear could be returned externally.

Jackson provides `@JsonView` to associate a property with one or more view markers. View markers are usually empty interfaces or classes used solely to identify property groups.

```java
public final class UserViews {
    private UserViews() {
    }

    public interface Public {
    }

    public interface Internal extends Public {
    }
}
```

DTO declaring views:

```java
import com.fasterxml.jackson.annotation.JsonView;

public class UserResponse {
    @JsonView(UserViews.Public.class)
    private long id;

    @JsonView(UserViews.Public.class)
    private String username;

    @JsonView(UserViews.Internal.class)
    private String email;

    @JsonView(UserViews.Internal.class)
    private String role;

    // No @JsonView.
    private String displayLabel;

    // passwordHash should not be included in a response DTO.
    private String passwordHash;

    // Getters and setters.
}
```

When serializing with the `Public` view, Jackson selects properties matching the active view and inclusion policy. When serializing with `Internal`, properties of the `Internal` view are considered; because `Internal` extends `Public`, properties marked `Public` are also treated as part of the `Internal` view.

## 2. Activating a View During Serialization

Marking `@JsonView` on a DTO is not enough to filter output. The application must select a view when writing JSON.

With `ObjectMapper`, you can create an `ObjectWriter`:

```java
ObjectMapper mapper = new ObjectMapper();

String publicJson = mapper
    .writerWithView(UserViews.Public.class)
    .writeValueAsString(user);

String internalJson = mapper
    .writerWithView(UserViews.Internal.class)
    .writeValueAsString(user);
```

`writerWithView(...)` creates a writer that applies the view for that serialization. This is useful when an adapter needs to choose one of several output forms for the same DTO.

If no view is activated, Jackson performs serialization according to the mapper's standard rules. Merely declaring `@JsonView` on a field does not make the field disappear from viewless output. Other rules such as `@JsonIgnore`, visibility, inclusion, and serializers remain independently active.

## 3. Unannotated Properties Can Be Included in Every View

This is a behavior that demands close attention. The feature controlling it is:

```java
MapperFeature.DEFAULT_VIEW_INCLUSION
```

By default, this feature is enabled. When a view is active:

- Properties with `@JsonView` are evaluated against the selected view.
- Properties without `@JsonView` are still included in the view if `DEFAULT_VIEW_INCLUSION` is enabled.

Example:

```java
public class ProfileResponse {
    @JsonView(UserViews.Public.class)
    private String username = "lan";

    @JsonView(UserViews.Internal.class)
    private String email = "lan@example.com";

    // No view declared.
    private String internalComment = "Imported from legacy system";
}
```

With the default configuration and the active view `Public`, the output can contain:

```json
{
  "username": "lan",
  "internalComment": "Imported from legacy system"
}
```

`email` does not belong to the `Public` view, but `internalComment` has no annotation and is therefore included under the default `DEFAULT_VIEW_INCLUSION`.

This is why a DTO with a few fields marked with `@JsonView` can still return unexpected properties. When an allowlist policy is required, explicitly configure how unannotated fields are handled.

## 4. Disabling DEFAULT_VIEW_INCLUSION

To exclude properties without a view annotation when a view is active, disable `MapperFeature.DEFAULT_VIEW_INCLUSION`.

With `ObjectMapper`:

```java
import com.fasterxml.jackson.databind.MapperFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper mapper = new ObjectMapper();
mapper.configure(MapperFeature.DEFAULT_VIEW_INCLUSION, false);
```

Or using the `JsonMapper` builder in supported Jackson versions:

```java
import com.fasterxml.jackson.databind.MapperFeature;
import com.fasterxml.jackson.databind.json.JsonMapper;

ObjectMapper mapper = JsonMapper.builder()
    .disable(MapperFeature.DEFAULT_VIEW_INCLUSION)
    .build();
```

After disabling the feature, with the active view `Public`, the output for the example above contains only the property declared for the matching view:

```json
{
  "username": "lan"
}
```

`email` belongs to `Internal`, and `internalComment` has no view declared, so both are excluded from the `Public` view.

### 4.1. Configuring Before the Mapper Is Used

`ObjectMapper` is designed to be safely reused across multiple threads once configuration is completed before the first read/write. Set `DEFAULT_VIEW_INCLUSION` during application startup before the mapper is used.

Do not toggle this feature per request on a shared mapper:

```java
// Do not mutate a singleton mapper per request.
mapper.configure(MapperFeature.DEFAULT_VIEW_INCLUSION, requestNeedsDefaults);
```

Two concurrent requests may require different policies. Mutating shared configuration while the mapper is in use makes behavior unpredictable and can create output leaks.

If endpoint groups genuinely require different mapper policies, create separate mappers at the composition root or configure explicit DTOs/views per contract. For merely choosing different views, `ObjectWriter.withView(...)` is the appropriate choice; the default inclusion feature remains a mapper-level policy.

## 5. Behavior Table for Unannotated Properties

Suppose a class has three properties:

```java
public class ReportResponse {
    @JsonView(UserViews.Public.class)
    private String title = "Monthly report";

    @JsonView(UserViews.Internal.class)
    private String costBreakdown = "Internal figures";

    private String generatedBy = "report-job";
}
```

Results when a view is active:

| Active view | `DEFAULT_VIEW_INCLUSION` | `title` | `costBreakdown` | Unannotated `generatedBy` |
|---|---|---|---|---|
| `Public` | `true` | Yes | No | Yes |
| `Public` | `false` | Yes | No | No |
| `Internal` extending `Public` | `true` | Yes | Yes | Yes |
| `Internal` extending `Public` | `false` | Yes | Yes | No |

When no view is active, `@JsonView` filtering is not applied as an allowlist; properties are still evaluated according to standard serialization rules. Therefore, disabling `DEFAULT_VIEW_INCLUSION` does not mean every unannotated property is always hidden in every response. It adjusts behavior **when a specific view is active**.

## 6. Inheritance Relationships Between Views

Views are often organized in an inheritance hierarchy so detailed views include properties from base views:

```java
public final class Views {
    private Views() {
    }

    public interface Summary {
    }

    public interface Public extends Summary {
    }

    public interface Admin extends Public {
    }
}
```

Example DTO:

```java
public class AccountResponse {
    @JsonView(Views.Summary.class)
    private long id;

    @JsonView(Views.Public.class)
    private String username;

    @JsonView(Views.Admin.class)
    private String email;
}
```

When selecting the `Admin` view, properties marked `Summary`, `Public`, and `Admin` are included due to inheritance. When selecting `Public`, the `Admin` property is excluded.

Inheritance avoids repeating annotations on every field. However, keep the view tree simple and easy to understand. If views have unrelated branches, an inheriting class can accidentally pull in more properties than intended.

A property can belong to multiple views:

```java
@JsonView({Views.Public.class, ExportView.class})
private String reference;
```

When using multiple view markers, inspect the actual output for each view and avoid creating too many hard-to-track combinations.

## 7. Configuration in Spring Boot

Spring Boot normally creates an `ObjectMapper` automatically and uses it in HTTP message converters. You can configure mapper features via `application.yml`:

```yaml
spring:
  jackson:
    mapper:
      default-view-inclusion: false
```

Or in `application.properties`:

```properties
spring.jackson.mapper.default-view-inclusion=false
```

The property name corresponds to `MapperFeature.DEFAULT_VIEW_INCLUSION`. Check your Spring Boot version and actual application configuration; if you have provided a custom `ObjectMapper` bean or other customizer, custom configuration may change how auto-configuration behaves.

Do not create `new ObjectMapper()` inside a controller or service just to use `@JsonView`, because that mapper may lack the modules, naming strategies, date formats, mix-ins, and policies configured for Spring Boot's HTTP converters.

### 7.1. Selecting Views on Controller Methods

Spring MVC supports the `@JsonView` annotation on handler methods to select a view for the response:

```java
import com.fasterxml.jackson.annotation.JsonView;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class UserController {
    private final UserService userService;

    public UserController(UserService userService) {
        this.userService = userService;
    }

    @GetMapping("/users/public")
    @JsonView(UserViews.Public.class)
    public UserResponse getPublicUser() {
        return userService.getUser();
    }

    @GetMapping("/users/internal")
    @JsonView(UserViews.Internal.class)
    public UserResponse getInternalUser() {
        return userService.getUser();
    }
}
```

Spring uses the selected view when serializing the return value. Confirm which endpoints actually enable views and which DTOs are returned. A method without `@JsonView` is not automatically restricted by views declared on other methods.

If a view must be selected dynamically, Spring provides `MappingJacksonValue`:

```java
MappingJacksonValue wrapper = new MappingJacksonValue(userResponse);
wrapper.setSerializationView(UserViews.Public.class);
return wrapper;
```

Dynamic view selection must be based on endpoint policies and permissions verified at the application layer. Do not let clients send an arbitrary view class name and resolve it via reflection into a Java type.

## 8. DEFAULT_VIEW_INCLUSION Affects Deserialization

`MapperFeature.DEFAULT_VIEW_INCLUSION` is a mapper feature, not just an output formatting option. It also affects how unannotated properties are handled when a view is activated during deserialization.

You can create a reader with a view:

```java
ObjectReader publicReader = mapper
    .readerWithView(UserViews.Public.class)
    .forType(UserRequest.class);

UserRequest request = publicReader.readValue(json);
```

If the default feature is enabled, properties without a view annotation may still be accepted in the view. If disabled, properties without a view annotation are excluded from the active view.

For input-accepting APIs, clarify the goal: views can limit which properties Jackson assigns from JSON, but do not replace validation or authorization. A client sending an ignored field does not mean the request is valid in business terms; the application must still verify permissions and state.

If strict control over both requests and responses is required, dedicated DTOs for each purpose are usually easier to understand than using one model and relying on multiple views in both directions.

## 9. Distinguishing Views from Other Property Filtering Mechanisms

JSON Views are only one of several ways to control properties during serialization.

| Mechanism | Purpose | Scope |
|---|---|---|
| `@JsonView` | Selects property groups based on the active view | Can be applied across multiple endpoints with the same DTO |
| `MapperFeature.DEFAULT_VIEW_INCLUSION` | Decides whether unannotated properties are included in a view | Mapper policy when a view is active |
| `@JsonIgnore` | Excludes a property from Jackson processing via annotation | Specific property |
| `@JsonProperty(access = WRITE_ONLY)` | Allows reading from JSON but not writing to JSON | Specific property |
| `@JsonInclude` | Decides which property values are included in output | Inclusion policy during serialization |
| Dedicated DTO | Explicitly describes the data set of each contract | Per request/response or use case |
| Filter (`@JsonFilter`, `FilterProvider`) | Filters properties dynamically by filter ID | When flexible runtime property selection is needed |

Do not confuse `DEFAULT_VIEW_INCLUSION` with `JsonInclude.Include.NON_NULL`. One feature decides whether an unannotated property belongs to the active view; `@JsonInclude` decides whether a property is written based on its value. A property may belong to a view yet still be omitted due to a null value and inclusion policy, or not belong to the view and thus be excluded before its value is written.

## 10. Do Not Use JSON Views as the Sole Security Boundary

JSON Views help shape responses but are not an authorization mechanism. Common risks include:

- An endpoint forgets to activate a view and serializes the DTO under normal rules.
- Another mapper is created separately with a different `DEFAULT_VIEW_INCLUSION` setting.
- A sensitive property lacks a view declaration and is included because default inclusion is enabled.
- A view extends a base view that gains unexpected fields later.
- A persistence entity has relationships or internal fields that should not appear in responses.
- A custom serializer or wrapper returns data via a path different from the intended view.

For sensitive data such as passwords, tokens, secrets, payment details, or internal data, the safer approach is not placing them in response DTOs at all. If a field must never be returned, use a response model containing only allowed data or explicit exclusion annotations such as `@JsonIgnore` per an appropriate design.

Permission to view data must be checked at the application/service layer. For example, only users with administrative privileges may invoke a use case returning `AdminUserResponse`. Selecting the `Admin` view does not verify that the caller is an admin.

## 11. Inspecting Current Configuration

When investigating why a field without `@JsonView` still appears, inspect the mapper actually being used:

```java
boolean defaultViewInclusion = mapper.isEnabled(
    MapperFeature.DEFAULT_VIEW_INCLUSION
);

System.out.println("DEFAULT_VIEW_INCLUSION = " + defaultViewInclusion);
```

If the result is `true`, properties without a view declaration are included in active views. If `false`, properties without a view declaration are excluded when an active view is selected.

In a Spring Boot application, inspect the mapper used by the framework inside HTTP message converters, not just a manually instantiated mapper in a unit test. You can verify configuration through the application context or by testing actual endpoints. If the application has multiple mappers/converters, each mapper may have a different policy.

When checking a response, verify:

1. Whether the controller method or writer activates the right view.
2. Whether view classes have inheritance relationships.
3. Which field, getter, setter, or record component Jackson detects the property from.
4. Whether the property has `@JsonView` and whether annotations are placed consistently.
5. Whether `DEFAULT_VIEW_INCLUSION` on the serializing mapper is `true` or `false`.
6. Whether another mapper bean, converter, mix-in, serializer, or filter alters the result.
7. Whether `@JsonIgnore`, `@JsonInclude`, or access modes have additional effects.

## 12. Testing Unannotated Properties

Write explicit tests for both policies. Example DTO:

```java
public final class Views {
    private Views() {
    }

    public interface Public {
    }

    public interface Admin extends Public {
    }
}

public class UserViewDto {
    @JsonView(Views.Public.class)
    private String username = "lan";

    @JsonView(Views.Admin.class)
    private String email = "lan@example.com";

    private String internalNote = "private note";

    // Getters and setters.
}
```

Testing with default inclusion enabled:

```java
@Test
void unannotatedPropertyIsIncludedByDefault() throws Exception {
    ObjectMapper mapper = new ObjectMapper();
    UserViewDto dto = new UserViewDto();

    JsonNode json = mapper.readTree(
        mapper.writerWithView(Views.Public.class)
            .writeValueAsString(dto)
    );

    assertTrue(json.has("username"));
    assertFalse(json.has("email"));
    assertTrue(json.has("internalNote"));
}
```

Testing with default inclusion disabled:

```java
@Test
void unannotatedPropertyIsExcludedWhenDefaultInclusionIsDisabled()
        throws Exception {
    ObjectMapper mapper = JsonMapper.builder()
        .disable(MapperFeature.DEFAULT_VIEW_INCLUSION)
        .build();

    UserViewDto dto = new UserViewDto();

    JsonNode json = mapper.readTree(
        mapper.writerWithView(Views.Public.class)
            .writeValueAsString(dto)
    );

    assertTrue(json.has("username"));
    assertFalse(json.has("email"));
    assertFalse(json.has("internalNote"));
}
```

Testing view inheritance:

```java
@Test
void adminViewIncludesPropertiesFromParentView() throws Exception {
    ObjectMapper mapper = JsonMapper.builder()
        .disable(MapperFeature.DEFAULT_VIEW_INCLUSION)
        .build();

    UserViewDto dto = new UserViewDto();

    JsonNode json = mapper.readTree(
        mapper.writerWithView(Views.Admin.class)
            .writeValueAsString(dto)
    );

    assertTrue(json.has("username"));
    assertTrue(json.has("email"));
    assertFalse(json.has("internalNote"));
}
```

Comparing JSON as `JsonNode` keeps tests focused on present properties without depending on field order or whitespace. In Spring Boot, add MVC tests against real endpoints to confirm controller annotations and the auto-configured mapper work together properly.

## 13. Common Mistakes

### Adding @JsonView Yet Unannotated Fields Still Appear

The cause is usually that `MapperFeature.DEFAULT_VIEW_INCLUSION` is still enabled. Disable this feature in mapper configuration if only view-annotated properties should appear when a view is active.

### Disabling DEFAULT_VIEW_INCLUSION Yet Endpoints Do Not Activate a View

The feature only takes effect when a view is active. If a controller lacks `@JsonView` and the writer does not call `withView`, Jackson does not apply view filtering as an allowlist.

### Thinking @JsonView Is Authorization

Views only shape JSON. Authorization must be checked before the use case returns data. Never let clients pick arbitrary views.

### Sharing Entities Across Every Response

Entities may contain internal fields or persistence relationships. Using contract-specific DTOs prevents accidental data leaks and reduces coupling to database structure.

### Toggling Mapper Features per Request

Shared mappers must not be mutated during request handling. Configure features at startup; select views via writers or endpoint annotations.

### Confusing DEFAULT_VIEW_INCLUSION with NON_NULL

These two settings answer different questions. One decides whether a property belongs to an active view; the other decides whether a value is written based on inclusion policy.

### Expecting View-Annotated Fields to Be Hidden When No View Is Active

Do not use annotations as a default hiding mechanism. If a field must never appear in general output, design dedicated DTOs or explicit ignore rules.

## 14. Process for Designing Safe JSON Views

When using JSON Views for a group of endpoints:

1. Identify the actual output contracts, such as public, internal, and admin.
2. Create simple view markers; only use inheritance when a child view genuinely includes the entire parent view.
3. Explicitly mark properties permitted in each view.
4. Decide explicitly whether unannotated properties should be included.
5. If an allowlist is required, set `MapperFeature.DEFAULT_VIEW_INCLUSION` to `false` before the mapper is used.
6. Select views on `ObjectWriter` or Spring MVC endpoints; do not let clients pick view classes arbitrarily.
7. Keep sensitive data out of response DTOs; check permissions at the application layer.
8. Test parent views, child views, unannotated properties, and endpoints without active views.
9. Verify configuration on the actual mapper/converter in the application environment.
10. When adding new properties, require developers to explicitly decide which view each property belongs to.

## 15. Quick Reference Table

| Question | Answer |
|---|---|
| Which feature controls properties without `@JsonView`? | `MapperFeature.DEFAULT_VIEW_INCLUSION` |
| What is its default? | Enabled in default Jackson Databind |
| When enabled and a view is active? | Unannotated properties are included in every view |
| When disabled and a view is active? | Unannotated properties are excluded from the view |
| Does disabling it hide properties when no view is active? | No; view filtering only takes effect when a view is active |
| How to select a view for a single serialization? | `ObjectWriter.withView(...)` or `writerWithView(...)` |
| Configuration in Spring Boot? | `spring.jackson.mapper.default-view-inclusion=false` |
| Does the feature affect deserialization? | Yes, when a view is activated for reading |
| Do JSON Views replace authorization? | No |
| Best way to protect sensitive fields? | Keep them out of response DTOs; check permissions at the application layer |

## 16. Conclusion

When Jackson serializes with an active JSON View, properties without `@JsonView` are still included by default because `MapperFeature.DEFAULT_VIEW_INCLUSION` is enabled. If your goal is to return only fields explicitly marked for the view, disable this feature in mapper configuration before the mapper is used. Then explicitly select views with `ObjectWriter` or Spring MVC controller integration.

Test view-annotated properties, unannotated properties, inheritance relationships, and endpoints without active views separately. In web applications, verify that the mapper actually used by the framework has the right configuration. JSON Views help shape responses but are not an authorization boundary; sensitive data should stay out of response DTOs, and access permissions must be enforced at the application layer.
