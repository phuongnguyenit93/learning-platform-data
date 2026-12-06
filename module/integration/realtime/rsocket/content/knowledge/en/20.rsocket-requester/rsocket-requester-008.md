# Passing Data Type Information for Generics and Publishers

## Context: Codecs Need to Know the Type of Each Exchanged Value

RSocketRequester lets applications send and receive Java DTOs instead of manually manipulating byte buffers. When calling a route, the client supplies input data via data(...) and declares the response type via retrieveMono(...) or retrieveFlux(...). Spring uses the codecs in RSocketStrategies to convert between Java objects and RSocket payloads.

For simple types such as String, byte[], or a non-generic DTO, Spring can usually pick a codec based on the concrete class. However, Java uses type erasure: generic parameter info such as Reading in Envelope<Reading> is not always available at runtime if only Class<?> is passed. For a Publisher emitting multiple elements, Spring also needs to know the type of each element to select an encoder and serialize properly.

RSocketRequester provides two ways to pass type hints:

- **Class<?>** for a concrete element type without needing to retain generic type parameters.
- **ParameterizedTypeReference<?>** when the element type contains generics such as Envelope<Reading>, List<DeviceEvent>, or Map<String, Reading>.

Matching overloads exist on both the Publisher data-sending side and the response type declaration side. Using the right type hint helps codecs choose the proper encoding/decoding strategy, avoids losing generic information, and reduces repeated encoder lookups for every element in a stream.

## 1. Why Are Generic Types Lost at Runtime?

Java retains generic types primarily at compile time. For example, the following two variables have different declared types:

~~~java
List<Reading> readings;
List<DeviceEvent> events;
~~~

At runtime, however, both have the class List. If only List.class is passed, codecs cannot infer from that Class whether the elements inside are Reading or DeviceEvent.

The same situation occurs with a generic DTO:

~~~java
record ApiEnvelope<T>(
    String requestId,
    String status,
    T data
) {}

record Reading(
    String sensorId,
    long sequence,
    double temperature
) {}
~~~

The type ApiEnvelope<Reading> carries more information than ApiEnvelope.class. When decoding a response, if only the raw class is provided, the decoder lacks enough static type information to know that data must be converted to Reading. Depending on the codec and configuration, that field might be decoded as a Map or another generic container.

ParameterizedTypeReference allows retaining the full generic type inside a Type object that Spring can pass to the codec.

## 2. Type Overloads of RSocketRequester

### Sending Side: data(...)

RSocketRequester.RequestSpec has three main forms:

| Call | When to Use | Type Hint |
|---|---|---|
| data(Object data) | Send a single value or a Publisher | Spring infers from value/producer and codecs |
| data(Object producer, Class<?> elementClass) | Send a Publisher whose elements belong to a concrete class | Type of each element |
| data(Object producer, ParameterizedTypeReference<?> elementTypeRef) | Send a Publisher whose elements carry generic types | Full type of each element, including generics |

The two overloads taking a producer require the input to be a Reactive Streams Publisher or a producer type that Spring's ReactiveAdapterRegistry can convert to a Publisher, such as Mono or Flux.

Example with non-generic elements:

~~~java
Flux<Reading> readings = sensorService.readings("sensor-01");

Flux<IngestAck> acknowledgements = requester
    .route("sensor.readings.ingest")
    .data(readings, Reading.class)
    .retrieveFlux(IngestAck.class);
~~~

Reading.class is the type of each value emitted by the Publisher. Do not pass Flux.class or Publisher.class, because those are container types rather than the element type to encode.

The elementClass hint lets Spring look up a compatible encoder once before processing the stream, rather than checking types and looking up an encoder for every single element.

### Receiving Side: retrieveMono(...) and retrieveFlux(...)

When receiving responses, the client also needs to declare the target type:

| Call | Response Interaction | Response Type |
|---|---|---|
| retrieveMono(Class<T>) | Request-response | Single value T |
| retrieveMono(ParameterizedTypeReference<T>) | Request-response | Single generic value T |
| retrieveFlux(Class<T>) | Request-stream or request-channel | Multiple values T |
| retrieveFlux(ParameterizedTypeReference<T>) | Request-stream or request-channel | Multiple generic values T |

Example of receiving a response with a generic wrapper:

~~~java
Mono<ApiEnvelope<DeviceStatus>> status = requester
    .route("device.status")
    .data(new DeviceQuery("device-01"))
    .retrieveMono(
        new ParameterizedTypeReference<ApiEnvelope<DeviceStatus>>() {}
    );
~~~

Here, ApiEnvelope<DeviceStatus> is the type of a single response. ParameterizedTypeReference tells the decoder that the data field should be converted into DeviceStatus.

For a response stream:

~~~java
Flux<ApiEnvelope<Reading>> readings = requester
    .route("device.readings")
    .data(new DeviceQuery("device-01"))
    .retrieveFlux(
        new ParameterizedTypeReference<ApiEnvelope<Reading>>() {}
    );
~~~

Each response payload is decoded into an ApiEnvelope<Reading>.

## 3. How ParameterizedTypeReference Preserves Generic Types

ParameterizedTypeReference<T> uses the super type token technique. You create an anonymous subclass with a concrete generic type:

~~~java
ParameterizedTypeReference<ApiEnvelope<Reading>> readingEnvelopeType =
    new ParameterizedTypeReference<ApiEnvelope<Reading>>() {};
~~~

Spring reads the generic type declared on the subclass and preserves ApiEnvelope<Reading> as a Type. The type reference instance can be reused:

~~~java
Flux<ApiEnvelope<Reading>> readings = requester
    .route("device.readings")
    .data(new DeviceQuery("device-01"))
    .retrieveFlux(readingEnvelopeType);
~~~

Common type references include:

~~~java
// Wrapper containing a DTO.
new ParameterizedTypeReference<ApiEnvelope<Reading>>() {};

// An element that is a list of Reading.
new ParameterizedTypeReference<List<Reading>>() {};

// Map with String keys and Reading values.
new ParameterizedTypeReference<Map<String, Reading>>() {};

// Multi-level nested wrapper.
new ParameterizedTypeReference<ApiEnvelope<List<Reading>>>() {};
~~~

### Why Not Use ApiEnvelope.class?

The following only preserves the raw class:

~~~java
Mono<ApiEnvelope> result = requester
    .route("device.status")
    .retrieveMono(ApiEnvelope.class);
~~~

This declaration does not retain the type of T. If the server returns ApiEnvelope<Reading>, the decoder is only given ApiEnvelope.class; it lacks the concrete generic information to convert data to Reading in a type-safe manner.

Use a type reference instead:

~~~java
Mono<ApiEnvelope<Reading>> result = requester
    .route("device.status")
    .retrieveMono(
        new ParameterizedTypeReference<ApiEnvelope<Reading>>() {}
    );
~~~

### Do Not Create a Type Reference from an Unresolved Type Variable

A generic method like the following does not automatically preserve the concrete type of T:

~~~java
static <T> ParameterizedTypeReference<ApiEnvelope<T>> envelopeType() {
    return new ParameterizedTypeReference<ApiEnvelope<T>>() {};
}
~~~

If T is still just a type variable at the call site, the type reference may still hold the type variable rather than the actual type. For routes with known schemas, create the type reference where the concrete type is known, such as ApiEnvelope<Reading>. If a type must be constructed dynamically via reflection, supply an already resolved Type and construct ParameterizedTypeReference via forType(Type).

## 4. Passing a Single Generic Value

When sending a simple non-generic DTO, data(value) can be used directly. For a generic payload needing an explicit type hint, wrap the value in a single-element Mono and pass a ParameterizedTypeReference.

Example of a client sending an envelope containing a Reading and receiving an envelope containing a DeviceStatus:

~~~java
ApiEnvelope<Reading> command = new ApiEnvelope<>(
    "req-1001",
    "NEW",
    new Reading("sensor-01", 1042, 28.4)
);

Mono<ApiEnvelope<DeviceStatus>> result = requester
    .route("device.process-reading")
    .data(
        Mono.just(command),
        new ParameterizedTypeReference<ApiEnvelope<Reading>>() {}
    )
    .retrieveMono(
        new ParameterizedTypeReference<ApiEnvelope<DeviceStatus>>() {}
    );
~~~

Here there are two independent types:

- The type reference passed to data(...) describes the type of the request value emitted by Mono.
- The type reference passed to retrieveMono(...) describes the response type the client expects to receive.

The server can declare the handler with concrete types:

~~~java
@MessageMapping("device.process-reading")
Mono<ApiEnvelope<DeviceStatus>> process(
        @Payload ApiEnvelope<Reading> command) {
    return deviceService.process(command.data())
        .map(status -> new ApiEnvelope<>(
            command.requestId(),
            "PROCESSED",
            status
        ));
}
~~~

The handler signature tells Spring the input payload is ApiEnvelope<Reading> and the response is ApiEnvelope<DeviceStatus>. Avoid raw ApiEnvelope if business logic requires a concrete type on the data field.

If the input payload is not generic, such as DeviceQuery, continue using .data(new DeviceQuery(...)) as usual.

## 5. Passing a Publisher with Generic Elements

An important aspect of RSocketRequester is that data(...) accepts a Publisher. If the input is a multi-value Publisher, RSocketRequester can use request-channel when paired with a streaming response. Each emitted element becomes a request payload on the channel.

Example of a client sending a stream of envelopes containing Reading:

~~~java
Flux<ApiEnvelope<Reading>> readings = sensorService.readings("sensor-01")
    .map(reading -> new ApiEnvelope<>(
        "reading-" + reading.sequence(),
        "NEW",
        reading
    ));

Flux<ApiEnvelope<IngestAck>> acknowledgements = requester
    .route("sensor.readings.ingest")
    .data(
        readings,
        new ParameterizedTypeReference<ApiEnvelope<Reading>>() {}
    )
    .retrieveFlux(
        new ParameterizedTypeReference<ApiEnvelope<IngestAck>>() {}
    );
~~~

The type reference in data(...) describes a single element ApiEnvelope<Reading>, not the whole Flux. The type reference in retrieveFlux(...) describes a single response element ApiEnvelope<IngestAck>.

The server can accept a Publisher with the same generic type:

~~~java
@MessageMapping("sensor.readings.ingest")
Flux<ApiEnvelope<IngestAck>> ingest(
        @Payload Flux<ApiEnvelope<Reading>> readings) {
    return readings.concatMap(envelope ->
        ingestService.store(envelope.data())
            .map(ack -> new ApiEnvelope<>(
                envelope.requestId(),
                "ACCEPTED",
                ack
            ))
    );
}
~~~

Spring can inspect the generic signature of the Flux<ApiEnvelope<Reading>> parameter in the handler method and use it as the target type for each input payload. concatMap in the example processes sequentially and preserves acknowledgement order matching the received Readings.

### When the Publisher Element Is a Collection

Distinguish between these two cases:

~~~java
Flux<Reading> readings;
Flux<List<Reading>> batches;
~~~

Flux<Reading> emits one Reading per payload. Flux<List<Reading>> emits a list of Readings per payload. When using Flux<List<Reading>>, supply the full element type:

~~~java
Flux<List<Reading>> batches = batchService.readingBatches();

Flux<BatchAck> acknowledgements = requester
    .route("sensor.reading-batches")
    .data(
        batches,
        new ParameterizedTypeReference<List<Reading>>() {}
    )
    .retrieveFlux(BatchAck.class);
~~~

Do not confuse generics inside the element with the generic parameter of the Publisher itself. The Publisher is the emitter; the type reference describes the value emitted at each onNext.

## 6. Choosing the Interaction Model by Input and Output Cardinality

Data type and cardinality are two separate concerns:

- Type hints determine how each value is encoded/decoded.
- Cardinality determines the matching RSocket interaction model.

Spring RSocketRequester determines the interaction based on the cardinality of inputs and outputs:

| Input | Output | Interaction |
|---|---|---|
| Single value or Mono | Single value or Mono | Request-response |
| Single value or Mono | Flux | Request-stream |
| Flux or multi-value Publisher | Zero, one, or many responses | Request-channel; requester uses retrieveFlux |

Example of request-stream: one query and many responses:

~~~java
Flux<Reading> readings = requester
    .route("sensor.readings")
    .data(new DeviceQuery("sensor-01"))
    .retrieveFlux(Reading.class);
~~~

Example of request-channel: many commands and many acknowledgements:

~~~java
Flux<Command> commands = commandSource();

Flux<Ack> acknowledgements = requester
    .route("device.commands")
    .data(commands, Command.class)
    .retrieveFlux(Ack.class);
~~~

retrieveFlux(...) can execute either request-stream or request-channel depending on input cardinality. With request-channel, the responder can emit zero, one, or many responses; the requester still uses retrieveFlux to receive channel results. Conversely, retrieveMono(...) is for request-response and is invalid if the request input is a multi-value Publisher, because the requester API does not support many-to-one combinations. If a channel only consumes input without emitting response payloads, you can use response type Void and let the Flux complete after the data is consumed.

For fire-and-forget, use a single request value and send(). send() confirms that message sending completed on the client side; it does not confirm that the server successfully processed the business logic.

## 7. Combining Generic Types with Class and ParameterizedTypeReference Overloads

You can use this simple rule to pick an overload:

| Element Type to Send/Receive | Overload to Use |
|---|---|
| Reading | Reading.class |
| ApiEnvelope<Reading> | new ParameterizedTypeReference<ApiEnvelope<Reading>>() {} |
| List<Reading> | new ParameterizedTypeReference<List<Reading>>() {} |
| Map<String, DeviceStatus> | new ParameterizedTypeReference<Map<String, DeviceStatus>>() {} |
| ApiEnvelope<List<Reading>> | new ParameterizedTypeReference<ApiEnvelope<List<Reading>>>() {} |

Example of a simple stream using a Class hint:

~~~java
Flux<Reading> input = sensorService.readings(sensorId);

Flux<IngestAck> output = requester
    .route("sensor.ingest")
    .data(input, Reading.class)
    .retrieveFlux(IngestAck.class);
~~~

Example of a stream with a generic wrapper using ParameterizedTypeReference:

~~~java
Flux<ApiEnvelope<Reading>> input = sensorService.readings(sensorId)
    .map(reading -> ApiEnvelopeFactory.wrap(reading));

Flux<ApiEnvelope<IngestAck>> output = requester
    .route("sensor.ingest")
    .data(
        input,
        new ParameterizedTypeReference<ApiEnvelope<Reading>>() {}
    )
    .retrieveFlux(
        new ParameterizedTypeReference<ApiEnvelope<IngestAck>>() {}
    );
~~~

If there are no generic types, do not create a ParameterizedTypeReference just to replace a plain Class.

## 8. Codecs and MIME Types Must Still Match

Type hints do not replace codecs. ParameterizedTypeReference provides Java type information to Spring when selecting an encoder or decoder. Actual codecs must still support the agreed data format.

For example, if the payload is JSON, the application needs a JSON encoder and decoder in RSocketStrategies, and both client and server must agree on the data MIME type. If using protobuf or CBOR, the corresponding codecs are required.

~~~java
RSocketStrategies strategies = RSocketStrategies.builder()
    .encoders(encoders -> encoders.add(new Jackson2JsonEncoder()))
    .decoders(decoders -> decoders.add(new Jackson2JsonDecoder()))
    .build();
~~~

A ParameterizedTypeReference<ApiEnvelope<Reading>> does not send Java class names or generic signatures across the network. It is a local type hint on the encoding or decoding side. The remote peer must have its own compatible schema and handler types.

For instance, if the client decodes ApiEnvelope<Reading> while the server encodes a structure with different fields or data that is not a Reading, the type reference cannot repair the contract. Both sides must agree on payload structure, field names, formats, and schema versions.

## 9. Common Mistakes

| Practice | Consequence | How to Fix |
|---|---|---|
| Using ApiEnvelope.class for ApiEnvelope<Reading> | Loss of T's type information | Use ParameterizedTypeReference |
| Passing Flux.class as elementClass | Codec receives container type instead of element type | Pass Reading.class or element's type reference |
| Using data(publisher) for a generic stream without a type hint | Encoder may have to check types and look up encoders per element | Use Class or ParameterizedTypeReference overload |
| Using new ParameterizedTypeReference<T>() {} when T is unresolved | Type reference may hold the type variable instead of a concrete type | Create reference with concrete type at call site |
| Confusing a Publisher with a single payload | Sends multiple values while expecting request-response | Check cardinality and choose request-channel |
| Sending Flux and calling retrieveMono | Many-to-one combination is unsupported | Use retrieveFlux or replace input with a single value/Mono |
| Using Class for generic collections | Element type inside collection is unknown | Use ParameterizedTypeReference<List<...>> |
| Incompatible client type hint and server handler | Incorrect decoding or codec error | Align schemas and generic signatures |
| Thinking type reference is sent as protocol metadata | Confuses local hint with wire data | Treat type reference as local codec metadata |
| Codec does not support chosen MIME type | Cannot encode/decode even with right type hint | Configure matching encoders, decoders, and MIME type |
| Using raw Publisher or Flux in handler | Spring lacks explicit generic signature | Declare Flux<ConcreteGenericType> |

## 10. Testing Generic Payloads and Publishers

Both generic requests and responses should be tested. Unit tests for mappers or DTOs are insufficient to confirm RSocket codecs properly decode nested types.

### Testing Request-Response with a Generic Wrapper

~~~java
StepVerifier.create(
    requester.route("device.status")
        .data(new DeviceQuery("device-01"))
        .retrieveMono(
            new ParameterizedTypeReference<ApiEnvelope<DeviceStatus>>() {}
        )
)
.expectNextMatches(envelope ->
    envelope.data() instanceof DeviceStatus
        && envelope.data().deviceId().equals("device-01")
)
.verifyComplete();
~~~

This test verifies that the response is decoded into the concrete type rather than checking only a JSON string.

### Testing Request-Channel with a Generic Publisher

~~~java
Flux<ApiEnvelope<Reading>> input = Flux.just(
    new ApiEnvelope<>("event-1", "NEW",
        new Reading("sensor-01", 1, 25.5)),
    new ApiEnvelope<>("event-2", "NEW",
        new Reading("sensor-01", 2, 26.0))
);

StepVerifier.create(
    requester.route("sensor.readings.ingest")
        .data(
            input,
            new ParameterizedTypeReference<ApiEnvelope<Reading>>() {}
        )
        .retrieveFlux(
            new ParameterizedTypeReference<ApiEnvelope<IngestAck>>() {}
        )
)
.expectNextMatches(ack -> ack.data().accepted())
.expectNextMatches(ack -> ack.data().accepted())
.verifyComplete();
~~~

This is an integration test requiring a matching responder route. Beyond generic types, verify:

- Input and output payload counts.
- Element order if required by business logic.
- Errors when payloads violate the schema.
- Cancellation when the client stops receiving.
- Backpressure when the consumer processes slowly.
- Behavior with empty streams or early completion.

### Checking on the Server

Server handlers should use concrete generic signatures:

~~~java
@MessageMapping("sensor.readings.ingest")
Flux<ApiEnvelope<IngestAck>> ingest(
        @Payload Flux<ApiEnvelope<Reading>> input) {
    return input.map(envelope -> {
        Reading reading = envelope.data();
        return new ApiEnvelope<>(
            envelope.requestId(),
            "ACCEPTED",
            new IngestAck(reading.sequence(), true)
        );
    });
}
~~~

If the server declares only raw Flux, codecs lack complete element type metadata from the method signature. Keeping generic types in the method signature enables Spring to build type metadata for each payload.

## Conclusion

When using RSocketRequester with generics and Publishers, distinguish the type of an element from the type of the Publisher emitting it. data(Object) fits ordinary values or producers when Spring can infer; data(Object, Class<?>) provides a class hint for the element; data(Object, ParameterizedTypeReference<?>) preserves the full generic type of the element. On the receiving side, use retrieveMono or retrieveFlux with ParameterizedTypeReference when the response has generics.

Type hints only govern how codecs encode/decode; input and output cardinality determines request-response, request-stream, or request-channel. Declare concrete generics on both client and handler, align schemas/MIME types, avoid raw types, and test with RSocket integration tests to verify that nested objects decode accurately.

## References

- [Spring Framework RSocket reference](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [RSocketRequester.RequestSpec API, Spring Framework 6.2.7](https://docs.spring.io/spring-framework/docs/6.2.7/javadoc-api/org/springframework/messaging/rsocket/RSocketRequester.RequestSpec.html)
- [RSocketRequester.RetrieveSpec API, Spring Framework 6.2.7](https://docs.spring.io/spring-framework/docs/6.2.7/javadoc-api/org/springframework/messaging/rsocket/RSocketRequester.RetrieveSpec.html)
- [ParameterizedTypeReference API, Spring Framework 6.2.8](https://docs.spring.io/spring-framework/docs/6.2.8/javadoc-api/org/springframework/core/ParameterizedTypeReference.html)