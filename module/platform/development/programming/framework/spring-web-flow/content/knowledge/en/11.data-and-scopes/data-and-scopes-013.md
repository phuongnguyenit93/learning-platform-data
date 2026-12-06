# Avoiding Services, Open Resources, or Large Data in the Model

*Chapter: Data and Scopes · Module: SPRING_WEB_FLOW*

A multi-step flow needs to retain certain data so users can move between screens, navigate back, or resume after a request. However, not every object the application touches belongs inside a flow's model or scopes. Services, database connections, file streams, sockets, request objects, and large datasets carry their own lifecycles or costs. Keeping them inside the flow model for too long causes lifecycle bugs, execution recovery failures, high memory usage, and poor scalability under concurrent users.

The `SPRING_WEB_FLOW` module teaches how to model web journeys with states, events, transitions, and subflows alongside form binding, validation, scope and session management, Spring MVC integration, testing, and error recovery. This lesson focuses on one vital design principle: models and scopes should hold only small data essential for the journey; short-lived operations and resources must be managed inside services or within the request using them.

After this lesson, you will be able to:

- Distinguish form and flow data from services, open resources, and infrastructure objects.
- Explain why connections, streams, ORM sessions, requests, or service instances must not be stored in the model.
- Pick scopes aligned with data lifecycles.
- Design compact DTOs instead of stuffing whole entity graphs or huge datasets into flows.
- Use IDs, search criteria, and pagination metadata to load data on demand.
- Manage resource closing, data consistency, and flow execution recovery.

## 1. What Should a Flow's Model Contain?

In a Spring Web Flow journey, the model is the data a view needs to display and accept input. Scopes hold that data for a bounded duration. For example, a checkout workflow may need recipient name, shipping address, delivery choice, and a draft order ID. These are small values meaningful to the journey that can continue across multiple requests.

The model is not a container for everything the application needs to run business logic. A form object holds user-entered data; services execute business logic; repositories or storage manage durable data; connections and streams stay open only for the operation using them.

| Object type | Proper home | Put in flow model/scope? |
|---|---|---|
| Compact DTO or form draft data | `viewScope` or `flowScope` per lifecycle | Yes, when needed by views or subsequent steps |
| Search criteria, current page, record ID | `viewScope` or `flowScope` | Yes, typically appropriate data |
| Spring service or repository | Spring application context | No; invoke bean via DI/expression |
| JDBC `Connection`, `ResultSet`, open transaction | Inside the service operation | No |
| `InputStream`, `OutputStream`, socket, file handle | Scope of the operation using the resource | No |
| `EntityManager` or Hibernate `Session` | Persistence context and transaction boundary | No |
| `HttpServletRequest`, response, `RequestContext` | Current request or integration layer | No |
| Lists of tens of thousands of records or large binaries | Database, object storage, or dedicated store | No; keep only a small page or reference |

A healthy model holds data that can be represented, validated, temporarily stored, and restored cleanly. It should not drag along objects with complex internal state, thread affinity, open system handles, or single-request validity.

## 2. Why Not Keep Services Inside the Model?

Spring services are typically container-managed beans. Services can be injected into controllers, components, or invoked via expressions in the flow definition. Their lifecycle and sharing semantics are managed by Spring; a user's model does not need to own a copy of a service.

Avoid designing a form object like this:

~~~java
public class CheckoutForm {
    private String recipient;
    private String address;

    // Do not embed collaborators inside form data objects.
    private CheckoutService checkoutService;
}
~~~

If that form object enters `flowScope`, the flow execution retains a reference to the service too. This mixes user data with application collaborators. Services may be singletons shared across requests, hold non-serializable dependencies, or carry internal state unrelated to a specific execution. Coupling services into models also makes form objects harder to test and reuse.

Keep services in the Spring context and keep form objects pure data:

~~~java
public class CheckoutForm {
    private String recipient;
    private String address;
    private String shippingMethod;

    public String getRecipient() {
        return recipient;
    }

    public void setRecipient(String recipient) {
        this.recipient = recipient;
    }

    public String getAddress() {
        return address;
    }

    public void setAddress(String address) {
        this.address = address;
    }

    public String getShippingMethod() {
        return shippingMethod;
    }

    public void setShippingMethod(String shippingMethod) {
        this.shippingMethod = shippingMethod;
    }
}
~~~

The flow calls the bean registered in the Spring application context by name:

~~~xml
<on-start>
    <evaluate expression="checkoutService.createForm()"
              result="flowScope.checkoutForm"/>
</on-start>

<view-state id="shipping" view="checkout/shipping">
    <transition on="continue" to="review">
        <evaluate expression="checkoutService.validateAndPrepare(
            flowScope.checkoutForm)"/>
    </transition>
</view-state>
~~~

In this example, `flowScope` holds the form data. The `checkoutService` bean stays managed by Spring and is resolved during expression evaluation. The service never becomes a field on `CheckoutForm` or a value stored inside a scope. When business logic changes, edit the service; when input fields change, edit the form object.

The same rule applies to repositories, `DataSource`s, HTTP clients, message producers, application contexts, and other collaborators. Inject them into services or responsible components. Never embed such dependencies inside DTOs, entities, or view-bound objects.

## 3. Do Not Hold Open Resources Across Multiple Requests

Connections, streams, sockets, and file handles represent resources allocated by the OS, database, or another service. They must normally be closed promptly. A flow execution can outlive a single request—users might even leave the browser and return later. Keeping open resources in `flowScope` or `conversationScope` exhausts connection pools, leaks file descriptors, or leaves unrecoverable state.

Objects never to hold in a model include:

- `java.sql.Connection`, `Statement`, `PreparedStatement`, and `ResultSet`.
- `InputStream`, `OutputStream`, readers, writers, and file handles.
- Sockets, HTTP response bodies, or client responses requiring closure.
- Hibernate `Session`, open transactions, or persistence contexts.
- Locks, threads, executor tasks, and thread-bound objects.
- `HttpServletRequest`, `HttpServletResponse`, `RequestContext`, and request-only objects.

Open and close resources inside the service executing the operation. For instance, when reading a file to compute summary metrics, the service consumes the stream within the same method:

~~~java
public ReportSummary summarize(String storedFileId) {
    try (InputStream input = fileStorage.open(storedFileId)) {
        return reportParser.summarize(input);
    } catch (IOException ex) {
        throw new ReportReadException("Unable to read report", ex);
    }
}
~~~

`try-with-resources` guarantees the stream closes when the method returns, even if reading throws an exception. The flow receives only a small result such as `ReportSummary` or a displayable error. It never retains the `InputStream` for the next state.

For JDBC, keep transactions and connections inside service/repository boundaries. Spring's transaction manager manages connection lifetimes per transaction; never grab a connection and store it in `flowScope` to reuse on the next request. A new HTTP request must not continue using a previous request's transaction or `ResultSet`.

### File Uploads and Downloads

Request-bound upload objects such as `MultipartFile` may point to framework-managed temporary files. Do not retain that object in the flow across steps. Validate and store its contents in managed storage, then keep an ID or storage key plus needed metadata:

~~~java
public UploadedFileInfo storeUpload(MultipartFile file) {
    validateFile(file);
    String storageId = fileStorage.store(file);
    return new UploadedFileInfo(
            storageId,
            file.getOriginalFilename(),
            file.getSize(),
            file.getContentType());
}
~~~

The flow can keep `UploadedFileInfo` or just `storageId`. When a later step needs processing, the service reopens the file from storage by ID and closes the stream within the same operation.

For large downloads, avoid reading the whole file into a `byte[]` inside `flowScope`. Use an endpoint or streaming response mechanism while closing streams cleanly. If users must download later, store the file in object storage or time-limited temporary storage and hold a safe reference token. Never store response objects or open streams in the execution.

## 4. Avoid Putting Large Data in Flow Scope

A flow can live for many minutes—far longer than a single request. If every execution retains a huge list, deep object graph, or binary payload, memory usage scales with active users and flows. Snapshotting, passivation, and cross-node session replication also grow expensive.

Examples to avoid:

- Storing tens of thousands of search results in `flowScope`.
- Putting entities with numerous lazy-loaded associations into form models.
- Holding a complete list of products, customers, or transactions just to display one page.
- Putting PDF files, images, or large uploads as byte arrays inside scope.
- Keeping full action histories or raw report datasets just to compute a few totals.

Instead, store search criteria, filters, page number, page size, and required IDs. When the view needs to render, the service queries one small page of data. For example:

~~~java
public class OrderSearchCriteria {
    private String keyword;
    private String status;
    private int pageNumber = 0;
    private int pageSize = 20;

    // getters and setters
}

public class OrderSummary {
    private String orderId;
    private String customerName;
    private String status;
    private BigDecimal total;

    // getters and setters
}

public class OrderPageView {
    private List<OrderSummary> items;
    private int pageNumber;
    private int pageSize;
    private long totalItems;

    // getters and setters
}
~~~

`OrderPageView` holds only a small page of summaries projected to needed fields. It carries neither full entity graphs nor file payloads. The service queries data by page:

~~~java
public OrderPageView findOrders(OrderSearchCriteria criteria) {
    int safePageSize = Math.min(Math.max(criteria.getPageSize(), 1), 50);
    int safePageNumber = Math.max(criteria.getPageNumber(), 0);

    return orderRepository.findSummaryPage(
            criteria.getKeyword(),
            criteria.getStatus(),
            safePageNumber,
            safePageSize);
}
~~~

Enforcing page size bounds on the server prevents clients from requesting huge pages. The repository should paginate in the database rather than loading all rows and slicing in Java.

In the flow, keep criteria and page number in `flowScope`, while the result page lives only in the active view:

~~~xml
<on-start>
    <evaluate expression="orderSearchService.createCriteria()"
              result="flowScope.criteria"/>
    <set name="flowScope.pageNumber" value="0"/>
</on-start>

<view-state id="results" view="orders/results">
    <on-entry>
        <evaluate expression="orderSearchService.findPage(
            flowScope.criteria, flowScope.pageNumber)"
            result="viewScope.page"/>
    </on-entry>
    <transition on="nextPage" to="nextPage"/>
</view-state>

<action-state id="nextPage">
    <set name="flowScope.pageNumber"
         value="flowScope.pageNumber + 1"/>
    <transition to="results"/>
</action-state>
~~~

This example keeps search criteria and page number in `flowScope` because they are needed across multiple renders. The result page data sits in `viewScope` since it serves only the `results` state. When returning to this state, the page reloads from the service using the criteria and page number. Ensure the view binds to the right properties on `OrderPageView` and uses an appropriate view resolver configuration.

For larger datasets, use cursor or token pagination instead of page numbers. If underlying records mutate between requests, define clearly how deleted, modified, or unauthorized records are handled.

## 5. Choosing Scopes by Data Lifetime and Size

No single scope fits every kind of data. Choose scopes based on required lifetime and payload size.

| Scope | Typical lifetime | Suitable data |
|---|---|---|
| `requestScope` | Current request | Temporary values used only in the current processing turn |
| `flashScope` | Short-lived across next transition/render | Success or error notifications |
| `viewScope` | While the current view state stays active | Small models and data serving only that screen |
| `flowScope` | Throughout the flow execution | Form drafts, search criteria, IDs, and cross-step selections |
| `conversationScope` | Within root conversation and related subflows | Minimal data shared between parent flow and child flows |
| `applicationScope` | Shared across the application | Shared reference data, immutable or synchronized |

For example, a shipping address being edited can stay in `flowScope` if the user moves back across steps. Search results shown on a single screen belong in `viewScope`. A short-lived "Saved" notification can use `flashScope`.

Never choose `conversationScope` just to keep data alive longer than `flowScope`. A conversation spans the parent flow and subflows, retaining data longer and exposing it to multiple parts of the workflow. Put data there only when genuine sharing is required.

`applicationScope` is no place for per-user data. Because it is shared across executions, mutating objects there affects multiple users. Reserve it for shared reference data with explicit synchronization, update, and caching policies.

Spring Web Flow scopes do not mean every object is stored inside one single `HttpSession`. How executions are stored, snapshotted, or restored depends on `FlowExecutionRepository` and deployment config. Whether the repository keeps executions in memory or uses another backend, small objects with clear lifecycles reduce both risk and overhead.

## 6. Serializability, Passivation, and Multi-Node Deployment

Some environments serialize or passivate session state, persist flow execution snapshots, or replicate sessions across nodes. In those setups, scoped objects must satisfy storage and deployment constraints. Service proxies, connections, streams, sockets, threads, or complex entity graphs are generally unfit for serialization.

Do not add `Serializable` to every class and consider it solved. A technically serializable object may still hold huge payloads, point to stale state, or pull in a massive object graph. What matters is keeping only essential, recoverable data.

For DTOs placed in `flowScope` or `conversationScope`, consider:

- Retain only fields required by remaining steps.
- Use simple, stable types with clear semantics.
- Never retain collaborators, request objects, or open resources.
- If the repository or container requires serialization, verify exact configuration rules and test the execution save/restore path.
- For entities, store IDs and reload instead of holding object graphs tied to closed persistence contexts.

Never assume an execution can recover on another node merely because its data is in `flowScope`. That depends on repository type, session replication, serialization settings, library versions, and how the app manages out-of-flow data.

## 7. Storing IDs Instead of Entities and Infrastructure State

In long-running flows, keeping ORM entities across multiple requests introduces subtle bugs. Entities can hold lazy-loading proxies, bidirectional associations, or references to closed persistence contexts. When a view touches a lazy relation, the app can crash due to a closed session. If an entity is edited across steps, in-memory state can also go stale compared to the database.

A safer pattern keeps an ID and a compact form DTO:

~~~java
public class EditOrderForm {
    private String orderId;
    private String deliveryNote;
    private String shippingMethod;

    // getters and setters
}
~~~

When the user confirms, the service reloads the record by ID, checks access rights and current status, applies allowed changes, and persists within a transaction:

~~~java
public void updateDelivery(EditOrderForm form, UserPrincipal user) {
    Order order = orderRepository.findById(form.getOrderId())
            .orElseThrow(OrderNotFoundException::new);

    authorizationService.checkCanEdit(order, user);
    order.updateDelivery(form.getDeliveryNote(), form.getShippingMethod());
    orderRepository.save(order);
}
~~~

An ID sent by the browser is not proof the user is authorized to read or modify that record. Services must always check permissions and business preconditions against fresh data before applying changes. If the record changed since the prior request, enforce conflict detection or prompt the user to reload.

For unsaved drafts, keep a DTO in `flowScope` and persist to the database at the right moment. If drafts must outlive the flow or resume days later, persist them in time-bounded storage and keep only the draft ID in the flow.

## 8. Closing Resources and Cleaning Temporary Data on Time

Keeping resources out of scopes goes hand-in-hand with clear closing and cleanup policies. Define who opens a resource, who owns it, and when it closes:

| Resource | Management strategy |
|---|---|
| JDBC connection/statement/result set | Managed by transaction manager or repository; closed within the operation |
| File streams | Use `try-with-resources` inside services |
| HTTP client response/body | Read or stream within request scope; close response per client API |
| Temporary uploaded files | Move to managed storage; keep only ID and metadata |
| Temporary exported files | Assign TTL; delete via cleanup policy or scheduled job |
| In-flow drafts | Delete or expire when flow ends per business policy |
| Reference data caches | Enforce TTL, size bounds, and proper invalidation |

Do not rely solely on users closing the browser to clean up data. Flows can expire, browsers can disconnect, or users can open multiple tabs. External temporary resources such as uploaded files or holds need TTLs or cleanup decoupled from browser lifecycles.

If a flow can finish through multiple end states, specify where shared cleanup runs versus branch-specific cleanup. Cleanup should be idempotent in case errors or retries invoke it twice. Never delete resources whose ownership has already transferred to another business process.

## 9. Protecting Data and Avoiding Sensitive References

Scopes and models may live in memory, in sessions, or in serialized snapshots depending on configuration. Therefore, avoid keeping passwords, secrets, long-lived access tokens, payment card numbers, or unneeded sensitive data merely for convenience in later steps.

For authentication data, use dedicated security mechanisms and keep only minimal references or status needed. Never place credentials into view-rendered DTOs, logs, error messages, or serialized objects. For personal data, retain only fields truly needed by the workflow and purge them once no longer needed per application policy.

When referencing files or records by ID, use unpredictable IDs or short-lived tokens where appropriate, while still enforcing authorization in services. An unpredictable ID never replaces authorization.

## 10. Signs Your Model Is Holding Too Much

These symptoms often indicate a flow execution is retaining the wrong kinds of data:

- Session or snapshot size grows steadily during usage.
- Active flow count is modest, yet heap consumption climbs rapidly.
- Database connection pools exhaust after users abandon steps partway.
- Serialization or passivation errors appear in multi-node deployments.
- Lazy-loading exceptions occur when a user returns to a screen after a request.
- A flow continues acting on stale data even though database records changed.
- Temporary files remain undeleted after users cancel workflows.
- Multiple executions reference the same mutable object and interfere with one another.

When investigating, inspect what sits inside `flowScope`, `conversationScope`, and `viewScope`, object graph sizes, flow execution lifetimes, repository config, and requests holding resources. Look beyond heap usage: check connection pools, file descriptors, temporary file counts, and session replication logs.

## 11. Before-and-After Design Example

Suppose a user searches orders, opens one order, edits delivery notes, and confirms. A problematic design puts the entire order list, the `Order` entity, a repository, and an open connection inside the model shared across screens.

A sounder design partitions data by responsibility:

| Component | Data or responsibility |
|---|---|
| `FlowScope` | Small search criteria, page number, `orderId`, form draft |
| `ViewScope` | Size-bounded single page of `OrderSummary` items |
| Spring service | Searching, checking permissions, loading entities, saving changes |
| Repository/transaction | Querying and writing data inside transactions |
| Storage | Storing uploaded files if needed, returning `storageId` |
| View | Rendering DTOs and firing events; holding no connections or entity graphs |

With this design, the flow advances across requests using compact values. When the user opens an order, the service loads fresh data by ID. Upon confirmation, the service verifies permissions and state, then saves changes transactionally. When the user leaves the flow, no connections or streams remain stranded in scope.

## 12. Checklist When Designing Flow Models

Before adding a property to a model or scope, ask:

1. Does the view or next step genuinely need this value?
2. Must the value live for one request, one view state, or the entire flow?
3. Can we store an ID or criteria instead of holding the full object?
4. Does the object hold any service, repository, connection, stream, request, or collaborator?
5. Does the object contain large collections, binary payloads, or unneeded entity graphs?
6. Can the data serialize/passivate under our deployment config?
7. If database records change, how will the flow reload or detect conflicts?
8. Who closes or deletes temporary resources, and when?
9. Is there any sensitive data to exclude from models, logs, or snapshots?
10. Do tests cover flow completion, timeout, retry, and execution recovery?

If an object fails lifecycle, size, or recoverability checks, move that responsibility to a service, repository, or storage layer and keep only a lightweight reference in the flow.

## Conclusion

A Spring Web Flow model should hold only data needed for the journey with lifecycles aligned to its scopes. Services and repositories belong in the Spring application context; connections, streams, sockets, and transactions belong inside operational boundaries; large datasets and binary payloads belong in databases or object storage. Flows typically need only compact DTOs, search criteria, IDs, selection state, and a bounded page of results.

Keeping models lightweight, closing resources promptly, and reloading data on demand makes flow executions easier to recover, lowers memory consumption, and removes hidden ties to prior requests' infrastructure state. That forms the foundation for stable multi-step journeys across concurrent users, multiple tabs, and resumed sessions.
