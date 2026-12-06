# Distinguishing Routing Rules from Content Selectors

## Lesson Objectives

In Sonatype Nexus Repository, both **Routing Rules** and **Content Selectors** can reference namespaces or artifact paths. Because both look at paths, these two concepts are easily confused. Choosing the wrong mechanism can cause proxies to query upstreams unnecessarily, expose internal packages through groups, or block valid pipelines.

This lesson belongs to the **Grouping and Routing** chapter of the Nexus Repository operations module for managing hosted/proxy/group repositories, access permissions, and CI/CD flows. After this lesson, you can:

- Distinguish the purpose and processing flow of Routing Rules vs. Content Selectors.
- Identify which proxy repositories attach Routing Rules, how they operate on upstream requests, and how ALLOW/BLOCK modes work.
- Create Content Selectors to scope namespaces/paths and link selectors to privileges, roles, groups, or users.
- Understand why Content Selectors do not revoke other broad permissions; identify the risk of group repositories allowing reads beyond intended scope.
- Design groups/proxies/hosted repos, publish permissions, and anti-dependency-confusion policies.
- Write and test matchers/CSEL expressions against real paths, avoiding complex regexes and false assumptions about Docker/HA.
- Diagnose 401/403/404 responses and cases like "fetched from upstream yet user cannot read" or "user can write to wrong namespace."

> **Version context:** Content targets Nexus Repository 3.x. UI may differ between Nexus One UI and Classic UI. Nexus Repository 3 Routing Rules apply to **proxy repositories**; do not confuse them with Nexus Repository 2 automatic/manual routing. Verify menu names, privileges, and format support against your running version.

## 1. One Path, Two Different Control Layers

Consider a Maven request:

~~~text
GET /repository/maven-public/com/acme/payments/billing-sdk/1.4.0/billing-sdk-1.4.0.pom
~~~

The request passes through layers: the client authenticates with Nexus; Nexus checks repository/content read permissions; if content must come from a proxy, Nexus evaluates the **proxy's** routing rule before calling upstream.

Two distinct questions:

- **Routing Rule:** "Is this proxy allowed to query the remote for this path?"
- **Content Selector:** "Which paths within a repository is this principal allowed to read or write?"

~~~mermaid
flowchart TD
    Client["Maven / npm / Docker / CI"] --> Auth["Nexus authenticates identity"]
    Auth --> Permission{"Repository privilege / selector"}
    Permission -->|Denied| Deny["401/403 depending on context"]
    Permission -->|Allowed| Repo{"Repository type"}
    Repo -->|Hosted| Hosted["Nexus serves published content"]
    Repo -->|Proxy| Rule{"Proxy Routing Rule"}
    Repo -->|Group| Group["Group resolves matching member"]
    Group --> Member["Hosted or Proxy member"]
    Member --> Rule
    Rule -->|BLOCK| Stop["Do not call upstream for this path"]
    Rule -->|ALLOW| Remote["Send request to remote"]
    Remote --> Cache["Cache content per proxy policy"]
    Hosted --> Result["Response to client"]
    Cache --> Result
~~~

This diagram shows conceptual learning logic; exact permission check order, group resolution, and responses depend on request, format, and version. Core point: **routing rules govern the proxy's remote path; content selectors belong to the authorization system**.

| Criterion | Routing Rule | Content Selector |
|---|---|---|
| Question | May the proxy request this path remotely? | Which content paths may this principal access? |
| Purpose | Restrict upstream traffic/namespaces fetched | Partition content read/write rights by path/namespace |
| Scope | **Proxy repository** | Repository privilege/authorization via selector |
| Expression | ALLOW/BLOCK and Java regular expressions | Search expression using CSEL syntax |
| Binding | Rule attached to proxy; one rule reusable across proxies | Selector → Repository Content Selector privilege → role/group/user |
| Replaces RBAC? | No | No; selectors are part of the privilege model |
| Controls upstream traffic? | **Yes** | **No** |
| Guarantees safe artifacts alone? | No | No |

**Never use one mechanism to do the other's job.** BLOCKing an internal namespace on the Maven Central proxy stops the proxy from querying the public upstream for it. Yet if a user holds read access on the internal hosted repo holding the package, they can still read it from hosted. Conversely, a selector granting read only to the Payments namespace does not stop a proxy from querying Maven Central for internal namespaces.

## 2. Routing Rule: Restricting Requests from Proxy to Upstream

### 2.1. What Problem Do Routing Rules Solve?

When a build requests a dependency via a Nexus proxy, Nexus may forward the request to the remote if content is uncached or needs refreshing per cache policy. Not every proxy should query every namespace:

- Maven Central proxy should fetch only public namespaces, never query upstream for organization-owned packages.
- Public npm proxies should avoid internal scopes like `@acme`.
- Vendor proxies only need specific package namespaces published by that vendor.
- Multiple proxies can share reviewed ALLOW/BLOCK rules.

Routing Rules filter **request paths before the proxy contacts remote**. They cut unnecessary requests, prevent querying out-of-scope namespaces, and help mitigate dependency confusion risks.

### 2.2. Two Modes: ALLOW and BLOCK

| Mode | Meaning | Interpretation |
|---|---|---|
| BLOCK | Paths matching the matcher are blocked | Non-matching paths can still proceed per remaining rules |
| ALLOW | Paths matching the matcher are allowed | Only matching paths pass through; non-matching paths are restricted |

Examples:

- **BLOCK** internal namespaces on public proxies: keep public proxies from querying company-owned packages.
- **ALLOW** specific vendor namespaces on partner proxies: constrain the proxy to required paths.

Read mode semantics carefully before writing matchers. A syntactically valid regex paired with the wrong mode can block nearly all production dependencies.

### 2.3. Creating a Rule and Attaching It to a Proxy

Per current Sonatype documentation:

1. Open **Settings → Routing Rules**.
2. Create a rule, name it, and choose ALLOW or BLOCK mode.
3. Add **Java regular expression** matchers.
4. Use **Test Path** to verify paths before saving.
5. Open **Settings → Repositories** and select the target proxy repository.
6. Under **Routing Rule**, select the rule and save the proxy.
7. Test requests both directly against the proxy and through groups containing it using an appropriate identity.

Per documentation, viewing or modifying routing rules requires the **nx-all** privilege. This is a broad privilege; grant it only to Nexus administrators, never to build service accounts.

One routing rule can attach to **multiple proxy repositories**, yet each proxy can attach only **one rule** at a time per Sonatype's model. If a proxy needs multiple conditions, combine matchers inside that rule and test all combinations.

### 2.4. Maven Matcher Example

Maven paths convert dots in `groupId` to slashes. Suppose the public Maven proxy must never query upstream for internal namespace `com.acme.internal`.

Mode: **BLOCK**

~~~regex
^/com/acme/internal/.*
~~~

| Test path | Result | Interpretation |
|---|---|---|
| /com/acme/internal/billing/1.2.0/billing-1.2.0.pom | Match | Proxy does not query Maven Central |
| /com/acme/payments/billing-sdk/1.4.0/billing-sdk-1.4.0.pom | No match | Not in the blocked namespace |
| /org/apache/commons/commons-lang3/3.17.0/commons-lang3-3.17.0.pom | No match | Public dependency still allowed |

Leading slashes matter. UI Test Path prepends a leading slash per documentation; matchers must account for the actual path format.

### 2.5. npm Matcher Example

A public npm proxy may need to exclude internal scope `@acme`. Scope paths can be URL-encoded in real requests. Never assume the display scope name matches raw HTTP path bytes.

Matcher idea:

~~~regex
^/@acme(?:/|%2[fF]).*
~~~

This is merely an illustrative example showing how a slash in a scope can appear raw or encoded; **do not deploy to production before verifying actual paths via access logs and Test Path**. Capture paths for both metadata and tarball requests, then craft the narrowest matcher. A matcher hitting only metadata and missing tarballs can let `npm view` succeed while `npm ci` fails.

### 2.6. Vendor Proxy Matcher Example

Suppose a Maven proxy points to a remote serving only `com.vendor.sdk` and `com.vendor.api`. Use ALLOW with matchers:

~~~regex
^/com/vendor/sdk/.*
^/com/vendor/api/.*
~~~

Test both valid and invalid paths. Namespaces may have multi-level subdirectories; matchers must cover valid paths without spilling into unapproved namespaces.

### 2.7. Regexes Can Cause Performance Problems

Routing Rule matchers are Java regexes. Complex regexes or heavy backtracking can consume CPU and in extreme cases trigger **Regular Expression Denial of Service (ReDoS)**. Sonatype recommends Repository Firewall for more complex proxy management requirements.

Best practices:

- Anchor the start with `^` and use namespace-specific patterns.
- Prefer literal path segments; avoid nested quantifiers like `.*` or unnecessary backtracking groups.
- Never write one giant regex to replace all source and security policies.
- Test valid paths, lookalike paths, encoded paths, and long paths in staging.
- Review matchers and monitor latency and request errors after attaching rules.

## 3. Content Selector: Scoping Access Permissions by Content

### 3.1. Selectors Do Not Grant Permissions Alone

A Content Selector is an expression matching specific content/paths in a repository. For a user to receive permissions, the full chain is required:

~~~text
Content Selector
      ↓
Repository Content Selector Privilege
      ↓
Role
      ↓
Group / User
~~~

If you create a selector without attaching it to a privilege or assigning the privilege to a role, users receive no selector-based access. Conversely, if a user already holds broad browse/read privileges on the whole repository, a narrow selector **does not revoke** those broad rights.

Effective permissions are the union of all privileges assigned to a user/group/role. Adding a narrow selector to one role does not remove whole-repository read rights held via another role.

### 3.2. Creating a Content Selector

In Nexus One UI:

1. Open **Settings → Content Selectors**.
2. Click **Create selector**.
3. Enter a name and CSEL Search Expression.
4. Use **Preview** to pick a repository or group repository and inspect matches; Preview shows at most 10 results per documentation to limit performance impact.
5. Save the selector after verifying results.
6. Open Security/Privileges and create a **Repository Content Selector** privilege.
7. Choose the repository, selector, and required actions (browse, read, add, edit, delete as needed and supported).
8. Assign the privilege to a custom role, then assign the role to a group/user/service account.
9. Test using that exact identity as well as other identities.

Classic UI may place Content Selectors under **Settings → Repository → Content Selectors**. Menu names and locations vary across versions.

### 3.3. Syntax and Path Attributes

CSEL commonly uses the `path` attribute with a **leading slash**. For Maven, format-specific attributes like `maven.groupId`, `maven.artifactId`, and `maven.version` can be used where enhanced support is available.

Example selector for the Payments namespace:

~~~text
path =^ "/com/acme/payments/"
~~~

Meaning: match paths starting with `/com/acme/payments/`.

Example Maven expression:

~~~text
maven.groupId == "com.acme.payments"
~~~

Depending on format/version, enhanced attributes filter by component fields rather than just raw paths. Consult the CSEL reference and test with Preview on a real repository to validate expressions.

### 3.4. Delegating Write Permissions to a Team's Namespace

Sonatype recommends using Content Selectors to **grant write access to a team's namespace** within a shared repository. For instance, one shared Maven hosted repo can store multiple `groupId`s if the privilege model and format meet requirements.

Illustrative selector:

~~~text
maven.groupId =^ "com.acme.payments"
~~~

Bind the selector to a Repository Content Selector privilege on the Maven hosted repository; select actions required for publishing such as browse/read/add/edit matching your upload workflow. Omit `delete` if publishers do not need it; deleting releases should follow a separate process.

**Warning:** Publishing via Maven sends multiple assets (POM, JAR, metadata, checksums, sources). Privileges must cover all required operations and be tested with the actual Gradle/Maven deploy client. Preview matching does not prove uploads will succeed.

### 3.5. Reading Private Content: Prefer Dedicated Repositories

Sonatype recommends **not relying on Content Selectors as the primary mechanism to restrict read access** when confidentiality is the goal. Instead:

- Place private packages into a **separate hosted repository**.
- Grant read privileges on that repository only to authorized roles/groups/users.
- Keep shared public groups free of private hosted members or unapproved read exposure.
- If a group contains a private member, audit group permissions and privileges across related members.

Reason: selectors cannot revoke other broad privileges, and group repositories can expose content administrators thought was restricted at the member level. Separating private repositories makes read boundaries much easier to verify.

## 4. Group Repositories Change the Permission Surface

### 4.1. Groups Are Aggregated Endpoints

A Maven group might look like:

~~~text
maven-company (group)
├── maven-internal-releases (hosted)
├── maven-snapshots (hosted)
└── maven-central-proxy (proxy)
~~~

Clients only need the group's read URL. Once granted read on the group, users can consume content from any member the group serves as configured. Thus **group permissions cannot be deduced merely by checking privileges on one member**.

Example mistake:

- Platform creates `maven-company` with a private hosted repo and a public proxy.
- Analytics is meant to read only the proxy.
- Another role grants read on the entire `maven-company` group.
- Analytics can read the private hosted repo through the group even though admins assumed they only had proxy access.

Effective permissions depend on every role/privilege assigned to the user, groups, and anonymous identity. Always inspect effective permissions.

### 4.2. Recommended Models

| Requirement | Design to consider |
|---|---|
| Every team reads public dependencies | Public group containing only approved proxies/members |
| Only Payments reads private packages | Dedicated hosted repo with read role restricted to Payments |
| Multiple teams publish to a shared hosted repo | Content Selector privilege scoping write namespaces after format testing |
| Team reads only certain vendor upstreams | Dedicated proxy with ALLOW Routing Rule for vendor namespaces |
| Private releases accessed via a group endpoint | Dedicated private group holding private members with read strictly for approved consumers |

~~~mermaid
flowchart LR
    PublicProxy["maven-central-proxy"] --> PublicGroup["maven-public group"]
    PublicGroup --> Analytics["Analytics: read public"]
    PublicGroup --> Platform["Platform CI: read public"]
    PrivateHosted["maven-payments-private hosted"] --> PrivateGroup["maven-payments-read group"]
    PrivateGroup --> Payments["Payments: read private"]
    ReleaseCI["Payments release CI"] -->|"Publish only"| PrivateHosted
~~~

Separating private and public groups makes permissions easy to audit. Still verify that Payments users do not hold extra anonymous/default/global privileges altering policy; test real identities, not just isolated roles.

## 5. Combining Routing Rules and Content Selectors

### 5.1. Anti-Dependency-Confusion Scenario

The organization owns namespace `com.acme.internal` while using a Maven Central proxy for public packages.

**Goal A — public proxy never searches upstream for internal packages**

Create a BLOCK Routing Rule for the internal namespace path and attach it to `maven-central-proxy`:

~~~regex
^/com/acme/internal/.*
~~~

**Goal B — only Payments CI can publish to its namespace**

Create a CSEL expression matching Maven `groupId`:

~~~text
maven.groupId =^ "com.acme.internal.payments"
~~~

Link the selector to a Repository Content Selector privilege on `maven-payments-hosted`; assign it to the `payments-publisher` role and to the Payments release CI service account.

**Goal C — other teams cannot read private packages**

Store private packages in a dedicated hosted repository; exclude it from `maven-public`. Grant read on that repository/private group only to approved consumers. Never rely on a narrow selector to cancel out broad group permissions.

~~~mermaid
flowchart TD
    PubCI["Payments protected release CI"] -->|"Selector privilege: write namespace"| Hosted["maven-payments-hosted"]
    Consumer["Approved Payments consumer"] -->|"Read private group"| PrivateGroup["maven-payments-read"]
    Hosted --> PrivateGroup
    GeneralCI["General CI"] --> PublicGroup["maven-public group"]
    PublicGroup --> PublicProxy["maven-central-proxy"]
    PublicProxy --> Route{"Routing Rule BLOCK internal namespace"}
    Route -->|Path com/acme/internal| Deny["Do not access Maven Central"]
    Route -->|Public namespace| Central["Maven Central"]
~~~

In this model:

- Routing Rules do not decide whether Payments CI can write to hosted; privileges/roles do.
- Content Selectors do not decide whether the public proxy can call Maven Central; Routing Rules do.
- Separating private repositories/groups forms the critical read boundary.
- Internal namespaces cannot be pulled from the public proxy; only approved consumers read the private hosted repo.

**Routing Rules are not a malware scanner, license policy, or CVE scanner.** To block dependencies by risk or license, use an appropriate supply-chain/policy solution such as Repository Firewall/IQ per edition and configuration—do not turn path regexes into a package quality analyzer.

## 6. Format-Specific Content Selector Caveats

Content Selectors support multiple formats at two levels:

- **Enhanced support:** exposes format-specific attributes for component filtering.
- **Basic support:** filters only by format and path.

Per current Sonatype documentation, Enhanced support covers Maven, NuGet, Terraform, and Swift; Basic support covers Cargo, Helm, Docker, npm, Raw, Go, Composer, and RubyGems. This list changes across versions; check the Content Selector Reference for your deployed version.

| Format | Attributes/filters to watch | Implications |
|---|---|---|
| Maven | `maven.groupId`, `maven.artifactId`, `maven.version`, `path` | Fine-grained namespace/version filtering possible |
| npm | Primarily `path`, `format` (basic) | Must understand scope URL encoding |
| Docker | Primarily `path`, `format` (basic), special caveats | Manifests/tags/paths have special structures |
| Helm | `path`, `format` (basic) | Cannot filter by chart attributes like Maven |
| Raw | `path`, `format` (basic) | Requires internal path conventions |

### 6.1. Docker Requires Dedicated Testing

The Docker registry protocol uses manifests, tags, blobs, and endpoints different from typical Maven URLs. A Content Selector matching only an image tag path may fail to cover all manifest/layer or push requests.

Before enabling a Docker selector:

1. Identify the exact Docker endpoint/connector clients call.
2. Inspect access logs to capture pull and push paths.
3. Use selector Preview if available and test manifests, layers, and pushes.
4. Confirm consumer and publisher roles hold no other broad privileges.
5. Test images by both tag and digest in a staging repository.

Never copy a Maven selector and swap in a Docker namespace name.

### 6.2. Regexes and HA/PostgreSQL Deployments

For PostgreSQL/HA deployments, Sonatype recommends avoiding complex regexes in Content Selectors when possible. While the UI validates Java regexes, distributed search/PostgreSQL imposes expression constraints and execution costs. Inefficient regexes can degrade performance.

Prefer simple operators:

~~~text
path =^ "/com/acme/payments/"
~~~

Avoid complex negative regexes trying to express "everything except one namespace." Granting **only what is needed** and placing private content in separate repositories is generally far easier to operate.

## 7. CSEL vs. Routing Rules: Two Different Languages

| Aspect | Routing Rule matcher | Content Selector expression |
|---|---|---|
| Language | Java regular expression | CSEL |
| Purpose | Match remote request paths | Search/filter repository content for privileges |
| Example | `^/com/acme/internal/.*` | `path =^ "/com/acme/internal/"` |
| Data matched | Proxy request path | Content/component attributes: path and format-specific fields |
| Where tested | Test Path in Routing Rules | Preview in Content Selectors |
| Match outcome | Allow/block proxy request per mode | Matching content permitted by privilege per action |
| Attached to | Proxy repository | Repository Content Selector privilege → role/user/group |

Never paste a Routing Rule regex into CSEL, nor use a CSEL path expression as a Routing Rule matcher. Both editors may say "expression," yet their semantics are completely different.

### 7.1. Side-by-Side Example

**Routing Rule — BLOCK on proxy:**

~~~regex
^/org/acme/internal/.*
~~~

Meaning: the proxy will not fetch request paths in that namespace from upstream.

**Content Selector — match namespace:**

~~~text
path =^ "/org/acme/internal/"
~~~

Meaning: selects content whose path starts with that namespace. Users gain access only if the selector is attached to a privilege/role with the required actions, target repository, and no broader conflicting privileges.

## 8. Pre-Deployment Testing

### 8.1. Routing Rule Test Matrix

| Path | Expected | Verification |
|---|---|---|
| /com/acme/internal/payments/1.0/payments-1.0.pom | BLOCK on public proxy | Internal namespace never hits upstream |
| /com/acme/public/client/1.0/client-1.0.pom | ALLOW | Public dependency still fetches |
| /org/apache/commons/commons-lang3/3.17.0/commons-lang3-3.17.0.pom | ALLOW | Common Maven Central dependency |
| /com/acme/internalX/tool/1.0/tool-1.0.pom | Per defined boundary | Does not block adjacent prefix by mistake |

Use Test Path in the UI, then test live downloads through the proxy. Passing in the editor alone does not prove upstream/network/permissions work.

### 8.2. Content Selector Permission Test Matrix

Create identities:

- `payments-publisher`: writes to Payments namespace.
- `analytics-reader`: reads only approved public dependencies.
- `payments-consumer`: reads approved private packages.
- `platform-admin`: administers repositories under change policy.

| Test | Identity | Expected |
|---|---|---|
| Browse/read Payments release | `payments-consumer` | ALLOW |
| Publish under Payments namespace | `payments-publisher` | ALLOW for required actions |
| Publish under Analytics namespace | `payments-publisher` | DENY |
| Read private Payments via public group | `analytics-reader` | DENY |
| Read public package | `analytics-reader` | ALLOW |
| Edit routing rule | `payments-publisher` | DENY |
| Read/configure admin repository settings | `platform-admin` | Per operational privileges |

Test effective permissions across multiple roles, not just the selector alone. If `analytics-reader` holds an anonymous/default/global broad read privilege, a narrow selector will not keep private packages confidential.

### 8.3. Testing with Real Clients

~~~bash
# Maven - read dependency via group; settings use test identity
mvn -B -ntp -s settings.xml dependency:get \
  -Dartifact=org.apache.commons:commons-lang3:3.17.0 \
  -Dtransitive=false

# npm - read metadata via Nexus registry
npm view lodash@4.17.21 version \
  --registry=https://nexus.example.org/repository/npm-public/
~~~

These are read tests. Maven settings and npm auth must come from a secret store; never run production publish/delete commands without change approval. For Docker, run `docker pull` on a test image, then test an image/digest that policy should block.

## 9. APIs and Configuration-as-Code Management

The Nexus REST API Reference includes endpoint groups:

| API group | Typical actions | Purpose |
|---|---|---|
| Routing rules | GET/POST/PUT/DELETE resource `v1/routing-rules` | List/create/update/delete rules |
| Content selectors | GET/POST/PUT/DELETE resource `v1/security/content-selectors` | Manage selectors |
| Privileges | Repository content selector privilege endpoints | Connect selectors with repositories/actions |
| Roles/users | Corresponding Security APIs | Assign privileges to roles and identities |

**Note on API paths:** Base paths and API versions can display differently between documentation and live installations. Current API Reference lists `routing-rules` and `security/content-selectors`; open **your instance's API docs** or version-matched docs for exact paths/schemas before scripting. Never put unverified endpoints into production automation.

An Infrastructure-as-Code workflow should:

1. Store matchers/CSEL and policy intent in Git.
2. Review path/namespace changes with owners and Security.
3. Validate via Test Path/Preview on staging.
4. Apply using a scoped, audited admin service account.
5. Run the auth/routing test matrix with consumer/publisher service accounts.
6. Monitor 401/403/404 responses, proxy requests, and CI failures post-deploy.
7. Maintain rollback configs and a designated owner.

Never grant routine CI builds `nx-all` or permissions to create/delete routing rules, selectors, privileges, and roles.

## 10. Design Workflow: From Requirements to Policy

1. **Inventory sources and namespaces:** per-team internal hosted repos, public/partner proxies, and group endpoints used by projects.
2. **Identify consumers:** who reads which packages; who may publish; which external sources are allowed.
3. **Separate control questions:** which requests must never go upstream (Routing Rule); which users may read/write which content (Content Selector/privileges).
4. **Design private boundaries:** private artifacts needing read confidentiality belong in separate hosted repos; keep them out of public groups.
5. **Create focused rules/selectors:** matchers anchored to namespaces; CSEL using proper path/format attributes.
6. **Test paths and effective permissions:** Test Path, Preview, real clients, and individual identities.
7. **Deploy via change control:** record owner, impact, window, rollback, and metrics.
8. **Audit periodically:** review broad roles/privileges, anonymous/default roles, group members, proxy rules, and unowned repositories.

| Requirement | First-choice mechanism |
|---|---|
| Stop Maven Central proxy from querying internal namespace | Routing Rule BLOCK on proxy |
| Pull only two namespaces from partner proxy | Routing Rule ALLOW on proxy |
| Allow only Payments CI to write `com.acme.mobile` | Content Selector → privilege → role |
| Allow only Finance to read confidential packages | Dedicated hosted/private group, restricted read privilege |
| Stop runners from reaching public registries directly | Network egress/proxy policy + client config |
| Block components with malware/license risk | Repository Firewall/IQ or appropriate policy scanner |
| Prevent exposing artifacts via group | Group/member design and dedicated read privileges |

## 11. Common Troubleshooting

| Symptom | Possible causes | Checks |
|---|---|---|
| Public artifact fails to download via proxy | BLOCK matches accidentally or ALLOW misses it | Run Test Path with real URL path; verify mode and rule attachment |
| Internal artifact still fetched from public proxy | Rule unattached, wrong matcher, group hits another proxy, or path encoding differs | Inspect actual proxy member, logs, and path encoding |
| Selector Preview matches yet publisher gets 403 | Selector not bound to privilege, missing action, or role unassigned | Trace selector → privilege → role → user; test with client |
| User reads private content despite selector mismatch | Holds broader privilege on group/member or anonymous/default role | Audit effective permissions; separate private hosted/group |
| Group serves artifact while direct member denies | User holds broad group permission | Check group and member permissions; don't infer permissions from a single screen |
| Internal npm package fails to resolve | Scope/path encoding or matcher covers only metadata or tarball | Capture real paths; test both metadata and tarball |
| Docker pulls manifest but misses layers | Connector/selector/path mismatch, blob/permission, or upstream | Inspect manifest, blob paths, auth, and logs |
| Regex causes latency | Complex matcher/CSEL or backtracking | Simplify pattern; benchmark on staging |
| Rule has no effect on hosted | Testing hosted instead of proxy | Identify actual proxy member; rules apply only to proxies |
| API selector creation fails | Wrong API schema/path or privileges | Check version-matched API docs |

### Scenario A — Routing Rule Blocks a Package Permitted by Content Selector

A Maven client has read access to the Payments namespace on hosted. Yet it resolves through `maven-central-proxy`, where a Routing Rule BLOCKs `com.acme`. The proxy request is blocked. **Content Selectors cannot override Routing Rules** because selectors only grant permissions within the authorization model.

Remediation: confirm internal sources are hosted properly; ensure the consumer's group includes the needed hosted repo; or intentionally adjust the public proxy routing policy. Never open public upstreams to an internal namespace to work around a missing group member.

### Scenario B — Selector Grants Read, Yet User Reads Everything

Role A has a Repository Content Selector privilege limited to the Payments namespace. However, the user also belongs to group B, which carries browse/read on all of `maven-company`. The narrow selector does not revoke role B's permissions. Remove inappropriate broad grants, assess effective permissions, and separate private repositories where needed.

### Scenario C — Team Writes Outside Its Intended Namespace

`payments-publisher` has an overly broad selector, e.g., prefix `/com/acme/pay`. That also matches `/com/acme/payroll/`. Use explicit slash-terminated boundaries, Preview lookalike paths, test allowed/denied namespaces, and grant only minimal actions.

### Scenario D — Rule Works on Proxy Directly, Yet Group Still Returns Package

The group contains internal hosted and the proxy. The Routing Rule stops the proxy from fetching the internal namespace, yet hosted already holds the package so the group serves it from hosted. That is often expected behavior. If policy dictates a consumer may read only one source, design groups/members and privileges accordingly rather than expecting Routing Rules to hide hosted content.

## 12. Hands-on Exercises

### Exercise 1 — Block Internal Namespace on Public Proxy

The company uses:

- `maven-central-proxy` → Maven Central.
- `maven-internal-hosted` → internal packages.
- `maven-public` → group containing both repos.
- Internal namespace: `com.acme.internal`.

Requirements:

1. Create a BLOCK Routing Rule for the internal namespace and attach it to the Maven Central proxy.
2. Write at least four Test Paths: internal package, valid public package, similar prefix, and invalid path.
3. Publish a test package to hosted and read via the group to prove the rule does not block the hosted path.
4. Prove requests for the internal namespace are never sent to Maven Central.
5. Document results on staging before production.

**Expected outcome:** the public proxy never queries upstream for the internal namespace; hosted still serves published packages per read permissions.

### Exercise 2 — Allow Only Payments to Publish to Its Namespace

A shared Maven hosted repo contains `com.acme.payments` and `com.acme.analytics`. Each team has a dedicated CI service account.

Requirements:

1. Create a CSEL expression for `maven.groupId` starting with `com.acme.payments`.
2. Create a Repository Content Selector privilege on hosted with required actions.
3. Assign it to `payments-publisher`; omit `delete` unless required.
4. Test publishing to Payments (succeeds) and Analytics (denied).
5. Audit the service account for other broad privileges.

### Exercise 3 — Keep Private Packages Away from Analytics

Analytics may read Maven Central and shared libraries, not private Payments. The private hosted repo currently sits in a shared group.

Requirements:

1. Explain why a narrow selector cannot revoke a broad group read privilege.
2. Design `maven-public` and `maven-payments-private-read` with appropriate members.
3. Grant Analytics read only on public/shared; grant Payments read on private.
4. Test HTTP GET on the same coordinates using both identities.
5. Confirm anonymous/default roles do not widen access.

### Exercise 4 — Pick the Right Tool

For each requirement below, choose Routing Rule, Content Selector, RBAC/repository separation, or network policy and explain why:

- Do not query public remote for internal namespaces.
- Allow only release CI to write `com.acme.mobile`.
- Allow only Finance to read confidential packages.
- Block runners from accessing public registries directly.
- Block components with critical CVEs.
- Prevent vendor proxy from pulling outside an approved package list.

## 13. Acceptance Checklist

- [ ] Identified hosted/proxy/group repositories and the actual members serving requests.
- [ ] Routing Rules attached strictly to proxies; ALLOW/BLOCK mode matches intent.
- [ ] Matchers are Java regexes matching paths with leading slashes; Test Path covers positive, negative, and lookalike-prefix cases.
- [ ] Rules avoid complex regexes; performance and risks reviewed.
- [ ] Content Selectors use CSEL with valid format/path attributes; Previewed on live repositories.
- [ ] Selectors linked properly through Repository Content Selector privileges, roles, and groups/users.
- [ ] Minimal actions granted; CI read/publish/delete identities and privileges separated.
- [ ] Audited effective permissions, anonymous/default roles, and broad group privileges.
- [ ] Private read content placed in dedicated hosted/private groups when confidentiality boundaries are required.
- [ ] Tested both group and direct members; understood hosted can still serve content even when proxy rules block.
- [ ] npm scope/path encoding and Docker manifests/layers tested with real clients.
- [ ] For HA/PostgreSQL, minimized regexes in Content Selectors and tested performance.
- [ ] API/automation uses version-matched Nexus schemas with review, audit, and rollback.
- [ ] Network egress prevents CI from bypassing Nexus where policy requires.
- [ ] Owner, change record, metrics, and 401/403/404 runbook established.

## Official References

- [Sonatype — Routing Rules](https://help.sonatype.com/en/routing-rules.html): ALLOW/BLOCK modes, Java regexes, attaching rules to proxies, Test Path, and differences from Nexus Repository 2.
- [Sonatype — Content Selectors](https://help.sonatype.com/en/content-selectors.html): CSEL, selector → privilege, Preview, format support, and read/write best practices.
- [Sonatype — Access Control](https://help.sonatype.com/en/access-control.html): RBAC, privileges, roles, users/groups, and Content Selectors.
- [Sonatype — Repository Manager Concepts](https://help.sonatype.com/en/repository-manager-concepts.html): proxies, caches, routing rules, and dependency confusion.
- [Sonatype — Administration Best Practices](https://help.sonatype.com/en/administration-best-practices.html): anonymous privileges, complex selectors, and grant principles.
- [Sonatype — Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html): REST APIs for routing rules, content selectors, and security privileges.
- [Sonatype Support — Private repositories in Nexus Repository 3](https://support.sonatype.com/hc/en-us/articles/24581189750035-How-to-create-private-repositories-in-Nexus-Repository-3): hosted/groups and private content read permissions.
- [Sonatype — Repository Types](https://help.sonatype.com/en/repository-types.html): hosted/proxy/group and proxy cache behavior.
