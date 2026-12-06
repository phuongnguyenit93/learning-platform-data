# Distinguishing Shell Form and Exec Form in a Dockerfile

In the **Writing Dockerfiles and Startup Configuration** chapter, shell form and exec form are two ways to declare commands for the RUN, CMD, and ENTRYPOINT instructions. While their syntax looks similar, Docker executes them differently: shell form runs the command through a shell, whereas exec form invokes the program directly with the declared argument list.

This difference affects environment variable expansion, using pipes and redirections, passing runtime arguments when starting containers, receiving stop signals, and managing the PID 1 process. In **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, mastering these two forms helps build reproducible images, launch applications properly, and manage container lifecycles safely.

## 1. Two syntax forms in a Dockerfile

Shell form writes the command as a plain string:

~~~dockerfile
RUN apt-get update
CMD echo "Application started"
ENTRYPOINT java -jar /app/app.jar
~~~

Docker executes shell form through the default shell. On Linux, the default is typically **/bin/sh -c**; on Windows, the default shell is typically **cmd /S /C**. You can change the default shell using the SHELL instruction.

Exec form writes the command as a JSON array, where the first element is the executable and subsequent elements are arguments:

~~~dockerfile
RUN ["apt-get", "update"]
CMD ["java", "-jar", "/app/app.jar"]
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Docker invokes the executable directly without launching a shell. Consequently, shell features such as variable expansion, pipes, redirections, command substitution, and globbing do not take effect automatically in exec form.

| Feature | Shell form | Exec form |
|---|---|---|
| Syntax | Command string | JSON array |
| Execution | Via default shell | Direct executable invocation |
| Shell expansion | Yes, if supported by the shell | Not automatic |
| Pipes and redirection | Usable directly | Must explicitly invoke a shell if needed |
| Signal delivery | Shell may become main process and not forward signals as desired | Program is called directly and usually becomes main process |
| Runtime arguments | Depends on instruction and shell | Clear CMD/ENTRYPOINT combination rules |
| Best suited for | Build commands needing shell syntax or short wrappers | Running main applications and explicit argument lists |

Both forms are valid. The choice depends on the instruction being used and the desired behavior.

## 2. How is shell form executed?

With shell form, Docker asks the shell to run the command string. Example:

~~~dockerfile
CMD echo "Hello from container"
~~~

On Linux, the behavior is conceptually equivalent to:

~~~bash
/bin/sh -c 'echo "Hello from container"'
~~~

The shell parses the command string and performs operations such as:

- Expanding environment variables, such as **$HOME**.
- Redirecting output with **>**, **2>**, or **>>**.
- Chaining commands with **&&**, **||**, or **;**.
- Piping output with **|**.
- Substituting command output using command substitution syntax.
- Expanding wildcards such as **\*.log**, if supported by the shell and matching files exist.

Example of a build command needing a pipe:

~~~dockerfile
RUN find /var/log -type f | sort > /tmp/log-files.txt
~~~

Shell form fits here because the command uses a pipe and redirection. If the same string were written in exec form without invoking a shell, Docker would not parse those shell operators.

Shell form can also use variables:

~~~dockerfile
ENV APP_HOME=/opt/app
RUN mkdir -p "$APP_HOME"
~~~

Here the shell expands the `APP_HOME` variable while running the RUN command. Note that Docker has its own variable substitution mechanism for certain Dockerfile instructions; that is separate from the shell expanding variables inside a command string.

## 3. How is exec form executed?

Exec form represents a command as an executable and separate individual arguments:

~~~dockerfile
CMD ["java", "-jar", "/app/app.jar"]
~~~

Docker invokes Java directly with the corresponding arguments. There is no intermediate shell parsing the string. This prevents the shell from interpreting special characters or altering how arguments are passed.

Example:

~~~dockerfile
CMD ["echo", "Hello from container"]
~~~

Docker calls the `echo` program and passes the remaining string as an argument. If an argument contains spaces, it remains a single argument because the JSON array defines element boundaries.

Exec form must follow valid JSON syntax:

- Use square brackets to declare the array.
- Use double quotes for the executable name and every string.
- Use commas to separate elements.
- Escape special characters according to JSON rules.
- Do not write unquoted shell-style arguments outside the array.

Valid example:

~~~dockerfile
CMD ["python", "-m", "http.server", "8080"]
~~~

Invalid example:

~~~dockerfile
CMD [python, -m, http.server, 8080]
~~~

The invalid form is not valid JSON because strings are not enclosed in double quotes.

## 4. Differences in variable expansion and shell syntax

A common mistake is expecting exec form to expand environment variables automatically:

~~~dockerfile
ENV APP_HOME=/opt/app
CMD ["sh", "-c", "echo $APP_HOME"]
~~~

This example still expands the variable because the command explicitly invokes a shell with **sh -c**. By contrast:

~~~dockerfile
ENV APP_HOME=/opt/app
CMD ["echo", "$APP_HOME"]
~~~

Exec form invokes `echo` directly. The literal **$APP_HOME** is passed as an argument string; Docker does not start a shell to substitute it.

If you need environment variables in exec form, either let the application itself read environment variables, or invoke a shell explicitly:

~~~dockerfile
CMD ["sh", "-c", "echo \"$APP_HOME\""]
~~~

In this example, the shell is part of the declared executable and argument list. The author explicitly instructs the shell to interpret the string.

Similarly, pipes and redirections also require a shell:

~~~dockerfile
CMD ["sh", "-c", "echo ready > /tmp/status.txt"]
~~~

If you write:

~~~dockerfile
CMD ["echo", "ready", ">", "/tmp/status.txt"]
~~~

then **>** is just an argument to `echo`. No output redirection file is created.

When complex command logic is needed, consider placing the logic in a clearly named script stored in the repository and invoking that script with exec form. This makes the workflow easier to review and test than a long shell string embedded in the Dockerfile.

## 5. Shell form and exec form in RUN

The RUN instruction executes commands during the image build phase. It is not the startup command run when a container is created.

Shell form:

~~~dockerfile
RUN apt-get update && apt-get install -y curl
~~~

The shell handles the **&&** operator. If `apt-get update` fails, the subsequent install command does not run and the build step fails.

Exec form:

~~~dockerfile
RUN ["apt-get", "update"]
~~~

Docker calls `apt-get` directly. Without an intermediate shell, you cannot chain multiple commands using **&&** inside the array the way shell form does.

If multiple commands are needed while still using exec form, explicitly invoke a shell:

~~~dockerfile
RUN ["/bin/sh", "-c", "apt-get update && apt-get install -y curl"]
~~~

However, for a single simple command, exec form makes the executable and arguments explicit. When pipes, redirections, or shell conditionals are needed, shell form is usually shorter and easier to read.

For Debian or Ubuntu-based images, a common RUN pattern is:

~~~dockerfile
RUN apt-get update \
    && apt-get install -y --no-install-recommends curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*
~~~

Combining package index updates, package installation, and cache cleanup in the same RUN prevents retaining package lists in the final layer. This is about image layer and size management, not PID 1 lifecycle differences, since RUN executes during build time.

## 6. Shell form and exec form in CMD

CMD specifies the default command or default arguments for a container when no override command is provided at runtime.

### 6.1. CMD shell form

Example:

~~~dockerfile
CMD echo "Container is running"
~~~

Docker runs the string via the default shell. This is convenient for short commands requiring shell expansion or shell operators.

However, when shell-form CMD acts as the main command, the shell can become PID 1. The application launched by the shell may be a child process. Stop signals sent to the container go to the main process; the shell does not necessarily forward signals to the child application as expected.

### 6.2. CMD exec form

Example:

~~~dockerfile
CMD ["nginx", "-g", "daemon off;"]
~~~

Docker invokes `nginx` directly. Nginx becomes the main process inside the container and receives stop signals per runtime behavior. For server services, this is usually the clearer declaration.

An example for a Java application:

~~~dockerfile
CMD ["java", "-jar", "/app/app.jar"]
~~~

If you run:

~~~bash
docker run my-java-app java -jar /app/app.jar --spring.profiles.active=prod
~~~

Because the image only declares CMD without ENTRYPOINT, everything after the image name replaces the entire default CMD. Thus, the command above supplies the full executable and arguments again. If you want to keep the executable fixed and only swap arguments, combine exec-form ENTRYPOINT with exec-form CMD as shown next.

### 6.3. CMD is not a mechanism to run multiple independent commands

CMD specifies only one default command for the container. If you need environment preparation before running the application, use an entrypoint script or move preparation steps into the build. Avoid stuffing long shell strings into CMD to perform unrelated tasks.

If shell form is required, keep the string concise, handle errors explicitly, and ensure the final process replaces the shell with `exec` where appropriate.

## 7. Shell form and exec form in ENTRYPOINT

ENTRYPOINT specifies the main executable the image is designed to run. It is commonly used when packaging a dedicated service or single-purpose tool.

### 7.1. ENTRYPOINT exec form

Example:

~~~dockerfile
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

When running:

~~~bash
docker run catalog-api
~~~

Docker launches Java with the declared arguments.

Additional arguments can be passed:

~~~bash
docker run catalog-api --spring.profiles.active=prod
~~~

The extra arguments are appended after the exec-form ENTRYPOINT. The application receives them as command-line arguments.

### 7.2. ENTRYPOINT shell form

Example:

~~~dockerfile
ENTRYPOINT java -jar /app/app.jar
~~~

Docker executes the command via the default shell. The shell can become PID 1 with Java as a child process. This can prevent SIGTERM reception and forwarding from behaving as expected.

Another consequence is that shell-form ENTRYPOINT does not combine with CMD or `docker run` command-line arguments in the usual way. If you need to pair a fixed executable with overridable default arguments, use exec-form ENTRYPOINT together with exec-form CMD.

### 7.3. Combining ENTRYPOINT and CMD

Common pattern:

~~~dockerfile
ENTRYPOINT ["python", "-m", "http.server"]
CMD ["8080"]
~~~

If you run:

~~~bash
docker run web-server
~~~

the executed command is equivalent to:

~~~bash
python -m http.server 8080
~~~

If you run:

~~~bash
docker run web-server 9000
~~~

The default CMD is replaced by the argument **9000**, producing:

~~~bash
python -m http.server 9000
~~~

Rules to remember:

- Exec-form ENTRYPOINT specifies the main program.
- Exec-form CMD supplies default arguments to ENTRYPOINT.
- Arguments passed after the image name when running the container replace the default CMD.
- If using shell-form ENTRYPOINT, do not rely on CMD or runtime arguments to configure the program as in the pattern above.

| Declaration | Role |
|---|---|
| CMD only | Default command of the container |
| Exec-form ENTRYPOINT only | Fixed program; can receive arguments at runtime |
| Exec-form ENTRYPOINT + exec-form CMD | Fixed program with overridable default arguments |
| Shell-form ENTRYPOINT | String executed via shell; limits combining CMD and runtime arguments |

## 8. Impact on signals and PID 1

This is the most critical difference between the two forms when declaring the application startup command.

When a container runs, the main process typically has PID 1 inside the container's PID namespace. `docker stop` sends a stop signal to the main process, usually SIGTERM by default. If the process does not exit within the timeout, Docker sends SIGKILL.

With exec form:

~~~dockerfile
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Java is invoked directly as the main process. The application can receive SIGTERM and run shutdown hooks, close connections, drain in-flight requests, and flush data.

With shell form:

~~~dockerfile
ENTRYPOINT java -jar /app/app.jar
~~~

A shell is launched to execute the string. If the shell remains PID 1 and Java is a child process, signals sent to PID 1 may not be forwarded as the application expects. Once the timeout expires, Docker may forcibly terminate the process with SIGKILL.

This does not mean shell form fails in every case. Certain shells or command forms may replace the shell with the final process, yet you should not rely on shell-specific optimizations or quirks to guarantee signal handling. Exec form clearly expresses the intent to run the application directly.

## 9. Using exec in an entrypoint script

Sometimes an application needs a preparation script before starting: validating configuration, creating directories, waiting on a dependency, or transforming parameters. You can use a shell script as ENTRYPOINT and use `exec` to replace the shell with the application.

Example entrypoint file:

~~~sh
#!/bin/sh
set -eu

echo "Preparing application"

if [ -n "$APP_CONFIG" ]; then
    echo "Using application configuration"
fi

exec "$@"
~~~

Dockerfile:

~~~dockerfile
COPY entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod +x /usr/local/bin/entrypoint.sh

ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["java", "-jar", "/app/app.jar"]
~~~

When the container starts, the entrypoint script performs setup. Then **exec "$@"** replaces the shell with the program and arguments provided by CMD or the runtime command line. The application becomes the main process and receives signals directly.

Scripts must be saved with appropriate line endings and execute permissions. If a script is created on Windows, watch out for CRLF line endings, which can prevent the shebang from working as expected inside a Linux container. Use LF and verify executable permissions during the build.

Not every script needs `exec`. If a script must continue supervising child processes or managing multiple processes, it needs explicit signal handling, waiting, and exit code propagation. For a container running a single main application, `exec` is usually the simplest option.

## 10. The SHELL instruction and Windows environments

The SHELL instruction changes the shell used for subsequent shell-form instructions, including RUN, CMD, and ENTRYPOINT.

On Linux, you can select Bash if the image includes Bash:

~~~dockerfile
SHELL ["/bin/bash", "-o", "pipefail", "-c"]

RUN set -euo pipefail \
    && echo "Build started" \
    && printf '%s\n' "Build completed"
~~~

Here, shell-form RUN uses Bash as configured by SHELL. The `pipefail` option makes pipelines return an error if any command in the pipe fails, rather than relying only on the exit code of the last command.

On Windows, the default shell is typically `cmd`. You can configure PowerShell for shell form:

~~~dockerfile
SHELL ["powershell", "-Command"]
RUN Write-Host "Building image"
~~~

Exec form still invokes executables directly and does not automatically use SHELL to parse strings. If PowerShell is needed in exec form, declare PowerShell as the executable and pass the required arguments in the JSON array.

SHELL does not turn exec form into shell form. It only changes the shell used by instructions written in shell form.

## 11. Choosing the right form for each instruction

Apply these practical rules:

| Scenario | Recommended form | Reason |
|---|---|---|
| RUN a simple executable and arguments | Exec form or shell form | Choose whichever is clearest for the need |
| RUN with pipes, redirections, or shell conditionals | Shell form | Shell processes the syntax directly |
| CMD running a server application | Exec form | Application runs as the main process |
| ENTRYPOINT running the main application | Exec form | Clear signal delivery and argument passing |
| ENTRYPOINT needing environment setup | Script + exec | Script prepares environment then replaces itself with the application |
| Fixed ENTRYPOINT with default CMD arguments | Both in exec form | Predictable argument combination rules |
| Command needing shell expansion at runtime | Shell form or explicit shell invocation | Variables and operators are interpreted by the shell |

A helpful rule of thumb is choosing syntax that makes the executable and argument boundaries obvious. Use a shell when shell features are genuinely needed; for the container's main process, prefer exec form or a wrapper ending with `exec`.

## 12. Common mistakes

**Using exec form while expecting variables to expand automatically.** Inside the array, strings containing `$HOME` are passed verbatim unless a shell or the application evaluates them. Invoke a shell explicitly or let the application read environment variables.

**Using pipes in exec form as if writing shell.** Pipe and redirection characters are treated as literal arguments when no shell is present. Switch to shell form or invoke a shell with appropriate flags.

**Using shell-form ENTRYPOINT and expecting CMD to supply arguments.** Shell-form ENTRYPOINT does not combine with CMD and runtime arguments under standard rules. Use exec form for both ENTRYPOINT and CMD when needing a fixed program with default arguments.

**Using shell form to run a server and losing stop signals.** The shell can stay PID 1 and fail to forward SIGTERM to child processes. Use exec form or a script ending with `exec`.

**Writing invalid JSON arrays.** Exec form requires double-quoted strings and proper JSON escaping. Check commas, brackets, and backslashes.

**Putting multiple services into a long CMD string.** A container should normally have one clear main process. If multiple processes are required, use a proper supervisor or split services into separate containers.

**Assuming exec-form RUN changes how the application runs after container startup.** RUN executes only during the build stage. CMD and ENTRYPOINT determine the default startup command when creating containers.

## 13. Lab: observing differences between the two forms

This lab uses Alpine to compare shell expansion and main process behavior.

### 13.1. Observing variable expansion

Run shell form:

~~~bash
docker run --rm alpine:3.20 sh -c 'export APP_MODE=training; echo "$APP_MODE"'
~~~

The output prints the value of `APP_MODE` expanded by the shell.

Run a direct exec-form command:

~~~bash
docker run --rm alpine:3.20 echo '$APP_MODE'
~~~

The `echo` command receives the string **$APP_MODE** as a literal argument. Docker does not automatically expand variables in this string.

Invoke a shell explicitly in exec form:

~~~bash
docker run --rm alpine:3.20 sh -c 'APP_MODE=training; echo "$APP_MODE"'
~~~

Now the shell expands the variable because the command explicitly requested running `sh`.

### 13.2. Comparing CMD in a Dockerfile

Create a test Dockerfile with shell form:

~~~dockerfile
FROM alpine:3.20
ENV APP_MODE=training
CMD echo "mode=$APP_MODE"
~~~

Build and run:

~~~bash
docker build -t form-shell .
docker run --rm form-shell
~~~

Create another Dockerfile using exec form:

~~~dockerfile
FROM alpine:3.20
ENV APP_MODE=training
CMD ["echo", "mode=$APP_MODE"]
~~~

Build and run:

~~~bash
docker build -t form-exec .
docker run --rm form-exec
~~~

In the second image, `echo` receives the string with the unexpanded variable. You can change CMD to invoke `sh` explicitly if shell expansion is desired.

### 13.3. Observing stop signals

Create a Dockerfile:

~~~dockerfile
FROM alpine:3.20
CMD ["sh", "-c", "trap 'echo received TERM; exit 0' TERM; while :; do sleep 1; done"]
~~~

Build and run the container:

~~~bash
docker build -t signal-lab .
docker run -d --name signal-lab signal-lab
~~~

Stop the container:

~~~bash
docker stop --time 5 signal-lab
docker logs signal-lab
docker inspect --format '{{.State.ExitCode}}' signal-lab
~~~

In this example, the shell is invoked explicitly as the main process. The shell script sets a `trap` to handle SIGTERM. Inspect the logs and exit code to observe how an application can shut down gracefully when receiving a signal.

Try replacing CMD with a program launched directly in exec form, or use an entrypoint script ending with `exec`. Compare how the main process receives signals and exits.

Clean up the container after observing:

~~~bash
docker rm signal-lab
~~~

## 14. Checklist before finalizing a Dockerfile

- [ ] Identified whether the instruction being declared is RUN, CMD, or ENTRYPOINT.
- [ ] Chose shell form when shell syntax is needed, or exec form when direct invocation is needed.
- [ ] Exec form is a valid JSON array with properly double-quoted strings.
- [ ] Not expecting exec form to expand variables, pipes, or redirections automatically.
- [ ] If a shell is needed in exec form, invoked the shell explicitly.
- [ ] Container's main process is clearly defined and can receive stop signals.
- [ ] ENTRYPOINT and CMD are combined according to desired argument rules.
- [ ] Wrapper scripts use `exec` when merely preparing the environment before launching a single main application.
- [ ] Default shell matches the base image OS and any SHELL instruction used.
- [ ] Verified start, stop, exit code, and log behavior in a test environment.

## 15. Conclusion

Shell form asks a shell to parse and run a command string. It is convenient when environment variables, pipes, redirections, or shell conditionals are needed. Exec form invokes the executable directly with explicitly declared arguments, does not expand shell syntax automatically, and is generally better suited for CMD or ENTRYPOINT running the main application.

In a Dockerfile, RUN performs work at build time, while CMD and ENTRYPOINT decide how containers start. Combining exec-form ENTRYPOINT with exec-form CMD lets you define a fixed program and easily overridable default arguments. When an environment setup script is needed, end the script with `exec` so the application becomes the main process. These choices help containers handle signals properly, return reliable exit codes, and remain straightforward to operate.
