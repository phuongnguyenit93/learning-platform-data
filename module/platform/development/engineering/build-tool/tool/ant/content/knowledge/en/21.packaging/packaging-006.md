# Merging Libraries into a JAR and Handling Duplicate Resources, Service Descriptors, and Signatures

A Java application may depend on many JAR libraries. When releasing, it is sometimes desirable to combine application classes and dependency classes into a single file, commonly called a **fat JAR** or **uber JAR**. Users can then run the application with a single artifact instead of preparing an entire directory of libraries.

Merging JARs is not simply extracting every dependency and recompressing them. JARs may contain identically named files, configurations that need merging, service descriptors requiring concatenation, individual manifests, and signature metadata. If handled improperly, the application may lose `ServiceLoader` providers, load the wrong resource, fail to start, or throw signature errors.

Apache Ant provides `<jar>`, `<zipgroupfileset>`, `<unzip>`, `<copy>`, and `<concat>` tasks to build packaging pipelines. For specialized rules, additional tasks or scripts are needed to process resources before creating the final archive.

## 1. How Does a Fat JAR Work?

Normally, an application is distributed with this layout:

```text
app/
├── app.jar
└── lib/
    ├── codec-api.jar
    ├── codec-json.jar
    └── logging.jar
```

The JVM requires both `app.jar` and the libraries on the classpath. With a fat JAR, the contents of the necessary libraries are combined into the same archive:

```text
app-all.jar
├── com/example/app/Main.class
├── com/example/codec/Codec.class
├── com/example/codec/json/JsonCodec.class
└── org/example/logging/Logger.class
```

When run with `java -jar app-all.jar`, the JVM locates the main class via the manifest and all application/dependency classes reside within the same archive.

A fat JAR suits applications requiring simple distribution, running in containers, or deploying via a single CI/CD step. However, not every library can be safely merged. Some libraries rely on resources, service providers, native libraries, package sealing, or specific metadata.

## 2. Types of Contents That Can Appear in Dependency JARs

A JAR contains more than `.class` files. When extracted, you may encounter:

| Content | Example | How to Handle When Merging |
|---|---|---|
| Classes | `com/example/Codec.class` | Keep classes; detect class name conflicts |
| Resources | `config/defaults.properties` | Choose a copy deliberately or merge according to format |
| Service descriptors | `META-INF/services/com.example.spi.Codec` | Concatenate provider lists from dependencies |
| Manifest | `META-INF/MANIFEST.MF` | Create a new manifest for the fat JAR |
| JAR signatures | `META-INF/DEPENDENCY.SF`, `.RSA`, `.DSA`, `.EC` | Strip old signatures because archive contents changed; re-sign if needed |
| JAR index | `META-INF/INDEX.LIST` | Usually remove because the old index is inaccurate for the new archive |
| Licenses/notices | `META-INF/LICENSE`, `META-INF/NOTICE` | Preserve; merge or rename on collision |
| Module descriptors | `module-info.class` | Handle separately; fat JARs are normally used on the classpath |
| Multi-release entries | `META-INF/versions/9/...` | Preserve structure and manifest `Multi-Release: true` if needed |

Before merging, identify which dependencies contain special resources. Do not assume all files in `META-INF` can be deleted; licenses, notices, and certain runtime configurations must be preserved.

## 3. Quick Approach with `zipgroupfileset`

Ant provides the nested `<zipgroupfileset>` element to pull contents from multiple archives into the target archive. Simple example:

```xml
<target name="fat-jar-simple">
    <jar destfile="dist/app-all.jar">
        <fileset dir="build/classes">
            <include name="**/*"/>
        </fileset>
        <zipgroupfileset dir="lib">
            <include name="*.jar"/>
        </zipgroupfileset>
        <manifest>
            <attribute name="Main-Class" value="com.example.app.Main"/>
        </manifest>
    </jar>
</target>
```

`fileset` adds the compiled application contents. `zipgroupfileset` selects JARs in `lib` and pulls their contents into the destination archive. `manifest` declares the main class for running via `java -jar`.

This is a concise approach when dependencies are prepared, have no resource conflicts to resolve, and need no transformations of internal metadata. It does not understand how to merge special resources automatically. If multiple JARs share `META-INF/services/...`, configuration files, or signatures, simply bundling archives can yield unexpected results.

When you need to strip signatures, filter manifests, merge service descriptors, or control conflicts, unpack dependencies into separate directories before packaging. This allows selecting precisely what goes into the final JAR.

## 4. Understanding Entry Conflicts in a JAR

A JAR is a ZIP archive. Every file inside has an entry name, such as `com/example/Codec.class` or `META-INF/services/com.example.spi.Codec`. Two dependencies may share the same entry name.

Example:

```text
codec-json.jar
└── META-INF/services/com.example.spi.Codec

codec-xml.jar
└── META-INF/services/com.example.spi.Codec
```

Two files share the same path but have different contents. Simply combining archives may cause tools to keep both entries, drop one, or error depending on the duplicate policy. Having multiple entries with the same name inside a ZIP is not a reliable way to represent data that needs merging.

Ant's ZIP/JAR tasks have the `duplicate` attribute with common options:

| Value | Behavior |
|---|---|
| `add` | Adds duplicate entries to the archive; this is the ZIP task default |
| `preserve` | Keeps the first entry and ignores subsequent duplicates |
| `fail` | Errors out when encountering a duplicate entry |

For fat JARs, `duplicate="fail"` is typically the safest policy to catch unresolved conflicts. It forces the build to fail rather than silently producing an archive with unpredictable contents.

Do not pick `preserve` as a general solution. It simply picks whichever comes first in processing order without knowing which is semantically right for the application. Likewise, do not leave multiple copies of identically named classes hoping the JVM picks the right one.

## 5. Classifying Duplicates Before Packaging

Not all duplicate entries should be handled the same way:

1. **Duplicate class names:** usually indicates a dependency conflict or multiple versions of the same library. Eliminate one dependency or resolve the version; never overwrite classes arbitrarily.
2. **Configuration resources:** may require choosing a prioritized source or merging by format, such as properties, YAML, or HOCON.
3. **Service descriptors:** require merging provider lists rather than keeping just one file.
4. **Licenses/notices:** must preserve information from all libraries, either as separate files or a combined file.
5. **Manifests, signatures, and indexes:** must strip component JAR metadata and generate appropriate metadata for the final archive.

Set `duplicate="fail"` on the final archive step so any conflict without an explicit policy is caught. For entries already handled, exclude them from source filesets and add the merged result instead.

## 6. Unpacking Dependencies into Separate Directories

Unpacking each dependency into its own directory preserves file provenance and prevents overwrites during preparation:

```xml
<property name="unpack.dir" location="${basedir}/build/unpacked"/>

<target name="unpack-dependencies">
    <delete dir="${unpack.dir}"/>
    <mkdir dir="${unpack.dir}/codec-api"/>
    <mkdir dir="${unpack.dir}/codec-json"/>
    <mkdir dir="${unpack.dir}/codec-xml"/>

    <unzip src="lib/codec-api.jar" dest="${unpack.dir}/codec-api"/>
    <unzip src="lib/codec-json.jar" dest="${unpack.dir}/codec-json"/>
    <unzip src="lib/codec-xml.jar" dest="${unpack.dir}/codec-xml"/>
</target>
```

After this target runs, each JAR's contents reside in its own directory:

```text
build/unpacked/
├── codec-api/
├── codec-json/
└── codec-xml/
```

Do not unpack all dependencies into the same directory without duplicate rules. Doing so can cause identically named files to overwrite each other before the JAR task gets a chance to detect conflicts.

## 7. Removing Old Manifests, Signatures, and Indexes

Each dependency may contain its own manifest at `META-INF/MANIFEST.MF`. When combining multiple JARs, do not copy individual dependency manifests verbatim into the final archive. The fat JAR needs a fresh manifest managed by the main build.

Component JAR signatures also become invalid once entries are extracted and repackaged into another archive. Signature files typically live in `META-INF`:

```text
META-INF/DEPENDENCY.SF
META-INF/DEPENDENCY.RSA
META-INF/DEPENDENCY.DSA
META-INF/DEPENDENCY.EC
META-INF/SIG-ABC
```

Signatures are computed over the entry contents of the signed JAR. When merging, changing the manifest, or combining resources, archive contents no longer match old signatures. Therefore, dependency signature files must be removed. If you need to distribute a signed artifact, re-sign the fat JAR after building it.

`META-INF/INDEX.LIST` is the index of the old archive. After adding or removing entries, the old index is inaccurate, so it should generally be excluded to prevent carrying stale index data into the final archive.

Filesets can exclude these entries:

```xml
<fileset dir="build/unpacked/codec-json" casesensitive="false">
    <exclude name="META-INF/MANIFEST.MF"/>
    <exclude name="META-INF/INDEX.LIST"/>
    <exclude name="META-INF/*.SF"/>
    <exclude name="META-INF/*.RSA"/>
    <exclude name="META-INF/*.DSA"/>
    <exclude name="META-INF/*.EC"/>
    <exclude name="META-INF/SIG-*"/>
</fileset>
```

Set `casesensitive="false"` so exclusion rules do not depend on entry name casing. Apply the same exclude group to each dependency. Do not exclude all of `META-INF/**`, as that can drop service descriptors, licenses, notices, or configurations needed by the application.

## 8. Merging Service Descriptors in `META-INF/services`

Java Service Provider Interface (SPI) allows libraries to provide implementations for an interface or abstract service. Providers are registered via a text file named after the service's binary name, located in:

```text
META-INF/services/<fully.qualified.ServiceName>
```

For example, service `com.example.spi.Codec` has two providers:

```text
# codec-json.jar
META-INF/services/com.example.spi.Codec
```

Content:

```text
com.example.codec.json.JsonCodec
```

In `codec-xml.jar`, the same file may contain:

```text
com.example.codec.xml.XmlCodec
```

If the fat JAR keeps only one of the two files, one provider disappears from the registration list. When the application calls `ServiceLoader.load(Codec.class)`, the lost provider will not be discovered.

### 8.1. Merging Rules

For line-oriented service descriptors:

- Retain all valid providers from dependencies and from the application itself.
- Keep comments if preserving source attribution; lines starting with `#` are comments under provider configuration format.
- Ensure each provider sits on its own line.
- Avoid creating empty files if no dependency registers that service.
- If duplicate lines must be removed, deduplicate by provider name before packaging.

Ant's `<concat>` task can concatenate unpacked descriptor files into a single file. It does not inherently understand SPI syntax or deduplicate providers; validation or deduplication requires a separate step if needed by the project.

### 8.2. Example Concatenating Known Descriptors

Suppose three sources `codec-api`, `codec-json`, `codec-xml`, and the application can all register `com.example.spi.Codec`. Create a directory for the merged result:

```xml
<property name="services.dir" location="${basedir}/build/merged-services"/>

<target name="merge-codec-service" depends="unpack-dependencies">
    <mkdir dir="${services.dir}/META-INF/services"/>

    <concat destfile="${services.dir}/META-INF/services/com.example.spi.Codec"
            encoding="UTF-8"
            outputencoding="UTF-8"
            fixlastline="true">
        <fileset dir="${unpack.dir}/codec-api/META-INF/services"
                 erroronmissingdir="false">
            <include name="com.example.spi.Codec"/>
        </fileset>
        <fileset dir="${unpack.dir}/codec-json/META-INF/services"
                 erroronmissingdir="false">
            <include name="com.example.spi.Codec"/>
        </fileset>
        <fileset dir="${unpack.dir}/codec-xml/META-INF/services"
                 erroronmissingdir="false">
            <include name="com.example.spi.Codec"/>
        </fileset>
        <fileset dir="${classes.dir}/META-INF/services"
                 erroronmissingdir="false">
            <include name="com.example.spi.Codec"/>
        </fileset>
    </concat>
</target>
```

`fixlastline="true"` ensures contents from each source are properly separated when a preceding file lacks a trailing newline. `erroronmissingdir="false"` allows a dependency without a service descriptor directory without failing the step. The example assumes at least one input descriptor exists for this service.

In the final archive, exclude the original `META-INF/services/**` files from dependency filesets and include the merged output directory:

```xml
<fileset dir="${unpack.dir}/codec-json">
    <exclude name="META-INF/services/**"/>
    <!-- Other metadata excludes are declared at the packaging step. -->
</fileset>

<fileset dir="${services.dir}">
    <include name="META-INF/services/**"/>
</fileset>
```

If the project has multiple service interfaces, generate one merged file per service name. You can use a script or custom task to scan all files in `META-INF/services`, group by service name, and concatenate contents automatically. Ant core does not provide a generic transformer that understands and merges all descriptors according to SPI semantics.

## 9. Handling Duplicate Resources Beyond Service Descriptors

Service descriptors are only one case. Libraries can provide resources at identical paths, where the merging strategy depends on the format.

| Resource | Issue | Resolution Strategy |
|---|---|---|
| `application.properties` | Multiple libraries may share the name with different meanings | Rename/namespace separately or select an explicit source |
| `META-INF/services/*` | Provider lists from multiple JARs | Concatenate contents per service |
| `META-INF/spring.factories` | Multiple dependencies register extensions of the same type | Use a transformer compatible with the Spring version; do not pick just one file |
| `META-INF/spring/org.springframework.boot.autoconfigure.AutoConfiguration.imports` | Spring Boot auto-configuration list | Merge lines across all dependencies |
| `META-INF/native-image/**` | Native-image metadata may require structural merging | Apply format-specific merge rules per file type |
| `reference.conf` | HOCON configuration has fallback/merge rules | Preserve or merge according to HOCON syntax and precedence |
| `META-INF/LICENSE`, `META-INF/NOTICE` | Multiple libraries carry copyright notices | Keep per library or produce a complete combined notice |
| Identically named classes | Two dependencies supply the same binary name | Resolve dependencies/versions; do not silently overwrite |

No single `duplicate` policy works for every resource. `preserve` picks one entry; `add` can create multiple entries with the same name; `fail` detects conflicts. Resources with specialized formats require transformers that understand their structure.

### 9.1. Choosing One Resource Intentionally

If two libraries share a configuration file and the project wants the copy from a specific dependency, exclude that file from the other filesets and include only the chosen copy. Example:

```xml
<fileset dir="${unpack.dir}/codec-api">
    <exclude name="config/codec-defaults.properties"/>
    <!-- Other metadata excludes. -->
</fileset>

<fileset dir="${unpack.dir}/codec-json">
    <include name="config/codec-defaults.properties"/>
    <!-- Other metadata excludes. -->
</fileset>
```

This is an intentional selection for a known path. Do not apply this pattern to identically named classes or groups of resources whose semantics are not fully understood.

### 9.2. Preserving Licenses and Notices

Do not drop all files named `LICENSE` or `NOTICE` just to avoid duplicates. Dependency copyright and license information must be preserved per your project's distribution obligations.

A clean approach is placing each file at a distinct path, for example:

```text
META-INF/licenses/codec-api-LICENSE.txt
META-INF/licenses/codec-json-LICENSE.txt
META-INF/licenses/codec-xml-LICENSE.txt
```

You can use `<copy>` to stage these files with distinct target names into a staging directory, then include that directory in the JAR. If creating a combined `NOTICE`, make sure no dependency's attribution is omitted.

## 10. Packaging with `duplicate=fail` After Resolving Conflicts

Once dependencies are unpacked separately, service descriptors merged, and unwanted metadata filtered out, build the final JAR from multiple filesets. `duplicate="fail"` catches any remaining duplicates outside those explicitly handled.

Example packaging skeleton:

```xml
<target name="fat-jar" depends="merge-codec-service">
    <mkdir dir="dist"/>

    <jar destfile="dist/app-all.jar" duplicate="fail">
        <!-- Application classes and resources. -->
        <fileset dir="build/classes" casesensitive="false">
            <exclude name="META-INF/MANIFEST.MF"/>
            <exclude name="META-INF/INDEX.LIST"/>
            <exclude name="META-INF/services/**"/>
            <exclude name="**/module-info.class"/>
        </fileset>

        <!-- Contents of first dependency. -->
        <fileset dir="build/unpacked/codec-api" casesensitive="false">
            <exclude name="META-INF/MANIFEST.MF"/>
            <exclude name="META-INF/INDEX.LIST"/>
            <exclude name="META-INF/*.SF"/>
            <exclude name="META-INF/*.RSA"/>
            <exclude name="META-INF/*.DSA"/>
            <exclude name="META-INF/*.EC"/>
            <exclude name="META-INF/SIG-*"/>
            <exclude name="META-INF/services/**"/>
            <exclude name="**/module-info.class"/>
        </fileset>

        <!-- Contents of second dependency. -->
        <fileset dir="build/unpacked/codec-json" casesensitive="false">
            <exclude name="META-INF/MANIFEST.MF"/>
            <exclude name="META-INF/INDEX.LIST"/>
            <exclude name="META-INF/*.SF"/>
            <exclude name="META-INF/*.RSA"/>
            <exclude name="META-INF/*.DSA"/>
            <exclude name="META-INF/*.EC"/>
            <exclude name="META-INF/SIG-*"/>
            <exclude name="META-INF/services/**"/>
            <exclude name="**/module-info.class"/>
        </fileset>

        <!-- Service descriptors concatenated into one file. -->
        <fileset dir="build/merged-services">
            <include name="META-INF/services/**"/>
        </fileset>

        <manifest>
            <attribute name="Main-Class" value="com.example.app.Main"/>
        </manifest>
    </jar>
</target>
```

This illustrates two dependencies; add similar filesets for remaining dependencies. `duplicate="fail"` stops the build if two sources still contribute the same entry name, including classes or resources without an established resolution policy.

In the example, `META-INF/services/**` is excluded from original sources so the merged file is the single source of truth. The new manifest declares only `Main-Class`; if the application requires other manifest attributes, add them intentionally.

## 11. Complete Build Example with Two Dependencies and One Service

The example below combines compiling the application, unpacking two libraries, merging a known service descriptor, and creating a fat JAR. Assumptions:

- `lib/codec-api.jar` and `lib/codec-json.jar` exist.
- Both dependencies may contain the `com.example.spi.Codec` descriptor.
- `build/classes` holds application classes and resources.
- The main class is `com.example.app.Main`.

```xml
<project name="fat-app" default="package" basedir=".">
    <property name="lib.dir" location="${basedir}/lib"/>
    <property name="classes.dir" location="${basedir}/build/classes"/>
    <property name="unpack.dir" location="${basedir}/build/unpacked"/>
    <property name="services.dir" location="${basedir}/build/merged-services"/>
    <property name="dist.dir" location="${basedir}/dist"/>

    <target name="init">
        <mkdir dir="${classes.dir}"/>
        <mkdir dir="${dist.dir}"/>
    </target>

    <target name="compile" depends="init">
        <javac srcdir="src/main/java"
               destdir="${classes.dir}"
               encoding="UTF-8"
               includeantruntime="false">
            <classpath>
                <fileset dir="${lib.dir}">
                    <include name="*.jar"/>
                </fileset>
            </classpath>
        </javac>
        <copy todir="${classes.dir}">
            <fileset dir="src/main/resources">
                <include name="**/*"/>
            </fileset>
        </copy>
    </target>

    <target name="unpack-dependencies" depends="compile">
        <delete dir="${unpack.dir}"/>
        <mkdir dir="${unpack.dir}/codec-api"/>
        <mkdir dir="${unpack.dir}/codec-json"/>

        <unzip src="${lib.dir}/codec-api.jar"
               dest="${unpack.dir}/codec-api"/>
        <unzip src="${lib.dir}/codec-json.jar"
               dest="${unpack.dir}/codec-json"/>
    </target>

    <target name="merge-services" depends="unpack-dependencies">
        <delete dir="${services.dir}"/>
        <mkdir dir="${services.dir}/META-INF/services"/>

        <concat destfile="${services.dir}/META-INF/services/com.example.spi.Codec"
                encoding="UTF-8"
                outputencoding="UTF-8"
                fixlastline="true">
            <fileset dir="${unpack.dir}/codec-api/META-INF/services"
                     erroronmissingdir="false">
                <include name="com.example.spi.Codec"/>
            </fileset>
            <fileset dir="${unpack.dir}/codec-json/META-INF/services"
                     erroronmissingdir="false">
                <include name="com.example.spi.Codec"/>
            </fileset>
            <fileset dir="${classes.dir}/META-INF/services"
                     erroronmissingdir="false">
                <include name="com.example.spi.Codec"/>
            </fileset>
        </concat>
    </target>

    <target name="package" depends="merge-services">
        <jar destfile="${dist.dir}/app-all.jar" duplicate="fail">
            <fileset dir="${classes.dir}" casesensitive="false">
                <exclude name="META-INF/MANIFEST.MF"/>
                <exclude name="META-INF/INDEX.LIST"/>
                <exclude name="META-INF/services/**"/>
                <exclude name="**/module-info.class"/>
            </fileset>

            <fileset dir="${unpack.dir}/codec-api" casesensitive="false">
                <exclude name="META-INF/MANIFEST.MF"/>
                <exclude name="META-INF/INDEX.LIST"/>
                <exclude name="META-INF/*.SF"/>
                <exclude name="META-INF/*.RSA"/>
                <exclude name="META-INF/*.DSA"/>
                <exclude name="META-INF/*.EC"/>
                <exclude name="META-INF/SIG-*"/>
                <exclude name="META-INF/services/**"/>
                <exclude name="**/module-info.class"/>
            </fileset>

            <fileset dir="${unpack.dir}/codec-json" casesensitive="false">
                <exclude name="META-INF/MANIFEST.MF"/>
                <exclude name="META-INF/INDEX.LIST"/>
                <exclude name="META-INF/*.SF"/>
                <exclude name="META-INF/*.RSA"/>
                <exclude name="META-INF/*.DSA"/>
                <exclude name="META-INF/*.EC"/>
                <exclude name="META-INF/SIG-*"/>
                <exclude name="META-INF/services/**"/>
                <exclude name="**/module-info.class"/>
            </fileset>

            <fileset dir="${services.dir}">
                <include name="META-INF/services/**"/>
            </fileset>

            <manifest>
                <attribute name="Main-Class" value="com.example.app.Main"/>
            </manifest>
        </jar>
    </target>

    <target name="clean">
        <delete dir="${basedir}/build"/>
        <delete dir="${dist.dir}"/>
    </target>
</project>
```

The example assumes `src/main/resources` exists. If there are no resources, omit the copy step. If dependencies introduce additional service interfaces, add a separate `<concat>` per descriptor or use a general transformer. If a descriptor does not exist in any source, do not create an empty file for it.

`<concat>` appends contents without removing duplicate provider lines. If the same provider appears multiple times and the project needs a unique list, add a normalization/deduplication step before creating the archive.

## 12. Why Strip Old Signatures and Re-Sign the Fat JAR?

When a JAR is signed, the signing tool generates metadata in `META-INF` to verify archive contents. Merging alters the entry set and may change the manifest, modify resources, or merge files. Signatures from component JARs no longer accurately describe the fat JAR's contents.

Therefore, the proper sequence is:

1. Unpack dependencies.
2. Exclude each dependency's manifest and signature files from merged contents.
3. Merge resources and build the final fat JAR.
4. If release policy requires signing, sign the final fat JAR with the project's release key.
5. Publish the artifact and corresponding verification info.

Do not retain `.SF`, `.RSA`, `.DSA`, or `.EC` files from dependencies in the fat JAR. They can no longer verify the new archive and may cause the JVM or security tools to throw signature errors.

Even if the application does not require signing the JAR, old signatures must still be stripped. If signing is required, use a tool such as `jarsigner` after merging:

```bash
jarsigner -keystore release-keystore.p12 \
          -storetype PKCS12 \
          dist/app-all.jar release-key
```

This only illustrates syntax. Key and password management must use secure secret mechanisms of your release environment; never hardcode passwords in `build.xml`, logged command lines, or the repository.

## 13. Fat JAR Manifest

A JAR run with `java -jar` needs a manifest declaring the main class:

```xml
<manifest>
    <attribute name="Main-Class" value="com.example.app.Main"/>
</manifest>
```

Do not copy dependency manifests verbatim into the fat JAR. Component manifests may carry `Main-Class`, `Class-Path`, package sealing, or library-specific attributes. The fat JAR needs a manifest tailored to the released application.

If the fat JAR contains entries from multi-release JARs, preserve the `META-INF/versions/<n>/...` structure and set the attribute:

```xml
<attribute name="Multi-Release" value="true"/>
```

Only set `Multi-Release: true` when the final archive actually contains multi-release versioned classes/resources in a valid structure. Do not set it simply because one dependency's manifest had it if those entries were excluded.

Package-level manifest sections, such as `Sealed: true`, also require separate review. Merging multiple libraries can alter package boundaries and affect package sealing. Do not carry over dependency sections into the new manifest without confirming they remain valid.

## 14. Module Descriptors and Fat JAR Limitations

A modular library may contain `module-info.class`. When merging multiple modules into one JAR, multiple module descriptors cannot coexist at the same location. Traditional fat JARs are normally run on the classpath and do not represent a unified JPMS module.

The packaging fileset example excludes:

```xml
<exclude name="**/module-info.class"/>
```

This pattern also excludes module descriptors inside `META-INF/versions` trees if present. If running on the module path is required, you must design a new module descriptor for the combined application and verify encapsulation, package exports, service uses/provides, and dependencies. That is a separate modularization task, not just file merging.

## 15. Inspecting the Fat JAR After Creation

Do not merely check that the JAR file exists. Verify that the archive contains the required application classes, dependencies, manifest, and service descriptors.

List contents:

```bash
jar tf dist/app-all.jar
```

Check the manifest:

```bash
jar xf dist/app-all.jar META-INF/MANIFEST.MF
```

Open `META-INF/MANIFEST.MF` and verify `Main-Class` is correct. When running in a test directory, check:

```bash
java -jar dist/app-all.jar
```

If the application uses SPI, add an integration test invoking `ServiceLoader`:

```java
ServiceLoader<Codec> codecs = ServiceLoader.load(Codec.class);
for (Codec codec : codecs) {
    System.out.println(codec.getClass().getName());
}
```

The output must list every expected provider. If only one provider appears, inspect the contents of `META-INF/services/com.example.spi.Codec` inside the fat JAR.

If the JAR was re-signed, verify the signature with:

```bash
jarsigner -verify -verbose -certs dist/app-all.jar
```

If the artifact is unsigned, no old signature files from dependencies should remain. You can list `META-INF` inside the JAR to confirm.

## 16. Common Errors

| Symptom | Common Cause | Resolution |
|---|---|---|
| `java -jar` cannot find main class | Manifest missing or has wrong `Main-Class` | Create a new manifest for the fat JAR |
| An SPI provider disappears | Only one `META-INF/services` file kept on collision | Merge descriptors across all dependencies and the application |
| JVM throws signature error | Retained old `.SF`, `.RSA`, `.DSA`, or `.EC` files | Strip dependency signatures; re-sign the fat JAR if needed |
| Archive has multiple entries with same name | Used `add` policy or duplicates unhandled | Use `duplicate="fail"` to detect and resolve each conflict |
| Configuration resource lost | `preserve` kept wrong copy or one file overwrote another | Designate source precedence or merge according to format |
| Build fails on duplicate LICENSE/NOTICE | Multiple dependencies share the same metadata path | Rename/separate or build a combined notice while keeping required texts |
| JAR has invalid `INDEX.LIST` | Carried old index from dependency into new archive | Remove old index and regenerate only if actually needed |
| Modular app fails on module path | Multiple `module-info.class` files cannot be merged as-is | Design a new module descriptor or distribute separate modular artifacts |
| Spring/Log4j plugins not discovered | Specialized metadata resource overwritten | Use a transformer compatible with the framework and version |

## 17. Practice Exercises

1. Create two small JAR libraries, each containing a class and a configuration resource at the same path.
2. Use `<unzip>` to unpack each dependency into a separate directory.
3. Build a fat JAR using filesets with `duplicate="fail"` enabled; observe the build catching the duplicate resource.
4. Decide which resource to keep or create an appropriate merge rule, then rerun.
5. Create two providers for the same service interface and add a `META-INF/services` descriptor to each JAR.
6. Use `<concat>` to produce a merged descriptor, repackage, and verify with `ServiceLoader`.
7. Add dummy signature files or inspect a signed dependency; ensure signature metadata is excluded from the fat JAR.
8. Create a new manifest with `Main-Class` and run via `java -jar`.
9. Add another duplicate resource such as `META-INF/NOTICE`, then preserve contents from both libraries using explicit rules.
10. Inspect final contents with `jar tf`, test SPI, and run the application in a production-like environment.

## 18. Principles for Designing a JAR Merging Pipeline

Keep dependencies in separate unpacked directories until you have decided how to handle each entry type. Strip old manifests, signatures, and indexes; create a fresh manifest for the application. Merge service descriptors per service interface. For other resources, select or transform according to format rather than relying on file write order. Preserve licenses/notices and use `duplicate="fail"` to catch remaining conflicts.

A fat JAR is reliable only when internal contents are merged according to the semantics of each file type. An archive built without errors is not guaranteed to run properly; verify the manifest, SPI, resources, signatures, and runtime behavior before releasing.