# Scalar Values, Records, Tuples, and Nested Structures

A sales application needs to store an order. Data such as `quantity=2`, `unit_price=150000`, `product_id="P07"` are **single values (scalars)**; the details of an item consisting of multiple named fields form a **record**; a coordinate pair `(10.5, 106.7)` is usually a positional **tuple**; and an order containing customer details, multiple line items, an address, and delivery options is a **nested structure**.

These four forms do not differ merely in how brackets are written. They represent decisions about **meaning, field identity, relationships between elements, cardinality, validation, access patterns, and storage**. If the model does not accurately reflect the business domain, a program may run yet be hard to extend, misprocess data, or lose information when exchanged across APIs and databases.

This lesson belongs to the **Data Models** chapter of the **COMPUTER_SCIENCE_FUNDAMENTALS** course. Its content connects computational thinking, information representation, logic, algorithms, data structures, and complexity to how programs operate across operating systems, networks, databases, and real-world problems.

## 1. Learning Objectives

After completing this lesson, you can:

1. Identify and distinguish **scalar values**, **records**, **tuples**, and **nested structures**.
2. Explain the difference between **fields identified by name** and **elements identified by position**.
3. Choose appropriate data forms for coordinates, user details, function return values, orders, and data with sublists.
4. Read and write corresponding representations in Python, JSON, and relational tables, while recognizing differences in types and semantics.
5. Define **schemas**, value domains, required/optional fields, missing values, `null`, and cross-field invariants.
6. Process nested structures via traversal, transformation, and validation, alongside analyzing data size, depth, and cost.
7. Avoid bugs caused by mixing up tuple order, aliasing of nested objects, mutable defaults, and false assumptions about immutability.
8. Weigh embedding data against referencing/normalization when designing APIs, databases, and data pipelines.

## 2. An Overview: Data Has Values and Structure

Data can be viewed at multiple levels:

~~~text
Scalar value:          3             "P07"             true
                                |
Record:           { "code": "P07", "qty": 3 }
                                |
Tuple:                 ("P07", 3)            # positions 0 and 1
                                |
Nested structure:
{
  "order_id": "O10",
  "customer": { "id": "C05", "name": "Lan" },
  "items": [
    { "code": "P07", "qty": 3 },
    { "code": "P21", "qty": 1 }
  ]
}
~~~

Among these forms:

- **Scalar** describes a single unit of value according to the model under consideration.
- **Record** groups fields that each have a **name** and specific meaning.
- **Tuple** groups several components whose **positions and order** carry meaning.
- **Nested** means an element or field itself contains composite structures: a list of records, a record inside a record, a list inside a list, etc.

**Do not confuse conceptual models with language syntax.** A Python `dict` can represent a record, but it can also be an arbitrary lookup map. A Python tuple can represent coordinates, a positional record, or a group of return values. In JSON, `object` and `array` are syntactic structures, whereas "record" or "tuple" is the **meaning/schema** defined by the application.

### 2.1. Single Values and Composite Values

We can categorize them practically:

| Conceptual Form | Example | Relationship Between Components |
|---|---|---|
| Scalar | `42`, `false`, `"active"` | Treated as a single value at the modeling level |
| Record | `{name, age, status}` | Each field has a name and type/meaning |
| Tuple | `(latitude, longitude)` | Components in fixed positions |
| Sequence/list | `[item1, item2, ...]` | Ordered, variable count |
| Map/dictionary | `key -> value` | Lookup by key, not necessarily a fixed schema |
| Set | `{tag1, tag2, ...}` | Set of distinct elements, position is not identity |
| Nested structure | Record containing list of records | Structure containing structure, possibly many levels |

Lists, maps, and sets are components that frequently appear in nested structures and should be distinguished from records/tuples because their rules on cardinality, uniqueness, ordering, and access differ.

### 2.2. Choosing a Data Form Is a Contract Decision

The same information "delivery date consisting of year, month, day" can be represented as:

~~~python
as_tuple = (2026, 12, 1)
as_record = {"year": 2026, "month": 12, "day": 1}
~~~

A tuple requires the user to know the **positions** are year, month, and day in order. A record provides self-describing field names. Both still require checking calendar validity (for example, month from 1 to 12, and day count matching the month and leap year). **A structure capable of representing data does not automatically mean the data is valid.**

## 3. What Is a Scalar Value?

A **scalar value** is a value treated by the application as **a single unit whose component parts do not need to be accessed** at the current level of abstraction. Examples: quantity, unit price, status, product ID, or a boolean flag.

### 3.1. Common Scalar Types

| Conceptual Type | Example | Characteristics to Watch |
|---|---|---|
| Integer | `17`, `-2` | Range, sign, overflow, bit width |
| Floating-point | `3.14`, `0.1` | Representation error, `NaN`, infinity per format |
| Boolean | `true`/`false` | Two truth values in two-valued logic |
| String | `"Ha Noi"` | Encoding, Unicode normalization, length |
| Decimal value | `Decimal("1.25")` | Rounding rules and precision |
| Date/time | Date 2026-12-01 | Data type, timezone, and calendar rules |
| Identifier | `"P07"` | Stored as a string, yet carries specific business meaning |
| Enum | `"PENDING"` | Finite specified domain of choices |

The word "scalar" **depends on the level of view**. A string is a single value in an order schema, even though at the text-processing algorithm level it is a sequence of characters/code points. A date can also be a scalar in a database, even if internally implemented with year, month, and day fields. Therefore, do not use "scalar" to claim a value always occupies **one bit or has no internal structure**.

### 3.2. Types Alone Do Not Describe Valid Domains

Two fields both typed `int` are not necessarily interchangeable:

~~~python
quantity = 3                # quantity: may require >= 1
age = 3                     # age: different domain
customer_id = 3             # ID: not used for arithmetic like quantity
~~~

A field's meaning is determined jointly by **type and constraints**. For example:

\[
quantity\in\mathbb{Z},\quad quantity\ge1,
\]

\[
discount\_percent\in\mathbb{Z},\quad 0\le discount\_percent\le100.
\]

Rules like `quantity >= 1` are part of the **data specification**. Having only `quantity: int` cannot prevent `-100` without additional checks or constraint mechanisms.

### 3.3. Scalars and Binary Representation

An integer in Python can have arbitrary precision, whereas an `int32` in another language/system has a fixed range. A decimal like 0.1 usually has no exact representation in IEEE 754 binary64. A very large integer identifier can be rounded if passed through a system that stores all numbers as binary64.

Therefore, when choosing a scalar, ask:

1. What is the **valid domain**?
2. Must the value be **exact** or is approximation acceptable?
3. Do we need to distinguish `0` from "missing data"?
4. Is the value used as a **key or ID**?
5. When **transmitted over the network**, what type will the receiver decode it into?

A scalar that is correct on the sender side is not guaranteed to retain the same semantics when converted to an unsuitable type on the receiver side.

## 4. Record: Named Fields Forming an Entity

A **record** is a collection of fields identified by **names** (or field labels) and typically constrained by a schema.

Example of a line-item record:

~~~text
OrderItem
    product_id : String
    quantity   : Integer (>= 1)
    unit_price : Integer (VND, >= 0)
~~~

A corresponding value:

~~~python
item = {
    "product_id": "P07",
    "quantity": 3,
    "unit_price": 150_000,
}
~~~

Field names carry the meaning. Changing the display order of `product_id` and `quantity` in a JSON object representation usually does not alter the **key-value mapping semantics**; access still happens via field name.

### 4.1. Questions for a Record Schema

A good record schema must state:

- Which fields are **required**, and which may be absent?
- Which fields may have the value `null`?
- What are the type and limits of each field?
- Are there cross-field rules, such as `discount <= subtotal`?
- Are extra fields accepted or must they be rejected?
- Are there identifying keys, versions, or state invariants?
- Can the data be updated; does updating one field affect another?

A record is not simply "bundling several variables together". It is where **constraints belonging to the same object** are attached.

### 4.2. Records in Python: dict, TypedDict, and dataclass

Using `dict` is flexible, but an arbitrary dictionary does not inherently enforce a rigid schema. For example, `{"qty": -4}` is still a valid `dict` at the Python level even though it is not a valid `OrderItem`.

Expected structure can be described using `TypedDict` for static type checking:

~~~python
from typing import TypedDict

class OrderItemData(TypedDict):
    product_id: str
    quantity: int
    unit_price: int

item: OrderItemData = {
    "product_id": "P07",
    "quantity": 3,
    "unit_price": 150_000,
}
~~~

**Note:** `TypedDict` primarily supports **static** type checkers; simply declaring the class does not validate JSON data at runtime and does not guarantee `quantity >= 1`.

When you want an object with named fields and methods/initialization checks:

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class OrderItem:
    product_id: str
    quantity: int
    unit_price: int

    def __post_init__(self) -> None:
        if type(self.product_id) is not str or not self.product_id:
            raise ValueError("product_id must be a non-empty string")
        if type(self.quantity) is not int or self.quantity < 1:
            raise ValueError("quantity must be an integer >= 1")
        if type(self.unit_price) is not int or self.unit_price < 0:
            raise ValueError("unit_price must be a non-negative integer")

    @property
    def subtotal(self) -> int:
        return self.quantity * self.unit_price


x = OrderItem("P07", 3, 150_000)
print(x.subtotal)  # 450000
~~~

`frozen=True` prevents reassigning fields on the instance via normal `dataclass` mechanisms, yet does not guarantee **deep immutability** for all nested objects. This matters when a record has fields containing lists or dictionaries.

### 4.3. Records and Object Identity

Two records with identical field values can still represent **two different entities** (two separate orders, two people with the same name). Therefore, distinguish:

- **Value equality:** the relevant fields are equal.
- **Identity:** is it the exact same entity/object?
- **Business key:** a code identifying an entity within a dataset, typically requiring a uniqueness rule.

Assigning an `id` does not mean every other field can change arbitrarily. A record still needs update rules and integrity checks.

## 5. Tuple: Meaning Tied to Position

A **tuple** in data modeling is typically a finite collection of components by **order/position**; the type of each position can be specified individually.

Example of a 2D coordinate:

\[
Point=(x,y)\in\mathbb{R}\times\mathbb{R}.
\]

Or division with remainder:

\[
(q,r),\qquad a=bq+r,\quad 0\le r<b.
\]

Positions 0 and 1 have different meanings. Swapping the two components usually produces a **different value**:

\[
(2,5)\ne(5,2).
\]

### 5.1. Tuples in Python

~~~python
point = (10.5, 106.7)
latitude = point[0]
longitude = point[1]

quotient_and_remainder = divmod(17, 5)
q, r = quotient_and_remainder
print(q, r)  # 3 2
~~~

Using a tuple is appropriate when:

- The number of components is **fixed** or strictly defined.
- Component positions have stable, well-known meanings.
- A concise value is needed for a function result, composite key, or coordinate pair.

However, `(10.5, 106.7)` can be mistaken for `(longitude, latitude)`. Both values are floats, so an ordinary type checker may not catch swapping their positions. In public APIs, a record with clear field names is usually safer when two components are easily swapped.

### 5.2. Fixed Tuples vs. Variable-Length Lists

| Aspect | Tuple (in the data sense) | List / Sequence |
|---|---|---|
| Number of components | Usually fixed by schema | Variable |
| Role of position | Positions 0, 1, 2 have distinct meanings | Elements usually share the same role |
| Element types | Can differ per position | Usually the same type, though language-dependent |
| Example | `(year, month, day)` | List of delivery dates |
| Primary operations | Unpacking, positional access | Iteration, adding/removing, filtering, sorting |

In Python, a `tuple` is **a container immutable in its length and the references held at each position**, not a guarantee that every value inside is immutable.

~~~python
outer = ([1, 2], "tag")
outer[0].append(3)
print(outer)  # ([1, 2, 3], 'tag')

# outer[1] = "new"  # TypeError: cannot reassign a tuple slot
~~~

Similarly, a tuple containing a list cannot be used as a dictionary key simply because the outer container is a tuple, since the list is an unhashable component.

### 5.3. NamedTuple: A Tuple with Access Labels

Field names can be added to a tuple:

~~~python
from typing import NamedTuple

class Point(NamedTuple):
    latitude: float
    longitude: float

p = Point(10.5, 106.7)
print(p.latitude, p[0])  # 10.5 10.5
~~~

`NamedTuple` retains the positional semantics of a tuple while providing attribute names to make code more readable. However, if an API later needs to add or remove fields, changing the tuple structure can break code that relies on positional unpacking by element count; a compatibility policy is needed.

### 5.4. "Tuple" Can Mean Different Things by Context

In **relational databases**, a tuple is usually a row/record of a relation, interpreted via a **set of attributes and schema**, rather than simply matching Python's positional tuple. A **tuple** in mathematics is also understood as an ordered sequence; whereas a **record** in type systems uses field labels.

Therefore, when reading algorithms, SQL, or programming documentation, check the specific definition of "tuple" rather than assuming every context uses the exact same data model.

## 6. Nested Structures: Data Containing Data

A **nested structure** is built when the value of a field or element is itself another structure: a record containing a record, a record containing a list, a list containing records, a tuple containing a list, etc.

Example of an order with multiple line items:

~~~json
{
  "order_id": "O10",
  "customer": {
    "id": "C05",
    "name": "Lan"
  },
  "shipping": {
    "city": "Da Nang",
    "postal_code": null
  },
  "items": [
    {"product_id": "P07", "quantity": 3, "unit_price": 150000},
    {"product_id": "P21", "quantity": 1, "unit_price": 70000}
  ],
  "paid": false
}
~~~

Here:

- `order_id` and `paid` are scalars at the order level.
- `customer` and `shipping` are **records nested inside a record**.
- `items` is a **list** of multiple `OrderItem` records.
- Each `quantity` and `unit_price` is a scalar inside a child record.
- `postal_code` is present with the value `null`; this situation **differs** from a record missing the `postal_code` key.

The data type can be described conceptually:

~~~text
Order = {
    order_id : String,
    customer : Customer,
    shipping : ShippingAddress,
    items    : List<OrderItem>,
    paid     : Boolean
}

Customer = { id: String, name: String }
ShippingAddress = { city: String, postal_code: String | Null }

OrderItem = {
    product_id: String,
    quantity: Integer,
    unit_price: Integer
}
~~~

This notation only describes **shape**. To become a complete specification, it also needs value bounds (such as quantity at least 1), consistency rules, and cardinality rules (such as an order having at least one line item).

### 6.1. Structure Tree and Access Paths

Ignoring shared references, a valid JSON document can be viewed as a tree of values: objects and arrays are container nodes, while scalars and `null` are leaf nodes.

~~~text
Order
├── order_id: "O10"
├── customer: Object
│   ├── id: "C05"
│   └── name: "Lan"
├── shipping: Object
│   ├── city: "Da Nang"
│   └── postal_code: null
├── items: Array
│   ├── [0]: Object
│   │   ├── product_id: "P07"
│   │   ├── quantity: 3
│   │   └── unit_price: 150000
│   └── [1]: Object
│       ├── product_id: "P21"
│       ├── quantity: 1
│       └── unit_price: 70000
└── paid: false
~~~

Access paths express meaning:

- `order["customer"]["id"]` retrieves the customer ID.
- `order["items"][0]["quantity"]` retrieves the quantity of the first line item.
- `order["shipping"]["postal_code"]` retrieves the value that becomes `null`/`None` after decoding into Python.

In JSON, **arrays are ordered**, so swapping two line items changes their positions. A JSON object has named fields, so applications should not depend on key appearance order to identify `quantity` or `product_id`.

### 6.2. Depth and Size Are Not the Same

For a nested structure, distinguish:

- **Size \(N\):** number of nodes, fields, elements, or total represented bytes, depending on the analysis.
- **Depth \(d\):** longest nesting chain from the root under a specific convention.
- **Breadth (width):** number of direct children at one node, e.g., an array with 10,000 elements.

A JSON document with one million elements in a single array can be **very wide yet shallow**. A JSON document with a single chain `{"next": {"next": ...}}` can be **very deep** yet have few elements. Traversal cost usually depends on total element count; stack cost when using recursion usually depends on depth.

### 6.3. Nesting Does Not Imply Ownership Identity

A child record can be:

1. **A value owned by the parent record**, such as a shipping address captured at order placement time.
2. **A temporary description of an independent entity**, such as customer info that has an identifier and master data managed elsewhere.
3. **A reference to another entity**, such as `customer_id` instead of duplicating the entire customer.

The three approaches behave differently when the source record changes. If only the address chosen by the customer at transaction time is embedded, order data may need to retain that **historical snapshot** even if the customer later changes their default address.

## 7. JSON, Python, and SQL: Same Conceptual Shape, Different Concrete Semantics

### 7.1. Cross-System Mapping Table

| Concept | Common Python | JSON | Relational SQL |
|---|---|---|---|
| Integer | `int` | `number` syntax | `INTEGER`/integer type |
| Exact decimal | `Decimal` | Usually string or number with contract | `DECIMAL`/`NUMERIC` |
| Boolean | `bool` | `true`/`false` | `BOOLEAN` or corresponding convention |
| String | `str` | `string` | `VARCHAR`/`TEXT` |
| Null value | `None` | `null` | `NULL`, with three-valued logic |
| Named-field record | `dict`, `dataclass` | `object` | Row with column names |
| Positional tuple | `tuple` | No separate tuple type; usually encoded as array | Relational row/tuple, not strictly the same meaning |
| List | `list` | `array` | Usually multiple related rows or array type depending on DB |
| Nested | dict/list/tuple combinations | object/array combinations | Normalized via relations, JSON column, or other DB-specific structures |

The table shows how to **relate concepts**, not that types across the three systems are completely equivalent.

### 7.2. JSON Has Constraints That Must Be Respected

Standard JSON has: object, array, string, number, boolean, and `null`. JSON **does not have** a distinct tuple type, nor does it directly represent `set`, `bytes`, or arbitrary Python objects. Several important rules:

- JSON object keys are **strings**; a Python dictionary with tuple keys cannot be directly exported as a standard JSON object.
- Literals `NaN` and `Infinity` are not part of standard JSON.
- JSON numbers do not inherently guarantee preserving large integers across languages during decoding.
- JSON does not self-tag date/time types, Decimals, currencies, or measurement units; such conventions must live in the schema/contract.
- Duplicate key names within the same object should be **avoided**. Decoders may handle them differently; never rely on duplicate keys to carry two separate values.

In Python:

~~~python
import json

order = {
    "order_id": "O10",
    "customer": {"id": "C05", "name": "Lan"},
    "items": [
        {"product_id": "P07", "quantity": 3, "unit_price": 150_000}
    ],
    "paid": False,
}

wire = json.dumps(order, ensure_ascii=False, allow_nan=False)
restored = json.loads(wire)

print(type(restored))              # <class 'dict'>
print(restored["items"][0]["quantity"])  # 3
~~~

**Note:** `json.loads` creates Python structures according to JSON syntax; it **does not automatically verify** that this is a business-valid `Order` record.

### 7.3. When a Tuple Travels Through JSON, Its Type Can Change

~~~python
import json

point = (10.5, 106.7)
wire = json.dumps(point)
restored = json.loads(wire)

print(wire)             # [10.5, 106.7]
print(type(restored))   # <class 'list'>
~~~

A JSON array preserves **order and numeric values**, but not the Python `tuple` type identity. If an API wants to pass coordinates, it should specify that the array always has **exactly two elements** in a defined order, or use an object:

~~~json
{"latitude": 10.5, "longitude": 106.7}
~~~

A record with named fields usually makes the contract clearer for data exchanged between development teams.

### 7.4. SQL: One Entity May Live Across Multiple Tables

A typical relational model for the order example:

~~~sql
CREATE TABLE orders (
    order_id VARCHAR(40) PRIMARY KEY,
    customer_id VARCHAR(40) NOT NULL,
    paid BOOLEAN NOT NULL
);

CREATE TABLE order_items (
    order_id VARCHAR(40) NOT NULL,
    line_no INTEGER NOT NULL,
    product_id VARCHAR(40) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity >= 1),
    unit_price INTEGER NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, line_no),
    FOREIGN KEY (order_id) REFERENCES orders(order_id)
);
~~~

Exact syntax and level of support for `BOOLEAN`, `CHECK`, or other constraints depend on the DBMS. The idea is: the main order record sits in one table, the line items sit in another table, joined by `order_id`. A **nested list** in an API translates into **multiple rows** in the database.

- `PRIMARY KEY` uniquely identifies orders and line items.
- `FOREIGN KEY` constrains each line item to reference an existing order.
- `CHECK` expresses part of the valid domain conditions.
- `line_no` can preserve line ordering if order is a business requirement.

**Important:** A SQL table has no guaranteed row order without `ORDER BY`. If an API must return lines ordered by `line_no`, the query must specify that order; never infer it from physical storage position.

### 7.5. Tuples/Rows in Relational Algebra

In the relational model, a **relation** is a set of tuples over the schema's attributes, and a `JOIN` combines rows satisfying join conditions. At the logical level, row order does not play the role of list element order. This is why an "ordered list of order items" in an API may require a position column and a sort operation when reconstructed from relational rows.

## 8. Schemas and Validity: Correct Shape Is Not Enough

An object having all fields `product_id`, `quantity`, `unit_price` is not necessarily a valid line item:

~~~json
{"product_id": "", "quantity": -3, "unit_price": 150000}
~~~

The shape looks like an `OrderItem` record, yet an empty product ID and negative quantity can violate the contract. Therefore, distinguish:

1. **Shape validation:** is it an object/list/scalar? Which fields are present?
2. **Type validation:** does each field have the expected type?
3. **Domain validation:** quantity at least 1, non-negative price, non-empty string, etc.
4. **Cross-field invariants:** e.g., discount does not exceed subtotal, delivery date is not before creation date per policy.
5. **Referential integrity:** do customer ID and product ID exist and are they permitted for use?
6. **Contextual validation:** does the caller have access rights, and does the order status allow this action?

### 8.1. Example Validating a Nested Record at an API Boundary

Suppose the contract specifies an order consists of:

- `order_id`: non-empty string.
- `customer`: object containing non-empty strings `id` and `name`.
- `items`: **non-empty** list of objects; each line contains a non-empty product ID, an integer quantity at least 1, and a non-negative integer VND unit price.
- `paid`: Boolean; do not accept the string `"false"` in place of `false`.
- None of the above fields may be missing.

Illustrative code checking some core conditions:

~~~python
from typing import Any

def nonempty_string(value: Any) -> bool:
    return type(value) is str and bool(value.strip())


def validate_order(data: Any) -> dict[str, Any]:
    if type(data) is not dict:
        raise ValueError("Order must be an object")

    required = {"order_id", "customer", "items", "paid"}
    if not required <= data.keys():
        raise ValueError("Missing required fields")

    if not nonempty_string(data["order_id"]):
        raise ValueError("Invalid order_id")

    if type(data["paid"]) is not bool:
        raise ValueError("paid must be a Boolean")

    customer = data["customer"]
    if type(customer) is not dict:
        raise ValueError("customer must be an object")
    if not nonempty_string(customer.get("id")):
        raise ValueError("Invalid customer.id")
    if not nonempty_string(customer.get("name")):
        raise ValueError("Invalid customer.name")

    items = data["items"]
    if type(items) is not list or not items:
        raise ValueError("items must be a non-empty list")

    for index, item in enumerate(items):
        if type(item) is not dict:
            raise ValueError(f"items[{index}] must be an object")
        if not nonempty_string(item.get("product_id")):
            raise ValueError(f"Invalid items[{index}].product_id")
        if type(item.get("quantity")) is not int or item["quantity"] < 1:
            raise ValueError(f"Invalid items[{index}].quantity")
        if type(item.get("unit_price")) is not int or item["unit_price"] < 0:
            raise ValueError(f"Invalid items[{index}].unit_price")

    return data


order = {
    "order_id": "O10",
    "customer": {"id": "C05", "name": "Lan"},
    "items": [{"product_id": "P07", "quantity": 3, "unit_price": 150000}],
    "paid": False,
}

validated = validate_order(order)
print(validated["items"][0]["quantity"])  # 3
~~~

This is only an **illustrative validator**, not a full production validation library. It does not reject extra fields, does not normalize data, does not cap line count or string length, does not check whether product IDs exist, and does not address concurrent updates. Furthermore, the function returns **the input dictionary object itself**, so the caller could keep mutating the data after validation; if an untampered trusted value is needed, copy/convert it into an appropriate immutable model and control nested references.

### 8.2. Why Boolean Checking Must Be Careful in Python

In Python:

~~~python
print(isinstance(True, int))  # True
print(True == 1)              # True
~~~

Because `bool` is a subclass of `int`, checking `isinstance(value, int)` can mistakenly accept `True` as quantity 1. If the specification separates **integer quantities** from **boolean flags**, stricter checks are needed, such as `type(value) is int` in the code above, or using a schema mechanism with explicit rules.

This reminds us that **a language's type semantics** do not always match business semantics.

### 8.3. Data Types Do Not Guarantee All Logical Conditions

Even with static typing, a well-typed object can still violate:

\[
\sum_{item\in items} item.quantity \times item.unit\_price\le MaxOrderValue.
\]

This constraint requires **computation over a nested structure**. Conditions like "at least one line", "total price within limit", or "no two lines with duplicate product codes if prohibited" must be written in the specification and checked in the appropriate place.

## 9. Missing Fields, Null, Empty Values, and Zero

The following four cases can carry different meanings:

~~~json
{}
~~~

~~~json
{"phone": null}
~~~

~~~json
{"phone": ""}
~~~

~~~json
{"phone": "0"}
~~~

And for quantity:

~~~json
{"quantity": 0}
~~~

- **Missing field:** the record does not contain the key `phone` or `quantity`.
- **Null:** the key is present, but its value is represented as having no concrete value.
- **Empty string:** a type-valid string of length 0.
- **Zero:** a specific numeric value, not equivalent to null or missing.

These cases **are not equivalent by default**. A partial-update API (*PATCH*) might specify:

- **Missing field:** keep the existing value.
- **Field with `null`:** clear the value if permitted.
- **Field with a value:** set the new value, including 0 or an empty string if valid.

Simply checking `if data.get("quantity")` treats 0, `None`, and a missing key all as false, easily losing meaning.

### 9.1. Distinguish with Explicit Conditions

~~~python
payload = {"quantity": 0}

if "quantity" not in payload:
    print("No update to quantity")
elif payload["quantity"] is None:
    print("Request to clear quantity")
else:
    print("Explicit value:", payload["quantity"])  # 0
~~~

Use `data.get("field")` as a convenience only when you **deliberately** want to merge "absent" and "present with None"; do not use it if the contract needs to distinguish them.

### 9.2. SQL NULL Is Not Numeric Zero

In SQL, `NULL` typically represents unknown/no value under the DBMS model and affects three-valued logic:

~~~sql
-- Correct way to find rows with NULL email:
SELECT user_id
FROM users
WHERE email IS NULL;
~~~

Comparing `email = NULL` does not work like comparing with an ordinary string; in standard SQL, the result is UNKNOWN, not TRUE. Use `IS NULL` and `IS NOT NULL` for this purpose.

Note that SQL `NULL` and JSON `null` are not completely identical across every contract, especially when data is mapped across multiple systems.

### 9.3. Optional Does Not Mean Any Invalid Type Is Allowed

If a schema allows `postal_code: String | Null`, that does not mean `postal_code` can be the number 123, a list, or missing while still remaining valid. **Optionality of presence** (*optional property*) differs from **nullable type**.

For example, there are three distinct designs:

- **Required, non-null** field: every record must have `name: String`.
- **Required, nullable** field: must have `postal_code`, whose value is a string or null.
- **Optional** field: a record may omit `nickname` entirely; if present, its type must be valid.

Specify both **presence** and **value type** in the specification, rather than merely marking a field "nullable".

## 10. Immutability, Aliasing, and Copying Nested Structures

When a composite structure resides in memory, multiple variables can point to **the same object**. Modifying through one location can then affect another location unexpectedly.

### 10.1. Assignment Does Not Necessarily Create a Copy

~~~python
order = {"items": [{"quantity": 1}]}
alias = order

alias["items"][0]["quantity"] = 10

print(order["items"][0]["quantity"])  # 10
print(alias is order)                 # True
~~~

Both variables point to the same dictionary object. If independence is needed, determine the **copying depth**.

### 10.2. Shallow Copy vs. Deep Copy

~~~python
import copy

original = {"items": [{"quantity": 1}]}

shallow = original.copy()
deep = copy.deepcopy(original)

shallow["items"][0]["quantity"] = 5
print(original["items"][0]["quantity"])  # 5: child list is shared

deep["items"][0]["quantity"] = 8
print(original["items"][0]["quantity"])  # 5: deep copy isolates child nodes in this example
~~~

- **Shallow copy** creates a new outer container but **retains references** to the child values.
- **Deep copy** attempts to recursively copy child structures according to language and object rules.

Do not treat `deepcopy` as a "guaranteed completely safe" copy in every situation: objects holding OS resources, connections, locks, custom classes, or special references may not be copyable or should not be copied. For API data consisting solely of JSON-like types, deep copying is easier to reason about, though it still incurs time/memory cost proportional to the traversed structure.

### 10.3. Shared Mutable Default Values

A dangerous example:

~~~python
class Basket:
    def __init__(self, items=[]):
        self.items = items

a = Basket()
b = Basket()
a.items.append("P07")

print(b.items)  # ['P07']: both instances share the default list
~~~

Fix:

~~~python
class Basket:
    def __init__(self, items=None):
        self.items = [] if items is None else list(items)
~~~

Or with `dataclasses`:

~~~python
from dataclasses import dataclass, field

@dataclass
class Basket:
    items: list[str] = field(default_factory=list)
~~~

This is an issue of **identity and mutability of structures**, not merely syntax. Creating a container of the right type is not enough if objects accidentally share state.

### 10.4. Outer Immutability Does Not Mean Total Immutability

A `tuple` or `dataclass(frozen=True)` can contain lists or dictionaries. The outer container forbids reassigning positions/fields, yet does not automatically block mutations to the inner objects.

If a system needs a **deeply immutable value**, it may have to choose immutable components throughout, avoid sharing mutable references, or use a library/data model with explicit guarantees.

## 11. Traversing and Transforming Nested Data

A good data model is not only easy to store; it also makes **data-processing algorithms** clear. For an order with an `items` list, common operations include summing, filtering by condition, transforming each line, or traversing every node in a document.

### 11.1. Example Summing a List of Records

~~~python
def total_vnd(order: dict) -> int:
    # Precondition: order has been validated per the lesson schema.
    return sum(
        item["quantity"] * item["unit_price"]
        for item in order["items"]
    )


order = {
    "order_id": "O10",
    "items": [
        {"product_id": "P07", "quantity": 3, "unit_price": 150_000},
        {"product_id": "P21", "quantity": 1, "unit_price": 70_000},
    ],
}

print(total_vnd(order))  # 520000
~~~

With \(n\) line items, if field access and machine integer multiplication/addition are treated as constant-time operations, time is \(\Theta(n)\) and auxiliary loop memory can be \(O(1)\). For multi-word big integers, multiplication/addition cost grows with bit length; this is a **computational model assumption**, not an absolute guarantee across all runtimes.

**Important:** the function assumes the data has already been validated. If `quantity` is a string, negative, `items` is not a list, or a field is missing, behavior will not satisfy the intended contract. Passing the right **outer shape** does not guarantee child values are valid.

### 11.2. Filtering and Mapping

Example retrieving only product IDs for items with quantity at least 2:

~~~python
def products_with_quantity_at_least_2(order: dict) -> list[str]:
    return [
        item["product_id"]
        for item in order["items"]
        if item["quantity"] >= 2
    ]
~~~

With valid data, each line is checked once. If there are \(n\) line items and \(k\) matching lines:

- Time is \(O(n)\) in the number of lines, excluding string creation or complex key handling costs.
- The result list contains \(k\) codes, requiring \(O(k)\) space for the corresponding references or data.
- A record model with clearly named fields makes code easier to read than a tuple where one must remember `item[1]` is quantity and `item[0]` is product_id.

### 11.3. Traversing Structures of Unknown Shape

A JSON document can contain objects, arrays, or scalars at many levels. To count the number of **nodes** in a JSON value tree, we can define:

\[
size(v)=
\begin{cases}
1,&v\text{ is a scalar/null node},\\
1+\sum_i size(v_i),&v\text{ is an array or object}.
\end{cases}
\]

Each container counts as one node, and each child element/value is counted recursively. For objects, **keys are not counted as separate nodes** under this convention; if you want to count keys too, define a different size metric.

~~~python
def count_nodes_json(value) -> int:
    if isinstance(value, dict):
        return 1 + sum(count_nodes_json(v) for v in value.values())
    if isinstance(value, list):
        return 1 + sum(count_nodes_json(v) for v in value)
    return 1


document = {
    "a": 1,
    "b": [True, None],
}
print(count_nodes_json(document))  # 5
~~~

The nodes are: root object, value 1, array, true, null — **5 nodes in total**, matching the printed output. Agree on **the counting convention** before checking formulas or solutions; for instance, do not confuse key/field count with value-node count.

For a JSON tree with \(N\) nodes and maximum depth \(d\), an algorithm visiting each node once takes \(O(N)\) time under a constant-cost access/control model; the recursion stack uses \(O(d)\) auxiliary space, excluding generator and counter-integer overhead. For extremely deep data, recursive calls in Python can hit the recursion stack limit; an explicit stack or an upfront depth limit check can be used.

### 11.4. When References or Cycles Exist

JSON as a data-exchange syntax is a value tree; however, a Python object graph can have **shared references** or **cycles**:

~~~python
a: list = []
a.append(a)  # a[0] points back to a itself
~~~

Running the recursive function above on `a` loops infinitely at the logical level and typically raises a recursion depth error at runtime. An algorithm traversing an **object graph** may need a `visited` set based on object identity, along with a rule specifying whether to "count each object once" or "count each occurrence of a reference". Those two rules give different results when references are shared.

Therefore, "nested data" may describe a **value tree** or an **object graph**, depending on the storage model. Do not automatically assume every structure can be traversed like an acyclic tree.

## 12. Choosing How to Model: Embed, Reference, or Split Tables?

The same "order has many line items" relationship has at least three common storage approaches:

1. Embed the list of line items directly inside an order document.
2. Store reference IDs pointing to separate records.
3. Use relational tables `orders` and `order_items` with foreign keys.

No single approach is best for all systems; the choice depends on **consistency, size, queries, and data lifecycle**.

### 12.1. Embedding Child Records

~~~json
{
  "order_id": "O10",
  "items": [
    {"product_id": "P07", "quantity": 3},
    {"product_id": "P21", "quantity": 1}
  ]
}
~~~

**Suitable when:** child data is usually read together with parent data, size is bounded, and its lifecycle depends on the parent.

**Trade-offs:** updating a single element may require operating on a larger document depending on the storage system; repeated copying can cause redundancy; overly large documents can exceed storage or network limits.

### 12.2. Referencing Independent Records

~~~json
{
  "order_id": "O10",
  "customer_id": "C05",
  "item_ids": ["L01", "L02"]
}
~~~

**Suitable when:** child records need independent lifecycles, are referenced from multiple places, or are updated frequently.

**Trade-offs:** requires fetching additional data, ensuring valid references, and deciding behavior when a source object is modified or deleted.

### 12.3. Normalization in a Relational Model

The `orders` table stores orders, `order_items` stores individual lines, and foreign keys enforce the relationship. When reconstructing a nested response, the application executes queries and **groups** lines by `order_id`.

This separates data kinds and leverages relational constraints, but can incur JOIN costs, multiple queries, and reconstruction logic. A poor query strategy can create the **N+1 queries** problem: fetching \(N\) orders and then sending a separate query for each order's lines, causing many round-trips. A JOIN query or batch fetch can be used when appropriate.

### 12.4. Decision Comparison Table

| Design Question | Favors Embedding | Favors Referencing / Table Splitting |
|---|---|---|
| Is child data read together with parent? | Frequently | Infrequently |
| Does child data have an independent lifecycle? | Rarely | Yes |
| Do multiple entities reference the same data? | Rarely | Frequently |
| Can the child list grow extremely large? | Needs tight bounds | Easier to split/paginate |
| Need relational updates/constraint checks? | Depends on storage capabilities | Relational DBs provide many tools |
| Need a historical snapshot at transaction time? | Embedding a copy can fit | Requires versioning/snapshot rules |

Do not choose merely because "JSON is modern" or "SQL is standard". **Actual semantics and operations** are the basis for choosing a model.

## 13. Schema Evolution Over Time

Data rarely stands still. Version 1 of an application only has `name`; a later version adds `nickname` or `locale`. When a schema changes, old and new programs may coexist during deployment.

### 13.1. Which Changes Are Usually Safer?

| Change | Risk |
|---|---|
| Adding an optional field with a clearly defined default | Usually easier to keep compatible if the receiver allows unknown fields |
| Renaming a required field | Old receivers may fail to find the field |
| Changing `quantity` type from integer to string | Receivers may miscalculate or reject it |
| Swapping tuple order `(lat, lon)` to `(lon, lat)` | Dangerous: type remains valid while meaning is inverted |
| Changing `null` to missing field or vice versa | Can alter update and validation logic |
| Adding a new enum value | Receivers with exhaustive switches may fail to handle it |
| Changing currency or time units | Can cause business bugs even while data still decodes |

"Adding an optional field" **is not automatically compatible** if an older receiver rejects all unknown fields. Compatibility depends on the parser contract, validation, and deployed systems.

### 13.2. Versioning and Data Migration

Several options:

- Attach a `schema_version` field and define converters from older versions to newer versions.
- Give new fields clear default values when **missing** in old data.
- Maintain a period of **reading both versions** before dropping the old format.
- Perform database migrations with appropriate verification and rollback capabilities.
- Test legacy data edge cases: missing fields, null, old enum values, altered relationships.

Example of a convertible record:

~~~python
def migrate_profile(record: dict) -> dict:
    version = record.get("schema_version", 1)

    if version == 1:
        return {
            "schema_version": 2,
            "name": record["name"],
            "nickname": None,  # rule: old version had no nickname
        }

    if version == 2:
        return dict(record)

    raise ValueError("Unsupported schema version")
~~~

This code only illustrates **separating the migration step**; it does not yet validate name, types, extra fields, null values, or other data rules. Crucially, conversion must not silently guess meaning when old data lacks information.

### 13.3. Why Records Are Easier to Extend Than Positional Tuples in APIs

With a record:

~~~json
{"latitude": 10.5, "longitude": 106.7}
~~~

adding `altitude` can be expressed as a newly named field, and old receivers can ignore it if the contract allows. With a tuple:

~~~json
[10.5, 106.7]
~~~

adding a third element produces:

~~~json
[10.5, 106.7, 42]
~~~

A receiver unpacking exactly 2 elements may crash; a receiver that does not check length may silently drop the new data. Both approaches need **versioning conventions**, yet named records usually make evolution less ambiguous.

## 14. Data Shape Affects Algorithmic and Memory Cost

A data design can be very readable yet poorly suited for an operation executed millions of times. When evaluating, distinguish **data semantics**, **memory layout**, **storage method**, and **model cost**.

### 14.1. Access Cost by Structure Type

| Operation | Typical Cost Model | Conditions |
|---|---|---|
| Access `tuple[i]` or `list[i]` | \(O(1)\) | Valid index, array access in RAM |
| Access `record.field` on fixed-layout object | Typically \(O(1)\) | Fixed-field access model |
| Access `dict[key]` | Expected \(O(1)\) | Appropriate hash model, key hash/compare cost considered |
| Iterate a `list` of length \(n\) | \(\Theta(n)\) | Constant-cost processing per element |
| Find record by key in an \(n\)-element list | \(O(n)\) worst case | No secondary index |
| Find record via `id -> record` map | Expected \(O(1)\) for RAM lookup | Requires building map, managing updates and collisions |
| Traverse tree document with \(N\) nodes | \(O(N)\) | Each node processed once |
| Deep copy value tree with \(N\) nodes | Typically \(O(N)\) | Excluding custom copy logic and long scalar payloads |
| Encode/decode \(B\)-byte JSON | Typically expected/linear in \(B\) | Depends on parser, depth, checks, and allocation |

**Do not equate** the number of access operations with the number of bytes read. Retrieving a field holding a long string may be cheap if only a reference is taken; **encoding or copying** that string's contents still processes many bytes.

### 14.2. Width and Depth Create Different Risks

Consider two documents:

- A: an array containing one million numbers.
- B: a chain of records nested tens of thousands of levels deep.

Both can be large, yet A primarily incurs **total element and memory cost**, whereas B specifically creates **recursion depth and parser limit** risks. When reading data from untrusted sources, consider limits on:

- Payload size in bytes.
- Nesting structure depth.
- Number of array elements and object properties.
- String/key length.
- Number of objects allocated during decoding.
- Time spent decoding and validating.

A logically correct validator can still suffer **resource exhaustion** if overly large or deep structures are permitted. Such limits belong in the API input specification, not solely in library defaults.

### 14.3. Array of Structures (AoS) vs. Structure of Arrays (SoA)

Two ways to store the same set of points in RAM:

**AoS — list of records:**

~~~python
points_aos = [
    {"x": 1.0, "y": 2.0},
    {"x": 3.0, "y": 4.0},
    {"x": 5.0, "y": 6.0},
]
~~~

**SoA — record of columns/lists:**

~~~python
points_soa = {
    "x": [1.0, 3.0, 5.0],
    "y": [2.0, 4.0, 6.0],
}
~~~

Both can represent the same points, **provided** the invariant `len(x) == len(y)` holds and elements at the same index belong to the same point.

- AoS is convenient for working with **one complete point**: each record holds that point's `x` and `y`.
- SoA can be advantageous when **processing one field across many points** and using contiguous numeric arrays, SIMD, or columnar processing in systems that support them.

However, a Python example using ordinary `dict` and `list` **does not guarantee** SIMD-friendly memory layout; SoA benefits depend on libraries, hardware, and numeric representations. The main takeaway is that **the same logical model can have different physical layouts and performance**.

### 14.4. Repeated Data and Storage Cost

Suppose there are one million orders, each embedding the full customer profile. If the same customer places thousands of orders, embedding frequently changing data can repeat a huge number of bytes.

Conversely, storing only `customer_id` reduces duplication, yet reading an order requires fetching customer details separately. Sometimes a product intentionally stores both **a reference ID** and **a snapshot of shipping details** because it needs to know the data at order creation time.

Analysis must answer: which data is **current truth**, which data is **immutable history**, which data must update together, and which data is usually queried together.

## 15. Process for Choosing a Data Model for a Problem

You can apply the following process when designing an API, a function, or a dataset:

1. **Identify entities and values:** order, line item, customer, coordinates, status, etc.
2. **Extract scalar attributes:** types, units, valid domains, rounding rules, and precision.
3. **Distinguish names from positions:** fields with distinct names suit records; a few components in fixed positions may suit tuples.
4. **Determine cardinalities:** a single child record, a list of many records, a set of unique values, or a key-indexed map?
5. **Define relationships and lifecycles:** child owned by parent, reference to another entity, or snapshot data?
6. **Write the schema:** required, optional, nullable fields, types, boundary values, cross-field rules.
7. **Examine primary operations:** lookup by ID, read whole record, iterate all elements, filter by attribute, update individual lines?
8. **Choose representation and storage:** JSON object/array, Python class, relational tables, nested documents, indexes.
9. **Consider schema lifecycle:** adding new fields, version compatibility, legacy data, deletion/reference change policies.
10. **Check resources and security:** byte/depth limits, trusted data sources, authorization, and sensitive data.
11. **Write schema-driven tests:** missing fields, null, wrong types, empty strings, negative numbers, empty lists, deeply nested structures, and legacy data.

### 15.1. Example: Choosing a Model for Geocoding Results

A service returns geographic coordinates. Two designs:

~~~json
[10.5, 106.7]
~~~

~~~json
{"latitude": 10.5, "longitude": 106.7}
~~~

If the protocol is internal, the two components are always fixed, and a tight contract exists, a tuple/array can be concise. If it is a public API for multiple teams, a named record avoids swapping order and makes it easy to add fields like `accuracy_meters`.

In both forms, specify:

- Units and coordinate system (e.g., degrees in WGS84 if that is the contract).
- Valid latitude/longitude ranges.
- Missing values, null, or errors when geolocation fails.
- Precision of the results.
- Rounding/normalization rules and legacy-version data.

Merely changing square brackets to curly braces **does not solve** these issues.

### 15.2. Example: Choosing a Model for Function Results

A function analyzing a line of text returns both word count and character count:

~~~python
def analyze_text(text: str) -> tuple[int, int]:
    return len(text.split()), len(text)
~~~

A two-element tuple is concise when the caller unpacks immediately:

~~~python
word_count, codepoint_count = analyze_text("Hello")
~~~

However, in a larger API, if results will expand to include UTF-8 byte count, sentence count, or other statistics, a record:

~~~python
{
    "word_count": 2,
    "codepoint_count": 8,
    "utf8_byte_count": 9
}
~~~

expresses each attribute more clearly. The numbers in the example depend on word-splitting and Unicode conventions; do not call code point count or byte count "user-perceived character count" without defining the criterion.

### 15.3. Dividing Validation Responsibilities

In a layered application, checks can live at:

- **API ingestion layer:** validating syntax, types, sizes, required fields.
- **Business layer:** checking cross-field rules, order status, execution permissions.
- **Storage layer:** key constraints, uniqueness, foreign keys, integrity checks, and transactions.

Not every rule needs to be checked only once at the start of a flow. For instance, stock quantity can change between the API check and the database write; critical constraints must be enforced **at update time within an appropriate transaction**.

## 16. Common Modeling Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Treating every value as a simple scalar | Overlooks long strings, exact money, or value domains | State abstraction level, type, and unit |
| Using tuples without documenting order | Confuses latitude/longitude or year/month/day | Create a named type/record or explicit positional contract |
| Treating any `dict` as a valid record | Missing fields, wrong types, or out-of-domain values | Validate schema and invariants |
| Confusing records with arbitrary maps | Assumes fixed keys when the map is dynamic | Specify fixed schema vs. dynamic mapping |
| Confusing Python tuples with SQL tuples | Misunderstands order and schema semantics | Rely on each model's definition |
| Treating every array as a homogeneous list | Fails to catch invalid mixed-type arrays | Specify element types and cardinality |
| Equating missing fields with null | PATCH accidentally deletes or retains wrong data | Check presence and value separately |
| Equating 0 with empty data | Loses information when quantity/price is 0 | Compare by type and semantics |
| Trusting `TypedDict` to validate JSON | Invalid data crosses trust boundaries | Add runtime validation |
| Trusting `frozen=True` as deep immutability | Child lists can still be mutated | Choose immutable components or copy properly |
| Shallow copying while thinking everything is isolated | Modifying child record affects the original | Use deep copy or reconstruct deliberately |
| Using a mutable default list in parameters | Calls share the same list | Create a fresh list on each call |
| Recursing on cyclic data | Infinite traversal or stack overflow | Define graph model and `visited` rules |
| Traversing arbitrarily deep documents without limits | Resource exhaustion or parser failure | Enforce depth/size limits |
| Counting only record count, ignoring byte length | Underestimates decoding/transmission cost | Track \(N\), \(B\), depth, and key sizes |
| Embedding frequently changing records in many places | Inconsistent updates | Use references or snapshot/version policies |
| Converting tuples to JSON expecting tuples back | Receiver gets a list/array | Specify schema and explicit conversions |
| Assuming SQL rows have an inherent order | Displayed order shifts unpredictably | Use a position column and `ORDER BY` |
| Adding fields without considering old clients | Clients reject or misdecode payloads | Version APIs and run compatibility tests |

## 17. Practice Exercises with Guided Solutions

The exercises below require identifying **data shapes** and interpreting **their meanings**, rather than merely recalling type names. When solving, state assumptions about the schema, validity conditions, and what the system must perform.

### Exercise 1 — Classifying Data

Given the following values:

~~~python
a = 7
b = "P07"
c = (2026, 12, 1)
d = {"name": "Lan", "age": 20}
e = [{"name": "Lan"}, {"name": "Minh"}]
f = {"tags": ["new", "sale"], "profile": {"active": True}}
~~~

**Task:** Identify the scalar, tuple, record, and nested structure values.

**Guided solution:** `a` and `b` are scalars at the model level; `c` is a three-component positional tuple; `d` is a record with named fields; `e` is a list of records, hence a nested structure; `f` is a record containing a list and a child record, so it is also a nested structure. Even though `b` is a multi-character string, at the product-code schema level it can be treated as a scalar.

### Exercise 2 — Tuple Order and Clarity

An API returns:

~~~json
[10.5, 106.7]
~~~

Client A interprets it as `[latitude, longitude]`, while Client B interprets it as `[longitude, latitude]`.

**Task:** Why is checking "array of two floats" insufficient? Propose a less ambiguous format.

**Guided solution:** Both clients receive data with valid **shape**, yet interpret the **meaning of each position** differently. Switch to a record:

~~~json
{"latitude": 10.5, "longitude": 106.7}
~~~

Even then, specify units, coordinate system, and value domains, not just field names.

### Exercise 3 — Schema Does Not Automatically Validate Quantity

Given the record:

~~~json
{"product_id": "P07", "quantity": -2, "unit_price": 10000}
~~~

**Task:** Does the record match the shape of `OrderItem`? Is it business-valid if quantity must be at least 1?

**Guided solution:** The record has three fields with valid basic types (string, number, number), yet `quantity=-2` violates the domain condition `quantity>=1`. Checking **schema shape** and **business constraints** are two related yet distinct steps.

### Exercise 4 — Missing Field or Null?

A `PATCH` API allows updating a nickname; the specification requires:

- Omitting `nickname`: no change.
- Sending `nickname: null`: clear the nickname.
- Sending `nickname: "Lan"`: set the value to "Lan".

**Task:** Why is simply checking `payload.get("nickname") is None` wrong?

**Guided solution:** `get` returns `None` by default both when the key is missing **and** when the key is present with value `None`. Because the two cases carry different meanings, use `"nickname" in payload` before inspecting the value. Check in order: missing key, then `is None`, then string type/length checks.

### Exercise 5 — Non-Empty Lists and Empty Lists

An order has an `items` field representing a list of line items. The specification requires "at least one line item and each line item has quantity at least 1".

**Task:** Write the basic logical condition and explain why checking "every line item is valid" is insufficient.

**Guided solution:** For list \(L\):

\[
|L|\ge1
\quad\land\quad
\forall item\in L,\ item.quantity\ge1.
\]

Using only `all(item["quantity"] >= 1 for item in items)` returns `True` when `items=[]` because universal quantification holds vacuously over an empty set. Combine it with the **non-empty** condition.

### Exercise 6 — Immutable Tuple with Mutable Element

~~~python
x = ([1, 2], "A")
x[0].append(3)
~~~

**Task:** Can the code above execute? Is `x` still immutable?

**Guided solution:** Yes, it executes: `tuple` forbids reassigning slots, but the element at index 0 is a mutable list. The result becomes `([1,2,3], "A")`. Container immutability **is not deep immutability**.

### Exercise 7 — Does Shallow Copy Isolate Child Data?

~~~python
original = {"items": [{"quantity": 1}]}
copy_1 = original.copy()
copy_1["items"][0]["quantity"] = 4
~~~

**Task:** What is `original["items"][0]["quantity"]`? Propose ways to avoid sharing.

**Guided solution:** It equals `4` because a shallow copy still references the child list and child record. One can use `copy.deepcopy` for JSON-like structures within an appropriate scope, or deliberately construct a fresh copy (e.g., recreating the list and each record), taking performance into account.

### Exercise 8 — Mutable Default Parameter Bug

~~~python
def collect(x, values=[]):
    values.append(x)
    return values

print(collect(1))
print(collect(2))
~~~

**Task:** What do the two calls return? Fix it so every call omitting `values` receives a new list.

**Guided solution:** The first call returns `[1]`, the second returns `[1,2]` because both share the same default list. Fix:

~~~python
def collect(x, values=None):
    if values is None:
        values = []
    values.append(x)
    return values
~~~

If the function must guarantee not mutating a list passed by the caller, make a separate copy and document a different contract from the code above.

### Exercise 9 — Does JSON Preserve Tuples?

~~~python
import json

before = (1, "A")
after = json.loads(json.dumps(before))
~~~

**Task:** What is the type of `after`? What does checking `before == after` evaluate to?

**Guided solution:** `after` is a `list` containing `[1, "A"]`; JSON arrays have no tuple type tag. In Python, `(1, "A") == [1, "A"]` is `False` because the container types differ. To preserve tuple semantics, convert according to the schema after decoding, along with checking length, types, and positions.

### Exercise 10 — Summing Over a List of Records

Given:

~~~json
{
  "items": [
    {"quantity": 2, "unit_price": 50000},
    {"quantity": 3, "unit_price": 20000}
  ]
}
~~~

**Task:** Compute the total amount; identify the structure at each level and the number of passes needed to process all line items.

**Guided solution:** The outer record has an `items` field which is a list, each element being a record containing two scalars. Total:

\[
2\times50000+3\times20000=160000\text{ VND}.
\]

There are 2 lines; in general for \(n\) lines, a single pass uses \(n\) multiplications and roughly \(n\) additions under a machine-integer addition model. Time is \(\Theta(n)\), with \(O(1)\) auxiliary space possible.

### Exercise 11 — Tree Structure and Traversal Cost

Suppose the document is:

~~~json
{"a": 1, "b": [true, null]}
~~~

Convention: **every object, array, and scalar/null value counts as one node; object keys do not count as nodes**.

**Task:** How many nodes are there, and what is the document's depth under the convention that the root is at depth 0?

**Guided solution:** There are **5 nodes**: root object, scalar 1, array, scalar true, null. Maximum depth is **2**: root object at level 0, array at level 1, elements inside the array at level 2. A recursive algorithm visiting each node once performs \(O(N)\) work and uses \(O(d)\) stack space by depth under standard assumptions.

### Exercise 12 — From Nested JSON to Relational Tables

An order has `order_id="O10"` and three ordered line items.

**Task:** Suggest two SQL tables and how to reconstruct the exact line-item order in an API.

**Guided solution:** Table `orders(order_id, ...)` with primary key `order_id`; table `order_items(order_id, line_no, product_id, quantity, ...)` with composite key `(order_id,line_no)` and foreign key `order_id`. When reading, query the order's lines with `ORDER BY line_no`, then construct the list of records. Never rely on SQL row order without `ORDER BY`.

### Exercise 13 — Schema Versioning

API v1 returns:

~~~json
{"name": "Lan"}
~~~

API v2 adds a nullable `nickname` field:

~~~json
{"name": "Lan", "nickname": null}
~~~

**Task:** Why might data migration or conversion be needed? Does adding a new field guarantee compatibility with all older clients?

**Guided solution:** Record v1 **is missing** `nickname` while v2 includes the field with value null; receivers must define how to interpret legacy data. If older clients reject unknown fields, adding a field can break compatibility. One can specify versions, defaults, allow/avoid extra fields, or provide adapters between the two forms.

### Exercise 14 — Array of Objects vs. Object of Arrays

There are \(n\) points, each with `x` and `y`. Two representations: `[{"x":..,"y":..}, ...]` and `{"x":[...], "y":[...]}`.

**Task:** State one advantage, one constraint, and one risk of each form.

**Guided solution:** AoS keeps all fields of a point together; SoA is convenient for columnar processing and can fit contiguous numeric array layouts. SoA requires the invariant that both arrays have the same length and matching indices describe the same point. AoS can incur overhead from many objects when using dictionaries; actual performance depends on the runtime and libraries rather than syntax alone.

### Exercise 15 — Record or Arbitrary Map?

A structure is used to count word occurrences:

~~~python
counts = {"red": 5, "blue": 2, "green": 1}
~~~

**Task:** Why is calling this a **map** more appropriate than treating it as a record with a schema containing exactly three fields `red`, `blue`, `green`?

**Guided solution:** The set of keys varies with the input text; this is a dynamic **word -> count** mapping. A fixed-schema record has a field list determined by the object type; here there is no reason to assume only three words exist. One can use `dict[str,int]` with the invariant that counts are non-negative.

### Exercise 16 — Cyclic Data

~~~python
node = {}
node["next"] = node
~~~

**Task:** Why should you not use naive recursion to traverse until reaching scalar values? Can this structure be directly serialized using standard JSON?

**Guided solution:** `node["next"]` references `node` itself, so recursive traversal without visited detection can loop infinitely. Standard JSON cannot directly represent reference cycles. A custom representation scheme is needed, such as converting links to node IDs plus a node list, or breaking cycles depending on the contract.

## 18. Summary and Checklist

Keep four questions in mind when choosing a data model:

1. **What components does the value have?** A scalar, a record of named fields, an ordered tuple, or a multi-level structure?
2. **What is the meaning of each component?** Field name, position, unit, identifying key, required field, optional field?
3. **What constraints must hold?** Scalar domain, list length, array homogeneity, valid references, missing/null values, cross-field invariants?
4. **How will the data be used and transformed?** Queries, traversals, updates, sharing, storage, network exchange, version upgrades, and concurrency?

Practical checklist:

- [ ] Clearly defined **scalars**, units, and value bounds?
- [ ] Fields with distinct names and independent meanings represented as **records** where appropriate?
- [ ] Positional tuples explicitly documented with **order, element count, and per-position types**?
- [ ] Distinguished **fixed-schema records** from **dynamic-key maps**?
- [ ] Lists/sets/maps given rules for **ordering, cardinality, and uniqueness**?
- [ ] Nested data has controlled **depth, size, and validity constraints**?
- [ ] Distinguished **absent fields**, **null**, **empty**, and **value 0**?
- [ ] Validated **schema and cross-field invariants** before passing data into business logic?
- [ ] Considered **aliasing**, shallow/deep copying, and immutability when data can change?
- [ ] Clarified **type mapping, numeric precision, and ordering** when exchanging between Python, JSON, and SQL?
- [ ] Defined a **`visited` policy** in traversal algorithms if references or cycles exist?
- [ ] Aligned embedding/referencing design with **read patterns, update patterns, history, and integrity**?
- [ ] Equipped schemas with handling for **new/old versions** and compatibility tests?
- [ ] Accounted for **element count \(N\), byte size \(B\), depth \(d\), query count, and output data** when analyzing performance?

**Conclusion:** Scalars, records, tuples, and nested structures are ways of organizing data meaning at different levels. Scalars provide basic values; records use field names; tuples use positions; nested structures combine them into models for complex objects. Choosing the right representation makes algorithms easier to understand and prove, reduces data-exchange bugs, protects integrity, and provides a foundation for analyzing costs in memory, networks, and databases. **Data with the right shape is only the starting point; data must also have the right type, domain, relationships, and problem semantics.**
