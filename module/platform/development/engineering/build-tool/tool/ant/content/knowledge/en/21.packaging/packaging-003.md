# Merging or Updating a Manifest with the `manifest` Task

The manifest is a metadata file inside a JAR package, typically at `META-INF/MANIFEST.MF`. It describes information about the JAR such as the manifest version, main launch class, runtime classpath, product version, vendor, or per-package metadata. Apache Ant provides the `<manifest>` task to create, merge, or update a standalone manifest; packaging tasks such as `<jar>` also support a nested `<manifest>` element to write metadata directly into the JAR.

When a build needs to maintain an existing manifest, the `manifest` task lets you add or modify attributes without manually reading and rewriting the entire file via scripts. The `update` mode preserves existing entries and updates declared ones; the `replace` mode generates new content from the current configuration. Understanding both modes helps avoid accidentally erasing metadata relied upon by release tools or the application.

## 1. The Manifest Inside a JAR Package

A manifest is a text file in Java Manifest format. Inside a JAR, the standard location is:

```text
META-INF/MANIFEST.MF
```

A manifest consists of headers in `Name: Value` format, grouped into a main section with optional per-entry sections inside the JAR.

Simple example:

```text
Manifest-Version: 1.0
Main-Class: com.example.app.Main
Implementation-Title: Inventory Application
Implementation-Version: 2.4.0
```

Common headers:

| Header | Purpose |
|---|---|
| `Manifest-Version` | Manifest format version; usually `1.0` |
| `Main-Class` | Fully qualified name of the class with `public static void main(String[] args)` to run the JAR via `java -jar` |
| `Class-Path` | List of relative URLs/paths to dependent libraries used by the launcher when running the JAR |
| `Implementation-Title` | Name of the packaged product or component |
| `Implementation-Version` | Implementation version of the product |
| `Implementation-Vendor` | Vendor or publishing organization |
| `Specification-Title` | Name of the specification to which the package or product conforms |
| `Specification-Version` | Specification version |
| `Created-By` | Tool or environment that created the manifest; Ant/JDK may add this automatically depending on packaging |

Header names are case-insensitive according to the manifest format, though standard capitalization should be maintained for readability and tool compatibility. Values follow a colon and a single space.

### 1.1. Main Section and Named Sections

The main section appears at the top of the manifest. Headers such as `Manifest-Version`, `Main-Class`, and `Class-Path` normally belong here.

After the main section, a manifest may contain individual sections. Each section begins with a `Name` header identifying an entry or path in the JAR, followed by headers applying to that entry.

Example:

```text
Manifest-Version: 1.0
Main-Class: com.example.app.Main

Name: com/example/app/
Specification-Title: Inventory API
Specification-Version: 2.0
```

In this example, `Main-Class` belongs to the main section; `Specification-Title` and `Specification-Version` belong to the section for package `com/example/app/`.

In Ant, a named section is represented by `<section name="...">` with nested `<attribute>` elements inside.

## 2. Creating a Manifest with the `manifest` Task

The `<manifest>` task creates a manifest file at the path specified by the `file` attribute. Headers are declared using nested `<attribute>` elements, while per-entry metadata is declared with `<section>`.

Example creating a manifest for an application:

```xml
<target name="create-manifest">
    <manifest file="build/MANIFEST.MF" mode="replace">
        <attribute name="Manifest-Version" value="1.0"/>
        <attribute name="Main-Class" value="com.example.app.Main"/>
        <attribute name="Implementation-Title" value="Inventory Application"/>
        <attribute name="Implementation-Version" value="2.4.0"/>
        <attribute name="Implementation-Vendor" value="Example Company"/>

        <section name="com/example/app/">
            <attribute name="Specification-Title" value="Inventory API"/>
            <attribute name="Specification-Version" value="2.0"/>
        </section>
    </manifest>
</target>
```

When the target runs, Ant writes the manifest to `build/MANIFEST.MF`. Direct `<attribute>` elements belong to the main section. Attributes inside `<section>` belong to that section.

The `file` attribute specifies the path of the manifest file to create or update. Intermediate files should be placed under the build directory so they can be regenerated from configuration and deleted by the `clean` target.

### 2.1. The `mode` Attribute

The `manifest` task supports two primary modes:

| `mode` | Behavior |
|---|---|
| `update` | Merges declared headers and sections with existing manifest contents; redeclared headers receive updated values, while other entries are retained |
| `replace` | Replaces target manifest contents with the content described in the task; old entries not redeclared are removed |

If `mode` is omitted, the task uses update mode by default. Even so, specify `mode` explicitly in the build file whenever manifest writing behavior affects the release pipeline.

Choose `update` when a manifest is shared across multiple steps and each step adds only one group of metadata. Choose `replace` when the build wants to generate a clean manifest from a controlled configuration source without keeping stale headers.

### 2.2. Updating an Existing Header

Suppose the current manifest contains:

```text
Manifest-Version: 1.0
Main-Class: com.example.legacy.Main
Implementation-Version: 1.0.0
```

The following task updates the main class and version:

```xml
<manifest file="build/MANIFEST.MF" mode="update">
    <attribute name="Main-Class" value="com.example.app.Main"/>
    <attribute name="Implementation-Version" value="2.4.0"/>
</manifest>
```

After updating, the manifest preserves `Manifest-Version` and replaces `Main-Class` and `Implementation-Version` with the new values. Other headers not mentioned in the task are retained in update mode.

If the same configuration is run with `mode="replace"`, only the entries generated by the task remain in the new manifest (along with default headers Ant inserts per its rules). Therefore, do not use `replace` just to change one value if you need to keep other metadata.

### 2.3. Adding a New Section

You can add a section for a specific package or entry:

```xml
<manifest file="build/MANIFEST.MF" mode="update">
    <section name="com/example/model/">
        <attribute name="Specification-Title" value="Domain Model API"/>
        <attribute name="Specification-Version" value="3.1"/>
    </section>
</manifest>
```

If the section already exists, declared headers can be updated within that section; other headers are preserved according to manifest merge rules. If the section does not yet exist, Ant appends a new section.

Section names must match the entry name or path to which the metadata applies. For Java packages, names typically use `/` and end with a trailing `/`, such as `com/example/model/`.

## 3. Merging an Existing Manifest with New Metadata

A project may maintain a base manifest in source control and supplement it with version or build information at packaging time. The `manifest` task lets you specify an existing file via the `file` attribute and then declare headers to add or update.

Example base file `src/main/manifest/MANIFEST.MF`:

```text
Manifest-Version: 1.0
Main-Class: com.example.app.Main
Implementation-Title: Inventory Application
```

The following target reads that file and updates the build version:

```xml
<property name="app.version" value="2.4.0"/>
<property name="build.vendor" value="Example Company"/>

<target name="prepare-manifest">
    <manifest file="build/MANIFEST.MF" mode="update">
        <attribute name="Implementation-Version" value="${app.version}"/>
        <attribute name="Implementation-Vendor" value="${build.vendor}"/>
    </manifest>
</target>
```

To merge a base manifest into a target file, use the `manifest` task with `file` pointing to the file to be created/updated, and `<manifest>` can receive data from an existing manifest file per Ant task configuration. A clear, controllable pattern is to copy the base manifest into a working file first and update that copy; if you want to keep the source manifest immutable, copy it into the build directory before invoking the task.

Example preserving the original source manifest:

```xml
<target name="prepare-manifest">
    <mkdir dir="build"/>
    <copy file="src/main/manifest/MANIFEST.MF"
          tofile="build/MANIFEST.MF"/>

    <manifest file="build/MANIFEST.MF" mode="update">
        <attribute name="Implementation-Version" value="${app.version}"/>
        <attribute name="Implementation-Vendor" value="${build.vendor}"/>
    </manifest>
</target>
```

This creates a working copy in `build/` and then adds build-managed headers. Each time the target runs, if it copies the original file again before updating, values from previous builds will not linger unintentionally.

## 4. Updating the Manifest Directly During JAR Packaging

If a manifest is only needed for one specific JAR, creating an intermediate manifest file is often unnecessary. The `<jar>` task supports a nested `<manifest>` to declare headers directly:

```xml
<target name="package">
    <jar destfile="build/dist/inventory.jar"
         basedir="build/classes">
        <manifest>
            <attribute name="Main-Class" value="com.example.app.Main"/>
            <attribute name="Implementation-Title" value="Inventory Application"/>
            <attribute name="Implementation-Version" value="2.4.0"/>
        </manifest>
    </jar>
</target>
```

Ant creates `META-INF/MANIFEST.MF` inside the JAR and writes the declared attributes. `Manifest-Version` is normally added by Ant if missing. Nesting is suitable when metadata is used by a single artifact and does not need to be shared as a standalone file.

### 4.1. Using an External Manifest File with the `jar` Task

If you have already created or updated a manifest with the `manifest` task, pass that file to `<jar>` via the `manifest` attribute:

```xml
<target name="package" depends="prepare-manifest">
    <jar destfile="build/dist/inventory.jar"
         basedir="build/classes"
         manifest="build/MANIFEST.MF"/>
</target>
```

The `<jar>` task reads the prepared manifest and places it at the standard location inside the archive. This is useful when the same manifest needs to be inspected, reused, or passed across multiple packaging steps.

### 4.2. Combining an External Manifest and a Nested Manifest

The `<jar>` task can accept both an external manifest file and additional attributes via a nested `<manifest>`. This lets you use a base file and supplement metadata specific to the current artifact:

```xml
<jar destfile="build/dist/inventory-cli.jar"
     basedir="build/classes"
     manifest="build/MANIFEST.MF">
    <manifest>
        <attribute name="Main-Class" value="com.example.cli.Main"/>
        <attribute name="Implementation-Title" value="Inventory CLI"/>
    </manifest>
</jar>
```

When the same header appears in multiple sources, the final value depends on Ant's merge rules and manifest processing order. To avoid confusing configurations, specify each header in only one place unless an override is truly intended. When you need exact control over the result, build the final manifest with the `manifest` task and pass a single file into `<jar>`.

## 5. Using `Main-Class` to Create an Executable JAR

The `Main-Class` header identifies the Java class whose `main` method the Java launcher invokes when running:

```bash
java -jar build/dist/inventory.jar
```

Build file example:

```xml
<jar destfile="build/dist/inventory.jar"
     basedir="build/classes">
    <manifest>
        <attribute name="Main-Class" value="com.example.app.Main"/>
    </manifest>
</jar>
```

The `Main-Class` value is the fully qualified class name, including package, using dots to separate package segments and class name. Do not append `.class` and do not write paths like `com/example/app/Main.class`.

That class must exist inside the JAR or on the runtime classpath searchable by the launcher. If the class is missing or misspelled, `java -jar` reports that the main class could not be found or fails to start.

## 6. Declaring Runtime Libraries with `Class-Path`

An executable JAR may require external dependent libraries. The `Class-Path` header declares a list of relative URLs pointing to those libraries.

Example distribution structure:

```text
dist/
├── inventory.jar
└── lib/
    ├── commons-lang3-3.14.0.jar
    └── slf4j-api-2.0.12.jar
```

Manifest of `inventory.jar`:

```text
Manifest-Version: 1.0
Main-Class: com.example.app.Main
Class-Path: lib/commons-lang3-3.14.0.jar lib/slf4j-api-2.0.12.jar
```

Declaration in Ant:

```xml
<jar destfile="build/dist/inventory.jar"
     basedir="build/classes">
    <manifest>
        <attribute name="Main-Class" value="com.example.app.Main"/>
        <attribute name="Class-Path"
                   value="lib/commons-lang3-3.14.0.jar lib/slf4j-api-2.0.12.jar"/>
    </manifest>
</jar>
```

Entries in `Class-Path` are separated by spaces, not by `:` or `;` as on a command-line classpath. Paths are resolved relative to the location of the JAR containing the manifest. Thus, if the JAR resides in `dist/`, `lib/example.jar` points to `dist/lib/example.jar`.

Do not record absolute paths from a developer machine in `Class-Path`, because the JAR will fail on other machines with different directory layouts. Design a consistent distribution layout and relative values.

### 6.1. Do Not Confuse `Class-Path` with the Compile Classpath

The `Class-Path` header in the manifest serves library lookup when running an executable JAR. It does not replace the nested `<classpath>` of `<javac>` in the build file.

A build typically maintains two separate configurations:

- Compile classpath: libraries needed by the compiler, passed via `<javac><classpath>`.
- Runtime classpath: libraries needed when running the application, provided via manifest `Class-Path`, packaged with the distribution, or supplied by a launch script.

Not every compile-time library needs to appear in the runtime manifest. Include only dependencies required when the application runs.

## 7. Updating the Manifest by Build Version

Manifest values often change by version, build number, commit, or release environment. Parameterize them as Ant properties to avoid manual edits for every release.

```xml
<property name="app.name" value="inventory"/>
<property name="app.version" value="2.4.0"/>
<property name="app.vendor" value="Example Company"/>

<target name="prepare-manifest">
    <manifest file="build/MANIFEST.MF" mode="replace">
        <attribute name="Manifest-Version" value="1.0"/>
        <attribute name="Main-Class" value="com.example.app.Main"/>
        <attribute name="Implementation-Title" value="${app.name}"/>
        <attribute name="Implementation-Version" value="${app.version}"/>
        <attribute name="Implementation-Vendor" value="${app.vendor}"/>
        <attribute name="Build-Profile" value="${build.profile}"/>
    </manifest>
</target>
```

`build.profile` must be declared or passed on the command line before the target executes. Example:

```bash
ant -Dapp.version=2.4.1 -Dbuild.profile=release package
```

Ant properties follow the "first definition wins" rule. While `-D` arguments take precedence as user properties, a property set earlier from another source can affect expanded values. Organize input properties consistently and avoid redeclaring the same name expecting it to overwrite.

Do not place passwords, tokens, private keys, or credentials into the manifest. The manifest lives inside the JAR and is typically distributed publicly with the artifact.

## 8. Adding Package-Level Metadata Using Sections

A manifest can contain per-package metadata instead of placing every header in the main section:

```xml
<manifest file="build/MANIFEST.MF" mode="replace">
    <attribute name="Manifest-Version" value="1.0"/>
    <attribute name="Main-Class" value="com.example.app.Main"/>

    <section name="com/example/api/">
        <attribute name="Specification-Title" value="Inventory Public API"/>
        <attribute name="Specification-Version" value="2.0"/>
        <attribute name="Specification-Vendor" value="Example Company"/>
    </section>

    <section name="com/example/internal/">
        <attribute name="Implementation-Title" value="Inventory Internal Components"/>
        <attribute name="Implementation-Version" value="2.4.0"/>
    </section>
</manifest>
```

Headers in a section apply to the entry named in the section's `Name` header. This is useful when a JAR contains multiple packages with different specification or implementation metadata.

Do not place `Main-Class` inside a package section if the intent is to declare the entry-point class for the whole JAR. Launch headers must reside in the main section.

## 9. Merging Manifests from Dependent JARs

When creating a combined JAR from multiple input JARs, each JAR may carry its own manifest. The `<jar>` task provides the `filesetmanifest` attribute to control how manifests from JARs in nested filesets are handled.

Commonly used values:

| Value | Behavior |
|---|---|
| `skip` | Ignores manifests of JARs included via filesets; this is the normal default |
| `merge` | Merges manifests from input JARs into the resulting JAR's manifest, including main attributes per merge rules |
| `mergewithoutmain` | Merges sections of input manifests while ignoring their main sections |

Example:

```xml
<jar destfile="build/dist/combined.jar"
     filesetmanifest="mergewithoutmain">
    <fileset dir="build/classes">
        <include name="**/*"/>
    </fileset>
    <zipfileset src="lib/module-a.jar"/>
    <zipfileset src="lib/module-b.jar"/>

    <manifest>
        <attribute name="Main-Class" value="com.example.app.Main"/>
        <attribute name="Implementation-Version" value="2.4.0"/>
    </manifest>
</jar>
```

This example illustrates pulling contents from multiple archives. When merging manifests from dependencies, inspect headers that could conflict or become inappropriate for the combined JAR, such as `Main-Class`, `Class-Path`, `Signature-Version`, or metadata specific to the original artifacts.

In particular, do not blindly copy signature files such as `.SF`, `.RSA`, `.DSA`, or `.EC` from dependent JARs into a modified JAR. The original archive signatures no longer validate the integrity of the combined JAR. If producing a new archive, define an appropriate re-signing step after packaging completes.

## 10. Manifest Formatting Rules to Note

A manifest is not a standard properties file. It has strict rules regarding headers, sections, blank lines, and line wrapping.

### 10.1. Headers and Separators

Each header takes the form:

```text
Header-Name: Header value
```

Header names cannot contain colons. Values follow a colon and a single space. Do not wrap values in quotes unless quotes are actually part of the intended data.

### 10.2. Line Length Limits

The manifest specification enforces a byte-based line length limit; long lines are split across multiple physical lines, with each continuation line starting with a single space. Ant handles manifest formatting via its tasks, so declare full values inside `<attribute>` rather than breaking lines manually.

When parsing manifests with other tools, understand continuation-line rules to reassemble header values properly. Do not treat a leading space on the next line as the start of a new header name.

### 10.3. Blank Lines Separating Sections

The main section and named sections are separated by blank lines. A section uses a `Name` header to indicate its target entry. When using `<section>` in Ant, the task generates the required structure automatically.

### 10.4. Encoding

Modern manifests use UTF-8 under the JAR specification. When reading a manifest produced by older tools or a different encoding, check the encoding attributes offered by Ant tasks and ensure data is converted properly. Avoid storing non-ASCII characters in an encoding that mismatches how tools read the manifest.

## 11. Creating a JAR and Updating the Manifest in One Workflow

The following example shows how to generate a standalone manifest and then use it to package a JAR:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="manifest-demo" default="package" basedir=".">

    <property name="build.dir" location="${basedir}/build"/>
    <property name="classes.dir" location="${build.dir}/classes"/>
    <property name="dist.dir" location="${build.dir}/dist"/>
    <property name="manifest.file" location="${build.dir}/MANIFEST.MF"/>
    <property name="app.version" value="2.4.0"/>

    <target name="prepare-manifest">
        <mkdir dir="${build.dir}"/>
        <manifest file="${manifest.file}" mode="replace">
            <attribute name="Manifest-Version" value="1.0"/>
            <attribute name="Main-Class" value="com.example.app.Main"/>
            <attribute name="Implementation-Title" value="Inventory Application"/>
            <attribute name="Implementation-Version" value="${app.version}"/>
            <attribute name="Implementation-Vendor" value="Example Company"/>
            <section name="com/example/api/">
                <attribute name="Specification-Version" value="2.0"/>
            </section>
        </manifest>
    </target>

    <target name="package" depends="prepare-manifest">
        <mkdir dir="${dist.dir}"/>
        <jar destfile="${dist.dir}/inventory.jar"
             basedir="${classes.dir}"
             manifest="${manifest.file}"/>
    </target>

    <target name="clean">
        <delete dir="${build.dir}" quiet="true"/>
    </target>

</project>
```

The `prepare-manifest` target generates a fresh manifest from the current configuration. The `package` target depends on it and passes the manifest file to `<jar>`. The `classes.dir` directory must contain the compiled classes, including `com/example/app/Main.class`; this example focuses on the manifest and packaging steps and omits the compile target.

If you want to preserve a base manifest tracked in source control, copy that file into `${build.dir}` first and then invoke `<manifest mode="update">` to supplement build values. If you want the release manifest generated entirely from build configuration, use `mode="replace"` as shown.

## 12. Inspecting the Manifest After Packaging

After building the JAR, you can inspect manifest contents using the JDK `jar` command:

```bash
jar --list --file build/dist/inventory.jar
```

This lists entries, which should include `META-INF/MANIFEST.MF`. To read the manifest, you can use `unzip`:

```bash
unzip -p build/dist/inventory.jar META-INF/MANIFEST.MF
```

Or use another appropriate JDK/ZIP tool on your OS. Verify the critical points:

- Does `Main-Class` have the exact fully qualified name, and is that class in the JAR?
- Does `Class-Path` point to the right libraries in the distribution structure?
- Does `Implementation-Version` match the release version?
- Do sections have `Name` headers pointing to valid entries?
- Were any required existing headers lost due to using `replace`?
- Was any unintended metadata merged from dependent JARs?

If the JAR is executable, test running it:

```bash
java -jar build/dist/inventory.jar
```

This confirms the launcher locates `Main-Class` and the JVM can launch that class. If the application expects arguments, pass them after the JAR name; if it requires external libraries, check `Class-Path` and the release directory layout.

## 13. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Existing manifest lost headers | Used `mode="replace"` when intending to update only a few values | Use `mode="update"` or declare all headers to keep |
| Old headers remain after task runs | Used `mode="update"`, which retains unmodified entries | Use `replace` to create a completely clean manifest |
| JAR fails to run with `java -jar` | Missing `Main-Class`, wrong class name, or class missing from archive | Check main class, package, and JAR contents |
| Runtime libraries not found | Wrong `Class-Path`, absolute path used, or library not at expected relative location | Use URLs/paths relative to the JAR and keep a consistent distribution layout |
| Header appears twice or has unexpected value | Same header declared in manifest file, nested manifest, or multiple input manifests | Designate one authoritative source per header and inspect merge output |
| Package metadata not applied | Section name does not match entry path, or header placed in main section instead of section | Check `<section name="...">` and header placement |
| Corrupted manifest lines when written manually | Violated continuation-line or section-separation rules | Use the `manifest` task or manifest API instead of concatenating text |
| Dependency manifest breaks combined JAR | `filesetmanifest` merged incompatible main attributes | Consider `mergewithoutmain` or `skip`, then declare target manifest explicitly |
| Combined JAR loses valid signature | Modified contents while retaining signature files from original archives | Strip old signatures and re-sign the final archive per release policy |
| Manifest changed but JAR did not reflect expected changes | Packaging task did not use updated manifest file or target dependency order is wrong | Set `depends` in the right order and pass `manifest` file to `<jar>` |

## 14. Checklist for Using the `manifest` Task

- [ ] Determined whether the manifest needs to be created standalone or only declared inline in `<jar>`.
- [ ] Selected `mode="update"` when existing metadata must be preserved.
- [ ] Selected `mode="replace"` when generating a new manifest from complete configuration.
- [ ] Placed JAR-wide headers in the main section.
- [ ] Placed package- or entry-specific metadata in an appropriate `<section>`.
- [ ] Verified `Main-Class` is the fully qualified name of a class with a `main` method present in the JAR.
- [ ] Verified `Class-Path` contains only needed runtime libraries using relative paths matching the distribution layout.
- [ ] Placed intermediate manifest files in the build output area so they can be regenerated.
- [ ] Made the packaging target depend on the manifest-preparation target.
- [ ] Explicitly decided how manifests from input JARs are handled via `filesetmanifest`.
- [ ] Removed old signature files when modifying the contents of signed archives.
- [ ] Opened the manifest inside the JAR to verify final headers and sections.
- [ ] Excluded secrets or credentials from published manifests.

The `manifest` task enables structured management of JAR metadata: `update` to supplement or modify parts, `replace` to regenerate entirely, `<attribute>` to declare headers, and `<section>` to attach per-entry metadata. Combined with `<jar>`'s `manifest` attribute or nested `<manifest>`, you can produce artifacts with clear launch and version information while controlling what metadata is retained during packaging.

References: [Apache Ant Manual — Manifest Task](https://ant.apache.org/manual/Tasks/manifest.html), [Apache Ant Manual — JAR Task](https://ant.apache.org/manual/Tasks/jar.html), and [JAR File Specification — Manifest](https://docs.oracle.com/en/java/javase/21/docs/specs/jar/jar.html#the-manifest).