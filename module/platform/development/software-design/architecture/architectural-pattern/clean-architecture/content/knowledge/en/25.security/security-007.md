# Applying the Data Minimization Principle in DTOs, Logs, and Output Results

The data minimization principle requires every component to collect, process, retain, and transmit only the data necessary for a defined purpose. In Clean Architecture, this principle is enforced at the boundaries: input DTOs, use case input/output models, output DTOs, and logging ports. Giving each boundary its own contract reduces the risk of information disclosure and limits coupling between business logic and protocols, frameworks, or storage structures.

## 1. Identify Necessary Data at Each Boundary

Before designing a DTO or log record, answer three questions:

1. What task does the receiving component need to perform?
2. Which fields are strictly necessary for that task?
3. How long will the data be retained or transmitted, and who needs access to it?

Data scope typically differs across boundaries:

| Boundary | Data to Include | Data to Avoid |
| --- | --- | --- |
| Request DTO | Fields the caller is allowed to supply for the operation | Entire entities, internal attributes, unnecessary authentication details |
| Use case input model | Values needed to execute business rules | Headers, cookies, framework request objects |
| Output model and response DTO | Information the caller needs to proceed | Passwords, tokens, internal data, or storage-layer fields |
| Logs | Correlation IDs, actions, outcomes, and identifiers needed for operations or auditing | Full bodies, secrets, personal data without a clear purpose |

Do not apply a single field list mechanically everywhere. A domain entity may need rich information to enforce business rules; a response or log usually needs only a small subset of it.

## 2. Restricting Input DTOs

DTOs in communication adapters describe the contract external interfaces are permitted to send. Declare only the fields needed for the operation and validate data right at the boundary. Then, the controller maps the data into an input model the use case understands.

Example for changing an email address:

```java
// HTTP adapter DTO
public record ChangeEmailRequest(String newEmail) {}

// Input model at the application boundary
public record ChangeEmailInput(UserId userId, Email newEmail) {}
```

The controller reads the user's identifier from the verified context, validates the request format, and constructs the input model:

```java
var input = new ChangeEmailInput(
    authenticatedUser.userId(),
    Email.of(request.newEmail())
);
changeEmailUseCase.execute(input);
```

Do not accept a `User` entity or ORM record directly as a request. Doing so could allow external callers to assign fields such as roles, account status, or internal identifiers. Explicit mapping controls which fields may cross the boundary. Business rules—such as whether an email is allowed to change—must still be checked inside the use case or domain, where that policy belongs.

## 3. Restricting Output Data

The output model represents the result the use case needs to deliver to the adapter. The presenter or adapter then maps this result into a response DTO suited to the external protocol.

```java
public record UserProfileOutput(
    UserId userId,
    String displayName
) {}

// DTO returned over HTTP
public record UserProfileResponse(
    String id,
    String displayName
) {}
```

The presenter includes only the two required fields in the response. Never serialize entities or ORM objects directly: they may contain hashed passwords, tokens, internal flags, data relationships, or fields added later. When the API contract changes, update DTOs and test the contract deliberately.

Error messages are also output data. Return stable error codes and messages sufficient for the caller to handle; never return stack traces, SQL statements, server paths, configuration keys, or internal details. Technical details needed for investigation should be stored in an access-controlled logging system.

## 4. Allowlist-Based Logging

Logs serve operations, incident investigation, and auditing, yet logs themselves are a data store. Define allowed fields up front and prioritize metadata with diagnostic value.

```java
logger.info(
    "email_change_completed userId={} result={} correlationId={}",
    userId,
    "success",
    correlationId
);
```

Avoid logging entire requests, responses, entities, or headers:

```java
// Avoid: may expose emails, tokens, or other sensitive data.
logger.info("request={}", request);
logger.debug("authorization={}", authorizationHeader);
```

If audit events must be logged, select attributes such as acting subject, action, affected target, timestamp, outcome, and correlation ID. Never log passwords, access tokens, secret keys, or authentication payloads. Masking data only after it has been logged is too late; sensitive data must be excluded from messages at the source.

When events need to be correlated across multiple services, use internal identifiers or appropriate pseudonymous values. Hashed values do not automatically anonymize data, especially when the value space is small or cross-referenceable. Restrict log read permissions and retention periods according to usage purpose.

## 5. Placing Responsibilities in the Right Clean Architecture Layers

A typical data flow can be represented as follows:

```mermaid
flowchart LR
    A[HTTP Controller] --> B[Request DTO]
    B --> C[Input Port]
    C --> D[Use Case]
    D --> E[Output Port]
    E --> F[Presenter]
    F --> G[Response DTO]
    D --> H[Repository Port]
    H --> I[Persistence Adapter]
    D --> J[Audit Port]
    J --> K[Logging Adapter]
```

- **Controllers and presenters** manage protocol-bound DTOs, perform structural input validation, and map data across the boundary.
- **Use cases** receive minimal input models to enforce application policies, then produce output models containing only necessary results.
- **Domain** holds the data and behavior needed for business rules; it does not depend on HTTP DTOs or specific loggers.
- **Persistence adapters** translate between storage records and models needed by the application. Never let table structures or ORM entities leak across the boundary.
- **Logging adapters** receive field-restricted events. If a use case needs to emit an audit event, it depends on an appropriate port rather than calling a logging library or framework directly.

Separating input models, output models, and persistence models introduces extra mapping code, yet allows each contract to evolve independently and makes explicit which data is permitted to cross every boundary.

## 6. Verifying the Data Minimization Principle

Build data requirements into tests and review processes:

- Test that request DTOs accept only fields defined for the operation; disallow callers from setting internal attributes.
- Test responses to confirm only fields in the public contract are present, even when new properties are added to entities.
- Use fake appenders or log captors in tests to verify tokens, passwords, and sensitive data never appear in log messages.
- Test use cases with input/output models to confirm business policies do not depend on framework DTOs.
- Audit access permissions, log retention periods, and data removal when the intended purpose ends.

A short checklist for every boundary is: **purpose is clear, data fields are bounded, mapping is explicit, sensitive data is stripped, and tests prevent leakage**. When business requirements or external contracts change, review the field list rather than expanding DTOs or logs by default.
