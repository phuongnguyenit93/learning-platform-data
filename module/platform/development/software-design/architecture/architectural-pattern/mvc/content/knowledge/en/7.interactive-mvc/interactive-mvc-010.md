# Keeping Selection and State Consistent Across Multiple Views

In an MVC application with multiple Views, the same object or interaction context can appear in several places. For example, a product management screen has a list on the left, details on the right, and a summary bar at the top. When the user selects a product in the list, both the detail pane and the summary bar need to reflect that same product.

To keep Views consistent, the application must determine which state is shared, which component has authority to mutate state, and how changes are communicated to relevant Views. If each View keeps its own selection variable, the UI easily falls into an inconsistent state where the list highlights product A while the detail pane displays product B.

## 1. Understanding Shared Interaction State

A screen can have multiple kinds of state. Not all of them need to be shared across Views.

| State Type | Examples | Appropriate Scope |
|---|---|---|
| Business state | Order status, product price, inventory quantity | Business Model and authoritative persistence store |
| Shared interaction state | Selected product ID, selected item set, shared filters, current page | Model or store dedicated to the UI context |
| View-local state | Cursor position, hover state, unsubmitted typed text, tooltip open state | The View owning that interaction |

For example, when selecting product ID 42, the application can store `selectedProductId = 42` inside a `SelectionModel`. The list uses this ID to highlight the selected row; the detail pane uses it to load and display the product; the summary bar uses it to display the name and status.

Viewing a selection is not necessarily a business change. Selecting an order to inspect its details does not alter the order's status. Therefore, separate business Models from UI interaction state. They may connect to one another, yet they have different lifecycles and update rules.

## 2. A Single Authoritative Source for Shared State

An important principle is that each piece of shared interaction state should have one authoritative source within that interaction scope. Views read the same state and send change intents to the component managing that state.

~~~mermaid
flowchart TD
    U[User selects product] --> V1[List View]
    V1 --> C[Controller]
    C --> S[Selection Model]
    S -->|selectedProductId = 42| E[Notify change]
    E --> V1
    E --> V2[Detail View]
    E --> V3[Summary View]
    V1 -->|Highlight row 42| R1[List UI]
    V2 -->|Load details 42| R2[Detail UI]
    V3 -->|Display product 42| R3[Summary bar]
~~~

This flow has four steps:

1. The user interacts with one View.
2. The View forwards the intent to the Controller.
3. The Controller asks `SelectionModel` to update the selection.
4. `SelectionModel` notifies registered Views of the new state.

Each View only renders its relevant data. The list View does not need to call the detail View directly to ask it to change content. Nor does the detail View need to know which button the user clicked in the list.

If multiple Views write to their own separate `selectedId` variables, the application has multiple sources of truth. A shared `SelectionModel` or store centralizes mutations and reduces the risk of Views contradicting each other.

## 3. Designing Selection State

Before implementing, clarify the semantics of the selection.

### 3.1. Single selection

Single selection stores one ID or `null` when no item is selected:

~~~java
Long selectedProductId;
~~~

This fits master–detail screens where the user selects one row to inspect its details.

### 3.2. Multi-selection

Multi-selection stores a set of IDs:

~~~java
Set<Long> selectedProductIds;
~~~

A set avoids duplicate IDs. If selection order matters—such as priority order or operation order—use an ordered collection rather than a `Set` that makes no ordering guarantee.

### 3.3. Scope of selection

A selection must belong to an appropriate context. For example, `selectedProductId` in an inventory management window does not have to match `selectedProductId` in a sales window. Determine whether selection is shared across:

- One screen or a group of Views serving one use case.
- One tab or one window.
- One user session.
- Multiple devices or users monitoring a shared resource.

Never use a single global variable for all web users. Each user's or session's selection state must be isolated within the proper scope.

### 3.4. Selection and filters

If a user selects product 42 and then changes a filter so product 42 is no longer in the list, the application needs a clear policy:

- Clear the selection if only visible items may be selected.
- Keep the selection if the detail pane should still show the current product despite the filtered list.
- Move to the first valid remaining item if UX rules require an item to always be selected.

Do not let each View infer this policy on its own. The Controller or state-managing component must apply one consistent rule.

## 4. Java: SelectionModel Notifying a New Selection

The example below uses Java `PropertyChangeSupport` to emit notifications when the selected ID changes. It assumes operations run sequentially on the same UI thread.

~~~java
import java.beans.PropertyChangeListener;
import java.beans.PropertyChangeSupport;
import java.util.Objects;

public final class SelectionModel {
    private final PropertyChangeSupport changes =
            new PropertyChangeSupport(this);

    private Long selectedProductId;

    public Long getSelectedProductId() {
        return selectedProductId;
    }

    public void addSelectionListener(PropertyChangeListener listener) {
        changes.addPropertyChangeListener("selectedProductId", listener);
    }

    public void removeSelectionListener(PropertyChangeListener listener) {
        changes.removePropertyChangeListener("selectedProductId", listener);
    }

    public void select(Long productId) {
        Long previous = selectedProductId;
        if (Objects.equals(previous, productId)) {
            return;
        }

        selectedProductId = productId;
        changes.firePropertyChange(
                "selectedProductId",
                previous,
                productId
        );
    }
}
~~~

The `select` method is the point where selection state changes. When the new ID matches the current ID, the Model avoids emitting redundant notifications. When the ID changes, the Model updates state and sends old and new values to listeners.

`null` indicates no item is selected. Views must handle this case to clear stale details or display a prompt instructing the user to pick an item.

## 5. Multiple Views Observing One Selection

### 5.1. List View reflecting selection

The list View registers a listener to know which ID should be highlighted:

~~~java
import java.beans.PropertyChangeEvent;
import java.beans.PropertyChangeListener;

public final class ProductListView
        implements PropertyChangeListener, AutoCloseable {
    private final SelectionModel selection;
    private final ProductSelectionController controller;

    public ProductListView(
            SelectionModel selection,
            ProductSelectionController controller
    ) {
        this.selection = selection;
        this.controller = controller;
        selection.addSelectionListener(this);
        highlight(selection.getSelectedProductId());
    }

    public void userSelectedProduct(long productId) {
        controller.selectProduct(productId);
    }

    @Override
    public void propertyChange(PropertyChangeEvent event) {
        highlight((Long) event.getNewValue());
    }

    private void highlight(Long productId) {
        System.out.println("Highlight product: " + productId);
    }

    @Override
    public void close() {
        selection.removeSelectionListener(this);
    }
}
~~~

The View receives both `SelectionModel` to observe changes and `Controller` to forward user-initiated intents. As a result, the update direction and interaction direction have separate responsibilities: the Controller mutates state, while the listener only reflects published state.

### 5.2. Detail View reflecting the same selection

The detail View also registers with the same `SelectionModel`:

~~~java
import java.beans.PropertyChangeEvent;
import java.beans.PropertyChangeListener;

public final class ProductDetailView
        implements PropertyChangeListener, AutoCloseable {
    private final SelectionModel selection;
    private final ProductQueryService products;

    public ProductDetailView(
            SelectionModel selection,
            ProductQueryService products
    ) {
        this.selection = selection;
        this.products = products;
        selection.addSelectionListener(this);
        showProduct(selection.getSelectedProductId());
    }

    @Override
    public void propertyChange(PropertyChangeEvent event) {
        showProduct((Long) event.getNewValue());
    }

    private void showProduct(Long productId) {
        if (productId == null) {
            System.out.println("Please select a product");
            return;
        }

        ProductDetails product = products.findDetails(productId);
        System.out.println("Details: " + product.name());
    }

    @Override
    public void close() {
        selection.removeSelectionListener(this);
    }
}
~~~

`ProductQueryService` and `ProductDetails` are illustrative data types to be defined in the application. When selection changes, the detail View loads the corresponding data and presents it. In real applications, data loading may be asynchronous; result handling must avoid applying a stale response after the user already selected another product.

### 5.3. Controller changing selection

The Controller receives the ID from an interaction and forwards the request to `SelectionModel`:

~~~java
public final class ProductSelectionController {
    private final SelectionModel selection;

    public ProductSelectionController(SelectionModel selection) {
        this.selection = selection;
    }

    public void selectProduct(long productId) {
        // May check whether the item belongs to the current list scope.
        selection.select(productId);
    }

    public void clearSelection() {
        selection.select(null);
    }
}
~~~

In real systems, detail queries must still authenticate the user and verify access permissions on the product. An ID selected from the UI does not prove the user is authorized to view or update that resource.

## 6. Avoiding Update Loops Between Views

A common bug is a View receiving a notification and firing another state-changing action back, causing Views to trigger each other repeatedly.

Example of a loop:

1. The list View receives selection of product 42.
2. The list View updates its row-selection widget.
3. The widget emits a `selectionChanged` event even though the change came from code.
4. The View calls the Controller to select product 42 again.
5. `SelectionModel` emits notifications again.

To prevent loops:

- Translate only user actions into commands; programmatic UI updates must not be treated as new user actions.
- Compare old and new values, emitting no notifications when state did not change.
- When supported by the framework, use silent widget update APIs or temporarily suppress listeners during render.
- Do not let an Observer both present data and coordinate another business mutation without explicit intent.

~~~mermaid
flowchart TD
    U[User selects item] --> C[Controller]
    C --> S[SelectionModel]
    S --> E[Notify selection]
    E --> V1[List View]
    E --> V2[Detail View]
    V1 --> R[Render widget without emitting new command]
    V2 --> R2[Render data without emitting new command]
~~~

Clearly separate the two directions:

- **Command:** expresses intent to change state requested by a user or system.
- **Notification:** announces that state has changed so Views can update.

A View receiving a notification should update its display. If updating a widget can trigger a framework callback, that callback must recognize it was a render-driven update and skip emitting the corresponding command.

## 7. Synchronizing Multi-Selection

For interfaces allowing multiple products to be selected, `SelectionModel` can manage an immutable set of IDs:

~~~java
import java.beans.PropertyChangeSupport;
import java.util.Set;

public final class MultiSelectionModel {
    private final PropertyChangeSupport changes =
            new PropertyChangeSupport(this);

    private Set<Long> selectedIds = Set.of();

    public Set<Long> getSelectedIds() {
        return selectedIds;
    }

    public void setSelectedIds(Set<Long> ids) {
        Set<Long> next = Set.copyOf(ids);
        Set<Long> previous = selectedIds;

        if (previous.equals(next)) {
            return;
        }

        selectedIds = next;
        changes.firePropertyChange("selectedIds", previous, next);
    }
}
~~~

In the example, the ID set is copied so callers cannot mutate internal state after passing it in. If selection order must be preserved as part of the contract, use an ordered immutable collection and test that behavior explicitly; `Set.copyOf` does not guarantee iteration order.

Views can use the same ID set to highlight rows, update the selected item count, and enable or disable bulk actions. For instance, a bulk delete button should only be enabled when the selection set is non-empty. When the user deselects an item, the Controller creates a new set and sends it to `SelectionModel`.

## 8. When the List or Data Changes

Selection can become invalid when underlying source data changes. For example:

- The selected product is deleted.
- The user changes a filter and the item is no longer in the result set.
- Access permissions are revoked.
- The current page changes due to pagination.
- A multi-selection contains an ID that no longer exists.

`SelectionModel` or a coordinator must recognize these changes and apply the defined policy. Common choices include:

| Situation | Applicable Policy |
|---|---|
| Item deleted | Remove ID from selection; display no-selection state |
| Item hidden by filter | Keep selection and continue showing details, or clear per screen rules |
| User loses permission | Clear selection and stop loading detail data |
| Result page changes | Keep global selection or keep only selections on the current page |
| One item in multi-selection is deleted | Remove invalid ID from set and notify new state |

Do not let a View continue displaying data whose access permission was revoked merely because its ID remains in `SelectionModel`. Upon receiving an access-denied error, the View must clear sensitive content and the corresponding selection state.

## 9. Asynchronous Data Loading and Out-of-Order Responses

When the detail View fetches data over the network, the user may select product 42 and then quickly select product 57. The request for product 42 may finish after the request for product 57. If the View applies responses in completion order, it could display details for 42 even though the current selection is 57.

This can be handled by attaching the selected ID or a sequence number to each load:

1. When starting to load details, capture the current `selectedProductId`.
2. When the response arrives, compare the ID in the response with the current selection.
3. Apply the response only if it still corresponds to the latest selection.
4. Ignore stale responses or abort older requests if the networking tool supports it.

~~~java
import java.util.concurrent.atomic.AtomicLong;

// The following members live inside the detail View.
private final AtomicLong requestSequence = new AtomicLong();

private void loadDetails(Long requestedId) {
    long requestId = requestSequence.incrementAndGet();
    if (requestedId == null) {
        renderEmpty();
        return;
    }

    productApi.fetchDetails(requestedId).thenAccept(details -> {
        uiExecutor.execute(() -> {
            if (requestId == requestSequence.get()
                    && requestedId.equals(selection.getSelectedProductId())) {
                render(details);
            }
        });
    });
}
~~~

The snippet assumes `ProductApi` returns a `CompletionStage` or equivalent future type, along with `uiExecutor` to marshal rendering onto the framework's UI thread. `requestSequence` prevents a stale load response from overwriting a newer load result, even if the user re-selects the same ID.

## 10. Keeping Selection in Web Applications

In web applications, how state is stored depends on the scope over which it needs to be shared.

### 10.1. URLs for shareable selections

If selection is part of the navigation context, represent it in the URL:

~~~http
GET /products?selected=42
~~~

The advantage is that users can reload the page, bookmark it, or share the link and still open the right product. The Controller reads the query parameter, validates format, invokes the service to verify access permission, and builds the corresponding View.

Do not place sensitive data or permissions in the URL. IDs in the URL remain untrusted input and must be verified on the server.

### 10.2. Sessions for user-private state

If a selection must persist across requests without being link-shareable, the application can store it in the session or a user-scoped server store. Limit stored data, lifetime, and session scope. Never use a mutable singleton field to store selections for all users.

### 10.3. SPAs using client-side stores

In an SPA, a shared store can hold `selectedProductId`. Components subscribe to the relevant state slice and re-render when the value changes. If selection must survive refreshes, synchronize the store with the URL or an appropriate persistence mechanism.

### 10.4. Multiple tabs or browsers

In-memory state in one tab does not automatically synchronize to other tabs. To sync across tabs in the same browser, use URLs, `storage` events, or `BroadcastChannel`. To sync across devices or users, use a server-side service and an authenticated, authorized notification channel.

Determine clearly whether tabs actually need to share the same selection or whether each tab should keep its own context. Sharing every selection across tabs can cause actions in one tab to unexpectedly change the working screen in another tab.

## 11. Authorization and Privacy of Selection State

Selection is input data, not proof of authorization. Users can edit URLs, send different IDs in requests, or forge client notifications. Therefore:

- Authenticate the user before loading detail data.
- Check permissions per resource, not just screen-level access.
- Do not send sensitive data to the View merely because an ID was selected.
- When permission is revoked, clear displayed data and related caches.
- For multi-selection, check permissions for each item before executing bulk actions.

If two users work on the same resource, one user's selection usually should not automatically alter the other user's selection. Share selections only when that is an intentional collaborative feature with clear display rules.

## 12. Testing Consistency Across Multiple Views

Tests should focus on shared state and how each View reflects it.

1. **Single selection:** select an ID and confirm the list, detail, and summary Views all reflect that ID.
2. **Deselection:** set selection to `null` and confirm the detail View clears stale data.
3. **No change:** re-selecting the same ID emits no redundant notifications.
4. **Multi-selection:** add, remove, and replace ID sets; confirm every View uses the same set.
5. **Event loops:** updating a widget from a notification does not trigger unintended new commands.
6. **Lifecycle:** closed Views no longer receive notifications.
7. **Invalidated data:** deleting an item or revoking permissions cleans up selection per policy.
8. **Async responses:** responses for old selections do not overwrite details for the new selection.
9. **User scope:** one session's selection does not leak into another session.
10. **Navigation:** when URLs restore selection, reloading or opening links restores the right context.

In Java, `SelectionModel` can be tested independently with a mock listener to verify old/new values and event counts. View tests can use a mock service to verify the detail View loads the right ID. With Spring MVC, `MockMvc` can verify query parameters and responses; client-side store tests must confirm components render together from a single state.

## 13. Common Design Mistakes

| Mistake | Consequence | How to Fix |
|---|---|---|
| Each View stores its own `selectedId` | Views display different items | Use one shared `SelectionModel` or store in the right scope |
| Using selection state instead of business state | Confusing viewing with mutating data | Separate UI state from domain state |
| View updates widget then re-emits command | Notification and callback loops | Distinguish user actions from rendering |
| Not handling `null` selection | Stale details remain visible after deselecting | Define an empty state for every View |
| Ignoring deleted items or revoked permissions | View continues showing stale or sensitive data | Clean up selection and data per policy |
| Stale async response overwrites newer response | Details do not match current selection | Check ID or version before rendering |
| Using a singleton field for all users' selections | Leaks or mixes session state | Partition state by user and context |
| Sharing selection across all tabs without requirement | Action in one tab unexpectedly alters another tab | Define sharing scope explicitly |

## 14. Design Checklist

Before finishing a screen with multiple interactive Views, check:

- Which state is business state, and which state exists solely for interaction?
- Over what scope is selection shared?
- Is there a single authoritative source for each shared state?
- Do Views subscribe and unsubscribe according to their lifecycles?
- Do notifications make Views render without re-emitting commands?
- How are no-selection and invalidated-selection states handled?
- Are stale async responses prevented from overwriting newer selections?
- Are IDs and detail data authorized on the server?
- Are URLs, sessions, or stores chosen based on state restoration needs?
- Do tests verify that all Views reflect the same selection after each action?

Keeping selection consistent across multiple Views is about managing shared interaction state within a well-defined scope. When the Controller coordinates changes through one authoritative source and Views simply reflect received state, a UI can comprise multiple independent regions while presenting one unified context. Separating UI state from business state, managing lifecycles, and guarding async data make that consistency durable.
