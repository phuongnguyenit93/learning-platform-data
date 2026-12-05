# Avoid Passing Passwords or Tokens in Arguments Exposed via History and Process Lists

Never pass passwords, API tokens, access keys, or private keys directly on the command line. A command like `login --password=...` can expose secrets in shell history, process lists, CI/CD logs, wrapper scripts, or operational support transcripts. Adding quotes, inline environment variables in the command, or `-D` JVM flags does not keep the value secret.

With Spring Shell 3.x, separate public identifying data from authentication credentials. Users can enter secrets through a character-masked component in an interactive terminal; scripts and CI should retrieve secrets from a secret manager or a mounted secret file with restricted access permissions. Every input path must avoid printing, logging, or writing secret values back into command history.

## Why do command-line arguments expose secrets?

When a user types:

```text
login --username alice --password P@ssw0rd!
```

the password value sits right on the command line. It can be recorded in many places:

- **Shell history:** the shell may save the command line so the user can recall it later.
- **Process list:** the operating system and monitoring tools can display the command line of running processes; visibility depends on the OS and configuration.
- **CI/CD logs:** runners may record executed commands, shell traces, debug output, or job launch arguments.
- **Scripts and configuration:** the command line may be committed to Git, saved in tickets, wikis, pipeline definitions, or configuration files.
- **Telemetry and crash reports:** wrappers, process supervisors, or diagnostic systems may collect command lines.

Wrapping the secret in quotes does not change this:

```bash
# Insecure: the shell still receives the secret value on the command line.
java -jar customer-cli.jar login --token "eyJhbGciOi..."
```

The following forms are also observable launch arguments:

```text
java -Dapp.api-token=eyJhbGciOi... -jar customer-cli.jar
java -jar customer-cli.jar --app.api-token=eyJhbGciOi...
```

Spring Boot automatically adds command-line options to the `Environment`; they take higher precedence than configuration files. Therefore, do not use command-line properties to pass passwords or tokens just because the application can bind them with `@Value` or `@ConfigurationProperties`.

## What can shell history store?

History usually records what was typed, not only commands that succeeded. For example, PowerShell with PSReadLine maintains a history file containing entered commands and data. PSReadLine has heuristics to filter out certain lines containing words like `password`, `token`, `secret`, or `apikey`, but that behavior depends on version, syntax, and configuration. Never rely on that filter to protect secrets.

Other shells have their own history mechanisms as well. A command can be saved by the local shell before Spring Shell or the Java application even receives the arguments. Hence, the application cannot fix history exposure simply by masking output after startup.

Practical rules:

- Never type secret values directly after an option name or positional parameter.
- Never paste a secret into the command line and erase the line after running; history or logs may already have captured it.
- Never enable shell tracing such as `set -x` around steps handling secrets.
- Never assume a keyword like `--token` will always be caught by a shell history filter.
- If a secret has already appeared in history or logs, treat it as a secret exposure: revoke/rotate it and clean up the storage location per operational procedures.

## Masked secret input in Spring Shell 3.x

In Spring Shell 3.x, `ComponentFlow` can compose multiple input components into a wizard. `StringInputSpec.maskCharacter('*')` configures a display character to substitute for characters as the user types. This is an appropriate way to prompt for a password or token in an interactive terminal session.

```java
import org.springframework.shell.component.flow.ComponentFlow;
import org.springframework.stereotype.Component;

@Component
class CredentialPrompt {

    private final ComponentFlow.Builder componentFlowBuilder;

    CredentialPrompt(ComponentFlow.Builder componentFlowBuilder) {
        this.componentFlowBuilder = componentFlowBuilder;
    }

    String readApiToken() {
        ComponentFlow.ComponentFlowResult result = componentFlowBuilder.clone().reset()
                .withStringInput("apiToken")
                    .name("API token")
                    .maskCharacter('*')
                    .and()
                .build()
                .run();

        return result.getContext().get("apiToken", String.class);
    }
}
```

The builder is cloned and reset so each prompt creates a fresh flow. `ComponentFlowResult.getContext()` returns the result context; `get("apiToken", String.class)` retrieves the actual value to pass to the authentication service.

Do not use `getMaskedResultValue()` as the credential sent to the server. That value is for masked display. Never print `result`, `ComponentContext`, `StringInputContext`, or the returned value in logs/debug output; the context may contain the raw input data.

### Using the prompt inside a command

Do not declare passwords or tokens as `@ShellOption` or command parameters. The command simply calls the prompt and forwards the value to the service:

```java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
class LoginCommands {

    private final CredentialPrompt credentialPrompt;
    private final AuthenticationService authenticationService;

    LoginCommands(
            CredentialPrompt credentialPrompt,
            AuthenticationService authenticationService) {
        this.credentialPrompt = credentialPrompt;
        this.authenticationService = authenticationService;
    }

    @ShellMethod(key = "login", value = "Authenticate with the service")
    public String login() {
        String token = credentialPrompt.readApiToken();
        authenticationService.authenticate(token);
        return "Authenticated successfully.";
    }
}
```

The output reports only the outcome, never returning the token or any part of it. If authentication fails, exception messages must also avoid containing request headers, credentials, or sensitive payloads.

### Masking characters is not encryption

`maskCharacter('*')` only controls how input is rendered in the terminal. It does not encrypt the secret, nor does it protect against keyloggers, screen recordings, debuggers, or processes with memory-read permissions. Neither should masking be treated as a guarantee that secrets stay out of every history or log. Verify the behavior of your terminal provider and still adhere to no-secret-logging rules.

In the example above, `ComponentFlow` returns a `String`. Because Java `String` is immutable, the application cannot actively overwrite the object's contents after use. Keep its lifetime short, do not store it in long-lived singletons, caches, or sessions, and avoid creating unnecessary copies. For strict memory-protection requirements, consider password-reading APIs returning `char[]` or an input adapter managing its own buffer; wipe the array with `Arrays.fill(chars, '\0')` in `finally` after the service finishes. Clearing the array reduces plaintext retention time in memory, though it does not guarantee all internal copies are gone.

## Recommended ways to supply secrets

Prioritize approaches suited to the environment:

| Method | When appropriate | Controls needed |
|---|---|---|
| Secret manager and workload identity | CI/CD, containers, servers, or cloud with workload identity | Least privilege, short-lived secrets, do not print value on retrieval |
| Orchestrator-mounted secret file | Docker/Kubernetes or servers supporting secret mounts | File not baked into image/repository; restricted read permissions; mounted only at runtime |
| Masked interactive prompt | Operators using an interactive terminal | Disable in batch mode; do not echo/log; handle cancellation and errors |
| Dedicated standard input | Wrappers needing to pass secrets without argv/history | Read from stdin only when explicitly selected by caller; do not echo; avoid conflicting with scripted stdin |
| Runtime-injected environment variable | CI/container platforms supporting only this approach | Never hardcode; limit scope/process; never dump environment; rotate on exposure |

Environment variables avoid placing values directly on the command line, but they are not a secret store. OWASP notes that environment variables are often accessible to other processes and can appear in logs or system dumps. Never put secrets in Dockerfile `ENV` or `ARG`; use an orchestrator/secret manager to inject them at runtime if mounted files or in-memory retrieval cannot be used yet.

## Using configuration tree to read mounted secret files

Spring Boot 3.4 supports `configtree:` to turn files in a mounted directory into properties. For example, an orchestrator mounts a secret file at `/run/secrets/app.api-token`:

```text
/run/secrets/
└── app.api-token    # file content is the token, not the filename
```

Declare the import in `application.yml`:

```yaml
spring:
  config:
    import: "optional:configtree:/run/secrets/"
```

The file `app.api-token` produces the property `app.api-token`. It can be bound into application configuration:

```java
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app")
public class AppCredentialProperties {

    private String apiToken;

    public String getApiToken() {
        return apiToken;
    }

    public void setApiToken(String apiToken) {
        this.apiToken = apiToken;
    }
}
```

Register the properties using `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties(AppCredentialProperties.class)`. The service reads the value from properties without ever emitting it to output:

```java
@Service
class RemoteApiClient {

    private final AppCredentialProperties credentials;

    RemoteApiClient(AppCredentialProperties credentials) {
        this.credentials = credentials;
    }

    void callApi() {
        String token = credentials.getApiToken();
        // Attach token to the HTTP client's Authorization header.
        // Do not write the header or token to logs.
    }
}
```

Secret files must be mounted by the orchestrator at runtime with proper ownership and permissions. Never copy secret files into the source tree, image layers, build artifacts, or log directories. `optional:` allows the application to start if the directory does not exist; if the secret is mandatory, omit `optional:` or validate the required property on startup to fail fast.

## Environment variables: a limited fallback

If the platform only supplies secrets as environment variables, inject them from a secret store when spawning the process instead of writing values into scripts or config files. For example, the shell records only the secret name and fetch command in history:

```bash
APP_API_TOKEN="$(secret-manager read customer-cli/api-token)" \
  java -jar customer-cli.jar sync
```

Do not enable `set -x` around this snippet, and do not run `env`, `printenv`, or debug commands that dump the entire environment. The secret still resides in the process environment and JVM memory; restrict process-read permissions, avoid environment dumps, and rotate tokens on short lifecycles.

Do not do this in a Dockerfile:

```dockerfile
# Insecure: the secret can be stored in image metadata/layers.
ENV APP_API_TOKEN=eyJhbGciOi...
ARG APP_API_TOKEN=eyJhbGciOi...
```

Variable names may live in deployment configuration, but their values must be supplied at runtime by a secret store/orchestrator and never committed.

## Standard input for automation

A CLI can define a non-secret option indicating that the secret will arrive on stdin:

```text
java -jar customer-cli.jar login --token-stdin
```

A wrapper reads the secret from a secret manager and pipes it directly to the process's stdin without placing the value in the argument vector. The application must read exactly one secret, avoid echoing it back, avoid mixing it into output, and close the stream after reading.

Conceptual data flow example:

```text
Secret manager
      |
      | secret via pipe
      v
customer-cli.jar login --token-stdin
      |
      +--> AuthenticationService
```

If Spring Shell is already using stdin to read commands or script files, design a separate channel for secrets or use file mounts/config tree. Do not assume stdin is always free across all runners. Do not write piped contents to temporary files without explicit justification and safeguards.

## Places secrets must never be written

Never write credentials to:

- `System.out`, `System.err`, `CommandContext.outputWriter()`, or command return values.
- `log.info`, `log.debug`, exception messages, stack context, or structured logging fields.
- `toString()` on objects holding credentials; Java records auto-generate `toString()` that can print every field.
- HTTP request/response dumps, wire logs, header debugging, or tracing span attributes.
- Unprotected Spring Boot Actuator `env`/`configprops` or diagnostic endpoints.
- Committed sample config files, READMEs, Dockerfiles, compose files, test snapshots, or fixtures.

When auditing is needed, log who requested the secret, which secret identifier was accessed, the purpose, timestamp, allow/deny result, and workload identity. Never log the secret value. If request correlation is needed, use an appropriately designed secret ID/version or fingerprint rather than using the token itself as a correlation ID.

### Redacting data before logging

If a request object contains a token, avoid logging the entire object:

```java
// Avoid: toString() may write credentials into logs.
log.debug("Authentication request: {}", request);

// Better: log only non-sensitive metadata.
log.debug("Authenticating accountId={} credentialType={}",
        request.accountId(), request.credentialType());
```

Do not rely solely on regexes masking `password=` after a log line is already constructed. The safer approach is never putting secrets into log events in the first place.

## Handling an already-exposed secret

If a password/token has been entered on the command line, committed to Git, or logged:

1. Revoke or rotate the credential immediately following the target system's procedure.
2. Check the time window, scope, and systems that may have received a copy.
3. Restrict access to affected logs, history, and artifacts.
4. Delete or redact copies in accordance with retention and audit preservation policies.
5. Inspect secret manager and target service audit logs for anomalous access.
6. Update scripts/pipelines so future runs do not reuse the insecure delivery method.

Deleting a line from history does not invalidate an old token. Always rotate/revoke first, then clean up remaining copies.

## Testing that secrets are never leaked

Test both interactive interfaces and automated paths:

| Scenario | What to verify |
|---|---|
| Entering token via `ComponentFlow` | Terminal displays only mask characters, never the plaintext token |
| Completing the prompt | Command output contains neither the token nor any substring of it |
| Failed authentication | Exceptions and logs contain no request headers or tokens |
| Invoking command with `--password`/`--token` | Syntax is unsupported or rejected; secret never appears in argv |
| CI fetching secret from manager | Pipeline logs show only secret name/metadata, never the value |
| Using config tree | JVM reads the mounted file properly; file is absent from source/image |
| Environment variable fallback | No `set -x`, `env` dump, or environment logging |
| Standard input | Secret is not echoed or written to output/temp files |
| Debug/toString | DTOs, exceptions, tracing, and HTTP logging do not expose secret fields |
| Rotation | Old credential is rejected after revocation/rotation |

In tests, use a dummy sentinel string like `test-secret-do-not-print` and assert that captured output and logs do not contain it. Never use real credentials in unit tests, screenshots, snapshots, or test reports.

## Common mistakes

| Symptom | Possible cause | Resolution |
|---|---|---|
| Token appears in `ps` or process monitor | Token passed via option, positional argument, or `-D` | Remove secrets from argv; use secret manager, file mount, prompt, or stdin |
| Password reappears when pressing Up arrow | Shell history recorded the command containing the secret | Stop passing secrets on the command line; rotate if exposed |
| Input is masked yet logs still show the token | Masking only affects rendering; code logged the context/raw value | Stop logging contexts, request objects, or raw values |
| CI logs show secret even though command didn't print it | Shell tracing, wrapper, or action logged parameters | Disable tracing around secrets, use CI masking as a secondary layer, and fix the log source |
| Secret ends up inside Docker image | Used Dockerfile `ENV`/`ARG` or copied secret file into image | Inject via orchestrator at runtime or fetch from secret manager |
| Environment variable exposed in dumps | Treated env vars as a long-term secret store | Prefer secret manager/file mounts; restrict dumps/process access and shorten lifetime |
| Secret printed by DTO | `toString()`/record includes credential field | Separate metadata from secrets; use a logging allowlist |
| App boots even though required secret is missing | Used `optional:configtree:` without validation | Drop `optional:` or validate the property at startup |
| ComponentFlow does not mask password | Builder omitted `maskCharacter` | Configure `.maskCharacter('*')` and test on target terminal |

## Workflow for designing commands that accept credentials

1. Determine which secrets are genuinely required and their minimal permission scope.
2. Never declare passwords/tokens as command options or positional arguments.
3. For interactive terminals, use `StringInputSpec.maskCharacter(...)` or a masking input reader.
4. For CI/containers, prefer workload identity and a secret manager; use file mounts/config tree where appropriate.
5. Use environment variables only when the platform offers no better option; inject at launch and restrict process visibility.
6. If using stdin, define a non-secret option to select the input channel and ensure the app does not echo.
7. Never write secrets into output, logs, exceptions, `toString()`, history, or tracing.
8. Keep secrets in memory briefly; use `char[]`/`byte[]` when APIs and threat models allow.
9. Issue short-lived, least-privilege credentials with a rotation/revocation process.
10. Test with a dummy sentinel across terminal UI, CI log capture, process launch, and file mounts.

A secure CLI does not expect users to remember how to hide passwords on the command line. It provides environment-appropriate input channels and keeps secrets out of command syntax, output, logs, and operational history.

## References

- [Spring Shell 3.4 — Flow Components](https://docs.spring.io/spring-shell/reference/3.4/components/ui/): input components and `ComponentFlow` for building interactive input flows.
- [Spring Shell 3.4 API — BaseStringInput](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/flow/BaseStringInput.html): `StringInputSpec.maskCharacter(Character)` and input properties.
- [Spring Shell 3.4.3 API — ComponentFlow.Builder](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/flow/ComponentFlow.Builder.html): builder for string inputs and component flows.
- [Spring Shell 3.4.3 API — ComponentFlowResult](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/flow/ComponentFlow.ComponentFlowResult.html): retrieving the result context from a flow.
- [JLine 3 — Line Reading](https://jline.org/versions/3.x/docs/line-reader/): `LineReader.readLine(...)` supporting mask characters for sensitive input.
- [Spring Boot 3.4 — Externalized Configuration](https://docs.spring.io/spring-boot/3.4/reference/features/external-config.html): property source precedence, command-line precedence, and `configtree:` configuration trees for secret files.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret managers, mounted files, environment-variable risks, in-memory secret handling, and lifecycle.
- [Microsoft Learn — about_PSReadLine](https://learn.microsoft.com/powershell/module/psreadline/about/about_psreadline?view=powershell-7.4): PSReadLine history file and filtering of certain commands with sensitive content.
