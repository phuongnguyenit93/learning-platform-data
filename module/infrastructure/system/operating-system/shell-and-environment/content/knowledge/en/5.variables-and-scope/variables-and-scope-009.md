# Why Structured Data Does Not Automatically Become Environment Variables

You construct a configuration containing a server address, retry count, and feature list. In Python, it is a `dict`; in PowerShell, it may be a `hashtable`; in Bash, you might store elements in an array. Yet when launching a child program, that structure **does not automatically turn into an environment variable preserving its data types**.

The reason lies at the **boundary between programming languages and the operating system**: a process environment is an interface for exchanging **string name–value pairs**, not a store of typed objects, arrays, or nested tables. To pass structured data, the sender must explicitly **represent/serialize** it, and the receiver must **decode/parse** that representation.

This lesson belongs to the **Variables and Scope** chapter in the `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module. Understanding this boundary helps you configure CLI programs, spawn child processes, manage `PATH`, quote properly, and write Bash/PowerShell scripts with verifiable behavior.

## 1. Learning objectives

After this lesson, you can:

- Explain the difference between **language variables**, **environment variables**, and **process arguments**.
- Describe why objects, arrays, numbers, Booleans, and binary data are not automatically converted by the OS into type-preserving environment values.
- Use `export` in Bash, `$env:NAME` in PowerShell, and `os.environ` in Python to pass **strings** to child processes.
- Serialize structured data into JSON, pass it through the environment, and validate/decode it in the receiving program.
- Choose between **environment**, **argv**, **stdin**, and **config files** based on size, sensitivity, and data lifetime.
- Spot common issues with quoting, PATH, empty variables, size limits, encoding, and untrusted input handling.

## 2. Internal variables and environment variables are two different mechanisms

A **variable in a programming language** belongs to the state of the running program. Languages can hold rich data types:

~~~python
config = {
    "mode": "staging",
    "retry": 3,
    "features": ["search", "metrics"],
    "enabled": True,
}
~~~

Here `config` is a Python `dict` object: `retry` is an integer, `features` is a list, and `enabled` is a Boolean. The Python program can read, mutate, and pass references to that object inside its own execution space.

An **environment variable**, on the other hand, is a **name–value** pair attached to a **process** environment. For example:

~~~text
APP_MODE=staging
RETRY_COUNT=3
LOG_LEVEL=info
~~~

In the process environment, the value `3` above is **not automatically an integer**. It is a string containing the character `3`. A receiving program that wants to count with it must parse it explicitly, such as `int(...)` in Python or `[int]...` in PowerShell.

| Characteristic | Language internal variable | Process environment variable |
| --- | --- | --- |
| Owner | Program runtime and lexical/dynamic scope | Environment allocated per process |
| Value | Numbers, Booleans, lists, objects, functions, etc. | Primarily a **string** bound to a name |
| Nested structure | Preserved by the runtime | No automatic nesting mechanism |
| Access | Language syntax and scope rules | Environment APIs or shell syntax |
| Inherited by child process | Not by default | Selected/exported entries can be received by child processes |
| Updated by child program | Per program's shared-memory mechanisms, if any | Modifying a child's environment does not change the parent's |

**Key takeaway:** an object can exist completely validly in Python, Bash, or PowerShell **without any corresponding environment name–value pair**.

## 3. What does the operating system actually pass when creating a process?

On POSIX systems such as Linux, the `execve` API accepts argument and environment lists as arrays of strings; conceptually, environment entries usually have the form `NAME=value`. Each string is NUL-terminated, so environment names and values **cannot contain embedded NUL bytes** under this mechanism.

On Windows, process-creation APIs accept an **environment block** representing Unicode strings in a system-defined format. This differs in detail from POSIX, yet **still does not carry Python dict or PowerShell hashtable types**. Environment variables are passed as strings and interpreted by the receiving program according to an application contract.

Exchange flow:

~~~mermaid
flowchart TD
    A["Parent program: object, array, number, Boolean"] --> B{"What do you want to pass?"}
    B -->|"Select simple properties"| C["Convert to NAME=value strings"]
    B -->|"Entire structure"| D["Serialize to JSON or another format"]
    D --> C
    C --> E["Process creation API: environment"]
    E --> F["Child process reads string"]
    F --> G["Validate and cast / deserialize"]
    G --> H["Data structure in child process runtime"]
~~~

The operating system **does not know** whether a string like `{"retry":3}` is JSON configuration, a text note, or something else. Only **the convention agreed upon by sender and receiver** determines how it is interpreted.

### Why doesn't the OS "auto-export" every variable?

If the OS placed every program variable into the environment automatically, it would face unsolvable issues with no universal answer:

- **Names:** local variables in different functions can share names; variable names are not necessarily valid environment names.
- **Data types:** the same conceptual object is represented differently across runtimes.
- **Reference graphs:** an object might contain reference cycles, file handles, sockets, functions, or resource locks that cannot be represented as simple strings.
- **Scope and permissions:** internal variables may hold data the developer does not want exposed to child processes.
- **Lifetime:** parent and child processes have separate memory spaces; after launch, editing an object in the parent would not update the child's copy.

Therefore, the program or shell **must explicitly choose** which environment values to supply when spawning a new process.

## 4. Bash: assigning a variable does not export it to the environment

Consider the example:

~~~bash
#!/usr/bin/env bash

local_setting="only-in-this-shell"
export APP_MODE="staging"

bash -c 'printf "local_setting=<%s>\nAPP_MODE=<%s>\n" "$local_setting" "$APP_MODE"'
~~~

In a normal environment, the child Bash receives:

~~~text
local_setting=<>
APP_MODE=<staging>
~~~

Explanation:

1. `local_setting="..."` creates a **shell variable**; because it is not `export`ed, Bash does not place it in child process environments.
2. `export APP_MODE="staging"` assigns the value and marks `APP_MODE` to be passed to subsequent child programs.
3. `bash -c '...'` spawns a new Bash process; `APP_MODE` appears in its environment.
4. Single quotes around `bash -c '...'` make the **child Bash** resolve `$APP_MODE` instead of having the parent Bash expand it beforehand.

You can check the export attribute in Bash with `declare -p APP_MODE`, or inspect the actual environment received by a child program using `env` where available.

### Passing an environment value for a single command only

~~~bash
APP_MODE=staging python3 app.py
~~~

The `NAME=value command` form supplies the environment value for **that command** per shell rules. It is useful for testing without leaving `APP_MODE` set for subsequent commands. Do not confuse this with assigning fields of a structured object: there is only **one name** `APP_MODE` and **one string** `staging`.

### Bash arrays also do not cross the environment automatically

~~~bash
features=("search" "metrics" "audit")
printf 'Element count: %s\n' "${#features[@]}"
~~~

`features` is a **Bash array**. Even though Bash stores and reads array elements internally, standard process environments **have no "Bash array" type** to preserve that structure. `export` does not turn an indexed array into a typed array in the receiving program.

If you need to pass elements to a CLI, use an **argument array** where appropriate:

~~~bash
features=("search" "metrics")
python3 tool.py "${features[@]}"
~~~

This passes each element as **a separate argument**. If you must pass the entire list in **one environment variable**, pick a serialization format and decode it on the receiving side.

## 5. Example: a string in the environment does not automatically become a JSON object

A Bash script might set:

~~~bash
export APP_CONFIG='{"mode":"staging","retry":3,"features":["search","metrics"]}'
~~~

The value of `APP_CONFIG` is **a text string**. The shell does not construct a three-property object; the OS does not validate JSON; Python or PowerShell does not decode the string automatically when calling environment lookup APIs.

To verify in Python:

~~~python
import os

raw = os.environ["APP_CONFIG"]

print(type(raw).__name__)  # str
print(raw)
~~~

You must **explicitly** deserialize it:

~~~python
import json
import os

raw = os.environ["APP_CONFIG"]
config = json.loads(raw)

print(type(config).__name__)            # dict
print(type(config["retry"]).__name__)   # int
print(type(config["features"]).__name__)  # list
~~~

Here `json.loads` knows how to construct Python types per JSON representation rules. If it receives malformed JSON, this operation raises `json.JSONDecodeError`. If the JSON is valid yet not an **object** as expected, the application must still validate the inner types and schema.

**Do not assume every string starting with `{` is valid JSON**, or that valid JSON is automatically safe for the application. Data may be missing keys, have wrong types, or violate bounds.

## 6. Serialization and validated deserialization

**Serialization** transforms a structured value into a representation suitable for storage or transport. **Deserialization** converts that representation back into a structured value according to known rules.

With JSON:

| Source value | JSON representation | Receiver can reconstruct as |
| --- | --- | --- |
| Integer `3` | `3` | Integer or equivalent numeric type |
| Boolean `true` | `true` | Boolean value |
| String `"staging"` | `"staging"` | String |
| Two-element list | `["search","metrics"]` | Array/list |
| Object with keys and values | `{"retry":3,"enabled":true}` | Object/hashtable/dict per language |

JSON has its **own types and syntax**, and does not cover every Python or .NET type. Values such as functions, file handles, custom-formatted dates, custom classes, or circular references require extra conventions or cannot be represented directly.

### Python: from dict to environment and back

The following self-contained example runs wherever Python is available:

~~~python
import json
import os
import subprocess
import sys

config = {
    "mode": "staging",
    "retry": 3,
    "features": ["search", "metrics"],
    "enabled": True,
}

# 1. Explicitly serialize the object to a JSON string.
encoded = json.dumps(config, separators=(",", ":"), ensure_ascii=False)

# 2. Build an environment specifically for the child process.
child_env = os.environ.copy()
child_env["APP_CONFIG"] = encoded

# 3. Pass that string via the process environment.
child_code = (
    "import json, os; "
    "value = json.loads(os.environ['APP_CONFIG']); "
    "print(value['mode'], type(value['retry']).__name__, value['features'])"
)

subprocess.run(
    [sys.executable, "-c", child_code],
    env=child_env,
    check=True,
)
~~~

Typical output:

~~~text
staging int ['search', 'metrics']
~~~

Each step has a specific role:

1. `json.dumps` produces a **string** with JSON syntax.
2. `child_env` is a name–string map supplied to the child process. Use `os.environ.copy()` to preserve needed existing variables; creating a minimal environment from scratch might leave the child missing `PATH` or essential system entries.
3. `subprocess.run([...], env=child_env)` spawns a child Python process. Passing an argument list avoids handing a command string to a shell for re-parsing.
4. The child uses `json.loads` to create a new `dict` belonging **solely to the child process**. It is **not the same memory object** as `config` in the parent.

**Limitation to remember:** There is no automatic synchronization. If the parent modifies `config["retry"]` after spawning the child, the deserialized object in the child does not change.

### Validating the data contract on the receiving side

An example handling missing or mistyped values:

~~~python
import json
import os

raw = os.getenv("APP_CONFIG")

if raw is None:
    raise RuntimeError("Missing APP_CONFIG")

try:
    data = json.loads(raw)
except json.JSONDecodeError as exc:
    raise RuntimeError("APP_CONFIG is not valid JSON") from exc

if not isinstance(data, dict):
    raise TypeError("APP_CONFIG must be a JSON object")

retry = data.get("retry")
if type(retry) is not int or not 0 <= retry <= 10:
    raise ValueError("retry must be an integer between 0 and 10")

features = data.get("features")
if not isinstance(features, list) or not all(
    isinstance(item, str) for item in features
):
    raise ValueError("features must be a list of strings")
~~~

Using `type(retry) is int` here is intentional: in Python, `bool` is a subclass of `int`, so `isinstance(True, int)` is true, whereas the application likely wants to **reject Booleans** for `retry`.

## 7. PowerShell: hashtables remain internal data until serialized

PowerShell supports hashtables, arrays, objects, and object pipelines. Example:

~~~powershell
$config = @{
    mode = 'staging'
    retry = 3
    features = @('search', 'metrics')
    enabled = $true
}

$config.GetType().Name
$config.features.GetType().Name
~~~

Yet the `$config` object **is not automatically present** in the environment. PowerShell uses `$env:NAME` to access process environment variables; assigning a string value to `$env:APP_CONFIG` is a **separate** operation.

Passing JSON:

~~~powershell
$config = @{
    mode = 'staging'
    retry = 3
    features = @('search', 'metrics')
    enabled = $true
}

# Serialize and store the STRING in PowerShell's process environment.
$env:APP_CONFIG = $config | ConvertTo-Json -Depth 10 -Compress

# A child PowerShell process reads the string and deserializes it.
pwsh -NoProfile -Command '
    $raw = $env:APP_CONFIG
    $parsed = $raw | ConvertFrom-Json
    Write-Output $parsed.mode
    Write-Output $parsed.retry
'
~~~

This example uses `pwsh` (cross-platform PowerShell) and assumes the executable is in `PATH`. On Windows systems with only Windows PowerShell 5.1, use `powershell.exe` with the corresponding syntax instead of `pwsh`.

`ConvertTo-Json` converts the hashtable into a **JSON string**; `-Depth 10` is specified to avoid losing nested structures due to the cmdlet's default depth limit. `ConvertFrom-Json` constructs a new PowerShell value—typically a `PSCustomObject` for JSON objects—rather than returning **the exact original** hashtable object.

**Do not confuse object pipelines with environment variables:** `Get-Process | Where-Object ...` passes .NET objects across the PowerShell pipeline; when spawning native processes or writing `$env:...`, the OS does not pass those objects through the environment.

### When only a single small value is needed

~~~powershell
$retry = 3

$env:RETRY_COUNT = [string]$retry
Write-Output $env:RETRY_COUNT
~~~

For simple numbers, Booleans, or configuration flags, putting each property into **its own environment variable** is often more readable than JSON. The receiver must still parse the string into the appropriate type.

## 8. Choosing representation: one JSON variable or multiple simple variables?

Two common options:

**Multiple simple variables:**

~~~text
APP_MODE=staging
RETRY_COUNT=3
FEATURE_SEARCH=true
FEATURE_METRICS=false
~~~

**One variable holding JSON:**

~~~text
APP_CONFIG={"mode":"staging","retry":3,"features":{"search":true,"metrics":false}}
~~~

| Criterion | Multiple simple env vars | One JSON env var |
| --- | --- | --- |
| Readability for simple config | Usually good | Adds JSON syntax overhead |
| Nested data/lists | Requires naming conventions or string joining | Directly represented in JSON |
| Type conversion | Convert variable by variable | Parse JSON then validate schema |
| Flexibility on schema changes | Must agree on new variable names | Object can be extended, still requires contract/version management |
| Shell quoting when passing | Relatively simple per string | Must protect quotes and special characters in JSON string |
| Size limits | Total environment still has limits | A single large variable also faces per-var/total limits |
| Observability & debugging | Easy to inspect individual variables | Must decode; avoid logging sensitive data |

Neither choice fits every system. A small number of config flags should usually have clear individual names. Complex structures or lists can use JSON **when payload size is small, data is non-sensitive, and both sides agree on decoding**.

## 9. Environment, argv, stdin, or files: choosing the right channel

Environment variables are only **one** way to pass data into a child program.

| Mechanism | When to use | Key considerations |
| --- | --- | --- |
| **Environment** (`APP_MODE=...`) | Simple config, small values, process context | Strings, inherited via environment, subject to size limits and exposure risks |
| **CLI arguments / argv** (`--config path`) | Flags, command parameters, short paths, task names | Must preserve argument boundaries; arguments can appear in process listings |
| **stdin** | Variable-sized input data not needed as env vars | Manage streams and EOF; avoid mixing stdout/stderr; follow a data protocol |
| **Config file** | Large structures, multi-section config, versioned or independently validated data | File permissions, paths, concurrent edits, file lifecycle |
| **IPC/Socket/API** | Dynamic data, multiple messages, two-way communication | Requires protocol, connection management, and error handling |

Example of an application supporting a config file:

~~~bash
app --config "/etc/myapp/config.json"
~~~

This can be much cleaner than stuffing an entire large configuration into `APP_CONFIG`. If the application accepts JSON via stdin, standard input is another option:

~~~bash
app --config-stdin < config.json
~~~

The second command is **merely an illustration of a CLI contract**: the `app` program must actually provide `--config-stdin`; there is no universal convention requiring programs to support that flag name.

### Why not use the environment for large payloads?

The environment and argument list must fit within **operating system, API, and launcher limits**. On POSIX systems, the combined size of arguments and environment is constrained by process-creation limits; on Windows, the environment block and APIs impose their own limits. Never rely on a single assumed byte threshold across all OSes, releases, or runners.

When limits are exceeded, process startup can fail before the target program even runs. For large configurations, files, stdin, or dedicated data-transfer channels are easier to manage.

## 10. Binary data, Unicode, and encoding

The environment is not a general-purpose binary channel:

- On POSIX, environment names and values in OS APIs are **NUL-terminated byte strings**, so they cannot contain interior NUL bytes.
- On Windows, the environment uses Unicode strings per system API representations, still subject to formatting rules and without carrying object types.
- When Python accesses `os.environ`, it operates on **text strings**; byte-to-string decoding/representation rules depend on the OS and runtime.
- JSON data is usually represented as text; both sides must use compatible encodings if passing over byte channels outside the environment.

If you must pass arbitrary bytes, you can encode them with **base64** as a string and decode on the receiving side. However, base64:

1. **Is not security encryption**: anyone who reads the base64 string can decode its contents.
2. Increases payload size.
3. Does not solve environment size limits or exposure risks.

For large binary payloads, files or binary streams are generally more appropriate.

## 11. Lifetime and scope: the environment is not a two-way sync channel

Suppose a parent Bash sets:

~~~bash
export APP_MODE=staging
bash -c 'APP_MODE=production; export APP_MODE; printf "Child: %s\n" "$APP_MODE"'
printf 'Parent: %s\n' "$APP_MODE"
~~~

Normally:

~~~text
Child: production
Parent: staging
~~~

The child process receives an initial environment and modifies **its own environment**. That action does not push an automatic update back to the parent process.

Similarly in Python:

~~~python
import os
import subprocess
import sys

os.environ["APP_MODE"] = "staging"

subprocess.run(
    [sys.executable, "-c", "import os; os.environ['APP_MODE']='production'"],
    check=True,
)

print(os.environ["APP_MODE"])  # staging
~~~

The environment is neither shared memory nor a global state database.

**User/Machine scope settings on Windows:** APIs or tools modifying User/Machine environment settings can affect **future processes** created per Windows launch rules. That change does not immediately update the environments of already-running processes.

### `source` is not launching a child process

In Bash, running `source settings.sh` executes the file's contents in the **current shell**, so it can modify current shell variables. However, this is **executing shell code** and must be restricted to trusted files.

~~~bash
# settings.sh
export APP_MODE="staging"
~~~

~~~bash
source ./settings.sh
printf '%s\n' "$APP_MODE"
~~~

This loads **Bash configuration code**, not a cross-language object interchange format. Never replace JSON parsing by `source`-ing a config file supplied by an untrusted user.

## 12. Proper quoting and passing JSON through the shell

JSON contains double quotes, brackets, and possibly whitespace. When embedding JSON directly in Bash for content **controlled by the script author**, a straightforward option is single quotes:

~~~bash
export APP_CONFIG='{"mode":"staging","features":["search","metrics"]}'
python3 consume_config.py
~~~

Single quotes here are **Bash syntax** preserving the JSON contents verbatim; the single quotes themselves **are not part** of `APP_CONFIG`'s value. If the JSON must contain single quotes or is built from dynamic data, do not assemble strings manually under this assumption.

If you have a JSON file and the `jq` utility installed, you can validate and compact it with:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

# jq fails if the contents are not valid JSON.
APP_CONFIG=$(jq -c . ./config.json)
export APP_CONFIG

python3 consume_config.py
~~~

This works well when payloads are small, `jq` is available, and the program expects JSON. Do not use it to turn large config files or files containing secrets into environment variables unnecessarily.

### Never interpret JSON as shell code

Wrong approach:

~~~bash
# DO NOT do this with JSON content or untrusted input:
# eval "$APP_CONFIG"
~~~

JSON is **data**. `eval` treats the string as **Bash code** and can execute unintended instructions. Likewise, in Python never use `eval(raw)` to convert a JSON string into an object; use `json.loads(raw)`.

A CLI program might offer a `--config-json` flag accepting a JSON string, yet that is **the CLI's own contract**. Never assume that simply placing JSON into an environment variable causes every program to read, parse, and apply it automatically.

## 13. Security: the environment is not a dedicated secret store

Although frequently used for configuration, the environment **should not be assumed to be a secure secret vault**. In specific environments, environment variables can surface in diagnostic logs, crash dumps, process info, debugging tools, or state readable by process/CI management systems. Exact visibility depends on the OS, permissions, and tool configuration.

Key principles:

- Do not print the entire environment with `env`, `printenv`, or `Get-ChildItem Env:` to public logs when sensitive values are present.
- Do not pack tokens/passwords into JSON environment variables just for copy-paste convenience; prefer platform-supported secret management.
- Avoid passing secrets on CLI arguments where they risk being recorded in shell history or process listings.
- If sensitive data must go through stdin, files, or IPC, enforce proper access permissions and lifecycle policies.
- Do not mistake base64 for obfuscation or secure encryption.

Security is a factor in choosing **the transport channel**, not a property automatically guaranteed by storing data in an environment variable.

## 14. Common misconceptions

| Claim | Why is it wrong? | Correct understanding/practice |
| --- | --- | --- |
| "Assigning a Python dict creates an environment variable of the same name." | A dict is an internal Python variable | Choose a name like `APP_CONFIG`, use `json.dumps`, and assign to `os.environ` or child `env` |
| "`export`ing a Bash array makes Python receive a list." | Environment does not carry Bash array types | Use argv for argument lists; use JSON if a structured value is required |
| "`RETRY_COUNT=3` means the program receives an integer." | Environment value is the string `3` | Parse to integer and validate range in the receiver |
| "PowerShell pipelines carry objects so `$env:CONFIG` keeps objects too." | .NET pipelines and the environment are separate mechanisms | `ConvertTo-Json` before setting the environment; `ConvertFrom-Json` on the receiving side |
| "Putting JSON in the environment causes programs to auto-decode it." | The OS has no knowledge of JSON contracts | The application must call a parser and validate the schema |
| "Child modifies an environment variable and parent sees it immediately." | Each process has an independent environment after launch | Use IPC, files, or another protocol when returning data |
| "Base64 keeps secrets safe in transit." | Base64 is just an encoding, publicly decodable | Use secret management and proper access controls |
| "Environment variables can hold any data size." | Process creation imposes size limits | Use files/stdin/IPC for large payloads |
| "You can `eval` JSON to parse it faster." | `eval` executes code; JSON is data | Use a JSON parser, never code execution |

## 15. Practice

### Exercise 1 — Identify actual runtime types

Given Bash configuration:

~~~bash
export PORT=8080
export FEATURES='["search","metrics"]'
~~~

A Python program reads:

~~~python
import os

port = os.environ["PORT"]
features = os.environ["FEATURES"]
print(type(port).__name__, type(features).__name__)
~~~

**Question:** what types will the program print? Does `PORT` automatically become a number and `FEATURES` automatically become a list?

**Answer:** `str str`. To use `PORT` as a number, call `int(port)` with range validation; to use `FEATURES` as a list, call `json.loads(features)` and validate its elements.

### Exercise 2 — Distinguish shell variables from the environment

From Bash:

~~~bash
settings='{"mode":"test"}'
bash -c 'printf "APP_CONFIG=%s\n" "$APP_CONFIG"'
~~~

**Question:** why doesn't the child Bash see `settings`? What do you do if you want the child process to receive the content under `APP_CONFIG`?

**Answer:** `settings` is an unexported shell variable, and the child program is reading a different name (`APP_CONFIG`). You can set `export APP_CONFIG="$settings"` in the parent before calling child Bash, or use `APP_CONFIG="$settings" bash -c '...'` for that single command.

### Exercise 3 — Passing JSON from PowerShell

Create a hashtable:

~~~powershell
$settings = @{
    retry = 2
    enabled = $true
    targets = @('api', 'worker')
}
~~~

**Task:** place the data into the `APP_CONFIG` environment variable as JSON.

**Answer:**

~~~powershell
$env:APP_CONFIG = $settings | ConvertTo-Json -Depth 10 -Compress
~~~

To parse it back into a PowerShell object in another process:

~~~powershell
$config = $env:APP_CONFIG | ConvertFrom-Json
$config.retry
$config.targets
~~~

Note that the result is a reconstructed object from JSON, not a reference to the original hashtable.

### Exercise 4 — Choosing the right channel

For each scenario, pick a suitable transport mechanism:

1. Enable verbose logging mode for a CLI command.
2. Pass a multi-megabyte JSON document for processing.
3. Pass input and output file paths to a converter tool.
4. Receive continuous multi-message responses from a child process.

**Suggested answer:** (1) environment variable or CLI flag; (2) file or stdin; (3) explicit CLI arguments; (4) pipeline/IPC or an appropriate streaming protocol. Further evaluate size, error handling, permissions, and what the target program actually supports.

### Exercise 5 — Catching data validation errors

Suppose `APP_CONFIG` contains:

~~~json
{"retry":"three","features":["search",1]}
~~~

**Question:** is the JSON valid? If valid, can the application use it directly?

**Answer:** The JSON is **syntactically** valid, yet `retry` is a string instead of a number and `features` contains a numeric element instead of all strings. The receiver must still **validate the structure and data types against its contract** before using it.

## 16. Key takeaways

**Structured data does not automatically become environment variables because process environments are string name–value pairs, whereas objects, arrays, and rich types belong to the language runtime.** `export` in Bash, `$env:NAME` in PowerShell, and `os.environ` in Python only specify which strings are placed into the process environment; they do not automatically convert a dict or hashtable into a cross-language structure.

When you need to pass a small structure via the environment, **serialize intentionally**—for example as JSON—preserve the string with quoting, and **deserialize and schema-validate** in the receiving program. For large, sensitive, or complex-lifecycle data, consider files, stdin, APIs, or IPC. Always verify process boundaries, inherited variables, exit-code handling, and `PATH` assumptions before automating.
