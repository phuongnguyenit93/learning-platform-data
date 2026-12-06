# Checking Support Conditions for Publishing Through a Group Before Use

## 1. Objectives and Decision Conditions

A Nexus group repository typically provides a single shared read URL across multiple member repositories. A common question when configuring CI/CD is whether the same group URL can be used both to pull and to publish artifacts.

The answer depends on **format, edition/license, version, writable repository configuration, and account permissions**. Current Sonatype documentation defines publishing through groups for **Docker and npm** under licensed entitlements. Administrators select a hosted repository to store write requests; POST/PUT requests sent to the group URL are routed to the selected hosted repository. This is not the default behavior for every group. See [Deployment to Group Repositories](https://help.sonatype.com/en/nexus-repository-pro-features.html) and [Writable Repository](https://help.sonatype.com/en/configurable-repository-fields.html).

This lesson belongs to the **Container** chapter of the Sonatype Nexus Repository operations module. After this lesson, you will be able to:

1. Distinguish the group read flow from the write flow routed to hosted.
2. Identify which formats/editions support Writable Repository.
3. Verify entitlement, hosted members, group members, and writable targets.
4. Configure Docker or npm clients to publish to a group when licensed.
5. Understand why Maven groups do not share this same configuration mechanism.
6. Verify authentication/RBAC, connectors, reverse proxies, and CI secrets.
7. Run smoke tests, verify artifacts in hosted, and roll back when needed.

> **Decision point:** Do not infer "a group can be pulled from" means "the group can accept publishes." Switch pipelines only after verifying **format support, appropriate license, Writable Repository pointing to the right hosted target, valid write permissions, and successful test requests**.

## 2. Distinguishing Read Flows and Write Flows

A group has two logical flows:

- **Read flow:** clients send GET requests via the group. Nexus searches members in configured order and returns the matching content.
- **Write flow:** for Docker/npm groups under a supported entitlement, POST/PUT requests to the group are routed to the selected target hosted repository.

~~~mermaid
flowchart TD
  C["Docker or npm client"] --> G["Group endpoint"]
  G --> R{"HTTP method?"}
  R -->|GET / pull / read| M["Search content in group members"]
  M --> H["Hosted member"]
  M --> P["Proxy member"]
  R -->|POST / PUT / publish| W["Writable Repository setting"]
  W --> T["Selected hosted repository"]
  T --> S["Store component / image"]
  S --> M
~~~

Example:

~~~text
Group:             docker-all
Group endpoint:    registry.example.org:18445
Hosted member:     docker-hosted
Proxy member:      dockerhub-proxy
Writable target:   docker-hosted
~~~

CI can push to the group endpoint if the feature is licensed and configured. Nexus routes write operations to the hosted target. A group does not create an independent storage copy; hosted is where artifacts are stored, and group is the aggregating endpoint.

| Concept | Function |
|---|---|
| Group members | Defines read sources and lookup order |
| Writable Repository | Specifies the hosted target receiving write requests from the group |
| Hosted repository | Stores published components/packages/images |
| Proxy repository | Caches content from upstream |
| Client registry URL | Endpoint called by Docker/npm clients |
| Permission | Authorizes the user to perform the operation |

## 3. Formats and Entitlements

Sonatype's Configurable Repository Fields documentation states that **Writable Repository is only available for Docker and npm groups**. This field selects the repository to receive POST/PUT requests when a client publishes to the group URL. The Pro feature matrix lists Deployment to Group Repositories for Docker and npm under licensed entitlements. See [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html) and [Nexus Repository Professional Features](https://help.sonatype.com/en/nexus-repository-pro-features.html).

| Format / Group Type | Writable Repository per Current Docs? | How to Publish |
|---|---|---|
| Docker group | **Yes, under licensed entitlement** | Select hosted target, then push to group URL |
| npm group | **Yes, under licensed entitlement** | Select hosted target, then `npm publish` to group URL |
| Maven group | **Does not have this Writable Repository field** | Publish directly to Maven hosted |
| NuGet group | Outside the scope of this Docker/npm writable group feature | Publish to NuGet hosted |
| PyPI group | Outside the scope of this Docker/npm writable group feature | Publish to PyPI hosted |
| Other group formats | Do not extrapolate from Docker/npm | Check format/API docs on the exact instance |

Repository creation capabilities also depend on version/edition and format support. For group publishing, Sonatype explicitly notes licensed entitlement scope. Before deploying, check the license/feature matrix of the exact instance.

### 3.1. Checking Entitlement

1. Open the license/entitlement management section of the Nexus instance.
2. Identify the running edition/entitlement.
3. Cross-check **Deployment to Group Repositories** in the feature matrix documentation.
4. Open the group configuration and confirm the **Writable Repository** field appears.
5. If the field is absent, publish directly to the hosted endpoint; do not simulate it by altering unsupported APIs.

Permission to create a group does not imply the license includes writing through a group. Being able to pull images from a group also does not prove group publishing is enabled.

## 4. Docker Group: Configuring Writable Repository

### 4.1. Topology

~~~text
docker-all (group)
  Members:
    1. docker-hosted
    2. dockerhub-proxy

  Writable Repository:
    docker-hosted
~~~

The hosted member stores internal images; the proxy caches upstream images; the group provides the consolidated endpoint. Choosing the writable target is a separate setting—do not infer the write target solely from member order.

### 4.2. UI Configuration

1. Open **Settings → Repositories**.
2. Select the Docker group, e.g., `docker-all`.
3. Verify the hosted target exists, is online, has the matching format, and uses an appropriate blob store.
4. Verify the hosted repository is a member of the group.
5. In the **Writable Repository** field, select `docker-hosted`.
6. Save the configuration.
7. Verify the Docker connector/reverse proxy points to the group endpoint.
8. Assign appropriate publisher and consumer permissions.
9. Test pushing a new test image/tag, never an actual release tag.

If the Writable Repository field does not appear, check entitlement, version/edition, and group type. Do not assume a Docker group is writable simply because it contains a hosted member.

### 4.3. Docker Client Publishing Through a Group

Suppose the group is exposed on a connector port:

~~~bash
docker login registry.example.org:18445

docker tag billing:1.4.0 \
  registry.example.org:18445/team-a/billing:1.4.0

docker push registry.example.org:18445/team-a/billing:1.4.0
~~~

Port `18445` is the group connector in this example, not the hosted connector. The Docker client sees a single registry endpoint; Nexus routes write operations to the selected `docker-hosted`.

After pushing, check the hosted repository to confirm the image is stored at the target. Sonatype describes pushing through a group as behaving like a hosted push once Writable Repository is selected. See [Pushing Images to a Group Repository](https://help.sonatype.com/en/pushing-images-to-a-group-repository.html).

### 4.4. Layer Reuse and Staging Limitations

When pushing to a Docker group, Nexus checks for layers already present in members to avoid duplicate uploads; output may display:

~~~text
Layer already exists
~~~

This saves storage and bandwidth. Sonatype also notes that **Staging moves cannot be used on writable repositories that are members of a Docker group**. If the release process depends on Staging/promote, evaluate the workflow before adopting a writable group.

## 5. npm Group: Configuring Writable Repository

### 5.1. Topology

~~~text
npm-all (group)
  Members:
    1. npm-hosted
    2. npm-proxy

  Writable Repository:
    npm-hosted
~~~

`npm-hosted` receives internal packages. `npm-proxy` caches upstream packages. `npm-all` provides a shared read endpoint; when supported by entitlement, `npm publish` sends to the group URL and the package is stored in the selected hosted repo. See [Publishing npm Packages](https://help.sonatype.com/en/publishing-npm-packages.html).

### 5.2. Configuring the Group

1. Open Settings → Repositories and select the npm group.
2. Verify hosted/proxy members share the npm format and are online.
3. Select `npm-hosted` in the **Writable Repository** field.
4. Save the configuration and verify the group endpoint.
5. Confirm the user/token has permission to publish via the group to the hosted target.
6. Use a test package scope to verify upload and consumer download.

Writable Repository routes POST/PUT to the selected hosted repo. Read requests continue functioning per group/member settings.

### 5.3. npm Client Configuration

Example `.npmrc` using the group URL:

~~~ini
registry=https://nexus.example.org/repository/npm-all/
//nexus.example.org/repository/npm-all/:_authToken=TOKEN_FROM_CI_SECRET_STORE
always-auth=true
~~~

This is an illustrative template; auth methods/endpoints must match the Nexus/npm version. Never commit real tokens. Use the CI secret manager to generate temporary configs or inject tokens.

Publish command:

~~~bash
npm publish --registry=https://nexus.example.org/repository/npm-all/
~~~

`publishConfig.registry` can be set in `package.json` if the package should always publish to that registry. Sonatype also describes overriding via the `--registry` flag or `publishConfig`.

Example scoped package:

~~~json
{
  "name": "@acme/billing-client",
  "version": "0.1.0"
}
~~~

After publishing, verify the package appears in `npm-hosted` and consumers can install it through `npm-all`. Do not treat a successful `npm publish` log as the sole proof; verify metadata and tarball at the exact target.

## 6. Maven Group: Why Must You Publish to Hosted?

A Maven group provides a shared resolution endpoint, commonly combining `maven-releases`, `maven-snapshots`, and a Maven Central proxy. However, Writable Repository per Sonatype documentation exists only for **Docker and npm groups**. Therefore, do not configure Maven publishing to a group using this same pattern.

~~~text
Download dependency:
  Maven client -> maven-public (group)
  Nexus searches hosted/proxy members

Publish release:
  Maven deploy -> maven-releases (hosted)

Publish snapshot:
  Maven deploy -> maven-snapshots (hosted)
~~~

Example POM:

~~~xml
<distributionManagement>
  <repository>
    <id>nexus-releases</id>
    <url>https://nexus.example.org/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-snapshots</id>
    <url>https://nexus.example.org/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
~~~

Consumers still use `maven-public` in repositories or Maven mirrors. A shared read path does not turn a Maven group into a write endpoint.

## 7. Reading and Writing Are Separate Processing Paths

| Request | Processing Path | Expected Outcome |
|---|---|---|
| Docker GET manifest/blob via group | Group lookup across members | Reads from appropriate hosted/proxy |
| Docker POST/PUT via group | Writable Repository if feature enabled | Uploads to hosted target |
| npm GET metadata/tarball via group | Group lookup across members | Reads existing package |
| npm PUT/POST publish via group | Writable Repository if feature enabled | Package stored in hosted target |
| Maven GET via group | Group lookup | Reads from hosted/proxy |
| Maven deploy to group | No Docker/npm Writable Repository support | Use Maven hosted URL |
| Push to proxy | Not an internal publish flow | Do not use proxy as target |
| Push directly to hosted | Hosted endpoint | Publishes per permissions/deployment policy |

HTTP methods are a helpful signal, but do not replace authentication, privileges, repository configuration, and policies.

## 8. RBAC and Credentials

| Principal | Expected Permissions | Endpoint |
|---|---|---|
| Docker CI publisher | Push to Docker group when writable feature enabled | Group endpoint |
| npm CI publisher | Publish to npm group when writable feature enabled | Group endpoint |
| Consumer/developer | Read/pull packages/images | Group endpoint |
| Deployment node | Read/pull images/packages | Group or hosted |
| Repository administrator | Manage groups, hosted targets, entitlements, roles | Nexus UI/API |

Publishers need appropriate privileges; never use Nexus admin for CI. Distinguish 401 due to authentication from 403 due to permissions, entitlements, or policies.

Docker login in CI:

~~~bash
printf '%s' "$NEXUS_DOCKER_PASSWORD" |
  docker login registry.example.org:18445 \
    --username "$NEXUS_DOCKER_USER" --password-stdin
~~~

npm uses tokens from a secret manager or an appropriate auth method. Never print `.npmrc` contents containing tokens to logs.

Principles:

- Grant secrets only to trusted release jobs.
- Separate read-only and publisher accounts.
- Never put tokens in image layers, Dockerfile `ARG`/`ENV`, or artifacts.
- Apply appropriate token rotation.
- Redact logs and avoid shell tracing.
- Never share publisher credentials with pipelines from untrusted forks/branches.

## 9. URLs, Connectors, and Reverse Proxies

Using the same group endpoint for push and pull can reduce the number of Docker connector ports that must be exposed. However, the endpoint must be designed cleanly:

- With connector ports, the group has its own port/URL.
- With reverse proxy/subdomains, the hostname must route to the group connector.
- TLS certificate/SAN matches the Docker client's hostname.
- The proxy forwards `Host`/headers and HTTP methods for uploads/downloads.
- Body size, timeouts, and buffering accommodate large manifests/layers.
- npm clients use the exact group HTTP(S) path.

Some errors only surface when publishing: GET works while POST/PUT is blocked, the reverse proxy enforces body limits, or the auth challenge returns an unreachable `realm` URL. Therefore, **test reads and writes independently**.

## 10. Testing Before Switching Pipelines

Do not switch all CI jobs to the group immediately upon seeing the Writable Repository field in the UI. Run controlled smoke tests.

| Check | Pass Condition |
|---|---|
| Entitlement | Deployment to Group Repositories feature is licensed |
| Format | Docker or npm group |
| Hosted target | Same-format hosted, online, suitable blob store |
| Writable setting | Exact hosted repository selected |
| Group members | Appropriate members present for read path |
| Authentication | Client login/token works via group |
| Write permission | Publisher permitted for POST/PUT |
| Publish smoke test | New artifact stored in hosted target |
| Read smoke test | Consumer pull/install via group succeeds |
| Integrity | Digest/integrity matches output |
| Reverse proxy | GET and POST/PUT route properly, no 413/timeouts |
| Rollback | Direct hosted fallback endpoint ready |

### 10.1. Docker Smoke Test

~~~bash
docker login registry.example.org:18445
docker tag hello-world:latest \
  registry.example.org:18445/lab/group-write-check:0.1.0
docker push registry.example.org:18445/lab/group-write-check:0.1.0
~~~

After pushing:

1. Open `docker-hosted` in Browse/Search.
2. Locate path `lab/group-write-check` and tag `0.1.0`.
3. Verify the manifest/layers exist in the hosted target.
4. Pull the image via the group endpoint.
5. Compare digest/manifest identity.
6. Test with a read-only account to verify the consumer path.

If output shows `Layer already exists`, that may be normal layer reuse behavior; verify the final manifest/tag.

### 10.2. npm Smoke Test

~~~bash
npm publish --registry=https://nexus.example.org/repository/npm-all/
~~~

After publishing:

1. Check package metadata in the npm hosted target.
2. Verify the version and tarball path.
3. Have a consumer install the package through the npm group.
4. Inspect request logs if group read works but publish fails.
5. Verify `publishConfig.registry`, scope, and token targeted the exact endpoint.

Do not publish an already-existing real version to test overwrite permissions.

## 11. Verifying the Actual Storage Location

Record the group name/format/endpoint/members, Writable Repository target, hosted status, blob store, deployment policy, license, roles, connector route, and change operator.

Use the Browse UI or format-appropriate Components/Assets API to locate the asset inside the **hosted target**. For Docker, identify the repository and image/tag/digest. For npm, identify the package scope/name/version and tarball. Do not check only the group URL because a group is not an independent storage location.

Sample internal verification record:

~~~yaml
publishTest:
  format: docker
  group: docker-all
  endpoint: registry.example.org:18445
  writableRepository: docker-hosted
  artifact: lab/group-write-check:0.1.0
  publisher: ci-container-release
  result: verified
  verification:
    hostedComponentFound: true
    consumerPullThroughGroup: true
    digestMatched: true
~~~

This is an internal record, not a Nexus API response. Never record tokens/passwords/private keys. Mark `result` as `verified` only when backed by evidence from Browse/API/logs.

## 12. Limitations to Evaluate Before Using Writable Groups

### 12.1. Staging Moves with Docker Groups

Sonatype notes that Staging moves cannot be used for writable repositories that are members of a Docker group. If the release process depends on Staging/promote, resolve this requirement before switching to a shared write endpoint. Publishing directly to hosted can be retained if staging is mandatory. See [Pushing Images to a Group Repository](https://help.sonatype.com/en/pushing-images-to-a-group-repository.html).

### 12.2. Same Endpoint Does Not Mean Same Permissions

A single group endpoint does not mean every user has publish rights. Separate publisher roles from consumer roles, restrict hosted targets/paths per organization, and monitor POST/PUT requests. If desired permissions cannot be expressed through the group, keep a dedicated hosted URL for publishers.

### 12.3. One Write Target per Group

Writable Repository specifies a single target repository for group writes. If releases/snapshots or internal/partner images must be separated into different hosted repos, design separate groups/targets accordingly. Do not assume the group automatically picks a target based on tag or package scope.

### 12.4. Layer Reuse Is Not Retention

A Docker group can check layers across members to avoid duplicate pushes. This saves storage/bandwidth, but cleanup/retention must still rely on components/tags/manifests and repository policies. Never delete blobs manually.

### 12.5. Endpoint Changes Affect Clients and Automation

Changing the registry in `.npmrc`, Docker host/port, or CI variables can impact auth, caches, reverse proxies, allowlists, and audits. Roll out team by team, document old/new endpoints, and keep a rollback plan.

## 13. Troubleshooting

| Symptom | Possible Cause | Check |
|---|---|---|
| Writable Repository missing | Missing entitlement or group is not Docker/npm | License, format/type/version |
| Docker push via group returns 401 | Wrong token/realm/host, logged into wrong endpoint | `docker login`, `WWW-Authenticate`, TLS/auth logs |
| Docker push returns 403 | Missing privilege on group/target | Nexus RBAC, publisher identity |
| Docker push reports 404/manifest errors | Wrong connector route/group mapping/path or hosted target issue | Endpoint, reverse proxy, hosted state |
| Docker shows `Layer already exists` | Layer already present in a member | Verify manifest/tag; may be normal optimization |
| Cannot use Staging moves | Writable hosted is a Docker group member | Evaluate feature limitation/release workflow |
| npm publish returns 401 | Wrong token/auth scope or `.npmrc` URL | Registry URL, token realm, scope |
| npm publish returns 403 | Publisher lacks permission or entitlement | Roles, hosted target, license |
| `npm install` works but publish fails | Read path works, write route/permission wrong | Writable target, POST/PUT route, roles |
| Publish succeeds but missing from hosted | Wrong target/namespace or confused group/member | Hosted target, path, and API |
| Only hosted URL can push | Group write feature disabled or unlicensed | Writable Repository, entitlement |
| Reverse proxy allows GET only | POST/PUT/body upload blocked | Method allowlist, body limit, timeout |
| npm package scope displays wrong | Wrong package name/scope or metadata | `package.json`, Browse/Search |
| Maven deploy to group fails | Maven group has no writable target in this mechanism | Point `distributionManagement` to Maven hosted |

### 13.1. Investigation Workflow

1. Confirm the client uses the exact group endpoint.
2. Check format: confirm Docker/npm supports writable groups under entitlement.
3. Check license/feature and the Writable Repository field.
4. Verify the hosted target matches format, is online, and is a member of the group.
5. Inspect auth challenges, tokens, publisher roles, and permissions.
6. Check the reverse proxy for POST/PUT, body size, and timeouts.
7. Read request logs and specific status codes; distinguish 401/403/404/413/5xx.
8. Inspect Browse/API on the hosted target and compare component/package/tag/digest.
9. If unresolved, temporarily revert CI to the direct hosted endpoint and log the rollback.

## 14. Practical Exercise: Proving a Group Can Accept Publishes

### 14.1. Preparation

- Nexus instance with the Deployment to Group Repositories entitlement.
- Docker hosted + Docker group or npm hosted + npm group.
- Hosted target selected in Writable Repository.
- Publisher account and consumer account.
- HTTPS endpoint via connector/reverse proxy.
- Never-before-published lab artifact/tag/version.

### Exercise A — Check Prerequisites

1. Record edition/version and license status.
2. Identify group format.
3. Verify the Writable Repository field appears.
4. Select the same-format hosted target.
5. Confirm the publisher has write permission and the consumer has read permission.

Outcome: clearly establish the feature is licensed and which hosted repository receives writes.

### Exercise B — Publish Docker Through a Group

1. Log into the group connector.
2. Tag a lab image with the group endpoint.
3. Push the image.
4. Observe layer reuse output if it appears.
5. Inspect the Docker hosted target and verify manifest/tag.
6. Pull through the group and compare digests.

### Exercise C — Publish npm Through a Group

1. Configure the group registry in `.npmrc` or `--registry`.
2. Prepare a lab package scope/version.
3. Run `npm publish`.
4. Inspect the package in the npm hosted target.
5. Re-install the package via the npm group with a read-only consumer.
6. Verify metadata/tarball and permissions.

### Exercise D — Distinguish Maven

1. Have Maven group `maven-public` and hosted `maven-releases`.
2. Confirm there is no Writable Repository setting like Docker/npm groups.
3. Publish via `distributionManagement` to hosted.
4. Resolve dependencies through the group.
5. Explain why a shared read path does not make a Maven group a write endpoint.

### Pass Criteria

| Criterion | Required Evidence |
|---|---|
| Entitlement | Edition/license permits deployment to group |
| Format | Docker or npm group |
| Writable target | Hosted explicitly selected |
| Authentication | Publisher login via group succeeds |
| Authorization | POST/PUT permitted per role |
| Storage | Artifact appears in hosted target |
| Read path | Consumer downloads via group successfully |
| Integrity | Digest/integrity or manifest/tag accurate |
| Maven distinction | Maven published directly to hosted |
| Rollback | Direct hosted fallback endpoint ready |

## 15. Self-Check Questions

1. **Can every group repository accept publishes?** No; check format and entitlement.
2. **Which formats have Writable Repository per Sonatype documentation?** Docker and npm groups.
3. **What does Writable Repository do?** Routes POST/PUT requests to the selected hosted repository.
4. **Can the writable target be a proxy?** No; the target must be an appropriate hosted repository.
5. **What does a Docker group push require?** A hosted target configured as the write destination.
6. **Does publishing through a group store into a separate group store?** No; it stores in the hosted target.
7. **Does a Maven group have a Writable Repository setting?** No; use hosted in `distributionManagement`.
8. **Why can a consumer pull while CI publish gets 403?** Reads and writes are governed by different permissions/routes.
9. **Does `Layer already exists` mean the push failed?** Not necessarily; Nexus may be reusing layers.
10. **Can a writable Docker group use Staging moves?** Sonatype notes they cannot be used with writable repositories that are members of a Docker group.
11. **Can one endpoint be used for both Docker pull and push?** Yes, under supported entitlements after selecting Writable Repository.
12. **What if the feature license is unavailable?** Publish directly to hosted and pull through group.
13. **Should publisher credentials be given to every developer?** No; grant only to trusted pipelines/authorized personnel.
14. **How do you verify the publish target?** Inspect the selected hosted repository and check the assets there.
15. **When should you roll back to the direct hosted URL?** Whenever group write routing, entitlement, proxy, or auth flows fail to meet requirements.

## Official References

- [Nexus Repository Professional Features – Deployment to Group Repositories](https://help.sonatype.com/en/nexus-repository-pro-features.html): Docker/npm scope, entitlement, shared endpoint, and layer reuse.
- [Configurable Repository Fields – Writable Repository](https://help.sonatype.com/en/configurable-repository-fields.html): POST/PUT routing to hosted target and Docker/npm group restrictions.
- [Pushing Images to a Group Repository](https://help.sonatype.com/en/pushing-images-to-a-group-repository.html): entitlement, Writable Repository, layer reuse, and Staging moves limitation.
- [Publishing npm Packages](https://help.sonatype.com/en/publishing-npm-packages.html): publishing to npm groups with Writable Repository and registry config.
- [Pushing Images](https://help.sonatype.com/en/pushing-images.html): publishing Docker to hosted repositories and connector ports.
- [Repository Types](https://help.sonatype.com/en/repository-types.html): hosted, proxy, group, and member order.
- [Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html): cross-checking instance API/schemas.

*Repository names, hosts, ports, image paths, package scopes, and versions in examples are illustrative. Entitlement, feature availability, UI, and APIs may depend on edition/version. Before production, verify on the exact Nexus instance, test publish/pull with real clients, and keep evidence that the hosted target received the artifact.*
