# Separating Data Views with JsonView

A Java class can be used across multiple API contexts, yet each context should only expose a specific subset of properties. For example, a public screen only needs the user ID and name; an internal screen needs the email as well; an admin screen may also need an audit status. Creating a separate DTO for every context can quickly multiply data classes and duplicate common properties.

Jackson provides `@JsonView` to describe different views over the same Java model. The application declares view markers, attaches properties to one or more views, and selects a view when reading or writing JSON. This allows the same object to be serialized according to multiple different output contracts.

JsonView is a property filtering mechanism during databinding. It does not create object copies, does not alter Java state, and does not automatically become an authorization mechanism. The rest of this guide focuses on defining views, selecting views per operation, and handling common pitfalls.

## 1. What Problem Does JsonView Solve?

Suppose the application has a user model:

~~~java
public class User {
    private Long id;
    private String displayName;
    private String email;
    private String internalNote;

    // Constructor, getters, and setters
}
~~~

Different contexts may need different data:

| Context | Required Properties |
|---|---|
| Public page | id, displayName |
| Internal area | id, displayName, email |
| Admin tools | id, displayName, email, internalNote |

If the entire User is always written, public APIs risk returning internal properties. If separate PublicUser, InternalUser, and AdminUser classes are created, the application has to maintain multiple classes with nearly identical structures.

With JsonView, you can attach each property to the appropriate view and choose the view at serialization time:

~~~java
String json = mapper
    .writerWithView(Views.Public.class)
    .writeValueAsString(user);
~~~

Jackson writes only the properties permitted in the active view, according to the mapper's view inclusion policy.

## 2. Declaring View Markers

Views are typically empty interfaces or classes used solely as labels. They hold no data and do not need to be instantiated.

~~~java
public final class Views {
    private Views() {
    }

    public interface Public {
    }

    public interface Internal extends Public {
    }

    public interface Admin extends Internal {
    }
}
~~~

In this example, views are organized via an inheritance hierarchy:

~~~text
Public
  ▲
  │ extends
Internal
  ▲
  │ extends
Admin
~~~

Internal extends Public, and Admin extends Internal. Thus, the internal view includes properties intended for Public plus properties specific to Internal; the Admin view includes both previous groups plus the Admin group.

View inheritance expresses the relationship "a broader view includes the properties of the base view". If views are completely independent, you can declare interfaces that do not extend each other.

## 3. Attaching Properties to Views with JsonView

JsonView accepts one or more view classes. You can place the annotation on a field, getter, setter, or suitable creator element. The example below places annotations on fields:

~~~java
import com.fasterxml.jackson.annotation.JsonView;

public class User {
    @JsonView(Views.Public.class)
    private Long id;

    @JsonView(Views.Public.class)
    private String displayName;

    @JsonView(Views.Internal.class)
    private String email;

    @JsonView(Views.Admin.class)
    private String internalNote;

    public User() {
    }

    public User(Long id, String displayName, String email,
                String internalNote) {
        this.id = id;
        this.displayName = displayName;
        this.email = email;
        this.internalNote = internalNote;
    }

    public Long getId() {
        return id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public String getEmail() {
        return email;
    }

    public String getInternalNote() {
        return internalNote;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public void setInternalNote(String internalNote) {
        this.internalNote = internalNote;
    }
}
~~~

Jackson merges property metadata discovered from fields, getters, setters, and related members into logical properties. To avoid confusing configurations, place annotations consistently and do not assign conflicting views on different members of the same property.

With the declared views:

- id and displayName belong to Public.
- email belongs to Internal.
- internalNote belongs to Admin.

Because Internal extends Public, when Internal is selected, Jackson also includes id and displayName. When Admin is selected, Jackson includes all three groups.

## 4. Selecting a View During Serialization with ObjectWriter

ObjectMapper creates a view-aware ObjectWriter using writerWithView(Class<?>). This writer retains its configuration for write operations and can be reused:

~~~java
ObjectMapper mapper = new ObjectMapper();

User user = new User(
    12L,
    "Mai Nguyen",
    "mai@example.com",
    "Account needs review"
);

String publicJson = mapper
    .writerWithView(Views.Public.class)
    .writeValueAsString(user);

String internalJson = mapper
    .writerWithView(Views.Internal.class)
    .writeValueAsString(user);

String adminJson = mapper
    .writerWithView(Views.Admin.class)
    .writeValueAsString(user);
~~~

With strict view inclusion configured, the results look like:

~~~json
{
  "id": 12,
  "displayName": "Mai Nguyen"
}
~~~

This is the result for the Public view.

~~~json
{
  "id": 12,
  "displayName": "Mai Nguyen",
  "email": "mai@example.com"
}
~~~

This is the result for the Internal view.

~~~json
{
  "id": 12,
  "displayName": "Mai Nguyen",
  "email": "mai@example.com",
  "internalNote": "Account needs review"
}
~~~

This is the result for the Admin view.

The JSON snippets illustrate the selected property sets. Actual property order depends on property discovery order and serialization configuration; clients should not rely on field ordering in a JSON object.

## 5. Selecting a View During Deserialization with ObjectReader

JsonView can also restrict which properties are accepted when reading JSON. Use readerWithView(Class<?>) to create a view-aware reader:

~~~java
ObjectReader publicReader = mapper
    .readerWithView(Views.Public.class)
    .forType(User.class);

User user = publicReader.readValue(json);
~~~

Example input JSON:

~~~json
{
  "id": 12,
  "displayName": "Mai Nguyen",
  "email": "mai@example.com",
  "internalNote": "private"
}
~~~

If the active view is Public and strict view inclusion is configured, properties belonging only to Internal or Admin will not be assigned through that view. Properties marked with Public are still read.

Different views can be used for different input flows:

~~~java
User publicInput = mapper
    .readerWithView(Views.Public.class)
    .forType(User.class)
    .readValue(json);

User internalInput = mapper
    .readerWithView(Views.Internal.class)
    .forType(User.class)
    .readValue(json);
~~~

This is useful when one data type is used for multiple request types, yet each flow is only allowed to update a subset of properties. However, remember that views control databinding; rules on who is allowed to update data must still be enforced at the application's authentication and authorization layer.

## 6. View Behavior When No Active View Is Set

JsonView only filters when the databinding operation has an active view. If writeValueAsString() is called directly without selecting a view, Jackson normally writes properties as a standard serialization; the annotation does not hide fields automatically.

~~~java
String json = mapper.writeValueAsString(user);
~~~

The call above is not equivalent to:

~~~java
String json = mapper
    .writerWithView(Views.Public.class)
    .writeValueAsString(user);
~~~

Pay special attention to this when the same class is returned from multiple endpoints. If a public endpoint forgets to select a view, properties may appear under default serialization.

## 7. DEFAULT_VIEW_INCLUSION

A property without JsonView can either be included in all active views or excluded from them, depending on MapperFeature.DEFAULT_VIEW_INCLUSION.

In standalone Jackson Databind configurations, this feature is typically enabled by default. When enabled, properties without a view declaration are still treated as belonging to every view. When disabled, properties without a view annotation are excluded from operations with an active view.

It can be configured as:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .disable(MapperFeature.DEFAULT_VIEW_INCLUSION)
    .build();
~~~

Or on an already created mapper:

~~~java
mapper.disable(MapperFeature.DEFAULT_VIEW_INCLUSION);
~~~

Example adding a property without a view:

~~~java
public class User {
    @JsonView(Views.Public.class)
    private Long id;

    private String legacyCode;
}
~~~

When writing with the Public view:

- If DEFAULT_VIEW_INCLUSION is enabled, legacyCode may appear despite having no JsonView.
- If DEFAULT_VIEW_INCLUSION is disabled, legacyCode is excluded from operations with an active view.

Some frameworks, such as an application's auto-configured ObjectMapper, may change the default value. Do not assume standalone Jackson defaults; inspect the actual mapper injected into the application.

For API contracts requiring tight field control, it is usually advisable to disable DEFAULT_VIEW_INCLUSION and explicitly mark properties allowed in each view.

## 8. Combining Multiple Views on One Property

A property can appear in multiple independent views by passing multiple classes to JsonView:

~~~java
public class Report {
    @JsonView({Views.Public.class, AuditView.class})
    private String reportTitle;

    @JsonView(AuditView.class)
    private String auditId;

    @JsonView(Views.Public.class)
    private String summary;
}

public interface AuditView {
}
~~~

reportTitle is marked for both Public and AuditView. auditId is only for AuditView, and summary is only for Public.

A single active view does not automatically mean the union of all independent views. If you need a view combining multiple views without an inheritance relationship, create a composite view:

~~~java
public interface PublicAuditView
        extends Views.Public, AuditView {
}
~~~

Then select the composite view:

~~~java
String json = mapper
    .writerWithView(PublicAuditView.class)
    .writeValueAsString(report);
~~~

Interface inheritance lets the composite view include the property groups marked for its parent views.

## 9. View Inheritance and Inclusion Relationships

View inheritance should be designed in the direction from less information to more information:

~~~java
public interface BasicView {
}

public interface StaffView extends BasicView {
}

public interface SupervisorView extends StaffView {
}
~~~

Properties:

~~~java
public class Employee {
    @JsonView(BasicView.class)
    private String name;

    @JsonView(StaffView.class)
    private String workEmail;

    @JsonView(SupervisorView.class)
    private BigDecimal salary;
}
~~~

Results based on view relationships:

| Active view | Properties that may appear |
|---|---|
| BasicView | name |
| StaffView | name, workEmail |
| SupervisorView | name, workEmail, salary |

Do not invert the inheritance hierarchy. If BasicView extended SupervisorView, the basic view would carry sensitive properties from the higher-level view, contradicting the meaning of its name.

## 10. Applying Views to Nested Objects

The active view is propagated down to nested beans during serialization. Properties of child objects are also filtered according to view annotations on the child class itself.

~~~java
public class Address {
    @JsonView(Views.Public.class)
    private String city;

    @JsonView(Views.Internal.class)
    private String street;

    @JsonView(Views.Admin.class)
    private String accessNote;
}

public class UserProfile {
    @JsonView(Views.Public.class)
    private String displayName;

    @JsonView(Views.Public.class)
    private Address address;
}
~~~

When writing UserProfile with the Public view, address is included and fields inside Address are also filtered by the Public view. When writing with the Internal view, city and street can appear because Internal extends Public.

Another distinction to make is that the annotation on the address property controls whether the address property itself is included in the view. Annotations on city, street, and accessNote control the fields inside the Address object. If address does not belong to the active view, Jackson will not output that branch even if child fields have matching views.

## 11. Views in Collections and Arrays

Collections often hold beans with their own properties. When serializing a collection with an active view, Jackson applies that view to each bean element:

~~~java
public class TeamResponse {
    @JsonView(Views.Public.class)
    private List<User> members;
}
~~~

Write example:

~~~java
String json = mapper
    .writerWithView(Views.Public.class)
    .writeValueAsString(teamResponse);
~~~

The members property is included according to TeamResponse's view. Each User in the list continues to be filtered by the User class's view annotations. The same rule applies to arrays and nested collections.

For Map<String, User>, the bean's Map property is subject to view filtering as a property; User values are beans, so the view can also apply to each User's properties. Dynamic Map keys are not bean properties with individual JsonView annotations. If certain entries need to be hidden based on permissions, filter the Map in the business layer or use an appropriate structured type.

## 12. Views on Getters, Setters, and Creators

Jackson can detect properties from fields, getters, setters, or constructors/factories. JsonView can be placed on these members to describe the property's view.

Example attaching a view on getters:

~~~java
public class Account {
    private String username;
    private String password;

    @JsonView(Views.Public.class)
    public String getUsername() {
        return username;
    }

    public void setUsername(String username) {
        this.username = username;
    }

    @JsonView(Views.Internal.class)
    public String getPassword() {
        return password;
    }

    public void setPassword(String password) {
        this.password = password;
    }
}
~~~

Annotation placement and how Jackson merges metadata can affect the logical property. When using getters for serialization and setters/creators for deserialization, verify that annotations are recognized as intended in both directions. A maintainable approach is to place annotations in one consistent location on the property and write tests for both serialization and deserialization.

For immutable constructors, JsonCreator, JsonProperty, and JsonView can be combined on parameters:

~~~java
public class UserCommand {
    private final String displayName;
    private final String internalCode;

    @JsonCreator
    public UserCommand(
            @JsonProperty("displayName")
            @JsonView(Views.Public.class)
            String displayName,
            @JsonProperty("internalCode")
            @JsonView(Views.Internal.class)
            String internalCode) {
        this.displayName = displayName;
        this.internalCode = internalCode;
    }

    public String getDisplayName() {
        return displayName;
    }

    public String getInternalCode() {
        return internalCode;
    }
}
~~~

When using creator properties in a project, check the Jackson version and actual constructor metadata. If annotations on parameters are not recognized due to configuration or compilation settings, place views on the corresponding fields/properties under a consistent convention.

## 13. JsonView in Spring MVC

Spring MVC supports selecting response views via JsonView on handler methods. Example:

~~~java
@RestController
@RequestMapping("/users")
public class UserController {

    @GetMapping("/{id}")
    @JsonView(Views.Public.class)
    public User getPublicUser(@PathVariable Long id) {
        return userService.findById(id);
    }

    @GetMapping("/{id}/internal")
    @JsonView(Views.Internal.class)
    public User getInternalUser(@PathVariable Long id) {
        return userService.findById(id);
    }
}
~~~

Spring uses the declared view to instruct Jackson when serializing the response. Exact configuration and support depend on the Spring Framework/Spring Boot version and message converter in use.

Note two annotations share the name JsonView but belong to different packages: on DTO fields/properties use com.fasterxml.jackson.annotation.JsonView; on Spring MVC handler methods or request body parameters use org.springframework.web.bind.annotation.JsonView. When integrating, import the right annotation for the usage site.

For request bodies, Spring MVC can also combine JsonView on RequestBody parameters in supported versions:

~~~java
@PostMapping
public User create(
        @RequestBody
        @JsonView(Views.Public.class)
        UserCommand command) {
    return userService.create(command);
}
~~~

If you want to control the view explicitly at the message conversion layer, Spring provides MappingJacksonValue:

~~~java
MappingJacksonValue response = new MappingJacksonValue(user);
response.setSerializationView(Views.Public.class);
return response;
~~~

MappingJacksonValue is useful when the view is decided dynamically in the controller or response processing layer. Do not assume every return value type automatically picks up views; check how the application's converter handles responses.

## 14. Using ObjectWriter and ObjectReader Instead of Mutating Shared Mappers

ObjectMapper is typically configured once and reused. When multiple views are needed, create corresponding writers/readers:

~~~java
ObjectWriter publicWriter = mapper.writerWithView(Views.Public.class);
ObjectWriter internalWriter = mapper.writerWithView(Views.Internal.class);

ObjectReader publicReader = mapper
    .readerWithView(Views.Public.class)
    .forType(User.class);
~~~

Writer/reader objects hold immutable configuration for the operation. They can be stored and reused when types and views are fixed.

Do not change view configurations or core features on an ObjectMapper used concurrently by multiple requests. Creating separate writers/readers gives each operation a clear view without altering shared mapper state.

## 15. How Do JsonView and JsonFilter Differ?

JsonView and JsonFilter can both alter the set of serialized properties, but they describe rules differently:

| Criterion | JsonView | JsonFilter |
|---|---|---|
| Declaration | Attaches properties to view markers | Attaches a filter ID to a type/property |
| Selection | Selects an active view when reading/writing | Registers a filter provider when serializing |
| Rules | Static, expressed via annotations and inheritance | Can be dynamic per request or condition |
| Best suited for | Predefined field sets like public/internal/admin | Flexible field filtering by config or user |

JsonFilter example:

~~~java
@JsonFilter("userFilter")
public class FilteredUser {
    public Long id;
    public String name;
    public String email;
}
~~~

~~~java
SimpleBeanPropertyFilter filter =
    SimpleBeanPropertyFilter.filterOutAllExcept("id", "name");

FilterProvider filters = new SimpleFilterProvider()
    .addFilter("userFilter", filter);

String json = mapper.writer(filters).writeValueAsString(user);
~~~

JsonView fits well when views are known upfront and rarely change. JsonFilter fits well when the set of selected fields is determined dynamically. Both mechanisms can coexist in a system, but establish clear conventions to avoid confusion when both affect the same type.

## 16. JsonView Does Not Replace Authorization or Data Protection

JsonView only affects how Jackson reads/writes according to the active view. It does not check whether the caller is authorized to use that view.

Example:

~~~java
String json = mapper.writeValueAsString(user);
~~~

If default serialization is called, properties can be written without a view. If an internal endpoint accidentally selects the Admin view for an unprivileged user, JsonView does not block the request.

Therefore:

- Controllers/services must authenticate identity and check permissions before selecting a view.
- Do not select a sensitive view solely from a client-supplied parameter without checking permissions.
- Other data output paths such as logs, message queues, caches, or exports also need their own policies.
- For strictly protected secret data, consider separate DTOs or explicit mappings for public responses.
- Write tests ensuring public endpoints always use the right view or DTO.

Views help define data representations; authorization decides who is permitted to access those representations. These two responsibilities must be designed separately.

## 17. Limitations to Understand

JsonView operates at the Jackson bean property level. It does not automatically turn every Java structure into a general-purpose projection system.

Common limitations:

- Does not automatically filter dynamic keys inside a Map via per-key annotations.
- Does not replace input data validation.
- Does not check caller permissions automatically.
- Does not guarantee every endpoint uses a view; the caller must select the active view.
- Does not modify Java object state after serialization.
- Does not normalize data or transform property values.
- Does not solve cases where a property needs different values per user; those require business logic or separate DTOs/mappings.

If each view has a very different structure, many computed fields, or complex display rules, separate response DTOs are usually easier to understand than cramming too many conditions into annotations.

## 18. Checking the Impact of DEFAULT_VIEW_INCLUSION

Because this feature can significantly change results, test both view-annotated fields and unannotated fields.

~~~java
public class Profile {
    @JsonView(Views.Public.class)
    private String displayName;

    private String legacyField;
}
~~~

Create two mappers with different policies:

~~~java
ObjectMapper inclusiveMapper = new ObjectMapper();

ObjectMapper strictMapper = JsonMapper.builder()
    .disable(MapperFeature.DEFAULT_VIEW_INCLUSION)
    .build();
~~~

Write the same object:

~~~java
String inclusiveJson = inclusiveMapper
    .writerWithView(Views.Public.class)
    .writeValueAsString(profile);

String strictJson = strictMapper
    .writerWithView(Views.Public.class)
    .writeValueAsString(profile);
~~~

On the inclusive mapper, legacyField can be included because no view is specified and default inclusion is enabled. On the strict mapper, legacyField is excluded from operations with an active view.

When configuring a framework, check the feature value on the actual ObjectMapper. An auto-configured mapper may differ from one created with new ObjectMapper().

## 19. Testing Serialization per View

JUnit can verify that each view outputs only the expected fields:

~~~java
class UserJsonViewTest {

    private final ObjectMapper mapper = JsonMapper.builder()
        .disable(MapperFeature.DEFAULT_VIEW_INCLUSION)
        .build();

    private final User user = new User(
        12L,
        "Mai Nguyen",
        "mai@example.com",
        "internal"
    );

    @Test
    void publicViewContainsOnlyPublicProperties() throws Exception {
        String json = mapper
            .writerWithView(Views.Public.class)
            .writeValueAsString(user);

        JsonNode node = mapper.readTree(json);

        assertTrue(node.has("id"));
        assertTrue(node.has("displayName"));
        assertFalse(node.has("email"));
        assertFalse(node.has("internalNote"));
    }

    @Test
    void internalViewIncludesPublicAndInternalProperties() throws Exception {
        String json = mapper
            .writerWithView(Views.Internal.class)
            .writeValueAsString(user);

        JsonNode node = mapper.readTree(json);

        assertTrue(node.has("id"));
        assertTrue(node.has("displayName"));
        assertTrue(node.has("email"));
        assertFalse(node.has("internalNote"));
    }

    @Test
    void adminViewIncludesAllDeclaredProperties() throws Exception {
        String json = mapper
            .writerWithView(Views.Admin.class)
            .writeValueAsString(user);

        JsonNode node = mapper.readTree(json);

        assertTrue(node.has("id"));
        assertTrue(node.has("displayName"));
        assertTrue(node.has("email"));
        assertTrue(node.has("internalNote"));
    }
}
~~~

The tests use JsonNode to confirm field presence without depending on JSON field order. If the contract also requires specific values, you can check node.get("displayName").asText().

## 20. Testing Deserialization per View

Views on the read side need separate testing. Example:

~~~java
String json = """
    {
      "id": 12,
      "displayName": "Mai Nguyen",
      "email": "mai@example.com",
      "internalNote": "internal"
    }
    """;

User publicUser = mapper
    .readerWithView(Views.Public.class)
    .forType(User.class)
    .readValue(json);
~~~

With strict view inclusion, publicUser receives properties belonging to Public; email and internalNote are not assigned through the active view. Disallowed fields may keep their default values or initial values in the object.

You can assert:

~~~java
assertEquals(12L, publicUser.getId());
assertEquals("Mai Nguyen", publicUser.getDisplayName());
assertNull(publicUser.getEmail());
assertNull(publicUser.getInternalNote());
~~~

Exact results also depend on constructors, default values, setters, and mapper settings. If the class initializes email or internalNote to a non-null value, tests must reflect that behavior.

For request bodies, also check whether ignored fields should be treated as unauthorized updates. An API might need to reject out-of-view fields instead of silently ignoring them; if so, design dedicated validation or deserializers and test the behavior explicitly.

## 21. Common Mistakes When Using JsonView

| Symptom | Common Cause | Resolution |
|---|---|---|
| Internal fields still appear in public JSON | Serializing without selecting an active view | Use writerWithView or configure controller integration properly |
| Unannotated fields still appear | DEFAULT_VIEW_INCLUSION is enabled | Disable the feature if strict views are needed |
| Higher view misses fields from base view | View inheritance declared in wrong direction | Make the broader view extend the base view |
| Nested fields not filtered as expected | View only placed on parent property or child property metadata inconsistent | Check annotations on both parent object and child class |
| Request accepts unwanted fields | Not using readerWithView or framework not applying view as expected | Explicitly select reader view and verify integration |
| Some fields missing when using multiple views | Active view is not the intended composite view | Create a composite interface extending the required views |
| Sensitive data leaked in another endpoint | Endpoint uses default serialization or selects too broad a view | Verify permissions and select response contracts on every flow |
| Test results depend on environment | Framework-configured mapper differs from test mapper | Test with the actual mapper or configure features explicitly |

## 22. When to Use JsonView vs. Separate DTOs?

JsonView is useful when the same model has several simple views, property sets have inclusion relationships, and most data is shared.

Separate DTOs are usually better when:

- Each response has a substantially different structure.
- Some fields are computed or renamed depending on context.
- Endpoints have different validation and update rules.
- Tight control of sensitive data across system boundaries is required.
- Relationships between field sets cannot be expressed cleanly with view inheritance.

| Criterion | JsonView | Separate DTOs |
|---|---|---|
| Model reuse | High | May duplicate some structure |
| Class count | Fewer | More |
| Field set | Declared via annotations and views | Declared directly in the DTO |
| Transformation logic | Limited | Flexible |
| Response control | Depends on caller selecting a view | Explicit in the endpoint's return type |
| Fit for very different structures | Less convenient | Usually more suitable |

Do not force JsonView for every case just to reduce DTO count. The goal is to make JSON contracts clear and easy to control.

## 23. Complete Example with Public, Internal, and Admin

The following example combines view markers, DTO, ObjectWriter, and output verification:

~~~java
import com.fasterxml.jackson.annotation.JsonView;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.ObjectWriter;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.databind.MapperFeature;

public final class UserViewExample {

    private UserViewExample() {
    }

    public static final class Views {
        private Views() {
        }

        public interface Public {
        }

        public interface Internal extends Public {
        }

        public interface Admin extends Internal {
        }
    }

    public static class User {
        @JsonView(Views.Public.class)
        private Long id;

        @JsonView(Views.Public.class)
        private String displayName;

        @JsonView(Views.Internal.class)
        private String email;

        @JsonView(Views.Admin.class)
        private String internalNote;

        public User() {
        }

        public User(Long id, String displayName, String email,
                    String internalNote) {
            this.id = id;
            this.displayName = displayName;
            this.email = email;
            this.internalNote = internalNote;
        }

        public Long getId() {
            return id;
        }

        public String getDisplayName() {
            return displayName;
        }

        public String getEmail() {
            return email;
        }

        public String getInternalNote() {
            return internalNote;
        }

        public void setId(Long id) {
            this.id = id;
        }

        public void setDisplayName(String displayName) {
            this.displayName = displayName;
        }

        public void setEmail(String email) {
            this.email = email;
        }

        public void setInternalNote(String internalNote) {
            this.internalNote = internalNote;
        }
    }

    public static void main(String[] args) throws Exception {
        ObjectMapper mapper = JsonMapper.builder()
            .disable(MapperFeature.DEFAULT_VIEW_INCLUSION)
            .build();

        User user = new User(
            12L,
            "Mai Nguyen",
            "mai@example.com",
            "Account needs review"
        );

        ObjectWriter publicWriter =
            mapper.writerWithView(Views.Public.class);
        ObjectWriter internalWriter =
            mapper.writerWithView(Views.Internal.class);
        ObjectWriter adminWriter =
            mapper.writerWithView(Views.Admin.class);

        System.out.println(publicWriter.writeValueAsString(user));
        System.out.println(internalWriter.writeValueAsString(user));
        System.out.println(adminWriter.writeValueAsString(user));
    }
}
~~~

In this example:

1. View markers define three data tiers.
2. Inheritance makes Internal include Public, and Admin include Internal.
3. JsonView attaches each property to the appropriate tier.
4. DEFAULT_VIEW_INCLUSION is disabled so unannotated properties do not automatically appear in an active view.
5. Each ObjectWriter holds its own view without mutating the shared mapper.

## 24. Practical Principles

- Declare clear view markers, preferring empty interfaces.
- Design inheritance from less-informative views to more-informative views.
- Apply JsonView consistently on properties.
- Explicitly select the active view with ObjectWriter or ObjectReader.
- Check DEFAULT_VIEW_INCLUSION on the actual mapper.
- Test serialization and deserialization separately.
- Check nested objects, collections, and Maps.
- Use composite views when combining multiple independent views.
- Do not treat JsonView as an authentication or authorization mechanism.
- Use separate DTOs when structures or logic across responses differ significantly.

JsonView separates multiple perspectives on the same model by associating properties with view markers and selecting views per Jackson operation. When inheritance relationships, the DEFAULT_VIEW_INCLUSION policy, and view propagation across nested objects are well understood, an application can produce clearer JSON contracts while keeping a shared Java model. Controlling who is allowed to select which view remains the responsibility of the application layer.
