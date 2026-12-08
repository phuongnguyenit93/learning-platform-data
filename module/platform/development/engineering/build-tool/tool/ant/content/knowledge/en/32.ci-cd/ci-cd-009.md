# Separating Permissions and Credentials Between Verification Builds and Releases in Apache Ant CI/CD

## 1. Why Separate These Two Build Types?

In a Java project using **Apache Ant**, the same **build.xml** file can declare targets for compiling, testing, packaging, and publishing. In a CI/CD environment, however, **verification builds** and **releases** have very different trust boundaries.

A **verification build** receives changes from a commit or pull request to answer: does the code compile, do tests pass, and does the artifact package cleanly? A pull request can be opened by someone without release privileges, and the contents of `build.xml`, scripts, or test code in a pull request might be modified. Therefore, Ant commands triggered by pull requests must be treated as **untrusted code**.

A **release/publish job** delivers the approved artifact to a distribution target: GitHub Releases, a Maven repository, Nexus, Artifactory, object storage, or a deployment channel. To do so, the job needs an **identity** and **write permissions**. If write permissions were given to a pull-request verification job, a malicious edit in `build.xml` could run an **exec** task or Java code to exfiltrate credentials.

Accordingly, the two goals must be designed separately:

- **Verify:** check out, compile, run tests, build artifacts, emit reports. Receives no publishing credentials.
- **Release:** verify the release source and approval gates, receive the exact verified artifact, use scoped credentials to publish, and record the release outcome.

Core rule: **`build.xml` decides what Ant does; the CI platform and registry decide which job is allowed to perform sensitive actions**. An Ant property cannot replace IAM, token scopes, or approval policies.

## 2. Trust Boundaries, Identities, and Permissions

### 2.1. Who Actually Owns Permissions?

| Component | Responsibility | Typical Permissions Needed |
|---|---|---|
| **`build.xml` and source** | Describe compile, test, package | No inherent release write permissions |
| **Verify job** | Execute proposed code | Read repository, write temporary runner outputs |
| **CI artifact storage** | Store JAR, checksums, test reports per workflow run | Accept and serve artifacts within workflow scope |
| **Release gate** | Check refs, job status, review rules, and approvals | Policy authority governing publish eligibility |
| **Release job** | Download verified artifact and call publish API/CLI | Write only to the designated release target |
| **Registry/release store** | Authenticate job and store artifact | Independent policy to accept or reject uploads |

Separating jobs clarifies responsibilities, and you must also ensure **release credentials never reach verify jobs**—even via global environment variables, shared working directories, secret files, or uncleaned reused runners.

### 2.2. Least-Privilege Matrix

| Action | Verify Job | Release Job |
|---|---|---|
| Read source code | Yes | Often unnecessary if consuming artifacts |
| Run Ant compile/test | Yes | Typically unnecessary to re-run |
| Build intermediate JAR | Yes | Use the verified JAR |
| Read registry/production secrets | **No** | Only when strictly required |
| Create or update public releases | **No** | Yes, within restricted scope |
| Modify protected branches/tags | No | Only if workflow policy permits |
| Deploy to production | No | Only after approval gate |
| Record verdicts and release audit | Log verification results | Record release ID, digest, publish timestamp |

An organization-wide token or personal account token usually grants broader access than a single upload requires. Scope permissions by **action**, **target resource**, and **lifetime**. For example, a job uploading a JAR to a release repository does not need permission to delete all versions or administer the entire registry.

### 2.3. Trust Flow

~~~mermaid
flowchart TD
    PR["Proposed PR or commit"] --> V["Verify job runs Ant with read permissions"]
    V --> T{"Compile, test, package pass?"}
    T -->|No| Stop["Stop, save error logs"]
    T -->|Yes| A["Artifact + SHA-256 + CI run ID"]
    A --> Gate{"Protected tag/ref and approvals met?"}
    Gate -->|No| Hold["Do not grant publish access"]
    Gate -->|Yes| R["Release job uses dedicated identity"]
    R --> Repo["Release store confirms artifact"]
    Repo --> Audit["Record digest, revision, release ID, publishedAt"]
~~~

A PR passing checks does not automatically earn permission to release. The **gate** is policy enforced by the CI system, repository, and registry; anyone able to edit `build.xml` must not be able to mark that gate satisfied.

## 3. Managing Credentials Across Their Lifecycle

### 3.1. Choosing Identities per Destination

| Release Destination | Suitable Credential Type | Restrictions to Apply |
|---|---|---|
| GitHub Releases | Release job workflow token | Contents permission scoped to the specific repository |
| Maven/Nexus/Artifactory | Deploy token, service account, or workload identity | Specific repository/channel only |
| Object storage | Workload identity or short-lived token | Specific bucket and artifact prefix only |
| Container registry | Push-scoped identity | Specific image repository and target namespace |
| Deployment system | Separate service identity | Specific application and environment only |

When CI and the provider support **OpenID Connect (OIDC)**, the release job can prove its workload identity to the registry/cloud and exchange it for **short-lived** credentials. The verifier must validate claims like repository, workflow, ref, and environment before issuing the role. In GitHub Actions, **id-token: write** permits requesting an OIDC token, yet **does not itself grant** cloud write permissions; IAM trust policies must still be configured.

When only static tokens are available, use **scoped tokens** stored in the CI secret manager with limited lifetimes, rotation schedules, and revocation procedures. Avoid broad personal tokens. Restrict secrets to **only the publish job or step** so other Ant commands cannot read them.

### 3.2. Where Credentials Must Never Appear

- Committed **`build.xml`**, `release.properties`, source code, Docker images, or JAR manifests.
- Ant command-line flags like **`-Dpassword=...`** where parameters can leak into shell history, logs, or process lists.
- URLs containing tokens in query strings, command lines, or test reports.
- Caches, verification artifacts, reused workspaces, debug logs, or uploaded temp files.
- Workflow-wide environment variables readable by jobs executing untrusted PR code.

**Log masking** only hides literal secret strings in display output; it does not stop running code from sending tokens to external servers, encoding/transforming them, or writing them to files. The strongest defense is **never providing secrets to jobs that do not need them**.

### 3.3. Why Ant Properties Are Not an Authorization Wall

Example:

~~~xml
<target name="publish" if="release.enabled">
    <!-- Upload artifact -->
</target>
~~~

The **`if="release.enabled"`** condition only decides whether Ant runs the target. Anyone can pass **`-Drelease.enabled=true`** or edit `build.xml` if they control pipeline inputs. It does not dictate which identity the registry accepts. **CI/IAM/registry policies must reject write attempts** if the job has not passed release conditions.

## 4. Structuring Ant Around Verification Goals

The following example keeps Ant focused on **compiling, testing, and packaging**. CI handles authorization and publishing the verified file.

### 4.1. Sample Project Structure

~~~text
ant-ci-demo/
├── build.xml
├── src/
│   ├── main/java/example/App.java
│   └── test/java/example/SmokeTest.java
└── .github/workflows/verify-and-release.yml
~~~

**`src/main/java/example/App.java`**:

~~~java
package example;

public final class App {
    private App() {}

    public static int add(int a, int b) {
        return a + b;
    }

    public static void main(String[] args) {
        System.out.println(add(2, 3));
    }
}
~~~

**`src/test/java/example/SmokeTest.java`**:

~~~java
package example;

public final class SmokeTest {
    private SmokeTest() {}

    public static void main(String[] args) {
        if (App.add(2, 3) != 5) {
            throw new AssertionError("Unexpected result");
        }
        System.out.println("Smoke test passed");
    }
}
~~~

**`build.xml`**:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="ant-ci-demo" default="package" basedir=".">
    <property name="main.src" location="src/main/java"/>
    <property name="test.src" location="src/test/java"/>
    <property name="main.classes" location="build/classes"/>
    <property name="test.classes" location="build/test-classes"/>
    <property name="dist.dir" location="build/dist"/>

    <!-- Technical timestamp for JAR entries; not a release date. -->
    <property name="archive.timestamp" value="2024-01-01T00:00:00Z"/>

    <target name="clean">
        <delete dir="build"/>
    </target>

    <target name="compile">
        <mkdir dir="${main.classes}"/>
        <javac srcdir="${main.src}"
               destdir="${main.classes}"
               includeantruntime="false"
               encoding="UTF-8"
               release="17"/>
    </target>

    <target name="test" depends="compile">
        <mkdir dir="${test.classes}"/>
        <javac srcdir="${test.src}"
               destdir="${test.classes}"
               includeantruntime="false"
               encoding="UTF-8"
               release="17">
            <classpath>
                <pathelement location="${main.classes}"/>
            </classpath>
        </javac>

        <java classname="example.SmokeTest"
              fork="true"
              failonerror="true">
            <classpath>
                <pathelement location="${main.classes}"/>
                <pathelement location="${test.classes}"/>
            </classpath>
        </java>
    </target>

    <target name="package" depends="test">
        <mkdir dir="${dist.dir}"/>
        <jar destfile="${dist.dir}/app.jar"
             basedir="${main.classes}"
             includes="**/*.class"
             modificationtime="${archive.timestamp}"/>
        <checksum file="${dist.dir}/app.jar"
                  algorithm="SHA-256"
                  fileext=".sha256"/>
    </target>
</project>
~~~

Run with:

~~~bash
ant -noinput clean package
~~~

Target **package** depends on **test**, so a compilation or test failure stops Ant before packaging. The **java** task sets **failonerror="true"** to return an error status if SmokeTest fails. On success, outputs are **build/dist/app.jar** and **build/dist/app.jar.sha256**.

The example requires a JDK supporting **release 17** and Apache Ant **1.10.2 or newer** (for the **jar modificationtime** attribute). The fixed archive timestamp only standardizes JAR entry metadata; it does not mean the product was released on that date. In large projects, reproducible builds also require pinning Ant, JDK, dependencies, and other metadata sources.

`build.xml` contains no credentials, upload targets, or registry URLs. This is intentional: compile/test targets can run safely on low-privilege PR jobs; **publishing lives in a separate job with its own policies**.

## 5. Permission Separation Example in GitHub Actions

Below is a workflow illustrating **verify** and **release** as two separate jobs. The same pattern applies to GitLab CI, Jenkins, or other platforms using scoped tokens/jobs and protected environments.

**`.github/workflows/verify-and-release.yml`**:

~~~yaml
name: Verify and release Ant artifact

on:
  pull_request:
  push:
    tags:
      - 'v*'

# Default workflow permissions are read-only for the repository.
permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-24.04
    steps:
      - name: Checkout source
        uses: actions/checkout@v4

      - name: Set up Java
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'

      - name: Install Ant
        run: |
          sudo apt-get update
          sudo apt-get install -y ant
          ant -version

      - name: Compile, test and package
        run: ant -noinput clean package

      - name: Preserve verified JAR for tag releases
        if: startsWith(github.ref, 'refs/tags/v')
        uses: actions/upload-artifact@v4
        with:
          name: ant-verified-jar
          path: build/dist/
          if-no-files-found: error

  release:
    if: github.event_name == 'push' && startsWith(github.ref, 'refs/tags/v')
    needs: verify
    runs-on: ubuntu-24.04
    environment: production

    # Only the release job gets permission to create a GitHub Release.
    permissions:
      contents: write

    steps:
      - name: Download verified artifact
        uses: actions/download-artifact@v4
        with:
          name: ant-verified-jar
          path: dist

      - name: Publish GitHub Release
        env:
          GH_TOKEN: ${{ github.token }}
          GH_REPO: ${{ github.repository }}
        run: |
          gh release create "$GITHUB_REF_NAME" \
            dist/app.jar dist/app.jar.sha256 \
            --verify-tag --generate-notes
~~~

### 5.1. What Permissions Does the Verify Job Receive?

The workflow defaults to **contents: read**. The verify job checks out source, installs JDK/Ant, and runs compile/test/package. On a PR, Ant executes code that the PR author may have edited, yet **receives no publishing credentials**. If tests fail, the job fails and the release job (**needs: verify**) does not run.

The **upload-artifact** step runs only on release tags. It stores outputs in **this workflow run's** artifact storage without publishing to GitHub Releases. On pull requests, the workflow only verifies and does not trigger public release uploads.

### 5.2. What Permissions Does the Release Job Receive?

The **if** condition requires a **push** event for a **`v*`** tag. The release job requires `verify` to succeed, targets **environment: production**, and explicitly declares **contents: write**. The job's token is passed solely to the **gh release create** step via **GH_TOKEN**. **GH_REPO** tells the CLI which repository to target when the job does not check out source code.

The release job **only downloads the artifact and publishes**; it does not re-run `build.xml` or test code while write tokens are present. Write permissions never leak back to the verify job.

The example assumes **gh** is pre-installed on GitHub-hosted Ubuntu runners. On self-hosted runners, provision the CLI explicitly. In production, pin actions by verified commit SHA and lock toolchain versions; installing Ant via the OS package manager can shift versions over time.

### 5.3. Protections That Must Be Configured Outside YAML

**`if` expressions alone cannot serve as the entire security boundary.** Teams must also enforce:

1. **Branch protection/rulesets** and reviews on source code, `build.xml`, and workflow files. Users without release rights must not freely alter workflow logic and merge it.
2. **Tag protection/rulesets** restricting who can create, update, or delete release tags; tags must not arbitrarily point to unreviewed commits.
3. **Protected `production` environment** with required reviewers or deployment protection rules. Naming an environment in YAML does not create an approval gate unless protection rules are configured.
4. **Minimal default workflow permissions**; only the release job needs **contents: write**. With OIDC, only the job exchanging an identity should hold **id-token: write**.
5. **Repository and registry policies** must validate refs and identities independently of conditions controlled inside source files.

A workflow labeled `release` still lacks real protection if anyone can push tags or edit workflows. Real boundaries combine reviews, protected refs, approvals, token scoping, and target-side verification.

## 6. Promoting the Exact Verified Artifact

Suppose the verify job produces **app.jar** with SHA-256 **H1**. After approval, the release job downloads **that exact app.jar** stored by the verify job and publishes it with digest **H1**. Ideal flow:

~~~text
protected tag / source revision
              |
              v
     Ant compile + test
              |
              v
      app.jar / SHA-256 H1
              |
              v
    Workflow artifact storage
              |
       approval / gate
              |
              v
     Release job (scoped identity)
              |
              v
  Registry confirms artifact H1
~~~

If the release job **rebuilds** from source instead of consuming the tested file, a fresh compilation occurs with potential shifts in tools, dependencies, and timestamps. Even when a project achieves byte-for-byte reproducibility, rebuilding introduces another unverified step. Handing off the tested artifact directly preserves a clear link between **test evidence** and **released file**.

Checksums catch byte alterations during transfer or storage. However, if both the JAR and checksum are overwritten by an untrusted source, they can still match each other. Bind artifacts to **CI run ID, commit SHA, ref, artifact storage write controls**, and—depending on assurance level—**provenance/attestation or signatures**.

The registry should also record a release entry with the **artifact digest**, source revision, and upload status. If a version already exists with a differing digest, halt and investigate instead of silently overwriting.

## 7. Publishing to External Registries

The same permission model applies to Maven repositories, Nexus, Artifactory, object storage, and container registries:

1. **Verify job** runs Ant to build the JAR, holding only source read rights and temporary local write rights.
2. **Gate** checks source ref, CI status, approvals, and permitted environment.
3. **Release job** fetches the artifact for that exact run/commit and receives registry credentials.
4. **Publish step** uses a scoped token to upload to the exact repository or prefix; the registry confirms receipt.
5. **Release record** logs version, digest, source revision, CI run, publish timestamp, and distribution target.

Provider-neutral pseudocode:

~~~yaml
# Pseudocode: adapt to your CI platform and registry syntax.
release_job:
  protected_environment: production
  identity: registry-publisher
  steps:
    - download_verified_artifact
    - check_artifact_digest
    - run:
        command: registry-cli upload dist/app.jar
        env:
          REGISTRY_TOKEN: scoped_release_secret
    - record_publish_result
~~~

This illustrates **injecting credentials at the upload step**, not literal runnable syntax for a specific CI platform.

If an Ant task must be used for uploading—such as **scp**, **sshexec**, or a custom registry task—still **run that target exclusively in the release job**. Watch how the task reads passwords/properties, handles **-verbose/-debug** logs, formats error messages, or passes credentials on command lines. A dedicated upload CLI inside the release job usually makes credential boundaries easier to enforce.

## 8. Common Attack Scenarios and Operational Errors

### 8.1. Pull Request Modifies `build.xml` to Access Secrets

A contributor can add a target spawning a process or opening network connections in `build.xml`, scripts, or Java test code. Even a step named **test** executes untrusted code. Verify jobs **must never receive release secrets or publish rights**.

Pay special attention to **`pull_request_target`** in GitHub Actions: it runs in the context of the target branch and can hold stronger permissions/secrets than **`pull_request`**. Never check out and execute unreviewed PR code inside a privileged job. If posting comments on PRs, use metadata or verified outputs from a separate properly scoped workflow.

### 8.2. Credential Exposure via Ant Logs

**echo**, **exec**, custom tasks, Ant loggers, or external tools can print properties or environment variables. CI log masking cannot protect tokens that are transformed, written to files, placed into URLs, or sent over the network. The fix is withholding secrets from verify jobs and minimizing auth logging in release steps.

### 8.3. Tampered Caches or Intermediate Artifacts

Build-speed caches are not verified-provenance release stores. PRs must not be able to write to locations trusted by release jobs as the final artifact source. Use artifact storage tied to the **exact workflow run and commit**, check digests, restrict write access, and never pick up files from another run merely by matching names.

### 8.4. Self-Hosted Runners Sharing State

Separating jobs in YAML is insufficient if self-hosted runners reuse workspaces, Docker sockets, credential helpers, or token files across jobs. PR jobs should run in ephemeral low-privilege environments isolated from production networks and secrets. Release runners require isolation and proper state cleanup.

### 8.5. Conflating Classpath/Test Failures with Registry Auth Errors

If Ant fails during compile/test, the issue belongs to **verify**—likely `build.xml`, dependencies, or the Java environment. If the tested JAR passes checks yet the registry returns **401 Unauthorized** or **403 Forbidden**, investigate **release** credentials, roles, token scope, expiration, and environment policies. Never modify test logic to work around registry permission errors.

### 8.6. Retry Flows and Version Immutability

An upload may succeed right before CI disconnects without recording the result. On retry, the job should query the registry by **version and digest**: if the same digest already exists, reconcile/confirm per policy; if the same version exists with different bytes, halt. Avoid untracked overwrites. Never mark a release successful merely because upload started.

## 9. Pipeline Design Decision Table

| Question | Appropriate Decision |
|---|---|
| May PRs run `build.xml` and tests? | Yes, in a low-privilege verify job |
| May PRs access publish tokens? | No |
| Should broad personal tokens be used? | Prefer workload identity or narrowly scoped dedicated tokens |
| Can Ant properties protect a publish target? | No, they are merely build execution conditions |
| Where do release gates live? | Protected refs, environments/approvals, and registry policies |
| Should release rebuild the JAR? | Prefer reusing the exact verified artifact |
| Should secrets be stored in `build.xml`? | No, inject at the publish step in CI |
| Release fails because registry rejects token? | Check release job identity and permissions |
| Do matching JAR and checksum prove provenance? | Not alone; bind to run/commit and trusted origin |
| Can PRs and releases share a self-hosted runner? | Only with reliable isolation/cleanup; prefer separate runners |

## 10. Recording Audit Trails

Once the registry confirms upload, the release job can store a record such as:

~~~json
{
  "component": "ant-ci-demo",
  "version": "1.0.0",
  "sourceRevision": "<full-commit-sha>",
  "verificationRunId": "<ci-run-id>",
  "artifact": "app.jar",
  "artifactSha256": "<sha256-of-verified-jar>",
  "releaseEnvironment": "production",
  "publishedAt": "<timestamp-confirmed-after-upload>",
  "result": "PUBLISHED"
}
~~~

This is a **data template**, not metrics from a real run. Bracketed values must be populated from CI and the registry. **publishedAt** reflects the confirmed publish time, distinct from the normalized archive timestamp inside the JAR or when the verify job started.

Audit records should preserve full traceability: which commit produced the artifact, which run verified it, which digest was published, who or which gate approved it, which registry received it, and the release ID. The same information enables rolling back to a known artifact rather than rebuilding an older version with uncertain inputs.

## 11. Principles to Remember

**Separating permissions** means verify jobs can run Ant on unreviewed code without receiving release write access. **Separating credentials** means secrets exist only inside protected publish steps with bounded lifetimes and minimal scope; storing a secret in CI does not mean every job may read it.

**Ant governs build targets; the CI platform and registry govern permissions and approvals.** Never treat conditions in `build.xml`, tag names, or environment names alone as proof of authorization. Combine protected refs, workflow reviews, environment rules, and IAM.

**Release only verified artifacts**, bound to their revision and digest, and record results only after registry confirmation. This separates technical build defects from release authorization errors while enabling reliable audits, retries, and rollbacks.

### References

- [Apache Ant Manual — Using Ant](https://ant.apache.org/manual/using.html): projects, targets, depends, and properties.
- [Apache Ant Manual — Java Task](https://ant.apache.org/manual/Tasks/java.html): running Java tests with `failonerror`.
- [Apache Ant Manual — Jar Task](https://ant.apache.org/manual/Tasks/jar.html): creating archives and metadata.
- [Apache Ant Manual — Checksum Task](https://ant.apache.org/manual/Tasks/checksum.html): hashes and integrity checks.
- [GitHub Docs — Automatic token authentication](https://docs.github.com/en/actions/security-for-github-actions/security-guides/automatic-token-authentication): `GITHUB_TOKEN` permissions.
- [GitHub Docs — Using environments for deployment](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments): environments and protection rules.
- [GitHub Docs — OpenID Connect](https://docs.github.com/en/actions/concepts/security/openid-connect): workload identities and OIDC.
- [GitHub Docs — Security hardening for GitHub Actions](https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions): permissions, secrets, and untrusted code.
