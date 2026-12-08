# Environment Variables, Arguments, Working Directory, and Standard I/O Streams

When the operating system creates a process, the new program needs information to know what to do and how to interact with its surrounding environment. That information is typically passed through **command-line arguments**, **environment variables**, the **current working directory**, and three standard I/O streams: **stdin**, **stdout**, and **stderr**.

These four components explain many familiar behaviors: why the same command works in a terminal yet fails when run as a service, why a relative path points to a different file, why output appears in a log file instead of on screen, or why a child process does not receive a variable its parent process is using. They are also critical boundaries when building pipelines, launchers, containers, and automation systems.

## 1. Context When a Process Is Launched

A program is typically launched by a shell, service manager, runtime, or another process. The caller prepares the executable, arguments, environment, working directory, and I/O handles; the kernel creates a process or replaces the image of an existing process according to the operating system's API.

```mermaid
flowchart TD
    A[Shell / service manager / parent process] --> B[Prepare launch context]
    B --> C[Executable path]
    B --> D[Argument vector: argv]
    B --> E[Environment: envp]
    B --> F[Current working directory]
    B --> G[stdin / stdout / stderr handles]
    C --> H[Kernel creates process image]
    D --> H
    E --> H
    F --> H
    G --> H
    H --> I[Program starts and reads launch context]
```

On Unix/Linux, `execve()` takes the executable path, `argv` array, and `envp` array; the current process is replaced by the new program. On Windows, `CreateProcess()` takes executable info, a command-line string, an environment block, current directory, and handle options. Operating systems differ in their APIs, yet a program still needs a well-defined launch context.

## 2. What Are Command-Line Arguments?

Command-line arguments are data passed by the caller to a program at launch time. For example:

```bash
grep -n "network timeout" app.log
```

At the program level, the components are typically represented as follows:

| Position | Example value | Meaning |
| --- | --- | --- |
| `argv[0]` | `grep` | Program name by caller convention. |
| `argv[1]` | `-n` | Option enabling line numbers. |
| `argv[2]` | `network timeout` | Search pattern; contains a space yet remains a single argument. |
| `argv[3]` | `app.log` | Input file. |

In C/C++, `main` commonly receives:

```c
int main(int argc, char *argv[])
{
    /* argc: number of elements in argv, excluding the terminating NULL pointer */
    /* argv: array of pointers to argument strings */
}
```

- `argc` is the number of arguments.
- `argv` is an array of C strings.
- `argv[argc]` is set to a null pointer to mark the end of the array.
- `argv[0]` usually holds the program name or path, though this must not be treated as security proof of the actual executable: the caller can supply a different value.

Arguments are strings, while their meaning is defined by the program itself. A program may interpret `-v` as verbose, `--port 8080` as a network port, or treat an argument as a filename.

## 3. The Shell Parses the Command Line Before Running the Program

When a user types a command in a shell, the shell parses syntax before invoking the program. The shell handles quotes, escapes, variables, globs, command substitution, pipes, and redirection. The kernel does not receive the raw command line typed into the terminal that way on POSIX; it receives the argument array constructed by the shell.

For example:

```bash
tool report.txt "quarter one" '*.csv'
```

The program normally receives three arguments after the program name:

```text
argv[1] = report.txt
argv[2] = quarter one
argv[3] = *.csv
```

Single quotes preserve `*.csv` literally, preventing the shell from expanding the wildcard. Double quotes preserve whitespace within a single argument while still allowing certain expansions such as `$HOME` in many shells.

Compare:

```bash
printf '<%s>\n' one two
printf '<%s>\n' "one two"
```

The first command passes two arguments; the second passes one argument containing a space.

### Shell Built-ins vs. External Commands

Certain commands such as `cd`, `export`, `unset`, or `umask` are typically shell built-ins. They modify the state of the shell itself. Commands such as `grep`, `ls`, or `curl` are typically external executables launched by the shell as child processes.

This explains why `cd /tmp` must execute inside the current shell. If the shell ran a child process just to change directories, the child's directory would change and then vanish when that process exited; the parent shell would remain in the old directory.

## 4. Do Not Confuse Shell Parsing with Argument Parsing

The shell only determines how arguments are constructed. Afterward, the program itself parses those arguments according to its conventions, such as POSIX `getopt()` or a custom CLI library.

For example:

```bash
app --output result.txt --verbose input.dat
```

The shell turns tokens into strings in `argv`; the program decides `--output` takes the next value, `--verbose` is a flag, and `input.dat` is the input.

Not every program follows the same rules:

- Some accept `--key=value`.
- Some accept `-abc` as a cluster of multiple flags.
- Some treat arguments after `--` as positional data rather than options.
- Some allow options before or after filenames; others require a specific order.

Do not assume the shell automatically understands application options. Check the program's help or documentation.

## 5. `argv` on POSIX: String Array Rather Than a Single Command String

The `execve()` API on POSIX receives arguments as a null-terminated array of strings. C example:

```c
#include <unistd.h>
#include <stdio.h>

int main(void)
{
    char *const args[] = {
        "grep",
        "-n",
        "TODO item",
        "notes.txt",
        NULL
    };

    char *const env[] = {
        "PATH=/usr/bin:/bin",
        "LANG=C",
        NULL
    };

    execve("/usr/bin/grep", args, env);
    perror("execve"); /* Only runs if execve fails */
    return 127;
}
```

The string `TODO item` is kept in a single argument because the program calls the API with a pre-split array. No shell parses quotes inside that string.

When `execve()` succeeds, the current program image is replaced; the call does not return to the next line. If it fails, it returns `-1` and sets `errno`.

### `execve`, `execvp`, and `PATH`

- `execve(path, argv, envp)` uses a specific executable path and supplied environment.
- `execv(path, argv)` uses the process's current environment.
- `execvp(file, argv)` searches for the executable via `PATH` if the name contains no `/`, then performs `exec` with the current environment.
- The `execl*` variants take arguments as a parameter list rather than an array.

`PATH` is a `:`-separated list of directories on POSIX. When using `execvp()`, the program is searched sequentially along that list. In privileged programs or sensitive launchers, never trust an uncontrolled `PATH` or put the current directory `.` at the start of the list.

An empty element in `PATH` can also be interpreted as the current directory on common POSIX environments. Thus, `PATH=:/usr/bin` or `PATH=/usr/bin:` can cause an executable in the CWD to be found. Use a trusted list of absolute directories in sensitive launchers.

## 6. Limits on Arguments and Environment Strings

Arguments and environment variables are typically passed as NUL-terminated strings. Therefore, an argument string or environment value cannot contain an embedded NUL byte under the POSIX `execve()` model.

The operating system enforces a limit on the total size of arguments and environment during `exec`. On POSIX, exceeding the limit can cause `execve()` to fail with `E2BIG`. You can view the approximate aggregate limit on a system with:

```bash
getconf ARG_MAX
```

Exact values and enforcement depend on the operating system/kernel. An oversized environment, such as embedding large data blobs inside a variable, can cause launching to fail. Large data should be passed via files, pipes, sockets, or an appropriate IPC mechanism.

## 7. What Are Environment Variables?

The environment is a collection of name–value pairs supplied to a process. For example:

```text
HOME=/home/linh
PATH=/usr/local/bin:/usr/bin:/bin
LANG=vi_VN.UTF-8
APP_MODE=production
HTTP_PROXY=http://proxy.example.test:8080
```

Applications commonly use the environment to receive configuration without putting everything into command-line arguments. Some variables follow broad conventions, such as `PATH`, `HOME`, `LANG`, `TMPDIR`; many others are defined by applications or frameworks.

The environment is not machine-wide global configuration. Each process has its own environment at launch time; two processes running the same executable can receive different values.

### Reading the Environment in a Shell

```bash
printenv
printenv PATH
env
echo "$HOME"
```

- `printenv` prints environment variables.
- `printenv PATH` prints a specific variable.
- `env` with no arguments normally prints the environment; it can also run a program with a modified environment.
- `echo "$HOME"` asks the shell to expand the variable in the current shell environment.

Not every shell variable is an environment variable. An unexported shell variable is normally not passed to external commands.

## 8. Shell Variables vs. Exported Environment Variables

In Bash:

```bash
APP_MODE=debug
./app
```

`APP_MODE` is a shell variable that has not been exported; the external program `./app` normally will not see it in its environment.

To pass it to child processes:

```bash
export APP_MODE=debug
./app
```

Or set it for a single command only:

```bash
APP_MODE=debug ./app
```

In the second form, the shell constructs an environment containing `APP_MODE=debug` for that command. The value does not become a persistent exported variable in the shell after the command finishes.

Verify:

```bash
APP_MODE=debug
printenv APP_MODE       # typically prints nothing because it is not exported

export APP_MODE
printenv APP_MODE       # prints debug
```

`export` marks a shell variable to be included in the environment of subsequently launched child processes.

## 9. Environment Inheritance Across `fork` and `exec`

On Unix/Linux, when `fork()` creates a child process, the child receives a logical copy of the parent's address space via copy-on-write; the child's environment initially matches the parent's. Afterward, the two processes can modify their environments independently.

When calling `exec()`:

- `execve()` uses the exact `envp` passed by the caller.
- Functions such as `execvp()` normally use the process's current environment.
- The new program's environment is initialized from that array.
- The parent does not automatically receive environment changes made by the child.

```mermaid
flowchart TD
    P[Parent process: APP_MODE=prod] --> F[fork]
    F --> C[Child: initial copy of environment]
    C --> M[Child changes APP_MODE=debug]
    M --> E[exec new program]
    E --> N[New program receives child's envp]
    P --> U[Parent still keeps APP_MODE=prod]
```

The environment is data passed in the parent → child direction at launch. It is not a two-way synchronization channel. If the child needs to report configuration or state back to the parent, use exit status, a pipe, a socket, shared memory, or another IPC mechanism.

The environment belongs to the process, not a configuration region automatically synchronized across processes. In a multithreaded program, threads in the same process observe the same process-wide environment; modifying the environment while another thread reads concurrently can cause synchronization issues depending on APIs and runtime. The simple approach is to configure the environment before spawning worker threads and avoid modifying it concurrently while the program runs.

### Modifying the Environment in C Programs

Common functions:

- `getenv("NAME")`: read variable value.
- `setenv("NAME", "value", overwrite)`: set variable.
- `unsetenv("NAME")`: remove variable.
- `putenv()`: place a `NAME=value` string into the environment; pay attention to string memory ownership per API rules.

Example:

```c
#include <stdio.h>
#include <stdlib.h>

int main(void)
{
    const char *mode = getenv("APP_MODE");
    printf("APP_MODE=%s\n", mode ? mode : "(unset)");

    if (setenv("APP_MODE", "test", 1) == -1) {
        perror("setenv");
        return 1;
    }

    printf("APP_MODE=%s\n", getenv("APP_MODE"));
    return 0;
}
```

Modifying the environment affects only the current process and child processes created afterward. It does not change the environment of the parent shell or other running processes.

## 10. Common Environment Variables

| Variable | Common purpose | Notes |
| --- | --- | --- |
| `PATH` | Directory list for finding executables | Can run the wrong program if an untrusted directory appears earlier. |
| `HOME` | Conventional home directory | Should not be used in place of identity verification or access control. |
| `USER`, `LOGNAME` | Conventional username | May not reflect current kernel credentials; use UID/GID for permission checks. |
| `PWD` | Current directory by shell convention | Not the kernel's authoritative working directory state. |
| `SHELL` | Shell declared for the user | Does not prove the current process is running that shell. |
| `LANG`, `LC_*` | Locale, encoding, formatting rules | Can affect messages, sort order, and parsing. |
| `TMPDIR` | Conventional temporary directory | Applications must check permissions and safe temp-file creation. |
| `TZ` | Time zone for time libraries | Affects time display formatting, does not change the kernel clock. |
| `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY` | Proxy configuration for certain clients | Support and case-sensitivity rules depend on the application. |
| `LD_LIBRARY_PATH` | Shared library search path in certain dynamic loaders | Can alter loaded libraries; dangerous in privileged contexts. |
| `PYTHONPATH`, `NODE_OPTIONS` | Adjust Python/Node runtime behavior | Can alter imported modules or application startup behavior. |

Environment variables are a convention-based configuration interface, not a mandatory API every application must support. For instance, `HTTP_PROXY` does not automatically configure a proxy for every program.

## 11. Environment and Service/Container Configuration

Applications running under a service manager or container typically receive a different environment than in an interactive shell.

For example, a systemd unit may declare:

```ini
[Service]
WorkingDirectory=/srv/catalog
Environment=APP_MODE=production
Environment=LOG_LEVEL=info
EnvironmentFile=/etc/catalog/catalog.env
ExecStart=/usr/local/bin/catalog-server --port 8080
```

- `WorkingDirectory=` sets the current working directory for the service.
- `Environment=` adds environment variables for the service process.
- `EnvironmentFile=` reads variable pairs from a file using systemd syntax.
- `ExecStart=` specifies the program and arguments to run.

Do not assume a service inherits variables exported in an administrator's terminal. A service manager typically constructs the environment from its unit configuration and the manager's own environment.

Container images/runtimes can also set `ENV`, `WORKDIR`, `ENTRYPOINT`, or `CMD`. These values help form the launch context of the first process inside the container; the runtime/orchestrator can override or supplement them.

## 12. What Is the Current Working Directory?

The **current working directory (CWD)** is the directory a process uses as the starting point when resolving relative pathnames.

For example, if a process has CWD `/srv/app` and opens:

```c
open("config/settings.json", O_RDONLY);
```

the kernel resolves the relative path from `/srv/app`, so the target looked up is `/srv/app/config/settings.json` in the active namespace.

CWD is process state managed by the kernel, not merely the `PWD` string in the environment. Each process can have its own CWD.

### Changing the Working Directory

On POSIX:

- `chdir(path)` changes the CWD of the calling process.
- `fchdir(fd)` changes the CWD based on a file descriptor referencing a directory.
- `getcwd(buffer, size)` retrieves the current pathname if the kernel/library can determine it and the buffer is large enough.

Shell example:

```bash
pwd
cd /var/log
pwd
```

`cd` is normally a shell built-in, so it changes the current shell's CWD. External commands launched afterward inherit the new CWD.

### How Is CWD Inherited?

- `fork()` creates a child with an initial CWD matching the parent's.
- Parent and child can subsequently call `chdir()` independently.
- `exec()` replaces the program image while preserving the process's CWD.
- A new child process does not automatically move to the directory containing the executable; CWD remains whatever the caller prepared.

This explains why a program launched from two different directories can read two different `config.json` files even with the exact same executable and arguments.

## 13. `PWD` Is Not the Authoritative CWD

Shells typically maintain the `PWD` variable to display the current path and may preserve a logical path representation, such as across symbolic links. The kernel maintains CWD via a reference to the directory, without relying on the `PWD` environment variable to resolve pathnames.

Therefore:

- A program can change CWD with `chdir()` without updating `PWD`.
- A process can receive an inaccurate `PWD` from its caller.
- `pwd -L` in a shell can show the logical path; `pwd -P` requests the physical path with symbolic links resolved.
- To verify another process's CWD on Linux, inspect `/proc/<pid>/cwd` if permissions allow.

Commands:

```bash
pwd
pwd -P
readlink /proc/1234/cwd
```

`1234` is an example PID. Do not use `echo "$PWD"` as the sole proof of another process's true CWD.

## 14. Relative Paths, Absolute Paths, and `openat`

An absolute path begins from the root of the active namespace; a relative path begins from the CWD or from a directory FD when using an API like `openat()`.

```c
int dirfd = open("/srv/app/config", O_RDONLY | O_DIRECTORY | O_CLOEXEC);
int fd = openat(dirfd, "settings.json", O_RDONLY | O_CLOEXEC);
```

`openat()` lets a program anchor operations to an opened directory instead of depending on a CWD that might change. It is useful for multithreaded daemons or applications handling multiple directory trees concurrently.

### Bugs Caused by Relative Paths

A service may report `config/settings.json` not found even though the file exists. Common causes:

- The service has a `WorkingDirectory` different from the expected directory.
- The service manager runs from `/` or a default directory.
- The container uses a different `WORKDIR`.
- The process calls `chdir()` before opening the file.
- The path lives in a different mount namespace.

A robust solution for critical configuration is to use absolute paths or explicitly managed directory FDs; avoid relying on an implicit CWD unnecessarily.

## 15. Three Standard I/O Streams

On Unix/Linux, each process normally starts with three standard file descriptors:

| FD | Name | Direction | Purpose |
| ---: | --- | --- | --- |
| `0` | `stdin` | Input | Read input data. |
| `1` | `stdout` | Output | Write normal output results. |
| `2` | `stderr` | Output | Write errors and diagnostic information. |

These descriptors are a widespread convention and do not always point to a terminal. The caller can connect them to files, pipes, sockets, or other devices before the program runs.

```mermaid
flowchart LR
    IN[Keyboard / input file / pipe] -->|FD 0| P[Process]
    P -->|FD 1| OUT[Terminal / output file / pipe]
    P -->|FD 2| ERR[Terminal / error file / pipe]
```

On POSIX, `read(0, ...)` reads stdin; `write(1, ...)` writes stdout; `write(2, ...)` writes stderr. In C stdio, the corresponding streams are typically `stdin`, `stdout`, and `stderr`.

## 16. Why Separate `stdout` and `stderr`?

Separating the two streams lets pipelines process output results while keeping errors separate.

For example:

```bash
tool --format json >result.json 2>tool-errors.log
```

- Results are written into `result.json`.
- Error messages are written into `tool-errors.log`.

If a program writes both results and debug messages to stdout, JSON/CSV data or machine-readable output can be corrupted. The convention of writing results to stdout and diagnostics to stderr makes tools easy to compose.

Do not treat stderr as reserved only for fatal errors; it can carry warnings, progress, or diagnostics. Exit status is a separate signal indicating execution outcome.

## 17. Shell Redirection

The shell can change where stdin/stdout/stderr point before running a program.

| Syntax | Effect |
| --- | --- |
| `command < input.txt` | Read stdin from file. |
| `command > output.txt` | Write stdout to file, overwriting per shell semantics. |
| `command >> output.txt` | Append stdout to the end of file. |
| `command 2> error.txt` | Write stderr to file. |
| `command >out.txt 2>err.txt` | Separate stdout and stderr. |
| `command >/dev/null 2>&1` | Discard both stdout and stderr on Unix systems with `/dev/null`. |

### Redirection Order Matters

The shell processes redirections from left to right. The following two commands are not equivalent:

```bash
command >out.log 2>&1
command 2>&1 >out.log
```

In the first command:

1. FD 1 is redirected to `out.log`.
2. FD 2 is duplicated from the current FD 1.
3. Both stdout and stderr write to `out.log`.

In the second command:

1. FD 2 is duplicated from the original FD 1, usually the terminal.
2. FD 1 is redirected to `out.log`.
3. stdout goes to the file, while stderr still goes to where stdout pointed before redirection.

This is why you must track where each descriptor points at each step, rather than just looking at redirection symbols.

## 18. Pipes Connect One Process's `stdout` to Another's `stdin`

A pipe lets two processes exchange a byte stream without creating an intermediate file.

```bash
cat access.log | grep ' 500 ' | sort
```

The shell creates pipes and arranges descriptors:

```mermaid
flowchart LR
    A[cat] -->|stdout / pipe 1| B[grep]
    B -->|stdout / pipe 2| C[sort]
    C -->|stdout| T[Terminal]
```

- `cat`'s stdout connects to the write end of pipe 1.
- `grep`'s stdin connects to the read end of pipe 1.
- `grep`'s stdout connects to pipe 2.
- `sort`'s stdin connects to the read end of pipe 2.

A pipe is a byte stream and does not preserve record or message boundaries like a message queue. If an application needs framing, it must define its own delimiter, length prefix, or data structure.

### EOF and Closing Unused Pipe Ends

A reader receives EOF only when all file descriptors referencing the write end of the pipe have been closed and all remaining data has been read. If the parent or child leaves an extra copy of the write end open, the reader can wait forever even after the primary producer process has exited.

Therefore, programs using `pipe()` and `fork()` must close unused pipe ends in both parent and child. This is a common mistake that causes pipelines to hang.

### `stderr` in Pipelines

In Bash, `|` by default connects the previous command's stdout to the next command's stdin. `2>&1` can merge stderr into the same stream before the pipe is established:

```bash
command 2>&1 | tee combined.log
```

Bash also supports `|&` to connect both stdout and stderr of the preceding command into the pipe; exact syntax and behavior depend on the shell.

## 19. File Descriptors, `fork`, and `exec`

On POSIX, `fork()` creates a child with descriptors corresponding to the parent's. Descriptors in parent and child typically reference the same open file description, so file offset and file status flags can be shared.

When the child calls `exec()`:

- FDs normally remain open across `exec`.
- FDs with `FD_CLOEXEC` are closed when `exec` succeeds.
- Standard descriptors 0, 1, and 2 are typically preserved so the new program continues using stdin/stdout/stderr.

This allows the shell to set up redirections beforehand and then `exec` the program. The new program does not need to know whether the shell wired stdout to a terminal, file, or pipe; it simply writes to FD 1.

### Creating a Pipe in C

Conceptual example:

```c
#include <stdio.h>
#include <stdlib.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

int main(void)
{
    int p[2];
    if (pipe(p) == -1) {
        perror("pipe");
        return 1;
    }

    pid_t pid = fork();
    if (pid == -1) {
        perror("fork");
        close(p[0]);
        close(p[1]);
        return 1;
    }

    if (pid == 0) {
        /* Child: read from pipe */
        close(p[1]);
        if (p[0] != STDIN_FILENO) {
            if (dup2(p[0], STDIN_FILENO) == -1) {
                perror("dup2");
                _exit(127);
            }
            close(p[0]);
        }
        execlp("wc", "wc", "-l", (char *)NULL);
        perror("execlp");
        _exit(127);
    }

    /* Parent: write to pipe */
    close(p[0]);
    write(p[1], "one\ntwo\n", 8);
    close(p[1]);
    waitpid(pid, NULL, 0);
    return 0;
}
```

The example illustrates descriptor flow; real programs must check return values of `dup2()`, `write()`, and other system calls, and handle partial writes and `EINTR` errors. The parent closes the write end so the child receives EOF after reading all data.

## 20. Buffering in `stdio`

`printf()` and `fprintf()` normally write through a buffer managed by the C library, rather than necessarily calling `write()` on every print call.

Common buffering modes:

- **Unbuffered:** data is passed down nearly immediately via the stream's output operation.
- **Line-buffered:** the buffer is flushed when encountering a newline under corresponding conditions.
- **Fully-buffered:** data is held until the buffer is full, explicitly flushed, or the stream is closed.

By common C convention, `stdout` is usually line-buffered when attached to an interactive terminal and fully-buffered when redirected to a file/pipe; `stderr` is not fully-buffered. Exact configuration can be changed via `setvbuf()` or the library.

Example:

```c
printf("processing...");
/* Output may not appear immediately if stdout is fully-buffered. */
fflush(stdout);
```

`fflush(stdout)` requests flushing data from the stream's buffer down to the underlying I/O layer. It does not mean data has been durably written to disk; durability requires mechanisms like `fsync()` and filesystem/storage semantics when appropriate.

### Why Is Output Delayed When Running Through a Pipe?

A program may display progress immediately when run directly in a terminal, yet buffer output into chunks when piped. The cause is usually `stdout` switching from line-buffered to fully-buffered. You can add newlines, call `fflush()`, or configure buffering appropriately if the program supports it.

Do not rely on `stdbuf` as a universal solution: it depends on dynamic libraries/preloading and cannot control every program, especially programs managing their own I/O or using different runtimes.

## 21. Avoiding Buffering Bugs During `fork`

If a process has data in a stdio buffer and then calls `fork()`, the child receives a copy of that buffer in its address space. If both parent and child flush that buffer, output can appear twice.

Example:

```c
printf("ready"); /* no newline yet, may still be in buffer */
fork();
```

If both processes terminate normally and flush their copies of the buffer, the string `ready` can be written twice. The usual remedy is calling `fflush(NULL)` before `fork` when needed to flush all output streams, or designing the child not to flush inherited buffers unintentionally. After `fork` in the child, if `exec` fails, use `_exit()` on the error path to avoid re-flushing the parent's buffers.

## 22. Exit Status Differs from `stdout`/`stderr`

Output describes what a program writes; **exit status** represents how the process terminated according to OS/shell conventions.

In a POSIX shell:

```bash
command
status=$?
printf 'exit status: %s\n' "$status"
```

Normally:

- `0` indicates success.
- Non-zero values indicate an error or a special status defined by the program.
- When a process terminates due to a signal, the parent can observe separate termination information; shells typically represent this as a conventional status such as `128 + signal number`.

A program can print an error to stderr yet return exit status `0` due to a bug; conversely, a program can print nothing yet return a non-zero status. Automation scripts should check exit status rather than merely searching output for the word "error".

For pipelines, shells have specific rules for overall status. Many shells default to the status of the last command in the pipeline; in Bash you can enable `set -o pipefail` so the pipeline returns the non-zero status of the rightmost failing command (or `0` if all succeed). This is useful when scripts must detect failures in an intermediate pipeline stage.

## 23. CWD, Environment, and `stdio` in Services

Service managers typically launch processes without an interactive terminal. Therefore:

- stdin may be `/dev/null` or a configured pipe/socket.
- stdout/stderr may be routed into the journal or a log file.
- CWD may be `/`, the service directory, or a configured directory.
- Environment contains only variables provided by the manager, unit file, environment files, and runtime mechanisms.

On POSIX, CWD is process-level state shared by threads in the same process. If one thread calls `chdir()`, other threads are also affected when resolving relative pathnames. Multithreaded applications should normally avoid changing CWD after initialization or use directory FDs/`openat()` to operate on specific directories.

If a program works when run manually yet fails under systemd, inspect:

```bash
systemctl show example.service -p Environment -p WorkingDirectory -p StandardInput -p StandardOutput -p StandardError
systemctl cat example.service
journalctl -u example.service -b
```

Displayed properties describe unit configuration; they are not necessarily a complete dump of every variable actually present in the process's environment, especially variables inherited from the manager/runtime or injected elsewhere. Output may also be truncated or redact sensitive values depending on version/configuration. Avoid putting secrets into shared output.

In containers, check `WORKDIR`, `ENV`, entrypoint, command, and how the runtime connects stdin/stdout/stderr. An application writing logs to an internal file might not appear in the log collector if the container platform collects only stdout/stderr.

Systemd's `EnvironmentFile=` is a file declaring variable assignments under systemd syntax; do not treat it as a shell script capable of running commands, command substitution, or full Bash syntax. Check quoting/escaping rules in the systemd documentation for the version in use.

## 24. Windows: Command Line, Environment, and Current Directory

Windows has a launch model that differs from POSIX in several key respects:

- `CreateProcessW()` normally receives the command line as a single Unicode string, rather than an `argv` array directly.
- The child program or C/C++ runtime parses the command-line string into `argc/argv` according to runtime rules; programs may use different parsers.
- The environment is passed as an environment block, typically `NAME=value` strings terminated by a double NUL.
- `lpCurrentDirectory` in `CreateProcessW()` can set the child's working directory; if omitted, the child normally inherits the caller's current directory.
- Standard handles can be inherited or redirected through startup information and handle inheritance.

### Viewing Environment and Directory in PowerShell

```powershell
Get-ChildItem Env:
$env:PATH
Get-Location
```

Set a variable for the current PowerShell process and child processes:

```powershell
$env:APP_MODE = "test"
.\app.exe --verbose
```

Changing `$env:APP_MODE` affects PowerShell's environment and child processes launched afterward; it does not affect the environment of independent processes.

Change directory:

```powershell
Set-Location C:\Services\Catalog
Get-Location
```

### Standard Handles on Windows

Windows provides `GetStdHandle()` to retrieve standard input/output/error handles. When creating a process, the caller can use `STARTUPINFO` or `STARTUPINFOEX` to specify handles and configure inheritance. Handle inheritance should be enabled and scoped explicitly; do not let a child inherit every open handle unnecessarily.

## 25. Security: Environment and Command Line Can Expose Data

Environment and `argv` are convenient, but they are not secret vaults. Values can appear in:

- Process lists or monitoring tools.
- `/proc/<pid>/environ`, `/proc/<pid>/cmdline` on Linux within allowed permissions.
- Startup logs, crash reports, telemetry, or debug output.
- Environments inherited by child processes that do not need the secret.
- Memory dumps or diagnostic systems.

Do not pass passwords, private keys, or long-lived tokens on the command line when safer options exist. The environment can also be read by processes running under the same user or root depending on OS and permissions. Use a secret manager, credential store, protected file, socket/FD, or dedicated credential-passing mechanism when appropriate.

### Environment Injection

Certain variables can alter how a program or runtime behaves:

- `PATH`: determines which executable is found.
- `LD_PRELOAD`, `LD_LIBRARY_PATH`: affect dynamic loaders on some systems.
- `PYTHONPATH`: affects which Python modules are imported.
- `NODE_OPTIONS`: injects options into Node.js.
- `IFS` and other shell variables: can affect scripts if handled unsafely.
- Proxy variables: can route traffic through a different proxy.

If a program runs with elevated privileges or handles untrusted input, do not inherit an arbitrary environment from the caller. Construct an environment allowlist, set a safe `PATH`, strip unnecessary variables, and use direct `exec` APIs instead of building command strings through a shell.

### Avoiding Command Injection

When an application invokes an external program, passing the executable and argument array through an API like `execve()` or an equivalent process API avoids a layer of shell parsing. If you use `system()` or build a command string run through a shell, data containing shell characters like `;`, `$()`, backticks, or `&&` can be interpreted as commands.

Do not rely solely on manually adding quotes to fix command injection. Prefer APIs that accept argument arrays, validate input according to context, and avoid invoking a shell when shell features are not needed.

## 26. Observation Tools on Linux

### Current Shell Environment

```bash
env -i PATH=/usr/bin:/bin LANG=C ./app
env
printenv PATH
declare -p APP_MODE
```

`env -i` runs the program starting with an empty environment and adds only the listed variables; this is useful for catching hidden environment dependencies. `declare -p` is a Bash command to inspect shell variable attributes, including whether a variable is exported. Other shells have different corresponding tools.

### CWD and File Descriptors of a Process

```bash
readlink /proc/1234/cwd
tr '\0' '\n' < /proc/1234/environ
tr '\0' ' ' < /proc/1234/cmdline
ls -l /proc/1234/fd
```

These commands use example PID `1234`. Read access depends on user, ptrace access checks, and system configuration. `/proc/<pid>/environ` reflects the initial environment region as exposed by Linux; runtime modifications made by the program may not appear as a complete current dump. Do not treat its output as the sole source of truth.

### Tracing `exec` Calls

```bash
strace -f -e trace=execve -s 200 -p 1234
```

`strace` can help observe which executables a process invokes and the arguments/environment passed to `exec` calls, if permissions and configuration permit. Traces can expose secrets; limit duration, access permissions, and where output is stored.

## 27. Common Issues and Troubleshooting

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Works manually, fails as service | Different environment, different CWD, different permissions, stdin not a terminal | Check unit, `WorkingDirectory`, `Environment`, journal, and service user. |
| Executable not found | Different `PATH` or executable lacks permission | Use absolute path, `command -v`, check permissions. |
| Config file not found | Relative path resolved from a different CWD | Check `pwd`, `/proc/<pid>/cwd`, use absolute path or `openat`. |
| App does not see variable | Shell variable not exported or child passed different `envp` | `printenv`, `env`, check launcher/exec API. |
| Delayed output | `stdout` fully-buffered when attached to pipe/file | Check terminal/pipe, newlines, `fflush()`, and buffering. |
| Pipeline never finishes | A process still holds the write end of a pipe | Check FDs and close unused pipe ends. |
| Error log mixed with output | `2>&1` redirection placed in wrong order | Trace redirection order left to right. |
| Child process receives unneeded secrets | Overly broad environment/handle inheritance | Use environment allowlist, close-on-exec, and selective handle inheritance. |
| Command fails with `E2BIG` | `argv` and environment exceed exec limit | Reduce data passed via `argv`/`env`, use files or IPC. |
| Service reads wrong file with same name | Different CWD or mount namespace | Verify CWD, namespace, and absolute paths. |

## 28. Procedure for Diagnosing a Mislaunched Process

When a program behaves incorrectly in a service or pipeline, inspect attributes in order:

1. **Executable:** which actual path ran? Did `PATH` pick the wrong binary?
2. **Arguments:** how many arguments did the program receive and what is each argument's content? Did the shell split whitespace or expand globs?
3. **Environment:** do required variables exist, have the right values, and get exported/passed?
4. **Working directory:** which directory did the process start in? Where do relative paths resolve?
5. **stdin:** is the program reading from a terminal, file, pipe, or `/dev/null`? Is it blocking forever waiting for input?
6. **stdout/stderr:** where is output connected? Is buffering or redirection hiding errors?
7. **Exit status:** what status did the process exit with? Was it killed by a signal?
8. **Inheritance:** did the child receive unnecessary FDs, handles, or environment?
9. **Permissions/identity:** do UID/GID, tokens, or file/socket permissions match manual runs?
10. **Runtime context:** did the service manager, container, or shell configure a different namespace, resource limit, or security policy?

Record the actual runtime context of the process, not just the command the operator assumed ran. For hard-to-reproduce bugs, log launcher arguments, CWD, and non-sensitive variables at startup.

## 29. Self-Check Exercises

### Exercise 1: Unexported Shell Variable

In Bash, a user runs:

```bash
APP_MODE=debug
./server
```

Why might `server` fail to read `APP_MODE`?

**Solution:** The variable exists only in the shell and was not exported into the environment. Use `export APP_MODE` or `APP_MODE=debug ./server` to pass it to the child process.

### Exercise 2: Two Arguments or One?

The shell runs:

```bash
tool alpha "beta gamma"
```

How many arguments besides `argv[0]` does the program receive?

**Solution:** Two arguments: `alpha` and `beta gamma`. Double quotes preserve whitespace inside a single argument.

### Exercise 3: Does Environment Propagate Back to Parent?

The child calls `setenv("MODE", "test", 1)`. Does the parent automatically see `MODE=test`?

**Solution:** No. Parent and child environments are separate copies after `fork`; changes in the child do not propagate back automatically. IPC is needed to report data back to the parent.

### Exercise 4: Relative Path in a Service

An application opens `config.json` successfully when run from `/srv/app`, yet fails when run under systemd. What is one cause to check?

**Solution:** The service's CWD may differ from `/srv/app`. Check `WorkingDirectory=` and the actual CWD; use an absolute path if appropriate.

### Exercise 5: Redirection Order

Do `cmd >out.log 2>&1` and `cmd 2>&1 >out.log` both send stderr into the file?

**Solution:** No. The first redirects stdout into the file and then duplicates stderr to the new stdout, so both go to the file. The second duplicates stderr to the old stdout before stdout is redirected to the file.

### Exercise 6: Pipe Never Receives EOF

A consumer reads from a pipe yet never receives EOF even though the producer has exited. What is a common cause?

**Solution:** Another process still holds a file descriptor for the write end of the pipe open. Close all unused copies of the write end so the reader receives EOF once all data has been read.

### Exercise 7: Delayed Output

A program prints progress to stdout. When run directly it appears immediately; when piped, output appears in large chunks. Why?

**Solution:** `stdout` may switch from line-buffered when connected to a terminal to fully-buffered when piped. Add newlines, flush, or configure buffering appropriately.

### Exercise 8: Choosing a Program Execution API

An application accepts a user-provided filename and needs to run `grep` on that file. Why is passing an argument array via `execve()` generally safer than concatenating a command string through a shell?

**Solution:** An argument array keeps user data inside the intended single argument and does not ask a shell to interpret control characters such as `;`, `$()`, or `&&`. You still must validate inputs and paths per application policy.

## Key Takeaways

- `argv` is the argument array received by a program; the shell parses the command line before constructing that array on POSIX.
- `argv[0]` is a convention supplied by the caller, not absolute proof of the actual executable.
- The environment consists of per-process `NAME=value` pairs; unexported shell variables are normally not passed to external commands.
- `fork()` creates a child with the same initial environment and CWD as the parent; `exec()` replaces the image while using the supplied environment and preserving the current CWD.
- `PATH` controls executable lookup in APIs like `execvp()`; sensitive launchers should use controlled paths and environments.
- CWD is managed by the kernel; `PWD` is merely a shell-convention variable. Relative paths resolve from CWD or a directory FD.
- FDs `0`, `1`, and `2` are stdin, stdout, and stderr by Unix convention; they can point to a terminal, file, pipe, or other device.
- Redirections are processed by the shell before `exec`; the relative order of `2>&1` and `>` determines where stderr goes.
- A pipe is a byte stream; a reader receives EOF only after all write ends are closed and remaining data has been read.
- Buffering can delay output when stdout switches from a terminal to a pipe/file; use newlines, `fflush()`, or appropriate configuration.
- Exit status is independent of stdout/stderr; scripts should check exit codes rather than only scanning output text.
- Environment, `argv`, and inherited handles can leak secrets; use allowlists, least privilege, and non-shell process APIs whenever possible.
