# Never pass input into Runtime.exec or template sources

## Objectives

Java applications sometimes need to invoke operating system programs to process files, generate previews, convert formats, or run administrative tasks. Applications may also use template engines to generate HTML, emails, or documents. Both cases represent execution boundaries: untrusted data can be interpreted as OS commands or as template syntax if spliced into program strings.

Using Java APIs does not automatically eliminate injection risk. `Runtime.exec`, `ProcessBuilder`, shells, template engines, and expression libraries each have their own parsing rules. Data must be separated from programs, executables/templates kept fixed, arguments passed in structured form, and execution privileges constrained.

After this lesson, you will be able to:

- Recognize command injection when input is concatenated into commands or shell commands.
- Use `ProcessBuilder` with separated executable and arguments.
- Understand why separating arguments still requires validation against the target program's semantics.
- Avoid passing input into command interpreters such as `cmd.exe`, PowerShell, or `bash`.
- Distinguish template data binding from server-side template injection (SSTI).
- Use fixed templates, context-specific output encoding, and proper sandboxes when user-authored templates are permitted.
- Test process-invocation and template-rendering paths with anomalous data.

## 1. Two injection types with the same root cause

Command injection and template injection occur in two different interpreters:

| Boundary | Data gets interpreted as | Potential consequences |
| --- | --- | --- |
| OS process or shell | Command name, options, arguments, or shell syntax | Unintended program execution, file read/write, network calls, or data destruction |
| Template engine | Directives, expressions, includes, or template syntax | Reading server data, invoking methods, accessing objects, or executing unintended behavior |

For example, an endpoint accepts a filename to generate a preview. If the application concatenates the filename into a shell command string, input can alter the command structure. If the application concatenates user content into a template source and compiles it, input can become a template engine expression.

The common principle is never letting input control program syntax. Keep programs or templates managed by the application; supply data through parameterized APIs or structured models; validate data according to intent; and restrict privileges of the executing component.

## 2. Why Runtime.exec with a command string is dangerous

Java provides `Runtime.exec` and `ProcessBuilder` to launch processes. A common mistake is concatenating input into a single string:

~~~java
String command = "convert " + userFileName + " preview.png";
Runtime.getRuntime().exec(command);
~~~

This snippet is unsafe because input can alter how the parser splits commands and arguments. `Runtime.exec`'s string tokenization does not behave identically to a shell; exact behavior also depends on the overload and platform. Developers often assume this string runs just like a terminal command, or conversely assume that without a shell every injection risk disappears.

Never rely on implicit tokenization rules for a single command string. Specify the executable and each argument separately, and validate every value against the target program's contract.

## 3. Prefer ProcessBuilder with separated arguments

`ProcessBuilder` takes a list consisting of the executable and its arguments. Each element in the list is a distinct argument; Java does not combine everything into a single command string for re-parsing.

Example:

~~~java
Path input = resolveAllowedUpload(uploadId);
Path output = createServerSideOutputPath(jobId);

ProcessBuilder builder = new ProcessBuilder(
    "/usr/bin/convert",
    input.toString(),
    "-resize",
    "1200x1200",
    output.toString()
);

builder.directory(new File("/var/empty"));
builder.redirectErrorStream(true);

Process process = builder.start();
~~~

This is an illustrative example. The executable path must be fixed per deployment environment, never accepted from requests. Input paths must come from server-managed storage mappings, never raw client filenames. Output paths should be generated from server-issued IDs or random names inside a restricted directory.

Separated arguments prevent shell metacharacters inside an argument from being interpreted by a shell when no shell is involved. However, the target program can still interpret that argument as an option, path, expression, or special resource name. Therefore, `ProcessBuilder` does not replace semantic validation.

## 4. Separating arguments does not eliminate all argument injection

Suppose a program receives a filename starting with a hyphen. Such a value can be interpreted by the target program as a flag/option rather than a filename. Likewise, an argument can contain wildcards, patterns, format strings, or special syntax interpreted by the program itself.

Mitigations:

- Use a direct library API instead of an external process whenever a library meets requirements.
- Fix the executable and control flags in code or trusted configuration.
- Pass data arguments only into positions specified by the target program.
- Validate against types and value ranges; do not merely strip a few characters.
- If the program supports an end-of-options delimiter such as `--`, place it accurately according to the program's documentation.
- Do not assume all executables support `--` or handle paths identically.
- Use server-generated absolute paths verified to reside within permitted directories.

For example, if an image size must be chosen, accept an enum such as `SMALL`, `MEDIUM`, or `LARGE` and map it to fixed arguments. Never accept arbitrary strings directly as resize parameters.

~~~java
String resizeArgument = switch (requestedSize) {
    case "SMALL" -> "320x320";
    case "MEDIUM" -> "800x800";
    case "LARGE" -> "1200x1200";
    default -> throw new IllegalArgumentException("Unsupported size");
};
~~~

The user's choice only selects one option from a predefined set. It never becomes command syntax.

## 5. Never invoke a shell to run a structured command

A severe mistake is invoking a shell with a string built from input:

~~~java
new ProcessBuilder(
    "sh", "-c",
    "convert " + userInput + " preview.png"
).start();
~~~

Or on Windows:

~~~java
new ProcessBuilder(
    "cmd.exe", "/c",
    "tool " + userInput
).start();
~~~

When invoking a shell, data can be interpreted as command substitution, chaining, redirection, quoting, variable expansion, or other shell-specific rules. Manual string escaping is highly error-prone due to multiple parser layers and cross-environment differences.

When you only need to run an executable, invoke the executable directly using `ProcessBuilder` and an argument list. Do not add `sh -c`, `bash -c`, `cmd.exe /c`, or `PowerShell -Command` simply for the convenience of string concatenation.

If business logic genuinely requires a shell script, use a static application-managed script rather than generating script source from input. Pass data through well-formatted files or input channels; restrict execution privileges and environment; and validate data inside the script under a dedicated contract.

## 6. Retrieve files via server-side identifiers, not raw paths

For file conversion or reading features, never accept arbitrary paths and forward them straight to a process. Accept an identifier, verify the user's permission on the resource, and look up the actual path from server-managed storage.

~~~java
Path storageRoot = Paths.get("/srv/app/uploads").toRealPath();
Path candidate = storageRoot.resolve(uploadRecord.storageKey()).normalize();

if (!candidate.startsWith(storageRoot)) {
    throw new SecurityException("Path is outside upload storage");
}

Path realInput = candidate.toRealPath();
if (!realInput.startsWith(storageRoot) || !Files.isRegularFile(realInput)) {
    throw new SecurityException("Invalid input file");
}
~~~

This snippet serves as an illustrative skeleton. Consider symlinks, race conditions between checking and opening files, filesystem permissions, and how storage generates keys. Where possible, use file handles or storage APIs that avoid checking a path and later reopening a path that could have changed.

Do not treat `normalize()` alone as sufficient. Canonicalize against the real filesystem, verify resource ownership, and prevent symlinks or mount points from escaping permitted directories.

## 7. Restrict privileges and resources of child processes

A command invoked safely with respect to arguments can still cause harm if the child process runs with excessive privileges or lacks resource limits.

Apply:

- Run under a dedicated least-privilege service account.
- Do not run file-processing tasks as an administrator or root unless strictly necessary.
- Restrict filesystem access to the required input/output directories.
- Restrict network egress if the program does not require network connectivity.
- Clear or restrict environment variables containing secrets.
- Use a fixed working directory, never a user-selected directory.
- Enforce timeouts and limits on CPU, memory, process count, and output size.
- Cap concurrent jobs and queue depth.
- Terminate child processes when requests/jobs are canceled or time out.
- Control stdout/stderr and never return raw output to clients.

Never wait indefinitely for a process to exit. If a process hangs or generates unbounded output, the application can exhaust threads, disk, or memory.

## 8. Managing stdout, stderr, and exit codes

Output from external processes is also untrusted data. Programs can write internal paths, version info, file contents, command lines, or sensitive data to stdout/stderr.

When integrating processes:

1. Drain stdout and stderr so full pipe buffers do not hang the process.
2. Cap captured bytes; never buffer unbounded output in memory.
3. Record exit codes and execution duration.
4. Consider the result successful only when both exit code and output satisfy the contract.
5. Never expose raw stderr to end users.
6. Redact tokens, sensitive paths, and personal data before logging.
7. Never splice output into HTML or subsequent commands without validation.

With `redirectErrorStream(true)`, stdout and stderr are merged. If error classification is needed, read both streams separately and consume them concurrently. Choose an implementation suited to your application's process-runner library.

## 9. What is template source injection?

A template engine takes a template source, parses its syntax, and renders output against a model. Safe templates are normally application-managed; user data is passed strictly as values.

Risk arises when an application splices input into template source and parses/compiles it:

~~~java
String source = "Hello " + userSuppliedText;
Template template = configuration.getTemplateFromString(source);
String output = processTemplate(template, model);
~~~

If `userSuppliedText` contains template engine syntax, the engine can interpret it as expressions, directives, or function calls rather than plain text. This is server-side template injection (SSTI).

Never compile templates from request data or user content just to display a string. Use fixed templates and pass data through the model:

~~~html
<p th:text="${displayName}">Display Name</p>
~~~

In this example, the template source is managed by the application; `displayName` is data and is escaped in an HTML text context. Never replace this by concatenating `displayName` into the template source prior to parsing.

## 10. Distinguishing template data binding from template source

| Design | User-controlled aspect | Assessment |
| --- | --- | --- |
| Fixed template, model holds values | Data values | Appropriate pattern for most applications |
| User selects a template ID from an allowlist | Choice among approved templates | Acceptable when authorization and mapping are fixed |
| User edits rich text rendered through a sanitizer | Allowed subset of HTML | Requires allowlist sanitizer and URL checks |
| User supplies template source compiled on the server | Template syntax and expressions | High SSTI risk; avoid or use a dedicated sandbox |
| User supplies expressions evaluated by an engine | Logic executed in the runtime | Unsafe if the engine can access objects, methods, or services |

Do not confuse letting users customize displayed content with letting them write template programs. If a product requires customizable templates, explicitly define what capabilities and permissions templates are allowed to use.

## 11. Selecting templates by fixed ID

If users are allowed to pick email or document templates, accept an ID and map it to an application-managed template:

~~~java
Map<String, String> templates = Map.of(
    "WELCOME", "mail/welcome",
    "RECEIPT", "mail/receipt",
    "NOTICE", "mail/notice"
);

String templateName = templates.get(requestedTemplateId);
if (templateName == null) {
    throw new IllegalArgumentException("Unsupported template");
}

Context context = new Context();
context.setVariable("displayName", validatedDisplayName);
context.setVariable("orderNumber", validatedOrderNumber);

String rendered = templateEngine.process(templateName, context);
~~~

`templateName` comes from a fixed mapping. Never use request parameters as template paths, filenames, class names, or expressions. Every template still requires appropriate output encoding for HTML, email, URLs, or target documents.

Data placed into the model must be constrained by type and business scope. Templates should never receive full request objects, entities with sensitive associations, or service containers.

## 12. When user-authored templates are genuinely required

Some systems allow customers to author email, report, or notification templates. This feature carries significantly higher risk than standard template data binding.

Before implementing, determine:

- Are templates allowed to contain conditionals and loops?
- Which object properties may be accessed?
- Are method or function calls permitted?
- Are template includes or file reads permitted?
- Are network, database, or service calls permitted?
- Can templates access secrets, sessions, environment variables, or internal objects?
- Will output be rendered in HTML, plain text, email, or another context?

If support is unavoidable, use an engine with a sandbox designed for untrusted templates. Expose only a simple, immutable data model with explicitly selected fields. Disable reflection, arbitrary method invocation, class resolution, includes from arbitrary paths, and filesystem/network access wherever configurable by the engine.

Enforce bounds on loop iterations, recursion depth, render duration, output size, and template count. Render inside a least-privilege process or worker that holds no secrets and can be terminated upon budget exhaustion. Store templates with owner, version, and review/audit controls commensurate with risk.

Never build a custom sandbox by stripping a few keywords from template source. Parsers and expression languages often have alternative syntaxes, aliases, or object-traversal paths. Use library-supported sandbox mechanisms and verify them with negative tests.

## 13. Output encoding is still required after template rendering

Template engines do not automatically make every context safe. You must know where data is placed:

| Output context | Handling |
| --- | --- |
| HTML text | Auto-escaping or `textContent` |
| HTML attribute | Attribute escaping; separate URL validation for `href`/`src`/`action` |
| JavaScript | Avoid embedding; if needed, use serializer/safe JavaScript inlining |
| URL | Parse URL, allowlist scheme/host, and encode individual components |
| CSS | Use classes or enums; avoid concatenating CSS source |
| JSON | Standard JSON serializer, accurate `Content-Type`; never concatenate JSON manually |
| Plain text/email | Use appropriate output format; never assume HTML escaping protects every format |

In Thymeleaf, use `th:text` for text and use `th:utext` only with sanitized HTML. In FreeMarker or other engines, verify auto-escaping per template mode and how escaping can be disabled. Never use raw/unescaped directives for untrusted data.

CSP can reduce the impact of certain XSS flaws in the browser, but it does not fix server-side SSTI, does not prevent command injection, and does not replace output encoding. Controls must sit at the exact interpreter and sink.

## 14. Combined example: generating a safe preview

Suppose an application needs to generate a thumbnail for an uploaded file:

~~~text
Client sends upload ID
        |
        v
Authentication and authorization
        |
        v
Look up server-managed storage key
        |
        v
Verify file type, size, and storage boundary
        |
        v
Generate server-issued output path
        |
        v
ProcessBuilder with fixed executable and argument list
        |
        v
Timeout, resource limits, and exit code check
        |
        v
Store result in separate storage
        |
        v
Render link via fixed template and output encoding
~~~

At each step, data plays a distinct role. The upload ID only identifies a resource after authorization; it is not a path. Process arguments are strictly contract values; they cannot become arbitrary options. The template name comes from a fixed mapping; displayed data passes through output encoding.

## 15. Testing command execution and template rendering

Tests must cover normal inputs, boundary inputs, and inputs attempting to alter syntax.

| Group | Test case | Expected result |
| --- | --- | --- |
| Executable | Request tries to pick a different executable | Cannot alter configured executable |
| Argument boundary | Input contains spaces, quotes, or shell characters | Remains a single data argument; creates no new command |
| Option injection | Filename starts with a hyphen | Handled per contract; does not become an unintended option |
| Path traversal | Invalid upload ID/path | Cannot access files outside storage root |
| Symlink | File link points outside directory | Rejected or handled via safe storage mechanism |
| Shell invocation | Input sent via `sh -c`/`cmd /c` | Code review/tests catch and eliminate dynamic shell invocation |
| Process timeout | Program hangs | Process is terminated within timeout |
| Resource limit | Output or result file is oversized | Bounded; does not exhaust disk/memory |
| Process output | `stderr` contains paths or secrets | Never returned raw to clients; logs are redacted |
| Template source | Input contains template syntax | Rendered as data or rejected; never compiled as source |
| Template selection | Template ID not in allowlist | Rejected |
| Expression access | Template tries to access forbidden method/object | Blocked by sandbox |
| Render budget | Template loops deeply or produces huge output | Stopped by resource budget |
| Output context | Value contains special HTML/URL/JS characters | Handled according to exact context |
| Authorization | User submits another user's file ID | Cannot process files outside authorization |

Run tests in isolated environments using stub executables or safe fixtures whenever possible. Never run destructive test payloads on developer machines or production data. Inspect actual command lines, process exit statuses, filesystem side effects, and generated DOM/responses.

## 16. Review checklist for Java code

- Is request input concatenated into `Runtime.exec` or a command string?
- Is `ProcessBuilder` used with separated executable and arguments?
- Is any shell interpreter or PowerShell invoked with dynamic strings?
- Are executables and control flags fixed in code or trusted configuration?
- Are arguments validated against the target program's semantics?
- Are filenames/paths resolved from server-managed storage keys with boundary checks?
- Do processes run with least privilege, a fixed working directory, and a clean environment?
- Are timeouts, CPU/memory/output limits, and process cleanup implemented?
- Are `stdout`/`stderr` drained, bounded, redacted, and handled safely?
- Is input concatenated into template sources or expressions and compiled/evaluated?
- Are templates fixed and supplied with a minimal data model?
- Does template selection use an ID allowlist instead of arbitrary paths?
- When user-authored templates are allowed, does the sandbox restrict objects, methods, files, network, and resources?
- Is output encoded for the HTML, attribute, JavaScript, URL, CSS, or JSON context?

Never passing input into `Runtime.exec` or template sources keeps data separate from execution syntax. For processes, use fixed executables, argument lists, contract validation, and least privilege. For templates, use application-managed sources, pass data through models, and encode at output sinks; support user-authored templates only with dedicated sandboxes and explicit limits.
