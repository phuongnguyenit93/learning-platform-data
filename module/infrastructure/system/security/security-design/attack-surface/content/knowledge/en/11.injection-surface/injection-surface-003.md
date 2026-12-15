# Command injection surface: the attack surface of operating system commands

The **command injection surface** is the set of points in an application where input data can influence the construction, selection, or execution of operating system commands. Risk arises when an application concatenates untrusted data into command strings, passes data through a shell, or constructs arguments for external programs without proper semantic control.

Applications frequently invoke operating system programs to process files, compress data, convert images, generate reports, run background jobs, manage certificates, check status, or integrate operational tools. These features may reside in web servers, APIs, workers, internal services, admin tools, or CI/CD pipelines. If data from users, partners, uploaded files, configurations, or other systems reaches a command without controls, an attacker can alter program behavior or cause the process to perform unintended actions.

Attack surface management requires identifying both **data sources** and **command invocation points**. Simply searching source code for shell calls is insufficient without knowing what data can reach them; checking only form or API inputs is also insufficient without tracing downstream processing steps. The goal is to map dataflows from untrusted sources to command sinks, identifying trust boundaries, execution privileges, and assets at risk.

## What is command injection?

Command injection occurs when data is placed into a command context in a way that causes the system to interpret that data as part of execution syntax or directives. An application may intend to run a single program with a single argument, yet string concatenation or shell invocation allows data to alter how the command is parsed.

An example of a legitimate feature is generating a preview of an image file using a conversion tool. The application must pass a system-managed file path to the conversion program. If the path or options are concatenated directly into a shell command string, user-controlled data can affect how the shell parses that string. The core problem is that the boundary between data and command syntax has been blurred.

Command injection can lead to:

- Executing programs or operations outside the application's intended purpose.
- Reading, modifying, deleting, or encrypting data accessible to the process account.
- Accessing secrets, tokens, keys, or configurations in the runtime environment.
- Sending server-originated requests to network resources the application is permitted to reach.
- Altering configurations, creating background tasks, or disrupting service availability.
- Expanding impact to other systems if the process holds shared privileges or credentials.

Severity depends on process privileges, runtime environment, network reachability, isolation mechanisms, and available data. A flaw inside a sandboxed image-processing worker running with least privilege has a different blast radius than a flaw inside a worker with cloud admin rights or access to deployment secrets.

## Distinguishing command injection from argument injection

The two concepts are related but distinct:

- **Command injection:** data alters the structure or semantics of a command processed by a shell or command interpreter, potentially causing unintended commands or command chains to execute.
- **Argument injection:** data is still passed as a separate argument to a program, but the target program interprets that argument as an unintended option or directive. This can happen even when the application does not invoke a shell.

For example, an application invokes a file processing tool via a safe process-creation API and passes the file path as a separate argument. If the filename begins with a character the target program interprets as an option, the program may treat it as a flag rather than a filename. That is why values must be validated against the target program's contract, using absolute paths or an end-of-options delimiter where supported by the tool.

| Aspect | Command injection | Argument injection |
|---|---|---|
| Interpretation point | Shell or command interpreter | Invoked target program |
| Common cause | Concatenating data into command strings or invoking a shell with untrusted data | Arguments passed across proper boundaries carry unintended option semantics |
| Primary prevention | Avoid shells; pass executable and arguments separately | Argument allowlists, semantic validation, option limits, and path normalization |
| What to inspect | How the shell parses strings, quoting, and metacharacters | How the target program interprets each argument |

Do not assume that using an API that avoids a shell eliminates all risks. That greatly reduces shell-based command injection, yet the application must still control argument injection, file paths, file permissions, and target program behavior.

## Data sources that can reach a command sink

The command injection surface often begins with input data deemed harmless in one application layer that is later used to construct a command.

| Source | Example data | Why it must be tracked |
|---|---|---|
| Web forms | Filenames, hostnames, report export parameters, format choices | Users can control submitted values |
| APIs | Path/query parameters, JSON fields, headers, request bodies | Endpoints may forward data to workers or other services |
| Uploaded files | Filenames, metadata, formats, storage paths | Content and metadata can affect processing tools |
| Queues and jobs | Job names, task parameters, retry metadata | Data may come from multiple producers and be processed asynchronously |
| Configuration | Environment variables, config files, templates, deployment parameters | Configs may be modified by users or pipelines with varying privileges |
| Third-party integrations | Webhooks, synced data, resource names, URLs | External sources may not adhere to application assumptions |
| Stored data | Filenames, database records, fields imported from legacy systems | Stored data can remain untrusted when used in later commands |
| Admin tools | Search parameters, support actions, maintenance commands | Internal interfaces are not automatically trusted or exempt from controls |
| CI/CD pipelines | Branch names, tags, artifact paths, build parameters | Values from pull requests or pipeline triggers may originate from untrusted sources |

Data sources can be indirect. For example, a user uploads a file; the application saves the filename in a database; a worker runs later and uses that name to build a processing command. During review, trace data through databases, queues, caches, and intermediary services rather than inspecting only the initial request.

## Command sinks and execution points to inventory

A **command sink** is a location where data is passed into an API or mechanism capable of launching a program, shell, or OS utility. Places to look include:

- Process-creation or external-program invocation APIs in the programming language.
- Functions executing shells, command interpreters, or script runners.
- File-processing libraries that invoke native tools underneath.
- Workers, cron jobs, task schedulers, and background services.
- Plugins, extensions, hooks, or scripts loaded and executed by the application.
- Build, deploy, release, and automation runner pipelines.
- Admin tools or support portals with features to execute system tasks.
- Media, document, archive, source-code, or scientific data conversion services.

Do not search only for functions containing `execute` or `command` in their names. A library handling PDFs, images, videos, file compression, format conversion, or thumbnail generation may invoke external processes internally. Understand the implementation, configuration, and input data of those components.

## Source-to-sink model and trust boundaries

A simple diagram can represent the path from untrusted sources to a command sink:

~~~mermaid
flowchart LR
    USER[User / partner] --> INPUT[Form / API / upload]
    INPUT --> VALIDATE[Validation and business rules]
    VALIDATE --> QUEUE[Database / queue / job]
    QUEUE --> WORKER[Processing worker]
    WORKER --> BUILD[Assemble arguments or command]
    BUILD --> SINK[Process / shell / tool]
    SINK --> RESOURCE[File system / network / secrets]
    POLICY[Allowlist / fixed executable / sandbox] -. controls .-> BUILD
    IDENTITY[Service identity / least privilege] -. restricts privileges .-> SINK
    LOG[Audit / monitoring] -. observes .-> WORKER
~~~

At each boundary, answer:

1. Who can create or modify the input data?
2. Where is the data validated and normalized?
3. Is the data stored or passed through a queue before use?
4. Which component assembles the executable, options, and arguments?
5. Is a shell or interpreter involved?
6. Under what identity does the process run, and what privileges does it hold?
7. Which files, networks, secrets, or sockets can the process access?
8. What logs and evidence show which commands ran with which arguments?

Validation at entry does not replace controls at the sink. A value may be valid for a form yet invalid as a command-line option. Similarly, data stored in a database does not become trustworthy simply because it passed through storage.

## Implementation patterns that create risk

### Concatenating data into shell strings

High risk arises when an application builds a complete string and asks a shell to interpret it. If dynamic data is inserted directly, special characters or syntactic constructs can alter command parsing. Manually adding quotes or replacing a few characters is error-prone because quoting rules vary across shells, operating systems, and encodings.

The preferred remedy is to avoid invoking a shell when you only need to run a program with arguments. Pass the executable and each argument separately using the language's process-creation API. If a shell is genuinely required for a controlled task, never concatenate untrusted data into the script; use a fixed script, pass data through a separate channel, and apply strict allowlists.

### Using data as the executable name

Do not allow users or data from external systems to arbitrarily choose which program runs. The executable name should be fixed or mapped from a controlled set of choices. Avoid resolving programs via a `PATH` modifiable by an untrusted environment; prefer trusted executable paths or a locked-down execution environment.

### Using data as options

An argument may be interpreted by the target program as an option. Do not allow clients to supply free-form option strings without a clear requirement. Use enum allowlists or separate data structures, translate them into fixed server-side options, and validate values against program documentation. Where the tool supports it, use an end-of-options delimiter before passing filenames.

### Unsafe file path handling

User-submitted paths may contain directory traversal components, special characters, or names that look like options. Use server-managed resource IDs instead of accepting absolute paths from clients. Let the server map the ID to a path inside an allowed directory, normalize the path, check symlinks, and verify the final resource stays within the permitted area.

### Using script templates with interpolated variables

Template scripts, commands in YAML, or CI configurations may interpolate variables from pull requests, branches, tags, or job parameters. If variables enter a shell script, data can become syntax. Use typed task/step parameters, platform-appropriate quoting, and mechanisms that separate data from scripts; restrict runner privileges and withhold secrets from jobs processing untrusted inputs.

### Assuming escaped data is safe everywhere

Escaping is context-dependent. Escaping valid for one shell is not necessarily safe for another shell or for the target program's option parser. Encoding changes, multiple decoding layers, or string concatenation after escaping can invalidate protection. The best design keeps data and command structure separate rather than relying on manual escaping.

## Code examples: avoiding shells and passing arguments separately

The examples below illustrate the difference between risky and safer invocations. Paths are mock data; do not use examples to execute commands on out-of-scope systems.

### Python

Avoid concatenating data into a string with shell execution enabled:

~~~python
# Unsafe: data is concatenated into a shell command string
import subprocess

filename = request.args["file"]
subprocess.run("image-tool " + filename, shell=True)
~~~

Prefer passing the executable and arguments separately while mapping resource names yourself:

~~~python
import subprocess
from pathlib import Path

ALLOWED_FILES = {
    "preview-1": Path("/srv/app/uploads/preview-1.png"),
    "preview-2": Path("/srv/app/uploads/preview-2.png"),
}

def create_preview(file_id: str) -> None:
    source = ALLOWED_FILES.get(file_id)
    if source is None:
        raise ValueError("Unknown file")

    subprocess.run(
        ["/usr/bin/image-tool", "--input", str(source), "--output", "/srv/app/previews/result.png"],
        shell=False,
        check=True,
        timeout=10,
        cwd="/srv/app",
        env={"PATH": "/usr/bin:/bin"},
    )
~~~

Passing a separate argument list prevents the shell from parsing user-supplied strings. ID allowlisting prevents users from choosing arbitrary paths. Continue to control the executable, options, timeout, working directory, environment, and file permissions.

### Node.js

Avoid invoking a shell via `exec` with dynamic strings:

~~~javascript
// Unsafe: exec passes the string through a shell
const { exec } = require("node:child_process");
exec("report-tool " + userProvidedName);
~~~

Use `spawn` with a fixed executable and an argument array:

~~~javascript
const { spawn } = require("node:child_process");

const formats = new Map([
  ["pdf", "pdf"],
  ["csv", "csv"]
]);

function exportReport(format) {
  const selected = formats.get(format);
  if (!selected) throw new Error("Unsupported format");

  const child = spawn(
    "/usr/local/bin/report-tool",
    ["--format", selected, "--output", "/srv/app/exports/report.out"],
    {
      shell: false,
      cwd: "/srv/app",
      timeout: 10000,
      env: { PATH: "/usr/local/bin:/usr/bin:/bin" }
    }
  );

  child.on("error", handleProcessError);
}
~~~

Do not enable the `shell` option for dynamic data. Use a list of valid values instead of arbitrary string concatenation. In practice, handle exit codes, `stdout`/`stderr`, timeouts, and process termination; do not log sensitive data.

### Java

In Java, use `ProcessBuilder` and pass each argument separately:

~~~java
import java.util.List;

String format = requestedFormat;
if (!List.of("pdf", "csv").contains(format)) {
    throw new IllegalArgumentException("Unsupported format");
}

ProcessBuilder builder = new ProcessBuilder(
    "/usr/local/bin/report-tool",
    "--format", format,
    "--output", "/srv/app/exports/report.out"
);
builder.directory(new java.io.File("/srv/app"));
builder.redirectErrorStream(true);
Process process = builder.start();
~~~

`ProcessBuilder` does not invoke a shell by default when passing the executable and arguments as shown. However, still allowlist values and control options, timeouts, process privileges, and output handling. If an application explicitly invokes a shell or interpreter, command injection risk remains.

## Prevention in order of priority

### 1. Avoid invoking a shell if unnecessary

Prefer process-creation APIs that accept the executable and arguments separately. Never build a command string from dynamic data. If a library offers a direct API for the task (e.g., reading images, compressing files, or creating archives), consider using that API instead of calling an external program.

### 2. Fix the executable and command structure

The executable, options, working directory, and environment variables should be controlled by the application. Users should only provide business data within permitted value sets. Do not accept a free-form "command" or "arguments" field from an API unless it is a dedicated command-execution administrative product with strong controls.

### 3. Allowlist data and validate semantics

Validate by data type and purpose: enums for formats, numbers within valid bounds, resource IDs instead of paths, and object names following explicit rules. Reject invalid values rather than trying to sanitize by stripping a few characters. Validation must be repeated at trust boundaries and near command sinks.

### 4. Separate data from options

Pass each argument separately and avoid letting users control options. If the target program supports an end-of-options delimiter, use it per documentation. Normalize paths, verify the allowed root directory, and handle symlinks to prevent out-of-scope access.

### 5. Restrict process privileges

Run processes under a least-privileged service account. Do not use `root` or `Administrator` for workers handling user data unless strictly required. Restrict read/write permissions to directories, secrets, sockets, devices, and cloud resources; separate processing worker privileges from deployment privileges.

### 6. Isolate processes and limit resources

Where appropriate, use containers, sandboxes, seccomp, AppArmor, SELinux, Windows Job Objects, or platform isolation mechanisms. Limit CPU, memory, runtime, process count, file size, and network egress. Isolation does not replace eliminating command injection, but it reduces blast radius if a flaw occurs.

### 7. Control the execution environment

Set `PATH` and necessary environment variables explicitly; avoid inheriting an uncontrolled environment. Use trusted executable paths, a fixed working directory, and restricted write permissions on directories containing programs. Do not let untrusted data determine which script, interpreter, or library is loaded.

### 8. Monitor and handle safely

Log the operation, resource ID, configured executable, outcome, runtime, and initiating principal. Avoid logging the full command line if arguments may contain secrets or sensitive data. On error, return a generic message to the client and store sanitized details in internal logs. Alert when processes run too long, spawn excessive processes, or access resources outside expected behavior.

## Inventorying the command injection surface

A useful inventory links data sources to sinks and process privileges.

| Field | Content to record |
|---|---|
| Sink ID | Program invocation point identifier |
| Application / service | Component containing the command sink |
| Source | Form, API, file, queue, config, webhook, or pipeline |
| Dataflow | Path through middleware, database, worker, and transformations |
| Executable | Invoked program and trusted path |
| Invocation API | Process API, shell, script runner, or wrapper library |
| Shell involvement | Whether a shell/interpreter is used; type and justification |
| Arguments | Option structure and dynamic data passed in |
| Validation | Allowlist, schema, range, path validation, and enforcement point |
| Principal | Account or workload identity running the process |
| Permissions | File, network, secret, cloud, and process privileges |
| Isolation | Container, sandbox, OS policy, and resource limits |
| Environment | `PATH`, working directory, and granted environment variables |
| Output handling | Handling of `stdout`, `stderr`, exit code, and generated files |
| Owner | Responsible business and engineering teams |
| Evidence | Source code, configuration, tests, logs, and verification date |

Do not record secrets, tokens, or verbatim user data in the inventory. For large systems, classify sinks by exposure level: direct Internet data, authenticated user data, partner data, internal data, and data produced solely by trusted pipelines.

## Controlled discovery and assessment process

### 1. Define scope

List applications, services, repositories, workers, pipelines, environments, and owners within scope. Identify authorized test data sources, test accounts, mock data, and operating conditions. Do not attempt to run commands on out-of-scope systems or use high-privilege accounts without approval.

### 2. Locate command sinks

Review source code and configurations to find process-creation APIs, shell invocations, script runners, libraries invoking external tools, and background jobs. Inspect dependencies and internal wrappers as well; verify whether a library actually spawns processes or operates strictly in memory.

### 3. Trace data sources

For each sink, identify every parameter capable of altering the executable, options, arguments, paths, working directory, or environment. Trace data from requests, uploads, databases, queues, configs, and pipelines to the call site. Document validation steps and where data is transformed.

### 4. Identify trust boundaries

Classify data sources, who can create/modify them, intermediary services, and components executing commands. Determine which data is considered untrusted, which is only partially verified, and which is system-controlled. Do not elevate trust simply because data passed through a database or message queue.

### 5. Evaluate invocation method

Determine whether a shell is present, whether the executable is fixed, whether arguments are passed separately, whether options can be user-controlled, and how the target program interprets data. Inspect parsers, quoting, encoding, and differences across Linux, macOS, and Windows if the application is cross-platform.

### 6. Evaluate privileges and isolation

Record process identity, file permissions, secrets, network egress, working directory, `PATH`, container/sandbox settings, and resource limits. Assess the consequences if the process executes unintended actions. Prioritize sinks fed by Internet or partner sources and running with elevated privileges.

### 7. Verify with safe testing

Use test environments and mock data. Test malformed inputs, out-of-allowlist values, special filenames, disallowed arguments, timeouts, and access permissions. Do not use destructive payloads, read real data, initiate outbound connections, or execute unapproved commands. Observe that the application rejects invalid data and invokes only the defined executable/arguments.

### 8. Document, prioritize, and track remediation

Record sink, source, dataflow, executable, principal, privileges, controls, evidence, impact level, and owner. After remediation, re-verify the data path and process invocation; update the inventory when APIs, libraries, workers, pipelines, or execution privileges change.

## Example: thumbnail generation feature

An application allows users to upload images and generate thumbnails. An API receives the file, stores it in an upload store, enqueues a job, and a worker processes the image using a conversion tool.

Flow to inventory:

1. Client sends the file and metadata to the upload API.
2. API validates size, content type, and user permissions, and generates a server-managed resource ID.
3. File is saved in a dedicated upload directory without directly using the client-supplied path name.
4. Queue contains only the resource ID and allowlisted options.
5. Worker maps the resource ID to a path inside the permitted directory.
6. Worker invokes a fixed executable via a non-shell process API with configuration-derived arguments.
7. Process runs as a dedicated user with time, CPU, memory, and network restrictions.
8. Output is written to a dedicated output directory; API returns only a resource ID or permission-checked download URL.

| Component | Risk to consider | Control |
|---|---|---|
| Upload API | Filename or metadata affecting downstream processing | Server-generated resource ID, size limits, and file type verification |
| Database / queue | Untrusted data persisted and used later | Schema, allowlist, producer/consumer authorization, and source tracing |
| Worker | Data entering a command sink | Fixed executable, separate arguments, no shell, and semantic validation |
| File system | Path escaping upload/output directories | Path normalization, root check, symlink handling, and least privilege |
| Process | Processing flaws impacting host resources | Dedicated user, sandbox, timeout, resource limits, and egress controls |
| Logging | Filenames or command lines containing sensitive data | Log required metadata, mask values, and restrict log access |

This example demonstrates that controls are needed across multiple layers. Image-type allowlisting at the API is insufficient if the worker still accepts arbitrary paths; a shell-less process API is insufficient if the user still controls options or the executable.

## Prioritizing command injection risk

Not every command sink carries equal risk. Prioritize using factors such as:

- **Data source:** Internet, partner, authenticated user, administrator, or internal pipeline.
- **Degree of data control:** whether the user controls the entire value or merely selects an ID from an allowlist.
- **Invocation method:** shell with dynamic string, script template, process API with separate arguments, or direct library API.
- **Process privileges:** `root`/`Administrator`, broad service account, or restricted user.
- **Accessible resources:** secrets, databases, system files, sockets, cloud metadata, or internal networks.
- **Isolation:** sandbox, container, syscall policy, filesystem, and network restrictions.
- **Observability:** logs, audit trails, alerts, and ability to trace principal and task.
- **Business criticality:** whether the task can affect releases, customer data, or availability.

| Priority | Indicative signs | Action |
|---|---|---|
| Urgent | Untrusted data reaches a shell; process holds high privileges or accesses critical secrets/resources | Restrict or disable the execution path per incident response workflow; verify and remediate immediately |
| High | Command sink receives user/partner data with uncontrolled executable or options | Prioritize removing shell, fixing executable, allowlisting, and reducing process privileges |
| Medium | Sink uses a process API, but validation, path, option, or resource limits are incomplete | Add controls, testing, and time-bound review |
| Low | Fixed executable, controlled arguments, trusted source, least privilege, and isolation in place | Maintain monitoring and periodic review |

This is a reference prioritization framework. Organizations must adapt it to their architecture, potential impact, and risk acceptance policies.

## Testing and post-remediation verification

Command injection testing requires a defined scope, an approved environment, and non-destructive data. Verification steps can include:

- Source-to-sink tracing: which values from untrusted sources can reach the executable, options, or arguments.
- Verifying the application does not pass dynamic strings through a shell unnecessarily.
- Verifying the executable is fixed and arguments are passed separately.
- Checking that out-of-allowlist values are rejected before spawning a process.
- Checking filenames, paths, and options against the target program's rules.
- Verifying the process runs under a low-privilege user and cannot access out-of-scope resources.
- Testing timeouts, process cancellation, output limits, and exit code handling.
- Checking that logs do not leak secrets, tokens, or sensitive data.
- Reconciling runtime configuration against source code and IaC to avoid fixing only one environment.

You do not need to execute arbitrary commands to prove every flaw. You can use test doubles, mock process runners, dummy executables in test environments, or assertions inspecting argument lists and shell settings. For runtime evaluation, use only approved safe checks and stop if unexpected impact occurs.

## Maintaining the inventory as the system changes

The command injection surface shifts whenever teams add a library, tool, worker, upload feature, background job, or pipeline. Update the inventory when:

- Adding or changing process-invocation APIs or libraries that can spawn external programs.
- Adding new input sources or changing schemas/validation.
- Changing executables, options, scripts, working directories, or environment variables.
- Changing service account privileges, container images, sandboxes, or network egress.
- Adding jobs processing files, archives, media, reports, or partner-supplied data.
- Changing pipeline triggers, runners, or how build parameters are passed.
- Discovering a new command sink, untrusted data reaching a sink, or logs containing commands/secrets.

Command sink checks can be integrated into code reviews, SAST, dependency reviews, and pipelines. Automated rules can locate process/shell APIs and track taint, but findings must be verified against actual dataflows. Do not treat every process call as a vulnerability; analyze the data source, parameter passing, privileges, and purpose.

Useful metrics include number of inventoried command sinks, percentage of sinks without shells, percentage of sinks with an owner, count of sinks receiving external data, count of high-privilege processes, percentage of sinks with timeouts/sandboxes, and remediation time for unowned findings.

## Common misunderstandings

- **Only `shell=True` carries risk.** Avoiding a shell reduces shell-based command injection, yet argument injection, path abuse, and privilege flaws can still occur.
- **Escaping a few characters is enough.** Escaping rules depend on the shell, platform, and context; separating executable and arguments is far better.
- **Data from the database is trusted.** Data may originate from users or partners and remain untrusted upon reaching a command sink.
- **Only web requests are dangerous sources.** Queues, webhooks, files, configs, job parameters, and pipelines can also deliver data to commands.
- **Running in a container eliminates command injection.** Well-configured containers shrink blast radius but do not fix unsafe command construction.
- **A shell-less process API is enough.** The target program can still interpret arguments as options or special paths.
- **Running under a service account is safe.** Service accounts can hold broad rights; apply least privilege and separation of duties.
- **Internal commands do not need inventorying.** Internal APIs and admin tools can still receive untrusted data or be abused upon account compromise.
- **Seeing no strange commands in logs means no risk.** Logging may be incomplete, omit arguments, or fail to cover all workers and environments.

## Self-check

1. At which interpretation point does command injection differ from argument injection?
2. Why must both data sources and command sinks be traced when inventorying the attack surface?
3. Why is passing executables and arguments separately safer than concatenating shell command strings?
4. What risks must still be controlled when using a shell-less process API?
5. What privileges and resources must be considered when assessing the impact of a command sink?
6. Why can data passing through a database or queue remain untrusted?
7. Which application or pipeline changes should trigger an update to the command injection inventory?

## Conclusion

The command injection surface encompasses data sources capable of influencing OS command construction or execution and the command sinks receiving that data. Effective inventorying requires tracing dataflows across APIs, files, databases, queues, workers, and pipelines; identifying shells, executables, options, arguments, process privileges, and accessible resources. Prioritize avoiding shells, fixing executables, passing separate arguments, allowlisting data, restricting privileges, and isolating processes. When sinks are documented, scoped-tested, and kept current with system changes, organizations can reduce unintended execution risk and contain impact if a processing point is exploited.
