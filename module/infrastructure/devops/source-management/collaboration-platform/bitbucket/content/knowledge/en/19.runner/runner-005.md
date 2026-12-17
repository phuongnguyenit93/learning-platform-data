# Configuring Networking, Proxies, and Access to Internal Resources

> **Module:** `COLLABORATION_BITBUCKET` — collaborating on Bitbucket through workspaces, Git repositories, permissions, branches, pull requests, code reviews; applying merge checks, Bitbucket Pipelines, webhooks, runners, and security to govern code changes and team releases.  
> **Chapter:** Runner  
> **Scope:** **Bitbucket Cloud self-hosted Pipelines runners**, especially Linux Docker and Linux Shell, Windows, and macOS variants. Do not apply mechanically to Bitbucket Data Center. All hostnames, subnets, repositories, certificates, and test commands are **illustrative**; never modify production firewalls, Docker daemons, or proxies without approval.

## Learning Objectives

After completing this lesson, you will be able to:

1. Explain connectivity flows among **Bitbucket Cloud**, runner host, runner agent, build container, service container, pipe, and internal resources.
2. Distinguish **Offline/unscheduled runner** failures from failures where **the container already started but cannot reach an internal API, database, artifact registry, or Git server**.
3. List outbound connectivity groups to verify: Bitbucket/Pipelines, image registries, dependency repositories, secrets/deployment services, and private endpoints.
4. Configure `HTTP_PROXY`, `HTTPS_PROXY`, and `NO_PROXY` at the proper scope; understand the limitation that **proxy authentication is not supported** in Atlassian's Linux Docker runner configuration.
5. Differentiate proxies for the **runner container**, **host Docker daemon**, **build container**, **Docker service/DinD**, and **pipes**.
6. Inspect DNS, IP routing, firewalls/ACLs, VPNs, proxies, TLS certificate chains, and HTTP responses from **the exact failing execution context**.
7. Write `bitbucket-pipelines.yml` using `runs-on` with matching labels to test connectivity on a real runner.
8. Identify Docker bridge subnet conflicts and principles for changing IP ranges under controlled change management.
9. Design internal resource access using **least privilege**, never treating a self-hosted runner as safe for arbitrary branches/PRs.
10. Document redacted network evidence, build diagnostic runbooks, and practice in a lab without affecting production.

## 1. Why Use a Self-Hosted Runner to Access Internal Resources?

A self-hosted runner lets Bitbucket Pipelines execute jobs **on infrastructure managed by the organization**, rather than exclusively in Atlassian-hosted execution environments. Examples:

- Integration test steps needing to call `https://api.staging.corp.example`, reachable only via VPN/LAN.
- Builds needing to download dependencies from `https://packages.corp.example`.
- Staging deployments needing to reach the Kubernetes API or authorized hosts.
- Security scans needing internal data without exposing public endpoints.
- Jobs requiring specialized tools or server environments controlled by the organization.

**Network reachability does not automatically come along with runner registration.** A runner host having an internal route **does not guarantee** the build container receives the corresponding DNS, routing, trust store, and authorization.

### Two Independent Network Paths

```mermaid
flowchart LR
    BB["Bitbucket Cloud\nPipelines/API/Git"] <-->|"Outbound HTTPS / proxy"| H["Runner host / agent"]
    H -->|"Docker runtime"| C["Build container"]
    H -->|"Docker service"| D["Docker-in-Docker"]
    C -->|"LAN / VPN / proxy / firewall"| I["Internal API / DB / registry"]
    D -->|"Registry pull/push"| R["Image registry"]
    C -->|"External dependencies"| E["Package mirrors / services"]
```

Real systems involve multiple egress paths and gateways. A simple mental model:

- **Control plane:** the runner agent contacts Bitbucket Cloud to register, pick up jobs, and report status.
- **Execution/data plane:** the job pulls source, images, dependencies, calls internal endpoints, and writes artifacts.
- **Destination services:** APIs/DBs/registries enforce network ACLs, TLS, service accounts/roles, and business authorization.

A healthy control plane only indicates the runner can reach Bitbucket; **it does not confirm the data plane to internal APIs works**.

## 2. Selecting a Runner and Understanding Where Scripts Execute

Bitbucket Cloud supports **repository** and **workspace** runner scopes. A repository runner serves only its configured repository; a workspace runner can serve multiple repos in the same workspace per permissions and labels.

| Runner type | Where scripts run | Networking configs to watch | Security characteristics |
| --- | --- | --- | --- |
| **Linux Docker (x64)** | Build container orchestrated by Docker runtime | Host, runner container, Docker daemon, build/service/pipe networking | Container isolation, yet requires host Docker access control |
| **Linux Docker ARM64** | Docker container on ARM64 host | Similar to Linux Docker, mind image architecture | Must select ARM-compatible images |
| **Linux Shell** | Shell directly on host | Host DNS, proxy, routes, user/service environment | Scripts inherit host OS user privileges |
| **Windows Shell** | PowerShell on Windows host | WinHTTP/WinINET/Git/JVM per-client proxy, Windows firewall | Credential store and service account permissions |
| **macOS Shell** | Shell on macOS host | Host and process environment network/proxy | Requires runner host, keychain, and OS privilege policy |

Atlassian's **Configure a runner to use a proxy** guide applies directly only to **Linux Docker runners**. On **shell runners**, proxies must be configured on the **host and runner process**. Never copy `docker container run -e ...` commands verbatim to “configure” Windows or Linux Shell.

### 2.1. Runner Does Not Equal Build Container

When testing:

```text
Host OS:
  DNS api.staging.corp.example -> OK
Runner container:
  curl https://api.staging.corp.example -> OK
Build container:
  curl https://api.staging.corp.example -> FAIL
Docker service/DinD:
  docker pull registry.corp.example/... -> FAIL
```

This is a **plausible sequence of observations**, not a guaranteed template outcome. An **Online** runner and healthy host access do not rule out failures isolated inside the build container or Docker service.

### 2.2. Labels and Scheduler

Every step using `runs-on` must match **all labels** of at least one runner authorized to receive the job.

| Type | Common platform labels |
| --- | --- |
| Linux Docker | `self.hosted`, `linux` |
| Linux Shell | `self.hosted`, `linux.shell` |
| Windows | `self.hosted`, `windows` |
| macOS | `self.hosted`, `macos` |
| Linux Docker ARM64 | `self.hosted`, `linux.arm64` |

Custom labels such as `corp.network` can target pools with LAN/VPN reachability. **Labels only assist runner selection; they are neither network ACLs nor firewall substitutes.**

Linux Docker example:

```yaml
pipelines:
  custom:
    internal-network-check:
      - step:
          name: Check private service from build container
          runs-on:
            - self.hosted
            - linux
            - corp.network
          script:
            - ./scripts/check-internal-network.sh
```

In this example, `scripts/check-internal-network.sh` is a project file that **must be created, reviewed, and marked executable**. The runner must genuinely carry custom label `corp.network`; otherwise the step will queue or fail per scheduler state.

### 2.3. Check Runner Status Before Debugging Job Networking

Bitbucket Cloud: **Repository settings → Pipelines → Runners**, or **Workspace settings → Pipelines → Workspace runners**.

| Status | Meaning |
| --- | --- |
| **Unregistered** | Runner created but never successfully registered/started |
| **Online** | Runner agent is active and ready to accept jobs |
| **Offline** | Runner is stopped, disconnected, or inactive |
| **Disabled** | Disabled; scheduler does not assign steps |
| **Unhealthy** | Runner needs intervention (depending on UI/runner type) |

If no Online runner matches the labels, **do not rush to tweak build container internal DNS** because the build may never have started. Start with runner status, labels, runner logs, and scheduler.

## 3. Build a Connectivity Matrix Before Changing Firewalls or Proxies

A sound connectivity diagram specifies **source**, **destination**, **port**, **owner**, **authentication**, and **environment**.

| Source | Illustrative destination | Common direction/port | What to check |
| --- | --- | --- | --- |
| Runner agent/host | `bitbucket.org` and Atlassian endpoints | Outbound HTTPS/TCP 443, per endpoint | DNS, egress firewall, TLS, proxy |
| Runner host/Docker daemon | Atlassian image registries | Outbound HTTPS/TCP 443 | Docker pull, daemon proxy, certificates |
| Build container | Bitbucket clone/API | Outbound HTTPS/TCP 443 or SSH/TCP 22 if SSH used | Git proxy/credentials/CA |
| Build container | `api.staging.corp.example` | Internal HTTPS/TCP 443 | Split DNS, route/VPN, network policy |
| Build container | `db-test.corp.example` | Example TCP/5432 | ACL, user, TLS, DB permissions |
| Build container | `packages.corp.example` | HTTPS/TCP 443 | Proxy/NO_PROXY, CA, authentication |
| Docker service/DinD | `registry.corp.example` | HTTPS/TCP 443 | DinD DNS, registry CA, auth |
| Windows/Linux Shell process | Internal API | Per application | Host network and service user identity |

**Not all services require opening inbound ports from the Internet to the runner.** In the runner model that reaches out to Bitbucket, check **outbound connections from the execution host** first; if deployments involve separate webhooks/callbacks or reverse proxies, those carry separate requirements evaluated independently.

### 3.1. Allowlists Are Not Forever-Static IP Tables

Atlassian directs admins to monitor **[IP ranges](https://ip-ranges.atlassian.com/)** and **[IP addresses for runners behind corporate firewalls](https://support.atlassian.com/bitbucket-cloud/docs/ip-addresses-for-runners-behind-corporate-firewalls/)**. IPs/domains can change; DNS and official documentation must be reviewed periodically.

Do not copy an IP list from an old blog post and punch wide firewall holes. Identify:

1. Who is the real source (runner host / build container / Atlassian infrastructure)?
2. Which flow type needs allowlisting (host outbound to Cloud, or server inbound if required)?
3. Which destination domains and image registry domains are needed?
4. Does the corporate proxy perform DNS, TLS inspection, or access policy enforcement?
5. Is there a process to monitor and update allowlists alongside Atlassian announcements?

**Do not confuse** cloud-hosted Pipelines IP ranges with the **egress source IP of a self-hosted runner**, which is normally determined by your corporate network's NAT/proxy when reaching internal services.

### 3.2. Image Registry Dependencies

A Linux Docker runner may need to pull runner images, pause/auth-proxy/clone helper images, and build images. Atlassian lists related registry domains such as `docker-public.packages.atlassian.com`, `docker-hub.packages.atlassian.com`, and `k8s-docker.packages.atlassian.com` (per runtime/configuration).

Never hardcode a list assuming it is permanent; inspect the domains **that actually appear in logs** alongside **[Artifactory domains to allow](https://support.atlassian.com/bitbucket-cloud/kb/artifactory-domains-to-allow-when-running-self-hosted-runners-under-a-firewall/)**.

## 4. Configuring Proxies for Linux Docker Runners

When a runner host in a corporate network only permits egress via an HTTP forward proxy, separate the **agent's proxy** from the proxies of other processes.

Per [Configure a runner to use a proxy](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-runner-to-use-a-proxy/), the runner container can accept `HTTP_PROXY` and `HTTPS_PROXY` via `docker container run`. Since the agent contacts Bitbucket over HTTPS, **at least `HTTPS_PROXY` is required** in HTTPS-proxy-enforced networks.

### 4.1. Illustrative Additions to Bitbucket's Generated Runner Command

```bash
# THESE ARE ADDITIONAL OPTIONS, NOT A COMPLETE RUNNER COMMAND.
# Insert into the docker container run generated by Bitbucket for your runner.
-e HTTP_PROXY="http://proxy.corp.example:3128" \
-e HTTPS_PROXY="http://proxy.corp.example:3128" \
-e NO_PROXY="localhost,127.0.0.1,.corp.example"
```

**Do not run those three `-e` lines by themselves.** The complete startup command requires registration variables, container name, volumes, and image per the official UI. Bitbucket's generated command may contain **OAuth runner credentials**, which must stay confidential. Never paste the full registration command into PRs, chats, or public docs.

**Note on proxy URLs:** `HTTPS_PROXY=http://proxy...` is standard for an HTTP forward proxy using the **CONNECT** method to tunnel TLS to the destination; starting the proxy URL with `http://` does not mean application traffic to `https://bitbucket.org` is unencrypted. Exact rules depend on proxy infrastructure.

### 4.2. Proxies Requiring Authentication

The **Linux Docker runner** proxy documentation explicitly states: **“Proxies requiring authentication are not supported.”** Therefore:

- Do not assume the runner agent supports Basic/NTLM/Kerberos proxy auth simply via `http://user:password@proxy`.
- Never hardcode user/password in `docker run -e`: arguments can leak through process lists, shell history, and Docker inspect.
- When the network mandates authenticated proxies, work with network admins to build an **approved egress path**—such as an upstream proxy permitting the runner's identity via a dedicated ACL—rather than disabling authentication unilaterally.
- Distinguish whether an **HTTP client inside the build** supports proxy auth versus the **Atlassian-managed runner agent**; capability in one tool does not guarantee support in the other.

### 4.3. Keep Runner OAuth Credentials Out of Logs

Parameters `ACCOUNT_UUID`, `REPOSITORY_UUID`, `RUNNER_UUID`, `OAUTH_CLIENT_ID`, and `OAUTH_CLIENT_SECRET` are issued during registration. In particular, `OAUTH_CLIENT_SECRET` is a secret connecting the runner—never include it in Markdown files, artifacts, CI logs, screenshots, or widely shared debug commands.

If exposed, execute the **revoke/recreate/rotate runner credentials** procedure per Bitbucket guidelines and the security team; removing text from docs does not erase already distributed copies.

## 5. Multi-Layer Proxies: Why Is the Runner Online Yet Jobs Cannot Reach the Internet?

### 5.1. Five Contexts to Distinguish

| Context | Who uses the network? | Typical configuration | Common confusion |
| --- | --- | --- | --- |
| **Host OS** | Docker daemon, host Git/apt | Systemd/Docker daemon proxy, host DNS/CA | Host `curl` succeeds, build fails |
| **Runner container/agent** | Agent contacting Bitbucket | `HTTP_PROXY`/`HTTPS_PROXY` at runner start | Runner Online, jobs still lack proxy |
| **Build container** | `script`/`git`/npm/Maven/Gradle | Workspace/repo/deployment variables or image/env | `npm ci` fails while agent stays Online |
| **Service containers/pipe** | PostgreSQL/Redis/DinD, pipes | Service config/client variables per support | App step works, Docker pull or pipe fails |
| **Remote destination** | Registry/internal API/DB | ACL, trust store, listener, authentication | Gets HTTP 403/401 despite working route |

### 5.2. Runner-Start Proxy Does Not Automatically Propagate to Builds

Atlassian highlights a clear limitation: `HTTP_PROXY` and `HTTPS_PROXY` set **when starting the runner container do not automatically propagate** into build containers or pipes/other service containers. Therefore:

```text
Runner:
  HTTPS_PROXY=http://proxy.corp.example:3128
  --> agent reaches Bitbucket successfully

Build:
  HTTPS_PROXY absent
  --> curl/npx/npm/maven fetching public dependencies may fail
```

If builds require a proxy, configure **appropriately scoped pipeline variables** (workspace/repository/deployment) or supported client configurations.

- Only use workspace proxy variables if every repo genuinely uses the same egress path.
- For repos needing internal/private access, repository variables avoid affecting other repos.
- For deployment secrets, apply matching environments; **never store password-containing proxy URLs** as non-secured variables.
- `NO_PROXY` affects only clients **that support this convention**; check actual behavior of cURL/Git/Java/npm/Docker.

### 5.3. Docker Service Has Special Inheritance Behavior

Atlassian notes that the Docker service may inherit the runner's proxy by default, though proxy variables at workspace/repository/service levels **can override** that setting. A custom Docker service/DinD also maintains its own environment.

This does not contradict the rule that proxies **do not propagate automatically to all build containers and pipes**. When a Docker image pull fails, identify **who performs the pull**: host Docker daemon, Docker service, or build script. Tweaking `HTTPS_PROXY` only on the runner agent without diagnosing the actual pull path usually falls short.

### 5.4. Host Docker Daemon Does Not Use Build Proxy Settings

The Docker daemon has its own network stack and process environment. If the runner host cannot pull runner/helper images, inspect Docker Engine proxy configuration per official Docker documentation.

Lab host diagnostic example (no credentials printed):

```bash
docker version
docker info
docker image ls

# Test only when the registry/domain is allowed by network admins.
# RUNNER_IMAGE is the EXACT image:tag from Bitbucket's generated install command.
test -n "$RUNNER_IMAGE" || { echo "RUNNER_IMAGE is not configured" >&2; exit 1; }
docker pull "$RUNNER_IMAGE"
```

**Do not guess a `latest` tag or `RUNNER_IMAGE` value.** In practice, take the exact image:tag from Bitbucket's runner setup command and put it into the variable beforehand; never copy runner registration credentials into diagnostic commands. If image pulls fail, read the exact hostname in the error and check **Docker daemon** DNS/firewall/proxy/TLS rather than blaming Bitbucket Pipelines YAML.

## 6. `NO_PROXY` and Direct Paths to Internal Resources

Many organizations route Internet traffic through a proxy while **internal services** must go directly over LAN/VPN. Common HTTP clients honor `NO_PROXY` or `no_proxy` to bypass proxies for specified hosts/domains.

```text
HTTP_PROXY=http://proxy.corp.example:3128
HTTPS_PROXY=http://proxy.corp.example:3128
NO_PROXY=localhost,127.0.0.1,api.staging.corp.example,.corp.example
```

**This reflects common client convention**, not a guarantee that every tool and runner runtime parses `.corp.example`, wildcards, ports, or CIDRs uniformly.

### 6.1. Designing `NO_PROXY` Safely

1. Prefer explicit hostnames/FQDNs such as `api.staging.corp.example` rather than opening broad domain bypasses.
2. When using domain suffixes, verify exact behavior in the cURL, Git, JVM, and Docker Engine versions in use.
3. Never assume all clients support CIDR blocks or `*` wildcards identically.
4. Never add `bitbucket.org` to `NO_PROXY` if outbound access to Bitbucket **must** pass through the proxy.
5. Never add `localhost` thinking it refers to the runner host; inside a container it usually means **that container itself**.
6. Never treat `NO_PROXY` as a firewall rule: even when a client bypasses the proxy, routes and ACLs must still allow traffic.
7. Apply change control whenever proxies or internal domain names change.

### 6.2. Comparing Proxied vs. Direct with cURL

Test only against authorized lab endpoints:

```bash
# Check DNS first
getent hosts api.staging.corp.example || true

# Try via environment proxy (if present)
curl --silent --show-error --head --max-time 10 \
  https://api.staging.corp.example/health

# Try bypassing proxy for the specific lab host to isolate
curl --silent --show-error --head --noproxy api.staging.corp.example \
  --max-time 10 https://api.staging.corp.example/health
```

Use `--head` only when the endpoint supports **HEAD**. An endpoint returning HTTP 405 may still serve GET normally; in that case use a safe, lightweight GET avoiding side effects.

**Never** print sensitive health API response bodies indiscriminately. In debug logs, record only DNS resolution, approved IP reports, HTTP status codes, timings, and redacted TLS/network errors.

## 7. Inspecting DNS, Routes, TCP, and HTTP by Exact Network Layer

A “cannot connect” error spans at least four distinct layers:

1. **DNS:** does the hostname resolve to an approved address?
2. **Route/TCP:** is there a path over VPN/LAN and an ACL allowing the target port?
3. **TLS:** does the HTTPS handshake verify the certificate chain and hostname?
4. **Application:** do you receive HTTP 200/401/403/404 or a business error?

Test **from the bottom layer upward**, and run checks from **the exact failing context**.

### 7.1. Diagnostic Matrix by Execution Context

| Test location | Command or tool | Meaning |
| --- | --- | --- |
| Linux runner host | `getent hosts`, `ip route`, `curl` | Host network baseline |
| Runner container | `docker exec`, tools present in image | Agent networking, not identical to build |
| Build container | Commands inside Pipelines step `script` | Critical evidence for the failing job |
| Docker service/DinD | Docker client/service logs | Registry pull/push capability from service |
| Windows runner | `Resolve-DnsName`, `Test-NetConnection`, `Invoke-WebRequest` | Networking under Windows service account/process |
| Internal API/DB | Access/firewall/application logs | Did the server receive the request; what auth error occurred? |

Never dismiss an issue by running `curl` on a developer's laptop and claiming “runner networking is fine.” A developer laptop may use a different VPN, different DNS, and different network permissions.

### 7.2. DNS in a Linux Build Container

Lab example:

```bash
# If the image has getent or nslookup
getent hosts api.staging.corp.example || true
nslookup api.staging.corp.example || true

# Inspect internal routes where ip command exists (not every image includes it)
ip route || true
```

`|| true` in **diagnostic steps** lets you collect additional output even when one utility is missing; never use this pattern in **mandatory CI validation steps** because it masks real failures.

Scenarios:

- `NXDOMAIN`: hostname absent from the container's DNS view, or wrong domain used.
- `SERVFAIL` / `timeout`: DNS resolver unreachable or server unresponsive.
- Returns public IP instead of internal IP: split-horizon DNS likely misconfigured.
- Returns internal IP yet TCP hangs: check routes, proxies, network policies/ACLs.
- Host resolves yet build container fails: Docker container DNS differs from host; check `/etc/resolv.conf` generation and Docker DNS forwarding.

Never switch host DNS to public resolvers when the environment relies on **private DNS zones**; doing so breaks resolution of internal domains further.

### 7.3. TCP/HTTPS

```bash
# Check HTTPS inside container; failures must be recorded
curl --silent --show-error --head \
  --connect-timeout 5 --max-time 15 \
  https://api.staging.corp.example/health
```

If the health endpoint only supports GET, use a lightweight GET without side effects. Interpret outcomes:

| Result | Suggested failure layer |
| --- | --- |
| `Could not resolve host` | DNS |
| `Connection refused` | Destination not listening on port or actively rejecting |
| `No route to host` | Routing/subnet/firewall |
| `Connection timed out` | Network path/ACL drop or unresponsive service |
| `SSL certificate problem` | CA/trust/hostname/chain/TLS inspection |
| HTTP `401/403` | HTTP reached server/proxy; auth/authorization/policy issue |
| HTTP `404` | HTTP response received; path or route may be wrong |
| HTTP `502/503/504` | Reverse proxy/upstream/service failing |

**HTTP 401 does not prove DNS/proxy is “broken”**; it usually confirms the network and HTTP layers succeeded well enough for the server to deny access. Identify who returned 401 (proxy vs. internal service) using authorized response headers/logs.

### 7.4. Server-Side Correlation

If the client reports `timeout`, inspect server access logs to see if requests arrived:

- **No access log:** failure likely occurred upstream of the web server (DNS, route, firewall, proxy, load balancer).
- **Access log with HTTP 403:** check authentication, client certificates, WAF/ACL.
- **Access log 200 yet pipeline fails:** check response parsing, shell exit codes, and subsequent steps.
- **Access log present but very slow:** inspect application, DB, thread pools, and network latency.

Do not jump from “no access log” to assuming Bitbucket Cloud failed to launch the pipeline; correlate with runner/step logs.

## 8. Proxies and TLS Inspection: Trusting Internal CAs Properly

Enterprises may run TLS-inspecting proxies or internal CAs issuing certificates for `https://packages.corp.example`. When a container lacks trust for that CA, logs show:

```text
curl: (60) SSL certificate problem: unable to get local issuer certificate
fatal: unable to access 'https://bitbucket.org/...': SSL certificate problem
x509: certificate signed by unknown authority
PKIX path building failed
```

Error phrasing varies across cURL, Git, Go, and Java. An `x509` error does not automatically imply an attack; the trust store may simply lack the necessary CA.

### 8.1. Inspecting Certificates Safely

From an authorized lab machine, never logging client certificates or private keys:

```bash
# Inspect the certificate chain presented by the endpoint.
openssl s_client \
  -connect api.staging.corp.example:443 \
  -servername api.staging.corp.example \
  -showcerts </dev/null
```

Check SAN/hostname, issuer, expiration, and chain. This displays public certificate metadata; if traffic must traverse a forward proxy, adapt the tool and CONNECT handling per policy.

### 8.2. Proper Fix: Trust the Approved CA

Depending on environment:

- **Linux host:** install corporate root/intermediate CAs into the OS trust store per distribution guide.
- **Linux build image:** prepare a base image bundling the valid CA instead of relying on host-installed CAs.
- **Git client:** configure `http.sslCAInfo` pointing to an approved CA bundle.
- **Java/Gradle/Maven:** JVM may use a separate truststore from the OS; configure `javax.net.ssl.trustStore` or runtime CAs.
- **Docker daemon:** Docker registry CAs are configured **separately** per Docker Engine documentation.
- **Windows:** install root CAs in the Windows certificate store; Git for Windows can leverage `schannel`.

Example **only for environments with an issued certificate**:

```bash
git -c http.sslCAInfo=/etc/ssl/certs/corp-approved-ca.pem \
  ls-remote https://bitbucket.org/acme-engineering/checkout-api-training.git HEAD
```

The CA path is illustrative; the file must exist inside **the context running the command**. Git requests to private repos also need valid credentials; a 401/403 after clearing TLS errors shows authentication must be checked next.

### 8.3. Never “Fix” TLS by Disabling Verification

Do not use patterns like these as long-term fixes:

```bash
# UNSAFE PRACTICES — DO NOT USE:
# curl -k https://internal.example
# GIT_SSL_NO_VERIFY=1 git clone ...
# git config --global http.sslVerify false
```

Disabling TLS verification opens man-in-the-middle exposure, especially through proxies. While Atlassian notes certain verification-bypass flags exist when troubleshooting certificate issues, the reliable solution is **fixing the chain, hostname, and CA store** per policy.

## 9. Docker Bridge, `localhost`, and Accessing Internal Hosts

### 9.1. `localhost` Is an Isolated Namespace

Inside a build container:

- `localhost` / `127.0.0.1` normally refers to **that container itself**.
- `localhost` inside a DinD container refers to the DinD container, not the runner host.
- The host OS might serve an API on `127.0.0.1:8080`, yet the build container cannot reach it directly.
- Service containers have their own network topology; use service hostnames or documented runtime networking instead of guessing.

Never set `API_BASE_URL=http://localhost:8080` expecting to call a server on the runner host without verifying network namespaces. Use an **internal hostname managed by corporate DNS** or explicit service discovery.

### 9.2. `host.docker.internal`

Some Docker setups support `host.docker.internal` and `host-gateway`; Atlassian has a KB covering **nested containers** needing to talk to the Docker host and the `--add-host=host.docker.internal:host-gateway` option.

However:

- Do not assume Bitbucket configures this hostname by default for **every** runner/build/pipe type.
- Do not expect `host.docker.internal` to be reachable from other machines on the LAN.
- Allowing build-to-runner-host connections risks crossing isolation boundaries; enforce strict ACLs.
- For shell runners without containers, use standard host OS networking configuration.

### 9.3. Docker Bridge Subnet Collisions with Corporate LAN

A subtle failure cause: the Docker bridge IP range overlaps an enterprise subnet.

Example:

```text
Corporate network: 172.17.10.0/24
Docker bridge:     172.17.0.0/16

Build container routes to 172.17.10.50:
  -> misrouted onto Docker bridge
  -> never reaches intended LAN service
```

This is an **illustrative** network example. Per Atlassian KB [Docker in Docker is unable to connect to local hostnames](https://support.atlassian.com/bitbucket-cloud/kb/docker-in-docker-is-unable-to-connect-to-local-hostnames/), overlapping Docker bridge ranges can trigger `No route to host` even while the runner container has connectivity.

### 9.4. Investigate Before Changing Subnets

On a **lab host** (OS-authorized operator):

```bash
ip route
docker network ls
docker network inspect bridge
```

Inside a **build container** with suitable utilities:

```bash
ip route || true
getent hosts api.staging.corp.example || true
```

Compare routes against real internal CIDRs obtained from the network team. If an overlap exists, administrators can plan changing the Docker bridge subnet to a **non-conflicting** range per Docker Engine docs; Atlassian mentions configuring `bip` in `daemon.json` as an example.

**Never immediately modify `/etc/docker/daemon.json` or restart Docker daemon on production** simply upon seeing `172.17`. Changing the bridge disrupts running containers across workloads; inventory all Docker networks, schedule a maintenance window, back up configs, and prepare a rollback plan. If no overlap exists, changing `bip` will not fix DNS or TLS.

## 10. Registries, Git, and Dependency Mirrors Need Their Own Paths

A job might pass `curl https://bitbucket.org` yet still fail in other stages.

### 10.1. Image Pulls When a Step Starts

For Linux Docker runners, the system must pull runner/helper images and the build step's `image:`. The host Docker daemon and Docker service may reach registries differently.

| Failure | Where to investigate |
| --- | --- |
| `docker pull` on host times out | Host Docker daemon proxy/CA/DNS/firewall |
| Runner container starts yet never goes `Online` | Registration/agent proxy/runner logs |
| Build `Unable to pull image` | Image registry access, daemon/container runtime |
| Dockerfile `FROM registry.corp.example/...` fails | Docker service/DinD registry network/auth/CA |
| Maven/npm/Gradle dependency timeouts | Build container proxy, package mirror, HTTP client |
| Git clone fails on certificate | Clone context, Git trust store, TLS inspection |
| Git push fails 401/403 | Credentials/permissions, not purely networking |

### 10.2. Private Docker Registries

To pull/push images via an internal registry:

1. The runner host or Docker service must resolve the registry hostname.
2. Routes must reach the right port, usually HTTPS 443.
3. Trust the **right CA** for the registry.
4. Provide least-privilege registry credentials from a secret store.
5. Ensure the Docker client/daemon performing the pull has permissions and configured environment.
6. Never place passwords in Dockerfiles, `bitbucket-pipelines.yml`, or `docker inspect` logs.
7. Avoid `--insecure-registry` to skip TLS verification except for security-approved, lab-scoped exceptions.

Atlassian provides overrides for helper image custom registries via variables like `PAUSE_IMAGE`, `AUTH_PROXY_IMAGE`, and `CLONE_IMAGE`; this is **specific to Linux Docker runners** and should not be arbitrarily replaced with local host images.

### 10.3. Git Clone and Push-Back

Runners clone over HTTPS from Bitbucket via internal workflows, whereas scripts running `git push` require proxy configs and **dedicated credentials**. Atlassian notes Git HTTP push-back is unsupported without authentication config; configure Git proxy/HTTPS auth per guide or use SSH where network policy permits.

For SSH:

- Standard port is usually **22/TCP**, though firewalls often block it.
- Keep host key verification enabled; populate known hosts properly—never enable `StrictHostKeyChecking=no` globally.
- Issue narrowly scoped SSH keys stored via Bitbucket-supported mechanisms and rotate per policy.
- Do not expect cURL's `HTTPS_PROXY` to tunnel SSH automatically.

### 10.4. When Using Repository Dependency Mirrors

For example, a job running `npm ci` in a network allowing only an internal registry:

- Configure the npm registry URL at the proper scope with valid DNS/CA.
- If the registry uses a proxy, verify npm/node process proxy configuration.
- Never put registry tokens in committed `.npmrc` files; use secured variables or secret managers.
- Verify lockfiles and integrity per policy; proxies/mirrors do not replace supply-chain security controls.

## 11. Writing a Network Diagnostic Pipeline for Lab Runners Only

This example performs no deployment, changes no firewalls, and requires no production credentials. The runner must be registered with labels `self.hosted`, `linux`, and custom `corp.network`.

### 11.1. Custom Pipeline Testing Internal HTTPS

```yaml
image: atlassian/default-image:4

pipelines:
  custom:
    network-diagnostics:
      - step:
          name: Check internal staging from self-hosted Docker build
          runs-on:
            - self.hosted
            - linux
            - corp.network
          script:
            - echo "Checking DNS and HTTPS from the build container"
            - getent hosts api.staging.corp.example
            - curl --silent --show-error --head --connect-timeout 5 --max-time 15 https://api.staging.corp.example/health
```

**Example limitations:** the image must include `getent` and `curl`; otherwise select an approved diagnostic image bundling those tools. Endpoint `/health` must accept HEAD or switch to an approved lightweight GET. An HTTP 401/403 response can serve as **proof the network path works**, though the pipeline step may still mark failed depending on exit check; do not force it “green” when business checks fail.

### 11.2. Isolate Which Step Fails

Create **separate steps or safe conditions** for:

1. DNS/public egress to Bitbucket.
2. Internal DNS under split-horizon.
3. TCP/HTTPS to staging API.
4. Package mirror test.
5. Docker registry pull (only if runner supports Docker service and is authorized).
6. Authenticated application integration test.

A pipeline whose `curl` succeeds in step A on Atlassian-hosted infrastructure **does not** prove step B on a self-hosted runner shares the same network path. Every step needs proper `runs-on` and testing directly in its real execution environment.

### 11.3. Safety of Custom Pipelines

Do not allow arbitrary users to run diagnostics from unreviewed script branches on runners with broad internal access. For sensitive repositories:

- Allow only reviewed code to drive runners with internal reachability.
- Use separate labels for staging pools instead of sharing production pools unnecessarily.
- Never store production `DEPLOY_TOKEN` values in workspace/repository variables.
- Restrict diagnostic commands from reading secrets or enumerating internal networks excessively.
- Minimize logging; never emit raw sensitive endpoint responses into Bitbucket logs.

## 12. Shell Runners and Windows: Proxies Configured on the Host

### 12.1. Linux Shell

A Linux Shell runner executes scripts on the **host OS**, so proxy, CA, DNS, routes, and `PATH` of the **runner process and build shell** govern connectivity.

Example **illustrating process-level variables only** on a lab machine:

```bash
export HTTP_PROXY="http://proxy.corp.example:3128"
export HTTPS_PROXY="http://proxy.corp.example:3128"
export NO_PROXY="localhost,127.0.0.1,.corp.example"

# Secret-free check step
curl --silent --show-error --head --max-time 10 https://bitbucket.org
```

Variables in an **interactive terminal** may differ from those seen when the runner starts under a **systemd/service user**. If the shell runner runs as a service, inspect the service unit/environment and variable propagation. Do not demand every Linux machine run Docker.

### 12.2. Windows PowerShell Runner

Proxies can be set at the Windows OS/service level or per client. Check example in a **lab** PowerShell session:

```powershell
Resolve-DnsName api.staging.corp.example
Test-NetConnection api.staging.corp.example -Port 443

# Sets proxy for the current PowerShell process only; not permanent runner service config.
$env:HTTPS_PROXY = "http://proxy.corp.example:3128"
$env:NO_PROXY = "localhost,127.0.0.1,.corp.example"

Invoke-WebRequest -Uri "https://api.staging.corp.example/health" -Method Head
```

`Invoke-WebRequest` is a PowerShell example whose proxy/TLS behavior differs between Windows PowerShell 5.x and PowerShell 7+, .NET, and OS builds. For runners operating as a Windows service, configure proxies under the exact service identity/process rather than assuming admin user profile settings apply. Never run `netsh winhttp reset proxy` on production as a test without change approval.

### 12.3. macOS Shell

Like Linux Shell, verify network settings/profiles, service accounts, DNS resolvers, and CA trust. Do not try applying Docker runner `-e HTTPS_PROXY` flags as macOS Shell configuration.

### 12.4. Do Not Mix Docker Services into Shell Runners

Atlassian explicitly documents that Pipelines **service containers** such as the Docker service are not supported on shell runners the same way as on Linux Docker runners. If YAML contains `services: - docker` while targeting `linux.shell` or `windows`, inspect feature compatibility rather than treating it purely as a network failure.

If Docker commands are needed on a shell host, govern local Docker Engine access and permissions strictly; never expose the Docker daemon over unauthenticated/non-TLS TCP just to “make commands work.”

## 13. Reducing Risk When a Runner Has Internal Network Access

A runner sitting inside a LAN/VPN is a **code execution point**. If a repository allows arbitrary pipeline or script edits, anyone able to trigger CI can make jobs call endpoints reachable from that runner. Therefore, “runner inside the intranet” does not automatically mean “safe runner.”

### 13.1. Required Control Layers

| Layer | Measures to apply |
| --- | --- |
| **Repository and branch** | Branch restrictions, PR reviews, merge checks; avoid running untrusted scripts on sensitive runners |
| **Runner scope/labels** | Separate test and production runners; labels reflect capabilities, never act as ACLs |
| **Host/container** | Patched OS, dedicated runner accounts, minimize privileged access and Docker socket exposure |
| **Network egress** | Firewall/ACL restricted to needed hosts/ports; never open the whole VPC/LAN |
| **Destination auth** | mTLS/IAM/least-privilege tokens; network reachability does not imply application authorization |
| **Secrets** | Deployment-scoped secured variables, secret managers, or OIDC where supported |
| **Logs/artifacts** | Never print credentials or sensitive response bodies; enforce retention and access control |
| **Monitoring** | Watch runner Online state, job queues, TLS/network errors, anomalous access |
| **Incidents** | Revoke runner credentials, isolate host, rotate service accounts upon suspected compromise |

A runner configured with Docker socket access or host shell execution gives scripts wide reach. **Never run pull requests from untrusted forks on runners holding production network access.** Segregate runner pools, cloud accounts, and network zones by code trust level.

### 13.2. Network ACLs Should Target Explicit Destinations

Never open `0.0.0.0/0` to an internal database just to get one pipeline test passing. Restrict by:

- Managed source zone/runner subnet or security group.
- Verified destination service FQDN/IP.
- Exact required ports (e.g., HTTPS 443 to staging API; DB 5432 only when genuinely required).
- Connection direction (ingress/egress).
- Environment (test/staging/production), account, and expiration.
- Audit log and rule owner.

`NO_PROXY` does not replace firewalls; anyone able to execute code can initiate direct traffic if network ACLs allow it. Controls must exist at the network layer.

### 13.3. Secrets, Proxies, and Credentials in Logs

Never print:

```bash
# Listed ONLY TO IDENTIFY RISK; DO NOT RUN when secrets are present.
# env
# printenv
# set -x
# docker inspect <runner-container>    # May contain environment/credentials
# curl -v -H "Authorization: Bearer ACTUAL_TOKEN" ...
```

When sharing output with networking teams or Atlassian Support, redact `Authorization`, `Proxy-Authorization`, cookies, runner OAuth credentials, private DNS zones, and sensitive response bodies. A screenshot of runner settings can leak access details that do not belong in broad Jira tickets.

### 13.4. When Highly Trusted Internal Servers Are Needed

If a runner only needs to call **one staging API**, do not place it on a network with routes to all of production. Issue a **service identity** limited to reading/writing required resources. For production deployments, route through controlled deployment steps with IAM/OIDC/approvals instead of handing permanent admin tokens to every CI job.

## 14. Quick Troubleshooting by Symptom

| Symptom | High-probability cause | First verification step |
| --- | --- | --- |
| Runner **Offline** | Agent stopped, registration/network/proxy to Atlassian failed | Runner status + runner.log + outbound HTTPS |
| Runner **Unregistered** | Not started/registered successfully | Official startup command and credentials |
| Runner **Disabled** | Disabled by administrator | Runner settings—do not touch firewalls |
| “No online runner matches labels” | No Online runner in matching scope/labels | `runs-on` vs. UI labels |
| Step waits a long time | Runners busy, queues, concurrency limits | Scheduler queue + runner status |
| Runner Online, `curl internal` fails | Build container route/DNS/proxy/CA | Test inside the **build step**, not just the host |
| Docker pull times out at start | Docker daemon cannot reach registry | Host Docker proxy, DNS, registry hostname |
| Image pull `401/403` | Registry auth or policy | Registry credentials, permissions |
| Image pull `toomanyrequests` | Registry rate limit | Registry quota/auth/approved mirror |
| `Could not resolve host` | Wrong DNS view / unreachable resolver | DNS in build container and host |
| DNS returns public IP instead of private | Split-horizon DNS / VPN | Resolvers and internal DNS policy |
| `No route to host` | Route/ACL or overlapping Docker bridge subnet | Compare `ip route` / bridge CIDR |
| `Connection timed out` | Firewall/proxy/route drop or slow service | Destination access logs, TCP route |
| `Connection refused` | Port not listening or actively rejected | Port/listener, upstream proxy |
| `407 Proxy Authentication Required` | Proxy requires authentication | Network team, runner support constraints |
| `403 Forbidden` from proxy | Egress ACL/policy | Proxy logs and policy |
| HTTP `401/403` from API | Application authentication/authorization | Identify responder and token scope |
| HTTPS `certificate verify failed` | Missing CA, hostname mismatch, TLS interception | Certificate chain + trust store |
| Git clone TLS error while cURL works | Separate Git CA bundle | Git config/OS CA—never disable verify |
| Java test PKIX error | JVM truststore differs from OS | Java truststore, image CA |
| `npm ci` timeout | Build proxy/registry DNS/CA | npm registry and build env |
| `docker build` cannot pull base image | Docker service/DinD proxy/registry | Service logs, proxy overrides |
| Pipe cannot reach build's `localhost` | Pipe runs in a separate container | Check topology and service discovery |
| API on runner host unreachable from build | Separate loopback namespace | Internal hostname or approved host-gateway |
| Docker DinD fails to reach only one subnet | Overlapping bridge CIDR | Network routes, Docker networks |
| Windows host connects, Windows runner fails | Service account/process proxy & trust differ from login user | Runner service context |
| SSH `Permission denied` | Git SSH key/access, not purely networking | Known hosts, key scope/rights |
| Runner works yet deployment gets 403 | Cloud IAM/secret/deployment permission | Caller role and service account |
| Changed proxy yet runner uses old value | Container/service not restarted after change | Inspect process env, planned restart |
| Build has proxy yet internal calls are slow | Wrong `NO_PROXY` or traffic hairpins via proxy | Compare proxied vs. direct and proxy logs |

### 14.1. Troubleshooting Order Prevents Fixing the Wrong Layer

```mermaid
flowchart TD
    START["Pipeline step failed"] --> RUNNER{"Runner Online and labels match?"}
    RUNNER -- "No" --> CONTROL["Check registration / agent logs / proxy to Bitbucket"]
    RUNNER -- "Yes" --> CONTEXT{"Where is the error?"}
    CONTEXT -- "Image pull/clone" --> REG["Check host Docker daemon, registry, Git auth/CA"]
    CONTEXT -- "Build script" --> DNS{"Does internal DNS resolve?"}
    DNS -- "No" --> FIXDNS["Check Docker DNS/split-horizon"]
    DNS -- "Yes" --> TCP{"Does TCP/port connect?"}
    TCP -- "No" --> ROUTE["Firewall/route/VPN/Docker CIDR/proxy"]
    TCP -- "Yes" --> TLS{"Does TLS verify?"}
    TLS -- "No" --> CA["Certificates/CA/trust store"]
    TLS -- "Yes" --> AUTH["HTTP status, auth, and business behavior"]
    CONTEXT -- "Docker service/pipe" --> SERVICE["Check dedicated service/pipe network context"]
```

Diagnostic tests must gather evidence **from the failing context**, avoiding simultaneous edits to DNS, firewalls, credentials, and routing that obscure which fix actually resolved the issue.

## 15. Case Study: Runner Online Yet Unable to Call Staging API

### 15.1. Scenario

The Commerce team uses Bitbucket Cloud repository `checkout-api-training` with a Linux Docker runner on the internal network:

```text
Workspace: acme-engineering
Repository: checkout-api-training
Runner type: Linux Docker
Runner labels: self.hosted, linux, corp.network
Internal endpoint: https://api.staging.corp.example/health
Corporate proxy: http://proxy.corp.example:3128
Expected result: HTTP 200 from health endpoint (lab)
```

At 10:00, the UI shows the runner **Online**. The pipeline reaches the smoke test step, but `curl` reports `Could not resolve host: api.staging.corp.example`.

### 15.2. Layer-by-Layer Analysis

| Illustrative evidence | Meaning |
| --- | --- |
| Runner Online | Control plane to Bitbucket works |
| Host `getent hosts` returns private IP | Host sees internal DNS |
| Build `getent hosts` fails to resolve | Issue lies in build resolver/network |
| Proxy variables exist only on runner container | Build does not auto-inherit agent proxy and DNS |
| Internal DNS zone known only to corporate resolver | Build needs appropriate DNS setup |
| No request in API access logs | Failure happened before reaching service |

Logical conclusion: **do not rotate `DEPLOY_TOKEN` or widen API permissions**, because failure occurred **before authentication**. The network admin inspects Docker DNS forwarding/split DNS, routes to resolvers, and container DNS policy, then re-verifies from the step.

### 15.3. After Fixing DNS: Another Error Appears

Suppose `getent` now resolves `10.20.30.40` (illustrative IP), but `curl` reports certificate unknown CA.

At this point **do not revert to tweaking DNS** since resolution succeeded. Move to TLS inspection:

1. Check the issuer and chain of `api.staging.corp.example`.
2. Confirm the internal CA is issued and trusted by the organization.
3. Add the approved CA into the **build image** (not only the runner host).
4. Re-run the step and confirm TLS succeeds.
5. If HTTP 401 is returned, verify application auth per the health API contract.

### 15.4. Suppose HTTP 200 Is Finally Returned

One `curl` returning HTTP 200 only confirms **the health endpoint is serving the current request**. Integration tests must still run, CI artifacts must be checked, and if deploying, service state and permissions must be verified. **Do not equate “network works” with “application safely released.”**

### 15.5. Incident Report Template

```text
Date/time (UTC and local timezone):
Workspace / repository (redact if sensitive):
Pipeline run / step:
Runner UUID (redacted/authorized):
Runner type + version:
Runner labels and scope:
Failing execution context (host / agent / build / DinD / pipe):
Destination hostname and port:
Expected behavior:
Observed error category (DNS / TCP / TLS / HTTP / auth):
Proxy and NO_PROXY presence (never print credentials):
DNS answer (redacted if private):
Route/firewall evidence:
HTTP status / latency:
Relevant sanitized runner/build/service logs:
Root cause:
Change approved by:
Fix deployed:
Readback/verification step:
Rollback and next monitoring:
```

Never submit full `docker inspect` output or raw process environments to public issue trackers; runner registration secrets and proxy credentials can leak.

## 16. Comprehensive Lab Exercise

### 16.1. Lab Prerequisites

Use only an authorized **Bitbucket Cloud lab repository** and a **lab runner** separated from production. Network admins provide approved test endpoints. Never create routes, firewall rules, or DNS zones on real infrastructure.

Preparation:

- One Linux Docker runner carrying custom label `corp.network`; or Linux Shell/Windows depending on lab infrastructure.
- Repository containing `bitbucket-pipelines.yml` on a non-sensitive branch.
- Approved lab endpoint `https://api.staging.corp.example/health`.
- Optional lab corporate proxy `http://proxy.corp.example:3128` without real credentials.
- `curl` and DNS lookup tools inside an approved image.
- Permission to view Runner settings, pipeline step logs, and redacted network logs.

### 16.2. Task A — Connectivity Map

1. Sketch at least five components: Bitbucket Cloud, runner host, runner agent, build container, and internal endpoint.
2. Add Docker daemon/service if using Linux Docker.
3. Identify which connections are **outbound** and which traverse **private LAN/VPN**.
4. Record hostname/port/protocol/owner for each link without real sensitive data.
5. Explain why an Online runner does not prove the build can reach internal systems.

### 16.3. Task B — Runner Labels and Scheduling

1. Record runner scope: repository or workspace.
2. Confirm type: Linux Docker / Linux Shell / Windows.
3. Compare UI labels against `runs-on`; e.g., Linux Docker: `self.hosted` + `linux` + `corp.network`.
4. Run a lab custom pipeline; confirm the step executed on the right runner.
5. If the runner is not Online, inspect redacted runner logs before altering network test YAML.

### 16.4. Task C — Layered Proxies

1. Record **yes/no** whether `HTTPS_PROXY` is set on the runner container; never record password-bearing values.
2. Verify whether the host Docker daemon needs a proxy to pull images.
3. Check whether the build container has properly scoped proxy variables.
4. Safely compare proxied vs. bypassed paths to the internal endpoint.
5. Identify when `NO_PROXY` is needed, noting it does not replace firewalls.
6. If the proxy requires authentication, explain the official Linux Docker runner limitation and propose a solution with network admins.

### 16.5. Task D — DNS, Routes, and TLS

1. Run `getent hosts` or `Resolve-DnsName` **from the appropriate environment**.
2. Test a lightweight HTTPS HEAD/GET per the API contract.
3. Distinguish DNS errors, TCP timeouts, TLS unknown CA, and HTTP 401.
4. If host resolves while build fails, investigate Docker DNS/split-horizon.
5. Compare the Docker bridge range against internal subnets on the lab host without modifying IP ranges yourself.
6. Determine how to install an approved internal CA into the **right client's** trust store.
7. Never use `curl -k` or `git sslVerify=false` as a production fix.

### 16.6. Task E — Registries and Security

1. Check the registry hostname Docker needs to pull from.
2. Distinguish host daemon pulls from Docker service/DinD pulls.
3. Pick the lowest-scoped token/credential for registry auth.
4. Never print `Authorization`, `Proxy-Authorization`, or runner OAuth secrets.
5. Propose ACLs allowing the lab runner to reach only the staging API, blocking production DBs.
6. Outline how to revoke runner credentials upon suspected exposure.

### 16.7. Grading Rubric

| Criterion | Required evidence |
| --- | --- |
| Right runner selected | Matching type, scope, labels, and status |
| Network analysis | Diagram of host/agent/build/service/internal endpoint |
| Proxies | Clear separation of runner, Docker daemon, and build container |
| NO_PROXY | Tested proxied/direct and understands client limitations |
| DNS | Identified resolver inside the real context |
| TCP/route | Accurately diagnosed timeout, refused, no route |
| TLS | Verified CA/hostname without disabling certificate verification |
| Registries | Identified who performs pulls and corresponding auth |
| Security | No exposed secrets, no overly broad firewall openings |
| Troubleshooting | Ordered methodology, redacted logs, and root cause |
| Verifiability | Re-ran lab step and documented post-fix results |
| Accuracy | Never equated runner Online = internal access OK |

### 16.8. Self-Check Questions

1. How do the runner's control plane and execution/data plane differ?
2. Why can an Online runner still fail when calling a staging API?
3. Which labels must `runs-on` match for Linux Docker? Linux Shell?
4. Distinguish repository runners and workspace runners by scope.
5. Does a proxy configured on the runner container automatically propagate to the build container?
6. Does the host Docker daemon receive proxies from Pipelines workspace variables?
7. Can Docker service/DinD proxies be overridden by other proxy variables?
8. What does Atlassian state about proxies requiring authentication for Linux Docker runners?
9. On a shell runner, where should proxies be configured?
10. Why does `NO_PROXY` not replace routes and firewalls?
11. Why does `localhost` in a build container usually not point to the runner host?
12. Is `host.docker.internal` guaranteed by default on every runner?
13. What symptoms arise when a Docker bridge CIDR overlaps a LAN?
14. Why should `daemon.json` not be modified in production without a change window?
15. Which layer does a `Could not resolve host` error belong to?
16. Once HTTP 401 is observed, should you investigate networking or authorization?
17. When `curl` passes yet Git clone hits a TLS error, what needs checking?
18. Why can the Java truststore differ from OS CAs?
19. Why should you trust a corporate CA instead of using `curl -k`?
20. When a Docker image pull fails, should you check the host daemon or DinD?
21. Why should Atlassian IP addresses not be hardcoded into firewalls permanently?
22. Does a runner needing private API access necessarily require inbound Internet access to the runner?
23. Why should pipeline code from untrusted forks not run on runners with production privileges?
24. Which fields must be redacted when submitting an incident report?
25. Does HTTP 200 from a health API prove deployment succeeded?
26. Through what steps would you verify a proxy change without printing secrets?

## 17. Official References

The sources below cover **Bitbucket Cloud**, alongside Docker/Git documentation for the corresponding network layers:

- [Atlassian — Runners](https://support.atlassian.com/bitbucket-cloud/docs/runners/): runner types, workspace/repository scopes, limits, and execution environments.
- [Atlassian — Configure a runner to use a proxy](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-runner-to-use-a-proxy/): Linux Docker runner `HTTP_PROXY`/`HTTPS_PROXY`, Docker daemon, Docker service, build/pipe propagation limits, and proxies requiring authentication.
- [Atlassian — IP addresses for runners behind corporate firewalls](https://support.atlassian.com/bitbucket-cloud/docs/ip-addresses-for-runners-behind-corporate-firewalls/): IP ranges, DNS, and firewalls when runners connect to Bitbucket.
- [Atlassian — Configure your runner in bitbucket-pipelines.yml](https://support.atlassian.com/bitbucket-cloud/docs/configure-your-runner-in-bitbucket-pipelines-yml/): `runs-on`, labels, Linux Docker/Shell/Windows/macOS, runner options.
- [Atlassian — Adding a new runner in Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/adding-a-new-runner-in-bitbucket/): runner registration, platform selection, runner labels, and scopes.
- [Atlassian — Troubleshoot Bitbucket Cloud runners](https://support.atlassian.com/bitbucket-cloud/kb/troubleshooting-runners/): Online/Offline, runner logs, clones, Docker image pulls, SSL, and network errors.
- [Atlassian — Docker in Docker is unable to connect to local hostnames](https://support.atlassian.com/bitbucket-cloud/kb/docker-in-docker-is-unable-to-connect-to-local-hostnames/): Docker bridge subnet collisions, `No route to host` symptoms, and network review procedures.
- [Atlassian — Use your Docker images in self-hosted runners](https://support.atlassian.com/bitbucket-cloud/docs/use-your-docker-images-in-self-hosted-runners/): helper images, custom registries, domains, and limits.
- [Atlassian — Artifactory domains to allow when running self-hosted runners under a firewall](https://support.atlassian.com/bitbucket-cloud/kb/artifactory-domains-to-allow-when-running-self-hosted-runners-under-a-firewall/): image registry hosts that may require allowlisting.
- [Atlassian — SSL certificate problem: self-signed certificate in certificate chain](https://support.atlassian.com/bitbucket-cloud/kb/ssl-certificate-problem-self-signed-certificate-in-certificate-chain-error-in-git/): Git CA bundles, Windows schannel, and TLS inspection.
- [Atlassian — Linux Shell runner service](https://support.atlassian.com/bitbucket-cloud/kb/setup-linux-shell-runners-as-a-service/): runner service process and host environment.
- [Atlassian — Docker feature not supported on shell runners](https://support.atlassian.com/bitbucket-cloud/kb/pipeline-build-failed-with-the-docker-feature-is-not-supported-on-this-self/): service container restrictions by platform.
- [Docker — Configure the daemon with a proxy](https://docs.docker.com/engine/daemon/proxy/): Docker Engine proxy, separate from build script proxies.
- [Docker — Networking overview](https://docs.docker.com/engine/network/): bridge/container networks, DNS, and routing.
- [Git — git-config](https://git-scm.com/docs/git-config): proxies and CA/TLS in the Git client.

> **Remember:** A self-hosted runner showing **Online** only means the runner agent is ready; it does not mean jobs can reach all internal resources. Diagnose connectivity from the **exact layer** (host, agent, build, DinD/service, pipe), configure proxies at supported scopes, distinguish `NO_PROXY` from firewalls, verify DNS → TCP → TLS → HTTP, and govern LAN access by **least privilege**. Never disable certificate verification or leak runner secrets into logs for a “quick fix.”
