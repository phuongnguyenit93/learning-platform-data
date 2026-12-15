# Minimal Environment: Shrinking the OS Command Injection Surface When Running Child Processes

## Learning Objectives

After this lesson, learners can:

1. Explain what a **process environment** is, how child processes receive environment variables, and why inherited environments can corrupt command behavior even when no shell is used.
2. Distinguish **shell-based OS command injection**, **argument/option injection**, **PATH hijacking**, and **environment-based process manipulation**; identify intersections without conflating mechanisms.
3. Construct an **allowlist-based minimal environment** per task type, rather than copying the web server's entire environment into external tools.
4. Combine absolute executable paths, separate argv, trusted working directories, minimal environment variables, low process privileges, and resource limits.
5. Apply principles using Python `subprocess.run` and Java `ProcessBuilder`, while understanding key differences between Linux/macOS and Windows.
6. Design tests proving processes cannot see secret variables, do not alter behavior from injected `PATH`/`HOME`/runtime options, and never run outside privilege scope.

## 1. What Is a Minimal Environment?

A program can typically read **environment variables** of the process in which it runs. In common operating systems, a parent process supplies a set of name–value pairs to a child process upon creation. For example:

```text
PATH=/usr/bin:/bin
LANG=C
HOME=/srv/app
TMPDIR=/srv/app/tmp
HTTP_PROXY=http://proxy.internal.example.test:8080
APP_DATABASE_URL=...
SERVICE_TOKEN=...
```

These values **are not necessarily command arguments**, yet the invoked program can use them to decide executable lookup, library/module loading, config file reading, temporary file locations, proxy settings, or credentials.

A **minimal environment** means that before running an external tool, the application **constructs the required set of variables via explicit allowlisting**, using values from trusted configurations, instead of passing the service's entire existing environment to the child process by default.

The goal is not "every process must have exactly three variables" or "deleting all variables is always safe." The goals are:

- **Reduced controllability:** remove variables that can alter execution paths, plugins, loaders, or name resolution.
- **Reduced secret exposure:** never pass access tokens, database passwords, cloud credentials, or secrets needed only by the parent process.
- **More predictable behavior:** runtime, locale, temp directories, and config locations are explicitly set.
- **Easier privilege auditing:** each helper receives only the conditions and permissions needed for its function.

This is a defense layer within *OS command injection prevention*. It **does not** replace shell-avoidance APIs, parameter checks, resource authorization, or sandboxing.

## 2. Why Is the Environment Part of the Trust Boundary?

Suppose a backend receives a report-export request and invokes a file-compression program. On the surface, the flow only has a filename and parameters:

```mermaid
flowchart TD
    U["HTTP request / job / file"] --> V["Validation and authorization"]
    V --> P["Process launcher"]
    E["Web server environment"] --> P
    P --> C["CLI helper"]
    C --> D["Filesystem / network / output"]
```

If `Process launcher` inherits the entire environment, the helper also receives data **not visible in argv**. For example:

- `PATH` can affect programs resolved by name and child tools the helper launches itself.
- `HOME`, `XDG_CONFIG_HOME`, or `APPDATA` can cause the helper to read another account's configuration files.
- `PYTHONPATH`, `NODE_OPTIONS`, `JAVA_TOOL_OPTIONS`, or loader variables can alter the behavior of the corresponding runtime.
- `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY` can redirect network connections in proxy-aware tools.
- `TMPDIR`, `TEMP`, `TMP` can change where temporary files are written.
- `GIT_...`, `SSH_...`, `KUBECONFIG`, or cloud-specific variables can activate configurations, helpers, or credentials in those respective tools.
- `APP_DATABASE_URL` or `SERVICE_TOKEN` can leak to the child process **even though the helper does not need them**.

Not every tool recognizes all of these variables. Some variables only take effect in specific runtime versions, platforms, or conditions. **Auditing must be based on the actual executable and any subprograms it can invoke**, rather than labeling all environment variables uniformly dangerous in every situation.

### Four Distinct Attack Paths

| Risk Type | Point Where Data Becomes Control | Conceptual Example | Primary Defense |
| --- | --- | --- | --- |
| **Shell command injection** | Input concatenated into command string, interpreted by shell | `shell=True` with command string from request | Avoid shell; use argv and direct APIs |
| **Argument/option injection** | A "value" interpreted by CLI as an option flag | Filename starting with `-` | Use `--` if supported, restrict operands, understand tool syntax |
| **Executable/PATH hijacking** | Process picks wrong executable from untrusted location | Invoking `tool` via altered `PATH` | Absolute executable paths and binary file controls |
| **Environment manipulation** | CLI/runtime/loader interprets special env var | Runtime loads modules from env path | Environment allowlist, trusted config, sandboxing |

Using `subprocess.run(["tool", "arg"], shell=False)` separates argv from a shell, **but does not automatically eliminate PATH, option, environment, or resource-access risks**. That is why this lesson focuses on the child process's execution environment.

## 3. Principles for Building an Allowlist-Based Environment

Good design starts from **the task's contract**: which helper is permitted to run, which variables it needs, where values come from, and why. From there, build a **new environment** instead of calling `os.environ.copy()` and hoping all dangerous names were deleted.

Recommended process:

1. **Prefer eliminating external processes** if a language library already provides equivalent functionality and meets requirements; e.g., computing SHA-256 via the standard library is usually better than calling a CLI just to hash a file.
2. If calling a CLI is mandatory, determine the trusted executable and **absolute path** from deployment; check write permissions on the binary file and parent directories.
3. Separate the **argv list** from input data; never construct shell command strings. Verify whether the tool supports the `--` end-of-options marker.
4. Enumerate genuinely required environment variables: perhaps just locale and fixed home/temp directories, or specific runtime variables.
5. Populate values from **trusted configuration**, never copying raw strings from HTTP headers, request bodies, user files, or uncontrolled tenant configs.
6. Exclude from the child environment all secrets and control variables unneeded for the task; if a secret is required, choose a dedicated secret-passing mechanism with minimal scope and short lifetime.
7. Specify a trusted `cwd`/working directory, stdin/stdout/stderr, timeout, resource limits, and a least-privilege execution account.
8. Test realistically in the deployment environment; **minimal variables depend on the executable, OS, locale, loader, and runtime**.

```text
Web process environment                  Child environment
----------------------------------       --------------------------------
PATH=...                                LANG=C
DATABASE_URL=...                        LC_ALL=C
SERVICE_TOKEN=...                       HOME=/nonexistent
AWS_SECRET_ACCESS_KEY=...               (add only genuinely needed vars)
PYTHONPATH=...
HTTP_PROXY=...
...                                    => Inherit none of the left-side vars
```

In this pattern, `HOME=/nonexistent` is an **illustrative sentinel value for helpers needing no user config reads** on Linux. Some tools require a real home directory or write files to `HOME`; in those cases, provision a dedicated directory owned by the helper with proper file permissions and lifecycle cleanup.

## 4. Variable Groups to Consider During Auditing

| Group | Common Variables | Risk When Inherited Unnecessarily |
| --- | --- | --- |
| Executable lookup | `PATH`, `PATHEXT`, `COMSPEC` | Selects unintended program/command processor |
| Dynamic loader | `LD_PRELOAD`, `LD_LIBRARY_PATH`, `DYLD_*` vars | Alters library loading in supporting environments |
| Python runtime | `PYTHONPATH`, `PYTHONHOME`, `PYTHONSTARTUP` | Alters modules, interpreter config, or startup |
| Node.js runtime | `NODE_OPTIONS`, `NODE_PATH` | Alters flags or module resolution |
| Java runtime | `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, `CLASSPATH` | Alters JVM options/classpath depending on launch mechanism |
| Shell and scripts | `BASH_ENV`, `ENV`, `CDPATH`, `IFS` | Affects shell startup or command parsing in some shells/contexts |
| Home/config | `HOME`, `XDG_CONFIG_HOME`, `USERPROFILE`, `APPDATA` | Reads unintended configs, plugins, or state |
| Temporary files | `TMPDIR`, `TMP`, `TEMP` | Picks untrusted or shared temporary file location |
| Network | `HTTP_PROXY`, `HTTPS_PROXY`, `ALL_PROXY`, `NO_PROXY` | Alters routing/proxy in supporting tools |
| Tool-specific | `GIT_CONFIG_*`, `GIT_SSH_COMMAND`, `GIT_EXEC_PATH`, `SSH_AUTH_SOCK` | Alters Git/SSH behavior and helper invocations |
| Cloud/cluster | `AWS_*`, `GOOGLE_APPLICATION_CREDENTIALS`, `KUBECONFIG` | Passes credentials or selects accounts/clusters |
| Service secrets | `DATABASE_URL`, `SERVICE_TOKEN`, `API_KEY`, `PGPASSWORD` | Leaks secrets to child processes, logs, or errors |

**Important limitation:** Dynamic-loader variables may be ignored by the OS in *secure-execution mode*, and handling differs by platform. On Windows, DLL and executable lookup follows distinct rules; clearing `PATH` is not an absolute guarantee against DLL hijacking. In real production applications, check runtime/OS documentation and audit binary loading paths.

Do not write code filtering via a blacklist like "deleting `LD_PRELOAD` and `PYTHONPATH` is enough." The list of special names is vast, varies by tool, and can include product-specific configs. **Need-based allowlisting** is easier to control than blacklisting.

## 5. PATH and Trusted Executable Selection

The following call has two separate issues:

```python
# NEEDS REVIEW: program name is not identified by an absolute path,
# and parent process env is inherited when env is omitted.
subprocess.run(["tar", "-cf", output_archive, input_name], check=True)
```

First, Python normally asks the OS to locate the `tar` executable using a platform-dependent lookup; on POSIX, `PATH` can participate in that decision. Second, the tool itself can read other environment variables and `HOME`-dependent configs.

Approach:

```python
# Linux example; path must be verified in the real deployment.
TAR_EXECUTABLE = "/usr/bin/tar"

child_env = {
    "LANG": "C",
    "LC_ALL": "C",
    "HOME": "/nonexistent",
}

completed = subprocess.run(
    [TAR_EXECUTABLE, "--version"],
    shell=False,
    env=child_env,
    stdin=subprocess.DEVNULL,
    capture_output=True,
    text=True,
    timeout=5,
    check=True,
)
```

Calling `--version` only illustrates the launcher; it is not a business task and not a sufficient security check.

Absolute paths reduce executable lookup dependence, yet you must still check:

- Executable files and parent directories are not writable by untrusted users.
- Can the tool itself launch subprograms by name or read plugins/configs from other directories?
- Which libraries will the dynamic loader load? Are there writable directories in the search path?
- Are binaries and versions managed through controlled packages/deployments?
- If the executable can be swapped between verification and execution (*TOCTOU*), do deployment/permissions mitigate the risk?

Never assume `/usr/bin/tool` always exists on every machine or image. An absolute path must be a **verified deployment configuration**, not user-chosen data.

## 6. Python: Example Running a CLI with a Minimal Environment

An API needs to compute SHA-256 for an uploaded file. The first choice should be Python's `hashlib` to avoid spawning a process. If the system strictly requires a GNU coreutils-compatible CLI, the following illustrates **separate argv + minimal environment** on Linux:

```python
import re
import subprocess
from pathlib import Path

UPLOAD_ROOT = Path("/srv/app/uploads").resolve(strict=True)
SHA256SUM = "/usr/bin/sha256sum"  # Verified via configuration/deployment.

def sha256_for_upload(storage_key: str) -> str:
    # Storage key is server-allocated; never accept raw filesystem paths from clients.
    if not isinstance(storage_key, str):
        raise ValueError("Invalid storage_key type")
    if not re.fullmatch(r"[0-9a-f]{32}", storage_key):
        raise ValueError("Invalid storage_key format")

    input_file = (UPLOAD_ROOT / storage_key).resolve(strict=True)
    if input_file.parent != UPLOAD_ROOT or not input_file.is_file():
        raise PermissionError("File outside permitted scope")

    # All values here belong to service config, never taken from requests.
    child_env = {
        "LANG": "C",
        "LC_ALL": "C",
        "HOME": "/nonexistent",
    }

    result = subprocess.run(
        [SHA256SUM, "--", str(input_file)],
        shell=False,
        env=child_env,
        cwd=str(UPLOAD_ROOT),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=10,
        check=True,
    )
    return result.stdout.split(maxsplit=1)[0]
```

**Explanation of each guardrail:**

- `SHA256SUM` is an application-controlled absolute executable; no client-supplied binary name is looked up via `PATH`.
- `["...", "--", str(input_file)]` is **argv**; `--` has end-of-options semantics in supporting tools, preventing filenames from being treated as flags.
- `shell=False` prevents a shell from interpreting control characters in data at process creation; this is `subprocess.run`'s default behavior, stated explicitly for training clarity.
- `env=child_env` **replaces** the inherited environment with the child's allowlisted set per the `subprocess` API; never use `os.environ.copy()`.
- `cwd` is server-selected, never pointing to a user-controllable directory.
- `stdin=DEVNULL` keeps the helper from accidentally reading the service's stdin; `timeout` limits runtime.
- `capture_output` is appropriate only when output is known to be small and the tool is trusted. For CLIs with unbounded output, use streaming/size-limiting mechanisms.
- `check=True` turns non-zero exit codes into exceptions for uniform service handling; never return raw stderr/stack traces to clients.

**Limitation of the example:** `resolve()` followed by `is_file()` does not eliminate all cases of symlinks or files being swapped between check time and when the process opens the file. If files under the upload root can be modified concurrently by an attacker, protect filesystem permissions, open files safely via file descriptors, or use an appropriate sandbox/storage mechanism. A validly formatted `storage_key` also **does not prove file read authorization**; verify owner/tenant and upload status before running. These checks are not a complete sandbox.

When a tool requires `HOME` or `TMPDIR`, supply a dedicated provisioning-created directory writable only by the service/helper, such as `/srv/app/work/helper-17` with proper permissions; never let clients construct that path.

## 7. Java: ProcessBuilder and Proactive Environment Control

`ProcessBuilder` allows passing an executable with individual argv and managing a dedicated environment. Unlike concatenating a command for a shell, `ProcessBuilder.command(List<String>)` specifies command/argument elements; it **does not** mean unchecked arguments can safely be handed to the CLI.

Java 17+ example on Linux, illustrating only launching and exit-code checking:

```java
import java.io.File;
import java.io.IOException;
import java.util.List;
import java.util.Map;
import java.util.concurrent.TimeUnit;

public final class SafeCliRunner {
    public static void validateHashTool(File uploadedFile)
            throws IOException, InterruptedException {
        // uploadedFile must have permissions and scope verified beforehand.
        ProcessBuilder pb = new ProcessBuilder(
            List.of("/usr/bin/sha256sum", "--", uploadedFile.getAbsolutePath())
        );
        pb.directory(new File("/srv/app/uploads"));

        Map<String, String> env = pb.environment();
        env.clear();
        env.put("LANG", "C");
        env.put("LC_ALL", "C");
        env.put("HOME", "/nonexistent");

        pb.redirectOutput(ProcessBuilder.Redirect.DISCARD);
        pb.redirectError(ProcessBuilder.Redirect.DISCARD);
        Process p = pb.start();
        p.getOutputStream().close(); // Send EOF; do not pass service's stdin.

        if (!p.waitFor(10, TimeUnit.SECONDS)) {
            p.destroyForcibly();
            throw new IOException("CLI timeout");
        }
        if (p.exitValue() != 0) {
            throw new IOException("CLI failed");
        }
    }
}
```

The example intentionally discards the digest result to focus on **launcher/environment**. In production, if the digest is needed, read stdout with bounded mechanisms and handle stderr properly; `Redirect.DISCARD` means the application receives no result.

Key points to note:

1. `pb.environment().clear()` removes variables configured on the `ProcessBuilder` and then adds only needed ones.
2. Child environment setup happens **before** `start()`, not by deleting variables from the parent after creating the child.
3. Never use `new ProcessBuilder("sh", "-c", userInput)` or `cmd.exe /c` just for convenience; that puts the shell back into interpreting strings.
4. `--` is not a universal rule across all CLIs; read the executable's help/documentation.
5. On Windows, `ProcessBuilder` and the runtime have distinct rules for environments, executable search, and command-line quoting; **never copy a minimal Linux environment verbatim** and assume it will run properly or safely.

Invoking a process this way in Java also **does not replace authorization** for the resources it processes.

## 8. How Do Windows and POSIX Differ?

On Linux/Unix, `PATH` relates to executable lookup; tools may also use `HOME`, locale, and temp directories. On Windows, process creation, executable search paths, DLL loading, `SystemRoot`, `TEMP`, `TMP`, `USERPROFILE`, and `cmd.exe` handling have distinct characteristics.

| Aspect | Linux/POSIX | Windows |
| --- | --- | --- |
| Executable path | E.g., `/usr/bin/tool` | E.g., absolute path to deployed `.exe` file |
| Shell | `/bin/sh`, bash, zsh... | `cmd.exe`, PowerShell... |
| Command lookup | `PATH` and launcher/tool rules | Search paths and executable/file-extension handling differ |
| Common platform vars | May include `LANG`/`LC_ALL`, `HOME`, `TMPDIR` | Some tools require `SystemRoot`, `TEMP`/`TMP`, runtime config |
| Plugins/loaders | Loader, runtime, and dynamic library lookup vars | DLL search rules and platform-specific vars/configs |
| Scripts/batch | Shell scripts require an interpreter | `.bat`/`.cmd` can pull in processing via command processor |

On Windows, be especially cautious with batch/command scripts: even when a process-creation API receives an argument list, how the OS or launcher executes `.bat`/`.cmd` can trigger command-processor syntax parsing. When no shell is needed, **prefer trusted `.exe` executables** and dedicated APIs, never passing input into `cmd /c` commands.

If a helper needs `SystemRoot` or a temporary directory, pull values from **trusted deployment configuration**, verify paths and access permissions, rather than passing all of `os.environ` to "preserve compatibility." Build minimal variable sets **per OS and executable**, with integration tests on the real platform.

Do not try to solve all differences by "setting an empty PATH." That may prevent the tool from running without eliminating library/config lookup mechanisms or risks from a previously mis-selected executable.

## 9. Do Not Let Service Secrets Leak Down to Child Processes

A backend may run with many credentials: database passwords, cloud access keys, API tokens, service account info, and auth socket paths. If a child process inherits the entire environment, **any code running in the child** can read those variables, including plugins, helper scripts, or vulnerable binaries.

Therefore:

- **Never use the web server's environment as the default** for untrusted or third-party helpers.
- Pass credentials only when the task **genuinely needs them** and least privilege is designed. When possible, use a separate broker/service with short-lived credentials rather than the web server's broad credentials.
- Avoid logging full environments to stdout/stderr, diagnostic dumps, or error trackers.
- Do not treat the environment as an absolute secret vault. Depending on OS/permissions, values can appear via debugging tools, dumps, API introspection, or process metadata.
- Protect credential paths at every layer: user permissions, filesystem, container/pod runtime, secret store, CI/CD, and logging.

**Example:** A CLI generating image thumbnails does not need `DATABASE_URL` or `PAYMENT_API_KEY`. If it still receives those variables via inheritance, that is **unnecessary privilege and information exposure**, even without current proof of command injection.

## 10. HOME, TMPDIR, Working Directory, and Configuration Files

Many utilities do not just read argv. They also search for config files, plugins, templates, or temporary files using `HOME`, `XDG_CONFIG_HOME`, `TMPDIR`, or the working directory.

For example, a tool invoked with an absolute path and safe argv might still read:

```text
~/.toolrc
./tool-config.yaml
$TMPDIR/tool-work-...
```

If these locations are writable by untrusted users, the helper can ingest unexpected configs or data. With tools supporting hooks/plugins, the risk is even higher.

Principles:

1. **Fixed, trusted CWD:** never set working directory from raw input like `request["workspace"]`.
2. **Dedicated temp directory:** created/allocated by the service with restricted permissions; never use predictable filenames without safe creation mechanisms.
3. **Isolated HOME:** if the helper needs configs, supply a dedicated home containing only minimal config, unwritable by users.
4. **Never trust configs in user workspaces:** some tools automatically read configs near the file being processed; disable or restrict that feature, or sandbox the helper.
5. **Do not rely solely on path normalization:** symlinks, hardlinks, concurrent file swaps, and mounts can change paths after validation.
6. **Do not let helpers write across the system:** use a low-privilege runtime identity, an explicitly designated output directory, and controlled input/output.

An environment allowlist restricts only **variables**; it does not automatically protect the filesystem. A tool loading plugins from an attacker-writable directory remains risky even if every env var is a fixed constant.

## 11. Deployment Systems: Containers, Kubernetes, systemd, and CI

Minimal environments must be configured accurately at **two layers**:

**Layer A — the application's own environment:** the web service receives only the secrets and variables needed to operate. In containers/Kubernetes, avoid `envFrom` across shared configs/secrets if the service does not need them. In systemd, explicitly define `Environment`, `EnvironmentFile`, and appropriate sandbox/identity settings. CI/CD pipelines should not expose build-step secrets to jobs or helpers that do not need them.

**Layer B — the child process's environment:** even when the web service holds only variables it genuinely needs, a helper may **not need** them. Therefore, the launcher must still construct a **dedicated `env`** for the helper.

A web service might require `DATABASE_URL` to read data and `PAYMENT_API_KEY` to call partners, yet a preview-generation CLI needs neither. You cannot replace Layer B isolation simply by saying "we already trimmed the container's env."

Environment configuration alone does not isolate:

- **User/UID/GID and filesystem ACLs:** the helper can read files via OS permissions even with no secrets in its environment.
- **Network policy:** the helper can exfiltrate data if it has network access; proxy variables are not a firewall.
- **Container/namespaces/seccomp/AppArmor/SELinux:** can restrict OS capabilities per policy and platform; not all default containers are strong sandboxes.
- **CPU/memory/time/output limits:** prevent helpers from hanging or consuming excess resources.
- **Binary management:** versions, hashes, ownership, and plugin directories must be trusted.

Defense in depth means each layer has a clear job, never relying on a "safe" environment variable to replace all OS policies.

## 12. What a Minimal Environment Does NOT Fix Automatically

Trimming the environment is a vital layer, yet independent bug classes remain:

### 12.1. Shell Injection

```python
# UNSAFE: a minimal environment cannot fix a shell command string.
cmd = "sha256sum " + request_json["filename"]
subprocess.run(cmd, shell=True, env={"LANG": "C"})
```

Even if the environment contains only `LANG`, the shell still interprets `cmd`. Remove the shell and pass separate argv, checking filenames and permissions.

### 12.2. Option Injection

```python
# INSUFFICIENT: must still understand CLI syntax and handle operands.
subprocess.run(
    ["/usr/bin/example-tool", user_supplied_filename],
    shell=False,
    env={"LANG": "C"},
)
```

If the filename starts with `-`, a CLI can treat it as an option. For tools supporting `--`, put `--` before operands; if unsupported, enforce filename rules/explicit path specifications or use another API. Never assume every CLI accepts `--`.

### 12.3. Path Traversal and Object Authorization

```text
Filename bound/passed properly in argv
  ≠ path lies within permitted area
  ≠ caller has permission to read that file.
```

Verify permissions on the actual resource, enforce directory containment, prevent symlink races, and ensure input/output files belong to the permitted tenant/user.

### 12.4. Tools with Active Capabilities

Some CLIs can fetch URLs, run hooks, load plugins, execute scripts from config files, or make network requests from a mere "data" parameter. Even with separated argv and a minimal environment, **tool semantics can still lead to dangerous actions**. For complex tools, disable unneeded features, allowlist formats, sandbox, and restrict networking.

### 12.5. Data-to-Code at Other Sinks

CLI output rendered into HTML still needs output encoding against XSS; strings entering SQL/LDAP/XPath still need appropriate parameterization/builders; prompts sent to LLMs need untrusted documents separated from instructions and tool-permission controls. A minimal environment addresses only **one trust boundary of OS execution**.

## 13. Anti-Pattern and Fix Matrix

| Anti-pattern | Why Problematic | Fix |
| --- | --- | --- |
| `subprocess.run(command, shell=True)` with request command | Shell interprets input as command syntax | Use library or argv + `shell=False` |
| `["tool", ...]` without absolute executable | Depends on executable lookup mechanism | Deployment-managed absolute path |
| `env=os.environ.copy()` for all children | Inherits unnecessary secrets/configs/behavior | Construct new env from allowlist |
| Only `del env["LD_PRELOAD"]` | Blacklist cannot cover every tool/runtime | Need-based allowlist per helper contract |
| Letting client send `PATH`, `HOME`, `TMPDIR` | Client alters command/config/temp lookup | Fixed server config, restricted directories |
| Letting user choose arbitrary `cwd` | Tool reads configs or files from untrusted directory | Trusted CWD, controlled paths and permissions |
| Assuming `shell=False` eliminates option injection | CLI still parses argv | Check options, use `--` when supported |
| Helper runs as admin service account | Large blast radius if helper has bugs | Dedicated runtime role, least privilege, sandbox |
| Printing entire environment to debug logs | Leaks tokens and secrets | Log operation ID, status, duration; redact |
| Reusing Linux env verbatim on Windows | Variables/launchers/loaders have different requirements | OS- and tool-specific environment profile |
| Missing timeout/output limits | Resource exhaustion, hung workers | Timeouts, process monitoring, resource caps |
| "Minimal" env yet CWD holds user plugins | Still loads unintended code/configs | Disable plugins, trusted cwd, sandbox |

## 14. Code Review Checklist for Process Launchers

In every PR spawning a child process, answer:

1. **Can a library API replace the CLI?** If yes, why is a separate process still needed?
2. **Which executable runs?** Are its absolute path, owner, and version verified?
3. **Is a shell used?** If yes, why is it mandatory and how is untrusted data kept out of shell text?
4. **Which arguments are influenced by clients?** Are they parsed, bounded, allowlisted, and protected against option injection?
5. **Who decides the environment?** Is a dedicated allowlisted env constructed, or is the parent's environment accidentally copied?
6. **Which variables are truly needed?** Is there documentation explaining the purpose of each variable?
7. **Can the child see secrets?** Could tokens, DB URLs, cloud secrets, auth sockets, or file credentials leak?
8. **Are CWD, HOME, TMPDIR, and configs** in trusted directories with proper filesystem permissions?
9. **Are the child's OS account, filesystem, and network** configured with least privilege?
10. **Do timeouts, output limits, and cleanup** work when the tool errors, hangs, or is cancelled?
11. **Are Windows/macOS/Linux** tested in the exact deployment environment?
12. **Is business authorization** checked before the process reads/writes files or makes network calls?
13. **Do logs** avoid recording secrets, sensitive input data, and unfiltered stderr?
14. **Are child tools/plugins** that the executable might invoke included in the threat model?

A good launcher is typically encapsulated in a task-specific component, rather than letting individual controllers call `exec()` or `ProcessBuilder` with ad-hoc configs. Expose APIs like `renderPreview(validatedFileId)` rather than an overly broad `runCommand(program, args, env)` to the rest of the application.

## 15. Test Suite: Proving Environments Are Not Unintentionally Inherited

Run tests in an authorized environment with harmless test binaries/helpers. Never put production secrets in fixtures. You can write a **test helper** that prints variable names (without printing sensitive values) to verify the child receives only the allowlist; never run this type of test in environments holding real secrets.

| Test Case | Data/Behavior | Expected |
| --- | --- | --- |
| Baseline | Invoke helper with valid input | Succeeds with minimal env |
| Parent has fake token | Set `TEST_FAKE_SECRET=marker` in parent | Child does not receive that variable |
| Modified PATH | Parent sets `PATH` pointing to test dir | Child still runs selected absolute executable |
| Unusual runtime options | Parent has test `PYTHONPATH`/`NODE_OPTIONS`/`JAVA_TOOL_OPTIONS` | Child does not inherit unless required |
| Home config | Parent `HOME` points to home with dummy config | Helper uses server-selected home |
| Temp directory | Parent `TMPDIR` is a test directory | Helper uses controlled temp dir if needed |
| Unwanted proxy | Parent has fake `HTTP_PROXY` | Tool receives no proxy if task needs none |
| Hyphen-prefixed file | Operand named `-report.txt` | Tool does not misinterpret as option |
| Shell-like characters | Input with quotes, spaces, semicolons | Not interpreted by shell as new commands |
| Env-dependent tool | Real helper needs a confirmed variable | Add only that exact variable to allowlist |
| Missing binary | Invalid absolute executable path | Controlled failure; no fallback to another binary |
| App secret | Parent has fake `DATABASE_URL` | Absent from child env, logs, or errors |
| Untrusted CWD | Workspace has test config/plugin | Helper does not auto-read/load outside policy |
| Timeout | Test helper runs too long | Terminated on schedule; proper cleanup |
| Massive output | Helper emits excessive data | Does not exhaust RAM/logs; bounded |
| Cross-tenant file access | User A requests processing B's file | Denied before launching helper |
| Windows runtime | Windows build uses configured `.exe` | Minimal env still works without unintended shell |
| Network access | Helper attempts unauthorized network call | Blocked by network policy/sandbox |
| Worker reuse | Sequential A/B requests on same web worker | No secret/path/context leaks across process launches |

### Example Testing the Allowlist with a Test Helper

The test's goal is comparing **environment variable names** seen by the child process against the expected allowlist. In real tests, you can provide a small executable whose sole job is writing variable names and exiting, invoked via the launcher under test. Never print token or secret values.

```text
Simulated parent:
  APP_DATABASE_URL=fake-value
  TEST_FAKE_SECRET=marker
  PYTHONPATH=/untrusted/test

Expected child variable names:
  HOME
  LANG
  LC_ALL

Unexpected child variable names:
  APP_DATABASE_URL
  TEST_FAKE_SECRET
  PYTHONPATH
```

If a helper requires platform-specific variables such as `SystemRoot` on Windows, the expected list must be updated **with justification and platform testing**. This kind of test catches regressions when a developer accidentally replaces `env=allowlist` with `env=os.environ.copy()`.

## 16. Case Study Exercise: Report Compression Service

A backend receives a report export request and invokes an external archiver:

```python
# UNSAFE: example illustrating the flaw to fix.
name = request_json["name"]
archive = request_json["archive"]
command = "tar -czf " + archive + " " + name
subprocess.run(command, shell=True, check=True)
```

In deployment, the backend holds `DATABASE_URL`, `SERVICE_TOKEN`, `HOME`, `PATH`, and variables used by the reporting system. The file-processing directory holds uploaded data. A developer proposes fixing it as:

```python
# IMPROVED but INSUFFICIENT:
subprocess.run(["tar", "-czf", archive, name], shell=False, check=True)
```

**Question:** What does the proposal solve? What risks remain? Describe the target design to achieve.

**Suggested solution:**

1. The argv list and `shell=False` reduce **shell injection** risk, since no combined string is passed to a shell to parse. This is an important step forward.
2. The `tar` executable still must be specified by a **trusted absolute path** or controlled executable-selection mechanism; never trust the web server's `PATH`.
3. If `env` is omitted, the child typically inherits the parent's entire environment, including **unrelated credentials**. Use a dedicated child environment allowlist (only variables the tool genuinely needs).
4. `archive` and `name` can still be options, out-of-scope paths, symlinks, or another tenant's files. Use authorized storage keys/IDs, safe path checks, and option syntax supported by the tool version. With GNU tar, consider `--` before operands in the proper command position.
5. CWD must be service-controlled; output archives must be written to a dedicated directory, never letting clients choose arbitrary filesystem destinations or overwrite system files.
6. Restrict OS user/role, file permissions, network, CPU/memory, and file sizes/types. Archives built from symlinks or untrusted uploaded content also carry distinct data and resource risks.
7. Never log `SERVICE_TOKEN`, environments, command lines containing secrets, or unfiltered stderr. Return stable error codes and record audit events tied to verified requests/tenants.
8. Test with a parent holding fake secrets, modified PATH, filenames with spaces/leading hyphens, out-of-scope output paths, cross-tenant files, timeouts, missing `tar`, and Windows behavior if supported.

Proposed architectural flow:

```text
HTTP request
  -> validate request types and limits
  -> authenticate principal
  -> authorize report export permission + file ownership
  -> resolve server-owned input/output storage paths
  -> select verified absolute CLI executable
  -> separate argv, with tool-appropriate option blocking
  -> environment allowlist, dedicated CWD/temp, bounded stdin/output
  -> run under least-privilege OS identity, timeout, and sandbox as needed
  -> verify exit code, output file, and audit event
  -> return properly authorized download token/URL
```

When a suitable, safe, vetted compression library exists, process spawning can be eliminated altogether. If a CLI is still used, a minimal environment reduces the risk of **excess secrets and excess process control**, yet final security still depends on argv, resource permissions, and tool capabilities.

## Takeaways

**Minimal environment is the principle of exposing to a child process only the environment variables it genuinely needs**, populated with values from trusted configurations. When preventing OS command injection, simultaneously **avoid shells**, use **argv** instead of command strings, pick **absolute executables**, validate **options/operands**, control **PATH, HOME, TMPDIR, and runtime/loader variables**, inherit no secrets, and run helpers with **least OS, filesystem, network, and resource privileges**. `env=allowlist` or `ProcessBuilder.environment().clear()` does not automatically cure shell injection, option injection, path traversal, or cross-tenant access. Evaluate per executable and operating system, then test the actual execution path from HTTP through processes and resources to prove trust boundaries hold.
