# Null Key and Value Restrictions in ConcurrentHashMap

## 1. Why Does ConcurrentHashMap Not Accept null?

`ConcurrentHashMap` is a concurrent collection in `java.util.concurrent`. It allows multiple threads to read and update the map simultaneously with synchronization guarantees defined in the API. An important rule of this class is that **it does not accept `null` as a key or value**.

This rule applies to both positions:

- You cannot add a mapping whose key is `null`.
- You cannot add a mapping whose value is `null`.
- Lookup or update operations using a `null` key are also rejected.
- Operations taking a value are not allowed to use `null` as the value to compare or write into the map.

Example:

~~~java
ConcurrentHashMap<String, String> map =
    new ConcurrentHashMap<String, String>();

map.put("user-1", "An");

String name = map.get("user-1"); // "An"
String missing = map.get("user-2"); // null: không có mapping
~~~

If the key does not exist, `get(key)` returns `null`. Because the map never stores a `null` value, this result has a clear meaning: at the time of reading, the map has no mapping for that key.

This rule is still preserved in modern Java. It is part of the usage contract of `ConcurrentHashMap`, not an implementation detail that can be arbitrarily changed.

This lesson belongs to the **Concurrent Collections** chapter of the **JAVA_VERSION_JAVA5** module. The focus is on the reason for forbidding null, how to interpret lookup results, the affected APIs, and how to represent the states “no data yet”, “searched but no result”, or “result found” without putting null into the map.

## 2. Which Operations Reject null?

The core operations of `ConcurrentHashMap` do not accept a null key or null value:

| Operation | Behavior with null |
|---|---|
| `put(null, value)` | Throws `NullPointerException` |
| `put(key, null)` | Throws `NullPointerException` |
| `putIfAbsent(null, value)` | Throws `NullPointerException` |
| `putIfAbsent(key, null)` | Throws `NullPointerException` |
| `get(null)` | Throws `NullPointerException` |
| `containsKey(null)` | Throws `NullPointerException` |
| `containsValue(null)` | Throws `NullPointerException` |
| `remove(null)` | Throws `NullPointerException` |
| `replace(key, null)` | Throws `NullPointerException` |
| `replace(key, oldValue, null)` | Throws `NullPointerException` |

Overloads with key or value arguments also follow the non-null rule. When using a specific API, check that method's contract; the design principle remains not passing null into key/value positions of the map.

Example:

~~~java
ConcurrentHashMap<String, String> map =
    new ConcurrentHashMap<String, String>();

map.put("theme", "dark");

// Mỗi dòng sau đều ném NullPointerException:
map.put(null, "value");
map.put("theme", null);
map.get(null);
map.containsKey(null);
map.containsValue(null);
~~~

Do not use `NullPointerException` as a normal control-flow branch. Validate input data at the data-receiving boundary and return a meaningful error to the calling layer.

### A Null Key Differs from a Non-Existent Key

The following two cases are not the same:

- `map.get("unknown")`: valid key with no mapping yet, result is null.
- `map.get(null)`: invalid key argument, method throws `NullPointerException`.

Do not conflate the two cases into the same “not found” state. A null key is usually an input data error or programming bug that needs to be detected early.

## 3. Meaning of get(key) When Values Cannot Be null

In a map that allows storing a null value, a null result from `get(key)` can have two meanings:

1. The key is not in the map.
2. The key is in the map, but the stored value is null.

The caller must additionally call `containsKey(key)` to distinguish the two cases.

`ConcurrentHashMap` eliminates this ambiguity by disallowing null values:

~~~java
String value = map.get(key);

if (value == null) {
    // Không có mapping cho key tại thời điểm get được thực hiện.
} else {
    // Có mapping và value khác null.
}
~~~

This is the direct benefit of the null rule: a single lookup can distinguish “no mapping” from “has a mapping carrying data” without needing an extra read via `containsKey`.

However, the timing limitation must be understood accurately: a null result only states that the read did not observe a mapping. Another thread can still add the key right after `get` returns. It does not guarantee that the key will remain absent in the future.

## 4. Why Is This Rule Useful in a Concurrent Environment?

In a regular map, a caller sometimes has to combine two operations:

~~~java
if (map.containsKey(key)) {
    return map.get(key);
}
return loadValue();
~~~

If the map allows null values, two operations help distinguish a null mapping from an absent key. However, in a multithreaded environment, another thread can update or remove the mapping between the two calls. The results of the two operations do not form an atomic transaction.

With `ConcurrentHashMap`, null values are forbidden, so `get(key)` returning null already indicates an absent key at the time of reading. This simplifies the read path and avoids having to use `containsKey` followed by `get` just to distinguish a null mapping.

Example:

~~~java
String cached = cache.get(userId);

if (cached != null) {
    return cached;
}

// Không có mapping được quan sát ở lần get.
// Có thể cần tải dữ liệu và cập nhật cache.
~~~

This code snippet only illustrates how to interpret the read result. If multiple threads load data for the same key concurrently, they can still both observe a cache miss and both perform the load. The null rule does not by itself guarantee that only one thread does that work. An atomic operation or a separate coordination mechanism is needed if you want to avoid duplicate loading.

## 5. Do Not Use containsKey Followed by put as an Atomic Operation

The following pattern has a race condition:

~~~java
if (!map.containsKey(key)) {
    map.put(key, value);
}
~~~

Two threads can execute concurrently:

1. Thread A checks and sees the key is not present yet.
2. Thread B also checks and sees the key is not present yet.
3. Both call `put`.
4. The value written by the later thread can replace the earlier value.

If the goal is to install the value only when the key does not exist yet, use `putIfAbsent`:

~~~java
String previous = map.putIfAbsent(key, value);

if (previous == null) {
    // Lời gọi này đã cài đặt mapping.
} else {
    // Một mapping đã tồn tại; previous là value hiện có.
}
~~~

Because null values are forbidden, a null result from `putIfAbsent` indicates that the operation added the mapping. This is an atomic operation for a single key under the `ConcurrentMap` contract.

Both key and value inputs must still be non-null. `putIfAbsent` is not a way to convert null into a default value; it rejects null like other update operations.

## 6. Atomic Operations Related to Mappings

The null rule makes the results of conditional operations easier to interpret. Important methods available since Java 5 include:

| Method | Meaning | Result |
|---|---|---|
| `putIfAbsent(key, value)` | Add if no mapping exists yet | Returns null if just added; if already present, returns the old value |
| `remove(key, value)` | Remove if key currently maps to the exact specified value | Returns boolean |
| `replace(key, value)` | Replace value if key currently exists | Returns old value or null if absent |
| `replace(key, oldValue, newValue)` | Replace if current mapping matches oldValue | Returns boolean |

Conditional update example:

~~~java
ConcurrentHashMap<String, Integer> counters =
    new ConcurrentHashMap<String, Integer>();

counters.put("login", Integer.valueOf(3));

boolean replaced = counters.replace(
    "login",
    Integer.valueOf(3),
    Integer.valueOf(4)
);
~~~

`replace(key, oldValue, newValue)` replaces only when the current mapping still has a value equal to `oldValue`. If another thread has changed the value, the operation returns false instead of blindly overwriting.

Conditional removal example:

~~~java
boolean removed = counters.remove(
    "login",
    Integer.valueOf(4)
);
~~~

The operation removes only if the mapping at execution time still matches the specified key/value pair. The key and value arguments must not be null.

These operations are better than a sequence of `get` then `put` or `containsKey` then `remove` when needing to update a mapping based on the current state of that key itself.

## 7. Distinguishing an Absent Key from Business Data Not Found

A cache typically has at least three states:

| State | Meaning |
|---|---|
| No entry yet | Not looked up yet or entry expired/removed |
| Entry indicating not found | Looked up and confirmed no data exists |
| Entry containing data | Looked up and data found |

You cannot represent all three states by using null as a value in `ConcurrentHashMap`. Instead, store a non-null result object.

Example:

~~~java
final class LookupResult<V> {
    private final boolean found;
    private final V value;

    private LookupResult(boolean found, V value) {
        this.found = found;
        this.value = value;
    }

    static <V> LookupResult<V> found(V value) {
        if (value == null) {
            throw new IllegalArgumentException(
                "Giá trị tìm thấy không được null"
            );
        }
        return new LookupResult<V>(true, value);
    }

    static <V> LookupResult<V> notFound() {
        return new LookupResult<V>(false, null);
    }

    boolean isFound() {
        return found;
    }

    V getValue() {
        if (!found) {
            throw new IllegalStateException("Không có giá trị");
        }
        return value;
    }
}
~~~

Usage in cache:

~~~java
ConcurrentHashMap<String, LookupResult<User>> users =
    new ConcurrentHashMap<String, LookupResult<User>>();

users.put("u-100", LookupResult.found(user));
users.put("u-404", LookupResult.<User>notFound());
~~~

Here the map value is always a non-null `LookupResult` object. The `value` field inside the `notFound` result can be null because that is internal state of the object, not a null value put directly into `ConcurrentHashMap`.

When reading:

~~~java
LookupResult<User> result = users.get(userId);

if (result == null) {
    // Chưa có cache entry.
} else if (!result.isFound()) {
    // Đã tra cứu và xác nhận không tìm thấy user.
} else {
    User user = result.getValue();
    // Đã tìm thấy user.
}
~~~

This representation clearly distinguishes a cache miss from a negative cache entry. In real systems, negative entries usually need a time-to-live (TTL) so newly created data later can appear; `ConcurrentHashMap` does not provide TTL on its own.

## 8. Using Optional in Modern Java

Since Java 8, `Optional` can be used to represent a result that may or may not have a value:

~~~java
ConcurrentHashMap<String, Optional<User>> users =
    new ConcurrentHashMap<String, Optional<User>>();

users.put("u-100", Optional.of(user));
users.put("u-404", Optional.<User>empty());
~~~

Meaning:

- `users.get("u-999") == null`: the cache does not have an entry yet.
- `users.get("u-404")` returns an `Optional.empty()`: a negative lookup result is stored.
- `users.get("u-100")` returns `Optional.of(user)`: a found result is stored.

`Optional.empty()` is a non-null object, so it can be stored as a value. Do not call `Optional.of(null)`; this method throws `NullPointerException`. If a data source can return null and you want to convert it to an empty Optional, `Optional.ofNullable(value)` is an option, but you must clearly determine whether a source null truly means “not found”.

`Optional` belongs to Java 8 and later. In code that needs Java 5 compatibility, use a dedicated result class like `LookupResult` in the previous section or a sentinel object with a clear type and meaning.

Do not overuse `Optional` for every field or every parameter. It is useful for representing an optionally absent result at API boundaries, but it does not make `ConcurrentHashMap` accept null.

## 9. Null Rules of computeIfAbsent and Mapping Computation APIs

Since Java 8, `ConcurrentHashMap` has mapping computation methods such as `computeIfAbsent`, `computeIfPresent`, `compute`, and `merge`. They still follow the non-null rule for passed keys/values.

### computeIfAbsent

~~~java
ConcurrentHashMap<String, User> users =
    new ConcurrentHashMap<String, User>();

User user = users.computeIfAbsent(
    userId,
    new java.util.function.Function<String, User>() {
        public User apply(String id) {
            return loadUser(id);
        }
    }
);
~~~

Behavior:

- Null key or null function: throws `NullPointerException`.
- Function returns a non-null user: the mapping is installed if the key is not present yet.
- Function returns null: no mapping is created; the key remains absent.

The last point is very important: returning null from the mapping function is not a way to store a negative cache entry. If you want to cache a “not found” result, the function must return a non-null result object, such as `LookupResult.notFound()` or `Optional.empty()`.

### computeIfPresent

`computeIfPresent` calls the remapping function only when the key currently has a mapping. If the function returns null, the current mapping is removed.

### compute

`compute` calls the remapping function with the current value (or null if there is no mapping yet). If the function returns null, the mapping is removed or not created. The key and function arguments must not be null.

### merge

`merge` requires a non-null key, provided value, and remapping function. If the key does not have a mapping yet, the provided value is attached. If a mapping already exists, the function combines the old value with the new value. If the function result is null, the mapping is removed.

| API | Null Input | When Function Returns null |
|---|---|---|
| `computeIfAbsent` | Null key/function rejected | Does not create mapping |
| `computeIfPresent` | Null key/function rejected | Removes existing mapping |
| `compute` | Null key/function rejected | Removes mapping or keeps absent state |
| `merge` | Null key/value/function rejected | Removes mapping if remapping is called and returns null |

Mapping computation APIs are atomic operations under the `ConcurrentHashMap` contract for the key being processed. The mapping function should be short and simple. Do not perform long I/O, wait on external locks, or recursively update other mappings in the same map inside the function; such operations can cause other updates to be blocked or lead to recursive update errors.

## 10. Null Is Not a Signal to Remove a Mapping in put

You cannot call `put(key, null)` to request removing a mapping. That operation throws `NullPointerException`.

To remove, use the removal API:

~~~java
map.remove(key);
~~~

If removing only when the value still equals the value read earlier, use the conditional form:

~~~java
map.remove(key, expectedValue);
~~~

Similarly, do not use `replace(key, null)` to represent “removed” or “no value”. Call `remove` or store an explicit business state if the key still needs to exist.

Distinguish:

- **No mapping:** use `remove` or never add the key.
- **Has mapping but business result is not found:** store a non-null state object.
- **Want to update a mapping:** use `put`, `replace`, `putIfAbsent`, or an appropriate compute API.

## 11. Checking for null at Data Boundaries

In real applications, null can arrive from requests, configuration files, deserialized data, databases, or external APIs. Validate before accessing the map:

~~~java
public User findCachedUser(
        ConcurrentHashMap<String, User> cache,
        String userId) {

    if (userId == null) {
        throw new IllegalArgumentException(
            "userId không được null"
        );
    }

    return cache.get(userId);
}
~~~

The example converts an input error into `IllegalArgumentException` at a business API. If the method is an internal API and the contract specifies that null is a programming error, you can use `NullPointerException` with a clear message or a consistent parameter-checking mechanism across the project.

Do not silently convert a null key into an empty string:

~~~java
// Tránh nếu chuỗi rỗng không phải một key nghiệp vụ hợp lệ.
String safeKey = userId == null ? "" : userId;
~~~

This approach can cause multiple invalid requests to write to the same key and mix data together. Only normalize null into a fallback key if that is a clearly defined business rule, not a way to dodge exceptions.

## 12. Compound Operations Still Need Concurrency Design

The null rule makes a single `get` easy to interpret, but it does not make a sequence of multiple operations atomic.

Example:

~~~java
User user = cache.get(userId);

if (user == null) {
    user = loadUser(userId);
    cache.putIfAbsent(userId, user);
}
~~~

If `loadUser` returns null, `putIfAbsent` throws `NullPointerException`. If two threads both see a cache miss, both can call `loadUser`. `putIfAbsent` only guarantees one mapping wins on update; it does not prevent the duplicate loading that already happened beforehand.

You can handle a null value from the source according to the business contract:

~~~java
User loaded = loadUser(userId);

if (loaded != null) {
    User previous = cache.putIfAbsent(userId, loaded);
    if (previous != null) {
        loaded = previous;
    }
} else {
    // Không tìm thấy: quyết định không cache hoặc cache
    // một LookupResult.notFound() khác null.
}
~~~

If only one thread should perform the load per key, an additional coordination mechanism is needed. With Java 8+, `computeIfAbsent` can compute the mapping atomically for the key, but the function needs to be short and simple. For long I/O loads, consider storing a future/task representing the load or using a dedicated caching mechanism with timeout and error control.

Do not put a null `Future` or placeholder result into the map. The placeholder must be a non-null object, and the lifecycle of completion, failure, timeout, and retry must be defined.

## 13. Comparing ConcurrentHashMap Rules with HashMap

`HashMap` and `ConcurrentHashMap` have different null contracts:

| Characteristic | HashMap | ConcurrentHashMap |
|---|---|---|
| Null key | Allows one null key | Not allowed |
| Null value | Allows multiple mappings with null value | Not allowed |
| `get(key)` returns null | Can be an absent key or a stored null value | Indicates no mapping at read time |
| Safe for concurrent updates by multiple threads | No | Yes under the concurrent map contract |
| Atomic per-key updates | Does not provide guarantees equivalent to ConcurrentMap | Has operations like `putIfAbsent`, `replace`, `remove(key,value)` |

Do not migrate code from `HashMap` to `ConcurrentHashMap` while ignoring places that write null. An application can run normally with `HashMap` and start throwing `NullPointerException` after switching to `ConcurrentHashMap`.

Before migrating, check:

- Can any key be null?
- Can any value be null?
- Is null representing “not found”, “not loaded yet”, “removed”, or “not applicable”?
- Is any code using `containsKey` to distinguish a null mapping?
- Is any update API passing null with the intention of removing?

Migrating to a concurrent data structure is also an opportunity to clarify the application's state model.

## 14. Common Mistakes and How to Handle Them

| Mistake | Consequence | How to Handle |
|---|---|---|
| Putting a null key into the map | `NullPointerException` | Validate the key before updating |
| Putting a null value into the map | `NullPointerException` | Use a non-null result type or sentinel |
| Thinking `get` returning null means the key definitely will not appear afterward | Ignores the possibility of another thread adding the mapping right after the read | Interpret the result only at read time; use atomic operations when needed |
| Using `containsKey` followed by `put` | Race condition between calls | Use `putIfAbsent` |
| Using null to remove | `NullPointerException` | Use `remove` |
| Using `computeIfAbsent` returning null to cache a negative result | No mapping is created; next time the function may be called again | Return a non-null state object |
| Thinking `compute` returning null stores a null value | The mapping is removed or not created | Return a non-null state object if the entry must be kept |
| Storing Optional via `Optional.of(null)` | `NullPointerException` | Use `Optional.empty()` or validate input data |
| Using a single fallback key for all null inputs | Can mix invalid requests into the same entry | Reject null or normalize according to business rules |
| Letting a mapping function do long I/O or recursively update the map | Can block other updates or cause recursive update errors | Keep the function short and simple; orchestrate I/O separately |

## 15. Complete Example: Cache Distinguishing Miss, Not Found, and Found

The following example uses Java 5-compatible syntax. The cache stores `LookupResult<User>` to distinguish the three states without storing null values:

~~~java
import java.util.concurrent.ConcurrentHashMap;

public class UserCacheDemo {

    static final class User {
        final String id;
        final String name;

        User(String id, String name) {
            this.id = id;
            this.name = name;
        }
    }

    static final class LookupResult<V> {
        private final boolean found;
        private final V value;

        private LookupResult(boolean found, V value) {
            this.found = found;
            this.value = value;
        }

        static <V> LookupResult<V> found(V value) {
            if (value == null) {
                throw new IllegalArgumentException(
                    "value không được null"
                );
            }
            return new LookupResult<V>(true, value);
        }

        static <V> LookupResult<V> notFound() {
            return new LookupResult<V>(false, null);
        }

        boolean isFound() {
            return found;
        }

        V getValue() {
            if (!found) {
                throw new IllegalStateException("Không tìm thấy");
            }
            return value;
        }
    }

    private final ConcurrentHashMap<String, LookupResult<User>> cache =
        new ConcurrentHashMap<String, LookupResult<User>>();

    LookupResult<User> find(String userId) {
        if (userId == null) {
            throw new IllegalArgumentException("userId không được null");
        }

        LookupResult<User> result = cache.get(userId);

        if (result == null) {
            User loaded = loadUser(userId);

            LookupResult<User> candidate;
            if (loaded == null) {
                candidate = LookupResult.<User>notFound();
            } else {
                candidate = LookupResult.found(loaded);
            }

            LookupResult<User> previous =
                cache.putIfAbsent(userId, candidate);

            result = previous == null ? candidate : previous;
        }

        return result;
    }

    private User loadUser(String userId) {
        if ("u-100".equals(userId)) {
            return new User("u-100", "An");
        }
        return null;
    }
}
~~~

Explanation:

- `cache.get(userId) == null`: no cache entry yet.
- `LookupResult.notFound()`: looked up and confirmed not found.
- `LookupResult.found(user)`: user found.
- The map always receives a non-null `LookupResult`.
- `putIfAbsent` atomically decides which entry is kept if multiple threads load concurrently.

The example can still load the same user multiple times when multiple threads observe a cache miss together. `putIfAbsent` prevents overwriting an already-installed mapping, but it does not guarantee a single call to `loadUser`. If loading is expensive, add a single-flight mechanism or use an appropriate computation API in Java 8+.

In a real cache, you need to define an expiration time for `notFound` results, how entries are removed or refreshed, and how data source errors are handled. You should not turn connection errors or timeouts into `notFound`, because those two states have different business meanings.

## 16. Self-Check Exercises

### Exercise 1 — Looking Up an Absent Key

A map is created with `new ConcurrentHashMap<String, String>()` and does not have a mapping for `"missing"` yet. What is the result of `map.get("missing")`?

**Answer:** `null`, because the key has no mapping at read time. This is not a null value stored in the map.

### Exercise 2 — Null Key

What happens when calling `map.get(null)`?

**Answer:** `NullPointerException`. A null key is not allowed; it differs from a valid key that does not exist yet.

### Exercise 3 — Null Value

Can you call `map.put("user-1", null)` to represent that the user has not been loaded yet?

**Answer:** No. `ConcurrentHashMap` rejects null values. Either do not create an entry when not loaded yet, or store a non-null state object.

### Exercise 4 — putIfAbsent Result

What does `putIfAbsent(key, value)` returning null mean when the arguments are valid?

**Answer:** The call installed the mapping because the key previously had no mapping. If the key already had one, the method returns the current value. Null values cannot exist, so the result is unambiguous.

### Exercise 5 — Caching a Not-Found Result

A system wants to remember that a product code was looked up and does not exist. Should null be used as the value?

**Answer:** No. Store a non-null sentinel or result object such as `LookupResult.notFound()`; Java 8+ can use `Optional.empty()`.

### Exercise 6 — computeIfAbsent Returning null

If the mapping function of `computeIfAbsent` returns null, what is stored?

**Answer:** No mapping is created. Subsequent calls may still run the mapping function if the key remains absent. To cache a negative result, return a non-null object representing that result.

### Exercise 7 — Race Condition

Two threads run `if (!map.containsKey(key)) map.put(key, value)` concurrently. Is it guaranteed that only one thread executes the update?

**Answer:** No. Two separate operations do not form an atomic operation. Use `putIfAbsent` if the goal is to add only when the key is not present yet.

### Exercise 8 — Removing a Mapping

To remove a key from `ConcurrentHashMap`, can you call `put(key, null)`?

**Answer:** No. Use `remove(key)` or `remove(key, expectedValue)` if conditional removal is needed.

## 17. Key Takeaways When Applying in Modern Java

**`ConcurrentHashMap` does not allow null keys or null values.** Therefore, `get(key)` returning null means the read saw no mapping for that key; there is no case where the key is mapped to null. This rule makes lookup results unambiguous and supports concurrent operations such as `putIfAbsent`, `replace`, and `remove(key, value)`.

Do not use null to represent a confirmed cache miss, data not found, a loading error, or a removal request. Distinguish states with a non-null result object, a clearly typed sentinel, or `Optional` in Java 8+. Use `remove` to delete, `putIfAbsent` for conditional insertion, and compute APIs when atomic per-key updates are needed.

Null is not a synchronization protocol. A `get` returning null does not stop another thread from adding a mapping right afterward; multi-call sequences like `containsKey` then `put` still have race conditions. Validate keys/values at data boundaries, keep mapping functions short, and design cache lifecycles clearly so the null rule continues to keep the system easy to understand and safe in a multithreaded environment.
