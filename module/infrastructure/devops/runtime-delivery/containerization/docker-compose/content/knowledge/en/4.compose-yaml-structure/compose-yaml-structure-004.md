# Using Strings, Numbers, Booleans, Lists, and Mappings with Proper YAML Types

In the **Compose YAML Structure** chapter, the first skill is recognizing the exact **data type** of each value. With Docker Compose, a `compose.yaml` file can look perfectly reasonable at a glance yet still cause Compose to misinterpret data: a port gets treated as a number, an environment variable receives a boolean instead of a string, a list is written as a mapping, or services sit at the wrong indentation level.

This lesson focuses on five commonly used data type groups: **strings, numbers, booleans, lists (sequences), and mappings**. We will combine YAML syntax knowledge with the **Compose schema**: YAML determines the initial structure and value types, while Compose determines which fields are valid and what types they expect. This forms the foundation for declaring and operating multi-container applications using networks, volumes, environment variables, healthchecks, and secrets reproducibly.

## 1. Reading YAML as a Data Tree

YAML is a format for representing structured data. Indentation creates parent–child relationships, `:` separates **key–value** pairs in a mapping, and `-` at the start of a line represents a list item.

~~~yaml
services:                       # root mapping
  web:                          # child mapping: service name
    image: nginx:alpine         # string
    init: true                  # boolean
    ports:                      # list
      - "8080:80"               # string inside list
    labels:                     # mapping
      "app.example.tier": "web"  # string -> string

volumes:                        # another root mapping
  data: {}                      # empty mapping
~~~

You can visualize the structure tree:

~~~mermaid
flowchart TD
    R["YAML document (root mapping)"]
    R --> S["services (mapping)"]
    R --> V["volumes (mapping)"]
    S --> W["web (mapping)"]
    W --> I["image: string"]
    W --> B["init: boolean"]
    W --> P["ports: list"]
    W --> L["labels: mapping"]
    P --> X["'8080:80' (string)"]
    L --> Y["app.example.tier: web"]
    V --> D["data: empty mapping"]
~~~

**Fundamental rules:**

1. Use **spaces** for indentation, never tabs. Common practice is **2 spaces per level**.
2. Sibling items must align in the same column. Being off by one level can turn a service property into a property of another field or cause a parser error.
3. In a mapping, each key has a `:` and normally one space after the colon: `image: nginx:alpine`.
4. In a block-style list, each item starts with `- ` in the same column. Lists are ordered; mappings are used for key-based lookup.
5. YAML is **case-sensitive** for keys. Compose requires exact standard field names, e.g., `services` rather than `Services`.
6. Comments begin with `#` after whitespace or at the start of a line; if you want `#` to be part of a value and not mistaken for a comment, wrap the string in quotes.

### Basic Value Types

| Syntax | Typical YAML data type | When appropriate in Compose? |
| --- | --- | --- |
| `image: nginx:alpine` | String | Image name. |
| `image: "nginx:alpine"` | String | Also valid; quotes help avoid ambiguity. |
| `retries: 5` | Integer | Number of failed healthchecks before marking unhealthy. |
| `cpus: 0.5` | Number | Example resource field accepting a numeric value per Compose schema. |
| `init: true` | Boolean | Enables an init process inside the container. |
| `read_only: false` | Boolean | Example on/off service option. |
| `ports: ["8080:80"]` | List of strings | Port mapping list using flow syntax. |
| `environment: {MODE: "dev"}` | Mapping | Environment variable name–value pairs. |
| `internal: {}` | Empty mapping | A network declaration with default configuration. |
| `SOME_VAR: null` | Null | Not the string `"null"`; has special meaning in `environment`. |

Syntactically valid YAML **is not necessarily valid Compose**. For example, `init: "true"` is parsed by YAML as a string, whereas Compose's `init` field expects a boolean. Keep data types aligned with each field's requirements.

## 2. String: Recognizing and Quoting in the Right Places

A **string** is text. YAML supports three common ways to write single-line strings:

~~~yaml
image: nginx:alpine             # unquoted string
image_tag: "nginx:alpine"       # double-quoted string
deployment_note: 'Môi trường dev' # single-quoted string
~~~

All three values above are strings. In Compose, do not add custom fields like `image_tag` or `deployment_note` at the service level if the schema does not support them; the snippet above only illustrates YAML scalar syntax.

Situations where you **should wrap values in quotes**:

- **Short-form ports:** `"8080:80"` or `"127.0.0.1:8080:80"`. Colons in port mappings and differences across YAML processors are why Compose recommends quoting the entire string.
- **Numbers used as text:** `"00123"` (identifier needing leading zeros preserved), `"5432"` when passed into `environment`.
- **Values looking like booleans/null:** `"true"`, `"false"`, `"null"` when you want literal text and do not want YAML to infer types automatically.
- **Strings with a colon followed by a space, or `#`:** `"message: hello #1"`.
- **Special characters at the start of a string:** `[`, `{`, `*`, `&`, `!`, `#`, `@`, and certain other control characters that have special roles in YAML.

Small example:

~~~yaml
environment:
  APP_LABEL: "compose: integration #2"
  ENABLE_CACHE: "false"
  RETRY_LIMIT: "03"
~~~

Here all three values are **strings passed into the container**. Even though `ENABLE_CACHE` looks like a boolean and `RETRY_LIMIT` looks like a number, they remain strings as far as the process receiving environment variables is concerned; the application must parse them per its own conventions.

### Single Quotes, Double Quotes, and Special Characters

- Double quotes (`"..."`) allow YAML escape sequences, e.g., `"\n"` represents a newline character.
- Single quotes (`'...'`) treat almost all characters literally; to include a single quote inside, write two consecutive single quotes, e.g., `'It''s ready'`.
- Without quotes, YAML may infer types automatically; strings containing `: ` or ` #` can also be misinterpreted structurally or as comments.

Example where quotes matter:

~~~yaml
labels:
  "app.example.message": "Service: ready #1"
  "app.example.flag": "true"
~~~

**Regarding Compose variable interpolation:** `${NAME}` is Compose syntax, not a YAML data type syntax. Compose interpolates unquoted or double-quoted YAML values; single quotes act as literal strings with respect to interpolation. When wanting interpolation to choose a host port, use:

~~~yaml
ports:
  - "127.0.0.1:${WEB_PORT:-8080}:80"
~~~

If `WEB_PORT` is unset or empty, the default value after `:-` is used. You can set `WEB_PORT=8081` in an `.env` file in the project directory or pass it via the execution environment. Remember that `.env` serves **Compose interpolation**, and does not automatically inject all variables into containers.

To pass a `$` sign to the shell *inside the container* instead of letting Compose interpolate it from the host, write `$$` in the string. This is especially useful for healthchecks:

~~~yaml
healthcheck:
  test: ["CMD-SHELL", "echo \"$$HOME\""]
~~~

This snippet illustrates escaping syntax; a real healthcheck needs a probe that reflects application health, not just printing an environment variable.

### Multi-line Strings: `|` and `>`

YAML provides **block scalars** for long messages or commands:

~~~yaml
labels:
  "app.example.description": |-
    Stack for development.
    Password is read from a secret file.
  "app.example.summary": >-
    Stack for
    integration testing.
~~~

`|-` preserves newlines **between lines** while stripping the trailing newline; `>-` folds most newlines into spaces and also strips the trailing newline. Both values are strings, but **their contents are not identical**. For long command strings, be careful with YAML line folding and how Compose handles `command`; if there are many arguments, an exec-form list is usually easier to inspect.

## 3. Number: Using Numbers Only Where Numbers Are Actually Expected

In YAML, `5` is an integer and `0.5` is a floating-point number. However, numeric characters **do not always mean a Compose field expects a number**:

~~~yaml
healthcheck:
  retries: 5          # integer
  interval: 5s        # duration string
  timeout: "3s"       # still a duration string

ports:
  - "8080:80"         # short-syntax port string
~~~

Comparison:

| Compose property | Expected type | Correct | Error-prone |
| --- | --- | --- | --- |
| `healthcheck.retries` | Integer | `retries: 5` | `retries: "five"` |
| `healthcheck.interval` | Duration string | `interval: 5s` | `interval: 5` |
| `ports` short syntax | List of strings | `- "8080:80"` | `- 8080:80` unquoted |
| `ports` long syntax, `target` | Integer | `target: 80` | `target: "eighty"` |
| `ports` long syntax, `published` | String | `published: "8080"` | `published: true` |
| `environment.APP_PORT` | String passed to process | `APP_PORT: "5432"` | Relying on parser treating `5432` as integer |

Two ways of writing **a published port** with equivalent intent but different structure:

~~~yaml
# Short syntax: list of strings
ports:
  - "127.0.0.1:8080:80"
~~~

~~~yaml
# Long syntax: list of mappings
ports:
  - target: 80
    published: "8080"
    host_ip: "127.0.0.1"
    protocol: tcp
~~~

In the long syntax, `target` is the container port (integer), `published` is the host port (string value per Compose specification), `host_ip` is a string, and `protocol` is also a string. You cannot apply a single rule like “every port number is an integer”; the **field position** determines the required type.

Other numeric fields you may encounter include `deploy.replicas` (integer replica count) and `cpus` (numeric CPU limit). Check the schema and actual runtime behavior for those fields; YAML does not know Docker Engine resource limits on its own.

### Do Not Use Pseudo-JSON Numbers for Meaningful Strings

Suppose an application expects code `0007`; that string cannot be preserved accurately if written as `0007` and left to the parser's type inference. Write:

~~~yaml
environment:
  CUSTOMER_CODE: "0007"
  MAX_RETRIES: "5"
~~~

The application reads `MAX_RETRIES` as the string `"5"` and parses it into an integer if needed. YAML is not where application environment variable parsing logic is decided.

## 4. Boolean: `true`/`false` vs. `"true"`/`"false"`

Booleans are logical values. Write them in lowercase, **unquoted**, in Compose fields expecting booleans:

~~~yaml
services:
  worker:
    image: busybox:1.36
    init: true
    tty: false
    command: ["sh", "-c", "echo 'Worker started'; sleep 3600"]
~~~

`init: true` and `tty: false` in the example above are booleans. Meanwhile:

~~~yaml
environment:
  ENABLE_CACHE: "true"
  FEATURE_X: "false"
~~~

`ENABLE_CACHE` and `FEATURE_X` are strings passed into the container environment. A common mistake is writing `environment: {ENABLE_CACHE: true}` and expecting every tool/Compose version to accept it and pass the exact string `"true"`. Compose recommends **quoting booleans inside `environment` mappings** to prevent YAML parsers from converting them into logical types; environment variables are inherently text.

Some scalars like `yes`, `no`, `on`, or `off` may be classified differently depending on the YAML parser and YAML rule version. In Compose, when you want a boolean, write `true`/`false` explicitly; when you want a string, use quotes: `"yes"`, `"on"`. Do not rely on shorthand type inference.

### `null`, Empty, and Empty String Are Different

~~~yaml
environment:
  EXPLICIT_EMPTY: ""
  VALUE_AS_TEXT: "null"
  RESOLVE_FROM_HOST:
~~~

- `EXPLICIT_EMPTY: ""` sets the environment variable to an **empty string**.
- `VALUE_AS_TEXT: "null"` sets the variable to the four characters `null`.
- `RESOLVE_FROM_HOST:` is a YAML `null` value, and Compose may look up a variable with the same name from the external environment; if no value is found, that variable is not set in the container.

This distinction matters when moving configurations between developer machines and CI: a null value is not equivalent to an empty password or the string `"null"`. For required variables, you can use Compose interpolation `${REQUIRED_VAR:?Must provide REQUIRED_VAR}` to fail fast when a value is missing or empty; do not write secrets directly into Compose files.

## 5. List: Declaring Multiple Elements of the Same Kind

Lists (sequences) use `-`. Compose uses lists extensively: port mappings, volume mounts, network names, secrets, exec-form healthchecks, or short-form service dependencies.

~~~yaml
services:
  api:
    image: busybox:1.36
    command:
      - "sh"
      - "-c"
      - "echo ready && sleep 3600"
    networks:
      - backend
    secrets:
      - db_password
~~~

In the example, `command` is a **list of strings**; `networks` and `secrets` are also lists but carry specific meaning under the Compose schema. These lists are only valid when the corresponding networks/secrets are defined or used in the proper scope within the full configuration.

YAML also supports single-line (flow) lists:

~~~yaml
command: ["sh", "-c", "echo ready && sleep 3600"]
~~~

This has the exact same **YAML structural type** as the multi-line list above. Block form is convenient for long lists; single-line form is compact when there are only a few elements.

### List of Mappings

A list does not have to contain only strings. Long-syntax `ports` is a **list where each element is a mapping**:

~~~yaml
ports:
  - target: 80
    published: "8080"
    host_ip: "127.0.0.1"
    protocol: tcp
  - target: 443
    published: "8443"
    host_ip: "127.0.0.1"
    protocol: tcp
~~~

The two `-` markers start **two mapping objects**. The lines `published`, `host_ip`, and `protocol` are indented to belong to the current item. If you accidentally align `published` with `ports`, the document may be rejected by the parser or Compose may report an invalid field.

### When Does List Order Matter?

Lists represent ordered sequences in YAML, but **whether order is significant is determined by the specific Compose field**. For instance, the order of elements in exec-form `command` is the process argument order, which is critical. For `networks`, order in the list does not guarantee any startup sequence; to manage dependencies between services, use `depends_on` with an appropriate condition.

## 6. Mapping: Describing Objects and Properties

A mapping is a set of **key: value** pairs. Core Compose elements such as `services`, `volumes`, `networks`, and `secrets` are all mappings at the root level.

~~~yaml
services:
  web:
    image: nginx:alpine
  cache:
    image: redis:7-alpine

networks:
  internal: {}

volumes:
  cache_data: {}
~~~

Here:

- `services` is a mapping containing two keys `web` and `cache`; each key maps to a mapping describing a service.
- `networks` is a mapping with key `internal`; `{}` means an empty mapping, using default configuration supported by Compose.
- `volumes` is a mapping with key `cache_data`; writing `cache_data: {}` makes the intent to declare a volume clear.

A key should normally appear **only once within the same mapping**. The following example should not be used:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "8080:80"
    ports:
      - "8081:80"
~~~

The `ports` key is duplicated. Depending on the parser, this configuration produces an error or one value overwrites the other. Combine the items into a **single** `ports` list:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "8080:80"
      - "8081:80"
~~~

### Same Meaning, Two Alternative Structures: `environment`

Compose allows `environment` in **mapping form** or **list form**:

~~~yaml
# Mapping: keys are variable names, values are strings
environment:
  APP_ENV: "development"
  RETRY_COUNT: "3"
~~~

~~~yaml
# List: each element has the form KEY=VALUE
environment:
  - "APP_ENV=development"
  - "RETRY_COUNT=3"
~~~

Both ways pass these variables into the container. When a configuration has many variables and needs clean diffs in Git, mapping form is usually easier to read. **Do not use both forms simultaneously for the same field**. In list form, `=` separates name and value; elements should be quoted when they contain characters that could cause YAML ambiguity.

### `depends_on`: Short List and Detailed Mapping

~~~yaml
# Short syntax: list of service names
depends_on:
  - db
~~~

~~~yaml
# Long syntax: mapping service name -> condition
depends_on:
  db:
    condition: service_healthy
~~~

Short syntax establishes creation/startup ordering without automatically waiting for the database to become healthy. Long syntax with `condition: service_healthy` requires service `db` to have a healthcheck and waits for that condition when starting the dependent service. **The two forms differ in both YAML shape and Compose semantics**; do not replace a list with a mapping without understanding how conditions work.

## 7. Complete Compose Example: All Five Data Types Working Together

This example creates **PostgreSQL** and the **Adminer** web UI: the DB has a named volume to persist data, its password comes from a secret file, its healthcheck reports readiness, and Adminer waits for the DB to become healthy and publishes a loopback port. The main focus is recognizing **value types in an actually runnable file**.

Directory structure:

~~~text
yaml-types-lab/
├── compose.yaml
└── secrets/
    └── db_password.txt
~~~

Create `secrets/db_password.txt` with a strong, lab-only password on a single line. Do not commit this file to Git; ignore the `secrets/` directory in `.gitignore` and manage read permissions properly.

Contents of `compose.yaml`:

~~~yaml
name: yaml-types-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: "demo"
      POSTGRES_DB: "demo_db"
      POSTGRES_PASSWORD_FILE: "/run/secrets/db_password"
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U \"$$POSTGRES_USER\" -d \"$$POSTGRES_DB\""]
      interval: 5s
      timeout: 3s
      retries: 6
      start_period: 10s

  adminer:
    image: adminer:4
    init: true
    depends_on:
      db:
        condition: service_healthy
    environment:
      ADMINER_DEFAULT_SERVER: "db"
    ports:
      - "127.0.0.1:${ADMINER_PORT:-8080}:8080"
    networks:
      - backend

networks:
  backend: {}

volumes:
  db_data: {}

secrets:
  db_password:
    file: "./secrets/db_password.txt"
~~~

### Decoding the File's Structure and Types

| Expression in example | YAML type | Compose role |
| --- | --- | --- |
| `name: yaml-types-lab` | String | Project name, used to group resources. |
| `services`, `db`, `adminer` | Nested mappings | Service names and configuration for each service. |
| `image: postgres:16-alpine` | String | Image name/tag. |
| `POSTGRES_USER: "demo"` | Mapping with string value | Environment variable passed into DB. |
| `secrets: - db_password` | List of strings | DB service is granted the declared secret. |
| `volumes: - db_data:/...` | List of strings | Mounts named volume to DB data path. |
| `networks: - backend` | List of strings | Service joins the project network. |
| `healthcheck.test: ["CMD-SHELL", "..."]` | List of strings | Health check command, run via shell. |
| `healthcheck.retries: 6` | Integer | Failure retry count per healthcheck rules. |
| `interval: 5s` | Duration string | Check interval. |
| `init: true` | Boolean | Enables an init process inside the Adminer container. |
| `depends_on.db.condition` | Nested mapping + string | Waits for DB to be healthy before starting Adminer. |
| `ports: - "127.0.0.1:...:8080"` | List of strings | Publishes Adminer port to host loopback. |
| `backend: {}`, `db_data: {}` | Empty mapping | Creates network and named volume with default configuration. |
| `secrets.db_password.file` | String | Host path to secret file. |

With the definitions above, Adminer and DB share the `backend` network. Adminer uses hostname `db` to reach PostgreSQL's internal port `5432`; there is no need to expose the DB port to the host. DB stores data in a named volume, so recreating the container does not mean deleting data. The healthcheck checks whether PostgreSQL accepts connections; it does not yet guarantee schemas or business logic are ready.

**Notes on variables and data:** `${ADMINER_PORT:-8080}` is interpolated by Compose from an external variable or falls back to the default value. `$$POSTGRES_USER` in the healthcheck string defers the `$` so the container shell evaluates it. The PostgreSQL image's `POSTGRES_USER`, `POSTGRES_DB`, and initialization password variables mainly take effect when the data directory is empty; changing them after the volume is initialized does not automatically update old accounts/databases.

### Running and Observing Configuration

In the `yaml-types-lab` directory:

~~~bash
docker compose version
docker compose config -q
docker compose config
docker compose up -d --wait
docker compose ps
~~~

- `docker compose config -q` checks validity without printing the full configuration to stdout.
- `docker compose config` displays the model after interpolation and normalization, allowing you to inspect the final structure. It is not a DB connectivity test or business-logic test.
- `docker compose up -d --wait` creates/starts the stack and waits for running/healthy status where healthchecks apply. If your Compose version lacks `--wait`, use `up -d` and monitor via `ps` and `logs`.
- On the Docker host, visit **http://localhost:8080** if `ADMINER_PORT` has not been changed. In Adminer, choose PostgreSQL, server `db`, user `demo`, database `demo_db`, and the password from the secret file.

If you also configure secrets directly under `environment`, `config` may display those values in its output. Do not share output containing sensitive information. With the file-based secret in this example, Compose keeps the source path in the configuration rather than embedding the file's contents into YAML.

You can cross-check data types after Compose normalization with:

~~~bash
docker compose config --format json
~~~

JSON output is helpful for distinguishing `"true"` (string) from `true` (boolean), `6` (number), and `["..."]` (list); however, Compose may normalize certain fields from short syntax to long syntax, so **the output form does not necessarily match the input syntax**. Verify that values match your intent and schema rather than expecting every quote to remain intact.

When you want to clean up the lab while preserving data:

~~~bash
docker compose down
~~~

By default, this command removes project containers and networks while keeping named volumes. Only use `docker compose down --volumes` when intentionally deleting lab data and after confirming nothing needs to be kept.

## 8. Six Common Mistakes When Declaring YAML Types

### Mistake 1: Indentation Puts `ports` at the Wrong Level

~~~yaml
# Wrong: ports is a sibling of web, not inside web
services:
  web:
    image: nginx:alpine
  ports:
    - "8080:80"
~~~

If interpreted as a service named `ports`, Compose will report a missing/invalid service configuration. Correct:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "8080:80"
~~~

### Mistake 2: Using a Mapping Instead of a List When a Field Requires a List

~~~yaml
# Wrong: short-syntax ports requires a list
ports:
  "8080:80": true
~~~

Correct:

~~~yaml
ports:
  - "8080:80"
~~~

If you want to declare ports using detailed mappings, each mapping must be an **element of a list**, as shown in the long-syntax `ports` example in section 3.

### Mistake 3: Using Booleans/Numbers Directly Inside `environment`

~~~yaml
# Error-prone type handling, depends on parser/validator
environment:
  FEATURE_X: false
  RETRY_COUNT: 3
~~~

Should be written as:

~~~yaml
environment:
  FEATURE_X: "false"
  RETRY_COUNT: "3"
~~~

When passing environment variables to a process, values represent text. Quoting prevents discrepancies caused by YAML auto-casting. Conversely, the Compose `init` field works the opposite way: `init: true` is a boolean in the right place and does not need quotes.

### Mistake 4: Writing Duration and Retry Count with Wrong Types

~~~yaml
# Wrong types in healthcheck
healthcheck:
  retries: "three"
  interval: 5
~~~

Correct:

~~~yaml
healthcheck:
  test: ["CMD", "true"]
  retries: 3
  interval: 5s
~~~

In the corrected example, `test: ["CMD", "true"]` only illustrates the list type; it always returns success and **is not a real application healthcheck**. When deploying, replace it with a meaningful health check.

### Mistake 5: Confusing Strings Containing `:` or `#` with YAML Syntax

~~~yaml
# Likely to be misparsed; colon followed by whitespace
environment:
  MESSAGE: Service: ready
~~~

Fix by quoting:

~~~yaml
environment:
  MESSAGE: "Service: ready #1"
~~~

### Mistake 6: Repeating a Key Assuming a Mapping Can Hold Multiple Values with the Same Name

~~~yaml
# Wrong: ports is repeated in the same mapping
services:
  web:
    image: nginx:alpine
    ports:
      - "8080:80"
    ports:
      - "8081:80"
~~~

Fix by combining multiple items into **one** list:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "8080:80"
      - "8081:80"
~~~

Depending on the parser version, duplicate keys may produce an error or the later value may overwrite the earlier one. Do not rely on either behavior when authoring Compose files.

## 9. Checklist for Verifying YAML Types Before Operating

When reviewing a `compose.yaml` change, follow this sequence:

1. **Verify structure:** root fields like `services`, `networks`, `volumes`, and `secrets` align at the same level; service properties sit under the proper service name; indentation uses spaces.
2. **Verify types:** short-syntax `ports` is a list of strings; `healthcheck.retries` is an integer; `init` is a boolean; mapping-form `environment`/`labels` have string values; nested configuration fields are mappings.
3. **Verify strings prone to type inference:** quote port mappings, numeric/boolean-looking env values, codes with leading zeros, and messages containing `: ` or ` #`.
4. **Verify interpolation:** check `${NAME}` variables, defaults, and places requiring `$$` escaping for the container shell. Do not confuse Compose interpolation with environment variables already passed to the application.
5. **Validate via CLI:** run `docker compose config -q` to catch errors, then `docker compose config` to inspect the interpolated configuration; only run `up` when the model matches your intent.
6. **Observe at runtime:** after `up -d`, use `docker compose ps` and `docker compose logs`. Valid YAML does not prove an image starts successfully or that the application can connect to dependencies.

| If you see | Ask |
| --- | --- |
| `mapping values are not allowed` or parsing error | Is there an unquoted `: ` value or wrong indentation? |
| Invalid `boolean`/`number` type error | Does the current field expect a string or a boolean/number under the Compose schema? |
| Disallowed field error (`additional property`) | Is a key placed at the wrong level or misspelled? |
| `ports` renders incorrectly in `config` | Did you quote port strings, interpolate variables properly, and use valid short/long syntax? |
| Application treats `"false"` as enabled | How is the application parsing env strings? YAML only guarantees input values, not application logic. |
| File is syntactically valid but service fails to start | Check image, secrets, volumes, logs, and healthcheck; this is a runtime issue beyond YAML syntax. |

## 10. Practice Exercises

**Exercise 1 – Type Classification:** For each of the following fields, state the YAML type and the expected Compose type: `init: true`, `retries: 5`, `interval: 5s`, `ports: ["8080:80"]`, `networks: ["backend"]`, `environment: {MODE: "prod"}`, and `backend: {}`. Explain why `"5"` and `5` differ.

**Exercise 2 – Fixing an Invalid Configuration:** Turn the following configuration into a valid `compose.yaml`, preserving the intent to publish port `8080` and pass `ENABLE_LOGGING` as the string `"false"`:

~~~yaml
services:
  web:
    image: nginx:alpine
    environment:
      ENABLE_LOGGING: false
    ports:
      "8080:80": true
~~~

Hint: fix the env value and change `ports` to a list of strings. Use `docker compose config -q` to verify.

**Exercise 3 – Converting Forms:** Rewrite these two structures without changing intent: `environment` from a mapping to a `KEY=VALUE` list; `ports` from short syntax `- "127.0.0.1:8080:80"` to long syntax with `target`, `published`, `host_ip`, and `protocol`. Identify the exact type of every value.

**Exercise 4 – Interpolation:** Set `ADMINER_PORT=8081` in `.env` next to the sample Compose file in section 7. Run `docker compose config` and observe the changed host port. Explain the difference between `${ADMINER_PORT:-8080}` and `$$POSTGRES_USER` in the healthcheck.

**Exercise 5 – Valid Types, Yet the System Still Fails:** Suppose `docker compose config -q` succeeds, but the DB does not become healthy. Name at least three things to inspect at runtime (e.g., logs, secret path, volume, `pg_isready` output) and explain why a YAML validator cannot replace connectivity testing.

**Self-evaluation:** You have mastered this lesson when you can accurately identify strings/numbers/booleans/lists/mappings in Compose; distinguish fields expecting numbers from fields expecting digit strings; write lists and mappings cleanly in both Compose-supported forms; handle interpolation and quotes; and validate configurations with `docker compose config` before running a stack.

## Key Takeaways

YAML provides **structure and data types**, while Docker Compose defines the **meaning of each field**. A short-syntax port mapping is a string inside a list; `healthcheck.retries` is an integer; `init` is a boolean; `environment` should use string values; `services`, `networks`, `volumes`, and `secrets` are mappings, and mappings can also appear inside lists such as long-syntax `ports`. Quote values vulnerable to type inference, indent consistently, and verify with `docker compose config`. This is the foundation for building reproducible multi-container stacks and reducing configuration errors during development or integration testing.
