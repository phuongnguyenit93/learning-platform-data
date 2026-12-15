# Relationship Between Class Loaders, Class Identity, and Resources in Java

**Topic:** Java 7 — Secure Class Loading  
**Lesson:** Relationship Between Class Loaders, Class Identity, and Resources  
**Practice environment:** Java 17+ (class loader concepts have existed since very early Java and are **still current**). Examples use standard APIs `ClassLoader`, `Class`, `URLClassLoader`, `Module`, `ServiceLoader`, `JavaCompiler`. Do not rely on the legacy extension mechanism, `SecurityManager` as a new sandbox, or unsupported `sun.*`/`jdk.internal.*` access.

## 1. Why the Same Class Name Does Not Guarantee the Same Class

In source code, a type is usually identified by a name such as `com.example.plugins.Task`. However, the JVM can run multiple versions of the same library in different **class loader namespaces**.

Core rule of the JVM:

> **The runtime identity of an ordinary class/interface is determined by the pair (binary name, defining class loader).**

That means:

- Same **binary name** and same **defining loader** → same runtime class (for an ordinary class).
- Same binary name but **different defining loaders** → **two distinct classes**, even if the bytecode is identical.
- Two `Class<?>` objects with the same `getName()` are not necessarily `==`, `isAssignableFrom`, or cast-compatible.
- Two copies of a shared interface loaded by two separate loaders can also cause plugin `ClassCastException` or `LinkageError` failures.
- A loader **asked** to load a class is not necessarily the loader that **defines** that class: delegation can forward the work to a parent.

This is not an issue limited to legacy app servers. It appears in modern plugin systems, systems running multiple library versions, test tools, JDK modules/class loaders, and hot reload.

### 1.1. Model of One Host and Two Plugins

```text
JVM
 ├─ Bootstrap loader
 │    └─ java.lang.String, java.lang.Object, ...
 ├─ Platform class loader
 │    └─ A subset of platform modules
 └─ Application / system class loader
      └─ com.example.api.TaskPlugin   <-- SHARED CONTRACT
           |
           +-- Plugin loader A
           |     └─ com.example.plugin.Widget  (Class object A)
           |
           +-- Plugin loader B
                 └─ com.example.plugin.Widget  (Class object B)

Class object A != Class object B even though both have getName()=="com.example.plugin.Widget"
```

**Important distinction:** a class loader is not merely a place to “find `.class` files.” It participates in determining **runtime type identity**, delegation rules, resources bundled with code, module visibility, lifecycle, and library isolation capability. However, **class loader isolation is not itself a security sandbox** for untrusted bytecode.

## 2. Class Loading, Linking, and Initialization Differ

A phrase like “the class has been loaded” can mask multiple JVM phases:

1. **Loading:** finding the binary representation and creating `Class<?>`.
2. **Linking:** verification, preparation, and resolution according to JVM rules; resolution may be lazy.
3. **Initialization:** running class initialization, such as static field initializers and static blocks.

`ClassLoader.loadClass("x.Y")` is typically used to load a class without initializing it by default. The single-argument overload `Class.forName(String)` can **trigger initialization** per its API; `Class.forName(name, false, loader)` requests not initializing at that point.

`Class.forName(name,false,loader)` should not be called an “absolute safety check.” The class can still be verified/linked, the loader executes its own code, and subsequent operations can trigger initialization or other side effects.

### 2.1. Why Knowing These Phases Is Useful

- A plugin has a static initializer that calls the filesystem/network before the app has sufficient control.
- A missing dependency is only exposed when the JVM resolves a reference, not necessarily as soon as you obtain `Class<?>`.
- Code may handle `ClassNotFoundException` in the wrong place, while the actual runtime error is `NoClassDefFoundError`.
- The result of `loadClass` may be a `Class` defined by the parent rather than the JAR version you just added to the child loader.

## 3. Bootstrap, Platform, Application, and Custom Loaders

Modern JDKs typically have key layers:

| Component | Role | Key Point to Remember |
| --- | --- | --- |
| Bootstrap class loader | Loads core JVM platform classes | Usually represented by `null` in `Class.getClassLoader()` |
| Platform class loader | Loads a subset of Java platform modules | Obtained via `ClassLoader.getPlatformClassLoader()` |
| System/application class loader | Loads the application according to the class path or module configuration | `ClassLoader.getSystemClassLoader()` |
| Custom `ClassLoader` | Class loading namespace defined by the application/framework | Can delegate/define classes and resources |
| `URLClassLoader` | Useful loader for URLs such as directories/JARs | `AutoCloseable`; must be closed to release file/JAR handles |
| Thread context class loader (TCCL) | A **loader reference attached to a thread**, often used for service/provider discovery | Not always the defining loader of the currently executing code |

**Note:** not every JVM deployment has the exact tree shape shown in the example. Platform/system loaders can be configured/customized. The API contract and actual loader identity are what must be checked.

### 3.1. Standalone Program: Inspecting Key Loaders

Save `LoaderHierarchyDemo.java`:

```java
public class LoaderHierarchyDemo {
  public static void main(String[] args) {
    ClassLoader application = LoaderHierarchyDemo.class.getClassLoader();
    ClassLoader platform = ClassLoader.getPlatformClassLoader();
    ClassLoader system = ClassLoader.getSystemClassLoader();
    System.out.println("application-loader-present=" + (application != null));
    System.out.println("platform-loader-present=" + (platform != null));
    System.out.println("string-bootstrap-null=" + (String.class.getClassLoader() == null));
    System.out.println("system-loader-matches-main=" + (application == system));
  }
}
```

Compile/run on JDK 17+ with the default classpath:

```bash
javac -encoding UTF-8 -Xlint:all LoaderHierarchyDemo.java
java LoaderHierarchyDemo
```

**Tested stdout in a standard classpath environment:**

```text
application-loader-present=true
platform-loader-present=true
string-bootstrap-null=true
system-loader-matches-main=true
```

The demo does not rely on loader implementation class names such as `jdk.internal.loader.ClassLoaders$AppClassLoader`. That is an implementation detail subject to change. In customized environments, the application's loader does not have to match the system loader; the test demo illustrates **a common configuration**, and the final boolean should not be copied as an assertion across all deployments.

## 4. Defining Loader and Initiating Loader

The JVM distinguishes:

- **Defining loader:** the loader that creates `Class<?>` from class bytes via `defineClass` or an equivalent defining mechanism.
- **Initiating loader:** the loader that the JVM records as having initiated loading the class. It may define the class itself or have a parent load it.
- **Delegation:** the child loader asks its parent first before searching its own sources according to the default algorithm.

For example, a child loader receives `child.loadClass("java.lang.String")`, yet `String.class.getClassLoader()==null` because the bootstrap loader defined it.

**Do not infer backward that `obj.getClass().getClassLoader()==child` just because you called `child.loadClass(...)`.** Query which loader defined the class using `getClassLoader()`.

### 4.1. Program: Child Requests but Parent Defines

Save `InitiatingVsDefiningDemo.java`:

```java
import java.net.URL;
import java.net.URLClassLoader;
public class InitiatingVsDefiningDemo {
  public static void main(String[] args) throws Exception {
    ClassLoader defining = InitiatingVsDefiningDemo.class.getClassLoader();
    try (URLClassLoader delegating = new URLClassLoader(new URL[0], defining)) {
      Class<?> resolved = delegating.loadClass(InitiatingVsDefiningDemo.class.getName());
      Class<?> bootstrap = delegating.loadClass("java.lang.String");
      System.out.println("parent-defined-same-class=" + (resolved == InitiatingVsDefiningDemo.class));
      System.out.println("requested-loader-not-defining=" + (resolved.getClassLoader() != delegating));
      System.out.println("parent-is-defining=" + (resolved.getClassLoader() == defining));
      System.out.println("bootstrap-string-null-loader=" + (bootstrap.getClassLoader() == null));
    }
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all InitiatingVsDefiningDemo.java
java InitiatingVsDefiningDemo
```

**Tested stdout:**

```text
parent-defined-same-class=true
requested-loader-not-defining=true
parent-is-defining=true
bootstrap-string-null-loader=true
```

The child has **0 URLs**, so it has no source to define the class itself. It delegates to the parent — the parent returns the exact class already loaded from the application classpath. This mechanism explains why **the loader object that initiates the lookup** is not always **the loader that determines identity**.

## 5. Same Binary Name but Two Loaders: Two Incompatible Types for Casting

One of the common errors in plugins/runtime is:

```text
java.lang.ClassCastException:
  class example.Widget cannot be cast to class example.Widget
```

The message looks contradictory because the class names are identical. However, the two class objects have **different defining loaders**.

To demonstrate this properly, the following program uses the **JDK**'s `JavaCompiler` to create an `example.identity.Widget` in a temporary directory, then uses **two different `URLClassLoader` instances** to load the same class file. No bytecode is downloaded from the network and no project files are modified.

### 5.1. Program: Demonstrating Class Identity

Save `ClassIdentityDemo.java`:

```java
import java.io.IOException;
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.file.*;
import java.util.Comparator;
import java.util.stream.Stream;
import javax.tools.*;
public class ClassIdentityDemo {
  static void clean(Path root) throws IOException {
    try (Stream<Path> paths = Files.walk(root)) {
      for (Path p : paths.sorted(Comparator.reverseOrder()).toList()) Files.deleteIfExists(p);
    }
  }
  public static void main(String[] args) throws Exception {
    Path root = Files.createTempDirectory("identity-demo-");
    try {
      Path source = root.resolve("Widget.java");
      Files.writeString(source,
          "package example.identity; public class Widget { public String label() { return \"alpha\"; } }");
      JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
      if (compiler == null || compiler.run(null, null, null, "-encoding", "UTF-8",
          "-d", root.toString(), source.toString()) != 0) throw new AssertionError("compile");
      URL[] urls = {root.toUri().toURL()};
      try (URLClassLoader first = new URLClassLoader(urls, ClassLoader.getPlatformClassLoader());
           URLClassLoader second = new URLClassLoader(urls, ClassLoader.getPlatformClassLoader())) {
        Class<?> one = first.loadClass("example.identity.Widget");
        Class<?> two = second.loadClass("example.identity.Widget");
        Object instance = one.getDeclaredConstructor().newInstance();
        boolean castDenied = false;
        try { two.cast(instance); } catch (ClassCastException ex) { castDenied = true; }
        System.out.println("same-binary-name=" + one.getName().equals(two.getName()));
        System.out.println("distinct-defining-loader=" + (one.getClassLoader() != two.getClassLoader()));
        System.out.println("distinct-class-object=" + (one != two));
        System.out.println("cross-loader-cast-denied=" + castDenied);
      }
    } finally { clean(root); }
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all ClassIdentityDemo.java
java ClassIdentityDemo
```

**Tested stdout:**

```text
same-binary-name=true
distinct-defining-loader=true
distinct-class-object=true
cross-loader-cast-denied=true
```

**Read carefully:**

1. `JavaCompiler` compiles **exactly one** source file, producing one bytecode version.
2. `first` and `second` see the exact same directory URL; yet **each loader defines** `Widget` itself.
3. `one.getName().equals(two.getName())` is true.
4. `one != two` and `one.getClassLoader()!=two.getClassLoader()` are true.
5. The instance created by `one` cannot be cast to `two`: `Class.cast` throws `ClassCastException`.

The issue does not lie in differing bytecode versions; even identical bytecode creates **two runtime types** when defined by two loaders.

### 5.2. Consequences for Shared Interfaces

If plugin A defines its own copy of `com.example.api.Plugin` and the host defines another copy, a class implementing the **plugin's copy** of the interface may not be recognized by the host as `instanceof com.example.api.Plugin`.

**Good design:** place service interfaces, contract DTOs, API annotations, and shared SPI in a shared parent/module so plugin loaders delegate loading of **the same Class object** for types at the boundary. Do not blindly copy all JARs into every plugin loader without distinguishing shared API from private implementation.

### 5.3. Class Identity Is Not Comparing Class Names

Do not check plugin compatibility with:

```java
if (a.getClass().getName().equals(b.getClass().getName())) { /* cast */ }
```

This snippet is **not type-safe enough**. You must check `Class.isAssignableFrom`, `instanceof`, the interface/classloader contract, and appropriate module policy. If communication is needed between two incompatible versions, pass through a **protocol/DTO defined by a common loader** or serialization with an explicit schema, rather than casting blindly.

## 6. Parent-First Delegation and the Limits of “Each Loader Has an Independent Namespace”

In the default `ClassLoader.loadClass`:

```text
loadClass(binaryName)
  |
  +-- Already loaded in this loader? -> return Class
  |
  +-- Parent (if present) -> ask parent
  |
  +-- Not found by parent -> child's findClass
  |
  +-- resolve/link when appropriate
```

**Parent-first** prevents a plugin from accidentally redefining shared/platform classes and reduces conflicting type identities at boundaries. However, this is the **default strategy**, not a JVM rule that every custom loader must obey. Some frameworks use controlled child-first delegation to isolate dependency versions.

### 6.1. Do Not Only Override loadClass and Assume Everything Is Child-First

A subtle point: **class lookup and resource lookup are two branches that can be overridden independently**.

If you override `loadClass` to be child-first while keeping the default parent-first `getResource`, the following can happen:

- Class `sample.Mode` is defined from **child**.
- Yet `child.getResource("sample/mode.txt")` retrieves content from **parent**.
- Both the class and the file have matching names/paths, yet they **do not come from the same artifact**.
- Config, schemas, message catalogs, or native files can be read in the wrong version.

The example in section 11 proves this scenario. In production, custom delegation must be considered for **both classes and resources**, with version isolation tests.

### 6.2. Delegation Does Not Perform Data Authorization by Itself

A parent-first loader can prevent a child from overriding certain shared classes, but it **does not make an untrusted plugin safe**. Bytecode can call permitted public APIs, use IO/network, or cause resource failures depending on sandbox/process policy. Do not treat parent-child arrangement as an authorization enforcement mechanism replacing process isolation.

## 7. Class.getResource and ClassLoader.getResource: Similar Names, Different Path Name Rules

A class loader is also responsible for finding **resources**: `.properties`, JSON schemas, templates, images, service descriptors, `.class` files... A resource is identified by a **path string with “/”**, not automatically an OS file `Path`.

Crucially important:

| API | Name without leading `/` | Name with leading `/` |
| --- | --- | --- |
| `Class.getResource("name.txt")` | **Relative** to the class's package | **Absolute** from the root of the resource namespace (strips the leading `/`) |
| `Class.getResourceAsStream("name.txt")` | Relative to package | Absolute from root |
| `ClassLoader.getResource("pkg/name.txt")` | Uses resource name **from root**, does not prepend package | **Does not** have the “leading / = absolute” rule like `Class`; avoid leading slash |
| `ClassLoader.getResourceAsStream("pkg/name.txt")` | Same as loader resource | Avoid leading slash |
| `Module.getResourceAsStream("pkg/name.txt")` | Resource belonging to the **module** | May strip leading slash per Module API, but subject to module encapsulation |

For example, if class `lesson.resources.Reader` is in package `lesson.resources`:

- `Reader.class.getResource("settings.txt")` looks for `lesson/resources/settings.txt`.
- `Reader.class.getResource("/lesson/resources/settings.txt")` looks for the exact same resource from root.
- `Reader.class.getClassLoader().getResource("lesson/resources/settings.txt")` uses the name from root **without leading /**.
- `Reader.class.getClassLoader().getResource("settings.txt")` looks for the resource at **root**, not inside the package.

### 7.1. Runnable Program: Confirming Naming Rules

Save `ResourceNamesDemo.java`, noting the `package` line at the top:

```java
package lesson.resources;
public class ResourceNamesDemo {
  public static void main(String[] args) {
    Class<?> anchor = ResourceNamesDemo.class;
    ClassLoader loader = anchor.getClassLoader();
    String full = "lesson/resources/ResourceNamesDemo.class";
    System.out.println("class-relative-found=" + (anchor.getResource("ResourceNamesDemo.class") != null));
    System.out.println("class-absolute-found=" + (anchor.getResource("/" + full) != null));
    System.out.println("class-wrong-root-missing=" + (anchor.getResource("/ResourceNamesDemo.class") == null));
    System.out.println("loader-no-leading-slash-found=" + (loader.getResource(full) != null));
    System.out.println("loader-leading-slash-missing=" + (loader.getResource("/" + full) == null));
  }
}
```

Compile with `-d .` because the file declares a package; run using the fully qualified name:

```bash
javac -encoding UTF-8 -Xlint:all -d . ResourceNamesDemo.java
java lesson.resources.ResourceNamesDemo
```

**Tested stdout:**

```text
class-relative-found=true
class-absolute-found=true
class-wrong-root-missing=true
loader-no-leading-slash-found=true
loader-leading-slash-missing=true
```

**Note:** the demo uses `ResourceNamesDemo.class` as an already-available post-compilation resource to avoid preparing an extra text file. For actual JSON/properties files, you must **package them into the right directory/JAR/module**; a class loader does not automatically search arbitrary files in the working directory.

## 8. Reading Resources Safely with Streams, UTF-8, and try-with-resources

Do not unconditionally take `URL.getFile()` and convert it into `new File(...)`. A resource URL can use various schemes:

- `file:` when the class/resource is in a directory.
- `jar:` when inside a JAR; e.g., `jar:file:/...!/config/app.txt`.
- `jrt:` for modules inside the JDK runtime image.
- Framework/container-specific schemes.

**A resource is not necessarily an OS file that can be edited/deleted directly.** To read content, use `getResourceAsStream` and **close the stream** with try-with-resources.

### 8.1. Runnable Program: Creating a UTF-8 Resource in a Temporary Directory

Save `ResourceStreamDemo.java`:

```java
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
public class ResourceStreamDemo {
  public static void main(String[] args) throws Exception {
    Path root = Files.createTempDirectory("resource-demo-");
    try {
      Files.createDirectories(root.resolve("assets"));
      Files.writeString(root.resolve("assets/greeting.txt"), "xin-chao",
          StandardCharsets.UTF_8);
      try (URLClassLoader loader = new URLClassLoader(new URL[]{root.toUri().toURL()}, null)) {
        String data;
        try (InputStream in = loader.getResourceAsStream("assets/greeting.txt")) {
          if (in == null) throw new AssertionError("missing resource");
          data = new String(in.readAllBytes(), StandardCharsets.UTF_8);
        }
        System.out.println("resource-text=" + data);
        System.out.println("url-present=" + (loader.getResource("assets/greeting.txt") != null));
        System.out.println("missing-is-null=" + (loader.getResourceAsStream("assets/missing.txt") == null));
        System.out.println("leading-slash-not-used=" + (loader.getResource("/assets/greeting.txt") == null));
      }
    } finally {
      Files.deleteIfExists(root.resolve("assets/greeting.txt"));
      Files.deleteIfExists(root.resolve("assets"));
      Files.deleteIfExists(root);
    }
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all ResourceStreamDemo.java
java ResourceStreamDemo
```

**Tested stdout:**

```text
resource-text=xin-chao
url-present=true
missing-is-null=true
leading-slash-not-used=true
```

**Key points to remember:**

1. `getResourceAsStream` returns `null` if the resource is not found or not accessible according to the API.
2. Streams can hold file/JAR handles; **close them**.
3. `StandardCharsets.UTF_8` determines the charset, independent of the default platform encoding.
4. Resource names use `/` even on Windows.
5. After reading finishes, the URLClassLoader is also closed.
6. The example uses **a local source created by the program**, so it does not open Internet files or run untrusted code.

### 8.2. When a Resource Is Missing

Production code generally should not let an accidental `NullPointerException` appear at `new InputStreamReader(null)`. Produce a clear exception:

```java
try (InputStream in = Objects.requireNonNull(
        anchor.getResourceAsStream("/app/defaults.properties"),
        "Missing packaged resource: /app/defaults.properties")) {
    // Read and validate content.
}
```

This is a **snippet** requiring imports and the `anchor` variable. `Objects.requireNonNull` only checks that the resource exists; it **does not validate the content** and does not guarantee a safe origin. For user-controlled resources, restrict names, size, and parser policy.

## 9. Duplicate Resource Names: getResource and getResources

If two JARs or two loaders provide the same resource path, `getResource(name)` selects only **one URL** according to the search policy; `getResources(name)` lists **multiple URLs**.

With the default `ClassLoader` implementation, resource search **asks the parent first**, then the child's `findResource`; `getResources` also places parent resources before child resources. **Do not** apply this conclusion to all custom loaders: implementations can override it.

With multiple **named modules defined by the same loader**, the Javadoc also warns that the ordering of modules containing a resource with the same name **is not guaranteed**. Therefore, do not rely on a guessed “classpath lookup” order when the module graph is complex.

### 9.1. Program: Parent and Child Both Have a Resource

Save `ParentFirstResourceDemo.java`:

```java
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import java.util.stream.*;
public class ParentFirstResourceDemo {
  static String read(URL url) throws IOException {
    try (InputStream in = url.openStream()) {
      return new String(in.readAllBytes(), StandardCharsets.UTF_8);
    }
  }
  public static void main(String[] args) throws Exception {
    Path root = Files.createTempDirectory("duplicate-resource-");
    try {
      Path parent = Files.createDirectories(root.resolve("parent/config"));
      Path child = Files.createDirectories(root.resolve("child/config"));
      Files.writeString(parent.resolve("mode.txt"), "PARENT");
      Files.writeString(child.resolve("mode.txt"), "CHILD");
      try (URLClassLoader parentLoader = new URLClassLoader(
               new URL[]{root.resolve("parent").toUri().toURL()}, null);
           URLClassLoader childLoader = new URLClassLoader(
               new URL[]{root.resolve("child").toUri().toURL()}, parentLoader)) {
        URL first = childLoader.getResource("config/mode.txt");
        List<URL> all = Collections.list(childLoader.getResources("config/mode.txt"));
        System.out.println("single-resource=" + read(Objects.requireNonNull(first)));
        System.out.println("resource-count=" + all.size());
        System.out.println("resource-order=" + read(all.get(0)) + "," + read(all.get(1)));
      }
    } finally {
      try (Stream<Path> paths = Files.walk(root)) {
        for (Path p : paths.sorted(Comparator.reverseOrder()).toList()) Files.deleteIfExists(p);
      }
    }
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all ParentFirstResourceDemo.java
java ParentFirstResourceDemo
```

**Tested stdout:**

```text
single-resource=PARENT
resource-count=2
resource-order=PARENT,CHILD
```

**Explanation:** parent and child reside in two independent folders with different contents under the same `config/mode.txt`. Following parent-first, `getResource` returns the URL from the parent; `getResources` finds both, ordered parent then child in the demo configuration.

### 9.2. Production Consequences

- An old `config.yaml` file in a shared dependency can shadow a plugin's newer file.
- `META-INF/services/...` can appear in multiple artifacts; a loader/service mechanism must enumerate them, not just read “the first file.”
- A JSON schema loaded from the wrong resource version can cause new code to parse incompatibly.
- If you truly need **a resource belonging to the same artifact as the plugin class**, control the lookup scope and verify the URL origin rather than just passing the path to a loader that has a parent.
- Do not arbitrarily merge config files with the same name if semantics do not support merging.

## 10. Child-First Class Loading Does Not Imply Child-First Resource Loading

Class delegation and resource delegation are **two separate mechanisms**. A custom loader can override `loadClass` to prefer the child for a class while still inheriting parent-first `getResource`.

### 10.1. Program: Class from CHILD but Resource from PARENT

Save `ChildFirstMismatchDemo.java`:

```java
import java.io.*;
import java.lang.reflect.Method;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.Comparator;
import java.util.stream.Stream;
import javax.tools.JavaCompiler;
import javax.tools.ToolProvider;
public class ChildFirstMismatchDemo {
  static void build(Path dir, String text) throws Exception {
    Files.createDirectories(dir.resolve("sample"));
    Path source = dir.resolve("Mode.java");
    Files.writeString(source, "package sample; public class Mode { public static String origin(){ return \"" + text + "\"; }}");
    JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
    if (compiler == null || compiler.run(null,null,null, "-encoding","UTF-8","-d",
        dir.toString(), source.toString()) != 0) throw new AssertionError("compile");
    Files.writeString(dir.resolve("sample/mode.txt"), text, StandardCharsets.UTF_8);
  }
  static String read(URL resource) throws IOException {
    try (InputStream in = resource.openStream()) {
      return new String(in.readAllBytes(), StandardCharsets.UTF_8);
    }
  }
  public static void main(String[] args) throws Exception {
    Path root = Files.createTempDirectory("child-first-demo-");
    try {
      Path parentDir = Files.createDirectory(root.resolve("parent"));
      Path childDir = Files.createDirectory(root.resolve("child"));
      build(parentDir, "PARENT");
      build(childDir, "CHILD");
      try (URLClassLoader parent = new URLClassLoader(
              new URL[]{parentDir.toUri().toURL()}, ClassLoader.getPlatformClassLoader());
           URLClassLoader child = new URLClassLoader(
              new URL[]{childDir.toUri().toURL()}, parent) {
             @Override protected Class<?> loadClass(String name, boolean resolve)
                 throws ClassNotFoundException {
               if (!name.equals("sample.Mode")) return super.loadClass(name, resolve);
               synchronized (getClassLoadingLock(name)) {
                 Class<?> found = findLoadedClass(name);
                 if (found == null) found = findClass(name);
                 if (resolve) resolveClass(found);
                 return found;
               }
             }
           }) {
        Class<?> fromParent = parent.loadClass("sample.Mode");
        Class<?> fromChild = child.loadClass("sample.Mode");
        Method method = fromChild.getMethod("origin");
        System.out.println("child-class=" + method.invoke(null));
        System.out.println("different-classes=" + (fromChild != fromParent));
        System.out.println("resource-from-parent=" + read(
            java.util.Objects.requireNonNull(child.getResource("sample/mode.txt"))));
      }
    } finally {
      try (Stream<Path> paths = Files.walk(root)) {
        for (Path p : paths.sorted(Comparator.reverseOrder()).toList()) Files.deleteIfExists(p);
      }
    }
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all ChildFirstMismatchDemo.java
java ChildFirstMismatchDemo
```

**Tested stdout:**

```text
child-class=CHILD
different-classes=true
resource-from-parent=PARENT
```

### 10.2. Why Does the Demo Intentionally Override Only One Class Name?

This is a **safe sandboxed illustration**, not a production-ready child-first loader. It overrides `loadClass` for **only the name `sample.Mode`**; all other classes delegate by default. Overriding broadly while ignoring JVM constraints can run into `java.*` package restrictions, duplicate class definitions, loader constraints, `LinkageError`, and races.

**Do not copy the illustrative loader verbatim to load untrusted plugins.** A production loader must protect shared API namespaces, define packages properly, handle concurrency, signing/code source when appropriate, JPMS, resource search policy, and lifecycle.

### 10.3. Implementation Rules

If a product requires child-first classes, determine:

1. Which packages must always be parent-first: `java.*`, shared host APIs, SPI/DTO contracts.
2. Which packages may be self-defined by the plugin.
3. Whether resource lookup follows the corresponding policy.
4. How duplicate resources are selected/merged.
5. Whether the custom loader has a parallel-capable policy and proper locking.
6. Whether modules/classloaders are defining the same package with runtime restrictions.
7. If a plugin is reloaded, whether old refs are released or retained.
8. Whether resource URLs can survive after the underlying loader has closed.
9. Whether the origin/version of configs is accurately checked.
10. Whether casts, `ServiceLoader`, reflection, and serialized messages across the boundary are tested.

## 11. Thread Context Class Loader (TCCL) and Resource Visibility

In a container/plugin architecture, an infrastructure library is defined by a parent loader yet needs to find implementations/resources of a plugin owned by a child loader.

The problem:

```text
Host library runs under parent loader
    |
    +-- Parent does not see plugin.jar on its search path
    |
Thread handling plugin request:
    |
    +-- TCCL = plugin loader
    |
    +-- Framework obtains Thread.currentThread().getContextClassLoader()
             to look up plugin providers/resources
```

**TCCL is a reference on a thread**, which can be changed and inherited along thread lifecycles depending on creation/scheduling. It does **not** make every class/resource request automatically use the context loader: code calling `getClassLoader` on its own class still uses its defining loader; a library only sees the plugin via TCCL if it **intentionally uses it**.

### 11.1. Program: Resource Only Present in the Plugin Loader

Save `ContextClassLoaderDemo.java`:

```java
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
public class ContextClassLoaderDemo {
  public static void main(String[] args) throws Exception {
    Path root = Files.createTempDirectory("context-resource-");
    ClassLoader original = Thread.currentThread().getContextClassLoader();
    try {
      Files.createDirectories(root.resolve("plugins"));
      Files.writeString(root.resolve("plugins/feature.txt"), "plugin-available");
      try (URLClassLoader plugin = new URLClassLoader(
          new URL[]{root.toUri().toURL()}, original)) {
        boolean absentFromApplication =
            ContextClassLoaderDemo.class.getClassLoader().getResource("plugins/feature.txt") == null;
        Thread.currentThread().setContextClassLoader(plugin);
        String loaded;
        try (InputStream in = Thread.currentThread().getContextClassLoader()
            .getResourceAsStream("plugins/feature.txt")) {
          if (in == null) throw new AssertionError("plugin resource missing");
          loaded = new String(in.readAllBytes(), StandardCharsets.UTF_8);
        } finally {
          Thread.currentThread().setContextClassLoader(original);
        }
        System.out.println("app-does-not-see-plugin=" + absentFromApplication);
        System.out.println("context-loads=" + loaded);
        System.out.println("context-restored=" +
            (Thread.currentThread().getContextClassLoader() == original));
      }
    } finally {
      Thread.currentThread().setContextClassLoader(original);
      Files.deleteIfExists(root.resolve("plugins/feature.txt"));
      Files.deleteIfExists(root.resolve("plugins"));
      Files.deleteIfExists(root);
    }
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all ContextClassLoaderDemo.java
java ContextClassLoaderDemo
```

**Tested stdout:**

```text
app-does-not-see-plugin=true
context-loads=plugin-available
context-restored=true
```

**Key point to remember:** both the program class and the plugin resource reside in the JVM, but in **different loader scopes**. When TCCL is assigned the plugin loader, APIs using TCCL can see the file; the program's original class loader still does not know about the plugin folder.

### 11.2. TCCL in a Thread Pool

A thread pool **reuses threads**; if the application sets TCCL for request A and fails to restore it, request B on the same worker can see plugin A by mistake. This is **context leakage**, causing mixed-up resources, SPI providers, class loader retention, or security confusion.

Correct pattern:

```java
Thread thread = Thread.currentThread();
ClassLoader before = thread.getContextClassLoader();
try {
    thread.setContextClassLoader(pluginLoader);
    // Only execute the assigned work segment under the plugin context.
} finally {
    thread.setContextClassLoader(before);
}
```

This is a snippet. `pluginLoader` must have valid lifecycle ownership. **Do not turn TCCL into a general session data store**, and do not assume every asynchronous completion runs on the same thread as where it was originally set.

## 12. ServiceLoader: SPI Protocol and Context Class Loader

`java.util.ServiceLoader` is the current API for service provider discovery. The convenience overload:

```java
ServiceLoader.load(Greeting.class)
```

is equivalent in loader selection to:

```java
ServiceLoader.load(
    Greeting.class,
    Thread.currentThread().getContextClassLoader())
```

when using appropriate classpath/service configuration. This is why TCCL commonly appears in infrastructure libraries: the library may be loaded by a parent, while the provider resides in a plugin loader.

### 12.1. Class Identity Contract in SPI

- The `Greeting` interface must be **recognized by both host and provider as the same Class object**.
- The provider must have a constructor/configuration matching the `ServiceLoader` contract.
- On the classpath, the service descriptor at `META-INF/services/<service-binary-name>` lists provider names.
- In named modules, `uses`/`provides ... with ...` is the module-aware mechanism; classpath-only file descriptors should not be treated as the whole story.
- `ServiceLoader` can lazily instantiate providers and throw `ServiceConfigurationError`; a clear error policy and scope/lifetime are needed.
- Do not cache a global `ServiceLoader` regardless of TCCL/module layer changes.

### 12.2. Program: Independent Provider Discovered via TCCL

Save `ServiceContextDemo.java`, including the `package` line:

```java
package demo.spi;
import java.io.IOException;
import java.net.*;
import java.nio.file.*;
import java.util.*;
import java.util.stream.Stream;
import java.util.Comparator;
import javax.tools.*;
public class ServiceContextDemo {
  public interface Greeting { String hello(); }
  public static void main(String[] args) throws Exception {
    Path root = Files.createTempDirectory("service-loader-demo-");
    ClassLoader original = Thread.currentThread().getContextClassLoader();
    try {
      Path source = root.resolve("HelloProvider.java");
      Files.writeString(source,
          "package providers; public class HelloProvider implements demo.spi.ServiceContextDemo.Greeting " +
          "{ public String hello() { return \"provider-ok\"; } }");
      JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
      if (compiler == null || compiler.run(null, null, null, "-encoding", "UTF-8",
          "-classpath", System.getProperty("java.class.path"), "-d",
          root.toString(), source.toString()) != 0) throw new AssertionError("compile");
      Path services = Files.createDirectories(root.resolve("META-INF/services"));
      Files.writeString(services.resolve(Greeting.class.getName()), "providers.HelloProvider\n");
      try (URLClassLoader plugin = new URLClassLoader(
          new URL[]{root.toUri().toURL()}, ServiceContextDemo.class.getClassLoader())) {
        Thread.currentThread().setContextClassLoader(plugin);
        List<Greeting> providers = new ArrayList<>();
        for (Greeting provider : ServiceLoader.load(Greeting.class)) providers.add(provider);
        System.out.println("service-provider-count=" + providers.size());
        System.out.println("service-message=" + providers.get(0).hello());
        System.out.println("provider-loader-is-plugin=" +
            (providers.get(0).getClass().getClassLoader() == plugin));
        System.out.println("interface-parent-defined=" +
            (providers.get(0) instanceof Greeting));
      }
    } finally {
      Thread.currentThread().setContextClassLoader(original);
      try (Stream<Path> paths = Files.walk(root)) {
        for (Path p : paths.sorted(Comparator.reverseOrder()).toList()) Files.deleteIfExists(p);
      }
    }
  }
}
```

Compile from a directory with write permission; no external JAR is needed because the provider is compiled at runtime:

```bash
javac -encoding UTF-8 -Xlint:all -d . ServiceContextDemo.java
java demo.spi.ServiceContextDemo
```

**Tested stdout:**

```text
service-provider-count=1
service-message=provider-ok
provider-loader-is-plugin=true
interface-parent-defined=true
```

**Explanation:** `Greeting` is defined by the application's loader. Plugin class `providers.HelloProvider` is compiled into a temporary directory, and the service descriptor only contains the provider name. `ServiceLoader.load(Greeting.class)` uses TCCL pointing to the plugin loader, finds the provider, and the provider implements the exact `Greeting` from the parent, so casting/`instanceof` is valid.

### 12.3. Error When Copying the Interface into the Plugin

If the plugin also contains a copy of `demo.spi.ServiceContextDemo$Greeting` and a custom loader loads the entire API package **child-first**, the provider may implement the “plugin's Greeting” instead of the “host's Greeting.” Result: `ServiceLoader` may report the provider is **not a subtype** or the application cannot cast it. The solution is not using reflection to “force cast”; **define the shared API loader/JPMS boundary properly**.

## 13. Class.forName and Consequences of Initialization

`Class.forName(name,true,loader)` loads/links/initializes per contract; when `initialize=false`, that is **not** a guarantee the initializer will never run later.

### 13.1. Program: Difference Between false and true

Save `ClassInitializationDemo.java`:

```java
public class ClassInitializationDemo {
  private static int initialized = 0;
  static final class Probe {
    static { initialized++; }
    static String message() { return "ready"; }
  }
  public static void main(String[] args) throws Exception {
    String name = ClassInitializationDemo.class.getName() + "$Probe";
    ClassLoader loader = ClassInitializationDemo.class.getClassLoader();
    Class<?> withoutInit = Class.forName(name, false, loader);
    boolean stillZero = initialized == 0;
    Class<?> withInit = Class.forName(name, true, loader);
    boolean exactlyOne = initialized == 1;
    Class.forName(name, true, loader);
    System.out.println("load-without-init=" + stillZero);
    System.out.println("initialized-on-true=" + exactlyOne);
    System.out.println("no-repeat-initialize=" + (initialized == 1));
    System.out.println("same-class-object=" + (withoutInit == withInit));
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all ClassInitializationDemo.java
java ClassInitializationDemo
```

**Tested stdout:**

```text
load-without-init=true
initialized-on-true=true
no-repeat-initialize=true
same-class-object=true
```

**Key point to remember:** initialization happens once for the same runtime Class per JVM rules. Loading a class **with a different defining loader** creates another runtime Class; initialization for that version of the class can occur separately. Do not use class initialization as a “single JVM-wide global singleton” if the app has multiple loaders.

### 13.2. If the Class Name Comes from Input

If a system lets users pass arbitrary class names and calls `Class.forName(name,true,loader)`, they can trigger static initialization of code already on the classpath, causing unwanted side effects. **Use allowlists, package policies, verification, and trust boundaries**; do not treat the ability to load a class as authorization.

## 14. ClassNotFoundException Differs from NoClassDefFoundError

Two error types are frequently confused:

- `ClassNotFoundException`: a class lookup operation by name such as `loadClass`/`Class.forName` cannot find the requested class.
- `NoClassDefFoundError`: the JVM attempted to use/resolve a referenced definition, but a dependency class could not be found or defined when needed; this is a `LinkageError`, not a checked exception.
- `ExceptionInInitializerError`: class initialization failed due to an exception in a static initializer.
- `UnsupportedClassVersionError`: the bytecode version is not supported by the JDK runtime.
- `ClassCastException`: class identity/type mismatch during a cast.
- `ServiceConfigurationError`: SPI provider configuration/loading failed; may be caused by identity mismatch.
- `SecurityException` or access errors: other categories depending on the API and policy.

**Do not catch `ClassNotFoundException` and assume every plugin failure means “missing JAR file.”** The real error can appear when a dependency is resolved at invocation time.

### 14.1. Program: Dependent Exists but Dependency Disappears

Save `MissingDependencyDemo.java`:

```java
import java.io.IOException;
import java.lang.reflect.InvocationTargetException;
import java.net.*;
import java.nio.file.*;
import java.util.Comparator;
import java.util.stream.Stream;
import javax.tools.*;
public class MissingDependencyDemo {
  public static void main(String[] args) throws Exception {
    Path root = Files.createTempDirectory("missing-dependency-");
    try {
      Path dependent = root.resolve("Dependent.java");
      Path requirement = root.resolve("Requirement.java");
      Files.writeString(requirement,
          "package tests; public class Requirement { public static String read(){return \"ok\";} }");
      Files.writeString(dependent,
          "package tests; public class Dependent { public static String read(){return Requirement.read();} }");
      JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
      if (compiler == null || compiler.run(null,null,null,"-encoding","UTF-8","-d",
          root.toString(),requirement.toString(),dependent.toString()) != 0)
        throw new AssertionError("compile");
      Files.delete(root.resolve("tests/Requirement.class"));
      try (URLClassLoader loader = new URLClassLoader(
          new URL[]{root.toUri().toURL()}, ClassLoader.getPlatformClassLoader())) {
        boolean notFound = false, linkage = false;
        try { loader.loadClass("tests.Unknown"); }
        catch (ClassNotFoundException ex) { notFound = true; }
        Class<?> resolved = loader.loadClass("tests.Dependent");
        try { resolved.getMethod("read").invoke(null); }
        catch (InvocationTargetException ex) {
          linkage = ex.getCause() instanceof NoClassDefFoundError;
        }
        System.out.println("missing-class-not-found=" + notFound);
        System.out.println("missing-runtime-dependency=" + linkage);
        System.out.println("dependent-defined=" + (resolved.getClassLoader() == loader));
      }
    } finally {
      try (Stream<Path> paths = Files.walk(root)) {
        for (Path p : paths.sorted(Comparator.reverseOrder()).toList()) Files.deleteIfExists(p);
      }
    }
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all MissingDependencyDemo.java
java MissingDependencyDemo
```

**Tested stdout:**

```text
missing-class-not-found=true
missing-runtime-dependency=true
dependent-defined=true
```

**Explanation:**

1. The JDK compiler creates `tests.Requirement` and `tests.Dependent`.
2. The demo deletes `Requirement.class` **in the temporary directory**, without deleting source/project files.
3. `loader.loadClass("tests.Unknown")` reports `ClassNotFoundException`: the class requested by name does not exist.
4. `tests.Dependent` still loads.
5. When calling `Dependent.read()`, the JVM needs `Requirement`, which no longer has a binary representation. The underlying `NoClassDefFoundError` is wrapped by reflection inside `InvocationTargetException`.
6. This is a dependency/runtime linkage error, **not an ordinary resource path access error**.

### 14.2. How to Fix

- Inspect the dependency graph and class loader visibility, not just the top-level JAR.
- Compare binary versions and where shared APIs are defined.
- With `ServiceLoader`, check provider subtype identity and the service descriptor.
- Do not “fix” it by copying duplicate API JARs into every plugin when class identity is the cause.
- Do not hide errors with `catch(Throwable ignored)` and then try to use the plugin in an undefined state.

## 15. JPMS: Resources in Named Modules Can Be Encapsulated

Since Java 9, module boundaries introduce a new level of rules. **A resource path existing** does not guarantee every loader/caller can find it.

APIs to distinguish:

- `ClassLoader.getResource(name)` / `getResources(name)`: with named modules, the API has strict limits: non-`.class` resources in a named module's package can typically only be discovered when the package is **open unconditionally**.
- `Class.getResourceAsStream(name)` on a class belonging to a named module: accesses module resources based on the caller and **module encapsulation**.
- `Module.getResourceAsStream(name)`: reads a resource of the selected module, checking whether the package is **open to the caller module**; `.class` resources have an important exception.
- `exports` on public API packages **is not the same as** `opens` on a package for deep resource/reflection access.

**Do not conclude** “if `ClassLoader.getResource` returns null, the file is definitely not packaged.” It can also be blocked by module encapsulation, loader scope, or a custom lookup policy.

### 15.1. Resources Belonging to a Package and Module Boundary

With module `example.library` containing resource `com/example/lib/config.properties` in package `com.example.lib`:

```java
module example.library {
    exports com.example.lib.api;
    opens com.example.lib to example.app;
}
```

This is a **`module-info.java` snippet**, not a standalone program; it requires module `example.app` to exist and be declared properly. `opens` intentionally grants the app module deep resource/reflection access according to the rules. `ClassLoader.getResource` also requires **open unconditionally** for non-class resources inside a named module package, so *qualified opens* does not automatically make every classloader-wide resource lookup see the resource.

This is an easy difference to miss if you only test classpath/unnamed modules.

### 15.2. Program: `java.base` Exports `java.lang` but Does Not Open This Package

Save `ModuleResourceDemo.java`:

```java
import java.io.*;
public class ModuleResourceDemo {
  public static void main(String[] args) throws Exception {
    Module core = String.class.getModule();
    Module caller = ModuleResourceDemo.class.getModule();
    boolean classVisible;
    try (InputStream in = core.getResourceAsStream("java/lang/String.class")) {
      classVisible = in != null;
    }
    System.out.println("java-base-named=" + core.isNamed());
    System.out.println("java-lang-exported=" + core.isExported("java.lang", caller));
    System.out.println("java-lang-not-open=" + !core.isOpen("java.lang", caller));
    System.out.println("class-resource-visible=" + classVisible);
    System.out.println("app-unnamed-module=" + !caller.isNamed());
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all ModuleResourceDemo.java
java ModuleResourceDemo
```

**Tested stdout with Java 17 default classpath, without `--add-opens`:**

```text
java-base-named=true
java-lang-exported=true
java-lang-not-open=true
class-resource-visible=true
app-unnamed-module=true
```

Why can `String.class` be read even though `java.lang` is not opened? For `Module.getResourceAsStream`, resource names ending in `.class` are **a special case that is not encapsulated** per the resource rules. This does **not** mean you have permission to execute arbitrary code or read all private resources in `java.base`.

**Do not hard-code** opens output if the JVM is launched with module-opening flags. Those flags can alter the result. The lesson uses the tested default JVM configuration.

### 15.3. META-INF/services Is a Special Case

On the classpath, `META-INF/services/com.example.Plugin` is a descriptor file, not a valid Java package to reason about like ordinary package exports. Service provider discovery for named modules also relies on `provides`/`uses` in `module-info.java`. Do not arbitrarily apply `ClassLoader.getResource` rules to every `ServiceLoader` discovery mode.

## 16. URLClassLoader and JAR Resources

`URLClassLoader` can locate classes/resources from a directory or JAR on `URL[]`. For a resource from a JAR, the `URL` usually has protocol `jar`; do not treat it as an OS file whose path matches the resource name.

### 16.1. Program: Creating a Small JAR, Reading a Resource, and Closing Properly

Save `JarResourceDemo.java`:

```java
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.jar.*;
public class JarResourceDemo {
  public static void main(String[] args) throws Exception {
    Path dir = Files.createTempDirectory("jar-resource-fixed-");
    Path jar = dir.resolve("demo.jar");
    try {
      try (JarOutputStream out = new JarOutputStream(Files.newOutputStream(jar))) {
        out.putNextEntry(new JarEntry("config/app.txt"));
        out.write("jar-data".getBytes(StandardCharsets.UTF_8));
        out.closeEntry();
      }
      try (URLClassLoader loader = new URLClassLoader(
          new URL[]{jar.toUri().toURL()}, null)) {
        URL resource = loader.getResource("config/app.txt");
        if (resource == null) throw new AssertionError("missing JAR resource");
        String data;
        try (InputStream in = loader.getResourceAsStream("config/app.txt")) {
          if (in == null) throw new AssertionError("missing stream");
          data = new String(in.readAllBytes(), StandardCharsets.UTF_8);
        }
        System.out.println("resource-protocol=" + resource.getProtocol());
        System.out.println("resource-text=" + data);
        System.out.println("missing-jar-resource=" + (loader.getResource("config/nope.txt") == null));
      }
    } finally {
      Files.deleteIfExists(jar);
      Files.deleteIfExists(dir);
    }
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all JarResourceDemo.java
java JarResourceDemo
```

**Tested stdout:**

```text
resource-protocol=jar
resource-text=jar-data
missing-jar-resource=true
```

**Explanation:**

- `JarOutputStream` creates only a small JAR containing `config/app.txt` in a temporary directory.
- `URLClassLoader` serves the resource via the `jar` URL protocol.
- The code uses `loader.getResourceAsStream` and try-with-resources to read it.
- `URLClassLoader.close()` closes the file handles/JAR files managed by the loader, allowing JAR deletion in testing on Windows.

### 16.2. A Practical Trap: URL.openStream and JarURLConnection Caching

`URL.openStream()` on a `jar:` URL can interact with `JarURLConnection` and URL-handler-level **caching**. In some situations, the stream is closed yet the **JAR file remains held open by the cache**, preventing Windows from deleting the JAR even after `URLClassLoader` has closed.

When reading a resource from `URLClassLoader` and wanting the loader to control the lifecycle, prefer `loader.getResourceAsStream(name)` and close the stream/loader. If code must use `URLConnection` directly, consider `setUseCaches(false)` before opening the stream in hot-reload/delete contexts, but test against the specific JDK/container. **Do not treat `close()` as a mechanism that immediately forces all external URLs to drop file handles.**

### 16.3. Multi-Release JARs

Java supports multi-release JARs for bytecode/version-specific entries. When packaging resources/classes by release, do not assume every `java -jar`/custom loader always picks the same path version without checking JAR metadata and runtime behavior. For plugins with versioned resources/schemas, test the exact JDK/version and packaging strategy in use.

## 17. Closing a Loader Does Not Mean Immediately “Unloading” Defined Classes

`URLClassLoader.close()` prevents certain further loading operations and releases resources such as JAR handles, yet it **does not immediately delete loaded Class objects**. Already-loaded classes can still be used while references and appropriate dependencies remain.

### 17.1. Program: Class Remains Usable After close()

Save `CloseLoaderDemo.java`:

```java
import java.io.IOException;
import java.net.*;
import java.nio.file.*;
import java.util.Comparator;
import java.util.stream.Stream;
import javax.tools.*;
public class CloseLoaderDemo {
  public static void main(String[] args) throws Exception {
    Path root = Files.createTempDirectory("close-loader-");
    try {
      Path source = root.resolve("Alive.java");
      Files.writeString(source,
          "package isolated; public class Alive { public static String ping(){return \"still-running\";} }");
      JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
      if (compiler == null || compiler.run(null,null,null,"-d",root.toString(),
          source.toString()) != 0) throw new AssertionError("compile");
      URLClassLoader loader = new URLClassLoader(
          new URL[]{root.toUri().toURL()}, ClassLoader.getPlatformClassLoader());
      Class<?> loaded;
      try { loaded = loader.loadClass("isolated.Alive"); }
      finally { loader.close(); }
      String ping = (String) loaded.getMethod("ping").invoke(null);
      System.out.println("closed-loader-reference-retained=" + (loaded.getClassLoader() == loader));
      System.out.println("previously-loaded-class-callable=" + ping);
    } finally {
      try (Stream<Path> paths = Files.walk(root)) {
        for (Path p : paths.sorted(Comparator.reverseOrder()).toList()) Files.deleteIfExists(p);
      }
    }
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all CloseLoaderDemo.java
java CloseLoaderDemo
```

**Tested stdout:**

```text
closed-loader-reference-retained=true
previously-loaded-class-callable=still-running
```

**Do not infer:** once the loader closes, all loaded methods must fail. Handles/Classes/objects can remain alive. To unload a plugin:

- Stop the plugin's tasks and threads.
- Restore TCCL.
- Close resource streams/JAR/loader.
- Remove references from registries, static caches, thread locals, and scheduled callbacks.
- Release class objects, instances, and method handles held by the host.
- Use GC/classloader metrics tools to **observe**, rather than treating `System.gc()` as a guaranteed unload command.
- Do not retain strong references to the plugin classloader in `ServiceLoader` or host-level caches forever.

### 17.2. Why Does Hot Reload Often Leak Memory?

Each reload can create a new defining loader, thereby creating new class identities. If the host's cache still holds an instance/class from an old loader, the old loader is not collected, and class metadata and plugin data can accumulate. We need lifecycle management, not just calling `close()`.

## 18. Resource Name Is Not an Arbitrary User-Specified Path

`ClassLoader.getResourceAsStream(name)` takes a resource path within the loader's namespace, not a security policy. If you concatenate user input directly into the path without validation, users may request resources outside the permitted list — depending on the loader and layout.

A safer policy:

1. **Allowlist** valid resource identifiers; do not accept arbitrary paths.
2. Normalize/inspect names; disallow `../` or path separators if the API only allows simple identifiers.
3. Do not accept user-controlled JAR URLs or directories without a trust policy.
4. Enforce a resource size limit before `readAllBytes()` in production systems.
5. Parse data as untrusted input; for XML/JSON/YAML apply the corresponding parser security configurations.
6. Do not treat resource existence as proof that the caller has permission to access a business secret.
7. Do not use a class loader to run untrusted bytecode in the same JVM and call it a sandbox.

### 18.1. Program: Validating a Resource Identifier Before Concatenation

Save `ResourceNameGuardDemo.java`:

```java
public class ResourceNameGuardDemo {
  static String approvedName(String userProvided) {
    if (!userProvided.matches("[A-Za-z0-9_-]{1,32}\\.properties"))
      throw new IllegalArgumentException("invalid resource identifier");
    return "profiles/" + userProvided;
  }
  public static void main(String[] args) {
    String safe = approvedName("default.properties");
    int blocked = 0;
    for (String input : new String[]{"../secret.txt", "/etc/passwd", "nested/route.properties",
        "bad:name.properties", "longname.properties/"}) {
      try { approvedName(input); } catch (IllegalArgumentException ex) { blocked++; }
    }
    System.out.println("safe-resource-path=" + safe);
    System.out.println("blocked-names=" + blocked);
    System.out.println("name-validation-not-a-sandbox=true");
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all ResourceNameGuardDemo.java
java ResourceNameGuardDemo
```

**Tested stdout:**

```text
safe-resource-path=profiles/default.properties
blocked-names=5
name-validation-not-a-sandbox=true
```

The regex in the demo enforces a policy of **fixed names ending in `.properties`**, disallowing slashes or dot-dot paths. This is a validation layer and **has no effect on isolating bytecode**. If resources contain secrets, those secrets still need ACLs, encryption, or a separate process/storage boundary.

## 19. Practical Plugin Design and Principles of Secure Class Loading

A design should look like:

```text
                         HOST
              Shared service interface/API
                       + DTO contract
                            |
                   Parent class loader
                            |
           +----------------+---------------+
           |                                |
    Plugin loader A                  Plugin loader B
    Implementation A                 Implementation B
    Private dependencies             Private dependencies
    Plugin resources                 Plugin resources
           |                                |
           +--------------+-----------------+
                          |
           Host only uses shared SPI API
           No arbitrary plugin-to-plugin cast
```

### 19.1. Who Should Define the Shared API?

Choose a clear authority:

- The host classloader or shared module defines the service interface.
- Plugins **delegate** to that authority when loading interface/API contracts.
- Plugins can keep private implementations/dependencies if policy permits.
- Avoid duplicate resources/classes causing shadowing at the exact API paths.
- The host verifies subtypes with `isAssignableFrom` or `ServiceLoader`, rather than comparing raw class names.
- With modules, check `requires`/`exports`/`opens`; do not assume every classloader has permission to see every provider.

### 19.2. When Is a Custom Class Loader Needed?

Only when requirements genuinely include plugin isolation, multiple versions, dynamic code generation, in-memory definitions, or reload. If a small application lacks these needs, a classpath/module path with a clear build dependency graph is usually more reliable.

### 19.3. Security Does Not Mean “Any Plugin Can Run in the Same JVM”

Class loader boundaries provide **class namespace isolation**, not a complete security boundary. Java no longer considers `SecurityManager` a standard option for sandboxing new applications. If code is **untrusted**, prefer process/container isolation and explicit OS/network/filesystem permissions, signing/verifying artifacts, and supply-chain policies.

## 20. Resource Configuration Issues in Real Applications

### 20.1. Classpath and Working Directory

`ClassLoader.getResource("app/config.properties")` searches the loader's resource roots; it **does not automatically search** `./app/config.properties` under the working directory. If a file is external configuration outside the JAR and modified by operators, provide an explicit **external config path**, using `Files.newInputStream`/`Path` with appropriate OS permissions, without mixing it with packaged resources.

### 20.2. An Absolute Resource Path Does Not Mean a Filesystem Absolute Path

In `MyClass.class.getResource("/config/app.properties")`, the `/` is the **root of the resource namespace**, not the root directory of a disk drive. On Windows/Linux, the API still uses `/` as the separator.

### 20.3. When a Resource Does Not Exist or Is Module-Encapsulated

`getResourceAsStream` returns null both when not found **and** potentially when access is denied. Instead of guessing “the file is missing,” check:

- Are the resource path/name casing exact?
- Did the build copy resources into the JAR/module output?
- Is the anchor class in the package you think it is?
- Which loader performs the resource lookup?
- Is there a duplicate-named resource in the parent?
- Is there a named module and `opens`/resource encapsulation?
- Was the URLClassLoader closed before opening the resource?
- Are there security restrictions/custom loader implementations?
- Which JAR/version did the data come from?

### 20.4. Moving from IDE to Packaged JAR

A resource can work in an IDE because the IDE puts `src/main/resources` on the classpath. When building a JAR, it only works if the build actually packages the resource at the right path. **Do not rely on source-tree paths** in production; use `getResourceAsStream` and inspect the artifact output.

## 21. Distinguishing Class Resources from Artifact Provenance

`URLClassLoader.getResource` can return a `file:` or `jar:` URL, but this URL **is not a trust signature of the code**.

If a plugin comes from an untrusted repository, the application must:

- Verify artifact digest/signature according to policy before loading.
- Enforce exact version constraints of the host-plugin contract.
- Inspect dependencies and transitive dependencies.
- Avoid loading a JAR file that is still being written or automatically changing.
- Use staging/atomic publishing to avoid loading corrupt binaries.
- Do not trust resource content merely because it is in the same package as a class.
- Pin code sources and audit artifact provenance when required.
- Run unknown plugins in an isolated process if the threat model requires it.

**Same package name does not guarantee same runtime package:** the JVM considers package identity by package name **and defining loader**. Modules add package placement constraints; package-private access does not cross two loaders merely because the package text string is identical.

## 22. Issues Related to Class Loaders and Native/JVM State

- **Static fields:** a class defined by two loaders has **separate static state** per runtime Class. Do not treat a static singleton as a JVM-wide singleton.
- **Class literals:** `Widget.class` in plugin bytecode is resolved according to that code's loader constraints. It is not automatically the host's Widget.
- **Arrays:** array class identity also involves the component type; arrays of two component classes with different defining loaders are not automatically assignable.
- **Reflection/MethodHandles:** require the exact `Class<?>` object; Java access lookup permissions also depend on module visibility.
- **ServiceLoader:** the service interface must be the shared parent-defined type; the provider loader may differ.
- **Serialization:** deserializing a binary class name requires a clear resolver loader and compatibility policy; do not accept arbitrary serialized objects from untrusted sources.
- **Thread context:** worker threads can retain an old plugin's TCCL and cause a retention leak.
- **Native libraries:** loading native libraries has its own lifecycle/linking constraints; do not copy a JNI binary into multiple loaders and expect it to be independent.
- **GC/unloading:** no guarantee of immediate class unloading upon closing a loader; observable only when no strong refs remain and the JVM decides to run GC.
- **Hot reload:** updating a JAR on disk does not replace **already-defined** Class objects; a new loader and ownership transition are usually required.

## 23. Analyzing Three Real-World Errors

### 23.1. ClassCastException with Identical Class Names

**Symptom:** two identical class names in the exception message.

**Investigation:**

```java
System.out.println(first.getClass().getName());
System.out.println(first.getClass().getClassLoader());
System.out.println(second.getClass().getName());
System.out.println(second.getClass().getClassLoader());
```

This is a snippet in a context having `first`/`second`. Conclusions must be based on **Class identity and defining loader**, not guessed from class name alone. Check whether the shared interface/DTO was duplicately packaged into the plugin JAR.

### 23.2. getResourceAsStream Returns null Even Though the JAR Contains the File

**Symptom:** inspecting the JAR shows `config/app.properties`, yet the app still receives null.

**Investigation:** confirm whether the caller uses `Class` or `ClassLoader`; whether there is a leading slash; whether the JAR is in the loader URLs; whether a parent resource shadows it; module resource encapsulation; whether TCCL is the plugin loader; whether the plugin was already closed.

**Fix:** choose the right anchor/loader, proper root path, intentional module opens, and proper build packaging; do not indiscriminately open all JDK modules.

### 23.3. Hot-Reloading a Plugin Yet Behavior Still Comes from the Old Version

**Symptom:** reloaded the new JAR, same class name as before, yet methods still exhibit old behavior or cached old resources.

**Investigation:** does code still retain `Class<?>`, `MethodHandle`, or instances from the old loader? Does TCCL still point to the old loader? Is the URL connection cache holding the JAR file? Does a provider cache/registry still reference the old plugin? Is resource search picking up a parent copy?

**Fix:** use a clear lifecycle, stop plugin tasks, detach registries/TCCL, close `URLClassLoader`, release references, and then create a new loader; do not expect the JVM to automatically redefine an ordinary class from a modified file.

## 24. Common Mistakes and Fixes

| Anti-pattern | Why It Is Wrong | Correct Approach |
| --- | --- | --- |
| Comparing class identity solely via `getName()` | Ignores defining loader | Compare `Class<?>`, `isAssignableFrom`, and SPI |
| Seeing identical bytecode and assuming cast works | Different defining loaders create different types | Share loader for contract types |
| Assuming `child.loadClass` means child defines it | Delegation may let parent define it | Check `Class.getClassLoader` |
| Using child-first for shared API too | Two copies of SPI/DTO cannot cast | Parent-first/consistent shared API |
| Custom child-first `loadClass` but forgetting `getResource` | Can end up with CHILD class, PARENT resource | Design both lookup policies |
| Calling `ClassLoader.getResource("/x")` | Leading slash is not handled like the Class API | Root path name without leading `/` |
| Calling `MyClass.class.getResource("x")` expecting root | Class API automatically prefixes package | Use `"/x"` if root is desired |
| Assuming resource URL is always `file:` | JAR/JRT/custom schemes exist | Use streams/`URL.openConnection` properly |
| Not closing InputStream | JAR/file handles can be held | try-with-resources |
| Not closing URLClassLoader | Leaks resource handles | Close according to lifecycle |
| Closing loader and expecting immediate class unload | Class objects/instances still have refs | Stop tasks, release refs, observe GC |
| Not restoring TCCL | Thread pool context leakage | finally restore old TCCL |
| Caching `ServiceLoader` JVM-wide | TCCL/module layer changes | Cache per plugin context/lifecycle |
| Putting shared interface into every plugin | Type identity split | Host-defined SPI |
| Calling `Class.forName` with arbitrary input | Can trigger initialization | Allowlist + trust boundary |
| Catching `ClassNotFoundException` for all linkage issues | `NoClassDefFoundError` is an Error | Classify errors by actual cause |
| Assuming `getResourceAsStream` null means missing file | Module encapsulation/loader mismatch | Check module/loader/path |
| Relying only on `exports` to read non-class resources | Qualified opens/resource rules differ | `Module.getResourceAsStream` and opens policy |
| Opening `--add-opens` on every package | Expands access, hides bad design | Qualified opens/public APIs |
| Using custom class loader as a sandbox | Namespace is not a security boundary | Process/OS isolation for untrusted bytecode |
| Using bytecode/JAR from unverified URL | Supply chain/code execution risk | Verify artifacts, allowlist origins |
| Not limiting resource size | Memory abuse via `readAllBytes` | Streaming + quotas |
| Using `ClassLoader` as an arbitrary file browser | Can expose packaged resources | Resource allowlist |
| Using default charset | Result varies by OS | `UTF_8` |
| Using static singleton as global across loaders | Class copies have separate static state | Host-owned shared singleton |
| Calling `System.gc()` to force unload | GC makes no such guarantee | Detach refs, monitor metrics |
| Comparing class names in logs without logging loader | Hard to debug same-name types | Log loader identity safely |
| Inferring resource by class binary name is in same JAR | Delegation may differ | Check URL origin, package resource policy |

## 25. Code Review Checklist for Class and Resource Loading

1. Which class defines shared interfaces/DTOs between the host and plugins?
2. Are duplicate shared API JARs avoided inside plugin loaders?
3. Is it understood that **binary name + defining loader** determines runtime identity?
4. Are **initiating** and **defining** loaders distinguished?
5. Is `Class.getClassLoader()` verified rather than guessed from the object on which `loadClass` was called?
6. Is the parent-first/child-first delegation policy clearly documented?
7. If child-first, are resources separately checked for consistency?
8. When can class loading trigger static initializers?
9. Is `Class.forName(name,true,loader)` avoided on untrusted names?
10. On reload, is a genuinely new loader used and are all refs to the old loader released?
11. Is `URLClassLoader` closed according to lifecycle?
12. Are resource streams closed?
13. Are JAR URLs cached in a way that keeps file handles alive on Windows?
14. Does the resource path use `/` appropriately for the Class-vs-ClassLoader API?
15. Are resources packaged into the deployment artifact in the right directory?
16. Are classpath resources distinguished from filesystem external configs?
17. Is `null` handled when a resource does not exist or is inaccessible?
18. Are resource bytes decoded with an explicit charset and checked for size/format?
19. Are there duplicate-named resources in parent/child/JARs?
20. Is assuming a search order among named modules avoided?
21. If using JPMS, are `exports`/`opens`/caller module correct?
22. If using `Module.getResourceAsStream`, is resource encapsulation understood?
23. If using `ServiceLoader`, does the service type have the same Class identity in the parent?
24. Do service descriptors have the exact binary name of the interface/provider?
25. Is TCCL set in a narrow scope and restored in finally?
26. Is caching `ServiceLoader`/Class objects beyond plugin lifetime avoided?
27. Are `ClassNotFoundException`/`NoClassDefFoundError`/`ClassCastException` distinguished?
28. Are the dependency graph and loader constraints checked when linkage fails?
29. Is running untrusted bytecode avoided even if a custom loader “isolates” it?
30. Are plugin JAR integrity/signatures, version policy, and provenance verified?
31. Is testing performed on Windows when JAR deletion/reload is needed?
32. Are packaged JARs and named modules tested rather than only the IDE classpath?
33. Are there metrics for loader/class counts, heap/metaspace, file handles, and TCCL?
34. Is opening JDK internals with arbitrary flags avoided?
35. Are current Java 17+ public APIs applied per the Special Note?

## 26. Practice Exercises

**Exercise 1 — Loader hierarchy.** Run `LoaderHierarchyDemo`, and also print the loader of a class from a platform module. Explain why bootstrap usually displays as null.

**Exercise 2 — Initiating vs defining.** Run `InitiatingVsDefiningDemo`, add one more child `URLClassLoader`, and verify the class is still defined by the parent.

**Exercise 3 — Same name, different class.** Run `ClassIdentityDemo`; state the full pair (binary name, defining loader) for each Widget.

**Exercise 4 — isAssignableFrom.** Add `one.isAssignableFrom(two)` to the identity demo; why can they not be cast even though the class names are identical?

**Exercise 5 — Parent-first.** Run `ParentFirstResourceDemo` and explain why `getResource` returns PARENT.

**Exercise 6 — Multiple resources.** Use `getResources("config/mode.txt")`, read both contents, and explain when merging should be allowed.

**Exercise 7 — Class vs ClassLoader resource name.** Run `ResourceNamesDemo` and change names with/without leading `/`; record the results.

**Exercise 8 — Resource bytes/charset.** Run `ResourceStreamDemo` with Vietnamese UTF-8 content, reading it back via `StandardCharsets.UTF_8`.

**Exercise 9 — Missing resource.** Replace the path with a non-existent file and handle `null` into a message with a safe path.

**Exercise 10 — Child-first mismatch.** Run `ChildFirstMismatchDemo`, confirming the CHILD class and PARENT resource. State what policy changes must be tested.

**Exercise 11 — TCCL.** Run `ContextClassLoaderDemo`; try removing `finally` in a sandbox to understand context leakage (then restore it immediately).

**Exercise 12 — ServiceLoader.** Run `ServiceContextDemo`, add another provider, and verify order/identity without relying on the provider object string.

**Exercise 13 — Initialization.** Run `ClassInitializationDemo`, try adding a method call on Probe, and determine when the static block runs.

**Exercise 14 — Missing dependency.** Run `MissingDependencyDemo`, distinguishing `ClassNotFoundException` and `NoClassDefFoundError`.

**Exercise 15 — Module resource.** Run `ModuleResourceDemo` on the classpath and in a named-module test, explaining `exports`/`opens` and the `.class` exception.

**Exercise 16 — JAR URL.** Run `JarResourceDemo`; why is the URL `jar:` rather than a `File` corresponding to `config/app.txt`?

**Exercise 17 — Loader close.** Run `CloseLoaderDemo`; explain why the class is still callable after close, and list refs keeping the loader alive.

**Exercise 18 — Resource allowlist.** Run `ResourceNameGuardDemo`, add invalid cases, and expand the policy in a controlled way.

**Exercise 19 — Plugin SPI boundary.** Design a host/plugin contract where the interface is defined by the parent and the implementation is defined by the child; write an `instanceof` integration test.

**Exercise 20 — Hot reload.** Draft a runbook: stop threads, restore TCCL, detach registries, close streams/JAR loader, create new loader, validate new resources/provider, monitor old-loader retention.

**Exercise 21 — Security architecture.** Propose process-isolated execution for untrusted plugins without using class loaders as a sandbox.

**Exercise 22 — Diagnosing duplicate classes.** Given two classloaders creating the same binary class name from the same bytecode, explain why reflection cannot force a cast.

**Exercise 23 — Java resource packaging.** Create a JAR containing `assets/banner.txt` and `META-INF/services/...`. Read via the ClassLoader API after packaging.

**Exercise 24 — Conflict handling.** Create two `config/defaults.properties` resources in parent/child; build a policy to avoid reading the wrong config regardless of version.

## 27. Summary

- **Runtime class identity is not just the class name.** It is determined by **binary name + defining class loader**; two classes with the same name defined by two loaders are two distinct types.
- **The initiating loader is not necessarily the defining loader.** Default delegation is usually parent-first, though custom loaders can change it.
- **Resource lookup is separate from class lookup.** Custom child-first classes do not automatically make `getResource` child-first; the class can come from CHILD while the resource comes from PARENT.
- **`Class.getResource` and `ClassLoader.getResource` use different naming rules.** Class-relative resources are not the same as loader-root resources; avoid leading slashes in the loader API.
- **Resources can reside in JARs/JRT/modules, not OS files.** Read via streams, use UTF-8, and close streams/`URLClassLoader`.
- **TCCL helps libraries find plugin resources/service providers**, but must be restored in `finally` to avoid leakage when threads are reused.
- **`ServiceLoader` requires shared service type identity.** Parent-defined SPI lets plugin implementations be accepted by the host.
- **JPMS resource encapsulation also distinguishes `exports` from `opens`**; a resource existing does not mean every caller can see it.
- **`Class.forName(...,false,loader)` does not initialize immediately**, yet loading can still lead to code execution later; trust/authorization is a separate concern.
- **`URLClassLoader.close` does not immediately unload Class objects**; hot reload requires releasing references and managing lifecycle.
- **ClassLoader is not a security sandbox.** For untrusted code, use process/OS isolation and artifact verification.
- The APIs in this lesson **remain suitable for Java 17+**, without needing legacy techniques or undocumented internals.

## Official Documentation

- [ClassLoader — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/ClassLoader.html): class delegation, defining/initiating behavior, `getResource`, `getResources`, named-module resource restrictions.
- [Class — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Class.html): `getClassLoader`, `forName`, `getResource`/`getResourceAsStream`, class-relative and absolute names.
- [URLClassLoader — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URLClassLoader.html): URL/JAR class paths, `close()`, resource streams.
- [Module — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Module.html): `getResourceAsStream`, `isOpen`, `isExported`.
- [ServiceLoader — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/ServiceLoader.html): provider discovery, TCCL convenience overload, named modules/`uses`/`provides`.
- [Thread — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.html): `getContextClassLoader`/`setContextClassLoader`.
- [JavaCompiler — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.compiler/javax/tools/JavaCompiler.html): JDK compiler in the test harness.
- [JarURLConnection — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/JarURLConnection.html): JAR URL caching and how streams are opened.
- [Java Virtual Machine Specification `5.3 — Creation of Classes and Interfaces](https://docs.oracle.com/javase/specs/jvms/se21/html/jvms-5.html#jvms-5.3): binary name, defining loader, initiating loader, runtime identity.
- [Java Virtual Machine Specification `5.4 — Linking](https://docs.oracle.com/javase/specs/jvms/se21/html/jvms-5.html#jvms-5.4): verification, preparation, resolution, and loader constraints.
- [Java Language Specification `12 — Execution](https://docs.oracle.com/javase/specs/jls/se21/html/jls-12.html): loading/linking/initialization.
