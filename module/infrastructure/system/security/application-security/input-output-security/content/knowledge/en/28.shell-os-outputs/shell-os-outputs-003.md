# Allowlisting Commands, Options, and Paths

In the `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY` module, applications sometimes need to invoke operating system programs to convert documents, generate thumbnails, inspect files, compress data, or perform operational tasks. If a request can dictate the executable, options, or input/output paths, untrusted data can alter process behavior, read/write outside permitted boundaries, or expose data.

A secure design requires three independent allowlists. A **command allowlist** determines which programs the application is permitted to run. An **option allowlist** determines which flags and parameter values are allowed for each task. A **path allowlist** determines which files or directories the process is permitted to read or write. These three layers complement one another: calling a fixed executable can still be dangerous if an argument causes the program to load a plugin; a valid option can still point to a secret file; a path within an allowed directory can still be interpreted as an option if placed in the wrong position.

The core principle is that the request only selects a predefined business operation. The server maps that operation to server-controlled executables, options, and storage objects/paths. Pass arguments using a process creation API without a shell; validate paths against configured roots; and restrict process environment, privileges, execution time, and output. Never concatenate input into a command string, and never treat escaping alone as a security boundary.

## 1. Distinguishing Commands, Options, Arguments, and Paths

When invoking a program, distinguish the following components:

| Component | Meaning | Trusted Source |
|---|---|---|
| Executable/command | The program being launched | Fixed mapping in server configuration |
| Option/flag | Alters program mode or behavior | Approved flag list per operation |
| Option value | Value accompanying a flag, e.g., output format | Enum/allowlist or dedicated parser |
| Positional argument | Data processed by the program | Contract-validated value |
| Input path | Source file | Authorized object ID mapped to internal storage key/path |
| Output path | Where results are written | Server-generated temp path/name in output root |
| Working directory | Directory where the process starts | Fixed directory configured by the server |
| Environment | Environment variables inherited by the process | Minimal variable set constructed by the server |

There is no generic concept of a "sanitized command string." One string might be an executable name in one position, an option in another, or a path in a third. Each category requires its own policy.

For example, a request should only request an operation such as `createPdfPreview` with defined `objectId` and `format`. The request must not send program names, shell fragments, arbitrary options, or absolute paths for the server to execute.

## 2. Command Allowlist: Run Only Predefined Programs

A command allowlist maps an API-exposed operation key to a fixed executable. Never accept an executable name or executable path from the client.

Mapping example:

| Operation Key | Internal Executable | Purpose |
|---|---|---|
| `createPdfPreview` | Absolute path to deployed converter | Generate preview from inspected PDF |
| `scanDocument` | Absolute path to deployed scanner | Scan file per policy |
| `makeThumbnail` | Absolute path to deployed image processor | Generate thumbnail per fixed profile |

Rules:

- The operation key must be a server-side enum or allowlist.
- The executable path is deployment configuration controlled by administrators, not a request parameter.
- Prefer absolute paths to installed binaries with protected write permissions.
- Never look up executables from the current directory or upload directory.
- Do not rely on the process's default `PATH` to resolve critical binaries.
- Never allow users to upload executables, scripts, plugins, or configs and execute them under a service account.
- Do not use command aliases or short command names if they can be shadowed by another executable in `PATH`.
- Restrict write permissions on binaries, installation directories, and configuration files.
- Log the operation key and tool version for auditing.

Code mapping example:

```typescript
const COMMANDS = {
  createPdfPreview: "/usr/local/lib/app-tools/pdf-preview",
  scanDocument: "/usr/local/lib/app-tools/document-scanner"
} as const;

type Operation = keyof typeof COMMANDS;

function getExecutable(operation: Operation): string {
  const executable = COMMANDS[operation];
  if (!executable) {
    throw new Error("Unsupported operation");
  }
  return executable;
}
```

The paths in the example illustrate Linux configuration; Windows deployments must configure corresponding executable paths. Do not derive paths from operation names via string concatenation, because explicit mappings are easier to review and harder to substitute unintentionally.

If programs can be upgraded or binaries replaced, deployment pipelines must control ownership, ACLs/permissions, versioning, and binary integrity. An allowlist of command names is insufficient if an attacker can overwrite the binary file at the allowlisted path.

## 3. Do Not Invoke a Shell with Input-Concatenated Strings

A common critical mistake is concatenating data into a command string and passing it to a shell or command processor for parsing. Command separators, redirects, pipes, quotes, substitutions, or metacharacters can then be interpreted as shell syntax.

Unsafe pattern:

```javascript
const command = "pdf-preview --format " + requestedFormat + " " + uploadedPath;
exec(command);
```

This pattern has multiple flaws: the executable and options can be influenced by the string; paths with spaces or special characters can split incorrectly; the shell can interpret unintended syntax; and callers cannot clearly see argument boundaries.

Prefer process creation APIs that take the executable and a separate argument list with the shell disabled:

```typescript
import { execFile } from "node:child_process";

const PREVIEW_EXECUTABLE = "/usr/local/lib/app-tools/pdf-preview";

function runPreview(
  format: "png" | "text",
  inputPath: string,
  outputPath: string
): Promise<void> {
  const args = [
    "--format",
    format,
    "--output",
    outputPath,
    "--",
    inputPath
  ];

  return new Promise((resolve, reject) => {
    execFile(
      PREVIEW_EXECUTABLE,
      args,
      {
        shell: false,
        cwd: "/srv/app/worker",
        windowsHide: true,
        timeout: 15000,
        maxBuffer: 1024 * 1024
      },
      (error) => {
        if (error) {
          reject(error);
          return;
        }
        resolve();
      }
    );
  });
}
```

The example assumes the tool supports `--` to end options. Verify the documentation and version of the actual executable; not every program supports this delimiter. If unsupported, use another interface or a positional argument passing method verified safe for that tool. Even with `--`, you must validate paths and option values because the program may have its own semantics.

APIs such as `execFile` or `spawn` avoid shell parsing when configured properly, but they do not automatically prevent option injection or path traversal. Arguments are still interpreted by the target program. Therefore, command, option, and path allowlists are all required.

## 4. Argument Arrays Prevent Shell Parsing, Not Validation

When invoking a process with an argument array, each element is passed as a separate argument via the runtime API. Data containing spaces or shell characters does not automatically become shell syntax if no shell is invoked.

However, the target program can still interpret an argument starting with a hyphen as an option. For instance, a filename shaped like `--config` can be treated by the tool as a flag if placed in a positional slot without an appropriate terminator. This is option injection, which differs from shell command injection.

Principles:

- Fixed executable, never taken from the request.
- Option names are constants in code or approved configuration.
- Option values are validated by dedicated enums, ranges, or parsers.
- Positional values are validated against schema and business rules.
- If supported by the tool, place `--` before positional paths to signal end of option parsing.
- If the tool does not support `--`, use a different API, switch to a fixed working directory, and use safe reference mechanisms supported by the tool; never guess quoting rules.
- Do not let user data dictate the count or order of options.
- Never let users send an arbitrary `args` array and pass it straight to `spawn`.

Do not use shell escaping as a protective layer for argument arrays. The two mechanisms serve different purposes. Without a shell, shell metacharacters are not interpreted by a shell, yet the executable's option parser still runs.

## 5. Option Allowlist: Disallow Arbitrary Flags

Options can cause a program to change output files, load configs, load plugins, open network connections, write logs elsewhere, or run interactive modes. Therefore, never accept option names sent by clients.

Do not design APIs like:

```json
{
  "command": "converter",
  "args": ["--format", "png", "--config", "/some/path"]
}
```

Instead, the API accepts narrow business choices:

```json
{
  "operation": "createPdfPreview",
  "format": "png",
  "objectId": "file-123"
}
```

The server maps `format` to one of the permitted values and constructs the option itself. For example:

```typescript
const FORMAT_VALUES = {
  png: "png",
  text: "text"
} as const;

function getFormatOption(value: string): string {
  if (!Object.hasOwn(FORMAT_VALUES, value)) {
    throw new Error("Unsupported preview format");
  }
  return FORMAT_VALUES[value as keyof typeof FORMAT_VALUES];
}
```

Here the option name `--format` is a constant in server code; the client only picks a value from the format set. There is no `optionName` or `extraArgs` field.

Certain options should be prohibited unless there is a clear requirement and dedicated controls:

- Options selecting config files or plugins/modules.
- Options changing executable behavior or command modes.
- Options allowing arbitrary path reads/writes.
- Options enabling network access, URL fetching, or remote inputs.
- Options enabling script, macro, expression, or template execution.
- Options altering working directory, environment, or output directory.
- Options disabling checks, signatures, sandboxes, or resource limits.
- Options enabling debug/verbose output that may contain sensitive data.

For boolean options, map a validated boolean field to a fixed flag. For valued options, map a validated enum/range to a supported value. Never concatenate `--` with a user-supplied field name.

## 6. Path Allowlist Starts from Object IDs, Not Client Paths

Ideally, the API accepts an `objectId` or resource identifier, not a filesystem path. The server looks up the object record in the database, checks actor/tenant access permissions, and retrieves the storage key/path from internal metadata.

Safe flow:

1. Accept an object ID per schema.
2. Authenticate the actor.
3. Locate the object within the appropriate tenant scope.
4. Check read or processing permissions on the object.
5. Check file status (e.g., malware scan completed).
6. Retrieve the storage key from the server-side record.
7. Resolve the file within the configured storage root.
8. Pass the canonical path to the process or use a file handle if supported by the API.
9. Generate an isolated server-created output path.

Do not accept `C:\\...`, `/etc/...`, UNC paths, `../...`, or arbitrary paths from requests and validate them only with a regex. If the business logic truly requires clients to pick a file within a set of directories, let clients select a resource ID while the server maintains the registered ID → path mapping.

## 7. Root Allowlists and Path-Component Containment

If the application handles multiple storage zones, select the root via an allowlisted key:

```typescript
const STORAGE_ROOTS = {
  documents: "/srv/app/private/documents",
  images: "/srv/app/private/images"
} as const;

function getStorageRoot(kind: keyof typeof STORAGE_ROOTS): string {
  return STORAGE_ROOTS[kind];
}
```

Never accept a root path from the request. Next, verify that the canonical path lies inside the selected root. Do not use a simple `startsWith(root)`, because `/srv/app/private-evil` starts with `/srv/app/private`.

Example checking an existing file using `realpath`:

```typescript
import path from "node:path";
import { realpath, stat } from "node:fs/promises";

async function resolveExistingFileWithinRoot(
  configuredRoot: string,
  candidateFromTrustedMetadata: string
): Promise<string> {
  const root = await realpath(configuredRoot);
  const candidate = await realpath(candidateFromTrustedMetadata);
  const relative = path.relative(root, candidate);

  const escapesRoot =
    relative === "" ||
    relative === ".." ||
    relative.startsWith(".." + path.sep) ||
    path.isAbsolute(relative);

  if (escapesRoot) {
    throw new Error("Path is outside the permitted storage root");
  }

  const info = await stat(candidate);
  if (!info.isFile()) {
    throw new Error("Expected a regular file");
  }

  return candidate;
}
```

This example is strictly for existing files, and the source path must come from trusted metadata. `realpath` resolves symlinks to verify the actual target; `path.relative` compares by path components rather than string prefixes. On Windows, use the path implementation of the host OS running the service and test case-insensitive paths, drive letters, UNC paths, and separators. Never write custom path comparisons using lowercase/`startsWith`.

Containment checks do not replace filesystem permissions or protect against concurrent path modifications. If another process can swap a symlink after `realpath` and before opening the file, TOCTOU still exists. In threat models where an attacker can write to the relevant directory, use directories unwritable by attackers, OS-appropriate handle-relative/no-follow APIs, and open the file first before verifying the file handle and metadata. Do not treat the illustrative snippet as complete protection against races in concurrently modifiable directories.

## 8. Path Canonicalization and Operating System Differences

Paths have multiple representations and rules across platforms. A policy tested only on Linux can miss edge cases when deployed on Windows or when handling files uploaded by Windows clients.

Forms to account for per contract:

- `/` and `\\` separators; libraries or tools may accept both.
- Relative paths, absolute paths, drive-qualified paths, and UNC paths.
- `.` and `..` segments.
- Consecutive and mixed separators.
- Trailing dots or spaces on filenames in certain operating systems.
- Reserved device names and special system names.
- Differences in case sensitivity/case folding across filesystems.
- Unicode normalization and homoglyph characters.
- Alternate data streams or platform-specific path syntax on Windows.
- Symlinks, junctions, reparse points, and mount points.

Canonicalization must match the target OS's parser/path library and occur at the proper boundary. Do not URL percent-decode multiple times before resolving paths. Do not replace `\\` with `/` and assume all traversals are eliminated. Do not merely strip `../` substrings; separators, encodings, and platform semantics can differ.

If a field is a display filename segment, reject all separators and control characters per contract. If a field is an object ID, validate against the exact ID grammar. If a field is an internal path, only the storage service may construct and canonicalize it. Do not share a single validator across all three.

## 9. Symlinks, Junctions, and TOCTOU

A path may appear beneath the storage root as a string while pointing outside via a symlink or junction. A user-writable subdirectory can contain links to other locations. Thus, containment must evaluate the real filesystem object, not just a normalized path string.

Controls:

- Storage roots and parent directories are writable only by trusted services.
- Prevent users from creating symlinks/reparse points in areas read by processes.
- Resolve canonical paths for existing objects and verify containment.
- For file creation, create files exclusively in a controlled directory; do not overwrite existing files.
- Use no-follow/handle-relative APIs when supported by the platform and required by the threat model.
- Open files and operate via file handles rather than checking a path and reopening by name.
- Check file type, owner, permissions, and file identity per platform capabilities.
- Avoid shared temporary directories with broad write permissions.
- Never run processes with higher privileges than necessary just to read files.

TOCTOU is the time gap between checking and using. A path that is safe at check time can be altered before the process opens the file. The strongest mitigation is removing attacker write access to involved directories and using secure handles. If an executable only accepts path strings, isolate storage directories and workers to reduce the ability to alter paths during execution.

## 10. Input Paths and Output Paths Require Separate Policies

Input paths usually point to existing objects; output paths usually need to be newly created. Do not apply the exact same resolution function to both.

**Input paths:**

- Looked up from an object record after authorization.
- File must exist and be in a processable state.
- Canonical target must lie beneath an allowlisted input root.
- Restricted to vetted file types.
- Size and resource limits enforced for tool processing.

**Output paths:**

- Created in a dedicated output root, separate from the input root.
- Server-generated temporary name, never using display names or original filenames.
- Newly created in exclusive/no-overwrite mode.
- Clients cannot specify absolute directories or filenames.
- Validate output after process completion: file exists, regular file, size within limits, valid content type.
- Publish/move output to official storage only after scanning/validation.
- Clean up temporary files on process failure or timeout.

Separating input and output roots reduces the risk of a tool overwriting source files, config files, or other data. If the tool supports `--output`, its value must be a server-generated and verified output path; the option name is a constant, never taken from the request.

## 11. Do Not Let Paths Become Options

A valid path can still start with a character the executable treats as an option. This is why option parsing must be addressed alongside path containment.

- If the tool supports `--`, place it before positional paths.
- Never assume all executables support `--`; verify documentation and version.
- If unsupported, use a library/API instead of a CLI process, or pass file handles/input streams if supported by the tool.
- Do not merely prepend `./` unless the tool's and OS's path semantics are verified.
- Never let clients control the position of paths in the argument array.
- For options accepting paths, pass only server-generated and verified paths.
- Never let users send option names or extra argument lists.

Path validation and option handling are two distinct policies. A path inside the root allowlist placed in an option position can still alter tool behavior.

## 12. Working Directory and Environment Are Also Process Inputs

Even with fixed executables and args, a process can be influenced by its working directory and environment.

**Working directory:**

- Choose a fixed directory with minimal access permissions.
- Never set `cwd` from requests or filenames.
- Avoid upload directories or directories where users can create executables/configs.
- Do not rely on the web server's current working directory.
- Create an isolated temporary workspace per job if the tool requires auxiliary files.

**Environment:**

- Build an environment allowlist; pass only genuinely necessary variables.
- Set a minimal `PATH` or use absolute executable paths.
- Never inherit user-controlled variables.
- Review variables that can alter module/config/plugin lookups such as `PATH`, `HOME`, `TMPDIR`/`TEMP`, `LD_PRELOAD`, `DYLD_*`, and runtime-specific variables.
- Do not place secrets in the environment unless required by the tool; if required, limit process lifetime and never log env.
- Explicitly set locale/timezone if output parsers depend on them.
- Disable interactive modes or prompts when workers run unattended.

Environments differ across Linux, macOS, and Windows; the list above gives example categories to evaluate rather than replacing runtime-specific checks. Processes should receive the minimal environment required by the binary.

## 13. Restrict Privileges and Isolate Processes

Even when commands, options, and paths are allowlisted, the invoked program may contain bugs or parser vulnerabilities. Limit the blast radius:

- Run under a service account without administrator/root privileges.
- Grant read access only to the input root and write access only to the output/temp root.
- Do not grant read access to secrets, source code, SSH keys, or unnecessary config directories.
- Restrict network egress; disable networking if the tool does not need it.
- Limit CPU, memory, process count, file descriptors, and disk usage.
- Set a timeout for the entire job; terminate the process tree on expiration.
- Separate workers from web processes; dispatch jobs through queues with schemas and authorization.
- Use sandboxes/containers/OS isolation commensurate with the tool's risk level.
- Keep binaries and libraries updated; monitor file-format parser vulnerabilities.
- Use an isolated workspace per job to prevent cross-job reading/writing.

Do not treat default containers as complete sandboxes. Configure user namespaces, filesystem mounts, capabilities, seccomp/AppArmor or platform equivalents, network policies, and resource limits. Avoid mounting the host filesystem or Docker socket into workers unnecessarily.

## 14. End-to-End Design Example

Suppose a user requests generating a preview from an uploaded document. The API receives:

```json
{
  "operation": "createPdfPreview",
  "objectId": "file-123",
  "format": "png"
}
```

The server processes it in steps:

1. Parse the request and validate the schema: `operation` belongs to enum, `objectId` matches grammar, `format` is `png` or `text`.
2. Authenticate the caller and verify read permission for the object in the tenant.
3. Verify the object status is `CLEAN` and its detected content type is PDF.
4. Retrieve the storage key from metadata and resolve the input file within the input root.
5. Generate a random output filename in an isolated output root.
6. Select the fixed executable from the command allowlist.
7. Construct the `args` array with fixed option `--format`, allowlisted format value, fixed output option, and resolved paths.
8. Call the process API with shell disabled, minimal `cwd`/environment, timeout, and output caps.
9. Verify exit code, output file, size, content type, and scan result.
10. Store output using a new server-generated storage key, create the object record, and return the object ID/display metadata.
11. Audit the operation, actor, object ID, and outcome; do not record physical paths or sensitive payloads.

The client sends no command strings, option names, input paths, output paths, `cwd`, or environment. Every decision affecting the process is made by the server per policy.

## 15. Code Example: Command/Option Allowlist and Path Boundary

The following TypeScript illustrates the orchestration structure. Storage/authorization functions must be implemented with OS-verified adapters; never use raw request inputs as paths.

```typescript
type PreviewFormat = "png" | "text";

const COMMANDS = {
  createPdfPreview: "/usr/local/lib/app-tools/pdf-preview"
} as const;

const FORMAT_VALUES: Record<PreviewFormat, string> = {
  png: "png",
  text: "text"
};

async function createPreview(
  actor: AuthenticatedActor,
  request: {
    objectId: string;
    format: PreviewFormat;
  }
): Promise<CreatedObject> {
  const object = await objectRepository.findInTenant(
    actor.tenantId,
    request.objectId
  );

  if (!object || !canRead(actor, object)) {
    throw new NotFoundError();
  }

  if (object.scanStatus !== "CLEAN" ||
      object.detectedContentType !== "application/pdf") {
    throw new UnsupportedFileError();
  }

  const inputPath = await storage.resolveExistingInput(object.storageKey);
  const outputPath = await storage.createExclusiveOutputPath();

  const executable = COMMANDS.createPdfPreview;
  const args = [
    "--format",
    FORMAT_VALUES[request.format],
    "--output",
    outputPath,
    "--",
    inputPath
  ];

  await processRunner.run(executable, args, {
    shell: false,
    cwd: "/srv/app/worker",
    timeoutMs: 15000,
    maxStdoutBytes: 65536,
    maxStderrBytes: 65536
  });

  await outputValidator.verifyPreview(outputPath, request.format);
  return storage.publishGeneratedOutput(actor, outputPath);
}
```

This is intentionally pseudocode: `storage.resolveExistingInput` must enforce root containment and handle symlinks/handles per platform; `createExclusiveOutputPath` must generate non-overwriting server-side names; `processRunner` must constrain the process tree and environment; `outputValidator` must inspect the actual file. If the executable does not support `--`, drop that assumption and redesign positional path passing after inspecting the tool.

TypeScript types help constrain certain choices in code, but network requests remain `unknown` until runtime schema validation succeeds. Never use type assertions to bypass validation.

## 16. Windows, POSIX, and Shell Specifics

How runtimes create processes varies by OS. On POSIX, process APIs typically pass the executable and `argv` directly. On Windows, `CreateProcess` receives a command-line string and the runtime/library must serialize arguments per Windows rules; good libraries handle quoting, but applications must still use proper APIs and test on Windows.

Notes:

- Never manually join a Windows command line with spaces and quotes.
- Use runtime APIs taking separate executable/args and `shell: false` where appropriate.
- Avoid `.bat`/`.cmd` if possible; they require a command processor and have different semantics from native executables.
- Never call `cmd.exe /c`, `sh -c`, or `powershell -Command` with input-containing strings.
- For PowerShell, avoid `Invoke-Expression` and request-concatenated script strings; use process APIs/native parameter binding or fixed scripts with validated parameters.
- Check drive-qualified paths, UNC paths, device paths, separators, and reserved names.
- Verify the tool's option prefixes on each platform.
- Test Unicode, spaces, quotes, and special characters on the actual target OS.

Do not assume the same escaping rules apply to Bash, PowerShell, `cmd.exe`, and the executable's argument parser. The goal is avoiding shells; if a shell is unavoidable, the command template must be fixed and data passed through safe parameter mechanisms supported by the shell/runtime. No single quoting function is safe across all shells and positions.

## 17. If Using a Shell Is Unavoidable

Legacy systems or tools may only run through a shell. This is an exception requiring its own threat model and review.

- The command template must be a server-controlled constant.
- Never concatenate request data directly into script/command text.
- Pass values only via positional parameters or API argument binding supported and tested for that shell.
- Each value still requires schema, enum/range, and path validation.
- Do not let users supply shell fragments, expressions, variable names, or redirections.
- Do not use `eval`, `Invoke-Expression`, command substitution, or dynamic script generation.
- Both executable and shell binary must be allowlisted absolute paths.
- `cwd`/environment/permissions/timeouts/output limits must still be controlled.
- Test on the exact deployment shell/version and platform.

If safe parameter passing cannot be proven, do not execute the task with that input. Find a library API or non-shell executable mode. A shell command "quoted" by a function with unclear semantics is insufficient for approval.

## 18. Output from Processes Is Also Untrusted Data

`stdout`, `stderr`, output files, and exit codes come from external programs. Binaries can have bugs, be replaced, be compromised, or produce abnormal output from input files.

Controls:

- Limit bytes read from `stdout`/`stderr`; never buffer unboundedly.
- Never display verbatim `stderr` to clients.
- Log error codes, operation keys, exit codes, and correlation IDs; redact paths/tokens.
- Treat output as untrusted data if rendering in HTML or placing into JSON/logs.
- Verify the output file exists, is a regular file, is within size range, and matches detected content type.
- Scan/parse output before publishing.
- Do not trust exit code `0` as proof that a file is safe or valid.
- Handle partial output files on process timeout/crash.
- Clean up workspaces and temp files per lifecycle.
- Never return worker physical paths to clients.

If a process can create multiple files or symlinks, publish only the specific expected output object. Never sweep an entire output directory and publish everything the tool generated.

## 19. Timeouts, Process Trees, and Resource Limits

HTTP request timeouts do not always stop child processes. A process can spawn children that keep running after the parent is killed. Manage lifecycle per job:

- Set an overall deadline for the task.
- Kill the process tree/process group when the deadline expires.
- On Windows, consider Job Objects to constrain and terminate the entire process tree.
- On Linux, use process groups/cgroups or appropriate worker containers.
- Limit CPU, memory, process count, open files, and disk.
- Limit concurrent jobs and queue depth.
- Do not allow clients to open unbounded resource-heavy tasks without quotas/rate limits.
- Use idempotency/job IDs to prevent retries from spawning duplicate processes.
- On cancellation, stop the process and clean up temporary files.
- Monitor execution duration and timeout rates by operation key.

Do not set timeouts solely at the reverse proxy. Workers need independent deadlines because processes can keep running after client connections close. Even if a tool supports its own timeout, keep a watchdog at the supervisor layer.

## 20. Logging and Auditing Process Invocations

Auditing should answer who requested which operation, on which object, and with what outcome. There is no need to record full command lines or file data.

Appropriate log fields:

- Allowlisted operation key.
- Actor ID/tenant ID per policy.
- Object ID and output object ID.
- Tool name/version from configuration.
- Exit code, duration, timeout flag.
- Correlation/job ID.
- Result category (`success`, `validation rejected`, `process failed`).

Avoid logging:

- Secrets, tokens, signed URLs, cookies, or credential-bearing environments.
- Full physical file paths if they expose host layout.
- Full file contents or payloads.
- Unbounded `stdout`/`stderr`.
- Command strings concatenated with input.
- Raw filenames that may contain personal data or CR/LF.

Use structured logging. If displaying operations, filenames, or process messages on an HTML dashboard, encode for the HTML context. If logs are serialized via JSON, the serializer only protects JSON syntax; dashboards still need output encoding. Bound and redact before writing.

## 21. Testing Command, Option, and Path Allowlists

Tests must prove requests cannot expand the permitted set of commands, options, or paths.

### Command Tests

- Valid operations map to the exact executable absolute path.
- Unknown operations are rejected before process creation.
- Requests cannot pass arbitrary executable paths or command names.
- `PATH`/`CWD` cannot alter which binary is invoked.
- Binary/config directories cannot be overwritten by untrusted users.
- Binary version changes undergo review and re-testing.

### Option Tests

- Only enum formats/modes are accepted.
- Option names are always server-generated constants.
- Arbitrary `args`, `extraOptions`, and `flags` fields are rejected or ignored.
- Values starting with a hyphen are not interpreted as unintended options.
- `--` is relied upon only if supported by the tool/version and covered by tests.
- Disallowed config, plugin, network, shell, macro, or debug modes cannot be enabled.
- Argument count and total length are bounded.

### Path Tests

- Non-existent or cross-tenant object IDs are rejected.
- Clients cannot submit arbitrary absolute paths, UNC paths, drive paths, or storage keys.
- Traversal markers and unusual separators cannot escape the root.
- Symlinks/junctions/reparse points cannot read/write outside the root.
- Sibling prefix paths are not mistaken as inside the root.
- Unicode/case/separator paths are handled properly on supported OSes.
- Input/output roots are isolated; output never overwrites existing files.
- Race tests/permission tests match the threat model.

### Process Lifecycle and Output Tests

- Processes run with shell disabled and controlled `cwd`/environment.
- Timeouts terminate process trees and clean up temp files.
- `stdout`/`stderr` are bounded.
- Failed processes or malformed outputs are not published.
- Workers lack permissions to read secrets or write outside the workspace.
- Logs contain no tokens, signed URLs, raw payloads, or sensitive paths.
- Job retries produce no unintended duplicate side effects.

Tests should verify process invocation via a fake executable or mocked process runner while also having integration tests on each actually supported OS. Do not verify only a final command string; assert the executable, every argument, `cwd`, environment, timeout, and output policy.

## 22. Common Design Mistakes

- Concatenating command strings from client-sent operations, options, and paths.
- Using `exec` or shell commands with untrusted input.
- Allowlisting executable names while resolving binaries via an uncontrolled `PATH`.
- Letting clients send arbitrary `args` arrays and passing them to `spawn`.
- Assuming `shell: false` alone prevents option injection.
- Relying on `--` without verifying the program supports that terminator.
- Using regex to strip `../` or `..\` instead of path parsers/canonicalization.
- Comparing paths with `startsWith(root)` without checking component boundaries.
- Calling `path.normalize` alone and treating the path as safe, ignoring symlinks/TOCTOU.
- Letting clients specify `cwd`, `env`, config paths, plugins, or output directories.
- Using original filenames/display names as paths or output names.
- Running processes with root/administrator privileges or unnecessary network access.
- Failing to bound timeouts, process trees, memory, output, and concurrency.
- Returning `stderr`, stack traces, or physical paths to clients.
- Trusting exit code `0` or file extensions as sufficient to publish output.
- Skipping tests for Windows/POSIX differences and shell-specific behavior.

## 23. Implementation Checklist

- [ ] API accepts operation keys and resource IDs; never accepts command strings, executable paths, or arbitrary argument lists.
- [ ] Command allowlist maps operations to server-managed executable absolute paths.
- [ ] Binaries and config directories are protected against writes by untrusted users.
- [ ] Process API passes separate executable/argument arrays with shell disabled.
- [ ] Option names are constants; option values are validated enums/ranges.
- [ ] Positional arguments are contract-validated; `--` used only when supported by the executable.
- [ ] Paths are derived from object records after authorization, never taken directly from requests.
- [ ] Root directories are selected from server-configured allowlists; path containment uses canonical paths and component-aware comparisons.
- [ ] Symlinks, junctions, reparse points, hardlinks, and TOCTOU are evaluated per OS/threat model.
- [ ] Input root and output root are isolated; output names are server-generated and exclusively created.
- [ ] `cwd` is fixed; environment is minimal; `PATH` and runtime variables are controlled.
- [ ] Processes run with least privilege and appropriate sandbox/network/resource policies.
- [ ] Timeouts, process-tree termination, concurrency limits, and cleanup are implemented.
- [ ] `stdout`/`stderr`/file outputs are bounded, verified, and treated as untrusted data.
- [ ] Structured logs include correlation IDs, redact secrets, and omit sensitive paths/payloads.
- [ ] Tests cover command/option/path allowlists, option injection, traversal, symlinks, cross-tenant access, and OS differences.
- [ ] Output is never published before verifying type, size, scan status, and access permissions.

Command, option, and path allowlists form three distinct boundaries when an application invokes OS programs. Select executables from fixed mappings; construct options from server-side enums and constants; resolve files via authorized object IDs within permitted roots. Invoke processes using argument arrays without a shell while controlling `cwd`, environment, privileges, timeouts, and output. Path canonicalization must account for symlinks, OS differences, and TOCTOU. Test both the real executable and individual arguments and filesystem boundaries so requests cannot turn a business operation into arbitrary commands or access.
