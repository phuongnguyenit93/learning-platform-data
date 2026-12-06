# Facelets Security Tags and Server-Side Authorization Checks

In the **JSF Integration** chapter, this lesson shows how to use Facelets security tags to control rendered UI content while enforcing real server-side authorization when JSF dispatches action events into Spring Web Flow. An "Edit" button can be hidden from unauthorized users, yet a user can still craft a postback or request URLs directly. Therefore, both the UI layer and the business layer must enforce access policies.

The **SPRING_WEB_FLOW** module models multi-step journeys with states, events, transitions, and subflows, combining JSF/Facelets to render components and receive user interactions. Spring Security supplies authentication, authorities, and authorization enforcement points. This lesson uses a document-editing example: Facelets renders the Save button only for users with the right authority; the flow guards access to states and transitions; and the service re-checks authorization on the exact document before reading or updating it.

## 1. Three defense layers with distinct responsibilities

| Layer | Responsibility | Example |
|---|---|---|
| Facelets/UI | Hide or show components by authority for a clear UI. | Render the "Save" button only for `ROLE_DOCUMENT_EDITOR`. |
| Flow/URL | Block access to flows, states, or transitions not meant for the current actor. | Guard the edit flow and the `save` event. |
| Service/domain | Decide whether the actor may read or mutate the exact target resource. | Check whether the user may edit the specific document ID in the current tenant. |

No single layer fully replaces the other two. Facelets tags are not an endpoint security boundary. URL security rules do not necessarily know whether a user has permission for a specific `documentId`. The service/domain layer is the final guardian of data and business invariants.

## 2. Spring Security Facelets Tag Library

Spring Web Flow includes a dedicated Facelets tag library for integrating Spring Security with JSF. In the Spring Web Flow 2.x line, the standard tag handler is `org.springframework.faces.security.FaceletsAuthorizeTagHandler`, provided by the `spring-faces` module matching your Web Flow version.

This library differs from JSP taglib declarations. A Facelets `.xhtml` page needs an XML namespace and a Facelet tag library file registered with JSF. Simply adding `spring-security-taglibs` meant for JSP does not automatically make `<sec:authorize>` work in Facelets.

### 2.1. Aligning dependencies

For applications using Spring Web Flow 2.x and `javax`-based JSF, the JSF integration dependency must match the release version of the other Spring Web Flow modules:

```xml
<dependency>
    <groupId>org.springframework.webflow</groupId>
    <artifactId>spring-faces</artifactId>
    <version>${spring-webflow.version}</version>
</dependency>
```

`${spring-webflow.version}` must match `spring-webflow` and related Web Flow modules. Check release notes to choose a compatible JSF version. Spring Web Flow 2.5 docs describe JSF 2.2+ integration and Facelets examples using `javax` namespaces; do not treat legacy configurations as drop-in configurations for Jakarta Faces 3/4.

### 2.2. Registering the Facelets tag library

Create `/WEB-INF/springsecurity.taglib.xml`. Minimal example registering the `authorize` tag and two common EL functions:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE facelet-taglib PUBLIC
    "-//Sun Microsystems, Inc.//DTD Facelet Taglib 1.0//EN"
    "http://java.sun.com/dtd/facelet-taglib_1_0.dtd">
<facelet-taglib>
    <namespace>http://www.springframework.org/security/tags</namespace>

    <tag>
        <tag-name>authorize</tag-name>
        <handler-class>
            org.springframework.faces.security.FaceletsAuthorizeTagHandler
        </handler-class>
    </tag>

    <function>
        <function-name>areAnyGranted</function-name>
        <function-class>
            org.springframework.faces.security.FaceletsAuthorizeTagUtils
        </function-class>
        <function-signature>
            boolean areAnyGranted(java.lang.String)
        </function-signature>
    </function>

    <function>
        <function-name>areAllGranted</function-name>
        <function-class>
            org.springframework.faces.security.FaceletsAuthorizeTagUtils
        </function-class>
        <function-signature>
            boolean areAllGranted(java.lang.String)
        </function-signature>
    </function>
</facelet-taglib>
```

Register this file in `web.xml` via a context parameter:

```xml
<context-param>
    <param-name>javax.faces.FACELETS_LIBRARIES</param-name>
    <param-value>/WEB-INF/springsecurity.taglib.xml</param-value>
</context-param>
```

In Facelets templates, declare the namespace:

```xml
<ui:composition
    xmlns="http://www.w3.org/1999/xhtml"
    xmlns:ui="http://java.sun.com/jsf/facelets"
    xmlns:h="http://java.sun.com/jsf/html"
    xmlns:sec="http://www.springframework.org/security/tags">
    <!-- View content -->
</ui:composition>
```

The `javax.faces.*` names, DTD, and `org.springframework.faces.*` classes above belong to the legacy JSF integration style. If your application uses Jakarta Faces or another Web Flow version, check compatible modules/tag handlers before configuring. If a class does not exist in your actual dependencies, the issue is a version mismatch or missing module, not the page's namespace.

## 3. Using the `authorize` tag to control Facelets content

`authorize` wraps a region of components and includes that content in the UI only when the authority condition holds. With the tag handler in the example above, you can use these legacy attributes:

| Attribute | Meaning |
|---|---|
| `ifAnyGranted` | Renders when the actor holds at least one authority in the list. |
| `ifAllGranted` | Renders when the actor holds all authorities in the list. |
| `ifNotGranted` | Renders when the actor holds none of the authorities in the list. |

Example showing the Save button only for editors:

```xml
<h:form id="documentForm">
    <h:messages />

    <h:outputLabel for="title" value="Title" />
    <h:inputText id="title" value="#{documentForm.title}" />

    <sec:authorize ifAnyGranted="ROLE_DOCUMENT_EDITOR">
        <h:commandButton id="save"
                         value="Save"
                         action="save" />
    </sec:authorize>

    <sec:authorize ifNotGranted="ROLE_DOCUMENT_EDITOR">
        <h:outputText value="You only have permission to view this document." />
    </sec:authorize>
</h:form>
```

`action="save"` emits an action event named `save` for Spring Web Flow to handle with a matching transition. The tag only decides whether the button appears in the view. A user can still craft a postback request with the `save` event, so the transition and service must still enforce authorization.

### 3.1. Using EL functions in the `rendered` attribute

When controlling a single component, you can use an EL function instead of wrapping a region in a tag:

```xml
<h:commandButton id="save"
                 value="Save"
                 action="save"
                 rendered="#{sec:areAnyGranted('ROLE_DOCUMENT_EDITOR')}"/>
```

`areAnyGranted` returns a boolean for JSF's `rendered` attribute. `areAllGranted` fits cases requiring multiple authorities simultaneously. Some tag library versions also provide `areNotGranted` and `isAllowed`; verify your installed `.taglib.xml` and API before using them.

`isAllowed(url, method)` checks permission for a URL/HTTP-method pair per Spring Security rules. It does not replace authorization checks on a specific domain object, such as which tenant owns document #42.

## 4. Roles, authorities, and naming conventions

Spring Security stores permissions as `GrantedAuthority`. Applications may use authorities like `DOCUMENT_EDIT`, or role conventions prefixed with `ROLE_` such as `ROLE_DOCUMENT_EDITOR`. Keep naming consistent across:

- `UserDetails` or authentication providers generating authorities.
- Spring Security URL and method security rules.
- `ifAnyGranted`/`ifAllGranted` attributes in the Facelets tag library.
- `<secured>` elements in flow definitions.

Do not confuse `hasRole("DOCUMENT_EDITOR")` with `hasAuthority("ROLE_DOCUMENT_EDITOR")`: `hasRole` normally prepends `ROLE_`, whereas `hasAuthority` matches the exact authority string. With legacy Facelets tags using `ifAnyGranted`, pass the exact full authority name per your configuration, such as `ROLE_DOCUMENT_EDITOR`.

Avoid creating too many fine-grained roles solely to toggle individual buttons. Roles usually represent permission groups; authorities can describe actions like `DOCUMENT_READ` or `DOCUMENT_EDIT`. Regardless of the model used, per-resource permissions must still be checked by owner, tenant, state, and domain rules.

## 5. Securing flows, states, and transitions

Spring Web Flow supports the `<secured>` element at the flow, state, and transition levels. This element declares the authorities required before entering the protected scope. For these declarations to take effect, `FlowExecutor` must register `SecurityFlowExecutionListener`.

XML configuration example:

```xml
<webflow:flow-executor id="flowExecutor" flow-registry="flowRegistry">
    <webflow:flow-execution-listeners>
        <webflow:listener ref="securityFlowExecutionListener" />
    </webflow:flow-execution-listeners>
</webflow:flow-executor>

<bean id="securityFlowExecutionListener"
      class="org.springframework.webflow.security.SecurityFlowExecutionListener" />
```

Example securing a state and a transition:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <view-state id="editDocument" view="document/edit.xhtml">
        <secured attributes="ROLE_USER" />

        <transition on="save" to="saved">
            <secured attributes="ROLE_DOCUMENT_EDITOR" />
            <evaluate expression="documentService.update(flowScope.documentId, flowScope.documentForm)" />
        </transition>
    </view-state>

    <end-state id="saved" view="document/saved.xhtml" />
</flow>
```

`ROLE_USER` permits entering the screen; `ROLE_DOCUMENT_EDITOR` permits executing the `save` transition. `<secured>` can also be placed directly on `<flow>` if the entire flow requires that authority. `match="any"` or `match="all"` controls whether one or all authorities are required; the default in role-based configuration is `any`.

Three pieces must go together: Spring Security configuration, `<secured>` in the flow, and `SecurityFlowExecutionListener` attached to the executor. Writing `<secured>` in XML while forgetting the listener will not protect the execution. Nor does the listener know whether the user is allowed to edit the specific record in `flowScope.documentId`; that belongs to the service/domain layer.

## 6. Object-level authorization in services

Holding `ROLE_DOCUMENT_EDITOR` may allow a user to edit certain documents, but it does not mean they may edit every document in the system. The service must verify that the active actor has permission on the exact object, tenant, and business state.

Method security can be enabled in modern Spring Security configuration:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
public class MethodSecurityConfiguration {
}
```

In older Spring Security lines, the corresponding setup typically uses `@EnableGlobalMethodSecurity(prePostEnabled = true)`. Pick the annotation matching your version.

Illustrative service:

```java
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.util.UUID;

@Service
public class DocumentService {

    private final DocumentRepository documentRepository;
    private final DocumentAccessPolicy accessPolicy;

    public DocumentService(
            DocumentRepository documentRepository,
            DocumentAccessPolicy accessPolicy) {
        this.documentRepository = documentRepository;
        this.accessPolicy = accessPolicy;
    }

    @PreAuthorize("hasAuthority('ROLE_DOCUMENT_EDITOR')")
    @Transactional
    public void update(UUID documentId, DocumentForm form) {
        Authentication authentication = SecurityContextHolder.getContext()
                .getAuthentication();

        Document document = documentRepository.findByIdForUpdate(documentId)
                .orElseThrow(DocumentNotFoundException::new);

        if (!accessPolicy.canEdit(authentication, document)) {
            throw new AccessDeniedException("Not authorized to edit document");
        }

        document.updateEditableFields(form.getTitle(), form.getSummary());
    }
}
```

`findByIdForUpdate` is an illustrative repository method, implementable via a locking query or suitable concurrency strategy. `DocumentAccessPolicy` checks owner, tenant, sharing rules, and document status. Checking the object after loading it inside the transaction avoids trusting a client-supplied ID or owner.

`DocumentForm` should contain only editable fields. Never bind `ownerId`, `tenantId`, `approved`, `status`, or authorities into a form and copy everything blindly onto an entity. The service must resolve the actor from `SecurityContext`, never taking user identity from a hidden field.

Method security relies on Spring proxies. Always invoke the service through an injected Spring bean; self-invocation like `this.update(...)` can bypass the proxy and skip method security interceptors. Keep object- and state-dependent authorization checks inside the domain/service layer as well.

## 7. Combining Facelets, flow transitions, and services

A more complete document-editing journey:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <input name="documentId" type="java.util.UUID" required="true" />

    <on-start>
        <evaluate expression="documentService.loadForEdit(flowScope.documentId)"
                  result="flowScope.documentForm" />
    </on-start>

    <view-state id="editDocument"
                view="document/edit.xhtml"
                model="documentForm">
        <secured attributes="ROLE_USER" />
        <transition on="save" to="saved">
            <secured attributes="ROLE_DOCUMENT_EDITOR" />
            <evaluate expression="documentService.update(flowScope.documentId, flowScope.documentForm)" />
        </transition>
    </view-state>

    <end-state id="saved" view="document/saved.xhtml" />
</flow>
```

View `document/edit.xhtml` renders the Save button only when the authority is present:

```xml
<ui:composition
    xmlns="http://www.w3.org/1999/xhtml"
    xmlns:ui="http://java.sun.com/jsf/facelets"
    xmlns:h="http://java.sun.com/jsf/html"
    xmlns:sec="http://www.springframework.org/security/tags">

    <h:form id="documentForm">
        <h:messages />
        <h:outputLabel for="title" value="Title" />
        <h:inputText id="title" value="#{documentForm.title}" />

        <sec:authorize ifAnyGranted="ROLE_DOCUMENT_EDITOR">
            <h:commandButton value="Save" action="save" />
        </sec:authorize>
    </h:form>
</ui:composition>
```

When the user clicks the button, JSF sends action event `save`; Spring Web Flow maps that event to the matching transition. The transition can require the editor role and then invoke the service. The service re-checks authorization on that specific document. Even if a user forges a postback and sends `save` while the button was hidden, the flow and service checks must still reject the operation.

For reads as well, `loadForEdit` must verify view permission before returning the form. Never load sensitive data into the model and merely hide components at render time.

## 8. URL-based access control and CSRF

The Spring Security filter chain should protect paths used to launch and resume flows. This provides coarse-grained URL/method authentication and authorization. When using Spring Web Flow with JSF, requests typically pass through Spring MVC's `DispatcherServlet` and `JsfFlowHandlerAdapter`; ensure Spring Security filters cover those paths.

Never confuse URL security with object-level authorization. A rule stating "the user can POST to `/spring/document/**`" does not prove they may edit a specific `documentId`. Nor should you disable CSRF protection just because a form uses JSF; state-changing postbacks must still satisfy the application's CSRF configuration and view-state setup.

Never place execution keys, authentication tokens, or sensitive data in query strings. Never treat a hidden link or unrendered button as request protection.

## 9. Handling AccessDeniedException properly

When an authorization check fails, the service should throw `AccessDeniedException` or the corresponding security exception. Let the exception propagate to the security filter/exception handler; never catch it and downgrade it into a normal validation message or continue the flow as if the operation succeeded.

Return 403 for authenticated requests lacking permission, or redirect unauthenticated actors to the login page depending on configuration. UI messages should be concise and avoid leaking whether a document exists when policy requires concealment. Internal logs may record actor, resource, action, and correlation ID, but never tokens or full document contents.

## 10. Testing authorization in both UI and server

Tests must prove both that components render properly and that unauthorized requests are blocked:

| Scenario | Expected outcome |
|---|---|
| Actor holds `ROLE_DOCUMENT_EDITOR` | Save button renders; transition and service permit if actor has permission on document. |
| Actor holds only `ROLE_USER` | Can view if permitted; Save button does not render and `save` transition is denied. |
| Actor lacks read permission | Flow/service denies access before document data enters the view model. |
| Forged postback sending `save` event | Service denies; database remains unchanged. |
| Changing `documentId` to another user's document | Object-level policy denies read or update. |
| User with same role in another tenant | Service denies because document is outside tenant scope. |
| Document locked or in wrong status | Command rejected even though actor has editor role. |
| Request missing CSRF token | Rejected by Spring Security per configuration. |
| Service called from another controller/job | Method security and domain policy still apply. |
| Authority revoked while flow is open | Next save request is re-checked and denied. |

Tests can be organized into:

1. **Facelets/view tests:** verify buttons and content render only for matching authorities.
2. **Flow tests:** verify secured flow/state/transition with principals having and lacking authorities.
3. **Service integration tests:** call services under different `Authentication` principals, verifying object ownership, tenant, and state.
4. **HTTP integration tests:** send direct `save` postbacks/events, swap IDs, omit CSRF tokens, and verify no unauthorized data changes occur.

Do not stop at testing "the button is not rendered." A user can craft requests without seeing the button. The most important test is verifying that unauthorized requests are denied on the server and data remains untouched.

## 11. Common errors

| Mistake | Consequence | Fix |
|---|---|---|
| Using JSP taglib as if it were a Facelets taglib | Facelets fails to recognize tags or throws namespace errors. | Register a compatible Facelet `.taglib.xml` and handler. |
| Missing `spring-faces` or version mismatch | `FaceletsAuthorizeTagHandler` not found at startup/render. | Use matching `spring-faces` and Spring Web Flow versions with compatible JSF. |
| Using `javax.faces.*` config on Jakarta Faces | Tag library fails to load or incompatible classes. | Use appropriate Jakarta integration or authorization bean/`rendered` approach. |
| Only hiding buttons with `sec:authorize` | Forged requests can still invoke transitions. | Secure both flow and service/domain layers. |
| Protecting URLs only | Actors can access unauthorized resource IDs. | Enforce object-level checks by owner/tenant/status. |
| Declaring `<secured>` without listener | Flow security rules are never enforced. | Register `SecurityFlowExecutionListener` with `FlowExecutor`. |
| Inconsistent role/authority naming | Tags, flows, and method security evaluate differently. | Standardize authority names and prefixes. |
| Catching `AccessDeniedException` as form error | Unauthorized request may proceed or be masked. | Let security exceptions reach the security handling layer. |

## 12. Implementation checklist

- [ ] Compatible versions of `spring-faces`, `spring-webflow`, Spring Security, and JSF.
- [ ] Facelets tag library properly registered with the JSF runtime.
- [ ] `.xhtml` pages declare the `sec` namespace accurately.
- [ ] `authorize` is used solely to control UI content visibility.
- [ ] Role/authority names are consistent across authentication, Facelets, flows, and services.
- [ ] Flow launch/resume URLs are protected by Spring Security.
- [ ] Flow uses `<secured>` at appropriate levels and the executor registers `SecurityFlowExecutionListener`.
- [ ] Services check read and write permissions on the exact resource, tenant, and state.
- [ ] Actor comes from `SecurityContext`, never from forms or hidden fields.
- [ ] Form binding allows only user-editable fields.
- [ ] CSRF protection remains active on JSF postbacks.
- [ ] Tests cover forged events, swapped resource IDs, and direct service calls.

## 13. Conclusion

The Facelets `authorize` tag ensures the UI displays only components matching the user's authorities; `<secured>` together with `SecurityFlowExecutionListener` protects flows, states, and transitions; and the service/domain layer checks authorization on the exact target resource before reading or writing. All three layers must work together so direct requests, forged postbacks, or tampered IDs cannot bypass security policies. When integrating, keep `spring-faces` aligned with Spring Web Flow and pay close attention to differences between `javax`-based JSF and Jakarta Faces.

## References

- [Spring Web Flow 2.5 — JSF Integration and Spring Security Facelets Tag Library](https://docs.spring.io/spring-webflow/docs/2.5.x/reference/html/spring-faces.html)
- [Spring Web Flow 2.4 — Securing Flows](https://docs.spring.io/spring-webflow/docs/2.4.x/reference/htmlsingle/)
