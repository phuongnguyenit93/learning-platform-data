# Validating Input Data and Handling Decoding Errors

An RSocket request should enter business logic only after the server has decoded the payload into the expected data type and validated input conditions. In Spring RSocket, this process usually happens before the body of the `@MessageMapping` method is invoked: the framework selects a decoder based on the MIME type configuration, converts bytes into a Java object, applies Bean Validation if declared, and then passes the object to the handler.

Therefore, it is essential to distinguish decoding errors, validation errors, and business errors. Each type occurs at a different stage, with different handling and response strategies. If all of them are collapsed into a single generic exception or only handled with a `try/catch` inside the handler body, some errors will not be caught where expected.

## 1. Path of a Payload to `@MessageMapping`

An RSocket request has a data region and may have metadata. The data MIME type and metadata MIME type are negotiated during connection setup; Spring uses `RSocketStrategies` to select matching encoders/decoders.

Path of a typical request:

```text
RSocket frame
     |
     v
Separate data and metadata
     |
     v
Read route / locate @MessageMapping
     |
     v
Select Decoder by MIME type and parameter type
     |
     v
Convert bytes into Java DTO
     |
     v
Bean Validation (@Valid / @Validated)
     |
     v
Invoke @MessageMapping method body
     |
     v
Business checks / call service
     |
     v
Encode result and send response
```

Steps where errors can arise:

- Invalid route or metadata causes the request to fail to match a handler or fail metadata extraction.
- Unsupported MIME type or no suitable decoder exists.
- Invalid JSON, CBOR, or Protobuf, mismatched types, or inability to map onto the DTO.
- Payload missing required fields, fields out of range, or Bean Validation constraint violations.
- Structurally valid data that violates business rules, such as a device not belonging to the requester's tenant.

Decoding and validation errors occur during argument preparation. The `@MessageMapping` method body may not have been invoked yet, so a `try/catch` inside the method body cannot handle those errors.

## 2. Configuring Consistent Decoders and MIME Types

`RSocketStrategies` groups encoders, decoders, and metadata-related components. Client and server must agree on the data MIME type, metadata MIME type, and actual byte format transmitted.

Example of configuring JSON with Jackson:

```java
@Configuration
public class RSocketCodecConfiguration {

    @Bean
    RSocketStrategies rsocketStrategies() {
        return RSocketStrategies.builder()
                .encoders(encoders -> encoders.add(new Jackson2JsonEncoder()))
                .decoders(decoders -> decoders.add(new Jackson2JsonDecoder()))
                .build();
    }
}
```

The client can choose the data MIME type when building the requester:

```java
RSocketRequester requester = RSocketRequester.builder()
        .dataMimeType(MimeType.valueOf("application/json"))
        .rsocketStrategies(strategies)
        .tcp("localhost", 7000);
```

The server must also have a compatible decoder in `RSocketMessageHandler` or the corresponding Spring Boot configuration. The data MIME type declared in `SETUP` applies to data on that connection; do not send JSON while declaring CBOR, or configure incompatible formats on the two sides.

Spring Core provides basic codecs for `String`, `byte[]`, and `ByteBuffer`. JSON, CBOR, and Protobuf codecs typically require `spring-web` or appropriate starter dependencies. Spring Boot can auto-configure certain codecs depending on classpath dependencies; verify your application's actual configuration rather than assuming every format is enabled automatically.

Metadata has its own MIME type and decoders. For example, route metadata is supported by default in Spring; if custom metadata is added, register a decoder and map it via `MetadataExtractor`. Metadata decoding errors differ from DTO data decoding errors.

## 3. Designing DTOs with Input Constraints

DTOs should clearly express basic data conditions. For example, a device sending temperature readings:

```java
public record SensorReading(
        @NotBlank
        @Size(max = 64)
        String deviceId,

        @NotNull
        @DecimalMin("-40.0")
        @DecimalMax("125.0")
        BigDecimal temperatureC,

        @NotNull
        Instant measuredAt,

        @Size(max = 80)
        String source
) {}
```

These annotations validate conditions independent of the database or system state:

- `@NotBlank`: string must not be null, empty, or whitespace-only.
- `@Size`: bounds string length or collection size.
- `@NotNull`: value must be present.
- `@DecimalMin` and `@DecimalMax`: bounds decimal numeric values.
- `@Valid`: triggers recursive validation on nested objects.

If a DTO contains a nested object, annotate that field with `@Valid` so inner constraints are also checked:

```java
public record DeviceCommand(
        @NotBlank String commandId,
        @NotBlank String deviceId,
        @NotNull @Valid CommandOptions options
) {}

public record CommandOptions(
        @Min(1) @Max(10) int retryLimit,
        @NotNull Duration timeout
) {}
```

With Spring Boot 3 / Spring Framework 6 and later, use annotations from `jakarta.validation`. Older Spring Boot 2 projects typically use the `javax.validation` namespace; do not mix both namespaces in the same application. Include a Bean Validation implementation, usually the `spring-boot-starter-validation` dependency, so a validator is actually provided.

## 4. Enabling Bean Validation in Handlers

Place `@Valid` or `@Validated` on the payload parameter so Spring validates the DTO before calling the handler body:

```java
@Controller
public class SensorController {

    private final SensorService sensorService;

    public SensorController(SensorService sensorService) {
        this.sensorService = sensorService;
    }

    @MessageMapping("sensors.reading")
    public Mono<ReadingAccepted> receive(
            @Valid @Payload SensorReading reading) {

        return sensorService.store(reading)
                .map(id -> new ReadingAccepted(id, "ACCEPTED"));
    }
}
```

If the payload is invalid, Spring throws `MethodArgumentNotValidException` during argument resolution. `sensorService.store` is not invoked. This stops bad data right at the communication boundary.

`@Valid` is usually appropriate for annotation-based DTO validation. `@Validated` can be used when validation groups are needed. Do not treat DTO validation as a substitute for business checks: a `deviceId` can be properly formatted yet still not exist or not belong to the requester's access scope.

## 5. Classifying Decoding Errors and Validation Errors

These two error categories are often confused, yet they require different diagnostics:

| Error category | Stage | Example | Has business handler run? |
| --- | --- | --- | --- |
| Unsupported MIME type / decoder | Selecting decoder | Server lacks a decoder for the declared data format | No |
| Decode / conversion | Converting bytes to object | Missing brace in JSON, corrupt CBOR, unparseable Protobuf | No |
| Type mapping | Mapping to Java types | Field structure incompatible with DTO | No |
| Bean Validation | Checking constraints on DTO | Blank `deviceId`, temperature out of bounds | No |
| Business validation | Inside service or handler | Device does not exist, requester lacks control permission | Yes |

Possible exceptions depending on codec and Spring version:

- `DecodingException` from Spring Core codecs when a decoder cannot decode bytes.
- `MessageConversionException` when the message conversion layer cannot convert a payload to the target type.
- `MethodArgumentNotValidException` when Bean Validation fails during parameter resolution.
- Application-defined business exceptions, such as `DeviceNotFoundException` or `DeviceAccessDeniedException`.

The actual exception may be wrapped inside another exception. When classifying, inspect the cause chain and log the root exception type; do not rely on matching `getMessage()` strings.

## 6. Standardizing Error Responses with `@MessageExceptionHandler`

Spring Messaging supports `@MessageExceptionHandler` to handle exceptions raised during processing of a mapped message. Handlers can be placed in the same controller or inside `@ControllerAdvice` to share across controllers.

Design a stable error DTO:

```java
public record ApiError(
        String code,
        String message,
        String correlationId,
        List<String> invalidFields
) {}
```

Example of handling validation errors:

```java
@MessageExceptionHandler
public Mono<ApiError> handleValidation(MethodArgumentNotValidException ex) {
    List<String> fields = ex.getBindingResult() == null
            ? List.of()
            : ex.getBindingResult().getFieldErrors().stream()
                    .map(FieldError::getField)
                    .distinct()
                    .toList();

    return Mono.just(new ApiError(
            "INVALID_PAYLOAD",
            "Submitted data is invalid.",
            UUID.randomUUID().toString(),
            fields
    ));
}
```

Example of handling decoding errors:

```java
@MessageExceptionHandler({DecodingException.class, MessageConversionException.class})
public Mono<ApiError> handleDecode(Exception ex) {
    return Mono.just(new ApiError(
            "MALFORMED_PAYLOAD",
            "Unable to read submitted data. Check the payload format.",
            UUID.randomUUID().toString(),
            List.of()
    ));
}
```

Example of handling business errors:

```java
@MessageExceptionHandler(DeviceNotFoundException.class)
public Mono<ApiError> handleDeviceNotFound(DeviceNotFoundException ex) {
    return Mono.just(new ApiError(
            "DEVICE_NOT_FOUND",
            "Requested device was not found.",
            UUID.randomUUID().toString(),
            List.of("deviceId")
    ));
}
```

`@MessageExceptionHandler` can handle exceptions within the scope of a mapped handler, including errors while Spring prepares parameters. However, transport errors, frame/protocol errors, connection setup errors, or errors occurring before a mapped handler is identified must be observed and handled at the appropriate RSocket/server layer; do not assume controller advice can turn every connection error into a response DTO.

## 7. Distinguishing Error Payloads from Stream-Terminating Errors

When returning `ApiError` from `@MessageExceptionHandler`, the client can receive a response payload per the application contract. That is a data-level error representation, unlike an RSocket/Reactive Streams terminal error signal.

Choose conventions by interaction:

| Interaction | Representation to consider |
| --- | --- |
| Request-Response | Can return `ApiError` as a response payload if the API clearly defines that the client must check `code` |
| Request-Stream | If the error prevents the stream from continuing, emit a terminal error; if the stream should continue, model the error as a typed event item |
| Request-Channel | Distinguish a single command error from a channel-wide error; a command error can be a `FAILED` event, while severe errors can terminate the channel |
| Fire-and-Forget | No response payload exists to return errors for that request; rely on logs/metrics or a separate verification channel |

In particular, Fire-and-Forget has no business response path. The client's `Mono<Void>` indicates that the send operation completed per the API, not that the server decoded, validated, or processed it successfully. If the caller needs to know whether data was rejected, use Request-Response or design a dedicated lookup/status route.

## 8. Do Not Leak Data in Decoding Errors

Public error messages should give the client enough information to fix the request without exposing sensitive content or implementation details.

Do not return directly:

- Stack traces, internal class names, or source file paths.
- Entire raw JSON/CBOR/Protobuf input.
- Sensitive field values such as tokens, passwords, identifiers, or private device data.
- Table names, SQL queries, hostnames, or downstream service details.
- Verbatim exception messages from Jackson or codecs if those strings may contain input data.

Instead, return stable error codes such as `MALFORMED_PAYLOAD`, `INVALID_PAYLOAD`, `UNSUPPORTED_DATA_FORMAT`, or `DEVICE_NOT_FOUND`. You may return the list of invalid field names if those names are safe to expose; do not return `FieldError.getRejectedValue()`.

On the server side, write structured logs with route, interaction, correlation ID, root exception type, and error code. Only log a sanitized slice of the payload when truly needed for investigation. Enforce log size limits and escape control characters to prevent log injection.

## 9. Business Validation After Bean Validation

Bean Validation checks structure and simple constraints. Rules requiring state lookups or authorization must live in the service/domain layer.

Example:

```java
public Mono<ReadingAccepted> store(SensorReading reading) {
    return deviceRepository.findById(reading.deviceId())
            .switchIfEmpty(Mono.error(new DeviceNotFoundException()))
            .flatMap(device -> authorizationService
                    .canPublish(reading.deviceId())
                    .filter(Boolean::booleanValue)
                    .switchIfEmpty(Mono.error(new DeviceAccessDeniedException()))
                    .then(readingRepository.save(reading)))
            .map(saved -> new ReadingAccepted(saved.id(), "ACCEPTED"));
}
```

The handler only coordinates:

```java
@MessageMapping("sensors.reading")
public Mono<ReadingAccepted> receive(@Valid SensorReading reading) {
    return sensorService.store(reading);
}
```

Do not trust self-declared `deviceId`, tenant ID, or user ID in data/metadata. Use the authenticated identity from the security context to determine permissions, and check access against the actual resource.

## 10. Handling Stream and Channel Data

With Request-Stream or Request-Channel, each element can be decoded and validated individually. Define a policy when one element is invalid:

- **Stop the entire stream:** suitable when an invalid element makes the communication state untrustworthy.
- **Report an error for that element and continue:** suitable when each message is independent and the client needs to keep sending/receiving valid elements.
- **Quarantine the bad element:** record the failed event to a dead-letter store or separate storage for investigation, with bounded resources.

Example of a device control channel representing per-command results:

```java
@MessageMapping("devices.commands")
public Flux<CommandResult> commands(Flux<DeviceCommand> input) {
    return input.concatMap(command -> deviceService.execute(command)
            .map(result -> CommandResult.completed(command.commandId(), result))
            .onErrorResume(DeviceCommandRejectedException.class, error ->
                    Mono.just(CommandResult.rejected(
                            command.commandId(), "COMMAND_REJECTED"))));
}
```

This is an example of a business error where the channel can continue. How Bean Validation applies to individual reactive elements depends on how Spring resolves and decodes the publisher in the version being used; test explicitly with an invalid item in the middle of valid items. If deterministic per-item control is required, decode to DTOs and invoke `Validator` inside the pipeline before passing to the service.

Example of validating each element manually inside the pipeline:

```java
public Flux<CommandResult> commands(Flux<DeviceCommand> input) {
    return input.concatMap(command -> Mono.defer(() -> {
        Set<ConstraintViolation<DeviceCommand>> violations =
                validator.validate(command);

        if (!violations.isEmpty()) {
            return Mono.just(CommandResult.invalid(
                    command.commandId(), "INVALID_COMMAND"));
        }

        return deviceService.execute(command)
                .map(result -> CommandResult.completed(command.commandId(), result));
    }));
}
```

In production code, also handle the case where `commandId` itself is invalid or null before using it to build an error result. Do not echo the raw invalid payload back in the response event.

## 11. Testing Decoding, Validation, and Error Mapping

Separate tests by stage so you know where failures happen.

| Case | How to test | Expected outcome |
| --- | --- | --- |
| Valid JSON | Send normal DTO | Handler is invoked and returns result |
| Malformed JSON | Send raw bytes with JSON MIME type | Receive `MALFORMED_PAYLOAD` error per contract |
| Unsupported MIME type | Use a MIME type without a decoder | Request rejected cleanly; diagnostic log recorded |
| Missing field or type mismatch | Send JSON that cannot map to DTO | Decode/conversion error; handler body does not run |
| Bean Validation fails | Send decodable DTO violating constraints | Receive `INVALID_PAYLOAD`; service is not called |
| Business error | Send valid DTO with non-existent device | Receive `DEVICE_NOT_FOUND` |
| Sensitive data | Send mock token in wrong field | Response/logs do not leak token |
| Stream with one bad item | Send bad item among valid items | Continuation/termination matches chosen policy |
| Fire-and-Forget | Send bad payload via FNF | Do not expect error response; verify server logs/metrics |

Example of testing a validation error over Request-Response:

```java
StepVerifier.create(requester
        .route("sensors.reading")
        .data(new SensorReading("", new BigDecimal("300"), Instant.now(), null))
        .retrieveMono(ApiError.class))
        .assertNext(error -> {
            assertThat(error.code()).isEqualTo("INVALID_PAYLOAD");
            assertThat(error.invalidFields()).contains("deviceId", "temperatureC");
        })
        .verifyComplete();
```

This example assumes the API returns `ApiError` as a response payload via `@MessageExceptionHandler`. If the system uses a terminal RSocket error instead of an error payload, the test must use `expectError...` and assert the corresponding error code.

To test decoding failures, send a `byte[]` that is not valid JSON while the connection declares `application/json` as its data MIME type, then verify error mapping. Passing a normal DTO via `.data(dto)` will not produce malformed JSON because the encoder serializes a valid object.

Besides client-side results, verify that the mocked service is never invoked when decoding or Bean Validation fails. This proves the request is blocked before reaching business logic.

## 12. Implementation Checklist

- [ ] Client and server agree on data MIME type, metadata MIME type, and codecs.
- [ ] `RSocketStrategies` has decoders for all supported payload types.
- [ ] DTOs have appropriate constraints and `@Valid` for nested objects.
- [ ] Bean Validation dependency is present and the validator is active.
- [ ] Handler contains no logic attempting to catch decoding errors that happen before the method body runs.
- [ ] `@MessageExceptionHandler` maps validation, decoding, and business errors into a stable contract.
- [ ] Errors occurring before a route/handler is resolved are observed at the protocol/server layer.
- [ ] Stack traces, raw payloads, rejected values, or secrets are never returned to clients.
- [ ] Permissions and resource state are checked in the service/domain layer.
- [ ] Clearly define whether streams/channels continue with an error event or terminate with a terminal error.
- [ ] Do not expect Fire-and-Forget to return business errors to clients.
- [ ] Integration tests cover malformed payloads, wrong MIME types, validation failures, and business failures.

Input validation and decoding error handling are part of the RSocket contract. Let decoders convert bytes into typed objects, Bean Validation check basic constraints, services enforce business rules, and exception handlers standardize responses. Clearly separating each stage allows the system to reject invalid data early, provide useful errors to clients, and keep technical details in internal logs.

## References

- [Spring Framework — RSocket](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Spring Framework — `PayloadMethodArgumentResolver`](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/messaging/handler/annotation/support/PayloadMethodArgumentResolver.html)
- [Spring Framework — `MethodArgumentNotValidException`](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/messaging/handler/annotation/support/MethodArgumentNotValidException.html)
- [Spring Framework — `MessageMapping`](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/messaging/handler/annotation/MessageMapping.html)
