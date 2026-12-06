# Preventing Sensitive Values from Leaking When Printing Config or Writing Logs in Docker Compose

Docker Compose makes it easy to vary configuration across environments using interpolation syntax like `${DB_PASSWORD}`, `.env` files, `env_file`, and `environment`. While convenient for spinning up development or integration-testing stacks, there is an easily overlooked risk: **interpolated values can appear verbatim in `docker compose config` output, container metadata, or logs**. Moving a password out of `compose.yaml` does not mean the password is safe.

This lesson belongs to the **Configuration Interpolation** chapter of the **DEVOPS_DOCKER_COMPOSE** module. We focus on leak paths during configuration inspection, service debugging, and CI pipelines, and then practice supplying secrets via mounted files instead of passing passwords through environment variables. These techniques complement declaring services, networks, volumes, healthchecks, dependencies, and secrets in reproducible multi-container stacks.

## 1. Objectives and Core Principles

After this lesson, you will be able to:

1. Explain when Compose replaces `${VAR}` expressions with real values, and why configuration output can expose those values.
2. Distinguish `.env`, `--env-file`, `env_file`, `environment`, and `secrets` by purpose and where data can be observed.
3. Identify risky operations: printing full config, dumping environment/containers, enabling shell tracing, logging URLs with tokens, emitting logs, or attaching CI artifacts.
4. Use `docker compose config --quiet` to validate syntax with lower output exposure, while understanding **this is not a secret-hiding or encryption mechanism**.
5. Write a service that reads a secret from `/run/secrets/...` without printing its value to stdout/stderr or HTTP endpoints.
6. Build a checklist to prevent, detect, and respond to credential-leak incidents.

**Core principle:** treat a real credential as readable by **anywhere you send it**: process environment, CLI arguments, Docker configuration, terminal output, log aggregators, repository files, or host mounts. No YAML interpolation step automatically turns that data into a protected secret.

## 2. Why Can Interpolation Leak Information?

Look at the following configuration, **unsafe for real passwords**:

```yaml
# Example for risk analysis; DO NOT use with real credentials.
services:
  api:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    environment:
      API_TOKEN: "${API_TOKEN:?API_TOKEN must be declared}"
```

Suppose `.env` in the practice directory holds a **dummy** value:

```dotenv
API_TOKEN=demo-token-not-real
```

When Compose processes the model, `${API_TOKEN:?...}` is replaced with the interpolated value. Running `docker compose config` produces normalized output containing an equivalent snippet:

```yaml
services:
  api:
    environment:
      API_TOKEN: demo-token-not-real
```

This is an **illustrative excerpt**, not the full output of a specific Compose version. Yet the security implication is clear: if the real value is a production token, copying this output into an issue, chat, CI report, or centralized log can expose the token.

### 2.1. Where Does the Data Flow?

```mermaid
flowchart TD
    A["Shell environment / .env / --env-file"] --> B["Compose interpolates model"]
    B --> C["docker compose config: processed config"]
    B --> D["Create container with environment/command/labels"]
    C --> E["Terminal, CI logs, artifacts, screenshots"]
    D --> F["Docker API / inspect"]
    D --> G["Application running in container"]
    G --> H["stdout/stderr, access logs, error logs"]
    H --> I["docker compose logs / log collectors"]
```

Not every arrow appears in every stack. For example, if a value lives solely in a mounted secret file and is never inserted into `environment`, its content normally **does not need** to appear in the Compose model output branch. Still, the application can **leak the secret itself** through logs or HTTP responses if coded carelessly.

### 2.2. Three Common Misconceptions

- **"I moved the password to `.env`, so `config` cannot print it."** False. A variable referenced in YAML can be interpolated by Compose into its literal value.
- **"The container gets variables from `env_file`, so `docker inspect` cannot read them."** False. Final environment variables passed to a container remain part of container config observable by anyone with appropriate Docker permissions.
- **"`docker compose logs` will definitely mask tokens."** False. Compose forwards stdout/stderr from containers; if the app prints a token, logs can contain that token.

## 3. Choosing the Right Config Channel: Which Fits Secrets?

The table below distinguishes **Compose inputs** from **inputs to processes running inside containers**.

| Mechanism | What is it for? | Leak risks to remember |
| --- | --- | --- |
| Shell environment, e.g., `API_TOKEN` | Supplies values to Compose interpolation or CLI processes | Can leak via debug/trace, processes inheriting the var, or CI systems |
| Default `.env` | A value source for Compose to interpolate `${VAR}` expressions | Plaintext file; referenced variables can be printed by `config` |
| `docker compose --env-file path ...` | Explicitly selects a variable file for interpolation | Not a vault; paths or post-interpolation contents may be logged |
| Service `environment:` | Passes environment variables into the container | Can appear in `config`, Docker API/inspect, and process environments |
| Service `env_file:` | Loads variables from one or more files into container environment | Resulting environment can appear in processed model/inspect |
| Compose `secrets:`, file-based | Mounts secret content into authorized services | Reduces need to put values in env/config, **does not stop apps from printing them** |
| `build.args:` | Passes arguments to the image build stage | **Unsuitable for credentials**; risks appearing in metadata, build history, or logs |
| BuildKit secret/SSH mounts | Supplies sensitive data to a single build step | Better than `ARG`, though build commands must still never print or save secrets into the image |

**`.env` and `env_file` are not the same.** `.env` is a source for **Compose configuration interpolation**; `env_file:` is a service property for **passing environment variables into a container**. One file can be pointed to for both roles if configured, yet the usage mechanisms remain distinct. `.env` does not automatically inject all of its variables into container environments.

**`secrets` is not an absolute guarantee either.** With Docker Compose on a regular Docker host, file-based secrets depend on host file permissions and the mount mechanism used. They do not inherently provide all encryption or governance features of a dedicated secrets system. High-privilege users on the host or Docker daemon can still access related resources. Systems requiring strict access control, rotation, or auditing need centralized secrets management and proper authorization workflows.

## 4. Commands That Easily Print Sensitive Values by Accident

### 4.1. `docker compose config`

`docker compose config` is great for catching interpolation, type, network, volume, and service errors. However, when a config puts secrets in `environment`, output can include **post-interpolation values**, not merely variable names.

**Never send `docker compose config` output from real environments to CI logs or third parties without reviewing the data.** When validating syntax without printing the full model, prefer:

```bash
docker compose config --quiet
```

`--quiet` stays silent when the model is valid and prints errors when invalid. It reduces printed output—it is **not** a credential-redaction mechanism: error messages, debug modes, or other steps can still contain sensitive data. Do not treat a "PASS" from this command as proof that the pipeline is completely safe.

Variants requiring extra caution:

| Command / usage | Why be cautious? |
| --- | --- |
| `docker compose config` | Can print interpolated variables and variables loaded for services |
| `docker compose config --environment` | Prints environment values Compose uses for interpolation; **never run in public logs with real secrets** |
| `docker compose config --format json` | Changes output format, **does not hide values** |
| `docker compose config --no-interpolate` | Skips interpolating expressions in some cases, **not a security tool**; hard-coded values and other sources still need checking |
| `docker compose config --no-env-resolution` | Skips resolving values from service `env_file` during render, yet **does not protect** directly declared or elsewhere-interpolated values |
| `docker compose config --quiet` | Reduces model printing during syntax checks; errors or other output must still be handled safely |

Option support varies by Compose plugin version; run `docker compose config --help` in your environment to confirm. **Never treat an output-reduction flag as a security boundary.**

### 4.2. `docker inspect` and Container Metadata

With configuration:

```yaml
services:
  api:
    image: busybox:1.36
    environment:
      DATABASE_PASSWORD: "${DATABASE_PASSWORD}"
```

Docker can store `DATABASE_PASSWORD` inside the container's `Config.Env`. Users with sufficient Docker API access can read it via `docker inspect`.

**Avoid** dumping full `docker inspect <container>` or `.Config.Env` into CI logs, issues, or chats. Besides environment variables, `command`, `entrypoint`, labels, and healthchecks can also contain sensitive strings if configured carelessly.

To inspect less sensitive details, request only the specific fields needed, e.g.:

```bash
docker compose ps
docker compose ps --services
```

Even less-sensitive details like project names, host addresses, or mount paths can reveal infrastructure structure. Log access controls and sharing policies remain necessary.

### 4.3. `docker compose logs` and Application Logs

`docker compose logs` aggregates stdout/stderr output from project containers. Compose **does not automatically detect and mask passwords, cookies, Authorization headers, or tokens** printed by an application.

Examples **not to do** in code or entrypoints:

```python
# DO NOT USE with real sensitive data:
print("API_TOKEN=", api_token)
print("DATABASE_URL=", database_url)
logger.debug("Request headers: %s", dict(request.headers))
```

Similarly, a shell command like the following **can expose** values when the container runs (`$$` keeps Compose from interpolating so the container shell evaluates it):

```yaml
# DO NOT USE: illustrates leak point.
services:
  debug:
    image: busybox:1.36
    environment:
      API_TOKEN: "${API_TOKEN}"
    command: ["sh", "-c", "echo TOKEN=$$API_TOKEN"]
```

Running `docker compose logs debug` will include the token value in container output. Turning off `docker compose config` in CI **does not eliminate** this type of leak, because the cause is inside the running program.

Data can leak not just through `print`: exceptions/stack traces, URLs with `?token=...`, credentials in connection strings, HTTP client errors, SQL debug output, proxy access logs, and failing healthcheck output all deserve auditing. In many setups, healthcheck output can also be observed via Docker state, not exclusively via `docker compose logs`.

### 4.4. Terminals, Shell History, and CI

The following actions easily turn credentials into logged data:

- Passing secrets directly as CLI arguments, e.g., `--password=...`; contents can remain in shell history/traces or process listings.
- Running `env`, `printenv`, `set`, or dumping the full environment in a CI job.
- Enabling shell tracing with `set -x` when commands or variables hold secrets: the shell can print commands after variable expansion.
- Using `echo "TOKEN=$TOKEN"` to "check if the variable loaded."
- Saving `config`/`inspect`/`logs` output to artifacts and sharing them with people who do not need access.
- Embedding credentials into URLs, logged headers, or image names/labels.

If CI must handle secrets, use a **secret store** and the platform's masking as a supporting layer, never treating masking as foolproof. Never enable debug tracing on steps handling secrets; on supported shells, turn tracing off with `set +x` **before** sensitive commands, and avoid printing variables even with tracing off.

## 5. Safe Practice: Supply Secrets via File, Never Print Values

Let's build a small Python service demonstrating three things:

1. Compose reads a secret path from configuration instead of putting secret contents into `environment:`.
2. The application reads the secret from the file mounted into the container, yet **only prints status**, never the value.
3. Learners use `config --quiet`, `ps`, `logs`, and an HTTP endpoint to confirm the program works without revealing file contents.

This exercise uses one service to stay focused on secret protection. When expanding to an API + PostgreSQL + Redis stack, the rules **grant secrets only to services that need them** and **never write credentials to logs** still hold. Healthchecks and networks do not replace proper secret handling.

### 5.1. Prepare the Directory

Create structure:

```text
safe-config-lab/
├── compose.yaml
├── .gitignore
├── .dockerignore
└── secrets/
    └── demo_token.txt
```

**`secrets/demo_token.txt`:** write **a dummy value strictly for learning**, e.g.:

```text
training-token-not-real
```

This is not a token with access to any service. For real secrets, use a secret management system to provision files with least privilege, and never paste values into guides, terminals, chats, or Git commits. Protect host file read permissions and avoid keeping unnecessary copies.

**`.gitignore`:**

```gitignore
.env
.env.*
!.env.example
secrets/
```

`.gitignore` prevents accidentally adding untracked files; it **does not remove** previously committed files from Git history. If a credential was ever committed, treat it as a secret-exposure incident.

**`.dockerignore`:**

```dockerignore
.env
.env.*
secrets/
```

In the lab, the service uses a prebuilt image and **does not build a Dockerfile**, so `.dockerignore` does not affect an active build step yet. We add it as a preventive rule if `build.context: .` is used later: never accidentally pull secret files into the build context and `COPY . .` into an image. `.dockerignore` does not protect files from direct host read permissions.

### 5.2. Complete `compose.yaml` File

```yaml
name: safe-config-lab

services:
  app:
    image: python:3.12-alpine
    environment:
      APP_ENV: "local"
    secrets:
      - demo_token
    command:
      - python
      - -u
      - -c
      - |
        from http.server import BaseHTTPRequestHandler, HTTPServer
        from pathlib import Path

        token = Path("/run/secrets/demo_token").read_text(encoding="utf-8").strip()
        if not token:
            raise RuntimeError("Missing demo_token content")

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path != "/health":
                    self.send_response(404)
                    self.end_headers()
                    return
                body = b"ok\n"
                self.send_response(200)
                self.send_header("Content-Type", "text/plain")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, fmt, *args):
                print("HTTP request handled", flush=True)

        print("Application ready; secret file loaded", flush=True)
        HTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
    ports:
      - "127.0.0.1:8080:8080"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 5

secrets:
  demo_token:
    file: ./secrets/demo_token.txt
```

Breakdown of key parts:

| Declaration | Role | Why is it appropriate? |
| --- | --- | --- |
| `secrets.demo_token.file` | Points to source file on host | Secret content is read via mount, no need to interpolate into env strings |
| `services.app.secrets: [demo_token]` | Grants secret access exclusively to `app` | Other services in the project do not automatically receive the secret |
| `/run/secrets/demo_token` | Secret path inside Linux container | Application reads the file, no need for an `API_TOKEN` var holding the value |
| `environment.APP_ENV` | **Non-sensitive** runtime variable | Shows `environment` remains fine for ordinary settings |
| `ports: "127.0.0.1:8080:8080"` | Publishes HTTP only on Docker host loopback | Avoids accidentally exposing practice endpoint on all interfaces |
| `healthcheck` | Performs HTTP GET `/health` inside container | Contains no token in URL or expected output |

The program reads the secret file at startup and keeps the value in memory; the HTTP handler only returns `ok` on `/health`. `log_message` intentionally **omits request paths and parameters**, avoiding a common bug where URLs containing sensitive data get logged accidentally.

**Protection scope:** Anyone controlling the Docker daemon/host can still access files or enter the container. A secret file mount does not make a container an impenetrable vault. The example also sends the token to no external service, avoiding creating extra copies.

### 5.3. Validate and Start

Inside `safe-config-lab`:

```bash
docker compose version
docker compose config --quiet
docker compose up -d
docker compose ps
```

Quiet config validation avoids printing the full model. In this **dummy example containing no real credentials**, you can run `docker compose config` separately to see how Compose renders the secret file path reference, but **do not carry the habit of printing full config over to production environments**.

Test HTTP via browser at `http://localhost:8080/health`, or:

```bash
curl -fsS http://localhost:8080/health
```

On older Windows PowerShell, `curl` may be an alias; use `curl.exe -fsS http://localhost:8080/health` to invoke the cURL binary. Expected output:

```text
ok
```

Inspect logs in bounded mode:

```bash
docker compose logs --tail=20 app
```

Output should show messages such as `Application ready; secret file loaded` or `HTTP request handled`. **`training-token-not-real` must not appear** in application stdout/stderr because the example never prints the file. That is useful evidence for the lab, though it **does not** prove the secret cannot be read through other access rights.

### 5.4. Why Not Verify by Printing the Secret?

Do not run:

```bash
# DO NOT USE to inspect real secrets:
docker compose exec app cat /run/secrets/demo_token
```

That command prints the entire secret to the terminal, where it can enter screen recordings, support logs, or clipboards. Instead, verify **behavior that depends on the credential** using a safely designed request, success/failure status codes, or non-revealing messages.

In the example, the program verifies the file is non-empty on startup and then serves the health endpoint. In real applications, verify **the credential has required permissions** via a controlled authentication check, logging only cleaned outcomes and error codes.

### 5.5. Clean Up and Rotation Notes

When done:

```bash
docker compose down
```

The lab uses no named volumes. For PostgreSQL/Redis stacks with persistent volumes, `docker compose down` normally preserves named volumes; **avoid `down -v` unless you want to delete data**.

If you edit the secret file's contents, **do not assume the running app already read the new value**: the example code reads the file **once at startup**. You must restart the app or orchestrate container recreation per your environment's mount and deployment mechanism, then re-test. In local Compose, if you replace the source file with a new file (not just editing in place), **recreating the container** is usually clearer to ensure the new mount is attached properly:

```bash
docker compose up -d --force-recreate app
```

Even then, **rotating credentials also requires syncing with the service provider and revoking the old credential**; replacing a host file alone does not complete a rotation.

## 6. CI/CD: Verifying Configuration Without Turning Secrets into Artifacts

A pipeline typically validates YAML, pulls/builds images, runs integration tests, and collects logs on failure. Separate **publicly shareable parts** from **secret-bearing parts**.

General workflow:

```mermaid
flowchart TD
    A["CI secret store"] --> B["Supply secret to job via proper mechanism"]
    B --> C["Create least-privilege file, never print content"]
    C --> D["docker compose config --quiet"]
    D --> E["docker compose up -d / run tests"]
    E --> F{"Passed?"}
    F -->|"Yes"| G["Record status and non-sensitive metadata"]
    F -->|"No"| H["Collect access-controlled logs"]
    G --> I["Revoke/close job permissions, clean temp files"]
    H --> I
```

To keep CI logs from flooding with config, avoid commands like:

```bash
# DO NOT USE in environments with real secrets:
printenv
docker compose config
docker inspect <CONTAINER_ID>
```

Depending on context, a job can use lower-risk commands:

```bash
docker compose config --quiet
docker compose up -d
docker compose ps
```

**Do not turn this example into a claim that all output is safe.** If Compose errors, image names and container names can appear; if an application prints a token, `up` output or log collectors can still capture the token. Enforce masking policies, restrict log viewing permissions, and review content before publishing artifacts.

### 6.1. Concrete CI Operating Rules

1. **Use CI's secret store** and issue tokens with minimal scope/lifetime. If a service needs a file, create a temporary file on the runner through a controlled mechanism and mount it only to the right service.
2. **Never enable shell tracing on sensitive steps.** `set -x` can print commands after variable expansion; disable tracing before handling credentials and never print commands containing values.
3. **Never print the full Compose model** on jobs with real credentials. Prefer `docker compose config --quiet`; if debugging interpolation, use dummy environments or access-controlled support steps.
4. **Never dump `env`, `inspect`, or request headers.** Collect only the specific diagnostic fields needed instead of raw JSON objects or unfiltered stack traces.
5. **Restrict access to logs and artifacts.** Failure logs can contain secrets even when a job exits non-zero; never auto-attach all output to public issues.
6. **Clean up temporary credential files** after the job and keep them out of workspaces/caches. Never include secret directories in Docker build contexts or artifact uploads.
7. **Never put credentials into `ARG`, image labels, or tags.** If a build needs private registry/package access, use BuildKit secret/SSH mounts and avoid printing credentials during build commands.
8. **Audit log collectors:** proxies, database drivers, debug frameworks, APMs, and healthchecks can log data that Compose does not know is a secret.

### 6.2. Why Is Masking Not an Absolute Guarantee?

CI platform masking usually relies on matching known string patterns. A secret can be transformed before hitting logs (URL-encoding, base64, truncation, multi-part concatenation, JSON rendering, added newlines), causing filters to miss it. Instead of trusting that everything will be masked, **prevent credentials from entering output at the source**.

## 7. Designing Logs That Do Not Leak Credentials

Logging remains necessary for operations; the solution is not disabling all logs. Design **structured logs with an allowlist of safe fields**.

### 7.1. Useful Logs

Example of an API connecting to a database:

```python
# Good pattern: log state, never log passwords or full URLs.
logger.info("Database connection established", extra={
    "service": "api",
    "dependency": "db",
    "operation": "connect",
})
```

You can log status codes, latency, request IDs, approved service names, and sanitized error codes. For authentication errors, a message like `Database authentication failed` is enough to isolate the issue without printing `POSTGRES_PASSWORD`.

### 7.2. High-Risk Logs

```python
# DO NOT USE if these variables hold real data:
logger.info("Database URL: %s", database_url)
logger.debug("All environment: %s", dict(os.environ))
logger.debug("HTTP headers: %s", dict(request.headers))
```

A database URL may look like `postgresql://user:password@db:5432/app`. Printing the full URL exposes the password. Likewise, `Authorization`, `Cookie` request headers, or `token` query parameters are sensitive data that must be filtered.

### 7.3. Designing Clean Healthchecks

Healthchecks can run repeatedly, so:

- Never put secrets in healthcheck command lines, URLs, or output.
- Prefer checking an internal endpoint that does not require exposing tokens in parameters.
- If authentication is truly necessary, use a safely supported mechanism and never print values into logs or error messages.
- Avoid printing full stack traces with environments on every failed check.
- Understand that `healthy` only proves the check passed, not that all secrets or business flows are secure.

In the lab, the HTTP healthcheck on `/health` is decoupled from the token; it confirms the service responds over HTTP after starting up and loading the secret file. It is not a production authorization test.

## 8. Responding to a Sensitive-Value Leak Incident

If you accidentally print a secret into CI logs, a recorded terminal, an issue, or Git, **do not just delete the log line and call it done**. An exposed secret may already have been copied, synced, or indexed by other systems.

An incident response workflow should include:

1. **Contain and limit spread:** stop the leaking job, restrict viewers of logs/artifacts, avoid copying the credential into other channels.
2. **Revoke/rotate the credential:** replace the token, password, or key at the **issuing source**, revoking the old credential according to risk severity; for production systems, follow approved incident response procedures.
3. **Identify all exposure locations:** CI logs, artifacts, Git history, terminal transcripts, centralized log systems, tickets, or chats. Never re-publish the secret itself when filing the incident report.
4. **Purge and control storage:** remove/restrict copies where possible and review retention policies; deleting one file or commit does not guarantee all copies are gone.
5. **Assess impact:** review unusual access history, credential scope, expiration, and dependent services.
6. **Fix the root cause:** replace hard-coded `environment` values with secret files or a secret manager; stop logging full configs, fix loggers/masking, and add appropriate security checks.
7. **Verify:** rerun the pipeline with the new credential, confirm no sensitive values appear in controlled outputs, and archive safe evidence.

If a credential may have been exposed publicly, prioritize revocation and replacement; **redacting a log does not make an old credential secret again**.

## 9. Errors and Prevention Measures Table

| Symptom | Root cause | Fix |
| --- | --- | --- |
| `docker compose config` prints password | Secret value interpolated into `environment`/YAML | Do not print full config in real environments; supply secrets via mounts or proper mechanisms |
| `docker compose config --environment` lists token | Command prints environment used for interpolation | Never use in CI logs with secrets; test with dummy values |
| Container inspect exposes `DATABASE_PASSWORD` | Secret passed via container environment | Avoid environment variables for secrets where possible; use secret files/managers |
| `docker compose logs` shows Authorization header | App/framework logs raw requests | Strip sensitive headers and query parameters before logging |
| Logs contain password despite never calling `config` | Entrypoint, command, exception, or debug shell prints variable | Fix code/entrypoint; audit traces, stack traces, and error middleware |
| Failing pipeline attaches full environment | Auto-debug workflow dumps context | Collect minimal fields, restrict access to logs and artifacts |
| Secret accidentally baked into image | Build context included sensitive file; Dockerfile `COPY . .` or `ARG` | Add `.dockerignore`, use BuildKit secrets, rotate credential and handle released artifacts |
| Added `.gitignore` yet file stays in Git | File was previously tracked/committed | Untrack and handle history per policy; rotate credential |
| Updated secret file yet app uses old value | App reads once at startup or mount was not refreshed | Perform controlled restart/recreate, verify, and revoke old secret |
| Log was deleted yet token still works | Source credential was not revoked | Revoke/rotate at issuing system and check for signs of abuse |

## 10. Self-Check Exercises

**Question 1.** You move `DB_PASSWORD` from `compose.yaml` to `.env`, while keeping `environment: DB_PASSWORD: ${DB_PASSWORD}`. Can `docker compose config` print the password?

**Answer:** Yes. `.env` provides the interpolation value, and the resolved `environment` processed by Compose can appear verbatim in configuration output.

**Question 2.** Does `docker compose config --quiet` guarantee all secrets are safe?

**Answer:** No. It reduces printing the full model during syntax validation, but does not mask secrets across all error messages, logs, application output, or inspect data. It is an output-reduction measure, not an encryption tool.

**Question 3.** Why does `env_file: ./prod.env` not automatically eliminate `docker inspect` exposure?

**Answer:** Variables from `env_file` are passed into the container environment. Docker can store them in `Config.Env`, so users with appropriate access can still view them.

**Question 4.** If a service receives `secrets: [demo_token]` via file, will the app automatically get a `DEMO_TOKEN` environment variable?

**Answer:** No. File-based secrets provide a file at a path like `/run/secrets/demo_token`. The application must be written/configured to read the file, or have an entrypoint that maps the file to the required configuration.

**Question 5.** Should you run `docker compose exec app cat /run/secrets/demo_token` to prove the service can read the secret?

**Answer:** Not for real secrets, because it prints the content to the terminal. Verify authentication behavior or non-sensitive outcomes, checking exit codes and sanitized logs.

**Question 6.** Why is `set -x` dangerous in a CI step holding `API_TOKEN`?

**Answer:** Shell tracing can print commands after variable expansion, causing credentials to appear in CI logs. Disable tracing before sensitive steps, avoid passing credentials directly as CLI arguments, and never dump the environment.

**Question 7.** If a token is accidentally logged in CI, is deleting the log enough?

**Answer:** No. You must contain exposure, revoke or rotate the token at the source, assess copies/access, fix the leak source, and re-verify. Log copies may already exist elsewhere.

**Question 8.** Do `healthcheck` and `secrets` replace controlling application output?

**Answer:** No. Healthchecks monitor health signals and secrets deliver data via a better channel, yet the application can still print sensitive values to stdout/stderr, errors, headers, or endpoints.

## 11. Pre-Project Checklist

| Check question | Safe expectation |
| --- | --- |
| Are any passwords/tokens hard-coded in `compose.yaml`? | **No** |
| Is `.env` being treated as an "encrypted secret store"? | **No**; it is a plaintext file |
| Do `docker compose config` or `config --environment` run into CI logs? | **No**, except controlled support workflows with scrubbed data |
| Are full `docker inspect`/`env` dumps printed on failure? | **No** |
| Are secrets granted to every service or only those that need them? | **Only services that need them** |
| Are secret files copied into the build context or images? | **No** |
| Does the logger filter Authorization, Cookie, URL tokens, and connection strings? | **Yes**, per sensitive-data policy |
| Do host secret files have appropriate permissions? | **Yes** |
| Is access restricted for logs, artifacts, and Docker-privileged users? | **Yes** |
| Is there a plan to revoke/rotate and audit copies if a credential leaks? | **Yes** |

## 12. Key Takeaways and Next Steps

- **Variable interpolation does not hide data.** Once sensitive variables enter the Compose model, `docker compose config` or container inspection tools can display their values.
- **Do not treat `.env` or `env_file` as secret stores.** They serve configuration declaration and remain readable plaintext files/environment variables.
- **`docker compose config --quiet` reduces output**, not a guarantee secrets cannot leak.
- **`docker compose logs` does not auto-redact tokens**; safe logging requires fixing how applications, proxies, and pipelines emit data.
- **Use file-mounted `secrets` where appropriate**, restrict which services receive them, and avoid printing values to terminals, HTTP responses, or images.
- **CI must protect both sources and copies of data**: secret stores, least privilege, no debug tracing, controlled logs/artifacts, and rotation plans.
- **Healthchecks, networks, volumes, and dependencies still need proper setup**, yet cannot replace secret protection; notably, rolling back images or recreating containers does not revoke an exposed credential.

### Official References

- [Docker Docs — Variable interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/)
- [Docker Docs — Environment variables in Compose](https://docs.docker.com/compose/how-tos/environment-variables/)
- [Docker Docs — Manage secrets securely in Docker Compose](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker Docs — Secrets top-level element](https://docs.docker.com/reference/compose-file/secrets/)
- [Docker Docs — Build secrets](https://docs.docker.com/build/building/secrets/)

By treating Compose output as a **potential exposure surface**, you will know when to inspect full configuration, when to check status only, and how to supply secrets so services operate without forcing operators to put passwords into logs. That forms the foundation for safer Docker Compose stacks across development, integration testing, and real deployments.
