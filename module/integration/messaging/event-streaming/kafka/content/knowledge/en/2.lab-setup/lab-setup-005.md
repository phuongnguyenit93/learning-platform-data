# Configuring `listeners`, `advertised.listeners`, and Docker Connectivity

## Practice Environment

Kafka can run stably inside Docker while applications still fail to connect if the broker advertises an address unreachable from the application's network. A common scenario is that the broker starts successfully, the client connects to the bootstrap address, then receives metadata containing `localhost:9092` or an unresolvable container name and repeatedly times out.

This lab focuses on how Kafka opens ports to accept connections, how the broker publishes addresses to clients, and how to pick the right address when applications run on the host machine or inside Docker Compose. The example uses a single Kafka broker running KRaft so the configuration stays concise and easy to test. The same listener principles also apply to multi-broker clusters.

After this lesson, learners will be able to:

- Distinguish `listeners`, `advertised.listeners`, and `bootstrap.servers`.
- Explain why `localhost` has different meanings between the host machine and containers.
- Configure internal, external, and controller listeners for Kafka KRaft.
- Connect Spring Kafka applications according to the network where they run.
- Inspect metadata and troubleshoot common issues when running Kafka in Docker.

## 1. Three Addresses to Distinguish

When clients connect to Kafka, three settings are frequently confused. They are related, yet serve distinct responsibilities.

### 1.1. `listeners`: Addresses Kafka Binds to Accept Connections

`listeners` specifies the sockets that the broker process opens inside its runtime environment. A listener has the format:

```text
<LISTENER_NAME>://<BIND_ADDRESS>:<PORT>
```

Example:

```properties
listeners=INTERNAL://0.0.0.0:9092,EXTERNAL://0.0.0.0:29092,CONTROLLER://0.0.0.0:9093
```

In this example:

- `INTERNAL` accepts application connections within the Docker network on port `9092`.
- `EXTERNAL` accepts connections from the host machine via port `29092`.
- `CONTROLLER` serves KRaft control communication on port `9093`.
- `0.0.0.0` instructs the process to bind on all network interfaces inside the container.

The names `INTERNAL`, `EXTERNAL`, and `CONTROLLER` are user-defined listener names. Kafka maps each name to a security protocol via `listener.security.protocol.map`. Never use `0.0.0.0` as the address clients connect to: it is a bind address, not a target address that can be advertised to clients.

### 1.2. `advertised.listeners`: Addresses Kafka Publishes to Clients

After a client connects to a broker, Kafka returns metadata describing the brokers and endpoints the client needs to use. `advertised.listeners` specifies the addresses published in that metadata.

Example:

```properties
advertised.listeners=INTERNAL://kafka:9092,EXTERNAL://localhost:29092
```

The address `kafka:9092` can be resolved by other containers on the same Docker network via Docker DNS. The address `localhost:29092` is intended for applications running directly on the host machine.

This is the most important point when configuring Kafka in Docker: the bootstrap address only helps the client initiate the connection session. Afterwards, the client uses the metadata returned by the broker to communicate with brokers. If the metadata contains an address unreachable from the client's network, the client can still fail even though the initial bootstrap connection succeeded.

Do not advertise `localhost` to an application running in another container. Inside an application container, `localhost` points to the application container itself, not the Kafka container. Likewise, do not advertise `kafka:9092` to an application running outside Docker if the host machine has no DNS or route to resolve the name `kafka`.

### 1.3. `bootstrap.servers`: The Client's Starting Addresses

`bootstrap.servers` is the list of addresses a client uses to initiate a connection and fetch metadata. The client does not need to list every broker here; Kafka provides metadata so the client can locate the necessary brokers.

Example configurations by application location:

| Application Location | Appropriate `bootstrap.servers` | Reason |
|---|---|---|
| Directly on the host machine | `localhost:29092` | Goes through the EXTERNAL port published from Docker |
| Inside the same Docker Compose network | `kafka:9092` | Uses Docker DNS service name and INTERNAL port |
| On another machine on the network | `kafka-dev.example.local:29092` | Uses a hostname/IP the client machine can reach; the broker must also advertise this endpoint |

`bootstrap.servers` and `advertised.listeners` must align with the network path the client uses. Changing only the bootstrap address without fixing the advertised address usually does not resolve metadata errors.

## 2. Network Model When Kafka Runs in Docker

Docker Compose creates a dedicated network for services. Containers on the same network can call each other using service names and container ports. The host machine accesses containers through published ports.

```mermaid
flowchart LR
    subgraph HOST[Host machine]
        APPH[Spring Boot app on host]
        PORT[Host port 29092]
        APPH -->|localhost:29092| PORT
    end

    subgraph NET[Docker Compose network]
        APPC[App in container]
        KAFKA[Kafka broker]
        APPC -->|kafka:9092| KAFKA
        PORT -->|container port 29092| KAFKA
    end

    KAFKA -->|INTERNAL metadata: kafka:9092| APPC
    KAFKA -->|EXTERNAL metadata: localhost:29092| APPH
```

In this model, two client groups use two different listeners:

- Clients inside Compose use `INTERNAL`, connecting to `kafka:9092`.
- Clients on the host use `EXTERNAL`, connecting to `localhost:29092`.

Docker publishes ports using `HOST_PORT:CONTAINER_PORT` syntax. Thus `29092:29092` forwards connections to port `29092` inside the Kafka container. Publishing a port does not automatically change `advertised.listeners`; both settings must be configured in sync.

## 3. Creating Kafka KRaft with Docker Compose

Create `compose.yaml` in the practice directory:

```yaml
services:
  kafka:
    image: apache/kafka:4.0.0
    hostname: kafka
    container_name: kafka
    ports:
      - "29092:29092"
    environment:
      # One node serves both broker and controller roles for the lab environment.
      KAFKA_NODE_ID: 1
      KAFKA_PROCESS_ROLES: broker,controller

      # INTERNAL is for containers; EXTERNAL is for the host machine.
      # CONTROLLER is used only for the KRaft quorum.
      KAFKA_LISTENERS: INTERNAL://0.0.0.0:9092,EXTERNAL://0.0.0.0:29092,CONTROLLER://0.0.0.0:9093
      KAFKA_ADVERTISED_LISTENERS: INTERNAL://kafka:9092,EXTERNAL://localhost:29092
      KAFKA_LISTENER_SECURITY_PROTOCOL_MAP: INTERNAL:PLAINTEXT,EXTERNAL:PLAINTEXT,CONTROLLER:PLAINTEXT

      KAFKA_INTER_BROKER_LISTENER_NAME: INTERNAL
      KAFKA_CONTROLLER_LISTENER_NAMES: CONTROLLER
      KAFKA_CONTROLLER_QUORUM_VOTERS: 1@kafka:9093

      # Replication factors of 1 suit a lab cluster with a single broker.
      KAFKA_OFFSETS_TOPIC_REPLICATION_FACTOR: 1
      KAFKA_TRANSACTION_STATE_LOG_REPLICATION_FACTOR: 1
      KAFKA_TRANSACTION_STATE_LOG_MIN_ISR: 1
      KAFKA_GROUP_INITIAL_REBALANCE_DELAY_MS: 0
      KAFKA_NUM_PARTITIONS: 3
```

Start the broker:

```bash
docker compose up -d
docker compose ps
docker compose logs -f kafka
```

Wait until the logs indicate the broker has started and is ready to accept connections. You can view the Compose configuration after Docker variable interpolation with:

```bash
docker compose config
```

### 3.1. Reading Key Settings

| Configuration | Meaning in Lab |
|---|---|
| `KAFKA_LISTENERS` | Opens three listeners on ports `9092`, `29092`, and `9093` inside the container |
| `KAFKA_ADVERTISED_LISTENERS` | Publishes `kafka:9092` for containers and `localhost:29092` for the host |
| `KAFKA_LISTENER_SECURITY_PROTOCOL_MAP` | Maps all three listener names to `PLAINTEXT` |
| `KAFKA_INTER_BROKER_LISTENER_NAME` | Selects the `INTERNAL` listener for broker-to-broker communication |
| `KAFKA_CONTROLLER_LISTENER_NAMES` | Designates the `CONTROLLER` listener for KRaft |
| `KAFKA_CONTROLLER_QUORUM_VOTERS` | Declares controller node ID `1` at `kafka:9093` |
| `ports` | Publishes the EXTERNAL listener from the container to the host machine |

`CONTROLLER` does not appear in `advertised.listeners` because it is an endpoint for cluster control communication. Producer and consumer clients connect via broker listeners such as `INTERNAL` or `EXTERNAL`.

Because the example has only one broker, internal topic replication factors are set to `1`. This configuration does not represent production fault tolerance. When deploying multiple brokers, adjust replication factors, `min.insync.replicas`, the controller quorum, and advertised addresses for each broker according to the actual topology.

### 3.2. Why Only Publish Port 29092?

Other applications in Compose call `kafka:9092` directly over the Docker network without routing through a host port. Only the `EXTERNAL` listener needs to be published for host-machine access. The controller listener `9093` does not need to be exposed to the host in a single-node lab.

If you want host applications to connect on port `9092`, change all three parts consistently: the EXTERNAL bind port, the advertised port, and the Docker port mapping. Do not change only one part, or clients may connect to a nonexistent port or receive mismatched metadata.

## 4. Connecting from Different Locations

### 4.1. Application Running on the Host Machine

An application running directly on the development machine must use the EXTERNAL listener:

```yaml
spring:
  kafka:
    bootstrap-servers: localhost:29092
```

The equivalent setting can be supplied via an environment variable:

```text
SPRING_KAFKA_BOOTSTRAP_SERVERS=localhost:29092
```

Here, `localhost` is the machine running Spring Boot. Traffic goes through port `29092`, which Compose publishes to the Kafka container.

### 4.2. Application Running on the Same Docker Compose Network

When the Spring Boot service is also declared in the same Compose project or attached to the same Docker network, use the service name `kafka` and internal port `9092`:

```yaml
spring:
  kafka:
    bootstrap-servers: kafka:9092
```

Or:

```text
SPRING_KAFKA_BOOTSTRAP_SERVERS=kafka:9092
```

Example application service in Compose:

```yaml
services:
  app:
    build: .
    environment:
      SPRING_KAFKA_BOOTSTRAP_SERVERS: kafka:9092
    depends_on:
      - kafka
```

`depends_on` makes Compose start the Kafka service before the application service, but it does not guarantee the broker is ready to accept connections. Applications still need startup connection retry logic; in environments requiring strict readiness control, add a healthcheck and dependency conditions appropriate for your Docker Compose version.

### 4.3. Application Running on Another Machine

If the client resides on another machine, `localhost` points to that client machine. Choose a hostname or IP of the Docker host reachable by the client, for example:

```properties
advertised.listeners=INTERNAL://kafka:9092,EXTERNAL://kafka-dev.example.local:29092
```

Also publish port `29092` on the Docker host, configure DNS or hosts entries appropriately, and allow traffic through the firewall. The name `kafka-dev.example.local` is an example only; replace it with the actual hostname/IP in your environment.

If the same broker serves multiple client networks, identify the endpoint reachable by each client group and configure corresponding dedicated listeners. Never advertise a hostname that only resolves inside Docker to clients outside Docker.

## 5. Testing Connectivity and Metadata

### 5.1. Testing the Listener Inside Docker

Create a topic using the Kafka CLI inside the container:

```bash
docker compose exec kafka /opt/kafka/bin/kafka-topics.sh \
  --bootstrap-server kafka:9092 \
  --create \
  --topic demo.events \
  --partitions 3 \
  --replication-factor 1
```

List topics:

```bash
docker compose exec kafka /opt/kafka/bin/kafka-topics.sh \
  --bootstrap-server kafka:9092 \
  --list
```

Send a few events:

```bash
docker compose exec -it kafka /opt/kafka/bin/kafka-console-producer.sh \
  --bootstrap-server kafka:9092 \
  --topic demo.events
```

Type lines and press Enter to send. Open another terminal and read events:

```bash
docker compose exec -it kafka /opt/kafka/bin/kafka-console-consumer.sh \
  --bootstrap-server kafka:9092 \
  --topic demo.events \
  --from-beginning
```

These commands use the INTERNAL listener. They verify that the broker works on the Docker network and that topics can be created, written, and read.

### 5.2. Testing the Listener from the Host Machine

If the host machine has the Kafka CLI installed, run:

```bash
kafka-topics.sh --bootstrap-server localhost:29092 --list
```

Or use `kcat` if installed:

```bash
kcat -b localhost:29092 -L
```

The returned metadata must contain an endpoint reachable from the host machine—in this example, `localhost:29092`. If metadata returns `kafka:9092`, a host client may be unable to resolve the Docker service name. If metadata returns `localhost:9092` while only port `29092` is published, the client will connect to the wrong port.

### 5.3. Inspecting Results Step by Step

When testing, separate the process into three steps:

1. **Bootstrap:** Can the client open a TCP connection to `bootstrap.servers`?
2. **Metadata:** What hostname and port does the broker advertise to the client?
3. **Broker communication:** Can the client reach the endpoint in the metadata to produce, consume, or retrieve partition information?

If bootstrap succeeds but the producer or consumer times out afterwards, inspect metadata before changing application timeouts or retries.

## 6. Common Errors and Troubleshooting

| Symptom | Common Cause | Investigation Steps |
|---|---|---|
| `Connection to node -1 could not be established` | Wrong bootstrap host/port, broker not ready, or port not published | Check `docker compose ps`, broker logs, `ports` mapping, and `bootstrap.servers` |
| Containerized app calls `localhost:29092` and fails | `localhost` points to the app container | Use `kafka:9092` if both services share the Docker network |
| Host app calls `kafka:9092` and fails to resolve name | Service name exists only in Docker network DNS | Use `localhost:29092` or a hostname/IP reachable from the host |
| Bootstrap succeeds but produce/consume times out | Broker returns metadata containing an endpoint unreachable from the client | Inspect `advertised.listeners` and metadata using `kcat -L` or the Kafka CLI |
| `advertised.listeners` contains `0.0.0.0` | Bind address used as published address | Specify a hostname/IP routable from the client |
| Client hits the wrong port after Docker publishes a port | Confused `HOST_PORT` with `CONTAINER_PORT` or advertised address mismatches listener | Cross-check `listeners`, `advertised.listeners`, and `ports` |
| Broker fails to start due to listener config | Listener name missing from protocol map, duplicate ports, or inconsistent KRaft config | Cross-check names in `listeners`, `listener.security.protocol.map`, controller, and inter-broker listener |
| App container cannot resolve `kafka` | Containers are not on the same Docker network or service name differs | Check the Compose network and actual service name |

A common mistake is fixing only `bootstrap.servers`. For example, the client is configured with `localhost:29092`, yet the broker still advertises `localhost:9092`. The client reaches the bootstrap listener and then fails when switching to the endpoint in metadata. Always check both the client's starting address and the broker's advertised addresses.

## 7. Hands-On Exercises

### Exercise 1: Confirm Both Connection Paths

1. Start Kafka using Compose.
2. Create topic `demo.events` using the INTERNAL listener.
3. Read the topic with the Kafka CLI from inside the container.
4. List topics from the host machine via `localhost:29092`.
5. Record the hostname and port appearing in metadata for each connection path.

**Expected result:** both connection paths work; clients inside Docker use `kafka:9092`, and clients on the host use `localhost:29092`.

### Exercise 2: Reproduce an Advertised Listener Error

1. Temporarily change the EXTERNAL listener to `EXTERNAL://kafka:9092` in `advertised.listeners`.
2. Restart the broker and try connecting from the host machine.
3. Observe the error or endpoint in metadata.
4. Restore `EXTERNAL://localhost:29092` and retry.

**Question:** why can a client connect to the bootstrap address yet still fail when interacting with the broker? Explain the role of metadata in this process.

### Exercise 3: Connect Spring Kafka

1. Run a Spring Boot application directly on the host machine with `spring.kafka.bootstrap-servers=localhost:29092`.
2. Move the application into the Docker Compose network and change it to `kafka:9092`.
3. Send and receive an event in both deployment modes.
4. Record the configurations that must change when moving where the application runs.

**Expected result:** the application uses an endpoint reachable from its own network namespace; the broker advertises the corresponding endpoint to the client.

## 8. Principles When Moving to Multi-Broker or Production Environments

- Each broker must advertise its own address reachable by relevant clients. Verify metadata for every broker, not just the bootstrap broker.
- Brokers must communicate with each other via the listener selected by `inter.broker.listener.name`; this endpoint must resolve and route between brokers.
- The KRaft controller listener serves the controller quorum. Keep this listener isolated from producer/consumer endpoints and expose it only within the required control network.
- Listener configuration must match the actual topology: Docker bridge, Kubernetes, VMs, internal networks, or remote connections.
- `PLAINTEXT` is suitable for isolated labs. When connecting across shared networks or production environments, configure authentication and encryption such as SASL/SSL or SSL, manage certificates/secrets, and restrict firewalls.
- Do not publish controller or broker ports to the Internet just to work around connection errors. Identify the proper client network and advertise appropriate endpoints.
- Prefer stable hostnames over changing IPs when appropriate DNS exists; ensure hostnames in metadata resolve from every client that needs to use that listener.

## 9. Self-Assessment

Before finishing the lab, answer for yourself:

1. How does `listeners` differ from `advertised.listeners`?
2. Why is `localhost` inside an application container not the Kafka container?
3. What does a client use `bootstrap.servers` for after making the initial connection?
4. In the sample Compose file, why do containerized apps use `kafka:9092` while host apps use `localhost:29092`?
5. When bootstrap succeeds but the producer times out, what information in metadata will you inspect?
6. What role does the `CONTROLLER` listener play in Kafka KRaft, and why is it not used as a listener for producers/consumers?

If you can trace the path from bootstrap to receiving metadata and connecting to brokers per network, you have mastered a critical foundation for configuring Kafka in Docker and scaling to multi-broker clusters.
