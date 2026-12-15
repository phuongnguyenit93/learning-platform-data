# Scoping `--add-exports` or `--add-opens` During Integration

JPMS encapsulates packages inside named modules. A type with the **public** modifier can still be inaccessible from another module if the package containing that type has not been exported. Similarly, a framework may see a public type yet still not be allowed to use reflection to access private fields or methods if the package has not been opened.

When integrating a library or framework whose module descriptor cannot yet be modified, Java provides two command-line options to grant access with a clear scope:

- **--add-exports** adds regular access to a package for a target module.
- **--add-opens** opens a package for deep reflection from a target module at runtime.

These two options address two different kinds of access. Choosing the right option, the right package, and the right target module keeps the application compatible with the integrated library while holding JPMS boundaries to the smallest possible scope.

## 1. Syntax and Applicability

Both options specify the source module, the package to grant access to, and the receiving module:

~~~text
--add-exports <source-module>/<package>=<target-module>
--add-opens   <source-module>/<package>=<target-module>
~~~

Examples:

~~~bash
--add-exports com.example.lib/com.example.internal=com.example.app
--add-opens com.example.lib/com.example.model=com.example.orm
~~~

Where:

- **source-module** is the name of the module owning the package.
- **package** is the full package name, not a class name.
- **target-module** is the module granted access.

Multiple target modules can be specified by separating names with commas. If the code needing access belongs to the classpath and the unnamed module, **ALL-UNNAMED** can be used as the target module:

~~~bash
--add-opens com.example.lib/com.example.model=ALL-UNNAMED
~~~

**ALL-UNNAMED** applies to unnamed modules, typically code loaded from the classpath. It is a special value on the target-module side; do not use it in place of a source module name.

Module and package names must match the module descriptor exactly. The option grants permission for one specific package; it does not automatically open subpackages. If a framework needs multiple packages, declare each required package individually.

## 2. `--add-exports`: Granting Regular Access

**--add-exports** adds a qualified export from the source module to the target module. It allows code in the target module to access public types and members in the specified package according to regular Java access rules.

Suppose module **com.example.lib** has the structure:

~~~java
module com.example.lib {
    exports com.example.publicapi;
}
~~~

The **com.example.internal** package exists but is not exported:

~~~java
package com.example.internal;

public final class InternalApi {
    private InternalApi() { }

    public static String message() {
        return "internal-access=ok";
    }
}
~~~

The application module declares:

~~~java
module com.example.app {
    requires com.example.lib;
}
~~~

If the application source code imports **com.example.internal.InternalApi**, the compiler reports that the package is not exported. Permission can be granted at the compilation step with:

~~~bash
javac -d out --module-source-path src ^
  --add-exports com.example.lib/com.example.internal=com.example.app ^
  -m com.example.lib,com.example.app
~~~

Because module access is also checked at runtime, the **java** command must receive the corresponding option:

~~~bash
java --module-path out ^
  --add-exports com.example.lib/com.example.internal=com.example.app ^
  -m com.example.app/com.example.app.Main
~~~

In the examples above, the **^** character is the line-continuation character for Windows Command Prompt. If running in Bash or a shell that does not use that syntax, write the entire command on one line or use your shell's line-continuation character.

### 2.1. When Is `--add-exports` Needed?

Use this option when source code or bytecode in the target module needs to access public types belonging to a package that the source module has not exported to it. For example:

- A legacy library places an API needed for integration in an unexported internal package.
- An application must call a public type in a package that the provider has not exposed to the application module.
- A testing tool needs to access public APIs in a package kept hidden in production runs.

**--add-exports does not grant `private` or package-private access.** Java language access modifiers remain in force. Nor does this option automatically grant deep reflection permissions.

### 2.2. Using `--add-exports` with `javac` and `java`

If source code references an unexported package, permission must be passed to **javac** to compile. When running the application, the corresponding permission must be passed to **java**.

Adding the option only at compile time does not mean the module is exported at runtime. If the runtime option is missing, the application may encounter **IllegalAccessError** when executing instructions that access classes or members in that package.

## 3. `--add-opens`: Granting Deep Reflection Permission

**--add-opens** opens a source module's package for deep reflection from a target module at runtime. It allows reflection APIs to access non-public members when other access conditions are satisfied.

For example, package **com.example.publicapi** is exported and has a public class containing a private field:

~~~java
package com.example.publicapi;

public final class RecordView {
    private final String secret = "classified";
}
~~~

The application can compile because the package is exported. However, if the application or a framework calls:

~~~java
Field field = RecordView.class.getDeclaredField("secret");
field.setAccessible(true);
~~~

deep access can be denied if the package has not been opened to the application module. A common error is **InaccessibleObjectException**.

You can open the package specifically to the application module with:

~~~bash
java --module-path out ^
  --add-opens com.example.lib/com.example.publicapi=com.example.app ^
  -m com.example.app/com.example.app.Main
~~~

The **--add-opens** option is applied at runtime. It does not make a package importable at compile time. If source code needs to reference a public type directly in an unexported package, export permission must still be handled separately.

### 3.1. When Is `--add-opens` Needed?

Commonly encountered when integrating:

- ORMs or object-mapping libraries that need to read/write private fields.
- Dependency injection frameworks that need to instantiate objects or assign values via reflection.
- Serialization frameworks that need to access an object's internal state.
- Testing tools that need to inspect non-public members in a specific package.

Open only the packages that the framework genuinely needs. If a framework only needs to call public methods, check whether **exports** is already sufficient before granting additional deep reflection permissions.

## 4. Distinguishing the Two Options

| Criterion | --add-exports | --add-opens |
|---|---|---|
| Purpose | Regular access to a package | Deep reflection into a package |
| Primary case | Importing/calling public types and members | Reflection on non-public members |
| Used at `javac` compile step | Yes | No |
| Used at `java` runtime | Yes | Yes |
| Grants private access via reflection | No | Yes, subject to reflection rules |
| Modifies `module-info.class` | No | No |
| Scope | One package and target module | One package and target module |

Identify the type of error before choosing:

- **package is not visible** or error accessing a public type in an unexported package: consider **--add-exports**.
- **InaccessibleObjectException** when a framework calls **setAccessible** or accesses non-public members: consider **--add-opens**.
- **IllegalAccessError** at runtime after compiling with **--add-exports**: check whether the export option was passed to the right JVM process.

A package can need both exporting and opening. For example, an application calls a package's public API and an ORM needs deep reflection into the same package. In that case, both permissions can be granted separately to the appropriate target modules.

## 5. Complete Example: Integrating a Library with an Internal Package

The following example illustrates both cases simultaneously: the application calls a public type in an unexported package and uses reflection to read a private field in an exported package.

Structure:

~~~text
src/
├── com.example.lib/
│   ├── module-info.java
│   ├── com/example/publicapi/RecordView.java
│   └── com/example/internal/InternalApi.java
└── com.example.app/
    ├── module-info.java
    └── com/example/app/Main.java
~~~

### 5.1. Library Module

File **src/com.example.lib/module-info.java**:

~~~java
module com.example.lib {
    exports com.example.publicapi;
}
~~~

File **src/com.example.lib/com/example/publicapi/RecordView.java**:

~~~java
package com.example.publicapi;

public final class RecordView {
    private final String secret = "classified";
}
~~~

File **src/com.example.lib/com/example/internal/InternalApi.java**:

~~~java
package com.example.internal;

public final class InternalApi {
    private InternalApi() { }

    public static String message() {
        return "exported-access=ok";
    }
}
~~~

The module only exports **com.example.publicapi**. The **com.example.internal** package stays inside the module and is not exported.

### 5.2. Application Module

File **src/com.example.app/module-info.java**:

~~~java
module com.example.app {
    requires com.example.lib;
}
~~~

File **src/com.example.app/com/example/app/Main.java**:

~~~java
package com.example.app;

import java.lang.reflect.Field;
import com.example.internal.InternalApi;
import com.example.publicapi.RecordView;

public final class Main {
    public static void main(String[] args) throws Exception {
        System.out.println(InternalApi.message());

        Field secret = RecordView.class.getDeclaredField("secret");
        secret.setAccessible(true);
        System.out.println("reflective-secret=" + secret.get(new RecordView()));
    }
}
~~~

The application calls **InternalApi.message()** directly, so the `internal` package must be exported to **com.example.app**. The application also uses reflection to read the private **secret** field, so the `publicapi` package must be opened for deep reflection.

### 5.3. Compiling and Running

Compile with scoped export permission:

~~~bash
javac -d out --module-source-path src ^
  --add-exports com.example.lib/com.example.internal=com.example.app ^
  -m com.example.lib,com.example.app
~~~

Run with both export and open permissions:

~~~bash
java --module-path out ^
  --add-exports com.example.lib/com.example.internal=com.example.app ^
  --add-opens com.example.lib/com.example.publicapi=com.example.app ^
  -m com.example.app/com.example.app.Main
~~~

Stdout output:

~~~text
exported-access=ok
reflective-secret=classified
~~~

The two options address two separate permissions:

- **--add-exports** allows the application to call the public API belonging to **com.example.internal**.
- **--add-opens** allows the application's reflection to access the private field in **com.example.publicapi**.

If you omit **--add-exports** from the compile command, the compiler reports that package **com.example.internal** is not exported. If compilation succeeds but the export option is omitted at runtime, the application may encounter **IllegalAccessError**. If the export is kept but **--add-opens** is omitted, the deep reflection part may encounter **InaccessibleObjectException**.

## 6. Limitations and How to Choose a Safe Scope

### 6.1. Granted Permissions Do Not Modify the Module Descriptor

Command-line options only alter the module graph of the launched process. They do not edit **module-info.java**, do not write changes to **module-info.class**, and do not turn a package into a permanent public API of the library.

Whenever the application is launched again, the required options must be passed again. If the application has multiple JVM processes, each process needs the appropriate configuration.

### 6.2. The Target Module Must Be Able to Read the Source Module

Exporting and readability are two separate conditions. Typically, the target module has already declared **requires** for the source module. If the target module does not yet read the source module, revisit the readability relationship; **--add-exports** and **--add-opens** do not replace a missing module read dependency.

### 6.3. Do Not Widen Scope Beyond What Is Needed

Prefer a specific target module:

~~~bash
--add-opens com.example.lib/com.example.model=com.example.orm
~~~

Use **ALL-UNNAMED** only when the component needing access resides in the unnamed module, typically a library running from the classpath:

~~~bash
--add-opens com.example.lib/com.example.model=ALL-UNNAMED
~~~

If **ALL-UNNAMED** is used, every unnamed module can receive access to that package. This scope is broader than a specific target module, so choose it only when a classpath architecture truly requires it.

Avoid opening an entire module or granting access to all parties if only one package and one framework need access. Every additional opened package reduces the encapsulation JPMS provides.

### 6.4. Do Not Confuse with `--add-reads`

**--add-reads** adds a readability relationship between modules. **--add-exports** and **--add-opens** adjust package access permissions. If an error message states that a module does not read another module, check readability; if the error states that a package is not exported or not open for reflection, check the appropriate export/open option.

### 6.5. Do Not Rely on Legacy Relaxation Mechanisms

Do not rely on the **--illegal-access** option to open internal packages. Modern JDKs enforce strong encapsulation; integration solutions must use targeted export/open permissions or update libraries to use supported APIs.

## 7. Deployment Configuration

Options must be passed to the exact JVM running the application or framework. Place them in the JVM arguments of the corresponding launch script, service/container configuration, or test runner configuration.

Example of a process running a modular application:

~~~bash
java --module-path lib ^
  --add-exports com.example.lib/com.example.internal=com.example.app ^
  --add-opens com.example.lib/com.example.model=com.example.orm ^
  -m com.example.app/com.example.app.Main
~~~

When using a build tool, distinguish the JVM running the build tool from the JVM forked to run the application or tests. Options placed on the build process are not necessarily forwarded automatically to forked processes. Check the actual command line of the process that needs package access.

After integrating, document the reason, source package, target module, and the dependent component requiring the permission. When upgrading a framework or library, try removing each option one by one to see whether that permission is still required.

## 8. Checklist Before Adding `--add-exports` or `--add-opens`

- Identify the exact module owning the package and the package name needing access.
- Identify the target module; use a specific module name whenever possible.
- Determine whether the error is public type access or deep reflection.
- Use **--add-exports** when regular access to an unexported package is needed.
- Use **--add-opens** when a framework needs reflection on non-public members.
- Add **--add-exports** at compile time if source code needs to import that package, and at runtime if the application executes that access.
- Add **--add-opens** only at runtime.
- Check readability separately if the target module does not yet read the source module.
- Prefer specific packages and target modules; use **ALL-UNNAMED** only for code in the unnamed module.
- Avoid opening unrelated packages or entire modules when unnecessary.
- Re-check after every library or framework upgrade.

**Guiding rule:** use **--add-exports** for regular API access and **--add-opens** for deep reflection. Grant permissions at the smallest scope, pass them to the right JVM, and treat them as intentional integration configuration. If you control the library, consider updating the module descriptor or redesigning the API so you do not have to rely long-term on command-line opening options.
