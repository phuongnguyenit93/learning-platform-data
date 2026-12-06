# Common Container Troubleshooting

## Entrypoint Failures Due to Shebang, Execute Permissions, or CRLF Line Endings

A container may be created successfully yet exit immediately on startup because Docker cannot execute its entrypoint script. Common causes include a shebang pointing to a missing interpreter, a file lacking execute permission, parent directories blocking traversal, a filesystem mounted with `noexec`, or a script saved with Windows CRLF line endings. Typical error messages include **exec format error**, **permission denied**, **no such file or directory**, **bad interpreter**, or messages containing **^M**.

Error messages can be misleading. The file `/app/entrypoint.sh` may exist on disk, yet the kernel still returns `no such file or directory` because the shebang interpreter—such as `/bin/bash`—is missing from the image. Similarly, a script may appear executable on a developer workstation yet lose its execute bit inside the build context or image. Effective diagnosis requires inspecting the file's leading bytes, interpreter path, line endings, mode/owner, parent directory permissions, mount options, and effective `ENTRYPOINT`/`CMD` configuration.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, managing networking, storage, resources, security, and deployment lifecycles. Entrypoint failures illustrate directly how image filesystems, Linux permissions, and runtimes interact when launching a container's initial process.

### 1. How Is an Entrypoint Executed?

When Docker starts a container, the runtime creates a process from the image configuration and runtime options. An image can declare `ENTRYPOINT` and `CMD`; both fields combine to form the executable and arguments for the container's main process.

~~~dockerfile
FROM alpine:3.20
COPY entrypoint.sh /usr/local/bin/entrypoint.sh
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["serve"]
~~~

The runtime asks the kernel to execute `/usr/local/bin/entrypoint.sh` with the argument `serve`. If the file is a text script, the kernel reads the first line starting with `#!` to locate the interpreter:

~~~sh
#!/bin/sh
echo "Starting application"
exec /app/server "$@"
~~~

In this example, the interpreter is `/bin/sh`. The kernel starts the interpreter and passes the script and arguments according to shebang rules. If the interpreter does not exist, is not executable, or cannot be accessed, process creation fails before the script body ever runs.

With exec-form `ENTRYPOINT`, Docker executes the file directly, so the script needs a valid shebang and the execute bit:

~~~dockerfile
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
~~~

With shell form, Docker invokes the image's default shell to run the command, usually `/bin/sh -c` on Linux:

~~~dockerfile
ENTRYPOINT /usr/local/bin/entrypoint.sh
~~~

This depends on a shell existing inside the image and alters how signals and arguments are passed. For minimal or `distroless` images without a shell, shell form is generally unsuitable.

### 2. Recognizing Common Error Messages

| Message | Possible Cause | Check First |
|---|---|---|
| `exec format error` | Script missing shebang, malformed shebang, BOM before `#!`, invalid executable format, or wrong binary architecture | Check leading bytes, shebang, and file type |
| `permission denied` | Missing execute bit, missing parent directory traverse permission, `noexec` mount, ACL/LSM denial, or insufficient user privileges | Check mode, owner, directory permissions, and mounts |
| `no such file or directory` even though script exists | Interpreter in shebang missing, wrong path, or CRLF adds a CR character | Check interpreter path and line endings |
| `/bin/sh^M: bad interpreter` | Shebang line ends with CRLF; carriage return treated as part of interpreter name | Convert file to LF |
| `/usr/bin/env` cannot find `bash` with CR | Shebang uses `env` but interpreter name has trailing CR | Convert file to LF and confirm `bash` is in the image |
| `bad interpreter: Permission denied` | Interpreter exists yet cannot be executed or path is blocked | Check interpreter mode, parent directories, mounts, and policy |
| Container starts then immediately exits | Script executed but inner command failed, `exec` omitted, or foreground process ended | Read exit code and logs after ruling out exec errors |

A single message does not always have one cause. `Permission denied` may stem from file permissions, directory permissions, `noexec`, SELinux/AppArmor, or runtime policies. Gather evidence before broadly loosening permissions.

### 3. What Is a Shebang?

A shebang consists of the two bytes `#!` at the start of a file, followed by an interpreter path and optionally a single argument:

~~~sh
#!/bin/sh
~~~

or:

~~~sh
#!/usr/bin/env bash
~~~

Requirements to verify:

- The two characters `#!` must occupy the very first bytes of the file; no blank lines, spaces, or UTF-8 BOM may precede them.
- The interpreter path must be an absolute path that exists in the container filesystem.
- The interpreter must be executable, and every parent directory along its path must allow access.
- When using `/usr/bin/env bash`, the image must include `/usr/bin/env` and `bash` must reside in `PATH`.
- Never assume every Linux image includes Bash; Alpine defaults to BusyBox `sh`, while `distroless` may include no shell at all.

The shebang instructs the kernel which interpreter to invoke when executing the script. It does not install the interpreter into the image. A script with `#!/bin/bash` will not run on an image containing only `/bin/sh`.

### 4. Choosing an Interpreter Matching the Base Image

| Base Image or Environment | Commonly Available Interpreters | Appropriate Shebang |
|---|---|---|
| Full Debian/Ubuntu | `/bin/sh`, often Bash if installed | `#!/bin/sh` or `#!/bin/bash` once Bash is confirmed |
| Default Alpine | `/bin/sh` (BusyBox `ash`) | `#!/bin/sh` |
| BusyBox-only image | `/bin/sh` | `#!/bin/sh` |
| Image with Python at `/usr/local/bin/python` | Python at that path | `#!/usr/local/bin/python` |
| Distroless | Usually no shell | Avoid shell entrypoints; run binary directly or pick an image with the needed interpreter |

Do not blindly switch a shebang from Bash to `sh`. Scripts using Bash features such as arrays, `[[ ... ]]`, process substitution, or Bash parameter expansions may fail under POSIX `sh`. Two valid fixes exist: install the required interpreter into the image, or rewrite the script in POSIX syntax and use `/bin/sh`.

Check available interpreters inside an image if it contains a shell:

~~~bash
docker run --rm --entrypoint /bin/sh my-app:debug -c 'command -v sh; command -v bash; command -v env'
~~~

For `distroless` images, do not assume you can run a shell inside the image. Use `docker create` and `docker cp` to inspect files, or use a debug image workflow sharing the same filesystem/application layer.

### 5. Shebang Pitfalls When Using `/usr/bin/env`

The shebang:

~~~sh
#!/usr/bin/env bash
~~~

tells the kernel to run `/usr/bin/env`, which then searches `PATH` for `bash`. While helpful when interpreter paths vary across systems, it adds dependencies:

1. `/usr/bin/env` must exist and be executable.
2. `PATH` at process startup must include the directory containing Bash.
3. Bash must be installed inside the image.
4. The shebang line must end with LF, not CRLF.

If `/usr/bin/env` is missing, the kernel reports `no such file or directory`. If `env` exists yet Bash is absent from `PATH`, `env` reports it cannot find `bash`. With CRLF, `env` looks for a binary named `bash` with a trailing carriage return.

Some systems support `env -S` to split multiple shebang arguments, though support varies by `env` and kernel versions. Avoid relying on extended syntax unless the target image guarantees compatibility.

### 6. How CRLF and LF Differ

Windows typically uses CRLF (`\r\n`) for line endings, whereas Linux/Unix uses LF (`\n`). In shell scripts, a `\r` at the end of the shebang line can be parsed as part of the interpreter name.

Example file with CRLF:

~~~text
#!/bin/sh\r\n
echo "hello"\r\n
~~~

The kernel tries to execute an interpreter named `/bin/sh` with a trailing carriage return, which does not exist. The result is `bad interpreter` or `no such file or directory`, even though `/bin/sh` is present.

CRLF also breaks subsequent lines. The shell may treat `\r` as part of tokens, arguments, variable values, or paths. Therefore, convert the entire script to LF, not merely the first line.

### 7. Detecting CRLF, BOM, and Hidden Characters

Inspect the file on Linux:

~~~bash
file entrypoint.sh
sed -n '1,5l' entrypoint.sh
od -An -t x1 -N 32 entrypoint.sh
~~~

Meaning:

- `file` identifies line-ending styles and script types.
- `sed -n 'l'` reveals line-ending characters; CR appears as `\r` or `\r$`.
- `od` dumps the file's leading bytes. A valid shebang starts with `23 21` (hex for `#` and `!`).
- A UTF-8 BOM begins with `ef bb bf`; if those three bytes precede `#!`, the kernel will not recognize the shebang at byte zero.

Example leading bytes:

~~~text
23 21 2f 62 69 6e 2f 73 68 0a
~~~

This is `#!/bin/sh` terminated by LF. If instead you see:

~~~text
ef bb bf 23 21 2f 62 69 6e 2f 73 68
~~~

the file has a UTF-8 BOM before the shebang. Save it as UTF-8 without BOM.

### 8. Converting Scripts from CRLF to LF

Using `dos2unix`:

~~~bash
dos2unix entrypoint.sh
~~~

Or using `sed` on Linux:

~~~bash
sed -i 's/\r$//' entrypoint.sh
~~~

In standard build workflows, fix line endings directly in the repository so every build host gets identical content. After converting, verify again with `file`, `sed -n 'l'`, or `od`.

Do not strip CR from a single line while leaving the rest untouched. Ensure every line uses LF and no BOM precedes the shebang.

### 9. Preventing CRLF Recurrence with Git

In repositories, use `.gitattributes` to enforce LF checkout for shell scripts:

~~~gitattributes
*.sh text eol=lf
Dockerfile text eol=lf
~~~

After adding the rule, renormalize existing files per repository conventions and inspect the diff. Developer `core.autocrlf` settings can affect checkout line endings; `.gitattributes` establishes explicit per-file rules.

Safe workflow:

1. Add LF rules for scripts and required config files.
2. Convert existing scripts to LF.
3. Inspect the diff to avoid unintended content edits.
4. Commit the files and `.gitattributes`.
5. Build the image from a clean checkout in CI.
6. Verify leading bytes and line endings inside the built image artifact.

Do not trust how an editor on a local workstation displays a file; CR characters are often invisible unless whitespace rendering is enabled.

### 10. Checking Script Execute Permissions

For the kernel to execute a shebang script directly, the file must have the execute bit for the process user. Check:

~~~bash
ls -l entrypoint.sh
stat -c '%A %a %U:%G %n' entrypoint.sh
~~~

Example permissions:

~~~text
-rwxr-xr-x 755 app app entrypoint.sh
~~~

The `x` bit allows execution for owner/group/other depending on mode and process identity. If the script is `-rw-r--r--` (`0644`), direct invocation fails even with valid content and shebang.

Fix permissions during build:

~~~dockerfile
COPY entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod 0755 /usr/local/bin/entrypoint.sh
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
~~~

Or use `COPY --chmod`:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20
COPY --chmod=0755 entrypoint.sh /usr/local/bin/entrypoint.sh
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
~~~

`COPY --chmod` sets the mode right inside the copy instruction, avoiding an extra `chmod` layer. Syntax support depends on the Dockerfile frontend/BuildKit; specify an appropriate syntax directive for your build environment.

### 11. Execution Permissions Depend on More Than Just the File

To execute a file, a process also needs permission across every component of the path:

- Every parent directory requires `x` (traverse) permission for the user/group.
- The file requires execute permission if invoked directly via `exec`.
- The interpreter must exist, be executable, and be reachable.
- If the script lives on a bind mount or volume, check the mount's actual mode/owner.
- ACLs, SELinux, AppArmor, or other security policies can deny access even when mode bits look right.

For instance, a file with mode `0755` inside `/opt/app` where only a different owner can traverse `/opt/app` still yields `permission denied`. Inspect every path segment:

~~~bash
namei -l /opt/app/entrypoint.sh
~~~

If the image lacks `namei`, check each directory sequentially using `stat` or `ls -ld`. Never run `chmod -R 777` as a quick fix; that grants overly broad write permissions and weakens security.

### 12. `noexec` Mounts and Execute Permissions

A filesystem mounted with `noexec` prevents the kernel from executing files directly from that mount even if the execute bit is set. Inspect the mount:

~~~bash
findmnt -T /opt/app/entrypoint.sh -o TARGET,FSTYPE,OPTIONS
~~~

If `noexec` appears, review mount policy and script placement. Some temporary directories or hardened volumes intentionally enforce `noexec`. Place executables inside a suitable image filesystem path—such as `/usr/local/bin`—rather than weakening mount options unnecessarily.

`noexec` blocks direct execution from the mount, though an interpreter binary elsewhere may still read a script as data if readable, e.g. `/bin/sh /mounted/script.sh`. Do not treat calling via an interpreter as a way to bypass security policy; respect the mount's intent and place scripts properly.

### 13. Checking Owner and Runtime User

A script may be executable by `root` yet not by another user. Docker runs processes under the user declared in the Dockerfile or overridden via `--user`/Compose `user`.

Check user:

~~~bash
docker inspect --format 'ConfiguredUser={{.Config.User}}' app
docker exec app id
~~~

Check file mode and owner inside the container if a shell exists:

~~~bash
docker exec app ls -l /usr/local/bin/entrypoint.sh
~~~

If the container fails to start and `docker exec` cannot run, create an unstarted container and copy the file out for inspection:

~~~bash
docker create --name inspect-entrypoint my-app:debug
docker cp inspect-entrypoint:/usr/local/bin/entrypoint.sh ./entrypoint.from-image.sh
docker rm inspect-entrypoint
~~~

Inspect the copied file's permissions/contents and cross-check against the Dockerfile and build context. Note that `docker cp` may create the host file with metadata that differs in some runtime respects; inspecting the image filesystem remains authoritative for stored contents and modes.

### 14. File Modes in Git and the Docker Build Context

Git tracks a file's executable bit in its index. Inspect it:

~~~bash
git ls-files --stage entrypoint.sh
~~~

Mode `100755` denotes executable; `100644` denotes a regular non-executable file. Set the execute bit if missing:

~~~bash
git update-index --chmod=+x entrypoint.sh
~~~

Verify staged diff and commit. On Windows, filesystems and checkout tools do not represent POSIX execute bits identically to Linux, so tracking the execute bit in Git and setting modes explicitly in the Dockerfile produces consistent builds.

Docker builds pull files from the build context. If `.dockerignore` excludes the script, `COPY` fails or misses updates. If built from the wrong directory, the image may contain a stale copy. Verify build context, `COPY` source paths, and image digests when investigating.

### 15. Errors Caused by a Missing Interpreter in the Image

A common scenario:

~~~sh
#!/bin/bash
set -e
echo "starting"
~~~

The script is copied into default Alpine, where Bash is not installed. The file exists with mode `0755`, yet the kernel cannot find `/bin/bash` and reports `no such file or directory`.

Two ways to fix:

**Option 1: Install Bash if the script genuinely needs Bash.**

~~~dockerfile
FROM alpine:3.20
RUN apk add --no-cache bash
COPY --chmod=0755 entrypoint.sh /usr/local/bin/entrypoint.sh
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
~~~

**Option 2: Rewrite the script for POSIX `sh` if Bash-specific features are unnecessary.**

~~~sh
#!/bin/sh
set -eu
echo "starting"
exec /app/server
~~~

Never change `#!/bin/bash` to `#!/bin/sh` if the script still uses Bash-only syntax. Verify syntax and test on the actual base image.

### 16. Errors Due to Missing Shebang or BOM

A script starting directly with shell commands without a shebang may work when invoked via an explicit interpreter:

~~~bash
/bin/sh entrypoint.sh
~~~

Yet when Docker invokes it directly:

~~~bash
./entrypoint.sh
~~~

the kernel must recognize an executable format. Plain text lacking a shebang triggers `exec format error` or invocation-dependent failures. Always include a valid shebang on scripts executed directly.

A UTF-8 BOM before `#!` prevents the first two bytes from being `#!`. Save scripts as UTF-8 without BOM, with no blank lines, comments, or whitespace before the shebang.

### 17. Distinguishing `exec` Errors from Errors Inside the Script

If the kernel cannot launch the script or interpreter, the script body never executes. Once the interpreter starts, the script runs and may subsequently fail on an inner command.

| Symptom | Likely Failure Stage |
|---|---|
| `exec format error` immediately on process creation | Kernel could not recognize a valid executable/shebang |
| `no such file or directory` while script path exists | Interpreter or path component missing; possibly CRLF |
| `permission denied` before any script logs appear | Execute/traverse permissions, mount options, or security policy |
| Initial script log appears, then non-zero exit | Interpreter launched; failure is inside script logic or commands |
| Container runs then stops with app exit code | Process was created; read logs and exit code to debug the body |

You can place a non-sensitive startup log line at the top of the script to confirm the interpreter started:

~~~sh
#!/bin/sh
set -eu
echo "entrypoint: interpreter started"
exec /app/server
~~~

Never log secrets or the entire environment for debugging. When failure occurs before that first log line, focus on shebang, interpreter, mode, and path.

### 18. Using `docker run --entrypoint` to Isolate Errors

If the image includes a shell, override the entrypoint to open a diagnostic shell:

~~~bash
docker run --rm --entrypoint /bin/sh my-app:debug -c '
  ls -l /usr/local/bin/entrypoint.sh
  file /usr/local/bin/entrypoint.sh
  sed -n "1,5l" /usr/local/bin/entrypoint.sh
  command -v sh
  command -v bash || true
'
~~~

This bypasses the original entrypoint and runs the shell instead. It helps inspect files, though it only works if `/bin/sh` exists in the image. For `distroless` images, use `docker create` + `docker cp` or a debug image sharing the same filesystem/application layer.

Once the cause is clear, test the original entrypoint again:

~~~bash
docker run --rm my-app:debug
~~~

Never let debug entrypoint overrides slip into production deployments.

### 19. Inspecting ENTRYPOINT and CMD Configuration in the Image

Read image configuration:

~~~bash
docker image inspect --format \
  'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}} User={{.Config.User}} WorkingDir={{.Config.WorkingDir}}' \
  my-app:debug
~~~

Read created container configuration:

~~~bash
docker inspect --format \
  'Path={{.Path}} Args={{json .Args}} User={{.Config.User}} Status={{.State.Status}} Exit={{.State.ExitCode}} Error={{.State.Error}}' \
  my-app-container
~~~

`Config.Entrypoint` and `Config.Cmd` show image/container declarations; `Path` and `Args` show the executable/arguments Docker prepared for the container. They reveal command overrides, though they do not prove the executable exists or has proper filesystem permissions.

### 20. Writing Safe, Easy-to-Diagnose Entrypoints

A shell entrypoint should be concise, declare its interpreter clearly, handle errors, and use `exec` to replace the shell with the main process:

~~~sh
#!/bin/sh
set -eu

if [ ! -x /app/server ]; then
  echo "entrypoint: /app/server is missing or not executable" >&2
  exit 126
fi

exec /app/server "$@"
~~~

`set -e` causes the shell to exit on failing commands in applicable contexts; `set -u` errors on unset variables. Understand shell edge cases in conditionals, pipelines, and functions; do not treat `set -e` as complete error handling.

`exec` replaces the shell with the application so the main process receives stop signals directly. When a script falls back to a default command or forwards `CMD` arguments:

~~~sh
#!/bin/sh
set -eu

if [ "$#" -eq 0 ]; then
  set -- /app/server
fi

exec "$@"
~~~

Never use `eval` to construct commands from untrusted strings. Keep arguments as distinct elements to avoid quoting bugs and injection risks.

### 21. Dockerfile Template with Explicit Permissions

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20

WORKDIR /app
COPY --chmod=0755 entrypoint.sh /usr/local/bin/entrypoint.sh
COPY --chmod=0755 server /app/server

USER 10001:10001
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["serve"]
~~~

Before building, verify `entrypoint.sh` uses LF and `/bin/sh` exists in the base image. User `10001` must be able to read the script, traverse its parent directories, and execute the binary. If the script or binary accesses config files or volumes, set explicit ownership and permissions rather than opening permissions globally.

For `distroless` images, consider running the binary directly with exec-form `ENTRYPOINT` instead of adding a shell script:

~~~dockerfile
ENTRYPOINT ["/app/server"]
CMD ["serve"]
~~~

### 22. Ordered Diagnosis to Avoid Misguided Fixes

When an entrypoint fails, follow this order:

1. **Confirm the right image and command:** verify image ID/digest, `ENTRYPOINT`, `CMD`, and runtime overrides.
2. **Confirm the file exists:** check the absolute path inside the image, not just on the host.
3. **Check leading bytes:** `#!` must be the first two bytes, with no BOM.
4. **Check the interpreter:** verify the path exists, is executable, and matches the base image.
5. **Check line endings:** convert CRLF to LF.
6. **Check file mode:** verify the execute bit if invoked directly.
7. **Check path permissions:** ensure parent directories allow traverse and the runtime user has required access.
8. **Check mounts:** confirm the file is not sitting on an unintended `noexec` filesystem.
9. **Check policies:** check ACLs, SELinux/AppArmor, or runtime policies if mode and path look right.
10. **Separate inner script failures:** if startup logs appeared, inspect subsequent command logs and exit codes.

Fix one root cause at a time and rebuild the image. Never default to `chmod -R 777`, running everything as `root`, or enabling `privileged`.

### 23. Quick Diagnostic Reference Table

| Symptom | Diagnostic Command | Common Fix |
|---|---|---|
| `exec format error` | `od -An -t x1 -N 16 entrypoint.sh`; check shebang | Add valid shebang, remove BOM, verify executable format |
| `bad interpreter` with `^M` | `file entrypoint.sh`; `sed -n '1l' entrypoint.sh` | Convert CRLF to LF |
| `no such file or directory` while script exists | Test interpreter via `test -x /bin/sh`; inspect shebang bytes | Fix path or install required interpreter |
| `permission denied` | `stat`, `namei -l`, `findmnt -T` | Fix mode/owner/path or move file off `noexec` mount |
| Works as root, fails as non-root | `id`, `stat`, check parent directories and UID/GID | Grant precise read/traverse/execute permissions to runtime user |
| Works on host, fails in image | `docker image inspect`, `docker create`, `docker cp` | Verify copied file, mode, interpreter, and line endings in image |
| Entrypoint starts then app exits | `docker logs`, `docker inspect .State.ExitCode` | Investigate command, env vars, dependencies, and script logic |

### 24. Prevention Checklist

- [ ] Script has a shebang at byte zero, with no BOM.
- [ ] Shebang points to an interpreter present in the base image.
- [ ] Script syntax matches the chosen interpreter.
- [ ] All shell scripts are saved with LF line endings.
- [ ] Repository includes `.gitattributes` enforcing LF on shell scripts.
- [ ] Execute bit is tracked in Git or set explicitly with `COPY --chmod`.
- [ ] Runtime user has read access to the script and traverse access to parent directories.
- [ ] Both interpreter and executable have execute permissions.
- [ ] Mount containing the entrypoint is not unexpectedly `noexec`.
- [ ] Never use `chmod -R 777` or run as `root` just to bypass permissions.
- [ ] `ENTRYPOINT`/`CMD` use exec form for clean process and signal handling.
- [ ] Built images are tested using the exact digest intended for deployment.
- [ ] Startup logs contain only non-sensitive diagnostic information.

Entrypoint failures occur at the boundary between image files, interpreters, and runtime permissions. The shebang must begin at byte zero and reference a real interpreter; scripts need LF line endings and proper execute bits; and all parent directories and mounts must allow access. Inspecting leading file bytes, modes, UID/GIDs, mount options, and image `ENTRYPOINT`/`CMD` distinguishes `exec format error`, `no such file or directory`, and `permission denied`, allowing targeted fixes to the build artifact instead of weakening container security.
