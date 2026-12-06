# Preserving the Original Cause When Translating Errors to the Application Layer

In a Java application, errors often cross multiple layers: Jackson reads JSON, an adapter converts data into domain types, an application service executes a use case, a repository accesses the database, and a controller turns the result into an HTTP response. Each layer may need an exception type suited to its responsibilities. A controller does not necessarily need to know the details of `JsonMappingException`, while an application service may need a stable error like `InvalidImportRequestException`.

When translating a technical exception into an application exception, it is crucial to **preserve the original cause**. The new exception gives callers context and error classification; the old exception retains technical details for investigation. Creating a new exception solely from a message drops the original stack trace and specific error type from the cause chain.

This lesson covers how to wrap exceptions properly, distinguish technical errors from business errors, handle Jackson errors at the appropriate boundary, log without losing information, and test that the cause chain is preserved.

## 1. Why translate errors to the application layer?

A library throws exceptions in its own technical vocabulary. Jackson may throw `JsonParseException` for invalid JSON syntax or `JsonMappingException` when data does not match Java types. A JDBC driver may throw `SQLException`; an HTTP client may throw connection or timeout errors.

If these exceptions propagate directly through every layer, business code becomes coupled to library details. For example:

~~~java
public void importOrders(String json) throws JsonProcessingException {
    List<OrderRequest> requests = mapper.readValue(
        json,
        new TypeReference<List<OrderRequest>>() {}
    );

    // Business logic.
}
~~~

A public service like the one above forces callers to know about Jackson and `JsonProcessingException`, even though the service's responsibility is importing orders. If Jackson or the data ingestion mechanism changes later, the method signature and callers may have to change as well.

You can translate the error at the adapter into an application exception:

~~~java
public List<OrderRequest> parseOrders(String json) {
    try {
        return mapper.readValue(
            json,
            new TypeReference<List<OrderRequest>>() {}
        );
    } catch (JsonProcessingException exception) {
        throw new InvalidImportRequestException(
            "Import request contains invalid JSON",
            exception
        );
    }
}
~~~

Callers only need to understand `InvalidImportRequestException`. When diagnosing issues, engineers can still inspect the cause, which is `JsonProcessingException` or a specific Jackson subclass.

## 2. What is a cause?

In Java, an exception can retain another exception as its cause. An exception passed to a constructor accepting a `cause`, or attached via `initCause()`, becomes part of the cause chain.

~~~java
try {
    readConfiguration();
} catch (IOException exception) {
    throw new ConfigurationLoadException(
        "Cannot load application configuration",
        exception
    );
}
~~~

Here:

- `ConfigurationLoadException` is the application-level exception.
- `IOException` is the direct technical cause.
- The original exception's stack trace remains accessible via `getCause()`.
- `printStackTrace()` on the wrapping exception normally prints the full cause chain.

A cause chain can span multiple layers:

~~~text
ImportFailedException
  caused by InvalidImportRequestException
    caused by JsonMappingException
      caused by NumberFormatException
~~~

Each layer adds context suited to its responsibility, without erasing earlier errors.

### 2.1. Difference between message and cause

The message answers "what happened at this layer?". The cause answers "which underlying error actually led to this condition?".

~~~java
throw new ImportFailedException(
    "Could not import partner batch",
    originalException
);
~~~

The message can add batch ID, source name, or use case. The cause preserves the actual exception such as a parse error, connection failure, or persistence error.

Do not replace the cause by merely copying the message:

~~~java
// Wrong: keeps only the description string and drops the cause.
throw new ImportFailedException(originalException.getMessage());
~~~

Also avoid concatenating the original exception's message into the new message and dropping the cause. Doing so loses the exception type, stack trace, and structured information from the original failure.

## 3. Defining application exceptions with a cause constructor

A custom exception should provide appropriate constructors so callers can construct errors with or without a cause.

~~~java
public class InvalidImportRequestException extends RuntimeException {
    public InvalidImportRequestException(String message) {
        super(message);
    }

    public InvalidImportRequestException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

For recoverable errors or errors that should be declared in method signatures, extend `Exception`:

~~~java
public class ImportFailedException extends Exception {
    public ImportFailedException(String message) {
        super(message);
    }

    public ImportFailedException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

Choose checked or unchecked exceptions according to the application layer's contract:

- Checked exceptions force callers to handle or redeclare them.
- Unchecked exceptions fit many application errors handled at a shared boundary such as controller advice or a message consumer.
- Do not choose a category solely to avoid `throws` declarations; evaluate whether the failure is an expected part of the use case contract and whether callers can meaningfully recover.

There is no need to create dozens of exception classes merely to rename library errors. Create dedicated types when callers need to distinguish meaningful scenarios, such as invalid payloads, unavailable data sources, or operations rejected by business rules.

## 4. Wrapping exceptions properly

The basic pattern is catching the error type understood by the current layer, then throwing a new exception with the cause:

~~~java
try {
    return mapper.readValue(input, OrderRequest.class);
} catch (JsonProcessingException exception) {
    throw new InvalidImportRequestException(
        "The order request cannot be parsed",
        exception
    );
}
~~~

This is exception translation: the adapter translates Jackson's failure into an application-domain concept. The cause remains the original Jackson exception.

You can add context to the message:

~~~java
try {
    return mapper.readValue(input, OrderRequest.class);
} catch (JsonProcessingException exception) {
    throw new InvalidImportRequestException(
        "Cannot parse order payload for partner " + partnerCode,
        exception
    );
}
~~~

Context should help identify the use case or data source. Avoid putting full JSON, tokens, passwords, access tokens, or personal data into messages.

### 4.1. Catching the right exception type

Catch only exception types that the current layer can meaningfully translate. For instance, a JSON adapter may catch `JsonProcessingException`. It should not catch `Exception` broadly just to turn everything into `InvalidImportRequestException`:

~~~java
// Too broad: may turn programming bugs or system failures into payload errors.
try {
    return mapper.readValue(input, OrderRequest.class);
} catch (Exception exception) {
    throw new InvalidImportRequestException("Invalid payload", exception);
}
~~~

Overly broad code can catch errors unrelated to JSON, such as failures in downstream logic, and misclassify them as input errors. Narrow the `try` block to wrap only the parse operation and catch the exact exception types that operation can throw.

~~~java
OrderRequest request;
try {
    request = mapper.readValue(input, OrderRequest.class);
} catch (JsonProcessingException exception) {
    throw new InvalidImportRequestException(
        "Order payload is not valid",
        exception
    );
}

validateBusinessRules(request);
return orderService.create(request);
~~~

That way, validation or service errors are not mislabeled as "invalid JSON".

## 5. Not losing the cause when rethrowing

If changing the exception type is unnecessary, rethrow the exact caught instance:

~~~java
try {
    performOperation();
} catch (IOException exception) {
    log.debug("I/O operation failed; propagating", exception);
    throw exception;
}
~~~

This preserves the existing exception type, stack trace, and cause. Do not create a new wrapper if the current layer adds no context and does not change the contract.

If adding context is required, wrap the exception and pass it as the cause:

~~~java
try {
    performOperation();
} catch (IOException exception) {
    throw new ReportGenerationException(
        "Could not generate monthly report",
        exception
    );
}
~~~

Do not throw a new exception without passing the cause:

~~~java
catch (IOException exception) {
    throw new ReportGenerationException("Could not generate monthly report");
}
~~~

This last approach loses the trail to the original I/O failure. If the original message is not preserved elsewhere, troubleshooting becomes significantly harder.

## 6. Wrapping errors at the right boundary

Technical exceptions should not always travel unchecked across the entire system. If an adapter forms the boundary between Jackson and the application, callers should not have to understand `JsonMappingException` details.

~~~text
JSON bytes
   |
   v
Jackson adapter
   |  JsonMappingException
   v
InvalidImportRequestException
   |
   v
Application service
   |  ImportFailedException
   v
HTTP / message boundary
   |  400 / rejected message
   v
Client or broker
~~~

Each layer wraps only when adding meaning. If `ImportFailedException` merely repeats the message without adding context or a new contract, that wrapper serves no purpose.

Avoid building dense wrapper chains such as:

~~~text
ServiceException
  -> UseCaseException
    -> BusinessServiceException
      -> AdapterException
        -> JsonException
~~~

One exception per method bloats stack traces without helping error classification. It is better to place exception translation at library/system boundaries and at use case boundaries when genuinely needed.

## 7. Preserving Jackson path information

`JsonMappingException` can hold a reference path pointing to the property or index where mapping failed. For example, a payload with:

~~~json
{
  "orders": [
    {
      "id": 101,
      "quantity": "many"
    }
  ]
}
~~~

If `quantity` requires an integer, Jackson can pinpoint the error at path `orders[0].quantity`.

When wrapping the exception, pass the original exception as the cause:

~~~java
catch (JsonMappingException exception) {
    throw new InvalidImportRequestException(
        "Order payload does not match the expected structure",
        exception
    );
}
~~~

Do not extract only `exception.getOriginalMessage()` and discard the exception object. When diagnosing, you can inspect the path of the original error:

~~~java
Throwable cause = applicationException.getCause();

if (cause instanceof JsonMappingException mappingException) {
    String path = mappingException.getPathReference();
    // Record controlled path in diagnostic logs.
}
~~~

`getPathReference()` can include property names and indices. This helps pinpoint the failing location without logging the entire payload. Depending on the Jackson version, the path API may provide a list of `JsonMappingException.Reference`; use the API matching your project's dependency.

`JsonParseException` usually reflects syntax or token errors at the parser level, whereas `JsonMappingException` usually reflects errors mapping JSON structures to Java types. You can classify them separately if the application responds differently; even then, both can still be preserved as causes of a common application exception.

## 8. Distinguishing parse errors, validation errors, and business errors

A payload can pass JSON syntax checking yet still fail contract or business validation.

~~~json
{
  "orderId": "ORD-1001",
  "quantity": -3
}
~~~

This is valid JSON. Jackson can map it into a DTO successfully. However, a negative `quantity` may violate business rules.

Distinguish:

| Error type | Example | Layer detected | Possible application error type |
|---|---|---|---|
| JSON syntax | Missing brace or comma | Jackson parser | `InvalidImportRequestException` |
| Mapping error | String cannot convert to number | Jackson Databind | `InvalidImportRequestException` |
| Structural/validation error | Missing order ID, blank required field | Validator/application boundary | `RequestValidationException` |
| Business error | Order already closed, insufficient stock | Domain/application service | `OrderRejectedException` |
| Infrastructure error | Database unreachable | Repository/adapter | `PersistenceUnavailableException` |
| Programming error | Unexpected null or broken invariant | Internal code | Usually let it surface to be fixed, not turned into a client error |

Do not catch every error and return "Invalid JSON". Doing so gives clients wrong error codes and makes it harder for operations teams to tell where the failure actually occurred.

## 9. Preserving cause across multiple layers

A use case may need to add context at multiple boundaries:

~~~java
public ImportResult importPartnerBatch(String partner, String json) {
    try {
        List<OrderRequest> orders = jsonAdapter.parseOrders(json);
        return importService.importOrders(partner, orders);
    } catch (InvalidImportRequestException exception) {
        throw new PartnerBatchImportException(
            "Could not import batch from partner " + partner,
            exception
        );
    }
}
~~~

Here, `PartnerBatchImportException` keeps `InvalidImportRequestException` as its cause, which in turn keeps `JsonProcessingException`. The cause chain still traces all the way back to Jackson.

If an error occurs in `importService` and is already a business exception, do not accidentally wrap it into a parse error. Catch only the specific exception type to which the current layer wants to add context, or let the others pass through.

A helpful rule: **wrap an exception only when the current layer can name the situation more clearly or needs to change the error contract for callers**.

## 10. Logging without losing stack traces

Log the exception object, not just its message:

~~~java
try {
    importService.importBatch(batch);
} catch (ImportFailedException exception) {
    logger.error("Partner batch import failed", exception);
    throw exception;
}
~~~

Passing the exception to the logger records both the stack trace and the cause chain. If you only log:

~~~java
logger.error("Partner batch import failed: {}", exception.getMessage());
~~~

then logs usually contain only the message, without the stack trace or cause chain.

However, do not log the same exception at every layer and rethrow it repeatedly. That produces duplicate stack traces, pollutes logs, and increases storage costs. Usually, log once at the boundary responsible for final error recording, while lower layers only wrap and propagate.

If logging at a lower layer is needed to add context, consider an appropriate log level and avoid logging the full stack trace again at upper layers. Retain correlation IDs, batch IDs, or request IDs to link records together.

## 11. Do not return raw causes or stack traces to clients

Cause chains are for internal diagnostics. Do not directly return stack traces, internal class names, SQL queries, file paths, host info, or detailed library messages to clients.

Unsafe example:

~~~java
catch (Exception exception) {
    return ResponseEntity.internalServerError()
        .body(exception.toString());
}
~~~

Public responses should use stable error codes and messages:

~~~json
{
  "code": "INVALID_IMPORT_REQUEST",
  "message": "The import request is invalid",
  "requestId": "req-8f21"
}
~~~

Technical details are recorded in controlled logs tied to the same request ID. Clients can quote the request ID when requesting support without seeing stack traces or internal data.

In Spring MVC, `@RestControllerAdvice` can translate application exceptions into responses:

~~~java
@RestControllerAdvice
public class ApiExceptionHandler {
    @ExceptionHandler(InvalidImportRequestException.class)
    ResponseEntity<ApiError> handleInvalidImport(
            InvalidImportRequestException exception) {

        ApiError body = new ApiError(
            "INVALID_IMPORT_REQUEST",
            "The import request is invalid"
        );

        return ResponseEntity.badRequest().body(body);
    }
}

public record ApiError(String code, String message) {
}
~~~

For diagnostics, log the exception in the handler or a unified logging boundary; do not place `exception.getCause()` or stack traces inside `ApiError`.

With Spring Framework supporting `ProblemDetail`, errors can be represented in the Problem Details format. Whether using a custom DTO or `ProblemDetail`, the principle remains the same: responses stay stable and omit internal cause contents.

## 12. Handling JSON read errors inside an adapter

A JSON adapter should be responsible for translating Jackson exceptions into semantically appropriate application errors:

~~~java
public final class JacksonOrderRequestReader {
    private final ObjectReader reader;

    public JacksonOrderRequestReader(ObjectMapper mapper) {
        this.reader = mapper.readerFor(OrderRequest.class);
    }

    public OrderRequest read(String json) {
        try {
            return reader.readValue(json);
        } catch (JsonProcessingException exception) {
            throw new InvalidImportRequestException(
                "Order request JSON is invalid",
                exception
            );
        }
    }
}
~~~

Benefits:

- Application services have no dependency on Jackson.
- The adapter centralizes library error handling.
- The cause chain retains mapping/path information.
- Unit tests on the adapter can verify exception types and causes.
- The parsing mechanism or library can be swapped with minimal impact on use cases.

If the adapter accepts an `InputStream`, `readValue()` may throw `IOException`. Determine whether I/O errors share the same meaning as a bad payload or indicate an unavailable data source. Do not lump broken file/network reads into `InvalidImportRequestException` when the client sent a valid payload but the system failed to read the source.

Example separating errors:

~~~java
public OrderRequest read(InputStream input) {
    try {
        return reader.readValue(input);
    } catch (JsonProcessingException exception) {
        throw new InvalidImportRequestException(
            "Order payload is malformed",
            exception
        );
    } catch (IOException exception) {
        throw new ImportSourceReadException(
            "Could not read the import source",
            exception
        );
    }
}
~~~

Because `JsonProcessingException` is a subtype of `IOException` in common Jackson 2.x lines, place the specific catch before the broader one. Verify exact signatures and hierarchy for your project's Jackson version.

## 13. Translating errors in try-with-resources

Java `try-with-resources` can produce suppressed exceptions when both the body and resource closing fail.

~~~java
try (InputStream input = Files.newInputStream(path)) {
    parse(input);
}
~~~

If `parse(input)` throws an exception and `input.close()` also throws an exception, the parse error is normally the primary exception; the stream-closing error is attached to the suppressed exceptions list accessible via `getSuppressed()`.

When wrapping the primary exception, pass the exception object itself as the cause:

~~~java
try (InputStream input = Files.newInputStream(path)) {
    parse(input);
} catch (IOException exception) {
    throw new ImportSourceReadException(
        "Could not read import file " + safeFileName,
        exception
    );
}
~~~

The cause retains its suppressed exceptions. Do not construct a new exception solely from a message, as that loses both the cause chain and any suppressed errors attached to the original exception.

Suppressed exceptions can be inspected during diagnosis:

~~~java
for (Throwable suppressed : exception.getSuppressed()) {
    logger.warn("A resource close operation also failed", suppressed);
}
~~~

Normally, loggers already display suppressed exceptions when printing full stack traces. Explicit handling is needed only if the application has special observability requirements.

## 14. Handling InterruptedException properly

A special case is `InterruptedException`. If you catch it and translate it into an application exception without restoring the interrupt status, the application can lose cancellation signals from the managing thread.

Example:

~~~java
try {
    queue.put(item);
} catch (InterruptedException exception) {
    Thread.currentThread().interrupt();

    throw new ImportCancelledException(
        "Import was interrupted",
        exception
    );
}
~~~

`Thread.currentThread().interrupt()` restores the interrupt flag before translating the error. The cause still preserves `InterruptedException`.

If a method can declare `throws InterruptedException` and callers are responsible for handling it, rethrow it directly. Translate to an application exception only when the use case needs a specific contract, while still preserving the interrupt flag.

Never catch `InterruptedException` and continue processing as if nothing happened. That can prevent shutdown or cancellation from working properly.

## 15. Never swallow errors and continue with fake data

A common mistake is catching an exception and returning a default value:

~~~java
public OrderRequest parse(String json) {
    try {
        return mapper.readValue(json, OrderRequest.class);
    } catch (JsonProcessingException exception) {
        logger.warn("Invalid order JSON");
        return new OrderRequest();
    }
}
~~~

Callers cannot distinguish a valid empty payload from an unparseable payload. The original error also disappears from the result and cause chain.

If business logic permits skipping a faulty record, represent the outcome explicitly:

~~~java
public sealed interface ParseResult<T> {
    record Success<T>(T value) implements ParseResult<T> {}
    record Failure<T>(String code, Throwable cause)
        implements ParseResult<T> {}
}
~~~

Or throw an application exception so the boundary decides whether to stop the job, reject the record, or continue. Do not use empty objects or `null` as error signals unless the contract defines that explicitly.

## 16. Distinguishing Exception from Error

Java has `Exception` and `Error` under `Throwable`. `Exception` usually represents conditions an application can handle; `Error` usually represents severe JVM or runtime conditions such as `OutOfMemoryError` or `StackOverflowError`.

Do not catch `Throwable` or `Error` and wrap them into a general business error:

~~~java
// Avoid this.
try {
    runImport();
} catch (Throwable throwable) {
    throw new ImportFailedException("Import failed", throwable);
}
~~~

This can catch critical errors from which the application cannot recover. Catch expected exceptions that can be handled. For `Error`, generally allow it to propagate after appropriate resource cleanup mechanisms run.

Not every `RuntimeException` is a programming bug; some unchecked application exceptions represent expected business errors. What matters is classifying by contract and layer responsibility, not purely by checked vs. unchecked.

## 17. Designing meaningful cause chains

A good cause chain should answer:

1. Which use case failed?
2. Which layer detected or translated the error?
3. What was the original technical error?
4. Which data location or resource was involved?
5. Were there secondary errors during resource cleanup?

Example:

~~~text
PartnerBatchImportException
  message: Could not import batch B-2026-001 from partner A
  caused by InvalidImportRequestException
    message: Order request JSON is invalid
    caused by JsonMappingException
      path: orders[3].quantity
      caused by NumberFormatException
~~~

Each layer's message adds context. The cause chain preserves root details. Diagnostic metadata such as request ID, batch ID, or source name should live in structured log fields/context rather than cramming everything into messages.

Do not repeat the same details across every wrapper. If the batch ID is already logged structurally at the boundary, lower wrappers do not need to repeat entire payloads or sensitive metadata.

## 18. Testing the cause chain

A test should verify not only the outermost exception, but also the direct cause and deeper root causes.

~~~java
@Test
void wrapsJacksonFailureAndPreservesOriginalCause() {
    String invalidJson = """
        {
          "orderId": "ORD-1",
          "quantity": "not-a-number"
        }
        """;

    InvalidImportRequestException exception = assertThrows(
        InvalidImportRequestException.class,
        () -> reader.read(invalidJson)
    );

    assertNotNull(exception.getCause());
    assertInstanceOf(
        JsonProcessingException.class,
        exception.getCause()
    );
}
~~~

If verifying Jackson's path is required:

~~~java
Throwable cause = exception.getCause();

assertInstanceOf(JsonMappingException.class, cause);

JsonMappingException mappingException =
    (JsonMappingException) cause;

assertFalse(mappingException.getPath().isEmpty());
~~~

Test data must genuinely cause Jackson to fail when mapping `OrderRequest`. If `quantity` were a `String` in the DTO, the example would not fail; use an appropriate target type such as `int` or a field with corresponding deserialization/validation.

Multi-layer cause chains can also be tested:

~~~java
assertInstanceOf(
    JsonMappingException.class,
    exception.getCause()
);

assertNotNull(exception.getCause().getStackTrace());
~~~

Do not assert exact line numbers or file names across the full stack trace, as they can change across compiler versions, dependencies, and environments. Check the needed exception types, causes, and paths instead.

### 18.1. Testing wrapped errors at the use case layer

~~~java
@Test
void addsBatchContextWithoutDiscardingAdapterCause() {
    PartnerBatchImportException exception = assertThrows(
        PartnerBatchImportException.class,
        () -> importService.importBatch("partner-a", invalidPayload)
    );

    assertInstanceOf(
        InvalidImportRequestException.class,
        exception.getCause()
    );

    assertInstanceOf(
        JsonProcessingException.class,
        exception.getCause().getCause()
    );
}
~~~

This test verifies each layer adds context while preserving the lower layer's cause. Use such tests when the cause chain is a key part of system diagnosability.

## 19. Checking exceptions at the HTTP boundary

Alongside service unit tests, verify that controller advice returns a stable error code without exposing cause details:

~~~java
@Test
void mapsInvalidImportToClientErrorWithoutExposingCause() throws Exception {
    mockMvc.perform(post("/imports")
            .contentType(MediaType.APPLICATION_JSON)
            .content(invalidPayload))
        .andExpect(status().isBadRequest())
        .andExpect(jsonPath("$.code")
            .value("INVALID_IMPORT_REQUEST"))
        .andExpect(jsonPath("$.message")
            .value("The import request is invalid"))
        .andExpect(jsonPath("$.stackTrace").doesNotExist());
}
~~~

This test verifies two separate boundaries:

- Internal: application exceptions preserve the cause for investigation.
- External: HTTP responses return only published codes and messages.

You do not need to put exception objects or causes in JSON responses to prove errors were preserved.

## 20. Common mistakes

### Passing only the original exception's message

~~~java
throw new ApplicationException(exception.getMessage());
~~~

This drops the cause. Use a constructor that accepts a `cause`.

### Catching Exception too broadly

May misclassify programming bugs, infrastructure outages, or business errors as payload errors. Narrow the `try` block and catch specific types.

### Wrapping the same error in every method

Creates deep cause chains with no new context. Translate only at boundaries with clear responsibility.

### Logging message instead of the exception object

Stack traces and cause chains are omitted. Pass the exception object to the logger when logging errors.

### Logging the same error multiple times

Duplicate stack traces create noise. Designate one boundary responsible for full error logging.

### Returning stack traces to clients

Can leak internal classes, paths, SQL, or system info. Use stable error codes/messages and request IDs.

### Swallowing exceptions and returning an empty object

Callers cannot distinguish valid empty data from parse failures. Throw an exception or return an explicit status result type.

### Catching InterruptedException without restoring interrupt status

Cancellation signals are lost. Restore the flag before translating or propagate the exception to callers.

### Catching Throwable to wrap everything

Can swallow critical `Error` conditions. Catch only expected, handleable exceptions.

### Building cause chains that lose Jackson metadata

Saving only the message discards `JsonMappingException` paths. Pass the original exception as the cause and inspect its path when needed.

## 21. Workflow for translating errors to the application layer

When integrating a library or adapter, follow this sequence:

1. Identify technical exceptions that can arise from the specific operation.
2. Distinguish syntax, mapping, validation, business, and infrastructure errors.
3. Choose application exceptions that callers can meaningfully handle.
4. Wrap only at boundaries that add context or change the error contract.
5. Use constructors accepting `message` and `cause` to preserve root causes.
6. Narrow `try` blocks so subsequent steps are not misclassified.
7. Keep useful metadata such as Jackson path, request ID, and batch ID in structured logs/context.
8. Do not include full payloads or secrets in messages/logs.
9. Log stack traces at the appropriate boundary; avoid duplicate logging across every layer.
10. Return stable error codes/messages to clients without returning causes or stack traces.
11. Restore interrupt status if translating `InterruptedException`.
12. Do not catch `Error` or swallow errors and continue with fake data.
13. Write tests verifying the outermost exception, cause chain, and HTTP response.
14. Account for suppressed errors when resource closing also fails.

## 22. Cheat sheet

| Situation | Approach |
|---|---|
| Translate library error to application error | `new AppException(message, cause)` |
| No need to change exception type | Rethrow the caught exception directly |
| Need to add use case context | Wrap once at the application boundary |
| Preserve Jackson path | Pass `JsonMappingException` as the cause |
| Classify parse errors | Catch `JsonProcessingException` in the adapter |
| Classify source I/O errors | Use a separate application exception if distinct from bad payloads |
| Record stack trace | Pass the exception object to the logger |
| Return HTTP error | Stable error code/message, no cause returned |
| Preserve thread cancellation signal | Restore interrupt flag when translating `InterruptedException` |
| Resource cleanup failure | Preserve primary exception and suppressed exceptions |
| Verify cause | Assert `getCause()` and cause type/path |
| Critical JVM error | Do not catch `Error` to wrap into a business error |

## 23. Conclusion

Translating technical errors into application exceptions maintains the boundary between adapters and business logic. The new exception gives callers an appropriate name and context; the cause must preserve the original exception so stack traces, error types, Jackson reference paths, and diagnostic details are not lost.

Wrap errors using cause-accepting constructors, catch exact exception types inside narrow `try` blocks, and wrap only when adding value for callers. Log exception objects at the appropriate boundary, retain controlled diagnostic metadata, and expose only stable error codes/messages externally. Testing both cause chains and HTTP responses ensures the application remains easy to troubleshoot without leaking internal details to clients.
