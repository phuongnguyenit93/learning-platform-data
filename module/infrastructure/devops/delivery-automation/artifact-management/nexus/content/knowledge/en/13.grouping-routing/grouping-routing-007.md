# Inspecting Nested Repositories and Avoiding Hard-to-Trace Configurations

In Sonatype Nexus Repository, group repositories let multiple build teams use a single stable endpoint even as administrators add or modify underlying repositories. A group can contain hosted repositories, proxy repositories, and other group repositories. Nested structures are useful when multiple teams share a common set of proxies, yet without tracking member order, access permissions, and per-proxy routing rules, it becomes very hard to explain why an artifact was returned, blocked, or slow to download.

This lesson focuses on tracing a request path through nested groups, checking where routing rules apply, and designing configurations simple enough for operations teams to audit.

## 1. Distinguishing Member Repositories and Group Repositories

Nexus Repository has three common repository types:

- **Hosted** stores artifacts published or managed directly by the organization. This is typically where internal packages are published.
- **Proxy** fetches artifacts from an upstream repository and caches content in Nexus. Examples: Maven Central proxy or public npm registry proxy.
- **Group** combines multiple repositories of the same format under one URL. A group does not store artifacts independently; it provides a unified access point to its members.

A group can contain other groups. For instance, a CI group might include an internal hosted repository and a group aggregating external sources:

```text
maven-ci-release (group)              <- URL used by Maven CI
├── maven-releases (hosted)
└── maven-public-upstreams (group)
    ├── maven-central (proxy)
    └── vendor-maven (proxy)
```

In this example, `maven-public-upstreams` bundles external sources so multiple other groups can reuse them. `maven-ci-release` provides the final endpoint for pipelines. When adding or swapping an upstream, administrators update the member group without changing URLs in every Maven config file.

Do not add group layers merely to rename an endpoint. Every layer should have an explainable purpose, such as bundling public sources, grouping repositories of a format, or providing a read endpoint for a specific audience. Keeping group trees shallow helps on-call engineers expand a client endpoint down to actual proxies without wading through excessive layers.

## 2. Understanding Artifact Lookup Order in Groups

Nexus traverses group members in configured order. Once it finds a matching artifact in a member, Nexus returns that result before checking subsequent members. Ordering inside nested groups must also be inspected because it affects both the source and metadata clients receive.

Sonatype recommends placing hosted repositories higher than proxy repositories. Looking up hosted repos is generally faster because Nexus does not need to check upstreams. At the same time, if identical package coordinates exist in both hosted and proxy, ordering can determine which version or content is seen first.

For example, two sources both contain `com.acme:payment-client:2.4.0`:

| Member order | Possible outcome |
|---|---|
| `maven-releases` before `maven-public-upstreams` | Internal artifact in hosted is returned first if a match exists. |
| `maven-public-upstreams` before `maven-releases` | Proxy artifact may be returned first, shadowing the internal copy during that resolution. |

Therefore, when a pipeline gets the wrong artifact or metadata, inspect member order across every group along the path before clearing caches or altering client settings.

For Maven, separate endpoints by release policy, such as dedicated groups for releases and snapshots. Avoid mixing releases and snapshots into one combined group when workflows can use separate groups; this makes client intent and publish permissions clearer.

## 3. Routing Rules Apply at Proxy Repositories

Routing Rules restrict which request paths a proxy repository is permitted to access upstream. This is a proxy request-filtering mechanism, not a group member list.

In Nexus Repository 3:

- Routing Rules apply only to proxy repositories.
- Each proxy repository can attach one rule; the same rule can be reused across multiple proxies.
- Rules have two modes: `BLOCK` and `ALLOW`. Matchers are Java-syntax regular expressions.
- A rule attaches to a specific proxy and remains effective whether that proxy sits directly inside a group or inside a nested group.
- Paths can be tested via **Test Path** on **Settings → Routing Rules**. The tool automatically prepends a leading `/` to the test path.

For example, a proxy serving only namespace `org.acme.payments` can be tested with a matcher like:

```regex
^/org/acme/payments/.*
```

This is an example matcher; select `ALLOW` or `BLOCK` per organizational policy and test both paths that should pass and paths that should be blocked. Never assume a parent group automatically applies a rule to all its members: open every proxy in the group tree and verify the rule attached there.

Overly complex regular expressions can consume excessive resources and in extreme cases pose a Regular Expression Denial of Service risk. For complex artifact allow policies, consider Repository Firewall rather than maintaining convoluted matchers. Every rule should have a descriptive name, an owner, and representative test paths.

## 4. Do Not Confuse Three Routing Layers

When investigating a request, pinpoint which configuration layer is acting:

| Layer | Question to answer | Where to check |
|---|---|---|
| Group membership and order | Which repositories does the request traverse and in what order? | **Settings → Repositories**, open the group and inspect **Member Repositories**. |
| Proxy Routing Rule | Is the proxy permitted to handle this artifact path? | Open the proxy repository to check its attached rule; use **Settings → Routing Rules → Test Path** to test matchers. |
| Format-specific endpoint | Is the client calling the right URL or connector for that format? | Repository settings and client config, especially for Docker. |

For Docker, Path-Based Routing or connector/port defines how Docker clients reach endpoints. Routing Rules filter request paths at the proxy. Both concepts can coexist in one system while solving separate problems. When debugging a `docker pull` failure, verify the URL/connector first, then trace through the group and proxy routing rules.

For npm and Docker groups, the **Writable Repository** field can specify which repository receives `POST` and `PUT` requests when clients publish through the group URL. Check this field if a package publishes successfully yet lands in an unexpected hosted repository. For Maven, clearly distinguish group read endpoints from hosted endpoints used for deploying releases or snapshots.

## 5. Procedure to Trace a Request Through Nested Groups

When a build fails to find an artifact, gets the wrong version, or downloads slowly, follow this order:

1. **Capture the actual URL from the client.** Check `settings.xml`, `.npmrc`, registry config, or image references in the pipeline. Record format, artifact path, and the accessing account identity.
2. **Identify the target repository.** In **Settings → Repositories**, locate the repository matching the endpoint. Confirm whether it is a group, proxy, or hosted repo and matches the client's format.
3. **Expand member lists in exact order.** For each group, note member names, repository types, and positions. If a member is another group, keep expanding until reaching leaf hosted or proxy repositories.
4. **Inspect hosted repositories.** Verify whether the artifact exists there, whether coordinates or namespaces match, and whether version policies fit. Check for internal artifacts colliding in coordinates with public artifacts.
5. **Inspect each proxy.** Verify Remote Storage URL, upstream availability, and attached Routing Rule. Run Test Path against the actual artifact path, plus one valid path and one path that must be blocked.
6. **Check permissions on the client-called endpoint.** Group permissions inherit down to members when requests pass through the group URL. This does not grant direct access to individual member repository URLs; direct access requires privileges on those repositories.
7. **Retry against the exact group endpoint.** Use the same path, account, and client tool as the pipeline. To isolate causes, admins may test individual member endpoints, while keeping direct-access results distinct from group-access results.
8. **Correlate logs and document the path.** Match request timestamps with request logs and Nexus logs; record entry group, checked members, upstream proxies, rules, and outcome. Never include tokens or passwords in shared logs or tickets.

A short inventory table keeps tracing consistent across environments:

| Group / repository | Type | Members or Remote Storage | Order | Routing Rule / notes |
|---|---|---|---:|---|
| `maven-ci-release` | Group | `maven-releases`, `maven-public-upstreams` | 1, 2 | Maven CI endpoint |
| `maven-releases` | Hosted | — | — | Internal releases only |
| `maven-public-upstreams` | Group | `maven-central`, `vendor-maven` | 1, 2 | Shared upstream group |
| `maven-central` | Proxy | Maven Central URL | — | Namespace restriction rule if needed |
| `vendor-maven` | Proxy | Vendor upstream URL | — | Dedicated rule for vendor namespaces |

The diagram below illustrates checkpoints when a request traverses nested groups:

```mermaid
flowchart TD
    A[Build client] --> B[maven-ci-release group]
    B -->|Member 1| C[maven-releases hosted]
    B -->|Member 2| D[maven-public-upstreams group]
    D -->|Member 1| E[maven-central proxy]
    D -->|Member 2| F[vendor-maven proxy]
    E --> G[Routing Rule of maven-central]
    F --> H[Routing Rule of vendor-maven]
```

This diagram illustrates an example layout. Live ordering must be read from the Nexus configuration of the affected environment.

## 6. Signs of Hard-to-Trace Configurations and How to Simplify

| Sign | Why it is hard to operate | Remediation |
|---|---|---|
| Deeply nested groups without clear purpose | Operators must open many pages to locate the final proxy. | Flatten intermediate layers that add no shared boundary or clear policy. |
| One proxy appears in many cryptically named groups | Changing a proxy rule affects many endpoints unpredictably. | Catalog which groups reference the proxy; name groups by format and purpose. |
| Many remote proxies inside one group | Requests trigger multiple upstream checks and increase latency. | Include only necessary upstreams; use Routing Rules to scope namespaces; monitor response times. |
| Hosted and proxy share namespaces or coordinates | Member order can expose clients to unexpected content. | Put appropriate hosted repos first, enforce internal namespace governance, and audit duplicates. |
| Shared group contains private repository | Users with group read can access private member content through the group endpoint. | Partition groups by access boundary; keep private repos out of public or broad groups. |
| Routing Rule uses cryptic regex without test cases | Minor edits can accidentally block or expose namespaces. | Keep matchers short, document intent, and save allow/block test paths. |
| Separate repository created per team only for namespace split | Repository sprawl increases admin overhead and hurts performance. | Consider a shared repository with Content Selectors; split repos only when storage or access boundaries demand it. |

Nexus queries remote proxies in a group; having too many proxies increases latency. Avoid stuffing every upstream into one catch-all group just for convenience. Design purpose-built groups, enforce HTTPS for Remote Storage, and attach Routing Rules to external proxies to restrict upstream lookups to needed namespaces.

## 7. Permission Checks When Changing Group Members

Group permissions must be treated as artifact visibility decisions. Users with group access can read member content through the group endpoint even without direct permissions on individual member repositories. Consequently, adding a private hosted repository into a shared group can expose its content through the group endpoint.

Before adding or removing members, determine:

- Who can read the group and who actually needs to read each member repository.
- Who has permission to add or edit group members.
- Whether the repository holds private packages, internal artifacts, or access-restricted upstream caches.
- Which pipelines use the group endpoint and whether the change alters the set of artifacts they see.

Per Sonatype advisory CVE-2026-113368 published in November 2026, Nexus Repository 3 from 3.0.0 to before 3.98.0 had a flaw allowing users with group add/edit permissions to add member repositories they lacked read/browse access on, and then read their content through the group. Sonatype fixed this in 3.98.0. After upgrading, still audit existing groups because the patch does not automatically remove members added beforehand. Restrict group add/edit permissions to trusted operators and audit members misaligned with intended access.

## 8. Common Troubleshooting Table

| Symptom | What to check first | Resolution |
|---|---|---|
| Client misses artifact via group yet direct member access works | Whether the member is in the group or child group; if proxy, whether a Routing Rule blocks the path. | Inspect group tree and run Test Path on proxy rules if applicable. Re-verify via the client's group URL. |
| Client receives unexpected version or content | Colliding coordinates in hosted and proxy; member order in parent or child group. | Check each source and adjust ordering per artifact distribution policy. |
| Requests are slow through group | High proxy count, slow Remote Storage, unrestricted namespaces. | Remove unnecessary proxies, move high-hit hosted repos earlier, apply appropriate Routing Rules. |
| User reads private package via group despite failing on direct hosted URL | Group read permissions and group membership. | Review members, group read permissions, and per-audience group boundaries. |
| `npm publish` or `docker push` writes to unexpected repository | Group's Writable Repository field. | Verify which repo receives `POST`/`PUT`, publish permissions, and client endpoint. |
| `docker pull` fails due to URL or path | Docker repository connector, port, or Path-Based Routing. | Compare Docker endpoint config with pipeline URL, then check group and proxy. |

## 9. Principles for Maintainable Configuration

- Every group should have a clearly documented purpose and audience.
- Keep nesting shallow; use names reflecting format, environment, or purpose like `maven-public-upstreams`, `maven-ci-release`, or `npm-team-read`.
- Place appropriate hosted repositories before proxies when prioritizing internal artifacts; verify ordering in both parent and child groups.
- Include only required proxies in a group; use HTTPS and Routing Rules to bound upstream namespaces.
- Separate read endpoints from publish endpoints per format capabilities; check Writable Repository on npm/Docker groups.
- Treat adding a member as an access-control change and assess impact on every client using that group.
- Document group diagrams, ordered member lists, routing rules, client endpoints, and owners alongside operational runbooks.

A clean configuration lets an operator quickly answer four questions: which group the client calls, which repositories that group expands into, which proxy handles the request, and which policy lets the request proceed. If answering those requires relying on an administrator's memory, simplify both the structure and its documentation.

## References

- [Sonatype: Repository Types](https://help.sonatype.com/en/repository-types.html) — distinguishing hosted, proxy, group; nested groups and member order.
- [Sonatype: Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html) — configuring group members, ordering, Writable Repository, and format fields.
- [Sonatype: Routing Rules](https://help.sonatype.com/en/routing-rules.html) — BLOCK/ALLOW modes, matchers, attaching rules to proxies, and path testing.
- [Sonatype: Administration Best Practices](https://help.sonatype.com/en/administration-best-practices.html) — proxy management, group performance, HTTPS, routing rules, and avoiding repository sprawl.
- [Sonatype Security Advisory: CVE-2026-113368](https://support.sonatype.com/hc/en-us/articles/56599581299987-CVE-2026-113368-Nexus-Repository-3-Group-Repository-Member-Authorization-Bypass-2026-11-04) — authorization flaw when adding members to groups and recommendations for upgrading and auditing existing groups.
