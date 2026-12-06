# Converting Identifiers to Objects via Converters in Spring Web Flow

## 1. The Problem: From Browser-Submitted Codes to Domain Objects

In a multi-step flow, forms often submit an identifier value as a string. For example, a hotel selection page submits HTL-1042, an account selection page submits ACC-8f31, or a shipping method page submits EXPRESS. Inside the flow's model, the application may prefer working with a Hotel, Account, or DeliveryMethod object instead of passing raw strings through every step.

This is the job of **type conversion**: converting a source value to a target type using a reusable rule. For domain identifiers, a converter can do more than syntax parsing—it can look up a data store to resolve HTL-1042 into a Hotel object.

Spring Web Flow (SWF) uses Spring's type conversion system during data binding. When a view-state binds a request parameter onto a model, Web Flow reads the string from the request, determines the target property's type, and asks ConversionService to convert the value. If a matching converter exists, the model receives the properly typed object. If conversion fails, binding records an error and the flow normally re-renders the view so the user can fix the input.

For example: BookingForm.hotel has type Hotel, while HTML submits the string HTL-1042. A converter/formatter looks up this code and returns the matching Hotel, allowing later steps to access bookingForm.hotel.name or pass the object to a business service.

After this lesson, you will be able to:

1. Explain where conversion happens during view-state binding.
2. Distinguish parsing an identifier into a value object from looking up an identifier into an entity.
3. Implement Converter<String, Hotel> and Formatter<Hotel> using modern Spring type conversion.
4. Register converters/formatters in the conversion service used by Spring MVC and Web Flow.
5. Configure flow-builder-services so the flow registry uses the right conversion service.
6. Declare a binder for bindable properties and handle blank, malformed, and missing inputs.
7. Account for authorization, transactions, performance, and entity lifecycles when converters perform lookups.
8. Write unit tests for converters and integration tests for flow form binding.

## 2. Conversion Steps from Request Parameter to Model

Suppose the view presents a list of hotels. The browser submits:

```text
hotel=HTL-1042
_eventId_continue=
```

Flow model:

```java
public class BookingForm {
    private Hotel hotel;

    public Hotel getHotel() {
        return hotel;
    }

    public void setHotel(Hotel hotel) {
        this.hotel = hotel;
    }
}
```

When the view-state binds the model, the high-level sequence proceeds as follows:

```mermaid
sequenceDiagram
    participant Browser as Browser
    participant View as Web Flow view
    participant Binder as Data binder
    participant CS as ConversionService
    participant Lookup as HotelLookupService
    participant Model as BookingForm
    Browser->>View: POST hotel=HTL-1042
    View->>Binder: Bind request parameters
    Binder->>CS: Convert String to Hotel
    CS->>Lookup: Find hotel by public ID
    Lookup-->>CS: Hotel
    CS-->>Binder: Hotel object
    Binder->>Model: setHotel(hotel)
    Binder-->>View: Binding successful
    View->>View: Validate model and process event
```

Key steps:

1. The browser sends only string data; it does not send a Java Hotel object.
2. The binder inspects the target property hotel and sees type Hotel.
3. Conversion service locates a converter/formatter capable of converting String to Hotel.
4. The converter normalizes and validates the code format, then calls the lookup service if needed.
5. The result is assigned onto the model.
6. If conversion or validation fails, the transition does not run as a valid submission; the view re-renders with binding/validation errors.

**Conversion and validation are related yet distinct.** Conversion answers “can this string become a value of type Hotel?”. Validation answers “is the bound value valid in the current business context?”, such as whether the hotel is still accepting bookings, belongs to the current tenant, or has available rooms.

## 3. Distinguishing Three Types of Identifier Conversion

Not every identifier needs a converter querying the database. Clarify the target type and responsibilities before writing code.

| Conversion type | Example | Work performed | When appropriate |
|---|---|---|---|
| String to ID type | HTL-1042 → HotelId | Parse, normalize, validate syntax | Form only needs to hold the identifier; service looks it up later. |
| String to entity | HTL-1042 → Hotel | Parse and look up data | View/model genuinely needs the entity or reference object. |
| String to enum/value | EXPRESS → DeliveryMode.EXPRESS | Map token to a fixed value set | Values form a finite domain with no data lookup needed. |

### 3.1. Converting to a Value Object First

If the model only needs to carry the identifier, use a dedicated ID type:

```java
public record HotelId(String value) {

    public HotelId {
        if (value == null || !value.matches("HTL-[A-Z0-9]{4,12}")) {
            throw new IllegalArgumentException("Invalid hotel code");
        }
    }
}
```

The converter only parses the string without hitting the database:

```java
import java.util.Locale;
import org.springframework.core.convert.converter.Converter;

public class StringToHotelIdConverter
        implements Converter<String, HotelId> {

    @Override
    public HotelId convert(String source) {
        if (source == null || source.isBlank()) {
            return null;
        }
        return new HotelId(source.trim().toUpperCase(Locale.ROOT));
    }
}
```

At the transition/service layer, the application loads the object and enforces permissions:

```java
Hotel hotel = hotelService.getBookableHotel(
        bookingForm.getHotelId(),
        currentUser.id()
);
```

The advantage is lightweight conversion—no database queries during binding and no placing entities into flow scope prematurely. This is often the best choice when a form merely selects an ID to hand off to a use case.

### 3.2. Converting Directly to an Entity

If the model genuinely needs a Hotel object, the converter can look it up via a service. The example below uses HotelLookupService to decouple query logic from the converter.

```java
public interface HotelLookupService {
    Optional<Hotel> findActiveByPublicId(String publicId);
}
```

One-way converter:

```java
import java.util.Locale;
import org.springframework.core.convert.converter.Converter;
import org.springframework.util.StringUtils;

public class StringToHotelConverter implements Converter<String, Hotel> {

    private final HotelLookupService hotelLookupService;

    public StringToHotelConverter(HotelLookupService hotelLookupService) {
        this.hotelLookupService = hotelLookupService;
    }

    @Override
    public Hotel convert(String source) {
        if (!StringUtils.hasText(source)) {
            return null;
        }

        String publicId = source.trim().toUpperCase(Locale.ROOT);
        if (!publicId.matches("HTL-[A-Z0-9]{4,12}")) {
            throw new IllegalArgumentException("Hotel code has an invalid format");
        }

        return hotelLookupService.findActiveByPublicId(publicId)
                .orElseThrow(() ->
                        new IllegalArgumentException(
                                "Hotel does not exist or is unavailable"));
    }
}
```

The converter should not write SQL or contain booking rules. It only normalizes the token, calls the lookup service, and returns the object. The service manages transaction/read policies and executes the actual query.

### 3.3. When Should You Use Formatter Instead of Converter?

Converter<S, T> in Spring Core performs one-way conversion from a source type to a target type. For instance, Converter<String, Hotel> handles parsing from form to model.

When re-rendering the model in a form, the framework also needs to represent Hotel as a string. With only a one-way converter, the reverse direction may lack a suitable rule. You can register a companion Converter<Hotel, String>, yet for web UIs, Formatter<T> is often more natural because it defines both:

- parse(String, Locale): turns a user-submitted string into an object.
- print(T, Locale): turns an object into a string for rendering.

Example formatter for Hotel:

```java
import java.text.ParseException;
import java.util.Locale;
import org.springframework.format.Formatter;
import org.springframework.util.StringUtils;

public class HotelFormatter implements Formatter<Hotel> {

    private final HotelLookupService hotelLookupService;

    public HotelFormatter(HotelLookupService hotelLookupService) {
        this.hotelLookupService = hotelLookupService;
    }

    @Override
    public Hotel parse(String text, Locale locale) throws ParseException {
        if (!StringUtils.hasText(text)) {
            return null;
        }

        String publicId = text.trim().toUpperCase(Locale.ROOT);
        if (!publicId.matches("HTL-[A-Z0-9]{4,12}")) {
            throw new ParseException("Hotel code has an invalid format", 0);
        }

        return hotelLookupService.findActiveByPublicId(publicId)
                .orElseThrow(() ->
                        new ParseException(
                                "Hotel does not exist or is unavailable", 0));
    }

    @Override
    public String print(Hotel hotel, Locale locale) {
        return hotel == null ? "" : hotel.getPublicId();
    }
}
```

Here print returns the stable public ID so the form preserves the current selection; parse uses the same format to look up the hotel on submit. Never use display names as identifiers, as names can collide or vary by language.

## 4. Registering Converters in Spring ConversionService

Since Spring Web Flow 2.1, Web Flow uses Spring's type conversion/formatting system for most conversion needs. Therefore, in modern applications, prefer org.springframework.core.convert.converter.Converter, ConverterFactory, GenericConverter, or org.springframework.format.Formatter.

### 4.1. Registering a Formatter in Spring MVC

You can declare a FormattingConversionServiceFactoryBean to install the formatter:

```xml
<bean id="applicationConversionService"
      class="org.springframework.format.support.FormattingConversionServiceFactoryBean">
    <property name="formatters">
        <set>
            <bean class="com.example.booking.web.HotelFormatter">
                <constructor-arg ref="hotelLookupService" />
            </bean>
        </set>
    </property>
</bean>

<mvc:annotation-driven
        conversion-service="applicationConversionService" />
```

If using a one-way converter instead of a formatter, register it through the converters property:

```xml
<bean id="applicationConversionService"
      class="org.springframework.format.support.FormattingConversionServiceFactoryBean">
    <property name="converters">
        <set>
            <bean class="com.example.booking.web.StringToHotelConverter">
                <constructor-arg ref="hotelLookupService" />
            </bean>
        </set>
    </property>
</bean>
```

Define only one applicationConversionService bean in your application; the two snippets above show two alternative registration options. Never declare two beans with the same ID.

### 4.2. Connecting the Same Conversion Service to Spring Web Flow

flow-builder-services is where the flow builder's conversion service is configured. Spring Binding provides an adapter org.springframework.binding.convert.service.DefaultConversionService that accepts a Spring Core ConversionService as its delegate.

XML example:

```xml
<bean id="flowConversionService"
      class="org.springframework.binding.convert.service.DefaultConversionService">
    <constructor-arg ref="applicationConversionService" />
</bean>

<webflow:flow-builder-services
        id="flowBuilderServices"
        conversion-service="flowConversionService" />

<webflow:flow-registry
        id="flowRegistry"
        flow-builder-services="flowBuilderServices">
    <webflow:flow-location id="booking"
                           path="/WEB-INF/flows/booking/booking-flow.xml" />
</webflow:flow-registry>
```

Key takeaways:

- applicationConversionService is the Spring Core formatting/conversion service.
- flowConversionService is the Spring Binding adapter delegating to the service above.
- flow-builder-services receives this adapter for conversions during flow building and execution.
- Spring MVC and Web Flow now share the exact same set of converters/formatters, preventing controllers from parsing codes while flow forms report missing converters.

In a Java configuration application, the equivalent structure is:

```java
@Configuration
public class BookingFlowConfiguration extends AbstractFlowConfiguration {

    @Bean
    public FormattingConversionService applicationConversionService(
            HotelLookupService hotelLookupService) {
        DefaultFormattingConversionService service =
                new DefaultFormattingConversionService();
        service.addFormatter(new HotelFormatter(hotelLookupService));
        return service;
    }

    @Bean
    public org.springframework.binding.convert.ConversionService flowConversionService(
            org.springframework.core.convert.ConversionService applicationConversionService) {
        return new org.springframework.binding.convert.service.DefaultConversionService(
                applicationConversionService);
    }

    @Bean
    public FlowBuilderServices flowBuilderServices(
            org.springframework.binding.convert.ConversionService flowConversionService) {
        return getFlowBuilderServicesBuilder()
                .setConversionService(flowConversionService)
                .build();
    }

    @Bean
    public FlowDefinitionRegistry flowRegistry(FlowBuilderServices flowBuilderServices) {
        return getFlowDefinitionRegistryBuilder(flowBuilderServices)
                .addFlowLocation("/WEB-INF/flows/booking/booking-flow.xml")
                .build();
    }
}
```

Required imports include AbstractFlowConfiguration, FlowBuilderServices, FlowDefinitionRegistry, FormattingConversionService, and DefaultFormattingConversionService. Crucially, setConversionService expects org.springframework.binding.convert.ConversionService, while formatters are registered into the Spring Core service. The flow registry must be built using the builder receiving this FlowBuilderServices; if the registry uses a default builder, custom converters will not apply to flows.

## 5. Declaring the Model and Binder in the Flow

Suppose a booking flow has a BookingForm model with a hotel property of type Hotel:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      start-state="chooseHotel">

    <var name="bookingForm"
         class="com.example.booking.BookingForm" />

    <view-state id="chooseHotel"
                view="booking/chooseHotel"
                model="bookingForm">

        <binder>
            <binding property="hotel" required="true" />
        </binder>

        <on-render>
            <evaluate expression="hotelCatalogService.listActiveHotels()"
                      result="viewScope.availableHotels" />
        </on-render>

        <transition on="continue" to="review">
            <evaluate expression="bookingService.assertBookable(
                        bookingForm.hotel, currentUser.id)" />
        </transition>
    </view-state>

    <view-state id="review" view="booking/review">
        <transition on="back" to="chooseHotel" />
        <transition on="confirm" to="completed" />
    </view-state>

    <end-state id="completed" />
</flow>
```

binding property hotel required true allows the binder to accept the hotel field and requires a non-empty value. When the browser submits a public ID string, the conversion service locates the formatter/converter to transform it into a Hotel.

An explicit binder is critical. Without a binder declaration, Web Flow may allow binding onto all public properties of the model. For forms receiving client input, allowlist only the properties genuinely meant to be edited. Never let clients directly bind fields such as approved, ownerId, tenantId, price, status, or createdAt.

### 5.1. JSP Form Submitting the Public ID

Example JSP view using Spring form tags:

```jsp
<form:form modelAttribute="bookingForm" method="post">
    <form:label path="hotel">Hotel</form:label>

    <form:select path="hotel">
        <form:option value="" label="-- Select hotel --" />
        <form:options items="${viewScope.availableHotels}"
                      itemValue="publicId"
                      itemLabel="name" />
    </form:select>

    <form:errors path="hotel" cssClass="field-error" />

    <button type="submit" name="_eventId_continue">Continue</button>
</form:form>
```

itemValue publicId makes each option submit the string identifier. itemLabel name is purely what the user sees. On re-render, HotelFormatter.print(...) converts the currently selected object back into its public ID so Spring form tags mark the active option. On postback, parse(...) converts the public ID back into Hotel.

Model attribute names and form declarations must match your view technology, view resolver, and flow configuration. The JSP snippet illustrates Spring MVC form tags; when using Thymeleaf, JSF, or another template engine, HTML markup differs, yet the conversion service remains responsible for type conversion.

### 5.2. Never Let Converters Decide Transitions

A converter's sole job is transforming data. The flow still owns events and transitions:

- If a code is malformed or the object is not found, binding fails and the view re-renders.
- If conversion succeeds yet the user lacks permission to book that hotel, the service rejects it in the business step.
- Only when the object is valid and the user is authorized does the continue transition advance to review.

Never write converters that trigger flow transitions, call FlowExecutor, or steer navigation. Doing so mixes data binding with journey control.

## 6. Separating Entity-Lookup Converters from Authorization

This is a critical consideration when converting a public ID into an entity.

Suppose the browser sends hotel=HTL-1042. A converter can prove that:

- The string is well-formed.
- A hotel record exists with that public ID.
- The record is not deleted or inactive if the lookup service filters accordingly.

A converter **cannot prove by itself** that the current user is permitted to use that hotel. The same code might be visible to multiple users or belong exclusively to a specific tenant. Never pull tenantId, ownerId, or userId from the form to make authorization decisions.

Safe flow:

```mermaid
flowchart TD
    A["Browser submits public ID"] --> B["Converter parses and resolves reference"]
    B --> C{"Found and active?"}
    C -- No --> D["Binding error"]
    C -- Yes --> E["BookingForm.hotel"]
    E --> F["Transition calls booking service"]
    F --> G{"Current principal may book it?"}
    G -- No --> H["Authorization/business error"]
    G -- Yes --> I["Continue to review"]
```

The service should obtain the authenticated principal/identity from the security context or a trusted caller layer, then check permissions against current state. For example:

```java
public void assertBookable(Hotel hotel, UserId userId) {
    if (hotel == null || !hotelAccessPolicy.canBook(userId, hotel.getId())) {
        throw new AccessDeniedException("Not authorized to book this hotel");
    }
}
```

For sensitive data, you can perform principal-scoped lookups in the service, but never treat request parameters as an authentication source. If you need to conceal resource existence, return the exact same generic message for both not-found and unauthorized cases.

## 7. Limits and Risks When Converters Query the Database

Converters may run during form binding, yet they belong to the shared conversion subsystem. In Spring apps, converters/formatters are normally singletons called across many requests and threads. Therefore:

- Never store RequestContext, HttpServletRequest, the current user, or form values in mutable fields of a converter.
- Inject only thread-safe repositories/services; never store a previous request's entity for reuse.
- Never write to the database, send emails, publish messages, or create bookings inside convert/parse.
- Keep queries small and bounded; never load an entire object graph just to bind one field.
- Never assume a converter runs exactly once. The framework may invoke conversion during binding, rendering, or value comparison.
- Never leak stack traces or SQL details to the UI.

### 7.1. Avoiding N+1 and Repeated Lookups

If a form has 30 rows, each containing an object code and triggering a separate query per field, conversion can generate excessive queries. Consider:

- Using a single batch query when forms submit multiple IDs.
- Supplying pre-filtered selection lists to the view model for rendering options.
- Converting only a single representative ID when possible.
- Using a cache with clear TTL/invalidation for rarely changing reference data, if profiling proves it is needed.
- Avoiding caching ORM entities or user-permission-dependent data inside a singleton converter.

Never add caching simply to hide a slow query. Measure converter invocation counts and lookup latency before optimizing.

### 7.2. Transactions and Lazy Loading

Converters typically invoke lookup services during data binding. Let the service/repository manage read transactions rather than opening transactions inside the converter. If the returned entity contains lazy associations, subsequent view rendering may access properties after the persistence context has closed.

Three ways to handle this:

1. Fetch-join or query specifically the attributes the view needs.
2. Return a lightweight DTO/reference object instead of a full ORM entity.
3. Store the ID on the form model and load the entity inside a service during the transition.

If the flow keeps an entity across multiple states or requests, weigh serialization, stale state, and optimistic locking. A long-lived ORM entity in flow scope may no longer reflect current database state.

## 8. Blank, Malformed, and Not-Found Inputs

Converters must distinguish these cases so forms display accurate errors.

| Input | Expected conversion result | Follow-up handling |
|---|---|---|
| null | null | Binder/validator checks required constraint. |
| Empty or whitespace-only string | null | required="true" or validator prompts user to select. |
| Valid and existing HTL-1042 | Returns Hotel | Proceeds to model validation and authorization. |
| htl-1042 | Normalized per published rules | Do not arbitrarily change case if IDs are case-sensitive. |
| bad-code | Conversion error | Displays a user-friendly format error. |
| Valid format ID that does not exist | Conversion error | Displays a not-found/unavailable message. |
| Existing ID that is inactive | Does not return an active entity | Displays appropriate message, does not advance. |
| Existing ID that user lacks permission for | Conversion may succeed | Service rejects at authorization step. |

Do not use null to represent every failure. null fits absent/blank inputs; malformed syntax and missing records must raise conversion errors so users know their selection is invalid.

### 8.1. Error Messages from Formatter

With Formatter, throw ParseException when input cannot be parsed or resolved:

```java
@Override
public Hotel parse(String text, Locale locale) throws ParseException {
    if (!StringUtils.hasText(text)) {
        return null;
    }

    String id = text.trim();
    if (!id.matches("HTL-[A-Z0-9]{4,12}")) {
        throw new ParseException("Invalid hotel code", 0);
    }

    return hotelLookupService.findActiveByPublicId(id)
            .orElseThrow(() ->
                    new ParseException("Hotel does not exist or is unavailable", 0));
}
```

Spring Binding turns conversion failures into binding errors for the view to display. Supply standardized message codes or user-facing messages. Never expose query details, table names, or internal exception messages.

## 9. One-Way Converters and Legacy Named Converters

Some older Web Flow apps use org.springframework.binding.convert.converters.Converter and Spring Binding's DefaultConversionService. Since Web Flow moved to Spring type conversion, older converters can still be adapted and registered, though you should distinguish the two mechanisms.

### 9.1. Spring Core Converter — Recommended Approach

```java
import org.springframework.core.convert.converter.Converter;

public class StringToHotelConverter implements Converter<String, Hotel> {
    @Override
    public Hotel convert(String source) {
        // Parse public ID and invoke lookup service.
        return ...;
    }
}
```

Register the converter with Spring Core's ConversionService or FormattingConversionService. Web Flow can use the same conversion service via flow-builder-services.

### 9.2. Spring Binding Converter — For Compatibility

The legacy API uses an interface in package:

```java
org.springframework.binding.convert.converters.Converter
```

Converters of this style declare source class, target class, and a conversion method from source to target. Legacy apps may register them through a subclass of Spring Binding's DefaultConversionService.

Another legacy mechanism assigns a converter a name and references it in binding's converter attribute. Named converters do not participate in Spring's type conversion service and are marked deprecated in Web Flow docs. For new code, prefer Spring Core converters/formatters rather than relying on named converters in binders.

Do not confuse the two classes named DefaultConversionService:

| Class | Role |
|---|---|
| org.springframework.core.convert.support.DefaultConversionService | Spring Framework's conversion service. |
| org.springframework.binding.convert.service.DefaultConversionService | Spring Binding adapter/service that can delegate to Spring Core's conversion service. |

When diagnosing NoSuchMethodError or ClassCastException, check imports and dependency versions. Using the wrong DefaultConversionService can compile cleanly yet mismatch the API Web Flow requires.

## 10. Testing Converters and Flow Binding

A sound converter should be tested standalone first, then verified along the full Web Flow path.

### 10.1. Unit Tests for Formatter

Example using JUnit 5 and Mockito:

```java
@ExtendWith(MockitoExtension.class)
class HotelFormatterTest {

    @Mock
    HotelLookupService lookupService;

    HotelFormatter formatter;

    @BeforeEach
    void setUp() {
        formatter = new HotelFormatter(lookupService);
    }

    @Test
    void parsesPublicIdIntoHotel() throws Exception {
        Hotel hotel = new Hotel("HTL-1042", "Blue River");
        when(lookupService.findActiveByPublicId("HTL-1042"))
                .thenReturn(Optional.of(hotel));

        assertSame(hotel, formatter.parse("HTL-1042", Locale.ROOT));
    }

    @Test
    void printsHotelAsStablePublicId() {
        Hotel hotel = new Hotel("HTL-1042", "Blue River");

        assertEquals("HTL-1042", formatter.print(hotel, Locale.ROOT));
    }

    @Test
    void returnsNullForBlankInput() throws Exception {
        assertNull(formatter.parse("   ", Locale.ROOT));
        verifyNoInteractions(lookupService);
    }

    @Test
    void rejectsMalformedId() {
        assertThrows(ParseException.class,
                () -> formatter.parse("hotel??", Locale.ROOT));
        verifyNoInteractions(lookupService);
    }

    @Test
    void rejectsUnknownHotel() {
        when(lookupService.findActiveByPublicId("HTL-9999"))
                .thenReturn(Optional.empty());

        assertThrows(ParseException.class,
                () -> formatter.parse("HTL-9999", Locale.ROOT));
    }
}
```

These tests verify parse, print, blank inputs, malformed formats, and empty lookups. For converters normalizing letter case, add tests locking down that rule too.

### 10.2. Testing ConversionService

Verify the converter/formatter is registered:

```java
@Test
void conversionServiceConvertsPublicIdToHotel() {
    Hotel hotel = new Hotel("HTL-1042", "Blue River");
    when(lookupService.findActiveByPublicId("HTL-1042"))
            .thenReturn(Optional.of(hotel));

    Hotel converted = applicationConversionService.convert(
            "HTL-1042", Hotel.class);

    assertSame(hotel, converted);
}
```

This confirms the service picked up the converter. If Formatter unit tests pass while the conversion service cannot find the converter, the issue lies in bean registration or conversion service configuration.

### 10.3. Integration Tests for view-state

A flow test should verify:

1. Launch the flow and enter chooseHotel.
2. Submit the continue event with request parameter hotel=HTL-1042.
3. Verify the binder invokes the conversion service.
4. Verify bookingForm.hotel is a Hotel object, no longer a string.
5. Verify the authorization service receives the right hotel and current principal.
6. Submit a malformed code; the view-state re-renders with a binding error.
7. Submit a well-formed but non-existent code; the transition does not fire.
8. Submit an existing code the user is unauthorized for; the service rejects it.
9. Submit a forged field like approved=true; the binder ignores fields outside the allowlist.
10. Submit the cancel event when the transition declares bind=false; verify the binder does not attempt to parse fields irrelevant to cancellation.

Never unit-test a converter alone and conclude the flow is using it. Integration tests through FlowExecutor/test support must verify that the flow registry actually uses the configured flow-builder-services.

### 10.4. Test Matrix

| ID | Input | Expected outcome |
|---|---|---|
| CV01 | Existing HTL-1042 | Converts to Hotel with matching ID. |
| CV02 | Blank string | null; required validator handles it. |
| CV03 | HTL-@@@ | Conversion error; repository not called. |
| CV04 | Non-existent HTL-9999 | Conversion error with generic message. |
| CV05 | Inactive hotel | Does not return an active entity. |
| CV06 | Hotel object rendered in form | Formatter prints exact public ID. |
| CV07 | MVC conversion | Controller/form uses same converter. |
| CV08 | Web Flow conversion | flow-builder-services uses registered service. |
| CV09 | User in another tenant | Authorization rejects even though conversion succeeded. |
| CV10 | Forged approved field | Binder allowlist drops the field. |
| CV11 | Double submit | Converter causes no side effects or duplicate bookings. |
| CV12 | Entity with lazy associations | View does not unexpectedly access data outside a transaction. |

## 11. Common Issues and Diagnostics

| Symptom | Possible cause | How to check |
|---|---|---|
| No converter found capable of converting from String to Hotel | Converter unregistered or flow uses another conversion service | Inspect beans, flow-builder-services, and target type. |
| MVC works while Web Flow fails conversion | MVC and flow use two separate services | Share the same Spring Core service and adapter for flow. |
| Parse works, but select render fails to preselect option | String-to-Hotel exists without Hotel-to-String | Use Formatter<Hotel> or register reverse converter. |
| null bound despite required field | Blank converted to null while binder lacks required | Set required=true and add model validation. |
| Well-formed code not found | Missing ID, wrong tenant, inactive, or differing query filter | Inspect lookup service and normalization rules. |
| Query executes repeatedly | Converter invoked across multiple bind/render steps or multi-field forms | Count invocations and batch lookups if needed. |
| LazyInitializationException on render | Converter returned entity with lazy associations after transaction closed | Use DTOs, fetch needed fields, or resolve entity in service. |
| Converter sees wrong user | Stored user/request state in singleton field or read identity from request parameter | Keep converters stateless; authorize via security/service. |
| Unintended field modified | Default binder permits too many public properties | Declare a binder allowlist. |
| ClassCastException involving ConversionService | Confused Spring Core and Spring Binding classes with identical names | Check fully-qualified class names and adapter wiring. |
| Named converter never called | Using Spring type conversion while binder references legacy named converter | Migrate to registering Spring Core converters/formatters. |
| Tests pass but production fails to convert | Tests used a standalone service while flow registry ignores that bean | Test through the real flow context and builder services. |

When investigating, record source type, target type, field path, flow ID, state ID, and root cause. Never log entire form payloads or sensitive data just to debug converter resolution.

## 12. Hands-On Exercise

### Scenario

A booking flow lets users select a hotel and continue to a review step. The BookingForm model has a hotel property of type Hotel. The browser submits the public ID as a string.

### Requirements

1. Create HotelFormatter implementing parse and print.
2. Normalize public IDs per published rules; reject malformed strings.
3. Create HotelLookupService returning only active hotels.
4. Register the formatter in applicationConversionService.
5. Create an org.springframework.binding.convert.service.DefaultConversionService adapter delegating to the Spring Core service.
6. Configure flow-builder-services to use the adapter and attach builder services to the flow registry.
7. Declare BookingForm in the flow, binding only the hotel property.
8. Build a select view submitting publicId and displaying name.
9. On transition, call a service verifying the current user is permitted to book the hotel.
10. Write unit tests for blank, malformed, non-existent, and inactive inputs, as well as printing objects to public IDs.
11. Write integration tests proving request strings bind into Hotel and binding errors keep users on the active view.
12. Try removing the formatter from the flow conversion service while keeping it in MVC; observe the difference and explain why.
13. Try submitting an extra approved=true parameter; prove the binder does not update that field.
14. Compare binding Hotel directly versus binding HotelId and looking it up in a service; list trade-offs for queries, authorization, and entity lifecycles.

### Self-Check Questions

- In which phase of view-to-model binding does conversion run?
- Why does String to HotelId differ from String to Hotel?
- When should you use Converter vs. Formatter?
- Why does Formatter define both parse and print?
- Where does Spring Web Flow get its conversion service from?
- Why should Spring MVC and Web Flow share the same conversion service?
- How does org.springframework.binding.convert.service.DefaultConversionService differ from Spring Core's class of the same name?
- Why do entity-lookup converters not replace authorization?
- Why must converters never write to the database or send emails?
- When should you store IDs/DTOs instead of ORM entities in flow models?
- Why must a binder allowlist be declared?
- Are named converters in Spring Binding still the preferred choice for new code?

## 13. Pre-Production Converter Checklist

| Check | Expected outcome |
|---|---|
| Clear source and target types | String → Hotel or String → HotelId |
| Stable ID rules | Trimming/normalization/casing/format defined |
| Blanks handled separately | null and required validation are unambiguous |
| Clear not-found errors | Friendly binding error, no SQL exposed |
| Formatter includes print | Forms re-render the current object properly |
| Side-effect-free converter | Parse/lookup only, no business writes |
| Stateless converter | No mutable request/user/entity fields |
| Lookup service manages transactions | Converters never manage transactions directly |
| Authorization in service/security | Valid ID does not imply access permission |
| Flow builder uses right service | flow-builder-services wired to conversion adapter |
| MVC and flow aligned | Shared converter/formatter registry |
| Binder restricts fields | Only intended properties bind |
| Entity lifecycle managed | DTO/ID used if entity should not span requests |
| Comprehensive unit tests | Valid, blank, malformed, not-found, inactive |
| Real flow integration tests | Request string becomes model object |
| Performance measured | No redundant queries or unintended N+1 |

## 14. Takeaways and References

An identifier submitted by a browser always starts as untrusted data. During Spring Web Flow binding, ConversionService can transform strings into value objects or entities so models operate on strong types. Converter fits one-way mappings; Formatter fits web forms because it handles both parsing strings to objects and printing objects back to strings.

Since Spring Web Flow 2.1, Web Flow relies primarily on Spring's type conversion and formatting system. Register converters/formatters in a Spring Core conversion service, wire that service into flow-builder-services, and share the same registry with Spring MVC if your application uses both. For entity-lookup converters, keep lookup logic small and side-effect-free; let business services enforce authorization, transactions, and current state. If a form only needs an ID, consider binding a value-object ID and resolving the entity during the transition to reduce queries and avoid keeping ORM entities in flow scope for too long.

### Official Documentation

1. [Spring Web Flow 3.0.x Reference Guide — Performing Type Conversion](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/) — data binding, type conversion, formatting, and configuring conversion services for flow builders.
2. [Spring Web Flow 3.0.1 API — DefaultConversionService](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/binding/convert/service/DefaultConversionService.html) — Spring Binding adapter and constructor accepting a Spring Core ConversionService.
3. [Spring Web Flow 3.0.1 API — GenericConversionService](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/binding/convert/service/GenericConversionService.html) — registering converters and executing conversions.
4. [Spring Framework Reference — Type Conversion](https://docs.spring.io/spring-framework/reference/core/validation/convert.html) — Converter, ConverterFactory, GenericConverter, and ConversionService.
5. [Spring Framework Reference — Field Formatting](https://docs.spring.io/spring-framework/reference/core/validation/format.html) — Formatter, Printer, Parser, and data formatting in web applications.
