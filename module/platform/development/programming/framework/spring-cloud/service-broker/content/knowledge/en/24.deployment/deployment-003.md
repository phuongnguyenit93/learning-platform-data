# Deploying on Cloud Foundry, Application Servers, or Kubernetes

A service broker built with Spring Boot can be deployed across multiple environments: Cloud Foundry, a Java application server, or Kubernetes. The deployment environment determines how the application is packaged, configured, exposed as an endpoint, managed as a process, scaled, and monitored for health. Regardless of where it runs, the broker must still fulfill the same Open Service Broker API (OSB API) contract, maintain service instance and binding state, handle asynchronous operations, protect credentials, and connect securely to providers.

In the **SPRING_CLOUD_SERVICE_BROKER** module, deployment should be viewed across two layers. The runtime layer is responsible for running the Spring Boot application and providing networking, configuration, secrets, health checks, and recovery capabilities. The broker layer is responsible for the catalog, provision, update, bind, unbind, deprovision, and idempotency rules. A sound deployment ensures the platform can reach a stable endpoint, replicas share durable state, and a restart does not lose in-flight operations.

This lesson compares the three deployment options, walks through the practical workflow for each environment, explains how to register the broker with an OSB-consuming platform, and lays out production operational criteria. A key distinction is that **deploying the broker application** and **registering the broker with Cloud Foundry or another platform** are two separate steps.

## 1. Overall Architecture and Responsibilities of Each Layer

A service broker is an HTTP service implementing the OSB API. A platform such as Cloud Foundry calls the broker to read the catalog and request operations on service instances or bindings. The broker then communicates with providers, persists state, and returns results according to the contract.

The runtime may be Cloud Foundry, a Linux server running an executable JAR, a servlet container running a WAR, or Kubernetes. These environments do not change the OSB endpoints the broker must expose.

~~~mermaid
flowchart TB
    Platform["OSB-compatible platform"] -->|"HTTPS / OSB API"| Edge["Route / Reverse proxy / Ingress"]
    Edge --> Runtime["Spring Boot broker runtime"]
    Runtime --> State[("Durable state database")]
    Runtime --> Secret["Secret manager"]
    Runtime --> Provider["Provider APIs"]
    State --> Queue["Outbox / operation queue"]
    Queue --> Worker["Background worker"]
    Worker --> Provider
    Worker --> Secret
~~~

Component responsibilities:

| Component | Responsibility |
|---|---|
| Platform consumer | Registers the broker, reads the catalog, sends requests, and tracks operations |
| Runtime | Launches processes, provides networking, configuration, and monitors the application |
| Broker application | Implements the OSB API, validates requests, orchestrates lifecycles |
| State database | Stores instances, bindings, operations, idempotency, and outbox records |
| Secret manager | Stores credentials and secret references |
| Provider adapter | Calls the API or SDK of the resource-provisioning system |
| Worker | Continues long-running operations, retries, and reconciliation |

A broker running inside Cloud Foundry is not automatically registered as a service broker on that foundation. Likewise, a broker running on Kubernetes is not automatically consumed by Kubernetes core via the OSB API. The runtime host and the platform consumer are two independent roles.

## 2. Comparing the Three Deployment Options

| Criterion | Cloud Foundry | Application Server / Java Server | Kubernetes |
|---|---|---|---|
| Common packaging | Executable JAR or buildpack artifact | Executable JAR; WAR if a Servlet app running in a servlet container | Container image |
| Process management | Cloud Foundry runtime | systemd/service manager or application server | Deployment/Pod controller |
| Endpoint exposure | Route and platform router | Reverse proxy/load balancer/DNS | Service, Ingress, or Gateway |
| Configuration | Environment variables, service bindings | Environment, config files, secret manager | ConfigMap, Secret, external secret manager |
| Health check | Cloud Foundry app health check | systemd, load balancer, Actuator/monitoring | Startup, liveness, readiness probes |
| Scaling | Number of app instances | Multiple processes/nodes and load balancer | Deployment replicas, HPA |
| Rolling update | Cloud Foundry deployment strategy | Blue-green or rolling via load balancer | Deployment rollout |
| Best suited for | Organizations already operating Cloud Foundry | Systems with existing Java servers or application ops workflows | Containerized systems and platform orchestration |

There is no single best option for every organization. Choose based on operational capabilities, networking requirements, security standards, how databases and secrets are managed, and which platform will call the broker.

One universal rule across all three environments: the broker API should be stateless across processes/replicas; business data must reside in a shared durable store. Never use an instance's heap or local filesystem as the sole source of truth.

## 3. Preparing the Spring Boot Application Before Deployment

Spring Cloud Open Service Broker provides a framework for building a Spring Boot application that implements the OSB API. The starter supports both Spring MVC and Spring WebFlux applications. Before deploying, clearly identify compatible versions of Java, Spring Boot, Spring Cloud Open Service Broker, and the web stack.

A broker application typically needs:

- OSB API endpoints and platform-to-broker authentication.
- Catalog service and service/plan definitions.
- ServiceInstanceService and ServiceInstanceBindingService.
- Provider adapters for target systems.
- A repository or durable state store.
- Asynchronous operation management for long-running tasks.
- TLS, secret, timeout, and connection pool configurations.
- Health endpoints and logging with redaction.

Example port configuration for Spring Boot:

~~~yaml
server:
  port: ${PORT:8080}
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 25s
~~~

The PORT value can be injected by a runtime such as Cloud Foundry or a container environment. When running on a standalone server, if PORT is unset, the application uses port 8080. In real environments, tune the shutdown timeout to match the time in-flight requests/operations need to finish and the process termination limit.

Do not place passwords, tokens, or private keys in application.yml files committed to a repository. Use environment injection or a secret manager.

## 4. Packaging an Executable JAR

An executable JAR is a straightforward deployment format for a Spring Boot application with an embedded web server. The same artifact can run on a developer machine, a Java server, Cloud Foundry, or inside a container.

Example build with Maven:

~~~bash
./mvnw clean package
~~~

Test run:

~~~bash
java -jar target/service-broker.jar
~~~

The JAR filename depends on the project's artifactId and version. Check startup logs, port binding, database connectivity, and the health endpoint before deploying.

Key considerations:

- Use a JRE matching the Java version used at build time.
- Package the required drivers and runtime dependencies.
- Disable unnecessary debug endpoints.
- Configure JVM memory to fit the runtime's limits.
- Do not write instance or operation data to temporary directories.
- Use graceful shutdown to stop accepting new requests and finish active ones within the time budget.
- Retain artifacts with immutable versions so rollbacks remain possible.

An executable JAR is usually the right choice for Spring Boot MVC or WebFlux when the runtime allows the process to manage its own embedded server.

## 5. Deploying the Broker on Cloud Foundry

Cloud Foundry can serve both as the runtime hosting the broker application and as the platform consuming the OSB API. These two roles must be configured separately:

1. Deploy the Spring Boot broker as a Cloud Foundry application.
2. Register that application's endpoint as a service broker so Cloud Controller can call the catalog and OSB operations.

Cloud Foundry manages app processes, routes, memory, instances, environment, and health checks. The broker must still manage providers, state, idempotency, and OSB responses itself.

### 5.1. Preparing the Organization and Space

Log in and target the right deployment location:

~~~bash
cf api https://api.example.com
cf login
cf target -o platform-services -s production
~~~

Confirm the context:

~~~bash
cf target
~~~

Use a dedicated space for the production broker if organizational policy requires separating platform workloads. Grant deployment permissions to the appropriate operations team; do not use personal accounts as long-lived pipeline credentials.

### 5.2. Creating a Manifest for the Broker Application

Example manifest.yml:

~~~yaml
applications:
  - name: spring-cloud-service-broker
    path: target/service-broker.jar
    instances: 2
    memory: 1G
    disk_quota: 1G
    buildpacks:
      - java_buildpack
    routes:
      - route: broker.example.com
    health-check-type: http
    health-check-http-endpoint: /actuator/health/readiness
    env:
      SPRING_PROFILES_ACTIVE: cloudfoundry
      SERVER_SHUTDOWN: graceful
~~~

The manifest above illustrates common attributes; buildpacks, routes, health checks, and resource limits must be adjusted for your foundation. Some foundations auto-detect the Java buildpack or use a different buildpack. Avoid hardcoding a buildpack name if the platform already manages default buildpacks.

Cloud Foundry provides PORT to the app instance. The application must listen on the port supplied by the runtime. You can configure Spring Boot with server.port=${PORT:8080} so it runs properly in both Cloud Foundry and local environments.

Do not put broker passwords or provider tokens into a committed manifest. Supply secrets via service bindings, secret management, or controlled pipeline variables. If the application reads credentials from VCAP_SERVICES, implement the corresponding configuration integration.

### 5.3. Pushing the Application

Build the artifact and push:

~~~bash
./mvnw clean package
cf push -f manifest.yml
~~~

Check status:

~~~bash
cf app spring-cloud-service-broker
cf logs spring-cloud-service-broker --recent
cf routes
~~~

Verify that the expected number of instances are running, the route works, health checks pass, and the application can reach the database and provider APIs.

Cloud Foundry supports manifests to keep deployment configuration consistent. Flags passed directly to cf push can override certain manifest values; manage the manifest as part of the release configuration.

### 5.4. Registering the Application as a Service Broker

Once the HTTPS route is active and authentication is configured, a Cloud Foundry admin can register the broker:

~~~bash
cf create-service-broker BROKER-NAME BROKER-USERNAME BROKER-PASSWORD https://broker.example.com
~~~

This is a syntax example with placeholders, not real credentials. Avoid recording plaintext passwords in scripts or command history. Use an organization-approved credential injection mechanism and restrict read permissions.

Inspect the broker:

~~~bash
cf service-brokers
cf marketplace
~~~

Service plan access can be managed per organization or platform-wide. An admin must enable service access for the relevant plans before developers can create instances.

For example, once a plan is published and access is granted:

~~~bash
cf create-service SERVICE-NAME PLAN-NAME INSTANCE-NAME
~~~

This command is a platform service consumption action; it is distinct from cf create-service-broker, which registers the broker endpoint with Cloud Foundry.

### 5.5. Updating the Broker After a New Release

When updating the artifact or configuration:

~~~bash
cf push -f manifest.yml
~~~

Use a rolling or blue-green deployment as supported by the foundation to minimize downtime. If database schemas change, ensure old and new versions are compatible during the transition. Never run breaking schema migrations while old instances are still serving requests or workers are processing operations.

After deployment, verify the catalog, authentication, and a test provision/bind flow. If the route or broker credentials change, update the broker registration according to the foundation's governance process.

## 6. Deploying on a Standalone Java Server

A broker can run on a Linux VM or physical server using an executable JAR. This model fits when the organization already has its own reverse proxy, load balancer, process manager, and secret management system.

The architecture typically includes:

- A Java runtime installed on the server.
- An executable JAR deployed into a versioned release directory.
- systemd or a service manager supervising the process.
- A reverse proxy/load balancer exposing HTTPS.
- A database and secret manager external to the process.
- Monitoring collecting health, logs, and metrics.

Do not run the broker inside an administrator's terminal session. When the SSH session ends, the process may stop or become difficult to manage. Use a service manager to start on boot, restart on failure, and manage process permissions.

### 6.1. Creating the User and Deployment Directory

Example on Linux:

~~~bash
sudo useradd --system --home /opt/service-broker --shell /usr/sbin/nologin service-broker
sudo mkdir -p /opt/service-broker/releases
sudo chown -R service-broker:service-broker /opt/service-broker
~~~

Separate release, log, and configuration directories. Place the JAR in a versioned directory so rollbacks do not require overwriting the running artifact.

### 6.2. Configuring systemd

Example unit file /etc/systemd/system/service-broker.service:

~~~ini
[Unit]
Description=Spring Cloud Service Broker
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=service-broker
Group=service-broker
WorkingDirectory=/opt/service-broker
EnvironmentFile=/etc/service-broker/service-broker.env
ExecStart=/usr/bin/java -XX:MaxRAMPercentage=75 -jar /opt/service-broker/current/service-broker.jar
SuccessExitStatus=143
Restart=on-failure
RestartSec=5
TimeoutStopSec=40
NoNewPrivileges=true
PrivateTmp=true

[Install]
WantedBy=multi-user.target
~~~

The environment file can hold profiles, database URLs, and non-sensitive parameters. If it contains credentials, restrict file permissions so only root and service-broker can read it; even better, use a secret manager or dedicated credential provider.

Example management commands:

~~~bash
sudo systemctl daemon-reload
sudo systemctl enable service-broker
sudo systemctl start service-broker
sudo systemctl status service-broker
~~~

Read logs via the journal:

~~~bash
sudo journalctl -u service-broker -n 100 --no-pager
~~~

Do not log credentials or sensitive request payloads to the journal. Configure appropriate log rotation, retention, and read permissions.

### 6.3. Exposing HTTPS via a Reverse Proxy

You can use Nginx, HAProxy, or an organizational load balancer to terminate TLS and forward requests to the Spring Boot process listening on loopback or a private interface.

Abbreviated Nginx configuration example:

~~~nginx
server {
    listen 443 ssl;
    server_name broker.example.com;

    ssl_certificate     /etc/ssl/certs/broker.crt;
    ssl_certificate_key /etc/ssl/private/broker.key;

    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_connect_timeout 5s;
        proxy_read_timeout 120s;
    }
}
~~~

This is an illustrative configuration. Add TLS policies, certificate rotation, request size limits, rate limiting, and trusted proxy settings for your infrastructure. Trust forwarded headers only from controlled proxies. Do not expose port 8080 directly to public networks if the reverse proxy is the intended protection layer.

OSB endpoints may perform long-running operations. Timeouts across the proxy, load balancer, platform, and broker must be aligned. For asynchronous operations, the acceptance response must be returned quickly per the OSB contract; the worker then performs the task in the background.

## 7. Deploying a WAR on a Servlet Container

If the organization requires deploying artifacts into an application server such as Apache Tomcat, a Spring Boot application on the Servlet stack can be packaged as a WAR.

Note: current Spring Boot documentation explicitly states that WebFlux uses embedded Reactor Netty by default and does not support traditional servlet-container WAR deployment. Therefore, this WAR model applies to compatible Servlet/MVC applications; do not apply it blindly to a WebFlux broker.

### 7.1. Configuring SpringBootServletInitializer

Main application class:

~~~java
@SpringBootApplication
public class ServiceBrokerApplication
        extends SpringBootServletInitializer {

    @Override
    protected SpringApplicationBuilder configure(
            SpringApplicationBuilder application) {
        return application.sources(ServiceBrokerApplication.class);
    }

    public static void main(String[] args) {
        SpringApplication.run(ServiceBrokerApplication.class, args);
    }
}
~~~

This class allows the servlet container to initialize the Spring Boot application through the Servlet initializer. Keep the main method if you still want the WAR to remain executable when supported by the build tool.

### 7.2. Maven WAR Configuration

In Maven, change the packaging:

~~~xml
<packaging>war</packaging>
~~~

Mark the embedded servlet container dependency as provided so the external container supplies the servlet runtime:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-tomcat</artifactId>
    <scope>provided</scope>
</dependency>
~~~

If using Gradle, apply the war plugin and put the runtime container dependency in providedRuntime per Spring Boot's documentation. Do not arbitrarily substitute compileOnly, as it can leave dependencies missing on the test runtime classpath.

Build:

~~~bash
./mvnw clean package
~~~

The resulting WAR is in target/. Deploy it to Tomcat or a servlet container compatible with the Servlet/Jakarta API version required by your Spring Boot version.

### 7.3. Operating on an Application Server

When deploying a WAR, verify:

- The Tomcat/servlet container version is compatible with Spring Boot.
- The Servlet API namespace and Jakarta version match.
- The application context path aligns with the registered broker URL.
- Datasource and connection pool configuration.
- TLS termination and reverse proxy setup.
- Logging, thread pools, and graceful shutdown.
- How rolling deployments or container restarts are performed.
- Multiple application versions do not concurrently write to incompatible schemas.

If the platform registered a URL with a context path, changing the context path requires updating the broker registration or route. Test the catalog endpoint after deployment rather than assuming the application always sits at the root path.

## 8. Deploying on Kubernetes

Kubernetes is suitable when an organization runs a container platform and needs rolling rollouts, autoscaling, network policies, or declarative workload management.

Package the broker as a container image, then use a Deployment, Service, and Ingress/Gateway. The database and secrets should live outside the Pod lifecycle.

An abbreviated Deployment manifest:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: service-broker
  namespace: service-broker
spec:
  replicas: 2
  selector:
    matchLabels:
      app: service-broker
  template:
    metadata:
      labels:
        app: service-broker
    spec:
      serviceAccountName: service-broker
      containers:
        - name: broker
          image: registry.example.com/platform/service-broker:1.0.0
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: kubernetes
            - name: SPRING_DATASOURCE_URL
              valueFrom:
                secretKeyRef:
                  name: service-broker-runtime
                  key: datasource-url
            - name: SPRING_DATASOURCE_USERNAME
              valueFrom:
                secretKeyRef:
                  name: service-broker-runtime
                  key: datasource-username
            - name: SPRING_DATASOURCE_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: service-broker-runtime
                  key: datasource-password
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              cpu: "1"
              memory: 1Gi
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            failureThreshold: 30
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            failureThreshold: 3
~~~

This is an illustrative template; add securityContext, imagePullSecrets, topology spread, PDB, network policies, and TLS settings for your cluster. The Secret name and keys must exist before the Pod starts.

Internal Service:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: service-broker
  namespace: service-broker
spec:
  selector:
    app: service-broker
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

Ingress or Gateway exposes an HTTPS endpoint for the platform. Expose only the OSB API and strictly necessary endpoints; never expose Actuator management endpoints to the Internet.

### 8.1. Health Probes and Readiness

- Startup probe gives the application enough time to boot.
- Liveness probe checks whether the process is still alive to keep running.
- Readiness probe determines whether the Pod can accept new requests.

Do not include slow external provider APIs in the liveness probe. A transient provider outage should not cause Kubernetes to restart every broker Pod. Readiness may depend on the database if the broker cannot safely handle requests when the state store is unavailable; avoid overly broad dependency checks that cause flapping.

### 8.2. Scaling and Rollouts

When increasing replicas, all Pods must share the same database, idempotency store, and operation records. Workers must claim operations using a lease or another atomic mechanism to avoid duplicate processing.

HPA can scale on CPU or custom metrics. However, cap maxReplicas according to connection pools and provider rate limits. Rolling updates require database schema compatibility between old and new versions.

Deploy and verify:

~~~bash
kubectl apply -f service-broker.yaml
kubectl rollout status deployment/service-broker -n service-broker
kubectl get pods,service,ingress -n service-broker
kubectl logs deployment/service-broker -n service-broker --since=15m
~~~

Kubernetes manages containers and traffic; it does not automatically become an OSB consumer. If another platform calls the broker, it must be able to reach the HTTPS endpoint. If a Kubernetes cluster wants to consume a broker via OSB, it needs an OSB-integrating controller/client.

## 9. Environment-Specific Configuration and Secret Management

The same artifact should be deployable across multiple environments without rebuilding just to change a database URL or provider token.

Configuration can be categorized as follows:

| Data | Examples | How to Manage |
|---|---|---|
| Runtime | Port, profile, timeouts, log levels | Environment variables or ConfigMap |
| Platform endpoint | Public broker URL, trusted proxies | Environment-specific configuration |
| Database | JDBC/R2DBC URL, pool size | Environment and secret references |
| Broker authentication | Username/password or credential material | Secret manager |
| Provider credentials | Cloud token, API key, client certificate | Secret manager, rotation |
| TLS | Certificate, private key, truststore | Certificate manager/secret volume |
| Business state | Instances, bindings, operations | Durable database |

Do not commit secrets into manifests, Dockerfiles, application.yml, or shell scripts. Kubernetes Secrets can be mounted or injected, but require encryption at rest and appropriate RBAC. On Cloud Foundry, use service bindings or the foundation's secret mechanism; on standalone servers, use a secret manager or files with restricted access permissions.

Do not log the entire environment, VCAP_SERVICES, or credential objects. When rotating provider tokens or broker authentication credentials, follow a safe secret update and rollout procedure to avoid downtime.

## 10. Authentication and TLS Between Platform and Broker

The OSB API is typically called by the platform over HTTPS with broker authentication configured per the integration. Align on:

- Broker base URL.
- Supported API versions.
- Platform-to-broker authentication mechanism.
- TLS certificates and trust chain.
- Network allowlists or private connectivity if applicable.
- Timeouts and request size limits.
- How broker credentials are rotated.

Cloud Foundry can store a username/password when an admin registers the broker. The platform sends credentials when calling the broker using the mechanism supported by the integration. The Spring application must configure the corresponding authentication filter/security; never assume HTTPS alone protects the endpoint.

If using a reverse proxy, make clear whether TLS terminates at the proxy or at Spring Boot. Trust X-Forwarded-* headers only from trusted proxies. Do not expose sensitive admin or actuator endpoints over the same public route.

## 11. Databases, Operations, and Idempotency Across All Runtimes

Deployments can replace processes at any time. Cloud Foundry can restart an app instance; systemd can restart a service after a failure; Kubernetes can reschedule a Pod. Therefore, the broker must not depend on process memory to hold state needed for retries.

Data that must be stored durably:

- Service instance ID and provider resource ID.
- Service binding ID and provider principal ID.
- Operation ID, operation type, state, and last operation result.
- Request fingerprint and idempotency key.
- Outbox events, retry schedules, and worker leases.
- Secret references rather than plaintext secrets.
- Audit metadata and correlation IDs.

When a platform retries provisioning on a different replica, the broker must recognize the prior request and return the appropriate status/result. When a worker restarts mid-deprovision, the operation must resume from a checkpoint. If a provider times out after causing side effects, reconciliation is required before creating or deleting resources again.

Do not use sticky sessions as a substitute for persistence. Sticky sessions provide no guarantee when an instance is replaced and do not allow other workers to read the operation.

## 12. Separating the API Process and Background Worker

A broker can process long-running operations in two models:

**Single process**: the API and worker run in the same application. Simple to deploy, but requires bounding worker concurrency, graceful shutdown, and preventing multiple replicas from processing the same job.

**Two processes/Deployments**: the API receives requests and writes operation/outbox records; the worker reads from the queue/database and calls the provider. Each can scale independently with separate resource controls.

In both models:

1. Persist the operation and outbox durably before returning an async response.
2. Workers claim operations using a lease or atomic update.
3. Call the provider with a stable idempotency key.
4. Persist the provider operation/resource reference.
5. Retry according to a bounded policy.
6. Reconcile indeterminate outcomes.
7. Update state so last_operation reflects the true outcome.

Do not spawn a background task purely on a thread inside an HTTP handler and return an async response. A process restart can lose the task. Use a durable database/outbox or queue.

## 13. Health Checks, Graceful Shutdown, and Timeouts

Each runtime has its own health check mechanism, but the broker must distinguish three concepts:

- **Process health**: the JVM is alive and not deadlocked.
- **Readiness**: the broker can accept new requests with required dependencies available.
- **Business operation health**: running operations are making progress rather than stuck.

Avoid putting all provider dependencies into liveness. A provider outage does not mean the JVM is broken. Readiness may check the state-store database, though consider the impact if the database is briefly slow.

Graceful shutdown should:

1. Stop accepting new requests.
2. Wait for in-flight requests within the allowed deadline.
3. Stop workers from claiming new operations.
4. Let workers finish or release leases on running operations.
5. Close connection pools and clients.
6. Exit the process before the runtime force-kills it.

Timeouts across the platform, proxy, runtime, and provider must be consistent. If an operation takes several minutes, use the OSB asynchronous flow rather than holding an HTTP connection open too long.

## 14. Scaling and High Availability

Scaling a broker is not just adding more processes. You must account for the database, provider quotas, connection pools, and worker concurrency.

| Component | How to Scale | Limits to Account For |
|---|---|---|
| API | Multiple app instances, server processes, or Pod replicas | CPU, memory, request concurrency |
| Worker | Multiple worker consumers | Leases, provider rate limits, queue depth |
| Database | Connection pools, HA/replicas, partitioning/indexing | Connection count, transaction contention, storage |
| Secret manager | Controlled client pooling/caching | Rate limits, secret rotation, access policies |
| Provider | Adapter concurrency and backoff | Quotas, API rate limits, operation duration |

Different runtimes implement scaling differently:
- Cloud Foundry scales app instances via configuration or the CLI.
- Standalone servers scale via multiple nodes/processes behind a load balancer.
- Kubernetes scales Deployment replicas or uses HPA.

Do not scale API replicas beyond database capacity. A broker that accepts more requests may bottleneck the provider or state store. Apply per-provider and per-tenant concurrency limits where needed.

## 15. Logging, Metrics, and Auditing in Deployment

Every environment needs centralized log collection and sufficient metrics to diagnose operations.

Useful fields:
- Opaque operation IDs and correlation IDs.
- Controlled instance/binding references.
- Operation types and state transitions.
- Provider adapter name and safe provider request IDs.
- Duration, retry count, and error category.
- Runtime instance ID or Pod name to identify the process.

Do not log passwords, tokens, connection strings, request bodies, or credentials objects. Do not use high-cardinality values like instance IDs, tenant names, or email addresses as metric labels. Traces and exception messages must also be sanitized.

Audit logs should record the actor, timestamp, operation, and outcome. Access to logs must be restricted by role and governed by retention policies.

## 16. Release and Rollback Workflow

A broker release must validate both application code and data compatibility. General workflow:

1. Build an artifact or container image from an identified source revision.
2. Run tests and dependency/image checks.
3. Provision environment configuration and secrets in the management system.
4. Verify schema migrations are backward-compatible.
5. Deploy to staging.
6. Verify health, catalog, and authentication.
7. Run end-to-end tests for provision, bind, unbind, update, and deprovision.
8. Verify async operations, retries, and provider reconciliation.
9. Promote the exact same artifact to production.
10. Monitor errors, latency, operation backlogs, and provider failures.

Rolling back application code does not automatically roll back database schemas or provider side effects. Use expand/contract migrations: add compatible structures first, deploy new code, backfill, and only remove old structures once no older version uses them.

On Cloud Foundry, use an appropriate rolling/blue-green strategy. On standalone servers, deploy a new release directory and switch symlinks/service configuration after verification. On Kubernetes, use Deployment rollouts and retain previous image versions for rollback.

Do not roll back if old and new workers interpret operation state incompatibly. Ensure operation records and schemas remain readable by the version being restored.

## 17. End-to-End Deployment Verification

A deployment is only considered ready when the platform can call the broker and the broker can execute the lifecycle with the provider.

Verification checklist:

| Test | Expected Outcome |
|---|---|
| DNS/route/Ingress | Platform can reach the broker base URL |
| TLS | Certificate is valid and hostname matches |
| Authentication | Valid callers are permitted; invalid callers are rejected |
| Catalog | JSON matches the OSB API version and plans/capabilities |
| Provision | Instance is created and state is durably persisted |
| Async operation | Platform polls last_operation until the final result |
| Binding | Credentials are created and returned properly to the consumer |
| Unbind | The exact principal/credentials are revoked |
| Update | State and provider configuration are updated |
| Deprovision | Resources are reclaimed and the operation completes |
| Retry | Repeated requests do not create duplicate resources |
| Restart | Operations resume after a process/Pod restart |
| Multi-replica | Requests hitting another replica see the same state |
| Secret rotation | Broker keeps working after credentials change |
| Rollback | Previous version can read compatible schemas/operations |

Beyond health endpoints, test from the platform consumer's actual network. A successful catalog request from a developer workstation does not prove Cloud Controller or a production platform can reach the route.

## 18. Common Deployment Pitfalls

**Deploying the application but forgetting to register the broker.** Cloud Foundry may run the broker app while Cloud Controller still does not know the endpoint. Complete both app deployment and create-service-broker.

**Hardcoding a port incompatible with the runtime.** Cloud Foundry injects PORT dynamically; configure Spring Boot to read that environment variable.

**Using WAR for WebFlux.** Current Spring Boot versions do not support traditional WAR deployment for WebFlux. Use an executable JAR or an appropriate container runtime; use WAR only for compatible Servlet stacks.

**Storing state on the local filesystem or heap.** Restarts or scaling lose data. Use a durable database/secret store.

**Putting credentials in manifests or images.** Secrets can leak via Git, image layers, or logs. Use a secret manager and least-privilege access.

**Configuring health checks on the wrong endpoint.** The runtime may restart a booting app or route traffic to an unready app. Distinguish liveness from readiness.

**Holding HTTP requests open for long operations.** Proxies or platforms time out. Use OSB asynchronous operations when appropriate.

**Scaling workers without leases/idempotency.** Multiple processes may call the provider concurrently. Use atomic claims, stable keys, and reconciliation.

**Rolling back code while ignoring migrations.** Older versions may not be able to read the new schema. Use compatible migrations and have a data rollback plan.

**Checking only runtime health.** A healthy process does not mean the catalog or provider adapter works. Test the OSB lifecycle end-to-end.

## 19. Choosing an Environment by Operational Needs

**Cloud Foundry** fits when the organization already runs a foundation and wants the runtime to manage routes, app instances, staging, environments, and logs. It can also act as the OSB consumer, though deploying the broker and registering it remain two separate actions.

**Application servers** fit when systems rely on Java application servers or existing VM operations workflows. An executable JAR is usually simplest for Spring Boot; WAR is for Servlet apps that must deploy into a servlet container. For WebFlux, use an executable JAR or container instead of traditional WAR deployment.

**Kubernetes** fits when the organization runs container orchestration and needs declarative deployments, autoscaling, network policies, and rollouts. Use a Deployment for the stateless broker API, Service/Ingress/Gateway for networking, ConfigMap/Secret for configuration, and a durable database for state. Kubernetes is only a runtime unless a controller/client is integrated to consume the OSB API.

Whichever environment you choose, ensure the broker has a stable HTTPS endpoint, explicit authentication, a durable state store, recoverable operations, and tested release/rollback procedures.

## 20. Deployment Principles in Spring Cloud Service Broker

Deploy the broker as a Spring Boot application implementing the OSB API. Choose an executable JAR for process-managed or container runtimes; choose a WAR only when a Servlet application must run in a compatible servlet container. On Cloud Foundry, push the application with a manifest and then register that route with Cloud Controller as a service broker. On standalone servers, use systemd/a service manager and an HTTPS reverse proxy. On Kubernetes, use a Deployment, Service, Ingress/Gateway, probes, and secret management.

Never rely on process memory to store instances, bindings, or operations. Every runtime must share a state database, idempotency records, and a durable outbox/queue. Separate the API and worker when independent scaling is needed; configure graceful shutdown, timeouts, and retries according to provider characteristics.

Before announcing the broker, verify the catalog, authentication, provision, binding, unbinding, update, deprovision, last_operation, retries, and restart recovery from the platform consumer's network. A deployment is complete when the runtime is stable, the platform can reach the endpoint, and the broker preserves accurate resource lifecycles across restarts, rollouts, and provider failures.

## References

- [Spring Cloud Open Service Broker](https://spring.io/projects/spring-cloud-open-service-broker/)
- [Spring Boot – Traditional Deployment](https://docs.spring.io/spring-boot/how-to/deployment/traditional-deployment.html)
- [Spring Boot – Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)
- [Cloud Foundry – Pushing an app with cf push](https://docs.cloudfoundry.org/devguide/deploy-apps/deploy-app.html)
- [Cloud Foundry – Deploying with app manifests](https://docs.cloudfoundry.org/devguide/deploy-apps/manifest.html)
- [Cloud Foundry – Managing Service Brokers](https://docs.cloudfoundry.org/services/managing-service-brokers.html)
- [Cloud Foundry – Rolling app deployments](https://docs.cloudfoundry.org/devguide/deploy-apps/rolling-deploy.html)
- [Kubernetes – Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Kubernetes – Services](https://kubernetes.io/docs/concepts/services-networking/service/)
- [Kubernetes – Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/)
- [Kubernetes – Probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/)
- [Kubernetes – Secrets](https://kubernetes.io/docs/concepts/configuration/secret/)
- [Open Service Broker API Specification](https://github.com/openservicebrokerapi/servicebroker/blob/master/spec.md)
