# Distinguishing Short Syntax from Long Syntax for the Same Property in Docker Compose

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chapter:** Compose YAML Structure  
> **Topic:** Distinguishing short syntax from long syntax for the same property

## Learning Objectives

After this lesson, you will be able to:

1. Identify **short syntax** and **long syntax** in a `compose.yaml` file.
2. Accurately interpret typical cases: `ports`, `volumes`, `depends_on`, `networks`, `environment`, `build`, `secrets`, and `env_file`.
3. Convert a property from short form to long form **while preserving the intended behavior**, and recognize which extra fields alter behavior.
4. Use `docker compose config` to inspect the configuration parsed by Compose, rather than relying only on surface YAML appearance.
5. Avoid subtle bugs involving bind addresses, write permissions, readiness, relative paths, environment variables, and secrets when deploying development/integration-testing stacks.

## 1. Why Does the Same Property Have Multiple Ways to Be Written?

Docker Compose uses YAML to declare services, networks, volumes, environment variables, healthchecks, and other resources. Several properties support both a **short, concise** representation and a **long, structured** representation. This keeps files readable when needs are simple while allowing extra detail when required.

For example, both representations below publish **host port 8080** to **container port 80**, bound to host address `127.0.0.1`:

**Short syntax:**

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8080:80"
~~~

**Long syntax:**

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - target: 80
        published: "8080"
        host_ip: 127.0.0.1
        protocol: tcp
~~~

In this example, TCP is the default protocol, so specifying `protocol: tcp` simply makes the intent explicit. Long syntax uses individual keys, making it convenient when you want to describe additional supported attributes.

**Core point:** “short” and “long” describe **YAML data representations**, not two different Docker execution modes. When both representations express the same options, Compose produces the same runtime configuration. However, if the long form adds conditions, permissions, or non-default options, **behavior will differ**.

### Distinguishing Forms in YAML

- **String:** `"127.0.0.1:8080:80"` is a scalar value; Compose parses its internal components itself.
- **List:** `- backend` is a list item, typically used when a property only needs a name.
- **Mapping:** `backend: {}` or `target: 80` consists of key–value pairs, allowing multiple subfields to be expressed.
- **Nested mapping:** `depends_on: db: condition: service_healthy` is merely shorthand in prose; in actual YAML, each level must be indented.

Regardless of which form you choose, YAML must still be indented accurately with spaces; never use tabs for indentation.

## 2. Comparison Table of Common Properties

| Property | Common short form | Corresponding long form | When to use long form |
| --- | --- | --- | --- |
| `ports` | String `HOST:CONTAINER` | Mapping `target`, `published`, `host_ip`, `protocol` | Want to explicitly specify bind IP, protocol, and ports |
| `volumes` | String `SOURCE:TARGET[:MODE]` | Mapping `type`, `source`, `target`, `read_only`, and mount-type options | Want to precisely express bind/volume, permissions, and mount options |
| `depends_on` | List of service names | Mapping service name → `condition` and supported attributes | Want to wait for `service_healthy` or task completion |
| `networks` | List of network names | Mapping network name → options | Want aliases or custom connection settings |
| `environment` | List of `KEY=VALUE` | Mapping `KEY: VALUE` | Want easier readability and per-variable management |
| `build` | String context path | Mapping `context`, `dockerfile`, `args`, ... | Want a custom Dockerfile or build arguments |
| `secrets` | List of secret names | List of mappings `source`, `target`, ... | Want to control the secret filename/path inside the container |
| `env_file` | List of file paths | List of mappings `path` and Compose-supported options | Want optional file handling or specific format behavior |

**Not every Compose property has both representations.** For example, `healthcheck` is primarily a mapping containing `test`, `interval`, `timeout`, and probe fields; there is no equivalent single-string short syntax for an entire healthcheck. Nor should any “one-line” YAML flow syntax be confused with short syntax supported by the Compose Specification.

## 3. `ports`: From Port String to Explicit Mapping

### 3.1. Two Equivalent Representations

**Short:**

~~~yaml
services:
  api:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8080:80/tcp"
~~~

**Long:**

~~~yaml
services:
  api:
    image: nginx:alpine
    ports:
      - target: 80
        published: "8080"
        host_ip: 127.0.0.1
        protocol: tcp
~~~

Reading the keys:

- `target` is the port **inside the container** where the application listens.
- `published` is the port exposed on the host machine. Using a string makes ports explicit and avoids unnecessary YAML type-casting rules.
- `host_ip` is the host address Docker binds the port to; `127.0.0.1` restricts it to the loopback interface in common configurations.
- `protocol` is `tcp` or `udp`; if omitted, it defaults to TCP.

### 3.2. Easy-to-Confuse Mistakes

~~~yaml
ports:
  - "8080:80"
~~~

This representation publishes the port without specifying a host IP, so Docker typically binds across host interfaces per Engine configuration. It is **not equivalent** to `"127.0.0.1:8080:80"` when the goal is restricting access to the local machine.

Do not swap `target` and `published`: in `"8080:80"`, **8080 is the host port** and **80 is the container port**. Services communicating over a Docker network normally use **service name + container port**, not the host-published port.

If you need to publish a UDP port, declare the corresponding protocol, e.g., `"127.0.0.1:5353:53/udp"` or `protocol: udp`. Do not switch syntax and accidentally drop the protocol.

## 4. `volumes`: From Mount String to Explicit Type and Permissions

### 4.1. Named Volume: Two Equivalent Ways

**Short:**

~~~yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - "db_data:/var/lib/postgresql/data"

volumes:
  db_data: {}
~~~

**Long:**

~~~yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - type: volume
        source: db_data
        target: /var/lib/postgresql/data

volumes:
  db_data: {}
~~~

Both mount the **named volume** `db_data` at PostgreSQL's data path. Docker manages the physical location of the named volume; data normally persists when the container is deleted and recreated.

### 4.2. Read-Only Bind Mount

**Short:**

~~~yaml
services:
  api:
    image: alpine:3
    command: ["sleep", "infinity"]
    volumes:
      - "./config:/app/config:ro"
~~~

**Long:**

~~~yaml
services:
  api:
    image: alpine:3
    command: ["sleep", "infinity"]
    volumes:
      - type: bind
        source: ./config
        target: /app/config
        read_only: true
~~~

Here:

- `type: bind` states the data comes from a host path.
- `source: ./config` is the source path relative to the Compose project directory.
- `target: /app/config` is the path inside the container.
- `read_only: true` corresponds to the `:ro` suffix.

By default a mount is writable unless `:ro` or `read_only: true` is set; actual host filesystem permissions may still impose additional limits.

### 4.3. When Long Syntax Expresses More

Long syntax supports mount-type-specific options, such as:

~~~yaml
services:
  api:
    image: alpine:3
    command: ["sleep", "infinity"]
    volumes:
      - type: bind
        source: ./config
        target: /app/config
        read_only: true
        bind:
          create_host_path: false
~~~

`bind.create_host_path: false` instructs Docker not to silently create the source directory if the host path does not exist. This option is useful in integration testing because missing configuration should be caught early rather than silently handing the app an empty directory. To run this example, create `./config` beforehand.

**Note:** Short-syntax bind mounts may auto-create missing source paths for backwards compatibility; therefore these two representations **are no longer strictly equivalent** once `create_host_path: false` is added.

### 4.4. Named Volumes, Bind Mounts, and Persistent Data

| Category | Example `source` | Suitable for |
| --- | --- | --- |
| Named volume | `db_data` | Database data that must survive container recreation |
| Bind mount | `./config` | Source code or configuration edited directly on the host |
| Read-only bind | `./config` + `read_only: true` | Supplying config to an app while preventing container writes |

Do not run `docker compose down -v` for databases whose data must be preserved: `-v` can delete named volumes. Long syntax alone does not guarantee data safety; backups, migrations, and volume lifecycle management remain separate concerns.

## 5. `depends_on`: The Key Difference Is Readiness Conditions

### 5.1. Short Form and Equivalent Mapping

**Short:**

~~~yaml
services:
  api:
    image: nginx:alpine
    depends_on:
      - db
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_PASSWORD: local-demo-only
~~~

**Long form with the same startup-order meaning:**

~~~yaml
services:
  api:
    image: nginx:alpine
    depends_on:
      db:
        condition: service_started
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_PASSWORD: local-demo-only
~~~

Both representations instruct Compose to handle dependency `db` before `api` when starting the stack. However, **a started container does not mean the database is ready to accept connections**. This limitation applies to both examples above.

The inline password here is solely to keep the syntax illustration brief; in hands-on stacks, use `secrets`.

### 5.2. Long Form Adding Readiness

When the API must wait for PostgreSQL to be ready at startup, use `condition: service_healthy` paired with a real healthcheck on `db`:

~~~yaml
services:
  api:
    image: nginx:alpine
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD: local-demo-only
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $$POSTGRES_USER -d $$POSTGRES_DB"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s
~~~

`$$` is used by Compose to preserve `$` for the shell inside the container, preventing interpolation of `POSTGRES_USER`/`POSTGRES_DB` from the host environment.

Here, long syntax **adds new behavior**: Compose waits for `db`'s healthcheck to report healthy before creating the dependent service. It is not equivalent to the short syntax that only waits for the service to start.

**Limitations to understand:** `depends_on` does not monitor or guarantee connectivity forever after the application starts. A database can drop connections at any time; applications still need timeouts, controlled retries, and error handling. A `pg_isready` healthcheck confirms PostgreSQL accepts connections, not full authentication or business-logic correctness.

### 5.3. When to Use `service_completed_successfully`?

For one-off tasks—such as a migration job that must finish before the API starts—long syntax can use `condition: service_completed_successfully`:

~~~yaml
services:
  api:
    image: nginx:alpine
    depends_on:
      migrate:
        condition: service_completed_successfully

  migrate:
    image: alpine:3
    command: ["sh", "-c", "echo 'migration demo completed'"]
~~~

This only illustrates the relationship between a **successfully completed job** and a dependent service. The `echo` command does not run real migrations; real applications must supply an actual migration program and proper exit codes. Short syntax `depends_on: [migrate]` cannot express waiting for job completion.

## 6. `networks`: List of Network Names vs. Network Configuration Mapping

### 6.1. Two Equivalent Ways

**Short:**

~~~yaml
services:
  api:
    image: nginx:alpine
    networks:
      - backend

networks:
  backend: {}
~~~

**Long:**

~~~yaml
services:
  api:
    image: nginx:alpine
    networks:
      backend: {}

networks:
  backend: {}
~~~

In both, service `api` attaches to the `backend` network. Compose creates the network at the project level if it does not yet exist and is not declared external.

### 6.2. Long Form Can Add Aliases

~~~yaml
services:
  api:
    image: nginx:alpine
    networks:
      backend:
        aliases:
          - internal-api

networks:
  backend: {}
~~~

Aliases allow other services on the `backend` network to resolve `internal-api` to service `api`. Adding an alias alters name reachability, so this configuration **differs** from the short example above.

The service name itself already acts as the standard DNS name between containers on the same network. Use aliases purposefully for dependent components' requirements rather than creating them unnecessarily.

### Watch Out for `networks` at Two Levels

- `services.api.networks` describes **which networks the service connects to**.
- Top-level `networks` declares the Compose project's **network resources**.

These are two different configuration locations, not short and long syntax for the same field. Indentation errors putting `backend` at the wrong level often yield valid YAML yet an invalid Compose configuration.

## 7. `environment`: `KEY=VALUE` List vs. Key–Value Mapping

### 7.1. Two Equivalent Ways

**Short:**

~~~yaml
services:
  api:
    image: alpine:3
    command: ["sh", "-c", "env | sort"]
    environment:
      - DB_HOST=db
      - DB_PORT=5432
      - APP_DEBUG=false
~~~

**Long:**

~~~yaml
services:
  api:
    image: alpine:3
    command: ["sh", "-c", "env | sort"]
    environment:
      DB_HOST: db
      DB_PORT: "5432"
      APP_DEBUG: "false"
~~~

In both, the application receives three environment variables as strings inside the container. Mappings are easier to read as variable counts grow; `KEY=VALUE` lists are convenient when converting from shell commands.

**YAML trap:** Values such as `false`, `true`, and `123` may be parsed as non-string data types if left unquoted. To preserve environment variable semantics, write `APP_DEBUG: "false"` and `DB_PORT: "5432"` in mapping form.

### 7.2. Variable Interpolation: Usable in Both Forms

~~~yaml
services:
  api:
    image: alpine:3
    command: ["env"]
    environment:
      DB_HOST: db
      DB_PORT: "${DB_PORT:-5432}"
~~~

`${DB_PORT:-5432}` is a **Compose interpolation** expression. Compose reads the value from the shell or appropriate `.env` source; if unset or empty, it defaults to `5432`. After interpolation, `environment` passes the value into the container.

Distinguish three commonly confused items:

| Element | When applied | Role |
| --- | --- | --- |
| `.env` next to project | When Compose parses configuration | Supplies values for YAML interpolation |
| `environment` inside service | When creating the container | Supplies environment variables to the container process |
| `env_file` inside service | When creating the container | Loads variables in bulk from a file into the container environment |

Variables appearing in `.env` **do not automatically appear in every container**. If you only need to pass values to one service, use `environment` or `env_file`. Avoid placing sensitive passwords/tokens in YAML files or shared configurations.

## 8. `build`: A Path String vs. a Build Structure

### 8.1. Two Equivalent Ways in Simple Cases

**Short:**

~~~yaml
services:
  api:
    build: .
~~~

**Long:**

~~~yaml
services:
  api:
    build:
      context: .
~~~

Both use the current directory as the **build context**, looking for the default Dockerfile according to build rules. The build context determines which files can be sent to the Docker build; use `.dockerignore` to exclude unnecessary files and secrets.

### 8.2. Long Form Adds Options

~~~yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile.dev
      args:
        APP_MODE: development
~~~

In this example:

- `context: ./api` specifies the build context directory.
- `dockerfile: Dockerfile.dev` selects a non-default Dockerfile, resolved relative to the build context.
- `args` passes build-time values to matching `ARG` instructions in the Dockerfile; it does not automatically pass runtime variables to the container.

Because both context and Dockerfile changed, you **cannot say** the new configuration is completely equivalent to `build: .`. What matters is knowing what each added field changes. Never pass secrets via `build.args` in real projects because values can appear in build metadata/history; use proper build secrets instead.

## 9. `secrets` and `env_file`: Two Examples Easily Confused with Environment Variables

### 9.1. Secrets Granted to a Service

Suppose the root level already defines:

~~~yaml
secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

**Short form inside service:**

~~~yaml
services:
  db:
    image: postgres:17-alpine
    secrets:
      - db_password
~~~

**Corresponding long form:**

~~~yaml
services:
  db:
    image: postgres:17-alpine
    secrets:
      - source: db_password
        target: db_password
~~~

For Linux containers, both forms provide the secret under the name `db_password`, readable by default at `/run/secrets/db_password`. `source` is the declared secret name; `target` specifies the secret filename or path inside the container per Compose rules.

Long syntax can specify a different `target` to change the filename/location the application reads. When changing `target`, update variables like `POSTGRES_PASSWORD_FILE` to match:

~~~yaml
services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_PASSWORD_FILE: /run/secrets/postgres_pass
    secrets:
      - source: db_password
        target: postgres_pass

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Here the password still comes from `./secrets/db_password.txt`, but is mounted inside the container as `postgres_pass`. Using long syntax does not encrypt the file on the host; file protection policies and secret provisioning systems remain important.

### 9.2. `env_file`: Short Path vs. `path` Structure

Suppose `./api.env` contains non-sensitive variables:

~~~dotenv
DB_HOST=db
DB_PORT=5432
~~~

**Short:**

~~~yaml
services:
  api:
    image: alpine:3
    env_file:
      - ./api.env
~~~

**Long:**

~~~yaml
services:
  api:
    image: alpine:3
    env_file:
      - path: ./api.env
~~~

Both load variables from the same file into the container environment. In Compose versions supporting the full `env_file` structure, extra fields can control whether the file is required to exist or how its contents are parsed; when using advanced fields, verify plugin support in your runtime environment.

**Remember:** a service's `env_file` supplies variables **to the container**. Compose's default `.env` file is typically used for **interpolation inside the YAML file**. They may point to the same path by author choice, yet they are two distinct mechanisms.

### 9.3. `configs` Follows a Similar Pattern

When supplying non-sensitive configuration files via Compose `configs`, you can grant them by name:

~~~yaml
services:
  api:
    image: alpine:3
    command: ["sleep", "infinity"]
    configs:
      - app_settings

configs:
  app_settings:
    file: ./settings.yaml
~~~

Or specify `source`/`target` explicitly:

~~~yaml
services:
  api:
    image: alpine:3
    command: ["sleep", "infinity"]
    configs:
      - source: app_settings
        target: /etc/app/settings.yaml

configs:
  app_settings:
    file: ./settings.yaml
~~~

The second form **changes the mount path** compared to the short syntax's default location; therefore it is not a strictly equivalent conversion example. `configs` is for configuration data and should not replace `secrets` when passwords or sensitive tokens are involved.

## 10. Hands-On: Converting a Small Stack

We start with two services: `db` running PostgreSQL, and `adminer` providing a database management UI. Placing both on an internal network, storing data in a volume, and publishing Adminer only to loopback is a realistic development setup.

**Version using short syntax where possible:**

~~~yaml
services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    secrets:
      - db_password
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10

  adminer:
    image: adminer:latest
    depends_on:
      - db
    environment:
      ADMINER_DEFAULT_SERVER: db
    ports:
      - "127.0.0.1:8080:8080"
    networks:
      - backend

networks:
  backend: {}

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

This configuration uses short syntax for `volumes`, `secrets`, `networks`, `depends_on`, and `ports`; `environment` is in mapping form. `healthcheck` fields have no short-syntax equivalent for the entire block.

**Version converting properties to long syntax while preserving original intent:**

~~~yaml
services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    volumes:
      - type: volume
        source: db_data
        target: /var/lib/postgresql/data
    secrets:
      - source: db_password
        target: db_password
    networks:
      backend: {}
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10

  adminer:
    image: adminer:latest
    depends_on:
      db:
        condition: service_started
    environment:
      ADMINER_DEFAULT_SERVER: db
    ports:
      - target: 8080
        published: "8080"
        host_ip: 127.0.0.1
        protocol: tcp
    networks:
      backend: {}

networks:
  backend: {}

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Here, `depends_on.db.condition: service_started` preserves the exact same startup meaning as the `- db` list. If you want to ensure Adminer is only created after the database passes its healthcheck, **deliberately change** it to `condition: service_healthy`; that is a functional enhancement, not a pure syntax conversion.

### Prepare and Run

Create the secret file before running Compose. In Bash/Zsh:

~~~bash
mkdir -p secrets
printf '%s' 'local-demo-only-password' > secrets/db_password.txt
~~~

In PowerShell, avoid writing a UTF-8 BOM:

~~~powershell
New-Item -ItemType Directory -Force secrets | Out-Null
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) "secrets/db_password.txt"),
  "local-demo-only-password",
  (New-Object System.Text.UTF8Encoding($false))
)
~~~

Do not commit the password file to Git. The file above is strictly for local development.

Use **one Compose version at a time** as the contents of `compose.yaml`, then run:

~~~bash
docker compose config --quiet
docker compose config
docker compose up -d
docker compose ps
docker compose logs --tail=50 db
~~~

Connect to Adminer at `http://127.0.0.1:8080` choosing PostgreSQL, server `db`, username `app`, password from the secret file, database `appdb`. A successful login demonstrates that services on the same Docker network can communicate via DNS name `db`.

**Do not run both versions simultaneously under the same project and host port 8080.** When testing syntax conversions, edit `compose.yaml` and re-run Compose with the existing project. If saving both versions in two separate files, run `docker compose -f <file> config` to check each file; secret paths in both files must match the Compose file's location.

### Observing the Normalized Configuration

`docker compose config` reads, validates, interpolates, and prints the configuration after Compose processes it. In the output, several short-syntax properties may appear as long mappings, making it clear which `target`, `published`, `source`, or `condition` values Compose inferred. This is a great way to review conversions.

However, **do not compare line-by-line plain text** and conclude two versions are non-equivalent: field ordering, defaults, and YAML formatting may differ. Compare key semantics and verify critical behaviors such as published ports, mount paths, and dependency conditions.

In CI, you can use `docker compose config --quiet` to catch syntax errors before spinning up a stack; afterward, test connectivity, readiness, and persistent data separately. Configuration parsing does not prove images can be pulled or the application works.

Clean up the stack after practicing:

~~~bash
docker compose down
~~~

This command does not remove named volumes by default. **Only use `docker compose down -v` if you intentionally want to delete the volume's data.**

## 11. Common Pitfalls When Converting Between Forms

| Situation | Mistake | Right understanding |
| --- | --- | --- |
| Converting `ports` | Turning `8080:80` into `target: 8080, published: 80` | `target` is the container port, `published` is the host port |
| Dropping `127.0.0.1` | Treating `"8080:80"` the same as `"127.0.0.1:8080:80"` | The bound host interface scope changes |
| Converting `volumes` | Changing `type: bind` to `type: volume` | Two distinct storage source types, not equivalent |
| Converting `:ro` | Forgetting `read_only: true` | The container may gain write access to the mount |
| Converting `depends_on` | Treating `service_healthy` as `service_started` | `service_healthy` requires a passing healthcheck |
| Converting `networks` | Confusing root network declaration with service network attachment | Both levels must be properly declared when using named networks |
| Converting `environment` | Leaving `DEBUG: false` or `PORT: 8080` unquoted | Environment variable values should be represented as strings |
| Converting `secrets` | Changing `target` without updating the path the app reads | The secret file inside the container gets a new name/path |
| Converting `build` | Changing `context` or `dockerfile` while assuming equivalence | Builds may use different source files or Dockerfiles |
| Comparing two files | Relying solely on YAML line counts | Inspect data after `config` and test critical behaviors |

**Safe conversion workflow:**

1. Read the short-syntax property value and identify the **meaning of each part**.
2. Write the long form with required fields and defaults to preserve; do not add unrequested options.
3. Run `docker compose config --quiet`, then inspect `docker compose config` to verify parsed values.
4. Re-check operationally impactful details: host IP/port, mount type/permissions, network hostnames, readiness, and secret paths.
5. For development or test stacks, verify with `docker compose up -d`, `ps`, `logs`, and an actual connectivity test.

## 12. Self-Check Exercises

**Exercise 1 — Converting Ports:** Convert `"127.0.0.1:8081:8080"` to long syntax. Explicitly state the values of `target`, `published`, and `host_ip`. Then try changing `host_ip` and explain how access scope changes.

**Exercise 2 — Mount Permissions:** Convert `"./config:/etc/app:ro"` to a full mapping. Explain what happens if `read_only` is forgotten, and add `bind.create_host_path: false` when wanting to detect a missing source directory.

**Exercise 3 — Dependencies:** Are the following two configurations equivalent?

~~~yaml
# A
depends_on:
  - db
~~~

~~~yaml
# B
depends_on:
  db:
    condition: service_healthy
~~~

Answer based on when the dependent app is created and the role of the healthcheck. Propose how to handle the DB dropping connections after the API is already running.

**Exercise 4 — Environment Variables:** Rewrite:

~~~yaml
environment:
  - DB_HOST=db
  - DB_PORT=5432
  - APP_DEBUG=false
~~~

into a mapping ensuring all values remain strings. Explain the differences between `.env`, `env_file`, and `environment`.

**Exercise 5 — Secrets:** Convert `secrets: [db_password]` inside a service to long syntax. Then change `target` to `postgres_pass`, update `POSTGRES_PASSWORD_FILE`, and explain why the path inside the container changes even though the source file did not.

**Exercise 6 — Comparing Configurations:** Using the two Compose versions in section 10, run `config` and confirm that published ports, named volumes, networks, secrets, and startup order share the same meaning. Then change only `condition` to `service_healthy` and observe the expected difference when the database takes time to initialize.

**Completion criteria:** You can distinguish what is an **equivalent syntax conversion** from what is a **behavior change**, read both forms fluently, and verify real stacks using the Compose CLI.

## Conclusion

Short syntax optimizes simple configurations; long syntax makes each component explicit and opens the door to finer-grained operational options. The value of understanding both lies in **reading accurately and converting without accidentally changing behavior**: a port might bind to a different interface, a mount might become writable, or a dependency might wait for readiness instead of just container startup. When designing multi-container stacks with services, networks, volumes, environment variables, healthchecks, and secrets, choose the clearest form for your team and always verify with `docker compose config` and appropriate runtime tests.
