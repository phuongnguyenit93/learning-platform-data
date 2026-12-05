# Distinguishing Spring LDAP Accessors from SpEL Accessors

## Learning Objectives

In the Spring ecosystem, the term **accessor** usually refers to a mechanism for **reading or writing data**, though its exact meaning depends on the layer handling it. In **Spring LDAP**, an application accesses attributes of an **LDAP entry** via `DirContextOperations`, `DirContextAdapter`, `AttributesMapper`, or `ContextMapper`. In **Spring Expression Language (SpEL)**, `PropertyAccessor` is an extension point used to resolve how **properties inside an expression** are read and written.

This lesson belongs to the **Resolvers and Accessors** chapter and helps you:

1. Distinguish **LDAP attributes** from **Java object properties** and understand each accessor's place in the processing flow.
2. Read LDAP attributes via `LdapTemplate.lookupContext(...)` and `getStringAttribute(...)`; understand limitations when attributes are multi-valued.
3. Read JavaBean properties with SpEL, using `PropertyAccessor`/`EvaluationContext` for its intended purpose.
4. Map LDAP data into DTOs and then use SpEL only when genuinely needed, preventing expressions from accessing LDAP unintentionally.
5. Recognize differences in errors, data types, authorization, and security between the two mechanisms.

Examples are based on **Spring LDAP**, combining `ContextSource`, DNs, schema, and `LdapTemplate`. The same applies when the directory-access layer uses `LdapClient` or ODM: the LDAP access layer and the expression evaluation layer are two separate responsibilities.

## 1. Both Are Called Accessors, Yet What Do They Access?

Suppose the directory contains an entry:

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Tran
sn: Tran
mail: lan@example.org
telephoneNumber: +84 28 3822 0000
telephoneNumber: +84 90 111 2222
~~~

The application may need `cn` to display the name, `mail` to send notifications, or multiple `telephoneNumber` values. **Spring LDAP's accessors** operate on attribute data returned by the LDAP server.

After mapping, the application might hold a Java object:

~~~java
public final class PersonView {
    private final String displayName;
    private final String email;

    public PersonView(String displayName, String email) {
        this.displayName = displayName;
        this.email = email;
    }

    public String getDisplayName() {
        return displayName;
    }

    public String getEmail() {
        return email;
    }
}
~~~

When a SpEL expression reads the `displayName` property of that object, **SpEL's accessor** resolves the expression against the object and the property-access rules of `EvaluationContext`.

The following two calls look similar yet mean entirely different things:

~~~java
// 1. LDAP: look up the attribute named "cn" in the entry's data.
String cn = entry.getStringAttribute("cn");

// 2. SpEL: evaluate the property "displayName" on a Java object.
String name = expression.getValue(
    evaluationContext, personView, String.class
);
~~~

In example 2, `expression` is parsed from `"displayName"`. SpEL can invoke the JavaBean getter `getDisplayName()`; it **does not automatically query LDAP** to look up `cn`.

### Comparison Table

| Criterion | Spring LDAP-Style Accessor | SpEL Accessor |
| --- | --- | --- |
| Input data | LDAP entry, `Attributes`, `DirContextOperations` | Root object/variables in `EvaluationContext` |
| Unit of access | LDAP **attribute** by name, potentially multi-valued | JavaBean/Map/object **property** in an expression |
| Typical API | `getStringAttribute("cn")`, `getStringAttributes("mail")` | `Expression.getValue(...)`, SPI `PropertyAccessor` |
| Where data existence is decided | LDAP server, DN, filter, schema, and ACLs | Java object, configured accessors, expression |
| Network communication | May occur when `LdapTemplate` performs lookup/search | Standard property evaluation does not generate LDAP requests |
| Data type rules | LDAP syntax and Java mappers | Java types, converters, and evaluator |
| Writing data | `setAttributeValue(...)` then `modifyAttributes(...)`, or direct modify | May use `setValue(...)` if context/accessor allows writes |
| Typical errors | Missing DN, permissions, schema, connectivity, mapper | Wrong property, invalid expression, property access denied |
| Primary purpose | Working with the directory | Evaluating expressions over objects/context |

**Key takeaway:** Sharing the name *accessor* does not mean the two APIs share a mechanism or automatically translate attribute names to one another.

## 2. Accessors on the Spring LDAP Side

Spring LDAP provides attribute-access methods through `DirContextOperations`, typically returned by `LdapTemplate.lookupContext(...)`. This may be backed by `DirContextAdapter`, which adapts JNDI and tracks attribute state when updates are needed.

Common operations:

| Method | Purpose |
| --- | --- |
| `getStringAttribute("cn")` | Retrieves a single string value of an attribute, when appropriate |
| `getStringAttributes("telephoneNumber")` | Retrieves multiple string values |
| `getObjectAttribute("jpegPhoto")` | Accesses a value as an object; check runtime type |
| `setAttributeValue("description", value)` | Sets a new value on the context object |
| `setAttributeValues("telephoneNumber", values)` | Sets the full list of values on the context |
| `ldapTemplate.modifyAttributes(context)` | Sends changes from the context back to the LDAP server |

The getter methods only read data **already returned by LDAP** in the context object. They do not grant extra permissions, bypass ACLs, or convert `cn` into a JavaBean property named `displayName`.

### 2.1. Reading an Entry by DN

Suppose `ContextSource` is configured with base DN `dc=example,dc=org`. The snippet below uses the relative DN `uid=lan,ou=people`.

~~~java
import javax.naming.Name;

import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

Name dn = LdapNameBuilder.newInstance()
    .add("ou", "people")
    .add("uid", "lan")
    .build();

DirContextOperations entry = ldapTemplate.lookupContext(dn);

String cn = entry.getStringAttribute("cn");
String mail = entry.getStringAttribute("mail");
String[] phones = entry.getStringAttributes("telephoneNumber");
~~~

Here:

- `LdapTemplate.lookupContext(dn)` uses an LDAP connection from `ContextSource` to look up the entry.
- `DirContextOperations` acts as **the representation of an entry and its received attributes**.
- `getStringAttribute(...)` and `getStringAttributes(...)` read data from that representation.
- If the DN does not exist, the error occurs at lookup (e.g., `org.springframework.ldap.NameNotFoundException`), before reading attributes.
- If the entry exists yet lacks `mail`, the getter may return `null`; this is distinct from **the DN not existing**.

Do not use `getStringAttribute(...)` to infer ordering or pick a canonical choice from a **multi-valued** attribute. For `telephoneNumber`, use `getStringAttributes(...)` and handle values as a collection unless schema/business rules explicitly specify otherwise.

### 2.2. Reading Data Through Mappers

In multi-entry queries, Spring LDAP typically maps each search result into an application object. Two common interfaces:

- **`AttributesMapper<T>`:** maps an entry's `javax.naming.directory.Attributes`.
- **`ContextMapper<T>`:** maps the result context, granting access to `DirContextOperations` when the appropriate adapter is used.

Example retrieving display names using `AttributesMapper`:

~~~java
import java.util.List;

import javax.naming.directory.Attribute;

import org.springframework.ldap.core.AttributesMapper;

// ldapTemplate is a configured bean.
List<String> displayNames = ldapTemplate.search(
    "ou=people",
    "(objectClass=inetOrgPerson)",
    (AttributesMapper<String>) attrs -> {
        Attribute cn = attrs.get("cn");
        return cn == null ? null : (String) cn.get();
    }
);
~~~

Example mapping entries to DTOs using `ContextMapper`:

~~~java
import java.util.List;

import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;

List<PersonView> people = ldapTemplate.search(
    "ou=people",
    "(objectClass=inetOrgPerson)",
    (ContextMapper<PersonView>) ctx -> {
        DirContextOperations entry = (DirContextOperations) ctx;
        return new PersonView(
            entry.getStringAttribute("cn"),
            entry.getStringAttribute("mail")
        );
    }
);
~~~

`PersonView` is the JavaBean from the previous section. Mapping LDAP `cn` to the `displayName` property is **the programmer's decision**; Spring does not equate the two names automatically.

Use `AttributesMapper` when only returned attributes are needed; use `ContextMapper` when context information or operations provided by `DirContextOperations` are required.

### 2.3. Writing an Attribute Is Not Like Writing a Property in SpEL

Example updating `description`:

~~~java
DirContextOperations entry = ldapTemplate.lookupContext(dn);
entry.setAttributeValue("description", "Active employee");

// Send changes to the LDAP server.
ldapTemplate.modifyAttributes(entry);
~~~

`setAttributeValue(...)` mutates data managed by the adapter; it **does not mean the LDAP server has been updated immediately**. Calling `modifyAttributes(...)` performs the directory write, subject to schema, ACLs, and connection health.

In SpEL, calling a setter on a JavaBean may only modify the state of **the Java object in memory**. Even if that object originated from LDAP, a SpEL `setValue(...)` call does not automatically invoke `LdapTemplate.modifyAttributes(...)`.

## 3. Accessors on the SpEL Side

**SpEL** is Spring Framework's expression language. Example expressions:

~~~text
displayName
email
address.city
contacts[0]
['cn']
~~~

Their meaning depends on the **root object** and the accessors/indexers configured in `EvaluationContext`. In SpEL, **`org.springframework.expression.PropertyAccessor`** is the SPI (extension interface) that tells the expression engine whether a property can be read/written and how to do so.

A `PropertyAccessor` has responsibilities such as:

- `canRead(context, target, name)`: determines whether the property can be read.
- `read(context, target, name)`: reads and returns a `TypedValue`.
- `canWrite(context, target, name)`: determines whether the property can be written.
- `write(context, target, name, newValue)`: performs the write if permitted.
- `getSpecificTargetClasses()`: can restrict which object types the accessor supports.

SpEL provides reflective access to JavaBeans via `ReflectivePropertyAccessor` in `StandardEvaluationContext`. This is an **expression-layer property accessor**, distinct from `DirContextOperations`'s LDAP attribute-reading methods.

### 3.1. Reading a JavaBean Property

The following example uses the `PersonView` class created in Section 1:

~~~java
import org.springframework.expression.Expression;
import org.springframework.expression.ExpressionParser;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.expression.spel.support.SimpleEvaluationContext;

PersonView person = new PersonView(
    "Lan Tran", "lan@example.org"
);

ExpressionParser parser = new SpelExpressionParser();
Expression expression = parser.parseExpression("displayName");

// Allow only read-only property access via data binding.
SimpleEvaluationContext context =
    SimpleEvaluationContext.forReadOnlyDataBinding().build();

String result = expression.getValue(
    context,
    person,
    String.class
);

// Result: "Lan Tran"
~~~

In this case, the expression `displayName` resolves through `PersonView`'s `getDisplayName()` getter. **No new LDAP request** is made when executing `expression.getValue(...)` on this JavaBean.

### 3.2. Reading Data from a Map in SpEL

Some applications place selected data into a `Map`:

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

Map<String, String> safeAttributes = new LinkedHashMap<>();
safeAttributes.put("cn", "Lan Tran");
safeAttributes.put("mail", "lan@example.org");

String cn = new SpelExpressionParser()
    .parseExpression("['cn']")
    .getValue(
        SimpleEvaluationContext.forReadOnlyDataBinding().build(),
        safeAttributes,
        String.class
    );
~~~

The `['cn']` syntax is **Map key access via a SpEL indexer**; it does not read attributes from the LDAP server. Map values must be fetched or mapped from the directory in a separate step. Do not place all attributes or sensitive information into expressions when only a few fields are needed.

### 3.3. PropertyAccessor and MethodResolver

In SpEL, these interfaces are related yet distinct:

| Component | Responsibility | Example |
| --- | --- | --- |
| `PropertyAccessor` | Reads/writes properties in expressions | `displayName` |
| `MethodResolver` | Finds matching methods when expressions call methods | `formatName()` |
| `ConstructorResolver` | Handles object instantiation in expressions when allowed | `new ...` |
| `TypeLocator` | Resolves type names for expressions | `T(java.lang.Math)` |
| `TypeConverter` | Converts types per context configuration | String result to another type |

These capabilities also depend on the `EvaluationContext` type. `StandardEvaluationContext` supports powerful features; `SimpleEvaluationContext` lets you configure a narrower feature set, well suited when only reading properties for display.

**Do not call every SpEL extension an “LDAP resolver.”** SpEL resolvers/accessors handle expression syntax and objects; Spring LDAP resolvers/mappers operate on DNs, contexts, and LDAP attributes.

## 4. How Do the Two Accessors Work Together?

An application can use both in a clear sequence:

~~~mermaid
flowchart LR
    A["LDAP server"] --> B["ContextSource / LdapTemplate"]
    B --> C["LDAP entry / DirContextOperations"]
    C --> D["ContextMapper or application code"]
    D --> E["PersonView (JavaBean/DTO)"]
    E --> F["SpEL EvaluationContext"]
    F --> G["PropertyAccessor"]
    G --> H["Value for display"]
~~~

The **LDAP layer** queries live directory data and enforces DNs, filters, schema, ACLs, and connectivity. The **mapping layer** converts attributes into domain data structures. The **SpEL layer** only reads properties explicitly exposed to expressions.

The complete service snippet below illustrates how they combine:

~~~java
import javax.naming.Name;

import org.springframework.expression.Expression;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.expression.spel.support.SimpleEvaluationContext;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class DirectoryDisplayService {

    private final LdapTemplate ldapTemplate;
    private final Expression displayNameExpression =
        new SpelExpressionParser().parseExpression("displayName");
    private final SimpleEvaluationContext readOnlyContext =
        SimpleEvaluationContext.forReadOnlyDataBinding().build();

    public DirectoryDisplayService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public String displayNameOf(String uid) {
        Name dn = LdapNameBuilder.newInstance()
            .add("ou", "people")
            .add("uid", uid)
            .build();

        // Step 1: access LDAP.
        DirContextOperations entry = ldapTemplate.lookupContext(dn);

        // Step 2: map to a DTO containing only required data.
        PersonView view = new PersonView(
            entry.getStringAttribute("cn"),
            entry.getStringAttribute("mail")
        );

        // Step 3: SpEL reads a DTO property.
        return displayNameExpression.getValue(
            readOnlyContext,
            view,
            String.class
        );
    }
}
~~~

The service above assumes `ContextSource` has base DN `dc=example,dc=org` and the caller only supplies an authorized `uid` per business policy. `LdapNameBuilder` builds DNs with proper escaping; it does not replace LDAP read-permission checks or API authorization.

### Data Flowing Through Each Step

| Step | Input | Output | Deciding Authority |
| --- | --- | --- | --- |
| LDAP lookup | DN `uid=lan,ou=people` | `DirContextOperations` | LDAP server and `LdapTemplate` |
| LDAP accessor | `getStringAttribute("cn")` | `"Lan Tran"` | Entry data / mapper |
| DTO mapping | `cn`, `mail` | `PersonView` | Application logic |
| SpEL property access | `displayName` on `PersonView` | `"Lan Tran"` | `EvaluationContext` and property accessor |

If `cn` changes in LDAP, a fresh lookup (or appropriate data refresh) is needed for the DTO to reflect the update. SpEL **does not automatically refresh** data from the directory.

## 5. Why Doesn't SpEL Automatically Understand LDAP Attribute Names?

Suppose you have a `DirContextOperations entry` and an expression:

~~~text
cn
~~~

SpEL will try to resolve `cn` as **a property of the root object**. It has no built-in rule translating `cn` into `entry.getStringAttribute("cn")`. If the object lacks a corresponding property, the expression fails with a property evaluation error.

To use LDAP attribute names in expressions, there are three options:

1. **Preferred:** map LDAP to a DTO with explicit properties, e.g., `cn → displayName`, `mail → email`; SpEL reads only the DTO.
2. **Filtered Map:** place selected attributes into a Map and access them via the indexer `['cn']`.
3. **Custom `PropertyAccessor`:** write an adapter targeting `DirContextOperations` if direct `cn` syntax is genuinely required. This option carries security, maintenance, and testing costs.

### Designing a Custom PropertyAccessor When Genuinely Needed

A custom `PropertyAccessor` for `DirContextOperations` should:

- Restrict `getSpecificTargetClasses()` to the intended target types.
- Accept only an **allowlist of attributes** such as `cn` and `mail`; never allow reading arbitrary `userPassword` or sensitive operational attributes.
- Inside `read(...)`, forward the validated property name to `getStringAttribute(name)` and return a `TypedValue`.
- Define `canWrite(...)` as `false` when read-only; do not implement `write(...)` to arbitrarily modify LDAP.
- Use `SimpleEvaluationContext.forPropertyAccessors(...)` or a compatible context mechanism, and test missing attributes, multi-valued attributes, and type errors.

**Do not make a custom accessor query LDAP on every SpEL property read.** That triggers hidden network calls, repeated queries (N+1 pattern), and hard-to-manage error handling; it is far better to fetch an entry or batch deliberately prior to expression evaluation.

## 6. Differences in Data Types, Missing Values, and Multi-Valued Attributes

| Scenario | Spring LDAP | SpEL on DTO/Map |
| --- | --- | --- |
| Entry does not exist | `lookupContext` may throw `NameNotFoundException` | Not an LDAP error once the object exists |
| Attribute does not exist | Getter may return `null` | Property may still exist with value `null` |
| Property does not exist | Not an LDAP getter concept | Can throw a SpEL evaluation error |
| Multi-valued attribute | Use `getStringAttributes(...)` or `getObjectAttributes(...)` per type | Access DTO collection/array via indexer |
| Binary attribute | Read object/byte array matching schema | SpEL sees only the mapped Java type |
| Data type requiring conversion | Mapper is responsible for interpreting LDAP data | `TypeConverter`/converter handles types in expressions when permitted |
| Modified value | Must send `modifyAttributes(...)` to persist on server | Bean setter normally mutates only the in-memory object |

Example with a multi-valued phone number attribute:

~~~java
String[] phones = entry.getStringAttributes("telephoneNumber");

// Do not assume element [0] is the "primary number" unless LDAP/schema
// defines ordering or a priority attribute.
~~~

If SpEL must evaluate over a phone list, map it into a DTO with `List<String>` and clear business rules. Do not let an expression arbitrarily pick the first element just for convenience.

Also distinguish differences in **naming**: LDAP `mail` is the schema attribute name, whereas a JavaBean might use the property `email`. Mapping between the two names is the mapper code's responsibility.

## 7. Security: Avoid Confusing LDAP Filter Injection with SpEL Injection

The two layers carry distinct risks.

**At the LDAP layer:**

- Construct DNs with `LdapNameBuilder` to escape RDN values.
- Construct filters with `EqualsFilter`, `AndFilter`, or an appropriate filter builder; never concatenate raw user input into filter syntax.
- Verify read/write permissions of the bind account, and connect via LDAPS or StartTLS with valid certificates.
- Return only required attributes, avoiding placing credentials or sensitive information into DTOs/Maps.

**At the SpEL layer:**

- Never evaluate **arbitrary user-supplied** SpEL expressions in a context with access to sensitive beans, types, methods, or services.
- Use fixed/controlled expressions and `SimpleEvaluationContext` in read-only mode when only property display is needed.
- Never put `LdapTemplate`, `ContextSource`, or objects capable of LDAP operations into the root object or variables of an untrusted evaluator.
- Avoid letting SpEL invoke methods that mutate data or trigger network calls under the guise of “reading a property.”
- Control nulls, data types, and error messages; never expose stack traces or DNs containing personal information to the UI.

Anti-pattern example:

~~~java
// Do not evaluate arbitrary user-submitted SpEL strings
// with a StandardEvaluationContext that has service access:
String userProvidedExpression = request.getExpression();
Object value = parser.parseExpression(userProvidedExpression)
    .getValue(privilegedEvaluationContext);
~~~

If business logic lets users select fields, provide an **allowlist of field names** (e.g., `displayName`, `email`) and invoke the corresponding getter directly or map to predefined expressions. This is usually simpler and easier to lock down than accepting full SpEL syntax.

## 8. Common Errors When Using Both Types of Accessors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `getStringAttribute("cn")` is `null` | Attribute missing, not returned, or restricted by ACLs | Check entry data, search/lookup projection, and permissions |
| `lookupContext(dn)` throws `NameNotFoundException` | Wrong DN/base or missing entry | Verify DN and `ContextSource`; handle per business logic |
| SpEL reports unable to read property `cn` | Root object has no Java property `cn` | Map to DTO or use a controlled Map/custom accessor |
| SpEL reads `email`, while LDAP stores `mail` | Two naming conventions differ | Define explicit `mail → email` mapping |
| Calling SpEL `setValue(...)` leaves LDAP unchanged | SpEL only updated the Java object without LDAP update | Persist via `LdapTemplate.modifyAttributes(...)` when authorized |
| Phone numbers display in scrambled order | Multi-valued LDAP attributes lack guaranteed priority order | Apply selection/sorting rules at the business layer |
| SpEL parse/evaluation error | Invalid expression or missing matching accessor | Fix expression, context, and target type |
| LDAP account lacks permission | ACL or directory policy rejected the operation | Handle as an LDAP error; do not mask with a SpEL error |
| One expression triggers a burst of LDAP requests | Custom accessor queries server on every read | Batch query and map prior to evaluation |
| Using `StandardEvaluationContext` for untrusted input | Broad method/type/bean access surface | Allow only fixed expressions and restricted contexts |

## 9. Meaningful Testing

Set up a test LDAP server with base `dc=example,dc=org`, OU `ou=people`, and several valid `inetOrgPerson` entries. The cases below test both **LDAP accessors** and **SpEL accessors**:

| Test Case | Data/Condition | Expected Result |
| --- | --- | --- |
| Read LDAP `cn` | Entry exists and ACL allows reading | `getStringAttribute("cn")` returns the right name |
| Read missing attribute | Entry lacks `description` | Not confused with a missing DN |
| Read multi-valued attribute | Two `telephoneNumber` values present | All values retrieved regardless of order |
| Lookup missing DN | `uid=missing` does not exist | Receives LDAP error and handles at repository/service |
| Map `mail → email` | Entry has `mail` | DTO has property `email` |
| Read SpEL property | DTO has getter `getDisplayName()` | Expression `displayName` returns the right value |
| Read wrong SpEL property | DTO has no `cn` | Does not automatically look up LDAP `cn` |
| Write via adapter | `setAttributeValue` then `modifyAttributes` | LDAP read-back confirms change |
| Modify Java DTO only | Set Java property without LDAP update | Server data does not change automatically |
| Restricted evaluator reads | Uses `SimpleEvaluationContext` | Only permitted properties can be accessed |
| Missing LDAP permission | Account cannot read an attribute | Does not arbitrarily convert missing data/ACL errors into SpEL errors |

Unit tests can verify mapping/SpEL on pure Java DTOs. To verify `LdapTemplate` behavior and ACL/schema enforcement, run integration tests against an appropriate LDAP server. Mock objects cannot verify real directory permissions or multi-valued retrieval behavior.

### Self-Assessment Exercises

1. Why might `getStringAttribute("cn")` and the SpEL expression `cn` produce different outcomes on the same application object?
2. What inputs does a SpEL `PropertyAccessor` receive, and what role does it play in `EvaluationContext`?
3. When mapping LDAP `mail` to JavaBean property `email`, which layer should be responsible?
4. Why does `setAttributeValue("description", ...)` not immediately change the LDAP server?
5. If you want an expression to read only a user's display name, should you use `SimpleEvaluationContext` or expose the entire `LdapTemplate` in `StandardEvaluationContext`?
6. When `telephoneNumber` has multiple values, why should you not assume the first element is the primary number?
7. A custom `PropertyAccessor` could technically call LDAP itself; what causes this approach to pose performance and security risks?

## 10. Key Takeaways

**Spring LDAP accessors** read and write **LDAP attributes** through `DirContextOperations`/`AttributesMapper`/`ContextMapper`, within the context of DNs, schemas, access permissions, and directory connections. **SpEL accessors** access **properties inside expressions** through `EvaluationContext` and the `PropertyAccessor` SPI; they do not automatically assume Java property names match LDAP attribute names.

The reliable pattern is **LDAP query → map to filtered DTO/Map → evaluate controlled expressions if needed**. This layering keeps data types, error handling, server writes, and permission scopes cleanly separated, while preventing SpEL from evaluating against privileged LDAP resources.

## References

- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/): overview of `LdapTemplate`, `ContextSource`, searching, and mapping.
- [Spring LDAP — DirContextOperations API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/DirContextOperations.html): attribute read/write methods on the context.
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html): `lookupContext(...)`, `search(...)`, and `modifyAttributes(...)`.
- [Spring Framework — Spring Expression Language](https://docs.spring.io/spring-framework/reference/core/expressions.html): SpEL concepts and `EvaluationContext`.
- [Spring Framework — Type Evaluation](https://docs.spring.io/spring-framework/reference/core/expressions/evaluation.html): expression evaluation, contexts, and property handling.
- [Spring Framework — PropertyAccessor API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/expression/PropertyAccessor.html): SPI interface for SpEL accessors.
