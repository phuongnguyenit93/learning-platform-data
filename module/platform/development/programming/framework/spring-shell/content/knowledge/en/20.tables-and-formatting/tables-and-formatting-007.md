# Table Package Changes When Integrated into JLine in 4.x

When upgrading Spring Shell from 3.x to 4.x, table-building classes keep their familiar roles, but their packages and containing module changed. APIs that previously lived in **org.springframework.shell.table** within the **spring-shell-table** module moved to **org.springframework.shell.jline.tui.table** in the **spring-shell-jline** module.

This change is tied to Spring Shell 4 separating JLine from the core module. **spring-shell-core** no longer depends on JLine; applications wanting the JLine console must declare the JLine module. Because the table library is bundled into that module, applications using the Table API also need the corresponding dependency.

This lesson focuses on migrating imports, updating dependencies, and continuing to build tables with **TableModel**, **TableModelBuilder**, **TableBuilder**, and **Table** in Spring Shell 4.x.

## 1. What Changed in Spring Shell 4?

In Spring Shell 3.x, the table API was packaged separately:

~~~text
Module: spring-shell-table
Package: org.springframework.shell.table
~~~

Starting in Spring Shell 4, the table module was merged into the JLine integration module:

~~~text
Module: spring-shell-jline
Package: org.springframework.shell.jline.tui.table
~~~

This is a module location and Java namespace change. Core classes such as **Table**, **TableBuilder**, **TableModel**, **TableModelBuilder**, **BorderStyle**, and **Tables** remain Spring Shell components, imported from the new package.

| Component | Spring Shell 3.x | Spring Shell 4.x |
|---|---|---|
| Artifact containing table API | spring-shell-table | spring-shell-jline |
| Table API package | org.springframework.shell.table | org.springframework.shell.jline.tui.table |
| Table class | org.springframework.shell.table.Table | org.springframework.shell.jline.tui.table.Table |
| TableBuilder class | org.springframework.shell.table.TableBuilder | org.springframework.shell.jline.tui.table.TableBuilder |
| TableModel class | org.springframework.shell.table.TableModel | org.springframework.shell.jline.tui.table.TableModel |
| TableModelBuilder class | org.springframework.shell.table.TableModelBuilder | org.springframework.shell.jline.tui.table.TableModelBuilder |
| BorderStyle class | org.springframework.shell.table.BorderStyle | org.springframework.shell.jline.tui.table.BorderStyle |

Spring Shell 4 also decouples JLine from core. Core can run with **SystemShellRunner** and Java Console without JLine. If you need the JLine console or Spring Shell's Table API, add **spring-shell-jline**.

## 2. Updating Dependencies

### 2.1. Gradle

In Spring Shell 3.x projects, the table dependency was often declared separately:

~~~gradle
dependencies {
    implementation("org.springframework.shell:spring-shell-table")
}
~~~

When moving to Spring Shell 4.x, remove the old module dependency and declare the JLine module:

~~~gradle
dependencies {
    implementation("org.springframework.shell:spring-shell-jline")
}
~~~

### 2.2. Maven

With Maven, the dependency in Spring Shell 4.x looks like:

~~~xml
<dependency>
    <groupId>org.springframework.shell</groupId>
    <artifactId>spring-shell-jline</artifactId>
</dependency>
~~~

Use the Spring Shell BOM or Spring Boot dependency management to keep versions aligned. Do not pin a separate JLine version manually when Spring Shell already manages a compatible version.

Spring Shell 4 is based on Spring Framework 7 and supports Spring Boot 4 and later. If an application is still on Spring Boot 3, plan the platform upgrade before migrating fully to Spring Shell 4.

### 2.3. Core No Longer Pulls In JLine Automatically

In Spring Shell 3, applications could implicitly receive JLine through transitive dependencies. In 4.x, do not rely on that:

- **spring-shell-core** provides the command model and shell core, with no JLine dependency.
- **spring-shell-jline** provides JLine integration and Spring Shell's table APIs.
- A standalone **spring-shell-table** module is no longer where the table API lives in the 4.x architecture.

If an application uses only the standard JDK console and does not need Spring Shell's Table API, you can omit the JLine module. If you need tables from the new package, **spring-shell-jline** must be on the classpath.

## 3. Migrating Imports from 3.x to 4.x

For table classes, the primary migration rule is updating the root package:

~~~java
// Spring Shell 3.x
import org.springframework.shell.table.Table;
import org.springframework.shell.table.TableBuilder;
import org.springframework.shell.table.TableModel;
import org.springframework.shell.table.TableModelBuilder;
import org.springframework.shell.table.BorderStyle;
import org.springframework.shell.table.BorderSpecification;
import org.springframework.shell.table.CellMatcher;
import org.springframework.shell.table.Formatter;
import org.springframework.shell.table.Aligner;
import org.springframework.shell.table.SizeConstraints;
import org.springframework.shell.table.TextWrapper;
import org.springframework.shell.table.Tables;
~~~

~~~java
// Spring Shell 4.x
import org.springframework.shell.jline.tui.table.Table;
import org.springframework.shell.jline.tui.table.TableBuilder;
import org.springframework.shell.jline.tui.table.TableModel;
import org.springframework.shell.jline.tui.table.TableModelBuilder;
import org.springframework.shell.jline.tui.table.BorderStyle;
import org.springframework.shell.jline.tui.table.BorderSpecification;
import org.springframework.shell.jline.tui.table.CellMatcher;
import org.springframework.shell.jline.tui.table.Formatter;
import org.springframework.shell.jline.tui.table.Aligner;
import org.springframework.shell.jline.tui.table.SizeConstraints;
import org.springframework.shell.jline.tui.table.TextWrapper;
import org.springframework.shell.jline.tui.table.Tables;
~~~

Other classes in the table package follow the same rule, including **ArrayTableModel**, **BeanListTableModel**, **CellMatchers**, **AbsoluteWidthSizeConstraints**, **AutoSizeConstraints**, **NoWrapSizeConstraints**, **MapFormatter**, **SimpleHorizontalAligner**, and **SimpleVerticalAligner**.

Do not change these classes' package to **org.jline**. The new package still belongs to Spring Shell; the **jline.tui** segment indicates that the table API resides in the JLine integration module.

## 4. Building Tables with TableModelBuilder and TableBuilder

The table model separates data from presentation:

- **TableModel** provides row counts, column counts, and cell values.
- **TableModelBuilder** constructs a TableModel row by row and value by value.
- **TableBuilder** configures borders, formatters, sizing, wrapping, and alignment.
- **Table** holds the model along with presentation strategies and produces the output string via render.

The following example uses the new Spring Shell 4 package:

~~~java
import org.springframework.shell.jline.tui.table.BorderStyle;
import org.springframework.shell.jline.tui.table.Table;
import org.springframework.shell.jline.tui.table.TableBuilder;
import org.springframework.shell.jline.tui.table.TableModel;
import org.springframework.shell.jline.tui.table.TableModelBuilder;
import org.springframework.stereotype.Component;

@Component
public class ProjectTableFactory {

    public String renderProjects() {
        TableModel model = new TableModelBuilder<String>()
                .addRow()
                    .addValue("ID")
                    .addValue("Project Name")
                    .addValue("Status")
                .addRow()
                    .addValue("42")
                    .addValue("Learning Platform")
                    .addValue("Running")
                .addRow()
                    .addValue("57")
                    .addValue("CLI Toolkit")
                    .addValue("Testing")
                .build();

        Table table = new TableBuilder(model)
                .addHeaderBorder(BorderStyle.oldschool)
                .build();

        return table.render(100);
    }
}
~~~

**TableModelBuilder** starts a new row with **addRow()**; subsequent **addValue()** calls populate values for that row. **build()** returns the TableModel. Then **TableBuilder** takes the model, adds a header border, and builds the Table.

The **render(100)** method takes the total available width in character columns. Choose this value based on the terminal or layout the application intends to support. Do not assume the table automatically knows the window width unless the application passes it in.

## 5. Using Tables in Spring Shell 4 Commands

A command can return the rendered table string:

~~~java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
class ProjectCommands {

    private final ProjectTableFactory tableFactory;

    ProjectCommands(ProjectTableFactory tableFactory) {
        this.tableFactory = tableFactory;
    }

    @Command(
            name = "project-list",
            description = "Display the list of projects."
    )
    public String list() {
        return tableFactory.renderProjects();
    }
}
~~~

The command is responsible only for invoking the table builder component and returning the rendered content. You can isolate data retrieval into an application service and pass the result list to the factory for easier testing.

If a command needs to stream multiple output parts over time, you can use **CommandContext.outputWriter()**. For a single table result, returning a String is usually cleaner and avoids both writing to the writer and returning the same content.

## 6. Formatting Strategies Remain Available in the New Package

The table API supports multiple processing steps to turn data into display lines:

| Component | Role |
|---|---|
| **Formatter** | Converts a raw value into cell text content |
| **SizeConstraints** | Determines minimum and maximum cell width |
| **TextWrapper** | Wraps or crops content when cell width is constrained |
| **Aligner** | Aligns content left, center, right, or vertically |
| **CellMatcher** | Selects cells or columns to receive a strategy |
| **BorderStyle** | Chooses the character set used to draw borders |
| **BorderSpecification** | Specifies which border edges apply to cells |

When creating **TableBuilder** with only a model, the default strategies will:

- Use **toString()** to format values.
- Attempt to make maximum use of available space for cells.
- Break lines at whitespace when sizing.
- Wrap text at spaces.
- Left-align content.

These defaults work well for simple tables. For complex data, specify custom formatters, size constraints, wrappers, or aligners for cells that need different presentation.

## 7. Choosing a Terminal-Compatible Border Style

**BorderStyle** provides built-in border styles:

| Style | Characteristics | When to use |
|---|---|---|
| **oldschool** | Uses common ASCII characters such as pipes and dashes | Terminals with limited fonts or environments where box-drawing support is uncertain |
| **fancy_light** | Uses light box-drawing characters | Modern terminal interfaces |
| **fancy_heavy** | Uses heavy box-drawing characters | When strong border emphasis is desired |
| **fancy_double** | Uses double-line borders | Tables needing strong visual separation |
| **air** | Uses whitespace to separate columns | Compact tables with minimal line art |

Example:

~~~java
Table table = new TableBuilder(model)
        .addHeaderBorder(BorderStyle.fancy_light)
        .build();
~~~

Fancy styles use Unicode box-drawing characters. Check target fonts, encoding, and terminal emulators. If the runtime environment cannot render those glyphs, use **oldschool** to preserve readability.

## 8. Width Limits and Wrapping

The Table API renders the table to the supplied width:

~~~java
String output = table.render(80);
~~~

Width must account for content, padding, and border characters. If set too small, content can wrap into many lines; if set too large, the table can overflow the terminal.

Key notes:

- **AutoSizeConstraints** tries to find a fitting width range and can break lines at whitespace.
- **NoWrapSizeConstraints** preserves the longest line, which can make the table wider than the terminal.
- **AbsoluteWidthSizeConstraints** assigns a fixed width to cells.
- **TextWrapper** governs how content is wrapped or cropped.
- Content without spaces, such as URLs or long codes, may not wrap as users expect.

When tables display Vietnamese text, test with Unicode diacritics and real terminal fonts. Character display width does not always equal the Java String UTF-16 code unit count. Avoid padding alignment manually with **String.length()** before passing data into the Table API.

## 9. Step-by-Step Legacy Code Migration

When upgrading a project currently on Spring Shell 3.x, proceed step by step:

1. Upgrade the platform baseline to Spring Boot 4 and Spring Framework 7 as required by Spring Shell 4.
2. Remove the old **spring-shell-table** dependency.
3. Add **spring-shell-jline** if the application needs JLine or the Table API.
4. Change imports from **org.springframework.shell.table** to **org.springframework.shell.jline.tui.table**.
5. Keep table class names as-is and review imports for all types used, including formatters, matchers, aligners, and size constraints.
6. Recompile to catch any remaining old classes or packages.
7. Run table tests with empty data, long values, Unicode, and varying terminal widths.
8. Verify which runner the application uses; Spring Shell 4 has **SystemShellRunner** using Java Console and **JLineShellRunner** using the JLine module.

Common import diff example:

~~~diff
- import org.springframework.shell.table.Table;
- import org.springframework.shell.table.TableBuilder;
- import org.springframework.shell.table.TableModelBuilder;
+ import org.springframework.shell.jline.tui.table.Table;
+ import org.springframework.shell.jline.tui.table.TableBuilder;
+ import org.springframework.shell.jline.tui.table.TableModelBuilder;
~~~

You do not need to rewrite all model-building logic just because packages changed. First, update dependencies and imports; then address any other API differences surfaced by the compiler or tests.

## 10. Common Errors During Package Migration

| Symptom | Cause | Fix |
|---|---|---|
| Package org.springframework.shell.table not found | Code still imports the 3.x package | Switch to org.springframework.shell.jline.tui.table |
| Artifact spring-shell-table not found | Table module was merged into the JLine module | Use spring-shell-jline |
| Table API missing from classpath | Only spring-shell-core is declared | Add spring-shell-jline if you need the table API |
| Imports from org.jline fail to compile | Confused Spring Shell's table package with direct JLine APIs | Import table classes from org.springframework.shell.jline.tui.table |
| Code uses SystemShellRunner without Table API | Core does not pull in JLine | Add the JLine module or pick another table library |
| Table overflows terminal | Render width passed is too large or NoWrapSizeConstraints is used | Compute width from terminal and choose an appropriate wrapper |
| Long content does not wrap | String lacks word boundaries or uses no-wrap | Supply an appropriate TextWrapper or bound content |
| Table border glyphs show as boxes/squares | Font or terminal lacks box-drawing glyphs | Use BorderStyle.oldschool or check the font |
| Vietnamese columns misalign | Measuring strings by code unit count | Use the Table API and verify display width in the terminal |
| Table displays unwanted object string | Default formatter calls toString() | Register a custom Formatter for that type |

## 11. Post-Upgrade Testing

Tests should verify dependencies, models, and rendered appearance:

1. **Dependency:** the application compiles with spring-shell-jline and no longer depends on the old spring-shell-table module.
2. **Imports:** all table classes are referenced from the new package.
3. **Model:** row counts, column counts, and cell values match input data.
4. **Header:** header borders and column ordering are preserved as intended.
5. **Empty data:** empty tables or header-only views behave according to application rules.
6. **Null:** null cells do not trigger formatter errors and render consistently.
7. **Long text:** long content wraps or crops properly.
8. **Unicode:** Vietnamese text, combining marks, and non-BMP characters do not skew columns.
9. **Terminal width:** test across multiple render widths, including narrow windows.
10. **Border style:** test both oldschool and fancy styles on target terminals.
11. **Command integration:** commands return or write the exact table string without mixing unintended messages.
12. **Runner:** confirm the application uses the right runner and JLine dependency is loaded when required.

Keep golden output tests for critical tables. When upgrading Spring Shell or JLine versions, compare outputs to catch changes in wrapping, borders, or alignment.

## 12. Migration Checklist

- [ ] Switched dependency from spring-shell-table to spring-shell-jline.
- [ ] Updated all org.springframework.shell.table imports.
- [ ] Verified Table, TableBuilder, TableModel, and TableModelBuilder classes.
- [ ] Verified BorderStyle, BorderSpecification, and CellMatcher.
- [ ] Verified Formatter, Aligner, SizeConstraints, and TextWrapper.
- [ ] Used Spring Shell dependency management to keep versions compatible.
- [ ] Selected SystemShellRunner or JLineShellRunner as needed.
- [ ] Tested render width and wrapping.
- [ ] Checked fonts and Unicode box drawing.
- [ ] Ran tests with realistic data and target terminals.

The core takeaway of this migration is that the table API still belongs to Spring Shell, but now lives in the JLine integration module. Once dependencies and packages are updated properly, most model-building and TableBuilder configuration code continues to work; verify the remainder through compilation and testing on real terminals.

## References

- [Spring Shell v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide) — spring-shell-table module merged into spring-shell-jline and table package moved to org.springframework.shell.jline.tui.table.
- [Spring Shell 4.0.4 API — Package org.springframework.shell.jline.tui.table](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/package-summary.html) — list of classes and interfaces in the new table API.
- [Spring Shell 4.0.3 API — Table](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/Table.html) — model and render method for available width.
- [Spring Shell 4.0.3 API — TableBuilder](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/TableBuilder.html) — border configuration and building a Table.
- [Spring Shell 4.0.4 API — TableModelBuilder](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/TableModelBuilder.html) — adding rows, adding values, and creating a TableModel.
- [Spring Shell 4.0.4 API — BorderStyle](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/BorderStyle.html) — ASCII and Unicode box-drawing border styles.
- [Spring Shell 4.0.3 API — Tables](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/Tables.html) — table configuration utilities, including key-value Map display.
- [Spring Shell 4.0.3 API — TableModel](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/TableModel.html) — contract for retrieving row counts, column counts, and cell values.
- [Spring Shell 4.0.3 API — TableBuilder CellMatcherStub](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/TableBuilder.CellMatcherStub.html) — per-cell customization of formatter, aligner, wrapper, and size constraints.
