# PropertyAccessor in Mapping or Evaluation

When working with Spring LDAP, the initial data is typically the attributes of an LDAP entry, such as `uid`, `cn`, and `mail`. An application may convert those attributes into Java objects or evaluate a rule against them. `PropertyAccessor` helps the Spring Expression Language (SpEL) understand property access syntax during the **expression evaluation step**. It does not perform LDAP searches itself, nor does it replace Spring LDAP's entry mapping mechanism.

After this lesson, you will be able to distinguish common accessor types in Spring, explain how SpEL selects an accessor, build a read-only accessor for `Attributes` yourself, and decide when to use `AttributesMapper`, `ContextMapper`, ODM, or `PropertyAccessor`.

## 1. Where Does PropertyAccessor Fit in the Processing Flow?

Consider a hypothetical entry:

```ldif
dn: uid=linh,ou=people,dc=example,dc=org
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen
mail: linh@example.org
```

A typical processing flow:

```text
LDAP server
    │  LDAP search / lookup: base DN, scope, filter
    ▼
LdapTemplate
    │  Returns Attributes or DirContext via callback
    ▼
AttributesMapper / ContextMapper / ODM
    │  Creates Java domain objects (when needed)
    ▼
Java object or attribute structure retrieved from LDAP
    │  Expression + EvaluationContext
    ▼
SpEL PropertyAccessor
    │  Reads a property to evaluate a rule / compute a value
    ▼
Result: String, Boolean, computed value, ...
```

Clearly distinguish the responsibilities of each API:

| Component | Responsibility | Example |
| --- | --- | --- |
| `LdapTemplate` / `LdapOperations` | Executes LDAP operations, manages directory access | `search(query, mapper)` |
| `AttributesMapper<T>` | Converts each entry's `javax.naming.directory.Attributes` into `T` | Read `cn` and create `DirectoryPerson` |
| `ContextMapper<T>` | Maps the LDAP context; useful when needing the DN or `DirContextAdapter` information | Retrieve `getDn()` and display name |
| ODM (`@Entry`, `@Id`, `@Attribute`) | Maps entries and Java class fields using metadata | `ldapTemplate.find(query, Person.class)` |
| `org.springframework.expression.PropertyAccessor` | Tells **SpEL** whether a property named `x` can be read/written on an object | Evaluate the expression `mail != null` |

`PropertyAccessor` belongs to Spring Framework, not a Spring LDAP-specific mapper type. `LdapTemplate`'s ODM methods use `ObjectDirectoryMapper`; registering a SpEL accessor does **not** automatically change how ODM reads/writes LDAP attributes. If you only need fixed mapping for a few attributes, using `AttributesMapper` or ODM is usually simpler. A custom accessor shines when the application genuinely uses SpEL to read data from specialized structures or perform preconfigured evaluations.

> **Easy to confuse names:** `org.springframework.expression.PropertyAccessor` is the interface for SpEL (`canRead`, `read`, `canWrite`, `write`). `org.springframework.beans.PropertyAccessor` is a different interface used for bean property access (`getPropertyValue`, `setPropertyValue`), with implementations like `BeanWrapper`. When discussing `EvaluationContext` in this lesson, we use the **first interface**.

## 2. The SpEL PropertyAccessor Contract

The core methods of `org.springframework.expression.PropertyAccessor` are:

| Method | Meaning |
| --- | --- |
| `getSpecificTargetClasses()` | Declares the target object types supported by the accessor; `null` means it can be considered for all types |
| `canRead(context, target, name)` | Indicates whether the accessor can read property `name` of `target` |
| `read(context, target, name)` | Reads the property and returns a `TypedValue` (containing the value and type information) |
| `canWrite(context, target, name)` | Indicates whether the property supports writing |
| `write(context, target, name, newValue)` | Writes the value; a read-only accessor should reject this operation |

Within an `EvaluationContext`, SpEL tries matching accessors to resolve an access like `person.mail`. Accessors targeting specific target types are prioritized when matching; SpEL can also cache the selected accessor for an expression node. Therefore, `canRead` and `read` must be consistent for the same target type/property name. `canRead` should have no side effects, and `read` should not unexpectedly modify LDAP.

For standard JavaBean objects, Spring already provides `ReflectivePropertyAccessor` or `DataBindingPropertyAccessor`. When data is `Attributes` (a set of LDAP attributes, not a JavaBean), a specialized accessor can allow writing `mail` in expressions instead of calling `attributes.get("mail").get()` manually everywhere.

## 3. Example: Creating a Read-Only Accessor for LDAP Attributes

To evaluate LDAP attribute names directly with SpEL, we restrict the readable attributes (`uid`, `cn`, `mail`) and adopt a convention for this example that only accepts `String` values with a **single** element. This is a business rule of the example, not an LDAP limitation: LDAP can have multi-valued or binary attributes.

```java
import java.util.Set;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

import org.springframework.expression.AccessException;
import org.springframework.expression.EvaluationContext;
import org.springframework.expression.PropertyAccessor;
import org.springframework.expression.TypedValue;

public final class LdapAttributeAccessor implements PropertyAccessor {
    private static final Set<String> ALLOWED = Set.of("uid", "cn", "mail");

    @Override
    public Class<?>[] getSpecificTargetClasses() {
        return new Class<?>[] { Attributes.class };
    }

    @Override
    public boolean canRead(EvaluationContext context, Object target, String name) {
        return target instanceof Attributes && ALLOWED.contains(name);
    }

    @Override
    public TypedValue read(EvaluationContext context, Object target, String name)
            throws AccessException {
        if (!canRead(context, target, name)) {
            throw new AccessException("Attribute is not allowed to be read: " + name);
        }

        try {
            Attribute attribute = ((Attributes) target).get(name);
            if (attribute == null || attribute.size() == 0) {
                return new TypedValue(null); // Valid attribute, but has no value
            }
            if (attribute.size() != 1) {
                throw new AccessException("Attribute has multiple values: " + name);
            }

            Object value = attribute.get();
            if (!(value instanceof String)) {
                throw new AccessException("Attribute is not a string: " + name);
            }
            return new TypedValue(value);
        } catch (NamingException ex) {
            throw new AccessException("Unable to read LDAP attribute: " + name, ex);
        }
    }

    @Override
    public boolean canWrite(EvaluationContext context, Object target, String name) {
        return false;
    }

    @Override
    public void write(EvaluationContext context, Object target, String name,
                      Object newValue) throws AccessException {
        throw new AccessException("This LDAP accessor is read-only");
    }
}
```

Key design decisions:

1. `getSpecificTargetClasses()` restricts the target object to `Attributes`. The accessor will not mistakenly handle a JavaBean or another data type.
2. `ALLOWED` restricts the accessible attribute names. An allowed attribute that is absent returns `null`, so expressions like `mail != null` can be used.
3. Multi-valued or binary attributes are not arbitrarily coerced to `String`. When `memberOf` or `jpegPhoto` is needed in practice, design the corresponding return type and conversion logic.
4. `canWrite() == false` and `write()` reject writes. Modifying LDAP should be done through LDAP update APIs with proper permission and data validation.

### Testing Evaluation Without an LDAP Server

```java
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttributes;

import org.springframework.expression.Expression;
import org.springframework.expression.ExpressionParser;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.expression.spel.support.SimpleEvaluationContext;

Attributes attributes = new BasicAttributes(true); // Case-insensitive attribute names
attributes.put("uid", "linh");
attributes.put("cn", "Linh Nguyen");
attributes.put("mail", "linh@example.org");

SimpleEvaluationContext context = SimpleEvaluationContext
        .forPropertyAccessors(new LdapAttributeAccessor())
        .withAssignmentDisabled()
        .build();

ExpressionParser parser = new SpelExpressionParser();
Expression emailExpression = parser.parseExpression("mail");
Expression hasEmailExpression = parser.parseExpression("mail != null");

String email = emailExpression.getValue(context, attributes, String.class);
Boolean hasEmail = hasEmailExpression.getValue(context, attributes, Boolean.class);

// email == "linh@example.org"
// Boolean.TRUE.equals(hasEmail) == true
```

`SimpleEvaluationContext` provides only a subset of SpEL functionality, suited for property-reading tasks. `withAssignmentDisabled()` disables assignment operations in expressions. Configuring the accessor in this context **only affects expressions evaluated with that context**; it does not automatically register the accessor for all `LdapTemplate` instances or for the LDAP server.

## 4. Integrating into the LdapTemplate Mapping Process

The following example passes the accessor into an `AttributesMapper` callback to convert each found entry into a Java object. This is an **explicit** integration approach: the callback receives `Attributes`, actively invokes SpEL, and then constructs the object. Assume `ldapTemplate` is already configured with a `ContextSource` and `ou=people` is a base relative to the connection's base DN.

```java
import java.util.List;

import org.springframework.expression.Expression;
import org.springframework.expression.ExpressionParser;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.expression.spel.support.SimpleEvaluationContext;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

record DirectoryPerson(String uid, String commonName, String email) {}

public final class DirectoryReader {
    private final LdapTemplate ldapTemplate;
    private final SimpleEvaluationContext readContext = SimpleEvaluationContext
            .forPropertyAccessors(new LdapAttributeAccessor())
            .withAssignmentDisabled()
            .build();

    private final ExpressionParser parser = new SpelExpressionParser();
    private final Expression uidExpression = parser.parseExpression("uid");
    private final Expression nameExpression = parser.parseExpression("cn");
    private final Expression mailExpression = parser.parseExpression("mail");

    public DirectoryReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<DirectoryPerson> findPeople() {
        AttributesMapper<DirectoryPerson> mapper = attrs -> new DirectoryPerson(
                uidExpression.getValue(readContext, attrs, String.class),
                nameExpression.getValue(readContext, attrs, String.class),
                mailExpression.getValue(readContext, attrs, String.class)
        );

        return ldapTemplate.search(
                query().base("ou=people").where("objectClass").is("inetOrgPerson"),
                mapper
        );
    }
}
```

Here, the `query()` part determines **which entries are queried on the LDAP server**. `AttributesMapper` processes **each returned entry**. `PropertyAccessor` is called when the SpEL expressions `uid`, `cn`, or `mail` are evaluated on those `Attributes`. Converting to `DirectoryPerson` happens solely in Java; the example does not write entries back to LDAP.

In a fixed mapping scenario like the one above, you can drop SpEL and write an `AttributesMapper` that reads `attrs.get("uid")`, `attrs.get("cn")`, and `attrs.get("mail")` directly. Custom `PropertyAccessor` implementations are more useful when multiple rules or *application-controlled* expressions need to share a uniform way of accessing LDAP data, such as computing report output fields from queried attributes.

### When Data Has Already Been Mapped to a Java Object

For a standard DTO/JavaBean, `LdapAttributeAccessor` is unnecessary. You can use the built-in data-binding accessor:

```java
SimpleEvaluationContext beanContext = SimpleEvaluationContext
        .forReadOnlyDataBinding()
        .build();

class PersonBean {
    public String getEmail() { return "linh@example.org"; }
}
PersonBean personBean = new PersonBean();

String email = new SpelExpressionParser()
        .parseExpression("email")
        .getValue(beanContext, personBean, String.class);
```

If using ODM, `@Entry`, `@Id`, `@Attribute`, and `ObjectDirectoryMapper`'s type converters are what control LDAP ↔ Java mapping. Once you have the object, SpEL can read values from Java getters/properties, though doing so does not alter ODM metadata.

## 5. Common Issues

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| SpEL reports unable to read `mail` | Accessor is not registered in the right `EvaluationContext`, or target is not `Attributes` | Check `forPropertyAccessors(...)`, the root object, and the property name |
| Attribute is allowed, but result is `null` | LDAP entry lacks that attribute, or the server does not return it due to permissions/query conditions | Inspect the returned attribute set and bind account permissions; handle missing values explicitly |
| Error when reading `memberOf` | Attribute is multi-valued; the example accessor only accepts a single string | Handle `Attribute.getAll()` and an appropriate collection type |
| Expecting an expression to modify an entry on the server | SpEL only operates on the Java object provided for evaluation | Use `LdapTemplate`/`LdapOperations` to update LDAP according to business flows |
| Different results when reusing an expression | Context/accessor or target type changed while SpEL caches resolution | Keep context configuration stable and do not share expressions across contexts with different privilege levels |

For performance, create `ExpressionParser`, fixed `Expression` instances, and the appropriate `EvaluationContext` once and reuse them; do not parse the same expression for every entry in a large list. For fixed mappings with few fields, reading directly in a mapper is usually easier to understand and avoids expression evaluation overhead.

For security, **do not take arbitrary SpEL strings submitted by users and evaluate them**, even with `SimpleEvaluationContext`: accessors or getters can cause side effects, and access capabilities depend on the provided target object. Only use trusted expressions, restrict exposed attributes, limit the permissions of the LDAP bind account, and avoid logging personal data. In particular, filtering data with SpEL after a search **does not replace** an LDAP search filter on the server; appropriate filters, scopes, permissions, and result limits are still required.

## 6. Knowledge Self-Check

1. When already using `ldapTemplate.find(query, Person.class)`, do you need to add a SpEL `PropertyAccessor` to map `@Attribute("mail")`? **No**; ODM handles the mapping. An accessor is only needed when there is a separate expression evaluation step.
2. If `canRead()` returns `true` for the `mail` attribute, but the entry does not have `mail`, what should the result be? **By the example's convention:** `read()` returns `TypedValue(null)`; the expression `mail != null` returns `false`.
3. Why shouldn't SpEL be used to replace an LDAP filter? Because the LDAP filter runs **on the server before returning entries**, whereas the SpEL expression in the example only runs **on already-fetched data**.
4. When is `DataBindingPropertyAccessor` preferred? When you need to read/write JavaBean properties within SpEL's supported limits, rather than a specialized structure like `Attributes`.

## References

- [Spring Framework — EvaluationContext and PropertyAccessor](https://docs.spring.io/spring-framework/reference/core/expressions/evaluation.html).
- [Spring Framework — `PropertyAccessor` API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/expression/PropertyAccessor.html).
- [Spring LDAP — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html).
- [Spring LDAP — `AttributesMapper` API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/AttributesMapper.html).
