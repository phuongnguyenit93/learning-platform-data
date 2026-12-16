# Using Visibility and Minimal Public APIs to Protect Internal Details

## 1. Why Is Visibility an Architectural Decision?

In a learning platform written in Java, the **View Study Progress** use case needs to read data through a port, while the HTTP controller and SQL adapter live on the outer ring. If every class, constructor, and method is declared `public`, other modules can depend directly on implementations: invoking a concrete service, instantiating an entity in an invalid state, or importing a mapper meant only for internal use. When replacing JDBC with an external API or refactoring a use case, those dependency points increase the cost of change.

Clean Architecture applies the **Dependency Rule**: outer-ring source code depends on contracts pointing inward; business policies do not depend on frameworks, databases, or UI. Java **visibility** supports that rule by restricting **who can see and refer to what**. We intentionally choose a **minimal public API** consisting of exactly the capabilities external consumers need.

Expected outcomes of this lesson:

- Accurately distinguish `private`, package-private, `protected`, and `public`.
- Expose only the required input/output ports, contract models, and wiring points.
- Hide concrete use-case services, helpers, SQL mappings, and instantiation details.
- Know when `public` is required so adapters in other packages/modules can implement ports.
- Use package structure, JPMS, and dependency tests to hold boundaries rather than hoping developers “don't import the wrong thing”.
- Avoid the misconceptions that visibility is a **security mechanism against malicious code** or that making every class package-private is always better.

**Core Rule:** *Expose the contracts callers need; narrow all remaining details to the smallest scope that still satisfies wiring, testing, and the tools actually in use.*

## 2. The Four Access Levels in Java and Common Pitfalls

| Modifier | Within the same class | Same package | Subclass in another package | Non-subclass in another package |
| --- | --- | --- | --- | --- |
| `private` | Yes | No | No (except via permitted API) | No |
| **Package-private** (no modifier written) | Yes | Yes | No | No |
| `protected` | Yes | Yes | Yes, per Java inheritance access rules | No |
| `public` | Yes | Yes | Yes | Yes, if package/module also permits access |

Important notes:

1. **Package-private is not `protected`.** Writing `class DefaultViewProgress` or `DefaultViewProgress(...)` without a modifier defaults to **accessible only from the same package**.
2. **Subpackages do not belong to parent packages.** `vn.edu.learning.progress.application.internal` and `vn.edu.learning.progress.application` are **two distinct packages**; a package-private class in the first package is not automatically accessible to the second.
3. **`protected` is not simply “public for all subclasses”.** For access through an object reference in another package, Java applies additional restrictions on the reference type and subclass context. Do not use `protected` to open a broader extension hook than intended; prefer interfaces and composition when you are not genuinely designing an inheritance mechanism.
4. Modifiers determine **language-level accessibility**; JPMS `exports`/`opens` and class loader boundaries further affect module/runtime access. Do not treat a directory name or separate JAR as an access modifier.

### 2.1. Short Example of Package-Private

```java
// src/main/java/vn/edu/learning/progress/application/ProgressCountHelper.java
package vn.edu.learning.progress.application;

final class ProgressCountHelper {
    private ProgressCountHelper() {}

    static int remaining(ProgressSnapshot snapshot) {
        return snapshot.totalLessons() - snapshot.completedLessons();
    }
}
```

This class is not `public`, its constructor is `private`, and its `static` method is not `public`. Code in the **same package** can call `ProgressCountHelper.remaining(...)`, whereas a controller in `...adapters.http` cannot import this class. This example merely illustrates access scope for an internal calculation, not a recommendation to create a separate helper for every trivial expression.

`final` prevents inheritance, **not** method invocation. `static` does not restrict access either. Do not confuse these three concepts.

### 2.2. Top-Level Types and Members

Ordinary Java top-level classes/interfaces/records can only be `public` or **package-private** (no modifier). `private` and `protected` are invalid on top-level types.

By contrast, fields, constructors, methods, and **nested types** can use whichever modifiers fit the context. `private` members protect internal invariants, such as preventing callers from mutating a collection directly:

```java
package vn.edu.learning.progress.domain;

public final class StudyPlan {
    private final String id;
    private final int weeklyTarget;

    private StudyPlan(String id, int weeklyTarget) {
        this.id = id;
        this.weeklyTarget = weeklyTarget;
    }

    public static StudyPlan create(String id, int target) {
        if (id == null || id.isBlank() || target < 1 || target > 7) {
            throw new IllegalArgumentException("Invalid study plan");
        }
        return new StudyPlan(id, target);
    }

    public String id() { return id; }
    public int weeklyTarget() { return weeklyTarget; }
}
```

This is a minimal domain example: a private constructor and validating factory prevent callers from creating a `StudyPlan` with an out-of-range target. A real system would also model lifecycle, update permissions, and domain-typed IDs. Do not expose setters for every field merely to make ORM or UI “easier to use”.

## 3. “Minimal Public API” Does Not Mean “Everything Is Private”

A minimal API is the **set of contracts required at a boundary**, not the lowest possible count of `public` keywords at all costs.

An HTTP adapter in an outer package needs to call the `ViewProgress` input port; a SQL adapter needs to implement the `ProgressReader` output port. Thus **these interfaces must be accessible from where they are used**. Making them package-private inside core while keeping adapters in other packages will either fail to compile or force reflection/workarounds.

Conversely, the concrete implementation `DefaultViewProgress` only needs to be known by a **factory in the same package**. The controller has no need to know this class or instantiate it directly.

| Component | Reasonable starting visibility | Why? |
| --- | --- | --- |
| Use-case input port | `public interface` when controller/CLI in another package calls it | Callers depend on the contract |
| Commands/results crossing boundaries | `public record` / `public sealed interface` when needed | Data contracts |
| Repository/gateway output port | `public interface` if adapters in other packages implement it | Dependency inversion |
| Concrete use-case interactor | **Package-private final class** if factory is in the same package | Avoids direct dependency on implementation |
| Helper/mapper used only within package | Package-private type; `private` methods/fields where possible | Preserves freedom to refactor |
| SQL implementation | Package-private class; public factory in adapter if composition root needs it | Hides JDBC/ORM mapping |
| Composition root/bootstrap | Public entry point only as needed to run | Wires concrete implementations |
| Framework controller | May be public if framework/DI requires it; constructor need not be public if factory controls it | Depends on integration requirements |

**Work backward from the caller:** “Which *capabilities* does the other component need to know?” If it only needs `ViewProgress.execute(query)`, do not also expose `DefaultViewProgress.loadSnapshot()`, `normalizeRow()`, or `JdbcProgressReader.prepareStatement()`.

## 4. Java Structure by Feature and Dependency Boundaries

Example of a study progress feature:

```text
progress-core/
  src/main/java/vn/edu/learning/progress/
    domain/
      StudyPlan.java                 // Controlled domain API
    application/
      ProgressQuery.java             // public command
      ProgressSnapshot.java          // public data from output port
      ProgressResult.java            // public result
      ProgressReader.java            // public output port
      ViewProgress.java              // public input port
      DefaultViewProgress.java       // PACKAGE-PRIVATE implementation
      ProgressUseCases.java          // public factory

progress-http/
  src/main/java/vn/edu/learning/progress/adapters/http/
    ProgressHttpHandler.java         // inbound adapter

progress-jdbc/
  src/main/java/vn/edu/learning/progress/adapters/jdbc/
    JdbcProgressReader.java          // PACKAGE-PRIVATE implementation
    ProgressJdbcAdapters.java        // public factory

progress-bootstrap/
  src/main/java/vn/edu/learning/progress/bootstrap/
    ApplicationMain.java             // composition root
```

**Four Maven/Gradle modules** are not strictly required. For a small project, you can organize within a single module and rely on package visibility. When you need to **block dependencies at the module/build level**, splitting build modules or using JPMS/dependency rules are additional options. Do not split modules solely to match a sample layout without clear benefits in builds, ownership, or replaceability.

### 4.1. Source Dependency Diagram

```mermaid
flowchart LR
    HTTP["progress-http<br/>inbound adapter"] --> CORE["progress-core<br/>ViewProgress port"]
    JDBC["progress-jdbc<br/>outbound adapter"] --> PORT["progress-core<br/>ProgressReader port"]
    UC["DefaultViewProgress<br/>package-private"] --> PORT
    UC --> CORE
    CORE --> DOMAIN["Domain policies"]
    ROOT["progress-bootstrap<br/>composition root"] --> HTTP
    ROOT --> JDBC
    ROOT --> CORE
```

The diagram shows **source code dependencies**. At runtime, the input port points to the use-case implementation; the use case calls the output port implemented by the JDBC adapter. Execution direction and import direction do not have to match.

**Package note:** Do not dump all helpers into a massive `internal` package and make them public so callers in other packages can use them. You can group related implementations in the **same package** as their factory, provided cohesion and clear feature separation are not compromised.

## 5. End-to-End Example: Public Ports, Package-Private Interactor

Assume a use case that reads progress for an authenticated learner: the query contains a learner ID supplied by a trusted inbound adapter together with a course ID. If a progress record exists, return completed and total lesson counts; if not enrolled, return `NotEnrolled`. Token authentication belongs to the HTTP/security adapter; the data source must ensure the query retrieves data for the right learner only.

The files below use **Java 17+** to demonstrate `record` and `sealed interface`. Each top-level `public` type resides in its **own matching file**, per Java rules. Package imports are shown when moving into adapters.

### 5.1. Input Command: Expose Only What Callers Need to Send

```java
// progress-core/.../application/ProgressQuery.java
package vn.edu.learning.progress.application;

import java.util.Objects;

public record ProgressQuery(String learnerId, String courseId) {
    public ProgressQuery {
        Objects.requireNonNull(learnerId);
        Objects.requireNonNull(courseId);
        if (learnerId.isBlank() || courseId.isBlank()) {
            throw new IllegalArgumentException("Blank progress identifier");
        }
    }
}
```

Do not pass `HttpServletRequest`, `SecurityContext`, or ORM entities into the command. This allows a CLI adapter to call the same input port.

### 5.2. Gateway Output: Do Not Leak JDBC Rows into Application

```java
// progress-core/.../application/ProgressSnapshot.java
package vn.edu.learning.progress.application;

public record ProgressSnapshot(int completedLessons, int totalLessons) {
    public ProgressSnapshot {
        if (totalLessons < 0 || completedLessons < 0 ||
                completedLessons > totalLessons) {
            throw new IllegalArgumentException("Invalid progress counts");
        }
    }
}
```

`ProgressSnapshot` is application port data, not a SQL table and not yet a localized UI view model. A `record` exposes its components and accessors as API; changing components or constructor order can break source/binary compatibility. Do not make a record public “for speed” if doing so exposes internal structure that must not become a contract.

### 5.3. Two Ports Owned on the Application Side

```java
// progress-core/.../application/ProgressReader.java
package vn.edu.learning.progress.application;

import java.util.Optional;

public interface ProgressReader {
    // Empty = no progress record found for this learner/course.
    // Data access errors MUST NOT be converted to Optional.empty().
    Optional<ProgressSnapshot> findForLearner(
            String learnerId, String courseId);
}
```

```java
// progress-core/.../application/ViewProgress.java
package vn.edu.learning.progress.application;

public interface ViewProgress {
    ProgressResult execute(ProgressQuery query);
}
```

Because two adapters in other packages/modules must **call** or **implement** these interfaces, making them public is appropriate. Conversely, there is no reason for a port to return `ResultSet`, `PreparedStatement`, `ResponseEntity<?>`, or vendor-bound DTOs.

### 5.4. Meaningful, Strongly Typed Results

```java
// progress-core/.../application/ProgressResult.java
package vn.edu.learning.progress.application;

public sealed interface ProgressResult
        permits ProgressResult.Found, ProgressResult.NotEnrolled {

    record Found(int completed, int total)
            implements ProgressResult {
        public Found {
            if (completed < 0 || total < 0 || completed > total) {
                throw new IllegalArgumentException("Invalid progress");
            }
        }
    }

    record NotEnrolled() implements ProgressResult {}
}
```

Records nested in an interface are public by Java member-type rules; `sealed` restricts valid implementations, preventing outer adapters from inventing an unapproved `ProgressResult` subtype. Do not use `sealed` for every port/interface: here it fits a **closed set of outcomes**; output ports that adapters must implement must remain **open** for external implementation.

### 5.5. Non-Public Implementation

```java
// progress-core/.../application/DefaultViewProgress.java
package vn.edu.learning.progress.application;

import java.util.Objects;
import java.util.Optional;

final class DefaultViewProgress implements ViewProgress {
    private final ProgressReader reader;

    DefaultViewProgress(ProgressReader reader) {
        this.reader = Objects.requireNonNull(reader);
    }

    @Override
    public ProgressResult execute(ProgressQuery query) {
        Objects.requireNonNull(query);
        Optional<ProgressSnapshot> data = reader.findForLearner(
                query.learnerId(), query.courseId());
        if (data.isEmpty()) {
            return new ProgressResult.NotEnrolled();
        }
        ProgressSnapshot snapshot = data.get();
        return new ProgressResult.Found(
                snapshot.completedLessons(),
                snapshot.totalLessons());
    }
}
```

`DefaultViewProgress` has **no `public` modifier** on its class or constructor. The HTTP adapter only knows `ViewProgress`. If tomorrow the use case is split into two helpers or its implementation class changes, HTTP code has zero imports to update.

### 5.6. A Small Factory for the Composition Root to Wire

A practical question: if the implementation class is package-private, how does bootstrap in another package instantiate it? A simple way is exposing a **factory returning the interface**, while keeping the constructor package-private.

```java
// progress-core/.../application/ProgressUseCases.java
package vn.edu.learning.progress.application;

import java.util.Objects;

public final class ProgressUseCases {
    private ProgressUseCases() {}

    public static ViewProgress viewProgress(ProgressReader reader) {
        return new DefaultViewProgress(
                Objects.requireNonNull(reader));
    }
}
```

This is **an intentionally small public surface**: bootstrap is permitted to assemble `ViewProgress`, yet cannot access the `DefaultViewProgress` constructor. The factory **does not** connect to SQL, read environment variables, or build HTTP routers; those details belong in the composition root.

When using a DI framework with another instantiation mechanism, manual factories may not be needed. However, if the container forces opening classes/constructors/reflection, consider an **adapter/bootstrap factory** rather than changing all core classes to `public` solely for wiring convenience.

## 6. Hiding the JDBC Implementation While Still Allowing Wiring

The adapter implements the `ProgressReader` output port owned by application. The implementation only needs to be known **within the JDBC package**; the composition root receives the interface via a factory.

### 6.1. Package-Private Concrete Adapter

```java
// progress-jdbc/.../adapters/jdbc/JdbcProgressReader.java
package vn.edu.learning.progress.adapters.jdbc;

import vn.edu.learning.progress.application.ProgressReader;
import vn.edu.learning.progress.application.ProgressSnapshot;
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;

final class JdbcProgressReader implements ProgressReader {
    private final DataSource dataSource;

    JdbcProgressReader(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    @Override
    public Optional<ProgressSnapshot> findForLearner(
            String learnerId, String courseId) {
        String sql = "SELECT completed_count, total_count " +
                "FROM study_progress " +
                "WHERE learner_id = ? AND course_id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setString(1, learnerId);
            statement.setString(2, courseId);

            try (ResultSet rows = statement.executeQuery()) {
                if (!rows.next()) {
                    return Optional.empty();
                }
                return Optional.of(new ProgressSnapshot(
                        rows.getInt("completed_count"),
                        rows.getInt("total_count")));
            }
        } catch (SQLException cause) {
            throw new IllegalStateException(
                    "Progress storage read failed", cause);
        }
    }
}
```

This is **adapter sample code**, assuming the `study_progress` table has at most one row per learner/course pair and counts are normalized. A production system must have unique constraints, transaction control, SQL NULL/schema handling, and proper infrastructure error classification. In particular, **never catch `SQLException` and return `Optional.empty()`**: a failed query is not the same as a missing record.

Here the adapter throws a generic technical error to illustrate that errors are not turned into “not enrolled”. If the API needs to distinguish timeouts from data errors or apply bounded retries, **standardize error types intentionally at the boundary** and keep required contract parts on the application side without pushing `SQLException` into the use-case interface.

### 6.2. Factory in the JDBC Package

```java
// progress-jdbc/.../adapters/jdbc/ProgressJdbcAdapters.java
package vn.edu.learning.progress.adapters.jdbc;

import vn.edu.learning.progress.application.ProgressReader;
import javax.sql.DataSource;
import java.util.Objects;

public final class ProgressJdbcAdapters {
    private ProgressJdbcAdapters() {}

    public static ProgressReader reader(DataSource dataSource) {
        return new JdbcProgressReader(
                Objects.requireNonNull(dataSource));
    }
}
```

The adapter's public entry point is `ProgressJdbcAdapters.reader(DataSource)`. It returns the **port**, not `JdbcProgressReader`. Bootstrap does not depend on concrete class names, and the SQL implementation can be swapped to JPA, MyBatis, or a remote API as long as the semantic contract holds.

**Trade-off:** the `DataSource` type is exposed in the **JDBC adapter's** factory, where infrastructure details are permitted. It is **not** brought into application or domain factories.

### 6.3. HTTP Handler Depends on the Input Port, Not Concrete Classes

```java
// progress-http/.../adapters/http/ProgressHttpHandler.java
package vn.edu.learning.progress.adapters.http;

import vn.edu.learning.progress.application.ProgressQuery;
import vn.edu.learning.progress.application.ProgressResult;
import vn.edu.learning.progress.application.ViewProgress;
import java.util.Map;
import java.util.Objects;

public final class ProgressHttpHandler {
    public record Reply(int statusCode, Map<String, Object> body) {}

    private final ViewProgress useCase;

    public ProgressHttpHandler(ViewProgress useCase) {
        this.useCase = Objects.requireNonNull(useCase);
    }

    public Reply get(String trustedLearnerId, String courseId) {
        if (trustedLearnerId == null || trustedLearnerId.isBlank()) {
            return new Reply(
                    401, Map.<String, Object>of("error", "unauthenticated"));
        }
        if (courseId == null || courseId.isBlank()) {
            return new Reply(
                    400, Map.<String, Object>of("error", "invalid_course_id"));
        }
        ProgressResult result = useCase.execute(
                new ProgressQuery(trustedLearnerId, courseId));
        if (result instanceof ProgressResult.Found found) {
            return new Reply(200, Map.<String, Object>of(
                    "completed", found.completed(),
                    "total", found.total()));
        }
        return new Reply(
                404, Map.<String, Object>of("error", "not_enrolled"));
    }
}
```

The handler imports neither `DefaultViewProgress` nor the JDBC adapter. A real framework will parse routes, authenticate sessions, and pass a **principal supplied by trusted middleware** into the handler. This snippet does not perform token authentication itself; simply naming a parameter `trustedLearnerId` does not secure an endpoint. Storage exceptions should be mapped by a global error handler into safe responses rather than **masquerading** as 404.

### 6.4. Bootstrap Connects the Interfaces

```java
// progress-bootstrap/.../bootstrap/ProgressWiring.java
package vn.edu.learning.progress.bootstrap;

import javax.sql.DataSource;
import vn.edu.learning.progress.application.ProgressReader;
import vn.edu.learning.progress.application.ProgressUseCases;
import vn.edu.learning.progress.application.ViewProgress;
import vn.edu.learning.progress.adapters.http.ProgressHttpHandler;
import vn.edu.learning.progress.adapters.jdbc.ProgressJdbcAdapters;

public final class ProgressWiring {
    private ProgressWiring() {}

    public static ProgressHttpHandler createHandler(DataSource dataSource) {
        ProgressReader reader = ProgressJdbcAdapters.reader(dataSource);
        ViewProgress useCase = ProgressUseCases.viewProgress(reader);
        return new ProgressHttpHandler(useCase);
    }
}
```

Bootstrap is valid because **the outer ring may know inner ports and factories**, while application imports neither JDBC, HTTP, nor containers. Replacing SQL with another service mainly changes **wiring + adapter**, not domain or use cases.

### 6.5. Symptoms of an Overly Broad Public API

If application adds:

```java
// Counter-example: controller can instantiate and call internal helpers.
public class DefaultViewProgress {
    public DefaultViewProgress(JdbcProgressReader reader) { /* ... */ }
    public ProgressSnapshot loadRawDatabaseRow(...) { /* ... */ }
}
```

then the constructor exposes an infrastructure implementation type and the method exposes details that are not part of the use-case contract. That violates both **inward dependency** and **API minimization**. The fix is not merely renaming `JdbcProgressReader` to something “generic”; we must invert the dependency through `ProgressReader` and narrow the surface.

## 7. Package Boundaries and JPMS: Two Different Layers of Restriction

Java package-private blocks source code in **other packages** from calling non-public classes. However, a **public class** in a package can still be imported by other modules on a plain classpath, even if the package is named `.internal`. For applications organized with the **Java Platform Module System (JPMS)** on the module path, you can additionally specify which packages are `exports`-ed.

### 7.1. `module-info.java` Example

```java
// progress-core/src/main/java/module-info.java
module vn.edu.learning.progress.core {
    exports vn.edu.learning.progress.application;
}
```

```java
// progress-jdbc/src/main/java/module-info.java
module vn.edu.learning.progress.jdbc {
    requires java.sql;
    requires vn.edu.learning.progress.core;
    exports vn.edu.learning.progress.adapters.jdbc;
}
```

```java
// progress-http/src/main/java/module-info.java
module vn.edu.learning.progress.http {
    requires vn.edu.learning.progress.core;
    exports vn.edu.learning.progress.adapters.http;
}
```

```java
// progress-bootstrap/src/main/java/module-info.java
module vn.edu.learning.progress.bootstrap {
    requires java.sql;
    requires vn.edu.learning.progress.core;
    requires vn.edu.learning.progress.jdbc;
    requires vn.edu.learning.progress.http;
}
```

Meaning:

- Every `public` type **in an exported package** can be read and accessed by requiring modules under JPMS rules.
- `DefaultViewProgress` remains **package-private**, even inside an exported package; other modules cannot import it.
- If an internal package is **not exported**, source code in other modules cannot use types from that package as normal APIs, even if the classes are marked `public`.
- `requires` specifies permitted module dependencies. In the example, core does **not** require JDBC or HTTP.

**JPMS is not mandatory for every Java project.** When running on the classpath or using a build system without named modules, merely having `module-info.java` in documentation does not automatically provide strong encapsulation. If build-level protection is desired, use Maven/Gradle dependency graphs, dependency-checking tests, and appropriate CI rules.

### 7.2. `exports` vs. `opens`

| Mechanism | Purpose | When to use |
| --- | --- | --- |
| `exports package;` | Lets other modules access the package's `public` API via normal code | Input/output ports needed by callers |
| `exports package to other.module;` | Exports the package only to listed named modules | Contracts intended solely for specific adapters |
| `opens package to framework.module;` | Grants **deep reflection** at runtime to a specific module | Verified reflection needs for ORM/serializers/DI |
| Neither exported nor opened | Keeps the package internal to the named module | Implementations and helpers needing no public API |

For instance, a JPA adapter may need to open **the persistence entities package itself** to the ORM:

```java
// Illustrative syntax; ORM module name depends on library and runtime.
opens vn.edu.learning.progress.adapters.jpa.entity
    to org.hibernate.orm.core;
```

Do not write `opens vn.edu.learning.progress.domain` to all modules just because JPA uses reflection. Choose entity/persistence mapping placement carefully and limit reflective access. `opens` is **not the same as** `exports`; it is for reflection, not permission for ordinary Java code to import types across boundaries.

**Note:** Runtime flags like `--add-opens` or `--add-exports` can relax restrictions, and many frameworks/agents use reflection. Visibility and JPMS are primarily **dependency-control and maintainability tools**, not security walls against untrusted code running in the same process.

### 7.3. Do Not Treat Packages as “Logical Submodules” by Name

Names such as:

```text
com.example.domain
com.example.domain.internal
com.example.domain.internal.impl
```

do not create parent-child visibility relationships. If `internal.impl` needs to see package-private types in `domain`, moving files into a subpackage can cause compile errors. Do not fix it by marking everything `public`; consider placing collaborating types in the same package, exposing a narrow contract, or re-drawing the boundary.

## 8. Visibility and API Evolution

Adding `public` has a long-term cost: callers outside the package can begin depending on that type or method, turning signature or semantic changes into breaking changes.

### 8.1. Do Not Expose Internal Types in Public Signatures

Counter-example:

```java
// InternalRow is in the persistence package and does not belong to the contract.
public InternalRow loadProgress(String learnerId, String courseId) {
    // ...
}
```

When a public method returns a type inaccessible to callers (or a type mirroring DB schema), callers cannot use the API properly; serialization/reflection frameworks may also struggle. A better approach is returning `ProgressSnapshot` or an application API result model with stable semantics.

### 8.2. Public Records and Public Constructors Are Promises

If `public record ProgressSnapshot(int completedLessons, int totalLessons)` is exposed, the canonical constructor and accessors become part of the API. Changing two components to three can break calling code, tests, or binary compatibility.

Not all data requires a public `record`. You can use package-private classes/records for internal mapping and narrow public DTOs to preserve freedom to change internal structure.

### 8.3. `protected` Expands the Inheritance API

Allowing a subclass in another package to override a `protected` method turns that method into an **extension point**. Later changing hook call order, altering the contract, or removing the method can break subclasses. If the goal is swapping persistence adapters, a **public interface** and new implementation are usually clearer than subclassing `DefaultViewProgress`.

**Do not change a method from `private` to `protected` solely for testing.** That expands the inheritance API without serving a use-case boundary.

### 8.4. Choose Appropriately Narrow Interfaces

Interfaces can also be too broad:

```java
// Counter-example: mixing capabilities with different reasons to change.
public interface LearningPlatformService {
    ProgressResult viewProgress(ProgressQuery query);
    void sendEmail(String to, String body);
    void rebuildSearchIndex();
    void runDatabaseMigration();
}
```

This interface forces controllers, email adapters, search services, and migration tools to see operations unrelated to their needs. Ports per **capability/use case**—such as `ViewProgress`, `EmailSender`, and `SearchIndexWriter`—are better. At the same time, do not create pointless single-method interfaces for every purely local helper. Ports are valuable when protecting a genuine boundary.

## 9. Testing Through Public Contracts Instead of Opening Implementations for Tests

A common argument is “Package-private classes are hard to test, let's make them public”. That easily creates unwanted dependencies. In our example, test use-case behavior through **`ViewProgress`** and a fake `ProgressReader`.

### 9.1. Unit Tests Using Only Contract APIs

```java
// progress-core/src/test/java/.../application/ViewProgressTest.java
package vn.edu.learning.progress.application;

import org.junit.jupiter.api.Test;
import java.util.Optional;
import static org.junit.jupiter.api.Assertions.assertEquals;

class ViewProgressTest {
    @Test
    void returnsProgressFromReader() {
        ProgressReader fake = (learnerId, courseId) ->
                Optional.of(new ProgressSnapshot(2, 5));
        ViewProgress useCase = ProgressUseCases.viewProgress(fake);

        ProgressResult result = useCase.execute(
                new ProgressQuery("learner-7", "clean-architecture"));

        assertEquals(new ProgressResult.Found(2, 5), result);
    }

    @Test
    void missingEnrollmentHasDistinctResult() {
        ProgressReader fake = (learnerId, courseId) ->
                Optional.empty();
        ViewProgress useCase = ProgressUseCases.viewProgress(fake);

        assertEquals(new ProgressResult.NotEnrolled(),
                useCase.execute(
                        new ProgressQuery("learner-7", "unknown")));
    }
}
```

This test knows nothing about `DefaultViewProgress`. If the implementation is later renamed or split while results stay the same, the test continues protecting **application behavior**. Neither test checks HTTP status or SQL; those belong in adapter tests.

**Note:** Tests use JUnit 5, which requires configuring test dependencies separately in the build. We are illustrating tests here, not claiming builds were executed in this lesson.

### 9.2. When to Test a Package-Private Class Directly?

If a class holds a complex internal algorithm worth testing directly, place the test in the **same package** to access package-private members. There is no need to alter production visibility just for testing.

However:

- A test package with the same name residing in a **different named module** does not automatically get the same runtime package access. With JPMS, the test harness may require `--patch-module` or an equivalent valid integration mechanism.
- Do not default to reflection with `setAccessible(true)` to test private helpers. Testing observable behavior through the API is usually more resilient.
- If a helper only has value through the use case, testing via the port is sufficient; adding extra tests may duplicate effort without increasing confidence.

### 9.3. Negative Compilation: A Boundary Enforced by the Compiler

The snippet below, placed in an **outer package**, must **fail to compile**:

```java
// Illustrative example of forbidden access; DO NOT add to runnable code.
package vn.edu.learning.progress.adapters.http;

import vn.edu.learning.progress.application.DefaultViewProgress;
// error: DefaultViewProgress is not public in ...
```

Thus, when a reviewer asks “Could the HTTP adapter depend directly on the implementation?”, we can point to a **compiler-enforced restriction**, not just a naming convention. Similarly, with JPMS, accessing a public type in an unexported package is rejected under proper module-path configuration.

### 9.4. Automated Import Rule Checks

Visibility does not stop a developer from pulling a framework library into **a new application class** if the build graph permits it. To protect the Dependency Rule, combine:

- Build modules: `progress-core` declares no dependencies on `progress-http`, JDBC drivers, Spring MVC, or Hibernate.
- Architecture tests: check that `..domain..` and `..application..` do not depend on `..adapters..` or framework classes.
- `jdeps` and dependency graphs: inspect actual dependencies in artifacts.
- API signature reviews: forbid vendor/framework types from leaking through input/output ports.

Illustrative ArchUnit example:

```java
// Architecture test: using ArchUnit for dependency testing.
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

var coreMustNotDependOnAdapters = noClasses()
    .that().resideInAnyPackage(
        "..progress.application..",
        "..progress.domain..")
    .should().dependOnClassesThat()
    .resideInAnyPackage(
        "..progress.adapters..",
        "org.springframework..",
        "jakarta.persistence..");
```

In a real project, the test must import ArchUnit's application classes, load `JavaClasses` via the class importer, and invoke `rule.check(classes)`; package names must match the project. This is an **example rule**, not a standalone test file. Also check **dependencies through the build**, since a unit test scanning only imported classes might miss modules or classes outside its scan scope.

### 9.5. Contract Tests for Adapters

A public output port lets the same test suite run against `InMemoryProgressReader`, the JDBC adapter, and any new provider:

| Case | Promise of `ProgressReader` |
| --- | --- |
| Learner/course record exists | Returns a valid `ProgressSnapshot` |
| No record exists | Returns `Optional.empty()` |
| Temporary DB failure | Does not pretend to be `Optional.empty()` |
| Another learner in the same course | Does not return an unauthorized person's progress |
| Invalid count data | Does not turn into fake valid progress |

When replacing JDBC with an external API, the **port contract** stays intact; new adapter integration tests must prove the new API satisfies it.

## 10. Reflection, ORM, and DI: Controlled Exceptions, Not an Excuse to Open the Entire API

Java frameworks sometimes use reflection/proxies to instantiate objects. An ORM may require a no-arg constructor with a certain access level; a DI container may need to discover a bean constructor; a serializer may need access to getters or record components. However, those requirements **vary across libraries, versions, and usage modes**.

### 10.1. Options Ranked by Intrusiveness

1. **Direct factory/constructor injection:** Keep core classes package-private; bootstrap calls the factory.
2. **Module-specific configuration:** Use outer provider methods/configurations so DI receives interfaces without scanning core internals.
3. **Adapter persistence models:** If the ORM requires annotations/no-arg constructors, place persistence entities in the adapter and map to domain models.
4. **Targeted reflective access:** With JPMS, `opens` only the specific package to the specific framework module when needed.
5. **Intentional public classes:** Only when verified as a technical constraint after weighing trade-offs; document why it must be public.

Do not put `@Entity` annotations in the domain simply because the JDBC adapter uses an ORM. Domain can keep its own factories and invariants; the adapter converts from the persistence model via valid constructors/factories.

### 10.2. Difference Between “Public for Runtime” and “Public as a Contract”

A framework might require a technical class to be `public` for instantiation. That **does not mean** the class should be used as a business API. Place it in an adapter package, mark it internal by convention, avoid `exports` on its package under JPMS, and add import rules.

Thus, when a tooling constraint forces wider access, **limit the scope** via modules/packages and documentation rather than abandoning minimal API principles altogether.

### 10.3. Visibility Is Not a Security Boundary Against Untrusted Code

Privileged reflection, instrumentation/JNI, `--add-opens`, and code running in the same process can reach members that ordinary Java source code cannot call. The goal of this lesson is **dependency correctness and maintainability**, not hiding secrets. Secrets must be managed via runtime IAM/configuration and never placed in constants inside “private” classes.

## 11. Workflow for Refactoring an Overly Public Codebase

A legacy project may have `public class` in nearly every file. Do not change them all in bulk and hope everything stays intact.

**Step 1 — Survey callers.** Find which modules/packages import each class. Classify them: legitimate boundary callers, accidental implementation dependents, framework/reflection callers.

**Step 2 — List business APIs to keep.** Pick input ports, output ports, commands/results, and factories with real consumers. Do not assume every public method is a contract.

**Step 3 — Invert dependencies before narrowing.** If a controller imports `DefaultViewProgress`, have it accept `ViewProgress` via constructor and wire it in bootstrap.

**Step 4 — Narrow implementations.** Change concrete classes/constructors/helpers to package-private or private once external callers have moved to ports/factories. Do not alter visibility while valid external callers remain.

**Step 5 — Review package layout.** If narrowing triggers a spike in cross-subpackage helper access, evaluate cohesion and boundaries; do not slap `public` on things to silence compiler errors.

**Step 6 — Verify framework integration.** Test DI, ORM mapping, Jackson/JSON serialization, transaction proxies, and startup under your actual framework/runtime.

**Step 7 — Check binary/source compatibility.** For libraries consumed by other modules/apps, changing public APIs can break compiled callers. A deprecation/facade phase may be needed before removal.

**Step 8 — Add regression-prevention rules.** Use architecture tests, module dependency constraints, and review checklists; check for imports into `..internal..` or concrete constructors on the outer ring.

### 11.1. Do Not Turn Refactoring into Pure “Folder Renaming”

Renaming `service/` to `usecase/` does not mean the Dependency Rule is preserved. Check **who imports whom**, what types appear in public signatures, and whether callers can access implementations directly. A sound boundary can exist inside a small single module; a multi-module project is still flawed if core imports SDKs or public methods return ORM entities.

## 12. Anti-Patterns to Recognize

| Anti-pattern | Why is it harmful? | Improvement |
| --- | --- | --- |
| Every class and constructor is `public` | Other adapters can couple directly to implementations; refactors spread | Public ports and necessary factories, package-private implementations |
| Controller does `new DefaultViewProgress(new Jdbc...)` | Controller knows use-case and storage details | Constructor injection of `ViewProgress`; wired in bootstrap |
| Public port returns `ResultSet` or ORM entity | Callers depend on DB schema/driver | Application contract DTOs/records |
| `protected` just for test helpers | Creates unnecessary inheritance extension points | Test through API, or intentionally in the same package |
| Splitting types into subpackages and making them `public` | Accidentally widens surface purely from folder layout | Re-evaluate cohesion/packages and boundaries |
| Forcing core classes public just for DI scanning | Framework dictates core shape | Use providers/factories in bootstrap; minimal reflection config |
| Making every helper `public static` | Helpers become hard-to-remove APIs | Private methods or package-private utilities |
| Letting domain import `@Entity`, JDBC, or HTTP | Violates Dependency Rule | Keep persistence models in adapter, map to domain |
| Using `exports` on all `..internal..` packages | External named modules easily import details | Export strictly contract packages |
| Confusing `opens` with `exports` | Over-exposes deep reflection or breaks API compilation | Pick the mechanism matching runtime/compile needs |
| Changing public record components arbitrarily | Breaks constructors, accessors, API clients | Treat records as versioned contracts |
| Creating an interface for every private helper | Adds structure without protecting a real boundary | Interfaces at dependency boundaries/replaceable capabilities |
| Assuming visibility protects secrets | Same-runtime code can use reflection/instrumentation | Separate IAM, secret management, and runtime security |

### 12.1. When Should Implementations Not Be Completely Hidden?

A Java library designed for **external users to subclass or build extensions** may need public implementation/base classes or `protected` hooks. In that case, the extension point is part of the product and should have corresponding contracts, documentation, versioning, and compatibility tests. “Minimal” here means **opening only what has been committed for extension**, not banning all public classes.

Similarly, a framework may genuinely require proxy subclasses or reflective constructors. Adjusting visibility when backed by concrete technical evidence is reasonable; what is wrong is opening the entire domain/core “just in case the framework needs it”.

## 13. Exercise: Narrowing the API of a Certificate Issuance Feature

Legacy code currently contains:

```java
// Counter-example from a codebase without separated boundaries.
public class IssueCertificateService {
    public IssueCertificateService(JdbcCertificateRepository repository) {
        // ...
    }

    public CertificateEntity issue(String learnerId, String courseId) {
        // ...
        throw new UnsupportedOperationException("illustrative only");
    }

    public CertificateEntity loadJpaEntity(String id) {
        // ...
        throw new UnsupportedOperationException("illustrative only");
    }
}
```

Imagine an HTTP controller, a batch job, and an email consumer all import `IssueCertificateService`; some callers also invoke `loadJpaEntity()` to fetch display fields.

### 13.1. Implementation Requirements

1. Identify **which current public parts are the use-case contract**, and which are implementation or persistence details.
2. Propose an `IssueCertificate` input port: a command holding actor/learner/course IDs per policy, and a result distinguishing `ISSUED`, `ALREADY_ISSUED`, and `NOT_ELIGIBLE`.
3. Create a `CertificateRepository` output port in application to decouple JDBC from the interactor.
4. Move the ORM entity, SQL queries, and mapper into the persistence adapter; keep them out of the input port signature.
5. Make `DefaultIssueCertificate` package-private; choose a factory or concrete DI wiring so bootstrap can instantiate it via the port.
6. Expose only the commands, results, ports, and factory needed by controllers and adapters.
7. Add a test verifying the HTTP controller calls `IssueCertificate` and imports neither `DefaultIssueCertificate` nor `JdbcCertificateRepository`.
8. Write unit tests for the use case with a fake repository and integration tests for the JDBC adapter.
9. For JPMS, identify which packages to `exports`, which ORM package needs `opens`, and whether opening is truly necessary.
10. Propose how to migrate legacy callers using `loadJpaEntity()` without abrupt breaking changes.

### 13.2. Visibility Solution Outline

| Type/capability after refactoring | Visibility | Consumers |
| --- | --- | --- |
| `IssueCertificate` interface | `public` | HTTP, batch, message consumer |
| `IssueCommand` and `IssueResult` | `public` per contract | Inbound adapters |
| `CertificateRepository` output port | `public` | JDBC adapter + use case |
| `DefaultIssueCertificate` | **Package-private final** | Factory in same package |
| Implementation constructor | Package-private | Factory, internal tests when needed |
| `JpaCertificateRow` and mapper | Package-private / `private` in adapter | JDBC/JPA implementation |
| `CertificateUseCases.create(...)` | `public` if bootstrap needs it | Composition root |
| `IssueCertificateHttpController` | Per framework needs | Outer router/DI |
| `loadJpaEntity()` | **Removed from application API** | Replaced with purpose-built query/read model |

### 13.3. Narrow API Solution Direction

```java
// certificates/application/IssueCertificate.java
package vn.edu.learning.certificates.application;

public interface IssueCertificate {
    IssueResult execute(IssueCommand command);
}
```

```java
// certificates/application/DefaultIssueCertificate.java
package vn.edu.learning.certificates.application;

// Package-internal implementation; non-public constructor.
final class DefaultIssueCertificate implements IssueCertificate {
    private final CertificateRepository repository;

    DefaultIssueCertificate(CertificateRepository repository) {
        this.repository = repository;
    }

    @Override
    public IssueResult execute(IssueCommand command) {
        // 1. Check domain policy and idempotency.
        // 2. Call repository through output port.
        // 3. Return application result, never ORM entity.
        throw new UnsupportedOperationException("exercise skeleton");
    }
}
```

These two snippets are an **exercise skeleton**, not a complete program: learners must define `IssueCommand`, `IssueResult`, `CertificateRepository`, and the business implementation. Do not use this code to issue real certificates. The core point is that **the controller does not need to know `DefaultIssueCertificate` exists**.

### 13.4. Evaluation Criteria

A strong solution answers:

- If JDBC is replaced with another persistence mechanism, which callers must change? Why?
- Can `DefaultIssueCertificate` be renamed or split while controllers and contract tests remain unchanged?
- Are any `public` types present solely for tests or due to an awkward package layout?
- Do any contracts accidentally contain DB rows, HTTP types, or SDK types?
- Does it account for framework reflection, backward compatibility, and `exports` scope in a real deployment?

## 14. Java Visibility and Public API Review Checklist

- [ ] **Contracts:** Does every `public` type have legitimate callers outside the package or represent a committed extension point?
- [ ] **Implementations:** Can use-case implementations be package-private with non-public constructors instantiated via factories/DI?
- [ ] **Input/output ports:** Do controllers and persistence adapters depend only on interfaces owned by inner layers?
- [ ] **Methods/fields:** Are mutable fields and non-public helpers marked `private`?
- [ ] **Inheritance:** Is `protected` avoided unless intentionally supporting external subclasses?
- [ ] **Packages:** Are subpackages treated as distinct packages, avoiding blanket `public` access to bridge them?
- [ ] **API types:** Do public signatures avoid leaking JDBC, ORM, HTTP/framework, or unstable internal data?
- [ ] **JPMS/build:** Are only API packages `exports`-ed at the right scope without exporting internals; does core avoid outer dependencies?
- [ ] **Reflection:** Is `opens` restricted to actual ORM/DI/serializer requirements rather than opening core unconditionally?
- [ ] **Testing:** Are use cases unit-tested via input ports + fake output ports; do adapters have contract/integration tests?
- [ ] **Architecture:** Does CI catch core imports of adapters/frameworks that visibility alone cannot prevent?
- [ ] **Compatibility:** When narrowing/adjusting public APIs, have external callers and migration paths been considered?
- [ ] **Security:** Are source-code visibility controls not confused with protecting secrets, runtime permissions, and user data?

## 15. Conclusion

**Visibility is a design-enforcement tool**, not merely a coding style choice. In Java, `private` protects internals within a class, **package-private** lets implementations collaborate within a package without becoming an API, `protected` creates inheritance extension capability, and `public` makes a commitment to permitted callers. JPMS `exports`/`opens` and build constraints add further enforcement layers at module boundaries.

In Clean Architecture, expose **input ports, output ports, commands/results, and genuinely needed wiring points**; hide concrete interactors, SQL mappings, and helpers behind narrower access levels. To let bootstrap instantiate package-private implementations, use **interface-returning factories** or equivalent wiring. Test behavior through those APIs and verify the Dependency Rule with build/architecture tests, rather than making every class public for easier testing or automatic DI scanning.

**Self-Assessment Question:** “If tomorrow we replace the framework, database, or use-case implementation, can outer classes continue using stable contracts without needing to know which class names, constructors, or internal helpers changed?” If yes, the public API is small enough to protect boundaries while remaining clear enough for the system to operate.
