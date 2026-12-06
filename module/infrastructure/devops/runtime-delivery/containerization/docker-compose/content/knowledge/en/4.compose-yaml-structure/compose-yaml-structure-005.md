# Understanding the Impact of Indentation, Quotes, and Special Characters in Compose YAML

> **Chapter:** Compose YAML Structure  
> **Scope:** Docker Compose V2 — declaring multiple services, networks, volumes, environment variables, and healthchecks in `compose.yaml`.

Docker Compose uses YAML to describe the desired state of a multi-container stack. YAML is concise, yet **whitespace, quotes, and certain characters carry syntactic meaning**. Being off by two spaces, omitting quotes around a value containing `: `, or misplacing `$` can cause the file to fail parsing, parse yet be rejected by Compose, or be valid yet deliver a different value than intended to the container.

This lesson moves from basic YAML syntax to real-world cases in `services`, `ports`, `environment`, `volumes`, `healthcheck`, `command`, and Compose interpolation. By the end of the lesson, you will be able to verify a Compose configuration yourself before running a development or integration-testing stack.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Read **mapping**, **sequence/list**, and **scalar** structures, using indentation to determine whether a field belongs to a service or the root level.
2. Distinguish **syntactically valid YAML** from a **schema-valid Compose model** and **correctly behaving runtime applications**.
3. Know when to wrap values in single quotes, double quotes, or leave them unquoted; preserve literal strings such as `"false"`, `"01"`, host ports, and URLs.
4. Handle `:`, `#`, `$`, backslashes, brackets, asterisks, and multi-line strings without altering the intended meaning of the configuration.
5. Inspect the interpolated configuration with `docker compose config`, then verify runtime behavior and troubleshoot errors at the proper layer.

**Prerequisites:** Docker Compose V2 available to run `docker compose ...` commands. The `docker compose config` steps mainly read and validate configuration without running containers; trying `docker compose up` at the end requires a running daemon and image pull access.

## 2. Three Layers of Interpretation: YAML → Compose → Program Inside the Container

Suppose a file contains:

```yaml
services:
  app:
    image: alpine:3.20
    environment:
      MODE: "false"
    command: ["sh", "-c", "echo \"$$MODE\""]
```

Interpretation happens across three layers:

1. **The YAML parser** reads whitespace, mappings, lists, and strings. It recognizes `MODE` as having the string value `false`; `\"` inside a YAML double-quoted scalar is unescaped into a literal double-quote character.
2. **Compose** validates keys such as `services`, `image`, `environment`, and `command`, and processes variable interpolation in **values**. In the example, `$$` preserves a single `$` character so the program running inside the container can use it.
3. **The program inside the container** processes the command arguments. With `sh -c`, the container shell expands `$MODE` at runtime and prints `false`. Without a shell, how `$`, quotes, and whitespace are handled may differ.

```text
compose.yaml text
    |
    +--> YAML parser          : reads structure, value types, escapes
    |
    +--> Docker Compose       : interpolates, validates schema, builds service model
    |
    +--> Docker daemon        : creates networks, volumes, containers...
    |
    +--> Program / shell      : processes command and environment variables at runtime
```

**Practical rule:** When an error occurs, identify which layer it belongs to before editing the file. `docker compose config` checks the first two layers; `docker compose up` and `logs` are needed to evaluate actual runtime behavior.

## 3. Indentation Determines Parent–Child Relationships

### 3.1. Mappings, Lists, and Scalars

The three primary building blocks of YAML:

| Type | Indicator | Example in Compose |
|---|---|---|
| **Mapping** (key/value object) | `key: value` | `services:`, `web:`, `image: nginx:alpine` |
| **Sequence/list** | Lines starting with `-` or `[...]` form | `ports`, `networks` attached to a service, `command` argument list |
| **Scalar** (single value) | String, number, boolean, or null | `"18080:80"`, `3`, `true` |

Syntactically valid Compose example:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18080:80"
    environment:
      APP_MODE: "development"
    networks:
      - internal

networks:
  internal: {}
```

- `services` and `networks` are **two keys at the same root level**.
- `web` is a service name nested inside `services`.
- `image`, `ports`, `environment`, and `networks` belong to service `web`.
- `- "127.0.0.1:18080:80"` is an **element of the `ports` list**, not a new key.
- `internal: {}` declares a network named `internal` at the root level; `networks: - internal` inside `web` specifies that the service joins that network.

There are no block-closing braces like in programming languages. **Indentation depth itself defines structural boundaries.**

### 3.2. Use Spaces, Never Tabs, for Indentation

Standardizing on **2 spaces per level** aids readability, though YAML does not mandate exactly two spaces; what must remain consistent is indentation depth. Tabs **must not be used for YAML indentation**.

Wrong (`⇥` represents a tab):

```text
services:
⇥web:
⇥⇥image: nginx:alpine
```

Correct:

```yaml
services:
  web:
    image: nginx:alpine
```

Enable visible whitespace in your editor when encountering puzzling parser errors. Never use tabs to align keys or list items, even if they appear visually aligned in your editor.

### 3.3. Wrong Indentation Can Completely Change Meaning

**Wrong — `ports` becomes another service**:

```yaml
services:
  web:
    image: nginx:alpine
  ports:
    - "18080:80"
```

YAML parses `ports` as a **key inside `services`**, at the same level as `web`. Compose cannot understand a service named `ports` whose value is a list. A single indentation mistake turned a service property into a schema-invalid entry.

**Correct — `ports` belongs to `web`**:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "18080:80"
```

**Wrong — `ports` value is not a list**:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      "18080:80"
```

This is an example that **may be valid at the YAML layer** (a string value) yet fails the data type Compose expects for `ports`: a list or corresponding structure. Simply seeing “YAML parsed” is not enough to conclude Compose can run it.

### 3.4. `-` Belongs to Lists, Not Key Names

Two structurally equivalent list forms:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "18080:80"
      - "18443:443"
```

```yaml
services:
  web:
    image: nginx:alpine
    ports: ["18080:80", "18443:443"]
```

The multi-line form is easy to review and comment on; `[...]` works well for short lists. Commas and square brackets in flow form carry syntactic meaning, whereas block lists require `-` on each item. For complex entries (mappings inside a list), use block form:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - target: 80
        published: "18080"
        host_ip: "127.0.0.1"
        protocol: tcp
```

`target`, `published`, `host_ip`, and `protocol` all belong to **one mapping element** inside the `ports` list. Accidentally indenting `published` as a new element changes the data type and causes an error.

### 3.5. Root Level Differs from Service Level

Persistent volumes require declarations in two separate places:

```yaml
services:
  database:
    image: postgres:16
    volumes:
      - db_data:/var/lib/postgresql/data
    # Authentication/database initialization configuration is required for real use.

volumes:
  db_data: {}
```

`volumes` **inside a service** is a mount list. `volumes` **at the root level** declares a shared volume whose lifecycle is independent of any single container. The same applies to `networks`. Do not mistakenly place top-level `volumes`/`networks` inside `services.database`.

## 4. Quotes Change How YAML Reads Values

YAML has three ways to write string scalars: **unquoted** (plain), **single-quoted** (`'...'`), and **double-quoted** (`"..."`).

| Style | When appropriate | Key points to remember |
|---|---|---|
| `image: nginx:alpine` | Simple values without syntactic characters | The `:` in `nginx:alpine` is not followed by a space, so it is usually valid. |
| `APP_MODE: 'dev: local'` | Keeping literals without needing `\n` escapes | Inside YAML single quotes, write `''` to represent a single `'`. |
| `MESSAGE: "line1\nline2"` | Needing YAML escapes such as `\n`, `\"`, `\\` | YAML converts `\n` into an **actual newline character**, not the two characters `\` and `n`. |

Comparison example:

```yaml
services:
  demo:
    image: alpine:3.20
    environment:
      A: 'It''s ready'
      B: "It\nworks"
      C: 'It\nworks'
      D: "value: with a colon"
      E: "tag #1"
```

- `A` becomes the string `It's ready`.
- `B` contains a real newline between `It` and `works`.
- `C` keeps the two literal characters `\` and `n`.
- `D` and `E` use quotes to prevent `: ` or `#` from being interpreted as syntax in certain positions.

### 4.1. Why Quote Booleans, Numbers, and Ports?

Compose expects many fields to be **strings**, especially environment variable values:

```yaml
services:
  app:
    image: alpine:3.20
    environment:
      ENABLE_FEATURE: "false"
      RETRY_CODE: "007"
      SWITCH: "off"
    ports:
      - "127.0.0.1:18080:80"
```

Quoting `"false"` preserves the intent of a **string** instead of a YAML boolean; `"007"` preserves leading zeros; `"off"` avoids boolean interpretation across different YAML parsers or linters. Short-syntax `ports` should always be quoted so behavior does not depend on how a parser interprets strings with numbers and colons.

Distinguish:

```yaml
services:
  app:
    image: alpine:3.20
    stdin_open: true
    tty: true
    environment:
      DEBUG: "true"
```

`stdin_open` and `tty` are Compose fields expecting **booleans**, so they use unquoted `true`. `DEBUG` is an **environment variable inside the container**, whose value is passed as a string, so it should be written `"true"`. Simply quoting every scalar is not always right: check **the data type Compose specifies for each field**.

### 4.2. YAML Quotes Are Not Shell Quotes

Consider:

```yaml
services:
  app:
    image: alpine:3.20
    command:
      - sh
      - -c
      - 'echo "Hello: YAML and shell"'
```

The outer `'...'` quotes are **YAML** syntax; they are stripped when building the command string. The inner `"..."` quotes are literal characters in the argument passed to `sh -c`, so the **shell** reads them at runtime. If you use a list-form `command` without invoking `sh -c`, do not expect shell operators such as `&&`, `|`, or variable expansion to work automatically.

> **What to avoid:** Trying to fix shell errors by adding YAML quotes without first checking whether `command` is passed as an argument list or executed through a shell.

### 4.3. Path Strings Containing `\`

Inside **YAML double-quoted** strings, `\` begins an escape sequence; many invalid combinations cause parser errors. For example, a Windows path written `"C:\project\data"` can contain unintended or invalid escapes. To preserve backslashes literally, use single quotes `'C:\project\data'` or escape each backslash `"C:\\project\\data"`; whenever possible, prefer `/` or long-syntax mounts suited to your platform.

In Linux/WSL and cross-platform examples, long-syntax bind mounts are often easier to inspect:

```yaml
services:
  web:
    image: nginx:alpine
    volumes:
      - type: bind
        source: ./html
        target: /usr/share/nginx/html
```

The `./html` directory must exist and contain appropriate content if used to replace the default web root. This snippet illustrates path representation; note that a bind mount shadows any pre-existing content at the target path inside the image.

## 5. Special Characters That Frequently Cause Errors

| Character/form | When it has syntactic meaning | Safe usage |
|---|---|---|
| `:` | Separates key and value; `: ` inside a plain scalar can confuse YAML | Quote strings like `"http: ready"`; for URLs without a space after `:`, plain may work, though quoting remains clearer |
| `#` | Starts a comment when positioned after appropriate separation (e.g., after whitespace) | Quote `"phase #1"` if `#` is content |
| `-` | Starts a list item when followed by whitespace in the proper position | Indent `- "18080:80"` properly; do not confuse with subtraction |
| `[ ]`, `{ }`, comma | Inline list/map syntax (flow collection) | Quote strings if meant as literal text; `{}` means an empty mapping |
| `&name`, `*name` | Creates YAML anchors and aliases | Quote `"*name"` if meant literally; use anchors when reuse is genuinely needed |
| `!` | Used in YAML tag syntax; Compose also has special tags in merge contexts | Quote literals like `"!important"` |
| Pipe (&#124;), `>` | Opens multi-line scalars | See below for how they preserve/fold newlines |
| `$`, `${VAR}` | Docker Compose interpolation, not core YAML syntax | Use proper Compose syntax and `$$` when preserving a literal `$` |
| `\` | Escape inside YAML double-quoted scalars | Use `\\` or single quotes to keep literal backslashes |

### 5.1. `:` and `#` Inside Values

Compare:

```yaml
services:
  app:
    image: alpine:3.20
    environment:
      URL: "http://api:8080/v1/items"
      NOTE: "Status: testing"
      TAG: "release #5"
      PASSWORD_HINT: "abc#def"
```

With the plain scalar `NOTE: Status: testing`, `: ` can cause YAML to misread the line. With `TAG: release #5`, everything after `#` can turn into a comment so the actual value becomes only `release`. `PASSWORD_HINT` illustrates plain text, **not a place to store real secrets**; real passwords/tokens should never be hardcoded in `compose.yaml`.

### 5.2. Using `|` and `>` for Multi-line Strings

```yaml
services:
  app:
    image: alpine:3.20
    environment:
      BANNER: |
        First line
        Second line
      SUMMARY: >-
        This line will be
        folded into one sentence.
```

- `|` **preserves** newlines between lines; by default it includes a trailing newline (default chomping).
- `>` **folds** single newlines between ordinary text lines into spaces; blank lines and extra indentation follow specific rules.
- The `-` suffix in `>-` **strips** the trailing newline from the string.

Multi-line strings are useful for scripts, messages, and configuration variables, but pay attention to how trailing/embedded newlines affect how the application reads the value. `|` and `>` are purely YAML mechanisms and do not automatically turn content into a shell script.

### 5.3. Anchors (`&`) and Aliases (`*`) for Reuse

```yaml
x-common-env: &common-env
  LOG_LEVEL: "info"
  APP_MODE: "dev"

services:
  api:
    image: alpine:3.20
    environment: *common-env
    command: ["sh", "-c", "env"]

  worker:
    image: alpine:3.20
    environment: *common-env
    command: ["sh", "-c", "env"]
```

`&common-env` defines an anchor for a mapping; `*common-env` references that mapping. `x-common-env` is an extension field used to store reusable configuration and does not create a container. Anchors reduce duplication across services, but also cause a change in one place to affect multiple places; review the expanded values using `docker compose config`.

**Specifically:** unquoted `*common-env` is a **YAML alias**, whereas `"*common-env"` is a literal text string. When using anchors with merge maps (`<<: *name`), clearly distinguish merging a mapping from overriding a key; do not assume nested lists will be concatenated.

## 6. `$`, Environment Variables, and When Interpolation Happens

Compose supports expressions that resolve variable values before creating containers:

| Expression in `compose.yaml` | Meaning |
|---|---|
| `${HTTP_PORT}` | Uses `HTTP_PORT`; if unset, Compose typically warns and substitutes an empty string |
| `${HTTP_PORT:-18080}` | Uses `18080` if the variable is **unset or empty** |
| `${HTTP_PORT-18080}` | Uses `18080` if the variable is **unset**; if set to empty, it stays empty |
| `${DB_PASSWORD:?Need DB_PASSWORD}` | Fails with an error if the variable is unset or empty; helpful for catching missing config before running |
| `$$` | Preserves a literal `$` character so Compose does not interpolate it at this stage |

Example:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:${HTTP_PORT:-18080}:80"
    environment:
      APP_MODE: "${APP_MODE:-development}"
```

If `HTTP_PORT` is not provided, Compose uses host port `18080`. You can set the variable for a command run (Bash):

```bash
HTTP_PORT=18081 docker compose config
```

PowerShell:

```powershell
$env:HTTP_PORT = "18081"
docker compose config
```

Variables are read when Compose **resolves the configuration file**; this process is not equivalent to automatically exposing variables inside containers. In the example above, `APP_MODE` is declared inside `environment`, so the container receives the resolved value.

### 6.1. Compose Variables and Container Shell Variables Are Two Separate Stages

To let the shell **inside the container** read `$TARGET` at runtime, write `$$TARGET` in the Compose file:

```yaml
services:
  demo:
    image: alpine:3.20
    environment:
      TARGET: "container"
    command:
      - sh
      - -c
      - 'echo "Target: $$TARGET"'
```

Value flow:

```text
YAML scalar:          echo "Target: $$TARGET"
Compose processes:    echo "Target: $TARGET"
sh inside container:  expands $TARGET to "container"
Output:               Target: container
```

Do not treat single quotes **in YAML** as a reliable way to shield `$` from Compose. When your goal is to preserve `$` for the container to process later, use Compose's `$$` escape syntax. Single/double quotes also have their own rules inside **`.env` files**, and `.env` and `compose.yaml` are two distinct formats/contexts to keep separate.

### 6.2. Do Not Confuse `.env`, `env_file`, and `environment`

- An `.env` file next to the project can supply **values for interpolation** when Compose reads `compose.yaml` (depending on invocation and `--env-file`).
- `env_file:` inside a service supplies environment variables **to the container** from a specified file.
- `environment:` directly declares a service's environment variables; its values can use interpolation before the container is created.

Variables provided by the shell, `.env`, and `--env-file` follow specific precedence rules depending on how Compose is invoked. When output differs from expectations, inspect the actual environment the CLI uses and the [interpolation rules in the Compose documentation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/).

Do not commit real tokens/passwords in `compose.yaml` or public `.env` files. Compose secrets are for delivering sensitive data to containers at runtime; credentials for pulling images from registries belong to a separate registry authentication mechanism.

### 6.3. Interpolation Mainly Applies to Values, Not Dynamic Key Names

In the following mapping, `${LABEL_KEY}` is a **key**, so do not expect interpolation to behave the same as for values:

```yaml
services:
  web:
    image: nginx:alpine
    labels:
      ${LABEL_KEY}: "web"
```

When you need to interpolate the label name, use the `key=value` list syntax:

```yaml
services:
  web:
    image: nginx:alpine
    labels:
      - "${LABEL_KEY:-org.example.role}=web"
```

This also relates to the list form of `environment` (`- KEY=value`). When a variable represents a **key name**, check which forms Docker Compose supports for interpolation rather than merely adding quotes.

## 7. A Complete Compose File for Hands-On Practice

Create a separate practice directory and save the following content into `compose.yaml`. This is a single-service Nginx stack for observing YAML structure, ports, environment variables, networks, volumes, and healthchecks; real-world multi-service setups follow the exact same indentation rules.

```yaml
name: yaml-structure-lab

services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:${HTTP_PORT:-18088}:80"
    environment:
      APP_MODE: "development"
      FEATURE_ENABLED: "false"
      BANNER: "Hello: #Compose"
    networks:
      - internal
    volumes:
      - type: volume
        source: nginx_cache
        target: /var/cache/nginx
    healthcheck:
      test:
        - CMD-SHELL
        - 'wget -q -O /dev/null http://127.0.0.1/ || exit 1'
      interval: 10s
      timeout: 3s
      retries: 3

networks:
  internal: {}

volumes:
  nginx_cache: {}
```

**Why does this example mix multiple forms?**

- `name`, `services`, `networks`, and `volumes` are all at the root level.
- `ports` is a list; the `IP:host:container` string is double-quoted and includes default interpolation for the host port.
- `APP_MODE`, `FEATURE_ENABLED`, and `BANNER` values are strings. `: ` and `#` inside `BANNER` do not turn it into a mapping or comment.
- `volumes` inside the service uses **long syntax** (mappings nested inside a list), while `volumes` at the root declares the named volume.
- `healthcheck.test` is a list: the first element `CMD-SHELL` runs the command through a shell; the test string uses YAML single quotes to keep it literal and contains no `$VAR` expressions needing interpolation.

### 7.1. Validate Structure Before Starting

In the directory containing the file:

```bash
docker compose config --quiet
docker compose config
docker compose config --services
```

| Command | What it verifies |
|---|---|
| `docker compose config --quiet` | Validates/normalizes configuration without printing the entire model on success; helpful for catching YAML and Compose schema errors |
| `docker compose config` | Shows the parsed, interpolated, and normalized model; inspect indentation levels, ports, environment, networks, and volumes |
| `docker compose config --services` | Lists the service names recognized by Compose; this example has only `web` |

Do not post the full `docker compose config` output onto public tickets if the file contains environment variables holding secrets; the output can reveal values after interpolation.

If you want to inspect the input variables used for interpolation, run `docker compose config --environment` on a **secret-free** configuration, or inspect your shell environment directly. In real projects, check variable names, sources, and access permissions before printing sensitive values.

### 7.2. Test Run and Observe Results

```bash
docker compose up -d
docker compose ps
docker compose port web 80
```

On Linux/macOS:

```bash
curl -I http://127.0.0.1:18088
```

On Windows PowerShell:

```powershell
curl.exe -I http://127.0.0.1:18088
```

If you set `HTTP_PORT` in your environment, replace `18088` with the actual port shown by `docker compose port web 80`. `curl` is expected to receive an HTTP response from Nginx. Check status and healthcheck details:

```bash
docker compose ps
docker compose logs --tail=50 web
```

After the exercise:

```bash
docker compose down
```

This command stops and removes containers and networks created by the project, **preserving named volumes by default**. `nginx_cache` is only an illustrative volume; for projects with databases, be especially careful before running commands with `--volumes`.

## 8. Diagnosing Three Easily Confused Error Types

### Type 1: YAML Syntax Errors

For example, an opening quote without a closing quote:

```yaml
services:
  web:
    image: "nginx:alpine
```

The parser cannot build a data tree. Errors usually report a line/column near the mistake, though the root cause may be on an earlier line (such as a missing quote). Check quotes, whitespace, brackets, and block openings.

### Type 2: Valid YAML That Violates the Compose Schema

Example:

```yaml
services:
  web:
    image: nginx:alpine
    ports: "18080:80"
```

YAML can parse the `ports` value as a string scalar, but Compose expects a list. Fix to:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "18080:80"
```

Similarly, mistyping `service:` instead of `services:` can still be valid YAML yet fail to declare a stack matching the Compose schema.

### Type 3: Valid Compose That Misbehaves at Runtime

Example:

```yaml
services:
  api:
    image: alpine:3.20
    environment:
      DB_HOST: "localhost"
    command: ["sh", "-c", "echo starting"]
```

`localhost` **inside a container** refers only to that container. If the database runs in service `database` on the same Compose network, the application must connect to `database` at its **container port**, not `localhost` or a host port meant only for clients outside containers. Both YAML syntax and schema can be valid while operational parameters are wrong.

### Quick Lookup Table

| Symptom | Suspected layer | Next step |
|---|---|---|
| `yaml: line N: did not find expected key`, `found character that cannot start any token` | YAML | Check indentation, tabs, `:`, `#`, quotes; inspect the line before the reported error |
| `services.web.ports must be a list` or similar validation message | Compose schema | Check mapping/list types and field placement |
| `The "VAR" variable is not set`, port becomes empty string | Compose interpolation | Inspect `${VAR}`, `.env`/shell sources, set defaults or required-var checks |
| `port is already allocated` | Runtime/host | Host port conflict; inspect `docker ps` and listening ports |
| Container runs but app reads wrong variable value | Runtime/application | Inspect post-interpolation strings, container env, and how shell executes `command` |
| `network not found` or `undefined volume` | Compose model | Check root-level declarations and service reference lists |

## 9. Review Checklist When Editing `compose.yaml`

1. **Check indentation:** fields at the same level must align; `services`, `networks`, `volumes` at root; service properties under the service name.
2. **Check data types:** fields expecting lists must be lists; fields expecting mappings must be mappings. Quote **strings** containing `: `, `#`, easily misparsed leading symbols, and boolean/numeric-looking values meant to stay literal.
3. **Check special character meanings:** `${VAR}` is interpolated by Compose; `$$` produces a literal `$`; `'...'` and `"..."` handle backslashes differently; `&`/`*` are anchors/aliases.
4. **Check effective values after interpolation:** `docker compose config --quiet`, `docker compose config`; avoid exposing secrets.
5. **Run controlled tests:** `docker compose up -d`, `docker compose ps`, `docker compose logs`, healthchecks, and inter-service connectivity, then clean up resources properly.

### Self-Check

1. Why does placing `ports` at the same level as `web` under `services` change the meaning of the file?
2. Inside `environment`, when should you write `DEBUG: "false"` instead of `DEBUG: false`?
3. What value might `NOTE: release #2` pass into a container if unquoted? Why?
4. What is the difference between `'C:\new'` and `"C:\new"` under YAML rules?
5. Why do we usually write `$$HOME` in `compose.yaml` when we want the shell inside the container to expand `$HOME`?
6. If a file passes `docker compose config`, is it guaranteed to reach the database and function properly?

## References

- [Docker Compose — Compose file reference](https://docs.docker.com/reference/compose-file/)
- [Compose file — Services](https://docs.docker.com/reference/compose-file/services/)
- [Compose file — Networks](https://docs.docker.com/reference/compose-file/networks/)
- [Compose file — Volumes](https://docs.docker.com/reference/compose-file/volumes/)
- [Compose — Variable interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/)
- [Docker Compose — Interpolation specification](https://docs.docker.com/reference/compose-file/interpolation/)
- [Docker Compose CLI — config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [YAML Specification](https://yaml.org/spec/)

**Key points to remember:** Whitespace shapes the **YAML tree**; quotes control **scalar type and content**; special characters may be processed by **YAML, Compose, or the shell** at different stages. Always inspect the model produced by `docker compose config` before diagnosing container errors at runtime.
