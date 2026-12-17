# Controlling Outbound Connections Based on Build Requirements

In the `DEVSECOPS_PIPELINE_SECURITY` module, build runners and containers routinely need outbound connections to fetch source code, download dependencies, access registries, submit scan results, or call release services. Every connection is a data path crossing a network boundary. If every job has unrestricted access to the Internet and internal networks, malicious code in pull requests, compromised dependencies, or hijacked build scripts can exfiltrate data, fetch uncontrolled tooling, or probe internal resources.

Outbound connection control (egress control) restricts where a job may connect, which protocols are permitted, and when connections can be opened. Policies should reflect the genuine needs of each job type: a pull request test job may only need a package mirror; a release job may need a registry and signing service; a deployment job may need a specific internal API. Never grant broad network permissions across an entire pipeline simply because one step downloads dependencies.

The core principle is **deny by default, allow only defined destinations and protocols, authorize per job, and inspect actual traffic**. Egress control reduces exfiltration and lateral movement capabilities, yet must pair with secret isolation, runner isolation, TLS verification, dependency pinning, and identity verification on target systems.

## 1. Treating Egress as a Security Boundary

Egress is traffic initiated from a runner, container, or workload inside the build environment toward a destination outside that network scope. Destinations may be the public Internet, SaaS, package registries, cloud APIs, internal services, or another subnet inside the same VPC.

A job with network connectivity can:

- Download dependencies, compilers, base images, and build tools.
- Exfiltrate source code, logs, artifacts, environment variables, or secrets to external endpoints.
- Reach metadata services or internal APIs if routing and firewalls allow.
- Download new scripts or binaries during the build, altering executed content beyond what was reviewed.
- Communicate with command-and-control servers if malicious code runs on the runner.
- Probe internal ports, hostnames, and services to discover lateral movement paths.

Consequently, the fact that `npm ci`, `pip install`, or `docker pull` requires Internet access does not mean every process in the job needs Internet access. Identify each destination and scope it per step/job where supported by the platform.

### Distinguishing Inbound and Outbound

- **Inbound:** connections from outside into the runner or build service. Requires governing listeners, webhooks, agent endpoints, and remote administration.
- **Outbound/egress:** connections initiated by jobs toward registries, APIs, or the Internet. Requires governing DNS, IPs/hostnames, ports, protocols, and transmitted data.
- **East-west:** connections between runners, containers, and services within the same network or across subnets. Requires restrictions similar to Internet egress as it forms a lateral movement path.

A firewall that blocks inbound while permitting all outbound does not protect data once malicious code executes inside the runner. A proxy that logs traffic without blocking direct connections likewise provides no enforcement.

## 2. Cataloging Connection Needs per Job

Before writing firewall rules, inventory the connections each job genuinely needs. Base the catalog on logs from representative runs, official service documentation, and dependency analysis; never guess from a generic domain list.

For each destination, record:

- Service name and business purpose.
- Hostname/FQDN, truly stable IP ranges if any, port, and protocol.
- Which job/workflow needs the connection and during which phase.
- Traffic direction, data sent/received, and credential type used.
- How TLS/certificates and endpoint identity are verified.
- Internal owner, service owner, and review expiration.
- Expected behavior when the endpoint is unavailable: fail, bounded retry, or mirror fallback.

| Destination Group | Example Needs | Jobs Likely Needing It |
|---|---|---|
| Source control | Check out source, fetch submodules | Checkout/build/test |
| Package registry | npm, PyPI mirror, Maven repository, NuGet feed | Dependency install |
| Container registry | Pull base images, push candidate images | Build/publish |
| Tool distribution | Download pinned compilers or scanners | Provisioning/tool setup |
| Identity provider | Exchange OIDC token for short-lived session | Publish/deploy |
| Artifact storage | Upload/download artifacts by digest | Build/promote/deploy |
| Security service | Submit scan results, fetch policies or advisories | Scan/compliance |
| Deployment API | Kubernetes API, cloud control plane, release service | Deploy |
| Observability | Log, metrics, trace, or audit endpoints | Jobs authorized to emit telemetry |

Never apply one blanket rule across all groups. For instance, test jobs may need package mirrors without needing the cloud control plane; deploy jobs may need cloud APIs without needing public package registries if artifacts were built earlier.

### Collecting a Traffic Baseline

In a test environment, capture DNS queries, TCP/UDP connections, destinations, processes/containers, and timestamps. Correlate firewall/proxy logs with runner and build tool logs to separate essential connections from optional telemetry or unexpected endpoints. Baselines should cover both successful and failed builds, as some dependencies are only fetched on platform-specific branches or cache misses.

Do not automatically turn every previously observed destination into an allowlist entry. A malicious dependency can also generate traffic during baseline collection. Cross-check every hostname against official release sources, vendor documentation, package lockfiles, and concrete purposes before approving.

## 3. Applying Deny-by-Default and Per-Job Permissions

Egress policies should deny any undeclared connection by default. Open permissions per job or job group sharing the same trust level and networking needs.

| Job Type | Appropriate Network Permissions | Destinations Typically Unneeded |
|---|---|---|
| Pull request from fork | Controlled package mirror; minimal test services | Internal networks, metadata service, production APIs, write registries |
| Unmerged internal pull request | Similar to untrusted jobs; no sensitive secrets | Cloud control planes and management endpoints |
| Feature branch build/test | Source control, package mirror, needed test services | Production APIs, release registries |
| Scan/security analysis | Source, vulnerability DB/mirror, approved scanner service | Publish/deploy credentials and unneeded management networks |
| Release build | Dependency mirror, base image registry, candidate artifact store | Arbitrary endpoints and production runtime networks |
| Publish/sign | Artifact registry, signing service/KMS, audit endpoint | General public Internet |
| Deploy | Identity provider, specific cloud/cluster API, artifact store | Public package registries if no build occurs |

### Separating Jobs by Network Needs

When a workflow has steps with differing needs, split them into separate jobs and transfer verified artifacts through controlled channels. For example, a build job downloads dependencies within a restricted egress zone; a signing job reaches only the signing service; a deploy job reaches only cloud APIs and the artifact registry. Never let all steps share one runner holding full credentials and network access.

### Egress Policies Do Not Replace Permissions

Allowing connectivity to a cloud API does not mean the job may modify every resource. Cloud IAM, service accounts, and API authorization must still restrict actions. Conversely, a read-only IAM role does not prevent a process from sending source code or secrets to a public endpoint. Both network policies and identity/permission policies are needed.

## 4. Network Control Architecture for Runners

Egress can be enforced across multiple layers: subnet/VPC firewalls, security groups, Kubernetes NetworkPolicies, egress gateways, authenticated proxies, DNS policies, and host firewalls. Layers should reinforce one another so jobs cannot bypass controls merely by clearing proxy settings.

```mermaid
flowchart LR
    A[Job / container] --> B[Host or pod policy]
    B --> C{Destination allowed?}
    C -->|No| D[Drop and audit]
    C -->|Yes| E[Egress gateway / proxy]
    E --> F[TLS and hostname validation]
    F --> G[Allowlisted Registry / SaaS / API]
    E --> H[Private endpoint / internal service]
    H --> I[API authorization and audit]
```

Architectural options:

- **Dedicated runner subnet:** place runners in subnets lacking direct routes to sensitive networks; route solely through firewalls/egress gateways.
- **Mandatory proxy:** allow runners to connect only to the proxy; the proxy enforces hostname/port allowlists, TLS policies, and logging.
- **Egress gateway:** centralize routing and policies for multiple runners/pods; separate gateways by trust class.
- **Pod/container network policy:** restrict workload connections to DNS, registry mirrors, and needed services.
- **Private endpoints:** access registries, object storage, or cloud APIs over private networks where supported by the provider.
- **Host firewall:** an extra layer stopping processes from bypassing proxies or reaching metadata/local networks.

Do not place untrusted runners inside the same subnet or security group as controllers, databases, secret managers, and production clusters. If runners must access internal services, use dedicated endpoints, separate identities, and narrow routes.

## 5. Using Controlled Egress Proxies

Proxies centralize policy and hostname/destination auditing. Runners can be configured with `HTTP_PROXY`, `HTTPS_PROXY`, and `NO_PROXY` or tool-specific settings. However, proxy environment variables are merely application hints; processes can ignore them or open direct sockets if firewalls allow.

Example job-level environment variable configuration:

```yaml
jobs:
  dependency-build:
    runs-on: self-hosted
    env:
      HTTP_PROXY: http://egress-proxy.internal:3128
      HTTPS_PROXY: http://egress-proxy.internal:3128
      NO_PROXY: localhost,127.0.0.1,.svc,.cluster.local,registry.internal
    steps:
      - uses: actions/checkout@<FULL_COMMIT_SHA>
      - run: npm ci
      - run: npm test
```

This is a client configuration example; replace `<FULL_COMMIT_SHA>` with a verified commit. Subnet/host firewalls must still block direct egress and permit connections solely to the proxy and approved private endpoints. Inspect `NO_PROXY` carefully because an overly broad entry can let applications bypass the proxy for unintended domains or subnets.

### Authenticated Proxies and Policy Separation

- Use short-lived proxy credentials or workload identity; never embed passwords in URLs, workflows, or images.
- Authenticate runners/jobs with individual identities; avoid one org-wide proxy credential wherever possible.
- Separate policies for untrusted PRs, trusted builds, publishing, and deployment.
- Log destinations, job/run IDs, policy decisions, byte counts, and connection outcomes; avoid logging headers/bodies containing secrets.
- Block `CONNECT` to arbitrary ports; allow only needed ports such as HTTPS over managed proxy ports.
- Prevent runners from altering proxy configurations or CA trust stores in high-privilege jobs.

Proxies should not perform arbitrary TLS decryption without designs protecting private keys, sensitive data, and trust stores. If TLS inspection is used, manage internal CAs, restrict log access, and handle certificate pinning or incompatible apps per policy.

## 6. Designing Hostname and DNS Allowlists

Allowlists should specify exact required FQDNs or domains. Broad wildcards such as `*.com`, `*.cloudprovider.com`, or an entire SaaS domain can expose unrelated services. One hostname may serve multiple tenants or endpoints; identify the exact APIs used by the job.

Principles:

- Prefer specific hostnames per vendor documentation rather than entire top-level domains.
- Specify ports and protocols; never assume all ports on a host are allowed.
- Inspect CNAMEs, redirects, and auxiliary artifact download domains; add only verified destinations.
- Distinguish public endpoints, private endpoints, regional endpoints, and administrative endpoints.
- Limit wildcards; when unavoidable, document justification, scope, owner, and expiration date.
- Review DNS resolution and IP churn; do not rely on a single static IP when providers use CDNs or dynamic IPs.
- Block DNS resolvers outside managed resolvers; log anomalous queries.

### DNS Filtering and Limitations of IP Allowlists

A service may return varying IPs by region, CDN, or time. Static IP allowlists easily cause outages and can inadvertently expose co-hosted tenants sharing IPs. Domain-aware proxies or egress gateways capable of inspecting hostnames are generally more suitable for services with dynamic IPs.

DNS allowlists do not stop connections to known IPs if runners can bypass DNS and connect by IP directly. Pair DNS policies with firewalls/routes blocking unauthorized direct egress. Block arbitrary DNS-over-HTTPS or custom resolvers if policy requires DNS visibility; open only approved DoH endpoints when genuinely needed.

Never assume a successful DNS query implies a trustworthy TLS endpoint. Applications must still validate certificates, hostnames, and issuers per standard practice.

## 7. TLS Protection and Endpoint Verification

Egress allowlists dictate where connections may go; TLS verifies endpoint identity and protects data in transit. Both controls must work together.

- Enable certificate chain and hostname verification in every client.
- Never use `curl -k`, `--insecure`, `NODE_TLS_REJECT_UNAUTHORIZED=0`, or disable certificate checks as a temporary workaround.
- Manage internal CAs via runner images or controlled trust stores; never fetch CAs from arbitrary sources during jobs.
- Enforce TLS versions/cipher suites matching organizational baselines and service requirements.
- If mTLS is required, issue short-lived certificates solely to jobs needing them; never share private keys across trust domains.
- Monitor certificate expirations, rotations, and endpoint changes.
- Never log `Authorization` headers, cookies, tokens, or URLs containing credentials in proxy logs.

Certificate pinning tightens binding but incurs operational overhead during certificate/key rotations. Apply it only with pin-update workflows, backup keys, and failover testing. For most web services, standard TLS verification paired with managed trust stores and endpoint allowlists forms the required baseline.

## 8. Isolating Egress for Pull Requests and Untrusted Code

Pull requests from forks can contain arbitrary install scripts, tests, Dockerfiles, and build hooks. If runners have broad Internet access, that code can exfiltrate source, environments, or runner data. If runners have routes to internal networks, they can probe private services.

For jobs processing unreviewed source:

- Use ephemeral runners with no production credentials and no shared volumes/caches with release jobs.
- Block Internet egress by default; if dependencies are needed, open only controlled package mirrors.
- Block routes to internal VPCs, metadata services, control planes, and management subnets.
- Never supply shared proxy credentials granting access to every domain.
- Restrict DNS and permit only managed resolvers.
- Prevent PR jobs from writing to caches, registries, or artifact namespaces consumed by trusted releases.
- If tests need external services, use mocks, sandboxes, or dedicated test endpoints with dummy data.

Some jobs need public registries to install dependencies. Internal mirrors/proxies can fetch pinned and scanned dependencies; PR jobs get read-only mirror access and cannot publish or modify trusted caches. If network needs cannot be fully scoped, consider running tests offline or requiring review before granting exceptions.

### Prevent Untrusted Jobs from Altering Policies

Never pull allowlists from a file inside a pull request and immediately apply them to that job. Submitters could add arbitrary hostnames to the list. Egress policies must originate from administrative configs or protected repositories/paths, undergo independent review, and be enforced at the network layer outside the runner.

## 9. Controlling Package and Container Registry Access

Package and container registries are typically the most frequently needed build destinations. Internal mirrors/proxies help govern sources, caches, and traffic.

### Package Registries

- Lock versions via lockfiles and use reproducible install modes.
- Configure scopes/namespaces so internal packages are fetched strictly from the right registry.
- Use read-only tokens for dependency-install jobs; separate publish tokens from build/test.
- Scope package registry credentials by project/package and lifetime.
- Verify integrity/checksums/signatures where supported by the ecosystem.
- Record package name, version, registry, and digest in SBOMs or build metadata.
- Do not give dependency scripts broad network privileges unnecessarily; install dependencies in jobs without sensitive secrets.

### Container Registries

- Use full registry paths and image digests rather than mutable tags.
- Permit pulls strictly from approved registries/base image mirrors.
- Separate pull and push credentials; build jobs do not need permissions to delete or overwrite release images.
- Grant push permissions solely to release jobs after passing gates.
- Restrict registry egress by repository/namespace if supported by the proxy.
- Verify signatures/provenance and digests prior to promotion/deployment.

### Disallow Arbitrary Downloads During Builds

Avoid `curl URL | sh`, `wget latest`, or packages installed from unpinned Git branches. If downloading binaries is necessary, use fixed URLs/versions, verify checksums/signatures, and mirror sources internally. TLS does not replace content verification.

## 10. Restricting Cloud Metadata and Control Plane Access

Runners in the cloud may execute on VMs, nodes, or pods exposing a metadata service. If untrusted jobs reach the metadata endpoint, they can retrieve instance details or node credentials depending on configuration. Likewise, routes to the Kubernetes API, databases, secret managers, or VPC management create lateral movement paths.

Mitigations:

- Block metadata endpoints from jobs that do not need them; apply firewalls/host policies and cloud metadata hardening baselines.
- Prefer workload identity/OIDC with narrow audiences and trust policies over broad instance-attached credentials.
- When metadata services are needed, allow only trusted jobs, narrow credential scopes, and enable cloud-provider metadata protections.
- Block management subnets, control planes, databases, and production networks from test runners.
- Use specific private endpoints for needed services rather than opening the entire VPC.
- Scope Kubernetes API permissions by cluster, namespace, verb, and service account.
- Never allow untrusted jobs to reach the Docker daemon or host control sockets from runners.

Metadata addresses and protection mechanisms vary across cloud providers, OSes, and network modes. Verify exact endpoints in your environment; never rely on one generic rule across platforms.

## 11. Controlling Egress in Containers and Kubernetes

Containers do not automatically create secure egress boundaries. Containers commonly use host network namespaces/bridges and inherit node routes, DNS, and firewalls. If a runner exposes the Docker socket, jobs can launch other containers or alter network modes.

### Principles for Container Builds

- Use restricted network modes; enable networking only during dependency-fetch steps.
- Separate build stages that download dependencies from stages executing tests/untrusted code whenever possible.
- Use BuildKit secret mounts for required credentials; never bake tokens into image layers.
- Restrict `--network=host`, privileged containers, and host socket mounts.
- Pin base images by digest and verify registry sources.
- Block containers from reaching metadata services, host networks, and out-of-policy internal subnets.
- Separate build/test networks from publish/deploy networks.

### Kubernetes NetworkPolicy

Kubernetes `NetworkPolicy` can enforce default-deny egress for runner pods and explicitly open required flows. Enforcement depends on the CNI plugin; policies have no effect if the CNI does not support `NetworkPolicy`.

Example policy enforcing default-deny egress for pods labeled `ci-job: untrusted`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: untrusted-ci-default-deny-egress
  namespace: ci-runners
spec:
  podSelector:
    matchLabels:
      ci-job: untrusted
  policyTypes:
    - Egress
  egress: []
```

To allow jobs to reach DNS or registries, create separate rules with explicit selectors and ports. For instance, DNS toward CoreDNS pods requires matching the cluster's namespace/pod labels:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: untrusted-ci-allow-dns
  namespace: ci-runners
spec:
  podSelector:
    matchLabels:
      ci-job: untrusted
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
```

CoreDNS labels and DNS service layouts vary by cluster; verify actual selectors. Standard `NetworkPolicy` does not provide universal FQDN allowlisting across all CNIs. To allow Internet hostnames, use an egress gateway/proxy or the chosen CNI's FQDN policy features. Never substitute a rule covering the entire Internet CIDR.

### Docker and BuildKit

BuildKit supports per-step network settings in certain modes. Steps needing no network can use `--network=none` or corresponding Dockerfile options; dependency-fetch steps use a restricted network. Verify builder version and exact semantics. Disabling networking in one step does not protect other steps if the container still holds broad routes.

## 12. GitHub-Hosted, Self-Hosted, and VPC Runners

Egress control capabilities depend on runner type:

| Runner Type | Characteristics | Control Strategy |
|---|---|---|
| GitHub-hosted standard | Platform-managed infrastructure; outbound IPs may vary across published regions/ranges | Use runners/network options with static IPs or private networking when allowlists are required; never assume fixed IPs |
| Larger runners with static IPs | Can provide stable outbound ranges depending on configuration/plan | Pair destination allowlists with job permissions; track platform IP updates |
| Self-hosted in VPC | Organization controls subnets, routes, firewalls, and proxies | Partition subnets/pools by trust class, default deny, and use ephemeral runners |
| Kubernetes runners | Pods can carry individual egress policies | NetworkPolicy/CNI egress gateways, separate service accounts, and node isolation |
| Long-lived machine runners | Caches, processes, and credentials may persist between jobs | Separate users/workspaces, clean up, and rebuild hosts; avoid untrusted jobs |

Standard GitHub-hosted runners do not provide a per-job custom firewall inside workflow YAML. If strict egress allowlists are required, select an appropriate runner model or networking feature, or move builds into organization-managed infrastructure. With self-hosted runners, take responsibility for OS patching, agent protection, job isolation, and destroying machines after sensitive runs.

## 13. Preventing Policy Bypass via Alternate Protocols and Network Paths

A policy allowing only HTTPS through a proxy can be bypassed if runners can still connect directly over IPv6, UDP, alternate ports, or arbitrary resolvers.

Check bypass paths:

- IPv4 and IPv6: firewalls must cover both stacks if runners enable IPv6.
- DNS: block non-approved resolvers; evaluate DNS-over-HTTPS/DoT controls.
- Proxy bypass: block direct egress at the network layer rather than merely setting `HTTP_PROXY`.
- Alternate ports: constrain TCP/UDP ports; never open all outbound simply because one service uses a custom port.
- Redirects/CDNs: verify secondary hostnames and artifact download endpoints behind redirects.
- Tunneling: detect unauthorized SSH tunnels, VPNs, SOCKS proxies, WebSockets, or QUIC.
- Metadata/local endpoints: block link-local addresses, loopback/host gateways, and internal subnets per topology.
- Container network modes: prohibit untrusted jobs from using host networking or privileged containers.
- User-defined resolvers: govern resolver configs, proxy settings, and application configurations.

Do not indiscriminately block all UDP or QUIC if a legitimate dependency requires them; validate the requirement, assess risk, and grant scoped approval. The objective is an explicit policy, not an unexamined default port list.

## 14. Managing Exceptions and Dependency Changes

A new dependency may require a hostname or port absent from the allowlist. Never widen egress directly on production runners merely to unblock a build.

Exception process:

1. Requester specifies job, package/service, hostname, port, protocol, and business justification.
2. Verify official origin, owner, TLS certificates, registry/release, and exchanged data.
3. Check whether an internal mirror or private endpoint can be used instead.
4. Assess trust class, present secrets, and impact if the endpoint is compromised.
5. Create a rule scoped to the job/subnet/proxy policy with an owner and expiration.
6. Test both permitted connections and out-of-scope rejections; log policy decisions.
7. Review exceptions when dependencies are retired, hostnames change, or expirations arrive.

Never allow an entire domain because one package uses a single subdomain. Never keep permanent exceptions once dependencies move to mirrors or alternate endpoints.

## 15. Testing Egress Policies

Testing must demonstrate that valid destinations succeed and invalid destinations are blocked. Run tests on runners sharing the exact type, subnet, and network policies of the live environment.

| Scenario | Expected Result |
|---|---|
| Pull package from allowlisted mirror | Succeeds via proxy/private endpoint |
| Access unapproved registry | Blocked and audited |
| Direct connection bypassing proxy | Denied by firewall/network policy |
| DNS to out-of-policy resolver | Blocked or alerted per policy |
| Connection to metadata service from PR job | Blocked |
| Access to production subnet from test runner | Blocked |
| IPv6 to Internet when only IPv4 allowed | Blocked if IPv6 is excluded from policy |
| Redirect to hostname outside allowlist | Blocked until target is verified and approved |
| New dependency requires new endpoint | Build fails clearly; exception opened via review |
| Egress proxy unavailable | Job fails or retries within limits; never fails open to direct egress |
| Container uses host network | Prohibited by runner policy for untrusted jobs |
| Deploy job reaches permitted API | Succeeds with narrowly scoped identity/role |
| Test job attempts calling production API | Blocked at network and/or API authorization |

### Testing Beyond Ping

`ping` tests ICMP, not HTTPS/proxy/DNS enforcement. Issue real requests to test endpoints and verify TLS hostnames, ports, proxy logs, and firewall deny logs. Use organization-controlled canary endpoints to confirm data cannot leave the runner. Never transmit real secrets in tests; use dummy markers and confirm they never leave the runner.

## 16. Logging, Monitoring, and Incident Response

Egress logs should tie network traffic back to jobs and identities. Record:

- Runner ID, pod/VM, repository, workflow run ID, job ID, and trust class.
- Process/container identity where supported by observability tooling.
- Destination hostname/IP, port, protocol, DNS answer, and proxy route.
- Matched policy rule, allow/deny decision, timestamp, and byte count.
- TLS handshake/certificate outcomes and connection errors.
- Allowlist change timestamps, approver, and justification.
- Related dependency/tool version or build step where identifiable.

Never log request/response bodies, `Authorization` headers, cookies, secrets, or URLs containing tokens. Logs require appropriate retention and access controls because hostnames/paths can reveal internal details.

### Anomaly Indicators

- PR jobs connecting to newly seen domains or IPs unrelated to dependencies.
- Outbound traffic spikes or large data transfers outside dependency-download phases.
- Connections to metadata services, management subnets, databases, or production endpoints from test runners.
- DNS queries to newly registered domains or domains with randomized patterns/unusual subdomains.
- Build processes opening numerous direct connections rather than using the proxy.
- Runners reaching endpoints absent from inventories or policies.
- Jobs attempting to alter resolvers, proxies, firewalls, or network namespaces.

### Response

1. Quarantine the runner/pod and block suspicious destinations or routes.
2. Halt jobs that may continue exfiltrating data; preserve logs and investigative metadata.
3. Identify source revision, workflow, dependencies, processes, and present credentials.
4. Revoke/rotate tokens, secrets, or sessions that may have been accessed.
5. Inspect outbound data, artifacts, caches, and internal resources potentially touched.
6. Destroy affected runners/volumes and rebuild from clean images.
7. Update allowlists, tests, and alerts; reopen only after verifying legitimate flows.

Never simply add a destination to the allowlist to make a build green again without verifying root cause. A new connection can indicate a compromised dependency or altered build script behavior.

## 17. Operational Metrics

Track both effectiveness and control coverage:

- Percentage of jobs running with default-deny egress.
- Percentage of destinations with an explicit owner, justification, and policy rule.
- Denied connection counts by repository, workflow, job, and trust class.
- Number of untrusted jobs holding routes to internal networks or broad Internet.
- Percentage of packages fetched via controlled mirrors.
- Count of active egress exceptions and expired exceptions.
- Percentage of runners using mandatory proxies/gateways and rate of blocked direct egress.
- Count of detected accesses to metadata services or sensitive subnets.
- Time to detect, quarantine runners, and revoke credentials post-incident.
- Percentage of workflows with allow/deny testing for destinations and protocols.

Do not optimize by driving down deny counts if doing so means widening allowlists. A deny event can signal a missing legitimate endpoint in policy, or an attack signal; analyze by job, source, and destination.

## 18. Common Misconfigurations

| Mistake | Consequence | Remediation |
|---|---|---|
| Allowing outbound `0.0.0.0/0` and `::/0` | Any process can connect to the Internet | Default deny, proxy/gateway, and per-job allowlists |
| Configuring only `HTTP_PROXY` | Processes can bypass via direct sockets | Block direct egress at firewalls/network policies |
| Using overly broad domain wildcards | Opens unrelated services | Allowlist specific FQDNs, ports, and owners |
| Allowlisting static IPs for CDNs | Builds break or accidentally expose co-hosted services | Domain-aware proxies/egress gateways and managed DNS |
| Granting PRs VPC access | Untrusted code can probe internal services | Isolated runners/subnets; block routes and metadata |
| Using org-wide proxy credentials | One compromised job wields broad privileges | Short-lived credentials with isolated identity/job scope |
| Disabling TLS verification | Data or credentials may hit spoofed endpoints | Manage CAs and verify certificates/hostnames |
| Using `curl | sh` | Executes mutable remote content from URLs | Pin versions, download, and verify checksums/signatures |
| Sharing one network policy across all jobs | Test jobs inherit deploy privileges or vice versa | Separate runners/pools/policies by trust class |
| Giving containers `host` network/privileged | Containers can bypass network/host boundaries | Prohibit for untrusted jobs and limit capabilities |
| Failing to log egress | Difficult to investigate exfiltration or rogue endpoints | Proxy/firewall/DNS telemetry bound to run/job IDs |
| Granting non-expiring exceptions | Allowlists bloat over time | Owner, justification, expiration, and periodic reviews |

## 19. Checklist Before Opening Connections

- [ ] Jobs and steps needing connectivity are identified.
- [ ] Destinations specify hostname/FQDN, port, protocol, owner, and justification.
- [ ] Only needed destinations are opened; other connections are denied by default.
- [ ] Untrusted runners are isolated from VPCs, metadata services, and production networks.
- [ ] Proxies/gateways are mandatory egress paths; direct egress is blocked.
- [ ] DNS resolvers are managed and wildcards/redirects are governed.
- [ ] TLS certificates and hostnames are verified; TLS checks are never disabled.
- [ ] Packages are pinned and fetched from approved registries/mirrors.
- [ ] Pull and push tokens are separated; credentials are short-lived and narrowly scoped.
- [ ] Container/pod network policies and host policies are tested in practice.
- [ ] Tests cover allowed destinations, blocked destinations, IPv4/IPv6, and proxy bypass.
- [ ] Egress logs correlate with runners, repositories, workflows, and jobs.
- [ ] Exceptions specify owner, justification, scope, and expiration date.
- [ ] Runbooks exist to isolate runners, revoke credentials, and purge affected caches/artifacts.

## 20. Self-Assessment Questions

1. Exactly which hostnames, ports, and protocols does each job in the pipeline need to reach?
2. Can pull request jobs connect to the broad Internet, metadata services, or internal networks?
3. If a process ignores `HTTP_PROXY`, which firewall layer blocks the direct connection?
4. Do allowlists rely on dynamic CDN IPs or overly broad wildcards?
5. What bypass paths could DNS, IPv6, redirects, DoH, or alternate ports create?
6. Are packages and container images fetched from verified registries/mirrors?
7. Does the job actually need cloud APIs, or only artifacts built in an earlier job?
8. Are container/Kubernetes network policies actually enforced by the CNI?
9. Can logs correlate an anomalous outbound connection with a process, job, and source revision?
10. Upon detecting exfiltration, how quickly can the organization quarantine the runner and revoke credentials?

Controlling outbound connections according to build needs ensures each job has only the network paths required to finish its task. When policies are enforced at the network layer outside processes, partitioned by trust domain, paired with TLS verification, and audited per job, pipelines sharply reduce the chance of fetching unverified code, exfiltrating data, or pivoting from runners into internal assets.
