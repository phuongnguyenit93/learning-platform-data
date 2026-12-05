# Distinguishing When Data Is Saved from Which Data Is Saved

When using Spring Session, persisting a session to Redis or JDBC raises two independent questions:

1. **When** are changes written to the repository?
2. **Which attributes** of the session are included in that write?

Spring Session has two corresponding policy groups: FlushMode controls when data is flushed; SaveMode controls the scope of session attributes that are saved. These two policies work together, not as replacements for each other. Choosing them properly reduces I/O operations, avoids missing updates in mutable objects, and controls serialization overhead when running across multiple instances.

This lesson is framed around a Servlet application using Spring Session with a shared session store such as Redis or JDBC. The application still interacts through HttpSession; Spring Session manages synchronizing the session with the repository. Configuration property names and support levels may vary depending on the Spring Boot, Spring Session, and repository versions, so always check against your project's actual version.

## 1. Two Different Questions in a Single Save

A session can hold multiple attributes:

- Shopping cart information.
- UI or language preferences.
- State of a multi-step workflow.
- SecurityContext in a stateful Spring Security configuration.
- Metadata managed by Servlet/Spring Session such as last accessed time and max inactive interval.

Suppose a controller reads the shopping cart, adds a product, and returns a response. Spring Session needs to determine when to write the changes and which attributes need to be written. FlushMode answers the question of timing. SaveMode answers the question of the attribute set.

| Policy | Question | Example |
|---|---|---|
| FlushMode | When are changes pushed to the repository? | Write immediately when a change occurs or batch until the request is saved |
| SaveMode | Which attributes need to be written during the save? | Only attributes that were set, attributes that were read, or all attributes |

You can visualize it as follows:

    Request modifies HttpSession
              |
              v
       Track attributes
              |
              | SaveMode determines scope
              v
       Attributes to save
              |
              | FlushMode determines timing
              v
       SessionRepository
              |
              v
        Redis / JDBC

SaveMode does not choose the data store and does not decide when writes happen. FlushMode does not decide which attributes are considered modified. Confusing these two concepts can lead to a configuration that reduces write count while saving the wrong set of attributes, or tracks the right attributes while generating excessive I/O operations.

## 2. FlushMode: When Changes Are Written

FlushMode specifies when the repository receives session changes. The two common modes are ON_SAVE and IMMEDIATE.

| Mode | Behavior | Characteristics |
|---|---|---|
| ON_SAVE | Batches changes and writes when the repository is asked to save the session | Typically reduces the number of writes within a single request |
| IMMEDIATE | Pushes changes to the repository as early as possible when a change is recorded | Changes can appear in the data store sooner, at the cost of potentially higher I/O |

### 2.1. ON_SAVE

With ON_SAVE, Spring Session tracks changes throughout the request. When the request completes or the response is about to commit, SessionRepositoryFilter invokes the session-saving mechanism and the repository writes the marked changes.

Example:

~~~java
@PostMapping("/cart/items")
public String addItem(HttpServletRequest request) {
    HttpSession session = request.getSession();

    Cart cart = (Cart) session.getAttribute("cart");
    if (cart == null) {
        cart = new Cart();
    }

    cart.add("BOOK-01");
    session.setAttribute("cart", cart);

    return "redirect:/cart";
}
~~~

In the flow above, ON_SAVE allows batching session updates within the request. Before the redirect is committed, Spring Session saves the necessary changes and updates the session ID/cookie if applicable. The subsequent GET request can restore the updated cart from the repository.

ON_SAVE is usually the right choice for typical Servlet requests because a single request may call setAttribute multiple times. Batching changes helps reduce the number of writes to Redis or JDBC. However, data is only written when the save point executes; if the process crashes before then, unflushed changes may not yet exist in the repository.

### 2.2. IMMEDIATE

With IMMEDIATE, changes are pushed to the repository earlier rather than waiting for the save point at the end of the request. This mode can be useful if the application needs to minimize the window during which changes exist only in the in-flight request state.

In return, a request that updates multiple attributes can trigger more write operations. If each operation causes serialization or a network round trip, the cost can increase noticeably.

IMMEDIATE is not a transaction spanning the entire request. If a request updates an attribute and later hits a business error, the write that already occurred is not automatically rolled back just because the final response is an error. The application must design consistency for related business operations itself.

### 2.3. FlushMode Is Not a Transaction Guarantee

IMMEDIATE should not be understood as guaranteeing that every change is durably committed to every replica or every node instantaneously. It only controls when Spring Session pushes changes through the repository according to the implementation's capabilities.

Similarly, ON_SAVE does not mean the entire request and all database operations run inside a single transaction. The session repository may use its own connection and transaction mechanism. If business logic requires atomic updates to orders, balances, or inventory, use proper business transactions and data models instead of relying on FlushMode.

## 3. SaveMode: Scope of Attributes Written

SaveMode determines which set of session attributes is included in a save operation. The common modes are ON_SET_ATTRIBUTE, ON_GET_ATTRIBUTE, and ALWAYS.

| Mode | Attributes included in the save | When it is useful |
|---|---|---|
| ON_SET_ATTRIBUTE | Attributes set or updated via setAttribute during the request | When the application explicitly replaces/re-sets attributes |
| ON_GET_ATTRIBUTE | Attributes read via getAttribute as well as attributes that are set | When the application reads and mutates mutable objects in the session |
| ALWAYS | All attributes of the session | When a simple saving approach is needed, prioritizing coverage over write cost |

SaveMode primarily applies to session attributes. It does not determine whether a session exists or is invalidated, nor does it replace saving session metadata such as last accessed time or expiration. Session creation, deletion, and lifecycle updates are still handled by the repository according to its own contract.

A common point of confusion: ON_SET_ATTRIBUTE does not mean other attributes in the session are deleted. It means the current save only needs to write the attributes marked under that policy. Attributes saved in previous requests still remain in the repository unless removed or replaced.

## 4. Why ON_SET_ATTRIBUTE Requires Care with Mutable Objects

Suppose a session holds a Cart object. A controller reads that object and directly modifies its list of items:

~~~java
Cart cart = (Cart) session.getAttribute("cart");
cart.add("BOOK-02");
~~~

The getAttribute call returns a reference to the Cart object in the session. The cart.add() call mutates the internal state of the object without calling HttpSession.setAttribute(). If SaveMode only tracks attributes that were set, the repository may not mark the cart attribute as needing to be written.

As a result, the current request sees the updated cart in memory, while the next request loading from Redis/JDBC may still see the old data.

There are two common ways to handle this.

**Approach 1: Re-set the attribute after modifying it.**

~~~java
Cart cart = (Cart) session.getAttribute("cart");
cart.add("BOOK-02");
session.setAttribute("cart", cart);
~~~

Calling setAttribute informs Spring Session that the attribute has changed. This is usually the easiest approach to read and verify when using ON_SET_ATTRIBUTE.

**Approach 2: Use ON_GET_ATTRIBUTE if the access pattern fits.**

With ON_GET_ATTRIBUTE, attributes read via getAttribute are also marked for writing during the save. Therefore, internal mutations on a mutable object read during the request can be saved even if the code does not call setAttribute again.

This approach can fit a codebase with many patterns that read and mutate session objects. However, if a request only reads an attribute without modifying it, the attribute may still be rewritten, increasing serialization and I/O. Thus, ON_GET_ATTRIBUTE should be chosen based on how the application uses the session, not assumed by default to be safer.

## 5. ALWAYS and the Cost of Writing All Attributes

ALWAYS instructs the repository to write all session attributes during a save. This can be useful when the application has update patterns that are hard to track or wants to prioritize simplifying change detection.

For example, a session might contain:

- Cart with many line items.
- UserPreferences containing UI settings.
- WizardState storing form progress.
- SecurityContext storing Authentication.

If each request only changes WizardState while ALWAYS rewrites everything, the repository may have to serialize Cart, UserPreferences, and SecurityContext as well. With large objects or expensive serialization, this increases CPU usage, bandwidth, and latency.

ALWAYS also does not solve design flaws such as storing inappropriate objects in the session, concurrent updates overwriting each other, or using the session as a long-term business data store. It only broadens the set of attributes written on each save.

A practical rule is to keep the session small, store only data needed across requests, and choose a SaveMode aligned with how attributes are updated.

## 6. Combining FlushMode and SaveMode

The two policies combine along two independent axes. For example:

| FlushMode | SaveMode | Meaning |
|---|---|---|
| ON_SAVE | ON_SET_ATTRIBUTE | Batch until the save point, write only attributes that were set/updated |
| ON_SAVE | ON_GET_ATTRIBUTE | Batch until the save point, also write attributes that were read |
| ON_SAVE | ALWAYS | Batch until the save point, write all attributes |
| IMMEDIATE | ON_SET_ATTRIBUTE | Write marked attribute changes early |
| IMMEDIATE | ON_GET_ATTRIBUTE | Write marked changes early, including attributes that were read |
| IMMEDIATE | ALWAYS | Broad data scope, early write timing; weigh the cost carefully |

The table shows the principle of how they combine; exact behavior also depends on the repository and version. In particular, IMMEDIATE does not mean the repository always writes the entire session after every read. SaveMode remains the policy that determines which attributes are marked for the save operation.

A commonly sensible choice for web applications is ON_SAVE combined with ON_SET_ATTRIBUTE, while code calls setAttribute after mutating mutable objects. This configuration makes both the write point and the changed attributes explicit. If a codebase has many places that read and mutate objects without re-setting them, consider ON_GET_ATTRIBUTE or refactoring updates to mark changes explicitly.

## 7. Redis Configuration Example in Spring Boot

With the Spring Session Redis module, configuration can be placed in application.yml:

~~~yaml
spring:
  session:
    store-type: redis
    timeout: 30m
    redis:
      flush-mode: on-save
      save-mode: on-set-attribute
      namespace: shop:session
~~~

In this example:

- store-type selects the Redis repository.
- timeout sets the maximum inactive interval of the session.
- flush-mode selects when writes occur.
- save-mode selects the set of attributes saved.
- namespace partitions the application's keys in Redis.

Property prefixes and valid values depend on the Spring Boot/Spring Session version. Check the configuration metadata and documentation for your project's version before applying.

If using manual Java configuration, the corresponding properties can be configured via repository configuration or the annotation that enables the repository, depending on the version:

~~~java
@Configuration
@EnableRedisHttpSession(
    flushMode = FlushMode.ON_SAVE,
    saveMode = SaveMode.ON_SET_ATTRIBUTE,
    maxInactiveIntervalInSeconds = 1800
)
class SessionConfiguration {
}
~~~

If the application uses Spring Boot auto-configuration, prefer the properties supported by Boot. Avoid both enabling the repository manually and letting auto-configuration create a competing configuration.

For JDBC, verify which policies the repository and version in use support, as well as the corresponding property prefix. Do not copy spring.session.redis.* configuration to JDBC. Regardless of the repository, keep clear the two questions of when data is saved and which attributes are saved.

## 8. What SaveMode Does Not Control

SaveMode is only one part of the session writing mechanism. It is not a general data filter and does not decide what data is allowed to exist in the application.

The following fall outside the direct scope of SaveMode:

- Data in business databases such as orders or user profiles.
- Standalone caches not stored in HttpSession.
- Uploaded files or data on object storage.
- Session invalidation and session ID revocation.
- Authentication and authorization policies.
- Business transactions across multiple repositories.
- Data retention or deletion rules required by regulations.

For example, calling session.invalidate() instructs the repository to delete the session per its lifecycle contract. That is not an operation that saves only a subset of attributes under SaveMode. Similarly, updating TTL or last accessed time belongs to session lifecycle metadata and is handled by the repository mechanism.

Do not try to use SaveMode to ensure a sensitive attribute is removed. If data needs to be deleted, call removeAttribute or invalidate the session according to your business rules, then test that the repository reflects the deletion.

## 9. Modifying Attributes, Removing Attributes, and Nested Objects

It is important to understand three types of operations:

~~~java
// Set a new attribute or replace its value
session.setAttribute("theme", "dark");

// Read an attribute
Object cart = session.getAttribute("cart");

// Remove an attribute
session.removeAttribute("wizardState");
~~~

setAttribute and removeAttribute are explicit mutating operations that Spring Session can track. getAttribute is only a read; with ON_SET_ATTRIBUTE, merely reading does not make the attribute require writing. With ON_GET_ATTRIBUTE, the read attribute is marked according to the policy.

Nested objects also need attention. If a session stores a Map containing a Cart, and code mutates a list inside the Map without calling setAttribute, the change may not be detected under ON_SET_ATTRIBUTE. The safe approach is to create a new state or re-set the attribute after modifying it:

~~~java
@SuppressWarnings("unchecked")
Map<String, Object> state =
        (Map<String, Object>) session.getAttribute("state");

state.put("step", "PAYMENT");
session.setAttribute("state", state);
~~~

In business code, encapsulate update operations inside a service rather than letting multiple controllers freely mutate mutable objects. This makes it clear where an attribute needs to be marked as changed and makes testing easier.

## 10. Impact on Performance and Scalability

Write policies affect CPU, network, and data store load.

| Choice | Potential cost | Risks to watch |
|---|---|---|
| ON_SAVE | Fewer writes in a typical request | Unflushed changes if the process stops before the save point |
| IMMEDIATE | More round trips when multiple changes occur | Increased Redis/JDBC load and intermediate states |
| ON_SET_ATTRIBUTE | Serializes only marked attributes | Missed internal object mutations if not re-set |
| ON_GET_ATTRIBUTE | Many read attributes may be rewritten | Increased serialization even when some requests only read |
| ALWAYS | May serialize all session attributes | Higher CPU, bandwidth, and latency when sessions are large |

To evaluate impact, do not measure only the number of write commands. Observe session size, serialization/deserialization time, repository latency, writes per request, and save error rates. For JDBC, also watch connection pool load, transactions, and update queries. For Redis, watch latency, network throughput, and memory consumption.

Do not optimize by picking the mode with the fewest writes while ignoring correctness. If an important change is not saved, the next request may process stale state. Conversely, writing every attribute on every request can turn the session store into a bottleneck.

## 11. Concurrent Requests and Limits of Write Policies

Suppose two requests share the same session. Request A loads a cart with two items. Request B also loads the same snapshot. A adds a third item and saves; B changes a UI preference and saves the snapshot it is holding.

Whether SaveMode is ON_SET_ATTRIBUTE or ALWAYS, writing attributes can still suffer from race conditions. If both requests save a session object or an attribute carrying stale state, the later request's update can overwrite the earlier change. FlushMode IMMEDIATE also does not turn a sequence of operations into an atomic update.

To handle this:

- Avoid using a session attribute as a counter or state modified concurrently by multiple requests.
- Keep session updates small and low-contention.
- Use atomic update statements, transactions, or optimistic locking in the business database when needed.
- For critical operations, read the latest state in a service and validate conditions before writing.
- Test multiple concurrent requests with the same cookie, including cases that modify the same attribute and cases that modify different attributes.

Sessions are suited for holding short-lived interaction context. They do not replace a transactional data store that requires atomicity or strong consistency.

## 12. Example of Testing Differences Between Policies

A simple test can be used to observe SaveMode:

~~~java
@Test
void updatesMutableAttribute() throws Exception {
    MockHttpSession session = new MockHttpSession();
    session.setAttribute("cart", new Cart(List.of("BOOK-01")));

    mockMvc.perform(post("/cart/add")
            .session(session)
            .param("sku", "BOOK-02"))
        .andExpect(status().isOk());

    mockMvc.perform(get("/cart")
            .session(session))
        .andExpect(jsonPath("$.items.length()").value(2));
}
~~~

This illustrates the test logic; Spring Test's MockHttpSession does not itself verify an actual Redis/JDBC repository. To test SaveMode and FlushMode, run the application with the corresponding Spring Session repository and send requests through SessionRepositoryFilter.

An integration test suite should cover:

1. Creating a session and storing a new attribute with setAttribute.
2. Sending a subsequent request to confirm the attribute exists.
3. Reading and mutating a mutable object without calling setAttribute, comparing ON_SET_ATTRIBUTE and ON_GET_ATTRIBUTE behavior.
4. Mutating the same object and then calling setAttribute, confirming ON_SET_ATTRIBUTE persists the change.
5. Removing an attribute with removeAttribute and confirming subsequent requests no longer see that value.
6. With ALWAYS, checking that an attribute not read during the request is still saved per the policy.
7. With ON_SAVE, confirming changes appear after the request's save point.
8. With IMMEDIATE, observing write timing against the repository and confirming it is not confused with a business transaction.
9. Issuing a redirect after modifying the session to confirm the session is saved before the response commits.
10. Sending multiple concurrent requests to check for overwritten updates.

For Redis/JDBC, use a real data store or a compatible integration environment to verify serialization, TTL, flush, and save behavior. A unit test with mocks does not prove that the repository persisted the data correctly.

## 13. Choosing Policies Based on How the Application Uses Sessions

The following guidelines can serve as a starting point:

| How the application updates the session | Suggestion |
|---|---|
| Always calls setAttribute after making changes | ON_SET_ATTRIBUTE is usually appropriate |
| Often reads and mutates mutable objects without re-setting them | Consider ON_GET_ATTRIBUTE or refactor to re-set |
| Wants every attribute written on every save | ALWAYS, after measuring overhead |
| Requests make multiple session changes and should batch writes | ON_SAVE |
| Clear reason to push changes earlier | Consider IMMEDIATE and check data store load |
| Large session where requests modify only a few attributes | ON_SET_ATTRIBUTE combined with ON_SAVE usually reduces write work |

Do not choose policies based only on mode names. Inspect actual access patterns: do controllers mutate mutable objects, do services replace attributes, does the session hold SecurityContext or large objects, and can requests end with redirects, errors, or streaming?

## 14. Configuration and Operations Workflow

A safe rollout workflow can include:

1. Identify the repository and Spring Session version in use.
2. List the attributes that truly need to be stored in HttpSession.
3. Check whether the code calls setAttribute after mutating mutable objects.
4. Choose SaveMode based on how attributes are accessed and updated.
5. Choose FlushMode based on desired write timing and I/O cost.
6. Confirm the configuration is loaded under the right profile and not overridden by custom beans.
7. Test normal requests, redirects, errors, logout, and concurrent requests.
8. Measure session size, write count, latency, and serialization cost.
9. When upgrading Spring Boot/Spring Session, re-verify defaults and configuration properties.

In multi-instance systems, nodes need compatible configurations for repository, serializer, namespace, and write policies. If one instance uses a different SaveMode or version, alternating routed requests can exhibit inconsistent persistence behavior. Centralized configuration management and controlled version rollouts help prevent this.

## Conclusion

FlushMode and SaveMode control two distinct aspects of session persistence. FlushMode decides when changes are pushed to the repository; SaveMode decides which attributes are included in the save. ON_SAVE typically batches writes until the end of the request or before the response commits, while IMMEDIATE pushes changes earlier. ON_SET_ATTRIBUTE tracks attributes that are set, ON_GET_ATTRIBUTE extends to attributes that are read, and ALWAYS writes all attributes. Choose them based on how your application updates sessions—especially mutable objects—and verify with integration tests against Redis/JDBC and concurrent requests.
