# Stateless, Stateful Applications, and Data That Must Persist Across Deployments

In the **Containerization Fundamentals and Choosing Deployment Models** chapter, classifying applications by how they use data helps select the right way to package, run, and update containers. This is a core part of **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**: understanding images, layers, runtimes, and isolation mechanisms via namespaces and cgroups to build, distribute, and operate applications safely.

A container can be stopped, deleted, and recreated from the same image. Therefore, deployment design must answer two questions: which components can be replaced at any time, and which data must remain intact after that component is replaced? The answers lead to the two concepts **stateless** and **stateful**.

## 1. Where does application state live?

A container image is an immutable package made up of read-only layers. When the runtime creates a container, it adds a writable layer for changes generated at runtime. The runtime uses namespaces to isolate views of processes, networking, mounts, and other resources; cgroups limit and monitor CPU, memory, and other system resource usage.

The writable layer belongs to the container's lifecycle. It usually stays intact when a container is merely stopped and started again, but is lost when the container is removed and recreated. A deployment may create a new container from a new image, replace an old container, or move the workload to another host. Consequently, business data placed in the writable layer risks disappearing during deployment.

The storage layers can be visualized as follows:

~~~text
Image
  ├── OS and library layers (read-only)
  ├── Application layer (read-only)
  └── Default configuration layer (read-only)
             |
             v
Container runtime
  ├── Container writable layer (short-lived)
  ├── Mounted volume or bind mount (separate lifecycle)
  └── Connections to external data services
~~~

An image describes how to create the application's runtime environment; it is not the place to store state generated while serving users. Creating a new image should also not depend on live production data.

Virtual machines typically have virtual disks tied to the VM lifecycle, whereas containers share the host kernel and can be quickly recreated from an image. However, both models require a clear storage and backup plan. Placing data on a VM disk or inside a container should never be treated as sufficient guarantee of recoverability.

## 2. Stateless applications

A **stateless** application does not need to keep session state or local business data between requests in order to process the next request. Each instance can handle an incoming request independently, relying on data sent with the request or shared storage services.

For example, an API receives a product details request, reads data from a database, and returns the result. If one API instance stops unexpectedly, another instance can continue handling the next request because the product information does not reside solely in the memory or filesystem of the stopped instance.

Common characteristics:

- Instances can be created or replaced from the same image without recovering local data.
- Multiple replicas can run behind a load balancer to increase serving capacity.
- Does not rely on a specific container to retain user sessions.
- Environment configuration, credentials, and business data are supplied via external mechanisms.
- Logs are written to stdout/stderr or forwarded to a centralized logging system rather than stored solely inside the container filesystem.

Stateless does not mean the entire system has no state. A stateless API still typically reads from and writes to a database, cache, or message broker. Stateless means the API instance itself is not the sole place holding state required for instances to continue serving.

### 2.1. Handling sessions and temporary data

If sessions are stored in one instance's memory, users may lose their session when the next request is routed to another instance. This can be solved by storing sessions in a shared store such as Redis or a database, so every instance accesses the same state.

Sticky sessions can keep a user on the same instance for a period, but they create a dependency on that instance. When the instance is replaced or disconnects, the session can still be lost without a shared store. For systems that scale and deploy frequently, externalizing session storage is usually easier to operate.

Uploaded data should also not reside solely in a directory inside an API container. Store files in object storage or a shared storage system, and store metadata and reference keys in a database. That way, every API instance can access the same file without sharing a writable layer.

### 2.2. Why is statelessness advantageous for deployment?

When an application does not keep critical data inside individual instances, the system can:

- Add instances to handle increased load.
- Replace failed instances with new ones.
- Deploy new versions via rolling updates.
- Shift workloads to other nodes during maintenance or node failures.
- Restore serving capacity by recreating containers from a released image.

These capabilities only work well when external dependencies such as databases, caches, object storage, and message brokers are also properly designed for capacity, availability, security, and recoverability.

## 3. Stateful applications

A **stateful** application or workload needs to preserve data or stable identity across restarts, replacements, or rescheduling to another location. State may be transactional data, queues, search indexes, user files, logs requiring long-term retention, or synchronization data between nodes.

Common examples:

- PostgreSQL or MySQL storing business data.
- A message broker storing unprocessed messages.
- A search engine storing built indexes.
- A file storage service managing uploaded data.
- A distributed workload requiring stable node identity to coordinate cluster membership.

For stateful workloads, both the container lifecycle and the data lifecycle must be managed together. Removing a container can be a routine deployment step; deleting a volume containing a database can be a severe incident.

Stateful does not mean a single process or inability to scale. Databases can use replication, sharding, or clustering. However, those mechanisms require rules for synchronization, write authority, quorum, recovery, and data consistency. Simply increasing container replicas does not automatically create a safe data cluster.

## 4. Classifying by where state is stored

Classify each component by where state is stored and the impact when an instance is replaced. A real-world system usually combines both patterns:

| Component | How state is used | Typical deployment approach |
|---|---|---|
| Request-handling API | Keeps no local business state | Stateless, can run multiple replicas |
| Static-content web frontend | Content lives in the image or CDN | Stateless |
| User sessions | Shared across instances | Stateless API, sessions stored in Redis/database |
| Database | Data must survive deployments | Stateful, persistent volumes or managed database service |
| Message broker | Messages may need to survive restarts | Stateful, persistent storage and appropriate replication |
| User files | Need multi-instance access and long-term persistence | Object storage or shared filesystem |
| Reconstructible cache | Can be lost and reloaded from primary source | Can use external cache; persistence level depends on requirements |
| Operational logs | Need lookup after container removal | Centralized log collection |

An application can have stateless processing components and stateful storage components. For instance, an e-commerce service has multiple stateless API replicas, a stateful database, a shared cache, and object storage for product images. This design allows frequent API updates without tying business data to individual replicas.

## 5. Storage options and data lifecycles

### 5.1. Container writable layer

The writable layer fits temporary data during process execution, such as intermediate files, rebuildable caches, or scratch data. It is unsuitable for databases, user files, or any data that must survive container recreation.

Stop/start should not be treated as the sole test for data durability. Test the actual deployment scenario: remove the old container, create a new container from the image, and verify that data to be preserved remains accessible from the chosen storage location.

### 5.2. Bind mount

A bind mount attaches a specific path on the host into the container. It is useful in development when editing source code on the host and seeing changes inside the container, or when an application must access a host-managed directory.

Bind mounts depend on the host's filesystem structure and permissions. When a container moves to another node, that path may not exist or may hold different data. Therefore, paths, permissions, backups, and data migration procedures must be managed.

### 5.3. Named volume

A named volume is managed by the runtime and has a lifecycle separate from the container. This is a common choice for storing database data in single-host container or development environments.

Volumes preserve data when a container is deleted, provided the volume itself is not deleted and the underlying storage remains intact. Volumes do not automatically create backups, replicate to other machines, or guarantee database recovery from logical errors or data corruption.

### 5.4. Storage managed by a platform or external service

In multi-node environments, workloads can use persistent volumes attached by the orchestration platform. Storage may be backed by block storage, a network filesystem, or a specialized solution. Check access modes, performance, volume attachment capabilities, deployment zone constraints, and node failure handling.

Object storage fits files and blobs accessed via APIs, offering scalability without tying storage to a single container's filesystem. Managed databases can reduce infrastructure operational burden, though development teams remain responsible for schemas, access permissions, backups, retention, and recovery testing.

| Storage type | Data typically placed there | What needs to be managed |
|---|---|---|
| Writable layer | Temporary files, rebuildable cache | Lost when container is deleted |
| Bind mount | Dev source code, host-managed directories | Host paths and permissions |
| Named volume | Persistent container data on one runtime | Volume lifecycle, backups, recovery |
| Platform persistent volume | Databases or data attached across multiple nodes | Access modes, placement, performance, re-attachment |
| Object storage | Images, videos, attachments, exports | Access permissions, versioning, retention, lifecycle |
| External database service | Transactional and structured data | Connectivity, authentication, backups, HA, and cost |

## 6. Deployment pattern: stateless API and stateful PostgreSQL

The example below uses Docker Compose to run an API and PostgreSQL. The API is created from an image and is replaceable. PostgreSQL stores data in a named volume called **pgdata**. Both services read the password from a secret file mounted into the containers.

~~~yaml
services:
  api:
    image: registry.example.com/catalog-api:1.4.0
    ports:
      - "8080:8080"
    environment:
      DB_HOST: db
      DB_PORT: "5432"
      DB_NAME: appdb
      DB_USER: app_user
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    depends_on:
      db:
        condition: service_healthy
    restart: unless-stopped

  db:
    image: postgres:17
    environment:
      POSTGRES_DB: appdb
      POSTGRES_USER: app_user
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app_user -d appdb"]
      interval: 10s
      timeout: 5s
      retries: 5
    restart: unless-stopped

volumes:
  pgdata:

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

In this example:

- The API connects to the database via service name **db** on the default network created by Compose. The API does not need to know a fixed IP address of the database container.
- The API receives the secret path via **DB_PASSWORD_FILE**; the application must be coded to read that file's contents.
- PostgreSQL receives the password via **POSTGRES_PASSWORD_FILE**, an option supported by the official PostgreSQL image.
- **pgdata** is mounted into PostgreSQL's data directory. When the database container is recreated, the volume continues providing existing data.
- The healthcheck tells Compose to wait until the database reports ready before starting the API. The application must still handle database connection drops after startup.
- The password file is only an example for controlled environments. Do not commit secret files to Git; production should use the platform's secret store and restrict file read permissions.

Start and inspect the services:

~~~bash
docker compose up -d
docker compose ps
docker compose logs -f api
~~~

After confirming the database has data, you can test recreating the containers:

~~~bash
docker compose down
docker compose up -d
~~~

Named volumes are preserved by default after **docker compose down**, so PostgreSQL can reuse the data in **pgdata**. Conversely, the command below also deletes Compose-managed volumes for the project:

~~~bash
docker compose down -v
~~~

Use the **-v** option only when you intentionally want to delete data. In environments with data that must be kept, verify target volumes and backup status before executing a delete operation.

Volumes can be inspected with:

~~~bash
docker volume ls
docker volume inspect <volume-name>
~~~

This example illustrates separating the API lifecycle from database data. It is not yet a complete production configuration: proper secret management, automated backups, monitoring, resource limits, image update policies, disaster recovery, and environment-specific security configurations must be added.

## 7. Deploying and scaling without data loss

### 7.1. Scaling stateless components

For a stateless API, an orchestrator or load balancer can distribute requests across multiple replicas. When deploying a new version, the system can create new replicas, check readiness, and gradually shift traffic to the new version. Old replicas are stopped after in-flight requests finish or the drain timeout expires.

The application needs to:

- Avoid storing sessions or critical files in the local filesystem.
- Expose a readiness check reflecting ability to accept requests.
- Handle termination signals, stop accepting new requests, and finish in-progress work within the grace period.
- Reconnect to databases, caches, and brokers when dependent services restart.
- Keep configuration outside the image so the same image can run across multiple environments.

### 7.2. Operating stateful components

For databases or brokers, clearly determine which volume holds the data, which node the volume is attached to, who has write permissions, and how recovery works if a node or storage fails. Do not scale replicas by attaching the same volume to multiple instances unless the storage system and application support concurrent access modes.

In Kubernetes, a StatefulSet provides stable network identity and ordering for Pods; a PersistentVolumeClaim requests storage for each workload. These two mechanisms help manage stateful workloads, but do not replace backups, replication, consistency checks, or recovery procedures. Verify that the actual storage class and access mode meet application requirements.

### 7.3. Schema updates and version compatibility

Deploying a new application version may simultaneously change the database schema. If old and new versions run concurrently during a rolling update, both may access the database for a period. Migrations must be designed so all running versions remain compatible during the transition window.

A common workflow:

1. Back up data and verify recoverability before risky changes.
2. Add new structures in a way that keeps the current version working.
3. Deploy an application version capable of reading or writing the new structure.
4. Migrate data incrementally while monitoring errors, latency, and consistency.
5. Remove old structures only after no running version depends on them.

If a migration deletes or transforms data irreversibly, an image rollback is insufficient to restore the old state. In that case, a separate data recovery plan and pre-defined deployment halt criteria are required.

## 8. Protecting data and resources

Long-lived data must be protected throughout its lifecycle, from creation to deletion:

- **Access permissions:** grant least privilege to container users, services, and storage; avoid running processes with elevated privileges unnecessarily.
- **Secrets:** never bake passwords, tokens, or private keys into images or source code. Use a secret store, restrict readers, and enforce rotation procedures.
- **Encryption:** consider encryption in transit and at rest, especially for sensitive data and backups.
- **Backups:** define frequency, retention period, data scope, recovery point, and owners. Backups must be stored separately from workloads that might fail.
- **Restore testing:** periodically restore into a test environment to verify backups are usable and recovery times meet requirements.
- **Monitoring:** track volume capacity, data growth rate, I/O errors, connections, replication lag, and remaining free space.
- **Resource limits:** configure appropriate CPU and memory limits using runtime or platform mechanisms. Insufficient memory can terminate processes; insufficient storage space can stop database writes.
- **Data lifecycle:** set retention policies, long-term archival, and deletion according to business requirements.

Cgroups help control process resources, yet CPU or memory limits do not replace database and storage capacity planning. A stateful workload requires monitoring both compute resources and storage layer health.

## 9. Common design mistakes

**Storing user files in an API container directory.** When the API is redeployed or runs multiple replicas, files can be lost or exist on only one instance. Move files to object storage or a shared storage system and store references in the database.

**Storing sessions in each replica's memory.** The next request may hit a different replica. Use a shared session store or design an appropriate stateless authentication mechanism.

**Assuming a named volume equals a backup.** Volumes only decouple data from the container lifecycle. They can still be deleted, corrupted, or affected by logical bugs. Maintain independent backups and test restores.

**Using one volume for multiple database replicas without checking concurrent write support.** Attaching the same storage does not create transaction synchronization. Use a replication or clustering model supported by the database.

**Packaging production data into an image.** Images should contain the application and required dependencies. Runtime data, secrets, and environment configuration must be managed separately.

**Deploying migrations incompatible with the old version.** Rolling updates can cause two versions to access different schemas simultaneously. Plan phased migrations and prepare a recovery strategy.

**Deleting volumes during cleanup scripts.** Resource cleanup commands can cause unintended data loss. Distinguish temporary resources from volumes to keep, verify exact names, and confirm backup status before deleting.

## 10. Workflow for choosing a deployment model

When designing a containerized service, walk through the following questions in order:

1. Does the component need to preserve state between two requests or two restarts?
2. Can that state be moved to a shared database, cache, broker, or object storage?
3. If the container were deleted right now, which data must remain intact and which data can be regenerated?
4. Does storage need to be accessed from multiple nodes or replicas? Is concurrent access supported?
5. Who is responsible for backups, restores, replication, encryption, access control, and retention?
6. When updating images or schemas, can old and new versions run side by side during transition?
7. How will you verify that data remains intact after creating a new container and can be recovered after an incident?

For a stateless API, the goal is to create and replace instances easily from released images. For a database or stateful workload, the goal is to keep data consistent and recoverable across container, node, and version changes. Many systems combine both: a stateless processing layer scaling flexibly, and a stateful data layer operated with proper storage, backups, and recovery procedures.

Good design starts with clearly identifying how long data must persist, who needs access, and what happens when a container disappears. When those requirements are reflected in storage choices and deployment workflows, containers can be recreated frequently while business data remains intentionally managed.
