# Personal Data Examples in Java Applications

> **Chapter:** Personal Data  
> **Scope:** Identifying and protecting personal data in Java code, APIs, databases, logs, analytics systems, and integrations; applying purpose limitation, minimization, transparent notice, subject rights, Privacy by Design, sharing governance, retention, deletion, and privacy impact assessments.

## Learning Objectives

After this lesson, learners can:

1. Identify **direct, indirect, inferred, and pseudonymized personal data** in a Java application.
2. Locate where data appears outside database entities: HTTP requests, JSON responses, logs, exceptions, caches, queues, backups, and third-party SDKs.
3. Design a personal data processing flow for a specified purpose using DTOs, field allowlists, and access controls.
4. Understand practical measures to prevent inadvertent disclosure via logs, serialization, behavioral analytics, and partner sharing.
5. Describe how to enforce retention limits, access/rectification/erasure requests, and privacy impact assessments for Java features.

## 1. Personal Data in Java Is Not Just `name` or `email`

In a software system, **personal data** is information relating to an identified or identifiable individual, even when identification requires combining multiple data items or sources. Exact scope depends on applicable regulations and context; engineering teams should never scan solely for `firstName`, `phone`, `citizenId` and assume all remaining fields are harmless.

An internal identifier can become personal data because the system holds a table mapping that ID to an account. IP addresses, device IDs, cookie IDs, and locations can link to a person in certain contexts. Aggregated data also requires checking whether an individual can be deduced when statistical groups are too small.

### 1.1. Practical examples

| Value Appearing in App | Example in Java or JSON | Why Review for Privacy? |
| --- | --- | --- |
| Full name | `fullName = "Nguyễn Văn A"` | Direct identification or contextual combination |
| Email | `email = "a@example.test"` | Personal contact, login handle, cross-source join key |
| Phone | `phoneNumber = "+84..."` | Direct contact, prone to misuse or phishing |
| Date of birth | `dateOfBirth = LocalDate.of(...)` | Can assist identification, infer age, personal traits |
| Shipping address | `shippingAddress` | Reveals residence or frequented location |
| Location coordinates | `latitude`, `longitude` | Can expose routines, sensitive places, travel schedules |
| Account ID | `customerId = UUID` | Remains linkable to a person through mapping systems |
| Order ID | `orderId` | Data relating to a person if order owner can be looked up |
| IP and user agent | `request.getRemoteAddr()`, `User-Agent` header | Can link devices, sessions, relative location |
| Device or cookie ID | `deviceId`, `sessionId` | Recognizes or tracks behavior over time |
| Transaction history | `List<Order>` | Exposes preferences, habits, status, or relationships |
| Health information | `medicalCondition`, `prescription` | May carry higher sensitivity and protection requirements |
| ID document number | `identityDocumentNumber` | Risk of impersonation and identity abuse |
| Assessment/inference score | `riskScore`, `predictedIncome` | Inferred info about a person, can influence decisions |
| Hashed email | `sha256(normalizedEmail)` | Often still guessable, matchable, or linkable; not anonymous by default |

**Key distinctions:**

- **Direct identifiers:** email, phone number, ID document number when tied to a specific person.
- **Indirect identifiers:** account UUID, cookie ID, IP, order ID, location-and-time combinations.
- **Inferred data:** internal credit score, workplace inferred from GPS, behavioral segments; not directly declared by the user yet still relating to them.
- **Pseudonymized data:** identifying info replaced with a code, yet parties holding keys/mapping tables or combinable data can re-link to the subject. Therefore generally continues to require personal data safeguards.
- **Anonymized data:** processed so individuals are no longer identifiable by means reasonably likely to be used in the corresponding context. Deleting names or hashing emails is **insufficient** to conclude anonymization.

Note that example values in this lesson are illustrative and do not represent real people.

## 2. Where Does Personal Data Reside in a Java Application?

A typical **Spring Boot** application has many points that collect, process, and propagate data:

```mermaid
flowchart LR
    U[User] -->|Form / JSON / cookie| HTTP[Spring MVC API]
    HTTP --> VALIDATE[Validation and Service]
    VALIDATE --> JPA[JPA Repository]
    JPA --> DB[(Database)]
    VALIDATE --> QUEUE[Queue / Event Bus]
    QUEUE --> EMAIL[Email delivery partner]
    VALIDATE -.-> LOG[Application Log / APM]
    HTTP -.-> LOG
    VALIDATE -.-> CACHE[(Cache)]
    DB --> BACKUP[(Backup)]
    VALIDATE -.-> ANALYTICS[Analytics / SDK]
    USER_RIGHTS[Data subject request] --> VALIDATE
```

Dashed arrows illustrate optional flows depending on the application. Logs, caches, error payloads, and monitoring systems are frequently missed during data inventories.

| Technical Location | Real Data Example | Common Mistakes |
| --- | --- | --- |
| HTTP body | Email, name, phone in POST JSON | Logging raw request bodies or accepting overly broad fields |
| URL and query string | `?email=...`, `?phone=...` | URLs leaking into browser history, access logs, tracking tools |
| HTTP headers and cookies | Authorization token, session ID, IP, user agent | Logging sensitive headers, forwarding tokens to other services |
| DTOs and Java records | `UserRequest`, `ProfileResponse` | Reusing entities as responses, exposing excess fields |
| JPA entities | Email, address, identifying info | Storing unneeded fields or lacking deletion policies |
| Caches | User profiles/sessions, search results | Excessively long TTL, failing to evict cache on update/delete |
| Queues and dead-letter queues | Email payloads, order-created events | Copying full profiles, error messages lingering long-term |
| Application logs / tracing | Exceptions, MDC, request ID, email | Writing PII into log messages or span attributes |
| Files and reports | Customer CSV/Excel exports | Placing files in public paths or sharing without limits |
| Backups | Database and object storage copies | Deleting primary records without governing copy lifecycles |
| Vendors | Email delivery, payments, analytics | Failing to define shared fields and recipient purposes |

**Data lineage** matters: a single `email` field can exist across entities, mail queues, retry jobs, error logs, and the email vendor's system even if the app has only one email input screen.

## 3. End-to-End Example: Java Conference Registration App

Suppose a team builds a system letting users register for a conference and receive e-tickets by email. There is also an **optional** newsletter subscription.

Business requirements:

- To send tickets, the system needs **event ID** and **ticket email**.
- Users do not need to supply phone number, date of birth, or home address for standard registration.
- Newsletter subscription is a **separate processing purpose** from ticket delivery. Do not opt in by default.
- The system enforces registration retention limits, protects logs, and can fulfill data subject requests within applicable scope.

### 3.1. Step 1 — Ask purpose questions before writing the entity

| Proposed Field | Purpose | Required for Sending Ticket? | Handling |
| --- | --- | --- | --- |
| `eventId` | Identify conference | Yes | Store with registration record |
| `email` | Send ticket code and registration correspondence | Yes | Use strictly within defined event flow |
| `phone` | No concrete need yet | No | Exclude from API/DB |
| `dateOfBirth` | No concrete need yet | No | Do not collect |
| `newsletterOptIn` | Record newsletter subscription choice | No | Separate choice flow; default `false` |
| `registrationId` | Look up and verify ticket | System-generated | Hard-to-guess ID, object-level access control |
| `requestIp` | May serve system protection per evaluated need | Not needed for sending ticket | Collect/store only with defined purpose, retention, and safeguards |

Do not add `String phone` to the entity just because “we might need SMS later”. **Database schema design is a privacy decision.**

### 3.2. Step 2 — Use request DTOs with allowlisted fields

Java 17 and Spring Boot example (illustrative code, assuming Web and Bean Validation dependencies):

```java
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;

public record RegistrationRequest(
    @NotBlank String eventId,
    @NotBlank @Email String email,
    boolean newsletterOptIn
) {}
```

The DTO has only three business properties. Omitting `birthDate` and `homeAddress` curbs receiving and using out-of-purpose data. **However, a DTO alone does not guarantee requests reject undeclared JSON fields**: behavior on unknown properties depends on Jackson configuration. If strict input validation is required, configure `FAIL_ON_UNKNOWN_PROPERTIES` for the relevant flow, verify validation, and write API contract tests.

Key points:

- `@Email` and `@NotBlank` validate input format; they are **not** security controls or legal bases to process emails.
- `boolean newsletterOptIn` defaults to `false` when omitted in this example; the UI must also present an explicit choice, avoiding pre-checked boxes.
- Avoid ingesting entire payloads into `Map<String, Object>` and persisting raw `Map` objects for “debugging”.

### 3.3. Step 3 — Return only necessary response fields

```java
import java.util.UUID;

public record RegistrationResponse(UUID registrationId) {}
```

A controller might look like:

```java
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/registrations")
public class RegistrationController {

    private final RegistrationService registrationService;

    public RegistrationController(RegistrationService registrationService) {
        this.registrationService = registrationService;
    }

    @PostMapping
    public ResponseEntity<RegistrationResponse> register(
            @Valid @RequestBody RegistrationRequest request) {

        var id = registrationService.register(request);
        return ResponseEntity.status(HttpStatus.CREATED)
                .body(new RegistrationResponse(id));
    }
}
```

In the example, `RegistrationService` is a hypothetical business component saving the registration and scheduling ticket delivery for the purpose. The response returns only `registrationId`, avoiding echoing back email or internal details.

**Never use JPA entities directly as API responses.** Doing `return ResponseEntity.ok(repository.findById(id))` can cause Jackson to serialize more fields than intended, including entity relationships or columns added in the future. Response DTOs act as a public interface allowlist, yet **authorization checks** remain mandatory before reading records belonging to others.

### 3.4. Step 4 — Persist data in entities purposefully

A simple JPA entity example:

```java
import jakarta.persistence.*;
import java.time.Instant;
import java.util.UUID;

@Entity
@Table(name = "event_registration")
public class EventRegistration {

    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    private UUID id;

    @Column(nullable = false)
    private String eventId;

    @Column(nullable = false)
    private String email;

    @Column(nullable = false)
    private Instant createdAt;

    @Column(nullable = false)
    private Instant deleteAfter;

    @Column(nullable = false)
    private boolean legalHold = false;

    protected EventRegistration() {}

    // Constructors/getters omitted for brevity.
    // Do not auto-generate toString() containing all personal fields.
}
```

`deleteAfter` is the scheduled expiration timestamp under the defined retention policy. `legalHold` merely illustrates a temporary hold exception under valid obligations; never let this flag become an indefinite deletion deferral without governing reason, duration, and approver.

Design choices:

- Avoid `@Data` or `toString()` automatically dumping all sensitive fields into logs; when `toString()` is needed, include only fields assessed safe.
- Do not treat UUIDs as anonymous data. When a mapping exists from ID to email, UUID remains personal data.
- Never stash passwords, session tokens, or API keys in unrelated entities out of convenience.
- For data needing high protection, consider appropriate field encryption, key security, query controls, and access control. Encryption does not replace purpose limitation.

### 3.5. Step 5 — Separate ticket delivery and newsletter flows

Suppose the service executes:

```java
import java.util.Locale;
import java.util.UUID;

public class RegistrationService {

    private final RegistrationWriter registrationWriter;
    private final TicketDelivery ticketDelivery;
    private final NewsletterPreference newsletterPreference;

    // Constructor omitted.
    public UUID register(RegistrationRequest request) {
        String email = request.email().strip()
                .toLowerCase(Locale.ROOT);

        UUID id = registrationWriter.create(
                request.eventId(), email);

        ticketDelivery.scheduleTicket(id, email);

        if (request.newsletterOptIn()) {
            newsletterPreference.recordOptIn(
                    email, "event_registration");
        }

        return id;
    }
}
```

`RegistrationWriter`, `TicketDelivery`, and `NewsletterPreference` are illustrative interfaces, not built-in Spring APIs. The registration writer must set `createdAt` and `deleteAfter` per current time and approved policy. The snippet demonstrates business logic and is **not production-complete**: it requires contextual email and registration-permission checks, rate limiting, error handling, transactional consistency, and outbox or reliable job dispatch.

The `recordOptIn` line only illustrates branching. If newsletter processing relies on consent, the system must record essential details on **scope, notice content/version, timestamp, proof, and withdrawal**; a single boolean cannot serve as a complete consent management system.

Privacy spotlight: the email passed to `ticketDelivery.scheduleTicket` can become a **copy in queues, retries, and dead-letter queues**. Specify sending only needed fields, queue read permissions, TTL/retention limits, error handling, and transfer terms for the mail provider.

## 4. Easily Overlooked Pitfalls in Spring Boot

### 4.1. Logging entire requests

Leak-prone code:

```java
// Avoid:
log.info("Register request: {}", request);
log.error("Cannot register user with email " + request.email(), ex);
```

With Java `record`, default `toString()` includes all record components, such as `email`. Logs are often shipped to observability platforms, replicated, retained under separate policies, and accessible to broader teams than operational databases.

Replace with field-limited events:

```java
// Better: log event type and evaluated correlation IDs.
log.info("registration_received eventId={} requestId={}",
        safeEventId, requestId);
```

`requestId` or `eventId` **is not automatically anonymous**. If traceable back to a subject, they still need authorization, retention limits, and usage controls. Never log `Authorization`, cookies, password-reset tokens, form payloads, or exception objects carrying sensitive fields. Configure scrubbing across request logging, tracing, APM, and exception collectors rather than patching a single `log.info` line.

### 4.2. IP addresses and HTTP metadata

Servlet example:

```java
import jakarta.servlet.http.HttpServletRequest;

public String clientAddress(HttpServletRequest request) {
    return request.getRemoteAddr();
}
```

The returned value may be a proxy IP, not always the user device's IP. Headers like `X-Forwarded-For` can be spoofed unless handled through trusted proxy infrastructure.

IP, `User-Agent`, cookie IDs, session IDs, URLs, and timestamps can link to individuals or build behavioral traces. If used for anti-abuse or operations, document purpose, retention, and access rights; avoid indefinite storage or forwarding to third-party analytics when unneeded.

### 4.3. Tokens, authentication, and claims in JWTs

JWTs commonly carry `sub`, `email`, `roles`, `iat`, `exp`; even when holding only an account ID, `sub` links to a person. JWT signatures ensure integrity/authenticity when used properly, **not payload encryption by default**. Therefore:

- Do not place unnecessary sensitive personal info inside tokens.
- Keep tokens out of URLs, logs, or error bodies.
- Scope claims to purpose and intended recipients.
- Validate token lifetimes and authorization; never assume a valid ID authorizes reading everyone's data.

### 4.4. `@JsonIgnore`, serialization, and DTOs

```java
import com.fasterxml.jackson.annotation.JsonIgnore;

public class UserEntity {
    private String email;

    @JsonIgnore
    private String internalNotes;
}
```

`@JsonIgnore` tells Jackson to skip a field in certain serialization/deserialization flows; it does **not** stop log statements, SQL queries, CSV exports, manual mappers, or other libraries from reading that field. Adding `@JsonIgnore` also does not prove authorization checks exist for remaining properties.

The preferred pattern is **purpose-built response DTOs** with explicit field allowlists, paired with authorization checks, serialization settings, and API contract tests.

### 4.5. Sensitive data in exceptions and error paths

Risky response example:

```java
// Avoid: exposing raw exceptions and input data to clients.
return ResponseEntity.badRequest()
        .body("Failed to save " + request.email() + ": " + ex);
```

APIs should return stable error codes and user-appropriate messages, while internal logs hold only necessary scrubbed details. Never expose full stack traces or SQL parameter values containing personal data to clients. HTTP access logs, framework exception handlers, and monitoring setups must align consistently.

### 4.6. Caches, events, and analytics platforms

`Redis`, local caches, Kafka, RabbitMQ, and similar services can retain personal info longer than the API lifecycle:

- Profile caches need `TTL`, access control, and invalidation policies upon profile updates or deletions.
- Kafka events should not carry full entities when consumers only need `registrationId` and `eventId`; if a consumer genuinely needs email to send tickets, supply email only on a controlled stream.
- Dead-letter queues often hold full failed payloads; govern permissions, retention, and cleanup once purpose ends.
- Avoid sending emails, full names, precise GPS, or linkable IDs to analytics if the goal is merely counting events.

A minimal analytics event pattern:

```java
import java.time.LocalDate;

public record EventRegistrationMetric(
    String eventId,
    LocalDate registrationDate
) {}
```

This record contains no email or personal ID. Still, when an event has only a single registration in a tiny cohort, stats might indirectly expose who attended; evaluate context before publishing or sharing.

## 5. The “We Hashed Emails So It's No Longer Personal Data” Pitfall

In Java systems, engineers might use `MessageDigest` with SHA-256 to hash emails:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.HexFormat;

public static String sha256(String value) throws Exception {
    byte[] digest = MessageDigest.getInstance("SHA-256")
            .digest(value.getBytes(StandardCharsets.UTF_8));
    return HexFormat.of().formatHex(digest);
}
```

This code illustrates hashing only; it is **not an email anonymization recipe**. Email addresses can be guessed from common lists and hashed for matching; using identical algorithms and input normalization causes the same email to yield the same digest across systems. Therefore:

1. Never assume SHA-256-hashed emails are anonymous data.
2. If matching identifiers while hindering direct guessing is needed, consider keyed techniques like HMAC with proper key management and usage permissions. HMAC outputs can still be personal data if the organization retains linkage capability.
3. If the goal is solely count reporting, prefer **aggregate counts** over keeping individual hashed IDs.
4. Assess re-identification risk via other fields, timestamps, small datasets, and external joinability.

Similarly, encrypting emails in the database protects only against certain disclosure scenarios. An application holding the decryption key and sending tickets to emails is still processing personal data.

## 6. Protecting Privacy Across the Full Data Lifecycle

| Stage | Java Example | Questions to Answer |
| --- | --- | --- |
| **Purpose design** | Choosing fields for `RegistrationRequest` | Why is email needed? Which fields are optional? |
| **Collection** | `@RequestBody`, validation, cookies | What notice is shown? Are excess fields accepted? |
| **Storage** | JPA entity, database, object storage | Are fields limited, access-controlled, and encrypted appropriately? |
| **Use** | Services, batches, search, analytics | Is data used beyond original purpose or joined improperly? |
| **Sharing** | REST clients, queues, email providers, SDKs | Which fields do partners receive and for what permitted purposes? |
| **Retention** | `deleteAfter`, TTL, batch schedules | Which purpose and obligations set the retention duration? |
| **Deletion / subject rights** | Rights APIs, deletion jobs, revocation events | Are DB, caches, logs, queues, backups, and partners handled? |
| **Review** | Code reviews, tests, PIA/DPIA | Do actual configs match design and notices? |

### 6.1. Java example of retention and deletion

Suppose the conference policy specifies deleting registration info **30 days after the event ends**, absent valid retention obligations. This is a **learning assumption**, not a universal statutory retention period.

Design a repository:

```java
import java.time.Instant;
import org.springframework.data.jpa.repository.*;
import org.springframework.data.repository.query.Param;

public interface RegistrationRepository
        extends JpaRepository<EventRegistration, java.util.UUID> {

    @Modifying
    @Query("""
        delete from EventRegistration r
        where r.deleteAfter <= :now
          and r.legalHold = false
        """)
    int deleteExpired(@Param("now") Instant now);
}
```

And a scheduled job:

```java
import java.time.Clock;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class RegistrationRetentionJob {
    private final RegistrationRepository repository;
    private final Clock clock;

    public RegistrationRetentionJob(
            RegistrationRepository repository, Clock clock) {
        this.repository = repository;
        this.clock = clock;
    }

    @Scheduled(cron = "0 0 3 * * *")
    @Transactional
    public void deleteExpired() {
        int count = repository.deleteExpired(clock.instant());
        // Log only processed count; avoid logging email lists.
        retentionMetrics(count);
    }

    private void retentionMetrics(int count) {
        // Illustrative; implement using PII-free metrics.
    }
}
```

To run, the application must provide a `Clock` bean, enable scheduling where appropriate, and define entities/repositories properly. The snippet illustrates expiration logic; production deployment further requires:

- Reliable time sources, actual event end times, and policies computing `deleteAfter`.
- Evaluating foreign-key constraints, dependent data, system load, and retry mechanisms.
- Noting that bulk JPQL deletes **bypass normal entity callbacks and cascade rules**; handle relationships and auxiliary stores explicitly.
- Never treating a single DB row deletion as complete: delete/restrict corresponding data in caches, search, queues, analytics, and external systems.
- For backups not editable per record, set backup lifecycles and procedures preventing deleted data from returning to live systems upon restore.
- Retain job execution evidence, failures, hold exceptions, and owners; minimize personal data in that evidence too.

### 6.2. Handling data subject requests

Depending on applicable rules and context, subjects may request information, access, rectification, erasure, restriction, objection, or consent withdrawal within relevant scope. Rights may carry conditions or valid exceptions.

Suppose an erasure-request API:

```java
// Java-style pseudocode: services represent responsibilities, not built-in framework APIs.
public ErasureReceipt requestErasure(
        UUID accountId, AuthenticatedUser actor) {

    authorizationService.requireAccountOwner(actor, accountId);

    UUID requestId = rightsWorkflow.openErasureRequest(accountId);

    // Workflow checks scope and retention obligations,
    // then processes relevant data stores and recipients.
    rightsWorkflow.enqueueReview(requestId);

    return new ErasureReceipt(requestId, "RECEIVED");
}
```

Crucially, **do not return `DELETED` upon merely receiving the request**. Proper workflow steps:

1. Intake and proportionately verify identity, avoiding demanding extra sensitive documents needlessly.
2. Locate data and linked systems via the data map.
3. Verify processing bases, exceptions, or valid retention duties.
4. Execute deletion, correction, or halt processing per decision in DB and dependent systems.
5. Forward requests to relevant recipients/processors where required by applicable responsibilities.
6. Communicate outcomes, unfulfilled parts, and reasons within applicable deadlines.
7. Keep minimal audit traces for accountability without turning the workflow into an uncontrolled personal data store.

**For newsletter opt-outs:** marketing emails may need to stop immediately while the transactional email stays retained appropriately for a period. Avoid “a single checkbox deleting or keeping all data” since each purpose carries its own basis and lifecycle.

### 6.3. Data map for the example

| Data | Origin | Where It May Exist | Purpose | Control Points |
| --- | --- | --- | --- | --- |
| Email | Registration form | DB, queue, mail provider | Ticket delivery, registration support | Minimal sharing, retention limit, rights requests |
| Event ID | Form | DB, queue, reports | Identify event | Combined with registration ID may link to person |
| Registration ID | Backend-generated | DB, ticket QR, business logs | Verify ticket | Unpredictable, prevent cross-account lookups |
| Newsletter choice | Separate form | Preference service | Manage newsletter opt-in | State, scope, proof, withdrawal |
| IP (if needed) | HTTP infra | Access logs, anti-abuse | Security/investigation per defined purpose | Separate retention, lookup access control |
| Registration metrics | Computed from DB | Reports | Measure event capacity | Aggregate, prevent individual inference in tiny groups |

This map must be customized to the product's **actual** data flows, including vendors, storage locations, and backup systems. Never assume every Java system matches these exact fields.

## 7. Bad Examples and Code Review Fixes

| Code / Decision | Risk | Fix |
| --- | --- | --- |
| `log.info("{}", user)` | Entity/record may print email, birth date, token | Log allowlisted event fields; use controlled correlation IDs |
| `return userEntity` from controller | Jackson exposes internal fields or future relations | Purpose-specific response DTOs, authorization checks, API contracts |
| `save(requestBodyMap)` | Accepts and stores unexpected fields | Strict input DTOs, validation, allowlist mapping |
| `analytics.send(user)` | Pushes full profile to third party | Define needed metrics, send minimal attributes or aggregates |
| `cache.put(userId, fullProfile)` without TTL | Copies outlive retention policy | Cache minimal data, set TTL, eviction, and access controls |
| URL `/reset?token=...` then log URL | Token leaks into logs/history/referrers | Proper token and reset flow design, protect logs/URLs and lifetimes |
| `select * from users` for count reports | Over-exports PII, widens access | Aggregate queries or exact field projections |
| Deleting accounts via `repository.deleteById` only | Data lingers in cache, queue, analytics, partners | Cross-system rights workflow with state verification |
| Hash email and label “anonymous” | Probing/joining still possible | Assess linkability; aggregate or apply proper risk reduction |
| Using real production data in tests | Copies PII to less controlled environments | Synthetic or properly masked data, access control, retention limits |

### 7.1. JSON response contract testing

A small test helps prevent accidentally adding personal data fields to responses:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.Set;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class RegistrationResponseTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void onlyRegistrationIdIsSerialized() throws Exception {
        var response = new RegistrationResponse(
                UUID.fromString("11111111-1111-4111-8111-111111111111"));

        var tree = mapper.readTree(mapper.writeValueAsString(response));
        Set<String> fields = new java.util.HashSet<>();
        tree.fieldNames().forEachRemaining(fields::add);

        assertEquals(Set.of("registrationId"), fields);
    }
}
```

This test only checks **JSON shape** of one DTO. It does not test authentication, authorization, log contents, or sharing with other services. Add integration tests aligned with real risks.

### 7.2. Privacy test scenarios

- Send request with undeclared `homeAddress` field: does the API reject or ignore it per policy without storing or logging the value?
- One account requests reading another account's `registrationId`: does the endpoint enforce object-level authorization?
- User leaves newsletter unchecked: are any opt-in records or marketing sends created?
- User withdraws opt-in: do queues, pending jobs, and mail senders reflect the updated state?
- User requests deletion: are DB, caches, search indexes, analytics stores, queues, and vendors handled within proper scope?
- Validation errors or exceptions occur: do logs/APM contain email, tokens, phone numbers, or request bodies?
- After `deleteAfter` passes: does the retention job run, respect exceptions, record counts, and avoid resurrecting data via restore?

## 8. When Is a Privacy Impact Assessment Needed?

Even for email ticket delivery, the team must inventory data, purposes, retention limits, and access permissions. If a Java app expands into **continuous GPS tracking**, **sensitive data analysis**, **cross-source profile linking**, **user scoring**, or **high-risk third-party sharing**, conduct deeper evaluation and determine statutory impact assessment duties under applicable law.

A **PIA/DPIA** should document:

1. Purpose, processing flows, affected groups, and partners.
2. Processing basis, necessity, and proportionality; less intrusive options.
3. Risks to users: unexpected tracking, loss of control, data leaks, bias, and discrimination.
4. Likelihood, severity, vulnerable groups, and uncertainties.
5. Mitigations: design changes, data minimization, access control, encryption, limits, notices, and rights handling.
6. Residual risk, decision owner, verification plan, and review schedule.

A Spring Boot system with HTTPS, Spring Security, and an encrypted database can still create privacy risks if it collects **more data than needed** or uses data for **different purposes**. InfoSec controls are necessary yet do not solve every privacy question.

## 9. Practice Exercises

### Exercise 1 — Classify data in a Java model

Examine the model:

```java
import java.time.LocalDate;
import java.util.UUID;

public record DeliveryCustomer(
    UUID customerId,
    String fullName,
    String email,
    String phone,
    String deliveryAddress,
    LocalDate birthDate,
    String preferredCuisine,
    String deviceId,
    double lastKnownLatitude,
    double lastKnownLongitude,
    int loyaltyPoints
) {}
```

**Prompt:** Identify which fields can be personal data, which may be contextually sensitive, and which fields are genuinely needed for a feature that only emails invoices.

**Hint:** Almost all fields above link to an individual when paired with `customerId`; location and preference history can expose private behavior. If the feature only emails invoices, `email` and appropriate invoice details may suffice; `birthDate`, `deviceId`, GPS coordinates, `preferredCuisine`, and loyalty points should not automatically enter the invoice-sending payload.

### Exercise 2 — Investigate a logging incident

A developer hits an order-creation error and adds:

```java
logger.error("Order failed for customer={}", customer, exception);
```

**List at least four actions to take.**

*Reference answer:* check whether `customer`'s `toString()` outputs personal data; inspect exception and stack trace for request bodies/SQL parameters; restrict logged fields; audit read permissions, retention, and log destinations; adjust monitoring to avoid unexpected PII forwarding; assess already leaked data and handle per incident response if needed.

### Exercise 3 — Design a deletion journey

A user registered for an event, subscribed to a newsletter, and requests data deletion. Information exists in PostgreSQL, Redis, Kafka, an email provider, and backups.

**Prompt:** Design a tracking table with: system, data type, purpose, action, valid exceptions, status, owner, and evidence. Explain why “instant complete deletion” cannot be promised before checking stores and obligations.

*Hint:* separate ticket registration and newsletter flows, verify rights scope/retention duties, handle Redis and queue messages, notify vendors as needed, manage backup lifecycles, and communicate outcomes honestly.

## 10. Checklist for Java Developers

- [ ] Every personal field across requests/entities/responses has a **specific purpose**.
- [ ] API requests use DTOs and validation; unknown fields handled per contract.
- [ ] API responses have field allowlists and owner/object-level authorization.
- [ ] Raw requests, entities, DTOs, tokens, cookies, or sensitive data are never logged.
- [ ] Exceptions, tracing, APM, access logs, and audit logs checked for actual emitted data.
- [ ] Data in caches, queues, dead-letter queues, reports, and backups included in the data map.
- [ ] SDKs/partners receive only fields and usage rights for specified purposes, with retention limits and duties.
- [ ] Marketing preferences and secondary purposes separated from transactional flows.
- [ ] `deleteAfter`, TTLs, and deletion/exception workflows have owners and verification evidence.
- [ ] Users have workflows to exercise applicable rights; never report deletion done upon merely receiving a request.
- [ ] Hashes, tokens, UUIDs, and pseudonyms are not labeled “anonymous” while still linkable.
- [ ] PIA/DPIA considered when changing purpose, scale, sensitivity, inference, or sharing partners.
- [ ] Technical tests cover DTOs, authorization, retention, and privacy flows against real risks.

## 11. Key Takeaways

A Java class containing only `UUID userId` can still process personal data; an application without `fullName` can still track behavior using cookies, IPs, device IDs, and inferred data. Therefore:

- **Identify:** inventory direct, indirect, inferred data, and copies in auxiliary components.
- **Minimize:** collect, transmit, store, and return only info needed for explicit purposes.
- **Protect:** combine access control, transit/storage security, and log controls with notices, choices, and subject rights.
- **Govern lifecycle:** establish retention limits, deletion or onward disposal methods, verification, and recipient accountability.

> **Practical rule:** Every time you add a field to a Java DTO, entity, event, log, or partner payload, ask: “What does this field say about a person, who will receive it, for what purpose, how long is it kept, and where can it be deleted?”
