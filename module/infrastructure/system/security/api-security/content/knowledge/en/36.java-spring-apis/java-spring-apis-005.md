# Jackson Polymorphic Type Allowlisting

Polymorphic deserialization allows Jackson to instantiate one of multiple subtypes based on a discriminator in JSON. This is useful when an API accepts several command or event variants sharing a common structure—for example, `email` and `sms` both being types of notification requests. However, if clients can choose arbitrary classes to instantiate, a payload can manipulate the object graph in unexpected ways and expand the attack surface.

For Java/Spring APIs, treat type metadata in requests as untrusted data. Only allow subtypes explicitly published in the contract, use stable logical type IDs, and use dedicated DTOs per use case. Avoid enabling global default typing or letting JSON specify Java class names. Type allowlisting limits which object types Jackson can instantiate; it does not replace authentication, function authorization, object authorization, validation, or side-effect controls.

## 1. What Is Polymorphic Deserialization?

Suppose a notification endpoint accepts two request shapes:

```json
{
  "kind": "email",
  "to": "user@example.test",
  "subject": "Invoice ready",
  "body": "Your invoice is ready."
}
```

```json
{
  "kind": "sms",
  "phoneNumber": "+12025550123",
  "message": "Your invoice is ready."
}
```

The two payloads have different structures yet belong to the same `NotificationCommand` contract. Jackson needs to know which subtype each payload corresponds to in order to instantiate the right Java object. The `kind` field is the discriminator: a logical value defined by the API, such as `email` or `sms`.

Polymorphism is commonly used for:

- Event envelopes carrying multiple event types.
- Command APIs supporting multiple operation types defined in a contract.
- Notifications, payment methods, or integration configurations with valid variants.
- Response models with multiple subtypes when serializing to JSON.

Enable polymorphism only when the API genuinely needs multiple variants. If an endpoint accepts only a single data shape, a concrete DTO is simpler and easier to control.

## 2. Risks When Clients Control Instantiated Classes

Jackson can read type metadata to decide which subtype to instantiate. A dangerous configuration is allowing clients to send Java class names or enabling broad default typing on an `ObjectMapper` used to parse external requests.

Example payload that must never be accepted:

```json
{
  "@class": "some.package.InternalImplementation",
  "value": "untrusted"
}
```

If the deserializer is configured to allow arbitrary classes, a payload can request instantiation of objects outside the contract. Depending on the class, libraries on the classpath, and the object graph, instantiation/deserialization can trigger setters, constructors, callbacks, or data-dependent behavior. Even without a code-execution gadget chain, attackers can still instantiate unexpected objects, bypass validation, or inflate processing costs.

Configurations to avoid for untrusted input:

- `JsonTypeInfo.Id.CLASS`: type ID is the fully-qualified class name.
- `JsonTypeInfo.Id.MINIMAL_CLASS`: type ID remains tied to class names in shortened form.
- `ObjectMapper.activateDefaultTyping(...)` on mappers reading public API input without tight constraints.
- Deprecated `enableDefaultTyping(...)` APIs or equivalent configurations enabled globally.
- `Object`, `Serializable`, `Map<String, Object>`, or overly broad generic collections as target types for sensitive command data.
- Validators allowing an entire broad package or any subtype of a common base type without evaluating each class individually.

Not every polymorphic payload is inherently exploitable. Risk depends on the type resolver, the subtype list, the classes reachable for instantiation, and how the application uses the object after deserialization. Still, public APIs should never let clients dictate Java class names to instantiate.

## 3. Using Logical Type IDs with `JsonTypeInfo.Id.NAME`

For APIs accepting JSON from clients, the clean approach is declaring the valid subtype set with `@JsonSubTypes` and using `JsonTypeInfo.Id.NAME`. JSON contains only logical names defined by the contract—never Java class or package names.

```java
import com.fasterxml.jackson.annotation.JsonSubTypes;
import com.fasterxml.jackson.annotation.JsonTypeInfo;

@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "kind")
@JsonSubTypes({
        @JsonSubTypes.Type(value = EmailCommand.class, name = "email"),
        @JsonSubTypes.Type(value = SmsCommand.class, name = "sms")
})
public interface NotificationCommand {
}
```

The subtypes are concrete DTOs:

```java
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record EmailCommand(
        @NotBlank @Email @Size(max = 254) String to,
        @NotBlank @Size(max = 160) String subject,
        @NotBlank @Size(max = 10_000) String body
) implements NotificationCommand {
}

public record SmsCommand(
        @NotBlank @Size(max = 30) String phoneNumber,
        @NotBlank @Size(max = 1_000) String message
) implements NotificationCommand {
}
```

With this configuration, JSON uses `"kind":"email"` or `"kind":"sms"`. Jackson can resolve only the logical IDs registered for the base type. A class name like `some.package.InternalImplementation` does not become a valid subtype simply because a client submits it in `kind`.

`Id.NAME` is the safer option for public contracts, though you should still inspect the effective subtype registry. Other modules, mix-ins, or `registerSubtypes(...)` calls can register additional subtypes. Keep the registered list small, review every change, and never auto-scan whole packages to register every class.

## 4. Do Not Use Java Class Names as API Contracts

Logical IDs like `email`, `sms`, `invoice-paid`, or `bank-transfer` decouple the external contract from internal implementation class names.

Benefits:

- Classes can be renamed or moved without forcing clients to change payloads.
- Clients do not learn internal packages, module layouts, or class names.
- It is straightforward to review which subtypes are allowed in each API.
- Logical IDs can be versioned per contract when schemas change incompatibly.
- No class-loading mechanism is driven by request data.

Do not derive type IDs via automatic conventions from class names if those conventions expose package names or cause newly added classes to be accepted automatically. Type IDs are part of the API contract and should be managed like enum values or operation names.

## 5. Unknown Types Must Be Rejected

If a request supplies a `kind` outside the allowlist, Jackson must raise a deserialization error. Never configure `defaultImpl` to a broad subtype just to keep legacy requests working.

Invalid payload example:

```json
{
  "kind": "admin-command",
  "operation": "grant-all"
}
```

Core rules:

- Keep `DeserializationFeature.FAIL_ON_INVALID_SUBTYPE` enabled.
- Do not use `defaultImpl` on sensitive commands/events unless the fallback is a safe type with a clear contract that cannot alter business semantics.
- Never silently coerce an unknown type into `Object`, `Map`, or a privileged subtype.
- Map type ID errors to `400 Bad Request` or the appropriate contract error; never return stack traces or classpath details to clients.
- Emit safe metrics/audit logs to detect stale clients or subtype probing without logging sensitive raw payloads.

Unknown properties and unknown subtypes are separate concerns. `FAIL_ON_INVALID_SUBTYPE` governs unresolvable subtypes; it does not decide how unknown fields inside a valid subtype are handled. Define the unknown-field policy explicitly per contract. For sensitive commands, strict schemas are easier to reason about than silently ignoring unexpected fields.

## 6. Configuring Jackson in Spring Boot

In Spring Boot applications, customize the Boot-managed mapper instead of creating a separate `ObjectMapper` per controller. This preserves framework-required modules and settings.

Example explicitly enforcing rejection of invalid subtypes:

```java
import com.fasterxml.jackson.databind.DeserializationFeature;
import org.springframework.boot.autoconfigure.jackson.Jackson2ObjectMapperBuilderCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class JacksonSecurityConfiguration {

    @Bean
    Jackson2ObjectMapperBuilderCustomizer strictSubtypeHandling() {
        return builder -> builder.featuresToEnable(
                DeserializationFeature.FAIL_ON_INVALID_SUBTYPE);
    }
}
```

This example only makes the unknown-subtype policy explicit. It does not automatically build an allowlist for arbitrary classes; allowlisting comes from `Id.NAME` metadata and the explicit subtype registry. Inspect your application's actual configuration to ensure no other customizer or module enables broad default typing afterward.

Never call `activateDefaultTyping(...)` on mappers used for public requests. If a legacy internal format genuinely requires default typing, isolate that mapper from HTTP input mappers, restrict exact base types/subtypes with a narrow validator, avoid arbitrary `Object` targets, and write negative tests for off-list types. Having a `PolymorphicTypeValidator` does not automatically make a broad default-typing configuration safe.

## 7. Do Not Enable Global Default Typing Just for One DTO

Default typing can look convenient when an application wants Jackson to emit type metadata for many object types without annotating each base type. Yet when that mapper is shared with external requests, its broad scope makes it hard to know every type that could be instantiated.

Avoid these patterns on mappers reading HTTP requests:

```java
// Do not use for untrusted public API input.
objectMapper.activateDefaultTyping(
        permissiveValidator,
        ObjectMapper.DefaultTyping.NON_FINAL);
```

```java
// Do not enable legacy global default typing.
objectMapper.enableDefaultTyping();
```

Instead:

- Place polymorphic annotations on the specific base DTOs that need multiple subtypes.
- Declare every permitted subtype with a logical name.
- Use concrete DTO types for fields rather than `Object` or overly broad base types.
- Separate internal serialization mappers from request-parsing mappers when requirements truly differ.
- Audit every module, mix-in, and custom deserializer that could alter type resolution.

If the system needs to serialize internal caches/messages with type metadata, never reuse that configuration for public APIs simply because both use Jackson.

## 8. Allowlisting Must Apply at Every Polymorphic Boundary

Protecting a root base type does not make all nested fields safe. For instance, `NotificationCommand` might contain `Attachment`, `DeliveryOptions`, or `TemplateConfig` as additional polymorphic base types.

Inventory every polymorphic boundary:

- Request root type.
- Nested properties.
- Collection elements, map values, and generic wrappers.
- Event envelopes and their inner payloads.
- DTOs shared across REST, message queues, and file imports.
- Mix-ins or module-registered subtypes.

For each base type, define its exact subtype list and where its registry is maintained. Avoid a shared generic base type like `BaseObject` spanning unrelated domains. If a subtype is valid only on one endpoint, do not expose it automatically on every endpoint just because they share a superclass.

An envelope should type its payload concretely rather than using `Object`:

```java
public record EventEnvelope<T>(
        String eventId,
        String eventType,
        Instant occurredAt,
        T data
) {
}
```

At each consumer, bind `T` to a known event DTO. Avoid deserializing `data` into `Object` and letting downstream code guess classes or read client-supplied fields.

## 9. Do Not Use Polymorphic Types to Decide Permissions

An allowlist answers "which data types may the payload represent?". Authorization answers "which actions may the caller perform on which data?". Those decisions are independent.

For example, `RefundCommand` may be a valid contract subtype, yet not every user is allowed to issue refunds. The server must still:

1. Authenticate the principal or workload identity.
2. Check function permissions such as `payments:refund`.
3. Check permissions on the specific payment/order and tenant scope.
4. Check payment state, amount limits, approvals, and anti-duplication rules.
5. Execute side effects idempotently and record an audit log.

Never treat `instanceof AdminCommand` or a type ID of `admin` as proof that the user holds admin privileges. Clients pick any subtype in the allowlist; the server decides whether the caller may use that functionality.

## 10. Use Dedicated DTOs, Never Deserialize JPA Entities Directly

Do not accept domain/JPA entities as request types. Entities often carry nested relations, internal fields, persistence state, and methods outside the API contract. Polymorphic deserialization on entities can expand the object graph and enable mass assignment.

Use command DTOs instead:

```java
public record UpdateProfileCommand(
        @NotBlank @Size(max = 80) String displayName,
        @Email @Size(max = 254) String email
) {
}
```

Do not let clients supply `tenantId`, `ownerId`, `role`, `isAdmin`, `approved`, `createdAt`, or persistence relationships directly when those are server-managed fields. Obtain principal/tenant from the security context and map permitted updatable fields explicitly.

If a subtype contains sensitive fields, include them only in the DTO meant for that endpoint and permission level. Never reuse one kitchen-sink DTO containing every field and rely on services to ignore inappropriate ones.

## 11. Validation After Jackson Instantiates the Subtype

Type allowlisting does not replace Bean Validation. Once Jackson resolves the subtype, the application must validate the subtype's data:

- Required fields, formats, lengths, and ranges.
- Nested objects via `@Valid`.
- Collection sizes and element constraints.
- Published enum/value domains.
- Cross-field rules—for example, `to` and `templateId` cannot both be present if disallowed by the contract.
- Business invariants and object permissions at the service/domain layer.

Controller example:

```java
@RestController
@RequestMapping("/api/notifications")
@RequiredArgsConstructor
class NotificationController {
    private final NotificationService notificationService;

    @PostMapping
    @PreAuthorize("hasAuthority('SCOPE_notifications:send')")
    ResponseEntity<Void> send(
            @Valid @RequestBody NotificationCommand command,
            @AuthenticationPrincipal Jwt jwt) {

        notificationService.send(jwt.getSubject(), command);
        return ResponseEntity.accepted().build();
    }
}
```

`@Valid` triggers validation on the resolved runtime subtype. If a subtype holds nested DTOs, annotate nested properties with `@Valid` and place constraints on elements as needed. Controllers/services must still enforce object/tenant permissions and business state before sending notifications.

This `@PreAuthorize` example assumes method security is enabled with `@EnableMethodSecurity`. If the project uses only route-level rules in `SecurityFilterChain`, enforce scope checks in the filter chain and keep object/business authorization in the service.

Ordering note: the Spring Security filter chain can block authentication and route-level permissions before MVC reads the body. Method security such as `@PreAuthorize` wraps method execution after MVC has already bound parameters, meaning the body may already have been deserialized before method authorization runs. To reject callers lacking scopes earlier, configure route authorization in the filter chain; never allow polymorphic deserialization with side effects.

## 12. Never Allow Constructors, Setters, or Deserializers to Cause Side Effects

Deserialization turns data into objects—it is not the time to execute business operations. Subtype DTOs should be pure data objects:

- Constructors only assign and check local data.
- Setters never send emails, make HTTP calls, read files, or write to databases.
- Custom deserializers never invoke services or access the network.
- Never spawn processes, threads, or large resources from type metadata.
- Never query the dependency injection container or use reflection to look up beans from client-supplied values.

Only after deserialization and validation does the application service execute business logic—after authentication, authorization, tenant scoping, and business rules are verified. This separation prevents payloads from triggering side effects during parsing.

## 13. Parser and Payload Size Limits

Even with subtype allowlisting, payloads can still be oversized or deeply nested. Enforce limits across multiple layers:

- HTTP request body size at the gateway/container before reading the full body.
- Maximum nesting depth, string length, and number length where the Jackson version supports `StreamReadConstraints`.
- Collection sizes, map entries, and nested object counts per contract.
- Timeouts and concurrency limits on endpoints deserializing large payloads.
- Bounds on supported subtypes/fields, avoiding dynamic classpath scanning.
- File/multipart limits before parsing when payloads arrive in files.

`@Size` and Bean Validation execute after part of parsing has already occurred; they do not replace stream/parser limits. Test against your exact Jackson version, as APIs and default constraints can vary across versions.

## 14. Positive and Negative Tests with ObjectMapper

Unit tests should prove allowed subtypes deserialize into the expected classes and off-allowlist subtypes are rejected.

```java
class NotificationCommandDeserializationTest {
    private final ObjectMapper mapper = JsonMapper.builder()
            .enable(DeserializationFeature.FAIL_ON_INVALID_SUBTYPE)
            .build();

    @Test
    void acceptsRegisteredEmailSubtype() throws Exception {
        String json = """
                {
                  "kind": "email",
                  "to": "user@example.test",
                  "subject": "Ready",
                  "body": "Your invoice is ready."
                }
                """;

        NotificationCommand command = mapper.readValue(
                json, NotificationCommand.class);

        assertInstanceOf(EmailCommand.class, command);
    }

    @Test
    void rejectsUnknownSubtype() {
        String json = """
                {"kind":"admin-command","operation":"grant-all"}
                """;

        assertThrows(InvalidTypeIdException.class,
                () -> mapper.readValue(json, NotificationCommand.class));
    }

    @Test
    void doesNotResolveJavaClassNameAsLogicalType() {
        String json = """
                {"kind":"com.example.internal.AdminCommand"}
                """;

        assertThrows(InvalidTypeIdException.class,
                () -> mapper.readValue(json, NotificationCommand.class));
    }
}
```

This example assumes `NotificationCommand`, `EmailCommand`, and `SmsCommand` are declared as shown earlier and tests run with the same Jackson version/configuration as the application. If the project registers custom modules or mix-ins, inject the actual configured `ObjectMapper` rather than testing only a fresh default mapper.

## 15. Testing Through Spring MVC and Verifying Zero Side Effects

`ObjectMapper` unit tests alone do not prove Spring's HTTP message converter uses the same configuration. Add integration tests through the endpoint:

```java
@WebMvcTest(NotificationController.class)
@Import(JacksonSecurityConfiguration.class)
class NotificationControllerSecurityTest {
    @Autowired
    MockMvc mockMvc;

    @MockBean
    NotificationService notificationService;

    @Test
    void unknownSubtypeIsRejectedBeforeServiceInvocation() throws Exception {
        mockMvc.perform(post("/api/notifications")
                        .with(jwt().authorities(
                                new SimpleGrantedAuthority(
                                        "SCOPE_notifications:send")))
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {"kind":"internal-admin","operation":"grant-all"}
                                """))
                .andExpect(status().isBadRequest());

        verifyNoInteractions(notificationService);
    }
}
```

This is a skeleton example; add imports and test setup matching your project's Spring Security/Jackson version. The expected outcome is a `400` contract error, no service invocation, and zero side effects. If the application uses `@ControllerAdvice`, ensure exception mapping does not turn subtype errors into `500` or return stack traces.

Add route authorization tests verifying that callers missing required scopes are blocked before body processing. When using Spring Security Test's `jwt()`, it builds a mock principal without verifying real JWT signatures; real token authentication must be tested in a separate security integration layer.

## 16. Polymorphic Type Test Matrix

| Scenario | Expected Outcome |
|---|---|
| Valid logical ID (`email`) | Instantiates the exact registered subtype |
| Another valid logical ID (`sms`) | Instantiates the corresponding subtype |
| Unknown type ID | Rejected; no fallback to a broad type |
| Fully-qualified Java class name | Rejected because it is not a registered logical ID |
| `@class`/non-contract type property | Never interpreted as an arbitrary class |
| Missing discriminator | Rejected when contract requires explicit subtype |
| Wrongly typed discriminator | Rejected during validation/deserialization |
| Off-allowlist nested polymorphic type | Rejected at the nested boundary |
| Unexpected subtype added via module/mix-in | Test detects registry expansion and fails |
| Unknown field inside a valid subtype | Handled per published strict schema policy |
| Sensitive fields like `tenantId` or `isAdmin` | Never bound to server-managed state |
| Caller missing function permission | Blocked; no service action executed |
| Caller has permission but wrong object/tenant | Rejected by object authorization |
| Oversized payload or deep nesting | Bounded before resource exhaustion |
| Subtype constructor/deserializer with side effects | Design/tests ensure zero side effects during parsing |

## 17. When Is `PolymorphicTypeValidator` Needed?

`PolymorphicTypeValidator` is used when Jackson must decide which types are allowed under certain polymorphic or default-typing configurations. For public JSON APIs, explicit `Id.NAME` with a narrow subtype registry is usually easier to review and avoids enabling global default typing altogether.

If you must support a legacy format carrying class-based type metadata:

- Isolate the legacy `ObjectMapper` from mappers reading public HTTP requests.
- Restrict to specific base types and allow only explicitly inventoried exact subtype classes.
- Deny all off-allowlist classes; avoid rules permitting whole packages or arbitrary subtypes.
- Never allow payloads to select class loaders, modules, or packages.
- Bound object graphs, nesting, byte sizes, and collection lengths.
- Audit every allowlisted class to ensure no dangerous constructors, setters, or deserialization hooks exist.
- Pin the Jackson version, track advisories, and write negative tests for off-list types.

Never use `allowIfSubType("com.example.")` or broad package rules as a default solution. Packages can gain new classes later without passing security review. Exact-class allowlists are narrower, yet still require reviewing each class and base type.

## 18. Versioning and Compatibility of Logical Type IDs

Logical type IDs are part of the public contract. When evolving schemas:

- Keep legacy IDs for a compatibility window while clients still send them.
- Add new IDs deliberately; never automatically map unknown types to the closest subtype.
- When migrating, map old aliases to current subtypes via an explicit, tested registry.
- Never reuse a retired ID for a different business meaning.
- Monitor clients/versions still sending deprecated type IDs without logging tokens or sensitive payloads.
- Remove old IDs after sunset deadlines once live traffic confirms migration.

A subtype allowlisted today must not silently inherit new access rights or capabilities later just because its implementation class grows. Review field, handler, and side-effect changes as API/security contract changes.

## 19. Implementation Checklist

- [ ] Polymorphic deserialization is enabled only where the contract genuinely requires multiple subtypes.
- [ ] Public APIs use `JsonTypeInfo.Id.NAME` with stable logical type IDs.
- [ ] `@JsonSubTypes` or an equivalent registry explicitly lists each valid subtype.
- [ ] `Id.CLASS`, `Id.MINIMAL_CLASS`, and broad default typing are never used for untrusted requests.
- [ ] Broad `defaultImpl` fallbacks are not used to mask unknown subtypes.
- [ ] `FAIL_ON_INVALID_SUBTYPE` remains enabled and errors map to safe responses.
- [ ] Modules, mix-ins, custom deserializers, and `registerSubtypes` calls are audited for registry expansion.
- [ ] Every nested polymorphic base type maintains its own allowlist.
- [ ] Dedicated DTOs are used; JPA/domain entities or arbitrary `Object` targets are never deserialized directly.
- [ ] Constructors, setters, and deserializers have zero side effects and invoke no dependencies.
- [ ] Bean Validation executes on the resolved subtype; nested objects use `@Valid` and size bounds.
- [ ] Authentication/route authorization, function permissions, object permissions, and tenant scoping are checked independently.
- [ ] HTTP body/parser limits apply before parsing; graph/depth/collection limits are configured.
- [ ] Unit tests cover `ObjectMapper` and integration tests cover the real Spring message converter.
- [ ] Tests cover unknown IDs, class-name payloads, nested types, registry drift, validation, authorization, and side effects.
- [ ] Legacy default typing (if unavoidable) uses an isolated mapper, narrow validator, and version-specific tests.

## Conclusion

Jackson polymorphic deserialization should instantiate only the subtypes explicitly published by the API. Using `JsonTypeInfo.Id.NAME` with a clear list of logical IDs decouples the contract from Java class names and prevents payloads from selecting arbitrary classes. Never enable global default typing for public requests; guard every nested polymorphic boundary, use pure DTOs, reject unknown types, bound parser resources, and test with the exact production `ObjectMapper` and Spring message converter. After deserialization, the application must still enforce validation, authentication, function/object authorization, tenant isolation, and business checks before performing any side effects.
