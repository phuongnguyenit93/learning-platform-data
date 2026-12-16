# Scalar Values, Records, Lists, Sets, and Maps

## Learning Objectives

After this lesson, you will be able to:

- Choose a representation that fits the meaning and operations on the data.
- Distinguish between scalar values, records, lists, sets, and maps.
- State clear rules regarding types, uniqueness, ordering, missing values, and mutability.
- Organize data so that processing is easy to test, limits mutable state, and has opportunities to leverage memory locality.

## 1. Data Representation Is Part of Design

A program typically does three things: receive data, transform data, and produce output. How data is represented directly affects all three. Choosing the wrong structure can force code to constantly check special cases, synchronize multiple variables, or perform linear searches when fast lookups are needed.

Consider an order. We need to store the order ID, line items, order tags, and product information. There are several ways to represent this:

- A single string containing all the information would be hard to parse and validate.
- A list of line items preserves order and allows multiple identical lines.
- A set fits tags if each tag only needs to appear once.
- A map from product ID to product supports lookup by ID.
- A record clearly describes the fields belonging to an order or a product.

No single structure is best for every case. A good structure is one that accurately expresses the domain rules and efficiently supports the operations the program actually needs.

In Data-Oriented Programming (DOP) thinking, we treat data representation as an explicit contract. This contract should answer:

1. What type does a value belong to, and what is its valid domain of values?
2. Which fields are always present, and which ones can be missing?
3. Is order meaningful?
4. Are duplicate elements allowed?
5. Is data identified by position, by key, or by a dedicated ID?
6. Who is allowed to mutate the data, and when?

When these rules are expressed in the data structure, the processing logic can be simpler and rely less on implicit assumptions.

## 2. Scalar Values

A scalar value represents a single independent piece of information, such as:

| Kind | Example | Common Meaning |
|---|---|---|
| Integer | 42, -3 | Quantity, age, retry count |
| Floating-point | 0.75 | Ratio, coordinates, measured quantity |
| Boolean | True, False | True/false state |
| String | SKU-104 | Name, code, text content |
| Enumerated value | pending | A state within a defined set of states |

Scalar values are appropriate when the information has a single clear meaning and does not need to be split into subfields. An identifier can be represented as a string; a quantity can be an integer; a status can be a value from a known set of choices.

### 2.1. Choosing Types by Meaning

Do not choose a type just because it is convenient for an immediate calculation. Choose the type that expresses the true meaning:

- Use an integer for item counts if fractional parts are impossible.
- Use a Boolean for a condition with only two states.
- Use a string or a dedicated identifier type for codes, even when the code consists only of digits. The code `00127` may need to preserve leading zeros and carries no arithmetic meaning.
- For currency, consider storing the count of the smallest unit as an integer—for example, 12,500 VND as `12500` units by application convention. If using decimals, choose an appropriate exact decimal type instead of defaulting to binary floating-point.

For example, calculating currency with integers:

~~~python
unit_price_vnd = 125_000
quantity = 3
total_vnd = unit_price_vnd * quantity
~~~

Here, the integer type matches the rule that monetary amounts are stored in whole VND units. If the system supports fractional currency units, the contract must specify precision and rounding behavior.

### 2.2. Missing Values, None, and Default Values

The following three situations can carry different meanings:

- Field omitted: the sender did not provide the information.
- Field set to `null`/`None`: the sender explicitly indicated there is currently no value.
- Field set to a default value such as `0`, `False`, or an empty string: this is a concrete value.

For example, `quantity = 0` means the quantity is zero; `quantity = None` may mean the quantity has not been determined yet. Do not use `0` to represent "unknown" if the business logic distinguishes between these two cases.

When receiving data from an API or file, clearly define which fields are required, which are optional, and what `null` means. Validating data at the input boundary helps internal processing operate with more stable assumptions.

## 3. Records

A record groups multiple named fields into a structured unit. The fields usually describe different aspects of the same object or event.

Example of a product:

~~~python
product = {
    "product_id": "P-102",
    "name": "Bàn phím",
    "price_vnd": 450_000,
    "is_active": True,
}
~~~

This is a record represented as a mapping in Python. Naming fields helps readers understand the meaning of each value. In a larger program, a dataclass or record type can be used to declare the structure more explicitly:

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class Product:
    product_id: str
    name: str
    price_vnd: int
    is_active: bool
~~~

`frozen=True` prevents the record's attributes from being reassigned after creation. This is useful when you want the input data of a calculation to remain stable. It does not automatically make any nested objects immutable, so nested fields must also use appropriate types.

### 3.1. When Should You Use a Record?

Use a record when:

- Multiple values together describe a single entity or event.
- Each value has its own name and role.
- Readers need to clearly know which fields belong to the object.
- Functions frequently accept or return that group of fields together.

For example, a 2D coordinate can be a record with `x` and `y`; a transaction can include transaction ID, timestamp, amount, and status.

A good record has just enough structure. If a record has dozens of unrelated fields, consider splitting it into meaningful groups. Conversely, there is no need to create a new type for every temporary pair of values if a simpler structure is already clear enough.

### 3.2. Record Contracts

Beyond field names and types, a contract should describe invariants. For example:

- `product_id` must not be empty.
- `price_vnd` must be non-negative.
- `is_active` only takes true or false.
- `created_at` must include a time zone or follow a consistent time convention.

Invariants can be checked when creating the record:

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class OrderLine:
    sku: str
    quantity: int
    unit_price_vnd: int

    def __post_init__(self):
        if not self.sku:
            raise ValueError("sku không được rỗng")
        if self.quantity <= 0:
            raise ValueError("quantity phải lớn hơn 0")
        if self.unit_price_vnd < 0:
            raise ValueError("unit_price_vnd không được âm")
~~~

Checking at the data-creation boundary saves downstream functions from repeating the same set of conditions. In a real system, clearly decide whether errors are raised to the caller, logged, or converted into validation results.

## 4. Lists

A list is an ordered sequence of elements. A list can contain duplicate elements and usually allows adding, removing, or replacing elements.

~~~python
steps = ["nhận đơn", "xác nhận", "đóng gói", "giao hàng"]
recent_scores = [8, 9, 8, 10]
~~~

A list is suitable when:

- Element order is meaningful.
- Multiple identical elements may exist.
- The program needs to iterate sequentially or access by position.
- The number of elements can change over time.

For example, line items in an order form a list because display order may matter and the same SKU can appear on multiple lines with different notes or prices.

### 4.1. Common Operations and Costs

For a common dynamic-array-backed list:

- Indexing by position typically costs O(1).
- Scanning the whole list or searching for an element typically costs O(n).
- Appending to the end typically costs amortized O(1).
- Inserting or removing in the middle usually requires shifting elements, costing O(n).

This describes typical complexity, not a guarantee across every language or implementation. When performance matters, inspect the specific structure provided by your language.

### 4.2. Preserving Order and Controlling Mutation

Do not use a list position as a long-lived identifier if the list can be sorted, inserted into, or deleted from. Index 2 may point to a different element after the list changes. Use a stable identifier if you need to refer to the same entity.

Lists can be mutated in place. If multiple processing parts hold a reference to the same list, one place modifying the list can cause another to observe an unexpected new state. To reduce side effects, you can:

- Pass lists as read-only by convention.
- Create a new result list instead of mutating the input.
- Use a tuple or immutable type when order is fixed and updates are unnecessary.
- Limit where data ownership and mutation are allowed.

Example of creating a new result:

~~~python
def active_products(products):
    return [product for product in products if product.is_active]
~~~

This function does not remove products from the input list; it produces a separate result list.

## 5. Sets

A set stores unique elements. Two elements are considered duplicates according to the data type's equality rules; a set keeps only one representative per equivalent value.

~~~python
required_permissions = {"read", "write", "export"}
visited_ids = {101, 102, 105}
~~~

A set is appropriate when uniqueness is part of the data's meaning, such as:

- A collection of already-processed IDs to avoid duplicate processing.
- Permissions held by a role.
- Tags attached to an article, where order does not matter.
- Collections of elements requiring intersection, union, or difference comparisons.

### 5.1. Membership Checks

With hash-table-based sets, checking whether an element exists typically has O(1) average cost. When repeated checks are needed, moving values into a set can be more efficient than searching a list:

~~~python
processed_ids = {101, 102, 105}

if 102 in processed_ids:
    print("Đã xử lý")
~~~

Average complexity depends on hash function quality and collision handling. Do not treat O(1) as an absolute guarantee in every case.

### 5.2. Sets Do Not Replace Lists

Sets do not express business ordering. If you need to preserve first-appearance order while removing duplicates, you can combine a list with a helper set for checking:

~~~python
def unique_in_order(values):
    seen = set()
    result = []
    for value in values:
        if value not in seen:
            seen.add(value)
            result.append(value)
    return result

print(unique_in_order(["a", "b", "a", "c", "b"]))
# ["a", "b", "c"]
~~~

Here, `result` preserves order; `seen` handles duplicate checks. The two structures have distinct roles and must be updated together in the same operation.

Elements of a hash-based set must have stable hashing and equality rules while stored in the set. In Python, mutable types such as `list` and `dict` cannot be elements of a `set`; strings, integers, and tuples of hashable elements are commonly usable.

## 6. Maps

A map (also called a dictionary or associative array) associates each key with a value. Keys must be unique within the same map. Multiple keys can point to equal values.

~~~python
stock_by_sku = {
    "KB-01": 12,
    "MS-02": 7,
    "HD-03": 0,
}
~~~

A map is appropriate when the primary question is "given this key, what is the corresponding value?". For example:

- User ID → user profile.
- Product ID → product details.
- Configuration name → configuration value.
- Error code → explanatory message.

### 6.1. Key Lookups

With hash-table-based maps, lookups, insertions, and deletions typically have O(1) average cost. Using a list to search for an ID among thousands of records may require scanning many elements:

~~~python
product_by_id = {
    "P-101": {"name": "Bàn phím", "price_vnd": 450_000},
    "P-102": {"name": "Chuột", "price_vnd": 180_000},
}

product = product_by_id.get("P-102")
if product is not None:
    print(product["name"])
~~~

The `get` method handles missing keys without raising a lookup error. However, distinguish between "key absent" and "key present with value `None`" if `None` is a valid value in the data domain.

### 6.2. Choosing Stable Keys

Keys should have clear meaning and stability. An identifier is usually better than a display name because names can change or collide. Avoid using a mutable field as a key if changing it would break record lookups.

In many languages, keys in a hash-based map must have stable hashing and equality rules. In Python, strings and integers are common keys; a custom object should only be used as a key when equality semantics and hash values are properly designed.

Maps are also commonly used to build a lookup index from a collection of records:

~~~python
products = [
    Product("P-101", "Bàn phím", 450_000, True),
    Product("P-102", "Chuột", 180_000, True),
]

product_by_id = {product.product_id: product for product in products}
~~~

The list can serve as the primary source of truth if order must be preserved; the map is a derived index for fast lookup. When the source data changes, the index must be rebuilt or updated according to a clear rule. Otherwise, the two structures can drift out of sync.

## 7. Comparing the Five Representations

| Structure | Primary Meaning | Ordered by Contract? | Duplicate Elements? | Common Operations |
|---|---|---|---|---|
| Scalar value | A single independent piece of data | Not applicable | Not applicable | Read, compare, compute |
| Record | Group of named fields | By field name | Not applicable | Read or update field |
| List | Sequence of elements | Yes | Yes | Iterate, index access, append |
| Set | Unique elements | Should not rely on order | No | Membership check, intersection, union, difference |
| Map | Key associated with value | Depends on contract/implementation | Keys are unique | Lookup, insert, delete by key |

Structures can be combined. A record can contain a list; a list can contain records; a map can point to records; a set can store identifiers. What matters is that each structure has a consistently understood role.

## 8. Combined Example: Representing an Order

We model an order as a record, line items as an ordered tuple, tags as a set, and a product index as a map. The example uses `dataclass` for named fields and immutable structures where in-place mutation is unnecessary.

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class OrderLine:
    sku: str
    quantity: int
    unit_price_vnd: int

@dataclass(frozen=True)
class Order:
    order_id: str
    lines: tuple[OrderLine, ...]
    tags: frozenset[str]

def order_total_vnd(order: Order) -> int:
    return sum(
        line.quantity * line.unit_price_vnd
        for line in order.lines
    )

order = Order(
    order_id="ORD-2026-001",
    lines=(
        OrderLine("KB-01", 1, 450_000),
        OrderLine("MS-02", 2, 180_000),
    ),
    tags=frozenset({"online", "priority"}),
)

print(order_total_vnd(order))  # 810000
~~~

Each representation choice has a reason:

- `Order` is a record because its fields belong to the same order.
- `lines` is a `tuple` because line-item order is preserved and the total calculation function only needs to read data.
- `tags` is a `frozenset` because tags need neither duplicates nor ordering.
- `order_total_vnd` takes data and returns a result; the function does not mutate the order.

If business logic needs to add or remove line items, a new `Order` with a new `tuple` can be created. This makes it clear when state changes and lets calculations operate on a consistent version of the data. For large datasets or frequent updates, consider copying costs and choose another suitable structure.

A product index can be created separately:

~~~python
product_by_sku = {
    "KB-01": Product("KB-01", "Bàn phím", 450_000, True),
    "MS-02": Product("MS-02", "Chuột", 180_000, True),
}

def line_description(line: OrderLine, products_by_sku):
    product = products_by_sku.get(line.sku)
    if product is None:
        return f"Sản phẩm không còn trong danh mục: {line.sku}"
    return f"{product.name} x {line.quantity}"
~~~

In this example, the processing function receives the map as an explicit dependency. It does not need to know whether the map was loaded from a database, built from a file, or constructed in memory. That decouples business logic from concrete storage details.

## 9. Data Representation and Memory Performance

Beyond logical meaning, data structures also affect how data is laid out in memory. CPUs typically process data more efficiently when needed values sit close together and are accessed in predictable patterns. This property is called locality.

Two organizations are often compared:

- **Array of Structures (AoS):** each element is a record containing multiple fields. For example, a list of objects having `x`, `y`, `vx`, `vy`.
- **Structure of Arrays (SoA):** each field has its own array. For example, `x[]`, `y[]`, `vx[]`, `vy[]`.

With AoS, one object groups related fields into a single unit. This is easy to read when operations frequently need multiple fields of one object.

With SoA, data of the same kind is placed into one sequence. If a computation only needs `x` and `vx` across thousands of elements, the program can scan those two sequences without loading unneeded fields. This organization can improve locality and create favorable conditions for batch processing or SIMD.

Example illustrating SoA with arrays:

~~~python
positions_x = [1.0, 2.0, 3.0]
velocities_x = [0.5, 0.0, -0.5]
delta_time = 2.0

for index in range(len(positions_x)):
    positions_x[index] += velocities_x[index] * delta_time
~~~

Parallel arrays must always remain aligned by index: `positions_x[i]` and `velocities_x[i]` must belong to the same entity. If you add or remove an element in one array and forget the other, the data becomes mismatched. Thus, SoA can improve access patterns but requires an explicit synchronization contract.

In Python, a `list` typically stores references to objects; individual record objects are not necessarily contiguous in memory. The example above illustrates the conceptual layout. To obtain homogeneous, contiguous numeric arrays with true vectorization support, specialized array types or appropriate numerical libraries are usually required.

### 9.1. Connection to ECS, Batch Processing, and SIMD

In Entity-Component-System (ECS) architecture, an entity is typically an identifier; components hold grouped data; systems perform transformations on the required components. This organization encourages separating data from behavior and grouping data that is processed together.

For example, a movement update system only needs position and velocity components. If these values are stored in suitable data regions, the system can iterate over a large group of elements using the same rule.

**Batch processing** applies the same operation to many records or elements in a single pass. Grouping needed data helps reduce function-call overhead, repeated lookups, or round-trips with external systems.

**SIMD (Single Instruction, Multiple Data)** allows a single instruction to execute the same operation across multiple data values. Homogeneous, contiguous numeric sequences are generally more favorable for SIMD than structures composed of scattered objects and pointers. However, actual SIMD usage depends on language, compiler, libraries, and hardware; switching data to SoA alone does not automatically guarantee vectorization.

Choose AoS or SoA based on the primary access pattern:

- If you frequently read or update multiple fields of a single object together, AoS can be easy to understand and suitable.
- If you frequently apply one computation to one field across very many objects, SoA may be beneficial.
- If you need lookup by ID, a map may fit better than scanning a list.
- If you need deduplication, a set expresses the rule more clearly than a manually checked list.

Do not optimize structures based solely on guesswork. Measure on representative data and workloads after establishing the correct contract.

## 10. Common Design Mistakes

### Using a list for a key-lookup problem

If finding a product requires scanning the entire list every time, cost grows with the number of products. When lookup by ID is frequent, consider a map or index.

### Using a set when order is part of the business logic

Sets should not be used to store priority order, execution step order, or display order. Use a list if order matters.

### Using maps without field contracts

Deeply nested maps may be convenient for flexible data, but typos in field names or wrong value types often surface only at runtime. For stable structures, records with explicit field declarations and validation are usually easier to maintain.

### Using sentinel values instead of explicit states

Do not use `-1`, the string `"N/A"`, or `0` to represent multiple distinct meanings if the data domain can legitimately contain those values. Model missing or invalid states explicitly.

### Maintaining multiple copies of data without synchronization rules

For example, storing a product list alongside a lookup map built from that list. If one is updated without updating the other, the two sources will conflict. Define which is the source of truth, which is the derived index, and when the index is refreshed.

### Over-splitting structures

Splitting every single value into its own separate structure can make code hard to follow. Split only when there is a distinct semantic boundary, lifecycle, or mutation rule.

## 11. Structure Selection Workflow

When designing a new data model, walk through these questions:

1. **Is this one value or a group of fields?** If it is an independent value, use a scalar type. If multiple fields describe one entity, consider a record.
2. **Does order matter?** If yes, use a list or a structure with a guaranteed ordering contract.
3. **Are duplicates allowed?** If not, a set can express this rule directly.
4. **What is the primary lookup key?** If frequently searching by ID, use a map or build an index.
5. **Does the data need to mutate?** If not, consider immutable types to limit unexpected state changes.
6. **What is the memory access pattern?** If batch-processing the same field, consider array-oriented layouts and measure performance.
7. **Where are invariants checked?** Validate when data enters the system so processing steps have a reliable contract.

After choosing the structure, document rules that cannot be inferred from types alone, such as currency units, time zones, code normalization rules, or the meaning of missing values.

## 12. Self-Check Exercises

### Exercise 1: Choosing Structures

An application needs to store:

- Steps in an approval workflow in exact order.
- Permissions owned by a user, with no duplicate permissions.
- User profiles looked up by `user_id`.
- The number of times a task has attempted to run.

Choose the appropriate structure for each item and explain why.

**Hint:** A list fits ordered steps; a set fits unique permissions; a map fits looking up profiles by `user_id`; retry count is an integer value.

### Exercise 2: Distinguishing Missing from Zero

A `discount_percent` field can be `0`, or not yet entered by the user. Describe these two states with a clear data contract. Explain why using `0` for both cases causes a business logic bug.

### Exercise 3: Building an Index

Given a list of product records, write a snippet that builds a `product_by_id` map from product ID to record, then looks up an ID. Identify what happens if two products share the same ID and the system needs to detect duplicate errors.

**Hint:** A direct dict comprehension can overwrite the value of a duplicate key. If duplicate IDs are an error, check whether the key already exists before inserting or validate uniqueness during data loading.

### Exercise 4: Choosing AoS or SoA

A simulation program has millions of elements. Each loop iteration only updates coordinate `x` from velocity `vx`. Explain why SoA may be more suitable than AoS in this case, and state one risk of maintaining parallel arrays.

**Hint:** SoA groups `x` and `vx` values into sequences that are easier to access contiguously; the risk is that arrays lose index synchronization when adding or removing elements.

## Conclusion

Scalar values represent a single piece of information; records group named fields; lists hold ordered sequences; sets represent unique elements; maps associate keys with values. When chosen properly according to semantics and access patterns, data becomes an understandable contract, processing needs less guesswork, and state is better controlled. When performance requirements arise, also examine memory layout, access patterns, batch processing, and vectorization opportunities, then measure in realistic scenarios.
