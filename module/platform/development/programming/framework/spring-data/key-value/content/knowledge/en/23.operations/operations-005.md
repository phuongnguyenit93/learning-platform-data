# Access Control and Authentication at the Application Boundary

In the **SPRING_DATA_KEY_VALUE** module, an application stores entities by keyspace and ID through `KeyValueTemplate`, repositories, and adapters. Spring Data KeyValue provides a data-access abstraction; it does not authenticate users on its own or decide which user may read, modify, or delete an entity. Those decisions belong to the application's security boundary and must be enforced before data is returned or changed.

A secure design must verify the caller's identity (authentication), check permission to perform an action (authorization), and verify ownership/tenant membership for each resource. Simply protecting URLs or using hard-to-guess IDs is not enough: a logged-in user can still access someone else's data if a service only calls `findById(id)` and returns the result without checking permissions.

## 1. Authentication and Authorization Are Two Different Things

These two concepts often go together but serve distinct purposes:

| Concept | Question | Example |
|---|---|---|
| Authentication | Who is the caller? | A valid token representing user `u-100` |
| Authorization | What is the caller allowed to do? | The user has authority `customer:read` |
| Ownership/tenant check | Which specific records may the caller access? | A user belonging to tenant `t-01` may only read customers of `t-01` |

Successful authentication does not mean every operation is permitted. A user may log in validly yet lack permission to delete data, or only be allowed to read entities belonging to their own tenant.

The processing flow should include these steps:

```mermaid
flowchart TD
    A[HTTP request] --> B[Authentication filter]
    B -->|Invalid| X[401 Unauthorized]
    B -->|Authenticated| C[Authorization rule]
    C -->|Missing permission| Y[403 Forbidden]
    C -->|Authorized for action| D[Controller / Service]
    D --> E[Check tenant and ownership]
    E -->|Access denied| Z[404 or 403 per policy]
    E -->|Allowed| F[Repository / KeyValueTemplate]
    F --> G[Response]
```

For REST APIs, `401` is typically returned when unauthenticated or credentials are invalid, and `403` when authenticated but lacking permission. When a resource belongs to another tenant, `404` may be returned so the existence of the ID is not leaked; choose a consistent policy.

## 2. Keyspaces and Repositories Are Not Authorization Boundaries

`@KeySpace("customers")` defines a logical namespace for an entity. It helps Spring Data organize data, but it does not automatically restrict which users may access that keyspace.

Example:

```java
@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String tenantId;
    private String name;
    private String email;
}
```

`CustomerRepository.findById(id)` only expresses looking up an entity by ID. It does not know which tenant the current user belongs to. If a controller returns the repository result directly, a user can probe IDs from another tenant and trigger IDOR/BOLA (Insecure Direct Object Reference / Broken Object Level Authorization) access vulnerabilities.

Do not treat the following as authorization:

- IDs being hard-to-guess UUIDs.
- Keyspace names not appearing in URLs.
- Repository interfaces being injected only in certain services.
- The frontend hiding edit/delete buttons.
- The client sending `tenantId` and asserting that value is correct.

Permissions must be checked on the server based on authenticated identity and business rules.

## 3. Placing Security Boundaries at HTTP and Service Layers

Spring Security commonly protects HTTP requests in `SecurityFilterChain`. This is the right layer to require callers to authenticate and restrict endpoints by scope/role.

However, a service can be invoked from another controller, a scheduler, a message consumer, or an internal bean. Therefore, critical authorization rules should also be guarded at the service method or in a shared authorization component.

A clean division of responsibilities:

- **Security filter:** authenticates credentials and enforces endpoint access rules.
- **Controller:** receives the request, extracts the authenticated principal, and passes required data to the service.
- **Service:** checks action permissions, tenant, and ownership; orchestrates business logic.
- **Repository/Template:** accesses data after the service has determined the valid scope.
- **Adapter:** performs storage operations; should not be treated as the sole place enforcing user permissions.

If an application allows multiple modules to call repositories directly, establish architectural conventions so access paths do not bypass permission-checking services. You can restrict repository package visibility, expose application ports, or enforce method security at the service layer.

## 4. Configuring Spring Security for Bearer-Token APIs

The following example assumes the application acts as an OAuth2 Resource Server accepting JWTs issued by a trusted identity provider. Spring Security verifies the signature, issuer, and token conditions per configuration before creating an `Authentication`.

```java
@Configuration
@EnableWebSecurity
public class SecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
                .authorizeHttpRequests(authorize -> authorize
                        .requestMatchers("/actuator/health").permitAll()
                        .requestMatchers(HttpMethod.GET, "/api/customers/**")
                            .hasAuthority("SCOPE_customer.read")
                        .requestMatchers(HttpMethod.POST, "/api/customers/**")
                            .hasAuthority("SCOPE_customer.write")
                        .requestMatchers(HttpMethod.PUT, "/api/customers/**")
                            .hasAuthority("SCOPE_customer.write")
                        .requestMatchers(HttpMethod.DELETE, "/api/customers/**")
                            .hasAuthority("SCOPE_customer.delete")
                        .anyRequest().authenticated()
                )
                .oauth2ResourceServer(oauth2 -> oauth2.jwt(Customizer.withDefaults()))
                .build();
    }
}
```

With the default resource server configuration, scopes in a JWT are typically mapped to authorities prefixed with `SCOPE_`, such as `customer.read` becoming `SCOPE_customer.read`. If the identity provider uses different claims or conventions, configure an appropriate `JwtAuthenticationConverter`.

This example shows authorization by HTTP method and endpoint. In a real application, determine which endpoints are public, which require authentication, and which scopes are allowed for each operation. Do not use `permitAll()` on business-data endpoints just to make frontend calls easier.

## 5. CSRF, CORS, and Sessions Must Match the Client Model

Do not disable CSRF mechanically simply because the application has a REST API:

- If the API uses a bearer token in the `Authorization` header and does not rely on browser cookies automatically sending credentials, you can design it as stateless and configure CSRF accordingly.
- If authentication relies on a session cookie or cookies automatically sent by the browser, CSRF remains a concern to address.
- CORS only defines which browser origins are allowed to call the API; CORS does not authenticate users and does not replace authorization.

For stateless APIs using bearer tokens, configuration can add `SessionCreationPolicy.STATELESS`. Only disable CSRF after confirming credentials are never sent automatically by browsers via cookies and the application's authentication flows are fully understood.

## 6. Extracting Identity from the Authenticated Principal

When using a JWT resource server, a controller can receive the `Jwt` verified by Spring Security:

```java
@RestController
@RequestMapping("/api/customers")
public class CustomerController {

    private final CustomerService customerService;

    public CustomerController(CustomerService customerService) {
        this.customerService = customerService;
    }

    @GetMapping("/{id}")
    public CustomerResponse get(
            @PathVariable String id,
            @AuthenticationPrincipal Jwt jwt) {

        String tenantId = jwt.getClaimAsString("tenant_id");
        Customer customer = customerService.getForTenant(id, tenantId);
        return CustomerResponse.from(customer);
    }
}
```

`tenant_id` here is an example claim issued and signed in the JWT by the identity provider. The application must verify issuer, audience, signature, and token expiration; do not trust a claim merely because it is present in the request.

Do not take a trusted tenant from query parameters, request bodies, or arbitrary client-supplied headers. If an API accepts a tenant ID for an admin to act on behalf of another tenant, require an explicit administrative permission and full auditing.

## 7. Checking Ownership in the Service

The service must compare the tenant from the principal against the tenant stored on the entity before returning or updating data:

```java
@Service
public class CustomerService {

    private final CustomerRepository repository;

    public CustomerService(CustomerRepository repository) {
        this.repository = repository;
    }

    public Customer getForTenant(String id, String tenantId) {
        if (tenantId == null || tenantId.isBlank()) {
            throw new AccessDeniedException("Missing tenant context");
        }

        Customer customer = repository.findById(id)
                .orElseThrow(() -> new CustomerNotFoundException(id));

        if (!tenantId.equals(customer.getTenantId())) {
            // Can use the same not-found response to avoid leaking another tenant's ID.
            throw new CustomerNotFoundException(id);
        }

        return customer;
    }
}
```

This example checks ownership after loading the entity. For large backends, prefer filtering by tenant directly in the query if the adapter supports it, so out-of-scope data is not read unnecessarily. Whichever approach is chosen, the server must determine the tenant from the authenticated principal.

When checking permission to update, perform the ownership check before mutating the entity and before calling `save`. Do not rely on whether an ID is guessable.

## 8. Scoping List Queries by Tenant

Checking ownership on a single record is not enough. Listing, counting, searching, exporting, and pagination operations must also be scoped by tenant.

The repository can declare methods on the tenant property:

```java
public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {

    Iterable<Customer> findByTenantId(String tenantId);

    Iterable<Customer> findByTenantIdAndStatus(
            String tenantId, String status);
}
```

The service accepts the tenant only from the principal:

```java
public Iterable<Customer> listForTenant(String tenantId) {
    return repository.findByTenantId(tenantId);
}
```

The controller extracts the tenant from the JWT as in the earlier example, then calls the service. With the KeyValue Map adapter, querying by property may require scanning the keyspace; that impacts performance, but it is not a reason to drop the tenant filter.

Apply the same principle to:

- `count` and per-tenant statistics.
- `findBy...` and all derived queries.
- `Sort`, `Pageable`, and export queries.
- `existsById`, updates, and deletes.
- Bulk updates or `deleteAll`.

Never fetch a global page and filter by tenant on the client or after pagination. Doing so can leak data, produce incorrect total counts, and yield pages missing records.

## 9. Protecting Service Methods with @PreAuthorize

You can enable method security to check authorities directly on services:

```java
@Configuration
@EnableMethodSecurity
public class MethodSecurityConfiguration {
}
```

Then annotate methods:

```java
@Service
public class CustomerService {

    @PreAuthorize("hasAuthority('SCOPE_customer.read')")
    public Customer getForTenant(String id, String tenantId) {
        // Find entity and verify tenant ownership
    }

    @PreAuthorize("hasAuthority('SCOPE_customer.write')")
    public Customer updateForTenant(
            String id, String tenantId, UpdateCustomerCommand command) {
        // Check ownership, validate, and update
    }

    @PreAuthorize("hasAuthority('SCOPE_customer.delete')")
    public void deleteForTenant(String id, String tenantId) {
        // Check ownership before deleting
    }
}
```

`@PreAuthorize` checks action permission; it does not automatically verify which tenant an entity belongs to. Ownership must still be verified inside the method or by an authorization component invoked from the method.

Method security works via Spring AOP proxies. Internal calls within the same object (self-invocation) can bypass the proxy and thus fail to trigger the interceptor as expected. Structure secured methods in beans invoked through proxies, or perform explicit permission checks in the business flow.

## 10. Distinguishing Role and Authority/Scope

Roles typically group users by broad responsibilities; authorities or scopes express more granular permissions.

| Example | Meaning |
|---|---|
| `ROLE_ADMIN` | Administrative role |
| `ROLE_SUPPORT` | Support role |
| `SCOPE_customer.read` | Allowed to read customers |
| `SCOPE_customer.write` | Allowed to create/update customers |
| `SCOPE_customer.delete` | Allowed to delete customers |

Do not grant admin permissions just to make a service method work. Apply least privilege: each principal receives only the permissions needed for its task. For sensitive operations, you may require additional tenant-specific permissions or resource-attribute policies.

## 11. Checking Permissions Before Writing and Deleting

Every data-mutating operation must verify both action permission and permission on the specific entity.

Update example:

```java
@PreAuthorize("hasAuthority('SCOPE_customer.write')")
public Customer updateForTenant(
        String id, String tenantId, UpdateCustomerCommand command) {

    Customer customer = repository.findById(id)
            .orElseThrow(() -> new CustomerNotFoundException(id));

    if (!tenantId.equals(customer.getTenantId())) {
        throw new CustomerNotFoundException(id);
    }

    customer.rename(command.name());
    return repository.save(customer);
}
```

Delete example:

```java
@PreAuthorize("hasAuthority('SCOPE_customer.delete')")
public void deleteForTenant(String id, String tenantId) {
    Customer customer = repository.findById(id)
            .orElseThrow(() -> new CustomerNotFoundException(id));

    if (!tenantId.equals(customer.getTenantId())) {
        throw new CustomerNotFoundException(id);
    }

    repository.delete(customer);
}
```

Do not take `tenantId` from the update command body to decide ownership. If a command allows changing the tenant, that must be a separate administrative operation, strictly controlled and audited.

## 12. Avoiding Mass Assignment and Sensitive Field Updates

Never bind a request body directly into an entity and save it:

```java
// Avoid: client can also send tenantId, role, or internal fields
Customer customer = objectMapper.readValue(body, Customer.class);
repository.save(customer);
```

Use a DTO/command containing only the fields the caller is permitted to change:

```java
public record UpdateCustomerCommand(String name, String email) {
}
```

The service loads the existing entity, checks ownership, and then updates only the allowed fields. Fields such as `id`, `tenantId`, `createdBy`, permissions, moderation state, or audit metadata must be managed on the server according to business rules.

## 13. Protecting Data When Using KeyValueTemplate Directly

`KeyValueTemplate` allows direct operations on entities/keyspaces. Using the template does not automatically apply authorization rules written elsewhere in services.

If a service calls directly:

```java
Customer customer = keyValueTemplate.findById(
        id, Customer.class);
```

then the caller must ensure authentication and tenant/ownership checks are performed before returning or modifying the result. Avoid letting controllers or arbitrary business components inject `KeyValueTemplate` and access any keyspace when avoidable.

A good structure keeps templates/repositories inside persistence adapters or infrastructure packages and exposes controlled application services/ports for use cases. However, package visibility is only a code-organization measure; it does not replace runtime security checks.

## 14. Keyspaces, Tenants, and Partitioning Strategies

A keyspace typically represents an entity type, such as `customers` or `orders`. In multi-tenant applications, you can store `tenantId` as an entity property and enforce tenant filtering on every business query.

Do not assume `@KeySpace` can change dynamically per tenant or that each tenant automatically gets its own separate Map. How keyspaces map depends on metadata and the adapter. If designing physical namespaces per tenant, ensure the adapter supports it, physical keys do not collide, and every operation uses a server-determined namespace.

With the Map adapter, data resides in the same process and keyspaces are not security boundaries. Users must never be allowed to choose arbitrary keyspace names to read data. Keyspaces must be determined from entity types and application-controlled mappings.

## 15. Protecting Administrative Operations and Actuator

Administrative endpoints can broadly affect data:

- Clearing an entire keyspace.
- Importing or seeding data.
- Exporting tenant data.
- Changing adapter configuration.
- Viewing health, metrics, or system information.

Do not leave these endpoints public simply because they are outside the main API. Restrict them using dedicated roles/authorities, network policies, and appropriate operational permissions. Expose only the actuator endpoints truly needed; public health checks should reveal minimal information, while `env`, `beans`, `configprops`, `heapdump`, and sensitive endpoints should be strictly protected or disabled.

Seeders running automatically on startup must also be restricted by profile/property; do not turn admin endpoints into uncontrolled ways to trigger seeders. Bulk import/delete operations should have auditing and appropriate business confirmation.

## 16. Managing Credentials, Passwords, and Secrets

If the application manages passwords itself, never store plaintext in KeyValue entities. Use an appropriate `PasswordEncoder` to store a one-way hash:

```java
@Bean
PasswordEncoder passwordEncoder() {
    return new BCryptPasswordEncoder();
}
```

Example when creating credentials:

```java
String passwordHash = passwordEncoder.encode(rawPassword);
userRepository.save(new UserAccount(userId, passwordHash));
```

Do not log passwords, access tokens, refresh tokens, or secrets. If the application uses an external identity provider, prefer storing identifiers and necessary metadata rather than copying user passwords into the KeyValue store.

Backend credentials, JWT signing keys, and connection secrets must be supplied via a secret manager or protected environment configuration. Never hardcode secrets in source code, seed files, or logs.

## 17. Protecting Sensitive Data and Logs

Authorization determines who can access data; it does not replace protecting data at rest or in transit.

- Use TLS for client and backend connections where appropriate.
- Evaluate backend encryption at rest; an in-heap Map does not automatically encrypt entities.
- Return only necessary fields through response DTOs; avoid serializing full entities.
- Do not log payloads containing emails, phone numbers, tokens, or confidential information without justification and safeguards.
- Restrict read permissions on heap dumps, log files, and backups because they may contain in-memory data.
- Maintain data retention and deletion policies according to business requirements.

If using the Map adapter, data resides in the heap and can appear in heap dumps or crash dumps. Restrict access to these operational artifacts.

## 18. Handling Asynchronous Access

Spring Security typically stores `SecurityContext` bound to the executing thread. When offloading work to an executor or `@Async`, do not assume the context propagates automatically under every configuration.

For background tasks, consider:

1. Explicitly passing actor ID, tenant ID, and correlation ID as task inputs.
2. Defining whether the task runs under the originating user's permissions or a service account.
3. If `SecurityContext` propagation is needed, using Spring Security's appropriate executor/context propagation mechanisms.
4. Never storing raw tokens in queues or logs.
5. Re-checking permissions if the task is delayed and permissions may have changed.

A system task should not impersonate a high-privilege user. Use a least-privilege service identity and audit the task's originating source.

## 19. Testing Authentication and Authorization

Security testing must verify both valid users and unauthorized access cases:

| Case | Expected outcome |
|---|---|
| No credentials | Protected API returns 401 |
| Invalid/expired token | Business service is not invoked |
| Authenticated but missing scope | Returns 403 |
| Has read scope, matching tenant | Can read entity belonging to tenant |
| Has read scope, different tenant | Does not receive another tenant's data |
| Has write scope, different tenant | Cannot update out-of-scope entity |
| Has delete scope, different tenant | Cannot delete out-of-scope entity |
| Attempts to modify `tenantId` in request | Tenant value is not altered unexpectedly |
| List/count/page queries | Contain only current tenant's data |
| Service called from internal path | Method security and ownership are still enforced |

In service tests, pass an explicit tenant ID and verify the repository is not called when permissions are missing or ownership is invalid. In web integration tests, use `spring-security-test` to simulate a user or JWT with the appropriate authorities and tenant claim.

Example using MockMvc with JWT test support:

```java
mockMvc.perform(get("/api/customers/c-01")
        .with(jwt()
                .jwt(token -> token.claim("tenant_id", "tenant-a"))
                .authorities(new SimpleGrantedAuthority("SCOPE_customer.read"))))
    .andExpect(status().isOk());
```

Add a test with the same ID but `tenant_id` claim set to `tenant-b` to confirm `tenant-a`'s data is not returned. This test is especially important for detecting IDOR/BOLA.

Do not test only controllers. Test service method security, query scoping, bulk operations, and access paths using `KeyValueTemplate` directly.

## 20. Common Security Design Mistakes

| Mistake | Risk | Remediation |
|---|---|---|
| Checking only that user is logged in | Users can perform actions beyond their authority | Check action-level authority/scope |
| Only hiding buttons in the frontend | API can still be called directly | Enforce on the server |
| Finding by ID and returning immediately | IDOR/BOLA | Check tenant/ownership before returning |
| Trusting `tenantId` from request | Client spoofs tenant | Read from authenticated principal/claim |
| Filtering tenant only on current page | Leaks counts or other pages' data | Scope query before sort/pagination/count |
| Treating keyspace as a security boundary | Keyspaces do not check principals | Enforce authorization at service/API |
| Injecting template everywhere | Can bypass service policies | Keep persistence APIs in adapters/infrastructure |
| Binding requests directly to entities | Mass assignment of sensitive fields | Use DTO allowlists and controlled updates |
| Using admin role for all services | Over-broad permissions | Least privilege by scope/authority |
| Disabling CSRF without analysis | Cookie-authenticated requests can be forged | Configure according to credential model |
| Leaving actuator unrestricted | Exposes config, beans, or operational data | Restrict endpoints, network, and authorities |
| Not testing cross-tenant access | Authorization bugs reach production | Integration test IDOR/BOLA and list/count/page |

## 21. Checklist for Securing Spring Data KeyValue Applications

| Question | What to verify |
|---|---|
| Where are credentials authenticated? | Clear security filter/resource server or identity integration |
| Are tokens fully validated? | Signature, issuer, audience, expiry, and authority mapping |
| Do endpoints have proper scopes? | GET/POST/PUT/DELETE authorized individually |
| Does the service protect sensitive methods? | Method security or authorization component |
| Where does tenant come from? | Trusted principal/claim, not arbitrary request input |
| Do entities have ownership checks? | Before reading/returning, updating, or deleting |
| Are list/count/page tenant-scoped? | Filtered at query/service before pagination |
| Are there direct template access paths? | Do not bypass service policies |
| Do DTOs have field allowlists? | No mass assignment of `tenantId`, role, or audit fields |
| Are admin/actuator endpoints protected? | Least privilege and network restrictions |
| Are secrets/passwords safe? | Hashed passwords, secret manager, no token logging |
| Is sensitive data protected? | TLS, backend encryption, response DTOs, and log policies |
| Do async tasks preserve the right actor? | Context propagation or explicit service identity |
| Are there IDOR/BOLA tests? | Same ID across different tenant is rejected |

Spring Data KeyValue provides data access by entity, keyspace, and ID; it does not replace authentication or authorization. Authenticate callers at the security boundary, check action authorities, and verify tenant/ownership in services before returning or modifying entities. Keyspaces, UUIDs, and frontend UI are not authorization mechanisms. With the Map adapter, remember that data lives in the process heap and the adapter does not isolate tenants automatically; every query, count, pagination, update, and delete must be scoped to the authenticated principal. Testing cross-tenant access cases is essential before putting the application into operation.
