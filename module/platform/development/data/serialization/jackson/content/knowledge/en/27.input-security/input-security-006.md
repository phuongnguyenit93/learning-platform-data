# Evaluating Default Typing and Restricting Types with PolymorphicTypeValidator

Jackson typically deserializes a JSON object into a Java type specified by the application. When the target type is an interface, abstract class, or Object, a JSON object can correspond to multiple implementation classes. To know which subtype to instantiate, Jackson needs type metadata. Polymorphic typing lets JSON carry type information, whereas default typing can automatically emit type metadata for many Java types without annotating every class.

That convenience brings security risks. If an application accepts type IDs containing class names from untrusted data, input can ask Jackson to instantiate unintended classes present on the classpath. For this reason, Jackson provides PolymorphicTypeValidator to restrict allowed base types and subtypes while resolving polymorphic type IDs.

This lesson explains where default typing operates, its application modes, how validators inspect types, how to build narrow allowlists with BasicPolymorphicTypeValidator, and remaining limitations. For JSON from HTTP clients, webhooks, or external message brokers, treat default typing as a security decision at the data boundary, not merely a convenience option for preserving Java types.

## 1. Why Does Jackson Need Polymorphic Type Metadata?

Suppose a model has a base type:

~~~java
public abstract class Payment {
    private BigDecimal amount;

    public BigDecimal getAmount() {
        return amount;
    }

    public void setAmount(BigDecimal amount) {
        this.amount = amount;
    }
}
~~~

Two subtypes have distinct fields:

~~~java
public class CardPayment extends Payment {
    private String lastFourDigits;

    public String getLastFourDigits() {
        return lastFourDigits;
    }

    public void setLastFourDigits(String lastFourDigits) {
        this.lastFourDigits = lastFourDigits;
    }
}

public class BankTransferPayment extends Payment {
    private String bankCode;

    public String getBankCode() {
        return bankCode;
    }

    public void setBankCode(String bankCode) {
        this.bankCode = bankCode;
    }
}
~~~

A property declared with type Payment can hold either subtype:

~~~java
public class PaymentRequest {
    private Payment payment;

    public Payment getPayment() {
        return payment;
    }

    public void setPayment(Payment payment) {
        this.payment = payment;
    }
}
~~~

If the JSON contains only data:

~~~json
{
  "payment": {
    "amount": 125000,
    "bankCode": "VCB"
  }
}
~~~

Jackson needs to know whether the inner object should become CardPayment or BankTransferPayment. Inspecting present fields alone is not a reliable way to select a subtype: fields can be omitted, extended, or collide in name across subtypes.

An explicit discriminator solves the problem:

~~~json
{
  "payment": {
    "type": "bank_transfer",
    "amount": 125000,
    "bankCode": "VCB"
  }
}
~~~

With an explicit declaration, the application can use JsonTypeInfo.Id.NAME and map bank_transfer to BankTransferPayment. This is usually the easiest approach to control for public JSON contracts.

Default typing is another approach: Jackson automatically inserts type metadata for properties belonging to selected type categories, typically using Java class names as type IDs. It avoids adding JsonTypeInfo to every model, yet the wire format couples tightly to Java implementations and requires an appropriate validator during deserialization.

## 2. What Does Default Typing Do?

Default typing is the mechanism by which Jackson automatically applies polymorphic type information to properties matching a default typing policy. During serialization, the type ID is written alongside the data; during deserialization, Jackson reads the type ID to determine the concrete subtype.

In Jackson 2.x, the primary API is:

~~~java
mapper.activateDefaultTyping(
        polymorphicTypeValidator,
        ObjectMapper.DefaultTyping.NON_FINAL,
        JsonTypeInfo.As.WRAPPER_ARRAY
);
~~~

Arguments include:

- PolymorphicTypeValidator: policy deciding which base types and subtypes are permitted.
- DefaultTyping: the scope of Java types receiving type metadata.
- JsonTypeInfo.As: how type metadata is positioned in JSON.

Default typing differs from @JsonTypeInfo annotations attached to a specific class or property. Annotations typically scope polymorphism to declared locations. Default typing can affect many properties broadly across the mapper according to the chosen mode.

### 2.1. JSON Shape Examples

With WRAPPER_ARRAY inclusion, the type ID typically appears in an array wrapping the value:

~~~json
[
  "com.example.api.BankTransferPayment",
  {
    "amount": 125000,
    "bankCode": "VCB"
  }
]
~~~

This illustrates the shape of type metadata. Actual class names depend on the application. With default typing, type IDs are usually tied to Java classes, so changing packages or class names can break compatibility with older payloads.

If As.PROPERTY is chosen for objects, metadata can appear as a property:

~~~json
{
  "@class": "com.example.api.BankTransferPayment",
  "amount": 125000,
  "bankCode": "VCB"
}
~~~

WRAPPER_ARRAY is often better suited when a wrapper representation must carry type metadata across diverse JSON value shapes. As.PROPERTY has limitations for certain scalar/container shapes; choose an inclusion suitable for your data types and inspect the actual wire output.

### 2.2. Default Typing Is Not Required for All JSON

If a model has a clear schema and only a few polymorphic properties, using JsonTypeInfo with logical type names is usually cleaner and more stable. Default typing is generally considered for internal systems needing round-trip of general object graphs or compatibility with an existing Java-centric format.

Do not enable default typing merely to avoid declaring subtypes on a few DTOs. Its impact scope can be far broader than intended.

## 3. DefaultTyping Modes

ObjectMapper.DefaultTyping determines which declared type groups receive type metadata. Mode names are easy to misread; what matters is understanding the declared type scope, not just looking at runtime classes.

| Mode | General Meaning |
|---|---|
| JAVA_LANG_OBJECT | Focuses on properties declared as Object |
| OBJECT_AND_NON_CONCRETE | Includes Object and non-concrete declared types such as interfaces/abstract classes |
| NON_CONCRETE_AND_ARRAYS | Includes non-concrete types and corresponding arrays per Jackson's rules |
| NON_FINAL | Broader scope, applying to many non-final declared types |
| EVERYTHING | Broadest scope among default typing choices, excluding natural/primitive types handled specially by Jackson |

Exact eligibility rules can have exceptions by Jackson version and type category. Consult the Javadoc for your exact version rather than treating this table as a substitute for the API contract.

### 3.1. JAVA_LANG_OBJECT

This mode is useful when a model has properties declared as Object and needs to preserve the runtime type of values. Example:

~~~java
public class AuditEntry {
    private Object details;

    public Object getDetails() {
        return details;
    }

    public void setDetails(Object details) {
        this.details = details;
    }
}
~~~

When reading details back, Jackson needs type metadata to know which concrete class the object actually is. However, Object is a very broad base type. If input data is untrusted, allowing arbitrary subtypes of Object poses a major risk.

### 3.2. OBJECT_AND_NON_CONCRETE

This mode targets declared types that do not specify a concrete implementation on their own, such as interfaces or abstract classes, along with Object per Jackson's rules.

For example, a property declared as Payment or the List interface. During deserialization, type metadata helps determine the concrete implementation.

Do not confuse this with Jackson needing type metadata for every property. Properties with concrete declared types usually do not need a subtype ID to identify the target class.

### 3.3. NON_CONCRETE_AND_ARRAYS

This mode extends handling to arrays of non-concrete types per the corresponding policy. If an application uses complex collection/array structures, inspect the actual output and behavior on your Jackson version rather than guessing from the mode name alone.

### 3.4. NON_FINAL

NON_FINAL has a broad scope and easily attaches type metadata to many models without the application author noticing. It is not a safe default choice for general APIs.

A non-final class can be extended by other subtypes. If type IDs from JSON select the class, the validator must tightly constrain which subtypes are accepted.

### 3.5. EVERYTHING

EVERYTHING is the widest mode and is rarely necessary for standard API applications. Overly broad metadata couples payloads strongly to the Java class model, increases compatibility complexity, and expands the surface requiring control.

Select the narrowest scope that meets requirements. Do not use a wide mode to compensate for unclear modeling.

## 4. Security Risks of Polymorphic Deserialization

Polymorphic deserialization can instantiate the subtype indicated by a type ID. If an application lets external data select arbitrary class names on the classpath, Jackson can be instructed to instantiate classes never designed to serve as input DTOs.

Certain library classes execute special behavior in constructors, setters, getters, or callbacks. Combined with overly broad polymorphic configuration, such types can serve as gadgets in deserialization exploit chains. Depending on classpath and configuration, consequences can include reading/writing resources, network access, unintended execution, or resource exhaustion.

The risk does not stem merely from class names appearing in JSON. What matters is that input can steer which types are instantiated inside the server process.

### 4.1. Why Are Class Names in Input a Problem?

Example payload carrying a type ID:

~~~json
[
  "com.some.library.SomeRuntimeType",
  {
    "property": "value"
  }
]
~~~

If the validator and polymorphic policy permit it, Jackson can resolve that class and deserialize data into it. Applications must not let clients select arbitrary Java classes simply because those classes reside on the classpath.

Class names are also implementation details. Package refactoring, module reorganization, or dependency upgrades can alter which classes are resolvable. That makes class-based JSON contracts less stable than logical type IDs.

### 4.2. Never Use LaissezFaireSubTypeValidator for Untrusted Data

LaissezFaireSubTypeValidator is a permissive validator that essentially imposes no strict subtype allowlist. It can appear in old examples or legacy configurations, yet must not be treated as a safeguard for default typing on external input.

Similarly, older enableDefaultTyping APIs were deprecated in Jackson 2.x to steer applications toward activateDefaultTyping with an explicit validator. Simply swapping the old API for the new API while passing a permissive validator does not make the configuration safe.

### 4.3. What Risks Does PolymorphicTypeValidator Mitigate?

The validator controls which types may participate in polymorphic type resolution. It helps reject out-of-policy type IDs or subtypes before data binds into those classes.

The validator does not replace other JSON protections:

- It does not limit request size or JSON depth.
- It does not validate business fields.
- It does not enforce user authorization on objects.
- It does not prevent logic bugs within an allowlisted subtype.
- It does not replace parser constraints, timeouts, or collection bounds.
- It does not turn class-name type IDs into a stable wire contract.

## 5. At What Stages Does PolymorphicTypeValidator Check?

PolymorphicTypeValidator defines three main validation stages. Each stage can return one of three outcomes:

| Outcome | Meaning |
|---|---|
| ALLOWED | Current type or decision is permitted; deeper checks may be skipped |
| DENIED | Rejects type resolution |
| INDETERMINATE | Not enough information; Jackson must proceed to the next check |

Core methods:

- validateBaseType(...): checks the declared base type to which polymorphic handling applies.
- validateSubClassName(...): checks the subtype name from the type ID before resolving the class.
- validateSubType(...): checks the subtype class after the name has been resolved to a Java type.

### 5.1. Checking the Base Type

The base type is the type declared on the property or data site—for example, a field declared as Object, Payment, or an interface.

If the validator returns ALLOWED for a base type, it can mean every subtype within that base type is permitted without further checks. Therefore, do not allow a broad base type like Object if the goal is to restrict subtypes.

An overly broad base-type allow rule can neutralize the subtype allowlist you thought you configured.

### 5.2. Checking the Subtype Name Before Loading the Class

When the base type is not wholly allowed, Jackson may pass the type ID string to validateSubClassName(...). This offers an opportunity to reject a class name outside conventions before resolving the class.

For example, an application may expect payload types only within an internal class group. The validator can check a package prefix or naming rule.

Name checks enable early rejection, though string prefixes are not a foolproof allowlist if the package contains unsafe classes or similarly named packages exist.

### 5.3. Checking the Subtype After Resolution

If the name check returns INDETERMINATE, Jackson may resolve the class and invoke validateSubType(...). This check operates on the actual class, allowing verification of inheritance or concrete types.

An allowlist anchored on a safe base class is often helpful here: accept only subtypes that genuinely inherit from an application-controlled marker class.

### 5.4. Why Three Outcomes?

Three outcomes prevent the validator from having to decide purely from a single name string. It can:

1. Immediately reject invalid base types.
2. Permit a base type already proven safe.
3. Inspect the type ID string before loading any class.
4. If inconclusive, inspect the subtype class after resolution.

DENIED is a final rejection. INDETERMINATE does not mean permitted; it directs the validator to continue evaluating at a later stage.

## 6. Using BasicPolymorphicTypeValidator to Build an Allowlist

BasicPolymorphicTypeValidator is a built-in implementation allowing rules by base class, subtype class, package prefix, or pattern. In Jackson 2.x, its builder can construct a validator:

~~~java
BasicPolymorphicTypeValidator validator =
        BasicPolymorphicTypeValidator.builder()
                .allowIfSubType(TrustedPayload.class)
                .build();
~~~

In this example, TrustedPayload is an application-owned marker base class. Only subtype classes matching the chosen payload family are allowed under this rule.

Enabling default typing:

~~~java
ObjectMapper mapper = new ObjectMapper();

mapper.activateDefaultTyping(
        validator,
        ObjectMapper.DefaultTyping.NON_FINAL,
        JsonTypeInfo.As.WRAPPER_ARRAY
);
~~~

This is a technical example demonstrating how a validator restricts class-based type IDs. For APIs receiving public JSON, still consider avoiding default typing and using explicit logical type IDs instead.

### 6.1. Create a Dedicated Marker Base Class for Payloads

~~~java
public abstract class TrustedPayload {
    private String requestId;

    public String getRequestId() {
        return requestId;
    }

    public void setRequestId(String requestId) {
        this.requestId = requestId;
    }
}

public class UserPayload extends TrustedPayload {
    private String userId;

    public String getUserId() {
        return userId;
    }

    public void setUserId(String userId) {
        this.userId = userId;
    }
}

public class InvoicePayload extends TrustedPayload {
    private String invoiceId;

    public String getInvoiceId() {
        return invoiceId;
    }

    public void setInvoiceId(String invoiceId) {
        this.invoiceId = invoiceId;
    }
}
~~~

Subtypes must be actively governed by the application. Never place arbitrary classes into the marker hierarchy simply to bypass validator rejections.

### 6.2. Allowing Specific Subtypes

If there are only a few types, rules can target concrete classes:

~~~java
BasicPolymorphicTypeValidator validator =
        BasicPolymorphicTypeValidator.builder()
                .allowIfSubType(UserPayload.class)
                .allowIfSubType(InvoicePayload.class)
                .build();
~~~

Depending on the API overloads in your Jackson version, allowIfSubType(Class<?>) can allow a specific class or subtypes of that class. Confirm the exact semantics in your project version's Javadoc and prefer a narrow marker hierarchy when a group shares many subtypes.

Do not use allowIfBaseType(Object.class) as a shortcut. Object is too broad; if marked ALLOWED, the validator may skip the subtype checks you expect.

### 6.3. Allowing by Package Prefix

Class names can be constrained by package prefix:

~~~java
BasicPolymorphicTypeValidator validator =
        BasicPolymorphicTypeValidator.builder()
                .allowIfSubType("com.example.api.payload.")
                .build();
~~~

The trailing dot on the prefix matters: it prevents accidentally matching packages whose names start with the same prefix outside the intended namespace.

Package allowlists are broader than class allowlists. If the package holds utilities, helpers, or classes with non-DTO behavior, every class matching the prefix expands the accepted surface. Use this approach only when the package is governed as a trusted zone free of dangerous types.

## 7. Allowlist vs. Denylist: Which to Choose?

For polymorphic deserialization, allowlists are generally much easier to reason about than denylists.

An **allowlist** states explicitly which data types the application accepts. When adding a new subtype, the change must be reviewed and registered explicitly.

A **denylist** enumerates types known to be dangerous. Such a list can miss new classes introduced later by dependencies.

A strong policy typically includes:

- An application-owned marker base type.
- Deliberately registered subtypes.
- A validator that denies unlisted classes by default.
- Tests confirming valid classes deserialize and unlisted classes are rejected.
- A review process when adding dependencies or subtypes.

Do not assume a package prefix is automatically a safe allowlist. It is only safe if package contents and permission to add classes to that package are controlled.

## 8. Avoid Overly Broad Base-Type Allow Rules

BasicPolymorphicTypeValidator provides rules for base types and subtypes. The two rule categories mean different things:

- allowIfBaseType(...) can permit polymorphic handling whenever the declared base type matches the rule.
- allowIfSubType(...) restricts the actual subtype class or subtype name per configured rules.

Example to avoid:

~~~java
BasicPolymorphicTypeValidator validator =
        BasicPolymorphicTypeValidator.builder()
                .allowIfBaseType(Object.class)
                .build();
~~~

Because many dynamic properties are declared as Object, this rule is overly broad and can cause every subtype of Object to fall inside the accepted scope without the intended subtype gate.

Leave broad base types in a state requiring further checking, and allow only subtypes belonging to a safe hierarchy or an explicit class list.

## 9. How Do Default Typing and Explicit @JsonTypeInfo Differ?

Both enable polymorphism, yet their scope and contracts differ.

| Criterion | Default Typing | Explicit JsonTypeInfo |
|---|---|---|
| Where configured | Mapper-wide per DefaultTyping | Specific class or property |
| Type ID | Usually class names with default typing | Logical names, class names, or custom IDs |
| Scope | Can affect many properties | Only annotated sites and inherited rules |
| Wire format stability | Tightly coupled to Java classes/packages when using class IDs | Logical IDs can stay stable across refactors |
| Subtype control | PolymorphicTypeValidator and typing config | Subtype registry/validator depending on Id strategy |
| Best suited for | Certain Java-centric internal object graphs | API/event contracts with explicit schemas |

Explicit logical type example:

~~~java
@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "type"
)
@JsonSubTypes({
        @JsonSubTypes.Type(value = UserPayload.class, name = "user"),
        @JsonSubTypes.Type(value = InvoicePayload.class, name = "invoice")
})
public abstract class ApiPayload {
}
~~~

JSON:

~~~json
{
  "type": "invoice",
  "invoiceId": "INV-100"
}
~~~

Consumers do not need to know package or class names. This is usually the better design for inter-system APIs or user-submitted payloads.

## 10. PolymorphicTypeValidator Does Not Replace Business Subtype Registries

The validator answers: "Is this class permitted to participate in polymorphic deserialization?"

It does not fully answer: "Is this value a valid business kind for this specific API?"

For example, a class might reside in an allowed package yet should not be accepted on a particular endpoint. Conversely, a class permitted in an internal integration does not belong in a public API.

Separate control layers:

1. Parser constraints limit JSON size and structure.
2. PolymorphicTypeValidator restricts class/type resolution.
3. DTO/schema validation checks fields and value domains.
4. Authorization checks whether the caller is allowed to execute the business operation or access the entity.
5. Service/domain layers enforce business invariants.

A validator is not a universal firewall for all input data.

## 11. Applying Validators for Class-Based Type IDs

PolymorphicTypeValidator is especially important whenever a type ID can resolve to a Java class, such as with default typing or JsonTypeInfo.Id.CLASS / MINIMAL_CLASS.

With logical type IDs (JsonTypeInfo.Id.NAME), the application maps strings like user or invoice to registered subtypes. This avoids requiring JSON to specify full class names, prevents direct package coupling, and keeps subtype allowlists readable.

If class-based type IDs must be maintained in legacy systems:

- Use a narrow validator.
- Never use LaissezFaireSubTypeValidator for external data.
- Avoid allowing Object as a broad base type.
- Constrain the runtime classpath and dependencies.
- Audit permitted classes to ensure they are passive data models.
- Write tests rejecting unlisted classes.
- Evaluate migrating to logical type IDs if the contract permits.

## 12. Configuring Safe Mappers Per Specific Boundary

Do not enable default typing on a global mapper shared across multiple flows: public APIs, internal events, persistence caches, and file imports carry different trust levels.

If an internal integration genuinely requires default typing, create a separate mapper dedicated solely to that boundary:

~~~java
BasicPolymorphicTypeValidator validator =
        BasicPolymorphicTypeValidator.builder()
                .allowIfSubType(TrustedPayload.class)
                .build();

ObjectMapper internalPayloadMapper = new ObjectMapper();

internalPayloadMapper.activateDefaultTyping(
        validator,
        ObjectMapper.DefaultTyping.NON_FINAL,
        JsonTypeInfo.As.WRAPPER_ARRAY
);
~~~

This mapper must finish configuring before being shared across threads. Never toggle default typing per request on a mapper in concurrent use.

Public API mappers should have their own configuration, normally without default typing:

~~~java
ObjectMapper publicApiMapper = JsonMapper.builder()
        .addModule(new JavaTimeModule())
        .build();
~~~

For public APIs, use concrete DTOs and explicit logical discriminators when polymorphism is truly required.

## 13. Does Default Typing Affect Serialization?

Yes. Default typing governs both how type metadata is written and how it is read. During serialization, Jackson may emit type IDs to round-trip runtime subtypes. During deserialization, the validator decides whether the type ID is accepted.

PolymorphicTypeValidator is primarily a check during type resolution when reading. It is not a field filter or output-content inspector.

A payload serialized from a valid object in one application can still be rejected by a consumer whose validator does not allow that subtype. Producers and consumers must align on type metadata policies and subtype sets.

### 13.1. Changing Default Typing Mode Alters Wire Format

Switching from NON_FINAL to JAVA_LANG_OBJECT can drop type metadata from certain properties or apply it differently. Switching inclusion from WRAPPER_ARRAY to PROPERTY also changes JSON structure.

This constitutes a contract change. Verify JSON fixtures, compatibility tests, and consumers before rolling out changes.

### 13.2. Deactivation

Jackson 2.x offers deactivateDefaultTyping() to turn off configured default typing on a mapper. This does not strip explicit JsonTypeInfo annotations from models; annotations still trigger polymorphic handling where declared.

Do not call deactivateDefaultTyping() as a temporary per-request toggle on a mapper shared across threads. Create mappers pre-configured per boundary.

## 14. Handling Invalid or Disallowed Type IDs

When a type ID is rejected by the validator, Jackson aborts polymorphic type resolution and typically throws an exception in the InvalidTypeIdException/JsonMappingException family.

Distinguish these cases:

- Missing type ID where required.
- Syntactically present type ID whose class cannot be resolved.
- Resolvable class rejected by the validator.
- Allowed class incompatible with the base type.
- Valid class whose inner JSON fields fail to match.

These errors have distinct causes. Logs should retain the exception subtype, type ID if safe, base type, property path, and location. Never expose stack traces or internal classpath details to clients.

If unknown subtypes must be tolerated, design an explicit fallback model or read into JsonNode and handle unknown types deliberately. Never disable the validator or allow all classes to "fix" an unknown-subtype error.

## 15. Test Example: Allow Trusted Hierarchy, Reject External Classes

Suppose the application has a marker base class:

~~~java
public abstract class TrustedPayload {
    private String requestId;

    public String getRequestId() {
        return requestId;
    }

    public void setRequestId(String requestId) {
        this.requestId = requestId;
    }
}

public class UserPayload extends TrustedPayload {
    private String userId;

    public String getUserId() {
        return userId;
    }

    public void setUserId(String userId) {
        this.userId = userId;
    }
}

public class UnrelatedPayload {
    private String command;

    public String getCommand() {
        return command;
    }

    public void setCommand(String command) {
        this.command = command;
    }
}
~~~

Create the validator and mapper:

~~~java
static ObjectMapper createMapper() {
    BasicPolymorphicTypeValidator validator =
            BasicPolymorphicTypeValidator.builder()
                    .allowIfSubType(TrustedPayload.class)
                    .build();

    ObjectMapper mapper = new ObjectMapper();
    mapper.activateDefaultTyping(
            validator,
            ObjectMapper.DefaultTyping.NON_FINAL,
            JsonTypeInfo.As.WRAPPER_ARRAY
    );

    return mapper;
}
~~~

Round-trip test for a valid subtype:

~~~java
@Test
void shouldRoundTripTrustedSubtype() throws Exception {
    ObjectMapper mapper = createMapper();

    UserPayload payload = new UserPayload();
    payload.setRequestId("REQ-1");
    payload.setUserId("U-100");

    String json = mapper.writerFor(Object.class)
            .writeValueAsString(payload);

    Object restored = mapper.readValue(json, Object.class);

    assertInstanceOf(UserPayload.class, restored);
}
~~~

Testing rejection of a subtype outside the allowlist requires supplying a type ID for an unlisted class and verifying mapping fails. When writing tests in a real project, use the actual package name of your test class and your Jackson version; do not couple assertions to a specific error message string.

~~~java
@Test
void shouldRejectSubtypeOutsideAllowlist() {
    ObjectMapper mapper = createMapper();

    String json = """
            [
              "com.example.other.UnrelatedPayload",
              {"command":"run"}
            ]
            """;

    assertThrows(
            JsonMappingException.class,
            () -> mapper.readValue(json, Object.class)
    );
}
~~~

Tests must ensure the type ID in the fixture points to a class actually present on the test classpath. The objective is to verify the validator rejects the subtype, not to trigger a class-not-found error.

## 16. Common Configuration Mistakes

**Enabling default typing without passing a proper validator.** Legacy settings or permissive validators provide no meaningful allowlist.

**Using LaissezFaireSubTypeValidator with external data.** A permissive validator does not constrain class-name type IDs to a safe policy.

**Allowing base type Object.** Object is too broad; it can bypass the subtype checks the application expects.

**Using NON_FINAL or EVERYTHING without assessing scope.** Broad modes attach type metadata to many properties and widen the polymorphic deserialization surface.

**Allowing an entire package just because it is the DTO package.** Packages may hold unintended classes or change with dependencies/refactors. Restrict by marker hierarchy or concrete class allowlists whenever possible.

**Assuming the validator validates business fields.** The validator only gates type resolution; it does not replace schema validation, Bean Validation, or authorization.

**Assuming explicit logical type IDs require class-name validators like default typing.** Id.NAME maps logical names to registered subtypes; it does not ask input to supply package/class names.

**Sharing one mapper and toggling default typing per request.** Mappers must be configured prior to concurrent use; use separate mappers per trust boundary.

**Testing only valid payloads.** Test unlisted classes, bad type IDs, missing type IDs, and subtypes incompatible with the base type.

**Using default typing as the polymorphic solution for public APIs.** Explicit logical discriminators are usually more stable and easier to govern.

## 17. Recommended Approach for APIs Receiving Untrusted Data

For JSON sent by clients, webhooks, or partners, a safe workflow typically follows:

1. Define concrete input DTOs rather than deserializing into generic Object.
2. Use explicit discriminators with logical type names when subtypes are required.
3. Register allowed subtypes explicitly via annotations or modules.
4. Keep mapper-wide default typing disabled.
5. If legacy requires default typing, use a narrow PolymorphicTypeValidator allowlist and an isolated mapper.
6. Limit request size, nesting depth, token length, and collection sizes.
7. Validate fields and invariants after binding.
8. Enforce authorization at the service layer.
9. Log type IDs/paths safely, avoiding sensitive raw payloads.
10. Maintain tests rejecting unexpected subtypes across Jackson and dependency upgrades.

Even for internal events, identify trust boundaries. "Internal" does not imply every message is trustworthy: queues can receive messages from diverse producers, replay files can be modified, and producer credentials can be compromised.

## 18. When Is Default Typing Acceptable?

Default typing can have a place in tightly controlled systems, such as internal caches or Java-centric storage formats, when:

- Producers and consumers share the same trust boundary.
- Payloads cannot be arbitrarily modified by external users.
- The subtype set is controlled and the validator enforces a clear allowlist.
- The runtime classpath is curated.
- The format has versioning and migration support.
- Tests verify rejection of unlisted type IDs.
- Parser constraints and resource limits are enforced.

Even then, consider storing versioned DTO/event schemas or explicit logical discriminators instead of class names. This reduces coupling between persisted data and Java package structures.

## 19. Configuration Evaluation Checklist

Before enabling default typing, answer:

- Is preserving runtime subtypes during serialization/deserialization truly necessary?
- Can explicit JsonTypeInfo.Id.NAME be used instead?
- Does the mapper receive JSON from external users or external systems?
- Which DefaultTyping mode provides the narrowest scope meeting requirements?
- Does the validator allow broad base types like Object?
- Is the allowlist based on classes/hierarchies or package prefixes?
- Do allowed packages contain classes with side effects or dependency classes?
- Could package refactoring break type IDs?
- Are mappers isolated per trust boundary?
- Are there tests confirming valid subtypes pass and disallowed subtypes fail?
- Are parser constraints and business validation configured?
- Is there an upgrade and backward-compatibility plan?

If these questions cannot be answered clearly, do not enable default typing on untrusted data.

## 20. Conclusion

Default typing lets Jackson automatically insert polymorphic type metadata for declared types within a chosen scope. While convenient for certain internal object graphs, it can couple JSON to class names and widen input-driven subtype instantiation. On untrusted data, broad default typing or permissive validators create serious deserialization risks.

PolymorphicTypeValidator provides inspection stages for base types, subtype names, and resolved subtype classes, returning ALLOWED, DENIED, or INDETERMINATE. BasicPolymorphicTypeValidator can build allowlists by class hierarchy or package prefix; prefer narrow marker base classes, avoid allowing base type Object, and test rejected type IDs. Validators only govern type resolution—they do not replace parser constraints, validation, or authorization.

For public APIs and cross-system event contracts, explicit logical type IDs like user or invoice are usually far more stable and reviewable than class-name default typing. Use default typing only with clear technical justification, well-defined trust boundaries, isolated mappers, and an actively maintained allowlist policy.

## References

- [Jackson Databind — ObjectMapper API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/ObjectMapper.html)
- [Jackson Databind — PolymorphicTypeValidator API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/jsontype/PolymorphicTypeValidator.html)
- [Jackson Databind — BasicPolymorphicTypeValidator API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/jsontype/BasicPolymorphicTypeValidator.html)
- [Jackson Databind — DefaultTyping API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/ObjectMapper.DefaultTyping.html)
- [Jackson Annotations — JsonTypeInfo API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-annotations/latest/com/fasterxml/jackson/annotation/JsonTypeInfo.html)
- [Jackson Databind — Polymorphic Deserialization documentation](https://github.com/FasterXML/jackson-docs/wiki/JacksonPolymorphicDeserialization)
