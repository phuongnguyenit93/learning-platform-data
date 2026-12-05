# SaveMode.ON_SET_ATTRIBUTE, ON_GET_ATTRIBUTE, and ALWAYS

Spring Session can store session data in Redis so multiple Spring instances can share it. When a request finishes, the repository must decide which attributes of the session will be persisted. `SaveMode` controls the scope of attributes saved in that update.

The three common modes are `ON_SET_ATTRIBUTE`, `ON_GET_ATTRIBUTE`, and `ALWAYS`. The main difference lies in how Spring Session identifies which attributes need to be written: attributes set by the application, attributes read by the application, or all attributes. Choosing the right mode affects serialization count, the amount of data sent to Redis, whether internal changes in mutable objects are saved, and the risk of overwriting data during concurrent requests.

## Objectives

After this lesson, you will be able to:

- Explain the exact behavior of the three `SaveMode` values.
- Choose the mode that matches how the application updates session attributes.
- Recognize why mutating a mutable object without calling `setAttribute` again can lose changes.
- Configure the save mode using Spring Boot or Java configuration.
- Distinguish `SaveMode` from `FlushMode`.
- Evaluate write cost, overwrite risk, and how to test against Redis.

## 1. What Problem Does SaveMode Solve?

A session often holds multiple attributes, while each request uses or modifies only a subset of them. If the repository always writes every attribute after every request, it may serialize and send a lot of unchanged data. Conversely, if it writes only attributes explicitly marked as changed, the application must follow an update pattern the repository can recognize.

For example, suppose a session has these attributes:

| Attribute | Assumed size | Current request |
|---|---:|---|
| `cart` | 12 KB | Read and add one product |
| `locale` | 10 bytes | Read only |
| `checkoutStep` | 20 bytes | Set new value |
| `recentSearches` | 8 KB | Not accessed |

If only `checkoutStep` changes, rewriting all attributes can waste serialization time and network traffic. `SaveMode` lets you choose the scope of attributes included in a save.

`SaveMode` does not decide when data is written. It decides which attributes are considered for saving. When changes are pushed to Redis is controlled by `FlushMode`, which is a separate setting.

## 2. How the Three Modes Work

Spring Session defines three options:

| Mode | Attributes saved | Characteristics |
|---|---|---|
| `ON_SET_ATTRIBUTE` | Attributes set with `session.setAttribute(...)` in the current request | Restricts writes to attributes explicitly marked by the application via a set operation |
| `ON_GET_ATTRIBUTE` | Attributes read with `session.getAttribute(...)` or set in the request | Can save mutations inside mutable objects that were read, but may rewrite read-only attributes |
| `ALWAYS` | All attributes of the session | Simple change detection, but can serialize and write more data |

These modes apply to session attributes. Metadata such as last accessed time, max inactive interval, and attribute removal are still managed by the repository under its own lifecycle.

### 2.1. ON_SET_ATTRIBUTE

With `ON_SET_ATTRIBUTE`, the repository saves only the attributes that the application set during the current request. Calling `setAttribute` marks an attribute as needing to be written:

~~~java
session.setAttribute("locale", "vi");
session.setAttribute("checkoutStep", "PAYMENT");
~~~

In this request, the attributes that were set are included in the save. Other attributes that were only read or not accessed are not rewritten merely because they exist in the session.

This mode suits applications that update the session by replacing values: read data, construct a new value, and call `setAttribute`. It helps reduce writes for unchanged attributes.

Note that mutating a mutable object retrieved from the session without calling `setAttribute` again may go unrecognized:

~~~java
Cart cart = (Cart) session.getAttribute("cart");
cart.add(productId);
// Without calling session.setAttribute("cart", cart).
~~~

When using `ON_SET_ATTRIBUTE`, the snippet above does not mark `cart` as an attribute set during the request. Consequently, the change inside the object may not be persisted to Redis.

The explicit update approach:

~~~java
Cart cart = (Cart) session.getAttribute("cart");
cart.add(productId);
session.setAttribute("cart", cart);
~~~

Calling `setAttribute` again makes the update intent explicit and aligns with `ON_SET_ATTRIBUTE`.

### 2.2. ON_GET_ATTRIBUTE

With `ON_GET_ATTRIBUTE`, an attribute is saved if the application read it via `getAttribute` or set it during the request. This is helpful when the application retrieves a mutable object from the session and modifies it directly:

~~~java
Cart cart = (Cart) session.getAttribute("cart");
cart.add(productId);
~~~

The `getAttribute("cart")` call marks the attribute as accessed. When the repository saves the session, `cart` is included in the write scope even if the application does not call `setAttribute` again.

In return, read-only attributes can also be rewritten:

~~~java
String locale = (String) session.getAttribute("locale");
return renderPage(locale);
~~~

If a request only reads `locale`, this mode may still include that attribute in the save. For large attributes, reading a value can trigger serialization and rewriting of unchanged data.

`ON_GET_ATTRIBUTE` is worth considering when existing code relies heavily on mutating mutable objects and cannot immediately move to a replace-on-write style. However, measure write costs and consider the impact when concurrent requests read and update different attributes in the same session.

### 2.3. ALWAYS

With `ALWAYS`, the repository saves all session attributes during a save, regardless of which attributes the request read or set. For example:

~~~java
String locale = (String) session.getAttribute("locale");
return renderPage(locale);
~~~

Even if the request only reads `locale`, other session attributes are also included in the write scope.

This mode reduces reliance on tracking which attributes were read or set. It can be useful when an application manipulates the session in ways that are hard to standardize or needs compatibility with legacy code. In return, sessions with many large attributes increase serialization and Redis write work on every save.

`ALWAYS` is also not a locking or conflict-resolution mechanism. If request A and request B both load a stale snapshot, having both write all attributes can cause the later write to overwrite the earlier write's changes.

## 3. Comparison Example on the Same Request

Suppose a session has three attributes:

~~~java
session.setAttribute("cart", cart);
session.setAttribute("locale", "vi");
session.setAttribute("theme", "dark");
~~~

The current request executes:

~~~java
Cart currentCart = (Cart) session.getAttribute("cart");
currentCart.add(productId);

String locale = (String) session.getAttribute("locale");
session.setAttribute("theme", "light");
~~~

Scope of attributes saved:

| Attribute | Read? | Set? | ON_SET_ATTRIBUTE | ON_GET_ATTRIBUTE | ALWAYS |
|---|---:|---:|---:|---:|---:|
| `cart` | Yes | No | Not marked solely by mutation | Yes | Yes |
| `locale` | Yes | No | No | Yes | Yes |
| `theme` | No | Yes | Yes | Yes | Yes |

In the `ON_SET_ATTRIBUTE` column, `cart` may not be written even though the object was modified. Adding `session.setAttribute("cart", currentCart)` after calling `add` also marks `cart` so it will be saved.

In the `ON_GET_ATTRIBUTE` column, `cart` is written because it was read; `locale` is also written even though it was only read. That is the core trade-off of this mode.

In the `ALWAYS` column, all three attributes are included in the write scope, including `locale` and `theme` even if some were not read in the request.

## 4. Choosing a Mode Based on Attribute Design

### 4.1. Prefer ON_SET_ATTRIBUTE When Possible

`ON_SET_ATTRIBUTE` usually fits new applications or codebases with standardized session updates. Advantages:

- Writes only attributes explicitly set by the application.
- Reduces rewriting read-only attributes.
- Makes it easy to spot where in the code session mutations happen.
- Encourages explicit, testable update patterns.

Prefer immutable objects or a replace-on-write style. For example, instead of mutating the object currently in the session, create a new object:

~~~java
Cart oldCart = (Cart) session.getAttribute("cart");
Cart updatedCart = oldCart.withAddedProduct(productId);
session.setAttribute("cart", updatedCart);
~~~

With immutable objects, changes must produce a new value and re-assign it to the session. This makes saving predictable and reduces bugs from hidden mutations.

### 4.2. Consider ON_GET_ATTRIBUTE When Using Mutable Objects

If the application uses many mutable objects and flows routinely retrieve an object with `getAttribute` and modify it in place, `ON_GET_ATTRIBUTE` can help persist those changes without immediately refactoring every call site.

Before choosing it, check:

- The ratio of attributes read to attributes modified.
- The average size of attributes.
- The proportion of requests that only read the session.
- Serialization and Redis write costs.
- The likelihood of two requests reading and rewriting the same attribute concurrently.

If most requests are read-only, this mode can generate many unnecessary writes. Consider refactoring critical update points to replace-on-write.

### 4.3. Use ALWAYS Only with Clear Justification

`ALWAYS` can be appropriate during a transition period when legacy code updates the session in varied ways and it is not yet possible to pinpoint which attributes changed. It also simplifies save behavior when the session has only a few small attributes.

Do not pick `ALWAYS` merely to "make sure every change is saved" without measuring the cost. When sessions contain large object graphs or many attributes, each save consumes more CPU, temporary memory, network bandwidth, and Redis time.

## 5. Configuring with Spring Boot

In Spring Boot versions supporting the Redis save mode property, it can be configured in `application.yml`:

~~~yaml
spring:
  session:
    redis:
      save-mode: on_set_attribute
~~~

Common configuration values:

~~~yaml
spring:
  session:
    redis:
      save-mode: on_get_attribute
~~~

or:

~~~yaml
spring:
  session:
    redis:
      save-mode: always
~~~

Spring Boot binds enum names in kebab/lowercase form. Verify the property available in your exact Spring Boot and Spring Session line; property names or auto-configuration may differ across older versions.

Do not declare multiple values at once. Pick one save mode for your application's repository and verify the actual configuration applied at runtime.

## 6. Configuring with Java

If configuring Spring Session Redis manually with annotations, supported versions can declare the save mode via `@EnableRedisHttpSession`:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.SaveMode;
import org.springframework.session.data.redis.config.annotation.web.http.EnableRedisHttpSession;

@Configuration
@EnableRedisHttpSession(saveMode = SaveMode.ON_SET_ATTRIBUTE)
public class RedisSessionConfiguration {
}
~~~

Change the value to `SaveMode.ON_GET_ATTRIBUTE` or `SaveMode.ALWAYS` for the respective mode. If the application uses `@EnableRedisIndexedHttpSession`, check the annotation and supported attributes in your current Spring Session version.

Do not configure multiple repository-creation mechanisms at the same time without confirming which bean is active. With Spring Boot, it is usually best to let auto-configuration manage the repository and set properties; with manual Java configuration, avoid inadvertently creating a second repository.

## 7. SaveMode Is Not FlushMode

These two settings solve two different questions:

| Setting | Question | Example |
|---|---|---|
| `SaveMode` | Which attributes are written? | `ON_SET_ATTRIBUTE` includes only attributes that were set in the write scope |
| `FlushMode` | When are changes pushed to Redis? | `ON_SAVE` saves at the end-of-request save; `IMMEDIATE` pushes changes as updates occur per the repository |

For example, the configuration:

~~~yaml
spring:
  session:
    redis:
      save-mode: on_set_attribute
      flush-mode: on_save
~~~

means the repository selects attributes set during the request and saves them per the flush-on-save policy. Switching to `flush-mode: immediate` may send changes sooner, but the affected attribute set is still governed by save mode and session operations.

Do not infer that `IMMEDIATE` will automatically detect every mutation inside a mutable object. If the application modifies an object without calling the session API to mark the change, behavior still depends on save mode and how the repository tracks attributes.

## 8. Removed Attributes and New Attributes

Removing an attribute must be recorded by the repository as a change, regardless of whether the application reads the value again:

~~~java
session.removeAttribute("temporaryState");
~~~

Likewise, a new attribute or an attribute replaced via `setAttribute` must be saved according to the repository's policy. Do not edit the Redis hash directly to delete `sessionAttr:*` fields, as the repository may maintain related metadata or secondary indexes.

Test separately:

- Adding a new attribute.
- Overwriting an existing attribute.
- Removing an attribute.
- Writing a `null` value per Servlet session semantics, which is generally equivalent to removing the attribute.
- Replacing a mutable object with a new object.

## 9. SaveMode and Concurrent Requests

`SaveMode` does not provide transactions or optimistic locking across the entire session. Two requests can load the same session and then update different attributes or the same attribute.

For example:

1. Request A loads the session with `cart` and `locale`.
2. Request B also loads the same snapshot.
3. A adds a product to `cart` and saves.
4. B changes `locale` and saves.
5. Depending on save mode and the repository, B may write only `locale`, or also write attributes it read or all attributes. If stale `cart` falls within B's write scope, A's change may be overwritten.

Therefore:

- `ON_SET_ATTRIBUTE` can narrow write scope, but does not by itself resolve two requests modifying the same attribute.
- `ON_GET_ATTRIBUTE` may rewrite attributes that were only read in the request, increasing the chance of overwriting with a stale snapshot.
- `ALWAYS` has the widest write scope and can increase stale write risk when concurrent requests save.

For critical business data such as balances, carts, payment state, or permissions, use a database with transactions, optimistic locking, or appropriate atomic updates. Sessions should hold small navigation state or reference IDs. Do not rely on save mode to guarantee business consistency.

## 10. Measuring Cost and Choosing a Mode

Before changing save mode in production, measure with representative data:

- Average and high-percentile attribute count per session.
- Payload size after serialization.
- Number of attributes read, set, and removed per request.
- Proportion of requests that only read the session.
- Serialization time, Redis write time, and total request latency.
- Error count or lost updates under concurrent requests.

A selection guide:

| Application style | Option to evaluate first | Reason |
|---|---|---|
| Session data replaced via `setAttribute` | `ON_SET_ATTRIBUTE` | Intentional writes, avoids rewriting read-only attributes |
| Many mutable objects read and modified in place | `ON_GET_ATTRIBUTE` | Attributes that were read are included in the save scope |
| Legacy code with hard-to-control read/set patterns and small sessions | `ALWAYS` | Simplifies save scope, at the cost of potentially writing more data |

These are guidelines, not absolute rules. Test against your actual repository and version because flush mode, serializer, and session data all affect runtime behavior.

## 11. Testing Behavior for Each SaveMode

Use integration tests with Redis to verify data is persisted after a request completes. Unit tests that only mock `HttpSession` usually fail to simulate how the repository tracks read or set attributes.

Scenarios to test:

| Scenario | ON_SET_ATTRIBUTE | ON_GET_ATTRIBUTE | ALWAYS |
|---|---|---|---|
| Set a new attribute | Saved | Saved | Saved |
| Read and mutate a mutable object without calling set again | Not marked solely by mutation | Saves the read attribute | Saves the attribute |
| Read an attribute only, without modifying it | Does not write that attribute just from reading | May rewrite it | Writes |
| Neither read nor set an attribute | Does not write that attribute | Does not write that attribute | Writes |
| Call setAttribute with a new value | Saved | Saved | Saved |

You can structure tests in sequence:

1. Create a session and save a mutable object along with another attribute.
2. End the first request so the repository persists initial data.
3. Have the next request load the session and modify the object in the way being tested.
4. Close the request so Spring Session saves under the configured save mode.
5. Reload the session from the repository using a new request.
6. Verify whether the value was saved or not according to the mode's semantics.

Run the same test suite against all three modes. Do not inspect only the in-memory object of the modifying request; reload from the repository to verify durable persistence.

In addition, run concurrency tests:

- Two requests updating two different attributes.
- Two requests updating the same attribute.
- One request reading an attribute while another updates it.
- One request logging out or deleting the session while another request is saving.

These tests uncover stale writes and verify how well the save mode fits actual update flows.

## 12. Common Pitfalls

| Symptom | Possible cause | Resolution |
|---|---|---|
| Object in session is mutated but data does not persist after the request | Using `ON_SET_ATTRIBUTE` without calling `setAttribute` again | Re-set the attribute or use immutable objects / replace-on-write |
| Read-only requests still trigger Redis writes | Using `ON_GET_ATTRIBUTE` or `ALWAYS` | Re-evaluate save mode and limit which attributes are read |
| Every request writes a large amount of data | `ALWAYS` with sessions containing large attributes | Switch to a mode matching update patterns and shrink session size |
| Session data overwritten during concurrent requests | Request saves a stale snapshot; save mode is not a lock | Use transactions/optimistic locking for business data and shrink session scope |
| Changing save mode has no effect | Property not bound or a different repository is active | Check properties, repository beans, and runtime configuration |
| Data appears only in the current request | Not checked after request completion or flush mode has not saved | Reload session from the repository and check flush mode |

## 13. Checklist Before Choosing SaveMode

- [ ] Clearly understand the differences between `ON_SET_ATTRIBUTE`, `ON_GET_ATTRIBUTE`, and `ALWAYS`.
- [ ] Audited code for in-place mutations of mutable objects in the session.
- [ ] With `ON_SET_ATTRIBUTE`, all updates that must persist call `setAttribute` again.
- [ ] Measured read-only request ratio and attribute sizes.
- [ ] Distinguished `SaveMode` from `FlushMode`.
- [ ] Configuration applied consistently across all instances.
- [ ] Tested against Redis and reloaded sessions after request completion.
- [ ] Tested concurrent requests and stale writes.
- [ ] Critical business data has its own transactions or synchronization mechanism.
- [ ] Have a rollout plan and latency monitoring after changing modes.

`ON_SET_ATTRIBUTE` works well when the application explicitly updates the session with `setAttribute`; `ON_GET_ATTRIBUTE` helps when changes to read objects must be saved, though it can rewrite read-only data; `ALWAYS` saves all attributes and simplifies change detection at a higher cost. Choose the mode based on how your code actually manipulates the session, separate it from flush timing, and verify persisted data after reloading from Redis—especially when concurrent requests update the same session.
