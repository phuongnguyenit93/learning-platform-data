# Distinguishing Edge Authentication from Business Policy Authorization

## Learning Objectives

After this lesson, you will be able to:

- Distinguish identity authentication from authorization.
- Place credential and token verification in inbound adapters while keeping access decisions in application/domain.
- Pass verified identity into use cases without trusting client-declared user IDs or roles.
- Design access control policies based on actor, tenant, resource, and business state.
- Test valid paths, denied paths, and cross-tenant access cases.

In Clean Architecture, security is part of the boundaries and application policy. A framework can verify a token, but it should not become the sole place deciding who may view, edit, approve, or delete a business resource.

## 1. Authentication and Authorization Solve Two Different Questions

**Authentication** answers: "Which identity is this request coming from?". The system checks credentials, token signatures, or the identity of the calling service. The result is a trusted principal, such as a user with an ID, active tenant, or service account.

**Authorization** answers: "Which actions is this identity allowed to perform on which resources, and under what conditions?". The decision may depend on roles, granted permissions, resource owner, tenant, order status, sharing relationships, or approval rules.

| Aspect | Authentication | Authorization |
|---|---|---|
| Question | Who is calling? | Is this action allowed? |
| Input | Password, session, API key, token, service certificate | Authenticated actor, action, resource, and context |
| Output | Verified principal/identity or rejection | Allow or deny the action |
| Typical location | Security adapter, gateway, middleware | Application use case and domain policy |
| Example | Verify JWT signature and expiration | Only the owner or a shared user can view the document |

A user who logs in successfully may still not be allowed to view someone else's document. Conversely, hiding a "Delete" button in the UI does not prove that the delete request is properly authorized.

Typical flow:

~~~text
HTTP request + credential
          |
          v
Authentication adapter
  - verify token/session
  - check issuer, audience, expiry
          |
          v
Verified principal
          |
          v
Inbound adapter
  - map principal to ActorContext
  - create command from request
          |
          v
Application use case
  - load resource
  - invoke authorization policy
          |
          v
Domain policy
  - check owner, tenant, grant, state
          |
     allow / deny
          |
          v
Use case result -> HTTP/UI response
~~~

Arrows represent the processing flow. Adapters handle protocols and identity verification; use cases coordinate access; the domain protects core business policies.

## 2. Authentication at the Edge: Creating a Trusted Identity

### 2.1. Checking Credentials and Tokens

For web applications using OpenID Connect/OAuth 2.0, an identity provider issues tokens after authentication. The resource server must verify the token before creating a principal:

- Valid signature according to an allowed key and algorithm.
- Issuer matches a trusted identity provider.
- Audience includes the target API.
- Valid lifetime; check time claims such as exp and nbf.
- Token has the right type and intended purpose; do not use an ID token as an access token if the contract does not allow it.
- Required claims such as subject or tenant are checked before mapping.

Merely decoding a JWT to read its payload is not authentication. The payload can be forged if the signature is not verified. Do not accept expired tokens, tokens with the wrong issuer/audience, or disallowed algorithms.

API keys, session cookies, and mTLS certificates have different verification mechanisms, but the principle remains the same: the adapter must verify them through a trusted mechanism before attaching an identity to a request.

### 2.2. Mapping the Principal to Application Data Types

The application should not depend on `Jwt`, `Authentication`, `HttpServletRequest`, or Spring Security APIs. The adapter converts the verified principal into an independent data type:

~~~java
package com.acme.docs.application.security;

import com.acme.docs.domain.TenantId;
import com.acme.docs.domain.UserId;
import java.util.Objects;

public record ActorContext(UserId userId, TenantId tenantId) {
    public ActorContext {
        Objects.requireNonNull(userId);
        Objects.requireNonNull(tenantId);
    }
}
~~~

Domain IDs:

~~~java
package com.acme.docs.domain;

public record UserId(String value) {
    public UserId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("User ID is required");
        }
    }
}
~~~

~~~java
package com.acme.docs.domain;

public record TenantId(String value) {
    public TenantId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Tenant ID is required");
        }
    }
}
~~~

The adapter uses the framework-verified principal to create `ActorContext`:

~~~java
package com.acme.docs.adapter.in.web;

import com.acme.docs.application.security.ActorContext;
import com.acme.docs.domain.TenantId;
import com.acme.docs.domain.UserId;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.stereotype.Component;

@Component
final class JwtActorMapper {
    ActorContext toActor(Jwt verifiedJwt) {
        var subject = verifiedJwt.getSubject();
        var tenant = verifiedJwt.getClaimAsString("tenant_id");

        if (subject == null || subject.isBlank()
                || tenant == null || tenant.isBlank()) {
            throw new InvalidPrincipalException();
        }

        return new ActorContext(
            new UserId(subject),
            new TenantId(tenant)
        );
    }
}
~~~

Principal errors due to missing required claims belong to the authentication adapter and are mapped to an appropriate rejection response:

~~~java
package com.acme.docs.adapter.in.web;

import org.springframework.security.core.AuthenticationException;

final class InvalidPrincipalException extends AuthenticationException {
    InvalidPrincipalException() {
        super("Required identity claims are missing");
    }
}
~~~

Here, `Jwt` must be a principal whose signature, issuer, audience, and expiration have already been verified by the resource server. `JwtActorMapper` only maps trusted claims; it does not authenticate a token by merely reading its payload.

Do not accept `userId`, `tenantId`, or `role` from a JSON body and treat it as the caller's identity. If a user is allowed to select an active tenant, the adapter or application must verify that they are genuinely a member of that tenant before creating the context for the use case. Never trust client-supplied claims by default.

### 2.3. Every Inbound Adapter Must Establish the Actor

REST controllers, GraphQL resolvers, web form handlers, CLIs, and message consumers may use different authentication mechanisms. All of them must create an `ActorContext` from a verified identity source before calling a use case.

For background jobs, the actor can be a service account or system actor. Do not impersonate a real user just for convenience when calling a use case. If a message needs to preserve the identity of the original initiator, verify the producer, integrity, and forwarding rules for that identity; a message must not declare an arbitrary user ID and have it treated as authentication proof.

## 3. Authorization by Business Policy

### 3.1. Do Not Equate Roles with Resource Access Rights

Roles such as `ADMIN`, `SUPPORT`, or `CUSTOMER` are useful for representing broad permission groups. However, checking roles alone is usually insufficient for concrete access decisions.

For example, two users both have the `CUSTOMER` role, yet only the owner or someone shared with may read a document. A `SUPPORT` staff member may view documents in an assigned tenant, but must not access another tenant. Someone with permission to edit documents still cannot edit one that has been locked by a business workflow.

Factors commonly involved in a policy:

- Actor: verified user, service, role, or permissions.
- Action: read, update, approve, cancel, export.
- Resource: specific document, order, account, or aggregate.
- Context: tenant, ownership relationship, grants, time, or business state.

RBAC (Role-Based Access Control) handles permissions by role. ABAC (Attribute-Based Access Control) evaluates attributes of the actor, resource, and context. Real systems often combine both: roles provide baseline capabilities, while resource policies check owner, tenant, state, and specific grants.

### 3.2. Put Core Access Rules in Domain Policy

Suppose a document may only be read by its owner or someone it is shared with, and all access must belong to the same tenant.

Document IDs:

~~~java
package com.acme.docs.domain;

public record DocumentId(String value) {
    public DocumentId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Document ID is required");
        }
    }
}
~~~

The domain model holds the necessary data:

~~~java
package com.acme.docs.domain;

import java.util.Objects;
import java.util.Set;

public final class Document {
    private final DocumentId id;
    private final TenantId tenantId;
    private final UserId ownerId;
    private final Set<UserId> readers;
    private final String title;

    public Document(
        DocumentId id,
        TenantId tenantId,
        UserId ownerId,
        Set<UserId> readers,
        String title
    ) {
        this.id = Objects.requireNonNull(id);
        this.tenantId = Objects.requireNonNull(tenantId);
        this.ownerId = Objects.requireNonNull(ownerId);
        this.readers = Set.copyOf(readers);
        this.title = Objects.requireNonNull(title);
    }

    public DocumentId id() { return id; }
    public TenantId tenantId() { return tenantId; }
    public UserId ownerId() { return ownerId; }
    public String title() { return title; }

    public boolean isSharedWith(UserId userId) {
        return readers.contains(userId);
    }
}
~~~

The policy is pure domain logic and knows nothing about JWT, HTTP, or frameworks:

~~~java
package com.acme.docs.domain;

public final class DocumentAccessPolicy {
    public boolean canRead(
        Document document,
        UserId actorId,
        TenantId actorTenant
    ) {
        boolean sameTenant =
            document.tenantId().equals(actorTenant);

        boolean owner =
            document.ownerId().equals(actorId);

        return sameTenant
            && (owner || document.isSharedWith(actorId));
    }
}
~~~

This policy expresses a concrete business rule. When the system changes its login mechanism or migrates from REST to GraphQL, the owner/share/tenant rule remains intact. If the business adds administrative privileges, share expiration, or lock states, extend the policy and test the new cases in the domain.

### 3.3. Use Cases Enforce Checks on the Real Resource

The application loads the resource through an output port, then calls the policy. Do not decide permissions solely from a document ID or role sent in the request.

Application contracts:

~~~java
package com.acme.docs.application;

import com.acme.docs.domain.DocumentId;

public record GetDocumentCommand(DocumentId documentId) {}
~~~

~~~java
package com.acme.docs.application;

import com.acme.docs.domain.DocumentId;

public record GetDocumentResult(DocumentId id, String title) {}
~~~

~~~java
package com.acme.docs.application.port.out;

import com.acme.docs.domain.Document;
import com.acme.docs.domain.DocumentId;
import java.util.Optional;

public interface DocumentRepository {
    Optional<Document> findById(DocumentId id);
}
~~~

~~~java
package com.acme.docs.application.port.in;

import com.acme.docs.application.GetDocumentCommand;
import com.acme.docs.application.GetDocumentResult;
import com.acme.docs.application.security.ActorContext;

public interface GetDocumentUseCase {
    GetDocumentResult execute(
        GetDocumentCommand command,
        ActorContext actor
    );
}
~~~

Use case exceptions also belong to the application:

~~~java
package com.acme.docs.application;

public final class DocumentNotFoundException extends RuntimeException {}
~~~

~~~java
package com.acme.docs.application;

public final class AccessDeniedException extends RuntimeException {}
~~~

The use case coordinates the repository and domain policy:

~~~java
package com.acme.docs.application.service;

import com.acme.docs.application.AccessDeniedException;
import com.acme.docs.application.DocumentNotFoundException;
import com.acme.docs.application.GetDocumentCommand;
import com.acme.docs.application.GetDocumentResult;
import com.acme.docs.application.port.in.GetDocumentUseCase;
import com.acme.docs.application.port.out.DocumentRepository;
import com.acme.docs.application.security.ActorContext;
import com.acme.docs.domain.DocumentAccessPolicy;

public final class GetDocumentService implements GetDocumentUseCase {
    private final DocumentRepository documents;
    private final DocumentAccessPolicy accessPolicy;

    public GetDocumentService(
        DocumentRepository documents,
        DocumentAccessPolicy accessPolicy
    ) {
        this.documents = documents;
        this.accessPolicy = accessPolicy;
    }

    @Override
    public GetDocumentResult execute(
        GetDocumentCommand command,
        ActorContext actor
    ) {
        var document = documents.findById(command.documentId())
            .orElseThrow(DocumentNotFoundException::new);

        boolean allowed = accessPolicy.canRead(
            document,
            actor.userId(),
            actor.tenantId()
        );

        if (!allowed) {
            throw new AccessDeniedException();
        }

        return new GetDocumentResult(
            document.id(),
            document.title()
        );
    }
}
~~~

The use case does not return the domain entity directly. It builds an application `GetDocumentResult` after the policy grants access. The controller can map `AccessDeniedException` to 403; in systems that need to hide resource existence, the adapter can return the same 404 response for both non-existent resources and resources the caller is not allowed to view.

If the policy requires dynamic information such as current membership, contract status, or revoked permissions, the application loads those facts via an output port and passes them to the policy. Do not rely solely on stale role claims in a token when the business requires immediate revocation.

## 4. Calling Use Cases from REST Without Leaking Security Frameworks

The controller obtains the authenticated principal, maps the actor, creates the command, and calls the input port:

~~~java
package com.acme.docs.adapter.in.web;

import com.acme.docs.application.GetDocumentCommand;
import com.acme.docs.application.GetDocumentResult;
import com.acme.docs.application.port.in.GetDocumentUseCase;
import com.acme.docs.application.security.ActorContext;
import com.acme.docs.domain.DocumentId;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

record DocumentResponse(String id, String title) {}

@RestController
@RequestMapping("/documents")
final class DocumentController {
    private final GetDocumentUseCase getDocument;
    private final JwtActorMapper actorMapper;

    DocumentController(
        GetDocumentUseCase getDocument,
        JwtActorMapper actorMapper
    ) {
        this.getDocument = getDocument;
        this.actorMapper = actorMapper;
    }

    @GetMapping("/{id}")
    DocumentResponse get(
        @PathVariable String id,
        @AuthenticationPrincipal Jwt verifiedJwt
    ) {
        ActorContext actor = actorMapper.toActor(verifiedJwt);
        GetDocumentResult result = getDocument.execute(
            new GetDocumentCommand(new DocumentId(id)),
            actor
        );

        return new DocumentResponse(
            result.id().value(),
            result.title()
        );
    }
}
~~~

`Jwt` is only passed into the controller because that is the adapter's type. The application receives a plain Java `ActorContext`. A web UI adapter or message adapter can invoke the same use case with an actor verified through its corresponding mechanism.

Spring Security Resource Server configuration must enable signature verification and issuer/audience validation per environment. For example, configuring only a decoder to parse tokens without proper validators leaves a trust vulnerability. Do not write a naive custom JWT verifier when the framework or a standard library already provides a battle-tested mechanism.

## 5. Authorization Decisions That Must Be Placed Correctly

| Decision | Appropriate Location | Reason |
|---|---|---|
| Does the token have a valid signature and is it unexpired? | Authentication adapter | This is a credential/protocol check |
| Does the principal have a valid subject and tenant? | Mapping adapter, context validation in application | Prevents missing or invalid claims from entering the use case |
| Does the actor belong to the resource's tenant? | Domain policy or application policy per business model | Prevents cross-tenant access |
| Is the actor the owner or a shared user? | Domain policy | This is a resource access rule |
| Does the actor have approval rights under their current assignment? | Application coordinating permission/membership port and domain state | Requires current facts and use case orchestration |
| Is the document locked and thus uneditable? | Domain | State rule belongs to the resource |
| Should the delete button be displayed? | UI | Supports user experience; does not replace server-side checks |
| Should the endpoint require login? | Adapter/security configuration | Protects the protocol surface |

Method security can be used at the adapter level for coarse-grained blocking of role-specific endpoints. That is an additional layer of defense. Resource access rights and business rules must still be verified inside the use case/domain, because the same use case may be invoked from other adapters.

### Dynamic Permissions and Permission Revocation

Tokens usually live for a period of time. If roles or memberships change after a token is issued, claims inside the token may be stale until the token expires. For permissions requiring fast revocation, the application needs to query current permissions/membership via an output port or use a cache with bounded lifetime and explicit invalidation.

Do not place all sensitive decisions on a contextless `isAdmin` claim. Specify which tenant the user is admin of, which resource types they have permissions on, which actions are allowed, and whether those permissions are still active.

## 6. Protecting Frequently Overlooked Boundaries

### Insecure Direct Object Reference (IDOR)

Authorization cannot be inferred from the fact that a user knows a document ID. Unpredictable IDs are not an authorization mechanism. Every use case that reads, edits, deletes, or exports a resource must check the actor against the actual resource.

### Multi-tenant

Every query and policy must protect the tenant boundary. Filtering queries by tenant reduces the risk of accidentally reading the wrong data, but the policy should still be checked in the use case/domain. Database row-level security can serve as an additional defense layer; it does not replace a testable authorization model in the application.

### Background Jobs and Message Consumers

A message consumer is also an inbound adapter. Authenticate the message source and use an appropriate service identity. If a message carries an original actor, verify its integrity and origin before using that actor in a policy. Do not treat a header or JSON field containing a user ID as proof of identity.

### Secrets and Logs

Do not write access tokens, refresh tokens, API keys, passwords, or secrets into logs. Do not include secrets in commands, results, exception messages, or view models. Log necessary security events such as actor, action, resource ID, allow/deny outcome, and correlation ID; restrict access to logs and avoid logging unnecessary sensitive data.

## 7. Handling Access Denial and Authentication Errors

| Scenario | Meaning | Typical Response |
|---|---|---|
| Missing credential or invalid/expired token | Identity not authenticated | HTTP 401 |
| Authenticated but not permitted to perform action | Authorization denied | HTTP 403 |
| Resource does not exist | Resource not found | HTTP 404 |
| Resource exists but its existence must be hidden | Do not disclose resource to actor | Can be mapped to HTTP 404 |
| Malformed request data | Does not satisfy contract | HTTP 400 or 422 per API contract |

Do not turn every error into 401. A 401 typically tells the client to log in again; 403 indicates the identity is verified but lacks permission. For APIs, publish stable error mappings in the contract. For UIs, show appropriate messages without disclosing details about other users' resources.

## 8. Security Testing by Boundary

### Authentication Adapter

- Tokens with invalid signature, issuer, or audience are rejected.
- Expired or not-yet-valid tokens are rejected.
- Missing subject or required tenant claim fails to create an `ActorContext`.
- Requests without credentials do not reach protected use cases.

### Application and Domain Policy

Use a scenario matrix to test policies:

| Actor | Resource | Expected Result |
|---|---|---|
| Owner, same tenant | Own document | Allow |
| Shared user, same tenant | Document with read grant | Allow |
| Stranger, same tenant | Unshared document | Deny |
| Alleged owner, different tenant | Document in another tenant | Deny |
| Service account without grant | User document | Deny |

Domain policy unit tests require neither Spring Security nor HTTP. Use case unit tests verify that the policy is called after loading the resource and that denied outcomes produce no unintended side effects.

Example testing the tenant boundary in the domain:

~~~java
package com.acme.docs.domain;

import java.util.Set;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

final class DocumentAccessPolicyTest {
    @Test
    void ownerCannotReadDocumentThroughAnotherTenant() {
        var document = new Document(
            new DocumentId("doc-1"),
            new TenantId("tenant-a"),
            new UserId("user-1"),
            Set.of(),
            "Roadmap"
        );
        var policy = new DocumentAccessPolicy();

        assertTrue(policy.canRead(
            document, new UserId("user-1"), new TenantId("tenant-a")
        ));
        assertFalse(policy.canRead(
            document, new UserId("user-1"), new TenantId("tenant-b")
        ));
    }
}
~~~

### Adapters and Integration

- Controllers derive the actor from the authenticated principal, not from the request body.
- Modifying `userId` or `tenantId` in the request does not change the principal's true identity.
- Every inbound adapter builds the context under the same trust contract.
- Architecture tests prevent domain/application from importing Spring Security, servlets, or HTTP types.
- Integration tests verify tenant filtering and additional storage constraints.

Do not test only that buttons or routes are hidden. Sending a direct request to the endpoint must still be rejected if the actor lacks permission.

## 9. Common Design Mistakes

| Mistake | Risk | Remediation |
|---|---|---|
| Trusting `userId`/role in request body | Clients can impersonate others | Derive actor from verified principal |
| Authenticating token without checking resource rights | Logged-in users can read/modify others' data | Invoke policy inside use case/domain |
| Only hiding buttons by role in UI | Direct API calls bypass UI | Enforce authorization checks on the server |
| Relying only on coarse roles like `ADMIN` | Ignores tenant, owner, state, or scope | Combine RBAC with resource/context policies |
| Using hard-to-guess IDs instead of authorization | IDs can still leak or be guessed | Check permissions per resource |
| Application depends on `Jwt` or `SecurityContext` | Framework leaks into application policy | Map to `ActorContext` |
| Trusting stale role claims when immediate revocation is needed | Revoked users can still act until token expires | Read current permissions/membership via port |
| Protecting only REST while forgetting message/CLI | Other entry points bypass checks | Authenticate and construct actor for every inbound adapter |

## 10. Rollout Roadmap in an Existing System

1. List all inbound adapters: REST, web UI, GraphQL, messaging, CLI, and background jobs.
2. Identify the authentication source and credential verification rules for each adapter.
3. Standardize `ActorContext` in the application, containing only the verified identity and context needed for use cases.
4. Remove self-declared actor IDs and roles from payloads; map from a trusted principal or service identity.
5. Write domain policies for rules such as owner, tenant, grants, and resource state.
6. Put permission checks into every use case before returning data or causing side effects.
7. Add output ports for dynamic authorization facts such as membership, grants, or revocation status.
8. Test allow/deny, cross-tenant access, IDOR, and different entry points.
9. Log security events with proper controls and review for sensitive data leakage bugs.

Do not move all authorization logic into a generic middleware layer if that layer does not know the business state of the resource. Middleware can verify tokens and perform coarse endpoint blocking; decisions based on owner, tenant, state, or workflow must be enforced where sufficient business context exists.

## 11. Review Checklist

- [ ] Credentials/tokens are verified at the adapter using a trusted mechanism.
- [ ] Token issuer, audience, signature, and expiration are checked.
- [ ] `ActorContext` is constructed from a verified principal, not client-declared data.
- [ ] Every inbound adapter sets an explicit actor or service identity.
- [ ] Use cases check permissions before returning data or performing side effects.
- [ ] Domain policies protect owner, tenant, grant, and business state rules.
- [ ] Dynamic permissions are fetched from current sources when immediate revocation is required.
- [ ] 401, 403, and 404 errors are distinguished and mapped per the API contract.
- [ ] Logs do not contain tokens, secrets, or unnecessary sensitive data.
- [ ] Tests cover authorized users, denied users, cross-tenant access, and direct API calls.

## 12. Practice Exercise

A document management system uses JWTs to authenticate users. Currently, the API only verifies that the token is valid and then allows any logged-in user to call `GET /documents/{id}`. The web UI hides documents from other tenants, but the API does not yet check owner or tenant.

Propose a fix following Clean Architecture.

In your solution:

1. List the JWT verification steps needed before creating a principal.
2. Design `ActorContext` and specify where the adapter extracts `userId` and `tenantId` from.
3. Propose a domain policy checking owner, shared users, and tenant.
4. Describe the use case loading the document and denying access before returning a result.
5. Explain how to handle the case where tenant membership is revoked while the token is still unexpired.
6. Propose tests for invalid tokens, owner, shared user, stranger, cross-tenant access, and forged `userId` requests.

A satisfactory design must demonstrate that authentication only establishes a trusted identity, while all resource access decisions are checked against business policies inside the architecture.
