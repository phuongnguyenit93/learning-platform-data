# Distinguishing Docker Compose from Docker Swarm and Kubernetes

When an application consists of multiple containers, you typically need to declare services, wire networks, persist data, inject configuration, and know when each component is ready. **Docker Compose**, **Docker Swarm**, and **Kubernetes** all address parts or all of these needs, yet they solve operational problems at different levels.

In the **DEVOPS_DOCKER_COMPOSE** module, the focus is on using Docker Compose to declare and operate reproducible multi-container stacks for development and integration testing. Understanding the boundaries with Swarm and Kubernetes helps you choose the right tool and avoid expecting a `compose.yaml` file to automatically become a multi-host production orchestration system.

## 1. What Questions Do the Three Tools Answer?

- **Docker Compose**: *How do you start and manage a multi-container application through one unified configuration?* The Compose CLI reads files following the Compose Specification, creates services, networks, and volumes, and controls containers via the Docker Engine it is connected to. Typical usage is a developer's laptop, a CI runner, or a single server.
- **Docker Swarm**: *How do you maintain services at a desired replica count across a cluster of Docker Engines?* Swarm mode is built into Docker Engine, featuring managers, workers, a scheduler, services, tasks, overlay networks, and replica update mechanisms.
- **Kubernetes**: *How do you declare and operate workloads across a cluster with a rich orchestration system and API?* Kubernetes uses objects such as Pod, Deployment, Service, ConfigMap, Secret, and PersistentVolumeClaim; controllers continuously reconcile actual state toward desired state.

```mermaid
flowchart TB
    A["Multi-container application"] --> B{"Operational need"}
    B -->|"Run stack on one Docker Engine"| C["Docker Compose"]
    B -->|"Distribute services across a Docker Engine cluster"| D["Docker Swarm"]
    B -->|"Cluster orchestration with rich API and ecosystem"| E["Kubernetes"]
    C --> F["Service, network, volume, healthcheck"]
    D --> G["Replica, scheduling, rolling update"]
    E --> H["Deployment, Service, probe, PVC, controller"]
```

**Core point:** Compose is a tool for defining and running multi-container applications; Swarm and Kubernetes are **cluster orchestration platforms**. A Compose stack can serve simple production workloads if the operational limits of a single Docker Engine are acceptable, but Compose itself does not provide a scheduler to distribute replicas across multiple nodes.

## 2. Quick Comparison Table

| Criterion | Docker Compose | Docker Swarm | Kubernetes |
|---|---|---|---|
| Declaration unit | `services`, `networks`, `volumes`, `secrets` in `compose.yaml` | Services/stacks and `deploy` settings | API resources: Pod, Deployment, Service, PVC, etc. |
| Typical runtime scope | One Docker Engine at a time | Manager/worker cluster running Docker Engine | Cluster with control plane and worker nodes |
| Launch command | `docker compose up` | `docker stack deploy`, `docker service create` | `kubectl apply` or equivalent deployment tool |
| Service replication | Can increase container count on the same Engine; watch for port/resource conflicts | Scheduler places replicas across eligible nodes | Scheduler places Pods across eligible nodes |
| Maintaining desired state | Compose commands manage lifecycle; Docker Engine restart policies can restart containers | Swarm manager reconciles replicas and replaces failed tasks | Controllers continuously reconcile declared state; kubelet manages containers in Pods |
| Networking and service discovery | Docker networks, DNS by service name | Overlay networks and service discovery, with routing mesh | Cluster Service/DNS; Pod connectivity via CNI |
| Application updates | Typically re-run `docker compose up -d`; no built-in cluster rollout workflow like Swarm/K8s | Service-level rolling updates and configuration rollback | Deployment-level rolling updates and rollout history/rollback |
| Persistent data | Named/bind volumes on Engine or volume drivers | Must address storage location when tasks move between nodes | PVC, StorageClass/CSI; stateful workloads often use StatefulSet |
| Complexity | Low, convenient for dev and CI | Moderate, suited to relatively compact Docker clusters | Higher, with more APIs and operational components |

These tools can coexist in one workflow: development teams use Compose locally and in CI, then package images to deploy on Swarm or Kubernetes. **Images can be reused; deployment configurations do not necessarily translate one-to-one.**

## 3. Docker Compose Example: Reproducible Integration Environment

Suppose you need PostgreSQL alongside an Adminer UI to inspect data. Create `compose.yaml` as follows:

```yaml
name: compose-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: demo
      POSTGRES_USER: demo
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - lab
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U demo -d demo"]
      interval: 5s
      timeout: 3s
      retries: 10

  adminer:
    image: adminer:4
    ports:
      - "127.0.0.1:8080:8080"
    environment:
      ADMINER_DEFAULT_SERVER: db
    depends_on:
      db:
        condition: service_healthy
    networks:
      - lab

secrets:
  db_password:
    file: ./secrets/db_password.txt

volumes:
  db_data:

networks:
  lab:
```

Before running, create `secrets/db_password.txt` with a sufficiently strong password (single line) and keep this file out of Git. The file must exist at the path relative to `compose.yaml`. This is a **file-based secret mounted into containers by Compose**, not an automatically encrypted secrets vault on the host.

```bash
docker compose config --quiet
docker compose up -d
docker compose ps
docker compose logs -f db
```

Press `Ctrl+C` to stop following logs (containers keep running). Visit `http://localhost:8080`, enter username `demo`, database `demo`, and the password you created; set server in Adminer to `db`. When done testing:

```bash
docker compose down
```

In this example:

1. **Services** `db` and `adminer` are described in one place; `docker compose up` creates the corresponding containers.
2. **Network** `lab` allows Adminer to connect to PostgreSQL via internal DNS `db` without publishing PostgreSQL's port to the host.
3. **Volume** `db_data` persists PostgreSQL data when containers are recreated. Regular `docker compose down` preserves named volumes; **`docker compose down --volumes` deletes project volumes**, which can wipe test data.
4. **Environment variables** configure the database and connection target. `.env` is commonly used for variable substitution in Compose, while `env_file`/`environment` injects variables into containers; `.env` should not be treated as a secret manager.
5. **Healthcheck** uses `pg_isready` to confirm PostgreSQL accepts connections. `depends_on: condition: service_healthy` ensures Adminer is created/started only after `db` reaches healthy status at startup. This **does not** guarantee the DB stays healthy forever or automatically restart Adminer if connections break later; applications still need retry/backoff logic.

This type of stack is ideal for learning how to reproduce environments, handle configuration, run integration tests, and investigate failures with `docker compose ps`, `docker compose logs`, and `docker compose exec`.

## 4. When the Problem Becomes a Cluster: Docker Swarm

Suppose a web service needs three replicas across multiple Docker hosts. Swarm allows declaring replica count, update policy, and overlay networking. Example `stack.yml` for Swarm:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - target: 80
        published: 8080
        protocol: tcp
        mode: ingress
    networks:
      - frontend
    deploy:
      replicas: 3
      update_config:
        parallelism: 1
        order: start-first
      restart_policy:
        condition: on-failure

networks:
  frontend:
    driver: overlay
```

On a manager node of an initialized Swarm, run:

```bash
docker stack deploy -c stack.yml demo
docker stack services demo
docker service ps demo_web
```

The Swarm manager creates **tasks** to fulfill `replicas: 3` and can place them across eligible nodes. `update_config` rolls out new versions incrementally; the ingress routing mesh accepts connections on the published port. To run across multiple physical machines, nodes must be joined to the Swarm, inter-node networking must be configured, and images must be pullable by those nodes.

**Do not assume a local Compose file will run identically with `docker stack deploy`:** Swarm stack deployment supports a different feature subset than the Compose CLI. Notably, `build` is not executed to build images during stack deploy; images must be built and pushed beforehand. `depends_on` does not enforce startup readiness ordering in Swarm. `deploy` fields also carry runtime-tool-dependent semantics; verify actual deployment behavior rather than inferring behavior from field names alone.

Swarm includes cluster-managed **Docker secrets** distributed to authorized services. That mechanism differs from local file-based secrets in Compose. For databases with volumes, you must provide storage accessible when tasks move between nodes; a named volume living on a single host does not automatically become shared storage across the Swarm.

## 5. When a Broader Orchestration Ecosystem Is Needed: Kubernetes

Kubernetes separates workloads and access endpoints into distinct resources. Example `web.yaml` deploying three Nginx Pods and an internal Service:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: web
          image: nginx:stable-alpine
          ports:
            - containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: 80
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: web
spec:
  type: ClusterIP
  selector:
    app: web
  ports:
    - port: 80
      targetPort: 80
```

On a machine with `kubectl` configured for the cluster:

```bash
kubectl apply -f web.yaml
kubectl get deployments,pods,services
kubectl rollout status deployment/web
kubectl port-forward service/web 8080:80
```

`port-forward` runs in the terminal to test `http://localhost:8080`; a `ClusterIP` Service only provides an access point **inside the cluster**. Serving external users requires an appropriate exposure mechanism such as LoadBalancer or Ingress/Gateway along with supporting infrastructure.

Kubernetes uses the Deployment controller to maintain desired Pod counts, the scheduler to pick nodes, and Services to route traffic to matching Pods. `readinessProbe` controls when a Pod enters the traffic-receiving endpoint set. `livenessProbe` restarts containers that stop functioning; `startupProbe` helps applications with slow startup. Probes do not replace application retry and error-handling logic.

For stacks with databases, Kubernetes typically uses **PersistentVolumeClaims (PVCs)** paired with a suitable StorageClass/CSI; workloads needing stable identities and persistent storage are commonly modeled with **StatefulSets**. ConfigMaps hold non-sensitive config; Secrets hold sensitive data, though Secret data in manifests/API is not end-to-end encrypted by default—proper access policies and encryption-at-rest configuration are required.

## 6. Differences That Easily Cause Errors When Switching Environments

| Concern | Local Compose | Cluster Swarm / Kubernetes | Practical Consequence |
|---|---|---|---|
| **Startup dependencies** | `depends_on` can wait for initial healthcheck | Should not rely on service startup order | Applications must reconnect when DB/cache is not yet ready or briefly drops. |
| **Failed Container/Pod** | Docker restart policy can restart it on that host | Orchestrator maintains replica count and may reschedule onto another eligible node | Size replica counts, health signals, and resources to match availability targets. |
| **Exposing ports** | `ports: "127.0.0.1:8080:8080"` publishes on host | Swarm uses publish/ingress; Kubernetes uses Service and dedicated exposure mechanisms | Do not assume a cluster service is Internet-accessible just because `containerPort` is set. |
| **Persistent data** | Named volume bound to Engine or driver | Scheduling can move workloads across nodes | Design storage, backups, and recovery around where workloads actually run. |
| **Secrets** | Host-mounted secret files; `.env` is not a secret vault | Swarm has a cluster secret store; Kubernetes has Secrets requiring protection config | Avoid committing passwords; enforce per-platform permissions and secret lifecycles. |
| **Image delivery** | Can run `docker compose up --build` from local source | Nodes must be able to pull built/pushed images | Pipelines must build and distribute images using clear tags/digests. |
| **Monitoring and troubleshooting** | `docker compose ps/logs/exec` | `docker service ps/logs` or `kubectl describe/logs/events` | Root-cause investigation workflows change with the managed objects. |

### Why Healthchecks and Replica Counts Do Not Equal Absolute Fault Tolerance

A `healthy` service can still fail at the business-logic layer or in external dependencies. Three replicas on the same host will all go down together if that host fails. Even when a scheduler spreads Pods/tasks across multiple nodes, you still have to account for resource capacity, rollout strategies, storage, database resilience, load balancing, and recovery procedures. In experiments, intentionally stop the database or kill a container to observe real recovery behavior instead of relying solely on config declarations.

## 7. Choosing a Tool Based on Practical Requirements

**Choose Docker Compose when:**

- You need identical dev or integration test environments across team members and CI.
- You have several related services such as an API, DB, cache, and message broker, and want to manage networks, volumes, environment variables, and healthchecks in one file.
- You are deploying on a single Docker Engine and accept managing backups, restarts, updates, and that host's availability limits yourself.

**Consider Docker Swarm when:**

- You already use Docker Engine and need to distribute replicas across a relatively compact cluster.
- You want a scheduler, overlay networking, rolling updates, and Docker secrets without adopting the full Kubernetes ecosystem.
- You already have plans for image distribution, shared/persistent storage, networking, and node failure monitoring.

**Consider Kubernetes when:**

- You need to orchestrate many workloads/service groups with rich deployment, resource, access, and integration policies.
- You require capabilities such as autoscaling (with supporting components installed and configured), diverse controllers, placement policies, and an operator/observability ecosystem.
- Your team has the operational capacity to run clusters or chooses a managed Kubernetes platform.

There is no rule that "going to production requires Kubernetes." The choice depends on target availability, host and service scale, operational capability, budget, and complexity cost.

## 8. Short Lab and Self-Check Questions

Using the Compose stack from section 3, try the following in order:

1. Run `docker compose config --quiet`, then `docker compose up -d`; check `docker compose ps` to see the status of `db` and `adminer`.
2. Open Adminer, create a table, and insert a row; run `docker compose down`, then `docker compose up -d`, and confirm the data still exists in `db_data`.
3. Inspect logs with `docker compose logs db`; stop or restart `db` to observe the impact on Adminer. Explain why `depends_on` does not replace runtime retries.
4. Answer: If you need three API replicas running across three machines, does adding `deploy.replicas: 3` to a Compose file and running `docker compose up` solve the problem? **No**: you need a cluster orchestration platform, distributed images, and appropriate networking and storage architecture.
5. Compare how `adminer` publishes its port in Compose with a `ClusterIP` Service in Kubernetes: why do these two configurations have different access scopes?

**Key takeaway:** Compose helps **describe and reproduce multi-container stacks**; Swarm helps **orchestrate services on a Docker cluster**; Kubernetes provides **cluster orchestration with rich APIs and controllers**. When migrating between them, redesign scheduling, networking, persistent storage, secrets, healthchecks, rollouts, and failure handling to fit the target platform.
