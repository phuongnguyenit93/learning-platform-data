# Wildcards in ObjectName Key Values When Working with MXBeans

**`javax.management.ObjectName`** is the identifier of an MBean or MXBean in Java Management Extensions (JMX). Beyond representing **a specific name**, `ObjectName` can also represent a **query pattern** to match multiple MBeans by domain, key list, and **key values**. The focus of this lesson is the two wildcard characters **`*`** and **`?`** when used inside **values** such as `name=worker*` or `region=e?`.

A small difference can cause major bugs: if you want to register an MXBean whose real name is `alpha*literal`, writing `name=alpha*literal` creates a **pattern**, not a literal name. **Wrapping the value in double quotes is still not enough**: `name="alpha*"` remains a **property-value pattern**. When a literal value contains `*`, `?`, commas, equals signs, quotes, or special characters, use **`ObjectName.quote(rawValue)`** to encode and escape it properly.

This lesson belongs to the **MXBean** topic and uses APIs valid in **Java 17+ / Java SE 26**. A standalone Java program registers **nine MXBeans in a local `MBeanServer`**, demonstrating wildcard queries and common pitfalls. The code compiled with `javac --release 17` and ran successfully on the workspace JDK, with **28/28 checks PASS**; no JMX remote connector or network port is opened.

## 1. Learning objectives

After completing this lesson, you will be able to:

1. Distinguish an exact identifying `ObjectName` from a pattern `ObjectName` used in queries.
2. Write the `domain:key=value,key2=value2` syntax and state the constraints on domain names, key names, and key values.
3. Understand that `*` matches **0 or more characters** and `?` matches **exactly 1 character** in property-value patterns.
4. Explain why wildcards **inside double quotes** can still act as patterns.
5. Use `ObjectName.quote` and `ObjectName.unquote` to build and decode literal values containing `*`, `?`, `,`, `=`, quotes, and backslashes.
6. Distinguish **property-value patterns**, **property-list patterns**, and **domain patterns**.
7. Use `isPattern()`, `isPropertyValuePattern()`, `isPropertyValuePattern("name")`, `isPropertyListPattern()`, and `isDomainPattern()`.
8. Understand that `name=alpha*` **does not allow extra keys by default**: `,*` is required to match additional properties.
9. Distinguish patterns `name=alpha*,*` and `name="alpha*",*` when the registry contains both quoted and unquoted values.
10. Register MXBeans using **non-pattern `ObjectName`s**, and query using `MBeanServer.queryNames(pattern, null)`.
11. Use `StandardMBean(implementation, interface, true)` and `JMX.newMXBeanProxy` with a typed MXBean.
12. Understand that key-property order does not change identity, and `getCanonicalName()` provides a stable representation.
13. Prevent concatenating raw input into JMX names from altering property counts or unintentionally injecting wildcards.
14. Never treat wildcard queries as an authentication/authorization mechanism; secure the JMX management interface properly.

## 2. What is an `ObjectName`?

General syntax:

```text
domain:key1=value1,key2=value2
```

Example of an MXBean monitoring a cache:

```text
com.example.jmx:type=Cache,name=alpha1,region=eu
```

- **Domain**: `com.example.jmx`, used to group MBeans. Reverse-DNS naming reduces collisions across libraries and applications.
- **Key property** `type=Cache`: one property of the name. `type` is the **key**, `Cache` is the **value**.
- **Key property** `name=alpha1`: identifies the cache within the group.
- **Key property** `region=eu`: indicates the region, chosen as part of this example MXBean's identity.
- **Property order does not affect equality**. `type=Cache,name=alpha1,region=eu` and `region=eu,name=alpha1,type=Cache` are the exact same `ObjectName`.

`ObjectName` is immutable. It is **not** an MXBean implementation, holds no metrics, performs no network I/O, and grants no permissions. The JMX server uses it to register and query MBeans.

### 2.1. Distinguishing MXBean and `ObjectName`

An **MXBean** defines the management interface, typically getters/setters/operations using types compatible with JMX Open Types. `ObjectName` is simply the instance's **registration name**.

Example interface:

```java
public interface CacheStatsMXBean {
    long getHitCount();
    String getState();
}
```

This is an **illustrative interface snippet**. The complete program in section 9 defines the class, wraps it with `StandardMBean(..., true)`, registers it with `MBeanServer`, and invokes `JMX.newMXBeanProxy`.

`ObjectName` wildcard rules apply identically to **both MBeans and MXBeans**. There is no separate wildcard syntax just because an interface name ends with `MXBean`.

### 2.2. Character restrictions in domain, key, and value

| Part | Example | Key rules |
| --- | --- | --- |
| Domain | `com.example.jmx` | Cannot contain `:`. Containing `*` or `?` makes it a domain pattern. |
| Key name | `type`, `name`, `region` | Must be non-empty; cannot contain `,`, `=`, `:`, `*`, or `?`. No duplicate keys. |
| Unquoted value | `alpha1`, `alpha*`, `e?` | Cannot contain `,`, `=`, `:`, or quotes; `*`/`?` act as wildcards. |
| Quoted value | `"alpha zone"`, `"alpha\*literal"` | Quotes and backslash escapes have meaning; **unescaped** wildcards remain patterns. |
| Key-property list | `type=Cache,name=alpha1` | Key–value pairs separated by commas. |
| Wildcard list | `type=Cache,*` | `*` is a **standalone element** in the property list, permitting additional properties. |

**Whitespace is significant** in names. `name=alpha1` differs from `name= alpha1`; spaces around commas can inadvertently become part of key names. Never arbitrarily `trim()` name parts without explicit rules.

### 2.3. Exact names and pattern names

```text
Exact name:
  com.example.jmx:type=Cache,name=alpha1,region=eu

Value pattern:
  com.example.jmx:type=Cache,name=alpha*,region=eu

Pattern allowing extra properties:
  com.example.jmx:type=Cache,name=alpha*,*

Domain and property-list pattern:
  com.example.*:type=Cache,*
```

A pattern `ObjectName` is used to match **multiple** MBeans, never to identify a single registered instance. In dynamic code, assert `name.isPattern() == false` before `registerMBean`.

## 3. Two key-value wildcards: `*` and `?`

In a **property-value pattern**:

- **`*`** matches a sequence of **0 or more** characters.
- **`?`** matches **exactly one** character.
- Multiple wildcards can be combined: `name=api-*-?`.
- Matching operates within **the value of that specific key**, not as a syntax for matching multiple key names.
- Matching is **case-sensitive**; `ALPHA*` differs from `alpha*`.

Examples when values are **unquoted**:

| Pattern | Matching values | Non-matching values |
| --- | --- | --- |
| `name=alpha*` | `alpha`, `alpha1`, `alpha-prod` | `beta` |
| `name=alpha?` | `alpha1`, `alphaX` | `alpha`, `alpha123` |
| `name=*prod` | `prod`, `west-prod` | `product-us` |
| `region=e?` | `eu`, `en` | `e`, `europe` |
| `type=Cache` | `Cache` | `cache` |
| `name=*` | Any valid value for key `name` matching the pattern. | Does not allow missing the `name` key. |

**Second table note:** a property-value match inspects only the **named key's** value. If a pattern omits `name`, it places no constraint on `name`; if a pattern includes `name=*`, it requires the `name` key to be present on the target name.

### 3.1. Why does a name with `*` become a pattern?

```java
ObjectName valuePattern = new ObjectName(
        "com.example.jmx:type=Cache,name=alpha*,region=eu");

System.out.println(valuePattern.isPattern());              // true
System.out.println(valuePattern.isPropertyValuePattern()); // true
System.out.println(valuePattern.isPropertyValuePattern("name")); // true
```

This is a **code snippet**; it requires `import javax.management.ObjectName` and handling checked exceptions. The `*` character searches for names starting with `alpha`, rather than describing a cache literally named `alpha*`.

### 3.2. Quoted values can still contain wildcards

A common misconception:

```text
name="alpha*"
```

This **is still a pattern** if `*` is unescaped inside the quoted value. The `ObjectName` Javadoc explicitly states that `*`/`?` inside quotes are treated as wildcards unless preceded by a valid backslash escape. In Java:

```java
ObjectName quotedPattern = new ObjectName(
        "com.example.jmx:type=Cache,name=\"alpha*\",region=eu");
System.out.println(quotedPattern.isPropertyValuePattern("name")); // true
```

This is a snippet. **Quotes do not disable wildcards**, which is especially dangerous if code merely wraps user input in `"` assuming it is safely escaped.

## 4. Using `ObjectName.quote` to keep `*` and `?` literal

When data represents an **actual instance name**, always treat it as a **literal value**, never a pattern. Use:

```java
String rawName = "alpha*literal";
String encodedValue = ObjectName.quote(rawName);

ObjectName exact = new ObjectName(
        "com.example.jmx:type=Cache,name="
                + encodedValue + ",region=eu");

System.out.println(exact.isPattern()); // false
```

`ObjectName.quote("alpha*literal")` returns a quoted string with escaped wildcards, equivalent to JMX text form:

```text
name="alpha\*literal"
```

Similarly, `ObjectName.quote("alpha?literal")` produces:

```text
name="alpha\?literal"
```

The backslash `\` inside a **quoted value** escapes `*` or `?`. Inside a **Java string literal** when writing escapes manually, each backslash must be doubled as `\\`. That is why `ObjectName.quote(raw)` is safer and cleaner than building escapes by hand.

### 4.1. `quote` also protects commas and equals signs

Suppose a user-supplied instance name is:

```text
sales,west=1
```

Wrong:

```java
String unsafe = "com.example.jmx:type=Cache,name="
        + userInput + ",region=ap";
ObjectName parsed = new ObjectName(unsafe);
```

If `userInput == "sales,west=1"`, that name is parsed as **4 key properties**: `type=Cache`, `name=sales`, `west=1`, `region=ap`. It may **succeed without throwing** while carrying a corrupted name structure.

Right:

```java
ObjectName safe = new ObjectName(
        "com.example.jmx:type=Cache,name="
        + ObjectName.quote(userInput)
        + ",region=ap");
```

When properly quoted, `getKeyPropertyList().size() == 3`, and `ObjectName.unquote(safe.getKeyProperty("name"))` returns `sales,west=1`.

**Protective rule:** never concatenate raw user input directly into an `ObjectName`. Treat quoting as ensuring **structural integrity and preventing unintended patterns**. It does not replace authentication, authorization, or tenant isolation for JMX management operations.

### 4.2. Characters handled by `ObjectName.quote`

Per the Java SE 26 Javadoc, `ObjectName.quote(String)` handles:

- Double quote `"` via escaping.
- `*` as `\*`.
- `?` as `\?`.
- Backslash as a double backslash.
- Newline as the `\n` escape sequence inside the quoted value.

In `ObjectName`, **raw newlines are invalid**, whereas a quoted escaped newline can represent newline content. The program in section 9 verifies `quoteProtectsSpecialCharacters=PASS` using test data with commas, equals signs, colons, backslashes, quotes, wildcards, and newlines.

### 4.3. `ObjectName.unquote` is only for quoted values

`ObjectName.getKeyProperty("name")` returns the stored **representation** of the key value. If you used `ObjectName.quote(...)` at registration, the returned value still contains quotes/escapes. To recover the original string:

```java
String original = ObjectName.unquote(
        registeredName.getKeyProperty("name"));
```

This snippet assumes `registeredName` was built from a **quoted name**. `unquote` requires valid quoted input and should not be called blindly on unquoted property values. If a system mixes quoted and unquoted values, define the serialization convention before decoding.

### 4.4. Do not use shell/SQL-style escaping instead of `quote`

Forms like `name=alpha\*literal` are **not a safe substitute** for `ObjectName.quote` in unquoted values. In `ObjectName`, backslash escaping of wildcards applies inside **quoted values**. On the tested JDK, unquoted `name=alpha\*literal` remains a property-value pattern, not a literal name. Always use `ObjectName.quote` to eliminate ambiguity.

## 5. Three distinct pattern levels

`ObjectName` supports three pattern dimensions:

| Type | Example | Role | Inspection API |
| --- | --- | --- | --- |
| **Domain pattern** | `com.example.*:type=Cache,region=eu` | Domain contains `*` or `?`. | `isDomainPattern()` |
| **Property-value pattern** | `name=alpha*`, `region=e?` | Wildcard inside a **key value**. | `isPropertyValuePattern()`, `isPropertyValuePattern(key)` |
| **Property-list pattern** | `type=Cache,*` | Allows **additional key properties** beyond those listed. | `isPropertyListPattern()` |

`isPropertyPattern()` is true if there is a **value pattern, a list pattern, or both**. `isPattern()` is true if there is a **domain pattern or a property pattern**.

### 5.1. Property-value pattern vs. property-list pattern

Consider three MXBeans:

```text
com.example.jmx:type=Cache,name=alpha,region=eu
com.example.jmx:type=Cache,name=alpha1,region=eu
com.example.jmx:type=Cache,name=alpha2,region=us
```

Two patterns:

```text
com.example.jmx:type=Cache,name=alpha*
com.example.jmx:type=Cache,name=alpha*,*
```

The first pattern **matches none** of the three names above because it lists only `type` and `name`, while the registered names also have `region`. The second pattern with **`,*`** permits the extra `region` key and matches all three.

**This is the most common mistake when `queryNames` returns an empty set despite a matching prefix.**

### 5.2. `*` outside a property value has a distinct meaning

In:

```text
domain:type=Cache,*
```

`*` is a **standalone element in the property list**, meaning any number of additional key properties are permitted—it is not matching a specific key's value.

In:

```text
domain:type=Cache,name=*
```

`*` sits **after `=`**, meaning it is a **value wildcard for `name`**; it does not permit any keys beyond those two listed keys.

In:

```text
domain:type=Cache,name=*,*
```

both **wildcard types are combined**: any value for `name`, plus additional properties permitted.

### 5.3. No wildcards in key names

A property key must be a valid concrete name. For instance, `nam*=alpha` is not valid syntax for selecting keys starting with `nam`. Placing wildcards in key names violates the grammar. To discover instances that may use `name` or `service`, run a scoped broad query and inspect keys afterward, or enforce a uniform naming convention.

## 6. Quoted and unquoted wildcards can yield different results

This is especially easy to overlook if an application sometimes calls `ObjectName.quote` and other times builds unquoted names.

Suppose the registry holds:

```text
Unquoted:
  name=alpha
  name=alpha1
  name=alpha2

Quoted:
  name="alpha zone"
  name="alpha\*literal"
  name="alpha\?literal"
  name="alphaX"
```

Every name above also has `type=Cache` and `region=...`. On the tested JDK:

| Query with `,*` | Result | Why |
| --- | --- | --- |
| `name=alpha*,*` | Three **unquoted** names. | Prefix match on representations without quotes. |
| `name=alpha?,*` | Two unquoted: `alpha1` and `alpha2`. | `?` matches one character. |
| `name="alpha*",*` | Four **quoted** names. | Quotes are part of the representation; wildcard remains active. |
| `name="alpha?",*` | One quoted: `"alphaX"`. | `?` matches one character before the closing quote. |
| `name="alpha\*literal",region=eu` | Exact quoted name with literal `*`. | `\*` is an escaped literal inside the quoted value. |

**Why do quotes matter?** The Javadoc specifies that quotes and backslashes of quoted values are part of the `ObjectName`'s value representation. Consequently, unquoted patterns and quoted patterns are not necessarily equivalent.

Consequences:

- If you **always quote string values at registration**, query patterns searching by name must match the **quoted representation**.
- If the registry mixes quoted and unquoted names, a single wildcard pattern may not cover both groups as expected.
- Never assume `ObjectName.quote(prefix + "*")` builds a prefix pattern: `quote` **escapes `*` into a literal**, because it is built for **concrete values**, not wildcard queries.
- When dynamic patterns are needed, build them under a **fixed naming convention**, escape all user-controlled segments, and append wildcards only under trusted code control; test both quoted and unquoted cases.
- For most applications, pick one simple convention—**quote all dynamic string values at registration**—and design compatible query patterns from the start.

## 7. APIs for checking patterns and querying `MBeanServer`

Useful methods:

```java
ObjectName pattern = new ObjectName(
        "com.example.jmx:type=Cache,name=alpha*,*");

boolean anyPattern = pattern.isPattern();
boolean domainPattern = pattern.isDomainPattern();
boolean valuePattern = pattern.isPropertyValuePattern();
boolean namePattern = pattern.isPropertyValuePattern("name");
boolean listPattern = pattern.isPropertyListPattern();
boolean propertyPattern = pattern.isPropertyPattern();
```

This is a snippet; `isPropertyValuePattern("name")` can throw `IllegalArgumentException` if the requested key does not exist, and `NullPointerException` if the key is null.

### 7.1. `queryNames` and result sets

```java
Set<ObjectName> matchedNames = server.queryNames(pattern, null);
```

`server` is an initialized `MBeanServer`. Passing `null` means no additional `QueryExp` filter is applied. The result is a `Set<ObjectName>` with **no guaranteed iteration order**. When stable output ordering is needed:

```java
List<String> ordered = matchedNames.stream()
        .map(ObjectName::getCanonicalName)
        .sorted()
        .toList();
```

Both snippets require appropriate imports. When MBeans are registered/unregistered dynamically, the result set can change between `queryNames` calls; never treat a query as a globally immutable snapshot under concurrency.

### 7.2. `apply(ObjectName)` to test matching against a name

`ObjectName.apply(otherName)` returns true if the pattern matches a **non-pattern `ObjectName`**, or if two non-pattern names are equal. Per the Javadoc, if `otherName` **is itself a pattern**, `apply` returns false.

```java
ObjectName prefix = new ObjectName(
        "com.example.jmx:type=Cache,name=alpha*,*");
ObjectName exact = new ObjectName(
        "com.example.jmx:type=Cache,name=alpha1,region=eu");

System.out.println(prefix.apply(exact)); // true
System.out.println(prefix.apply(prefix)); // false
```

This is a snippet. `apply` does not contact the JMX server or check authorization; it compares two `ObjectName`s according to JMX matching semantics.

### 7.3. `isRegistered` and `registerMBean` are not wildcard queries

`MBeanServer.registerMBean(mbean, name)` requires identifying **one concrete MBean**; patterns are invalid and runtime can throw `RuntimeOperationsException`. On the tested JDK, registering `name=alpha*` was rejected in exactly that way.

`isRegistered(exactName)` checks a single registered name. To search by pattern, use `queryNames(pattern, null)`, never `isRegistered(pattern)`.

### 7.4. Canonical name aids comparison and logging

`ObjectName.getCanonicalName()` sorts key properties by key name in canonical form:

```text
Input:     com.example.jmx:type=Cache,name=alpha1,region=eu
Canonical: com.example.jmx:name=alpha1,region=eu,type=Cache
```

`ObjectName` equality does not depend on key order. Avoid comparing raw strings before and after property reordering; use `ObjectName.equals` or the canonical form.

## 8. Registering an MXBean while keeping `ObjectName` accurate

In JMX, you can construct an MXBean from a class implementing a management interface and wrap it:

```java
StandardMBean mx = new StandardMBean(
        new CacheStats(11),
        CacheStatsMXBean.class,
        true);

ObjectName name = new ObjectName(
        "com.example.jmx:type=Cache,name=alpha1,region=eu");

server.registerMBean(mx, name);
```

This is a **snippet within a concrete class context**; the standalone program in the next section provides `CacheStats`, `CacheStatsMXBean`, `server`, imports, and full lifecycle.

Key points:

- `true` in `StandardMBean(..., true)` indicates the interface uses **MXBean** rules rather than Standard MBean rules.
- `name` must **not be a pattern**.
- `getAttribute(name,"HitCount")` reads the management attribute from `getHitCount()`.
- `JMX.newMXBeanProxy(connection, name, CacheStatsMXBean.class)` provides typed MXBean interface access.
- `ObjectName` naming and matching are orthogonal to MXBean Open Type mapping.
- Unregister with `unregisterMBean(name)` when the object's lifecycle ends to avoid stale registrations and name collisions.

## 9. Complete Java 17+ program: `ObjectNameWildcardDemo.java`

The program creates an **in-process private `MBeanServer`** and registers 9 cache-statistics MXBeans. All `com.example.jmx` domain examples are test data; it connects to no real domain and opens no remote JMX.

Data included:

| Value name | Serialization style | Region | Purpose |
| --- | --- | --- | --- |
| `alpha` | Unquoted | `eu` | Proves `*` matches an empty suffix. |
| `alpha1` | Unquoted | `eu` | Proves `?` matches one character. |
| `alpha2` | Unquoted | `us` | Proves wildcard matches across regions. |
| `beta` | Unquoted | `eu` | Negative match. |
| `alpha zone` | Quoted | `us` | Value containing spaces. |
| `alpha*literal` | Quoted, escaped `*` | `eu` | Literal wildcard requiring quoting. |
| `alpha?literal` | Quoted, escaped `?` | `us` | Literal wildcard requiring quoting. |
| `alphaX` | Quoted | `eu` | `?` in quoted pattern matches one character. |
| `sales,west=1` | Quoted | `ap` | Prevents comma from creating a new property. |

### 9.1. Full source

**Save as UTF-8 in `ObjectNameWildcardDemo.java`:**

```java
import javax.management.JMX;
import javax.management.MBeanServer;
import javax.management.MBeanServerFactory;
import javax.management.ObjectName;
import javax.management.RuntimeOperationsException;
import javax.management.StandardMBean;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;

public final class ObjectNameWildcardDemo {
    public interface CacheStatsMXBean {
        long getHitCount();
        String getState();
    }
    public static final class CacheStats implements CacheStatsMXBean {
        private final long hitCount;
        CacheStats(long hitCount) { this.hitCount = hitCount; }
        @Override public long getHitCount() { return hitCount; }
        @Override public String getState() { return "READY"; }
    }

    private static final String DOMAIN = "com.example.jmx";
    private static int passed;

    private static void check(String label, boolean actual) {
        if (!actual) throw new AssertionError(label);
        passed++;
        System.out.println(label + "=PASS");
    }
    private static ObjectName name(String rawValue, String region,
                                   boolean quote) throws Exception {
        String safeValue = quote ? ObjectName.quote(rawValue) : rawValue;
        ObjectName n = new ObjectName(DOMAIN + ":type=Cache,name="
                + safeValue + ",region=" + region);
        if (n.isPattern()) {
            throw new IllegalArgumentException(
                    "Registration name must be exact");
        }
        return n;
    }
    private static ObjectName register(
            MBeanServer server, List<ObjectName> names,
            String rawValue, String region, boolean quote, long hits)
            throws Exception {
        ObjectName n = name(rawValue, region, quote);
        server.registerMBean(new StandardMBean(
                new CacheStats(hits), CacheStatsMXBean.class, true), n);
        names.add(n);
        return n;
    }
    private static Set<ObjectName> query(
            MBeanServer server, String pattern) throws Exception {
        return server.queryNames(new ObjectName(pattern), null);
    }

    public static void main(String[] args) throws Exception {
        MBeanServer server = MBeanServerFactory.createMBeanServer();
        List<ObjectName> names = new ArrayList<>();
        try {
            ObjectName alpha = register(
                    server, names, "alpha", "eu", false, 10);
            ObjectName alpha1 = register(
                    server, names, "alpha1", "eu", false, 11);
            ObjectName alpha2 = register(
                    server, names, "alpha2", "us", false, 12);
            register(server, names, "beta", "eu", false, 20);
            ObjectName space = register(
                    server, names, "alpha zone", "us", true, 30);
            ObjectName literalStar = register(
                    server, names, "alpha*literal", "eu", true, 40);
            ObjectName literalQuestion = register(
                    server, names, "alpha?literal", "us", true, 50);
            ObjectName quotedOneChar = register(
                    server, names, "alphaX", "eu", true, 60);
            ObjectName commaValue = register(
                    server, names, "sales,west=1", "ap", true, 70);

            check("registeredNineExact", names.size() == 9
                    && names.stream().allMatch(server::isRegistered)
                    && names.stream().noneMatch(ObjectName::isPattern));

            check("mxbeanAttribute", Long.valueOf(11L).equals(
                    server.getAttribute(alpha1, "HitCount")));
            check("mxbeanProxy", JMX.newMXBeanProxy(
                    server, alpha2, CacheStatsMXBean.class)
                    .getState().equals("READY"));

            ObjectName reordered = new ObjectName(
                    DOMAIN + ":region=eu,name=alpha1,type=Cache");
            check("canonicalOrderEquals", alpha1.equals(reordered)
                    && alpha1.getCanonicalName().equals(
                    reordered.getCanonicalName()));

            String base = DOMAIN + ":type=Cache,name=";
            ObjectName withoutExtraKeys = new ObjectName(base + "alpha*");
            ObjectName withExtraKeys = new ObjectName(base + "alpha*,*");

            check("valuePatternFlag",
                    withExtraKeys.isPattern()
                    && withExtraKeys.isPropertyValuePattern()
                    && withExtraKeys.isPropertyValuePattern("name")
                    && !withExtraKeys.isPropertyValuePattern("type"));
            check("listPatternFlag",
                    !withoutExtraKeys.isPropertyListPattern()
                    && withExtraKeys.isPropertyListPattern());
            check("noListWildcardRequiresExactKeys",
                    query(server, base + "alpha*").isEmpty());

            Set<ObjectName> prefix = query(server, base + "alpha*,*");
            check("unquotedStarPrefixThree",
                    prefix.size() == 3
                    && prefix.contains(alpha)
                    && prefix.contains(alpha1)
                    && prefix.contains(alpha2));
            check("unquotedQuestionOneCharacter",
                    query(server, base + "alpha?,*").size() == 2);
            check("unquotedRegionEuTwo",
                    query(server, base + "alpha*,region=eu").size() == 2);
            check("wildcardRegionOneCharacter",
                    query(server, base + "alpha*,region=e?").size() == 2);

            ObjectName quotedWildcard =
                    new ObjectName(base + "\"alpha*\",*");
            Set<ObjectName> quotedMatches =
                    server.queryNames(quotedWildcard, null);
            check("quotedStarStillPattern",
                    quotedWildcard.isPropertyValuePattern("name"));
            check("quotedWildcardMatchesFourQuoted",
                    quotedMatches.size() == 4
                    && quotedMatches.contains(space)
                    && quotedMatches.contains(literalStar)
                    && quotedMatches.contains(literalQuestion)
                    && quotedMatches.contains(quotedOneChar));
            check("quotedPatternDoesNotMatchUnquoted",
                    !quotedMatches.contains(alpha)
                    && !quotedMatches.contains(alpha1));
            check("quotedQuestionMatchesOneQuoted",
                    query(server, base + "\"alpha?\",*")
                    .equals(Set.of(quotedOneChar)));

            check("quoteEscapesLiteralStar",
                    !literalStar.isPattern()
                    && server.isRegistered(literalStar)
                    && ObjectName.quote("alpha*literal")
                    .equals(literalStar.getKeyProperty("name")));
            check("quoteEscapesLiteralQuestion",
                    !literalQuestion.isPattern()
                    && server.isRegistered(literalQuestion));
            check("unquoteRoundTrip",
                    ObjectName.unquote(literalStar.getKeyProperty("name"))
                    .equals("alpha*literal"));
            check("unquotedStarWouldBePattern",
                    new ObjectName(base + "alpha*literal,region=eu")
                    .isPropertyValuePattern("name"));

            String unusual = "r,=:\\\"*?\n";
            ObjectName safeUnusual = name(unusual, "test", true);
            check("quoteProtectsSpecialCharacters",
                    !safeUnusual.isPattern()
                    && ObjectName.unquote(
                            safeUnusual.getKeyProperty("name"))
                    .equals(unusual));

            ObjectName injected = new ObjectName(
                    DOMAIN + ":type=Cache,name=sales,west=1,region=ap");
            check("rawCommaChangesKeySet",
                    injected.getKeyPropertyList().size() == 4
                    && "sales".equals(injected.getKeyProperty("name"))
                    && "1".equals(injected.getKeyProperty("west")));
            check("quotedCommaKeepsThreeKeys",
                    commaValue.getKeyPropertyList().size() == 3
                    && "sales,west=1".equals(ObjectName.unquote(
                    commaValue.getKeyProperty("name"))));

            check("domainWildcardMatchesNine",
                    query(server, "com.example.*:type=Cache,*").size() == 9);
            check("caseSensitiveNoMatch",
                    query(server, base + "ALPHA*,*").isEmpty());
            check("propertyListWildcardMatchesNine",
                    query(server, DOMAIN + ":type=Cache,*").size() == 9);

            boolean rejected = false;
            try {
                server.registerMBean(new StandardMBean(
                        new CacheStats(0), CacheStatsMXBean.class, true),
                        new ObjectName(base + "alpha*,region=eu"));
            } catch (RuntimeOperationsException expected) {
                rejected = true;
            }
            check("patternCannotBeRegistrationName", rejected);
            check("patternApplyMatchesOnlyNonPattern",
                    withExtraKeys.apply(alpha1)
                    && !withExtraKeys.apply(literalStar)
                    && !withExtraKeys.apply(withExtraKeys));
            check("canonicalNameSorted",
                    alpha1.getCanonicalName().equals(
                    DOMAIN + ":name=alpha1,region=eu,type=Cache"));

            final int expected = 28;
            if (passed != expected) {
                throw new AssertionError("Expected " + expected
                        + " tests, got " + passed);
            }
            System.out.println("checks=" + passed + "/" + expected);
        } finally {
            for (ObjectName n : names) {
                if (server.isRegistered(n)) {
                    server.unregisterMBean(n);
                }
            }
            MBeanServerFactory.releaseMBeanServer(server);
        }
    }
}
```

**Code explanation:** `name(...)` intentionally takes a `quote` parameter to construct two name groups for testing. **In applications accepting dynamic input, use `ObjectName.quote(rawValue)` for every data-derived value**, never `quote=false` with user input. `quote=false` in the demo applies solely to known literal test strings in source code.

The program uses `StandardMBean(...,true)` so the MXBean is explicitly recognized; `MBeanServerFactory.createMBeanServer()` creates a private local JMX server rather than enabling a remote JMX agent. `finally` unregisters the created registrations and releases the server.

### 9.2. Compiling and running

Requires JDK 17 or newer; in a terminal inside the directory containing the file:

```bash
javac --release 17 -encoding UTF-8 ObjectNameWildcardDemo.java
java ObjectNameWildcardDemo
```

`javax.management` resides in Java's standard **`java.management`** module. Running from the classpath as above requires no Maven/Gradle, external libraries, or `--add-exports`. When using a **named module** with `module-info.java`, declare `requires java.management;`.

### 9.3. Verified exact stdout

```text
registeredNineExact=PASS
mxbeanAttribute=PASS
mxbeanProxy=PASS
canonicalOrderEquals=PASS
valuePatternFlag=PASS
listPatternFlag=PASS
noListWildcardRequiresExactKeys=PASS
unquotedStarPrefixThree=PASS
unquotedQuestionOneCharacter=PASS
unquotedRegionEuTwo=PASS
wildcardRegionOneCharacter=PASS
quotedStarStillPattern=PASS
quotedWildcardMatchesFourQuoted=PASS
quotedPatternDoesNotMatchUnquoted=PASS
quotedQuestionMatchesOneQuoted=PASS
quoteEscapesLiteralStar=PASS
quoteEscapesLiteralQuestion=PASS
unquoteRoundTrip=PASS
unquotedStarWouldBePattern=PASS
quoteProtectsSpecialCharacters=PASS
rawCommaChangesKeySet=PASS
quotedCommaKeepsThreeKeys=PASS
domainWildcardMatchesNine=PASS
caseSensitiveNoMatch=PASS
propertyListWildcardMatchesNine=PASS
patternCannotBeRegistrationName=PASS
patternApplyMatchesOnlyNonPattern=PASS
canonicalNameSorted=PASS
checks=28/28
```

There are **28 PASS results and one summary line**, completely deterministic because it prints only check labels rather than `MBeanServerDelegate` details or random `Set` iteration order. The entire program compiled with `--release 17` and ran successfully in the available JDK environment without using a JMX remote connector.

## 10. Understanding test results by group

### 10.1. Real-named, callable MXBeans

- `registeredNineExact` confirms 9 MBeans were created, all 9 `ObjectName`s are **non-patterns**, and all are registered.
- `mxbeanAttribute` reads `HitCount=11` from `getHitCount()` via JMX.
- `mxbeanProxy` uses a typed proxy and checks state `READY`.
- `canonicalOrderEquals` confirms `region=eu,name=alpha1,type=Cache` equals the name with reordered properties.

### 10.2. Property-value wildcard vs. property-list wildcard

- `valuePatternFlag`: `name=alpha*` is recognized as a value pattern, while `type=Cache` is not.
- `listPatternFlag`: adding `,*` makes `isPropertyListPattern()` true.
- `noListWildcardRequiresExactKeys`: a query omitting `region` and omitting the list wildcard matches nothing, returning empty.
- `unquotedStarPrefixThree`: with `,*`, prefix `alpha*` matches `alpha`, `alpha1`, and `alpha2`; `alpha` proves `*` can match **zero characters**.
- `unquotedQuestionOneCharacter`: `alpha?` matches only `alpha1` and `alpha2`.
- `unquotedRegionEuTwo`: `alpha*` combined with `region=eu` matches only `alpha` and `alpha1`.
- `wildcardRegionOneCharacter`: `region=e?` matches `eu` but not `us`.

### 10.3. Quoted wildcards are not disabled

- `quotedStarStillPattern` confirms `name="alpha*"` is still a value pattern.
- `quotedWildcardMatchesFourQuoted`: the quoted query finds `alpha zone`, `alpha*literal`, `alpha?literal`, and `alphaX` registered with quoted representations.
- `quotedPatternDoesNotMatchUnquoted`: the quoted query does not match unquoted `alpha`/`alpha1`.
- `quotedQuestionMatchesOneQuoted`: quoted `name="alpha?"` matches only `"alphaX"`.

This is a JDK-verified demonstration: **quotes do not replace escaping**, and matching can differ when a registry mixes quoted and unquoted values.

### 10.4. Quoting literal values

- `quoteEscapesLiteralStar`: raw `alpha*literal` is quoted into a literal and is no longer a pattern.
- `quoteEscapesLiteralQuestion`: same for `alpha?literal`.
- `unquoteRoundTrip`: decodes cleanly back to the raw value.
- `unquotedStarWouldBePattern`: writing raw `alpha*literal` unquoted into `ObjectName` makes it a pattern.
- `quoteProtectsSpecialCharacters`: punctuation, backslashes, quotes, wildcards, and newlines are all quoted/unquoted accurately.

### 10.5. Name structural safety

- `rawCommaChangesKeySet`: raw concatenation of `sales,west=1` splits into **two properties** `name=sales` and `west=1`.
- `quotedCommaKeepsThreeKeys`: `ObjectName.quote` preserves `sales,west=1` as a single value and keeps the expected three keys.
- `patternCannotBeRegistrationName`: the server rejects registering a pattern `ObjectName`.
- `patternApplyMatchesOnlyNonPattern`: `apply` does not treat another pattern as a concrete MBean name.

### 10.6. Domain and canonicalization

- `domainWildcardMatchesNine` finds all 9 MXBeans in domain `com.example.*`.
- `caseSensitiveNoMatch` shows `ALPHA*` does not match `alpha...`.
- `propertyListWildcardMatchesNine` queries all `Cache` MXBeans in the domain via `type=Cache,*`.
- `canonicalNameSorted` confirms canonical representation sorts keys lexically.

## 11. Common mistakes in real MXBean applications

| Mistake | Symptom | Fix |
| --- | --- | --- |
| Building registration name from `name=alpha*literal`. | `isPattern()==true`; cannot register as a concrete name. | `ObjectName.quote("alpha*literal")`. |
| Only adding quotes `name="alpha*"`. | Still a wildcard pattern. | Escape `*` as literal via `quote`. |
| Raw-concatenating names with `,` or `=`. | Adds/alters key properties unexpectedly. | Quote raw string values; validate key schema. |
| Thinking `name=alpha*` also permits `region`. | `queryNames` returns empty despite matching prefix names. | Add `,*` or list all keys. |
| Confusing `name=*` with `,*`. | Query returns unexpected results. | Distinguish value wildcard from property-list wildcard. |
| Writing unquoted `name=alpha\*literal`. | Does not achieve intended literal escaping. | Use quoted values via `ObjectName.quote`. |
| Registering some names quoted and others unquoted. | Prefix query matches only one group. | Enforce a consistent serialization convention. |
| Using `ObjectName.quote(prefix + "*")` to search. | Wildcard gets escaped into a literal. | Construct search patterns intentionally and test separately. |
| Treating wildcards as regex `alpha.*`. | JMX glob semantics differ from regex. | `*` matches any string, `?` matches one character. |
| Putting `*` in key name `na*=...`. | Invalid syntax. | Wildcards belong only in domain/value/list positions. |
| Comparing names by raw `String` with different property orders. | Reports false mismatches. | Use `ObjectName.equals` or canonical form. |
| Assuming query `Set` has stable order. | Flaky output/tests. | Sort canonical names when displaying. |
| Using `isRegistered(pattern)` to find multiple beans. | Does not perform query matching as expected. | `queryNames(pattern,null)`. |
| Confusing `ObjectName` patterns with Java `Pattern` regex. | Query matches too few or too many beans. | Use exact JMX `ObjectName` syntax. |
| Using wildcard names to authorize tenant data. | Can match MBeans outside the tenant. | Independent AuthN/AuthZ enforcing scope. |
| Enabling remote JMX without auth/TLS. | Exposes operational data and sensitive operations. | Restrict network, enforce auth, TLS, and permissions. |
| Not unregistering MBeans. | Stale registry, collisions, or memory pressure. | Clear registration and cleanup lifecycles. |
| Using generic domain `default` across libraries. | High risk of name collisions. | Reverse-DNS domain per owner. |
| Logging user input containing credentials into `ObjectName`. | Sensitive data exposed via JMX/listings. | Never put secrets/PII into MXBean names. |

## 12. Building dynamic names safely and queryable long-term

### 12.1. Define an explicit naming schema

Example naming convention:

```text
com.example.jmx:type=Cache,name="raw-id",region=us
```

Every instance has exactly three keys: `type`, `name`, and `region`. Every data-derived `name` is quoted, even when it has no special characters. `region` should come from an internal allowlist or also be quoted if sourced from untrusted data.

Pattern:

```java
String rawId = externalName;
String safeName = ObjectName.quote(rawId);
String safeRegion = ObjectName.quote(region);

ObjectName exact = new ObjectName(
        "com.example.jmx:type=Cache,name="
        + safeName + ",region=" + safeRegion);

if (exact.isPattern()) {
    throw new IllegalStateException(
            "Registration ObjectName must not be a pattern");
}
```

This is an illustrative snippet requiring populated `externalName`/`region` and imports; it is not a standalone Java file. When you **also quote `region`**, query patterns must follow matching rules compatible with quoted values.

### 12.2. Never mix raw values and pattern text

Keep the two concepts distinctly named in code:

- `rawName`: user/instance name, **literal**, must be quoted.
- `queryPattern`: search pattern **constructed by trusted code**, containing intentional `*`/`?`.
- `exactObjectName`: must satisfy `!isPattern()` for registration and single-MBean `getAttribute`.
- `objectNamePattern`: for `queryNames`, never registration.

If end users can supply wildcards in queries, enforce allowlists and quotas to bound match scope and result counts. Never expose a raw wildcard parser on an unauthenticated management API.

### 12.3. Never invent an authorization boundary solely via domain names

Domains and key properties are **identifiers**, not a sandbox. A query `*:type=Cache,*` can discover many MBeans if the caller can inspect the registry. Protect remote JMX with authenticated connectors, transport protection, access controls, and bounded exposure; enforce tenant/resource authorization at the application layer. Never place passwords, tokens, or customer data in `ObjectName`.

### 12.4. Do not silently change naming formats

If an older version registered unquoted `name=alpha1` and a newer version quotes `name="alpha1"`, **those can be two distinct `ObjectName`s**. Existing scripts and monitoring queries may stop matching.

When migrating:
1. Inventory existing naming conventions.
2. Record all query patterns currently in use.
3. Choose a new canonical schema and quoting policy.
4. Test queries against mixed old/new registrations.
5. Roll out migrations/aliases if needed with a rollback plan.
6. Update dashboard/alert filters.
7. Never silently change key names or quoting expecting `ObjectName` equality to stay identical.

## 13. JMX security and query performance

### 13.1. `queryNames` returns metadata, not permission guarantees

`MBeanServer.queryNames(pattern,null)` queries names in the server as permitted to the caller. Having `tenant=abc` or `name=abc*` in a pattern does not verify whether the querying user is authorized for tenant ABC. For management consoles/services:

- Secure remote JMX connections and credentials.
- Never open a remote connector to the Internet without authentication/TLS.
- Enforce proper access controls on attributes and operations.
- Do not let non-global admins run `*:*` queries arbitrarily.
- Keep secrets/PII out of `ObjectName`s and metric names.
- Log/monitor overly broad or frequent queries; avoid enumerating thousands of MBeans per request.
- In multi-tenant setups, enforce permissions in the service layer independently of name matching.

### 13.2. `queryNames` is not an indexed query engine

JMX `ObjectName` patterns are a **discovery** mechanism based on naming schemes, not a replacement for databases, search engines, or authorization engines. At large registration counts:

- Narrow by domain/namespace first.
- Specify exact properties or tight patterns instead of `*:*`.
- Limit query frequency, result counts, and execution time per service capacity.
- Cache discovered names carefully, as registrations can appear and disappear.
- Never treat a single query snapshot as the complete system state while MBeans register/unregister concurrently.

### 13.3. A local `MBeanServer` does not open a JMX TCP port

The demo calls `MBeanServerFactory.createMBeanServer()`, registers MXBeans **in the same JVM**, and releases the server on completion. It creates no JMX remote connector. Remote monitoring requires separate explicit configuration with trust, authentication, and access policies. Never conclude “every MXBean is automatically exposed over the network” merely because it has an `ObjectName`.

## 14. Pre-registration and pre-query checklist

- [ ] Does the domain follow a uniform naming convention (preferably reverse-DNS)?
- [ ] Are all keys non-empty and free of forbidden characters?
- [ ] Are there zero duplicate property keys?
- [ ] Are raw dynamic values passed through `ObjectName.quote`?
- [ ] Is `ObjectName.isPattern()` false prior to `registerMBean`?
- [ ] Are names containing literal `*`/`?` protected from being parsed as wildcards?
- [ ] Are strings with commas, equals signs, or newlines quoted properly?
- [ ] Are `MalformedObjectNameException` and `RuntimeOperationsException` handled cleanly?
- [ ] Is `name=*` clearly distinguished from `,*`?
- [ ] If registering extra keys like `region`/`tenant`, do queries list them or include `,*`?
- [ ] Do queries use `*` and `?` per JMX semantics (not regex)?
- [ ] Do quoted/unquoted queries match the registry's naming convention?
- [ ] Was `name="alpha*"` verified to still be a pattern when `*` is unescaped?
- [ ] Is `isPropertyValuePattern("name")` checked when debugging?
- [ ] Is `queryNames` used instead of `isRegistered(pattern)`?
- [ ] Does code avoid relying on `Set<ObjectName>` iteration order?
- [ ] Are `ObjectName.equals`/`getCanonicalName` used instead of comparing raw strings?
- [ ] Is there an `unregisterMBean` lifecycle hook when instances shut down?
- [ ] Are query scope, remote JMX permissions, and result counts bounded?
- [ ] Are user-supplied wildcards prevented from turning into unintended wildcard queries?
- [ ] Are passwords, tokens, PII, and tenant secrets kept out of names?
- [ ] Are both quoted and unquoted names tested realistically?
- [ ] Is the performance impact of wildcard monitoring queries measured and bounded?

## 15. Practice exercises

**A — Empty wildcard.** Register `name=alpha`, `alpha1`, and `alpha2`, then query `name=alpha*,*`. Explain why `alpha` also matches.

**B — Single character.** Change `name=alpha*` to `name=alpha?` and observe the match count. Compare `alpha`, `alpha2`, and `alpha-long`.

**C — Quotes do not disable wildcards.** Create `new ObjectName("d:name=\"foo*\"")` and call `isPropertyValuePattern("name")`. Why is it still true?

**D — Escaping literals.** Use `ObjectName.quote("foo*bar")` and `ObjectName.quote("foo?bar")`; confirm `isPattern() == false` on the full `ObjectName`.

**E — List wildcard.** Given `d:type=Cache,name=a,region=eu`, compare `queryNames` with `d:type=Cache,name=a*` vs. `d:type=Cache,name=a*,*`.

**F — Quotes and representation.** Create one name with raw `name=alpha1` and another with `ObjectName.quote("alpha1")`. Prove their representations differ and design matching queries.

**G — Commas in data.** With `name=sales,west=1`, count the keys before and after quoting; why can't you rely solely on the constructor not throwing an exception?

**H — Key wildcards.** Try `d:na*=foo` and inspect the exception; distinguish invalid key wildcards from valid value wildcards.

**I — Canonical form.** Permute the three keys `name`, `region`, `type` and compare equality and `getCanonicalName()`.

**J — Apply.** Test `ObjectName.apply` with an exact `ObjectName` and with another pattern `ObjectName`, analyzing why a pattern target returns false.

**K — MXBean attribute.** Add getter `getMissCount()` and verify `MBeanServer.getAttribute`/`JMX.newMXBeanProxy` on an exact name.

**L — Safe querying.** Design an admin REST endpoint accepting `namePrefix` from a user. Separate raw literal prefixes, application-allowed patterns, AuthZ, and max-results without passing raw user strings straight into `new ObjectName`.

**M — Case sensitivity.** Query `name=ALPHA*,*` when the registry only contains `alpha...`; what is the result?

**N — Domain patterns.** Add a second domain `com.example.other` and compare `com.example.*:type=Cache,*` with an exact domain query.

**O — Migration.** Design a migration plan from unquoted names to consistently quoted names without losing monitoring dashboard/alert data.

## 16. Self-check questions

**1. Can an `ObjectName` represent both concrete names and patterns?** — Yes. Distinguish them with `isPattern()`.

**2. What are the two property-value wildcard characters?** — `*` for 0 or more characters, `?` for exactly one character.

**3. Does `name="foo*"` turn `*` into a literal automatically?** — No, unescaped wildcards remain patterns.

**4. What is the right way to preserve raw value `foo*bar`?** — `ObjectName.quote("foo*bar")`.

**5. Can unquoted `name=foo\*bar` be used to escape?** — Do not rely on it. Wildcard escaping rules apply inside quoted values; use `quote`.

**6. How do `name=*` and `,*` differ?** — The first wildcards the value of key `name`; the second permits additional key properties.

**7. Why might `name=alpha*` return empty even when `name=alpha1,region=eu` exists?** — Because the query lacks `region` and lacks the property-list wildcard `,*`, so the key set does not match.

**8. Does `name=alpha?` match `alpha`?** — No; `?` requires exactly one character.

**9. Do quoted and unquoted patterns always match identically?** — No. `ObjectName`'s quotes/backslashes representation affects matching.

**10. Can `MBeanServer.registerMBean` register a wildcard name?** — No. It requires an exact `ObjectName`, not a pattern.

**11. What type does `MBeanServer.queryNames` return?** — `Set<ObjectName>`; iteration order is not guaranteed.

**12. Can `isRegistered(pattern)` find multiple MBeans?** — No; use `queryNames`.

**13. Are wildcards allowed in key names?** — No, `*` and `?` are forbidden in key names.

**14. What else does `ObjectName.quote` protect besides `*` and `?`?** — Quotes, backslashes, newlines, commas, and equals signs so raw values cannot corrupt name structure.

**15. Does `getKeyProperty` return the unescaped raw string?** — For quoted values, the representation includes quotes/backslashes; use `ObjectName.unquote` when appropriate.

**16. What is `getCanonicalName()` used for?** — Representing key properties in a fixed sorted order for clean comparison, logging, and debugging.

**17. Is a wildcard query a tenant permission check?** — No, JMX authorization must be enforced separately.

**18. Must remote JMX be enabled to run the demo?** — No, the demo uses a local `MBeanServer`.

**19. Does the Java test use external libraries?** — No, only the standard `java.management` module.

**20. How many conditions did the demo verify?** — **28/28 PASS**, compiled with `javac --release 17` and run with Java in the workspace.

## 17. Current authoritative references

- [ObjectName — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/ObjectName.html): domain/key/value syntax, `*`/`?` wildcards, quoted escapes, `isPropertyValuePattern`, `isPropertyListPattern`, `apply`, `quote`, and `unquote`.
- [MBeanServer — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/MBeanServer.html): `registerMBean`, `queryNames`, `isRegistered`, `getAttribute`, `unregisterMBean`.
- [MBeanServerFactory — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/MBeanServerFactory.html): creating and releasing local `MBeanServer`s.
- [StandardMBean — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/StandardMBean.html): `StandardMBean(implementation, interface, true)` overload for MXBeans.
- [JMX — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/JMX.html): `newMXBeanProxy` and JMX utilities.
- [MXBean — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/MXBean.html): MXBean interfaces and typing.
- [ObjectName — Java SE 17 API](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/javax/management/ObjectName.html): API matching the program's `--release 17` target.
- [Oracle — JMX Best Practices](https://www.oracle.com/java/technologies/javase/management-extensions-best-practices.html): conventions, case sensitivity, quoting, and key ordering.
- [Oracle — Java Management Extensions Guide](https://docs.oracle.com/en/java/javase/26/management/java-management-extensions-jmx.html): JMX administration reference on modern Java where applicable to the deployment.

**Remember:** `ObjectName` is not merely an identifier string—it can also express **patterns**. Inside **key values**, `*`/`?` act as wildcards, and double quotes alone do not make them literal. Use **`ObjectName.quote(raw)` to build registration names from real data**, assert `!isPattern()`, distinguish **value** wildcards from **property-list** wildcards `,*`, and call `queryNames` with intentionally constructed patterns. For MXBeans, manage registration lifecycles and JMX access control independently of wildcard matching.