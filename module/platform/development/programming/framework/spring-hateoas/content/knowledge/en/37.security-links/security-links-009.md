# Testing Security Links in Spring HATEOAS

A hypermedia API can advertise or hide links depending on the user, permissions, and resource state. For example, a pending order may include the cancel link for the customer who owns the order or an administrator; that same order should not advertise the cancel link to other users. Once the order has shipped, the cancel link is no longer appropriate either.

Testing this kind of link requires verifying two independent behaviors. The representation must advertise only operations suited to the user's context, and the endpoint must still enforce authorization whenever a request arrives. Hiding a link does not protect an endpoint from a client sending HTTP requests manually. This lesson builds a test matrix for permission- and state-based links using Spring Security Test, MockMvc, and HAL responses to verify both discoverability and execution authorization.

## 1. What is a security link?

A security link is a hypermedia link advertised only when the current user is permitted or eligible to perform an operation. A link may depend on:

- The current user's identity.
- Granted roles or authorities.
- Resource ownership or tenant.
- Current business state.
- Additional conditions such as deadlines, limits, or approval status.

For example, an order representation can include the cancel link when the order is PENDING and the user has cancellation permission:

~~~json
{
  "id": "o-42",
  "status": "PENDING",
  "_links": {
    "self": { "href": "/orders/o-42" },
    "cancel": { "href": "/orders/o-42/cancel" }
  }
}
~~~

If the user is neither the order owner nor an administrator, the cancel link can be omitted from the representation. If the order is already SHIPPED, the link can also be omitted even if the user is the owner.

## 2. Distinguishing discoverability and authorization

These two mechanisms are related, but neither replaces the other:

| Mechanism | Question answered | Example |
| --- | --- | --- |
| Link visibility | Should the client see this operation in the current representation? | Presence or absence of _links.cancel. |
| Authorization | Does the server permit the request to perform the operation? | Whether POST /orders/o-42/cancel is accepted or returns 403. |
| Business validation | Is the operation valid in the current state? | Cannot cancel a shipped order. |

A client can ignore links and craft requests directly to the endpoint. Therefore, every sensitive operation must be protected on the server with Spring Security and business-rule checks. Links only help clients discover appropriate actions.

A complete test suite must cover all four cases:

1. An authorized user sees the link.
2. An unauthorized user does not see the link.
3. Direct requests from an unauthorized user are still rejected.
4. Valid requests are accepted when both authorization and business state permit them.

## 3. Defining the policy for the operation

Do not scatter role and state conditions across multiple assemblers or controllers. Create a policy/service that can be shared when building representations and executing operations.

Example order-cancellation policy:

~~~java
import org.springframework.security.authentication.AnonymousAuthenticationToken;

@Component("orderAuthorization")
public class OrderAuthorization {

    private final OrderRepository orderRepository;

    public OrderAuthorization(OrderRepository orderRepository) {
        this.orderRepository = orderRepository;
    }

    public boolean canCancel(Authentication authentication, UUID orderId) {
        return orderRepository.findById(orderId)
                .map(order -> canCancel(authentication, order))
                .orElse(false);
    }

    public boolean canCancel(Authentication authentication, Order order) {
        if (authentication == null
                || !authentication.isAuthenticated()
                || authentication instanceof AnonymousAuthenticationToken) {
            return false;
        }

        boolean administrator = authentication.getAuthorities().stream()
                .anyMatch(authority ->
                        authority.getAuthority().equals("ROLE_ADMIN"));

        boolean owner = authentication.getName()
                .equals(order.getOwnerUsername());

        return order.getStatus() == OrderStatus.PENDING
                && (administrator || owner);
    }
}
~~~

In the example, a user can cancel an order if they are the owner or an administrator, and the order is still PENDING. The policy accepts Authentication and the domain object to evaluate contextual permissions.

This is only a sample policy. Multi-tenant applications need to check the principal's tenant against the order's tenant; do not rely solely on comparing usernames when ownership is identified by customer ID or tenant ID.

## 4. Adding links only when policy allows

The assembler can use the same policy to decide whether to advertise the cancel relation:

~~~java
@Component
class OrderModelAssembler {

    private final OrderAuthorization orderAuthorization;

    OrderModelAssembler(OrderAuthorization orderAuthorization) {
        this.orderAuthorization = orderAuthorization;
    }

    EntityModel<OrderView> toModel(Order order) {
        EntityModel<OrderView> model = EntityModel.of(
                new OrderView(order.getId(), order.getStatus().name()),
                linkTo(methodOn(OrderController.class)
                        .one(order.getId())).withSelfRel()
        );

        Authentication authentication =
                SecurityContextHolder.getContext().getAuthentication();

        if (orderAuthorization.canCancel(authentication, order)) {
            model.add(linkTo(methodOn(OrderController.class)
                    .cancel(order.getId())).withRel("cancel"));
        }

        return model;
    }
}
~~~

self is always advertised per contract, while cancel is added only when the policy returns true. The assembler does not execute the cancellation; it merely describes capabilities currently available on the resource for the request being handled.

If your application builds representations outside an HTTP request, pass the security context or an explicit policy context object rather than relying blindly on SecurityContextHolder. Never store Authentication in a singleton assembler field because users and requests change continuously.

## 5. Protecting endpoints with method security

The controller must check permissions when the operation is invoked, even if the client never received the link:

~~~java
@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orderService;

    OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @PostMapping("/{orderId}/cancel")
    @PreAuthorize("@orderAuthorization.canCancel(authentication, #orderId)")
    ResponseEntity<Void> cancel(
            @PathVariable("orderId")
            @P("orderId") UUID orderId,
            Authentication authentication) {

        orderService.cancel(orderId, authentication);
        return ResponseEntity.noContent().build();
    }
}
~~~

In the example, the policy is invoked again at the endpoint. The overload canCancel(Authentication, UUID) loads the order by ID and delegates to the same canCancel(Authentication, Order) rules, so the assembler and method security share a single policy. Methods invoked from SpEL must be public. The @P("orderId") annotation helps Spring Security reference the parameter name explicitly in SpEL expressions.

Enable method security in configuration:

~~~java
@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {
}
~~~

Do not rely on the assembler hiding the link to skip @PreAuthorize or service-level permission checks. Representations and operations can be accessed from other clients, stale requests, or previously saved URIs.

## 6. Checking business state at execution time

Access permissions and resource state can change after the response is sent. For example, a client receives the cancel link while the order is pending, but another process ships the order before the client sends POST.

The service must check state inside the transaction executing the operation:

~~~java
@Transactional
public void cancel(UUID orderId, Authentication authentication) {
    Order order = repository.findById(orderId)
            .orElseThrow(() -> new OrderNotFoundException(orderId));

    if (!orderAuthorization.canCancel(authentication, order)) {
        throw new AccessDeniedException("Order cannot be cancelled by this user");
    }

    order.cancel();
}
~~~

The service invokes the same policy again inside the transaction before changing state. As a result, changes to owner, tenant, or state between method security evaluation and service execution are re-evaluated. For concurrent updates, consider optimistic locking or an appropriate locking mechanism.

## 7. Configuring Spring Security for HTTP tests

A minimal configuration can require authentication for order endpoints:

~~~java
@Configuration
@EnableWebSecurity
class SecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
                .authorizeHttpRequests(authorize -> authorize
                        .requestMatchers("/orders/**").authenticated()
                        .anyRequest().permitAll())
                .build();
    }
}
~~~

The snippet illustrates authentication at the HTTP layer. Method security and policies decide which users are allowed to act on which specific orders. In a real application, configure the filter chain to integrate with your active authentication mechanism such as sessions, OAuth2 Resource Server, or SSO.

If endpoints use POST, PUT, PATCH, or DELETE and CSRF is enabled, tests must send a valid CSRF token in order to test method-level authorization. Without the token, the request may be rejected by the CSRF filter before @PreAuthorize runs.

## 8. Using Spring Security Test and @WithMockUser

Spring Security Test provides @WithMockUser to run tests with a simulated principal:

Add the test dependency if the project does not already include it:

~~~gradle
testImplementation("org.springframework.security:spring-security-test")
~~~

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class OrderSecurityLinkTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    @WithMockUser(username = "buyer-7", roles = "CUSTOMER")
    void ownerCanSeeCancelLinkForPendingOrder() throws Exception {
        mockMvc.perform(get("/orders/{id}", pendingOrderId)
                .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$._links.cancel.href")
                    .value(endsWith("/orders/" + pendingOrderId + "/cancel")));
    }
}
~~~

@WithMockUser creates a user with the declared username and authorities. roles = "CUSTOMER" corresponds to authority ROLE_CUSTOMER. The example policy must recognize username buyer-7 as the owner of the pendingOrderId fixture.

If the application uses a custom principal with a tenant ID, customer ID, or claims, @WithMockUser may not suffice. In that case, use @WithUserDetails, user(...), or a custom @WithSecurityContext to construct a principal matching your production structure.

## 9. Testing that the link appears for the owner

The first test confirms an authorized user sees the link when both permissions and state are valid:

~~~java
@Test
@WithMockUser(username = "buyer-7", roles = "CUSTOMER")
void exposesCancelLinkToOwnerWhenOrderIsPending() throws Exception {
    mockMvc.perform(get("/orders/{id}", pendingOrderId)
            .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$._links.cancel.href").exists());
}
~~~

The fixture must create a PENDING order belonging to buyer-7. If the policy also checks tenant or additional permissions, the fixture must provide those values properly.

Do not only check that the link exists; if the URI is part of the contract, verify the exact target. Avoid merely asserting that cancel appears somewhere in the JSON, since that string could appear in another payload field.

## 10. Testing that the link is hidden from non-owners

An authenticated user who neither owns the order nor holds an administrative role should not see the cancel link:

~~~java
@Test
@WithMockUser(username = "buyer-99", roles = "CUSTOMER")
void hidesCancelLinkFromAnotherCustomer() throws Exception {
    mockMvc.perform(get("/orders/{id}", pendingOrderId)
            .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$._links.self.href").exists())
        .andExpect(jsonPath("$._links.cancel").doesNotExist());
}
~~~

This test assumes the order belongs to buyer-7. The self link still appears because the user is allowed to read the order, while the cancel action is hidden. If policy forbids other users from reading the resource, the GET endpoint must return the contract status such as 404 or 403 rather than returning a representation missing the link.

## 11. Testing links by role or authority

An administrator may be allowed to cancel an order even without being the owner:

~~~java
@Test
@WithMockUser(username = "admin-1", roles = "ADMIN")
void exposesCancelLinkToAdministrator() throws Exception {
    mockMvc.perform(get("/orders/{id}", pendingOrderId)
            .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$._links.cancel.href").exists());
}
~~~

If the policy checks a specific authority such as ORDER_CANCEL, use authorities = "ORDER_CANCEL" instead of roles. Spring Security distinguishes the ROLE_ prefix from custom authorities. Tests must accurately reflect how the policy checks permissions.

Do not test only a successful role. Test a similar role lacking the required permission, such as SUPPORT_READONLY, to avoid overly permissive configurations.

## 12. Testing links by resource state

Even the owner should not see the cancel link once the order has shipped:

~~~java
@Test
@WithMockUser(username = "buyer-7", roles = "CUSTOMER")
void hidesCancelLinkWhenOrderHasBeenShipped() throws Exception {
    mockMvc.perform(get("/orders/{id}", shippedOrderId)
            .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.status").value("SHIPPED"))
        .andExpect(jsonPath("$._links.cancel").doesNotExist());
}
~~~

State tests should cover the key states in your domain:

| Order state | Cancel link | Reason |
| --- | --- | --- |
| PENDING | Yes if user has permission | Order has not progressed yet. |
| PAID | Per business policy | May require cancellation and refund. |
| SHIPPED | No | Order has left the warehouse or is in transit. |
| DELIVERED | No | Cancellation workflow is no longer applicable. |
| CANCELLED | No | Operation has already completed. |

The matrix above is only an example. Actual rules must come from your application's domain policy and be tested explicitly.

## 13. Testing direct requests when the link is hidden

This is the most important test to prove authorization is enforced on the server. Even though the representation does not advertise the cancel link, a user can still send a manual POST request:

~~~java
@Test
@WithMockUser(username = "buyer-99", roles = "CUSTOMER")
void rejectsDirectCancelRequestFromNonOwner() throws Exception {
    mockMvc.perform(post("/orders/{id}/cancel", pendingOrderId)
            .with(csrf()))
        .andExpect(status().isForbidden());
}
~~~

.with(csrf()) supplies a valid token so the request passes the CSRF filter and tests method authorization. If you omit the CSRF token, the POST request may receive 403 before the permission policy executes; the test then fails to prove @PreAuthorize is working.

Also verify that the cancellation service is never called when authorization fails. With a mocked service, use verify(orderService, never()).cancel(...). With integration tests, assert that the persisted state remains unchanged.

Contrast with the valid case:

~~~java
@Test
@WithMockUser(username = "buyer-7", roles = "CUSTOMER")
void ownerCanExecuteCancelAction() throws Exception {
    mockMvc.perform(post("/orders/{id}/cancel", pendingOrderId)
            .with(csrf()))
        .andExpect(status().isNoContent());
}
~~~

The success test must use a PENDING order owned by buyer-7 and verify that after the request, the state transitions to CANCELLED or the corresponding domain state.

## 14. Testing anonymous and unauthenticated users

Unauthenticated users should not receive links restricted to cancellation operations. Depending on the API, they may be barred from reading the resource or allowed to view a public representation without sensitive links.

Example when GET on the resource is permitted for anonymous callers:

~~~java
@Test
@WithAnonymousUser
void anonymousDoesNotSeeCancelLink() throws Exception {
    mockMvc.perform(get("/orders/{id}", publicOrderId)
            .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$._links.cancel").doesNotExist());
}
~~~

If /orders/** requires authentication as configured earlier, the expected result will be 401 Unauthorized or a redirect to the login page depending on the authentication mechanism. In that case, tests should assert the unauthenticated response rather than expecting a HAL representation.

Never expose sensitive data to anonymous callers simply because the assembler omitted action links. Read permission on representations must be decided independently.

## 15. Testing tenant and data-level ownership

In multi-tenant systems, the CUSTOMER role is insufficient to determine whether a user has access to every order. Links should appear only if the user belongs to the right tenant and holds a valid ownership relationship.

The test matrix should include:

| User | Tenant | Order owner | Link result |
| --- | --- | --- | --- |
| buyer A | tenant A | buyer A, tenant A | Yes if state permits. |
| buyer B | tenant A | buyer A, tenant A | No. |
| buyer A | tenant B | buyer A, tenant A | No if tenant does not match. |
| admin A | tenant A | buyer A, tenant A | Per tenant admin permission. |
| admin B | tenant B | buyer A, tenant A | No unless admin has cross-tenant permission. |

Tests should construct principals with realistic tenant/customer contexts. Using only usernames can miss cross-tenant access bugs. Also send direct requests to the endpoint from each principal to verify the server enforces the same policy.

## 16. Testing links and affordances for write operations

An ordinary HAL link provides only a relation and an href; it does not necessarily describe the HTTP method or request body. If clients need to know the operation is a POST and what input template it expects, the API can advertise affordances or HAL-FORMS templates.

When affordances are present, test two aspects:

- Link relations such as cancel appear only when the policy allows.
- Action metadata describes only valid methods and inputs per contract, such as a POST requiring no body or a template containing allowed fields.

With HAL-FORMS, you can assert _templates by published template name, method, and property list. Template names and JSON paths must match your application's actual configuration; do not assume every affordance serializes under the same template name.

Never advertise write affordances to unauthorized users and rely merely on the endpoint rejecting them. Clients will interpret that as the action being offered. At the same time, the server must still authorize every request even when the affordance is absent.

## 17. Testing permission changes between requests

Links reflect permissions at the time the server builds the representation. Permissions can change before the client executes the operation—for example, an account is locked, a role is revoked, or the order transitions state.

A useful test:

1. Log in as an authorized principal and GET the representation.
2. Verify the cancel link appears.
3. Change the order state or revoke the permission.
4. Send a POST to the URI retrieved in step 1.
5. Verify the request is rejected and data remains unchanged.

This test proves the server re-evaluates the policy when the operation is actually invoked. Do not cache authorization decisions inside links or retain a permission boolean from a prior response.

## 18. Common pitfalls when testing security links

**Assuming hiding links is enough security.** Send direct requests to the endpoint to verify the server rejects unauthorized callers.

**Testing only roles and ignoring ownership.** Two users with the same role can have different permissions on individual resources.

**Testing only ownership and ignoring tenant.** Check both the principal's tenant and the resource's tenant.

**Not testing business state.** An owner cannot necessarily cancel an order in every state.

**Testing POST without a CSRF token.** Add .with(csrf()) when the goal is to test method authorization.

**Using @WithMockUser for complex custom principals.** Use @WithUserDetails or a custom security context to populate accurate claims and tenant context.

**Checking only that the link exists.** Verify the exact relation, href, and method/template metadata if the API advertises affordances.

**Letting assembler and controller policies diverge.** Share a single policy service and still re-check at execution time.

**Not testing permissions revoked between requests.** Send requests to a previously retrieved link after permissions or state change.

**Treating link hiding as read-access control.** Authorization for representations and authorization for operations are two separate decisions.

## 19. Practice exercise and completion criteria

Implement security links for the order-cancellation operation:

1. Create an OrderAuthorization policy checking principal, owner, tenant, and order status.
2. Use the policy to add the cancel relation to representations only when permitted.
3. Protect the POST endpoint with @PreAuthorize and enable @EnableMethodSecurity.
4. Write a test verifying the order owner sees the link when the order is PENDING.
5. Write a test verifying a user with the same role who does not own the order does not see the link.
6. Write a test verifying an administrator sees the link within an allowed tenant.
7. Write a test verifying the order owner does not see the link when the order is SHIPPED or DELIVERED.
8. Send a direct POST from an unauthorized user with a valid CSRF token and assert 403.
9. Assert the service is not invoked and data remains unchanged when authorization fails.
10. Test anonymous callers according to the API's resource read policy.
11. Change the role or state after GETting the link and confirm the stale POST request is rejected.
12. If the API advertises affordances/HAL-FORMS, verify method and input metadata appear only for authorized users.

You know how to test security links when you can confirm links are advertised accurately by role, ownership, tenant, and state, while also proving the endpoint rejects unauthorized requests even when clients construct URIs themselves. Representations reflect the user's current capabilities, whereas the server is responsible for enforcing authorization and validating state transitions at execution time.

## Official references

- [Spring Security – Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html)
- [Spring Security – Testing](https://docs.spring.io/spring-security/reference/servlet/test/index.html)
- [Spring Security – MockMvc Support](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html)
- [Spring HATEOAS – Affordances](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal-forms)
