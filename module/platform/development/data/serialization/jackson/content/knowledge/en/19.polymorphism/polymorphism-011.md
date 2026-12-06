# Distinguishing Stable Contract Type Names from Implementation Class Names

## 1. Why Are Polymorphic Type Names Part of the JSON Contract?

An API may return multiple variants of the same concept. For example, a payment transaction might use a bank card or a digital wallet. In Java, variants are typically modeled with a parent class or interface and multiple implementation classes:

    PaymentMethod
       ├── CardPayment
       └── WalletPayment

When Jackson serializes an object through the parent type, the consumer must know which variant the JSON represents in order to instantiate the right Java type during deserialization. This information is called a **type id** or **type discriminator**.

For example, JSON can carry a discriminator field:

    {
      "kind": "card",
      "lastFourDigits": "4242"
    }

The value `card` is a type name in the data contract. It describes the business variant the producer intends to send. The consumer can map that name to a concrete Java class, yet the class name does not need to appear in the JSON.

The key distinction is between:

- **Stable logical type name:** an identifier defined by the JSON contract, such as `card` or `wallet`.
- **Implementation class name:** a Java name such as `com.example.payment.CardPayment`.

Class names are implementation details of a particular software version. Logical type names are part of the protocol between producer and consumer. Placing class names directly into payloads means package changes or class renames can break reading stored data and cross-version compatibility.

## 2. Jackson Supports Multiple Type Id Strategies

Jackson uses the `JsonTypeInfo` annotation to specify how type information is written into JSON and used when reading JSON. The `use` attribute picks the type id strategy.

| Strategy | Type Id Content | Characteristics |
|---|---|---|
| `Id.NAME` | Logical name mapped to a subtype | Decouples the JSON contract from Java class names |
| `Id.CLASS` | Fully qualified Java class name, including package | Tightly couples payloads to class and package names |
| `Id.MINIMAL_CLASS` | Shortened class name relative to base package | Still depends on package structure |
| `Id.CUSTOM` | Value produced by a custom `TypeIdResolver` | Enables custom conventions, but mapping must be managed manually |
| `Id.DEDUCTION` | Infers subtype from JSON property set | Sends no explicit type id; relies on field structures distinguishing subtypes |

If the goal is a JSON contract that survives across Java refactorings, `Id.NAME` is generally the appropriate choice. Producers emit a business-meaningful identifier; each application version maps that identifier to its current implementation class.

## 3. Using Id.NAME with Explicit Subtype Names

The example below declares a `PaymentMethod` base type and two subtypes. `JsonTypeInfo` is placed on the base type so Jackson knows to apply type ids when handling objects via `PaymentMethod`.

~~~java
import com.fasterxml.jackson.annotation.JsonSubTypes;
import com.fasterxml.jackson.annotation.JsonTypeInfo;

@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "kind"
)
@JsonSubTypes({
        @JsonSubTypes.Type(
                value = CardPayment.class,
                name = "card"
        ),
        @JsonSubTypes.Type(
                value = WalletPayment.class,
                name = "wallet"
        )
})
public abstract class PaymentMethod {
}
~~~

Implementation classes:

~~~java
public class CardPayment extends PaymentMethod {
    private String lastFourDigits;

    public CardPayment() {
    }

    public CardPayment(String lastFourDigits) {
        this.lastFourDigits = lastFourDigits;
    }

    public String getLastFourDigits() {
        return lastFourDigits;
    }

    public void setLastFourDigits(String lastFourDigits) {
        this.lastFourDigits = lastFourDigits;
    }
}
~~~

~~~java
public class WalletPayment extends PaymentMethod {
    private String provider;

    public WalletPayment() {
    }

    public WalletPayment(String provider) {
        this.provider = provider;
    }

    public String getProvider() {
        return provider;
    }

    public void setProvider(String provider) {
        this.provider = provider;
    }
}
~~~

When serializing a variable with reference type `PaymentMethod`, Jackson writes the type id using the declared logical name:

~~~java
ObjectMapper mapper = new ObjectMapper();

PaymentMethod payment = new CardPayment("4242");
String json = mapper.writerFor(PaymentMethod.class)
        .writeValueAsString(payment);

System.out.println(json);
~~~

The JSON looks like:

~~~json
{
  "kind": "card",
  "lastFourDigits": "4242"
}
~~~

When reading back through the base type:

~~~java
PaymentMethod restored = mapper.readValue(json, PaymentMethod.class);

if (restored instanceof CardPayment card) {
    System.out.println(card.getLastFourDigits());
}
~~~

Jackson reads `kind`, looks up the subtype registered under name `card`, and instantiates `CardPayment`. The payload does not need to know Java packages or class names.

In the example, `writerFor(PaymentMethod.class)` clarifies that serialization occurs via the base type carrying polymorphic metadata. If serializing a variable whose static type is the implementation class directly, whether type metadata is applied depends on configuration and hierarchy annotations; when the contract requires a discriminator, test using the exact declared type the API actually uses.

## 4. Logical Names Must Be Chosen Explicitly

Do not let logical names accidentally depend on class names or Java naming conventions. Pick values that are meaningful in the business domain:

| Logical Name in JSON | Current Implementation Class |
|---|---|
| `card` | `CardPayment` |
| `wallet` | `WalletPayment` |
| `bank-transfer` | `BankTransferPayment` |

The names `card`, `wallet`, and `bank-transfer` are protocol identifiers. They can stay unchanged when Java classes are renamed or moved between packages.

Naming principles:

- Pick short, clear names independent of programming languages.
- Follow a consistent convention, such as lowercase with hyphens.
- Avoid using package names, module names, or class names as type id values.
- Never reuse an old type id for a different business meaning.
- Treat type ids as schema values that must be governed, tested, and kept compatible.

A type id should never be an arbitrary name chosen by clients to ask the server to instantiate any class. It must belong to the set of variants allowed by the contract.

## 5. Renaming Classes Without Changing the JSON Contract

Suppose version one uses the `CardPayment` class:

    package com.example.payment;

    public class CardPayment extends PaymentMethod {
        // ...
    }

Stored payload:

    {
      "kind": "card",
      "lastFourDigits": "4242"
    }

In a later version, the development team may rename the class to `BankCardMethod` or move it to another package:

    package com.example.billing.method;

    public class BankCardMethod extends PaymentMethod {
        // ...
    }

If the subtype mapping still declares logical name `card` for the new class, stored JSON continues to deserialize cleanly:

~~~java
@JsonSubTypes({
        @JsonSubTypes.Type(
                value = BankCardMethod.class,
                name = "card"
        ),
        @JsonSubTypes.Type(
                value = WalletPayment.class,
                name = "wallet"
        )
})
~~~

The `card` identifier in the contract remains unchanged. New producers and old consumers can keep exchanging payloads under the same schema as long as business fields stay compatible.

This is the main benefit of decoupling type ids from class names: internal refactorings do not force protocol or stored-data changes.

## 6. What Happens When Using Id.CLASS?

If using `Id.CLASS`, Jackson puts the full class name into JSON. For example:

~~~java
@JsonTypeInfo(
        use = JsonTypeInfo.Id.CLASS,
        include = JsonTypeInfo.As.PROPERTY,
        property = "@class"
)
public abstract class PaymentMethod {
}
~~~

The payload can contain:

~~~json
{
  "@class": "com.example.payment.CardPayment",
  "lastFourDigits": "4242"
}
~~~

The consumer must look up the class by the submitted name. This creates a direct dependency between JSON and the Java source structure:

- Moving packages breaks class names in old payloads so they no longer point to the current class.
- Renaming classes can make stored data unreadable without compatibility workarounds.
- The consumer needs the exact class name on its matching classpath.
- Payloads expose internal application structure.

`Id.MINIMAL_CLASS` shortens the name by making it relative to the declared type's base package. It still ties the type id to package structure and class names, so it does not solve implementation-independent contracts.

`Id.CLASS` can be useful in certain internal Java systems where both producer and consumer are tightly controlled and there is a specific reason to rely on class names. However, for long-lived stored JSON, public APIs, or services with independent release lifecycles, logical type names are more resilient.

## 7. Registering Subtypes Programmatically Instead of Annotations

Besides `JsonSubTypes`, logical names can be registered on `ObjectMapper` via `NamedType`:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.jsontype.NamedType;

ObjectMapper mapper = new ObjectMapper();
mapper.registerSubtypes(
        new NamedType(CardPayment.class, "card"),
        new NamedType(WalletPayment.class, "wallet")
);
~~~

The base type still needs `JsonTypeInfo` with `Id.NAME` so Jackson knows to use the name-based type id mechanism:

~~~java
@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "kind"
)
public abstract class PaymentMethod {
}
~~~

Programmatic registration is useful when:

- You want to centralize polymorphism configuration in a configuration module.
- You cannot modify domain classes or external library classes.
- You need Jackson Mix-ins or per-application configuration.
- You want to control the allowed subtype set on each `ObjectMapper`.

Ensure the mapper used to serialize and the mapper used to deserialize share the same type id conventions. If the producer emits `kind = card` but the consumer did not register that subtype, the consumer cannot instantiate the right variant.

## 8. Using JsonTypeName When Naming Directly on Subtypes

`JsonTypeName` lets you attach a logical name to a subtype class:

~~~java
import com.fasterxml.jackson.annotation.JsonTypeName;

@JsonTypeName("card")
public class CardPayment extends PaymentMethod {
    // ...
}
~~~

This name is Jackson metadata, not the Java class name. When the subtype is recognized by the resolver mechanism and appropriately registered, Jackson can use the declared name instead of the class name.

You can pick one management approach:

- Declare mappings centrally on the base type via `JsonSubTypes`.
- Place `JsonTypeName` on each subtype and register subtypes with the mapper.
- Register `NamedType` entries in mapper configuration.

Avoid maintaining multiple conflicting mapping sources. If the same subtype has multiple names attached, define which name is canonical for serialization and how legacy names are accepted during deserialization.

## 9. Formats for Including Type Ids in JSON

`JsonTypeInfo` also has an `include` attribute to choose the type id placement. Common formats:

| Include mode | Representation | Conceptual Example |
|---|---|---|
| `As.PROPERTY` | A property inside the object | `{"kind":"card","lastFourDigits":"4242"}` |
| `As.EXISTING_PROPERTY` | Uses a discriminator property already present in the model | Object has a `kind` field serialized as a regular property |
| `As.WRAPPER_OBJECT` | Type id acts as the key wrapping the payload | `{"card":{"lastFourDigits":"4242"}}` |
| `As.WRAPPER_ARRAY` | Type id is the first element in a wrapper array | `["card",{"lastFourDigits":"4242"}]` |
| `As.EXTERNAL_PROPERTY` | Type id sits beside the property holding the polymorphic value | `{"paymentKind":"card","payment":{...}}` |

`As.PROPERTY` is readable and common for JSON APIs. `As.WRAPPER_OBJECT` or `As.WRAPPER_ARRAY` can fit when a schema expresses variants using wrapper structures. `As.EXTERNAL_PROPERTY` is useful in models holding multiple related fields.

Choose a format based on the API contract and test actual payloads. Changing the include mode alters the JSON structure, making it a schema change rather than a simple configuration refactor.

### The visible Attribute

With `As.PROPERTY`, Jackson uses the type id to pick the subtype by default and does not necessarily assign it to a same-named Java field. The `visible` attribute of `JsonTypeInfo` controls whether the type id continues to be forwarded into deserialization as a normal property.

If `visible = true` is set, the implementation class can receive the discriminator value into a matching property. Only enable it when the model genuinely needs to retain the type id as regular data; otherwise, the default is simpler.

## 10. Handling Unknown Type Ids

With `Id.NAME`, the consumer must recognize the submitted type id. If the payload contains:

    {
      "kind": "crypto-wallet",
      "address": "..."
    }

yet the mapper has no subtype registered under `crypto-wallet`, Jackson normally throws `InvalidTypeIdException` during deserialization.

This differs from an unknown property:

| Situation | Example | Error/Mechanism |
|---|---|---|
| Unknown property | Has field `loyaltyLevel` not declared by the class | `FAIL_ON_UNKNOWN_PROPERTIES` |
| Unknown type id | `kind = crypto-wallet` yet subtype is unregistered | `InvalidTypeIdException` / type id resolution |
| Known type, unknown property | `kind = card` yet payload has a new field | Subtype's unknown-property policy |
| Known type, invalid value | `kind = card` yet `lastFourDigits` has an invalid object type | Property mapping/coercion error |

Do not automatically turn any unknown type id into a default subtype if their business semantics are not equivalent. For instance, you cannot safely treat an unknown payment method as `CardPayment` just to avoid read errors.

If legacy type ids must be supported, add intentional compatibility mappings while keeping one canonical name for writing. If unknown variants must be preserved intact for forwarding, read the envelope or payload into a `JsonNode` and treat the discriminator as open data instead of forcing it into an unsuitable subtype.

## 11. Logical Names Support Independent Producer and Consumer Versioning

Suppose a system has these versions:

| Version | Emitted Type Id | Java Class |
|---|---|---|
| Producer v1 | `card` | `CardPayment` |
| Producer v2 | `card` | `BankCardMethod` |
| Consumer v1 | `card` | `CardPayment` |
| Consumer v2 | `card` | `BankCardMethod` |

Different versions can use different Java classes while agreeing on the name `card`, provided field structures and subtype semantics remain compatible.

If a new version introduces a variant such as `bank-transfer`, a new type id can be added without altering `card` or `wallet`. Old consumers need an explicit policy for unknown type ids: reject, forward as a JSON tree, or handle with a business-valid fallback.

Do not change the `card` type id to `bank-card` just because the Java class was renamed. If a protocol identifier must be renamed, follow a migration plan:

1. Define the new name and rollout schedule.
2. Update consumers to accept both old and new names during a transition period.
3. Switch producers to emit the new name only after required consumers are deployed.
4. Monitor payload volume still using the old name.
5. Remove the old name after the compatibility window expires and old data has been processed.

If multiple aliases must be accepted for the same subtype, use a custom `TypeIdResolver` or an adapter at the data boundary. Ensure the serializer always emits a single canonical name so new payloads do not oscillate between multiple names.

## 12. Security When Handling Type Metadata

Type ids from JSON can influence which classes Jackson instantiates. Therefore, untrusted data must never arbitrarily dictate which implementation classes get instantiated.

Key principles:

- Prefer `Id.NAME` with an explicitly registered subtype set for external JSON contracts.
- Register only subtypes the application genuinely permits.
- Validate permissions and data after deserialization; knowing a type id is valid does not mean the request is business-valid.
- Avoid enabling broad default typing on untrusted payloads.
- If a system requires default typing, use `PolymorphicTypeValidator` with a narrow allowlist and evaluate configuration against the exact Jackson version.
- Never use client-sent class names as an arbitrary class selection mechanism.

`Id.CLASS` and default typing introduce risk when input data can specify classes on the classpath. Jackson provides polymorphic typing safeguards via validators, yet the application must still configure allowlists properly. Using `Id.NAME` with explicit mappings restricts which variants can be instantiated.

Even with `Id.NAME`, validate type ids. A logical name is not a secret or authorization control; it merely chooses a subtype from the configured set. All subtype fields and actions still require standard validation and authorization.

## 13. Testing the Type Id Contract

Do not only test that an object serializes and deserializes within the same version. Test JSON as an implementation-independent contract.

Recommended test cases:

| Case | Objective | Assertion Needed |
|---|---|---|
| T01 | Serialize `CardPayment` via `PaymentMethod` | JSON contains `kind = card` |
| T02 | Deserialize JSON `kind = card` | Instantiates the current matching subtype |
| T03 | Refactor/rename class while keeping mapping | Old payloads still deserialize |
| T04 | JSON has an unregistered type id | Rejected or routed to defined fallback |
| T05 | JSON has a new field on a known subtype | Follows subtype's unknown-property policy |
| T06 | Read then rewrite an old payload | Canonical type id remains stable |
| T07 | Old consumer receives a new type id | Compatibility policy behaves explicitly |

Example JUnit test for logical names:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class PaymentTypeIdTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void writesStableLogicalTypeName() throws Exception {
        PaymentMethod payment = new CardPayment("4242");

        String json = mapper.writerFor(PaymentMethod.class)
                .writeValueAsString(payment);

        assertTrue(json.contains("\"kind\":\"card\""));
        assertFalse(json.contains("CardPayment"));
    }

    @Test
    void readsLogicalTypeNameIntoRegisteredSubtype() throws Exception {
        String json = """
                {
                  "kind": "card",
                  "lastFourDigits": "4242"
                }
                """;

        PaymentMethod payment = mapper.readValue(
                json,
                PaymentMethod.class
        );

        assertInstanceOf(CardPayment.class, payment);
        assertEquals("4242", ((CardPayment) payment).getLastFourDigits());
    }
}
~~~

The first test confirms the payload carries the logical name and does not leak the class name. The second test confirms that the same type id maps to the subtype registered in the current version.

In multi-service systems, keep representative JSON fixtures for each contract version. Each consumer version runs tests reading old and new fixtures per published policy. This catches regressions from renaming classes, packages, or type ids before release.

## 14. Choosing Id.NAME, Id.CLASS, or Another Strategy?

| Requirement | Usually Appropriate Choice | Reason |
|---|---|---|
| Public APIs or long-lived stored messages | `Id.NAME` | Type id is a stable contract name |
| Independently released Java services | `Id.NAME` | Does not force all services to share package/class names |
| Frequent package refactoring or class renames | `Id.NAME` | Internal mapping can change without altering payloads |
| Internal Java data, tightly controlled classpath and versions | Consider `Id.CLASS` | Only when class-name coupling is an intentional design choice |
| Special type id rules or complex aliases | `Id.CUSTOM` | Allows custom name resolution |
| Subtypes clearly distinguished by field sets, no discriminator | Consider `Id.DEDUCTION` | No explicit type id, though depends on unambiguous schemas |

When designing a new contract with no strong reason to depend on class names, start with `Id.NAME` and explicitly declared subtype names.

## 15. Conclusion

In Jackson polymorphic mapping, a type id indicates which variant of a base type a JSON object represents. `Id.NAME` uses contract-defined logical names, such as `card` or `wallet`, and maps them to current Java classes. `Id.CLASS` and `Id.MINIMAL_CLASS` place full or shortened class names into payloads, coupling data to packages and implementation naming. When JSON must endure across refactorings and independent producer/consumer versions, use logical names, register subtypes explicitly, test both serialization and deserialization, and manage type id migrations as schema changes. At the same time, restrict the allowed subtype set to prevent JSON metadata from becoming an arbitrary class instantiation mechanism.
