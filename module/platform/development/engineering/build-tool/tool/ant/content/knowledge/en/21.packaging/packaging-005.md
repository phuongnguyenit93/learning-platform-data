# Executable JARs with External Libraries and Manifest Path Limitations

An executable JAR is a Java package that can be launched with the `java -jar` command. This JAR typically contains the project's application classes and resources. If the application uses external libraries, the dependent JARs can be distributed in a `lib` directory alongside the main JAR and declared in the manifest's `Class-Path` attribute.

Apache Ant supports creating JARs via the `<jar>` task, writing `Main-Class` and `Class-Path` attributes into the manifest, and also provides the `<manifestclasspath>` task to compute relative paths to libraries. This packaging model keeps dependencies as separate files, making them easy to update and avoiding nested-JAR extraction at runtime.

## 1. What Does an Executable JAR Need?

A regular JAR is simply an archive containing classes and resources. To run with `java -jar`, the JAR's manifest must declare the class containing the `main` method via the `Main-Class` attribute.

Minimal manifest example:

```text
Manifest-Version: 1.0
Main-Class: com.example.inventory.Main
```

`Main-Class` is the fully qualified class name, including the package, without the `.class` extension. The specified class must have an appropriate entry-point method, typically:

```java
package com.example.inventory;

public class Main {
    public static void main(String[] args) {
        System.out.println("Inventory application started");
    }
}
```

If the manifest lacks `Main-Class`, running `java -jar application.jar` reports no main manifest attribute. If the class name is wrong or missing from the JAR, the JVM cannot launch the application.

## 2. Why Declare `Class-Path`?

Suppose the application uses JSON and logging libraries. Application classes reside in `inventory-app.jar`, while libraries are distributed separately:

```text
dist/
├── inventory-app.jar
└── lib/
    ├── jackson-core-2.17.2.jar
    ├── jackson-databind-2.17.2.jar
    ├── jackson-annotations-2.17.2.jar
    └── slf4j-api-2.0.16.jar
```

If the manifest only specifies `Main-Class`, the JVM knows the starting class but does not automatically scan every JAR in `lib`. The application may start and then encounter `ClassNotFoundException` or `NoClassDefFoundError` when accessing dependency classes.

Add the `Class-Path` attribute to the manifest:

```text
Manifest-Version: 1.0
Main-Class: com.example.inventory.Main
Class-Path: lib/jackson-core-2.17.2.jar lib/jackson-databind-2.17.2.jar lib/jackson-annotations-2.17.2.jar lib/slf4j-api-2.0.16.jar
```

When running:

```sh
java -jar inventory-app.jar
```

The JVM uses the main JAR and the URLs listed in the manifest to locate classes and resources. External JARs remain separate files inside `dist/lib`; they are not embedded inside the main JAR.

## 3. Rules of Manifest `Class-Path`

`Class-Path` in a manifest follows different rules than the command-line `-cp` argument:

- The value is a list of URLs, each entry separated by one or more spaces.
- Relative entries are resolved relative to the URL of the JAR containing the manifest.
- An entry pointing to a JAR is normally a URL to the JAR file; an entry pointing to a directory must end with `/`.
- This is not an OS-specific classpath string. Do not use `;` on Windows or `:` on Linux/macOS to separate manifest entries.
- Entries must locate the libraries when the application is deployed.
- Manifest `Class-Path` does not support wildcards like `lib/*`; each JAR must be listed explicitly.

For example, with the main JAR at `dist/inventory-app.jar`, the entry:

```text
Class-Path: lib/jackson-core-2.17.2.jar lib/slf4j-api-2.0.16.jar
```

resolves to locations under `dist/lib`. If you move the main JAR to another directory without moving `lib` in the same relative layout, dependencies will no longer be at the declared locations.

An absolute URL entry can also be expressed per URL rules, but hardcoding machine-specific paths like `C:\Users\...` or `/home/alice/...` makes the bundle non-portable. For applications distributed across machines, prefer a relative layout inside the same release directory.

## 4. Distinguishing Manifest `Class-Path` from `-cp` and `-jar`

| Launch Method | Application Classpath Source | Main Class Selection |
|---|---|---|
| `java -cp "app.jar;lib/*" com.example.Main` on Windows | Classpath passed via `-cp` | Class name explicitly stated on command line |
| `java -cp "app.jar:lib/*" com.example.Main` on Linux/macOS | Classpath passed via `-cp` | Class name explicitly stated on command line |
| `java -jar app.jar` | Main JAR and entries in manifest `Class-Path` | Manifest `Main-Class` |

When using `-jar`, other classpath settings on the command line are ignored for the user classpath; the executable JAR's manifest is where accompanying dependencies are declared. Therefore, do not expect `java -jar app.jar -cp lib/*` to append to the classpath as when launching a class directly.

Wildcards such as `lib/*` are supported in command-line classpaths under Java rules, but are not valid syntax for replacing a URL list in manifest `Class-Path`. When using the manifest, list each dependency explicitly.

## 5. Packaging with Ant's `<jar>` Task

Ant can create a JAR from a bytecode directory and write the manifest using the nested `<manifest>` element:

```xml
<jar destfile="dist/inventory-app.jar" basedir="build/classes">
    <manifest>
        <attribute name="Main-Class" value="com.example.inventory.Main"/>
    </manifest>
</jar>
```

`basedir` specifies the directory whose contents are placed into the JAR. Ant preserves the directory structure under `build/classes`, so `com.example.inventory.Main` is stored at `com/example/inventory/Main.class` in the archive.

If the application needs resources such as `.properties` files, you can add them with `fileset`:

```xml
<jar destfile="dist/inventory-app.jar" basedir="build/classes">
    <fileset dir="src/main/resources"/>
    <manifest>
        <attribute name="Main-Class" value="com.example.inventory.Main"/>
    </manifest>
</jar>
```

Ensure resources do not accidentally overwrite classes or other resources in the archive. You can restrict the fileset with `includes` and `excludes` if the source directory holds files that should not be packaged.

## 6. Adding External Libraries to the Distribution Directory

Before generating the manifest, copy dependent JARs to the positions they will occupy in the release package. Example:

```xml
<property name="dist.dir" location="dist"/>
<property name="lib.dir" location="lib"/>

<target name="prepare-distribution">
    <mkdir dir="${dist.dir}/lib"/>
    <copy todir="${dist.dir}/lib">
        <fileset dir="${lib.dir}">
            <include name="jackson-core-2.17.2.jar"/>
            <include name="jackson-databind-2.17.2.jar"/>
            <include name="jackson-annotations-2.17.2.jar"/>
            <include name="slf4j-api-2.0.16.jar"/>
        </fileset>
    </copy>
</target>
```

If the project manages JARs in separate compile/runtime groups, copy only dependencies required at runtime into the release package. Do not copy JUnit, compiler plugins, or build tools into runtime if the application does not need them.

## 7. Computing Manifest Paths Automatically with `<manifestclasspath>`

Writing a long `Class-Path` list manually is error-prone when libraries change or directories move. Ant provides the `<manifestclasspath>` task to convert a `Path` into a list of URLs relative to the JAR's location.

For example, after copying dependencies into `dist/lib`, build a path from the actual deployment location:

```xml
<path id="runtime.dependencies">
    <fileset dir="dist/lib" includes="*.jar"/>
</path>

<manifestclasspath property="manifest.classpath"
                   jarfile="dist/inventory-app.jar">
    <classpath refid="runtime.dependencies"/>
</manifestclasspath>
```

The `manifest.classpath` property contains the list of entries computed relative from `dist/inventory-app.jar` to the JARs in `dist/lib`. Use this property when generating the manifest:

```xml
<jar destfile="dist/inventory-app.jar" basedir="build/classes">
    <manifest>
        <attribute name="Main-Class" value="com.example.inventory.Main"/>
        <attribute name="Class-Path" value="${manifest.classpath}"/>
    </manifest>
</jar>
```

The key point is that the input path to `<manifestclasspath>` must describe the final location of the libraries in the bundle. If the path is computed from `lib/` in the project root while releasing copies them to `dist/lib`, the relative paths may fail to point to the right location after deployment.

`<manifestclasspath>` also handles generating relative URLs and path details instead of manual string concatenation. If dependencies sit too far outside the release directory or on a different drive, the task may be unable to produce a valid relative path under directory-depth limits. Organize the bundle so the main JAR and dependencies reside within a stable directory tree.

## 8. Complete Buildfile: Main JAR and `lib` Directory

The following example compiles the application, copies runtime dependencies, computes `Class-Path`, and builds an executable JAR:

```xml
<project name="inventory-app" default="package" basedir=".">

    <property name="src.dir" location="src/main/java"/>
    <property name="resources.dir" location="src/main/resources"/>
    <property name="classes.dir" location="build/classes"/>
    <property name="lib.dir" location="lib"/>
    <property name="dist.dir" location="dist"/>
    <property name="dist.jar" location="${dist.dir}/inventory-app.jar"/>
    <property name="main.class" value="com.example.inventory.Main"/>

    <path id="compile.classpath">
        <fileset dir="${lib.dir}" includes="*.jar"/>
    </path>

    <target name="clean">
        <delete dir="build"/>
        <delete dir="${dist.dir}"/>
    </target>

    <target name="compile">
        <mkdir dir="${classes.dir}"/>
        <javac srcdir="${src.dir}"
               destdir="${classes.dir}"
               includeantruntime="false"
               encoding="UTF-8">
            <classpath refid="compile.classpath"/>
        </javac>
        <copy todir="${classes.dir}">
            <fileset dir="${resources.dir}"/>
        </copy>
    </target>

    <target name="copy-runtime-libraries" depends="compile">
        <mkdir dir="${dist.dir}/lib"/>
        <copy todir="${dist.dir}/lib">
            <fileset dir="${lib.dir}" includes="*.jar"/>
        </copy>
    </target>

    <target name="package" depends="copy-runtime-libraries">
        <path id="runtime.dependencies">
            <fileset dir="${dist.dir}/lib" includes="*.jar"/>
        </path>

        <manifestclasspath property="manifest.classpath"
                           jarfile="${dist.jar}">
            <classpath refid="runtime.dependencies"/>
        </manifestclasspath>

        <jar destfile="${dist.jar}" basedir="${classes.dir}">
            <manifest>
                <attribute name="Main-Class" value="${main.class}"/>
                <attribute name="Class-Path" value="${manifest.classpath}"/>
            </manifest>
        </jar>
    </target>

</project>
```

Run the build:

```sh
ant clean package
```

After building, the expected release layout:

```text
dist/
├── inventory-app.jar
└── lib/
    ├── jackson-core-2.17.2.jar
    ├── jackson-databind-2.17.2.jar
    ├── jackson-annotations-2.17.2.jar
    └── slf4j-api-2.0.16.jar
```

Run from inside `dist`:

```sh
java -jar inventory-app.jar
```

Or from the project root directory:

```sh
java -jar dist/inventory-app.jar
```

The JVM reads the manifest in the JAR and resolves entries relative to the location of `inventory-app.jar`, so `lib` must sit next to the JAR according to the packaged layout.

The example above uses all JARs in `lib`. If the directory contains test- or build-only dependencies, narrow the FileSet to copy only runtime JARs.

## 9. Line Length Limits in the Manifest

JAR manifests have specific formatting rules: each physical line is limited to a maximum of 72 bytes. If an attribute value is longer, the line must be folded across multiple lines. Each continuation line starts with a single leading space.

Example illustrating line folding:

```text
Class-Path: lib/very-long-library-name-1.0.0.jar lib/another-library-2.0.
 0.jar lib/third-library-3.1.4.jar
```

The leading space on the second line is the continuation marker. When parsing the manifest, the parser joins continuation lines onto the attribute value. That space is not part of the filename itself.

The 72-byte limit applies to physical lines, not the total length of the `Class-Path` attribute. A classpath with many dependencies can still be expressed using multiple valid continuation lines.

Do not manually split the `Class-Path` string at an arbitrary position or insert newlines without adding the continuation space. Doing so can produce invalid manifest syntax or split a JAR name incorrectly.

When using nested `<manifest>` in Ant, the `<jar>` task creates the manifest and handles line folding per the manifest specification. When generating a manifest file manually, follow the manifest specification and verify the result by extracting `META-INF/MANIFEST.MF` from the JAR.

## 10. Limitations of URLs and Path Names

Manifest `Class-Path` contains URLs, not arbitrary path strings. Important notes:

- Use `/` in URL paths, even when the bundle is built on Windows.
- Spaces in URLs must be encoded as `%20`; do not leave raw spaces that break entry separation.
- Special characters in URLs must be percent-encoded according to URL rules.
- Directory entries must end with `/` to indicate a directory URL.
- JAR entries must point to the exact file and relative location.
- Avoid absolute paths tied to the development machine.
- Avoid `../` reaching outside the release bundle structure if dependencies can be placed under `dist/lib`.

For example, if the JAR is located at `dist/inventory-app.jar`, the URL `lib/logging%20api.jar` points to `dist/lib/logging api.jar`. If constructing a manifest manually, verify path encoding and filenames; `<manifestclasspath>` reduces the risk of generating malformed URLs.

A relative path only works when the deployment structure is preserved. Therefore, treat the main JAR and dependency directory as a single release unit: copy or extract the entire `dist` tree, not just the JAR file alone.

## 11. Manifest `Class-Path` Does Not Embed JARs Inside a JAR

A common misconception is thinking that copying dependencies into a `lib` folder and placing that folder inside `inventory-app.jar` enables the JVM to find the nested JARs automatically.

Manifest `Class-Path` references URLs of external resources at declared locations. It does not open a JAR inside another archive to load nested JARs.

Example structure insufficient for loading dependencies:

```text
inventory-app.jar
└── lib/
    └── jackson-databind.jar
```

The JVM does not treat `lib/jackson-databind.jar` inside the archive as an independent classpath entry. To distribute dependencies externally, keep them as real files in `dist/lib`. To create a fat JAR (a JAR merging dependency classes/resources), you need a dedicated packaging workflow that merges contents and handles metadata, service descriptors, licenses, signatures, and duplicate filenames.

## 12. `java -jar` and Other Classpath Arguments

When launching an executable JAR:

```sh
java -jar dist/inventory-app.jar
```

The JVM uses `Main-Class` to locate the entry point and manifest `Class-Path` to add dependency URLs. You cannot simultaneously pass `-jar` and expect `-cp` or the `CLASSPATH` environment variable to override that list for the user classpath.

If you want to specify the classpath directly from the command line, invoke the class name directly:

```sh
java -cp "dist/inventory-app.jar;dist/lib/*" com.example.inventory.Main
```

On Linux/macOS:

```sh
java -cp "dist/inventory-app.jar:dist/lib/*" com.example.inventory.Main
```

This is a different execution mode than `java -jar`. It is useful when wildcards or script-controlled classpaths are needed, though the caller must know the main class name and the OS path separator syntax.

## 13. Manifest and Modulepath

Manifest `Class-Path` serves the traditional classpath mechanism. It does not replace `--module-path` and does not declare JPMS `requires`, `exports`, or `opens` relationships.

If the application is a Java module with `module-info.class`, distinguish between launching modules via `java -m`/`--module-path` and running an executable JAR on the classpath. Do not expect `Class-Path` to resolve module dependencies or module-system encapsulation boundaries.

When packaging modular applications, choose a suitable release strategy: module path with module descriptors, a runtime image via `jlink` if needed, or traditional classpath packaging if the application is designed that way.

## 14. Inspecting the Manifest and Package Structure

After creating the JAR, inspect the archive contents:

```sh
jar tf dist/inventory-app.jar
```

To view the manifest, run:

```sh
jar xf dist/inventory-app.jar META-INF/MANIFEST.MF
```

This command extracts only the manifest into the current working directory. Open `META-INF/MANIFEST.MF` and verify:

- `Main-Class` has the exact class name.
- `Class-Path` is present if the application uses external dependencies.
- Entries in `Class-Path` are separated by spaces, not OS path separators.
- Long lines are folded properly with continuation spaces.
- Every entry points to an existing file or directory in the distribution bundle.

Verify directly by running:

```sh
java -jar dist/inventory-app.jar
```

Test after copying the entire `dist` directory to another location or a clean machine. Running only inside the developer workspace might allow the application to accidentally pick up libraries from another classpath or directory outside the release package.

## 15. Common Errors and Fixes

| Symptom | Common Cause | Resolution |
|---|---|---|
| `no main manifest attribute` | Manifest lacks `Main-Class` | Add `Main-Class` in `<jar>`'s nested `<manifest>` |
| Main class not found | Wrong class name or class missing from JAR | Check fully qualified class name and archive contents |
| `ClassNotFoundException` or `NoClassDefFoundError` | Dependency missing from `Class-Path` or JAR not at expected location | Inspect manifest and `dist/lib` layout |
| Works with `java -cp` but fails with `java -jar` | Command-line classpath adds dependencies omitted from manifest | Add corresponding entries to manifest or use `<manifestclasspath>` |
| Dependencies not found after moving bundle | Relative entries are computed from JAR location, and layout changed | Distribute the entire directory tree and keep `lib` beside the JAR |
| Manifest lists many dependencies, only some load | Wrong entry URL, missing file, or unencoded spaces in name | Verify each URL, percent-encode special characters, and confirm files exist |
| Manifest corrupted with long classpath | Manual line breaks or lines exceeding manifest rules | Use Ant `<manifest>`/`<manifestclasspath>` to generate and fold lines properly |
| Wildcard `lib/*` fails in manifest | Manifest `Class-Path` does not support Java launcher classpath wildcards | List each JAR via `<manifestclasspath>` or generate an explicit list |
| JARs in `lib` embedded inside main JAR yet JVM cannot find them | JVM does not automatically load nested JARs inside an archive | Keep dependencies as external files or use a proper fat JAR workflow |
| Paths work on build machine but fail elsewhere | Manifest contains absolute paths or dependencies outside release tree | Use a relative layout and test the bundle on a clean machine |

## 16. Checklist for Building an Executable JAR with External Dependencies

- [ ] The main class exists and defines `public static void main(String[] args)`.
- [ ] The manifest declares `Main-Class` using the fully qualified class name.
- [ ] Runtime dependencies are copied into the release directory, e.g., `dist/lib`.
- [ ] Manifest `Class-Path` lists each external JAR using valid URLs.
- [ ] Paths are calculated relative to the location of the main JAR.
- [ ] No `lib/*` wildcard is used in the manifest.
- [ ] Manifest classpath is not confused with OS path separators.
- [ ] Paths with spaces or special characters are encoded properly.
- [ ] Long manifest lines are folded properly per 72-byte and continuation rules.
- [ ] The main JAR is not expected to load nested JARs automatically.
- [ ] `META-INF/MANIFEST.MF` has been inspected and tested with `java -jar`.
- [ ] The entire distribution tree has been tested after moving to a different location or machine.

## 17. Conclusion

An executable JAR can run with external libraries by declaring `Main-Class` and `Class-Path` in its manifest. Ant's `<jar>` task creates the archive and manifest; `<manifestclasspath>` computes the list of relative URLs to dependencies. For a reliable release package, keep the main JAR and `lib` directory in a fixed layout, list each dependency explicitly, adhere to URL formatting and manifest line-length rules, and verify with `java -jar` on the deployed bundle.