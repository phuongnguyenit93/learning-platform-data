# @Arguments, Remaining Values, and Arity Limits in 4.x

Spring Shell 4 provides the **@Arguments** annotation to collect multiple positional arguments into a single Java parameter. The annotated parameter must have an array or collection type, such as **String[]** or **List<String>**. When the count is unbounded, the annotation collects all remaining positional arguments of the command. When you need to split input into multiple groups, the **arity** attribute limits how many values each **@Arguments** parameter receives.

This feature is useful for commands that take a list of files, module names, users, environments, or a variable number of inputs. For example, a command like **delete file1 file2 file3** feels more natural when the file list consists of positional arguments instead of forcing the user to pass a single option containing the whole list.

This article focuses on the Spring Shell 4.x annotation model, using the **org.springframework.shell.core.command.annotation** package. In 4.x, **@Arguments.arity** is a maximum limit on the number of positional arguments collected into the parameter. It does not enforce a minimum count. If business rules require an exact number of values, the command must check the array or collection size after receiving the data.

## 1. Distinguishing @Option, @Argument, and @Arguments

The three annotations serve three different input styles:

| Annotation | Data type | How values are identified | Example |
|---|---|---|---|
| **@Option** | Single named value | By short name or long name | **--environment=staging** |
| **@Argument** | Single positional value | By index starting from 0 | **deploy staging** |
| **@Arguments** | Multiple positional values | Collects remaining positional arguments according to arity | **delete file1 file2 file3** |

Options fit data with explicit meaning that can appear at multiple positions on the command line. `@Argument` fits a single value at a fixed position. **@Arguments** fits when a command accepts a list of values sharing the same role.

For example, a command to delete multiple files can take a **--force** option and a list of files:

~~~java
import org.springframework.shell.core.command.annotation.Arguments;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
class DeleteCommands {

    @Command(name = "delete", description = "Delete one or more files.")
    public String delete(
            @Option(longName = "force", defaultValue = "false") boolean force,
            @Arguments(description = "File paths to delete") String[] paths) {

        if (paths.length == 0) {
            return "No files to delete were provided.";
        }

        return "Will delete " + paths.length + " file(s), force=" + force;
    }
}
~~~

Can be invoked as:

~~~text
delete report.csv metrics.csv archive.zip
delete --force report.csv metrics.csv archive.zip
delete report.csv --force metrics.csv archive.zip
~~~

Options are recognized by name; the filenames are positional arguments and are collected into the **paths** array. The position of an option does not make it an element in the array.

## 2. @Arguments Must Be Used with an Array or Collection

**@Arguments** marks a method parameter that receives multiple positional arguments. The parameter type must be an array or collection. Common types:

~~~java
@Arguments String[] names
@Arguments List<String> names
@Arguments Set<String> names
~~~

An array is a simple choice when the command iterates through the list in order. **List** is also suitable when collection operations are needed. **Set** has set semantics: duplicate elements are not preserved as distinct entries; if order is part of the CLI contract, choose an array or List.

Regarding version compatibility, **@Arguments** has existed since Spring Shell 4.0.0; the **arity** attribute since 4.0.2; and the **description** attribute since 4.0.4. Examples using **description** in this article target Spring Shell 4.0.4. If your application is on 4.0.2 or 4.0.3, omit **description** and you can still use **arity**.

Example command greeting multiple people:

~~~java
import java.util.List;
import org.springframework.shell.core.command.annotation.Arguments;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
class GreetingCommands {

    @Command(name = "greet-many", description = "Greet multiple people.")
    public String greetMany(
            @Option(longName = "suffix", defaultValue = "!") String suffix,
            @Arguments(description = "Names of people to greet") List<String> names) {

        if (names.isEmpty()) {
            return "No names were provided.";
        }

        return "Hello " + String.join(", ", names) + suffix;
    }
}
~~~

Commands:

~~~text
greet-many An Binh Chi
greet-many --suffix=. An Binh Chi
greet-many "Nguyen Van An" "Tran Thi Binh"
~~~

In the third command, each value is wrapped in quotes to keep the full name as a single positional argument. The array or collection receives two elements: **Nguyen Van An** and **Tran Thi Binh**, rather than six separate words.

## 3. Default: Collects Remaining Positional Arguments

If **arity** is not specified, Spring Shell collects all remaining positional arguments into the **@Arguments** parameter. The default value of the **arity** attribute is **Integer.MAX_VALUE**, meaning there is effectively no limit on the number of elements collected.

~~~java
@Command(name = "tag")
public String tag(@Arguments(description = "Tags to attach") String[] tags) {
    return "Tags: " + String.join(", ", tags);
}
~~~

Example:

~~~text
tag backend spring java cli
~~~

The method receives the **tags** array with four elements: **backend**, **spring**, **java**, and **cli**. Named options are still recognized separately by the parser, whether they appear before, between, or after positional arguments.

This declaration style works well when a command has a single positional argument list at the end. If a command has multiple positional argument groups, you must place limits on earlier groups so remaining values can be assigned to subsequent parameters.

## 4. Limiting Arity for a Group of Values

The **arity** attribute specifies the maximum number of positional arguments collected into an **@Arguments** parameter. This attribute was added in Spring Shell 4.0.2.

Example module deployment command with two input groups: up to two primary modules and additional verification steps:

~~~java
import org.springframework.shell.core.command.annotation.Arguments;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
class DeploymentCommands {

    @Command(name = "deploy-batch", description = "Deploy modules in a batch.")
    public String deployBatch(
            @Option(longName = "environment", required = true) String environment,
            @Arguments(arity = 2, description = "Two primary modules") String[] modules,
            @Arguments(description = "Post-deployment check steps") String[] checks) {

        if (modules.length != 2) {
            throw new IllegalArgumentException("Exactly two primary modules must be provided.");
        }

        return "Environment: " + environment
                + "; modules: " + String.join(", ", modules)
                + "; checks: " + String.join(", ", checks);
    }
}
~~~

Invoke the command:

~~~text
deploy-batch --environment=staging billing catalog smoke health regression
~~~

Values are allocated in parameter order:

| Parameter | Arity | Received values |
|---|---:|---|
| **environment** | Single named option | **staging** |
| **modules** | Max 2 | **billing**, **catalog** |
| **checks** | Unlimited | **smoke**, **health**, **regression** |

The **modules** parameter takes the first two positional arguments. The **checks** parameter receives the subsequent positional arguments. The **--environment** option is parsed separately and does not occupy a slot in either group.

Groups are split by position, not by the meaning of the words. If a user omits a primary module while still entering a check step, that word can end up collected into the **modules** group. When groups can be confused like this, document the order very clearly in help or use a named option for the group that needs distinction.

## 5. Multiple @Arguments Parameters Are Allocated Sequentially

When a method has multiple **@Arguments** parameters, Spring Shell allocates positional arguments in the order the parameters are declared in the method. Each parameter receives subsequent values, starting after the positional arguments already consumed. **arity** limits how many values the current group consumes.

Example:

~~~java
@Command(name = "release")
public String release(
        @Arguments(arity = 2, description = "Two primary modules") String[] primaryModules,
        @Arguments(description = "Additional modules") String[] additionalModules) {

    return "Primary modules: " + String.join(", ", primaryModules)
            + "; additional modules: " + String.join(", ", additionalModules);
}
~~~

Given input:

~~~text
release billing catalog analytics reporting
~~~

Allocation result:

~~~text
primaryModules    = ["billing", "catalog"]
additionalModules = ["analytics", "reporting"]
~~~

The **primaryModules** parameter is capped at two elements. The **additionalModules** parameter declares no arity, so it receives all remaining positional values.

If the first **@Arguments** parameter does not set an arity, it collects all remaining positional arguments by default. Subsequent **@Arguments** parameters then have no values left to receive. When splitting a command line into multiple groups, explicitly set arity on each bounded group; usually let the last group capture the remainder.

### 5.1. Combining @Argument with @Arguments

A command can accept a single positional argument and then collect the remainder into a collection:

~~~java
@Command(name = "copy-to", description = "Copy a file to multiple destinations.")
public String copyTo(
        @Argument(index = 0, description = "Source file") String source,
        @Arguments(description = "Destination directories") String[] destinations) {

    if (destinations.length == 0) {
        throw new IllegalArgumentException("At least one destination directory must be provided.");
    }

    return "Copy " + source + " to " + String.join(", ", destinations);
}
~~~

Invoke:

~~~text
copy-to report.csv archive/ backup/ shared/
~~~

**source** receives the positional argument at index 0. **destinations** receives the subsequent positional arguments. Indices of **@Argument** start from 0 and count only positional arguments, not named options.

## 6. Arity Is a Maximum Limit, Not a Required Count

This is an important point to remember when designing commands. The API defines **arity** as the maximum number of positional arguments collected. For example, **@Arguments(arity = 3)** allows the parameter to receive up to three values; if only one or two values remain, the parameter receives that corresponding count.

The **@Arguments** annotation has no **arityMin** attribute. Therefore, do not interpret:

~~~java
@Arguments(arity = 3) String[] values
~~~

as requiring the user to enter exactly three values. If business rules require exactly three values, check the length after receiving the parameter:

~~~java
@Command(name = "set-coordinates")
public String setCoordinates(@Arguments(arity = 3) double[] coordinates) {
    if (coordinates.length != 3) {
        throw new IllegalArgumentException("Exactly three coordinates are required: x, y, and z.");
    }

    return "Received coordinates " + coordinates[0]
            + ", " + coordinates[1]
            + ", " + coordinates[2];
}
~~~

If subsequent **@Arguments** parameters exist, positional arguments exceeding the limit of an earlier group are assigned to the next group. If no parameter accepts the excess values, the parser may reject the command line because unmapped positional arguments remain.

Conditions to distinguish:

| Requirement | How to implement |
|---|---|
| Receive all remaining values | **@Arguments** with no arity declared |
| Receive at most N values | **@Arguments(arity = N)** |
| Receive one group of up to N, then next group gets remainder | Multiple **@Arguments**, earlier group sets arity |
| Require at least N values | Check **length** or **size()** in command/service |
| Require exactly N values | Check size equals N in command/service |

## 7. Options Can Appear Interleaved Between Positional Arguments

Spring Shell parses options by name and positional arguments by position. Therefore, options can appear before, between, or after collected values:

~~~text
deploy-batch --environment=staging billing catalog smoke
deploy-batch billing --environment=staging catalog smoke
deploy-batch billing catalog smoke --environment=staging
~~~

In all three cases, **--environment** is mapped to its corresponding option, while **billing**, **catalog**, and **smoke** are processed as positional arguments. Options do not count toward the arity of **@Arguments**.

For boolean options, Spring Shell 4 supports valueless flags like **--verbose** to set them to **true**. Other options require values according to option syntax. Do not use **@Arguments** to collect named options; this annotation is intended for positional arguments.

## 8. Values Containing Spaces and Quotes

The parser splits input on whitespace. If a positional argument contains spaces, wrap the entire value in quotes. Each pair of quotes produces a single argument:

~~~text
greet-many "Nguyen Van An" "Tran Thi Binh"
~~~

The **names** array receives two elements, each being a full name. Without quotes:

~~~text
greet-many Nguyen Van An Tran Thi Binh
~~~

the parser sees six separate positional arguments. When a command expects person names, paths, or strings containing spaces, quote each value individually.

Spring Shell supports single and double quotes. The opposite quote type can appear inside a quoted value; if you need to include the same quote character as the outer quote, escape it with a backslash. A literal backslash inside a quoted value is written as two backslashes.

## 9. Describing @Arguments in Help

In Spring Shell 4.0.4, **@Arguments** has a **description** attribute to describe the positional argument list. This description is included in command help:

- In the **SYNOPSIS** section, Spring Shell displays the element according to the component type of the array or collection, rather than the array/collection type name itself.
- In the **ARGUMENTS** section, the framework displays a dedicated entry for the group of values.

Example:

~~~java
@Command(
        name = "delete",
        description = "Delete multiple files.",
        help = "Delete the files provided on the command line."
)
public String delete(
        @Arguments(description = "List of file paths to delete") String[] paths) {
    // Process paths list
    return "Number of files received: " + paths.length;
}
~~~

Write descriptions according to the role of the values. For example, **File paths to delete**, **Module names to deploy**, or **Notification recipient addresses** help users understand the order and meaning of each element.

## 10. Differences from Option Arity in Spring Shell 3.x

Spring Shell 3.x supported multi-value inputs primarily through option arity. When moving to 4.x, this model changed:

| Spring Shell 3.x | Spring Shell 4.x |
|---|---|
| Multi-value input usually described via an option with arity | Multi-value positional input described via **@Arguments** |
| **@ShellOption** or **@Option** in 3.x model can use arity | 4.x **@Option** is a named option accepting a single value |
| No plural annotation for positional arguments | **@Arguments** available for arrays or collections |
| Arity logic tied to options | **@Arguments.arity** limits collected positional arguments |

For instance, a command deleting multiple files typically fits:

~~~text
delete file1.txt file2.txt file3.txt
~~~

In Spring Shell 4, declare:

~~~java
@Command(name = "delete")
public String delete(@Arguments String[] files) {
    return "File count: " + files.length;
}
~~~

Do not mechanically convert a multi-value option from 3.x into **@Option** in 4.x. Check whether that data is actually a list of positional arguments. If so, switch to **@Arguments** and define an appropriate arity. If values need explicit names, keep them as single options and design a clear command interface for each value.

## 11. Common Errors

| Symptom | Cause | Solution |
|---|---|---|
| Unable to bind list to parameter | Using **@Arguments** with a scalar type like **String** or **int** | Use an array or collection |
| Subsequent list parameter is always empty | Preceding **@Arguments** group has no arity limit and consumed all values | Set arity on the preceding group |
| Missing elements yet command still runs | **arity** only sets a maximum limit, not a minimum count | Check **length** or **size()** |
| Excess positional arguments | No parameter accepts the remaining values | Add a following **@Arguments** group or adjust syntax |
| Name with spaces gets split into multiple elements | Name was not placed inside quotes | Quote each positional argument |
| Option mistakenly placed into the list | Option value entered as a positional argument or wrong option name declared | Use the short/long name declared in **@Option** |
| Migrated 3.x code but option no longer accepts multiple values | Using option arity from the old model | Move the list to **@Arguments** in 4.x |
| Help does not describe list group | Missing description or using a version without this attribute | Use **@Arguments(description = "...")** on Spring Shell 4.0.4 or later |

## 12. Testing Commands with @Arguments

Tests should cover both data collection and count limits:

1. **No positional arguments:** verify how the command handles an empty array/collection.
2. **One element:** verify the value is converted to the right type.
3. **Multiple elements:** verify all elements are received in the right order.
4. **Values with spaces:** verify quotes keep each value as a single element.
5. **Options interleaved with positional arguments:** verify options are bound separately and do not consume arity.
6. **Limited arity:** verify the first group receives at most the declared maximum number of values.
7. **Multiple @Arguments groups:** verify each group receives the next corresponding slice of positional arguments.
8. **Missing required count:** verify the command reports a clear error from the size check.
9. **Excess positional arguments:** verify extra values are captured by the next group or rejected by the parser if no matching parameter exists.
10. **Help output:** verify synopsis and argument group descriptions are meaningful.

Unit test example for a grouped command:

~~~java
@Test
void shouldReceivePrimaryAndAdditionalModules() {
    String[] primaryModules = { "billing", "catalog" };
    String[] additionalModules = { "analytics", "reporting" };

    String result = commands.release(primaryModules, additionalModules);

    assertThat(result)
            .contains("billing, catalog")
            .contains("analytics, reporting");
}
~~~

This tests method logic after data has been bound. To verify that the parser and arity work properly from the command line, add integration tests via **ShellTestClient**: send real command strings and assert output and errors when positional arguments are missing or excessive.

## 13. Choosing the Declaration Style

- Use **@Option** for a single named value, such as environment or execution mode.
- Use **@Argument(index = ...)** for a single positional argument with a fixed position.
- Use **@Arguments** for a list of remaining positional arguments.
- Use **@Arguments(arity = N)** when limiting a group and reserving subsequent positional arguments for a later parameter.
- Use multiple **@Arguments** when a command has groups of values with different roles; set arity on the preceding groups.
- Check **length** or **size()** when business logic requires a minimum or exact count.

A command is easy to use when each argument group has a clear role and help describes the input order. If users struggle to distinguish two positional argument groups, consider converting one group into a named option.

## References

- [Spring Shell 4.0.4 — Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html) — declaring **@Arguments**, multi-value collections, arity, options, and positional arguments.
- [Spring Shell 4.0.4 API — Arguments](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Arguments.html) — valid parameter types, **arity**, and **description** attributes.
- [Spring Shell v4 Migration Guide — Command option arity changes](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide#command-option-arity-changes) — changes from option arity in 3.x to multi-valued positional arguments in 4.x.
- [Spring Shell 4.0.2 — Add ability to specify argument arity](https://github.com/spring-projects/spring-shell/commit/a72c76e5e4b0cc388e6a95f0c500f2d3c7b6fb03) — adding **@Arguments.arity** and test examples splitting positional argument groups.
- [Spring Shell 4.0.2 release notes](https://github.com/spring-projects/spring-shell/releases/tag/v4.0.2) — release adding arity support for multi-valued arguments.
