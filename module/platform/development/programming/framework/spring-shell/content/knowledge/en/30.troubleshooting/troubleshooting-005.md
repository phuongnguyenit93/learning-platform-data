# Options Not Receiving Values Due to Quoting, Escaping, Arity, or Declared Names

A Spring Shell command may match the right command name yet leave an option parameter empty, truncate it at a space, misbind another argument, or report that the option has no value. The cause usually lies in how the parser tokenizes input, how quotes and escapes are placed, how many tokens an option is allowed to consume, or a mismatch between the supplied option name and its declaration.

Spring Shell 4 uses its own parser for command syntax. The parser processes the input string before Spring binds options to method parameters. Therefore, you need to identify whether the failure occurs during parsing, option-name resolution, or type conversion. Looking only at the final parameter value inside the method is usually not enough to distinguish these three cases.

This guide uses Spring Shell 4.0.4 as the baseline. Several differences in option arity and naming are breaking changes when upgrading from Spring Shell 3.x to 4.x.

## 1. Identify the Symptom Before Fixing

| Symptom | Cause to Check First |
|---|---|
| Value keeps only the part before the space | Whole value is not quoted or an outer shell processed quotes |
| Value has incorrect quotes or backslashes | Improper escaping or running a version with a parser bug |
| Parser reports missing option value | Missing token after option, next token parsed as another option, or wrong option name |
| Option always receives its default value | Option was not recognized, not passed, or declared under another name |
| Second value in a list becomes an argument | Using a single-value option while expecting 3.x-style option arity |
| Boolean value behaves unexpectedly | Confusion between a boolean flag and a String option |
| Type conversion error reported | Parser extracted the value, but it cannot convert to the parameter type |
| Option not recognized | Wrong short/long name, legacy alias no longer declared, or typo |

Start with a simple value like **hello** to confirm the option works first. Then introduce spaces, quotes, backslashes, multiple tokens, and complex types one step at a time. Changing one factor per test quickly isolates the cause.

## 2. Check the Declared Option Name

In Spring Shell 4, options are declared with **@Option** on method parameters. **shortName** is a single character; **longName** is the full name. The name must match the syntax entered by the user.

Example:

~~~java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class TaskCommands {

    @Command(name = "task create", description = "Create a task.")
    public String create(
            @Option(shortName = 't', longName = "title", required = true)
            String title,
            @Option(shortName = 'p', longName = "priority", defaultValue = "normal")
            String priority,
            @Option(longName = "verbose")
            boolean verbose) {

        return "title=" + title
                + ", priority=" + priority
                + ", verbose=" + verbose;
    }
}
~~~

With this declaration:

| Input Name | Valid? | Reason |
|---|---|---|
| **--title** | Yes | Matches longName |
| **-t** | Yes | Matches shortName |
| **--priority** | Yes | Matches longName |
| **-p** | Yes | Matches shortName |
| **--t** | No | shortName does not use a double-dash prefix |
| **-title** | No | longName does not use a single-dash prefix |
| **--name** | No | No option named name exists |
| **-tp** | No | Short options cannot be bundled |

Spring Shell 4 supports only one short name and one long name per option. If Spring Shell 3 code previously declared multiple aliases via **shortNames(...)** or **longNames(...)**, those extra aliases do not automatically carry over to version 4.

For example, an old declaration had **--title**, **--name**, and **-t**. After migration, if only **longName = "title"** and **shortName = 't'** remain, invocations using **--name** will no longer be recognized. Update scripts, documentation, and completions to match the new names.

## 3. Use the Correct Value Assignment Syntax

Spring Shell 4 supports two forms for long options and two forms for short options:

~~~text
task create --title=Quarterly
task create --title Quarterly
task create -t=Quarterly
task create -t Quarterly
~~~

For values without spaces, both forms are easy to read. If an option takes a value containing spaces, quote the entire value:

~~~text
task create --title="Quarterly report"
task create --title='Quarterly report'
task create -t="Quarterly report"
task create -t 'Quarterly report'
~~~

In all four cases, the method receives **Quarterly report**. The surrounding quotes are not included in the value.

Do not run the option name and value together without an equals sign or space:

~~~text
task create --titleQuarterly
~~~

The parser cannot guess where the option name ends and the value begins. Use **--title=Quarterly** or **--title Quarterly**.

## 4. Quote the Entire Value When It Contains Spaces

Spring Shell splits input into tokens on whitespace. If an option value contains spaces, wrap the entire value in quotes:

~~~text
task create --title="Q1 Status Report"
~~~

If you omit the quotes:

~~~text
task create --title=Q1 Status Report
~~~

the parser may interpret **Q1** as the option value and **Status Report** as the following tokens. Consequently, the method receives only part of the value while the rest may bind as arguments or cause the command to fail.

Quotes are stripped only when they enclose the entire value. For example:

~~~text
task create --title=prefix"inside"value
~~~

Quotes in the middle of a string are kept as literal characters; they do not join parts together the way outer quotes do.

This rule also applies to positional arguments:

~~~text
task search "database connection error"
~~~

If a parameter represents a single value containing spaces, quote the entire argument or option value.

## 5. Choose the Right Quote Type

Spring Shell supports both single and double quotes. Use the opposite quote style to enclose an inner quote:

~~~text
task create --title="I'm here"
task create --title='He said "Done"'
~~~

The values received are respectively:

~~~text
I'm here
He said "Done"
~~~

If the content must contain the same quote character used to enclose it, escape that inner quote with a backslash:

~~~text
task create --title="He said \"Done\""
task create --title='I\'m here'
~~~

Parsed values:

~~~text
He said "Done"
I'm here
~~~

If the value must contain a literal backslash inside a quoted region, escape it as two backslashes:

~~~text
task create --path="C:\\work\\reports\\q1.txt"
~~~

Received value:

~~~text
C:\work\reports\q1.txt
~~~

Escape sequences are only processed inside quoted regions. A backslash outside quotes does not behave the same way as a backslash inside a quoted value.

## 6. Do Not Leave Quotes Unclosed

Input with unbalanced quotes is rejected by the parser:

~~~text
task create --title="Q1 Status Report
~~~

This command is missing its closing double quote. Check:

- Are the opening and closing quotes of the same type?
- Was the closing quote accidentally escaped?
- Were curly/smart quotes like **“ ”** or **‘ ’** used instead of ASCII quotes?
- Did a script split the line in the middle of a quoted string?
- Did an outer shell strip or alter the quotes before Spring Shell received the input?

Spring Shell only receives and parses the string passed by the runner to the parser. If characters were already altered earlier, adjusting syntax inside Spring Shell will not fix it.

## 7. Distinguish the Spring Shell Parser from the OS Shell

When typing commands directly at the Spring Shell prompt, the parser receives the line from the interactive shell. When launching the JAR from Bash, PowerShell, CMD, or a script, the OS shell processes quoting before the JVM receives the arguments.

There may therefore be two layers of interpretation:

1. Bash, PowerShell, or CMD splits the command line and passes arguments to the JVM.
2. Spring Shell parses command syntax via the application's runner and parser.

Do not copy a line verbatim from the REPL into Bash or PowerShell and assume identical results. Test both execution paths if your CLI supports both interactive and automated usage.

When using **ProcessBuilder** in Java tests, each element in the argument list is a separate argument and no OS shell parses the strings automatically. Do not wrap individual elements in Bash or CMD quotes just to preserve spaces. Write process-level tests with the exact runner your application ships with.

For example, if a wrapper builds a command-line string dynamically, inspect how it quotes values containing spaces on each OS. Bash, PowerShell, and CMD do not share the same escaping rules.

## 8. Check Boolean Options

An option declared as **boolean** or **Boolean** can be invoked without a value:

~~~text
task create --verbose
~~~

This invocation sets **verbose = true**.

You can also pass a value explicitly:

~~~text
task create --verbose=true
task create --verbose=false
task create --verbose true
task create --verbose false
~~~

When using the space-separated form, the next token is consumed as the boolean value only if it is **true** or **false** (case-insensitive). If the next token is any other word, it remains treated as an argument.

Example:

~~~text
task create --verbose report
~~~

In this case, **report** is not a boolean literal, so it remains an argument. A user might expect the option to receive the value report, but the method actually receives **verbose = true** and the argument report is handled separately.

Non-boolean options require a value. Do not invoke a String option like a valueless flag:

~~~text
task create --title
~~~

Pass the value after an equals sign or a space.

Short options cannot be bundled. For example, **-abc** is not shorthand for the three flags **-a**, **-b**, and **-c**; write each option separately.

## 9. Check defaultValue and required

Option declarations can specify **required** and **defaultValue**:

~~~java
@Option(longName = "priority", defaultValue = "normal")
String priority
~~~

If the user omits the option, Spring Shell uses the declared default value. If the option is required:

~~~java
@Option(longName = "title", required = true)
String title
~~~

the parser/binder reports an error when the required option is missing.

When a method always receives **normal** even though the user passed **--priority=high**, check in order:

1. Does the option name in the command match longName or shortName?
2. Is the option declared on the right command method?
3. Did the invocation actually route to the intended command/subcommand?
4. Was the value split into an argument due to missing quotes?
5. Is a wrapper or custom parser modifying the input?
6. Is the method overwriting the bound value with a local fallback?

Do not conclude the parser is broken just because a variable holds its default value. First confirm whether the option was recognized and bound to the right parameter.

## 10. Check Arity Changes When Upgrading from Spring Shell 3 to 4

This is a frequent issue during version upgrades. Spring Shell 3 supported multi-value options via **OptionArity**, such as:

- **ZERO**
- **ZERO_OR_ONE**
- **EXACTLY_ONE**
- **ZERO_OR_MORE**
- **ONE_OR_MORE**

Spring Shell 4 removed option arity. An option represents a single named value. If legacy code used an option to capture a list of tokens, you cannot keep the same behavior merely by updating packages or annotations.

Example of the old assumption:

~~~text
task delete --ids 101 102 103
~~~

If **--ids** previously used multi-value arity, after upgrading the subsequent tokens are no longer collected into the option under the old rules. Extra tokens may be treated as positional arguments or fail during binding.

In Spring Shell 4, multi-value inputs are normally modeled as positional arguments using **@Arguments** on an array or collection:

~~~java
import java.util.List;

import org.springframework.shell.core.command.annotation.Arguments;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
public class TaskDeleteCommands {

    @Command(name = "task delete", description = "Delete tasks by ID.")
    public String delete(
            @Arguments(description = "List of task IDs", arity = 10)
            List<String> ids) {

        if (ids.isEmpty()) {
            return "At least one task ID is required.";
        }
        return "Selected tasks count: " + ids.size();
    }
}
~~~

Corresponding invocation:

~~~text
task delete 101 102 103
~~~

**@Arguments** accepts an array or collection. Without arity, it collects the remaining arguments. When arity is set, that number caps the maximum tokens collected; remaining tokens are processed as separate arguments or options. Arity here does not automatically enforce a minimum or exact business count. If you need strictly two values, validate the collection size inside the command.

If you must retain a named syntax such as **--ids**, design that option as a single value—such as a string with a clearly documented delimiter format—and parse and validate it in your service. Do not assume Spring Shell 4 will collect multiple tokens after an option the way Spring Shell 3 did.

## 11. Distinguish Single-Value Options from Multi-Value Arguments

In Spring Shell 4:

| Need | Declaration |
|---|---|
| A single task title string | **@Option** or **@Argument** of type String |
| A count | **@Option** of type int or long |
| An enum value | **@Option** of enum type |
| A file path | **@Option** of type Path |
| A list of positional tokens | **@Arguments** on a List or array |
| A bounded number of tokens | **@Arguments(arity = n)** |

Do not use **@Arguments** expecting it to collect multiple values for a named option. It binds positional arguments. If business syntax requires a multi-value option, consider changing the syntax or using a single-value format with custom parsing.

## 12. Check Data Types After the Parser Extracts the Value

Sometimes an option is parsed properly yet the method still fails to receive the expected value due to conversion or validation:

~~~java
@Command(name = "task limit")
public String limit(
        @Option(longName = "count", required = true) int count) {
    return "count=" + count;
}
~~~

Invocations:

~~~text
task limit --count=5
task limit --count=abc
~~~

The first command converts cleanly to an integer. The second has a value token, but it cannot be converted to **int**. This is a conversion error, not a quoting or option-naming issue.

When diagnosing:

- Temporarily use **String** to confirm the parser extracted the exact text.
- Once verified, restore the target domain type.
- Inspect conversion/validation error messages separately.
- Do not change all parameters to String in production code just to dodge conversion errors.

For enums, confirm the value name exists and follows conversion rules. For Path or numeric types, check that the value is well-formed and within allowed bounds.

## 13. Use help to Verify the Declaration

Before experimenting with quoting variations, inspect help for that exact command:

~~~text
help task create
task create --help
~~~

Check:

- Command and subcommand names.
- Each option's short name and long name.
- Whether the option is required or has a default value.
- Data type or value description.
- Positional arguments and argument lists.

If help does not display the option as expected, the issue may lie in command registration, component scanning, or annotation declarations rather than user input syntax.

In Spring Shell 4, **@Option** provides attributes **shortName**, **longName**, **description**, **required**, and **defaultValue**. Confirm the method belongs to a Spring-managed bean and the command is registered.

## 14. Quickly Inspect the Actual Value Received by the Method

When you need to confirm what value the parser bound, you can create a temporary diagnostic command in development:

~~~java
@Command(name = "debug option")
public String debugOption(
        @Option(longName = "message") String message) {

    if (message == null) {
        return "message=null";
    }
    return "message-present=true, length=" + message.length();
}
~~~

Test inputs:

~~~text
debug option --message=hello
debug option --message="hello world"
debug option --message="He said \"Hi\""
debug option --message='C:\\work\\file.txt'
~~~

Only print length or presence if the value might contain tokens, passwords, or sensitive data. Do not write raw option values to production logs just for troubleshooting.

After verifying parser and binder behavior, remove the temporary debug command or restrict it to a development profile.

## 15. Check Parser Version and the Escaped Quote Bug

Spring Shell 4.0.4 includes a fix for issue **#1374**, involving incorrect handling of escaped quotes in **DefaultCommandParser**.

If the application is running Spring Shell 4.0.3 or earlier and values containing escaped quotes are truncated, retain stray characters, or cause the parser to misread tokens:

1. Record the smallest input that reproduces the issue.
2. Re-run the same input with both single and double quotes.
3. Verify the backslash before the quote follows syntax rules.
4. Upgrade to Spring Shell 4.0.4 or a newer compatible patch release.
5. Re-run parser tests against the exact runtime version the application ships.

Do not pile on multiple escaping workarounds before checking the version. A string double-escaped to dodge an old bug can become corrupted data on the fixed version.

## 16. When Is Customizing CommandParser Needed?

Spring Shell 4 provides **CommandParser** and the default implementation **DefaultCommandParser**. The default parser supports the option, argument, quoting, and escaping syntax described above.

Consider a custom parser only when the application genuinely needs a different grammar, for example:

- Supporting legacy option syntax from an older system.
- Requiring special quoting rules incompatible with the default parser.
- Transforming a specialized input format before creating ParsedInput.

A custom parser is registered as a bean in the application context. Before replacing the parser, verify the problem does not stem from option names, old arity declarations, a version bug, or the OS shell layer.

A custom parser must consistently handle command names, options, arguments, quoting, and syntax errors. If you only need to support an old alias or a list format, it is usually better to handle conversion in a wrapper or at the command layer rather than replacing the whole parser.

## 17. Reproduction Test Matrix

After fixing, re-run the following cases on the exact Spring Shell version and runner you ship:

| Group | Input | Expected Result |
|---|---|---|
| Long name | **--title=hello** | Option binds properly |
| Long name with spaces | **--title="hello world"** | Receives full string |
| Short name | **-t=hello** | Option binds properly |
| Short name with spaces | **-t "hello world"** | Receives full string |
| Single quotes | **--title='hello world'** | Outer quotes stripped |
| Double quotes | **--title="hello world"** | Outer quotes stripped |
| Nested opposite quotes | **--title='He said "Hi"'** | Inner quotes preserved |
| Escaped double quotes | **--title="He said \"Hi\""** | Literal double quotes preserved |
| Escaped backslash | **--path="C:\\work\\file.txt"** | Literal backslashes preserved |
| Unbalanced quotes | **--title="hello** | Parser reports error |
| Unknown option | **--name=hello** | Reports undeclared option |
| Boolean flag | **--verbose** | Value is true |
| Boolean false | **--verbose=false** | Value is false |
| Boolean token after option | **--verbose false** | Value is false |
| Bundled short options | **-abc** | Not treated as three options |
| Wrong type value | **--count=abc** for int | Conversion error reported |
| 3.x multi-token option | **--ids 1 2 3** | Do not expect the option to collect all three tokens in v4 |
| Multi-token arguments | **task delete 1 2 3** with @Arguments | Collection receives tokens up to arity |
| External runner | Run from Bash/PowerShell/ProcessBuilder | Result matches actual argv passed |

## 18. Ordered Troubleshooting Procedure

When users report an option is not receiving its value, follow these steps in order:

1. Open help and confirm the declared option name.
2. Try a simple value without spaces: **--option=value**.
3. Try the space-separated form: **--option value**.
4. Wrap the entire value containing spaces in quotes.
5. Try switching quote styles and escaping inner quotes properly.
6. Check whether any token begins with a dash, causing the parser to treat it as another option.
7. Confirm whether the parameter is boolean or a regular value type.
8. Check whether the option relied on multi-value arity from old Spring Shell 3 code.
9. Verify short/long names and aliases were properly migrated to Spring Shell 4.
10. Check type conversion and Bean Validation after parsing.
11. Check the library version, especially the escaped-quote fix in 4.0.4.
12. If only external runners fail, inspect Bash/PowerShell/CMD quoting and how argv is passed.
13. Write a custom CommandParser only when the default grammar truly cannot meet requirements.

## 19. Common Errors

| Error | Cause | Resolution |
|---|---|---|
| Value truncated at space | Entire value was not quoted | Wrap with single or double quotes |
| Quotes remain in value | Quotes do not enclose the entire string | Place quotes at the start and end of the value |
| Inner quotes stripped | Same quote type as outer quotes not escaped | Escape with a backslash |
| Backslashes lost | Backslashes inside quotes not escaped | Use two backslashes per literal backslash |
| Parser reports quote error | Missing closing quote or closing quote accidentally escaped | Check quote pairs and backslashes |
| Option not recognized | Wrong declared name or using legacy alias | Check @Option shortName/longName |
| Option always has default | Option omitted or name mismatch | Check help and actual command syntax |
| Second value excluded from option | Expecting 3.x-style option arity | Switch to @Arguments or design a single-value option |
| Boolean unexpectedly true | Flag passed without value or next token is not true/false | Pass --flag=false explicitly |
| Short options fail | Multiple short options bundled | Write each short option separately |
| Leading-dash value misinterpreted | Token looks like the next option | Use --key=-value to keep value in the same token |
| Error occurs only outside REPL | OS shell processed quotes before JVM | Test runners and wrappers per OS |
| Escaped quotes fail on older release | DefaultCommandParser bug fixed in 4.0.4 | Upgrade version and run regression tests |
| Method receives string but conversion fails | Parameter type does not match value | Inspect converters and validation |

## 20. Checklist Before Concluding the Parser Is Broken

- [ ] Input option name matches shortName or longName exactly.
- [ ] Option has at most one short name and one long name per Spring Shell 4.
- [ ] Form --key=value or --key value is written correctly.
- [ ] Values containing spaces are quoted completely.
- [ ] Nested quotes are escaped with the matching rule.
- [ ] Literal backslashes are escaped inside quoted strings.
- [ ] No unclosed opening quotes exist.
- [ ] Boolean options are distinguished from options requiring values.
- [ ] Short options are not bundled together.
- [ ] Spring Shell 3 option arity is not expected to work in v4.
- [ ] Positional lists are declared with @Arguments.
- [ ] Parsed values can convert to the parameter type.
- [ ] Spring Shell version checked, especially the escaped-quote fix in 4.0.4.
- [ ] REPL and OS-invoked runners tested separately.
- [ ] CommandParser customized only when a different grammar is truly necessary.

When an option fails to receive its value, trace from the declared name down to the tokens the parser actually sees. Proper quoting keeps a space-containing value in one token; arity controls how many tokens are collected; shortName and longName determine whether the parser recognizes the option. Separating these stages clearly helps pinpoint the root cause quickly without mis-editing business logic.

## References

- [Spring Shell 4 — Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html) — option/argument syntax, quoting, escaping, booleans, and parser behavior.
- [Spring Shell 4 API — @Option](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Option.html) — declaring shortName, longName, required, and defaultValue.
- [Spring Shell 4 API — @Arguments](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Arguments.html) — collecting positional arguments into arrays or collections and bounding arity.
- [Spring Shell 4 API — CommandParser](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandParser.html) — parser contract for customizing grammar.
- [Spring Shell 4 API — CommandContext](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandContext.html) — accessing parsed options and arguments in commands.
- [Spring Shell v4 Migration Guide — Command option arity changes](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide#command-option-arity-changes) — why v3 option arity was replaced by positional arguments in v4.
- [Spring Shell issue #1263](https://github.com/spring-projects/spring-shell/issues/1263) — option arity changes and migrating to @Arguments.
- [Spring Shell release v4.0.4](https://github.com/spring-projects/spring-shell/releases/tag/v4.0.4) — fix #1374 for escaped quotes in DefaultCommandParser.
- [Spring Shell issue #1374](https://github.com/spring-projects/spring-shell/issues/1374) — reported parser bug handling escaped quotes.