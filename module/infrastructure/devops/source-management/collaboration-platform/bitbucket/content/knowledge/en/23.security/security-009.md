# Using Network Access Controls Based on Plan or Deployment Features in Bitbucket

Setting a repository to **Private** may still fall short of a requirement such as: "source code may only be read from the corporate network." Likewise, a passing Bitbucket Pipelines step does not mean outbound build connections to internal systems are safely controlled. **Network access controls** must be chosen according to **connection direction**, **protected target**, **Bitbucket Cloud plan**, or **Bitbucket Data Center architecture**.

This lesson belongs to the **Security** chapter of the **COLLABORATION_BITBUCKET** module. Its goal is to help teams protect source code and data across workspaces, repositories, Git, pull requests, code reviews, Pipelines, webhooks, runners, and deployments—while avoiding confusing **IP allowlists** with user authentication, repository permissions, or production environment protection.

> **Scope:** Bitbucket **Cloud** and Bitbucket **Data Center** are two distinct deployment models. Features, setting locations, permissions, and plan pricing may evolve. This lesson references official Atlassian documentation as of December 2026; before real-world rollout, administrators must verify their active version and plan. All IP addresses in examples use **documentation-reserved ranges** (`192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, `2001:db8::/32`), **never real Atlassian or organizational addresses to allowlist**.

## 1. Learning Objectives

After completing this lesson, learners will be able to:

1. Distinguish **inbound/outbound**, **IP allowlist**, egress firewall, reverse proxy, VPN, and identity-based controls.
2. Identify that Bitbucket Cloud **Premium** supports IP restrictions under **Workspace Access controls**, whereas Free/Standard lack this exact feature.
3. Understand that Cloud IP allowlisting restricts **private content** and corresponding Git operations, without claiming all metadata is hidden.
4. Design **IPv4 and IPv6 public IP/CIDR** lists for users connecting via offices, VPNs, and NAT.
5. Roll out in phases with testing and an **admin recovery plan** to prevent self-lockout.
6. Distinguish **Cloud workspace access allowlists** from **cloud Pipelines outbound IP addresses** calling internal APIs.
7. Use `size: 4x` or larger with `runtime.cloud.atlassian-ip-ranges: true` when a narrower outbound IP range is needed for cloud-hosted Pipelines on supported plans.
8. Know when to choose a **self-hosted runner** on a private network instead of widening firewalls for cloud IPs.
9. Distinguish allowlists for **webhook receivers**, **corporate firewalls**, and **Bitbucket Data Center Websudo**.
10. Troubleshoot 403 errors, SSH/HTTPS failures, IPv4/IPv6 mismatches, VPN/NAT, proxies, runners, and IP changes.
11. Combine network restrictions with **2SV/MFA, least privilege, token scopes, OIDC, and logging/auditing**.
12. Write safe configuration, positive/negative test, and rollback plans without disabling security just to "make it work."

## 2. Identify Which Connection Flow You Are Protecting

Before configuring anything, write the full sentence: **"Who or which system, from which network, is accessing which resource, over which protocol?"**

| Flow | Source | Destination | Typical Control Mechanism |
| --- | --- | --- | --- |
| **A. User → Bitbucket Cloud** | Laptop via office/VPN/Internet | Private repo source, Git HTTPS/SSH, select private content | **Bitbucket Cloud Premium IP allowlisting**, repo permissions, 2SV. |
| **B. Corporate host → Bitbucket Cloud** | Build server, bastion, runner | `bitbucket.org`, `api.bitbucket.org`, Git endpoints | **Corporate outbound firewall allowlist** using updated Atlassian domains/IPs, proxy, and auth. |
| **C. Cloud Pipelines → Corporate system** | Atlassian-hosted build container | Internal registry, staging server, deploy API | **Target inbound firewall**, appropriate Pipelines IP ranges, OAuth/OIDC/mTLS. |
| **D. Self-hosted runner → Internal resource** | Runner inside VPC/VPN/DMZ | Database, registry, deployment API | Network segmentation, runner permissions, service identity, egress NAT. |
| **E. Bitbucket webhook → Receiver** | Bitbucket webhook delivery infra | Organization HTTPS receiver | Atlassian **Outgoing Connections** list, HMAC verification, gateway/rate limits. |
| **F. User → Bitbucket Data Center** | Office/VPN/Internet | Self-managed Bitbucket server | Firewall, VPN, reverse proxy/WAF, and DC policy; **Websudo** allowlist protects only sensitive admin elevation. |

**These are six distinct policies.** Adding Pipelines IPs to **Workspace Access controls** does not open a database firewall for Pipelines. Adding user IPs to an internal firewall does not turn on Bitbucket Cloud Premium allowlisting.

### Flow Diagram

```mermaid
flowchart TD
    U["Developer via VPN / NAT"] -->|"A: HTTPS / SSH"| B["Bitbucket Cloud private repository"]
    C["Corporate build host / runner"] -->|"B: outbound firewall"| B
    B --> P["Cloud-hosted Pipelines"]
    P -->|"C: outbound IP → inbound firewall"| S["Internal Registry / Staging API"]
    R["Self-hosted runner in VPC"] -->|"D: private routing"| S
    B -->|"E: outbound webhook"| H["Webhook receiver + HMAC"]
    V["Developer / Admin"] -->|"F: reverse proxy / VPN"| DC["Bitbucket Data Center"]
    DC --> W["Websudo admin allowlist"]
```

## 3. Product, Plan, and Capability Matrix

| Context | What Is Available | Dependencies / Scope |
| --- | --- | --- |
| **Bitbucket Cloud Free** | Repository privacy, permissions, user login controls, and personal 2SV. | **Lacks** Premium workspace IP allowlisting for private content. |
| **Bitbucket Cloud Standard** | Standard controls and plan-appropriate Pipelines. | **Lacks** Premium Access controls IP allowlisting; 4x+ Cloud Pipelines sizes depend on plan. |
| **Bitbucket Cloud Premium** | **Access controls**: require 2SV and **restrict access to certain IP addresses** for private content; additional plan controls. | Must be enabled/configured for workspace or eligible personal content; not an Internet-wide firewall. |
| **Cloud Pipelines (cloud-hosted)** | Configurable outbound IP pool via `runtime.cloud.atlassian-ip-ranges`. | Narrower range requires **step size 4x or larger**; unavailable on 1x/2x; workspace plan must support 4x+. |
| **Cloud Pipelines self-hosted runner** | Runner hosted on org-managed infrastructure. | Network routing and outbound IP depend on **host/VPC/NAT/VPN**, not Atlassian cloud runner pools. |
| **Bitbucket Data Center (self-managed)** | Network infrastructure governance around the instance; **Websudo IP allowlist** in supported DC versions. | Websudo restricts **elevated admin requests only**; does not replace a firewall for Git/Web/API. |

Never extrapolate "Premium IP allowlisting" to mean IP filtering across **every** endpoint, public content, all integrations, or already-downloaded data. Exact scope must rely on product docs and verification.

### When Cloud Premium Is Unavailable

Teams can still use **Private** repositories, group permissions, 2SV, short-lived tokens, branch restrictions, merge checks, and **client/corporate firewall/VPN** controls. However, a company's own firewall **cannot force Bitbucket Cloud to reject** a valid-credential connection originating from an outside network if the Cloud workspace lacks a matching IP policy.

## 4. Cloud Premium: What Does Workspace IP Allowlisting Protect?

Atlassian confirms **Access controls is a Premium feature** covering **private** workspace content. Administrators can require 2SV and restrict user access to **approved IP addresses**.

### Documented Scope

- **Repository source code and Git data** of private repositories can be IP-restricted.
- Users outside the allowlist cannot view source contents, **clone**, **pull**, or **push** private repositories.
- Applies to **private repositories and snippets** as eligible—**not a tool to restrict public content**.
- **Metadata** such as repository names, PR titles, or comments **are not necessarily** subject to the exact same restriction; never advertise IP allowlists as "hiding all repo metadata."
- IP allowlists **do not grant permissions**. Users on an allowed IP still need valid credentials and Read/Write permissions.
- Users outside the allowlist who previously cloned locally retain their local copies; enabling a new policy does not wipe existing copies.

### Cloud UI Location

Per Atlassian instructions:

1. Click your avatar → select **workspace**.
2. Click the **Settings** icon → **Workspace settings**.
3. In the left sidebar, select **Access Management → Access controls**.
4. Enable **Restrict access to certain IP addresses**.
5. Click **Add or remove IP addresses**.
6. Enter **public IPs** or **CIDR ranges** verified by the network team.
7. Click **Save**, then **Update** to persist the policy.

Only authorized administrators should make changes. UI paths can evolve; if the option is missing, check plan, role, and workspace before assuming the feature was removed.

## 5. IPs, CIDRs, VPNs, NAT, and IPv6

### The Address Bitbucket Sees Differs from the Machine's Local Address

A laptop may use a private address like `10.x.x.x`, while Bitbucket Cloud on the Internet sees the **public IP after NAT, VPN, or proxy**, not the local NIC address. Under a split-tunnel VPN, traffic to Bitbucket might **bypass the VPN gateway entirely**.

| User | Hypothetical Path | Public Source IP Seen from Internet | Important Note |
| --- | --- | --- | --- |
| Alice in office | Corporate NAT | `203.0.113.10` | Example IP only. |
| Bob remote, full-tunnel VPN | VPN egress | `203.0.113.20` | Must verify while VPN is active. |
| Carol remote, split-tunnel VPN | Direct ISP | `198.51.100.70` | Does not match VPN egress even with VPN on. |
| Dev using IPv6 | ISP IPv6 | `2001:db8:1234::20` | Allowlisting only IPv4 still blocks this user. |
| Corporate build runner | Separate egress NAT | `203.0.113.30` | Do not assume it shares office laptop IPs. |

### Formats Supported by Cloud

- **Single IPv4:** e.g., `203.0.113.10`.
- **Single IPv6:** e.g., `2001:db8:1234::20`.
- **IPv4 CIDR:** e.g., `203.0.113.0/28`.
- **IPv6 CIDR:** e.g., `2001:db8:1234::/64`.

**Broader CIDRs permit more addresses.** An IPv4 `/24` is much wider than `/28`. Never add `0.0.0.0/0` or `::/0` to "fix a 403": that permits virtually the entire Internet for that IP family and defeats the restriction.

### Checking Public Source IP Properly

On an authorized sandbox machine, operators can use an organization-approved IP check service or tool:

```bash
# Read-only. External IP lookup service: must be approved by your organization.
curl --fail --silent --show-error https://checkip.amazonaws.com/
```

The output reflects **one connection path at that moment**, typically IPv4 if the endpoint/route prefers IPv4. For dual-stack issues, **check both IPv4 and IPv6 egress paths** where present. Never put the documentation addresses above into a real allowlist.

## 6. Safe Cloud Allowlist Rollout Without Locking Out the Team

IP allowlisting is a change **capable of disrupting Git push/pull and CI integrations**. Never enable it abruptly with only a single admin's laptop IP.

### Before Making Changes

1. List all **access locations and methods**: offices, VPNs, build hosts, egress proxies, on-call staff, and supported devices.
2. Verify **public source IPs/CIDRs** supplied by the network team, covering both IPv4 and IPv6.
3. Identify **workspace admins** and how they coordinate recovery if locked out.
4. File a **change ticket** with approver, maintenance window announcement, and out-of-band communication channel.
5. Prepare **allow** tests (in-network) and **deny** tests (off-network) on a private sandbox repo.
6. Inventory Git/API integrations: IDEs, external CI, runners, bots, Jira/Slack apps, and automations.
7. Confirm admin rollback/disable procedures; never rely on a single person or single network link.

### Phased Execution

- **Phase 1:** Audit current permissions, verify public IPs from multiple locations, and map integration risk.
- **Phase 2:** Enter approved allowlist entries; Save/Update in the UI.
- **Phase 3:** Test web and Git HTTPS/SSH using an authorized account from an allowed IP.
- **Phase 4:** Test from an **unallowed** IP: private content and Git operations must be denied per product scope.
- **Phase 5:** Verify service accounts/automations and monitor for 403 spikes or stalled workflows.
- **Phase 6:** Update runbooks, IP owners, and periodic review schedules.

**Never use a public repository to test IP blocking:** per Atlassian, Access controls do not govern public content. A successful clone of a public repo from an outside IP **does not prove** the private-repo policy is broken.

### Admin Recovery Mechanism

Atlassian documents an **admin fallback** when a workspace admin is blocked by the IP allowlist: the UI may offer a flow to **disable IP allowlisting** paired with email verification/notifications to administrators. Regular users **lack** this capability. This is an **emergency admin recovery path**, not a casual bypass; every change to security protections must be logged, approved, and re-enabled once the source IP is corrected.

## 7. 403 Errors After Enabling Cloud IP Allowlisting

A `403` during Git HTTPS/SSH can stem from several causes: missing repo permission, unmet required 2SV, invalid/under-scoped credential, or unallowlisted IP.

### Example Error Message

```text
To access this repository, an admin must whitelist your IP.
fatal: unable to access 'https://bitbucket.org/acme-dev/orders-api.git/':
The requested URL returned error: 403
```

This is an **illustrative example**, not the only message possible. Users may also see a block page in the web UI.

### Ordered Diagnostics

1. Confirm exact **workspace + private repository**, Git URL, and user account.
2. Check for explicit **IP allowlisting** messages; do not guess from `403` alone.
3. With admin rights, open **Workspace settings → Access controls** to inspect active rules.
4. Determine the **actual public IP Bitbucket sees** through VPN/NAT/proxy—not the laptop's private LAN IP.
5. Check **IPv6**: Atlassian notes cases where IPv4 was allowlisted yet the client connected over IPv6 and got blocked.
6. Confirm the user holds repo Read/Write, meets **2SV** policy, and uses a valid token/key.
7. Once confirmed, an admin adds the **approved** IP/CIDR and re-tests.
8. Record timestamp, before/after IPs, action, and Git result—never paste credentials into tickets.

**Never turn off VPNs or open massive CIDRs just to make `git push` succeed.** Understand the true traffic path and align with organizational policy.

## 8. Corporate Firewalls for Users/Runners Accessing Bitbucket Cloud

This is the **reverse direction** from Cloud Premium workspace allowlists: the company network permits internal devices **outbound** to reach Bitbucket Cloud.

### Typical Destinations Required

- `bitbucket.org` for web UI and Git HTTPS.
- `api.bitbucket.org` for Bitbucket Cloud REST API.
- `ssh.bitbucket.org` or `altssh.bitbucket.org` for supported SSH endpoints.
- Supporting destinations such as artifact/image registries, CDNs, and related Atlassian services used by the team.

Common ports include HTTPS **443** and SSH **22** (or Atlassian-supported alternate SSH options when port 22 is blocked). Never hardcode a static IP table as "permanently fixed"; Atlassian uses CDNs and IP ranges change.

**Official updated sources:**

- [Atlassian IP ranges and domains](https://support.atlassian.com/organization-administration/docs/ip-addresses-and-domains-for-atlassian-cloud-products/)
- Machine-readable list at [ip-ranges.atlassian.com](https://ip-ranges.atlassian.com/)
- [Bitbucket domains/IPs for corporate firewalls](https://support.atlassian.com/bitbucket-cloud/docs/what-are-the-bitbucket-cloud-ip-addresses-i-should-use-to-configure-my-corporate-firewall/)

### Distinguishing Failure Modes

| Symptom | Likely Issue | Where to Investigate |
| --- | --- | --- |
| Cannot resolve `bitbucket.org` | DNS, split DNS, proxy. | Host resolver and DNS policy. |
| TLS handshake/certificate error | TLS-inspecting proxy, CA trust, clock skew. | Network/security team and trust store. |
| HTTPS timeout | Outbound firewall or proxy block. | Egress logs, allow rules. |
| Git HTTPS works yet SSH fails | Port 22 / SSH domain blocked. | SSH firewall; evaluate Atlassian-supported alternatives. |
| Web UI works yet private Git 403 | Bitbucket permissions/2SV/Premium allowlist. | Workspace Access controls and user permissions. |
| Cloud API returns 401 | Invalid credential/token. | Authentication; do not tweak firewalls when network is open. |

Never disable TLS verification (`-k`, `sslVerify=false`) as a workaround for firewall or certificate errors: that removes protection against man-in-the-middle interception.

## 9. Cloud Pipelines Calling Internal Servers: Outbound Source IPs

When a **cloud-hosted Pipeline step** calls an internal corporate API or registry, the destination sees the **source IP of the cloud runner infrastructure**, not the developer laptop's public IP or workspace slug.

Per Atlassian:

- Cloud Pipelines steps run on AWS; the default outbound pool spans a wide IP range that changes across runs and steps.
- Do not rely on allowlisting all AWS EC2 IPs as your **sole security measure**.
- Bitbucket offers a narrower IP pool via `runtime.cloud.atlassian-ip-ranges: true` on **step size 4x or larger**.
- This option **does not work on 1x or 2x**; the workspace plan must support 4x+.
- Enabling it selects the **Atlassian IP ranges pool**, **not a dedicated static IP exclusive to your workspace**.
- You must still pull current published ranges from Atlassian and enforce **strong authentication** at the target system.

### Example YAML Configuration

```yaml
image: atlassian/default-image:4

pipelines:
  custom:
    probe-internal-staging:
      - step:
          name: Verify trusted egress for staging
          size: 4x
          runtime:
            cloud:
              atlassian-ip-ranges: true
          script:
            # Use only after firewall and endpoint are approved by networking.
            - test -n "$STAGING_HEALTH_URL"
            - curl --fail --silent --show-error --max-time 10 "$STAGING_HEALTH_URL"
```

**Usage conditions:** This is a **custom pipeline**, running only when triggered by an authorized user; `$STAGING_HEALTH_URL` must point to an approved **non-sensitive** endpoint without secrets in the URL. The goal is illustrating syntax; do not execute against real systems without approval.

`size: 4x` affects compute allocation and **build-minute consumption multipliers**. Larger sizes consume plan minutes faster; do not scale up step sizes solely to narrow firewall IPs when a safer or more economical architecture fits better.

### Avoid Misinterpreting "Fixed IP"

```text
Wrong: Enable atlassian-ip-ranges => all builds always share one IP address.
Right: Enable the option => eligible steps draw from a narrower Atlassian-published egress pool.
```

If the observed source IP differs between two runs, do not immediately assume an attack or leak; check runner type, step size, runtime configuration, and official published ranges first.

## 10. Self-Hosted Runners and Private Networks

If CI must reach internal databases or services that **should not be exposed to the Internet**, a self-hosted runner inside your VPC/VPN may be more appropriate for trusted steps.

```yaml
pipelines:
  custom:
    trusted-internal-tests:
      - step:
          name: Run on approved private-network runner
          runs-on:
            - self.hosted
            - linux
            - corp.network
          script:
            - echo "Example only: do not expose internal credentials"
```

`corp.network` is a custom label **configured by an admin on the runner**; YAML does not provision a private network or prove the runner holds safe permissions. All `runs-on` labels must match, and the runner must be Online.

### Controls Required

1. Runner host has appropriate private routing, subnet/NAT, DNS, and egress rules.
2. Firewalls permit only **strictly necessary services and ports**, never exposing the entire VPC by default.
3. Never allow untrusted PR code to run freely on hosts holding production rights or sensitive secrets.
4. Use service identities, short-lived credentials, or OIDC/mTLS where supported.
5. Control labels, workspace/repository runner scopes, registration tokens, and who can edit Pipelines YAML.
6. Monitor Docker/service logs, host patching, concurrency, and isolation.
7. Never use `size` in YAML expecting a shell runner to gain extra RAM/CPU or a new egress IP.

**A self-hosted runner is not Bitbucket Cloud Premium IP allowlisting.** Selecting an internal runner via `runs-on` controls **job execution and network routing**, not which developers can read repos from the Internet.

## 11. Webhooks: Bitbucket Calling Your Organization's Receiver

Bitbucket Cloud sends HTTP/HTTPS webhooks to receivers to trigger Jira integrations, automations, or external CI. This is **outbound from Bitbucket → inbound to your receiver**, completely distinct from Pipelines cloud egress.

### Principles

- If the receiver uses an inbound IP firewall allowlist, pull **Atlassian Outgoing Connections** ranges published for webhooks; **never** substitute Pipelines' `atlassian-ip-ranges` list.
- Verify the **HMAC signature** from the webhook secret (when configured) over the **raw request body** using constant-time comparison.
- Enforce HTTPS, rate limiting, payload validation, timeouts, and idempotency.
- Never trust source IPs or caller-supplied `X-Forwarded-For` headers as sole authentication.
- If the receiver has only a private IP, design an organization-approved gateway/tunnel/relay; allowlisting does not make Bitbucket Cloud route directly into private networks.

**IP allowlists do not replace HMAC.** A source IP inside an allowed range does not prove the payload came from your trusted webhook; cloud ranges can be shared and dynamic.

## 12. Bitbucket Data Center: How It Differs from Cloud Premium

**Bitbucket Data Center** runs on organization-managed infrastructure. Network controls normally reside in **firewalls, load balancers, VPNs, reverse proxies/WAFs, DNS, and server administration**. Never blindly apply **Cloud → Workspace settings → Access controls** paths to Data Center.

### Websudo IP Allowlisting

Atlassian provides **IP allowlisting for secure administrator sessions (Websudo)** in supported Data Center versions. It restricts **elevated admin requests** to listed IPs while letting regular developers continue accessing permitted endpoints per broader network policy.

Example configuration in `bitbucket.properties` applied by a Data Center administrator:

```properties
# Documentation example only—DO NOT apply directly.
websudo.allowlist.patterns=192.0.2.10,198.51.100.0/24
```

Per Atlassian guidance, the Websudo allowlist supports IPv4/IPv6 addresses or **CIDR** subnets and documented patterns; changing the property requires server deployment/restart procedures.

**Important:**

- This allowlist covers **Websudo/administrator functionality only**—**not** all Git clones, PRs, or API traffic on Data Center.
- Controlling network access to the **entire instance** must be engineered at the **reverse proxy/gateway/firewall/VPN layer**, covering SSH, HTTP(S), app links, and automation.
- Behind a reverse proxy, original client IPs may be replaced by the proxy's IP. Trust forwarded headers strictly from **trusted proxies** and block clients from bypassing the proxy to spoof headers.
- Route all production changes through staging, HA/load balancer checks, admin testing, and rollback plans.
- Never edit server config files simply after reading a Cloud Access controls example.

## 13. Designing Firewalls and Reverse Proxies for Data Center

### Illustrative Architecture

```mermaid
flowchart LR
    D["Developer via approved VPN"] --> F["Corporate firewall / WAF"]
    F --> P["Trusted reverse proxy"]
    P --> B["Bitbucket Data Center HTTPS"]
    G["CI runner in approved subnet"] --> F
    S["Git SSH client"] --> Q["Approved SSH gateway / network policy"]
    Q --> B
    B --> L["Application logs + audit"]
```

Restricting only HTTPS while leaving **Git SSH** exposed directly to the backend on another port leaves an "office-only clone" policy **incomplete**. Trusting `X-Forwarded-For` straight from the Internet without a trusted proxy lets attackers spoof source IPs inside the application. Test coverage must span **Git HTTPS, Git SSH, UI, REST, integrations, and admin paths** per real topology.

### DC Architecture Checklist

- Map all DNS entry points, public/private IPs, load balancers, and ports accurately.
- Base policies on **verified source subnets and identity**, never untrusted headers alone.
- Confirm zero direct backend paths bypass the proxy or firewall.
- Govern forwarded headers, TLS certificates, and trust chains.
- Keep private source access and authorized automations working smoothly.
- Audit SSH access, build agents, and App Links.
- Test fail-closed behavior and admin recovery procedures.
- Enable audit and network logs to distinguish network blocks from auth 401/403 responses.

## 14. Network Allowlists Do Not Replace Other Security Layers

| Layer | What It Protects | Why Still Needed Alongside IP Allowlists |
| --- | --- | --- |
| **Private Repository** | Blocks unauthenticated public access. | Cloud IP policies apply only as an extra layer on private content. |
| **User/group permissions** | Defines Read/Write/Admin privileges. | Many people share one office public IP, yet need separate permissions. |
| **2SV/MFA** | Mitigates stolen passwords. | An allowed source IP can still host a compromised workstation. |
| **Access/API token scopes** | Bounds machine/automation actions. | An allowed IP does not constrain an overly broad token. |
| **Branch restrictions / merge checks** | Protects critical branches from bad merges. | Holding Git Write does not permit direct merging. |
| **OIDC / workload identity** | Authenticates CI to cloud without static long-lived secrets. | AWS/Atlassian IP pools do not uniquely identify a trusted pipeline/step. |
| **mTLS / private endpoints** | Mutual service authentication and encryption, tight routing. | Source IPs are network attributes shared across NATs. |
| **Webhook HMAC** | Authenticates received payload integrity. | Webhook IP ranges alone do not authenticate payload contents. |
| **Logs/audits/monitoring** | Detects policy drift, failures, and anomalies. | Network blocks alone do not explain why an actor was denied. |

**Risk example:** A developer's token leaks while they work from an allowlisted office IP. An IP allowlist **will not** block actions using that token within its scopes; token hygiene, MFA, narrow scopes, auditing, and credential revocation remain mandatory.

## 15. Solution Selection Decision Workflow

```text
Question 1: Which users/systems are accessing WHICH RESOURCE?
  - Private source on Bitbucket Cloud?   → Consider Cloud Premium Access controls.
  - Data Center Git/UI/API?              → Firewall/VPN/reverse proxy + DC policy.
  - Internal API from cloud Pipelines?   → API inbound firewall + Pipelines egress.
  - Internal API from self-hosted runner? → Private routing + host/NAT policy.
  - Webhook receiver?                    → Atlassian Outgoing Connections + HMAC.

Question 2: Which users/paths must continue working?
  - In-office/remote developers, VPN IPv4/IPv6.
  - Admins and recovery paths.
  - CI bots, integrations, webhooks, runners, release pipelines.

Question 3: Does your plan/deployment support the intended feature?
  - Cloud Premium vs. Standard/Free?
  - Cloud Pipelines 4x+? Cloud vs. self-hosted runner?
  - Data Center version/topology and Websudo support?

Question 4: Which identity and permission layers complement it?
  - User/group permissions, 2SV, token scopes, OIDC, secrets, mTLS.

Question 5: Have allow + deny + recovery + monitoring tests been prepared?
  - If not, do not deploy to a production workspace.
```

First identify the connection source and protected resource, then pick the right control.

## 16. Three Illustrative Scenarios

### Scenario A — User Behind VPN Still Gets Git 403

**Hypothetical context:** Workspace `acme-dev` on Cloud Premium enabled private-content IP allowlisting. The admin added VPN IPv4 egress `203.0.113.20/32`. Remote developer Bob connects to VPN yet HTTPS cloning still fails.

**Investigation:**

1. Confirm exact private repo, Bob's permissions, and error message.
2. Check whether the VPN is full-tunnel or split-tunnel and which public IP reaches Bitbucket.
3. Check whether actual traffic routes over **IPv6** instead of the allowlisted IPv4 address.
4. Check 2SV compliance and credential/token validity.
5. Admin adds the verified IPv6 CIDR or fixes VPN routing via change management—**never opening the whole Internet**.
6. Re-test from both allowed and disallowed networks.

**Takeaway:** Knowing "the VPN is connected" does not prove Bitbucket sees the expected source IP.

### Scenario B — Pipelines Calling Staging API Rejected by Firewall

**Context:** A `1x` cloud-hosted step calls a Staging API; networking allowlisted the single IP seen in one log. Next run, the source IP changes and the request times out.

**Investigation:**

1. Confirm whether the step is cloud-hosted or self-hosted.
2. For cloud-hosted, check step size and `runtime.cloud.atlassian-ip-ranges`.
3. On a qualifying plan, evaluate `4x+` steps using narrower Atlassian IP ranges; sync the firewall with **currently published lists**, never one log sample.
4. Ensure the API enforces workload authentication via **OIDC/mTLS/short-lived tokens** and authorization.
5. For highly sensitive internal systems, evaluate a self-hosted runner inside the private network.
6. Measure `4x+` build-minute cost and verify multiple runs before/after.

**Takeaway:** Cloud build egress is **never a single permanent static IP per project**.

### Scenario C — Webhooks Fail to Reach Receiver While Cloud Access Works

**Context:** Developers browse repos normally and Pipelines run fine, yet Bitbucket webhooks targeting the corporate HTTPS receiver are blocked.

**Investigation:**

1. Inspect webhook Request logs and receiver server logs for connection failures.
2. Check DNS, TLS, receiver **inbound** firewall, and reverse proxies.
3. Compare source IPs against Atlassian's **Outgoing Connections** webhook ranges, not Pipelines IP lists.
4. Check HMAC secret, raw-body verification, HTTP status codes, and timeouts.
5. Test with a controlled sandbox event; never disable HMAC just to receive traffic.
6. Record findings and update gateway/allowlist per change process.

**Takeaway:** Git browsing rights and webhook delivery paths **do not share the same network rules**.

## 17. Troubleshooting Table

| Symptom | Likely Cause | First Check |
| --- | --- | --- |
| Outside users can still view public repo pages | Cloud Access controls do not cover public content. | Repo privacy setting and private-content scope. |
| Private Git HTTPS 403 after IP restriction enabled | Wrong public IP, VPN/NAT, 2SV, or missing permission. | Workspace Access controls and error message. |
| IPv4 allowlisted user still blocked | Connection traversing public IPv6. | Real IPv4/IPv6 egress; dual-stack allowlist. |
| Admin locked out of private content | Admin also outside allowlist. | Official admin fallback recovery with audit and email. |
| Workspace lacks IP allowlisting menu | Free/Standard plan, insufficient role, or UI change. | Billing/plan and Workspace settings. |
| Web UI works yet Git SSH fails | Corporate firewall blocks SSH, or policy/credential issue. | Port 22, SSH endpoint, auth, IP policy. |
| Cloud Pipelines `1x` sets `atlassian-ip-ranges` | Option unsupported on 1x/2x sizes. | Step size, runtime block, and plan. |
| Cloud Pipelines source IP changes across runs | AWS IP pool varies per step/run. | Official ranges, cloud/self-hosted type, YAML. |
| Self-hosted runner cannot reach Bitbucket | Outbound DNS/proxy/firewall or TLS error. | Runner logs, host network/CA trust. |
| Webhook delivery 403/timeout | Receiver inbound firewall, signature, TLS, or routing. | Webhook logs, Outgoing Connections ranges, HMAC. |
| Data Center admin denied by Websudo | Source IP mismatches Websudo pattern or behind proxy. | `websudo.allowlist.patterns`, reverse proxy client IP. |
| Data Center UI blocked yet Git SSH still works | Only HTTPS proxy was restricted. | All network entry points and SSH path. |
| Proxy returns 403 with zero Bitbucket app logs | Blocked at network edge prior to app. | WAF/load balancer/firewall logs. |
| Everyone in the office gets unwanted Git Read | Network allowlist mistaken for authorization. | Repository roles and group memberships. |
| Repo is public yet team thinks Premium allowlist hides it | Public content lies outside IP restriction scope. | Repo privacy settings and policy prohibiting public repos. |

## 18. Observability, Auditing, and Ongoing Operations

Allowlists drift as **networks, employees, runners, and integrations** change, so assign long-term ownership.

### What to Monitor

- Access controls changes, approvers, and timestamps.
- Git/API `401`/`403` counts, separating permission failures from IP blocks.
- Verified office/VPN/CI egress ranges and scheduled review dates.
- Atlassian IP range announcements and CDN/outbound updates.
- Webhook health, Jira/Slack integrations, and automations.
- Runner status, build queues, and internal service connection failures.
- Production deploys, recoveries, and remote-developer impacts.
- Temporary exceptions: justification, owner, expiration date, and closure verification.

**Never log raw tokens, passwords, or sensitive full request bodies** into audit logs. Capture sufficient metadata for investigation with proper access and retention controls.

### Runbook When Policy Causes an Outage

1. Confirm scope: all users or one team/network?
2. Distinguish Cloud Premium IP policy, corporate outbound firewall, and Data Center proxy.
3. Use an **approved** administrative channel and accountable owner.
4. Capture previous state, active IPs/CIDRs, and planned edits.
5. Restore scoped configuration, prioritizing adding the exact verified network range.
6. Invoke official admin recovery only when needed; log it and re-enable protection promptly.
7. Test Git HTTPS/SSH, CI, webhooks, and **deny** cases.
8. Complete an incident report and fix root cause (VPN/IPv6/NAT/runner/proxy).

## 19. Controlled Practice

**Context:** An organization has Cloud Premium workspace `acme-dev`, an office network, a VPN, and a firewalled Staging API. Learners lack production change rights; all IPs below are fictional.

### Part A — Classify the Flows

Given these requirements:

1. Developers read private source code only from the office or VPN.
2. Cloud Pipelines must call a firewalled HTTPS Staging API.
3. A self-hosted runner must reach a private database inside a VPC.
4. Jira/Slack integration needs private repo access after allowlisting is enabled.
5. Bitbucket webhooks must deliver events to the organization's receiver.
6. A Data Center admin may access Websudo screens only from a bastion.

For each item, record: **source, destination, connection direction, network control, complementary identity control, and plan/deployment prerequisites**.

### Part B — Design a Cloud IP List (On Paper)

Hypothetical sources:

| Source | Egress | Notes |
| --- | --- | --- |
| Office | `203.0.113.10` | Static NAT in example. |
| Full-tunnel VPN | `203.0.113.20` | Example VPN NAT. |
| IPv6 user | `2001:db8:abcd::10` | Example IPv6. |
| Split-tunnel laptop | `198.51.100.44` | Dynamic ISP IP; no automatic exception granted. |
| Cloud Pipeline 1x | Dynamic AWS IP pool | Not employee VPN egress. |

Draft a proposal **without applying it live**:

- Which IPs/CIDRs should be allowed and who verifies ownership?
- How should split-tunneling be resolved via routing/VPN?
- How will off-allowlist access be tested on a **private repo**?
- Who holds admin recovery rights and what is the backup contact channel?
- Which bots/integrations must be surveyed beforehand?

**Reference answer:** Allowlist only **organization-verified public egress IPs** and minimal CIDRs—never whole ISPs; cover both IPv4 and IPv6; fix split-tunneling with networking; assign admin recovery; and test Git/PR/automations.

### Part C — Read and Explain YAML

```yaml
pipelines:
  custom:
    verify-egress:
      - step:
          name: Check cloud egress policy
          size: 4x
          runtime:
            cloud:
              atlassian-ip-ranges: true
          script:
            - echo "Only validate networking after approval"
```

Questions:

1. Is this an **inbound control into Bitbucket** or an **outbound setting from cloud Pipelines**?
2. Does it force everyone to read private repos from the VPN?
3. Can a `1x` step use this option?
4. Does it provision one dedicated static public IP exclusively for `acme-dev`?
5. Does the destination API still need auth/OIDC/mTLS and permissions?
6. If the plan lacks `4x` support, what alternatives should be evaluated?

**Answers:** (1) outbound cloud runner; (2) no; (3) no; (4) no; (5) yes; (6) check plan upgrades, dedicated private-network runners, or alternative security architectures without opening firewalls indiscriminately.

### Part D — Data Center Scenario

A DC admin adds to `bitbucket.properties`:

```properties
websudo.allowlist.patterns=192.0.2.10
```

Answer: (1) Can developers outside this IP still access repos under other policies? (2) Does this property block Git SSH? (3) What happens if admins connect through a proxy so Bitbucket sees only the proxy IP? (4) How do you protect the **entire instance**?

**Answers:** Websudo allowlist restricts only **elevated administrative functions**; it does not directly block Git SSH or regular developer access. Use reverse proxies/firewalls/VPNs across all real entry points, secure trusted forwarding headers, and maintain test and recovery plans.

### Part E — Self-Check Questions

1. Does a Cloud Premium allowlist govern public repositories?
2. Are IPs in Access controls the laptop's private IP or the public IP Bitbucket sees?
3. Why test IPv6 even after allowlisting IPv4?
4. Does an allowed IP automatically grant repository Read permission?
5. Does Cloud Pipelines 4x with `atlassian-ip-ranges` replace workspace IP restrictions?
6. Why do webhook IP ranges differ from Pipelines egress ranges?
7. Should `X-Forwarded-For` sent straight from the Internet be trusted?
8. When an admin gets locked out by an allowlist, should tokens be shared or `0.0.0.0/0` added?
9. Why should companies use OIDC/mTLS alongside source IP filtering?
10. Does a Data Center Websudo allowlist guard all Git clones?

**Hints:** (1) no; (2) public source IP; (3) connections may use IPv6; (4) no; (5) no; (6) different infrastructure/channels; (7) no; (8) no, use approved admin recovery; (9) IPs are not identities; (10) no.

## 20. Pre-Production Deployment Checklist

- [ ] Identified **exact connection direction**, source, destination, and protocol.
- [ ] Verified **Cloud Free/Standard/Premium** or **Data Center version** and runner type.
- [ ] Cloud IP allowlisting treated strictly as a **private-content** layer, not hiding all metadata/public repos.
- [ ] Public IPv4/IPv6 egress and CIDRs confirmed by networking—never guessed.
- [ ] Confirmed Cloud Premium plan and admin privileges for Workspace Access controls.
- [ ] Inventoried users, service accounts, CI, integrations, and exceptions.
- [ ] Prepared **admin recovery** and out-of-band lockout notification channels.
- [ ] Executed **allow and deny** tests on a private sandbox repo.
- [ ] Cloud Pipelines uses appropriate egress IP range, `4x+` when using `atlassian-ip-ranges`.
- [ ] Cloud egress pools not treated as dedicated static IPs or workload authentication.
- [ ] Self-hosted runners and hosts network-segmented, guarding secrets and untrusted PRs.
- [ ] Webhook receivers combine Outgoing Connections ranges **with HMAC/HTTPS**.
- [ ] Data Center Websudo allowlist not mistaken for a full Git firewall.
- [ ] Reverse proxies trust forwarded headers solely from controlled hops.
- [ ] Never disabled TLS, opened `0.0.0.0/0`, or dropped protections as a quick fix.
- [ ] Change ticket, owner, audit log, review cadence, and rollback plan in place.
- [ ] Repository permissions, 2SV, token scopes, PR reviews, and merge checks remain active.

## 21. Official References

- [Atlassian — Control access to private content in a workspace](https://support.atlassian.com/bitbucket-cloud/docs/control-access-to-private-content-in-a-workspace/): Premium Access controls, private repos/snippets, IP allowlist, IPv4/IPv6, and CIDR.
- [Atlassian — Control access to your private content](https://support.atlassian.com/bitbucket-cloud/docs/control-access-to-your-private-content/): Access controls for personal content and IP governance.
- [Atlassian — IP allowlisting fallback for administrators](https://support.atlassian.com/bitbucket-cloud/kb/ip-allowlisting-fallback-for-administrators/): controlled recovery mechanism when admins get blocked.
- [Atlassian — 403 when performing Git operations](https://support.atlassian.com/bitbucket-cloud/kb/error-403-when-performing-git-operations/): distinguishing IP policy, 2SV, and permissions.
- [Atlassian — IP allowlist error despite IPv4 being allowed](https://support.atlassian.com/bitbucket-cloud/kb/error-to-access-this-repository-an-admin-must-whitelist-your-ip-even-though-ips-are-whitelisted-in-bitbucket-cloud/): diagnosing IPv6.
- [Atlassian — IP addresses and domains to allowlist in corporate firewall](https://support.atlassian.com/bitbucket-cloud/docs/what-are-the-bitbucket-cloud-ip-addresses-i-should-use-to-configure-my-corporate-firewall/): Git/REST/SSH endpoints.
- [Atlassian — IP addresses for runners behind corporate firewalls](https://support.atlassian.com/bitbucket-cloud/docs/ip-addresses-for-runners-behind-corporate-firewalls/): Cloud Pipelines 4x+, `atlassian-ip-ranges`, webhook Outgoing Connections.
- [Atlassian — Global options](https://support.atlassian.com/bitbucket-cloud/docs/global-options/): `runtime.cloud.atlassian-ip-ranges` syntax.
- [Atlassian — Step options](https://support.atlassian.com/bitbucket-cloud/docs/step-options/): `size` and `runtime` in step and cloud build settings.
- [Atlassian — Bitbucket Pipelines using unexpected IP](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-pipelines-using-unexpected-ip-address/): source IPs shifting between runs and IP range config.
- [Atlassian — Configure secure administrator sessions (Websudo), Bitbucket Data Center 10.2](https://confluence.atlassian.com/bitbucketserver102/configure-secure-administrator-sessions-websudo-1791788528.html): `websudo.allowlist.patterns`, administrative-function scope.
- [Atlassian — Differences administering Bitbucket Data Center and Cloud](https://support.atlassian.com/migration/docs/differences-administering-bitbucket-data-center-and-cloud/): platform and administration differences.

## Summary

**Network access controls must match the exact scope.** On **Bitbucket Cloud Premium**, Workspace Access controls can restrict **private content and Git operations** by public IP/CIDR, without replacing account permissions or hiding all public metadata. When **cloud Pipelines call corporate networks**, the source IP is the **cloud runner's egress**: `4x+` steps can request a narrower Atlassian pool yet still need strong workload auth. For **self-hosted runners**, govern routing, NAT, and firewalls inside private infrastructure; for **webhooks**, combine outgoing IP lists with HMAC. On **Data Center**, the Websudo IP allowlist guards admin functions, while instance-wide restrictions belong in firewalls, VPNs, and reverse proxies tailored to real topology. Before every change, prepare an **IP/consumer inventory, allow/deny tests, recovery plan, permissions, 2SV, and monitoring**—never trade away resilience or security just to clear a 403 error.
