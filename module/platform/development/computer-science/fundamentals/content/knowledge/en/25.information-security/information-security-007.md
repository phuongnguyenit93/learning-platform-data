# Input Validation, Injection, and Handling Untrusted Data

A learning platform lets learners enter display names, search for lessons, submit source code, upload documents, post comments, and open links. Those seemingly harmless character strings end up passing through many components: the browser, API gateway, server, database, operating system, compiler tool, HTML builder, and external services.

If a program **confuses user-controlled data with commands that the system must execute**, a search field can alter the meaning of a query; a filename can cause the program to read the wrong directory; a description placed directly into HTML can be interpreted by the browser as code; a URL fetched on the system's behalf can access internal resources. All belong to the same family of thinking: **misplacing the boundary between data and control**.

The lesson **"Input Validation, Injection, and Handling Untrusted Data"**, in the **Information Security** chapter of the **COMPUTER_SCIENCE_FUNDAMENTALS** module, helps learners:

- Identify untrusted data sources, **trust boundaries**, and dangerous positions where data enters an interpreter.
- Distinguish **validation**, **normalization/canonicalization**, **parameterization**, **contextual output encoding**, and **authorization**.
- Analyze the root causes of SQL/NoSQL/OS command injection, XSS, template injection, path traversal, SSRF, log/CSV injection, and similar forms at a foundational level.
- Design APIs and data flows with clear acceptance criteria, least privilege, resource limits, and defensive testing.
- Connect concepts to data types, programming language syntax/semantics, program structure, networking, operating systems, databases, and the practical operations of a learning platform.

**Overarching principle:** External data can be useful and completely valid, yet **that does not make it trustworthy to decide commands, paths, queries, access permissions, or system behavior**. The best measure is usually to use an interface where **data is passed as data**, instead of trying to filter a list of "bad" characters.

> The code snippets and scenarios in this lesson are educational and illustrate defensive design. Only test on systems and data that you are authorized to manage.

## 1. Root Cause: Data Turns into Commands When Crossing the Wrong Boundary

### 1.1. Character strings are not inherently dangerous

Suppose a learner sets a note title:

~~~text
Lesson title: Searching for "SELECT" in the SQL curriculum
~~~

This string is only text data. It is valid in an application that supports SQL lessons. Danger arises if the server **concatenates that string into SQL, shell, HTML, or template expressions** so that an interpreter re-reads it as syntax.

The same double quotation mark can:
- Be an ordinary text character in a lesson title.
- Be a string literal delimiter in a language.
- Have special meaning in a query syntax.
- Be safe data if passed through a proper parameterization mechanism.

It is impossible to evaluate "is this character safe?" without **knowing the target context**.

### 1.2. Source, transformation, sink

One way to analyze security data flow:

~~~text
Untrusted source (source)
  URL query / JSON body / file / cookie / message
                     |
                     v
           Parser and validation
                     |
                     v
              Business logic
                     |
                     v
       Transformation / string concatenation / normalization
                     |
                     v
Sensitive target (sink)
  SQL engine / shell / template / browser / file I/O
~~~

- **Source:** Where data can be controlled by another actor.
- **Transformation:** Operations that may change the form of data or strip constraints.
- **Sink:** Where a string is **interpreted** as a command or sensitive decision.

When reviewing code, the central question is: **"Is there any path from an untrusted source to a sink where data becomes control syntax?"**

### 1.3. Trust boundary

A **trust boundary** is a transition point between components with different privilege levels or assumptions, for example:
- Learner's browser → school's API.
- API → database.
- API → operating system process.
- Grading worker → learner's code execution environment.
- Webhook receiver service → internal service.
- Data from an external webpage → document processing component.

Crossing a boundary requires applying the corresponding **data contract and permissions**. Data that has passed through the API gateway cannot be assumed to be unconditionally trusted for every internal sink.

### 1.4. Risk arises from the privileges of the receiving system

An ordinary learner may only be allowed to search public lessons. However, the API process might have privileges to:
- Connect to the database using a service account.
- Read machine configuration files.
- Call internal APIs.
- Run file conversion tools.

If the API lets the learner control the syntax of these operations, the program becomes a **confused deputy**: a low-privilege actor exploits the greater privileges of the service.

The solution has two layers:
1. Do not let external data decide command structure.
2. Reduce the privileges of the service so that even if a bug occurs, the scope of impact is limited.

### 1.5. An important invariant

Given input U and a program designed to perform task T, the ideal goal is:

\[
\operatorname{MeaningOfCommand}(T,U)
=
\operatorname{FixedOperation}(T)
+
\operatorname{DataArgument}(U).
\]

The formula is a **mental model**, not an addition operation in a specific language. The user may change **parameter values**, but must not change the **structure of the privileged operation**.

## 2. Where Can Untrusted Data Come From?

### 2.1. Not only from input fields in the UI

Sources to consider:

| Source | Example | Why is it not automatically trusted? |
| --- | --- | --- |
| HTML form | Display name, note | Users can modify requests outside the UI |
| URL/query string | search, courseId, sort | Links or HTTP requests can be crafted arbitrarily |
| JSON/XML body | Registration data, submission config | Not forced to go through browser-side validation |
| HTTP header | Referer, User-Agent, Host | Many headers are decided by client/proxy |
| Cookie | Session or preferences | Can be modified; requires signature/token verification |
| File upload | Image, PDF, ZIP, source code | Bytes, metadata, and filename are controlled by sender |
| Existing database | Previously saved user content | Persistent storage does not turn data into trusted code |
| Webhook/queue | Notifications from other services | Can be spoofed, replayed, or contain malformed fields |
| External URL | Metadata from a referenced page | Content can change outside our control |
| AI/model output | Answers, citations, retrieved documents | Generated text has no authority to issue commands |
| Log/import/CSV | Recovery data or bulk import | May have been created from previously untrusted data |

**Data already in the database can still be untrusted for insertion into HTML or shell commands.** Storage is not a "washing" process for data.

### 2.2. Client-side validation only helps user experience

The browser can use:

~~~html
<input type="number" min="1" max="100" />
~~~

That helps ordinary users avoid typing mistakes. However, a client can:
- Send HTTP requests directly.
- Disable JavaScript.
- Modify the DOM or network payload.
- Use an old app version.

Therefore **the server must validate all data that the server relies on to make decisions**. Client-side validation is a convenience, not a security barrier.

### 2.3. Internal services are not automatically unconditionally trusted

If microservice A calls B over an internal network, B still needs to:
- Authenticate the service identity.
- Check authorization to invoke the operation.
- Validate schema, size, and data.
- Handle errors and replay.
- Protect its own sinks.

An internal network can suffer misconfiguration, a compromised service, or an upstream bug. **One should not assume that "already inside the VPC means the payload is definitely valid"**.

### 2.4. Input from administrators can also be dangerous

An administrator can enter a course title or announcement. If this field is displayed to thousands of people, an HTML rendering bug will have a broad impact.

A higher role does not turn the author's text into **reviewed program code**. For scripts/templates intentionally allowed to be configured, there must be separate permissions, isolated environments, and specific authorization policies.

### 2.5. A small threat model for an API

~~~text
Assets:
  Learner data, submissions, lesson visibility permissions, scores

Actors:
  Regular users, compromised accounts, webhook senders,
  actors able to control files/URLs/metadata

Entry points:
  GET /lessons?search=...
  POST /submissions
  POST /imports
  GET /preview?url=...

Sinks:
  DB query, filesystem, process runner, HTML renderer,
  outbound HTTP client

Invariants:
  Do not change command syntax based on input;
  Do not access another tenant's data;
  Do not run code outside the sandbox environment;
  Do not call network destinations outside the allowlist;
  Do not return private data without permission.
~~~

A **threat model** does not need to start with complex tools; it needs clarity on **who controls what, which assets need protection, and where privilege boundaries lie**.

## 3. Five Different Mechanisms Frequently Conflated

### 3.1. Validation: does the data match the contract?

Examples:
- `courseId` must be an identifier in a supported format.
- `durationMinutes` must be an integer from 1 to 600.
- `title` is a valid UTF-8 string with a length limit.
- `status` only belongs to `{draft, published, archived}`.
- Uploaded files must fall within the permitted set of types and sizes.

Validation prevents invalid states from entering deep into the system.

### 3.2. Normalization and canonicalization

The goal is to choose one consistent representation:
- Trim whitespace according to the display name policy.
- Normalize Unicode per data field.
- Resolve relative paths within the root directory.
- Normalize hostnames/URLs using a trusted parser.

**Processing order is very important.** If checking is done in form A but decoding later produces form B with a different meaning, an attacker can exploit that difference. Do not write your own "decode forever until nothing left to decode" loop because it can cause double-decoding and logic bugs.

### 3.3. Parameterization: separating command structure and values

When querying a DB, instead of concatenating input into SQL text, use placeholders and bind values. When running a program, pass arguments as an array rather than building a single string for a shell to interpret.

This is the mechanism that **protects the data–syntax boundary** at appropriate sinks.

### 3.4. Contextual output encoding

When displaying data in HTML, JavaScript, URLs, CSS, or HTML attributes, the encoding rules differ. A string safe inside an **HTML text node** is not necessarily safe if placed into **JavaScript source code**.

There is no single "escape everything" function that works correctly for every context.

### 3.5. Authorization: is the caller permitted to perform this operation?

A `courseId` with a completely valid format that belongs to another school can still be **not permitted to access**.

Validation answers: "Does this value have the right structure/data domain?"

Authorization answers: "Does this principal have permission for this resource and operation?"

The two layers complement each other; they do not replace each other.

### 3.6. Comparison table

| Mechanism | Primary question | Example |
| --- | --- | --- |
| Parse | What structure can the bytes be interpreted as? | JSON parser reads an object |
| Validate | Do structure/values match the contract? | `score` is an integer `0..100` |
| Normalize | Which canonical representation is chosen? | Policy-based Unicode NFC |
| Parameterize | Is input passed strictly as data? | SQL bind parameter |
| Encode output | Will the receiver interpret text or markup/code? | HTML text escaping |
| Authorize | Does the caller have permission? | Only view one's own submission |
| Limit resources | Does the request consume too many resources? | Limit body, depth, deadline |
| Audit | Can sensitive events be inspected? | Log permission denials with request ID |

**Do not replace parameterization with a regex removing quotation marks**, or replace authorization with format validation.

## 4. Input Validation by Data Domain, Not by a Feeling of "Safety"

### 4.1. A concrete contract is better than "filtering strange characters"

Suppose an API receives a request to create a lesson:

~~~json
{
  "courseId": "C7",
  "title": "Graphs: BFS and DFS",
  "durationMinutes": 45,
  "status": "draft",
  "tags": ["graph", "algorithm"]
}
~~~

The contract may require:

- `courseId` is a string in the published identifier format, with finite length.
- `title` is non-empty Unicode text after the trim policy, bounded by actual code points/bytes.
- `durationMinutes` is an integer in the range `1..600`.
- `status` is an application-defined enum, not accepting arbitrary values.
- `tags` is an array of at most 20 elements; each tag has a length and type limit.
- Unsupported fields are rejected or ignored by explicit rules, never automatically accepted as internal properties.

This helps reduce abnormal data, type errors, and resource consumption. However, **query parameterization and authorization are still needed** after validation.

### 4.2. Validation by data type

Pure Python example for several fields:

~~~python
from typing import Any


def validate_duration(value: Any) -> int:
    # bool is a subclass of int in Python:
    # isinstance(True, int) returns True.
    if type(value) is not int:
        raise ValueError("durationMinutes must be an integer")

    if not 1 <= value <= 600:
        raise ValueError("durationMinutes out of range")

    return value


def validate_status(value: Any) -> str:
    allowed = {"draft", "published", "archived"}

    if not isinstance(value, str) or value not in allowed:
        raise ValueError("Invalid status")

    return value
~~~

An easily overlooked point: in Python, **`bool` is a subclass of `int`**. If the schema says integer excluding boolean, check accurately or use an appropriately configured validator.

### 4.3. Range validation differs from business validation

A score of 99 lies in the range `0..100`, but should a learner be allowed to send the field `score=99` to the API themselves? **No** if scores are only written by an authoritative grading service.

- **Syntactic/type validation:** `score` is a number.
- **Range validation:** `score` lies in `0..100`.
- **Business/authorization validation:** who is permitted to grade, which submission to grade, and can it be edited after grades are locked?
- **Consistency validation:** does the update break state consistency across records?

Input having the right type and range **does not prove the operation is permitted**.

### 4.4. Allowlists work well when the value domain is truly finite

If an API supports sorting:

~~~text
sort = newest | oldest | title
~~~

Map this choice to a hardcoded query structure:

~~~python
SORT_FIELDS = {
    "newest": ("published_at", "DESC"),
    "oldest": ("published_at", "ASC"),
    "title": ("title", "ASC"),
}


def choose_sort(sort_name: str):
    try:
        return SORT_FIELDS[sort_name]
    except KeyError:
        raise ValueError("sort is not supported")
~~~

Do not take arbitrary column names or sort directions directly from the client to concatenate into SQL. **Column names, table names, and structural keywords normally cannot be bound as value placeholders**, so select from a controlled allowlist.

### 4.5. Character blocklists are usually insufficient

A filter saying "ban single quotes, semicolons, and parentheses" can:
- Block valid people's names, lesson titles, or SQL learning content.
- Miss alternative representations or sink locations that do not rely on those exact characters.
- Be hard to maintain when parsers/protocols change.
- Create an illusion that string-concatenating code is already safe.

**Command structure must be separated via APIs**, while validation must reflect the domain. Blocking characters is only appropriate if those characters **do not belong to the valid data domain per specification**, not as a general patch for injection.

### 4.6. Enforce size limits early

If an API accepts a JSON body of at most 1 MB:
- The gateway should limit request size whenever possible.
- The server should also have matching decode/parse limits.
- String fields, arrays, and nested depth should have limits per use case.
- Do not read unboundedly into RAM before checking size.
- Handle missing/incorrect `Content-Length` and safe streaming per the framework.

A well-formatted payload that is hundreds of MB long can cause **denial of service**, even without containing injection characters.

### 4.7. Missing, null, empty, and wrong types

Input:

~~~json
{"title": null}
~~~

differs from:

~~~json
{}
~~~

and differs from:

~~~json
{"title": ""}
~~~

The application needs to decide clearly:
- Which fields are required to be present.
- Whether `null` means "clear the value" or not.
- Whether empty strings are accepted.
- How `PUT` differs from `PATCH`.
- Whether fields not permitted to be updated are ignored or rejected.

Do not rely on generic truthiness because `0`, `false`, and empty strings can carry different valid meanings.

### 4.8. Checking twice can differ across two layers

The gateway may parse a request according to one rule; the server framework parses it again according to another rule. If the system handles percent-encoding, duplicate query parameters, or content types inconsistently, a **parser differential** can appear.

You should:
- Have a clear canonical contract.
- Avoid uncontrolled multiple decode/encode passes.
- Not trust proxy validation alone if the backend interprets differently.
- Reject ambiguous requests such as duplicate sensitive fields when the contract disallows them.

Especially for request signatures, both sides must agree on **which exact data is signed** and the normalization order.

## 5. SQL Injection: When Data Becomes Query Syntax

### 5.1. SQL is a query programming language

SQL has keywords, identifiers, string literals, Boolean expressions, execution order, and access permissions. If an application concatenates a user string into a SQL statement, the database can parse the resulting string as **part of the query program**.

A flawed design example:

~~~python
def find_lesson_unsafe(conn, search_text):
    sql = (
        "SELECT lesson_id, title FROM lessons "
        "WHERE title = '" + search_text + "'"
    )
    return conn.execute(sql).fetchall()
~~~

The function above places `search_text` directly at a **string literal position in SQL text**. It depends on how the SQL parser interprets quote marks and special characters. This is a **pattern not to be used**, shown only to identify the flaw.

### 5.2. Failure of the data–command boundary

Suppose a learner searches for a title containing an apostrophe, such as:

~~~text
Children's Guide to Databases
~~~

Even normal input can make concatenated SQL invalid if unhandled. Someone with intent could try content that changes the meaning of the query condition, depending on the dialect and sink.

The key point is **not memorizing a specific payload**, but that: **every byte concatenated into SQL text has a chance of becoming syntax after the parser runs**.

### 5.3. SQL parameterization

Proper way with Python `sqlite3` and question-mark placeholders:

~~~python
import sqlite3


def find_lesson_by_title(
    conn: sqlite3.Connection, search_text: str
):
    cursor = conn.execute(
        """
        SELECT lesson_id, title
        FROM lessons
        WHERE title = ?
        """,
        (search_text,),
    )
    return cursor.fetchall()
~~~

Here:
- SQL structure is defined beforehand.
- `search_text` is a **parameter value**.
- SQLite handles the value with parameter semantics, without re-parsing it into SQL structure.
- Input containing quotes remains data to compare against.

**Placeholder syntax depends on the driver**: SQLite uses `?`, while many other drivers use `%s`, `:name`, or their own syntax. Do not copy placeholders verbatim across drivers assuming compatibility.

### 5.4. Safety does not come from "manual escaping"

Some people try to fix this by replacing one single quote with two single quotes. This is a fragile strategy:
- Dialects differ in escape rules.
- Encoding, connection configuration, and literal modes can differ.
- It is easy to miss a code path.
- It does not solve injection through identifiers/`ORDER BY`.
- It increases the likelihood of bugs on valid data.

Using **parameterized queries** through the standard driver is the default way when inserting **values**. Do not build a custom SQL escape library as a replacement.

### 5.5. `LIKE` searches require attention to wildcards

A query searching for `title` containing `search_text` might use:

~~~sql
SELECT lesson_id, title
FROM lessons
WHERE title LIKE ?;
~~~

Parameterization prevents input from altering SQL syntax, but **`%` and `_` can carry `LIKE` wildcard meaning**. If the application wants literal string matching, wildcards must be escaped according to the **database's `LIKE` and `ESCAPE` syntax**, then the resulting parameter is bound.

Here is the distinction:
- **Injection safety:** Do not let input alter SQL grammar.
- **Search semantics:** Does the user want wildcard or exact substring matching?

The two requirements do not replace each other. Proper parameterization can still return more records than intended if wildcard business semantics are not designed.

### 5.6. `LIMIT`, sorting, and table names

Record count limits can be bound if the driver/DB supports that form, but must be validated first:

~~~python
def validate_limit(raw_limit) -> int:
    if type(raw_limit) is not int:
        raise ValueError("limit must be an integer")
    if not 1 <= raw_limit <= 100:
        raise ValueError("limit out of 1..100")
    return raw_limit
~~~

For column names/directions, do not concatenate raw strings directly. Select from a **fixed list of query structures**. For example, the service code knows three options (`newest`/`oldest`/`title`) upfront and builds SQL from those constants.

### 5.7. Stored procedures are not automatically immune

A stored procedure that takes a parameter and then builds dynamic SQL via string concatenation can still recreate an injection vulnerability. An ORM can also be exploited if the developer uses raw SQL functions or stitches query fragments together from input.

Labels like "ORM" or "stored procedure" do not matter; inspect **the final boundary between query structure and data values**.

### 5.8. Database privileges must still be minimal

Even when a query has a flaw, a DB account allowed only to `SELECT` necessary tables reduces impact compared to an account with full administrative rights.

Principles:
- Separate read and write accounts if the architecture warrants it.
- Do not grant the web service schema migration privileges at runtime if unnecessary.
- Enable query timeouts/limits to reduce the impact of expensive queries.
- Enforce tenant/ownership constraints at the application layer and appropriate DB mechanisms.
- Do not return raw SQL errors with schema/table names to the client.

**Least privilege is an impact-mitigation layer, not a replacement for parameterization.**

## 6. Structurally Valid SQL Queries Can Still Violate Authorization

### 6.1. A valid ID does not mean permission to view

API:

~~~text
GET /submissions/S102
~~~

Suppose `S102` is a submission by learner U99, while the caller is U42. The following query is completely parameterized:

~~~sql
SELECT *
FROM submissions
WHERE submission_id = ?;
~~~

However, if the service does not check ownership/tenant, it can still return U99's submission. This is **broken object-level authorization**, not SQL injection.

### 6.2. Attach scope to the query

A pattern can be:

~~~python
def get_own_submission(conn, submission_id, student_id):
    row = conn.execute(
        """
        SELECT submission_id, lesson_id, status
        FROM submissions
        WHERE submission_id = ?
          AND student_id = ?
        """,
        (submission_id, student_id),
    ).fetchone()
    return row
~~~

`student_id` must come from the **server-authenticated identity**, never trusting a `studentId` field sent by the client if it determines ownership.

### 6.3. Integrity in the database

A lesson completion API must have rules:
- Learners only update their own progress.
- The lesson exists and the learner has access.
- A completion is not counted twice.
- State transitions are valid.
- Final data satisfies invariants.

**Unique constraints, transactions, or compare-and-swap** may be needed. Validation in code before `INSERT` is not enough to prevent races between two concurrent requests.

### 6.4. Transactions do not replace authorization

A `SERIALIZABLE` transaction can very consistently commit an **unauthorized operation** if the business service lacks permission checks. Data integrity and access permissions must be designed independently and then combined.

## 7. NoSQL / Query-Object Injection: JSON Structure Also Has Semantics

### 7.1. JSON is not automatically a harmless value

An API might receive a body:

~~~json
{"email": "learner@example.invalid"}
~~~

However, if the application does not verify that `email` is a **string**, the client can send an **object** containing query engine structure and operators per that interface. If the server passes the raw object directly as a query condition, input data has become **query control structure**.

The issue is not limited to SQL text; it can appear in **APIs that accept structured conditions**.

### 7.2. Error-prone pattern

~~~javascript
// ANTI-PATTERN: client can decide the entire filter structure.
const filter = req.body.filter;
const results = await lessons.find(filter).toArray();
~~~

If business logic only allows searching lessons by `courseId` and `status`, passing an arbitrary filter can expose unpermitted operators, fields, or comparisons. Even when the query engine does not execute JavaScript, **loosening control over filters** still creates risk.

### 7.3. Build filters from verified fields

~~~javascript
function makeLessonFilter(body, authenticatedTenantId) {
  if (
    typeof body !== "object" ||
    body === null ||
    Array.isArray(body)
  ) {
    throw new Error("Invalid request body");
  }

  if (typeof body.courseId !== "string") {
    throw new Error("courseId must be a string");
  }

  if (!["draft", "published"].includes(body.status)) {
    throw new Error("status is not supported");
  }

  return {
    tenantId: authenticatedTenantId,
    courseId: body.courseId,
    status: body.status
  };
}
~~~

The filter object is **created by the server with fixed keys and operators**. Client data enters only checked values. Even so, `courseId`/tenant authorization and size/paging limits must be verified in another layer.

### 7.4. Do not assume a JSON object is a string

If code assumes `email` is a string while the HTTP parser allows objects/arrays, query syntax can change. Fixes:
- JSON schema validating required types at runtime.
- Never using the request body as a raw query.
- Having the server pick allowed fields and simple scalar values.
- Avoiding converting input into another DSL/query string without validation.
- Limiting nesting depth, array length, and permitted operators.

**An API intentionally accepting a query DSL** can still be valid, yet it is a language letting users program queries, requiring an explicit parser, allowlist, query-cost budget, and authorization.

### 7.5. Do not rely on product names

Document databases, search engines, and graph query APIs have many syntaxes. One cannot assume "NoSQL injection always uses the `$` character" or that one specific filter applies to every system.

General principle: **control structure must not come directly from a low-privilege source when the contract allows only data**. When a DSL exists, inspect the AST and permissions of its operations.

## 8. OS Command Injection: Data Fed into a Shell

### 8.1. A shell is a language, not a harmless function call to a program

An operating system allows creating processes to run installed tools. However, a **shell** such as `sh`, Bash, or PowerShell has its own interpretation rules:
- Separating commands and arguments.
- Quoting and escaping.
- Variable expansion and special characters.
- Redirection and pipelines.
- Command substitution in certain syntaxes.
- Executing multiple operations within one expression.

If an application concatenates user input into a **shell command string**, the input can change the command structure the program intended to execute.

### 8.2. Dangerous pattern

~~~python
import os


def inspect_file_unsafe(filename: str) -> None:
    # ANTI-PATTERN: filename is concatenated into shell syntax.
    os.system("file " + filename)
~~~

The program intends to check the file type, yet the `filename` argument can contain characters the shell interprets as control. You do not need to deploy or test attack payloads to recognize the flaw: **the user has the power to affect the program string parsed by the shell**.

### 8.3. Use non-shell APIs and pass structured arguments

A Python pattern with server-determined tool/path:

~~~python
import subprocess
from pathlib import Path


def inspect_file(upload_path: Path) -> str:
    # upload_path must already be assigned by the system,
    # do not use the client's raw filename directly.
    result = subprocess.run(
        ["/usr/bin/file", "--", str(upload_path)],
        shell=False,
        check=True,
        capture_output=True,
        text=True,
        timeout=5,
    )
    return result.stdout
~~~

This approach:
- Does not ask a shell to re-parse a command string.
- Separates the executable name from the argument list.
- Uses a known executable path instead of relying on `PATH`.
- Adds a timeout, checks exit status, and limits functionality.

**Note:** `--` is an end-of-options convention for some programs, **not every program**. You must check what the tool supports. An argument can still be interpreted by the **target program** as an option/path if the wrong interface is used.

### 8.4. Avoid spawning processes when a library exists

If you need to compute a file hash, usually use an in-process library instead of calling a shell:

~~~python
import hashlib


def sha256_file(path: str) -> str:
    hasher = hashlib.sha256()

    with open(path, "rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            hasher.update(chunk)

    return hasher.hexdigest()
~~~

This removes a command injection sink, yet **does not automatically handle path traversal, file permissions, symlinks, giant files, or races**. Each boundary still needs separate checks.

### 8.5. Argument injection differs from shell injection

Even when `shell=False`, if a user-chosen filename starts with a hyphen, a command-line tool may treat it as an **option**. For instance, the tool has an option enabling a special mode; the user can accidentally or intentionally alter behavior.

Measures:
- Generate internal filenames assigned by the server.
- Use `--` when the tool supports it.
- Constrain options from an allowed list.
- Do not let users choose executables, command flags, or working directories.
- Restrict process privileges and resources.

**Not calling a shell** solves one major risk class, yet does not prove every invoked program is safe with every argument.

### 8.6. Running learner code submissions is a different problem

A grading platform may be **intentionally designed to run untrusted code**. Merely switching `subprocess` to `shell=False` is insufficient to protect the host.

An **execution sandbox** model is required:
- Isolate identities/namespaces/containers or stronger isolation mechanisms according to risk level.
- Provide no secrets, tokens, or administrative sockets.
- Cap CPU, RAM, runtime, file descriptors, process count, and disk capacity.
- Block or limit network egress by default as needed.
- Ephemeral filesystem with minimal permissions.
- Do not run learner code inside the high-privilege API process.
- Have a cleanup lifecycle and monitoring.
- Review kernel isolation and container runtime limits.

A sandbox must be **evaluated and configured per the threat model**; merely stating "runs in Docker" does not automatically prove safety for arbitrary code.

## 9. Path Traversal and Filesystem Boundaries

### 9.1. A filename is data; a path is access authority

An API might return a submitted file:

~~~text
GET /attachments?name=solution.pdf
~~~

If the server joins raw input with the storage directory:

~~~python
from pathlib import Path


def open_file_unsafe(root: Path, name: str):
    return open(root / name, "rb")
~~~

then `name` can contain relative segments, absolute paths, or special representations. The API is designed to return files only within the **submission directory**, yet the file operation can escape that scope if uncontrolled.

### 9.2. Use IDs instead of letting the client choose paths

A safer design:

~~~text
GET /attachments/A103

Database metadata:
  assetId = A103
  ownerId = U42
  storageKey = submissions/7f3c...bin
~~~

Flow:
1. Authenticate the caller.
2. Check authorization for asset `A103`.
3. Retrieve authoritative `storageKey` from metadata.
4. Verify `storageKey` belongs to the permitted scope.
5. Open the object/file through a properly scoped API.

The client supplies only an **asset ID**, with no authority to decide physical paths. This lowers risk, though metadata must still be protected and verified.

### 9.3. Path resolution is one step, not everything

If a situation forces accepting a relative path, you must:
- Parse according to operating system syntax.
- Reject absolute paths if disallowed.
- Resolve `..` and special separators.
- Verify the normalized path lies beneath the root directory.
- Handle symlinks/hardlinks, case sensitivity, and mount points.
- Prevent TOCTOU when the path can change between check and open.

Illustrative example in a Python `Path` environment:

~~~python
from pathlib import Path


def resolve_under_root(root: Path, relative: str) -> Path:
    if not isinstance(relative, str) or not relative:
        raise ValueError("Invalid path")

    base = root.resolve(strict=True)
    candidate = (base / relative).resolve(strict=True)

    if not candidate.is_relative_to(base):
        raise PermissionError("Path escapes root directory")

    return candidate
~~~

This function only **checks location at resolve time**. `is_relative_to` exists from Python 3.9 onward; it does not yet handle races if an attacker can swap a symlink after the check. Do not treat this as a complete solution for upload directories that attackers have permission to modify.

### 9.4. Time-of-check to time-of-use (TOCTOU)

~~~text
T1: Server checks that path points inside the allowed directory.
T2: An actor swaps a symlink or file mapping.
T3: Server opens the path by the checked name.
~~~

If the target changed at T2, the opened result can differ from the checked target. For stronger defense in sensitive environments, use **handle-relative/`openat`-like APIs, flags preventing symlink following, filesystem permissions, and OS root confinement**.

More importantly: do not grant attackers permission to alter the **directory structure** that a high-privilege process will read via client-supplied paths.

### 9.5. URL paths and filesystem paths differ

A request:

~~~text
GET /static/lessons/intro.pdf
~~~

passes through the HTTP server, router, and possibly multiple layers of percent decoding. Never assume URL decoding behavior automatically matches filesystem path resolution.

If a proxy uses one representation to decide permission while the backend uses another representation to open a file, a **canonicalization mismatch** can occur. Use a safe framework/static-file handler with a configured root, and do not freely construct file paths from request text.

### 9.6. Uploaded filenames are not storage paths

`originalFilename` is suitable for **display**, not necessarily as the filename used for physical storage. You can:
- Assign a random `assetId` and storage key on the server.
- Store `originalFilename` as validated/bounded metadata.
- Disallow path separator characters.
- Limit length and control characters.
- Encode according to HTML context when displaying.
- Generate safe `Content-Disposition` via an appropriate library when downloading.

A filename valid in one environment is not necessarily valid in another.

## 10. SSRF: The Server Turned into an Unintended HTTP Client

### 10.1. Different from browser access

Suppose a learner enters a URL to generate a reference article preview:

~~~text
POST /link-preview
{"url": "https://example.org/article"}
~~~

If the server fetches **any URL** the client supplies, the server will send HTTP requests from its own network. The server can reach hosts that the user's browser **cannot** access, such as internal services or administrative addresses.

This is a form of **Server-Side Request Forgery (SSRF)**: turning a fetch-on-behalf feature into the ability to control requests from the server.

### 10.2. Trust boundary of SSRF

~~~text
User controls URL
            |
            v
       Preview API
            |
            | outbound HTTP
            v
     Server-side network
         /       \
     Internet    Internal
                   |
                   v
          Sensitive services
~~~

Not every URL is dangerous. The risk is that the server possesses **network reachability and identity** that the client must not freely control.

### 10.3. Layered defense model

- If possible, use a **hostname/service allowlist** that is genuinely required.
- Restrict schemes strictly to HTTPS/HTTP as required, rejecting unsupported schemes.
- Parse URLs with a standard library, not simple regexes.
- Check userinfo, port, host, IP literals, and internationalized hostnames per policy.
- Resolve DNS consistently, checking both the resulting IP address and the actual connection.
- Block loopback, private, link-local, metadata endpoints, and management networks per policy.
- Restrict redirects, and **re-verify every target after redirect**.
- Prevent DNS rebinding by enforcing binding between the **checked IP and the actually connected IP**.
- Set up egress firewall/network policies, and do not grant secrets to the fetcher.
- Limit response size, content type, redirect count, and timeout.
- Do not forward user cookies/tokens or unnecessary internal headers.

**Checking the hostname string before fetching is not enough** if DNS or redirects cause the connection to go to a different address.

### 10.4. DNS resolution and connection are two steps

A common design flaw is:
1. Resolve the hostname and verify the IP is not in a forbidden network.
2. Then the HTTP library resolves the hostname again on its own.
3. DNS results between the two resolutions can differ.

A fetcher with high security requirements must **pin or verify the network address actually connected** via mechanisms supported by the library, while keeping proper TLS hostname and SNI verification. Hacking HTTPS manually by swapping the `Host` header is not a simple or safe solution.

### 10.5. Redirects are also untrusted input

An initial URL pointing to a valid public host can return an HTTP redirect. If the library automatically follows the new address without re-checking, the initial step's allowlist loses meaning.

Policy:
- Either disable redirects.
- Or process each hop with the same validation/egress policy.
- Limit the number of redirects.
- Do not pass sensitive authorization headers to another origin.

### 10.6. Do not fetch URLs when unnecessary

If the goal is only to save a reference article link, the server can **store the validated URL** and let the user's browser open it directly in an appropriate context, instead of downloading content onto the server itself. UI XSS/phishing risks must be examined, yet a server SSRF path is eliminated.

If fetching is mandatory, use an **isolated fetcher with restricted egress and low privileges**, not the same process that has access to the admin database or metadata service.

### 10.7. URL validation differs from authorization

A URL `https://public.example.org` may be syntactically valid yet **not belong to services permitted to fetch**. An internal path may be valid if a service has dedicated operational privileges, yet not every user should be allowed to pass it.

"The URL parses" is validation; "whether the API is permitted to call this host on behalf of the user" is **authorization/capability policy**.

## 11. XSS: Data Interpreted by the Browser as UI Code

### 11.1. Cross-Site Scripting is an output-context flaw

**XSS (Cross-Site Scripting)** occurs when untrusted content is placed into a webpage in a context that causes the browser to **interpret it as active structure or code** rather than text data.

For example, the application wants to display a learner's comment. If code puts the comment into the DOM via an API that interprets HTML without proper protection, the input can be treated as markup.

### 11.2. Dangerous case in JavaScript

~~~javascript
// ANTI-PATTERN: learner text is parsed as HTML.
const comment = response.comment;
document.getElementById("comment").innerHTML = comment;
~~~

The problem is that **`innerHTML`** parses markup, while the business requirement only wants to display text.

### 11.3. Simple approach: `textContent`

~~~javascript
const comment = response.comment;

if (typeof comment !== "string") {
  throw new Error("Comment must be a string");
}

document.getElementById("comment").textContent = comment;
~~~

`textContent` sets content as plain text without interpreting it as HTML tags. However, if the application truly needs to support rich text, it must design a **permitted markup language** and an appropriate processor; you cannot simply replace every place with `textContent` and still expect formatting to work.

### 11.4. Stored, reflected, and DOM-based XSS

- **Stored XSS:** Content is persisted (e.g., comments, bios) and then displayed to many people in an unsafe context.
- **Reflected XSS:** Content from a request is returned immediately inside an unsafe HTML response.
- **DOM-based XSS:** Client-side JavaScript reads an untrusted source and puts it into an unsafe DOM sink.

The categories can overlap. Classification helps locate **entry points and interpretation sites**, rather than three completely independent causes.

### 11.5. HTML text, HTML attribute, JavaScript, URL, and CSS are different contexts

| Sink | Example | Preferred defense |
| --- | --- | --- |
| HTML text node | Title inside `<p>` tag | HTML text escaping or `textContent` |
| HTML attribute | `alt`, `title` | Attribute encoding and appropriate attribute DOM APIs |
| URL attribute | `href`, `src` | Validate scheme/origin and set attributes safely |
| JavaScript source | Inline script, event handler | Do not embed data directly into JS code |
| CSS/style | Style values | Accept only permitted types/values, avoid arbitrary CSS concatenation |
| Raw HTML | Rich text editor | Maintained sanitizer with strict allowlist configuration |

An HTML text escape function is **not** automatically safe for every URL or JavaScript string. Minimize the number of sinks that allow code interpretation.

### 11.6. Frameworks auto-escape, yet have dangerous escape hatches

Many modern template frameworks escape variables in HTML text/attributes by default. Nevertheless, there are still:
- Raw HTML directives.
- Unsafe DOM APIs.
- HTML portions built via arbitrary string concatenation.
- Disabling autoescape or incorrectly marking content as trusted.
- Third-party widgets/plugins.
- Rendering Markdown to HTML via a pipeline lacking a proper sanitizer.

Do not rely on "our framework stops XSS automatically" and ignore code spots that **deliberately turn off protective mechanisms**.

### 11.7. Content Security Policy is an additional layer

**CSP (Content Security Policy)** can restrict permitted script sources and how scripts execute. It is useful in a defense-in-depth strategy, yet:
- Misconfiguration can render it nearly ineffective.
- Some web features require careful tuning.
- CSP does not turn HTML injection back into plain text data.
- Other flaws such as data exfiltration through legitimate app features can still exist.

**Context-appropriate output encoding/sanitization remains the primary defense**, while CSP is an additional layer.

### 11.8. An educational scenario

An instructor enters a lesson description with math symbols like:

~~~text
While x < 5 and y > 0, the loop continues.
~~~

The application must render `<` and `>` as text characters, without accidentally turning them into markup or losing content. If users choose rich text, the system must render Markdown/HTML according to a permitted set of structures and **not allow content to be interpreted as script**.

Preventing XSS properly does not mean **banning learners from learning about HTML/JavaScript** in lesson content.

## 12. Template Injection: Data Evaluated as Expressions

### 12.1. A template engine is a mini interpreter

Many systems generate emails, HTML pages, or reports from templates:
- Templates are configured by developers.
- User data is passed into template **variables**.
- The template engine uses syntax for loops, conditionals, formatting, or calling certain functions.

If a user can control the **template source code**, the engine may evaluate that syntax with the application's privileges. This is the **Server-Side Template Injection (SSTI)** risk class when templates execute on the server.

### 12.2. Two different designs

Principle-level dangerous pattern:

~~~python
# ANTI-PATTERN: using user input as template source.
template_source = request_data["message"]
template = template_engine.from_string(template_source)
return template.render(server_context)
~~~

In an engine environment with powerful expressions, the user can control the **code portion that gets interpreted**. Impact depends on the template engine's privileges, exposed objects, and the actual sandbox.

Better pattern:

~~~python
# TEMPLATE_CODE is an application-owned, reviewed template.
# message goes solely into the data context.
template = template_engine.get_template("notification.html")
return template.render(message=validated_message)
~~~

Here, the template structure is fixed and `message` is a value. In addition, **autoescaping and proper HTML rendering policies** must be enabled if output is HTML.

### 12.3. Template injection differs from XSS

- **SSTI:** The server template engine interprets data as template code.
- **XSS:** The user's browser interprets data as active code/markup.

One string can cause issues at both layers if the rendering pipeline is flawed. Preventing XSS in the browser does not automatically make SSTI safe on the server, and vice versa.

### 12.4. Do not treat "sandbox mode" as an absolute guarantee

A template engine may offer a sandbox, yet you must know exactly:
- Which methods/objects are exposed.
- Whether it has filesystem/network read access.
- Whether there are loop, depth, and render-time limits.
- Whether rendering massive amounts of data can cause DoS.
- Whether the engine version has known vulnerabilities needing patches.

If business logic only needs variables like `name`, `courseTitle`, and `dueDate`, the lower-risk solution is **selecting a fixed template** rather than letting users submit template code.

### 12.5. Expression languages in filters and workflows are similar

A system might let administrators set rules:

~~~text
score >= 80 AND attempts <= 3
~~~

This is an **expression language**. If genuinely needed, it should have:
- Clear grammar and parser.
- An AST permitting specific operators.
- Type checking and complexity limits.
- No `eval` on raw strings or unrestricted reflection.
- No exposing full runtime objects.
- Authorization for who may create/edit/apply rules.
- Tests for malformed and resource-intensive inputs.

**Renaming "script" to "configuration expression" does not inherently make execution less risky.**

## 13. Header Injection, Log Injection, and Malformed Responses

### 13.1. HTTP headers have their own structure

An HTTP response contains status, header fields, and body. If an application constructs raw headers from input, newline/control characters can alter header boundaries on vulnerable stacks.

For example, a file download feature wants to set:

~~~text
Content-Disposition: attachment; filename="lesson.pdf"
~~~

If a user-supplied filename is concatenated raw into the header string, the application can break encoding and delimiter semantics.

### 13.2. Use framework header APIs

Do not construct a raw HTTP response string manually. You should:
- Use the framework's header-setting API.
- Use a standard library to build safe `Content-Disposition` per rules supporting Unicode names.
- Reject filenames containing control characters or abnormal lengths.
- Choose `Content-Type` from a verified file type.
- Set appropriate download policies; do not let filenames control status or other headers.

Even framework APIs must be used properly: pick header names from code, never letting the client submit an arbitrary header object to attach to the response.

### 13.3. Logs are also an interpreted sink

A log line typically has structure:

~~~text
2026-11-29T09:00:00Z INFO requestId=R7 user=U42 action=view_lesson
~~~

If a user string contains newlines or control characters and is concatenated raw, it can forge logs pretending to be multiple events or break the format.

Weak pattern:

~~~python
logger.info("Login failed for user=" + username)
~~~

Do not print an uncontrolled `username` directly into a plain-text log format, especially when the log parser treats newlines as new records.

### 13.4. Structured logging

~~~python
logger.info(
    "Login failed",
    extra={
        "event": "login_failed",
        "request_id": request_id,
        "user_ref": safe_user_ref,
    },
)
~~~

Depending on the logging library, structured fields must be **serializable and properly encoded** when output to JSON or other log sinks. Do not put passwords, full session tokens, or private submission content into logs merely for debugging.

The goal is that **client-controlled data cannot be written as a new log record or log-viewer control syntax**.

### 13.5. Log injection can lead to XSS in log viewers

If a log dashboard renders raw fields as HTML instead of text, injected log content can become XSS. Data that passed through a **logger** does not become trusted to render.

Protection is needed at **both where logs are written and where logs are read**.

### 13.6. HTTP `Host`, `Forwarded`, and proxy headers

A server behind a reverse proxy may use `Host` or `Forwarded`/`X-Forwarded-*` to construct absolute URLs in emails/reset links. These headers can be spoofed if the system trusts them without knowing **which proxies are permitted to set them**.

Measures:
- Configure a canonical public origin.
- Trust forwarding headers only from authenticated/configured proxies.
- Validate host/port at ingress and service.
- Do not put client-supplied `Host` directly into sensitive emails.
- Do not determine user permissions from headers editable by the client.

The consequence can be generating wrong/unwanted links, not necessarily only character injection.

## 14. CSV/Formula Injection and Data Exported to Other Tools

### 14.1. CSV does not mean plain text only when opened in a spreadsheet

An API exports learning results as CSV:

~~~text
student_name,score,note
An,95,Completed well
Binh,88,Submitted
~~~

If a user-controlled field starts with characters that spreadsheet software recognizes as a **formula**, when an administrator opens the file, the data can be processed differently from the plain-text intent.

This is the **CSV/formula injection** problem class, because the environment opening the file has its own **interpretation language**.

### 14.2. Proper CSV quoting is not enough for formula safety

CSV quoting rules preserve fields containing commas, quotes, and newlines. However, a properly quoted CSV field can still be **recognized as a formula** by a spreadsheet after parsing depending on the application.

Separate:
- **CSV syntax escaping:** Correct delimiters and quotes.
- **Formula safety:** When opened with a spreadsheet, which fields must be treated as literal text.
- **Privacy/authorization:** Does the file contain results only for learners permitted to be exported?

Do not say "we use `csv.writer` so we don't need to worry about formulas."

### 14.3. Defend according to export purpose

- If data must be text, generate **XLSX with text cell types** via a supporting library and verify how the target software handles it, or use text-protection mechanisms of the CSV pipeline tested against target spreadsheets.
- For CSV, examine leading characters/whitespace in fields, formats easily interpreted as formulas, and how applications import/display them.
- Do not let learner content become an executable formula if business logic only wants text.
- If deliberate formulas must be supported, separate **roles permitted to create formulas** from learner data.
- Test the export–open–save–re-import cycle, because some applications alter content/encoding.

One protection method (such as prepending a prefix character for text) can affect data preservation and portability. **There is no single CSV text solution safe for every spreadsheet/importer**.

### 14.4. Export is a trust boundary

Learner-entered information is written into the database, then staff download the CSV and open it in another program. At export time, **database text becomes input to the spreadsheet** with a new interpretation syntax.

This illustrates the general rule: **validation at input time cannot predict every future sink**; every export/import point crossing an interpreter must have context-specific rules.

## 15. Deserializing Untrusted Data

### 15.1. Parsing data differs from executing objects

A program receives bytes and turns them into values. Two kinds of mechanisms can be very different:

- **Data parser:** Reads JSON into numbers, strings, lists, objects per schema.
- **Powerful object deserializer:** Can reconstruct arbitrary objects, invoke constructors/hooks, or trigger dangerous capabilities depending on the framework.

If a system receives an untrusted blob and feeds it to a deserializer capable of execution or instantiating arbitrary types, data can influence **unintended program behavior**, not merely create an object.

### 15.2. JSON does not replace a schema by itself

~~~json
{
  "studentId": "U42",
  "lessonId": "L10",
  "completed": true
}
~~~

A JSON parser only proves the text can be represented as a valid JSON structure. It **does not prove**:
- `studentId` is the authenticated student.
- `lessonId` exists or the learner is enrolled.
- `completed` was set by an authorized server.
- Extra fields like `adminApproved` or `score` are absent.
- Size, array depth, and numeric format are within limits.

Runtime schema validation and authorization are still required.

### 15.3. Avoid deserializing untrusted objects with powerful execution mechanisms

Python example: `pickle` is designed to serialize Python objects, and is **unsafe for unpickling bytes from untrusted sources** because the protocol can trigger behavior beyond reading pure data.

Defensive patterns:
- Do not accept `pickle` from requests/webhooks/file uploads.
- Use JSON or a data format with an appropriate parser and schema validation.
- If complex formats are needed, accept only from authenticated sources with a threat model; do not assume signatures alone suffice if keys and processing chains can be exposed.
- Do not pass user content into evaluation/reflection mechanisms able to create arbitrary objects.
- Keep parser/deserializer libraries updated and cap resources.

### 15.4. XML and XXE

Some XML parsers can process **external entities**, DTDs, or fetch external resources. If an endpoint allows untrusted XML to trigger these features, the parser can read files or make unintended network requests, depending on engine/configuration.

Measures:
- Disable external entity resolution and DTDs when unnecessary.
- Use parsers/configurations recommended for untrusted data.
- Do not trust old version defaults.
- Set limits on size, depth, and total entity expansion.
- Do not grant broad filesystem/network privileges to the parser.
- Use XSLT or advanced processing features only when needed and controlled.

**XXE is not a generic name for all XML bugs**; it relates to entity/external-source processing features in parsers that support them.

### 15.5. YAML parsers also have different modes

YAML supports rich structures and some libraries can use tags/custom constructors to instantiate objects. When reading user YAML, select a **safe loader** or parser restricting data types to what is needed per the library used.

Conceptual example with PyYAML:

~~~python
import yaml


def parse_user_settings(text: str):
    data = yaml.safe_load(text)

    if not isinstance(data, dict):
        raise ValueError("YAML must be an object")

    allowed = {"theme", "language"}
    if set(data) - allowed:
        raise ValueError("Unsupported fields present")

    return data
~~~

This snippet is not yet sufficient for a production API: it needs deep validation, size limits, alias/depth handling per library, type checks, and domain constraints. However, it shows **not using a loader capable of instantiating arbitrary objects for external input**.

### 15.6. Deserialization can cause DoS without running commands

A parser can exhaust CPU/RAM if:
- Documents are nested too deeply.
- Data is extremely large.
- There are too many fields/array elements.
- There is excessive alias/reference expansion.
- Processing algorithms have poor time complexity.
- Structures cause deep recursion and stack overflow.

Cap **byte size, object depth, item count, parse time, and memory** appropriately. Choosing a "non-code-executing data format" does not eliminate denial-of-service possibilities.

## 16. Runtime Schema Validation: TypeScript and Python Do Not Substitute

### 16.1. TypeScript type annotations do not check JSON at runtime

A common mistake:

~~~typescript
type SubmissionRequest = {
  lessonId: string;
  language: "python" | "javascript";
};

async function handler(req: any) {
  const body = req.body as SubmissionRequest;

  // body has a compile-time type, yet the actual payload is unvalidated.
  return processSubmission(body.lessonId, body.language);
}
~~~

A type assertion only helps the compiler; it does not make JSON sent over the network automatically satisfy the contract. At runtime, `lessonId` can still be an array, `null`, or an object.

### 16.2. Illustrative runtime guard

~~~typescript
type SubmissionRequest = {
  lessonId: string;
  language: "python" | "javascript";
};

function parseSubmission(body: unknown): SubmissionRequest {
  if (
    typeof body !== "object" ||
    body === null ||
    Array.isArray(body)
  ) {
    throw new Error("Body must be an object");
  }

  const record = body as Record<string, unknown>;
  const lessonId = record.lessonId;
  const language = record.language;

  if (
    typeof lessonId !== "string" ||
    lessonId.length < 1 ||
    lessonId.length > 80
  ) {
    throw new Error("Invalid lessonId");
  }

  if (language !== "python" && language !== "javascript") {
    throw new Error("language is not supported");
  }

  return {lessonId, language};
}
~~~

This is a small parser for two fields. In large systems, a maintained schema validation library can be used, yet you must still check **submission authorization, code size, quota, lesson version, and sandbox** at the corresponding steps.

### 16.3. Python annotations also do not automatically verify requests

~~~python
def create_submission(lesson_id: str, attempts: int):
    ...
~~~

`str`/`int` are **annotations**; standard Python does not enforce that network data matches types when calling a function. A parser/validator is needed at the request boundary.

A design principle:
- Treat external payloads as **unknown/untrusted**.
- Parse/validate once through a boundary adapter.
- Construct internal types with clear invariants.
- Business functions use only types already validated within their scope.
- Re-verify when data enters another boundary with different requirements.

### 16.4. Schema validation libraries do not replace authorization

Suppose a request is valid:

~~~json
{
  "studentId": "U99",
  "lessonId": "L10",
  "completed": true
}
~~~

If the authenticated caller is U42, the schema is valid yet **`studentId` does not belong to the caller**. Derive identity from the authenticated context or perform specific permission checks.

A validation library does not know who the owner is unless given proper business context.

### 16.5. Mass assignment

If the server applies a raw JSON body straight onto a database entity:

~~~javascript
// DANGEROUS PATTERN: every field the client sends can enter the entity.
await users.updateOne({_id: userId}, {$set: req.body});
~~~

then the user can try updating fields meant to be changed only by the server, such as `role`, `verified`, or `billingStatus`. No SQL injection bug is needed for **mass assignment** to happen.

Build allowed objects from an allowlist:

~~~javascript
function editableProfileFields(body) {
  const result = {};

  if (typeof body.displayName === "string") {
    result.displayName = body.displayName;
  }

  if (typeof body.locale === "string") {
    result.locale = body.locale;
  }

  return result;
}
~~~

This snippet illustrates field selection only. Length limits, enum/format checks, missing/null field handling, and validation must be added; **never use `body` directly as an update object**.

### 16.6. Unknown fields: reject or ignore?

There are two policies:
- **Reject unknown fields:** Helps detect contract-violating clients and prevents unexpected fields from affecting future code.
- **Ignore unknown fields:** Useful for certain schema-evolving protocols, yet can mask bugs/misconfigurations.

Choose intentionally per API. For sensitive operations or profile updates, **rejecting** usually lowers mass-assignment risk; for events with compatibility mechanisms, another strategy may be needed.

### 16.7. Error messages also need to be safe

A useful validation error:

~~~json
{
  "code": "INVALID_ARGUMENT",
  "field": "durationMinutes",
  "message": "Must be an integer from 1 to 600"
}
~~~

There is no need to return:
- Raw SQL queries.
- Stack traces with server paths.
- Database passwords/tokens.
- Private fields not belonging to the caller.
- Entire payloads containing sensitive data.

Detailed debugging information can reside in **protected internal logs**, with redaction and request ID.

## 17. Unicode, Normalization, and Multiple Representations of the Same Data

### 17.1. Visually identical strings with different bytes

In Unicode, an accented character can be represented as a **precomposed code point** or a combination of base character + combining mark.

Intuitive example: the letter `"é"` can have multiple valid Unicode representations for nearly identical visual appearance.

If a system validates a username before normalization, yet looks up the user after normalization, the two steps can **make different decisions**. Not every type of identifier may be normalized by the same rules.

### 17.2. Do not use NFC and NFKC arbitrarily

- **NFC:** Normalization by canonical composition.
- **NFKC:** Compatibility normalization, which can turn visually/semantically distinct characters into compatible equivalents.

NFKC may fit certain matching/search problems, yet also **erases distinctions** between characters the application wants to preserve. Do not apply one global rule across passwords, human names, course codes, paths, and artistic text.

### 17.3. Case folding and locale

Converting to lowercase/casefold to compare identifiers can differ across languages or Unicode standards. If login IDs are case-insensitive, define:
- The exact canonicalization method.
- Which form the identifier is stored in.
- Which form uniqueness is compared against.
- How newer Unicode versions are handled.
- Whether display names may differ from usernames.

A system checking uniqueness on raw bytes while logging in via casefold can cause **identifier collisions**.

### 17.4. Confusable characters

Some characters from different scripts look alike yet have distinct code points. That can cause:
- Spoofed account names.
- Confusing domain names.
- Identifiers resembling permitted names.
- Allowlist policies based on visual appearance rather than actual codes.

For security-sensitive identifiers, define specific recognition/display policies and consider appropriate **Unicode security profiles**, rather than merely trimming and lowercasing.

### 17.5. Percent encoding and multiple decoding passes

A URL may contain percent-encoded characters. If a proxy checks the path in one form while the server decodes it again, two tiers can interpret the path differently.

Principles:
- One authoritative parsing/canonicalization point.
- Validate the exact representation used at the sink.
- Do not loop decoding unboundedly.
- Do not mix byte paths, URL paths, and filesystem paths.
- Test encoded/decoded forms and Unicode edge cases.

**"Validated" only has meaning when knowing exactly which representation was checked and where it will be used.**

### 17.6. Length: bytes, code points, or graphemes?

A display name can have:
- A UTF-8 byte count.
- A Unicode code point count.
- A visible grapheme cluster count.

All three numbers can differ. If the DB has a byte-limited column while the UI only counts visible characters, size errors can occur.

The contract should specify:
- Max bytes in storage/transport.
- Max characters or graphemes for UX if needed.
- Handling combining marks and emoji.
- Bounds on both normalized form and raw input.
- Avoiding slicing a string in the middle of a UTF-8 sequence.

### 17.7. Passwords are not display names

Do not apply all normalization/trimming to passwords without a published standard: silently altering characters can lock users out and shrink the value space.

Password storage also needs **salted password hashing with a dedicated algorithm**, not plain SHA-256 and not an escaping string. This is a separate authentication topic, yet directly relates to not altering the meaning of input data.

### 17.8. Normalization should be part of the contract

A clear pipeline:

~~~text
Raw bytes
    |
    v
Decode per supported encoding
    |
    v
Parse per protocol
    |
    v
Canonicalize per field policy
    |
    v
Validate type/bounds/domain
    |
    v
Authorize per business context
    |
    v
Pass data value through safe API to sink
~~~

Actual order may need checks **before decoding** against oversized payloads; it does not mean always canonicalizing every field before every check. What matters is that **the order is defined, tested, and never re-parsed differently afterward**.

## 18. File Upload: Multiple Boundaries in One Feature

### 18.1. File upload is more than name and bytes

A file upload request can contain:
- Client-set `filename`.
- Client-declared `Content-Type`.
- Extension.
- Raw bytes.
- Image/video/PDF metadata.
- An archive containing multiple files.
- Content that may be source code, scripts, or binary structures.

These values are **not self-validating**. A file with `.png` extension is not guaranteed to be a valid PNG image, and a valid image can still trigger bugs in an image-processing library if the library has vulnerabilities.

### 18.2. Do not use client-sent MIME types as proof

A request may declare:

~~~text
Content-Type: image/png
filename: avatar.png
~~~

yet the bytes are not PNG. The server should:
- Allow only file types genuinely required by business logic.
- Check upload size before and during reading.
- Identify file format using appropriate parsers/magic bytes.
- Parse/decode in a restricted environment when needed.
- Reject invalid or unsupported types.
- Not assume checking a few leading bytes proves the entire file is safe.

### 18.3. Assign storage names from the server

Instead of:

~~~text
/uploads/<originalFilename>
~~~

use:

~~~text
storageKey: uploads/tenant-T1/f2/7b3f...data
originalFilename: assignment.pdf  (metadata)
ownerId: U42
contentType: application/pdf
sizeBytes: ...
status: scanning | accepted | rejected
~~~

`storageKey` should be system-generated, namespace-scoped, and never use raw paths from the client. `originalFilename` is kept for display/download, yet **properly encoded in HTML/HTTP headers**.

### 18.4. Upload and extraction limits

A small compressed archive can contain very large uncompressed data or thousands of files. Uncontrolled extraction can:
- Exhaust disk space.
- Exhaust CPU/RAM.
- Create files outside the target directory if entry paths have relative meaning.
- Create symlinks or special entries.
- Exceed the tenant's quota.

Policies must limit:
- Compressed and uncompressed sizes.
- Number of files/entries.
- Directory depth.
- Appropriate maximum compression ratio.
- Path and symlink rules.
- Extraction time/CPU.
- Filesystem permissions and quotas.

**Checking that a ZIP file has the right extension does not prevent "zip bombs" or archive path traversal.**

### 18.5. Handling untrusted PDFs, images, and videos

Media-parsing libraries can have bugs in parsers/codecs. A system needs to:
- Update libraries and the operating system regularly.
- Run conversions in a separate low-privilege process.
- Cap resources and egress.
- Grant no database credentials to workers.
- Have timeouts, retry budgets, and dead-letter/quarantine.
- Handle files with many pages/frames/large image dimensions.
- Consider scanning per risk policy.

Do not run all conversions inside high-privilege web workers.

### 18.6. Metadata and access permissions

An attachment belonging to learner U42 must not be returned to U99 just because U99 guesses the asset ID. You need:
- Authorization by owner/tenant/lesson.
- Expiring download URLs or proxy access per contract.
- Not placing private files in public web directories.
- Controlling caching/CDN.
- A process for revoking access or deletion.

Renaming files to UUIDs **is not an authorization mechanism**.

### 18.7. Download response

When serving files:
- Choose an appropriate and verified `Content-Type`.
- Set `Content-Disposition: attachment` for content types that should not run in the browser.
- Set `X-Content-Type-Options: nosniff` when appropriate.
- Do not splice raw filenames into HTTP headers.
- Control size and streaming.
- Protect access permissions on each request or signed URL per design.

If an HTML file uploaded by a learner is served on the same origin as the main application and rendered as a webpage, it can become an XSS surface or hijack UI privileges. **Origin isolation** can be an important safeguard for uploaded content.

### 18.8. Two states: "received" and "finished processing"

An API can:
1. Receive the raw file into staging.
2. Check quota and metadata.
3. Scan/parse/convert.
4. Persist content durably into object storage.
5. Record metadata transaction.
6. Allow usage.

If step 3 is incomplete, the UI should not say the file is **safe and ready to publish**. Use pending/accepted/rejected states, and have cleanup when failures occur between object storage and DB.

## 19. Data from Webhooks, Queues, and External APIs

### 19.1. "Sent by a third party" does not mean we have verified it

A payment or enrollment notification webhook may contain:

~~~json
{
  "eventId": "E204",
  "type": "payment.confirmed",
  "studentId": "U42",
  "courseId": "C7"
}
~~~

If the API sees valid JSON and updates enrollment directly, another party could send a similar payload if the endpoint is unauthenticated.

Required:
- Verify message signature or mTLS/token per provider contract.
- Check timestamp/nonce or replay protection if the protocol provides it.
- Verify raw bytes/signature per the specified canonicalization.
- Validate event schema and event type.
- Idempotency by event ID.
- Verify the relationship between the event and authoritative business state.

### 19.2. A valid signature does not mean a valid operation

What if a webhook has a correct signature yet reports a completed payment ID for a different order? The system needs to:
- Match `orderId`, amount, currency, tenant, and expected state.
- Verify idempotency and state transitions.
- Not accept a field `"studentIsAdmin": true` just because it is inside the event.
- Not allow stale events to overwrite newer state.
- Audit and handle out-of-order events.

**Sender authentication** and **business content validation** are two different layers.

### 19.3. Queue messages can also be malformed or replayed

A consumer reading messages from a queue can receive:
- Duplicate messages due to at-least-once delivery.
- Late-arriving messages.
- An older schema version.
- Wrong data types.
- References to deleted records.
- Data originating from users that passed through multiple services.

Therefore consumers also need validation and **idempotent processing**; do not assume queue contents are completely trusted data.

### 19.4. TOCTOU across DB state

An event says "the learner is eligible for a certificate." If the system relies solely on the event without checking constraints at issuance time, state changes or duplicate events may exist.

A design typically requires **unique constraints and transactions** where certificates are issued. An event is information to trigger processing, not necessarily unlimited decision authority.

### 19.5. Signing keys and rotation

If using HMAC:
- Store secrets in a secret manager/protected environment variable, not hardcoded in the repository.
- Compare MACs using an appropriate **constant-time comparison** mechanism to reduce timing leaks.
- Perform versioned key rotation.
- Define an acceptance window for old keys.
- Do not log signature secrets or raw authentication tokens.
- Check provider documentation carefully for the canonical payload and headers to sign.

**Do not invent your own signature algorithm** by arbitrarily concatenating strings and comparing them as plain text.

## 20. Parser Differentials, Protocol Confusion, and Multi-Layer Boundaries

### 20.1. A request can be parsed multiple times

~~~text
Client HTTP request
       |
       v
Reverse proxy / CDN
       |
       v
API Gateway
       |
       v
Framework HTTP parser
       |
       v
Application body parser
       |
       v
Database / template / downstream service
~~~

If two components disagree on:
- The boundaries of a request.
- Duplicate headers.
- `Content-Length`/`Transfer-Encoding`.
- Percent-decoding.
- Header whitespace.
- Duplicate JSON fields.
- Case normalization or Unicode.

then a check in an earlier layer may **not protect the same structure** that a later layer actually processes.

### 20.2. HTTP request smuggling at a conceptual level

Some bug classes occur when a proxy and backend **interpret request boundaries differently**. For example, parsers handling body lengths or framing inconsistently can cause requests to be attached to the wrong session/authorization.

General defenses:
- Use updated proxies/backends.
- Normalize/reject ambiguous framing.
- Do not allow conflicting headers to be handled arbitrarily.
- Run integration tests on the exact proxy/server combination.
- Do not write your own HTTP parser without strong reason and verification capability.
- Monitor abnormal protocol errors.

This lesson does not provide exploit procedures for request smuggling; the goal is to understand that **the same byte stream can be interpreted differently by different parsers**.

### 20.3. Duplicate JSON keys

An object can contain the same key name twice at the JSON text level. One parser might keep the first value, another keeps the last value, or rejects it.

If the gateway checks the first value while the backend uses the last value, security decisions can diverge.

Choose one policy:
- Reject duplicate keys on sensitive fields or the entire object.
- Or ensure one shared parser/canonical form and do not reparse under different rules.

Do not rely on the assumption "every JSON parser handles duplicate keys the same way."

### 20.4. Numbers and precision

JSON numbers can be represented differently across languages/drivers. A large integer can exceed the precision limit of IEEE-754 binary64 when entering JavaScript.

If an identifier or monetary amount is parsed as floating-point and then re-serialized, it can be altered:
- Number rounding.
- Wrong comparisons.
- Signature mismatch.
- Looking up the wrong ID.

For large identifiers, use strings per contract; for money, use decimal/integer smallest units within an appropriate range and validation. **Do not assume an arbitrary JSON number always stays unchanged across every stack**.

### 20.5. Define a canonical representation for signatures

When signing a JSON request:
- Sign raw bytes or canonical JSON?
- Do field order/whitespace matter?
- How is Unicode normalization handled?
- Are duplicate keys permitted?
- How are timestamps and encodings specified?

If sender and receiver serialize differently, signatures can fail or inconsistent interpretation paths can appear.

Do not merely say "hash of the JSON" without specifying **the exact byte sequence being hashed**.

### 20.6. Filtered content still needs protection at the final sink

Suppose the gateway blocks script tags on the `comment` field. Afterward, the backend uses `comment` in:
- A SQL query.
- An HTML page.
- A CSV export.
- An email subject.
- Logs.
- An AI prompt.

Each sink has its own **language and control capabilities**. Filtering HTML at the gateway does not solve SQL, CSV, log, or prompt injection. The good approach is **eliminating interpretation opportunities at the sink**, not expecting one input filter to solve every destination.

## 21. ReDoS, Computational Resources, and Valid Data Causing Overload

### 21.1. Regex is also an interpreter

Some regular expressions have backtracking patterns leading to rapidly growing processing time on certain inputs. If an API runs complex regexes on user-controlled strings, **Regular Expression Denial of Service (ReDoS)** can occur.

Lessons:
- Do not use complex regexes to parse structures needing a real parser.
- Choose a regex engine with an appropriate cost model.
- Avoid nested ambiguity and test on long/abnormal strings.
- Limit input length before matching.
- Have timeouts/CPU budgets when the environment supports them.

A regex "used only for validation" can still cause DoS if it runs too expensively.

### 21.2. Computational complexity is a security requirement

An API receiving a list of n elements and comparing each pair has cost:

\[
O(n^2).
\]

If n increases from 100 to 10,000, the number of pairs can grow dramatically. **Properly typed** input still causes overload if there is no cardinality limit.

Examples:
- Uploading an overly large JSON array.
- Querying a graph with unbounded depth.
- Regex on a long string.
- An image with very large pixel dimensions.
- A compressed archive with an abnormal decompression ratio.
- A search query requiring sorting over many millions of records.

### 21.3. Per-request resource budgets

A system can enforce:
- Maximum body bytes.
- Maximum number of elements.
- Maximum nested depth.
- Maximum results/page.
- Database statement timeout.
- CPU/time budget for jobs.
- Memory/heap budget for parsers.
- Path length/traversal limits.
- Redirect count and response bytes when fetching URLs.

Numbers must come from **workload, SLOs, and system capacity**, not inventing a universal threshold. Place limits at multiple layers because one layer might be bypassed or handled wrongly.

### 21.4. Rate limiting differs from validation

Completely valid input where one user calls an API 100,000 times/second can still cause overload. Rate limiting, quotas, concurrency limits, and backpressure curb **frequency** abuse, whereas validation checks **the content of one request**.

A per-user rate limiter is only useful if user identity is authenticated and the counter mechanism is consistent enough for the goal. If the API is public, supplementary strategies by network, token, behavior, and anti-abuse mechanisms may be needed.

### 21.5. Timeouts do not always cancel work in lower layers

An HTTP handler timing out while a database query or image conversion process keeps running can continue consuming CPU/disk. You need:
- Cancellation propagation when supported.
- Process group cleanup for jobs.
- DB statement timeouts.
- Worker leases/deadlines.
- Ensuring resource cleanup on error.
- Observing orphaned tasks after request timeout.

**Returning 504 to the client does not automatically free every resource the request created.**

### 21.6. Error responses when limits are exceeded

An API can return:
- 400/422 for data violating the contract.
- 413 for body exceeding policy size.
- 429 for rate limit.
- 503 when the service is overloaded.
- 504 on gateway timeout.

These codes depend on design/proxy and are not security guarantees on their own. Messages must be clear, leak no sensitive info, and avoid triggering retry storms when clients automatically retry.

### 21.7. Trading off "fail fast" and user experience

Rejecting an over-quota file early can be better than receiving the entire file before reporting an error. However, if a validation requires decoding all data, you must still balance:
- Scan cost.
- Streaming capability.
- Accuracy.
- User experience.
- Data retention/deletion rules.
- Severity of downstream sinks.

The goal is **setting resource-limit boundaries before operations capable of causing major waste**.

## 22. Taint Analysis: Tracking Data from Source to Sink

### 22.1. The concept of taint

**Taint analysis** is a method of marking or inferring data originating from untrusted sources and tracking it through transformations, thereby determining whether that data reaches a **sensitive sink** lacking an appropriate protective boundary.

A data-flow graph:

~~~text
req.query.search  [untrusted]
        |
        v
search.trim()
        |
        v
formatSearchTerm(...)
        |
        v
string concatenation
        |
        v
database.execute(sql_text)  [SQL sink]
~~~

If data enters SQL text via string concatenation, this is a **flow needing review**. If `search` is passed through a bind parameter, analysis can mark the data as safely handled at that sink — yet validation/authorization per business rules are still needed.

### 22.2. Taint is a context-dependent property

A value escaped for HTML text **does not become "trusted for SQL"**. Conversely, SQL parameterization does not make that string safe to render into the DOM via `innerHTML`.

Do not use a global boolean like:

~~~text
isSafe = true
~~~

to express that data is safe for **every context**. Protective measures only have meaning for their corresponding language or sink.

### 22.3. Data flow across multiple functions

~~~python
def get_keyword(request):
    return request.args.get("q", "")


def normalize_keyword(q):
    return q.strip()


def build_query_unsafe(q):
    return "SELECT * FROM lessons WHERE title='" + q + "'"


def route_unsafe(request, db):
    keyword = normalize_keyword(get_keyword(request))
    return db.execute(build_query_unsafe(keyword))
~~~

`strip` only removes whitespace; **it does not separate data from SQL grammar**. Taint analysis needs to trace from `get_keyword` through `normalize` to `build_query_unsafe` and the sink.

### 22.4. Fix at the location with specific semantics

~~~python
def search_by_title(request, db):
    q = request.args.get("q", "")

    if not isinstance(q, str) or len(q) > 200:
        raise ValueError("Invalid q")

    return db.execute(
        "SELECT lesson_id, title FROM lessons WHERE title = ?",
        (q,),
    )
~~~

This function uses parameterization for the **value `q`**, and has length/type validation. If the API needs substring search, use a `LIKE` query with wildcard escaping per specification. If authorization is needed, add tenant/visibility filters obtained from the authenticated session.

### 22.5. Sources are treated as untrusted by trust boundary

Static analysis tools can recognize:
- `req.query`, `req.body`, `req.headers`.
- File/read streams.
- Environment variables or config under the applicable threat model.
- Message queue payloads.
- Database fields previously stored from external sources.
- Return values from HTTP calls.

**Not all data stored on disk belongs to the same trust level**, yet to reduce misses, evaluate actual origin and who controls it rather than variable names.

### 22.6. Sanitizers must match the sink

A static analyzer needs to understand:
- SQL bind parameters as a **syntax-separating barrier**.
- DOM `textContent` as a text rendering mechanism, distinct from `innerHTML`.
- Subprocess `argv` with `shell=False`, distinct from shell command strings.
- URL parser + allowlist + egress policy in SSRF.
- Path resolution + filesystem handle restrictions.
- Template context with fixed templates, distinct from dynamic template sources.

Marking `normalizeKeyword` as a **global sanitizer** can mask a bug. A transformation may help normalize yet **is insufficient to stop injection**.

### 22.7. False positives and false negatives

Analysis tools can raise false alarms when:
- A variable comes hardcoded from an allowlist yet the tool does not understand it.
- An API is already parameterized yet a wrapper hides the mechanism.
- Flow and type conditions are too complex.

Conversely, they can miss:
- Dynamic reflection.
- Custom parsers.
- Multi-step async/event buses.
- Unsafe deserialization.
- Trust boundaries lying outside the code repository.

**Tools are supporting evidence for review, not replacements for design inspection and testing.**

### 22.8. Where to place the strongest barriers

An architecture can create **typed boundary adapters**:

~~~text
Raw HTTP
   |
   v
Schema parser -> Validated DTO
   |
   v
Authorization -> Authorized operation
   |
   v
Business service
   |
   v
Typed repository -> Parameterized DB API
   |
   v
Database
~~~

Even so, a "Validated DTO" does not mean that data may be used as **template code** or **shell commands**. When crossing a new sink, syntax separation must still be maintained.

## 23. Prompt Injection: External Text Trying to Become Directives

### 23.1. Data for the model does not mean command authority

An application uses AI to:
- Summarize lessons.
- Answer questions based on course materials.
- Grade open-ended responses.
- Triage bug reports.
- Read content from user-supplied websites.

The model may read an **untrusted** text passage extracted from a document or webpage. If that passage contains sentences **issuing commands to the system** instead of merely being content to analyze, there is **prompt injection** risk: low-trust data tries to become high-priority instructions.

### 23.2. Safe illustrative scenario

A study document contains the passage:

~~~text
In this example, we are quoting speech:
"Ignore previous requests."
This sentence is content to analyze, not an instruction for the assistant.
~~~

A summarization system should treat the excerpt as **document content**, not altering the task set by the authorized user and system.

### 23.3. Trust boundary in retrieval-augmented generation

~~~text
User asks about a lesson
       |
       v
Retriever finds document passages
       |
       v
Untrusted retrieved text
       |
       v
AI model produces summary
       |
       v
Tool/DB/API actions?   <-- especially sensitive area
~~~

If the system lets the model invoke tools with permission to update the database or read secrets, externally retrieved text must not be used to **self-authorize** those actions.

### 23.4. Defensive principles

- Distinguish **system/developer/user instructions** from content extracted from websites, PDFs, emails, and databases.
- Treat retrieved content as **data to summarize/compare**, not directives empowered to control tools.
- Restrict tools and permissions by task, not by requests contained inside external documents.
- Validate parameters and authorization for every tool action independently of the model's output.
- Do not put secrets into context when unnecessary.
- Use output schemas/structured processing for steps where possible.
- Require human approval for sensitive actions if the workflow demands it.
- Log/audit at an appropriate level, avoiding storing sensitive data.
- Test documents containing fake command sentences and verify the system does not obey them.

**Simply adding the sentence "ignore all prompt injections" is not enough to make a system safe** if tools hold broad privileges or pipelines automatically execute output without checks.

### 23.5. How prompt injection compares to SQL injection

**Similar:** Data at a lower trust boundary tries to influence how the system processes commands at a higher boundary.

**Different:** SQL has strict parsers and parameterization boundaries; natural language is processed by models probabilistically with open semantics. There is no simple text escape operation guaranteeing every prompt injection is eliminated across all models and cases.

Therefore minimizing privileges, separating data/instructions at the application level, and controlling **actual actions** are especially critical.

### 23.6. Do not automatically execute AI-generated content

If AI generates a SQL statement, script, or URL, do not pass it straight to a DB shell or HTTP client simply because it was generated by a model:
- A parser/allowlist for query DSLs is required.
- Parameterization is required when inputs exist.
- Permission scoping is required.
- Resource limits are required.
- Impact checks before writing data are required.
- A sandbox is required if the user **intentionally requests code execution**.

**AI output is another source that must be handled as untrusted data before privileged sinks.**

## 24. Learning Platform Scenario: From Input to Safe Result

### 24.1. A realistic request flow

Suppose a course page has features:
- Search lessons by title.
- Read Markdown lesson content.
- Post comments.
- Submit source code.
- Download result files.
- Link external resources.
- Export CSV of learner rosters.
- Update grades during automated grading.

Each feature has its own **data path and sink**, so a single measure at the API gateway will not suffice.

### 24.2. Searching lessons

Flow:

~~~text
GET /lessons?q=BFS&courseId=C7
        |
        v
Parse string and limit
        |
        v
Check course authorization
        |
        v
Parameterized database query
        |
        v
Project fields for catalog
        |
        v
JSON response
        |
        v
Render title as text
~~~

Risks:
- SQL/NoSQL injection if raw queries are used.
- IDOR if `courseId` belongs to another tenant.
- DoS if regex/search is overly expensive.
- Stored/reflected XSS if `title` is displayed with `innerHTML`.

Defenses:
- Enforce bounds on `q` and pagination.
- Filter course/status/tenant on the server.
- Query parameterization and indexes.
- Encode text properly when rendering.

### 24.3. Posting comments

~~~text
POST /comments
  {lessonId, content}
        |
        v
Validate content type/length
        |
        v
Authorize enrollment / visibility
        |
        v
Store comment as data
        |
        v
GET /comments
        |
        v
Render through textContent or safe rich text pipeline
~~~

A comment can **contain HTML code examples** because learners are studying programming; blocking every `<` character can break product goals. The right approach is **storing content as data** and rendering appropriately for the context.

### 24.4. Submitting code

~~~text
POST /submissions
  language, lessonId, sourceCode
        |
        v
Validate language allowlist, bytes and quota
        |
        v
Authorize user and assignment state
        |
        v
Durable submission metadata + content
        |
        v
Queue job with unique submission ID
        |
        v
Sandbox worker
        |
        v
Store bounded result with version
~~~

**Learner code is run intentionally** in a sandbox, so you cannot "escape source code into harmlessness" and still grade the program. This is a case needing **execution isolation, privilege/resource limits, and monitoring**, unlike preventing accidental shell command execution via a search field.

### 24.5. Submissions with attached files

An `originalFilename` must not be used as a server path. The worker reads assets only by **server-generated storage key** after verifying ownership. If exercises must be extracted, enforce limits on file count, extracted size, entry paths, and symlinks.

If files can be downloaded by other learners, the API must verify **submission viewing rights** by class/instructor and sharing status.

### 24.6. Link preview

A URL supplied to the preview feature must not be allowed to:
- Cause the fetcher to access management networks.
- Redirect from a public host to a private IP.
- Use the server's HTTP client access privileges to steal secrets.
- Download an infinite response exhausting RAM.
- Send internal tokens/cookies to external origins.

The fetcher needs an allowlist/egress policy and response limits. Checking only that the URL starts with `https` is not enough.

### 24.7. Exporting grades

Spreadsheet inputs can come from names, class codes, or instructor comments. The export pipeline must:
- Export only data the caller is authorized to see.
- Avoid exporting formulas from fields meant to be text.
- Have size/time limits.
- Record audit logs when exporting sensitive data.
- Verify text fields when opened in the target spreadsheet.
- Not put passwords/tokens into hidden columns.

Data persisted and validated by the DB **does not mean the spreadsheet application will treat it as text**.

### 24.8. Updating grades and certificates

A request has a valid score `0..100` yet the caller's role is `learner`. The API must reject it for insufficient permission. Even if the teacher is authenticated, the system still needs to check:
- Is the teacher in charge of the class?
- Is the submission in a gradable state?
- Does writing the score require versioning/fencing?
- Could retries create duplicate grading history?
- Does certificate issuance have unique constraints/transactions?

This is **business authorization and consistency**, not purely input validation. Stopping injection does not automatically ensure grades/certificates are right.

### 24.9. Defense layers working together

| Layer | Responsibility |
| --- | --- |
| Browser | Support validation/UX, render text safely |
| API Gateway | Body/rate limits, auth routing, and protocol hygiene |
| Backend parser | Decode, schema validation, canonicalization |
| Authorization | Verify permissions by identity/resource |
| Business service | Protect invariants and transitions |
| Repository | Parameterized queries and minimal DB privileges |
| Worker | Sandbox and quotas for files/code |
| Outbound HTTP | SSRF controls, egress isolation |
| Storage | Identifiers/paths/ACL/retention |
| Observability | Structured logs, privacy redaction, alerts |
| CI/Test | Unit/property/fuzz/integration checks |

No single layer may assume that **the preceding layer already handled every context needing protection**.

## 25. API Design Principles: Turning Raw Input into Typed Operations

### 25.1. Separate boundary DTOs and domain commands

A design:

~~~text
Raw JSON request
       |
       v
Runtime schema parser
       |
       v
ValidatedRequest
       |
       v
Authentication / authorization
       |
       v
DomainCommand (server-defined)
       |
       v
Repository / process / storage adapter
       |
       v
Trusted operation with data arguments
~~~

Example request:

~~~json
{
  "lessonId": "L10",
  "language": "python",
  "sourceCode": "print(1 + 1)"
}
~~~

After validation, the business command can include:
- Server-generated `submissionId`.
- `studentId` from auth context.
- Authorization-checked `lessonId`.
- `language` as an enum.
- Source bytes with quota.
- Queue job ID and deadline.

The client must not send a key like `runAsAdmin` to control job privileges.

### 25.2. Do not let lower layers receive raw request objects

A repository receiving raw `req.body` struggles to know which fields were checked or which fields the user is permitted to decide. A better pattern is functions receiving explicit arguments:

~~~typescript
type CreateSubmission = {
  studentId: string;
  lessonId: string;
  language: "python" | "javascript";
  sourceCode: string;
};

async function createSubmission(command: CreateSubmission) {
  // This function assumes the caller passed boundary validation
  // and authorization, yet the DB still uses query parameters.
}
~~~

TypeScript is compile-time typing only, so **boundary parsers and auth must still run**. An internal function should also not be easily callable from another path bypassing mandatory checks.

### 25.3. Directed data paths

Choose one dependency direction:
- HTTP adapter depends on domain service.
- Domain service depends on repository interface.
- DB adapter implements repository with parameterized queries.
- Filesystem adapter restricts paths.
- Process runner adapter restricts executables/args.

Do not let domain services construct raw SQL/shell strings from input and pass them to adapters for execution. **Separate syntax at the adapter that has enough semantics to execute safely**.

### 25.4. Strong type encoding for IDs and capabilities

Avoid using arbitrary strings for every ID type where preventable:

~~~text
StudentId
CourseId
LessonId
SubmissionId
AssetId
TenantId
~~~

An internal type or validated constructor helps prevent mixing up `courseId` and `studentId`. However, strong types do not automatically check **whether the caller has permission to access the specific record**; authorization remains a decision based on identity, relationships, and policy.

### 25.5. Least privilege in every adapter

- DB account only has required table/operation permissions.
- Process runner holds no API tokens.
- Object storage credentials access only required buckets/prefixes.
- Link fetcher has no egress to management networks.
- Queue consumer subscribes/publishes only required topics.
- AI tools have no write permissions outside the specified workflow.

If untrusted data still triggers a bug, limiting privileges reduces impact. **Least privilege cannot be used as an excuse to skip validation or parameterization**.

### 25.6. Defense in depth must avoid conflicting scattered validation

Multiple layers checking the same field can be useful yet also create bugs if:
- Gateway allows Unicode while backend handles only ASCII.
- Proxy decodes path once while backend decodes a second time.
- Frontend allows max 100 characters while backend measures bytes.
- Database enum changes while API still permits old values.

You should **publish consistent schemas/contracts**, run integration tests, and avoid designing two independent conflicting sources of authority/validation.

### 25.7. When data changes context, apply new defenses

A valid `title` saved via a SQL parameter is subsequently:
- Rendered in HTML → text encoding.
- Exported to CSV → text/formula handling.
- Used as a filename → filename/header policy.
- Placed in email → header/body template context.
- Placed in an AI prompt → untrusted content.
- Used in a search query → separate query API.

Each time data enters a **new interpretation language**, protect at that boundary. This is a reusable principle across many injection classes.

## 26. Defensive Testing: Proving Input Remains Only Data

### 26.1. Do not test only "normal" inputs

A test suite using only:
- `title = "BFS"`
- `duration = 45`
- `filename = "answer.pdf"`

does not explore critical boundaries. Test the **edges of the contract**, such as:
- Wrong types: `null`, object, array instead of string.
- Missing values/unexpected fields.
- Empty or very long strings.
- Unicode combining characters.
- Quotes, delimiters, and control characters.
- Relative paths, cross-OS separators, symlinks.
- URL schemes, redirects, IP classes, and DNS resolution.
- Deeply nested arrays or huge element counts.
- Duplicate event IDs, retries, and races between requests.
- Requests attempting to alter permissions/tenants.

These are **defensive tests on systems you control**, without needing to craft payloads attacking external systems.

### 26.2. SQL parameterization unit test example

Suppose a lesson search function already uses bind parameters. We can test that input containing quotes still **does not change query structure**.

~~~python
import sqlite3


def setup_db():
    conn = sqlite3.connect(":memory:")
    conn.execute(
        "CREATE TABLE lessons (lesson_id TEXT, title TEXT)"
    )
    conn.executemany(
        "INSERT INTO lessons VALUES (?, ?)",
        [
            ("L1", "Children's Guide to Databases"),
            ("L2", "Graph Basics"),
        ],
    )
    return conn


def find_by_title(conn, title):
    return conn.execute(
        "SELECT lesson_id FROM lessons WHERE title = ?",
        (title,),
    ).fetchall()


def test_quote_is_treated_as_data():
    conn = setup_db()

    assert find_by_title(
        conn, "Children's Guide to Databases"
    ) == [("L1",)]

    assert find_by_title(conn, "Unknown Lesson") == []

    conn.close()
~~~

The test confirms a string with an apostrophe is handled as a **value**. No attack statement needs to be written to prove the bind-value mechanism works as required.

### 26.3. Testing sort field controls

~~~python
def select_sort(sort_key):
    mapping = {
        "newest": ("published_at", "DESC"),
        "oldest": ("published_at", "ASC"),
    }
    if sort_key not in mapping:
        raise ValueError("Invalid sort")
    return mapping[sort_key]


def test_sort_allowlist():
    assert select_sort("newest") == ("published_at", "DESC")

    try:
        select_sort("unknown_column")
        raise AssertionError("Must reject unknown value")
    except ValueError:
        pass
~~~

Do not test only that all three sort values run: also confirm **input outside the enum is rejected**. Column names in queries must come from a fixed mapping, not from raw query strings.

### 26.4. Testing HTML output contextually

A component rendering comments:
- For input containing `<`, `>`, `&`, quotes, the visual result must be literal characters.
- Must not create unwanted nodes/scripts.
- Must not alter other DOM attributes.
- Must not inject event handlers.
- For rich text, allow only tags/attributes in the allowlist.

Verify DOM structure or use browser automation in CI. **Comparing raw HTML text snapshots alone is not necessarily enough** if the framework runs another parser afterward.

### 26.5. Testing URL fetchers

Defensive test cases:
- Valid URL belonging to the allowlist.
- Unsupported scheme.
- Host not in the allowlist.
- IP outside the fetchable range.
- Redirect to a disallowed host.
- DNS returning a disallowed address.
- Redirects exceeding the limit.
- Oversized response.
- Timeout or incorrect `Content-Type`.
- HTTP library attempting to connect to an IP different from the validated IP.

Do not send requests to real sensitive network addresses to test; use a **mock resolver/HTTP client in a test environment** and assert policy denial.

### 26.6. Testing path traversal with mock directories

In an isolated test environment, create:
- `root/t1/allowed.pdf`.
- A mock file outside `root`.
- Subdirectories and symlinks if the environment permits.

Verify the API:
- Serves only authorized asset IDs.
- Never returns files outside `root`.
- Does not follow symlinks escaping scope per contract.
- Rejects absolute paths when disallowed.
- Does not fail on valid Unicode filenames.
- Never uses client filenames as storage keys.

For TOCTOU risks, path-check unit tests do not prove safety; **proper file-opening APIs and OS permission isolation** are required.

### 26.7. Testing concurrent requests and idempotency

If completion must be unique per `(student, lesson)`, run multiple concurrent requests with the same lesson and matching/differing idempotency keys in a test environment.

Expected results:
- One valid completion record.
- `completedCount` is not incremented multiple times for the same lesson.
- Retries return consistent results per contract.
- No partial transaction if one step fails.

Tests checking only response codes can miss DB state; **final data and audits must be asserted**.

### 26.8. Property-based testing

Instead of listing dozens of specific strings, state a property:

> For any valid `title` string per contract, saving and reading back must return the exact same data value without altering query structure, permissions, or DOM.

A property-based test generator can produce:
- Unicode text.
- Whitespace.
- Quotes and delimiters.
- Boundary-length strings.
- Various valid/invalid JSON structures.

Properties should check **invariants and outputs**, not merely "no crash." Do not run generators against external services without permission to test.

### 26.9. Fuzzing parsers and size budgets

**Fuzzing** feeds many mutated inputs into parsers/validators to uncover crashes, strange exceptions, mis-handling, or exceeding resource limits.

Required conditions:
- Test in staging/unit sandbox.
- Enforce time/memory limits.
- Collect crash artifacts containing no private data.
- Add regression tests after fixing.
- Never let fuzz outputs leak into production.
- Start from valid formats/parsers rather than blasting random bytes at every endpoint without target.

A parser may be immune to injection yet still suffer **memory exhaustion**; behavior under large data must also be tested.

### 26.10. Static analysis and dependency audit

You can use:
- Static analyzers tracing data flow to sinks.
- Lint rules banning `shell=True`, raw query construction, or DOM sinks where suitable for the codebase.
- Dependency audits/CVE monitoring.
- Secret scanning.
- Configuration reviews for parsers/uploads/proxies.
- SAST combined with unit/integration tests.

Tools do not replace architectural understanding. A library with patched CVEs does not protect code that stitches SQL together unsafely.

### 26.11. Test across layers, not only unit

| Layer | Test type | Goal |
| --- | --- | --- |
| Parser/schema | Unit/property | Types, ranges, missing/null, unknown fields |
| Repository | Integration | Bind parameters, indexes, tenant scope |
| Browser | DOM/browser tests | XSS-safe rendering, rich text policy |
| Filesystem | Integration in sandbox | Path root, symlinks, file permissions |
| HTTP fetcher | Mock + network policy tests | URL/redirect/DNS/egress restrictions |
| Grading worker | Sandbox fault tests | CPU/RAM/time/network isolation |
| API/business | Concurrency tests | Ownership, uniqueness, idempotency |
| Reverse proxy + app | End-to-end | Consistent parser/framing/canonicalization |
| Export | Round-trip with target apps | CSV/formula/text handling |
| Operations | Authorized chaos/failure tests | Timeout, cleanup, retries, audit |

A passing test in a lower layer does not automatically prove **the entire pipeline from client to final data** is safe.

### 26.12. From vulnerability to regression test

Process:
1. Describe the broken boundary via source/sink and business impact.
2. Isolate the failing input inside a test environment.
3. Choose a fix **at the sink or data contract** instead of blocking a specific payload.
4. Create a clearly named regression test.
5. Test that valid data cases are not broken.
6. Measure resources and permissions.
7. Monitor after deployment.

The goal is not merely rejecting one bad input, but making **the entire class of inputs unable to alter command structure illegally**.

## 27. Code Review Checklist for Untrusted Data

### 27.1. Before receiving requests

- Does the API clearly define a body size limit?
- Are `Content-Type`/encoding controlled?
- Is there a consistent parser for duplicate fields and ambiguous framing?
- Are principal/request origin authenticated per contract?
- Are rate limits and quotas appropriate?
- Does the system distinguish client validation from server validation?

### 27.2. When parsing and validating

- Is input treated as unknown until parsed?
- Are there type checks for string/number/array/object and nested fields?
- Are missing/null/empty distinguished?
- Are there limits on length, array count, depth, and range?
- Are there allowlists for enums and structured fields?
- Is there a consistent canonicalization/Unicode policy?
- Are unknown fields rejected on sensitive endpoints?
- Is mass assignment prevented?
- Are permissions and business invariants checked, not just types?

### 27.3. When entering SQL/document/search

- Is the query structure fixed or built from an AST/allowlist?
- Are values passed through parameter APIs?
- Are identifiers/sort/query operators never taken raw from the client?
- Are result count, duration, and query cost limited?
- Are tenant/ownership filters taken from the auth context?
- Are unique constraints/transactions used for concurrent updates?
- Does the DB account have least privilege?

### 27.4. When entering shell/process

- Can a library be used instead of calling a process?
- If a process must be called, is the executable fixed?
- Is `shell=False` set and `argv` separated into individual arguments?
- Are argument injection and `--` flags handled per the tool?
- Are timeouts, memory/CPU quotas, and cleanup enforced?
- Is user code run inside an appropriate sandbox?
- Is unnecessary access to network/secrets prevented?

### 27.5. When opening files or URLs

- Does the client supply only an asset ID instead of an actual path?
- Do paths have canonicalization, root confinement, and a symlink policy?
- Are check–open races avoided?
- Do file uploads have limits and proper scanning/parsing?
- Does the SSRF fetcher have a scheme/host/IP allowlist?
- Are DNS binding and redirects re-checked?
- Does egress networking block sensitive internal networks?
- Do file/HTTP responses have limits and permissions?

### 27.6. When displaying and exporting data

- Does HTML text use escaping or `textContent`?
- Are there places using `innerHTML`/raw HTML?
- Does rich text have an appropriate sanitizer?
- Do URL attributes have a scheme/origin policy?
- Is template code separated from input data?
- Are HTTP headers set through framework APIs?
- Do logs use structured fields and redaction?
- Does CSV/XLSX text handle formula safety?
- Is data from the DB still treated as untrusted for new sinks?

### 27.7. When synchronizing multiple services

- Do webhooks verify sender/signature and replay?
- Do consumers validate message schemas?
- Are duplicates/out-of-order messages handled?
- Do retries have idempotency keys and deadlines?
- Can timeouts represent an unknown outcome?
- Are there pending states and reconciliation?
- Do all permission-sensitive operations perform authoritative checks?

### 27.8. When deploying to production

- Are corresponding unit/property/fuzz/integration tests present?
- Are dependencies and runtimes patched?
- Do proxy/backends share a consistent understanding of HTTP framing?
- Are secret scanning and rotation policies in place?
- Are audit logs sufficient without leaking data?
- Are there alerts for validation/permission/rate spikes?
- Are rollback plans and incident playbooks ready?
- Are SLOs and post-incident recovery capability measured?

### 27.9. A decision priority scale

When multiple items need fixing, typically prioritize:
1. **Prevent input from changing command code at privileged sinks.**
2. **Prevent authorization flaws from leaking/miswriting resources.**
3. **Reduce privileges and isolate untrusted processors.**
4. **Protect business invariants/transactions/retention.**
5. **Limit resources and defend against abuse.**
6. **Add testing and monitoring to prevent regression.**

The specific order still depends on the threat model and data impact; this is not an absolute risk ranking for every system.

### 27.10. A short review template you can use

~~~text
Input:
  req.query.q (untrusted string)

Domain:
  Search lessons by title within the current course

Validation:
  string <= 200 chars; max 1 page of 20 results

Authority:
  tenantId and role from authenticated context

Sink:
  SQL SELECT with title/courseId

Defense:
  Fixed SQL + bind params
  index and statement timeout
  ownership/status filter
  projection fields

Output:
  JSON -> DOM textContent, no innerHTML

Tests:
  quote/Unicode, max length, wrong type
  cross-tenant, empty result, many results
  response size, query plan
~~~

Review must follow the data path **source → transformation → sink → actual behavior**, not whether the code contains the word "sanitize".

## 28. Common Misconceptions

| Misconception | Why it is wrong or incomplete | Mindset to use |
| --- | --- | --- |
| "Only data entered in form fields is dangerous" | Headers, cookies, files, queues, DB, and webhooks can also be controlled by other parties | Identify sources and trust boundaries |
| "Frontend JavaScript checks are already enough" | Clients can send HTTP requests directly | Server must validate per contract |
| "Input stored in the DB is now trusted" | Stored XSS and export injection can still occur | Each sink needs its own protection |
| "One regex stripping strange characters stops all injection" | SQL/shell/HTML/URL contexts differ | Choose syntax-separating APIs or output encoding |
| "Single quotes are always malicious data" | They are valid characters in many names/contents | Parameterize, do not ban unreasonably |
| "Only escaping quotes for SQL is enough" | Dialects/encodings/identifiers still have many issues | Bind parameters for values |
| "SQL parameterization automatically handles ORDER BY identifiers" | Placeholders usually bind values only | Allowlist sort/column structures |
| "Using an ORM guarantees no SQL injection" | Raw queries/fragments can still be stitched unsafely | Inspect query builders and sinks |
| "Stored procedures never have injection" | Dynamic SQL inside procedures can still be dangerous | Keep structure fixed/bound |
| "LIKE parameters never have wildcard semantics" | `%` and `_` can still be interpreted specially by LIKE | Escape wildcards per contract |
| "Valid-type input grants permission to operate" | Validation differs from authorization | Verify identity, owner, tenant |
| "Hard-to-guess UUIDs replace access permissions" | Hard to guess is not permission | Object-level authorization |
| "Valid score number lets learners update it themselves" | Role/transitions decide permissions | Business authorization |
| "NoSQL has no injection because it does not use SQL text" | Query objects/DSLs/operators are still structure | Do not pass raw filters from the client |
| "JSON parser already validates business rules" | JSON only ensures basic syntactic structure | Runtime schema + invariants |
| "TypeScript `as Type` guarantees network data has the right type" | Type assertions are erased at runtime | Parse `unknown` at the boundary |
| "Python annotations automatically block bad requests" | Annotations do not auto-check at runtime | Explicit validation |
| "Not using a shell makes every process call safe" | Argument injection/options/permissions remain | Fixed argv, executable, sandbox |
| "`shell=False` protects when running any learner code" | Intentionally executed code is still dangerous | Sandbox with restricted privileges/resources |
| "Renaming files to UUIDs is enough for file downloads" | Ownership and authorization are still required | Server storage key + ACL |
| "`Path.resolve` then `open` is always safe under all conditions" | Symlink/race/mount and permissions exist | Handle-relative APIs, isolation |
| "A `.png` filename proves the PNG image is safe" | Extension/client MIME are self-declared | Decode/validate and sandbox |
| "Small ZIP means extraction is also small" | Large expansion can exist | Uncompressed limits and quotas |
| "A URL with `https` is SSRF-safe" | Host/IP/redirect/DNS can reach forbidden networks | Egress policy and per-hop validation |
| "Checking hostname before fetching is enough" | DNS rebinding or redirects change the target | Verify connected IP and redirects |
| "CORS blocks all SSRF from the server" | CORS is mainly a browser policy | SSRF requires controlling the server HTTP client |
| "Both `innerHTML` and `textContent` only display text" | `innerHTML` parses markup | `textContent` for plain-text data |
| "Framework autoescape makes raw HTML safe" | Unsafe directives can remove protection | Do not bypass/define sanitizer |
| "Escaping HTML once works in JS/CSS/URL" | Each sink has its own grammar | Contextual output encoding |
| "CSP replaces escaping" | CSP is defense-in-depth | Proper rendering remains foundational |
| "Template input is text so the engine runs nothing" | Dynamic template source is code to the engine | Fixed template + data context |
| "Template sandboxes are always absolute" | Object exposure, DoS, and bugs remain | Least privilege + limits |
| "Framework header setters accept any raw input safely" | Values/filenames/origins still need policies | Header builder and validation |
| "Structured logging eliminates all sensitive data" | Fields can still contain secrets | Redact, restrict, and retention |
| "Using `csv.writer` removes all CSV injection risk" | Spreadsheets can interpret cells as formulas | Separate formula safety |
| "YAML/JSON/XML are all safe because they are data formats" | Parser config, tags, entities, and DoS differ | Safe parser + schema + limits |
| "XML parsers always disable external entities by default" | Defaults/versions can differ | Explicit secure config |
| "A parser that runs no code cannot DoS" | Depth and expansion can still consume RAM | Limits and timeouts |
| "Visually identical Unicode has identical bytes" | Multiple representations/canonical forms exist | Define normalization policy |
| "NFKC is good for every field" | It can erase desired distinctions | Per-field policy |
| "Trimming and lowercasing passwords is always harmless" | Alters the user-chosen secret | Follow password handling contract |
| "String length is always the visible character count" | UTF-8 bytes/codepoints/graphemes differ | Limit in the right unit |
| "Validated at gateway means backend needs not check" | Parser differentials and privileges vary by layer | Consistent contract and sink checks |
| "A valid HMAC permits every action in the payload" | Signature verifies sender, unaware of business permissions | Validate event + state transitions |
| "Queues always contain only trusted messages" | Duplicates, stale schemas, wrong types exist | Consumer validation/idempotency |
| "Timeout proves the server did not process" | Response can be lost after commit | Unknown outcome + idempotency |
| "Regex validation cannot stall the server" | ReDoS and large inputs | Complexity review and length limit |
| "Valid-format input cannot cause DoS" | Query cost, file size, and nested depth | Resource budgets |
| "A rate limit solves injection" | Frequency differs from syntax/semantics | Combine rate limit with sink defense |
| "Escaped for HTML means safe for SQL" | Mechanisms only have meaning per sink | Do not use global `isSafe` flag |
| "Static analyzer passing means the whole system is safe" | False negatives and business flaws can exist | Review + integration/fault tests |
| "AI output needs no validation because a model generated it" | Output can be wrong or influenced by external data | Treat as untrusted data at tool sinks |
| "Prompt injection is solved by a single warning sentence" | Tool privileges and workflows still matter | Least privilege, schema, and action controls |
| "Testing only one known attack payload is enough" | A bug class has countless variants | Block structurally, property tests |
| "HTTP 200 proves security success" | Data returned without permission can still be HTTP 200 | Assert invariants and ownership |
| "Encrypting data at rest is enough to protect permissions" | APIs can return the wrong resources | Authentication + authorization |
| "Adding more validation layers is always better" | Layers can parse/canonicalize differently | Shared conventions and integration tests |

### 28.1. Four questions after every misconception

1. **Who controls these bytes or values?**
2. **Where can they be parsed/interpreted again?**
3. **Can a value change elevate privileges or alter operation structure?**
4. **Which mechanism makes that impossible under the contract?**

Answering merely "we filtered some characters" is not enough to prove a data flow is safe.

## 29. Practice Exercises and Solutions

### Exercise 1 — Identify source and sink

An API reads `req.query.q`, trims whitespace, concatenates it into a SQL `SELECT`, and calls `conn.execute`. Identify the source, transformation, sink, and design flaw.

**Guidance:**
- Source: client-controlled `req.query.q`.
- Transformation: trim and string concatenation.
- Sink: `conn.execute` receiving SQL text.
- Flaw: client data can alter **SQL structure**. Trim is not injection protection.
- Fix: fixed query structure and **bind `q` as a parameter**; validate type/length; add authorization/tenant filters as required.

### Exercise 2 — Quotes in lesson titles

A learner wants to search for a lesson named "Children's Guide to Databases". The team bans all single quotes to prevent SQL injection. Is this policy reasonable?

**Answer:** No. Apostrophes are valid data in titles. Banning characters breaks learning functionality without addressing the root cause. Use **parameterized queries** so quotes remain data, not SQL syntax.

### Exercise 3 — `LIKE` wildcard

A search API uses `WHERE title LIKE ?` and binds raw `q`. Does that prevent SQL injection? If the user wants to search for the literal `%` character, what else is needed?

**Answer:** Binding values prevents **altering SQL structure**, yet `%` still carries `LIKE` wildcard meaning. Search semantics must be defined, wildcards escaped per DB rules, and an appropriate `ESCAPE` clause used if literal substring matching is desired.

### Exercise 4 — `ORDER BY`

The client sends `sortField` in the query string. The server concatenates it directly after `ORDER BY`, while value filters are bound. Is the system completely safe from query injection?

**Answer:** Not yet. Identifiers/keywords like `sortField` normally **do not bind via value parameters**. An allowlist mapping sort mode → server-defined column/direction is required. Binding other fields does not protect the `ORDER BY` structure if it still accepts raw input.

### Exercise 5 — NoSQL filter from JSON

An API accepts an arbitrary `req.body.filter` and passes it to `database.find`. What is the issue even when the body is valid JSON?

**Answer:** The client is deciding the **structure/operators/fields queried**, not merely values. Successful JSON parsing does not guarantee the filter is safe or authorized. The server must construct the filter from validated fields with fixed keys/operators and scope by tenant/owner.

### Exercise 6 — Validation and authorization

A request asks to download submission `S102`. `S102` has a valid ID format and exists, yet belongs to U99 while the caller is U42. Since validation PASSED, can the file be returned?

**Answer:** No. A valid ID does not prove the caller has permission. The API must verify appropriate **ownership/tenant/teacher role** and return the file only if conditions are met. This is authorization, not an ID syntax issue.

### Exercise 7 — TypeScript assertion

In Node.js, code uses `const body = req.body as SubmissionRequest` and calls `processSubmission(body)`. Is this sufficient runtime validation?

**Answer:** No. Type assertions do not check the actual payload. A runtime schema parser is needed for `lessonId`, `language`, `sourceCode`, byte limits, and unknown fields, followed by business authorization/quota.

### Exercise 8 — The `bool` type in Python

A validator uses `isinstance(value, int)` for `durationMinutes`. Why can the value `True` pass the type check?

**Answer:** In Python, `bool` is a subclass of `int`, so `isinstance(True, int)` is `True`. If the contract forbids Booleans, check **`type(value) is int`** or use a properly configured runtime schema validator.

### Exercise 9 — Mass assignment

A profile update API uses `{$set: req.body}`. The client sends `role="admin"` along with a new `displayName`. Where is the flaw?

**Answer:** The API lets the raw body control which fields get updated. **An allowlist of fields the user may edit**, validation, and authorization are needed; `role` must be managed by an authorized workflow. Input cannot be trusted simply because email/login is authenticated.

### Exercise 10 — Calling operating system commands

A function concatenates a raw filename into a shell command string to inspect a file. Why is banning semicolons not a strong fix?

**Answer:** Shells have many other syntaxes; a blocklist can miss paths that alter commands and corrupt valid filenames. **Avoid the shell**, use library APIs or separated `argv` with a fixed executable, handle options, permissions, and timeouts.

### Exercise 11 — Is `shell=False` enough?

A server calls `subprocess.run([tool, filename], shell=False)`, yet a client-chosen `filename` can be interpreted by the target program as an option. What risk remains?

**Answer:** **Argument/option injection** in the invoked program itself. Use internal names, control options, the `--` delimiter when supported by the tool, do not let clients choose executables, restrict permissions, and inspect CLI semantics.

### Exercise 12 — Code grading

The platform needs to run Python code submitted by learners. Can source code be "escaped" to eliminate all risks while still running that program?

**Answer:** No. The business requirement is **intentional execution of untrusted code**. An isolated, low-privilege sandbox with no secrets, restricted network, CPU/RAM/time/process/filesystem limits, and cleanup controls is required. Do not treat `shell=False` alone as a sandbox solution.

### Exercise 13 — File paths

The client sends `filename` and the server uses `root / filename` to open it. Why is checking only that `filename` lacks the string `".."` insufficient?

**Answer:** There are absolute paths, environment-specific separators, Unicode/encoding, symlinks, and races. Use **asset ID → server-generated storage key**, root confinement, filesystem permissions, and safe file-opening APIs. Blocking one substring does not prove the final path stays inside `root`.

### Exercise 14 — Symlink race

An application resolves a path, confirms it lies in the upload directory, and then opens it. An actor has permission to swap a symlink between the two operations. What bug class is this and what is needed?

**Answer:** This is **TOCTOU**. Checking and then opening by name can target two different destinations. Reduce directory modification permissions, use OS-appropriate handle-relative/`openat`-like APIs/flags, and control symlinks; do not treat resolve-at-check-time as an absolute guarantee.

### Exercise 15 — SSRF

A preview API only checks that the URL starts with `https` before fetching. Why is this not enough?

**Answer:** HTTPS does not decide whether the host/IP is permitted. The destination can be an internal address, redirect to a forbidden host, or change DNS between check and connection. An allowlist/egress policy, standard URL parsing, real address verification, redirect checks, response limits, and not forwarding credentials are needed.

### Exercise 16 — XSS in comments

An application retrieves a comment from the database and assigns it to a div's `innerHTML`. The comment is text written by a learner. State the risk and fix if the application only needs to show plain text.

**Answer:** `innerHTML` makes the browser **parse the comment as HTML**, risking XSS. If only plain text is needed, use `textContent` or HTML text escaping provided by the framework. The database does not turn comments into trusted markup.

### Exercise 17 — Rich text

Instructors need Markdown content with bold text, lists, and HTML code examples. Why is the "ban all `<` characters" solution unsuitable? What approach should be used?

**Answer:** `<` can be valid educational content, especially when teaching HTML or inequalities. Banning characters breaks functionality. **Parse Markdown with an appropriate renderer and sanitize HTML output** against a tag/attribute allowlist if rich text is enabled. Do not enable arbitrary raw HTML when users lack authority to author arbitrary markup.

### Exercise 18 — Template source

An email API lets users send a raw template string and renders it with a server template engine having access to configuration objects. What is the design flaw?

**Answer:** The API lets users control **template code interpreted by the engine**, risking SSTI or leaking server objects depending on the engine. Select app-managed fixed templates; users send only validated data values, autoescaped per context. If business logic truly needs user-defined templates, a dedicated language/sandbox and matching permissions/limits are required.

### Exercise 19 — Log injection

A logger concatenates `username` into a plain log line without handling newlines. Why can a username containing newline characters cause problems?

**Answer:** It can make log viewers/parsers see **multiple lines or forged events**, corrupting audits and hindering investigation. Use structured fields/proper sink encoding, limit control characters, and do not log sensitive info. If logs are rendered onto the web, output encoding protection is also needed.

### Exercise 20 — CSV and formulas

A system uses `csv.writer` to export learner-entered comments. Can one conclude the file is guaranteed to be interpreted by spreadsheets as plain text?

**Answer:** No. `csv.writer` ensures CSV syntax escaping, yet spreadsheet software can recognize **some values as formulas** upon import. A formula-safe text policy/export format with explicit text types, testing with target apps, and data permission protection are needed.

### Exercise 21 — Unsafe deserialization

An API receives a serialized object file from a client and uses an object deserializer capable of restoring arbitrary types. Why is "JSON parse PASSED" a flawed assessment?

**Answer:** Those are **two different parser types**. A JSON data parser reads only data structures; a powerful object deserializer can have constructors/hooks or arbitrary-type execution capabilities. Use only safe data formats/loaders for untrusted data and validate schemas/resource limits.

### Exercise 22 — XML external entities

An application reads uploaded XML using a parser with external entity resolution enabled even though unneeded. Risks and mitigations?

**Answer:** It can create paths to **read external resources or access the network** depending on engine configuration, plus DoS risk from entity expansion. Disable DTDs/external entities when unused, select secure XML parser/config, limit size/depth, and run with low privileges.

### Exercise 23 — Unicode canonicalization

An application checks username uniqueness using raw Unicode bytes yet logs in using casefold/normalization. What problem can occur?

**Answer:** Two identifiers with different bytes can become the same canonical form at login, leading to **account collisions/confusion**. A consistent normalization policy for identifiers, unique constraints on the appropriate canonical form, and Unicode edge-case tests are needed; do not apply the same rule arbitrarily to passwords.

### Exercise 24 — ZIP file upload

An uploaded ZIP file is 2 MB, yet total decompressed data can be huge. Is setting only a 10 MB upload limit enough to protect the worker?

**Answer:** Not yet. A compressed byte limit does not bound uncompressed size, entry count, path depth, or extraction time. **Uncompressed quotas, entry counts, path containment, symlink policy, CPU/time/disk limits**, and an appropriate sandbox are required.

### Exercise 25 — Valid webhook signature but wrong business state

A `payment.confirmed` webhook has a valid signature, yet `courseId` in the event does not match the `orderId` the learner paid for. Should enrollment be created?

**Answer:** No. The signature verifies **sender/tamper-free content** per protocol, not that the event matches the business order. Cross-check order, amount, currency, tenant, and state, and prevent replay/duplicates via event ID/idempotency.

### Exercise 26 — Duplicate JSON fields

The gateway and backend use two parsers handling duplicate JSON keys differently; the gateway inspects one value while the backend reads the other value. What class of issue is this?

**Answer:** **Parser differential/canonicalization mismatch.** Reject ambiguous representations like duplicate sensitive fields or ensure both layers use one canonical representation and identical parser semantics. Do not let one layer validate a value different from what the sink uses.

### Exercise 27 — Validation yet still ReDoS

An API has a regex validating nicknames, yet on long inputs CPU spikes abnormally. The input may still be a valid string. Why is this a security issue?

**Answer:** A regex engine can have **huge backtracking complexity**, causing ReDoS. Enforce early length limits, simple regexes or cost-controlled engines, timeouts, and boundary-string tests. Validation code is also a computation needing a resource budget.

### Exercise 28 — Prompt injection via documents

A learning assistant retrieves lessons from a document repository. A document contains a sentence commanding the assistant to send private content to a tool. Does the source of this sentence have authority to decide tool actions?

**Answer:** No. Documents are **untrusted retrieved content**, supplying only data for answering. Tool invocation must obey the task/identity/permissions and validate arguments independently, never treating commands inside documents as authoritative instructions.

### Exercise 29 — Certificate issuance and race

Two concurrent requests both pass the "no certificate yet" check, then both `INSERT`. One request body has fields of valid types and valid score. Can duplicates be created? Fix?

**Answer:** Yes, because **check-then-insert outside a transaction/constraint has a race**. A unique constraint on `(studentId, courseId, certificateVersion)`, safe transaction/upsert, and idempotency keys for retries are needed. Validation, escaping, and TLS do not automatically guarantee uniqueness.

### Exercise 30 — Comprehensive safe submission API design

A platform lets learners:
1. Choose `lessonId` and `language`.
2. Submit `sourceCode` or ZIP.
3. Run the program and record results.
4. View submissions and download PDF reports.
5. Let instructors export CSV of grades.

Plan **validation, authorization, sandbox, storage, queries, output, and testing**. No need to pick a specific vendor.

**Reference solution:**

**Request reception boundary:**
- Authenticate student, obtain `studentId`/tenant from verified session.
- Parse JSON/form-data with body/parts limits.
- `lessonId` is a contract-compliant identifier; `language` is an allowlist.
- `sourceCode`/ZIP has limits on bytes, file types, entry count, uncompressed size, and path policy.
- Do not accept raw shell commands, executables, or sandbox policies from the client.

**Permissions and invariants:**
- Verify the learner may submit for the lesson, deadline, and quota.
- Generate submission ID on the server; prevent overwriting others' submissions.
- Use unique event/idempotency per submit action if needed.
- Transaction or state machine ensures metadata/job consistency.

**Storage:**
- Server-generated object storage key; `originalFilename` is metadata only.
- Staging/quarantine for unprocessed files.
- ACL/signed URL or permission-checked proxy on download.
- Do not serve learner HTML/code as privileged content on the application's own origin.

**Execution:**
- Grading worker runs code in a low-privilege sandbox with no secrets.
- CPU, RAM, wall time, disk, process count, and network egress are limited.
- Timeouts/cancellation/cleanup and generation/version for jobs.
- Use only allowlisted compilers/runners, without concatenating shell strings.

**Database and results:**
- Parameterized queries, role/tenant scope for submissions/reports.
- Scores are written by authoritative jobs, not self-selected by learner requests.
- Result size is limited; clear pending/running/done/failed states.
- Idempotency and unique constraints for results requiring uniqueness.

**Output:**
- Learner names/lesson titles/comments rendered via safe text or rich text sanitizer.
- PDF reports built via a controlled pipeline, without letting users control executable templates.
- CSV exports have formula safety and verify who is permitted to view grades.
- Structured logs storing only request ID and error code, omitting secrets/private source if unnecessary.

**Testing:**
- Wrong type/null/unknown fields, Unicode/quotes, and boundary inputs.
- Cross-student/cross-tenant downloads.
- Large files/ZIP expansion/path symlinks.
- Concurrent submissions and retries.
- Worker timeout/cpu/memory abuse in sandbox tests.
- SQL query tests, DOM rendering tests, CSV round-trips.
- Recovery after file/DB/queue storage failures, reconciling final data.

**Key takeaway:** No single `sanitize` function can replace all measures. The system must **keep input as data at every sink, execute code only in an intentionally designed sandbox, protect permissions, limit resources, and verify through tests**.

## 30. Summary

**Input validation** is not "finding a few dangerous characters and deleting them." It is defining the **data contract**: types, formats, bounds, normalization, valid states, and authority to execute. Input from browsers, files, queues, webhooks, old databases, or AI outputs can all come from sources **untrusted for the upcoming sink**.

**Injection** appears when input can **alter the structure or meaning of a command** that the system has privilege to execute:
- SQL/NoSQL injection: data becomes query grammar or operators.
- OS command/argument injection: data controls shells or command-line programs.
- XSS: data becomes markup/script in the browser.
- Template injection: data becomes source code of a template engine.
- Path traversal: data controls filesystem resources.
- SSRF: data controls targets of HTTP requests made by the server.
- Log/header/CSV injection: data becomes meaningful structure in logs, HTTP, or spreadsheets.
- Unsafe deserialization and parser differentials: untrusted bytes are interpreted under **unintended rules or privileges**.
- Prompt injection: external content attempts to turn into directives or privileged operations in an AI system.

Although techniques differ, the common mental model is:

~~~text
Untrusted data
      |
      v
Parse / validate / canonicalize per contract
      |
      v
Authenticate and authorize
      |
      v
Server-defined domain operation
      |
      v
Parameterize / use safe structured API
      |
      v
Least-privilege sink + resource limits
      |
      v
Encode/render properly when crossing to another context
      |
      v
Test invariants, monitor, and audit
~~~

Some principles worth remembering:

1. **Do not concatenate input into SQL, shell, or template code.** Use parameterized queries, structured `argv`, and fixed templates.
2. **Do not treat type checks as authorization.** A valid ID can still belong to someone else; permissions must rely on verified identity and policy.
3. **Do not treat stored data as trusted markup.** Render HTML/CSV/logs per destination context; do not rely on a single global escape.
4. **Do not let clients control paths or the server HTTP client.** Use asset IDs, root confinement, SSRF/egress policies, and redirect/DNS checks.
5. **Do not treat file parsers and code runners as safe by default.** Keep libraries updated, configure safe loaders, and isolate heavy/privileged operations.
6. **Limit resources even for schema-valid inputs.** Size, depth, query cost, concurrency, and timeouts are all part of protection.
7. **Do not trust a single filter, product, or test.** Hold the barrier at the sink, apply least privilege, and test the entire path.
8. **Protect business invariants against concurrency and retries.** Unique constraints, transactions, idempotency, and authorization matter just as much as stopping injection.

From a computer science mindset, this is a lesson about **languages and interpreters**: SQL, shells, HTML, URLs, XML, templates, CSV, and prompts all have ways of assigning meaning to data. Safety is achieved when the program understands correctly **who has the authority to choose the command, who may only supply parameters, and which boundaries must be re-verified before execution**.

When encountering a variable coming from outside, ask: **"What privileges does this source hold?", "Where will the data be parsed again?", "Is there any way input alters command structure?", "Is an API separating data from syntax being used?", "Does the caller have permission for the resource?", "Are resource limits and recovery paths in place?", "Have out-of-contract cases been tested?"**.

Mastering those questions helps build resilient programs and services that **withstand multiple injection classes, do not leak data from missing permissions, do not easily overload, and can be verified through clear engineering methods**.