# Running Multiple Clients and Supporting Infrastructure with Docker Compose

Spring Cloud Config is typically deployed alongside multiple Spring Boot applications. When developing or testing on a personal machine, Docker Compose can spin up an environment consisting of Config Server, a Git repository storing configuration, a message broker for Spring Cloud Bus, and multiple Config Clients. Containers share a single Compose network so they can reach one another by service name, while developers can still access needed ports from the host machine.

This lesson builds a sample environment with one Config Server, two clients (`orders-service` and `payment-service`), a Git repository mounted into the server, and RabbitMQ acting as the Bus broker. The example focuses on preparing images, configuring environment variables, startup ordering, verifying connectivity, and testing refresh. Build paths should be adjusted to match your actual project structure.

## 1. Compose Environment Architecture

Components and roles:

| Service | Role | Container Port |
| --- | --- | --- |
| `config-server` | Reads the Git repository and serves configuration over HTTP | 8888 |
| `orders-service` | First Config Client, fetches configuration for the orders application | 8080 |
| `payment-service` | Second Config Client, fetches configuration for the payment application | 8080 |
| `rabbitmq` | Message broker for Spring Cloud Bus to broadcast refresh events | 5672, management UI 15672 |

Connection diagram:

```mermaid
flowchart TB
    subgraph compose["Docker Compose network"]
        G[Git repository<br/>read-only bind mount]
        S[Config Server<br/>:8888]
        R[RabbitMQ<br/>:5672]
        O[orders-service<br/>:8080]
        P[payment-service<br/>:8080]
        G --> S
        O -->|Config Data HTTP| S
        P -->|Config Data HTTP| S
        S <-->|AMQP / Bus| R
        O <-->|AMQP / Bus| R
        P <-->|AMQP / Bus| R
    end
    H[Host machine] -->|localhost:8888| S
    H -->|localhost:8081| O
    H -->|localhost:8082| P
```

Compose automatically creates a bridge network for the project. Inside this network, clients call Config Server using the hostname `config-server`, while applications connect to RabbitMQ using the hostname `rabbitmq`. Service names are resolved by Docker DNS. Inside a container, `localhost` always points to that container itself; therefore, clients must not use `localhost:8888` to call Config Server.

Host ports in the example are bound to `127.0.0.1` so they are accessible only from the development machine. In real deployments, design separate networking, ingress, authentication, and access policies.

## 2. Preparing the Configuration Git Repository

Create a `config-repo` directory next to `compose.yaml`. This is a real Git repository; Config Server will clone contents from the path mounted inside the container.

Example structure:

```text
config-repo/
├── application.yml
├── orders-service-docker.yml
└── payment-service-docker.yml
```

`application.yml` contains shared configuration:

```yaml
platform:
  environment-name: compose-lab
```

`orders-service-docker.yml` contains configuration specific to the orders client:

```yaml
demo:
  greeting: "Hello from orders config"
  timeout: 5s
```

`payment-service-docker.yml` contains configuration specific to the payment client:

```yaml
demo:
  greeting: "Hello from payment config"
  timeout: 3s
```

Filenames combine the application name and profile. When a client has `spring.application.name=orders-service` and profile `docker`, Config Server resolves shared configuration along with `orders-service` configuration for the `docker` profile.

Initialize the repository and commit the initial data:

```bash
cd config-repo
git init -b main
git add .
git commit -m "Add configuration for Compose lab"
```

If Git does not yet have a commit identity configured on the machine, configure `user.name` and `user.email` before committing. Config Server reads the committed state; editing a file without committing does not create a new revision for clients to receive.

## 3. Preparing the Config Server and Config Client Applications

Config Server needs dependencies matching the Spring Boot/Spring Cloud versions used by the project:

- `spring-cloud-config-server` to serve configuration.
- `spring-boot-starter-actuator` for health checks.
- `spring-cloud-starter-bus-amqp` to participate in Spring Cloud Bus over RabbitMQ.
- `spring-boot-starter-web` to expose HTTP endpoints.

Startup class enabling Config Server:

```java
@SpringBootApplication
@EnableConfigServer
public class ConfigServerApplication {
    public static void main(String[] args) {
        SpringApplication.run(ConfigServerApplication.class, args);
    }
}
```

Each Config Client needs at minimum:

- `spring-cloud-starter-config` to import configuration from Config Server.
- `spring-cloud-starter-bus-amqp` to receive Bus events.
- `spring-boot-starter-actuator` to provide health and operational endpoints.
- `spring-boot-starter-web` if the application exposes an HTTP API.

Ensure the project imports a Spring Cloud BOM compatible with the Spring Boot version in use. Do not mix incompatible release trains across Config Server, Config Client, and Bus.

On the client side, the application name and Config Data import can be declared in `application.yml`:

```yaml
spring:
  application:
    name: orders-service
  profiles:
    active: docker
  config:
    import: "configserver:http://config-server:8888"
  cloud:
    config:
      label: main
```

For `payment-service`, change `spring.application.name` to `payment-service`. In Compose, these values will be passed via environment variables so both images can follow the same packaging pattern.

## 4. Packaging the Applications as Docker Images

The example assumes a project layout with three directories next to `compose.yaml`:

```text
workspace/
├── compose.yaml
├── .env
├── config-repo/
├── config-server/
│   ├── Dockerfile
│   └── target/config-server.jar
├── orders-service/
│   ├── Dockerfile
│   └── target/orders-service.jar
└── payment-service/
    ├── Dockerfile
    └── target/payment-service.jar
```

Build the JARs before Compose builds the images. If the project uses a multi-module Maven build, you can run the corresponding command from the root directory, for example:

```bash
mvn -pl config-server,orders-service,payment-service -am package -DskipTests
```

Adjust the module list to match your actual module names. If using Gradle, substitute your project's build task.

The Dockerfile for Config Server needs the Git CLI because the Git backend uses Git to clone repositories. The Dockerfile also installs curl so the healthcheck can query Actuator:

```dockerfile
FROM eclipse-temurin:17-jre-jammy

RUN apt-get update \
    && apt-get install -y --no-install-recommends git curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY target/*.jar app.jar

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

The Dockerfile for each client only needs curl for the healthcheck:

```dockerfile
FROM eclipse-temurin:17-jre-jammy

RUN apt-get update \
    && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY target/*.jar app.jar

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

The example uses Java 17; choose a base image matching your project's Java version. Each `target` directory must contain a single runnable JAR. If artifact names or build layouts differ, adjust the COPY instruction and build context accordingly.

## 5. Declaring Environment Information

Compose uses an `.env` file to interpolate variables when reading `compose.yaml`. Create `.env` next to the Compose file:

```dotenv
CONFIG_GIT_LABEL=main
RABBITMQ_USER=configlab
RABBITMQ_PASSWORD=change-this-local-password
```

Add `.env` to `.gitignore`; never commit real passwords to Git. You can commit an `.env.example` file containing only variable names and illustrative values so other team members know what to prepare. In shared or production environments, obtain credentials from the deployment platform's secret manager.

## 6. compose.yaml for Config Server, RabbitMQ, and Two Clients

The following file illustrates how to wire the services, mount the Git repository, pass configuration, and wait for dependencies to become ready:

```yaml
services:
  rabbitmq:
    image: rabbitmq:3-management
    hostname: rabbitmq
    environment:
      RABBITMQ_DEFAULT_USER: "${RABBITMQ_USER:?Set RABBITMQ_USER in .env}"
      RABBITMQ_DEFAULT_PASS: "${RABBITMQ_PASSWORD:?Set RABBITMQ_PASSWORD in .env}"
    ports:
      - "127.0.0.1:5672:5672"
      - "127.0.0.1:15672:15672"
    volumes:
      - rabbitmq-data:/var/lib/rabbitmq
    healthcheck:
      test: ["CMD", "rabbitmq-diagnostics", "-q", "ping"]
      interval: 10s
      timeout: 5s
      retries: 12
      start_period: 20s
    restart: unless-stopped

  config-server:
    build:
      context: ./config-server
      dockerfile: Dockerfile
    environment:
      SERVER_PORT: "8888"
      SPRING_APPLICATION_NAME: config-server
      SPRING_CLOUD_CONFIG_SERVER_GIT_URI: file:///config-repo
      SPRING_CLOUD_CONFIG_SERVER_GIT_DEFAULT_LABEL: "${CONFIG_GIT_LABEL:-main}"
      SPRING_CLOUD_CONFIG_SERVER_GIT_CLONE_ON_START: "true"
      SPRING_CLOUD_CONFIG_SERVER_GIT_BASEDIR: /tmp/config-server/git-cache
      SPRING_CLOUD_BUS_ENABLED: "true"
      SPRING_RABBITMQ_HOST: rabbitmq
      SPRING_RABBITMQ_PORT: "5672"
      SPRING_RABBITMQ_USERNAME: "${RABBITMQ_USER:?Set RABBITMQ_USER in .env}"
      SPRING_RABBITMQ_PASSWORD: "${RABBITMQ_PASSWORD:?Set RABBITMQ_PASSWORD in .env}"
      MANAGEMENT_ENDPOINTS_WEB_EXPOSURE_INCLUDE: "health,info,busrefresh"
      MANAGEMENT_ENDPOINT_HEALTH_PROBES_ENABLED: "true"
    volumes:
      - ./config-repo:/config-repo:ro
    ports:
      - "127.0.0.1:8888:8888"
    depends_on:
      rabbitmq:
        condition: service_healthy
    healthcheck:
      test: ["CMD-SHELL", "curl -fsS http://localhost:8888/actuator/health/readiness >/dev/null || exit 1"]
      interval: 10s
      timeout: 5s
      retries: 12
      start_period: 30s
    restart: unless-stopped

  orders-service:
    build:
      context: ./orders-service
      dockerfile: Dockerfile
    environment:
      SERVER_PORT: "8080"
      SPRING_APPLICATION_NAME: orders-service
      SPRING_PROFILES_ACTIVE: docker
      SPRING_CONFIG_IMPORT: configserver:http://config-server:8888
      SPRING_CLOUD_CONFIG_LABEL: "${CONFIG_GIT_LABEL:-main}"
      SPRING_CLOUD_BUS_ENABLED: "true"
      SPRING_RABBITMQ_HOST: rabbitmq
      SPRING_RABBITMQ_PORT: "5672"
      SPRING_RABBITMQ_USERNAME: "${RABBITMQ_USER:?Set RABBITMQ_USER in .env}"
      SPRING_RABBITMQ_PASSWORD: "${RABBITMQ_PASSWORD:?Set RABBITMQ_PASSWORD in .env}"
      MANAGEMENT_ENDPOINTS_WEB_EXPOSURE_INCLUDE: "health,info,busrefresh"
      MANAGEMENT_ENDPOINT_HEALTH_PROBES_ENABLED: "true"
    ports:
      - "127.0.0.1:8081:8080"
    depends_on:
      config-server:
        condition: service_healthy
      rabbitmq:
        condition: service_healthy
    healthcheck:
      test: ["CMD-SHELL", "curl -fsS http://localhost:8080/actuator/health/readiness >/dev/null || exit 1"]
      interval: 10s
      timeout: 5s
      retries: 12
      start_period: 30s
    restart: unless-stopped

  payment-service:
    build:
      context: ./payment-service
      dockerfile: Dockerfile
    environment:
      SERVER_PORT: "8080"
      SPRING_APPLICATION_NAME: payment-service
      SPRING_PROFILES_ACTIVE: docker
      SPRING_CONFIG_IMPORT: configserver:http://config-server:8888
      SPRING_CLOUD_CONFIG_LABEL: "${CONFIG_GIT_LABEL:-main}"
      SPRING_CLOUD_BUS_ENABLED: "true"
      SPRING_RABBITMQ_HOST: rabbitmq
      SPRING_RABBITMQ_PORT: "5672"
      SPRING_RABBITMQ_USERNAME: "${RABBITMQ_USER:?Set RABBITMQ_USER in .env}"
      SPRING_RABBITMQ_PASSWORD: "${RABBITMQ_PASSWORD:?Set RABBITMQ_PASSWORD in .env}"
      MANAGEMENT_ENDPOINTS_WEB_EXPOSURE_INCLUDE: "health,info,busrefresh"
      MANAGEMENT_ENDPOINT_HEALTH_PROBES_ENABLED: "true"
    ports:
      - "127.0.0.1:8082:8080"
    depends_on:
      config-server:
        condition: service_healthy
      rabbitmq:
        condition: service_healthy
    healthcheck:
      test: ["CMD-SHELL", "curl -fsS http://localhost:8080/actuator/health/readiness >/dev/null || exit 1"]
      interval: 10s
      timeout: 5s
      retries: 12
      start_period: 30s
    restart: unless-stopped

volumes:
  rabbitmq-data:
```

Key details to understand in this configuration:

- `file:///config-repo` is the Git repository path inside the Config Server container. The bind mount maps `./config-repo` on the host to that exact path.
- `SPRING_CLOUD_CONFIG_SERVER_GIT_DEFAULT_LABEL` and `SPRING_CLOUD_CONFIG_LABEL` ensure the server and clients use the same label.
- `SPRING_CONFIG_IMPORT` tells the client to load configuration from Config Server. The address uses the internal hostname `config-server`.
- `SPRING_RABBITMQ_HOST=rabbitmq` connects Config Server and clients to the same broker to exchange Bus events.
- `depends_on.condition: service_healthy` waits for RabbitMQ and Config Server to pass their healthchecks. This controls initial startup ordering; applications should still have sensible timeouts and retries for failures that occur later.
- `rabbitmq-data` preserves broker data when containers are recreated. Do not delete the volume if you want to keep the lab's RabbitMQ state.

The healthchecks for Config Server and the clients use curl, which is why the Dockerfiles install curl. A readiness healthcheck only reports that the application is ready according to its health group; it does not replace verifying that Config Server actually returns the right application/profile/label.

## 7. Starting and Verifying Each Component

From the directory containing `compose.yaml`, validate the file and variable interpolation first:

```bash
docker compose config
```

Build the images and start the services:

```bash
docker compose up --build -d
```

Check status:

```bash
docker compose ps
```

Inspect logs when a service is not yet healthy or fails to start:

```bash
docker compose logs -f config-server rabbitmq orders-service payment-service
```

Check Config Server from the host machine:

```bash
curl http://localhost:8888/actuator/health
curl http://localhost:8888/orders-service/docker/main
curl http://localhost:8888/payment-service/docker/main
```

The first request checks health; the next two verify that Config Server can serve configuration for each client. In the Environment response, confirm `name`, `profiles`, `label`, revision, and property sources match the repository.

Check the health of both clients:

```bash
curl http://localhost:8081/actuator/health
curl http://localhost:8082/actuator/health
```

If a client fails to start, inspect logs to distinguish between DNS/network errors, Config Server not ready, wrong label, wrong application name, an uncommitted Git repository, or binding errors. You can open the RabbitMQ Management UI at `http://localhost:15672` to inspect the broker and connections in the lab environment; sign in with the credentials in `.env`.

## 8. Testing Spring Cloud Bus with Multiple Clients

Both Config Server and the two Config Clients need the `spring-cloud-starter-bus-amqp` dependency, configuration connecting them to the same RabbitMQ broker, and the `busrefresh` endpoint enabled. Once the containers are running, you can test the event flow by changing a non-sensitive value in the repository:

1. Edit `demo.greeting` in `orders-service-docker.yml`.
2. Commit the change to the `main` branch.
3. Call the Config Server endpoint to confirm the server returns the new revision and value.
4. Trigger a refresh event via the Bus.
5. Check each client using an application diagnostic endpoint or logs to confirm the bean received the new value.

Example of triggering refresh in the lab environment:

```bash
curl -X POST http://localhost:8888/actuator/busrefresh
```

This endpoint broadcasts a refresh event to applications participating in the Bus. In real deployments, protect this endpoint with authentication and authorization; never expose management endpoints publicly. If you only want to refresh one client, you can use that client's own refresh endpoint. When using Bus, watch the logs of both clients to confirm the event was received and processed.

A Bus event does not cause an arbitrary bean to update automatically if that bean does not support refresh. Use `@RefreshScope` or design configuration beans to be updatable via Spring Cloud Context mechanisms; then verify the behavior on the exact Spring Cloud version you are using. Never expose secrets in diagnostic endpoints during testing.

If Config Server does not pick up the new Git revision immediately, check the label, commit, and Git backend refresh settings. For the Git backend, `spring.cloud.config.server.git.refresh-rate` controls the interval between fetches; the default usually causes the server to check the repository on each request. If a larger interval is configured, you may need to wait for the cache to expire before observing the updated response.

## 9. Common Issues in Multi-Container Environments

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Client gets connection refused calling Config Server | Using `localhost` inside container or server is not ready | Use `http://config-server:8888`, check health and logs |
| Config Server cannot read Git | Wrong mount path, directory is not a Git repo, or nothing committed | Check `./config-repo/.git`, label, and volume mount |
| Server returns wrong configuration | Wrong application, profile, or label | Call `/{application}/{profile}/{label}` to compare |
| Client starts before Config Server is ready | Relying only on default `depends_on` ordering | Use healthchecks and `condition: service_healthy`; add connection retries |
| Bus fails to refresh clients | Missing Bus dependency, different brokers, or wrong credentials | Check AMQP logs and RabbitMQ settings on each service |
| Container stays unhealthy | Healthcheck hits wrong port/path or image lacks curl | Check Actuator exposure, readiness group, and Dockerfile |
| Host machine cannot reach service | Port already in use or wrong port mapping | Check `docker compose ps` and processes bound to the port |
| Git changes do not appear | Uncommitted changes, client not refreshed, or server caching revision | Verify revision response, fetch interval, and Bus event |

## 10. Operating, Stopping, and Cleaning Up the Environment

Useful commands for day-to-day work:

```bash
# Restart Config Server only
docker compose restart config-server

# Follow logs of one client
docker compose logs -f orders-service

# Restart a client after rebuilding the image
docker compose up -d --build orders-service

# Stop containers while keeping volumes
docker compose down
```

`docker compose down` stops and removes containers and the project network, while keeping named volumes. Running `docker compose down -v` also deletes the RabbitMQ volume; use it only when you want to wipe the lab broker's data.

When changing application source code, rebuild the corresponding image and run `docker compose up -d --build <service>`. When changing only configuration in Git, commit the change, verify Config Server returns the new revision, and then trigger refresh according to your chosen policy.

## 11. Moving from the Lab to a Deployment Environment

Docker Compose is well suited for setting up development or integration testing environments on a single host. When moving to a shared or production environment, add operational controls:

- Pin image versions for Config Server, clients, and RabbitMQ instead of relying on mutable tags.
- Use a secret manager or the platform's secret mechanism to supply Git and RabbitMQ credentials; never commit `.env` files containing passwords.
- Enable TLS and authentication between clients and Config Server, and restrict read access to the Git repository.
- Secure Actuator, especially the `refresh` and `busrefresh` endpoints; expose them only on a management network.
- Use healthchecks, resource limits, centralized logging, and metrics to observe each service.
- Establish backup policies for the configuration repository and broker data if Bus requires message durability.
- Pin approved labels or commits so the exact configuration used by each running instance is traceable.
- Test temporary unavailability of Config Server, RabbitMQ, or Git; clearly define whether clients may start without remote configuration or must fail fast.

The Compose environment reproduces the configuration flow across multiple applications within a controllable network. When Config Server, Git, RabbitMQ, and Config Clients are declared consistently, the team can validate configuration distribution, precedence, and refresh before adopting the same operational patterns in a larger deployment environment.
