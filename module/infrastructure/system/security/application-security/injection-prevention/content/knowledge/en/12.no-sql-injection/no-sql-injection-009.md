# Dynamo Expression Input

## Learning Objectives

After completing this lesson, you will be able to:

- Explain what a **DynamoDB expression** is, where it can receive **client-controlled syntax**, and why this constitutes a **NoSQL injection** risk.
- Distinguish `KeyConditionExpression`, `FilterExpression`, `ConditionExpression`, `UpdateExpression`, and `ProjectionExpression` along with the security impact of each.
- Use `ExpressionAttributeNames` and `ExpressionAttributeValues` in their proper roles: **referenced attribute names** and **separately bound values**, never mixed with raw expression syntax.
- Build dynamic filters from **field/operator allowlists**, validate types/lengths/condition counts, and **never concatenate raw expressions** from HTTP, files, jobs, or AI.
- Understand the limits of parameterization: **it does not solve authorization**, does not replace per-attribute policy, and does not guarantee cheap or business-valid queries.
- Design tests for injection, tenant isolation, conditional updates, pagination, and downstream data sinks.

This lesson belongs to the **NoSQL injection** chapter of module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. The focus is **Amazon DynamoDB** expression syntax, rather than MongoDB query operators or standard SQL. The module's overarching principle remains: never allow untrusted data to be interpreted as commands, queries, or executable syntax; specific mitigations must match the interpreter in use.

## 1. What Is a DynamoDB Expression?

DynamoDB is a key-value/document NoSQL database. Across many operations, applications pass DynamoDB an **expression string** describing how to read, filter, conditionally write, update, or project attributes.

Example:

~~~js
const command = new QueryCommand({
  TableName: "Orders",
  KeyConditionExpression: "#pk = :pk AND begins_with(#sk, :prefix)",
  ExpressionAttributeNames: {
    "#pk": "PK",
    "#sk": "SK"
  },
  ExpressionAttributeValues: {
    ":pk": "TENANT#t-001",
    ":prefix": "ORDER#"
  }
});
~~~

In this command:

- `KeyConditionExpression` is **key-condition syntax**, such as `=`, `AND`, and `begins_with`.
- `#pk` and `#sk` are **placeholders for attribute names**.
- `:pk` and `:prefix` are **placeholders for values**.
- `ExpressionAttributeNames` and `ExpressionAttributeValues` are companion structures separating names and values from expression text within DynamoDB's capabilities.
- `TableName` is a separate resource selector, **not protected solely by expression placeholders**.

DynamoDB uses its own **expression language**. If any part of an expression string is built by concatenating untrusted input, the application can let callers alter operation semantics outside intent. This must be checked when preventing NoSQL injection.

**Do not equate:** valid JSON requests, using the AWS SDK, or calling a NoSQL service **does not automatically make injection impossible**.

## 2. Five Expression Types to Distinguish

| Component | Commonly Used In | Purpose | Security Question |
| --- | --- | --- | --- |
| `KeyConditionExpression` | `Query` | Selects partition key and optional sort-key conditions | Is the partition key derived from verified tenant/context? |
| `FilterExpression` | `Query`, `Scan` | Filters items after the initial read phase | Can clients control predicates? Is filtering mistaken for access or cost control? |
| `ConditionExpression` | `PutItem`, `UpdateItem`, `DeleteItem`, and equivalents | Permits writes only if the condition holds | Can version, permission, or state predicates be bypassed or altered? |
| `UpdateExpression` | `UpdateItem` | Describes attribute edits: `SET`, `REMOVE`, `ADD`, `DELETE` | Can unauthorized fields be modified? |
| `ProjectionExpression` | `GetItem`, `Query`, `Scan` | Selects returned attributes | Can clients request internal attributes or sensitive data? |

Other expressions or condition contexts in batch/transaction APIs have their own usage rules and limits. Consult documentation for the exact SDK operation invoked. Each expression has **distinct valid grammar**: an operator allowed in a filter may not be allowed in a key condition.

### How Key Condition Differs from Filter

For a table with partition key `PK` and sort key `SK`:

~~~text
KeyConditionExpression: PK = tenantKey AND begins_with(SK, "ORDER#")
    → selects items by key before filtering

FilterExpression: status = "PAID"
    → discards non-matching items after the read step

ProjectionExpression: id, status, total
    → selects which attributes appear in the returned response
~~~

This distinction matters deeply for **read scope, cost, and permissions**. Never rely on `FilterExpression` instead of key conditions to isolate tenants, and never assume it reduces read capacity cost.

## 3. Threat Model: Data Becomes Expression Syntax

Imagine an order-search API accepting body:

~~~json
{
  "status": "PAID",
  "sort": "newest"
}
~~~

The application wants to apply `status = :status`. The mistake is letting the client send a raw expression fragment:

~~~json
{
  "filterExpression": "attribute_exists(#internalFlag) OR #status = :s"
}
~~~

If the backend accepts that raw string, the client can choose **operators, attributes, precedence, and filter conditions**. Even if DynamoDB rejects some payloads due to syntax or missing placeholders, the design itself mistakenly grants control over the query language.

~~~mermaid
flowchart TD
    A["HTTP / webhook / file / AI output"] --> B["Server-side schema & allowlist"]
    B --> C["Build expression text from fixed code fragments"]
    B --> N["Attribute names from approved set"]
    B --> V["Typed values into :placeholders"]
    C --> D["AWS SDK DynamoDB command"]
    N --> D
    V --> D
    P["Verified tenant / principal"] --> D
    D --> E[("DynamoDB")]
    A -. "Never pass raw expression" .-> X["Arbitrary expression string"]
    X -. "Dangerous path to eliminate" .-> D
~~~

During review, trace every variable byte of `*Expression`: does it come from a **server constant** or external input? Where a client chooses an attribute name, has it passed both an allowlist **and** read/write permission checks for that attribute?

## 4. Anti-Pattern: Concatenating Input into Expression Strings

Intentionally unsafe snippet:

~~~js
// UNSAFE: client chooses an expression fragment.
const filter = req.body.filterExpression;

const command = new ScanCommand({
  TableName: "Orders",
  FilterExpression: filter
});

const result = await ddb.send(command);
~~~

Equally dangerous variant:

~~~js
// UNSAFE: field, operator, and value concatenated into syntax.
const { field, operator, value } = req.body;

const expression =
  field + " " + operator + " '" + value + "'";

await ddb.send(new ScanCommand({
  TableName: "Orders",
  FilterExpression: expression
}));
~~~

In DynamoDB, manual quoting like the snippet above may not even match valid operation syntax. The underlying flaw remains **using untrusted input to construct query-language syntax**.

Even if the application binds the value, danger persists through field and operator:

~~~js
// STILL WRONG: value is bound, yet field/operator are raw syntax.
const expression =
  req.body.field + " " + req.body.operator + " :v";

await ddb.send(new ScanCommand({
  TableName: "Orders",
  FilterExpression: expression,
  ExpressionAttributeValues: { ":v": req.body.value }
}));
~~~

Placeholders do not sanitize the surrounding expression. They isolate only those components referenced **at exact placeholder positions**.

## 5. `ExpressionAttributeNames` and `ExpressionAttributeValues`

### 5.1. What Is `ExpressionAttributeNames` For?

DynamoDB supports `#name` placeholders for attribute names, useful when:

- An attribute name collides with a reserved keyword in the expression language.
- An attribute name contains special characters or dots that must be treated as **one name segment**, not a nested path.
- An application maps multiple references to the same name.
- Server code selects attribute names via a lookup table.

~~~js
const input = {
  FilterExpression: "#s = :expected",
  ExpressionAttributeNames: {
    "#s": "status"
  },
  ExpressionAttributeValues: {
    ":expected": "PAID"
  }
};
~~~

`#s` denotes an **attribute name**, not an operator or expression fragment. Still, if the server lets a client pick *any* attribute name to put into `"#s"`, the application may expose filtering or reading of out-of-contract fields.

**Quoting/aliasing does not replace authorization or allowlists.** Letting an unprivileged user request `internalRiskScore` via an attribute name alias remains a bug even without breaking parser syntax.

### 5.2. What Is `ExpressionAttributeValues` For?

Placeholders like `:value` represent **attribute values** inside expressions.

~~~js
const input = {
  KeyConditionExpression: "#pk = :pk",
  ExpressionAttributeNames: { "#pk": "PK" },
  ExpressionAttributeValues: { ":pk": "TENANT#t-001" }
};
~~~

Never embed string values into `KeyConditionExpression` via string concatenation. With `DynamoDBDocumentClient`, the SDK converts JavaScript types to DynamoDB AttributeValues per marshalling configuration. With the **low-level `DynamoDBClient`**, supply explicitly typed AttributeValues such as `{ S: "..." }` or `{ N: "123" }`.

**Critical limitation:** `ExpressionAttributeValues` is not a place for table names, attribute names, `AND/OR` operators, `begins_with` functions, or `UpdateExpression` clauses.

### 5.3. Nested Attribute Paths

A name like `profile.city` can signify a **nested map path** in expressions. To reference two segments safely, alias each segment separately:

~~~js
const input = {
  FilterExpression: "#profile.#city = :city",
  ExpressionAttributeNames: {
    "#profile": "profile",
    "#city": "city"
  },
  ExpressionAttributeValues: {
    ":city": "Hanoi"
  }
};
~~~

Never let clients supply raw document paths. The contract must define exactly which paths are allowed and how each attribute segment is interpreted. Escaping or aliasing a segment does not authorize accessing arbitrary map properties.

## 6. Fields, Operators, Values, and Permissions: The Allowlist Matrix

An order-filtering API should accept **business keys** rather than DynamoDB syntax. For example:

~~~json
{
  "filters": [
    { "field": "status", "op": "eq", "value": "PAID" },
    { "field": "amountCents", "op": "gte", "value": 100000 }
  ]
}
~~~

Server policy:

| API Field | DynamoDB Attribute | Permitted Operators | Value Type | Constraints |
| --- | --- | --- | --- | --- |
| `status` | `status` | `eq`, `in` | Enum string | `PAID`, `PENDING`, `CANCELLED` |
| `amountCents` | `amountCents` | `gte`, `lte`, `between` | Safe integer | `0` to business threshold |
| `customerEmail` | `customerEmail` | `eq`, `beginsWith` | String | 1–254 characters |
| `createdAt` | `createdAt` | `gte`, `lt` | Canonical UTC timestamp string | Bounded time window |
| `internalNotes` | Not exposed to filter API | **No operators** | N/A | Must never be leaked |
| `PK`, `SK` | Internal keys | **Never selectable in filter** | Server keys | Controlled by key condition |

Because **field/operator pairings** are both security and performance decisions, never validate fields and operators solely in isolation. Combinations like `amountCents + beginsWith` or `status + gte` must be rejected.

Do not casually grant `ne`/`NOT`/`contains`/`OR` on every field either. Operators can be syntactically valid yet trigger broad scans, infer hidden data, or exceed product scope.

## 7. AWS SDK for JavaScript v3 Example: Tenant-Scoped Querying

Suppose the `Orders` table uses:

- Partition key: `PK`, formatted like `TENANT#t-001`.
- Sort key: `SK`, formatted like `ORDER#o-101`.
- Other attributes: `status`, `amountCents`, `createdAt`, `customerEmail`.

This schema is purely an educational model. Tenant rights must be verified by the application; if GSIs or multiple item types share one table, every query path must maintain the same policy.

~~~js
import { DynamoDBClient } from "@aws-sdk/client-dynamodb";
import {
  DynamoDBDocumentClient,
  QueryCommand
} from "@aws-sdk/lib-dynamodb";

const lowLevel = new DynamoDBClient({});
const ddb = DynamoDBDocumentClient.from(lowLevel);

async function listTenantOrders(auth, status) {
  // auth.tenantId must be verified prior to calling this function.
  const statusSet = new Set(["PAID", "PENDING", "CANCELLED"]);
  if (typeof status !== "string" || !statusSet.has(status)) {
    throw new Error("Invalid status");
  }

  const pk = "TENANT#" + auth.tenantId;

  const result = await ddb.send(new QueryCommand({
    TableName: "Orders",
    KeyConditionExpression:
      "#pk = :pk AND begins_with(#sk, :orderPrefix)",
    FilterExpression: "#status = :status",
    ExpressionAttributeNames: {
      "#pk": "PK",
      "#sk": "SK",
      "#status": "status"
    },
    ExpressionAttributeValues: {
      ":pk": pk,
      ":orderPrefix": "ORDER#",
      ":status": status
    },
    Limit: 50
  }));

  return result;
}
~~~

This code demonstrates **fixed structure and binding**. Production systems also need `auth` verification, `orders:read` permission checks, returned-item filtering, pagination, and quota/cost controls.

### Why Doesn't This Example Concatenate Client SQL-Like Expressions?

- The client provides only `status` in a **value** position.
- `PK` comes from a verified tenant and server-side key mapping.
- `KeyConditionExpression` and `FilterExpression` are written as constants.
- Attribute names are server constants, even when referenced via `#placeholder`.
- No raw `filterExpression`, `operator`, or `tableName` is accepted from the request.

**Do not over-infer:** `FilterExpression` still runs after the key-condition read step; `Limit` and `LastEvaluatedKey` semantics must be understood properly before designing pagination APIs.

## 8. Building Dynamic `FilterExpression` Safely with Syntax Control

If the product needs multiple optional filters, the server can construct the expression from **validated clauses**.

### 8.1. Request Contract

~~~json
{
  "filters": [
    { "field": "status", "op": "in", "value": ["PAID", "PENDING"] },
    { "field": "amountCents", "op": "gte", "value": 100000 }
  ]
}
~~~

Sample policy:

- At most **5 filters** per request.
- Each filter has exactly three keys: `field`, `op`, `value`.
- Supports only `status:eq/in`, `amountCents:gte/lte/between`, `customerEmail:eq/beginsWith`.
- All filters in this example combine with `AND`. Clients may not submit `OR` logic, parentheses, or free-form expression fragments.
- `status:in` accepts 1–3 valid enum statuses.
- `amountCents:between` accepts a two-element ordered numeric array.
- Key fields `PK/SK` are disallowed in `FilterExpression`; key scope is enforced separately by the server.

### 8.2. Validator and Expression Builder

~~~js
const STATUS_SET = new Set(["PAID", "PENDING", "CANCELLED"]);

const FILTER_POLICY = Object.freeze({
  status: {
    attr: "status",
    ops: new Set(["eq", "in"])
  },
  amountCents: {
    attr: "amountCents",
    ops: new Set(["gte", "lte", "between"])
  },
  customerEmail: {
    attr: "customerEmail",
    ops: new Set(["eq", "beginsWith"])
  }
});

function isRecord(value) {
  return value !== null && typeof value === "object" &&
    !Array.isArray(value);
}

function isAllowedAmount(value) {
  return Number.isSafeInteger(value) &&
    value >= 0 && value <= 1000000000000;
}

function validateFilterTerm(term) {
  if (!isRecord(term) ||
      Object.keys(term).length !== 3 ||
      !["field", "op", "value"].every(k => Object.hasOwn(term, k))) {
    throw new Error("Invalid filter shape");
  }

  if (typeof term.field !== "string" ||
      typeof term.op !== "string" ||
      !Object.hasOwn(FILTER_POLICY, term.field) ||
      !FILTER_POLICY[term.field].ops.has(term.op)) {
    throw new Error("Field/operator not allowed");
  }

  if (term.field === "status") {
    if (term.op === "eq") {
      if (typeof term.value !== "string" ||
          !STATUS_SET.has(term.value)) {
        throw new Error("Invalid status");
      }
    } else {
      const values = term.value;
      if (!Array.isArray(values) ||
          values.length < 1 || values.length > 3 ||
          values.some(v => typeof v !== "string" ||
                           !STATUS_SET.has(v)) ||
          new Set(values).size !== values.length) {
        throw new Error("Invalid status list");
      }
    }
  }

  if (term.field === "amountCents") {
    if (term.op === "between") {
      if (!Array.isArray(term.value) || term.value.length !== 2 ||
          !term.value.every(isAllowedAmount) ||
          term.value[0] > term.value[1]) {
        throw new Error("Invalid amount range");
      }
    } else if (!isAllowedAmount(term.value)) {
      throw new Error("Invalid amount");
    }
  }

  if (term.field === "customerEmail") {
    if (typeof term.value !== "string" ||
        term.value.length < 1 || term.value.length > 254) {
      throw new Error("Invalid email");
    }
  }

  return term;
}

function buildAllowedFilter(filters) {
  if (!Array.isArray(filters) || filters.length > 5) {
    throw new Error("Invalid filter count");
  }

  const names = {};
  const values = {};
  const clauses = [];

  for (let i = 0; i < filters.length; i++) {
    const term = validateFilterTerm(filters[i]);

    const nameToken = "#f" + i;
    const valueToken = ":v" + i;

    // Actual attribute comes from FILTER_POLICY.
    names[nameToken] = FILTER_POLICY[term.field].attr;

    if (term.op === "eq") {
      values[valueToken] = term.value;
      clauses.push(nameToken + " = " + valueToken);
    } else if (term.op === "gte" || term.op === "lte") {
      values[valueToken] = term.value;
      const operator = term.op === "gte" ? ">=" : "<=";
      clauses.push(nameToken + " " + operator + " " + valueToken);
    } else if (term.op === "beginsWith") {
      values[valueToken] = term.value;
      clauses.push(
        "begins_with(" + nameToken + ", " + valueToken + ")"
      );
    } else if (term.op === "between") {
      const lower = ":lower" + i;
      const upper = ":upper" + i;
      values[lower] = term.value[0];
      values[upper] = term.value[1];
      clauses.push(
        nameToken + " BETWEEN " + lower + " AND " + upper
      );
    } else if (term.op === "in") {
      const tokens = term.value.map((value, j) => {
        const token = ":in" + i + "_" + j;
        values[token] = value;
        return token;
      });
      clauses.push(nameToken + " IN (" + tokens.join(", ") + ")");
    }
  }

  return {
    expression: clauses.join(" AND "),
    names,
    values
  };
}
~~~

Key takeaway: `nameToken` and `valueToken` are generated server-side from **internal loop indices**. Never put `term.field`, `term.op`, or `term.value` into raw expression text.

The function intentionally restricts operators. If an unsupported operator slips past validation during a future refactor, ensure **fail closed**: never ignore it silently or substitute a broader operator. A production implementation can use an exhaustive `switch` with `default: throw` to make that invariant explicit.

### 8.3. Integrating the Builder into `QueryCommand`

~~~js
async function queryOrdersWithFilters(auth, filters) {
  const compiled = buildAllowedFilter(filters);

  const names = {
    "#pk": "PK",
    "#sk": "SK",
    ...compiled.names
  };

  const values = {
    ":pk": "TENANT#" + auth.tenantId,
    ":orderPrefix": "ORDER#",
    ...compiled.values
  };

  const input = {
    TableName: "Orders",
    KeyConditionExpression:
      "#pk = :pk AND begins_with(#sk, :orderPrefix)",
    ExpressionAttributeNames: names,
    ExpressionAttributeValues: values,
    Limit: 50
  };

  if (compiled.expression.length > 0) {
    input.FilterExpression = compiled.expression;
  }

  return ddb.send(new QueryCommand(input));
}
~~~

This permits `filters: []` while always preserving the tenant key condition. If the product disallows empty filters, require `minItems: 1`; never interpret "no business filter" as "read across all tenants."

This is a learning model, not an SDK test suite executed against an AWS account. Add error handling, schema controls, IAM, and returned-data checks suited to your deployment environment.

## 9. Syntax Constraints: Not Every Operator Works in Every Expression

**DynamoDB does not share one uniform expression grammar everywhere.** When designing AST compilers or builders, check which operators are legal per context.

| Context | Characteristics | What Not to Assume |
| --- | --- | --- |
| `KeyConditionExpression` | Partition key must use equality; sort key uses supported conditions | Cannot use arbitrary `OR` or filter non-key fields freely |
| `FilterExpression` | Filters items after Query/Scan read; supports many functions/operators | Does not reduce RCUs for discarded items; does not replace authorization |
| `ConditionExpression` | Evaluated on writes; aborts write if unmet | Clients must never edit or remove version/permission conditions |
| `UpdateExpression` | Uses actions like `SET`, `REMOVE`, `ADD`, `DELETE` | Never accept arbitrary update actions from clients when only status may change |
| `ProjectionExpression` | Selects attributes to return | Do not mistake fewer projected fields for RCU savings or full field authorization |

For instance, in `Query`, the partition key defines the data partition read. If users need to filter by a non-key attribute, `FilterExpression` helps, yet **never replaces** the partition key requirement in `KeyConditionExpression`.

If searching by a non-key field is a primary requirement, design an appropriate index or access pattern. Never switch to a full-table `Scan` solely to satisfy dynamic filtering without evaluating security and cost.

## 10. `FilterExpression` Is Neither Authorization Nor Read-Cost Reduction

In `Query` and `Scan`, DynamoDB reads items matching the key/table scope first and then applies `FilterExpression` to those items. Therefore:

- `FilterExpression` does not reduce the volume of item data counted toward read capacity.
- `ProjectionExpression` reduces network payload, yet **does not reduce read-capacity cost calculated from item size**.
- On a single page, filtering can discard all read items, leaving `Items` empty even while `LastEvaluatedKey` is present.
- Using a filter to "exclude other tenants" after a broad `Scan` is not equivalent to tenant isolation at the key and access-control layers.

Dangerous authorization-design example:

~~~js
// UNSUITABLE DESIGN FOR TENANT ISOLATION:
await ddb.send(new ScanCommand({
  TableName: "Orders",
  FilterExpression: "#tenant = :tenant",
  ExpressionAttributeNames: { "#tenant": "tenantId" },
  ExpressionAttributeValues: { ":tenant": req.body.tenantId }
}));
~~~

Here `tenantId` is self-declared by the client. Even with bound values, a user can specify another tenant if the backend omits authorization. Moreover, `Scan` can read huge ranges and consume heavy capacity.

Prefer designing keys and query APIs to target the **verified tenant's partition directly**, combined with IAM and application policy controls.

Another pitfall: GSIs can have different partition keys than the base table. Review GSI queries independently; **tenant conditions on the base table do not automatically carry over to an index designed for another access pattern**.

## 11. `ConditionExpression`: Write Preconditions Are a Critical Boundary

`ConditionExpression` protects conditional writes—for example, updating an item only when its version matches and it belongs to the authorized owner.

~~~js
import { UpdateCommand } from "@aws-sdk/lib-dynamodb";

async function updateOrderStatus(auth, orderId, newStatus, expectedVersion) {
  const allowed = new Set(["PAID", "PENDING", "CANCELLED"]);

  if (typeof orderId !== "string" ||
      !/^[A-Za-z0-9_-]{1,64}$/.test(orderId) ||
      !allowed.has(newStatus) ||
      !Number.isSafeInteger(expectedVersion) ||
      expectedVersion < 0) {
    throw new Error("Invalid update request");
  }

  const result = await ddb.send(new UpdateCommand({
    TableName: "Orders",
    Key: {
      PK: "TENANT#" + auth.tenantId,
      SK: "ORDER#" + orderId
    },
    UpdateExpression:
      "SET #status = :newStatus, " +
      "#version = #version + :one, #updatedAt = :now",
    ConditionExpression:
      "attribute_exists(#pk) AND #ownerId = :ownerId " +
      "AND #version = :expectedVersion",
    ExpressionAttributeNames: {
      "#pk": "PK",
      "#status": "status",
      "#version": "version",
      "#updatedAt": "updatedAt",
      "#ownerId": "ownerId"
    },
    ExpressionAttributeValues: {
      ":newStatus": newStatus,
      ":one": 1,
      ":now": new Date().toISOString(),
      ":ownerId": auth.userId,
      ":expectedVersion": expectedVersion
    },
    ReturnValues: "UPDATED_NEW"
  }));

  return result.Attributes;
}
~~~

This illustrates **conditional updates** and **optimistic concurrency**. In practice, the table must contain `ownerId` and `version` attributes; `auth.tenantId` and `auth.userId` must come from a verified principal. Checking role `orders:update` and valid state transitions (e.g., only PENDING to PAID) may also be needed, rather than inferring permission merely because `newStatus` is in the enum.

For missing items, a plain `UpdateItem` creates an item; `attribute_exists(#pk)` in the condition rejects non-existent items here. When a condition fails, DynamoDB raises a conditional-check error, which the application should map to an appropriate business response (such as conflict or not found per policy) without returning stack traces.

### What If the Client Controls `ConditionExpression`?

An API accepting:

~~~json
{
  "conditionExpression": "attribute_exists(PK) OR attribute_not_exists(version)"
}
~~~

and forwarding that raw string to `UpdateCommand` lets clients weaken version/owner checks. That is a serious design flaw even when DynamoDB rejects malformed strings. Write conditions must come from **server policy**, with clients controlling only validated values.

## 12. `UpdateExpression` and Mass Assignment

`UpdateExpression` specifies **which attributes change** and how. If an API is meant only to change order status, clients must not freely update fields such as `ownerId`, `role`, `amountCents`, or internal flags.

Wrong example:

~~~js
// INAPPROPRIATE: client picks raw expression and corresponding maps.
await ddb.send(new UpdateCommand({
  TableName: "Orders",
  Key: { PK: tenantKey, SK: orderKey },
  UpdateExpression: req.body.updateExpression,
  ExpressionAttributeNames: req.body.names,
  ExpressionAttributeValues: req.body.values
}));
~~~

Problems include:

1. Client can select **attributes to update** outside the contract.
2. Client can invoke unwanted operators/actions.
3. Authorization predicates or version checks may be omitted.
4. Client-supplied expression strings go straight to the parser.

Safe direction: define a DTO such as:

~~~json
{
  "newStatus": "PAID",
  "expectedVersion": 3
}
~~~

After validation and authorization, the server applies a fixed `UpdateExpression`, a fixed `ConditionExpression`, and bound values. This prevents **mass assignment** and shrinks the NoSQL expression injection surface.

### Legitimate Multi-Field Updates

When a product genuinely allows editing multiple fields:

- Maintain a role-based allowlist of editable fields.
- Define supported actions per field (`SET`, `REMOVE`, etc.) rather than accepting raw update syntax.
- Cap field count, value lengths, data types, and concurrency.
- Pair with mandatory permission/version conditions **impossible for the client to override**.
- Consider restricting editable states or using purpose-built endpoints instead of a generic PATCH.

## 13. `ProjectionExpression`: Limiting Returned Fields, Not an Access Check

An app may return `orderId`, `status`, and `amountCents` rather than the entire item. A server-chosen projection narrows the payload:

~~~js
const input = {
  TableName: "Orders",
  KeyConditionExpression:
    "#pk = :pk AND begins_with(#sk, :prefix)",
  ProjectionExpression: "#id, #status, #amount",
  ExpressionAttributeNames: {
    "#pk": "PK",
    "#sk": "SK",
    "#id": "orderId",
    "#status": "status",
    "#amount": "amountCents"
  },
  ExpressionAttributeValues: {
    ":pk": tenantKey,
    ":prefix": "ORDER#"
  }
};
~~~

If clients can choose `ProjectionExpression`, they can request non-public attributes. Even when attribute names are properly aliased, data can still leak.

**Defense:** Use server-defined projection profiles; enforce resource- and attribute-level permissions; apply proper response DTOs/serialization. For high-security systems, consider separating sensitive data into distinct items, tables, or access controls in the data model.

**Do not confuse projection with read-capacity optimization:** Returning fewer fields reduces network payload, not read-capacity units billed for the full read item size.

## 14. Pagination: `Limit`, `LastEvaluatedKey`, and Client Tokens

A common design error is treating `Limit: 50` as **always returning 50 filtered records**. In DynamoDB:

- `Limit` bounds **the number of items evaluated** during the operation, not the count surviving `FilterExpression`.
- DynamoDB caps data read/processed per page (e.g., 1 MB threshold for `Query/Scan`) before returning a page.
- `LastEvaluatedKey` indicates more pages may remain; a page with **0 items after filtering** can still return a continuation key.
- Clients/services must loop using `LastEvaluatedKey` to gather additional items, while enforcing **page/cost budgets** and timeouts to avoid unbounded scans.

Simple logic example:

~~~js
async function readOnePage(auth, exclusiveStartKey) {
  const input = {
    TableName: "Orders",
    KeyConditionExpression:
      "#pk = :pk AND begins_with(#sk, :prefix)",
    ExpressionAttributeNames: {
      "#pk": "PK",
      "#sk": "SK"
    },
    ExpressionAttributeValues: {
      ":pk": "TENANT#" + auth.tenantId,
      ":prefix": "ORDER#"
    },
    Limit: 50
  };

  if (exclusiveStartKey) {
    input.ExclusiveStartKey = exclusiveStartKey;
  }

  return ddb.send(new QueryCommand(input));
}
~~~

This internal helper illustrates API usage. **Never treat an arbitrary client-supplied `LastEvaluatedKey` as authorization.** In public APIs, wrap cursors in **tamper-evident tokens** (HMAC/signature or equivalent protection) bound to the tenant, operation, index, and filter. Verify expiration, structure, and scope before setting `ExclusiveStartKey`.

A protected cursor **does not replace** key conditions or authorization. It helps preserve request consistency and restrict arbitrary pagination manipulation. Raw keys can contain sensitive values, so avoid exposing raw keys unnecessarily.

## 15. Scan, Query, Indexes, and Cost: Issues Beyond Injection

Even safely constructed expressions can create queries that waste resources or money:

| Access Pattern | Risk | Mitigation |
| --- | --- | --- |
| `Scan` on large table | Reads broad range before filtering | Prefer key-based `Query` or proper indexes |
| Huge partition query | Many pages, high RCUs, hotspots | Design keys/indexes for access pattern; paginate with quotas |
| Too many filter conditions | Higher complexity and read volume | Cap condition count; consider dedicated access patterns |
| Arbitrary substring search | `contains` is no substitute for a search engine | Scope use case and index; cap string length |
| GSI lacking tenant scope | Index queries can have different keys from base table | Review index permissions and key models independently |
| Narrow projection | Cuts payload yet does not cut item-read RCUs | Use appropriately; never rely on projection to save RCUs |
| Many small batches | Heavy load under concurrent calls | Rate limits, per-tenant quotas, timeouts |

In multi-tenant APIs, a `TENANT#id` key design holds security value only if every table/index operation and write path enforces the verified tenant identifier. In certain designs, IAM can restrict leading keys via condition keys such as `dynamodb:LeadingKeys`; applicability depends on access patterns and actual IAM policies. **Never rely on IAM conditions as the sole layer** when an application uses one shared role across multiple tenants.

## 16. NoSQL Injection vs. Authorization Failure vs. Business Logic Abuse

Three distinct bugs are frequently conflated:

| Symptom | Issue Type | Example |
| --- | --- | --- |
| Client dictates raw `FilterExpression`/`UpdateExpression` or operator fragments | NoSQL expression injection / unsafe query construction | Backend passes client expression string straight to SDK |
| Client chooses unauthorized `tenantId` or `orderId`, though query syntax is valid | Authorization failure (BOLA/IDOR) | Server uses request key without checking scope |
| Client sends valid yet broad filters, loops endlessly, or performs disallowed status changes | Resource / business logic abuse | Large scans, invalid state transitions |

A system can suffer **multiple issues simultaneously**. For example, binding values cleanly with `ExpressionAttributeValues` while taking `tenantId` from the HTTP body allows cross-tenant access without needing injection.

Verification checks should be independent:

1. **Validation:** JSON shape, field types, enums, lengths, min/max, supported operators.
2. **Expression safety:** expression text is server-built; attribute names mapped and values bound.
3. **Authorization:** principal is permitted to read/modify the target resource/tenant/fields.
4. **Cost control:** query access patterns, page caps, timeouts, quotas, rate limits.
5. **Output safety:** no sensitive attributes exposed and no data interpreted as HTML/templates/AI instructions downstream.

## 17. Stored Data and AI Pipelines Remain Untrusted

A string stored in DynamoDB does not automatically become a safe expression fragment for reuse.

~~~text
User enters filter in the app
    → API saves filter using a safe PutCommand
    → Background job reads filter from DynamoDB
    → Job concatenates filter into FilterExpression
    → NoSQL expression injection occurs on subsequent use
~~~

This is **second-order injection**: data is initially stored as a value, yet later injected as syntax.

Defenses:

- Store filters as narrow DTOs like `{field, op, value}` or bounded ASTs, **never storing client-authored raw DynamoDB expressions**.
- When jobs read them back, still run the **server validator and builder** to compile the DTO into an expression.
- Resolve tenant/permissions in the executing job's context; never assume permissions at creation time last forever.
- Version filter schemas if formats evolve.
- When an AI model proposes a filter, treat its output as **untrusted data**; the query tool must enforce schemas, allowlists, and permissions.

Prompt injection inside documents, emails, or search results can trick a model into proposing out-of-scope queries. The decisive safety boundary is **backend tool code refusing raw expressions, unauthorized tables/fields, and out-of-policy writes**.

## 18. DynamoDB PartiQL: Another Language Vulnerable to Concatenation

Beyond the expression API, DynamoDB can execute **PartiQL** statements—a separate query language. If an application lets clients supply raw statements, that creates another code/data boundary to protect.

Wrong:

~~~js
// UNSAFE: customerId is concatenated into PartiQL statement.
const statement =
  'SELECT * FROM "Orders" WHERE customerId = \'' +
  req.body.customerId +
  '\'';
~~~

Better approach: fixed statements with parameter binding supported by the API. Low-level SDK v3 example:

~~~js
import {
  DynamoDBClient,
  ExecuteStatementCommand
} from "@aws-sdk/client-dynamodb";

const client = new DynamoDBClient({});

// customerId is contract-validated; access permissions must be checked separately.
const result = await client.send(new ExecuteStatementCommand({
  Statement:
    'SELECT * FROM "Orders" WHERE PK = ? AND SK = ?',
  Parameters: [
    { S: verifiedTenantPartitionKey },
    { S: validatedOrderSortKey }
  ]
}));
~~~

The `?` markers and `Parameters` list belong to the **PartiQL API**; these are not `ExpressionAttributeValues` from `QueryCommand`. Table names and statement text remain server-fixed. If an application permits dynamic table names or operators, they must be allowlisted or replaced by narrow purpose-built APIs.

**Never treat PartiQL as a way to "bypass" DynamoDB expression restrictions.** Regardless of API choice, contracts, binding, authorization, resource limits, and testing still apply.

## 19. Test Matrix for Dynamo Expression Input

When evaluating an API accepting DynamoDB filter or update inputs, test in an authorized environment with sample data across **at least two tenants** and multiple roles.

| Test Axis | Input / Condition | Expected Outcome |
| --- | --- | --- |
| Wrong type | `filter` is a string, `null`, or malformed nested object | Rejected prior to SDK call |
| Out-of-allowlist field | `internalNotes`, `PK`, or unapproved nested path | Rejected |
| Out-of-allowlist operator | `raw`, `ne`, strings with expression syntax | Rejected |
| Special values | Quotes, expression-like strings, Unicode | Kept as values; expression text unchanged |
| Invalid enum | Status other than `PAID/PENDING/CANCELLED` | Rejected |
| Numeric mismatch | `"100"`, negative, float, huge integer | Rejected per contract |
| `IN` array | Empty, 1 item, max, max+1, duplicates | Bounds respected; values bound |
| `BETWEEN` | Reversed bounds, out-of-range numbers | Rejected |
| Nested path | `profile.city` or dots in attribute name | Only server-defined paths; segments properly aliased |
| Raw `FilterExpression` | Client sends verbatim expression | Never passed to SDK |
| Raw `UpdateExpression` | Client asks to edit `ownerId` or `role` | Blocked with zero side effects |
| Version condition | Mismatched version | Update does not apply |
| Owner condition | Unauthorized modifier | Update rejected |
| Cross-tenant | User A submits tenant B's key | No unauthorized read or write |
| GSI access pattern | Index query where partition omits tenant | Permission policy still enforced |
| Empty filter | No business filter supplied | Scope remains bound to tenant |
| Pagination | Empty page after filter with cursor | Does not drop pages; loop bounded |
| Large scan | Broad or rapid search requests | Quotas and cost caps engage |
| Stored filter | DTO saved and reloaded | Revalidated and compiled at execution time |
| AI-generated filter | Model proposes sensitive field in JSON | Cannot exceed contract permissions |
| PartiQL | Value containing query-language syntax | Stays in `Parameters`; `Statement` unchanged |

### Builder Unit Test Example

~~~js
import { test } from "node:test";
import assert from "node:assert/strict";

test("keeps input inside ExpressionAttributeValues", () => {
  const value = "x OR attribute_exists(secret)";

  const result = buildAllowedFilter([
    { field: "customerEmail", op: "eq", value }
  ]);

  assert.equal(result.expression, "#f0 = :v0");
  assert.deepEqual(result.names, { "#f0": "customerEmail" });
  assert.equal(result.values[":v0"], value);
  assert.equal(result.expression.includes(value), false);
});

test("rejects invalid operators and attributes", () => {
  assert.throws(() => buildAllowedFilter([
    { field: "status", op: "raw", value: "PAID" }
  ]));

  assert.throws(() => buildAllowedFilter([
    { field: "internalNotes", op: "eq", value: "secret" }
  ]));
});

test("rejects excess filters and wrong types", () => {
  const filters = Array.from({ length: 6 }, () => ({
    field: "status", op: "eq", value: "PAID"
  }));

  assert.throws(() => buildAllowedFilter(filters));
  assert.throws(() => buildAllowedFilter([
    { field: "amountCents", op: "gte", value: "1000" }
  ]));
});
~~~

These tests are illustrative and do not replace integration testing against real SDK configuration, IAM, tables/indexes, and data. Checking "payload is absent from expression text" is helpful, yet **does not prove permissions or cost safety**.

## 20. Code Review and Operational Workflow

When encountering a DynamoDB command in source code, follow these steps:

1. **Identify the sink:** `QueryCommand`, `ScanCommand`, `UpdateCommand`, `PutCommand`, `DeleteCommand`, `ExecuteStatementCommand`, or helpers wrapping them.
2. **List all dynamic fields:** `TableName`, `IndexName`, `Key`, all `*Expression` fields, name/value maps, `Limit`, and cursors.
3. **Trace provenance:** does each field come from a constant, authenticated context, client JSON, file, webhook, database, or AI output?
4. **Classify roles:** resource name, attribute name, operator, value, permission predicate, concurrency condition, or projection.
5. **Verify structure:** expression text is built solely from constants/allowlists; values are bound separately; zero raw snippets.
6. **Verify authorization:** tenant, role, item, field, write conditions, IAM/table/index access patterns.
7. **Verify cost:** Query/Scan, RCUs, pre-filter `Limit`, `LastEvaluatedKey`, condition count, rate/quotas.
8. **Verify output:** projections, response DTOs, no raw HTML rendering or elevating metadata into AI instructions.
9. **Write regression tests:** cover not just syntax errors, but unauthorized access and side effects.
10. **Document findings:** source, sink, impact, evidence, remediation, test status.

### Red-Flag Patterns in Code

| Pattern to Spot | Why Inspect Closely? |
| --- | --- |
| `FilterExpression: req.body.filter` | Client can control expression syntax |
| `UpdateExpression: payload.expression` | Client dictates update actions |
| `ExpressionAttributeNames: req.body.names` | May expose unauthorized fields |
| `Key: { PK: req.body.tenantId }` | Tenant scope may not come from auth context |
| `TableName: req.query.table` | Client can select unauthorized resources |
| `ScanCommand` for tenant search | Risks broad reads and high cost |
| `ProjectionExpression` from client input | Can return sensitive fields |
| Raw `ExclusiveStartKey` from query string | Must validate scope and cursor integrity |
| `Statement: "SELECT ... " + input` | PartiQL injection via statement text |
| Stored filter concatenated in worker | Second-order injection risk |

## 21. Self-Practice Scenarios

**Scenario A — `ExpressionAttributeValues` present, yet raw operator accepted.** An API constructs `FilterExpression = field + " " + op + " :v"` and binds `:v`. Is it safe?

**Analysis:** Not yet. The value is separated, yet client-controlled `field`/`op` become syntax. Allowlist `(field, operator)` pairs, map to server-owned attribute names, and assemble expressions from fixed fragments.

**Scenario B — Tenant query using request-supplied tenant ID.** The backend uses `PK = :pk` with safe placeholders, where `:pk` comes from `req.body.tenantId`. Is this an injection bug?

**Analysis:** There may be no NoSQL injection in the binding itself, yet there is an **authorization failure** if clients can pick unauthorized tenants. Tenants must come from verified auth context/policy.

**Scenario C — `FilterExpression` on a full-table `Scan`.** The backend scans and filters by `tenantId`. Why is this weak tenant isolation?

**Analysis:** Filters run after reading and do not reduce read cost; if `tenantId` is client-supplied, permissions can also fail. Prefer proper key/access-pattern queries, IAM, and server authorization.

**Scenario D — Aliased attribute names.** An API lets clients pick any attribute as `#f0`, while using `ExpressionAttributeNames`. Can we conclude it is safe?

**Analysis:** Aliasing keeps name syntax safe; it does not decide whether that attribute is authorized for reading, filtering, or editing. Enforce allowlists and field-level policies.

**Scenario E — `UpdateExpression` from JSON.** A user only has permission to change status, yet the API accepts an arbitrary `updateExpression`. What goes wrong?

**Analysis:** Raw expressions let users target additional attributes and update actions; this is unsafe expression construction / mass assignment. Use narrow DTOs and fixed update expressions with permission/version conditions.

**Scenario F — Query returns an empty array yet includes `LastEvaluatedKey`.** The client stops because page 1 had no items. Is that right?

**Analysis:** No. `FilterExpression` can discard every item on the read page while more pages remain in DynamoDB. Handle cursors properly while capping page count and cost.

**Scenario G — PartiQL built via string concatenation.** An app uses `ExecuteStatementCommand`, concatenating a search keyword into `Statement`. Is it protected because DynamoDB is NoSQL?

**Analysis:** No. PartiQL is a query language with syntax; pass values via `Parameters`, while keeping statements, resources, and operators under server control.

**Scenario H — AI generates syntactically valid JSON filter.** An assistant proposes `{"field":"internalNotes","op":"eq","value":"x"}`. Should it go straight to the query API?

**Analysis:** No. AI output must still pass schemas, field/op allowlists, user permissions, and cost bounds—never treated as a privileged query.

## 22. End-of-Lesson Checklist

- [ ] Inputs for all `KeyConditionExpression`, `FilterExpression`, `ConditionExpression`, `UpdateExpression`, and `ProjectionExpression` usages have been reviewed.
- [ ] **Raw expression strings** from clients, webhooks, files, or AI are rejected when contracts only need business data.
- [ ] `ExpressionAttributeNames` references only **server-approved attributes**, never arbitrary fields.
- [ ] `ExpressionAttributeValues` carries **values** validated for type, length, range, and collection size.
- [ ] Dynamic fields/operators pass through an allowlist matrix with zero paths for raw syntax concatenation.
- [ ] Key conditions enforce **tenant scope** from a verified principal; every GSI/access pattern is reviewed too.
- [ ] `ConditionExpression` on writes protects existence, version, and applicable policies.
- [ ] `UpdateExpression` modifies only permitted fields and actions; no mass assignment.
- [ ] `ProjectionExpression` and response DTOs omit sensitive fields.
- [ ] Queries/Scans enforce cost bounds; filtering/projection is never mistaken for RCU savings.
- [ ] Pagination handles `LastEvaluatedKey` even on empty post-filter pages; public cursors enforce scope and integrity.
- [ ] Table/index names, roles, tenant IDs, keys, and PartiQL `Statement`s cannot be controlled by clients outside contract.
- [ ] Unit/integration tests cover special payloads, multi-tenant permissions, unauthorized writes, condition failures, and cost.
- [ ] Stored data and AI outputs are **revalidated** before entering expressions at new sinks.
- [ ] Every defense layer stays in its lane: **validation**, **expression construction**, **authorization**, **resource limits**, and **output safety**.

## 23. Key Takeaways

- **DynamoDB expressions are a syntax-bearing language**; concatenating untrusted input into `*Expression` introduces NoSQL expression injection risks.
- **ExpressionAttributeNames** represents attribute names; **ExpressionAttributeValues** represents values. Neither makes arbitrary client-supplied expressions safe.
- Every field and operator must be **allowlisted and mapped server-side**; data is type-checked and passed via value placeholders.
- `KeyConditionExpression` defines key-based read scope; `FilterExpression` filters post-read and **does not replace authorization or reduce RCUs**.
- `ConditionExpression` and `UpdateExpression` are sensitive write boundaries; protect permissions, versions, and editable fields.
- Partition keys/tenants, IAM, projections, indexes, pagination, query costs, and downstream sink protections are **independent defense layers** alongside injection prevention.
- When using DynamoDB PartiQL, keep **Statement** under server control and pass values via **Parameters**, while continuing to enforce authorization and resource budgets.
