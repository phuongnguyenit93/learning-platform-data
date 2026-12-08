# Consistency Requirement Between Equality Comparison and Hash Function

## 1. Why does a hash table need both rules to agree?

A retail system receives two product codes **SP-001** and **sp-001**. According to business rules, codes are case-insensitive, so the two strings represent **the same product**. If the application inserts inventory using key **SP-001** and then looks it up using **sp-001**, it must find the stored record.

What happens if equality comparison treats the two codes as one, yet the hash function computes different values for them? The hash table can search in a region different from where the record was stored. The data still exists, yet **is not retrieved properly**; the application can create duplicate keys or fail to delete the old key.

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, learners build foundations across **arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs**; focusing on **invariants, operations, time complexity, and memory complexity** to choose the right structure. This lesson in the **Hash Tables** chapter focuses on the most critical invariant between two operations: **equality comparison** and **hash computation**.

After this lesson, you will be able to:

1. Distinguish identity, value equality, and business-key equality.
2. State the requirement **equal keys must have equal hashes** and prove the converse is false.
3. Trace how a hash table uses hashes to locate candidate positions and equality to confirm a key.
4. Design immutable keys, multi-field keys, and keys requiring character normalization.
5. Detect equality/hash implementation bugs in Python, Java, and equivalent structures.
6. Test the contract with property-based checks; analyze correctness, collisions, and cost.

## 2. How do hash tables use hash and equality?

A **hash map/dictionary** maps keys to values; a **hash set** stores a collection of unique keys. A simple lookup model consists of:

1. Compute the hash value **h(k)** of key k.
2. Convert the hash into a **candidate storage region**; for example, in a toy model with m buckets, the index is \(h(k)\bmod m\).
3. Compare candidate keys in that region against k using **equality**.
4. If an equal key is found, return the value; otherwise, report not found.

~~~text
Query key k
      |
      v
  compute hash(k)
      |
      v
  bucketIndex
      |
      v
  bucket holding candidates
      |
      +--- key A -- equality(k, A) ? --> no
      |
      +--- key B -- equality(k, B) ? --> yes --> return value B
      |
      +--- ...
~~~

The diagram illustrates **separate chaining**; many libraries use **open addressing**, probing, or other techniques. Although storage layout differs, the core idea remains: **hash narrows where to inspect, and equality decides whether the keys are truly the same**.

| Concept | Question it answers | Role |
| --- | --- | --- |
| **Equality** | Do two keys have the same identifying meaning? | Determines key duplication and lookup result |
| **Hash** | From a key, what value leads to a candidate region? | Directs search and reduces candidates to compare |
| **Bucket/slot** | Where are candidates stored? | Physical or logical organization of the table |
| **Collision** | Do different keys share a hash or bucket? | Case that must be handled without losing keys |

**A hash is not proof of equality.** Many different keys can yield the same hash; a hash table must still check equality properly when confirming a key.

## 3. Defining equality: object identity or same key?

### 3.1. Identity and value equality

**Identity** means two references point to the exact same object; **value equality** means two objects have equal contents under the type's rules.

~~~python
a = ["A", "B"]
b = ["A", "B"]
c = a

assert a == b       # List contents are equal.
assert a is not b   # Two separate objects.
assert a is c       # Two references to the same object.
~~~

In Python, **is** checks identity, while **==** invokes the data type's equality operation. A custom class can let two objects with different identities be equal based on a subset of their fields.

### 3.2. Business-key equality

Two records with the same **product_id** can have different stock quantities at two points in time. If product_id is the identifier, they are still **one product**. Conversely, two products sharing a display name do not necessarily share a key.

Suppose the identification rule is expressed by a canonical key function:

\[
K(x)=(tenant\_id,\ normalized\_sku).
\]

Two records a and b are considered the same key when:

\[
a\sim b\iff K(a)=K(b).
\]

How SKU is normalized is a business decision: should leading/trailing whitespace be stripped, is it case-sensitive, and which Unicode normalization form is used? This must be decided **before implementing the hash**.

### 3.3. Equality needs the properties of an equivalence relation

| Property | Statement | Meaning |
| --- | --- | --- |
| **Reflexive** | \(a\sim a\) | A key equals itself |
| **Symmetric** | \(a\sim b\Rightarrow b\sim a\) | Swapping operands does not change the result |
| **Transitive** | \(a\sim b\) and \(b\sim c\Rightarrow a\sim c\) | Partitions keys into consistent groups |

**Counterexample:** consider two numbers equal if their difference is below 0.1. Then 0.00 is close to 0.09, and 0.09 is close to 0.18, yet 0.00 is not close to 0.18. Epsilon "approximate equality" is **not transitive** and should not be used directly as hash-key equality.

## 4. Mandatory contract: equal keys imply equal hashes

Over a valid key domain D, the required rule is:

\[
\boxed{\forall a,b\in D:\quad a=b\ \Longrightarrow\ h(a)=h(b).}
\]

In words: **If two keys are considered equal, the hash function must return the same value for both.**

This is a **one-way** rule:

\[
a=b \Rightarrow h(a)=h(b)
\quad\text{but}\quad
h(a)=h(b)\ \not\Rightarrow\ a=b.
\]

### 4.1. Example of the mandatory direction

Two keys **Key(7, " SP-001 ")** and **Key(7, "sp-001")** normalize to the same pair **(7, "sp-001")** under a hypothetical policy that ignores case and strips leading/trailing whitespace. If equality considers them equal, their hashes must be equal.

~~~text
a = Key(7, " SP-001 ")
b = Key(7, "sp-001")

K(a) == K(b) is True.
a == b is True.
hash(a) == hash(b) MUST be True.
~~~

### 4.2. Example of the invalid converse: collision

Suppose a toy hash function:

\[
h(k)=k\bmod 4.
\]

We have h(5) = 1 and h(9) = 1, yet **5 differs from 9**. Two numbers with equal hashes remain two separate keys.

~~~text
bucket 1:
    [5  -> "A"]
    [9  -> "B"]
    [13 -> "C"]

Lookup key 9:
    Select bucket 1.
    Compare 9 == 5 ? no.
    Compare 9 == 9 ? yes -> return "B".
~~~

The mod 4 function is for illustration only, not a production recommendation. What matters is that collisions must not merge distinct keys.

### 4.3. Why is this a necessary condition for lookup?

In the model \(index(k)=h(k)\bmod m\), if a equals b yet h(a) differs from h(b), they **can** go to two different storage regions. Looking up with b will not inspect the region containing a. Even if the two hashes happen to land in the same bucket in the current configuration, a **rehash/resize** or a change in partitioning algorithm can expose the bug.

### 4.4. Additional condition: stability while stored

While a key resides in a hash table, **the values and rules used to compute equality/hash must stay stable**. If a field participating in the key changes, where the entry was stored and where a later lookup searches may no longer agree.

> Equal keys → same hash; inserted key → preserve equality/hash meaning for the entire time it is used in the table.

## 5. Counterexample: case-insensitive equality, case-sensitive hash

The Python class below is a **broken implementation**, shown only to observe the contract violation:

~~~python
class BadSku:
    def __init__(self, raw):
        self.raw = raw

    def __eq__(self, other):
        return (
            isinstance(other, BadSku)
            and self.raw.casefold() == other.raw.casefold()
        )

    def __hash__(self):
        # WRONG: based on raw character, unnormalized.
        return ord(self.raw[0])


a = BadSku("ABC")
b = BadSku("abc")

assert a == b
assert hash(a) == ord("A")
assert hash(b) == ord("a")
assert hash(a) != hash(b)  # Contract violation.
~~~

Two equal keys have hashes 65 and 97. Using this class in a dictionary/set can break lookups or duplicate-key detection. **Do not use this implementation pattern in production.**

### 5.1. Fixing via a canonical key function

~~~text
Equality(a, b):
    return K(a) == K(b)

Hash(a):
    return hash(K(a))
~~~

When K(a) equals K(b), both hash calls receive the same canonical form and naturally satisfy the contract. However, K must not vary with **locale**, configuration, or object state while the key is stored. A stronger solution is to **store the canonical key in an immutable form**.

## 6. Normal collisions differ from contract bugs

A hash has a finite-width output, while the key domain can be much larger. By the pigeonhole principle, **collisions must exist** whenever the number of distinct keys exceeds the number of possible hash outputs.

True statements:

- Two equal keys **must** have the same hash.
- Two different keys **are allowed** to have the same hash.
- Two keys having equal hashes is **not enough** to treat them as one key.
- A well-distributed hash enables performance; accurate equality enables correctness.

### 6.1. Chaining and open addressing

With **chaining**, distinct keys can share a bucket and be stored as multiple elements. On lookup, the table checks equality on each candidate.

With **open addressing**, keys sharing an initial position are assigned other slots via a **probing sequence**. Subsequent lookups must use a compatible probing rule and equality to confirm the key.

### 6.2. Constant hash returning 0: correct but very slow

A hash function that always returns 0 satisfies **equal keys → equal hashes**, yet all keys contend for the same candidate region, which can increase cost significantly.

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class CollisionKey:
    identifier: int

    def __hash__(self):
        return 0   # Valid contract, very poor distribution.


cache = {
    CollisionKey(5): "five",
    CollisionKey(9): "nine",
}

assert CollisionKey(5) != CollisionKey(9)
assert hash(CollisionKey(5)) == hash(CollisionKey(9))
assert cache[CollisionKey(5)] == "five"
assert cache[CollisionKey(9)] == "nine"
~~~

**Conclusion:** **Correctness** of the equality/hash pair and **distribution quality** of the hash function are two distinct requirements. A hash function can obey the contract yet lose the expected performance advantage.

## 7. Mutable keys are another source of bugs

Suppose the hash function depends on a mutable **product_id** field. We insert the object when ID = 10 and then change it to 20. The next lookup computes the hash from **20**, whereas the table organized the entry under **10**.

~~~text
Time t0:
    key.id = 10
    hash(key) = hash(10)
    insert key into corresponding candidate region

Time t1:
    key.id = 20
    hash(key) = hash(20)
    lookup may search a different candidate region

Consequences:
    stored entry is not found;
    old key cannot be deleted;
    logically duplicate record gets inserted.
~~~

This is a **post-insertion key mutation** bug, distinct from a valid collision. You should not expect a hash table to detect every field change on an object and reorganize buckets automatically.

### 7.1. Unsafe mutable key example

~~~python
class MutableKey:
    def __init__(self, identifier):
        self.identifier = identifier

    def __eq__(self, other):
        return (
            isinstance(other, MutableKey)
            and self.identifier == other.identifier
        )

    def __hash__(self):
        return hash(self.identifier)


key = MutableKey(10)
table = {key: "stored"}
key.identifier = 20  # UNSAFE while key is still in table.

# Do not rely on the result of table.get(key) after mutation.
# The key's stability contract has been broken.
~~~

You need not claim that a lookup in a specific runtime **always** fails; an accidental collision could mask the bug. What is certain is that the structure no longer has the key guarantee it relies upon.

### 7.2. Separating key and value

A safe design:

~~~text
Immutable Key:
    (tenant_id, normalized_sku)

Mutable Value:
    display_name
    price
    stock
    last_updated
~~~

When updating **stock**, do not alter the key. When you need to change **sku** or **tenant_id** itself, the operation must:

1. Retrieve the record under the old key.
2. Delete the old key from the map via the valid procedure.
3. Construct the new key per the normalization policy.
4. Reinsert; decide explicitly how to handle the case where the new key already exists.
5. Update secondary indices and other references if needed.

A similar rule applies to search trees: directly mutating a field that determines ordering can break BST invariants, even without a hash function.

## 8. Python: designing an immutable key from a canonical form

Suppose business rules specify that an SKU is identified by **(tenant_id, sku)**; SKU is case-insensitive, strips outer whitespace, and uses Unicode NFC normalization. This is a **choice for this example**, not a default policy for every code system.

~~~python
from dataclasses import dataclass
import unicodedata


def canonical_sku(raw: str) -> str:
    if type(raw) is not str:
        raise TypeError("SKU must be a string")
    normalized = unicodedata.normalize("NFC", raw.strip())
    return unicodedata.normalize("NFC", normalized.casefold())


@dataclass(frozen=True)
class ProductKey:
    tenant_id: int
    sku: str

    def __post_init__(self):
        if type(self.tenant_id) is not int:
            raise TypeError("tenant_id must be an integer")
        object.__setattr__(self, "sku", canonical_sku(self.sku))


a = ProductKey(7, "  ÁO-01 ")
b = ProductKey(7, "áo-01")
c = ProductKey(8, "Áo-01")
d = ProductKey(7, "Áo-02")

assert a == b
assert hash(a) == hash(b)
assert a != c and a != d

stock = {a: 15}
assert stock[b] == 15
stock[b] = 20
assert len(stock) == 1
assert stock[a] == 20

stock[c] = 8
assert len(stock) == 2
~~~

### 8.1. Why is the class above consistent?

- **canonical_sku** produces a unified representation for strings treated as the same code.
- **frozen=True** prevents reassigning ProductKey fields via normal operations.
- **dataclass** with default equality uses the declared fields for comparison; when frozen and all fields are hashable, Python can generate a consistent hash function from the same fields.
- Key components consist of immutable **int** and **str**, so no hidden mutable list or object participates in the hash.
- **type(tenant_id) is int** excludes booleans. In Python, **True == 1** and **hash(True) == hash(1)**; if business logic does not want boolean ID True to become ID 1, input types must be checked.

**Do not infer that frozen protects every nested inner field.** If an object has a field holding mutable data used by custom equality/hash, freezing reassignment of the outer attribute does not make the inner contents immutable.

### 8.2. Canonical form requires a business decision

Some normalizations can accidentally merge keys:

- Stripping outer whitespace: two codes differing only in leading/trailing spaces become one.
- Casefolding: certain strings differing in original form can match after casefolding.
- NFC: canonically equivalent Unicode representations are converted to a common form.
- NFKC: can merge compatibility characters further, altering business distinctions.

If technical codes are **case-sensitive**, do not arbitrarily casefold. If the original value is needed for display, store **display_sku** separately and store **canonical_sku** for identification; do not sacrifice display information just for hashing needs.

## 9. Python: relationship between __eq__ and __hash__

In Python, the special methods **__eq__** and **__hash__** represent the two sides of the key contract.

### 9.1. Defining equality without defining hash

~~~python
class Ticket:
    def __init__(self, ticket_id):
        self.ticket_id = ticket_id

    def __eq__(self, other):
        return (
            isinstance(other, Ticket)
            and self.ticket_id == other.ticket_id
        )


x = Ticket(12)
y = Ticket(12)
assert x == y

try:
    hash(x)
except TypeError:
    print("Ticket is unhashable")
~~~

When a Python class defines **__eq__** without defining **__hash__**, Python normally sets **__hash__ = None**, making instances unusable directly as dict/set keys. This prevents accidentally using **identity-based hashing** while equality is value-based.

**Do not fix this by inheriting an identity-based hash function from the base class** if equality does not use identity; then two objects with the same ticket_id could be equal yet have different hashes.

### 9.2. Manually implementing equality and hash on the same key

~~~python
class StableTicketKey:
    __slots__ = ("_tenant_id", "_ticket_id")

    def __init__(self, tenant_id, ticket_id):
        if type(tenant_id) is not int or type(ticket_id) is not int:
            raise TypeError("IDs must be integers")
        self._tenant_id = tenant_id
        self._ticket_id = ticket_id

    def _key(self):
        return (self._tenant_id, self._ticket_id)

    def __eq__(self, other):
        if type(other) is not StableTicketKey:
            return NotImplemented
        return self._key() == other._key()

    def __hash__(self):
        return hash(self._key())


p = StableTicketKey(3, 99)
q = StableTicketKey(3, 99)
r = StableTicketKey(4, 99)

assert p == q
assert hash(p) == hash(q)
assert p != r
assert {p: "ok"}[q] == "ok"
~~~

The snippet correctly shows **both methods using the same key tuple**, but relies only on the leading-underscore naming convention; it **does not block reassigning the two attributes**. Thus it is not yet a complete immutable example like ProductKey in Section 8. In real applications, prefer explicitly supported immutable data types or add strong lifecycle controls.

### 9.3. Things to remember with dict and set

- A **hashable** element can be used as a key if it obeys the contract.
- Standard **list** and **dict** are mutable and unhashable; do not use them directly as keys.
- A **tuple** is only hashable when its participating elements are also hashable.
- A **tuple containing a list** does not become a valid key just because the outer layer is a tuple.
- All keys that compare equal must have equal hashes; there is no requirement that distinct keys produce distinct hashes.

## 10. Edge cases: floating-point numbers, data types, and Unicode

### 10.1. NaN lacks ordinary arithmetic equality

NaN (Not a Number) in IEEE 754 floating-point does not equal itself under ordinary arithmetic operators:

~~~python
import math

x = float("nan")
assert x != x
assert not (x < 10.0)
assert math.isnan(x)
~~~

NaN does not satisfy the **reflexivity** of arithmetic equality. Arbitrary floats containing NaN should not be used as business keys without an explicit policy. Some runtimes/containers handle NaN specially by **identity** or define custom equality for NaN; do not assume all languages behave identically.

Safe options: reject NaN when constructing keys, or create a **canonical key type** that defines the NaN equivalence class explicitly and uses the same rule in equality/hash. Serialization and deserialization must also be checked.

### 10.2. +0.0, -0.0, and precision error

In ordinary arithmetic comparison, **+0.0 == -0.0** even though their bit representations differ. A numeric key hash function must yield **equal hashes** if equality considers those two numbers equal. A hand-rolled hash over raw bytes can introduce bugs if signed zero is not handled.

Do not use **abs(a-b) < epsilon** as hash-key equality: approximate equality can fail transitivity. If measurements must be grouped to a fixed precision, perform **deterministic quantization** and use the quantized value as the key, along with rounding/boundary rules.

### 10.3. Different types that compare equal

In Python:

~~~python
assert True == 1
assert hash(True) == hash(1)

mapping = {True: "yes"}
assert mapping[1] == "yes"
~~~

This is contractual behavior for compatible numeric values, not a dict bug. If business identification needs to distinguish **ID types**, reject the wrong type or include the ID-kind information in the **canonical key**.

### 10.4. Unicode and visually identical strings

~~~python
import unicodedata

composed = "\u00e9"       # precomposed é
decomposed = "e\u0301"    # e + combining acute accent

assert composed != decomposed
assert (
    unicodedata.normalize("NFC", composed)
    == unicodedata.normalize("NFC", decomposed)
)
~~~

Two strings can look identical yet not be equal at the code-point sequence level. If Unicode normalization is used for equality, **that exact same normalized form must be used for hashing**. Do not write one normalization function for lookup and another for hashing unless you prove they are always consistent.

## 11. Composite keys and data representation

A product_id may be unique only **within a tenant**. Dropping tenant from the hash while keeping it in equality does **not break the contract** (since hash collisions are allowed), yet distribution degrades and can cause excessive collisions. Dropping tenant from equality, on the other hand, causes an **identity collision bug**.

### 11.1. Use the same key tuple to reduce mistakes

~~~python
def business_key(tenant_id, sku):
    return (tenant_id, canonical_sku(sku))

first = business_key(7, " SP-01 ")
second = business_key(7, "sp-01")
third = business_key(8, "sp-01")

assert first == second
assert hash(first) == hash(second)
assert first != third
~~~

Tuples make field order and boundaries explicit. By contrast, concatenating strings without boundaries can cause **identity-level** collisions, more severe than hash collisions:

~~~text
("ab", "c")  -> "abc"
("a", "bc")  -> "abc"
~~~

Two distinct field pairs became the exact same string **before hashing**, leaving no way for the hash function to distinguish them. Use a data structure with separate fields or serialization with clear length-prefixing/escaping rules.

### 11.2. Hashes are not durable identifiers

A runtime's default hash function can vary by **seed, process, or version**. For example, Python string hashing uses randomization to strengthen resistance against deliberate collision scenarios. Therefore:

- Use **canonical keys** or business IDs for long-term storage.
- Use container hashes for in-memory lookups under the runtime's contract.
- If stable partitioning across servers is needed, specify the **encoding, hash algorithm, and version**; do not casually rely on an object's in-process hash.

Hash-table hashes are also **not cryptographic or authentication mechanisms**. Anti-tampering, integrity verification, and password storage require dedicated security designs.

## 12. Java: the equals and hashCode contract

In Java, **HashMap** and **HashSet** use the corresponding concepts via a key object's **equals** and **hashCode** methods. The key contract:

- If **a.equals(b)** returns true, then **a.hashCode()** and **b.hashCode()** must be equal.
- If two hashCodes are equal, the two objects are **not required** to be equal.
- While an object is used as a key, attributes participating in equals/hashCode must not be mutated.

### 12.1. Using a Java record for immutable keys

In modern Java supporting **records** (Java 16 and above), you can store two identifying fields and rely on equals/hashCode generated from the same set of fields. This example uses **trim + NFC + lowercase with Locale.ROOT**; that is a Java-specific policy and **not completely equivalent to Python's Unicode casefold** in Section 8:

~~~java
import java.text.Normalizer;
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;

record ProductKey(int tenantId, String sku) {
    ProductKey {
        Objects.requireNonNull(sku, "sku");
        String normalized = Normalizer.normalize(
            sku.strip(), Normalizer.Form.NFC
        );
        sku = Normalizer.normalize(
            normalized.toLowerCase(Locale.ROOT),
            Normalizer.Form.NFC
        );
    }
}

public class Main {
    public static void main(String[] args) {
        ProductKey a = new ProductKey(7, " SP-001 ");
        ProductKey b = new ProductKey(7, "sp-001");
        ProductKey c = new ProductKey(8, "sp-001");

        assert a.equals(b);
        assert a.hashCode() == b.hashCode();
        assert !a.equals(c);

        Map<ProductKey, Integer> stock = new HashMap<>();
        stock.put(a, 15);
        assert stock.get(b) == 15;
        stock.put(b, 20);
        assert stock.size() == 1;
        assert stock.get(a) == 20;
    }
}
~~~

**Note:** Java only executes **assert** expressions if assertions are enabled, such as via the JVM **-ea** flag. This example uses assert for illustration; real tests need a testing framework or checks that always execute.

### 12.2. Why not override only equals?

If a Java class overrides equals while keeping Object's identity-based hashCode, two distinct objects with equal values can return **equals true yet different hashCodes**, violating the contract.

One fix is to override **both equals and hashCode from the same set of fields**. With records, both methods are automatically generated from the record components, reducing errors. However, if a component participating in equals/hashCode is a **mutable object**, its logical value must remain immutable while used as a key.

### 12.3. Do not depend on exact numeric values

Do not assert in tests that a key's hashCode equals **a fixed number you happened to observe** unless the API guarantees that number. Most tests should focus on **if a equals b then hashCodes are equal**, alongside testing HashMap/HashSet behavior.

## 13. C++: KeyEqual and Hash in unordered_map

**std::unordered_map** and **std::unordered_set** allow supplying a **hash function** and a **key-comparison predicate**. The standard requires that if two keys are considered equivalent by the key comparison, the hash function must produce the same value.

The following C++20 example uses a **two-integer key**, comparing equality on both fields and hashing those same two fields:

~~~cpp
#include <cassert>
#include <cstddef>
#include <functional>
#include <string>
#include <unordered_map>

struct ProductKey {
    int tenant_id;
    int product_id;

    bool operator==(const ProductKey&) const = default;
};

struct ProductKeyHash {
    std::size_t operator()(const ProductKey& key) const noexcept {
        std::size_t a = std::hash<int>{}(key.tenant_id);
        std::size_t b = std::hash<int>{}(key.product_id);
        // Combine both hashes; collision freedom is not required.
        return a ^ (b + std::size_t{0x9e3779b9}
                    + (a << 6) + (a >> 2));
    }
};

int main() {
    using Map = std::unordered_map<
        ProductKey, std::string, ProductKeyHash>;

    Map products;
    products[ProductKey{7, 101}] = "Shirt";

    assert(products.at(ProductKey{7, 101}) == "Shirt");
    assert(products.find(ProductKey{8, 101}) == products.end());
    assert(products.size() == 1);
}
~~~

Here:

- **operator==** compares both tenant_id and product_id.
- **ProductKeyHash** uses those same two fields, so equal keys always feed the same pair of values into the hash combiner.
- **Different** keys can still collide after combining.
- **unordered_map does not guarantee ascending key iteration order**. For structured ordering, consider **std::map** or a separate sorted index.

**Additional condition:** do not mutate key fields managed by unordered_map. Under the standard C++ API, the key part inside an entry is normally treated as constant through ordinary iterators, protecting structural invariants. Using an external pointer trick to alter the key object's contents is not a valid way to update.

### 13.1. Custom equality must match custom hash

If a C++ KeyEqual is designed to treat two SKU strings as case-insensitive while Hash hashes the raw string, the bug is the same as the Python counterexample. Changing languages does not alter the mathematical rule:

\[
KeyEqual(a,b)=true\Rightarrow Hash(a)=Hash(b).
\]

The cleanest design is usually to **normalize the key upon construction** and keep one immutable representation shared across all containers.

## 14. Complexity: correctness is not enough to be fast

Let n be the number of stored keys and m the number of buckets; the **load factor** is:

\[
\alpha=\frac{n}{m}.
\]

If the hash distributes well, table size is managed appropriately, and key hash/equality operations are treated as O(1), hash table **lookup/insert/delete** operations are commonly modeled as **O(1) expected or average**.

However, performance can degrade because of:

1. Many keys hashing to the same candidate region (collisions).
2. Too high a load factor, leading to many inspection/probing steps.
3. Expensive key hash/equality, such as comparing very long strings.
4. The table needing to **resize/rehash**, an operation that may have to process many entries.
5. Adversarial cases crafting many deliberate collisions.

### 14.1. Chaining: distinguishing average and worst case

In a simple chaining model, if the hash spreads roughly uniformly, search cost can be close to **O(1 + alpha)**, excluding key length. When m scales with n and alpha is bounded by a fixed threshold, this is O(1) in n.

If all n keys share one bucket and candidates are scanned sequentially, lookup can require **O(n)** comparisons. Some commercial implementations organize buckets better under heavy collision; do not apply a single worst-case claim to every library without knowing its implementation.

### 14.2. Open addressing and load factor

With open addressing, occupied slots create longer probing chains as the table nears capacity. Policies limiting load factor and choosing the probing scheme heavily influence the number of inspection steps.

**Common takeaway:** correct hash/equality yields **correct results**; well-distributed hashing and load-factor control yield **low cost**.

### 14.3. Rehashing must still uphold the contract

As element count rises, the table may allocate a new bucket array and **redistribute entries** under the new bucket count. That is resizing/rehashing, not changing the meaning of key equality.

~~~text
Before: m = 4, index = hash(k) mod 4
After:  m = 8, index = hash(k) mod 8

Entries are reorganized under the new m.
Yet two equal keys must have the same hash as before.
~~~

A single rehash can take **O(n)** work. With a suitable capacity-growth strategy, the cost is amortized so successive insertions have **O(1) amortized/expected** cost in the appropriate model. One must not say **every single insert is always O(1)**.

### 14.4. Key size is also a cost

If the key is a fixed-width integer, hash and equality can be treated as O(1). For a string of length L:

- Creating the canonical form can take **O(L)**.
- Hashing a new string may have to read O(L) characters.
- Comparing two strings can take O(L) in the worst case.

Therefore "hash table lookup is O(1)" usually assumes implicitly that **key operation costs are constant or accounted for separately**. For large keys, consider normalization time, key storage memory, and hash-caching strategies where appropriate.

## 15. Comparing hash maps with trees and lists when choosing keys

| Structure | Needs equality/hash? | Needs ordering? | Typical lookup |
| --- | --- | --- | --- |
| **Unsorted array/list** | Needs proper equality on search | Not necessarily | O(n) linear search |
| **Hash map/hash set** | Equivalence equality, consistent hash | No total order required | O(1) expected under reasonable assumptions |
| **Balanced BST / ordered map** | Needs consistent comparator; can define key by compare = 0 | Yes | O(log n) in balanced tree height |
| **Sorted array + binary search** | Search comparator must match sort comparator | Yes | O(log n) comparisons |
| **Heap** | Needs suitable priority relation | Priority order, not necessarily ID uniqueness | Peek extremum O(1), search arbitrary ID usually O(n) |

**Not every comparator used for sorting needs to match business equality.** Two products with different IDs can have the same price and tie when sorted by price. However, if an **ordered set/map** treats comparator returning 0 as the same key while a hash map treats equality by ID as different keys, the two containers can represent **two different logical key sets**.

If the same key type must represent the same identity in both a hash map and an ordered map, an easily verified design rule is:

\[
compare(a,b)=0\iff a=b.
\]

If you want to iterate by price/name while preserving ID identity, use a **separate sorted index with ID as a tie-breaker** instead of silently altering key equality.

## 16. Property-based testing of the equality/hash contract

Do not only test that a dictionary returns a specific value. Test the **general properties** every key must satisfy. With ProductKey from Section 8, we can build a representative input set:

~~~python
from itertools import product

samples = [
    ProductKey(1, " SP-01 "),
    ProductKey(1, "sp-01"),
    ProductKey(1, "SP-02"),
    ProductKey(2, "SP-01"),
    ProductKey(1, "é"),
    ProductKey(1, "e\u0301"),
]

# Reflexivity, symmetry, and hash contract.
for a, b in product(samples, repeat=2):
    assert a == a
    assert (a == b) == (b == a)
    if a == b:
        assert hash(a) == hash(b)

# Transitivity of equality.
for a, b, c in product(samples, repeat=3):
    if a == b and b == c:
        assert a == c

# Test actual lookup using a fresh key object.
stock = {samples[0]: 42}
assert stock[samples[1]] == 42
assert samples[4] == samples[5]
assert hash(samples[4]) == hash(samples[5])
~~~

**Do not write** a test asserting that if a differs from b then hash(a) must differ from hash(b): that is **not a requirement** of a hash function and will produce false failures on valid collisions.

### 16.1. Intentional collision testing

The CollisionKey class in Section 6 lets us force **all keys to have hash 0**. Use it to verify whether a custom hash table or structure actually checks equality on collision:

~~~python
entries = {
    CollisionKey(i): i * 10
    for i in range(100)
}

assert len(entries) == 100
for i in range(100):
    assert entries[CollisionKey(i)] == i * 10
~~~

This test verifies **correctness under collisions**, not good performance. Its goal is to catch broken implementations like "same hash means same key".

### 16.2. Testing value updates while keeping the key

~~~python
key = ProductKey(3, "B-7")
new_equal_key = ProductKey(3, " b-7 ")
stock = {key: {"count": 2}}

stock[key]["count"] = 5
assert stock[new_equal_key]["count"] == 5
assert len(stock) == 1

# Updating count does not change equality/hash of ProductKey.
assert key == new_equal_key
assert hash(key) == hash(new_equal_key)
~~~

You do not need to and should not modify **key.sku** to update stock. If changing the identifier, delete and reinsert according to the business workflow.

### 16.3. Limitations of finite testing

A finite sample of a few values **does not prove** the contract holds for all inputs. Where possible, supplement with **property-based testing** generating diverse data:

- SKUs with differing letter case, leading/trailing spaces.
- Precomposed Unicode and combining-mark sequences.
- Empty strings, very long strings, emoji, and multi-code-point characters.
- Two different tenants with the same SKU.
- Wrong-type values, booleans where integers are expected, null.
- Special numeric values if the key domain allows floats.
- Serialized and deserialized keys.
- Many deliberately colliding keys.

A test suite must also check **container behavior**, not just call the two methods directly. Hash maps/sets can have internal optimizations such as fast-path identity checks for the same object; those optimizations **do not make a broken equality/hash contract correct**.

## 17. Building a key specification before writing code

A reliable key class usually grows out of an **identity specification**, rather than picking a fast hash function first.

### 17.1. Seven design questions

1. **What is the key domain?** E.g., an integer tenant_id and string SKU pair, or only integer product_id?
2. **When are two keys equal?** Specify exactly which fields participate.
3. **How is data normalized?** Unicode, case, whitespace, types, and missing values.
4. **Are key fields immutable?** When a record changes, which parts are allowed to change?
5. **Does the hash use the same representation?** Are all fields forming equality hashed consistently?
6. **How are duplicate keys handled?** Reject, update, merge, or overwrite?
7. **Are keys shared across systems?** Specify encoding, versioning, and migration procedures.

### 17.2. Canonical key creation flow

~~~mermaid
flowchart TD
    A["Input data: tenant and SKU"] --> B["Validate type / domain"]
    B --> C["Normalize per business rules"]
    C --> D["Create immutable Key value"]
    D --> E["Equality on Key"]
    D --> F["Hash on same Key"]
    E --> G["Hash map / hash set"]
    F --> G
    D --> H["Versioned serialization"]
~~~

A **single canonical key construction point** avoids situations where lookup uses Unicode NFC, hashing uses the raw string, and ingestion uses NFKC. If the policy changes, you must evaluate keys that were previously **distinct and now become equal**, or vice versa.

### 17.3. Changing key rules is changing data

Suppose version 1 treats **ABC** and **abc** as two distinct SKUs; version 2 merges them. If the database already holds **two separate records**, upgrading the canonicalization function can cause them to **collide in identity**.

You need a plan to:

1. Inventory key groups that will merge or split.
2. Specify how duplicate records after normalization are resolved.
3. Migrate the data or attach a **key-rule version**.
4. Rebuild indices that use the corresponding hash, equality, or comparator.
5. Reconcile all components creating keys: APIs, caches, databases, batch jobs, messages.

Changing hash code in a single service without updating related data/indices is insufficient when the nature of equality has changed.

## 18. Mini project: multi-tenant product index

**Context:** A warehouse serves multiple tenants. Each tenant may use SKUs that overlap with other tenants. SKUs are case-insensitive and strip outer whitespace; inventory details can change. The system needs to:

- Insert new products.
- Look up using an externally supplied code string.
- Update stock **without changing identity**.
- Reject creating a second record with the same logical key.
- Allow changing an SKU through a dedicated identity-update operation.
- Keep the in-memory cache and stored data consistent.

### 18.1. Data design

~~~text
ProductKey (immutable):
    tenant_id: int
    sku: canonical_string

ProductRecord (updatable):
    display_sku: string
    name: string
    stock: int
    updated_at: timestamp

Hash map:
    ProductKey -> ProductRecord
~~~

ProductKey can be reused from Section 8. Assuming business policy **disallows negative stock** and **disallows two records with the same ProductKey**, we can write a small manager class:

~~~python
class Catalog:
    def __init__(self):
        self._items = {}

    def add(self, tenant_id, raw_sku, name, stock):
        if type(stock) is not int or stock < 0:
            raise ValueError("stock must be a non-negative integer")
        key = ProductKey(tenant_id, raw_sku)
        if key in self._items:
            raise ValueError("SKU already exists in tenant")
        self._items[key] = {
            "display_sku": raw_sku,
            "name": name,
            "stock": stock,
        }

    def get(self, tenant_id, raw_sku):
        key = ProductKey(tenant_id, raw_sku)
        return self._items.get(key)

    def update_stock(self, tenant_id, raw_sku, new_stock):
        if type(new_stock) is not int or new_stock < 0:
            raise ValueError("invalid stock")
        key = ProductKey(tenant_id, raw_sku)
        if key not in self._items:
            raise KeyError(key)
        self._items[key]["stock"] = new_stock

    def rename_sku(self, tenant_id, old_raw, new_raw):
        old_key = ProductKey(tenant_id, old_raw)
        new_key = ProductKey(tenant_id, new_raw)
        if old_key not in self._items:
            raise KeyError(old_key)
        if new_key != old_key and new_key in self._items:
            raise ValueError("target SKU already exists")

        record = self._items.pop(old_key)
        record["display_sku"] = new_raw
        self._items[new_key] = record


catalog = Catalog()
catalog.add(7, " SP-01 ", "Shirt", 10)
assert catalog.get(7, "sp-01")["stock"] == 10
catalog.update_stock(7, "Sp-01", 12)
assert catalog.get(7, "SP-01")["stock"] == 12
assert catalog.get(8, "SP-01") is None

catalog.rename_sku(7, "SP-01", "SP-02")
assert catalog.get(7, "sp-01") is None
assert catalog.get(7, "sp-02")["stock"] == 12
~~~

### 18.2. Scope of the example

The example runs purely in memory, **is single-threaded**, has no database transactions, and provides no atomicity guarantee if an unexpected error occurs mid-step. In real systems, renaming an SKU may require a **transaction** and updating referencing records, secondary caches/indices, audit logs, and conflict-handling policies.

If callers should read values **without mutating the record directly**, do not return the internal mutable dict directly as in the example; return a copy/read-only view or provide validated update methods. This rule does not change the equality/hash contract, though it affects business invariants.

### 18.3. Test suite for the mini project

Add tests covering:

1. Adding the same SKU with different casing in **the same tenant** must report a duplicate.
2. Adding the same SKU in **a different tenant** must be accepted.
3. Two equivalent Unicode strings must look up the same entry per policy.
4. Changing stock must not increase key count.
5. Renaming an SKU to another existing SKU must **not lose the old record**.
6. Saving in canonical form and reading back must preserve identity.
7. When changing normalization versions, keys at risk of merging must be detected.

### 18.4. Complexity evaluation

Assuming keys are fixed-size or hash/equality cost is treated as O(1), with n elements and a well-distributed hash:

- **add/get/update_stock:** O(1) expected per lookup/insertion.
- **rename_sku:** involves a finite number of lookup, delete, and insert operations, so also O(1) expected in this model.
- **Hash map memory:** O(n), excluding ProductRecord object size and string contents.

If an SKU has length L, constructing and normalizing a new key each time can take O(L); total time conclusions must add that cost. During rehashes or heavy collisions, operations can cost more than O(1).

## 19. Common design mistakes

| Mistake | Why is it wrong? | Prevention |
| --- | --- | --- |
| **Case-insensitive equals, case-sensitive hash** | Equal keys get different hashes | Both use the same canonical string |
| **Using identity hash for value equality** | Two objects with different identities but same identity key can hash differently | Hash the fields determining equality |
| **Hash and equality use fields inconsistently** | An extra field outside equality can give equal keys different hashes | Base hash on the same canonical key as equality |
| **Mutating a key sitting in a map** | Old position no longer matches the new hash | Immutable keys; change keys via delete–insert |
| **Using epsilon approximate comparison** | Relation is not transitive | Quantize explicitly, then compare canonical values |
| **Treating equal hashes as duplicate signal** | Collisions can occur between distinct keys | Always check equality |
| **Demanding distinct keys have distinct hashes** | Imposes an impossible requirement for large key domains | Test collision correctness and distribution quality separately |
| **Concatenating multi-field keys without boundaries** | Two different field tuples can become one string | Use tuple/record or length-prefixed serialization |
| **Fixed hash with very poor distribution** | Logically valid table, yet lookups can be very slow | Evaluate collisions and load factor |
| **Using runtime hash as a persistent ID** | Value can change across processes/versions | Store canonical key/ID, define a separate protocol |
| **Changing normalization without migration** | Old and new keys can merge or split | Audit data, rebuild indices, version rules |
| **Using mutable nested data inside a key** | Logical value can change even when outer attributes are frozen | Deep immutability for all hash-contributing fields |

### 19.1. A bug that can surface late

An application is tested with 10 keys and every query passes; later, products grow to 100,000 entries or the hash table starts rehashing. Keys that were equal yet had different hashes can get placed into different buckets, and the bug only becomes visible then.

**Lesson:** Do not take a few accidentally successful lookups as proof that the hash/equality contract is right. **Verify invariants directly on the key type definition**, then evaluate performance and realistic workloads.

## 20. Practice exercises

### Exercise 1 — Determining the implication direction

Given three statements:

1. If two keys are equal, their hashes must be equal.
2. If two keys are different, their hashes must be different.
3. If hashes are equal, the two keys must be equal.

**Task:** Which statement is a mandatory condition of a hash table? Why are the other two false?

**Hint:** Only statement 1 is the contract. Statements 2 and 3 deny collisions between different keys.

### Exercise 2 — Tracing a bucket

A toy table has m = 5 and function h(k) = k mod 5. Insert keys 2, 7, 12 with distinct values in order.

**Task:** Which bucket do they enter? When looking up 7, can we return 2's value immediately because they share a bucket?

**Hint:** All three go to bucket 2. Must check equality against candidate keys to find 7 accurately.

### Exercise 3 — Finding a bug in a class

A class defines two users as equal if they share the same lowercased email, yet hashCode/hash is computed on the raw email string.

**Task:** Give a violating data pair, state which condition fails, and show how to fix it.

**Hint:** Emails differing in letter case can be equal yet have different hashes. Use the same canonical email form in both operations. Consider whether lowercase matches business requirements.

### Exercise 4 — Immutable keys

A Product object has ID and stock; both hash and equality depend on both ID and stock. After adding Product to a set, the program increases stock.

**Task:** Why can lookup fail even though hash and equality were **initially** consistent? Propose a better design.

**Hint:** The object's hash changes because stock changed. Separate immutable **ProductKey(ID)** from mutable ProductRecord(stock).

### Exercise 5 — Floating-point approximate equality

Suppose floating-point key equality is difference under 0.1. Consider 0.00, 0.09, 0.18.

**Task:** Check reflexivity, symmetry, and transitivity; explain why this relation should not be used for hash keys.

**Hint:** 0.00 is close to 0.09, 0.09 is close to 0.18, yet 0.00 is not close to 0.18. Normalize with a documented quantization rule instead.

### Exercise 6 — Hash quality and correctness

A programmer writes a hash function that always returns 0, while writing correct equality and full collision handling.

**Task:** Can the table return correct results? Why can performance still be poor?

**Hint:** It can be logically correct. When many keys share the candidate region, each query may have to compare many keys.

### Exercise 7 — Composite keys

Two tenants 7 and 8 both have SKU **SP-01**. Another record has string fields ("ab", "c"), and another has ("a", "bc").

**Task:** Propose a key that neither merges the two tenants nor confuses the string pairs.

**Hint:** Use a tuple or record containing individual fields and the normalization-rule version; avoid naive string concatenation.

### Exercise 8 — Java equals and hashCode

A Java class overrides only equals based on user_id, keeping hashCode inherited from Object.

**Task:** Explain the potential contract violation and how to fix it. How does a record help?

**Hint:** Identity-based hash can differ from user_id equality. Override both based on the same key, or use a record with immutable components.

### Exercise 9 — C++ unordered_map

An unordered_map uses a case-insensitive **KeyEqual** yet a **Hash** that hashes raw bytes. When inserting two strings differing in case, how can the result go wrong?

**Hint:** KeyEqual returns true while Hash produces different hashes, violating key equivalence requirements. Both must rely on a common canonical form.

### Exercise 10 — Property testing

For ProductKey with tenant_id and canonical SKU, build test sets including mixed case, combining Unicode, two tenants, empty strings, many colliding keys, and value updates.

**Task:** Test **reflexivity, symmetry, transitivity**, the equality ⇒ hash condition, and lookup using an **equivalent key object with a different identity**.

**Hint:** Use pairs and triples generated from the sample set; do not require hashes to differ when keys differ. Combine property tests with dict/set tests.

### Exercise 11 — Changing normalization versions

The old version treated **ABC** and **abc** as two SKUs; the new version treats them as one. The system already contains both records.

**Task:** If you only change the hash/equality code and restart, what risks appear? Outline a brief migration plan.

**Hint:** New logical-key duplicates appear, it becomes unclear which record to keep, and old indices are stale. Classify conflicts, merge/resolve duplicates, convert representations, rebuild indices, and verify data.

### Exercise 12 — Full cost analysis

A hash map lookup has n entries, string keys of length L, and controlled load factor. In a model where uncached string hash and equality cost O(L), why shouldn't you report total query time as always O(1)?

**Hint:** Expected O(1) in **candidate count** does not mean key hashing/comparison is free. Add O(L) for creating/reading the key and comparisons as needed.

## 21. Checklist and summary

Before using a data type as a hash table key, check:

1. **Key definition:** Is it clearly stated when two records represent the same identity?
2. **Equality:** Is it reflexive, symmetric, and transitive over the valid key domain?
3. **Hash:** Do every pair of keys considered equal by equality have the same hash?
4. **Collision:** Can the table keep two distinct keys even if their hashes match?
5. **Immutability:** Are all fields participating in equality/hash stable while the key sits in the table?
6. **Normalization:** Do Unicode, case, whitespace, null, and data types have explicit policies?
7. **Multi-field keys:** Are fields and tenants separated without ambiguous serialization?
8. **Edge cases:** Have NaN, ±0.0, booleans vs. integers, and invalid values been considered?
9. **Performance:** Have load factor, collisions, hash cost, and key length been checked?
10. **Lifecycle:** When changing identity, are old keys deleted, new ones inserted, and related indices synced?
11. **Persistence:** Are real keys or IDs stored rather than runtime hashes as long-term identifiers?
12. **Testing:** Are there property tests for equality/hash, lookups with equivalent keys, and heavy collisions?
13. **Policy changes:** Is there a versioning/migration plan if identification rules change?

**Summary:** A hash table needs **two mechanisms working together**. Equality answers **"are two keys the same?"**; hashing helps find **"where should the search begin?"**. The mandatory condition is:

\[
\boxed{a=b\Rightarrow h(a)=h(b).}
\]

**The converse is false** because collisions are valid. In addition, keys must remain **stable while in the table** and equality should be an **equivalence relation**. Designing a canonical, immutable key form shared by equality and hash; testing with distinct-identity keys, Unicode data, multiple tenants, and deliberate collisions; and separating **correctness** from **hash distribution quality** form the foundation for hash tables that both look up accurately and achieve expected performance in the right data model.
