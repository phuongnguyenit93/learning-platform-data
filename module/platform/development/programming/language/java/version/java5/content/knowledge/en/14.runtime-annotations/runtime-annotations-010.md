# Separating Declarative Metadata from Business Execution Logic

## 1. Core issue: annotations describe, execution code acts

An annotation is a way to attach structured **metadata** to types, methods, fields, parameters, or other language-supported locations. Since Java 5, annotations have helped programs express facts like "this method requires a permission", "this object needs validation", or "this operation must be logged."

When an annotation is retained at runtime via `@Retention(RetentionPolicy.RUNTIME)`, a program can read it through reflection. However, **the presence of an annotation does not automatically run a business rule**. Dedicated code must find the metadata, interpret its values, decide an action, and actually perform that action.

For example, a method with:

```java
@RequiresRole(Role.ADMIN)
public void approveInvoice(long invoiceId) {
    // Phê duyệt hóa đơn.
}
```

The `@RequiresRole(Role.ADMIN)` line **does not automatically block** someone without the `ADMIN` role from calling `approveInvoice`. For access control, a trusted component must check permissions on every call path that needs protection. If a path bypasses that component, the annotation cannot save the system.

This lesson builds on the annotation foundations of module `JAVA_VERSION_JAVA5`, focusing on principles that remain valid in modern Java: retention, reflection, execution policies, applicability scope, interaction with inheritance/proxies, and testing actual behavior.

After this lesson, you should be able to answer:

1. Whether an annotation is retained until runtime, and where it can be read.
2. What a framework or application code must do to turn metadata into behavior.
3. Why direct calls, self-invocation, or locating the wrong method can bypass annotation-driven logic.
4. When an annotation is purely descriptive versus when there is a trustworthy enforcing component.
5. How to write tests proving a policy **is actually enforced** rather than merely existing in source code.

## 2. Three layers to distinguish

Let us divide a system using runtime annotations into three layers:

| Layer | Question it answers | Example |
| --- | --- | --- |
| **Metadata declaration** | What rule/information is attached to this element? | `@RequiresRole(Role.ADMIN)` |
| **Reading and interpretation** | Is the annotation present, what is its value, and how does the rule map? | `method.getAnnotation(RequiresRole.class)` |
| **Business enforcement** | Should we block, allow, log, validate, or start a transaction? | `if (role != required) throw new SecurityException(...)` |

The first two layers **do not replace** the enforcement layer. This can be illustrated with a processing flow:

```mermaid
flowchart TD
    A["Mã nguồn gắn annotation"] --> B["Compiler lưu metadata theo retention"]
    B --> C["Runtime: thành phần đọc metadata"]
    C --> D{"Có cơ chế diễn giải và áp dụng?"}
    D -->|Có| E["Thực thi kiểm tra/transaction/logging/validation"]
    D -->|Không| F["Chỉ là metadata; hành vi nghiệp vụ không thay đổi"]
    E --> G["Phương thức nghiệp vụ được gọi theo chính sách"]
```

This is a logical model, not an implication that all frameworks use the same mechanism. The processing component may be an interceptor, proxy, filter, invoker, reflection code, compile-time generated code, or a direct check inside the method.

**Point for caution:** an annotation named `@RequiresRole` or `@Validated` holds no special privilege in the Java language. An annotation's name creates no automatic effect; the enforcement mechanism must be designed and tested.

## 3. `@Retention` determines readability, not behavior

Every annotation type has a retention policy:

| Policy | Present in source code | Present in `.class` file | Readable by standard runtime reflection? |
| --- | --- | --- | --- |
| `RetentionPolicy.SOURCE` | Yes | Not retained | No |
| `RetentionPolicy.CLASS` | Yes | Yes | No |
| `RetentionPolicy.RUNTIME` | Yes | Yes | Yes, at appropriate reflection locations |

If `@Retention` is omitted, the default is `CLASS`.

Example of an annotation for runtime checks:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface RequiresRole {
    Role value();
}

enum Role {
    USER, ADMIN
}
```

`@Target(ElementType.METHOD)` restricts placement to **method declarations**. `@Retention(RUNTIME)` allows reflection to find the metadata on methods. Both are language/metadata-level contracts; no line above automatically reads caller identity or compares permissions.

### 3.1. What does changing retention affect?

With an annotation defined as follows:

```java
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;

@Retention(RetentionPolicy.CLASS)
@interface InternalHint {
}
```

If `@InternalHint` is placed on a class, this snippet cannot find it via standard runtime reflection:

```java
@InternalHint
class Handler {
}

System.out.println(
    Handler.class.isAnnotationPresent(InternalHint.class)
); // false
```

That **does not mean the metadata is absent from the class file**: `CLASS` allows bytecode-reading tools to process the metadata, yet it is not exposed via standard runtime reflection APIs by contract.

Conversely, `RUNTIME` only lets APIs read it; it does not mean the JVM automatically writes logs, measures timings, checks permissions, or starts transactions.

### 3.2. Compiler-known annotations vs. runtime-unknown ones

`@Override` is used by the compiler to verify override relationships; normal programs do not need to look it up via reflection. `@SuppressWarnings` also primarily controls compiler warning emission. Custom runtime annotations defined by an application have a different contract: there must be a **metadata consumer**.

Therefore, avoid picking `RUNTIME` for every annotation "just to be safe." Choose retention according to **the stage that actually consumes the metadata** and consider compatibility when modifying public annotations.

## 4. Complete example: reading policy and enforcing at a call site

The example below clearly separates metadata and execution code. It can be saved as `RuntimeAnnotationBoundaryDemo.java`:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.Method;
import java.util.Objects;

enum Role {
    USER, ADMIN
}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface RequiresRole {
    Role value();
}

final class InvoiceService {
    @RequiresRole(Role.ADMIN)
    public void approve(long invoiceId) {
        System.out.println("Approved invoice " + invoiceId);
    }
}

public final class RuntimeAnnotationBoundaryDemo {
    // Một điểm gọi do ứng dụng kiểm soát.
    static void approveThroughGuard(
            InvoiceService service, Role actorRole, long invoiceId)
            throws NoSuchMethodException {

        Objects.requireNonNull(service, "service");
        Objects.requireNonNull(actorRole, "actorRole");

        Method method = InvoiceService.class.getMethod(
                "approve", long.class);

        // Bước 1: đọc siêu dữ liệu.
        RequiresRole requirement =
                method.getAnnotation(RequiresRole.class);

        // Bước 2: diễn giải hợp đồng. Ở điểm gọi bắt buộc có chính sách,
        // thiếu annotation là lỗi cấu hình, không mặc định cho phép.
        if (requirement == null) {
            throw new IllegalStateException("Missing role policy");
        }

        // Bước 3: thực thi quyết định truy cập.
        if (actorRole != requirement.value()) {
            throw new SecurityException("Access denied");
        }

        // Bước 4: chỉ gọi nghiệp vụ sau khi qua kiểm tra.
        service.approve(invoiceId);
    }

    public static void main(String[] args)
            throws NoSuchMethodException {

        InvoiceService service = new InvoiceService();

        try {
            approveThroughGuard(service, Role.USER, 101L);
        } catch (SecurityException rejected) {
            System.out.println(rejected.getMessage());
        }

        approveThroughGuard(service, Role.ADMIN, 102L);

        // service.approve(103L);
        // Nếu gọi trực tiếp như trên, annotation không tự kiểm tra quyền.
    }
}
```

Expected output:

```text
Access denied
Approved invoice 102
```

In this example, the `RequiresRole` object only holds the value `Role.ADMIN`. The denial decision comes from `throw new SecurityException(...)` inside `approveThroughGuard`. If you remove the check block while keeping the annotation, no permission enforcement remains on this call path.

**Limitation of the example:** this demonstrates the mechanism, not a production security model. `InvoiceService.approve(...)` can still be called directly by other code. In a real system, every path capable of modifying sensitive data must go through a protected control point, or the service must enforce permissions itself based on a trusted security context. Never accept `actorRole` as an arbitrary client-supplied string or enum and treat it as proof of identity; roles must derive from trusted authentication and authorization.

### 4.1. Designing business enforcement directly inside the service

If you cannot guarantee every caller goes through a guard, place the check inside the service or a mandatory business-layer mechanism:

```java
final class ProtectedInvoiceService {
    void approve(long invoiceId, Role authenticatedRole) {
        // authenticatedRole phải có nguồn từ ngữ cảnh xác thực tin cậy.
        if (authenticatedRole != Role.ADMIN) {
            throw new SecurityException("Access denied");
        }
        System.out.println("Approved invoice " + invoiceId);
    }
}
```

Here the **checking logic resides in execution code**, operating whether an annotation is present or not. When combining annotations with interceptors/frameworks, still ensure every call path is subject to the same policy.

## 5. What does reflection read and what does it not read?

APIs in `java.lang.reflect` and `java.lang.reflect.AnnotatedElement` support locating metadata on classes, methods, fields, constructors, parameters, and corresponding reflective elements.

Commonly used methods:

| API | Purpose | Points to note |
| --- | --- | --- |
| `element.isAnnotationPresent(A.class)` | Checks presence per reflection contract | Does not execute annotation behavior |
| `element.getAnnotation(A.class)` | Retrieves an annotation of type `A` or `null` | Requires `RUNTIME` retention and exact element |
| `element.getDeclaredAnnotation(A.class)` | Considers only annotations directly declared on the element | Differs when a class has inherited annotations |
| `element.getAnnotations()` | Retrieves annotations visible per contract | Not synonymous with "every annotation in source code" |
| `element.getAnnotationsByType(A.class)` | Retrieves annotations of type `A`, including repeatable support | Appropriate when annotations can repeat |
| `method.getParameterAnnotations()` | Retrieves annotations attached to each parameter declaration | Does not replace `TYPE_USE` metadata |
| `field.getAnnotatedType()` | Accesses metadata on a field's type | Used for `TYPE_USE` annotations |

Example reading a runtime annotation from a method:

```java
Method m = InvoiceService.class.getMethod("approve", long.class);

System.out.println(
    m.isAnnotationPresent(RequiresRole.class)
); // true

RequiresRole policy = m.getAnnotation(RequiresRole.class);
System.out.println(policy.value()); // ADMIN
```

The output matches the class and method annotated in Section 4. However, obtaining `policy.value()` is not an access-granting decision. It is merely **input data** for the program's decision.

### 5.1. `getAnnotation()` returning `null` does not always mean "no rule required"

Several causes can prevent finding an annotation:

- The annotation type lacks `RUNTIME` retention.
- Querying the wrong element, e.g., searching on the **class** instead of the **method**.
- The annotation is on an **interface method**, while searching on the implementation method.
- The method was overridden without reattaching the annotation.
- The framework uses a proxy class or bridge method different from the method you queried.
- The annotation is repeatable and needs `getAnnotationsByType`.

When a rule is mandatory, **never automatically treat "metadata not read" as "allowed."** Have a clear contract: is missing metadata a configuration error, or does the method genuinely require no policy?

### 5.2. Type metadata and declaration metadata are two different places

`@Target(ElementType.TYPE_USE)` allows placing annotations on **type-use locations**, such as generic type arguments or return types. It does not automatically turn metadata into an annotation attached to a `Field` in the declaration sense.

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE_USE)
@interface ReviewedType {
}

class ProductRow {
    java.util.List<@ReviewedType String> labels;
}
```

To read `@ReviewedType` on the `String` type element, you must go through `AnnotatedType` and an appropriate subtype like `AnnotatedParameterizedType`; you cannot deduce that `getAnnotation(ReviewedType.class)` called on `Field labels` will return that annotation.

Type-use annotations are commonly used by type checkers or metadata libraries. Their presence does not cause the JVM to automatically check nullability or validation when accessing data.

## 6. Inheritance and overriding: annotations do not propagate in every way

A common source of bugs is assuming every annotation on a superclass or interface method automatically appears on subclasses when using reflection.

### 6.1. `@Inherited` has its own narrow scope

`@Inherited` assists certain **class-level** annotation lookups through superclasses. It does not make annotations inherited from interfaces and does not apply that mechanism to annotations attached to methods.

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Inherited;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface Region {
    String value();
}

@Region("apac")
class BaseApi {
}

class ChildApi extends BaseApi {
}
```

```java
System.out.println(
    ChildApi.class.getAnnotation(Region.class).value()
); // apac

System.out.println(
    ChildApi.class.getDeclaredAnnotation(Region.class)
); // null: ChildApi không khai báo trực tiếp.
```

If the superclass is replaced by an annotated interface, `@Inherited` does not automatically cause that annotation to appear on implementing classes under standard reflection contracts. Frameworks may define custom rules to search interfaces.

### 6.2. Method annotations do not automatically "override along" with methods

```java
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;

@Retention(RetentionPolicy.RUNTIME)
@interface Audited {
}

class ParentHandler {
    @Audited
    public void handle() {
    }
}

class ChildHandler extends ParentHandler {
    @Override
    public void handle() {
    }
}
```

```java
java.lang.reflect.Method childMethod =
        ChildHandler.class.getMethod("handle");

System.out.println(childMethod.isAnnotationPresent(Audited.class));
// false: method override không được gắn @Audited.
```

A custom metadata scanner must define its policy: recognize only annotations attached directly on the executing method, or search for annotations on corresponding methods in superclasses/interfaces? **Standard reflection does not automatically enforce a general method-annotation inheritance rule.**

When annotations serve mandatory policies, method-lookup and inheritance rules must be tested explicitly. Relying on "the framework will probably find it" easily creates execution paths with the wrong policy.

## 7. Proxies, interceptors, and call paths that bypass annotation handling

Many frameworks turn annotations into behavior by wrapping calls:

```text
Caller
  -> Proxy / Interceptor
      -> Đọc hoặc tra metadata đã lưu
      -> Áp dụng chính sách (validate, transaction, authorization...)
      -> Gọi phương thức thật
```

For example, one framework might read `@Transactional` and open a transaction before invoking a method; another might use `@Cacheable` to query a cache. These annotations are not Java language execution keywords; their effect comes from **the framework-provided component** and enabled configuration.

Points to verify in each framework:

- **Which calls pass through the proxy/interceptor?** Direct calls to the raw target object can bypass it.
- **Self-invocation:** in common proxy mechanisms, one method calling another via `this` can bypass the interceptor. Bytecode weaving or other implementations may behave differently.
- **Method visibility and method kind:** public/private/final/static methods may be handled differently depending on proxy technology and framework.
- **Where is the annotation read?** Interface, implementation, superclass, or specific method?
- **When is it read?** At bean startup, first call, or every call? Is metadata cached?
- **Scope of effect:** only framework-managed objects, or also objects created with `new`?

Do not infer from names like `@Transactional`, `@Validated`, or `@Cacheable` that every method bearing them automatically gets the desired behavior. Check **the exact framework version's documentation and configuration**, along with tests at actual entry boundaries.

## 8. Annotations do not replace validation logic and business invariants

Some rules belong in business code or the domain model rather than only as metadata, especially:

1. **Data invariants:** non-negative amounts, inventory cannot be over-deducted, valid state transitions.
2. **Critical authorization:** requiring authentication and permission checks at every entry point to sensitive data.
3. **Transaction integrity:** updates that must execute atomically within proper transaction boundaries.
4. **Runtime-state conditions:** policies varying by object, timestamp, tenant, configuration, or user.
5. **Rules needing direct testing:** input/output results and exceptions verifiable without depending on an obscurely configured metadata scanner.

Example of a mandatory data rule:

```java
public final class TransferService {
    public void transfer(long amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }

        // Thực thi giao dịch qua cơ chế giao dịch đáng tin cậy.
    }
}
```

You can add annotations so a framework handles input validation or generates documentation, yet **core checks in the business layer must still be guaranteed** when call paths do not pass through the framework.

Also avoid putting per-request dynamic data into annotation values, because annotation elements normally require values valid **at compile time**. Annotations describe static rules; the execution component combines metadata with runtime state.

## 9. A practical model: annotations to describe, policy engine to decide

Suppose there are multiple operation types:

```java
enum Operation {
    CREATE, APPROVE, CANCEL
}
```

A system can use an annotation strictly to **attach identifying metadata** to handlers:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface HandlesOperation {
    Operation value();
}
```

```java
final class OrderHandler {
    @HandlesOperation(Operation.APPROVE)
    public void approve(long orderId) {
        System.out.println("Approved " + orderId);
    }
}
```

To build a complete mechanism, separate steps are required:

| Step | Work of the processing component | Example errors to detect |
| --- | --- | --- |
| Discovery | Select the right classes/methods with annotations according to declaration scope | Scanning interface method by mistake and missing implementation |
| Configuration check | Verify metadata is non-duplicate, non-missing, and non-conflicting | Two handlers both declaring handling for `APPROVE` |
| Registration | Build mapping table operation → handler | No handler for a required operation |
| Data validation | Verify caller, input, and business state | Forged data, invalid `orderId` |
| Policy enforcement | Check permissions and domain rules | Calling handler when state does not permit it |
| Execution | Invoke exact method within proper boundary | Calling wrong method or skipping transaction |
| Observability & testing | Log, record metrics, and confirm success/failure paths | "Annotation present" yet real requests never pass through engine |

`@HandlesOperation` itself only assists the **description** step. An explicit registry can replace annotation scanning when the system is small, needs easily traceable control flow, or requires compile-time correctness checks.

For high-assurance operations, **fail closed** when mandatory policy metadata is missing or invalid. "Annotation not found" must never silently turn into "no check needed" unless that is genuinely an explicit, reviewed contract.

## 10. Reflection error handling and lookup performance

When using reflection, failure conditions go beyond "whether the annotation is present":

- `getMethod(...)` throws `NoSuchMethodException` if name/signature does not match.
- `getAnnotation(...)` can return `null` if the annotation is not present per reflection rules.
- If runtime metadata references an unavailable type, reading annotation elements can throw type-related or version-related exceptions.
- When accessing non-public members or operating across modules, Java Platform Module System access rules still apply. Runtime retention **grants no extra access permissions**.
- If reflection invokes a method directly via `Method.invoke`, errors from the method are wrapped per `InvocationTargetException`; distinguish business execution errors from metadata lookup errors.

In frameworks that scan many classes, metadata can be read at startup and stored in a validated registry/descriptor. When caching:

- Keys must accurately identify the `Method`, `Class`, class loader, or relevant scope.
- Avoid holding references to old class loaders if the application supports reloading.
- If sharing the cache across threads, use thread-safe structures and safe publication.
- Never cache **per-caller authorization decisions** as if they were static method metadata. `@RequiresRole(ADMIN)` metadata may be constant, yet each caller's actual role must be checked on each relevant request.

Optimizing metadata lookup is never more important than the correctness of policy enforcement points. Only optimize after identifying what actually takes time.

## 11. Repeatable and positional annotations: choosing the right reflection API

### 11.1. Repeatable annotations

Modern Java supports `@Repeatable`:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Repeatable;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@Repeatable(Labels.class)
@interface Label {
    String value();
}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface Labels {
    Label[] value();
}

@Label("api")
@Label("internal")
class Endpoint {
}
```

```java
Label[] tags = Endpoint.class.getAnnotationsByType(Label.class);
System.out.println(tags.length); // 2
```

If your tool only checks `getAnnotation(Label.class)`, it may fail to collect the repeated metadata set properly. Use `getAnnotationsByType` for rules needing multiple annotations of the same type, then define policy-merging logic per contract.

### 11.2. Annotations placed on type-use locations

`TYPE_USE` metadata appears on type usages, not necessarily as annotations on field/method declarations:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE_USE)
@interface Reviewed {
}

class Ticket {
    java.util.List<@Reviewed String> tags;
}
```

To read the annotation on `String` inside `List<String>`, you must traverse via `AnnotatedType`/`AnnotatedParameterizedType` at the exact position. Calling `Ticket.class.getDeclaredField("tags").getAnnotation(Reviewed.class)` is not equivalent to reading the annotation on the type argument.

This also illustrates a general principle: **metadata has a precise position in the type model**. A framework that only scans class-level or method-level annotations does not inherently understand every type-use annotation.

## 12. Testing enforcement mechanisms, not only metadata

A test like the following only proves the annotation is present:

```java
Method method = InvoiceService.class.getMethod("approve", long.class);

if (!method.isAnnotationPresent(RequiresRole.class)) {
    throw new AssertionError("Missing annotation");
}
```

It **does not** prove an unauthorized user will be blocked. When rules relate to authorization, validation, transactions, or logging, behavior must also be tested:

| Test group | Question to verify |
| --- | --- |
| Metadata | Does the annotation have the right retention, right value, and right placement? |
| Routing | Do calls from real entry points pass through the policy-processing component? |
| Allowed cases | Do valid users/contexts execute correctly? |
| Denied cases | Are invalid users/contexts stopped **before** side effects occur? |
| Missing configuration | If a mandatory annotation is absent, does the system report an error or fail closed? |
| Secondary call paths | Do internal calls, schedulers, message consumers, and test utilities go through the same policy? |
| Inherited/proxy methods | Is metadata found properly on the executing method/class? |
| Concurrency and transactions | Is the policy enforced consistently under errors or concurrent requests? |

In the `approveThroughGuard` example, minimal required tests are:

1. Role `USER` is rejected; the service does not print `Approved ...`.
2. Role `ADMIN` is permitted.
3. Missing `@RequiresRole` where policy is mandatory triggers a configuration error.
4. A direct call to `InvoiceService.approve` **can bypass** the illustrative guard; production design must eliminate or control this path.

That is why tests that only scan annotations with reflection easily create a **false sense of protection** while real execution paths do not enforce the policy.

## 13. Common misconceptions and fixes

| Misconception | Reality / how to handle |
| --- | --- |
| "Having `@Retention(RUNTIME)` means the rule runs automatically." | Retention only determines whether metadata can be read via reflection. |
| "A method marked `@RequiresRole` automatically denies unauthorized callers." | There must be a guard/interceptor/service checking permissions covering every call path. |
| "Using `getAnnotation` and finding metadata means security testing is done." | Allow/deny behavior must be tested at entry points. |
| "Annotation not found means no check is needed." | If policy is mandatory, missing annotations must be detected via fail-closed behavior. |
| "`@Inherited` applies to both methods and interfaces." | `@Inherited` has specific rules on classes through superclasses. |
| "Annotations on interface methods always appear on implementation methods." | Standard reflection does not automatically apply that inheritance rule; frameworks may search via custom policies. |
| "Framework proxies definitely intercept calls through `this`." | Several proxy mechanisms skip self-invocation; verify the actual technology. |
| "Annotation holds role codes, so role values from clients can be trusted." | Caller identity and roles must come from trusted authentication mechanisms. |
| "`TYPE_USE` annotations are found via `Field.getAnnotation`." | Read the proper `AnnotatedType` and corresponding type component. |
| "Repeatable annotations are all read via `getAnnotation`." | Use `getAnnotationsByType` when collecting all repeated annotations. |
| "Changing retention to runtime is enough for annotation processors or bytecode tools." | Choose retention/consumer by stage; processing metadata remains the tool's responsibility. |
| "Use annotations to store per-request mutable state." | Annotation values are static metadata; runtime state belongs in logic/config/runtime context. |

## 14. Applied exercises

### Exercise 1. Distinguishing metadata from policy

Given:

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface Verified {
}

class PaymentService {
    @Verified
    void send(long amount) {
        System.out.println("Sent " + amount);
    }
}
```

Questions:

1. Will calling `new PaymentService().send(-10)` be automatically prevented by Java?
2. Can reflection find `@Verified` at runtime?
3. What must change to guarantee `amount > 0` across all call paths?

**Answer:** (1) No; the code still prints output. (2) Yes, if querying the exact `Method` and using `RUNTIME` retention. (3) Put the check inside the method or at every mandatory execution point, accompanied by tests across call paths. An annotation name does not create a check condition.

### Exercise 2. Annotations on interfaces

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface Trace {
}

interface Processor {
    @Trace
    void run();
}

class ProcessorImpl implements Processor {
    @Override
    public void run() {
    }
}
```

Ask:

- What does `Processor.class.getMethod("run").isAnnotationPresent(Trace.class)` return?
- What does `ProcessorImpl.class.getMethod("run").isAnnotationPresent(Trace.class)` return?

**Answer:** The first returns `true` because the annotation is directly attached to the interface method; the second returns `false` because method annotations are not automatically inherited onto implementation methods. A scanner/framework wishing to merge info from interfaces must implement its own lookup policy.

### Exercise 3. Reflection finds it, yet the mechanism is bypassed

A controller calls a service through a proxy that enforces `@RequiresRole`; another scheduler instantiates `new InvoiceService()` and calls `approve` directly. Why is the annotation insufficient to protect the scheduler?

**Answer:** The proxy/controller is where permission-checking code executes, whereas the scheduler calls a different object and does not pass through that component. Put checks at a shared mandatory boundary, protect every update path, or explicitly separate trusted system task paths with clear contracts. Simply attaching an annotation to a method does not ensure all call paths are intercepted.

### Exercise 4. Choosing appropriate retention

A system has two annotations:

- `@GenerateMapper` is read only by an annotation processor at compile time.
- `@RuntimeRoute` is read by a router via reflection at application startup.

**Answer:** `@GenerateMapper` can use `SOURCE` if needed only during source processing; `@RuntimeRoute` needs `RUNTIME` so reflection can read it. Both still require dedicated processing components; retention does not replace code generation or request routing.

## 15. Design and review checklist

Before introducing a runtime annotation into business flows, answer the following questions:

1. **Metadata meaning:** Which policy does the annotation describe, and are elements and default values clear?
2. **Placement and retention:** Do `@Target` and `@Retention` match how it is processed?
3. **Consumer:** Which component reads the annotation, when, and via which API?
4. **Enforcement point:** What logic actually blocks or transforms behavior, and does it run before side effects?
5. **Call-path coverage:** Do HTTP, batch, schedulers, message consumers, internal calls, and test utilities follow the same rule?
6. **Missing annotation:** When a policy is mandatory, does the system fail closed or could it fall into default-allow?
7. **Lookup rules:** Are there inheritance, overrides, interfaces, proxies, bridge methods, or repeatable annotations?
8. **Runtime context:** How are caller, tenant, roles, transactions, and business data verified from trusted sources?
9. **Testing:** Are there tests for allow, deny, configuration error, and bypass call paths?
10. **Operations:** Are there suitable logs/metrics to detect unenforced policies or misconfigurations?

For maintainable code, treat annotations as **a metadata contract interpreted deliberately**, not "magic" that causes Java to change behavior on its own. When the processing mechanism is sufficiently clear, annotations reduce configuration duplication and keep rules consistent; without that mechanism, they are merely attached information.

## 16. References

- [Java Language Specification `9.6 — Annotation Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.6): annotation type syntax, meta-annotations, and value rules.
- [Java Language Specification `9.7 — Annotations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.7): usage locations and annotation semantics.
- [Java SE 25 API — `Retention`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/Retention.html): retention policy of an annotation type.
- [Java SE 25 API — `Inherited`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/Inherited.html): class-level annotation inheritance rules.
- [Java SE 25 API — `AnnotatedElement`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AnnotatedElement.html): contracts of `getAnnotation`, `getDeclaredAnnotation`, and `getAnnotationsByType`.
- [Java SE 25 API — `Method`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Method.html): reflection on methods and `invoke` calls.

**Key takeaway:** Runtime annotations help **read metadata**, while enforcing business rules is the responsibility of **the processing component on actual call paths**. Verify exactly where metadata is stored, establish enforcement points, design configuration errors to fail safely, and test both behavior and potential bypasses.
