# Configuring the Working Directory

## 1. Context and Objectives

When Java launches an external program, the subprocess needs a working directory to read relative files, write results, locate configurations, or create logs. This directory may differ from the working directory of the JVM running the application.

Java provides ProcessBuilder to configure a subprocess before calling start(). The directory(File) method specifies the working directory of the subprocess. If no directory is set or null is passed, the subprocess uses the current working directory of the parent Java process at launch time.

This API has existed since Java 5 and is still used in modern Java applications when invoking system tools, compilers, Git, document converters, or business programs. Setting the working directory properly gives relative paths a stable meaning, without automatically changing the parent JVM's directory.

After this lesson, you will be able to:

- Set and read the working directory using ProcessBuilder.directory().
- Distinguish the subprocess's working directory from the parent JVM's user.dir.
- Understand how relative paths are interpreted in the subprocess.
- Normalize and validate a File before launching.
- Distinguish working directory from executable path, classpath, and environment.
- Pass command arguments safely without depending on a shell.
- Collect output and handle launch failures without causing deadlocks.

## 2. How Does directory(File) Work?

ProcessBuilder provides two methods:

~~~java
ProcessBuilder directory(File directory);
File directory();
~~~

- directory(File) sets the working directory for the subprocess and returns the ProcessBuilder itself so configuration calls can be chained.
- directory() returns the configured directory; if the result is null, ProcessBuilder will use the current working directory of the parent Java process when start() is called.

Example:

~~~java
import java.io.File;
import java.util.Arrays;

File projectDirectory = new File("D:/workspace/report-job");

ProcessBuilder builder = new ProcessBuilder(
        Arrays.asList("report-tool", "--input", "input.csv"));
builder.directory(projectDirectory);

File configuredDirectory = builder.directory();
System.out.println(configuredDirectory);
~~~

When the program report-tool opens the relative file input.csv, the operating system provides projectDirectory as the subprocess's working directory. The subprocess can locate the file in that directory without needing an absolute path for every file.

In real-world examples, the executable report-tool must be findable by the operating system. Setting directory does not guarantee the executable will be found; executable resolution is discussed separately in a later section.

### 2.1. Set the Directory Before start()

Changing directory after a process has been created cannot change the working directory of that process. ProcessBuilder configuration must be completed before calling start():

~~~java
ProcessBuilder builder = new ProcessBuilder("tool", "--version");
builder.directory(new File("/opt/app/work"));

Process process = builder.start();
~~~

Each start() call creates a new subprocess based on the builder's current configuration. If you want to run the next process in a different directory, update the builder before the next start() call or create a new ProcessBuilder.

## 3. null and the Default Directory

If directory has not been set or is set to null:

~~~java
ProcessBuilder builder = new ProcessBuilder("tool");
builder.directory(null);

System.out.println(builder.directory()); // null
Process process = builder.start();
~~~

The subprocess uses the current working directory of the parent Java process at launch time. null does not mean the operating system's root directory, the directory containing the JAR file, or the directory containing the executable.

To avoid depending on the deployment environment, set the directory explicitly when the subprocess needs to read/write relative files. Only use null when inheriting the parent application's working directory is intentional.

## 4. Subprocess Working Directory Differs from Parent JVM's user.dir

System.getProperty("user.dir") typically reflects the working directory of the current JVM. ProcessBuilder.directory() only configures the subprocess's directory:

~~~java
String parentDirectory = System.getProperty("user.dir");

ProcessBuilder builder = new ProcessBuilder("tool");
builder.directory(new File("/srv/app/jobs"));

System.out.println(parentDirectory);
System.out.println(builder.directory());
~~~

After calling start(), the parent JVM's working directory remains the same. Relative File operations in parent Java code continue to be interpreted according to the parent JVM's environment; only the subprocess receives the configured working directory.

No ProcessBuilder.directory() operation is equivalent to changing the current directory of the entire JVM. Java also does not provide a standard API to change the parent process's working directory in a portable way.

### 4.1. Do Not Infer Parent Java Relative Paths from directory()

Example:

~~~java
File childInput = new File("input.csv");
ProcessBuilder builder = new ProcessBuilder("tool", "input.csv");
builder.directory(new File("/srv/app/jobs"));
~~~

The two objects have different meanings:

- File childInput is created in the parent JVM; its relative path is interpreted according to the parent JVM's working directory.
- The string input.csv in the command is an argument sent to the subprocess; the subprocess will interpret it relative to the working directory /srv/app/jobs if it opens that relative file.

If the parent JVM needs to read that exact same file, construct the File using an absolute path based on the corresponding directory, rather than assuming directory() changed how the parent Java resolves File objects.

## 5. Absolute Paths, Canonical Paths, and Directory Checks

A File can be created from a relative or absolute path. With ProcessBuilder, you should normalize the working directory into an absolute path for clear configuration and easier logging:

~~~java
File requestedDirectory = new File("work/jobs");
File absoluteDirectory = requestedDirectory.getAbsoluteFile();

ProcessBuilder builder = new ProcessBuilder("tool");
builder.directory(absoluteDirectory);
~~~

getAbsoluteFile() produces an absolute representation based on the parent JVM's working directory. It does not necessarily resolve symlinks or normalize all filesystem differences.

If a more normalized path is needed, you can use getCanonicalFile():

~~~java
File canonicalDirectory = requestedDirectory.getCanonicalFile();
~~~

getCanonicalFile() can throw IOException. A canonical path helps eliminate `.` and `..` components, resolves symlinks according to filesystem capabilities, and supports path validation. It does not replace access permission checks.

### 5.1. Validating Before start()

directory(File) does not replace business validation. Before running the process, verify that the directory exists, is a directory, and is accessible:

~~~java
public static File validateWorkingDirectory(File requested)
        throws java.io.IOException {
    if (requested == null) {
        throw new IllegalArgumentException("Working directory is required");
    }

    File canonical = requested.getCanonicalFile();
    if (!canonical.exists()) {
        throw new IllegalArgumentException("Working directory does not exist");
    }
    if (!canonical.isDirectory()) {
        throw new IllegalArgumentException("Path is not a directory");
    }
    if (!canonical.canRead()) {
        throw new IllegalArgumentException("Working directory is not readable");
    }

    return canonical;
}
~~~

Readability does not guarantee every operation of the subprocess will succeed. The program may require write permission, execute permission, access to child files, or permissions governed by operating system policies. Determine required permissions based on the specific job.

If the subprocess needs to create files in the directory, you can check canWrite() as a preliminary step; actual permissions can still change between the check and when the process writes files. Always handle I/O errors from the subprocess.

### 5.2. Creating the Directory If It Does Not Exist

In Java 5, you can use File.mkdirs():

~~~java
File outputDirectory = new File("/srv/app/output/job-42");
if (!outputDirectory.isDirectory()) {
    if (!outputDirectory.mkdirs() && !outputDirectory.isDirectory()) {
        throw new java.io.IOException(
                "Cannot create output directory: " + outputDirectory);
    }
}
~~~

mkdirs() also creates missing parent directories. If multiple threads or processes create the directory concurrently, false may be returned because another party just created it; therefore check isDirectory() again.

Do not use java.nio.file.Files.createDirectories() in examples requiring Java 5 compatibility; that API was added in Java 7. In modern Java code not constrained to Java 5, Files.createDirectories is a convenient NIO option.

## 6. Relative Paths in the Subprocess

The working directory is the starting point for the subprocess to interpret relative paths according to its own rules and the operating system.

Command example:

~~~java
ProcessBuilder builder = new ProcessBuilder(
        "converter",
        "--input", "data/source.csv",
        "--output", "result/converted.json");
builder.directory(new File("/srv/app/job-42"));
~~~

If converter uses relative paths against the current directory, it will look for input at:

~~~text
/srv/app/job-42/data/source.csv
~~~

and write output at:

~~~text
/srv/app/job-42/result/converted.json
~~~

The result directory must exist if converter does not create directories itself. Creating the output directory should be done beforehand in Java or according to the child tool's contract.

### 6.1. Using Absolute Paths When Stability Is Needed

If the child tool accepts absolute paths, you can pass those paths instead of relying on the working directory:

~~~java
File input = new File("/srv/app/data/source.csv").getCanonicalFile();
File output = new File("/srv/app/result/converted.json").getCanonicalFile();

ProcessBuilder builder = new ProcessBuilder(
        "converter",
        "--input", input.getPath(),
        "--output", output.getPath());
builder.directory(new File("/srv/app"));
~~~

Absolute paths keep the meaning of input/output clear even if the working directory changes. However, the paths must exist or be creatable, and must fit the operating system where the application runs.

## 7. Working Directory Is Not Executable Path

Three concepts must be separated:

| Concept | Meaning |
| --- | --- |
| Working directory | Current directory of the subprocess; affects how it resolves relative paths. |
| Executable path | The program that ProcessBuilder needs to launch, such as git or a path to a tool. |
| Classpath | Where a JVM finds classes and resources; only meaningful when the command launches a JVM or a tool with its own classpath mechanism. |

Setting directory("/srv/app") does not mean the executable will automatically be looked up in /srv/app/bin. If you want to invoke an executable in a specific directory, pass an explicit executable path per platform or configure PATH appropriately.

Looking up an executable by name like git depends on the operating system's search rules and the process environment. If you need to pinpoint the exact binary, use a configured and validated absolute path. Do not rely on the assumption that a relative executable path is always resolved relative to directory() on all operating systems.

## 8. Working Directory Is Not Environment

ProcessBuilder.directory() and ProcessBuilder.environment() configure two different things:

- directory sets the subprocess's current working directory.
- environment returns the map of environment variables passed to the subprocess.

Example:

~~~java
ProcessBuilder builder = new ProcessBuilder("tool", "--version");
builder.directory(new File("/srv/app"));
builder.environment().put("APP_MODE", "batch");
~~~

The variable APP_MODE does not automatically create a working directory; directory also does not automatically set environment variables. Some programs may read environment variables to select configurations, but that is the program's own contract.

Do not assume the PWD variable always reflects the set directory. PWD is a normal environment variable and may not be updated by ProcessBuilder; if the program needs its working directory, rely on the operating system's current directory or pass a separate configuration path.

## 9. Passing Commands and Arguments Safely

ProcessBuilder accepts the command as a list of strings. Each element is a command/argument component:

~~~java
List<String> command = new ArrayList<String>();
command.add("converter");
command.add("--input");
command.add("monthly report.csv");

ProcessBuilder builder = new ProcessBuilder(command);
builder.directory(new File("/srv/app"));
~~~

A filename with spaces remains a single argument. Do not manually wrap each argument in double quotes when passing via List; argument separation is handled by ProcessBuilder and the operating system according to the platform's launch mechanism.

ProcessBuilder does not automatically run commands through a shell. Therefore:

- There is no automatic wildcard expansion such as *.csv.
- There is no automatic variable substitution such as $HOME or %TEMP%.
- There are no shell syntax pipes, redirects, or `&&` operators.
- Characters like semicolons or quotes in arguments are passed as data via the argument mechanism, without automatically becoming shell syntax.

If pipes or shell expansion are needed, you must invoke a shell explicitly and pass scripts/arguments according to that shell's rules. Concatenating untrusted input into a shell command string can cause command injection. Prefer passing the executable and each argument separately in ProcessBuilder.

## 10. Example: Running a Tool in a Project Directory

The following example runs Git status in a repository directory, merges stderr into stdout to read a single stream, and closes stdin because the command needs no input data:

~~~java
import java.io.BufferedReader;
import java.io.File;
import java.io.IOException;
import java.io.InputStreamReader;
import java.util.ArrayList;
import java.util.List;

public static int runGitStatus(File repository)
        throws IOException, InterruptedException {
    File workingDirectory = repository.getCanonicalFile();
    if (!workingDirectory.isDirectory()) {
        throw new IllegalArgumentException("Repository directory is invalid");
    }

    List<String> command = new ArrayList<String>();
    command.add("git");
    command.add("status");
    command.add("--short");

    ProcessBuilder builder = new ProcessBuilder(command);
    builder.directory(workingDirectory);
    builder.redirectErrorStream(true);

    Process process = builder.start();
    process.getOutputStream().close();

    BufferedReader reader = new BufferedReader(
            new InputStreamReader(process.getInputStream()));
    try {
        String line;
        while ((line = reader.readLine()) != null) {
            System.out.println(line);
        }
    } finally {
        reader.close();
    }

    return process.waitFor();
}
~~~

Key points:

1. Repository is normalized into a canonical path.
2. Command and arguments are passed separately, not concatenated into a shell command.
3. directory sets the working directory for Git; Git reads the repository based on the current directory.
4. redirectErrorStream(true) merges errors and output so only one stream needs to be read.
5. Output is read before waitFor() to avoid full pipes blocking the subprocess.
6. The return value is the exit code; 0 commonly indicates success by convention of many tools, but check the specific executable's contract.

The example requires Git to be installed and discoverable via the runtime environment. If you want to pin the binary, configure an absolute executable path per operating system.

## 11. Output Streams and Deadlock Risk

Process has three streams:

- getOutputStream(): data the parent JVM sends to the subprocess's standard input.
- getInputStream(): the subprocess's standard output.
- getErrorStream(): the subprocess's standard error.

If the subprocess writes a lot of data into a pipe that the parent JVM does not read, the pipe buffer can fill up. Then the subprocess blocks on write; meanwhile the parent JVM may be waiting in waitFor(), leading to deadlock.

Options:

- Merge stderr into stdout using redirectErrorStream(true), then read a single stream.
- If stdout and stderr must be kept separate, read both streams concurrently using two threads or an appropriate I/O mechanism.
- If the program needs stdin, write data and then close the stream when finished sending.
- If stdin is not needed, close getOutputStream() so the subprocess receives EOF.

Do not call waitFor() first and only then read output if the program may write large amounts of data. Safe ordering depends on how the program uses streams; with large output and separate stdout/stderr, both must be consumed while the process is running.

## 12. Handling Launch Failures and Interruption

start() can throw IOException if the executable is not found, the working directory is invalid, permissions are insufficient, or the operating system cannot create the process.

waitFor() can throw InterruptedException when the waiting thread is interrupted. Preserve the interrupt signal if catching the exception to translate or handle it:

~~~java
Process process = builder.start();
try {
    int exitCode = process.waitFor();
    return exitCode;
} catch (InterruptedException e) {
    process.destroy();
    Thread.currentThread().interrupt();
    throw e;
}
~~~

If reading streams, close readers/streams in finally and have an appropriate process termination policy. destroy() requests terminating the process; exact behavior and forcible termination capabilities depend on the platform. Do not ignore an interrupt and keep waiting indefinitely.

## 13. Safety When Receiving the Working Directory from Input

If a user or API request can specify a directory, do not pass arbitrary values directly into ProcessBuilder.directory(). The working directory determines where the subprocess reads and writes files; an arbitrary directory can cause the tool to access data outside the expected scope.

Principles:

- Only allow directories located inside an authorized workspace region.
- Normalize paths before checking.
- Handle symlinks and operating system case-sensitivity differences.
- Verify the path is a directory and has appropriate access permissions.
- Do not treat pre-start() checks as absolute guarantees; permissions and files can change after the check.
- Do not concatenate untrusted paths into shell commands.

When verifying that a path lies under an allowed root, avoid simple string startsWith comparisons without checking directory boundaries. For example `/srv/app-safe` also starts with `/srv/app` yet is not inside `/srv/app`. Canonicalize root and candidate, check equality or a prefix with a separator at the boundary; on Windows you must also handle case-insensitive rules and drive/UNC paths. For high security requirements, restrict the permissions of the account running the process and sandbox at the operating system level.

## 14. Reusing ProcessBuilder and Thread Safety

ProcessBuilder holds mutable state: command, directory, environment, and redirect settings. The API documentation does not guarantee synchronization for concurrent access.

You should not share one ProcessBuilder across multiple threads if they may modify directory or command at the same time. One thread might accidentally start() with a directory another thread just set.

Manageable design:

- Create a new ProcessBuilder for each independent task.
- If reuse is needed, configure sequentially and do not modify during start().
- Do not share a Process object to represent multiple runs; each start() returns a separate Process.
- Log command, working directory, and exit code according to data protection policies.

## 15. Common Mistakes

| False assumption | Reality |
| --- | --- |
| directory() changes the parent JVM's working directory. | It only configures the subprocess's working directory. |
| directory(null) means the root directory. | null inherits the parent JVM's current working directory at start(). |
| Setting working directory automatically finds executables in that directory. | Executable lookup is a separate concern; use an absolute path when explicitness is needed. |
| Working directory and classpath are the same thing. | Working directory serves relative paths of the process; classpath serves class lookup of a child JVM. |
| Relative Files created in the parent JVM automatically use the builder's directory(). | Parent JVM Files still follow the parent JVM's working directory. |
| ProcessBuilder automatically runs through a shell. | It passes command and arguments directly; shell expansion does not occur automatically. |
| Untrusted input can be concatenated into a command string. | Easily creates command injection if a shell is invoked; pass each argument separately. |
| Just call waitFor() and then read output. | Pipes can fill up and block the subprocess; streams must be consumed while running. |
| redirectErrorStream(true) changes the working directory. | It only merges stderr into stdout. |
| canRead() guarantees all child operations will succeed. | Write permissions, execute permissions, ACLs, and file state can still cause failures. |
| A single ProcessBuilder is safe to share across threads. | The builder is mutable; there is no thread-safety guarantee. |

## 16. Self-Check Exercises

**Question 1.** Which process's directory does ProcessBuilder.directory(File) configure?

**Answer:** The subprocess created by start(); it does not change the parent JVM's working directory.

**Question 2.** If directory() returns null, which directory does the subprocess use?

**Answer:** The current working directory of the parent Java process at the time of start().

**Question 3.** Why should canonical/absolute paths be used for the working directory?

**Answer:** To reduce dependence on the parent JVM's working directory, normalize paths, and support validation/logging.

**Question 4.** Does directory() guarantee that the executable will be found in that directory?

**Answer:** No. Executable lookup and working directory are two separate concepts; use an explicit executable path when needed.

**Question 5.** Why should you not pass a command string concatenated from user input?

**Answer:** ProcessBuilder accepts an argument list; concatenating strings and invoking a shell can cause command injection or quoting errors.

**Question 6.** Why read output before or concurrently with waitFor()?

**Answer:** If the pipe fills up, the subprocess can block when writing while the parent JVM waits for the process to exit, causing deadlock.

**Question 7.** Can a mutable ProcessBuilder be shared across multiple threads?

**Answer:** No. Create a separate builder for each task or synchronize all configuration and start() operations.

## Key Takeaways

ProcessBuilder.directory(File) sets the working directory for the subprocess; null uses the parent JVM's current working directory at start(). It does not change the parent JVM's user.dir and does not determine the executable path, classpath, or environment. Use absolute/canonical paths when explicit configuration is needed, validate the directory according to business permissions, pass the command and each argument separately, and consume output streams to avoid deadlocks. Create separate ProcessBuilders for independent tasks to avoid racing configuration modifications.

### References

- [Java SE API — ProcessBuilder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ProcessBuilder.html): directory, environment, command, redirectErrorStream, and start.
- [Java SE API — Process](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Process.html): process streams, waitFor, exitValue, and destroy.
- [Java SE API — File](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/File.html): absolute path, canonical path, and directory checks.
