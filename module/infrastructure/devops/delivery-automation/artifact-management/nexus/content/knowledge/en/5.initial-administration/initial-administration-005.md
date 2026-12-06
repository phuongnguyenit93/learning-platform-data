# Configuring Anonymous Access According to Organizational Policy

## 1. Why Decide Anonymous Access Permissions Early in Nexus Administration?

**Sonatype Nexus Repository** manages and distributes artifacts for build and release workflows: Maven libraries, npm packages, Docker/OCI images, and other formats supported by your deployed version. A single Nexus instance may simultaneously hold public libraries, internet-cached dependencies, internal development artifacts, and production releases. Therefore, deciding whether to allow **anonymous access** directly affects who can download and discover those artifacts.

In the **Initial Administration** chapter, this configuration step should occur after classifying your data and before publishing endpoints to developers or CI/CD pipelines. No single default fits every organization: internal artifact repositories typically require authentication, whereas a public SDK distribution repository may intentionally permit downloads without signing in.

The objectives of this lesson are:

1. Understand how anonymous access interacts with Nexus accounts, roles, and privileges.
2. Decide when anonymous read access is permitted under organizational policy.
3. Scope permissions strictly to **approved public repositories**, avoiding accidental exposure of internal repositories.
4. Test access for Maven, npm, Docker clients, group/proxy endpoints, and relevant REST APIs.
5. Record evidence, monitor traffic, and know how to revoke access if exposure is detected.

> **Governance principle:** Allow anonymous access only with an approved purpose and scope; unauthenticated users must receive only the privileges genuinely needed for content approved for distribution.

## 2. How Does Anonymous Access Work in Nexus Repository?

When a client sends a request to Nexus **without valid authentication credentials**, the application evaluates the request using the configured anonymous access policy:

- If anonymous access is **disabled**, requests to protected resources require authentication; clients may receive HTTP 401 Unauthorized or an endpoint-appropriate response.
- If anonymous access is **enabled**, Nexus processes the request under the configured anonymous user identity, using the **roles and privileges** assigned to that identity.
- Enabling anonymous access does not mean every action is permitted by default. **The effective permissions of the anonymous principal** determine which repositories or APIs can be read or browsed.
- Accounts signing in with passwords/tokens and CI/CD accounts continue using their own assigned permissions; anonymous access does not replace RBAC.

On many Nexus Repository 3 installations, the anonymous identity is the <code>anonymous</code> user and may be assigned a role such as <code>nx-anonymous</code>. **Verify exact account names, default roles, and available privileges directly on your running version/instance**, because modified setups may differ from initial defaults.

### Authorization Decision Flow

~~~mermaid
flowchart TD
    C["Client requests artifact / API"] --> A{"Valid credentials provided?"}
    A -- "Yes" --> U["Identify user / token and corresponding roles"]
    A -- "No" --> E{"Anonymous access enabled?"}
    E -- "No" --> N["Require authentication / deny access"]
    E -- "Yes" --> G["Evaluate under anonymous user and roles"]
    U --> P{"Has privilege for resource and action?"}
    G --> P
    P -- "Yes" --> R["Serve content / permitted operation"]
    P -- "No" --> D["Deny per endpoint authn/authz mechanism"]
~~~

This is a **conceptual** diagram. Specific HTTP status codes depend on request type, registry protocol, realms, reverse proxies, and version. In particular, the Docker Registry API uses a Bearer token exchange step; an HTTP 401 response with <code>WWW-Authenticate</code> is sometimes just a **protocol challenge step**, not proof that anonymous pulls are blocked.

### Three Boundaries to Distinguish

| Boundary | Meaning | Operational Question |
|---|---|---|
| **Authentication** | Which user/token is the client, or is it the anonymous principal? | Did this request include credentials? |
| **Authorization** | Does the principal hold privileges for the repository/action? | Does anonymous have read access only on approved public repositories? |
| **Network reachability** | Which networks (Internet, VPN, intranet) can reach the endpoint? | Is the URL exposed beyond intended networks, including via reverse proxy? |

A Nexus instance reachable only from an intranet **still needs authorization**; and an HTTPS endpoint **does not imply** login is required. Anonymous access is an application-level policy and cannot be replaced by assuming a URL is "hard to guess."

## 3. Define Organizational Policy Before Enabling

Before editing configuration, inventory all repositories and classify artifacts by intended use. Decisions should be approved by data owners or security governance.

| Content Category | Example | Recommended Anonymous Policy |
|---|---|---|
| Approved public releases | Maven SDK, npm package for customers to download freely | May allow read access on the designated public repository |
| Internal libraries | Libraries used across company systems | Deny anonymous |
| Internal deployment Docker images | Backend service images or ops tools | Deny anonymous |
| Proxies to external registries | Maven Central, public npm registry | Weigh cost, licensing, security, and intended consumers |
| Repository groups mixing internal and public | Group combining internal hosted and Internet proxy | Do not approve anonymous on that group without verifying every access path |
| Temporary data, snapshots, experiments | Feature builds, prereleases | Normally require authentication and restrict permissions |
| Admin APIs, user management, system config | Roles, secrets, repository settings, tasks | Never grant to anonymous |

For example, an organization wants to publish a public Java SDK while keeping an internal Docker registry. It can use <code>maven-sdk-public</code> for public SDK distribution, <code>maven-internal</code> for proprietary libraries, and <code>docker-private</code> for production images. Only the public repository should be considered for anonymous read access.

**Enabling anonymous access instance-wide has broad impact.** If the anonymous user/role already holds wildcard privileges, toggling the setting on can immediately expose other repositories. Therefore, **auditing and narrowing roles/privileges before enabling** is a prerequisite.

### Approval Questions

1. Which artifacts **are approved for public release**? Who is the data owner?
2. Who needs unauthenticated access: customers, partners, automated jobs, or anyone on the Internet?
3. Could a read-only service account/token be used instead of anonymous access? Many internal pipelines benefit from token-based auditability.
4. Which endpoints can serve the traffic: direct repository, group, reverse proxy, Docker hostname, or REST API?
5. What are the requirements for auditing, rate limiting, bandwidth, log retention, and access revocation?
6. If an artifact switches from public to internal, is there a process for **revoking access, purging caches, and assessing downloaded copies**?

Once artifact bytes have been downloaded externally, turning off access cannot recall those copies. Distribution decisions must review content and licensing **before granting access**.

## 4. Roles and Privileges: Scoping Access Per Repository

Nexus Repository uses **role-based access control (RBAC)**. Users receive roles; roles bundle privileges that define allowed actions. For format-specific repositories, privileges typically follow the pattern:

~~~text
nx-repository-view-<format>-<repository>-read
nx-repository-view-<format>-<repository>-browse
~~~

For instance, for a Maven repository named <code>maven-sdk-public</code>, read access may appear as <code>nx-repository-view-maven2-maven-sdk-public-read</code>. The internal **format name** for Maven in Nexus Repository 3 is typically <code>maven2</code>; select actual privileges from your instance UI rather than typing strings and assuming they exist.

| Privilege | Effect to Consider | Grant to Anonymous? |
|---|---|---|
| <code>read</code> privilege on an approved public repository | Downloads artifact contents | Only when policy permits |
| <code>browse</code> privilege on that repository | Lists/browses resources via relevant APIs or UI | Evaluate separately; often no need to expose directory listings |
| <code>add</code>, <code>edit</code>, <code>delete</code> privileges | Uploads, modifies, or deletes assets | Do not grant |
| Repository create/edit, security admin, tasks, blob store rights | Alters service-wide config or state | Do not grant |
| Wildcard privileges such as <code>nx-repository-view-*-*-read</code> | Risk applying across multiple formats/repositories | Avoid if only publishing one repository |

**Browse and read are not synonymous.** An account may download an artifact when it knows the exact path without being able to list directories, depending on the endpoint and permissions. Conversely, granting browse alone does not guarantee download capability. Always test real behavior with Maven, npm, and Docker clients rather than predicting purely from privilege names.

### Safe Configuration Principles

- Create or edit a **read-only role** scoped strictly to the approved repository/format.
- Assign that role to the configured **anonymous user** and inspect all inherited roles on that user.
- Remove overly broad default privileges from anonymous scope before enabling the feature.
- Never attach administrative roles like <code>nx-admin</code>, wildcard write privileges, or CI account roles to the anonymous user.
- When separating public and private packages, split repositories or endpoints cleanly. **A role does not turn a subfolder inside a repository into a private vault** unless fine-grained content restrictions are explicitly configured and verified.

Nexus provides different privilege types such as repository view, application, or content selector depending on version/edition. If using a **content selector** to filter by path/name, be sure to test **direct asset downloads**, not just search. A flawed filter expression can expose unintended resources.

## 5. How Hosted, Proxy, and Group Repositories Change Risk Scope

### Hosted Repository: Organization-Owned Data

With a public Maven hosted or npm hosted repository, anonymous read lets clients download artifacts without tokens. This is convenient for SDKs, yet places strict responsibility on release pipelines: never accidentally upload credentials, source maps containing sensitive data, confidential documents, or experimental builds.

When one format holds both public and private artifacts, splitting them into **two hosted repositories** makes authorization, retention, and content inspection much clearer.

### Proxy Repository: Upstream Data and Bandwidth

A proxy such as <code>maven-central-proxy</code> serves dependencies from upstream and may cache them in the blob store. Allowing anonymous reads on a proxy can drive significant traffic and cache growth, even when it holds no proprietary artifacts. Decisions must weigh quotas, upstream terms, dependency governance, and download abuse risks.

A proxy pointing to an external registry **does not mean** anonymous requests to Nexus should be allowed. Nexus acts as an independent control point and can require authentication even when upstream is public.

### Group Repository: Indirect Paths Requiring Testing

A group aggregates multiple member repositories. Example:

~~~text
maven-company (group, for internal CI)
  ├─ maven-internal (hosted, private)
  └─ maven-central-proxy (proxy)

maven-sdk-public (hosted, public library distribution)

maven-external (group if org needs a public endpoint)
  └─ maven-sdk-public (approved hosted)
~~~

This layout illustrates one way to separate scopes. If you grant anonymous access on a group that mixes internal and public members, **do not assume internal data is safe solely because of permissions on the member repository**. Verify how Nexus evaluates privileges across groups, members, and package resolution paths on your actual version with positive and negative tests.

**Design rule:** Public endpoints should include only repositories and content classified as public. Specifically, test a direct path to **a known existing private asset** through the group rather than checking only the browse tree.

## 6. Configuration Workflow in the Admin UI

The following steps apply conceptually to Nexus Repository 3. Menu labels and field names vary by version, edition, and admin privileges.

### Step 1 — Inventory Current Configuration

Sign in with an authorized administrator account and record:

1. **Administration → Repositories:** list of hosted, proxy, group repos; formats, endpoints, group members, online state.
2. **Security → Users/Roles/Privileges:** whether the anonymous user exists; existing roles and privileges, especially wildcards.
3. **Security → Anonymous** (or equivalent screen): current anonymous access status and selected anonymous user.
4. Reverse proxies, firewalls, hostnames, and Docker connectors: routes reachable from external networks.

If your version places menus differently, consult that release's administration documentation. Avoid "test-enabling" directly in production before knowing all existing anonymous permissions.

### Step 2 — Document Policy Decisions

Example organizational policy:

| Repository | Type / Format | Anonymous Read | Anonymous Browse | Rationale |
|---|---|---|---|---|
| <code>maven-sdk-public</code> | hosted / Maven | Yes | As needed | Approved SDK distribution |
| <code>maven-internal</code> | hosted / Maven | No | No | Internal libraries |
| <code>npm-private</code> | hosted / npm | No | No | Internal company app packages |
| <code>docker-production</code> | hosted / Docker | No | No | Production deployment images |
| <code>maven-central-proxy</code> | proxy / Maven | No in this example | No | Used only via authenticated CI |
| <code>maven-company</code> | group / Maven | No | No | Potentially includes internal artifacts |

This is an **illustrative policy table**, not YAML/API configuration you can import directly into Nexus. The deploying team must record the approver, effective date, and any real exceptions.

### Step 3 — Prepare a Scoped Anonymous Role

In the Roles/Privileges screen, select or create a role holding **only approved read privileges**. In the example above, the role grants read access only to <code>maven-sdk-public</code> (plus minimal extras if clients strictly require them).

Double-check:

- No inherited role contains wildcards opening all Maven/npm/Docker repositories.
- No add, edit, delete, repository config, user management, or task privileges.
- No group containing private data is reachable by anonymous through another route.
- Any legacy roles attached to the anonymous user have been reviewed so privileges do not accumulate unintentionally.

If you also want to hide package names from listing views, evaluate `browse` separately and verify whether other public endpoints expose metadata.

### Step 4 — Set Anonymous Access State

In **Security → Anonymous** or the equivalent screen:

- **Authenticated-only policy:** uncheck/disable anonymous access and save.
- **Selective public artifact policy:** select the intended anonymous user, verify its narrowed role, and enable anonymous access under an approved change workflow.

Record before/after config, operator, and scope changed. Never route every pipeline through the anonymous account: internal pipelines should use dedicated service accounts/tokens with isolated read/write rights for auditability and revocation.

### Step 5 — Verify and Roll Out Across Environments

Test in a staging/test environment matching production before applying via change management. Testers must use clients **with no cached credentials or tokens**. Verify both permitted downloads and mandatory denials before exposing URLs to the Internet.

## 7. Testing with HTTP and Real Clients

### Construct Uncredentialed Tests

Suppose Nexus exposes Maven endpoints over HTTPS:

~~~text
https://nexus.example.internal/repository/maven-sdk-public/
https://nexus.example.internal/repository/maven-internal/
~~~

Addresses and repository names above are **examples**. Choose two **verified existing assets**: one approved public POM/JAR and one private POM/JAR used strictly for admin verification.

~~~bash
# Leading -q ignores ~/.curlrc which might supply credentials.
# Do not pass -u, tokens, or Authorization headers.
PUBLIC_URL="https://nexus.example.internal/repository/maven-sdk-public/com/example/sdk/1.0.0/sdk-1.0.0.pom"
PRIVATE_URL="https://nexus.example.internal/repository/maven-internal/com/example/private-lib/1.0.0/private-lib-1.0.0.pom"

curl -q -sS -o /dev/null -w 'public: HTTP %{http_code}\n' "$PUBLIC_URL"
curl -q -sS -o /dev/null -w 'private: HTTP %{http_code}\n' "$PRIVATE_URL"
~~~

Expected outcomes when **public SDK distribution is approved**:

- For the verified existing public asset, uncredentialed requests succeed: typically HTTP 200.
- For the verified existing private asset, uncredentialed requests **fail**: typically HTTP 401 or 403, depending on mechanism.
- Run the same check against related **group URLs**. There must be no indirect path returning HTTP 200 for private artifacts.
- Next, test with a **valid credentialed** CI/CD account: it must read all repositories aligned with its role.

Avoid testing access by requesting a **non-existent** path: HTTP 404 does not prove private content is protected. Likewise, HTTP 200 from a login page or generic UI path does not prove an artifact is readable.

### Verify Actual Downloaded Content

For a public package, download to a temporary file and compare its checksum with the release record:

~~~bash
curl -q --fail --location --show-error --silent \
  -o /tmp/sdk-1.0.0.pom "$PUBLIC_URL"
sha256sum /tmp/sdk-1.0.0.pom
~~~

Compare the SHA-256 against an independent reference checksum recorded during release. Never count a proxy HTML page or login page as a pass; inspect contents, content type, and digest whenever possible.

**Test environment note:** OS proxies, `HTTP(S)_PROXY` environment variables, auth plugins, and browser-saved credentials can skew results. Test from a clean host or profile, note your network vantage point, and strip any automatic auth helpers.

### Maven and npm

Maven may read credentials from <code>settings.xml</code>; npm may use <code>.npmrc</code> or environment tokens. When testing anonymous access, use an isolated client environment with no stored credentials. For Maven, test actual POM/JAR download URLs; for npm, check package metadata and tarball URLs returned by the registry.

When requests traverse repository groups, test both direct hosted/proxy endpoints and group endpoints to catch permission evaluation differences. **A client resolving a dependency is not sufficient proof the policy works**, because the artifact might come from local cache; use uncached test coordinates/paths or inspect actual requests hitting Nexus.

### Docker/OCI Registry

A Docker pull makes multiple requests to <code>/v2/</code>, exchanging tokens and fetching manifests and blobs/layers. With the Docker Bearer Token Realm, an HTTP 401 challenge from <code>/v2/</code> can be a normal protocol step. Do not rely solely on <code>curl -I https://registry.example.internal/v2/</code> to decide whether anonymous pull is enabled or disabled.

Test from a Docker client **with no stored credentials**, requesting a manifest or pulling **a known existing image tag/digest**:

- Private images must fail to pull without credentials.
- Public images, if the organization intentionally exposes a public Docker registry, must pull anonymously within granted scope.
- Test both manifests and layers; metadata endpoints can behave differently from full image downloads.
- If using the Docker Bearer Token Realm, verify realm configuration, hostnames, proxies, and actual repository permissions.

Docker may persist tokens in its config directory. To avoid inheriting an earlier login session, test inside a **fresh Docker environment with no `config.json` or credential helper**, then inspect registry logs. Never run <code>docker logout</code> on a shared workstation if doing so disrupts others.

## 8. Acceptance Test Matrix

Before approving the configuration change, use a matrix like the following:

| Client / Request | Public Maven Asset | Private Maven Asset | Private Docker Image | Nexus Administration |
|---|---|---|---|---|
| Unauthenticated | **Readable**, if approved | **Denied** | **Denied** | **Denied** |
| Internal build CI account | As needed | Readable when permitted | Per role | Denied |
| Deployment CD account | As needed | Reads assigned artifacts | Reads assigned images | Denied |
| Authorized admin | Per privileges | Per privileges | Per privileges | Allowed authorized admin tasks |

Additional cases to verify:

1. **Direct paths and groups:** private assets never leak through aggregate endpoints.
2. **Browse and search:** internal package metadata is not exposed against policy.
3. **Upload/overwrite/delete:** anonymous users cannot write, modify, or delete artifacts.
4. **APIs:** administrative and sensitive endpoints reject unauthenticated calls.
5. **Network paths:** intranet, VPN, external Internet, and reverse proxies create no bypass routes.
6. **After logout / token expiry:** unauthenticated requests revert strictly to anonymous rights without retaining prior account privileges.

Log results with timestamp, Nexus version, repository, URL, HTTP status, client, tested identity, and pass/fail outcome. **Never store tokens, passwords, or sensitive payloads** in test records.

## 9. Observability, Auditing, and Risk Mitigation

When anonymous access is enabled, Nexus cannot attribute individual requests to specific named users the way it does with CI accounts. Analysis therefore relies on access logs, source IPs (via trusted proxies), endpoints, transfer volumes, and timestamps.

Define upfront:

- **Network exposure:** public endpoints expose only approved routes; enforce TLS and proper reverse-proxy/load-balancer rules.
- **Traffic monitoring:** 2xx/4xx/5xx rates, download volume, anomalous path probing, and egress bandwidth.
- **Abuse controls:** rate limiting, quotas, or gateway/WAF protections where appropriate; never rely on a single control to protect private data.
- **Permission auditing:** track history of roles, privileges, and anonymous status; re-verify after upgrades or group modifications.
- **Lifecycle hygiene:** publish only approved versions; avoid leaking snapshots, source maps, debug binaries, or config files containing secrets.
- **Ownership:** designate who approves adding public repositories and who handles security incidents.

**Public artifact reads do not imply public writes.** Even an npm or Maven hosted repository serving a public SDK must require controlled publisher accounts with `add`/`edit` privileges. CI/CD should use secret stores, job-specific tokens, and TLS.

## 10. Revoking Anonymous Access and Incident Response

### When Policy Changes

If the organization decides to switch a repository from public to private:

1. Assess which artifacts were distributed; notify data owners and impacted consumers.
2. Remove anonymous read privileges on that repository or disable anonymous access instance-wide if policy requires.
3. Test all direct endpoints, groups, and Docker connectors; confirm uncredentialed requests are rejected.
4. Check CDN/reverse-proxy caches and external mirrors, since copies may persist outside Nexus.
5. Archive change evidence and assess impact on unauthenticated Maven/npm/Docker clients.

If you **disable anonymous access instance-wide**, clients previously pulling public packages without signing in will fail resolution or pulls. Plan a migration path, issue appropriate accounts/tokens, or expose a separate public endpoint if there is a valid business need.

### When Potential Private Artifact Exposure Is Detected

Prioritize containing permissions and shutting down unintended download paths per your incident response playbook while preserving logs and access evidence. Check whether actual asset bytes were read or only metadata was exposed; audit groups, roles, wildcard privileges, and reverse proxies. If an exposed artifact contained credentials, response must include revoking/rotating those credentials—deleting the file from Nexus alone is **not** enough.

### Common Issues

| Symptom | Initial Hypothesis | Verification Path |
|---|---|---|
| Public Maven returns HTTP 401 after enabling anonymous | Anonymous user lacks `read` privilege, wrong endpoint, or group issue | Check roles, repo format, path, and request logs |
| UI returns HTTP 200 yet JAR download fails | UI differs from repository endpoint; `browse` does not replace `read` | Verify real JAR/POM URL, HTTP status, and metadata |
| Private artifact downloads without credentials | Anonymous role has wildcard or another group/route exposes data | Inspect effective privileges, all endpoints, and known private assets |
| Docker <code>/v2/</code> returns HTTP 401 yet image still pulls | Protocol Bearer challenge | Test full pull/manifest flow with a clean client |
| Public Docker fails to pull while public Maven works | Docker realm, connector, hostname, or Docker permissions | Check Docker Bearer Token Realm and manifest/layer requests |
| npm client still installs packages after disabling anonymous | Package already in npm cache or client still holds token | Test clean environment, hit registry URL directly, check logs |
| Public proxy disk or bandwidth spikes | External clients pulling many dependencies via Nexus | Measure logs and traffic; consider limits, permission scope, caching |
| Blocked with HTTP 403 even while signed in | User authenticated yet missing specific privilege | Compare user roles and endpoint path; never enable anonymous to fix auth errors |

**Distinguishing HTTP 401, 403, and 404 in context:** 401 generally indicates authentication/challenge required, 403 generally means permission denied, and 404 can mean missing resource or intentional resource hiding. Never rely on a single code alone to declare a security policy sound.

## 11. Practice Scenario: Publishing an SDK While Protecting Internal Docker Images

**Context:** A team releases Java library <code>com.example:client-sdk:2.0.0</code> for customers to consume without accounts. The same Nexus instance also holds <code>com.example:billing-core:5.4.0</code> and Docker image <code>registry.example.internal/billing-api:5.4.0</code> strictly for internal CI/CD.

**Policy Requirements:**

~~~text
Anonymous
  └─ READ: maven-sdk-public (approved SDK)

Build account
  ├─ READ: maven-internal, maven-central-proxy
  └─ WRITE: authorized hosted repository for publishing

Deploy account
  ├─ READ: maven-internal (if app uses JARs)
  └─ READ: docker-production

Do not grant admin permissions to anonymous/build/deploy accounts.
~~~

**Execution Steps:**

1. Create or confirm separate public and private repositories with matching formats and distinct endpoints.
2. Audit existing anonymous roles; remove wildcards and any out-of-policy private read permissions.
3. Grant read only on <code>maven-sdk-public</code> (add browse only if requested and approved).
4. Enable anonymous access only after verifying all routes and effective permissions.
5. Using an uncredentialed client, download <code>client-sdk:2.0.0</code> and verify content.
6. Attempt to download <code>billing-core:5.4.0</code> directly **and** through any group; it must be rejected.
7. Attempt to pull <code>billing-api:5.4.0</code> using a clean Docker client; it must be rejected.
8. Using role-appropriate CI/CD accounts, confirm internal workflows still run.
9. Record results, approver, and the revocation procedure if the SDK ceases to be public.

**Acceptance Criteria:** Public SDK downloads accurately without an account; no anonymous path reads private artifacts; anonymous users cannot upload, delete, or administer Nexus; internal CI/CD continues using dedicated credentials.

### Self-Check Questions

1. Does enabling anonymous access at the service level make every repository public? Why must roles still be audited?
2. How does the difference between `browse` and `read` affect package list exposure versus binary downloads?
3. Why must a Maven group mixing internal and public repositories be tested separately?
4. Why is HTTP 401 on <code>/v2/</code> insufficient proof that a Docker image cannot be pulled anonymously?
5. Why can testing from a machine with existing <code>settings.xml</code>, <code>.npmrc</code>, or Docker credentials yield false conclusions?
6. If a private artifact has already been downloaded, does disabling anonymous access recall that copy?
7. When should you issue a read-only service account instead of enabling anonymous access?

## 12. Conclusion and Administration Checklist

Configuring anonymous access in Sonatype Nexus Repository is a **data publication decision** tied to organizational policy. A secure setup must be right across three layers simultaneously: **approved distributable repositories**, **privileges of the anonymous principal**, and **real client access paths**.

Before approving the configuration, confirm:

- [ ] Repository inventory classified as public/private and approved by data owners.
- [ ] All roles, inherited privileges, and wildcards on the anonymous user audited.
- [ ] Minimum privileges granted strictly to published repositories; no write or admin privileges.
- [ ] Groups, proxies, Docker connectors, and all public endpoints verified.
- [ ] Tested from clean clients against both an **existing public asset** and an **existing private asset**.
- [ ] CI/CD uses dedicated accounts/tokens with least privilege.
- [ ] Logging, monitoring, periodic permission review schedule, and revocation procedures established.

When these conditions are met, Nexus can serve approved public artifacts while maintaining strict access boundaries for internal libraries, production Docker images, and system administration.
