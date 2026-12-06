# Validating and Inspecting the Effective Configuration Model with `docker compose config`

## Learning Objectives

In Docker Compose, `compose.yaml` is the **declarative input**; the configuration Compose actually uses can be influenced by environment variables, override files, the project name, and how Compose normalizes values. Before running a multi-container application, you need to know exactly how Compose interpreted your configuration.

After this lesson, you will be able to:

- Use `docker compose config` to validate syntax and the Compose model, and read the interpolated and normalized output.
- Explain the difference between **source YAML**, the **effective configuration model**, and **running container state**.
- Inspect services, networks, volumes, secrets, port mappings, environment variables, healthchecks, and dependencies using the right commands.
- Understand how `.env`, shell environment variables, `--env-file`, multiple `-f` files, and `-p` affect the result.
- Diagnose common errors before running a development or integration-testing stack, without leaking passwords in shared output.

> Commands use Docker Compose v2 syntax (`docker compose` with a space). Run them inside the directory containing the example files. Some advanced options may vary across Compose v2 releases; check `docker compose version` and `docker compose config --help` on your machine.

## 1. Why Inspect the Effective Configuration?

A syntactically valid YAML file **does not guarantee Compose understood your intent**. For instance, you write a web port as `"127.0.0.1:${WEB_PORT:-8080}:80"`, a teammate exports `WEB_PORT=8090` in their shell, and `.env` specifies `WEB_PORT=8080`. When running Compose, the published port may become 8090. Reading `compose.yaml` alone will not show you the full outcome.

The command:

~~~bash
docker compose config
~~~

reads the selected Compose files, interpolates supported variables, applies merge rules across multiple files, and produces a consistent configuration model. It catches certain structural errors and displays the configuration as resolved by Compose.

~~~mermaid
flowchart TD
    A["compose.yaml<br/>and additional -f files"] --> D["Docker Compose CLI"]
    B["Shell vars, .env, or --env-file"] --> D
    C["-p / project name and CLI flags"] --> D
    D --> E["Interpolate, merge, validate,<br/>normalize model"]
    E --> F["docker compose config<br/>YAML or JSON"]
    E -.-> G["docker compose up<br/>creates actual resources"]
    G -.-> H["Containers, networks, volumes,<br/>healthchecks, and running apps"]
~~~

### Three Layers to Distinguish

| Layer | Examples | What does it tell you? |
|---|---|---|
| **Declaration source** | `compose.yaml`, `compose.test.yaml`, `.env` | What the author wrote, though values may still hold placeholders or be overridden by later files. |
| **Effective model** | Output of `docker compose config` | Which services, ports, environments, networks, volumes, and dependencies Compose resolved. |
| **Runtime state** | `docker compose ps`, `logs`, `exec`, `curl` | Whether containers run, images pull, the database is ready, and the application answers real requests. |

**Important limitation:** `docker compose config` does not create containers, pull images, open ports, or guarantee networks connect or secrets have proper read permissions at runtime. A valid configuration can still hit image errors, port conflicts, slow database initialization, or broken dependency connectivity. Thus `config` is a **pre-run validation step**, not a substitute for `up` and real testing.

## 2. Preparing a Multi-Service Compose Example

We use a WordPress + MariaDB development stack:

- `web` accepts HTTP requests from the host and connects to the database via service name `db`.
- `db` stores MariaDB data in a named volume so it persists when containers are recreated.
- Both services share a `backend` network.
- MariaDB has a `healthcheck`; WordPress waits for `db` to be healthy at startup.
- Passwords are delivered via **secret files**, while `.env` holds only non-sensitive configuration parameters.

Create the following directory structure:

~~~text
cms-lab/
├── compose.yaml
├── .env
├── .gitignore
└── secrets/
    ├── db_password.txt
    └── db_root_password.txt
~~~

The two files in `secrets/` hold two strong, distinct passwords, one value per file. Do not commit them. You can generate them in Bash if OpenSSL is available:

~~~bash
mkdir -p secrets
openssl rand -hex 24 > secrets/db_password.txt
openssl rand -hex 24 > secrets/db_root_password.txt
~~~

In `.gitignore`, add:

~~~gitignore
secrets/
~~~

### 2.1. The `compose.yaml` File

~~~yaml
name: cms-lab

services:
  db:
    image: mariadb:11.4
    restart: unless-stopped
    environment:
      MARIADB_DATABASE: ${DB_NAME:-wordpress}
      MARIADB_USER: ${DB_USER:-wp}
      MARIADB_PASSWORD_FILE: /run/secrets/db_password
      MARIADB_ROOT_PASSWORD_FILE: /run/secrets/db_root_password
    secrets:
      - db_password
      - db_root_password
    volumes:
      - db_data:/var/lib/mysql
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "healthcheck.sh --connect --innodb_initialized"]
      interval: 10s
      timeout: 5s
      retries: 10
      start_period: 30s

  web:
    image: wordpress:php8.3-apache
    restart: unless-stopped
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
    environment:
      WORDPRESS_DB_HOST: db:3306
      WORDPRESS_DB_NAME: ${DB_NAME:-wordpress}
      WORDPRESS_DB_USER: ${DB_USER:-wp}
      WORDPRESS_DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - web_data:/var/www/html
    networks:
      - backend
    depends_on:
      db:
        condition: service_healthy

networks:
  backend:

volumes:
  db_data:
  web_data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
  db_root_password:
    file: ./secrets/db_root_password.txt
~~~

The configuration uses standard Compose object groups: `services`, `networks`, `volumes`, `secrets`, `environment`, `ports`, `healthcheck`, and `depends_on`. To verify the effective model, we do not need to run WordPress or the database yet.

In `.env`:

~~~dotenv
WEB_PORT=8080
DB_NAME=wordpress_dev
DB_USER=wp_app
~~~

The data above consists purely of configuration parameters. `.env` can be used for interpolated variables, yet is not the right place to store real passwords and push them to Git.

### 2.2. First Inspection

From `cms-lab/`:

~~~bash
docker compose config
~~~

The output is usually longer than the original file because Compose normalizes and fills in model defaults. Below is an **illustrative excerpt**, not a byte-for-byte output across all versions:

~~~yaml
name: cms-lab
services:
  web:
    environment:
      WORDPRESS_DB_HOST: db:3306
      WORDPRESS_DB_NAME: wordpress_dev
      WORDPRESS_DB_USER: wp_app
      WORDPRESS_DB_PASSWORD_FILE: /run/secrets/db_password
    ports:
      - mode: ingress
        target: 80
        published: "8080"
        host_ip: 127.0.0.1
        protocol: tcp
    depends_on:
      db:
        condition: service_healthy
  db:
    environment:
      MARIADB_DATABASE: wordpress_dev
      MARIADB_USER: wp_app
      MARIADB_PASSWORD_FILE: /run/secrets/db_password
      MARIADB_ROOT_PASSWORD_FILE: /run/secrets/db_root_password
# ... other image, network, volume, secret, and healthcheck fields ...
~~~

Observe:

- `${DB_NAME:-wordpress}` becomes `wordpress_dev` and `${DB_USER:-wp}` becomes `wp_app` from `.env`.
- `${WEB_PORT:-8080}` becomes `8080`; short-syntax ports may expand into **object form** with `target`, `published`, and `host_ip`.
- `depends_on` retains its `service_healthy` conditional dependency.
- Relative paths to secret files or bind mounts (if any) are normally resolved by Compose relative to the project/Compose file path.
- Several default values and resource names become explicit in the normalized model.

Field ordering, representation style, surfaced defaults, and absolute paths may vary by Compose version or OS. **Read field semantics** rather than writing checks that depend on exact YAML line ordering in `config`.

## 3. `docker compose config` Usages to Remember

### 3.1. Viewing the Entire Configuration

~~~bash
docker compose config
~~~

Use this when checking interpolation results, file merging, and normalized objects. For large projects, output can be long; inspect one section at a time to cross-check what you edited.

### 3.2. Validating Without Printing the Full YAML

~~~bash
docker compose config --quiet
~~~

`--quiet` (or `-q`) only validates the configuration and prints nothing on success. Exit code `0` means Compose accepts the configuration; non-zero means an error occurred. This works well as a CI check step:

~~~bash
docker compose config -q
docker compose up -d
~~~

In CI scripts, ensure the script aborts if `config -q` fails (e.g., using `set -e` in Bash or checking the exit code). **Do not treat exit code 0 as a guarantee the application will run cleanly.**

### 3.3. Listing Declared Components

~~~bash
docker compose config --services
docker compose config --networks
docker compose config --volumes
docker compose config --images
docker compose config --profiles
~~~

These flags let you inspect service, network, volume, image, and profile names in the resolved model. For example, `--services` helps catch misspelled service names, and `--images` helps inventory images referenced in the stack. `--profiles` prints declared profile names; since the current configuration declares no profiles, it may produce empty output.

**Do not confuse** logical names like `db_data` in the volume list with physical volume names on Docker Engine, which usually carry a project prefix such as `cms-lab_db_data`. Similarly, `--services` reflects **configuration**, not currently running container processes; to see running containers, use `docker compose ps`.

### 3.4. JSON Format for Machine Processing

~~~bash
docker compose config --format json
~~~

JSON output is handy when CI, scripts, or policy-checking tools need to read normalized fields reliably. For example, with `jq` installed:

~~~bash
docker compose config --format json | jq '.services.web.ports'
docker compose config --format json | jq '.services.db.healthcheck'
~~~

These examples read the Compose-resolved model; they do not query Docker Engine. Base JSON query paths on actual observed output, since short-syntax YAML fields may expand into objects or arrays.

### 3.5. Viewing Expressions Before Interpolation

~~~bash
docker compose config --no-interpolate
~~~

This option is useful when you want to see expressions like `${WEB_PORT:-8080}` again to tell which values come from variables and which are written directly. This is a **diagnostic** tool; output retaining placeholders is not necessarily meant to be executed directly.

You can also run `docker compose config --help` to see options like `--no-normalize` and `--no-path-resolution` offered by your installed Compose release. These flags alter presentation or resolution details without changing the principle that `config` is a configuration-processing step.

## 4. Finding Effective Values of Environment Variables

### 4.1. `.env` and Shell Environment Variables

Common interpolation syntax:

| Syntax in YAML | Meaning |
|---|---|
| `${WEB_PORT}` | Uses the variable's value; if absent, Compose may warn and substitute an empty string. |
| `${WEB_PORT:-8080}` | Uses `8080` if the variable is unset **or empty**. |
| `${WEB_PORT-8080}` | Uses `8080` only if the variable is **unset**; an empty variable stays empty. |
| `${WEB_PORT:?WEB_PORT is required}` | Errors when the variable is unset or empty, suited for required settings. |
| `$$` | Preserves a literal dollar sign for the container/application to handle later, instead of interpolating at the Compose layer. |

Normally, variables exported in the shell take precedence over `.env` values for interpolation. For instance, `.env` sets `WEB_PORT=8080`, yet in Bash you run:

~~~bash
WEB_PORT=8090 docker compose config
~~~

The effective result will reference host port `8090`. That syntax applies to Bash. In PowerShell:

~~~powershell
$env:WEB_PORT = "8090"
docker compose config
~~~

### 4.2. Selecting Another Environment File

To test a testing environment configuration, create `.env.test`:

~~~dotenv
WEB_PORT=8081
DB_NAME=wordpress_test
DB_USER=wp_test
~~~

Then run:

~~~bash
docker compose --env-file .env.test config
~~~

This selects the variable file used for interpolation. Values passed directly from the shell can still override identically named values in the file. `--env-file` is a **CLI flag**; it is not the same as the `env_file:` field inside a service.

| Mechanism | Role |
|---|---|
| Project-scoped `.env` or `docker compose --env-file .env.test` | Supplies values for `${VARIABLE}` expressions inside Compose files. |
| `services.web.environment` | Declares variables to be set inside the `web` container's environment. |
| `services.web.env_file` | Reads an environment variable file to supply variables to the `web` container. |
| `services.web.secrets` | Mounts secret files into authorized containers; the application must know how to read the secret path. |

A variable present in `.env` **does not automatically** appear inside containers. In the example, `DB_NAME` is interpolated by Compose into `WORDPRESS_DB_NAME` for WordPress; the WordPress container does not necessarily have a variable named `DB_NAME`.

### 4.3. Catching Missing Required Variables During `config`

If you want the port to be explicitly required, replace:

~~~yaml
ports:
  - "127.0.0.1:${WEB_PORT:-8080}:80"
~~~

with:

~~~yaml
ports:
  - "127.0.0.1:${WEB_PORT:?Please set WEB_PORT}:80"
~~~

When `WEB_PORT` is missing or empty, `docker compose config` errors immediately instead of silently using an empty value. In multi-step deployment workflows, this catches missing configuration early.

## 5. When a Project Has Multiple Compose Files

The effective model can come from multiple files. Suppose you add `compose.test.yaml` to adjust behavior during testing:

~~~yaml
services:
  db:
    restart: "no"

  web:
    restart: "no"
    environment:
      WORDPRESS_DEBUG: "1"
~~~

Inspect the merged result:

~~~bash
docker compose -f compose.yaml -f compose.test.yaml config
~~~

With this order, the first file provides the base configuration, and the second adds or overrides fields according to Compose merge rules. In the effective model, `web` will have all environment variables declared in the base file **plus** `WORDPRESS_DEBUG: "1"`; `restart` on both services becomes `"no"`. Volumes, secrets, networks, and healthchecks remain untouched because the test file does not modify them.

### Principles to Remember

1. **File order matters.** Later files can override scalar values or mapping entries from earlier files according to Compose rules.
2. **Not every list replaces the entire list.** Some lists are merged or deduplicated on keys such as port/mount entries. Never assume changing `ports` in an override removes old ports automatically; inspect `config` after merging.
3. **Relative paths need context.** When using multiple `-f` flags, Compose normally resolves relative paths relative to the directory of the base Compose file (the first `-f` file), unless options affecting project directory are used. Run commands from the project directory and verify resolved paths.
4. **Interpolation runs before merging on each file.** If the same variable is referenced across multiple files, do not expect a value in a later file's mapping to alter how a placeholder in an earlier file is interpolated.
5. **Use the exact same set of files and variables for both checking and running.** Checking `config` with `-f compose.yaml -f compose.test.yaml` and then running `up` without `-f` can produce **a different model**.

To verify the test stack accurately, combine both files and environment settings:

~~~bash
docker compose \
  --env-file .env.test \
  -f compose.yaml \
  -f compose.test.yaml \
  config

docker compose \
  --env-file .env.test \
  -f compose.yaml \
  -f compose.test.yaml \
  up -d
~~~

The effective configuration must now reflect both `.env.test` values and overrides from `compose.test.yaml`. If the first command fails, fix the error before running the second.

### Note on the Default Override File

When `-f` is not used and `compose.override.yaml` sits alongside the default Compose file, Compose may automatically read and merge that override file. Unexpected changes in `config` output can therefore come from a default override file. When you need reproducible testing workflows, explicitly specify the `-f` file list and order in scripts or operational documentation.

## 6. Project Name Changes the Effective Model

At the top of `compose.yaml` in our example:

~~~yaml
name: cms-lab
~~~

Without a higher-precedence setting, this names the project. Compose-managed resource names may receive a project prefix, such as network `cms-lab_backend` and volume `cms-lab_db_data`. You can test a project-name variation:

~~~bash
docker compose -p cms-preview config
~~~

`-p` selects the project name for that invocation and takes precedence over `name:` in the Compose file. `config` output will show the new project name as well as the derived resource names. This is useful when the same configuration needs to run multiple independent test instances.

However, if both instances publish `127.0.0.1:8080`, only one can bind that port at a time. **Separating project names does not resolve host port conflicts.** Adjust `WEB_PORT` per instance. Similarly, changing the project name can cause Compose to create a different volume from the previous project's volume; cross-check actual volume names when investigating seemingly “missing” data.

## 7. Reading `config` Output Component by Component

You can use the following table when reviewing a multi-container Compose application:

| Component in the model | Points to check against intent |
|---|---|
| `name` | Is the intended dev/test project name being used to avoid unintended resource overlap? |
| `services` and `image` / `build` | Are all stack roles present, and are image/tag or build contexts accurate? |
| `ports` | Are `host_ip`, `published` (host port), and `target` (container port) right? Is a database accidentally exposed to the host? |
| `networks` | Do services needing communication share a network? Are internal service names used properly in app config? |
| `volumes` | Are container paths, mount types, and volume names right? Did normalized host bind paths shift directories? |
| `environment` and `env_file` | Do interpolated values match the target environment? Which variables actually enter containers? |
| `secrets` | Are secret files declared with valid paths, and do only services needing them reference them? |
| `healthcheck` | Are probe commands, timeouts, retries, and start periods suitable for slow startup? |
| `depends_on` | Do dependencies use `service_healthy` when readiness is needed, or only `service_started`? |
| `profiles` | Do optional services have matching profiles so they are not accidentally enabled in other environments? |

Several things **cannot be verified by `config` alone**: whether an image exists on the registry, whether a port is free, whether bind paths have proper read/write permissions at runtime, whether a secret file contains the right password, whether a volume holds stale data, or whether the database finishes initializing. Those belong to running and runtime verification.

## 8. Common Configuration Errors and Diagnostics

### 8.1. Compose Cannot Find the File

For example, errors like `no configuration file provided` or failing to open a `-f` file. Check your current directory and the filename being passed:

~~~bash
docker compose -f ./compose.yaml config
~~~

The `-f` path must point to the intended file. If the Compose file lives in another directory, stay consistent in where you run commands and how relative paths resolve.

### 8.2. Wrong YAML Indentation, Keys, or Data Types

Structurally invalid example:

~~~yaml
services:
  web:
    image: nginx:alpine
  ports:
    - "8080:80"
~~~

Here `ports` is aligned with `web`, so it may be interpreted as a service named `ports` with an invalid data type. Correct:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "8080:80"
~~~

YAML uses whitespace to express structure. When `config` reports a structural error, read the reported location, check property levels, and re-run `docker compose config -q`.

### 8.3. Empty Placeholders or Unexpected Variables

Symptom: Compose warns an unset variable was replaced with an empty string, or output displays a different port/database than `.env`.

How to proceed:

1. Check `${VAR}`, `${VAR:-default}`, or `${VAR:?message}` syntax.
2. Check variables exported in the shell, `.env`, and any `--env-file` in use.
3. Run `docker compose config` to inspect final values, or `--no-interpolate` to inspect source expressions.
4. If printing `--environment`, do so only in a trusted environment and **never share sensitive variables**.

### 8.4. Unexpected Port Mapping

Symptom: source configuration specifies 8080, yet output shows a different port, or merging files yields multiple mappings.

How to proceed: inspect `services.web.ports` in output after passing all `-f` and `--env-file` flags. Distinguish `target: 80` (container port) from `published: "8080"` (host port), and check `host_ip` to see whether the service binds to all interfaces or loopback only. To fix, update the source declaration or corresponding interpolated value and re-check.

### 8.5. Wrong Bind Mount or Secret Path

Symptom: `config` shows an unexpected host path; during `up`, the service fails to mount or the app cannot read the file.

How to proceed: identify the base Compose file, the base directory for relative paths, `-f` files, and path variables if any. Inspect the normalized output. Then verify the host file/permissions and runtime logs when the container starts. `config` **does not prove secret contents are valid** and does not replace checking actual access permissions.

### 8.6. Configuration Is Valid Yet the Application Still Fails

For example, `docker compose config -q` returns exit code 0 yet `docker compose up -d` fails with `port is already allocated`, or WordPress reports it cannot reach MariaDB. This is not a contradiction: `config` verified the configuration model, while the failure occurred during Docker execution or application operation.

Post-config workflow:

~~~bash
docker compose up -d
docker compose ps -a
docker compose logs --tail=100 db web
curl -i http://127.0.0.1:8080/
~~~

If you chose `--env-file` or `-f`, reuse **those exact options** when running `up`, `ps`, and `logs`. For web services waiting on a database, check healthchecks and init logs; `depends_on: condition: service_healthy` only coordinates startup, and does not replace application-level retries if the database later drops connections.

## 9. Protecting Sensitive Information When Reviewing Config

Some fields in `config` output—especially `environment`, `build.args`, or interpolated values—can contain sensitive information **if you place secrets directly inside them**. `docker compose config --environment` can also print interpolated environment values.

Recommended practices:

- Never hardcode passwords, tokens, or access keys in committed `compose.yaml` files.
- For images that support it, use secret files and `*_FILE` variables pointing to `/run/secrets/...`; this keeps configuration referencing paths instead of printing passwords in `environment`.
- Add local secret file paths to `.gitignore` and manage secret distribution, permissions, and rotation per target environment.
- Before saving `docker compose config > effective.yaml`, posting output in an issue, or uploading CI logs elsewhere, check whether the output exposes sensitive variables, paths, or parameters.
- Do not mistake local Compose secret files for an encrypted vault: files still sit on the host and must be protected with appropriate access permissions.

## 10. Hands-On Practice: Reviewing the Model Before Running

### Exercise A — Observing Interpolation and Normalization

With `compose.yaml` and `.env` from section 2:

~~~bash
docker compose config -q
docker compose config --services
docker compose config --volumes
docker compose config --format json
~~~

**Passing criteria:** the validation command exits 0; the service list contains `db` and `web`; logical volumes contain `db_data` and `web_data`; in JSON output, `WORDPRESS_DB_NAME` and `MARIADB_DATABASE` share `wordpress_dev`, and the host port is resolved from `WEB_PORT`.

### Exercise B — Swapping Variables and Comparing Output

Create `.env.test` as in section 4 and run:

~~~bash
docker compose --env-file .env.test config
~~~

**Passing criteria:** the model shows host port `8081`, database name `wordpress_test`, and user `wp_test`. Explain why the container port stays 80 and the internal database hostname stays `db`.

### Exercise C — Merging Files Without Losing Base Config

Add `compose.test.yaml` as in section 5:

~~~bash
docker compose --env-file .env.test \
  -f compose.yaml \
  -f compose.test.yaml \
  config
~~~

**Passing criteria:** `WORDPRESS_DEBUG: "1"` appears in the `web` service, `restart` becomes `"no"`, and both services retain their networks, volumes, secrets, and healthchecks. Compare against the output without the test file to identify exact changes.

### Exercise D — Catching Missing Variables Before Running

Temporarily change the port expression to `${WEB_PORT:?Please set WEB_PORT}`; make sure `WEB_PORT` is unset in the shell and active env file. Run `docker compose config -q` and observe the error. Then restore the valid configuration and re-run.

**Passing criteria:** the learner distinguishes a **missing required configuration variable** error from a **runtime** error such as an occupied port or unpullable image.

### Exercise E — Verifying with a Live Run (Optional)

Once `config` passes and secret files are properly prepared:

~~~bash
docker compose up -d
docker compose ps -a
docker compose logs --tail=80 db web
curl -i http://127.0.0.1:8080/
~~~

The WordPress setup screen or HTTP response from `web` along with healthy service status provides the necessary runtime proof. Initial database startup may take a moment; use logs and healthchecks to tell when it is ready. If running with `.env.test`, access port 8081 and pass the CLI flags consistently.

Clean up containers and networks with:

~~~bash
docker compose down
~~~

By default, `down` does not delete the project's named volumes. Do not use `docker compose down -v` if you want to keep database or WordPress data for further exercises.

## Self-Check Questions

1. Why might `docker compose config` display a different port than the default written in `compose.yaml`?
2. Is `docker compose config -q` returning exit code 0 enough to confirm the database accepts connections, secrets are readable, and HTTP returns `200`? Why or why not?
3. How does `.env` used for interpolation differ from `services.web.env_file` and `services.web.environment`?
4. When adding `compose.test.yaml`, why must `-f` order stay identical between `config` and `up`?
5. When `docker compose -p cms-preview config` changes the project name, which resource names and limits may change?
6. What sensitive information could accidentally leak into `config` output, and how should you handle it before putting output into CI logs?

**Key takeaway:** Use `docker compose config` to see **what Compose actually understands** after interpolation, file merging, and normalization. Use `docker compose ps`, `logs`, `exec`, along with HTTP requests or business operations, to verify **whether the real application runs properly**. Both inspection layers complement each other when building reproducible Docker Compose stacks.
