# Dynamic Property Filtering with JsonFilter

An API often needs to return the same Java object to different user groups or for different purposes. For example, a user list page only needs the ID and name; a detail page needs the email and status too; an internal endpoint might need technical metadata. Creating a separate DTO for every field combination can rapidly increase model and mapping count. Mutating POJOs per request can cause serialization configurations to interfere across requests.

Jackson provides a property filter mechanism to select properties at serialization time. The JsonFilter annotation marks a type or property to be filtered; FilterProvider supplies the filter with the matching ID; SimpleBeanPropertyFilter supports common include/exclude policies. When filters need to vary per request, you can create a separate ObjectWriter for that write operation or use MappingJacksonValue in Spring MVC.

JsonFilter is a tool for controlling output representation. It does not replace authorization, does not filter data during deserialization, and should not be the sole protection layer for sensitive information. Understand filter scope, how filter IDs are attached, and how writers are configured so every response receives the right set of properties.

## 1. When Is Dynamic Property Filtering Needed?

Suppose a model has many properties:

```java
public class User {
    private String id;
    private String username;
    private String displayName;
    private String email;
    private boolean active;
    private String internalNote;

    // Constructors, getters and setters
}
```

Different responses may need different sets of fields:

| Context | Fields Needed |
|---|---|
| Public listing | id, displayName |
| Profile page | id, username, displayName, email |
| Admin table | Admin fields permitted for display |
| Compact log or event | A small field set without private content |

You can write multiple DTOs, use JsonView, or use filters. JsonFilter fits when the set of properties to serialize is decided dynamically when writing JSON, such as by endpoint, client field selection, or a response mode.

If each representation has a different structure and business rules, separate DTOs are still usually clearer. Filters are useful when the same object has several presentation variants that mainly differ in keeping or omitting properties.

## 2. Three Components of JsonFilter

A basic configuration has three parts:

1. JsonFilter("filter-id") attaches a filter ID to the bean.
2. FilterProvider maps that ID to a PropertyFilter.
3. ObjectWriter or the JSON writing mechanism receives the FilterProvider.

Example:

```java
import com.fasterxml.jackson.annotation.JsonFilter;

@JsonFilter("userFields")
public class User {
    private String id;
    private String username;
    private String email;
    private boolean active;

    // Getters and setters
}
```

When serializing, Jackson sees that the bean has the filter ID userFields. The filter provider must contain a filter with that exact ID:

```java
FilterProvider filters = new SimpleFilterProvider()
    .addFilter(
        "userFields",
        SimpleBeanPropertyFilter.filterOutAllExcept("id", "username")
    );

String json = mapper.writer(filters).writeValueAsString(user);
```

The output contains only id and username:

```json
{
  "id": "u-17",
  "username": "an"
}
```

The filter name in the annotation and the name registered in the provider must match exactly. Otherwise, Jackson cannot find the matching filter and may throw an error during serialization.

## 3. Using SimpleBeanPropertyFilter to Include or Exclude

Jackson provides SimpleBeanPropertyFilter to build filters by property name without writing custom token logic.

### 3.1. Keeping Only an Allowed List of Fields

filterOutAllExcept(...) keeps listed properties and omits the rest:

```java
PropertyFilter publicFields =
    SimpleBeanPropertyFilter.filterOutAllExcept(
        "id",
        "displayName"
    );
```

This is an allowlist approach. When a new field is added to the model, that field does not automatically appear in responses until added to the allowed list. For public responses, allowlists are usually easier to control than denylists.

### 3.2. Excluding a List of Fields

serializeAllExcept(...) keeps other properties and excludes those listed:

```java
PropertyFilter withoutPrivateFields =
    SimpleBeanPropertyFilter.serializeAllExcept(
        "passwordHash",
        "internalNote"
    );
```

This is a denylist approach. When a model gains a new sensitive field, that field can be serialized unless added to the exclusion list. Therefore, denylists require careful update and testing processes.

### 3.3. Registering a Filter

```java
FilterProvider provider = new SimpleFilterProvider()
    .addFilter("userFields", publicFields);

String json = mapper.writer(provider).writeValueAsString(user);
```

A Set<String> can be used to build the list from configuration:

```java
Set<String> allowed = Set.of("id", "displayName", "active");

PropertyFilter filter =
    SimpleBeanPropertyFilter.filterOutAllExcept(allowed);
```

SimpleBeanPropertyFilter operates on properties Jackson has discovered for the bean. Names in the allowlist/denylist are JSON property names after applying naming strategies and renaming annotations, not necessarily identical to Java field names. If JsonProperty("user_name") is used, the filter usually needs to reference the property name Jackson recognizes, user_name.

## 4. Serializing the Same Object with Multiple Filters

One benefit of filters is not needing to modify the object before serialization. You can create multiple writers with different policies:

```java
FilterProvider summaryFilters = new SimpleFilterProvider()
    .addFilter(
        "userFields",
        SimpleBeanPropertyFilter.filterOutAllExcept("id", "displayName")
    );

FilterProvider detailFilters = new SimpleFilterProvider()
    .addFilter(
        "userFields",
        SimpleBeanPropertyFilter.filterOutAllExcept(
            "id", "username", "displayName", "email", "active"
        )
    );

ObjectWriter summaryWriter = mapper.writer(summaryFilters);
ObjectWriter detailWriter = mapper.writer(detailFilters);

String summaryJson = summaryWriter.writeValueAsString(user);
String detailJson = detailWriter.writeValueAsString(user);
```

Both writes use the same object yet produce different representations. Filters do not delete fields from the Java object; calling the second writer can still write fields omitted by the first writer.

ObjectWriter is an immutable write configuration object and can be reused after creation. This is the appropriate way to keep configurations per representation without mutating a shared ObjectMapper.

## 5. Dynamic Configuration per Request

In an API, a client or controller may select a display mode. Do not mutate the filter provider on a global mapper per request. Concurrent requests can accidentally use each other's settings if a shared mapper is mutated.

Instead, create a new provider/writer per write operation or use a fixed set of pre-created writers.

Example service accepting a validated set of fields:

```java
public String serializeUser(
        ObjectMapper mapper,
        User user,
        Set<String> allowedFields) throws JsonProcessingException {

    PropertyFilter filter =
        SimpleBeanPropertyFilter.filterOutAllExcept(allowedFields);

    FilterProvider provider = new SimpleFilterProvider()
        .addFilter("userFields", filter);

    ObjectWriter writer = mapper.writer(provider);
    return writer.writeValueAsString(user);
}
```

Here, the allowedFields input must be validated before being passed into the service. Do not let clients arbitrarily choose any property of a domain object, because sensitive field names could be requested directly.

### 5.1. Using Profiles Instead of Letting Clients Pick Property Names

A safer design is having clients pick from constrained profiles:

```java
public enum UserRepresentation {
    SUMMARY,
    DETAIL,
    ADMIN
}
```

The service maps profiles to server-defined allowlists:

```java
private static final Map<UserRepresentation, Set<String>> FIELDS =
    Map.of(
        UserRepresentation.SUMMARY,
        Set.of("id", "displayName"),
        UserRepresentation.DETAIL,
        Set.of("id", "username", "displayName", "email", "active"),
        UserRepresentation.ADMIN,
        Set.of("id", "username", "displayName", "email", "active")
    );
```

This example only illustrates the structure. In a real system, the ADMIN profile must be checked for authorization in the service/controller before selecting the filter. If the caller lacks permission, do not select an admin profile merely because the client requested it.

### 5.2. Handling Non-Existent Field Names

An allowlist may contain a name that is not a property of the bean. A simple filter will not automatically report that the client requested a non-existent field; that field simply does not appear in the output. If the API wants to return an error for invalid field names, validate the requested list against server-managed metadata/schemas before serializing.

Do not use arbitrary reflection across the whole object graph to determine readable fields. Jackson can use getters, mix-ins, naming strategies, JsonProperty, virtual properties, or custom serializers. If field list validation is needed, use appropriate Jackson metadata or restrict choices to static profiles.

## 6. Filters for Nested Objects

Filters attach to a bean type. If an object contains a nested bean, properties of the parent object and properties of the child bean are at two different levels.

Example:

```java
@JsonFilter("userFields")
public class User {
    private String id;
    private String displayName;
    private Address address;
    // Getters and setters
}

@JsonFilter("addressFields")
public class Address {
    private String city;
    private String street;
    private String postalCode;
    // Getters and setters
}
```

The provider can register filters for both IDs:

```java
FilterProvider filters = new SimpleFilterProvider()
    .addFilter(
        "userFields",
        SimpleBeanPropertyFilter.filterOutAllExcept(
            "id", "displayName", "address"
        )
    )
    .addFilter(
        "addressFields",
        SimpleBeanPropertyFilter.filterOutAllExcept("city")
    );

String json = mapper.writer(filters).writeValueAsString(user);
```

The result can include address while keeping only city inside:

```json
{
  "id": "u-17",
  "displayName": "An",
  "address": {
    "city": "Ho Chi Minh City"
  }
}
```

If the parent bean's filter excludes address, the entire property is omitted; the child bean's filter no longer has an opportunity to run for this property. If address is kept, the child bean's serializer uses its own filter ID if the child type has JsonFilter attached.

An object graph can contain multiple bean types. Every type with its own filter ID needs to be registered in the provider used for that serialization. When a filter ID is missing, output may fail rather than silently skipping.

## 7. Handling Unregistered Filter IDs

SimpleFilterProvider can report an error by default when a serializer requests a filter ID that does not exist. This is usually good behavior in strict environments because it catches missing configurations.

Example:

```java
FilterProvider filters = new SimpleFilterProvider()
    .addFilter(
        "userFields",
        SimpleBeanPropertyFilter.filterOutAllExcept("id")
    )
    .setFailOnUnknownId(false);
```

setFailOnUnknownId(false) allows the provider not to throw an error on unknown IDs and instead fall back to the provider's default behavior. Think carefully before enabling this: if a bean has JsonFilter("addressFields") but the provider forgets to register that filter, fallback behavior may cause data to be written in an unintended way.

In APIs requiring strict output control, register all filter IDs and keep fail-fast enabled. Only use fallback intentionally when you know which filters might be absent and what default output is acceptable.

## 8. Using Mix-Ins When Source Classes Cannot Be Modified

It is not always possible to add JsonFilter directly to a model. The class may come from an external library or be shared with a module where Jackson annotation dependencies are unwanted.

You can use a mix-in:

```java
@JsonFilter("externalUserFields")
abstract class ExternalUserMixIn {
}

ObjectMapper mapper = new ObjectMapper();
mapper.addMixIn(ExternalUser.class, ExternalUserMixIn.class);
```

Then register the filter ID externalUserFields in FilterProvider as usual. Mix-ins let you add Jackson metadata without modifying the original class.

Register mix-ins when configuring the mapper, before it is used concurrently. Do not mutate mapper configuration between requests.

## 9. Custom PropertyFilter for Complex Rules

SimpleBeanPropertyFilter fits when decisions are based solely on property name. If other rules are needed, you can implement PropertyFilter.

Example custom filter inspecting the property writer:

```java
public final class ConditionalUserFilter extends SimpleBeanPropertyFilter {
    private final Set<String> allowed;

    public ConditionalUserFilter(Set<String> allowed) {
        this.allowed = Set.copyOf(allowed);
    }

    @Override
    public void serializeAsField(
            Object pojo,
            JsonGenerator gen,
            SerializerProvider provider,
            PropertyWriter writer) throws Exception {

        if (allowed.contains(writer.getName())) {
            writer.serializeAsField(pojo, gen, provider);
        } else if (!gen.canOmitFields()) {
            writer.serializeAsOmittedField(pojo, gen, provider);
        }
    }
}
```

Registration:

```java
FilterProvider filters = new SimpleFilterProvider()
    .addFilter(
        "userFields",
        new ConditionalUserFilter(Set.of("id", "displayName"))
    );
```

This is a basic example of a name-based filter. PropertyFilter also has an element-level property path to support special serializer structures; when implementing a real custom filter, follow the full contract of your Jackson version. In particular, do not invoke the property serializer twice and do not write field/value tokens yourself if delegating to PropertyWriter.

A custom filter can accept additional context via its constructor, but that context should be immutable data for a single serialization. Avoid keeping mutable request state in a singleton filter shared across threads.

## 10. How Does JsonFilter Differ from JsonView?

Jackson provides both JsonView and JsonFilter. Both mechanisms can produce multiple representations, but selection differs.

| Criterion | JsonView | JsonFilter |
|---|---|---|
| Field identification | Attaches view classes to properties | Filter decides by property name or custom logic |
| Selection at serialization | Selects a view class | Selects a FilterProvider |
| Best suited for | A few relatively fixed views | Dynamic field selection by request/profile |
| Configuration | Annotations on properties/classes and writer views | JsonFilter with filter ID/provider |
| Flexibility | Good for predefined view groups | Good for dynamic allowlists/denylists or custom rules |

If an API only has two stable representations such as PublicView and InternalView, JsonView may be easier to understand. If clients can request field subsets within a bounded allowlist, or the server filters by dynamic profiles, JsonFilter is usually a better fit.

Do not use filters just to replace DTOs in every case. When each representation has different validation, field names, nested structures, or semantics, separate DTOs make the contract clearer.

## 11. Integrating with Spring MVC Using MappingJacksonValue

In Spring MVC, you can attach a filter to a response using MappingJacksonValue. This is useful when a controller wants to return the same object while choosing filters based on endpoint or verified permissions.

Example:

```java
@GetMapping("/users/{id}/summary")
public MappingJacksonValue getSummary(@PathVariable String id) {
    User user = userService.findById(id);

    FilterProvider filters = new SimpleFilterProvider()
        .addFilter(
            "userFields",
            SimpleBeanPropertyFilter.filterOutAllExcept(
                "id", "displayName"
            )
        );

    MappingJacksonValue response = new MappingJacksonValue(user);
    response.setFilters(filters);
    return response;
}
```

Spring MVC uses a Jackson message converter to serialize this wrapper and applies the filter provider to the response. Ensure the application uses a compatible Jackson converter and the mapper has the required modules/configurations.

For profiles requiring admin permissions, check authorization before creating the filter:

```java
if (!authorizationService.canViewPrivateUserFields(currentUser)) {
    throw new AccessDeniedException("Not allowed to view private fields");
}
```

Only after permissions are verified should the controller/service select the representation containing email or internal fields. Filters only decide how JSON is written; they do not prove the caller has permission to view the data.

## 12. Where Filters Apply and Where They Do Not

Property filters control properties of beans serialized by Jackson. Keep these distinctions in mind:

- A parent bean's filter can exclude an entire nested property like address.
- A child bean's filter controls properties inside address, if the child bean also has a corresponding filter.
- A Map-typed property is normally treated as one property on the parent bean; a property-name filter can keep or omit the entire map.
- A bean filter does not automatically turn into a rule filtering individual keys inside a Map.
- Filters are not a mechanism for filtering scalar elements inside Lists or arrays.
- Filters do not control deserializing JSON into Java objects.

For example, if you want to keep a metadata property while outputting only certain keys of the map, SimpleBeanPropertyFilter on the parent bean is not enough to filter keys inside the map. Build a filtered output map, use a custom serializer for the appropriate map type, or design a dedicated DTO representation.

Similarly, if a List contains objects annotated with JsonFilter, each child object can be filtered according to its type. If the List contains Strings/numbers, there are no bean properties inside to filter.

## 13. Combining JsonFilter with JsonInclude and Naming Strategies

JsonFilter decides whether a property is included in output according to the filter. JsonInclude controls omitting values based on conditions such as null/empty. Both mechanisms can affect the same property:

```java
@JsonFilter("profileFields")
public class Profile {
    private String id;

    @JsonInclude(JsonInclude.Include.NON_NULL)
    private String nickname;
}
```

If the filter allows nickname but its value is null and inclusion is NON_NULL, the property can still be omitted due to the inclusion policy. If the filter excludes nickname, the property is omitted even when non-null.

Naming strategies and JsonProperty also affect the property names seen by filters. Example:

```java
public class Account {
    @JsonProperty("account_id")
    private String id;
}
```

When filtering by JSON name, use account_id instead of assuming the Java field name id. Write tests confirming filter names in output when DTOs use snake_case, aliases, or custom naming strategies.

## 14. Security When Using Filters

Field filtering is not equivalent to authorization. Important principles:

1. Do not let clients arbitrarily choose any property of an entity/domain model.
2. Verify permissions before choosing a filter profile.
3. Prefer allowlists for public responses.
4. Do not serialize secrets hoping a filter is always configured properly on every endpoint.
5. Separate DTOs for sensitive data or representations with different semantics.
6. Test that sensitive fields do not appear in each response profile.
7. Do not use setFailOnUnknownId(false) to hide missing filter configurations.
8. Do not mutate shared mappers/providers per request.

For example, if User holds a password hash, access token, or internal note, the safer approach is keeping those values out of public DTOs. Filters can be an additional presentation selection layer, but should never be the only barrier against data exposure.

## 15. Testing Filters

Test actual JSON output rather than only checking Java objects or property counts.

### 15.1. Allowlist Test

```java
@Test
void writesOnlyAllowedUserFields() throws Exception {
    User user = new User();
    user.setId("u-17");
    user.setUsername("an");
    user.setEmail("an@example.test");
    user.setActive(true);

    FilterProvider filters = new SimpleFilterProvider()
        .addFilter(
            "userFields",
            SimpleBeanPropertyFilter.filterOutAllExcept("id", "username")
        );

    String json = mapper.writer(filters).writeValueAsString(user);
    JsonNode tree = mapper.readTree(json);

    assertEquals("u-17", tree.path("id").asText());
    assertEquals("an", tree.path("username").asText());
    assertFalse(tree.has("email"));
    assertFalse(tree.has("active"));
}
```

### 15.2. Testing That Two Writers Do Not Affect Each Other

Create a summary writer and a detail writer, then serialize the same object in both call orders. Verify that summary always contains only summary fields and detail always contains detail fields. This test catches bugs if the application accidentally mutates shared configuration.

### 15.3. Testing Nested Filters

Create a User with an Address. Verify:

- If the parent filter excludes address, the entire address property disappears.
- If the parent filter keeps address and the child filter allows only city, other address fields do not appear.
- A provider missing the child bean's filter ID produces the chosen error or fallback behavior.

### 15.4. Testing Naming Strategies

If the application uses SNAKE_CASE or JsonProperty, confirm filters use the JSON property names. This test avoids situations where an allowlist uses Java field names and desired fields fail to appear.

### 15.5. Testing Access Control Separately from Filters

Test controllers/services to confirm unprivileged users cannot select profiles containing private fields. Serialization tests only prove the filter works; authorization tests prove the caller is allowed to receive that representation.

## 16. Complete Example: Summary and Detail Profiles

Model:

```java
@JsonFilter("customerFields")
public class Customer {
    private String id;
    private String name;
    private String email;
    private String phone;
    private String internalCode;

    // Getters and setters
}
```

Factory creating writers per profile:

```java
public final class CustomerWriters {
    private final ObjectMapper mapper;

    public CustomerWriters(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    public ObjectWriter summary() {
        return writerFor(Set.of("id", "name"));
    }

    public ObjectWriter detail() {
        return writerFor(Set.of("id", "name", "email", "phone"));
    }

    private ObjectWriter writerFor(Set<String> fields) {
        PropertyFilter filter =
            SimpleBeanPropertyFilter.filterOutAllExcept(fields);

        FilterProvider provider = new SimpleFilterProvider()
            .addFilter("customerFields", filter);

        return mapper.writer(provider);
    }
}
```

Usage:

```java
CustomerWriters writers = new CustomerWriters(mapper);

String summaryJson = writers.summary().writeValueAsString(customer);
String detailJson = writers.detail().writeValueAsString(customer);
```

internalCode is not in any allowlist and therefore does not appear. If an admin profile needs this field, add a separate writer method and only invoke it after authorization succeeds. In a real system, writers can be cached for fixed profiles instead of recreated every time; do not share a mutable provider across threads.

## 17. Common Mistakes

| Symptom | Common Cause | Resolution |
|---|---|---|
| Serialization reports filter ID not found | ID in JsonFilter is absent from provider | Register filters with matching IDs for every serialized bean. |
| Field missing despite being in allowlist | Using Java field name instead of JSON property name | Check JsonProperty and naming strategy. |
| One request affects another request's response | Mutating shared mapper/provider per request | Create dedicated providers/writers or use immutable writers. |
| Nested fields are not filtered | Filter attached only to parent bean | Attach filter IDs and register filters for child beans too. |
| Map still contains all keys | Filter only selects the map property at bean level | Filter the map separately or use a custom serializer/DTO. |
| Sensitive field leaked when filter is missing | Relying on denylists or uncontrolled fallbacks | Use allowlists, DTOs, and authorization. |
| Filter does not affect deserialization | Filter is a serialization mechanism | Use annotations/deserializers/validation on the read path. |
| New profile does not work | Filter not registered or allowlist not updated | Verify profile mapping and filter provider. |

## 18. Implementation Process

1. Identify the required representations and permitted fields for each representation.
2. Mark beans with JsonFilter using stable IDs; if classes cannot be modified, use mix-ins.
3. Build a FilterProvider containing filters for every ID appearing in the object graph.
4. Use allowlists with filterOutAllExcept to choose allowed fields; use serializeAllExcept when excluding specific known fields.
5. Create dedicated ObjectWriters per profile/request; do not mutate shared mappers while serving requests.
6. For nested beans, register separate filters for each type requiring filtering.
7. If Map keys or special nested data need filtering, use dedicated logic instead of expecting bean filters to handle every level.
8. Check permissions before selecting profiles with private data.
9. Test JSON output, nested filters, missing filter IDs, naming strategies, and two writers running independently.
10. Document profiles and public fields so clients know which representations are stable.

JsonFilter lets Jackson select properties flexibly at serialization time. When combining the right filter IDs, providers, and dedicated writers, the same object can produce multiple responses without changing the original data. Keep filtering policies clear in scope, prefer allowlists for public data, and rely on DTOs and authorization for security boundaries; that way, representation changes remain easy to control as the API evolves.
