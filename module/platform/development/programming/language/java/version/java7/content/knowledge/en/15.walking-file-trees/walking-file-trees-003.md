# Filtering with Glob or `DirectoryStream.Filter` When Traversing Directories in Java

## 1. Lesson Objectives

When an application needs to list matching items in a directory—such as `.java` files, sufficiently large `.txt` reports, or files meeting multiple criteria—Java provides two very useful overloads of `Files.newDirectoryStream`:

~~~java
Files.newDirectoryStream(directory, "*.java");
Files.newDirectoryStream(directory, customFilter);
~~~

These are **two illustrative expressions**, where `directory` is a `Path` and `customFilter` is a `DirectoryStream.Filter<Path>`. The first method filters by a **glob pattern** on **each entry's name**; the second invokes a filter function that can inspect **name, entry type, size, or metadata**.

These two overloads appeared in **Java 7** and remain supported in modern Java. They are used for **a single direct directory** and do not automatically enter subdirectories. Although this topic belongs to *Walking File Trees*, it is important to distinguish clearly: **single-level filtering** with `DirectoryStream` is the foundation for selecting entries, whereas **full-tree traversal** requires controlled recursion or APIs like `Files.walkFileTree`/`Files.walk`/`Files.find` where appropriate.

After this lesson, you can:

1. Choose glob or `DirectoryStream.Filter<Path>` accurately for each kind of condition.
2. Write patterns like `*.java`, `*.{java,md}`, `file?.log`, and `file[12].log` with exact semantics.
3. Distinguish **file name** from **full path** when matching globs.
4. Understand that glob filters **entry names**, does not restrict to regular files by itself, and does not descend into subdirectories.
5. Combine `Files.isRegularFile`, `Files.size`, file extensions, and `LinkOption.NOFOLLOW_LINKS` inside a `Filter`.
6. Use try-with-resources and understand iteration over `DirectoryStream<Path>`, unguaranteed ordering, and the **single-iterator** limit.
7. Handle `PatternSyntaxException`, `DirectoryIteratorException`, and `IOException` errors.
8. Keep test results stably ordered by sorting after iteration.
9. Choose appropriate equivalents in Java 17+: `Files.list`, `Files.walk`, and `Files.find`.
10. Recognize risks around portability, symlinks, concurrent file modifications, and accidentally filtering files you are not permitted to process.

**Version note:** All complete examples are written and tested on Java 17+, using APIs still supported today. `Files.newDirectoryStream` and `FileSystem.getPathMatcher` have existed since Java 7. `Files.list`, `Files.walk`, and `Files.find` were added in Java 8. No external libraries or legacy techniques are used to replace these current APIs.

## 2. Understanding the Structure of `DirectoryStream`

Create a `Path` to a directory:

~~~java
Path directory = Path.of("src");
~~~

This is an illustrative line inside a method that has imported `java.nio.file.Path`. `Path.of` was added in Java 11; if a project actually compiles at Java 7 source level, `Paths.get("src")` can be used.

When calling:

~~~java
try (DirectoryStream<Path> stream =
             Files.newDirectoryStream(directory, "*.java")) {
    for (Path entry : stream) {
        System.out.println(entry.getFileName());
    }
}
~~~

this block will:

- Open a **directory stream** for `directory`.
- Iterate over **direct** entries in that directory. For example, `src/Main.java` and `src/Utils.java` are direct entries; `src/nested/Deep.java` is not a direct entry.
- Yield only entries whose **name** matches the glob `*.java`.
- Return each entry as a `Path` representing that location, rather than a filename `String`.
- Close the directory stream upon exiting try-with-resources, releasing the handle and associated filesystem resources.

`DirectoryStream<Path>` implements `Iterable<Path>` and `AutoCloseable`. It is **not** a `java.util.stream.Stream<Path>`; therefore, you cannot directly chain Java Stream operations like `filter/map/collect` on a `DirectoryStream` object. To use Java Stream style, look at `Files.list` (Java 8+), which must still be closed.

### 2.1. "Filtering" Does Not Mean Reading Everything Into Memory

`DirectoryStream` is designed to iterate over a directory's entries **via an iterator**, without requiring the whole list to be loaded upfront. However, results from a directory stream have **no fixed API-guaranteed order**; to display by name or assert deterministic stdout, store filtered names into a list and call `Collections.sort`.

Only buffer into a list when appropriate for the output size. For a very large directory with per-file processing, process entries directly as you iterate to reduce memory usage.

### 2.2. Single-Level Iteration vs. Recursive Traversal

Suppose we have the file tree:

~~~text
project/
├── Main.java
├── Utils.java
├── README.md
└── nested/
    └── Deep.java
~~~

The call:

~~~java
Files.newDirectoryStream(projectPath, "*.java")
~~~

only inspects **entries of `project/`**, namely `Main.java` and `Utils.java`. It does **not** automatically find `nested/Deep.java`.

**Do not infer** that changing the glob to `**/*.java` will make `DirectoryStream` descend into subdirectories: the glob still applies only to **the names of direct entries**, while tree traversal is a behavior of the calling API, not a power of the double star.

## 3. Complete Example 1 — Glob `*.java` Filters Only One Level

Create the file `GlobJavaDemo.java`:

~~~java
import java.nio.file.*;
import java.util.*;
import java.util.stream.Collectors;

public class GlobJavaDemo {
    static String names(DirectoryStream<Path> stream) {
        List<String> names = new ArrayList<>();
        for (Path entry : stream) {
            names.add(entry.getFileName().toString());
        }
        Collections.sort(names);
        return String.join(",", names);
    }

    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("glob-java-");
        Path nested = root.resolve("nested");

        try {
            Files.createFile(root.resolve("Main.java"));
            Files.createFile(root.resolve("Utils.java"));
            Files.createFile(root.resolve("notes.md"));
            Files.createDirectory(nested);
            Files.createFile(nested.resolve("Deep.java"));

            try (DirectoryStream<Path> stream =
                         Files.newDirectoryStream(root, "*.java")) {
                System.out.println("java=" + names(stream));
            }

            System.out.println("nestedStillExists=" +
                    Files.exists(nested.resolve("Deep.java")));
        } finally {
            Files.deleteIfExists(nested.resolve("Deep.java"));
            Files.deleteIfExists(nested);
            Files.deleteIfExists(root.resolve("Main.java"));
            Files.deleteIfExists(root.resolve("Utils.java"));
            Files.deleteIfExists(root.resolve("notes.md"));
            Files.deleteIfExists(root);
        }
    }
}
~~~

Compile and run in the directory containing the source:

~~~bash
javac -encoding UTF-8 --release 17 GlobJavaDemo.java
java GlobJavaDemo
~~~

Exact stdout:

~~~text
java=Main.java,Utils.java
nestedStillExists=true
~~~

Explanation:

1. Temporary files are created in the OS temp directory so tests do not alter project data.
2. `Main.java` and `Utils.java` are direct entries of `root` whose names match `*.java`.
3. `notes.md` does not match the extension.
4. `Deep.java` exists, yet belongs to `nested/`, so it is not returned by glob `*.java` on `root`.
5. The `names` helper converts `Path.getFileName()` to `String` and **sorts**, avoiding dependence on filesystem return order.
6. After closing the directory stream, cleanup deletes child files first, then parent directories.

**Only use the `names` approach of collecting all results into a `List` for moderate datasets.** In systems scanning millions of entries, evaluate ordering requirements and memory usage before collecting all results.

## 4. Glob Syntax Supported by Java

With `Files.newDirectoryStream(dir, glob)`, the `glob` parameter is a **plain pattern string**. You do not add a `"glob:"` prefix to this overload; the method interprets it according to the `FileSystem` provider's glob rules.

Patterns to remember:

| Glob | Meaning |
| --- | --- |
| `*` | Zero or more characters within a **name component** |
| `?` | Exactly **one character** within a name component |
| `*.java` | Name ending with `.java` |
| `*.{java,md}` | Name ending with `.java` **or** `.md` |
| `file?.log` | `file` + exactly one character + `.log` |
| `file[12].log` | Only `file1.log` or `file2.log` |
| `report[0-9].txt` | A single digit in the range 0–9 |
| `[!a-z]*` | First character **not** in the range a–z |
| `*.{txt,csv,json}` | One of the three extensions |
| `**` | In glob syntax, matches across directory boundaries; **does not make `DirectoryStream` recurse** |

Braces `{...}` form a set of alternatives separated by commas; per `FileSystem.getPathMatcher`'s glob specification, alternative groups cannot be nested. The `\` character escapes metacharacters in the pattern; in Java source code, backslashes must also be escaped per Java `String` syntax, so writing patterns for special characters requires attention to **two layers of escaping**.

**Common points of confusion:**

- `*` matches **zero or more** characters in a name component; `?` matches **exactly one** character.
- `file?.log` matches `file1.log` but not `file10.log` because two digits are not one character.
- Glob is not regex. Writing `.*\.java` out of regex habit is not a glob pattern to use; for glob, choose `*.java`.
- `*.java` applies to the **filename**, without forcing the entry to be a regular file: a directory named `archive.java` can also match.
- A filename starting with a dot is **not automatically excluded by glob `*`**. To exclude hidden files, you need an explicit policy; the definition of hidden can vary by provider.
- **Case-sensitivity** rules for glob are decided by the filesystem implementation. Do not assume `*.java` handles `Main.JAVA` identically across all operating systems.
- Path separators, roots, and certain matching details depend on the `FileSystem` provider; do not generalize full-path syntax behavior across all OSes.

Source: [FileSystem.getPathMatcher — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/FileSystem.html#getPathMatcher(java.lang.String)).

## 5. Complete Example 2 — `{...}`, `?`, and `[...]`

Create the file `GlobSyntaxDemo.java`:

~~~java
import java.nio.file.*;
import java.util.*;

public class GlobSyntaxDemo {
    static String matching(Path root, String glob) throws Exception {
        List<String> names = new ArrayList<>();

        try (DirectoryStream<Path> stream =
                     Files.newDirectoryStream(root, glob)) {
            for (Path entry : stream) {
                names.add(entry.getFileName().toString());
            }
        }

        Collections.sort(names);
        return String.join(",", names);
    }

    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("glob-syntax-");
        String[] files = {
                "Alpha.java", "README.md", "file1.log",
                "file2.log", "file10.log", "plain"
        };

        try {
            for (String name : files) {
                Files.createFile(root.resolve(name));
            }

            System.out.println("alternatives=" +
                    matching(root, "*.{java,md}"));
            System.out.println("question=" +
                    matching(root, "file?.log"));
            System.out.println("characterClass=" +
                    matching(root, "file[12].log"));
            System.out.println("all=" +
                    matching(root, "*"));
        } finally {
            for (String name : files) {
                Files.deleteIfExists(root.resolve(name));
            }
            Files.deleteIfExists(root);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 GlobSyntaxDemo.java
java GlobSyntaxDemo
~~~

Stdout:

~~~text
alternatives=Alpha.java,README.md
question=file1.log,file2.log
characterClass=file1.log,file2.log
all=Alpha.java,README.md,file1.log,file10.log,file2.log,plain
~~~

What the results show:

1. `*.{java,md}` selects `Alpha.java` and `README.md`; no need for two passes.
2. `file?.log` selects `file1.log` and `file2.log`; excludes `file10.log` because `?` matches only one character.
3. `file[12].log` selects those same two names while **only** allowing `1` or `2` in that position.
4. `*` covers all direct entries at `root` in the fixture.
5. The method sorts names before printing because Java **does not specify directory iteration order**.

In production code, patterns may come from configuration; validate/restrict permitted syntax and handle `PatternSyntaxException`. Do not treat globs as a security boundary for granting file read permissions.

## 6. `FileSystem.getPathMatcher` and the Name vs. Path Difference

When you need to **check an individual `Path`** or reuse a matcher in multiple places, Java provides:

~~~java
PathMatcher matcher =
        directory.getFileSystem().getPathMatcher("glob:*.java");

boolean accepted = matcher.matches(path.getFileName());
~~~

This is an **illustrative snippet** inside a method with `directory`/`path` of type `Path`. Unlike `Files.newDirectoryStream(dir, "*.java")`, `getPathMatcher` takes a **string with a syntax prefix**: `"glob:" + pattern`. Besides `glob:`, it also supports `regex:`, though regex rules and escaping **differ** from glob.

Important: A `*.java` pattern matches only a **filename**. If you pass a multi-component path like `/tmp/run-123/Example.java` to the matcher, the pattern will not necessarily match because the path has separators. The common approach when you only care about the extension is:

~~~java
matcher.matches(path.getFileName())
~~~

Even `Files.newDirectoryStream(dir, glob)`, per Javadoc, matches the **String representation of the file name** of each entry, not the full absolute path.

### 6.1. Complete Example 3 — Applying the Matcher to the Right Target

Create the file `PathMatcherDemo.java`:

~~~java
import java.nio.file.*;

public class PathMatcherDemo {
    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("matcher-");
        Path java = root.resolve("Example.java");
        Path txt = root.resolve("notes.txt");

        try {
            Files.createFile(java);
            Files.createFile(txt);

            PathMatcher matcher = root.getFileSystem()
                    .getPathMatcher("glob:*.java");

            System.out.println("filenameMatches=" +
                    matcher.matches(java.getFileName()));
            System.out.println("fullPathMatches=" +
                    matcher.matches(java));
            System.out.println("txtMatches=" +
                    matcher.matches(txt.getFileName()));
        } finally {
            Files.deleteIfExists(java);
            Files.deleteIfExists(txt);
            Files.deleteIfExists(root);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 PathMatcherDemo.java
java PathMatcherDemo
~~~

Stdout in the tested environment:

~~~text
filenameMatches=true
fullPathMatches=false
txtMatches=false
~~~

**Explanation:** The name `Example.java` matches, whereas the full path from the temp root contains extra components and separators so it does not match `glob:*.java`; `notes.txt` lacks the required extension. Path-matching rules can depend on the provider, so standard advice is to **explicitly pass `getFileName()` when matching by name**.

**Other scenarios:** If you truly want to match a multi-level relative path, design the pattern according to the **path structure** and pair it with an appropriate tree-traversal API; do not confuse choosing a `PathMatcher` with `**` with automatic tree traversal.

## 7. `DirectoryStream.Filter<Path>`: Custom Conditions

Glob works great when only name matching is needed. Business conditions, however, are often more complex:

- Take only **regular files**, excluding directories.
- Accept only files with a `.txt` extension, case-insensitively.
- Accept only files of size **at least 3 bytes**.
- Take only files the application is allowed to process, or matching specific metadata.

Use `DirectoryStream.Filter<Path>`:

~~~java
DirectoryStream.Filter<Path> filter = entry ->
        Files.isRegularFile(entry, LinkOption.NOFOLLOW_LINKS)
        && entry.getFileName().toString()
                .toLowerCase(Locale.ROOT).endsWith(".txt")
        && Files.size(entry) >= 3L;

try (DirectoryStream<Path> stream =
             Files.newDirectoryStream(directory, filter)) {
    for (Path entry : stream) {
        // entry satisfies every condition in the filter.
    }
}
~~~

This is a **snippet inside a method** with `directory` declared as `Path`; requires importing `java.nio.file.*` and `java.util.Locale`. `Filter<Path>` is a **functional interface** with the method `boolean accept(Path entry) throws IOException`, so Java 8+ lambdas can be used, or an anonymous class if Java 7 syntax is needed.

### 7.1. What Each Condition Does

1. `Files.isRegularFile(entry, LinkOption.NOFOLLOW_LINKS)` checks that it is a regular file **without following symbolic links**. Because it comes first in `&&`, if it is not a regular file, the next two conditions do not run.
2. `entry.getFileName()` retrieves the entry's name without parent directory components.
3. `toLowerCase(Locale.ROOT)` compares the ASCII `.txt` extension consistently independent of the default locale. This is an **application-defined policy**, not automatic case-insensitivity from glob.
4. `Files.size(entry) >= 3L` checks file size in bytes. `Files.size` can throw `IOException`; there is no way to make metadata checks "free".
5. The `&&` operator combines conditions with **AND**; if you want OR, write `||` with explicit parentheses.
6. `NOFOLLOW_LINKS` is chosen intentionally to avoid accepting symlinks pointing to other files. If the application needs to follow symlinks, you can change the policy, but you must evaluate path-ownership and security risks.

**A subtle point:** `Files.isRegularFile` returns `false` if it cannot determine whether the file is a regular file, including in certain I/O error cases. If the application needs to distinguish "not a regular file" from "unable to read attributes", use `Files.readAttributes` and handle `IOException` explicitly rather than treating `false` as a definitive file-type conclusion.

### 7.2. Complete Example 4 — Filtering by File Type, Extension, and Size Together

Create `CustomFilterDemo.java`:

~~~java
import java.nio.file.*;
import java.util.*;
import java.util.stream.Collectors;

public class CustomFilterDemo {
    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("filter-demo-");
        Path dir = root.resolve("archive.txt");

        try {
            Files.writeString(root.resolve("a.txt"), "abc");
            Files.writeString(root.resolve("b.TXT"), "x");
            Files.writeString(root.resolve("c.txt"), "data");
            Files.writeString(root.resolve("notes.md"), "long");
            Files.createDirectory(dir);

            DirectoryStream.Filter<Path> filter = entry ->
                    Files.isRegularFile(
                            entry, LinkOption.NOFOLLOW_LINKS)
                    && entry.getFileName().toString()
                            .toLowerCase(Locale.ROOT)
                            .endsWith(".txt")
                    && Files.size(entry) >= 3;

            List<String> matches = new ArrayList<>();
            try (DirectoryStream<Path> stream =
                         Files.newDirectoryStream(root, filter)) {
                for (Path entry : stream) {
                    matches.add(entry.getFileName().toString());
                }
            }

            Collections.sort(matches);
            System.out.println("filtered=" +
                    String.join(",", matches));
            System.out.println("directoryExcluded=" +
                    !matches.contains("archive.txt"));
            System.out.println("shortExcluded=" +
                    !matches.contains("b.TXT"));
        } finally {
            for (String name :
                    new String[]{"a.txt", "b.TXT", "c.txt", "notes.md"}) {
                Files.deleteIfExists(root.resolve(name));
            }
            Files.deleteIfExists(dir);
            Files.deleteIfExists(root);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 CustomFilterDemo.java
java CustomFilterDemo
~~~

Stdout:

~~~text
filtered=a.txt,c.txt
directoryExcluded=true
shortExcluded=true
~~~

Analysis:

- `a.txt` (3 bytes) and `c.txt` (4 bytes) satisfy all conditions.
- `b.TXT` has an accepted extension thanks to `Locale.ROOT`, but its size is only 1 byte, so it is excluded.
- `notes.md` does not have the required extension.
- `archive.txt` has a matching extension in its name, yet is a **directory**, so it is excluded by `Files.isRegularFile(..., NOFOLLOW_LINKS)`.
- There is no dependency on listing order because the code sorts before printing.

A filter performing I/O such as `Files.size` can be slow if the directory has many entries or resides on a network filesystem. Optimize the order by placing cheap conditions first and I/O conditions after; if filtering on many attributes during tree traversal, consider `Files.find` to leverage the already-fetched `BasicFileAttributes`.

## 8. Glob Matches Names — It Does Not Confirm Regular Files

If a directory contains both:

~~~text
archive.log/    (this is a directory)
event.log       (this is a file)
~~~

then the glob `*.log` may return **both** because both names match. If you only want regular files, also check the entry type.

### 8.1. Complete Example 5 — Separating Glob and Type Checking

Create the file `GlobDirectoryTypeDemo.java`:

~~~java
import java.nio.file.*;
import java.util.*;

public class GlobDirectoryTypeDemo {
    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("glob-type-");
        Path folder = root.resolve("archive.log");
        Path file = root.resolve("event.log");

        try {
            Files.createDirectory(folder);
            Files.createFile(file);

            List<String> all = new ArrayList<>();
            List<String> files = new ArrayList<>();

            try (DirectoryStream<Path> stream =
                         Files.newDirectoryStream(root, "*.log")) {
                for (Path entry : stream) {
                    all.add(entry.getFileName().toString());
                    if (Files.isRegularFile(
                            entry, LinkOption.NOFOLLOW_LINKS)) {
                        files.add(entry.getFileName().toString());
                    }
                }
            }

            Collections.sort(all);
            Collections.sort(files);
            System.out.println("globEntries=" + String.join(",", all));
            System.out.println("regularOnly=" + String.join(",", files));
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(folder);
            Files.deleteIfExists(root);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 GlobDirectoryTypeDemo.java
java GlobDirectoryTypeDemo
~~~

Stdout:

~~~text
globEntries=archive.log,event.log
regularOnly=event.log
~~~

This is not a glob bug. Glob only checks **entry names**; entry type filtering is a separate business requirement. You can filter by type upfront using `DirectoryStream.Filter`, or filter results after reading from glob if a single pass suffices. `Files.newDirectoryStream` does not have an overload accepting **both a `String` glob and a `Filter`** in the same call; when both kinds of conditions are needed, combine them in one `Filter` (for example, creating a `PathMatcher`) or filter after iterating.

## 9. Combining a Glob Matcher and Custom Conditions in One Filter

When you want "name `*.java` **and** is a regular file", you can use `PathMatcher`:

~~~java
PathMatcher matcher = directory.getFileSystem()
        .getPathMatcher("glob:*.java");

DirectoryStream.Filter<Path> filter = entry ->
        matcher.matches(entry.getFileName())
        && Files.isRegularFile(
                entry, LinkOption.NOFOLLOW_LINKS);

try (DirectoryStream<Path> stream =
             Files.newDirectoryStream(directory, filter)) {
    for (Path entry : stream) {
        // Only regular files named *.java.
    }
}
~~~

This is an **illustrative snippet inside a method**, requiring `import java.nio.file.*`. Condition ordering avoids checking attributes when the name does not match. A filter can combine multiple AND/OR conditions, though keep predicates readable and testable.

**If the pattern comes from a user:** `getPathMatcher("glob:" + pattern)` may throw `PatternSyntaxException` if the pattern is invalid. Do not swallow the exception and silently return an empty list: "no files matched" and "syntax error in pattern" are two different states.

## 10. Glob Errors and IOException Inside a Filter

Two different error sources require separate handling:

- **Invalid pattern:** `Files.newDirectoryStream(directory, "[")` can throw `PatternSyntaxException` (unchecked) because `[` opens a character class without closing it.
- **I/O when opening directory:** nonexistent directory, lack of permission, not a directory, or provider errors lead to `IOException`; subclasses like `NotDirectoryException` may be used but are not guaranteed across every provider.
- **I/O during iteration:** an `IOException` from the filesystem **or from `Filter.accept`** is wrapped in `DirectoryIteratorException`, thrown by `hasNext()` or `next()`. The original error is in `getCause()`.
- **RuntimeException/Error in Filter:** propagated directly to the corresponding iterator operation; they do not turn into "no match".
- **Close error:** `DirectoryStream.close()` can throw `IOException`; use try-with-resources to manage closure and suppressed exceptions properly.

### 10.1. Complete Example 6 — Two Kinds of Errors

Create the file `GlobErrorsDemo.java`:

~~~java
import java.io.IOException;
import java.nio.file.*;
import java.util.regex.PatternSyntaxException;

public class GlobErrorsDemo {
    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("glob-errors-");

        try {
            Files.createFile(root.resolve("first.txt"));

            boolean invalidGlob = false;
            try (DirectoryStream<Path> ignored =
                         Files.newDirectoryStream(root, "[")) {
                // Invalid pattern, so this block is not entered.
            } catch (PatternSyntaxException e) {
                invalidGlob = true;
            }
            System.out.println("invalidGlob=" + invalidGlob);

            DirectoryStream.Filter<Path> broken = entry -> {
                throw new IOException("filter-failure");
            };

            boolean wrapped = false;
            try (DirectoryStream<Path> stream =
                         Files.newDirectoryStream(root, broken)) {
                for (Path unused : stream) {
                    // No valid entries because filter throws IOException.
                }
            } catch (DirectoryIteratorException e) {
                wrapped = e.getCause() instanceof IOException
                        && "filter-failure".equals(
                                e.getCause().getMessage());
            }
            System.out.println("ioWrapped=" + wrapped);
        } finally {
            Files.deleteIfExists(root.resolve("first.txt"));
            Files.deleteIfExists(root);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 GlobErrorsDemo.java
java GlobErrorsDemo
~~~

Stdout:

~~~text
invalidGlob=true
ioWrapped=true
~~~

**Why know about `DirectoryIteratorException`?**

The filter runs **during iteration**, so opening the stream may succeed before any I/O error occurs. If you only wrap `Files.newDirectoryStream(...)` in `try/catch(IOException)` and ignore errors while the iterator traverses, you may miss this situation. When details are needed, inspect `DirectoryIteratorException`'s cause and determine your retry, error-reporting, logging, or abort policy.

Do not treat a partially listed result as valid if an error was caught mid-way without reporting it. A backup or indexing system can suffer serious consequences if it silently skips unvisited files.

Source: [Files.newDirectoryStream(Path, Filter) — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html#newDirectoryStream(java.nio.file.Path,java.nio.file.DirectoryStream.Filter)) and [DirectoryIteratorException](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/DirectoryIteratorException.html).

## 11. A `DirectoryStream` Provides Only One Iterator

`DirectoryStream` **differs from a collection that can be re-iterated at will**. By contract, each `DirectoryStream` provides **only one iterator**. Calling `stream.iterator()` a second time throws `IllegalStateException`, even if the first iterator has not been exhausted.

Normal usage:

~~~java
try (DirectoryStream<Path> stream =
             Files.newDirectoryStream(directory)) {
    for (Path entry : stream) {
        // Iterate once, then close.
    }
}
~~~

Do not write two `for (Path entry : stream)` loops on **the same** `DirectoryStream` expecting it to restart from the beginning. If two passes are needed, open a new `DirectoryStream` or store results in a `Collection` depending on memory and consistency requirements.

### 11.1. Complete Example 7 — Iterator Contract

Create the file `IteratorContractDemo.java`:

~~~java
import java.nio.file.*;
import java.util.*;

public class IteratorContractDemo {
    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("single-iterator-");

        try {
            Files.createFile(root.resolve("sample.txt"));

            try (DirectoryStream<Path> stream =
                         Files.newDirectoryStream(root)) {
                Iterator<Path> one = stream.iterator();

                boolean secondBlocked = false;
                try {
                    stream.iterator();
                } catch (IllegalStateException expected) {
                    secondBlocked = true;
                }

                System.out.println("secondIteratorBlocked=" +
                        secondBlocked);
                System.out.println("firstHasEntry=" + one.hasNext());
            }
        } finally {
            Files.deleteIfExists(root.resolve("sample.txt"));
            Files.deleteIfExists(root);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 IteratorContractDemo.java
java IteratorContractDemo
~~~

Stdout:

~~~text
secondIteratorBlocked=true
firstHasEntry=true
~~~

**Practical note:** A `DirectoryStream` iterator is defined as **weakly consistent**. If the directory changes during iteration, it may or may not reflect some changes; do not treat the collected list as a transactional snapshot of the file system.

There is also no specific order. For operations needing deterministic order, collect, sort, and then process in order; note, however, that if another process is writing or deleting files, **sorting does not turn a traversal pass into a consistent snapshot**.

Source: [DirectoryStream Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/DirectoryStream.html).

## 12. `Files.list` Compared to `DirectoryStream` in Modern Java

Since Java 8, `Files.list(dir)` returns `Stream<Path>`, allowing conditions to be written with the Java Stream API:

~~~java
try (Stream<Path> entries = Files.list(directory)) {
    entries.filter(Files::isRegularFile)
           .filter(path -> path.getFileName().toString()
                   .endsWith(".java"))
           .forEach(path -> process(path));
}
~~~

This is an **illustrative snippet inside a method** with `directory` and `process(Path)` declared and `java.nio.file.Files`/`java.util.stream.Stream` imported. Like `DirectoryStream`, `Files.list` does not recurse automatically and **must be closed**; do not call `Files.list(dir).collect(...)` while neglecting resource management.

When to use which?

- **`Files.newDirectoryStream(dir, "*.java")`:** concise, focused on glob filename filtering, available since Java 7.
- **`Files.newDirectoryStream(dir, filter)`:** clear when predicates are complex/check metadata and iterator control is needed.
- **`Files.list(dir)`:** convenient when needing a Stream API `filter/map/sorted/collect` pipeline; still involves I/O errors and resource lifecycle.
- **`Files.walk(dir, depth)` or `Files.find(dir, depth, ...)`:** when multi-level tree traversal is needed (Java 8+), with depth limits and symlink rules.
- **`Files.walkFileTree`:** when deeper control is needed over before/after directory entry, error reporting, and subtree-skipping decisions; available since Java 7.

### 12.1. Complete Example 8 — Same Requirement, Two APIs

Create the file `FilesListAlternativeDemo.java`:

~~~java
import java.nio.file.*;
import java.util.*;
import java.util.stream.*;

public class FilesListAlternativeDemo {
    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("list-alt-");
        Path folder = root.resolve("ignore.java");

        try {
            Files.createFile(root.resolve("Main.java"));
            Files.createFile(root.resolve("Utils.java"));
            Files.createFile(root.resolve("README.md"));
            Files.createDirectory(folder);

            List<String> viaGlob = new ArrayList<>();
            try (DirectoryStream<Path> stream =
                         Files.newDirectoryStream(root, "*.java")) {
                for (Path entry : stream) {
                    if (Files.isRegularFile(entry)) {
                        viaGlob.add(entry.getFileName().toString());
                    }
                }
            }
            Collections.sort(viaGlob);

            List<String> viaList;
            try (Stream<Path> stream = Files.list(root)) {
                viaList = stream
                        .filter(Files::isRegularFile)
                        .map(path -> path.getFileName().toString())
                        .filter(name -> name.endsWith(".java"))
                        .sorted()
                        .collect(Collectors.toList());
            }

            System.out.println("glob=" +
                    String.join(",", viaGlob));
            System.out.println("list=" +
                    String.join(",", viaList));
            System.out.println("equal=" + viaGlob.equals(viaList));
        } finally {
            Files.deleteIfExists(root.resolve("Main.java"));
            Files.deleteIfExists(root.resolve("Utils.java"));
            Files.deleteIfExists(root.resolve("README.md"));
            Files.deleteIfExists(folder);
            Files.deleteIfExists(root);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 FilesListAlternativeDemo.java
java FilesListAlternativeDemo
~~~

Stdout:

~~~text
glob=Main.java,Utils.java
list=Main.java,Utils.java
equal=true
~~~

**Comparison note:** In this example, both approaches select direct `*.java` regular files in `root`, skipping the `ignore.java` directory even though its name matches the glob. Results are sorted for stable stdout.

However, the two APIs are **not strictly equivalent** in all cases: glob follows the `FileSystem` provider's own rules, whereas `endsWith(".java")` is Java `String` logic and may have different case behavior. For directory mutations and I/O errors, the error and lifecycle mechanisms of `Iterator` and Java `Stream` also differ. Choose the right API and write tests based on actual requirements.

## 13. Recursive Filtering: When One Level Is Not Enough

If the task requires "finding all `.java` files in the entire `src/` tree", `newDirectoryStream(src, "*.java")` **cannot satisfy it**. A Java 17+ pattern uses `Files.walk`:

~~~java
try (Stream<Path> paths = Files.walk(root)) {
    paths.filter(path ->
                    Files.isRegularFile(
                            path, LinkOption.NOFOLLOW_LINKS))
         .filter(path ->
                    path.getFileName().toString().endsWith(".java"))
         .forEach(path -> handle(path));
}
~~~

This is an **illustrative snippet**, not a standalone runnable class; `root` is a `Path`, `handle(Path)` is application-defined, and imports for `Files`, `LinkOption`, `Path`, and `Stream` are needed. It illustrates the distinction between **traversal** and **filtering**: `Files.walk` walks the tree, then two predicates filter the results.

Practical considerations:

- For deep or very large trees, set **`maxDepth`** when business limits apply: `Files.walk(root, maxDepth)`.
- `Files.walk` does not follow symbolic links by default (unless configured via options) and returns a `Stream` that must be closed.
- `Files.find` (Java 8+) passes `BasicFileAttributes` to the predicate, useful when checking file type or size during tree traversal.
- `Files.walkFileTree` (Java 7+) fits cases requiring per-directory error handling, decisions not to enter a subtree, or explicit lifecycle control.
- For symlinks, cycles, and paths pointing outside the root, have a clear security policy. Do not enable `FOLLOW_LINKS` just to "scan more things".
- Do not rely on file extensions alone to infer file contents, safety, or access permissions.

**Separate the two steps properly:** deciding **which directories to enter** is a traversal problem; deciding **which entries to accept** is a filtering problem. A `*.java` predicate cannot define a tree traversal strategy on its own.

## 14. Portability Across Windows, Linux, and Different Filesystems

### 14.1. Case Sensitivity

Glob in Java follows the `FileSystem` provider; the documentation does not guarantee case-sensitivity across all platforms. Therefore, do not write a rigid test asserting that `"*.java"` must ignore `Main.JAVA` on every machine.

If business logic dictates that both `.JAVA` and `.java` are valid, encode that policy inside `Filter<Path>`:

~~~java
DirectoryStream.Filter<Path> filter = entry ->
        Files.isRegularFile(
                entry, LinkOption.NOFOLLOW_LINKS)
        && entry.getFileName().toString()
                .toLowerCase(Locale.ROOT)
                .endsWith(".java");
~~~

This is a **snippet inside a method**, requiring imports for `Locale` and NIO. Using `Locale.ROOT` enables controlled ASCII extension comparison; handling Unicode case folding for names in complex systems may require specialized rules.

### 14.2. Hidden Files and Dot-Prefixed Names

In Java's glob language, a leading `.` in a name **is not treated specially**; a glob `*` can match `.config`. However, `Files.isHidden(entry)` is a separate API whose result can depend on the filesystem/OS. To hide or show specific items, define a dedicated policy; do not assume dotfiles and hidden attributes are the same concept on every machine.

### 14.3. Symbolic Links and File Type Checks

`Files.isRegularFile(entry)` may **follow a symbolic link** to its target by default. If you require processing only regular files **that are not symlinks**, use:

~~~java
Files.isRegularFile(entry, LinkOption.NOFOLLOW_LINKS)
~~~

This is an illustrative expression. Do not treat a single file-type check as a complete security measure if another actor could swap the path between check and file open (**TOCTOU**, time-of-check-to-time-of-use). For untrusted directories, enforce permissions, sandboxing, and stronger filesystem primitives where needed.

### 14.4. Iteration Order and Concurrent Changes

`DirectoryStream` does not guarantee file ordering; Windows, Linux, macOS, and different filesystems can return entries in different orders. If stdout or reports must be deterministic, sort **after filtering**.

The iterator is described as **weakly consistent**. When another process creates, deletes, or renames files during listing, the list may or may not reflect those changes. A single pass plus sorting does not guarantee an identical snapshot across machines or across points in time. Processes requiring strong consistency need write coordination or filesystem/application-level snapshots.

## 15. Performance and Resource Management

A few rules when filtering on a real directory:

1. **Close streams:** Use try-with-resources for both `DirectoryStream` and `Files.list/walk/find` `Stream`s. Directory handles are OS resources.
2. **Cheap filters first:** Match names via `String`/`PathMatcher` first; only call `Files.size/readAttributes` when truly necessary.
3. **Avoid needless re-scans:** A `Filter` can combine multiple conditions. Note that if a list must be checked at multiple times, each scan may observe a new state.
4. **Do not rely on order:** If sorting is needed, consider memory for the result list; avoid collecting everything unnecessarily.
5. **Do not use glob as security validation:** Patterns only select names; permission to read/write files still depends on policies and safe path validation.
6. **Distinguish empty results from errors:** Non-matching patterns yield an empty iterator; invalid glob syntax or unreadable directories must be handled as their respective errors.
7. **Do not request another iterator:** A `DirectoryStream` yields an iterator only once. To iterate again, open a new stream or buffer into a list.
8. **Watch out for metadata races:** Checking `Files.size` or `Files.isRegularFile` before processing an entry may no longer hold true if the file changes afterward.
9. **Per-entry operations can fail:** Even when listing succeeds, opening a file for subsequent processing can still fail.
10. **Bound large trees:** With recursive traversal, configure `maxDepth` and symlink policies to avoid infinite scans or excessive resource usage.

## 16. When to Choose Glob, Filter, or Tree Traversal?

| Requirement | Recommended Choice | Reason |
| --- | --- | --- |
| List `*.java` directly in one directory | `newDirectoryStream(dir, "*.java")` | Concise, clear, and sufficient |
| Select multiple extensions by name | `newDirectoryStream(dir, "*.{java,md}")` | Glob supports groups |
| Select regular files with minimum size | `DirectoryStream.Filter<Path>` | Needs metadata beyond name |
| Do not follow symlinks | Filter + `NOFOLLOW_LINKS` | Controls entry type |
| App-defined case-insensitive extension | Filter using `Locale.ROOT` | Avoids provider case-matching differences |
| Combine glob and metadata | Filter containing `PathMatcher.matches(entry.getFileName())` | Single pass with AND/OR |
| Need Stream `map/filter/sorted` pipeline | `Files.list(dir)` (Java 8+) | Stream API, still single-level and must be closed |
| Find files across the entire tree | `Files.walk/find` (Java 8+) or `walkFileTree` (Java 7+) | Requires recursive traversal |
| Traverse tree with per-directory error handling | `Files.walkFileTree` | Provides visitor and subtree decisions |
| Process huge data one item at a time | `DirectoryStream`/streaming traversal | Avoids loading full list when unneeded |

**A quick rule of thumb:** If the question is **"Does this filename match a pattern?"**, glob suffices. If it is **"What attributes and business rules does this entry satisfy?"**, `Filter` fits. If it is **"Is it anywhere in the entire tree?"**, you must add a traversal mechanism.

## 17. Common Mistakes and Misconceptions

| Misconception | Reality |
| --- | --- |
| "`newDirectoryStream(dir,"*.java")` searches all subdirectories." | Direct entries only; not recursive. |
| "Adding `**` to the glob automatically makes the stream go deep." | No. Traversal and matching are two separate mechanisms. |
| "The glob is matched against the entry's absolute path." | The `newDirectoryStream(dir, glob)` overload matches **the entry name**. |
| "`*.java` only selects regular files." | A directory named `archive.java` can also match by name. |
| "Glob is Java regex." | No. It has its own syntax language. |
| "`file?.log` will select `file10.log`." | `?` matches only one character. |
| "`*.{java,md}` only works in a shell." | Java `FileSystem` supports glob groups. |
| "Dot-prefixed files are automatically excluded by `*`." | A leading dot is a normal character in Java glob. |
| "Glob is always case-sensitive like Linux." | Case sensitivity depends on the `FileSystem` implementation. |
| "`DirectoryStream.Filter` only filters by name." | It can inspect type, size, metadata, and business conditions. |
| "Each `stream.iterator()` call iterates from the start." | `DirectoryStream` provides **only one** iterator. |
| "Directory stream results are always alphabetically sorted." | No specific order is guaranteed; sort if needed. |
| "The iterator sees every file created during iteration." | The iterator is weakly consistent, not a snapshot. |
| "All Filter errors occur only when opening the stream." | Errors can occur during `hasNext`/`next`. |
| "`IOException` from `Filter.accept` is thrown as-is." | It is wrapped in `DirectoryIteratorException` during iteration. |
| "An invalid pattern returns an empty list." | It may throw `PatternSyntaxException`. |
| "Closing `DirectoryStream` isn't necessary because it's read-only." | Filesystem handles must be closed. |
| "`Files.list` doesn't need try-with-resources because it's a Java Stream." | `Files.list` returns a `Stream` backed by resources that must be closed. |
| "`Files.isRegularFile` returning false proves the entry is a directory." | `false` could also mean another type or unreadable attributes. |
| "`NOFOLLOW_LINKS` eliminates all security races." | It only disables following links during the check; it does not replace policies or TOCTOU defense. |

## 18. Pre-Production Filter Checklist

1. Does the directory to filter exist and is it readable? If not, how will the error be surfaced?
2. Do you need **single-level** or **full-tree** filtering? Pick the right traversal API.
3. Does the glob pattern actually apply to filenames, or are you mixing it up with absolute paths?
4. Can patterns come from external input? Are `PatternSyntaxException` checks and operation limits in place?
5. Do you need regular files only or any entry matching the name? If files only, check `isRegularFile`.
6. Should symlinks be excluded? Are `NOFOLLOW_LINKS` or other threat-model rules applied?
7. Should extension matching be case-sensitive or case-insensitive per business rules?
8. Are you relying on leading dots or OS hidden status?
9. Do you check size/metadata? Are I/O errors from `Filter` handled via `DirectoryIteratorException`?
10. Are `DirectoryStream`/`Files.list/walk/find` closed inside try-with-resources?
11. Could `iterator()` accidentally be called a second time on the same stream?
12. Does output order need to be deterministic? If so, is it sorted?
13. Can concurrent writes/deletes affect filter results? What is the consistency policy?
14. If handling millions of entries, are streaming and memory bounds enforced?
15. Are "no results" and "mid-scan failure" distinguished to avoid silently dropping data?
16. Have you tested at least patterns like `*.java`, `*.{java,md}`, `file?.log`, and `file[12].log`?
17. Have you tested folders with matching extensions, differing filename cases, symlinked files, and hidden files if required?
18. Have you tested invalid glob syntax and filters throwing `IOException`?
19. Have you tested across Windows/Linux/macOS if supported, rather than assuming identical filename/glob semantics?
20. Are partial code snippets clearly distinguished from runnable `main` classes so others can execute them?

## 19. Self-Check Questions

**1.** Does `Files.newDirectoryStream(dir, "*.java")` descend into subdirectories?  
**Answer:** No. It only lists direct entries of `dir`.

**2.** Does using `**/*.java` automatically enable recursion for `DirectoryStream`?  
**Answer:** No. Double star is matching syntax; it does not change how the API traverses directories.

**3.** Does `file?.log` match `file10.log`?  
**Answer:** No; `?` matches exactly one character.

**4.** What does the glob `*.{java,md}` mean?  
**Answer:** Matches names ending with `.java` or `.md`.

**5.** Can the glob `*.java` return the path of a directory named `archive.java`?  
**Answer:** Yes, if the entry name matches. To get files only, add `Files.isRegularFile`.

**6.** When using `FileSystem.getPathMatcher`, is the `glob:` prefix required?  
**Answer:** Yes, e.g., `getPathMatcher("glob:*.java")`. With `Files.newDirectoryStream(dir, "*.java")`, no prefix is needed.

**7.** Why should you call `matcher.matches(entry.getFileName())` instead of passing the entire path when filtering by extension?  
**Answer:** The `*.java` pattern describes a **name**, whereas a full path contains multiple components.

**8.** Given a file `b.TXT` and the filter `toLowerCase(Locale.ROOT).endsWith(".txt")`, is the extension accepted?  
**Answer:** Yes, according to the application-defined logic.

**9.** When is `Files.isRegularFile(entry, NOFOLLOW_LINKS)` used?  
**Answer:** When you want regular files without treating a symlink to a file as a regular file.

**10.** Can a `Filter` call `Files.size(entry)`?  
**Answer:** Yes. It can throw `IOException` and should be placed after cheaper conditions.

**11.** When `Filter.accept` throws `IOException`, what error appears in the loop?  
**Answer:** `DirectoryIteratorException` with `IOException` as its cause.

**12.** What can an invalid glob syntax such as an unclosed `[` cause?  
**Answer:** `PatternSyntaxException`.

**13.** Does `DirectoryStream` guarantee alphabetical order by name?  
**Answer:** No. Collect and sort if deterministic output is required.

**14.** Can `iterator()` be called twice on the same `DirectoryStream`?  
**Answer:** No; the second call fails with `IllegalStateException`.

**15.** If a new file is created during iteration, is it guaranteed to appear in the results?  
**Answer:** No. The iterator is weakly consistent and does not guarantee a snapshot or immediate updates.

**16.** Does `Files.list(dir)` descend into subdirectories automatically?  
**Answer:** No. It returns a `Stream` of direct entries and must be closed.

**17.** What should be used to search an entire tree?  
**Answer:** `Files.walk/find` (Java 8+) or `Files.walkFileTree` (Java 7+) depending on error/traversal needs.

**18.** Does Java glob exclude hidden files with leading dots by default?  
**Answer:** No. A leading dot is a normal character; hidden status requires separate logic.

**19.** Why shouldn't `Files.isRegularFile(entry) == false` always be interpreted as "directory"?  
**Answer:** The entry could be a symlink, another special type, or have unreadable attributes.

**20.** Can you guarantee that a single filter pass returns a strictly consistent list while another application is modifying the directory?  
**Answer:** Not with `DirectoryStream` alone. Stronger business coordination or snapshots are needed if required.

## 20. Official References

- [Oracle Java SE 26 — Files.newDirectoryStream](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html): unfiltered overload, `String glob` overload, and `DirectoryStream.Filter` overload.
- [Oracle Java SE 26 — FileSystem.getPathMatcher](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/FileSystem.html#getPathMatcher(java.lang.String)): glob/regex syntax, `*`, `**`, `?`, `{...}`, and `[...]`, implementation-dependent case sensitivity.
- [Oracle Java SE 26 — DirectoryStream](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/DirectoryStream.html): single iterator, weakly consistent, no ordering guarantee, stream close management.
- [Oracle Java SE 26 — DirectoryIteratorException](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/DirectoryIteratorException.html): I/O error during iteration.
- [Oracle Java SE 26 — LinkOption](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/LinkOption.html): checking attributes without following symbolic links.
- [Oracle Java SE 26 — Files.isRegularFile, Files.size](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html): checking entry type and metadata that may fail.
- [Oracle Java SE 26 — Files.list/walk/find](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html): Stream and tree-traversal options.
- [Oracle Java SE 26 — Files.walkFileTree](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html): traversing file trees with a visitor and error control.
- [Oracle Java SE 7 — Files](https://docs.oracle.com/javase/7/docs/api/java/nio/file/Files.html): confirms `newDirectoryStream`/filter/glob existed in Java 7; historical milestone, not replacing current specifications.
- [Java Developer — Listing the Content of a Directory](https://dev.java/learn/api/io/java-io/file-system/listing/): official guide on `DirectoryStream`, filtering, and glob.
- [Oracle Java SE 26 — PathMatcher](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/PathMatcher.html): matching a `Path` against a pattern per `FileSystem`.

**Takeaway:** **Glob** filters entry *names*, **`DirectoryStream.Filter<Path>`** filters by *multiple conditions*, and **`Files.walk/find/walkFileTree`** handle *multi-level traversal*. In all cases, close resources with try-with-resources, do not rely on directory stream ordering, handle pattern/I/O errors properly, and check file types/symlinks according to actual requirements.