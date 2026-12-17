# Using Smart Mirroring for Distributed Teams

## 1. Objectives and Context

A development organization may work across multiple cities or countries, while the **primary Bitbucket Data Center** is deployed in only one region. When remote developers must clone multi-gigabyte repositories over high-latency WAN links, clone/fetch wait times can slow down onboarding, reviews, and CI. When multiple build agents fetch code from primary concurrently, Git traffic also competes with human web, REST API, and pull request requests.

**Smart Mirroring** lets an organization deploy one or more **mirrors** close to developers/build agents. Mirrors retain copies of selected Git repositories and automatically synchronize changes from primary. Users near a mirror can clone/fetch from a local endpoint; primary remains the place managing the Bitbucket UI, permissions, pull requests, and the authoritative repository record.

This lesson belongs to the **Data Center Operations** chapter of the **COLLABORATION_BITBUCKET** module. Learners are already familiar with Git repositories, permissions, branches, pull requests, code reviews, merge checks, webhooks, runners, and security. This lesson focuses on using Smart Mirroring to serve distributed teams and offload Git read traffic from primary.

After this lesson, you will be able to:

1. Explain Smart Mirroring, standalone mirrors, and mirror farms.
2. Distinguish primary, mirror nodes, mirror farms, load balancers, and CI agents.
3. Describe the Git synchronization flow from primary to mirror and user clone/fetch/push flows.
4. Understand why mirror authentication and authorization are delegated to primary.
5. Select appropriate projects/repositories to mirror by region and access needs.
6. Identify requirements for HTTPS, SSH, Git, OpenSSH, H2, local home, and inter-node connectivity.
7. Set up a mirror or mirror farm following safe procedures.
8. Configure Git/CI to fetch code from a mirror and write changes back to primary.
9. Monitor sync health using the `/status` endpoint, JMX, repo hashes, and webhooks.
10. Troubleshoot registration, authentication, SSH connectivity, sync, and disk-space issues.
11. Evaluate data risks, performance, cost, and operational responsibilities of mirrors.

> **Scope:** This lesson targets **self-managed Bitbucket Data Center**, not Bitbucket Cloud. Smart Mirroring requires the primary to hold a **valid Data Center license**. Dedicated Smart Mirroring documentation is published by Atlassian on version 10.5 pages; platform, Git/OpenSSH, and compatibility matrix requirements may change across releases. Before deploying, check the exact primary/mirror versions in **Supported platforms** and your target version's documentation. Example hostnames, projects, repositories, numbers, and configurations in this lesson are hypothetical.

## 2. What Problem Does Smart Mirroring Solve?

### 2.1. Challenges When Teams Are Far from Primary

Suppose primary resides in Singapore, while teams work in Hanoi, Tokyo, and Frankfurt. A large repository has long history, many branches, and binary assets. Developers in Frankfurt must pull data from primary over WAN; CI in Tokyo repeatedly clones the repository for every build. These flows can:

- Increase clone/fetch duration and pipeline queue time.
- Consume significant cross-region bandwidth.
- Increase Git processing load on primary.
- Cause CI traffic to contend for resources with developers opening PRs, reviewing code, or calling REST APIs.
- Create unpredictable load spikes when many people onboard or build concurrently.

### 2.2. How Smart Mirroring Works

The organization deploys mirrors in regions needing acceleration. Mirrors automatically synchronize selected repositories from primary. Users still visit the primary UI to browse repositories and create pull requests; in the **Clone** dialog, they pick the nearest mirror from the **Clone from** dropdown.

| Activity | Serving Endpoint | Role of Primary |
| --- | --- | --- |
| Open Bitbucket UI, view project/repository | Primary | Serves directly. |
| View pull requests, comments, reviews, merge checks | Primary | Authoritative data source and processor. |
| Clone repository | Selected mirror | Supplies metadata/delegated authentication. |
| Fetch/pull new changes | Selected mirror | Sends changes for the mirror to sync. |
| Push commits | Primary, via mirror relay/redirect if push URL points to mirror | Authoritative writer of Git refs. |
| Mirror sync | Mirror fetches from primary | Keeps repository copies consistent. |
| CI source checkout | Mirror if CI is configured to use mirror | CI still reports build status to primary via configured integration. |

**Primary benefit:** Git data is read from a location closer to users; primary focuses on collaboration workflows and write operations.

### 2.3. A Mirror Is Not a Second Primary

A mirror is a **read-only copy of repository data**. It does not provide full admin/PR interfaces like primary, does not replace the main database, and never becomes an independent Git write target. When a client pushes to a mirror URL, the mirror forwards the request to primary:

- Over **SSH**, the mirror proxies the request and opens a new SSH connection to upstream.
- Over **HTTP(S)**, the mirror redirects the request to upstream; the user must be authorized by primary.

Consequently, Smart Mirroring is not a multi-primary Git system, not standalone DR, and not a backup replacement. If primary goes offline, a mirror can still authenticate certain requests while credentials remain cached, but once cached entries expire the mirror cannot serve authenticated requests until primary recovers.

## 3. Components and Architecture Diagram

### 3.1. Components

| Component | Function |
| --- | --- |
| **Primary Bitbucket Data Center** | Stores authoritative repositories, manages users/groups/permissions, PRs, branch policies, and web UI. |
| **Standalone mirror** | A single mirror instance at a location, syncing selected repositories and serving clone/fetch. |
| **Mirror farm** | A cluster of multiple mirror nodes in the same farm, increasing serving capacity and fault tolerance in that region. |
| **Mirror farm load balancer** | Provides a shared hostname, balances HTTPS/SSH traffic, and runs health checks across mirror nodes. |
| **CI/build agents** | Run builds/tests/deployments outside the mirror; can clone/fetch from a mirror to offload primary. |
| **Network/security services** | DNS, HTTPS certificates, SSH, firewalls, NTP/time sync, monitoring, and secret management. |

### 3.2. Data Flow Diagram

~~~mermaid
flowchart LR
    subgraph PRIMARY["Primary Bitbucket Data Center"]
      P["Primary Git repositories<br/>Users, groups, permissions<br/>PR, UI, branch policies"]
    end
    subgraph REGION_A["Mirror farm - Region A"]
      LB["Mirror load balancer<br/>HTTPS + SSH/TCP"]
      M1["Mirror node 1"]
      M2["Mirror node 2"]
      LB --> M1
      LB --> M2
      M1 <--> M2
    end
    subgraph REGION_B["Standalone mirror - Region B"]
      M3["Standalone mirror"]
    end
    DEV_A["Developer / CI - A"]
    DEV_B["Developer / CI - B"]
    WEB["Browser / PR review"]
    P -->|"SSH sync + metadata"| M1
    P -->|"SSH sync + metadata"| M2
    P -->|"SSH sync + metadata"| M3
    DEV_A -->|"Clone / fetch"| LB
    DEV_B -->|"Clone / fetch"| M3
    DEV_A -->|"Push relay / redirect"| P
    DEV_B -->|"Push relay / redirect"| P
    WEB --> P
~~~

The diagram depicts conceptual relationships. A mirror farm maintains internal inter-node communication; nodes within a farm require fast peer-to-peer networking and never share home directories. A standalone mirror in another region can have its own hostname and load balancer.

### 3.3. One Regional Farm or Multiple Standalone Mirrors?

| Model | Best Fit When | Considerations |
| --- | --- | --- |
| **One standalone mirror** | One remote team, moderate load, needs a nearby clone endpoint. | A single mirror is one serving point; requires its own monitoring and capacity. |
| **One mirror farm** | One region with many developers/CI agents and high concurrent clone/fetch load. | Needs a load balancer, Hazelcast/farm communication, and spare capacity. |
| **Multiple regional mirrors/farms** | Multiple geographic regions with distinct WAN links. | Each region needs its own hostname/routing, project selection, and operations. |

Atlassian describes a mirror farm as a mirror cluster serving load within a region. A farm can span nearby locations, but peers within the same farm must communicate quickly. Across large WAN distances, consider separate regional farms rather than joining nodes across continents into one farm.

## 4. Synchronization, Authentication, and Git Read/Write Flows

### 4.1. Primary Is the Authoritative Data Source

Primary holds the authoritative copy of repositories. When refs change, primary notifies the mirror; the mirror fetches needed content and updates refs/metadata. The system retries with exponential backoff and runs a **farm vet** mechanism checking consistency between mirror and primary.

Atlassian documents that farm vet checks consistency periodically roughly every **3 minutes** in the Mirrors documentation. This is a background self-healing mechanism, not a guarantee that every commit always appears on every mirror within 3 minutes. Actual sync time depends on repository size, change volume, concurrency, network, and node load.

### 4.2. Authentication and Authorization

When a user clones/fetches from a mirror:

1. The Git client connects to the mirror via SSH or HTTPS.
2. The mirror forwards authentication/authorization details to primary.
3. Primary verifies the user/key/credential and repository access permissions.
4. The mirror serves Git data if the user is authorized.

Mirrors do not require recreating separate users, groups, or permissions. Primary's users, groups, and permissions are reflected on mirrors. This preserves a single source of truth for permissions, while also meaning mirrors depend on connectivity and the authentication cache with primary.

### 4.3. Pushes Are Forwarded to Primary

| Push Transport | Behavior |
| --- | --- |
| SSH | Mirror proxies the request and opens a new SSH connection directly to primary. |
| HTTP(S) | Mirror redirects the request upstream; user must have permissions on primary. |

Mirrors do not maintain an independent writable branch. PRs, branch restrictions, merge checks, and official audits remain on primary.

### 4.4. When Primary Is Temporarily Unreachable

Bitbucket provides authentication caching for Smart Mirroring. When primary is down, a mirror can serve authentication requests if credentials are already cached and still valid. Once credentials are absent from cache or expired, the mirror cannot serve authenticated requests until primary returns.

**Do not plan operations as though mirrors can replace primary during a primary outage.** Treat this as limited disruption mitigation for cached requests—not DR, write failover, or an availability guarantee across all functionality.

## 5. Choosing Repositories/Projects to Mirror

### 5.1. Choosing by Location and Demand

Not every project needs to be mirrored. Begin by gathering:

- Which teams are distant from primary and suffer high Git latency?
- Which repositories are large, have long history, or are cloned frequently?
- Which projects have many CI jobs continuously cloning source?
- Which repositories hold sensitive source or data-residency constraints?
- Which regions have sufficiently stable networking to primary and between mirror peers?
- Which repositories experience frequent ref updates and require high sync freshness?

Selecting a project brings its repositories into mirror scope per configuration. Admins can select individual projects or choose to mirror all projects.

### 5.2. Be Careful with the "Mirror All" Option

In the **Admin → Mirrors** UI, you can select individual projects or mirror all projects. Per Atlassian guidance, once you choose to mirror all projects, you cannot switch back to individual project selection simply by toggling a setting; changing back requires deleting the mirror and reinstalling it.

Therefore:

1. Pilot with one representative project.
2. Measure sync times, clone/fetch durations, and storage load.
3. Review data classification and access permissions.
4. Expand project-by-project as needs become clear.
5. Select mirror all only with sign-off from data owners and security owners.

### 5.3. Do Not Mirror Arbitrary Git Servers

Smart Mirroring only mirrors repositories from a **primary Bitbucket Data Center**. It cannot directly mirror Git repositories from GitHub, GitLab, or a non-Bitbucket Git server. For those needs, evaluate alternative migration/mirroring tools and separately manage permissions, sync schedules, conflicts, and data provenance.

## 6. Pre-Deployment Requirements

### 6.1. Licensing and Versions

- Primary must have a **valid, active, up-to-date Bitbucket Data Center license**.
- Primary does not have to be a multi-node application cluster; a single-node Data Center instance can still use Smart Mirroring if licensing and other requirements are met.
- Mirrors do not require a separate Data Center license per Atlassian's FAQ; valid licensing is checked on primary.
- Primary and mirrors must run supported versions listed in the compatibility matrix.

Smart Mirroring documentation notes generation-based version constraints—for example, mirror 6.7+ cannot point to a primary older than 6.7; mirror 8.13+ cannot point to a primary older than 8.13; mirror 9.0+ cannot point to a primary older than 9.0. These are documented thresholds, not advice to pick arbitrary versions. Verify the exact release compatibility matrix before upgrading primary or mirrors.

### 6.2. HTTPS and SSH Are Mandatory

Primary and all mirrors must have **HTTPS with valid TLS certificates** signed by a trusted CA and unexpired. The setup wizard will not proceed if primary or a mirror lacks valid HTTPS configuration.

Primary must enable **SSH access to Git repositories**, because mirrors sync Git from primary over SSH; HTTP/HTTPS cannot replace this synchronization channel.

### 6.3. Ports and Network Flows

| Source | Destination | Default Port | Purpose |
| --- | --- | ---: | --- |
| Mirror node | Primary | TCP 443 | HTTPS/API/metadata and secure connections. |
| Mirror node | Primary | TCP 7999 | Upstream SSH Git synchronization. |
| Primary | Mirror node / farm load balancer | TCP 443 | HTTPS connections to mirror. |
| Developer/CI | Mirror endpoint | TCP 443 | HTTPS clone/fetch. |
| Developer/CI | Mirror endpoint | TCP 7999 | SSH clone/fetch if SSH is enabled via LB. |
| Farm node | Farm node peers | Per cluster config | Internal Hazelcast/farm communication. |

The ports above are reference defaults from the installation guide; verify actual SSH/HTTPS settings and ports. Firewalls should permit only required sources/destinations. Do not open SSH sync or peer communication to the internet merely for "easy connectivity."

### 6.4. Git, OpenSSH, and Database on Mirrors

- Mirror farm documentation cites a minimum Git of **2.11.1**, though the target version's platform matrix may require newer Git; use the version supported for that release.
- Mirrors require an OpenSSH client to fetch from primary. For Bitbucket 7.9+, documentation requires OpenSSH **7.2 or higher** to avoid repository sync failures.
- Each mirror uses an **internal H2 database** by design; do not configure an external database for a mirror. Atlassian warns that using an external database degrades performance significantly.
- Mirrors need adequate CPU, RAM, disk I/O, and network to handle peak load. Do not undersize a mirror host simply because it does not run the PR UI.

### 6.5. Storage and Time Synchronization

- Each mirror is an independent Bitbucket instance with its own home.
- Do not share a mirror home with primary, another mirror, or another node in the same farm.
- Prefer local disk for each mirror node's home rather than shared NFS.
- Avoid ephemeral storage without a rebuild procedure; if all local data is lost, the mirror may lose authentication with primary and require reinstallation.
- Synchronize clocks across primary/mirrors/farm nodes via NTP or equivalent. JWTs and secure transactions can fail under clock skew.

## 7. Installing a Standalone Mirror

The steps below represent a conceptual workflow per Atlassian documentation. Execute only in authorized environments with a change window and administrative privileges.

### 7.1. Preparation

1. Confirm primary is running Bitbucket Data Center with a valid license.
2. Confirm primary and mirror hold valid HTTPS certificates.
3. Enable SSH access on primary.
4. Open mirror → primary HTTPS/SSH and primary → mirror HTTPS network flows.
5. Provision suitable local storage, CPU/RAM, and OpenSSH/Git.
6. Choose a stable mirror hostname/DNS reachable by both primary and target-region developers.
7. Select a pilot project to mirror.

### 7.2. Installing the Mirror

Run the Bitbucket installer and select **Install a new mirror**. If installing from an archive, stop before starting and set mirror mode in the configuration file:

~~~properties
application.mode=mirror
~~~

The configuration path is typically `BITBUCKET_HOME/shared/bitbucket.properties` on the mirror. Never share `BITBUCKET_HOME` with primary or another mirror.

### 7.3. Configuring HTTPS and Starting Up

1. Install the mirror certificate on the reverse proxy or Tomcat per security guidance.
2. Enforce secure access/HTTPS.
3. Confirm primary also uses HTTPS with a valid CA.
4. Start the Bitbucket mirror service per OS instructions.
5. Open the mirror's full HTTPS URL in a browser to run the setup wizard.

### 7.4. Entering Mirror Details

The setup wizard prompts for:

| Field | Meaning |
| --- | --- |
| **Mirror name** | A recognizable name, e.g., Hanoi Engineering Mirror. |
| **Mirror base URL** | The public/internal URL used by users and primary to reach the mirror. |
| **Primary server URL** | The HTTPS URL of the primary Bitbucket Data Center. |

**The Mirror base URL is locked upon submitting the setup wizard and cannot be edited directly afterward.** Verify DNS, hostname, certificates, and primary's ability to reach the URL before submitting. If entered incorrectly, documentation instructs stopping the mirror, wiping its home directory, and reinstalling—a destructive change to local mirror data.

For automated installs, initial properties can be supplied in `BITBUCKET_HOME/shared/bitbucket.properties`:

~~~properties
application.mode=mirror
setup.displayName=Hanoi Engineering Mirror
setup.baseUrl=https://mirror-hanoi.example.internal
plugin.mirroring.upstream.url=https://bitbucket-primary.example.internal
plugin.mirroring.upstream.type=server
~~~

Setup properties apply only during initial bootstrap of a brand-new mirror; they cannot be used to rename the hostname after the mirror is configured.

### 7.5. Authorizing the Mirror on Primary

1. After mirror setup, the system directs the admin to log in to primary.
2. On primary, navigate to **Admin → Mirrors**.
3. Verify the mirror/farm ID shown on primary matches the ID at the mirror's base URL.
4. Authorize only mirrors managed by the organization that have passed security review.
5. Select projects to mirror.
6. Monitor sync status until repositories become selectable in the Clone dropdown.

An authorized mirror holds a trust relationship with primary and stores copies of selected projects/repositories. Manage mirrors with security standards equivalent to primary.

## 8. Installing a Mirror Farm

### 8.1. When Is a Farm Needed?

A standalone mirror suffices for moderate load needing a single endpoint near developers. A farm deploys multiple mirror nodes behind a load balancer to serve heavy clone/fetch traffic, especially when many CI agents run concurrently within a region.

### 8.2. Farm-Specific Requirements

- One **dedicated load balancer per mirror farm**.
- One shared hostname for the farm; mirror configuration and load balancer must share the exact hostname.
- Valid HTTPS certificate on the farm endpoint.
- Load balancer supporting HTTPS for web traffic and TCP for SSH traffic.
- Mirror nodes in the same farm must communicate rapidly with one another.
- Each node has its own home directory on local disk; never use shared NFS/home across farm nodes.
- Nodes use Hazelcast/farm communication per cluster instructions.
- Mirror farms require sufficient CPU/RAM/disk I/O and network for peak loads.

The load balancer can use session affinity via the `BITBUCKETSESSIONID` cookie; documentation also notes configuring `hazelcast.http.sessions=replicated` to avoid needing sticky sessions. Choose a mechanism suited to your version and verify it in staging.

### 8.3. Configuring the First Node

Install Bitbucket on the first node and select **Install a new mirror**. Before starting, configure initial properties:

~~~properties
application.mode=mirror
setup.displayName=Europe Mirror Farm
setup.baseUrl=https://mirror-eu.example.internal
plugin.mirroring.upstream.url=https://bitbucket-primary.example.internal
~~~

Next, configure Hazelcast so mirror nodes in the farm can discover and communicate with one another. Follow cluster setup instructions for the exact version; never guess multicast, discovery, or ports.

### 8.4. Adding Subsequent Nodes

1. Install a new mirror on another host.
2. Use the exact same farm display name, base URL, and upstream URL.
3. Configure the node to join the right Hazelcast/farm cluster.
4. Use a separate local home.
5. Start the node.
6. Verify the node has joined the farm and the load balancer health check picks it up.

If properties mismatch, the node may fail to join the existing farm or form a separate farm. If converting a standalone mirror into a farm node, Atlassian requires deleting the old mirror first and reinstalling it as a farm node.

### 8.5. Authorizing the Farm and Selecting Projects

Once the farm is installed, a request appears on primary. Go to **Admin → Mirrors**, verify the farm ID, and click **Authorize**. Then select projects or mirror all projects.

**Do not select mirror all during a pilot** if the organization has not finalized its data scope policy. Choosing mirror all cannot be reverted to individual project selection without deleting and reinstalling the mirror/farm.

## 9. Developer Clone/Fetch from a Mirror

### 9.1. Selecting a Mirror in the UI

1. Open the repository in the primary Bitbucket Data Center UI.
2. Click **Clone**.
3. Under **Clone from**, choose the nearest or regionally appropriate mirror.
4. Choose SSH or HTTPS.
5. Copy the displayed URL and clone using Git/Sourcetree/compatible client.

Hypothetical SSH URL example:

~~~bash
git clone ssh://git@mirror-hanoi.example.internal:7999/PROJ/checkout-api.git
~~~

Hypothetical HTTPS URL example:

~~~bash
git clone https://mirror-hanoi.example.internal/scm/proj/checkout-api.git
~~~

Always copy the actual path from the repository's Clone button; do not manually assemble URLs from examples if your organization's base URL, context path, or SSH port differs.

### 9.2. Fetching from Mirror and Pushing to Primary

Mirrors serve clones/fetches. When pushing, Smart Mirroring routes requests back to primary. Two operational patterns exist:

**Option 1 — Push via mirror URL:** Bitbucket relays SSH pushes to primary or redirects HTTP(S) pushes upstream per protocol. The user must still hold permissions on primary.

**Option 2 — Set an explicit push URL to primary:** If team workflows prefer explicit visibility of read/write endpoints, keep the fetch URL on the mirror and set the push URL to primary:

~~~bash
# Check current remotes
git remote -v

# Keep fetch using the cloned mirror URL
# Change only the push URL to the primary URL from primary's Clone dialog
git remote set-url --push origin ssh://git@bitbucket-primary.example.internal:7999/PROJ/checkout-api.git

# Re-verify both URLs
git remote -v
~~~

Once configured, `origin` displays distinct fetch and push URLs, making it explicit that data is read from the mirror and written to primary.

### 9.3. Verifying Clone/Fetch

In a lab repository:

~~~bash
git remote -v
git ls-remote origin
git fetch origin
git branch -r
~~~

Compare primary and mirror refs within the same timeframe. If primary just received a new commit, wait for mirror sync to finish before concluding the mirror is out of date.

## 10. Using Smart Mirroring for CI/CD

### 10.1. Offloading Clone/Fetch Load to Mirrors

CI routinely clones/fetches repositories on every build. When many agents clone a large repo simultaneously, a mirror farm absorbs Git read traffic and relieves load on primary.

Example:

~~~text
Jenkins agent in Hanoi
  -> Git clone/fetch from mirror-hanoi
  -> Run build/tests on Jenkins agent
  -> Report build status back to primary Bitbucket
  -> Pull requests and reviewers still work on primary
~~~

A mirror is not a build runner. Jenkins/Bamboo/CI engines remain responsible for executing pipelines, managing artifacts, credentials, and deployments.

### 10.2. Organizing CI by Region

- Configure CI agents to use the appropriate mirror clone URL.
- Prevent agents in one region from accidentally cloning from a mirror in a distant region.
- Monitor concurrency, sync lag, and disk I/O on the mirror farm.
- Separate clone/fetch load from push/release operations.
- If a build must commit/tag, direct write operations to primary per policy.
- Use the **mirror synchronized** webhook if triggering jobs once repositories finish syncing to the mirror.

### 10.3. Do Not Build Against Unsynchronized Data

Jobs requiring the latest source must track exact revision/commit SHAs and mirror status. If a pipeline triggers immediately after a push before the mirror syncs, the job may check out an older revision. Mitigations include:

1. Mirror synchronized webhooks/events per documentation.
2. Build status/revision correlation by commit SHA.
3. Bounded retries if the SHA has not yet appeared.
4. Controlled fallback to primary for builds needing strict freshness.

Never rely on a fixed delay like `sleep 30` seconds as the primary sync mechanism; sync duration depends on repository size and load.

## 11. Git LFS and Functional Boundaries

### 11.1. Git LFS

Smart Mirroring supports Git LFS. When an LFS object is first requested from a mirror, the object streams to the user and caches on the mirror for subsequent downloads. This balances performance and capacity: frequently accessed files speed up, while rarely used LFS history need not be proactively pre-synced in full.

Thus, when sizing storage:

- Include mirrored Git repository data.
- Account for LFS cache growth by usage.
- Monitor disk usage/eviction policies per supported configuration.
- Do not assume all historical LFS objects are already present on a mirror immediately after initial sync.

### 11.2. What Mirrors Do Not Provide

| Capability | Where It Runs |
| --- | --- |
| Web UI, project/repository administration | Primary |
| Pull requests, comments, approvals, merge checks | Primary |
| Branch permissions and user/group management | Primary |
| Git clone/fetch read traffic | Mirror |
| Push commits/tags | Primary, optionally relayed/redirected via mirror |
| Marketplace apps | Not installed on mirrors; apps run on primary if supported |
| CI build/test/deploy | Separate Bamboo/Jenkins/CI service |
| Artifact storage and release metadata | CI/artifact system or primary integration per design |
| Primary backup/DR | Separate backup/DR platform |

Mirrors lack a PR interface and do not replace primary's full database/application state.

### 11.3. Do Not Use Smart Mirroring for Non-Bitbucket Git Sources

Smart Mirroring cannot directly mirror repositories from non-Bitbucket servers. If you need to sync GitHub/GitLab/other Git servers, use suitable migration or mirroring solutions; never point the upstream URL to an arbitrary Git server.

## 12. Monitoring and Verifying Consistency

### 12.1. Overall Health Monitoring

Monitor a mirror farm across at least four layers:

1. **Node health:** application running, node joined farm, load balancer backends healthy.
2. **Sync health:** incremental/snapshot sync durations, queues/backlogs, repository consistency.
3. **Resource health:** CPU, memory, disk space, I/O, network throughput, and latency.
4. **User experience:** clone/fetch duration, authentication failures, CI queue time, and mirror fallbacks.

### 12.2. `/status` Endpoint

Load balancers can call `/status` to check mirror node state. Per monitoring documentation:

- HTTP 200 is returned when the node is in the `SYNCHRONIZED` state.
- If no nodes are `SYNCHRONIZED`, by default the endpoint may also return 200 for `BOOTSTRAPPED`, `BOOTSTRAPPING`, or `METADATA_SYNCHRONIZED`.
- Setting `plugin.mirroring.strict.hosting.status=true` restricts HTTP 200 strictly to nodes in the `SYNCHRONIZED` state.

**Use strict status deliberately:** Atlassian notes you must ensure at least one mirror node remains reachable from upstream. Load balancer rules checking only 200/503 without understanding states can prematurely eject bootstrapping nodes or impede farm initialization.

Common states:

| State | Meaning |
| --- | --- |
| STARTING | Bitbucket application is starting. |
| STOPPING | Application is stopping. |
| BOOTSTRAPPING | Mirror component has started. |
| BOOTSTRAPPED | Mirror joined the cluster; may be awaiting initial admin authorization. |
| METADATA_SYNCHRONIZED | Project/repository metadata synced and Git repository sync has started. |
| SYNCHRONIZED | Initial set of projects/repositories configured for the farm has synced. |
| ERROR | Error starting the node. |

Illustrative response example:

~~~json
{
  "state": "SYNCHRONIZED",
  "nodeCount": "3"
}
~~~

Note: `SYNCHRONIZED` indicates the initial project/repository set has synced; if new projects/repositories are added later, do not rely solely on this status to confirm every newly added repository has finished syncing. Use events, sync metrics, and repo-hash checks to verify.

### 12.3. JMX Metrics

Atlassian recommends tracking:

- Hosting tickets on mirror nodes.
- Mirror hosting tickets on primary.
- Incremental sync time.
- Snapshot sync time.
- Disk space, CPU, and memory.

Timers/counters help distinguish:

- Slow repository sync from primary to farm.
- Slow ref change propagation among mirror nodes.
- Failed or timed-out farm operations.
- Slow project/repository metadata sync.
- Farm vet taking excessive time to detect and repair inconsistencies.

Remote JMX access must be protected by network restrictions, authentication, and TLS per monitoring policy; never open JMX to the internet.

### 12.4. Repo Hashes and Consistency

Primary and mirrors expose endpoints:

~~~text
GET /rest/mirroring/latest/repo-hashes
GET /rest/mirroring/latest/repo-hashes/content
GET /rest/mirroring/latest/repo-hashes/metadata
~~~

Endpoints return hashes per repository:

- **content hash:** digest of Git repository content.
- **metadata hash:** digest of Bitbucket metadata associated with the repository, such as repository name.

When comparing, check only projects/repositories within mirror scope. JSON element ordering can differ, so sort by project/repository ID before diffing. This endpoint also underpins the farm vet mechanism that automatically detects/repairs certain inconsistencies, such as missed sync events.

Do not poll `repo-hashes` continuously on production just for dashboards without assessing load; computing content hashes can touch all repositories and take considerable time on large instances.

### 12.5. Mirror Synchronized Webhook

The **mirror synchronized** webhook can trigger builds as soon as a repository finishes syncing to a mirror, while also serving as a monitoring signal for repositories in the farm. When using it:

- Validate event payloads and repository/commit SHAs.
- Ensure receivers verify the event source using configured security mechanisms.
- Design for idempotency so retries do not spawn duplicate builds.
- Do not treat successful webhook delivery as proof the build completed.
- Log event timestamp, clone timestamp, and the actual SHA used by the build.

## 13. Security and Governance of Mirror Data

### 13.1. Mirrors Hold Real Source Code

Mirrors hold copies of selected repositories. Even though they only serve clones/fetches, this data can include private source, configurations, commit history, sensitive files, and cached Git LFS content. Apply controls equivalent to primary:

- Encrypt disks/storage per organizational policy.
- Restrict admin access across OS, Bitbucket, and load balancers.
- Protect TLS certificates and private keys.
- Restrict SSH/HTTPS ingress/egress via network policy.
- Patch OS, Git, OpenSSH, Java, and Bitbucket per supported platforms.
- Monitor logins, network access, disks, and admin actions.
- Do not place mirrors on hosts shared with untrusted workloads.

### 13.2. Trust Between Primary and Mirror

Mirrors are authorized by an admin on primary. An authorized farm holds trust to access projects/repositories on primary via Smart Mirroring; admins then choose which project scope to mirror. Authorize only farms/instances under organizational control.

Because auth/permissions delegate to primary:

- User/group/permission changes on primary apply to mirrors.
- Mirrors lack independent user management for admins to loosen permissions quickly.
- Never allow unrestricted network access to mirrors merely because mirrors lack a web UI.
- Users still require appropriate permissions on primary to clone/fetch private repositories.

### 13.3. HTTPS and SSH

- HTTPS must use valid, unexpired certificates signed by a trusted CA.
- SSH must be enabled on primary so mirrors can fetch/sync.
- Open SSH 7999 from mirrors to primary if using the default port; restrict to mirror source IPs.
- Primary requires HTTPS reachability to mirrors.
- For farms, load balancers must properly secure HTTPS and TCP/SSH.
- Never disable TLS validation or use untrusted self-signed certificates to bypass setup checks.

### 13.4. Local Data and Ephemeral Storage

Mirrors share neither filesystems nor databases with primary. Each mirror/farm node stores its own data. If ephemeral storage is used and all local data is lost, the mirror may lose authentication with primary and require reinstallation. Therefore:

- Use suitable persistent local disks.
- Maintain reinstall/re-authorize/re-sync runbooks for node data loss.
- Protect mirror homes and backup/configuration per policy.
- Never copy a home directory from one mirror to another to clone a farm node unless following an Atlassian-supported procedure.
- When decommissioning a mirror, properly revoke/remove it on primary and purge local data per data-retention policy.

### 13.5. Risks of "Mirror All"

Selecting mirror all can replicate source code from many departments into regions where the organization has never previously stored data. Before expanding:

1. Classify repositories by sensitivity/data residency.
2. Identify legal jurisdictions and infrastructure providers hosting mirrors.
3. Audit who can access mirror hosts, storage, and backups.
4. Review where Git LFS objects are cached.
5. Obtain project selection sign-off from data owners/security.
6. Document retention durations and data wiping procedures on decommission.

## 14. Capacity Planning and Performance

### 14.1. Estimating Load

Gather data before provisioning nodes:

- Total size of selected Git repositories.
- Growth rate and object/ref churn.
- Concurrent developer clones/fetches.
- Number of CI agents and build concurrency.
- Packfile sizes and ratio of incremental fetches to full clones.
- Request frequency for Git LFS objects.
- Bandwidth/latency between mirror–primary and across farm nodes.
- Mirror host CPU, RAM, disk IOPS, and network.

Do not use Bitbucket user count as the sole sizing variable. 100 CI agents cloning concurrently generate completely different load than 100 developers fetching a few times a day.

### 14.2. Prioritizing Mirror Placement

A mirror delivers value when the network path from users to the mirror is substantially better than the path to primary. Evaluate:

- RTT/latency, packet loss, and throughput between developers/CI and the mirror.
- RTT/throughput from the mirror back to primary for sync.
- Peer network latency across nodes within the same farm.
- DNS resolution and routing of the mirror hostname.
- Regional load balancer failover capability.

Do not place a mirror close to primary yet far from target users; the goal is reducing Git read time for distributed teams.

### 14.3. Storage Sizing

Mirrors must store selected repository data plus on-demand LFS caches. Budget for:

- Current Git repository data.
- Growth over time and history churn.
- LFS cache based on usage.
- Temporary space for snapshot/incremental syncs.
- Headroom for rebuilds/resyncs after errors.
- Log retention and the operating system.

Within a farm, each node has dedicated local storage by design. Do not assume nodes share a common disk pool; size capacity and IOPS per node according to farm/replication mechanics.

### 14.4. Controlled Optimization

- Use a mirror farm to scale clone/fetch load horizontally.
- Choose targeted project scopes instead of mirroring everything unnecessarily.
- Place CI agents near mirrors and use regionally matching clone URLs.
- Monitor incremental/snapshot sync latency and queues.
- Never tune `plugin.mirroring` properties arbitrarily; changing concurrency/intervals can spike CPU, primary SCM load, and network load.
- Test every configuration change in staging before rollout.

## 15. Operations, Upgrades, and Changes

### 15.1. Daily Checks

- Verify mirror/farm nodes are online and load balancer health is green.
- Monitor `/status` and `SYNCHRONIZED` state.
- Check sync latency, snapshot/incremental queues, and JMX.
- Monitor CPU, memory, disk, IOPS, and network.
- Compare clone/fetch durations in mirrored regions.
- Check auth/SSH/TLS errors and synchronized webhooks.
- Monitor primary load before/after shifting CI traffic.

### 15.2. Adding Projects or Repositories

When adding a project to scope:

1. Admin adds the project under **Admin → Mirrors**.
2. The mirror receives metadata and starts syncing Git repositories.
3. Monitor queues and sync status for the new project.
4. Verify the Clone dropdown displays the mirror.
5. Test clone/fetch with an authorized user and verify commit SHAs.
6. Update CI agents/routing if needed.

Do not rely solely on the initial `SYNCHRONIZED` state, as it may not reflect newly added projects afterward.

### 15.3. Upgrading Primary and Mirrors

Before upgrading:

- Check version compatibility between primary and all mirror nodes.
- Verify Git/OpenSSH/Java/platform requirements.
- Read release notes, upgrade notes, and known issues regarding Smart Mirroring.
- Check mirror farm health and sync lag prior to the change.
- Plan primary/mirror upgrade order per version documentation.
- Test clone/fetch/push relay and webhooks after the change.

Do not assume primary and mirrors must always match versions identically; Atlassian allows certain mismatched versions within the compatibility matrix. Conversely, never assume any arbitrary version pair is compatible.

### 15.4. Decommissioning a Mirror

1. Identify which developers/CI jobs use the mirror endpoint.
2. Shift routing to another mirror or primary.
3. Wait for running jobs to complete.
4. Remove the node from the load balancer.
5. Remove/deauthorize the mirror/farm per version administration guidance.
6. Revoke unused DNS/certificates/SSH/network rules.
7. Wipe local data per retention/security policy.
8. Update inventories, monitoring, and CI configurations.

Do not delete the home directory or VM before confirming the mirror was cleanly removed from primary/farm.

## 16. Troubleshooting Common Issues

| Symptom | Possible Cause | How to Check/Resolve |
| --- | --- | --- |
| Mirror registration fails, primary returns **409 Conflict** | Primary lacks a valid Data Center license or license is unrecognized. | Verify primary license and subscription status; Smart Mirroring is a Data Center feature. |
| Setup wizard reports invalid HTTPS | Expired certificate, untrusted chain, primary URL missing `https://`, or misconfigured reverse proxy. | Check TLS chain, hostname/SAN, expiry, and Base URL; do not bypass validation. |
| Farm node fails to join farm | Mismatched Hazelcast discovery/peer communication, differing hostname/properties, or blocked network. | Compare farm config, local home, hostname, and peer networking. |
| Mirror admin panel spins indefinitely | User→mirror or primary→mirror request failed; JWT expired due to clock skew. | Capture HAR/browser console; check 401s and NTP sync between primary/mirror. |
| Mirror authorized yet fails to sync | SSH blocked, primary SSH disabled, or wrong SSH base URL/port. | From mirror, test connectivity to primary HTTPS 443 and SSH 7999; test Git connectivity in an authorized environment. |
| Clone dropdown omits mirror | Project not selected for mirroring, mirror not synced, or invalid base URL. | Check Admin → Mirrors, project scope, `/status`, and mirror synchronized state. |
| Repository metadata exists, Git objects missing | Mirror created repo metadata, but fetch failed to retrieve data. | Check SSH from mirror to primary, permissions/service logs, and sync queue. |
| Clone from mirror gets 401/403 | Invalid user credentials, missing permission on primary, or expired auth cache while primary is unreachable. | Verify user/key/permissions on primary; restore primary connectivity. |
| Push via HTTPS mirror rejected | Redirected to primary, yet user lacks upstream permission or credentials weren't sent/delegated properly. | Verify push URL/credentials and write permissions on primary. |
| SSH push relay fails | Mirror cannot open SSH connection to primary or wrong primary SSH host/port. | Check SSH service, base URL, port, and firewall. |
| `/status` returns 200 yet new repository cannot be cloned | Endpoint may accept `BOOTSTRAPPED`, `BOOTSTRAPPING`, or `METADATA_SYNCHRONIZED`; status does not guarantee new repos synced. | Check project/repository sync status, webhooks, and repo hashes. |
| Slow farm sync | Large repos, heavy ref churn, slow upstream/peer network, low CPU/disk I/O, or overloaded queue. | Compare JMX incremental/snapshot timers, hosting tickets, disk/CPU/network, and primary load. |
| Repository content hash differs from primary | Missed event, sync queue backlog, or mirror currently repairing. | Wait for farm vet/repair, check `repo-hashes` and logs; do not manually edit Git objects on the mirror. |
| Slow initial LFS download | LFS object streamed for the first time without local cache on mirror. | Monitor LFS traffic/storage; subsequent requests can hit local cache. |
| Mirror loses all local data | Ephemeral disk/host replaced or home deleted; auth relationship may break. | Reinstall mirror, re-authorize, and resync per runbook; do not copy home from another mirror. |
| Mirror node runs out of disk | Git data/cache/logs grew or sync snapshots needed temp space. | Expand storage, manage logs/cache per guidance; do not manually delete repository objects. |
| CI build runs against stale commit | Job cloned before mirror received the ref update. | Correlate commit SHA, await `mirror-synchronized` event, or fall back to primary for freshness-critical jobs. |

### 16.1. Checking Networking from a Mirror

From the mirror host, verify:

~~~bash
# Check primary HTTPS endpoint (use lab environment hostname)
curl -I https://bitbucket-primary.example.internal

# Check SSH port connectivity to primary
nc -vz bitbucket-primary.example.internal 7999

# Inspect repository refs via primary/mirror to compare
git ls-remote ssh://git@bitbucket-primary.example.internal:7999/PROJ/repo.git
git ls-remote ssh://git@mirror-hanoi.example.internal:7999/PROJ/repo.git
~~~

Commands above are examples for Linux/Unix-like shells; adjust hostname, project/repository path, and SSH port per environment. `curl -I` only checks basic HTTP response and does not prove mirror sync succeeds. `nc` may not be installed; use organization-approved network tools.

### 16.2. Collecting Logs Safely

- Inspect mirror and primary logs around the sync timestamp.
- On Bitbucket 9.5+, debug/profiling can be toggled via the UI per documentation; some versions support REST logging settings.
- On older versions, logging properties may require restarts and may not exist across all versions.
- Capture HAR/browser console when troubleshooting mirror admin panel issues.
- Redact tokens, JWTs, sensitive usernames, private URLs, and source data before sharing logs.
- Disable debug/profiling after investigation to avoid unnecessary log volume and I/O overhead.

Do not raise multiple timeout/thread/queue properties simultaneously to see if errors vanish; adjust one variable at a time in a controlled manner and record baselines.

## 17. Case Study: Development Teams Across Three Regions

### 17.1. Hypothetical Context

A company runs primary in Singapore with three teams:

| Team | Region | Profile |
| --- | --- | --- |
| Core platform | Singapore | Uses primary, reviews and merges many PRs. |
| Product engineering | Hanoi | Clones/fetches large repositories; CI agents spike during peak hours. |
| Release engineering | Frankfurt | Must clone multiple repositories and download LFS assets. |

The `payments-platform` repository has deep history; CI in Hanoi repeatedly performs fresh clones for build matrices.

### 17.2. Proposed Design

1. Keep primary in Singapore managing PRs, permissions, and pushes.
2. Build a standalone pilot mirror in Hanoi.
3. Measure clone/fetch times and sync lag over two weeks.
4. If clone concurrency exceeds single-node capacity, expand into a mirror farm with a dedicated load balancer.
5. Deploy a separate mirror in Frankfurt if network latency to the Hanoi farm is insufficient.
6. Mirror only `payments-platform` and dependent projects approved by data owners.
7. Point Hanoi CI agents to the Hanoi mirror clone URL.
8. Keep build status, PRs, and merge checks on primary.

### 17.3. Before and After Metrics

| Metric | Before Mirror | After Mirror | Evaluation Method |
| --- | --- | --- | --- |
| Median full clone time | Measure baseline | Re-measure on same repo/agent | Compare across identical network windows. |
| Fetch time | Measure baseline | Re-measure | Check incremental fetches. |
| Mirror sync lag | N/A | Measure p50/p95 | Track JMX and event timestamps. |
| Primary Git CPU/IO | Measure baseline | Re-measure | Confirm read load decreases. |
| CI queue/build time | Measure baseline | Re-measure | Separate clone time from test/runtime. |
| Mirror disk usage | N/A | Track growth | Include Git data and LFS cache. |

Do not fabricate performance numbers. The goal is measuring under identical conditions and proving the mirror improves Git read flows without introducing excessive sync lag.

### 17.4. Risks and Decisions

- If Frankfurt lacks fast peer networking to the Hanoi farm, deploy a standalone mirror or separate farm.
- If a project contains data prohibited from cross-region replication, exclude it from mirror scope.
- If CI requires a new commit SHA immediately post-push, use primary or wait for the `mirror synchronized` event.
- If primary goes down, mirrors do not replace the PR UI and do not guarantee write operations; invoke the primary DR plan separately.

## 18. Hands-on Exercise: Designing and Verifying Smart Mirroring

### 18.1. Lab Objective

Design and test a mirror for a distributed team using hypothetical data:

~~~text
Primary: https://bitbucket-primary.lab.example
Mirror: https://mirror-hanoi.lab.example
Project: DEVTOOLS
Repository: sample-monorepo
Protocol: SSH
Git user: lab-developer
Data: synthetic code, no secrets
CI agent: hanoi-ci-01
Expected writes: primary only
~~~

Use only a licensed Bitbucket Data Center lab with appropriate admin privileges. If no lab environment is available, complete via diagrams, mock configs, and tabletop review; record `NOT RUN` for unexecuted steps. Never install mirrors in production or alter real licenses/networks/firewalls without change approval.

### 18.2. Part A — Checking Prerequisites

1. Confirm primary is Bitbucket Data Center with a valid license.
2. Confirm primary SSH is enabled.
3. Verify primary/mirror HTTPS certificate chains, hostnames, and expiry.
4. Test network from mirror to primary on TCP 443 and 7999.
5. Test primary to mirror HTTPS.
6. Check Git/OpenSSH/platform versions against the supported matrix.
7. Confirm mirror has dedicated local home, local disk, and internal H2 database.
8. Record primary/mirror versions and compatibility evidence.

### 18.3. Part B — Installing a Standalone Mirror

1. Run the installer and select **Install a new mirror** in the lab.
2. Configure HTTPS and secure access.
3. Open the setup wizard using the designated FQDN.
4. Enter Mirror name, Mirror base URL, and Primary server URL.
5. Submit and record the configuration.
6. On primary, open **Admin → Mirrors**, verify the mirror ID, and click Authorize.
7. Select project `DEVTOOLS`.
8. Wait for metadata and Git repositories to sync.

Never use real projects holding sensitive source. If an incorrect Base URL is entered in the wizard, document the documented recovery method rather than wiping data in a shared environment.

### 18.4. Part C — Testing Clone/Fetch/Push

1. Open `DEVTOOLS/sample-monorepo` on primary.
2. Click Clone and select the Hanoi mirror under **Clone from**.
3. Clone using the UI-generated SSH URL.
4. Run `git remote -v` to record fetch/push URLs.
5. Run `git ls-remote` and `git fetch`.
6. Compare refs/commit SHAs between primary and mirror.
7. On a lab branch, create a harmless commit and push to primary per approved procedure.
8. Confirm the commit appears on primary, then verify the mirror receives the ref update.

Do not push to protected branches or production repositories.

### 18.5. Part D — Testing a Farm

If a sandbox farm is available:

1. Create a dedicated load balancer with HTTPS certificate and TCP SSH support.
2. Configure sticky sessions or replicated sessions per version guidance.
3. Install the first node and configure Hazelcast/farm properties.
4. Install the next node with matching farm identity and separate local home.
5. Authorize the farm on primary.
6. Add the pilot project and check the Clone dropdown.
7. Check load balancer `/status` and `nodeCount`.
8. Simulate an unhealthy node in sandbox and verify the LB stops routing traffic to it.

Never convert a production standalone mirror into a farm by reusing its home directory without following the documented remove/reinstall procedure.

### 18.6. Part E — Monitoring and Consistency

1. Collect JMX metrics for incremental/snapshot sync times, hosting tickets, and CPU/RAM/disk.
2. Monitor `/status` state.
3. Compare `repo-hashes` content/metadata between primary and mirror.
4. Verify the `mirror synchronized` webhook fires when repositories finish syncing.
5. Record commit SHA, event time, clone time, and sync lag.
6. If hashes diverge, inspect queues/logs and await farm vet/repair before concluding a rebuild is needed.

### 18.7. Part F — Tabletop Failure Testing

| Scenario | Question | Expected Answer |
| --- | --- | --- |
| Primary loses connectivity | Can the mirror still serve all users? | Only cached auth entries; do not treat as full failover. |
| SSH 7999 blocked | Can the mirror sync Git objects? | No; mirror→primary SSH flow must be opened per policy. |
| HTTPS certificate expires | Do setup/sync keep working? | HTTPS trust failure; renew/fix certificate. |
| Farm node stopped | Does the farm keep serving? | LB ejects failed node; remaining capacity must suffice. |
| New project added | Does `/status` 200 prove the project synced? | No; need repo-level sync/hash/event evidence. |
| Uncached LFS object | What happens on the first download? | Object streams initially, then caches locally afterwards. |
| Local disk lost | Does the mirror self-reauthenticate? | May require reinstall/re-authorize/resync. |
| CI builds right after push | Guaranteed to clone the new SHA? | Only after mirror sync; use event/SHA check or primary fallback. |

### 18.8. Lab Report Template

~~~text
Primary version / license status: ...
Mirror version / compatibility check: ...
Mirror type: standalone / farm
Region / DNS / base URL: ...
HTTPS certificate: PASS / FAIL / NOT RUN
Primary SSH enabled: PASS / FAIL / NOT RUN
Network mirror->primary 443: PASS / FAIL / NOT RUN
Network mirror->primary 7999: PASS / FAIL / NOT RUN
Network primary->mirror 443: PASS / FAIL / NOT RUN
Git / OpenSSH versions: ...
Mirror home local and isolated: PASS / FAIL / NOT RUN
Internal H2 database: PASS / FAIL / NOT RUN
Mirror/farm authorized: YES / NO / NOT RUN
Projects selected: ...
Clone from mirror: PASS / FAIL / NOT RUN
Fetch refs/content: PASS / FAIL / NOT RUN
Push relayed/redirected to primary: PASS / FAIL / NOT RUN
Mirror sync lag: ...
JMX sync metrics: ...
repo-hashes comparison: PASS / FAIL / NOT RUN
Mirror synchronized webhook: PASS / FAIL / NOT RUN
LFS first request/cache: PASS / FAIL / NOT RUN
Security review / data owner approval: ...
Issues / owner / remediation: ...
Final decision: lab complete / blocked / remediation pending
~~~

### 18.9. Completion Criteria

| Criterion | Passing Standard |
| --- | --- |
| **Concept** | Distinguishes primary, mirror, mirror farm, and CI agent. |
| **Read/write flow** | Explains clone/fetch from mirror and push to primary. |
| **Identity** | Understands auth/permissions delegate to primary. |
| **Prerequisites** | Checks license, HTTPS, SSH, Git/OpenSSH, and storage. |
| **Deployment** | Describes setup/authorize/project selection. |
| **Routing** | Verifies Clone dropdown and mirror URLs. |
| **Monitoring** | Knows how to use `/status`, JMX, repo hashes, and webhooks. |
| **Security** | Secures mirrors as hosts containing private source code. |
| **Limitations** | Never confuses mirrors with PR UI, DR, or writable primaries. |
| **Evidence** | Captures SHA, sync state, test results, and records `NOT RUN` honestly. |

## 19. Smart Mirroring Operational Checklist

- [ ] Primary holds a valid Bitbucket Data Center license and has SSH access enabled.
- [ ] Primary/mirror versions align with the current compatibility matrix.
- [ ] HTTPS certificates on primary and all mirrors are valid, match hostnames, and are unexpired.
- [ ] Mirrors reach primary over HTTPS 443 and SSH 7999 per actual configured ports.
- [ ] Primary reaches mirrors/load balancer over HTTPS.
- [ ] Git/OpenSSH/Java/OS satisfy Supported platforms; OpenSSH client meets version requirement.
- [ ] Each mirror uses an internal H2 database and a separate home directory.
- [ ] Mirror home is never shared across primary, farm nodes, or other farms.
- [ ] Mirror storage is persistent with capacity for repositories/LFS cache.
- [ ] Farms have dedicated load balancers, hostnames, certificates, and health checks.
- [ ] Farm peer communication is fast; Hazelcast/farm config is consistent.
- [ ] Session affinity or replicated sessions are configured properly.
- [ ] Mirror/farm ID verified before clicking Authorize on primary.
- [ ] Project scope approved by data owners/security owners.
- [ ] "Mirror all" avoided unless data scope and reinstall impact are accepted.
- [ ] Developers clone/fetch from the nearest mirror via the Clone dropdown.
- [ ] Pushes route to primary and still enforce permissions/branch policies.
- [ ] CI agents use mirrors for clone/fetch and attach build status to exact commit SHAs.
- [ ] LFS first-request behavior and cache storage accounted for.
- [ ] `/status`, JMX sync timers/tickets, CPU/RAM/disk, and network monitored.
- [ ] Repo-hash checks and mirror synchronized webhooks used appropriately.
- [ ] Primary outages never misconstrued as full mirror failover; auth cache limits understood.
- [ ] Runbooks exist for registration, TLS, SSH, clock skew, sync lag, disk-full, and reinstall.
- [ ] Debug/profiling enabled only during investigation and turned off afterward.
- [ ] Procedures exist to decommission/revoke mirrors and wipe local data.

## 20. Key Takeaways

- **Smart Mirroring** places Git copies close to developers/CI to accelerate clones/fetches and offload Git read load from primary.
- **Primary Bitbucket Data Center remains authoritative** for PRs, reviews, permissions, merge checks, web UI, and pushes.
- Mirrors automatically sync selected repositories; user authentication/authorization delegates to primary.
- SSH pushes proxy to primary; HTTP(S) pushes redirect upstream. Mirrors are never independent write targets.
- Smart Mirroring requires primary to hold a valid Data Center license; primary does not need to be a multi-node cluster.
- Primary and mirrors need valid HTTPS certificates; primary must enable SSH for Git mirror syncing.
- Mirrors use internal H2, OpenSSH client, compatible Git/platform, and separate home directories; never share filesystems with primary or other mirrors.
- A **mirror farm** is a regional mirror cluster requiring a dedicated load balancer, hostname, HTTPS/TCP support, fast peer communication, and per-node local homes.
- Select project scopes deliberately; selecting mirror all can force removal/reinstallation to revert to individual project selection.
- Git LFS objects stream on first request and cache at the mirror; do not assume full historical LFS is pre-synced.
- Monitor `/status`, JMX, repo hashes, and the mirror synchronized webhook; initial `SYNCHRONIZED` state does not prove newly added projects have synced.
- Mirrors lack PR UIs, cannot run Marketplace apps, and do not replace backup/DR. When primary is down, the auth cache helps only within cache boundaries.
- Protect mirrors to the same security standard as primary because they hold private source code and LFS data.

## Official Reference Documentation

- [Atlassian — Mirrors (Bitbucket Data Center 10.5)](https://confluence.atlassian.com/bitbucketserver105/mirrors-1904481465.html)
- [Atlassian — Set up a mirror (Bitbucket Data Center 10.5)](https://confluence.atlassian.com/bitbucketserver105/set-up-a-mirror-1904481480.html)
- [Atlassian — Set up and configure a mirror farm (Bitbucket Data Center 10.5)](https://confluence.atlassian.com/bitbucketserver/set-up-and-configure-a-mirror-farm-978205589.html)
- [Atlassian — Monitoring your mirror farm (Bitbucket Data Center 10.5)](https://confluence.atlassian.com/bitbucketserver105/monitoring-your-mirror-farm-1904481494.html)
- [Atlassian — Clone a repository (Bitbucket Data Center 10.5)](https://confluence.atlassian.com/bitbucketserver/clone-a-repository-790632786.html)
- [Atlassian — Bitbucket Data Center FAQ: Smart Mirroring](https://confluence.atlassian.com/enterprise/bitbucket-data-center-faq-776663707.html)
- [Atlassian — Troubleshooting Smart Mirroring](https://confluence.atlassian.com/bitbucketserverkb/troubleshooting-smart-mirroring-838407670.html)
- [Atlassian — Configuration properties: Mirroring](https://confluence.atlassian.com/bitbucketserver/bitbucket-config-properties-776640155.html)
- [Atlassian — Supported platforms](https://confluence.atlassian.com/bitbucketserver/supported-platforms-776640981.html)
- [Atlassian — Enable SSH access to Git repositories](https://confluence.atlassian.com/bitbucketserver/enable-ssh-access-to-git-repositories-776640099.html)
- [Atlassian — Proxy and secure Bitbucket](https://confluence.atlassian.com/bitbucketserver/proxy-and-secure-bitbucket-1680279253.html)