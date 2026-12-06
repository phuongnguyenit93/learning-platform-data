# Organizing Consumer Access Points After Release

> **Chapter:** Release Management  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — operating Sonatype Nexus Repository to manage, distribute, and control artifacts in the build/release pipeline; covering hosted/proxy/group repositories, Maven, npm, Docker registries, retention, access permissions, CI/CD, backups, and troubleshooting.

## Learning Objectives

After this lesson, you will be able to:
1. Design stable access points for developers, CI, and deployment environments after artifacts are released.
2. Select hosted, proxy, or group repositories suited to consumer needs.
3. Organize hostnames, reverse proxies, TLS, URL paths, and endpoint conventions into clear consumption contracts.
4. Configure Maven, npm, Docker, NuGet, PyPI, Go, and Raw clients to use the proper read endpoints.
5. Separate internal, partner, and public access points; apply appropriate authentication, authorization, and network policies.
6. Manage endpoint changes, migrations, versioning, and deprecation without breaking consumers.
7. Monitor reachability, caching, authentication errors, and distribution point availability.

## 1. What Is a Post-Release Access Point?

Once CI publishes artifacts into a hosted repository and a release is approved, consumers need a stable address to locate, download, and verify artifacts. That address is the **consumer access point** — the endpoint published to developers, build agents, deployment systems, or partners.

An access point may encompass:
- A stable hostname, e.g., `packages.example.com`.
- HTTPS/TLS certificates and a reverse proxy/load balancer.
- Format-specific repository URLs, e.g., a Maven group or npm group.
- Authentication and read permissions per user/group/service account.
- Client configuration guidance, version pinning, and checksum/signature verification.
- Network access rules, rate limits, monitoring, and support.

Consumers should not need to know the internal topology of how many hosted/proxy members exist or which Nexus node serves requests. They need a URL with a published owner, purpose, format, and operational policy.

~~~mermaid
flowchart LR
    D["Developer / CI / Runtime"] --> DNS["Stable DNS name"]
    DNS --> RP["TLS / Reverse proxy / Load balancer"]
    RP --> NX["Nexus Repository"]
    NX --> G["Consumer group endpoint"]
    G --> H["Hosted releases"]
    G --> P["Proxy cache"]
    H --> A["Approved release artifacts"]
    P --> U["Approved upstream content"]
~~~

This is a logical topology. Actual network, connector, routing, and high-availability implementations depend on your Nexus version/edition and organizational infrastructure.

## 2. Designing Repository Endpoints by Consumer Role

Access points should reflect consumer reading intent rather than exposing every internal repository.

| Consumer need | Suggested endpoint | Objective |
| --- | --- | --- |
| Maven dependency resolution | Maven group | Aggregates internal releases and approved upstream proxies |
| npm install | npm group | Provides internal and upstream packages via one registry URL |
| Docker/OCI pull | Docker group or published registry endpoint | Pulls images from authorized sources |
| NuGet restore | NuGet group | Resolves internal and upstream packages |
| Python install | PyPI group | Resolves wheels/sdists from hosted/proxy |
| Go module download | Go group | Serves private and public modules per policy |
| File/bundle download | Raw repository/path or release portal | Distributes explicitly versioned static artifacts |

Groups are usually the convenient read point when consumers need multiple sources of the same format. Hosted remains the publish target for release pipelines; proxy fetches/caches upstream. Do not configure consumers to publish to a group simply because the group URL is used for downloads.

### 2.1. Creating an Endpoint Contract

Each published endpoint should have a governance record:

| Attribute | Details to define |
| --- | --- |
| Logical name | Human-friendly name, e.g., `maven-public` |
| Format | Maven, npm, Docker, NuGet, PyPI, Go, or Raw |
| URL | Canonical HTTPS URL, trailing slash if clients require |
| Purpose | Which content is served, which consumer groups use it |
| Authentication | Anonymous, user token, bearer/API key, or other mechanism |
| Authorization | Read scope and included repositories/groups |
| Network | Internal, partner, VPN, private link, or public |
| Owner | Team accountable for the endpoint |
| SLO/support | Health checks, support hours, and change notifications |
| Lifecycle | Created date, review date, deprecation/retirement policy |

Contracts help application teams integrate without hunting for URLs in the Nexus admin UI or asking operators directly.

## 3. Stabilizing Hostnames and URLs

Avoid placing node IPs, internal container ports, or individual Nexus hostnames into application configurations. Use stable DNS names, e.g.:

~~~text
packages.example.com
maven.packages.example.com
npm.packages.example.com
docker.packages.example.com
~~~

You can use one shared hostname with repository paths or separate hostnames per format. Choose the model aligned with DNS, TLS, routing, and client capabilities.

### 3.1. One Shared Hostname vs. Multiple Hostnames

| Model | Advantages | Considerations |
| --- | --- | --- |
| Single hostname + path | Simpler certificate/DNS management; uniform URL conventions | Reverse proxy must route paths accurately; clients may require specific paths |
| Hostname per format | Isolates network policies, TLS, and logs by ecosystem | More DNS records/certificates and configuration |
| Hostname per trust zone | Separates internal/partner/public | Requires managing endpoints and permissions without overlap |

Never choose hostnames tied to node names or temporary addresses. If you swap Nexus clusters, reverse proxies, or storage topologies, consumer URLs should remain unchanged while the contract stays intact.

### 3.2. Reverse Proxies and Context Paths

Reverse proxies/load balancers typically handle TLS termination, routing, request size/timeouts, and access logging. Ensure:

- Preserve `Host` and forwarding headers per supported configuration.
- Do not strip `Authorization`, `WWW-Authenticate`, or redirects required by Docker/token flows.
- Forward base paths accurately, e.g., `/repository/<repo-name>/` and `/service/rest/` if APIs are exposed.
- Support HTTP methods and body sizes suited to each format's uploads/downloads.
- Set timeouts and buffering appropriate for large artifacts.
- Do not cache private responses or responses carrying authentication context.
- Never log `Authorization` headers, tokens, or passwords in access logs.

Never rewrite URL paths or strip prefixes without testing using real clients. A successful browser GET does not prove Maven deploy, Docker push, or npm publish works through the proxy.

## 4. TLS and Certificates for Consumers

Consumers must trust the certificate of the published hostname. If the endpoint sits behind a reverse proxy, the certificate clients see is normally the proxy/load balancer's certificate.

Checklist:
1. SAN includes the exact hostname clients use.
2. Certificate is valid/unexpired and sends the full chain.
3. Enterprise CA is installed in relevant runtime trust stores.
4. Maven/Gradle JVMs, npm/Node, Docker daemons, and OS tools are verified individually.
5. Internal service-to-service TLS is also verified if proxy-to-Nexus hops use HTTPS.

Never instruct consumers to disable certificate validation or use `curl -k` to work around errors. Distribute the CA properly per platform/client and maintain a rotation schedule.

### 4.1. TLS Trust Varies by Client

| Client | Where to check |
| --- | --- |
| Maven/Gradle | JVM truststore actually used by the process |
| Java deployment agent | JSSE or application's custom SSLContext |
| npm/Node | Node CA configuration and runtime trust behavior |
| Docker | Docker daemon/registry CA trust per OS/container runtime |
| curl/wget | OS CA bundle or tool-specific configuration |
| Browser | OS/browser certificate store |

Browser access succeeding does not prove other clients trust the endpoint.

## 5. Publishing Endpoints by Format

### 5.1. Maven

Consumers typically configure a mirror pointing to the Maven group in `settings.xml`:

~~~xml
<settings>
  <mirrors>
    <mirror>
      <id>company-maven</id>
      <mirrorOf>*</mirrorOf>
      <url>https://packages.example.com/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
~~~

Release publishers use the hosted URL in `distributionManagement`; the consumer-facing group endpoint is not a deployment target. Guidance should specify server credential IDs, read token/anonymous policies, and how to verify versions via Maven CLI.

### 5.2. npm

Consumers can configure the registry group in `.npmrc`:

~~~ini
registry=https://packages.example.com/repository/npm-all/
@acme:registry=https://packages.example.com/repository/npm-all/
~~~

Tokens are configured per registry host/path with package read permissions. Publishers use a separate npm hosted endpoint specified in publishing config. Never distribute publisher tokens in configuration guides meant for all developers.

### 5.3. Docker/OCI

Consumers pull from the published registry/group endpoint:

~~~bash
docker login docker.packages.example.com
docker pull docker.packages.example.com/team/base-image:1.2.0
~~~

The actual registry URL depends on connectors/ports or reverse proxy setup. Explicitly publish the login server, image namespace, tag/digest rules, and CA trust. If Docker Bearer Token flow is used, test the `/v2/` challenge and token service from the consumer's network.

### 5.4. NuGet

Consumers declare a NuGet source pointing to the NuGet group in `NuGet.Config`. The restore source may differ from the push URL for NuGet hosted. Endpoint guides must specify the v2/v3 URL provided by Nexus, safe credential storage, and a test restore command.

### 5.5. PyPI and Go

For PyPI, publish the index/group URL for installs and a separate hosted upload endpoint for publishers. For Go, publish `GOPROXY` pointing to the group/proxy; if using private modules, document `GOPRIVATE`, `GONOPROXY`, and `GONOSUMDB` per topology to avoid bypasses or leaking module paths.

### 5.6. Raw

For Raw, the URL path is the distribution contract. Publish conventions for product/component/version/platform, checksums/signatures, and manifest links. Consumers must pin exact versions/paths; Raw does not provide package version resolution itself.

## 6. Segmenting Access Points by Trust Zone

Not every artifact is meant for every consumer. Endpoints can be organized by trust zone:

| Zone | Consumer | Content scope | Suggested controls |
| --- | --- | --- | --- |
| Internal | Developers, internal CI, deployment agents | Private packages and approved upstream | VPN/private network, SSO/tokens, read scope |
| Partner | Selected partners or vendors | Explicitly shared packages/bundles | Dedicated group/host, named identities, auditing |
| Public | External consumers | Approved public artifacts only | Anonymous read or public identity, rate limits, metadata review |

Never create a shared group containing both public and private hosted members and enable anonymous read without auditing everything the group exposes. Anonymous access is an identity with privileges; test browse/search/download rather than checking a single URL.

### 6.1. Do Not Confuse a Public Endpoint with Public Artifacts

An Internet-reachable hostname does not mean every underlying repository should be public. Reverse proxy routing, Nexus anonymous permissions, and repository group membership jointly determine what is actually exposed.

Review:
- Group membership and member order.
- Anonymous browse/read privileges.
- Search API and component metadata that may leak names/versions.
- Direct URLs to hosted/proxy repositories if publicly routed.
- Caches or CDNs that might retain content after permissions are revoked.

## 7. Discovery and Consumer Documentation

An access point is only useful when consumers know how to use it. An internal catalog page or runbook should publish:

1. Canonical endpoints by format.
2. Packages/repositories served.
3. Authentication methods, permissions, and CA/TLS requirements.
4. Client configuration examples and connection test commands.
5. Version pinning, snapshot/stable, and digest rules.
6. Retention, deprecation, and release support policies.
7. How to report issues, owners, and SLA/support channels.
8. Advance warnings when endpoints or certificates are about to change.

Never put tokens, passwords, private keys, or URLs containing credentials into catalogs. Public documentation should contain only authorized public details; internal endpoints and private package names do not belong on the public Internet.

### 7.1. Consumer Quick-Start

A quick-start should include at least:

- Checking DNS/TLS to the hostname.
- Adding the format-appropriate group endpoint to the package manager.
- Configuring tokens/read identities via secure secret mechanisms.
- Querying a known package.
- Downloading a pinned version and verifying its digest if required by policy.
- Troubleshooting tips for 401/403/404/TLS/timeouts.

Example basic HTTP URL check:

~~~bash
curl --fail --silent --show-error --head \
  https://packages.example.com/repository/maven-public/
~~~

HEAD may not be supported identically across all repositories/clients; a 405 response does not necessarily prove the endpoint is broken. Test with real package managers, such as Maven dependency resolution or `npm view`.

## 8. Endpoint Stability and Migration

Consumer access points are contracts. Changing URLs can impact hundreds of build agents, developer workstations, and deployment systems.

A migration process should include:

1. Identifying the reason for change: hostname, certificate, repository topology, format, or trust zone.
2. Announcing the new endpoint and cutover date.
3. Maintaining the old endpoint during an overlap window if feasible.
4. Updating catalogs, base images, CI templates, developer docs, and deployment configs.
5. Testing consumers on the new endpoint with supported clients.
6. Monitoring remaining traffic to the old endpoint.
7. Retiring the old endpoint once owners confirm migration.
8. Keeping a rollback plan and change record.

Never change DNS or reverse proxy routing silently if consumers pin old hostnames/paths.

### 8.1. Versioned URLs vs. Stable URLs

Normally hostnames and repository paths should stay stable; versions belong in package coordinates/tags/digests. Do not create a new URL for every release version when package managers already provide version selection.

Versioned URLs can fit Raw files/bundles or release portals needing to pin a single file. Even then, maintain a canonical catalog and retention policy per path.

Examples:

~~~text
https://packages.example.com/repository/maven-public/       # stable endpoint
https://packages.example.com/repository/npm-all/             # stable endpoint
https://downloads.example.com/edge-agent/1.7.2/linux-amd64/  # versioned artifact path
~~~

### 8.2. Deprecation and Retirement

Deprecation notices should state:
- Old endpoint and replacement endpoint.
- Affected consumers/formats.
- Deprecation start date and retirement date.
- How to check whether consumers still use the old endpoint.
- Client-specific migration guides.
- Contact/owner and time-bound exception mechanisms.

Do not keep old endpoints indefinitely if they carry weak policies or expiring certificates; nor delete them before inventorying consumers.

## 9. Availability, Performance, and Caching

Good endpoints require operational controls:

- **Health:** check DNS, TLS, reverse proxy, and Nexus health using appropriate probes.
- **Capacity:** monitor request rates, concurrent downloads, response sizes, and storage.
- **Timeouts:** set timeouts commensurate with large artifacts; prevent proxies from closing connections prematurely.
- **Caching:** understand caching across Nexus proxies, HTTP proxies/CDNs, and package managers; avoid caching private responses outside trust zones.
- **Rate limits:** protect public/partner endpoints against bursts or abuse.
- **Retries:** consumers retry transient failures with backoff; never retry 401/403 or certificate errors indefinitely.
- **Resilience:** define behavior when Nexus/upstream is unavailable; builds may use local caches only under explicit policy.

Do not rely on a simple TCP port check to conclude consumers can download packages. Run synthetic transactions reading test packages through the exact endpoint/format.

### 9.1. Proxy Caches and Released Artifacts

Proxy repositories cache upstream content per format and Nexus semantics. Hosted release repositories hold organization-owned artifacts. Consumers should use stable groups to access authorized content, while understanding which members a group includes and how policy changes apply.

Stale caches or negative caching can prevent newly published packages from appearing immediately as expected. When investigating, check hosted sources, group membership, request URLs, cache behavior, and local client caches; never wipe caches broadly in production as a first step.

## 10. Observing and Auditing Access Points

Monitor at minimum:

| Metric/event | Meaning |
| --- | --- |
| Request count by endpoint/format | Usage levels and anomalous endpoints |
| 401/403/404 by route | Auth, permission, or path errors |
| 5xx/timeouts/latency | Proxy/Nexus/network health |
| Download bytes and concurrency | Capacity and traffic trends |
| Upstream proxy failures | Ability to resolve public dependencies |
| Certificate expiry | TLS outage risk |
| Consumer/user-agent or identity | Supports migration and investigation |
| Endpoint version/config changes | Contract change auditing |

Logs must strip `Authorization` headers, passwords, bearer tokens, and API keys. If logging user-agents or identities, comply with organizational privacy/audit policies.

### 10.1. Synthetic Consumer Tests

A synthetic check should use a read-only account and a known package:

1. Resolve metadata via the group endpoint.
2. Download a fixed-version artifact.
3. Verify status, size, and digest.
4. Record latency, repository/endpoint, and outcome.
5. Never publish or alter artifacts during synthetic tests.

Run separately for critical formats. A `curl` GET on a Raw file does not substitute for testing Maven/npm/Docker clients that use distinct auth/metadata flows.

## 11. Access Permissions at Consumer Points

A stable endpoint does not mean one credential works for every action.

| Persona | Recommended access | Should not have by default |
| --- | --- | --- |
| Developer | Read development groups | Release publish, delete |
| CI consumer | Read groups/proxies needed for builds | Publish, repository administration |
| CI publisher | Publish to assigned hosted; read needed build dependencies | Instance-wide admin, delete unless required |
| Partner | Read shared repositories/packages | Read entire internal groups |
| Anonymous public user | Read approved public content | Private browse/read, write |
| Operator | Administer endpoints/repositories within scope | Use operator credentials in build jobs |

Check both direct repository URLs and group URLs. If a private hosted repository remains directly routed externally, group permissions alone will not protect that hosted endpoint.

## 12. Troubleshooting

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| DNS fails to resolve | Wrong/unpropagated record or client uses another resolver | Check DNS from consumer network |
| TLS hostname mismatch | SAN excludes published hostname | Inspect certificate on live endpoint |
| `PKIX path building failed` | JVM lacks CA or incomplete chain | Check exact JVM truststore and intermediates |
| `401 Unauthorized` | Missing/wrong credentials, token realm/challenge, or mismatched token path | Check auth flow and secrets |
| `403 Forbidden` | Identity lacks read privilege or network-restricted | Check user/group and repository permissions |
| `404 Not Found` | Wrong URL path/repository or missing content | Compare catalog, Nexus URL, and repository name |
| Works in browser, fails in CLI | Client uses different truststore/auth/protocol | Test using actual Maven/npm/Docker/NuGet client |
| Consumer fetches packages outside Nexus | Missing mirror/proxy config or non-compliant fallback | Check client configuration and egress |
| Slow downloads | Reverse proxy buffering, timeouts, network, or storage | Measure per-hop latency and file sizes |
| Public endpoint leaks private packages | Broad group members/anonymous privileges or direct route | Review trust zones, groups, and direct URLs |
| Newly published package invisible | Hosted/group/cache/index/client cache out of sync | Check hosted first, then group/clients |
| Old endpoint still gets traffic | Unmigrated consumer configs | Analyze routes/user-agents, contact owners, and deprecate systematically |

### 12.1. Investigation Procedure

1. Gather full URL, format, client/version, timestamp, and network zone.
2. Test DNS and TLS from the consumer's exact host/container.
3. Determine whether requests hit a reverse proxy or Nexus directly.
4. Check auth identity and repository privileges without capturing raw tokens.
5. Confirm group/members and source hosted/proxy containing the artifact.
6. Test metadata request then download using the right package manager.
7. Correlate consumer, reverse proxy, and Nexus logs by correlation/time window.
8. During migrations, inspect old endpoint traffic and catalog status.

## 13. Lab Exercise: Publishing Maven and npm Access Points

**Context:** The organization runs an internal Nexus. Developers and CI need a stable endpoint to fetch packages; release pipelines publish to separate hosted repositories.

### Task A — Design Endpoint Contract
1. Choose a stable hostname, e.g., `packages.example.com`.
2. Create Maven group `maven-public` and npm group `npm-all` with approved members.
3. Document canonical URLs, owners, trust zones, TLS, and authentication methods.
4. Identify which hosted repositories accept publishes; never publish groups as upload targets.

### Task B — Configure Consumers
1. Configure Maven mirror pointing to `maven-public`.
2. Configure npm registry pointing to `npm-all`.
3. Use a read-only identity or anonymous read if allowed by policy.
4. Install the CA into the proper runner/consumer trust stores.
5. Verify a known dependency using Maven and `npm view`.

### Task C — Protect Publishers
1. Create separate publisher identities for Maven and npm hosted.
2. Inject secrets only in protected release jobs.
3. Test publishing to the right hosted repo and confirm publishing to the group is rejected.
4. Confirm a read token cannot publish.
5. Re-download the artifact through the group and compare digest with release output.

### Task D — Rehearse Migration
1. Create an alternate DNS/path endpoint in the lab.
2. Update consumer configs and run synthetic tests.
3. Monitor requests on the old endpoint.
4. Issue a deprecation notice and rollback plan.
5. Retire the old endpoint once consumers have migrated and owners confirm.

### Acceptance Record

| Field | Details to record |
| --- | --- |
| Endpoint | Hostname, path, format |
| Repository topology | Group members and hosted publish targets |
| Consumer | Developer, CI, partner/public |
| Network zone | Internal/partner/public |
| TLS | Certificate subject/SAN, CA, expiry |
| Authentication | Anonymous/token/identity provider |
| Authorization | Read scope, publisher scope |
| Client config | Maven settings, npmrc, Docker/NuGet config |
| Verification | Resolve/download, status, digest |
| Observability | Synthetic check, latency, error rate |
| Migration | Old/new URL, overlap, retirement date |
| Ownership | Team, support channel, review date |

### Self-Assessment Questions
1. How does a consumer access point differ from internal repositories?
2. Why are groups typically suited for resolve/read while hosted repos are for publishing?
3. When should you choose a shared hostname vs. separating hostnames by format/trust zone?
4. Which flows can a reverse proxy break if it drops headers or rewrites paths incorrectly?
5. Why doesn't browser success prove a Maven JVM trusts TLS?
6. What information must be included in an endpoint contract?
7. Why doesn't a public hostname mean every repository is public?
8. What must be checked before enabling anonymous read on a group?
9. When should URLs stay stable and when should paths carry versions?
10. What overlap window and deprecation plan should an endpoint migration have?
11. Why must synthetic checks use the actual package client?
12. How do you detect consumers still using an old endpoint?

## 14. Key Takeaways

- **A consumer access point is a distribution contract.** Publish stable URLs, formats, owners, purposes, TLS, authentication, and support policies.
- Groups are usually aggregated read/resolve endpoints; hosted repos are publish targets; proxies serve upstream/caching. Never assume a group URL is an upload target.
- Use stable DNS/hostnames instead of internal IPs/nodes/ports; reverse proxies must preserve auth challenges, headers, paths, methods, and required upload behaviors.
- Each client has distinct TLS trust and auth behaviors. Verify Java, npm/Node, Docker daemon, NuGet/PyPI/Go, and native tools from the right runtime.
- Separate internal, partner, and public trust zones. Review group membership, anonymous permissions, search metadata, and direct hosted routes.
- Write quick-starts/catalogs helping consumers use the right endpoints, credentials, version pinning, and checksum verification.
- Migrations require announcements, overlap windows, monitoring legacy traffic, rollbacks, and deprecation/retirement owners.
- Monitor synthetic resolves/downloads, latency, errors, certificate expiry, and caches; never use a standalone TCP health check to conclude a package endpoint works.

## References

- [Sonatype — Repository Management](https://help.sonatype.com/en/repository-management.html)
- [Sonatype — Repository Formats](https://help.sonatype.com/en/repository-formats.html)
- [Sonatype — Maven Repositories](https://help.sonatype.com/en/maven-repositories.html)
- [Sonatype — npm Repositories](https://help.sonatype.com/en/npm-registry.html)
- [Sonatype — Docker Repositories](https://help.sonatype.com/en/docker-registry.html)
- [Sonatype — Security and Authentication](https://help.sonatype.com/en/security.html)
