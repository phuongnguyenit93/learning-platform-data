# Image or Service Fails to Start, Wrong DNS, or Not Ready

In GitLab CI/CD, a job typically runs inside a container declared with **image**. A job may also need one or more auxiliary containers, such as PostgreSQL, Redis, or a mock API service. These auxiliary containers are declared with **services**. When a pipeline encounters image pull errors, a service exits immediately after startup, hostnames fail to resolve, or connections happen too early, you must determine which stage the failure belongs to.

Common messages include:

- **pull access denied**, **manifest unknown**, or **unauthorized**: the Runner cannot pull the image.
- **exec format error** or shell not found: the image is incompatible with the architecture or how the Runner starts the job.
- **Service ... probably didn't start properly**: the Runner could not confirm the service opened its expected port.
- **could not resolve host**, **Name or service not known**: the service hostname cannot be resolved on the job's network.
- **connection refused**, **connection timed out**, or authentication error: the service may not be ready yet, is not listening on the right port, or rejects the credentials.

## 1. Distinguishing the Job Image and Services

**image** is the primary execution environment. The Runner must pull and start this image before running **before_script** or **script**. Therefore, a registry login command placed in **before_script** cannot fix authentication errors when the Runner is pulling the job's own image.

**services** declare auxiliary containers running alongside the job. With the Docker executor, the job and services are connected over a network set up by the Runner. The job accesses a service using the service's hostname or alias and the port the application inside the service listens on. A service is a separate container; processes inside the service do not automatically become processes inside the job container.

| Component | Role | Primary checks |
| --- | --- | --- |
| **image** | Provides shell, tools, and environment to run scripts | Registry, tag, pull permissions, CPU architecture, shell, and entrypoint |
| **services** | Provides databases or auxiliary services | Startup logs, run command, environment variables, listening ports, and resources |
| Alias/DNS | Lets the job locate the right service container | Declared alias, DNS in the job network, and executor |
| Readiness | Confirms the application inside the service accepts requests | Application-layer health checks and bounded connection attempts |

Declare aliases explicitly so application configuration does not depend on how the Runner generates default hostnames:

~~~yaml
image: postgres:16

services:
  - name: postgres:16
    alias: db

variables:
  DB_HOST: db
  DB_PORT: "5432"
~~~

In this example, the job uses **db** as the hostname. Do not use **localhost** to reach PostgreSQL when running with the Docker executor: **localhost** points to the job container, whereas PostgreSQL runs in a separate service container. With other executors, check the network model configured by the Runner and use the hostname/alias supported in that environment.

## 2. Isolating Image Pull and Startup Errors

When the error occurs before **Running before_script** or **Running script**, inspect the job image first:

1. **Check name and tag.** Confirm the image, registry, namespace, and tag exist. A **manifest unknown** error usually indicates the tag or manifest does not exist in the registry.
2. **Check access permissions.** For private images, configure credentials with **DOCKER_AUTH_CONFIG** in CI/CD variables or appropriate Runner configuration. The JSON format must match the registry hostname. Use protected variables and mask secret values; do not commit tokens or passwords to **.gitlab-ci.yml**.
3. **Check where the image is pulled.** The image is pulled by the Runner before `script` starts. Thus, installing Docker CLI or running **docker login** in **before_script** does not grant credentials for the initial image pull. Configure permissions on the Runner side or use an image authentication mechanism supported by GitLab Runner.
4. **Check connectivity from Runner to registry.** Verify DNS, proxy, firewall, TLS certificates, and reachability to the registry from the Runner host. Pulling an image from a developer machine does not prove the Runner has the same network access.
5. **Check architecture and OS.** **exec format error** can occur when the image contains binaries only for a different CPU architecture. Choose an image supporting the Runner's platform or provide a multi-architecture manifest.
6. **Check shell and entrypoint.** The job image needs a shell the Runner can invoke. Minimal or distroless images may lack **sh**/**bash**; a custom entrypoint can also prevent the Runner from executing scripts. Use a build image with the shell and tools needed by the job.

For private service images, apply the same checks for pull permissions and registry reachability. Do not inspect only the job's **image** and assume services pulled successfully.

## 3. Checking Whether the Service Starts Properly

A service container may be created successfully yet the application process inside exits immediately, binds to the wrong address, or fails to open the expected port. Cross-check Runner logs with service configuration:

- Confirm the right image and tag; read pull, create, and start messages in the job trace.
- Check **entrypoint** and **command** if overridden. The service's main process must keep running in the foreground. An initialization command that exits immediately can stop the container.
- Check required environment variables. For example, database images may require a password, database name, or valid initialization configuration.
- Check application error logs: misconfiguration, directory permissions, corrupt initialization data, port already in use, or insufficient resources.
- Check CPU, RAM, disk space, and Runner limits. A service may be killed by the OS or start too slowly when the Runner is overloaded.
- Confirm the application listens on a network interface and port reachable by the job. A process binding only to loopback inside the service will not accept connections from the job container over the Docker network.

The Runner's notice that a service probably didn't start properly is a signal to investigate, not proof that the application definitely crashed. The Runner may fail to detect the port to check or may check only TCP connection establishment. An open TCP port also does not prove the application has finished initializing or accepts valid queries.

If the Runner does not detect the service port properly, check the ports exposed by the image and health check configuration in the documentation for your GitLab Runner version. Some Runner configurations support the **HEALTHCHECK_TCP_PORT** variable to specify which TCP port to wait on; add this variable only when your Runner version and executor support it. A TCP health check does not replace application-layer readiness checks.

## 4. Diagnosing DNS and Network Connectivity

When a script reports it cannot resolve a hostname, check DNS before changing ports or passwords:

1. Confirm the service has an **alias** and the job uses the exact spelling of that alias. For example, if the service declares **alias: db**, application configuration must use host **db**.
2. Run a name resolution command inside the job container. **getent hosts db** works on many Linux images; if the image includes **nslookup**, you can use **nslookup db**.
3. If the name resolves, test the TCP port with **nc -vz db 5432** when **netcat** is available. If that tool is absent, use the service's own client or add appropriate diagnostic tools to the image.
4. Check the executor and network configuration created by the Runner. Verify the job and service are genuinely on the same network and not blocked by custom network settings or network policies.
5. Check external DNS only as a separate branch when the application must call hostnames outside the pipeline. Registry DNS, internal service DNS, and external API DNS may travel over different network paths.

Signs that help distinguish errors:

| Symptom | Common interpretation | What to check |
| --- | --- | --- |
| **could not resolve host** | DNS returns no address for the hostname | Alias, executor DNS, and actual hostname |
| **connection refused** | Address reached, yet no process is listening on that port or connection rejected | Service process, bind address, port, and connection timing |
| **connection timed out** | No response within timeout | Network, firewall, resources, hung service, or wrong address |
| **authentication failed** | Application reached, yet credentials are invalid | User, password, database, and how variables are passed |
| **no route to host** | No valid network route or blocked at network layer | Runner network, routes, and firewall policies |

Do not use **ping** as the sole test. ICMP may be blocked even when application TCP connections work. A successful **getent hosts** also proves only that DNS returns an address; it does not prove the service port is open.

## 5. Waiting for Service Readiness at the Application Layer

A running service container does not mean the application inside is ready. A database may need time to recover data, run migrations, or initialize databases; Redis may be loading data; an API may need to complete startup initialization.

Use application-specific checks with bounded wait times:

- PostgreSQL: **pg_isready** checks connection acceptance; then run a small query to verify credentials and database.
- Redis: use **redis-cli -h db ping** when the service has alias **db**, then confirm the expected response.
- HTTP service: call a health/readiness endpoint with **curl** and check both status code and required body.
- Custom TCP service: test port connectivity, then send a valid request per the application protocol.

Example job checking PostgreSQL. The static password below is solely for an illustrative pipeline using an ephemeral database; production projects should source values from appropriate CI/CD variables:

~~~yaml
test:database:
  image: postgres:16
  services:
    - name: postgres:16
      alias: db
  variables:
    POSTGRES_DB: app_test
    POSTGRES_USER: app
    POSTGRES_PASSWORD: "test-password"
    PGPASSWORD: "test-password"
    DB_HOST: db
    DB_PORT: "5432"
  script:
    - |
      attempt=1
      max_attempts=30
      until pg_isready -h "$DB_HOST" -p "$DB_PORT" -U "$POSTGRES_USER" -d "$POSTGRES_DB"; do
        if [ "$attempt" -ge "$max_attempts" ]; then
          echo "PostgreSQL not ready after $max_attempts attempts" >&2
          exit 1
        fi
        attempt=$((attempt + 1))
        sleep 2
      done
    - psql -h "$DB_HOST" -p "$DB_PORT" -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v ON_ERROR_STOP=1 -c "SELECT 1"
~~~

The **postgres:16** job image includes **pg_isready** and **psql**. The loop gives the service up to about one minute to become ready; if time runs out, the job exits with a clear error rather than hanging indefinitely. The final query verifies the actual connection path and authentication. If using a different job image, ensure the corresponding client is present in the image.

Choose wait durations based on the service's startup characteristics and job timeout limits. Do not write infinite loops or simply raise timeouts to mask configuration bugs. If a service routinely needs nearly the full wait duration, inspect logs, Runner load, and initialization time to find the cause.

## 6. Quick Troubleshooting Table by Error Message

| Message or symptom | Likely cause | How to handle |
| --- | --- | --- |
| **pull access denied** or **unauthorized** | Private registry, wrong permissions, or wrong hostname in auth config | Check **DOCKER_AUTH_CONFIG**, Runner permissions, and image path |
| **manifest unknown** | Wrong image name or non-existent tag | Verify tag in registry and update configuration |
| **exec format error** | Image incompatible with architecture or internal binary built for wrong platform | Use image for the right platform or a multi-arch manifest |
| **sh** or **bash** not found | Job image lacks the shell required by the Runner | Choose an image with a shell or an appropriate build image |
| **Service ... probably didn't start properly** | Service exited, opened wrong port, started slowly, or Runner failed to detect port | Check service logs, command, environment variables, ports, and health check |
| **could not resolve host db** | Wrong alias or executor DNS/network issue | Declare alias explicitly and test DNS inside the job |
| **connection refused** | Application not listening yet, wrong port, or bound only to loopback | Check process, bind address, port, and readiness |
| **connection timed out** | Network blocked, service overloaded, or unresponsive | Check network, firewall, resources, and logs |
| **authentication failed** | Wrong user/password or variables not passed properly | Check CI/CD variables and service initialization config |

## 7. Enabling Controlled Diagnostic Logging

When default logs are insufficient, you can enable **CI_DEBUG_SERVICES** to stream service logs into the job trace if your GitLab Runner version supports it. Enable this only for a controlled diagnostic run, restrict who can view logs, and turn it off immediately after investigating.

Service logs may contain environment variables, connection strings, test data, or sensitive information written to stdout/stderr by the application. GitLab's variable masking does not guarantee every representation or every log line is masked. Do not enable debug services on public pipelines or jobs handling sensitive data without assessing exposure risk.

When collecting logs, record:

- Job ID, Runner/executor, and failure timestamp.
- Image plus tag or digest for the job and each service.
- Aliases, ports, startup commands, and non-sensitive configuration variables.
- The service's first error line and when the service began listening.
- DNS, TCP, and readiness test results from inside the job.

Do not include tokens, passwords, or secret contents in bug reports. If logs must be shared, strip sensitive data beforehand.

## 8. Remediation and Prevention Workflow

When troubleshooting a failing pipeline, follow this sequence to narrow down the cause:

1. Determine whether the error occurred during image pulling, container startup, DNS resolution, TCP connection opening, or application check.
2. Verify image and registry access permissions from the exact Runner executing the job.
3. Check service logs, main process, environment variables, listening ports, and resources.
4. Confirm the alias used by the job matches the **services** configuration; test DNS and TCP from inside the job.
5. Add a service-specific readiness check with bounded retry count and wait time.
6. Rerun the pipeline on the same Runner type to confirm the root cause is resolved.

To reduce recurring failures, pin images to stable version tags or verified digests; declare aliases explicitly; store credentials in CI/CD variables or Runner configuration; use job images with the required shell and tools; and maintain readiness checks close to how the real application uses the service. When changing Runner, executor, image, or service version, re-verify the network model and startup timing.

A single successful port check proves only that a TCP connection can be established. A single successful DNS lookup proves only that the hostname resolves. Only an application-layer check—such as querying the database or calling a readiness endpoint—confirms the service is ready for the next pipeline step.
