# Combining Multiple Configuration Files and Using Profiles for Optional Tasks

A multi-container application often needs different configurations across development, testing, and production environments. Docker Compose allows combining multiple Compose files in order to produce a final deployment model, while using profiles to enable services needed only in certain situations such as migrations, data seeding, debugging, or testing. Understanding merge order, override rules, path resolution, and profile activation keeps configuration reusable yet easy to verify.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, and managing networking, storage, resources, security, and the deployment lifecycle. This lesson focuses on how Compose merges multiple configuration files and manages optional services with profiles across development, testing, and operations.

## 1. Why Are Multiple Compose Files Needed?

A single Compose file can describe an entire application, but over time environments develop distinct requirements:

- **Development:** mount source code, enable hot reload, open debug ports, and increase log verbosity.
- **Testing:** run test runners, mock services, coverage tools, or an isolated database.
- **Production:** use prebuilt images, restart policies, resource limits, secrets, and appropriate network settings.
- **Operational tasks:** run migrations, seed data, backups, inspections, or ad-hoc debugging tools.

If you duplicate the entire Compose file for every environment, shared settings easily drift out of sync. When changing a port, health check, or volume, operators must update multiple copies.

Compose supports layering a base file with override files:

~~~text
compose.yaml
    |
    +---- compose.dev.yaml
    |
    +---- compose.test.yaml
    |
    +---- compose.prod.yaml
    |
    v
Final Compose model
    |
    +---- services
    +---- networks
    +---- volumes
    +---- configs / secrets
~~~

The base file holds shared configuration. Override files describe only the differences for a specific environment or execution purpose. When invoking Compose, file order determines which file is applied first and which overrides later.

## 2. Combining Multiple Files with the `-f` Option

Use multiple **-f** options to specify files in order:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml up -d
~~~

Compose reads the first file as the base configuration and then applies subsequent files on top of the existing model. Additional files can be layered:

~~~bash
docker compose \
  -f compose.yaml \
  -f compose.dev.yaml \
  -f compose.local.yaml \
  up -d
~~~

Order matters here:

1. Read `compose.yaml`.
2. Merge `compose.dev.yaml` into the model.
3. Merge `compose.local.yaml` on top of the previous result.
4. Execute `up` with the final model.

Later files can replace certain values from earlier files, supplement settings, or add new services. Reversing the file order can produce a different result.

Codify the exact file order in scripts, a Makefile, or deployment docs. Avoid letting team members assemble files manually in ad-hoc ways that produce inconsistent runtime environments.

## 3. Example Base and Override File Structure

Suppose an application has an API and PostgreSQL. The base file declares shared settings:

~~~yaml
services:
  api:
    image: example/api:1.0
    build:
      context: .
    environment:
      APP_ENV: production
      LOG_LEVEL: info
    ports:
      - "8080:8080"
    depends_on:
      db:
        condition: service_healthy
    networks:
      - app-net

  db:
    image: postgres:16
    environment:
      POSTGRES_DB: app
      POSTGRES_USER: app
      POSTGRES_PASSWORD: local-only-example
    volumes:
      - db-data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d app"]
      interval: 5s
      timeout: 3s
      retries: 10
    networks:
      - app-net

networks:
  app-net:

volumes:
  db-data:
~~~

The development file can switch the image/build target, mount source code, and enable verbose logging:

~~~yaml
services:
  api:
    build:
      target: development
    environment:
      APP_ENV: development
      LOG_LEVEL: debug
    volumes:
      - .:/workspace
    command: ["./scripts/dev-server"]
~~~

Run the development environment:

~~~bash
docker compose \
  -f compose.yaml \
  -f compose.dev.yaml \
  up --build
~~~

The base file continues to define shared services and dependencies. The dev file changes only what is needed for the development workflow.

## 4. Compose Merge Rules

Compose does not simply replace an entire service with the contents of a later file. Merge behavior depends on the data type:

| Configuration Type | Typical Behavior |
|---|---|
| Mappings such as `environment`, `labels`, `deploy.resources` | Merged by key; keys in later files can override matching keys |
| Scalars such as `image`, `command`, `working_dir` | Value in later file replaces earlier value |
| Sequences such as certain `command`/`entrypoint` lists or config lists | Typically append items per Compose rules |
| Keyed items such as `volumes`, `secrets`, `configs`, and `ports` | Merged according to each item's identifying attribute |
| New service | Added to the final model |

Example base file:

~~~yaml
services:
  api:
    environment:
      LOG_LEVEL: info
      FEATURE_A: "true"
    command: ["./server"]
~~~

Override file:

~~~yaml
services:
  api:
    environment:
      LOG_LEVEL: debug
      FEATURE_B: "true"
    command: ["./server", "--dev"]
~~~

`environment` merges by key: `LOG_LEVEL` becomes `debug`, `FEATURE_A` remains, and `FEATURE_B` is added. `command` is replaced according to Compose's rules, so always inspect the rendered model rather than guessing.

For `ports`, `volumes`, and keyed elements, merge behavior may not match simple list concatenation. For instance, two ports sharing the same identifying attributes can be merged or overridden under specific rules. When the goal is to replace a list outright, use the reset/override mechanism supported by your Compose version or omit the value from the base file.

## 5. Using `!reset` and `!override` for Explicit Replacement

Some Docker Compose versions support the YAML tags **!reset** and **!override** to control merging:

- **!reset:** resets the attribute to its empty/default value.
- **!override:** completely replaces the value from earlier files with the new value instead of applying normal merge rules.

Example removing a port list declared in the base file:

~~~yaml
services:
  api:
    ports: !reset []
~~~

Example replacing an entire port list:

~~~yaml
services:
  api:
    ports: !override
      - "127.0.0.1:8081:8080"
~~~

These tags require a supporting Docker Compose version; check your version before using them in pipelines or shared team environments. If broad compatibility across versions is needed, consider structuring base/override files to avoid relying on newer tags.

Do not use `!reset` or `!override` merely to shorten an override file. Use them when you genuinely need to discard or completely replace inherited values.

## 6. Paths Are Resolved Relative to the Base Compose File

When combining multiple files, relative paths are typically resolved against the directory of the first specified Compose file, not the location of each override file.

Example:

~~~text
project/
  compose.yaml
  compose.dev.yaml
  config/
  data/
~~~

In `compose.dev.yaml`:

~~~yaml
services:
  api:
    volumes:
      - ./config:/app/config:ro
      - ./data:/app/data
~~~

When running:

~~~bash
docker compose -f project/compose.yaml -f project/compose.dev.yaml up
~~~

`./config` and `./data` are resolved relative to the project base path of the first Compose file—namely the `project` directory in this example. Never assume paths inside an override file are always relative to that override file's own directory.

You can pass **--project-directory** to specify the project base directory explicitly when needed:

~~~bash
docker compose \
  --project-directory ./project \
  -f ./project/compose.yaml \
  -f ./project/compose.dev.yaml \
  config
~~~

Inspect paths after Compose renders the configuration, especially for bind mounts, `env_file`, build contexts, and Dockerfiles.

## 7. Environment Variables for Interpolation vs. Service `env_file`

Compose has two frequently confused concepts:

- **`.env` file or `--env-file`:** provides variables for Compose to interpolate values within Compose files.
- **Service `env_file` attribute:** injects variables from files into the container's environment.

Example `.env` file:

~~~dotenv
IMAGE_TAG=1.4.2
HOST_PORT=8080
~~~

Compose file:

~~~yaml
services:
  api:
    image: example/api:$IMAGE_TAG
    ports:
      - "$HOST_PORT:8080"
~~~

These values are used when Compose interpolates the model. Do not assume variables in `.env` automatically appear inside the container's environment.

To pass variables into a container, declare:

~~~yaml
services:
  api:
    env_file:
      - ./env/common.env
      - ./env/api.env
~~~

If a variable is declared in multiple `env_file` entries, values in later files can override earlier ones per Compose rules. Values declared directly in `environment` take precedence over `env_file`.

The shell environment of the process invoking Compose can also affect interpolation. For reproducible results, control input environment variables and specify env files explicitly:

~~~bash
docker compose \
  --env-file .env.staging \
  -f compose.yaml \
  -f compose.staging.yaml \
  config
~~~

Do not store passwords, tokens, or private keys in committed `.env` files. Use an appropriate secret mechanism for sensitive data.

## 8. Viewing the Final Model with `docker compose config`

Before starting the stack, render the final model:

~~~bash
docker compose \
  -f compose.yaml \
  -f compose.dev.yaml \
  config
~~~

This helps verify:

- Whether YAML is valid and fields are properly structured.
- Whether files merged in the intended order.
- Whether interpolated variables resolved to expected values.
- How build context, `env_file`, and bind mount paths resolved.
- Whether ports, volumes, networks, dependencies, and profiles are correct.

Useful flags:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml config -q
docker compose -f compose.yaml -f compose.dev.yaml config --services
docker compose -f compose.yaml -f compose.dev.yaml config --profiles
~~~

`-q` validates configuration without printing the entire model. `--services` lists services; `--profiles` lists declared profiles. Rendered configurations can contain interpolated values, including sensitive data if operators placed secrets in variables; never share raw output in public logs or tickets.

## 9. What Problems Do Profiles Solve?

Profiles allow marking certain services as optional. Services without `profiles` are always included in the default runtime model. Services with `profiles` are enabled only when a matching profile is activated or when targeted directly according to Compose command rules.

Tasks suited for profiles:

- Database migrations.
- Test data seeding.
- Debuggers or admin UIs.
- Test runners and integration test tools.
- Backup, inspection, or maintenance utilities.
- Auxiliary monitoring used only in specific environments.

Profiles do not replace override files. Overrides adjust service or project configuration by environment; profiles control which optional services participate in a given run.

## 10. Declaring a Profile for an Optional Service

Example migration service:

~~~yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:16
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app"]
      interval: 5s
      timeout: 3s
      retries: 10

  migrate:
    image: example/api:1.0
    command: ["./app", "migrate"]
    profiles:
      - maintenance
    depends_on:
      db:
        condition: service_healthy
~~~

When starting the stack normally:

~~~bash
docker compose up -d
~~~

`api` and `db` are started; `migrate` does not run automatically because the `maintenance` profile is not active.

When a migration is needed:

~~~bash
docker compose --profile maintenance run --rm migrate
~~~

This runs the migration task under the `maintenance` profile. Once finished, the one-off container is removed by `--rm`; required dependent services can be started according to the Compose model.

Separating migrations into an optional service prevents running migrations accidentally every time the whole application starts. Still, release procedures must clearly govern when migrations run, who owns them, and how failures are handled.

## 11. Activating Profiles via CLI and Environment

You can enable one or multiple profiles:

~~~bash
docker compose --profile debug up -d
docker compose --profile debug --profile maintenance up
~~~

Or use the **COMPOSE_PROFILES** environment variable:

~~~bash
COMPOSE_PROFILES=debug,maintenance docker compose up
~~~

In PowerShell:

~~~powershell
$env:COMPOSE_PROFILES = "debug,maintenance"
docker compose up
~~~

Profiles are activated at the Compose command level. When working across multiple terminals or scripts, check `COMPOSE_PROFILES` to avoid inadvertently enabling extra services.

You can use a wildcard to activate all profiles:

~~~bash
docker compose --profile "*" config
~~~

Enabling all profiles is helpful when inspecting the complete model, but should not be used by default in production because it could start debuggers, test runners, or unnecessary maintenance tools.

## 12. Services Without Profiles vs. Services with Profiles

General rules:

| Service Configuration | Default Behavior |
|---|---|
| No `profiles` declared | Enabled when running the project |
| Has `profiles: [debug]` | Enabled only when profile `debug` is active or the service is directly targeted by an eligible command |
| Has multiple profiles | Enabled when at least one listed profile is active |
| Dependent service has no profile | Can be started when an optional service needs it |
| Dependency service has an inactive profile | Must activate the matching profile or redesign the dependency for the model to be valid |

Example debug service:

~~~yaml
services:
  api:
    image: example/api:1.0

  adminer:
    image: adminer:latest
    profiles:
      - debug
    ports:
      - "127.0.0.1:8081:8080"
~~~

Default startup leaves `adminer` off:

~~~bash
docker compose up -d
~~~

Enable the debug tool when needed:

~~~bash
docker compose --profile debug up -d
~~~

Restrict debug ports to loopback when used only on a local machine. Never expose admin or debug services publicly in production without proper access controls.

## 13. Combining Multiple Files with Profiles

Both mechanisms can be used together:

~~~bash
docker compose \
  -f compose.yaml \
  -f compose.dev.yaml \
  --profile debug \
  up -d
~~~

In this example:

- `compose.yaml` provides base services and settings.
- `compose.dev.yaml` overrides configuration for development.
- The `debug` profile enables the debug service declared in the merged model.

A profile is not a standalone configuration file. A service can be declared in the base file and extended or adjusted in an override file; ultimately the service's `profiles` list determines when it is enabled.

If an override file adds a new service with a profile, that service does not start during a normal `up`. Conversely, if an override changes a profile-less service to have a profile, default stack behavior can change substantially. Always check the final model with `config`.

## 14. Organizing Files for Development and Production

A project structure might look like:

~~~text
project/
  compose.yaml
  compose.dev.yaml
  compose.test.yaml
  compose.prod.yaml
  compose.tools.yaml
  env/
    common.env.example
    dev.env.example
  scripts/
    migrate.sh
    seed.sh
~~~

Suggested roles:

| File | Contents |
|---|---|
| `compose.yaml` | Core services, networks, volumes, and shared health checks |
| `compose.dev.yaml` | Source bind mounts, dev build targets, debug ports, verbose logs |
| `compose.test.yaml` | Test runners, mock dependencies, and test settings |
| `compose.prod.yaml` | Release images, restart policies, resource limits, and production settings |
| `compose.tools.yaml` | Optional utility services, usually paired with profiles |
| `env/*.env.example` | Non-sensitive variable templates per environment |

Do not create a file for every minor variation. Too many overrides obscure merge order and increase configuration drift. Split files only along clear environmental or operational boundaries.

## 15. Choosing Project Names and Managing Resources by Environment

Compose uses the project name to group containers, networks, and volumes. When running the same files across environments, distinct project names avoid resource conflicts:

~~~bash
docker compose -p app-dev -f compose.yaml -f compose.dev.yaml up -d
docker compose -p app-test -f compose.yaml -f compose.test.yaml up -d
~~~

You can set the project name with `-p`, `COMPOSE_PROJECT_NAME`, or the project's `name` attribute per Compose rules. Exact precedence depends on naming source and CLI; passing `-p` explicitly in scripts is typically easiest to control.

When project names differ, Compose-created resource names receive different prefixes. Named volumes and networks referencing shared external resources must be declared deliberately to avoid accidentally creating separate copies or deleting active resources.

## 16. Running Migrations, Seeds, and Tests on Demand

Profiles are especially suited for tasks that should not run on every `up`:

~~~yaml
services:
  db:
    image: postgres:16

  migrate:
    image: example/api:1.0
    command: ["./app", "migrate"]
    profiles: ["maintenance"]
    depends_on:
      - db

  seed:
    image: example/api:1.0
    command: ["./app", "seed"]
    profiles: ["maintenance"]
    depends_on:
      - db

  integration-test:
    image: example/test-runner:1.0
    command: ["./run-integration-tests"]
    profiles: ["test"]
    depends_on:
      - db
~~~

Run migration:

~~~bash
docker compose --profile maintenance run --rm migrate
~~~

Run seed:

~~~bash
docker compose --profile maintenance run --rm seed
~~~

Run integration tests:

~~~bash
docker compose --profile test run --rm integration-test
~~~

If `migrate` and `seed` share the `maintenance` profile, enabling that profile and running `up` for the whole stack can start both services. When only one task is desired, target the service directly with `run` or assign separate profiles per task group. Design for idempotency so rerunning does not create duplicate data or corrupt state.

## 17. Pre-Deployment Verification Workflow

A safe workflow renders configuration first:

~~~bash
docker compose \
  -p app-prod \
  --env-file .env.prod \
  -f compose.yaml \
  -f compose.prod.yaml \
  config -q
~~~

List services and profiles:

~~~bash
docker compose \
  -f compose.yaml \
  -f compose.prod.yaml \
  config --services

docker compose \
  -f compose.yaml \
  -f compose.prod.yaml \
  config --profiles
~~~

After confirming configuration:

~~~bash
docker compose \
  -p app-prod \
  --env-file .env.prod \
  -f compose.yaml \
  -f compose.prod.yaml \
  up -d
~~~

When maintenance is needed:

~~~bash
docker compose \
  -p app-prod \
  --env-file .env.prod \
  -f compose.yaml \
  -f compose.prod.yaml \
  --profile maintenance \
  run --rm migrate
~~~

Keep the project name, file list, and env file consistent across commands. Running a migration with a different project name may connect the task to an unexpected database or volume.

## 18. Checking Status After Running

List services:

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml ps
~~~

View logs:

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml logs --tail=100 api
~~~

List configured services:

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml config --services
~~~

If a profiled service does not appear in a default run, that may be the expected behavior. When an expected service was not created, check whether its profile is active, whether the service is declared in the active files, and whether its dependencies carry separate profiles.

One-off services like migrations can finish in an exited state after succeeding. That is not necessarily an error; inspect the exit code and task logs.

## 19. Common Pitfalls When Merging Files and Using Profiles

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Override value not as expected | `-f` order was swapped or merge rules do not replace outright | Inspect the command and `compose config` output |
| Port added instead of replaced | `ports` list merges according to keyed item rules | Use `!override` if supported or adjust the base file |
| Bind mount points to wrong directory | Relative paths resolve from the base Compose file | Check rendered `config` and `--project-directory` |
| Interpolated variable is empty | Missing shell/`.env` variable or wrong `--env-file` | Check interpolation inputs and run `config` |
| Variable in `.env` missing in container | Confused interpolation file with service `env_file` | Declare `environment`/`env_file` explicitly |
| Optional service does not start | Profile not activated | Pass `--profile` or set `COMPOSE_PROFILES` |
| Debug tool runs accidentally in production | Profile enabled in shared environment/script | Check `COMPOSE_PROFILES` and restrict deployment files |
| Dependency fails to start | Dependency has its own inactive profile or unmet health condition | Inspect dependency graph and profiles |
| Migration runs multiple times | Task belongs to a profile enabled alongside all services | Use `run` targeting the service; ensure idempotency |
| Two environments share a volume unintentionally | Misconfigured project name or external volume | Check project name and `volume inspect` |
| Compose version rejects `!override` | Older CLI plugin | Upgrade Compose or use a compatible structure |

## 20. Protecting Sensitive Data Across Multiple Config Files

Having multiple Compose files is not a secret protection mechanism. If an override file contains passwords or tokens, anyone with read access to the file can retrieve them.

Best practices:

- Commit Compose files and example env templates without secrets.
- Add real env files to `.gitignore` and restrict read permissions.
- Never bake secrets into image builds, `ARG`, or layers.
- Use Compose secrets or a platform-appropriate secret manager.
- Avoid printing interpolated `config` output into public logs.
- Do not treat profiles as a security boundary; profiles only control which services are enabled.
- Restrict debug and admin tool ports to loopback or administrative networks.
- Validate the final configuration before running in production.

## 21. Checklist for Designing Multiple Files and Profiles

Before sharing or deploying a Compose project, confirm:

- The base file holds shared core services and resources.
- Each override has a clear purpose: dev, test, production, or local.
- `-f` file order is codified in scripts/runbooks.
- Merge rules for scalars, mappings, and sequences have been verified.
- Relative paths resolve accurately against the project base.
- Interpolation variables and container environment variables are clearly separated.
- Env files containing secrets are never committed or logged.
- Services without profiles comprise only workloads meant to run by default.
- Migrations, seeds, debuggers, and test runners carry appropriate profiles.
- Dependencies of profiled services are declared and activated properly.
- Debug/maintenance profiles are not accidentally enabled in production.
- Project names and external volumes/networks are controlled across environments.
- `docker compose config -q` and `config` output have been verified.
- One-off task workflows check exit codes and idempotency.

## Conclusion

Compose supports combining multiple files with `-f` options ordered from base configuration to overrides. Merge behavior depends on attribute type, so always render the final model with `docker compose config` to confirm values, paths, and interpolated variables. Profiles allow keeping services such as migrations, seeds, debug tools, and test runners optional until activated. Using a base file for shared config, overrides for environment differences, and profiles for on-demand services makes Compose projects easier to reuse, verify, and operate.
