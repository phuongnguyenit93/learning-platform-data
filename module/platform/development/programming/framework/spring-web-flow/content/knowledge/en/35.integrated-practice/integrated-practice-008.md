# Flow with Final Commit and Update Conflict Scenarios

A multi-step editing journey often requires that users can edit, review, and go back to revise, yet official data changes only upon final confirmation. If another user or another tab updates the same record in the meantime, the system must detect the conflict rather than silently overwriting it.

This exercise belongs to the **Integrated Practice** chapter of the **SPRING_WEB_FLOW** module. It combines states, events, transitions, form binding, validation, scopes, transactions, and testing in a shipping address update flow.

The examples target **Spring Web Flow 3.0.1, Spring Framework 6, and Jakarta Persistence** as API baselines. The code represents the core of the exercise to plug into an application already configured with MVC/Web Flow, JPA, and validation; it does not supply the full datasource, entity manager factory, templates, and login mechanism on its own.

## 1. Problem Statement and Invariants to Preserve

A user edits a delivery address belonging to their account across three steps:

1. Read the current address and create a draft.
2. Edit, validate, and review.
3. Confirm to save inside a short transaction.

While the user is reviewing, another execution may update the same address.

| Condition | Expected Result |
| --- | --- |
| Editing or going back to preview | Modifies only the DTO in the flow; the address table is unchanged |
| Cancelling before confirmation | None of the draft edits are persisted |
| Confirming while data is valid and version matches | Saves atomically and ends with a success outcome |
| Confirming a stale draft | Reports conflict while preserving the user's entered values |
| User chooses to reload | Reads the latest record and replaces the draft after the user agrees to discard unsaved input |
| Record was deleted or editing is no longer permitted | Does not write; displays an appropriate unavailable outcome |

"Final commit only" here refers to the official address data. If the application also writes audit logs, durable drafts, or analytics at other steps, define separate contracts for those records.

Never hold a database transaction or row lock open while the user reads and fills out forms. Waiting several minutes during a web journey is not an appropriate duration for an active write transaction.

## 2. Choosing a Consistent Persistence Model

Web Flow supports flow-managed persistence while also allowing the service layer to manage persistence. In this exercise, we choose **a DTO in flow scope plus short service transactions** so the commit boundary and recovery branches stay easy to reason about. [Spring Web Flow: Flow Managed Persistence](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/)

```mermaid
flowchart TD
    L[Read entity in read transaction] --> D[Create draft DTO and expectedVersion]
    D --> E[edit: binding and validation]
    E -->|next| R[review]
    R -->|back| E
    R -->|confirm| C[commit: call service via transaction proxy]
    C -->|Success| F[completed]
    C -->|Invalid data| E
    C -->|Version mismatch| X[conflict: preserve draft]
    X -->|reload| L
    X -->|cancel| Z[cancelled]
    E -->|cancel| Z
    R -->|cancel| Z
```

Division of responsibilities:

| Component | Responsibility |
| --- | --- |
| Flow | Navigation, retaining the draft, routing success vs. conflict branches |
| DTO | Editable fields and baseline version kept server-side |
| Action bean | Translates service outcomes into flow events and messages |
| Transactional service | Checks permissions, re-validates, verifies version, and updates |
| JPA/database | Detects true concurrent write races at flush/commit |

Environment assumptions for the example:

- Transaction management is active for JPA and services are proxied beans.
- Neither the entire HTTP request nor the entire flow is wrapped in an outer transaction.
- Flow-managed persistence is not used in this flow; the example's persistence context is bound to service transactions.
- Open EntityManager in View is disabled for this practice setup so reloading after an error uses a fresh persistence context in a fresh transaction.
- A Jakarta Bean Validation provider and `jakarta.validation.Validator` bean are present; MVC/Web Flow is also wired with a matching validator.

These assumptions clarify why a normal return from the service call to the action implies the transaction has committed. If the service merely participated in an uncommitted outer transaction, that conclusion would no longer hold.

## 3. Versioned Entity and Baseline-Version DTO

### 3.1. Entity Using Optimistic Locking

```java
package example.address;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "delivery_address")
public class DeliveryAddress {
    @Id
    private Long id;

    @Version
    private Long version;

    @Column(name = "owner_username", nullable = false)
    private String ownerUsername;

    @Column(nullable = false, length = 100)
    private String recipient;

    @Column(nullable = false, length = 200)
    private String street;

    @Column(nullable = false, length = 100)
    private String city;

    protected DeliveryAddress() {
    }

    public Long getId() { return id; }
    public Long getVersion() { return version; }
    public String getOwnerUsername() { return ownerUsername; }
    public String getRecipient() { return recipient; }
    public String getStreet() { return street; }
    public String getCity() { return city; }

    public void changeTo(String recipient, String street, String city) {
        this.recipient = recipient;
        this.street = street;
        this.city = city;
    }
}
```

`@Version` designates the attribute used by the persistence provider for optimistic concurrency control. Never add a setter to take a version from the request and assign it onto the entity. [Jakarta Persistence: Version](https://jakarta.ee/specifications/webprofile/10/apidocs/jakarta/persistence/Version.html)

The entity code focuses on updates; initial rows can be seeded by test fixtures or a separate address-creation feature.

### 3.2. Detached DTO, Not a Managed Entity

```java
package example.address;

import java.io.Serializable;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public class AddressDraft implements Serializable {
    private static final long serialVersionUID = 1L;

    private final Long addressId;
    private final Long expectedVersion;

    @NotBlank(message = "Please enter a recipient")
    @Size(max = 100, message = "Recipient must be at most 100 characters")
    private String recipient;

    @NotBlank(message = "Please enter street and house number")
    @Size(max = 200, message = "Street must be at most 200 characters")
    private String street;

    @NotBlank(message = "Please enter a city")
    @Size(max = 100, message = "City must be at most 100 characters")
    private String city;

    public AddressDraft(Long addressId, Long expectedVersion,
            String recipient, String street, String city) {
        this.addressId = addressId;
        this.expectedVersion = expectedVersion;
        this.recipient = recipient;
        this.street = street;
        this.city = city;
    }

    public Long getAddressId() { return addressId; }
    public Long getExpectedVersion() { return expectedVersion; }
    public String getRecipient() { return recipient; }
    public void setRecipient(String value) { recipient = value; }
    public String getStreet() { return street; }
    public void setStreet(String value) { street = value; }
    public String getCity() { return city; }
    public void setCity(String value) { city = value; }
}
```

`addressId` and `expectedVersion` are initialized from server data with no setters for the binder. Only the three content fields are editable. Because the service constructs the DTO directly, it does not need a no-arg constructor like models auto-instantiated via `<var>`.

Placing the DTO in `flowScope.draft` keeps data intact across steps of the same flow. Never store a managed entity or `EntityManager` in a field of a singleton action bean. If you extend the flow with subflows, agree that subflows return data to the draft without committing the official record themselves.

## 4. Why Are Both expectedVersion and @Version Needed?

Suppose two executions both read the address at version 7:

| Time | Execution A | Execution B | Database |
| --- | --- | --- | --- |
| T0 | Reads version 7 | Reads version 7 | version 7 |
| T1 | Edits city | Edits street | Unchanged |
| T2 | Confirms successfully | Still reviewing | version 8, A's content |
| T3 | Finished | Confirms with `expectedVersion` 7 | Must keep A's content and report conflict to B |

If B's service loads the latest entity at version 8 and copies the entire old DTO onto it, the newly loaded entity's `@Version` does not automatically know that user B started editing from version 7. B would overwrite A's changes unless the draft's baseline version is checked.

Therefore, two layers of checks are needed:

1. **Comparing `expectedVersion`:** detects a stale draft before the service begins mutating the entity.
2. **JPA's write-time check:** detects another execution committing after the service read the entity but before flush/commit.

The SQL below illustrates the semantics, not a query you write manually for the entity:

```sql
UPDATE delivery_address
SET recipient = ?, street = ?, city = ?, version = 8
WHERE id = ? AND version = 7;
```

If no row matches the old version, the provider detects an optimistic locking failure. Do not merely check `expectedVersion` with an `if` statement and omit `@Version`, because a race window still exists between reading and writing.

## 5. Service: Short Commit, Authorization Check, and Flush

First, define the exception when the address is unavailable to the caller:

```java
package example.address;

public class AddressUnavailableException extends RuntimeException {
    public AddressUnavailableException() {
        super("Unable to access address for update");
    }
}
```

The service loads the DTO at flow start and writes only at the commit step:

```java
package example.address;

import java.util.Objects;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import jakarta.validation.ConstraintViolationException;
import jakarta.validation.Validator;
import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class AddressService {
    @PersistenceContext
    private EntityManager entityManager;

    private final Validator validator;

    public AddressService(Validator validator) {
        this.validator = validator;
    }

    @Transactional(readOnly = true)
    public AddressDraft loadDraft(String username, Long addressId) {
        DeliveryAddress address = findOwned(username, addressId);
        return new AddressDraft(address.getId(), address.getVersion(),
                address.getRecipient(), address.getStreet(), address.getCity());
    }

    @Transactional
    public Long commitDraft(String username, AddressDraft draft) {
        DeliveryAddress address = findOwned(username, draft.getAddressId());

        var violations = validator.validate(draft);
        if (!violations.isEmpty()) {
            throw new ConstraintViolationException(violations);
        }

        if (!Objects.equals(address.getVersion(), draft.getExpectedVersion())) {
            throw new OptimisticLockingFailureException(
                    "Draft was created from a version that is no longer current");
        }

        address.changeTo(draft.getRecipient(), draft.getStreet(), draft.getCity());
        entityManager.flush();
        return address.getVersion();
    }

    private DeliveryAddress findOwned(String username, Long addressId) {
        DeliveryAddress address = entityManager.find(DeliveryAddress.class, addressId);
        if (address == null || !Objects.equals(username, address.getOwnerUsername())) {
            throw new AddressUnavailableException();
        }
        return address;
    }
}
```

Points to understand:

- Access permissions are re-checked at commit time, not only at flow start.
- The DTO is re-validated inside the service; never assume every call went through the form validator.
- The entity is loaded in the active transaction and only permitted fields are copied over.
- The baseline version is checked before copying; `@Version` still guards the race window after that comparison.
- `flush()` pushes changes to the persistence provider/database so failures surface earlier, yet **flush is not commit**.

There is no need to call `persist()` on an entity already loaded and managed in the transaction. Never call `merge()` on a request-constructed DTO or entity assuming that replaces authorization and field whitelisting.

`OptimisticLockingFailureException` is Spring's exception representing optimistic locking failures; the example reuses it for the explicit baseline-version mismatch check as well. [Spring API](https://docs.spring.io/spring-framework/docs/6.0.23/javadoc-api/org/springframework/dao/OptimisticLockingFailureException.html)

### Catching Errors Outside the Transaction Proxy

An optimistic locking exception can occur during persistence operations, flush, or commit and force the transaction to roll back. [Jakarta Persistence: OptimisticLockException](https://jakarta.ee/specifications/webprofile/10/apidocs/jakarta/persistence/OptimisticLockException.html)

Accordingly, the action calls `AddressService` through the Spring proxy and catches exceptions outside it. When the proxy returns normally—under Section 2's assumption of no outer transaction—the write transaction has committed. Only then does the action return the success event.

Never put a `try/catch` inside the same transaction and try to keep writing as if nothing failed. A transaction already marked rollback-only may fail at commit with `UnexpectedRollbackException`; returning a `"success"` string from the method body does not make the transaction valid again. [Spring: Transaction propagation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html)

The service and action must be separate beans. Self-invoking a `@Transactional` method via `this` inside the same bean does not pass through the transaction proxy by default. [Spring: Using @Transactional](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html)

## 6. Action Translating Transaction Outcomes into Flow Events

```java
package example.address;

import java.security.Principal;
import jakarta.persistence.OptimisticLockException;
import jakarta.validation.ConstraintViolationException;
import org.springframework.binding.message.MessageBuilder;
import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.stereotype.Component;
import org.springframework.webflow.execution.RequestContext;

@Component("addressFlowActions")
public class AddressFlowActions {
    private final AddressService addressService;

    public AddressFlowActions(AddressService addressService) {
        this.addressService = addressService;
    }

    public AddressDraft loadDraft(RequestContext context) {
        Long addressId = (Long) context.getFlowScope().getRequired("addressId");
        return addressService.loadDraft(username(context), addressId);
    }

    public String commit(RequestContext context) {
        AddressDraft draft = (AddressDraft) context.getFlowScope().getRequired("draft");
        context.getFlowScope().remove("committedVersion");
        try {
            Long committedVersion = addressService.commitDraft(username(context), draft);
            context.getFlowScope().put("committedVersion", committedVersion);
            return "success";
        } catch (OptimisticLockingFailureException | OptimisticLockException ex) {
            context.getMessageContext().addMessage(new MessageBuilder().error()
                    .defaultText("The address has changed. Your draft was not saved.")
                    .build());
            return "conflict";
        } catch (ConstraintViolationException ex) {
            ex.getConstraintViolations().forEach(violation ->
                    context.getMessageContext().addMessage(new MessageBuilder().error()
                            .source(violation.getPropertyPath().toString())
                            .defaultText(violation.getMessage()).build()));
            return "invalid";
        }
    }

    private String username(RequestContext context) {
        Principal principal = context.getExternalContext().getCurrentUser();
        if (principal == null) {
            throw new AddressUnavailableException();
        }
        return principal.getName();
    }
}
```

The action must not be annotated with `@Transactional` in this design. Users must authenticate via application security; the owner's username comes from the server-side principal, never from a `username` form field.

The catch blocks handle both common optimistic locking forms: Spring-translated exceptions and raw JPA exceptions. Verify the exact exception hierarchy produced by your project's transaction manager and JPA provider, especially with wrappers or distributed transactions. Never treat every `RuntimeException` as a data conflict.

Connection drops, timeouts, or commits with unknown outcomes require separate recovery handling. They do not prove the database did not commit, so confirmation must not be retried automatically.

`committedVersion` is stored only after the service proxy returns. The stale draft keeps its original `expectedVersion`; never mutate it to the newer version inside the error branch to bypass checks.

## 7. Complete Flow Definition for Success and Conflict Branches

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
        https://www.springframework.org/schema/webflow/spring-webflow.xsd"
      start-state="load">

    <input name="addressId" type="long" value="flowScope.addressId" required="true"/>

    <action-state id="load">
        <evaluate expression="addressFlowActions.loadDraft(flowRequestContext)"
                  result="flowScope.draft"/>
        <transition on="success" to="edit"/>
        <transition on-exception="example.address.AddressUnavailableException"
                    to="unavailable"/>
    </action-state>

    <view-state id="edit" view="edit" model="draft">
        <binder>
            <binding property="recipient" required="true"/>
            <binding property="street" required="true"/>
            <binding property="city" required="true"/>
        </binder>
        <transition on="next" to="review"/>
        <transition on="cancel" to="cancelled" bind="false"/>
    </view-state>

    <view-state id="review" view="review" model="draft">
        <transition on="back" to="edit" bind="false"/>
        <transition on="confirm" to="commit" bind="false"/>
        <transition on="cancel" to="cancelled" bind="false"/>
    </view-state>

    <action-state id="commit">
        <evaluate expression="addressFlowActions.commit(flowRequestContext)"/>
        <transition on="success" to="completed"/>
        <transition on="conflict" to="conflict"/>
        <transition on="invalid" to="edit"/>
        <transition on-exception="example.address.AddressUnavailableException"
                    to="unavailable"/>
    </action-state>

    <view-state id="conflict" view="conflict">
        <transition on="reload" to="reloadLatest" bind="false"/>
        <transition on="cancel" to="cancelled" bind="false"/>
    </view-state>

    <action-state id="reloadLatest">
        <evaluate expression="addressFlowActions.loadDraft(flowRequestContext)"
                  result="flowScope.draft"/>
        <transition on="success" to="edit"/>
        <transition on-exception="example.address.AddressUnavailableException"
                    to="unavailable"/>
    </action-state>

    <end-state id="completed" view="done">
        <output name="addressId" value="flowScope.draft.addressId"/>
        <output name="version" value="flowScope.committedVersion"/>
    </end-state>
    <end-state id="cancelled" view="cancelled"/>
    <end-state id="unavailable" view="unavailable"/>
</flow>
```

View names resolve according to the application's `ViewFactoryCreator`/resolver setup. With relative JSP resolution, you can place `edit.jsp`, `review.jsp`, `conflict.jsp`, `done.jsp`, `cancelled.jsp`, and `unavailable.jsp` alongside the flow file.

The strings `success`, `conflict`, and `invalid` returned by the action map to events selecting transitions. `loadDraft` returns a DTO object assigned to `flowScope.draft`; under Web Flow's default action outcome mapping, normal completion fires `success`. [Web Flow: Action outcome event mappings](https://docs.spring.io/spring-webflow/docs/current/reference/)

Key details:

- No write calls occur in `edit`, `review`, `on-render`, or page `on-exit`.
- `confirm` does not re-accept content fields from the review page; the service uses the DTO already held in flow scope and re-validates it.
- The binder exposes only the three editable fields—never ID, owner, or baseline version.
- Clicking Back or Cancel is never blocked by an incomplete form due to binding on those transitions.
- A conflict routes to a dedicated `view-state` while the execution stays active instead of ending on a success state.
- Reloading reads from the service in a fresh transaction after the failed transaction; never keep using a failed write persistence context.

### Do Not Confuse with Flow-Managed Persistence End-State Commits

If you choose the alternative flow-managed persistence model, Web Flow can create a flow-scoped persistence context, coordinate with `JpaFlowExecutionListener`, and commit when reaching a marked end-state:

```xml
<!-- Alternative architectural variant; do not mix into the DTO flow above. -->
<persistence-context/>

<!-- Intermediate states editing managed entities are defined in between. -->
<end-state id="saved" commit="true"/>
<end-state id="cancelled"/>
```

For that variant to work, you must register the listener with an entity manager factory and transaction manager; adding `commit="true"` to an end-state alone does not turn an arbitrary service into an end-of-flow transaction. The schema notes this flag applies to flows acting as a persistence context. [Web Flow 3.0.1 Schema](https://raw.githubusercontent.com/spring-projects/spring-webflow/v3.0.1/spring-webflow/src/main/resources/org/springframework/webflow/engine/model/builder/xml/spring-webflow.xsd)

`JpaFlowExecutionListener` manages attaching/detaching the context and deciding when to commit at flow end. Avoid invoking read-write services that flush prematurely in intermediate steps when changes should remain unpublished. When a subflow reuses the parent's persistence context, final commit semantics also depend on the parent lifecycle. [JpaFlowExecutionListener Source](https://raw.githubusercontent.com/spring-projects/spring-webflow/v3.0.1/spring-webflow/src/main/java/org/springframework/webflow/persistence/JpaFlowExecutionListener.java)

The flow-managed variant still needs optimistic locking and a rollback recovery strategy. Never assume a failed persistence context can keep performing writes simply by returning to a view-state. The primary exercise uses DTOs to avoid mixing two persistence-context ownership models.

## 8. Confirmation and Conflict Recovery UI

### Review Page Only Emits a Decision

The body of `review.jsp` can use Spring form tags, display escaped values, and submit events:

```jsp
<%@ page contentType="text/html; charset=UTF-8" %>
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>
<%@ taglib prefix="spring" uri="http://www.springframework.org/tags" %>

<h1>Review Address</h1>
<p>Recipient:
    <spring:message text="${draft.recipient}" htmlEscape="true"/>
</p>
<p>Street:
    <spring:message text="${draft.street}" htmlEscape="true"/>
</p>
<p>City:
    <spring:message text="${draft.city}" htmlEscape="true"/>
</p>

<form:form modelAttribute="draft" method="post" action="${flowExecutionUrl}">
    <button type="submit" name="_eventId" value="back">Back</button>
    <button type="submit" name="_eventId" value="confirm">Confirm Save</button>
    <button type="submit" name="_eventId" value="cancel">Cancel</button>
</form:form>
```

The page submits no hidden inputs for `expectedVersion` or `ownerUsername`. Trusted metadata remains server-side. Disabling binding on the confirm transition also prevents a crafted confirm request from mutating DTO fields via the form.

The edit page uses `modelAttribute="draft"` with `path="recipient"`, `path="street"`, and `path="city"`, rendering field errors accordingly. With security/CSRF enabled, keep form token integration per application configuration; never disable protections just to make tests pass easily.

### Conflict Page Must Clearly State What Was Not Saved

The UI should display a heading and message such as:

> This address was updated elsewhere. The changes you entered have not been saved. You may keep this page open for reference, or reload the latest address and re-enter your edits.

Re-render the `draft` values with HTML escaping so users do not lose sight of what they tried to change. Two minimal actions:

```jsp
<form:form modelAttribute="draft" method="post" action="${flowExecutionUrl}">
    <p>Reloading will discard your unsaved draft and open the current address.</p>
    <button type="submit" name="_eventId" value="reload">
        Discard Draft and Reload
    </button>
    <button type="submit" name="_eventId" value="cancel">Cancel Update</button>
</form:form>
```

This fragment uses the same taglib declarations as the review page. The complete template must render the draft contents and application-supplied messages.

Never reload automatically upon entering the conflict state and overwrite the draft. In the Section 7 flow, only an explicit `reload` event after the user's decision reads and replaces the draft.

### If You Want Side-by-Side Comparison and Merging

You can retain three data snapshots:

| Data | Meaning |
| --- | --- |
| Base | Snapshot read before editing began |
| Mine | Draft edited by the user |
| Current | Latest record loaded after detecting a conflict |

Three-way merging helps distinguish a field changed only by the user from a field modified by both sides. For instance, if A changed the city and B changed the street, you might propose merging both changes after validating business rules.

Never blindly copy all of Mine onto Current and call the conflict resolved. Fields can depend on each other; a street and city taken from two different edits do not necessarily form a valid address when combined automatically.

If you build a merged DTO, its baseline version must match the Current version reviewed by the user. When the user re-confirms, the service still re-checks the version and validation rules because Current could have changed again.

## 9. Testing from Uncommitted Data to Real Conflicts

Verify three independent layers:

1. **Flow:** valid events lead to the right states, retain the draft, and never falsely report success.
2. **Service/database:** transactions and optimistic locking protect real data.
3. **Browser:** forms emit events, values remain visible, and users can recover cleanly.

Never rely on a mocked action returning `"conflict"` as proof that JPA detects concurrent updates. That only verifies navigation branching.

### 9.1. Data Fixture and Stale Draft Test

In a dedicated test database, seed a row:

```sql
INSERT INTO delivery_address
    (id, version, owner_username, recipient, street, city)
VALUES
    (501, 7, 'learner', 'Initial Recipient', '1 Old Street', 'Hanoi');
```

The example test method below belongs in an integration test class configured with JPA/Spring and an injected `AddressService addressService` bean. Uses static JUnit Jupiter assertions. Do not wrap the test in an outer transaction that forces both service calls into one shared transaction; if your test suite defaults to transactional tests, disable the outer transaction for this scenario.

```java
@Test
void staleDraftMustNotOverwriteCommittedAddress() {
    AddressDraft draftA = addressService.loadDraft("learner", 501L);
    AddressDraft draftB = addressService.loadDraft("learner", 501L);
    assertEquals(draftA.getExpectedVersion(), draftB.getExpectedVersion());

    draftA.setCity("Da Nang");
    Long versionAfterA = addressService.commitDraft("learner", draftA);

    draftB.setStreet("99 New Street");
    assertThrows(OptimisticLockingFailureException.class,
            () -> addressService.commitDraft("learner", draftB));

    AddressDraft current = addressService.loadDraft("learner", 501L);
    assertEquals("Da Nang", current.getCity());
    assertEquals("1 Old Street", current.getStreet());
    assertEquals(versionAfterA, current.getExpectedVersion());
    assertNotEquals(draftB.getExpectedVersion(), current.getExpectedVersion());
}
```

This test uses two independent drafts at the same version and separate service transactions. It verifies the "draft already stale before write begins" condition without needing two concurrent threads.

### 9.2. Testing the Race Window Between Read and Flush

The previous test does not prove `@Version` protects the race window after the `if` check. Add a test with two transactions and two separate persistence contexts:

1. Both read the same version of the record.
2. Use a barrier/latch in test infrastructure to confirm both have finished reading.
3. Allow one transaction to update and commit.
4. Have the second transaction attempt to write the entity read at the prior version.
5. Assert the committed data is not overwritten and the optimistic locking failure is raised per the active provider/transaction manager.

Put timeouts on barriers and test against a database/isolation level matching deployment. Never insert a random `sleep` hoping two requests collide. For full-service race tests, use test-only coordination hooks at the persistence boundary; never expose test synchronization points as production endpoints.

If bulk updates, native SQL, or another application also write to the address table, ensure those paths participate in the same version protocol. `@Version` on an entity does not automatically force external SQL statements to obey this contract.

### 9.3. Testing the Flow with Mocked Actions/Services

Key assertions:

| Scenario | State/Outcome | Data Assertion |
| --- | --- | --- |
| `load` succeeds | `edit` | Draft contains loaded `id` and `expectedVersion` |
| Invalid input then `next` | `edit` | Errors recorded; commit service not called |
| `next` then `back` | `edit` | Draft retains entered values; database unchanged |
| `confirm` succeeds | `completed` | Outputs version returned by completed service call |
| `confirm` hits optimistic conflict | `conflict` | Draft preserves user edits; execution remains active |
| `confirm` fails service validation | `edit` | Field errors present; no success reported |
| `conflict` then `cancel` | `cancelled` | Does not retry saving draft |
| `conflict` then `reload` | `edit` | New draft holds new version; replaced only after `reload` event |
| Record deleted or unauthorized | `unavailable` | No save occurs and unauthorized data is not exposed |

Specifically verify that the `conflict` view-state never auto-retries `commit`. When using a mock view factory, do not treat that test as proof of MVC binding/validation; test the form layer properly.

### 9.4. Two-Tab Browser Scenario

Use two tabs to open **two separate executions** editing the same `addressId`:

1. Tabs A and B both open address 501, then edit different fields.
2. Advance both to `review`.
3. A confirms and reads back the saved record.
4. B confirms and must see the conflict screen along with B's draft.
5. Query the address independently to verify B did not overwrite A.
6. B chooses reload, edits from the latest record, reviews, and confirms again.

Two tabs sharing a copied execution URL share one journey rather than two independent drafts. Web Flow's execution lock may serialize requests on the same execution, but it never replaces optimistic locking across two distinct executions or two users.

## 10. Design Mistakes That Break "Final Commit" Semantics

| Practice | Why It Is Problematic |
| --- | --- |
| Calling write service on every `next` step | Subsequent cancellation can no longer discard all address edits |
| Storing a managed entity directly in the model without clear context boundaries | Dirty checking/flush can persist changes outside the intended save point |
| Relying only on `@Version` after loading latest record and copying an old DTO | Fails to compare the version the user originally started editing |
| Comparing version with `if` without write-time protection | Leaves a race window between read and update |
| Reading `expectedVersion` from a hidden field and trusting it | Client can tamper with update-control metadata |
| Catching optimistic exception and continuing to write in the broken transaction | Transaction/context may no longer be usable for writes |
| Auto-incrementing `expectedVersion` after conflict and retrying | Turns conflict detection into an unreviewed overwrite |
| Catching all exceptions and returning `success` | UI reports saved even when the transaction failed or outcome is unknown |
| Retrying `confirm` after timeout without reconciliation | Can trigger duplicate side effects |
| Cancelling a subflow after the subflow already committed | Parent cannot assume cancel undoes already-committed writes |

This exercise updates a single versioned row, so the protection boundary is clear. If you update multiple entities or enforce cross-row invariants (like remaining total seats), add constraints and transaction/locking strategies covering the whole invariant. `@Version` on one entity alone does not prevent every form of write skew across independent rows.

## 11. Distinguishing Optimistic Conflicts from Duplicate Confirmations

Optimistic locking answers "which version am I editing from?". Idempotency answers "has this business request already been executed?". The two problems are related, yet neither replaces the other.

In this example, resubmitting a draft with an old `expectedVersion` after a successful save typically yields a conflict. That outcome does not necessarily tell the user whether their previous confirmation succeeded.

If you need explicit support for duplicate submissions, design a business request ID paired with a durably stored result:

- The request ID must be bound to an authorized principal and the exact operation payload.
- The database needs constraints/concurrency handling so one ID never produces multiple outcomes.
- Writing the domain change and its receipt/result must share appropriate atomicity.
- Valid retries read back the stored outcome; never treat arbitrary payloads reusing an ID as the same request.

That extension is beyond the core code shown here. Never use a `boolean submitted` in flow scope or disabling a browser button as the sole mechanism against duplicate writes.

Likewise, sending emails, charging payments, or calling external services do not automatically join a local database transaction. If notifications must be emitted after saving, design an outbox and edge deduplication; cancelling a flow cannot unsend an email or undo a transaction in an external system.

## 12. Practice Completion Criteria

The exercise is complete when you can demonstrate and prove:

1. Moving from `edit` to `review` and `back` multiple times leaves official address data unchanged.
2. Cancelling from `edit` or `review` saves none of the edited content.
3. One valid `confirm` produces a readable result and reports success only after the service transaction commits.
4. Two drafts starting at the same version cannot silently overwrite each other.
5. The `conflict` branch preserves the user's input and neither alters the version nor auto-retries.
6. The user can explicitly discard the draft and reload, or cancel cleanly.
7. Permissions and validation are still enforced at commit time even though the flow already rendered review.
8. Tests cleanly separate navigation logic, real persistence, and browser interactions.

You can extend this exercise with a subflow to edit part of the address or a Base/Mine/Current diff screen. Regardless of extension, maintain one clear write-decision point, one consistent version protocol, and a meaningful recovery branch when underlying data changes.
