# Reading Version Information via `JarFile` and `JarEntry`

A multi-release JAR allows a library to package multiple implementations of the same class or resource inside a single JAR file. The JVM selects the version matching the Java runtime in use. This mechanism lets a library use newer APIs on newer JDKs while keeping a base implementation for older runtimes.

Since Java 9, **JarFile** provides APIs to open a JAR for a specific Java version, check whether the JAR is multi-release, and look up entries according to the chosen version. **JarEntry** describes a file inside the JAR, including its entry name, size, timestamp, CRC, and other metadata.

Distinguish three kinds of version information:

- **Runtime version used to read the JAR:** configured via **Runtime.Version** and readable via **JarFile.getVersion()**.
- **Physical version of the selected entry:** starting in Java 10, inspectable via **JarEntry.getRealName()**.
- **Release version of the library:** typically declared separately in the manifest, such as **Implementation-Version**.

These three values have different meanings. Do not use **JarFile.getVersion()** to read the library's release version.

## 1. Structure of a Multi-Release JAR

A multi-release JAR contains base entries and alternative entries organized by Java version:

~~~text
sample.jar
├── META-INF/
│   └── MANIFEST.MF
├── demo/
│   └── version.txt
└── META-INF/
    └── versions/
        ├── 9/
        │   └── demo/
        │       └── version.txt
        └── 17/
            └── demo/
                └── version.txt
~~~

The manifest must contain the attribute:

~~~text
Manifest-Version: 1.0
Multi-Release: true
Implementation-Version: 3.2.1
~~~

Meaning:

- **demo/version.txt** is the base entry, used by runtimes that do not match an alternative entry.
- **META-INF/versions/9/demo/version.txt** is the entry for Java 9 and later.
- **META-INF/versions/17/demo/version.txt** is the entry for Java 17 and later.
- **Multi-Release: true** marks the JAR as supporting the multi-release mechanism.
- **Implementation-Version** is the release version string declared by the library author.

When opening the JAR with target version `V`, Java selects the entry with the highest version not exceeding `V`. If no matching alternative entry exists, the base entry is used.

Example with a JAR containing a base entry, version 9, and version 17:

| Target version | Selected entry | Content |
|---:|---|---|
| 8 | Base entry | `base` |
| 9 | Version 9 | `version-9` |
| 17 | Version 17 | `version-17` |
| 24 | Version 17 | `version-17` |

Runtime 24 still selects the version 17 entry because it is the highest packaged version not exceeding 24.

## 2. `JarFile` and `Runtime.Version` Since Java 9

Java 9 added a constructor accepting **Runtime.Version**:

~~~java
JarFile(File file,
        boolean verify,
        int mode,
        Runtime.Version version)
~~~

Parameters:

- **file:** the JAR file to open.
- **verify:** enables or disables JAR signature verification.
- **mode:** `ZipFile` open mode, typically **ZipFile.OPEN_READ**.
- **version:** the Java version `JarFile` uses to create the multi-release view.

Example:

~~~java
Runtime.Version target = Runtime.Version.parse("17");

try (JarFile jar = new JarFile(
        new File("sample.jar"),
        true,
        ZipFile.OPEN_READ,
        target)) {
    // Read the JAR from the Java 17 perspective.
}
~~~

**Runtime.Version.parse("17")** creates an object describing Java 17. Specifying the target explicitly makes tests reproducible on machines running newer runtimes.

To use the current runtime version, call:

~~~java
Runtime.Version target = JarFile.runtimeVersion();
~~~

To always read base entries, use:

~~~java
Runtime.Version target = JarFile.baseVersion();
~~~

**baseVersion()** represents the base view of the JAR, corresponding to version 8. Both **runtimeVersion()** and **baseVersion()** are Java 9 APIs.

### 2.1. `getVersion()`

~~~java
Runtime.Version version = jar.getVersion();
~~~

**getVersion()** returns the version that `JarFile` is configured to process. It indicates the version view of that JAR open call.

For example, when opening `JarFile` with target 24:

~~~java
JarFile jar = new JarFile(
    file, true, ZipFile.OPEN_READ,
    Runtime.Version.parse("24"));

System.out.println(jar.getVersion());
~~~

The result is **24**, even when the actual selected entry sits inside **META-INF/versions/17**.

Therefore, **getVersion() does not tell you which version directory a specific entry came from**. It returns the configured target version of the `JarFile`.

### 2.2. `isMultiRelease()`

~~~java
boolean multiRelease = jar.isMultiRelease();
~~~

This method reports whether the JAR manifest declares **Multi-Release: true**.

Check this value when a program needs to distinguish ordinary JARs from multi-release JARs:

~~~java
if (!jar.isMultiRelease()) {
    System.out.println("This JAR is not multi-release.");
}
~~~

If the JAR is not marked multi-release, directories under **META-INF/versions/** are not used as alternative entries in the versioned view.

### 2.3. `getJarEntry()`

~~~java
JarEntry entry = jar.getJarEntry("demo/version.txt");
~~~

When `JarFile` is opened with a target version and the JAR has **Multi-Release: true**, this method looks up the entry in the selected version view.

The name passed in is the logical entry name, not the physical path under **META-INF/versions/**.

Example:

- Looking up **demo/version.txt** with target 9 reads the version 9 entry if it exists.
- Looking up the same name with target 17 reads the version 17 entry if present.
- With target 24, the version 17 entry continues to be selected if no newer matching version exists.

If the entry does not exist in the selected view, the result is **null**. Check for null before reading its contents.

## 3. Reading Metadata via `JarEntry`

**JarEntry** represents an entry inside a JAR. After obtaining an entry with **getJarEntry()**, you can inspect metadata before reading its contents.

Commonly used methods:

| Method | Information |
|---|---|
| **getName()** | Logical name of the entry in the active view |
| **getSize()** | Uncompressed content size in bytes |
| **getCompressedSize()** | Compressed size |
| **getCrc()** | CRC value of the entry |
| **getMethod()** | Storage method, e.g., `STORED` or `DEFLATED` |
| **getTime()** | Entry modification timestamp |
| **isDirectory()** | Whether the entry is a directory |
| **getAttributes()** | Per-entry manifest attributes |

Example:

~~~java
System.out.println("name=" + entry.getName());
System.out.println("size=" + entry.getSize());
System.out.println("compressed-size=" + entry.getCompressedSize());
System.out.println("crc=" + entry.getCrc());
System.out.println("method=" + entry.getMethod());
System.out.println("time=" + entry.getTime());
~~~

**getSize()** and **getCompressedSize()** return byte counts. Do not confuse byte size with character count when an entry contains UTF-8 text.

Some metadata fields may be unknown and return negative values depending on the entry and data source. Do not rely on a single metadata value as proof that the content was read successfully.

### 3.1. Reading the manifest and release version

**JarFile.getVersion()** is the target version used to select entries. To read the library's release version, read the manifest:

~~~java
Manifest manifest = jar.getManifest();

String implementationVersion = manifest == null
    ? null
    : manifest.getMainAttributes().getValue(
        Attributes.Name.IMPLEMENTATION_VERSION);

System.out.println("implementation-version="
    + implementationVersion);
~~~

For example, if the manifest contains:

~~~text
Implementation-Version: 3.2.1
~~~

then the output is:

~~~text
implementation-version=3.2.1
~~~

This is the version declared by the developer. It does not change automatically based on the running JDK.

To read attributes specific to an entry, use:

~~~java
Attributes attributes = entry.getAttributes();

String buildVariant = attributes == null
    ? null
    : attributes.getValue("Build-Variant");
~~~

These attributes come from the corresponding section of the manifest. If the manifest has no section for the entry, **getAttributes()** may return `null`.

### 3.2. Reading entry contents

You can obtain an `InputStream` from `JarFile`:

~~~java
try (InputStream input = jar.getInputStream(entry)) {
    byte[] bytes = input.readAllBytes();
    String content = new String(bytes, StandardCharsets.UTF_8);
    System.out.println(content);
}
~~~

Use the charset matching the content. The example above assumes the file is UTF-8 encoded.

Use try-with-resources for both **JarFile** and **InputStream** so file handles and streams are closed upon completion.

## 4. Complete Java 9 Example

The following example uses only APIs available since Java 9. It opens a multi-release JAR for a target version, reads metadata, reads the release version from the manifest, and reads the selected entry's contents.

File **src/InspectJar.java**:

~~~java
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.jar.Attributes;
import java.util.jar.JarEntry;
import java.util.jar.JarFile;
import java.util.jar.Manifest;
import java.util.zip.ZipFile;

public final class InspectJar {
    public static void main(String[] args) throws IOException {
        Runtime.Version target =
            Runtime.Version.parse(args[1]);

        try (JarFile jar = new JarFile(
                new File(args[0]),
                true,
                ZipFile.OPEN_READ,
                target)) {

            System.out.println(
                "configured-version=" + jar.getVersion());

            System.out.println(
                "multi-release=" + jar.isMultiRelease());

            Manifest manifest = jar.getManifest();

            String implementationVersion = manifest == null
                ? null
                : manifest.getMainAttributes().getValue(
                    Attributes.Name.IMPLEMENTATION_VERSION);

            System.out.println(
                "implementation-version=" + implementationVersion);

            JarEntry entry = jar.getJarEntry("demo/version.txt");

            if (entry == null) {
                throw new IllegalStateException(
                    "Missing entry: demo/version.txt");
            }

            System.out.println("entry-name=" + entry.getName());
            System.out.println("entry-size=" + entry.getSize());

            try (InputStream input = jar.getInputStream(entry)) {
                String content = new String(
                    input.readAllBytes(),
                    StandardCharsets.UTF_8);

                System.out.println("entry-content=" + content);
            }
        }
    }
}
~~~

### 4.1. Creating the sample JAR

Create the directory structure:

~~~text
base/
└── demo/
    └── version.txt

v9/
└── META-INF/
    └── versions/
        └── 9/
            └── demo/
                └── version.txt

v17/
└── META-INF/
    └── versions/
        └── 17/
            └── demo/
                └── version.txt
~~~

File contents:

~~~text
base/demo/version.txt:
base

v9/META-INF/versions/9/demo/version.txt:
version-9

v17/META-INF/versions/17/demo/version.txt:
version-17
~~~

Create **manifest.mf**:

~~~text
Manifest-Version: 1.0
Multi-Release: true
Implementation-Version: 3.2.1
~~~

Create the JAR from the project root directory:

~~~bash
jar --create --file sample.jar --manifest manifest.mf   -C base .   -C v9 META-INF/versions/9   -C v17 META-INF/versions/17
~~~

This command packages the base entry and the two alternative entries into the same JAR.

### 4.2. Compiling and running

Compile against Java 9 APIs:

~~~bash
javac --release 9 -d out src/InspectJar.java
~~~

Run the program with target version 17:

~~~bash
java -cp out InspectJar sample.jar 17
~~~

Stdout output:

~~~text
configured-version=17
multi-release=true
implementation-version=3.2.1
entry-name=demo/version.txt
entry-size=10
entry-content=version-17
~~~

The output shows:

- `JarFile` was configured for target version 17.
- The JAR is marked multi-release.
- The release version in the manifest is `3.2.1`.
- The logical entry **demo/version.txt** was selected from version 17.
- The actual content read is **version-17**.

You can change the target argument to 8, 9, or 24 to observe different selections. With this sample JAR, target 8 reads **base**, target 9 reads **version-9**, and target 24 still reads **version-17**.

## 5. Java 10+ APIs: Viewing Physical Names and Versioned Streams

Java 10 added two useful APIs when inspecting multi-release JARs:

- **JarEntry.getRealName()** returns the physical name of the entry in the JAR file.
- **JarFile.versionedStream()** returns a stream of entries in the selected multi-release view.

Example:

~~~java
try (JarFile jar = new JarFile(
        file,
        true,
        ZipFile.OPEN_READ,
        Runtime.Version.parse("24"))) {

    JarEntry entry = jar.getJarEntry("demo/version.txt");

    System.out.println("logical-name=" + entry.getName());
    System.out.println("physical-name=" + entry.getRealName());

    JarEntry selected = jar.versionedStream()
        .filter(candidate ->
            candidate.getName().equals("demo/version.txt"))
        .findFirst()
        .orElseThrow();

    System.out.println(
        "versioned-stream-real-name=" + selected.getRealName());
}
~~~

With the sample JAR containing version 9 and 17 entries, output for target 24:

~~~text
logical-name=demo/version.txt
physical-name=META-INF/versions/17/demo/version.txt
versioned-stream-real-name=META-INF/versions/17/demo/version.txt
~~~

The logical name is the name the application uses for lookup. The physical name indicates which file inside the archive was selected.

### 5.1. Distinguishing `stream()` from `versionedStream()`

Since Java 10:

- **stream()** iterates over physical entries in the archive, including base entries and entries under **META-INF/versions/**.
- **versionedStream()** iterates over the effective view of the JAR for the target version; alternative entries are resolved for their corresponding logical names.

For example, with the sample JAR, **stream()** can list:

~~~text
demo/version.txt
META-INF/versions/9/demo/version.txt
META-INF/versions/17/demo/version.txt
~~~

Whereas **versionedStream()** provides only the selected entry for the logical name **demo/version.txt** under the target 24 view—namely the version 17 entry.

### 5.2. Java 9 compatibility note

**getRealName()** and **versionedStream()** are not part of the Java 9 API. Both were added in Java 10.

If a project must compile with **--release 9**, use Java 9 APIs such as:

- The `JarFile` constructor taking **Runtime.Version**.
- **JarFile.getVersion()**.
- **JarFile.isMultiRelease()**.
- **JarFile.getJarEntry()**.
- **JarFile.getManifest()**.

Do not call **getRealName()** or **versionedStream()** in source code targeting Java 9. You can place such advanced inspection code in a source set or module requiring Java 10 or later.

## 6. Common Confusions

### 6.1. Confusing `getVersion()` with `Implementation-Version`

**jar.getVersion()** returns the target version that `JarFile` is processing.

**Implementation-Version** is a manifest attribute declared by the library developer.

For instance, target Java 24 may read an entry from version directory 17 while the manifest still states `Implementation-Version` `3.2.1`.

### 6.2. Confusing logical name with physical name

**entry.getName()** in a versioned view can be:

~~~text
demo/version.txt
~~~

Since Java 10, **entry.getRealName()** can return:

~~~text
META-INF/versions/17/demo/version.txt
~~~

These are two representations of the same selected entry, not two distinct files in the application's view.

### 6.3. Forgetting the `Multi-Release` attribute

Simply creating **META-INF/versions/9/** or **META-INF/versions/17/** is not enough. The manifest must contain:

~~~text
Multi-Release: true
~~~

Without this attribute, the runtime does not treat those entries as multi-release JAR alternatives.

### 6.4. Passing the wrong name during lookup

When calling **getJarEntry()** to obtain an entry via the versioned view, pass the logical name:

~~~java
jar.getJarEntry("demo/version.txt");
~~~

Do not pass a physical path prefixed with **META-INF/versions/** if your goal is to let `JarFile` select the matching version automatically.

### 6.5. Not checking for a null entry

If the JAR does not contain the requested entry in the selected view, **getJarEntry()** returns `null`. Check for null before calling **getInputStream()** or reading metadata.

### 6.6. Forgetting to close `JarFile` and streams

`JarFile` holds file resources. Use try-with-resources to avoid leaking open file handles, especially on Windows when the application later needs to replace or delete the JAR.

### 6.7. Misunderstanding signature metadata

If you need to inspect **getCertificates()** or **getCodeSigners()**, open `JarFile` with signature verification enabled and read the entire entry content. Certificate/signer information becomes available only after the entry has been completely read and verified. Simply opening the JAR or obtaining a `JarEntry` is not enough to conclude that the entry is verified.

## 7. Checklist When Reading JAR Versions and Metadata

- Determine whether you need `JarFile`'s target version or the library's release version.
- Check **JarFile.isMultiRelease()**.
- Choose an explicit target via **Runtime.Version.parse()** when reproducible testing is needed.
- Use **JarFile.getVersion()** to record the configured version view.
- Pass the logical name to **JarFile.getJarEntry()** to retrieve the appropriate entry.
- Check for `null` before reading the entry.
- Use **JarEntry.getSize()**, **getCrc()**, **getMethod()**, and related metadata when inspecting files.
- Use **JarFile.getManifest()** to read **Implementation-Version**.
- Use **JarEntry.getRealName()** and **JarFile.versionedStream()** when the application requires Java 10 or later.
- Close `JarFile` and `InputStream` using try-with-resources.
- When verifying signatures, enable verification and read the entire entry before retrieving certificates/signers.

**Usage principle:** `JarFile` determines the version view of a multi-release JAR; `JarEntry` describes the selected entry. Since Java 9, you can select a target version and read the corresponding entry. Since Java 10, **getRealName()** and **versionedStream()** make physical names and the versioned view clearer to observe. Runtime version, entry physical version, and manifest release version are three distinct pieces of information.