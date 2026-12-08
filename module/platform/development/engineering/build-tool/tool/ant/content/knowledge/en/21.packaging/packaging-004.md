# Controlling Duplicates, Updates, and Input Contents of a JAR

Apache Ant uses the **jar** task to package compiled classes, resources, and metadata into a JAR file. A JAR can pull data from multiple directories or different archives. Therefore, build file authors need to control three things: which resources are included, what happens when multiple sources share the same path inside the JAR, and how to handle cases where the target JAR file already exists.

Three important attributes of the Jar task are:

- **duplicate** determines how to handle cases where multiple sources produce an entry with the same name in the archive.
- **update** determines how Ant updates an existing archive.
- **includes/excludes**, FileSet, ZipFileSet, and resource collections determine input contents and the path of each entry.

Without explicit configuration, a JAR can end up containing duplicate entries, leftover stale classes or resources, or unwanted files inside the artifact. This guide explains how to control those cases in a repeatable build workflow.

## 1. A JAR Is an Archive of Path-Based Entries

JAR is based on the ZIP format. Inside a JAR, each file is stored as an entry with a relative path, for example:

~~~text
inventory.jar
├── META-INF/
│   └── MANIFEST.MF
├── com/
│   └── example/
│       ├── App.class
│       └── service/
│           └── InventoryService.class
└── config/
    └── application.properties
~~~

Entry paths matter because Java locates classes by their fully qualified names. For instance, the class **com.example.App** must appear in the JAR at:

~~~text
com/example/App.class
~~~

Similarly, resources can be read by relative paths such as **config/application.properties**.

The **jar** task creates an archive from selected files and directories:

~~~xml
<jar destfile="build/inventory.jar"
     basedir="build/classes"/>
~~~

**destfile** is the output JAR. **basedir** is the root directory of input data; relative paths beneath this directory are preserved as entry paths in the JAR.

If `build/classes` contains **com/example/App.class**, the entry in the JAR is **com/example/App.class**, not **build/classes/com/example/App.class**.

If no manifest is declared, Ant provides a simple default manifest. You can declare a custom manifest to set `Main-Class`, application version, and other metadata.

## 2. Controlling Input Contents with `include` and `exclude`

When using the **basedir** attribute, Jar creates an implicit FileSet. You can restrict contents using **includes**, **excludes**, **includesfile**, **excludesfile**, or nested **include** and **exclude** elements.

For example, packaging only application classes while excluding test classes:

~~~xml
<jar destfile="build/inventory.jar"
     basedir="build/classes"
     includes="**/*.class"
     excludes="**/*Test.class"/>
~~~

A more readable style when multiple rules apply:

~~~xml
<jar destfile="build/inventory.jar"
     basedir="build/classes">
    <include name="com/example/**"/>
    <exclude name="**/*Test.class"/>
    <exclude name="**/internal/debug/**"/>
</jar>
~~~

Patterns are matched against relative paths from the root directory. Paths matching `include` are selected; paths matching `exclude` are removed from the input set.

If `include` is omitted, by default all matching files within the FileSet scope may be selected. Thus, for build directories that also hold test classes, logs, or temporary files, declare packaging scope explicitly.

### Selecting Multiple Input Types

An application typically needs both classes and resources. Multiple FileSets can be added to the same JAR:

~~~xml
<jar destfile="build/inventory.jar">
    <fileset dir="build/classes">
        <include name="**/*.class"/>
        <exclude name="**/*Test.class"/>
    </fileset>

    <fileset dir="src/main/resources">
        <include name="**/*"/>
        <exclude name="local/**"/>
    </fileset>
</jar>
~~~

Ant preserves the relative paths of each FileSet. For example, **build/classes/com/example/App.class** and **src/main/resources/config/app.properties** become:

~~~text
com/example/App.class
config/app.properties
~~~

FileSets merge multiple directory trees into a single entry tree. Consequently, two different FileSets can produce the exact same path inside the JAR. This leads to the duplicate issue explained below.

### Default Excludes

The Jar task supports **defaultexcludes**, which defaults to **yes**. Default exclusion patterns skip common metadata or version-control files such as CVS directories, `.git`, and temporary files belonging to Ant's default exclude list.

Do not rely solely on default excludes to control release contents. If your project contains local config files, credentials, logs, or test data, add explicit excludes matching your repository structure.

## 3. Changing Entry Paths with `zipfileset`

A FileSet keeps relative paths based on its root directory. When you need to place resources at a different location inside the JAR, use **zipfileset**.

Example placing configuration files into a **config** directory:

~~~xml
<jar destfile="build/inventory.jar">
    <fileset dir="build/classes"/>

    <zipfileset dir="src/main/config"
                prefix="config"/>
</jar>
~~~

If the source directory contains **database.properties**, the entry inside the JAR will be **config/database.properties**.

ZipFileSet can also read contents from another archive via the **src** attribute:

~~~xml
<jar destfile="build/inventory-all.jar">
    <fileset dir="build/classes"/>

    <zipfileset src="lib/shared-resources.jar"
                includes="**/*.properties"
                prefix="shared"/>
</jar>
~~~

Properties files in the source archive are added under the **shared/** prefix. This lets you select a subset of another archive without extracting it manually before packaging.

The **fullpath** attribute of ZipFileSet places a single resource at an exact target path inside the archive. The **prefix** attribute is appropriate when adding a root folder for multiple resources. Do not use `fullpath` for a collection of multiple files because multiple resources cannot occupy the same single path.

## 4. Merging Contents from Multiple JARs

The Jar task supports pulling contents from other archives into a new JAR. You can use ZipFileSet with **src** per archive:

~~~xml
<jar destfile="build/application-all.jar">
    <fileset dir="build/classes"/>

    <zipfileset src="lib/common.jar"/>
    <zipfileset src="lib/validation.jar"/>
</jar>
~~~

Or use **zipgroupfileset** to select multiple archives via a FileSet:

~~~xml
<jar destfile="build/application-all.jar">
    <fileset dir="build/classes"/>

    <zipgroupfileset dir="lib">
        <include name="*.jar"/>
    </zipgroupfileset>
</jar>
~~~

This merging approach is often used to create a JAR containing application classes alongside classes from several libraries. However, two libraries may both contain an entry like **META-INF/services/...**, **com/example/Version.class**, or an identically named resource.

Merging archives does not automatically resolve content conflicts. You must define a duplicate policy, manifest handling, and service descriptor merging suited to the included libraries.

## 5. Understanding the Three `duplicate` Policies

The ZIP format allows an archive to contain multiple entries with the exact same full name. This can cause issues when a JAR holds two classes or resources at the same path.

The **duplicate** attribute of Jar controls how duplicate entry names are handled:

| Value | Behavior |
|---|---|
| **add** | Adds duplicate entries as well; this is the default |
| **preserve** | Keeps the first entry found and ignores subsequent duplicates |
| **fail** | Stops the build when a duplicate entry is detected |

### `add`: Keep All Entries

~~~xml
<jar destfile="build/application.jar"
     duplicate="add">
    <fileset dir="build/classes"/>
    <fileset dir="src/main/resources"/>
</jar>
~~~

With **add**, Ant retains duplicate entries in the archive. This is the default behavior, though usually unsuitable for classes or resources that must have a single unique copy.

For example, if both sources contain **config/application.properties**, the JAR may hold two entries with the same path. Archive readers or classloaders may handle this differently; do not rely on whichever entry happens to be picked.

### `preserve`: Keep the First Copy

~~~xml
<jar destfile="build/application.jar"
     duplicate="preserve">
    <fileset dir="build/classes"/>
    <fileset dir="src/main/resources"/>
</jar>
~~~

With **preserve**, the first entry added is retained. Later duplicate entries are skipped.

The declaration order of resource collections therefore becomes significant. If the class FileSet is declared before resources, the entry in the class tree may win over the resource tree. However, this is a decision driven by input order; changing FileSet order can alter the final contents.

Use `preserve` only when priority order has been deliberately designed and there is a clear reason to pick the first entry.

### `fail`: Treat Duplicates as Packaging Errors

~~~xml
<jar destfile="build/application.jar"
     duplicate="fail">
    <fileset dir="build/classes"/>
    <fileset dir="src/main/resources"/>
</jar>
~~~

With **fail**, Ant throws an error and halts the build when a duplicate entry is encountered. This is a valuable choice for release artifacts because conflicts are caught immediately during packaging.

Instead of silently keeping one copy or stuffing multiple copies into the JAR, the build forces developers to resolve the conflicting source: rename the resource, exclude one copy, or merge contents in an appropriate format.

### Practical Conflict Example

Suppose:

~~~text
build/classes/
└── com/example/
    └── Version.class

src/main/resources/
└── com/example/
    └── Version.class
~~~

Both FileSets generate the **com/example/Version.class** entry. This is usually an input organization error: the resource tree should not provide a class file at the same path as a compiled class. Setting **duplicate="fail"** catches the mistake rather than producing an unpredictable archive.

For service descriptors under **META-INF/services/**, multiple libraries sometimes need to contribute different providers for the same service. In that situation, setting `preserve` or `add` is insufficient: you must merge service descriptor contents properly, or use the Jar task's **service** element to declare providers explicitly.

## 6. Updating an Existing JAR with `update`

The **update** attribute determines how the task behaves when the destination JAR already exists:

~~~xml
<jar destfile="build/inventory.jar"
     basedir="build/classes"
     update="true"/>
~~~

When **update="true"**, Ant updates the existing archive with the specified resources: new entries are added, and existing entries are replaced with newer versions when inputs require updating.

When **update="false"** (default), Ant recreates the archive rather than incrementally updating entries in update mode. If the archive exists, the task only rewrites it when an input resource is newer than the corresponding entry; if nothing needs updating, the archive can be considered up-to-date.

### Comparing `update` `true` and `false`

| Setting | Handling of Existing Archive |
|---|---|
| **update="false"** | Default mode; when inputs require updating, Ant recreates the archive from the selected resource set |
| **update="true"** | Updates the existing archive; adds new entries and replaces entries with newer versions when appropriate |

Updating relies on timestamp checks between source resources and archive entries, not full byte-by-byte content comparisons. ZIP stores modification times with 2-second granularity; if a source file is less than 2 seconds newer than an entry, Ant may not consider it newer.

Therefore, do not rely on `update` as a mechanism for detecting all content changes. If another tool alters bytes while preserving timestamps, or if timestamps lack resolution, Ant may fail to recognize the change.

### `update` Does Not Automatically Remove Entries Missing from Inputs

Suppose the JAR initially contained:

~~~text
com/example/App.class
com/example/OldFeature.class
config/app.properties
~~~

Later, **OldFeature.class** is deleted from `build/classes`. With **update="true"**, Ant adds or replaces selected input resources; it does not use the new input list to automatically prune stale entries whose sources no longer exist.

The result may still contain **com/example/OldFeature.class**. This is an important caveat when a class or resource is deleted or renamed.

If you need the JAR to reflect the exact current input set, delete the old JAR before rebuilding or clean the `dist` directory in a `clean` target:

~~~xml
<target name="package">
    <mkdir dir="dist"/>
    <delete file="dist/inventory.jar"/>

    <jar destfile="dist/inventory.jar"
         duplicate="fail">
        <fileset dir="build/classes"/>
        <fileset dir="src/main/resources"/>
    </jar>
</target>
~~~

Deleting the archive beforehand forces Ant to create a fresh JAR from currently existing resources. This is a straightforward way to eliminate entries deleted from the source tree.

Even with default `update`, if only one source file was deleted while remaining resources are not newer than entries in the JAR, the task may have no timestamp trigger to recreate the archive. Hence, when completeness of the entry list matters, clean the old JAR before packaging.

## 7. Controlling Behavior When No Inputs Match

The Jar task offers the **whenmanifestonly** attribute to handle cases where no resources match other than the manifest or services:

| Value | Behavior |
|---|---|
| **create** | Creates a JAR containing only the manifest/services; this is the default |
| **skip** | Does not create the JAR and logs a warning |
| **fail** | Does not create the JAR and fails the build |

For example, if the JAR must always contain application classes:

~~~xml
<jar destfile="dist/inventory.jar"
     whenmanifestonly="fail"
     duplicate="fail">
    <fileset dir="build/classes">
        <include name="**/*.class"/>
    </fileset>
</jar>
~~~

If no classes match, the build fails instead of producing a manifest-only JAR.

Distinguish Jar's **whenmanifestonly** from Zip's **whenempty**. A JAR has a default manifest, so the "manifest only" situation has its own dedicated handling. Use the right attribute for the task being invoked.

## 8. Controlling Manifest and Metadata

The manifest lives at **META-INF/MANIFEST.MF**. If no manifest is specified, Ant creates a simple one automatically. For applications launched directly with:

~~~bash
java -jar dist/inventory.jar
~~~

the manifest needs the **Main-Class** attribute:

~~~xml
<jar destfile="dist/inventory.jar"
     duplicate="fail">
    <fileset dir="build/classes"/>
    <manifest>
        <attribute name="Main-Class"
                   value="com.example.App"/>
        <attribute name="Implementation-Title"
                   value="Inventory"/>
        <attribute name="Implementation-Version"
                   value="1.4.0"/>
    </manifest>
</jar>
~~~

You can use an external manifest:

~~~xml
<jar destfile="dist/inventory.jar"
     manifest="config/MANIFEST.MF">
    <fileset dir="build/classes"/>
</jar>
~~~

If both an external manifest and a nested manifest are provided in the build file, Ant merges the declarations according to the Jar task's rules. Avoid declaring the same attribute with conflicting values.

### Manifests Inside Source Archives

When merging another JAR via ZipFileSet or ZipGroupFileSet, the source archive may contain **META-INF/MANIFEST.MF**. The **filesetmanifest** attribute controls how manifests found in those archives are handled:

- **skip**: ignores manifests in source archives; this is the default.
- **merge**: merges source manifests with the manifest declared for the target JAR.
- **mergewithoutmain**: merges manifest sections other than the Main section.

Example:

~~~xml
<jar destfile="dist/application-all.jar"
     duplicate="fail"
     filesetmanifest="mergewithoutmain">
    <fileset dir="build/classes"/>
    <zipfileset src="lib/common.jar"/>
    <manifest>
        <attribute name="Main-Class"
                   value="com.example.App"/>
    </manifest>
</jar>
~~~

Manifest merging must be designed intentionally. Various libraries may declare `Class-Path` or differing attributes; merging does not guarantee every value makes sense in the final JAR. For simple applications, leaving the default `skip` for source archive manifests is easier to control.

### Adding Resources to `META-INF`

Use the **metainf** element when adding files into the `META-INF` directory:

~~~xml
<jar destfile="dist/inventory.jar">
    <fileset dir="build/classes"/>

    <metainf dir="src/main/jar-meta">
        <include name="*.SF"/>
        <include name="*.txt"/>
    </metainf>
</jar>
~~~

Files in the nested `metainf` FileSet are placed under **META-INF/**. If the FileSet contains a `MANIFEST.MF` file, the task ignores it and logs a warning; use the `manifest` attribute or nested element to configure the main manifest.

## 9. Service Providers and Resources Requiring Merging

Java Service Provider Interface (SPI) uses files under **META-INF/services/**. Each file is named after the interface/service and lists provider classes.

Example service:

~~~text
META-INF/services/com.example.PaymentProvider
~~~

Content:

~~~text
com.example.card.CardPaymentProvider
~~~

The Jar task provides the **service** element to declare providers:

~~~xml
<jar destfile="dist/payment-app.jar">
    <fileset dir="build/classes"/>

    <service type="com.example.PaymentProvider"
             provider="com.example.card.CardPaymentProvider"/>
</jar>
~~~

Multiple providers can be declared:

~~~xml
<service type="com.example.PaymentProvider">
    <provider classname="com.example.card.CardPaymentProvider"/>
    <provider classname="com.example.wallet.WalletPaymentProvider"/>
</service>
~~~

This lets the task generate the service descriptor in the format Java expects. If multiple dependency JARs contain the same service descriptor, do not rely on `duplicate="add"` or `preserve` expecting Ant to concatenate provider lists automatically. Merge service descriptor contents per SPI rules or declare providers with the `service` element.

## 10. Complete `build.xml` Example

The following example builds an application JAR from classes and resources, enforces duplicate checks, excludes test/local config, supplies a manifest, and fails the build if no input classes exist.

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="inventory" default="package" basedir=".">

    <property name="classes.dir" location="build/classes"/>
    <property name="resources.dir" location="src/main/resources"/>
    <property name="dist.dir" location="dist"/>
    <property name="jar.file" location="dist/inventory.jar"/>

    <target name="clean">
        <delete dir="build"/>
        <delete dir="dist"/>
    </target>

    <target name="prepare">
        <mkdir dir="${dist.dir}"/>
    </target>

    <target name="package" depends="prepare"
            description="Create JAR with controlled inputs and duplicates">

        <!-- Delete old archive so entries removed from inputs are not retained -->
        <delete file="${jar.file}"/>

        <jar destfile="${jar.file}"
             duplicate="fail"
             whenmanifestonly="fail"
             encoding="UTF-8">

            <fileset dir="${classes.dir}">
                <include name="**/*.class"/>
                <exclude name="**/*Test.class"/>
            </fileset>

            <fileset dir="${resources.dir}">
                <include name="**/*"/>
                <exclude name="local/**"/>
                <exclude name="**/*.secret"/>
            </fileset>

            <manifest>
                <attribute name="Main-Class"
                           value="com.example.App"/>
                <attribute name="Implementation-Title"
                           value="Inventory"/>
                <attribute name="Implementation-Version"
                           value="1.4.0"/>
            </manifest>
        </jar>
    </target>

</project>
~~~

When running **ant package**:

1. The `prepare` target creates the `dist` directory.
2. The `delete` task removes the old JAR to purge entries no longer in inputs.
3. The first FileSet selects application classes and excludes test classes.
4. The second FileSet selects resources while excluding local configurations and secret files.
5. Jar merges the two directory trees by relative paths.
6. If two sources produce the same entry, **duplicate="fail"** halts the build.
7. If there are no classes or resources aside from the manifest, **whenmanifestonly="fail"** prevents creating an empty artifact.
8. The manifest declares the main class and application version.

This example recreates the archive on every packaging run. If incremental updates are needed for a specific task, you can remove `delete` and set `update="true"`, provided you have a strategy for entries deleted from sources.

## 11. Inspecting JAR Contents After Packaging

After creating the JAR, inspect the entry list to verify actual paths and contents:

~~~bash
jar tf dist/inventory.jar
~~~

You can filter for main classes:

~~~bash
jar tf dist/inventory.jar | grep 'com/example/'
~~~

In PowerShell:

~~~powershell
jar tf dist/inventory.jar | Select-String 'com/example/'
~~~

Check the manifest:

~~~bash
jar xf dist/inventory.jar META-INF/MANIFEST.MF
~~~

Then inspect **META-INF/MANIFEST.MF**. In CI workflows, you can store the entry list as a verification artifact or run a check asserting that mandatory classes/resources exist.

Things to verify:

- The main class is present at the expected path.
- No test classes or unintended local data are included.
- Resources reside at the exact paths accessed by application code.
- No unintended duplicate entries exist.
- Manifest contains the right `Main-Class` and version.
- Service descriptors are merged or generated properly.
- The JAR no longer contains stale entries after source deletion or renaming.

The Jar task does not validate whether application logic reads resources correctly. The entry list only shows what the archive contains; run application tests or runtime checks to confirm the contents are used properly.

## 12. Notes on Updates and Reproducibility

### ZIP Timestamp Resolution

ZIP stores modification timestamps with 2-second precision. When the Jar task compares source resources against existing entries, a file newer by less than 2 seconds may not be considered newer. This affects `update` decisions and whether the archive is deemed needing a rebuild.

In CI builds, if you need guaranteed results after input changes, delete the old JAR before recreating it. This is also why timestamps should not be used as sole proof that byte contents are identical.

### Entry Timestamps and Archive Reproducibility

Entries inside a JAR carry modification timestamp metadata. Two builds from identical contents at different source times can yield archives with different bytes.

The Jar task supports the **modificationtime** attribute since Ant 1.10.2 to apply a uniform modification timestamp to entries written into the archive:

~~~xml
<jar destfile="dist/inventory.jar"
     modificationtime="2020-01-01T00:00:00Z"
     duplicate="fail">
    <fileset dir="build/classes"/>
</jar>
~~~

This setting helps produce archives with more stable timestamps. For truly reproducible builds, you must also control resource ordering, manifest contents, encoding, compiler version, and other metadata.

### Signed JARs

If a JAR has been digitally signed and then updated or modified in entries, the signature may become invalid. The right workflow is to create the complete JAR first, then sign the final artifact using the **signjar** task. Do not update contents after signing.

## 13. Common Errors

| Symptom | Common Cause | Resolution |
|---|---|---|
| JAR contains two classes/resources at the same path | Multiple FileSets or input archives share an entry | Use **duplicate="fail"** and resolve conflicting sources |
| JAR retains old class after source deletion | Using **update="true"** or archive not recreated | Delete old JAR before repackaging |
| Resource not found by application | FileSet root directory or entry path is incorrect | Check `basedir`, `prefix`, and relative paths |
| Local/test files leak into JAR | Include scope too broad or missing excludes | Declare explicit includes/excludes |
| Manifest missing `Main-Class` | Manifest entry not declared for executable app | Add `Main-Class` inside the `manifest` element |
| Dependency manifest overrides or conflicts | Merging manifests from source archives without rules | Keep default `skip` or use `mergewithoutmain` when suitable |
| Service provider missing | Descriptors at the same path skipped or kept once by duplicate policy | Merge SPI contents or declare providers via `service` |
| Archive not updated despite recent file edit | Source timestamp newer by under 2 seconds or preserved | Recreate archive or check timestamps |
| Empty JAR still created | `whenmanifestonly` defaults to `create` | Set **whenmanifestonly="fail"** when contents are mandatory |
| Signed JAR becomes invalid | Archive modified after signing | Sign only after the final packaging step |

## 14. Packaging Step Design Principles

- Select inputs explicitly using FileSets and includes/excludes; keep classes, resources, and metadata in identifiable sources.
- Understand relative paths of each FileSet because they become entry paths inside the JAR.
- Use ZipFileSet with `prefix` or `fullpath` when placing resources in different locations.
- Use **duplicate="fail"** for release artifacts to catch entry conflicts early.
- Use **preserve** only when source precedence is explicitly defined; avoid letting final contents depend on accidental order.
- Use **update="true"** when intentionally updating an existing archive; remember that entries removed from inputs are not deleted automatically.
- Delete the old archive and recreate it when the JAR must mirror the exact current input set.
- Set **whenmanifestonly="fail"** if a manifest-only JAR is unacceptable.
- Manage manifests and service descriptors separately rather than treating them like ordinary resources whose conflicts can be ignored.
- Inspect the entry list after packaging and sign the JAR only after contents are finalized.

The Jar task does more than compress a folder into a file. It merges multiple resource sources into a shared path space, manages the manifest, and decides how to treat existing archives. When input contents, duplicate policies, and update modes are controlled properly, an Ant build yields a cleanly structured JAR free of conflicting entries and stale data.

## References

- [Apache Ant — Jar Task](https://ant.apache.org/manual/Tasks/jar.html)
- [Apache Ant — Zip Task](https://ant.apache.org/manual/Tasks/zip.html)
- [Apache Ant — SignJar Task](https://ant.apache.org/manual/Tasks/signjar.html)
