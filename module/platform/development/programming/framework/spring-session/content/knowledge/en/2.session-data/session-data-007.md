# Mutable Objects and Mutating Data Inside Attributes

## Learning objectives

In Java, an `HttpSession` attribute can hold an object, a collection, or a nested data structure. When that object changes after being retrieved from the session, the application must understand the difference between mutating state in memory and notifying the session repository that the attribute has changed.

After this lesson, you will be able to:

- Distinguish mutating an object in place from reassigning a session attribute.
- Explain why a change to a `List`, `Map`, or nested object might not be saved to Redis/JDBC.
- Understand the roles of dirty tracking, `SaveMode`, and `FlushMode` in Spring Session.
- Choose safe, testable ways to update session data suitable for multiple instances.
- Recognize the risks when multiple concurrent requests modify the same attribute.

## 1. Session attributes can hold mutable objects

The Servlet API allows storing an object in `HttpSession` with `setAttribute` and retrieving it with `getAttribute`.

For example, an application stores a shopping cart:

~~~java
HttpSession session = request.getSession();

Cart cart = new Cart();
cart.addItem(new CartItem("BOOK-01", 2));

session.setAttribute("cart", cart);
~~~

Here, `cart` is a Java object. It can hold fields, a list of products, or other objects. Storing an object in the session does not make that object immutable.

A **mutable object** is an object whose state can change after creation. For example:

- An `ArrayList` can have elements added, removed, or replaced.
- A `HashMap` can have key/value pairs added or modified.
- A `Cart` class has methods like `addItem`, `removeItem`, or `changeQuantity`.
- An object containing a `List` can keep the same reference to the list while the contents of that list change.

Conversely, an **immutable object** does not allow its observable state to change after creation. To obtain a new value, the program creates a new object.

Simple example:

~~~java
List<String> selectedProducts = new ArrayList<>();
selectedProducts.add("BOOK-01");

session.setAttribute("selectedProducts", selectedProducts);
~~~

At this point, the session holds a reference to an `ArrayList`. If code retrieves the list and calls `add`, that same list object is mutated.

## 2. Mutating an object in place vs. reassigning an attribute

Consider the following code:

~~~java
@SuppressWarnings("unchecked")
List<String> products =
        (List<String>) session.getAttribute("selectedProducts");

products.add("BOOK-02");
~~~

The `add` call modifies the contents of the `List` object. The code does not call `session.setAttribute` again.

In Java terms, this is completely valid: the variable `products` references the object stored in the session attribute, and `add` mutates that object. However, the object changing in memory does not mean the external repository was notified to persist the change.

Key distinction:

| Operation | What changes? | How might the repository detect it? |
|---|---|---|
| `list.add(value)` | Contents of the `List` object change | May go unnoticed if only attribute assignments are tracked |
| `map.put(key, value)` | Contents of the `Map` object change | May go unnoticed without an update signal |
| `cart.setQuantity(3)` | Field inside `Cart` changes | May go unnoticed if `Cart` is not reassigned |
| `session.setAttribute("cart", cart)` | Attribute is set again | Session can mark the attribute as modified |
| `session.removeAttribute("cart")` | Attribute is removed | Session can record the deletion operation |

With a session kept in memory by a single servlet container, object references may remain alive in-process and in-place mutations are often still visible to subsequent requests in the same session. However, container storage behavior, disk persistence timing, and replication mechanisms depend on the product and configuration.

With Spring Session using Redis or JDBC, session data is typically read from the repository, represented in a session object for the current request, and written back according to the repository's save mechanism. Attribute change tracking can rely on session API operations. A deep mutation inside an object does not necessarily trigger an operation recognized by that tracking mechanism.

Therefore, do not assume a change was persisted simply because the program re-reads the object within the same request and observes the new value.

## 3. Why are nested mutations easily missed?

A session attribute does not have to be a simple value. It can be an object containing multiple layers of collections:

~~~java
class Cart {
    private List<CartItem> items = new ArrayList<>();

    public List<CartItem> getItems() {
        return items;
    }
}
~~~

Suppose the code executes:

~~~java
Cart cart = (Cart) session.getAttribute("cart");
cart.getItems().get(0).setQuantity(4);
~~~

Multiple nested mutations can occur in this snippet:

1. Retrieve the `cart` attribute from the session.
2. Retrieve the `items` list inside `Cart`.
3. Retrieve a `CartItem` from the list.
4. Mutate the `quantity` field of `CartItem`.

There is no call reassigning the `cart` attribute in the session. If the repository only flags attributes when `setAttribute` is called, the deep change inside `CartItem` may not be saved.

The same issue can happen with:

- Adding or removing elements in a nested collection.
- Modifying a value inside a `Map`.
- Mutating a child object referenced by a parent object.
- Editing a field of an entity or DTO held in the session.
- Mutating an array or a mutable date/time object.

### Shallow references and deep changes

A Java variable assignment normally copies the reference value, not the entire object. For example:

~~~java
Cart cart = (Cart) session.getAttribute("cart");
Cart anotherReference = cart;

anotherReference.getItems().clear();
~~~

`cart` and `anotherReference` both point to the same `Cart` object. Calling `clear` through one variable alters the internal list of that object; the other variable observes the exact same modified state.

If you create a shallow copy, the new object may still share collections or child objects with the old object:

~~~java
Cart copied = new Cart(cart.getItems());
~~~

If the constructor above merely keeps the same list reference, modifying the list in `copied` still affects `cart`'s list. To isolate state, you must create appropriate copies of nested components or use immutable structures.

## 4. How does Spring Session track attribute changes?

Spring Session provides an `HttpSession`-compatible API, while data can be stored through a shared repository. With repositories such as Redis or JDBC, Spring Session needs to know which attributes were added, replaced, or removed to write data appropriately.

A common mechanism is **dirty tracking**: the session records which attributes changed via session API calls. When saving the session, the repository uses this information to decide what data to write.

For example:

~~~java
Cart cart = (Cart) session.getAttribute("cart");
cart.addItem(new CartItem("BOOK-02", 1));

// Explicitly signal that the cart attribute has been updated.
session.setAttribute("cart", cart);
~~~

Calling `setAttribute` after modifying the object sends a clear signal to the session that the `cart` attribute should be treated as modified.

This approach is especially useful when a mutable object has been modified in place. Even so, calling `setAttribute` does not solve every concurrency or atomicity issue; it merely expresses the attribute update explicitly.

### SaveMode

Spring Session defines `SaveMode` to decide which attributes are saved when the session is written to the repository. Common values include:

| SaveMode | General meaning |
|---|---|
| `ON_SET_ATTRIBUTE` | Saves attributes that were set or marked dirty via set operations |
| `ON_GET_ATTRIBUTE` | Saves attributes that were either read or set |
| `ALWAYS` | Saves all session attributes whenever the session is saved |

Consult the documentation for your specific repository and Spring Session version to determine default behavior and implementation details.

With `ON_SET_ATTRIBUTE`, merely mutating a nested object after calling `getAttribute` may not be enough for the attribute to be saved back, because no `setAttribute` call occurred.

With `ON_GET_ATTRIBUTE`, reading an attribute can also include it in the set of attributes to save. This may allow certain in-place mutations to be persisted if the attribute was read during the request, but it also increases the number of attributes written. Do not use this mode as an excuse to skip signaling updates explicitly.

With `ALWAYS`, the repository can write every attribute whenever the session is saved. This reduces reliance on detecting which attributes changed, but can increase serialization and write overhead, especially when the session holds large objects.

`SaveMode` does not turn read-modify-write operations into atomic transactions. It adjusts the scope of attributes written; it does not resolve conflicts between two requests.

### FlushMode

`FlushMode` controls when session changes are pushed to the repository. Two common modes are:

- `ON_SAVE`: buffers changes during request processing and writes when the session is saved, typically at the end of the request.
- `IMMEDIATE`: pushes changes to the repository as soon as possible after a mutating operation.

Exact behavior, flush timing, and write counts depend on the repository and version. `FlushMode` answers *when to write*, whereas `SaveMode` answers *which attributes to write*.

For example, the application might mark an attribute as modified without data immediately reaching Redis on the `setAttribute` line if `ON_SAVE` is in use. The request still has to complete the Spring Session save flow.

## 5. The safe update pattern: create a new value then call setAttribute

A clear and easy-to-test approach is to read the current value, build new state, and reassign the session attribute.

Example with a `Cart` class that has a copy constructor:

~~~java
Cart current = (Cart) session.getAttribute("cart");

Cart updated = (current == null)
        ? new Cart()
        : new Cart(current);

updated.addItem(new CartItem("BOOK-02", 1));

session.setAttribute("cart", updated);
~~~

It is essential that the copy constructor truly creates independent state. If it only copies references to internal collections, the new object can still share mutable data with the old one.

An even better option is designing immutable session objects. The example below uses Java records and creates a new list every time an item is added:

~~~java
import java.util.ArrayList;
import java.util.List;

public record CartItem(String productId, int quantity) {
}

public record Cart(List<CartItem> items) {

    public Cart {
        items = List.copyOf(items);
    }

    public Cart add(CartItem item) {
        List<CartItem> next = new ArrayList<>(items);
        next.add(item);
        return new Cart(next);
    }
}
~~~

Usage:

~~~java
Cart current = (Cart) session.getAttribute("cart");

if (current == null) {
    current = new Cart(List.of());
}

Cart updated = current.add(new CartItem("BOOK-02", 1));
session.setAttribute("cart", updated);
~~~

The new `Cart` contains a list that cannot be modified through normal collection APIs. The `add` method creates a new list and then a new `Cart`. Calling `setAttribute` makes it explicit which attribute needs updating.

The record example requires Java 16 or newer. On older Java versions, use regular classes while keeping the same principles: make fields `final` where possible, never expose mutable collections directly, and produce new state on every update.

### If mutable objects must be used

There are cases where existing libraries or models use mutable objects. In that case, modify the object and call `setAttribute` again:

~~~java
Cart cart = (Cart) session.getAttribute("cart");

if (cart == null) {
    cart = new Cart();
}

cart.addItem(new CartItem("BOOK-02", 1));

// Call again so Spring Session marks the attribute as set.
session.setAttribute("cart", cart);
~~~

This helps the session repository detect that the attribute was updated according to its tracking mechanism. However, keep in mind that `cart` remains a mutable object. Other code in the same request or concurrent requests could modify its state without proper isolation.

If the data structure is complex, consider creating a fresh snapshot or storing business data outside the session.

## 6. Do not store arbitrary objects in the session

A session attribute stored in Redis or JDBC generally must be serialized for transmission or storage. Therefore, objects placed in the session must satisfy the configured serializer's requirements.

Prefer:

- Strings, numbers, booleans, and simple value types.
- Small DTOs with a stable structure.
- Collections whose elements are also serializable.
- Immutable objects or objects with clear copying rules.

Be cautious when storing:

- ORM entities with lazy proxies or complex bidirectional relationships.
- Objects holding references to `HttpServletRequest`, `HttpServletResponse`, streams, or connections.
- Threads, executors, service beans, or objects tied to a single request's lifecycle.
- Large files, images, or heavy binary payloads.
- Objects whose structure changes frequently across deployments.

For instance, storing a JPA entity directly can pull in proxies or unloaded associations. When a subsequent request reads the deserialized object, the original persistence context no longer exists. Instead of storing entities, store an ID or a small DTO and query business data when needed.

### Compatibility in multi-instance deployments

When multiple instances share a repository, every instance must understand the session data format. If one version writes a new object type that an older instance cannot deserialize, requests may fail while reading the session.

During rolling deployments, maintain backward compatibility for DTOs while multiple versions run side by side. Use simple fields, evolve fields compatibly, or store a versioned structure to handle conversions when necessary.

## 7. Mutating objects in the session does not guarantee safe concurrent updates

Suppose two requests share a session and both read a cart containing one product:

~~~text
Initially: cart = [BOOK-01]

Request A reads cart
Request B reads cart

Request A adds BOOK-02
Request B adds BOOK-03

Request A writes cart = [BOOK-01, BOOK-02]
Request B writes cart = [BOOK-01, BOOK-03]
~~~

If two requests read identical snapshots and sequentially write back the entire attribute, the later write can overwrite the earlier one. As a result, `BOOK-02` or `BOOK-03` may be lost. This is the lost update problem.

Even if each request calls `setAttribute`, that does not mean read-modify-write operations are locked or executed atomically on Redis/JDBC. A shared session repository enables multiple instances to access the same session, but does not automatically turn every object update into a transaction.

Ways to handle this:

1. Keep session attributes small and avoid placing frequently updated business data into a single large session object.
2. For carts or data where every update must be preserved, store the data in a business repository with appropriate transactions, versioning, or atomic operations.
3. Use optimistic locking or version checks if the data store supports them and business rules require them.
4. For cumulative operations, consider atomic commands or transactions in the business data store.
5. Define clear conflict handling when two requests update concurrently: reject one operation, retry, merge changes, or accept last-write-wins.

Do not rely on `synchronized` on a session object inside one instance to protect data shared across multiple instances. In-memory locks in App A do not automatically synchronize with locks in App B.

## 8. Testing mutable attribute updates

Tests that only verify an object changed within the same request are insufficient. You must verify state after the session has been saved and read back in a subsequent request.

A testing workflow can include:

1. Create a session and set an attribute containing a collection or DTO.
2. Execute a request that mutates the object in place without calling `setAttribute`.
3. Complete the request so Spring Session runs its save mechanism.
4. Send a new request with the same session cookie.
5. Read the attribute and verify whether the change was retained or lost under the configured `SaveMode`.
6. Repeat using an update that calls `setAttribute`.
7. Test against a real repository or integration environment matching production configuration.

Controller/service-level examples can illustrate the difference between the two update approaches. To verify actual persistence behavior, use the corresponding repository; a simple mock `HttpSession` usually keeps object references in memory and does not simulate Redis/JDBC serialization or dirty tracking.

A useful test matrix:

| Scenario | What to verify |
|---|---|
| Mutate mutable object without calling `setAttribute` | Is the attribute written under the current SaveMode? |
| Mutate object then call `setAttribute` | Is the change read back on the next request? |
| Using `ON_GET_ATTRIBUTE` | Is a read attribute included in the set to save? |
| Using `ALWAYS` | Are all attributes written and is write overhead acceptable? |
| Using `ON_SAVE` and `IMMEDIATE` | Does data push timing to the repository match expectations? |
| Two requests updating concurrently | Are updates lost or data overwritten? |
| Multiple instances sharing repository | Can another instance deserialize and read the right version? |

When writing integration tests, preserve the same cookie or Session ID across requests. If each request creates a new session, the test will not verify attribute continuity.

## 9. Example endpoint updating a cart

The example below uses `HttpSession` and an immutable object so each update produces a new value. This clearly expresses update intent; in a production system, the cart may need to live in the business database.

~~~java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;

@RestController
public class CartController {

    @PostMapping("/cart/items")
    public Cart addItem(
            HttpServletRequest request,
            @RequestParam String productId,
            @RequestParam int quantity) {

        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be greater than 0");
        }

        HttpSession session = request.getSession();

        Cart current = (Cart) session.getAttribute("cart");
        if (current == null) {
            current = new Cart(List.of());
        }

        Cart updated = current.add(new CartItem(productId, quantity));

        // Reassign the attribute so the session recognizes the change.
        session.setAttribute("cart", updated);

        return updated;
    }
}
~~~

In this example:

- The request creates or retrieves the current session.
- The application reads `Cart` from the `cart` attribute.
- If no cart exists yet, the application creates an empty value.
- The `add` method produces a new object.
- `setAttribute` puts the new value into the session.
- The Spring Session repository can persist the attribute according to SaveMode and FlushMode configuration.

This endpoint only illustrates session operations. A production application must also validate product existence, access rights, quantity limits, pricing, and business rules. Never trust client-supplied data merely because it arrives with a valid session.

## 10. Checklist for designing session attributes

Before putting an object into the session, ask yourself:

- Can the object change after being stored?
- Are there nested collections or nested objects?
- Does the code call `setAttribute` after updating?
- Does the active `SaveMode` detect this kind of change?
- When does `FlushMode` write the data?
- Can the object be serialized under the current repository configuration?
- Can multiple application versions read the same object format?
- Can multiple requests update the same attribute concurrently?
- Does the data genuinely belong in session context, or should it live in the business store?

## 11. Common misconceptions

**"Retrieving an object from the session and editing its fields means the session will definitely save it."**  
In-place mutations may go undetected by dirty tracking. Call `setAttribute` after updating, or use immutable objects and set the new value.

**"Calling setAttribute immediately writes every change down to Redis."**  
This call may only flag the attribute for saving. Actual write timing also depends on `FlushMode`, the repository, and the request lifecycle.

**"Using SaveMode.ALWAYS eliminates concurrency errors."**  
This mode may write every attribute, but it does not stop two requests from overwriting each other's snapshots.

**"Creating a new object means an independent copy was made."**  
If the new object shares mutable collections or child objects, nested mutations can still affect both.

**"Mock HttpSession is enough to test Redis Session."**  
Mocks do not fully simulate serialization, dirty tracking, TTL, flushing, or repository behavior. Integration tests against the real repository are needed for those characteristics.

## 12. Self-check

1. What is a mutable object? Give two examples that might be stored in a session.
2. Why might `list.add(...)` fail to make Spring Session save the attribute back?
3. What role does `setAttribute` play after modifying a mutable object?
4. How does `SaveMode.ON_SET_ATTRIBUTE` differ from `SaveMode.ALWAYS`?
5. What question does `FlushMode` answer, and how does it differ from `SaveMode`?
6. Why does shallow-copying an object containing a `List` not guarantee independent state?
7. Why can two concurrent requests updating a cart cause a lost update even if both call `setAttribute`?
8. What must an integration test verify to confirm a change was saved and read back in a new request?

### Answer hints

1. A mutable object allows its state to change after creation; examples include `ArrayList` and a `Cart` class with an `addItem` method.
2. `list.add` only mutates the referenced object. If the repository tracks attribute set operations, it may not realize the attribute holding the list changed.
3. `setAttribute` explicitly signals that the attribute was updated and allows session change tracking to mark the attribute to be saved.
4. `ON_SET_ATTRIBUTE` focuses on attributes that were set or marked dirty; `ALWAYS` saves all attributes whenever the session is saved.
5. `FlushMode` determines when writes happen; `SaveMode` determines which attributes are written.
6. A shallow copy may share the same list or child objects with the original object.
7. Each request can read an old snapshot and write the entire attribute; the later write can overwrite the earlier write's changes.
8. Keep the same session cookie, finish the writing request, send a new request, and read the attribute back from a real repository configured with the SaveMode/FlushMode under test.

## Conclusion

An `HttpSession` attribute can hold mutable objects, but modifying an object in memory does not always mean Spring Session knows the attribute needs to be persisted again. With Redis or JDBC repositories, pay attention to how dirty tracking detects changes, which attributes `SaveMode` selects, and when `FlushMode` saves them.

The cleanest update pattern is creating new state, calling `setAttribute`, and preferring immutable objects or independent snapshots. With existing mutable objects, call `setAttribute` again after mutation and test with a subsequent request against a real repository. When data must be updated accurately across multiple requests or instances, use transactions, versioning, or atomic operations in the appropriate business data layer.
