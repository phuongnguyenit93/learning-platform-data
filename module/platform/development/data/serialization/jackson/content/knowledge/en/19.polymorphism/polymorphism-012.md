# Restricting Allowed Types When Using Type Information from External Data

Jackson supports polymorphic deserialization: JSON can carry a type identifier specifying which Java subtype to instantiate. This feature is useful when a property is declared as an interface, abstract class, or parent type while payloads can hold multiple variants.

When the type identifier arrives from a request, message broker, file, or external system, it is untrusted data. If payloads are allowed to choose Java class names broadly, the application might inadvertently permit instantiating classes outside the intended business model. Therefore, subtypes must be constrained with an explicit allowlist, logical type names should be preferred over class names, and global default typing should be avoided unless genuinely required.

## 1. What Is Polymorphic Deserialization?

Suppose a system has multiple payment methods. The methods share a parent type while carrying different fields:

- Card payments have `cardToken`.
- Bank transfers have `bankCode` and `accountNumber`.

A DTO may declare:

~~~java
public class PaymentRequest {
    private PaymentMethod method;

    public PaymentMethod getMethod() {
        return method;
    }

    public void setMethod(PaymentMethod method) {
        this.method = method;
    }
}
~~~

Knowing only the declared type `PaymentMethod`, Jackson cannot infer whether to instantiate `CardPayment` or `BankTransfer` if the payload lacks a distinguishing rule.

Polymorphic deserialization adds type information to identify the subtype:

~~~json
{
  "method": {
    "kind": "card",
    "cardToken": "tok_123"
  }
}
~~~

The `kind` value is a type identifier. Jackson uses it to pick the corresponding registered Java class, then maps the remaining properties.

Processing flow:

~~~text
External JSON
       |
       v
Read type identifier: "card"
       |
       v
Look up allowed subtype
       |
       +----> Not in allowlist: reject
       |
       v
Instantiate CardPayment
       |
       v
Bind fields and return object
~~~

A type identifier should only select a type permitted by the application. It must never become an instruction to load or instantiate arbitrary classes present on the classpath.

## 2. Prefer Logical Type Names with Id.NAME

The safe and easy-to-govern approach is usually using logical names like `card` or `bank-transfer` instead of full class names.

Declaration on the parent type:

~~~java
import com.fasterxml.jackson.annotation.JsonSubTypes;
import com.fasterxml.jackson.annotation.JsonTypeInfo;

@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "kind"
)
@JsonSubTypes({
    @JsonSubTypes.Type(value = CardPayment.class, name = "card"),
    @JsonSubTypes.Type(value = BankTransfer.class, name = "bank-transfer")
})
public interface PaymentMethod {
}
~~~

Subtypes:

~~~java
public final class CardPayment implements PaymentMethod {
    private String cardToken;

    public CardPayment() {
    }

    public String getCardToken() {
        return cardToken;
    }

    public void setCardToken(String cardToken) {
        this.cardToken = cardToken;
    }
}

public final class BankTransfer implements PaymentMethod {
    private String bankCode;
    private String accountNumber;

    public BankTransfer() {
    }

    public String getBankCode() {
        return bankCode;
    }

    public void setBankCode(String bankCode) {
        this.bankCode = bankCode;
    }

    public String getAccountNumber() {
        return accountNumber;
    }

    public void setAccountNumber(String accountNumber) {
        this.accountNumber = accountNumber;
    }
}
~~~

Valid JSON:

~~~json
{
  "method": {
    "kind": "card",
    "cardToken": "tok_123"
  }
}
~~~

Or:

~~~json
{
  "method": {
    "kind": "bank-transfer",
    "bankCode": "VCB",
    "accountNumber": "001234"
  }
}
~~~

The list in `JsonSubTypes` is an explicit allowlist for `PaymentMethod`. Payloads can only select the declared logical names.

### 2.1. Registering Subtypes with ObjectMapper

Instead of the `JsonSubTypes` annotation, you can register subtypes on the mapper:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.jsontype.NamedType;

ObjectMapper mapper = new ObjectMapper();

mapper.registerSubtypes(
    new NamedType(CardPayment.class, "card"),
    new NamedType(BankTransfer.class, "bank-transfer")
);
~~~

The parent type still needs corresponding polymorphic metadata, such as `JsonTypeInfo` with `Id.NAME`. Programmatic registration is helpful when subtype lists are configured centrally or managed by modules.

Do not register in multiple places with conflicting logical names. Maintain one clear allowlist source so reviewers know exactly which types can be instantiated from external data.

### 2.2. Using JsonTypeName to Name Subtypes

You can place the logical name right on the subtype:

~~~java
import com.fasterxml.jackson.annotation.JsonTypeName;

@JsonTypeName("card")
public final class CardPayment implements PaymentMethod {
    // ...
}
~~~

`JsonTypeName` assigns a logical name to the type, while Jackson still needs to know that the subtype belongs to the permitted hierarchy, such as via `JsonSubTypes` or `registerSubtypes`. Placing `JsonTypeName` alone should not be treated as a mechanism that automatically scans and permits every class in the application.

## 3. Scoping Polymorphism to the Exact Property

Not every property of a DTO needs polymorphic typing. If only the `method` field has multiple variants, you can place `JsonTypeInfo` on the property rather than the entire parent type:

~~~java
public class PaymentRequest {
    @JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "kind"
    )
    @JsonSubTypes({
        @JsonSubTypes.Type(value = CardPayment.class, name = "card"),
        @JsonSubTypes.Type(value = BankTransfer.class, name = "bank-transfer")
    })
    private PaymentMethod method;

    public PaymentMethod getMethod() {
        return method;
    }

    public void setMethod(PaymentMethod method) {
        this.method = method;
    }
}
~~~

This scopes type metadata to a specific location. It is useful when the same interface is reused in multiple places yet only certain properties are allowed to accept dynamic subtypes.

If the rule applies consistently wherever `PaymentMethod` is used, declaring it on the parent type can be clearer. Whichever location you pick, the subtype list must be restricted and governed as part of the data contract.

## 4. What Happens When a Payload Sends an Invalid Type Identifier?

Suppose the allowlist only contains `card` and `bank-transfer`, while a payload sends:

~~~json
{
  "method": {
    "kind": "admin-command",
    "command": "..."
  }
}
~~~

Jackson finds no subtype named `admin-command`. Under standard settings, it refuses deserialization and normally throws `InvalidTypeIdException` (a subclass of `JsonMappingException`).

This can be verified with a test:

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.exc.InvalidTypeIdException;
import org.junit.jupiter.api.Test;

class PaymentPolymorphismTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void rejectsUnknownTypeId() {
        String json = """
            {
              "method": {
                "kind": "admin-command"
              }
            }
            """;

        assertThrows(
            InvalidTypeIdException.class,
            () -> mapper.readValue(json, PaymentRequest.class)
        );
    }
}
~~~

Never turn an unknown type identifier into a default subtype if doing so allows contract-violating payloads to be accepted silently. Only use `defaultImpl` when the fallback has specific, bounded, and tested business meaning.

Also never disable `FAIL_ON_INVALID_SUBTYPE` just to avoid exceptions. When a subtype is invalid, the application needs an intentional outcome: reject the request, convert into a validation error, or apply a designed fallback.

## 5. Avoid Id.CLASS and Id.MINIMAL_CLASS with External Data

Jackson has different type identifier strategies:

| Id strategy | Type Identifier Content | Remarks |
|---|---|---|
| `Id.NAME` | Logical name such as `card` | Easy to restrict via registered subtype list |
| `Id.CLASS` | Fully qualified Java class name | Lets external data specify class names on the classpath |
| `Id.MINIMAL_CLASS` | Shortened class name relative to package | Still relies on class names, not a logical allowlist |
| `Id.DEDUCTION` | Deduced from property set | Accepts no class names, though can be ambiguous if subtypes share structure |
| `Id.CUSTOM` | Value defined by `TypeIdResolver` | Can be safe if the resolver uses an allowlist registry and rejects all other names |

Example not to use for untrusted data:

~~~java
@JsonTypeInfo(
    use = JsonTypeInfo.Id.CLASS,
    include = JsonTypeInfo.As.PROPERTY,
    property = "@class"
)
private Object payload;
~~~

With `Id.CLASS`, the type identifier can hold a Java class name. If configuration permits, input data could ask Jackson to instantiate a class other than the concrete type the application intended to receive.

The risk is not limited to current classes. The application's classpath may contain libraries with classes exhibiting side effects upon instantiation or property binding. Certain gadget chains in libraries can lead to unintended consequences. Exact exploitability depends on present classes, library versions, base types, validators, and configuration; never treat merely using Jackson as proof that arbitrary class names are safe.

For JSON contracts controlled by external parties, prefer `Id.NAME` and a subtype allowlist. Avoid `Id.CLASS`/`Id.MINIMAL_CLASS`, especially when the base type is `Object` or a very broad type.

## 6. Default Typing Is a Mapper-Wide Configuration

Jackson has a default typing mechanism to automatically add type metadata for selected types, even when models do not declare `JsonTypeInfo` on individual properties.

API example:

~~~java
mapper.activateDefaultTyping(
    validator,
    ObjectMapper.DefaultTyping.NON_FINAL,
    JsonTypeInfo.As.PROPERTY
);
~~~

This configuration affects a broad set of types according to the `DefaultTyping` policy. If enabled on a mapper handling external requests, type metadata may be applied in far more positions than anticipated, including properties never designed as polymorphic contracts.

Common `DefaultTyping` choices:

| Option | General Scope |
|---|---|
| `JAVA_LANG_OBJECT` | Properties declared as `Object` |
| `OBJECT_AND_NON_CONCRETE` | `Object` and abstract/interface declared types |
| `NON_CONCRETE_AND_ARRAYS` | Non-concrete types and corresponding arrays |
| `NON_FINAL` | Most non-final types |
| `EVERYTHING` | Very broad scope, including other types |

Check exact names and scopes against your Jackson version. The takeaway is that choices like `NON_FINAL` or `EVERYTHING` can alter JSON formats widely and increase the number of places where payload type ids participate in object creation.

For new APIs, it is generally easier to govern polymorphism by marking only the exact interfaces or properties needing multiple subtypes, rather than turning on global default typing.

## 7. PolymorphicTypeValidator When Default Typing Is Truly Needed

Since Jackson 2.10, default typing uses a `PolymorphicTypeValidator` to decide which subtypes are permitted. In Jackson 2.x, `BasicPolymorphicTypeValidator` provides a builder for policies based on base types or subtypes.

Illustrative example of a narrow allowlist for two final subtype classes:

~~~java
import com.fasterxml.jackson.annotation.JsonTypeInfo;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.jsontype.BasicPolymorphicTypeValidator;
import com.fasterxml.jackson.databind.json.JsonMapper;

BasicPolymorphicTypeValidator validator =
    BasicPolymorphicTypeValidator.builder()
        .allowIfSubType(CardPayment.class)
        .allowIfSubType(BankTransfer.class)
        .build();

ObjectMapper mapper = JsonMapper.builder()
    .activateDefaultTyping(
        validator,
        ObjectMapper.DefaultTyping.OBJECT_AND_NON_CONCRETE,
        JsonTypeInfo.As.PROPERTY
    )
    .build();
~~~

The classes in this example are `final` so the allowlist cannot be widened via arbitrary subclasses. The validator must be designed around all polymorphic types the mapper actually has to handle; if the application has multiple hierarchies, an allowlist with only those two classes will reject all other types.

`BasicPolymorphicTypeValidator` supports matching by class, base type, or package/prefix name. Allowing an entire broad package means any class matching that condition can be accepted; use package prefixes only if the package is dedicated exclusively to trusted, tightly governed subtypes.

The snippet above illustrates how to attach a validator, not a recommendation to turn on global default typing for all requests. If only two `PaymentMethod` variants are needed, `Id.NAME` paired with an explicit subtype list is simpler and easier to audit.

### 7.1. Never Use LaissezFaireSubTypeValidator for Untrusted Input

Some legacy examples use `LaissezFaireSubTypeValidator` to permit subtypes without a meaningful allowlist. That is not an appropriate choice for external data.

A validator must answer: "Is this specific subtype in the set of classes the application intentionally allows?" If the answer is merely "the class exists and is assignable to the base type," the policy is far too broad for a trust boundary.

### 7.2. Package-Based Allowlists Have Limits

A package prefix like `com.example.dto.safe` can be convenient when there are many subtypes. However, if a developer adds a new class into that package, the new class automatically enters the allowlist without any change at the security configuration site.

Therefore:

- Prefer registering individual subtypes when counts are small and contracts are stable.
- If using package allowlists, reserve a dedicated package containing only safe data types.
- Review every new class added to a trusted package.
- Never allow broad packages like `java.`, `org.`, or `com.` simply because they hold needed DTOs.
- Test that classes outside the allowlist are rejected.

## 8. Using TypeIdResolver with a Closed Registry

When custom type name mapping rules are required, `TypeIdResolver` can be used. The resolver should look up from a static or application-controlled registry.

Conceptual registry example:

~~~java
private static final Map<String, Class<? extends PaymentMethod>> ALLOWED_TYPES =
    Map.of(
        "card", CardPayment.class,
        "bank-transfer", BankTransfer.class
    );
~~~

The resolver must return a type only when the id exists in the map. For missing ids, throw an error rather than concatenating strings to form a class name, calling `Class.forName`, or searching for arbitrary classes.

Rules for resolvers:

1. Use stable logical names.
2. Maintain an explicit map from id to subtype.
3. Reject `null`, blank, or unknown ids.
4. Never derive class names from input.
5. Never use reflection to load arbitrary classes.
6. Verify the subtype belongs to the right base type and is allowed in the registry.

`TypeIdResolver` is useful when type IDs have complex compatibility rules, though it is not inherently safe on its own. All security depends on how the resolver looks up and rejects input.

## 9. Id.DEDUCTION Is Not a Mechanism for Allowing Arbitrary Classes

Another option is letting Jackson deduce the subtype from properties present in JSON:

~~~java
@JsonTypeInfo(use = JsonTypeInfo.Id.DEDUCTION)
@JsonSubTypes({
    @JsonSubTypes.Type(CardPayment.class),
    @JsonSubTypes.Type(BankTransfer.class)
})
public interface PaymentMethod {
}
~~~

The payload does not need a `kind` field:

~~~json
{
  "cardToken": "tok_123"
}
~~~

Jackson inspects the property set to select a matching subtype from the known set. This approach requires no class name in the payload, yet still requires a registered subtype list.

Limitations:

- If subtypes share overlapping properties or payloads omit distinguishing fields, Jackson may fail to deduce.
- Adding fields to subtypes can affect distinguishability.
- Schemas become harder to read without an explicit discriminator.
- It does not replace data validation after subtype selection.

Use deduction when variant structures are genuinely distinct and the contract forbids a discriminator. For public APIs, a logical discriminator such as `kind` is easier to document and more stable.

## 10. Type Metadata Is Not Business Validation

An allowlist only restricts which classes can be instantiated. It does not prove the subtype's data is valid.

For example, `kind = card` is permitted, yet `cardToken` might be blank, malformed, or belong to an unauthorized account.

After deserialization, validation is still required:

~~~java
public void validate(PaymentMethod method) {
    if (method instanceof CardPayment card) {
        if (card.getCardToken() == null
                || card.getCardToken().isBlank()) {
            throw new IllegalArgumentException("cardToken is required");
        }
    } else if (method instanceof BankTransfer transfer) {
        if (transfer.getBankCode() == null
                || transfer.getBankCode().isBlank()) {
            throw new IllegalArgumentException("bankCode is required");
        }

        if (transfer.getAccountNumber() == null
                || transfer.getAccountNumber().isBlank()) {
            throw new IllegalArgumentException("accountNumber is required");
        }
    }
}
~~~

In real applications, Bean Validation or service/domain-layer validators can be used. Distinguish among:

- **Subtype allowlist:** which Java types are allowed to be instantiated?
- **Deserialization validation:** do properties have the right types and structure?
- **Business validation:** are values valid according to domain rules?
- **Authorization:** is the sender permitted to execute the corresponding action?

Never substitute one layer of checks for another. A payload with a valid subtype can still contain dangerous or business-unauthorized data.

## 11. Restricting Polymorphic Data in Broad Types

Be especially careful with properties declared as `Object`:

~~~java
public class Message {
    private Object payload;

    public Object getPayload() {
        return payload;
    }

    public void setPayload(Object payload) {
        this.payload = payload;
    }
}
~~~

`Object` permits a vast number of Java types. If default typing is enabled or class names from input are accepted here, the range of selectable types can be far too wide.

If the schema is known, replace `Object` with a concrete type or an interface carrying a subtype allowlist:

~~~java
public class Message {
    private PaymentMethod payload;

    public PaymentMethod getPayload() {
        return payload;
    }

    public void setPayload(PaymentMethod payload) {
        this.payload = payload;
    }
}
~~~

This declaration narrows the hierarchy and lets Jackson apply metadata only to designed types.

If a genuinely dynamic JSON field is needed, using `JsonNode` or `Map<String, JsonNode>` typically preserves data as a JSON tree without asking Jackson to instantiate arbitrary classes.

## 12. Handling Unknown Type Ids Intentionally

Three situations must be distinguished:

| Situation | Behavior to Consider |
|---|---|
| Type id is in the allowlist | Deserialize the corresponding subtype |
| Type id is unknown or forged | Reject with a clear mapping error |
| System needs to forward future subtypes not yet understood | Preserve raw JSON/`JsonNode` or intermediate envelope |

If unknown data must be forwarded, creating a fake Java subtype is not always necessary. You can hold unknown JSON as a `JsonNode` or raw payload inside an envelope class, then forward according to an explicit policy.

Do not use a generic `defaultImpl` for all unknown type ids if it discards the discriminator or lets malformed payloads masquerade as valid subtypes. If a dedicated `UnknownPayment` exists, design it as a safe data type that performs no sensitive behavior and preserves necessary data when forwarding is the goal.

## 13. Testing the Allowlist

A test suite should cover both allowed subtypes and rejected subtypes.

~~~java
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.junit.jupiter.api.Assertions.assertThrows;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.exc.InvalidTypeIdException;
import org.junit.jupiter.api.Test;

class PaymentTypeAllowlistTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void acceptsRegisteredSubtype() throws Exception {
        PaymentRequest request = mapper.readValue(
            """
            {
              "method": {
                "kind": "card",
                "cardToken": "tok_123"
              }
            }
            """,
            PaymentRequest.class
        );

        assertInstanceOf(CardPayment.class, request.getMethod());
    }

    @Test
    void rejectsUnregisteredSubtype() {
        String json = """
            {
              "method": {
                "kind": "admin-command"
              }
            }
            """;

        assertThrows(
            InvalidTypeIdException.class,
            () -> mapper.readValue(json, PaymentRequest.class)
        );
    }
}
~~~

Besides these two baseline tests, consider adding:

- Test serializing subtypes into expected logical type IDs.
- Test type ids with wrong casing if the contract is case-sensitive.
- Test missing discriminator.
- Test `null` or blank type ids.
- Test payloads with invalid fields inside a valid subtype.
- Test classes outside the allowed package/allowlist.
- Test when adding a new subtype to ensure registry changes are intentional.

Security tests should confirm disallowed types are rejected before business logic runs.

## 14. Principles for Safe Implementation

When external data contains type information, apply these principles:

1. Prefer `JsonTypeInfo.Id.NAME` with a business-meaningful discriminator.
2. Declare subtypes via `JsonSubTypes` or `registerSubtypes`; keep the registry small and explicit.
3. Avoid `Id.CLASS` and `Id.MINIMAL_CLASS` for untrusted payloads.
4. Never enable global default typing if only a few properties need polymorphism.
5. If default typing is strictly required, provide a `PolymorphicTypeValidator` with a narrow allowlist.
6. Avoid `LaissezFaireSubTypeValidator` or validators permitting all subtypes.
7. Never let input drive `Class.forName`, package names, or classloaders.
8. Do not use `Object` for payloads when a concrete base interface can be declared.
9. Reject unknown type ids unless a safe fallback is explicitly designed.
10. Validate fields, size, depth, and business permissions after selecting the subtype.
11. Keep Jackson updated for security fixes and align modules to compatible major/versions.
12. Test valid types, out-of-allowlist types, and malformed payload variants.

## 15. Key Takeaways

- Polymorphic deserialization uses a type identifier to pick a subtype of an interface or abstract class.
- Type id data from external sources is untrusted input; it must be checked before instantiating a subtype.
- Prefer `Id.NAME` and logical discriminators like `card` or `bank-transfer`.
- `JsonSubTypes` or `registerSubtypes` defines the exact subtype set the application actively supports.
- Avoid `Id.CLASS`/`Id.MINIMAL_CLASS` when external payloads can control class names.
- Default typing has a broad scope; if unavoidable, constrain it with a narrow `PolymorphicTypeValidator` allowlist.
- Do not treat broad package prefixes or `LaissezFaireSubTypeValidator` as safe allowlists.
- Unknown type ids should be rejected or kept as raw JSON under an explicit forwarding policy.
- Allowlists only govern which classes get instantiated; data validation and business authorization are still required.
