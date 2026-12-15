# SCIM Filter: Querying and Reconciling Identity Resources in the IAM Lifecycle

A **SCIM filter** is a conditional syntax used to search for **User**, **Group**, or other SCIM resources based on their attributes. In **SCIM 2.0 — System for Cross-domain Identity Management**, filters let clients ask service providers questions like: “Which User has this `userName`?”, “Which group has a matching `displayName`?”, “Which accounts are currently `active`?”, or “Which users have a work email in a given domain?”.

For example, before provisioning a new employee into an app, IAM may run the filter `userName eq "lan@example.invalid"` to check whether the target app already has a matching User. During **Mover**, IAM can look up relevant groups and check memberships; during **Leaver**, filters help **locate accounts to revoke** or audit accounts still `active`. However, **a search result is neither an identity decision nor an authorization decision**: verify binding to the right person, authoritative data sources, policies, and actual state before modifying resources.

This lesson belongs to the **SCIM provisioning** chapter in the **IAM (Identity and Access Management) identity lifecycle** module under the **Joiner–Mover–Leaver (JML)** model. It connects SCIM filters to **IdP, SSO, RBAC/ABAC, service accounts, auditing, deprovisioning, and reducing residual access**. The goal is to write, read, and validate filters accurately, recognize service provider limits, and design queries that are both safe and effective for reconciliation.

> **Principle to remember:** **SCIM filters select resources**, not authorization grants. The server must still authenticate and authorize the client executing the query; the application must still evaluate per-resource permissions; and IAM must still verify links across accounts.

## 1. Where Do Filters Sit in SCIM Architecture?

SCIM defines resources and an HTTP protocol for cross-system identity management. One side typically acts as the **SCIM client** (IdP, IAM/IGA, or provisioning connector), while the other is the **SCIM service provider** (target application).

~~~mermaid
flowchart LR
    HR["HRIS / contractor source"] --> IAM["IAM/IGA: identity, JML, policy"]
    IAM --> IDP["IdP: SSO login and attributes"]
    IAM --> CLIENT["SCIM client / connector"]
    CLIENT -->|GET /Users?filter=...| SCIM["SCIM service provider"]
    SCIM --> DB["User / Group / entitlement state"]
    SCIM -->|ListResponse / resource| CLIENT
    CLIENT -->|Authorized POST / PATCH / DELETE| SCIM
    SCIM --> APP["Application: accounts, groups, roles"]
    APP --> AUTHZ["RBAC/ABAC: resource controls"]
    APP --> AUD["Readback, reconciliation, audit"]
    AUD --> IAM
~~~

Filters belong to the **query or search step**. They support provisioning tasks, yet **never replace create/update/delete operations**:

| Task | Typical Method / Mechanism | Role of Filter |
| --- | --- | --- |
| Find user by username | `GET /Users?filter=...` or `POST /Users/.search` if supported. | Finds Users matching conditions. |
| Find group by name | `GET /Groups?filter=...`. | Finds matching Group; must verify ID afterward. |
| Read user when SCIM ID is known | `GET /Users/{id}`. | **No filter needed** if ID is already verified. |
| Create new user | `POST /Users`. | Search may run first to prevent duplicates, yet `POST` performs creation. |
| Update user | `PATCH /Users/{id}` or `PUT` as supported. | Filter may find the exact ID first; PATCH body is a separate step. |
| Remove a group member | `PATCH /Groups/{id}` with path `members[value eq "..."]`. | That is a **valuePath inside SCIM PATCH**, not the `filter` query parameter. |
| Revoke account in Leaver | Typically `PATCH active=false` or target-supported action per policy. | Filter helps locate/reconcile accounts; does not itself deactivate accounts. |
| Check resource access permission | Application policy, RBAC/ABAC, or corresponding engine. | **Never use a filter as proof of authorization.** |

### 1.1. SCIM Users Differ from IdP Accounts

An employee might have IAM identity `person-2048`, IdP account `idp-user-581`, and SCIM User `u-9008` in an application. These IDs have **different scopes**. Filters from client to application must use **attributes and values in the target app's schema**, rather than assuming the IAM ID equals the provider's `User.id`.

If a user already has a mapped and verified **target account ID**, `GET /Users/u-9008` is usually clearer than `filter=userName eq "..."`. Filters are most useful during **discovery, correlation, or investigation**, not necessarily as the default call for every update.

## 2. Core Syntax Under SCIM 2.0

SCIM 2.0 defines filter syntax in **RFC 7644, Section 3.4.2.2**, with attribute paths following the **RFC 7643** model. A filter expresses a predicate evaluated as **true or false** for each resource.

Simple pattern:

~~~text
<attributePath> <comparisonOperator> <comparisonValue>

Examples:
userName eq "lan@example.invalid"
active eq true
name.familyName sw "Ng"
meta.lastModified gt "2026-11-01T00:00:00Z"

Or presence check:
nickName pr
~~~

Terminology table:

| Component | Meaning | Examples |
| --- | --- | --- |
| **`attrPath`** | Schema-recognized resource attribute path. | `userName`, `name.familyName`, `externalId`. |
| **Comparison operator** | Comparison over values/attributes. | `eq`, `co`, `pr`. |
| **Comparison value** | Literal matching the attribute's type. | `"Lan"`, `true`, `25`, datetime string. |
| **Logical expression** | Combines conditional expressions. | `and`, `or`, `not (...)`. |
| **ValuePath** | Evaluates an element within a multi-valued complex attribute. | `emails[type eq "work" and value co "@example.invalid"]`. |

**Filters are not SQL**—there is no `SELECT`, `JOIN`, or arbitrary programming expression. Nor are they **regex**. Instead of letting users enter an “all-powerful query,” clients should construct expressions strictly from attributes and operators actually supported by the product and server.

### 2.1. Comparison Operators

| Operator | Name | Example | Notes |
| --- | --- | --- | --- |
| `eq` | equals | `userName eq "lan@example.invalid"` | Equality check per attribute semantics. |
| `ne` | not equals | `userType ne "Employee"` | Not the same as “attribute absent”; consider missing values per filter semantics. |
| `co` | contains | `displayName co "Lan"` | Substring match. |
| `sw` | starts with | `userName sw "lan."` | Prefix match. |
| `ew` | ends with | `emails.value ew "@example.invalid"` | Suffix match. |
| `pr` | present | `externalId pr` | Takes no literal; checks whether attribute is present. |
| `gt` | greater than | `meta.lastModified gt "2026-11-01T00:00:00Z"` | For orderable types like dateTime and number. |
| `ge` | greater/equal | `meta.created ge "2026-10-01T00:00:00Z"` | Greater than or equal per data type. |
| `lt` | less than | `meta.created lt "2026-12-01T00:00:00Z"` | Less than. |
| `le` | less/equal | `meta.created le "2026-11-30T23:59:59Z"` | Less than or equal. |

Comparisons depend on **data type** and **schema metadata**, not just visual syntax. `"25"` is a string while `25` is a number; `"true"` is a string while `true` is a boolean. Never apply `co` to a boolean field or expect the server to auto-cast mismatched syntax.

### 2.2. Logical Operators and Parentheses

Conditions can combine using `and`, `or`, and negation `not`, with parentheses to make intent unambiguous:

~~~text
active eq true and userType eq "Employee"

userType eq "Employee" or userType eq "Contractor"

active eq true and (userType eq "Employee" or userType eq "Contractor")

not (active eq true)

(userName sw "lan" or name.familyName eq "Tran") and active eq true
~~~

**Prefer parentheses whenever mixing `and` and `or`** so both human readers and servers interpret intent clearly. Do not rely on guessing operator precedence from SQL or another language.

Operators/keywords and attribute names follow case-insensitive rules under SCIM; **string values** are still compared according to the attribute's `caseExact` metadata and provider settings. Do not assume all person names, emails, or IDs are case-insensitive.

### 2.3. String, Number, Boolean, and DateTime Literals

~~~text
userName eq "lan@example.invalid"             # String
active eq false                                 # Boolean, unquoted
employeeNumber eq "004281"                      # Example HR ID preserving leading zeros
meta.lastModified ge "2026-11-01T00:00:00Z"    # DateTime string representation
roles pr                                        # Presence check
~~~

Lines after `#` here are **explanatory notes in the doc only**, not a comment syntax in the SCIM filter grammar. **Never send lines containing `# ...`** as filters.

In the Enterprise User extension, `employeeNumber` belongs to the extension URN, not automatically as a top-level attribute of SCIM User. Section 5 explains the exact reference syntax.

**Distinguish `active eq false` from `active pr`:** an `active` attribute with value `false` is still present; `pr` is not JavaScript's “truthy” check.

## 3. Filtering Simple and Nested Attributes

The SCIM schema distinguishes simple, complex, and multi-valued attributes. Filter paths must respect that structure.

Illustrative User example:

~~~json
{
  "schemas": ["urn:ietf:params:scim:schemas:core:2.0:User"],
  "id": "u-9008",
  "userName": "lan@example.invalid",
  "active": true,
  "name": {
    "givenName": "Lan",
    "familyName": "Nguyen",
    "formatted": "Nguyen Lan"
  },
  "emails": [
    {
      "value": "lan@example.invalid",
      "type": "work",
      "primary": true
    },
    {
      "value": "lan.personal@example.invalid",
      "type": "home"
    }
  ],
  "meta": {
    "resourceType": "User",
    "created": "2026-10-15T08:00:00Z",
    "lastModified": "2026-11-18T13:20:00Z"
  }
}
~~~

Possible expressions:

| Filter | Meaning |
| --- | --- |
| `userName eq "lan@example.invalid"` | Compares simple string attribute. |
| `active eq true` | Compares boolean. |
| `name.familyName eq "Nguyen"` | Compares a **sub-attribute** of a complex attribute. |
| `meta.lastModified gt "2026-11-01T00:00:00Z"` | Compares timestamp attribute inside `meta`. |
| `emails.value co "@example.invalid"` | Finds Users with at least one matching email value, if provider supports filtering this sub-attribute. |
| `emails pr` | Finds Users where emails is present per provider/SCIM semantics. |
| `emails[type eq "work" and value eq "lan@example.invalid"]` | Requires a single email element matching both type and value. |

**Important note:** never assume every server supports filtering on all complex attributes/sub-attributes. Check **`/Schemas`**, `/ServiceProviderConfig`, resource capabilities, and run real tests.

## 4. ValuePath: Conditions on the Same Array Element

This is the easiest mistake to make when filtering **multi-valued complex** attributes. Consider a User with:

~~~json
{
  "emails": [
    { "type": "work", "value": "lan@company.example.invalid" },
    { "type": "home", "value": "lan@personal.example.invalid" }
  ]
}
~~~

### 4.1. Two Independent Conditions Need Not Match the Same Element

~~~text
emails.type eq "work" and emails.value co "personal"
~~~

This expression can evaluate to true because **one email has type=work** and **another email contains "personal"**. It does not bind both conditions to the same element. This is a dangerous logic bug if a client uses the result to infer a verified work email.

### 4.2. Bracketed ValuePath Binds to the Same Element

~~~text
emails[type eq "work" and value co "personal"]
~~~

This requires **at least one email in the array** to satisfy **both** type and value conditions. On the sample data, it **does not match**. To find the right work email:

~~~text
emails[type eq "work" and value eq "lan@company.example.invalid"]
~~~

**Practical rule:** whenever a single array element must satisfy multiple conditions simultaneously, use proper **valuePath** syntax instead of combining independent `emails.subAttribute` clauses.

### 4.3. ValuePath Does Not Prove Email Verification

Having `emails[type eq "work"]` does not prove the person is currently employed or owns that work email. The attribute may have been entered by a client or synced from an unverified source. **Identity proofing, HRIS source, employment state, account linking, and permissions** must still follow policy.

## 5. Filtering Enterprise User Extension Attributes

Beyond the **Core User schema**, SCIM provides the **Enterprise User** extension with organizational fields such as `employeeNumber`, `department`, `division`, `costCenter`, or `manager` per supported structure.

Illustrative resource:

~~~json
{
  "schemas": [
    "urn:ietf:params:scim:schemas:core:2.0:User",
    "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User"
  ],
  "id": "u-9008",
  "userName": "lan@example.invalid",
  "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User": {
    "employeeNumber": "004281",
    "department": "Finance",
    "manager": {
      "value": "u-1000"
    }
  }
}
~~~

Filters use an attribute path with the **schema URI**:

~~~text
urn:ietf:params:scim:schemas:extension:enterprise:2.0:User:employeeNumber eq "004281"

urn:ietf:params:scim:schemas:extension:enterprise:2.0:User:department eq "Finance"
~~~

Some providers accept shorthand syntax, custom mappings, or proprietary field names; those differences **do not make shorthand syntax portable standard SCIM**. Clients must consult `/Schemas` and the target contract to verify whether the extension is advertised, populated, and filterable.

### 5.1. Employee Number Is Not a SCIM Account ID

| Value | Controller / Scope | What Can It Be Used For? |
| --- | --- | --- |
| `id` | Assigned by service provider to resource at target. | `GET /Users/{id}` or exact target operations. |
| `externalId` | Client-supplied, provider-supported; meaning/scope defined by integration. | Aids correlation if uniqueness contract is clear. |
| Enterprise `employeeNumber` | HR data in extension, per org source and policy. | Aids reconciliation with HRIS; requires uniqueness scope/authoritative source. |
| `userName` | Login/identifier managed by SCIM provider per schema. | Aids account lookup; mutable per policy. |
| IAM identity ID | Internal IAM/IGA. | Links a person across multiple app accounts. |
| IdP OIDC `(iss, sub)` | Issuer and subject supplied by OP. | Links SSO login to accounts per trust contract. |

`externalId` is **not** `User.id`, and `employeeNumber` can collide across legal entities, rehires, or two HRIS sources without namespacing. **Never auto-bind a User to a person simply because a filter returned one result**; inspect issuer/source, tenant, employment record, and correlation policy.

## 6. Executing Filters via GET

SCIM supports querying collections over HTTP, commonly with the `filter` query parameter. Example:

~~~http
GET /scim/v2/Users?filter=userName%20eq%20%22lan%40example.invalid%22&startIndex=1&count=20 HTTP/1.1
Host: scim.example.invalid
Accept: application/scim+json
Authorization: Bearer <provisioning-access-token>
~~~

Decoded filter:

~~~text
userName eq "lan@example.invalid"
~~~

**The `filter` value in a URL must be percent-encoded** per URI rules. Spaces, quotes, `@`, `[`, `]`, and special characters in particular must be properly encoded in URLs. Never manipulate strings with unescaped slicing/concatenation.

### 6.1. Sample ListResponse

~~~json
{
  "schemas": [
    "urn:ietf:params:scim:api:messages:2.0:ListResponse"
  ],
  "totalResults": 1,
  "startIndex": 1,
  "itemsPerPage": 1,
  "Resources": [
    {
      "schemas": ["urn:ietf:params:scim:schemas:core:2.0:User"],
      "id": "u-9008",
      "userName": "lan@example.invalid",
      "active": true
    }
  ]
}
~~~

Meaning:

- `totalResults`: total matching resources reported by the provider.
- `startIndex`: page offset, **1-based** in SCIM.
- `itemsPerPage`: actual item count in this page.
- `Resources`: matching resources on the page, which may omit some attributes if the server applies projection/permissions.

**`HTTP 200` with a ListResponse does not mean a matching user exists.** Zero matches normally return `totalResults: 0` and an empty/omitted list per provider contract. Clients must inspect both counts and actual data before deciding to create a new account.

### 6.2. Filtering Groups by Name

~~~http
GET /scim/v2/Groups?filter=displayName%20eq%20%22finance-readers%22 HTTP/1.1
Accept: application/scim+json
Authorization: Bearer <provisioning-access-token>
~~~

Once the right Group is found, **persist its actual `id`**. Group `displayName` can be renamed or collide across targets/tenants without global uniqueness contracts. Membership edits should target verified Group IDs.

### 6.3. Filtering Does Not Mean Permission to View Every User

SCIM endpoints handle sensitive identity, relationship, and group data. Servers must **authenticate clients, authorize queries, restrict returned fields, and enforce tenant isolation**. A syntactically valid query may return `403`, scope-filtered results, or privacy denials. **Never tweak filters to bypass access limits**; use credentials/scopes properly authorized for the IAM workflow.

## 7. POST Search: Filter Inside JSON Instead of Query String

SCIM defines a **search request** using `POST` with a JSON body, useful when expressions are long or contain many characters requiring encoding. The endpoint may be `/Users/.search`, `/Groups/.search`, or `/.search` depending on provider capabilities.

~~~http
POST /scim/v2/Users/.search HTTP/1.1
Host: scim.example.invalid
Authorization: Bearer <provisioning-access-token>
Content-Type: application/scim+json
Accept: application/scim+json

{
  "schemas": [
    "urn:ietf:params:scim:api:messages:2.0:SearchRequest"
  ],
  "filter": "active eq true and emails[type eq \"work\" and value co \"@example.invalid\"]",
  "startIndex": 1,
  "count": 100
}
~~~

The JSON body holds the filter string escaped per JSON rules. Once parsed, the server evaluates:

~~~text
active eq true and emails[type eq "work" and value co "@example.invalid"]
~~~

**Not every service provider implements POST search or identical alternative endpoints.** Inspect capability metadata and test the target. If the app only supports GET collection filters, the client must use compatible integration or other authorized reconciliation strategies.

### 7.1. When to Choose GET vs. POST

| Criterion | GET with `filter` | POST `.search` |
| --- | --- | --- |
| Short expressions, simple URLs | Convenient. | Still usable if supported. |
| Long expressions, many special characters | Subject to gateway/proxy URL limits. | JSON body is usually easier to manage. |
| Infrastructure logs | Query strings may appear in access logs. | Bodies appear less in default access logs, though still need protection. |
| Caching/proxies | May be affected by caching if designed unsafely. | Ensure caches and proxies apply appropriate policies. |
| Compatibility | Depends on `filter.supported` and provider. | Depends on provider search endpoint support. |

**POST search is a read/search operation**, not “POST create.” Never confuse `POST /Users/.search` with `POST /Users`.

## 8. How SCIM PATCH valuePath Differs from Query Filters

A filter-like expression appears in two easily confused contexts:

1. **Query filter** in `GET /Users?filter=...` or SearchRequest, used to **find resources**.
2. **ValuePath** in `PATCH`, such as `members[value eq "u-9008"]`, used to select **elements inside an already-known resource**.

Example: group `g-prod-23` contains User `u-9008`. IAM determines membership must be revoked on Mover/Leaver:

~~~http
PATCH /scim/v2/Groups/g-prod-23 HTTP/1.1
Authorization: Bearer <provisioning-access-token>
Content-Type: application/scim+json

{
  "schemas": [
    "urn:ietf:params:scim:api:messages:2.0:PatchOp"
  ],
  "Operations": [
    {
      "op": "remove",
      "path": "members[value eq \"u-9008\"]"
    }
  ]
}
~~~

**Exact explanation:**

- `/Groups/g-prod-23` identifies **the Group to edit**.
- `members[...]` is a **PATCH operation path**, not a `filter` query parameter.
- `value eq "u-9008"` selects the member entry whose `value` is the SCIM User ID at that provider.
- `remove` requests removing that membership per server PATCH behavior.
- A successful PATCH requires **GETting the Group/membership again** and, when needed, **verifying actual permissions in the app**.

**Never assume “infinite PATCH remove retries always succeed.”** Providers differ in handling missing paths, optimistic concurrency, and responses. Safe retries should **re-read state first** before deciding to try again.

### 8.1. Why Not Replace the members List with an Old Snapshot?

Replacing the entire `members` array via `PUT` or PATCH replace from a stale record can accidentally **delete newly added people** or **re-add someone just removed**. Whenever snapshot writes are unavoidable, use concurrency/ETag/`If-Match` if supported and read back after writing.

**Never confuse a filter with a transaction.** Filters locate resources or elements, yet provide no concurrency locking, cross-app atomicity, or instant enforcement guarantees.

## 9. Server Filter Capabilities: ServiceProviderConfig and Schemas

SCIM defines metadata resources for capability discovery, notably:

- `GET /ServiceProviderConfig`: capabilities such as filter, PATCH, bulk, sort, ETag support, and limits.
- `GET /Schemas`: schema/attribute definitions published by the provider.
- `GET /ResourceTypes`: resource types and corresponding extension schemas.

Illustrative excerpt of `/ServiceProviderConfig`:

~~~json
{
  "schemas": [
    "urn:ietf:params:scim:schemas:core:2.0:ServiceProviderConfig"
  ],
  "filter": {
    "supported": true,
    "maxResults": 200
  },
  "patch": {
    "supported": true
  },
  "sort": {
    "supported": false
  },
  "etag": {
    "supported": true
  }
}
~~~

**This is an abbreviated example**, not the full mandatory resource. Never infer that a real provider supports every filter combination merely because `filter.supported = true`. Complex paths, extension schemas, deep pagination, or `not` clauses may have implementation limits and need testing.

### 9.1. `caseExact` and `returned` in Schemas

SCIM schema metadata can describe types, multi-valuedness, `caseExact`, `uniqueness`, `mutability`, `returned`, and sub-attributes. They govern how clients interpret filters and results:

| Schema Property | Impact |
| --- | --- |
| `type` | Identifies string, boolean, number, dateTime, complex, etc. for accurate comparison. |
| `multiValued` | Indicates multiple values are possible; requires valuePath and same-element conditions. |
| `caseExact` | Governs case sensitivity semantics for string matching. |
| `uniqueness` | States uniqueness constraints within the schema-defined scope. |
| `mutability` | Specifies edit rules; impacts provisioning workflows. |
| `returned` | Governs when attributes appear in representations; never equate “absent from response” automatically with “absent from DB.” |

For extensions or non-filterable attributes, providers may reject requests. **Never replace schema metadata with guesses from a single sample JSON response.**

### 9.2. When a Provider Does Not Support Filtering

SCIM may reject filters either because filtering is unimplemented or because the filter is invalid. Under the SCIM protocol, **`501 Not Implemented`** may indicate lack of filtering support; syntax errors typically return **`400 Bad Request`**, possibly with SCIM error type `invalidFilter`.

Clients should:
1. Inspect advertised capabilities.
2. Restrict filters to attributes/operators supported by the provider.
3. Use stored ID records whenever available.
4. Fall back to **bounded paginated reads and reconciliation** only when allowed by security, scale, and data policies.
5. Alert operators when accounts cannot be located with required confidence; **never guess** target IDs.

## 10. Pagination, Sorting, and Unstable Result Sets

SCIM paginates with `startIndex` and `count`. `startIndex` is **1-based**, and `count` is the page size requested by the client, though providers may cap or return fewer items.

~~~http
GET /scim/v2/Users?filter=active%20eq%20true&startIndex=1&count=100 HTTP/1.1
Authorization: Bearer <provisioning-access-token>
Accept: application/scim+json
~~~

To walk multiple pages, the client uses returned `itemsPerPage` and `totalResults` per provider semantics while handling data mutations during scans.

### 10.1. Example Reconciliation Scan Flow

~~~text
Target filter: active eq true

Page 1: startIndex=1, count=100
Response: totalResults=245, itemsPerPage=100

Page 2: startIndex=101, count=100
Response: totalResults=245, itemsPerPage=100

Page 3: startIndex=201, count=100
Response: totalResults=245, itemsPerPage=45
~~~

This is a **static dataset example**. In reality, Joiner, Mover, and Leaver events can occur between pages, shifting totals and element positions. **SCIM pagination does not guarantee an atomic snapshot** while the provider mutates data.

### 10.2. Recommendations for Large-Scale Reconciliation

- Separate **inventory scans** from **single-user lookups**; single-user lookups should use indexed keys or stored mappings.
- Prefer narrow filters on `id`/`externalId`/`userName` or compatible attributes instead of full scans when unnecessary.
- Bound `count` and duration; respect `maxResults`, rate limits, and data access permissions.
- If the provider supports `sortBy` and `sortOrder`, use them to improve stability, yet **sorting does not replace snapshot isolation**.
- For incremental reconciliation, consider `meta.lastModified` per the provider's timestamp contract, paired with **overlap windows, deduplication, and current-state checks** to reduce missed records.
- For fast-changing or high-criticality data, run **periodic full reconciliation** or other authorized sync mechanisms.
- Log start/end times, query scope, page counts, missing/duplicate entries, and unresolved errors.

**Never assume `meta.lastModified` always reflects every group membership change or in-app entitlement.** Verify whether the target updates that timestamp and allows filtering on it.

## 11. Safe String Filtering and Normalization

### 11.1. Never Concatenate User Values Unescaped Into Filters

Filters wrap strings in quotes. If a client builds:

~~~text
filter = 'userName eq "' + userSuppliedName + '"'
~~~

a value containing `"`, `\\`, or special characters can break syntax, producing wrong results or unexpected filter expansion if the app/server validates loosely.

JavaScript example **illustrating how to build a filter for a fixed attribute**:

~~~javascript
function buildUserNameFilter(userName) {
  if (typeof userName !== "string" || userName.length > 256) {
    throw new Error("Invalid username");
  }

  // Accept only a fixed attribute name from the application.
  // JSON string literals have escaping rules compatible with
  // string literals in SCIM filters.
  return "userName eq " + JSON.stringify(userName);
}

const filter = buildUserNameFilter('lan"test@example.invalid');
const uri = "/scim/v2/Users?filter=" + encodeURIComponent(filter);
~~~

**This is not a complete SCIM library.** Production code must verify character limits, encoding, normalization, attribute types, client library escaping, and provider specifics. If callers can choose filter attributes, attributes and operators must come from an **approved schema allowlist**, never raw filter fragments from untrusted clients.

### 11.2. Normalization Can Alter Results

Fields like `userName`, email, or employee number have policies:
- Case-sensitive or case-insensitive?
- Unicode or whitespace normalization?
- Multiple emails/aliases allowed?
- Recyclable after Leaver?
- Uniqueness scoped to one tenant, one directory, or enterprise-wide?
- Mutable on name change, department transfer, or rehire?

An `eq` filter is only accurate when the client understands **attribute semantics**. Never blindly lowercase emails or strip Vietnamese diacritics assuming the server applies the same rules, especially when `caseExact=true`.

### 11.3. Prevent Filters from Becoming Employee Enumeration Tools

Queries like `userName sw "a"` or `emails.value co "@company.example.invalid"` can be abused to enumerate accounts. Enforce:

- Authentication and authorization for SCIM API clients.
- Least-privilege scopes, tenant isolation, and resource type limits.
- Rate limiting, size/result caps, timeouts, and appropriate logging.
- Returning only policy-required attributes; PII protection and auditing.
- Never exposing SCIM endpoints to unauthorized end users.
- Never using filter responses to leak account existence through public support messages.

## 12. Filters in Joiner Workflows

### 12.1. Pre-Creation Account Correlation

When a new employee starts, HRIS/Identity Enrollment confirms **person identity**, employment record, and authoritative attributes. The SCIM client must check whether a valid target account already exists.

Reference workflow:

~~~mermaid
flowchart TD
    H["HRIS: Joiner, identity/employee record"] --> I["IAM verifies identity and effective date"]
    I --> B{"Target account binding exists?"}
    B -->|Yes| G["GET /Users/{id}, verify owner and status"]
    B -->|No| F["SCIM filter using valid correlation key"]
    F --> R{"Candidate count and confidence?"}
    R -->|0 candidates| C["Create new after policy & condition checks"]
    R -->|1 candidate needing verification| V["Confirm source, tenant, user mapping"]
    R -->|Multiple or conflicting| M["Halt: manual identity review"]
    V -->|Certain match| L["Save IAM identity ↔ target account ID"]
    V -->|Mismatch| M
    C --> L
    G --> L
    L --> P["Provision entitlements per RBAC/ABAC"]
    P --> A["Readback and audit"]
~~~

### 12.2. Recommended Lookup Order

| Step | Condition | Action |
| --- | --- | --- |
| 1 | IAM stores a trusted target account ID. | `GET /Users/{id}` and verify attributes/status. |
| 2 | No binding; provider supports `externalId` with contractual uniqueness. | Query `externalId eq "..."` within the right tenant. |
| 3 | Verified HR extension employee number available. | Filter via Enterprise User attribute path; check uniqueness scope. |
| 4 | Only username/email available. | Filter to find **candidates**; never treat a single hit as absolute proof of identity. |
| 5 | Cannot resolve reliably. | Halt or route to review; never auto-link or overwrite accounts. |

**Finding 0 results does not prove absolutely that no user exists**: the server may restrict scope, lack filter support, lag in sync, or store aliases. For critical apps, evaluate correlation reliability before creating anew to prevent duplicates and orphan accounts.

## 13. Filters in Mover: Groups, Roles, and Status

When an employee changes roles, IAM must recompute **desired access** from active assignments, RBAC/ABAC, approvers, and SoD. Filters locate resources to update, yet do not themselves define valid permissions.

Example of an employee transferring from Operations to Finance:

| Object | Prior State | Desired After | Task |
| --- | --- | --- | --- |
| `ops-prod-deployers` | Member. | No longer valid. | Locate Group ID, remove membership, read back. |
| `finance-report-readers` | Not yet member. | Granted after policy/approval. | Locate Group ID, add exact member, verify. |
| `all-employees` | Member. | Still valid. | Keep unchanged. |
| `cloud-admins` via nested group | Indirect access path. | No longer valid. | Trace access path and revoke at authoritative source. |
| `finance-payment-approve` | Not yet member. | Lacks approval/SoD. | Never auto-grant simply because role name matches. |

### 13.1. Finding Groups and Checking Members

Clients can filter:

~~~text
displayName eq "ops-prod-deployers"
~~~

Then capture the exact `Group.id` and inspect `members` if returned and supported. Some providers support finding Groups containing a User via a filter like:

~~~text
members.value eq "u-9008"
~~~

However, **filtering on group members is not guaranteed across all providers**. Many systems do not represent **nested groups, dynamic groups, directly granted roles, or cloud permissions** fully through SCIM Group resources. Use supplemental APIs or reconciliation when evaluating effective permissions.

### 13.2. Filters Do Not Remove Old Permissions

After locating a group, execute the corresponding **PATCH/provisioning logic** and **check actual state**. A filter response no longer showing the user in a SCIM group **does not prove** local roles, tokens, sessions, or directly granted app permissions are gone. That is the difference between **querying** and **deprovisioning**.

## 14. Filters in Leaver: Disabling, Revoking, and Reconciling

Leaver requires blocking access at the organization-defined time. IAM can use filters to:
- Locate target accounts when lacking a trusted ID binding, within permitted scope.
- Identify accounts still `active` after termination events.
- Check groups/entitlements still attached to the User at the target.
- Spot cases needing remediation when provisioning failed.
- Reconcile against HR-approved Leaver lists.

**Never use an `active eq false` query as an account deactivation action**: a filter only *reads* resources whose attribute is false; it **does not change** `active` on any User.

### 14.1. Example User Disable Plan

Once `User.id = u-9008` is verified, a valid operation if supported by the server:

~~~http
PATCH /scim/v2/Users/u-9008 HTTP/1.1
Authorization: Bearer <provisioning-access-token>
Content-Type: application/scim+json

{
  "schemas": [
    "urn:ietf:params:scim:api:messages:2.0:PatchOp"
  ],
  "Operations": [
    {
      "op": "replace",
      "path": "active",
      "value": false
    }
  ]
}
~~~

**`active=false` is a SCIM resource state**; the application may handle sessions, local logins, tokens, and entitlements separately. After PATCH, run `GET /Users/u-9008` and check actual application access rather than stopping at the success response.

### 14.2. Denying Sign-In at the IdP Does Not Block All Targets

**IdP/SSO** controls user login authentication per policy, while **SCIM** updates Users/Groups at targets. Disabling the IdP blocks new logins, yet app sessions, API keys, personal access tokens, or local accounts may remain open. **SCIM filters can help discover accounts**, while blocking access requires per-system deprovisioning and readback.

## 15. Special Case: Service Accounts and Workloads

**Service accounts** or **workload identities** may appear as SCIM Users in some applications, yet must never be assumed to belong to an HRIS employee or follow that person's JML events.

For example, job `billing-etl` uses account `svc-billing-01` in group `report-readers`. When the engineer owning the workload changes roles:
1. Check the service identity's new **owner/team**.
2. Revoke unneeded personal administrative rights.
3. Evaluate secrets/certificates and whether the former owner still has access.
4. Change workload group memberships only when **service needs/permission policies** change.
5. Maintain audit trails and rotation/deprovisioning schedules per workload lifecycle.

Filtering by `svc-*` or `userType eq "Service"` is purely a **data convention** if actually adopted by the provider/org; no universal standard guarantees all service accounts carry that `userType`. Never strip permissions from a running workload simply because a name filter matched “svc”.

## 16. End-to-End Scenario: Joiner → Mover → Leaver

**Context:** A company runs HRIS, IAM/IGA, an SSO IdP, and a SCIM-capable Analytics app. Employee **Lan** has IAM identity `person-2048` and employee number `004281`. The Analytics provider uses `User.id = u-9008` and dedicated Group resources.

### 16.1. Joiner — Finding the Exact User Before Creating

~~~text
IAM knows: person-2048; employeeNumber=004281
Target Analytics: no account binding in inventory yet

Step 1: Check target schemas/ServiceProviderConfig.
Step 2: Query Enterprise employeeNumber or externalId if supported by contract.
Step 3: Evaluate results; if conflicting, route to manual review.
Step 4: Create or link User, store User.id=u-9008.
Step 5: Grant approved groups/permissions, read back.
~~~

Never auto-conclude “a user with the same email is the same person.” Verify HR source, tenant, relationship ID, and account history, especially when emails/usernames were ever recycled.

### 16.2. Mover — Removing Old Groups, Not Only Adding New Ones

When Lan transfers to Finance, IAM computes desired state:

~~~text
KEEP:      all-employees
REMOVE:    ops-prod-deployers
GRANT:     finance-report-readers (if policy/approval valid)
REVIEW:    direct app roles, nested groups, temporary exceptions
~~~

The connector queries Group `displayName` to get `Group.id` in the right tenant and uses standard/supported membership paths to remove the matching User ID. Then it reads back the Group and reconciles actual permissions. **A filter finding the right Group does not revoke permissions itself.**

### 16.3. Leaver — Stopping Access on Time

When HRIS emits a Leaver event:
- IAM uses the stored `u-9008` binding instead of re-searching by email.
- SCIM PATCH or equivalent disables the account at the policy cutoff.
- Check Group memberships and app sessions/tokens/local logins.
- Read back the target and record remediation status if access remains.

**Expected outcome:** IdP rejects new logins and all required Analytics access paths for Lan are blocked; never treat a passing GET filter as proof of completed offboarding.

### 16.4. Example Audit Record for Queries and Correlation

This is **illustrative internal JSON**, not an RFC SCIM event schema:

~~~json
{
  "workflowId": "iam-joiner-2048",
  "eventId": "hr-joiner-2026-184",
  "target": "analytics-scim",
  "query": {
    "resourceType": "User",
    "filterTemplate": "externalId eq <bound-value>",
    "resultCount": 1,
    "requestId": "scim-search-1042"
  },
  "correlation": {
    "iamIdentityId": "person-2048",
    "scimUserId": "u-9008",
    "status": "VERIFIED_BY_AUTHORITY"
  },
  "provisioning": {
    "accountState": "ACTIVE",
    "verification": "READBACK_COMPLETE",
    "owner": "analytics-app-owner"
  }
}
~~~

**Do not log raw sensitive values** in queries unless required; keep templates, correlation IDs, and resource IDs per policy. Never log access tokens or credentials. A filter result count **never substitutes** for verified person–account linking evidence.

## 17. Common Errors and Troubleshooting

| Symptom | Possible Cause | Troubleshooting |
| --- | --- | --- |
| `400 invalidFilter` | Bad syntax, quotes, escaping, operator, or attributePath. | Check grammar, string literals, percent encoding, schemas. |
| `501 Not Implemented` on filter | Provider does not support filtering. | Check ServiceProviderConfig and approved fallback. |
| `200 totalResults=0` yet admin sees account | Wrong tenant, caseExact, different attribute, unsynced data, or restricted scope. | Verify target, owner, readback by ID and schema. |
| `totalResults>1` on username lookup | Duplicate data or mismatched uniqueness scope. | Never pick first row; block correlation and investigate. |
| Filter `emails.type eq "work" and emails.value co ...` returns odd results | Two conditions satisfied by two different array elements. | Use valuePath on the same element. |
| `employeeNumber` not found | Unsupported extension, missing data, wrong schema URI, or stripped leading zeros. | Check Schemas/ResourceTypes and HR mapping source. |
| Group membership filter returns 0 yet user still has access | Nested group, dynamic group, direct grant, app role, or stale session. | Reconcile effective access, not SCIM Group alone. |
| Long GET query returns 414 or proxy error | URL too long or encoding/gateway limit. | Narrow scope; use POST search if server supports it. |
| Set `active=false` yet account still logs into app | Independent session/token/local login, policy not enforced, or propagation lag. | Read back app, inspect access paths, remediate. |
| Query gets `401/403` | Expired provisioning credential or insufficient scope. | Refresh/rotate credentials per workflow; do not bypass policy. |
| `429 Too Many Requests` | Rate limit, excessive queries, or retry storm. | Bounded backoff and monitoring; do not over-scan. |
| Pagination duplicates/misses users | Dataset mutating mid-read; unstable sort order. | Deduplicate, multi-pass reconciliation, target checks. |
| Group PATCH conflict/version error | Concurrent edit or stale ETag. | Re-read state and build fresh change plan. |
| Filter lookup hits yet links wrong person | Relied on email/username as identity proof. | Check authoritative identity, target binding, and person correlation. |

### 17.1. Illustrative SCIM Error Response

~~~json
{
  "schemas": [
    "urn:ietf:params:scim:api:messages:2.0:Error"
  ],
  "status": "400",
  "scimType": "invalidFilter",
  "detail": "The supplied filter expression is invalid."
}
~~~

This is an example error; specific `detail` text and codes vary by provider. **Never handle every `400` by resending verbatim.** Fix the filter or check schemas/capabilities before retrying.

### 17.2. Root-Cause Investigation Approach

1. **Isolate error layer:** endpoint/tenant, HTTP authentication, SCIM filter syntax, attribute support, data, or account correlation.
2. **Inspect ServiceProviderConfig/Schemas** within authorized scope.
3. **Minimize the filter** to supported attributes to isolate issues; avoid broad queries on sensitive data.
4. **Verify resources by ID** when a valid target ID exists.
5. **Check caseExact, timestamps, encoding**, and returned values.
6. **Monitor rate limits and pagination**; avoid unbounded retries.
7. **Record root cause and remediation owner**, then verify desired/actual state.

## 18. Checklist for Deploying Filters in Production Provisioning

- [ ] Understand clearly that **filters only select resources**; they do not grant permissions or deactivate accounts.
- [ ] Inspect `/ServiceProviderConfig`, `/Schemas`, `/ResourceTypes`, and actual target limitations.
- [ ] Use type-appropriate operators: `eq/ne/co/sw/ew/pr/gt/ge/lt/le`; parenthesize logical conditions clearly.
- [ ] Use valid JSON string literals, accurate boolean/number/dateTime types, and URI percent encoding.
- [ ] For complex multi-valued attributes, use valuePath when conditions must match the same element.
- [ ] When using the Enterprise User extension, reference the full schema URN per supported contract.
- [ ] Understand `caseExact` and uniqueness scopes; never treat email/employeeNumber as absolute identity keys.
- [ ] Maintain stable account bindings; prefer `GET /Users/{id}` when the ID is known.
- [ ] On multiple candidates or conflicting data, route to manual review instead of picking arbitrarily.
- [ ] Run GET/POST searches with valid credentials, least-privilege scopes, result limits, and rate limits.
- [ ] Never allow external clients to pass arbitrary filters/issuers/tenants to read sensitive data.
- [ ] Distinguish query filters from PATCH `members[value eq "..."]`; PATCH requires owners, concurrency control, and readback.
- [ ] Pagination/reconciliation handles mutating datasets, page limits, and time-bounded checks.
- [ ] Joiner verifies source/account; Mover revokes old roles; Leaver disables and blocks active access paths.
- [ ] Account for IdP/SSO, SCIM User/Group, app RBAC/ABAC, sessions/tokens, and direct grants.
- [ ] Service accounts have dedicated owners/lifecycles; never strip access solely by `svc` name or HR owner.
- [ ] Audits cover event/tenant/target ID/owner/outcome without secrets or excess HR data.
- [ ] Filter errors, 401/403/429, delays, and unlinked accounts have remediation owners and verification states.

## 19. Self-Check Exercises

### 19.1. Scenario A — Two Emails on One User

A User has one email with `type=work` and another with `value=lan@personal.example.invalid` and `type=home`. Why can `emails.type eq "work" and emails.value co "personal"` match even though the work email does not contain “personal”? Rewrite it using valuePath to require **the same element** to match both conditions.

### 19.2. Scenario B — Searching Employee Number in an Extension

An organization wants to look up employee number `004281`. The SCIM User uses the Enterprise User extension, yet `employeeNumber eq 4281` returns 0 results. Identify possible causes: wrong schema path, number used instead of string, lost leading zeros, target lacks extension support, data/tenant mismatch, or query policy.

### 19.3. Scenario C — Joiner Collides on Email

IAM runs a Joiner for a new hire. Filtering by email returns **one User**, yet the email previously belonged to a departed employee. May it auto-link and grant access? Propose person/HR source/target ID/tenant criteria to verify before deciding.

### 19.4. Scenario D — Mover Misses a Direct Grant

The connector finds `ops-prod-deployers` and removes the User via SCIM PATCH. Subsequent Group GET shows the member is gone, yet the app still lets them deploy because of a directly granted role. Distinguish **filter result**, **Group membership state**, and **effective access**; propose remediation steps.

### 19.5. Scenario E — Leaver and User Status

With `GET /Users?filter=active eq false`, IAM sees the user is inactive, yet an app API key still works. Why does the filter not prove offboarding is complete? List layers requiring readback and how to attach tickets/owners to residual access.

### 19.6. Scenario F — Syntax-Injected Query

An app concatenates `userName` directly from input into `userName eq "..."`. An input containing quotes alters the filter structure. Describe using **JSON string escaping, encodeURIComponent, and attrPath/operator allowlists**, and why the server must still authorize SCIM API calls.

### 19.7. Scenario G — Scanning a Changing List

IAM scans `active eq true` using `startIndex` and `count`. Mid-scan, HRIS emits three Leavers and two Joiners. Why can users be missed or duplicated? Design deduplication, incremental windows, and full reconciliation to bound drift.

**Key takeaway:** A **SCIM filter** is a conditional query language for **Users/Groups**; it requires accurate **syntax, data types, attribute paths, valuePaths, schema extensions, percent encoding, and provider support**. Never confuse filters with PATCH or authorization; never link accounts solely on matching username/email; never treat `active=false` in a response as sufficient to block all sessions/tokens. In IAM **Joiner–Mover–Leaver**, filters assist in **finding the right resources**, while grant/revocation decisions must rest on **authoritative identity sources, RBAC/ABAC policies, SCIM provisioning, and readback/reconciliation at the target application**.
