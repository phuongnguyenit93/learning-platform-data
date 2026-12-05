# Simulating Input or Passwords Using Version-Appropriate APIs

When testing commands with prompts, tests must supply data as though a user were typing in a terminal. For passwords, tests also need to verify that the secret reaches the service without appearing in output. How you do this depends on your Spring Shell version: the 3.x line primarily simulates keyboard actions via interactive sessions, whereas Spring Shell 4.0.2 and later provides `ShellInputProvider` with separate queues for regular inputs and passwords.

Choose the API matching your project's version—do not copy 4.x examples into a 3.x project. Likewise, use only dummy secrets in tests. A test fixture may still hold a password in plaintext in memory even when the terminal masks input with `*`.

## What Do Tests Need to Simulate?

A command can accept data in several ways:

| Input Method | Example | What to Test |
|---|---|---|
| Command option/argument | `user-create --name alice` | Parser, binding, and validation |
| Text input prompt | `Username: ` | Data is supplied in order and handled properly |
| ComponentFlow | `StringInput`, `PathInput`, selector | Flow opens, accepts values, and advances to the next step |
| Password prompt | `Password: ` | Service receives the secret; output does not leak it |
| Confirmation | `Continue? [y/N]` | Default value, accept branch, and cancel branch |
| Non-interactive | Command run in CI or scripts | Does not wait on keyboard; missing input fails clearly |

Separate three concerns:

1. **Simulating input:** feeding data into a command or prompt.
2. **Verifying masking:** confirming sensitive input is not rendered in plaintext.
3. **Verifying security:** confirming secrets never leak into logs, exceptions, output, or history.

A test can succeed at the first while failing to prove the remaining two. For example, `ShellInputProvider` can feed a password into `InputReader`, yet the test must still assert that the screen and logs do not contain that password.

## Choosing the API by Spring Shell Version

| Version | Simulating Text Input | Simulating Dedicated Passwords | Primary API |
|---|---|---|---|
| Spring Shell 3.3.x/3.4.x | Yes, via interactive sessions and key sequences | No `ShellInputProvider` or separate password queue in documented 3.4 test APIs | `ShellTestClient.interactive()`, `ShellWriteSequence`, `ComponentFlow` |
| Spring Shell 4.0.0–4.0.1 | Can use interactive test session | No `ShellInputProvider` yet (added in 4.0.2) | `ShellTestClient`, `CommandContext.inputReader()` |
| Spring Shell 4.0.2 and later | Yes, via provider | Separate queue dedicated to passwords | `ShellInputProvider`, `ShellTestClient.sendCommand(provider)` |

Spring Shell 3.4 offers `ShellTestClient` to run interactive and non-interactive sessions and `ShellWriteSequence` to send text, Enter, navigation keys, or control keys. That API simulates terminal interactions at the keystroke level. The 3.4 Javadoc does not expose a provider with a dedicated password queue.

Spring Shell 4.0.2 added `ShellInputProvider` and the `ShellTestClient.sendCommand(ShellInputProvider)` overload. The provider separates `inputs` and `passwords` into two distinct `Deque<String>` queues. Starting in Spring Shell 4.x, `CommandContext.inputReader().readPassword()` reads passwords and returns `char[]`.

## Spring Shell 3.x: Sending Text Through an Interactive Session

In the 3.x line, `@ShellTest` sets up the test context. Use `client.interactive().run()` to open a shell session, then send commands and prompt answers via `writeSequence()`.

Example password prompt component built with `ComponentFlow`:

```java
import org.springframework.shell.component.flow.ComponentFlow;
import org.springframework.stereotype.Component;

@Component
class PasswordPrompt {

    private final ComponentFlow.Builder flowBuilder;

    PasswordPrompt(ComponentFlow.Builder flowBuilder) {
        this.flowBuilder = flowBuilder;
    }

    String readPassword() {
        var result = flowBuilder.clone().reset()
                .withStringInput("password")
                    .name("Password")
                    .maskCharacter('*')
                    .and()
                .build()
                .run();

        return result.getContext().get("password", String.class);
    }
}
```

`maskCharacter('*')` configures how the component displays typed characters. The real value is still returned in `ComponentContext` as a `String`; masking neither encrypts the data nor converts it into a `char[]`.

A command invoking the prompt:

```java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
class LoginCommands {

    private final PasswordPrompt passwordPrompt;
    private final AuthenticationService authenticationService;

    LoginCommands(
            PasswordPrompt passwordPrompt,
            AuthenticationService authenticationService) {
        this.passwordPrompt = passwordPrompt;
        this.authenticationService = authenticationService;
    }

    @ShellMethod(key = "login")
    public String login() {
        String password = passwordPrompt.readPassword();
        authenticationService.authenticate(password);
        return "Authenticated.";
    }
}
```

The command above illustrates the 3.x flow only. Because the value is a `String`, its contents cannot be zeroed out in memory after use. Keep its scope short, avoid storing it in singletons or session state, and never log it.

### Testing Password Entry via Key Sequences

In 3.x, an interactive session can submit a command, wait for the prompt, and then send text plus Enter:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.shell.test.ShellAssertions;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.autoconfigure.ShellTest;

@ShellTest
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_EACH_TEST_METHOD)
class LoginCommandTests {

    private static final String TEST_PASSWORD = "fake-password-123";

    @Autowired
    ShellTestClient client;

    @Test
    void passwordIsMaskedAndNotPrinted() {
        var session = client.interactive().run();
        session.write(session.writeSequence().command("login").build());

        await().atMost(2, TimeUnit.SECONDS).untilAsserted(() ->
                ShellAssertions.assertThat(session.screen()).containsText("Password"));

        session.write(session.writeSequence()
                .text(TEST_PASSWORD)
                .carriageReturn()
                .build());

        await().atMost(2, TimeUnit.SECONDS).untilAsserted(() ->
                ShellAssertions.assertThat(session.screen()).containsText("Authenticated"));

        assertThat(session.screen().lines())
                .noneMatch(line -> line.contains(TEST_PASSWORD));
    }
}
```

`writeSequence().text(...)` writes characters like terminal input; `carriageReturn()` sends Enter. The test waits for the prompt before sending the password so input does not arrive prematurely. `@DirtiesContext` helps when a test creates a long-lived interactive session; it forces Spring to create a fresh context after the method.

This test verifies the ComponentFlow interaction and captured output. It does not create a separate password channel like the 4.0.2 API. If your application invokes JLine's `LineReader` directly or uses a custom input reader, configure the matching terminal/test adapter and test it explicitly.

### Testing Text Input and Multi-Step Prompts

For a wizard asking for username followed by password, send each step in order:

```java
session.write(session.writeSequence().command("login").build());

await().atMost(2, TimeUnit.SECONDS).untilAsserted(() ->
        ShellAssertions.assertThat(session.screen()).containsText("Username"));

session.write(session.writeSequence().text("alice").carriageReturn().build());

await().atMost(2, TimeUnit.SECONDS).untilAsserted(() ->
        ShellAssertions.assertThat(session.screen()).containsText("Password"));

session.write(session.writeSequence()
        .text("fake-password-123")
        .carriageReturn()
        .build());
```

Do not send multiple lines all at once if the component alters prompts based on previous answers. Waiting for each state before sending the next step makes tests more reliable and pinpoints exactly which step failed.

### When Testing Non-Interactive Mode in 3.x

A non-interactive session executes a command with arguments; it is not meant for answering keyboard prompts. Use `client.nonInteractive(...)` in Spring Shell 3.4.2 and later; in 3.4.1 and earlier, the API uses the legacy spelling `nonInterative(...)`, retained for compatibility.

If a command requires a password yet runs in non-interactive mode, design it to fail fast and instruct the user to supply a secret provider, file, or appropriate option reference. Never block indefinitely waiting for terminal input in CI.

## Spring Shell 4.0.0–4.0.1: InputReader Exists, Password Provider Does Not Yet

Spring Shell 4.0.0 introduced `InputReader` into `CommandContext`. The API provides:

- `readInput()` and `readInput(prompt)` returning `String`.
- `readPassword()` and `readPassword(prompt)` returning `char[]`.

Programmatic command example:

```java
import java.util.Arrays;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.AbstractCommand;
import org.springframework.shell.core.command.Command;
import org.springframework.shell.core.command.CommandContext;
import org.springframework.shell.core.command.ExitStatus;

@Configuration
class LoginCommandConfiguration {

    @Bean
    Command login(AuthenticationService authenticationService) {
        return new AbstractCommand("login", "Authenticate user") {

            @Override
            public ExitStatus doExecute(CommandContext context) throws Exception {
                String username = context.inputReader().readInput("Username: ");
                char[] password = context.inputReader().readPassword("Password: ");
                try {
                    authenticationService.authenticate(username, password);
                    context.outputWriter().println("Authenticated.");
                    return ExitStatus.OK;
                } finally {
                    Arrays.fill(password, '\0');
                }
            }
        };
    }
}
```

`InputReader` existed in 4.0.0, yet the test provider with a dedicated password queue only arrived in 4.0.2. For 4.0.0–4.0.1, use interactive test sessions or configure a custom test input adapter; do not import `ShellInputProvider` from 4.0.2+ examples.

## Spring Shell 4.0.2 and Later: Using ShellInputProvider

`ShellInputProvider` is a record in package `org.springframework.shell.test`. It holds:

- `command`: the command to execute.
- `inputs`: the text input queue.
- `passwords`: the password input queue.

The builder provides `providerFor(command)`, `withInput(...)`, `withPassword(...)`, and `build()`. Then call the `client.sendCommand(provider)` overload.

```java
import org.springframework.shell.test.ShellInputProvider;
import org.springframework.shell.test.ShellScreen;
import org.springframework.shell.test.ShellTestClient;

ShellInputProvider provider = ShellInputProvider.providerFor("login")
        .withInput("alice")
        .withPassword("fake-password-123")
        .build();

ShellScreen screen = client.sendCommand(provider);
```

If a command requests multiple values, supply multiple `withInput(...)` or `withPassword(...)` arguments in the order each type is requested. Separating the two queues ensures tests deliver text and passwords through the exact channels `InputReader` reads from.

### Testing That InputReader Receives the Password Without Printing Secrets

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.doAnswer;

import java.util.Arrays;
import java.util.concurrent.atomic.AtomicReference;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.shell.test.ShellInputProvider;
import org.springframework.shell.test.ShellScreen;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.autoconfigure.ShellTest;

@ShellTest
class LoginPasswordInputTests {

    private static final String TEST_PASSWORD = "fake-password-123";

    @Autowired
    ShellTestClient client;

    @MockitoBean
    AuthenticationService authenticationService;

    @Test
    void suppliesPasswordThroughDedicatedPasswordQueue() throws Exception {
        AtomicReference<char[]> received = new AtomicReference<>();

        doAnswer(invocation -> {
            char[] supplied = invocation.getArgument(1);
            received.set(Arrays.copyOf(supplied, supplied.length));
            return null;
        }).when(authenticationService)
                .authenticate(eq("alice"), any(char[].class));

        ShellInputProvider provider = ShellInputProvider.providerFor("login")
                .withInput("alice")
                .withPassword(TEST_PASSWORD)
                .build();

        ShellScreen screen = client.sendCommand(provider);

        try {
            assertThat(received.get()).containsExactly(TEST_PASSWORD.toCharArray());
            assertThat(screen.lines()).noneMatch(line -> line.contains(TEST_PASSWORD));
        } finally {
            char[] copy = received.get();
            if (copy != null) {
                Arrays.fill(copy, '\0');
            }
        }
    }
}
```

In this test, the mock copies the password array before the command clears the original array in its `finally` block. The copy exists solely for the assertion; the test zeroes it out once verification completes. Alternatively, replace the capture with a fake service recording a non-sensitive verification flag. Never put real passwords into test fixtures.

`ShellInputProvider` is strictly a test data-feeding mechanism. Its queues hold `String` values, so test passwords still reside in plaintext on the heap. Never log the provider, never concatenate it into assertion messages, and never call `provider.toString()` for debugging.

## Be Careful with ShellInputProvider's toString()

`ShellInputProvider` is a Java record. Its generated `toString()` includes the names and values of its components, which prints both the `inputs` and `passwords` queues. Consequently, code like this can leak test passwords into logs:

```java
// Avoid: record's toString() includes input/password queues.
log.debug("Input provider: {}", provider);
```

Log only non-sensitive metadata such as the test name or command ID:

```java
log.debug("Executing shell input test for command={}", "login");
```

Never put production data, live tokens, or personal passwords inside `ShellInputProvider`. Use dummy sentinel strings, restrict access to test reports, and avoid storing raw input in snapshots.

## Verifying Masking and Verifying Password Delivery Are Separate Assertions

For components configured with `maskCharacter('*')`, tests should check:

1. The prompt is rendered.
2. The actual input reaches the authentication service.
3. The screen contains no plaintext secret.
4. If the renderer prints mask characters, the screen displays only the expected mask characters.
5. Post-authentication output reports only the outcome without echoing the password.

Do not assert that the count of `*` characters always equals the password length if the component or terminal applies a length-hiding policy. Some interfaces suppress echo entirely to avoid leaking password length. Assert against your application's renderer contract rather than assuming all versions render identically.

`ShellInputProvider` tests the `InputReader` read path through its dedicated queue. It does not by itself prove that a real terminal disables echo, that masking works in every terminal emulator, or that no keylogger is present. When security relies on TTY/JLine behavior, add acceptance tests on target terminals.

## Testing Multiple Inputs, Ordering, and Error Cases

For multi-step commands, test these scenarios:

| Scenario | Expected Outcome |
|---|---|
| Single text input | Value reaches the right prompt |
| Single password input | Value reaches the password reader; never appears on screen |
| Multiple text inputs | Each value is consumed in order |
| Multiple password inputs | Password queue is consumed in order |
| Interleaved text and passwords | Each type pulls from its corresponding queue/reader |
| Queue missing values | Test detects unprovided input instead of hanging indefinitely |
| Queue with leftover values | Test detects unconsumed data or changed flow |
| Wrong password | Service rejects; output does not reveal password |
| Service throws exception | Secret is still cleared in `finally`; error excludes secret |
| User cancels prompt | Command stops per policy without invoking service with empty data |
| Non-interactive without input | Command fails clearly or uses configured secret provider |

In Spring Shell 3.x, send one key sequence at a time and wait for the screen to transition before sending the next. In 4.0.2+, order `withInput(...)` and `withPassword(...)` to match the exact sequence in which the command calls `readInput()`/`readPassword()`, and verify queues do not get consumed out of order when new prompts are introduced.

## Distinguishing Test Frameworks from End-to-End Verification

`@ShellTest` and `ShellTestClient` test commands, inputs, and outputs inside the test context. They do not replace real-process tests for every terminal behavior.

| Test Layer | What to Verify |
|---|---|
| Service unit test | Valid/invalid passwords, policies, lockout, and credential handling |
| 3.x shell test | ComponentFlow, write sequences, prompt order, and output masking |
| 4.0.2+ shell test | Input queue, password queue, `InputReader.readPassword()`, and output redaction |
| Integration test | Spring context wiring, command registration, and real/fake services |
| Process/terminal test | Echo, PTY, Ctrl+C, encoding, prompts, and process exit in target environment |

Never pass real secrets via process arguments just to test password handling. Security tests should use dummy sentinels and assert that captured output and logs exclude those sentinels.

## Common Pitfalls

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `ShellInputProvider` fails to compile in 3.x | API was only added in 4.0.2 | Use interactive sessions and `ShellWriteSequence` in 3.x |
| 3.x test sends password before prompt appears | Sending input too early or not waiting for flow transition | Wait for prompt with Awaitility before sending text/Enter |
| Non-interactive test hangs at password prompt | Non-interactive session has no interactive input queue | Design command to accept secrets via provider/config; never wait on terminal |
| Screen displays plaintext password | Masking unconfigured on component or code echoes the value | Use `maskCharacter`, remove echo, and assert on output |
| Test passes yet service receives empty password | Test only checks prompt/output without verifying service call | Verify the service receives the expected dummy value |
| Test logs contain password | Logging `ShellInputProvider`, context, or input objects | Never log providers/contexts; log allowlisted metadata only |
| Calling `toString()` to debug provider | Record prints both inputs and passwords queues | Never stringify provider; use dummy secrets and log command name |
| Test depends on exact count of `*` characters | Assuming renderer always echoes one mask per character | Assert against the masking contract without assuming length exposure |
| Password array remains in memory after test | Test captures `char[]` without zeroing its copy | Zero out test buffers in `finally` or right after assertions |
| Test passes yet real terminal echoes password | Provider tests do not verify real terminal emulator/TTY | Add acceptance tests on target terminals |

## Workflow for Choosing a Simulation Strategy

1. Identify the exact Spring Shell version from project dependencies.
2. For 3.3.x/3.4.x, use `@ShellTest` and an interactive session sending `ShellWriteSequence`; with `ComponentFlow`, configure `maskCharacter` on sensitive inputs.
3. For 4.0.0–4.0.1, use `InputReader` for new commands, without `ShellInputProvider`.
4. For 4.0.2 and later, use `ShellInputProvider.providerFor(...)`, `withInput(...)`, `withPassword(...)`, and `client.sendCommand(provider)`.
5. Use dummy secrets only; never log the provider because `toString()` may expose the password queue.
6. Verify both the value received by the service and that screen/logs contain no secret.
7. Zero out any `char[]` copies created by the test after assertions complete.
8. Separately test missing input, wrong passwords, exceptions, and non-interactive mode.
9. Run acceptance tests on a real terminal whenever echo, masking, PTY, or key handling must be verified.

Input and password simulation capabilities vary across Spring Shell generations. 3.x supports interactive testing via keystroke sequences; 4.0.2 and later provide dedicated test channels for text and passwords. Selecting the right API ensures tests accurately mirror application flow while keeping test secrets out of output and logs.

## References

- [Spring Shell 3.4.1 — Testing Basics](https://docs.spring.io/spring-shell/reference/3.4/testing/basics.html): `@ShellTest`, interactive/non-interactive sessions, and sending key sequences with `ShellWriteSequence`.
- [Spring Shell 3.4.3 API — ShellTestClient](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/test/ShellTestClient.html): interactive and non-interactive sessions in 3.x.
- [Spring Shell 3.4.3 API — ShellWriteSequence](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/test/ShellWriteSequence.html): `text`, `carriageReturn`, `command`, navigation keys, and control keys.
- [Spring Shell 3.4.3 API — BaseStringInput](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/flow/BaseStringInput.html): `maskCharacter(Character)` for `StringInput`.
- [Spring Shell 4.0.3 — Testing](https://docs.spring.io/spring-shell/reference/testing.html): `ShellInputProvider` for supplying text inputs and passwords in tests.
- [Spring Shell 4.0.4 API — ShellInputProvider](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/test/ShellInputProvider.html): `inputs`/`passwords` queues, `providerFor(...)`, and availability starting in 4.0.2.
- [Spring Shell 4.0.4 API — ShellInputProvider.Builder](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/test/ShellInputProvider.Builder.html): `withInput(...)`, `withPassword(...)`, and `build()`.
- [Spring Shell 4.0.3 API — ShellTestClient](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/test/ShellTestClient.html): `sendCommand(ShellInputProvider)` and `sendCommand(String)`.
- [Spring Shell 4.0.4 API — InputReader](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/InputReader.html): `readInput()` and `readPassword()` returning `char[]`.
- [Spring Shell 4.0.3 API — CommandContext](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandContext.html): obtaining `InputReader` via `inputReader()`.
