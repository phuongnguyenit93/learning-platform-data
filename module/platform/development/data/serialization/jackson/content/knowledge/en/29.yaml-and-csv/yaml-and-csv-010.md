# Limitations of Representing Nested Structures in CSV

## 1. CSV is a tabular format, not a tree format

CSV (Comma-Separated Values) represents data as records consisting of fields separated by a delimiter. A file typically has one header line and multiple data lines:

~~~csv
id,name,city
U-10,Lan,Da Nang
U-11,Minh,Hue
~~~

Each column represents an attribute with the same meaning across all rows. Each row is a record. The fundamental structure of CSV is a **flat table of rows and columns**.

YAML has a richer data model. It directly represents:

- Scalar: string, number, boolean, null.
- Mapping: a set of key/value pairs.
- Sequence: a list of values.
- Mappings or sequences can further contain other mappings and sequences.

For example, YAML can represent an order with a nested address and a list of items:

~~~yaml
orderId: O-200
customer:
  id: C-100
  name: Lan
shippingAddress:
  city: Da Nang
  postalCode: "550000"
items:
  - sku: KB-01
    quantity: 2
  - sku: MS-02
    quantity: 1
~~~

CSV has no concept of child objects, arrays, parent/child relationships, or individual cell data types. It has only text fields in each row. Therefore, when converting nested YAML structures to CSV, the application must choose an encoding or normalize that structure.

There is no single YAML-to-CSV conversion that works for all data. The choice depends on whether users need a table for analysis, a file for exchange, or the ability to restore the original structure.

## 2. A nested object has no natural column in CSV

Consider the Java model:

~~~java
public class Order {
    private String orderId;
    private Customer customer;
    private Address shippingAddress;
    private List<OrderLine> items;
}

public class Customer {
    private String id;
    private String name;
}

public class Address {
    private String city;
    private String postalCode;
}

public class OrderLine {
    private String sku;
    private int quantity;
}
~~~

The properties orderId, customer, shippingAddress, and items are not at the same structural level. In YAML, they can be naturally represented as mappings and sequences. In CSV, the header must be a flat list of columns.

Example header:

~~~csv
orderId,customer.id,customer.name,shippingAddress.city,shippingAddress.postalCode
~~~

This header is an application-defined convention. The dot is not standard CSV nesting syntax. A spreadsheet program treats customer.id as an opaque column name; another parser will not automatically instantiate a customer object.

Thus, if path-style column names are used, both writer and reader must agree on the rules:

- Is the hierarchy separator a dot, underscore, or another convention?
- How do we distinguish a key that literally contains a dot from a hierarchy separator?
- Are multiple levels of nesting supported?
- If a property is missing, is the parent object created or left null?
- If the parent object is null, how are child columns represented?

CSV provides no answers to these questions. They belong to the application's schema.

## 3. Nested arrays are harder to represent than objects

An array can have a different number of elements per record:

~~~yaml
orderId: O-200
items:
  - sku: KB-01
    quantity: 2
  - sku: MS-02
    quantity: 1
~~~

CSV requires each row to have a fixed set of columns. There is no natural column representing an arbitrary-length list.

Common encoding approaches include:

1. Flattening into fixed columns like item1Sku, item1Quantity, item2Sku, item2Quantity.
2. Creating multiple rows, one row per item, repeating order information.
3. Splitting into orders.csv and order_items.csv with linking keys.
4. Storing the entire list as JSON inside a single cell.
5. Using a structured format like YAML or JSON instead of CSV.

Each option trades off spreadsheet readability, queryability, file size, extensibility, and data reconstructibility.

## 4. Approach 1: Flatten objects into columns

Flattening turns child fields into flat columns. Example:

~~~csv
orderId,customerId,customerName,shippingCity,shippingPostalCode
O-200,C-100,Lan,Da Nang,550000
O-201,C-101,Minh,Hue,530000
~~~

Flat DTO:

~~~java
public class FlatOrder {
    private String orderId;
    private String customerId;
    private String customerName;
    private String shippingCity;
    private String shippingPostalCode;

    // getters/setters
}
~~~

When reading CSV, the application can convert the flat DTO into the domain object:

~~~java
Order toOrder(FlatOrder row) {
    Customer customer = new Customer();
    customer.setId(row.getCustomerId());
    customer.setName(row.getCustomerName());

    Address address = new Address();
    address.setCity(row.getShippingCity());
    address.setPostalCode(row.getShippingPostalCode());

    Order order = new Order();
    order.setOrderId(row.getOrderId());
    order.setCustomer(customer);
    order.setShippingAddress(address);
    return order;
}
~~~

Flattening works well with spreadsheets and tabular analysis tools. It also fits when nesting depth is shallow and fields are relatively stable.

Limitations:

- The schema must know all child fields in advance.
- Adding a nested field can alter the header.
- Null objects and empty objects can be hard to distinguish.
- Variable-length arrays cannot flatten naturally into a fixed column count.
- Column names can become long and collide when multiple child objects share field names.

If two child objects both have a name field, name the columns with context such as customerName and supplierName rather than creating two ambiguous name columns.

## 5. Approach 2: Flatten by path

Instead of camelCase column names, paths can be used:

~~~csv
orderId,customer.id,customer.name,shippingAddress.city,shippingAddress.postalCode
O-200,C-100,Lan,Da Nang,550000
~~~

Paths show the origin of each field and keep names close to the Java/YAML model. However, CSV still treats customer.id merely as a column name. To reconstruct objects, a schema mapping is needed:

~~~java
Map<String, String> columns = Map.of(
        "customer.id", "customerId",
        "customer.name", "customerName",
        "shippingAddress.city", "shippingCity",
        "shippingAddress.postalCode", "shippingPostalCode"
);
~~~

This is only an illustration of a mapping table; the application must define how to read/write and resolve paths. If property names can contain the separator character, escaping or separate metadata is needed to avoid ambiguity.

Path flattening works for objects with known depth. It does not solve dynamic arrays; columns like items.0.sku, items.1.sku only work when item counts are bounded and schema changes with maximum length are acceptable.

## 6. Approach 3: One row per array element

For one-to-many relationships, parent data can be repeated on each row:

~~~csv
orderId,customerName,shippingCity,itemSku,itemQuantity
O-200,Lan,Da Nang,KB-01,2
O-200,Lan,Da Nang,MS-02,1
O-201,Minh,Hue,USB-03,5
~~~

Each row represents an order item. orderId identifies the order; the itemSku and itemQuantity columns describe the child element.

Advantages:

- Easy to filter and aggregate by item.
- No JSON-in-cell required.
- Row count can grow with item count.
- Compatible with spreadsheets and tabular analysis tools.

Disadvantages:

- Parent data is duplicated.
- An order with zero items requires a special convention to still appear.
- On import, rows must be grouped by orderId to rebuild the array.
- If parent info differs across rows sharing an orderId, conflicts must be detected instead of picking arbitrarily.
- Item ordering requires a sequence/index column if order is part of the contract.

Example adding an itemIndex column:

~~~csv
orderId,itemIndex,itemSku,itemQuantity
O-200,0,KB-01,2
O-200,1,MS-02,1
~~~

Do not assume row order is always preserved in all downstream systems. If order matters, represent it as data.

## 7. Approach 4: Normalize into multiple CSV files with linking keys

When there are multiple one-to-many relationships or multiple child objects, split data into separate tables. Example:

orders.csv:

~~~csv
orderId,customerId,shippingCity,shippingPostalCode
O-200,C-100,Da Nang,550000
O-201,C-101,Hue,530000
~~~

customers.csv:

~~~csv
customerId,customerName
C-100,Lan
C-101,Minh
~~~

order_items.csv:

~~~csv
orderId,itemIndex,sku,quantity
O-200,0,KB-01,2
O-200,1,MS-02,1
O-201,0,USB-03,5
~~~

Files link by keys:

~~~text
customers.customerId
        ^
        |
orders.customerId

orders.orderId
        ^
        |
order_items.orderId
~~~

This closely mirrors a relational database model. It reduces data duplication and supports arbitrary item counts without fixed column counts.

When reading back:

1. Read customers and build a map keyed by customerId.
2. Read orders and attach customers by customerId.
3. Read order_items, grouped by orderId.
4. Sort items by itemIndex if ordering matters.
5. Check for missing or duplicate foreign keys.

Multiple CSV files do not automatically form a transaction. If one file updates while another has not finished writing, the dataset can become inconsistent. When exporting multiple files, use a staging directory or stateful manifest to publish the entire set only after all writes succeed.

## 8. Approach 5: Embed JSON in a CSV cell

If an arbitrary nested object or array must be preserved, JSON can be stored in a column:

~~~csv
orderId,customerName,itemsJson
O-200,Lan,"[{""sku"":""KB-01"",""quantity"":2},{""sku"":""MS-02"",""quantity"":1}]"
~~~

The outer CSV remains a flat table. The value of itemsJson is a string; that string holds its own JSON and must be escaped per CSV rules.

Advantages:

- Preserves nested objects/arrays.
- No fixed column count required for arrays.
- Can use Jackson to parse the JSON cell into a JsonNode or POJO.
- Easy to add child fields without changing the CSV header.

Disadvantages:

- Spreadsheet users cannot easily filter or edit fields inside JSON.
- Requires two-tier parsing: CSV first, JSON inside the cell second.
- JSON cells can grow large and reduce readability.
- Encoding, versioning, and validation must be specified for the inner JSON.
- Not all CSV tools handle very long or multiline cells gracefully.

Example:

~~~java
JsonNode items = mapper.readTree(itemsJson);
List<OrderLine> lines = mapper.readerForListOf(OrderLine.class)
        .readValue(items);
~~~

In practice, readValue can be called directly for the list type:

~~~java
List<OrderLine> lines = mapper.readValue(
        itemsJson,
        new TypeReference<List<OrderLine>>() {}
);
~~~

When writing CSV, let CsvMapper perform quoting on the JSON cell. Do not manually replace quotes inside JSON and pass that to a CSV writer; that easily produces double-escaping or unparseable data.

## 9. Approach 6: Use a delimited string inside a cell

Some files store simple lists by joining values:

~~~csv
orderId,tags
O-200,"priority;gift;fragile"
~~~

This is an application-specific convention, not a native CSV array. If a tag contains a semicolon, or is empty, splitting becomes ambiguous unless additional escaping is defined.

Example:

~~~text
["priority", "gift;wrap", "fragile"]
~~~

A simple split(";") cannot accurately restore the three elements. You need a dedicated grammar for the in-cell list, or choose JSON-in-cell or a child table.

Internal delimiter rules also create two layers of escaping:

1. Escape the list delimiter inside the cell.
2. Escape quotes, delimiters, and newlines for the outer CSV.

If data can contain arbitrary characters, JSON is usually clearer than a homegrown delimited string.

## 10. CSV lacks a unified null data type

CSV is typically read as text. An empty cell can carry multiple meanings:

- Empty string value.
- Null value.
- Missing value in the source.
- Value not provided.
- Unknown value.

Example:

~~~csv
id,phone
U-10,
U-11,""
U-12,NULL
~~~

There is no universal rule forcing every parser to treat those three forms as three distinct states. Some libraries treat blank cells and quoted empty strings identically; the string NULL may be ordinary text data.

If distinguishing them is necessary:

- Choose an explicit sentinel, such as \N or a reserved token.
- Define escaping if real data can equal that sentinel.
- Optionally add a presence column such as phoneProvided.
- Or use a format with explicit null/missing support such as JSON/YAML.

Jackson CSV can configure a null value in the schema depending on the module version. Configure the same rule on both writer and reader, and test blank cells, empty strings, sentinels, and missing fields. Do not assume CSV preserves the difference between null and empty strings automatically.

## 11. CSV quoting is not nested serialization

CSV has quoting rules for fields containing delimiters, quotes, or newlines. Example:

~~~csv
id,description
P-1,"Keyboard, wireless"
P-2,"He said ""hello"""
P-3,"Line one
Line two"
~~~

Quoting keeps a text value containing commas or newlines inside a single cell. It does not create a nested object or array.

Example cell:

~~~csv
O-200,"{""city"":""Da Nang"",""postalCode"":""550000""}"
~~~

The CSV parser only returns a cell string containing JSON text. The application must invoke a separate JSON parser to interpret the inner object.

Do not join CSV manually with commas:

~~~java
String row = orderId + "," + customerName + "," + itemsJson;
~~~

If customerName or itemsJson contains commas, quotes, or newlines, the result can become malformed. Use CsvMapper or a CSV library to handle escaping.

## 12. CSV in Jackson: CsvMapper and CsvSchema

Jackson provides the jackson-dataformat-csv module. CsvMapper inherits the Databind foundation but uses a tabular schema to read and write columns.

Maven dependency:

~~~xml
<dependency>
    <groupId>com.fasterxml.jackson.dataformat</groupId>
    <artifactId>jackson-dataformat-csv</artifactId>
</dependency>
~~~

Use the Jackson BOM to align the CSV module version with Core and Databind.

Creating mapper and schema:

~~~java
import com.fasterxml.jackson.dataformat.csv.CsvMapper;
import com.fasterxml.jackson.dataformat.csv.CsvSchema;

CsvMapper csvMapper = new CsvMapper();

CsvSchema schema = CsvSchema.builder()
        .addColumn("orderId")
        .addColumn("customerName")
        .addColumn("shippingCity")
        .addColumn("shippingPostalCode")
        .build()
        .withHeader();
~~~

CsvSchema defines columns, order, and CSV rules such as headers, delimiters, and null representation. The schema does not automatically infer an arbitrary object tree from dots in column names.

## 13. Reading and writing flat DTOs with CsvMapper

DTO:

~~~java
public class FlatOrder {
    private String orderId;
    private String customerName;
    private String shippingCity;
    private String shippingPostalCode;

    public String getOrderId() {
        return orderId;
    }

    public void setOrderId(String orderId) {
        this.orderId = orderId;
    }

    public String getCustomerName() {
        return customerName;
    }

    public void setCustomerName(String customerName) {
        this.customerName = customerName;
    }

    public String getShippingCity() {
        return shippingCity;
    }

    public void setShippingCity(String shippingCity) {
        this.shippingCity = shippingCity;
    }

    public String getShippingPostalCode() {
        return shippingPostalCode;
    }

    public void setShippingPostalCode(String shippingPostalCode) {
        this.shippingPostalCode = shippingPostalCode;
    }
}
~~~

Reading multiple rows:

~~~java
try (MappingIterator<FlatOrder> rows = csvMapper
        .readerFor(FlatOrder.class)
        .with(schema)
        .readValues(inputStream)) {

    while (rows.hasNextValue()) {
        FlatOrder row = rows.nextValue();
        // Convert row to domain object or process directly.
    }
}
~~~

Writing multiple rows:

~~~java
try (SequenceWriter writer = csvMapper
        .writer(schema)
        .writeValues(outputStream)) {

    for (FlatOrder row : rows) {
        writer.write(row);
    }
}
~~~

With this approach, each FlatOrder corresponds to one row and each property corresponds to one column. The flat structure is intentional in the DTO, keeping the schema easy to control.

## 14. Converting between domain objects and CSV rows

There is no need to force nested domain objects to serve as CSV DTOs. You can write a two-way adapter:

~~~java
FlatOrder toCsvRow(Order order) {
    FlatOrder row = new FlatOrder();
    row.setOrderId(order.getOrderId());

    if (order.getCustomer() != null) {
        row.setCustomerName(order.getCustomer().getName());
    }

    if (order.getShippingAddress() != null) {
        row.setShippingCity(order.getShippingAddress().getCity());
        row.setShippingPostalCode(
                order.getShippingAddress().getPostalCode()
        );
    }

    return row;
}
~~~

Read direction:

~~~java
Order toDomain(FlatOrder row) {
    Order order = new Order();
    order.setOrderId(row.getOrderId());

    if (row.getCustomerName() != null) {
        Customer customer = new Customer();
        customer.setName(row.getCustomerName());
        order.setCustomer(customer);
    }

    if (row.getShippingCity() != null
            || row.getShippingPostalCode() != null) {
        Address address = new Address();
        address.setCity(row.getShippingCity());
        address.setPostalCode(row.getShippingPostalCode());
        order.setShippingAddress(address);
    }

    return order;
}
~~~

The adapter must define how to distinguish a null parent object from a present parent object whose child fields are all empty. Without a presence column or sentinel in CSV, the two states may not reconstruct distinctly.

## 15. Do not assume CsvMapper automatically flattens every POJO

CsvMapper needs a flat column schema. A POJO with child object or List properties does not naturally turn into a structured column set like YAML.

Techniques like @JsonUnwrapped can flatten properties in some mappers/formats, yet the result with CSV depends on how introspection and CsvSchema are constructed. Do not treat @JsonUnwrapped as a general solution for nested arrays or dynamic schemas.

If using annotations to flatten:

- Verify the generated schema has the exact desired columns.
- Define prefixes/suffixes to prevent column name collisions.
- Test both serialization and deserialization.
- Explicitly handle null parents and missing child fields.
- Do not use this approach for arbitrary-length collections.

For long-lived CSV contracts, a flat DTO with an explicit CsvSchema is usually clearer and more stable than relying on a complex POJO graph.

## 16. Setting delimiters, headers, and column order

CSV does not necessarily use commas. Some systems use semicolons or tabs. CsvSchema can specify the delimiter:

~~~java
CsvSchema schema = CsvSchema.builder()
        .addColumn("orderId")
        .addColumn("customerName")
        .addColumn("shippingCity")
        .build()
        .withColumnSeparator(';')
        .withHeader();
~~~

Column order in CsvSchema is part of the contract. Do not depend on arbitrary property order from reflection or source field order.

When exchanging with spreadsheets, align:

- Column separator.
- Encoding, usually UTF-8.
- Whether a header is present.
- Newline rules.
- Quoting and escaping rules.
- Null representation.
- Number, date/time, and decimal formats.
- Locale of users or importing systems.

CSV has no standard internal metadata to self-describe all these rules. An accompanying schema/manifest can be supplied.

## 17. YAML fits when nested structure must be preserved

If the goal is storing or exchanging data with objects, arrays, nulls, and explicit scalar types, YAML usually represents it more directly than CSV.

Example of the same data:

~~~yaml
orderId: O-200
customer:
  id: C-100
  name: Lan
shippingAddress:
  city: Da Nang
  postalCode: "550000"
items:
  - sku: KB-01
    quantity: 2
  - sku: MS-02
    quantity: 1
~~~

YAML can retain:

- Child object structures.
- Arbitrary-length lists.
- Null and scalar types per YAML rules.
- Multi-level hierarchies without inventing column names.

The Jackson YAML module provides YAMLMapper to read/write YAML using the Databind model:

~~~java
import com.fasterxml.jackson.dataformat.yaml.YAMLMapper;

YAMLMapper yamlMapper = new YAMLMapper();
Order order = yamlMapper.readValue(yaml, Order.class);
String output = yamlMapper.writeValueAsString(order);
~~~

YAML also has its own characteristics such as indentation, scalar typing, aliases/anchors, and safe parsing rules. Using YAML does not mean skipping validation or resource limits. If data requires spreadsheet interaction or column-by-column querying, CSV still has advantages.

## 18. Choosing a format by use case

| Need | Suitable format/representation |
|---|---|
| Data analysis with spreadsheets | Flat CSV |
| Table with child objects of fixed fields | Flattened CSV |
| One-to-many relationships needing filtering/aggregation | Multiple CSVs linked by keys |
| Keeping nested arrays in a single row | JSON-in-cell if accepted by consumers |
| Configurations with multi-level objects and lists | YAML |
| APIs exchanging objects/arrays | JSON is usually more natural |
| Exact restoration of nested structure | YAML/JSON or CSV schema with explicit adapter |
| Reports for end users | CSV with columns chosen per reporting goal |

Do not pick CSV merely because files are easy to open. If recipients need to reconstruct the object graph, account for the cost of adapters, schema versioning, and null/array handling.

## 19. Round-trip does not automatically preserve structure

A round-trip is:

~~~text
Domain object
      |
      v
CSV row(s)
      |
      v
CSV parser
      |
      v
New domain object
~~~

For an accurate round-trip, sufficient information must be retained:

- Which column does every nested field map to?
- Are arrays split into multiple rows or stored inside a cell?
- Which index column preserves array order?
- How are null objects distinguished from empty objects?
- Do empty strings, nulls, and missing fields differ?
- How are large numbers, decimals, and dates/times formatted?
- Which key groups rows sharing the same parent?
- Can two parent objects share the same ID?

If this information is omitted, CSV conversion may lose data or fail to uniquely reconstruct the original object. This is not a Jackson bug; it is a limitation of the chosen tabular schema.

## 20. Testing nested structure conversions

Test both normal values and edge cases:

| Case | Data | What to verify |
|---|---|---|
| T01 | Child object with all fields | Flatten and unflatten preserve values |
| T02 | Null child object | Distinguished from empty object |
| T03 | Empty child object | How empty child columns are interpreted |
| T04 | Array with multiple elements | Order and count preserved |
| T05 | Empty array | Whether an order with zero items can be represented |
| T06 | Strings with commas/quotes/newlines | CSV quoting works properly |
| T07 | JSON-in-cell | Two-tier parse/serialize round-trips properly |
| T08 | Null and empty string | Sentinel/contract applied consistently |
| T09 | New field in child object | Whether CSV schema is versioned |
| T10 | Two rows with same parent key but differing parent fields | Import detects conflicting data |
| T11 | Item row without parent | Detects missing foreign key |
| T12 | Missing or reordered header | Reader handles per published schema |

Example testing JSON-in-cell:

~~~java
String itemsJson = mapper.writeValueAsString(
        List.of(
                new OrderLine("KB-01", 2),
                new OrderLine("MS-02", 1)
        )
);

List<OrderLine> restored = mapper.readValue(
        itemsJson,
        new TypeReference<List<OrderLine>>() {}
);

assertEquals(2, restored.size());
assertEquals("KB-01", restored.get(0).getSku());
~~~

This test checks the JSON inside the cell. Add an enclosing CSV test to confirm CsvMapper quotes and reads back the cell string without corrupting the inner JSON.

## 21. Common design mistakes

### Stuffing an object into one column without an internal format

A value like city=Da Nang;postalCode=550000 is an ad-hoc convention. If a field contains the delimiter, simple split cannot separate it safely. Use JSON-in-cell or an explicit schema.

### Creating one column per fixed array slot

item1, item2, item3 caps array length and changes the header whenever slots grow. Use only when slot counts are fixed by business rules.

### Repeating parent data without a grouping key

Without orderId, it is impossible to tell which rows belong to the same parent object. Use a stable key and check uniqueness.

### Not preserving array order

If an array represents priority or processing sequence, add an index/sequence column. Do not rely on implicit row order.

### Using empty strings to represent every state

Null, empty, missing, and not-applicable can carry different meanings. Define a sentinel or add a presence column.

### Joining CSV strings manually

Customer names or JSON cells can contain delimiters, quotes, and newlines. Use CsvMapper or a CSV library for proper quoting.

### Assuming path-style column names auto-create objects

customer.name is just a column name. The reader needs an adapter/schema to map back to the customer object.

### Testing only column count

A file with the right header can still lose array order, null semantics, or parent/child relationships. Tests must verify reconstructed data.

## 22. Workflow for choosing how to export nested data

Before designing CSV, answer:

1. Does the recipient need to analyze individual fields or reconstruct the original objects?
2. Is object nesting depth fixed?
3. Do arrays have arbitrary lengths?
4. Are there one-to-many or many-to-many relationships?
5. Must element order be preserved?
6. Do null, empty, and missing have distinct meanings?
7. Will the file be opened in a spreadsheet?
8. Is JSON inside a cell acceptable?
9. Is the column schema versioned and distributed alongside the file?
10. Must round-trip preserve all data, or is only a subset needed for reporting?

If nesting is simple and fixed, flattening can work well. If there are multiple child items, consider multiple CSV files linked by keys. If arbitrary nested structures must be retained intact, use JSON/YAML or JSON-in-cell with clear conventions.

## 23. Conclusion

CSV is a flat tabular format of rows and columns; it lacks objects, arrays, or nested relationships like YAML. When exporting nested Java/YAML structures to CSV, applications must choose to flatten into columns, repeat parent rows, normalize into multiple key-linked files, or embed JSON in a cell. CsvMapper and CsvSchema help read/write CSV tables, yet do not turn flat schemas into arbitrary object graphs. Quoting only protects cell values containing delimiters or newlines, without creating nested structure. For reliable round-trips, explicitly define null, empty, array order, grouping keys, headers, and schema versions. If recipients need nested structures intact, YAML or JSON is usually better; if the goal is tabular analysis, design flat CSVs and explicit conversion adapters.
