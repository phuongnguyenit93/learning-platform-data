# Code Completion and API Documentation Lookup Directly in a JShell Session

JShell is an interactive tool in the JDK. Besides running Java snippets one by one, JShell supports code completion, import suggestions, inline API documentation viewing at the input position, snippet editing, and rerunning entered code. These operations help explore APIs and test ideas right inside the session.

The features in this guide belong to current JShell, introduced in the JDK in Java 9 and continuously supported in newer JDKs.

## 1. Code Completion with the Tab Key

While typing at the JShell prompt, press **Tab** after a partial Java name or JShell command. The tool can complete:

- Java identifier names such as variables, methods, classes, or packages.
- JShell command names, for example the prefix `/li` can complete to `/list`.
- Certain JShell command arguments, depending on context.

If there are multiple choices, JShell displays the matching possibilities so you can choose or type more characters to narrow the results.

For example, at the interactive prompt:

```
jshell> System.out.pr<Tab>
```

JShell can suggest names starting with `pr`, such as `print`, `printf`, and `println`. This is how you complete method names on the `System.out` object.

Code completion depends on the current context, imports, classpath, and types accessible to JShell. Tab helps enter exact names faster; it does not automatically fix all syntax errors or add libraries not yet on the classpath.

## 2. Viewing API Documentation at the Input Position

After pressing Tab to view or complete an identifier, press **Tab one more time**. If matching documentation is available, JShell displays that identifier's documentation right in the session.

Common workflow:

1. Type part of a type or method name.
2. Press Tab to see matching names.
3. Press Tab again to view documentation if JShell can provide it.
4. Continue entering arguments and evaluating the snippet.

Documentation does not necessarily appear for every name. Results depend on the context, the selected symbol, and the documentation accessible to the JDK environment. If there are multiple choices, complete the exact identifier before requesting documentation.

This is useful when you do not remember a method signature or want to check an API while experimenting. The documentation content can show descriptions and related API information without switching to a browser.

## 3. Import Suggestions for Unresolved Identifiers

When you enter an unresolved identifier, you can use **Shift+Tab then `i`** to ask JShell to suggest imports.

JShell searches for matching types based on the current classpath contents. If there are multiple suggestions, the tool numbers the choices. Enter the corresponding digit to add the import; press `0` if you do not want to add any import.

For example, `Duration` belongs to the `java.time` package, which is not in JShell's commonly used default imports. When the identifier is unresolved, the import suggestion action can propose `java.time.Duration` if that type is on the classpath.

After adding the import, you can use the short name:

```
Duration elapsed = Duration.ofSeconds(30);
elapsed.toMinutes()
```

The result of the expression `elapsed.toMinutes()` is `0` because 30 seconds is less than one minute. The example illustrates using a type after importing it; the import suggestion operation is performed with keys in an interactive session, not by a Java statement in a file.

Import suggestions only search for types accessible on the classpath. If a dependency is unavailable, JShell does not automatically download or install the library for you.

## 4. Converting Expressions into Variable or Method Declarations

JShell has Shift+Tab shortcuts that convert the current code into another declaration form:

| Key | When to use | Result |
|---|---|---|
| Shift+Tab then `v` | After a complete expression | Converts the expression into a variable declaration; the type is inferred from the result type. |
| Shift+Tab then `m` | After a complete expression or statement | Converts the content into a method declaration; if it is an expression, the return type is inferred. |
| Shift+Tab then `i` | After an unresolved identifier | Suggests imports that can resolve that identifier. |

For example, enter the expression:

```
"hello".length()
```

Then press Shift+Tab, release Shift, and press `v`. JShell converts the expression into a variable declaration with the type based on the `int` return type. The variable name generated in the converted text can be edited before evaluation.

For the expression:

```
"hello".toUpperCase()
```

Shift+Tab then `m` asks JShell to convert the expression into a method declaration. The return type is inferred from the expression's `String` type. This is a quick way to turn an experiment into a reusable callable method.

These combinations are handled at the interactive prompt. They are JShell keyboard operations, not syntax to put into Java files or automated JShell script files.

## 5. Editing Snippets in an Editor

When a snippet grows long or needs multi-line editing, use the `/edit` command to open its contents in an external editor:

- `/edit` opens active snippets that you entered or loaded with `/open`.
- `/edit <id>` edits a snippet by ID.
- `/edit <name>` edits a snippet by name.
- `/edit -all` opens all snippets, including failed, overwritten, dropped, and startup snippets.

Use `/list` to view IDs and contents before choosing the snippet to edit.

### 5.1. Configuring the Editor

The `/set editor` command configures the program used by `/edit`:

```
/set editor
/set editor <command>
/set editor -retain <command>
/set editor -wait <command>
```

`<command>` is the operating system command to launch the editor. You can add editor arguments after the program name. JShell appends the temporary file to edit at the end of the argument list.

If no editor is configured, JShell checks the `JSHELLEDITOR`, `VISUAL`, and `EDITOR` environment variables in order. If no suitable configuration or environment variable exists, the tool uses the built-in simple editor.

The `-wait` option is useful with editors that launch a separate window and return control immediately. The `-retain` option keeps the configuration for future JShell runs. See `/help /set editor` for detailed syntax.

## 6. Looking Up Commands and Shortcuts with /help

`/help` is JShell's built-in help system:

| Command | Content |
|---|---|
| `/help` | List of commands and help topics. |
| `/help <command>` | Documentation for a specific command. |
| `/help shortcuts` | Code completion and quick-action shortcuts. |
| `/help keys` | Navigation, line editing, and history operations. |
| `/help id` | How to identify and use snippet IDs. |
| `/help rerun` | How to re-evaluate previously entered snippets. |

`/?` is an abbreviation for `/help`. For example, `/? /li` displays help for commands matching that prefix. If there are multiple matches, JShell may display multiple help sections.

Distinguish two types of lookup:

- **JShell command documentation:** use `/help` to find how to use the tool's control commands.
- **Java API documentation:** use Tab identifier completion and then press Tab an additional time if documentation is available.

## 7. Reusing Snippets and Searching History

When experimenting with an API, you often need to re-evaluate just-entered code or go back to an older snippet. JShell supports:

- `/!`: rerun the most recent snippet.
- `/<id>`: rerun a snippet by ID or a range of IDs.
- `/-<n>`: rerun the nth snippet counting backward in history.
- `/history`: view the history of entered commands and snippets.
- **Ctrl+R**: reverse search in history by character string.

For example, if you just entered a test expression and want to evaluate it again, use `/!`. If you want to rerun an older declaration or expression, check its ID with `/list` and then use `/<id>`.

Rerun operations execute the snippet again. If the snippet has side effects such as writing files, sending network requests, or updating data, think carefully before rerunning.

## 8. Practical Workflow in a Session

A short workflow for exploring an API:

1. Launch JShell with `jshell --feedback concise`.
2. Enter a small expression or declaration to establish context.
3. Use Tab to complete variable, type, or method names.
4. Press Tab again to view documentation if available.
5. Use Shift+Tab then `i` when an import is needed for an unresolved identifier.
6. Use Shift+Tab then `v` or `m` to turn an expression into a declaration.
7. Use `/vars`, `/list`, and `/history` to inspect state and history.
8. Use `/edit` when multi-line editing is needed, or `/!` to rerun the most recent snippet.

Example initializing context:

```
String greeting = "Hello, JShell";
greeting.toUpperCase()
/vars
/help shortcuts
```

After declaring `greeting`, you can type `greeting.toUp` and press Tab to see matching method completions. Press Tab again if you want to view documentation. The expression result is stored in a scratch variable, so it can also be inspected with `/vars`.

## 9. Common Mistakes and How to Avoid Them

1. **Pressing Tab when not at an interactive prompt:** code completion is a keyboard action in a JShell session. Automated JShell script files cannot wait for a user to press Tab mid-execution.
2. **Expecting Tab to always yield a single result:** a prefix can match multiple identifiers. Type more characters or inspect the suggestion list.
3. **Expecting the second Tab press to always show documentation:** JShell only displays documentation when it exists and matches the current identifier.
4. **Confusing /help with full API documentation:** /help explains JShell commands and shortcuts; Java API documentation is requested through identifier completion.
5. **Assuming import suggestions download dependencies automatically:** Shift+Tab then i only suggests imports from accessible classpath contents.
6. **Using IDE shortcuts in JShell:** JShell has its own shortcut set, especially Tab and Shift+Tab combinations. Check `/help shortcuts` rather than assuming IDE shortcuts apply.
7. **Editing snippets without checking state:** after using /edit, review with /list and /vars to understand which declarations are active.
8. **Rerunning snippets with side effects:** /!, /<id>, and /-<n> execute the code one more time. Inspect the contents before rerunning.

## 10. Key Takeaways

- Tab completes Java identifiers, JShell commands, and some command arguments.
- Press Tab a second time to view documentation if available.
- Shift+Tab then `v` converts an expression into a variable declaration; Shift+Tab then `m` converts it into a method declaration.
- Shift+Tab then `i` suggests imports for an unresolved identifier based on the classpath.
- `/edit` opens snippets in an editor; `/set editor` configures the editor.
- `/help` looks up commands and shortcuts; a second Tab helps view Java API documentation.
- `/!`, `/<id>`, `/-<n>`, and Ctrl+R help repeat or find snippets in history.