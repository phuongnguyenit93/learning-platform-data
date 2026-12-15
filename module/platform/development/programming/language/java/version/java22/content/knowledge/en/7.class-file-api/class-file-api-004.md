# Exploring `FieldModel`, `MethodModel`, `CodeModel`, and Class-File Attributes

The Class-File API provides a structured model for reading information in `.class` files. When analyzing a class, we often need to know what fields the class has, what descriptors and access flags each method has, what instructions a method body consists of, and where metadata such as generic signatures, annotations, exception declarations, or debug information are stored.

The API organizes data into models and elements. `ClassModel` is the root model; `FieldModel` and `MethodModel` describe class members; `CodeModel` describes the bytecode part of a method. These models also provide access to the attributes attached to the corresponding structures. This article focuses on how to read and traverse those components using the official Class-File API from JDK 24 onward.

## 1. API version to use

The Class-File API was introduced across three milestones:

| JDK | JEP | Status |
| --- | --- | --- |
| JDK 22 | [JEP 457](https://openjdk.org/jeps/457) | First preview. |
| JDK 23 | [JEP 466](https://openjdk.org/jeps/466) | Second preview. |
| JDK 24 | [JEP 484](https://openjdk.org/jeps/484) | Official API. |

The examples in this article use the `java.lang.classfile` package of the final API. `--enable-preview` is not required, and names or signatures from earlier preview releases are not used. The API belongs to the `java.base` module, so no external dependencies need to be added.

## 2. The model tree of a class file

The Class-File API represents a class file as a hierarchical structure. It can be visualized as follows:

```text
ClassModel
|-- class attributes
|-- FieldModel
|   |-- field metadata
|   `-- field attributes
|-- MethodModel
|   |-- method metadata
|   |-- method attributes
|   `-- CodeModel (if the method has a body)
|       |-- instructions
|       |-- pseudo-instructions
|       |-- exception handlers
|       `-- code attributes
`-- other class elements
```

Each model provides two ways to access data:

- **Random access:** use accessors such as `ClassModel.fields()`, `ClassModel.methods()`, `MethodModel.code()`, or `AttributedElement.attributes()` to retrieve the exact part to analyze.
- **Element traversal:** iterate over the model's elements using `for-each`, `iterator()`, or `elementStream()`. A model such as `FieldModel` is also an element of `ClassModel`, and `CodeModel` is also an element of `MethodModel`.

Models are immutable and are parsed lazily. This allows tools to deeply read only the parts they actually access. For example, merely listing method names does not require decoding all instructions of every method.

## 3. Reading `ClassModel`

`ClassModel` is the starting point for analyzing a class file. You can create a model from a byte array or a path:

```java
import java.io.IOException;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.nio.file.Path;

public class ReadClassModel {
    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: ReadClassModel <class-file>");
        }

        ClassFile classFile = ClassFile.of();
        ClassModel model = classFile.parse(Path.of(args[0]));

        System.out.println("Class: " + model.thisClass());
        System.out.println("Major version: " + model.majorVersion());
        System.out.println("Fields: " + model.fields().size());
        System.out.println("Methods: " + model.methods().size());

        model.fields().forEach(field ->
                System.out.println("Field: " + field.fieldName().stringValue()));

        model.methods().forEach(method ->
                System.out.println("Method: " + method.methodName().stringValue()));
    }
}
```

`ClassModel` also provides information such as superclass, interfaces, access flags, constant pool, and class attributes. When you need to analyze dependencies or metadata more deeply, start from this model as the root and descend to the corresponding fields, methods, and code.

## 4. Exploring `FieldModel`

`FieldModel` describes a field declared in the class file. Key accessors include:

| Accessor | Information |
| --- | --- |
| `fieldName()` | Field name as a `Utf8Entry`. |
| `fieldType()` | Field descriptor in the class file, also a `Utf8Entry`. |
| `fieldTypeSymbol()` | Field type as a `ClassDesc`. |
| `flags()` | Access flags and property flags of the field. |
| `attributes()` | Attributes attached to the field. |
| `elementStream()` | Stream of `FieldElement`s that make up the model. |

Example reading the name, descriptor, and type representation of each field:

```java
for (FieldModel field : model.fields()) {
    System.out.println("Name: " + field.fieldName().stringValue());
    System.out.println("Descriptor: " + field.fieldType().stringValue());
    System.out.println("Type symbol: "
            + field.fieldTypeSymbol().descriptorString());
    System.out.println("Flags: " + field.flags());
}
```

A descriptor is a type representation in JVM format. Some examples:

| Java Type | Field descriptor |
| --- | --- |
| `int` | `I` |
| `long` | `J` |
| `String` | `Ljava/lang/String;` |
| `int[]` | `[I` |
| `List<String>` after type erasure | `Ljava/util/List;` |

For a generic field such as `List<String> names`, the descriptor only reflects the erased type (`List`). If the class file has a `Signature` attribute, the generic information is stored separately and can be read via `SignatureAttribute`.

### Example reading field attributes

A field can carry attributes such as `ConstantValue`, `Signature`, `Deprecated`, `Synthetic`, or annotations. You can iterate through the attribute list and handle specific types:

```java
import java.lang.classfile.Attribute;
import java.lang.classfile.FieldModel;
import java.lang.classfile.attribute.ConstantValueAttribute;
import java.lang.classfile.attribute.SignatureAttribute;

for (FieldModel field : model.fields()) {
    System.out.println("Field: " + field.fieldName().stringValue());

    for (Attribute<?> attribute : field.attributes()) {
        System.out.println("  Attribute: "
                + attribute.attributeName().stringValue());

        if (attribute instanceof SignatureAttribute signature) {
            System.out.println("  Generic signature: "
                    + signature.signature().stringValue());
        } else if (attribute instanceof ConstantValueAttribute constant) {
            System.out.println("  Constant pool value: " + constant.constant());
        }
    }
}
```

`ConstantValueAttribute` typically appears on `static final` fields whose constant value is representable in the class file. Not every field initialization value is stored as this attribute; assignments performed in constructors or static initializers reside in the bytecode of the corresponding method.

## 5. Exploring `MethodModel`

`MethodModel` describes a method or constructor. It is also a `CompoundElement`, so you can access metadata via accessors or traverse its `MethodElement`s.

| Accessor | Information |
| --- | --- |
| `methodName()` | Method name as a `Utf8Entry`. Constructors are typically named `<init>`; static initializers are named `<clinit>`. |
| `methodType()` | Method descriptor as a `Utf8Entry`. |
| `methodTypeSymbol()` | Method type as a `MethodTypeDesc`. |
| `flags()` | Access flags of the method. |
| `code()` | `Optional<CodeModel>` containing the method body if present. |
| `attributes()` | Attributes attached to the method. |
| `elementStream()` | Stream of `MethodElement`s that make up the method. |

Example reading method information:

```java
for (MethodModel method : model.methods()) {
    System.out.println("Method: " + method.methodName().stringValue());
    System.out.println("Descriptor: " + method.methodType().stringValue());
    System.out.println("Method type: "
            + method.methodTypeSymbol().descriptorString());
    System.out.println("Flags: " + method.flags());

    System.out.println("Has code: " + method.code().isPresent());
}
```

A method descriptor contains parameter types and the return type. For example, the Java method `int sum(int a, int b)` has the descriptor `(II)I`; the method `void print(String text)` has the descriptor `(Ljava/lang/String;)V`.

`methodTypeSymbol()` is useful when you want to work with the method type in symbolic form instead of manually parsing the descriptor string. If you need generic information such as `List<String>`, also inspect `SignatureAttribute`; the method descriptor only contains erased types.

### Why does `code()` return `Optional`?

Not every method has a bytecode body. Abstract and native methods typically do not have a `Code` attribute, so `MethodModel.code()` can be `Optional.empty()`.

```java
for (MethodModel method : model.methods()) {
    method.code().ifPresent(code -> {
        System.out.println(method.methodName().stringValue()
                + " has " + code.exceptionHandlers().size()
                + " exception handlers");
    });
}
```

Do not assume every method has a `CodeModel`. Check the `Optional` before traversing instructions.

### Common method attributes

| Attribute | Meaning |
| --- | --- |
| `Code` | Bytecode body of the method; accessed via `MethodModel.code()`. |
| `Exceptions` | List of checked exceptions declared in `throws`. |
| `MethodParameters` | Names and flags of method parameters if metadata is present. |
| `Signature` | Generic signature of the method or constructor. |
| `AnnotationDefault` | Default value of an annotation element. |
| Runtime annotations | Annotations retained in the class file at runtime or class level. |

Example reading `Exceptions` and `Signature`:

```java
import java.lang.classfile.Attribute;
import java.lang.classfile.MethodModel;
import java.lang.classfile.attribute.ExceptionsAttribute;
import java.lang.classfile.attribute.SignatureAttribute;

for (MethodModel method : model.methods()) {
    System.out.println("Method: " + method.methodName().stringValue());

    for (Attribute<?> attribute : method.attributes()) {
        if (attribute instanceof ExceptionsAttribute exceptions) {
            System.out.println("  Declared exceptions: "
                    + exceptions.exceptions());
        } else if (attribute instanceof SignatureAttribute signature) {
            System.out.println("  Generic signature: "
                    + signature.signature().stringValue());
        }
    }
}
```

`ExceptionsAttribute` reflects the list of exceptions declared in the class file. It does not list every exception a method might throw at runtime; a method can throw unchecked exceptions without declaring them in `throws`.

## 6. Exploring `CodeModel`

`CodeModel` describes the body of a method, namely the `Code` attribute structure in the class file. This model is obtained from `MethodModel.code()` or when traversing the member elements of a method.

Unlike lists of fields or methods, **the order of elements in `CodeModel` is significant**. Instructions, branch targets, and certain metadata are ordered by relative position in the code. When analyzing or transforming code, you must preserve this order.

`CodeModel` provides:

- `CodeElement`s via iterator, `forEach()`, or `elementStream()`.
- The exception handler table via `exceptionHandlers()`.
- Attributes and metadata related to the method body via `attributes()` and modeled elements.
- Relationship to the parent method via `parent()` if the model knows its enclosing method.

### Instructions and pseudo-instructions

`CodeElement`s are generally divided into two groups:

| Group | Role | Examples |
| --- | --- | --- |
| `Instruction` | Bytecode instruction executed on the JVM. | `InvokeInstruction`, `FieldInstruction`, `LoadInstruction`, `ReturnInstruction`, `BranchInstruction`. |
| `PseudoInstruction` | Metadata attached to a position in code, not a normal executable opcode. | `LabelTarget`, `LineNumber`, `LocalVariable`, `LocalVariableType`, `ExceptionCatch`. |

Example traversing method calls, field accesses, and source line numbers:

```java
import java.lang.classfile.CodeElement;
import java.lang.classfile.CodeModel;
import java.lang.classfile.instruction.FieldInstruction;
import java.lang.classfile.instruction.InvokeInstruction;
import java.lang.classfile.instruction.LineNumber;

for (MethodModel method : model.methods()) {
    method.code().ifPresent(code -> {
        System.out.println("Code of " + method.methodName().stringValue());

        for (CodeElement element : code) {
            if (element instanceof InvokeInstruction invocation) {
                System.out.println("  invokes owner: "
                        + invocation.owner().asSymbol());
            } else if (element instanceof FieldInstruction access) {
                System.out.println("  accesses owner: "
                        + access.owner().asSymbol());
            } else if (element instanceof LineNumber lineNumber) {
                System.out.println("  source line: " + lineNumber.line());
            }
        }
    });
}
```

`InvokeInstruction` describes standard method call instructions; `invokedynamic` has its own model, `InvokeDynamicInstruction`. `FieldInstruction` describes instructions that read or write fields. Instruction models provide the owner and corresponding constant pool information, helping tools analyze dependencies without manually decoding byte arrays.

### Exception handlers

`CodeModel.exceptionHandlers()` returns the method's exception handler table. This information represents `try/catch` regions in bytecode:

```java
for (MethodModel method : model.methods()) {
    method.code().ifPresent(code -> {
        code.exceptionHandlers().forEach(handler ->
                System.out.println(method.methodName().stringValue()
                        + " handler: " + handler));
    });
}
```

Exception handlers also appear as `ExceptionCatch` pseudo-instructions in the sequential view of `CodeModel`. Use the `exceptionHandlers()` accessor when you only need the handler table; traverse elements when you need to understand relative positions between handlers, labels, and instructions.

## 7. Debug metadata and CodeModel traversal options

The compiler can write debug information into the class file, such as:

- `LineNumberTable`: maps bytecode positions to source line numbers.
- `LocalVariableTable`: names, types, and live ranges of local variables.
- `LocalVariableTypeTable`: generic signatures of local variables.
- Labels and branch targets used to describe positions in code.

The Class-File API models some of this information as pseudo-instructions such as `LineNumber`, `LocalVariable`, `LocalVariableType`, and `LabelTarget`. They are included during `CodeModel` traversal according to the corresponding `ClassFile` options, including `LineNumbersOption`, `DebugElementsOption`, and `DeadLabelsOption`.

For example, `LineNumber` only appears according to the `LineNumbersOption` setting; debug pseudo-instructions such as local variables depend on `DebugElementsOption`. If a class file does not contain debug metadata (for instance, compiled without debug info), the API cannot recover variable names or line numbers that were stripped.

`StackMapTable` is a special case: it is metadata for bytecode verification and is treated as a derived attribute of the code body. It is not represented as a regular pseudo-instruction; when you need to read this attribute, it must be accessed explicitly as an attribute. When processing code, prefer `CodeModel` and structured elements rather than decoding `StackMapTable` bytes manually.

## 8. Where do attributes live?

Attributes are metadata attached to a class-file structure. `AttributedElement` is the common interface providing `attributes()`, `findAttribute(...)`, and `findAttributes(...)`. The class, field, method, and code models can each provide their own attributes.

| Location | Example attributes | Purpose |
| --- | --- | --- |
| Class | `SourceFile`, `InnerClasses`, `EnclosingMethod`, `NestHost`, `NestMembers`, `Record`, `PermittedSubclasses`, `Module` | Describes source, nested structures, nest, record, sealed class, or module. |
| Field | `ConstantValue`, `Signature`, `Deprecated`, annotations | Constant values, generic types, and field metadata. |
| Method | `Exceptions`, `MethodParameters`, `AnnotationDefault`, `Signature`, annotations | Declared exceptions, parameters, generic signature, and annotations. |
| Code | `LineNumberTable`, `LocalVariableTable`, `LocalVariableTypeTable`, `StackMapTable`, exception table | Debug metadata, bytecode verification, and exception handling. |

Attributes at each level can be listed in the same way:

```java
import java.lang.classfile.AttributedElement;

static void printAttributes(String owner, AttributedElement element) {
    element.attributes().forEach(attribute ->
            System.out.println(owner + " -> "
                    + attribute.attributeName().stringValue()));
}

printAttributes("class", model);

for (FieldModel field : model.fields()) {
    printAttributes("field " + field.fieldName().stringValue(), field);
}

for (MethodModel method : model.methods()) {
    String name = method.methodName().stringValue();
    printAttributes("method " + name, method);
    method.code().ifPresent(code -> printAttributes("code " + name, code));
}
```

`attributes()` is useful when you want a general survey of attribute names. If you need to read the content, use typed attribute interfaces such as `SignatureAttribute`, `ExceptionsAttribute`, or `ConstantValueAttribute`, rather than manually parsing byte structures.

When you already know which attribute to look for, you can use `findAttribute(...)` with a mapper provided in the `Attributes` class:

```java
import java.lang.classfile.Attributes;

for (MethodModel method : model.methods()) {
    method.findAttribute(Attributes.exceptions())
            .ifPresent(exceptions ->
                    System.out.println(method.methodName().stringValue()
                            + " declares: " + exceptions.exceptions()));
}
```

`findAttribute(...)` returns `Optional` because the attribute may not be present. For attributes that allow multiple instances in the same structure, use `findAttributes(...)` to get a list.

### Attributes are not always regular elements

Many attributes are included directly in the element traversal of their enclosing model. For example, `SignatureAttribute` can be a `ClassElement`, `FieldElement`, or `MethodElement` depending on where it appears. However, some attributes tightly coupled to other structures are handled by the API as part of those structures. `LineNumberTable` and local variable tables are represented via pseudo-instructions in `CodeModel`; `BootstrapMethods` is modeled alongside the constant pool; `StackMapTable` must be read explicitly.

Therefore, when you need complete data, inspect specialized accessors, `attributes()`, and element traversal together. A single pass over `ClassModel` does not mean every binary detail appears as the same kind of element.

## 9. Standard attributes, custom attributes, and unknown attributes

The Class-File API provides interfaces for standard JVM attributes as well as certain platform- or tool-defined attributes. The attribute name is accessed via `attributeName()`; the content is read through specialized interfaces.

Two cases should be distinguished:

- **Custom attribute:** a proprietary attribute defined by a tool or framework. You can supply an `AttributeMapper` to convert between the byte representation in the class file and the attribute object in the API.
- **Unknown attribute:** an attribute read from the class file that has no matching mapper in the current configuration. The API may represent it as `UnknownAttribute`.

When building a tool that must preserve framework metadata, configure `ClassFile.AttributeMapperOption` appropriately. Dropping custom/unknown attributes during transformation can cause the tool to lose information needed by other frameworks.

Attributes can depend on the constant pool, labels, or other structures. Do not manually copy raw attribute bytes into a new class file if the related indices or positions have changed. Use mappers and the API's transform mechanism so the data is handled in context.

## 10. Descriptors, constant pool, and generic signatures

When reading models, we frequently encounter `Utf8Entry`, `ClassEntry`, and other kinds of `PoolEntry`. These are structured representations of entries in the constant pool. The API provides methods to convert them to symbolic descriptors to avoid manually decoding strings.

| Data | Raw/constant pool form | Symbolic form |
| --- | --- | --- |
| Field type | `FieldModel.fieldType()` (`Utf8Entry`) | `FieldModel.fieldTypeSymbol()` (`ClassDesc`) |
| Method descriptor | `MethodModel.methodType()` (`Utf8Entry`) | `MethodModel.methodTypeSymbol()` (`MethodTypeDesc`) |
| Class reference | `ClassEntry` | `ClassDesc` via `asSymbol()` |
| Generic signature | `SignatureAttribute.signature()` | Can be parsed into `Signature`, `ClassSignature`, or `MethodSignature` |

Descriptors describe the types used by the JVM after type erasure. Generic signatures preserve parameterization information, such as `List<String>`. Consequently, tools analyzing public APIs, frameworks, or generic schemas often need to read both descriptors and `SignatureAttribute`.

`ClassModel.constantPool()` provides a read-only, lazily loaded view of the constant pool. You do not need to traverse the constant pool manually if your goal is simply reading field names, method names, or instruction owners; the models already provide the corresponding accessors. Use the constant pool when you need to analyze entries or links that higher-level accessors do not expose directly.

## 11. Combining model and element traversal

The following example collects classes called by methods or accessed via fields in bytecode. It illustrates walking from `ClassModel` down to `MethodModel`, continuing down to `CodeModel`, and then processing instructions:

```java
import java.lang.classfile.ClassElement;
import java.lang.classfile.CodeElement;
import java.lang.classfile.CodeModel;
import java.lang.classfile.MethodElement;
import java.lang.classfile.MethodModel;
import java.lang.classfile.instruction.FieldInstruction;
import java.lang.classfile.instruction.InvokeInstruction;
import java.lang.constant.ClassDesc;
import java.util.HashSet;
import java.util.Set;

static Set<ClassDesc> findReferencedClasses(ClassModel model) {
    Set<ClassDesc> references = new HashSet<>();

    for (ClassElement classElement : model) {
        if (classElement instanceof MethodModel method) {
            for (MethodElement methodElement : method) {
                if (methodElement instanceof CodeModel code) {
                    for (CodeElement codeElement : code) {
                        if (codeElement instanceof InvokeInstruction invocation) {
                            references.add(invocation.owner().asSymbol());
                        } else if (codeElement instanceof FieldInstruction access) {
                            references.add(access.owner().asSymbol());
                        }
                    }
                }
            }
        }
    }

    return references;
}
```

This is an instruction-level dependency analysis. It does not cover every type reference in the class file: superclass, interfaces, field descriptors, method descriptors, annotations, generic signatures, bootstrap methods, and other attributes can also contain class references. If a complete dependency graph is required, expand the analysis scope accordingly.

## 12. Lazy parsing and limitations to watch out for

Models are created lazily, so a successful `parse(...)` does not prove every part of the class file is valid. An accessor or deep traversal may uncover a format error and throw `IllegalArgumentException` when that section of data is parsed.

In addition:

- Models are immutable, but because of lazy inflation you should not assume the same model can be safely accessed concurrently from multiple threads.
- The class file must have a version supported by the current runtime. A tool running on an older JDK may not be able to read class files generated by a newer JDK.
- Some attributes or debug elements may be absent because the compiler omitted them or due to `ClassFile` processing options.
- `MethodModel.code()` can be empty for methods without a bytecode body.
- `CodeModel` must be traversed in order because instructions, labels, and positional metadata have ordering relationships.
- Custom attributes require a corresponding mapper if you want to interpret their content instead of keeping them only as unknown.

For tools analyzing class files from untrusted sources, place error handling around the entire accessor-reading and model-traversal process, not just around the `parse(...)` call.

## 13. Workflow for analyzing a class file

A practical workflow can be implemented as follows:

1. **Parse the class file:** use `ClassFile.of().parse(Path)` or `parse(byte[])` to obtain a `ClassModel`.
2. **Read class-level metadata:** class name, superclass, interfaces, flags, and class attributes.
3. **Traverse fields:** read names, descriptors, symbolic types, flags, and attributes.
4. **Traverse methods:** read names, descriptors, symbolic method types, flags, and attributes.
5. **Check `code()`:** if a `CodeModel` is present, traverse instructions, pseudo-instructions, and exception handlers in order.
6. **Read typed attributes:** use the interfaces in `java.lang.classfile.attribute` and appropriate mappers.
7. **Access the constant pool when needed:** prefer symbolic descriptors; only read entries directly when analysis requires finer detail.
8. **Handle lazy parsing errors:** ensure accessors and traversals run within appropriate error-handling boundaries.

## 14. Key takeaways

- `ClassModel` is the root model; `FieldModel`, `MethodModel`, and `CodeModel` represent structured parts of a class file.
- `FieldModel.fieldType()` and `MethodModel.methodType()` return descriptors; `*Symbol()` methods provide `ClassDesc` or `MethodTypeDesc` symbolic types.
- Generic signatures are stored separately in `SignatureAttribute`; descriptors do not retain erased generic parameters.
- `MethodModel.code()` returns `Optional<CodeModel>` because abstract/native methods may lack a bytecode body.
- `CodeModel` contains `CodeElement`s; the order of instructions and pseudo-instructions is meaningful and must be preserved when traversing or transforming.
- `AttributedElement.attributes()` provides attributes at the class, field, method, or code level; use typed attribute interfaces to read their contents.
- Debug metadata is modeled via pseudo-instructions and affected by the corresponding `ClassFile.Option`s.
- Custom attributes require an `AttributeMapper`; unrecognized attributes may appear as `UnknownAttribute`.
- Models are parsed lazily and may surface errors when accessors are called; do not share a model across threads by default.
- Use the final API in JDK 24 or later per JEP 484; do not use JDK 22/23 previews for new code.

## References

- [JEP 484: Class-File API](https://openjdk.org/jeps/484) — standardization of the Class-File API in JDK 24.
- [JEP 457: Class-File API (Preview)](https://openjdk.org/jeps/457) — first preview milestone in JDK 22.
- [JEP 466: Class-File API (Second Preview)](https://openjdk.org/jeps/466) — second preview milestone in JDK 23.
- [Package `java.lang.classfile` — Java SE 24 API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/package-summary.html) — overview of models, elements, constant pool, and attributes.
- [FieldModel — Java SE 24 API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/FieldModel.html) — field accessors and attributes.
- [MethodModel — Java SE 24 API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/MethodModel.html) — method descriptors, code, and attributes.
- [CodeModel — Java SE 24 API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/CodeModel.html) — instructions, exception handlers, and code attributes.
- [AttributedElement — Java SE 24 API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/AttributedElement.html) — structured attribute access.
- [Attribute package — Java SE 24 API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/attribute/package-summary.html) — standard and custom attributes.
