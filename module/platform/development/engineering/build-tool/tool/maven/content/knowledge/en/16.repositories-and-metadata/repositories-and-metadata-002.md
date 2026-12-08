# Repository Path Structure by `groupId`, `artifactId`, and `version` in Maven

## 1. Why can Maven find a JAR without knowing the folder name manually?

When declaring a dependency in `pom.xml`, you usually write only three coordinates:

~~~xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.14.0</version>
</dependency>
~~~

Maven can convert these coordinates into a standard path inside the repository:

~~~text
org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.jar
~~~

In the Maven Central repository, the corresponding URL has the form:

~~~text
https://repo.maven.apache.org/maven2/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.jar
~~~

Maven calls this rule **repository layout**. It is the mapping from artifact coordinates to paths in a Maven repository, enabling build tools and repository managers to understand the same structure instead of having to declare arbitrary paths for each JAR.

This lesson belongs to the **Repositories and Metadata** group, focusing on:

- How to turn `groupId:artifactId:version` into directories and filenames under the default (*maven2/default*) layout.
- The roles of `classifier`, file extension, and `type`, beyond the three GAV coordinates.
- Distinguishing `target/`, **local repository**, and **remote repository**.
- Filename differences between releases, locally installed SNAPSHOTs, and published timestamped SNAPSHOTs.
- Location and function of `maven-metadata.xml`, POMs, and auxiliary files in a repository.
- Maven + Java 17 hands-on to build an artifact, install it to the local repository, and verify the exact path.
- Common mistakes when guessing paths, using the wrong repository, changing versions/classifiers, or copying files manually.

**Scope limits:** this lesson is based on Maven 3.x, POM 4.0.0, and the default `maven2` layout. The physical location of the local repository can be customized; some newer Maven Resolvers also have their own organization for cached/installed artifacts. The path formula here describes the **standard layout**, not a license for arbitrary programs to manipulate the internals of Maven's local cache directly.

## 2. What are Maven GAV coordinates?

A Maven artifact is typically identified by:

~~~text
groupId:artifactId:version
~~~

Each of the three components has a distinct role:

| Component | Example | Meaning |
| --- | --- | --- |
| `groupId` | `com.example.training` | Group/organization or namespace of the project, usually written in reverse domain notation. |
| `artifactId` | `repo-layout-demo` | Name of the artifact within the group. |
| `version` | `1.2.3` | Artifact version, which may be a release or `-SNAPSHOT`. |

Example:

~~~text
com.example.training:repo-layout-demo:1.2.3
~~~

Coordinates **do not contain server URLs**. The same GAV can exist in a local repository, an internal repository manager, or another remote repository. Maven uses repositories/mirrors configuration, cache, and resolution policies to decide **which source** is accessed.

Key point: GAV identifies the **logical artifact**, while pinpointing an exact file may additionally require:

- **`extension`**: file extension such as `jar`, `pom`, `war`, `zip`, or `tar.gz`.
- **`classifier`**: secondary qualifier such as `sources`, `javadoc`, or `tests`.
- **`baseVersion`**: especially important for SNAPSHOTs published in timestamped form.

Therefore, saying "GAV determines the entire filename" is only true for the **simple case**, such as the primary JAR artifact of a release version without a classifier.

## 3. Default repository layout formula

Maven 3.x uses the modern repository layout, commonly called **`maven2`** or **`default`**. Basic rules:

1. Take `groupId`, and replace every dot `.` with a forward slash `/`.
2. Keep `artifactId` unchanged as the next directory name.
3. Add the `baseVersion` directory. For a release, `baseVersion` is simply `version`.
4. Name the file: `artifactId-version.extension`.
5. If there is a classifier, place it **after version, before extension**: `artifactId-version-classifier.extension`.

Conceptual formula for a file **without a classifier**:

~~~text
{groupId-with-dots-replaced-by-slashes}/{artifactId}/{baseVersion}/{artifactId}-{version}.{extension}
~~~

With a classifier:

~~~text
{groupId-with-dots-replaced-by-slashes}/{artifactId}/{baseVersion}/{artifactId}-{version}-{classifier}.{extension}
~~~

In the formulas above, `baseVersion` and `version` differ primarily for timestamped SNAPSHOTs. For normal releases, they share the same value.

### Step-by-step example

Given the artifact:

~~~text
groupId    = com.example.training
artifactId = repo-layout-demo
version    = 1.2.3
extension  = jar
classifier = (none)
~~~

Convert `groupId`:

~~~text
com.example.training
       ↓ replace "." with "/"
com/example/training
~~~

Assemble directory:

~~~text
com/example/training/repo-layout-demo/1.2.3/
~~~

Assemble main filename:

~~~text
repo-layout-demo-1.2.3.jar
~~~

Final relative path:

~~~text
com/example/training/repo-layout-demo/1.2.3/repo-layout-demo-1.2.3.jar
~~~

This is the **path inside the repository**, not necessarily a file path relative to the directory containing `pom.xml`. To find the full path, place it under the corresponding **repository root**.

### Separators

In remote repository URIs, the Maven layout uses `/`. On Windows, when inspecting the filesystem via Explorer/PowerShell, directory levels may be displayed with `\`. Those are two representations of the **same directory tree**, not two different coordinate forms.

Do not replace dots inside `artifactId` or `version` with slashes. The rule replacing `.` with `/` applies only to **`groupId`** in the path.

## 4. Real-world example: Commons Lang on Maven Central

A widely used library has coordinates:

~~~text
org.apache.commons:commons-lang3:3.14.0
~~~

Component-by-component mapping:

| Part | Value | Path |
| --- | --- | --- |
| `groupId` | `org.apache.commons` | `org/apache/commons` |
| `artifactId` | `commons-lang3` | `commons-lang3` |
| `version` | `3.14.0` | `3.14.0` |
| Primary JAR artifact | `jar` | `commons-lang3-3.14.0.jar` |
| Artifact's POM | `pom` | `commons-lang3-3.14.0.pom` |

Simplified tree:

~~~text
org/
└── apache/
    └── commons/
        └── commons-lang3/
            ├── maven-metadata.xml
            └── 3.14.0/
                ├── commons-lang3-3.14.0.jar
                └── commons-lang3-3.14.0.pom
~~~

This tree illustrates the **logical layout**. Checksum files, signatures, source/javadoc JARs, or other metadata may also exist; you should not treat the two files in the version directory as the entirety of files that must exist.

URL of the main JAR:

~~~text
https://repo.maven.apache.org/maven2/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.jar
~~~

POM URL:

~~~text
https://repo.maven.apache.org/maven2/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom
~~~

Notable point: Maven does not treat `commons-lang3` as the **group name**. The group is `org.apache.commons`, followed by the `commons-lang3` directory. If a learner omits the `commons-lang3` level or duplicates `org/apache/commons` in the wrong place, the path will not match the layout.

## 5. Local repository, remote repository, and `target` are not the same

Three locations commonly appear in a Maven workflow:

| Location | Function | Example |
| --- | --- | --- |
| **Build output** | Where plugins generate classes, JAR/WAR, and reports for the current project. | `project/target/repo-layout-demo-1.2.3.jar` |
| **Local repository** | Caches downloaded dependencies/plugins, and holds artifacts installed locally by `mvn install`. | `~/.m2/repository/com/example/training/repo-layout-demo/1.2.3/...` |
| **Remote repository** | Repository on a server or repository manager for downloading/deploying artifacts. | Maven Central or an enterprise repository. |

### 5.1. `mvn package` is not synonymous with `mvn install`

- `mvn package` runs the lifecycle through the `package` phase, typically producing the JAR in `target/`.
- `mvn install` continues to the `install` phase, **placing the artifact and POM into the local repository**. This is when you can typically observe the newly built project's GAV folder in the local repository.
- `mvn deploy` can push the artifact to a configured **remote repository**; deploying requires an appropriate destination and permissions, which is not part of a learning exercise unless you have a real system.

A JAR file created in `target/` is not automatically an artifact installed in the local repository, even though the filenames in both places match.

### 5.2. Default local repository and custom configuration

With standard Maven 3, the default local repository is at:

~~~text
~/.m2/repository/
~~~

On Windows, a common form is:

~~~text
C:\Users\<user>\.m2\repository\
~~~

This is an **example with `<user>` standing in for the username**, not your machine's literal path. `settings.xml` can change `<localRepository>`; Maven commands can use `-Dmaven.repo.local`; some ways of organizing the local repository also depend on Maven Resolver's implementation/configuration.

**Do not write business programs that rely on manually creating or editing files inside `~/.m2/repository`.** Apache Maven recommends using the Maven/Resolver API because the local repository also manages cache origin, locking, tracking, and may use a custom layout. Inspecting files in this lesson is only for **observing and learning the rules**, not replacing artifact management tools.

### 5.3. Remote repository URL is the root to prepend to the path

If the repository root is:

~~~text
https://repo.maven.apache.org/maven2/
~~~

and the artifact path is:

~~~text
org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.jar
~~~

then the download URL is the concatenation of the two parts. However, Maven usually uses **`<repositories>`**, `<pluginRepositories>`, `settings.xml`, and mirrors to resolve artifacts; the actual URL it calls may be your organization's repository manager rather than Central directly.

Over HTTPS, **there is no guarantee that the web server supports directory listing**. A specific file URL may be downloadable even when the parent directory URL has no listing page. Maven does not need to browse folders in a web browser to download artifacts by coordinates.

## 6. Same GAV, yet multiple files can exist

An artifact version typically has a POM and a primary file; supplementary artifacts have a **classifier**:

~~~text
com/example/training/repo-layout-demo/1.2.3/
├── repo-layout-demo-1.2.3.pom
├── repo-layout-demo-1.2.3.jar
├── repo-layout-demo-1.2.3-sources.jar
└── repo-layout-demo-1.2.3-javadoc.jar
~~~

Distinctions:

| Filename | `extension` | `classifier` | Content/meaning |
| --- | --- | --- | --- |
| `repo-layout-demo-1.2.3.jar` | `jar` | None | Primary JAR artifact. |
| `repo-layout-demo-1.2.3.pom` | `pom` | None | POM descriptor associated with those coordinates. |
| `repo-layout-demo-1.2.3-sources.jar` | `jar` | `sources` | Sources JAR attached/published if generated. |
| `repo-layout-demo-1.2.3-javadoc.jar` | `jar` | `javadoc` | Javadoc JAR attached/published if generated. |
| `repo-layout-demo-1.2.3-tests.jar` | `jar` | `tests` | Test JAR attached if the project is configured to create it. |

**`-sources.jar`, `-javadoc.jar`, and `-tests.jar` files do not appear automatically just because you run `mvn package` on a minimal JAR POM.** They require the corresponding plugin/execution or publishing pipeline. Do not treat missing auxiliary files as an error if the project does not require them.

### `classifier` is not a version

In the name:

~~~text
repo-layout-demo-1.2.3-sources.jar
~~~

`sources` is the **classifier**; the version folder remains `1.2.3`. It does not create a `1.2.3-sources` version. Similarly, a test JAR artifact has the `tests` classifier, not a new release version.

### `type` does not always equal extension

In `pom.xml`, a dependency has a `<type>`, which usually defaults to `jar`. Maven maps certain types to extensions/classifiers through artifact handlers. For example, a `test-jar` dependency type usually has **extension `jar` and default classifier `tests`**, not a `.test-jar` file.

Illustrative configuration snippet:

~~~xml
<dependency>
    <groupId>com.example.training</groupId>
    <artifactId>repo-layout-demo</artifactId>
    <version>1.2.3</version>
    <classifier>sources</classifier>
    <type>jar</type>
</dependency>
~~~

Maven will look for `repo-layout-demo-1.2.3-sources.jar` **if that artifact has been built and published/installed into the repository**. Using a sources JAR as a normal runtime dependency is inappropriate; the snippet above only illustrates coordinate mapping. With `test-jar`, Maven can use a different configuration to obtain the default classifier.

Do not arbitrarily turn every `<type>war</type>` or `<type>pom</type>` into a `.jar` extension. The resolved artifact type may differ, and the target file must match what was actually published.

## 7. Special differences for `SNAPSHOT`

A version ending in `-SNAPSHOT`, for example:

~~~text
1.2.4-SNAPSHOT
~~~

is a version used during development. Different builds/deployments can have different contents even though the version declared in the POM is the same.

### 7.1. The version directory uses `baseVersion`

Per Maven repository layout, the snapshot version directory uses the **base version**:

~~~text
com/example/training/repo-layout-demo/1.2.4-SNAPSHOT/
~~~

This directory segment **does not change to a timestamp** just because the remote repository creates timestamped SNAPSHOT builds.

### 7.2. SNAPSHOT files on a remote can carry a timestamp

For example, a snapshot repository might contain:

~~~text
com/
└── example/
    └── training/
        └── repo-layout-demo/
            └── 1.2.4-SNAPSHOT/
                ├── maven-metadata.xml
                ├── repo-layout-demo-1.2.4-20261110.091501-2.jar
                └── repo-layout-demo-1.2.4-20261110.091501-2.pom
~~~

The filename `1.2.4-20261110.091501-2` here is an **example of the timestamp + build number structure**, not a claim that this artifact/URL exists on the Internet. Maven Resolver uses snapshot metadata to determine which timestamped build corresponds to `1.2.4-SNAPSHOT`.

Conceptual formula:

~~~text
Directory path: groupPath/artifactId/1.2.4-SNAPSHOT/
Remote filename: artifactId-1.2.4-YYYYMMDD.HHMMSS-N.jar
~~~

Not every remote SNAPSHOT must produce just the two files shown in the tree above; a repository may hold multiple timestamped builds, classifiers, or checksums, and retention/cleanup policies vary by server.

### 7.3. SNAPSHOT installed locally by `mvn install`

If you change the project version to `1.2.4-SNAPSHOT` and run:

~~~bash
mvn clean install
~~~

the artifact **that you built and installed yourself** typically lands at a local path like:

~~~text
~/.m2/repository/com/example/training/repo-layout-demo/1.2.4-SNAPSHOT/repo-layout-demo-1.2.4-SNAPSHOT.jar
~~~

When Maven **downloads a timestamped snapshot from a remote**, a local repository may cache the full timestamped filename, such as `repo-layout-demo-1.2.4-20261110.091501-2.jar`. Therefore, do not infer that "every local SNAPSHOT always has a `-SNAPSHOT.jar` name" or "every snapshot file locally is always timestamped": the file origin and how the resolver caches it can differ.

**Especially remember:** `baseVersion` is used for the **version directory**; the filename can use the **resolved version** when it is a timestamped snapshot.

### 7.4. SNAPSHOT update policy

Whether Maven checks for a newer SNAPSHOT also depends on `updatePolicy`, metadata, cache, and CLI options—for instance, `-U` asks Maven to check for updates as appropriate. It **does not guarantee** that a repository without a new build will create one; do not treat `-U` as a deploy operation.

Conversely, a **release** like `1.2.3` is typically expected to be immutable. Putting two files with different contents under the same release coordinates across different repositories easily makes builds non-reproducible.

## 8. Metadata: information that helps Maven locate versions and SNAPSHOTs

A repository does not hold only JARs/POMs. Maven uses **repository metadata** to support discovery and resolution operations, usually under the name:

~~~text
maven-metadata.xml
~~~

In the local repository, metadata received from a remote can be stored with a repository ID suffix such as:

~~~text
maven-metadata-central.xml
~~~

And metadata created by local Maven install can be named:

~~~text
maven-metadata-local.xml
~~~

The exact filename and whether it exists depend on the metadata type, repository source, Maven version, and implementation. Not every artifact/version directory is required to have a metadata file.

### Three metadata levels

| Level | Relative location | Function |
| --- | --- | --- |
| **G level** | `groupPath/maven-metadata.xml` | Especially serves mapping Maven plugin prefixes to artifactIds in a plugin group. |
| **A/GA level** | `groupPath/artifactId/maven-metadata.xml` | Lists/provides information about the artifact's versions. |
| **V/GAV level** | `groupPath/artifactId/baseVersion/maven-metadata.xml` | On remote snapshot repositories: snapshot info and mapping to timestamped files. |

Remember: V-level metadata for timestamped SNAPSHOTs **is not a required file in every release directory**. G-level metadata **is not the same** as normal version metadata at the artifactId level.

### 8.1. ArtifactId-level metadata

At the path:

~~~text
com/example/training/repo-layout-demo/maven-metadata.xml
~~~

a remote repository might have **illustrative** content like:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<metadata>
    <groupId>com.example.training</groupId>
    <artifactId>repo-layout-demo</artifactId>
    <versioning>
        <latest>1.2.3</latest>
        <release>1.2.3</release>
        <versions>
            <version>1.2.2</version>
            <version>1.2.3</version>
        </versions>
        <lastUpdated>20261110110000</lastUpdated>
    </versioning>
</metadata>
~~~

This is **not an excerpt from a real repository** and the timestamp is only an example. `versions` tells Maven which versions the repository publishes; `latest`/`release` may appear according to how the repository maintains metadata; do not use them as a strategy replacing **pinning dependency versions** for reproducible builds.

Note: `maven-metadata.xml` at the artifactId level sits **beside the version directories**, not necessarily inside `1.2.3`.

### 8.2. SNAPSHOT version-level metadata

In a remote snapshot repository:

~~~text
com/example/training/repo-layout-demo/1.2.4-SNAPSHOT/maven-metadata.xml
~~~

It may have a representative structure:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<metadata>
    <groupId>com.example.training</groupId>
    <artifactId>repo-layout-demo</artifactId>
    <version>1.2.4-SNAPSHOT</version>
    <versioning>
        <snapshot>
            <timestamp>20261110.091501</timestamp>
            <buildNumber>2</buildNumber>
        </snapshot>
        <lastUpdated>20261110091501</lastUpdated>
        <snapshotVersions>
            <snapshotVersion>
                <extension>jar</extension>
                <value>1.2.4-20261110.091501-2</value>
                <updated>20261110091501</updated>
            </snapshotVersion>
            <snapshotVersion>
                <extension>pom</extension>
                <value>1.2.4-20261110.091501-2</value>
                <updated>20261110091501</updated>
            </snapshotVersion>
        </snapshotVersions>
    </versioning>
</metadata>
~~~

This is also **illustrative XML**; you are not required to create it manually. For artifacts with classifiers, metadata can include `classifier` to distinguish sources/Javadoc/supplementary outputs. Resolver uses this structure to pick the right timestamped file.

### 8.3. Metadata is not a POM descriptor

| File | Primary function |
| --- | --- |
| `repo-layout-demo-1.2.3.pom` | Describes the project and dependency/parent/BOM metadata associated with the published artifact. |
| `maven-metadata.xml` | Repository-level metadata: version list, snapshot mappings, or plugin prefixes depending on location. |
| `repo-layout-demo-1.2.3.jar` | Bytecode and resources of the primary JAR artifact. |
| `*.sha1`, `*.sha256`, `*.sha512` (if present) | Checksums for transfer/integrity verification per repository policy. |
| `*.asc` (if present) | Detached signatures for artifact/metadata files per the publishing system. |

Do not open metadata and conclude it holds the artifact's dependencies: **the POM is where the dependency model lives**. Conversely, a single version's POM is not a complete source of all versions available on a remote repository.

## 9. Auxiliary files in the local repository

When browsing `~/.m2/repository`, you may see files that do not match the `artifactId-version.jar` pattern:

~~~text
_remote.repositories
*.lastUpdated
resolver-status.properties
maven-metadata-local.xml
maven-metadata-<repo-id>.xml
~~~

These files can serve to:

- Track which repository an artifact came from.
- Record failed download/metadata lookups or update state.
- Store local metadata or metadata received from another repository.
- Help the resolver manage its cache.

These are **implementation details**, not user-declared GAV artifacts. Do not manually edit these files to "force Maven to see a JAR", and do not copy a folder from another machine expecting all tracking metadata to remain accurate.

If the cache has issues, prioritize:

1. Verifying the coordinates and repository path are correct.
2. Checking `settings.xml`, mirrors/proxies, and repository policies.
3. Testing Maven resolution with standard commands.
4. Performing targeted cleanup only after understanding the impact; avoid deleting all of `~/.m2/repository` on a machine used for multiple projects.

In newer Maven Resolver versions, the local repository can also support a **split local repository**. Therefore, knowing the `maven2` formula on remotes is essential, while directly accessing cached files is not a stable API for writing artifact management tools.

## 10. Hands-on Java 17 example: generating coordinates yourself and seeing where the JAR lands

We will create a standalone project **with no dependencies outside the JDK**. The Java code prints the GAV and repository path following the release formula; Maven builds the artifact and installs it into the local repository with `mvn install`.

Directory tree:

~~~text
repo-layout-demo/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── com/
                └── example/
                    └── training/
                        └── App.java
~~~

### 10.1. Complete POM

Create `repo-layout-demo/pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.training</groupId>
    <artifactId>repo-layout-demo</artifactId>
    <version>1.2.3</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-install-plugin</artifactId>
                <version>3.1.2</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

The POM targets Java release 17 and declares plugins with explicit versions to avoid relying on implicit Maven plugin version defaults. There is no `Main-Class` in the manifest yet, so the Java run command will use `-cp` and the class name.

### 10.2. Java program computing the path

Create `src/main/java/com/example/training/App.java`:

~~~java
package com.example.training;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        String groupId = "com.example.training";
        String artifactId = "repo-layout-demo";
        String version = "1.2.3";
        String extension = "jar";

        String groupPath = groupId.replace('.', '/');
        String fileName = artifactId + "-" + version + "." + extension;
        String relativePath =
                groupPath + "/" + artifactId + "/" + version + "/" + fileName;

        System.out.println("GAV: " + groupId + ":" + artifactId + ":" + version);
        System.out.println("Repository path: " + relativePath);
    }
}
~~~

This is valid Java 17 requiring no external libraries. It illustrates a **release JAR without a classifier** and does not attempt to build a full Maven Resolver: it does not handle timestamped SNAPSHOTs, custom type handlers, mirrors, constraints, or metadata lookup. `groupId`, `artifactId`, and `version` in the code are intentionally written to **match the example POM**; Maven does not automatically inject GAV values into program variables.

### 10.3. Build and run

From the directory containing `pom.xml`:

~~~bash
mvn --version
mvn clean package
java -cp target/repo-layout-demo-1.2.3.jar com.example.training.App
~~~

**Exact stdout of the final Java command:**

~~~text
GAV: com.example.training:repo-layout-demo:1.2.3
Repository path: com/example/training/repo-layout-demo/1.2.3/repo-layout-demo-1.2.3.jar
~~~

`mvn clean package` may print many Maven log lines; the two lines above are **only the Java program's stdout**, not the full terminal output of all three commands.

At this point, the JAR file is in:

~~~text
repo-layout-demo/target/repo-layout-demo-1.2.3.jar
~~~

If you have not run `mvn install`, **do not conclude** that the project's JAR has already been installed in the local repository. That is the next step.

### 10.4. Install the artifact into the local repository

Run:

~~~bash
mvn install
~~~

When successful, Maven installs the project's POM and JAR into the configured local repository. With a **standard local layout** and `~/.m2/repository` as root, the files have the path:

~~~text
~/.m2/repository/
└── com/
    └── example/
        └── training/
            └── repo-layout-demo/
                └── 1.2.3/
                    ├── repo-layout-demo-1.2.3.jar
                    └── repo-layout-demo-1.2.3.pom
~~~

Metadata files may appear in the artifactId directory or other levels; the tree shows only the two main files to compare against the formula.

**Bash (Linux/macOS), check existence:**

~~~bash
ls "$HOME/.m2/repository/com/example/training/repo-layout-demo/1.2.3/"
~~~

**PowerShell (Windows), check existence:**

~~~powershell
Get-ChildItem "$env:USERPROFILE\.m2\repository\com\example\training\repo-layout-demo\1.2.3"
~~~

The file inspection commands above are **only accurate if the local repository uses the default location**. If your machine sets a different `<localRepository>` or `maven.repo.local`, replace the root portion with the actual value.

To verify further, run Java from the JAR in the local repository:

**Bash:**

~~~bash
java -cp "$HOME/.m2/repository/com/example/training/repo-layout-demo/1.2.3/repo-layout-demo-1.2.3.jar" com.example.training.App
~~~

**PowerShell:**

~~~powershell
java -cp "$env:USERPROFILE\.m2\repository\com\example\training\repo-layout-demo\1.2.3\repo-layout-demo-1.2.3.jar" com.example.training.App
~~~

**The exact stdout remains:**

~~~text
GAV: com.example.training:repo-layout-demo:1.2.3
Repository path: com/example/training/repo-layout-demo/1.2.3/repo-layout-demo-1.2.3.jar
~~~

Running directly from the local repository here is **only for hands-on observation**. When writing real applications, deploy artifacts with a controlled launcher/classpath rather than making `~/.m2` paths a production requirement.

### 10.5. Inspect bytecode inside the JAR

Run:

~~~bash
jar tf target/repo-layout-demo-1.2.3.jar
~~~

In the entry list, you should see:

~~~text
com/example/training/App.class
~~~

The entry path **inside the JAR** is completely different from the path **to the JAR file in the repository**. These are two namespace layers:

~~~text
Repository path:
com/example/training/repo-layout-demo/1.2.3/repo-layout-demo-1.2.3.jar

JAR internal entry:
com/example/training/App.class
~~~

Do not confuse a class's Java package folder with the artifact's GAV path. The two paths may look similar because the project sets `groupId` to match the Java package, yet **there is no mandatory rule that they must be identical**.

## 11. Observing changes when changing version or packaging

### 11.1. Changing the release version

In the sample project, if you change:

~~~xml
<version>1.2.4</version>
~~~

and run `mvn clean install`, the new artifact will typically sit at:

~~~text
com/example/training/repo-layout-demo/1.2.4/repo-layout-demo-1.2.4.jar
~~~

**Note:** the Java program in section 10 currently hard-codes `1.2.3` for demonstration. If you only change the POM, Java stdout still prints `1.2.3`, because Maven does not automatically rewrite strings in Java source. To make stdout reflect the new version, update the code accordingly or design an intentional build metadata generation step. This helps avoid a common mistake: confusing an artifact's version with a value automatically available at application runtime.

Changing the version and rebuilding does not make Maven delete the old version directory in the local repository. The repository can keep both versions side by side.

### 11.2. Switching to SNAPSHOT

If you set `<version>1.2.4-SNAPSHOT</version>` and install locally with `mvn install`, the file can appear as:

~~~text
com/example/training/repo-layout-demo/1.2.4-SNAPSHOT/repo-layout-demo-1.2.4-SNAPSHOT.jar
~~~

If this artifact is deployed as a timestamped SNAPSHOT to a remote repository under an appropriate configuration, the remote filename can replace `SNAPSHOT` with a timestamp/build number. **Do not automatically assume** `mvn install` deploys to a remote; also do not run `mvn deploy` against a production repository during this practice exercise.

### 11.3. `pom` packaging differs from `jar`

If a project is a parent/aggregator:

~~~xml
<packaging>pom</packaging>
~~~

then the primary artifact is the POM descriptor. The repository path still follows GAV, but there need not be an application JAR of the same name.

Similarly, a `war` project typically has a WAR artifact; the path has the form `artifactId-version.war` if there is no classifier and standard layout is used. **The GAV directory portion keeps the same rule**, while the file type depends on packaging and the actual published artifact.

### 11.4. Additional classifiers

If a plugin is configured to attach a sources JAR carrying the `sources` classifier, the file accompanies the release version:

~~~text
com/example/training/repo-layout-demo/1.2.3/repo-layout-demo-1.2.3-sources.jar
~~~

This is **a secondary artifact** sharing the base GAV with an added classifier; `-sources` does not become a new directory level.

## 12. Fetching libraries with Maven instead of copying files manually

When you want Maven to download a published dependency, prefer declaring it in the POM:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
        <version>3.14.0</version>
    </dependency>
</dependencies>
~~~

Maven will use resolution rules, repositories/mirrors, cache, and artifact coordinates to locate the file. There is no need to manually create an `org/apache/commons` folder and copy the JAR into it.

A useful learning tool is Maven Dependency Plugin. Given a valid POM and an accessible repository:

~~~bash
mvn org.apache.maven.plugins:maven-dependency-plugin:3.7.1:get -Dartifact=org.apache.commons:commons-lang3:3.14.0
~~~

This command uses the `dependency:get` goal to resolve an artifact by coordinates. Do not infer that Maven will download **only a single file**: it may download the POM, dependencies, and required plugins depending on parameters/configuration. Afterwards, in a standard local repository you can observe the `org/apache/commons/commons-lang3/3.14.0/` tree.

**Note when running plugin goals directly:** a Maven plugin is itself an artifact in a repository, so it may have to be downloaded first. A plugin download error does not mean the application library's GAV is wrong.

### A local repository you control is a different case

If you need to install a **third-party JAR** that has not been published to any repository, Maven Install Plugin provides the `install:install-file` goal to install it with proper coordinates into the local repository. Do not manually copy JAR files into `~/.m2/repository` in place of Maven; manual copying can bypass the POM descriptor, metadata, and required tracking. Installing untrusted files from unclear sources also poses security risks.

## 13. Repository metadata and build reproducibility

The GAV path locates **a set of coordinates**, but is not enough to prove that artifact bytes are safe and identical across every repository.

For example, both repositories A and B have:

~~~text
com/example/training/repo-layout-demo/1.2.3/repo-layout-demo-1.2.3.jar
~~~

They **should** contain the same contents if they are the same published release. However, layout is not a cryptographic hash or signature mechanism. Two files can differ byte-for-byte in poorly governed repositories despite having the same GAV. That can make builds non-reproducible.

To manage this well:

- Do not replace an already published release artifact under the same version.
- Use a repository manager, upload permissions, and clear versioning policies.
- Verify checksums/signatures using supported tools and policies.
- Record the build's repository sources, dependency versions, and BOM/parent versions.
- Be especially careful with `-SNAPSHOT`, because SNAPSHOT builds can change over time.
- Avoid referencing a hypothetical release URL if the repository does not actually hold the artifact.

Repository layout defines **where Maven looks**; it does not prove the artifact has been published, is readable, or has not been altered.

## 14. Common mistakes

| Symptom | Common cause | How to handle |
| --- | --- | --- |
| Maven reports artifact not found even though you guessed the JAR name right | Configured repository lacks the artifact, wrong mirror/proxy, or incorrect version/classifier/type. | Check full coordinates, remote repositories, logs, and policies. |
| `target/*.jar` does not appear in the local repository after `mvn package` | `package` only produces build output; it does not `install`. | Use `mvn install` when local installation is needed. |
| Changed version but looking in the old version folder | Maven creates a new folder for the new version. | Check GAV in the effective POM and the corresponding version path. |
| Changed `groupId` and Maven cannot find the file at the old path | Dots in `groupId` map to multiple directory levels. | Recompute `groupPath`; do not reuse the old path. |
| Confused `artifactId` with the Java package | Java packages and Maven GAVs are two distinct namespaces. | Read POM elements instead of relying on `src/main/java` paths. |
| Looking for `-sources.jar` and not finding it | Sources artifact was never generated/attached/published. | Check the source plugin and publishing pipeline. |
| Looking for a `.test-jar` file | Maven dependency type `test-jar` usually maps to a `.jar` file with classifier `tests`. | Check the actual type/classifier mapping. |
| Searching for remote SNAPSHOT as `artifactId-version-SNAPSHOT.jar` and not finding it | Repository stores timestamped files; metadata indicates the effective version. | Read version-level `maven-metadata.xml`; let Maven Resolver choose automatically. |
| Confusing artifact-level and snapshot-level metadata | Files share the same name but sit at different levels. | Identify `GA` vs `GAV/baseVersion` before reading. |
| Seeing `maven-metadata.xml` without a JAR | Metadata can list versions without proving the current file is downloadable. | Check exact coordinates, extension, classifier, and remote policy. |
| `.lastUpdated` appears | Cache/resolver recorded information about a lookup/download attempt, possibly a prior failure. | Inspect logs and repo configuration; do not edit cache files manually. |
| HTTP 401/403 | Missing credentials or repository access permissions. | Configure server ID/credentials in settings per admin guidelines. |
| HTTP 404 | Wrong GAV, nonexistent version, repository lacks it, or different path/classifier. | Check repository root, GAV, and metadata. |
| Java `ClassNotFoundException` even though the JAR is in the repository | The JVM launcher does not automatically read the Maven local repository. | Build a runtime classpath or use an appropriate launcher/packaging. |
| Same GAV yet different contents across machines | Artifact was replaced, SNAPSHOT changed, or different repo/mirror sources. | Check sources, checksums, cache, and release policy. |
| Offline build fails | Required artifact, plugin, or POM is not yet in the appropriate cache. | Build online in a controlled way first; `-o` does not supply missing files. |

### Do not equate a 404 error with "Maven missed a slash"

When Maven reports an artifact could not be found, computing the layout path is a good diagnostic step, but there are many other causes: the repository is blocked, a mirror uses a different URL, credentials are missing, release/snapshot version policy disallows it, metadata is stale, or it has not been published. Never start by manually creating folders inside the local repository.

## 15. Diagnostic workflow for an undownloadable coordinate

When encountering a resolution failure, proceed in order:

1. **Read the exact GAV** from dependency/plugin/POM, including `type`, `classifier`, and scope if any.
2. **Check the effective version**: parent, `dependencyManagement`, profiles, and BOMs can determine the final version.
3. **Compute the relative path** using the maven2 formula, noting SNAPSHOT `baseVersion`.
4. **Check the logical repository**: `repositories` and `pluginRepositories` can differ; Maven plugins do not necessarily use the same repository group as dependencies.
5. **Check mirrors and settings**: Maven may be accessing a private repository manager instead of the Central URL.
6. **Read the resolution logs**: what URL, authentication status, transfer, or metadata lookup does Maven report?
7. **Check the local repository under current configuration**; having a file on disk does not guarantee the resolver treats it as usable if separate tracking/metadata exists.
8. **Verify the artifact is actually published** and that the version/classifier/extension exists at the source.
9. **Check network, proxy, credentials, and snapshot/release policies** as needed.
10. **Re-run resolution after fixing the root cause**, without overwriting cache files and without running production upload commands during practice.

Useful commands:

~~~bash
mvn --version
mvn help:effective-pom -Doutput=effective-pom.xml
mvn dependency:tree
mvn -X dependency:tree
~~~

`-X` produces debug logs that may contain internal paths, repository addresses, and sensitive configuration. Share only reviewed excerpts. `help:effective-pom`/`dependency:tree` may need to download the Help/Dependency Plugins if not yet cached, so errors when invoking these goals can also stem from repository/network setup itself.

## 16. Practice exercises and verification answers

### Exercise A — Compute paths manually

For the following coordinates, write the **relative path to the target file**:

| GAV and file type | Expected path |
| --- | --- |
| `com.acme:billing-core:2.0.1`, JAR | `com/acme/billing-core/2.0.1/billing-core-2.0.1.jar` |
| `org.example.tools:build-utils:4.7`, POM | `org/example/tools/build-utils/4.7/build-utils-4.7.pom` |
| `com.acme:billing-core:2.0.1`, sources JAR | `com/acme/billing-core/2.0.1/billing-core-2.0.1-sources.jar` |
| `com.acme:billing-core:2.0.1`, WAR | `com/acme/billing-core/2.0.1/billing-core-2.0.1.war` |

This is a **coordinate mapping exercise**, not a claim that these illustrative GAVs exist or simultaneously provide both WAR and JAR.

### Exercise B — Build, install, and compare two locations

1. Create the Java 17 project `repo-layout-demo` as in section 10.
2. Run `mvn clean package`; inspect the JAR under `target`.
3. Run `java -cp target/repo-layout-demo-1.2.3.jar com.example.training.App` and verify the **exact two lines of stdout**.
4. Run `mvn install`; check the project's JAR/POM files under your active local repository.
5. Compare the path in `target` with `com/example/training/repo-layout-demo/1.2.3/...`.
6. Explain why `com/example/training` folders are created from `groupId`, yet entries inside the JAR are still determined by the Java package.
7. Use `jar tf` to view `App.class` inside the JAR; distinguish the internal JAR path from the GAV path.
8. Change the version in the POM to `1.2.4` on your **practice copy**, re-run build/install, and observe the new version folder. Explain why the Java code still prints `1.2.3` if you haven't changed the hard-coded string in the class.

### Exercise C — Understand metadata and SNAPSHOTs

1. For `1.2.4-SNAPSHOT`, write the exact **`baseVersion` directory**.
2. Explain why timestamped files can live inside the `1.2.4-SNAPSHOT` directory.
3. Distinguish `maven-metadata.xml` at the `artifactId` level from the snapshot `version` level.
4. Explain why you should not manually edit `maven-metadata-local.xml` or `_remote.repositories`.
5. State the conditions for a `-sources.jar` artifact to exist, and why not every artifact has a sources JAR.

### Self-assessment questions

- Are dots replaced with slashes only in `groupId`, or also in `artifactId`?
- Do a release's `version` and `baseVersion` differ?
- Does a JAR just built under `target` automatically appear in the local repository after `mvn package`?
- Where does `mvn install` place artifacts? What does `mvn deploy` do differently?
- Is `sources` a classifier or a version?
- Does `type=test-jar` mean the file extension is `.test-jar`?
- Why might you see `maven-metadata.xml` outside a version directory?
- When the local cache holds a library, does the JVM automatically add that library to the classpath?
- Why does having the same GAV not prove two repositories definitely hold byte-identical files?

## 17. Summary

**The core rule of Maven repository layout is:**

~~~text
dotted groupId → nested directories
artifactId → artifact directory
baseVersion → version directory
artifactId-version[-classifier].extension → artifact file
~~~

For a release JAR without a classifier, concatenation is direct. For timestamped snapshots, **the directory keeps `-SNAPSHOT`**, while the filename can carry a timestamp/build number governed by metadata. Files such as `.pom`, `-sources.jar`, `maven-metadata.xml`, and checksums play **distinct roles** within the same repository tree.

**Distinguish the three locations:** `target/` is the project's build output; the local repository is the cache plus the destination for `mvn install`; a remote repository is the network source/receiver for artifacts. When fetching a library, let **Maven Resolver and the repository manager** handle resolution rather than copying files into the repository manually.

## Official documentation

- Apache Maven — Repository Layout: https://maven.apache.org/repositories/layout.html
- Apache Maven — Maven Artifacts: https://maven.apache.org/repositories/artifacts.html
- Apache Maven — Maven Metadata: https://maven.apache.org/repositories/metadata.html
- Apache Maven — Maven Local Repositories: https://maven.apache.org/repositories/local.html
- Apache Maven — Configuring Maven / Local Repository: https://maven.apache.org/guides/mini/guide-configuring-maven.html
- Maven Dependency Plugin — Get: https://maven.apache.org/plugins/maven-dependency-plugin/get-mojo.html
- Maven Install Plugin — Usage: https://maven.apache.org/plugins/maven-install-plugin/usage.html
