# Table Data Models from Arrays, Lists, or Object Properties

Spring Shell provides an API for building text tables in the terminal. Data is described by a TableModel, while TableBuilder controls presentation such as borders, column widths, line wrapping, and alignment. By separating data from presentation, the same data source can be displayed in multiple table styles.

Three common ways to build a model are:

- ArrayTableModel accepts a row-major two-dimensional array.
- TableModelBuilder builds a model row by row and cell by cell, suitable when data is collected incrementally from a list.
- BeanListTableModel reads properties from a list of objects, allowing columns to be selected and ordered by property name.

The examples use Spring Shell 3.1.x and cross-reference the Spring Shell 4.0.4 API. A notable difference when upgrading is the package of the table classes: 3.x uses org.springframework.shell.table, whereas the JLine table API in 4.x uses org.springframework.shell.jline.tui.table.

## 1. Separating the Data Model from Presentation

A table has two parts:

1. **TableModel** provides the row count, column count, and value at each position.
2. **TableBuilder** accepts the model and configures how the table is built into a string that can be printed to the terminal.

The core TableModel contract consists of three methods:

| Method | Meaning |
|---|---|
| getRowCount() | Number of readable rows |
| getColumnCount() | Number of readable columns |
| getValue(row, column) | Value at the specified row and column |

Row and column indices start at 0. TableModel does not require data to come from an array or bean; any class implementing these three methods can serve as a data source for Table.

The typical flow for creating a table is:

~~~text
Data source
    |
    v
TableModel
    |
    v
TableBuilder + configuration
    |
    v
Table.render(width)
    |
    v
Rendered string printed to terminal
~~~

For example, a command can return the rendered string:

~~~java
return new TableBuilder(model)
        .addHeaderAndVerticalsBorders(BorderStyle.fancy_light)
        .build()
        .render(100);
~~~

If a command returns a String, Spring Shell's result handler displays that string. When you need finer output control or want to combine multiple content sections, you can render the table and write the string through the writer/terminal of the command model in use.

## 2. Building Tables from 2D Arrays with ArrayTableModel

ArrayTableModel is suitable when data is already available as Object[][]. It is a row-major model: each subarray represents one row, and each element in the subarray is a cell.

Example:

~~~java
Object[][] data = {
        {"SKU", "Product Name", "Stock"},
        {"SKU-101", "Mechanical Keyboard", 12},
        {"SKU-102", "Wireless Mouse", 25},
        {"SKU-103", "Monitor", 7}
};

TableModel model = new ArrayTableModel(data);

Table table = new TableBuilder(model)
        .addHeaderAndVerticalsBorders(BorderStyle.fancy_light)
        .build();

return table.render(100);
~~~

The first row in the array is used as the first row's data. TableModel does not infer column names from variable names; therefore, if you want a header row, include the header row in the array as shown. addHeaderAndVerticalsBorders draws borders to highlight the first row and columns, without altering the data structure.

Sample output:

~~~text
┌─────────┬─────────────────────┬───────┐
│ SKU     │ Product Name        │ Stock │
├─────────┼─────────────────────┼───────┤
│ SKU-101 │ Mechanical Keyboard │ 12    │
│ SKU-102 │ Wireless Mouse      │ 25    │
│ SKU-103 │ Monitor             │ 7     │
└─────────┴─────────────────────┴───────┘
~~~

Keep the number of cells per row consistent. If a row has fewer columns than the first row, cell access may fail or the table may not render the expected structure. For missing values, consider using an empty string or a placeholder such as a dash so readers can distinguish it from a formatting bug.

## 3. Converting a List to a 2D Array

If the initial data is a list of row arrays, you can convert it to Object[][] and use ArrayTableModel. This is useful when rows are generated in a loop or gathered from multiple sources before building the table.

~~~java
List<Object[]> rows = new ArrayList<>();

rows.add(new Object[] {"SKU", "Warehouse", "Quantity"});
rows.add(new Object[] {"SKU-201", "HN", 10});
rows.add(new Object[] {"SKU-202", "HCM", 18});
rows.add(new Object[] {"SKU-203", "DN", 6});

Object[][] data = rows.toArray(Object[][]::new);
TableModel model = new ArrayTableModel(data);

return new TableBuilder(model)
        .addHeaderAndVerticalsBorders(BorderStyle.fancy_light)
        .build()
        .render(90);
~~~

With Java 11 and later, Object[][]::new is a concise way to convert List<Object[]> into a two-dimensional array. On older Java versions, you can use rows.toArray(new Object[0][]).

Do not convert a List<Product> into Object[][] by putting the whole object into a single cell when the goal is to display multiple attributes. In that case, BeanListTableModel is usually clearer because it knows how to read each property of the object.

## 4. Building a Model Row by Row with TableModelBuilder

TableModelBuilder is suitable when data is added cell by cell or row by row. Call addRow() to start a new row, then call addValue(...) for each column. Finally, call build() to produce the TableModel.

~~~java
TableModel model = new TableModelBuilder<Object>()
        .addRow()
            .addValue("Order ID")
            .addValue("Customer")
            .addValue("Status")
        .addRow()
            .addValue("ORD-501")
            .addValue("Nguyen An")
            .addValue("Processing")
        .addRow()
            .addValue("ORD-502")
            .addValue("Tran Binh")
            .addValue("Delivered")
        .build();

return new TableBuilder(model)
        .addHeaderBorder(BorderStyle.fancy_light)
        .build()
        .render(100);
~~~

The builder avoids having to pre-allocate a large array upfront. Each row must have the same number of values; moving to a new row before the previous row has enough columns or adding too many values can cause the builder to reject the inconsistent structure.

TableModelBuilder does not automatically know which row is the header. Add the header row first as shown in the example and pick a border style to visually distinguish it.

## 5. Building Tables from Object Lists with BeanListTableModel

When the data is a List<ProductRow>, BeanListTableModel can read the JavaBean properties of each object. You can specify which properties are included in the table and their order.

Example data class:

~~~java
public class ProductRow {

    private final String sku;
    private final String name;
    private final int quantity;

    public ProductRow(String sku, String name, int quantity) {
        this.sku = sku;
        this.name = name;
        this.quantity = quantity;
    }

    public String getSku() {
        return sku;
    }

    public String getName() {
        return name;
    }

    public int getQuantity() {
        return quantity;
    }
}
~~~

Create a list and choose which properties to display:

~~~java
List<ProductRow> products = List.of(
        new ProductRow("SKU-301", "Mechanical Keyboard", 12),
        new ProductRow("SKU-302", "Wireless Mouse", 25),
        new ProductRow("SKU-303", "Monitor", 7)
);

TableModel model = new BeanListTableModel<>(
        products,
        "sku",
        "name",
        "quantity");
~~~

The propertyNames list determines which columns are read and their display order. This is a good way to expose only the necessary fields; not every property of an object should appear in the terminal.

If you use the BeanListTableModel(Class<T>, Iterable<T>) constructor, the model can automatically discover bean properties. However, for business commands, explicitly choosing properties keeps column order stable and prevents accidentally exposing internal fields.

## 6. Setting Friendly Column Labels with LinkedHashMap

The constructor taking a LinkedHashMap<String, Object> lets you pair property names with column labels. The key is the property name to read from the bean; the value is the header text to display. Use LinkedHashMap to preserve column order.

~~~java
LinkedHashMap<String, Object> headers = new LinkedHashMap<>();
headers.put("sku", "SKU");
headers.put("name", "Product Name");
headers.put("quantity", "Stock");

TableModel model = new BeanListTableModel<>(products, headers);

return new TableBuilder(model)
        .addHeaderAndVerticalsBorders(BorderStyle.fancy_light)
        .build()
        .render(100);
~~~

This constructor generates a header row from the map's values and then reads subsequent rows using the corresponding properties. As a result, you do not need to insert a manual header row as with ArrayTableModel or TableModelBuilder.

If column order matters, do not replace LinkedHashMap with HashMap. HashMap does not guarantee iteration order, whereas headers and properties must align by column.

## 7. Choosing the Right Model for the Data Source

| Data source | Suitable model | How columns are determined |
|---|---|---|
| 2D array Object[][] | ArrayTableModel | Each element in a row is a cell; add header as the first row |
| List<Object[]> | Convert to Object[][] then use ArrayTableModel | Element order in each array |
| Incrementally built data | TableModelBuilder | addRow() and addValue() in order |
| List of JavaBeans | BeanListTableModel | Property names and propertyNames order |
| List of JavaBeans needing custom labels | BeanListTableModel with LinkedHashMap | Key is property, value is column label |
| Computed data or custom source | Custom TableModel implementation | Implement getRowCount(), getColumnCount(), getValue() |

No single model is always best. ArrayTableModel is straightforward when data is already flat and fixed in structure. BeanListTableModel avoids manually converting objects into arrays. TableModelBuilder is convenient when building a table step by step. A custom TableModel fits when data must be computed by index or fetched from a non-collection source.

## 8. Implementing a Custom TableModel

If a DTO lacks JavaBean getters or needs derived columns, you can implement TableModel directly.

~~~java
List<ProductRow> products = productService.findAll();

TableModel model = new TableModel() {

    @Override
    public int getRowCount() {
        return products.size() + 1;
    }

    @Override
    public int getColumnCount() {
        return 3;
    }

    @Override
    public Object getValue(int row, int column) {
        if (row == 0) {
            return switch (column) {
                case 0 -> "SKU";
                case 1 -> "Product Name";
                case 2 -> "Stock";
                default -> "";
            };
        }

        ProductRow product = products.get(row - 1);
        return switch (column) {
            case 0 -> product.getSku();
            case 1 -> product.getName();
            case 2 -> product.getQuantity();
            default -> "";
        };
    }
};
~~~

Here row 0 is the header; subsequent rows map into the products list. This approach lets you compute each cell's value on demand without creating an Object[][] copy of the entire dataset.

Ensure indices remain valid and returned values can be formatted. getValue() may return null per the API contract, so decide how null should be rendered to avoid confusing readers.

## 9. Configuring Borders and Rendering

TableBuilder takes a TableModel and lets you choose a border style. Common styles include:

| BorderStyle | Appearance |
|---|---|
| oldschool | Plain ASCII characters such as dashes and pipes |
| fancy_light | Light box-drawing characters |
| fancy_double | Double-line borders |
| fancy_heavy | Heavy box-drawing borders |
| air | No borders drawn, leaving whitespace between columns |

Common configuration methods:

~~~java
TableBuilder builder = new TableBuilder(model);

builder.addOutlineBorder(BorderStyle.fancy_light);
builder.addHeaderBorder(BorderStyle.fancy_light);
builder.addHeaderAndVerticalsBorders(BorderStyle.fancy_light);
builder.addFullBorder(BorderStyle.fancy_light);
builder.addInnerBorder(BorderStyle.fancy_light);

Table table = builder.build();
String output = table.render(100);
~~~

Pick only the single border configuration that fits your desired layout; the snippet above lists available APIs rather than calls meant to be chained all together. addHeaderBorder highlights the first row and outer border. addFullBorder draws borders around every cell. addOutlineBorder draws only the outer frame.

render(totalAvailableWidth) takes the maximum available width and returns a String. Choose a width suited to the terminal; overly wide tables can wrap awkwardly or become hard to read on smaller screens.

## 10. Alignment, Wrapping, and Value Formatting

By default, TableBuilder formats values using toString(), sizes columns based on available space, wraps lines at whitespace, and aligns left. These defaults work for simple tables but may fall short for currency amounts, dates, percentages, or long content.

When better presentation is needed, you can customize behavior using a CellMatcher:

- Formatter converts raw values into display strings, such as locale-aware currency formatting.
- SizeConstraints determines column width bounds.
- TextWrapper decides how content is wrapped or truncated.
- Aligner sets left, right, or center alignment per cell.
- CellMatcher selects which group of cells receives the configuration above, such as the quantity column or all cells holding a Map.

Examples of formatting decisions:

| Data | Presentation to consider |
|---|---|
| Prices | Format per locale, including currency unit |
| Dates and times | Use a short, consistent date-time pattern |
| Quantities | Right-align for easy comparison |
| Long descriptions | Wrap or cap width |
| Null values | Display a dash or empty string |
| Identifiers | Keep strings intact; avoid wrapping if possible |

Do not assume that toString() on every data type produces user-friendly output. For dates, money, or nested objects, format values explicitly before putting them into the model or configure a cell formatter.

## 11. Handling Empty Data, Nulls, and Wide Columns

Several edge cases should be handled before rendering:

- **Empty lists:** decide whether to display a header-only table or a “No data” message. When a table has zero data rows, a dedicated message is usually clearer.
- **Null values:** replace with a meaningful string or configure a formatter; do not leave users guessing what a blank cell means.
- **Inconsistent row lengths:** ensure every row has the same column count and field order.
- **Very long strings:** cap widths or wrap so they do not break the terminal layout.
- **Multi-line text:** check how TextWrapper handles newlines; you may need to normalize to a single line or wrap intentionally.
- **Large record counts:** paginate or limit returned rows instead of printing thousands of lines at once.

If data comes from a database, project only the required columns and limit rows at the query/service layer. Do not load an entire large table just to render a single terminal page.

## 12. Package Differences When Upgrading to Spring Shell 4.x

Model names remain familiar, but the table API in Spring Shell 4.0.4 resides in a JLine-specific package:

| Spring Shell 3.1.x | Spring Shell 4.0.4 |
|---|---|
| org.springframework.shell.table.TableModel | org.springframework.shell.jline.tui.table.TableModel |
| org.springframework.shell.table.ArrayTableModel | org.springframework.shell.jline.tui.table.ArrayTableModel |
| org.springframework.shell.table.BeanListTableModel | org.springframework.shell.jline.tui.table.BeanListTableModel |
| org.springframework.shell.table.TableModelBuilder | org.springframework.shell.jline.tui.table.TableModelBuilder |
| org.springframework.shell.table.TableBuilder | org.springframework.shell.jline.tui.table.TableBuilder |
| org.springframework.shell.table.BorderStyle | org.springframework.shell.jline.tui.table.BorderStyle |

Example imports in Spring Shell 3.x:

~~~java
import org.springframework.shell.table.ArrayTableModel;
import org.springframework.shell.table.BorderStyle;
import org.springframework.shell.table.TableBuilder;
import org.springframework.shell.table.TableModel;
~~~

Imports in Spring Shell 4.0.4:

~~~java
import org.springframework.shell.jline.tui.table.ArrayTableModel;
import org.springframework.shell.jline.tui.table.BorderStyle;
import org.springframework.shell.jline.tui.table.TableBuilder;
import org.springframework.shell.jline.tui.table.TableModel;
~~~

When upgrading, update package imports to match the API in use and verify your application's JLine dependencies. If a project only includes the core module without the module providing the JLine table API, imports under jline.tui.table will not exist on the compile classpath.

Do not mix TableModel from the 3.x package with ArrayTableModel or TableBuilder from the 4.x package. Even though class names match, they belong to different packages and are incompatible Java types.

## 13. Common Errors

| Symptom | Possible cause | Fix |
|---|---|---|
| No header row shown | Array lacks a header row or BeanListTableModel uses the propertyNames constructor | Add a first row or use the LinkedHashMap constructor to generate headers |
| Columns appear in the wrong order | Property list or map does not preserve the desired order | Pass propertyNames explicitly or use LinkedHashMap |
| BeanListTableModel fails to read a column | Incorrect property name or object lacks a matching JavaBean property | Check getters and property names |
| Table throws an error when reading a cell | Rows have uneven column counts or wrong indices | Check row sizes and row/column indices |
| Object values render awkwardly | Default formatter calls toString() | Convert values beforehand or configure a formatter |
| Table is too wide | Long content and sizing strategy allocate too much space | Cap width, wrap/crop, and select only essential columns |
| Table has no borders | No border configured or BorderStyle.air is used | Choose addHeaderBorder, addOutlineBorder, or addFullBorder |
| Table imports fail to compile after upgrading to 4.x | Package moved to jline.tui.table | Update imports and check the JLine dependency |
| Duplicate header | Header added in data and again by a bean model | Use only one way to define the header |

## 14. Workflow for Building a Command Table

1. Identify the data source: Object[][], List<Object[]>, List<Bean>, or computed data.
2. Choose ArrayTableModel, TableModelBuilder, BeanListTableModel, or implement TableModel directly.
3. Decide whether the header row comes from the array, the builder, or a LinkedHashMap.
4. Select visible columns and column order; exclude sensitive or internal fields from output.
5. Normalize null values, dates, currency amounts, and long strings before rendering.
6. Use TableBuilder to configure borders, sizing, wrapping, and alignment.
7. Call render(width) with a sensible terminal width.
8. Test the table with empty lists, single rows, multiple rows, and long values.
9. When upgrading to 4.x, switch packages to org.springframework.shell.jline.tui.table and confirm the required module is on the classpath.

## 15. Summary

TableModel is the contract that supplies row-and-column data; TableBuilder decides how that data is presented in the terminal. ArrayTableModel fits two-dimensional arrays or row lists converted to Object[][]. TableModelBuilder helps append data row by row. BeanListTableModel reads properties from a list of JavaBeans, letting you select columns and use LinkedHashMap for header labels.

Choose the model that matches your data shape, keep column counts consistent, control headers, and format values before rendering. Spring Shell 3.1.x uses the org.springframework.shell.table package; the table API in Spring Shell 4.0.4 uses org.springframework.shell.jline.tui.table. When upgrading, update imports and check JLine dependencies along with empty data, nulls, and wide-column edge cases.

## References

- [Spring Shell 3.1.x TableModel API](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/table/TableModel.html) — contract for getRowCount, getColumnCount, getValue, and transpose.
- [Spring Shell 3.1.x ArrayTableModel API](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/table/ArrayTableModel.html) — model backed by a row-major two-dimensional array.
- [Spring Shell 3.1.x BeanListTableModel API](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/table/BeanListTableModel.html) — model from an Iterable of beans, property selection, and header map.
- [Spring Shell 3.1.x TableModelBuilder API](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/table/TableModelBuilder.html) — incremental model creation via addRow and addValue.
- [Spring Shell 3.1.x TableBuilder API](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/table/TableBuilder.html) — border configuration and building a Table.
- [Spring Shell 3.1.x Table API](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/table/Table.html) — rendering tables within available width.
- [Spring Shell 4.0.4 ArrayTableModel API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/ArrayTableModel.html) — two-dimensional array model in the JLine table package.
- [Spring Shell 4.0.4 BeanListTableModel API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/BeanListTableModel.html) — bean list and selected properties.
- [Spring Shell 4.0.4 TableModelBuilder API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/TableModelBuilder.html) — building a model row by row.
- [Spring Shell 4.0.4 TableBuilder API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/TableBuilder.html) — borders, cell matchers, and table construction.
- [Spring Shell 4.0.3 Table API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/Table.html) — formatters, size constraints, wrapping, alignment, and rendering.
