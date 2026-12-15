# Checking the True Dependencies of a Public Interface in JPMS

In JPMS (Java Platform Module System), a module can depend on another module to compile and run. However, not every dependency should be propagated to modules using its API. The key point to determine is: **do types from the dependent module appear in the public interface seen by clients, or are they used only inside the implementation?**

Distinguishing these two cases properly helps choose between **requires** and **requires transitive**, avoids exposing unnecessary dependencies, and keeps the module graph lean and maintainable.

This lesson uses the JDK's **jdeps** tool to analyze dependencies from bytecode, combined with inspecting module descriptors and API signatures. The commands shown remain available in current JDKs.

## 1. Implementation Dependencies and API Dependencies

Suppose module A uses module B.

- **Implementation dependency:** code inside A calls or instantiates types from B, yet types of B do not appear in A's public API. Clients only need to read A and do not need to know about B to call A's API.
- **API dependency:** a type from B appears in A's public API signatures. Clients wishing to use that API also need to read B, and the package containing that type must be exported by B.

For example, if the public interface has the method:

~~~java
public Customer findById(CustomerId id);
~~~

and **CustomerId** belongs to module B, then B is part of the API contract exposed by A. A client declaring only **requires A** still needs to read the **CustomerId** type to compile code calling this method. This is a case where **requires transitive B** should be considered in A's descriptor.

Conversely, if A only uses **AuditLogger** from B inside an implementation class, while the public API only accepts and returns types belonging to A or the JDK, then B is an implementation dependency. A typically only needs **requires B**.

## 2. Places Where Dependencies Can Leak into the API

When inspecting a module, do not just look for import statements. Look at the types appearing in the signatures of classes and members that clients can actually access.

Places to review include:

- Types of public or protected fields.
- Parameter types and return types of public or protected methods.
- Checked exception types declared in throws clauses.
- Superclasses and interfaces that public types extend or implement.
- Types appearing in generic signatures, such as element types of a List or type parameter bounds.
- Types referenced by other parts of the public API such as constructors, nested types, or annotations in the API contract.

For named modules, also consider whether the package containing the API is exported. A public class in an unexported package does not automatically become a normal API for other modules. Therefore, start from the packages exported in module-info.java, then inspect the public/protected signatures of types belonging to those packages.

**An import does not equal an API dependency.** An import may serve only method bodies, local variables, or implementation details. Conversely, a type can be exposed via a superclass, interface, or generic signature even when a simple search for imports does not reveal the full contract meaning.

## 3. When to Use requires vs. requires transitive?

### 3.1. Regular requires

Use **requires** when the current module needs to read a dependent module to implement functionality, yet does not intend to propagate that readability to modules depending on it.

~~~java
module com.example.service {
    requires com.example.audit;
    exports com.example.service.api;
}
~~~

If classes in the implementation of **com.example.service** call **AuditLogger**, the declaration above is appropriate when the **AuditLogger** type does not appear in the service's public API.

Clients only need:

~~~java
module com.example.client {
    requires com.example.service;
}
~~~

Clients do not need to declare an extra **requires com.example.audit** just to use the service API, as long as that API does not expose types from the audit module.

### 3.2. requires transitive

Use **requires transitive** when the current module exposes types belonging to a dependent module and wants clients to read that module through their dependency on the current module.

~~~java
module com.example.api {
    requires transitive com.example.model;
    exports com.example.api;
}
~~~

When a client module declares **requires com.example.api**, the module system also allows the client to read **com.example.model** through the transitive dependency edge.

This enables clients to use the **CustomerId** type appearing in **com.example.api**'s API signatures without declaring a separate dependency just to read that type.

### 3.3. What requires transitive Does Not Do

**requires transitive** does not export all packages of the dependent module. Module B must still export the package containing the type that clients need to use.

For example, if A's public API returns **com.example.model.CustomerId**, module B must export the **com.example.model** package. A must read B; the client must read A and needs readability to B. **requires transitive** on A handles propagating readability, while **exports** on B handles package accessibility.

It also does not turn private implementation classes or internal packages into public APIs. Access remains governed by Java's encapsulation and access rules.

### 3.4. Decision Table

| Situation | Usually Appropriate Declaration | Reason |
|---|---|---|
| Only method bodies or internal classes use type B | **requires B** | B is an implementation dependency |
| Public/protected API of A exposes type B and clients need to use that type | **requires transitive B** | B is a dependency of the API contract |
| A does not expose type B; clients do not need to know B | **requires B** | Avoid propagating unnecessary dependencies |
| A's API intentionally hides B behind A's own interfaces/DTOs | **requires B** is usually sufficient | Clients work only with A's types |

Do not turn every **requires** into **requires transitive** just to avoid a compilation error in one specific client. First determine whether clients genuinely need to read type B because that type belongs to A's public API.

## 4. Workflow for Inspecting True API Dependencies

A practical workflow can follow these steps:

1. **Identify the module descriptor and exported packages.** Note which packages constitute the module's API, rather than equating every package in the artifact with the API.
2. **Review public/protected signatures.** Inspect parameter types, return types, fields, superclasses, interfaces, exceptions, and generic types.
3. **Run jdeps in API-only mode.** Cross-check dependencies emerging from public/protected signatures against the overall dependency list.
4. **Inspect the module descriptor.** Use **jdeps --check** to view the descriptor, dependency analysis results, and the dependency graph after reducing implied readability edges.
5. **Test an independent client.** Create a module declaring only **requires A**, then compile code using A's public API. If the API intentionally exposes type B, the client must be able to read B via A's descriptor or declare B directly according to the chosen design.
6. **Decide dependency scope.** Keep **requires** for implementation details; use **requires transitive** when B is genuinely part of the API contract to propagate to clients.

### 4.1. jdeps --api-only

**jdeps** analyzes dependencies at the class/package/module level from class files, directories, or JARs. The **--api-only** option restricts analysis to dependencies from signatures of public and protected members in public classes. This scope covers field types, parameter types, return types, and checked exception types.

Example with a compiled module:

~~~bash
jdeps --api-only -verbose:class --module-path out --module com.example.api
~~~

Where:

- **--api-only** analyzes only dependencies from public/protected APIs.
- **-verbose:class** displays class-level dependencies to easily identify which type exposes another module.
- **--module-path out** specifies the path containing the modules to analyze and their dependencies.
- **--module com.example.api** selects the root module to inspect.

If you need to view dependencies used outside API signatures as well, run regular analysis mode additionally:

~~~bash
jdeps -verbose:class --module-path out --module com.example.api
~~~

Comparing the two outputs helps distinguish API dependencies from references appearing only in the implementation. API-only results are a signal for review, not an automatic verdict that every listed module must become **requires transitive**.

### 4.2. jdeps --check

Use **--check** to inspect the descriptor and dependency graph of one or more modules:

~~~bash
jdeps --check com.example.api --module-path out
~~~

The output provides:

- Current module descriptor.
- Suggested module descriptor generated by the analysis tool.
- Transitive reduced graph, meaning the graph with readability edges implied by other transitive relationships omitted.

This command is useful for catching descriptors that do not accurately reflect the dependency structure and viewing actual readability edges. However, it does not replace reading API signatures and deciding public boundaries. A technical dependency present in the module graph is not automatically part of the API contract.

## 5. Complete Example: Checking an API That Exposes a Type from Another Module

The example has three modules:

- **com.example.model** provides the **CustomerId** data type.
- **com.example.api** exposes the **CustomerService** interface, whose method signature uses **CustomerId**.
- **com.example.client** depends only on the API yet still needs to use **CustomerId**.

Directory structure:

~~~text
src/
├── com.example.model/
│   ├── module-info.java
│   └── com/example/model/CustomerId.java
├── com.example.api/
│   ├── module-info.java
│   └── com/example/api/CustomerService.java
└── com.example.client/
    ├── module-info.java
    └── com/example/client/Main.java
~~~

### 5.1. Model Module

File **src/com.example.model/module-info.java**:

~~~java
module com.example.model {
    exports com.example.model;
}
~~~

File **src/com.example.model/com/example/model/CustomerId.java**:

~~~java
package com.example.model;

public record CustomerId(String value) { }
~~~

The **com.example.model** package is exported so other modules can use the **CustomerId** type under normal access rules.

### 5.2. API Module

File **src/com.example.api/module-info.java**:

~~~java
module com.example.api {
    requires transitive com.example.model;
    exports com.example.api;
}
~~~

File **src/com.example.api/com/example/api/CustomerService.java**:

~~~java
package com.example.api;

import com.example.model.CustomerId;

public interface CustomerService {
    CustomerId findById(CustomerId id);
}
~~~

This is a true API dependency: **CustomerId** appears in both the parameter type and return type of the public interface. Therefore, the API module declares **requires transitive com.example.model**.

### 5.3. Client Module

File **src/com.example.client/module-info.java**:

~~~java
module com.example.client {
    requires com.example.api;
}
~~~

The client does not need to declare **requires com.example.model** in this example, because **com.example.api** already propagated readability of the model module via **requires transitive**.

File **src/com.example.client/com/example/client/Main.java**:

~~~java
package com.example.client;

import com.example.api.CustomerService;
import com.example.model.CustomerId;

public final class Main {
    public static void main(String[] args) {
        CustomerService service = id -> id;
        CustomerId id = new CustomerId("C-42");
        System.out.println(service.findById(id).value());
    }
}
~~~

The client can reference **CustomerId** even though its module descriptor only requires **com.example.api**. That is the effect of transitive readability.

### 5.4. Compile and Run

Requires JDK 17 or later. Run the commands from the directory containing **src**:

~~~bash
javac -d out --module-source-path src -m com.example.model,com.example.api,com.example.client
java --module-path out -m com.example.client/com.example.client.Main
~~~

Stdout output:

~~~text
C-42
~~~

### 5.5. Analyzing the API with jdeps

Run:

~~~bash
jdeps --api-only -verbose:class --module-path out --module com.example.api
~~~

In the output, the key portion looks like:

~~~text
com.example.api -> com.example.model
   com.example.api.CustomerService -> com.example.model.CustomerId com.example.model
~~~

The dependency line between **CustomerService** and **CustomerId** shows that a type from model appears in the API module's API. This is direct evidence to verify the **requires transitive** declaration.

Next:

~~~bash
jdeps --check com.example.api --module-path out
~~~

Inspect the **Module descriptor**, **Suggested module descriptor**, and **Transitive reduced graph** sections. For this example, the suggested descriptor still shows:

~~~java
requires transitive com.example.model;
~~~

Thus, bytecode analysis, the descriptor, and the client test all agree: model is an API dependency that needs to be propagated.

## 6. Opposite Case: Dependency Used Only in the Implementation

Suppose a service module uses an audit module for logging, yet the public API does not accept, return, or inherit any types from audit.

~~~java
module com.example.service {
    requires com.example.audit;
    exports com.example.service.api;
}
~~~

For example, the public interface uses only the service's own types:

~~~java
package com.example.service.api;

public interface OrderService {
    String findOrderNumber(String orderId);
}
~~~

The implementation class may call **AuditLogger** inside method bodies, yet the client does not need to know that type to call **OrderService**.

In this case:

- **com.example.service** needs **requires com.example.audit** to compile and run the implementation.
- The client only needs **requires com.example.service**.
- Do not add **requires transitive com.example.audit** if there is no other API reason.

If a public method is later changed to return **AuditRecord** or accept **AuditContext**, the audit dependency has become part of the API signature. At that point, re-evaluate the descriptor and client compatibility.

## 7. Tool Limitations and Common Errors

### 7.1. Treating Every Import as an API Dependency

An import may be used only in a private method or inside an implementation body. Inspect actual usage locations and API signatures instead of turning every import into **requires transitive**.

### 7.2. Treating jdeps --api-only as an Automatic Decision

**jdeps --api-only** reports dependencies from public/protected signatures of public classes. The tool does not understand the full API design intent and cannot automatically decide which modules should be exposed as a stable contract.

Cross-check the results with exported packages and the module descriptor. In particular, check dependencies via reflection, string-based class names, resource configuration, or custom dynamic class-loading mechanisms; those relationships do not necessarily appear as ordinary type dependencies in bytecode signatures.

### 7.3. Confusing requires transitive with exports

**requires transitive B** propagates readability of B to clients of A. It does not export B's packages. If the package containing B's type is not exported, clients still cannot use that type via normal access.

### 7.4. Skipping a Verification Client

A descriptor may compile inside the module yet still not fit how clients use the API. Try a minimal client declaring only **requires A**. If the client needs type B from A's API and cannot read B, review the transitive relationship or API design.

### 7.5. Analyzing the Wrong Artifact

Run **jdeps** on the exact output built from the source version and descriptor intended for release. Analyzing an old JAR or un-rebuilt output may produce results that do not reflect the current API.

### 7.6. Propagating Too Many Dependencies

**requires transitive** expands the module graph scope that clients can read and ties clients more tightly to types of the dependent module. If you want to keep a dependency at the implementation level, use **requires** and consider designing the API with interfaces, DTOs, or abstractions belonging to your own module.

## 8. Checklist Before Deciding on requires transitive

- Identify the exact module and exported packages.
- Inspect types of fields, parameters, return values, exceptions, superclasses, interfaces, and generic types in public/protected APIs.
- Distinguish types appearing in API signatures from types used only in implementation bodies.
- Run **jdeps --api-only -verbose:class** on the freshly built artifact.
- Use **jdeps --check** to inspect the descriptor and module graph.
- Ensure the package containing the dependent type is exported by its owning module if clients need normal access.
- Try compiling a client that requires only the API module.
- Use **requires transitive** only when propagating readability accurately reflects the API contract clients need to use.
- Keep regular **requires** for implementation dependencies that do not need external exposure.

Core principle: **let the module descriptor reflect the actual API, not every implementation detail**. Combining signature review, **jdeps --api-only**, **jdeps --check**, and a verification client will help accurately identify which dependencies need to be propagated in JPMS.