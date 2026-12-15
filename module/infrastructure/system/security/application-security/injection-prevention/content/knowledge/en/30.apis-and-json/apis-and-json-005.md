# Prototype pollution: when JSON data alters property inheritance behavior in JavaScript

## Learning objectives

After this lesson, readers will be able to:

1. Explain the **prototype chain**, property lookup, **own properties**, and **inherited properties** of JavaScript objects.
2. Distinguish **prototype pollution** from an ordinary JSON object merely having a key named `__proto__`.
3. Analyze two common paths: **unsafe assignment/merge** with `__proto__` and **dynamic nested property paths** traversing `constructor.prototype`.
4. Distinguish changing the prototype of **one target object** from polluting **`Object.prototype`** affecting many other objects.
5. Trace the trust boundary from HTTP body/query, JSON/YAML parsers, databases, queues, or tenant configuration to object construction, property lookup, and **gadgets/sinks**.
6. Write safe APIs using **schema allowlists, typed DTOs, `Object.hasOwn`, `Map`, null-prototype objects**, and explicit field assignment.
7. Understand why standalone `JSON.parse`, `Object.assign`, object spread, deep merge, TypeScript, `Object.freeze`, and Node `--disable-proto` offer **different scopes of protection**.
8. Test that unexpected data does not mutate prototypes, does not inject inherited properties into authorization decisions, and is not re-interpreted downstream.
9. Distinguish prototype pollution, **mass assignment**, **NoSQL/operator injection**, **DOM XSS**, **command injection**, configuration override, and **authorization bypass**.

## 1. Why is Prototype pollution in the APIs and JSON chapter?

A Node.js backend or JavaScript frontend commonly turns request bodies, query strings, or JSON configuration into **objects**. JavaScript does not only store key/value pairs; many objects also participate in **inheritance via prototypes**.

Danger appears when an application lets clients supply **keys or property paths**, then uses them to mutate an object with a prototype or a shared object graph. If keys are interpreted with **JavaScript property semantics**, data can influence **lookups, default configuration, conditional branches, or invoked APIs**.

That is the mechanism of **prototype pollution**: an unauthorized actor alters a prototype chain or properties on a prototype that other program code trusts when reading attributes.

This lesson sits in the injection prevention module because it crosses the boundary **input-as-data → property/graph semantics → program behavior**. However, not every payload containing `__proto__` produces pollution, and not every pollution leads to remote code execution (RCE).

**Key focus:** external data may choose **values within an approved schema**, never control prototype structure or system authorization decisions.

## 2. The prototype chain and property lookup mechanism

Consider:

```javascript
const base = { color: "blue" };
const item = Object.create(base);

item.id = "item-1";

console.log(item.id);                    // "item-1": own property
console.log(item.color);                 // "blue": inherited property
console.log(Object.hasOwn(item, "id"));  // true
console.log(Object.hasOwn(item, "color")); // false
```

When reading `item.color`, JavaScript:

1. Searches for an own property `color` on `item`.
2. If absent, walks up to `item`'s prototype.
3. Continues traversing successive prototypes until the property is found or the chain ends.

Ordinary objects created via object literals have `Object.prototype` as their prototype:

```javascript
const value = {};
console.log(Object.getPrototypeOf(value) === Object.prototype); // true
```

For many ordinary objects, a property added to `Object.prototype` can appear as an **inherited property** when accessing `value.someKey`. That is why pollution on a shared prototype has wide impact.

Yet **not every object inherits from `Object.prototype`**: `Object.create(null)` creates an object with no prototype; built-ins and class instances have different chains. Actual impact depends on the object graph and how code reads attributes.

## 3. Own properties, inherited properties, and misleading checks

```javascript
const inherited = { isEnabled: true };
const config = Object.create(inherited);
config.theme = "dark";

console.log(config.isEnabled);                      // true
console.log("isEnabled" in config);                 // true
console.log(Object.hasOwn(config, "isEnabled"));    // false
console.log(Object.keys(config));                   // ["theme"]
```

| Check | Includes inherited properties? | Consequence |
| --- | --- | --- |
| `obj.key` | Potentially | Can read values from prototype when own key is absent |
| `obj["key"]` | Potentially | Same as dot lookup |
| `"key" in obj` | **Yes** | Unsuitable for proving the client actually sent the key |
| `Object.hasOwn(obj, "key")` | **No** | Checks own property directly |
| `Object.keys(obj)` | **No**, only own enumerable string keys | Useful when validating shape |
| `Object.entries(obj)` | **No**, only own enumerable string entries | Does not validate schema or nested structure alone |
| `for (const key in obj)` | **Yes**, iterates enumerable inherited keys | Dangerous during unchecked copy/merge |
| `obj.hasOwnProperty(key)` | Method that can be shadowed; absent on null-prototype objects | Prefer `Object.hasOwn` |

**Security issue:** code may check `if (user.isAdmin)` or `if ("approved" in options)` and treat the read value as **an authorization decision**. If the attribute was never explicitly set and the prototype is controlled, logic can run unintended branches.

Always derive permissions from the **authenticated principal/authorization service**, use own-property semantics when reading inputs, and never use a pollutable config object as authorization proof.

## 4. What prototype pollution is, and what it is not

Three distinct situations:

**A. Data contains a sensitive key name without dangerous behavior yet.**

```javascript
const input = JSON.parse('{"__proto__":{"flag":"demo"}}');
console.log(Object.hasOwn(input, "__proto__")); // true
console.log(Object.getPrototypeOf(input) === Object.prototype); // true
```

`JSON.parse` here creates an **own data property** named `__proto__`. It **does not modify `Object.prototype`** and does not make `({}).flag` evaluate to `"demo"`.

**B. The application assigns data into another object in a way that triggers the setter.**

```javascript
const input = JSON.parse('{"__proto__":{"flag":"demo"}}');
const target = {};
Object.assign(target, input);

console.log(Object.hasOwn(target, "flag")); // false
console.log(target.flag);                   // "demo" via target's prototype
console.log(Object.getPrototypeOf(target).flag); // "demo"

// Does not prove Object.prototype was altered:
console.log(({}).flag); // undefined in an unpolluted environment
```

Here `Object.assign` reads the own key from `input` and assigns it onto `target`. On a target inheriting the legacy `__proto__` setter, assignment can change **the prototype of `target`**. This is prototype manipulation, yet **not modification of global `Object.prototype`**.

**C. An algorithm setting properties along an untrusted path reaches a shared prototype.**

Conceptual example:

```text
dynamic path = ["constructor", "prototype", "someFlag"]

unsafe nested setter:
  current = target["constructor"]
  current = current["prototype"]
  current["someFlag"] = value
```

On an ordinary object, looking up `constructor` resolves to built-in `Object`; `Object.prototype` is the shared prototype object. A library failing to restrict paths can mutate the shared prototype in that scenario.

**You never need to experiment with adding properties to `Object.prototype` in a shared process to understand the bug**. Tests in this material use **isolated targets** and assert that prototype state remains intact.

## 5. How `__proto__` triggers in JavaScript

On many ordinary objects, `__proto__` is implemented as an accessor with a setter on `Object.prototype`. This behaves differently from a regular property:

```javascript
const sample = {};
const newParent = { exampleFlag: true };

sample.__proto__ = newParent; // Illustrates legacy accessor behavior.

console.log(Object.getPrototypeOf(sample) === newParent); // true
console.log(Object.hasOwn(sample, "exampleFlag"));        // false
```

**Never use `obj.__proto__ = ...` syntax in production code.** It is shown here solely to illustrate what happens when a merge tool inadvertently assigns to that property.

Two easily confused semantic points:

- Inside a **JSON string**, `"__proto__"` is a data key; `JSON.parse` does not invoke the setter just because the key is present.
- During an **assignment** onto an ordinary target, property name `"__proto__"` hits the accessor/setter and alters the target's prototype.

An object literal with special syntax `{ __proto__: parent }` is also not equivalent to an own data property `"__proto__"`; creating an explicit data property requires APIs such as `Object.defineProperty` or data-only parsing.

In API design, **avoid relying on these subtle syntactic distinctions**: accept fields via narrow schemas and never copy raw arbitrary keys onto config or domain objects.

## 6. `constructor.prototype` and dynamic property paths

Not all paths start with `__proto__`. Some nested-path utilities accept:

```json
{
  "path": "profile.displayName",
  "value": "An"
}
```

Business logic only intends to update the display name. Yet if the utility accepts **any** property path string and walks the object graph, it can be steered into properties like `constructor` and `prototype`.

Unsafe pseudo-code pattern:

```javascript
// UNSAFE: illustrates only how a flawed path setter works.
// Never call this with arbitrary input.
function unsafeSetPath(root, segments, value) {
  let node = root;
  for (const segment of segments.slice(0, -1)) {
    if (node[segment] == null) node[segment] = {};
    node = node[segment]; // May follow inherited properties.
  }
  node[segments[segments.length - 1]] = value;
}
```

Questions to ask about a path setter:

1. Does it **read inherited properties** when traversing nodes?
2. Does it block `__proto__`, `prototype`, and `constructor` wherever prototype traversal could happen?
3. Does it distinguish **own data properties** from accessors/getters?
4. Does it let clients pass arbitrary nested paths rather than a reviewed path set?
5. Does it use `Object.create(null)`, `Map`, or typed structures?
6. Can it reach shared objects or class prototypes?

Blocking the three special names is a **secondary defense** for generic path utilities. **The better solution** is letting callers pick a **field ID enum** while code owns the actual assignment path.

## 7. Attack flow: from JSON to a security-sensitive gadget

```mermaid
flowchart TD
    A["Client JSON / query / import"] --> B["Parsed into keys/values"]
    B --> C["Unsafe merge / deep setter / hydrator"]
    C --> D["Prototype or inherited config modified"]
    D --> E["Another code path reads a property"]
    E --> F{"What does the property affect?"}
    F --> G["Authorization/default config"]
    F --> H["URL/HTML/command/query sink"]
    F --> I["Resource/DoS"]
    G --> J["Impact depends on gadget, privileges, and environment"]
    H --> J
    I --> J
```

Components:

- **Source:** input from HTTP, GraphQL variables, file imports, URL queries, cookies, queues, databases, or tenant configuration.
- **Parser:** may simply produce ordinary objects; the parser itself is not necessarily dangerous.
- **Pollution sink:** merge/assign/nested setter treating keys as part of **JavaScript object structure**.
- **Gadget:** code in the application or library that **reads a property** and then performs sensitive behavior.
- **Impact:** depends on gadget reachability, privilege level, and sink surface.

**Prototype pollution does not automatically equal RCE, XSS, or auth bypass.** Both a **controllable property** and a code path that consumes that property unsafely must exist.

## 8. Unsafe shallow merge with Object.assign

Suppose an app accepts UI preferences:

```javascript
function unsafeMergePreferences(rawBody) {
  const parsed = JSON.parse(rawBody); // Data-only at this step.
  const preferences = { theme: "light" };

  // UNSAFE with arbitrary client keys:
  Object.assign(preferences, parsed);
  return preferences;
}

const prefs = unsafeMergePreferences(
  '{"__proto__":{"featureFlag":true}}'
);

console.log(prefs.featureFlag);          // true: inherited from new prototype
console.log(Object.hasOwn(prefs, "featureFlag")); // false
```

This shows that **`preferences`'s prototype can change**, without **proving `Object.prototype` across the whole process was mutated**. Never label every `__proto__` assignment as "global pollution".

Even altering the prototype of **a single config object** can be serious if code evaluates `preferences.featureFlag` to gate features or permissions. If config flows deep into other libraries, impact can occur far from the ingress endpoint.

### Fix: never copy raw keys

```javascript
function parsePreferences(rawBody) {
  const input = JSON.parse(rawBody);

  if (input === null || typeof input !== "object" ||
      Array.isArray(input)) {
    throw new TypeError("Preferences must be a JSON object");
  }

  const allowed = new Set(["theme", "notifications"]);
  for (const key of Object.keys(input)) {
    if (!allowed.has(key)) {
      throw new TypeError("Field outside schema");
    }
  }

  if (!Object.hasOwn(input, "theme") ||
      input.theme !== "light" && input.theme !== "dark") {
    throw new TypeError("Invalid theme");
  }
  if (!Object.hasOwn(input, "notifications") ||
      typeof input.notifications !== "boolean") {
    throw new TypeError("Invalid notifications");
  }

  // Each field is assigned by code without iterating raw keys.
  return {
    theme: input.theme,
    notifications: input.notifications,
  };
}
```

This is just a small parser. Production also requires byte/depth limits, policy-compliant duplicate JSON key handling, authentication, and authorization. Yet this code path gives users no control over output object property names.

## 9. Deep merge: recursion expands the attack surface

Deep merge helpers are commonly used to blend configuration:

```text
defaults:
  theme: light
  notifications:
    email: true

request:
  notifications:
    email: false

result:
  theme: light
  notifications:
    email: false
```

If merging recursively walks **every nested key** and creates/assigns objects at each level, attackers can try property paths reaching prototypes. Bugs may reside in:

- Team-written merge utilities.
- Outdated dependencies.
- Query/body parsers building nested objects from `a[b][c]`.
- Settings editors saving arbitrary keys.
- Template/ORM hydrators.
- Plugins or import pipelines applying config patches.
- Functions like `set(object, path, value)`.

A code review searching solely for `Object.assign` misses **deep merge**; also search for `merge`, `defaultsDeep`, `set`, `assignIn`, custom recursive loops, and path-to-object APIs.

Especially with multi-level config, **validate the entire tree** before merging. Validating only root fields while ignoring nested properties can leave paths open through `settings.theme.custom` or options objects.

## 10. Is "blocking dangerous keys" enough?

A common guard:

```javascript
const FORBIDDEN_STRUCTURAL_KEYS = new Set([
  "__proto__", "prototype", "constructor",
]);

function assertSafeStructuralKey(key) {
  if (FORBIDDEN_STRUCTURAL_KEYS.has(key)) {
    throw new TypeError("Disallowed key in object path");
  }
}
```

This guard helps inside generic object-construction utilities, with clear limitations:

- **Not every occurrence of `"constructor"` in any field is dangerous.** Free-form text containing that word is valid data; it is **using it as a structural key/path** that matters.
- Blocking a key at the **root** does not protect nested keys.
- Parsers may produce keys via encoded paths, Unicode normalization, or alternative dot/bracket notations.
- Utilities can still read getters/accessors or inherited properties unexpectedly even when those specific keys are banned.
- Unsafe merges can corrupt config/authorization via **ordinary fields** such as `isAdmin` or `debug` (a separate mass assignment / logic flaw).
- Different libraries and runtimes introduce additional prototype/type edge cases.
- Key allowlists do not replace **type and value-domain checks**.

Therefore, prefer **positive schema allowlists** and **typed field mappings**; forbidden-key checks serve as defense in depth when a generic setter must remain.

## 11. Inherited defaults: a common application gadget

A gadget does not have to invoke a shell. Simple default-checking example:

```javascript
const inheritedConfig = { allowExport: true };
const requestConfig = Object.create(inheritedConfig);

if (requestConfig.allowExport) {
  // Branch runs even though requestConfig has no own allowExport.
}

console.log(Object.hasOwn(requestConfig, "allowExport")); // false
```

If an application writes:

```javascript
// WRONG if used as proof of authorization:
if (requestOptions.isAdmin) {
  return exportAllTenantRecords();
}
```

an inherited property can trigger the wrong decision if the object or prototype was polluted.

**Do not "fix" this merely by adding `Object.hasOwn(requestOptions, "isAdmin")` and trusting client data.** If the client can send an own `isAdmin: true`, it remains an **untrusted, unauthorized value**.

Correct model:

```javascript
function mayExport(principal, tenantId) {
  // Example: authorization service already verified principal and tenant.
  return authz.can(principal, "records.export", tenantId);
}

if (!mayExport(ctx.principal, ctx.tenant.id)) {
  throw new ForbiddenError();
}
```

Prototype pollution can expose an authorization flaw, but **the source of authority** must be identity/ACLs/trusted policy, never an arbitrary request or config object.

## 12. Possible impacts and required conditions

| Impact group | Gadget / property-read path needed | Do not jump to conclusions |
| --- | --- | --- |
| **Authorization bypass** | Code uses inherited property as permission flag | Not all pollution bypasses auth |
| **Configuration override** | Library reads default options from polluted object | Depends on object flow and version |
| **DOM XSS** | Frontend gadget feeds value into HTML/script sink | Prototype pollution is not automatically XSS |
| **Server-side injection** | Polluted property influences shell/SQL/template construction | Requires reachable sink and real dataflow |
| **SSRF / URL misuse** | Gadget reads inherited URL/host/proxy option | Requires server-side request and network access |
| **Denial of service** | Property alters processing mode, causing heavy recursion/cost | Depends on runtime and resource limits |
| **Data leak** | Output serializer/cache reads out-of-scope attribute | Requires actual retrieval/response path |
| **Unexpected business behavior** | Flags, formatting, feature options altered | Must be verified inside the application |

No universal payload works everywhere. A library with a gadget in version A may lack it in version B. **Actual risk depends on sink reachability, runtime, library versions, and process privileges**.

If a report claims only "`__proto__` present so RCE", require evidence of the **pollution sink, polluted property, invoked gadget, and concrete impact**.

## 13. How does object spread differ from Object.assign in a crucial detail?

Consider:

```javascript
const untrusted = JSON.parse('{"__proto__":{"flag":"x"}}');

const viaAssign = Object.assign({}, untrusted);
const viaSpread = { ...untrusted };

console.log(Object.getPrototypeOf(viaAssign).flag); // "x"
console.log(Object.getPrototypeOf(viaSpread) === Object.prototype); // true
console.log(Object.hasOwn(viaSpread, "__proto__")); // true
```

When copying own enumerable properties:

- `Object.assign(target, source)` uses **Set** on target, which can invoke the inherited `__proto__` setter.
- Object spread `{...source}` defines **own data properties** on the new object without performing `Set` in the same way for `__proto__` on target.
- Nonetheless, `viaSpread` still **carries an own `"__proto__"` key**. Passing it onward into an unsafe merge or path setter later reintroduces the risk.
- Both approaches can **invoke getters** on the source object if source is not plain JSON data.
- Neither replaces **schema validation** or authorization.

Hence, saying "object spread is safer against the `__proto__` setter during this copy step" is far more accurate than claiming "spread permanently sanitizes arbitrary data."

Similarly, `structuredClone` or `JSON.stringify` is not a **general security sanitizer**: data and keys can still be consumed by a dangerous sink afterward.

## 14. `for...in` and inherited enumeration

`for...in` iterates over enumerable string properties, including inherited enumerable properties. This pattern must not be used to copy data from uncontrolled objects:

```javascript
// UNSAFE if source has inherited enumerable properties.
function copyAll(source, target) {
  for (const key in source) {
    target[key] = source[key];
  }
  return target;
}
```

Two risks:

1. **Reading source:** the loop observes inherited keys, not only keys the client sent.
2. **Writing target:** if a key hits an accessor on target, assignment causes unintended side effects.

Partial fix:

```javascript
for (const key of Object.keys(input)) {
  // Still requires schema allowlist and value validation.
  if (!ALLOWED_KEYS.has(key)) continue;
  destination[key] = validateField(key, input[key]);
}
```

**Do not overlook that `destination[key] = ...` is still dynamic assignment.** With a narrow allowlist and a clean structured target, risk drops sharply; with a "generic merge" allowing any key, it does not.

For small configs, **assigning each field explicitly** is far easier to review than a dynamic loop.

## 15. JSON.parse and query parsers: bugs typically emerge at the next step

An HTTP body may be JSON:

```http
POST /api/preferences
Content-Type: application/json

{"theme":"dark","notifications":true}
```

`JSON.parse` does not execute code or alter `Object.prototype` merely because `"__proto__"` appears in JSON. Risk emerges downstream:

```text
HTTP raw body
  -> JSON.parse                  // data-only object
  -> deepMerge(defaults, body)   // risk point
  -> useConfig(...)              // gadget may read inherited property
```

Another source is **URL-encoded queries/bodies** using bracket/dot notation to represent nested keys:

```text
preferences[theme]=dark
preferences[notifications]=true
```

Some parsers construct nested objects. Exact risk depends on **parser, version, defaults, flags, and downstream usage**. Never assert that every query parser is automatically vulnerable; verify the real execution path and deployed version.

Treat data from `req.body`, `req.query`, and every parser as **untrusted plain data**. After parsing, you still need schema validation and field mapping—never assume "parsed valid JSON = safe".

## 16. Schema allowlist: the primary defense for JSON APIs

A clear contract:

```json
{
  "theme": "dark",
  "notifications": true,
  "timezone": "Asia/Ho_Chi_Minh"
}
```

The server defines precisely:

| Field | Type | Allowed values | Permission |
| --- | --- | --- | --- |
| `theme` | String | `light` or `dark` | User edits own profile |
| `notifications` | Boolean | `true`/`false` | User edits own profile |
| `timezone` | String | Supported system timezones | User edits own profile |

Reject:

- Arbitrary keys outside the schema.
- Arbitrary nested property paths.
- Objects carrying `class` or `constructor` metadata for runtime instantiation.
- Privileged config flags like `isAdmin`/`skipAuth`/`debugMode` from clients.
- Unused fields or nested objects kept solely "for future extensibility".

Explicit mapping code example:

```javascript
function mapPreferences(input) {
  const allowedKeys = new Set([
    "theme", "notifications", "timezone",
  ]);
  if (input === null || typeof input !== "object" ||
      Array.isArray(input)) {
    throw new TypeError("Preferences must be a JSON object");
  }

  for (const key of Object.keys(input)) {
    if (!allowedKeys.has(key)) {
      throw new TypeError("Disallowed field");
    }
  }
  if (!Object.hasOwn(input, "theme") ||
      !["light", "dark"].includes(input.theme)) {
    throw new TypeError("Theme outside policy");
  }
  if (!Object.hasOwn(input, "notifications") ||
      typeof input.notifications !== "boolean") {
    throw new TypeError("Invalid notifications type");
  }
  if (!Object.hasOwn(input, "timezone") ||
      typeof input.timezone !== "string" ||
      input.timezone.length > 64) {
    throw new TypeError("Invalid timezone type/length");
  }

  return {
    theme: input.theme,
    notifications: input.notifications,
    timezone: input.timezone,
  };
}
```

This code contains no raw merge or nested setter; it extracts solely allowed values. Add **timezone registry validation**, body size limits, duplicate-key policy, and profile authorization at the service layer.

## 17. Using Ajv/JSON Schema and understanding its scope

A JSON schema can define shape:

```json
{
  "type": "object",
  "required": ["theme", "notifications"],
  "additionalProperties": false,
  "properties": {
    "theme": {
      "type": "string",
      "enum": ["light", "dark"]
    },
    "notifications": {
      "type": "boolean"
    }
  }
}
```

In Node.js, you can use a JSON Schema validator like **Ajv**:

```javascript
import Ajv from "ajv";

const ajv = new Ajv({
  allErrors: false,
  removeAdditional: false,
  useDefaults: false,
  coerceTypes: false,
});

const schema = {
  type: "object",
  required: ["theme", "notifications"],
  additionalProperties: false,
  properties: {
    theme: { type: "string", enum: ["light", "dark"] },
    notifications: { type: "boolean" },
  },
};

const validate = ajv.compile(schema);

function parsePreferencesObject(input) {
  if (!validate(input)) {
    throw new TypeError("Payload failed schema");
  }
  // Never pass raw input straight into a shared config object.
  return {
    theme: input.theme,
    notifications: input.notifications,
  };
}
```

The illustrated flags reflect policy choices: for strict APIs, do not silently **coerce** or **remove** out-of-schema fields if doing so hides malformed requests. Actual features and defaults depend on the **library version**.

**Safety reminders:**

1. Schemas must constrain **nested objects/arrays**, not only the root.
2. Accepting `schema` from clients introduces another language needing authorization and review; never let users edit validator policy.
3. Validation does not replace byte limits, parser depth, content type, or runtime quotas.
4. Validation does not prove the user is authorized to edit that profile.
5. After validation, downstream code can still perform unsafe merges if it passes the raw payload to a generic utility; use **explicit typed DTOs/maps**.
6. For custom keywords/validators or non-JSON objects, check for getters, mutating validation, or side effects.

## 18. TypeScript does not replace runtime validation

TypeScript lets you describe structure:

```typescript
type PreferencesInput = {
  theme: "light" | "dark";
  notifications: boolean;
};

function updatePreferences(p: PreferencesInput) {
  // ...
}
```

Yet data from HTTP remains **runtime bytes/JSON**. TypeScript types are checked primarily at compile time and do not strip `__proto__` or unknown keys when parsers instantiate objects.

Wrong:

```typescript
// UNSAFE: casting bypasses runtime shape checks.
const prefs = req.body as PreferencesInput;
Object.assign(account.settings, prefs);
```

Better:

```typescript
function requirePreferences(input: unknown): PreferencesInput {
  // Runtime schema validation is implemented separately.
  const parsed = parsePreferencesObject(input);
  return {
    theme: parsed.theme,
    notifications: parsed.notifications,
  };
}
```

TypeScript helps developers use APIs correctly **after runtime input has been verified**. It cannot protect a Node.js process from a deep-merge library running dynamic property setters on out-of-schema data.

## 19. Null-prototype objects and Map for dynamic key/value data

If business requirements genuinely need arbitrary keys—such as dictionaries, tag maps, or caches of optional fields—do not default to ordinary objects and blindly merge keys.

**Map**:

```javascript
const metadata = new Map();

function putMetadata(key, value) {
  if (typeof key !== "string" || key.length > 64) {
    throw new TypeError("Invalid metadata key type/length");
  }
  if (typeof value !== "string" || value.length > 256) {
    throw new TypeError("Invalid metadata value type/length");
  }

  metadata.set(key, value);
}

putMetadata("__proto__", "treated as a data key");
console.log(metadata.get("__proto__")); // String, prototype unchanged.
```

`Map` separates **keys** from prototype-based property lookup. Still, it does not bound entry count, check permissions, or keep data safe if later converted back into an ordinary object and deep-merged.

**Null-prototype object:**

```javascript
const dictionary = Object.create(null);

dictionary["__proto__"] = "metadata";
dictionary["constructor"] = "metadata";

console.log(Object.getPrototypeOf(dictionary)); // null
console.log(Object.hasOwn(dictionary, "__proto__")); // true
```

Because it has no prototype, `dictionary` does not inherit the legacy `__proto__` setter. However:

- Inherited methods like `toString` and `hasOwnProperty` are absent; code must use appropriate APIs.
- Converting the dictionary back into an ordinary object can reopen risks at the copy step.
- Even if a dictionary is prototype-safe, key `"isAdmin"` must never become an authorization flag.
- Size/length quotas, schema/key rules, and ownership checks are still needed.

**Choose `Map` for dynamic key sets**, null-prototype objects for dictionaries in compatible formats, and **typed DTOs** whenever keys are known ahead of time.

## 20. Designing safe path setters: field IDs instead of arbitrary paths

A settings API may let clients update a single field:

```json
{
  "field": "theme",
  "value": "dark"
}
```

Clients do not need to send `path: "settings.theme"` and have the server split dots and walk the graph.

Safe approach:

```javascript
function applyPreferenceChange(current, field, value) {
  // current is a domain-layer DTO, not raw shared config.
  if (field === "theme") {
    if (value !== "light" && value !== "dark") {
      throw new TypeError("Invalid theme");
    }
    return { ...current, theme: value };
  }

  if (field === "notifications") {
    if (typeof value !== "boolean") {
      throw new TypeError("notifications must be a boolean");
    }
    return { ...current, notifications: value };
  }

  throw new TypeError("Unsupported field");
}
```

Here `field` acts as an **enum** in control flow rather than a path capable of reaching runtime prototypes. Output values are written to fixed keys owned by code.

For larger patch APIs, consider:

- JSON Patch with **allowlisted JSON Pointer paths**, value schema validation, and per-path authorization.
- Explicit patch operations modeled as enum/action DTOs.
- Rejecting `constructor.prototype` or `__proto__` as **patch structure**.
- Patching only scoped DTOs with clear owner/tenant boundaries.
- Never running generic path setters against objects holding class methods, prototypes, credentials, or shared config.
- Testing parser decoding of JSON Pointer escapes (`~0`, `~1`), dot/bracket notation, and alternate representations before approving paths.
- Never permitting `remove`/`replace` on out-of-scope properties even when syntactically valid.

**Patch path validation is an authorization boundary**, not just banning three special strings.

## 21. Reading config: own-property semantics and explicit defaults

Risky pattern:

```javascript
const enabled = requestOptions.enableExports || defaultConfig.enableExports;
```

If `requestOptions.enableExports` is a polluted inherited property, the branch runs unexpectedly. Also, `||` has a business bug when users intentionally pass valid falsy values like `false`.

Better pattern when this is genuinely a **normal preference, not an authorization check**:

```javascript
function readExportPreference(input) {
  if (input === null || typeof input !== "object" ||
      Array.isArray(input)) {
    throw new TypeError("Invalid options type");
  }

  if (!Object.hasOwn(input, "enableExports")) {
    return false; // Server-determined default.
  }

  if (typeof input.enableExports !== "boolean") {
    throw new TypeError("enableExports must be a boolean");
  }
  return input.enableExports;
}
```

For actual permissions, never read `requestOptions.enableExports` as an authorization decision, even as an own property. Combine:

```javascript
const userPrefersExport = readExportPreference(req.body);
const userMayExport = await authz.can(
  ctx.principal, "records.export", ctx.tenant.id
);

if (userPrefersExport && userMayExport) {
  // Still need to authorize specific object/data scope.
}
```

**Separating preferences from permissions** prevents both prototype pollution and mass assignment.

## 22. Authorization bypass and mass assignment: related, not identical

**Mass assignment** happens when an application maps too many user-supplied fields onto a domain model:

```javascript
// UNSAFE: user can send isAdmin if the model has that field.
Object.assign(account, req.body);
```

A request carrying own field `isAdmin: true` causes an authorization bug **without modifying any prototype**. Prototype pollution, by contrast, can make `account.isAdmin` resolve from an inherited property or alter a config object the app consults for permissions.

Therefore:

- **Blocking `__proto__`** does not prevent users from sending own `isAdmin` via mass assignment.
- **Own-property validation** does not prove a field is authorized for editing.
- **JSON Schemas** must permit only user-editable business fields, not mirror the whole database entity.
- **Authorization services** must source principals/roles/scopes from trusted session/identity stores.
- **Object authorization** must be verified against the specific record/tenant being read or updated.

Standard flow:

```text
HTTP request
  -> authenticate principal
  -> parse DTO with allowlisted user-editable fields
  -> authorize account/tenant
  -> domain method updates only permitted fields
  -> scoped database update predicate
```

No step grants privileges based on an `isAdmin` field in the raw body or an inherited property on a client-influenced object.

## 23. Prototype pollution and DOM XSS on the frontend

Prototype pollution can also arise in browser JavaScript—for instance, when an app merges query parameters, URL hashes, or storage JSON into options passed to a UI helper.

The danger is a **DOM gadget**: code reads a property lacking an own value and feeds it into an HTML/script/URL sink.

Flawed UI design example:

```javascript
// UNSAFE if trustedConfig is not controlled.
function renderBanner(element, trustedConfig) {
  if (trustedConfig.renderAsHtml) {
    element.innerHTML = trustedConfig.message;
  } else {
    element.textContent = trustedConfig.message;
  }
}
```

If `trustedConfig` can be polluted on those read properties and `renderAsHtml` flips on unexpectedly, data sent to `innerHTML` becomes a **DOM XSS sink**.

Defenses:

1. Never accept arbitrary options from URLs/queries/storage and merge them into UI framework configs.
2. Use `textContent` or safe DOM text APIs when displaying text.
3. Allow intentional HTML only through vetted sanitizers and trusted rendering paths.
4. Use static options/typed DTOs; never rely on inherited values to choose rendering modes.
5. Audit sinks such as `innerHTML`, `outerHTML`, `insertAdjacentHTML`, dynamic script/template APIs, and URL navigation.
6. CSP/Trusted Types (where supported) provide defense in depth; they **do not** fix pollution in object construction.

**Prototype pollution does not automatically produce XSS.** A gadget must connect a polluted property to a DOM sink capable of interpreting HTML/script.

## 24. Impact in Node.js: library configuration and side-effect sinks

On the backend, a config object may control HTTP clients, template engines, path selection, or process execution. If a helper reads unexpected inherited options, altering prototypes or config can:

- Pick off-policy URLs/hosts or proxy options.
- Alter template/HTML encoding behavior.
- Alter arguments for command/script execution.
- Enable debug/export/serialization modes.
- Alter batch sizes, timeouts, or retry policies.
- Corrupt database query scoping.
- Trigger DoS via abnormal recursion or cost.

Still, **not every altered option yields SSRF/RCE**. For SSRF, the service must actually issue a **server-side request** to an attacker-influenced destination, not merely hold a URL string in JSON.

Primary defenses:

- Build API config objects from **explicit trusted fields**, never raw `req.body`.
- Enforce origin/host allowlists and SSRF network egress controls on HTTP URL destinations.
- Invoke OS commands with `argv`/allowlists, never shell string concatenation.
- Build SQL/NoSQL queries with parameterization/typed operators, never raw snippet concatenation.
- Apply contextual encoding/DOM APIs for HTML output.
- Enforce least privilege on process secrets and permissions.
- Never base authentication/authorization logic on client-supplied config.

**Prototype pollution may be the "initial foothold"; downstream sink bugs still require independent defenses.**

## 25. Query/NoSQL injection via object shape: distinguishing mechanisms

A Node.js backend may accept a filter object:

```json
{
  "status": "open",
  "limit": 20
}
```

If passed directly to the database API without schema validation, clients can attempt **operator injection** or alter query shape. This is a related surface distinct from prototype pollution.

| Situation | Primary flaw |
| --- | --- |
| Request sends disallowed operator object | NoSQL/query operator injection or query-shape abuse |
| Request sends own `role: "admin"` and ORM saves it | Mass assignment / authorization flaw |
| Dynamic merge traverses `__proto__`/`constructor.prototype` | Prototype pollution |
| Polluted object causes inherited `filter`/`limit` to be read | Prototype-polluted config gadget |
| SQL builder concatenates string from object field | SQL injection at query sink |

Do not try to "patch" all of these with regex blacklists. Use a filter DTO:

```javascript
function parseOrderFilter(input) {
  if (input === null || typeof input !== "object" ||
      Array.isArray(input)) throw new TypeError("Wrong type");

  for (const key of Object.keys(input)) {
    if (!["status", "limit"].includes(key)) {
      throw new TypeError("Unsupported field");
    }
  }

  const status = input.status;
  const limit = input.limit;

  if (!["open", "closed"].includes(status)) {
    throw new TypeError("status outside enum");
  }
  if (!Number.isInteger(limit) || limit < 1 || limit > 100) {
    throw new TypeError("limit outside range");
  }

  return { status, limit };
}
```

Then query the database using typed criteria and a **server-enforced tenant-scoped predicate**, never letting input dictate operators or authorization scope.

## 26. Browsers, Node, bundlers, and third-party dependencies

Prototype pollution can appear across:

- Browser apps: state stores, router query parsing, localization/config merging.
- Server apps: Express/Koa/Fastify or custom middleware.
- Package ecosystems: deep merge, path setters, defaults, query parsers, template adapters.
- Build tools: config loaders, plugin registries, developer scripts.
- Worker/queue services: event payload hydration, caches, and dashboard config.
- Electron or hybrid apps: shared JS objects across renderer/backend boundaries.

**Never claim that every framework or library version listed above is vulnerable.** Risk depends on code paths, dependency versions, options, and whether untrusted data reaches a real pollution sink.

Many flaws have been patched in newer library versions; maintain **pinned versions, dependency scanning, patching, and regression tests**. Replacing a dependency alone does not eliminate risk if your own application code contains a custom `unsafeSetPath`.

When auditing a dependency, check:

1. Does it accept untrusted objects or nested paths?
2. Does it use dynamic assignment/accessors or inherited lookups?
3. Does it handle `__proto__`, `constructor`, and `prototype` safely at all depths?
4. Does it create null-prototype dictionaries/`Map`s or copy only data properties?
5. Are prototype pollution regression tests maintained?
6. Does it pass output objects into sensitive downstream gadgets?

## 27. Node.js `--disable-proto` is defense in depth, not a primary fix

Node.js provides the `--disable-proto` runtime option (on supported versions):

```text
node --disable-proto=delete app.js
node --disable-proto=throw app.js
```

Its goal is restricting the **legacy `Object.prototype.__proto__` accessor** per the chosen mode.

Understand:

- This is a **runtime/deployment-specific** setting without identical meaning across all JavaScript engines/browsers.
- It can break legacy code that relies on `__proto__`.
- It does not automatically block all pollution paths, especially **`constructor.prototype`**, custom prototype methods, or other unsafe merge semantics.
- It does not prevent mass assignment, SQL injection, XSS, or authorization bugs.
- It does not replace schemas/DTOs, explicit field mapping, and tests.
- Check CLI flags, deployment configs, and test on your **exact Node version**.

Never toggle a runtime flag and assume all objects receiving client keys are safe. **Fixing sinks and restricting data sources** remains the primary strategy.

## 28. Do `Object.freeze`, `Object.seal`, and immutable state help?

Some applications consider:

```javascript
const settings = Object.freeze({
  theme: "light",
  notifications: true,
});
```

`Object.freeze` prevents modifying a specific object's own properties/prototype per its semantics, yet it **does not deep-freeze an entire nested graph**:

```javascript
const outer = Object.freeze({
  nested: { enabled: false },
});
outer.nested.enabled = true; // Nested object was not frozen.
```

Limitations:

- Freezing one config object does not stop pollution on **other objects** or prototypes.
- Freezing `Object.prototype` process-wide can break application/dependency code and still misses alternate paths.
- `seal` and `preventExtensions` also apply only to the specific object.
- An immutable DTO still requires input schemas and authorization.
- A getter or method inside an object graph can still cause side effects on read if allowed by design.

For API inputs, **immutable domain values after validation** are good practice; however, that is a *result* of safe object construction, not a substitute for rejecting arbitrary structural keys.

## 29. Input canonicalization and nested-key notations

An input can pass through multiple parsers:

```text
HTTP query / body
  -> URL decode
  -> parser builds nested object from bracket/dot notation
  -> service validation
  -> generic deep merge/path setter
```

Mistakes occur when:

- Validation checks **raw bytes** while a later parser decodes them into different keys.
- Keys are split on dots or brackets after already being permitted.
- Escape sequences such as JSON Pointer `~0`/`~1` are decoded at a different layer.
- Unicode normalization or case folding changes key identity outside the contract.
- A nested object is constructed from query parameters unexpectedly.
- `"__proto__"` is checked at one level while appearing inside a nested path.
- Imported YAML or CSV data generates dynamic object keys.

**Never loop decoding until all encoding markers vanish.** Define one canonical representation at the API boundary, validate the **structure produced by the parser**, and map only fields defined by the contract.

For multi-level config patches, prefer an **array of typed operations** with enum field paths over letting clients send arbitrary raw paths.

## 30. Second-order prototype pollution: previously stored data

Input can be saved into a database using completely safe parameterized SQL:

```text
Day 1:
  Client sends a JSON preferences blob.
  Backend stores the raw blob via prepared SQL.
  => No SQL injection on INSERT.

Day 2:
  Background job reads the blob and runs deepMerge into shared defaults.
  => Prototype pollution can occur during the merge step.
```

This is a **second-order** path: data was stored safely with respect to SQL, then later interpreted as **object structure** at another sink.

Common sources:

- Tenant configuration/feature flags in databases.
- Restored session/cookie state.
- Cache payloads or Redis entries.
- Job messages in queues.
- Webhook/third-party integration data.
- JSON/YAML/CSV imports.
- Saved dashboard searches.
- LLM/automation output fed into a config processor.
- Plugin manifests or template metadata.

Never treat input as trusted merely because it came from a database or queue. Trace **who can write it**, **who consumes it later**, and **whether generic assignment/merging runs there**.

## 31. Logging, monitoring, and investigating pollution

Prototype pollution can be hard to detect when effects appear **in a later request** or on a code path using shared config. Capture signals at the **proper boundary** rather than waiting for dangerous behavior.

Useful events:

- API receives JSON with unknown structural keys.
- Schema validation rejects `__proto__`, `constructor`, or off-policy nested properties.
- Generic path setter (if any remains) rejects a path outside the allowlist.
- Unexpected mutation of shared config objects or class prototypes in tests.
- Unexpected runtime flags/feature options flipping.
- Authorization errors coinciding with malformed config.
- Spikes in parser, deep-merge, template-renderer, or HTTP-client errors.
- Dependency upgrades changing merge/parsing behavior.
- Rising rates of schema-invalid, too-deep, or oversized payloads.

Example **audit event** without logging raw payloads:

```json
{
  "event": "api.preferences.reject",
  "reason": "unknown_field",
  "tenantId": "tenant-a",
  "schemaId": "preferences-v1",
  "requestId": "req-205",
  "outcome": "blocked"
}
```

`tenantId`, `schemaId`, and `outcome` must be server-verified/generated rather than copied raw from the request as trusted metadata.

**Never log raw JSON or entire object prototype chains** in production solely for debugging: they can contain tokens, PII, tenant data, cyclic references, or side-effecting getters. Structured logging, redaction, and retention policies still apply.

If logging rejected keys, use a **safe serialized/escaped format** that prevents control characters from forging new log lines, bound length, and keep personal data out of logs.

## 32. Prototype pollution test matrix

Tests should run in authorized processes/environments and verify **no unintended mutations occur**. When testing paths that risk mutating `Object.prototype`, prefer **isolated test worker processes** rather than running directly in a shared test runner process.

| Test case | Input/condition | Expected outcome |
| --- | --- | --- |
| Valid preferences | `{"theme":"dark","notifications":true}` | Exact DTO |
| Wrong type | `theme: 123` | Schema rejects |
| Unknown own key | `{"extra":1}` | Reject |
| JSON own `__proto__` | Raw JSON with this key | Parser may create data key; API schema rejects |
| Shallow merge `__proto__` | Raw object passed to legacy merge | Test identifies sink; barred from production |
| Nested `__proto__` | Key at child level | Reject at child level |
| `constructor.prototype` path | Client-supplied dynamic path | Reject before traversal |
| `prototype` segment | Arbitrary path | Reject per policy |
| Dot notation | `settings.theme` vs. raw path | Allowlisted paths only |
| Bracket notation | `settings[theme]` | Parser/contract aligned |
| Encoded key | URL-decoded key | Validate post-parse representation |
| JSON Pointer escape | `~0`/`~1` | Cannot bypass path policy |
| Inherited property | Test object with custom prototype | Security logic ignores inherited flags |
| Shadowed `hasOwnProperty` | Input has key named after method | Use `Object.hasOwn` |
| Null-prototype input | `Object.create(null)` | Validator works without prototype methods |
| `for...in` inherited key | Source inherits enumerable key | Do not copy untrusted inherited entries |
| `Object.assign` target | JSON with own `__proto__` | Never raw-assign into sensitive config |
| Object spread | Copy into new object | Does not trigger `__proto__` setter on copy; still validate |
| Mass assignment | Client sends own `isAdmin` | Permissions unchanged |
| Auth bypass attempt | Inherited `isAdmin` true | Authorization uses trusted principal |
| Tenant crossing | User A edits B's settings | Authorize object/tenant |
| Nested array/object | Off-schema type | Reject |
| Deep nesting | JSON exceeds parser depth/work budget | Reject early |
| Duplicate keys | Repeated JSON keys | Enforce explicit canonical/duplicate policy |
| Unexpected getter | Non-JSON object with accessor | Never use arbitrary objects in privileged merges |
| Config default | Missing own field | Use explicit default, not inherited default |
| HTML sink | Markup-like data | Text API / contextual encoding |
| NoSQL filter | Query-operator-like data | Typed query builder/allowlist |
| Command/URL sink | Inherited option reaches sink | Never enters raw shell / unsafe URL |
| Database second-order | Stored blob read back later | Validate before consumption |
| Queue/webhook source | Producer outside trust boundary | DTO schema and authorization |
| Dependency version | Upgraded merge/parser library | Regression suite PASS |
| Runtime flag | Node `--disable-proto` toggled in tests | Safety does not depend on the flag |
| Many requests | Cross-request config objects | Zero state leakage |
| Cache | Tenant A/B share key names | No cross-tenant config sharing |
| Logging | Payload with fake CRLF/PII | Structured event, no raw content leak |
| Parser failure | Invalid JSON/schema | Never fall back to unsafe merge |
| Result serialization | Object with unusual own keys | Serialize per contract, preserve permissions |

**A test asserting HTTP 400 alone is insufficient** if code already mutated shared config or prototypes **before returning the error**. Assert **zero side effects** and intact critical objects.

## 33. Node.js unit tests: verifying data-only parsing and intact prototypes

For `parsePreferences` from Section 8 (accepting a **raw JSON string**), tests can use `node:test`:

```javascript
import test from "node:test";
import assert from "node:assert/strict";

// Assumes parsePreferences is imported from the implemented module.

test("valid input maps to explicit DTO", () => {
  const dto = parsePreferences(
    '{"theme":"dark","notifications":true}'
  );

  assert.deepEqual(dto, {
    theme: "dark",
    notifications: true,
  });
});

test("reject own __proto__ key in JSON", () => {
  const before = Object.getPrototypeOf({});
  const payload =
    '{"theme":"dark","notifications":true,' +
    '"__proto__":{"featureFlag":true}}';

  assert.throws(() => parsePreferences(payload), TypeError);

  assert.equal(Object.getPrototypeOf({}), before);
  assert.equal(({}).featureFlag, undefined);
});

test("reject constructor/prototype paths as unknown fields", () => {
  const payload =
    '{"theme":"dark","notifications":true,' +
    '"constructor":{"prototype":{"featureFlag":true}}}';

  assert.throws(() => parsePreferences(payload), TypeError);
});

test("reject privileged business field", () => {
  const payload =
    '{"theme":"dark","notifications":true,"isAdmin":true}';

  assert.throws(() => parsePreferences(payload), TypeError);
});

test("reject invalid field types", () => {
  assert.throws(() => parsePreferences(
    '{"theme":"dark","notifications":"yes"}'
  ), TypeError);
});
```

These tests do not execute an exploit gadget; they verify **key sets and prototype invariants**. Note that checking `Object.getPrototypeOf({})` checks only the chain, not whether a **property was added onto `Object.prototype`** elsewhere; add explicit property assertions or use an isolated worker when testing real merge utilities.

### Testing inherited properties with an isolated prototype

```javascript
test("do not use inherited fields as input fields", () => {
  const inherited = { notifications: true };
  const input = Object.create(inherited);
  input.theme = "dark";
  input.timezone = "Asia/Ho_Chi_Minh";

  assert.equal(Object.hasOwn(input, "notifications"), false);

  // A validator requiring both own fields must reject this.
  // Avoid running code with side effects on process/shared prototypes.
  assert.throws(() => mapPreferences(input), TypeError);
});
```

**Caution:** The fixture has valid `theme` and `timezone` as own properties, while `notifications` sits only on the prototype. This test proves the validator must demand **own fields** for input and never treat an inherited value as client-supplied data. In production code, assert specific error codes to prevent false passes from an unrelated error branch.

Never mutate `Object.prototype` in a global test process. Use local fake prototypes, separate workers, or ephemeral processes to observe risky sinks.

## 34. Integration test: Express API and clean dataflow

Backend layering example:

```text
PATCH /profiles/:id/preferences
  -> JSON body limit
  -> authentication principal
  -> schema validation / explicit mapping
  -> profile/tenant authorization
  -> domain update of only permitted fields
  -> parameterized DB update / scoped repository
  -> response serialization
```

Express skeleton:

```javascript
import express from "express";

const app = express();
app.use(express.json({ limit: "4kb", strict: true }));

app.patch("/profiles/:id/preferences", async (req, res, next) => {
  try {
    const principal = requireAuthenticatedPrincipal(req);

    let input;
    try {
      input = parsePreferencesObject(req.body);
    } catch {
      return res.status(400).json({ error: "Invalid preferences" });
    }

    const profile = await getAuthorizedProfileForUpdate(
      principal, req.params.id
    );
    if (!profile) return res.sendStatus(404);

    // Repository enforces tenant/profile scope; no mass assignment.
    const saved = await updatePreferencesScoped(principal, profile.id, {
      theme: input.theme,
      notifications: input.notifications,
    });

    return res.json({
      theme: saved.theme,
      notifications: saved.notifications,
    });
  } catch (error) {
    next(error);
  }
});
```

`requireAuthenticatedPrincipal`, `getAuthorizedProfileForUpdate`, and `updatePreferencesScoped` are **domain/security APIs you must implement**, not Express built-ins. This assumes `parsePreferencesObject` from Section 17 already performs schema validation.

Notable points:

1. `express.json` enforces body limits; reverse proxies also need ingress limits.
2. Parsed bodies remain **untrusted data**.
3. The validator rejects unknown keys and outputs a structured DTO.
4. Ownership of the profile by the principal is verified before updating.
5. The repository updates only those two fields, **never** calling `Object.assign(profile, req.body)`.
6. Responses never return raw profile objects or inherited properties.
7. Errors never fall back to merging raw input.

**Integration test cases:** clients sending `__proto__`, `constructor.prototype`, `isAdmin`, deeply nested/oversized payloads, Tenant A user editing Profile B, concurrent requests, and API version updates. Verify the database updates no off-policy fields and another tenant's state never changes.

## 35. Case study: settings API in a multi-tenant SaaS

A SaaS product exposes:

```http
PATCH /api/workspaces/ws-100/settings
Content-Type: application/json

{"theme":"dark","notifications":{"email":false}}
```

To support customization, the team wrote:

```javascript
// UNSAFE: generic merge with client-controlled data.
app.patch("/api/workspaces/:id/settings", async (req, res) => {
  const workspace = await db.getWorkspace(req.params.id);
  deepMerge(workspace.settings, req.body);

  await db.saveWorkspace(workspace);
  res.json(workspace.settings);
});
```

In production, `deepMerge` is an older utility; `workspace.settings` is sometimes a cached object shared across requests. Several resolvers read `settings.enableExports`, `settings.renderHtml`, or `settings.auditMode`, where defaults are not explicitly initialized.

### 35.1. Bugs and trust boundaries

1. **Unknown keys:** the server places no restriction on client fields.
2. **Prototype pollution:** the utility can traverse/assign nested paths affecting prototypes.
3. **Mass assignment:** even normal own keys like `enableExports` must not be freely writable.
4. **Authorization:** looking up a workspace by ID does not prove the caller has edit permissions.
5. **Shared cache:** if the config object is shared, one request affects subsequent requests.
6. **Sensitive gadgets:** downstream code reads inherited flags to decide HTML rendering, exports, or audit behavior.
7. **Downstream injection:** if options feed data into `innerHTML`, shell, or URL sinks, independent controls are needed.
8. **Second-order:** a JSON blob saved safely with respect to SQL can still trigger unsafe merges when a worker reads it later.
9. **Resource exhaustion:** deeply nested payloads or huge entry counts burn CPU/RAM.
10. **No rollback boundary:** the object may be mutated **before** authorization or validation fails.
11. **Logging/audit:** logging raw inputs can leak PII or inject control characters.
12. **Library risk:** `deepMerge` behavior depends on dependency versions and exercised paths.

### 35.2. New contract

Instead of an arbitrary settings object, use a schema-backed DTO:

```json
{
  "theme": "dark",
  "notifications": {
    "email": false
  }
}
```

Schema enforced at every level:

```text
workspace.settings.patch:
  root: object, no additional properties
  theme: enum(light, dark)
  notifications: object, no additional properties
  notifications.email: boolean
```

With authorization:

```text
authenticated principal
  -> can edit workspace ws-100?
  -> derive tenant from trusted identity/workspace record
  -> validate typed patch
  -> load settings from trusted storage
  -> explicit immutable update
  -> save only permitted columns / fields
```

### 35.3. Refactored code

```javascript
function applyWorkspaceSettings(existing, patch) {
  // Assumes patch has been verified by a runtime schema validator.
  const next = {
    theme: existing.theme,
    notifications: {
      email: existing.notifications.email,
    },
  };

  if (Object.hasOwn(patch, "theme")) {
    next.theme = patch.theme;
  }

  if (Object.hasOwn(patch, "notifications") &&
      Object.hasOwn(patch.notifications, "email")) {
    next.notifications.email = patch.notifications.email;
  }

  return next;
}
```

This function **never accesses arbitrary keys** to assign into the object graph. Only contract fields are constructed. For patch semantics, the schema must clearly define what **omitted, null, and empty objects** mean.

If `existing` data might already be polluted or come from an untrusted source, validate/normalize `existing` into a DTO before constructing `next`. Never assume an old blob in the DB is guaranteed clean.

### 35.4. Decisive tests

- `__proto__` and nested structural keys are rejected.
- `constructor.prototype` is never accepted as a path.
- Workspaces belonging to other tenants remain untouched.
- `enableExports` or `renderHtml` in requests cannot alter privileged settings.
- Saved DTOs hold only allowlisted fields, retaining no unknown own keys.
- Shared/default config objects are never mutated.
- No inherited field influences permissions or HTML/URL/command behavior.
- Invalid input performs zero DB updates and enqueues zero jobs.
- Deeply nested or oversized JSON is blocked by byte/depth quotas.
- Legacy blob migrations pass schema checks without unsafe fallbacks.
- Regression tests continue to PASS after dependency upgrades.
- Concurrent requests from Tenant A and Tenant B share neither state nor pollution effects.

## 36. Workflow for auditing and fixing a prototype pollution sink

When discovering untrusted sources flowing into a merge or path setter:

**Step 1 — Identify the source:** HTTP body/query, JSON file, DB, queue, cache, plugin, or client-side storage? Who can write it?

**Step 2 — Identify the sink:** `Object.assign`, dynamic setter, deep merge, config hydrator, nested-path parser, or custom code. Inspect the implementation, not just the function name.

**Step 3 — Verify scope:** does it change only a local object's prototype, or can it hit a shared prototype/config? Is the object shared across requests/tenants?

**Step 4 — Identify gadgets:** which properties are read via prototype lookup? Do they affect auth, URLs, HTML, commands, DB, cache, serialization, or business decisions?

**Step 5 — Block at the source:** enforce schemas/allowlists at the API boundary, constrain arbitrary keys/paths, and enforce byte/depth budgets.

**Step 6 — Fix the sink:** replace generic merges with explicit DTO mapping; for dynamic maps, use `Map`/null-prototype dictionaries; enforce own-property checks.

**Step 7 — Fix authorization:** never treat request config as authority; check principal, tenant, object, and field access.

**Step 8 — Reduce downstream blast radius:** contextual output encoding, SQL binding, safe command APIs, URL allowlists, least privilege, and runtime hardening.

**Step 9 — Regression tests:** test isolated objects and integration paths, including nested/encoded/cross-tenant variants; verify zero side effects before rejection.

**Step 10 — Deploy:** upgrade dependencies, monitor invalid-schema events, invalidate/migrate polluted caches, and roll out with safe rollback paths.

During testing or incident response, **never mutate `Object.prototype` directly in a production process** to "prove" a bug. To verify a specific gadget, use staging or an isolated worker with harmless fixtures and proper authorization.

## 37. Code review checklist for Prototype pollution

When reviewing a JSON API or object-construction utility:

1. Which inputs can control **property keys** or **nested path segments**?
2. Does data flow from HTTP/query/DB/queue/tenant config into `merge`, `set`, `assign`, or object hydrators?
3. Do you distinguish `JSON.parse` creating a data key from an assignment step causing prototype mutation?
4. Have you evaluated whether the **target object** is local or shared/global?
5. Are there paths reaching `__proto__` or `constructor.prototype`?
6. Are nested keys validated at **every level**?
7. Do you avoid `for...in` over untrusted objects or enforce own-property checks?
8. Do you use `Object.hasOwn` instead of relying on `obj.hasOwnProperty`?
9. Are clients prevented from sending arbitrary `isAdmin`, `role`, or sensitive options?
10. Are DTOs populated using **explicit keys** instead of `Object.assign(model, req.body)`?
11. For dynamic dictionaries, are `Map`/null-prototype objects and resource quotas used?
12. Is object spread understood as reducing setter risk only at that copy step, rather than acting as a sanitizer?
13. Could an own `__proto__` key from a spread/JSON object still reach a later merge step?
14. Are parsers handling bracket/dot notation, Unicode/URL decoding, and JSON Pointer escapes accounted for?
15. Are input size/depth/array length and duplicate-key policies defined?
16. Does TypeScript input pass through a runtime validator/schema?
17. Do schemas set `additionalProperties: false` on applicable nested objects?
18. Are custom validators/getters/accessors guarded in non-JSON sources?
19. Does any code read inherited flags/defaults to make authorization decisions?
20. Are tenant/object/field permissions taken strictly from authenticated context?
21. Are shared configs/caches or mutable objects shared across requests?
22. Are `merge`/`set`/query-parser dependencies version-pinned with regression tests?
23. Is runtime hardening like `--disable-proto` treated as a secondary layer rather than replacing code fixes?
24. Do tests distinguish local vs. `Object.prototype` mutation to avoid misreporting scope?
25. Do downstream HTML, URL, SQL/NoSQL, shell, and logging paths have sink-specific defenses?
26. Have second-order paths from databases/imports/queues/cookies been checked?
27. Do tests verify zero mutations/side effects occur **before the API returns an error**?
28. Are per-process/tenant concurrency limits enforced so invalid inputs cannot cause DoS?
29. Does incident response use isolated testing rather than mutating shared prototypes in production?
30. Do schema and merge-utility owners share review responsibility whenever APIs add fields?

## 38. Common misconceptions

| Misconception | Reality |
| --- | --- |
| "Having `__proto__` in JSON always means pollution" | `JSON.parse` creates an own data key; the subsequent sink decides |
| "`Object.assign` always alters global `Object.prototype`" | It can alter the prototype of the **specific target** via setter; global pollution is a distinct path |
| "Blocking `__proto__` is enough" | `constructor.prototype` and generic path traversals still need controls |
| "Object spread is an absolute sanitizer" | The copy step differs from `Object.assign`, but the key remains and can hit later sinks |
| "`Object.hasOwn` proves the user has permission" | Own property does not equal authorization |
| "TypeScript types validate JSON automatically" | Static types do not replace runtime parsing/schemas |
| "Using Ajv removes the need for authz" | Schema validity is distinct from object/tenant authorization |
| "`Object.freeze` on one object protects the whole process" | Freeze is shallow and scoped to that single object |
| "Enabling `--disable-proto` blocks all prototype pollution" | It does not cover every path/engine, notably `constructor.prototype` |
| "`for...in` only loops over JSON fields" | It can iterate enumerable inherited properties |
| "It's only a bug if it leads to RCE" | Auth/config/DoS/XSS/data leaks can be equally serious |
| "A specific gadget is guaranteed across all versions" | Depends on code, dependency versions, and reachability |
| "Once a parser normalized input, it is trusted" | Parsers grant neither permissions nor safety for downstream flows |
| "Prepared SQL protects the whole pipeline" | Stored JSON blobs can still trigger second-order pollution during merges |
| "Banning the word `constructor` in all text is right" | Restrict **structural keys**, not ordinary words inside text data |
| "Validating after merging prevents side effects" | Prototypes/configs may already be mutated before rejection |
| "Testing for HTTP 400 proves zero harm" | Inspect shared state, DB, caches, and side effects |

## 39. Summary

**Prototype pollution** arises when untrusted data is allowed to **control JavaScript property/prototype semantics**, typically via unsafe merges, assignments, or nested path setters. Distinguish clearly between **an own `"__proto__"` key from JSON**, **changing one specific object's prototype**, and **affecting shared `Object.prototype`**—do not conflate them.

The most effective defense is **preventing API clients from supplying arbitrary structural keys/paths** when business logic only needs a fixed set of fields. Use **schema allowlists, typed DTOs, explicit field assignment, `Object.hasOwn`, `Map`, or null-prototype dictionaries** as appropriate. Runtime flags, object spread, frozen objects, and dependency upgrades are helpful within their scopes, **not replacements** for source/sink separation.

When prototype pollution occurs, examine **which gadgets read inherited values** and what privileges they hold: authorization, HTML/DOM, SQL/NoSQL, URL/SSRF, shell/OS commands, templates, logs, or caches. Every downstream sink still requires **authorization, parameterization, contextual encoding, and least privilege**.

A secure API maintains clear boundaries: **untrusted JSON → data-only parser → schema/own fields → typed DTO → authorization → domain operation**, never letting raw JSON turn into **prototype paths or shared config** that steer system behavior.
