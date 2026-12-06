# Actual Parameter Names, Compiler Options, and useActualParamName

## 1. Why Might Names in Java Source Not Work in XML?

Suppose a Mapper declares:

```java
List<Invoice> findByTenantAndStatus(long tenantId, String status);
```

Developers often want to write `#{tenantId}` and `#{status}` in SQL. However, names visible in Java source code are not automatically stored in `.class` files in a way Java reflection can read.

In the **Parameters** chapter of the **MYBATIS** module, three elements must be distinguished:

- **Actual parameter name:** the name declared in source code, such as `tenantId`.
- **Compiler metadata:** name information preserved in bytecode, typically via the Java compiler's `-parameters` option.
- **MyBatis naming rules:** the `useActualParamName` setting, the `@Param` annotation, and fallback/generic names provided by MyBatis.

MyBatis helps Java applications write SQL directly and map parameters and results consistently. For stable parameter binding, you need to identify which names actually exist on the parameter object when SQL is processed, rather than looking only at the source file open in your IDE.

## 2. Parameter Name Resolution Model

```mermaid
flowchart TD
    A[Mapper call arguments] --> B{Has Param annotation?}
    B -->|Yes| C[Use name declared by Param]
    B -->|No| D{Use reflection names?}
    D -->|Yes| E[Read name provided by bytecode]
    D -->|No| F[Use fallback naming mechanism]
    C --> G[Parameter object passed to SQL]
    E --> G
    F --> G
    G --> H[XML expressions and parameter mappings]
    H --> I[Assign values to JDBC statement]
```

The diagram outlines how names are chosen. The final shape of the parameter object also depends on whether there is one or multiple arguments, whether an argument is a scalar, DTO, or collection, and whether `@Param` is used.

An important point: **not every call is wrapped by MyBatis into a map containing Java variable names**. A single DTO without `@Param` is usually passed directly, whereas multiple arguments are typically organized into a named structure.

## 3. What Does useActualParamName Control?

In `mybatis-config.xml`:

```xml
<settings>
  <setting name="useActualParamName" value="true"/>
</settings>
```

This setting allows MyBatis to use parameter names provided by reflection when it needs to resolve names for arguments without `@Param`. In MyBatis 3 versions supporting this setting, the default value is `true`.

It does not do any of the following:

- Does not read source files backwards to recover variable names.
- Does not recreate metadata lost at compile time or during obfuscation.
- Does not change DTO property names.
- Does not rename keys that the application explicitly placed in a `Map`.
- Does not automatically update XML when a developer renames a Java variable.

To use source names like `tenantId` for a Java Mapper via reflection, the bytecode must contain the corresponding name metadata. `useActualParamName=true` and the compiler flag that preserves names must work together.

You can configure it in Java during bootstrap:

```java
configuration.setUseActualParamName(true);
```

Do not toggle this setter back and forth per request. It is a shared configuration setting, not a way to name a single in-flight call.

## 4. -parameters vs. Debug Information

### 4.1. Metadata for Reflection

The Java compiler option:

```text
-parameters
```

stores parameter names in the appropriate `.class` file metadata. Reflection can inspect the name and check whether the actual name is present via `java.lang.reflect.Parameter`.

Without that metadata, reflection typically supplies synthetic names such as `arg0` and `arg1`. Seeing `tenantId` in an IDE from source code does not prove the runtime can read that name.

### 4.2. -g Does Not Replace -parameters

Debug information such as `LocalVariableTable` does not follow the same contract as the `MethodParameters` metadata that reflection uses to expose parameter names.

Therefore, enabling debug symbols or compiling "with enough info for the debugger" does not guarantee MyBatis can read actual names from a Mapper interface. In particular, abstract interface methods have no method body to supply a local variable table.

### 4.3. The Flag Must Be Applied in the Module Compiling the Interface

If the Mapper lives in a library module, the name-retention option must be applied where that module is compiled. Enabling the flag in the consuming application does not alter bytecode already packaged inside the library JAR.

Likewise, an external dependency without parameter-name metadata will not magically acquire actual names just because the main application sets `useActualParamName=true`.

## 5. Compiler Configuration in Java Projects

The following snippets illustrate build configurations; choose the one matching your project rather than mixing build systems.

### 5.1. Maven Compiler Plugin

A commonly used configuration:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-compiler-plugin</artifactId>
      <configuration>
        <parameters>true</parameters>
      </configuration>
    </plugin>
  </plugins>
</build>
```

The plugin version is managed by the project. Use a version that supports the option and verify the configuration actually applies to the module containing the Mappers.

### 5.2. Gradle with Groovy DSL

```groovy
tasks.withType(JavaCompile).configureEach {
    options.compilerArgs += ['-parameters']
}
```

This configures compiler options for the project's `JavaCompile` tasks. In a multi-module build, verify that the module holding the Mapper interfaces receives this configuration.

### 5.3. Direct Compilation

For a simple Java example, pass the option directly to `javac`:

```text
javac -parameters ...
```

The `...` represents the project's classpath and input files, not a complete command to copy and run verbatim.

After changing the configuration, recompile the artifact containing the Mapper and deploy the updated artifact. Restarting with the same old JAR will not make the metadata appear.

## 6. Behavior Table for Multiple Ordinary Parameters

Consider a method with no special control parameters:

```java
List<Invoice> findByTenantAndStatus(long tenantId, String status);
```

The table below describes typical naming behavior in MyBatis 3 using modern reflection:

| Declaration / Configuration | Source Name Metadata | Typical Available Names |
| --- | --- | --- |
| No `@Param`, `useActualParamName=true` | `-parameters` present | `tenantId`, `status`, plus generic aliases `param1`, `param2` |
| No `@Param`, `useActualParamName=true` | No source names | Typically `arg0`, `arg1`, plus `param1`, `param2` |
| No `@Param`, `useActualParamName=false` | Present or absent | Fallback names such as `0`, `1`, plus `param1`, `param2` |
| With `@Param("tenantId")`, `@Param("status")` | Present or absent | `tenantId`, `status`, plus generic aliases when there are no name conflicts |

The table uses two ordinary arguments for clarity. Do not extrapolate indices like `arg0` and `arg1` in the same way when `RowBounds` or `ResultHandler` are also present, because special parameters participate differently in naming.

Aliases such as `param1` can be handy for diagnostics, but they usually make SQL less readable than business names. Numeric fallback names or `arg0` also depend on declaration details and build environments; do not choose them as the primary convention for Mappers with multiple conditions.

## 7. @Param Establishes Explicit SQL Names

Stable declaration for the example:

```java
package com.example.persistence;

import java.util.List;
import com.example.domain.Invoice;
import org.apache.ibatis.annotations.Param;

public interface InvoiceMapper {
    List<Invoice> findByTenantAndStatus(
        @Param("tenantId") long tenantId,
        @Param("status") String status
    );
}
```

XML uses:

```xml
WHERE tenant_id = #{tenantId}
  AND status = #{status}
```

The name in `@Param` is an explicit contract with SQL. You can rename Java variables to improve source readability while keeping annotation names unchanged if you do not want to alter the SQL contract.

Key reminders:

- Import the right `org.apache.ibatis.annotations.Param`.
- Do not assign the same annotation name to two arguments.
- Avoid names that clash easily with generic aliases like `param1` for unrelated purposes.
- If you annotate only some arguments, the rest still depend on name inference; be consistent across business arguments used by SQL.

`useActualParamName=false` does not disable names supplied by `@Param`. The annotation remains an explicit source of names regardless of source-name metadata.

## 8. Testable Invoice Query Example

### 8.1. Sample Data

```sql
CREATE TABLE invoice (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL,
    total_amount DECIMAL(12, 2) NOT NULL
);

INSERT INTO invoice (id, tenant_id, status, total_amount)
VALUES (101, 7, 'OPEN', 125.50);

INSERT INTO invoice (id, tenant_id, status, total_amount)
VALUES (102, 7, 'PAID', 80.00);

INSERT INTO invoice (id, tenant_id, status, total_amount)
VALUES (103, 9, 'OPEN', 250.00);
```

Calling `(7L, "OPEN")` must return only invoice `101`. The data includes another tenant and another status so a dropped parameter can be detected.

### 8.2. Result Object

```java
package com.example.domain;

import java.math.BigDecimal;

public class Invoice {
    private Long id;
    private Long tenantId;
    private String status;
    private BigDecimal totalAmount;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public Long getTenantId() { return tenantId; }
    public void setTenantId(Long tenantId) { this.tenantId = tenantId; }
    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
    public BigDecimal getTotalAmount() { return totalAmount; }
    public void setTotalAmount(BigDecimal totalAmount) {
        this.totalAmount = totalAmount;
    }
}
```

### 8.3. Mapper XML

Resource `mapper/InvoiceMapper.xml` using the interface with `@Param` from the previous section:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.persistence.InvoiceMapper">
  <resultMap id="invoiceResult" type="com.example.domain.Invoice">
    <id property="id" column="id"/>
    <result property="tenantId" column="tenant_id"/>
    <result property="status" column="status"/>
    <result property="totalAmount" column="total_amount"/>
  </resultMap>

  <select id="findByTenantAndStatus" resultMap="invoiceResult">
    SELECT id, tenant_id, status, total_amount
    FROM invoice
    WHERE tenant_id = #{tenantId, jdbcType=BIGINT}
      AND status = #{status, jdbcType=VARCHAR}
    ORDER BY id
  </select>
</mapper>
```

With multiple arguments, do not declare a `parameterType` assuming the input object is `Invoice`. MyBatis organizes the arguments into an appropriate parameter structure; `parameterType` in XML does not create the name `tenantId` and does not replace `@Param`.

### 8.4. Two Configuration Options to Understand

**Explicitly named option:** keep `@Param` as shown; SQL does not depend on the compiler retaining source variable names.

**Actual-name option:** remove `@Param`, keep method parameter names `tenantId` and `status`, enable `useActualParamName=true`, and compile the Mapper with `-parameters`. The XML can remain unchanged, though renaming the Java variables now changes the contract with XML.

These two options are alternatives to compare. Do not declare two methods with the same signature in one interface to try both at once.

### 8.5. Verifying Input and Result

With a factory that has loaded the Mapper and sample data:

```java
try (SqlSession session = factory.openSession()) {
    InvoiceMapper mapper = session.getMapper(InvoiceMapper.class);
    List<Invoice> invoices = mapper.findByTenantAndStatus(7L, "OPEN");

    if (invoices.size() != 1
            || !Long.valueOf(101L).equals(invoices.get(0).getId())) {
        throw new IllegalStateException("Incorrect tenantId or status binding");
    }
}
```

Expected JDBC log structure looks like:

```text
Preparing: SELECT id, tenant_id, status, total_amount FROM invoice WHERE tenant_id = ? AND status = ? ORDER BY id
Parameters: 7(Long), OPEN(String)
```

Log formatting depends on the logging backend. The SQL and order of bound values must match both parameter expressions, going beyond merely checking that the Mapper throws no exception.

In a real application, the tenant parameter must come from an appropriately authorized context. Naming parameters correctly does not replace data access control.

## 9. A Single DTO: Property Names Differ from Method Variable Names

Suppose we have a criteria class:

```java
package com.example.query;

public class InvoiceFilter {
    private Long tenantId;
    private String status;

    public Long getTenantId() { return tenantId; }
    public void setTenantId(Long tenantId) { this.tenantId = tenantId; }
    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
}
```

### 9.1. Without @Param

```java
List<Invoice> findByFilter(InvoiceFilter filter);
```

With a single unannotated DTO, MyBatis normally passes the DTO itself as the parameter object. XML accesses properties directly:

```xml
WHERE tenant_id = #{tenantId}
  AND status = #{status}
```

Do not write `#{filter.tenantId}` just because the Java variable is named `filter`. Enabling `-parameters` and `useActualParamName=true` does not automatically wrap a single DTO in a map keyed by `filter` that way.

### 9.2. Wrapped with @Param

```java
List<Invoice> findByNamedFilter(@Param("filter") InvoiceFilter filter);
```

Now XML accesses properties through the assigned name:

```xml
WHERE tenant_id = #{filter.tenantId}
  AND status = #{filter.status}
```

This is a change in parameter shape, not merely documentation for the reader. When adding `@Param` to a single DTO, review all property paths in XML and dynamic SQL conditions.

### 9.3. A Single Map Uses Keys Supplied by the Application

If a method accepts a single `Map` without a wrapper name, expressions normally access keys inside the map. Changing `useActualParamName` does not automatically turn the key `tenantId` into the method's `filters` variable name.

When using a `Map`, the application must maintain exact key spelling and value types. A DTO is more appropriate when the filter set has a stable structure and requires clear type checking.

## 10. A Single Scalar Has Its Own Rule

```java
Invoice findById(long id);
```

For a simple value that MyBatis has a suitable `TypeHandler` for, the parameter object can be that value itself. The parameter assignment mechanism can use the scalar value directly without looking up an `id` property on a bean.

Thus, a placeholder working in a single-scalar method does not prove that actual-name metadata was preserved. Do not take `#{id}` working here as proof that a multi-argument method will also resolve source names.

If you want an explicit name contract, you can write:

```java
Invoice findById(@Param("id") long id);
```

Then use `#{id}` consistently. In dynamic SQL conditions, `_parameter` is also a distinct concept from an arbitrary Java name: it represents the parameter object in the dynamic context, not evidence that a key named `id` exists.

## 11. Collections and Arrays: Do Not Extrapolate from DTO Rules

A single unannotated collection or array may be wrapped by MyBatis under conventional names. In MyBatis 3 versions supporting modern resolution:

| Single Argument, No @Param | Typical Conventional Names |
| --- | --- |
| `List<Long>` | `collection`, `list` |
| Another `Collection` such as `Set` | `collection` |
| Array such as `Long[]` | `array` |

Depending on the version and actual-name settings, the parameter name supplied by reflection may also be added. Do not take this collection behavior to infer that DTOs also always get wrapped by their Java variable name.

The explicit way:

```java
List<Invoice> findByIds(@Param("ids") List<Long> ids);
```

XML uses `collection="ids"`:

```xml
<select id="findByIds" resultMap="invoiceResult">
  SELECT id, tenant_id, status, total_amount
  FROM invoice
  WHERE
  <choose>
    <when test="ids != null and !ids.isEmpty()">
      id IN
      <foreach collection="ids" item="invoiceId"
               open="(" separator="," close=")">
        #{invoiceId}
      </foreach>
    </when>
    <otherwise>
      1 = 0
    </otherwise>
  </choose>
  ORDER BY id
</select>
```

The example defines a `null` or empty list as returning no results, preventing an `IN` clause from disappearing and accidentally scanning the whole table.

Once annotated with `@Param("ids")`, do not assume auto-wrapped aliases `list` or `collection` are still provided as in the unannotated single-collection case. Use the name declared in the annotation as the XML contract.

## 12. RowBounds and ResultHandler Are Not Ordinary Business Parameters

MyBatis recognizes certain special types to control execution, such as `RowBounds` and `ResultHandler`. They are not named and placed into SQL like ordinary business arguments.

For example:

```java
List<Invoice> findByStatus(
    @Param("status") String status,
    RowBounds rowBounds
);
```

`status` is the filter value. `rowBounds` controls result-handling bounds via MyBatis's mechanism, not a `#{rowBounds}` condition appearing in `WHERE`.

If using generic aliases or fallback indices on a method with special parameters mixed in, note that MyBatis skips special parameters when indexing normal SQL arguments. Explicit names with `@Param` reduce reliance on these indices.

Nor does `RowBounds` automatically mean SQL is rewritten for physical database pagination. That is an execution concern distinct from parameter naming.

## 13. Inspecting Metadata on the Running Class

The following snippet uses reflection to inspect the actual Mapper:

```java
import java.lang.reflect.Method;
import java.lang.reflect.Parameter;

Method method = InvoiceMapper.class.getMethod(
    "findByTenantAndStatus", long.class, String.class
);

for (Parameter parameter : method.getParameters()) {
    System.out.println(
        parameter.getName()
        + ", isNamePresent=" + parameter.isNamePresent()
    );
}
```

Expected output if the Mapper was compiled retaining names:

```text
tenantId, isNamePresent=true
status, isNamePresent=true
```

If source metadata is absent, normal Java output looks like:

```text
arg0, isNamePresent=false
arg1, isNamePresent=false
```

This observation inspects the bytecode loaded at runtime, not just compiler settings written in a build file. If the output differs from expectations, check which module compiled it, which artifact is deployed, and any post-compile bytecode processing steps.

You can use `javap` to inspect the `MethodParameters` attribute in `.class` files when examining an artifact. Make sure you inspect the actual class file used by the application, not a different build with the same name.

If using obfuscation or bytecode transformation tools, preserve both name metadata and the annotations the Mapper contract relies on. `-parameters` in the initial compiler does not guarantee subsequent packaging steps leave that information intact.

## 14. Reading Binding Errors by Actually Available Names

An illustrative error looks like:

```text
Parameter 'tenantId' not found.
Available parameters are [arg0, arg1, param1, param2]
```

The exact list and print order may vary. The important fact is that XML asked for a name not present in the parameter structure MyBatis is using.

Diagnostic steps:

1. Read the missing name, preserving exact casing.
2. Check whether this is multiple arguments, a DTO, a `Map`, or a collection.
3. Verify the annotation's package and exact string name.
4. If relying on actual names, inspect `isNamePresent()` and `useActualParamName` on the active factory.
5. Check the actual deployed artifact/module.
6. Check both `#{...}` placeholders and dynamic SQL expressions like `<if test="...">`.

Do not fix only placeholders and forget dynamic conditions. For example, if you switched to `@Param("filter")` while `<if test="status != null">` still uses the old path, dynamic SQL may fail or stop reflecting the new contract.

And do not replace `#{tenantId}` with `${tenantId}` to bypass a binding error. Direct string substitution does not fix the naming contract and changes how SQL processes the input.

## 15. Decision Table for Mapper Design

| Situation | Usually Easiest Option to Control |
| --- | --- |
| Two or more independent conditions | Put `@Param` on the SQL arguments |
| One stable criteria DTO | Use properties directly, or assign a wrapper name and use it consistently |
| A collection for `foreach` | Use `@Param` with a meaningful name |
| Team wants to rely on source names | Enable `useActualParamName`, retain metadata in all relevant modules, and verify artifacts |
| Interface from a library whose compiler options you don't control | Do not assume source names exist; use a contract the library supports |
| Want to rename Java variables without changing SQL | Keep `@Param` names stable |
| Need to diagnose post-deployment failures | Inspect runtime class metadata and the exact factory's `Configuration` |

Relying on actual names is valid when a project controls its build pipeline. `@Param` helps when you want an explicit naming contract at the SQL boundary with less dependence on compiler settings. Either way, keep the contract consistent during refactoring.

In Spring Boot, integration properties can pass settings into `Configuration`, but they cannot fabricate missing name metadata inside a JAR. Successful Mapper scanning likewise does not prove parameter names will bind properly when methods are invoked.

## 16. Valuable Checks

With the invoice fixture above, verify at least:

- `(7, OPEN)` returns only invoice `101`.
- `(7, PAID)` returns only invoice `102`.
- `(9, OPEN)` returns only invoice `103`.
- A non-existent status returns an empty list.
- If relying on source names, the test artifact has `isNamePresent=true` for the required arguments.
- If using a wrapped DTO name, placeholders and dynamic expressions access the same path.
- If using an ID list, test populated, empty, and `null` lists per the chosen contract.

Result-level checks catch cases where binding throws no exception yet conditions are dropped or swapped. SQL logs aid observation; actual result data shows whether the query applied conditions as intended.

Do not mutate shared configuration across concurrent tests to compare the two modes. If you need to compare `useActualParamName=true/false`, build separate test configurations and verify which Mapper bytecode each case uses.

## 17. Reinforcement Exercises

### Exercise 1: Reading the Name Table

A method has two unannotated arguments, `useActualParamName=true`, but reflection reports `arg0` and `arg1` with `isNamePresent=false`. Why is `#{tenantId}` not guaranteed to work?

**Hint:** The bytecode does not supply source names. Enabling the setting only permits using reflection names; it does not reconstruct `tenantId` from source code.

### Exercise 2: Adding @Param to a DTO

The method originally accepts `InvoiceFilter filter`, and XML uses `#{status}`. After adding `@Param("filter")`, which path should be used?

**Hint:** Use `#{filter.status}` and update related dynamic expressions to the same wrapped structure.

### Exercise 3: Distinguishing Compiler from MyBatis

A project compiles with `-parameters`, but sets `useActualParamName=false` and uses no annotations. Should you expect `tenantId` to become the SQL name via metadata?

**Hint:** No. The metadata exists, but the configuration tells MyBatis not to use actual names for that resolution mechanism. Use explicit `@Param` names or adjust the configuration.

### Exercise 4: Library Module

The Mapper resides in a precompiled JAR, and the main application just enabled name retention. Does this fix metadata in the JAR?

**Hint:** No. You must recompile or supply the updated artifact containing the Mapper, or use another naming contract supported by the interface.

### Exercise 5: Single Scalar

`findById(long id)` works with `#{id}` even without name metadata. Can you infer that a two-argument method will also resolve source names?

**Hint:** No. A single scalar can be handled directly by a `TypeHandler`, unlike the named structure used for multiple arguments.

### Exercise 6: Annotated Collection

A method accepts `@Param("ids") List<Long> ids`. Should `foreach` use `collection="ids"` or assume `collection="list"` always still exists?

**Hint:** Use `ids` per the annotation contract, rather than extrapolating from aliases of a single unannotated `List`.

## 18. Key Takeaways

Source variable names, bytecode name metadata, and the names MyBatis exposes to SQL are three distinct layers. `-parameters` preserves metadata; `useActualParamName` allows using reflection names; `@Param` sets explicit names at the Mapper boundary.

Consider argument shape as well: multiple parameters, a single DTO, a single scalar, and a collection do not share the same wrapping rules. Keep placeholders and dynamic SQL expressions synchronized with your chosen contract, and verify against the actual running artifact and fixture data capable of exposing misbinding.