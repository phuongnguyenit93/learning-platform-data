# Reading and Writing Nested Objects and Data Arrays

JSON often represents data in a hierarchical structure: an object can contain another object, an array can contain multiple objects, and each element can in turn contain nested arrays or child objects. When working with Jackson Databind, `ObjectMapper` can convert that entire structure into corresponding Java classes and serialize it back to JSON.

The key point is that the Java model must accurately reflect the shape of the data. An object-type JSON property typically maps to a property whose type is a Java class; an array-type property typically maps to a Java array or a collection such as `List`. For collections with generic types, you must provide sufficient type information to Jackson because Java erases most generic type information at runtime.

## 1. How does nested JSON correspond to a Java model?

Consider JSON describing an order that includes customer information and a list of items:

~~~json
{
  "orderId": 501,
  "customer": {
    "id": 12,
    "name": "Mai"
  },
  "items": [
    {
      "productId": "P01",
      "name": "Keyboard",
      "quantity": 2
    },
    {
      "productId": "P02",
      "name": "Mouse",
      "quantity": 1
    }
  ]
}
~~~

This structure has three levels of data:

- The root object is the order.
- The `customer` property is a nested object.
- The `items` property is an array of product item objects.

It can be represented by the following Java classes:

~~~java
public class Customer {
    private Long id;
    private String name;

    public Customer() {
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }
}
~~~

~~~java
public class OrderItem {
    private String productId;
    private String name;
    private int quantity;

    public OrderItem() {
    }

    public String getProductId() {
        return productId;
    }

    public void setProductId(String productId) {
        this.productId = productId;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public int getQuantity() {
        return quantity;
    }

    public void setQuantity(int quantity) {
        this.quantity = quantity;
    }
}
~~~

~~~java
public class Order {
    private Long orderId;
    private Customer customer;
    private List<OrderItem> items;

    public Order() {
    }

    public Long getOrderId() {
        return orderId;
    }

    public void setOrderId(Long orderId) {
        this.orderId = orderId;
    }

    public Customer getCustomer() {
        return customer;
    }

    public void setCustomer(Customer customer) {
        this.customer = customer;
    }

    public List<OrderItem> getItems() {
        return items;
    }

    public void setItems(List<OrderItem> items) {
        this.items = items;
    }
}
~~~

Jackson can read the JSON into `Order` and automatically continue mapping `customer` into `Customer` and each element in `items` into `OrderItem`. There is no need to call `readValue` separately for each child object.

~~~java
ObjectMapper mapper = new ObjectMapper();

Order order = mapper.readValue(json, Order.class);

System.out.println(order.getCustomer().getName());
System.out.println(order.getItems().get(0).getName());
~~~

When writing, Jackson traverses the property structure of the Java object and recreates the nested JSON:

~~~java
String output = mapper.writeValueAsString(order);
~~~

Jackson recursively processes object-typed properties and collection elements. The requirement is that each data type must have an appropriate way to be instantiated and converted, such as constructors, getters/setters, annotations, or registered serializers/deserializers.

## 2. Mapping nested objects

A JSON property enclosed in curly braces is an object. In Java, declare the property using the corresponding class type:

~~~json
{
  "id": 1001,
  "shippingAddress": {
    "street": "12 Nguyen Hue",
    "city": "Ho Chi Minh City"
  }
}
~~~

~~~java
public class Address {
    private String street;
    private String city;

    public Address() {
    }

    public String getStreet() {
        return street;
    }

    public void setStreet(String street) {
        this.street = street;
    }

    public String getCity() {
        return city;
    }

    public void setCity(String city) {
        this.city = city;
    }
}

public class Shipment {
    private Long id;
    private Address shippingAddress;

    public Shipment() {
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public Address getShippingAddress() {
        return shippingAddress;
    }

    public void setShippingAddress(Address shippingAddress) {
        this.shippingAddress = shippingAddress;
    }
}
~~~

Reading the data:

~~~java
Shipment shipment = mapper.readValue(json, Shipment.class);

String city = shipment.getShippingAddress().getCity();
~~~

Jackson recognizes `shippingAddress` as a property of type `Address`, then maps the inner JSON object into an `Address` instance. Structures can be nested across many levels; each level simply needs to be declared with the proper type:

~~~text
Company
  └── Department
        └── Manager
              └── Contact
~~~

When writing, child objects are converted into corresponding JSON objects. If a child object property is null, how it is emitted depends on the inclusion policy—for example, whether the field is kept with a null value or omitted.

## 3. Mapping JSON arrays to Java arrays

A JSON array is enclosed in square brackets. If the element count is fixed data or you want to use an array structure, you can map it into a Java array:

~~~json
[
  {
    "code": "A01",
    "price": 120.0
  },
  {
    "code": "A02",
    "price": 250.0
  }
]
~~~

~~~java
public class Product {
    private String code;
    private double price;

    public Product() {
    }

    public String getCode() {
        return code;
    }

    public void setCode(String code) {
        this.code = code;
    }

    public double getPrice() {
        return price;
    }

    public void setPrice(double price) {
        this.price = price;
    }
}
~~~

Reading as an array:

~~~java
Product[] products = mapper.readValue(json, Product[].class);

for (Product product : products) {
    System.out.println(product.getCode());
}
~~~

Jackson creates a `Product` array with the corresponding number of elements and maps each JSON object to a `Product`. You can write the array back to JSON using the same `ObjectMapper`:

~~~java
String jsonArray = mapper.writeValueAsString(products);
~~~

Primitive arrays are also supported:

~~~java
int[] scores = mapper.readValue("[8, 9, 10]", int[].class);
String output = mapper.writeValueAsString(scores);
~~~

A Java array has a fixed size once created. If you need to add or remove elements during processing, a collection such as `List` is usually more convenient.

## 4. Mapping JSON arrays to List

In applications, `List` is commonly used for lists with a variable number of elements. If the root JSON is an array of `Product` items, you can read it into `List<Product>`:

~~~java
List<Product> products = mapper.readValue(
    json,
    new TypeReference<List<Product>>() {}
);
~~~

`TypeReference` retains generic type information at runtime via an anonymous subclass. Thanks to this, Jackson knows the `List` element type is `Product` instead of knowing only the raw `List` type.

`List` can be used as a property of a class as in the `Order.items` example at the beginning. Since Jackson already knows the property type is `List<OrderItem>`, it has enough information to create the list and map each element.

Comparing the two type declarations:

| Java type | Type specification for readValue |
|---|---|
| `Product` array | `Product[].class` |
| `List<Product>` | `new TypeReference<List<Product>>() {}` |
| `List<String>` | `new TypeReference<List<String>>() {}` |
| `List<OrderItem>` | `new TypeReference<List<OrderItem>>() {}` |

Writing a `List` to JSON is similar to writing an array:

~~~java
String json = mapper.writeValueAsString(products);
~~~

Jackson creates a JSON array and writes each element sequentially using its corresponding serializer. The declared type of the Java variable does not wrap the JSON in an outer object; if you serialize a `List` directly, the default output is an array at the root.

## 5. Nested collections and multidimensional arrays

JSON can contain arrays inside arrays:

~~~json
[
  [1, 2, 3],
  [4, 5, 6]
]
~~~

You can map this into a two-dimensional array:

~~~java
int[][] matrix = mapper.readValue(json, int[][].class);
~~~

Or into a nested `List`:

~~~java
List<List<Integer>> matrix = mapper.readValue(
    json,
    new TypeReference<List<List<Integer>>>() {}
);
~~~

For arrays of objects, nested structures work the same way:

~~~json
[
  [
    {"code": "A01"},
    {"code": "A02"}
  ],
  [
    {"code": "B01"}
  ]
]
~~~

~~~java
List<List<Product>> groups = mapper.readValue(
    json,
    new TypeReference<List<List<Product>>>() {}
);
~~~

Jackson reads each level according to the declared generic type: the outer level is `List`, the next level is `List<Product>`, and each object is converted to `Product`. When writing, the nested collection structure is converted back into nested JSON arrays.

## 6. Reading a root array vs. an object wrapping a list

The two JSON structures below are different:

~~~json
[
  {"id": 1, "name": "An"},
  {"id": 2, "name": "Binh"}
]
~~~

~~~json
{
  "users": [
    {"id": 1, "name": "An"},
    {"id": 2, "name": "Binh"}
  ],
  "total": 2
}
~~~

The first case has an array at the root, so the target type is `User[]` or `List<User>`. The second case has an object at the root with a `users` array property and a numeric `total` property; a wrapper class is required:

~~~java
public class User {
    private Long id;
    private String name;

    public User() {
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }
}

public class UserPage {
    private List<User> users;
    private int total;

    public UserPage() {
    }

    public List<User> getUsers() {
        return users;
    }

    public void setUsers(List<User> users) {
        this.users = users;
    }

    public int getTotal() {
        return total;
    }

    public void setTotal(int total) {
        this.total = total;
    }
}
~~~

Reading the wrapper object:

~~~java
UserPage page = mapper.readValue(json, UserPage.class);
List<User> users = page.getUsers();
~~~

You should not use `List<User>` as the target type for a JSON object that wraps a list. The target type must match the root shape of the JSON. Jackson does not automatically skip the wrapper layer to extract just the `users` property.

## 7. Reading and writing a Map with nested structure

When JSON has a flexible structure or does not yet have a fixed Java class, you can map the object to a `Map`:

~~~json
{
  "customer": {
    "name": "Mai",
    "vip": true
  },
  "tags": ["new", "online"]
}
~~~

Reading into a `Map`:

~~~java
Map<String, Object> data = mapper.readValue(
    json,
    new TypeReference<Map<String, Object>>() {}
);
~~~

Nested object values are typically represented as nested `Map` instances, while arrays become `List` instances. You can access them as follows:

~~~java
Map<String, Object> customer =
    (Map<String, Object>) data.get("customer");

String name = (String) customer.get("name");

List<String> tags = (List<String>) data.get("tags");
~~~

Because `Object` does not retain specific structural type information at compile time, casting must be done carefully. For stable business data, strongly typed DTOs are usually safer and easier to maintain than `Map`.

If you need to write a `Map` to JSON, you can use:

~~~java
String json = mapper.writeValueAsString(data);
~~~

Jackson traverses the `Map`, `List`, and nested values to generate the corresponding JSON objects or arrays.

## 8. Nested generic types: TypeReference and JavaType

Java type erasure makes the expression `List.class` represent only the raw `List` type, not whether the element is `User`, `Product`, or another type. Therefore, the following snippet does not supply enough generic information to Jackson:

~~~java
List<User> users = mapper.readValue(json, List.class);
~~~

Jackson knows only the raw `List` type; elements are typically created as generic types such as `LinkedHashMap` instead of `User`. When retrieving an element and casting it to `User`, the application may encounter a `ClassCastException`.

### Using TypeReference

When the generic type is known at coding time, `TypeReference` is the direct approach:

~~~java
List<User> users = mapper.readValue(
    json,
    new TypeReference<List<User>>() {}
);

Map<String, List<User>> usersByGroup = mapper.readValue(
    groupedJson,
    new TypeReference<Map<String, List<User>>>() {}
);
~~~

`TypeReference` can describe multiple levels of generics, such as `Map<String, List<User>>` or `List<Map<String, Product>>`.

### Using JavaType when the type is built dynamically

When the element type is determined at runtime, you can construct a `JavaType` via `TypeFactory`:

~~~java
JavaType userListType = mapper.getTypeFactory()
    .constructCollectionType(List.class, User.class);

List<User> users = mapper.readValue(json, userListType);
~~~

For a `Map` whose values are `List<User>`:

~~~java
TypeFactory typeFactory = mapper.getTypeFactory();

JavaType userListType = typeFactory
    .constructCollectionType(List.class, User.class);

JavaType groupedUsersType = typeFactory
    .constructMapType(
        Map.class,
        typeFactory.constructType(String.class),
        userListType
    );

Map<String, List<User>> groupedUsers =
    mapper.readValue(groupedJson, groupedUsersType);
~~~

`JavaType` is useful when the wrapper class or element type is passed in as a parameter, such as a generic JSON-reading helper method:

~~~java
public <T> List<T> readList(String json, Class<T> elementType)
        throws JsonProcessingException {
    JavaType listType = mapper.getTypeFactory()
        .constructCollectionType(List.class, elementType);

    return mapper.readValue(json, listType);
}
~~~

This method can read `List<User>`, `List<Product>`, or a list of another type without writing a separate `TypeReference` for each type.

## 9. Generic wrappers containing nested data

An API often returns an object wrapping a payload:

~~~json
{
  "success": true,
  "data": {
    "id": 12,
    "name": "Mai"
  }
}
~~~

It can be modeled with a generic class:

~~~java
public class ApiResponse<T> {
    private boolean success;
    private T data;

    public ApiResponse() {
    }

    public boolean isSuccess() {
        return success;
    }

    public void setSuccess(boolean success) {
        this.success = success;
    }

    public T getData() {
        return data;
    }

    public void setData(T data) {
        this.data = data;
    }
}
~~~

When reading, you must supply the complete type `ApiResponse<User>`:

~~~java
ApiResponse<User> response = mapper.readValue(
    json,
    new TypeReference<ApiResponse<User>>() {}
);
~~~

If `data` is a list, the type to read is `ApiResponse<List<User>>`:

~~~java
ApiResponse<List<User>> response = mapper.readValue(
    json,
    new TypeReference<ApiResponse<List<User>>>() {}
);
~~~

For dynamic types, use `JavaType` to combine levels:

~~~java
TypeFactory typeFactory = mapper.getTypeFactory();

JavaType userListType = typeFactory
    .constructCollectionType(List.class, User.class);

JavaType responseType = typeFactory
    .constructParametricType(ApiResponse.class, userListType);

ApiResponse<List<User>> response =
    mapper.readValue(json, responseType);
~~~

The general rule is to construct `JavaType` from the inside out: create the element type, create the collection holding the elements, and then pass the collection type as the parameter to the wrapper.

## 10. Handling null, missing fields, and empty arrays

When reading nested data, distinguish JSON states that carry different meanings:

~~~json
{
  "customer": null,
  "items": []
}
~~~

Here `customer` is present with the value `null`; `items` is present and is an empty array. Another JSON payload might omit the `customer` or `items` property altogether.

| JSON input | Typical result with a standard DTO |
|---|---|
| `customer` property absent | The Java property retains its default value, usually `null` if uninitialized. |
| `"customer": null` | The `customer` property is assigned `null`. |
| `"customer": {}` | Jackson creates `Customer`; child properties absent from JSON keep their default values. |
| `items` property absent | The `List` usually remains `null` if uninitialized. |
| `"items": null` | The `List` is assigned `null`. |
| `"items": []` | A `List` is created with zero elements. |

The distinction between `null` and an empty collection can be important in business logic. For example, `null` may signify that data was not provided, whereas `[]` signifies it is known that the list currently has no elements.

If you want a list property to default to empty when JSON omits that field, you can initialize it in the DTO:

~~~java
public class Order {
    private List<OrderItem> items = new ArrayList<>();

    public List<OrderItem> getItems() {
        return items;
    }

    public void setItems(List<OrderItem> items) {
        this.items = items;
    }
}
~~~

With this approach, a missing `items` field usually retains the initialized empty list; if JSON explicitly passes `items: null`, the setter may still receive `null`. If you want to normalize the `null` case as well, handle it in the setter, constructor, or business layer according to the application's requirements.

## 11. Renaming properties and annotations in nested structures

Property names of child classes also follow Jackson's mapping rules. For example, JSON using snake_case:

~~~json
{
  "order_id": 501,
  "shipping_address": {
    "postal_code": "700000"
  }
}
~~~

You can use a global naming strategy:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .propertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE)
    .build();
~~~

The properties `orderId`, `shippingAddress`, and `postalCode` can be mapped to `order_id`, `shipping_address`, and `postal_code`. This rule applies during property discovery for child types processed by Jackson.

If only one property has a different name, use `@JsonProperty`:

~~~java
public class Order {
    @JsonProperty("order_id")
    private Long orderId;

    // Other properties
}
~~~

If an API has multiple legacy names for the same field on read, you can use `@JsonAlias`:

~~~java
public class Customer {
    @JsonAlias({"customer_name", "full_name"})
    private String name;

    // Getters and setters
}
~~~

`@JsonAlias` accepts alternative names when reading; when writing, Jackson still uses the primary property name according to the active mapping rules.

## 12. Nested immutable objects and records

DTOs do not necessarily need setters. For immutable classes, you can use `@JsonCreator` and `@JsonProperty` to designate the constructor Jackson should use:

~~~java
public class Coordinates {
    private final double latitude;
    private final double longitude;

    @JsonCreator
    public Coordinates(
            @JsonProperty("latitude") double latitude,
            @JsonProperty("longitude") double longitude) {
        this.latitude = latitude;
        this.longitude = longitude;
    }

    public double getLatitude() {
        return latitude;
    }

    public double getLongitude() {
        return longitude;
    }
}
~~~

The parent class can contain `Coordinates` as an ordinary property:

~~~java
public class Place {
    private String name;
    private Coordinates coordinates;

    public Place() {
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public Coordinates getCoordinates() {
        return coordinates;
    }

    public void setCoordinates(Coordinates coordinates) {
        this.coordinates = coordinates;
    }
}
~~~

With Jackson 2.12 and later, Java records are directly supported in compatible versions:

~~~java
public record Coordinates(double latitude, double longitude) {
}

public record Place(String name, Coordinates coordinates) {
}
~~~

Jackson maps record components by component name. When a project uses an older Jackson version or a special configuration, verify record support and how Jackson selects the corresponding creator.

## 13. Arrays and collections containing polymorphic types

An array may contain objects belonging to different subclasses of the same parent type. In that case, declaring only `List<Payment>` may not be enough for Jackson to know which subclass to instantiate if the JSON has no distinguishing information.

Model example:

~~~java
public abstract class Payment {
    private double amount;

    public double getAmount() {
        return amount;
    }

    public void setAmount(double amount) {
        this.amount = amount;
    }
}

public class CardPayment extends Payment {
    private String cardLast4;

    public String getCardLast4() {
        return cardLast4;
    }

    public void setCardLast4(String cardLast4) {
        this.cardLast4 = cardLast4;
    }
}

public class CashPayment extends Payment {
    private String currency;

    public String getCurrency() {
        return currency;
    }

    public void setCurrency(String currency) {
        this.currency = currency;
    }
}
~~~

You can use `@JsonTypeInfo` and `@JsonSubTypes` to add a discriminator:

~~~java
@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "type"
)
@JsonSubTypes({
    @JsonSubTypes.Type(value = CardPayment.class, name = "card"),
    @JsonSubTypes.Type(value = CashPayment.class, name = "cash")
})
public abstract class Payment {
    // Common properties
}
~~~

JSON:

~~~json
[
  {
    "type": "card",
    "amount": 120.0,
    "cardLast4": "1234"
  },
  {
    "type": "cash",
    "amount": 50.0,
    "currency": "VND"
  }
]
~~~

When reading into `List<Payment>`, the discriminator `type` tells Jackson which subclass to instantiate for each element:

~~~java
List<Payment> payments = mapper.readValue(
    json,
    new TypeReference<List<Payment>>() {}
);
~~~

Subtype information must be designed in a controlled manner and be appropriate for trusted application data. Do not enable broad polymorphic type detection based on arbitrary class names from external JSON.

## 14. Using JsonNode when the structure is not fixed

If you do not know the structure beforehand or only need to read part of a nested JSON document, you can use the tree model:

~~~java
JsonNode root = mapper.readTree(json);

JsonNode customerName = root.path("customer").path("name");
if (!customerName.isMissingNode() && !customerName.isNull()) {
    System.out.println(customerName.asText());
}

JsonNode items = root.path("items");
if (items.isArray()) {
    for (JsonNode item : items) {
        System.out.println(item.path("name").asText());
    }
}
~~~

`JsonNode` lets you traverse objects by property name and traverse arrays by loop or index. The `path` method returns `MissingNode` when a path does not exist, helping avoid null errors when accessing level by level. Once the structure is clear, you can convert a node to a Java type:

~~~java
JsonNode root = mapper.readTree(json);
Order order = mapper.treeToValue(root, Order.class);
~~~

The tree model is suited for flexible data, manipulating a few fields, or handling JSON with a changing schema. Strongly typed DTOs are better suited when the structure is stable and compile-time type checking is desired.

## 15. Reading large arrays element by element

When JSON contains a very large array, reading the entire array into a `List` can consume substantial memory because all objects and the collection exist on the heap simultaneously. Jackson provides `ObjectReader` and `MappingIterator` to read elements sequentially:

~~~java
ObjectReader productReader = mapper.readerFor(Product.class);

try (MappingIterator<Product> iterator =
         productReader.readValues(inputStream)) {
    while (iterator.hasNextValue()) {
        Product product = iterator.nextValue();
        process(product);
    }
}
~~~

This example assumes `inputStream` contains a sequence of JSON values that the reader can read sequentially, typically a JSON array under appropriate default configuration. `MappingIterator` allows processing each element without holding the entire list in memory.

If the application only needs to write many elements to output without constructing a large collection, `JsonGenerator` can be used to stream each element out. This is the streaming approach at the parser/generator layer, suitable for large data or sequential processing pipelines.

## 16. Choosing Java types based on JSON structure

| JSON structure | Common Java type | Example target type |
|---|---|---|
| Object | A DTO class | `Order.class` |
| Nested object | DTO with a property typed as another DTO | `Shipment.class` |
| Array of simple values | Array or `List` | `int[].class`, `List<String>` |
| Array of objects | Array or `List` with element type | `Product[].class`, `List<Product>` |
| Nested arrays | Multidimensional array or nested collection | `int[][].class`, `List<List<Integer>>` |
| Object with dynamic keys | `Map` | `Map<String, Object>` |
| Generic wrapper | Complete `TypeReference` or `JavaType` | `ApiResponse<User>` |
| Unknown structure beforehand | `JsonNode` | `JsonNode.class` |
| Very large array needing sequential processing | `MappingIterator` | `ObjectReader` for element type |

When reading, the target type must match the structure at the root. If the root is an array, use an array or collection; if the root is an object with a property containing an array, use the corresponding DTO or `Map`. With nested generics, pass `TypeReference` or `JavaType` so Jackson knows the exact element type at every level.

## 17. A complete example reading and writing nested data

The following example combines child objects, a `List` of elements, and generic types when reading a response:

~~~java
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.util.List;

public class OrderExample {

    public static void main(String[] args) throws Exception {
        String json = """
            {
              "orderId": 501,
              "customer": {
                "id": 12,
                "name": "Mai"
              },
              "items": [
                {
                  "productId": "P01",
                  "name": "Keyboard",
                  "quantity": 2
                },
                {
                  "productId": "P02",
                  "name": "Mouse",
                  "quantity": 1
                }
              ]
            }
            """;

        ObjectMapper mapper = new ObjectMapper();

        Order order = mapper.readValue(json, Order.class);

        System.out.println(order.getCustomer().getName());
        System.out.println(order.getItems().size());

        String outputJson = mapper
            .writerWithDefaultPrettyPrinter()
            .writeValueAsString(order);

        System.out.println(outputJson);

        String itemArrayJson = mapper.writeValueAsString(order.getItems());
        List<OrderItem> items = mapper.readValue(
            itemArrayJson,
            new TypeReference<List<OrderItem>>() {}
        );

        System.out.println(items.get(0).getProductId());
    }
}
~~~

In the example:

1. `Order.class` describes the object at the root.
2. The `customer` property tells Jackson the `Customer` type for the child object.
3. The `items` property declares `List<OrderItem>`, indicating the type of each element in the array.
4. `writerWithDefaultPrettyPrinter()` produces human-readable JSON without modifying the mapper's shared configuration.
5. When reading a standalone JSON array into `List<OrderItem>`, `TypeReference` preserves generic type information so Jackson instantiates the right element type.

With nested structures, Jackson performs conversion according to the declared Java types. Designing DTOs that faithfully mirror objects and arrays at each level, while providing complete generic information, is the foundation for reading and writing JSON clearly and reliably.
