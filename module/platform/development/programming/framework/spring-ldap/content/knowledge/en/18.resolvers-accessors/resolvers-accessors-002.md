# DirContextAdapter as a Property Source in Spring LDAP

## 1. Why Do We Need a Property Source from LDAP?

In **Spring LDAP**, an LDAP entry is a set of **attributes** (directory attributes) identified by a **DN** (*Distinguished Name*). Java applications typically prefer working with domain-meaningful properties such as `displayName`, `email`, and `groups`, rather than directly handling JNDI's `Attributes` and `Attribute` across every layer. `DirContextAdapter` helps read attributes from an entry as values that can be mapped to Java object properties.

Example of a directory entry:

```ldif
dn: uid=an,ou=people,dc=example,dc=org
objectClass: inetOrgPerson
uid: an
cn: Nguyen Van An
sn: Nguyen
mail: an@example.org
telephoneNumber: +84 28 1234 5678
```

The application needs to produce corresponding data:

| LDAP Attribute | Application Property | How to Read from Adapter |
| --- | --- | --- |
| `uid` | `username` | `getStringAttribute("uid")` |
| `cn` | `displayName` | `getStringAttribute("cn")` |
| `mail` | `email` | `getStringAttribute("mail")` |
| `telephoneNumber` | `phone` | `getStringAttribute("telephoneNumber")` |
| `memberOf` (if supported by the server) | `groupDns` | `getStringAttributes("memberOf")` |

This is the exact meaning of the phrase **"property source"** in this lesson: attribute data on `DirContextAdapter` serves as input for a *resolver* or *accessor* to transform into properties at the application layer. `DirContextAdapter` does **not** automatically turn LDAP attributes into JavaBean properties, nor does it automatically register them in Spring's `Environment`.

## 2. Role of `DirContextAdapter` and `DirContextOperations`

`org.springframework.ldap.core.DirContextAdapter` is a Spring LDAP adapter class that implements the `DirContextOperations` interface. This class wraps entry data, provides convenient operations to read or modify attributes, and tracks changes for directory update operations.

Read flow diagram:

```text
LDAP server
    │ search / lookup entry
    ▼
LdapTemplate
    │ converts entry into a context object
    ▼
DirContextAdapter (DirContextOperations)
    │ getStringAttribute / getStringAttributes / getObjectAttribute
    ▼
ContextMapper / accessor / resolver
    │ mapping rules and data validation
    ▼
UserProfile, DTO, or application property
```

In application code, you should declare parameters as **`DirContextOperations`** when you only need to read values. Use the class name **`DirContextAdapter`** when you need to specify the concrete implementation type, instantiate an adapter for testing, or require adapter-specific functionality.

Key methods:

| Method | Meaning | Notes |
| --- | --- | --- |
| `getStringAttribute(name)` | Retrieves a single `String` value of an attribute | For multi-valued attributes, returns only one value; do not use to retrieve all group memberships |
| `getStringAttributes(name)` | Retrieves a `String[]` array | May return `null` if the attribute is absent; do not assume meaningful ordering |
| `getObjectAttribute(name)` | Retrieves a value as an object | Intended for data unsuitable for `String`, such as binary data |
| `getObjectAttributes(name)` | Retrieves values as objects | Return types must be handled according to schema and LDAP provider |
| `getDn()` | Retrieves the entry's DN | DN locates the entry and is not equivalent to a regular attribute |
| `setAttributeValue(name, value)` | Sets an attribute value in the adapter | Only modifies the adapter's state; persisting requires an update operation via `LdapTemplate` |

Attribute names are typically handled case-insensitively per LDAP conventions, whereas **Java property names** (`displayName`, `email`) are defined by the application. Do not assume that `displayName` will automatically resolve to `cn` unless a mapping is explicitly declared.

## 3. Mapping an Entry to Java Object Properties

Assume the Spring application has configured `LdapTemplate` with a `ContextSource`, base DN `dc=example,dc=org`, and appropriate connection security. We use `ContextMapper` to read `DirContextOperations` and construct a domain object. The sample below uses Java 17 (`record`); the two `public` types in the example are placed in separate files (`UserProfile.java` and `UserProfileMapper.java`).

```java
import java.util.Arrays;
import java.util.List;

import org.springframework.ldap.core.DirContextOperations;

public record UserProfile(
        String username,
        String displayName,
        String email,
        List<String> groupDns) {
}

public final class UserProfileMapper {

    private UserProfileMapper() {
    }

    public static UserProfile from(DirContextOperations entry) {
        String username = entry.getStringAttribute("uid");
        if (username == null || username.isBlank()) {
            throw new IllegalArgumentException("LDAP entry is missing uid");
        }

        String[] memberOf = entry.getStringAttributes("memberOf");
        List<String> groups = memberOf == null
                ? List.of()
                : List.copyOf(Arrays.asList(memberOf));

        return new UserProfile(
                username,
                entry.getStringAttribute("cn"),
                entry.getStringAttribute("mail"),
                groups);
    }
}
```

Here, `uid` is treated as required by **the example's business rule**, while `cn`, `mail`, and `memberOf` may be absent. `memberOf` is a common attribute in Active Directory and certain other systems, and **is not guaranteed to exist on every LDAP server**. Resolving group memberships may require querying group entries, depending on the schema.

Using the mapper during a search:

```java
import java.util.List;

import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

public class UserDirectory {

    private final LdapTemplate ldapTemplate;

    public UserDirectory(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<UserProfile> findByUid(String uid) {
        return ldapTemplate.search(
                query().base("ou=people").where("uid").is(uid),
                (ContextMapper<UserProfile>) ctx ->
                        UserProfileMapper.from((DirContextOperations) ctx));
    }
}
```

The search method returns a list because LDAP may return multiple entries matching the filter. `LdapQueryBuilder` constructs filters with input values escaped in Spring LDAP's standard way; avoid raw string concatenation such as `"(uid=" + uid + ")"`. The base `ou=people` in the example is a **DN relative** to the base configured in `ContextSource`.

The benefit of this structure is that `UserProfileMapper` does not depend on how the entry was found. It can be reused when performing a `lookup` on a specific DN or when searching with a different filter.

## 4. Writing a Custom Accessor for Properties with Specific Rules

For properties that require normalization, write a clear accessor instead of scattering `getStringAttribute(...)` across controllers, services, and mappers. For example:

```java
import java.util.Locale;

import org.springframework.ldap.core.DirContextOperations;

public final class LdapPropertyAccessor {

    private final DirContextOperations entry;

    public LdapPropertyAccessor(DirContextOperations entry) {
        this.entry = entry;
    }

    public String optionalText(String attributeName) {
        String value = entry.getStringAttribute(attributeName);
        if (value == null) {
            return null;
        }
        String trimmed = value.trim();
        return trimmed.isEmpty() ? null : trimmed;
    }

    public String normalizedEmail() {
        String mail = optionalText("mail");
        return mail == null ? null : mail.toLowerCase(Locale.ROOT);
    }
}
```

In a real system, email normalization must follow the system's data policy; the example above illustrates placing a transformation rule in one place. For multi-valued attributes such as `memberOf` or `objectClass`, use `getStringAttributes(...)` and define a clear handling strategy: keep the list, check for containment of a value, or select by condition. Do not call `getStringAttribute(...)` and implicitly assume there is only a single value.

If you need to access a binary attribute such as `jpegPhoto`, check the data type returned by `getObjectAttribute(...)` before casting; do not convert directly to a string using `toString()`:

```java
Object value = entry.getObjectAttribute("jpegPhoto");
byte[] photo = value instanceof byte[] bytes ? bytes : null;
```

## 5. When You Actually Need a Spring `PropertySource`

In Spring Framework, **`PropertySource`** is the mechanism for `Environment` to resolve configuration names such as `directory.supportEmail`. This is a different concept from `UserProfile` properties. If you want to use an LDAP entry containing **application configuration** as a value source for `Environment`, you must write a custom `PropertySource` adapter and explicitly register it.

For example, suppose a configuration entry has attributes `o` and `mail`, and the application only permits exposing two configuration keys:

```java
import java.util.Map;

import org.springframework.core.env.PropertySource;
import org.springframework.ldap.core.DirContextOperations;

public final class LdapEntryPropertySource
        extends PropertySource<DirContextOperations> {

    private static final Map<String, String> PROPERTY_TO_ATTRIBUTE = Map.of(
            "directory.organization", "o",
            "directory.supportEmail", "mail");

    public LdapEntryPropertySource(
            String name, DirContextOperations source) {
        super(name, source);
    }

    @Override
    public Object getProperty(String name) {
        String attribute = PROPERTY_TO_ATTRIBUTE.get(name);
        if (attribute == null) {
            return null;
        }
        String value = source.getStringAttribute(attribute);
        return value == null || value.isBlank() ? null : value;
    }
}
```

After fetching the **configuration entry** via `LdapTemplate`, you can place the following method in a configuration component to register the property source during application startup:

```java
import org.springframework.core.env.ConfigurableEnvironment;
import org.springframework.ldap.core.DirContextOperations;

public void registerLdapConfiguration(
        ConfigurableEnvironment environment,
        DirContextOperations configurationEntry) {
    environment.getPropertySources().addLast(
            new LdapEntryPropertySource("ldapConfig", configurationEntry));
}
```

Then `environment.getProperty("directory.supportEmail")` can return `mail` from the configuration entry. `addLast` places this source after higher-priority sources; the ordering must match your configuration policy. If the value does not exist or is not permitted for mapping, `getProperty(...)` returns `null`, allowing the resolver to check other sources.

**Important limitations:** Only use this pattern for configuration entries whose lifecycle matches the application's. Do not put per-user data into an application-wide `Environment`: data could leak across requests. `DirContextAdapter` is a snapshot of the entry at read time; when the entry changes on the server, the property source does not automatically refresh. If refreshing is needed, design a controlled reload and source-replacement mechanism.

## 6. Common Errors and How to Handle Them

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `getStringAttribute("mail")` returns `null` | Entry lacks `mail`, insufficient read permissions, or the search requested only specific attributes | Verify schema, ACLs, and the list of requested attributes in the query |
| Group list is incomplete | Used a single-value getter or the server does not provide `memberOf` | Read multi-valued attributes, check schema, or query membership from group entries |
| `ClassCastException` when reading an image | Binary attribute assumed to be a `String` | Use an object-based accessor and check the runtime type |
| Server value unchanged after `setAttributeValue(...)` | Changes only exist in the adapter | Call the appropriate `LdapTemplate` update operation with valid write permissions |
| Property in `Environment` is not resolved | `PropertySource` not registered, key not in allowlist, or shadowed by another source | Check registration, key mapping, and `PropertySources` precedence order |
| DN has duplicated base or resolves the wrong entry | Mixing full DNs with relative DNs in `ContextSource` | Standardize base DN conventions; build DNs with `LdapNameBuilder` when needed |

In real-world applications, apply these additional principles:

- **Respect schema and missing data:** Do not assume every entry has `mail`, `telephoneNumber`, or `memberOf`; treat fields as required only when backed by business constraints and explicit validation.
- **Preserve multi-valued semantics:** Do not rely on the ordering of LDAP attributes unless the schema guarantees order; normalize or sort at the application layer when stable display is required.
- **Restrict sensitive data:** Do not expose `userPassword`, tokens, or internal attributes in `PropertySource`, public DTOs, or logs. Limit queried attributes to what is needed and secure LDAP connections with TLS/LDAPS.
- **Distinguish connection errors from missing data:** Authentication, authorization, or connection errors must be handled separately; do not turn all errors into `null`, as that can mask directory outages.

## 7. Quick Mapper Testing Without an LDAP Server

`DirContextAdapter` can be instantiated directly in mapper tests to verify mapping rules. This tests property-reading logic and does not replace integration testing against an actual schema and server.

```java
import org.springframework.ldap.core.DirContextAdapter;

DirContextAdapter entry = new DirContextAdapter();
entry.setAttributeValue("uid", "an");
entry.setAttributeValue("cn", "Nguyen Van An");
entry.setAttributeValue("mail", "an@example.org");
entry.setAttributeValues("memberOf", new String[] {
        "cn=engineering,ou=groups,dc=example,dc=org",
        "cn=staff,ou=groups,dc=example,dc=org"
});

UserProfile profile = UserProfileMapper.from(entry);

assert "an".equals(profile.username());
assert "Nguyen Van An".equals(profile.displayName());
assert profile.groupDns().size() == 2;
```

In automated test environments, use JUnit assertions instead of Java's `assert` keyword, since Java assertions may be disabled when `-ea` is not enabled. At a minimum, test cases with missing `uid`, missing `mail`, missing `memberOf`, and multi-valued attributes.

## 8. Key Takeaways

In the **Resolvers and Accessors** topic, `DirContextAdapter` acts as the LDAP entry data source, while the mapper/accessor class determines how attributes are transformed into properties. `getStringAttribute(...)` fits single values; `getStringAttributes(...)` is for multi-valued attributes; `getObjectAttribute(...)` is for object-typed values. Mapping must account for schema, missing-data characteristics, and security requirements.

When LDAP data needs to feed into Spring's configuration system, implement a dedicated `PropertySource` with an allowlist of keys and an appropriate lifecycle scope. Both use cases share data from the adapter but serve distinct purposes: **domain object properties** and **application configuration properties**.
