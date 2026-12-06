# Avoid Letting External Data Arbitrarily Choose Java Classes to Instantiate

When Jackson reads JSON into a concrete Java type, the application usually knows the target class ahead of time. In polymorphic models, however, a property may be declared as an interface or superclass while the JSON carries data for multiple subclasses. Jackson needs a way to determine the subtype so it can instantiate the right object. If type information allows input data to supply arbitrary Java class names, an untrusted JSON source can influence which classes get instantiated in the application.

This is a critical security boundary. **External data should only select from a set of subtypes explicitly permitted by the application; data must never be allowed to instruct Jackson to load and instantiate an arbitrary class on the classpath.** In Jackson, the safe design is usually to use logical type IDs such as user-created or order-paid, mapping them to a pre-registered list of subtypes. Avoid client-supplied class names, avoid enabling broad default typing for untrusted JSON, and reject type IDs outside the allowlist.

This lesson focuses on input security in Jackson Data Serialization: how polymorphic deserialization works, why letting JSON choose arbitrary classes is dangerous, how to restrict subtypes, the role of PolymorphicTypeValidator when default typing cannot be eliminated, and how to test trust boundaries.

## 1. Why Does Jackson Need Subtype Information?

Suppose a system receives several kinds of commands:

~~~java
public interface IncomingCommand {
}
~~~

Concrete commands:

~~~java
public final class CreateAccount implements IncomingCommand {
    private String username;

    public CreateAccount() {
    }

    public String getUsername() {
        return username;
    }

    public void setUsername(String username) {
        this.username = username;
    }
}

public final class DisableAccount implements IncomingCommand {
    private String accountId;

    public DisableAccount() {
    }

    public String getAccountId() {
        return accountId;
    }

    public void setAccountId(String accountId) {
        this.accountId = accountId;
    }
}
~~~

A property or API may declare the parent type:

~~~java
IncomingCommand command = mapper.readValue(json, IncomingCommand.class);
~~~

Looking at IncomingCommand alone, Jackson cannot tell whether to instantiate CreateAccount or DisableAccount. A polymorphic mechanism must supply a discriminator or another rule to identify the subtype.

JSON can carry a logical type ID:

~~~json
{
  "kind": "create-account",
  "username": "an"
}
~~~

Or:

~~~json
{
  "kind": "disable-account",
  "accountId": "acct-42"
}
~~~

The application can map create-account to CreateAccount and disable-account to DisableAccount. What matters is that this mapping is predefined in application code. JSON merely picks one name from a permitted set of choices.

## 2. Risks When JSON Controls Java Class Names

Jackson supports several kinds of type IDs. Some mechanisms can place Java class names into JSON, such as:

- JsonTypeInfo.Id.CLASS: the type ID is the fully qualified class name.
- JsonTypeInfo.Id.MINIMAL_CLASS: the type ID is a shortened class name relative to the base type's package.
- Default typing: the mapper automatically includes/reads type metadata for many types based on global configuration.

If an application reads a class name from JSON and allows it to dictate which class to instantiate, external data directly influences object creation. An application's classpath usually contains many classes from frameworks and dependencies. Some classes have constructors, setters, factories, or callbacks with side effects when constructed or assigned properties. Under the right conditions, an attacker can exploit a chain of existing classes and behaviors to form a gadget chain.

A gadget chain is a combination of classes present in the runtime that deserialization can trigger in a way that leads to dangerous behavior. Actual risk depends on the Jackson version, classpath, configuration, base types, and real object flow. Not every use of polymorphism is a vulnerability, but letting untrusted input freely choose classes dramatically expands the attack surface.

Example of an unsafe design pattern:

~~~java
// Do not use this design for JSON coming from clients or external sources.
@JsonTypeInfo(
        use = JsonTypeInfo.Id.CLASS,
        include = JsonTypeInfo.As.PROPERTY,
        property = "@class"
)
public abstract class Message {
}
~~~

When the type ID contains a class name, JSON can attempt to instruct the mapper to resolve an implementation by class name. If validators or configuration do not restrict it properly, input can select types the developer never intended to expose.

Do not solve this problem by checking for a few dangerous strings after deserialization. By then Jackson may already have instantiated the object and triggered its behavior. Restrict permitted classes before object creation takes place.

## 3. Use Logical Type IDs with a Subtype Allowlist

For APIs or message contracts, prefer JsonTypeInfo.Id.NAME. The type ID is a stable business name, not a Java package or class name.

~~~java
import com.fasterxml.jackson.annotation.JsonSubTypes;
import com.fasterxml.jackson.annotation.JsonTypeInfo;

@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "kind"
)
@JsonSubTypes({
        @JsonSubTypes.Type(value = CreateAccount.class, name = "create-account"),
        @JsonSubTypes.Type(value = DisableAccount.class, name = "disable-account")
})
public interface IncomingCommand {
}
~~~

The two subclasses can be concrete data DTOs:

~~~java
public record CreateAccount(String username) implements IncomingCommand {
}

public record DisableAccount(String accountId) implements IncomingCommand {
}
~~~

When reading JSON:

~~~java
ObjectMapper mapper = new ObjectMapper();

IncomingCommand command = mapper.readValue(
        """
        {
          "kind": "create-account",
          "username": "an"
        }
        """,
        IncomingCommand.class
);
~~~

Jackson reads kind, looks up the name in the declared subtype list, and instantiates the matching implementation. JSON cannot swap create-account for an arbitrary class name and ask the mapper to load that class.

@JsonSubTypes acts as an allowlist for the annotated base type. Adding a subtype requires a developer to change code or registration configuration. This is a decision that can be reviewed, tested, and managed across versions.

### 3.1. Type IDs Are Part of the JSON Contract

Names like create-account and disable-account should be treated as part of the public contract. They can remain stable even if Java packages or class names change.

You can specify the name on a subclass with JsonTypeName:

~~~java
import com.fasterxml.jackson.annotation.JsonTypeName;

@JsonTypeName("create-account")
public record CreateAccount(String username) implements IncomingCommand {
}
~~~

The subtype list must still be explicitly bounded via JsonSubTypes, registerSubtypes(), or an allowlist-based type resolver. JsonTypeName assigns a logical name; it does not automatically make every class on the classpath an accepted subtype.

### 3.2. Registering Subtypes on the Mapper

If you cannot modify the interface or want to centralize configuration at the composition root, register logical names:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.jsontype.NamedType;

ObjectMapper mapper = new ObjectMapper();

mapper.registerSubtypes(
        new NamedType(CreateAccount.class, "create-account"),
        new NamedType(DisableAccount.class, "disable-account")
);
~~~

The base type still needs a type information mechanism, such as JsonTypeInfo with Id.NAME and property kind, or a corresponding type resolver configuration. registerSubtypes() supplies the subtype list and names; it does not add a discriminator automatically if the base type has no polymorphism rules.

Explicit registration also lets different mappers accept different message sets. Do not automatically scan an entire package and register every class found, as doing so makes the allowlist hard to govern.

## 4. Unknown Type IDs Must Be Rejected

Suppose the application only registers two command types, yet input sends:

~~~json
{
  "kind": "com.example.internal.AdminCommand",
  "payload": "..."
}
~~~

Or:

~~~json
{
  "kind": "unknown-command",
  "username": "an"
}
~~~

Jackson finds no matching logical name in the subtype registry and typically throws InvalidTypeIdException, a kind of JsonMappingException. This is fail-closed behavior: unrecognized data is not automatically turned into an arbitrary class.

Do not use a broad fallback like "if unknown, try Class.forName(typeName)." Likewise, do not turn an unknown type ID into a class privileged to execute actions. If the contract needs compatibility with new message types, design a safe UnknownMessage DTO solely to hold bounded raw data, explicitly deciding which fields are kept and never using it to load classes.

defaultImpl in JsonTypeInfo can specify a fallback type when a type ID is missing or unresolvable depending on configuration. Use it only when there is an explicit compatibility requirement and the fallback is an inert data DTO with no sensitive behavior. For commands or events where subtype dictates action, rejecting unknown type IDs is usually safer and easier to operate.

## 5. Do Not Enable Broad Default Typing for Untrusted Data

Default typing is the mechanism where Jackson automatically adds type metadata based on the declared type, such as properties typed as Object, interfaces, abstract classes, or many non-final types depending on the chosen DefaultTyping mode.

A global default typing setting can affect many properties without the API author realizing it. When JSON arrives from outside, this can give data control over Java types instantiated in many places.

Avoid permissive configuration patterns such as using LaissezFaireSubTypeValidator.instance to broadly accept subtypes, especially when calling activateDefaultTyping() on mappers reading requests, webhooks, message brokers, or user-uploaded files.

~~~java
// Do not enable permissive default typing for untrusted input.
mapper.activateDefaultTyping(
        LaissezFaireSubTypeValidator.instance,
        ObjectMapper.DefaultTyping.NON_FINAL
);
~~~

The snippet above illustrates a configuration to avoid. Default typing is not a convenient shortcut for automatically reconstructing arbitrary Java object graphs from public JSON.

If a legacy system requires default typing to read previously emitted internal data, evaluate whether it can be replaced with explicit-schema DTOs and Id.NAME. Separate mappers reading trusted data from mappers reading public input; do not share a permissively configured mapper across all boundaries.

## 6. Role of PolymorphicTypeValidator

Jackson provides PolymorphicTypeValidator to verify whether a subtype is permitted during polymorphic deserialization. A validator is especially important when configuring default typing or when a system must still handle class-name-based type IDs.

The validator can inspect the base type, subtype name, and resolved subtype class. A BasicPolymorphicTypeValidator can be constructed with specific allow/deny rules.

However, a validator is not an excuse to enable broad default typing carelessly. It must be configured with a narrow allowlist, tested with both allowed and rejected classes, and suited to every base type the mapper processes.

Principles when configuring a validator:

- Allow only subtypes serving an explicit contract.
- Prefer lists of concrete contract classes or a very narrow family of data classes.
- Avoid allowing broad packages that mix DTOs with services, frameworks, or internal utilities.
- Do not rely on a denylist of a few known-dangerous classes as your sole defense.
- Validate both base type and subtype; a subtype safe in one context may not be safe in another.
- Reject unknown classes rather than falling back to arbitrary classes.

If activateDefaultTyping() must be used, configure the narrowest possible PolymorphicTypeValidator and verify behavior on your running Jackson version. That setup should still be treated as a scoped compatibility measure. For public APIs, logical type ID allowlists per base type are usually clearer and lower risk.

## 7. Avoid Id.CLASS and Id.MINIMAL_CLASS in External Contracts

The following type ID kinds warrant special consideration:

| Type ID | Content Typically Written to JSON | Design Risk |
|---|---|---|
| Id.CLASS | Fully qualified class name, usually including package | JSON couples to Java implementation; input can request class-name resolution. |
| Id.MINIMAL_CLASS | Shortened class name relative to package | Still couples to class/package names and breaks or confuses during refactoring. |
| Id.NAME | Registered logical name | Can be explicitly bounded via subtype allowlist. |
| Id.DEDUCTION | No discriminator written; inferred from fields | Picks only from known subtypes; can be ambiguous when schemas overlap. |
| Id.CUSTOM | Value defined by custom resolver | Safety depends on implementation; resolver must use an allowlist, not arbitrary reflection. |

Id.CLASS can be useful in tightly controlled internal formats, but should not be the default choice for APIs, events, or files whose senders are not completely trusted. Id.MINIMAL_CLASS does not eliminate the issue; it only shortens the class name representation.

Id.NAME decouples the JSON contract from Java packages. If com.example.commands.CreateAccount moves to another package, the create-account type ID can stay unchanged.

## 8. Restrict Polymorphism to Only the Properties That Need It

Not every field needs polymorphism. If a DTO contains an Object-typed property, a map with Object values, or a broad base interface, the surface where input can influence instantiated types widens.

Prefer concrete types:

~~~java
public record CreateOrderRequest(
        String customerId,
        List<OrderLineRequest> lines
) {
}

public record OrderLineRequest(
        String productCode,
        int quantity
) {
}
~~~

If multiple element forms are genuinely needed, attach polymorphic metadata on that specific base type or property:

~~~java
public record WorkflowRequest(
        List<IncomingCommand> commands
) {
}
~~~

Do not enable global type metadata just to support one polymorphic property. Scope it via annotations on the necessary interface/base type or property. Remaining fields should stay concrete types.

### 8.1. Do Not Use Object as a Way to Dodge Schemas

The following pattern makes the contract hard to control:

~~~java
public class GenericMessage {
    private String type;
    private Object payload;
}
~~~

If the mapper has default typing enabled, payload can become a vector receiving type metadata for many classes. If default typing is disabled, payload typically becomes an untyped structure such as Map/List/scalar that the application must validate manually.

If message types are known, use a base interface with a subtype allowlist:

~~~java
public class GenericMessage {
    private String messageId;
    private IncomingCommand payload;
}
~~~

If payload is genuinely dynamic data, use JsonNode and validate schema, sizes, types, and permitted keys before processing. Never turn a dynamic field into a class instantiation instruction.

## 9. Type IDs Are Not Authorization

An allowlist answers the question: "Does the application accept this data type?" It does not answer: "Is the sender authorized to perform the corresponding action?"

For instance, CreateAccount may be a valid subtype, yet a user lacking account-creation privileges still must not be allowed to submit that command. After deserialization, the application layer must still verify identity, check permissions, validate tenant ownership, and validate business data.

Do not treat type names like admin, trusted, or internal as proof of privilege. Clients can send any string they know. Permissions must come from a trusted authentication context and server-side policy.

Likewise, do not let DTO constructors perform actions like creating users, writing files, making network calls, or mutating system state. Deserialization should produce data; an authorized service executes business logic.

## 10. Keep Subtypes as Simple Data DTOs

Classes permitted for deserialization should have clear responsibilities and minimal side effects:

- Hold required data fields.
- Constructors perform no I/O or service calls.
- Setters perform no sensitive actions.
- Contain no command-execution logic during binding.
- Do not extend a privileged base class just for code reuse.
- Perform business validation after binding at the application layer.

For example, an event DTO:

~~~java
public sealed interface DomainEvent
        permits UserCreatedEvent, OrderPaidEvent {
}

public record UserCreatedEvent(
        String eventId,
        String userId
) implements DomainEvent {
}

public record OrderPaidEvent(
        String eventId,
        String orderId,
        long amountInCents
) implements DomainEvent {
}
~~~

Records hold data only. Separate handlers are invoked after the message is authenticated and authorized. This separation ensures object creation never triggers business logic on its own.

Java sealed interfaces restrict subclasses at compile time. They are a helpful safeguard in code design, though you must still configure Jackson to accept only desired subtypes and test runtime behavior. On Java versions without sealed types, use regular interfaces/classes alongside an explicitly registered subtype list.

## 11. Choose a Clear and Stable Discriminator

A discriminator should have these qualities:

- A meaningful field name such as kind, eventType, or commandType.
- Short, stable logical values containing no package/class names.
- A documented list of values.
- Never used as an authorization mechanism.
- Unknown type IDs rejected or handled via a defined safe fallback.
- Never allowing clients to supply fully qualified class names.

Contract example:

~~~json
{
  "eventType": "user-created",
  "eventId": "evt-100",
  "userId": "usr-42"
}
~~~

The name user-created describes the event type without exposing a Java class. If the implementation later switches from class to record, or moves packages, the contract remains unchanged.

Avoid field names such as class, @class, or javaType that invite clients to send implementation names. Name discriminators in business terms.

## 12. Handling Unknown Type IDs and Version Compatibility

When a new subtype is added, older consumers may not yet recognize that type ID. Three common policies exist:

| Policy | Behavior | When Appropriate |
|---|---|---|
| Fail closed | Throw mapping error on unknown type ID | Commands or events requiring exact semantic handling. |
| Safe unknown envelope | Place data into a schema-bounded unknown DTO | Gateways that need to store/forward unrecognized messages. |
| Explicit fallback | Use a defined inert default implementation | Legacy contracts with explicit fallback rules. |

For state-mutating commands, fail closed is usually the easiest policy to defend. For gateways forwarding messages, use JsonNode or a size-bounded raw payload to store/forward without instantiating unknown classes.

Do not treat defaultImpl as a way to skip validation. A fallback must be a concrete type with no side effects, bounded data, and no arbitrary interpretation of fields into actions.

Versioning must also be managed explicitly. Adding a new type ID is a contract change; older consumers need to know whether to reject, ignore, or forward it. Never change the meaning of an existing type ID while keeping the old name.

## 13. Custom TypeIdResolvers Must Map Through an Allowlist

Jackson supports JsonTypeInfo.Id.CUSTOM with a custom TypeIdResolver. This mechanism is helpful if type IDs follow custom rules, yet an implementation becomes a vulnerability if it turns input into a class name and invokes reflection.

Do not do this:

~~~java
// Dangerous pattern: never convert external type IDs into arbitrary class names.
Class<?> type = Class.forName(typeId);
~~~

A resolver should use a static map or registry built from allowed types:

~~~java
private static final Map<String, Class<? extends DomainEvent>> ALLOWED_TYPES =
        Map.of(
                "user-created", UserCreatedEvent.class,
                "order-paid", OrderPaidEvent.class
        );

public static Class<? extends DomainEvent> resolve(String typeId) {
    Class<? extends DomainEvent> type = ALLOWED_TYPES.get(typeId);
    if (type == null) {
        throw new IllegalArgumentException("Unsupported event type: " + typeId);
    }
    return type;
}
~~~

This illustrates the registry idea, not a complete TypeIdResolver. When integrating into Jackson, the resolver must follow the SPI of your Jackson version and raise an appropriate mapping error if the type ID is absent from the registry. Never call Class.forName() on external data and never scan the classpath using client-supplied names.

## 14. Be Cautious with Id.DEDUCTION

JsonTypeInfo.Id.DEDUCTION lets Jackson infer the subtype from the set of properties present in JSON instead of reading an explicit discriminator. This avoids clients sending class names and only operates over subtypes known to the mapper.

However, deduction does not automatically make schemas safe if subtypes share overlapping fields or data permits multiple interpretations. If subtypes cannot be distinguished unambiguously, Jackson may throw an ambiguity error. When a contract needs readability, clear versioning, and testability, an explicit Id.NAME discriminator is usually easier to operate.

Even when using deduction, register a concrete set of subtypes and do not widen to arbitrary classes. Absence of a discriminator does not mean the mapper needs no allowlist.

## 15. Separate Mappers by Trust Boundary

An application may ingest multiple data sources:

- Public JSON from REST clients.
- Webhooks from partners.
- Messages from internal brokers.
- Snapshots or caches produced by the application itself.
- Import files uploaded by users.

These sources do not share the same level of trust. Do not use a single ObjectMapper with permissive default typing for all of them.

A clean design might separate them:

~~~java
ObjectMapper publicApiMapper = JsonMapper.builder()
        .addModule(new JavaTimeModule())
        .build();

ObjectMapper internalMapper = JsonMapper.builder()
        .addModule(new JavaTimeModule())
        // Add only tightly scoped and tested internal compatibility config.
        .build();
~~~

The example above enables no default typing. If a legacy internal format genuinely requires polymorphic metadata, configure it on a dedicated mapper and constrain subtypes. Mappers reading public requests should have explicit DTOs and type registries, without inheriting permissive settings just because an internal mapper requires them.

Centralize mapper construction at the composition root. Do not instantiate new mappers per request, and do not mutate singleton mapper settings after concurrent use begins.

## 16. Additional Controls Beyond Subtype Allowlists

A subtype allowlist addresses class selection, yet JSON can still exhaust resources or violate business validity. At the boundary, add suitable controls:

- HTTP body/message size limits.
- Nesting depth and collection element limits.
- String length, number length, and value range checks.
- Rejecting unknown properties if the contract requires strict schemas.
- Validating objects after binding before calling services.
- Timeouts and resource limits for parsing large inputs.
- Never logging raw payloads containing secrets.
- Keeping Jackson and related dependencies updated with supported security patches.

Do not substitute size checks for an allowlist, and do not substitute an allowlist for business validation. Each layer handles a distinct category of risk.

## 17. Testing the Allowlist and Rejection Behavior

Security tests must prove both sides: valid subtypes deserialize properly; type IDs outside the list are rejected.

Example with IncomingCommand annotated with JsonTypeInfo and JsonSubTypes:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.exc.InvalidTypeIdException;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class IncomingCommandSecurityTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void acceptsRegisteredLogicalType() throws Exception {
        IncomingCommand command = mapper.readValue(
                """
                {
                  "kind": "create-account",
                  "username": "an"
                }
                """,
                IncomingCommand.class
        );

        assertInstanceOf(CreateAccount.class, command);
    }

    @Test
    void rejectsUnknownTypeId() {
        assertThrows(InvalidTypeIdException.class, () ->
                mapper.readValue(
                        """
                        {
                          "kind": "unknown-command",
                          "username": "an"
                        }
                        """,
                        IncomingCommand.class
                )
        );
    }

    @Test
    void doesNotAcceptClassNameAsLogicalType() {
        assertThrows(InvalidTypeIdException.class, () ->
                mapper.readValue(
                        """
                        {
                          "kind": "java.lang.Runtime",
                          "username": "an"
                        }
                        """,
                        IncomingCommand.class
                )
        );
    }
}
~~~

The third test confirms a class name is not accepted as a valid type ID. It does not prove the entire mapper is safe if default typing is enabled elsewhere on that mapper. Audit the application's actual mapper configuration, not just a single test on a base interface.

Additional tests should cover:

- Each registered logical type instantiates the expected class.
- Missing type IDs are handled per published policy.
- Unknown type IDs are rejected.
- Subtypes outside the base type hierarchy are rejected.
- No custom resolver uses reflection on external data.
- No permissive default typing is enabled on mappers reading public input.
- Public mappers do not inherit unneeded modules/validators from internal mappers.
- DTO constructors and setters trigger no unintended side effects.
- Deeply nested or oversized JSON is bounded per boundary policy.

## 18. Safe Polymorphic Deserialization Design Process

When an API must read an interface or abstract class from JSON, follow this sequence:

1. **Identify base types:** which types genuinely require multiple implementations?
2. **Enumerate valid subtypes:** list every data class the application accepts.
3. **Choose logical type IDs:** use stable business names, never class names.
4. **Register the allowlist:** JsonSubTypes, NamedType, or static resolver.
5. **Scope metadata:** attach metadata only on needed base types/properties, not globally.
6. **Reject unknown type IDs:** fail closed or use a defined safe unknown envelope.
7. **Audit side effects:** subtypes must be pure data DTOs with no business execution in constructors/setters.
8. **Authorize after binding:** a valid type ID does not imply the sender has permission.
9. **Control resources:** limit payload size, depth, and element counts.
10. **Test the real mapper:** verify the allowlist and all polymorphic paths.
11. **Manage versions:** adding a type ID is a contract change requiring review and testing.
12. **Maintain dependencies:** track patches for Jackson and libraries present on the classpath.

## 19. Comparing Options

| Approach | Level of Control | Recommendation for External Data |
|---|---|---|
| Id.NAME with subtype allowlist | Clear logical names and allowed class set | Preferred |
| registerSubtypes() with logical names | Centralized allowlist in mapper config | Suitable |
| Id.DEDUCTION with registered subtypes | No class names, though inference can be ambiguous | Use only when schemas are clearly distinct |
| Id.CUSTOM with static registry | Implementation-dependent; can be tightly controlled | Only when the resolver truly enforces an allowlist |
| Id.CLASS | JSON carries Java class names | Avoid for public/untrusted input |
| Id.MINIMAL_CLASS | JSON remains coupled to class/package names | Avoid for public/untrusted input |
| Permissive default typing | Can widen instantiated classes across many properties | Never use with untrusted input |
| Default typing with narrow validator | Adds a control layer, yet complex and mapper-wide | Consider only for legacy after evaluation |
| JsonNode with explicit schema/dispatch | Application inspects discriminator and constructs concrete DTOs | Suitable for controlled dynamic payloads |

## 20. Conclusion

Polymorphic deserialization needs to know which subclass to instantiate, yet external data must never arbitrarily dictate Java class names. Use logical type IDs with an explicitly registered subtype allowlist; Id.NAME with JsonSubTypes or NamedType is usually the best choice for APIs and message contracts. Reject unknown type IDs, and avoid Id.CLASS, Id.MINIMAL_CLASS, and permissive default typing on mappers reading untrusted data. If a legacy system forces default typing, restrict it with a narrow PolymorphicTypeValidator, isolate mappers by trust boundary, and test every deserialization path. Finally, an allowed subtype only means the data may be bound: authorization, business validation, and resource limits must still be enforced at the application layer.
