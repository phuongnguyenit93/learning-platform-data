# Instance Metadata and Protecting Metadata Access

## 1. Context and Objectives

When launching an **Elastic Compute Service (ECS)** server on Alibaba Cloud, the operating system and applications often need the instance ID, region, zone, VPC, private IP, image, and RAM role information. Hardcoding those values into an image risks misconfiguration whenever scaling, provisioning new servers, or changing regions. The **Instance Metadata Service (IMDS)** lets processes inside an ECS query attributes of that running instance through a dedicated endpoint.

IMDS also serves a critical security function: it provides **temporary STS credentials** for an attached ECS RAM role so workloads can call OSS or Alibaba Cloud APIs without embedding long-term AccessKeys. However, if an attacker exploits a **Server-Side Request Forgery (SSRF)** bug or container access to read sensitive metadata, the role's cloud permissions can be abused.

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate Alibaba Cloud applications from accounts, RAM, VPC, ECS, OSS, and databases through containers, serverless, events, monitoring, and cost. This lesson in the **ECS Virtual Machines** chapter focuses on **Instance Metadata and Protecting Metadata Access**: identifying and properly using IMDS, enforcing IMDSv2, least privilege, and defense in depth.

After this lesson, learners can:

- Describe the IMDS endpoint, the categories of data returned, and its access scope.
- Distinguish normal mode (**IMDSv1**), security hardening mode (**IMDSv2**), `HttpEndpoint`, and `HttpTokens`.
- Correctly implement the **PUT to get token → GET metadata with token** flow.
- Distinguish a **metadata access token** from an instance RAM role's **STS credentials**.
- Integrate the Credentials tool SDK for Java/Spring Boot, managing refreshes and least privilege.
- Mitigate risks of SSRF, user-data exposure, and host metadata access from containers or untrusted agents.
- Plan IMDSv2 enforcement on compatible Linux ECS instances, monitoring, troubleshooting, and incident response.

## 2. Where IMDS Lives in ECS

Alibaba Cloud ECS uses the following endpoints:

```text
Metadata root:
  http://100.100.100.200/latest/meta-data/

Read instance ID:
  http://100.100.100.200/latest/meta-data/instance-id

Obtain IMDSv2 token:
  http://100.100.100.200/latest/api/token

Instance user-data:
  http://100.100.100.200/latest/user-data
```

The address `100.100.100.200` is an **internal address for an ECS to query its own metadata**, not a public API for external Internet hosts to query arbitrary instances. That does not mean every process on the instance is trustworthy: a web server vulnerable to SSRF, a third-party agent, or a container with a network path to it must all be accounted for.

```mermaid
flowchart LR
    subgraph VM["ECS inside VPC"]
       OS["Cloud-init / OS"]
       APP["Spring Boot App"]
       SDK["Credentials provider"]
       IMDS["IMDS 100.100.100.200"]
       OS -->|"ID, network, user-data"| IMDS
       APP -->|"Required metadata"| IMDS
       SDK -->|"IMDSv2 + role credentials"| IMDS
    end
    ROLE["RAM role attached to ECS"]
    OSS["OSS / Alibaba Cloud API"]
    ROLE -. "Role permissions" .-> IMDS
    SDK -->|"Sign API calls with STS credentials"| OSS
```

| Component | Function | Do Not Confuse With |
|---|---|---|
| ECS/OS/VPC | Compute, network, and processes | End-user identity |
| IMDS | Instance attributes and role credentials | Business secrets vault |
| IMDSv2 token | Authenticates **metadata read requests** | STS credentials / API credentials |
| RAM role | Cloud identity and permissions of the ECS | Long-term RAM user AccessKeys |
| STS credentials | Signs service APIs per role, has `Expiration` | Metadata access token |
| Cloud-init | Initializes machine; can read user-data | Secret manager |
| CloudMonitor/ActionTrail | Telemetry and configuration change audits | Firewall protecting metadata |

## 3. Instance Metadata Categories

The paths below are relative to `/latest/meta-data/`, except for user-data. Not every entry is present on every machine or image.

| Category | Path | Operational Use | Risks to Remember |
|---|---|---|---|
| Identity | `instance-id`, `hostname`, `instance/instance-name` | Inventory, log correlation | Exposes infrastructure structure |
| Location | `region-id`, `zone-id` | Endpoint selection, logging | Does not replace IAM authorization |
| Network | `vpc-id`, `vswitch-id`, `private-ipv4`, `mac` | Address and routing debugging | Reveals network topology |
| Compute | `instance/instance-type`, `image-id` | Fleet management | Reveals image and hardware spec |
| Owner | `owner-account-id` | Identifying owning account | Not a credential |
| Tags | `tags/instance/<tagKey>` | Environment/owner if enabled | Never store secrets in tags |
| RAM role | `ram/security-credentials/<role-name>` | Temporary STS credentials | **Highly sensitive** |
| User-data | `/latest/user-data` | Bootstrap/cloud-init | May contain secrets if poorly designed |

Metadata tags require `InstanceMetadataTags=enabled` where supported; they do not appear automatically on every ECS. Role credentials are available only when an eligible role is attached; **never print** responses containing `AccessKeySecret`/`SecurityToken` to terminals or shared logs.

## 4. Normal Mode and Security Hardening Mode

Two critical parameters are `HttpEndpoint` and `HttpTokens`:

| `HttpEndpoint` | `HttpTokens` | Behavior | Recommendation |
|---|---|---|---|
| `enabled` | `optional` | Allows both **tokenless GET** (IMDSv1) and **token-based GET** (IMDSv2) | Temporary only during legacy migration |
| `enabled` | `required` | **Enforces** IMDSv2 tokens for metadata requests | Preferred on compatible Linux ECS |
| `disabled` | No longer affects access | Disables metadata endpoint | Only when no agent/script/SDK needs it |

`ModifyInstanceMetadataOptions` API documentation updated in 2026 notes defaults of `HttpEndpoint=enabled` and `HttpTokens=optional`. An SDK already using tokens **does not prove** the machine blocks IMDSv1; you must explicitly configure `required` mode on the ECS.

**IMDSv1 / normal mode** allows GET metadata requests without a token step:

```text
GET http://100.100.100.200/latest/meta-data/instance-id
  -> returns data if HttpTokens=optional
```

This describes legacy behavior and is **not recommended**. If an application has an SSRF vulnerability and a broad role, an attacker can trick the backend into fetching sensitive metadata.

**IMDSv2 / security hardening mode** requires obtaining a token via an HTTP PUT, then sending that token in a header on every GET. When `HttpTokens=required`, IMDSv1 requests are rejected. This blocks many GET-only SSRF exploits, though it **does not stop all cases**, such as RCE, arbitrary-method/header SSRF, or stolen tokens.

Disabling the endpoint completely (`HttpEndpoint=disabled`) can break credential providers, Cloud-init, or bootstrap scripts. Do so only after inventorying callers and testing both startup and credential refresh.

## 5. IMDSv2: Two HTTP Round-Trips and Two Token Types

```mermaid
sequenceDiagram
    autonumber
    participant A as Process/SDK on ECS
    participant M as IMDS 100.100.100.200
    participant O as OSS API
    A->>M: PUT /latest/api/token + TTL header
    M-->>A: Metadata access token
    A->>M: GET /latest/meta-data/instance-id + token
    M-->>A: instance-id
    A->>M: GET /latest/meta-data/ram/security-credentials/role + token
    M-->>A: STS AK/SK/SecurityToken/Expiration
    A->>O: Call API signed with STS credentials
    O-->>A: Result per RAM permissions
```

| Type | Issued By | Purpose | Lifetime |
|---|---|---|---|
| **IMDS access token** | `PUT /latest/api/token` | Authenticates requests to **read metadata** | TTL 1–21,600 seconds |
| **STS credentials** | `ram/security-credentials/<role>` | Signs Alibaba Cloud APIs per role | Per returned `Expiration` |

A metadata token **cannot** sign OSS API calls, and an STS `SecurityToken` **cannot** replace the IMDS token header. IMDS token lifetime and STS credential expiration are independent; a fresh IMDS token does not extend expired STS credentials.

### 5.1. Linux: Reading Instance ID Without Printing Secrets

Run inside a **test Linux ECS**, not on a laptop. This script neither reads nor prints STS credentials:

```bash
#!/usr/bin/env bash
set -euo pipefail
base="http://100.100.100.200"

# Obtain only a metadata token with a 180-second TTL.
token="$(curl --silent --show-error --fail --noproxy '*' \
  --connect-timeout 2 --max-time 5 \
  -X PUT "${base}/latest/api/token" \
  -H 'X-aliyun-ecs-metadata-token-ttl-seconds: 180')"

instance_id="$(curl --silent --show-error --fail --noproxy '*' \
  --connect-timeout 2 --max-time 5 \
  -H "X-aliyun-ecs-metadata-token: ${token}" \
  "${base}/latest/meta-data/instance-id")"

printf 'Instance ID: %s\n' "${instance_id}"
unset token
```

This is a lab script only: the token appears in `curl` process headers, and command-line arguments can be observable on multi-user systems depending on permissions. **Production should use an SDK provider** and never enable `set -x`, HTTP header debugging, or token logging.

### 5.2. Headers, TTL, and Errors

| Request | Required Header | Notes |
|---|---|---|
| `PUT /latest/api/token` | `X-aliyun-ecs-metadata-token-ttl-seconds: 180` | Valid TTL ranges from 1 to 21,600 seconds |
| `GET /latest/meta-data/instance-id` | `X-aliyun-ecs-metadata-token: <TOKEN>` | Unexpired metadata token |
| `GET /latest/meta-data/ram/security-credentials/<ROLE>` | `X-aliyun-ecs-metadata-token: <TOKEN>` | Never log responses containing STS secrets |

Out-of-range TTLs may return **400**; PUT requests containing `X-Forwarded-For` may return **403**; missing/invalid/expired tokens may trigger **401**. Tokenless GETs in `required` mode are rejected. Do not blindly retry every error as if it were a transient network fault.

### 5.3. Windows: Important Limitation

ECS IMDS documentation updated **July 17, 2026** states that **Windows ECS does not support enforcing hardened-only mode**; forcing it can break initialization, hostname setup, and KMS activation. Although documentation includes PowerShell examples for querying metadata, **do not infer** that `HttpTokens=required` is supported on Windows. Always follow the OS/image compatibility matrix; the migration steps below apply to eligible Linux ECS instances.

## 6. RAM Roles and Credentials via Metadata

For a backend on ECS that needs to read OSS files, do not store long-term RAM user AccessKeys in `application.yml` or images. Instead:

1. Create a **RAM role trusting the ECS service** and attach a least-privilege permission policy.
2. Attach that role to the ECS in the target account/environment. Alibaba Cloud currently supports **one RAM role per ECS**.
3. Use the `ecs_ram_role` Credentials tool to fetch and auto-refresh STS credentials from IMDS.
4. Let the SDK call OSS or permitted APIs without logging keys/tokens.

Example trust policy:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {"Service": ["ecs.aliyuncs.com"]},
      "Action": "sts:AssumeRole"
    }
  ]
}
```

Illustrative permission policy granting read-only access to one OSS prefix:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["oss:GetObject"],
      "Resource": ["acs:oss:*:*:commerce-media/public/*"]
    }
  ]
}
```

Verify policy syntax/resources and bucket policies before production use. The administrator's permission to **attach roles** (which may include `ram:PassRole`) is separate from the workload's permissions inside the role. Never attach `AdministratorAccess` just to "fix" an OSS `AccessDenied` error.

The role metadata response returns STS credentials, shown below with **all secrets redacted**:

```json
{
  "AccessKeyId": "<TEMP_AK_REDACTED>",
  "AccessKeySecret": "<TEMP_SECRET_REDACTED>",
  "SecurityToken": "<STS_TOKEN_REDACTED>",
  "Expiration": "<UTC_EXPIRATION>",
  "Code": "Success"
}
```

This STS set has its own `Expiration`. Never expose it through web APIs, logs, traces, or issue trackers, and never mix keys/tokens from different sessions.

## 7. Java/Spring Boot: Using an IMDSv2-Compatible Credentials Tool

Per ECS documentation dated **October 23, 2026**, the Java Credentials tool requires `credentials-java` **0.3.10 or later** for security hardening mode. This minimum version is not necessarily the latest; in production, select a stable release validated with your SDK.

```xml
<!-- Maven, minimum documented version -->
<dependency>
  <groupId>com.aliyun</groupId>
  <artifactId>credentials-java</artifactId>
  <version>0.3.10</version>
</dependency>
```

Example creating a Credentials Client that **disables IMDSv1 fallback**:

```java
import com.aliyun.credentials.Client;
import com.aliyun.credentials.models.Config;

public final class EcsCredentialsFactory {
    private EcsCredentialsFactory() {}

    public static Client create(String roleName) throws Exception {
        Config cfg = new Config();
        cfg.setType("ecs_ram_role");
        cfg.setRoleName(roleName);
        cfg.setDisableIMDSv1(true);
        return new Client(cfg);
    }
}
```

By default, `disableIMDSv1=false` may allow the library to try IMDSv2 and then fall back to IMDSv1. Setting `setDisableIMDSv1(true)` prevents client fallback, yet you **must still enable `HttpTokens=required` on the instance** to block other processes. In Spring Boot, initialize the provider once and pass it into the target SDK; never query IMDS per HTTP controller/request or expose credentials via Actuator.

```text
Spring Boot -> OSS SDK -> ECS RAM role credentials provider
                         -> IMDSv2 token
                         -> STS credentials with auto-refresh
            -> OSS API per RAM permissions
```

## 8. User-Data, Tags, and Bootstrap

ECS **user-data** is typically used for Cloud-init scripts and initial configuration and can be read via metadata under permitted conditions. Never treat user-data as a secrets manager. **Insecure** example:

```yaml
# Anti-pattern: never store real passwords inside user-data.
#cloud-config
write_files:
  - path: /etc/shop/secret.yml
    content: |
      database_password: "hardcoded-production-password"
```

Replace this with a least-privilege RAM role and a managed secrets system; protect runtime files, logs, backups, and environment variables. For `tags/instance/<tagKey>`, the feature requires `InstanceMetadataTags=enabled` where supported. Tags are not secrets, nor do they substitute for authorization: `environment=prod` does not prove a process is allowed to read production data.

## 9. Threat Model: SSRF Leading to Metadata Exposure

An "import image from URL" endpoint that takes a client string and fetches it from the backend can be abused to make internal requests:

```text
POST /api/import-image
  { "url": "<UNTRUSTED_URL>" }

Vulnerable backend:
  httpClient.get(userUrl)
  returnOrUploadResponse()
```

```mermaid
flowchart LR
    U["Attacker"]
    WEB["SSRF-Vulnerable App"]
    M["IMDS"]
    S["RAM Role STS Credentials"]
    O["OSS / Cloud APIs"]
    U -->|"Control URL/redirect"| WEB
    WEB -->|"Unauthorized request"| M
    M -->|"If credentials retrieved/leaked"| S
    S -->|"Abuse role permissions"| O
```

IMDSv2 helps defend against many GET-only SSRF attacks, **but does not stop all flexible SSRF or RCE**. Protecting metadata requires more than changing an HTTP header: fix the SSRF flaw, restrict egress, enforce RAM least privilege, monitor, and operate securely.

## 10. Defense in Depth: Protecting IMDS from Multiple Layers

| Layer | Control | Why Needed |
|---|---|---|
| Instance metadata options | `HttpTokens=required` on eligible Linux | Blocks tokenless metadata GET paths |
| IAM/RAM | Workload-specific roles, least privilege scoped to exact resources | Limits blast radius if credentials leak |
| Application security | Validate input URLs, redirects, DNS, and host/IP | Reduces likelihood of SSRF |
| Host OS | Non-privileged users, patches, process-level egress firewall where appropriate | Limits internal reach of a compromised process |
| Container/ACK | Workload identity, namespace/egress isolation, minimal node roles | Prevents untrusted pods from inheriting ECS host permissions |
| Secret hygiene | Never write tokens into logs, dumps, user-data, or tags | Prevents credential leakage through ops tooling |
| Monitoring | IMDSv1 metrics, audits on mode and role changes | Detects weak configs or anomalies |
| Incident response | Plans to revoke privileges, rotate secrets, and audit APIs | Contains damage after compromise |

### 10.1. Blocking SSRF at the Application Layer

If the business truly requires fetching content from user-supplied URLs:

1. **Allowlist** domains, `https` scheme, and valid resource types whenever business logic permits. Never accept arbitrary internal URLs.
2. Resolve and validate **every target IP**; reject loopback, private, link-local, multicast, reserved, and metadata endpoints across both IPv4 and IPv6.
3. Do not rely solely on regex matching on the URL string: addresses can be obfuscated via alternate IPv4 notations, CNAME chains, or DNS rebinding.
4. When following redirects, re-validate **every redirect destination**. Never validate only the initial URL and automatically follow redirects into internal networks.
5. Never forward cookies, auth headers, `X-aliyun-ecs-metadata-token`, or user secrets to external URLs.
6. Restrict HTTP methods, connections, timeouts, byte limits, and MIME types; never return unvalidated internal responses to clients.
7. For untrusted URLs, use a **dedicated sandboxed worker** with restricted network egress and minimal cloud role permissions.

An application allowlist is essential but does not replace IMDSv2. Conversely, IMDSv2 does not protect databases or other private HTTP endpoints from SSRF if they lack independent controls.

### 10.2. Controls on the Linux Host

Avoid running applications as `root` unnecessarily; keep OS, kernel, Cloud-init, and agents patched. You may consider host firewall rules restricting traffic to `100.100.100.200` for specific untrusted processes/UIDs/containers. **Never blindly block the whole host**, because Cloud-init, CLI/SDK providers, or authorized agents may require IMDS access. When segmenting, explicitly design which processes need access and test across reboots and scaling/auto-healing.

VPC security groups must not be treated as the sole control preventing processes on the same ECS from querying the special metadata address. Place protections across **metadata access mode + host/runtime + application**.

## 11. ECS Running Containers and ACK: Host Identity vs. Pod Identity

In Docker or ACK, one ECS host may run multiple containers with different trust levels. An **instance RAM role** applies to the ECS instance and does not automatically divide permissions by application or pod.

| Runtime Context | Permission Approach to Evaluate | Weakness If Unprotected |
|---|---|---|
| Application directly on ECS | Instance RAM role + IMDSv2 | SSRF/RCE in the process can read metadata |
| Docker container on ECS | Per-container isolation and egress, minimal host privileges | Containers may reach host IMDS under certain network modes |
| ACK worker node | Node RAM role for node components; separate workload identity (e.g., RRSA where supported) | Untrusted pods assume broad node role permissions |
| Job fetching user URLs | Minimal-privilege worker, block internal networks and metadata | URL fetcher becomes an STS leak vector |
| Ops agents | Strictly scoped permissions, monitor metadata access | Agents granted overly broad roles create unmonitored paths |

**IMDSv2 is not per-container authentication.** Any process allowed to reach IMDS can request its own metadata token; never assume running inside Docker isolates a service from host tokens. Design egress and identity according to your CNI, network namespace, `hostNetwork`, node pools, and runtime; test in non-production before production rollout.

When using pod workload identity, verify **both permission systems**: Kubernetes RBAC controls cluster actions; RAM controls cloud APIs. Never drop one long-term AccessKey into Secrets across every namespace to "simplify."

## 12. Migrating Running Linux ECS Instances to Mandatory IMDSv2

This change can break initialization or applications if unprepared. Alibaba Cloud ECS documentation updated **July 17, 2026** notes:

- Linux ECS supports hardened-only mode under compatibility requirements, and upgrading running instances requires **Cloud-init 23.2.2 or later**.
- Every script, app, SDK, and agent querying metadata must support PUT/GET tokens. Upgrading just the main app does not ensure bootstrap scripts are compatible.
- Windows ECS **does not support enforcing security hardening mode** per that documentation; do not apply Linux commands to Windows.
- Custom Linux images may need updated Cloud-init, updated apps, and setting `Features.ImdsSupport=v2` via `ModifyImageAttribute` per official procedures.
- Credentials tools require supported versions; Java requires at least `credentials-java 0.3.10` per instance RAM role docs.

### 12.1. Phased Migration Plan

```mermaid
flowchart TD
    INV["Inventory OS, images, agents, and metadata callers"]
    FIND["Find processes still using normal mode"]
    UP["Upgrade Cloud-init, SDKs, and scripts"]
    LAB["Test IMDSv2 on dev/test"]
    CANARY["Enable HttpTokens=required on Linux canary"]
    OK{"Boot, APIs, refresh all working?"}
    PROD["Roll out to production in batches"]
    RB["Temporarily roll back and fix dependencies"]
    INV --> FIND --> UP --> LAB --> CANARY --> OK
    OK -- "Pass" --> PROD
    OK -- "Fail" --> RB --> UP
```

**Step 1 — Inventory:** record ECS IDs, regions, images, OS, Cloud-init versions, SDKs/agents, roles, metadata-reading apps, and STS token dependencies. Check user-data paths, monitoring agents, and boot scripts.

**Step 2 — Find legacy callers:** in CloudMonitor under **ECS Metadata monitoring**, inspect the **Successful Normal Mode Accesses** metric. If non-zero, track down callers before requiring tokens. Alibaba Cloud also documents Cloud Assistant plugin `ACS-ECS-ImdsPacketAnalyzer` to identify legacy PIDs/processes on supported OSes; the plugin consumes resources and its applicability must be verified.

**Step 3 — Upgrade:** update Cloud-init, SDK Credentials tools, and all tokenless metadata GET scripts. Use `setDisableIMDSv1(true)` or equivalent where supported so clients fail loudly instead of silently falling back.

**Step 4 — Test:** on Linux dev/test, test PUT/GET, instance ID retrieval, role credentials provider, startup/reboot, background agents, credential refresh, and actual OSS API calls.

**Step 5 — Production canary:** enable `required` on a small ECS batch, watching CloudMonitor and app error rates across at least one full credential refresh cycle. Keep a rollback plan ready in case a critical dependency was missed.

**Step 6 — Expand:** enforce metadata mode in IaC and ECS launch standards, monitor drift, and restrict permissions on `ModifyInstanceMetadataOptions`.

### 12.2. CLI/API to Enable Hardened-Only Mode

Example **command template for compatibility-verified Linux ECS instances**; substitute placeholders and obtain approval before running in production:

```bash
aliyun ecs ModifyInstanceMetadataOptions \
  --region <REGION_ID> \
  --RegionId <REGION_ID> \
  --InstanceId <INSTANCE_ID> \
  --HttpEndpoint enabled \
  --HttpTokens required
```

The `ModifyInstanceMetadataOptions` API also supports `HttpEndpoint=disabled` and `HttpTokens=optional`. If switching to `required` breaks legacy apps, documentation notes you can **temporarily** revert to normal mode while fixing dependencies; never treat `optional` as the permanent target. Do not apply hardened-only enforcement to Windows ECS where unsupported by current documentation.

### 12.3. Organization-Wide Guardrail

To prevent launching new ECS instances in normal mode, enterprises can apply a RAM/Resource Directory control policy using condition `ecs:SecurityHardeningMode` where supported:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Deny",
      "Action": [
        "ecs:RunInstances",
        "ecs:CreateInstance",
        "ecs:ModifyInstanceMetadataOptions"
      ],
      "Resource": "*",
      "Condition": {
        "StringEquals": {
          "ecs:SecurityHardeningMode": ["false"]
        }
      }
    }
  ]
}
```

This sample policy from security guidance must be **tested and tailored**: it may impact incompatible OSes/images, Windows ECS, and requests omitting the parameter. Deploy organization-wide only after defining scopes/exceptions and validating with test roles. A Deny control policy **does not grant permissions** to perform other actions.

## 13. Observing and Auditing Metadata

Distinguish **internal metadata read requests**, **ECS configuration change APIs**, and **cloud API calls signed with STS credentials**. ActionTrail records changes to RAM roles, metadata options, or cloud resources, but **do not assume every internal GET to IMDS generates an ActionTrail event**.

| Source | Data to Inspect | Goal |
|---|---|---|
| CloudMonitor ECS Metadata | **Successful Normal Mode Accesses** and supported metrics | Identify ECS instances still using IMDSv1 |
| Cloud Assistant IMDS Packet Analyzer | Legacy PIDs/processes on compatible OSes | Upgrade scripts/agents before migration |
| ActionTrail | ECS edits, attach/detach role, metadata options | Accountability for configuration changes |
| App/OS logs | Cloud-init, SDK errors, timeouts, 401/403/429 | Find root causes of application errors |
| OSS/API audits | Cloud actions taken by the STS role | Investigate scope of privilege abuse |
| Application metrics | Credential refresh success/failure, expiry margin, latency | Catch availability issues early |

**Useful alerts:** instances expected to be hardened showing IMDSv1 successes; `HttpTokens` switched back to `optional` outside a change window; repeated SDK credential fetch failures; refreshes failing near `Expiration`; or unexpected role permission expansions. Never put `AccessKeySecret`, IMDS tokens, or `SecurityToken` into metric labels, traces, logs, or alert payloads.

## 14. Troubleshooting IMDS and Permission Issues

| Symptom | Common Cause | How to Verify |
|---|---|---|
| PUT token returns **400** | TTL outside 1–21,600 or invalid header | Check TTL, HTTP method, and syntax |
| PUT token returns **403** | `X-Forwarded-For` header present or blocked | Check proxies/clients injecting headers |
| GET metadata returns **401** | Invalid/expired/missing IMDS token | Request a fresh token and send proper header |
| Tokenless GET returns **403** | `HttpTokens=required` | Upgrade client to IMDSv2; do not fall back |
| Cannot reach `100.100.100.200` | Running outside ECS, endpoint disabled, proxy/firewall | Verify host, no-proxy settings, and HTTP endpoint |
| Role metadata empty/404 | Role unattached, wrong path/name, unsupported | Check RAM role and ECS settings |
| App fails after switching mode | Legacy scripts, Cloud-init, old Credentials tool | Check normal-mode callers and dependencies |
| Metadata requests throttled | Querying metadata on every HTTP request | Cache static attributes and use SDK provider |
| STS fetched, OSS returns `AccessDenied` | Missing RAM/bucket policy permissions | Debug role actions/resources; do not change `HttpTokens` |
| Container reads host IMDS | Weak egress isolation / node role | Check networking and workload identity |
| Windows instance breaks when forced to required | OS mode incompatibility | Recover per guidelines and review design |

A short diagnostic flow:

```text
Unable to call OSS API
    |
    +-- Did IMDSv2 PUT token succeed?
    |     +-- No: check HTTP status, TTL, proxy, endpoint
    |
    +-- Were STS credentials retrieved from the role?
    |     +-- No: check attached role, role name, provider, IMDS GET
    |
    +-- Are STS credentials unexpired with all three fields?
    |     +-- No: check refresh and Expiration
    |
    +-- OSS AccessDenied?
          +-- Yes: check RAM permissions, bucket policy, action/resource
```

Never "fix" a role missing `oss:GetObject` by changing `HttpTokens` from `required` to `optional`: these are **two completely different layers**.

## 15. Performance and Lifecycle of Metadata Access

The metadata service is rate-limited and is not a database meant to be queried on every business HTTP request. For example:

| Data | When to Fetch | Refresh/Cache |
|---|---|---|
| Instance ID, region, zone | Startup / agent initialization | Cache in memory |
| ENI/network details | Bootstrap or network change | Update as needed |
| Metadata access token | When provider needs IMDSv2 calls | Reuse until near TTL; never log |
| STS role credentials | When SDK needs to call cloud APIs | SDK auto-refreshes per `Expiration` |
| User-data | Bootstrap | Avoid repeated calls; keep secret-free |
| Tags (if enabled) | Inventory/config classification | Cache per business freshness needs |

Metadata tokens and STS credentials have **two separate lifetimes**. A good provider prevents multi-threaded refresh stampedes and uses bounded retries/backoff for transient IMDS faults. Once STS credentials expire, never keep signing APIs with stale credentials or silently fall back to long-term admin AccessKeys. Auto-refreshing SDK providers reduce race conditions and mid-request expiry issues.

## 16. Responding to Suspected Metadata or STS Leakage

Scenario: a web endpoint is found vulnerable to SSRF with requests reaching `100.100.100.200`.

1. **Contain:** identify ECS, account, region, timestamps, process, URL, and potentially exposed data; disable or restrict the vulnerable endpoint immediately.
2. **Classify** leaked data: instance/network info, user-data, IMDS access token, or STS AccessKey/Secret/SecurityToken.
3. **Reduce privileges** of the role and block abuse paths within authorized procedures; patch the SSRF bug and isolate egress for untrusted workloads.
4. **Check issued sessions:** STS credentials may remain usable until expiration or per policy enforcement timing. Do not assume changing a trust policy, disabling IMDS, or detaching a role instantly invalidates existing credentials.
5. **Inspect audits:** ActionTrail and target service logs, RAM edits, application access logs, and cloud metrics.
6. **Recover:** deploy the patched application, hardened mode, least-privilege RAM, verified refresh, and smoke tests.
7. **Postmortem:** add SSRF test suites, guardrail policies, alerts, and runbooks with clear owners.

If user-data ever held business passwords or tokens, **rotate those secrets** as well; enabling IMDSv2 does not automatically rotate already-leaked passwords.

## 17. Practice Exercise: Securing an ECS Using a RAM Role to Read OSS

### 17.1. Context

A Spring Boot backend runs on Linux ECS in a store's **test** account; it must read images from OSS prefix `public/`. Production credentials must never be used, nor AccessKeys committed to repositories. Goal: read instance ID with IMDSv2, enforce a minimal RAM role, use an auto-refreshing credential provider, and block normal mode after migration.

### 17.2. Tasks

1. Record ECS region/instance ID, OS, image, Cloud-init version, and services/agents using IMDS.
2. Create an ECS-trusted RAM role with `oss:GetObject` scoped to the test bucket/prefix, attach the role, and record the approved policy.
3. Test PUT token with 180s TTL and GET `instance-id` on Linux ECS. Do not log tokens or STS credentials.
4. Upgrade SDK/scripts/Cloud-init if needed. Inspect **Successful Normal Mode Accesses** before enforcing mode.
5. Enable `HttpEndpoint=enabled` and `HttpTokens=required` on a **compatibility-verified Linux ECS**.
6. Test tokenless GET metadata (must be denied); PUT TTL `21700` (must error); GET with valid token (must succeed).
7. Build the Java provider with `setDisableIMDSv1(true)`; test reading an authorized OSS object and test an unauthorized action.
8. Verify refresh behavior over a suitable run duration; do not wait for credential expiry in production just to prove it by printing secrets.
9. Verify the application URL fetcher rejects loopback/link-local/private targets and does not follow redirects into metadata.
10. Document metrics, redacted logs, alerts, rollback steps, and test-resource cleanup plans.

### 17.3. Expected Results

| Test | Expected |
|---|---|
| Valid IMDSv2 PUT TTL | Returns token; token is not logged |
| GET instance ID with token | Returns the exact ECS ID |
| Tokenless GET metadata in `required` mode | Denied |
| PUT TTL exceeding limit | Returns error |
| Java Credentials tool using ECS role | Obtains credentials and auto-refreshes as supported |
| Read permitted OSS object | Succeeds |
| Read other prefix / delete object | Denied without permission |
| SSRF process attempting metadata call | Metadata is not returned in app response |
| Boot test ECS post-migration | Cloud-init and agents run cleanly |
| Normal mode metric | Zero successful normal-mode accesses from updated components |

### 17.4. Submission Checklist

- [ ] Flow diagram: ECS → IMDSv2 → STS RAM role → OSS.
- [ ] Comparison table distinguishing IMDS tokens from STS credentials.
- [ ] RAM trust/permission policies scoped by API/resource.
- [ ] Metadata options before and after, with zero exposed secrets.
- [ ] Evidence of token/tokenless tests and valid/invalid TTL tests.
- [ ] Cloud-init and SDK compatibility confirmed; no remaining IMDSv1 callers.
- [ ] App accesses OSS within scope with tested credential refresh.
- [ ] SSRF defenses, metrics/alerts, and rollback runbook.

## 18. Common Misconceptions

| Misconception | Reality |
|---|---|
| "IMDS is a public website." | It is an instance-local endpoint; risks typically come from internal processes or SSRF. |
| "An IMDSv2 token is the STS token." | The IMDS token **reads metadata**; STS credentials **sign cloud APIs**. |
| "If the SDK supports IMDSv2, IMDSv1 is already locked." | `HttpTokens=optional` still permits normal mode; set `required` where compatible. |
| "IMDSv2 stops all SSRF." | It does not block flexible SSRF or code execution; defense in depth is required. |
| "Disabling IMDS completely is always best." | That can break Cloud-init, agents, and RAM role providers. |
| "Windows and Linux enforce IMDSv2 identically." | 2026 ECS docs state Windows does not support enforcing hardened-only mode. |
| "Just flip the flag without upgrading Cloud-init." | Running Linux instances require compatible Cloud-init and token-aware scripts/SDKs. |
| "Attaching a role grants admin privileges." | Permissions come from the role's permission policies; follow least privilege. |
| "Security groups block all internal IMDS calls." | Control must happen via IMDS mode, host/runtime, and application layers. |
| "Containers never see node metadata." | Depends on runtime and networking; isolate workloads and identities. |
| "Printing STS JSON for debugging is harmless because it's temporary." | Temporary `AccessKeySecret` and `SecurityToken` remain actionable secrets. |
| "Calling IMDS on every HTTP request is fine." | Rate limits apply; cache attributes and rely on SDK refresh. |
| "Editing trust immediately kills all old STS sessions." | Verify expiry and separate revocation/enforcement mechanisms. |
| "Metadata tags are a secret store." | Tags are never suitable for passwords or sensitive data. |

## 19. Review Questions

1. What categories of data does IMDS return, and why are role credentials far more sensitive than the instance ID?
2. How do `HttpEndpoint` and `HttpTokens` differ in function?
3. How do IMDSv1 and IMDSv2 differ in HTTP methods/headers and SSRF mitigation?
4. Why must IMDS token TTL and STS `Expiration` be managed separately?
5. Is setting `setDisableIMDSv1(true)` in Java alone enough to stop other processes from using IMDSv1?
6. Why must Cloud-init 23.2.2 and SDK versions be verified before Linux migration?
7. If an ECS only needs to read images from OSS, why is attaching an account-admin role wrong?
8. How should an application URL fetcher validate redirects, DNS, and address families against SSRF?
9. When an ECS runs multiple Docker containers or ACK pods, how should the node RAM role be protected?
10. How do CloudMonitor, ActionTrail, and application logs differ when investigating metadata incidents?
11. Do a 401 metadata GET error and an OSS API `AccessDenied` share the same root cause?
12. When STS credentials are suspected leaked via SSRF, what sequence should incident response follow?

## 20. References and Applicability Limits

Official Alibaba Cloud sources reflecting features and limits updated in 2026:

- [ECS — Instance metadata: endpoints, modes, data fields, and FAQ](https://www.alibabacloud.com/help/en/ecs/user-guide/view-instance-metadata/)
- [ECS — Enforce security hardening mode for instance metadata](https://www.alibabacloud.com/help/en/ecs/user-guide/access-instance-metadata-using-hardened-only-mode)
- [ECS — Instance RAM roles and Credentials tool](https://www.alibabacloud.com/help/en/ecs/user-guide/attach-an-instance-ram-role-to-an-ecs-instance)
- [ECS API — ModifyInstanceMetadataOptions](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-modifyinstancemetadataoptions)
- [ECS — User-data and Cloud-init initialization](https://www.alibabacloud.com/help/en/ecs/user-guide/customize-the-initialization-configuration-for-an-instance)
- [ECS — Protect Alibaba Cloud accounts and prevent credential leakage](https://www.alibabacloud.com/help/en/ecs/user-guide/protect-alibaba-cloud-accounts-and-prevent-credential-leakage)
- [Alibaba Cloud CLI — ECS RAM role credentials](https://www.alibabacloud.com/help/en/cli/ecs-ram-role)
- [RAM — RAM role overview](https://www.alibabacloud.com/help/en/ram/user-guide/ram-role-overview)

**Verification date:** November 2026. Examples are for learning purposes; production deployments must verify region, image/OS, SDK versions, API limits, and current support conditions. In particular, do not enforce hardened-only mode on Windows where unsupported by product documentation, and never deploy policy guardrails without assessing impact on legacy workloads.

**Operational takeaway:** Instance metadata lets ECS identify itself and use RAM roles without hardcoded long-term AccessKeys, yet this endpoint must be protected like an infrastructure component that issues cloud permissions. A secure design combines **mandatory IMDSv2 on compatible Linux, auto-refreshing providers, least-privilege RAM, SSRF/container egress controls, normal-mode monitoring, and rollback-ready migration workflows**. These layers complement rather than replace each other.
