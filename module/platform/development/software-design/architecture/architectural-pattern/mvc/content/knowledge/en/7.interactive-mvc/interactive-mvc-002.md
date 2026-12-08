# Active Model and Passive Model

## 1. Why Are There Two Ways to Organize the Model in Interactive MVC?

In interactive MVC, the Model holds the state and rules of the problem domain, the View presents that state, and the Controller receives user actions and coordinates behavior. When the Model changes, the View needs to know when to update so it does not display stale data. There are two common ways to organize the update flow:

- **Active model:** The Model emits notifications when state changes. Views or interested components register listeners and update themselves upon receiving notification.
- **Passive model:** The Model changes state but does not emit notifications to the View itself. The Controller or coordinator actively requests new data and invokes the View to update.

In this lesson, active/passive describes **the mechanism for notifying and coordinating UI updates** in interactive MVC. It does not mean an active model runs in the background, saves data on its own, or sends requests automatically. Nor is it synonymous with the library name `Active Model`, `Active Record`, or the “anemic domain model” concept in other ecosystems.

## 2. The Model's Position in the MVC Flow

The Model does not need to know whether the View is built with desktop windows, HTML, or browser-side components. The Model is responsible for holding valid state and providing meaningful domain behaviors. The Controller receives actions from the user and calls those behaviors. The View displays a state snapshot or reacts to change notifications.

The difference between active and passive lies in the question: **who initiates updating the View after the Model changes?**

~~~mermaid
flowchart LR
    U[User] --> C[Controller]
    C -->|Business command| M[Model]
    M -->|Active: notify change| V[View]
    C -->|Passive: fetch data and refresh| V
    V --> U
~~~

The diagram outlines both options. A system can combine both: the Controller coordinates commands, the Model emits change notifications to multiple Views, while some other Views are only rendered when the Controller returns a response.

## 3. Active Model

### 3.1. How it works

An Active Model typically acts as the **Subject/Observable** in the Observer pattern. The View or presentation component registers as an **Observer/Listener**. When a valid action changes state, the Model emits a notification; observers receive the information and update the relevant display parts.

Typical flow:

1. The View registers to listen for changes on the Model.
2. The user interacts; the Controller receives the event and invokes a behavior on the Model.
3. The Model checks business rules and changes state if valid.
4. After the state has been updated, the Model emits a notification describing the change.
5. Listening Views read the new data or use the event's immutable payload to re-render.

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as Controller
    participant M as Active Model
    participant V1 as List View
    participant V2 as Counter View
    V1->>M: Register listener
    V2->>M: Register listener
    U->>C: Add a book
    C->>M: addBook(book)
    M->>M: Validate and update state
    M-->>V1: booksChanged(snapshot)
    M-->>V2: booksChanged(count)
    V1->>M: Read new list (if needed)
    V2->>M: Read new count (if needed)
~~~

In this model, the Controller does not need to know how many Views are observing the Model. One change can update a list table, a total book counter, and a statistics chart simultaneously.

### 3.2. Java example with PropertyChangeSupport

Java provides `PropertyChangeSupport` to implement property change notification. The example below uses a small book catalog:

~~~java
import java.beans.PropertyChangeListener;
import java.beans.PropertyChangeSupport;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class BookCatalogModel {
    private final List<Book> books = new ArrayList<>();
    private final PropertyChangeSupport changes =
            new PropertyChangeSupport(this);

    public void addBook(Book book) {
        Objects.requireNonNull(book, "book is required");

        List<Book> oldSnapshot = List.copyOf(books);
        books.add(book);
        List<Book> newSnapshot = List.copyOf(books);

        changes.firePropertyChange(
                "books", oldSnapshot, newSnapshot);
    }

    public List<Book> books() {
        return List.copyOf(books);
    }

    public void addPropertyChangeListener(
            PropertyChangeListener listener) {
        changes.addPropertyChangeListener(listener);
    }

    public void removePropertyChangeListener(
            PropertyChangeListener listener) {
        changes.removePropertyChangeListener(listener);
    }

    public record Book(String id, String title) {}
}
~~~

`addBook` validates the input, updates the list, and fires an event named `books`. Two snapshots are created using `List.copyOf` so observers do not receive references to the internal collection that could be arbitrarily modified. The `books()` method also returns an unmodifiable copy. The example assumes `Book` is an immutable record.

The View can register to receive events as follows:

~~~java
import java.beans.PropertyChangeEvent;
import java.beans.PropertyChangeListener;
import java.util.List;

public final class BookListView implements PropertyChangeListener {
    @Override
    public void propertyChange(PropertyChangeEvent event) {
        if ("books".equals(event.getPropertyName())) {
            @SuppressWarnings("unchecked")
            List<BookCatalogModel.Book> books =
                    (List<BookCatalogModel.Book>) event.getNewValue();
            render(books);
        }
    }

    private void render(List<BookCatalogModel.Book> books) {
        // Update table or list on the UI.
    }
}
~~~

When initializing the UI, the application assembly component registers the listener:

~~~java
BookCatalogModel model = new BookCatalogModel();
BookListView listView = new BookListView();
model.addPropertyChangeListener(listView);
~~~

In a real application, the View needs to be loaded with initial state using `model.books()` at initialization; listeners only receive changes emitted after registration. When the View is closed or no longer used, `removePropertyChangeListener` must be called to avoid retaining references to a View whose lifecycle has ended.

### 3.3. Advantages and costs

An Active Model is useful when one change needs to update multiple UI regions or dependent components. Views do not have to poll the Model repeatedly to check whether data has changed; the Model notifies them when a change occurs.

This approach also introduces design costs:

- Update flows can be harder to trace because one Model call triggers multiple listeners indirectly.
- Listeners can be registered twice or never removed, causing duplicate updates and memory leaks.
- A slow listener or one throwing an exception can affect the notification dispatch process without an appropriate handling policy.
- If notifications are fired on an inappropriate thread, the View may be updated on the wrong UI thread.
- A large change might generate too many small notifications, causing continuous UI re-renders.

An Active Model therefore requires clear conventions on event timing, payloads, execution order, listener errors, and registration lifecycles.

## 4. Passive Model

### 4.1. How it works

A Passive Model does not notify the View itself when state changes. It provides behaviors to mutate data and methods to read state. After calling the Model or Service, the Controller actively retrieves new data and instructs the View to render.

Typical flow:

1. The user interacts and the Controller receives the event.
2. The Controller calls a behavior on the Model or Service.
3. The Model updates state and returns a result.
4. The Controller retrieves a new snapshot or uses the returned result.
5. The Controller calls the View's update method.

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as Controller
    participant M as Passive Model
    participant V as View
    U->>C: Add a book
    C->>M: addBook(book)
    M->>M: Validate and update state
    M-->>C: Operation result
    C->>M: books()
    M-->>C: List snapshot
    C->>V: render(snapshot)
    V-->>U: Updated list
~~~

Here, the Controller knows exactly when the View needs refreshing. The Model does not need to maintain an observer list or depend on an event mechanism.

### 4.2. Java example

The passive Model provides only behaviors and readable data:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class PassiveBookCatalogModel {
    private final List<Book> books = new ArrayList<>();

    public void addBook(Book book) {
        books.add(Objects.requireNonNull(book));
    }

    public List<Book> books() {
        return List.copyOf(books);
    }

    public record Book(String id, String title) {}
}
~~~

The Controller coordinates updates:

~~~java
import java.util.List;

// View interface used in the Passive Model example.
public interface PassiveBookListView {
    void render(List<PassiveBookCatalogModel.Book> books);
}

public final class BookController {
    private final PassiveBookCatalogModel model;
    private final PassiveBookListView view;

    public BookController(
            PassiveBookCatalogModel model,
            PassiveBookListView view) {
        this.model = model;
        this.view = view;
    }

    public void addBook(PassiveBookCatalogModel.Book book) {
        model.addBook(book);
        view.render(model.books());
    }
}
~~~

The example omits business validation to focus on the View update mechanism. In a real application, the Controller usually calls a Service to execute the use case; the Service/Model enforces invariants and returns a result, and then the Controller selects the appropriate View or response.

### 4.3. Advantages and limitations

A Passive Model has an explicit control flow: reading a Controller action shows when data changes and when the View is rendered. It is easy to test, has minimal listener dependencies, and fits independent web requests well.

In return, if multiple Views need to stay synchronized with the same Model, the Controller may have to know about and update each View individually. If a change originates from outside the current Controller, Views will not automatically know until a coordinator calls refresh. Keeping multiple presentations consistent can become difficult as interactive applications grow complex.

## 5. Comparing Active Model and Passive Model

| Criterion | Active Model | Passive Model |
|---|---|---|
| Change notification | Model emits events or notifications | Model does not notify Views itself |
| Who initiates refresh? | Model emits signal; observers update | Controller/coordinator calls refresh |
| Relationship with View | View subscribes or receives events | View is called directly by Controller |
| Control flow | Partially indirect via listeners | Explicit in the Controller |
| Multiple Views observing | More natural as multiple observers can receive one change | Controller must coordinate relevant Views |
| Listener lifecycle | Requires registration and unregistration | No Model listeners required |
| Testing | Must test state and notifications | Usually tests commands, results, and render calls |
| Best suited for | Long-lived interactive UIs, multiple regions needing sync | Simple flows, request-response, few dependent Views |

Neither option is strictly better in all cases. Active Model reduces direct coupling between the Controller and Views but increases indirection. Passive Model makes control flow easier to read, though the Controller can end up knowing many presentation details.

## 6. Is an Active Model One with Business Logic and a Passive Model One with Only Data?

These two classifications must not be conflated.

In this lesson, **active/passive refers to whether the Model emits change notifications**. Meanwhile, whether a Model contains business behavior or only data concerns how the Domain Model is organized.

A Passive Model can still have methods like `borrowBook`, `returnBook`, `rename` and protect its own invariants. It simply does not emit notifications to Views. Conversely, an Active Model can notify when a property changes, yet it should not contain presentation logic or depend on HTML for that reason.

For example:

- `Book.borrow()` checks whether a book is available and updates its status. That is domain behavior; it does not determine whether the Model is active or passive.
- After `borrow()` succeeds, the Model emits `bookStatusChanged` so Views update. That is the active mechanism.
- If `borrow()` returns a result to the Controller and the Controller calls `view.render(...)`, that is the passive mechanism.

## 7. Distinguishing Notification, Domain Event, and Message

In system design, several kinds of notifications are easily lumped together as “events,” yet they serve different purposes:

| Type | Meaning | Example |
|---|---|---|
| Property-change notification | Signals that a Model property or snapshot changed so UI stays synchronized | `booksChanged`, `selectedBookChanged` |
| Domain event | Records that a business-meaningful event occurred | `BookBorrowed`, `LoanOverdue` |
| Integration message | Message exchanged with another system or process | Sending events via a message broker |

Views usually care about notifications sufficient to re-render. Domain events express what happened in the domain and can be consumed by multiple business policies. Integration messages also involve delivery, retries, idempotency, and consistency across systems.

Every property change should not be turned into a domain event. For instance, changing focus state on an input box is not a business event. Nor should an MVC Model publish messages to a message broker just to update a UI label; choose the mechanism according to actual scope and purpose.

## 8. Choosing by Application Type

### Desktop applications or long-lived interactive UIs

In a continuously running desktop application, multiple UI regions may observe the same Model. For example, when adding a book, the list table, total count, and category chart all need to update. An Active Model with Observer/Property Change Listener can fit well.

In Java Swing, component updates must occur on the Event Dispatch Thread (EDT). `PropertyChangeSupport` dispatches events synchronously on the thread calling `firePropertyChange`; if the Model changes from a background thread, listeners are not automatically switched to the EDT. The View must coordinate updates, for instance with `SwingUtilities.invokeLater`, and the Model needs a thread-safety strategy for shared state.

~~~java
model.addPropertyChangeListener(event -> {
    if ("books".equals(event.getPropertyName())) {
        SwingUtilities.invokeLater(() ->
                tableModel.replaceRows(model.books()));
    }
});
~~~

The snippet requires importing `javax.swing.SwingUtilities` and assumes `tableModel` belongs to the Swing UI. In JavaFX, use JavaFX's property/binding mechanism and UI thread accordingly.

### Server-side rendered web applications

In traditional web MVC, each request typically produces an HTML response and ends. The Controller calls business logic, retrieves data, and renders the View. This flow is close to a Passive Model: the Controller decides when to render the response.

There is no need to force the Model to send notifications to an HTML template already sent to the browser; the response is already a presentation at request processing time. When the user interacts next, the browser sends a new request and the server generates a new response.

### SPAs and asynchronously updated UIs

In an SPA, client-side state can be managed by a store or state container. When state changes, subscribers or components are notified to re-render. This mechanism resembles Active Model/Observer, even though frameworks may implement it via reactive streams, proxies, signals, or unidirectional data flow.

If the server needs to push changes to the client without waiting for a new request, WebSockets or Server-Sent Events can be used. This is a server-to-client communication transport; it does not automatically turn a Domain Model into an Active Model. Keep the boundary clear: the business layer emits domain events or updates state, and an application component translates changes into client messages.

## 9. Design Principles When Using Active Model

**Emit notifications after valid state has been updated.** Do not notify success before the Model completes the action. If an operation fails due to an invariant, the View should not receive a false notification that state changed.

**Notify meaningful and sufficiently granular changes.** You can notify the changed property or change type instead of broadcasting the entire state after every action. However, the payload needs enough information for observers to update accurately without making excessive queries.

**Do not let the Model depend on specific Views.** The Model can expose generic listener or publisher interfaces, but should not import table classes, UI components, or HTML templates.

**Avoid sharing mutable collections.** Return immutable snapshots or controlled read APIs so observers cannot alter internal state outside the Model's behaviors.

**Manage subscription lifecycles.** Views should unsubscribe when closed or no longer observing. For listeners in temporary contexts, a subscription mechanism with a `close` method makes cleanup easier to control.

**Define error and ordering policies.** One failing listener should not silently prevent other listeners from receiving events if the application requires all observers to be updated. Consider logging, isolating errors, and avoiding invoking callbacks while holding Model locks.

**Manage threads and transactions.** If the Model is shared across threads, protect state and determine whether notifications fire before or after commit. Never emit a “saved” event before a transaction might fail or roll back.

## 10. Testing Active Model and Passive Model

### Testing Active Model

- When adding a valid book, Model state changes and listeners receive the right notification.
- When an operation violates an invariant, state remains unchanged and no success notification is fired.
- Notification payload does not allow listeners to mutate internal collections.
- After unsubscribing, a listener receives no further changes.
- Multiple listeners receive notifications according to the designed policy.
- If UI updates require a specific thread, verify thread switching to the UI thread in the adapter/View layer.

Conceptual test example:

~~~java
AtomicReference<PropertyChangeEvent> received = new AtomicReference<>();
model.addPropertyChangeListener(received::set);

model.addBook(new BookCatalogModel.Book("B-1", "Java Basics"));

assertEquals("books", received.get().getPropertyName());
assertEquals(1, model.books().size());
~~~

This is an illustrative snippet; full test code needs to instantiate `model`, import `java.beans` and `java.util.concurrent.atomic` types, and also test the listener removal case.

### Testing Passive Model

- Calling valid behaviors updates the Model accurately.
- The Controller calls the View with the post-operation snapshot.
- When business logic fails, the Controller does not render a success state.
- For read requests, the Controller passes the right data into the View Model.
- With multiple operations, update and response ordering is clearly defined.

Passive Models are generally easy to unit test because there is no need to register listeners or verify callback chains. However, the Controller must be tested to ensure every success and error branch chooses the right View or response.

## 11. Common Design Mistakes

- **Assuming active means running in the background:** a notification is only a change signal; it does not create threads or perform persistence on its own.
- **Letting the Model know concrete Views:** couples the Model to presentation technology and reduces reusability.
- **Failing to remove listeners:** closed Views stay retained in memory or continue receiving events.
- **Firing events before finishing updates:** observers read intermediate state or state that never gets committed.
- **Firing too many events:** one logical operation triggers multiple unnecessary renders.
- **Assuming listeners run on the UI thread:** easily causes errors when the Model is mutated from worker threads.
- **Treating Passive Model as a behavior-poor data structure:** a passive Model still needs to protect business rules.
- **Confusing property notifications with domain events:** UI-oriented changes are not necessarily business events.
- **Using notifications as a substitute for concurrency control:** listeners do not prevent data from being overwritten; transactions and state synchronization remain necessary.

## 12. Conclusion

An Active Model emits notifications when state changes so Views or observers update themselves. A Passive Model does not emit notifications on its own; the Controller or coordinator actively retrieves new data and calls the View to render. These two organizational approaches differ in control flow and component coupling, not in whether the Model contains business behavior.

When choosing, consider how many Views need to react to the same change, whether the interface is long-lived or request-scoped, whether changes arrive from multiple sources, and how well the team can manage listeners, threads, and callback errors. Choose the simplest mechanism that still preserves state consistency and interactive responsiveness.
