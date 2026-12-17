# Setting Up the Lab Environment and Recording the JDK Version

## Objectives

Labs on runtime resource management are comparable and reproducible only when you know the exact JVM running the program. The same application can yield different results for garbage collection, JIT compilation, memory usage, thread counts, or observability if you change the JDK version, vendor, or configuration.

After completing this lesson, learners will be able to:

- Select a JDK matching the baseline required by the project or training environment.
- Install and configure **JAVA_HOME** and **PATH** on Windows, Linux, or macOS.
- Independently verify the Java runtime, Java compiler, and JDK used by build tools.
- Record the JDK version, vendor, build, architecture, and paths so others can reproduce the environment.
- Verify the actual JDK running inside an application or container during runtime resource investigations.

## 1. Identify the JDK to Install

The JDK (Java Development Kit) is the Java development toolkit. Commonly used components include:

- **java**: launches the JVM and Java applications.
- **javac**: compiles Java source code.
- **jshell**: interactively runs Java expressions and code snippets.
- Diagnostic tools such as **jcmd**, **jstack**, **jmap**, **jstat**, or **jfr**, depending on the distribution and packaging.

The JVM (Java Virtual Machine) is the virtual machine executing bytecode. Which JVM version an application uses depends on the actual Java runtime binary invoked at startup. Some deployment environments ship only a minimal runtime image or JRE, and therefore do not necessarily include **javac** or JDK diagnostic tools.

Before installing, check the project requirements or lab environment guide. Identify at minimum:

1. **Major version**: the primary release supported by the source code, frameworks, and build tools.
2. **Vendor and distribution**: for example, an OpenJDK build published by an organization or vendor approved by the project.
3. **Update/build number**: record the full version and build string, not just "Java 21" or a bare major version.
4. **Operating system and architecture**: such as Windows x64, Linux x64, or macOS ARM64.
5. **Intended use**: development machines and labs require a full JDK; application runtime environments may use a runtime image if deployment standards specify it.

Do not pick the latest release simply because it is available. Follow the project baseline, pin the version in build or image configuration when mandated, and align update levels across team members. If no baseline exists yet, confirm with the project lead before comparing resource measurements across machines.

## 2. Installing the JDK

Download the installer from an official release source of an organization-approved vendor. Choose the matching OS, architecture, and package format. On personal workstations, an OS installer is usually simpler; in automated pipelines or containers, use explicitly pinned packages and versions.

After installation, locate the JDK root directory. This directory normally contains subdirectories such as **bin**, **conf**, **include**, and **lib**. `JAVA_HOME` must point to that root directory, never directly to **bin**.

Example structure:

~~~text
<jdk-home>/
  bin/
    java
    javac
    jcmd
  conf/
  include/
  lib/
~~~

Actual filenames and sets of files vary across distributions. Never assume every diagnostic tool is present in a stripped-down runtime image.

### Installing on Windows

After running the installer, open a new PowerShell window. The path below is an example; replace it with the actual JDK directory on your machine:

~~~powershell
$env:JAVA_HOME = 'C:\Program Files\Eclipse Adoptium\jdk-21'
$env:Path = "$env:JAVA_HOME\bin;$env:Path"

java -version
javac -version
~~~

These two assignments apply only to the current PowerShell session. For persistent configuration, open Windows **Environment Variables**, create or update the user variable **JAVA_HOME** to point to the JDK root directory, and prepend or add **%JAVA_HOME%\bin** to **Path**. Open a new terminal to verify the configuration took effect.

If multiple JDKs are installed, entry order in **Path** determines which **java** and **javac** binaries resolve first. Inspect the resolved paths:

~~~powershell
$env:JAVA_HOME
Get-Command java -All
Get-Command javac -All
where.exe java
where.exe javac
~~~

Never overwrite the entire `Path` variable with a single value when you only need to add a JDK. Keep existing entries intact and adjust only Java-related entries.

### Installing on Linux

Install the appropriate JDK package via your distribution's package manager or extract an official archive into the machine's software management directory. Then set environment variables in the current shell session:

~~~bash
export JAVA_HOME="/path/to/jdk"
export PATH="$JAVA_HOME/bin:$PATH"

java -version
javac -version
command -v java
command -v javac
~~~

Replace **/path/to/jdk** with the actual path. To persist settings across login sessions, append the export lines to your account's shell profile—such as **~/.bashrc** or **~/.zshrc**—then open a new terminal or source that file.

On Linux, you can inspect the real resolved paths of the executables:

~~~bash
readlink -f "$(command -v java)"
readlink -f "$(command -v javac)"
~~~

If your OS uses a default-Java selector such as **update-alternatives**, check both that selection and **JAVA_HOME**. Conflicting mechanisms can cause a terminal to invoke a different JDK than intended.

### Installing on macOS

Install the JDK package matching your machine's architecture. List JDKs recognized by macOS with:

~~~bash
/usr/libexec/java_home -V
~~~

To select a specific major version in the current shell session, replace **21** with the version required by your project:

~~~bash
export JAVA_HOME=$(/usr/libexec/java_home -v 21)
export PATH="$JAVA_HOME/bin:$PATH"

java -version
javac -version
~~~

If a machine runs both native Apple Silicon and x86_64 binaries via a compatibility layer, explicitly record both the JDK architecture and the actual process architecture. Never infer JVM architecture solely from the machine name.

## 3. Verifying the Runtime and Compiler

After configuration, verify at least three checks:

~~~bash
java -version
javac -version
jshell --version
~~~

**java -version** identifies the runtime resolved on `PATH`; **javac -version** identifies the compiler resolved on `PATH`. If **javac** is missing, only a runtime may be installed or `PATH` does not point to a JDK. **jshell** is an additional check and may be absent from minimal runtime packages.

To record detailed properties, run:

~~~bash
java -XshowSettings:properties -version
~~~

In the output, note the following properties:

| Property | Meaning |
| --- | --- |
| **java.version** | Java version reported by the runtime |
| **java.runtime.version** | Full runtime version, usually including build metadata |
| **java.vendor** | Runtime vendor |
| **java.home** | Java home directory currently used by the runtime |
| **java.vm.name** | Name of the Java Virtual Machine |
| **java.vm.version** | VM version |
| **os.name** | Operating system detected by the JVM |
| **os.arch** | Architecture detected by the JVM |

In PowerShell, filter the relevant lines:

~~~powershell
java -XshowSettings:properties -version 2>&1 |
  Select-String 'java.version =|java.runtime.version =|java.vendor =|java.home =|java.vm.name =|java.vm.version =|os.name =|os.arch ='
~~~

On Linux or macOS, use:

~~~bash
java -XshowSettings:properties -version 2>&1 |
  grep -E 'java.version =|java.runtime.version =|java.vendor =|java.home =|java.vm.name =|java.vm.version =|os.name =|os.arch ='
~~~

These commands describe only the runtime found when invoking **java**. You must still verify whether **javac** and build tools use the same JDK. On Windows, run **Get-Command javac -All** or **where.exe javac**; on Linux/macOS, run **command -v javac** and, if needed, **readlink -f "$(command -v javac)"**.

### Running a Small Verification Program

A quick compile-and-run check verifies both compiler and runtime work properly. Create **RuntimeCheck.java** with the following content:

~~~java
public class RuntimeCheck {
    public static void main(String[] args) {
        String[] keys = {
            "java.version",
            "java.runtime.version",
            "java.vendor",
            "java.home",
            "java.vm.name",
            "os.name",
            "os.arch"
        };

        for (String key : keys) {
            System.out.println(key + "=" + System.getProperty(key));
        }
    }
}
~~~

Compile and run in the same directory:

~~~bash
javac RuntimeCheck.java
java RuntimeCheck
~~~

If compilation succeeds and the program prints the properties, the invoked JDK can compile and run test programs. Cross-check the printed values against **java -XshowSettings:properties -version**. Afterward, delete **RuntimeCheck.java** and **RuntimeCheck.class** if you do not need to keep them.

## 4. Checking the JDK Used by Build Tools and IDEs

A single machine may have multiple JDKs installed. Your terminal, IDE, Maven, Gradle, and running application processes do not necessarily use the same JDK.

If the project uses Maven, run:

~~~bash
mvn -version
~~~

The output displays the Java version and Java home used by Maven. If the project uses the Gradle Wrapper, run the command matching your OS:

~~~bash
./gradlew --version
~~~

On Windows:

~~~powershell
.\gradlew.bat --version
~~~

Check the JVM section in the output to identify the JVM running Gradle. The Gradle Wrapper pins the Gradle version; it does not automatically ensure every machine uses the same JDK unless the project configures a toolchain or matching runtime.

In your IDE, inspect both the **Project SDK/JDK** and the JDK configured to execute the build tool. An IDE can compile with the project-configured JDK while invoking Gradle or Maven with a different JDK. When IDE results diverge from the terminal, record both paths and align project settings to the agreed baseline.

For an already-running application, terminal output alone does not prove the process's JVM uses the same JDK. If process diagnostic permissions and attach are enabled, use **jcmd** from the corresponding JDK:

~~~bash
jcmd -l
jcmd <pid> VM.version
~~~

Replace **<pid>** with the application's process ID. The **VM.version** command prints the VM version of that process. Attaching may be restricted by user permissions, JVM flags, container boundaries, or security policies; if blocked, document the restriction and retrieve details from startup logs or deployment configuration.

## 5. Verifying Inside Containers

The JDK on the host machine and Java inside a container are two separate environments. Running **java -version** on the host tells you nothing about the Java version inside a container.

Verify directly inside the image or container used for the lab. For example, given a selected image:

~~~bash
docker run --rm <image-name> java -version
~~~

For a running container with Docker Compose:

~~~bash
docker compose exec <service-name> java -version
~~~

Replace bracketed placeholders with the actual image or service name. If you need a compiler or diagnostic tools inside the container, also verify **javac -version** and **jcmd -l**. A runtime-only image can execute applications yet lack these tools.

When documenting a container environment, record the image version or digest, image architecture, and the Java output from inside the container. Tags can be overwritten over time; use digests or your project's image-pinning mechanism when exact reproducibility is needed.

## 6. Recording the JDK Version

Never document an environment with just a single line like "installed Java 21." Major version alone fails to capture vendor, update level, build, architecture, or actual binary paths.

After verification, create a record for each lab environment. You can use the following template in a lab log or engineering report:

~~~text
JDK ENVIRONMENT RECORD
Check timestamp:
Host machine or container:
OS and version:
OS architecture:
JDK vendor/distribution:
java.version:
java.runtime.version:
java.vm.name:
java.vm.version:
java.vendor:
java.home:
java executable path:
javac version:
javac executable path:
Build tool and version:
JDK used by IDE:
Image name/tag/digest (if containerized):
Verification commands used:
Notes on discrepancies or limitations:
~~~

Attach raw outputs of **java -version**, **javac -version**, and the relevant JVM properties. If build tools or the running application use a different JDK than the terminal, record each environment separately instead of merging them into one record.

For labs measuring heap, garbage collection, threads, or performance, save this record alongside your measurement results. When comparing two runs, you must know whether the JDK or environment changed; if it did, treat that difference as a factor that can influence results. Beyond the JDK version, experiment reports should record relevant JVM flags, container CPU/memory limits, and the test workload.

## 7. Common Troubleshooting

| Symptom | Possible cause | How to inspect and fix |
| --- | --- | --- |
| **java** is not recognized | JDK not installed or **bin** missing from **PATH** | Check installation directory, **JAVA_HOME**, and open a new terminal after updating environment variables |
| **java** works but **javac** is missing | Only a runtime is installed or **PATH** points to another runtime | Install a full JDK and check the **javac** executable path |
| **java -version** and **javac -version** report different major versions | **java** and **javac** resolve from different directories | Inspect all results of **where.exe**/**Get-Command** or **command -v**; reorder **PATH** and **JAVA_HOME** |
| Terminal is right but IDE or build tool is wrong | IDE/build tool uses its own JDK | Check Project SDK, Gradle JVM, or Maven Java home; compare **--version** outputs |
| Host is right but container is wrong | Image ships a different JDK/runtime | Run verification commands inside the container and check image tag/digest |
| **jcmd** or **jstack** not found | Minimal runtime image, wrong JDK installed, or tools excluded from distribution | Check **JAVA_HOME/bin**; use a full JDK in diagnostic environments per project policy |
| Unexpected architecture reported | Wrong package installed or running via compatibility layer | Compare **os.arch**, OS architecture, and installed package |

Never fix issues by deleting bulk entries from **PATH** or changing a shared machine's default JDK before understanding the impact. First identify the exact binary being invoked, then adjust user-level environment variables or project-specific configuration.

## 8. Pre-Lab Checklist

- [ ] Confirmed required JDK major version and distribution per project baseline.
- [ ] **JAVA_HOME** points to the JDK root directory.
- [ ] **java -version** returns the expected runtime version.
- [ ] **javac -version** returns the compiler from the expected JDK.
- [ ] Verified actual resolved paths for **java** and **javac**.
- [ ] Build tools and IDE use the project-configured JDK.
- [ ] If running in containers, verified Java directly inside the container.
- [ ] Recorded vendor, full version, build, architecture, Java home, and verification commands.
- [ ] Documented any discrepancies that could affect runtime resource measurements.

Once every item above is confirmed, the lab environment has the baseline needed to start observing CPU, heap, threads, garbage collection, and other runtime resources. The JDK record helps explain and reproduce results when moving labs across machines, IDEs, or containers.
