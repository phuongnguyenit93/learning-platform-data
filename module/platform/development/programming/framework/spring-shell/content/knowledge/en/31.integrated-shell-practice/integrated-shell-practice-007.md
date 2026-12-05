# Displaying a Result Table That Adapts to Terminal Width

A command that lists releases may run in many environments: a developer's wide terminal, a narrow terminal pane inside an IDE, an SSH session, a container, or a CI pipeline. Always printing the same six-column table can cause line wrapping, cut-off columns, or unreadable output when the terminal is only 60 characters wide. Showing only three columns, on the other hand, deprives wide-terminal users of useful information.

In this practice exercise, we build a deployment list command to display recent releases. The table adjusts its column count based on terminal width: wide terminals show full details, medium terminals hide less critical columns, narrow terminals keep only core fields, and very narrow terminals switch to a single-line summary per release.

The application uses Spring Shell 4.0.4 and JLine. We read the width from JLine Terminal, allow users to override it via the --width option, build the table data with TableModelBuilder, and render it with TableBuilder.

## 1. Expected Outcome

Once complete, the command can be invoked as follows:

~~~text
deployment list
deployment list --width 120
deployment list --width 80
deployment list --width 45
~~~

The output adapts to width:

| Width | Presentation |
|---:|---|
| 120 columns or more | ID, application, status, environment, deployer, and revision |
| 90–119 columns | ID, application, status, and environment |
| 60–89 columns | ID, application, and status |
| Under 60 columns | One summary line per deployment |

Users still invoke the exact same command. Layout selection logic lives inside the renderer instead of scattering width conditionals across command handlers.

## 2. Architecture of the Practice Exercise

Separate data querying, layout decisions, and terminal integration into distinct responsibilities:

~~~mermaid
flowchart LR
    A["deployment list"] --> B["DeploymentCommands"]
    B --> C["JLine Terminal"]
    B --> D["DeploymentQuery"]
    D --> E["DeploymentRow list"]
    E --> F["DeploymentTableRenderer"]
    C --> G["Effective width"]
    G --> F
    F --> H["TableModelBuilder"]
    H --> I["TableBuilder"]
    I --> J["Table.render(width)"]
    J --> K["Command output"]
~~~

- DeploymentQuery fetches business data.
- DeploymentCommands receives options and reads terminal width.
- DeploymentTableRenderer chooses the column set and builds the table.
- TableModelBuilder constructs the data rows.
- TableBuilder configures borders and rendering rules.
- Table.render(width) produces the final string at the chosen width.

This separation allows testing the renderer without starting a terminal or connecting to a database.

## 3. Preparing Spring Shell 4.0.4 Dependencies

In Spring Shell 4, JLine integration is separated from core. The ASCII table API in this version resides in the org.springframework.shell.jline.tui.table package and is provided by the spring-shell-jline module.

If your application already uses a starter that includes JLine, do not add duplicate dependencies. If your application only includes spring-shell-core, add the JLine module:

~~~groovy
dependencies {
    implementation("org.springframework.shell:spring-shell-core")
    implementation("org.springframework.shell:spring-shell-jline")
}
~~~

Use the dependency management or BOM matching Spring Shell 4.0.4 so all modules share the same version.

Do not mix the legacy table package org.springframework.shell.table with the 4.x API in org.springframework.shell.jline.tui.table. The Spring Shell 4 migration guide notes that the table module was merged into the JLine module.

## 4. Reading Terminal Width with JLine

JLine provides the org.jline.terminal.Terminal interface. Spring Shell JLine auto-configuration registers a Terminal bean that commands can inject via constructor.

Terminal exposes getWidth() and getHeight(). For this exercise, we use getWidth() to determine how many columns are visible.

~~~java
import org.jline.terminal.Terminal;
import org.springframework.stereotype.Component;

@Component
class DeploymentCommands {

    private final Terminal terminal;

    DeploymentCommands(Terminal terminal) {
        this.terminal = terminal;
    }
}
~~~

If an application uses only Spring Shell core without the JLine module, the Terminal bean will not be available. Check dependencies before investigating injection errors.

Do not use System.console() as a substitute for JLine Terminal in an application configured with JLine. Those two APIs belong to different I/O models.

## 5. Determining the Effective Width

Width can come from the terminal or be passed directly via an option. The option is useful when:

- The user wants to force the table to render at a specific size.
- Tests need to verify 45-, 70-, 90-, or 120-column layouts deterministically.
- CI or scripts lack an interactive terminal.
- Logs are saved to artifacts and require a fixed-width layout.

Width resolution rules:

1. If the user passes --width, use that value.
2. Otherwise, read Terminal.getWidth().
3. If the terminal returns an invalid value, fall back to 100.
4. Clamp the value within a sensible range to prevent broken layouts.

~~~java
private static final int DEFAULT_WIDTH = 100;
private static final int MIN_WIDTH = 24;
private static final int MAX_WIDTH = 200;

private int resolveWidth(int requestedWidth) {
    if (requestedWidth != -1 && requestedWidth < MIN_WIDTH) {
        throw new IllegalArgumentException(
                "Width must be 24 columns or more.");
    }

    int width = requestedWidth > 0
            ? requestedWidth
            : terminal.getWidth();

    if (width <= 0) {
        width = DEFAULT_WIDTH;
    }

    return Math.min(width, MAX_WIDTH);
}
~~~

A value of -1 means read automatically from the terminal. Values of 0 or less than -1 are invalid input. If the terminal cannot report its size, the application uses the fallback rather than trying to render a zero-width table.

## 6. Creating the Release Data Model

Example data row with fields:

~~~java
record DeploymentRow(
        long id,
        String application,
        String status,
        String environment,
        String owner,
        String revision) {
}
~~~

A query service returns the latest list:

~~~java
import java.util.List;

interface DeploymentQuery {

    List<DeploymentRow> findLatest();
}
~~~

In a real application, the implementation might call a repository, REST API, or database. The renderer receives only a list of DeploymentRow and does not need to know where the data comes from.

Sample data:

~~~java
List<DeploymentRow> rows = List.of(
        new DeploymentRow(
                1042, "api-gateway", "SUCCESS", "production",
                "release-bot", "a13f9c2d"),
        new DeploymentRow(
                1041, "billing-worker", "FAILED", "staging",
                "nguyen-an", "e82b710a"),
        new DeploymentRow(
                1040, "customer-portal", "SUCCESS", "production",
                "tran-minh", "8c0b51ef")
);
~~~

## 7. Designing Display Profiles

Do not simply shrink every column by a fixed ratio. When the terminal is narrow, users need the most critical information preserved.

We use four profiles:

| Profile | Columns | Rationale |
|---|---|---|
| Full | ID, application, status, environment, deployer, revision | For wide terminals |
| Medium | ID, application, status, environment | Hides deployer and revision |
| Compact table | ID, application, status | Keeps the three core fields |
| Single-line | ID, clipped application, status | For very narrow terminals |

Column priority order:

1. ID: identifies the record.
2. Application: identifies the target service.
3. Status: shows the outcome.
4. Environment: shows where it was deployed.
5. Deployer and revision: supplementary details.

As width shrinks, drop supplementary columns first. Do not drop status or ID because those are the two critical fields during incident investigation.

## 8. Building DeploymentTableRenderer

The renderer accepts the list and width. It picks a profile, builds the model, and renders it.

~~~java
import java.util.List;
import java.util.stream.Collectors;

import org.springframework.shell.jline.tui.table.BorderStyle;
import org.springframework.shell.jline.tui.table.Table;
import org.springframework.shell.jline.tui.table.TableBuilder;
import org.springframework.shell.jline.tui.table.TableModelBuilder;
import org.springframework.stereotype.Component;

@Component
class DeploymentTableRenderer {

    private static final int FULL_WIDTH = 120;
    private static final int MEDIUM_WIDTH = 90;
    private static final int TABLE_WIDTH = 60;

    String render(List<DeploymentRow> rows, int terminalWidth) {
        int width = Math.max(24, Math.min(terminalWidth, 200));

        if (rows.isEmpty()) {
            return "No deployments found.";
        }

        if (width < TABLE_WIDTH) {
            return renderSingleLine(rows, width);
        }

        boolean includeEnvironment = width >= MEDIUM_WIDTH;
        boolean includeDetails = width >= FULL_WIDTH;

        TableModelBuilder<Object> model = new TableModelBuilder<>();

        addHeader(model, includeEnvironment, includeDetails);

        for (DeploymentRow row : rows) {
            addDeployment(model, row, includeEnvironment, includeDetails);
        }

        Table table = new TableBuilder(model.build())
                .addHeaderBorder(BorderStyle.oldschool)
                .build();

        return table.render(width);
    }

    private void addHeader(
            TableModelBuilder<Object> model,
            boolean includeEnvironment,
            boolean includeDetails) {

        model.addRow()
                .addValue("ID")
                .addValue("Application")
                .addValue("Status");

        if (includeEnvironment) {
            model.addValue("Environment");
        }

        if (includeDetails) {
            model.addValue("Deployer")
                    .addValue("Revision");
        }
    }

    private void addDeployment(
            TableModelBuilder<Object> model,
            DeploymentRow row,
            boolean includeEnvironment,
            boolean includeDetails) {

        model.addRow()
                .addValue(row.id())
                .addValue(clip(row.application(), 28))
                .addValue(row.status());

        if (includeEnvironment) {
            model.addValue(clip(row.environment(), 16));
        }

        if (includeDetails) {
            model.addValue(clip(row.owner(), 18))
                    .addValue(clip(row.revision(), 12));
        }
    }

    private String renderSingleLine(
            List<DeploymentRow> rows,
            int width) {

        int applicationWidth = Math.max(1, width - 19);

        return rows.stream()
                .map(row -> "#" + clip(String.valueOf(row.id()), 6)
                        + " " + clip(row.application(), applicationWidth)
                        + " [" + clip(row.status(), 8) + "]")
                .collect(Collectors.joining(System.lineSeparator()));
    }

    private static String clip(String value, int maxCodePoints) {
        if (value == null || value.isBlank()) {
            return "";
        }

        String normalized = value.replaceAll("\\s+", " ").trim();
        int length = normalized.codePointCount(0, normalized.length());

        if (length <= maxCodePoints) {
            return normalized;
        }

        if (maxCodePoints <= 1) {
            return "…";
        }

        int end = normalized.offsetByCodePoints(0, maxCodePoints - 1);
        return normalized.substring(0, end) + "…";
    }
}
~~~

This renderer targets a table with a stable structure. If you add a new column, update both the header and data rows under the exact same condition so column counts always match.

## 9. Understanding TableModelBuilder and TableBuilder

TableModelBuilder builds a model row by row. Each call to addRow() starts a row; subsequent addValue() calls populate cells for that row's columns.

Example:

~~~java
TableModelBuilder<Object> model = new TableModelBuilder<>();

model.addRow()
        .addValue("ID")
        .addValue("Application")
        .addValue("Status");

model.addRow()
        .addValue(1042)
        .addValue("api-gateway")
        .addValue("SUCCESS");

Table table = new TableBuilder(model.build())
        .addHeaderBorder(BorderStyle.oldschool)
        .build();
~~~

TableBuilder configures how the table is drawn. Commonly used APIs:

| API | Purpose |
|---|---|
| TableBuilder(TableModel) | Creates a builder from a model |
| addHeaderBorder(style) | Outer border and line below the header |
| addOutlineBorder(style) | Outer border only |
| addFullBorder(style) | Borders around every cell |
| on(CellMatcher) | Selects cells to apply formatters, sizers, or wrappers |
| build() | Creates the Table |
| Table.render(width) | Renders within the supplied total width |

By default, TableBuilder uses toString() to convert values to text, tries to distribute maximum width to cells, and wraps content at spaces. This works well for columns containing prose descriptions or phrases.

## 10. Rendering at the Actual Width

Once you have a Table, call render(width) with the resolved width. The API accepts the total usable width and returns the rendered string.

~~~java
Table table = new TableBuilder(model.build())
        .addHeaderBorder(BorderStyle.oldschool)
        .build();

String output = table.render(terminalWidth);
~~~

You do not need to calculate individual column widths manually in standard cases. Table handles size constraints, wrapping, and alignment.

However, the renderer still needs to choose a reasonable number of columns. An eight-column table cannot become readable simply by shrinking each column down to a few characters.

## 11. Integrating the Renderer into a Spring Shell Command

The command accepts the width option, fetches data, and calls the renderer.

~~~java
import org.jline.terminal.Terminal;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
class DeploymentCommands {

    private final Terminal terminal;
    private final DeploymentQuery deploymentQuery;
    private final DeploymentTableRenderer renderer;

    DeploymentCommands(
            Terminal terminal,
            DeploymentQuery deploymentQuery,
            DeploymentTableRenderer renderer) {
        this.terminal = terminal;
        this.deploymentQuery = deploymentQuery;
        this.renderer = renderer;
    }

    @Command(
            name = "deployment list",
            description = "List recent deployments")
    public String list(
            @Option(
                    longName = "width",
                    defaultValue = "-1",
                    description = "Force table width; -1 uses terminal width")
            int requestedWidth) {

        if (requestedWidth != -1 && requestedWidth < 24) {
            throw new IllegalArgumentException(
                    "Option width must be -1 or 24 or greater.");
        }

        int width = requestedWidth > 0
                ? requestedWidth
                : terminal.getWidth();

        if (width <= 0) {
            width = 100;
        }

        return renderer.render(deploymentQuery.findLatest(), width);
    }
}
~~~

The command method returns a String. Spring Shell handles the command result and prints the string to the terminal. The renderer never writes directly to System.out, so it can be tested independently without relying on global streams.

## 12. Observing Output Across Different Sizes

Example with a 130-column terminal:

~~~text
+------+-----------------+---------+-------------+-------------+----------+
| ID   | Application     | Status  | Environment | Deployer    | Revision |
+------+-----------------+---------+-------------+-------------+----------+
| 1042 | api-gateway     | SUCCESS | production  | release-bot | a13f9c2d |
| 1041 | billing-worker  | FAILED  | staging     | nguyen-an   | e82b710a |
| 1040 | customer-portal | SUCCESS | production  | tran-minh   | 8c0b51ef |
+------+-----------------+---------+-------------+-------------+----------+
~~~

At 100 columns, the renderer drops the two supplementary columns:

~~~text
+------+-----------------+---------+-------------+
| ID   | Application     | Status  | Environment |
+------+-----------------+---------+-------------+
| 1042 | api-gateway     | SUCCESS | production  |
| 1041 | billing-worker  | FAILED  | staging     |
| 1040 | customer-portal | SUCCESS | production  |
+------+-----------------+---------+-------------+
~~~

At 70 columns, the table keeps only the three core columns:

~~~text
+------+-----------------+---------+
| ID   | Application     | Status  |
+------+-----------------+---------+
| 1042 | api-gateway     | SUCCESS |
| 1041 | billing-worker  | FAILED  |
| 1040 | customer-portal | SUCCESS |
+------+-----------------+---------+
~~~

At 45 columns, it switches to one line per deployment:

~~~text
#1042 api-gateway [SUCCESS]
#1041 billing-worker [FAILED]
#1040 customer-portal [SUCCESS]
~~~

The examples above illustrate the intended layouts. Actual column widths also depend on data values and Table sizing/wrapping rules.

## 13. Handling Cells with Long Content

By default, TableBuilder wraps text at spaces. For example, a description:

~~~text
This deployment includes the latest security patches
~~~

can wrap across multiple lines inside the same cell when the column is narrow.

However, unspaced strings such as commit hashes, URLs, or UUIDs cannot wrap at normal word boundaries. There are three ways to handle them:

- Truncate values inside the column, such as displaying only the first 12 characters of a revision.
- Use dedicated columns and let users inspect full details with another command.
- Configure a custom TextWrapper if business requirements need splitting a long string into multiple lines.

In the example, clip truncates application, owner, and revision before inserting them into the model. It uses code points so it never splits in the middle of a Unicode surrogate pair.

Note: code points do not equal terminal display columns. CJK characters, emojis, and combining marks can occupy different column counts. If an application must measure display width manually across multiple scripts, use JLine's display-width measurement API rather than relying solely on String.length().

## 14. Choosing a Border Style Suitable for the Terminal

Spring Shell offers several BorderStyle options:

| BorderStyle | Characteristics |
|---|---|
| oldschool | Plain ASCII characters, broadly compatible |
| fancy_light | Thin Unicode box-drawing characters |
| fancy_heavy | Bold Unicode box-drawing characters |
| fancy_double | Double-line borders |
| air | Spacing between columns, minimal lines |

The example uses oldschool so output stays readable in legacy terminals, logs, and environments where Unicode fonts are not guaranteed.

If a product wants cleaner visuals and deployment environments support Unicode, you can switch to fancy_light. Verify fonts, encoding, and terminal emulators on all supported operating systems.

## 15. Running the Command in CI or Without a TTY

A CI runner may not provide an interactive terminal. JLine Terminal may still exist, yet its reported width is not always meaningful.

That is why the command has two mechanisms:

- Read width from Terminal.getWidth() when a valid size is present.
- Allow passing --width to force a width when running scripts or tests.

Example:

~~~bash
SPRING_SHELL_INTERACTIVE_ENABLED=false \
java -jar deployment-cli.jar deployment list --width 100
~~~

In PowerShell:

~~~powershell
$env:SPRING_SHELL_INTERACTIVE_ENABLED = "false"
java -jar deployment-cli.jar deployment list --width 100
~~~

Do not assume CI always has a width of 80. Likewise, do not use a presentation table as a data-exchange format between jobs. If a downstream step needs to parse data, provide dedicated JSON or CSV output.

## 16. Keeping Table Output Stable in Scripts

Tables are human-facing output. For stable scripting:

- Always specify an explicit width.
- Use a CI profile to disable interactive mode.
- Prevent prompts or animations from interleaving with results.
- Keep border style and column order consistent.
- Do not feed table output as input to downstream processing steps.
- Send diagnostic logs to stderr or a proper logging system.

Example:

~~~bash
java -jar deployment-cli.jar deployment list --width 100 > deployment-list.txt
~~~

If machine-parseable output is needed:

~~~text
deployment export --format json > deployment-list.json
~~~

Create a dedicated export command or a documented structured output mode. Do not require consumers to parse columns out of an ASCII table.

## 17. Handling Empty Lists and Large Datasets

When there are no records, return a short message instead of rendering a header-only table:

~~~text
No deployments found.
~~~

When there are thousands of records, do not put all of them into a single table. Add pagination or limit result counts:

~~~text
deployment list --page 1 --size 20
deployment list --page 2 --size 20
~~~

The output should display pagination info:

~~~text
Page 1/12 — 20 records out of 231 total
~~~

You can provide a command to inspect details of a single record:

~~~text
deployment show --id 1042
~~~

This keeps tables compact while letting users inspect full details when needed.

## 18. Testing the Renderer Across Widths

Because the renderer takes width as a parameter, layouts can be tested without a real terminal.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;

import org.junit.jupiter.api.Test;

class DeploymentTableRendererTests {

    private final DeploymentTableRenderer renderer =
            new DeploymentTableRenderer();

    private final List<DeploymentRow> rows = List.of(
            new DeploymentRow(
                    1042, "api-gateway", "SUCCESS", "production",
                    "release-bot", "a13f9c2d"));

    @Test
    void showsAllColumnsOnWideTerminal() {
        String output = renderer.render(rows, 130);

        assertThat(output)
                .contains("Environment")
                .contains("Deployer")
                .contains("Revision");
    }

    @Test
    void hidesDetailsOnMediumTerminal() {
        String output = renderer.render(rows, 100);

        assertThat(output)
                .contains("Environment")
                .doesNotContain("Deployer")
                .doesNotContain("Revision");
    }

    @Test
    void keepsOnlyCoreColumnsOnNarrowTerminal() {
        String output = renderer.render(rows, 70);

        assertThat(output)
                .contains("ID")
                .contains("Application")
                .contains("Status")
                .doesNotContain("Environment");
    }

    @Test
    void usesSingleLineLayoutOnVeryNarrowTerminal() {
        String output = renderer.render(rows, 45);

        assertThat(output)
                .contains("#1042")
                .contains("api-gateway")
                .contains("SUCCESS")
                .doesNotContain("Revision");
    }
}
~~~

These tests verify layout decisions. If width thresholds change, tests will flag when a column is hidden or shown in the wrong profile.

## 19. Testing the Command via ShellTestClient

Unit tests for the renderer do not confirm that options bind properly or that the command invokes the service. Add a shell integration test:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.shell.test.ShellAssertions;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.autoconfigure.ShellTest;

@ShellTest
@SpringBootTest(classes = DeploymentApplication.class)
class DeploymentCommandsTests {

    @Autowired
    ShellTestClient client;

    @Test
    void acceptsExplicitWidthOption() throws Exception {
        var screen = client.sendCommand("deployment list --width 70");

        ShellAssertions.assertThat(screen)
                .containsText("api-gateway")
                .containsText("SUCCESS");
    }
}
~~~

This test runs the command through the Spring context and ShellTestClient. Because width is passed explicitly, the result does not depend on the test runner machine's terminal size.

In a real test suite, configure DeploymentQuery with fixtures or a test bean so output remains deterministic.

## 20. Testing Real Terminals and Multiple Operating Systems

Beyond automated tests, run smoke tests across deployment environments:

| Environment | What to Verify |
|---|---|
| Linux 120-column terminal | All columns display cleanly |
| macOS 80-column terminal | Supplementary columns drop automatically |
| Windows Terminal | Unicode and borders render without corruption |
| IDE 60-column terminal pane | Compact table remains readable |
| Narrow SSH session | No unexpected horizontal overflow |
| Docker/CI without TTY | Fallback width works properly |
| Script with --width | Output produces repeatable layout |

Resize the window and re-run the command to verify the renderer picks up the new width. Already-printed tables do not redraw themselves when the user resizes the terminal; the command must be invoked again.

## 21. Common Errors

| Symptom | Cause | Resolution |
|---|---|---|
| Cannot inject Terminal | Missing spring-shell-jline or JLine auto-configuration inactive | Check dependencies and starter |
| Table always has the same width | Renderer uses a fixed width | Read Terminal.getWidth() or accept --width |
| Table overflows terminal | Too many columns or long unspaced strings | Pick a profile with fewer columns and clip long tokens |
| Header does not match data rows | Column conditions differ between header and rows | Share the same includeEnvironment/includeDetails flags |
| Terminal returns width 0 | Environment has no usable dimensions | Apply fallback and allow --width |
| Tests behave differently across machines | Depending on actual terminal width | Pass --width or invoke renderer directly |
| Unicode borders render incorrectly | Font or encoding lacks box-drawing support | Use BorderStyle.oldschool |
| Large dataset bloats output | Missing pagination or limit | Add page/size and a show command |
| Scripts fail to parse output | ASCII table used as machine-readable data | Provide dedicated JSON or CSV output |

## 22. Integrated Practice Exercise

Extend the deployment list command with these requirements:

1. Add a --environment filter to filter by environment.
2. Add --status to filter by status.
3. Add --page and --size for pagination.
4. Keep four responsive display profiles by width.
5. On wide terminals, add a deployment timestamp column.
6. On medium terminals, keep only ID, application, status, and environment.
7. On narrow terminals, switch to one line per record.
8. When no data matches, display a message instead of an empty table.
9. Allow --width for deterministic tests and CI runs.
10. Add a deployment show --id command to inspect full details of one record.
11. Add dedicated JSON output for pipelines.
12. Test the renderer at widths 45, 70, 100, and 130.

**Deliverables:**

- DeploymentQuery and sample data.
- DeploymentTableRenderer.
- DeploymentCommands with the width option.
- Unit tests for all four profiles.
- Shell test for the command.
- Rendered tables at least across three terminal sizes.
- Explanation of how non-TTY terminals and machine-readable output are handled.

## 23. Pre-Completion Checklist

- [ ] Added spring-shell-jline if the application needs the JLine table API.
- [ ] Used Spring Shell 4's org.springframework.shell.jline.tui.table package.
- [ ] Terminal is injected from JLine auto-configuration.
- [ ] Terminal width is checked before rendering.
- [ ] A fallback exists when width is invalid or unavailable.
- [ ] A --width option is provided to force size in tests and CI.
- [ ] Headers and rows always have the same number of columns.
- [ ] Wide, medium, narrow, and compact profiles are tested.
- [ ] Long cell content is intentionally wrapped or clipped.
- [ ] Border style matches target terminals.
- [ ] Empty lists show a clear message.
- [ ] Large datasets have pagination or limits.
- [ ] Machine-readable output uses dedicated JSON/CSV.
- [ ] Tests do not depend on the host machine's real terminal.
- [ ] Smoke-tested on Windows, Linux, macOS, or actual deployment environments.

## References

- [Spring Shell 4.0.4 — Table API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/Table.html)
- [Spring Shell 4.0.4 — TableBuilder](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/TableBuilder.html)
- [Spring Shell 4.0.4 — TableModelBuilder](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/TableModelBuilder.html)
- [Spring Shell 4.0.4 — BorderStyle](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/BorderStyle.html)
- [Spring Shell 4.0.4 — JLineShellAutoConfiguration](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/autoconfigure/JLineShellAutoConfiguration.html)
- [Spring Shell 4.0.4 — Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
- [JLine — Terminal API](https://jline.github.io/javadoc/3.30/org/jline/terminal/Terminal.html)