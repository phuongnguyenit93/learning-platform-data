# Aliases, DNS, and How Jobs Connect to Services

In the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module, learners practice designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Many jobs require an auxiliary service for testing or building, such as PostgreSQL, Redis, MongoDB, or an HTTP mock server. GitLab CI/CD lets you declare service containers alongside the container running the job. For the application in the job to reach the right service, you need to understand hostnames, aliases, DNS, ports, and how the executor's networking behaves.

This lesson explains how GitLab Runner connects jobs with services, how to define stable aliases, and how to test connectivity when DNS or a service is not ready yet. After this lesson, learners will be able to:

- Distinguish a job's runtime image from a service's image.
- Explain the alias and DNS name a job uses to locate a service.
- Connect an application to a service using the appropriate hostname and port.
- Distinguish connection patterns between the Docker executor and the Kubernetes executor.
- Check DNS, network ports, and service readiness status.
- Avoid common mistakes such as misusing `localhost` or hardcoding container IPs.

## 1. Job images and service images serve different roles

In a job, `image` specifies the primary execution environment where GitLab Runner executes `before_script` and `script`. `services` declares auxiliary containers started so the job can call them, such as databases, caches, or mock services.

Example:

```yaml
integration_test:
  image: node:22-alpine
  services:
    - name: postgres:16
      alias: db
    - name: redis:7-alpine
      alias: cache
  script:
    - npm ci
    - npm run test:integration
```

In this example:

- `node:22-alpine` is the job image; Node.js and npm are used to run the test commands.
- `postgres:16` is the service container providing PostgreSQL.
- `redis:7-alpine` is the service container providing Redis.
- `db` and `cache` are the hostnames the application inside the job can use to connect to the corresponding services when using the Docker executor.

A service is not a separate job in the pipeline. It is launched alongside the job and exists for as long as the job needs it. When the job ends, the runner cleans up the service environment according to the job lifecycle. Thus, a service declared in one job does not automatically persist for another pipeline or the next job to use.

## 2. An alias is the hostname used to locate a service

With the Docker executor, GitLab Runner attaches the job container and service containers to a network where they can communicate. Docker provides name resolution on the container network: the hostname assigned to a service resolves to that container's current IP address.

The `alias` field in a service declaration sets the hostname the job uses to access the service. For example:

```yaml
services:
  - name: postgres:16
    alias: db
```

The application connects to `db:5432`, where `db` is the alias and `5432` is the PostgreSQL port. There is no need to know the container's internal IP. IPs can change between runs, whereas the alias configured in YAML stays constant.

Declare explicit, short, and readable aliases such as `db`, `cache`, `queue`, or `mock-api`. Use lowercase letters, digits, and hyphens to form hostnames that work cleanly with DNS libraries and applications. Avoid relying on default names derived from the image name, because registry names, groups, repositories, or tags can produce long, hard-to-predict hostnames.

If you do not declare an alias, GitLab Runner generates a default alias based on the image name. How the default alias is generated depends on the image name format and can be inconvenient when the image sits in a registry with a multi-level path. When a hostname is part of your application configuration, set an explicit `alias` to keep configuration readable and stable.

## 3. DNS and networking between a job and services

In the Docker executor, the job container and service containers communicate over a container network prepared by the runner. The network's internal DNS resolves each alias to its corresponding service. Applications use the service hostname and port just as they would when connecting to a regular network host.

```mermaid
flowchart LR
    subgraph JobNetwork[Job Network]
        J[Job container\nNode.js / test runner]
        D[Service container\nPostgreSQL]
        R[Service container\nRedis]
        DNS[Internal DNS\ndb / cache]
    end
    J -->|db:5432| DNS
    DNS --> D
    J -->|cache:6379| DNS
    DNS --> R
```

Inside a job, application configuration can use:

| Service | Alias | Common default port | Example client configuration |
| --- | --- | ---: | --- |
| PostgreSQL | `db` | `5432` | `DB_HOST=db`, `DB_PORT=5432` |
| Redis | `cache` | `6379` | `REDIS_HOST=cache`, `REDIS_PORT=6379` |
| MongoDB | `mongo` | `27017` | `MONGO_URL=mongodb://mongo:27017/app_test` |
| HTTP mock server | `mock-api` | `8080` (if configured by the image) | `API_BASE_URL=http://mock-api:8080` |

The ports in the table are common service ports, not a guarantee that every image listens on those ports. Check the image documentation and application configuration. The job container accesses the service's internal port directly over the shared network; there is normally no need to publish ports to the host like `docker run -p` on a personal machine.

Do not use hardcoded container IPs because IPs can change between runs. Do not use `localhost` to call a service in the Docker executor: `localhost` inside the job container points to the job container itself, not the service container. Use the alias, such as `db:5432`.

## 4. Declaring services in `.gitlab-ci.yml`

A service can be declared as a simple image name or as a map to specify properties such as `name` and `alias`. A fuller example:

```yaml
api_test:
  image: node:22-alpine
  services:
    - name: postgres:16
      alias: db
    - name: redis:7-alpine
      alias: cache
  variables:
    POSTGRES_DB: app_test
    POSTGRES_USER: ci_user
    POSTGRES_PASSWORD: ci-only-example
    DB_HOST: db
    DB_PORT: "5432"
    REDIS_HOST: cache
    REDIS_PORT: "6379"
  script:
    - npm ci
    - npm run test:integration
```

`POSTGRES_DB`, `POSTGRES_USER`, and `POSTGRES_PASSWORD` are configuration variables used by the official PostgreSQL image to initialize the database. `DB_HOST` and `REDIS_HOST` are example variables used by the application; actual variable names depend on your framework or client library.

In this learning example, `ci-only-example` is a dummy password. In real environments, store passwords and tokens in CI/CD variables or a secret manager, and restrict scope and access permissions appropriately. Do not commit real credentials to `.gitlab-ci.yml`.

You can declare `services` globally so multiple jobs share them, or at the job level so only jobs that need them start services. Prefer job-level declarations when different jobs need different sets of services; this avoids starting unnecessary services and makes job dependencies explicit.

## 5. Connecting to PostgreSQL using the `db` alias

The following example uses the PostgreSQL image for both the service and the job so that `pg_isready` and `psql` are available in the container running the script:

```yaml
postgres_test:
  image:
    name: postgres:16
    entrypoint: [""]
  services:
    - name: postgres:16
      alias: db
  variables:
    POSTGRES_DB: app_test
    POSTGRES_USER: ci_user
    POSTGRES_PASSWORD: ci-only-example
  script:
    - |
      ready=0
      for attempt in $(seq 1 30); do
        if pg_isready -h db -p 5432 -U "$POSTGRES_USER" -d "$POSTGRES_DB"; then
          ready=1
          break
        fi
        sleep 2
      done
      test "$ready" -eq 1
    - export PGPASSWORD="$POSTGRES_PASSWORD"
    - psql -h db -p 5432 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c 'SELECT 1;'
```

Execution steps:

1. The Runner starts the job container and the PostgreSQL service.
2. The `db` alias is used as the hostname for the job to find the service on the Docker network.
3. The script polls `pg_isready` up to 30 times, waiting 2 seconds between attempts.
4. Once PostgreSQL is ready, `psql` connects to host `db`, port `5432`, and runs a verification query.

The readiness loop avoids errors caused by the database process needing startup time. The Runner may wait for certain ports exposed by the image before running the script, but an open TCP port does not guarantee the database has finished initializing or is ready to handle queries. Checking with a dedicated tool like `pg_isready` is more reliable.

In real applications, the connection string typically looks like `postgresql://ci_user:<password>@db:5432/app_test`. Retrieve the password from a protected variable at runtime and avoid printing connection strings containing passwords to logs.

## 6. Connecting to multiple services in the same job

An integration job may require a database, cache, and message broker. Each service should have a distinct alias:

```yaml
integration_test:
  image: node:22-alpine
  services:
    - name: postgres:16
      alias: db
    - name: redis:7-alpine
      alias: cache
    - name: rabbitmq:3-management
      alias: broker
  variables:
    DB_HOST: db
    DB_PORT: "5432"
    REDIS_HOST: cache
    REDIS_PORT: "6379"
    AMQP_HOST: broker
    AMQP_PORT: "5672"
  script:
    - npm ci
    - npm run test:integration
```

The application uses `db`, `cache`, and `broker` as hostnames. Each client must use the service's exact port, protocol, and authentication credentials. For message brokers or databases with longer bootstrap sequences, check readiness separately for each service before running tests.

Do not assign the same alias to multiple services on the same job network. If hostnames collide, name resolution can behave unpredictably and clients may connect to the wrong service.

## 7. Differences between Docker executor and Kubernetes executor

Not all executors implement services in the same way.

| Aspect | Docker executor | Kubernetes executor |
| --- | --- | --- |
| Job environment | Job runs in a container on a Docker network created by the runner. | Job runs in a container inside a Pod created by the runner. |
| Service | Each service is usually a separate container attached to the job's network. | Services run as sidecar containers inside the same Pod as the job. |
| Typical connection | Alias/DNS name and port, e.g., `db:5432`. | Containers in the same Pod share a network namespace; usually connect via `localhost:<port>`. |
| Lifecycle | Service containers are tied to the job and cleaned up by the runner afterward. | Service containers are tied to the Pod and terminate with the Pod lifecycle. |
| DNS across jobs | Aliases are valid only within that job's network. | Different Pods require Kubernetes networking/DNS mechanisms to communicate. |

The Shell executor does not create service containers from `services` declarations. If a job needs a dedicated database or cache, use an executor that supports service containers or connect to a separately managed external service.

With the Kubernetes executor, the job container and service containers in the same Pod share a network namespace, so you can call a service via `localhost` if the service listens on that port. Docker aliases should not be assumed to work as Kubernetes service DNS names by default. If you need a stable hostname accessible across multiple Pods or jobs, create a Kubernetes Service resource in the cluster and use that Service's DNS name.

Because implementations differ, identify the actual executor before choosing hostnames. A `DB_HOST=db` setting that works on the Docker executor may not work as expected on the Kubernetes executor if there is no `db` DNS record in the cluster.

## 8. Services exist only within the job scope

Services declared in `services` are created to serve the currently running job. Their aliases and DNS records are bound to that network environment. Other jobs in the same pipeline do not automatically see this service, even if they declare the same alias.

For example, if job `unit_test` declares PostgreSQL with alias `db`, job `integration_test` must declare its own PostgreSQL service or connect to an external database with an independent lifecycle. You cannot rely on `unit_test`'s service container remaining alive after that job finishes.

If multiple jobs need to share a long-lived environment, deploy that service outside the job lifecycle—such as a shared test environment database, a Kubernetes namespace, or a separately managed test service. In that case, manage data, isolation, permissions, and cleanup independently of individual jobs.

## 9. DNS and connectivity: how to troubleshoot failures

When a job cannot connect to a service, split your investigation into three questions: does the hostname resolve, is the port reachable, and is the application ready to handle requests?

| Check layer | Question | Example tools |
| --- | --- | --- |
| DNS | Does the alias resolve to an IP address? | `getent hosts db`, `nslookup db` if the image has those tools. |
| TCP | Can a connection be opened to the service port? | `nc -vz db 5432` if netcat is available; dedicated client tools can also verify. |
| Application | Is the database or service ready? | `pg_isready -h db -p 5432`, `redis-cli -h cache ping`, or a health endpoint. |

Not every image comes with `getent`, `nslookup`, or `nc` pre-installed. If you need them in a job, pick an image that includes them or install them appropriately. For databases, prefer the service's own health/readiness tool.

Common errors:

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `could not translate host name` | Wrong alias, service not declared, or job running on an executor that does not support DNS aliases as expected. | Check `services`, `alias`, and the executor type. |
| `connection refused` | Hostname resolved, but the service is not listening yet or wrong port is used. | Wait for readiness, check the port, and inspect service logs. |
| Connection timeout | Service not ready, firewall/network policy, or service not bound to the right interface. | Check startup time, networking, and the service's bind address. |
| Connected to wrong service | Duplicate alias or application still using an old hostname. | Use unique aliases; inspect connection strings and environment variables. |
| Works locally but fails in CI | Local setup uses published ports/`localhost`; CI uses a separate container network. | Use the service alias in the Docker executor and the internal port. |
| Second job cannot find first job's service | Services live only for the duration of the first job. | Declare services in each job or use an external service with its own lifecycle. |

If you need to inspect service container logs, check job logs and GitLab Runner logs according to your executor configuration. Service debug options can interleave service and job logs; those logs risk containing sensitive data. Enable them only in controlled environments, avoid running with real secrets, and disable them after investigating.

## 10. Configuring applications with aliases instead of IPs

Applications should accept hostnames and ports through environment variables so they can run across environments without modifying source code:

```yaml
variables:
  DB_HOST: db
  DB_PORT: "5432"
  REDIS_HOST: cache
  REDIS_PORT: "6379"
```

The application reads these variables at startup and initializes its connection pool. In local development, `DB_HOST` can be `localhost`; in a Docker executor job, it is `db`; in Kubernetes, it can be `localhost` for a sidecar in the same Pod or the DNS name of a Kubernetes Service. Source code never needs hardcoded container IPs.

If using a connection URL, split it into variables or assemble the URL at runtime. Avoid placing passwords directly in YAML and avoid echoing variables containing credentials. For services requiring authentication, configure a job-specific account and limit permissions on the test database.

## 11. Guidelines for designing operable service aliases

- Set explicit aliases for services in the Docker executor; pick short, unique, and readable names.
- Use service hostnames and internal ports rather than container IPs or host-published ports.
- Do not use `localhost` for separate service containers in the Docker executor.
- Identify your executor before picking connection settings; the Kubernetes executor typically uses `localhost` for containers in the same Pod.
- Check DNS, TCP, and readiness layer by layer to isolate failures.
- Do not assume a service is ready just because its container is created or its port is open.
- Declare services in every job that needs them; do not depend on another job's services.
- Use environment variables to configure hostnames, ports, and credentials; keep secrets outside the repository.
- Use trusted images, pin appropriate versions, and avoid enabling service debugging when real secrets are present.

By understanding aliases, DNS, and executor networking, developers can configure jobs to connect properly to databases, caches, or supporting APIs. Explicit hostnames paired with readiness checks reduce reliance on dynamic IPs, prevent connection errors, and make integration testing more reliable.
