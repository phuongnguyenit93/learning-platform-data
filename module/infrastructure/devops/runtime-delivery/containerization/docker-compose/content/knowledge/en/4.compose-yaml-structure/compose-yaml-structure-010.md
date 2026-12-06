# Compose YAML Structure

## Reading Schema Errors and Handling Unsupported Configuration Fields

Docker Compose lets you describe multi-container applications using one or more YAML files. When a key is misspelled, placed at the wrong level, given an invalid data type, or unsupported by your installed Compose version, the tool typically stops right at configuration parsing. Understanding whether **an error lies in YAML syntax, the Compose schema, or runtime execution** helps fix the true cause without arbitrarily altering other services.

In the **DEVOPS_DOCKER_COMPOSE** module, learners use Compose to declare and operate services, networks, volumes, environment variables, healthchecks, dependencies, and secrets, aiming for reproducible development or integration-testing stacks. This lesson establishes a workflow for validating configuration before running a stack, reading common error messages, and choosing fixes for **unsupported configuration fields**.

### 1. Learning Outcomes

After this lesson, you should be able to:

1. Read error messages and identify the **file**, **key**, **structural level**, and **error category**.
2. Distinguish unparseable YAML, Compose schema mismatches, broken resource references, and runtime errors.
3. Fix misspelled, misplaced, or mistyped configuration keys; understand service-level vs. top-level rules.
4. Handle unsupported properties caused by Compose version differences; understand the role of the Compose Specification and warnings about the **version** field.
5. Use **docker compose config** to verify the effective configuration before running **up**, **ps**, and **logs** to inspect a running system.
6. Apply this workflow in projects with multiple services, networks, volumes, healthchecks, environment variables, and secrets without losing data.

### 2. Identifying the Error Layer Before Fixing

Checking a Compose file can be viewed in four steps:

~~~mermaid
flowchart TD
    A["Read compose.yaml"] --> B{"Valid YAML syntax?"}
    B -- "No" --> C["Fix : / indentation / YAML structure"]
    B -- "Yes" --> D["Interpolate variables, merge Compose files"]
    D --> E{"Valid schema and config references?"}
    E -- "No" --> F["Fix key name, level, type, reference, or feature version"]
    E -- "Yes" --> G["docker compose config: valid"]
    G --> H["docker compose up"]
    H --> I{"Containers and app run properly?"}
    I -- "No" --> J["Inspect Engine, images, ports, healthchecks, ps/logs"]
    I -- "Yes" --> K["Stack operational"]
~~~

| Error layer | Common symptoms | Examples | Tools to diagnose |
|---|---|---|---|
| **YAML parser** | Reports line/column, unable to parse mapping or sequence | Missing **:**, bad indentation, duplicate keys | YAML editor; **docker compose config** |
| **Compose schema** | Messages like **Additional property ... is not allowed**, **unsupported config option**, **must be a ...** | **port** instead of **ports**; **environment** placed in wrong location | **docker compose config --quiet** |
| **Semantics / references** | Reports nonexistent service or network, conflicting definitions | Service references an undeclared network | **docker compose config**; check names in YAML |
| **Version support** | Option is valid in newer docs yet current CLI rejects it | Newly added field in the Compose Specification | **docker compose version**; check docs for matching version |
| **Runtime** | Config passes validation yet **up** fails or container goes **unhealthy** | Port already allocated, unable to pull image, process crashes | **docker compose ps**, **docker compose logs** |

**Note:** Exact error wording depends on the Docker Compose version and situation. Sample lines in this lesson are **illustrative patterns**, not verbatim messages across every machine. What matters is identifying the **key path**, **expected configuration type**, and **actual value**.

### 3. Safe Diagnostic Workflow

First, from the directory containing your Compose configuration:

~~~bash
docker compose version
docker compose config --quiet
docker compose config
~~~

- **docker compose version**: identifies which Compose plugin is being invoked.
- **docker compose config --quiet**: processes and validates the configuration, reporting only errors/warnings when needed; **does not launch containers**.
- **docker compose config**: shows the effective configuration after Compose reads files, merges configs, and interpolates environment variables.

When a project uses specific or multiple files, validate **the exact set of files used to run**:

~~~bash
docker compose -f compose.yaml config --quiet
docker compose -f compose.yaml -f compose.dev.yaml config --quiet
docker compose -f compose.yaml -f compose.dev.yaml config
~~~

The latter two commands only apply when the project **actually has** `compose.dev.yaml`; otherwise use the first. Additional files can override or extend earlier values, so a file that validates on its own may produce unexpected results when merged with another.

When machine-parseable output is needed, Compose v2 supports:

~~~bash
docker compose config --format json
~~~

**Do not share raw configuration output if it contains secrets or sensitive variables.** The effective configuration may include values from the environment or paths to secret files. Keep passwords, tokens, and secret content out of public bug reports.

For runtime errors, move on only after the configuration passes validation:

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=80
~~~

Valid syntax **does not** guarantee images can be pulled, host ports are free, containers can reach the database, or healthchecks succeed. These two stages use different troubleshooting tools.

### 4. Valid Reference Structure for Comparison

Suppose we want to validate a configuration with a web server and Redis sharing a network, with Redis data stored in a named volume. Create `compose.yaml` in your lab directory:

~~~yaml
name: schema-lab

services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8080:80"
    networks:
      - backend

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    networks:
      - backend
    volumes:
      - cache_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5

networks:
  backend:

volumes:
  cache_data:
~~~

Run:

~~~bash
docker compose config --quiet
docker compose config --services
~~~

When the file is valid, the first command prints no errors; the second lists **web** and **cache**.

Observe the **three key levels** in the example:

| Location | Examples | Meaning |
|---|---|---|
| **Root (top-level)** | **services**, **networks**, **volumes**, **name** | Defines the overall project and resource groups |
| **Under each service** | **services.web.image**, **services.cache.volumes** | Container-specific configuration for that service |
| **Under a service property** | **services.cache.healthcheck.test** | Specific parameters of that property |

The name **backend** at **networks.backend** declares the network resource. **services.web.networks** and **services.cache.networks** are **references** to that defined network. Likewise, **volumes.cache_data** declares the named volume; **services.cache.volumes** specifies where the volume mounts inside the container.

**Note on example intent:** Nginx does not call Redis yet; the two services illustrate how to declare proper structure and reference networks/volumes. An application actually using Redis would need a Redis client and the hostname **cache** configured over the shared network.

### 5. Error Group 1: Unparseable YAML

These errors occur **before** Compose schema evaluation. For example:

~~~yaml
services:
  web:
    image nginx:alpine
    ports:
      - "8080:80"
~~~

The line **image nginx:alpine** is missing a **:** after the key name. The parser may report **could not find expected ':'** or **mapping values are not allowed in this context** with line/column numbers. Fix to:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "8080:80"
~~~

A related mistake is misindenting **ports**:

~~~yaml
services:
  web:
    image: nginx:alpine
  ports:
    - "8080:80"
~~~

This snippet **may still be valid YAML** yet means **ports is a new service**, while Compose requires every service to be a configuration mapping. At this point the error becomes a **schema** error. Indent **ports** to align with **image** under **web**.

When reading YAML error messages, check in order: colons **:**, list dashes **-**, space count at each level, opening/closing quotes, and duplicate keys. YAML must use **spaces** for indentation, never tabs. Relying solely on the reported line number can mislead you: parsers often detect the error on the **line after** the missing character.

### 6. Error Group 2: Valid YAML Key That Does Not Belong to the Schema

A YAML file may pass the parser yet contain a key Compose does not recognize. Example typo:

~~~yaml
services:
  web:
    image: nginx:alpine
    port:
      - "8080:80"
~~~

The key **port** here is not a valid Compose service property. Depending on version, the message may look like:

~~~text
validating compose.yaml: services.web Additional property port is not allowed
~~~

The key parts to read are:

- **services.web**: the error is inside the definition of service **web**, not at the top level.
- **Additional property port**: the offending field is **port**.
- **is not allowed**: the schema does not permit this key at the current location.

Fix by changing **port** to **ports**:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "8080:80"
~~~

Similar common typos include:

| Mistyped | Correct key | Where does it belong? |
|---|---|---|
| **service** | **services** | Top-level |
| **port** | **ports** | Under service |
| **enviroment** | **environment** | Under service |
| **depend_on** | **depends_on** | Under service |
| **healthchecks** | **healthcheck** | Under service |
| **network** | **networks** | Top-level or under service, with corresponding structure |
| **volume** | **volumes** | Top-level or under service, with corresponding structure |

**Do not fix errors by creating a second similar key alongside the wrong one.** Match each property against the schema at the exact location it appears, fix the original key, and re-run **docker compose config --quiet**.

### 7. Error Group 3: Right Field Name at the Wrong Level

Example declaring a network definition inside a service:

~~~yaml
services:
  web:
    image: nginx:alpine
    networks:
      - backend
    backend: {}
~~~

The key **backend** sits directly under **services.web** and is not a valid service property. The **backend** network definition must go at the top level:

~~~yaml
services:
  web:
    image: nginx:alpine
    networks:
      - backend

networks:
  backend:
~~~

Distinguish:

- **networks** under **service**: list or mapping of networks the service should join.
- **networks** at **top-level**: where each network's configuration is declared (driver, external, name...).
- **volumes** under **service**: list or mapping of mounts (e.g., **cache_data:/data**).
- **volumes** at **top-level**: where named volumes are declared (driver, external, name...).

If a field is spelled right yet still triggers **Additional property ...**, inspect the **entire path leading to it**. The bug often lies in indentation or block placement rather than field spelling.

### 8. Error Group 4: Right Key with the Wrong Data Type

The schema defines the data type for every property: string, number, boolean, list, or mapping. For example:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports: "8080:80"
~~~

**ports** requires a **list**, not a single string. You may get an error like **services.web.ports must be a list** or another type validation error. Valid configuration:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "8080:80"
~~~

Another type error is misstructuring **environment**:

~~~yaml
services:
  web:
    image: nginx:alpine
    environment:
      - HTTP_PORT: 8080
~~~

When **environment** uses list form, each item is a **KEY=VALUE** string; when it uses mapping form, each variable is its own key. The wrong snippet above creates a **list containing a mapping**. Two valid forms:

~~~yaml
services:
  web:
    image: nginx:alpine
    environment:
      HTTP_PORT: "8080"
      LOG_LEVEL: debug
~~~

Or:

~~~yaml
services:
  web:
    image: nginx:alpine
    environment:
      - HTTP_PORT=8080
      - LOG_LEVEL=debug
~~~

Practical rule: when the value is a list, use **-** for elements; when it is a mapping, use **name: value**. Quote port values or boolean-like environment variables when you need to preserve them as strings, e.g., **HTTP_PORT: "8080"** or **FEATURE_ENABLED: "false"**.

### 9. Error Group 5: Valid Key Referencing the Wrong Resource

Example where `web` joins an undeclared network:

~~~yaml
services:
  web:
    image: nginx:alpine
    networks:
      - backned

networks:
  backend:
~~~

**backned** and **backend** are two different names. Compose may report that the service references an **undefined network**. This is neither a YAML parser error nor a schema error on the **networks** key name; it is a **reference** error.

Fix the value under the service:

~~~yaml
services:
  web:
    image: nginx:alpine
    networks:
      - backend

networks:
  backend:
~~~

With **depends_on**, a similar error occurs when a service references a nonexistent dependency:

~~~yaml
services:
  web:
    image: nginx:alpine
    depends_on:
      - databse
  database:
    image: postgres:16-alpine
~~~

Here **databse** is a typo for **database**. Fix the name inside **depends_on** instead of creating a new **databse** service. If using **depends_on** with **service_healthy**, the target service must have an appropriate healthcheck; an accepted configuration does not mean the dependency will automatically become ready at runtime.

For **volumes**, check the left-hand name in the mount and the top-level named volume declaration. If you need a volume that already exists outside the project, use **external** with proper syntax and verify the resource actually exists on Docker Engine.

### 10. Error Group 6: Field Unsupported by the Installed Compose Version

Not every field documented today exists in every installed version of Compose. The Compose Specification evolves over time; newer features may require a minimum Compose plugin version.

When seeing **unsupported config option** or **Additional property ... is not allowed** even though you believe the field is supported, check:

1. Are you running **docker compose** (Compose v2 plugin) or the legacy **docker-compose** CLI? These are two different tool lineages and may support different features.
2. What version does **docker compose version** report? Docker Engine has its own version; upgrading Engine does not necessarily upgrade the plugin.
3. Is the field name spelled right, at the right level, and with the right type? Most **Additional property** errors are structural mistakes, not version gaps.
4. Is the feature supported in your installed Compose version? Cross-check the version requirements in the corresponding Compose documentation.
5. If the plugin is too old, either **upgrade Compose** per your environment management process or **rewrite the configuration using features supported by that plugin**.

**Do not try to fix this by guessing and editing the top-level `version` field.** In modern Compose v2, the top-level **version** field remains only for historical compatibility and may trigger an **obsolete** warning; it does not select an older/newer schema to unlock features.

Example:

~~~yaml
version: "3.8"
services:
  web:
    image: nginx:alpine
~~~

If Compose warns **the attribute version is obsolete**, the sensible action is to remove the **version** line if your project has no legacy tools depending on it:

~~~yaml
services:
  web:
    image: nginx:alpine
~~~

An **obsolete** warning is not a schema error and generally does not stop **config** or **up** from running. Conversely, an outdated plugin may still fail to support a newer property even if the file states **version: "3.8"**.

**Custom fields:** Compose allows extension fields starting with **x-**, commonly to hold metadata or reuse YAML fragments, for example:

~~~yaml
x-owner: team-devops

services:
  web:
    image: nginx:alpine
~~~

**x-owner** is accepted as an extension, yet Compose **does not automatically turn it into container behavior**. Do not rename a broken property to **x-...** merely to silence an error if you actually expect that feature to take effect.

### 11. Variable Interpolation: Value Error or Schema Error?

Compose can interpolate environment variables in certain YAML values. For example:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
~~~

Here **WEB_PORT** is pulled from the environment or the **.env** file Compose uses for interpolation; if unset, it defaults to **8080**. To override for the lab, create **.env**:

~~~dotenv
WEB_PORT=8081
~~~

Run **docker compose config** to inspect the effective output. If a variable is missing **without a default**, Compose may warn and substitute an empty string; a field like **ports** can then end up with an invalid or unintended value. Use required-variable syntax when appropriate:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:${WEB_PORT:?WEB_PORT is required}:80"
~~~

When **WEB_PORT** is unset or empty, Compose fails with a clear error instead of proceeding with an invalid value.

Do not confuse:

- **.env** supplies variables for **Compose configuration interpolation**.
- **environment** under a service passes environment variables to the **process inside the container**.
- **secrets** are declared and granted to services to mount secret data as files; sensitive data should not be printed in configuration reports.

If **docker compose config** reports an unset variable, trace the **variable name**, **the `.env`/project directory in use**, **default values**, and **any `-f` files**; do not jump to concluding the schema rejects the property containing that variable.

### 12. Valid Schema Yet Configuration May Still Fail Expectations

Passing **docker compose config --quiet** only confirms Compose parsed and understood the configuration at that point; it does not confirm actual behavior:

- **ports** is valid, yet another program may already occupy the host port when running **up**.
- **image** is valid, yet the registry may be unreachable, the tag missing, or the image architecture mismatched.
- **healthcheck** is structurally valid, yet the probe command may not exist inside the image, leading to **unhealthy**.
- **depends_on** can coordinate startup conditions, yet cannot guarantee the dependency stays up afterward.
- **volumes** may be declared properly, yet bind mount paths, permissions, or application data may fail at runtime.
- **secrets** may be declared properly, yet the source file may be missing or unreadable at the expected container path.

Distinguish **Compose understanding the configuration** from **Docker Engine/the application operating properly**. Once past **config**, shift focus to **docker compose ps**, **docker compose logs**, healthchecks, filesystems, and network connectivity instead of endlessly tweaking the schema.

### 13. Step-by-Step Troubleshooting Lab

Use the valid configuration in section 4 as your **baseline**. Introduce **one error** at a time, run **docker compose config --quiet**, note the message, fix it, and run **config** again. You do not need to delete containers or volumes for this exercise.

| Round | Intentional edit in `compose.yaml` | What to observe | Fix |
|---|---|---|---|
| **A** | Remove the **:** after **image** | YAML parser reports error | Restore **image: nginx:alpine** syntax |
| **B** | Rename **ports** to **port** in `web` | Disallowed property error under **services.web** | Rename back to **ports** |
| **C** | Change **ports** from a list to a string | Data type error | Change to **ports: ["127.0.0.1:8080:80"]** |
| **D** | Move **backend: {}** under **services.web** | Wrong structural level error | Redefine at top-level **networks.backend** |
| **E** | Change network name used by `web` to **backned** | Network reference error | Switch back to **backend** |
| **F** | Add **version: "3.8"** at top level | Possible **obsolete** warning | Remove **version** if not depending on legacy tools |
| **G** | Change host port 8080 to **${WEB_PORT:?WEB_PORT is required}** while unset | Required variable interpolation error | Set a valid **WEB_PORT** or use an explicit default |

**Note on Round A:** if removing **:** accidentally produces YAML that is still valid under a different interpretation, the error may surface at the schema layer; inspect the actual structure rather than guessing. In Round G, ensure **WEB_PORT** is unset in both the shell and `.env`; if already set, the error will not trigger.

In the final round, restore the valid baseline configuration and verify:

~~~bash
docker compose config --quiet
docker compose config --services
docker compose up -d
docker compose ps
docker compose down
~~~

If the environment allows running containers and port 8080 is free, **web** serves Nginx at **http://127.0.0.1:8080**. Service **cache** uses the shared network and volume **cache_data**. **docker compose down** preserves named volumes by default; **never** run **down -v** just to debug schema errors because that option can delete volume data.

### 14. Quick Lookup Table from Message to Action

| Message or symptom | How to interpret it? | First action |
|---|---|---|
| **mapping values are not allowed**, **could not find expected ...** | YAML parser cannot parse structure | Check **:**, indentation, and quotes around the reported location |
| **Additional property X is not allowed** | Property **X** is misspelled, at the wrong level, or unsupported | Read the full path; compare name/level/version against Compose Specification |
| **unsupported config option for services...** | CLI does not accept the property at that location | Confirm Compose v2, exact key name, and required version |
| **must be a list / mapping / string** | Value type does not match schema requirement | Fix the YAML type, not just the key name |
| **refers to undefined network / service / volume** | Referenced resource name does not match declaration | Compare names on both sides and declaration location |
| **The ... variable is not set** | Variable used in interpolation was not supplied | Check shell, **.env**, defaults, and Compose files |
| **version is obsolete** | Legacy **version** field | Remove the field if using Compose v2 without legacy tool dependencies |
| **port is already allocated** | Config accepted, yet Docker cannot bind host port | Identify the process holding the port or change the host port |
| **unhealthy / exited** | Container or healthcheck failed at runtime | **docker compose ps**, **docker compose logs**, inspect command/application |

When sharing an error with teammates, include your **Compose version**, the exact command run, the full error message, a minimal configuration snippet around the offending property, and reproduction steps. Strip out passwords, tokens, secret values, and sensitive data.

### 15. Self-Check Questions

1. **Why can YAML be valid yet Compose still fail with an error?** Because YAML syntax only validates data structure; Compose also requires schema-compliant key names, placement, data types, and valid references.
2. **When seeing `Additional property ports is not allowed`, is `ports` always wrong?** No. **ports** is a valid key under a service, yet if placed by mistake at the top level or somewhere it is disallowed, the schema path will still report an error.
3. **Should you change `version` from `"3.8"` to `"2"` to use a newer property?** No. Modern Compose v2 is based on the Compose Specification, and the top-level **version** field is not a schema/feature toggle.
4. **Does an `x-custom` field execute custom behavior on a container?** No. **x-** marks an extension field; merely accepting the syntax creates no corresponding runtime behavior.
5. **When `config --quiet` succeeds yet the API cannot connect to Redis, what should you do?** Check running services, shared networks, service hostnames, internal ports, healthchecks, and logs; this is typically an operational/connectivity issue rather than a pure schema error.
6. **Why should you inspect the merged result of multiple files?** Because the effective configuration can change after combining **-f** files and interpolating variables; inspecting one file in isolation may not reflect the stack actually launched.

**Completion criteria:** learners resolve each error in the lab using **docker compose config --quiet**, accurately explain parser/schema/reference/version/runtime layers, and restore a valid, cleanly structured **compose.yaml** without altering or deleting volumes merely due to configuration validation errors.

Reading schema errors systematically helps DevOps teams repair Compose files reliably, especially as stacks scale across multiple services, networks, volumes, environment variables, healthchecks, and secrets across development and integration-testing environments.
