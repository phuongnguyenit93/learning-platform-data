# Untrusted Object Graph: Trust Boundaries When Deserializing Object Graphs

## 1. Concept and Learning Objectives

An **untrusted object graph** is an object graph created, reconstructed, or updated from **untrusted data**. That data may originate from an HTTP request, file upload, message queue, cache, database, cookie, session token, or integration partner. The graph can consist of multiple objects (*nodes*) connected by references (*edges*), carrying data types, properties, lists, relationships, and sometimes the ability to trigger behavior inside application libraries.

In certain object-oriented serialization formats, **deserialization** does more than read a string and return primitive values. It can instruct the runtime to **restore concrete classes, establish references, invoke specialized hooks, look up classes/constructors, or execute logic in related components**. If an attacker controls these choices, the problem becomes a **data -> object construction/lifecycle/interpreter** boundary.

This lesson belongs to the **Deserialization** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module studies injection when untrusted data is interpreted as commands, queries, or executable syntax, covering SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection, along with parameterization, output encoding, testing, and context-specific defenses.

**Core message:** Do not let input arbitrarily decide **object types, graph shape, references, initialization behavior, or business privileges**; prefer decoding into **schema-validated plain data**, then construct domain objects from application-controlled types and operations.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **serialized bytes**, **data trees**, and **object graphs** with references/identity.
2. Explain why a graph with multiple classes, hooks, and references has a larger risk surface than a simple DTO.
3. Identify **gadget chains**, polymorphic type metadata, object injection, property-based abuse, and prototype pollution.
4. Design **data-only format -> schema validation -> typed DTO -> business authorization**.
5. Know when measures like **type allowlists, deserialization filters, and size/depth/alias limits** help and understand their limitations.
6. Analyze common APIs across Python, Java, JavaScript, .NET, PHP, and YAML.
7. Test **side effects before validation**, reference cycles, resource exhaustion, and permissions on constructed objects.
8. Build a review checklist for APIs, queues, caches, stored objects, and system integrations.

## 2. What Is an Object Graph? How Does It Differ from a Data Tree?

A simple **data tree** consists of hierarchical objects/arrays/primitive values, commonly seen when parsing JSON. A broader **object graph** can contain **the same object referenced from multiple places**, cycles, concrete classes with methods and state, or objects containing other objects.

Example business scenario:

~~~text
Order
  |
  +-- customer ----> Customer(id=42)
  |                      ^
  +-- approver ---------+
  |
  +-- items ----------> [ItemA, ItemB]
  |
  +-- payment --------> PaymentMethod
~~~

Here, `customer` and `approver` may point to **the same object instance**. If the serializer supports identity/reference preservation, the data can describe that. A tree-only format can repeat two objects with identical contents, but **does not necessarily express that they are the same instance**.

### 2.1. Nodes, Edges, Identity, and Cycles

| Property | Meaning | Risk to Examine |
| --- | --- | --- |
| Node | Object/value in the graph | Node has an unexpected type or lifecycle hook. |
| Edge | Reference from object A to B | Linking to an unauthorized target. |
| Identity | Do two references point to the same instance? | Incorrect sharing/copying logic, validation bypass. |
| Cycle | A -> B -> A, or a self-reference | Recursion/stack/memory exhaustion. |
| Type | Runtime class of each node | Attacker chooses a subtype with powerful behavior. |
| Metadata | Type discriminator, reference ID, constructor args | Interpreted as instructions to create objects/graphs. |
| Collection size | Length of arrays/maps/sets and node count | DoS even if every individual field is valid. |

**Object identity differs from object equality.** Two objects with the same fields are not necessarily the same reference. If business logic relies on `===`/reference identity, or the serialization framework has its own `$id`/`$ref` mechanism, understand clearly how the graph is reconstructed.

### 2.2. Cycles Are Not Inherently a Vulnerability

A simple tree has no cycles, yet a domain model may validly have parent<->child links, graph algorithms, or cached linked objects. **The issue is not "every cycle is malicious,"** but whether the parser/serializer must handle cycles from untrusted input, has bounds, and serves a valid business use case.

### 2.3. Graph Shape Belongs to the Security Contract

Checking that every field has the right type is not enough. Ask:

- How many nodes/edges are permitted?
- Is **aliasing** a node from multiple places allowed?
- Are cycles allowed?
- Can references point to IDs outside the request/tenant?
- Which elements may be concrete objects or subtypes?
- Do any objects carry authority/capabilities such as file handles, connections, or command executors?

## 3. Boundary from Byte Stream to Domain Action

A processing flow may take the form:

~~~mermaid
flowchart TD
    A["Source: request, file, queue, cache, DB"] --> B["Limit bytes and verify provenance"]
    B --> C["Parser/Deserializer"]
    C --> D{"Does deserializer select runtime class, hook, reference?"}
    D -->|"Yes, data-controlled"| E["Untrusted object graph"]
    E --> F["Gadget/hook, side effect, or graph DoS may occur"]
    D -->|"Data-only, type allowlist"| G["Primitive tree / typed DTO"]
    G --> H["Schema + depth/count/resource limits"]
    H --> I["Construct domain model with fixed code"]
    I --> J["Authorization: actor, tenant, target, action"]
    J --> K["Permitted operation and safe downstream API"]
    F --> L["Cannot fix prior side effects with post-parse validation alone"]
~~~

**Crucial point:** In some unsafe deserializers, hooks or gadgets can execute **during deserialization**, before the application receives the object for inspection. A `validate(obj)` call placed afterward **cannot retroactively block behavior that already occurred**.

### 3.1. Independent Trust Boundaries

1. **Bytes -> parser:** input limits, format, encoding, and syntactic validity.
2. **Parser -> object type:** only the application may decide which classes/subtypes can be created.
3. **Graph -> relationships:** counts, identity, depth, cycles, and external references match the contract.
4. **DTO -> domain model:** map using explicit code; do not invoke constructors by client-provided names.
5. **Domain -> authorization:** does the actor have permission to create/modify objects and link to which resources?
6. **Domain -> downstream interpreter:** SQL, HTML, shell, templates, and XPath still require separate defenses.
7. **Events/logs -> observability:** parse errors and dumped data must not disclose secrets.

### 3.2. Security Invariant

~~~text
Accepted input
  => only approved data types and schema fields
  => bounded depth, bytes, nodes, references and work
  => no arbitrary class lookup or interpreter hook from input
  => no side effects during parsing/validation
  => every referenced domain resource is authorized
  => only intended business action is executed
~~~

This is a **requirement model**, not a rule automatically satisfied just because an API is named `deserialize` or `parse`.

## 4. Serialization Format Does Not Decide Everything

Two systems both accepting JSON can still have different trust models. The difference lies in **the parser, object mapper, and configuration**.

| Format/API | Common Model | Risk to Examine |
| --- | --- | --- |
| Plain JSON parser | Object/array/string/number/bool/null | Type/size/depth, duplicate keys, business validation; does not run native code via JSON grammar. |
| JSON + polymorphic mapper | JSON -> classes/subtypes | User-influenced type discriminator can select unintended classes. |
| Python `pickle` | Python-specific object serialization | Pickle streams can direct callable/object reconstruction; **do not use with untrusted input**. |
| Java native serialization | Object graphs via `ObjectInputStream` | Classes, deserialization hooks, gadget chains, and resource abuse. |
| YAML with object tags | Depending on loader, can instantiate custom types | Unsafe loaders can build objects; aliases can create complex graphs. |
| PHP `unserialize` | Restores PHP values/objects | Magic methods and gadget chains may be triggered. |
| .NET legacy native object serializers | Restores object graphs depending on formatter | Some legacy APIs are dangerous; avoid when data is untrusted. |
| Protobuf/Avro/schema-first | Schema-typed messages | Restricts arbitrary runtime classes, but still needs limits and authz. |

**JSON is not "always safe" and pickle does not "always lead to RCE."** More accurately: plain JSON parsers typically produce only data, though code consuming the data may have other flaws; pickle has **the capability to execute dangerous operations during unpickling**, making it unsafe for loading data from untrusted sources.

### 4.1. Safe Parser Does Not Equal Safe Downstream

~~~json
{
  "operation": "transfer",
  "accountId": "acct-b",
  "amount": 100
}
~~~

The JSON is completely valid syntactically. If the actor only owns `acct-a`, a backend that fails to check ownership has an **authorization flaw**, even though the deserializer created no dangerous objects.

### 4.2. Binary Does Not Equal Unsafe; Text Does Not Equal Safe

There are schema-first binary protocols with fixed type systems, and text formats with custom constructors/tags. Evaluate based on **the capabilities of the parser/mapper, runtime object graph, and how the result is used**, not based on whether a file ends in `.json` or `.bin`.

## 5. Gadget Chains and Impacts Occurring During Restoration

A **gadget** is an existing class/method/hook in the application or dependency that, when participating in a given deserialization flow, can perform unintended behavior. A **gadget chain** is a path combining multiple such components to turn data into a dangerous side effect.

Not every application has a viable chain. Feasibility depends on **serializer, classes on the classpath, versions, filters, graph shape, hooks, and execution environment**.

### 5.1. Why Is "Sending New Source Code" Unnecessary?

An attacker might not send new bytecode. Some deserializers allow data to **choose how existing objects are assembled** and cause library logic to process them along an existing path. Therefore:

- Blocking literal keywords like `exec` with regex does not solve the risk.
- Checking the object only after deserialization may already be too late.
- "The payload contains no code" does not prove it cannot cause side effects.
- Dependency changes can alter the gadget surface even when the endpoint is unchanged.

### 5.2. Consequence Model

| Consequence | General Condition |
| --- | --- |
| Unintended behavior execution | Runtime calls code from graph/hook/dispatcher with privileges. |
| File read or network call | Constructed component has permission to access the corresponding resource. |
| State modification | Object setters/hooks or business mapping perform side effects. |
| DoS | Overly deep/wide graph, cycles, hash/comparator behavior, CPU/RAM amplification. |
| Type confusion | Mapper/backend trusts a subtype or interface violating the contract. |
| Authorization bypass | Graph links to an unauthorized actor/tenant/resource. |

**Risk should not be evaluated solely by asking "Is there RCE?"** A graph that does not cause RCE can still leak data, break integrity, or harm availability.

### 5.3. Primary Defense

**Do not deserialize arbitrary objects from untrusted sources.** Use data-only formats and a mapped DTO allowlist; bound graph shape and ensure side effects occur **after** schema/authorization. Filters/sandboxing are supplemental layers when legacy format integration is unavoidable.

## 6. Polymorphism and Untrusted Type Metadata

In OOP, a field may be declared as an interface/base class while holding multiple subtypes. Polymorphic serialization sometimes embeds metadata in the message so the mapper knows which class to instantiate.

~~~json
{
  "type": "card",
  "payload": {
    "title": "Hello"
  }
}
~~~

**The `type` field is not inherently dangerous.** Danger arises when the mapper treats its content as **an arbitrary runtime class name** or automatically resolves classes/constructors through reflection without an allowlist.

### 6.1. Anti-Pattern: Type String -> Class Lookup

~~~text
input.type
    |
    v
runtime reflection / dynamic class loader
    |
    v
construct arbitrary subtype
    |
    v
deserialization hooks / post-processing
~~~

If the input is user-controlled, this **grants authority to select runtime types** beyond business requirements.

### 6.2. Safe Design: Discriminator -> Fixed Variant

~~~json
{
  "kind": "text",
  "data": {"text": "Hello"}
}
~~~

The application can define:

~~~text
kind = "text"    => TextBlockDto
kind = "image"   => ImageBlockDto
kind = "button"  => ButtonBlockDto
else             => reject
~~~

Do not map `kind` to a user-supplied module/class name. Each variant has a **clear schema and specific limits**; for example, an image block accepts only an authorized media asset ID, rather than creating a network downloader from a chosen URL.

### 6.3. Why Is "Any Class on the Classpath Is Fine" Wrong?

The classpath/dependencies typically contain many classes that are not domain DTOs and carry initialization logic, deserialization hooks, or strong privileges. Their presence is normal; **they do not become permitted input types** simply because they are deployed.

### 6.4. Distinguish Type Validation from Permission

Even a schema-permitted `AdminReportDto` subtype does not mean every user is allowed to create that report. **Actor, scope, target, and action** must be checked after the DTO is validated.

## 7. Graph Depth, Width, Aliases, and Cycles: Resource Risks

An object graph can exceed resource budgets even when every node belongs to an allowed class.

### 7.1. Depth

~~~text
Node
 └── child
      └── child
           └── child
                └── ...
~~~

Deserialization, recursive validation, equality checks, re-serialization, or log formatting can consume stack/CPU on abnormally deep structures.

### 7.2. Width and Cardinality

~~~text
Root
 ├── items[0]
 ├── items[1]
 ├── ...
 └── items[N]
~~~

Very large item counts can exhaust RAM/CPU, increase DB writes, or trigger cascading work. Limiting **input bytes** is necessary but not sufficient across all graph formats and transforms.

### 7.3. Alias/Reference Amplification

Some formats supporting refs/anchors can describe **multiple edges pointing to a single object**. If the application clones/expands/flattens the graph, a relatively small input can generate massive amounts of work.

### 7.4. Cycles

If input permits A -> B -> A, a traversal that does not track visited nodes may fail to terminate. It is not always necessary to forbid every cycle at the parser level; **a cycle policy, reference count/depth limits, and visited-set traversal** may be required.

### 7.5. Types of Quotas

| Quota | What Does It Protect? | Notes |
| --- | --- | --- |
| Raw bytes | Reduces input size before parser. | Does not inherently limit expansion/decompression. |
| Max depth | Reduces recursion and nested structures. | Must also be enforced in mapper/validator. |
| Max nodes | Limits total instantiated objects. | Must count aliases/refs accurately per format. |
| Max edges/references | Reduces overly connected graphs. | Prevents repeated traversal causing amplification. |
| Collection sizes | Limits arrays/maps/sets. | Set per business contract, not merely technical defaults. |
| Max string lengths | Reduces memory and downstream work. | Count according to encoding/normalization contract. |
| Time/CPU/memory | Containment when processing remains expensive. | Thread timeouts do not necessarily abort synchronous deserializers. |
| Concurrency | Prevents many jobs from saturating the service together. | Apply per-tenant/actor quotas. |

### 7.6. Verify Compatibility with the Real Library

Not every serializer exposes sufficient limit hooks. If a parser cannot enforce depth/refs/time, the options are **switching parsers/formats, limiting at another layer, or isolating in a low-privilege process**. Do not document in operations runbooks that maxdepth is enforced if the parser only enforces max-bytes.

## 8. Securing Business Relationships in the Graph

Suppose a JSON document represents an order:

~~~json
{
  "orderId": "ORD-100",
  "customerId": "customer-42",
  "reviewerId": "customer-99",
  "items": [
    {"sku": "SKU-1", "quantity": 2}
  ]
}
~~~

Every field may have the right type, yet the backend still needs to determine:

- Does `customer-42` belong to the current tenant?
- Is the actor allowed to create/modify `ORD-100`?
- Does `customer-99` have permission to act as reviewer?
- Is `SKU-1` permitted for transactions with that customer/tenant?
- Do total quantity, price, discount, and order status satisfy business rules?

**Schema-valid does not mean authorized.** Do not let input directly construct a domain graph linked to existing entities and then "save all": a user can **attach relationships to out-of-scope resources**.

### 8.1. ID References Are Not Object Capabilities

Instead of letting the client pass a full serialized `Customer` object, accept a **typed identifier** and have the server perform a controlled lookup:

~~~text
client sends customerId
    |
    v
server authenticates actor
    |
    v
server queries customer constrained by actor/tenant
    |
    v
server creates approved order relationship
~~~

If the client sends an object with `role="admin"`, that field must not automatically become **the actor's privilege** just because the mapper constructed the object.

### 8.2. Avoid Mass Assignment

A DTO that accepts every client-sent property directly and copies it into a domain entity can cause **mass assignment/overposting**: fields like `ownerId`, `approved`, `isAdmin`, or `tenantId` are overwritten unintentionally.

The defense is a **per-action field allowlist**, separating create/update DTOs from domain entities and preventing input from updating server-managed fields.

## 9. Lifecycle Hooks and Side Effects Before Validation

Some serialization frameworks allow executing logic during object restoration, for example:

- **Python pickle:** object reconstruction can reference callables; unsafe unpickling is not merely reading a structure.
- **Java native serialization:** hooks such as `readObject`, `readResolve`, `readExternal`, or logic from collections/comparators can run while reading the graph.
- **PHP unserialize:** magic methods such as `__unserialize`/`__wakeup` and subsequent lifecycle methods, depending on class/runtime.
- **.NET legacy formatters:** may involve object construction/callback/serialization behaviors depending on the API.
- **YAML object loaders:** depending on loader/tags, can instantiate objects or invoke constructors.

**Do not claim that every deserializer "calls constructors" the same way.** For instance, Java `Serializable` objects have their own restoration lifecycle and do not simply invoke the constructor of every serializable class. Always verify the exact runtime/API and actual hooks.

### 9.1. Post-Deserialization Validation Can Be Too Late

~~~text
serialized input
  -> deserialize()
     -> framework resolves object type
     -> object-reconstruction callbacks or gadget behavior
  -> validate(object)            <-- occurs after the steps above
~~~

If undesirable behavior already occurred in `deserialize()`, `validate()` cannot block it.

### 9.2. Proper Boundary

For untrusted external data: **only a fixed-structure data parser**, mapping field by field into a DTO. When legacy formats mandate native serialization, use it only with **controlled sources, least privilege, allowlists/filters, and a clear threat model**, without assuming filters eliminate every gadget.

## 10. Choosing Data-Only Formats and Typed DTOs

A preferred design is:

~~~text
Input bytes
  -> schema-aware data parser
  -> primitives + arrays/maps
  -> validate exact shape / types / limits
  -> create typed DTOs from approved classes
  -> business validation + authorization
  -> domain objects and side effects
~~~

### 10.1. A DTO Is an Input Contract, Not a Domain Entity

Example DTO with fields:

~~~json
{
  "customerId": "customer-42",
  "items": [
    {"sku": "SKU-1", "quantity": 2}
  ]
}
~~~

The server can add `ownerId`, `tenantId`, `status`, and `createdAt` from trusted context. Do not accept those fields as user-provided object properties simply because the domain model has them.

### 10.2. Reject Unknown Fields If the Contract Does Not Allow Extensions

If an order-creation endpoint accepts only `customerId` and `items`, a field like `approved` should be rejected or ignored **with a clear, tested policy**, rather than automatically assigned to the entity. For sensitive commands, **rejecting unknown fields** is usually easier to review than silent ignoring.

### 10.3. Discriminators Must Have a Fixed Allowlist

If data has `kind`, use a code-defined enum + switch/dictionary; do not build a module path, constructor name, or reflection expression from the value. Do not turn a **type label** into the ability to load arbitrary classes.

### 10.4. Resource Limits Before and After Parsing

Apply a **request byte cap** before large allocations, check schema/structure after parsing, and set **max collections/nodes/depth** per the business contract. For parsers capable of creating objects or resolving references while reading, enforce limits **directly in the parser**, not only after the tree is built.

## 11. Python: Use Data-Only JSON Instead of Unpickling External Input

### 11.1. Do Not Use Pickle for Untrusted Sources

In Python, `pickle` is a serialization format intended for specific trusted environments, **not a safe data exchange format for strangers**.

~~~python
import pickle

# UNSAFE if raw_bytes comes from requests, file uploads,
# partners, unauthenticated queues, or untrusted stored data.
# obj = pickle.loads(raw_bytes)
~~~

You do not need to present an exploit payload to understand the problem: pickle's mechanism can reconstruct objects and reference callables from serialized data; **even without a specific gadget in the example**, that capability should not be handed to external input.

**Do not fix this with a regex blocking function or module names** inside pickle bytes. Do not build a simple "safe unpickler" and declare all risk eliminated; loadable type scope and lifecycle behavior require thorough verification. The preferred solution is **not using pickle at this trust boundary**.

### 11.2. Example Parsing JSON with a Strict Contract

Suppose an order-creation API accepts data:

~~~json
{
  "customerId": "customer-42",
  "items": [
    {"sku": "SKU-1", "quantity": 2}
  ]
}
~~~

Python example that reads JSON bytes, bounds input, **rejects duplicate keys**, rejects invalid numeric values, and instantiates only fixed dataclasses:

~~~python
from dataclasses import dataclass
import json
import re

MAX_BODY_BYTES = 16 * 1024
MAX_ITEMS = 20
CUSTOMER_RE = re.compile(r"customer-[0-9]{1,12}")
SKU_RE = re.compile(r"SKU-[A-Z0-9-]{1,24}")

@dataclass(frozen=True)
class ItemInput:
    sku: str
    quantity: int

@dataclass(frozen=True)
class CreateOrderInput:
    customer_id: str
    items: tuple[ItemInput, ...]

def no_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON object key")
        result[key] = value
    return result

def reject_nonstandard_number(value):
    raise ValueError("Nonstandard JSON number")

def assert_exact_keys(value, expected):
    if type(value) is not dict or set(value) != set(expected):
        raise ValueError("Unexpected object structure")

def decode_order(raw: bytes) -> CreateOrderInput:
    if type(raw) is not bytes or not (0 < len(raw) <= MAX_BODY_BYTES):
        raise ValueError("Invalid request body")

    try:
        value = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=no_duplicate_keys,
            parse_constant=reject_nonstandard_number,
        )
    except (UnicodeDecodeError, json.JSONDecodeError,
            RecursionError) as exc:
        raise ValueError("Malformed JSON") from exc

    assert_exact_keys(value, {"customerId", "items"})
    cid = value["customerId"]
    entries = value["items"]

    if (type(cid) is not str or
        CUSTOMER_RE.fullmatch(cid) is None):
        raise ValueError("Invalid customerId")
    if (type(entries) is not list or
        not (1 <= len(entries) <= MAX_ITEMS)):
        raise ValueError("Invalid items")

    items = []
    for item in entries:
        assert_exact_keys(item, {"sku", "quantity"})
        sku, qty = item["sku"], item["quantity"]
        if (type(sku) is not str or
            SKU_RE.fullmatch(sku) is None):
            raise ValueError("Invalid SKU")
        if type(qty) is not int or not (1 <= qty <= 100):
            raise ValueError("Invalid quantity")
        items.append(ItemInput(sku=sku, quantity=qty))

    return CreateOrderInput(
        customer_id=cid,
        items=tuple(items),
    )
~~~

### 11.3. Explaining the Controls in the Example

- `json.loads` does not automatically load arbitrary Python classes from type names in JSON.
- Instantiates `ItemInput` and `CreateOrderInput` only **after** checking shape and field types.
- `object_pairs_hook` rejects duplicate keys, preventing "first wins/last wins" discrepancies across layers.
- `parse_constant` rejects non-standard JSON constants that some parsers accept.
- `type(qty) is int` rejects `true`/`false` because in Python, `bool` is a subclass of `int`.
- `MAX_ITEMS` and `MAX_BODY_BYTES` prevent certain size-inflation cases.
- `frozen=True` reduces unintended mutation after DTO creation, **without granting permissions** or replacing persistence validation.
- Regexes are small without ambiguous nested quantifiers; production systems still need input limits and ReDoS review.

### 11.4. Remaining Limitations

- A JSON parser can consume resources before code checks `len(entries)`; enforce a **body byte cap at ingress**, and parser-level depth limits or isolation may be needed for special inputs.
- Deep JSON processing needs limits and testing; in the example `RecursionError` is mapped to a rejection error, but exceptions should not be treated as a complete quota.
- Customer, SKU, or quantity data that is **schema-valid** still requires database checks against **actor/tenant/resource**.
- Do not log raw requests on parse failures if they contain personal information.
- Do not allow clients to send dataclass/type identifiers and use `globals()`/`getattr()` to choose classes for instantiation.

### 11.5. Authorization Happens After DTO Validation

~~~python
def create_order(actor, raw_body, customer_repo, order_service):
    dto = decode_order(raw_body)

    # Repository lookup must be scoped by tenant/actor.
    customer = customer_repo.get_for_actor(
        actor=actor, customer_id=dto.customer_id
    )
    if customer is None:
        raise PermissionError("Customer not accessible")

    # Price, status, tenant, and owner are decided by the server.
    return order_service.create_for_customer(
        actor=actor, customer=customer, items=dto.items
    )
~~~

This is **business API pseudocode**: `get_for_actor` and `create_for_customer` must have proper authentication/authorization implementations; they are not provided in the lesson. The main point is that **an ID from a DTO does not directly become an authorized relationship**.

## 12. YAML: Safe Loaders Reduce Object Construction, but Graphs Still Need Limits

YAML supports mappings, sequences, scalars, and **anchors/aliases**. Depending on the loader, YAML tags can request creating objects of runtime classes.

### 12.1. Unsafe Loaders and Custom Object Tags

Some YAML loaders have modes that load arbitrary objects or invoke constructors. Do not use those configurations for user/partner documents. With **PyYAML**, `yaml.safe_load` restricts recoverable data types compared to unsafe loaders.

~~~python
import yaml

def read_simple_yaml(raw: bytes):
    if type(raw) is not bytes or not (0 < len(raw) <= 8192):
        raise ValueError("Invalid YAML size")

    data = yaml.safe_load(raw)
    if type(data) is not dict:
        raise ValueError("Expected YAML mapping")
    return data
~~~

**The example above is not a complete validator**: it does not check shape/keys/values, graph depth/aliases, node count, or business authorization. Specific schema validation must be added before using the result.

### 12.2. Anchors/Aliases Can Create Graphs, Not Just Trees

YAML lets a node be defined and referenced again. A loader can create **shared references** or cycles, depending on syntax/implementation. Even without building custom Python classes, this graph can cause **deep merge, flatten, recursive walk, or re-serialization** code to consume excessive resources.

### 12.3. Avoiding Infinite Traversal

For an already created graph, if walking is required to verify business invariants, you must **track visited object identities** or reject aliases/cycles when the use case permits only trees.

~~~python
def validate_tree_shape(root, max_nodes=200, max_depth=10):
    # Post-parse check; does not replace parser-level limits.
    stack = [(root, 0)]
    visited = set()
    nodes = 0

    while stack:
        value, depth = stack.pop()
        if depth > max_depth:
            raise ValueError("Tree too deep")

        nodes += 1
        if nodes > max_nodes:
            raise ValueError("Too many values")

        if type(value) in (dict, list):
            identity = id(value)
            if identity in visited:
                # This contract forbids aliases or cycles.
                raise ValueError("Shared references or cycle")
            visited.add(identity)

            children = (
                list(value.keys()) + list(value.values())
                if type(value) is dict else value
            )
            stack.extend((child, depth + 1) for child in children)

        elif type(value) not in (str, int, float, bool, type(None)):
            raise ValueError("Unsupported scalar type")
~~~

**Limitation:** The code above allocates key/value lists and runs after the loader has already built the graph; it **cannot retroactively prevent resource exhaustion in the loader**. If YAML is sent by an untrusted source and risk is high, enforce **parser limits, reject unsupported tags/aliases, or isolate**, rather than only traversing the graph post-parse. Values like timestamps/binary produced by a safe loader should be handled per a dedicated schema rather than trusted by default.

### 12.4. Defining "Safe" by Use Case

`safe_load` addresses **reducing arbitrary object construction**, not guaranteeing every YAML document is cheap to parse or business-valid. If the product only needs a narrow config, **JSON or a typed config schema** is often simpler than YAML with aliases/tags.

## 13. Java: Native Serialization and the Limits of Class Filtering

`java.io.ObjectInputStream` can restore object graphs via native Java serialization. Classes can have deserialization hooks and associated logic. **Do not read untrusted native serialization streams** simply because they arrive over a TLS connection or internal queue.

### 13.1. Anti-Pattern

~~~java
// UNSAFE if data is from a request or untrusted source.
// ObjectInputStream in = new ObjectInputStream(inputStream);
// Object obj = in.readObject();
~~~

Do not deserialize a graph and use `instanceof AllowedDto` as the sole safeguard: side effects during graph reading can occur **before** checking the root object's type.

### 13.2. ObjectInputFilter Is a Supplemental Restriction Layer

Java provides **serialization filtering** (e.g., per JEP 290, extended in certain JDKs) to restrict object types/depth/refs/bytes while reading. When a legacy native format must be processed, configure a **strict filter** for concrete classes.

Illustrative filter logic example:

~~~java
import java.io.ObjectInputFilter;

ObjectInputFilter filter = info -> {
    if (info.depth() > 8 ||
        info.references() > 200 ||
        info.streamBytes() > 65536 ||
        info.arrayLength() > 1000) {
        return ObjectInputFilter.Status.REJECTED;
    }

    Class<?> type = info.serialClass();

    // Not every callback contains a class; still check limits first.
    if (type == null) {
        return ObjectInputFilter.Status.UNDECIDED;
    }
    if (type == com.example.dto.OrderTransfer.class ||
        type == java.lang.String.class) {
        return ObjectInputFilter.Status.ALLOWED;
    }

    return ObjectInputFilter.Status.REJECTED;
};

// After creating ObjectInputStream for a controlled source:
// input.setObjectInputFilter(filter);
// Object result = input.readObject();
~~~

**Important:** This is only an **illustrative pattern**. A real graph may contain arrays, collections, enums, primitive arrays, or legitimate helper types and must be analyzed accurately. Do not copy a filter and ignore errors when it rejects the graph, nor arbitrarily broaden it to `java.*` or `*`. An allowlisted class can still have **side effects or logic bugs**.

### 13.3. Filters Do Not Turn Unsafe Serialization into Data-Only

- Filters operate according to the respective JDK's mechanisms and callback contracts, without necessarily verifying all property values/domain relationships.
- A class in the allowlist **is not inherently safe** if its hooks are dangerous.
- An object graph can cause DoS through structures or behaviors not covered by the filter.
- Classpath/dependency changes can alter gadget chain feasibility.
- Other deserialization methods in the same application might not use this filter.

**Prefer replacing native serialization at external boundaries with JSON/Protobuf/Avro and well-designed DTOs.**

### 13.4. Java Deserialization Does Not Invoke Every Constructor

For Java `Serializable` objects, the runtime has a special restoration lifecycle; not every serializable class's constructor is called the way `new` normally works. It is the hooks/deserialization behaviors and collection logic that need review. Avoid writing security rules like "just make sure constructors do nothing dangerous."

## 14. Java/Jackson: Polymorphic Mapping Boundaries

With a JSON mapper like Jackson, binding JSON to **a fixed DTO class** typically has a different surface than enabling **polymorphic default typing** for arbitrary class names.

### 14.1. Map to a Fixed Type

~~~java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.json.JsonMapper;
import java.util.List;

record ItemInput(String sku, int quantity) {}
record CreateOrderInput(String customerId, List<ItemInput> items) {}

ObjectMapper mapper = JsonMapper.builder()
    .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
    .build();

// Body has already been size-limited by the HTTP layer.
// Bind only to a concrete DTO, never use arbitrary class names from input.
CreateOrderInput dto =
    mapper.readValue(jsonBody, CreateOrderInput.class);
~~~

**Post-mapping** checks must verify nulls, collection limits, string constraints, numeric ranges, duplicates if required by contract, and actor/tenant authorization. `FAIL_ON_UNKNOWN_PROPERTIES` helps reduce overposting via unknown fields, but **does not automatically make the graph business-valid**; the mapper can still invoke constructors/setters of **the chosen class**.

### 14.2. Polymorphic Type Identifiers Need Fixed Mapping

If an endpoint has multiple variants, use an **explicit discriminator** such as `kind="text"` or `kind="image"`, then map to **an audited set of DTOs**. Jackson supports multiple type metadata mechanisms and `PolymorphicTypeValidator` in corresponding APIs. Configuration depends on version; do not enable broad default typing letting JSON choose arbitrary class names.

A simple application policy:

~~~text
kind = "text"  -> TextBlockInput
kind = "image" -> ImageBlockInput
other          -> reject
~~~

For each subtype, check schema/authorization individually. **A broad package-prefix allowlist** may still include unintended classes; prefer a concrete list of subtypes whenever possible.

### 14.3. Do Not Let Input Choose the Target Class via Reflection

~~~text
// Anti-pattern concept, not a recommended Java API:
className = json["class"]
type = Class.forName(className)
mapper.readValue(json, type)
~~~

That grants input the ability to select any class present in the runtime. Replace with **enum -> explicit classes**, without deriving class names from strings.

### 14.4. Reject Structural Discrepancies and Duplicate Keys

JSON parsers can handle duplicate keys differently. If a gateway/WAF and Jackson mapper disagree on "first wins/last wins," a field like `role` or `tenantId` can become ambiguous. For sensitive fields, configure appropriate duplicate-detection or parser-level validation; setting `FAIL_ON_UNKNOWN_PROPERTIES` alone does not resolve duplicates.

## 15. JavaScript/Node.js: JSON.parse Does Not Cause Prototype Pollution on Its Own

JavaScript `JSON.parse` decodes JSON into primitives/arrays/objects. **Simply parsing a JSON string containing the `__proto__` key does not mean every object's prototype has been polluted.** Risk usually arises when code or libraries **deep-merge, copy properties, resolve paths, or write dynamic keys** in ways that can affect the prototype chain.

### 15.1. Anti-Pattern Example with Dynamic Property Merge

~~~javascript
const input = JSON.parse(
  '{"__proto__":{"isAdmin":true}}'
);

// AVOID: copying all user-supplied keys into an object with a prototype.
// Depending on API/runtime, __proto__ may affect the target's prototype.
const target = {};
Object.assign(target, input);
~~~

Do not assert this snippet modifies global `Object.prototype` in every runtime; the issue can be **the target object's prototype** being altered via an inherited setter. Recursive merge libraries can produce different effects depending on implementation.

### 15.2. Pick Fields Explicitly and Check Exact Shape

~~~javascript
const MAX_ITEMS = 20;

function isRecord(value) {
  return value !== null &&
    typeof value === "object" &&
    !Array.isArray(value) &&
    Object.getPrototypeOf(value) === Object.prototype;
}

function parseCreateOrderData(jsonText) {
  if (typeof jsonText !== "string" ||
      new TextEncoder().encode(jsonText).length > 16384) {
    throw new TypeError("Invalid request size");
  }

  const input = JSON.parse(jsonText);

  if (!isRecord(input)) {
    throw new TypeError("Expected object");
  }

  const keys = Object.keys(input).sort();
  if (JSON.stringify(keys) !==
      JSON.stringify(["customerId", "items"])) {
    throw new TypeError("Unexpected fields");
  }

  if (typeof input.customerId !== "string" ||
      !/^customer-[0-9]{1,12}$/u.test(input.customerId) ||
      !Array.isArray(input.items) ||
      input.items.length < 1 ||
      input.items.length > MAX_ITEMS) {
    throw new TypeError("Invalid order input");
  }

  const items = input.items.map((item) => {
    if (!isRecord(item) ||
        Object.keys(item).sort().join(",") !==
          "quantity,sku" ||
        typeof item.sku !== "string" ||
        !/^SKU-[A-Z0-9-]{1,24}$/u.test(item.sku) ||
        !Number.isInteger(item.quantity) ||
        item.quantity < 1 ||
        item.quantity > 100) {
      throw new TypeError("Invalid item");
    }

    return {
      sku: item.sku,
      quantity: item.quantity
    };
  });

  return {customerId: input.customerId, items};
}
~~~

This is a **data-only DTO contract**, allowing no dynamic class creation or arbitrary key merging. Using `TextEncoder` to measure UTF-8 bytes is illustrative; **request byte limits are still best enforced at HTTP ingress before loading the whole body into RAM**.

### 15.3. Limitations of the JavaScript Example

- Default `JSON.parse` can accept duplicate keys with specific semantics; if the application requires rejecting duplicates, use an appropriate parser/validation at ingress rather than only `Object.keys` post-parse.
- `TextEncoder().encode` creates a byte copy in memory; for very large payloads, apply streaming caps beforehand.
- `isRecord` relies on the prototype of plain JSON objects; if the data source is structured clone, cross-realm, or custom objects, a different adapter/contract is needed.
- `Number.isInteger` does not guarantee safety for all large values; check bounds, and use typed decimal/integer handling if high precision is needed.
- Post-parse DTO objects still require **tenant/resource authorization**; the returned object is not an authorized domain entity.

### 15.4. Special Key Names to Handle by Use Case

Strings such as `__proto__`, `prototype`, or `constructor` can be dangerous with certain dynamic merge/path APIs. A better approach is **disallowing any arbitrary keys** when the schema only needs `customerId` and `items`. If a feature truly needs a free-form key map, use `Map` or a null-prototype dictionary with a key policy, never accessing/writing arbitrary property chains on objects holding privileges.

## 16. .NET: Avoid Legacy Object Formatters, Prefer Typed JSON

Legacy native deserializers like **BinaryFormatter** are considered unsuitable for untrusted data and have been restricted or removed in modern runtimes. For new APIs, use **System.Text.Json** or a data format with a fixed schema.

### 16.1. Typed DTO Example Using System.Text.Json

~~~csharp
using System;
using System.Collections.Generic;
using System.Text.Json;
using System.Text.Json.Serialization;

public sealed record ItemInput(string Sku, int Quantity);
public sealed record CreateOrderInput(
    string CustomerId,
    List<ItemInput> Items
);

public static class OrderInputParser
{
    public static CreateOrderInput Parse(ReadOnlySpan<byte> raw)
    {
        if (raw.Length == 0 || raw.Length > 16384)
            throw new ArgumentException("Invalid body size");

        var options = new JsonSerializerOptions
        {
            PropertyNameCaseInsensitive = false,
            MaxDepth = 16,
            UnmappedMemberHandling =
                JsonUnmappedMemberHandling.Disallow
        };

        var result =
            JsonSerializer.Deserialize<CreateOrderInput>(
                raw, options
            );

        if (result is null ||
            result.CustomerId is null ||
            result.Items is null ||
            result.Items.Count == 0 ||
            result.Items.Count > 20)
            throw new ArgumentException("Invalid order");

        // Still need to validate SKU, quantity, and ID per contract.
        return result;
    }
}
~~~

`JsonUnmappedMemberHandling.Disallow` illustrates a **.NET 8+** API; on older runtimes use an equivalent configuration/API or validate fields with an appropriate parser. `MaxDepth` limits parser depth, yet list/string limits and **actor/tenant authorization** checks are still required.

### 16.2. Notes on Polymorphism and Converters

A custom `JsonConverter` or polymorphism configuration can do more than primitive parsing. If a converter accepts input and **resolves types, accesses the filesystem/network, or calls services**, it becomes an **interpreter hook** requiring audit. Prefer pure, bounded converters without side effects.

### 16.3. Do Not Allow All Classes via a Binder

With legacy native serialization, an overly broad custom type binder or class resolver **does not establish a safe trust boundary**. It is better to migrate to typed DTOs; if legacy formats from controlled sources must remain supported, use strong isolation, dependency review, implementation-specific filters/allowlists, and a deprecation plan.

## 17. PHP: Unserialize and Magic Methods

In PHP, `unserialize` can reconstruct PHP objects from serialized data; depending on available classes, magic methods such as `__unserialize`, `__wakeup`, or later logic can produce unexpected behavior.

### 17.1. Do Not Deserialize PHP Objects from Requests

~~~php
<?php
// AVOID for data from untrusted requests/queues:
// $value = unserialize($userSuppliedBytes);
~~~

An option like `allowed_classes` can **reduce the scope of restorable classes**, but should not be viewed as a replacement for data-only formats/schemas/authorization or as a guarantee eliminating all resource risks.

### 17.2. Prefer json_decode and Shape Validation

~~~php
<?php
function parseOrder(string $raw): array {
    if (strlen($raw) === 0 || strlen($raw) > 16384) {
        throw new InvalidArgumentException("Invalid body size");
    }

    $data = json_decode(
        $raw,
        true,
        16,
        JSON_THROW_ON_ERROR
    );

    if (!is_array($data)) {
        throw new InvalidArgumentException("Expected object");
    }
    $keys = array_keys($data);
    sort($keys, SORT_STRING);
    if ($keys !== ["customerId", "items"]) {
        throw new InvalidArgumentException("Unexpected structure");
    }

    if (!is_string($data["customerId"]) ||
        !preg_match('/^customer-[0-9]{1,12}$/D',
                    $data["customerId"]) ||
        !is_array($data["items"]) ||
        !array_is_list($data["items"]) ||
        count($data["items"]) < 1 ||
        count($data["items"]) > 20) {
        throw new InvalidArgumentException("Invalid order input");
    }

    foreach ($data["items"] as $item) {
        if (!is_array($item)) {
            throw new InvalidArgumentException("Invalid item shape");
        }
        $itemKeys = array_keys($item);
        sort($itemKeys, SORT_STRING);
        if ($itemKeys !== ["quantity", "sku"] ||
            !is_string($item["sku"]) ||
            !preg_match('/^SKU-[A-Z0-9-]{1,24}$/D',
                        $item["sku"]) ||
            !is_int($item["quantity"]) ||
            $item["quantity"] < 1 ||
            $item["quantity"] > 100) {
            throw new InvalidArgumentException("Invalid item");
        }
    }

    return $data;
}
~~~

**Example limitations:** `json_decode(..., true)` turns both JSON objects and arrays into PHP arrays; `array_is_list` (PHP 8.1+) helps verify lists but does not prove every JSON shape is completely equivalent. Duplicate-key policies in the parser, versioning/schema handling, and customer/tenant authorization are still required. Do not copy verbatim into a production API without verifying the actual contract and runtime.

## 18. Signed/Encrypted Payloads and Stored Data: Provenance Still Matters

A system may rely on **HMAC, digital signatures, encryption, or TLS** to protect serialized data. They serve certain origin/integrity/transport confidentiality goals, but **they do not turn arbitrary object deserialization into a data-only parser**.

### 18.1. Where Does Byte Authentication Help?

If a session cookie contains an opaque token/HMAC-protected data, the backend can detect client tampering **before processing semantic content**. That is an important control. However:

- Keys can leak or be rotated improperly.
- Internal channels/producers can still have bugs or be compromised.
- Old payloads can be replayed without expiry/nonce/version policies.
- The format may still contain class names/gadgets even when bytes come from an authenticated source.
- Decoding/deserializing before verifying the signature can cause side effects **before authentication**.

**The order should be:** check size/format limits -> verify integrity/origin with minimal parsing if the protocol requires -> decode into typed data -> validate/authorize. Avoid native object deserialization just to extract a field needed for signature verification.

### 18.2. Database/Queue Data Is Not Automatically Trusted

A payload in Redis, a database, or a queue may originate from a previous public API or a low-privilege producer. **Stored deserialization** is a second-order trust boundary: input saved today is read by a higher-privilege worker tomorrow.

### 18.3. Zero Trust Against Graph Replay

Do not let old serialized data restore **capabilities, session objects, file handles, or actor privileges** without re-verifying against the current context. Prefer storing **opaque IDs, versioned DTOs, and data state**, while privileges and service dependencies are constructed from server context at processing time.

## 19. When a Real Graph Is Needed: Use Schema-Validated Node IDs and Edge Lists

Not every system can replace an object graph with a tree. Workflows, dependency graphs, diagrams, or access-control models may legitimately require multiple nodes, shared references, and cycles. **You can still accept a graph from the client without accepting arbitrary runtime object serialization.**

### 19.1. Represent the Graph as Plain Data

Example workflow:

~~~json
{
  "version": 1,
  "nodes": [
    {"id": "start", "kind": "start"},
    {"id": "review", "kind": "review"},
    {"id": "done", "kind": "finish"}
  ],
  "edges": [
    {"from": "start", "to": "review"},
    {"from": "review", "to": "done"}
  ]
}
~~~

This is a **list of data records**, requiring no client-supplied Java/Python/PHP class names, object addresses, methods, or constructors. The application can use the schema itself to define allowed nodes/edges.

### 19.2. Validate Structure Before Graph Construction

Required conditions:

1. Root contains exactly `version`, `nodes`, and `edges`.
2. `nodes`/`edges` are lists with bounded sizes.
3. Each node ID is a string with length/charset limits and is **unique**.
4. `kind` belongs to a fixed enum; never map to arbitrary runtime classes.
5. Every edge source/destination **points to a node ID that exists in the graph**.
6. No out-of-contract fields such as `executeClass` or `runOnLoad`.
7. If only a DAG is allowed, **cycles are rejected using a bounded-cost graph algorithm**.
8. If cycles are permitted, every traversal must have a visited-set/budget.
9. The actor has permission to create the workflow and link referenced resources.
10. Only after validation are business objects and side effects created.

### 19.3. Data-Only JavaScript Graph Validation Example

~~~javascript
const ALLOWED_KINDS = new Set(["start", "review", "finish"]);
const MAX_NODES = 100;
const MAX_EDGES = 200;

function isRecord(value) {
  return value !== null &&
    typeof value === "object" &&
    !Array.isArray(value);
}

function validateWorkflowGraph(input) {
  if (!isRecord(input) ||
      input.version !== 1 ||
      !Array.isArray(input.nodes) ||
      !Array.isArray(input.edges) ||
      input.nodes.length > MAX_NODES ||
      input.edges.length > MAX_EDGES) {
    throw new TypeError("Invalid workflow structure");
  }

  const ids = new Set();

  for (const node of input.nodes) {
    if (!isRecord(node) ||
        typeof node.id !== "string" ||
        !/^[a-z][a-z0-9-]{0,31}$/u.test(node.id) ||
        !ALLOWED_KINDS.has(node.kind) ||
        Object.keys(node).sort().join(",") !== "id,kind" ||
        ids.has(node.id)) {
      throw new TypeError("Invalid workflow node");
    }
    ids.add(node.id);
  }

  for (const edge of input.edges) {
    if (!isRecord(edge) ||
        typeof edge.from !== "string" ||
        typeof edge.to !== "string" ||
        Object.keys(edge).sort().join(",") !== "from,to" ||
        !ids.has(edge.from) ||
        !ids.has(edge.to)) {
      throw new TypeError("Invalid workflow edge");
    }
  }

  // Business rules such as "single start", "finish reachable",
  // no cycles, and authorization must be checked separately.
  return {
    nodes: input.nodes.map(n => ({id: n.id, kind: n.kind})),
    edges: input.edges.map(e => ({from: e.from, to: e.to}))
  };
}
~~~

**Limitations:** This is a validation example for **data-only objects already produced by a trusted JSON parser**. Byte/depth/duplicate-key limits at ingress, exact root fields, maximum string lengths, and additional workflow rules are needed. `isRecord` here only checks that the object is not an array; if inputs could be objects with custom prototypes outside JSON, apply **type/prototype checks** as shown in the earlier JavaScript section.

### 19.4. If the Graph Must Be a DAG

**Topological sort / Kahn's algorithm** can be run on node IDs; if all nodes cannot be processed, the graph has a cycle. With \(V\) nodes and \(E\) edges, the algorithm can run in O(V+E) using appropriate adjacency lists/indegree counters. This is **easier to budget** than recursive traversal without a visited set.

### 19.5. Distinguish Graph References from Resource References

An edge `"from":"start","to":"review"` points to **a node ID within the same request**. A field `"targetAccountId":"acct-123"` points to **an external domain resource**. The latter requires an **authorization lookup** per actor/tenant, not just `ids.has(...)`.

## 20. Do Not Put Capabilities into the Input Graph

A domain object may hold **service dependencies** such as a filesystem, repository, HTTP client, payment gateway, or command runner. Those are **capabilities** granted by the application, not data for the client to assemble.

### 20.1. Anti-Pattern: Hydrate Privileged Domain Objects from Payload

~~~text
client data
  -> class name + constructor args + config fields
  -> instantiate service-backed object
  -> call onLoad / afterDeserialize / execute
~~~

Even if a class is audited individually, allowing input to **choose how services are wired** or trigger behavior can still violate the trust boundary.

### 20.2. Translate Data into a Server-Chosen Command

~~~text
Client:
  {"kind":"sendNotification", "templateId":"welcome"}

Server:
  authenticate actor
  validate command schema
  authorize templateId, recipient and operation
  resolve approved service dependency
  perform action with idempotency/transaction controls
~~~

Input chooses a **business intent** from an allowlist, not a class with a `send()` method or a path to an executable module.

### 20.3. Separate DTOs from the Dependency Injection Container

Do not bind generic input directly into a DI container, factory registry, or service locator using a name/type from input. Dependencies should be injected into handlers **chosen by the server** after authorization. A field named `handler` containing a string does not cause RCE by itself; the risk is **code consuming it as a class/callable locator**.

## 21. Object Graph Consistency: Right Types Are Not Enough

Many business logic flaws occur when a graph is syntactically valid yet **inconsistent in its relationships**.

### 21.1. Owner/Tenant Relationships

~~~text
Order.tenant = Tenant A
Order.customer -> Customer from Tenant B
Order.items -> SKU only available in Tenant C
~~~

A graph may contain entirely valid class names and field types while still violating **domain invariants and authorization boundaries**.

### 21.2. The Same Object Appearing Twice

If a message contains the same `id` with two records of differing content:

~~~json
{
  "nodes": [
    {"id": "review", "kind": "review"},
    {"id": "review", "kind": "finish"}
  ]
}
~~~

The application must **reject duplicate IDs**, rather than letting layer A take the first record and layer B take the last. If a graph format has explicit aliases/references, define whether a reference may point multiple times and **which exact record it must point to**.

### 21.3. Cycles and Traversal

A workflow with a cycle is invalid if the specification requires a DAG; in a general graph model, cycles may be valid. **The business contract must decide**, rather than letting a deserializer silently "fix" it by cutting edges or copying objects unrecorded.

### 21.4. Transactional Invariants

After graph validation, side effects may span multiple DB writes. Use transactions/idempotency and recheck permissions in race-condition windows. Schema validation does not handle cases where a target changes tenants or is deleted before commit.

### 21.5. Do Not Trust Client-Supplied Graph State Flags

Fields like `isVerified`, `approvedAt`, `isAdmin`, `ownerId`, `status`, `workflowCompleted`, or `lastPaymentId` are typically server-managed. Do not accept them in create/update DTOs if the actor lacks capability to modify them.

## 22. Versioning and Migration of Serialized Data

Serialized data can outlive an application version. If a service stores **raw native object graphs** in cache/database, upgrading code/dependencies can introduce compatibility and security issues.

### 22.1. Versioned Data Contract

A simple message:

~~~json
{
  "schemaVersion": 2,
  "order": {
    "customerId": "customer-42",
    "items": [{"sku": "SKU-1", "quantity": 2}]
  }
}
~~~

The server maps `schemaVersion` to **a deployed set of schemas/DTOs**, never using a version string to construct arbitrary paths, class names, URLs, or dynamic imports.

~~~text
version = 1 -> approved OrderV1Decoder -> mapped to current DTO
version = 2 -> approved OrderV2Decoder -> mapped to current DTO
other       -> reject with unsupported version
~~~

### 22.2. Do Not Rehydrate Legacy Objects Just to Migrate

If a migration reads historical data from a database, do not assume it is trusted simply because it resides in an internal system. If legacy data was created by a low-privilege API or via an unsafe library, **a high-privilege migration worker** can create opportunities for second-order deserialization vulnerabilities.

### 22.3. Safe Migration Strategy

1. Inventory formats, producers/consumers, and access rights.
2. Identify which legacy versions genuinely need support.
3. Reduce privileges of the migration worker; isolate if a legacy format must be read.
4. Convert to **data-only typed DTOs**, not arbitrary native objects.
5. Check sizes/depth/types/IDs and authorization in the new context.
6. Write new data with explicit version/schema, checking hashes/integrity as needed.
7. Manage rollbacks and deprecation; do not permanently re-enable unsafe deserializers.

### 22.4. Do Not Write Object Graphs Containing Active Services into Sessions/Caches

Session state should store user/session identifiers, verified scopes/claims with expiry, and **minimal plain data**. Database connections, service instances, or objects holding capabilities are unsuitable for serialization into state that clients or other workers can read/write.

## 23. Trust Boundaries Across Event Buses, Queues, and Caches

A payload moving from an API into a queue and read by a worker can change **privilege levels** across hops:

~~~mermaid
flowchart TD
    A["Untrusted HTTP input"] --> B["API validation"]
    B --> C["Queue event / cache record"]
    C --> D["Worker with DB/network capabilities"]
    D --> E["Deserialization + business processing"]
    E --> F["Side effects"]
    C -. "Persistence does not grant trust" .-> G["Revalidate schema, identity, permissions"]
    G --> E
~~~

### 23.1. What Should the Worker Check?

- Event type/version in allowlist.
- Producer identity/authentication when the system provides corresponding mechanisms.
- Data-only schema and size before parsing.
- Only required DTO variants, no arbitrary class names.
- Idempotency key, replay/expiry, or event ordering per workflow.
- Resource ownership/tenant checks at the time **the worker executes**.
- Failure handling/poison-message queue and retry budget.

### 23.2. "Internal Only" Is Not a Reason to Skip Validation

A queue may receive data from multiple services with varying trust levels. A compromised or misconfigured service can emit events affecting the worker. Do not use arbitrary native object formats just because a queue lives inside a VPC.

### 23.3. Retry Loops Amplify DoS

A payload causing a deserializer to burn CPU/memory may be retried continuously by the queue. Protect using **attempt limits, dead-letter queues, quota-bounded backoff, and poison-message handling**, never infinitely re-queuing the same message after parse failures.

### 23.4. Cache Serialization

A cache key may be influenced by multiple actors or poisoned through stored user data. If reading cache then deserializes a native object graph, an attacker can gain a **second-order** path via the cache write path. Enforce cache key namespacing, provenance, access control, and data-only formats.

## 24. Defense in Depth and What Must Not Be Mistaken for a Complete Solution

| Layer | Role | Does Not Replace |
| --- | --- | --- |
| **Avoid unsafe native formats** | Eliminates a class of object construction/gadget risks at the boundary. | Does not replace business/schema checks. |
| Data-only parser | Keeps input in format primitives/containers. | Does not guarantee resource limits by itself. |
| Typed DTO/schema | Restricts fields, types, enums, collection sizes. | Does not check authorization by itself. |
| Exact subtype allowlist | Prevents input from picking arbitrary runtime classes. | Does not prove every allowed class is harmless. |
| Graph limits | Bounded depth/nodes/edges/refs/aliases. | Does not replace type safety or authz. |
| Object filters | Reduces classes/cost in legacy deserializers. | Does not make unsafe native graphs plain data. |
| Format integrity | HMAC/signatures/producer authentication. | Does not fix unsafe decoders or bugs in trusted producers. |
| Isolation | Reduces parser worker privileges, file/network limits. | Does not replace semantic validation. |
| Domain validation | Relationship, invariant, ownership checks. | Does not undo side effects of unsafe deserialization. |
| Safe downstream APIs | SQL parameters, output encoding, no code eval. | Does not prevent graph DoS from an earlier parser. |
| Observability | Detects anomalies, supports incident triage. | Does not make a currently processed payload safe. |

### 24.1. Layered Defense Order

**Preferred architecture:** never allow input to pick arbitrary runtime classes -> use a data-only parser -> enforce schema and graph budgets -> build domain objects with trusted code -> check permissions -> perform side effects.

### 24.2. Do Not Rely Solely on a Class-Name Blacklist

Gadgets/unsafe behavior can appear in new classes after a dependency update. Blacklisting a few class names lacks coverage. Use a **strict allowlist** and, more importantly, **avoid dynamic native object construction**.

### 24.3. Input Byte Quotas Are Necessary but Not Sufficient

A small payload can construct a graph with many aliases, causing deep traversal, lazy computation, or re-serialization to blow up. Limit **actual work and graph structure** where the engine permits, paired with isolation when bounds cannot be proven.

## 25. Resource Controls and Operational Containment

### 25.1. Limits Along the Request Path

| Point | Controls | Invariant |
| --- | --- | --- |
| API gateway | Body bytes, content type, rate limit, timeout | Input exceeding limits never enters the parser. |
| Decompress/decode | Max expanded bytes, encoding validity | Cannot turn a small payload into oversized data. |
| Parser/deserializer | Depth, refs, collections, class policy | Cannot construct an out-of-budget object graph. |
| Mapper/validator | Iterative/visited traversal, max work | Never infinite on shared refs/cycles. |
| Worker/process | CPU, memory, wall-clock, concurrency | A single payload cannot exhaust the service. |
| Database/actions | Transactions, tenant limits, idempotency | Graph cannot cause unauthorized side effects. |
| Logging/telemetry | Structured events, redaction, quotas | Never logs raw PII/secrets or recursive graph dumps. |

### 25.2. Timeout Differs from Computation Cancellation

An HTTP deadline may only stop waiting for a response while the deserializer continues running synchronously on the worker. For a format or graph whose complexity cannot be guaranteed, you may need **terminable process isolation**, file/network restrictions, and limits on concurrent jobs.

### 25.3. Serializing Object Graphs for Logging Can Cause Further DoS

On deserialization failure, **do not automatically call `toString()`/`repr()`/deep JSON serialization on the entire graph**. A graph with cycles, getters, or recursive methods can slow down logging, overflow the stack, or trigger side effects. Log metadata: request ID, schema version, reason code, size, and authenticated caller identity.

### 25.4. Memory and Garbage Collection

A large graph does more than occupy RAM at parse time; it can increase GC pressure, latency, and queue backpressure. Monitor **peak allocations, retained memory, GC pauses, parsed objects/request, and queue depth**, not only average parse time.

## 26. Testing Untrusted Graphs: Matrix

| Category | Input/Scenario | Expected Result |
| --- | --- | --- |
| Valid DTO | Correct fields/types/bounds | Parses, validates, and maps correctly. |
| Missing field | Missing required field | Rejected before domain action. |
| Unknown field | Added `ownerId`/`isAdmin` | Rejected or handled per explicit policy. |
| Wrong type | String instead of number, object instead of string | Rejected, no ambiguous coercion. |
| Duplicate key | JSON/YAML with the same key twice | Consistent parser policy, no first/last mismatch. |
| Polymorphic type | `kind` outside enum | Does not instantiate out-of-allowlist class. |
| Class name injection | Field requesting arbitrary runtime class | No dynamic class resolution from input. |
| Allowed subtype | Approved DTO subtype | Still validates fields/authorization. |
| Unexpected constructor/hook | Legacy object format with lifecycle behavior | Hooks not called from untrusted input; tested in isolation. |
| Deep nesting | Hundreds of nested levels | Rejected by parser/max-depth quota. |
| Wide collection | List with very many nodes/items | Rejected by size/cardinality limit. |
| Alias fanout | Multiple refs pointing to shared node | Enforces alias policy/visited-set and bounded work. |
| Cycle | A -> B -> A | Rejected if contract allows only DAGs; no infinite traversal. |
| Duplicate node IDs | Two nodes with same ID, differing content | Ambiguous graph rejected. |
| Dangling edge | Edge pointing to non-existent ID | Rejected before graph construction. |
| Cross-tenant reference | Graph pointing to another tenant's resource | Rejected by backend authorization. |
| Mass assignment | Input sends `approved`/`tenantId` | Does not update server-owned fields. |
| Prototype key | `__proto__`/`constructor` in dynamic key | Not merged into privileged objects. |
| Stored payload | Cache/DB holds data from old user | Consumer still revalidates contract. |
| Queue retry | Message repeatedly fails parsing | Retry budget/dead-letter policy activates. |
| Signed payload | Signature failure/replay/expired | Rejected before semantic deserialization. |
| Resource budget | XML/YAML/graph exceeding CPU/RAM | Process/worker bounded, does not stall service. |
| Serializer upgrade | Runtime/dependency changed | Contract/security tests re-run. |
| Logging error | Error containing raw graph/secret | Log leaks no sensitive data and does not recurse. |

### 26.1. Two Properties to Prove Independently

**Parsing safety:** No arbitrary type/hook execution, external resource access, or resource budget violation from untrusted input.

**Business safety:** A valid DTO does not grant an actor permission to modify or access out-of-scope resources. **Do not use a single "deserialize succeeded" test as proof of both**.

### 26.2. In Which Environment Should Tests Run?

When suspecting gadgets or resource exhaustion, testing should occur only against **low-privilege isolated fixtures**, never using real credentials or payloads taken from live systems. You can prove hooks do not execute using **instrumented test doubles** rather than building exploit chains. The goal is verifying policy, not exploitation.

## 27. Unit Test Example for a Python DTO

Below are tests using `decode_order` from section 11 to demonstrate **accepting only contract-compliant data**, without executing any unsafe deserializer.

~~~python
import json
import pytest

def raw_json(value):
    return json.dumps(value).encode("utf-8")

def valid_order_payload():
    return {
        "customerId": "customer-42",
        "items": [
            {"sku": "SKU-1", "quantity": 2}
        ]
    }

def test_accept_valid_order():
    dto = decode_order(raw_json(valid_order_payload()))
    assert dto.customer_id == "customer-42"
    assert len(dto.items) == 1
    assert dto.items[0].quantity == 2

def test_reject_unknown_root_field():
    value = valid_order_payload()
    value["approved"] = True
    with pytest.raises(ValueError):
        decode_order(raw_json(value))

def test_reject_boolean_quantity():
    value = valid_order_payload()
    value["items"][0]["quantity"] = True
    with pytest.raises(ValueError):
        decode_order(raw_json(value))

def test_reject_oversized_collection():
    value = valid_order_payload()
    value["items"] = value["items"] * 21
    with pytest.raises(ValueError):
        decode_order(raw_json(value))

def test_reject_duplicate_json_keys():
    raw = (
        b'{"customerId":"customer-42",'
        b'"customerId":"customer-99",'
        b'"items":[{"sku":"SKU-1","quantity":2}]}'
    )
    with pytest.raises(ValueError):
        decode_order(raw)

def test_reject_explicit_type_name():
    value = valid_order_payload()
    value["className"] = "some.runtime.Class"
    with pytest.raises(ValueError):
        decode_order(raw_json(value))

def test_reject_nonstandard_number():
    raw = (
        b'{"customerId":"customer-42",'
        b'"items":[{"sku":"SKU-1","quantity":NaN}]}'
    )
    with pytest.raises(ValueError):
        decode_order(raw)
~~~

### 27.1. Why Is Testing Duplicate Fields Important?

Some JSON parsers exhibit **last-wins** behavior for duplicate keys; another layer may use first-wins or reject. For privilege-bearing fields like `ownerId` or `role`, this disagreement can create a **parser differential**. The Python example defines a policy that **rejects duplicates** at parse time.

### 27.2. Testing Without Using Exploit Payloads

To verify "no native object reconstruction," test **the actual API route/controller in use**: input is parsed via JSON/DTO and there is no call path to `pickle.loads`, `ObjectInputStream.readObject`, or unsafe loaders on request bytes. For complex codebases, combine code search, instrumentation, and unit tests without needing to run real gadget chains.

### 27.3. Testing for Zero Side Effects on Invalid Schema

Design a mock repository/service that counts invocations. When a body is missing a field, has duplicate keys, or contains invalid graph references, there must be **0 side-effect calls**. With legacy deserialization hooks, a check after `deserialize` is insufficient; evaluate the **deserializer factory and class policy** before input is decoded.

## 28. Code Review Process: From Source to Object Construction

An effective review follows these steps:

### Step 1 — Identify the Byte Source

Sources can be HTTP bodies, cookies, files, caches, queues, DBs, partner APIs, RPCs, or browser-submitted state. If stored, trace **who had the ability to write** to it, not only where it is currently read.

### Step 2 — Identify the Real Deserialization API

Distinguish data-only `json.loads`/`JSON.parse` from native object deserializers, JSON polymorphic mapping, YAML custom tag constructors, and serializers with reference preservation. Record the exact **library, version, flags, and type resolution policy**.

### Step 3 — Check Allowed Instantiated Types

Who chooses runtime classes/subtypes? Are there `className`, `$type`, YAML tags, `kind` enums, default typing, or custom resolvers? If dynamic type selection exists, switch to an **exact allowlist** or data-only DTO.

### Step 4 — Find Hooks and Side Effects

Review constructors, setters, deserialization callbacks, converters, reflection, callbacks, and logic of related collections/comparators. **Do not assume post-parse validation protects against side effects that occurred inside the parser.**

### Step 5 — Evaluate Graph Shape

Are references/aliases/cycles present? Are there limits on bytes, depth, nodes, edges, array/map sizes, string lengths, CPU/time, and concurrency? Is there recursive traversal without tracking visited nodes?

### Step 6 — Check Schema/DTO

Only intended fields? Are duplicate keys handled consistently? Are numbers, booleans, Unicode/encoding, nulls, unknown keys, and schema versions properly checked? Could dynamic merging cause prototype pollution/overposting?

### Step 7 — Check Authorization

Which user, tenant, file, account, order, or workflow does the graph reference? Relationships must be looked up/authorized using **the real actor context**, not object instances or role flags from the payload.

### Step 8 — Check Subsequent Side Effects and Sinks

Are there SQL, HTML, shell, XPath, template, file path, URL fetch, or outbound message operations using DTO values? Use safe APIs, parameterization, and contextual encoding appropriate for each interpreter.

### Step 9 — Check Other Consumers and Persistence

Do queue workers, cache readers, migration scripts, cron jobs, and reporting pipelines re-read this format using **a different deserializer**? The same serialized bytes might be harmless in API A yet unsafe in worker B.

### Step 10 — Check Observability and Fail-Closed Behavior

Do parser/validation errors cause raw object dumps, stack traces, secret leaks, or retry storms? When an unsupported feature or over-limit graph appears, does the system **reject/quarantine** rather than falling back unsafely?

## 29. When an Endpoint Deserializing Untrusted Data Is Found

Not every finding automatically means it is exploitable. Verify **whether the source is controllable, what runtime capabilities the deserializer has, and what side effects/data leaks exist**.

### 29.1. Initial Triage

1. Identify the endpoint/queue/file reader using the deserializer.
2. Identify the **exact parser/mapper version** and configuration.
3. List producers/consumers and **who has permission to write payloads**.
4. If accepting an unsafe native object format, consider **temporarily disabling the feature or blocking untrusted sources** while building a replacement.
5. Restrict worker network/file privileges, body size, and concurrency where possible.
6. Do not enable a manual blacklist as a "complete fix."

### 29.2. Assess Impact Scope

- Does the runtime load arbitrary classes?
- Are there deserialization hooks/gadget-like behaviors on the classpath?
- Can payloads create deep/wide/cyclic graphs?
- Does the worker have permission to read the filesystem, internal network, database, or secrets?
- Is there stored/cached/queued data awaiting processing along a similar path?
- Can actor/tenant/resource relationships be written improperly?
- Are signature/HMAC/replay checks performed before semantic deserialization?

### 29.3. Fix and Verify

Migrate the boundary to data-only typed DTOs where possible; if a legacy format remains, isolate and configure tested filters/limits. Write regression tests for **invalid types, graph limits, unknown properties, authorization, and absence of side effects**. Do not check only that the application returns an error code; observe whether the worker calls services or writes to the DB before the error.

### 29.4. Safe Telemetry

Log **request ID, schema ID/version, decoder name, decision, reason code, input bytes, worker budget, and authenticated actor/tenant**. Do not log raw serialized payloads if they might contain PII, credentials, or gadget object details; if evidence is needed, apply access-controlled preservation procedures.

## 30. Common Misconceptions

**"Using JSON guarantees there is no untrusted object graph issue."** False. JSON can still undergo polymorphic type mapping, mass assignment, prototype/property abuse during merge, deep nesting, or business graph inconsistencies.

**"Checking `instanceof` after `readObject()` prevents gadgets."** False. Hooks/callbacks can run while reading the graph before `readObject()` returns.

**"A type allowlist makes Java/Python native deserialization completely safe."** False. Allowed classes can still have unsafe hooks, resource issues, or business flaws; dependencies also shift.

**"Byte limits stop all graph DoS."** False. Compressed data, aliases, references, deep nesting, and large collections can amplify work beyond raw bytes.

**"An internal queue or database is trusted, so revalidating is unnecessary."** False. Second-order deserialization occurs when untrusted input is stored first and processed later by a higher-privilege worker.

**"A schema-valid DTO means the actor has permission to reference that ID."** False. Type/format checks do not replace tenant/resource authorization.

**"Cycle detection is unnecessary because JSON has no references."** False. Formats like YAML or object serializers support aliases/refs, and domain graphs constructed from JSON can still form cycles.

**"Migration doesn't need a threat model because it only reads old data."** False. A migration worker may hold higher privileges than the original producer; this is a second-order trust boundary.

## 31. Pre-Merge Checklist

1. **Source:** Where does the payload originate, and who can write to it currently or historically?
2. **Format:** Is native object serialization truly necessary?
3. **Parser:** Are the library/version/config and type resolution path clearly identified?
4. **Data-only:** Can this move to JSON/Protobuf/Avro/schema-first?
5. **Type choices:** Can input select arbitrary runtime classes or callables?
6. **Discriminator:** Is `kind`/`type` mapped through a narrow enum/allowlist?
7. **Hooks:** Do constructors/setters/readObject/readResolve/custom converters have side effects?
8. **Filter:** If a legacy format is unavoidable, does the class filter fail closed?
9. **Byte caps:** Are body/file/queue message sizes bounded before parsing?
10. **Depth/refs:** Does the parser enforce max depth, references, nodes, arrays, and string lengths?
11. **Cycles:** Are there cycle/alias rules and proper visited-set/graph algorithms?
12. **Duplicate IDs:** Are graph node IDs unique and edges referentially intact?
13. **Duplicate keys:** Are JSON/YAML map keys handled under a consistent policy?
14. **Unknown fields:** Does the DTO reject overposting/server-owned fields?
15. **Types:** Are null/bool/int/decimal/Unicode validated per contract?
16. **Versioning:** Does version only select deployed schemas, never dynamically loading files/classes?
17. **Provenance:** Is signature/producer authentication checked before semantic parsing?
18. **Replay:** Do events/tokens have appropriate expiry/idempotency/replay controls?
19. **Authorization:** Are actor, tenant, target resource, and action verified by the server?
20. **Domain mapping:** Does the server create entities/services and server-owned fields rather than the client?
21. **No side effects:** Do parse/validation failures perform zero business actions?
22. **Isolation:** Does the decoder/worker run with low privileges, file/network ACLs, and cancellation?
23. **Concurrency:** Are there per-tenant quotas, timeouts, and retry/dead-letter policies?
24. **Logging:** Does error handling avoid deep-serializing graphs or logging raw secrets?
25. **Downstream:** Do SQL/HTML/shell/XPath/templates use appropriate safe APIs?
26. **Dependencies:** Do runtime/serializer upgrades have regression coverage?
27. **Tests:** Are there type, depth, alias, cycle, overposting, cross-tenant, and side-effect tests?
28. **Rollback:** Is unsafe native deserialization prevented from being restored at external boundaries?
29. **Documentation:** Are schemas, resource budgets, and object graph contracts clearly documented?

## 32. Self-Assessment Questions

**Question 1.** Why does an object graph differ from an ordinary JSON tree?

**Answer:** A graph can preserve **identity, shared references, cycles, runtime subtypes, and lifecycle behavior**. A plain JSON tree typically represents nested primitives/arrays/maps; an object mapper may introduce additional behaviors when materializing into classes.

**Question 2.** Why is validating the root object after `readObject()` insufficient?

**Answer:** During native deserialization, the runtime may have already processed objects and hook behaviors before returning the root. Checking afterward does not block prior side effects.

**Question 3.** If a user sends `kind="image"`, should that automatically be considered dangerous?

**Answer:** Not by itself. It can be an ordinary data discriminator if the server maps it to an approved **ImageDto** and validates fields; it becomes dangerous when turned into an arbitrary class name or out-of-policy capability.

**Question 4.** Can a graph containing only allowed classes cause DoS?

**Answer:** Yes. Depth, width, aliases, references, cycles, and repeated traversals can cause CPU/RAM spikes. Quotas and proper traversal algorithms are required.

**Question 5.** Why is `pickle.loads` unsuitable for HTTP request bodies?

**Answer:** Pickle permits reconstructing objects/callables with capabilities unsuitable for untrusted input. Using data-only JSON/schemas and typed DTOs is preferable.

**Question 6.** Does `JSON.parse` automatically cause global prototype pollution when seeing `__proto__`?

**Answer:** Not by default. Risk usually comes **after parsing** when code or libraries merge/write properties unsafely. Select only schema fields and avoid dynamic merges into privileged objects.

**Question 7.** Does an HMAC protecting a serialized token make `unserialize` of arbitrary objects safe?

**Answer:** No. HMAC verifies integrity/origin under key policy; it does not replace type restrictions, resource limits, semantic validation, or the trustworthiness of producers themselves.

**Question 8.** If an object graph has a `customerId` with the right format but belonging to another tenant, should it be accepted?

**Answer:** No, if the actor lacks permission. Customer lookup must be scoped by actor/tenant and relationships verified before writing.

**Question 9.** How should a business graph that genuinely needs cycles be defended?

**Answer:** Use a data-only representation, quotas, visited-set/graph algorithms, a business contract defining valid cycles, and permission checks on all external references; never instantiate arbitrary classes from the graph.

**Question 10.** Why must internal queue payloads be revalidated at the worker?

**Answer:** Producers may have lower privileges than consumers, data may originate from users or be replayed, and workers often possess strong file/network/DB capabilities. Queues do not automatically grant trust to stored bytes.

## 33. Key Takeaways

**An untrusted object graph poses a risk when low-trust data can dictate not only field values, but also runtime classes, graph references, lifecycle hooks, identity, and business relationships.** Depending on the parser/mapper, this can lead to gadget-like side effects, type confusion, resource exhaustion, prototype/property abuses, or authorization flaws.

**Primary defenses:** do not accept arbitrary native object serialization at external boundaries; use **data-only formats**, schemas, and typed DTO allowlists; enforce **byte/depth/node/edge/reference quotas**, handle aliases/cycles deliberately, and check domain invariants and **actor/tenant/resource authorization** before any side effects. If legacy deserializers must be maintained, combine **class filters, least privilege, worker isolation, tests, and a deprecation plan**; never treat supplemental layers as absolute proof.

The overarching principle of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module is **never allowing untrusted data to dictate syntax, object types, execution behavior, or interpreter privileges**. Deserialization safety, ReDoS/resource safety, and authorization must be enforced **at the proper boundaries**, rather than relying on a late check after the object graph has already been constructed.
