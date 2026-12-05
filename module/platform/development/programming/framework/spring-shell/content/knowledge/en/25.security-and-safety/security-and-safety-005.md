# Reading Sensitive Data with Masked Input When the Terminal Supports It

A CLI sometimes needs to accept a password, API token, recovery code, or another secret value. If that value is passed directly as a command option, its content can end up in shell history, process lists, or logs. Spring Shell 3.x provides `StringInput` to prompt separately inside the terminal and replace typed characters with a mask character such as `*`.

Character masking protects only what is displayed while typing. The real value still exists in application memory and can leak if the command returns it to the terminal, writes it to logs, stores it in a shared context, or accepts it via the command line. This article explains how to use `StringInput`, distinguish real values from masked values, handle non-interactive terminals, and protect secrets throughout the entire flow.

## 1. Why not pass secrets as an option?

Example to avoid:

```bash
credential set-token --token=super-secret-value
```

The sensitive value appears right inside the command text. Depending on the environment, it may be saved in:

- Terminal history or REPL history.
- Process argument lists and system monitoring tools.
- CI/CD logs, wrapper scripts, or command execution tools.
- Audit records storing full command lines.
- Shared scripts, configuration files, or support documents.

In Spring Shell interactive mode, the user should invoke a command without the secret, then enter the secret at a masked prompt. For example:

```text
shell:> credential set-token
API token: **************
Token updated.
```

The command line contains only the operation name. The secret is read in a separate input step, outside the command string the user entered.

## 2. StringInput in Spring Shell 3.x

`StringInput` belongs to the `org.springframework.shell.component` package. The component takes a JLine `Terminal`, a display name, and a default value. Call `setMaskCharacter('*')` to mask characters while typing and in the component's rendered result.

Key APIs:

| API | Purpose |
|---|---|
| `new StringInput(terminal, name, defaultValue)` | Creates a text input component |
| `setMaskCharacter('*')` | Sets the character used to mask input and rendered result |
| `setResourceLoader(...)` | Supplies the resource loader for loading the default template |
| `setTemplateExecutor(...)` | Supplies the template executor for rendering the component |
| `run(StringInputContext.empty())` | Runs the prompt and returns the result context |
| `getResultValue()` | Retrieves the real entered value |
| `getMaskedInput()` | Retrieves the masked input content for display |
| `getMaskedResultValue()` | Retrieves the masked result for display |
| `setPrintResults(false)` | Prevents the component from printing results to the console after completion |

`StringInputContext` also has `getInput()`, which holds raw content. When handling secrets, never use `getInput()` in renderers, logs, or messages.

## 3. Example: reading an API token with StringInput

In Spring Shell 3.x, a command bean can extend `AbstractShellComponent` to access the terminal, resource loader, and template executor managed by Spring Shell.

```java
import org.springframework.shell.component.StringInput;
import org.springframework.shell.component.StringInput.StringInputContext;
import org.springframework.shell.standard.AbstractShellComponent;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class CredentialCommands extends AbstractShellComponent {

    private final CredentialService credentialService;

    public CredentialCommands(CredentialService credentialService) {
        this.credentialService = credentialService;
    }

    @ShellMethod(key = "credential set-token", value = "Set an API token")
    public String setToken() {
        StringInput input = new StringInput(
                getTerminal(), "API token", null);

        input.setMaskCharacter('*');
        input.setPrintResults(false);
        input.setResourceLoader(getResourceLoader());
        input.setTemplateExecutor(getTemplateExecutor());

        StringInputContext context = input.run(StringInputContext.empty());
        String token = context.getResultValue();

        if (token == null || token.isBlank()) {
            return "No token provided.";
        }

        credentialService.replaceToken(token);
        return "API token updated.";
    }
}
```

Key points in this example:

1. The default value is `null`; never prefill passwords or tokens.
2. `setMaskCharacter('*')` masks what the user types.
3. `setPrintResults(false)` stops the component from automatically printing results after completion.
4. `getResultValue()` is used internally to forward the secret to the service.
5. The command returns only a status message, never the token.

`CredentialService.replaceToken(...)` must handle the secret without writing its value to logs or exception messages. If saving fails, the command should display only a sanitized message without appending the secret to the error text.

## 4. Real values and masked values are two different things

`StringInputContext` provides both the real value and display-oriented values. Never confuse these two groups of APIs:

| API | Contains the real secret? | Intended for |
|---|---:|---|
| `getResultValue()` | Yes | Passing data to the service requiring authentication |
| `getInput()` | Possibly | Never for display or logging |
| `getMaskedInput()` | Does not show original characters | Rendering while typing |
| `getMaskedResultValue()` | Does not show original characters | Rendering after confirmation |
| `getMaskCharacter()` | No | Checking the configured mask character |

The following code leaks the secret even though the user entered it through a masked prompt:

```java
// DO NOT DO THIS: printing the raw value to the terminal.
return "Got token: " + context.getResultValue();
```

The following code uses only the masked version for display:

```java
return "Token received: " + context.getMaskedResultValue();
```

In business commands, the best practice is usually not to echo the token back at all, even masked. Simply return a status such as `Token updated.`.

## 5. Do not let custom renderers leak the value

`StringInput` allows setting a custom renderer via `setRenderer(...)`. When customizing the UI, the renderer receives the entire context, including raw values. Therefore, you must explicitly use the masked APIs.

```java
import java.util.List;
import java.util.Objects;

import org.jline.utils.AttributedString;

input.setRenderer(context -> {
    String visibleValue = context.getResultValue() != null
            ? context.getMaskedResultValue()
            : context.getMaskedInput();

    String display = Objects.toString(visibleValue, "");
    return List.of(new AttributedString(context.getName() + ": " + display));
});
```

A renderer must never call `getResultValue()` or `getInput()` to concatenate into a display string. Do not serialize the entire context, do not call `toString()` on objects that may hold secrets, and do not place raw values into template models for debugging.

If no UI customization is needed, use the default renderer/template and keep `setPrintResults(false)` to avoid printing results when the component completes.

## 6. Using StringInput in ComponentFlow

When a command has multiple steps, `ComponentFlow` lets you compose inputs into a wizard. `StringInputSpec` supports `maskCharacter(...)` just like the standalone component.

```java
ComponentFlow flow = componentFlowBuilder.clone()
        .reset()
        .withStringInput("apiToken")
            .name("API token")
            .maskCharacter('*')
            .storeResult(false)
            .and()
        .build();
```

`storeResult(false)` disables automatically copying the input step's result into the parent `ComponentContext`. The value still exists in the input step's context and can be read by handlers; handlers must therefore also follow the rule of never logging or displaying the real value.

`storeResult` defaults to `true`. For sensitive data, consider disabling shared context storage if subsequent steps do not need access to the secret. If a later step needs the secret, pass it only to the required service and avoid keeping it in flow-wide shared variables.

## 7. The terminal must support interactive input

`StringInput` is an interactive component that needs to read keystrokes from a terminal. It is appropriate when the user runs the shell inside a terminal with direct input.

Scenarios to verify:

| Environment | Handling |
|---|---|
| Standard interactive terminal | Open `StringInput` and use a mask character |
| Terminal over SSH | Test prompting and masking on an actual remote terminal |
| IDE terminal | Test typing, deleting, pasting, and verify output does not leak secrets |
| Redirected input/output | Do not assume an interactive prompt can be opened |
| Script or CI without a TTY | Do not invoke `StringInput`; use a non-interactive secret source |
| Simulated terminal in tests | Feed test input and verify masked output |

JLine and Spring Shell inspect terminal/TTY capabilities in the component infrastructure, but merely having a `TERM` variable or terminal name does not prove the user has an interactive TTY. Check how the application is launched and test in the target deployment environment.

If a masked prompt cannot be guaranteed, never fall back to reading secrets with `System.in` or `Scanner` with default echo. Reject the interactive operation or switch to a non-interactive secret mechanism.

## 8. Alternatives for non-interactive mode

Scripts, cron jobs, and CI/CD pipelines do not have a user sitting at a prompt. In those environments, do not invoke `StringInput` to wait for input.

Prioritize these alternatives based on your deployment architecture:

1. **Secret manager:** fetch secrets using workload identity or the runtime environment's authentication mechanism.
2. **Protected secret mount/file:** the deployment platform mounts a file with restricted permissions; the command reads the file and never prints its contents.
3. **Controlled input stream:** the pipeline passes the secret over a dedicated file descriptor or protected stdin if the application defines an explicit input contract.

Never default to passing secrets via `--password=...`. Environment variables are not an ideal secret store either: they can be accessed by processes with the same privileges, diagnostic tools, or system dumps. Use environment variables only when the deployment platform has proper provisioning and protection controls.

It is best to separate two commands or two adapters:

```text
credential set-token
  -> masked StringInput
  -> CredentialService

credential set-token-from-provider --provider=deployment-secret
  -> SecretProvider
  -> CredentialService
```

Both paths call the shared business service. That way, token storage and validation logic do not depend on the terminal or pipeline.

## 9. Security limitations of masking

Masking makes it harder for someone nearby to see what the user is typing. It does not encrypt data and does not protect secrets against all collection vectors.

Masking does not prevent:

- The secret remaining in JVM memory after input.
- Debuggers, heap dumps, or privileged monitoring tools reading objects containing the secret.
- Screen recordings, remote desktop recordings, or OS-level input capture tools.
- The application itself writing the secret to logs, exceptions, telemetry, or temp files.
- Anyone with read access to persisted storage accessing the secret after the service receives it.

`StringInputContext.getResultValue()` returns a `String`. Because Java `String` is immutable, the application cannot overwrite the object's contents the way it can with a character array. Limit the lifetime and scope of references, and avoid caching or retaining the context longer than needed. For strict memory protection requirements, design APIs accepting `char[]` or use a dedicated secret provider; terminal masking does not provide memory zeroization.

## 10. Never store secrets in command history, logs, or exceptions

Practical rules:

- Never declare passwords/tokens as positional arguments or command options.
- Never set a secret as `defaultValue` on `StringInput`.
- Never print `getResultValue()` or `getInput()`.
- Never write secrets to loggers, audit events, tracing tags, metric labels, or telemetry.
- Never append secrets to exception messages.
- Never serialize a context containing secrets for debugging.
- Never write secrets into config files committed to version control.
- Never store raw secrets in shared `ComponentContext` unnecessarily.
- Never put secrets into filenames, job names, or correlation IDs.

When auditing credential changes, log only the event and safe metadata, for example:

```text
event=credential.updated
account=service-catalog
actor=operator-17
source=interactive-terminal
result=success
```

Never log tokens, passwords, or hashes of secrets in standard logs. Storing a fingerprint should only be done when there is a clear business requirement and guessing risks have been evaluated.

## 11. Validating input without exposing secrets

Secrets must still be validated before being stored or used. You can validate:

- Whether the value is empty or whitespace-only.
- Whether the length falls within system limits.
- Whether the format matches the credential type.
- Whether the token authenticates against the target service.
- Whether the credential holds the required permission scope.

Error messages should describe only the failure category without echoing the entered value:

```java
if (token == null || token.isBlank()) {
    return "Token cannot be empty.";
}

if (token.length() > MAX_TOKEN_LENGTH) {
    return "Token exceeds the maximum allowed length.";
}

try {
    credentialService.validateAndReplace(token);
    return "Token updated.";
}
catch (CredentialRejectedException ex) {
    return "Token is invalid or rejected.";
}
```

Do not automatically `trim()` or alter secret contents unless the protocol specifies it. Some credentials treat whitespace as part of the value. Format validation and normalization must match the authentication system's contract.

## 12. Testing masking and data flows

Do not test only that the component displays `*`. Verify that the secret does not appear in any other outputs.

| Case | What to verify |
|---|---|
| Normal token entry | Typed characters are obscured by the mask character |
| Deleting and editing input | Displayed characters remain masked |
| Confirming input | Service receives the real value exactly once |
| Component output | Does not automatically print the raw value to the console |
| Command result | Shows status only, no secret |
| Custom renderer | Uses only `getMaskedInput()` or `getMaskedResultValue()` |
| ComponentFlow | Secret is not copied to parent context when `storeResult(false)` is set |
| Empty input | Command stops or reports an error without calling the service |
| Cancelled operation | Credential is not updated |
| No TTY | Does not fall back to plain-text input |
| Logs and exceptions | Contain no secrets or raw input contents |
| Non-interactive run | Uses protected secret provider/file/stream |

In tests, use a dummy sentinel string such as `TEST-SECRET-DO-NOT-LEAK`. After running the command, assert that captured output, logs, and exception messages do not contain that string. Never use real credentials in tests or screenshots.

## 13. Common mistakes

| Symptom | Cause | Resolution |
|---|---|---|
| Typed characters appear in plain text | Forgot `setMaskCharacter(...)` or used a plain input | Use `StringInput` and set the mask before `run()` |
| User sees the token after finishing input | Component/command printed results or command returned raw value | Use `setPrintResults(false)` and return status only |
| Logs contain the token | Logged `getResultValue()`, `getInput()`, or exception with raw input | Strip secrets from logs and sanitize error messages |
| Token appears in history | Passed token as a command option | Prompt separately with masking |
| Secret appears in custom renderer | Renderer read raw fields from context | Use `getMaskedInput()` and `getMaskedResultValue()` |
| Secret stored in flow context | `storeResult` is enabled by default | Use `storeResult(false)` when later steps do not need the value in parent context |
| Command hangs in CI | Component waits for interactive user input | Select a non-interactive secret provider |
| Script cannot enter secret | Script runner has no interactive terminal session | Mount a secret file or use a protected provider/stream |
| Assuming `*` encrypts the secret | Confused visual masking with data protection | Control logging, memory, storage, and access permissions separately |

## 14. Checklist before accepting sensitive data

- [ ] Identified which data genuinely needs terminal input.
- [ ] Secrets are never passed in command arguments or positional parameters.
- [ ] Uses `StringInput` with `setMaskCharacter(...)` set before running.
- [ ] Secrets are never placed in default values.
- [ ] Component result printing is disabled when display is unnecessary.
- [ ] Command returns only status messages, never the real value.
- [ ] Renderers read only masked context fields.
- [ ] Secrets are never written to logs, exceptions, telemetry, or audit payloads.
- [ ] Interactive TTY is clearly separated from non-interactive scripts/CI.
- [ ] Never falls back to plain-text input when masking is unavailable.
- [ ] A protected secret provider or secret file exists for automation.
- [ ] Memory retention time and reference scope for secrets are minimized.
- [ ] Tested that outputs/logs do not contain a sentinel secret.
- [ ] Verified access controls and credential storage policy after input.

## References

1. [Spring Shell 3.3 – `StringInput` API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/StringInput.html) – `setMaskCharacter`, `setPrintResults`, and renderers.
2. [Spring Shell 3.3 – `StringInputContext` API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/StringInput.StringInputContext.html) – raw result, masked input, and masked result.
3. [Spring Shell 3.3 – `StringInputSpec` API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/flow/StringInputSpec.html) – `maskCharacter` and `storeResult` in ComponentFlow.
4. [Spring Shell 3.3 – Components: String Input](https://docs.spring.io/spring-shell/reference/3.3/components/ui/stringinput.html) – using the text input component for sensitive input.
5. [JLine 3 – Line Reader](https://jline.org/versions/3.x/docs/line-reader/) – `readLine` supporting a mask character when reading passwords.
6. [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) – stripping or masking passwords, access tokens, and sensitive data from logs.
7. [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) – managing, provisioning, and protecting secrets in applications and deployment environments.

`StringInput` lets users enter secrets without displaying individual characters on the terminal. Treat masking as a UI safeguard: forward the real value only to the service that needs it, never print or log it, and choose a protected secret provider for runs without an interactive terminal.
