# Processing JSON and Structured Data with Appropriate Tools

When working in the shell, you may encounter an API returning JSON, a CLI printing resource lists, a config file with nested objects, or an event stream in JSON Lines format. An error-prone approach is using `grep`, `cut`, or `sed` to search for words like `"name"` in the data:

~~~bash
# Do not treat this as a reliable JSON parser:
grep '"name"' response.json | cut -d '"' -f 4
~~~

This command may work on a trivial example, yet fails immediately when JSON reorders keys, has nested objects, contains escaped quotes in strings, sits on a single line, or includes Unicode escapes. **JSON has structure and data types; it is not a fixed-column text table.**

On Bash/Unix-like systems, **`jq`** is a popular command-line tool for reading, filtering, transforming, and generating JSON. In **PowerShell**, you have `ConvertFrom-Json`, `ConvertTo-Json`, and object pipelines. In **Python**, the standard-library `json` module suits scripts requiring validation, complex logic, and error handling. Picking the right tool preserves data intact, prevents quoting bugs, handles exit codes cleanly, and builds easily testable automation pipelines.

This lesson belongs to the **Data Processing** chapter of the `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module. It connects shells, paths, quoting, environment variables, stdin/stdout/stderr streams, pipelines, and exit statuses to process JSON safely across platforms.

> **Scope:** `jq` examples target common versions 1.6+ and are mostly compatible with jq 1.7+. PowerShell has differences between Windows PowerShell 5.1 and PowerShell 7+ in certain parameters and encodings. Commands operate only on test data; they do not make network requests, install software, or modify system configuration.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish **plain text**, **JSON**, **JSON Lines/NDJSON**, **CSV**, **XML**, and **YAML** to choose the right parser.
- Understand JSON types: object, array, string, number, Boolean, and `null`; distinguish a **missing key** from a **key with value `null`**.
- Validate JSON syntax, extract values, filter arrays, and build new objects using `jq`.
- Properly use `jq -r`, `-c`, `-e`, `-s`, `-n`, `--arg`, and `--argjson`.
- Preserve data types and argument boundaries when passing Bash variable values into jq expressions.
- Process JSON in PowerShell using .NET/PowerShell objects instead of splitting strings in the terminal.
- Use Python `json` to validate, handle errors, and work with files and JSON Lines.
- Control stdin/stdout/stderr, UTF-8 encoding, exit statuses, large datasets, and format-conversion risks.
- Write testable config/API processing pipelines that do not mask errors or execute data content as shell code.

## 2. First, Identify the Data Format

| Format | Typical example | Suitable tools |
| --- | --- | --- |
| Simple line-oriented text | One resource name per line | `grep`, `sort`, `awk`, `wc` if data contract is clear |
| **JSON** | `{"name":"api","enabled":true}` | `jq`, PowerShell `ConvertFrom-Json`, Python `json` |
| **JSON Lines / NDJSON** | Each line is **one independent JSON value** | `jq -c`, line-by-line JSON parser |
| **CSV** | Header and rows with quoted fields | PowerShell `Import-Csv`, Python `csv`, CSV tools |
| **XML** | Tags, attributes, namespaces | XML parser, XPath, `xmlstarlet` if available |
| **YAML** | Indented configuration, lists, mappings | YAML parser or `yq` with verified implementation/version |
| Free-form log text | Message lines with app-specific formatting | Regex/log parsers matching the contract |

**Do not use a parser for another format merely because the text looks similar.** CSV can have commas and newlines inside quoted fields; JSON can have deeply nested objects and escaped strings; XML has namespaces and entities; YAML has its own typing rules.

### Questions to Answer Before Writing Commands

1. Is the input **one JSON document**, multiple concatenated JSON values, or one JSON value per line?
2. Does the data follow an agreed **schema**?
3. Do you need to output **valid JSON** for a machine, or a plain string for a human?
4. Are any fields **secrets**, or can values contain newlines/tabs/special characters?
5. Does the dataset fit in memory?
6. Does data arrive from a file, stdin, HTTP, or CLI output?
7. What defines success: valid JSON, non-empty matches, or a Boolean condition being true?

These questions determine tool choice, quoting, and exit-status handling.

## 3. JSON Is Structured and Typed Data

Standard JSON has these data types:

| Type | Example | Meaning |
| --- | --- | --- |
| Object | `{"service":"api"}` | Collection of key–value pairs; keys are strings |
| Array | `["viewer","operator"]` | Ordered list |
| String | `"Lan Nguyen"` | Unicode string with JSON escaping |
| Number | `3`, `-2.5` | Numeric value; JSON spec has no separate integer/float types |
| Boolean | `true`, `false` | Logical value, not a string |
| Null | `null` | Explicit null value |

Do not confuse:

~~~json
{
  "retries": 3,
  "retriesText": "3",
  "enabled": false,
  "enabledText": "false",
  "owner": null,
  "ownerText": "null",
  "empty": "",
  "zero": 0
}
~~~

`3` differs from `"3"`; `false` differs from `"false"`; `null` differs from `"null"`. If a script extracts values with `grep` and outputs plain text, type information can be silently lost.

### Valid JSON Differs from JavaScript Object Literals

Standard JSON forbids comments, trailing commas in arrays/objects, unquoted keys, or special values like `NaN` and `Infinity`. Invalid examples:

~~~javascript
{
  service: 'api',
  retries: 3, // comment
}
~~~

Some libraries accept non-standard extensions when reading/writing; for cross-system interchange, emit **standard JSON** and validate inputs with a parser whose behavior is verified.

## 4. Sample Dataset Used Throughout This Lesson

Create a `service.json` file in a test directory you control:

~~~bash
cat > service.json <<'JSON'
{
  "service": "billing-api",
  "enabled": true,
  "maxRetries": 3,
  "owner": null,
  "tags": {
    "region": "ap-southeast-1",
    "tier": "staging"
  },
  "users": [
    {
      "id": 101,
      "name": "Lan Nguyen",
      "active": true,
      "roles": ["viewer", "operator"]
    },
    {
      "id": 102,
      "name": "Minh",
      "active": false,
      "roles": []
    },
    {
      "id": 103,
      "name": "Mai",
      "active": true,
      "roles": ["viewer"]
    }
  ]
}
JSON
~~~

`<<'JSON'` is a **here-document with a quoted delimiter**: Bash writes literal data into the file without expanding `$HOME` or `$(...)` inside the body.

**Safety note:** `> service.json` overwrites an existing file of the same name. Work in an isolated practice directory, use non-sensitive data, and choose filenames that do not collide with files you need to keep. Subsequent examples assume `service.json` exists with the contents above.

Data structure diagram:

~~~mermaid
flowchart TD
    A["service.json: object"] --> B["service: string"]
    A --> C["enabled: boolean"]
    A --> D["maxRetries: number"]
    A --> E["owner: null"]
    A --> F["tags: object"]
    A --> G["users: array"]
    F --> H["region, tier: string"]
    G --> I["user: object"]
    I --> J["id, name, active, roles"]
~~~

## 5. Choosing `jq` on Bash/Unix-like Systems

`jq` is a dedicated command-line JSON processor. In a pipeline, it can read JSON from stdin or a file, execute a **filter**, and write results to stdout.

Check whether the tool is installed:

~~~bash
command -v jq
jq --version
~~~

If `command -v jq` finds nothing, install it via approved procedures for your environment; do not assume `jq` is a Bash builtin. Python provides the `json` module in its standard library if Python is installed.

### `jq .`: Validating and Pretty-Printing JSON

~~~bash
jq '.' service.json
~~~

`.` is the **identity filter**: it returns the input JSON value. In default mode, jq pretty-prints output and normalizes whitespace.

Reading from a pipeline:

~~~bash
cat service.json | jq '.'
~~~

This works, yet can be simplified to:

~~~bash
jq '.' service.json
~~~

because jq opens the file itself. Pipelines become worthwhile when an upstream producer emits data to stdout:

~~~bash
printf '%s\n' '{"ok":true,"count":2}' | jq '.'
~~~

If input is not valid JSON, jq reports a parse error to stderr and typically returns a non-zero exit code. **Exit codes must be checked**, especially when jq is one stage of a pipeline.

## 6. Accessing Properties and Array Elements

Common filters:

~~~bash
jq '.service' service.json
jq '.enabled' service.json
jq '.maxRetries' service.json
jq '.tags.region' service.json
jq '.users[0]' service.json
jq '.users[0].name' service.json
~~~

Examples:

| Filter | JSON output form |
| --- | --- |
| `.service` | `"billing-api"` |
| `.enabled` | `true` |
| `.maxRetries` | `3` |
| `.tags.region` | `"ap-southeast-1"` |
| `.users[0].name` | `"Lan Nguyen"` |
| `.users[1].roles` | `[]` |

### Properties with Spaces or Hyphens

Not every JSON key is a simple identifier. Use string-key indexing:

~~~bash
printf '%s\n' '{"trace-id":"abc-123","display name":"Billing"}' |
  jq '.["trace-id"], .["display name"]'
~~~

`.["trace-id"]` and `.["display name"]` are syntactically safe ways to access key names. Do not force every JSON key into `.key` syntax when keys contain hyphens, spaces, or special characters.

### Arrays Use 0-Based Indexing

~~~bash
jq '.users[0].id' service.json
jq '.users[2].name' service.json
~~~

With the sample data, these return `101` and `"Mai"`. Still, **never assume an array always has elements**; out-of-bounds indexing can yield `null`, and certain operations on the wrong type can error out.

## 7. Extracting Strings for Bash: `jq -r`

By default, jq prints output as **JSON**. A string appears wrapped in double quotes:

~~~bash
jq '.service' service.json
# "billing-api"
~~~

To emit string content **without JSON quotes**, use `--raw-output` or `-r`:

~~~bash
jq -r '.service' service.json
# billing-api
~~~

When assigning to a Bash variable:

~~~bash
service=$(jq -r '.service' service.json) || exit 1
printf 'Service: <%s>\n' "$service"
~~~

`"$service"` keeps the full value as **a single argument** when printed or passed to other commands.

### `-r` Does Not Guarantee Output Is a Single String

If a filter returns an array, number, Boolean, or null, `-r` prints its corresponding text form. For example:

~~~bash
jq -r '.owner' service.json
# null
~~~

The displayed text is the word `null` even though the underlying data held JSON `null`. Therefore, never use `jq -r` and **guess the type from printed text**.

If a field **must be a string**, validate its type in jq first:

~~~bash
if service=$(
  jq -er '.service | select(type == "string" and length > 0)' service.json
); then
  printf 'Service hợp lệ: %s\n' "$service"
else
  printf 'Thiếu service hoặc service không hợp lệ\n' >&2
  exit 2
fi
~~~

`-e` maps filter output to exit status. Here, the filter emits a value only when it is a **non-empty** string. If no matching value exists, `jq -e` exits with a failure status per jq rules.

**Limitation:** JSON strings can contain newline characters; emitting via `-r` and treating each line as a record can lose boundaries. When passing structured data onward, prefer keeping **JSON/JSONL format** over undelimited raw strings.

## 8. Iterating Arrays and Filtering Objects with `.[]` and `select`

To get each user:

~~~bash
jq '.users[]' service.json
~~~

`.users[]` streams each element of the `users` array as **separate JSON values**. This is idiomatic jq: a filter can produce **0, 1, or many outputs**.

Extracting names:

~~~bash
jq -r '.users[] | .name' service.json
~~~

Output:

~~~text
Lan Nguyen
Minh
Mai
~~~

Filtering active users:

~~~bash
jq -r '.users[] | select(.active == true) | .name' service.json
~~~

Output:

~~~text
Lan Nguyen
Mai
~~~

Explanation:

1. `.users[]` feeds each user object into the filter stream.
2. `select(.active == true)` keeps only objects whose `active` property is Boolean `true`.
3. `.name` extracts the name from each filtered object.
4. `-r` prints string contents for human readability.

### Mind Exact Typing of `true`

This is a Boolean:

~~~json
{"active": true}
~~~

Unlike this string:

~~~json
{"active": "true"}
~~~

`.active == true` matches only Boolean `true`, never treating arbitrary non-empty strings as true. This is beneficial when APIs enforce clear schemas.

## 9. Building New JSON with `map`, Object Construction, and `length`

To obtain a **JSON array** containing active users rather than separate objects:

~~~bash
jq '.users | map(select(.active == true))' service.json
~~~

If only `id` and `name` are needed:

~~~bash
jq '.users | map(select(.active == true) | {id, name})' service.json
~~~

Output:

~~~json
[
  {
    "id": 101,
    "name": "Lan Nguyen"
  },
  {
    "id": 103,
    "name": "Mai"
  }
]
~~~

`map(filter)` runs `filter` on each element and collects results into an array. `{id, name}` constructs a new object using the same-named fields from the input object.

### Counting Elements

~~~bash
jq '.users | length' service.json
# 3

jq '[.users[] | select(.active == true)] | length' service.json
# 2
~~~

The second expression gathers active users into an array and counts them. For large documents, direct filtering permits more memory-friendly patterns, though you should first prioritize expressions that are **schema-accurate and clear**.

### Building a Summary Report Object

~~~bash
jq '{
  service: .service,
  region: .tags.region,
  activeUsers: [.users[] | select(.active == true) | {id, name}]
}' service.json
~~~

The output is a valid new JSON object, not text pasted together with `echo`. Using a parser/generator preserves proper escaping for quotes, Unicode, and special characters.

## 10. Distinguishing Missing Keys, `null`, `false`, and Empty Strings

Configuration states can carry distinct meanings:

~~~json
{
  "owner": null,
  "enabled": false,
  "label": ""
}
~~~

The `owner` key **exists** with value `null`. `enabled` holds Boolean `false`. `label` holds an empty string. Meanwhile, `description` **does not exist** in the object.

In jq:

~~~bash
jq 'has("owner")' service.json
# true

jq 'has("description")' service.json
# false

jq '.owner' service.json
# null

jq '.description' service.json
# null
~~~

Because accessing both a missing key and a `null`-valued key returns `null`, **looking at `.field` output alone cannot distinguish them**. Use `has("field")` when the contract requires checking key presence.

### The `//` Operator: Defaulting When `null` or `false`

~~~bash
jq '.owner // "unassigned"' service.json
# "unassigned"

jq '.enabled // true' service.json
# true
~~~

In the second line, `.enabled` is Boolean **`false`**, yet `// true` still returns `true`. That can be a **serious business bug** if `false` means “feature disabled”.

To **fall back only if the key is absent**, test presence explicitly:

~~~bash
jq 'if has("enabled") then .enabled else true end' service.json
# true (because enabled is currently true)
~~~

If input is `{"enabled":false}`, this expression preserves `false`. To fall back on `null` while **preserving `false`**, write an explicit null check instead of mechanically using `//`.

### Behavior Table

| State of field `x` | `.x` | `has("x")` | `.x // "default"` |
| --- | --- | --- | --- |
| Key missing | `null` | `false` | `"default"` |
| Key has `null` | `null` | `true` | `"default"` |
| Key has `false` | `false` | `true` | `"default"` |
| Key has `""` | `""` | `true` | `""` |
| Key has `0` | `0` | `true` | `0` |

**Principle:** Default values must honor the **data contract**, not merely satisfy “having something to print”.

## 11. Passing Bash Variables into jq Filters: `--arg`

Suppose you want to find a user by a user-supplied name, such as `Lan Nguyen`.

**Never interpolate strings directly into filter code**:

~~~bash
target='Lan Nguyen'

# Avoid using dynamic data to build jq code:
# jq ".users[] | select(.name == \"$target\")" service.json
~~~

If `target` contains quotes, backslashes, newlines, or jq-like syntax, the filter can break or change meaning.

Use `--arg`:

~~~bash
target='Lan Nguyen'

jq -r --arg target "$target" '
  .users[]
  | select(.name == $target)
  | .id
' service.json
~~~

Output:

~~~text
101
~~~

`--arg target "$target"` binds a **jq variable** named `$target` of type **string**. The value passes as data; jq does not parse that string content as filter code.

### Why Do Quotes Matter?

In Bash:

- `"$target"` preserves the entire name as **one argument**.
- The jq filter should be in **Bash single quotes** when no shell expansion is desired inside it.
- `$target` **inside the single-quoted filter** is a **jq variable**, not a Bash variable expanded before calling jq.

Both languages use `$`, yet have **different scopes and parsing rules**.

### Do Not Use `eval` to Pass JSON

~~~bash
# Never need eval to turn JSON text into shell code:
# eval "$untrusted_json"
~~~

JSON is **data**, not a Bash script. To pass a JSON value as a CLI argument, extract it with a parser, check its type, and pass it with proper quoting.

## 12. `--argjson`: Preserving Numbers, Booleans, Arrays, and Objects

`--arg` always supplies a jq string. For an **already valid JSON value**, use `--argjson`:

~~~bash
jq -n \
  --arg service 'billing-api' \
  --argjson retries 3 \
  --argjson enabled false \
  '{
    service: $service,
    maxRetries: $retries,
    enabled: $enabled
  }'
~~~

Output:

~~~json
{
  "service": "billing-api",
  "maxRetries": 3,
  "enabled": false
}
~~~

Here:

- `$service` is a string because it came from `--arg`.
- `$retries` is a number because of `--argjson retries 3`.
- `$enabled` is Boolean false because of `--argjson enabled false`.
- `-n` tells jq to generate output **without reading input JSON**.

You can use `--argjson` for arrays/objects:

~~~bash
jq -n --argjson roles '["viewer","operator"]' '{roles: $roles}'
~~~

**Warning:** The argument to `--argjson` must be valid JSON. Do not turn an unchecked numeric string like `08` into a JSON number; standard JSON forbids leading zeros on integers like that. When taking input from the environment or CLI, validate format and range explicitly before passing as numeric types.

### How to Construct JSON Safely

Wrong way:

~~~bash
name='Lan "Ops"'

# Prone to invalid JSON due to quotes/escaping:
# echo "{\"name\":\"$name\"}"
~~~

Right way:

~~~bash
name='Lan "Ops"'

jq -n --arg name "$name" '{name: $name}'
~~~

The output is valid JSON with quotes inside the name properly escaped. This is a major advantage of a **JSON generator** over manual text concatenation.

## 13. Three jq Output Modes: Pretty, Raw, Compact

| Option | Primary effect | When to use |
| --- | --- | --- |
| No format flag | Pretty-printed JSON | Inspecting/debugging files |
| `-r` / `--raw-output` | Print string content without JSON quotes | Using type-validated strings in terminal or scripts |
| `-c` / `--compact-output` | Print each JSON value compactly | JSON Lines, streaming through pipelines, structured logging |
| `-j` / `--join-output` | Output without adding trailing newlines as raw/compact do | Only when delimiter contract is strictly controlled |

Examples:

~~~bash
jq -r '.service' service.json
jq -c '.users[]' service.json
~~~

The first command outputs a readable string:

~~~text
billing-api
~~~

The second command outputs **each user as one JSON object per line**:

~~~text
{"id":101,"name":"Lan Nguyen","active":true,"roles":["viewer","operator"]}
{"id":102,"name":"Minh","active":false,"roles":[]}
{"id":103,"name":"Mai","active":true,"roles":["viewer"]}
~~~

The second form is great for pipelines processing individual records while preserving schemas.

### Do Not Confuse Compact JSON with “Unquoted Text”

`-c` still outputs **valid JSON**. It is not the same as `-r`:

~~~bash
printf '%s\n' '"hello world"' | jq -c '.'
# "hello world"

printf '%s\n' '"hello world"' | jq -r '.'
# hello world
~~~

If a string value contains an embedded newline, compact JSON **escapes the newline** in JSON output, whereas raw output prints an actual newline to stdout. That affects downstream line-by-line readers.

## 14. JSON Lines / NDJSON: One Record per Line

JSON Lines (often called NDJSON) is a common exchange format: **each line contains one independent JSON value**. It works well for logs, event streams, or data too large to wrap into one giant array.

Generate a test file from `service.json`:

~~~bash
jq -c '.users[]' service.json > users.jsonl
~~~

`users.jsonl` has three lines of JSON objects. Each line can be parsed independently.

Reading records:

~~~bash
jq -r '.name' users.jsonl
~~~

`jq` can read **multiple consecutive JSON values** from input, so it runs the filter on each object in that JSONL file.

### Merging Multiple Records into One Array

`--slurp` or `-s` reads **all input JSON values** and wraps them into a single array:

~~~bash
jq -s '.' users.jsonl
~~~

Output is one JSON array containing all three users. This fits small datasets when you need to operate across the entire collection.

**Memory limit:** `jq -s` buffers the entire input, making it unsuitable for massive JSONL files. For large streams, process object-by-object and emit `-c` to save memory.

### Do Not Confuse JSON Lines with a JSON Array

These two shapes differ:

~~~json
[
  {"id": 1},
  {"id": 2}
]
~~~

and:

~~~text
{"id":1}
{"id":2}
~~~

The first is **one JSON document containing an array**. The second is **two JSON values**, one per line. You cannot simply insert commas between JSONL lines or treat each JSONL line as part of an array without building valid array syntax.

## 15. `jq -e` and Exit Status: “Parseable” Is Not Enough

In Bash scripts, distinguish three questions:

1. **Is the JSON syntactically valid?**
2. **Can the filter run against the actual data types?**
3. **Does the business condition hold?**

### Checking Syntax and Input Type

~~~bash
if jq -e 'type == "object"' service.json > /dev/null; then
  printf 'Đầu vào là JSON object\n'
else
  printf 'Không phải JSON object hợp lệ\n' >&2
  exit 2
fi
~~~

`-e` sets the exit status based on the **last output value**: jq normally returns `0` when the last value is neither `false` nor `null`; returns `1` when the last value is `false` or `null`; and returns another status when no output was produced or an error occurred, per jq version rules.

In this example, the filter returns Boolean `true` only when the input JSON is an object. Output goes to `/dev/null` because the script needs only the **status**.

### Checking a Business Condition

~~~bash
if jq -e '.enabled == true' service.json > /dev/null; then
  printf 'Service được bật\n'
else
  printf 'Service không bật hoặc kiểm tra thất bại\n' >&2
fi
~~~

However, **do not lump “valid `false`” and “parse error” into the same conclusion** if the workflow must tell them apart. For strict workflows, separate JSON/schema validation from Boolean evaluation and handle error codes distinctly.

### Trap: No Output Is Not the Same as `null` Output

~~~bash
jq '.users[] | select(.id == 999)' service.json
~~~

This filter **produces zero values** because no user has `id=999`. That differs from a filter outputting JSON `null`. `jq -e` has specific status behavior when nothing is emitted; applications must define whether “not found” is normal or an error.

### With Pipelines, Enable `pipefail` When Needed

~~~bash
set -o pipefail

cat service.json | jq -c '.users[]' | wc -l
status=$?
~~~

Without `pipefail`, a producer before jq can fail while the final command returns 0. `pipefail` surfaces stage failures per Bash rules, though it does not replace schema or business-result validation.

## 16. Schema Validation: Checking Structure Before Use

**Valid JSON syntax does not mean the data matches your contract.** A JSON object might omit `users` or set `users` to a string instead of an array.

If your application requires:

- Root is an object.
- `service` is a non-empty string.
- `users` is an array.
- Every user is an object with number `id`, string `name`, and Boolean `active`.

You can write a basic jq check:

~~~bash
jq -e '
  if type != "object" then
    false
  elif (.service | type) != "string" then
    false
  elif (.service | length) == 0 then
    false
  elif (.users | type) != "array" then
    false
  else
    all(.users[];
      if type != "object" then
        false
      else
        ((.id | type) == "number")
        and ((.name | type) == "string")
        and ((.active | type) == "boolean")
      end
    )
  end
' service.json > /dev/null
~~~

When the final value is `true`, `jq -e` usually returns 0; when `false` or on error, the script must handle the non-zero status.

**Validation scope:** This is only an **illustrative schema check**; it does not verify that `id` is a non-negative integer, within safe numeric bounds, `name` is non-empty, user count bounds, duplicate keys, or all business rules. For complex APIs or configs, consider a **JSON Schema validator** or dedicated validation code.

### When You Need to Distinguish Error Types

Separate parse/schema validation and data processing into clear stages, or use a Python script with specific exceptions/diagnostics. A single `jq ... | command` pipeline is rarely enough to convey rich business error categories.

## 17. Processing JSON with PowerShell

PowerShell provides cmdlets to convert JSON into **objects**, removing any need to slice terminal display strings.

Reading a JSON file into objects:

~~~powershell
$jsonText = Get-Content -LiteralPath './service.json' -Raw -Encoding UTF8
$data = $jsonText | ConvertFrom-Json

$data.service
$data.enabled
$data.tags.region
$data.users[0].name
~~~

Here:

- `Get-Content -Raw` reads the entire file as **one string** instead of streaming line-by-line objects.
- `-LiteralPath` keeps the path literal, preventing provider wildcard expansion.
- `ConvertFrom-Json` parses the JSON string into PowerShell objects.
- Properties are accessed via `$data.service` or `$data.tags.region`.

### Filtering Arrays by Property

~~~powershell
$data.users |
    Where-Object { $_.active -eq $true } |
    Select-Object id, name
~~~

`Where-Object` receives **user objects** and checks the Boolean `active` property. This differs from grepping `"true"` on displayed text.

Counting matches:

~~~powershell
$activeUsers = @(
    $data.users | Where-Object { $_.active -eq $true }
)
$activeUsers.Count
~~~

Expected result is `2`.

### Constructing New JSON with `ConvertTo-Json`

~~~powershell
$report = [pscustomobject]@{
    service = $data.service
    region = $data.tags.region
    activeUsers = @(
        $data.users |
            Where-Object { $_.active -eq $true } |
            Select-Object id, name
    )
}

$report | ConvertTo-Json -Depth 10
~~~

`ConvertTo-Json` handles string escaping and object structure. **Never build JSON by concatenating PowerShell strings containing untrusted values.**

## 18. PowerShell: Depth, Arrays, Keys, and Version Differences

### `ConvertTo-Json -Depth`

The default depth of `ConvertTo-Json` is **2** in common PowerShell versions. If an object has deeper nesting, nested data may not serialize as expected unless `-Depth` is raised.

~~~powershell
$report | ConvertTo-Json -Depth 10
~~~

Pick a controlled depth based on your actual schema; do not set it arbitrarily huge as a blanket habit.

### `-AsHashtable` and PowerShell Versions

PowerShell 6+ supports `ConvertFrom-Json -AsHashtable`; **Windows PowerShell 5.1 lacks this parameter**. When looking up specific keys or distinguishing keys differing only in case, verify your PowerShell version and resulting object behavior.

~~~powershell
$PSVersionTable.PSVersion

# PowerShell 6+:
$dataMap = Get-Content -LiteralPath './service.json' -Raw -Encoding UTF8 |
    ConvertFrom-Json -AsHashtable

$dataMap['service']
~~~

Since PowerShell 7.3, `-AsHashtable` uses an ordered hashtable suited for preserving key order in many scenarios. Still, **JSON objects carry no semantic guarantee of key ordering**; never write business logic depending on keys appearing in a fixed order.

### Arrays and Pipeline Enumeration

PowerShell can **enumerate** collections when passing them down a pipeline. To guarantee preserving an array even with only one element, wrap or create it explicitly as an array:

~~~powershell
$users = @($data.users)
$users.Count
~~~

When passing to a cmdlet, check whether its parameter expects **one array** or pipeline elements one-by-one. Do not infer structure from a single line of terminal display.

### Encoding When Writing Files

~~~powershell
$report |
    ConvertTo-Json -Depth 10 |
    Set-Content -LiteralPath './report.json' -Encoding utf8
~~~

Windows PowerShell 5.1 and PowerShell 7+ differ in **UTF-8 BOM** behavior when writing files with several cmdlets. If the file will be parsed by a strict tool, verify PowerShell version and actual bytes on disk. Never assume every version writes identical bytes merely because `-Encoding utf8` was specified.

## 19. Python: Parsing, Validating, and Writing JSON via Standard Library

Python includes the `json` module in its standard library, ideal when logic outgrows a short jq expression.

### Syntax Checking and Pretty-Printing

~~~bash
python3 -m json.tool service.json
~~~

When Python 3 is installed, this parses JSON and pretty-prints it; syntax errors exit non-zero and print diagnostics to stderr. It does not replace schema validation.

### Parsing from a File

~~~python
import json
from pathlib import Path

path = Path("service.json")

with path.open("r", encoding="utf-8") as stream:
    data = json.load(stream)

print(data["service"])
print(data["tags"]["region"])

active_names = [
    user["name"]
    for user in data["users"]
    if user["active"] is True
]

print(active_names)
~~~

In Python:

- JSON objects normally become `dict`.
- JSON arrays become `list`.
- JSON strings become `str`.
- JSON Booleans become `True`/`False`.
- JSON null becomes `None`.
- JSON numbers become `int` or `float` depending on representation and parser.

**Use `user["active"] is True` when data must be Boolean `true`**, avoiding treating other truthy values as equivalent.

### Error Handling

~~~python
import json
from pathlib import Path

path = Path("service.json")

try:
    with path.open("r", encoding="utf-8") as stream:
        data = json.load(stream)
except FileNotFoundError:
    raise SystemExit("Không tìm thấy service.json")
except UnicodeDecodeError as exc:
    raise SystemExit(f"Lỗi encoding: {exc}")
except json.JSONDecodeError as exc:
    raise SystemExit(
        f"JSON sai ở dòng {exc.lineno}, cột {exc.colno}: {exc.msg}"
    )

if not isinstance(data, dict):
    raise SystemExit("Root phải là JSON object")

if not isinstance(data.get("users"), list):
    raise SystemExit("users phải là array")

print("JSON và cấu trúc cơ bản hợp lệ")
~~~

This distinguishes missing files, encoding errors, syntax errors, and basic schema errors. Production programs may need more thorough checks.

### Writing JSON Safely

~~~python
import json

report = {
    "service": "billing-api",
    "enabled": True,
    "users": ["Lan Nguyen", "Mai"],
}

with open("report.json", "w", encoding="utf-8") as stream:
    json.dump(
        report,
        stream,
        ensure_ascii=False,
        indent=2,
        allow_nan=False,
    )
    stream.write("\n")
~~~

`ensure_ascii=False` keeps Unicode characters readable in UTF-8 files. `allow_nan=False` prevents serializing non-finite numbers (`NaN`, `Infinity`) that are invalid in standard JSON.

## 20. Python: Reading JSON Lines Without Loading the Whole File into Memory

JSON Lines works cleanly with a line-by-line reading loop:

~~~python
import json
from pathlib import Path

path = Path("users.jsonl")

with path.open("r", encoding="utf-8") as stream:
    for line_number, line in enumerate(stream, start=1):
        if not line.strip():
            continue

        try:
            user = json.loads(line)
        except json.JSONDecodeError as exc:
            raise SystemExit(
                f"JSONL lỗi tại dòng {line_number}: {exc.msg}"
            )

        if not isinstance(user, dict):
            raise SystemExit(
                f"Dòng {line_number} phải là một JSON object"
            )

        if user.get("active") is True:
            print(user.get("name", ""))
~~~

With the sample data, the program prints:

~~~text
Lan Nguyen
Mai
~~~

Benefit: no giant array of all records is built before processing. Still, each **JSON record on one line** is parsed into an in-memory structure; if a single line is massive, consider a streaming parser.

### Python's JSON Parser Also Has Its Own Policies

Python's `json` module by default accepts tokens like `NaN`/`Infinity` and resolves duplicate keys by keeping one value per parser rules, even if your strict JSON contract forbids them. When requiring strict inputs or defending against untrusted data, set policies for **non-finite numbers, duplicate keys, nesting depth, and data size**; do not assume “parsed without error” proves full schema compliance.

## 21. JSON, CSV, and Tabular Data: Do Not Confuse Delimiters

CSV can contain commas, quotes, and newlines **inside quoted fields**:

~~~csv
id,name,note
101,"Lan Nguyen","works in ops, daytime"
102,Minh,"line one
line two"
~~~

A command like `cut -d, -f2` is not a full CSV parser: commas in quoted fields and newlines inside fields break results.

In PowerShell:

~~~powershell
$rows = Import-Csv -LiteralPath './users.csv'
$rows | Where-Object { $_.id -eq '101' } | Select-Object name, note
~~~

In Python:

~~~python
import csv

with open("users.csv", "r", encoding="utf-8", newline="") as stream:
    for row in csv.DictReader(stream):
        print(row["id"], row["name"])
~~~

**Type distinction:** `Import-Csv` and `csv.DictReader` usually return CSV field values as **strings**; if numbers or Booleans are required, parse/validate per schema.

### When Should You Convert CSV to JSON?

Useful when:

- An API accepts only JSON objects/arrays.
- You need metadata, nested fields, or Boolean/number types.
- Downstream processing already uses JSON tooling.

However, converting does not automatically make CSV conform to your schema. For example, `"false"` must be explicitly parsed into Boolean `false` if required by the contract.

## 22. XML, YAML, and Other Structured Documents

Not all structured data needs conversion to JSON to be processed.

### XML

XML has **namespaces**, attributes, entities, and mixed content; use a proper XML parser or XPath. In PowerShell you can use:

~~~powershell
[xml]$document = Get-Content -LiteralPath './config.xml' -Raw
$document.DocumentElement.Name
~~~

In Python, `xml.etree.ElementTree` covers many routine XML tasks. For **untrusted** XML input, follow security guidance on entity expansion, resource exhaustion, and hardened parsers for your environment.

### YAML

YAML supports syntax and data types distinct from JSON. Tools named `yq` have **multiple incompatible implementations**, and command syntax can differ. Before scripting:

~~~bash
command -v yq
yq --version
~~~

If using Python with external YAML libraries, prefer **safe-load** APIs per library docs; never load untrusted YAML with a loader capable of instantiating arbitrary objects.

### Data from Databases and APIs

If data comes from a database, use appropriate client/query APIs and **parameterized queries** instead of string-concatenating SQL in the shell. If from a REST API, use tools handling JSON cleanly, check HTTP status and schema; piping a response to `jq` is only a **content-processing step**, not proof the server or request succeeded.

## 23. Encoding, Unicode, and Newlines

JSON is commonly used with **UTF-8**. Common pitfalls:

- A file was written in another encoding while the parser assumed UTF-8.
- A tool wrote a **BOM** at the start of the file while the parser or protocol rejects BOMs.
- Strings containing quotes `"`, backslashes `\`, tabs, or newlines need JSON escaping.
- Vietnamese Unicode characters: byte lengths exceed character counts.
- A JSON string containing a valid newline parses cleanly, yet `jq -r` prints **multiple stdout lines**.
- Automation scripts mixing stdout and stderr corrupt machine-readable JSON channels.

### Example JSON Containing Quotes and Newlines

~~~bash
jq -n --arg message $'Dòng 1\nDòng "2"' '{message: $message}'
~~~

The result is valid JSON with newlines and quotes escaped properly:

~~~json
{
  "message": "Dòng 1\nDòng \"2\""
}
~~~

Never construct raw JSON with `echo` + string interpolation when data can contain special characters.

### Separating Data and Error Streams

A pipeline-friendly CLI should:

- Write **JSON output** to stdout.
- Write diagnostics/errors to stderr.
- Use **exit status** to signal success/failure.
- Never print `"Processing..."` to stdout if stdout is defined as JSON data.

If an external program breaks this convention, check its docs for a machine-readable mode or quiet/no-progress flags.

## 24. Paths, Quoting, Secrets, and Command Injection

### Protecting Paths

~~~bash
file='/tmp/my reports/service.json'

jq '.service' "$file"
~~~

`"$file"` keeps the space-containing path as **a single argument**. Never write `jq '.service' $file` with arbitrary path data.

If a tool supports `--` to end options, use it when filename parameters could start with `-`. Do not assume every tool/version supports `--` identically.

### Never Store JSON in Shell Commands and Re-Parse via `eval`

~~~bash
json='{"name":"Lan; whoami"}'

printf '%s\n' "$json" | jq -r '.name'
~~~

`; whoami` inside JSON is **string data**. It does not become two Bash commands when passed over stdin to a parser.

Never write:

~~~bash
# Dangerous with untrusted data:
# eval "$json"
# bash -c "$json"
~~~

Those force the shell to **parse data as code**, which is completely different from parsing JSON.

### Sensitive Data

API responses can contain tokens, passwords, or personal information. Do not carelessly:

- Print entire responses with `jq '.'` into public logs.
- Put secrets in CLI flags visible to process-monitoring tools.
- Enable `set -x` in Bash or tracing in PowerShell while handling secrets.
- Save JSON containing secrets into world-readable temporary files.
- Dump many JSON keys into logs just to debug one field.

**Better practice:** extract only needed fields, keep stderr for diagnostics without printing secrets, and use your runtime environment's secret manager where appropriate.

## 25. Practical Pipeline: Parse, Filter, and Check Status

Suppose a tool `fetch-service-json` (illustrative name) writes one JSON document to stdout and exits non-zero when fetching fails.

Bash pattern:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

if ! command -v jq > /dev/null 2>&1; then
  printf 'Cần jq trong PATH\n' >&2
  exit 127
fi

if fetch-service-json | jq -c '
  .users
  | if type == "array" then
      map(select(.active == true) | {id, name})
    else
      error("users phải là array")
    end
'; then
  printf 'Xử lý JSON thành công\n' >&2
else
  status=$?
  printf 'Producer hoặc jq thất bại: %s\n' "$status" >&2
  exit "$status"
fi
~~~

Explanation:

1. `set -o pipefail` makes the pipeline fail if either the producer or jq fails under Bash status aggregation rules.
2. `jq -c` keeps script stdout as **compact JSON**, free of diagnostic messages.
3. The “Xử lý JSON thành công” message goes to **stderr** so machine-readable JSON on stdout stays clean.
4. The filter verifies `users` is an array before calling `map`.
5. `if ...; then ... else ...` handles exit codes explicitly rather than discarding failures.
6. This is an architectural pattern: `fetch-service-json` is a placeholder name; substitute a real CLI whose stdout/stderr/exit-code contract is known.

### Observing Error Codes at the Right Place

~~~bash
jq -r '.service' service.json
status=$?
printf 'jq status=%s\n' "$status"
~~~

Save `$?` **immediately after the jq command**, before running `printf` or anything else. If `jq` sits mid-pipeline and you need each stage's status, Bash provides `PIPESTATUS` or `pipefail`; never inspect only the default final-stage status.

### Do Not Accidentally Turn Errors into JSON Data

~~~bash
# May feed error text into jq's stdin: be very careful.
# producer 2>&1 | jq '.'
~~~

If the producer prints text diagnostics to stderr, merging `2>&1` pollutes jq's input so it is no longer pure JSON. **Keep stderr separate** and use exit statuses for error control.

## 26. Output Files: Safer Writing via Temporary Files

Redirecting JSON transformation straight into the input file itself is an easy mistake:

~~~bash
# Do not do this:
# jq '.enabled = false' service.json > service.json
~~~

The shell can **truncate the output file before jq reads the input**, causing data loss.

A safer Bash pattern:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

src='service.json'
tmp=$(mktemp) || exit 1

cleanup() {
  rm -f -- "$tmp"
}
trap cleanup EXIT

if jq '.enabled = false' "$src" > "$tmp"; then
  # Example replacing file in a test directory.
  mv -- "$tmp" "$src"
else
  printf 'JSON conversion thất bại, giữ tệp gốc\n' >&2
  exit 1
fi
~~~

**Important limitation of this pattern:** `mktemp` may create the file on a **different** filesystem from the source file; `mv` is then not guaranteed to be an atomic rename. Metadata, permissions, and ownership of the source file can also change when replaced by a temp file. In production systems, create the temp file in the **same directory/filesystem as the target**, set appropriate permissions, flush/sync if needed, and enforce backup/rollback policies.

If files contain secrets, restrict temp file permissions, e.g., via `umask 077` and secure temp creation. Never use predictable temp names like `/tmp/data.$$` assuming safety against race conditions/symlinks.

### Do Not Corrupt the Original While Parsing

A reliable data-processing workflow typically follows these steps:

1. Read the source.
2. Parse and validate the schema.
3. Transform into the result.
4. Write to a safe temporary target.
5. Verify output and file permissions.
6. Only then replace the final destination.

This is longer than a one-line `jq ... > file`, yet prevents data loss when input is malformed or disk is full.

## 27. Large Data: Slurp, Streaming, and Memory Limits

Data may take several forms:

- One large JSON document containing millions of items.
- Multiple concatenated JSON documents.
- JSON Lines, one record per line.
- Compressed responses or binary payloads with metadata.

### When Does `-s` Waste Memory?

~~~bash
jq -s '.' users.jsonl
~~~

`-s` loads **all input values** into a single array. On large files, memory grows and may fail. When you only need to filter individual records, avoid slurping:

~~~bash
jq -c 'select(.active == true)' users.jsonl
~~~

Each independent JSON object can be processed and emitted per line.

### Huge JSON Documents Still Need Parsers

If the entire input is **one giant JSON array**, simply writing `-c '.[]'` does not guarantee jq processes the document byte-by-byte without parsing the outer structure. `jq --stream` offers path/value-style streaming for certain problems, though its syntax is more complex than standard filters. Choose it only once you understand its output format and have tested on small data.

For genuinely massive data, consider:

- Limiting records at the source if an API supports pagination.
- Choosing JSONL/NDJSON when the service contract permits.
- Streaming record-by-record in Python or a dedicated program.
- Checking memory limits and input sizes.
- Reviewing inter-step error handling, output ordering, and restartability.

### Pipelines Can Cause Backpressure

When a producer emits faster than a consumer reads, the pipe has a bounded buffer; the producer may block waiting. If downstream exits early, upstream can receive SIGPIPE/broken pipe. Do not assume “data flowing through `|`” guarantees every stage completed cleanly merely because a few output lines appeared.

## 28. Tool Selection Matrix by Requirement

| Goal | Suitable approach | Why |
| --- | --- | --- |
| Extract one field from JSON in Bash | `jq -r` with type check | Concise, JSON-syntax-aware |
| Filter/transform JSON arrays | `jq` + `map`, `select` | Preserves JSON objects/arrays and types |
| Build JSON from Bash values | `jq -n --arg` / `--argjson` | Proper escaping and types |
| Read/write JSON in PowerShell | `ConvertFrom-Json` / `ConvertTo-Json` | Leverages object pipelines |
| Complex JSON schemas | JSON Schema validator or Python | Clear error handling, schema checks, and messages |
| Process multi-record JSONL | `jq` per-value or Python line-by-line | Avoids unnecessary slurping |
| CSV with quoted fields | `Import-Csv` / Python `csv` | Respects CSV delimiters/quoting |
| XML with namespaces/XPath | Dedicated XML parser | Avoids breaking XML structure |
| YAML configs | Verified `yq` version or safe YAML parser | Avoids syntax/type bugs; safer loading |
| Simple text with one-record-per-line contract | `grep`, `sort`, `awk` | No need for a JSON parser if not JSON |
| Cross-platform without jq | Python `json` or PowerShell cmdlets | Runtime-provided libraries |
| Reliable logging/CI | Parser + exit code checks + separate stderr | Never hides errors or pollutes stdout |

No single tool fits every dataset. **Pick a parser for the actual format**, verify output contracts, and check how strictly types and encoding must be preserved.

## 29. Exercises with Answers

The jq exercises use `service.json` from section 4 unless noted otherwise. They send no network traffic and do not modify system settings.

### Exercise 1 — Extracting a String Field

**Requirement:** Print the service name without JSON quotes.

~~~bash
jq -r '.service' service.json
~~~

**Answer:** `billing-api`. `-r` strips JSON string quoting when the result is a string.

### Exercise 2 — Getting Active User Names

**Requirement:** Print each user name where `active == true`.

~~~bash
jq -r '.users[] | select(.active == true) | .name' service.json
~~~

**Answer:**

~~~text
Lan Nguyen
Mai
~~~

### Exercise 3 — Building a Filtered Array of Objects

**Requirement:** Return a JSON array containing `id` and `name` of active users.

~~~bash
jq '.users | map(select(.active == true) | {id, name})' service.json
~~~

**Answer:** An array of two objects with ids `101` and `103`. Output remains valid JSON rather than plain text lines.

### Exercise 4 — `null` Fields vs. Non-Existent Keys

**Question:** Why can `jq '.owner'` and `jq '.description'` both print `null` even though their states differ?

**Answer:** `owner` is present with value `null`; `description` has no key. Use `has("owner")` and `has("description")` to distinguish key presence.

### Exercise 5 — Boolean Fallback Trap

Given:

~~~json
{"enabled": false}
~~~

**Question:** Does `.enabled // true` preserve `false`?

**Answer:** No, it returns `true` because jq's `//` falls back whenever the left-hand side is `null` or `false`. To default only when the key is missing, write:

~~~jq
if has("enabled") then .enabled else true end
~~~

### Exercise 6 — Passing Strings Containing Quotes

In Bash:

~~~bash
name='Lan "Ops"'
~~~

**Requirement:** Generate a JSON object with a `name` field matching the exact text.

~~~bash
jq -n --arg name "$name" '{name: $name}'
~~~

**Answer:** Valid JSON with quotes escaped: `{"name":"Lan \"Ops\""}` in compact form.

### Exercise 7 — Numbers vs. Numeric Strings

**Question:** Are these two commands identical?

~~~bash
jq -n --arg retry '3' '{retry: $retry}'
jq -n --argjson retry 3 '{retry: $retry}'
~~~

**Answer:** No. The first produces `{"retry":"3"}`; the second produces `{"retry":3}`. Choose the type required by your contract.

### Exercise 8 — JSON Lines

**Requirement:** Output each user as an independent JSON object on its own line.

~~~bash
jq -c '.users[]' service.json > users.jsonl
~~~

**Answer:** Three lines, each a valid JSON object; `jq '.name' users.jsonl` can then process each value.

### Exercise 9 — Validating Data in Bash

**Requirement:** Succeed only when `enabled` is Boolean `true`.

~~~bash
if jq -e '.enabled == true' service.json > /dev/null; then
  printf 'ENABLED\n'
else
  printf 'NOT ENABLED OR INVALID\n' >&2
fi
~~~

**Answer:** On the sample file, prints `ENABLED`. To distinguish invalid JSON from Boolean `false`, add a separate parse/schema step and status policy.

### Exercise 10 — Pipelines and Exit Codes

**Question:** Why can `producer | jq '.service' | wc -l` print a line count and return 0 even if `producer` failed?

**Answer:** In default Bash, a pipeline's exit code is normally the **last command's** exit code. If `wc` succeeds, the pipeline can return 0. Use `set -o pipefail` and check statuses, and never mix producer stderr into JSON data.

### Exercise 11 — PowerShell Object Filtering

**Requirement:** Retrieve active users in PowerShell after parsing `service.json`.

~~~powershell
$data = Get-Content -LiteralPath './service.json' -Raw -Encoding UTF8 |
    ConvertFrom-Json

$data.users |
    Where-Object { $_.active -eq $true } |
    Select-Object id, name
~~~

**Answer:** Two objects with ids `101` and `103`. This filters by property rather than searching for text `"true"`.

### Exercise 12 — Python JSON Validation

**Question:** When checking JSON syntax without writing a custom parser, what can you run if Python 3 is available?

~~~bash
python3 -m json.tool service.json
~~~

**Answer:** The standard `json.tool` module parses and formats JSON; on syntax error it prints an error. Always inspect the exit status, and remember valid syntax **does not prove a valid schema**.

### Exercise 13 — CSV and Commas in Quoted Fields

**Question:** Why is `cut -d, -f2 users.csv` unreliable for general CSV?

**Answer:** CSV permits commas and newlines inside quoted fields; `cut` splits purely on delimiter bytes. Use `Import-Csv` in PowerShell, `csv.DictReader` in Python, or another CSV parser.

### Exercise 14 — Updating a JSON File

**Question:** Why should you never run `jq '.enabled=false' service.json > service.json`?

**Answer:** The shell can truncate the destination file before jq reads the source content, losing data. Write to a safe temporary file, verify success, and replace the target cleanly; account for file permissions and atomic rename.

## 30. Checklist Before Using in Scripts or CI

- [ ] Identified the exact **data format** and corresponding parser.
- [ ] Know whether input is **one JSON document** or **JSONL with multiple values**.
- [ ] Distinguished string/number/Boolean/null and **missing keys**.
- [ ] Checked **minimum schema**, not just JSON syntax.
- [ ] Used `--arg` or equivalent APIs to pass dynamic strings instead of concatenating filter code.
- [ ] Used `--argjson` or controlled number/Boolean parsers when preserving types.
- [ ] Avoided `-r` dropping structure when downstream needs JSON.
- [ ] Kept stdout for **data** and stderr for **diagnostics** when pipelines expect machine-readable output.
- [ ] Checked exit statuses and `pipefail` when pipelines have multiple mandatory steps.
- [ ] Never redirected parser output directly into the **same input file**.
- [ ] Accounted for UTF-8 encoding, BOM, newlines, and Unicode data.
- [ ] Avoided slurping the whole file when sizes may exceed memory.
- [ ] Avoided printing secrets into traces, logs, or world-readable temp files.
- [ ] Checked PowerShell/jq/yq versions when using features that differ across builds.
- [ ] Tested on small datasets covering **missing keys, null, false, empty values, and syntax errors**.

## 31. Takeaways

**Structured data requires structure-aware tools.** For JSON in Bash, use `jq` to extract fields, filter arrays, build objects, and preserve data types. `jq -r` helps extract strings for CLI use; `jq -c` keeps each record as compact JSON; `jq -s` merges multiple values into an array at a memory cost; `jq -e` ties filter conditions to exit status; `--arg` and `--argjson` pass shell values into jq without dangerously concatenating filter code.

In **PowerShell**, `ConvertFrom-Json` and `ConvertTo-Json` pair with object pipelines, `Where-Object`, and `Select-Object`; watch serialization depth, array enumeration, and version/encoding differences. In **Python**, `json.load`, `json.loads`, `json.dump`, and `json.tool` handle everything from small scripts to error-checked JSONL streams. For CSV, XML, or YAML, pick a **parser matching the exact format** instead of misusing `grep` or assuming every text file works like JSON.

What matters in automation is not merely “getting a value out”, but **preserving types, quoting, encoding, record boundaries, exit codes, and sensitive data**. Once those contracts are clear, Bash and PowerShell pipelines become dependable, testable data-processing tools.
