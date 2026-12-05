# Limiting Row Counts to Avoid Overwhelming the Terminal or Test Suite

A listing command can return thousands of records. Printing the entire result to the terminal makes it hard for users to find what they need, pushes output out of the scrollback buffer, and slows down rendering. When the command is invoked via `ShellTestClient`, the entire screen content is also buffered for assertions, making tests slow and memory-heavy when datasets are large.

The solution is to limit data at the query layer, display results page by page, and clearly state how many results remain or how to view the next slice. Truncating rows only after loading the entire dataset does not eliminate query and memory costs. For large datasets, paginate at the repository/database level or stream output to a file via a separate flow.

## Why Limit Output?

A table with 5 columns and 2,000 rows can generate tens of thousands of terminal lines once cell content wraps. That impacts both users and the application:

- Users have to scroll through excessive output to find a single record.
- The prompt and prior command outputs get pushed far out of view.
- The terminal emulator must process large volumes of characters, borders, colors, and wrapping.
- Tests must capture and retain massive output even when asserting only a few lines.
- CI/CD logs bloat, making failures harder to diagnose and risking storage limits.
- If the service loads every record before slicing, the database, heap, and network still pay the cost of the full dataset.

Output limits are part of the CLI contract. Users need to know how many records are shown, how to fetch the next page, and how to export the full dataset when truly necessary.

## Distinguishing Row Count, Terminal Height, and Output Size

These three limits are related but distinct:

| Concept | Unit | What is controlled |
|---|---|---|
| Displayed records | Rows | Number of data items in the table |
| Terminal height | Terminal lines | Number of lines visible in the current viewport |
| Output size | Characters/bytes | Volume of data generated, written, captured, or stored |

One record with a long description can wrap across many lines. Therefore, 10 records do not necessarily occupy only 10 terminal lines. Conversely, a 24-line terminal does not mean a command is automatically capped at 24 lines; terminals usually have scrollback larger than the viewport.

Spring Shell's `Table.render(totalAvailableWidth)` accepts available width to compute table sizing and wrapping. This API does not take a height or data-row limit. `TableModel` supplies `getRowCount()`, `getColumnCount()`, and `getValue(...)`; the actual row count depends on the model's data. Therefore, limit the list before constructing `TableModel` and rendering the table.

## Choosing Default and Maximum Limits

A list command should have:

- A small default page size that users can scan quickly.
- An application-enforced hard maximum.
- A way to navigate to the next or previous page.
- A clear notice when more results exist.
- A dedicated export command if users need the full dataset.

Example policy for a `customer-list` command:

| Parameter | Example value | Meaning |
|---|---:|---|
| `--page` | `0` | First page, zero-indexed in the API |
| `--size` | `10` | Displays 10 records by default |
| `--size` limit | `50` | Rejects requests larger than 50 |
| `hasNext` | `true/false` | Indicates whether a next page exists |

These numbers illustrate a policy, not fixed Spring Shell limits. Choose values based on column widths, target terminal height, content length, and query latency. Tables with many columns or frequently wrapping cells should use smaller pages.

Do not silently clamp `--size=5000` down to 50 without telling the user. Either reject it via validation or clearly report the effective page size. The example below uses `@Max(50)` to reject out-of-bounds requests.

## Paginating at the Query Layer

Let the database or repository return only a single page. With Spring Data, you can use `Pageable` and `Slice`:

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Slice;
import org.springframework.data.domain.Sort;
import org.springframework.stereotype.Service;

@Service
class CustomerQueryService {

    private final CustomerRepository repository;

    CustomerQueryService(CustomerRepository repository) {
        this.repository = repository;
    }

    Slice<CustomerRow> findPage(int page, int size) {
        var pageable = PageRequest.of(
                page,
                size,
                Sort.by(Sort.Direction.ASC, "id"));
        return repository.findByActiveTrue(pageable);
    }
}
```

The repository declares a paginated query:

```java
import org.springframework.data.domain.Slice;
import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.Repository;

interface CustomerRepository extends Repository<Customer, Long> {

    Slice<CustomerRow> findByActiveTrue(Pageable pageable);
}
```

`CustomerRow` can be a projection or DTO holding the columns to display, such as `id`, `name`, and `status`. The query needs a deterministic order such as `id ASC`; without stable sorting, pages can duplicate or skip records as data changes.

### Why Use Slice Instead of Fetching All and Calling subList?

The following snippet limits only the displayed slice, after having already loaded all data:

```java
// Avoid for large datasets.
List<Customer> all = repository.findAll();
List<Customer> visible = all.subList(0, Math.min(10, all.size()));
```

It still consumes memory proportional to the total record count, may load unnecessary associations, and puts load on the database and network.

With `Slice`, Spring Data fetches only enough rows for the page plus one check to determine whether a next page exists. `Page` also provides total record and page counts, though it typically requires an extra count query. When a command only needs to know whether more data exists, `Slice` is often a better fit.

If you are not using Spring Data, apply equivalent limits in SQL, JDBC, or the upstream data source API. Never call `findAll()` and slice the list inside the command.

## Spring Shell Command Displaying a Single Page

The following example uses the Spring Shell 4.x annotation model. The command constrains page size with Bean Validation, fetches a `Slice` from the service, and renders only the current page's records.

The example assumes a Bean Validation provider and Spring Shell validation support are configured so constraints on command parameters are enforced.

```java
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;

import org.springframework.shell.core.command.CommandContext;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;
import org.springframework.data.domain.Slice;

@Component
class CustomerCommands {

    private final CustomerQueryService customerQueryService;

    CustomerCommands(CustomerQueryService customerQueryService) {
        this.customerQueryService = customerQueryService;
    }

    @Command(name = "customer-list", description = "List customers by page")
    public void list(
            @Option(longName = "page", defaultValue = "0")
            @Min(0) int page,
            @Option(longName = "size", defaultValue = "10")
            @Min(1) @Max(50) int size,
            CommandContext context) {

        Slice<CustomerRow> result = customerQueryService.findPage(page, size);
        var writer = context.outputWriter();

        writer.printf("Page %d: showing %d records%s%n",
                page + 1,
                result.getNumberOfElements(),
                result.hasNext() ? " — more available, use --page " + (page + 1) : "");

        for (CustomerRow row : result.getContent()) {
            writer.printf("%-12s %-28s %-12s%n",
                    row.id(),
                    shorten(row.name(), 26),
                    row.status());
        }
        writer.flush();
    }

    private String shorten(String value, int maxLength) {
        if (value == null || value.length() <= maxLength) {
            return value == null ? "" : value;
        }
        return value.substring(0, maxLength - 1) + "…";
    }
}
```

In this example, `page` is 0-indexed, whereas the user-facing message starts at 1. `size` defaults to 10 and cannot exceed 50. `hasNext()` tells whether a next page exists without loading the full list.

`shorten()` truncates only the name so one cell cannot take excessive horizontal space. In applications supporting wide Unicode or combining characters, use a terminal-aware display width utility instead of treating `String.length()` as exact display columns.

## Rendering a Table from Limited Data

When using Spring Shell's table renderer, build the model from `result.getContent()` after the paginated query. The example below uses the Spring Shell 4.x API:

```java
import java.util.List;

import org.springframework.shell.jline.tui.table.ArrayTableModel;
import org.springframework.shell.jline.tui.table.Table;
import org.springframework.shell.jline.tui.table.TableBuilder;

class CustomerTableRenderer {

    Table renderCustomerTable(List<CustomerRow> rows) {
        Object[][] data = new Object[rows.size() + 1][3];
        data[0] = new Object[] {"ID", "NAME", "STATUS"};

        for (int i = 0; i < rows.size(); i++) {
            CustomerRow row = rows.get(i);
            data[i + 1] = new Object[] {
                    row.id(),
                    shorten(row.name(), 26),
                    row.status()
            };
        }

        return new TableBuilder(new ArrayTableModel(data)).build();
    }

    private String shorten(String value, int maxLength) {
        if (value == null || value.length() <= maxLength) {
            return value == null ? "" : value;
        }
        return value.substring(0, maxLength - 1) + "…";
    }
}
```

The command can render the table with a width budget determined by an adapter or application configuration:

```java
Table table = new CustomerTableRenderer().renderCustomerTable(result.getContent());
context.outputWriter().println(table.render(100));
context.outputWriter().flush();
```

The value `100` is an illustrative width. Applications can obtain terminal width through the terminal/presentation component matching their setup. What matters for row limiting is that the model receives only `result.getContent()`, never the full dataset.

In Spring Shell 3.x, the table API lives in `org.springframework.shell.table`. In Spring Shell 4.x, it moved to `org.springframework.shell.jline.tui.table`. Use the package matching your version; the principle of paginating before constructing `TableModel` remains unchanged.

## Indicating Unshown Data

Never truncate results silently. Users need to know:

- How many records are currently displayed.
- Whether a next page exists.
- The exact command syntax to view the next page.
- How to retrieve the full dataset if business rules permit.

Example output:

```text
Page 1: showing 10 records — more available, use --page 1

ID           NAME                         STATUS
C001         Lan Nguyen                   ACTIVE
C002         Minh Tran                    ACTIVE
...
```

If using `Page` and a total count is available, you can show `Showing 1–10 of 1,284 records`. If using `Slice`, stating `more available` avoids an extra count query. Never present an estimated total as an exact count.

When no next page remains:

```text
Page 4: showing 6 records — end of list.
```

For empty results, clearly report `No matching records found` rather than printing an unexplained empty table.

## Choosing Page-Number vs. Cursor Pagination

Offset/page pagination suits moderate datasets and interfaces where users jump to specific pages. For very large or rapidly changing datasets, cursor/keyset pagination is usually more stable and efficient.

| Pagination style | How it works | Best when |
|---|---|---|
| Offset/page | `page=3`, `size=10`; query skips 30 rows and takes 10 | Moderate lists where users jump to specific pages |
| Cursor/keyset | Sends last key from previous page, e.g., `after-id=C010`, and fetches higher IDs | Large datasets, frequent updates, sequential browsing |
| Stream/export | Reads sequentially in batches and writes to a file | Users need the entire dataset without viewing it in the terminal |

Large offsets can force the database to scan and discard many rows. With cursors, use a unique sort key or stable composite key so rows are not skipped when multiple records share the same sort value. Cursors should be generated and validated on the service side; do not trust arbitrary user-supplied cursor payloads if they could expose query scope.

## Limiting Individual Cell Length and Total Output

Limiting record count is necessary but not sufficient. A single record might hold a multi-kilobyte description or embedded newlines. Also consider:

- Capping display length per column.
- Normalizing or escaping newlines and tabs in cells so they do not break table structure.
- Selecting only necessary columns instead of loading full entities and relationships.
- Bounding total characters or bytes when commands emit machine-readable output.
- Moving long content to a separate `show` command so users can inspect individual records.

For example, `customer-list` shows ID, name, and status; users run `customer-show --id C001` to inspect full addresses, notes, and history. This keeps summary tables compact and avoids repeating bulky data on every row.

If data contains user-entered newlines, tabs, or ANSI control characters, escape or strip them according to display rules. Never let free-form content inject fake rows, break table framing, or emit unintended terminal control sequences.

## When Full Data Is Needed: Export Instead of Printing Everything

If users need 100,000 records, the terminal is not the right destination. Provide a dedicated export command:

```text
customer-export --format csv --output customers.csv
```

Exports should read data in batches or via cursors and write sequentially to the file. Do not accumulate the entire dataset into a single `List` or giant `String` unnecessarily. Close writers/streams cleanly where the resource is owned, handle write errors, and report the exported record count.

If an export fails mid-way, never report `Export succeeded`. Consider writing to a temporary file and renaming it after completion so users never mistake a partial file for a complete one. For large files, state the file path and final status clearly.

## Bounding Output in the Spring Shell Test Suite

Spring Shell test support emulates a terminal so commands can be invoked as a user would type them. In Spring Shell 3.4.x, the emulated terminal defaults to 80 columns wide by 24 lines high. You can adjust this with `spring.shell.test.terminal-width`, `spring.shell.test.terminal-height`, or the `terminalWidth`/`terminalHeight` attributes on `@ShellTest`.

Example test with an 80x24 terminal:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.shell.test.ShellScreen;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.autoconfigure.ShellTest;

@ShellTest(terminalWidth = 80, terminalHeight = 24)
class CustomerListCommandTests {

    @Autowired
    ShellTestClient client;

    @Test
    void displaysOnlyTheRequestedPage() throws Exception {
        ShellScreen screen = client.sendCommand("customer-list --page=0 --size=10");

        assertThat(screen.lines())
                .anyMatch(line -> line.contains("showing 10 records"));
        assertThat(screen.lines())
                .anyMatch(line -> line.contains("C001"));
        assertThat(screen.lines())
                .noneMatch(line -> line.contains("C011"));
    }
}
```

`ShellTestClient.sendCommand()` returns a `ShellScreen`; `ShellScreen.lines()` exposes the rendered lines under test. This test uses a fixture with at least 11 customers and verifies the first page displays only 10 records. Include separate tests for the next page, the last page, and empty results.

### Avoid Putting Thousands of Rows into Every ShellTest

Integration tests should use small, purposeful fixtures. There is no need to seed 100,000 rows just to verify that a command applies `size=10`. Verify that the service receives the expected `Pageable` or the repository returns only the requested row count, paired with a modestly sized integration test.

Performance or large-dataset tests should run separately with explicit time and memory budgets. Do not use `ShellTestClient` as a benchmark for rendering hundreds of thousands of lines; its purpose is verifying command interaction and output in an emulated terminal.

### Testing Multiple Terminal Sizes

A table that fits 120 columns can wrap heavily at 80 columns. Test at least a narrow terminal and a standard terminal:

```java
@ShellTest(terminalWidth = 60, terminalHeight = 18)
class NarrowTerminalTests {
    // Verify critical columns remain readable and output obeys limits.
}
```

A height of 24 lines is the default emulated terminal size in Spring Shell 3.4.x documentation, not a strict line-count cap every command must obey. Tests can specify different heights to simulate users, while commands still need their own pagination policies.

## Tests to Include

| Case | What to verify |
|---|---|
| Omitting `--page`/`--size` | Uses page 0 and default size |
| `--size` equal to 0 or negative | Validation rejects before querying |
| `--size` above maximum | Validation rejects or applies policy with a clear notice |
| First page with next page | Summary guides how to fetch the next page |
| Last page | Does not claim more data exists |
| Page beyond last page | Empty output with a clear message |
| Empty dataset | Does not render a misleading table |
| Cell with very long content | Cell is truncated/wrapped per policy |
| Data with newlines/tabs | Table structure does not break |
| Large dataset | Repository fetches only page/cursor, never calls `findAll()` |
| Narrow terminal | Critical content remains readable |
| ShellTest output | Screen contains only the policy-bounded line count |
| Large export | Data is streamed/batched and file is announced only on completion |

Verify both the number of records queried and the number of records rendered. Testing output alone can still hide a service loading the whole database before slicing the list.

## Common Pitfalls

| Symptom | Possible cause | Fix |
|---|---|---|
| Terminal prints thousands of lines | Command fetches all data and renders directly | Paginate with `page`/`size` or cursor |
| Heap grows even when printing 10 lines | Calling `findAll()` followed by `subList()` | Push limits down to repository/database |
| Tests run slowly or buffer huge output | Fixtures and command generate too many lines in ShellTestClient | Use small fixtures, test paging separately, isolate performance tests |
| Table stays tall despite few rows | Cells have long content or embedded newlines | Truncate cells, escape newlines, and limit columns |
| Users think output is complete | Output is truncated without notice | Print shown record count and next-page/export instructions |
| Pages duplicate or skip records | Unstable sort order or data mutates between calls | Sort by a unique key; consider cursor/keyset pagination |
| Deep pages query slowly | Large offset | Switch to cursor/keyset or batch export |
| Table renderer still renders all rows | Width limit mistaken for row limit | Limit model data before calling `render(width)` |
| Tests pass at 120 columns but break on user machines | Only tested one terminal width | Add narrow width/height tests and check wrapping |
| Export writes partial file yet reports success | Missing write-error checks or publishing file too early | Write to a temp file, verify completion, then rename |

## Implementation Workflow

1. Decide whether the command is for quick inspection or full-dataset export.
2. Pick default and hard-maximum page sizes based on terminal height, column count, and cell length.
3. Validate page/size; never silently accept an oversized limit.
4. Implement pagination at the repository/database or upstream API layer.
5. Use deterministic sorting; choose cursor/keyset if offsets grow large or data changes frequently.
6. Construct `TableModel` only from the limited page of data.
7. Print a summary of row count and remaining-data state; show the syntax for the next page.
8. Bound cell lengths and escape content that could break table layout.
9. Provide a separate export command to stream full datasets to a file.
10. Test page boundaries, hard maximums, output line counts, terminal dimensions, and actual query limits.

Limiting row counts at the query, model, and output layers keeps commands fast, terminals readable, and tests predictably sized. Users can still reach the entire dataset via pagination or export without loading and printing everything at once.

## References

- [Spring Shell 4.0.3 API — Table](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/Table.html): `Table.render(int totalAvailableWidth)` accepts available width for rendering.
- [Spring Shell 4.0.3 API — TableModel](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/TableModel.html): contract for `getRowCount()`, `getColumnCount()`, and `getValue(...)`.
- [Spring Shell 4.0.3 API — ArrayTableModel](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/ArrayTableModel.html): table model built from a row-major two-dimensional array.
- [Spring Shell 4.0.3 API — TableBuilder](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/TableBuilder.html): configuring formatters, sizing, wrapping, and alignment for tables.
- [Spring Shell 3.4.3 API — TableModel](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/table/TableModel.html): table model contract in the 3.x package.
- [Spring Shell 3.4 — Testing Settings](https://docs.spring.io/spring-shell/reference/3.4/testing/settings.html): default 80x24 emulated terminal and configuring width/height in tests.
- [Spring Shell 4.0.3 API — ShellTestClient](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/test/ShellTestClient.html): sending commands and capturing screen output in tests.
- [Spring Shell 4.0.3 API — ShellScreen](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/test/ShellScreen.html): accessing output lines via `lines()`.
- [Spring Shell — Writing Output](https://docs.spring.io/spring-shell/reference/commands/writing.html): writing output via `CommandContext.outputWriter()` and flushing the writer.
