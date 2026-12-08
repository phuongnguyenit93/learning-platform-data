# Storing User State in Shared Objects

## 1. Problem: One Request's State Is Shared with Another Request

In a Model–View–Controller application, the Controller receives requests, calls Services, and prepares data for the View. In Spring MVC, Controllers and Services are registered as singleton beans by default in most cases. A single instance is used concurrently by multiple requests.

That works well when the bean holds shared dependencies and behavior that does not depend on a single user's private state. Problems arise when developers store request-specific or user-specific data in mutable fields of a shared bean, such as `currentUser`, `currentOrder`, `currentForm`, or `selectedBook`.

When two requests run concurrently, one request can overwrite data that the other just set. The result is not merely a display glitch: the application can return one person's data to another, update the wrong resource, or enforce permissions under the wrong identity.

For example, user A opens their profile page at the same time user B opens theirs. If the Controller keeps the current profile in a singleton field, the two requests can write to and read from the same memory location. This is a lifecycle and data-isolation bug, not purely a thread-synchronization issue.

## 2. Why Does This Bug Occur in MVC?

HTTP processes requests per invocation, yet singleton beans outlive individual requests. A shared bean can be called simultaneously by multiple threads:

~~~mermaid
sequenceDiagram
    participant A as User A Request
    participant C as Singleton Controller
    participant B as User B Request
    A->>C: Set currentUser = A
    B->>C: Set currentUser = B
    A->>C: Read currentUser
    C-->>A: Return B
    Note over A,B: State from two requests has been mixed
~~~

This can occur even when every request is valid and there is no bug in any single line on its own. Thread scheduling determines which request writes first and reads second; the bug can appear intermittently and be hard to reproduce.

In Spring MVC, the following objects typically warrant attention:

| Object | Typical Lifecycle | Risk When Holding User State |
|---|---|---|
| `@Controller` | Singleton | Mutable fields shared across multiple requests |
| `@Service` | Singleton | Storing `currentUser`, forms, or query results in fields |
| `@Repository` | Singleton | Holding query parameters or current Entities in fields |
| `@ControllerAdvice` | Singleton | Holding error details or user info from a previous request |
| Shared Mapper/Formatter | Usually singleton | Holding non-thread-safe mutable buffers or temporary variables |
| Static fields or custom singletons | Usually live for entire process | Sharing state across all requests and potentially across tenants |

Not every field in a singleton is dangerous. Immutable dependencies, configuration, thread-safe shared clients, and properly designed caches can be shared. The risk lies in data that varies per request or per user.

## 3. Flawed Example: Storing the Current User in a Controller

~~~java
@Controller
@RequestMapping("/profile")
public class ProfileController {
    private final ProfileService profileService;

    // Wrong: this field is shared by every request.
    private Profile currentProfile;

    public ProfileController(ProfileService profileService) {
        this.profileService = profileService;
    }

    @GetMapping
    public String show(Principal principal, Model model) {
        currentProfile = profileService.findByUsername(
                principal.getName());
        model.addAttribute("profile", currentProfile);
        return "profile/detail";
    }
}
~~~

Controllers are singletons by default. If request A sets `currentProfile` and request B overwrites it before A puts it into `Model`, A can receive B's profile. Request A might also render properly while a subsequent request mutates the field while A is still using that object.

Adding `synchronized` around the method is not a good fix. It forces requests to wait on one another, reducing throughput while keeping the architecture dependent on a shared state variable. If an object held in a field is returned to the View or used after the lock releases, the problem can still persist.

## 4. Right Approach: Using Request-Local Variables

If data is only needed during a single invocation, keep it in local variables inside the method:

~~~java
@Controller
@RequestMapping("/profile")
public class ProfileController {
    private final ProfileService profileService;

    public ProfileController(ProfileService profileService) {
        this.profileService = profileService;
    }

    @GetMapping
    public String show(Principal principal, Model model) {
        Profile profile = profileService.findByUsername(
                principal.getName());
        model.addAttribute("profile", profile);
        return "profile/detail";
    }
}
~~~

Each call to `show` has its own stack frame and local variables. Requests A and B cannot overwrite each other's `profile` variable. The Controller remains a singleton without holding request-specific data after the method returns.

Local variables do not automatically guarantee that the referenced object is immutable or thread-safe. If a Service returns a globally shared mutable object, mutating that object can still affect other requests. Distinguish the lifetime of a reference variable from the lifetime and ownership of the object it points to.

## 5. Keeping Services Stateless

Singleton Services should hold shared dependencies and configuration; request-varying data should be passed via parameters and held in local variables.

Example to avoid:

~~~java
@Service
public class CheckoutService {
    private UserId currentUserId;
    private Cart currentCart;

    public void checkout(UserId userId) {
        this.currentUserId = userId;
        this.currentCart = loadCart(userId);
        // Continues processing using shared fields...
    }
}
~~~

Stateless design:

~~~java
@Service
public class CheckoutService {
    private final CartRepository carts;
    private final OrderRepository orders;

    public CheckoutService(
            CartRepository carts,
            OrderRepository orders) {
        this.carts = carts;
        this.orders = orders;
    }

    public OrderId checkout(UserId userId) {
        Cart cart = carts.findByOwner(userId)
                .orElseThrow(CartNotFoundException::new);

        Order order = Order.from(cart, userId);
        orders.save(order);
        return order.id();
    }
}
~~~

`userId` is passed into the use case; `cart` and `order` are local variables. The Service does not store the current identity or cart in fields. When the caller needs to be identified, the application boundary extracts the authenticated identity and passes it into the use case as `Actor` or `UserId`.

Stateless does not mean a Service cannot use databases, caches, or shared clients. It means one invocation does not rely on mutable fields containing another invocation's private data.

## 6. Passing the Authenticated Identity Across the Application Boundary

Do not track the current user by assigning them to a singleton field. In web applications, identity should come from the configured authentication mechanism and then be passed explicitly into use cases.

Example object describing the actor:

~~~java
public record Actor(UserId userId, TenantId tenantId) {}

public record UpdateProfileCommand(
        Actor actor,
        String displayName
) {}
~~~

The Controller can obtain the principal from Spring Security and convert it into an `Actor` through a dedicated component:

~~~java
@Controller
@RequestMapping("/profile")
public class ProfileController {
    private final CurrentActor currentActor;
    private final ProfileService profileService;

    public ProfileController(
            CurrentActor currentActor,
            ProfileService profileService) {
        this.currentActor = currentActor;
        this.profileService = profileService;
    }

    @PostMapping
    public String update(
            @Valid @ModelAttribute("form") ProfileForm form,
            BindingResult errors) {
        if (errors.hasErrors()) {
            return "profile/form";
        }
        Actor actor = currentActor.require();
        profileService.update(new UpdateProfileCommand(
                actor, form.getDisplayName()));
        return "redirect:/profile";
    }
}
~~~

`CurrentActor` is an application abstraction that extracts identity from the current security context. Implementations can use `Authentication`/`Principal` or `SecurityContextHolder`; the Controller does not take `userId` from hidden fields or request bodies as an authoritative source.

Passing `Actor` explicitly makes Services easy to unit test and clarifies on whose behalf a use case executes. The Service must still verify permissions and ownership; having an `Actor` does not automatically prove that person is permitted to perform the operation.

## 7. Choosing the Right Scope for Data Lifetimes

If data needs to outlive a single method, choose storage based on its actual lifecycle:

| Need | Appropriate Storage | Example |
|---|---|---|
| Used only within one call | Local variables or parameters | Bound form, query results |
| Used across a single HTTP request | Request attribute or request-scoped bean | Correlation ID, auxiliary request data |
| Across multiple requests in one session | Session attribute or session-scoped bean | Short wizard, UI preferences |
| Long-lived, must survive logout or switch devices | Database draft or suitable persistent store | In-progress profile, draft order |
| Shared across many requests | Stateless singleton bean, immutable config, or safely designed cache | Services, immutable formatters, thread-safe HTTP clients |

Do not pick session storage merely to avoid singleton fields. Sessions outlive requests and normally hold state private to a browser session; expiration policies, authorization, and multi-tab handling must be considered.

### Request-Scoped Beans

Spring supports `@RequestScope` for objects living for the duration of a single HTTP request:

~~~java
import org.springframework.stereotype.Component;
import org.springframework.web.context.annotation.RequestScope;

@Component
@RequestScope
public class RequestContext {
    private String correlationId;

    public String getCorrelationId() {
        return correlationId;
    }

    public void setCorrelationId(String correlationId) {
        this.correlationId = correlationId;
    }
}
~~~

Request-scoped beans are helpful when multiple components within the same request need access to the same context. When injected into singleton beans, Spring typically needs a scoped proxy or `ObjectProvider` to resolve the per-request instance; never store a concrete request instance in a field beyond the end of the request.

Do not use request scope to store state that needs to span multiple requests. Once the request finishes, data in this scope is no longer available as progress storage.

### Session-Scoped Beans

For data genuinely belonging to a user session, `@SessionScope` or session attributes can be used. Example of small wizard state:

~~~java
import org.springframework.stereotype.Component;
import org.springframework.web.context.annotation.SessionScope;

@Component
@SessionScope
public class RegistrationWizardState {
    private String fullName;
    private String selectedPlan;

    public void updateIdentity(String fullName) {
        this.fullName = fullName;
    }

    public void selectPlan(String selectedPlan) {
        this.selectedPlan = selectedPlan;
    }

    public String fullName() { return fullName; }
    public String selectedPlan() { return selectedPlan; }
}
~~~

This object is suitable only for temporary wizard state. Never store shared Entities, connections, transactions, or unnecessary sensitive data in the session. When the wizard completes or is cancelled, clear the state appropriately rather than waiting for session timeout to clean it up.

**Session scope does not equal thread safety.** A user can open multiple tabs or send concurrent requests within the same session. If two requests update `RegistrationWizardState` at the same time, they can still overwrite each other. Use separate flow IDs per wizard, immutable versioned state updates, or appropriate synchronization.

## 8. Do Not Use Static Fields or Custom Singletons to Hold Users

Changing a field to `static` does not fix the bug; it widens the sharing scope. Every instance of the class in the same class loader sees the same static value.

~~~java
public class CurrentUserHolder {
    public static User currentUser;
}
~~~

This allows requests from different users to overwrite the same variable, and also makes tests order-dependent unless reset carefully. Likewise, a custom singleton via `getInstance()` can retain shared state beyond its intended scope.

Immutable static constants such as `static final int DEFAULT_PAGE_SIZE = 20` do not carry the same risk. The problem is mutable data that varies per request, user, or tenant.

## 9. ThreadLocal Is Not an Arbitrary User State Store

`ThreadLocal` creates a separate value per thread, so it is sometimes used to hold correlation IDs or context during synchronous processing. However, servlet containers reuse threads across many requests. If the value is not cleared, a subsequent request can read the previous request's data on that same thread.

Example manual cleanup that must reside in `finally`:

~~~java
private static final ThreadLocal<String> REQUEST_ID = new ThreadLocal<>();

public void handle(String requestId) {
    REQUEST_ID.set(requestId);
    try {
        process();
    } finally {
        REQUEST_ID.remove();
    }
}
~~~

This is strictly an illustrative example. In Spring Security applications, never create a parallel `ThreadLocal<User>` alongside the security context. Spring Security already manages `SecurityContext` according to the configured strategy, and the filter chain is responsible for clearing the context after the request.

`ThreadLocal` also does not automatically propagate to other threads. When using `@Async`, executors, or reactive pipelines, do not assume request context is automatically present in background tasks. Pass needed data explicitly or use framework-supported context propagation mechanisms.

## 10. Do Not Store User State in Shared View Models

A View Model or DTO created to display data for a request should normally be instantiated fresh for that request. Do not reuse a global mutable object and update its properties for the current user.

Flawed example:

~~~java
@Component
public class SharedProfileViewModel {
    private String displayName;
    private String email;

    public void load(Profile profile) {
        this.displayName = profile.displayName();
        this.email = profile.email();
    }
}
~~~

If the bean above is a singleton, two requests can observe mixed values. Instead, create a new record/DTO for each response:

~~~java
public record ProfileView(
        String displayName,
        String email
) {}

public ProfileView toView(Profile profile) {
    return new ProfileView(
            profile.displayName(),
            profile.email());
}
~~~

Records restrict mutation after creation. If internal fields hold collections or mutable objects, copy them or provide appropriate immutable structures; `record` only makes references `final`, not every nested object immutable.

## 11. Be Careful When Caching Per-User and Per-Tenant Data

Shared caches can be safe if keys and data policies are designed properly. A common mistake is caching personalized responses solely by resource ID:

~~~java
@Cacheable(cacheNames = "profileViews", key = "#p0")
public ProfileView profileView(ProfileId profileId, Actor actor) {
    // Result may depend on actor permissions and tenant.
    return buildProfileView(profileId, actor);
}
~~~

With `@Cacheable` when neither `key` nor `keyGenerator` is specified, Spring Cache defaults to building a key from all method parameters (for a single parameter, that parameter itself; for multiple parameters, a composite key). The bug in the example happens because the custom key uses only the first parameter (`#p0`, i.e., `profileId`), even though the result depends on `actor`. The first user can cause the cache to store a personalized result; a later request can erroneously receive that cached result. The fix is to identify which data truly depends on the actor, build keys containing sufficient security scope, or avoid caching personalized responses. Do not rely on the default key containing an actor object as a substitute for permission checks; ensure every attribute affecting the output is in the key and policies are still enforced on every request.

Example caching public data by ID:

~~~java
@Cacheable(cacheNames = "publicBooks", key = "#bookId")
public PublicBookView publicBook(BookId bookId) {
    return bookQuery.publicView(bookId);
}
~~~

Public caches can be shared if content is genuinely identical for everyone and contains no private data. For tenant data, keys must include the tenant ID. For results depending on user or permissions, include appropriate user/permission context or cache underlying data and enforce authorization on each request.

Cache keys do not replace authorization checks. Even if a key includes the tenant ID, the Service must still verify the actor is permitted to access the resource.

## 12. Asynchronous Tasks Must Not Rely on Request Fields

A request can finish while a background task is still running. Never store the current user in a singleton field and let the task read that field later:

~~~java
@Service
public class ExportService {
    private UserId currentUserId;

    public void startExport(UserId userId) {
        currentUserId = userId;
        executor.execute(() -> exportFor(currentUserId));
    }
}
~~~

If request B overwrites `currentUserId` before task A reads it, task A can export B's data.

Pass required data into a closure or immutable command:

~~~java
public void startExport(UserId userId, ExportId exportId) {
    ExportCommand command = new ExportCommand(userId, exportId);
    executor.execute(() -> exportFor(command));
}
~~~

Background tasks should use the identity and permissions clearly established when the job was created, or re-verify permissions against policy at execution time if business requirements demand current permissions. Never pass `HttpServletRequest`, session objects, or request-scoped beans into long-running tasks.

If a task needs `SecurityContext`, use supported context propagation such as `DelegatingSecurityContextExecutor` when appropriate, or pass `Actor`/ID explicitly. Pass only needed attributes; do not copy entire sessions or requests into jobs.

## 13. Protecting Multi-User and Multi-Tenant Data

Data boundaries are not just about giving each user a separate field. Every query and operation must scope access according to the authenticated identity.

Example Service accepting `Actor` and Repository scoping queries by tenant:

~~~java
public ProfileView getProfile(Actor actor, UserId targetUserId) {
    Profile profile = profiles.findByUserIdAndTenantId(
            targetUserId, actor.tenantId())
            .orElseThrow(ProfileNotFoundException::new);

    profilePolicy.requireCanView(actor, profile);
    return profileMapper.toView(profile);
}
~~~

Scoping queries by tenant reduces the risk of accidentally loading out-of-scope data. Policies must still check specific permissions such as owner, manager role, or allowed relationship. Do not take `tenantId` from a form as an authoritative source; `actor` must come from the security context or a trusted authentication mechanism.

Do not use a `currentTenant` field in a singleton to avoid passing the tenant ID. Pass scope explicitly via parameters or a properly lifecycle-managed request-scoped abstraction.

## 14. Testing for Shared State Bugs

Sequential tests may miss race conditions. Both categories of scenarios should be tested:

1. **Isolation across sequential requests:** request A finishes, request B starts; response B contains no leftover data from A.
2. **Isolation across concurrent requests:** two requests overlap in execution; each response contains only the corresponding user's data.

Suggested test matrix:

| Scenario | What to Verify |
|---|---|
| A views profile, then B views profile | Each response has the respective profile |
| A and B call the endpoint concurrently | No cross-contamination between the two responses |
| Two requests in the same session update a wizard | Conflicts handled by flow ID/version or chosen policy |
| Request A throws an exception | Request B receives no leftover state or error from A |
| Export jobs A and B run concurrently | Each job uses the exact `Actor`/`UserId` passed at job creation |
| Cache accessed by two tenants | Does not return views or data from the other tenant |
| Request reuses a thread from the pool | `ThreadLocal` was removed before the next request |

### Testing to Catch Overwritten Singleton State

You can write tests controlling execution order via `CountDownLatch` or `CyclicBarrier` instead of relying on random concurrent requests. A fake Service can pause request A after the Controller starts processing, let request B run through, and then resume A. If the Controller uses a `currentProfile` field, the test will catch request A receiving B's data.

For web endpoints, use MockMvc or HTTP integration tests with two distinct principals. Assert on the response body/model, not just the status code. Also verify the Service is called with the proper actor and ID.

For stable tests, control interleaving with latches/barriers and bounded timeouts; avoid `Thread.sleep()` hoping two threads collide. Running tests repeatedly can add confidence, yet does not substitute for deterministic ordering control.

## 15. Checklist When Reviewing Controllers and Services

Before placing a bean into shared use, ask:

- Is the bean singleton-scoped or held in a static field?
- Which fields change after the bean is constructed?
- Do those values depend on request, user, tenant, or screen?
- Can the field be converted into a parameter or local variable?
- Is the returned object mutable and shared elsewhere?
- If request/session scope is needed, are lifecycle and cleanup clear?
- Can two concurrent requests in the same session update the same state?
- Do cache keys include every security scope affecting the result?
- Do background tasks receive needed data via dedicated commands?
- Are there both sequential and concurrent tests using two distinct identities?

A practical rule of thumb: singletons hold immutable dependencies and configuration; requests hold request data; sessions hold intentional session state; databases hold long-lived progress; caches hold only shared data under explicit keys and policies.

## 16. Common Pitfalls

- **Storing `currentUser` in a Controller field:** another request can overwrite it and cause data leakage.
- **Storing current forms or Entities in a singleton Service:** data from separate calls gets mixed.
- **Making the field static:** widens the sharing scope across the entire process.
- **Adding `synchronized` to patch singleton state:** masks the symptom, serializes requests, and fails to fix the broken lifecycle.
- **Using session for all user data:** keeps state alive too long and causes multi-tab conflicts.
- **Assuming `@SessionScope` is automatically thread-safe:** multiple requests in the same session can still run concurrently.
- **Using `ThreadLocal` without `remove()`:** thread pools can carry state from one request to the next.
- **Passing request/session objects into background tasks:** tasks may execute after the scope ends.
- **Caching personal views solely by resource ID:** can return data belonging to another user or tenant.
- **Using `record` while holding mutable collections inside:** state can still be mutated indirectly.
- **Testing only single requests in isolation:** misses interleaving or leftover state across requests.

## 17. Conclusion

Storing user state in shared objects is a serious design mistake in MVC because Controllers, Services, Repositories, and many Spring components are singletons shared concurrently across requests. Mutable fields holding users, forms, Entities, or tenants can be overwritten, causing requests to receive the wrong data and causing cross-user leaks.

Keep per-invocation data in local variables, pass `Actor`/`UserId` across the application boundary, use request or session scope strictly matching data lifetimes, and store long-running progress in persistent storage. For caches and background tasks, explicitly define data scope and pass needed context directly. Test both sequential and concurrent scenarios with two users to verify each request sees only the data it is authorized to access.
