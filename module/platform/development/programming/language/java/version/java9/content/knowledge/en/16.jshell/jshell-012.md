# Managing Trusted Input Sources and Closing JShell When Done

JShell lets you enter and execute Java directly in an interactive session. Each snippet can call JDK APIs, external libraries, access files, read environment variables, open network connections, or launch child processes with the privileges of the JShell process. Therefore, code sources and libraries loaded into JShell must be verified before execution. When work is finished, opened resources must be closed and the session exited properly.

The two goals of this workflow are:

- **Trust input sources:** know where code comes from, inspect contents and dependencies, and limit the privileges of the execution environment.
- **End sessions cleanly:** close resources, stop background tasks, exit JShell, and verify the process has terminated.

## 1. Input Sources to Inspect

JShell inputs are not limited to Java lines typed at the prompt. Consider every component that can influence execution:

| Source | Example | Risks to Assess |
|---|---|---|
| Directly entered code | Expressions, methods, classes pasted into JShell | Code can read, modify, or transmit data using the current user's privileges |
| JShell scripts | `.jsh` files loaded via `/open` | Scripts can contain many snippets and commands with side effects |
| External libraries | JARs on the class path or module path | Library code also executes in the process; dependencies can pull in transitive dependencies |
| Startup code | Startup scripts or custom launch configurations | Content can execute before the user begins interacting |
| Data and configuration | Config files, environment variables, system properties | May contain secrets, paths, or sensitive endpoints |
| Network-downloaded content | Scripts, JARs, code examples, or commands from websites | Sources can be spoofed, altered, or contain malicious code |

Never assume a piece of code is safe merely because it is short, looks easy to understand, or was shared in documentation. A single method call can lead to other code inside a library, read files, make network calls, or spawn child processes.

## 2. Understanding JShell's Execution Privileges

JShell executes Java code in the process environment and can use the privileges held by the account running it. For example, code can:

- Read files the account has permission to read and write to files the account has permission to write.
- Read environment variables and system properties available in the process.
- Connect to network systems reachable by the machine.
- Create threads, open sockets, launch child processes, or use native libraries.
- Call APIs of libraries placed on the class path or module path.

Therefore, do not run unverified scripts under an administrator account or on a machine holding production credentials. Do not enter passwords, access tokens, private keys, cookies, or customer data into snippets for testing.

**JShell is not a sandbox for untrusted Java code.** Do not rely on the Security Manager to isolate code: this mechanism was deprecated for removal in JDK 17 and permanently disabled in JDK 24. Enforce privilege controls at the operating system and runtime environment level.

## 3. Verifying Code Sources Before Execution

Before entering code or loading a `.jsh` file:

1. Identify the author, repository, or publisher. Prefer official sources and organization-approved distribution channels.
2. Check the URL, repository name, branch, tag, or commit. Do not rely on a filename or account name resembling an official source.
3. Read the entire script, including indirectly called sections, imports, class declarations, and JShell commands.
4. Look for actions with side effects such as file read/write, network calls, credential handling, running ProcessBuilder or Runtime.exec, creating threads, or loading more code.
5. Confirm the script performs only operations necessary for testing.
6. If the source cannot be verified or an important piece of code is not understood, do not load it into a session with access to real data.

Do not directly run terminal commands copied from an unverified website or chat. Read the command, understand each parameter, and check target paths before running.

### Checking File Integrity

If the publisher provides a checksum, compare the downloaded file's checksum with a value obtained from an independent trusted channel. For example:

On Linux:

~~~bash
sha256sum trusted-demo.jsh
~~~

On macOS:

~~~bash
shasum -a 256 trusted-demo.jsh
~~~

On Windows PowerShell:

~~~powershell
Get-FileHash .\trusted-demo.jsh -Algorithm SHA256
~~~

A checksum only confirms that the file matches a reference value. If the reference value also came from the same untrusted source, the comparison does not prove the publisher is legitimate.

For digitally signed artifacts, verify the signature and signer identity according to your organization's trust procedures. A valid signature shows the content was signed by the corresponding key; you still need to verify that the key actually belongs to the expected publisher.

## 4. Controlling Libraries and Dependencies

Libraries loaded into JShell have the same ability to execute code within the process. A JAR from an unknown source can contain code that runs as soon as a class is initialized or when its methods are called.

When using dependencies:

- Obtain JARs only from approved repositories or registries.
- Pin dependency versions; avoid dynamic versions or downloading unspecified artifacts.
- Check transitive dependencies, since one library can pull in many others.
- Use checksums, signatures, or build-tool dependency verification mechanisms when supported by your organization.
- Do not put an entire directory containing arbitrary JARs onto the class path.
- Only provide a class path and module path containing libraries that are actually needed.

For example, if an approved library is needed:

~~~bash
jshell --class-path lib/approved-client.jar
~~~

This command only adds the JAR to the class path; it does not verify the JAR's safety. Origin and integrity verification must be completed before launching.

For Maven or Gradle projects, use dependency configurations managed in the repository, inspect the dependency tree, and enable appropriate dependency locking or verification mechanisms. Do not download a random dependency from a URL and pass it directly into JShell.

## 5. Creating a Least-Privilege Execution Environment

When testing trusted code that may affect files or services, use a dedicated test account and working directory:

- Run under a standard account without administrator or root privileges.
- Use a separate test directory; grant read/write permissions only to required files.
- Do not mount directories containing SSH keys, credentials, sensitive source code, or production data into the test environment.
- Use mock data and test endpoints.
- Limit environment variables and system properties to what is needed.
- Set timeouts and resource limits for tasks that might run long.
- Record the JDK, library versions, and environment configuration so results can be reproduced.

For code that cannot be fully verified or has an uncertain origin, do not run it in a normal JShell session on a work machine. If testing is necessary, use a disposable VM or container with an unprivileged account, restricted filesystem, CPU/memory limits, network disabled or restricted to required endpoints, and no mounted secrets. Containers only provide an isolation layer when properly configured; do not treat default containers as an absolute security boundary.

## 6. Loading Scripts in a Controlled Manner

Before using /open, inspect the `.jsh` file contents in an editor or text viewer. Verify:

- The file comes from a verified repository or source.
- Every snippet and JShell command is within the task scope.
- There are no unexpected commands that delete data, change configuration, download code, or exfiltrate data.
- Dependencies and file paths are explicitly specified.
- No credentials or sensitive data are hard-coded.

When needing to quickly test a script, open it in a test environment with mock data. Do not load files from a Downloads folder or shared folder merely because the filename looks familiar.

A simple workflow:

~~~text
$ jshell --version
$ jshell
jshell> /open trusted-demo.jsh
jshell> /list
~~~

The /list command helps view loaded snippets. It is not a security inspection tool and does not replace reviewing script contents before execution. If the script performs external actions, inspect the results and impact in the test environment.

## 7. Managing Secrets and Sensitive Data

JShell is great for quick experiments, yet history and scripts can store entered inputs. Treat them like source code files that others could read.

- Do not directly enter passwords, tokens, private keys, session cookies, or connection strings containing authentication details.
- Do not save credentials in `.jsh` files, history files, command lines, or repositories.
- Do not print all environment variables, system properties, or configuration contents to the screen/logs.
- Do not share screenshots or session histories if they contain sensitive data.
- If authenticating with a service is required, use short-lived, least-privilege test credential issuance mechanisms.
- Revoke test credentials after completion if issuance policies require it.

If you discover a secret was entered or saved to a history file, treat it as an exposure incident: delete copies according to retention policies, revoke or rotate the credential, and check where the file may have been synced.

## 8. Closing Resources Before Exiting

Exiting JShell does not replace releasing every resource opened by snippets. Explicitly close objects with their own lifecycle:

- Close streams, readers, writers, and file handles.
- Close JDBC connections, statements, and result sets.
- Close HTTP clients, sockets, and service clients when required by the API.
- Shut down ExecutorServices, schedulers, and threads created by snippets.
- Cancel running tasks and close temporary resources.
- Stop child processes or test servers started by the session.
- Delete temporary files if they do not need to be kept.

For resources supporting AutoCloseable, prefer try-with-resources in executable code:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;

try (var reader = Files.newBufferedReader(Path.of("sample.txt"))) {
    System.out.println(reader.readLine());
}
~~~

When the try block exits, reader is closed automatically even if an exception occurs. For resources outliving a single snippet, keep a reference and call close or shutdown appropriately before exiting.

For example, if you created an executor:

~~~java
import java.util.concurrent.Executors;

var executor = Executors.newSingleThreadExecutor();
executor.submit(() -> System.out.println("Task completed"));
executor.shutdown();
~~~

shutdown prevents accepting new tasks and lets submitted tasks finish. If you need to wait for completion, use awaitTermination with an appropriate timeout; if it times out, handle remaining tasks per application policy. Do not leave background threads or tasks waiting indefinitely.

## 9. Exiting JShell Properly

Once work is complete and resources are closed, use the command:

~~~text
jshell> /exit
~~~

/exit ends the JShell session and returns control to the terminal or shell that launched it. This is the normal way to exit, allowing the user to terminate the REPL cleanly.

If you need to exit in a controlled scripted run, finish writing results and close resources before calling /exit. Do not use the exit command as a substitute for cleanup.

After exiting:

1. Confirm the operating system terminal prompt reappears.
2. Check that the command or script returned an appropriate exit code if the session was run from automation.
3. Confirm child processes, test servers, or background tasks created by snippets have stopped.
4. Check temporary files and test data, keeping or deleting them as required by the task.
5. Delete temporary credentials and revoke access permissions if granted.
6. Do not leave unused terminal windows, JShell sessions, or test processes running.

If the terminal remains held after /exit, identify which thread or process is still active. Close resources, stop executors, and terminate child processes appropriately. Do not forcibly kill a process before checking whether it is writing data or performing work that needs to finish.

## 10. End-to-End Practical Workflow

A safe, repeatable workflow:

1. Define the testing goal, required JDK, and truly needed privileges.
2. Obtain scripts and dependencies from approved sources.
3. Check repository, version, checksum, or signature according to organizational policy.
4. Read the script, identifying file, network, credential, process operations, and side effects.
5. Prepare a least-privilege test account, directory, data, and endpoints.
6. Launch JShell from the right JDK; add only verified class path/module path entries.
7. Load the script and run necessary steps; observe output and logs.
8. Close streams, connections, executors, and child processes created by the session.
9. Use /exit to exit JShell.
10. Check for leftover processes, temporary files, test data, and credentials; clean up per policy.

If you need to save a script for reuse, save only reviewed code containing no secrets. Saving a `.jsh` file does not make its contents trustworthy; subsequent uses still require verifying sources and dependencies.

## 11. Common Mistakes

| Situation | Risk or Cause | How to Handle |
|---|---|---|
| Script from unknown source | May contain commands or code executing beyond the goal | Stop before /open; verify source and review the entire file |
| Checksum mismatch | Downloaded file was altered, wrong version, or reference value is wrong | Do not execute; re-download from a trusted source and verify reference value |
| Unknown-origin JAR on class path | Library code can run with session privileges | Remove from class path, verify source and dependencies before use |
| Script can read secrets | JShell is running with the current account's privileges | Stop testing, assess accessed data, and rotate secrets if exposed |
| /exit but process still remains | Thread, executor, or child process did not stop | Identify active tasks, close resources, and stop the right process |
| Temporary files or connections still exist | Cleanup incomplete or resources outside JShell lifecycle | Close explicitly and check external state |
| Wanting to isolate code with Security Manager | Mechanism is no longer a supported sandbox option on modern JDKs | Use isolation boundaries at OS, VM, or restricted container level |

## 12. Acceptance Checklist

- [ ] Identified the source of every loaded code snippet, script, and library.
- [ ] Inspected script contents before using /open.
- [ ] Verified checksum or signature when the source provides verification info.
- [ ] Dependencies are version-pinned and obtained from approved repositories.
- [ ] No credentials or sensitive data in snippets, scripts, or history.
- [ ] JShell runs under an unprivileged account in an appropriate environment.
- [ ] Untrusted code is tested in a restricted isolated environment.
- [ ] Streams, connections, executors, and child processes have been closed or stopped.
- [ ] Used /exit and confirmed the terminal regained control.
- [ ] Temporary files, test data, and credentials handled per policy.
- [ ] No unnecessary test sessions or processes left running.

**Completion criteria:** code sources and dependencies verified according to risk level; JShell session runs only with required privileges; all resources and tasks created by the session handled; JShell exited via /exit and test environment cleaned up.