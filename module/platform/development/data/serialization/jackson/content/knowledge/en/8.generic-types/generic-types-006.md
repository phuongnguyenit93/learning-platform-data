# Mapping Parameterized Response Types Such as Paginated Results

In Java APIs, returned data is often wrapped inside generic structures. One endpoint might return `ApiResponse<StudentDto>`, while another returns `ApiResponse<OrderDto>`. For paginated APIs, types are even nested, such as `ApiResponse<PageResponse<StudentDto>>`, where `PageResponse<T>` holds a list of elements of type `T` along with page information.

Java supports generics to describe these structures at compile time. However, when running the program, Java uses type erasure: most type parameter information is no longer retained as an ordinary `Class`. Therefore, if you pass only `PageResponse.class` to Jackson, the library knows the outer class type, but does not know whether elements in `content` should be `StudentDto`, `OrderDto`, or another type.

To map parameterized response types accurately, Jackson provides two key mechanisms:

- `TypeReference<T>`: preserves generic type information via an anonymous subclass.
- `JavaType` and `TypeFactory`: builds type descriptions at runtime, suitable when element types are determined dynamically.

## 1. Understanding Parameterized Response Structures

Suppose an API returns a paginated list of students. The JSON might look like:

```json
{
  "success": true,
  "message": "OK",
  "data": {
    "content": [
      {
        "id": 23,
        "name": "Lan"
      },
      {
        "id": 24,
        "name": "Minh"
      }
    ],
    "pageNumber": 0,
    "pageSize": 2,
    "totalElements": 51,
    "totalPages": 26
  }
}
```

Here there are two nested generic layers:

```text
ApiResponse<PageResponse<StudentDto>>
    |
    +-- success: boolean
    +-- message: String
    +-- data: PageResponse<StudentDto>
              |
              +-- content: List<StudentDto>
              +-- pageNumber: int
              +-- pageSize: int
              +-- totalElements: long
              +-- totalPages: int
```

`ApiResponse<T>` is a shared envelope for many kinds of data. `PageResponse<T>` is a page structure that can contain `StudentDto`, `OrderDto`, `ProductDto`, or other types. Neither class needs to know the concrete type of `T` in advance.

Java model example:

```java
public class ApiResponse<T> {
    private boolean success;
    private String message;
    private T data;

    public ApiResponse() {
    }

    public boolean isSuccess() {
        return success;
    }

    public void setSuccess(boolean success) {
        this.success = success;
    }

    public String getMessage() {
        return message;
    }

    public void setMessage(String message) {
        this.message = message;
    }

    public T getData() {
        return data;
    }

    public void setData(T data) {
        this.data = data;
    }
}
```

The page representation class:

```java
import java.util.ArrayList;
import java.util.List;

public class PageResponse<T> {
    private List<T> content = new ArrayList<>();
    private int pageNumber;
    private int pageSize;
    private long totalElements;
    private int totalPages;

    public PageResponse() {
    }

    public List<T> getContent() {
        return content;
    }

    public void setContent(List<T> content) {
        this.content = content;
    }

    public int getPageNumber() {
        return pageNumber;
    }

    public void setPageNumber(int pageNumber) {
        this.pageNumber = pageNumber;
    }

    public int getPageSize() {
        return pageSize;
    }

    public void setPageSize(int pageSize) {
        this.pageSize = pageSize;
    }

    public long getTotalElements() {
        return totalElements;
    }

    public void setTotalElements(long totalElements) {
        this.totalElements = totalElements;
    }

    public int getTotalPages() {
        return totalPages;
    }

    public void setTotalPages(int totalPages) {
        this.totalPages = totalPages;
    }
}
```

The element type can be a regular DTO:

```java
public class StudentDto {
    private long id;
    private String name;

    public StudentDto() {
    }

    public long getId() {
        return id;
    }

    public void setId(long id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }
}
```

When declared in business code, the full type can be written as:

```java
ApiResponse<PageResponse<StudentDto>> response;
```

This declaration helps the compiler type-check when the program uses `response`. However, for Jackson to instantiate the right nested types from JSON, generic information must be supplied at read time.

## 2. Why Is PageResponse.class Not Enough?

Java generics are primarily implemented using type erasure. For example:

```java
PageResponse<StudentDto> studentPage;
PageResponse<OrderDto> orderPage;
```

At runtime, both have the runtime class `PageResponse.class`. The parameters `StudentDto` and `OrderDto` are not represented by two distinct `Class` objects.

If reading JSON as follows:

```java
PageResponse page = mapper.readValue(json, PageResponse.class);
```

Jackson only receives the raw type. It knows the `content` field is a list, but does not know that list elements must be mapped to `StudentDto`. For JSON objects, elements may be created as `LinkedHashMap`; numbers and strings remain their corresponding basic Java types.

Example of a common mistake:

```java
PageResponse page = mapper.readValue(json, PageResponse.class);

Object first = page.getContent().get(0);
System.out.println(first.getClass());
```

The result may be `LinkedHashMap`, not `StudentDto`. If the code casts directly:

```java
StudentDto student = (StudentDto) page.getContent().get(0);
```

the application may hit a `ClassCastException`.

The problem is that generic type information was lost when passing only `PageResponse.class`. A complete type description such as `PageResponse<StudentDto>` must be passed to Jackson.

## 3. Using TypeReference for Known Generic Types

`TypeReference<T>` is convenient when the target type is known right at the call site. Jackson uses generic information in the anonymous subclass to obtain the generic type.

Reading a page of students:

```java
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper mapper = new ObjectMapper();

TypeReference<PageResponse<StudentDto>> pageType =
    new TypeReference<PageResponse<StudentDto>>() {};

PageResponse<StudentDto> page = mapper.readValue(json, pageType);

StudentDto firstStudent = page.getContent().get(0);
System.out.println(firstStudent.getName());
```

The key point is that `TypeReference` must be created with the full concrete type. The expression:

```java
new TypeReference<PageResponse<StudentDto>>() {}
```

retains the `StudentDto` information in the generic type declared by the anonymous subclass.

### 3.1. Reading an Envelope Containing Paginated Results

If the JSON also has the `ApiResponse<T>` layer, both generic levels must be described:

```java
TypeReference<ApiResponse<PageResponse<StudentDto>>> responseType =
    new TypeReference<ApiResponse<PageResponse<StudentDto>>>() {};

ApiResponse<PageResponse<StudentDto>> response =
    mapper.readValue(json, responseType);

PageResponse<StudentDto> page = response.getData();
StudentDto firstStudent = page.getContent().get(0);
```

Jackson knows `data` is `PageResponse<StudentDto>`, and then knows `content` is `List<StudentDto>`. Each element in the list is mapped to the corresponding DTO.

`TypeReference` is especially useful for nested structures such as:

```java
new TypeReference<ApiResponse<List<StudentDto>>>() {};
new TypeReference<Map<String, StudentDto>>() {};
new TypeReference<Map<String, List<OrderDto>>>() {};
new TypeReference<PageResponse<Map<String, Object>>>() {};
```

There is no need to create a separate wrapper class just to hold a generic parameter if the target type can already be described with `TypeReference`.

## 4. Using JavaType and TypeFactory When Types Are Determined at Runtime

`TypeReference` fits when the code knows the concrete type at writing time. Sometimes, however, the element type is chosen by configuration or by endpoint kind at runtime. In that case, Jackson provides `JavaType` and `TypeFactory`.

`JavaType` is a type description Jackson understands, including the raw class and generic arguments. `TypeFactory` builds this description from `Class`, `JavaType`, or other component types.

Example constructing `PageResponse<StudentDto>`:

```java
import com.fasterxml.jackson.databind.JavaType;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.type.TypeFactory;

ObjectMapper mapper = new ObjectMapper();
TypeFactory typeFactory = mapper.getTypeFactory();

JavaType pageType = typeFactory.constructParametricType(
    PageResponse.class,
    StudentDto.class
);

PageResponse<StudentDto> page = mapper.readValue(json, pageType);
```

`constructParametricType` takes the generic class and the types of its parameters. For `PageResponse<T>`, there is one parameter, so `StudentDto.class` is passed.

### 4.1. Building Nested Generic Types

For `ApiResponse<PageResponse<StudentDto>>`, build the innermost type first, then use it as the parameter for the outer class:

```java
TypeFactory typeFactory = mapper.getTypeFactory();

JavaType pageType = typeFactory.constructParametricType(
    PageResponse.class,
    StudentDto.class
);

JavaType responseType = typeFactory.constructParametricType(
    ApiResponse.class,
    pageType
);

ApiResponse<PageResponse<StudentDto>> response =
    mapper.readValue(json, responseType);
```

You can visualize the type creation process:

```text
StudentDto.class
      |
      v
PageResponse<StudentDto>
      |
      v
ApiResponse<PageResponse<StudentDto>>
```

Building from the inside out ensures each generic layer receives the right parameter type.

### 4.2. Using JavaType for Collections

Jackson also has convenience methods for creating collection types:

```java
JavaType studentListType = typeFactory.constructCollectionType(
    List.class,
    StudentDto.class
);

List<StudentDto> students = mapper.readValue(json, studentListType);
```

For maps:

```java
JavaType studentMapType = typeFactory.constructMapType(
    Map.class,
    String.class,
    StudentDto.class
);

Map<String, StudentDto> studentsByCode =
    mapper.readValue(json, studentMapType);
```

For nested structures, you can pass a created `JavaType` as a parameter to another type:

```java
JavaType studentMapType = typeFactory.constructMapType(
    Map.class,
    String.class,
    StudentDto.class
);

JavaType listOfMapsType = typeFactory.constructCollectionType(
    List.class,
    studentMapType
);

List<Map<String, StudentDto>> result =
    mapper.readValue(json, listOfMapsType);
```

Types like `Map<String, List<StudentDto>>` or `ApiResponse<List<OrderDto>>` can also be constructed by composing `JavaType` instances layer by layer.

## 5. Choosing TypeReference or JavaType?

Both mechanisms provide generic type information to Jackson, but suit different code organization styles.

| Criterion | `TypeReference<T>` | `JavaType` / `TypeFactory` |
|---|---|---|
| Target type known at call site | Very convenient | Usable, though more verbose |
| Element type determined at runtime | Not convenient if only `Class<T>` is available | Suitable |
| Nested generic types | Easy to read in Java syntax | Built clearly layer by layer |
| API accepting dynamic type parameters | Needs a concrete `TypeReference` passed | Can pass `JavaType` directly |
| Reusing constructed types | Can hold the reference object | Can hold and reuse `JavaType` |

If the code clearly knows `ApiResponse<PageResponse<StudentDto>>`, `TypeReference` is usually easiest to read. If a registry selects `StudentDto`, `OrderDto`, or `ProductDto` from runtime configuration, `JavaType` helps construct the target type without creating an anonymous subclass for every case.

## 6. Type Erasure in Generic Methods

A subtle bug often appears when writing a generic helper. For example:

```java
public <T> PageResponse<T> readPage(
        String json,
        ObjectMapper mapper) throws JsonProcessingException {

    return mapper.readValue(
        json,
        new TypeReference<PageResponse<T>>() {}
    );
}
```

The code looks reasonable, but `T` here is a method type parameter and has been erased at runtime. The anonymous subclass cannot know on its own whether the actual `T` is `StudentDto` or `OrderDto`. The result may remain an unresolved type or Jackson may map elements into generic map structures, depending on the situation.

A generic helper must receive type information from the caller. You can pass `Class<T>` if the element is a non-generic type:

```java
public static <T> PageResponse<T> readPage(
        String json,
        Class<T> itemClass,
        ObjectMapper mapper) throws JsonProcessingException {

    JavaType pageType = mapper.getTypeFactory()
        .constructParametricType(PageResponse.class, itemClass);

    return mapper.readValue(json, pageType);
}
```

Usage:

```java
PageResponse<StudentDto> students =
    readPage(json, StudentDto.class, mapper);

PageResponse<OrderDto> orders =
    readPage(json, OrderDto.class, mapper);
```

If the element type is also generic, `Class<T>` is not enough. Accept `JavaType`:

```java
public static <T> PageResponse<T> readPage(
        String json,
        JavaType itemType,
        ObjectMapper mapper) throws JsonProcessingException {

    JavaType pageType = mapper.getTypeFactory()
        .constructParametricType(PageResponse.class, itemType);

    return mapper.readValue(json, pageType);
}
```

The caller can build the element type first:

```java
JavaType itemType = mapper.getTypeFactory().constructParametricType(
    KeyValueDto.class,
    String.class,
    Integer.class
);

PageResponse<KeyValueDto<String, Integer>> page =
    readPage(json, itemType, mapper);
```

Another option is to accept a `TypeReference<T>` created by the caller:

```java
public static <T> T decode(
        String json,
        TypeReference<T> targetType,
        ObjectMapper mapper) throws JsonProcessingException {
    return mapper.readValue(json, targetType);
}
```

Call the helper with the full type where the type is known:

```java
ApiResponse<PageResponse<StudentDto>> response = decode(
    json,
    new TypeReference<ApiResponse<PageResponse<StudentDto>>>() {},
    mapper
);
```

Key point: a generic helper cannot recover erased type argument information on its own. Callers must pass a type token or `JavaType` carrying complete information.

## 7. Using ObjectReader with Parameterized Response Types

When the same kind of response is read repeatedly, you can create an `ObjectReader` with the constructed `JavaType`:

```java
JavaType responseType = mapper.getTypeFactory()
    .constructParametricType(
        ApiResponse.class,
        mapper.getTypeFactory().constructParametricType(
            PageResponse.class,
            StudentDto.class
        )
    );

ObjectReader studentPageReader = mapper.readerFor(responseType);

ApiResponse<PageResponse<StudentDto>> response =
    studentPageReader.readValue(json);
```

The reader holds the target type and can be reused. This approach fits adapters dedicated to handling a partner contract or an endpoint with a stable structure.

If each request selects a different element type, create a reader from the corresponding `JavaType`. Do not mutate a shared mapper to accommodate individual requests.

## 8. Mapping Paginated Response Types

A page response typically contains two groups of data:

1. **Page content:** the list of elements of type `T`.
2. **Pagination metadata:** current page number, page size, total records, and total pages.

Example:

```java
public class PageResponse<T> {
    private List<T> content;
    private int pageNumber;
    private int pageSize;
    private long totalElements;
    private int totalPages;

    // Constructor, getters, and setters.
}
```

When JSON has `content` as an array of objects, Jackson needs to know `T` to create each element with the right type. Metadata consists of concrete types (`int`, `long`), so there are no generic issues.

### 8.1. Distinguishing Empty Pages and the Last Page

A valid page may have no elements:

```json
{
  "content": [],
  "pageNumber": 5,
  "pageSize": 20,
  "totalElements": 100,
  "totalPages": 5
}
```

When mapped, `content` is still `List<StudentDto>`, just empty. You should not infer the element type from the first element because an empty page has no element to infer from. It is `JavaType` or `TypeReference` that provides the type information, even when the array is empty.

The pagination contract should clearly define:

- Whether `pageNumber` starts from 0 or 1.
- Whether `pageSize` is the maximum number of elements or the actual number of elements.
- Whether `totalElements` is the total matching records for the filter or total records across the system.
- How `totalPages` is calculated when there are no elements or page size is 0.
- Whether sorting, filtering, next/previous links, or cursors are returned.

Jackson only maps values into fields. It does not automatically verify that `totalPages` aligns with `totalElements` and `pageSize`, or that `content.size()` does not exceed the page limit. Those consistency rules belong to application validation.

### 8.2. No Need to Deserialize Spring Data Page Directly

In Spring Data, `Page<T>` is an interface carrying behavior and pagination metadata. It is not merely a JSON DTO with a straightforward constructor. Trying to directly deserialize an interface or an internal implementation like `PageImpl` can depend on constructor details, versions, or supporting modules.

For public APIs, it is generally better to create a dedicated `PageResponse<T>` with stable fields. When returning data, convert from Spring Data's `Page<T>` to the response DTO; when receiving, use the corresponding page DTO if the protocol genuinely requires it. This avoids coupling the JSON contract to internal structures of the persistence framework.

## 9. Multi-Level Nested Generic Types

Real-world APIs often wrap data across multiple layers:

```java
ApiResponse<PageResponse<StudentDto>>
ApiResponse<List<OrderDto>>
ApiResponse<Map<String, List<ProductDto>>>
PageResponse<Map<String, Object>>
```

With `TypeReference`, you can describe it directly:

```java
TypeReference<ApiResponse<Map<String, List<ProductDto>>>> type =
    new TypeReference<ApiResponse<Map<String, List<ProductDto>>>>() {};

ApiResponse<Map<String, List<ProductDto>>> response =
    mapper.readValue(json, type);
```

With `JavaType`, build from the inside out:

```java
TypeFactory types = mapper.getTypeFactory();

JavaType productListType = types.constructCollectionType(
    List.class,
    ProductDto.class
);

JavaType productMapType = types.constructMapType(
    Map.class,
    String.class,
    productListType
);

JavaType responseType = types.constructParametricType(
    ApiResponse.class,
    productMapType
);

ApiResponse<Map<String, List<ProductDto>>> response =
    mapper.readValue(json, responseType);
```

Building types layer by layer helps avoid mixing up generic parameter order and makes complex structures easier to verify.

## 10. Serializing Generic Types

When serializing an object already constructed with concrete data, Jackson can usually recognize the runtime type of elements inside collections. For example, `PageResponse<StudentDto>` has `content` holding `StudentDto` instances, so the mapper can write their properties.

```java
PageResponse<StudentDto> page = new PageResponse<>();
page.setContent(List.of(student1, student2));

String json = mapper.writeValueAsString(page);
```

However, generic types still matter in some cases: empty collections provide no elements to infer types from; properties declared via a generic base class may need static type information; custom serializers or polymorphic type handling may depend on the target type. When you need to explicitly specify the output type, create a `JavaType` and a writer:

```java
JavaType pageType = mapper.getTypeFactory()
    .constructParametricType(PageResponse.class, StudentDto.class);

ObjectWriter pageWriter = mapper.writerFor(pageType);
String json = pageWriter.writeValueAsString(page);
```

In terms of JSON, the `T` parameter is not written as a special generic element. JSON only contains objects, arrays, and values. `JavaType` helps Jackson choose how to serialize according to the declared Java type; it does not automatically add class names or type metadata to JSON without corresponding polymorphic configuration.

## 11. Handling Complex Element Types

If the page element is not a simple DTO but another generic type, construct the full type.

Example `PageResponse<KeyValueDto<String, Integer>>`:

```java
public class KeyValueDto<K, V> {
    private K key;
    private V value;

    public KeyValueDto() {
    }

    public K getKey() {
        return key;
    }

    public void setKey(K key) {
        this.key = key;
    }

    public V getValue() {
        return value;
    }

    public void setValue(V value) {
        this.value = value;
    }
}
```

Construct the element type and use it as the page parameter:

```java
TypeFactory types = mapper.getTypeFactory();

JavaType keyValueType = types.constructParametricType(
    KeyValueDto.class,
    String.class,
    Integer.class
);

JavaType pageType = types.constructParametricType(
    PageResponse.class,
    keyValueType
);

PageResponse<KeyValueDto<String, Integer>> page =
    mapper.readValue(json, pageType);
```

If `T` is `List<Map<String, ProductDto>>`, you can construct a `JavaType` for the map, then the collection, then the page. Every generic layer must receive all of its type parameters.

## 12. Validating Types and Data After Mapping

Passing the right generic type helps Jackson instantiate the right object types, but does not automatically guarantee business-valid data.

For example, JSON might contain:

```json
{
  "content": [
    {"id": 23, "name": "Lan"}
  ],
  "pageNumber": -1,
  "pageSize": 0,
  "totalElements": -10,
  "totalPages": 999
}
```

Jackson can map these numeric values into the corresponding fields because they match `int` or `long`. However, the pagination metadata is invalid. The application should check:

- `pageNumber` is non-negative if the API uses 0-based numbering.
- `pageSize` is within allowed limits and greater than 0 per the contract.
- `totalElements` is non-negative.
- `totalPages` is consistent with total elements and page calculation rules.
- `content` is non-null if the contract requires the list to always be present.
- Actual element count does not exceed `pageSize` if that is an API limit.

You can use Bean Validation or a dedicated validation function. Do not put these rules inside a custom deserializer just because the data is read by Jackson; they are application contract rules and may need to apply to data coming from multiple sources.

## 13. Common Mistakes When Mapping Generic Response Types

### 13.1. Using a Raw Type

```java
PageResponse page = mapper.readValue(json, PageResponse.class);
```

Jackson lacks information about `T`, so object elements may become `LinkedHashMap`. Use `TypeReference<PageResponse<StudentDto>>` or `JavaType`.

### 13.2. Using `List.class` and Then Casting

```java
List<StudentDto> students = mapper.readValue(json, List.class);
```

The actual return type is only a generic list of objects. The generic type on the left-hand side does not propagate information backward to Jackson. Provide `TypeReference<List<StudentDto>>` or `constructCollectionType`.

### 13.3. Creating TypeReference<T> Inside a Generic Helper

```java
public <T> T decode(String json) throws IOException {
    return mapper.readValue(json, new TypeReference<T>() {});
}
```

`T` has been erased; the helper cannot know the concrete type on its own. Accept `TypeReference<T>`, `JavaType`, or `Class<T>` from the caller.

### 13.4. Passing Only Class<T> When T Is Also Generic

`Class<PageResponse>` cannot represent `PageResponse<StudentDto>`. `Class<T>` is sufficient only when the target type needs no generic parameters. For nested types, use `JavaType` or `TypeReference`.

### 13.5. Confusing Valid JSON with a Valid Page

Jackson can parse `pageSize: 0` or `pageNumber: -1`. Successful parsing only indicates the data can be mapped to Java types; the application must still check pagination constraints.

## 14. Example Generic Helper for Page Responses

If multiple adapters need to read pages with different element types, you can create a helper accepting `Class<T>`:

```java
public final class PageResponseReader {
    private final ObjectMapper mapper;

    public PageResponseReader(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    public <T> PageResponse<T> read(
            String json,
            Class<T> itemClass) throws JsonProcessingException {

        JavaType pageType = mapper.getTypeFactory()
            .constructParametricType(PageResponse.class, itemClass);

        return mapper.readValue(json, pageType);
    }
}
```

Usage:

```java
PageResponse<StudentDto> studentPage =
    pageReader.read(studentJson, StudentDto.class);

PageResponse<OrderDto> orderPage =
    pageReader.read(orderJson, OrderDto.class);
```

If the element type has generic parameters, provide `JavaType` instead of `Class<T>`:

```java
public <T> PageResponse<T> read(
        String json,
        JavaType itemType) throws JsonProcessingException {

    JavaType pageType = mapper.getTypeFactory()
        .constructParametricType(PageResponse.class, itemType);

    return mapper.readValue(json, pageType);
}
```

There is no need to write a generic helper if there is only one endpoint. Direct `TypeReference` at the call site can be more readable. Only introduce an abstraction when multiple flows genuinely share the same handling.

## 15. Choosing Between TypeReference, JavaType, and Concrete DTOs

| Scenario | Approach |
|---|---|
| One endpoint always returns `PageResponse<StudentDto>` | `TypeReference<PageResponse<StudentDto>>` |
| One endpoint always returns `ApiResponse<PageResponse<StudentDto>>` | `TypeReference<ApiResponse<PageResponse<StudentDto>>>` |
| Element type selected from runtime configuration | `TypeFactory` building `JavaType` |
| Generic helper receiving a non-generic element type | Accept `Class<T>` and build `JavaType` |
| Generic helper receiving a generic element type | Accept `JavaType` or `TypeReference<T>` from caller |
| Multiple endpoints with different structures and little sharing | Declare concrete types in each adapter |
| API needing a stable contract and clear page metadata | Use a dedicated `PageResponse<T>` DTO |

If the application uses Spring Data, you do not necessarily need to deserialize directly into `Page<T>` or internal framework implementations. `Page<T>` is an abstraction with behavior and metadata; it is not simply a DTO with a stable constructor. For public APIs, it is usually better to convert to an application-defined `PageResponse<T>` to avoid depending on the serialization structure of a specific Spring Data version.

## 16. Summary

For Jackson to map parameterized response types properly, full generic information must be provided at read time. `PageResponse.class` or `List.class` is not enough to indicate the element type due to Java type erasure. When the target type is already known, `TypeReference<T>` is concise and readable. When types are selected dynamically or multiple generic layers must be built, `JavaType` and `TypeFactory` let you compose types from the inside out.

For paginated responses, clearly describe `content` along with metadata such as `pageNumber`, `pageSize`, `totalElements`, and `totalPages`. Passing the right type lets Jackson instantiate the right DTOs, but the application still needs to validate the validity and consistency of metadata. When designing generic helpers, always accept a type token or `JavaType` from the caller instead of expecting the method to recover erased type arguments. That keeps JSON reading clearly typed, safe, and easy to maintain.
