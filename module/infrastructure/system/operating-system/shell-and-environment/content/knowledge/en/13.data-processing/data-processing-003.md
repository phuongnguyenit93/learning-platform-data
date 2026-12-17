# Sorting, Merging, and Aggregating Data

> **Chapter:** Data Processing  
> **Scope:** Turn lines of text and small tables into verifiable results via the shell: **sorting** (`sort`), **deduplicating and counting frequencies** (`uniq`), **combining data** (`cat`, `paste`, `join`), **summing/grouping** (`awk`), and performing equivalent operations on **PowerShell objects**. This lesson focuses on POSIX `sh` and common Unix utilities while clearly highlighting where to distinguish plain text from real CSV, locale behavior, numeric types, and CI usage.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **sorting**, **vertical line concatenation**, **key-based joining**, **deduplication**, **frequency counting**, and **grouped aggregation**; choose the right tool for each requirement.
2. Use `sort` alphabetically, numerically, by key/column, and in reverse order, and understand the effects of `LC_COLLATE` / `LC_ALL`.
3. Explain why `uniq` only processes **adjacent** duplicate lines and when `sort | uniq -c` is needed.
4. Use `awk` to count records, sum quantities, compute total amounts, group by key, and output formatted results.
5. Distinguish `cat`, `paste`, `join`, and `comm`; know the preprocessing requirements for accurate key-based joins.
6. Contrast POSIX/Bash text pipelines with PowerShell object pipelines using `Sort-Object`, `Group-Object`, `Measure-Object`, and `Import-Csv`.
7. Handle headers, empty values, delimiters, negative numbers, data containing whitespace, large files, and discrepancies caused by formatting/locale.
8. Build a sample processing workflow with validation before writing files or making decisions from results.

**Prerequisites:** Familiarity with stdin/stdout/stderr, pipes `|`, redirection `>`, path/variable quoting, and basic shell syntax. Examples operate only on illustrative data and require no accounts, administrative privileges, or network connectivity.

## 2. Mental Model: Flow of Lines, Columns, and Records

A text-processing pipeline typically looks like this:

~~~text
File / stdin
     |
     v
Select records and fields
     |
     v
Sort (sort)
     |
     +----> Deduplicate or count frequency (uniq)
     |
     +----> Join by key (join) or paste by line position (paste)
     |
     +----> Aggregate by group (awk)
     |
     v
stdout / output file / next program
~~~

However, the commands have **distinct responsibilities**:

| Need | Common Unix tool | Key question |
|---|---|---|
| Sort lines | `sort` | Compare full line, numeric value, or which field? |
| Extract unique lines | `sort -u` or `sort | uniq` | Is “duplicate” full-line or key-based? |
| Count identical lines | `sort | uniq -c` | Are identical lines placed adjacent to each other yet? |
| Concatenate files vertically | `cat` | Do you need to keep only a single header line? |
| Merge columns by line position | `paste` | Do the files have the same line count and order? |
| Join tables by key | `join` | Are both sources sorted on the exact key under the same locale? |
| Find intersection/difference of sorted lists | `comm` | Are both files already sorted line lists? |
| Compute sums, counts, averages per group | `awk` | Are numeric formats and delimiters well defined? |
| Process structured data in PowerShell | `Import-Csv` and `*-Object` | Are you working on objects or formatted strings? |

**Key takeaway:** Sorting only changes **order**; merging/joining can change **row/column counts**; aggregation produces **derived values**. Never conflate these three operations.

### 2.1. A Sample Dataset Used Throughout

Suppose we have a file `sales.psv` with `|` separating four fields:

~~~text
region|product|quantity|unit_price
north|pen|4|12
south|book|2|30
north|book|3|30
south|pen|1|12
north|pen|2|12
~~~

Meaning: each line after the header is a transaction; `quantity` and `unit_price` are **illustrative integers**, with no taxes or specific currency units.

Calculate manually for a “ground truth reference”:

| Region | Transactions | Total quantity | Total amount |
|---|---:|---:|---:|
| `north` | 3 | 4 + 3 + 2 = **9** | 4×12 + 3×30 + 2×12 = **162** |
| `south` | 2 | 2 + 1 = **3** | 2×30 + 1×12 = **72** |
| **Overall** | **5** | **12** | **234** |

In this lesson, `.psv` is simply a name for **simple pipe-separated values**; it is not a general-purpose CSV standard and **cannot handle a value containing an unescaped `|`**. In real data, the format may be CSV with quoting rules, TSV, JSON, JSON Lines, or database exports: choose a parser matching the real format.

## 3. Preparing Sample Data Safely

To experiment, create a **new, separate** directory in a writable location. Verify `data-processing-lab` does not already exist so old data is not overwritten:

~~~sh
(
    if [ -e './data-processing-lab' ]; then
        printf '%s\n' 'ERROR: lab directory already exists' >&2
        exit 1
    fi

    mkdir './data-processing-lab' || exit 1
    cd './data-processing-lab' || exit 1

    cat > './sales.psv' <<'DATA'
region|product|quantity|unit_price
north|pen|4|12
south|book|2|30
north|book|3|30
south|pen|1|12
north|pen|2|12
DATA

    printf 'Created %s\n' "$PWD/sales.psv"
)
~~~

The `(...)` block is a **subshell**: when it finishes, the parent terminal's CWD is unchanged. The `sales.psv` file stays inside `data-processing-lab`, so subsequent commands can be run by:

~~~sh
cd './data-processing-lab'
~~~

Only run `cd` if the directory was created successfully. **Do not delete or overwrite an existing directory of the same name** just to follow the example. The snippets below assume you are inside the lab directory containing `sales.psv`, unless otherwise noted.

To inspect the sample file before processing:

~~~sh
cat './sales.psv'
~~~

If the output does not match the six sample lines, stop and verify the workspace instead of accidentally processing real files. If you are in PowerShell, use the separate data-creation steps in the PowerShell lab section; do not paste POSIX heredoc syntax into PowerShell.

## 4. Sorting Text Lines with `sort`

### 4.1. Alphabetical Sorting

~~~sh
printf '%s\n' pear apple orange apple | LC_ALL=C sort
~~~

Output:

~~~text
apple
apple
orange
pear
~~~

`sort` reads lines from stdin, sorts them, and writes to stdout. By default, it **does not remove duplicate copies**; both `apple` lines remain.

### 4.2. Reversing Order and Deduplicating

~~~sh
printf '%s\n' pear apple orange apple | LC_ALL=C sort -r
printf '%s\n' pear apple orange apple | LC_ALL=C sort -u
~~~

The first command outputs:

~~~text
pear
orange
apple
apple
~~~

The second command outputs:

~~~text
apple
orange
pear
~~~

Common options:

| Option | Effect | Notes |
|---|---|---|
| `-r` | Reverse comparison order. | Z–A or largest–smallest depending on comparison key. |
| `-u` | Keep only unique records under current comparison. | If using `-k` keys, “duplicate” can mean duplicate key, not full-line duplicate. |
| `-n` | Compare numerically. | Differs from lexicographical comparison. |
| `-t CHAR` | Choose field delimiter. | Use the delimiter matching the data. |
| `-k START[,END]` | Choose field/character range as key. | Specify the **end field** to prevent the key from extending to the end of the line. |
| `-c` | Check whether input is already sorted. | Reports error and returns non-zero if out of order. |
| `-m` | Merge **already-sorted** inputs. | Does not replace sorting when inputs are unordered. |

You do not need to modify the file to see results: `sort './sales.psv'` only **prints** sorted lines. To save, add stdout redirection to a verified destination file.

### 4.3. Default Order Is Text Order, Not Numeric Order

~~~sh
printf '%s\n' 2 10 3 -5 | LC_ALL=C sort
~~~

Character-based output:

~~~text
-5
10
2
3
~~~

To sort numbers:

~~~sh
printf '%s\n' 2 10 3 -5 | LC_ALL=C sort -n
~~~

Output:

~~~text
-5
2
3
10
~~~

A column containing **numbers stored as strings** is a classic case requiring `-n`. However, for decimals, dot/comma notation and locale can affect parsing; define the input format clearly.

## 5. Sorting by Field and Numerically

### 5.1. Removing the Header Line Before Sorting Data

In `sales.psv`, the first line contains column names, not a transaction. If you pass the entire file into sort, the header will be sorted along with the data.

In this example with a single header, you can use:

~~~sh
awk 'NR > 1' './sales.psv' | LC_ALL=C sort
~~~

`NR` in `awk` is the **ordinal number of records** read; `NR > 1` skips the first line. On real data, check whether there are multiple headers, blank lines, or comments before skipping only the first record.

### 5.2. Selecting Columns with `-t` and `-k`

~~~sh
awk 'NR > 1' './sales.psv' |
    LC_ALL=C sort -t '|' -k 1,1 -k 2,2
~~~

Output:

~~~text
north|book|3|30
north|pen|2|12
north|pen|4|12
south|book|2|30
south|pen|1|12
~~~

Meaning:

- `-t '|'`: treat `|` as the field delimiter.
- `-k 1,1`: primary key is only **field 1** (region).
- `-k 2,2`: secondary key is **field 2** (product).
- If both keys are equal, records may be tie-broken by other comparison criteria of the implementation; do not assume “preserve original order” without using stable mode properly and verifying requirements.

### 5.3. Sorting by a Numeric Column: Mind the Key End Position

~~~sh
awk 'NR > 1' './sales.psv' |
    LC_ALL=C sort -t '|' -k 3,3n
~~~

Output sorted by ascending `quantity`:

~~~text
south|pen|1|12
north|pen|2|12
south|book|2|30
north|book|3|30
north|pen|4|12
~~~

Here `3,3n` means **third field, ending at the third field, numeric comparison**. Writing `-k 3` is not the same as `-k 3,3`: the key can span from field 3 to the end of the line. Results with equal quantities may reorder depending on fallback comparison; if secondary order matters, declare a secondary key explicitly.

For example, descending by quantity, then ascending by region:

~~~sh
awk 'NR > 1' './sales.psv' |
    LC_ALL=C sort -t '|' -k 3,3nr -k 1,1
~~~

In this example, `n` is numeric comparison, `r` reverses **the numeric key**, while `-k 1,1` has no `r` and thus sorts ascending alphabetically. Some systems have extensions beyond POSIX; when portability is required, use features supported by the target environment and test actual output.

### 5.4. Locale Affects String and Numeric Comparison

Sort results can change depending on the process's `LC_COLLATE` and `LC_ALL`, especially with accented letters, upper/lowercase, and number formatting.

~~~sh
LC_ALL=C sort './names.txt'
~~~

`LC_ALL=C` **applies only to that `sort` invocation**, without modifying the entire terminal environment. Using a fixed locale helps a CI pipeline achieve **reproducible** results, though C ordering is not necessarily natural Vietnamese alphabetical order.

**Note:** For Vietnamese data that needs linguistic sorting, choose an appropriate locale/collation method instead of forcing `C` as a universal rule. For machine data analysis, document the input locale and decimal separator convention.

## 6. `uniq`: Deduplicating and Counting Frequencies of Adjacent Lines

`uniq` compares **consecutive** lines. It does not sort automatically and does not guarantee detecting identical duplicates located far apart.

~~~sh
printf '%s\n' apple pear apple | uniq
~~~

Output:

~~~text
apple
pear
apple
~~~

The two `apple` lines are not adjacent, so both are printed. To deduplicate across the entire list:

~~~sh
printf '%s\n' apple pear apple | LC_ALL=C sort | uniq
~~~

Output:

~~~text
apple
pear
~~~

### 6.1. Counting Each Value with `uniq -c`

~~~sh
printf '%s\n' apple pear apple apple orange pear |
    LC_ALL=C sort |
    uniq -c
~~~

Output values:

~~~text
      3 apple
      1 orange
      2 pear
~~~

`uniq -c` usually pads counts with leading spaces; if you need to parse results, do not depend on the exact number of spaces in human-readable output. When structured tabular output is needed, use `awk` or a self-defined output format.

### 6.2. Highest Frequency: Needs a Numeric Sort Step

~~~sh
printf '%s\n' apple pear apple apple orange pear |
    LC_ALL=C sort |
    uniq -c |
    LC_ALL=C sort -nr
~~~

In essence, `3 apple` appears before `2 pear` and `1 orange`. Processing order:

1. `sort` brings duplicates adjacent to each other.
2. `uniq -c` counts each adjacent group.
3. `sort -nr` sorts result lines by descending count.

Do not confuse `uniq` with `sort -u`: both can produce a set of unique lines, but `uniq` only knows adjacent lines, whereas `sort -u` sorts and deduplicates by **comparison key**.

### 6.3. Counting Occurrences of One Field

In the sample file, to count **number of transactions** per region:

~~~sh
awk -F '|' 'NR > 1 { print $1 }' './sales.psv' |
    LC_ALL=C sort |
    uniq -c
~~~

Output:

~~~text
      3 north
      2 south
~~~

`awk -F '|'` splits each line on `|`; `$1` is the region field. This is a **record count**, different from **total quantity**. In the sample data, the north region has **3 transactions** but **9 items**.

## 7. `awk`: Summing and Aggregating over Records

`awk` can read lines, split fields, perform arithmetic, and print results. With the sample file:

~~~sh
LC_ALL=C awk -F '|' '
NR == 1 { next }
{
    rows++
    total_qty += $3
    total_amount += $3 * $4
}
END {
    printf "rows=%d\n", rows
    printf "quantity=%.0f\n", total_qty
    printf "amount=%.0f\n", total_amount
}' './sales.psv'
~~~

Output:

~~~text
rows=5
quantity=12
amount=234
~~~

### 7.1. Structure of an `awk` Program

| Component | Meaning |
|---|---|
| `-F '|'` | Choose `|` as the field delimiter (input field separator). |
| `NR` | Number of records read across the current input so far. |
| `NF` | Number of fields `awk` identifies in the current record. |
| `$1`, `$3`, `$4` | Region, quantity, and unit_price respectively on the sample data. |
| `NR == 1 { next }` | Skip the header and move to the next line. |
| `rows++` | Increment transaction count by one. |
| `total_qty += $3` | Accumulate item quantity across transactions. |
| `total_amount += $3 * $4` | Accumulate line total for each transaction. |
| `END { ... }` | Run after reading input to print summary results. |

`awk` usually converts field values to numbers automatically when used with arithmetic operators. **Do not treat this as validity checking:** invalid strings may be converted to numbers in ways that yield wrong results without raising errors. With real data, validate schema and types before computing.

### 7.2. Average, Minimum, and Maximum

Example average quantity per transaction:

~~~sh
LC_ALL=C awk -F '|' '
NR == 1 { next }
{
    n++
    sum += $3
}
END {
    if (n > 0)
        printf "average=%.2f\n", sum / n
    else
        print "no data"
}' './sales.psv'
~~~

Output:

~~~text
average=2.40
~~~

This average is **12 items / 5 transactions**, not the average unit_price and not a weighted average price.

To find min/max quantity, initialize from the **first data record**, rather than defaulting min to 0 (since data might be all positive or all negative):

~~~sh
LC_ALL=C awk -F '|' '
NR == 1 { next }
!have {
    minimum = $3
    maximum = $3
    have = 1
    next
}
{
    if ($3 < minimum) minimum = $3
    if ($3 > maximum) maximum = $3
}
END {
    if (have) printf "min=%.0f max=%.0f\n", minimum, maximum
    else print "no data"
}' './sales.psv'
~~~

Output:

~~~text
min=1 max=4
~~~

### 7.3. Distinguishing Sum, Count, and Group Count

In real statistics, name metrics clearly:

- **Row count**: number of transactions, `5`.
- **Quantity sum**: total number of items, `12`.
- **Distinct regions**: number of distinct regions, `2`.
- **Revenue-like amount** in the sample data: sum of `quantity × unit_price`, equal to `234`.

These calculations measure **different things**; do not call them all “count”. When reporting, state the data definitions, time range, and rules for missing values.

## 8. Grouping by Key (*group by*) with Associative Arrays in `awk`

### 8.1. Counting and Summing by Region

~~~sh
LC_ALL=C awk -F '|' '
NR == 1 { next }
{
    region = $1
    rows[region]++
    quantity[region] += $3
    amount[region] += $3 * $4
}
END {
    for (region in rows) {
        printf "%s|%d|%.0f|%.0f\n",
            region, rows[region], quantity[region], amount[region]
    }
}' './sales.psv' |
    LC_ALL=C sort -t '|' -k 1,1
~~~

Output:

~~~text
north|3|9|162
south|2|3|72
~~~

`rows[region]`, `quantity[region]`, and `amount[region]` are `awk` **associative arrays**, indexed by region name. Each time a transaction is read, the metrics for that region are updated.

**Why is there still a `sort` at the end?** The iteration order of `for (region in rows)` **is not guaranteed** to be alphabetical or insertion order. If output is used in docs/CI, sorting explicitly by key keeps results consistent.

### 8.2. Aggregating by Region–Product Pair

A composite key can consist of two fields. For sample data without delimiters inside field values, you can form a composite key:

~~~sh
LC_ALL=C awk -F '|' '
NR == 1 { next }
{
    key = $1 SUBSEP $2
    quantity[key] += $3
}
END {
    for (key in quantity) {
        split(key, fields, SUBSEP)
        printf "%s|%s|%.0f\n", fields[1], fields[2], quantity[key]
    }
}' './sales.psv' |
    LC_ALL=C sort -t '|' -k 1,1 -k 2,2
~~~

Output:

~~~text
north|book|3
north|pen|6
south|book|2
south|pen|1
~~~

`SUBSEP` is `awk`'s convention for separating multi-part array subscripts. This works for simple field values, but if data can contain internal separators you need an appropriate key structure or parser rather than concatenating strings with a character prone to collisions.

### 8.3. Counting Distinct Groups

~~~sh
LC_ALL=C awk -F '|' '
NR == 1 { next }
{ seen[$1] = 1 }
END {
    for (key in seen) groups++
    printf "regions=%d\n", groups
}' './sales.psv'
~~~

Output:

~~~text
regions=2
~~~

Counting distinct values requires storing seen keys or an equivalent mechanism. For data with a very large number of keys, `awk` arrays can consume substantial memory; consider `sort -u` or a suitable data-processing system.

### 8.4. Warning on Currency and Very Large Numbers

In the example, quantity and unit_price are small integers, so `$3 * $4` is easy to illustrate. With real currency, floating-point decimals can suffer from representation errors or rounding rules. When financial precision is required, use **integers in the smallest unit** when appropriate (such as cents), decimal arithmetic, or domain tools with explicit rounding rules. Do not use the `awk` example by default for arbitrary exact monetary calculations.

## 9. Vertical Concatenation, Positional Merging, and Key-Based Joining Are Different

### 9.1. `cat`: Concatenating Sources Vertically

~~~sh
cat './part-a.txt' './part-b.txt'
~~~

`cat` writes the contents of file A followed by file B to stdout; it **does not deduplicate**, merge columns, or check schemas. If both files have a header, the output has **two header lines**.

For example, if two files share the same single header line, you can keep the header only from the first file:

~~~sh
awk 'FNR == 1 && NR != 1 { next } { print }' \
    './part-a.psv' './part-b.psv'
~~~

`FNR` is the record index **within the current file**, reset on each new file; `NR` continues counting total records across files. This pattern is valid only when files share the same schema/header; inspect files beforehand, especially for empty files, comments, or differing columns.

### 9.2. `paste`: Merging by Line Position

Suppose `regions.txt` contains:

~~~text
north
south
~~~

and `managers.txt` contains:

~~~text
Linh
Minh
~~~

The command:

~~~sh
paste -d '|' './regions.txt' './managers.txt'
~~~

produces:

~~~text
north|Linh
south|Minh
~~~

`paste` pairs **line 1 with line 1**, **line 2 with line 2**; it **does not match on a common key**. If one file is missing a line or the two sources are sorted in different orders, the result can silently assign the wrong manager without reporting an error.

If you have only one source and want to join multiple lines into fields on a single line, some versions of `paste` support `-s` (serial) mode; check the behavior when line counts do not divide evenly or delimiters need escaping.

### 9.3. `join`: Joining Two Tables by Key

Unlike `paste`, `join` uses the **value of a key field** to combine lines from two files.

Example file A (no header):

~~~text
north|Northern area
south|Southern area
~~~

and file B:

~~~text
north|3|9|162
south|2|3|72
~~~

Both files are sorted by the first field. When they are in the same directory:

~~~sh
LC_ALL=C join -t '|' -1 1 -2 1 './regions.sorted.psv' './totals.sorted.psv'
~~~

output:

~~~text
north|Northern area|3|9|162
south|Southern area|2|3|72
~~~

Options `-1 1` and `-2 1` select the first field as the join key for file 1 and file 2. `join` prints the common key followed by the remaining fields per program rules.

**Critical precondition:** both sources must be **sorted on the join key**, using compatible comparison rules (often fixing `LC_ALL=C` when appropriate for machine data). Merely knowing each file “was sorted once” is not enough: it must be sorted **on the exact column being used as the key**.

### 9.4. Duplicate Keys Produce Cartesian Combinations

If region `north` appears on two lines in file A and three lines in file B, a key-based join can produce **six matched pairs** for that region. This is not a shell bug, but many-to-many join semantics.

Before joining to build a report, identify which side's key is expected to be **unique**. If you want one row per region, **aggregate by region first** and then join region metadata.

### 9.5. `comm`: Comparing Two Sorted Lists

Given two files, each a sorted list of region names:

~~~text
regions-a.txt:    north, south
regions-b.txt:    east, north
~~~

`comm` separates lines unique to A, unique to B, and present in both; columns are typically tab-separated. To print **only lines present in both**:

~~~sh
LC_ALL=C comm -12 './regions-a.sorted.txt' './regions-b.sorted.txt'
~~~

Expected output with the sample contents:

~~~text
north
~~~

Both inputs must already be sorted under the same rules. `comm -12` is not a join returning additional columns, but a comparison of **two line lists**.

## 10. Merging Already-Sorted Files with `sort -m`

If two files truly **are already sorted by the same key, same locale, and same rules**, `sort -m` can merge two sorted streams without performing a full re-sort in the usual way.

~~~sh
LC_ALL=C sort -m './batch-a.sorted.txt' './batch-b.sorted.txt'
~~~

Preconditions matter more than command brevity:

1. Both files must be sorted according to the **exact same criteria**.
2. Field format, delimiters, empty-value handling, and locale must be compatible.
3. Merging only creates a **combined sorted stream**; it does not automatically group-by or deduplicate unless additional appropriate flags are used.

If you are unsure whether a file is sorted, **verify** with `sort -c` using the matching key options or re-sort in an explicit step. If the goal is to merge reports by key and sum quantities, `sort -m` alone **does not** compute summed quantities.

## 11. Validating Data Before Sorting and Aggregating

Simple examples often assume every line is well-formed. In real work, **input data errors** are more dangerous than syntax errors because results can look plausible yet be wrong.

### 11.1. Schema Validation

For the `sales.psv` sample, each transaction must have exactly four fields, non-empty region/product, and non-negative ASCII digits for quantity/unit_price. You can use a **read-only** validation step:

~~~sh
if LC_ALL=C awk -F '|' '
    NR == 1 {
        if ($0 != "region|product|quantity|unit_price") exit 2
        next
    }
    NF != 4 || $1 == "" || $2 == "" ||
    $3 !~ /^[0-9]+$/ || $4 !~ /^[0-9]+$/ {
        exit 2
    }
    END {
        if (NR < 2) exit 2
    }
' './sales.psv'
then
    printf '%s\n' 'Input schema: valid'
else
    printf '%s\n' 'ERROR: invalid sales data' >&2
fi
~~~

With the sample data, the command prints:

~~~text
Input schema: valid
~~~

This is **minimal schema validation**; it does not validate numeric ranges, key lengths, embedded newlines inside fields, memory limits, or whether real data makes business sense. The `awk` step above also intentionally reports failure by exit status rather than printing raw lines of potentially sensitive data.

**Note:** When running this `if` block directly in an interactive terminal, a failure does not automatically exit the shell session. In a pipeline script, you need to decide that on invalid input it **stops further work** with a clear exit code.

### 11.2. Do Not Use `awk -F ','` as a General CSV Parser

CSV can contain quoted fields with commas, escaped double quotes, or newlines:

~~~csv
name,city,count
"Lan, Nguyen","Ho Chi Minh City",2
~~~

`awk -F ','` will split the `"Lan, Nguyen"` field incorrectly. Therefore:

- For genuine **CSV** tables: use an application CSV parser or tool supporting standard CSV, such as `Import-Csv` in PowerShell when format matches.
- For simple TSV: use tab delimiter when guaranteed data contains no unescaped tabs inside fields.
- For JSON/JSON Lines: use a JSON parser instead of splitting strings on arbitrary delimiters.

Do not equate a file having a `.csv` or `.tsv` extension with the data conforming properly to the standard; verify the data source and schema.

### 11.3. Empty Values, Duplicates, and Malformed Records

Decide beforehand how to handle:

1. **Blank lines:** skip or fail?
2. **Missing columns:** drop, fill default value, or abort?
3. **Empty numbers:** zero or missing data?
4. **Duplicate transactions:** valid repeated events or duplicates to drop?
5. **Missing join keys:** drop, error, or keep row with empty fields?

For example, `sort -u` across whole transactions removes **identical lines**. Yet two independent transactions with the same region, product, quantity, and unit_price can still be **two real events**. Do not deduplicate business data without a clear definition of duplicate keys.

## 12. Pipelines: Operation Order and Error Checking

### 12.1. Different Orders for Different Questions

To count region occurrences:

~~~sh
awk -F '|' 'NR > 1 { print $1 }' './sales.psv' |
    LC_ALL=C sort |
    uniq -c
~~~

To sum quantity by region:

~~~sh
LC_ALL=C awk -F '|' '
NR > 1 { quantity[$1] += $3 }
END {
    for (region in quantity)
        printf "%s|%.0f\n", region, quantity[region]
}' './sales.psv' |
    LC_ALL=C sort
~~~

The first result is `north: 3 transactions` and `south: 2 transactions`. The second result is `north: 9 items` and `south: 3 items`.

Both pipelines are syntactically valid, yet solve **two different problems**. Define the **unit of counting** clearly before picking commands.

### 12.2. Pipes Pass stdout to stdin; They Do Not Automatically Sum Results

`A | B` passes **stdout of A** into **stdin of B**. It does not sum, group, or re-synchronize record order on its own. Transformations are still performed by `A` and `B` according to their own semantics.

For instance, `cat file1 file2 | sort` concatenates and sorts lines; `join file1 file2` joins by key. Both can produce a multi-line table, yet their intent and risks differ completely.

### 12.3. Pipeline Exit Codes: An Easily Hidden Error

In POSIX sh, the exit code of a standard pipeline is the code of the **last command**, not necessarily reflecting failure in an earlier command.

~~~sh
awk -F '|' 'NR > 1 { print $1 }' './sales.psv' |
    LC_ALL=C sort |
    uniq -c
~~~

If `awk` cannot read the file, subsequent commands may still run on empty input and finish successfully. Do not conclude the whole pipeline succeeded solely from `uniq`'s exit code.

Some shells like Bash have `set -o pipefail` to change how pipeline exit codes are aggregated; **POSIX `sh` does not require `pipefail` support**. When absolute correctness is needed in a portable script, split the pipeline into steps with exit-code checks and safely managed intermediate output.

### 12.4. Do Not Overwrite Input Files with Arbitrary Redirection

**Wrong and dangerous:**

~~~sh
# Do not run this:
# sort './sales.psv' > './sales.psv'
~~~

In many shells, `>` opens and truncates the destination file **before** `sort` starts reading, losing the original data.

Instead, save results to a **different file** in the workspace, inspect it, and only replace files via a recoverable workflow. If you just want to view results, leave stdout on the terminal without adding `>`.

### 12.5. Use Consistent Locale Across the Pipeline

If `sort` and `join` use different collation rules, `join` may return missing or wrong matches. When processing machine data with ASCII keys, fix `LC_ALL=C` for **all relevant commands**, not just one:

~~~sh
LC_ALL=C sort -t '|' -k 1,1 './input.psv'
~~~

When processing Vietnamese strings, a linguistically appropriate locale or comparison library may be needed. **Determinism** and **desired linguistic order** are two goals that must be stated explicitly.

## 13. PowerShell: Data Is Objects, Not Just Lines of Text

In PowerShell, cmdlet pipelines typically pass **objects**. When importing CSV, you can access fields via properties rather than splitting strings by column number.

### 13.1. Reading Sample Data with `Import-Csv`

Assuming the current directory contains `sales.psv` as in section 2:

~~~powershell
$rows = Import-Csv -LiteralPath './sales.psv' -Delimiter '|'
$rows | Select-Object -First 2
~~~

The output contains two objects with `region`, `product`, `quantity`, and `unit_price` properties. Output may display as a table or list depending on the host.

**Key point:** `Import-Csv` by default creates property values as **strings**, even when data looks numeric. Therefore, to sort numerically or perform math, you must cast/validate values.

### 13.2. `Sort-Object`: Sorting by Property

~~~powershell
$rows | Sort-Object -Property region, product |
    Select-Object region, product, quantity
~~~

The `-Property` parameter tells PowerShell which properties to compare. To sort `quantity` as an **integer**, rather than as a string:

~~~powershell
$rows |
    Sort-Object -Property { [int]$_.quantity } |
    Select-Object region, product, quantity
~~~

For example, `quantity` values `2` and `10` show the difference: under string comparison, `10` sorts before `2`; when cast to integers, `2` sorts before `10`.

If a value can be empty or non-numeric, `[int]` can throw an error or give unexpected results. Before sorting, validate or convert to a type with clear error rules.

### 13.3. `Group-Object`: Counting Records by Key

~~~powershell
$rows |
    Group-Object -Property region |
    Sort-Object Name |
    Select-Object Name, Count
~~~

Resulting values:

~~~text
Name   Count
north  3
south  2
~~~

`Group-Object` groups objects sharing the same `region` and provides `Count` as the **number of objects in the group**, equivalent to transaction count if each object is one transaction. It **does not automatically sum quantity**.

### 13.4. `Measure-Object`: Sum, Average, Min/Max

~~~powershell
$rows |
    ForEach-Object { [int]$_.quantity } |
    Measure-Object -Sum -Average -Minimum -Maximum
~~~

Expected results:

| Metric | Value |
|---|---:|
| `Count` | 5 |
| `Sum` | 12 |
| `Average` | 2.4 |
| `Minimum` | 1 |
| `Maximum` | 4 |

Here `ForEach-Object` turns each transaction object into **an integer quantity** before `Measure-Object` receives it. Summing differs from object counting and differs from group count.

### 13.5. Grouping + Summing per Group with Objects

~~~powershell
$groups = $rows | Group-Object -Property region

$summary = foreach ($group in $groups) {
    $qty = 0
    $amount = 0

    foreach ($item in $group.Group) {
        $q = [int]$item.quantity
        $price = [int]$item.unit_price
        $qty += $q
        $amount += $q * $price
    }

    [pscustomobject]@{
        Region = $group.Name
        Transactions = $group.Count
        Quantity = $qty
        Amount = $amount
    }
}

$summary | Sort-Object -Property Region
~~~

Resulting values:

~~~text
Region  Transactions  Quantity  Amount
north              3         9     162
south              2         3      72
~~~

`$summary` still holds **objects with named properties**, not space-padded text lines. You can continue filtering, sorting, exporting to CSV, or passing them to other cmdlets.

**Do not** place `Format-Table` in the middle of a pipeline if subsequent steps still need structured data: `Format-Table` produces formatting objects for display, not a CSV table or the original business objects.

### 13.6. `Sort-Object -Unique` Is Not Frequency Counting

~~~powershell
$rows | Sort-Object -Property region -Unique |
    Select-Object region
~~~

This yields unique regions, yet each output row represents a single retained object; it does not tell how many transactions occurred in the region. When you need **frequencies**, use `Group-Object` and inspect `Count`. When you need **total quantity**, compute the sum across the group's items.

### 13.7. Exporting the Summary Table

Once you have `$summary`, you can export it to CSV at a **writable path**:

~~~powershell
# Run only when you intend to write the target file:
# $summary | Sort-Object Region |
#     Export-Csv -LiteralPath './summary.csv' -NoTypeInformation
~~~

Across PowerShell versions, default CSV encoding can differ. If the file will be consumed by another program, choose `-Encoding` matching the PowerShell version and the receiving system's requirements, then read it back with a CSV parser to verify.

## 14. Comparing POSIX/Bash and PowerShell Pipeline Models

| Need | POSIX sh + text utilities | PowerShell |
|---|---|---|
| Read file line-by-line | `cat file`, `awk`, `sort`. | `Get-Content` returns strings per line; `Import-Csv` builds objects per column. |
| Sort alphabetically | `LC_ALL=C sort` (when fixed C order is needed). | `Sort-Object -Property Name`. |
| Sort numerically | `sort -n` or `sort -t '|' -k 3,3n`. | `Sort-Object { [int]$_.quantity }`. |
| Deduplicate lines | `sort -u` or `sort | uniq`. | `Sort-Object -Unique` or key-based object handling. |
| Count frequencies | `sort | uniq -c`. | `Group-Object` then read `Count`. |
| Aggregate | `awk` with variables/associative arrays. | `Group-Object` + computation, or `Measure-Object`. |
| Concatenate files | `cat a b`. | `Get-Content a,b` to read strings; mind encoding. |
| Merge by line position | `paste`. | Array/zip logic with size checks; do not use `-join` to simulate a key join. |
| Join by key | `join` on two pre-sorted files. | Hashtable/object lookup; handle missing/duplicate keys explicitly. |
| Export structured table | `awk` formatted print or proper CSV writer. | `Export-Csv` on objects. |

### 14.1. Text Sorting and Object Sorting Do Not Give Identical Order by Default

`sort` is affected by Unix locale and key comparison rules. `Sort-Object` in PowerShell has its own comparison/culture mechanisms, which can differ from byte-order `LC_ALL=C`. If you need reports **reproducible across platforms**, choose and document normalization rules, data types, and collation instead of expecting both tools to agree on Unicode.

### 14.2. Data Types Are an Explicit Responsibility

In POSIX, `sort -n` evaluates key substrings numerically; `awk` has arithmetic operators and conversion rules. In PowerShell, data imported from CSV starts out as strings, so the author must choose `[int]`, `[decimal]`, or another suitable type.

Do not assume strings `1,500`, `1.500`, and `1500` mean the same number across every locale/parser; normalize format and interpretation **before** comparing or calculating.

### 14.3. Joining Objects by Key in PowerShell

Given `$summary` by region, an illustrative lookup:

~~~powershell
$regionNames = @{
    north = 'Northern area'
    south = 'Southern area'
}

$enriched = foreach ($row in $summary) {
    if (-not $regionNames.ContainsKey($row.Region)) {
        throw 'A region lookup key was missing'
    }

    [pscustomobject]@{
        Region = $row.Region
        RegionName = $regionNames[$row.Region]
        Transactions = $row.Transactions
        Quantity = $row.Quantity
        Amount = $row.Amount
    }
}

$enriched | Sort-Object Region
~~~

This is an example of **key-based lookup via hashtable**, not PowerShell's `-join`. The `-join` operator in PowerShell **concatenates array elements into a string**, not a relational table join. For joining large datasets, use appropriate join/dataset tooling rather than treating the sample hashtable as optimal for all scales.

**Warning:** Keys in a standard PowerShell hashtable are typically compared case-insensitively, whereas text keys in `LC_ALL=C sort` are case-sensitive. Define this in business requirements if data can contain both `north` and `North`.

## 15. Correct Results Also Depend on Environment and Data Size

### 15.1. Large Inputs: Sort May Use Disk, Grouping May Use Memory

- `sort` on Unix systems can typically use temporary files and external sorting for large data; consider temp disk space, permissions, max capacity, and sensitive data.
- `awk` group-by arrays retain info for every key encountered; a huge number of distinct keys can grow memory usage.
- `Import-Csv | Group-Object` in PowerShell can also consume considerable memory because it collects objects.
- If data is too large or requires complex multi-table joins/group-bys, consider a database, columnar data tool, streaming system, or dedicated library instead of forcing a shell pipeline to keep all groups in RAM.

Do not take a pipeline that runs fine on five rows as proof it suits hundreds of millions of rows. For sensitive data, also check **where temporary files are stored, their permissions, and their retention**.

### 15.2. Lines, Bytes, and Encoding

Text tools can encounter issues when:

- Files have CRLF and `\r` remains attached to the last field.
- Data contains NUL or binary bytes, rather than ordinary line-oriented text.
- Files lack a trailing newline and tools handle that differently.
- File encoding is UTF-8, UTF-16, or another code page, while the shell/parser assumes something else.
- Keys contain Vietnamese diacritics and require linguistic sorting.

Verify input data is in the expected format. Do not batch-replace `\r`, trim whitespace, or convert encodings before knowing whether those are **data** or **control characters** permitted inside fields.

### 15.3. Filenames Are Not Arbitrary Data Lines

On Unix, filenames can contain newlines. If you use line tools to process a **list of filenames** without an appropriate encoding/record separator, a file with a newline in its name can appear as two records. For arbitrary file lists, use NUL-delimited rules and supporting tools, noting that options like `sort -z` are implementation features (not universal POSIX options).

In this lesson, sample files contain **line-oriented transaction records**, not lists of untrusted filenames.

### 15.4. Do Not Log Sensitive Data to Debug Grouping/Sorting

In real data, fields can contain tokens, personal names, identifiers, or confidential business details. Do not debug by running `cat` on the entire dataset in CI logs or printing entire objects. Instead, use synthetic or redacted datasets and log **error codes, record counts, and schema valid/invalid status** where policy permits.

### 15.5. Aggregation Rules Must Be Documented

Alongside tools, a reliable report should state:

1. Which column is the key and whether comparison is case-sensitive.
2. Whether metrics are sums, simple averages, weighted averages, or frequencies.
3. How missing/duplicate data is handled.
4. What unit currency values use, rounding rules, and precision limits.
5. Which key and locale determine output order.
6. Whether the pipeline stops and reports an error if one step fails.

## 16. Common Errors and How to Fix Them

### 16.1. “`sort` places 10 before 2”

You are sorting **strings**. Check which column is being compared and use `-n` or `-k field,fieldn` for the numeric format; in PowerShell, cast to a numeric type inside `Sort-Object`.

### 16.2. “`uniq` does not remove all duplicate lines”

`uniq` only processes identical lines that are **adjacent**. To consider the whole input, usually sort first: `LC_ALL=C sort | uniq`. But evaluate whether identical rows are **valid transactions** that should not be blindly deleted.

### 16.3. “Region frequency is right, but item total is wrong”

`uniq -c` counts **the number of lines in each group**. It does not sum the quantity field. Use `awk` to sum `$3` by region or sum object properties in PowerShell.

### 16.4. “`sort -k 3` produces confusing results”

`-k 3` can use a key spanning from field 3 **to the end of the line**. If you want only field 3, specify the end position with `-k 3,3n` and verify the `-t` delimiter.

### 16.5. “`paste` misaligns information”

`paste` pairs lines by **position**. If tables need to match by region/ID, join by key and verify key uniqueness/compatibility.

### 16.6. “`join` drops many records”

Verify both files are sorted by the **exact key** under the **same locale**, whether keys repeat, and whether values have missing/trailing whitespace. Standard `join` outputs only matching pairs (inner join); to retain unmatched lines, choose appropriate options/output rules for your tool and requirements.

### 16.7. “PowerShell imported CSV, yet quantity sort is wrong”

`Import-Csv` usually stores columns as strings. Validate and cast numerically in the `Sort-Object` expression or convert data into objects with numeric properties.

### 16.8. “`Group-Object` gives 3, yet the report asks for 9”

A group's `Count` is the **number of transaction objects**, not the sum of `quantity`. Confirm the business metric and then use `Measure-Object` or a summation loop.

### 16.9. “CSV data with commas in names is split wrongly”

`awk -F ','` is not a standard CSV parser. Use a CSV library/parser, understand quote/escape rules, and check rows for embedded newlines in fields.

### 16.10. “Output order changes on another machine”

Locale, encoding, case comparison, and tie-breaking rules may differ. Lock down sort keys and collation; do not assume `awk` array iteration order or PowerShell group order is stable without sorting.

### 16.11. “Empty report yet pipeline reports success”

An upstream stage may fail while the final stage succeeds on empty stdin. Check the status of each critical stage and validate that results have the expected row count/schema instead of checking only the last command's status.

### 16.12. “Running `sort input > input` makes the file vanish”

Redirection `>` can truncate the file before `sort` reads it. Never use the same path for input and `>`; write to a separate verified file and replace safely only if actually needed.

## 17. POSIX sh/Bash Lab: Sorting, Grouping, and Joining in an Isolated Workspace

**Goal:** From five transactions, create a summary table by region, check record counts, join region display names, and cross-check the results against the hand calculation in section 2. The lab installs no software, uses no network access, and **never modifies your original data**.

**Setup:** Run from a writable directory; ensure subdirectory `aggregation-practice` does not exist. The entire block runs in a subshell so the parent terminal's CWD and variables remain unchanged. Output files are created **only** inside the new lab directory.

### 17.1. Run as a Single Block

~~~sh
(
    if [ -e './aggregation-practice' ]; then
        printf '%s\n' 'ERROR: lab directory already exists' >&2
        exit 1
    fi
    mkdir './aggregation-practice' || exit 1
    cd './aggregation-practice' || exit 1

    cat > './sales.psv' <<'SALES'
region|product|quantity|unit_price
north|pen|4|12
south|book|2|30
north|book|3|30
south|pen|1|12
north|pen|2|12
SALES

    cat > './regions.psv' <<'REGIONS'
north|Northern area
south|Southern area
REGIONS

    if ! LC_ALL=C awk -F '|' '
        NR == 1 { next }
        {
            region = $1
            rows[region]++
            quantity[region] += $3
            amount[region] += $3 * $4
        }
        END {
            for (region in rows)
                printf "%s|%d|%.0f|%.0f\n",
                    region, rows[region], quantity[region], amount[region]
        }
    ' './sales.psv' > './totals.unsorted.psv'; then
        printf '%s\n' 'ERROR: aggregation failed' >&2
        exit 1
    fi

    if ! LC_ALL=C sort -t '|' -k 1,1 './totals.unsorted.psv' \
        > './totals.sorted.psv'; then
        printf '%s\n' 'ERROR: sort failed' >&2
        exit 1
    fi

    if ! LC_ALL=C sort -t '|' -k 1,1 './regions.psv' \
        > './regions.sorted.psv'; then
        printf '%s\n' 'ERROR: region sort failed' >&2
        exit 1
    fi

    printf '%s\n' '--- grouped ---'
    cat './totals.sorted.psv'

    printf '%s\n' '--- joined with region names ---'
    LC_ALL=C join -t '|' -1 1 -2 1 \
        './regions.sorted.psv' './totals.sorted.psv'

    printf '%s\n' '--- counts by region ---'
    awk -F '|' 'NR > 1 { print $1 }' './sales.psv' |
        LC_ALL=C sort |
        uniq -c
)
~~~

### 17.2. Expected Output

~~~text
--- grouped ---
north|3|9|162
south|2|3|72
--- joined with region names ---
north|Northern area|3|9|162
south|Southern area|2|3|72
--- counts by region ---
      3 north
      2 south
~~~

The spaces before the count from `uniq -c` are presentation formatting; the exact number of spaces need not match. If numbers differ, inspect each file, schema, sort order, calculation, and whether you ran inside the right fresh workspace.

### 17.3. Walk Through the Flow Yourself

1. `awk` computes `rows`, `quantity`, and `amount` per region.
2. `awk`'s output is written to an intermediate file inside the lab directory, allowing status verification before the next step.
3. `sort -t '|' -k 1,1` produces two files **sorted on the exact join key**.
4. `join` combines region with display name and metrics; row counts do not multiply because each region has one row in each table.
5. `uniq -c` at the end counts transaction rows, not total quantity.

### 17.4. Extension Practice

Try one by one on **copies inside the lab**, without touching real data:

1. Add a transaction `south|pen|3|12` to `sales.psv`. Predict the new south row: **3 transactions**, **6 items**, **108 total amount**.
2. Add an `east` region only to `regions.psv`. With the default join, does `east` appear? **No**, because there is no matching key in totals.
3. Remove the sort step from the totals file and place regions in an incompatible order. Why is the `join` output no longer trustworthy?
4. Replace `awk` summing quantity with `sort | uniq -c`. Which result is lost? **Total quantity**; only transaction count per region remains.
5. Try `sort -u` on duplicate transactions. When can deleting an identical row cause business metrics to become **wrong**?

**Practical note:** Subsequent steps can continue reading files created in the lab, but never use sample output directly to overwrite production systems. When a real report is exported, schema validation and duplicate/error handling policies are required before consuming the data.

## 18. PowerShell Lab: From CSV Objects to Summary Table

**Goal:** Import the same five transactions from a `|`-delimited file, sort by property, group by region, and calculate totals without manually slicing strings by column number.

**Setup:** Run from a writable directory; ensure `aggregation-pwsh-lab` does not exist. All examples use synthetic data and do not change execution policy.

### 18.1. Run the Script Block

~~~powershell
& {
    $lab = Join-Path -Path (Get-Location).Path -ChildPath 'aggregation-pwsh-lab'
    if (Test-Path -LiteralPath $lab) {
        throw 'Lab directory already exists; choose another workspace'
    }

    New-Item -ItemType Directory -Path $lab -ErrorAction Stop | Out-Null
    $dataFile = Join-Path -Path $lab -ChildPath 'sales.psv'

    Set-Content -LiteralPath $dataFile -ErrorAction Stop -Value @(
        'region|product|quantity|unit_price',
        'north|pen|4|12',
        'south|book|2|30',
        'north|book|3|30',
        'south|pen|1|12',
        'north|pen|2|12'
    )

    $rows = @(Import-Csv -LiteralPath $dataFile -Delimiter '|')
    if ($rows.Count -ne 5) {
        throw 'Unexpected number of records in training data'
    }

    Write-Output '--- grouped ---'

    $summary = foreach ($group in ($rows | Group-Object -Property region)) {
        $quantity = 0
        $amount = 0

        foreach ($item in $group.Group) {
            $q = [int]$item.quantity
            $price = [int]$item.unit_price
            $quantity += $q
            $amount += $q * $price
        }

        [pscustomobject]@{
            Region = $group.Name
            Transactions = $group.Count
            Quantity = $quantity
            Amount = $amount
        }
    }

    $summary | Sort-Object Region | ForEach-Object {
        Write-Output ('{0}|{1}|{2}|{3}' -f
            $_.Region, $_.Transactions, $_.Quantity, $_.Amount)
    }

    Write-Output '--- numeric measure ---'
    $stats = $rows |
        ForEach-Object { [int]$_.quantity } |
        Measure-Object -Sum -Average -Minimum -Maximum

    Write-Output "count=$($stats.Count)"
    Write-Output "sum=$($stats.Sum)"
    Write-Output "min=$($stats.Minimum)"
    Write-Output "max=$($stats.Maximum)"
}
~~~

### 18.2. Expected Output

~~~text
--- grouped ---
north|3|9|162
south|2|3|72
--- numeric measure ---
count=5
sum=12
min=1
max=4
~~~

**Analysis:** `Import-Csv` uses `-Delimiter '|'` to create objects. `Group-Object` groups by the region property, the loop sums numeric values, and `Sort-Object` puts the output in expected order. `Measure-Object` receives **type-converted numbers**, not display text from `Format-Table`.

The lab file remains for inspection; do not delete unverified files blindly. If sharing files between PowerShell 5.1 and 7+, pay attention to default encoding of `Set-Content`; ASCII characters in the sample data avoid font/diacritic encoding dependencies.

### 18.3. Self-Modification Exercises

1. Sort `$rows` by `quantity` as a string, then by `[int]$_.quantity`. Add a record with quantity 10 to see the difference.
2. Replace `$group.Count` with total `quantity`. Under what condition are the two values equal?
3. Add a region missing from an illustrative metadata table. When joining via hashtable, should you **error, skip, or leave blank**? State the rule before coding.
4. If a row has `quantity=unknown`, what happens to `[int]` conversion? Test on synthetic data and add validation before aggregation.
5. If exporting CSV, why should you pass `$summary` directly to `Export-Csv` instead of passing output from `Format-Table`?

## 19. Self-Check Questions

1. How does `sort` differ from `uniq` in primary function?
2. Why might `uniq` fail to remove two `apple` lines separated by a `pear` line?
3. To count the frequency of each line across the whole dataset, which pipeline is typically used?
4. Is `LC_ALL=C sort` output necessarily natural Vietnamese alphabetical order?
5. Why does `sort` by default place `10` before `2`?
6. What does `-t '|' -k 3,3n` mean?
7. Why is `-k 3` not equivalent to `-k 3,3`?
8. If a file has a header, what happens when sorting the entire file without separating the header?
9. In the sample file, how many transactions, total quantity, and total amount are there?
10. How many transactions and how many items does the `north` region have?
11. What do `NR`, `NF`, and `$3` represent in `awk`?
12. Why should the result of iterating over an `awk` associative array be sorted if stable output is required?
13. How do `cat`, `paste`, and `join` differ?
14. Why should you not use `paste` to merge tables by region when two files have different line orders?
15. What are two important preconditions before using `join` by key?
16. How can joining on repeated duplicate keys create extra rows?
17. Does `sort -m` automatically group-by and sum quantities?
18. What is `comm -12` commonly used for with two sorted files?
19. Why is `awk -F ','` not a general-purpose CSV parser?
20. How do `Group-Object` and `Measure-Object -Sum` differ?
21. Why should quantity be converted to a numeric type when sorting/computing from `Import-Csv` results?
22. Why should `Format-Table` not be placed mid-pipeline before `Export-Csv`?
23. Why can `sort input > input` cause data loss?
24. In POSIX sh, which command's exit status does a pipeline normally reflect?
25. When data is very large or exact monetary calculations are needed, what additional factors must be considered?

### 19.1. Suggested Answers

1. `sort` orders records; `uniq` detects/removes **adjacent** identical records and can count them.
2. Because `uniq` does not sort; it only compares adjacent lines.
3. `LC_ALL=C sort | uniq -c`, when that comparison style is appropriate.
4. No; the C locale aims for deterministic C-style order, not Vietnamese collation.
5. Because it compares as strings; numeric comparison requires `-n` or an appropriate numeric key.
6. `|` separates columns, only field 3 is used as the key, and that field is compared numerically.
7. `-k 3` can span the key from field 3 to the end of the line, whereas `-k 3,3` takes only field 3.
8. The header can be sorted into the middle of the data, leaving the output without its header on the first line.
9. **5 transactions**, **12 items**, **234 total amount**.
10. **3 transactions**, **9 items**.
11. `NR`: number of records read so far; `NF`: number of fields in the current record; `$3`: value of the third field.
12. Iteration order of `for (key in array)` is not guaranteed; sorting makes output consistent.
13. `cat` concatenates text vertically; `paste` pairs by line number; `join` matches by key value.
14. Lines at the same position may belong to different regions and produce mismatched assignments.
15. Correct key field, and both inputs already sorted on that key under compatible comparison rules; also check business rules for duplicate/missing keys.
16. A key appearing multiple times in both sources can generate many combined pairs, e.g., 2 × 3 = 6.
17. No. It only merges already-sorted inputs and does not generate totals.
18. To extract lines appearing **in both** sorted lists.
19. CSV can contain commas and newlines inside quoted fields; naive splitting on commas fails.
20. `Group-Object` groups objects and gives element counts per group; `Measure-Object -Sum` sums selected numeric values.
21. `Import-Csv` usually produces string properties; string comparison and numeric comparison differ.
22. `Format-Table` converts data into display formatting objects, losing the business data structure needed for export.
23. The shell can open/truncate the destination file before `sort` begins reading that very file.
24. Usually the last command; errors in earlier stages can be masked.
25. Memory/temp disk, speed, schema, decimal precision, rounding, data permissions, encoding, locale, and error reporting.

## 20. Checklist Before Operating a Data Pipeline

| Question | Action to take |
|---|---|
| **What is each line?** | Identify records, headers, comments, blank lines, and field count. |
| **Is the format truly simple?** | Complex CSV uses a CSV parser; JSON/YAML uses corresponding parsers. |
| **Are keys and data types clear?** | Define key fields, numeric types, delimiters, and nullable fields. |
| **Should order be text or numeric?** | Choose `sort -n` / `-k` or PowerShell type casting. |
| **Does locale have an effect?** | Document collation and numeric rules; use `LC_ALL=C` when suitable for machine data. |
| **Are duplicates identical rows or identical keys?** | Do not delete valid transactions with `sort -u` by guesswork. |
| **Are you counting lines or summing fields?** | `uniq -c` / `Group-Object.Count` is frequency; `awk` / `Measure-Object` computes values. |
| **Are you merging by position or by key?** | Use `paste` for aligned lines, `join` / lookup for keys. |
| **Are join keys unique?** | Check missing/duplicate cases to avoid row multiplication or dropped records. |
| **Are join inputs sorted?** | Sort on the exact key under a compatible locale. |
| **Is pipeline exit code reliable?** | Check each critical step; note POSIX pipelines report the last command's status by default. |
| **Have size/resources been checked?** | Account for memory, temp files, disk space, and runtime on large data. |
| **Is there sensitive or personal data?** | Do not dump full logs; use synthetic data and restrict permissions/retention. |
| **Will any file be overwritten?** | Never use the same path for input and `>`; check destination and use safe replacement steps. |
| **Have results been reconciled?** | Cross-check total transactions, total quantity, total amount, and sample groups against independent calculation. |

## 21. Summary

**Sorting** arranges records by a comparison rule, **merging** can concatenate lines, pair columns by position, or join tables by key, and **aggregating** produces sums, averages, min/max, or frequencies. In POSIX sh/Bash, the toolkit of `sort`, `uniq`, `cat`, `paste`, `join`, and `awk` solves these tasks using **text streams**; in PowerShell, `Import-Csv` and the `*-Object` cmdlets preserve **structured properties** across the pipeline.

For trustworthy results, do not just look at output that “seems right”: verify **schema → data types → keys → locale → duplicate rules → exit codes → reconciled totals**. This is the foundation for writing Bash/PowerShell data-processing scripts that are testable, repeatable, and safe to operate.
