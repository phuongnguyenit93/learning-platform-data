# Organizing Module Imports and Resolving Type Name Conflicts in a Multi-Package Example

A Java application may use multiple libraries, each packaging several packages inside a module. When types from multiple modules are needed, traditional import lists can become long. Java 25 provides **Module Import Declarations** via **JEP 511**, allowing you to import the public top-level types exported by a module with a single declaration:

~~~java
import module java.base;
~~~

A shorter syntax also increases the chance of name collisions. Two modules can export different packages that both declare a type named **Point**, **List**, **Date**, or **Configuration**. When a compilation unit imports both modules, the simple name can become ambiguous.

This lab builds an application composed of two library modules: geometry and navigation. Both export a **Point** type in separate packages. You will intentionally create a compile error, read the compiler message, and then fix it using a single-type import or a fully qualified name. The lab also uses the conflict between **java.awt.List** and **java.util.List** to practice resolving conflicts across built-in JDK modules.

**Version scope:** Module Import Declarations is a finalized feature in Java 25 under JEP 511. This lab uses official Java 25 syntax, without enabling preview and without using old preview examples from earlier JDKs.

## 1. Lab Objectives

After completing this lab, you can:

1. Explain the differences among package, module, readability, and exported package.
2. Write the syntax **import module ModuleName;**.
3. Explain which public top-level types a module import brings into the naming scope of a compilation unit.
4. Distinguish module import from **requires** in **module-info.java**.
5. Create a multi-module project where each module contains multiple packages.
6. Identify an ambiguous reference error when multiple modules export types with the same simple name.
7. Use a single-type import to pick a default type and shadow module imports.
8. Use a fully qualified name when both same-named types are needed simultaneously.
9. Know when to keep explicit imports instead of folding every package into a module import.
10. Compile and run the project with JDK 25 without enabling **--enable-preview**.

## 2. Context: An Application Using Two Libraries

Suppose an application needs to process two kinds of coordinates:

- Geometric coordinates on a plane, represented by **x** and **y** axes.
- Geographic coordinates, represented by latitude and longitude.

Two libraries are developed independently. Both choose the type name **Point**, but place it in different packages:

| Module | Exported package | Conflicting type | Meaning |
|---|---|---|---|
| **com.acme.geometry** | **com.acme.geometry** | **Point** | Cartesian coordinates x, y |
| **com.acme.navigation** | **com.acme.navigation** | **Point** | Geographic coordinates latitude, longitude |
| **com.acme.app** | **com.acme.app** | **Main** | Application using both libraries |

The full names of the two types do not collide:

- **com.acme.geometry.Point**
- **com.acme.navigation.Point**

They only share the **simple name** **Point**. This is a classic scenario for understanding why module imports are convenient yet require careful namespace management.

~~~mermaid
flowchart TD
    APP["com.acme.app"] -->|requires| GEO["com.acme.geometry"]
    APP -->|requires| NAV["com.acme.navigation"]
    GEO --> GP["com.acme.geometry.Point"]
    GEO --> GS["com.acme.geometry.Geometry"]
    NAV --> NP["com.acme.navigation.Point"]
    NAV --> NR["com.acme.navigation.Route"]
    APP --> MAIN["com.acme.app.Main"]
~~~

## 3. Project Directory Structure

Create a project directory with the following structure:

~~~text
module-import-lab/
└── src/
    ├── com.acme.geometry/
    │   ├── module-info.java
    │   └── com/
    │       └── acme/
    │           └── geometry/
    │               ├── Point.java
    │               └── Geometry.java
    ├── com.acme.navigation/
    │   ├── module-info.java
    │   └── com/
    │       └── acme/
    │           └── navigation/
    │               ├── Point.java
    │               └── Route.java
    └── com.acme.app/
        ├── module-info.java
        └── com/
            └── acme/
                └── app/
                    └── Main.java
~~~

Each first-level directory under **src** is a module source root. Inside each module, the directory structure continues to reflect packages.

## 4. Creating the Geometry Module

### 4.1. Module Descriptor

File **src/com.acme.geometry/module-info.java**:

~~~java
module com.acme.geometry {
    exports com.acme.geometry;
}
~~~

Module **com.acme.geometry** exports package **com.acme.geometry**. Public types in this package can be accessed by another module if that module reads **com.acme.geometry**.

### 4.2. Geometric Point Type

File **src/com.acme.geometry/com/acme/geometry/Point.java**:

~~~java
package com.acme.geometry;

public record Point(double x, double y) {
}
~~~

Record **Point** stores two-dimensional coordinates. The constructor and accessors are automatically generated by the compiler.

### 4.3. Geometry Class

File **src/com.acme.geometry/com/acme/geometry/Geometry.java**:

~~~java
package com.acme.geometry;

public final class Geometry {

    private Geometry() {
    }

    public static double distance(Point first, Point second) {
        double dx = second.x() - first.x();
        double dy = second.y() - first.y();
        return Math.hypot(dx, dy);
    }
}
~~~

Class **Geometry** uses **Point** in the same package, so no import is required. The **distance** method computes the Euclidean distance between two points.

## 5. Creating the Navigation Module

### 5.1. Module Descriptor

File **src/com.acme.navigation/module-info.java**:

~~~java
module com.acme.navigation {
    exports com.acme.navigation;
}
~~~

This module exports package **com.acme.navigation**.

### 5.2. Geographic Point Type

File **src/com.acme.navigation/com/acme/navigation/Point.java**:

~~~java
package com.acme.navigation;

public record Point(double latitude, double longitude) {
}
~~~

The simple name is still **Point**, but the data components differ from **com.acme.geometry.Point**.

### 5.3. Route Class

File **src/com.acme.navigation/com/acme/navigation/Route.java**:

~~~java
package com.acme.navigation;

public final class Route {

    private static final double KM_PER_LATITUDE_DEGREE = 110.57;
    private static final double KM_PER_LONGITUDE_DEGREE = 111.32;

    private Route() {
    }

    public static double approximateDistanceKm(Point from, Point to) {
        double meanLatitude = Math.toRadians(
                (from.latitude() + to.latitude()) / 2.0);

        double dx = (to.longitude() - from.longitude())
                * KM_PER_LONGITUDE_DEGREE
                * Math.cos(meanLatitude);

        double dy = (to.latitude() - from.latitude())
                * KM_PER_LATITUDE_DEGREE;

        return Math.hypot(dx, dy);
    }
}
~~~

This is an approximate formula for lab purposes. In real mapping systems, choose a geographic calculation suited to your product's range, precision, and Earth model.

## 6. Creating the Application Module

File **src/com.acme.app/module-info.java**:

~~~java
module com.acme.app {
    requires com.acme.geometry;
    requires com.acme.navigation;
}
~~~

The two **requires** lines establish readability: the application module is allowed to read the library modules.

**Key point:** **requires** and **import module** solve two different problems.

- **requires** goes in **module-info.java**, declaring dependencies between modules.
- **import module** goes in a compilation unit, bringing accessible public top-level types into that file's naming scope.

Declaring **import module com.acme.geometry;** does not automatically add **requires com.acme.geometry;** to the module descriptor. If the application module does not read the imported module, the compiler reports an error.

## 7. Trying Module Import and Intentionally Triggering a Conflict

Create **src/com.acme.app/com/acme/app/Main.java** with the initial content:

~~~java
package com.acme.app;

import module com.acme.geometry;
import module com.acme.navigation;

public class Main {

    public static void main(String[] args) {
        Point start = new Point(0, 0);
        Point end = new Point(3, 4);

        System.out.println(
                "Distance = " + Geometry.distance(start, end));
    }
}
~~~

Both modules export a type named **Point**. When the compiler resolves **Point**, it finds two candidates:

- **com.acme.geometry.Point**
- **com.acme.navigation.Point**

Thus, the reference **Point** cannot determine which type to use. This is a compile-time error, not a runtime error.

The error message may look like:

~~~text
reference to Point is ambiguous
both record com.acme.geometry.Point in com.acme.geometry
and record com.acme.navigation.Point in com.acme.navigation match
~~~

The exact wording may vary by JDK build, but the cause is that two module imports brought two types with the same simple name into the on-demand import scope.

### 7.1. Why Doesn't the Compiler Pick One Type Automatically?

Module imports do not assign priority order between modules. The order in which the two import lines are written does not make the first module beat the second.

The compiler needs a declaration clear enough to identify the type. You have three ways to resolve this:

1. Choose one type as the simple name using a single-type import.
2. Write the fully qualified name wherever the other type is needed.
3. Remove the broad module imports and use explicit type/package imports.

## 8. Approach 1: Single-Type Import to Choose a Default Type

In this application, geometric **Point** appears more frequently. Let's choose it as the default type.

Edit **Main.java**:

~~~java
package com.acme.app;

import module com.acme.geometry;
import module com.acme.navigation;

import com.acme.geometry.Point;

public class Main {

    public static void main(String[] args) {
        Point start = new Point(0, 0);
        Point end = new Point(3, 4);

        double distance = Geometry.distance(start, end);

        System.out.println("Geometry distance = " + distance);
    }
}
~~~

The single-type import:

~~~java
import com.acme.geometry.Point;
~~~

explicitly binds **com.acme.geometry.Point** to the simple name **Point**. This declaration **shadows** same-named types brought in by module imports. Therefore, **Point** in this file resolves to **com.acme.geometry.Point**.

Other types such as **Geometry** and **Route** can still be referenced by their simple names provided by the two module imports.

### 8.1. Using Both Point Types in the Same File

If geographic coordinates are also needed in the same compilation unit, write the fully qualified name for the other type:

~~~java
package com.acme.app;

import module com.acme.geometry;
import module com.acme.navigation;

import com.acme.geometry.Point;

public class Main {

    public static void main(String[] args) {
        Point start = new Point(0, 0);
        Point end = new Point(3, 4);

        double geometryDistance = Geometry.distance(start, end);

        com.acme.navigation.Point gpsStart =
                new com.acme.navigation.Point(10.0, 20.0);

        com.acme.navigation.Point gpsEnd =
                new com.acme.navigation.Point(10.01, 20.02);

        double routeDistance =
                Route.approximateDistanceKm(gpsStart, gpsEnd);

        System.out.println("Geometry distance = " + geometryDistance);
        System.out.printf("Route distance = %.2f km%n", routeDistance);
    }
}
~~~

Expected output:

~~~text
Geometry distance = 5.0
Route distance = 2.45 km
~~~

This organization works well when one type is the default for the file and the other appears in only a few places.

### 8.2. Do Not Explicitly Import Two Types with the Same Simple Name

Do not change it to:

~~~java
import com.acme.geometry.Point;
import com.acme.navigation.Point;
~~~

Two single-type imports binding the name **Point** from two different types in the same compilation unit cause a compile-time error due to duplicate simple names among single-type imports.

If you need both types, import only one type and use the full name for the other, or use fully qualified names for both.

## 9. Approach 2: Fully Qualified Names for Both Types

If both types appear with similar frequency, you can omit explicit **Point** imports:

~~~java
package com.acme.app;

import module com.acme.geometry;
import module com.acme.navigation;

public class Main {

    public static void main(String[] args) {
        com.acme.geometry.Point geometryStart =
                new com.acme.geometry.Point(0, 0);

        com.acme.geometry.Point geometryEnd =
                new com.acme.geometry.Point(3, 4);

        com.acme.navigation.Point gpsStart =
                new com.acme.navigation.Point(10.0, 20.0);

        com.acme.navigation.Point gpsEnd =
                new com.acme.navigation.Point(10.01, 20.02);

        double geometryDistance =
                Geometry.distance(geometryStart, geometryEnd);

        double routeDistance =
                Route.approximateDistanceKm(gpsStart, gpsEnd);

        System.out.println("Geometry distance = " + geometryDistance);
        System.out.printf("Route distance = %.2f km%n", routeDistance);
    }
}
~~~

Advantages:

- No ambiguous **Point** name remains.
- Readers see the owning package directly at the point of use.
- Both types can be used in the same method or class.

The downside is longer full names. You can use explicit imports for non-conflicting types like **Geometry** and **Route**, and write fully qualified names only for **Point**.

## 10. Approach 3: Using Explicit Imports Instead of Module Imports

Module import is an option, not a mandatory requirement. If a file uses only a few types, importing by type or package may be clearer:

~~~java
package com.acme.app;

import com.acme.geometry.Geometry;
import com.acme.geometry.Point;
import com.acme.navigation.Route;

public class Main {

    public static void main(String[] args) {
        Point start = new Point(0, 0);
        Point end = new Point(3, 4);

        com.acme.navigation.Point gpsStart =
                new com.acme.navigation.Point(10.0, 20.0);

        com.acme.navigation.Point gpsEnd =
                new com.acme.navigation.Point(10.01, 20.02);

        System.out.println(Geometry.distance(start, end));
        System.out.println(Route.approximateDistanceKm(gpsStart, gpsEnd));
    }
}
~~~

This approach removes the two broad module imports and imports only the needed types. Geometric **Point** is chosen as the simple name; geographic **Point** still uses its fully qualified name.

There is no rule that module imports are always better than explicit imports. Choose based on the number of types used, collision frequency, API scope, and file readability.

## 11. Comparison Exercise with Built-In JDK Modules: List

JDK 25 has a real-world example of a type name collision:

- **java.util.List** is exported by the **java.base** module.
- **java.awt.List** is exported by the **java.desktop** module.

Create an application module that can read **java.desktop**.

File **module-info.java**:

~~~java
module com.acme.ui {
    requires java.desktop;
}
~~~

In **Main.java**, try:

~~~java
package com.acme.ui;

import module java.base;
import module java.desktop;

public class Main {

    public static void main(String[] args) {
        List<String> values = List.of("Java", "25");
        Class<?> awtListType = java.awt.List.class;
        System.out.println(values);
        System.out.println("AWT type = " + awtListType.getName());
    }
}
~~~

The compiler cannot decide on its own whether **List** is **java.util.List** or **java.awt.List**.

### 11.1. Resolving with a Single-Type Import

If the application wants to use the collection **java.util.List** as the default type:

~~~java
package com.acme.ui;

import module java.base;
import module java.desktop;

import java.util.List;

public class Main {

    public static void main(String[] args) {
        List<String> values = List.of("Java", "25");

        java.awt.List awtList = new java.awt.List();
        values.forEach(awtList::add);

        System.out.println(values);
        System.out.println("AWT item count = " + awtList.getItemCount());
    }
}
~~~

The single-type import **java.util.List** shadows **java.awt.List** brought in by the module import. When referencing the AWT type, use the full name **java.awt.List**. Note that the earlier snippet used a class literal so no UI component needed to be instantiated, allowing it to run in headless environments.

Here **java.awt.List** is a class in the AWT API. This example only illustrates a name collision between two modules; when developing new UIs, choose a UI API suited to your product requirements.

## 12. What Does a Module Import Actually Import?

The declaration:

~~~java
import module M;
~~~

imports on demand all public top-level classes and interfaces in:

1. Packages that module **M** exports to the current module.
2. Packages exported by modules that the current module reads by virtue of reading module **M**.

This allows code to use a module's API without listing every subpackage or packages exported through appropriate transitive dependencies.

### 12.1. Only Exported Packages Are Imported

Suppose a module has the structure:

~~~java
module com.acme.geometry {
    exports com.acme.geometry;
}
~~~

Public types in **com.acme.geometry** can be imported from other modules. If the module also has a package **com.acme.geometry.internal** that is not exported, types in the internal package do not become accessible just because of:

~~~java
import module com.acme.geometry;
~~~

Module import does not break module encapsulation.

### 12.2. Module Import Does Not Import Everything Inside a Module

A module import does not bring into naming scope:

- Non-**public** types.
- Types in packages not exported to the current module.
- Types nested inside a top-level type as standalone simple top-level names.
- Static fields or methods.
- Package names as if a package import were written.

It brings public top-level classes and interfaces of eligible packages into scope as an on-demand import.

### 12.3. Module Import Does Not Create Readability

In a named module, the imported module must be one that the current module reads.

For example:

~~~java
module com.acme.app {
    requires com.acme.geometry;
}
~~~

Only then can a source file use:

~~~java
import module com.acme.geometry;
~~~

If **requires com.acme.geometry;** is removed, the module import does not automatically add the dependency to the module graph. The compiler will report that the module is not read.

### 12.4. The Role of `requires transitive`

Suppose module **com.acme.facade** declares:

~~~java
module com.acme.facade {
    exports com.acme.facade;
    requires transitive com.acme.geometry;
}
~~~

Any module that reads **com.acme.facade** also reads **com.acme.geometry** through the transitive relationship. Importing module **com.acme.facade** can bring into scope public types from exported packages of modules that the current module reads by virtue of reading **com.acme.facade**.

If a dependency is only declared with ordinary **requires**, that dependency's packages do not automatically become part of the types indirectly brought in by the module import under transitive rules. Distinguish **requires**, **requires transitive**, and **import module**.

## 13. Module Import Is Scoped to One Compilation Unit

An import declaration is effective only in the source file containing that declaration.

For example:

- **Main.java** has **import module com.acme.geometry;**.
- **GeometryAdapter.java** is in the same package but has no module import.
- **GeometryAdapter.java** does not automatically inherit simple names from **Main.java**'s imports.

Each compilation unit must declare its own imports or use fully qualified names. Imports are not a shared setting for a package, module, or entire project.

## 14. Can Module Import Be Used Without Creating Named Modules?

Yes. Module import declarations can appear in ordinary compilation units, including source files not belonging to a named module. Standard modules like **java.base** and **java.sql** can be imported in programs not organized as named modules, provided the imported module is resolved and read by the compilation context.

However, the main lab still uses named modules so you practice both parts thoroughly:

- **requires** and **exports** of the module system.
- **import module** in a compilation unit.

## 15. Compiling and Running the Multi-Module Project

Put JDK 25 on your PATH, then check the compiler and runtime:

~~~bash
javac --version
java --version
~~~

From the **module-import-lab** root directory, compile the three modules:

~~~bash
javac --release 25 --module-source-path src -d out -m com.acme.geometry,com.acme.navigation,com.acme.app
~~~

The **--module-source-path src** option specifies the location of the module source roots. The **-m** option lists the modules to compile; **-d out** places module output in the **out** directory. **--release 25** selects Java 25 source/API/bytecode. Module Import Declarations is final in this release, so **--enable-preview** is not needed.

After updating **Main.java** using one of the approaches above, run the application:

~~~bash
java --module-path out -m com.acme.app/com.acme.app.Main
~~~

With the version using single-type import and fully qualified names, expected output:

~~~text
Geometry distance = 5.0
Route distance = 2.45 km
~~~

To reproduce the error, replace **Main.java** with the version in Section 7 and re-run **javac**. The compiler will stop on the ambiguous **Point** reference. Then apply the fix from Section 8 or 9, recompile, and run the application.

## 16. When Should You Use Module Import?

| Situation | Suggested approach | Reason |
|---|---|---|
| Learning examples, demoing one module's API | Module import | Reduces number of import lines |
| File using many types from a cohesive module | Module import | Leverages module boundaries |
| File using only a few types | Single-type import | States direct dependencies explicitly |
| Two modules exporting many colliding type names | Single-type import + fully qualified name | Controls simple names |
| Public library API needing easy dependency review | Explicit imports | Readers see exact types being used |
| Module with many unexported internal packages | Module import is still safe | Only types from exported packages are brought in |
| Using static methods or constants | **import static** or class qualification | Module import does not import static members |

A broad module import does not mean the program automatically depends on every package in the module at runtime. It is a way to make eligible public types referable by simple name in the compilation unit.

## 17. Common Errors and How to Fix Them

| Symptom | Cause | Fix |
|---|---|---|
| **reference to Point is ambiguous** | Multiple imported modules export a type with the same simple name | Add a single-type import or use a fully qualified name |
| **reference to List is ambiguous** | Both **java.base** and **java.desktop** export **List** | Explicitly choose **java.util.List** or **java.awt.List** |
| Module is not read | Missing **requires** in module descriptor | Add the appropriate dependency in **module-info.java** |
| Type is public but inaccessible | Package containing the type is not exported | Export the package if it is needed as public API |
| Type in internal package does not appear | Package is not exported | Use public API or redesign module boundaries |
| Duplicate simple name in single-type imports | Importing two different types with the same simple name | Import only one type; qualify the other |
| Module imported but static method not found | Module import imports types only | Call via class name or use **import static** |
| Imported in one file but unseen in another | Imports are scoped to a compilation unit | Declare imports in each file that needs them |
| **import module** syntax rejected | Compiler/source release older than Java 25 | Use JDK 25+ and **--release 25** or higher |
| Compiler complains about unrelated preview flag | Unnecessary preview enabled or wrong release | Module Import Declarations is final in Java 25; drop **--enable-preview** unless using another preview feature |

## 18. Extension Exercises

**Exercise 1 — Create modules:** create all three modules **com.acme.geometry**, **com.acme.navigation**, and **com.acme.app**. Declare exports and requires according to the lab structure.

**Exercise 2 — Module import:** replace individual type imports in **Main.java** with **import module com.acme.geometry;** and **import module com.acme.navigation;**.

**Exercise 3 — Trigger ambiguity:** reference **Point** by simple name without a single-type import. Record the compiler error.

**Exercise 4 — Choose a default type:** add **import com.acme.geometry.Point;**. Use **Point** for geometric coordinates and a fully qualified name for geographic coordinates.

**Exercise 5 — No explicit imports:** remove the single-type import and change both **Point** variables to fully qualified names. Compare readability.

**Exercise 6 — Test explicit import conflict:** add both **import com.acme.geometry.Point;** and **import com.acme.navigation.Point;**. Observe the error caused by two single-type imports with the same name.

**Exercise 7 — JDK modules:** create a module using **java.desktop**, import **java.base** and **java.desktop**, and reproduce the **List** collision.

**Exercise 8 — Readability:** remove one **requires** line in the app module while keeping **import module**. Observe the error and explain why an import does not create a dependency.

**Exercise 9 — Encapsulation:** add package **com.acme.geometry.internal** without exporting it. Create a public type in that package and try accessing it from the app.

**Exercise 10 — Import scope:** create **GeometryAdapter.java** in the same package as **Main.java** without declaring a module import. Verify why simple names are not automatically available in the new file.

**Exercise 11 — Comparison:** write one version using package wildcard imports and one using module imports. Compare import count, conflicts, and dependency visibility.

**Exercise 12 — Design:** propose an import policy for a large project: which files may use module imports, when explicit imports are required, and how to handle colliding type names.

## 19. Completion Checklist

- [ ] Know that Module Import Declarations is a final Java 25 feature under JEP 511.
- [ ] Use the syntax **import module ModuleName;**.
- [ ] Do not enable **--enable-preview** just to use module imports.
- [ ] Understand that module import brings public top-level types from exported packages into naming scope.
- [ ] Distinguish module import from **requires**.
- [ ] Understand that the module must be read by the current module.
- [ ] Understand that **exports** determines which packages are accessible from other modules.
- [ ] Identify simple name conflicts between two modules.
- [ ] Use single-type import to shadow a module import.
- [ ] Use fully qualified names when both same-named types are needed.
- [ ] Know you cannot import aliases with an **as** syntax.
- [ ] Know imports are effective only in the current compilation unit.
- [ ] Know module import does not import static members.
- [ ] Know module import does not expose unexported packages.
- [ ] Know **requires transitive** affects module readability and the set of imported types.
- [ ] Compile and run the multi-module application on JDK 25.

## Official References

- [JEP 511 — Module Import Declarations](https://openjdk.org/jeps/511): specification of the feature finalized in Java 25.
- [Oracle Java 25 — Module Import Declarations](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html): using module imports, import scope, and List/Label collision examples.
- [Java Language Specification 25 — 7.5.5 Single-Module-Import Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.5): rules for importing public top-level types and module readability requirements.
- [Java Language Specification 25 — 7.5.1 Single-Type-Import Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.1): single-type import rules, conflicts, and shadowing.
- [Java Language Specification 25 — 7.7 Module Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.7): module declarations, requires, and exports.
- [Oracle Java 25 — The javac Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): compiler options and module source path.

## Conclusion

Module Import Declarations makes code using a module's API more concise by bringing public top-level types from exported packages into the compilation unit's naming scope. In Java 25, this is a final feature under JEP 511 and does not require preview flags.

When multiple modules export types with colliding simple names, the compiler requires code to state its intent explicitly. Use single-type import to select a default type and shadow module imports, or use fully qualified names when multiple same-named types are needed. Always keep the **requires/exports** boundary clear in module descriptors: **module import organizes names inside a source file, while the module system decides which modules are read and which packages are accessible.**
