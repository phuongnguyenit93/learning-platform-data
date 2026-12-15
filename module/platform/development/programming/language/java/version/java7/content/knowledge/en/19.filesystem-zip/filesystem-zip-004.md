# Accessing a ZIP or JAR as a Path Tree with Java NIO

## 1. Introduction: One File Containing an Entire File Tree

Normally, a `.zip` or `.jar` file appears as just **one file** on disk. Inside, however, its contents can be organized into directories and files:

~~~text
bundle.zip
├── readme.txt
├── docs/
│   └── notes.txt
└── src/
    └── Main.java
~~~

Java NIO.2 provides the ZIP File System Provider so that archive can be treated as a standalone **`FileSystem`**. After opening it with `FileSystems.newFileSystem`, you can use familiar APIs such as `Path`, `Files.walk`, `Files.readString`, `Files.copy`, `Files.writeString`, and `Files.delete` to operate on individual entries **without extracting the entire ZIP to a temporary directory**.

Conceptual example:

~~~java
try (FileSystem zipfs =
             FileSystems.newFileSystem(zipPath, Map.of())) {
    Path root = zipfs.getPath("/");
    Path file = root.resolve("docs/notes.txt");

    if (Files.isRegularFile(file)) {
        String content =
                Files.readString(file, StandardCharsets.UTF_8);
    }
}
~~~

This snippet is **inside a method**, with `zipPath` as the `Path` of the external archive file; it requires importing `java.nio.file.*`, `java.nio.charset.StandardCharsets`, and `java.util.Map`. It is not a standalone runnable class. The archive must exist and the provider must support the format. `FileSystem` is a resource that must be closed in try-with-resources.

### Lesson Objectives

- Distinguish the **Path of a ZIP/JAR file on disk** from the **Path of an entry inside the ZIP/JAR**.
- Open an existing archive, create a new archive when needed, and obtain the `/` root of the ZIP filesystem.
- Traverse the entire entry tree with `Files.walk`; list a single directory with `Files.list` or `DirectoryStream`.
- Read/write text with an explicit charset; copy binary data between the regular filesystem and the ZIP filesystem.
- Open a JAR via a `jar:`-scheme URI, inspect `META-INF/MANIFEST.MF`, and distinguish this from `JarFile`.
- Move/delete entries, manage resource lifetimes, and handle errors when using a `Path` after closing the `FileSystem`.
- Understand `create`, `encoding`, `compressionMethod`, `releaseVersion` settings, and differences between JDK 17 and Java SE 26 documentation regarding `accessMode`.
- Recognize provider limitations, entry names containing `.`/`..`, ZIP Slip/ZIP bomb risks, JAR signatures, and improper use of `toFile()`.
- Run standalone Java 17+ programs yourself to verify exact stdout.

**Version note:** The ZIP filesystem provider was introduced in **JDK 7** and remains in modern JDKs. Since Java 9, the JDK implementation is packaged in the `jdk.zipfs` module. **Standalone** examples in this lesson use Java 17+, compiled with `javac -encoding UTF-8 --release 17` and run with JDK 17 on Windows. Properties documented only in Java SE 26 are clearly distinguished and not assumed to behave identically on JDK 17.

## 2. The `FileSystemProvider`, `FileSystem`, and `Path` Model

Visualize it as:

~~~text
Default FileSystem (scheme "file")
└── C:\work\bundle.zip         <- a FILE on disk
                 |
                 | FileSystems.newFileSystem(...)
                 v
ZIP FileSystem (scheme "jar")
└── /                           <- root inside the ZIP
    ├── readme.txt
    ├── docs/
    │   └── notes.txt
    └── src/
        └── Main.java
~~~

These two accesses differ:

~~~java
Path archive = Path.of("bundle.zip");
Path inner = zipfs.getPath("/docs/notes.txt");
~~~

- `archive` belongs to the default filesystem and points to the **compressed ZIP file**.
- `inner` belongs to the ZIP filesystem and points to the **`notes.txt` entry inside** the archive.
- `Files.readAllBytes(archive)` reads the bytes of the **entire ZIP container**.
- `Files.readString(inner, UTF_8)` reads the text contents of a **single selected entry**.
- `inner.toFile()` **cannot** produce a valid `java.io.File` for the ZIP entry, because the entry is not a standalone file on the default filesystem.
- `Path.of("/docs/notes.txt")` points to the **default filesystem**, not the entry inside the ZIP, even if the path strings look alike.

Inside a ZIP, `FileSystem.getPath(String, String...)` is called via `zipfs.getPath(...)`; the root is typically `zipfs.getPath("/")`. `Files` operations accept a `Path` and delegate behavior to the corresponding provider.

### 2.1. Why Is the Scheme `jar` Even When the File Ends in `.zip`?

The current Javadoc for the `jdk.zipfs` module defines the **`jar` URI scheme** as the scheme of the ZIP FileSystem Provider. It handles both ZIP **and** JAR archives because JAR is a ZIP-based packaging format.

Do not interpret `jar:` as a command telling Java to execute a JAR. It is an identifier for a filesystem provider. Running an executable JAR, reading its manifest, and verifying signatures are separate tasks.

Source: [Oracle Java SE 26 — jdk.zipfs](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.zipfs/module-summary.html).

## 3. Ways to Open and Create a ZIP/JAR

### 3.1. Opening an Existing Archive by `Path`

~~~java
Path zipFile = Path.of("report.zip");

try (FileSystem fs =
             FileSystems.newFileSystem(zipFile, Map.of())) {
    Path root = fs.getPath("/");
    // Traverse and read entries inside the archive.
}
~~~

This is an illustrative snippet inside a method. `Map.of()` is an empty configuration environment, usable in Java 17 examples. `create=true` is unnecessary when you want missing archives to be rejected.

### 3.2. Creating a New ZIP When the File Does Not Exist

~~~java
try (FileSystem fs = FileSystems.newFileSystem(
        zipFile, Map.of("create", "true"))) {
    Files.createDirectories(fs.getPath("/docs"));
    Files.writeString(
            fs.getPath("/docs/readme.txt"),
            "Xin chào ZIP", StandardCharsets.UTF_8);
}
~~~

ZipFS's `create=true` property **creates the archive if the file does not exist**. It does not delete an existing archive, nor does it automatically create all parent directories of the **outer ZIP file**. A safe approach when creating a dedicated archive is to pick a new filename inside an application-managed directory and handle I/O/collision errors.

### 3.3. Opening by `URI` with the `jar:` Scheme

~~~java
URI uri = URI.create("jar:" + zipFile.toUri());

try (FileSystem fs =
             FileSystems.newFileSystem(uri, Map.of())) {
    Path root = fs.getPath("/");
}
~~~

This is an illustrative snippet; import `java.net.URI`. Using `zipFile.toUri()` converts the OS path into a properly escaped file URI, avoiding issues with manually concatenating `jar:file:/...` from Windows paths containing spaces or special characters.

**Common pitfall:** If a `FileSystem` is already open and registered under a URI, creating a duplicate instance with the same identifier can throw `FileSystemAlreadyExistsException`. Do not casually open/close the same archive across multiple components without a clear owner.

## 4. Example 1 — Creating a ZIP, Walking the Tree, and Reopening

Create `ZipCreateDemo.java`:

~~~java
import java.nio.file.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.stream.*;

public class ZipCreateDemo {
    public static void main(String[] args) throws Exception {
        Path folder =
                Files.createTempDirectory("zip-create-");
        Path archive = folder.resolve("sample.zip");

        try {
            try (FileSystem fs = FileSystems.newFileSystem(
                    archive, Map.of("create", "true"))) {
                Path docs = fs.getPath("/docs");
                Files.createDirectories(docs);

                Files.writeString(
                        docs.resolve("notes.txt"),
                        "xin chao", StandardCharsets.UTF_8);
                Files.writeString(
                        fs.getPath("/readme.txt"),
                        "README", StandardCharsets.UTF_8);

                List<String> entries;
                try (Stream<Path> s = Files.walk(fs.getPath("/"))) {
                    entries = s.map(Path::toString)
                            .sorted()
                            .collect(Collectors.toList());
                }

                System.out.println("entries=" +
                        String.join(",", entries));
                System.out.println("fsScheme=" +
                        fs.provider().getScheme());
            }

            System.out.println("archiveExists=" +
                    Files.isRegularFile(archive));

            try (FileSystem fs =
                         FileSystems.newFileSystem(
                                 archive, Map.of())) {
                System.out.println("reopenedText=" +
                        Files.readString(
                                fs.getPath("/docs/notes.txt"),
                                StandardCharsets.UTF_8));
            }
        } finally {
            Files.deleteIfExists(archive);
            Files.deleteIfExists(folder);
        }
    }
}
~~~

Run in the directory containing the source file:

~~~bash
javac -encoding UTF-8 --release 17 ZipCreateDemo.java
java ZipCreateDemo
~~~

Verified stdout:

~~~text
entries=/,/docs,/docs/notes.txt,/readme.txt
fsScheme=jar
archiveExists=true
reopenedText=xin chao
~~~

**Analysis:**

1. Initially the ZIP file does not exist; `create=true` causes the provider to create the archive.
2. `fs.getPath("/docs")` is a directory **inside the archive**, not a folder on disk.
3. `Files.createDirectories` creates the ZIP directory path before writing content.
4. `Files.walk(fs.getPath("/"))` starts at root and returns both file and directory entries. `sorted()` makes the output deterministic.
5. `Stream<Path>` is closed via try-with-resources **before** closing the `FileSystem`.
6. Once the `FileSystem` closes, the ZIP persists on disk; reopening reads back the text.
7. `finally` cleans up the test archive after all resources are closed.

**Conclusion:** A ZIP is treated as a **`Path` tree with its own root**, which can be opened/closed and persisted through NIO APIs.

## 5. Walking the Tree and Filtering Entries: `walk`, `list`, `DirectoryStream`

| API | Scope | Notes |
| --- | --- | --- |
| `Files.walk(root)` | Recursive full tree from root | Returns `Stream<Path>` that must be closed |
| `Files.walk(root, maxDepth)` | Recursive up to depth limit | Does not automatically exclude directories |
| `Files.list(dir)` | Direct entries in `dir` | Returns `Stream<Path>` that must be closed |
| `Files.newDirectoryStream(dir)` | Direct entries | Returns `DirectoryStream<Path>` that must be closed |
| `Files.newDirectoryStream(dir,"*.txt")` | Single level, filtered by glob | Glob matches **entry name**, not recursive |

Use `Files.isRegularFile(path)` when you only want regular files and not directories. If metadata cannot be determined due to I/O, the boolean method may return `false`; when error classification is needed, use `Files.readAttributes`.

When sorted output names are needed, use `Stream.sorted()` or `Collections.sort`. Do not rely on the directory iteration order returned by a provider.

### 5.1. Creating and Handling `Path`s Inside a ZIP

~~~java
Path root = fs.getPath("/");
Path folder = root.resolve("assets");
Path entry = folder.resolve("image.png");
~~~

All of these `Path`s belong to the same `fs`. To get the final name:

~~~java
String name = entry.getFileName().toString();
~~~

yields `image.png`; however, do not use **only the filename** as a unique key across the entire tree. `/assets/image.png` and `/backup/image.png` can share a filename while being different entries.

## 6. Example 2 — Walking Multi-Level Files and Glob Filtering a Directory

Create `ZipWalkDemo.java`:

~~~java
import java.nio.file.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.stream.*;

public class ZipWalkDemo {
    public static void main(String[] args) throws Exception {
        Path folder =
                Files.createTempDirectory("zip-walk-");
        Path archive = folder.resolve("tree.zip");

        try {
            try (FileSystem fs = FileSystems.newFileSystem(
                    archive, Map.of("create", "true"))) {
                Files.createDirectories(fs.getPath("/assets"));
                Files.createDirectories(fs.getPath("/src"));
                Files.writeString(
                        fs.getPath("/assets/a.txt"),
                        "aa", StandardCharsets.UTF_8);
                Files.writeString(
                        fs.getPath("/assets/b.json"), "{}");
                Files.writeString(
                        fs.getPath("/src/Main.java"), "class Main {}");
            }

            try (FileSystem fs = FileSystems.newFileSystem(
                    archive, Map.of())) {
                List<String> files;

                try (Stream<Path> stream =
                             Files.walk(fs.getPath("/"))) {
                    files = stream
                            .filter(Files::isRegularFile)
                            .map(Path::toString)
                            .sorted()
                            .collect(Collectors.toList());
                }

                List<String> names = new ArrayList<>();
                try (DirectoryStream<Path> ds =
                             Files.newDirectoryStream(
                                     fs.getPath("/assets"),
                                     "*.txt")) {
                    for (Path path : ds) {
                        names.add(path.getFileName().toString());
                    }
                }
                Collections.sort(names);

                System.out.println("files=" +
                        String.join(",", files));
                System.out.println("txt=" +
                        String.join(",", names));
                System.out.println("rootIsDir=" +
                        Files.isDirectory(fs.getPath("/")));
            }
        } finally {
            Files.deleteIfExists(archive);
            Files.deleteIfExists(folder);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 ZipWalkDemo.java
java ZipWalkDemo
~~~

Stdout:

~~~text
files=/assets/a.txt,/assets/b.json,/src/Main.java
txt=a.txt
rootIsDir=true
~~~

**Explanation:** `Files.walk("/")` traverses `assets` and `src`, retaining only regular files. `newDirectoryStream("/assets","*.txt")` inspects only entries **directly** under `assets`. The `/` root is a directory in the archive, so `Files.isDirectory` returns `true`. Both `Stream` and `DirectoryStream` are closed before the `FileSystem` closes.

## 7. Copying Files Between the Default Filesystem and ZIP Filesystem

You can use `Files.copy` directly across the two providers:

~~~java
Path source = Path.of("source.bin");
Path destInZip = fs.getPath("/payloads/source.bin");

Files.createDirectories(destInZip.getParent());
Files.copy(source, destInZip);
~~~

This is an illustrative snippet. If the destination already exists, `Files.copy` can throw `FileAlreadyExistsException`; only use `StandardCopyOption.REPLACE_EXISTING` when overwriting is intentional. Never call `destInZip.toFile()`.

When exporting from a ZIP to an OS directory:

~~~java
Path sourceInZip = fs.getPath("/payloads/source.bin");
Path destLocal = Path.of("restored.bin");

Files.copy(sourceInZip, destLocal);
~~~

The advantage of `Files.copy` is transferring bytes without loading the entire file into RAM. This matters for binary files (images, PDFs, `.class`, compressed data) or large entries. If only text is needed, use `Files.readString`/`writeString` with an explicit charset.

### 7.1. Example 3 — Copying Binary Data Into a ZIP and Back

Create `ZipCopyDemo.java`:

~~~java
import java.nio.file.*;
import java.util.*;

public class ZipCopyDemo {
    public static void main(String[] args) throws Exception {
        Path folder =
                Files.createTempDirectory("zip-copy-");
        Path archive = folder.resolve("bytes.zip");
        Path source = folder.resolve("source.bin");
        Path out = folder.resolve("copied.bin");

        byte[] expected = new byte[]{
                0, 1, 2, 3, 127, -1
        };

        try {
            Files.write(source, expected);

            try (FileSystem fs = FileSystems.newFileSystem(
                    archive, Map.of("create", "true"))) {
                Files.createDirectories(fs.getPath("/data"));
                Files.copy(
                        source,
                        fs.getPath("/data/payload.bin"));
            }

            try (FileSystem fs = FileSystems.newFileSystem(
                    archive, Map.of())) {
                Files.copy(
                        fs.getPath("/data/payload.bin"), out);
            }

            System.out.println("sameBytes=" +
                    Arrays.equals(
                            expected, Files.readAllBytes(out)));
            System.out.println("sourceStillExists=" +
                    Files.isRegularFile(source));
        } finally {
            Files.deleteIfExists(out);
            Files.deleteIfExists(source);
            Files.deleteIfExists(archive);
            Files.deleteIfExists(folder);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 ZipCopyDemo.java
java ZipCopyDemo
~~~

Stdout:

~~~text
sameBytes=true
sourceStillExists=true
~~~

After closing and reopening the archive, the extracted bytes match the original data. Calling `Files.readAllBytes` here is solely for an **assertion on a 6-byte fixture**. In production with large files, avoid loading all bytes into memory if streaming/copying can be used.

## 8. A JAR Is Also a Tree-Structured Archive: `META-INF` and Manifest

A JAR can contain:

~~~text
application.jar
├── META-INF/
│   └── MANIFEST.MF
├── config/
│   └── app.properties
└── com/
    └── example/
        └── App.class
~~~

The ZIP `FileSystem` sees these entries as `Path`s. However, a JAR also has its own semantics:

- `META-INF/MANIFEST.MF` holds the manifest; `JarFile.getManifest()` returns structured metadata.
- A JAR may be signed; **modifying entries can invalidate signatures/digests**.
- A JAR may be a *multi-release JAR*, containing `META-INF/versions/<N>/...` paths. A version policy is needed when determining the "effective content" at runtime.
- Having a manifest **does not automatically make a JAR runnable via `java -jar`**; running requires the appropriate application/classes and attributes.

### 8.1. Example 4 — Opening a JAR by `jar:` URI Scheme and Reading the Manifest

Create `JarTreeDemo.java`:

~~~java
import java.nio.file.*;
import java.nio.charset.StandardCharsets;
import java.net.URI;
import java.util.*;
import java.util.jar.*;
import java.util.stream.*;

public class JarTreeDemo {
    public static void main(String[] args) throws Exception {
        Path folder =
                Files.createTempDirectory("jar-tree-");
        Path jar = folder.resolve("module.jar");

        try {
            URI jarUri = URI.create("jar:" + jar.toUri());

            try (FileSystem fs =
                         FileSystems.newFileSystem(
                                 jarUri, Map.of("create", "true"))) {
                Files.createDirectories(
                        fs.getPath("/META-INF"));
                Files.writeString(
                        fs.getPath("/META-INF/MANIFEST.MF"),
                        "Manifest-Version: 1.0\n\n",
                        StandardCharsets.UTF_8);
                Files.createDirectories(
                        fs.getPath("/config"));
                Files.writeString(
                        fs.getPath("/config/app.properties"),
                        "enabled=true\n", StandardCharsets.UTF_8);
            }

            try (FileSystem fs =
                         FileSystems.newFileSystem(
                                 jarUri, Map.of())) {
                List<String> entries;

                try (Stream<Path> s =
                             Files.walk(fs.getPath("/"))) {
                    entries = s.filter(Files::isRegularFile)
                            .map(Path::toString)
                            .sorted()
                            .collect(Collectors.toList());
                }

                System.out.println("entries=" +
                        String.join(",", entries));
                System.out.println("property=" +
                        Files.readString(
                                fs.getPath("/config/app.properties"),
                                StandardCharsets.UTF_8).trim());
            }

            try (JarFile jf = new JarFile(jar.toFile())) {
                System.out.println("manifestVersion=" +
                        jf.getManifest()
                                .getMainAttributes()
                                .getValue("Manifest-Version"));
            }
        } finally {
            Files.deleteIfExists(jar);
            Files.deleteIfExists(folder);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 JarTreeDemo.java
java JarTreeDemo
~~~

Stdout:

~~~text
entries=/META-INF/MANIFEST.MF,/config/app.properties
property=enabled=true
manifestVersion=1.0
~~~

In the example, ZipFS provides the path tree and `JarFile` reads manifest metadata. The sample file **is not an executable JAR** because it contains no `Main-Class`/program. Running/deployed or signed JARs should usually be **rebuilt from the build pipeline**, not edited in place through ZipFS.

## 9. Editing a ZIP with `Files.move`, `delete`, and `writeString`

`Files` operations on ZIP `Path`s follow filesystem semantics consistent with the provider:

~~~java
Path oldEntry = fs.getPath("/docs/old.txt");
Path newEntry = fs.getPath("/docs/new.txt");

Files.move(oldEntry, newEntry);
Files.delete(fs.getPath("/docs/outdated.txt"));
Files.writeString(fs.getPath("/docs/current.txt"), "new data");
~~~

This is an illustrative snippet inside a method. Editing an archive can be I/O-intensive when the provider must rewrite the ZIP; do not treat a ZIP FS as a database with full transaction isolation/rollback.

### 9.1. Example 5 — Renaming and Deleting Entries, Then Reopening

Create `ZipMoveDeleteDemo.java`:

~~~java
import java.nio.file.*;
import java.util.*;
import java.util.stream.*;

public class ZipMoveDeleteDemo {
    public static void main(String[] args) throws Exception {
        Path folder =
                Files.createTempDirectory("zip-move-");
        Path archive = folder.resolve("edit.zip");

        try {
            try (FileSystem fs = FileSystems.newFileSystem(
                    archive, Map.of("create", "true"))) {
                Files.createDirectories(
                        fs.getPath("/docs"));
                Files.writeString(
                        fs.getPath("/docs/old.txt"), "data");
                Files.writeString(
                        fs.getPath("/docs/trash.txt"), "remove");

                Files.move(
                        fs.getPath("/docs/old.txt"),
                        fs.getPath("/docs/new.txt"));
                Files.delete(
                        fs.getPath("/docs/trash.txt"));
            }

            try (FileSystem fs = FileSystems.newFileSystem(
                    archive, Map.of())) {
                System.out.println("newExists=" +
                        Files.exists(
                                fs.getPath("/docs/new.txt")));
                System.out.println("oldExists=" +
                        Files.exists(
                                fs.getPath("/docs/old.txt")));
                System.out.println("trashExists=" +
                        Files.exists(
                                fs.getPath("/docs/trash.txt")));
                System.out.println("newText=" +
                        Files.readString(
                                fs.getPath("/docs/new.txt")));
            }
        } finally {
            Files.deleteIfExists(archive);
            Files.deleteIfExists(folder);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 ZipMoveDeleteDemo.java
java ZipMoveDeleteDemo
~~~

Stdout:

~~~text
newExists=true
oldExists=false
trashExists=false
newText=data
~~~

Thus, after `zipfs` is closed and reopened, the new name persists and the old entries are gone. Modifying a **signed JAR** does not carry the same simple meaning as renaming a file in a directory: signatures may need to be regenerated.

## 10. Closing `FileSystem` and `Stream` at the Right Time

`FileSystem` is `AutoCloseable`. ZIP `Path`s are bound to that specific `FileSystem`. After `close()`, the Java `Path` still exists as an object, yet many I/O operations fail because the backing `FileSystem` is closed.

Proper pattern:

~~~java
try (FileSystem fs =
             FileSystems.newFileSystem(archive, Map.of())) {
    try (Stream<Path> entries =
                 Files.walk(fs.getPath("/"))) {
        entries.filter(Files::isRegularFile)
                .forEach(path -> {
                    // Read/inspect entries while fs is still open.
                });
    }
}
~~~

This is an illustrative snippet. **Close the `Stream` first, and the `FileSystem` second.** Streams from `Files.walk/list/find` can hold resources and perform lazy traversal; do not consume them after the filesystem closes.

### 10.1. Example 6 — Reading a ZIP `Path` After Closing Is Rejected

Create `ZipClosedDemo.java`:

~~~java
import java.nio.file.*;
import java.util.*;

public class ZipClosedDemo {
    public static void main(String[] args) throws Exception {
        Path folder =
                Files.createTempDirectory("zip-close-");
        Path archive = folder.resolve("closed.zip");

        try {
            Path entry;

            FileSystem fs = FileSystems.newFileSystem(
                    archive, Map.of("create", "true"));
            try {
                entry = fs.getPath("/data.txt");
                Files.writeString(entry, "ok");
                System.out.println("beforeClose=" +
                        Files.readString(entry));
            } finally {
                fs.close();
            }

            boolean closed = false;
            try {
                Files.readString(entry);
            } catch (ClosedFileSystemException ex) {
                closed = true;
            }

            System.out.println("readAfterCloseRejected=" +
                    closed);
        } finally {
            Files.deleteIfExists(archive);
            Files.deleteIfExists(folder);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 ZipClosedDemo.java
java ZipClosedDemo
~~~

Stdout:

~~~text
beforeClose=ok
readAfterCloseRejected=true
~~~

When processing entries asynchronously, clearly establish who owns the `FileSystem` and when it may be closed. Do not pass a ZIP `Path` to a thread that might execute after the owner closes the archive, or save a `Path` from a closed filesystem for later reuse.

## 11. A ZIP `Path` Is Not a `java.io.File`

A ZIP entry such as `/folder/hello.txt` **is not a file on disk at that path**. `Path.toFile()` on the ZIP provider can throw `UnsupportedOperationException`.

### 11.1. Example 7 — Checking the Provider and `toFile`

Create `ZipProviderPathsDemo.java`:

~~~java
import java.nio.file.*;
import java.util.*;

public class ZipProviderPathsDemo {
    public static void main(String[] args) throws Exception {
        Path folder =
                Files.createTempDirectory("zip-provider-");
        Path archive = folder.resolve("provider.zip");

        try {
            try (FileSystem fs = FileSystems.newFileSystem(
                    archive, Map.of("create", "true"))) {
                Path inside =
                        fs.getPath("/folder/hello.txt");
                Files.createDirectories(inside.getParent());
                Files.writeString(inside, "Hi");

                System.out.println("jarScheme=" +
                        fs.provider().getScheme());
                System.out.println("insideAbsolute=" +
                        inside.isAbsolute());
                System.out.println("differentFileSystems=" +
                        (inside.getFileSystem()
                                != archive.getFileSystem()));
                System.out.println("name=" +
                        inside.getFileName());
                System.out.println("exists=" +
                        Files.exists(inside));

                boolean notLocalFile = false;
                try {
                    inside.toFile();
                } catch (UnsupportedOperationException e) {
                    notLocalFile = true;
                }

                System.out.println("toFileUnsupported=" +
                        notLocalFile);
            }
        } finally {
            Files.deleteIfExists(archive);
            Files.deleteIfExists(folder);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 ZipProviderPathsDemo.java
java ZipProviderPathsDemo
~~~

Stdout:

~~~text
jarScheme=jar
insideAbsolute=true
differentFileSystems=true
name=hello.txt
exists=true
toFileUnsupported=true
~~~

A `Path` inside a ZIP can be *absolute* relative to the **ZIP root** `/` while not being an OS absolute path. If a library only accepts `java.io.File`, copy the entry to a safe temporary file and manage its lifetime/cleanup; never construct an OS path by concatenating `zipFile + "/" + entry`.

## 12. Entry Name Charset vs File Content Charset

In `jdk.zipfs` configuration:

- `encoding` specifies how **entry names** of the ZIP/JAR are handled. Java SE 26 docs note UTF-8 as the default.
- Text content **still requires an explicit charset** such as `StandardCharsets.UTF_8` when reading/writing.
- `compressionMethod` selects how entries are stored: `DEFLATED` (default) or `STORED` (uncompressed) in the current provider.
- Binary files should be copied/streamed as bytes, not converted into a `String` using an arbitrary charset.

### 12.1. Example 8 — Unicode Filename and `STORED` Compression

Create `ZipEncodingCompressionDemo.java`:

~~~java
import java.nio.file.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.zip.*;

public class ZipEncodingCompressionDemo {
    public static void main(String[] args) throws Exception {
        Path folder =
                Files.createTempDirectory("zip-utf8-");
        Path archive = folder.resolve("unicode.zip");

        try {
            try (FileSystem fs = FileSystems.newFileSystem(
                    archive,
                    Map.of(
                            "create", "true",
                            "compressionMethod", "STORED"))) {
                Files.createDirectories(
                        fs.getPath("/tài liệu"));
                Files.writeString(
                        fs.getPath("/tài liệu/chào.txt"),
                        "Xin chào", StandardCharsets.UTF_8);
            }

            try (FileSystem fs = FileSystems.newFileSystem(
                    archive, Map.of())) {
                System.out.println("readUnicode=" +
                        Files.readString(
                                fs.getPath("/tài liệu/chào.txt"),
                                StandardCharsets.UTF_8));
            }

            try (ZipFile zip = new ZipFile(
                    archive.toFile(), StandardCharsets.UTF_8)) {
                ZipEntry entry =
                        zip.getEntry("tài liệu/chào.txt");

                System.out.println("entryFound=" +
                        (entry != null));
                System.out.println("storedNotDeflated=" +
                        (entry != null
                                && entry.getMethod()
                                        == ZipEntry.STORED));
            }
        } finally {
            Files.deleteIfExists(archive);
            Files.deleteIfExists(folder);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 ZipEncodingCompressionDemo.java
java ZipEncodingCompressionDemo
~~~

Stdout:

~~~text
readUnicode=Xin chào
entryFound=true
storedNotDeflated=true
~~~

Note: `STORED` means the entry is not compressed with DEFLATE, **not** that the entry is encrypted or secure. Normally leave the default `DEFLATED` when archive size reduction is desired. Always use the right charset for text files and avoid assuming every file inside a ZIP is UTF-8.

## 13. ZipFS Configuration Across JDK Versions

Current source [Oracle SE 26 — jdk.zipfs properties](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.zipfs/module-summary.html):

| Property | Purpose | Notes |
| --- | --- | --- |
| `create` | Create archive if missing | String `"true"` or Boolean `true` |
| `encoding` | Charset for **entry names** | Defaults to UTF-8 |
| `compressionMethod` | `STORED` / `DEFLATED` | Method when writing entries |
| `releaseVersion` | Select versioned view of multi-release JAR | Unset = unversioned per docs |
| `enablePosixFileAttributes` | Optional flag enabling POSIX view | Does not mean enforcing permissions like an OS filesystem |
| `accessMode` | Java SE 26 documents `readOnly`/`readWrite` | **Cannot be assumed to work identically on JDK 17** |

### 13.1. Be Careful with `accessMode=readOnly`

In Java SE 26 documentation, the provider has an `accessMode` option with values `"readOnly"` or `"readWrite"`. However, testing directly on **JDK 17** showed that:

~~~java
FileSystems.newFileSystem(
        archive, Map.of("accessMode", "readOnly"))
~~~

**does not** make `fs.isReadOnly()` return `true`, and write operations still succeeded in that environment. This is a syntax illustration, **not an example guaranteeing a read-only open on JDK 17**.

If your product requires read-only handling:

1. Read the ZipFS documentation for the **JDK/provider actually running**.
2. Check `fs.isReadOnly()`; do not treat a passed `env` key as a security control.
3. Rely on OS file access permissions on the archive alongside non-writing logic.
4. Do not modify deployed JARs or signed JARs arbitrarily.
5. Test read-only behavior on the target runtime rather than inferring from another version's Javadoc.

### 13.2. Multi-Release JARs

A multi-release JAR may contain `META-INF/versions/9/`, `META-INF/versions/17/`, etc. Current ZipFS Javadoc explains that `releaseVersion` selects a version-specific entry view; the default is **unversioned**. Distinguish viewing the physical structure from reading the "effective resource at runtime X." `JarFile` and class loaders may apply their own semantics.

### 13.3. POSIX Attributes in a ZIP Are Not Security Controls

SE 26 Javadoc documents the `zip:permissions` view and optional POSIX view. However, **the ZIP filesystem does not enforce access permissions stored on entries** the way an OS controls files outside an archive. Do not use permission attributes in a ZIP as an authorization/ACL mechanism for an application.

## 14. ZIP Slip and Malicious Archives

An untrusted archive can contain entry names designed to escape the extraction directory:

~~~text
../outside.txt
../../secrets.txt
docs/../../../private.txt
/absolute/path.txt
~~~

If an extractor takes entry names and writes directly to disk without validation, data can be written **outside the allowed root**. This is the **ZIP Slip** risk. An archive can also contain a **ZIP bomb**: very small compressed size yet enormous decompressed output, excessive entry counts, or payloads that exhaust CPU/RAM.

Java SE 26 `jdk.zipfs` Javadoc notes an important limitation: **it does not support opening a ZIP containing entries with `.` or `..` name elements**. That helps prevent one class of dangerous paths when browsing via ZipFS, yet **does not** provide full protection against untrusted data, symlinks, archive bombs, or custom extraction logic.

### 14.1. Example 9 — ZipFS Rejects Entries Containing `../`

This example **only creates a small unsafe test ZIP in a temporary directory and tries to open it with ZipFS**. It **does not extract** any data to disk.

Create `ZipUnsafeEntryDemo.java`:

~~~java
import java.nio.file.*;
import java.util.*;
import java.io.*;
import java.util.zip.*;

public class ZipUnsafeEntryDemo {
    public static void main(String[] args) throws Exception {
        Path folder =
                Files.createTempDirectory("zip-unsafe-");
        Path archive = folder.resolve("bad.zip");

        try {
            try (ZipOutputStream out =
                         new ZipOutputStream(
                                 Files.newOutputStream(archive))) {
                out.putNextEntry(
                        new ZipEntry("../outside.txt"));
                out.write(
                        "malicious".getBytes(
                                java.nio.charset.StandardCharsets.UTF_8));
                out.closeEntry();
            }

            boolean rejected = false;
            try (FileSystem fs =
                         FileSystems.newFileSystem(
                                 archive, Map.of())) {
                System.out.println("unexpectedlyOpened=" +
                        fs.isOpen());
            } catch (IOException
                     | IllegalArgumentException ex) {
                rejected = true;
            }

            System.out.println("zipfsRejectsDotDot=" +
                    rejected);
            System.out.println("outsideNotCreated=" +
                    Files.notExists(
                            folder.resolve("outside.txt")));
        } finally {
            Files.deleteIfExists(archive);
            Files.deleteIfExists(folder);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 ZipUnsafeEntryDemo.java
java ZipUnsafeEntryDemo
~~~

Stdout verified on tested JDK 17:

~~~text
zipfsRejectsDotDot=true
outsideNotCreated=true
~~~

**Explanation:**

- `ZipOutputStream` can write an entry named `../outside.txt` inside the test ZIP file.
- ZipFS's `FileSystems.newFileSystem(archive,Map.of())` rejects this archive on the tested provider.
- `outsideNotCreated=true` because the program **only attempted to open** the archive and extracted no entries.
- Do not treat ZipFS rejecting an archive as "directory has no files." It is an invalid-input condition.
- Do not assume every ZIP provider, OS, or version produces the exact same error message. Handle exceptions/contracts rather than matching message text verbatim.

### 14.2. When You Actually Must Extract User-Submitted ZIPs

An extractor needs its own explicit policy:

1. Create files only under an extraction root controlled by the application.
2. Validate entry names: reject absolute names, `..` traversal, unusual path separators, disallowed characters, and disallowed entry types per business rules.
3. For each candidate path, resolve against root via `Path.resolve`, `normalize`, and check containment using `Path` semantics. Remember lexical containment **is not enough** if an attacker can substitute symlinks.
4. Control symlinks/no-follow and filesystem permissions; consider stronger APIs if another actor can modify entries concurrently (TOCTOU).
5. Limit **entry count, decompressed size per entry, total decompressed bytes, compression ratio, depth, and CPU/time**.
6. Disallow overwriting sensitive files by default; handle collisions, filename normalization, and file types per policy.
7. Scan/validate content if required by business rules, and publish only after validation succeeds.

If you must inspect a ZIP that ZipFS rejects, `ZipInputStream` or `ZipFile` lets you read each `ZipEntry` for validation; **never** use them to bypass validation and extract blindly.

## 15. Common Mistakes

| Misconception/Error | What Is Right |
| --- | --- |
| `Path.of("/inside")` is a ZIP `Path` | Only `fs.getPath("/inside")` belongs to the ZIP `FileSystem` |
| The ZIP file and ZIP entry share the same filesystem | ZIP file is in default FS; entry is in ZIP FS |
| `zipEntry.toFile()` always works | A ZIP `Path` can throw `UnsupportedOperationException` |
| `Files.walk` lists only one level | It walks the tree; use `Files.list` or `DirectoryStream` for one level |
| `newDirectoryStream("*.txt")` recurses automatically | No, only direct entries |
| No need to close `Stream` and `FileSystem` | Use try-with-resources and close in the proper order |
| ZIP `Path` remains readable after `fs.close` | Can throw `ClosedFileSystemException` |
| `create=true` always creates an empty ZIP and deletes old data | Creates only if missing per provider |
| `"jar:"` is only for executable JARs | The `jar` scheme identifies the provider, not execution |
| A JAR with a manifest is runnable | Requires classes/`Main-Class` or an appropriate launcher |
| Editing a signed JAR does not affect signatures | Can invalidate signatures/digests |
| `encoding` fixes text content charset automatically | It governs entry names; file contents have their own charset |
| `compressionMethod=STORED` means encryption | Just uncompressed storage, not encryption |
| SE 26's read-only ZipFS env surely works on JDK 17 | JDK 17 testing here showed the option can be ignored |
| POSIX permissions on ZIP entries are OS-enforced | The ZIP provider does not enforce them that way |
| A ZIP that opens cleanly is safe | Size limits and content validation are still required |
| You can extract `../x` directly | That is ZIP Slip; path traversal must be blocked |
| A small ZIP means small decompressed bytes | A ZIP bomb can have an extreme compression ratio |
| Renaming an entry in a JAR is just like renaming an isolated file | Can break manifests, resource paths, and signatures |
| A corrupt archive can be treated as an empty tree | Must report an error, not hide unreadable data |

## 16. Resource Management and Performance Rules

- Always use `try (FileSystem fs=...)`, unless there is a clearly designed long-lived owner lifecycle.
- With `Files.walk/list/find`, close `Stream<Path>` before closing `FileSystem`.
- With `Files.newDirectoryStream`, close `DirectoryStream<Path>`.
- Do not retain ZIP `Path`s longer than the lifetime of the filesystem in use.
- Do not `collect(toList())` millions of entries when sequential processing suffices.
- Do not use `Files.readAllBytes` for huge files when streaming/copying works.
- When opening the same archive from multiple places, manage ownership and avoid unnecessary duplicate-URI `FileSystem`s.
- If another process is writing/editing the archive, do not treat ZipFS's view as a transactional snapshot.
- When writing many entries, benchmark archive save/close cost, disk quotas, and rollback strategy.
- For applications that only inspect a manifest/class/a few resources, consider `JarFile`/`ZipFile` to avoid mounting a whole filesystem unnecessarily.
- When building a `jlink` custom image, ensure the `jdk.zipfs` module is included. Missing providers can cause `ProviderNotFoundException`.
- Do not catch `IOException` only on `Files.walk` while overlooking errors thrown during lazy `Stream` processing; handle exceptions with proper causes and close resources.

## 17. API Selection Table by Goal

| Need | Suitable API | Why |
| --- | --- | --- |
| View a ZIP/JAR as a directory tree | `FileSystems.newFileSystem` + `Path` + `Files.walk` | NIO model |
| List files in one directory inside a ZIP | `Files.list`/`DirectoryStream` | Single level only |
| Glob filter `*.xml` inside a ZIP folder | `Files.newDirectoryStream(folder,"*.xml")` | Matches by name |
| Read a few named ZIP entries | `ZipFile` | Entry-based API |
| Read a JAR manifest | `JarFile.getManifest` | JAR metadata API |
| Read a ZIP sequentially from a stream | `ZipInputStream` | Stream processing |
| Create a ZIP from a byte stream | `ZipOutputStream` | Entry control within stream |
| Copy a local file into a ZIP | `Files.copy(local,zipEntry)` | Preserves bytes across providers |
| Update a ZIP by path | `Files.write/move/delete` on ZipFS | Convenient unified API |
| Build a deployable application JAR | Build tool or `jar` CLI | Manages manifest, dependencies, signatures |
| Extract an untrusted archive | ZIP API + validation/path containment/quotas | End-to-end process security |

## 18. Implementation Checklist

1. Have you distinguished the outer ZIP file from the inner entry `Path`?
2. Are you certain the `FileSystem` provider supports ZIP/JAR in your runtime image?
3. Do you open existing archives with an empty env and use `create=true` only when creation is allowed?
4. Do you use `zipfs.getPath("/")` as the tree root?
5. Do you avoid reconstructing ZIP `Path`s using default `Path.of`?
6. Do you use `Files.walk` when recursion is needed and `Files.list`/`DirectoryStream` for a single level?
7. Do you filter for regular files and handle identically named files across directories?
8. Do you close `Stream`, `DirectoryStream`, and `FileSystem` in the proper order?
9. Do you avoid reading `Path`s after the `FileSystem` closes?
10. Do you copy entries out to the OS before passing them to libraries requiring `java.io.File`?
11. Have you chosen an explicit text content charset, distinct from entry-name `encoding`?
12. Have you verified `compressionMethod` and provider properties supported on your target version?
13. Do you avoid trusting `accessMode=readOnly` just because it was passed in env on JDK 17?
14. For JARs, have you accounted for manifests, multi-release entries, and signatures as needed?
15. Have you restricted modifying production archives and signed JARs?
16. Have you tested ZIP/JARs via close-reopen to confirm results?
17. Have you tested on the exact OS/JDK and `FileSystem` provider your product supports?
18. Do you handle invalid ZIPs, missing providers, permissions, duplicates, and read-only states?
19. Do you block ZIP Slip/path traversal when extracting?
20. Do you cap decompressed bytes, entry counts, and memory/CPU for untrusted ZIPs?

## 19. Self-Check Questions

**1.** Do `archive.zip` on disk and `/docs/a.txt` inside the ZIP belong to the same `FileSystem`?  
**Answer:** No.

**2.** Which API opens an existing ZIP?  
**Answer:** `FileSystems.newFileSystem(zipPath, Map.of())` if the provider supports it.

**3.** Which env creates a new ZIP if it does not exist?  
**Answer:** `Map.of("create","true")`.

**4.** What form does the root inside a ZIP take?  
**Answer:** `fs.getPath("/")`.

**5.** Can `toFile()` be used on a `Path` inside a ZIP?  
**Answer:** Not like the default FS; it may throw `UnsupportedOperationException`.

**6.** How does `Files.walk(root)` differ from `Files.list(root)`?  
**Answer:** `walk` is recursive; `list` covers only one level.

**7.** Can `Files.copy(local,zipEntry)` be used?  
**Answer:** Yes, if provider/permissions allow and parent/destination are valid.

**8.** After `FileSystem.close()`, can a ZIP `Path` be used to read again?  
**Answer:** No; it may throw `ClosedFileSystemException`.

**9.** Why do JARs use the `jar:` scheme?  
**Answer:** It is the identifier of the ZIP FileSystem Provider.

**10.** What does `JarFile` help with beyond ZipFS?  
**Answer:** JAR entry semantics and manifest/version-specific handling.

**11.** What does the ZipFS `encoding` property describe?  
**Answer:** The encoding of **entry names**; it does not automatically decode text content.

**12.** Is `STORED` data encryption?  
**Answer:** No; it is uncompressed storage.

**13.** Does SE 26's `accessMode=readOnly` property guarantee blocking writes on JDK 17?  
**Answer:** No. Verify against your provider/version and `fs.isReadOnly()`.

**14.** What can editing a signed JAR cause?  
**Answer:** Breaking the validity of signatures/digests.

**15.** Does Java SE 26 ZipFS support a ZIP containing the entry `../evil.txt`?  
**Answer:** The Javadoc states it does not support entries with `.` or `..` name elements; tested JDK 17 also rejects it.

**16.** Is a small ZIP guaranteed safe to extract?  
**Answer:** No; defend against ZIP bombs with limits.

**17.** When should you use `ZipFile` instead of ZipFS?  
**Answer:** When you only need to access a few specific entries and do not need a `Path` tree model.

**18.** Why must a `Files.walk` `Stream` also be closed?  
**Answer:** The stream may hold traversal resources and lazy access state.

## 20. Official Sources

- [Oracle Java SE 26 — Module jdk.zipfs](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.zipfs/module-summary.html): ZIP/JAR FileSystem Provider, `jar` URI, env properties, restrictions on `"."` or `".."` entry names.
- [Oracle Java SE 26 — FileSystems](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/FileSystems.html): `newFileSystem` overloads, provider discovery, and open errors.
- [Oracle Java SE 26 — FileSystem](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/FileSystem.html): `getPath`, `provider`, `isReadOnly`, `close`.
- [Oracle Java SE 26 — Path](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Path.html): path/provider semantics and `toFile`.
- [Oracle Java SE 26 — Files](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html): `walk`, `list`, `copy`, `move`, `readString`, `writeString`.
- [Oracle Java SE 26 — DirectoryStream](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/DirectoryStream.html): single-level iterable of entries requiring `close`.
- [Oracle Java SE 26 — ZipFile](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/zip/ZipFile.html): reading ZIP entries.
- [Oracle Java SE 26 — ZipEntry](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/zip/ZipEntry.html): entry metadata, `STORED`/`DEFLATED`.
- [Oracle Java SE 26 — ZipInputStream](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/zip/ZipInputStream.html): reading archives as a stream.
- [Oracle Java SE 26 — ZipOutputStream](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/zip/ZipOutputStream.html): creating archives via stream.
- [Oracle Java SE 26 — JarFile](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/jar/JarFile.html): reading manifests/JAR metadata.
- [Oracle Java SE 26 — Manifest](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/jar/Manifest.html): manifest structure.
- [Oracle Java SE 26 — ClosedFileSystemException](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/ClosedFileSystemException.html): I/O after close.
- [Oracle Java SE 26 — ProviderNotFoundException](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/ProviderNotFoundException.html): runtime missing provider.
- [Oracle Java SE 8 — Zip File System Provider Guide](https://docs.oracle.com/javase/8/docs/technotes/guides/io/fsp/zipfilesystemprovider.html): confirms ZIP provider since Java 7; used as a historical milestone, while current behavior is checked against SE 26.

**Conclusion:** A ZIP/JAR is **one file** on disk, yet it can be opened as **a `Path` tree in its own `FileSystem`**. Open it with `FileSystems.newFileSystem`, obtain root `fs.getPath("/")`, use `Files.walk` and `Files.copy` with the right provider, and then **close the `Stream` and `FileSystem`**. Never confuse a ZipFS `Path` with an OS `Path`, never rely on newer options on older JDKs, and never process untrusted archives without size and path controls.
