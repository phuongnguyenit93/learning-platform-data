# Reducing Network, Filesystem, and CI Account Privileges When Building with Apache Ant

## 1. Why Do Ant Builds Need Privilege Restrictions?

In a project using **Apache Ant**, `build.xml` describes work such as compiling, running tests, copying resources, downloading dependencies, or creating release packages. Ant can invoke external programs via `<exec>`, run Java via `<java>`, delete or write files with many tasks, and extend functionality through custom task libraries.

Therefore, **executing a build is executing code capable of affecting the build machine**. A change in source code, build scripts, dependencies, or plugins can perform unintended actions: reading CI secrets, overwriting other data in the workspace, calling internal services, downloading code from unknown sources, or sending data over the network.

For example, all of the following legitimate capabilities must be placed inside appropriate privilege boundaries:

```xml
<!-- Network access: download a resource -->
<get src="https://example.org/resource.txt"
     dest="download/resource.txt"/>

<!-- Touch the filesystem: delete a directory -->
<delete dir="build"/>

<!-- Run an operating system program -->
<exec executable="git" failonerror="true">
    <arg value="status"/>
</exec>
```

These examples only demonstrate the **capabilities of Ant tasks**; they do not imply that Ant itself allows or blocks a given address or path by default. Effective privileges depend on the OS account, runtime environment, container, filesystem mounts, network policies, and CI configuration.

**Principle of least privilege:** a build receives only the permissions needed to complete that build's work, for the duration needed.

| Scope | What Builds Typically Need | Broad Permissions to Avoid Granting |
|---|---|---|
| Network | Downloading approved dependencies at the required stage | Unrestricted access to the Internet, internal networks, or admin services |
| Filesystem | Reading sources, writing output and temporary directories | Reading the entire home directory, writing host directories, or accessing other jobs' workspaces |
| CI account | Checking out code, running the build, storing artifacts | Tokens with repo admin rights, secret updates, or production deploy rights during PR/test steps |
| Process | Running Ant/JDK and build-supporting tools | Root, privileged containers, host Docker socket, system administration privileges |

This lesson focuses on **designing privilege boundaries for Ant on developer machines, Jenkins, and GitHub Actions**, while keeping build commands simple and repeatable.

## 2. Defining Trust Boundaries Before Configuring

Not every build run carries the same level of trust:

- **Builds from untrusted pull requests:** contributors can modify source code, tests, `build.xml`, scripts, and many other config files. Treat all those files as executable input code.
- **Builds from protected main branches:** have stronger review and write-access controls, yet still require privilege limits because bugs, malicious dependencies, or compromised accounts can occur.
- **Release jobs:** may need tokens to push artifacts, create releases, or deploy; grant these privileges exclusively to the release step and do not share them with PR test jobs.
- **Image/dependency preparation jobs:** may need network access to fetch tools. Separate them from build steps running PR code whenever infrastructure policy permits.

A sensible model:

```mermaid
flowchart TD
    A["Pull request or commit"] --> B["Checkout on isolated runner/agent"]
    B --> C["Prepare controlled JDK, Ant, and dependencies"]
    C --> D["Run Ant with read-source, write-output perms"]
    D --> E{"Build/tests succeeded?"}
    E -->|No| F["Record logs and mark failure"]
    E -->|Yes| G["Collect only required artifacts"]
    G --> H{"Source and release conditions valid?"}
    H -->|No| I["End CI"]
    H -->|Yes| J["Separate release job with least privilege"]
```

**Security boundaries live in the execution environment.** Passing `-Doffline=true` or `-Dreadonly=true` in an Ant command creates only a **property** for the build script to honor voluntarily. Those properties are **not a sandbox**: a `<get>`, `<exec>`, or Java library that ignores the property can still use the network or write files if the OS permits it.

Nor should you rely on the Java Security Manager as a general sandbox for modern Ant builds: that mechanism has been removed from recent JDKs. Use OS/container/runner/agent boundaries, account permissions, and network policies to actually enforce access control.

## 3. Reducing Network Access

### 3.1. Segmenting Network Access by Stage

Identify precisely which steps **genuinely require** external connectivity:

| Stage | Typical Network Need | How to Reduce Privileges |
|---|---|---|
| Checkout | Accessing the Git server | Grant only during checkout or to the SCM tool |
| Toolchain setup | Downloading JDK, Ant, images, required packages | Use known sources, managed versions and checksums |
| Dependency resolution | Reading Maven, Ivy, or internal repositories | Allow only required registries/mirrors; verify packages |
| Compile/test/package | Often runs offline once inputs are present | Block network egress at container or runner network level |
| Publish | Calling registry, release API, or deployment target | Open only the exact destination and credentials for the release job |

If dependencies are not pre-cached, blocking all network access from the start can break the build. The usual solution is **preparing dependencies in a controlled step**, then running compile/test/package in a network-restricted environment.

When integration tests genuinely need to talk to a database or another service, permit communication only to an appropriate **isolated test environment**. Test permissions do not mean production network access.

### 3.2. Ant Properties Do Not Replace a Firewall

Some projects support an offline mode via a property:

```bash
ant -noinput -Dbuild.offline=true ci
```

The `build.offline` property is project-defined, **not a built-in Ant security attribute**. It works only if every task, plugin, or involved code is designed to respect it. A task can invoke `<get>`, Java networking APIs, or external commands while ignoring this property.

Even if Ant itself makes no internet calls, a test can open sockets or use an SDK to read cloud environment metadata/credentials. Therefore, when the goal is blocking access, block at the **network namespace, firewall, egress proxy, network policy, or managed isolation layer**.

### 3.3. Running Networkless Ant Steps with Docker

On a **Linux machine with Docker**, you can run the compile/test/package container with networking disabled:

```bash
docker run --rm \
  --network none \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  my-registry.example/ant-jdk17@sha256:<DIGEST> \
  ant -noinput -f /work/build.xml ci
```

This is an **illustrative network/privilege configuration**, not a complete command to build a repository: the image must have Ant, Java, `build.xml`, sources, and valid output directories. Section 5 provides a command with explicit mounts.

Options explained:

- `--network none`: does not attach the container to Docker networks, blocking internet access and other services over normal networking. Loopback still exists inside the container; this is not an absolute proof against all sandbox escapes.
- `--cap-drop ALL`: drops default Linux capabilities unnecessary for ordinary build work.
- `--security-opt no-new-privileges`: reduces the ability of processes to gain additional privileges through certain OS mechanisms.
- Image with `@sha256:<DIGEST>`: illustrates referencing a **real approved digest** instead of a mutable tag that could point to another image. When applying, replace `<DIGEST>` with a valid digest for an organization-managed image.

**Do not mount `/var/run/docker.sock`, and do not use `--privileged` or `--network host` for builds that do not need them.** A Docker socket granting daemon control usually brings host-resource manipulation capabilities, breaking container isolation expectations.

Note: `--network none` also blocks downloading dependencies inside the Ant step. If the build must resolve dependencies, pre-populate them or use a corresponding trusted mirror/cache. Never feed a cache writable by untrusted code into a location where other jobs read without verification.

### 3.4. When Network Access Cannot Be Disabled Completely

Many organizations use internal registries and require minimal egress. In that case:

1. Allow only the domains/IPs/ports the build truly needs; manage DNS, proxies, or firewalls centrally.
2. Use internal registries/mirrors with verified artifacts and pinned versions.
3. Never grant test jobs access to admin networks, metadata endpoints, or production services.
4. Separate job environments holding secrets from environments running PR sources.
5. Record dependencies and verify checksums/signatures per project policy.

Allowlists must be enforced by infrastructure capable of dropping traffic. Setting `HTTP_PROXY` or `HTTPS_PROXY` environment variables alone **does not force** every program through the proxy: applications can connect directly if the network route remains open.

## 4. Reducing Filesystem Access

### 4.1. Identify Where Ant Actually Needs to Read and Write

A typical Java build can be partitioned into:

```text
/workspace/
├── build.xml          # Read
├── src/               # Read
├── config/            # Read, if needed
└── out/               # Write: classes, test-reports, dist
    ├── classes/
    ├── test-classes/
    ├── reports/
    └── dist/
```

Do not grant write access to the entire host just so Ant can create a JAR file. With containers or OS sandboxes:

- Mount `src/` and `build.xml` **read-only**.
- Mount only `out/` **read-write** when artifacts must be retained after the build.
- Provide a dedicated `/tmp` for temporary files rather than pointing to the host's shared temp directory.
- Avoid mounting home directories, SSH keys, cloud credential files, secret directories, or other jobs' workspaces.
- If a dependency cache needs reading, prefer mounting a cache created/verified in a trusted phase as read-only. Never treat a cache as trusted merely because it lives in a CI configuration directory.

An Ant task has no built-in path sandbox. For example, `<delete dir="../">` or `<copy todir="../../somewhere">` can reach outside the workspace **if the executing account has access to those paths**. That is why OS-level permissions/mounts must be restricted instead of relying only on script property values.

### 4.2. Structuring `build.xml` So Outputs Stay in One Directory

The example below uses Java 17 and assumes the repository has `src/main/java` and an application class. All generated files go under `out/`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="ant-limited-access" default="ci" basedir=".">

    <property name="src.dir" location="src/main/java"/>
    <property name="out.dir" location="out"/>
    <property name="classes.dir" location="${out.dir}/classes"/>
    <property name="dist.dir" location="${out.dir}/dist"/>

    <target name="clean">
        <delete dir="${out.dir}/classes"/>
        <delete dir="${out.dir}/dist"/>
    </target>

    <target name="compile">
        <mkdir dir="${classes.dir}"/>
        <javac srcdir="${src.dir}"
               destdir="${classes.dir}"
               release="17"
               encoding="UTF-8"
               includeantruntime="false"/>
    </target>

    <target name="package" depends="compile">
        <mkdir dir="${dist.dir}"/>
        <jar destfile="${dist.dir}/app.jar"
             basedir="${classes.dir}"/>
    </target>

    <target name="ci" depends="clean,package"/>

</project>
```

A minimal Java class to run the example, saved at `src/main/java/example/Hello.java`:

```java
package example;

public final class Hello {
    private Hello() {
    }

    public static void main(String[] args) {
        System.out.println("Hello from restricted Ant build");
    }
}
```

Command run from root:

```bash
ant -noinput -f build.xml ci
```

On success, output is stored at `out/dist/app.jar`. `clean` deletes only defined output paths, never any parent directory.

**Centralizing outputs simplifies permission setup, but by itself does not lock out malicious code.** A pull request's `build.xml` can still be edited to call other tasks; read-only mounts, process identity, and host boundaries are what restrict actual build privileges.

In projects with Java tests, add a `test` target as a dependency of `package` and write JUnit XML under `out/reports/`. Never let `ci` report success if required tests have not executed.

### 4.3. File Permissions Are Not an Ant Property

On Linux/Unix, the account running Ant is governed by UID/GID, permission bits, ACLs, mounts, and OS security policies. On Windows, permissions depend on the process access token, NTFS ACLs, and related mechanisms. Ant obeys the privileges granted to the process.

There is no need to run Ant as root or an administrator account just to invoke `javac` or `jar`. Avoid fixing permission errors by granting overly broad permissions such as `chmod -R 777` on the workspace: that lets many other processes modify sources or outputs.

When using a host output directory, prepare ownership matching the **UID/GID of the process inside the container**. Do not insert an uncontrolled `sudo chown -R` step into every build to compensate for inconsistent mounts.

## 5. Example: Running Ant with Read-Only Source, Writable Output, and Blocked Network

The pattern below targets a **Linux host with Docker Engine** and a trusted internal image containing **JDK 17, Apache Ant**, and working directory `/work`. Do not apply `$(id -u)` syntax verbatim in Windows PowerShell.

### 5.1. Preparing the Ant Image in a Trusted Environment

An illustrative Dockerfile for a **separate image-building phase**, e.g. `ci/Dockerfile.ant`:

```dockerfile
FROM eclipse-temurin:17-jdk-jammy

RUN apt-get update \
    && apt-get install -y --no-install-recommends ant ca-certificates \
    && rm -rf /var/lib/apt/lists/*

RUN mkdir -p /work/src /work/out \
    && touch /work/build.xml

WORKDIR /work
```

Build the image in a source-controlled step and verify the image before using it for PR builds. Internally, push the image to a registry and reference it by digest. Installing `ant` via a package manager uses the repository at image build time; when strict reproducibility is needed, pin the base image digest, package source, and package version per organizational policy.

**Do not treat a Dockerfile modified directly inside a PR as trusted input to build an image with Docker host privileges.** For untrusted PR code, use a pre-built, independently managed tool image or an isolated image-building system with equivalent controls.

### 5.2. Running the Restricted Container

Assuming `build.xml` uses the paths from section 4, the repository contains `src/`, and the tool image is named `ant-jdk17:trusted`. On a Linux shell:

```bash
mkdir -p out

docker run --rm \
  --network none \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --user "$(id -u):$(id -g)" \
  --env HOME=/tmp \
  --tmpfs /tmp:rw,nosuid,nodev,size=128m \
  --mount "type=bind,src=$(pwd)/build.xml,dst=/work/build.xml,readonly" \
  --mount "type=bind,src=$(pwd)/src,dst=/work/src,readonly" \
  --mount "type=bind,src=$(pwd)/out,dst=/work/out" \
  --workdir /work \
  ant-jdk17:trusted \
  ant -noinput -f build.xml ci
```

Boundary explanation:

| Docker Option | Expected Effect |
|---|---|
| `--network none` | Ant and Java processes inside the container have no ordinary external network |
| `--read-only` | Container root filesystem is read-only |
| `--mount ... readonly` for `build.xml`, `src` | Build can read config/sources but cannot overwrite through those mounts |
| Mounting `out` without `readonly` | Allows Ant to write output at one explicit path |
| `--user "$(id -u):$(id -g)"` | Avoids running as root inside container; uses current Linux host UID/GID to reduce output ownership conflicts |
| `--tmpfs /tmp...` | Provides scratch space for temporary files without touching the host filesystem |
| `--cap-drop ALL`, `no-new-privileges` | Reduces unnecessary privilege escalation capabilities |

With `ant-jdk17:trusted`, ensure the image has actually been prepared and controlled. Using a tag in the illustrative command improves readability; for production pipelines, choose an image with an approved digest.

If the build needs additional `resources/` or `config/` directories, add corresponding read-only mounts. If the compiler or tests write into `/home`, `/root`, or somewhere other than `/tmp` and `/work/out`, identify the legitimate location for those files, adjust targets/configs, or mount a dedicated writable directory; never switch the entire root filesystem to read-write just to fix a path error.

**Protection limits:** a container is a kernel/engine-based isolation boundary. It does not replace updating Docker/kernel, controlling daemon access, image provenance, or host isolation for high-risk untrusted workloads. For particularly high-risk builds, a dedicated VM/runner per job may be required.

### 5.3. Notes When Using Containers in CI

Running a container with `docker run` requires a runner host supporting Docker, permission to call the daemon, and image availability. Daemon access is very powerful, so separate:

- **Container provisioning/management job:** holds the permissions needed to launch the environment, belonging to managed infrastructure.
- **Ant process inside the environment:** runs as an unprivileged user with restricted mounts and network.

Never pass the Docker socket into the container running Ant. For Jenkins/GitHub Actions, prefer organization-managed runner/container mechanisms over granting direct Docker daemon access to everyone or every pipeline.

## 6. Reducing Jenkins Account Privileges

### 6.1. Common Identities in Jenkins

A Jenkins system can involve multiple privilege levels:

1. **Jenkins users:** granted permissions to view, configure, or trigger jobs in the UI.
2. **Jenkins controller service account:** maintains Jenkins and orchestrates jobs; should never be used as the account executing untrusted source code.
3. **OS account on the agent:** owns the `ant` process, workspace, and files the process can read/write.
4. **Job credentials:** tokens/SSH keys supplied by Jenkins Credentials only in steps that truly need them.

These privilege layers do not substitute for one another. For instance, a Jenkins user lacking UI permission to view credentials **does not stop** a build script running on an agent from reading a token if that token was injected into the process environment.

### 6.2. A Read-Only-Scoped Jenkinsfile for CI Builds

Declarative Pipeline example running Ant on a dedicated agent labeled `ant-untrusted`:

```groovy
pipeline {
    agent { label 'ant-untrusted' }

    options {
        skipDefaultCheckout(true)
        timeout(time: 20, unit: 'MINUTES')
    }

    stages {
        stage('Checkout') {
            steps {
                checkout scm
            }
        }

        stage('Tool versions') {
            steps {
                sh 'java -version'
                sh 'ant -version'
            }
        }

        stage('Build') {
            steps {
                sh 'ant -noinput -f build.xml ci'
            }
        }
    }

    post {
        success {
            archiveArtifacts artifacts: 'out/dist/*.jar',
                             fingerprint: true
        }
    }
}
```

This pattern assumes the Linux agent has been provisioned by infrastructure with the appropriate JDK/Ant, and `out/dist/*.jar` is the artifact path as in section 4.

**Security conditions live outside the Jenkinsfile:** the `ant-untrusted` agent must have an appropriate filesystem, network, and account—ideally provisioned fresh or wiped and isolated per build. An agent label only selects where to run; by itself it **creates no sandbox**.

To reduce privileges:

- Use dedicated agents for untrusted PR builds; avoid running those jobs on the controller or agents shared with tasks holding sensitive secrets.
- The OS account on the agent must not be root/administrator; restrict access to system directories, container daemons, SSH keys, and other jobs' workspaces.
- Configure SCM credentials with **read-only** rights if the job only checks out code.
- Never bind deployment or registry-write credentials to the default environment of all stages.
- Configure role-based Jenkins permissions: control who may edit `Jenkinsfile`, job definitions, or credentials.
- When using Multibranch Pipelines or forked PRs, carefully review **Jenkinsfile trust levels by branch/PR origin** and agent/credential selection rules. PR code can include changes to the pipeline itself.

### 6.3. Supplying Secrets Only to Trusted Release Steps

Suppose the organization has a Jenkins Secret Text credential named `artifact-publish-token`. A separated release job or release stage running only from approved sources can use:

```groovy
stage('Publish trusted build') {
    when {
        branch 'main'
    }
    steps {
        withCredentials([
            string(
                credentialsId: 'artifact-publish-token',
                variable: 'PUBLISH_TOKEN'
            )
        ]) {
            sh '''
                set +x
                ant -noinput -f build.xml publish
            '''
        }
    }
}
```

This is an **illustrative snippet** to integrate into a Jenkins Pipeline with proper branch/SCM sources; the `publish` target must be defined by the project and know how to read the secret safely from the environment. `when { branch 'main' }` is helpful in Multibranch Pipelines, yet is **not the sole security boundary** deciding credential access. Combine branch protection, job permissions, credential scoping, and ensure the build script/source executing in the publish step is trusted.

`withCredentials` limits when a secret enters the environment and supports masking some log appearances; it **does not prevent** a process holding the secret from using or exfiltrating it. If `build.xml` can be modified by an untrusted party, never run it with release credentials merely because the stage is named `Publish`.

Never use Groovy string interpolation to inject secrets straight into shell command strings; pass via environment and read in a dedicated shell/task when needed. Never let `set -x` print commands containing secrets; avoid passing secrets via Ant `-D...` arguments because arguments or logs can expose the value. An ordinary build reading pre-prepared dependencies does not need release secrets.

## 7. Reducing Account and Token Privileges in GitHub Actions

### 7.1. Grant `GITHUB_TOKEN` Only Read Permissions for Check Jobs

In GitHub Actions, `permissions` defines the scopes of the `GITHUB_TOKEN` issued to a workflow/job. Example `.github/workflows/ant-ci.yml`:

```yaml
name: Ant CI (limited token)

on:
  push:
    branches: [main]
  pull_request:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  build:
    runs-on: ubuntu-24.04
    timeout-minutes: 20

    steps:
      - name: Checkout
        uses: actions/checkout@v4
        with:
          persist-credentials: false

      - name: Set up JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'

      - name: Install Ant
        run: |
          sudo apt-get update
          sudo apt-get install -y ant

      - name: Show tools
        run: |
          java -version
          ant -version

      - name: Ant build
        run: ant -noinput -f build.xml ci

      - name: Upload JAR
        uses: actions/upload-artifact@v4
        with:
          name: ant-jar
          path: out/dist/*.jar
          if-no-files-found: error
```

Explanation:

- `permissions: contents: read` grants `GITHUB_TOKEN` only repository read permissions for required operations, without repository/release write permissions.
- `persist-credentials: false` tells `checkout` not to leave Git auth credentials persisted for subsequent Git commands in the workspace. This is a useful risk-reduction layer, though any other tokens or secrets passed to the job must still be managed.
- `runs-on: ubuntu-24.04` uses a GitHub-hosted runner by the specified OS label. This does not permanently pin every package inside the runner image.
- The `apt-get` step requires administrative rights and network access **during runner toolchain setup**. This introductory example does not yet implement egress isolation. For untrusted builds or high-security requirements, use a pre-provisioned Ant image/runner and enforceable network boundaries as in sections 3 and 5.
- `actions/upload-artifact` only stores the built JAR; it grants no repository publish or deploy privileges.
- Actions here use major tags for illustration. In environments requiring supply-chain control, pin actions by verified commit SHA and maintain an update process.

**Important note:** `permissions: contents: read` restricts only **GitHub API token** permissions. It does not block shell commands from accessing the network, does not lock down the runner filesystem, and does not restrict default `sudo` rights on Linux GitHub-hosted runners. Enforcing those requires dedicated runner/container/network design.

### 7.2. Never Grant Release Secrets to Untrusted Pull Requests

For ordinary `pull_request` workflows from forks, GitHub restricts access to repository secrets; nevertheless, design PR builds to **require no secrets**. Do not automatically inject deploy keys, private registry write tokens, cloud admin keys, or production credentials into test jobs.

Be especially careful with the `pull_request_target` event: this workflow runs in a trusted privilege context distinct from `pull_request`. If it checks out and executes untrusted PR code inside a workflow holding powerful tokens/secrets, attackers can abuse those privileges. Never use `pull_request_target` to build/run Ant from a PR head unless specifically architected with verified isolation and controls.

Tasks requiring secrets, such as signing artifacts or deploying, should be **separate workflows/jobs** accepting only approved sources with appropriate environment protection rules. Release jobs should request only needed permissions—for example `contents: write` only when creating a GitHub Release—never granting it workflow-wide if remaining jobs only read.

### 7.3. If Secrets Are Needed to Read Private Dependencies

Use a read-only token or short-lived credentials for an internal registry only after confirming exact necessity:

```yaml
- name: Resolve approved private dependencies
  env:
    ARTIFACT_READ_TOKEN: ${{ secrets.ARTIFACT_READ_TOKEN }}
  run: ant -noinput -f build.xml resolve-private
```

This illustrates **how to pass the environment variable**, not a turnkey workflow: the `resolve-private` target must exist and know how to read the corresponding environment variable. This secret **must not be supplied to jobs running untrusted PR code**, because build scripts can access the process environment.

Do not view log masking as protection against secret theft: masking only hides values in supported display contexts, whereas a process holding a secret and network egress can exfiltrate data.

## 8. Controlling Artifacts, Caches, and Sensitive Data

Reducing build privileges also includes **restricting what leaves the runner**.

### 8.1. Packaging the Right Output Directory

In Ant:

```xml
<jar destfile="${dist.dir}/app.jar"
     basedir="${classes.dir}"/>
```

`basedir` should point directly to `classes.dir` or selected resources. Avoid accidentally using `basedir="."` and packaging the whole repository, which can include config files, local credentials, logs, or unintended metadata.

When storing artifacts, specify exact paths:

```groovy
// Jenkins
archiveArtifacts artifacts: 'out/dist/*.jar',
                 fingerprint: true
```

```yaml
# GitHub Actions: inside the upload-artifact step's with block
with:
  name: ant-jar
  path: out/dist/*.jar
  if-no-files-found: error
```

Do not upload the entire workspace or home directory just for debugging convenience. If logs are needed on failure, select sanitized logs containing no tokens, keys, or private data.

### 8.2. Caches Are Input Data, Not Automatically Trusted

Dependency cache directories such as `~/.ivy2/cache` or Maven caches can speed up CI. However, caches shared across jobs create risk when an untrusted job modifies an artifact later consumed by a trusted job.

Principles:

- Caches are purely for performance; provenance and dependency versions must still be verified.
- Segregate caches by trust tier where possible, and never let PR jobs write to caches that release jobs trust unconditionally.
- Pin dependencies and verify checksums/signatures when supported by tooling.
- Never cache files containing secrets or tokens.
- For offline steps, prefer supplying **read-only** caches prepared from controlled sources.

### 8.3. Scripts and Logs Are Also Data That Can Be Abused

Several data-leakage paths are unrelated to Ant tasks directly:

- Shell tracing enabled and printing environment values.
- Tests printing config contents containing passwords to stdout.
- CI scripts invoking commands with tokens in arguments.
- Artifact uploads using overly broad wildcards.
- Builds writing debug files containing environment variables or secret paths.

Therefore, limit what data enters the process in the first place. A secret never granted to a job cannot accidentally appear in that job's logs via the environment.

## 9. Designing CI/CD Across Separated Privilege Tiers

A pipeline can be structured into clear tiers:

| Job | Allowed Source | Network | Writable Files | Credentials |
|---|---|---|---|---|
| PR test | Untrusted PR | None, or only dedicated test services if required | Job output/temporary dirs | No release credentials |
| Main branch build | Protected main branch | Limited to required endpoints | Job output/temporary dirs | Read-only token only if genuinely needed |
| Sign/release artifact | Approved commit/tag | Only to registry/release service | Isolated artifact and temp dirs | Short-lived/publish-only credentials |
| Deploy | Verified artifact from trusted source | Only to target environment | Managed deployment area | Dedicated environment-scoped deploy credentials |

Each stage has controllable **inputs and outputs**. Never take a pipeline holding high deployment privileges and let it check out and execute arbitrary pull request changes.

A simple decision flowchart:

```mermaid
flowchart TD
    A["Requires access to secrets or production?"] -->|No| B["Run build/test with read-only or no token"]
    A -->|Yes| C{"Code sources and artifacts inspected and approved?"}
    C -->|No| D["Keep in test environment without secrets"]
    C -->|Yes| E["Use separate job with scoped, time-bound credentials"]
    B --> F["Restrict network, mounts, user, and artifacts"]
    D --> F
    E --> G["Open only required publish destinations"]
```

The right level of isolation depends on system sensitivity. For a personal practice repository, ephemeral GitHub-hosted runners and `permissions: contents: read` may satisfy basic CI needs. For organizations with private dependencies, release secrets, and production networks, tightly managed runners/agents, firewalls/proxies, artifact repositories, and identities are generally needed.

## 10. Common Mistakes and How to Fix Them

| Situation | Problem | Fix |
|---|---|---|
| Using `ant -Doffline=true` and assuming internet is blocked | Property does not enforce network isolation | Run build in an actually egress-restricted environment |
| Container uses `--network none` while build downloads Ivy deps in same step | No network to fetch dependencies | Pre-populate dependencies; use verified mirrors/caches |
| Running Ant as root/administrator | Build gains overly broad read/write privileges | Run unprivileged account and grant only needed directories |
| Mounting whole home dir into container to fix cache errors | Exposes SSH keys, cloud configs, credentials | Mount only required dependency cache; prefer read-only |
| Mounting Docker socket into build container | Container can control host daemon | Never mount socket; orchestrate containers outside build environment |
| Sharing Jenkins agent between PR and release | Files/secrets/other jobs can be accessed or affected | Isolate agents/workspaces, separate trusted environments |
| PR `Jenkinsfile` uses `withCredentials` carrying publish token | PR code can read or use token during execution | Do not grant publish credentials to PRs; split trusted release job |
| GitHub workflow uses `pull_request_target`, checks out PR head, runs Ant | Executes untrusted input in high-privilege context | Use `pull_request` for tests or design reviewed isolation boundary |
| Setting only `permissions: contents: read` and assuming sandbox | GitHub API permissions differ from OS/network permissions | Add runner/container/network policies |
| Using `chmod -R 777` to fix output write errors | Grants write access to other processes | Fix ownership, UID/GID, and dedicated output mounts |
| Uploading `**/*` as artifacts | Can collect unintended files | Upload only required JARs/reports |
| Dependency cache writable by untrusted jobs | Artifacts swapped inside trusted builds | Segregate caches, verify dependencies, restrict write permissions |

### Distinguishing Permission Errors from Build Errors

A failing Ant run is not always a configuration mistake. Some failures are **expected** outcomes of security boundaries:

- `Permission denied` when a task tries writing into read-only `src/`: check whether a target writes into sources unintentionally; direct output to `out/`.
- Package download failure under `--network none`: verify whether dependencies were pre-populated, then design an appropriate dependency-staging phase.
- Failure creating temporary files: set `java.io.tmpdir` or provide an isolated writable `/tmp` instead of opening permissions across the entire filesystem.
- Secret not found in PR job: this signals scoped privilege enforcement is working; adjust workflow so PR tests do not depend on release credentials.
- Unable to reach production from tests: confirm tests should use stubs, mocks, or permitted staging environments instead of opening network access to production.

Focus on solving **real build requirements** and grant the minimal permissions needed. Turning off isolation or granting administrator privileges just to make a pipeline green defeats CI protections.

## 11. Practice Exercise: Building a Least-Privilege Build

You can practice on a Linux machine with Docker and a small Ant repository:

1. Create `build.xml` and `src/main/java/example/Hello.java` per section 4; run `ant -noinput ci` locally to confirm output sits in `out/dist/app.jar`.
2. Prepare a trusted Ant/JDK image as in section 5 using proper version/image digest management. Prepare an `out/` directory owned by the runner user.
3. Run the container command with `--network none`, read-only root filesystem, read-only sources, and only `out` writable. Observe results in `out/dist/`.
4. Test a **harmless** Ant target writing a dummy file into `src/`; inside the restricted container, the OS must deny that write. Restore test contents after observing.
5. Test a `<get>` task fetching a public URL in an authorized test environment; observe the connection failing when the container has no network. Do not run this test against sensitive systems.
6. Move `ant -noinput ci` into Jenkins or GitHub Actions. Ensure PR builds hold no release credentials, retain only `out/dist/*.jar`, and require no access outside the workspace.
7. If the project needs to publish artifacts, add a separate release job running from approved sources, supplying credentials only to that job and opening egress only to the destination service.

**Self-check question:** If someone can edit `build.xml` in a pull request, which files can they read, which networks can they reach, which tokens can they capture, and which paths can they overwrite on the runner? Answering accurately requires inspecting runner/container configuration, account privileges, and secret delivery—never just Ant target names.

## 12. Conclusion

Apache Ant automates builds, yet does not restrict the privileges of the tasks or programs it launches. A secure Ant build requires combining **three practical privilege layers**: network open only when needed and to exact destinations, filesystem granting only necessary read/write paths, and CI accounts holding only tokens/credentials suited to the code source's trust level.

In Jenkins, the focus is **agents, OS accounts, Jenkins Credentials, and pipeline-edit permissions**. In GitHub Actions, the focus is **runners, `GITHUB_TOKEN` permissions, secret policies, and workflow trigger conditions**. Both can invoke the same `ant -noinput -f build.xml ci` command; safety comes primarily from **the environment and identity surrounding that command**. When elevated privileges are required to publish or deploy, grant them in a separate step based on approved sources, and terminate privilege scope as soon as the work finishes.
