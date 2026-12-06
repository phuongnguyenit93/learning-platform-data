# Building a Pair of Java RSocket Applications to Observe the Four Interaction Models

In this hands-on lab, you will build two independent Java processes: an RSocket server that receives messages and an RSocket client that sends requests. The two processes exchange data over TCP using the four RSocket interaction models: request-response, fire-and-forget, request-stream, and request-channel. You will run tests for the handlers, start each process, observe the logs, and try replacing TCP with WebSocket.

RSocket is well suited for asynchronous, bidirectional, and reactive communication. A single connection can carry multiple concurrent interaction streams; each route identifies the operation handled by the server. Reactor provides `Mono` for zero or one element and `Flux` for a sequence of elements, while propagating demand signals to regulate the stream.

## 1. Learning Outcomes

After completing this lab, you will be able to:

- Create a Maven project consisting of a shared contract, server, and client.
- Configure an RSocket server listening on TCP and create a requester from the client.
- Implement four handlers with distinct routes.
- Send a request-response, a fire-and-forget, a request-stream, and a request-channel interaction.
- Use `StepVerifier` to verify results and element ordering at the handler layer.
- Distinguish between sending a fire-and-forget message and receiving business confirmation.
- Observe the stream lifecycle through logs, stop the applications, and release ports.

Deployment model:

~~~text
+--------------------------+             TCP :7000
| rsocket-client           |  ==================================>
| RSocketRequester         |  <==================================
|                          |             RSocket
|  request-response        |
|  fire-and-forget         |             +------------------------+
|  request-stream          |             | rsocket-server         |
|  request-channel         |             | @MessageMapping        |
+--------------------------+             | Mono / Flux handlers   |
                                         +------------------------+
~~~

## 2. Environment Setup

Use JDK 21 and Maven 3.9 or later. You can verify them with:

~~~bash
java -version
mvn -version
~~~

The example in this lab pins Spring Boot 3.4.2, Java 21, and the Reactor library version managed by Spring Boot. Pinning versions ensures the entire team runs the same configuration. When upgrading Spring Boot, update the version in the root POM and re-run all tests.

The TCP server uses port 7000. Ensure this port is not occupied by another process and that the client can connect to `localhost`.

## 3. Creating the Project Structure

Create the `rsocket-lab` directory with the following structure:

~~~text
rsocket-lab/
├── pom.xml
├── rsocket-contract/
│   ├── pom.xml
│   └── src/main/java/dev/rsocketlab/contract/Messages.java
├── rsocket-server/
│   ├── pom.xml
│   ├── src/main/java/dev/rsocketlab/server/ServerApplication.java
│   ├── src/main/java/dev/rsocketlab/server/GreetingController.java
│   ├── src/main/resources/application.yml
│   └── src/test/java/dev/rsocketlab/server/GreetingControllerTest.java
└── rsocket-client/
    ├── pom.xml
    ├── src/main/java/dev/rsocketlab/client/ClientApplication.java
    ├── src/main/java/dev/rsocketlab/client/RSocketDemoRunner.java
    └── src/main/resources/application.yml
~~~

The contract holds the data types serialized over the network. Both server and client depend on the contract to avoid defining two separate DTOs that could drift out of sync.

### 3.1. Root POM

Create `pom.xml` in the `rsocket-lab` directory:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.4.2</version>
        <relativePath/>
    </parent>

    <groupId>dev.rsocketlab</groupId>
    <artifactId>rsocket-lab</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>pom</packaging>

    <properties>
        <java.version>21</java.version>
    </properties>

    <modules>
        <module>rsocket-contract</module>
        <module>rsocket-server</module>
        <module>rsocket-client</module>
    </modules>
</project>
~~~

The root POM manages Spring Boot and Java for all three modules. Do not place the Spring Boot packaging plugin here because the contract is only a library JAR, not an application with a main class.

### 3.2. Contract Module

File `rsocket-contract/pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>dev.rsocketlab</groupId>
        <artifactId>rsocket-lab</artifactId>
        <version>1.0.0-SNAPSHOT</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>rsocket-contract</artifactId>
</project>
~~~

File `rsocket-contract/src/main/java/dev/rsocketlab/contract/Messages.java`:

~~~java
package dev.rsocketlab.contract;

import java.time.Instant;

public final class Messages {

    private Messages() {
    }

    public record GreetingRequest(String name) {
    }

    public record StreamRequest(String name, int count) {
    }

    public record ChannelEvent(String name, int sequence) {
    }

    public record GreetingReply(String message, int sequence, Instant createdAt) {
    }
}
~~~

The records serve as the lab payloads:

| Data Type | Used In | Meaning |
|---|---|---|
| GreetingRequest | Request-response, fire-and-forget | A single greeting |
| StreamRequest | Request-stream | Name and number of items the server should emit |
| ChannelEvent | Request-channel | A single client input event |
| GreetingReply | Responses carrying data | Content, sequence number, and creation timestamp |

The application uses JSON to encode the records. The `createdAt` field helps observe when the server creates each item; it is not a clock for measuring exact network latency.

## 4. Building the RSocket Server

### 4.1. Declaring Dependencies

File `rsocket-server/pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>dev.rsocketlab</groupId>
        <artifactId>rsocket-lab</artifactId>
        <version>1.0.0-SNAPSHOT</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>rsocket-server</artifactId>

    <dependencies>
        <dependency>
            <groupId>dev.rsocketlab</groupId>
            <artifactId>rsocket-contract</artifactId>
            <version>1.0.0-SNAPSHOT</version>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-rsocket</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-json</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-test</artifactId>
            <scope>test</scope>
        </dependency>
        <dependency>
            <groupId>io.projectreactor</groupId>
            <artifactId>reactor-test</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
~~~

`spring-boot-starter-rsocket` provides Spring's RSocket integration. `spring-boot-starter-json` provides the JSON encoder and decoder. `spring-boot-starter-test` and `reactor-test` are for testing only.

### 4.2. Entry Point

File `rsocket-server/src/main/java/dev/rsocketlab/server/ServerApplication.java`:

~~~java
package dev.rsocketlab.server;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ServerApplication {

    public static void main(String[] args) {
        SpringApplication.run(ServerApplication.class, args);
    }
}
~~~

### 4.3. Configuring the TCP Transport

File `rsocket-server/src/main/resources/application.yml`:

~~~yaml
spring:
  application:
    name: rsocket-server
  rsocket:
    server:
      transport: tcp
      port: 7000

logging:
  level:
    dev.rsocketlab: INFO
    io.rsocket: INFO
    org.springframework.messaging.rsocket: DEBUG
~~~

The server listens for RSocket directly on TCP port 7000. This is an RSocket port, not an HTTP endpoint. When the client connects over TCP, it does not send an HTTP request to this port.

### 4.4. Implementing the Four Handlers

File `rsocket-server/src/main/java/dev/rsocketlab/server/GreetingController.java`:

~~~java
package dev.rsocketlab.server;

import dev.rsocketlab.contract.Messages.ChannelEvent;
import dev.rsocketlab.contract.Messages.GreetingReply;
import dev.rsocketlab.contract.Messages.GreetingRequest;
import dev.rsocketlab.contract.Messages.StreamRequest;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.stereotype.Controller;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

import java.time.Duration;
import java.time.Instant;

@Controller
public class GreetingController {

    private static final Logger log =
            LoggerFactory.getLogger(GreetingController.class);

    @MessageMapping("greeting.request-response")
    public Mono<GreetingReply> requestResponse(GreetingRequest request) {
        return Mono.fromSupplier(() ->
                        reply(request.name(), 1, "request-response"))
                .doOnSuccess(reply ->
                        log.info("request-response completed for name={}",
                                request.name()))
                .doOnError(error ->
                        log.error("request-response failed", error));
    }

    @MessageMapping("greeting.fire-and-forget")
    public Mono<Void> fireAndForget(GreetingRequest request) {
        return Mono.fromRunnable(() ->
                        log.info("fire-and-forget received for name={}",
                                request.name()))
                .doOnError(error ->
                        log.error("fire-and-forget handler failed", error));
    }

    @MessageMapping("greeting.request-stream")
    public Flux<GreetingReply> requestStream(StreamRequest request) {
        if (request.count() < 1 || request.count() > 10) {
            return Flux.error(
                    new IllegalArgumentException("count must be between 1 and 10"));
        }

        return Flux.range(1, request.count())
                .delayElements(Duration.ofMillis(250))
                .map(sequence ->
                        reply(request.name(), sequence, "request-stream"))
                .doOnSubscribe(subscription ->
                        log.info("request-stream started for name={}, count={}",
                                request.name(), request.count()))
                .doOnComplete(() ->
                        log.info("request-stream completed for name={}",
                                request.name()))
                .doOnError(error ->
                        log.error("request-stream failed", error))
                .doFinally(signal ->
                        log.info("request-stream finished with signal={}", signal));
    }

    @MessageMapping("greeting.request-channel")
    public Flux<GreetingReply> requestChannel(Flux<ChannelEvent> events) {
        return events
                .concatMap(event ->
                        Mono.delay(Duration.ofMillis(100))
                                .map(ignored ->
                                        reply(event.name(), event.sequence(),
                                                "request-channel")))
                .doOnSubscribe(subscription ->
                        log.info("request-channel started"))
                .doOnComplete(() ->
                        log.info("request-channel completed"))
                .doOnError(error ->
                        log.error("request-channel failed", error))
                .doFinally(signal ->
                        log.info("request-channel finished with signal={}", signal));
    }

    private GreetingReply reply(String name, int sequence, String mode) {
        return new GreetingReply(
                "Hello " + name + " (" + mode + ")",
                sequence,
                Instant.now());
    }
}
~~~

Each `MessageMapping` annotation binds a route to a handler. The client must send the exact route, including dots and word order.

| Route | Handler Type | Model | Behavior |
|---|---|---|---|
| greeting.request-response | Mono<GreetingReply> | Request-response | Receives one request, returns one reply |
| greeting.fire-and-forget | Mono<Void> | Fire-and-forget | Receives payload and logs it, returns no payload |
| greeting.request-stream | Flux<GreetingReply> | Request-stream | Receives one request, emits multiple replies |
| greeting.request-channel | Flux<GreetingReply> taking Flux<ChannelEvent> | Request-channel | Receives an event stream and emits a reply stream |

In request-channel, the client can keep sending events while the server is emitting results. `concatMap` processes each event in order and waits for the previous event's work to finish before starting the next one. This makes ordering clear and avoids unbounded concurrency in the lab.

Request-stream limits `count` from 1 to 10 so test inputs have a clear range. `delayElements` slows down each item so you can observe the stream; in a real application, delays typically come from I/O or business logic rather than an artificial timer.

## 5. Testing Handlers on the Server

File `rsocket-server/src/test/java/dev/rsocketlab/server/GreetingControllerTest.java`:

~~~java
package dev.rsocketlab.server;

import dev.rsocketlab.contract.Messages.ChannelEvent;
import dev.rsocketlab.contract.Messages.GreetingRequest;
import dev.rsocketlab.contract.Messages.StreamRequest;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

import static org.assertj.core.api.Assertions.assertThat;

class GreetingControllerTest {

    private final GreetingController controller = new GreetingController();

    @Test
    void requestResponseReturnsOneReply() {
        StepVerifier.create(
                        controller.requestResponse(new GreetingRequest("Lan")))
                .assertNext(reply -> {
                    assertThat(reply.message()).contains("Lan");
                    assertThat(reply.sequence()).isEqualTo(1);
                    assertThat(reply.createdAt()).isNotNull();
                })
                .verifyComplete();
    }

    @Test
    void fireAndForgetHandlerCompletesWithoutAReply() {
        StepVerifier.create(
                        controller.fireAndForget(new GreetingRequest("Minh")))
                .verifyComplete();
    }

    @Test
    void requestStreamEmitsTheRequestedNumberOfReplies() {
        StepVerifier.create(
                        controller.requestStream(new StreamRequest("An", 3)))
                .assertNext(reply -> assertThat(reply.sequence()).isEqualTo(1))
                .assertNext(reply -> assertThat(reply.sequence()).isEqualTo(2))
                .assertNext(reply -> assertThat(reply.sequence()).isEqualTo(3))
                .verifyComplete();
    }

    @Test
    void requestStreamRejectsAnInvalidCount() {
        StepVerifier.create(
                        controller.requestStream(new StreamRequest("An", 0)))
                .expectError(IllegalArgumentException.class)
                .verify();
    }

    @Test
    void requestChannelReturnsOneReplyPerInputInOrder() {
        Flux<ChannelEvent> events = Flux.just(
                new ChannelEvent("Lan", 1),
                new ChannelEvent("Minh", 2),
                new ChannelEvent("An", 3));

        StepVerifier.create(controller.requestChannel(events))
                .assertNext(reply -> assertThat(reply.sequence()).isEqualTo(1))
                .assertNext(reply -> assertThat(reply.sequence()).isEqualTo(2))
                .assertNext(reply -> assertThat(reply.sequence()).isEqualTo(3))
                .verifyComplete();
    }
}
~~~

`StepVerifier` subscribes to the Publisher and asserts signals in order. These tests verify the reactive handler logic; they do not open a socket or verify payload serialization over the network. Running the pair of processes in the next section serves as the end-to-end verification of this lab.

## 6. Building the RSocket Client

### 6.1. Declaring Dependencies

File `rsocket-client/pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://www.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>dev.rsocketlab</groupId>
        <artifactId>rsocket-lab</artifactId>
        <version>1.0.0-SNAPSHOT</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>rsocket-client</artifactId>

    <dependencies>
        <dependency>
            <groupId>dev.rsocketlab</groupId>
            <artifactId>rsocket-contract</artifactId>
            <version>1.0.0-SNAPSHOT</version>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-rsocket</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-json</artifactId>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
~~~

### 6.2. Client Entry Point

File `rsocket-client/src/main/java/dev/rsocketlab/client/ClientApplication.java`:

~~~java
package dev.rsocketlab.client;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ClientApplication {

    public static void main(String[] args) {
        SpringApplication.run(ClientApplication.class, args);
    }
}
~~~

### 6.3. Configuring the Connection Target

File `rsocket-client/src/main/resources/application.yml`:

~~~yaml
spring:
  application:
    name: rsocket-client
  main:
    web-application-type: none

demo:
  rsocket:
    host: localhost
    port: 7000

logging:
  level:
    dev.rsocketlab: INFO
    io.rsocket: INFO
~~~

The client is a command-line application and does not need an HTTP server. Host and port are read from configuration so the target endpoint can be changed when running in another environment.

### 6.4. Creating the Requester and Calling the Four Routes

File `rsocket-client/src/main/java/dev/rsocketlab/client/RSocketDemoRunner.java`:

~~~java
package dev.rsocketlab.client;

import dev.rsocketlab.contract.Messages.ChannelEvent;
import dev.rsocketlab.contract.Messages.GreetingReply;
import dev.rsocketlab.contract.Messages.GreetingRequest;
import dev.rsocketlab.contract.Messages.StreamRequest;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.CommandLineRunner;
import org.springframework.core.env.Environment;
import org.springframework.messaging.rsocket.RSocketRequester;
import org.springframework.stereotype.Component;
import reactor.core.publisher.Flux;

import java.time.Duration;

@Component
public class RSocketDemoRunner implements CommandLineRunner {

    private static final Logger log =
            LoggerFactory.getLogger(RSocketDemoRunner.class);
    private static final Duration REQUEST_TIMEOUT = Duration.ofSeconds(10);

    private final RSocketRequester requester;

    public RSocketDemoRunner(
            RSocketRequester.Builder builder,
            Environment environment) {

        String host = environment.getProperty(
                "demo.rsocket.host", "localhost");
        int port = environment.getProperty(
                "demo.rsocket.port", Integer.class, 7000);

        this.requester = builder.tcp(host, port);
    }

    @Override
    public void run(String... args) {
        requestResponse();
        fireAndForget();
        requestStream();
        requestChannel();
    }

    private void requestResponse() {
        log.info("=== REQUEST-RESPONSE ===");

        requester.route("greeting.request-response")
                .data(new GreetingRequest("Lan"))
                .retrieveMono(GreetingReply.class)
                .doOnNext(reply -> log.info("RR reply: {}", reply))
                .block(REQUEST_TIMEOUT);
    }

    private void fireAndForget() {
        log.info("=== FIRE-AND-FORGET ===");

        requester.route("greeting.fire-and-forget")
                .data(new GreetingRequest("Minh"))
                .send()
                .block(REQUEST_TIMEOUT);

        log.info("FNF send completed locally; inspect the server log");
    }

    private void requestStream() {
        log.info("=== REQUEST-STREAM ===");

        requester.route("greeting.request-stream")
                .data(new StreamRequest("An", 5))
                .retrieveFlux(GreetingReply.class)
                .doOnNext(reply -> log.info("STREAM item: {}", reply))
                .blockLast(REQUEST_TIMEOUT);
    }

    private void requestChannel() {
        log.info("=== REQUEST-CHANNEL ===");

        Flux<ChannelEvent> outgoingEvents = Flux.range(1, 5)
                .map(sequence -> new ChannelEvent("Binh", sequence))
                .delayElements(Duration.ofMillis(150));

        requester.route("greeting.request-channel")
                .data(outgoingEvents, ChannelEvent.class)
                .retrieveFlux(GreetingReply.class)
                .doOnNext(reply -> log.info("CHANNEL item: {}", reply))
                .blockLast(REQUEST_TIMEOUT);
    }
}
~~~

Spring Boot provides `RSocketRequester.Builder`. The builder opens a TCP connection to the configured host and port. Each `route` call creates a request spec; `data` sets the input payload, while `retrieveMono`, `retrieveFlux`, or `send` specifies how the client receives the result.

What to observe in fire-and-forget: `send()` has no reply type and does not wait for a business confirmation from the server handler. When `Mono<Void>` completes on the client, it indicates that the client-side send operation has completed according to the API; it does not prove that server-side processing has finished. In the lab, check the server logs to verify that the handler received the payload.

In request-channel, `data` accepts a `Publisher` along with its element type. The client emits five `ChannelEvent` items 150 ms apart; the server processes them sequentially and emits five `GreetingReply` items back. Both data directions coexist within a single interaction.

## 7. Building and Running the Two Processes

Open a first terminal in the `rsocket-lab` directory and package all modules:

~~~bash
mvn clean verify
~~~

This command compiles the contract, server, and client, and runs the server tests. Once the build succeeds, the two applications can be launched from their executable JARs.

Start the server first:

~~~bash
java -jar rsocket-server/target/rsocket-server-1.0.0-SNAPSHOT.jar
~~~

Keep the server terminal open. Once the server has started and is listening on port 7000, open a second terminal in the `rsocket-lab` directory:

~~~bash
java -jar rsocket-client/target/rsocket-client-1.0.0-SNAPSHOT.jar
~~~

The client invokes the four routes sequentially and then exits. The server continues running to accept further connections.

### 7.1. Expected Results

The client logs should show the following groups:

- REQUEST-RESPONSE: one `RR reply` line.
- FIRE-AND-FORGET: a message indicating the send completed locally on the client.
- REQUEST-STREAM: five `STREAM item` lines with sequences 1 through 5.
- REQUEST-CHANNEL: five `CHANNEL item` lines with sequences 1 through 5.

The server logs should contain `request-response completed`, `fire-and-forget received`, `request-stream started/completed`, and `request-channel started/completed`. For fire-and-forget, the server log is the lab evidence that the handler ran.

Timestamps between client and server logs may interleave because the two processes run independently. Correlate by route and sequence rather than expecting every log line to appear in a fixed global order.

## 8. Trying the WebSocket Transport

TCP is well suited for direct Java service-to-service connections. When traffic must pass through HTTP infrastructure or a reverse proxy that supports WebSocket, RSocket can run over WebSocket. The server needs transport and mapping-path configuration.

Create `rsocket-server/src/main/resources/application-ws.yml`:

~~~yaml
spring:
  rsocket:
    server:
      transport: websocket
      mapping-path: /rsocket
      port: 8080
~~~

Start the server with the `ws` profile:

~~~bash
java -jar rsocket-server/target/rsocket-server-1.0.0-SNAPSHOT.jar --spring.profiles.active=ws
~~~

In `RSocketDemoRunner`, replace the TCP requester line with a WebSocket connection:

~~~java
this.requester = builder
        .websocket(java.net.URI.create("ws://localhost:8080/rsocket"))
        .block(Duration.ofSeconds(5));
~~~

The `websocket` method returns `Mono<RSocketRequester>`, so the example waits up to five seconds to establish the connection. Keep all route invocation methods unchanged; payloads and handlers are transport-independent. Rebuild the client and run it as before.

When switching back to TCP, restore `builder.tcp(host, port)`, stop the WebSocket server, and start the server with the default configuration. A single server instance in this lab listens on one transport at a time.

## 9. Observability and Diagnostics

### 9.1. Observing Interaction Lifecycles

The logs in `GreetingController` record when handlers start, complete, fail, or terminate due to other signals. For streams and channels, `doFinally` can receive signals such as `ON_COMPLETE`, `ON_ERROR`, or `CANCEL`. `CANCEL` typically appears when the receiver cancels the subscription or the connection closes before the stream completes.

To view more detailed RSocket logs, temporarily raise log levels in `application.yml`:

~~~yaml
logging:
  level:
    io.rsocket: DEBUG
    org.springframework.messaging.rsocket: TRACE
~~~

`TRACE` can generate heavy logging; enable it only during investigation and revert to `INFO` afterward.

### 9.2. Interpreting Symptoms by Model

| Symptom | Where to Check First | Common Causes |
|---|---|---|
| Client reports connection refused | Host, port, server status | Server not running, wrong port, or blocked port |
| Handler not found | Client route and server `MessageMapping` | Wrong route or controller not scanned by Spring |
| Payload cannot be decoded | JSON dependency and DTO types | Missing codec or incompatible data types on both sides |
| Request-response returns no reply | Handler logs and client errors | Handler error, timeout, or route mismatch |
| Stream stops early | `doFinally` logs and canceling side | Timeout, mid-stream error, or client exiting early |
| Fire-and-forget shows no reply | Server logs | FNF has no response payload by design |
| Request-channel misses items | Client/server sequences and error logs | Input publisher completed early, canceled, or threw an error |

Do not conclude that fire-and-forget failed solely because the client received no reply. This model defines no response payload. If business logic requires confirmation that data was persisted or processed, design a dedicated request-response route, a result event, or a queryable status mechanism.

### 9.3. What to Measure in Production

The lab uses logs for easy observation. A real production system should track at least:

- Active connection count and connect/disconnect rates.
- Request count per route, error rate, and processing latency.
- Emitted stream items, stream lifetime, and cancellation count.
- Memory pressure, CPU, event-loop utilization, and blocking operations.
- Client-side timeouts, retries, and reconnect counts.

Attach the route or interaction type as metric tags; avoid tagging with payload values such as usernames or message contents because of high cardinality and potential privacy exposure. Do not log full payloads without a business justification and data protection rules.

## 10. Cleanup After the Lab

1. Stop the client if it is still running with `Ctrl+C`.
2. Stop the server with `Ctrl+C` so Spring closes the context and releases the listener.
3. If you tested WebSocket, stop the process listening on port 8080.
4. Verify that port 7000 or 8080 is released before re-running. On Windows, you can use `Get-NetTCPConnection -LocalPort 7000`; on Linux/macOS, you can use `lsof -i :7000`.
5. To delete build artifacts and start fresh, run `mvn clean` at the root directory. This removes the `target` directories of all Maven modules.

The project creates no database or persistent storage. Messages are processed in memory and logged only.

## 11. Acceptance Criteria

Mark as complete when all of the following conditions hold:

- [ ] JDK 21 and Maven work; `mvn clean verify` succeeds.
- [ ] The project has all three modules: `contract`, `server`, and `client`; both apps share DTOs from `contract`.
- [ ] The server starts on TCP port 7000 and the client connects successfully.
- [ ] Request-response returns exactly one `GreetingReply`.
- [ ] Fire-and-forget sends the payload and server logs confirm handler execution; the client does not wait for a business reply.
- [ ] Request-stream emits exactly five items with sequences 1 through 5.
- [ ] Request-channel sends five events and receives five replies in order.
- [ ] All `StepVerifier` tests pass, including the invalid `count` case.
- [ ] You can explain why `Mono<Void>` in fire-and-forget is not a server-side business confirmation.
- [ ] Switching to WebSocket works by updating the transport, mapping path, and corresponding requester.
- [ ] Both processes have been stopped and ports released after the lab.

## 12. Self-Check Questions

1. Why does request-response use `Mono` while request-stream uses `Flux`?
2. What distinguishes request-channel from request-stream when looking at the client-to-server data direction?
3. When the client calls `send()` for fire-and-forget, can the client assert that server-side business persistence succeeded? Explain.
4. What property does `concatMap` preserve in the request-channel handler? What might change if you replace it with `flatMap`?
5. When switching from TCP to WebSocket, which parts of the application must change and which parts can stay the same?
6. Why can't `StepVerifier` tests calling handlers directly replace end-to-end tests over a socket?

Re-run the lab after intentionally changing the host/port, varying the stream item count, and canceling the client mid-stream. Inspect the `doFinally` logs to connect reactive signals with the real connection lifecycle.
