# Checking access permissions for data referenced by input

In the **Data Binding** chapter, this lesson explains how to protect data referenced by a user via flow inputs, URL parameters, or form fields in Spring Web Flow. A multi-step journey may hold a dossier ID, order ID, or document ID in `flowScope`, bind data into a form object, and pass through multiple states and subflows. However, the fact that an identifier was bound cleanly does not mean the sender is allowed to read or modify that record.

The goal of the **SPRING_WEB_FLOW** module is to model journeys using states, events, transitions, and subflows while managing form binding, validation, scopes, and sessions. Access permissions must be enforced throughout these steps, especially wherever data is loaded or modified.

## 1. Input is raw data, not proof of permission

Suppose the URL opening an edit screen looks like `/document/edit?documentId=42`. The flow receives `documentId`, loads the document into `flowScope`, and renders the form. A user could change `42` to `43`, tamper with a hidden field, send a forged request directly, or resume an older flow. If the application checks only that the ID has a valid format and the record exists, the user can access documents belonging to someone else.

This vulnerability is commonly called **Insecure Direct Object Reference (IDOR)** or missing object-level authorization. An identifier merely tells the application which resource to look up. It does not prove that the logged-in user owns it or is permitted to perform the action.

Distinguish three concerns:

- **Authentication:** identifying who the current user is.
- **Authorization:** deciding whether that user may perform a specific action on a specific resource.
- **Data binding:** transferring data from a request into a model or flow input according to binding rules.

Successful binding and valid data validation do not replace authorization. A `documentId` can be a valid number and a form can pass `@NotBlank`, yet the sender still may lack permission to view or edit that document.

## 2. Identifying the trust boundary of each input type

Within a flow, data can originate from several places:

| Input source | Example | How to treat it |
|---|---|---|
| Flow input at launch | `documentId`, `orderId`, `accountId` | Treat as a client-supplied identifier; check permissions before loading data. |
| Bound form field | `title`, `description`, `quantity` | Bind only user-editable properties; enforce business rules on the server. |
| Hidden field or query parameter | `ownerId`, `tenantId`, `status` | Never trust these values to determine permissions, ownership, or state. |
| Input passed to a subflow | `documentId`, `caseId` | The subflow must still enforce permissions for the current user. |
| Value stored in flow scope | `flowScope.documentId` | Usable across states, yet still originated from input; does not become trusted on its own. |

Once data is stored in `flowScope`, it outlives the initial request. That allows the flow to span multiple steps, but it does not make the data any more trustworthy. Users can open multiple flows, resume a flow later, or replay an old request. Every sensitive operation still requires permission checks at execution time.

## 3. Declaring flow inputs and checking permissions before rendering

A flow can declare inputs to receive a resource ID at launch. The example below receives `documentId`, then calls a service to load the edit form. `currentActor.userId` represents the user ID obtained from the server-side authentication context; it never comes from the request or form.

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <input name="documentId" type="java.lang.Long" required="true"/>

    <on-start>
        <evaluate expression="documentAccessService.loadForEdit(flowScope.documentId, currentActor.userId)"
                  result="flowScope.documentForm"/>
    </on-start>

    <view-state id="editDocument"
                view="document/edit"
                model="documentForm">
        <binder>
            <binding property="title" required="true"/>
            <binding property="description"/>
        </binder>
        <transition on="save" to="saved">
            <evaluate expression="documentAccessService.update(flowScope.documentId, currentActor.userId, flowScope.documentForm)"/>
        </transition>
    </view-state>

    <end-state id="saved" view="document/saved"/>
</flow>
```

`documentId` is a flow input used to look up the document. The `loadForEdit` service must verify that the current user has read and edit access before returning the form. If unauthorized, the service denies access and the flow never displays the data. `documentForm` contains only editable fields.

The example uses `on-start` to check immediately when the flow launches. If your application loads data in an `action-state` or another transition, place the check wherever data is loaded. What matters is never rendering sensitive information before read permission is confirmed.

Never use a `userId`, `ownerId`, or `tenantId` sent from the browser as the identity of the logged-in user. Obtain the actor from `SecurityContext` or a dedicated bean providing the authenticated principal. Bean expressions in XML must point to real beans in the application context.

## 4. Restricting form binding with an allowlist

A `view-state` can use `<binder>` to specify which properties may receive form data. This reduces mass assignment risk, where a user injects extra fields into a request to alter properties not shown in the UI.

Example document editing form allowing only `title` and `description` to bind:

```xml
<view-state id="editDocument"
            view="document/edit"
            model="documentForm">
    <binder>
        <binding property="title" required="true"/>
        <binding property="description"/>
    </binder>
</view-state>
```

Never include properties like these in the binder if the user is not authorized to change them:

- `ownerId`, `createdBy`, or `tenantId` — identify ownership and data scope.
- `role`, `permission`, or `approvedBy` — identify privileges and approvers.
- `status`, `paymentState`, or `verified` — represent server-controlled workflow states.
- `price`, `discount`, or `totalAmount` — values that must be calculated and verified server-side.

The binder is a guard at the form-mapping layer. It does not prove the user has access to the record, does not replace service-layer authorization, and does not replace business validation. If the model contains nested properties or collections, audit both allowed property paths and elements that can be added, removed, or replaced.

## 5. Checking permissions in the service against the authenticated user

The service should accept the resource identifier and the authenticated actor, then query the resource within the authorized scope. A solid pattern combines the resource ID with the owner or tenant condition right in the query.

```java
import org.springframework.security.access.AccessDeniedException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service("documentAccessService")
public class DocumentAccessService {

    private final DocumentRepository documentRepository;
    private final DocumentMapper documentMapper;

    public DocumentAccessService(
            DocumentRepository documentRepository,
            DocumentMapper documentMapper) {
        this.documentRepository = documentRepository;
        this.documentMapper = documentMapper;
    }

    @Transactional(readOnly = true)
    public DocumentForm loadForEdit(Long documentId, String actorId) {
        Document document = documentRepository
                .findByIdAndOwnerId(documentId, actorId)
                .orElseThrow(() -> new AccessDeniedException("Access denied"));

        return documentMapper.toForm(document);
    }

    @Transactional
    public void update(Long documentId, String actorId, DocumentForm form) {
        Document document = documentRepository
                .findByIdAndOwnerId(documentId, actorId)
                .orElseThrow(() -> new AccessDeniedException("Access denied"));

        document.rename(form.getTitle());
        document.updateDescription(form.getDescription());
    }
}
```

`findByIdAndOwnerId` is an illustrative repository query: it returns a document only if its ID matches and it belongs to the current actor. If the system supports editor roles, tenant admins, or document sharing, replace the owner filter with a fuller access policy. Never load a record by ID alone and assume the user is authorized just because the record exists.

Re-check permissions in `update` even though `loadForEdit` already checked. Permissions can change between requests; a flow can be resumed after access was revoked; or a user can send a save request directly. Every sensitive operation must protect itself at the service/domain boundary.

## 6. Using a form object instead of binding entities directly

Avoid binding requests directly to JPA entities or behavior-rich domain objects. Entities typically contain many fields that forms must never modify. A small form object clarifies accepted inputs and narrows the binding surface.

Example:

```java
public class DocumentForm {
    private String title;
    private String description;

    public String getTitle() { return title; }
    public void setTitle(String title) { this.title = title; }

    public String getDescription() { return description; }
    public void setDescription(String description) {
        this.description = description;
    }
}
```

The form object has no `ownerId`, `tenantId`, `status`, or approval flags. On submission, the service copies only permitted attributes onto the domain object after verifying permissions. For sensitive data, never use an automatic mapper that copies every property between form and entity without an allowlist.

## 7. Authorization and validation answer two different questions

Validation checks whether data satisfies format and business rules. Authorization checks whether the actor is permitted to perform the action on the resource.

| Check | Example | Where to handle |
|---|---|---|
| Format | Is `documentId` a valid number? | Flow input conversion or validation. |
| Requiredness | `title` cannot be blank. | Binder and Bean Validation / validator. |
| Length | `description` does not exceed the limit. | Server-side validator. |
| Read access | Can the actor view this document? | Service/policy before returning data. |
| Edit access | Can the actor edit the document in its current state? | Service/domain when handling the command. |
| State transition permission | May the actor approve or close the dossier? | Domain service/policy at the corresponding transition. |

Never return resource details to an unauthorized user. Depending on application policy, return 403 or 404 to avoid disclosing whether the record exists; apply this consistently across APIs and UIs.

## 8. Protecting data passed into subflows

A parent flow can pass a resource ID to a subflow via input mapping:

```xml
<subflow-state id="editDocumentStep" subflow="document-edit">
    <input name="documentId" value="flowScope.documentId"/>
    <transition on="documentSaved" to="review"/>
</subflow-state>
```

The subflow receives an identifier to do its work. The fact that the parent flow checked permissions earlier does not mean the subflow can skip checking. A subflow may be called from another flow or reused in a different context; therefore, wherever a document is loaded or mutated, it must still verify the actor and access policy.

Pass only the inputs the subflow needs. Never pass `ownerId` or privileges from a parent form as trusted proof. If the subflow needs the current actor, retrieve it from the same server-side authentication source. Even if data is shared via `conversationScope`, still treat it as flow-lifecycle data rather than an authorization ticket.

## 9. Checking permissions at every point that reads or modifies data

A flow can touch resources at multiple points. Audit the entire path, not just the first screen:

- When launching the flow: verify permissions before loading data into scope or rendering a view.
- When moving to another state: verify permissions for that action, especially when permission depends on resource state.
- When calling a subflow: verify inputs and actor inside the subflow's service.
- When saving a form: re-verify permissions and invariants inside the transaction.
- When resuming a flow after a delay: never rely on stale authorization outcomes if permissions or resource state could have changed.
- When handling duplicate events or direct requests: command services must independently verify actor permissions and valid state.

Protecting flow URLs with Spring Security is an important layer to authenticate and restrict which user groups can launch a flow. However, URL authorization usually only guards an endpoint or feature group. It does not replace object-level authorization for each submitted `documentId`, `orderId`, or `accountId`.

## 10. Handling access denial safely

When a service determines the actor lacks permission, deny the operation and guide the application to a safe response. Never continue the flow with an empty object or default data, as later states might accidentally display or write bad data.

You can use `AccessDeniedException` or a matching domain exception to integrate with Spring Security. At the web layer, configure an `AccessDeniedHandler` or exception handling suited to how your application navigates. Only map errors to a generic view when policy calls for it; never catch all exceptions and treat them as validation errors.

User-facing messages should be concise, such as "You do not have permission to perform this action" or "Resource unavailable." Internal logs may record actor ID, resource ID, action, and correlation ID per security policy, but never log tokens, passwords, or full form payloads. Avoid logging sensitive details the user is not authorized to see.

## 11. Testing access permissions for input-referenced data

Tests must verify both happy paths and intentional input tampering:

| Scenario | Expected result |
|---|---|
| Document owner opens flow | Flow loads form and renders the right document. |
| Another user changes `documentId` to a private document | Service denies; data is never rendered. |
| User injects extra `ownerId` in request | Value is not bound or does not affect permission checks. |
| Request injects `status=APPROVED` | Status stays unchanged because the field is off the allowlist and command ignores request tampering. |
| User has read access but not edit access | Screen may be read-only; save event is rejected by the service. |
| Permission revoked after flow opened | Next save request re-checks and denies. |
| Subflow receives document ID not owned by actor | Subflow/service denies just like the main flow. |
| Flow execution resumed across session or delay | Every sensitive command still verifies current permissions. |
| Save event sent directly, bypassing UI | Service still verifies actor, resource, and state. |

You can combine testing layers:

1. Unit tests for policies/services covering owner actor, other actor, admin role, and missing resource.
2. Flow execution tests verifying inputs map to the right scope and permission errors do not proceed to view-states.
3. `MockMvc`/integration tests tampering with query parameters, hidden fields, form fields, and event requests.
4. Repository tests ensuring queries scope by tenant or owner rather than filtering only in the UI.
5. Concurrency or state-change tests if permissions depend on resource state inside a transaction.

Do not merely test that the UI hides the Edit button. Users can craft raw requests; tests must prove the service rejects the operation even when sent directly.

## 12. Common implementation mistakes

| Mistake | Risk | Fix |
|---|---|---|
| Trusting `documentId` because it sits in flow scope | ID may have originated from client-controlled input. | Verify actor and permissions in the service on every access. |
| Using `ownerId` from a hidden field | Users can spoof ownership. | Obtain actor from the authenticated principal and resolve owner server-side. |
| Binding entities directly | Requests can mutate internal fields or associations. | Use a form DTO and a binder allowlist. |
| Checking permissions only when opening the flow | Permissions or state can change before saving. | Re-check inside commands/services when executing actions. |
| Protecting only the flow URL | Users can access other resources' IDs on the same endpoint. | Add object-level authorization. |
| Letting a subflow trust parent flow checks | Subflows can be called from other contexts or reused. | Re-check inputs inside services called by the subflow. |
| Substituting validation for authorization | Well-formatted data can still belong to another user. | Separate data validation from access control. |

## 13. Checklist for protecting inputs and data binding

- [ ] Clearly identify which inputs come from URLs, requests, forms, parent flows, or subflows.
- [ ] Treat every client-supplied ID and hidden field as untrusted data.
- [ ] Obtain the actor from the authenticated principal; never take identity from forms.
- [ ] Verify read permissions before placing sensitive data into views or scopes.
- [ ] Use `<binder>` to allow only editable form properties.
- [ ] Use form objects instead of binding entities/domain objects directly.
- [ ] Re-verify permissions and state on every service/domain command.
- [ ] Enforce tenant/owner policies consistently in data queries.
- [ ] Subflows enforce permissions independently at the service boundary.
- [ ] Deny access safely without leaking data or internal details.
- [ ] Test ID tampering, forged fields, direct events, revoked permissions, and replayed requests.

## 14. Conclusion

Flow inputs and form binding merely move data into the flow model; they never grant access to resources. Treat client-provided IDs as identifiers to verify, use binder allowlists to restrict bound fields, obtain the actor from the authenticated principal, and enforce object-level authorization in services/domains for both reads and writes. Re-checking permissions across transitions, commands, and subflows ensures multi-step Spring Web Flow journeys protect data consistently even when users tamper with inputs or resume old flows.
