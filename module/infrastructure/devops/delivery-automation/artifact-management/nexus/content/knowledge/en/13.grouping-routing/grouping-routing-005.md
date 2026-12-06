# Using Routing Rules to Restrict Paths Fetched from Upstream

Routing rules in Sonatype Nexus Repository 3 help administrators control which artifact paths a proxy repository is permitted to access from upstream. As a result, Nexus queries only the required namespaces, reduces unnecessary requests, and mitigates the risk of mistakenly pulling a public package that shares a name with an internal package.

This lesson focuses on routing rules in Nexus Repository 3. Distinguish this mechanism from routing in Nexus Repository 2: in Nexus 3, rules attach directly to proxy repositories and apply regardless of which group repository includes the proxy.

After this lesson, learners can:

- Explain the role of routing rules in the artifact retrieval flow through proxy and group repositories.
- Choose `BLOCK` or `ALLOW` mode according to artifact source policies.
- Write Java regular expression matchers to restrict namespaces or paths.
- Create, attach, test, and troubleshoot routing rules.
- Recognize the limitations of routing rules when used alongside group repositories, caches, and other security mechanisms.

## 1. Why Restrict Paths Fetched from Upstream?

A proxy repository provides an internal access point to a remote repository. When a client requests a component, Nexus checks whether the content is already in the proxy; if remote retrieval is needed, the proxy sends a request upstream, caches the received content, and returns the result to the client. This centralizes external source access, reduces load on upstreams, and lets multiple build machines share a cache.

A group repository can aggregate multiple hosted and proxy repositories under one URL. For example, group `maven-public` can contain hosted repository `maven-releases` and proxy `maven-central-proxy`. Developers only need to point Maven to this group to retrieve both internal artifacts and public libraries.

If a public proxy is allowed to query every namespace, a risk emerges: internal package names may be leaked or guessed, and another party may register a colliding package name on a public registry. When dependencies resolve through the public proxy, builds may mistakenly fetch the same-named package from the wrong source. This is a form of dependency confusion or namespace squatting.

For example, an organization owns the internal artifact:

```text
com.acme.platform:common-utils:1.4.0
```

This artifact must be fetched from an internal hosted repository. If the Maven Central proxy is also permitted to look up namespace `com.acme.platform`, a same-named package published to a public source can become an unintended candidate. Routing rules let you block the internal namespace at the public proxy so the group repository continues looking up the artifact in hosted repositories per member configuration.

Routing rules are also useful when an upstream should supply only a specific set of packages. For instance, a proxy for a third-party registry can be restricted to only the namespaces used by a project team rather than every package in that registry.

## 2. Where Do Routing Rules Operate?

In Nexus Repository 3, routing rules attach to **proxy repositories**. A rule checks the request path against regular expression matchers before the proxy processes that path. There are two modes:

| Mode | When a matcher matches the request path | For non-matching paths |
|---|---|---|
| `BLOCK` | Blocks the request | Rule does not block the path |
| `ALLOW` | Allows the request | Does not allow the path through the rule |

Think of `BLOCK` as an exclusion list of paths, and `ALLOW` as an allowlist of accepted paths. Choose the mode based on how your organization manages namespaces:

- Use `BLOCK` when most upstream content is permitted, but specific namespaces must always come from internal sources.
- Use `ALLOW` when a proxy should supply only a defined set of namespaces and all other paths must be rejected.

Matchers are Java regular expressions evaluated against the request path. They are not conceptual component-name filters; administrators must understand the actual paths used by each format. A simple matcher might be:

```regex
.*sonatype.*
```

Test paths in the UI include a leading slash. The Test Path tool prepends this `/` automatically, so keep the leading character of the path in mind when writing and testing regexes.

### Routing Rules When Requests Go Through a Group Repository

Suppose group `maven-public` has members in order:

1. `maven-releases` — hosted repository containing internal artifacts.
2. `maven-central-proxy` — proxy repository connected to Maven Central.

A client sends a request to `maven-public`'s URL. The group searches for the artifact across members as configured. When the request reaches `maven-central-proxy`, the routing rule attached to the proxy decides whether the proxy may access that path.

This has three operational consequences:

- A rule attached to a proxy applies whether the proxy is called directly or accessed via a group.
- If a group contains multiple proxies reaching different upstreams, a rule on one proxy does not automatically apply to the remaining proxies.
- If one proxy is blocked yet the group includes another proxy capable of serving the same namespace, the request can still be fulfilled by the remaining member. Review all proxies capable of supplying that namespace.

Therefore, placing appropriate hosted repositories before proxies in a group is a useful practice: Nexus gets a chance to find internal artifacts locally before checking external sources. Member order still serves its own purpose; routing rules do not replace sound group design.

## 3. Choosing BLOCK or ALLOW

### Blocking Internal Namespaces from Public Proxies

This pattern fits when an organization has one or more internal namespaces that must be served from hosted repositories. Create a `BLOCK` mode rule with matchers matching the internal namespaces.

For example, Maven converts `groupId` `com.acme.platform` into directories `com/acme/platform`. The following matcher matches both the namespace path and its subpaths:

```regex
^/com/acme/platform(?:/.*)?$
```

The examples below illustrate matching behavior:

| Request path | Matcher result | Result under BLOCK mode |
|---|---|---|
| `/com/acme/platform/common-utils/1.4.0/common-utils-1.4.0.pom` | Match | Blocked at the proxy carrying the rule |
| `/com/acme/platform` | Match | Blocked at the proxy carrying the rule |
| `/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom` | No match | Not blocked by the rule |

In this example configuration, `maven-releases` contains `com.acme.platform:common-utils:1.4.0`, while `maven-central-proxy` carries the BLOCK rule above. When a client requests the artifact through the group, Nexus can retrieve it from the hosted repository. The public proxy is forbidden from accessing that internal namespace. If the artifact does not exist internally, resolution must fail rather than pulling a colliding package from the public upstream.

This helps mitigate dependency confusion. To be effective, apply corresponding policies to every public proxy that could resolve internal namespaces, including proxies in other groups.

### Allowing Only Approved Namespaces

Use `ALLOW` mode when a proxy must strictly limit which namespaces are fetched from upstream. For instance, a Maven proxy allowed to serve only `org.apache.commons` and `org.slf4j`:

```regex
^/(org/apache/commons|org/slf4j)(?:/.*)?$
```

Under ALLOW mode, request paths matching the expression are permitted; other paths are disallowed through the proxy by this rule. This significantly narrows the upstream surface the proxy accesses, but requires an update workflow whenever projects add dependencies from new namespaces. If a matcher for a valid dependency is missing, builds may fail to download the component.

Do not pick ALLOW merely because it sounds stricter. Weigh namespace list maintainability, dependency count, and project churn. BLOCK is usually more practical when excluding a few private namespaces from public proxies; ALLOW fits when the allowed source list is small and stable.

## 4. Creating and Applying a Routing Rule

The operator needs the `nx-all` privilege to view or modify routing rules. Before configuring, identify the target proxy repository, upstream URL, namespaces to allow or block, and group repositories using that proxy.

Steps in the Nexus Repository UI:

1. Open **Settings → Routing Rules**.
2. Choose to create a new routing rule.
3. Enter a recognizable name, e.g., `block-acme-private-on-public-maven`.
4. Select `BLOCK` or `ALLOW` mode per policy.
5. Add Java regular expression matchers. Keep expressions focused on the namespaces or paths to manage.
6. Use **Test Path** to test both paths expected to match and paths that should pass through.
7. Save the routing rule once test outcomes match expectations.

Next, attach the rule to the proxy repository:

1. Open **Settings → Repositories**.
2. Select the proxy repository to edit.
3. Open the repository's Edit page.
4. In the **Routing Rule** field, select the rule you created.
5. Save the proxy repository configuration.

A proxy repository accepts at most one routing rule at a time. A single rule can be reused across multiple proxy repositories. If one proxy requires multiple conditions, design matchers within the same rule to express the full policy, then test all required cases.

## 5. Writing Safe and Maintainable Matchers

Matcher quality determines whether a routing rule blocks the intended namespace accurately or accidentally breaks valid dependencies. Several principles reduce errors:

**Anchor expressions to the start and end of the path.** Use `^` and `$` to clearly bound match scope. Example:

```regex
^/com/acme/platform(?:/.*)?$
```

This restricts matches to `com/acme/platform` and its subpaths. A broad expression like `.*acme.*` can match unintended paths outside the target namespace.

**Verify path structure per format.** Maven turns `groupId` dots into slash-separated directories. npm can use scopes and URL-encoded characters; Docker registries use request paths for manifests and blobs. Never take a Maven regex and apply it verbatim to npm or Docker. Inspect real request paths from logs or test data for that format.

**Include edge cases.** For each matcher, test at least: exact namespace path, subpaths, similarly named adjacent namespaces out of scope, different versions, and metadata paths if the format uses dedicated metadata. If an expression targets only a single component or version, also check metadata paths clients need to discover that version.

**Keep regexes simple.** Sonatype warns that regular expressions can be expensive to evaluate and complex expressions can cause Regular Expression Denial of Service (ReDoS). Avoid uncontrolled nested quantifiers and overly broad wildcards. For complex component policies, consider Sonatype Repository Firewall rather than trying to encode every condition in regex.

**Test before attaching to build-serving proxies.** Test Path indicates whether a specific path will be allowed or blocked by the rule. Test both paths that must be blocked and paths that must pass. Test Path verifies matcher decisions; it does not confirm whether an artifact actually exists upstream or whether a client has permissions to download it.

## 6. Post-Change Verification

After saving configuration, verify with real requests through the group endpoint used by developers and CI. Test both an artifact in the blocked namespace and an allowed public artifact. Confirm both outcomes:

- Internal artifacts are found in the hosted repository and are not fetched from the public proxy.
- Valid public dependencies still resolve through the proxy.
- Other group repositories using the same proxy behave as expected.
- Other proxies capable of serving the same namespace have been reviewed and assigned corresponding rules.

Where possible, inspect Nexus request logs and upstream logs to confirm the proxy sends no requests for blocked paths. Test from a CI environment or developer machine matching real repository settings; check direct proxy and group endpoints separately if both are used.

Remember that routing rules control paths through the attached proxy. They do not delete already-cached artifacts in the repository, replace cleanup policies, or reorder group members. Manage caches, artifact lifecycles, and group order with their dedicated configurations.

## 7. Common Troubleshooting

| Symptom | Possible causes | Checks and remediation |
|---|---|---|
| Valid dependency is blocked | Matcher too broad, wrong mode selected, or format path differs from expectation | Run Test Path with real path; narrow regex; re-check BLOCK/ALLOW |
| Internal namespace still fetched from public source | Rule not attached to serving proxy, matcher misses path, or another proxy serves the namespace | Identify which proxy actually handled the request; verify rules on all proxies across related groups |
| ALLOW breaks builds after adding a dependency | New namespace missing from matcher set | Capture path of new dependency, update matcher, and test both old and new paths |
| Test Path passes yet live request behaves differently | Tested path does not match actual format URL or client hits a different repository | Compare request path and repository endpoint in logs; retest with exact path |
| Cannot delete routing rule | Rule is still attached to one or more proxy repositories | Detach rule from active proxies, save their configs, then delete |
| Requests stay slow despite routing rule | Group has many proxies, remote proxy responds slowly, or overly complex matcher | Review group members and order; drop unneeded proxies; simplify regex and check upstream health |

## 8. Limitations to Distinguish

Nexus Repository 3 routing rules are not a user authorization mechanism. Rules do not govern which users or roles can read artifacts; they control which paths a proxy repository may handle. To restrict which content users can read inside a repository, look at **Content Selectors** combined with privileges and roles.

Routing rules also do not replace component risk-assessment policies. They can limit namespaces and retrieval sources, yet do not inspect vulnerabilities, licenses, or malicious behavior inside components. For sophisticated component policies, use appropriate capabilities of Repository Firewall.

Finally, do not confuse Nexus Repository 3 routing rules with Nexus Repository 2 routing mechanisms. Nexus 3 applies rules on proxy repositories; a rule takes effect regardless of which group holds the proxy, applies strictly to proxies, and has no "automatic routing rules" as known in Nexus 2. When upgrading or migrating from Nexus 2, redesign and recreate routing rules for the Nexus 3 model instead of assuming legacy configurations convert as-is.

## 9. References

- [Sonatype: Routing Rules](https://help.sonatype.com/en/routing-rules.html) — BLOCK/ALLOW modes, matchers, attaching rules to proxies, testing, and differences between Nexus Repository 2 and 3.
- [Sonatype: Repository Manager Concepts](https://help.sonatype.com/en/repository-manager-concepts.html) — proxy flow, routing rule roles, group repositories, and proxy management practices.
- [Sonatype: Content Selectors](https://help.sonatype.com/en/content-selectors.html) — distinguishing user-access content filtering from proxy-controlling routing rules.
- [Sonatype: Repository Types](https://help.sonatype.com/en/repository-types.html) — characteristics of hosted, proxy, and group repositories.
