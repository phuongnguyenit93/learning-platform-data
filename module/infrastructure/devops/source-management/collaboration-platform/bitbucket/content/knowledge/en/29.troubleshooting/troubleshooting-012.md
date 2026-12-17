# Distinguishing Cloud Service Outages from Network Errors or Data Center Configuration Issues

When Bitbucket fails to load, repositories fail to clone, or Git pushes repeatedly time out, visible symptoms can look identical even though root causes differ sharply. Bitbucket Cloud is operated by Atlassian; Bitbucket Data Center is self-deployed by your organization, which owns servers, databases, load balancers, proxies, DNS, and internal networking. A local workstation fault or corporate firewall rule can also block access to either model.

This lesson guides classifying incidents by **impact scope and connection path**. You will inspect Bitbucket Cloud service status per component, isolate client/network issues, verify Git configuration and authentication, and inspect Data Center health endpoints, load balancers, clusters, and dependencies.

> **Scope:** Bitbucket Cloud and self-managed Bitbucket Data Center. PowerShell, Git, SSH, and `curl` commands are read-only diagnostic examples. Replace hostnames, ports, and repositories with actual environment values; never put tokens, passwords, private keys, or credential-bearing URLs into logs/tickets.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish incidents caused by Atlassian Cloud, user networks, and Bitbucket Data Center infrastructure.
2. Read Bitbucket Cloud Status by component rather than relying solely on overall status.
3. Use incident history and status notices to determine timestamps, scope, and affected services.
4. Isolate root causes by comparing multiple users, machines, networks, and protocols.
5. Inspect DNS, TCP, TLS, proxies, firewalls, IPv4/IPv6, and Git transfer paths.
6. Separate connectivity errors from authentication, permission, or repository URL errors.
7. Handle Bitbucket Cloud connectivity changes, including SSH hostnames and API tokens.
8. Inspect Bitbucket Data Center health endpoints and individual nodes.
9. Analyze load balancers, reverse proxies, HTTP/HTTPS/SSH ports, and cluster node-to-node connectivity.
10. Isolate database, shared home, internal DNS, and self-managed dependency issues.
11. Gather sufficient evidence to route tickets accurately to Cloud Support, Network, Systems, or DBAs.
12. Execute runbooks and labs without altering production configurations before identifying root causes.

## 2. Distinguishing Three Cause Domains

Three domains must be separated:

| Domain | Operated by | Example causes | First verification source |
| --- | --- | --- | --- |
| **Bitbucket Cloud service** | Atlassian | Website/API degradation, Git HTTPS/SSH outage, authentication, webhooks, or Pipelines incidents. | Bitbucket Cloud Status and Atlassian incident history. |
| **Client/network path** | User, ISP, enterprise, or network provider | Wrong DNS, proxy, firewall, VPN, IPv6, TLS inspection, MTU, routing, or credential manager. | Test from affected machine, another machine, and another network. |
| **Bitbucket Data Center** | Deploying organization | Application node down, load balancer, reverse proxy, SSH port, database, shared home, Hazelcast, or TLS config. | `/status` per node, application logs, load balancer, database, and internal monitoring. |

A request to Bitbucket Cloud traverses user networks before reaching Atlassian infrastructure. A request to Data Center may traverse VPNs, internal DNS, WAFs, load balancers, and reverse proxies before reaching an application node. Always identify the **first point that stops responding** rather than guessing from Git's final error message.

## 3. Symptom and Isolation Matrix

| Symptom | Possibilities to check first |
| --- | --- |
| Multiple users across multiple networks fail on the same Cloud component | Atlassian Cloud incident or degradation. |
| Only one user/machine fails while teammates on the same network succeed | Client workstation, Git config, credential manager, browser extensions, or certificates. |
| Multiple office users fail, yet mobile hotspot works | Corporate firewall, proxy, DNS, VPN, ISP, or IPv6. |
| Cloud works while internal corporate Data Center URL fails | Internal infrastructure, DNS, VPN, load balancer, or Data Center services. |
| Data Center UI loads yet Git SSH fails to connect | SSH port, firewall, TCP forwarding, SSH base URL, or keys. |
| Data Center SSH works yet HTTPS returns 502/503/504 | Reverse proxy, load balancer, HTTP workers/threads, or upstream node. |
| Only one Data Center node fails while others stay healthy | Node-local service, routing, disk, JVM, or health check. |
| UI and Git fail across every Data Center node | Database, shared home, shared network, or cluster-wide dependency. |
| Cloud UI works while Pipelines/Git LFS/API fails | Check the specific component on Cloud Status and corresponding permissions/integrations. |
| Git returns 401/403 while TCP/TLS connects | Authentication, token scopes, repository permissions, or policies; do not assume an outage. |

This matrix prioritizes investigation order, not absolute verdicts. A Cloud incident may affect only one component or subset of requests; a local network fault may coincide with a Cloud incident.

## 4. Gathering Information Before Making Changes

Record these facts immediately when an incident begins:

- Bitbucket Cloud or Data Center; if Data Center, record base URL and environment.
- Start time, timezone, latest failure timestamp, and reproducibility.
- Affected users, machines, offices/VPNs, ISPs, and operating systems.
- Failing operation: UI load, REST API, `clone`, `fetch`, `pull`, `push`, SSH, HTTPS, Pipelines, webhooks, or LFS.
- Repository URL and active protocol; redact private workspaces/repositories when sharing externally.
- Verbatim error message, HTTP status, hostname, and port.
- Results when testing on another machine, another network, and another protocol.
- For Data Center: involved nodes, load balancer, proxy, database, and logs.
- Recent changes: firewall rules, VPN, DNS, certificates, proxies, Git/SSH upgrades, deploys, or maintenance.

**Do not wipe credentials, change DNS, disable TLS verification, restart nodes, or open firewalls upfront.** Capture baseline state first to preserve evidence and avoid erasing root-cause clues.

## 5. Checking Official Bitbucket Cloud Status

Open [Atlassian Bitbucket Status](https://bitbucket.status.atlassian.com/). This is the dedicated status page for Bitbucket Cloud. The [Atlassian Status hub](https://status.atlassian.com/) also links to product status pages.

The Bitbucket Cloud Status page tracks independent components:

| Component | When to check |
| --- | --- |
| Website | Login pages, workspaces, or repository UIs fail to load. |
| API | REST APIs, app integrations, or automation receive errors. |
| Git via SSH | Clone/fetch/push over SSH. |
| Authentication and user management | Login, authentication, or user management failures. |
| Git via HTTPS | Git operations over HTTPS. |
| Webhooks | Events not delivered or widespread delivery failures. |
| Source downloads | Downloading source archives. |
| Pipelines | Build queues, step scheduling, or build services. |
| Git LFS | LFS object transfers. |
| Packages | Container/package registries. |
| Email delivery | Email notifications or related alerts. |

### How to Read Status

1. Check overall status: Operational, Degraded Performance, Partial Outage, Major Outage, or Maintenance.
2. Inspect the exact component matching the failing operation.
3. Open active incidents to read start time, impact scope, updates, and resolution time.
4. Compare incident timestamps against when users began hitting failures.
5. If no incident exists, proceed to check networks and clients; do not assume Cloud is guaranteed fault-free.

**Operational does not prove every network path to Cloud works.** The status page reflects Atlassian's service; it cannot measure DNS, ISPs, proxies, or firewalls along the path from your office to Atlassian.

### Tracking Incidents

The Bitbucket status page supports subscriptions via email, SMS, Slack, RSS/Atom, and webhooks. Subscribe using an operations team address so responders receive incident and maintenance alerts.

Sources: [Bitbucket Cloud Status](https://bitbucket.status.atlassian.com/), [Atlassian Status hub](https://status.atlassian.com/).

## 6. Reading Incident History and Component-Specific Impact

Incident history shows past disruptions, timestamps, and affected components. For example, Atlassian's history has recorded:

- Website/API slowness and intermittent errors on Bitbucket Cloud in November 2026.
- Authentication service degradation in November 2026.
- Cloud disruptions affecting Website and Pipelines in October 2026.

These examples illustrate that an incident can affect Website/API, authentication, or Pipelines independently. Never use Website status alone to conclude Git SSH, Pipelines, or Git LFS are also impacted.

### Cross-Check Procedure

- If Git HTTPS fails, inspect the Git via HTTPS component.
- If SSH fails, inspect Git via SSH.
- If login fails, inspect Authentication and user management.
- If builds fail to run, inspect Pipelines.
- If API integrations fail, inspect API and Atlassian Developer Status when developer/API services are involved.
- If no matching incident appears, move to client/network checks.

Sources: [Bitbucket Status incident history](https://bitbucket.status.atlassian.com/history), [Atlassian Developer Status](https://developer.status.atlassian.com/).

## 7. Isolating Client Machine vs. Corporate Network Faults

Use a controlled test matrix:

| Test | Result | Initial assessment |
| --- | --- | --- |
| Machine A, office network | Fails | Baseline |
| Machine B, same office network | Succeeds | Points to Machine A or User A's config |
| Machine A, mobile hotspot | Succeeds | Points to office network, proxy, VPN, or firewall |
| Machine B, mobile hotspot | Succeeds | Reinforces office network hypothesis |
| Machine A fails on office and hotspot; Machine B succeeds on both | Specific to Machine A | Inspect Git, proxy, antivirus, certificates, and credential manager |
| Multiple machines, multiple networks fail and Cloud Status lists matching component incident | Likely Cloud service outage | Monitor incident and update stakeholders |
| Cloud works, corporate Data Center fails for everyone | Data Center/infrastructure | Inspect internal DNS, LB, proxy, nodes, and dependencies |

Keep the operation, repository, and protocol identical when comparing. If Machine A tests SSH while Machine B tests HTTPS, results cannot prove identical network paths.

### Browser Checks

If only the Cloud web UI fails:

- Try a private/incognito window or another browser.
- Temporarily check whether extensions interfere with requests.
- Open Developer Tools → Network to see which requests fail.
- Look for `ERR_CONNECTION_RESET`, DNS errors, TLS errors, or blocked requests.
- If escalating to Atlassian Support, capture a HAR while reproducing; inspect and strip cookies, authorization headers, tokens, and sensitive data before sharing.

Source: [Intermittent connection issues in Bitbucket Cloud UI](https://support.atlassian.com/bitbucket-cloud/kb/intermittent-connection-issues-that-prevent-the-loading-of-pages-in-the-bitbucket-cloud-ui/).

## 8. Checking DNS, TCP, and HTTPS to Bitbucket Cloud

Before debugging Git, confirm the client resolves hostnames and establishes TCP/TLS connections.

### Windows PowerShell

```powershell
# Check DNS
Resolve-DnsName bitbucket.org
Resolve-DnsName ssh.bitbucket.org

# Check HTTPS
Test-NetConnection bitbucket.org -Port 443

# Check standard SSH
Test-NetConnection ssh.bitbucket.org -Port 22

# Check alternate SSH over port 443
Test-NetConnection altssh.bitbucket.org -Port 443

# Check TLS/HTTP
curl.exe -Iv https://bitbucket.org
```

### Linux/macOS

```bash
# DNS
nslookup bitbucket.org
nslookup ssh.bitbucket.org

# TCP/HTTPS
nc -vz bitbucket.org 443

# SSH
nc -vz ssh.bitbucket.org 22
nc -vz altssh.bitbucket.org 443

# TLS/HTTP
curl -Iv https://bitbucket.org
```

### Interpretation

- DNS fails to resolve: inspect DNS resolvers, split DNS, VPN, and policies.
- `Connection timed out`: packets likely dropped by firewall, misrouted, or upstream unresponsive.
- `Connection refused`: host/port reachable yet no listener active or middlebox actively rejects.
- TCP connects yet TLS handshake fails: check proxy inspection, certificate chain, hostname, and client TLS.
- TLS succeeds yet HTTP 401/403: pivot to authentication/authorization.
- HTTP 200 yet Git operations fail: check URL, Git config, credential helper, and repository permissions.

Ping is not an exhaustive test. ICMP can be blocked while TCP 443 works normally; always test the exact port of the protocol being diagnosed.

## 9. Cloud DNS, Proxies, Firewalls, and IP Allowlists

### DNS

Bitbucket Cloud relies on hostnames and content delivery infrastructure. Never pin a single DNS-resolved IP in hosts files or long-lived firewall rules. Test DNS via official hostnames and compare resolvers on the failing network against a working network.

### Proxy

Check both OS proxies and Git-specific proxy settings:

```bash
git config --show-origin --get-regexp '^(http|https)\..*proxy$'
git config --show-origin --get-regexp '^url\..*\.insteadof$'
```

These commands can reveal proxy URLs or embedded credentials. Store output only in secure environments and redact credentials before sharing.

Check `HTTP_PROXY`, `HTTPS_PROXY`, `ALL_PROXY` environment variables and VPN/client proxy settings. A proxy may allow browser traffic while Git CLI bypasses it, or vice versa.

### Firewalls and Allowlists

Bitbucket Cloud uses standard ports:

- HTTP: TCP 80.
- HTTPS: TCP 443.
- SSH: TCP 22.

Atlassian publishes IP/domain lists for `bitbucket.org`, `api.bitbucket.org`, `ssh.bitbucket.org`, `altssh.bitbucket.org`, Pipelines, and webhook delivery. Lists can change; pull from Atlassian's official page or IP ranges endpoint rather than copying static IPs from old tickets.

If firewalls restrict outbound destinations, confirm exact hostnames/domains and traffic direction. For Pipelines, distinguish build environment IPs calling inbound into corporate infrastructure from runner connections calling outbound to Atlassian.

Source: [IP addresses and domains to allowlist in your corporate firewall](https://support.atlassian.com/bitbucket-cloud/docs/what-are-the-bitbucket-cloud-ip-addresses-i-should-use-to-configure-my-corporate-firewall/).

## 10. Checking Cloud SSH: Port 22, IPv6, and Hostnames

Bitbucket Cloud uses the SSH hostname `ssh.bitbucket.org`. Effective **December 10, 2026**, Atlassian rejects SSH connections to the legacy hostname `bitbucket.org`; integrations still pointing to the old hostname must be updated. HTTPS is unaffected by this SSH hostname change.

### Testing SSH

```bash
ssh -vvvT git@ssh.bitbucket.org
```

If connectivity succeeds, Bitbucket responds identifying your account and stating shell access is disabled. That is the normal response from the Git SSH endpoint.

### If Port 22 Is Blocked

Some corporate firewalls block outbound SSH port 22. Atlassian provides an alternate SSH hostname over TCP 443:

```bash
git clone ssh://git@altssh.bitbucket.org:443/<workspace>/<repository>.git
```

This can be configured in `~/.ssh/config`:

```sshconfig
Host altssh.bitbucket.org
    HostName altssh.bitbucket.org
    Port 443
    User git
    IdentityFile ~/.ssh/id_ed25519
```

Use the SSH URL shown on Bitbucket's Source page and substitute the alternate hostname/port per Atlassian guidance. Never alter host key verification to suppress warnings.

### If IPv6 Is Suspected

```bash
ssh -6Tv git@ssh.bitbucket.org
ssh -4Tv git@ssh.bitbucket.org
```

If IPv6 fails while IPv4 succeeds, the network/ISP/firewall may misroute IPv6. Hand those results to the network team to fix IPv6; use forced IPv4 only as a controlled workaround rather than blaming Atlassian.

Sources: [Port 22 is blocked on local network](https://support.atlassian.com/bitbucket-cloud/kb/port-22-is-blocked-on-local-network/), [Bitbucket Cloud complains “Network is down”](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-complains-network-is-down-and-cannot-operate-commands-via-ssh/), [SSH hostname change notice](https://support.atlassian.com/bamboo/kb/prepare-bamboo-data-center-repositories-for-bitbucket-cloud-ssh-hostname-change/).

## 11. Separating Authentication Errors from Network Errors on Cloud

When Git returns `Authentication failed`, `Invalid username or password`, `Permission denied (publickey)`, or `repository not found`, first confirm TCP/TLS connectivity succeeded.

### HTTPS Git and API Tokens

Effective **June 9, 2026**, Bitbucket Cloud disabled existing App passwords. Git HTTPS uses API tokens instead:

- Use the exact Bitbucket username shown in account settings; usernames are case-sensitive.
- Enter the API token as the password when Git prompts for credentials.
- Tokens need matching scopes, e.g., `read:repository:bitbucket` to clone; pushing adds `write:repository:bitbucket`.
- Never use Atlassian account password, email, or token name in place of the Bitbucket username.
- Never embed tokens in remote URLs, scripts, or logs.

Example HTTPS clone:

```bash
git clone https://<bitbucket-username>@bitbucket.org/<workspace>/<repository>.git
```

When Git prompts for password, enter the API token. In CI, store tokens in the tool's secret store with least-privilege scopes.

### SSH Keys

- Confirm the public key is added to the right Bitbucket account or access key.
- Confirm the key is loaded in the agent via `ssh-add -l`.
- Run `ssh -vvvT git@ssh.bitbucket.org` to see which key the client offers.
- If the server recognizes the account yet the repository remains inaccessible, check repository permissions, workspace access, and branch restrictions.

### Quick Distinction

| Result | Investigation path |
| --- | --- |
| TCP 443/22 fails to connect | DNS/firewall/proxy/routing first |
| SSH timeout | Port 22, firewall, IPv6, or use alternate host 443 |
| `Permission denied (publickey)` | SSH key, SSH agent, account mapping |
| HTTPS 401 | Username/API token/scope/credential cache |
| HTTPS 403 | Token scope, workspace/repository permissions, or policies |
| Repository not found | Wrong URL, wrong workspace slug, or user lacks view permission |
| Clone works yet push rejected | Write permission, branch restriction, token scope, or policy |

Sources: [Using API tokens](https://support.atlassian.com/bitbucket-cloud/docs/using-api-tokens/), [Resolve authentication error](https://support.atlassian.com/bitbucket-cloud/kb/authentication-error-remote-invalid-username-or-password/), [Configure SSH](https://support.atlassian.com/bitbucket-cloud/docs/configure-ssh-and-two-step-verification/).

## 12. Testing Cloud Git Speed

When clones/pushes crawl while the status page reports zero incidents, determine whether the bottleneck is the local machine, corporate network, or route to Atlassian.

Atlassian hosts a public Git mirror for testing HTTPS transfer speed:

```bash
git clone https://bitbucket.org/mirror/git.git
```

Watch the `Receiving objects` line for download speed. Atlassian guidance cites roughly **200 KiB/s or higher** as a healthy reference benchmark for this test; this is not an SLA or speed guarantee across all repositories, regions, and times.

### Isolating the Source of Slowness

1. Run the same command on another machine on the same network.
2. Run on the original machine via a hotspot or different network.
3. Compare HTTPS and SSH.
4. Check DNS, VPN, proxy, antivirus, Wi-Fi, network cables, and middleboxes.
5. If only one machine is slow, inspect Git version/config, network adapter, and credential helper.
6. If the entire corporate network is slow while hotspot works normally, hand traceroute logs and TCP results to the ISP/network team.

### Checking Routes

Windows:

```powershell
tracert bitbucket.org
pathping bitbucket.org
```

Linux/macOS:

```bash
traceroute bitbucket.org
```

A single hop dropping ICMP does not prove the path is broken; correlate with TCP 443/22 and actual Git results.

Source: [Troubleshooting Network Issues — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/kb/troubleshooting-network-issues/).

## 13. When Cloud Status Is Healthy Yet Only Git Fails

Proceed in order:

1. Check the remote URL with `git remote -v`; redact usernames/tokens if credentials exist in the URL.
2. Confirm the SSH host is `ssh.bitbucket.org`, not the legacy hostname.
3. If HTTPS, check API token and scopes.
4. If SSH, check keys, port 22, and alternate SSH port 443.
5. Check whether Git URL rewrites (`url.*.insteadOf`) unintentionally swap SSH for HTTPS or vice versa.
6. Check proxies and TLS inspection.
7. Run `git ls-remote <repository-url>` to verify ref reads without cloning the entire repository.
8. If errors persist, enable temporary Git tracing and save outputs safely.

PowerShell example:

```powershell
$env:GIT_TRACE = "1"
$env:GIT_CURL_VERBOSE = "1"

git ls-remote https://bitbucket.org/<workspace>/<repository>.git

Remove-Item Env:GIT_TRACE
Remove-Item Env:GIT_CURL_VERBOSE
```

Verbose traces may expose hostnames, paths, usernames, headers, or sensitive details. Never post raw logs to public tickets; review and redact data before sharing.

## 14. Operational Responsibility Differences: Cloud vs. Data Center

| Area | Bitbucket Cloud | Bitbucket Data Center |
| --- | --- | --- |
| Application infrastructure | Operated by Atlassian | Operated by customer |
| Platform upgrades/maintenance | Performed by Atlassian | Planned and executed by admins |
| Status page | Atlassian publishes service status | Customer builds internal monitoring/incident status |
| Database | Managed by Atlassian service | Managed by customer/DBAs |
| Load balancer/reverse proxy | Managed by Cloud platform | Configured by customer |
| Public service DNS/SSL | Managed by Atlassian service; client still owns its DNS/network path | Customer manages domain, proxies, certificates, and trust |
| SSH/HTTPS endpoints | `ssh.bitbucket.org`, `bitbucket.org` | Organization-configured hostnames and ports |
| Cluster nodes/Hazelcast | No admin access to Cloud nodes | Customer manages nodes and node-to-node networking |
| Logs/metrics | Cloud diagnostics and support tooling | Application, access, proxy, DB, OS, and internal monitoring |

The Bitbucket Cloud Status page is not a health dashboard for a private Data Center instance. When internal Data Center fails while Cloud stays healthy, inspect organization-managed systems.

Source: [Differences administering Bitbucket Data Center and Cloud](https://support.atlassian.com/migration/docs/differences-administering-bitbucket-data-center-and-cloud/).

## 15. Inspecting Bitbucket Data Center Health Endpoints

Atlassian provides the endpoint:

```text
<BITBUCKET_BASE_URL>/status
```

In a cluster, query **each application node directly**, not solely through the load balancer. This endpoint determines whether the application on that node is ready to accept traffic.

Example:

```bash
curl -i http://<node-hostname>:7990/status
```

States documented by Atlassian:

| Body/status | Meaning | Action |
| --- | --- | --- |
| `{"state":"RUNNING"}` / 200 | Node is running and ready for requests | Proceed to inspect Git/UI and dependencies if still failing |
| `{"state":"STARTING"}` / 503 | Node is starting up, not yet ready | Wait for startup completion, inspect application logs |
| `{"state":"STOPPING"}` / 503 | Node is shutting down | Check maintenance or service lifecycle |
| `{"state":"ERROR"}` / 500 | Application in error state | Inspect logs, DB, and shared home |
| `{"state":"MAINTENANCE"}` / 200 | Application in maintenance mode, not serving users | Follow maintenance runbook; do not block requests needed to exit maintenance |
| Empty reply | Tomcat/Bitbucket overloaded or unresponsive | Check threads/connections, node load, and logs |

The health endpoint reflects only the node's application state at query time. It does not replace checking the database, shared home, load balancer, Hazelcast, and actual Git operations.

Source: [How to monitor if Bitbucket is up and running](https://support.atlassian.com/bitbucket-data-center/kb/how-to-monitor-if-bitbucket-server-is-up-and-running/).

## 16. Checking Data Center Load Balancers and Ports

Per Bitbucket Data Center 11.0 installation documentation, standard ports include:

| Flow | Load balancer port | Node port | Protocol/mode |
| --- | ---: | ---: | --- |
| HTTP | 80 | 7990 | HTTP |
| HTTPS | 443 | 7990 | HTTP to node when TLS terminates at LB |
| SSH Git | 7999 | 7999 | TCP |
| Hazelcast node-to-node | — | 5701 | TCP/UDP per cluster config |
| Database | — | Per DB vendor/config | TCP |

### What to Check

- Does the load balancer have proper HTTP/HTTPS/SSH listeners?
- Do health checks query `/status` directly on each node?
- Are unhealthy nodes drained/removed from the pool?
- Does sticky session persistence use the `BITBUCKETSESSIONID` cookie per 11.0 documentation?
- Are HTTPS certificates and TLS termination configured properly?
- Does the SSH listener forward TCP traffic to port 7999?
- Can cluster nodes communicate with one another on Hazelcast port 5701?
- Do firewalls permit node-to-node and node-to-database traffic?

Port 5701 is for cluster communication, not Git client traffic. Never expose port 5701 to the Internet or user networks.

### Windows Check Commands

```powershell
Test-NetConnection <bitbucket-lb> -Port 443
Test-NetConnection <bitbucket-lb> -Port 7999
Test-NetConnection <node-1> -Port 7990
Test-NetConnection <node-2> -Port 7990
Test-NetConnection <node-1> -Port 5701
Test-NetConnection <db-host> -Port <db-port>
```

TCP test commands verify only the ability to open a socket to the port; they do not prove the application, authentication, or Git operations work.

Sources: [Install Bitbucket Data Center 11.0 — Load balancer](https://confluence.atlassian.com/bitbucketserver/install-bitbucket-data-center-872139817.html), [Which ports does Bitbucket Data Center listen on?](https://support.atlassian.com/bitbucket-data-center/kb/which-ports-does-bitbucket-server-listen-on-and-what-are-they-used-for/).

## 17. Data Center: HTTP/HTTPS Errors Through Reverse Proxies

Typical symptoms:

- UI returns 502/503/504.
- Browsers record 499.
- Git clone over HTTPS times out while SSH continues working.
- Errors vanish briefly after restart then recur.
- Proxy logs record `upstream timed out`, `no live upstreams`, or `connection reset`.

### How to Isolate

1. Call `/status` directly on every node.
2. Compare requests via the load balancer against direct node requests.
3. Read proxy access/error logs and `atlassian-bitbucket-access.log`.
4. Correlate request timestamps, upstream nodes, response times, and concurrent connections.
5. Check whether the load balancer misclassifies node health.
6. Inspect CPU, memory, thread pools, database latency, and shared home latency.
7. Check whether CI/CD constantly polls the REST API or `Jenkinsfile`.

Atlassian notes 502/503/504/499 errors frequently arise from high concurrent connections; CI/CD polling can generate heavy load. Where appropriate, switch continuous polling to webhooks or integration notifications, and consider REST API rate limiting.

Do not raise timeouts or restart nodes just to mask symptoms before checking upstream latency and request volume.

Source: [HTTP timeouts and errors 502, 503, 504, 499 with Bitbucket Data Center](https://support.atlassian.com/bitbucket-data-center/kb/http-timeouts-and-errors-502-503-504-499-logged-by-reverse-proxy-with-bitbucket-data-center/).

## 18. Data Center: Git SSH Errors After Migration or Upgrade

Common symptom:

```text
ssh: connect to host <bitbucket-host> port 7999: Connection refused
fatal: Could not read from remote repository.
```

Verification steps:

1. Confirm SSH access is enabled in Bitbucket.
2. Confirm the clone URL uses the SSH hostname and port published by the instance.
3. Test from the client to the load balancer's public SSH port.
4. Confirm the load balancer forwards TCP from the public port to node port 7999.
5. Check whether a reverse proxy sits on the SSH hostname or proxies only HTTP/HTTPS.
6. Confirm Bitbucket's SSH base URL matches actual topology.
7. Run `ssh -vvv` to see whether connections halt at DNS, TCP handshake, or public-key authentication.

Example:

```bash
ssh -vvv -p 7999 git@bitbucket.example.internal
```

If the load balancer listens for SSH on port 22 and forwards to 7999, inspect that forwarding rule on the load balancer. If TCP is refused at the public port, do not start by rotating SSH keys.

Sources: [Connection refused after migrating or upgrading Bitbucket](https://support.atlassian.com/bitbucket-data-center/kb/connection-refused-error-upon-running-git-ssh-operations-after-migrating-or-upgrading-bitbucket/), [Enable SSH access to Git repositories](https://confluence.atlassian.com/bitbucketserver/ssh-access-776640358.html).

## 19. Data Center: Cluster Nodes Cannot See Each Other

If a node disappears from the Clustering page or nodes see divergent memberships, check:

- Is the Bitbucket service running on every node?
- Do nodes resolve each other's hostnames/IPs consistently?
- Is Hazelcast port 5701 permitted bidirectionally between nodes?
- Did firewalls or security groups change?
- Is `hazelcast.network.multicast` or `hazelcast.network.tcpip` configured to match topology?
- Do all nodes share the same cluster name and shared home?
- Are system clocks synchronized across nodes?

Never enable both multicast and TCP/IP discovery simultaneously unless configuration explicitly requires it; follow documentation for your running version.

If each node sees only itself or a subset of the cluster, split-brain may be occurring. Avoid mass restarts or altering cluster config before verifying node membership and shared home state.

Sources: [One or more Bitbucket Data Center nodes does not start successfully](https://support.atlassian.com/bitbucket-data-center/kb/one-or-more-bitbucket-data-center-nodes-does-not-start-successfully/), [Recover missing node caused by split-brain](https://support.atlassian.com/bitbucket-data-center/kb/recover-missing-node-caused-by-split-brain-in-bitbucket-data-center/).

## 20. Data Center: Database or Shared Home Failures

If the UI reports the database is inaccessible or multiple features fail concurrently:

### Database

- Check whether the DB service is running.
- Confirm hostname/port in `bitbucket.properties`.
- Check DNS and TCP from every application node to the database.
- Check connection limits, pool exhaustion, TLS, credentials, and DB maintenance.
- Correlate DB logs with Bitbucket logs at matching timestamps.
- Ask DBAs to check replication/failover if using a database cluster.

### Shared Home

- Confirm the shared home mount is active on every application node.
- Check mount paths, permissions, owner/group, and latency.
- Check NFS/storage servers, network routes, and filesystem capacity.
- Compare the same file/path across nodes to catch divergent mounts.
- If using Mesh, inspect Mesh node connectivity and storage separately.

A successful ICMP ping to the database host does not prove the database port is open or accepting connections. Test TCP to the exact database port and inspect database service logs.

Source: [Database is not accessible — Bitbucket Data Center](https://support.atlassian.com/bitbucket-data-center/kb/when-attempting-to-access-the-url-for-bitbucket-data-center-through-a-browser-an-error-stating-the-database-as-currently-configured-is-not-accessible/).

## 21. Distinguishing Permission Errors from Connectivity Errors

Messages such as `repository not found`, `could not read from remote repository`, 401, or 403 can trick users into assuming the server is down.

| Evidence | Likely cause |
| --- | --- |
| DNS fails to resolve or TCP timeout | Network, DNS, firewall, or unresponsive host |
| TCP/TLS succeeds, HTTP 401 | Invalid or expired credentials |
| HTTP 403 | Reached service yet denied by policy/permission |
| HTTP 404 / `repository not found` | Wrong URL, missing repo, or user lacks view permission |
| SSH `Permission denied (publickey)` | Unrecognized SSH key or wrong account |
| Git push rejected while fetch succeeds | Missing write permission, branch restriction, or merge policy |
| UI loads yet API returns 429 | Rate limits or excessive request volume |
| Data Center `/status` RUNNING yet one repo fails to clone | Repository permission, Git storage, LFS, hook, or repo-specific fault |

Always verify connectivity first, then authentication and permissions. Never ask users to send passwords, API tokens, or private keys for troubleshooting.

## 22. General Runbook: Cloud vs. Client/Network?

When receiving a "Bitbucket Cloud unreachable" ticket:

### Step 1 — Verify the Service

- Open Bitbucket Cloud Status.
- Check the exact component and incident window.
- Read incident history and maintenance notices.
- If a matching incident exists, record the incident ID and monitor updates.

### Step 2 — Verify Scope

- Ask how many people are impacted.
- Test another machine on the same network.
- Test the same machine on a different network.
- Test UI, Git HTTPS, Git SSH, and API matching the failing workflow.

### Step 3 — Inspect Client/Network

- DNS and TCP 443/22.
- Proxy, VPN, firewall, IPv4/IPv6.
- TLS certificates/inspection.
- Git remote URL, URL rewrites, and credential helpers.
- Current SSH hostname and port.
- API tokens, scopes, and permissions once connectivity succeeds.

### Step 4 — Conclude and Route to the Right Team

- Cloud incident: update users and track Atlassian updates.
- Corporate network: escalate to Network/ISP with timestamps, DNS, TCP, and traceroute.
- Client workstation: escalate to Desktop/Developer Support with sanitized Git traces.
- Authentication/permissions: escalate to Workspace/Repository admins.
- If unclassifiable: submit a redacted evidence package to Atlassian Support.

## 23. General Runbook: Internal Data Center Unreachable

When receiving a "Bitbucket Data Center down" ticket:

1. Confirm whether all users or only one group/VPN/site are impacted.
2. Check internal DNS and TCP to the load balancer.
3. Check load balancer health pools and certificates.
4. Query `/status` directly on every application node.
5. Check the application service, startup/shutdown state, and `atlassian-bitbucket.log`.
6. Check `atlassian-bitbucket-access.log` and reverse proxy error logs.
7. Check database, shared home, Mesh, search, and cluster membership.
8. Check port 5701 between nodes and DB port from nodes.
9. Identify which node fails, which requests fail, and when failures began.
10. Restart/failover only per operational runbooks with owner approval; record data and cluster impacts.

If only one node is unhealthy, drain that node from the load balancer per tested health policy and investigate it independently. Never shut down the entire cluster just because a single node dropped connectivity.

## 24. Practice Scenario 1: Cloud Status Healthy Yet Office Cannot Clone

**Context:** A developer in Office A cannot clone Bitbucket Cloud over SSH. A teammate on a mobile hotspot clones cleanly. Bitbucket Cloud Status shows Git via SSH Operational.

### Investigation

1. Confirm the remote URL uses `ssh.bitbucket.org`, not legacy `bitbucket.org`.
2. Run `Test-NetConnection ssh.bitbucket.org -Port 22`.
3. Run `ssh -vvvT git@ssh.bitbucket.org`.
4. Test `ssh -4T` and `ssh -6T` to separate IPv4/IPv6.
5. If port 22 is blocked, test `altssh.bitbucket.org:443`.
6. Compare results over hotspot.
7. Ask the network team to inspect Office A's firewall, proxy, and routing.

**Expected conclusion:** If hotspot works, Cloud Status has no incident, and Office A blocks port 22, the root cause lies in the network path. Use alternate SSH 443 per policy or ask the network team to allow port 22.

## 25. Practice Scenario 2: Data Center UI Returns 502 While SSH Works

**Context:** Users cannot open PR pages; the reverse proxy logs 502/504. Git clones over SSH continue succeeding.

### Investigation

1. Query `/status` on every node via HTTP port 7990.
2. Check whether nodes were mistakenly marked down by the load balancer.
3. Read Nginx/Apache upstream timeouts and `no live upstreams` errors.
4. Correlate access logs to see which requests run slowly.
5. Check concurrent HTTP request counts and CI REST polling.
6. Check CPU, memory, thread pools, DB latency, and shared home latency.
7. Send a direct request to a healthy node to compare against the load balancer URL.

**Expected conclusion:** If direct node responses succeed while proxy requests fail, inspect LB/proxy. If nodes are also sluggish, investigate resources, DB, and request volume.

## 26. Practice Lab 3: After Data Center Upgrade, SSH Clones Fail with Connection Refused

**Context:** Data Center UI works, yet every SSH clone fails immediately on port 22.

### Investigation

1. Copy the SSH clone URL from the repository page.
2. Run `Test-NetConnection <public-host> -Port 22`.
3. Run `Test-NetConnection <public-host> -Port 7999`.
4. Check whether the load balancer forwards TCP 22 to 7999.
5. Check the SSH service/port on Bitbucket nodes.
6. Check the SSH base URL and proxy topology.
7. Review load balancer changes in the maintenance record.

**Expected conclusion:** If clients reach the public host yet the LB fails to forward to port 7999, the fault is TCP forwarding; rotating SSH keys will not help.

## 27. Self-Check Questions

1. How does Bitbucket Cloud Status differ from Data Center monitoring?
2. Why check the Git SSH component instead of only Website status?
3. Does `All Systems Operational` prove a user's ISP is working properly?
4. How do you distinguish a single-machine fault from a corporate network fault?
5. Why test the exact same operation over a mobile hotspot?
6. Which hostname does Cloud SSH use after the December 2026 change?
7. If port 22 is blocked, which alternate SSH host/port does Atlassian provide?
8. Can App passwords still be used for Cloud Git HTTPS after June 9, 2026?
9. How do HTTP 401/403 differ from TCP timeouts?
10. What does Data Center `/status` returning `RUNNING` signify?
11. Why query `/status` directly on every cluster node?
12. Which port do load balancers typically forward HTTP/HTTPS to on Bitbucket nodes?
13. What are ports 7999 and 5701 used for?
14. Why must port 5701 never be exposed to user networks?
15. Which components should be checked for HTTP 502/503/504 through a reverse proxy?
16. If SSH works while HTTPS times out, what should be inspected first?
17. If Cloud UI loads while Git push returns 403, what should be checked?
18. When should a ticket be routed to DBAs?
19. Why shouldn't Cloud IPs returned by a single `nslookup` be pinned?
20. When can you conclude a fault lies on Atlassian Cloud?

**Hints:** (1) Cloud has Atlassian-published status; DC needs internal monitoring; (2) components can fail independently; (3) no; (4) compare machines/networks; (5) isolates corporate network from client; (6) `ssh.bitbucket.org`; (7) `altssh.bitbucket.org:443`; (8) no; (9) 401/403 are HTTP responses, TCP timeout means connection failed to establish/complete; (10) node ready for requests; (11) LB can mask single-node failures; (12) 7990; (13) 7999 is SSH, 5701 is cluster communication; (14) it is internal cluster traffic; (15) proxy, LB, nodes, request concurrency, and dependencies; (16) proxy/HTTP listener; (17) tokens, write permissions, branch restrictions; (18) DB connectivity/availability/latency; (19) IPs can change; (20) a matching incident exists and multiple users/networks are impacted after ruling out local paths.

## 28. Incident Closure Checklist

### Cloud

- [ ] Checked Bitbucket Cloud Status and the exact component.
- [ ] Reviewed incident history and impact windows.
- [ ] Determined count of affected users, machines, and networks.
- [ ] Tested DNS, TCP, TLS, and proxies.
- [ ] Tested HTTPS and SSH separately.
- [ ] SSH uses hostname `ssh.bitbucket.org`.
- [ ] Tested port 22 or alternate SSH port 443.
- [ ] Checked IPv4/IPv6 if routing faults appeared.
- [ ] HTTPS Git uses an API token and proper scopes.
- [ ] Checked credential cache, remote URL, and Git rewrites.
- [ ] IP/domain allowlists pulled from current Atlassian sources.
- [ ] Logs sanitized prior to sharing.

### Data Center

- [ ] Identified user/site/node impact scope.
- [ ] Checked internal DNS, VPN, and TCP to the LB.
- [ ] Checked certificates, reverse proxy, and LB.
- [ ] Queried `/status` directly on each application node.
- [ ] Verified HTTP 7990, HTTPS 443, and SSH 7999 per topology.
- [ ] Checked port 5701 between cluster nodes.
- [ ] Checked database connectivity and shared home.
- [ ] Correlated application, access, and proxy logs.
- [ ] Checked node membership and split-brain if applicable.
- [ ] Determined root cause prior to restart/failover.
- [ ] Documented changes and post-remediation verification.

## 29. Official Atlassian References

1. [Atlassian Bitbucket Status](https://bitbucket.status.atlassian.com/) — component statuses, incidents, and maintenance for Bitbucket Cloud.
2. [Atlassian Status hub](https://status.atlassian.com/) — directory of Atlassian service statuses.
3. [Bitbucket Status incident history](https://bitbucket.status.atlassian.com/history) — past incidents and impact windows.
4. [Troubleshooting Network Issues — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/kb/troubleshooting-network-issues/) — Git mirror, network isolation, DNS, routing, and performance.
5. [Port 22 is blocked on local network](https://support.atlassian.com/bitbucket-cloud/kb/port-22-is-blocked-on-local-network/) — alternate SSH `altssh.bitbucket.org:443`.
6. [Bitbucket Cloud complains “Network is down”](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-complains-network-is-down-and-cannot-operate-commands-via-ssh/) — diagnosing IPv6 and SSH.
7. [SSH hostname change notice](https://support.atlassian.com/bamboo/kb/prepare-bamboo-data-center-repositories-for-bitbucket-cloud-ssh-hostname-change/) — migration from legacy SSH hostname to `ssh.bitbucket.org`.
8. [Using API tokens](https://support.atlassian.com/bitbucket-cloud/docs/using-api-tokens/) — Git HTTPS authentication and token scopes.
9. [IP addresses and domains to allowlist](https://support.atlassian.com/bitbucket-cloud/docs/what-are-the-bitbucket-cloud-ip-addresses-i-should-use-to-configure-my-corporate-firewall/) — hostnames, IP ranges, Pipelines, and webhook delivery.
10. [Differences administering Bitbucket Data Center and Cloud](https://support.atlassian.com/migration/docs/differences-administering-bitbucket-data-center-and-cloud/) — operational responsibility differences.
11. [Install Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/install-bitbucket-data-center-872139817.html) — load balancers, sticky sessions, ports, and cluster setup.
12. [How to monitor if Bitbucket is up and running](https://support.atlassian.com/bitbucket-data-center/kb/how-to-monitor-if-bitbucket-server-is-up-and-running/) — `/status` and health states.
13. [HTTP timeouts and errors 502, 503, 504, 499](https://support.atlassian.com/bitbucket-data-center/kb/http-timeouts-and-errors-502-503-504-499-logged-by-reverse-proxy-with-bitbucket-data-center/) — reverse proxies, request concurrency, and polling.
14. [Connection refused after migrating or upgrading Bitbucket](https://support.atlassian.com/bitbucket-data-center/kb/connection-refused-error-upon-running-git-ssh-operations-after-migrating-or-upgrading-bitbucket/) — SSH, firewalls, and load balancer forwarding.
15. [One or more Bitbucket Data Center nodes does not start successfully](https://support.atlassian.com/bitbucket-data-center/kb/one-or-more-bitbucket-data-center-nodes-does-not-start-successfully/) — cluster connectivity and Hazelcast.
16. [Database is not accessible](https://support.atlassian.com/bitbucket-data-center/kb/when-attempting-to-access-the-url-for-bitbucket-data-center-through-a-browser-an-error-stating-the-database-as-currently-configured-is-not-accessible/) — verifying database connectivity.

## Summary

To distinguish Cloud outages, network errors, and Data Center issues, start from **impact scope**, then trace the connection path. For Cloud, check the exact component on Bitbucket Status and isolate client workstations, DNS, proxies, firewalls, IPv4/IPv6, SSH, and API tokens. For Data Center, check each node's health endpoint, load balancer, reverse proxy, HTTP/HTTPS/SSH ports, cluster communication, database, and shared home. Conclude root causes only after gathering multi-layer evidence; record timestamps, hostnames, ports, HTTP statuses, and sanitized logs before escalating to the appropriate team.
