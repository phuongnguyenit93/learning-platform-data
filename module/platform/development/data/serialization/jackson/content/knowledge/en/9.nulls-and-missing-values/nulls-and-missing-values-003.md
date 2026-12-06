# Designing Default Values in Constructors or Properties

When Jackson deserializes JSON into a Java object, not every field is present in the JSON. Some requests send only a few properties, while other properties need to keep default values so the application works properly.

For example, a search API might default to the first page, 20 results per page, and sorting by creation time. When the client only sends `keyword`, the application still needs valid `page`, `pageSize`, and `sort` values.

In Java, default values can be set at a **field initializer** or in a **constructor**. When Jackson creates an object by invoking a no-arg constructor and then assigning the properties present in the JSON, initial values will be retained if the corresponding properties are missing. However, a property appearing with JSON `null` is a different situation: by default, Jackson may assign `null` to a reference property and overwrite the initial value.

Therefore, when designing default values, you must clearly distinguish three states: a missing property, a property with a `null` value, and a property with a concrete value.

## 1. Default Values in Java

Java allows initializing values directly at the field declaration:

```java
public class SearchOptions {
    private int page = 0;
    private int pageSize = 20;
    private String sort = "createdAt";
}
```

Field initializers execute when the object is created. If you want to perform multi-step initialization logic or have default values that depend on each other, you can place that logic in the constructor:

```java
public class SearchOptions {
    private int page;
    private int pageSize;
    private String sort;

    public SearchOptions() {
        this.page = 0;
        this.pageSize = 20;
        this.sort = "createdAt";
    }
}
```

With a no-arg constructor, both approaches above produce an object with initial values. Field initializers are usually concise for simple values; constructors are suitable when you need to express initialization rules or enforce certain object invariants.

## 2. How Does Jackson Handle Missing Properties?

For a JavaBean with a no-arg constructor, the general deserialization flow is:

1. Jackson creates an instance using the constructor.
2. Jackson reads the properties present in the JSON.
3. For each recognized property, Jackson converts the value to the Java type and assigns it via a field, setter, or appropriate accessor mechanism.
4. Properties not present in the JSON are normally not reassigned.

Example:

```java
import java.util.ArrayList;
import java.util.List;

public class SearchOptions {
    private int page = 0;
    private int pageSize = 20;
    private String sort = "createdAt";
    private List<String> tags = new ArrayList<>();

    public int getPage() {
        return page;
    }

    public void setPage(int page) {
        this.page = page;
    }

    public int getPageSize() {
        return pageSize;
    }

    public void setPageSize(int pageSize) {
        this.pageSize = pageSize;
    }

    public String getSort() {
        return sort;
    }

    public void setSort(String sort) {
        this.sort = sort;
    }

    public List<String> getTags() {
        return tags;
    }

    public void setTags(List<String> tags) {
        this.tags = tags;
    }
}
```

When reading the JSON:

```json
{
  "page": 2
}
```

Jackson creates `SearchOptions`, then assigns `page = 2`. The `pageSize`, `sort`, and `tags` properties do not appear and are not reassigned. The result still has:

```text
page     = 2
pageSize = 20
sort     = "createdAt"
tags     = []
```

This is the simplest and usually most suitable way to design defaults for DTOs that can be instantiated with a no-arg constructor.

## 3. Missing Properties Differ from Properties with JSON Null

Compare the following two JSON documents:

```json
{}
```

and:

```json
{
  "sort": null
}
```

The first JSON does not contain the `sort` property. If Jackson creates the bean from the no-arg constructor and no other step assigns that property, the initializer value `"createdAt"` is preserved.

The second JSON has the `sort` property with the value `null`. This is an explicit input value. For a reference property like `String`, the default policy normally assigns `null` to the property, causing the default value `"createdAt"` to be overwritten.

The difference can be seen in this table:

| Input JSON | Typical behavior for bean with field initializer `sort = "createdAt"` | Result |
| --- | --- | --- |
| Missing `sort` | No assignment operation for the property | `"createdAt"` |
| `"sort": null` | Assigns `null` to the reference property | `null` |
| `"sort": "name"` | Assigns the sent value | `"name"` |

This is an important distinction when designing APIs. Clients may interpret "omitting the field" as using the default, while "sending `null`" actively clears the value. If the application wants both situations to keep the default, explicit null-handling configuration is required.

## 4. Using @JsonSetter(nulls = Nulls.SKIP) to Keep Defaults When Receiving Null

Jackson provides `Nulls.SKIP` to skip assignment when the input value is JSON `null`. When the setter is not invoked, the existing value from the field initializer or constructor is preserved.

Example:

```java
import com.fasterxml.jackson.annotation.JsonSetter;
import com.fasterxml.jackson.annotation.Nulls;

import java.util.ArrayList;
import java.util.List;

public class SearchOptions {
    private int pageSize = 20;
    private String sort = "createdAt";
    private List<String> tags = new ArrayList<>();

    public int getPageSize() {
        return pageSize;
    }

    @JsonSetter(nulls = Nulls.SKIP)
    public void setPageSize(int pageSize) {
        this.pageSize = pageSize;
    }

    public String getSort() {
        return sort;
    }

    @JsonSetter(nulls = Nulls.SKIP)
    public void setSort(String sort) {
        this.sort = sort;
    }

    public List<String> getTags() {
        return tags;
    }

    @JsonSetter(nulls = Nulls.SKIP)
    public void setTags(List<String> tags) {
        this.tags = tags;
    }
}
```

When deserializing `{"sort": null}`, Jackson skips assigning `sort`; the initialized value `"createdAt"` remains intact. When deserializing `{"sort": "name"}`, the setter is called with `"name"` and the property receives the new value.

`Nulls.SKIP` can be applied per property. Thus, you can keep a default for `sort` while still allowing another property to accept `null` according to the contract.

### 4.1. Common null policies

`@JsonSetter` has the `nulls` option with values in `Nulls`:

| Policy | Meaning when property has JSON null |
| --- | --- |
| `Nulls.SET` | Assigns `null` following normal behavior for the target type. |
| `Nulls.SKIP` | Skips assignment; the object's current value is preserved. |
| `Nulls.FAIL` | Reports an error when encountering `null`. |
| `Nulls.AS_EMPTY` | Asks the deserializer to provide an appropriate empty value for the target type. |
| `Nulls.DEFAULT` | Uses the configured default null policy. |

For example, with collections, `AS_EMPTY` can turn JSON `null` into an empty collection based on the empty value supported by the deserializer:

```java
@JsonSetter(nulls = Nulls.AS_EMPTY)
public void setTags(List<String> tags) {
    this.tags = tags;
}
```

Distinguish `nulls` from `contentNulls`. `nulls` applies to the property itself, for example when all of `tags` is `null`. `contentNulls` applies to `null` elements inside a collection or map, for example when `tags` has the form `["java", null]`.

## 5. Default Values for Primitive Types

Primitive types such as `int`, `long`, and `boolean` cannot hold `null`. When JSON sends `null` for a primitive, Jackson has specific behavior; by default, if `FAIL_ON_NULL_FOR_PRIMITIVES` is not enabled, `null` may be converted to the primitive default value such as `0` or `false`.

That can overwrite the initializer value. Example:

```java
public class PagingRequest {
    private int pageSize = 20;

    public int getPageSize() {
        return pageSize;
    }

    public void setPageSize(int pageSize) {
        this.pageSize = pageSize;
    }
}
```

With `{}`, `pageSize` keeps the value `20`. However, with `{"pageSize": null}`, if `null` is converted to the primitive default and the setter is called, the value can become `0`.

If you want to keep the default on `null`, you can apply `@JsonSetter(nulls = Nulls.SKIP)` to the property. If you want to reject `null` so the client must send a valid value or omit the property altogether, you can enable `DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES`.

Another option is to use a wrapper `Integer` or `Boolean` when the application needs to clearly distinguish "no value" from `0` or `false`. After deserialization, the validation or business layer decides how to interpret `null`.

## 6. Default Values in Constructors

Field initializers are suitable for simple values. Constructors are suitable when default values require logic or need to set multiple fields together:

```java
public class ReportOptions {
    private String format;
    private boolean includeHeader;

    public ReportOptions() {
        this.format = "CSV";
        this.includeHeader = true;
    }

    public String getFormat() {
        return format;
    }

    public void setFormat(String format) {
        this.format = format;
    }

    public boolean isIncludeHeader() {
        return includeHeader;
    }

    public void setIncludeHeader(boolean includeHeader) {
        this.includeHeader = includeHeader;
    }
}
```

With JSON `{}`, the object retains `format = "CSV"` and `includeHeader = true` because the corresponding setters are not called. If JSON sends `{"format": "JSON"}`, the supplied value replaces the default.

Avoid placing initialization logic that depends on databases, networks, or environment state inside a DTO constructor solely for deserialization. Constructors should initialize simple internal state; business logic requiring external data should be performed in a separate service or factory.

## 7. Constructor-Based Deserialization and Records

With immutable objects or Java records, Jackson typically creates the object through a constructor instead of instantiating an empty bean and calling setters. In that case, constructor defaults do not participate in the same way as a JavaBean with a no-arg constructor.

For example, a record can normalize `null` inside a compact constructor:

```java
public record ReportOptions(String format, boolean includeHeader) {
    public ReportOptions {
        if (format == null) {
            format = "CSV";
        }
    }
}
```

The constructor above sets `format` to `"CSV"` if the received parameter is `null`. This can apply to both a missing property and an explicit JSON `null` if both are passed as a `null` parameter.

The point to note is that this compact constructor cannot distinguish two meanings:

- The client did not send `format`, so the application wants to use the default.
- The client sent `"format": null`, possibly intending to clear the value or trigger an error.

If you need to distinguish the two cases in an immutable model, you must design an additional mechanism to represent property presence, such as a builder that tracks assigned state, a custom deserializer, or processing the JSON tree before creating the object. Do not assume that the constructor always knows whether a `null` parameter came from a missing property or an explicit `null`.

With a creator constructor, you can use `@JsonProperty(required = true)` for required parameters. The `required` attribute primarily applies to creator properties; it is not a mechanism for setting defaults. In addition, features such as `FAIL_ON_MISSING_CREATOR_PROPERTIES` and `FAIL_ON_NULL_CREATOR_PROPERTIES` can change how the mapper handles missing or `null` creator parameters.

## 8. Does @JsonProperty(defaultValue) Automatically Apply a Default?

`@JsonProperty` has a `defaultValue` attribute, but its purpose must be understood correctly:

```java
@JsonProperty(value = "format", defaultValue = "CSV")
private String format;
```

In core Jackson Databind, `defaultValue` is primarily metadata for other tools or integrations to use, such as schema descriptions or documentation. Do not rely on this annotation expecting `ObjectMapper` to automatically assign `"CSV"` when JSON lacks the property.

To make defaults actually take effect, initialize fields/constructors, use a builder with explicit defaults, or write a custom deserializer if rules are complex. If explicit `null` needs separate handling, combine it with an appropriate null policy such as `Nulls.SKIP`, `Nulls.FAIL`, or corresponding object creation logic.

## 9. Default Design Decision Table

| Requirement | Commonly suitable implementation |
| --- | --- |
| Property absent from JSON uses default value | Field initializer or no-arg constructor |
| Property with JSON `null` also keeps initialized value | `@JsonSetter(nulls = Nulls.SKIP)` |
| Property with JSON `null` uses empty value | `@JsonSetter(nulls = Nulls.AS_EMPTY)` if the type has a suitable empty value |
| Property with JSON `null` must be rejected | `@JsonSetter(nulls = Nulls.FAIL)` or appropriate feature for primitives/creators |
| Every property must be sent in a constructor-based DTO | Creator property `required = true` or `FAIL_ON_MISSING_CREATOR_PROPERTIES` |
| Default depends on multiple parameters or business logic | Factory/service or builder with explicit rules |
| Need to distinguish missing from explicit `null` in an immutable DTO | Custom deserializer, presence-tracking builder, or tree processing before object creation |

## 10. Takeaways

Default values in a DTO are part of the data contract, not just a Java convenience. When using Jackson with a bean that has a no-arg constructor, field initializers or constructors usually supply defaults for missing properties. A property present with JSON `null` can overwrite the default; choose a null policy explicitly instead of assuming missing and `null` are the same.

- Field initializers are suitable for simple defaults.
- Constructors are suitable for internal initialization logic and object invariants.
- `Nulls.SKIP` keeps the existing value when JSON sends `null`.
- Primitives cannot hold `null`; pay attention to the behavior converting `null` to `0`/`false` or enable rejection mode.
- Creator constructors/records handle defaults via parameters; `null` alone does not indicate whether a property was missing or sent as explicit `null`.
- `@JsonProperty(defaultValue = ...)` does not automatically apply defaults in core Jackson Databind.

When designing a request DTO, specify separate behaviors for missing properties, `null` properties, and valued properties. Clearly defining these three cases makes the API predictable, avoids accidentally wiping out defaults, and reduces errors caused by clients sending incomplete payloads.
